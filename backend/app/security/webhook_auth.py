"""Constant-time webhook HMAC and API key verification helpers."""

import base64
import hashlib
import hmac
from collections.abc import Mapping


def get_header_ci(headers: Mapping[str, str], target: str) -> str | None:
    """Case-insensitive header lookup."""
    target_lower = target.lower()
    for k, v in headers.items():
        if k.lower() == target_lower:
            return v
    return None


def verify_shopify_hmac(raw_body: bytes, header_sig: str | None, secret: str) -> bool:
    """Verify Shopify Base64-encoded HMAC-SHA256 of the raw request body."""
    if not header_sig or not secret:
        return False
    digest = hmac.new(secret.encode("utf-8"), raw_body, hashlib.sha256).digest()
    expected = base64.b64encode(digest).decode("ascii")
    return hmac.compare_digest(expected.encode("utf-8"), header_sig.strip().encode("utf-8"))


def verify_woocommerce_hmac(raw_body: bytes, header_sig: str | None, secret: str) -> bool:
    """Verify WooCommerce Base64-encoded HMAC-SHA256 of the raw request body."""
    if not header_sig or not secret:
        return False
    digest = hmac.new(secret.encode("utf-8"), raw_body, hashlib.sha256).digest()
    expected = base64.b64encode(digest).decode("ascii")
    return hmac.compare_digest(expected.encode("utf-8"), header_sig.strip().encode("utf-8"))


def verify_api_key(provided: str | None, expected: str) -> bool:
    """Constant-time comparison for API keys."""
    if not provided or not expected:
        return False
    return hmac.compare_digest(provided.strip().encode("utf-8"), expected.encode("utf-8"))


def compute_outbound_signature(raw_body: bytes, secret: str) -> str:
    """Compute hex-encoded HMAC-SHA256 signature for outbound merchant callbacks."""
    return hmac.new(secret.encode("utf-8"), raw_body, hashlib.sha256).hexdigest()
