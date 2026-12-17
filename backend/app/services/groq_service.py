"""Groq LLM service for stateless AI baseline & structured formatting."""

import json
from typing import Any

from groq import AsyncGroq
from pydantic import BaseModel

from app.schemas.canonical import ReturnEventV1, StatelessComparison


class _StatelessDecisionSchema(BaseModel):
    decision: str
    reason: str
    blind_spots: list[str]


def _offline_stateless_baseline(
    event: ReturnEventV1, *, provider_label: str = "offline_stateless_baseline"
) -> StatelessComparison:
    """Deterministic stateless baseline used ONLY in explicit offline mode or fallback."""
    polite_text = len(event.claim.review_text.strip()) > 15
    low_days = event.claim.days_since_delivery <= 7
    if polite_text and low_days:
        decision = "AUTO_APPROVE_REFUND"
        reason = (
            f"Single-event check sees a polite return request within "
            f"{event.claim.days_since_delivery} day(s) of delivery for {event.order.sku} "
            f"and no prior history on this isolated order ID."
        )
    elif event.order.value > 8000:
        decision = "SOFT_FLAG_HIGH_VALUE"
        reason = "Stateless check flags high order value without cross-account or SKU context."
    else:
        decision = "AUTO_APPROVE_REFUND"
        reason = "No isolated anomaly visible inside this single webhook payload."

    return StatelessComparison(
        decision=decision,
        reason=reason,
        blind_spots=[
            "Cannot see linked devices/addresses/payments across different buyer accounts",
            "Cannot inspect prior image pHashes or duplicate narratives",
            "Cannot detect 3+ unrelated buyers reporting a bad-batch SKU defect",
            "Cannot search authoritative return policy Knowledge Bank",
        ],
        provider=provider_label,
    )


async def evaluate_stateless_baseline(
    event: ReturnEventV1,
    *,
    groq_api_key: str,
    groq_model: str,
    mock_external_apis: bool,
) -> StatelessComparison:
    """Run a stateless LLM baseline that sees ONLY the current ReturnEventV1."""
    if mock_external_apis or not groq_api_key.strip():
        return _offline_stateless_baseline(event)

    client = AsyncGroq(api_key=groq_api_key)
    single_event_view: dict[str, Any] = {
        "order_id": event.order.order_id,
        "sku": event.order.sku,
        "product_category": event.order.product_category,
        "value": event.order.value,
        "currency": event.order.currency,
        "dispatch_weight_g": event.order.dispatch_weight_g,
        "return_weight_g": event.claim.return_weight_g,
        "reason_code": event.claim.reason_code,
        "review_text": event.claim.review_text,
        "days_since_delivery": event.claim.days_since_delivery,
        "hub_code": event.logistics.hub_code,
    }
    prompt = (
        "You are a stateless e-commerce support/fraud classifier seeing ONLY this single "
        "return request (you have NO cross-account memory, NO prior claim history, NO SKU "
        "defect trends, and NO merchant policy handbook).\n"
        "Respond with JSON ONLY:\n"
        '{"decision": "AUTO_APPROVE_REFUND" | "MANUAL_CHECK", '
        '"reason": "concise 1-2 sentence explanation", '
        '"blind_spots": ["2-3 things you cannot verify without long-term memory"]}\n\n'
        f"Current return event:\n{json.dumps(single_event_view, indent=2)}"
    )

    last_err: Exception | None = None
    extra_kwargs: dict[str, Any] = {}
    if "gpt-oss" in groq_model or "qwen" in groq_model:
        extra_kwargs["reasoning_effort"] = "low"

    for _ in range(2):
        try:
            resp = await client.chat.completions.create(
                model=groq_model,
                messages=[{"role": "user", "content": prompt}],
                temperature=0.0,
                response_format={"type": "json_object"},
                max_completion_tokens=1200,
                **extra_kwargs,
            )
            content = resp.choices[0].message.content or "{}"
            parsed = _StatelessDecisionSchema.model_validate(json.loads(content))
            return StatelessComparison(
                decision=parsed.decision,
                reason=parsed.reason,
                blind_spots=parsed.blind_spots,
                provider=f"groq:{groq_model}",
            )
        except Exception as exc:  # noqa: BLE001
            last_err = exc

    fallback = _offline_stateless_baseline(
        event, provider_label=f"groq_error:{type(last_err).__name__}"
    )
    fallback.reason = f"Groq API call failed ({last_err}); fallback heuristic: {fallback.reason}"
    return fallback
