"""Zero-code webhook schema mapper: one-time Groq extraction -> pure Python transform."""

import hashlib
import json
import re
from datetime import UTC, datetime
from typing import Any

from groq import AsyncGroq

from app.schemas.canonical import (
    ClaimInfo,
    LogisticsInfo,
    OrderInfo,
    ReturnEventV1,
    SchemaMappingSpec,
)
from app.security.hashing import hash_raw_identity


def extract_dot_path(payload: dict[str, Any], dot_path: str | None) -> Any:
    """Safely resolve dot/bracket paths like 'items.0.sku' or 'items[0].sku'."""
    if not dot_path:
        return None
    normalized = re.sub(r"\[(\d+)\]", r".\1", dot_path.strip())
    cur: Any = payload
    for part in normalized.split("."):
        if not part:
            continue
        if isinstance(cur, dict):
            if part not in cur:
                return None
            cur = cur[part]
        elif isinstance(cur, list):
            if not part.isdigit():
                return None
            idx = int(part)
            if idx < 0 or idx >= len(cur):
                return None
            cur = cur[idx]
        else:
            return None
    return cur


def _flatten_keys(obj: Any, prefix: str = "") -> list[str]:
    keys: list[str] = []
    if isinstance(obj, dict):
        for k, v in obj.items():
            path = f"{prefix}.{k}" if prefix else str(k)
            keys.append(path)
            keys.extend(_flatten_keys(v, path))
    elif isinstance(obj, list) and obj:
        keys.extend(_flatten_keys(obj[0], f"{prefix}.0" if prefix else "0"))
    return keys


def _heuristic_schema_map(sample_payload: dict[str, Any]) -> SchemaMappingSpec:
    """Deterministic key-matching fallback when Groq is not configured (offline/test mode)."""
    paths = _flatten_keys(sample_payload)

    def find_first(candidates: list[str], default: str | None = None) -> str | None:
        for cand in candidates:
            for p in paths:
                leaf = p.split(".")[-1].lower()
                if leaf == cand or cand in leaf:
                    return p
        return default

    return SchemaMappingSpec(
        event_id_path=find_first(["event_id", "webhook_id", "id"], "id") or "id",
        order_id_path=find_first(["order_id", "order_number", "order_no", "id"], "order_id")
        or "order_id",
        sku_path=find_first(["sku", "item_sku", "product_code", "product_id"], "sku") or "sku",
        product_category_path=find_first(["category", "product_category", "product_type"]),
        value_path=find_first(["value", "amount", "total", "price", "refund_amount"], "amount")
        or "amount",
        currency_path=find_first(["currency", "currency_code"]),
        dispatch_weight_g_path=find_first(["dispatch_weight_g", "weight_grams", "weight"]),
        return_weight_g_path=find_first(["return_weight_g", "received_weight_g", "qc_weight"]),
        reason_code_path=find_first(["reason_code", "return_reason", "reason"], "reason")
        or "reason",
        review_text_path=find_first(["review_text", "comment", "note", "description"]),
        days_since_delivery_path=find_first(["days_since_delivery", "days_elapsed"]),
        customer_id_path=find_first(
            ["customer_email", "email", "customer_id", "buyer_id", "user_id"], "customer_id"
        )
        or "customer_id",
        address_path=find_first(
            ["shipping_address", "address", "delivery_address", "street"], "address"
        )
        or "address",
        payment_id_path=find_first(["payment_token", "payment_id", "card_last4", "payment_method"]),
        phone_path=find_first(["phone", "mobile", "phone_number"]),
        device_id_path=find_first(["device_fingerprint", "device_id", "visitor_id", "ip"]),
        hub_code_path=find_first(["hub_code", "hub", "facility_code"]),
        courier_partner_path=find_first(["courier_partner", "carrier", "courier"]),
        occurred_at_path=find_first(["occurred_at", "created_at", "timestamp"]),
    )


async def generate_schema_mapping(
    sample_payload: dict[str, Any],
    *,
    groq_api_key: str,
    groq_model: str,
    mock_external_apis: bool,
) -> tuple[SchemaMappingSpec, str]:
    """Use Groq ONCE to produce a deterministic dot-path SchemaMappingSpec."""
    if mock_external_apis or not groq_api_key.strip():
        return _heuristic_schema_map(sample_payload), "deterministic_offline_mapper"

    client = AsyncGroq(api_key=groq_api_key)
    prompt = (
        "You are a strict JSON schema mapper for ReturnShield.\n"
        "Given the sample webhook JSON below, map its fields to dot-paths for "
        "ReturnShield's canonical schema.\n"
        "Return ONLY valid JSON matching these keys:\n"
        "{\n"
        '  "event_id_path": "...",\n'
        '  "order_id_path": "...",\n'
        '  "sku_path": "...",\n'
        '  "product_category_path": null or "...",\n'
        '  "value_path": "...",\n'
        '  "currency_path": null or "...",\n'
        '  "dispatch_weight_g_path": null or "...",\n'
        '  "return_weight_g_path": null or "...",\n'
        '  "reason_code_path": "...",\n'
        '  "review_text_path": null or "...",\n'
        '  "days_since_delivery_path": null or "...",\n'
        '  "customer_id_path": "...",\n'
        '  "address_path": "...",\n'
        '  "payment_id_path": null or "...",\n'
        '  "phone_path": null or "...",\n'
        '  "device_id_path": null or "...",\n'
        '  "hub_code_path": null or "...",\n'
        '  "courier_partner_path": null or "...",\n'
        '  "occurred_at_path": null or "..."\n'
        "}\n"
        "Use dot notation (e.g. 'items.0.sku'). Do not invent values—only output paths "
        "present in the sample JSON.\n\n"
        f"Sample JSON:\n{json.dumps(sample_payload, indent=2)}"
    )
    extra_kwargs: dict[str, Any] = {}
    if "gpt-oss" in groq_model or "qwen" in groq_model:
        extra_kwargs["reasoning_effort"] = "low"

    resp = await client.chat.completions.create(
        model=groq_model,
        messages=[{"role": "user", "content": prompt}],
        temperature=0.0,
        response_format={"type": "json_object"},
        max_completion_tokens=1500,
        **extra_kwargs,
    )
    content = resp.choices[0].message.content or "{}"
    spec = SchemaMappingSpec.model_validate(json.loads(content))
    return spec, f"groq:{groq_model}"


def apply_schema_map(
    payload: dict[str, Any],
    spec: SchemaMappingSpec,
    *,
    merchant_id: str,
    master_secret: str,
) -> ReturnEventV1:
    """Execute a saved SchemaMappingSpec in pure Python (0 LLM tokens, sub-millisecond)."""
    order_id = str(extract_dot_path(payload, spec.order_id_path) or "CUSTOM-ORD-0")
    raw_event_id = extract_dot_path(payload, spec.event_id_path)
    payload_digest = hashlib.sha256(
        json.dumps(payload, sort_keys=True).encode()
    ).hexdigest()[:8]
    event_id = str(raw_event_id or f"cust_{order_id}_{payload_digest}")

    def _flt(path: str | None, default: float | None) -> float | None:
        val = extract_dot_path(payload, path)
        if val is None:
            return default
        try:
            return float(val)
        except (TypeError, ValueError):
            return default

    raw_addr = extract_dot_path(payload, spec.address_path)
    if isinstance(raw_addr, dict):
        addr_str = ", ".join(str(v) for v in raw_addr.values() if v)
    else:
        addr_str = str(raw_addr or "")

    raw_cust = str(extract_dot_path(payload, spec.customer_id_path) or order_id)
    email = raw_cust if "@" in raw_cust else None

    identity_hashes = hash_raw_identity(
        merchant_id=merchant_id,
        master_secret=master_secret,
        customer_id=raw_cust,
        email=email,
        address=addr_str or None,
        payment_id=str(extract_dot_path(payload, spec.payment_id_path) or "custom_pay"),
        phone=str(extract_dot_path(payload, spec.phone_path) or ""),
        device_id=str(extract_dot_path(payload, spec.device_id_path) or f"custom:{order_id}"),
        device_source="web_fingerprintjs"
        if extract_dot_path(payload, spec.device_id_path)
        else "server_fallback",
    )

    days_raw = extract_dot_path(payload, spec.days_since_delivery_path)
    try:
        days_int = int(days_raw) if days_raw is not None else 1
    except (TypeError, ValueError):
        days_int = 1

    return ReturnEventV1(
        event_id=event_id,
        event_type="return_requested",
        source_platform="custom",
        merchant_id=merchant_id,
        occurred_at=str(
            extract_dot_path(payload, spec.occurred_at_path)
            or datetime.now(UTC).isoformat().replace("+00:00", "Z")
        ),
        order=OrderInfo(
            order_id=order_id,
            sku=str(extract_dot_path(payload, spec.sku_path) or "SKU-CUSTOM"),
            product_category=str(
                extract_dot_path(payload, spec.product_category_path) or "general"
            ),
            value=_flt(spec.value_path, 0.0) or 0.0,
            currency=str(extract_dot_path(payload, spec.currency_path) or "INR").upper(),
            dispatch_weight_g=_flt(spec.dispatch_weight_g_path, 300.0) or 300.0,
        ),
        identity_hashes=identity_hashes,
        claim=ClaimInfo(
            reason_code=str(
                extract_dot_path(payload, spec.reason_code_path) or "OTHER"
            ).upper(),
            review_text=str(extract_dot_path(payload, spec.review_text_path) or ""),
            return_weight_g=_flt(spec.return_weight_g_path, None),
            days_since_delivery=days_int,
        ),
        logistics=LogisticsInfo(
            courier_partner=(
                str(extract_dot_path(payload, spec.courier_partner_path))
                if extract_dot_path(payload, spec.courier_partner_path)
                else None
            ),
            hub_code=(
                str(extract_dot_path(payload, spec.hub_code_path))
                if extract_dot_path(payload, spec.hub_code_path)
                else None
            ),
        ),
        data_origin="real_webhook",
    )
