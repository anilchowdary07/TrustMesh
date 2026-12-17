# ReturnShield Real-Data Benchmark Suite

This directory evaluates ReturnShield honestly against real public transaction & return datasets — **zero fabricated metrics or synthetic CSV stand-ins**.

## 1. IEEE-CIS Fraud Detection (Kaggle)

1. Download from Kaggle: `https://www.kaggle.com/c/ieee-fraud-detection/data`
2. Place `train_transaction.csv` and `train_identity.csv` in `benchmarks/raw/`.
3. Build the 100-row chronological replay subset (with real shared `card1` / `addr1` / `DeviceInfo` clusters):
   ```bash
   backend/.venv/bin/python benchmarks/prepare_ieee_cis.py
   ```

## 2. UCI Online Retail II (False-Positive Protection)

1. Download from UCI ML Repository: `https://archive.ics.uci.edu/dataset/502/online+retail+ii`
2. Export/save CSV as `benchmarks/raw/online_retail_II.csv`.
3. Extract real repeat-cancellation vs loyal-VIP replay events:
   ```bash
   backend/.venv/bin/python benchmarks/prepare_online_retail.py
   ```

## 3. Run Chronological Replay (Stateless Groq vs ReturnShield + Hindsight)

```bash
backend/.venv/bin/python benchmarks/run_replay.py \
  --input benchmarks/ieee_cis_100.jsonl \
  --limit 100
```

Results are written to `benchmarks/results/latest_replay.json` and automatically rendered in the UI under **Account Cluster, Watchlist & Benchmark**.
