"""Deterministic physical & textual checks run before LLM/Hindsight (0 LLM tokens)."""

import re
from dataclasses import dataclass
from difflib import SequenceMatcher

from app.schemas.canonical import ReturnEventV1, ScoreComponent
from app.scoring.image_hash import phash_hamming_distance


@dataclass(frozen=True)
class HistoricalOrderArtifact:
    order_id: str
    customer_hash: str
    image_phash: str | None = None
    review_text: str = ""


def _normalize_text_tokens(text: str) -> set[str]:
    cleaned = re.sub(r"[^\w\s]", " ", text.lower())
    return {t for t in cleaned.split() if len(t) > 1}


def text_similarity(a: str, b: str) -> float:
    """Compute max of token Jaccard and SequenceMatcher ratio for near-duplicate detection."""
    a_clean = re.sub(r"\s+", " ", a.strip().lower())
    b_clean = re.sub(r"\s+", " ", b.strip().lower())
    if len(a_clean) < 15 or len(b_clean) < 15:
        return 0.0
    seq_ratio = SequenceMatcher(None, a_clean, b_clean).ratio()
    tok_a = _normalize_text_tokens(a_clean)
    tok_b = _normalize_text_tokens(b_clean)
    jaccard = (len(tok_a & tok_b) / len(tok_a | tok_b)) if (tok_a and tok_b) else 0.0
    return max(seq_ratio, jaccard)


def run_deterministic_checks(
    event: ReturnEventV1,
    prior_artifacts: list[HistoricalOrderArtifact],
) -> list[ScoreComponent]:
    """Evaluate weight discrepancy, pHash reuse, serial/IMEI swap, and duplicate text."""
    components: list[ScoreComponent] = []

    # 1. Weight discrepancy check
    dispatch_g = event.order.dispatch_weight_g
    return_g = event.claim.return_weight_g
    if return_g is not None and dispatch_g > 0:
        delta_g = abs(dispatch_g - return_g)
        threshold_g = max(30.0, 0.15 * dispatch_g)
        if delta_g > threshold_g:
            ratio = min(1.0, delta_g / dispatch_g)
            points = 25 + min(10, round(ratio * 10))
            components.append(
                ScoreComponent(
                    signal="WEIGHT_DISCREPANCY",
                    points=points,
                    reason=(
                        f"Dispatched {dispatch_g:.0f}g vs returned {return_g:.0f}g "
                        f"(delta {delta_g:.0f}g > threshold {threshold_g:.0f}g)."
                    ),
                    source="deterministic",
                )
            )

    # 2. Perceptual image hash reuse on a different order
    if event.claim.image_phash:
        for prior in prior_artifacts:
            if not prior.image_phash or prior.order_id == event.order.order_id:
                continue
            try:
                dist = phash_hamming_distance(event.claim.image_phash, prior.image_phash)
            except ValueError:
                continue
            if dist <= 6:
                components.append(
                    ScoreComponent(
                        signal="IMAGE_PHASH_REUSE",
                        points=28,
                        reason=(
                            f"Submitted image pHash matches prior order {prior.order_id} "
                            f"(Hamming distance {dist} <= 6)."
                        ),
                        source="deterministic",
                    )
                )
                break

    # 3. Returned electronics product serial/IMEI mismatch (product unit swap, NOT buyer phone!)
    expected_ser = event.order.expected_serial_hash
    returned_ser = event.claim.returned_serial_hash
    if expected_ser and returned_ser and expected_ser != returned_ser:
        components.append(
            ScoreComponent(
                signal="PRODUCT_SERIAL_MISMATCH",
                points=40,
                reason=(
                    "Warehouse QC product serial/IMEI hash does not match dispatched unit serial."
                ),
                source="deterministic",
            )
        )

    # 4. Near-duplicate review/claim text across distinct customer_hash accounts
    if event.claim.review_text.strip():
        for prior in prior_artifacts:
            if prior.customer_hash == event.identity_hashes.customer_hash:
                continue
            sim = text_similarity(event.claim.review_text, prior.review_text)
            if sim >= 0.80:
                components.append(
                    ScoreComponent(
                        signal="DUPLICATE_CLAIM_TEXT",
                        points=15,
                        reason=(
                            f"Claim narrative has {sim:.0%} similarity to unrelated order "
                            f"{prior.order_id}."
                        ),
                        source="deterministic",
                    )
                )
                break

    return components
