"""Tests for Shopify, WooCommerce, Shiprocket logistics, Custom, and Outbound adapters."""

import base64
import hashlib
import hmac
import json

from app.adapters.custom import CustomStoreAdapter
from app.adapters.outbound import SignedErpCallbackAdapter, SlackOpsAlertAdapter
from app.adapters.schema_mapper import apply_schema_map, extract_dot_path
from app.adapters.shiprocket import ShiprocketLogisticsAdapter
from app.adapters.shopify import ShopifyAdapter
from app.adapters.woocommerce import WooCommerceAdapter
from app.main import create_app
from app.schemas.canonical import DecisionResult, SchemaMappingSpec, StatelessComparison


def _b64_hmac(raw: bytes, secret: str) -> str:
    return base64.b64encode(hmac.new(secret.encode(), raw, hashlib.sha256).digest()).decode()


def test_shopify_hmac_and_dedupe() -> None:
    adapter = ShopifyAdapter()
    body = json.dumps({"order_id": "SHP-1", "email": "a@b.com", "total_price": "1999"}).encode()
    sig = _b64_hmac(body, "shop-secret")
    headers = {
        "x-shopify-hmac-sha256": sig,  # lowercase to test case-insensitivity
        "X-Shopify-Webhook-Id": "wh-991",
        "X-Shopify-Topic": "returns/request",
    }
    assert adapter.verify_signature(body, headers, "shop-secret") is True
    assert adapter.verify_signature(body, headers, "wrong-secret") is False
    assert adapter.extract_dedupe_key(body, headers, {}, "m1") == "shopify:m1:wh-991"

    event = adapter.to_canonical(json.loads(body), headers, "m1", "master-salt")
    assert event.source_platform == "shopify"
    assert event.order.order_id == "SHP-1"
    assert event.identity_hashes.customer_hash.startswith("hmac_")


def test_woocommerce_ping_hmac_and_body_hash_dedupe() -> None:
    adapter = WooCommerceAdapter()
    assert adapter.is_ping_probe({}, {"webhook_id": 42}) is True
    assert (
        adapter.is_ping_probe({"X-WC-Webhook-Topic": "order.updated"}, {"webhook_id": 42})
        is False
    )

    body1 = json.dumps({"id": 10, "total": "900"}).encode()
    body2 = json.dumps({"id": 11, "total": "950"}).encode()
    headers = {
        "X-WC-Webhook-Topic": "order.refunded",
        "X-WC-Webhook-Delivery-ID": "same-second-collision-id",
        "X-WC-Webhook-Signature": _b64_hmac(body1, "wc-secret"),
    }
    assert adapter.verify_signature(body1, headers, "wc-secret") is True
    k1 = adapter.extract_dedupe_key(body1, headers, {}, "m1")
    k2 = adapter.extract_dedupe_key(body2, headers, {}, "m1")
    assert k1 != k2  # dedupes on topic + raw_body, not Delivery-ID


def test_shiprocket_url_has_no_banned_words_and_maps_qc() -> None:
    app = create_app(auto_seed=False)
    logistics_paths = [
        p for p in app.openapi()["paths"].keys() if "logistics" in p
    ]
    assert logistics_paths == ["/webhooks/logistics/tracking/{merchant_id}"]
    for p in logistics_paths:
        lower = p.lower()
        for banned in ("shiprocket", "kartrocket", "/sr", "/kr"):
            assert banned not in lower

    adapter = ShiprocketLogisticsAdapter()
    assert adapter.verify_signature(b"{}", {"x-api-key": "k1"}, "k1") is True
    assert adapter.verify_signature(b"{}", {"x-api-key": "bad"}, "k1") is False

    ev = adapter.to_canonical(
        {
            "awb": "AWB123",
            "order_id": "ORD-9",
            "forward_weight_kg": 0.4,
            "reverse_weight_kg": 0.05,
            "hub_code": "BLR-HUB-02",
            "qc_status": "QC_FAILED",
        },
        {},
        "m1",
        "master-salt",
    )
    assert ev.order.dispatch_weight_g == 400.0
    assert ev.claim.return_weight_g == 50.0
    assert ev.logistics.hub_code == "BLR-HUB-02"


def test_custom_dot_path_mapper_and_outbound_signatures() -> None:
    spec = SchemaMappingSpec(
        event_id_path="meta.id",
        order_id_path="order.ref",
        sku_path="items.0.sku",
        value_path="items.0.price",
        reason_code_path="claim.code",
        customer_id_path="buyer.email",
        address_path="buyer.addr",
    )
    sample = {
        "meta": {"id": "ev-5"},
        "order": {"ref": "ORD-55"},
        "items": [{"sku": "SKU-X", "price": 1200}],
        "claim": {"code": "DEFECTIVE"},
        "buyer": {"email": "u@example.com", "addr": "10 Main St"},
    }
    assert extract_dot_path(sample, "items.0.sku") == "SKU-X"
    ev = apply_schema_map(sample, spec, merchant_id="m1", master_secret="salt")
    assert ev.order.order_id == "ORD-55"
    assert ev.order.sku == "SKU-X"

    custom = CustomStoreAdapter(saved_spec=spec)
    ev2 = custom.to_canonical(sample, {}, "m1", "salt")
    assert ev2.event_id == "ev-5"

    dec = DecisionResult(
        event_id="ev-5",
        merchant_id="m1",
        order_id="ORD-55",
        score=88,
        band="MANUAL_REVIEW",
        recommended_action="Freeze",
        hindsight_narrative="Evidence summary",
        stateless_ai_comparison=StatelessComparison(
            decision="AUTO_APPROVE_REFUND", reason="Isolated"
        ),
        mode_badge="OFFLINE_FIXTURE_MODE",
        evaluated_at="2026-12-17T00:00:00Z",
    )
    erp_req = SignedErpCallbackAdapter().build_signed_request(dec, ev, "out-secret")
    assert "X-ReturnShield-Signature" in erp_req["headers"]
    slack = SlackOpsAlertAdapter().build_payload(dec, ev)
    assert slack["blocks"][2]["type"] == "actions"
