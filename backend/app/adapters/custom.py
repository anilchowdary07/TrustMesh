"""Custom store adapter supporting direct ReturnEventV1 and saved schema maps."""

import hashlib
import json
from collections.abc import Mapping
from typing import Any

from app.adapters.base import InboundAdapter
from app.adapters.schema_mapper import apply_schema_map
from app.schemas.canonical import ReturnEventV1, SchemaMappingSpec
from app.security.webhook_auth import get_header_ci, verify_api_key


class CustomStoreAdapter(InboundAdapter):
    platform_name = "custom"

    def __init__(self, saved_spec: SchemaMappingSpec | None = None) -> None:
        self.saved_spec = saved_spec

    def verify_signature(
        self, raw_body: bytes, headers: Mapping[str, str], secret: str
    ) -> bool:
        key = get_header_ci(headers, "X-ReturnShield-Key")
        return verify_api_key(key, secret)

    def extract_dedupe_key(
        self,
        raw_body: bytes,
        headers: Mapping[str, str],
        payload: dict[str, Any],
        merchant_id: str,
    ) -> str:
        event_id = payload.get("event_id")
        if event_id:
            return f"custom:{merchant_id}:{event_id}"
        return f"custom:{merchant_id}:{hashlib.sha256(raw_body).hexdigest()}"

    def to_canonical(
        self,
        payload: dict[str, Any],
        headers: Mapping[str, str],
        merchant_id: str,
        master_secret: str,
    ) -> ReturnEventV1:
        # Direct canonical ReturnEventV1 submission
        if "identity_hashes" in payload and "order" in payload and "claim" in payload:
            data = dict(payload)
            data.setdefault("merchant_id", merchant_id)
            data.setdefault("source_platform", "custom")
            return ReturnEventV1.model_validate(data)

        if self.saved_spec is not None:
            return apply_schema_map(
                payload,
                self.saved_spec,
                merchant_id=merchant_id,
                master_secret=master_secret,
            )

        raise ValueError(
            "Custom payload is neither canonical ReturnEventV1 nor mapped via "
            "/v1/adapters/auto-map."
        )


def serialize_mapping_spec(spec: SchemaMappingSpec) -> dict[str, Any]:
    return json.loads(spec.model_dump_json())
