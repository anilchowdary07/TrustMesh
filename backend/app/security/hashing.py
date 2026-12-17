"""Per-merchant salted HMAC-SHA256 hashing and PII normalization (DPDP-safe)."""

import hashlib
import hmac
import re

from app.schemas.canonical import DeviceSource, IdentityHashes

_ADDRESS_REPLACEMENTS: list[tuple[str, str]] = [
    (r"\brd\b", "road"),
    (r"\bst\b", "street"),
    (r"\bave\b", "avenue"),
    (r"\bapt\b", "apartment"),
    (r"\bflr\b", "floor"),
    (r"\bblk\b", "block"),
    (r"\bsec\b", "sector"),
    (r"\bno\b", "number"),
    (r"\bnr\b", "near"),
    (r"\bopp\b", "opposite"),
]


def normalize_phone(phone: str | None) -> str:
    """Strip non-digits and keep trailing 10 digits for local/national consistency."""
    if not phone:
        return "unknown_phone"
    digits = re.sub(r"\D", "", phone)
    if not digits:
        return "unknown_phone"
    return digits[-10:] if len(digits) > 10 else digits


def normalize_email(email: str | None) -> str:
    """Lowercase and normalize email whitespace."""
    if not email:
        return "unknown_email"
    cleaned = email.strip().lower()
    if "@" not in cleaned:
        return cleaned
    local, domain = cleaned.split("@", 1)
    if domain in {"gmail.com", "googlemail.com"}:
        local = local.split("+", 1)[0].replace(".", "")
        domain = "gmail.com"
    return f"{local}@{domain}"


def normalize_address(address: str | None) -> str:
    """Normalize street abbreviations, punctuation, and whitespace before hashing."""
    if not address:
        return "unknown_address"
    text = address.strip().lower()
    text = re.sub(r"[^\w\s]", " ", text)
    for pattern, repl in _ADDRESS_REPLACEMENTS:
        text = re.sub(pattern, repl, text)
    text = re.sub(r"\s+", " ", text).strip()
    return text or "unknown_address"


def normalize_generic(value: str | None, fallback: str = "unknown") -> str:
    """Lowercase and strip arbitrary identifier strings."""
    if not value:
        return fallback
    cleaned = re.sub(r"\s+", " ", value.strip().lower())
    return cleaned or fallback


def derive_merchant_salt(merchant_id: str, master_secret: str) -> bytes:
    """Derive a tenant-specific HMAC key from the master secret and merchant_id."""
    return hmac.new(
        key=master_secret.encode("utf-8"),
        msg=f"returnshield:tenant:{merchant_id.strip()}".encode(),
        digestmod=hashlib.sha256,
    ).digest()


def hash_pii(
    raw_value: str | None,
    merchant_id: str,
    master_secret: str,
    namespace: str,
) -> str:
    """Hash PII with a per-merchant salted HMAC-SHA256; never returns raw PII."""
    normalized = normalize_generic(raw_value, fallback=f"missing_{namespace}")
    merchant_key = derive_merchant_salt(merchant_id, master_secret)
    digest = hmac.new(
        key=merchant_key,
        msg=f"{namespace}:{normalized}".encode(),
        digestmod=hashlib.sha256,
    ).hexdigest()
    return f"hmac_{digest[:24]}"


def hash_serial(serial: str | None, merchant_id: str, master_secret: str) -> str | None:
    """Hash a product serial or IMEI scanned during dispatch/QC."""
    if not serial or not serial.strip():
        return None
    cleaned = re.sub(r"[^A-Za-z0-9]", "", serial.strip().upper())
    if not cleaned:
        return None
    merchant_key = derive_merchant_salt(merchant_id, master_secret)
    digest = hmac.new(
        key=merchant_key,
        msg=f"serial:{cleaned}".encode(),
        digestmod=hashlib.sha256,
    ).hexdigest()
    return f"ser_{digest[:24]}"


def hash_raw_identity(
    *,
    merchant_id: str,
    master_secret: str,
    customer_id: str | None = None,
    email: str | None = None,
    address: str | None = None,
    payment_id: str | None = None,
    phone: str | None = None,
    device_id: str | None = None,
    device_source: DeviceSource = "server_fallback",
    integrity_passed: bool | None = None,
) -> IdentityHashes:
    """Convert raw store/buyer PII fields into strict DPDP-safe IdentityHashes."""
    norm_cust = normalize_email(email) if email else normalize_generic(customer_id, "unknown_cust")
    norm_addr = normalize_address(address)
    norm_phone = normalize_phone(phone)
    norm_pay = normalize_generic(payment_id, "unknown_pay")
    norm_dev = normalize_generic(device_id, "unknown_dev")

    return IdentityHashes(
        customer_hash=hash_pii(norm_cust, merchant_id, master_secret, "cust"),
        addr_hash=hash_pii(norm_addr, merchant_id, master_secret, "addr"),
        payment_hash=hash_pii(norm_pay, merchant_id, master_secret, "pay"),
        phone_hash=hash_pii(norm_phone, merchant_id, master_secret, "phone"),
        device_hash=hash_pii(norm_dev, merchant_id, master_secret, "dev"),
        device_source=device_source,
        integrity_passed=integrity_passed,
    )
