"""Logistics / courier QC pickup adapter (Shiprocket-compatible, clean URL path)."""

import hashlib
from collections.abc import Mapping
from datetime import UTC, datetime
from typing import Any

from app.adapters.base import InboundAdapter
from app.schemas.canonical import ClaimInfo, LogisticsInfo, OrderInfo, ReturnEventV1
from app.security.hashing import hash_raw_identity, hash_serial
from app.security.webhook_auth import get_header_ci, verify_api_key


def _safe_float(val: Any, default: float = 0.0) -> float:
    try:
        return float(val) if val is not None else default
    except (TypeError, ValueError):
        return default


class ShiprocketLogisticsAdapter(InboundAdapter):
    platform_name = "shiprocket"

    def verify_signature(
        self, raw_body: bytes, headers: Mapping[str, str], secret: str
    ) -> bool:
        api_key = get_header_ci(headers, "x-api-key")
        return verify_api_key(api_key, secret)

    def extract_dedupe_key(
        self,
        raw_body: bytes,
        headers: Mapping[str, str],
        payload: dict[str, Any],
        merchant_id: str,
    ) -> str:
        awb = str(payload.get("awb") or payload.get("awb_code") or "")
        status = str(payload.get("current_status") or payload.get("qc_status") or "")
        ts = str(payload.get("current_timestamp") or payload.get("occurred_at") or "")
        if awb and status:
            return f"logistics:{merchant_id}:{awb}:{status}:{ts}"
        return f"logistics:{merchant_id}:{hashlib.sha256(raw_body).hexdigest()}"

    def to_canonical(
        self,
        payload: dict[str, Any],
        headers: Mapping[str, str],
        merchant_id: str,
        master_secret: str,
    ) -> ReturnEventV1:
        order_id = str(
            payload.get("order_id")
            or payload.get("channel_order_id")
            or payload.get("awb")
            or "LOG-ORD-0"
        )
        awb = str(payload.get("awb") or payload.get("awb_code") or order_id)
        qc_status = str(
            payload.get("qc_status")
            or payload.get("current_status")
            or "PICKUP_QC_COMPLETED"
        )
        event_id = f"log_{order_id}_{awb}_{hashlib.sha256(str(payload).encode()).hexdigest()[:6]}"

        # Courier reverse weights may arrive in kg or grams; support both explicitly
        if payload.get("dispatch_weight_g") is not None:
            dispatch_weight_g = _safe_float(payload.get("dispatch_weight_g"), 350.0)
        elif payload.get("forward_weight_kg") is not None:
            dispatch_weight_g = _safe_float(payload.get("forward_weight_kg")) * 1000.0
        else:
            dispatch_weight_g = 350.0

        if payload.get("return_weight_g") is not None:
            return_weight_g: float | None = _safe_float(payload.get("return_weight_g"))
        elif payload.get("reverse_weight_kg") is not None:
            return_weight_g = _safe_float(payload.get("reverse_weight_kg")) * 1000.0
        else:
            return_weight_g = None

        scans = payload.get("scans") or []
        latest_scan = scans[0] if isinstance(scans, list) and scans else {}
        hub_code = str(
            payload.get("hub_code")
            or latest_scan.get("location")
            or "HUB-UNKNOWN"
        )
        courier_partner = str(
            payload.get("courier_name")
            or payload.get("courier_partner")
            or "ReverseLogistics"
        )

        cust_fallback = str(
            payload.get("customer_email") or payload.get("customer_id") or order_id
        )
        dev_src = (
            "web_fingerprintjs" if payload.get("device_fingerprint") else "server_fallback"
        )
        identity_hashes = hash_raw_identity(
            merchant_id=merchant_id,
            master_secret=master_secret,
            customer_id=cust_fallback,
            email=payload.get("customer_email"),
            address=payload.get("pickup_address") or payload.get("customer_address"),
            payment_id=str(payload.get("payment_method") or "prepaid"),
            phone=payload.get("customer_phone"),
            device_id=payload.get("device_fingerprint") or f"awb:{awb}",
            device_source=dev_src,
        )

        qc_notes = str(
            payload.get("qc_fail_reason")
            or payload.get("qc_remarks")
            or payload.get("review_text")
            or f"Reverse pickup QC status: {qc_status}"
        )

        return ReturnEventV1(
            event_id=event_id,
            event_type="qc_completed",
            source_platform="shiprocket",
            merchant_id=merchant_id,
            occurred_at=str(
                payload.get("current_timestamp")
                or payload.get("occurred_at")
                or datetime.now(UTC).isoformat().replace("+00:00", "Z")
            ),
            order=OrderInfo(
                order_id=order_id,
                sku=str(payload.get("sku") or "SKU-LOGISTICS"),
                product_category=str(payload.get("product_category") or "general"),
                value=_safe_float(payload.get("order_value") or payload.get("value"), 1499.0),
                currency=str(payload.get("currency") or "INR").upper(),
                dispatch_weight_g=dispatch_weight_g,
                expected_serial_hash=hash_serial(
                    payload.get("expected_serial"), merchant_id, master_secret
                ),
            ),
            identity_hashes=identity_hashes,
            claim=ClaimInfo(
                reason_code=str(payload.get("reason_code") or "QC_DISCREPANCY").upper(),
                review_text=qc_notes,
                image_phash=payload.get("image_phash"),
                return_weight_g=return_weight_g,
                returned_serial_hash=hash_serial(
                    payload.get("returned_serial") or payload.get("qc_scanned_serial"),
                    merchant_id,
                    master_secret,
                ),
                days_since_delivery=int(payload.get("days_since_delivery") or 3),
            ),
            logistics=LogisticsInfo(
                courier_partner=courier_partner,
                hub_code=hub_code,
                qc_status=qc_status,
            ),
            data_origin="real_webhook",
        )
