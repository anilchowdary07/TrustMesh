"""End-to-end FastAPI integration tests using isolated temp SQLite & offline fixture mode."""

import base64
import hashlib
import hmac
import json
from io import BytesIO
from pathlib import Path

from fastapi.testclient import TestClient
from PIL import Image

from app.config import Settings
from app.main import create_app


def _make_test_client(tmp_path: Path) -> TestClient:
    settings = Settings(
        mock_external_apis=True,
        hindsight_api_key="",
        groq_api_key="",
        database_path=str(tmp_path / "test_returnshield.db"),
    )
    app = create_app(custom_settings=settings, auto_seed=True)
    return TestClient(app)


def test_seeded_scenarios_and_closed_loop_learning(tmp_path: Path) -> None:
    with _make_test_client(tmp_path) as client:
        health = client.get("/health")
        assert health.status_code == 200
        assert health.json()["mode_badge"] == "OFFLINE_FIXTURE_MODE"

        claims_resp = client.get("/v1/claims?merchant_id=demo-store-in")
        assert claims_resp.status_code == 200
        items = {i["event"]["event_id"]: i for i in claims_resp.json()["items"]}

        # 1. Honest VIP -> TRUSTED_FAST_TRACK
        assert items["demo_evt_01_vip"]["decision"]["band"] == "TRUSTED_FAST_TRACK"
        # 2. Clean shared hostel -> FAMILY PROTECTED
        assert any(
            "CLEAN HOUSEHOLD" in b
            for b in items["demo_evt_02b_hostel_b"]["decision"]["protection_badges"]
        )
        # 4. Linked repeat empty-box Account B -> MANUAL_REVIEW
        assert items["demo_evt_04_scam_b"]["decision"]["band"] == "MANUAL_REVIEW"
        assert items["demo_evt_04_scam_b"]["decision"]["score"] >= 81
        # 5d. Bad-batch SKU-402 -> protected by >=3 unrelated reports!
        assert any(
            "SKU DEFECT" in b
            for b in items["demo_evt_05d_sku402_protected"]["decision"]["protection_badges"]
        )
        # 6. Serial swap -> PRODUCT_SERIAL_MISMATCH
        assert any(
            s["signal"] == "PRODUCT_SERIAL_MISMATCH"
            for s in items["demo_evt_06_serial_swap"]["decision"]["score_breakdown"]
        )

        # Live judge test with real browser fingerprint + base64 PNG image
        img = Image.new("RGB", (64, 64), (10, 120, 200))
        buf = BytesIO()
        img.save(buf, format="PNG")
        b64_img = base64.b64encode(buf.getvalue()).decode()

        live_resp = client.post(
            "/v1/claims/live-test",
            json={
                "merchant_id": "demo-store-in",
                "customer_email": "fresh.alias@example.in",
                "shipping_address": "42 MG Rd, Sector 5, Gurugram",
                "browser_visitor_id": "fp_shared_scam_ring_99",
                "sku": "SKU-910-EARBUDS",
                "dispatch_weight_g": 320,
                "return_weight_g": 44,
                "image_base64": b64_img,
            },
        )
        assert live_resp.status_code == 200
        live_dec = live_resp.json()
        assert live_dec["band"] == "MANUAL_REVIEW"
        assert live_dec["score"] >= 81

        # Record verified outcome and inspect memory
        out_resp = client.post(
            "/v1/claims/outcome",
            json={
                "event_id": live_dec["event_id"],
                "merchant_id": "demo-store-in",
                "outcome": "CONFIRMED_FRAUD",
                "notes": "Confirmed via test",
            },
        )
        assert out_resp.status_code == 200
        assert out_resp.json()["watchlist_refreshed"] is True

        mem_resp = client.get("/v1/memory/inspector?merchant_id=demo-store-in")
        assert mem_resp.status_code == 200
        assert len(mem_resp.json()["cluster_graph"]["nodes"]) > 0


def test_webhooks_adapters_roi_and_benchmark_empty_state(tmp_path: Path) -> None:
    with _make_test_client(tmp_path) as client:
        # Shopify webhook: reject invalid HMAC, accept valid HMAC, ignore duplicate
        shop_body = json.dumps({"order_id": "SHP-77", "email": "s@ex.com"}).encode()
        bad_shop = client.post(
            "/webhooks/shopify/demo-store-in",
            content=shop_body,
            headers={"X-Shopify-Hmac-Sha256": "invalid"},
        )
        assert bad_shop.status_code == 401

        sig = base64.b64encode(
            hmac.new(b"dev-shopify-secret", shop_body, hashlib.sha256).digest()
        ).decode()
        ok_shop = client.post(
            "/webhooks/shopify/demo-store-in",
            content=shop_body,
            headers={
                "X-Shopify-Hmac-Sha256": sig,
                "X-Shopify-Webhook-Id": "wh-77",
            },
        )
        assert ok_shop.status_code == 200
        assert ok_shop.json()["status"] == "accepted"

        dup_shop = client.post(
            "/webhooks/shopify/demo-store-in",
            content=shop_body,
            headers={
                "X-Shopify-Hmac-Sha256": sig,
                "X-Shopify-Webhook-Id": "wh-77",
            },
        )
        assert dup_shop.status_code == 200
        assert dup_shop.json()["status"] == "duplicate_ignored"

        # WooCommerce unsigned ping probe passes cleanly
        wc_ping = client.post(
            "/webhooks/woocommerce/demo-store-in",
            json={"webhook_id": 12},
        )
        assert wc_ping.status_code == 200
        assert wc_ping.json()["status"] == "pong"

        # Logistics tracking route
        log_resp = client.post(
            "/webhooks/logistics/tracking/demo-store-in",
            json={"awb": "AWB-1", "order_id": "ORD-L1"},
            headers={"x-api-key": "dev-logistics-key"},
        )
        assert log_resp.status_code == 200
        assert log_resp.json()["status"] == "accepted"

        # Auto-mapper + ROI + Live KPIs + Benchmarks
        map_resp = client.post(
            "/v1/adapters/auto-map",
            json={
                "merchant_id": "custom-m1",
                "sample_payload": {
                    "order_number": "C-10",
                    "sku": "SKU-1",
                    "amount": 500,
                    "reason": "DAMAGED",
                    "email": "a@b.com",
                    "address": "1 Main St",
                },
            },
        )
        assert map_resp.status_code == 200
        assert map_resp.json()["preview_event"]["order"]["order_id"] == "C-10"

        roi_resp = client.post("/v1/roi/estimate", json={"monthly_orders": 5000, "aov": 1500})
        assert roi_resp.status_code == 200
        assert roi_resp.json()["net_annual_roi_impact"] > 0

        kpi_resp = client.get("/v1/roi/live-kpis?merchant_id=demo-store-in")
        assert kpi_resp.status_code == 200
        assert kpi_resp.json()["total_events"] >= 10

        bench_resp = client.get("/v1/benchmarks/latest")
        assert bench_resp.status_code == 200
        assert bench_resp.json()["status"] in ("not_run", "ready")
