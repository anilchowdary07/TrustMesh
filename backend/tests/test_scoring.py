"""Tests for deterministic physical/pHash checks, SKU/hub de-biasing, and 4-band scoring."""

from io import BytesIO

from PIL import Image, ImageDraw

from app.schemas.canonical import (
    ClaimInfo,
    IdentityHashes,
    LogisticsInfo,
    OrderInfo,
    ReturnEventV1,
)
from app.scoring.composite import HindsightMemorySignals, compute_composite_score
from app.scoring.deterministic import HistoricalOrderArtifact, run_deterministic_checks
from app.scoring.image_hash import compute_phash_from_bytes


def _make_event(**overrides) -> ReturnEventV1:
    base = {
        "event_id": "evt-1",
        "event_type": "return_requested",
        "source_platform": "custom",
        "merchant_id": "m1",
        "occurred_at": "2026-12-17T00:00:00Z",
        "order": OrderInfo(
            order_id="ORD-1",
            sku="SKU-910",
            value=3499.0,
            dispatch_weight_g=320.0,
            expected_serial_hash="ser_expected_1",
        ),
        "identity_hashes": IdentityHashes(
            customer_hash="hmac_cust_1",
            addr_hash="hmac_addr_1",
            payment_hash="hmac_pay_1",
            phone_hash="hmac_phone_1",
            device_hash="hmac_dev_1",
        ),
        "claim": ClaimInfo(
            reason_code="ITEM_MISSING",
            review_text="Opened outer box and the earbuds charging case was completely missing.",
            return_weight_g=318.0,
            returned_serial_hash="ser_expected_1",
            days_since_delivery=1,
        ),
        "logistics": LogisticsInfo(hub_code="DEL-HUB-01"),
    }
    base.update(overrides)
    return ReturnEventV1(**base)


def _sample_rgba_png_bytes() -> bytes:
    img = Image.new("RGBA", (128, 128), (240, 240, 240, 0))
    draw = ImageDraw.Draw(img)
    draw.rectangle([20, 20, 108, 108], fill=(30, 60, 180, 255))
    draw.line([20, 20, 108, 108], fill=(255, 255, 255, 255), width=6)
    buf = BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def test_deterministic_weight_phash_serial_and_text_checks() -> None:
    phash = compute_phash_from_bytes(_sample_rgba_png_bytes())
    event = _make_event(
        claim=ClaimInfo(
            reason_code="ITEM_MISSING",
            review_text="Opened outer box and the earbuds charging case was completely missing.",
            image_phash=phash,
            return_weight_g=45.0,  # large weight discrepancy
            returned_serial_hash="ser_swapped_999",  # serial mismatch
            days_since_delivery=1,
        )
    )
    priors = [
        HistoricalOrderArtifact(
            order_id="ORD-0",
            customer_hash="hmac_other_cust",
            image_phash=phash,
            review_text="Opened outer box and the earbuds charging case was completely missing.",
        )
    ]
    comps = run_deterministic_checks(event, priors)
    signals = {c.signal for c in comps}
    assert "WEIGHT_DISCREPANCY" in signals
    assert "IMAGE_PHASH_REUSE" in signals
    assert "PRODUCT_SERIAL_MISMATCH" in signals
    assert "DUPLICATE_CLAIM_TEXT" in signals


def test_composite_scoring_household_protection_and_sku_debias() -> None:
    ev = _make_event()
    # Clean household overlap only -> protected, TRUSTED_FAST_TRACK
    score, band, _, _, badges = compute_composite_score(
        ev,
        [],
        HindsightMemorySignals(clean_household_links=2),
    )
    assert score == 0
    assert band == "TRUSTED_FAST_TRACK"
    assert "CLEAN HOUSEHOLD OVERLAP — FAMILY PROTECTED" in badges

    # Weight delta (+33) + 3 unrelated SKU defect reports (-25) -> buyer protected!
    ev_defect = _make_event(
        claim=ClaimInfo(reason_code="DEFECTIVE", return_weight_g=200.0, days_since_delivery=2)
    )
    det = run_deterministic_checks(ev_defect, [])
    score2, band2, _, _, badges2 = compute_composite_score(
        ev_defect,
        det,
        HindsightMemorySignals(unrelated_sku_defect_accounts=3),
    )
    assert score2 < 30
    assert band2 == "TRUSTED_FAST_TRACK"
    assert "LIKELY SKU DEFECT — PROTECT BUYER" in badges2


def test_composite_fraud_link_and_route_tampering_debias() -> None:
    ev = _make_event(
        order=OrderInfo(order_id="ORD-2", sku="SKU-910", value=9000.0, dispatch_weight_g=320.0),
        claim=ClaimInfo(reason_code="ITEM_MISSING", return_weight_g=45.0, days_since_delivery=1),
    )
    det = run_deterministic_checks(ev, [])
    score, band, _, _, _ = compute_composite_score(
        ev,
        det,
        HindsightMemorySignals(
            confirmed_fraud_links=2,
            prior_median_order_value=1500.0,
            prior_item_missing_count=1,
        ),
    )
    assert score >= 81
    assert band == "MANUAL_REVIEW"

    # Courier route tampering de-bias
    _, _, _, _, hub_badges = compute_composite_score(
        ev,
        det,
        HindsightMemorySignals(unrelated_hub_tamper_accounts=3),
    )
    assert "ROUTE TAMPERING ALERT — INVESTIGATE COURIER" in hub_badges
