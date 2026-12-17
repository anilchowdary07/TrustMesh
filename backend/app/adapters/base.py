"""Abstract base classes for inbound store adapters and outbound action adapters."""

from abc import ABC, abstractmethod
from collections.abc import Mapping
from typing import Any

from app.schemas.canonical import DecisionResult, ReturnEventV1


class InboundAdapter(ABC):
    """Contract every store/logistics inbound webhook adapter implements."""

    platform_name: str

    @abstractmethod
    def verify_signature(
        self, raw_body: bytes, headers: Mapping[str, str], secret: str
    ) -> bool:
        """Verify inbound authenticity using constant-time HMAC or API key checks."""

    @abstractmethod
    def extract_dedupe_key(
        self,
        raw_body: bytes,
        headers: Mapping[str, str],
        payload: dict[str, Any],
        merchant_id: str,
    ) -> str:
        """Produce a deterministic idempotency key for safe webhook deduplication."""

    @abstractmethod
    def to_canonical(
        self,
        payload: dict[str, Any],
        headers: Mapping[str, str],
        merchant_id: str,
        master_secret: str,
    ) -> ReturnEventV1:
        """Map raw store JSON to DPDP-safe canonical ReturnEventV1."""


class OutboundActionAdapter(ABC):
    """Contract for delivering signed ReturnShield decisions to ERPs or Slack."""

    @abstractmethod
    def build_payload(self, decision: DecisionResult, event: ReturnEventV1) -> dict[str, Any]:
        """Build an actionable outbound payload."""
