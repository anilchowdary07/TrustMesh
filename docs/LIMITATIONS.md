# Known Limitations, Threat Model & Honest Caveats

1. **Browser Fingerprinting is Probabilistic (`@fingerprintjs/fingerprintjs` v5 MIT):**
   - Client-side browser fingerprints can shift across browser updates, privacy-hardened browsers, or intentional spoofing, and do **not** read device hardware IMEI.
   - ReturnShield treats `device_hash` as one weighted signal alongside address normalization, weight deltas, image pHash reuse, and verified outcomes—never as absolute proof alone.

2. **Mobile App & Hardware Signals:**
   - Modern Android/iOS apps cannot read a buyer's mobile phone IMEI. Mobile SDK integrations should pass `SSAID` / `Play Integrity` (Android) or `IDFV` / `App Attest` (iOS).
   - Product-unit swaps (`PRODUCT_SERIAL_MISMATCH`) rely on warehouse QC scanning the **returned merchandise's** own serial/IMEI, not the buyer's phone.

3. **Shared Households, Hostels & Office Mailrooms:**
   - Co-located honest buyers share addresses and sometimes Wi-Fi/devices. ReturnShield mitigates false positives by granting `CLEAN_HOUSEHOLD_PROTECTION` (`-10` points) when shared entities have clean history and zero `CONFIRMED_FRAUD`.

4. **LLM & Hindsight Latency / Availability:**
   - Webhook endpoints return `200 OK` immediately (<50 ms) and evaluate asynchronously so merchant platforms (like WooCommerce) never time out or disable webhooks.
   - If `GROQ_API_KEY` or `HINDSIGHT_API_KEY` is missing, ReturnShield explicitly surfaces `OFFLINE_FIXTURE_MODE` or `GROQ_ONLY_DEGRADED` in API responses and UI badges rather than masquerading as live AI.

5. **DPDP & Human-in-the-Loop Governance:**
   - ReturnShield never stores raw phone numbers, emails, street addresses, or card numbers inside Hindsight memory banks (only per-merchant salted `HMAC-SHA256` hashes).
   - High-risk decisions (`MANUAL_REVIEW`) freeze automated payouts and require human ops review rather than permanently banning accounts autonomously.
