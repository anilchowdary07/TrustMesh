# ReturnShield Architecture

ReturnShield is a plug-and-play **Return Fraud Intelligence & Customer Protection Engine** built around **Hindsight AI** as its long-term memory core, **Groq** for stateless baseline comparison and one-time schema mapping, and **FastAPI + SQLite WAL** for deterministic, sub-50ms webhook ingestion.

## 1. End-to-End Sequence Diagram

```mermaid
sequenceDiagram
    autonumber
    participant Store as Merchant Store / Courier
    participant GW as Adapter Gateway (FastAPI)
    participant DB as SQLite WAL (Idempotency & Audit)
    participant Det as Deterministic Scorer (Weight, pHash, Serial)
    participant HS as Hindsight AI (KB + Dual Banks)
    participant Out as Outbound Callback / Slack

    Store->>GW: POST /webhooks/{shopify|woocommerce|logistics/tracking}/{merchant_id}
    GW->>GW: Constant-time HMAC / x-api-key verify
    GW->>GW: Normalize & hash PII (per-merchant salted HMAC-SHA256)
    GW->>DB: INSERT OR IGNORE idempotency_key
    GW-->>Store: 200 OK (<50ms fast ACK)

    par Async Decision Pipeline
        GW->>Det: Weight delta, EXIF-safe ImageHash pHash, product serial hash, text similarity
        GW->>HS: 4-way recall() [entity links, SKU cluster, hub route, observations]
    end

    GW->>GW: Transparent 0-100 Composite + SKU/Hub/Household De-Biasing
    GW->>HS: reflect() on Investigator OR Support bank (searches linked policy Knowledge Bank)
    HS-->>GW: Policy citations + grounded evidence narrative
    GW->>HS: retain() concise claim event (with ISO timestamp & hashed entity tags)
    GW->>DB: Persist ReturnEventV1 & DecisionResult
    GW-->>Out: Signed ERP callback (X-ReturnShield-Signature) + Slack action card

    Note over Store,HS: Closed-Loop Ground Truth Feedback
    Store->>GW: POST /v1/claims/outcome (CONFIRMED_FRAUD / GENUINE_DEFECT / COURIER_TAMPERED)
    GW->>HS: retain() type:outcome + manual Watchlist Mental Model refresh
```

## 2. The "Unplug Hindsight Test"

If Hindsight is removed from ReturnShield:
1. **Cross-account entity linking** across rotating aliases, addresses, and browser fingerprints disappears (`confirmed_fraud_links` drops to 0).
2. **Authoritative Knowledge Bank precedence** (`policy_pack.md` overriding informal notes via `reflect()`) disappears — `recall()` and Mental Models do not search Knowledge Banks; only `reflect()` does.
3. **Bad-batch SKU & courier hub de-biasing** across unrelated accounts cannot detect emerging supplier/route defects.
4. **Dual-disposition drafting** (`Investigator` skepticism=5, literalism=5, empathy=1 vs `Support` skepticism=1, literalism=2, empathy=5) collapses.
5. **Closed-loop learning & evolving Observations (`proof_count`)** stop adapting after verified outcomes.

## 3. DPDP / Privacy-by-Design Notes

- **Zero Raw PII in Hindsight:** Email, phone, normalized address, and payment tokens are hashed with a per-merchant salted `HMAC-SHA256` (`app/security/hashing.py`) *before* any `retain()`, `recall()`, or `reflect()` call.
- **Tenant Isolation:** Every merchant gets dedicated banks (`rs-{merchant_id}-investigator`, `rs-{merchant_id}-support`), dedicated Knowledge Bank (`rs-policy-kb-{merchant_id}`), and an isolated HMAC key derived from `MERCHANT_SALT_SECRET`.
- **Buyer Device Reality:** ReturnShield never claims to read a buyer's mobile phone IMEI. Web requests use `@fingerprintjs/fingerprintjs` v5 (probabilistic browser signal), while product unit swaps are caught by warehouse QC scanning of the **returned product's** own serial/IMEI.
