# Store & Logistics Integrations Guide

ReturnShield connects to existing e-commerce stacks in minutes without requiring merchants to write custom fraud rules.

## 1. Shopify

- **Endpoint:** `POST /webhooks/shopify/{merchant_id}`
- **Topics:** `returns/request`, `returns/process`, `refunds/create`
- **Verification:** Base64-encoded HMAC-SHA256 of the **raw request body** compared against `X-Shopify-Hmac-Sha256` (case-insensitive header lookup, constant-time `hmac.compare_digest`).
- **Deduplication:** `X-Shopify-Webhook-Id` stored in SQLite WAL `idempotency_keys`.

```bash
curl -X POST http://localhost:8000/webhooks/shopify/demo-store-in \
  -H "Content-Type: application/json" \
  -H "X-Shopify-Hmac-Sha256: <base64_hmac>" \
  -H "X-Shopify-Webhook-Id: wh-1001" \
  -H "X-Shopify-Topic: returns/request" \
  -d '{"order_id":"SHP-90412","email":"buyer@example.in","total_refund_amount":"3499.00"}'
```

## 2. WooCommerce

- **Endpoint:** `POST /webhooks/woocommerce/{merchant_id}`
- **Ping Pass-Through:** Unsigned webhook setup probes containing `webhook_id` without `X-WC-Webhook-Topic` return `200 OK` (`{"status": "pong"}`).
- **Gotcha #1 (Delivery ID Collisions):** WooCommerce `X-WC-Webhook-Delivery-ID` values can collide within the same second. ReturnShield deduplicates on `sha256(topic + ":" + raw_body)` instead.
- **Gotcha #2 (5-Failure Auto-Disable):** WooCommerce disables webhooks after 5 consecutive non-2xx responses and does not retry failed deliveries. ReturnShield returns `200 OK` immediately (<50 ms) and executes Hindsight + Groq evaluation asynchronously via `BackgroundTasks`.

## 3. Reverse Logistics / Courier QC (Shiprocket-Compatible)

- **Endpoint:** `POST /webhooks/logistics/tracking/{merchant_id}`
- **Gotcha (Banned URL Substrings):** Shiprocket rejects webhook URLs containing `shiprocket`, `kartrocket`, `sr`, or `kr`. ReturnShield's logistics endpoint intentionally omits those words.
- **Verification:** Constant-time check on `x-api-key` against `LOGISTICS_API_KEY`.
- **Payload Mapping:** Converts `forward_weight_kg` / `reverse_weight_kg` (or gram fields), `hub_code`, `courier_name`, and `qc_status` into canonical `ReturnEventV1`.

## 4. Custom Store & Zero-Code Auto-Mapper

1. Paste any arbitrary JSON webhook into `POST /v1/adapters/auto-map`:
   - Groq extracts a deterministic dot-path `SchemaMappingSpec` **once** and saves it per `merchant_id` in SQLite.
2. Send all future live events to `POST /v1/events/return` with `X-ReturnShield-Key`:
   - Executed in **pure Python** (0 LLM tokens, sub-millisecond transform).

## 5. Outbound Action Callbacks

Query `GET /v1/claims/{event_id}/outbound?merchant_id={merchant_id}` (or configure webhook push) to receive:
- **Signed ERP Callback:** JSON payload + `X-ReturnShield-Signature` (hex HMAC-SHA256 using `OUTBOUND_CALLBACK_SECRET`).
- **Slack Ops Alert:** Interactive Block Kit payload with `Approve Refund`, `Request Proof`, and `Freeze & Review` buttons.
