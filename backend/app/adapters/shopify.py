"""Shopify webhook adapter (returns/request, returns/process, refunds/create)."""

import hashlib
from collections.abc import Mapping
from datetime import UTC, datetime
from typing import Any

from app.adapters.base import InboundAdapter
from app.schemas.canonical import (
    ClaimInfo,
    EventType,
    LogisticsInfo,
    OrderInfo,
    ReturnEventV1,
)
from app.security.hashing import hash_raw_identity, hash_serial
from app.security.webhook_auth import get_header_ci, verify_shopify_hmac

_TOPIC_EVENT_MAP: dict[str, EventType] = {
    "returns/request": "return_requested",
    "returns/process": "qc_completed",
    "refunds/create": "refund_disputed",
}


def _safe_float(val: Any, default: float = 0.0) -> float:
    try:
        return float(val) if val is not None else default
    except (TypeError, ValueError):
        return default


def _safe_int(val: Any, default: int = 1) -> int:
    try:
        return int(val) if val is not None else default
    except (TypeError, ValueError):
        return default


class ShopifyAdapter(InboundAdapter):
    platform_name = "shopify"

    def verify_signature(
        self, raw_body: bytes, headers: Mapping[str, str], secret: str
    ) -> bool:
        sig = get_header_ci(headers, "X-Shopify-Hmac-Sha256")
        return verify_shopify_hmac(raw_body, sig, secret)

    def extract_dedupe_key(
        self,
        raw_body: bytes,
        headers: Mapping[str, str],
        payload: dict[str, Any],
        merchant_id: str,
    ) -> str:
        webhook_id = get_header_ci(headers, "X-Shopify-Webhook-Id")
        if webhook_id:
            return f"shopify:{merchant_id}:{webhook_id.strip()}"
        body_hash = hashlib.sha256(raw_body).hexdigest()
        return f"shopify:{merchant_id}:sha256:{body_hash}"

    def to_canonical(
        self,
        payload: dict[str, Any],
        headers: Mapping[str, str],
        merchant_id: str,
        master_secret: str,
    ) -> ReturnEventV1:
        topic = (get_header_ci(headers, "X-Shopify-Topic") or "returns/request").lower().strip()
        event_type: EventType = _TOPIC_EVENT_MAP.get(topic, "return_requested")
        shop_domain = get_header_ci(headers, "X-Shopify-Shop-Domain") or "shopify-store"

        webhook_id = get_header_ci(headers, "X-Shopify-Webhook-Id")
        order_obj = payload.get("order") or payload
        order_id = str(
            payload.get("order_id")
            or order_obj.get("name")
            or order_obj.get("id")
            or f"SHP-{hashlib.sha256(str(payload).encode()).hexdigest()[:8]}"
        )
        event_id = f"shp_{webhook_id or order_id}_{topic.replace('/', '_')}"

        line_items = (
            payload.get("return_line_items")
            or payload.get("refund_line_items")
            or order_obj.get("line_items")
            or []
        )
        first_item = line_items[0] if isinstance(line_items, list) and line_items else {}
        item_nested = first_item.get("line_item") if isinstance(first_item, dict) else None
        item_data = item_nested if isinstance(item_nested, dict) else first_item

        sku = str(
            payload.get("sku")
            or item_data.get("sku")
            or item_data.get("variant_id")
            or "SKU-SHOPIFY-UNKNOWN"
        )
        product_category = str(
            payload.get("product_category")
            or item_data.get("product_type")
            or "apparel_and_accessories"
        )
        value = _safe_float(
            payload.get("total_refund_amount")
            or payload.get("total_price")
            or order_obj.get("total_price")
            or item_data.get("price"),
            0.0,
        )
        currency = str(
            payload.get("currency") or order_obj.get("currency") or "INR"
        ).upper()
        dispatch_weight_g = _safe_float(
            payload.get("dispatch_weight_g")
            or item_data.get("grams")
            or order_obj.get("total_weight"),
            300.0,
        )

        customer = payload.get("customer") or order_obj.get("customer") or {}
        shipping_addr = (
            payload.get("shipping_address")
            or order_obj.get("shipping_address")
            or customer.get("default_address")
            or {}
        )
        addr_str = ", ".join(
            str(p)
            for p in [
                shipping_addr.get("address1"),
                shipping_addr.get("address2"),
                shipping_addr.get("city"),
                shipping_addr.get("province"),
                shipping_addr.get("zip"),
            ]
            if p
        )
        phone = (
            payload.get("phone")
            or shipping_addr.get("phone")
            or customer.get("phone")
            or order_obj.get("phone")
        )
        email = payload.get("email") or customer.get("email") or order_obj.get("email")
        payment_id = (
            payload.get("payment_reference")
            or (order_obj.get("payment_gateway_names") or ["shopify_payments"])[0]
        )
        client_details = order_obj.get("client_details") or {}
        device_id = (
            payload.get("device_fingerprint")
            or client_details.get("browser_ip")
            or f"shop:{shop_domain}:{customer.get('id', 'guest')}"
        )

        dev_src = (
            "web_fingerprintjs" if payload.get("device_fingerprint") else "server_fallback"
        )
        identity_hashes = hash_raw_identity(
            merchant_id=merchant_id,
            master_secret=master_secret,
            customer_id=str(customer.get("id") or email or order_id),
            email=email,
            address=addr_str or None,
            payment_id=str(payment_id),
            phone=phone,
            device_id=str(device_id),
            device_source=dev_src,
        )

        reason_code = str(
            first_item.get("return_reason")
            or payload.get("reason_code")
            or payload.get("reason")
            or "DEFECTIVE"
        ).upper()
        review_text = str(
            first_item.get("return_reason_note")
            or payload.get("note")
            or payload.get("review_text")
            or ""
        )
        return_weight_g = (
            _safe_float(payload.get("return_weight_g"))
            if payload.get("return_weight_g") is not None
            else None
        )
        occurred_at = str(
            payload.get("created_at")
            or payload.get("occurred_at")
            or datetime.now(UTC).isoformat().replace("+00:00", "Z")
        )

        return ReturnEventV1(
            event_id=event_id,
            event_type=event_type,
            source_platform="shopify",
            merchant_id=merchant_id,
            occurred_at=occurred_at,
            order=OrderInfo(
                order_id=order_id,
                sku=sku,
                product_category=product_category,
                value=value,
                currency=currency,
                dispatch_weight_g=dispatch_weight_g,
                expected_serial_hash=hash_serial(
                    payload.get("expected_serial"), merchant_id, master_secret
                ),
            ),
            identity_hashes=identity_hashes,
            claim=ClaimInfo(
                reason_code=reason_code,
                review_text=review_text,
                image_phash=payload.get("image_phash"),
                return_weight_g=return_weight_g,
                returned_serial_hash=hash_serial(
                    payload.get("returned_serial"), merchant_id, master_secret
                ),
                days_since_delivery=_safe_int(payload.get("days_since_delivery"), 2),
            ),
            logistics=LogisticsInfo(
                courier_partner=payload.get("courier_partner"),
                hub_code=payload.get("hub_code"),
                qc_status=payload.get("qc_status"),
            ),
            data_origin="real_webhook",
        )
