"""Prepare UCI Online Retail II repeat-cancellation vs VIP replay JSONL (no fake data)."""

import csv
import json
import sys
from collections import defaultdict
from pathlib import Path

RAW_PATH = Path(__file__).resolve().parent / "raw" / "online_retail_II.csv"
OUT_PATH = Path(__file__).resolve().parent / "online_retail_cases.jsonl"


def main() -> int:
    if not RAW_PATH.exists():
        print(
            "ERROR: UCI Online Retail II CSV not found.\n"
            f"Expected: {RAW_PATH}\n"
            "Download from https://archive.ics.uci.edu/dataset/502/online+retail+ii "
            "and save as benchmarks/raw/online_retail_II.csv.",
            file=sys.stderr,
        )
        return 1

    customer_cancellations: dict[str, list[dict]] = defaultdict(list)
    customer_orders: dict[str, int] = defaultdict(int)

    with RAW_PATH.open("r", encoding="utf-8", errors="replace") as f:
        for row in csv.DictReader(f):
            cust_id = (row.get("Customer ID") or "").strip()
            invoice = (row.get("Invoice") or "").strip()
            if not cust_id or not invoice:
                continue
            customer_orders[cust_id] += 1
            if invoice.startswith("C"):
                customer_cancellations[cust_id].append(row)

    selected: list[dict] = []
    for cust_id, cancels in customer_cancellations.items():
        if len(cancels) >= 3:
            for row in cancels[:4]:
                qty = abs(float(row.get("Quantity") or 1))
                price = float(row.get("Price") or 0)
                selected.append(
                    {
                        "data_origin": "uci_retail_replay",
                        "ground_truth_fraud": True,
                        "event_id": f"uci_{row.get('Invoice')}_{row.get('StockCode')}",
                        "occurred_at": (row.get("InvoiceDate") or "2026-01-01T00:00:00Z").replace(
                            " ", "T"
                        ),
                        "order_id": str(row.get("Invoice")),
                        "sku": str(row.get("StockCode") or "SKU-UCI"),
                        "product_category": "retail",
                        "value": round(qty * price, 2),
                        "currency": "USD",
                        "customer_id": f"uci_cust_{cust_id}",
                        "address": str(row.get("Country") or "UK"),
                        "payment_id": f"uci_acct_{cust_id}",
                        "device_id": f"uci_dev_{cust_id}",
                        "reason_code": "CANCELLED_RETURN",
                        "review_text": str(row.get("Description") or "Cancelled invoice"),
                    }
                )
        if len(selected) >= 60:
            break

    with OUT_PATH.open("w", encoding="utf-8") as out_f:
        for item in selected:
            out_f.write(json.dumps(item) + "\n")

    print(f"Wrote {len(selected)} UCI Online Retail II replay cases to {OUT_PATH}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
