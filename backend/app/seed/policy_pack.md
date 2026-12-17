# ReturnShield Merchant Return Policy & SKU Reference Pack (Authoritative Knowledge Bank)

> **Rule of Precedence:** This policy document is the authoritative source of truth for return eligibility, electronics verification, and courier/warehouse weight tolerances. When an informal claim or customer note conflicts with this document, **this document wins**.

## 1. Empty-Box & Weight Discrepancy Policy
- **Threshold:** All sealed electronics, footwear, and boxed apparel shipments have recorded dispatch weights in grams. A return parcel whose reverse-pickup weight differs from dispatch weight by more than `max(30g, 15% of dispatch_weight_g)` triggers mandatory **Warehouse QC Inspection** before any refund is released.
- **Repeated Empty-Box Claims:** If a hashed customer, delivery address, payment instrument, or browser device has prior `CONFIRMED_FRAUD` empty-box outcomes, automated instant refunds are **strictly prohibited** regardless of order value or polite wording. Escalate immediately to `MANUAL_REVIEW`.
- **Informal Override Rejection:** Claims stating "customer support promised instant refund without QC" or "courier told me not to weigh the parcel" do **not** override weight-discrepancy holds.

## 2. Electronics Serial / IMEI Verification Rule
- **Product Unit Verification (Warehouse QC):** Returned electronics (earbuds, smartwatches, phones, routers) MUST have their **product serial number or product IMEI** scanned at warehouse QC and matched against the dispatched unit's `expected_serial_hash`.
- **Unit Swap Policy:** Any mismatch between `expected_serial_hash` and `returned_serial_hash` indicates a swapped/counterfeit unit and requires immediate refund freeze (`MANUAL_REVIEW`) plus dispute packet generation.
- **Buyer Privacy Constraint:** ReturnShield never collects or requests a buyer's personal mobile phone IMEI. Device signals are limited to platform-legal browser/app tokens (`FingerprintJS`, `SSAID`, `IDFV`).

## 3. Honest Customer Protection & De-Biasing Policy
- **Shared Household / Hostel Rule:** Multiple buyers sharing a hostel, apartment complex, or family address with **only** clean `GENUINE_RETURN` / `GENUINE_DEFECT` history must **never** be penalized for address or device overlap. Fast-track clean VIPs under score 30.
- **Bad-Batch SKU Defect Rule:** When 3 or more unrelated accounts (distinct hashed addresses and devices) report manufacturing defects on the same SKU (for example `SKU-402-AIRFRYER` thermal cutoff failures or `SKU-215-SNEAKERS` sole separation), classify the cluster as a **Merchant/Supplier Bad Batch** and protect the buyer from fraud flags.
- **Courier Route Tampering Rule:** When 3 or more unrelated buyers along the same logistics hub (for example `BLR-HUB-02` or `DEL-HUB-07`) report missing items or weight loss, route suspicion to the **courier hub investigation** rather than blocking individual customers.

## 4. SKU Baseline Reference Weights & Return Windows
- `SKU-910-EARBUDS` (Wireless ANC Earbuds): Dispatch weight `320g`, return window `7 days` (sealed/defective replacement or QC check).
- `SKU-402-AIRFRYER` (Digital Air Fryer 4L): Dispatch weight `4200g`, return window `10 days`.
- `SKU-215-SNEAKERS` (Running Sneakers): Dispatch weight `950g`, return window `14 days`.
- `SKU-108-TSHIRT` (Organic Cotton Tee): Dispatch weight `240g`, return window `30 days`.
- `SKU-770-SMARTWATCH` (AMOLED Smartwatch): Dispatch weight `280g`, return window `7 days` (serial scan mandatory).
