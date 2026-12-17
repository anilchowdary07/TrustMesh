"""Outbound action adapters: signed merchant ERP callbacks and Slack/Ops payloads."""

import json
from typing import Any

from app.adapters.base import OutboundActionAdapter
from app.schemas.canonical import DecisionResult, ReturnEventV1
from app.security.webhook_auth import compute_outbound_signature


class SignedErpCallbackAdapter(OutboundActionAdapter):
    """Builds a signed JSON decision webhook for Shopify/WooCommerce/custom ERPs."""

    def build_payload(self, decision: DecisionResult, event: ReturnEventV1) -> dict[str, Any]:
        return {
            "schema_version": "1.0",
            "event_id": decision.event_id,
            "merchant_id": decision.merchant_id,
            "order_id": decision.order_id,
            "sku": event.order.sku,
            "score": decision.score,
            "band": decision.band,
            "recommended_action": decision.recommended_action,
            "protection_badges": decision.protection_badges,
            "mode_badge": decision.mode_badge,
            "evaluated_at": decision.evaluated_at,
        }

    def build_signed_request(
        self, decision: DecisionResult, event: ReturnEventV1, secret: str
    ) -> dict[str, Any]:
        body_dict = self.build_payload(decision, event)
        raw_bytes = json.dumps(body_dict, sort_keys=True).encode("utf-8")
        signature = compute_outbound_signature(raw_bytes, secret)
        return {
            "headers": {
                "Content-Type": "application/json",
                "X-ReturnShield-Signature": signature,
            },
            "body": body_dict,
        }


class SlackOpsAlertAdapter(OutboundActionAdapter):
    """Builds a Slack-compatible interactive ops alert card with action buttons."""

    def build_payload(self, decision: DecisionResult, event: ReturnEventV1) -> dict[str, Any]:
        top_signals = ", ".join(
            f"{c.signal} ({c.points:+d})" for c in decision.score_breakdown[:4]
        ) or "No adverse signals"
        return {
            "text": (
                f"ReturnShield [{decision.band}] Order {decision.order_id} "
                f"(Score {decision.score}/100)"
            ),
            "blocks": [
                {
                    "type": "header",
                    "text": {
                        "type": "plain_text",
                        "text": (
                            f"{decision.band} · Score {decision.score}/100 · {decision.order_id}"
                        ),
                    },
                },
                {
                    "type": "section",
                    "text": {
                        "type": "mrkdwn",
                        "text": (
                            f"*SKU:* `{event.order.sku}` | *Value:* {event.order.currency} "
                            f"{event.order.value:.2f}\n"
                            f"*Signals:* {top_signals}\n"
                            f"*Summary:* {decision.hindsight_narrative[:320]}"
                        ),
                    },
                },
                {
                    "type": "actions",
                    "elements": [
                        {
                            "type": "button",
                            "text": {"type": "plain_text", "text": "Approve Refund"},
                            "action_id": "returnshield_approve",
                            "value": decision.event_id,
                        },
                        {
                            "type": "button",
                            "text": {"type": "plain_text", "text": "Request Proof"},
                            "action_id": "returnshield_soft_verify",
                            "value": decision.event_id,
                        },
                        {
                            "type": "button",
                            "style": "danger",
                            "text": {"type": "plain_text", "text": "Freeze & Review"},
                            "action_id": "returnshield_freeze",
                            "value": decision.event_id,
                        },
                    ],
                },
            ],
        }
