"""Tests for PII normalization and per-merchant salted HMAC-SHA256 isolation."""

from app.security.hashing import (
    hash_pii,
    hash_raw_identity,
    hash_serial,
    normalize_address,
    normalize_email,
    normalize_phone,
)


def test_address_and_phone_normalization() -> None:
    a1 = normalize_address("42 MG Rd, Sec-5, Gurugram!")
    a2 = normalize_address("  42   mg road sector 5 gurugram ")
    assert a1 == a2 == "42 mg road sector 5 gurugram"

    assert normalize_phone("+91-9811100021") == "9811100021"
    assert normalize_phone("09811100021") == "9811100021"
    assert normalize_email("Riya.Sharma+promo@gmail.com") == "riyasharma@gmail.com"


def test_per_merchant_salted_hmac_isolation() -> None:
    secret = "unit-test-master-secret"
    h_a = hash_raw_identity(
        merchant_id="merchant-alpha",
        master_secret=secret,
        email="buyer@example.com",
        address="42 MG Rd, Sector 5",
        phone="+91-9811100021",
        payment_id="upi_123",
        device_id="fp_abc",
    )
    h_b = hash_raw_identity(
        merchant_id="merchant-beta",
        master_secret=secret,
        email="buyer@example.com",
        address="42 MG Rd, Sector 5",
        phone="+91-9811100021",
        payment_id="upi_123",
        device_id="fp_abc",
    )
    assert h_a.customer_hash.startswith("hmac_")
    assert h_a.customer_hash != h_b.customer_hash
    assert h_a.addr_hash != h_b.addr_hash
    assert h_a.phone_hash != h_b.phone_hash
    assert h_a.device_hash != h_b.device_hash
    assert "buyer@example.com" not in h_a.customer_hash


def test_same_merchant_normalized_address_matches_and_serial_hash() -> None:
    secret = "unit-test-master-secret"
    h1 = hash_pii(normalize_address("42 MG Rd, Sec-5"), "m1", secret, "addr")
    h2 = hash_pii(normalize_address("42 MG Road, Sector 5"), "m1", secret, "addr")
    assert h1 == h2

    s1 = hash_serial("sn-770-88412", "m1", secret)
    s2 = hash_serial("SN 770 88412", "m1", secret)
    assert s1 is not None and s1 == s2 and s1.startswith("ser_")
