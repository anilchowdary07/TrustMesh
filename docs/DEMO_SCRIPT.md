# ReturnShield 60–90s Stage & Video Demo Script

## 0:00 – 0:15 | The Merchant Pain & ROI Hook
- Open on **Tab 1 (Live Decision Console)**.
- Say: *"E-commerce brands lose money on both sides of returns: refunding repeat empty-box abusers, and blocking loyal buyers over false positives. ReturnShield plugs into Shopify, WooCommerce, or any courier webhook in 5 minutes—and uses Hindsight long-term memory as its brain."*

## 0:15 – 0:35 | Split-Screen Proof: Stateless AI vs ReturnShield + Hindsight
- Click **ORD-IN-1004** (Account B linked empty-box claim).
- Point left: *"A stateless LLM sees a polite note on a brand-new account and recommends `AUTO_APPROVE_REFUND`."*
- Point right: *"ReturnShield recalls Account A's `CONFIRMED_FRAUD` across the same hashed browser fingerprint and normalized address (`42 MG Rd` == `42 MG Road`), adds the 320g→42g weight gap, cites `policy_pack.md` from the Hindsight Knowledge Bank, and flips the decision to `MANUAL_REVIEW` (81+/100)."*
- Toggle **Investigator Mode ↔ Support Mode** to show dual-disposition `reflect()` output.

## 0:35 – 0:50 | Honest Buyer Protection (Bad-Batch De-Biasing)
- Click **ORD-IN-1008** (`SKU-402-AIRFRYER`).
- Show badge **`LIKELY SKU DEFECT — PROTECT BUYER` (`-25` points)**: *"Three unrelated buyers reported thermal fuse defects on `SKU-402`. Instead of accusing this 4th customer, ReturnShield protects them and flags the supplier batch."*

## 0:50 – 1:05 | Live Browser Test ("Try to Scam It") + Memory Inspector
- Click **Try to Scam It**, show live `@fingerprintjs/fingerprintjs` v5 capture, submit an alias email with empty-box weight, and watch it link in real time.
- Open **Memory Inspector** -> click **Refresh Watchlist** to show the Mental Model updating live.

## 1:05 – 1:20 | Store Adapters, ROI & Band Desktop Workflow
- Flash **Tab 2 (Store Adapters)** showing Shopify/WooCommerce raw JSON → DPDP-safe `hmac_...` `ReturnEventV1`.
- Flash **Tab 4 (Revenue & ROI)** showing transparent P&L math.
- Briefly show the **Band Desktop** multi-agent build room (`docs/BAND_WORKFLOW.md`) used to coordinate backend security, Hindsight integration, UI, and verification milestones.
