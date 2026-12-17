"""Transparent 0-100 composite risk scoring, SKU/courier de-biasing, and 4-band ladder."""

from dataclasses import dataclass, field

from app.schemas.canonical import ActionBand, ReturnEventV1, ScoreComponent


@dataclass
class HindsightMemorySignals:
    """Structured risk & protection signals derived strictly from Hindsight recall/reflect."""

    confirmed_fraud_links: int = 0
    matched_fraud_entity_types: int = 0
    clean_household_links: int = 0
    prior_median_order_value: float | None = None
    prior_item_missing_count: int = 0
    unrelated_sku_defect_accounts: int = 0
    unrelated_hub_tamper_accounts: int = 0
    linked_evidence_summaries: list[str] = field(default_factory=list)


def band_for_score(score: int) -> tuple[ActionBand, str]:
    if score <= 30:
        return (
            "TRUSTED_FAST_TRACK",
            "Approve instant refund immediately to maximize high-LTV customer retention.",
        )
    if score <= 60:
        return (
            "SOFT_VERIFY",
            "Send polite Support request for shipping-label/unboxing photo before refund.",
        )
    if score <= 80:
        return (
            "QC_HOLD",
            "Hold refund pending doorstep QC pickup and warehouse weight/serial check.",
        )
    return (
        "MANUAL_REVIEW",
        "Freeze automated refund and attach Investigator evidence dossier for ops review.",
    )


def compute_composite_score(
    event: ReturnEventV1,
    deterministic_components: list[ScoreComponent],
    memory_signals: HindsightMemorySignals,
) -> tuple[int, ActionBand, str, list[ScoreComponent], list[str]]:
    """Combine deterministic checks + Hindsight memory links + customer-protection de-biasing."""
    breakdown: list[ScoreComponent] = list(deterministic_components)
    protection_badges: list[str] = []

    # 1. Hindsight cross-account confirmed fraud ring linkage
    if memory_signals.confirmed_fraud_links > 0:
        if memory_signals.confirmed_fraud_links >= 2:
            pts = 35
        elif memory_signals.matched_fraud_entity_types >= 2:
            pts = 32
        else:
            pts = 22
        breakdown.append(
            ScoreComponent(
                signal="HINDSIGHT_FRAUD_LINK",
                points=pts,
                reason=(
                    f"Shared hashed device/address/payment matches "
                    f"{memory_signals.confirmed_fraud_links} prior CONFIRMED_FRAUD outcome(s) "
                    f"recalled from Hindsight."
                ),
                source="hindsight_memory",
            )
        )
    elif memory_signals.clean_household_links > 0:
        # Shared hostel/family address with ONLY clean returns -> never penalize!
        breakdown.append(
            ScoreComponent(
                signal="CLEAN_HOUSEHOLD_PROTECTION",
                points=-10,
                reason=(
                    f"Shared address/device has {memory_signals.clean_household_links} clean "
                    f"prior return(s) and zero confirmed fraud (family/hostel protection)."
                ),
                source="customer_protection",
            )
        )
        protection_badges.append("CLEAN HOUSEHOLD OVERLAP — FAMILY PROTECTED")

    # 2. Trust-building escalation: low-value baseline -> >=3x spike + repeat ITEM_MISSING
    median_val = memory_signals.prior_median_order_value
    is_missing_claim = event.claim.reason_code.upper() in {
        "ITEM_MISSING",
        "EMPTY_BOX",
        "MISSING_ACCESSORIES",
    }
    if (
        median_val is not None
        and median_val > 0
        and event.order.value >= 3.0 * median_val
        and is_missing_claim
        and memory_signals.prior_item_missing_count >= 1
    ):
        breakdown.append(
            ScoreComponent(
                signal="VALUE_SPIKE_ESCALATION",
                points=15,
                reason=(
                    f"Order value ({event.order.value:.0f}) is >=3x prior baseline median "
                    f"({median_val:.0f}) alongside repeat ITEM_MISSING claim."
                ),
                source="hindsight_memory",
            )
        )

    # 3. Seller / Bad-Batch SKU De-Biasing (>=3 unrelated accounts reporting SKU defects)
    if memory_signals.unrelated_sku_defect_accounts >= 3:
        breakdown.append(
            ScoreComponent(
                signal="SKU_BAD_BATCH_DEBIAS",
                points=-25,
                reason=(
                    f"{memory_signals.unrelated_sku_defect_accounts} unrelated accounts reported "
                    f"defects on {event.order.sku}; protecting buyer from false fraud accusation."
                ),
                source="customer_protection",
            )
        )
        protection_badges.append("LIKELY SKU DEFECT — PROTECT BUYER")

    # 4. Courier Route Tampering De-Biasing (>=3 unrelated accounts on same hub_code)
    if memory_signals.unrelated_hub_tamper_accounts >= 3 and event.logistics.hub_code:
        breakdown.append(
            ScoreComponent(
                signal="COURIER_ROUTE_DEBIAS",
                points=-20,
                reason=(
                    f"{memory_signals.unrelated_hub_tamper_accounts} unrelated claims share "
                    f"hub {event.logistics.hub_code}; shifting suspicion to logistics route."
                ),
                source="customer_protection",
            )
        )
        protection_badges.append("ROUTE TAMPERING ALERT — INVESTIGATE COURIER")

    raw_total = sum(c.points for c in breakdown)
    final_score = max(0, min(100, raw_total))
    band, recommended_action = band_for_score(final_score)
    return final_score, band, recommended_action, breakdown, protection_badges
