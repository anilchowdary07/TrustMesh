"""WooCommerce webhook adapter with ping pass-through and body-hash deduplication."""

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
from app.security.webhook_auth import get_header_ci, verify_woocommerce_hmac


def _safe_float(val: Any, default: float = 0.0) -> float:
    try:
        return float(val) if val is not None else default
    except (TypeError, ValueError):
        return default


def _extract_meta(meta_data: Any, key: str) -> Any:
    if not isinstance(meta_data, list):
        return None
    for entry in meta_data:
        if isinstance(entry, dict) and entry.get("key") == key:
            return entry.get("value")
    return None


class WooCommerceAdapter(InboundAdapter):
    platform_name = "woocommerce"

    @staticmethod
    def is_ping_probe(headers: Mapping[str, str], payload: dict[str, Any]) -> bool:
        """WooCommerce sends unsigned webhook_id ping probes without X-WC-Webhook-Topic."""
        topic = get_header_ci(headers, "X-WC-Webhook-Topic")
        return topic is None and "webhook_id" in payload

    def verify_signature(
        self, raw_body: bytes, headers: Mapping[str, str], secret: str
    ) -> bool:
        sig = get_header_ci(headers, "X-WC-Webhook-Signature")
        return verify_woocommerce_hmac(raw_body, sig, secret)

    def extract_dedupe_key(
        self,
        raw_body: bytes,
        headers: Mapping[str, str],
        payload: dict[str, Any],
        merchant_id: str,
    ) -> str:
        """Deduplicate on sha256(topic + ':' + raw_body) to avoid WC delivery-ID collisions."""
        topic = (get_header_ci(headers, "X-WC-Webhook-Topic") or "order.updated").strip().lower()
        composite = topic.encode("utf-8") + b":" + raw_body
        digest = hashlib.sha256(composite).hexdigest()
        return f"woocommerce:{merchant_id}:{digest}"

    def to_canonical(
        self,
        payload: dict[str, Any],
        headers: Mapping[str, str],
        merchant_id: str,
        master_secret: str,
    ) -> ReturnEventV1:
        topic = (get_header_ci(headers, "X-WC-Webhook-Topic") or "order.updated").lower()
        event_type: EventType = (
            "refund_disputed" if "refund" in topic else "return_requested"
        )

        order_id = str(payload.get("order_id") or payload.get("id") or "WC-ORDER-0")
        body_hash = hashlib.sha256(str(payload).encode("utf-8")).hexdigest()[:10]
        event_id = f"wc_{order_id}_{body_hash}"

        line_items = payload.get("line_items") or []
        first_item = line_items[0] if isinstance(line_items, list) and line_items else {}
        meta = payload.get("meta_data")

        sku = str(
            payload.get("sku")
            or first_item.get("sku")
            or first_item.get("product_id")
            or "SKU-WC-DEFAULT"
        )
        value = _safe_float(
            payload.get("amount") or payload.get("total") or first_item.get("total"), 0.0
        )
        currency = str(payload.get("currency") or "INR").upper()
        dispatch_weight_g = _safe_float(
            payload.get("dispatch_weight_g")
            or _extract_meta(meta, "_dispatch_weight_g")
            or first_item.get("weight"),
            350.0,
        )
        return_weight_g_raw = payload.get("return_weight_g") or _extract_meta(
            meta, "_return_weight_g"
        )
        return_weight_g = (
            _safe_float(return_weight_g_raw) if return_weight_g_raw is not None else None
        )

        billing = payload.get("billing") or {}
        shipping = payload.get("shipping") or billing
        addr_str = ", ".join(
            str(p)
            for p in [
                shipping.get("address_1"),
                shipping.get("address_2"),
                shipping.get("city"),
                shipping.get("state"),
                shipping.get("postcode"),
            ]
            if p
        )
        device_fp = _extract_meta(meta, "_device_fingerprint") or payload.get(
            "customer_ip_address"
        )

        dev_src = (
            "web_fingerprintjs"
            if _extract_meta(meta, "_device_fingerprint")
            else "server_fallback"
        )
        identity_hashes = hash_raw_identity(
            merchant_id=merchant_id,
            master_secret=master_secret,
            customer_id=str(payload.get("customer_id") or billing.get("email") or order_id),
            email=billing.get("email"),
            address=addr_str or None,
            payment_id=str(
                payload.get("transaction_id")
                or payload.get("payment_method")
                or "wc_cod"
            ),
            phone=billing.get("phone"),
            device_id=str(device_fp or f"wc_ua_{payload.get('customer_user_agent', 'na')}"),
            device_source=dev_src,
        )

        reason_code = str(
            payload.get("reason_code")
            or _extract_meta(meta, "_return_reason_code")
            or "DAMAGED_IN_TRANSIT"
        ).upper()
        review_text = str(
            payload.get("reason")
            or payload.get("customer_note")
            or payload.get("review_text")
            or ""
        )

        return ReturnEventV1(
            event_id=event_id,
            event_type=event_type,
            source_platform="woocommerce",
            merchant_id=merchant_id,
            occurred_at=str(
                payload.get("date_created_gmt")
                or payload.get("date_created")
                or datetime.now(UTC).isoformat().replace("+00:00", "Z")
            ),
            order=OrderInfo(
                order_id=order_id,
                sku=sku,
                product_category=str(payload.get("product_category") or "ecommerce"),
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
                days_since_delivery=int(payload.get("days_since_delivery") or 2),
            ),
            logistics=LogisticsInfo(
                courier_partner=str(
                    payload.get("courier_partner")
                    or _extract_meta(meta, "_courier_partner")
                    or "WooLogistics"
                ),
                hub_code=payload.get("hub_code") or _extract_meta(meta, "_hub_code"),
                qc_status=payload.get("qc_status"),
            ),
            data_origin="real_webhook",
        )
