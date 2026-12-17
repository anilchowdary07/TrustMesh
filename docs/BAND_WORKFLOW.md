# Band Desktop Multi-Agent Coordination Workflow

This document captures the structured engineering workflow used to build ReturnShield across coordinated agent roles with human review gates:

| Stage | Agent / Role | Owned Artifacts | Verification Gate |
| :--- | :--- | :--- | :--- |
| 1 | **Architect & Security Lead** | `.env.example`, `hashing.py`, `webhook_auth.py`, `db.py` | Constant-time HMAC + cross-merchant salt isolation tests |
| 2 | **Adapter Gateway Engineer** | `shopify.py`, `woocommerce.py`, `shiprocket.py`, `schema_mapper.py`, `outbound.py` | Ping pass-through, body-hash dedupe, clean logistics URL path |
| 3 | **Scoring & ROI Engineer** | `image_hash.py`, `deterministic.py`, `composite.py`, `roi.py` | EXIF-safe pHash, SKU/hub de-biasing, 4-band ladder tests |
| 4 | **Hindsight Memory Engineer** | `hindsight_service.py`, `policy_pack.md`, `seed_runner.py` | SDK signature inspection + `update_bank_config` + KB link |
| 5 | **Frontend Console Engineer** | React + Vite + TS + Tailwind executive console | `npx tsc --noEmit && npm run build` |
| 6 | **Benchmark & QA Reviewer** | `benchmarks/`, `tests/`, `docs/` | `ruff check . && pytest -v` + live API smoke test |

### Human Approval Checkpoints
- **Credential & Privacy Boundary:** Verified `.gitignore` excludes `.env`, SQLite files, and raw Kaggle CSVs before any git commit.
- **Anti-Hallucination Gate:** Verified `hindsight-client` v1.3.2 signatures and OpenAPI endpoints before implementation; verified benchmark scripts exit cleanly when raw Kaggle/UCI files are absent.
