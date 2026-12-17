"""Deep Hindsight AI integration: Knowledge Bank, dual banks, recall, reflect, Mental Model."""

import asyncio
import logging
import re
import statistics
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import httpx
from hindsight_client import Hindsight

from app.config import Settings
from app.schemas.canonical import (
    ActionBand,
    DispositionMode,
    EvidencePill,
    ModeBadge,
    OutcomeLabel,
    ReturnEventV1,
    ScoreComponent,
)
from app.scoring.composite import HindsightMemorySignals

logger = logging.getLogger(__name__)

_POLICY_PACK_PATH = Path(__file__).resolve().parents[1] / "seed" / "policy_pack.md"


def investigator_bank_id(merchant_id: str) -> str:
    return f"rs-{merchant_id}-investigator"


def support_bank_id(merchant_id: str) -> str:
    return f"rs-{merchant_id}-support"


def knowledge_bank_id(merchant_id: str) -> str:
    return f"rs-policy-kb-{merchant_id}"


def watchlist_model_id(merchant_id: str) -> str:
    return f"rs-{merchant_id}-watchlist"


def _tag_prefix(tags: list[str] | None, prefix: str) -> str | None:
    if not tags:
        return None
    for t in tags:
        if t.startswith(prefix):
            return t
    return None


def _extract_order_value(text: str) -> float | None:
    m = re.search(r"(?:value|amount)\s*[:=]\s*([0-9]+(?:\.[0-9]+)?)", text, re.IGNORECASE)
    if not m:
        return None
    try:
        return float(m.group(1))
    except ValueError:
        return None


@dataclass
class RecalledItemSummary:
    id: str
    text: str
    item_type: str
    tags: list[str] = field(default_factory=list)
    context: str | None = None
    proof_count: int | None = None
    occurred_start: str | None = None
    score: float | None = None


@dataclass
class RecallContextBundle:
    signals: HindsightMemorySignals
    entity_hits: list[RecalledItemSummary] = field(default_factory=list)
    sku_hits: list[RecalledItemSummary] = field(default_factory=list)
    hub_hits: list[RecalledItemSummary] = field(default_factory=list)
    observation_hits: list[RecalledItemSummary] = field(default_factory=list)
    mode_badge: ModeBadge = "LIVE_HINDSIGHT"
    error_note: str | None = None


@dataclass
class ReflectBundle:
    narrative: str
    customer_message_draft: str | None
    policy_citations: list[str]
    evidence_pills: list[EvidencePill]
    based_on_memories: list[dict[str, Any]]
    mode_badge: ModeBadge


class HindsightMemoryService:
    """Orchestrates tenant-isolated Hindsight banks, Knowledge Banks, and Mental Models."""

    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        # Used ONLY when MOCK_EXTERNAL_APIS=true (OFFLINE_FIXTURE_MODE)
        self._offline_memories: dict[str, list[dict[str, Any]]] = {}
        self._offline_watchlist: dict[str, str] = {}

    def _client(self) -> Hindsight:
        return Hindsight(
            base_url=self.settings.hindsight_base_url,
            api_key=self.settings.hindsight_api_key,
            timeout=45.0,
        )

    @property
    def is_live(self) -> bool:
        return self.settings.has_hindsight

    def _entity_tags(self, event: ReturnEventV1) -> list[str]:
        h = event.identity_hashes
        tags = [
            f"merchant:{event.merchant_id}",
            f"cust:{h.customer_hash[:12]}",
            f"addr:{h.addr_hash[:12]}",
            f"dev:{h.device_hash[:12]}",
            f"pay:{h.payment_hash[:12]}",
            f"sku:{event.order.sku}",
            f"order:{event.order.order_id}",
        ]
        if event.logistics.hub_code:
            tags.append(f"hub:{event.logistics.hub_code}")
        if event.claim.image_phash:
            tags.append(f"phash:{event.claim.image_phash}")
        return tags

    async def ensure_merchant_provisioned(self, merchant_id: str) -> dict[str, Any]:
        """Idempotently provision Knowledge Bank, dual disposition banks, and Watchlist."""
        if not self.is_live:
            return {
                "mode": "OFFLINE_FIXTURE_MODE",
                "knowledge_bank_id": knowledge_bank_id(merchant_id),
                "investigator_bank_id": investigator_bank_id(merchant_id),
                "support_bank_id": support_bank_id(merchant_id),
                "watchlist_id": watchlist_model_id(merchant_id),
            }

        kb_id = knowledge_bank_id(merchant_id)
        inv_id = investigator_bank_id(merchant_id)
        sup_id = support_bank_id(merchant_id)
        wl_id = watchlist_model_id(merchant_id)
        policy_text = _POLICY_PACK_PATH.read_text(encoding="utf-8")

        client = self._client()
        try:
            # 1. Knowledge Bank + policy_pack.md
            try:
                await client.acreate_knowledge_bank(kb_id)
            except Exception as exc:  # noqa: BLE001
                logger.info("Knowledge bank %s create skipped/exists: %s", kb_id, exc)

            await client.aingest_knowledge_texts(
                kb_id,
                items=[
                    {
                        "document_id": f"policy-pack-{merchant_id}",
                        "text": policy_text,
                        "filename": "policy_pack.md",
                        "tags": [f"merchant:{merchant_id}", "policy:authoritative"],
                    }
                ],
                ingest_async=False,
            )

            # 2. Dual Memory Banks (dispositions set via update_bank_config, NOT create_bank)
            retain_mission = (
                "Extract return fraud signals, hashed entity links (cust/addr/dev/pay), "
                "order value, weight gaps, SKU defect patterns, hub tampering, and verified "
                "claim outcomes."
            )
            obs_mission = (
                "Consolidate recurring fraud rings across hashed identifiers, value-escalation "
                "patterns, bad-batch SKU defects across unrelated buyers, and clean household "
                "overlaps."
            )

            for b_id, b_name, mission in [
                (
                    inv_id,
                    f"ReturnShield Investigator ({merchant_id})",
                    "Skeptical return fraud investigator checking policy rules and linked abuse.",
                ),
                (
                    sup_id,
                    f"ReturnShield Support ({merchant_id})",
                    "Empathetic customer advocate drafting polite, face-saving verification steps.",
                ),
            ]:
                await client.acreate_bank(b_id, name=b_name, mission=mission)

            # Configure Investigator bank + Knowledge Bank link
            inv_cfg_kwargs: dict[str, Any] = {
                "disposition_skepticism": 5,
                "disposition_literalism": 5,
                "disposition_empathy": 1,
                "knowledge_banks": [kb_id],
                "enable_observations": True,
                "retain_mission": retain_mission,
                "observations_mission": obs_mission,
                "reflect_mission": (
                    "Cite authoritative policy passages from the linked Knowledge Bank and "
                    "recalled cross-account evidence concisely for ops/dispute packets."
                ),
            }
            await client.aupdate_bank_config(inv_id, **inv_cfg_kwargs)

            # Configure Support bank + same Knowledge Bank link
            sup_cfg_kwargs: dict[str, Any] = {
                "disposition_skepticism": 1,
                "disposition_literalism": 2,
                "disposition_empathy": 5,
                "knowledge_banks": [kb_id],
                "enable_observations": True,
                "retain_mission": retain_mission,
                "observations_mission": obs_mission,
                "reflect_mission": (
                    "Protect honest customers from false accusations, explain policy clearly, "
                    "and draft polite, face-saving proof requests."
                ),
            }
            await client.aupdate_bank_config(sup_id, **sup_cfg_kwargs)

            # Opt-in Memory Defense if accepted by connected Hindsight instance
            defense_status = "skipped"
            try:
                await client.aupdate_bank_config(
                    inv_id,
                    memory_defense={"enabled": True, "pii_redaction": True},
                )
                defense_status = "enabled"
            except Exception as exc:  # noqa: BLE001
                logger.info("Memory Defense opt-in not enabled on instance: %s", exc)
                defense_status = f"unavailable:{type(exc).__name__}"

            # 3. Manual-refresh Mental Model (Active Risk Watchlist)
            try:
                await client.aget_mental_model(inv_id, wl_id, detail="basic")
            except Exception:  # noqa: BLE001
                await client.acreate_mental_model(
                    inv_id,
                    id=wl_id,
                    name="Active Risk Watchlist",
                    source_query=(
                        "Summarize active return fraud rings (shared hashed device/address/pay), "
                        "repeat empty-box abusers, bad-batch SKU defect clusters, and logistics "
                        "hub tampering alerts."
                    ),
                    tags=[f"merchant:{merchant_id}"],
                    max_tokens=900,
                    trigger={"refresh_after_consolidation": False},
                )

            return {
                "mode": "LIVE_HINDSIGHT",
                "knowledge_bank_id": kb_id,
                "investigator_bank_id": inv_id,
                "support_bank_id": sup_id,
                "watchlist_id": wl_id,
                "memory_defense": defense_status,
            }
        finally:
            await client.aclose()

    async def retain_claim_event(self, event: ReturnEventV1) -> bool:
        """Retain concise DPDP-safe claim event into Investigator & Support banks."""
        h = event.identity_hashes
        weight_str = (
            f"{event.claim.return_weight_g:.0f}g"
            if event.claim.return_weight_g is not None
            else "unweighed"
        )
        summary = (
            f"Return claim {event.event_id} on order {event.order.order_id} "
            f"(SKU {event.order.sku}, value={event.order.value:.2f} {event.order.currency}). "
            f"Reason={event.claim.reason_code}, "
            f"dispatch_weight={event.order.dispatch_weight_g:.0f}g, "
            f"return_weight={weight_str}, hub={event.logistics.hub_code or 'none'}. "
            f"Hashed entities: cust={h.customer_hash[:12]}, addr={h.addr_hash[:12]}, "
            f"dev={h.device_hash[:12]}, pay={h.payment_hash[:12]}. "
            f"Claim note: {event.claim.review_text[:220]}"
        )
        tags = [*self._entity_tags(event), "type:claim"]

        if not self.is_live:
            bucket = self._offline_memories.setdefault(event.merchant_id, [])
            if not any(m["id"] == f"claim-{event.event_id}" for m in bucket):
                bucket.append(
                    {
                        "id": f"claim-{event.event_id}",
                        "text": summary,
                        "type": "experience",
                        "tags": tags,
                        "timestamp": event.occurred_at,
                        "context": f"return_claim:{event.source_platform}:{event.order.sku}",
                        "proof_count": 1,
                    }
                )
            return False

        client = self._client()
        try:
            await asyncio.gather(
                client.aretain(
                    bank_id=investigator_bank_id(event.merchant_id),
                    content=summary,
                    timestamp=event.occurred_at,
                    context=f"return_claim:{event.source_platform}:{event.order.sku}",
                    document_id=f"claim-{event.event_id}",
                    tags=tags,
                ),
                client.aretain(
                    bank_id=support_bank_id(event.merchant_id),
                    content=summary,
                    timestamp=event.occurred_at,
                    context=f"return_claim:{event.source_platform}:{event.order.sku}",
                    document_id=f"claim-{event.event_id}",
                    tags=tags,
                ),
            )
            return True
        finally:
            await client.aclose()

    async def retain_verified_outcome(
        self,
        event: ReturnEventV1,
        outcome: OutcomeLabel,
        notes: str,
    ) -> bool:
        """Closed-loop learning: retain ground-truth outcome for future recall & Watchlist."""
        h = event.identity_hashes
        phash_part = f" image_phash={event.claim.image_phash}." if event.claim.image_phash else ""
        summary = (
            f"VERIFIED OUTCOME={outcome} for order {event.order.order_id} "
            f"(event {event.event_id}, SKU {event.order.sku}, value={event.order.value:.2f} "
            f"{event.order.currency}, hub={event.logistics.hub_code or 'none'}). "
            f"Entities: cust={h.customer_hash[:12]}, addr={h.addr_hash[:12]}, "
            f"dev={h.device_hash[:12]}, pay={h.payment_hash[:12]}.{phash_part} "
            f"Reviewer finding: {notes or outcome}."
        )
        tags = [
            *self._entity_tags(event),
            "type:outcome",
            f"outcome:{outcome}",
        ]

        if not self.is_live:
            bucket = self._offline_memories.setdefault(event.merchant_id, [])
            bucket.append(
                {
                    "id": f"outcome-{event.event_id}-{len(bucket)}",
                    "text": summary,
                    "type": "experience",
                    "tags": tags,
                    "timestamp": event.occurred_at,
                    "context": f"verified_outcome:{outcome}",
                    "proof_count": 1,
                }
            )
            return False

        client = self._client()
        try:
            await asyncio.gather(
                client.aretain(
                    bank_id=investigator_bank_id(event.merchant_id),
                    content=summary,
                    timestamp=event.occurred_at,
                    context=f"verified_outcome:{outcome}",
                    document_id=f"outcome-{event.event_id}",
                    tags=tags,
                ),
                client.aretain(
                    bank_id=support_bank_id(event.merchant_id),
                    content=summary,
                    timestamp=event.occurred_at,
                    context=f"verified_outcome:{outcome}",
                    document_id=f"outcome-{event.event_id}",
                    tags=tags,
                ),
            )
            return True
        finally:
            await client.aclose()

    def _derive_signals(
        self,
        event: ReturnEventV1,
        entity_hits: list[RecalledItemSummary],
        sku_hits: list[RecalledItemSummary],
        hub_hits: list[RecalledItemSummary],
    ) -> HindsightMemorySignals:
        h = event.identity_hashes
        cust_tag = f"cust:{h.customer_hash[:12]}"
        addr_tag = f"addr:{h.addr_hash[:12]}"
        dev_tag = f"dev:{h.device_hash[:12]}"
        current_order_tag = f"order:{event.order.order_id}"

        confirmed_fraud_links = 0
        matched_fraud_dims: set[str] = set()
        clean_outcomes = 0
        prior_values: list[float] = []
        prior_item_missing = 0
        evidence_summaries: list[str] = []
        pay_tag = f"pay:{h.payment_hash[:12]}"

        for item in entity_hits:
            if current_order_tag in item.tags:
                continue
            txt_upper = item.text.upper()
            has_fraud = "CONFIRMED_FRAUD" in txt_upper or "outcome:CONFIRMED_FRAUD" in item.tags
            has_clean = (
                "GENUINE_RETURN" in txt_upper
                or "GENUINE_DEFECT" in txt_upper
                or "outcome:GENUINE_RETURN" in item.tags
                or "outcome:GENUINE_DEFECT" in item.tags
            )
            if has_fraud:
                confirmed_fraud_links += 1
                for dim_name, dim_tag in [
                    ("cust", cust_tag),
                    ("addr", addr_tag),
                    ("dev", dev_tag),
                    ("pay", pay_tag),
                ]:
                    if dim_tag in item.tags:
                        matched_fraud_dims.add(dim_name)
                evidence_summaries.append(f"[FRAUD LINK] {item.text[:140]}")
            elif has_clean:
                clean_outcomes += 1
                evidence_summaries.append(f"[CLEAN LINK] {item.text[:140]}")

            if cust_tag in item.tags:
                val = _extract_order_value(item.text)
                if val is not None and val > 0:
                    prior_values.append(val)
                if any(k in txt_upper for k in ("ITEM_MISSING", "EMPTY_BOX", "MISSING")):
                    prior_item_missing += 1

        clean_household_links = clean_outcomes if confirmed_fraud_links == 0 else 0
        prior_median = statistics.median(prior_values) if prior_values else None

        # Count unrelated accounts reporting defects on same SKU (exclude current addr/dev)
        sku_unrelated_accounts: set[tuple[str, str]] = set()
        for item in sku_hits:
            if current_order_tag in item.tags:
                continue
            i_addr = _tag_prefix(item.tags, "addr:") or "addr:unknown"
            i_dev = _tag_prefix(item.tags, "dev:") or "dev:unknown"
            if i_addr == addr_tag and i_dev == dev_tag:
                continue
            txt_u = item.text.upper()
            if any(
                kw in txt_u
                for kw in ("DEFECT", "GENUINE_DEFECT", "THERMAL", "MALFUNCTION", "BROKEN", "FAULT")
            ):
                sku_unrelated_accounts.add((i_addr, i_dev))

        # Count unrelated accounts reporting tampering/empty-box on same logistics hub
        hub_unrelated_accounts: set[tuple[str, str]] = set()
        for item in hub_hits:
            if current_order_tag in item.tags:
                continue
            i_addr = _tag_prefix(item.tags, "addr:") or "addr:unknown"
            i_dev = _tag_prefix(item.tags, "dev:") or "dev:unknown"
            if i_addr == addr_tag and i_dev == dev_tag:
                continue
            txt_u = item.text.upper()
            if any(
                kw in txt_u
                for kw in ("COURIER_TAMPERED", "EMPTY_BOX", "ITEM_MISSING", "TAMPER", "WEIGHT")
            ):
                hub_unrelated_accounts.add((i_addr, i_dev))

        return HindsightMemorySignals(
            confirmed_fraud_links=confirmed_fraud_links,
            matched_fraud_entity_types=len(matched_fraud_dims),
            clean_household_links=clean_household_links,
            prior_median_order_value=prior_median,
            prior_item_missing_count=prior_item_missing,
            unrelated_sku_defect_accounts=len(sku_unrelated_accounts),
            unrelated_hub_tamper_accounts=len(hub_unrelated_accounts),
            linked_evidence_summaries=evidence_summaries[:6],
        )

    def _recall_offline_fixtures(self, event: ReturnEventV1) -> RecallContextBundle:
        h = event.identity_hashes
        items = self._offline_memories.get(event.merchant_id, [])
        entity_tag_set = {
            f"cust:{h.customer_hash[:12]}",
            f"addr:{h.addr_hash[:12]}",
            f"dev:{h.device_hash[:12]}",
            f"pay:{h.payment_hash[:12]}",
        }
        sku_tag = f"sku:{event.order.sku}"
        hub_tag = f"hub:{event.logistics.hub_code}" if event.logistics.hub_code else None

        def to_summary(m: dict[str, Any]) -> RecalledItemSummary:
            return RecalledItemSummary(
                id=m["id"],
                text=m["text"],
                item_type=m.get("type", "experience"),
                tags=list(m.get("tags", [])),
                context=m.get("context"),
                proof_count=m.get("proof_count", 1),
                occurred_start=m.get("timestamp"),
                score=1.0,
            )

        entity_hits = [
            to_summary(m) for m in items if set(m.get("tags", [])) & entity_tag_set
        ]
        sku_hits = [to_summary(m) for m in items if sku_tag in m.get("tags", [])]
        hub_hits = (
            [to_summary(m) for m in items if hub_tag in m.get("tags", [])] if hub_tag else []
        )
        signals = self._derive_signals(event, entity_hits, sku_hits, hub_hits)
        return RecallContextBundle(
            signals=signals,
            entity_hits=entity_hits,
            sku_hits=sku_hits,
            hub_hits=hub_hits,
            observation_hits=[],
            mode_badge="OFFLINE_FIXTURE_MODE",
        )

    async def recall_claim_context(self, event: ReturnEventV1) -> RecallContextBundle:
        """4-way recall: entity links, SKU defect cluster, hub route cluster, and observations."""
        if not self.is_live:
            return self._recall_offline_fixtures(event)

        h = event.identity_hashes
        inv_id = investigator_bank_id(event.merchant_id)
        entity_tags = [
            f"cust:{h.customer_hash[:12]}",
            f"addr:{h.addr_hash[:12]}",
            f"dev:{h.device_hash[:12]}",
            f"pay:{h.payment_hash[:12]}",
        ]

        def _convert(results: list[Any]) -> list[RecalledItemSummary]:
            out: list[RecalledItemSummary] = []
            for r in results or []:
                score_val = None
                if getattr(r, "scores", None) is not None:
                    score_val = getattr(r.scores, "final", None)
                out.append(
                    RecalledItemSummary(
                        id=str(getattr(r, "id", "")),
                        text=str(getattr(r, "text", "")),
                        item_type=str(getattr(r, "type", "experience")),
                        tags=list(getattr(r, "tags", None) or []),
                        context=getattr(r, "context", None),
                        proof_count=getattr(r, "proof_count", None),
                        occurred_start=str(getattr(r, "occurred_start", "")) or None,
                        score=score_val,
                    )
                )
            return out

        client = self._client()
        try:
            entity_coro = client.arecall(
                bank_id=inv_id,
                query=(
                    f"Prior claims and outcomes for customer {h.customer_hash[:12]}, "
                    f"address {h.addr_hash[:12]}, device {h.device_hash[:12]}, "
                    f"payment {h.payment_hash[:12]}"
                ),
                types=["world", "experience", "observation"],
                tags=entity_tags,
                tags_match="any",
                budget="mid",
                max_tokens=2048,
            )
            sku_coro = client.arecall(
                bank_id=inv_id,
                query=(
                    f"Defect reports, quality failures, and verified outcomes for "
                    f"{event.order.sku}"
                ),
                types=["world", "experience", "observation"],
                tags=[f"sku:{event.order.sku}"],
                tags_match="all",
                budget="low",
                max_tokens=1500,
            )
            obs_coro = client.arecall(
                bank_id=inv_id,
                query=(
                    f"Consolidated fraud or defect observations for {event.order.sku} "
                    f"and linked entities"
                ),
                types=["observation"],
                tags=[f"merchant:{event.merchant_id}"],
                tags_match="any",
                budget="low",
                max_tokens=1200,
            )
            if event.logistics.hub_code:
                hub_coro = client.arecall(
                    bank_id=inv_id,
                    query=(
                        f"Missing items, empty-box claims, or courier tampering at hub "
                        f"{event.logistics.hub_code}"
                    ),
                    types=["world", "experience", "observation"],
                    tags=[f"hub:{event.logistics.hub_code}"],
                    tags_match="all",
                    budget="low",
                    max_tokens=1200,
                )
                entity_resp, sku_resp, obs_resp, hub_resp = await asyncio.gather(
                    entity_coro, sku_coro, obs_coro, hub_coro
                )
                hub_hits = _convert(hub_resp.results)
            else:
                entity_resp, sku_resp, obs_resp = await asyncio.gather(
                    entity_coro, sku_coro, obs_coro
                )
                hub_hits = []

            entity_hits = _convert(entity_resp.results)
            sku_hits = _convert(sku_resp.results)
            obs_hits = _convert(obs_resp.results)
            signals = self._derive_signals(event, entity_hits, sku_hits, hub_hits)
            return RecallContextBundle(
                signals=signals,
                entity_hits=entity_hits,
                sku_hits=sku_hits,
                hub_hits=hub_hits,
                observation_hits=obs_hits,
                mode_badge="LIVE_HINDSIGHT",
            )
        except Exception as exc:  # noqa: BLE001
            logger.exception("Live Hindsight recall failed: %s", exc)
            degraded_mode: ModeBadge = (
                "GROQ_ONLY_DEGRADED" if self.settings.has_groq else "OFFLINE_FIXTURE_MODE"
            )
            return RecallContextBundle(
                signals=HindsightMemorySignals(),
                mode_badge=degraded_mode,
                error_note=f"Hindsight recall failed: {exc}",
            )
        finally:
            await client.aclose()

    async def reflect_decision(
        self,
        *,
        event: ReturnEventV1,
        score: int,
        band: ActionBand,
        breakdown: list[ScoreComponent],
        protection_badges: list[str],
        recall_bundle: RecallContextBundle,
        disposition_mode: DispositionMode,
    ) -> ReflectBundle:
        """
        Run Hindsight reflect() on Investigator or Support bank.

        ARCHITECTURAL NOTE: Only reflect() searches linked Knowledge Banks
        (knowledge_banks=[kb_id]); recall() and Mental Models do NOT search Knowledge Banks.
        """
        evidence_pills: list[EvidencePill] = []
        for c in breakdown:
            if c.source == "deterministic":
                evidence_pills.append(
                    EvidencePill(
                        label=c.signal.replace("_", " ").title(),
                        category="deterministic",
                        detail=c.reason,
                    )
                )
            elif c.source == "customer_protection":
                evidence_pills.append(
                    EvidencePill(
                        label=c.signal.replace("_", " ").title(),
                        category="protection",
                        detail=c.reason,
                    )
                )
        for hit in recall_bundle.entity_hits[:3]:
            evidence_pills.append(
                EvidencePill(
                    label=f"Memory ({hit.item_type})",
                    category="memory_link",
                    detail=hit.text[:160],
                    proof_count=hit.proof_count,
                )
            )

        if not self.is_live or recall_bundle.mode_badge != "LIVE_HINDSIGHT":
            mode_badge: ModeBadge = recall_bundle.mode_badge
            policy_citations = [
                "[policy_pack.md] Offline policy reference: Weight delta > max(30g, 15%) "
                "requires QC; >=3 unrelated SKU defect reports protect buyer."
            ]
            if protection_badges:
                evidence_pills.append(
                    EvidencePill(
                        label="Policy KB (Offline Ref)",
                        category="policy_kb",
                        detail=policy_citations[0],
                    )
                )
            if disposition_mode == "support":
                narrative = (
                    f"[Support Disposition · {mode_badge}] Order {event.order.order_id} "
                    f"scored {score}/100 ({band}). Prioritize polite, non-accusatory resolution."
                )
                draft = (
                    f"Hi! Thanks for reaching out about order {event.order.order_id}. "
                    f"To help us process your return quickly, could you share a quick photo of "
                    f"the outer shipping label and item?"
                )
            else:
                reasons = "; ".join(c.reason for c in breakdown) or "Clean baseline history."
                narrative = (
                    f"[Investigator Disposition · {mode_badge}] Order {event.order.order_id} "
                    f"scored {score}/100 ({band}). Signals: {reasons}"
                )
                draft = None
            return ReflectBundle(
                narrative=narrative,
                customer_message_draft=draft,
                policy_citations=policy_citations,
                evidence_pills=evidence_pills,
                based_on_memories=[],
                mode_badge=mode_badge,
            )

        target_bank = (
            investigator_bank_id(event.merchant_id)
            if disposition_mode == "investigator"
            else support_bank_id(event.merchant_id)
        )
        signal_summary = "\n".join(
            f"- {c.signal} ({c.points:+d} pts): {c.reason}" for c in breakdown
        ) or "- No adverse deterministic or memory risk signals."

        if disposition_mode == "investigator":
            query = (
                f"Evaluate return claim {event.event_id} for order {event.order.order_id} "
                f"(SKU {event.order.sku}, value {event.order.value:.2f} {event.order.currency}, "
                f"reason {event.claim.reason_code}, "
                f"dispatch_weight={event.order.dispatch_weight_g:.0f}g, "
                f"return_weight={event.claim.return_weight_g}).\n"
                f"Composite Score={score}/100 -> Band={band}. "
                f"Protection Badges={protection_badges}.\n"
                f"Signals:\n{signal_summary}\n"
                f"Claim Note: {event.claim.review_text}\n\n"
                "Check the linked policy Knowledge Bank for any rules that override informal "
                "claims (Document wins over conflicting informal claims), cite specific policy "
                "rules and recalled cross-account memories, and write a crisp 3-bullet "
                "Investigator evidence dossier."
            )
        else:
            query = (
                f"For order {event.order.order_id} (SKU {event.order.sku}, Band={band}, "
                f"Score={score}/100, Protection Badges={protection_badges}), check the policy "
                f"Knowledge Bank and write a warm, empathetic, non-accusatory customer message "
                f"explaining the next step (e.g. instant refund or polite shipping-label/photo "
                f"request)."
            )

        client = self._client()
        try:
            resp = await client.areflect(
                bank_id=target_bank,
                query=query,
                context=(
                    f"merchant={event.merchant_id}, order={event.order.order_id}, "
                    f"disposition={disposition_mode}"
                ),
                budget="mid",
                max_tokens=700,
                include_facts=True,
                include_tool_calls=True,
            )
            policy_citations: list[str] = []
            based_on_memories: list[dict[str, Any]] = []

            if resp.based_on and getattr(resp.based_on, "memories", None):
                for mem in resp.based_on.memories[:5]:
                    based_on_memories.append(
                        {
                            "id": str(getattr(mem, "id", "")),
                            "text": str(getattr(mem, "text", "")),
                            "type": str(getattr(mem, "type", "")),
                        }
                    )

            # Extract Knowledge Bank citations from reflect() tool call trace
            if resp.trace and getattr(resp.trace, "tool_calls", None):
                for tc in resp.trace.tool_calls:
                    tool_name = str(getattr(tc, "tool", ""))
                    if "knowledge" in tool_name.lower():
                        out_str = str(getattr(tc, "output", ""))[:220]
                        citation = f"Knowledge Bank ({tool_name}): {out_str}"
                        policy_citations.append(citation)
                        evidence_pills.append(
                            EvidencePill(
                                label="Policy KB Hit",
                                category="policy_kb",
                                detail=out_str or "Matched authoritative policy_pack.md rule",
                            )
                        )

            if not policy_citations:
                policy_citations.append(
                    "Evaluated against linked Knowledge Bank policy_pack.md "
                    "via Hindsight reflect()."
                )

            narrative = resp.text.strip()
            customer_draft = narrative if disposition_mode == "support" else None
            return ReflectBundle(
                narrative=narrative,
                customer_message_draft=customer_draft,
                policy_citations=policy_citations,
                evidence_pills=evidence_pills,
                based_on_memories=based_on_memories,
                mode_badge="LIVE_HINDSIGHT",
            )
        except Exception as exc:  # noqa: BLE001
            logger.exception("Live Hindsight reflect failed: %s", exc)
            degraded_mode: ModeBadge = (
                "GROQ_ONLY_DEGRADED" if self.settings.has_groq else "OFFLINE_FIXTURE_MODE"
            )
            return ReflectBundle(
                narrative=(
                    f"Hindsight reflect unavailable ({exc}); deterministic score "
                    f"{score}/100 ({band})."
                ),
                customer_message_draft=None,
                policy_citations=["Policy KB check skipped due to reflect error."],
                evidence_pills=evidence_pills,
                based_on_memories=[],
                mode_badge=degraded_mode,
            )
        finally:
            await client.aclose()

    async def refresh_watchlist(self, merchant_id: str) -> dict[str, Any]:
        """Trigger manual refresh of the Active Risk Watchlist Mental Model."""
        wl_id = watchlist_model_id(merchant_id)
        inv_id = investigator_bank_id(merchant_id)
        if not self.is_live:
            items = self._offline_memories.get(merchant_id, [])
            frauds = [m["text"] for m in items if "CONFIRMED_FRAUD" in m["text"]]
            content = (
                f"Offline Fixture Watchlist ({len(frauds)} confirmed fraud record(s) in session).\n"
                + ("\n".join(f"- {f[:140]}" for f in frauds[-5:]) or "- No confirmed fraud yet.")
            )
            self._offline_watchlist[merchant_id] = content
            return {
                "mode": "OFFLINE_FIXTURE_MODE",
                "mental_model_id": wl_id,
                "content": content,
                "refreshed": True,
            }

        client = self._client()
        try:
            await client.arefresh_mental_model(inv_id, wl_id, mode="full")
            mm = await client.aget_mental_model(inv_id, wl_id, detail="content")
            return {
                "mode": "LIVE_HINDSIGHT",
                "mental_model_id": wl_id,
                "name": getattr(mm, "name", "Active Risk Watchlist"),
                "content": getattr(mm, "content", "") or "Refresh queued; re-read shortly.",
                "last_refreshed_at": str(getattr(mm, "last_refreshed_at", "")),
                "is_stale": getattr(mm, "is_stale", False),
                "refreshed": True,
            }
        finally:
            await client.aclose()

    async def get_memory_inspector_data(self, merchant_id: str) -> dict[str, Any]:
        """Return observations, watchlist Mental Model, and entity graph for the UI."""
        inv_id = investigator_bank_id(merchant_id)
        wl_id = watchlist_model_id(merchant_id)

        if not self.is_live:
            items = self._offline_memories.get(merchant_id, [])
            return {
                "mode": "OFFLINE_FIXTURE_MODE",
                "bank_id": inv_id,
                "knowledge_bank_id": knowledge_bank_id(merchant_id),
                "watchlist": {
                    "id": wl_id,
                    "name": "Active Risk Watchlist",
                    "content": self._offline_watchlist.get(
                        merchant_id,
                        "Click 'Refresh Watchlist' after marking an outcome in Offline Mode.",
                    ),
                },
                "observations": [
                    {
                        "id": m["id"],
                        "text": m["text"],
                        "proof_count": m.get("proof_count", 1),
                        "tags": m.get("tags", []),
                        "mentioned_at": m.get("timestamp"),
                    }
                    for m in items[-12:]
                ],
                "observation_tree": None,
            }

        client = self._client()
        observations: list[dict[str, Any]] = []
        watchlist_data: dict[str, Any] = {
            "id": wl_id,
            "name": "Active Risk Watchlist",
            "content": "",
        }
        obs_tree: dict[str, Any] | None = None

        try:
            try:
                mm = await client.aget_mental_model(inv_id, wl_id, detail="content")
                watchlist_data = {
                    "id": wl_id,
                    "name": getattr(mm, "name", "Active Risk Watchlist"),
                    "content": getattr(mm, "content", "") or "Not refreshed yet.",
                    "last_refreshed_at": str(getattr(mm, "last_refreshed_at", "") or ""),
                    "is_stale": bool(getattr(mm, "is_stale", False)),
                }
            except Exception as exc:  # noqa: BLE001
                watchlist_data["error"] = str(exc)

            try:
                obs_resp = await client.arecall(
                    bank_id=inv_id,
                    query="Active return fraud rings, SKU defect patterns, and household overlaps",
                    types=["observation", "experience"],
                    budget="low",
                    max_tokens=2048,
                )
                for r in obs_resp.results or []:
                    observations.append(
                        {
                            "id": str(getattr(r, "id", "")),
                            "type": str(getattr(r, "type", "")),
                            "text": str(getattr(r, "text", "")),
                            "proof_count": getattr(r, "proof_count", None),
                            "tags": list(getattr(r, "tags", None) or []),
                            "occurred_start": str(getattr(r, "occurred_start", "") or ""),
                            "mentioned_at": str(getattr(r, "mentioned_at", "") or ""),
                        }
                    )
            except Exception as exc:  # noqa: BLE001
                logger.warning("Failed to recall observations: %s", exc)
        finally:
            await client.aclose()

        # Verified OpenAPI endpoint: GET /v1/default/banks/{bank_id}/observations/tree
        try:
            async with httpx.AsyncClient(timeout=15.0) as http_client:
                tree_resp = await http_client.get(
                    f"{self.settings.hindsight_base_url.rstrip('/')}/v1/default/banks/{inv_id}/observations/tree",
                    headers={"Authorization": f"Bearer {self.settings.hindsight_api_key}"},
                )
                if tree_resp.status_code == 200:
                    obs_tree = tree_resp.json()
        except Exception as exc:  # noqa: BLE001
            logger.info("observations/tree lookup skipped: %s", exc)

        return {
            "mode": "LIVE_HINDSIGHT",
            "bank_id": inv_id,
            "knowledge_bank_id": knowledge_bank_id(merchant_id),
            "watchlist": watchlist_data,
            "observations": observations,
            "observation_tree": obs_tree,
        }
