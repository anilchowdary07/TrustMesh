# ReturnShield (TrustMesh)

**Open-source, plug-and-play Return Fraud Intelligence & Customer Protection Engine powered by [Hindsight AI](https://github.com/hindsightai/hindsight) and Groq.**

ReturnShield plugs into existing Shopify, WooCommerce, logistics QC, and custom e-commerce stores via a Stripe-style webhook gateway—protecting margins on **both sides** of returns:
1. **Stop Repeat Leakage:** Catch rotating-alias empty-box claims, swapped electronics serials, recycled damage photos (`ImageHash` pHash), and cross-account rings.
2. **Protect Honest Buyers:** Fast-track clean VIPs, protect shared family/hostel households from false bans, and automatically de-bias customers when 3+ unrelated buyers report a bad-batch SKU defect or courier hub tampering.

---

## Architecture

```mermaid
flowchart LR
    S["Shopify / WooCommerce / Courier QC / Custom"] -->|"<50ms ACK + HMAC Verify"| GW["Adapter Gateway (FastAPI)"]
    GW -->|"Salted HMAC-SHA256 PII Hashing"| DB[("SQLite WAL")]
    GW -->|"Weight, pHash, Serial, Text"| DET["Deterministic Scorer"]
    GW -->|"4-Way recall() + reflect()"| HS["Hindsight AI Memory Core"]
    KB[("Policy Knowledge Bank")] -.->|"Searched ONLY by reflect()"| HS
    HS -->|"Investigator / Support Dispositions"| SCORE["0–100 Score + 4-Band Ladder"]
    SCORE -->|"Signed ERP Callback + Slack Alert"| S
    SCORE -->|"Verified Outcome -> retain() + Watchlist"| HS
```

### Hindsight AI Primitives Used (The "Unplug Hindsight Test")

Remove Hindsight and the system loses its intelligence core—not just a log:

| Hindsight Primitive | How ReturnShield Uses It | Verified SDK / Endpoint |
| :--- | :--- | :--- |
| **Knowledge Bank** | Authoritative `policy_pack.md` linked to both banks (`Document wins over conflicting informal claims`). *Note: only `reflect()` searches linked Knowledge Banks.* | `acreate_knowledge_bank`, `aingest_knowledge_texts`, `update_bank_config(knowledge_banks=[...])` |
| **Dual Disposition Banks** | `rs-{merchant}-investigator` (`skepticism=5, literalism=5, empathy=1`) vs `rs-{merchant}-support` (`skepticism=1, literalism=2, empathy=5`) | `acreate_bank` + `aupdate_bank_config` (non-deprecated config API) |
| **Structured `retain()`** | Retains concise DPDP-safe events & ground-truth `type:outcome` memories with ISO timestamps and hashed entity tags | `aretain(..., tags=[...])` |
| **4-Way `recall()`** | Queries linked hashed entities (`cust/addr/dev/pay`), SKU defect clusters, hub tampering clusters, and consolidated `observation` items | `arecall(..., types=[...], tags=[...])` |
| **Grounded `reflect()`** | Synthesizes policy KB passages + recalled memories for Investigator dossiers or Support verification drafts | `areflect(..., include_facts=True, include_tool_calls=True)` |
| **Mental Model Watchlist** | Manual-refresh `Active Risk Watchlist` updated immediately on operator click or verified outcome feedback | `acreate_mental_model`, `arefresh_mental_model`, `aget_mental_model` |
| **Observations Tree** | Surfaces consolidated observations with `proof_count` in the Memory Inspector drawer | `GET /v1/default/banks/{bank_id}/observations/tree` |

---

## Quickstart (Local or Docker)

### Option A: One-Command Docker Compose
```bash
cp .env.example .env
# Add HINDSIGHT_API_KEY and GROQ_API_KEY (or set MOCK_EXTERNAL_APIS=true for offline demo)
docker compose up --build
```
- Frontend Console: `http://localhost:5173`
- Backend API & Swagger: `http://localhost:8000/docs`

### Option B: Local Python + Vite Dev
```bash
cp .env.example .env

# 1. Backend
cd backend
uv venv --python 3.12 .venv
source .venv/bin/activate
uv pip install -e ".[dev]"
uvicorn app.main:app --reload --port 8000

# 2. Frontend (new terminal)
cd frontend
npm install
npm run dev
```

> **Hindsight Cloud API Key Note:** If you use a bank-scoped `HINDSIGHT_API_KEY`, ensure it is granted access to **both** the merchant memory banks (`rs-<merchant>-investigator`, `rs-<merchant>-support`) **and** the linked policy Knowledge Bank (`rs-policy-kb-<merchant>`).

---

## Plug-and-Play Store Onboarding

- **Shopify:** `POST /webhooks/shopify/{merchant_id}` (`X-Shopify-Hmac-Sha256`, `X-Shopify-Webhook-Id` dedupe)
- **WooCommerce:** `POST /webhooks/woocommerce/{merchant_id}` (ping pass-through, `<50ms` 200 ACK, `sha256(topic:body)` dedupe)
- **Logistics QC (Shiprocket-compatible):** `POST /webhooks/logistics/tracking/{merchant_id}` (`x-api-key`, clean URL without vendor keywords)
- **Custom + Zero-Code Schema Mapper:** Paste one sample JSON into `POST /v1/adapters/auto-map`; Groq extracts deterministic dot-paths once, then `POST /v1/events/return` transforms all future webhooks in pure Python.

See [docs/INTEGRATIONS.md](docs/INTEGRATIONS.md) for payload examples and outbound signed ERP/Slack callbacks.

---

## Real-Data Benchmarks (Zero Fabricated Metrics)

ReturnShield ships reproducible replay scripts in `benchmarks/` for Kaggle **IEEE-CIS Fraud Detection** and **UCI Online Retail II**:

```bash
# Place Kaggle train_transaction.csv + train_identity.csv into benchmarks/raw/
backend/.venv/bin/python benchmarks/prepare_ieee_cis.py
backend/.venv/bin/python benchmarks/run_replay.py --input benchmarks/ieee_cis_100.jsonl --limit 100
```

If local CSVs are absent, the scripts exit cleanly with download instructions and the UI transparently shows **"Benchmark Not Run Yet"** rather than synthetic charts.

---

## Revenue Impact & Transparency

ReturnShield's ROI engine (`POST /v1/roi/estimate`) quantifies:
- **Leakage Prevented:** `annual_returns × abuse_share × AOV × conservative_capture_rate` (default `55%`)
- **Churn Avoided:** LTV margin protected by preventing false bans on honest buyers (`CLEAN HOUSEHOLD OVERLAP` & `LIKELY SKU DEFECT` de-biasing)
- **Ops Hours Saved:** Automated instant fast-tracks for `TRUSTED_FAST_TRACK` (`score <= 30`)

---

## Console Preview & Docs

- *Screenshots:* Capture local console screenshots after running `uvicorn` + `vite` (`docs/` placeholder — no fabricated screenshots committed).
- [Architecture & Unplug Test](docs/ARCHITECTURE.md)
- [Store Integrations Guide](docs/INTEGRATIONS.md)
- [Limitations & Privacy Model](docs/LIMITATIONS.md)
- [60–90s Demo Script](docs/DEMO_SCRIPT.md)
- [Band Desktop Workflow](docs/BAND_WORKFLOW.md)

## License

MIT — see [LICENSE](LICENSE).
# TrustMesh
