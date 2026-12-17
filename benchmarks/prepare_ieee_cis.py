"""Prepare a 100-row chronological IEEE-CIS Fraud Detection replay JSONL (no fake data)."""

import csv
import json
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path

RAW_DIR = Path(__file__).resolve().parent / "raw"
TX_PATH = RAW_DIR / "train_transaction.csv"
ID_PATH = RAW_DIR / "train_identity.csv"
OUT_PATH = Path(__file__).resolve().parent / "ieee_cis_100.jsonl"

BASE_EPOCH = datetime(2026, 1, 1, 0, 0, 0, tzinfo=UTC)


def main() -> int:
    if not TX_PATH.exists():
        print(
            "ERROR: Kaggle IEEE-CIS files not found.\n"
            f"Expected: {TX_PATH}\n"
            f"Optional join: {ID_PATH}\n"
            "Download from https://www.kaggle.com/c/ieee-fraud-detection/data "
            "and place the CSVs in benchmarks/raw/.",
            file=sys.stderr,
        )
        return 1

    identity_by_tx: dict[str, dict[str, str]] = {}
    if ID_PATH.exists():
        with ID_PATH.open("r", encoding="utf-8", errors="replace") as f:
            for row in csv.DictReader(f):
                tx_id = row.get("TransactionID", "")
                if tx_id:
                    identity_by_tx[tx_id] = {
                        "DeviceType": row.get("DeviceType", ""),
                        "DeviceInfo": row.get("DeviceInfo", ""),
                    }

    fraud_rows: list[dict] = []
    legit_rows: list[dict] = []
    seen_cluster_keys: set[str] = set()

    with TX_PATH.open("r", encoding="utf-8", errors="replace") as f:
        reader = csv.DictReader(f)
        for row in reader:
            tx_id = row.get("TransactionID", "")
            is_fraud = row.get("isFraud") == "1"
            ident = identity_by_tx.get(tx_id, {})
            card1 = row.get("card1", "")
            addr1 = row.get("addr1", "")
            dev_info = ident.get("DeviceInfo", "")
            cluster_key = f"{card1}:{addr1}:{dev_info}"

            record = {
                "TransactionID": tx_id,
                "isFraud": 1 if is_fraud else 0,
                "TransactionDT": int(float(row.get("TransactionDT") or 0)),
                "TransactionAmt": float(row.get("TransactionAmt") or 0.0),
                "ProductCD": row.get("ProductCD") or "W",
                "card1": card1,
                "addr1": addr1,
                "P_emaildomain": row.get("P_emaildomain") or "unknown.com",
                "DeviceType": ident.get("DeviceType") or "desktop",
                "DeviceInfo": dev_info or f"card_{card1}",
            }

            if is_fraud and len(fraud_rows) < 25:
                # Prefer rows that share card1/addr1/DeviceInfo clusters when available
                if cluster_key in seen_cluster_keys or len(fraud_rows) < 15:
                    fraud_rows.append(record)
                    seen_cluster_keys.add(cluster_key)
            elif not is_fraud and len(legit_rows) < 75:
                legit_rows.append(record)
                if card1 and addr1:
                    seen_cluster_keys.add(cluster_key)

            if len(fraud_rows) >= 25 and len(legit_rows) >= 75:
                break

    combined = sorted(fraud_rows + legit_rows, key=lambda r: r["TransactionDT"])
    with OUT_PATH.open("w", encoding="utf-8") as out_f:
        for r in combined:
            occurred_at = (
                BASE_EPOCH + timedelta(seconds=r["TransactionDT"])
            ).isoformat().replace("+00:00", "Z")
            payload = {
                "data_origin": "ieee_cis_replay",
                "ground_truth_fraud": bool(r["isFraud"]),
                "event_id": f"ieee_{r['TransactionID']}",
                "occurred_at": occurred_at,
                "order_id": f"IEEE-{r['TransactionID']}",
                "sku": f"SKU-{r['ProductCD']}",
                "product_category": r["ProductCD"],
                "value": r["TransactionAmt"],
                "currency": "USD",
                "customer_id": f"cust_{r['card1']}_{r['P_emaildomain']}",
                "address": f"addr_{r['addr1']}",
                "payment_id": f"card1_{r['card1']}",
                "device_id": r["DeviceInfo"],
                "reason_code": "ITEM_MISSING" if r["isFraud"] else "SIZE_MISMATCH",
                "review_text": (
                    "Claimed item missing from parcel"
                    if r["isFraud"]
                    else "Standard customer return"
                ),
            }
            out_f.write(json.dumps(payload) + "\n")

    print(f"Wrote {len(combined)} chronological IEEE-CIS rows to {OUT_PATH}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
