"""End-to-end ReturnShield claim evaluation and closed-loop feedback pipeline."""

import asyncio
import time
from datetime import UTC, datetime
from typing import Any

from app.config import Settings
from app.schemas.canonical import (
    DecisionResult,
    DispositionMode,
    ReturnEventV1,
    VerifiedOutcomeRequest,
    VerifiedOutcomeResponse,
)
from app.scoring.composite import compute_composite_score
from app.scoring.deterministic import HistoricalOrderArtifact, run_deterministic_checks
from app.services.groq_service import evaluate_stateless_baseline
from app.services.hindsight_service import HindsightMemoryService
from app.storage.db import ReturnShieldDB


class ReturnShieldPipeline:
    """Coordinates deterministic checks, Hindsight recall/reflect, Groq baseline, and SQLite."""

    def __init__(
        self,
        *,
        settings: Settings,
        db: ReturnShieldDB,
        hindsight: HindsightMemoryService,
    ) -> None:
        self.settings = settings
        self.db = db
        self.hindsight = hindsight

    def _load_prior_artifacts(self, merchant_id: str) -> list[HistoricalOrderArtifact]:
        events = self.db.list_events(merchant_id, limit=500)
        return [
            HistoricalOrderArtifact(
                order_id=ev["order"]["order_id"],
                customer_hash=ev["identity_hashes"]["customer_hash"],
                image_phash=ev["claim"].get("image_phash"),
                review_text=ev["claim"].get("review_text", ""),
            )
            for ev in events
        ]

    async def evaluate_claim(
        self,
        event: ReturnEventV1,
        *,
        disposition_mode: DispositionMode = "investigator",
        persist: bool = True,
        retain_after: bool = True,
    ) -> DecisionResult:
        """Evaluate a ReturnEventV1 through deterministic checks + Hindsight + Groq baseline."""
        t0 = time.perf_counter()

        prior_artifacts = self._load_prior_artifacts(event.merchant_id)
        det_components = run_deterministic_checks(event, prior_artifacts)

        recall_task = self.hindsight.recall_claim_context(event)
        stateless_task = evaluate_stateless_baseline(
            event,
            groq_api_key=self.settings.groq_api_key,
            groq_model=self.settings.groq_model,
            mock_external_apis=self.settings.mock_external_apis,
        )
        recall_bundle, stateless_cmp = await asyncio.gather(recall_task, stateless_task)

        score, band, recommended_action, breakdown, protection_badges = compute_composite_score(
            event, det_components, recall_bundle.signals
        )

        reflect_bundle = await self.hindsight.reflect_decision(
            event=event,
            score=score,
            band=band,
            breakdown=breakdown,
            protection_badges=protection_badges,
            recall_bundle=recall_bundle,
            disposition_mode=disposition_mode,
        )

        if persist:
            self.db.save_event(event.model_dump())

        if retain_after:
            await self.hindsight.retain_claim_event(event)

        elapsed_ms = int((time.perf_counter() - t0) * 1000)
        decision = DecisionResult(
            event_id=event.event_id,
            merchant_id=event.merchant_id,
            order_id=event.order.order_id,
            score=score,
            band=band,
            recommended_action=recommended_action,
            score_breakdown=breakdown,
            protection_badges=protection_badges,
            evidence_pills=reflect_bundle.evidence_pills,
            policy_citations=reflect_bundle.policy_citations,
            disposition_mode=disposition_mode,
            hindsight_narrative=reflect_bundle.narrative,
            customer_message_draft=reflect_bundle.customer_message_draft,
            stateless_ai_comparison=stateless_cmp,
            mode_badge=reflect_bundle.mode_badge,
            recalled_memory_count=(
                len(recall_bundle.entity_hits)
                + len(recall_bundle.sku_hits)
                + len(recall_bundle.hub_hits)
            ),
            latency_ms=elapsed_ms,
            evaluated_at=datetime.now(UTC).isoformat().replace("+00:00", "Z"),
        )

        if persist:
            self.db.save_decision(decision.model_dump())
            self.db.log_audit(
                event.merchant_id,
                "evaluate_claim",
                {"score": score, "band": band, "mode": decision.mode_badge},
                event_id=event.event_id,
            )

        return decision

    async def record_verified_outcome(
        self, req: VerifiedOutcomeRequest, *, refresh_watchlist: bool = True
    ) -> VerifiedOutcomeResponse:
        """Persist human-verified ground truth and retain into Hindsight."""
        ev_dict = self.db.get_event(req.event_id, req.merchant_id)
        if not ev_dict:
            raise KeyError(f"Event {req.event_id} not found for merchant {req.merchant_id}")

        event = ReturnEventV1.model_validate(ev_dict)
        retained = await self.hindsight.retain_verified_outcome(
            event, req.outcome, req.notes
        )
        self.db.save_verified_outcome(
            event_id=req.event_id,
            merchant_id=req.merchant_id,
            order_id=event.order.order_id,
            outcome=req.outcome,
            notes=req.notes,
            retained_to_hindsight=retained,
        )
        self.db.log_audit(
            req.merchant_id,
            "verified_outcome",
            {"outcome": req.outcome, "reviewer": req.reviewer, "retained": retained},
            event_id=req.event_id,
        )

        watchlist_refreshed = False
        if refresh_watchlist:
            try:
                await self.hindsight.refresh_watchlist(req.merchant_id)
                watchlist_refreshed = True
            except Exception:  # noqa: BLE001
                watchlist_refreshed = False

        return VerifiedOutcomeResponse(
            event_id=req.event_id,
            merchant_id=req.merchant_id,
            order_id=event.order.order_id,
            outcome=req.outcome,
            retained_to_hindsight=retained,
            watchlist_refreshed=watchlist_refreshed,
            message=(
                f"Recorded {req.outcome} for order {event.order.order_id}. "
                f"Subsequent claims linked to these hashed identifiers will recall this outcome."
            ),
        )

    def build_entity_cluster_graph(self, merchant_id: str) -> dict[str, Any]:
        """Build graph nodes & edges from merchant's persisted events & verified outcomes."""
        events = self.db.list_events(merchant_id, limit=200)
        decisions = {d["event_id"]: d for d in self.db.list_decisions(merchant_id, limit=200)}
        outcomes = {
            o["event_id"]: o["outcome"] for o in self.db.list_verified_outcomes(merchant_id)
        }

        nodes: dict[str, dict[str, Any]] = {}
        edges: list[dict[str, Any]] = []

        for ev in events:
            eid = ev["event_id"]
            oid = ev["order"]["order_id"]
            sku = ev["order"]["sku"]
            h = ev["identity_hashes"]
            dec = decisions.get(eid, {})
            outcome = outcomes.get(eid)
            band = dec.get("band", "PENDING")

            order_node_id = f"order:{oid}"
            nodes[order_node_id] = {
                "id": order_node_id,
                "label": oid,
                "kind": "order",
                "band": band,
                "outcome": outcome,
                "score": dec.get("score"),
                "sku": sku,
            }

            links = [
                (f"cust:{h['customer_hash'][:12]}", f"Buyer {h['customer_hash'][:10]}", "customer"),
                (f"addr:{h['addr_hash'][:12]}", f"Addr {h['addr_hash'][:10]}", "address"),
                (f"dev:{h['device_hash'][:12]}", f"Dev {h['device_hash'][:10]}", "device"),
                (f"pay:{h['payment_hash'][:12]}", f"Pay {h['payment_hash'][:10]}", "payment"),
                (f"sku:{sku}", sku, "sku"),
            ]
            for nid, label, kind in links:
                if nid not in nodes:
                    nodes[nid] = {"id": nid, "label": label, "kind": kind}
                edges.append(
                    {
                        "source": order_node_id,
                        "target": nid,
                        "relation": kind,
                        "outcome": outcome,
                    }
                )

        return {
            "merchant_id": merchant_id,
            "nodes": list(nodes.values()),
            "edges": edges,
        }
