"""Adapter preview, zero-code Groq schema auto-mapper, and onboarding snippet routes."""

import json
from typing import Any, Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from app.adapters.custom import CustomStoreAdapter, serialize_mapping_spec
from app.adapters.schema_mapper import apply_schema_map, generate_schema_mapping
from app.adapters.shiprocket import ShiprocketLogisticsAdapter
from app.adapters.shopify import ShopifyAdapter
from app.adapters.woocommerce import WooCommerceAdapter
from app.api.deps import get_app_settings, get_db
from app.config import Settings
from app.schemas.canonical import AutoMapRequest, SchemaMappingSpec
from app.storage.db import ReturnShieldDB

router = APIRouter(prefix="/v1/adapters", tags=["adapters"])


class AdapterPreviewRequest(BaseModel):
    platform: Literal["shopify", "woocommerce", "shiprocket", "custom"]
    merchant_id: str = Field(default="demo-store-in")
    headers: dict[str, str] = Field(default_factory=dict)
    payload: dict[str, Any]


@router.post("/preview")
async def preview_adapter_transform(
    req: AdapterPreviewRequest,
    settings: Settings = Depends(get_app_settings),
    db: ReturnShieldDB = Depends(get_db),
) -> dict[str, Any]:
    raw_bytes = json.dumps(req.payload).encode("utf-8")
    sig_verified: bool | None = None

    if req.platform == "shopify":
        adapter = ShopifyAdapter()
        if any(k.lower() == "x-shopify-hmac-sha256" for k in req.headers):
            sig_verified = adapter.verify_signature(
                raw_bytes, req.headers, settings.shopify_webhook_secret
            )
        webhook_path = f"/webhooks/shopify/{req.merchant_id}"
        auth_header = 'X-Shopify-Hmac-Sha256: "<base64_hmac>"'
    elif req.platform == "woocommerce":
        adapter = WooCommerceAdapter()
        if any(k.lower() == "x-wc-webhook-signature" for k in req.headers):
            sig_verified = adapter.verify_signature(
                raw_bytes, req.headers, settings.woocommerce_webhook_secret
            )
        webhook_path = f"/webhooks/woocommerce/{req.merchant_id}"
        auth_header = 'X-WC-Webhook-Signature: "<base64_hmac>"'
    elif req.platform == "shiprocket":
        adapter = ShiprocketLogisticsAdapter()
        if any(k.lower() == "x-api-key" for k in req.headers):
            sig_verified = adapter.verify_signature(
                raw_bytes, req.headers, settings.logistics_api_key
            )
        webhook_path = f"/webhooks/logistics/tracking/{req.merchant_id}"
        auth_header = 'x-api-key: "<LOGISTICS_API_KEY>"'
    else:
        saved_map = db.get_schema_map(req.merchant_id)
        spec = SchemaMappingSpec.model_validate(saved_map) if saved_map else None
        adapter = CustomStoreAdapter(saved_spec=spec)
        if any(k.lower() == "x-returnshield-key" for k in req.headers):
            sig_verified = adapter.verify_signature(
                raw_bytes, req.headers, settings.returnshield_api_key
            )
        webhook_path = "/v1/events/return"
        auth_header = 'X-ReturnShield-Key: "<RETURNSHIELD_API_KEY>"'

    try:
        canonical = adapter.to_canonical(
            req.payload, req.headers, req.merchant_id, settings.merchant_salt_secret
        )
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=422, detail=f"Adapter mapping failed: {exc}") from exc

    dedupe_key = adapter.extract_dedupe_key(
        raw_bytes, req.headers, req.payload, req.merchant_id
    )
    curl_snippet = (
        f"curl -X POST http://localhost:8000{webhook_path} \\\n"
        f'  -H "Content-Type: application/json" \\\n'
        f"  -H {auth_header} \\\n"
        f"  -d '{json.dumps(req.payload)[:280]}...'"
    )
    return {
        "platform": req.platform,
        "signature_verified": sig_verified,
        "dedupe_key": dedupe_key,
        "canonical_event": canonical.model_dump(),
        "curl_snippet": curl_snippet,
    }


@router.post("/auto-map")
async def auto_map_schema(
    req: AutoMapRequest,
    settings: Settings = Depends(get_app_settings),
    db: ReturnShieldDB = Depends(get_db),
) -> dict[str, Any]:
    spec, provider = await generate_schema_mapping(
        req.sample_payload,
        groq_api_key=settings.groq_api_key,
        groq_model=settings.groq_model,
        mock_external_apis=settings.mock_external_apis,
    )
    if req.save_mapping:
        db.save_schema_map(
            req.merchant_id,
            serialize_mapping_spec(spec),
            list(req.sample_payload.keys()),
        )
    preview_event = apply_schema_map(
        req.sample_payload,
        spec,
        merchant_id=req.merchant_id,
        master_secret=settings.merchant_salt_secret,
    )
    return {
        "merchant_id": req.merchant_id,
        "provider": provider,
        "mapping_spec": spec.model_dump(),
        "preview_event": preview_event.model_dump(),
    }
