# Contributing to ReturnShield

Thank you for contributing to ReturnShield!

## Principles
1. **Zero Hallucination & Honesty:** Never fabricate benchmark scores, mocked API telemetry, or unverified SDK methods.
2. **DPDP / Privacy-First:** Raw PII (emails, phone numbers, street addresses, payment card IDs) must never enter Hindsight memory banks or logs—always hash via `app.security.hashing` before retention.
3. **Merchant Isolation:** Every database query, Hindsight bank ID, and cache key must be scoped by `merchant_id`.
4. **Thin, Auditable Scoring:** Keep deterministic scoring rules transparent and explainable via `score_breakdown`.

## Local Development Setup

### Backend
```bash
cd backend
uv venv --python 3.12 .venv
source .venv/bin/activate
uv pip install -e ".[dev]"
uvicorn app.main:app --reload --port 8000
```

### Frontend
```bash
cd frontend
npm install
npm run dev
```

## Verification Before Opening a PR
```bash
cd backend && ruff check . && pytest -v
cd frontend && npx tsc --noEmit && npm run build
```
