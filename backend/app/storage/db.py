"""Lightweight SQLite WAL database for idempotency, decisions, schema maps, and outcomes."""

import json
import sqlite3
from datetime import UTC, datetime
from pathlib import Path
from typing import Any


def utc_now_iso() -> str:
    return datetime.now(UTC).isoformat().replace("+00:00", "Z")


class ReturnShieldDB:
    """Thread-safe SQLite WAL repository scoped by merchant_id."""

    def __init__(self, db_path: Path | str) -> None:
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_schema()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(str(self.db_path), timeout=15.0, check_same_thread=False)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode=WAL;")
        conn.execute("PRAGMA synchronous=NORMAL;")
        conn.execute("PRAGMA foreign_keys=ON;")
        return conn

    def _init_schema(self) -> None:
        with self._connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS idempotency_keys (
                    dedupe_key TEXT PRIMARY KEY,
                    source_platform TEXT NOT NULL,
                    merchant_id TEXT NOT NULL,
                    event_id TEXT NOT NULL,
                    created_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS return_events (
                    event_id TEXT PRIMARY KEY,
                    merchant_id TEXT NOT NULL,
                    order_id TEXT NOT NULL,
                    source_platform TEXT NOT NULL,
                    data_origin TEXT NOT NULL,
                    payload_json TEXT NOT NULL,
                    created_at TEXT NOT NULL
                );
                CREATE INDEX IF NOT EXISTS idx_events_merchant
                    ON return_events (merchant_id, created_at);

                CREATE TABLE IF NOT EXISTS decisions (
                    event_id TEXT PRIMARY KEY,
                    merchant_id TEXT NOT NULL,
                    order_id TEXT NOT NULL,
                    score INTEGER NOT NULL,
                    band TEXT NOT NULL,
                    mode_badge TEXT NOT NULL,
                    decision_json TEXT NOT NULL,
                    created_at TEXT NOT NULL
                );
                CREATE INDEX IF NOT EXISTS idx_decisions_merchant
                    ON decisions (merchant_id, created_at);

                CREATE TABLE IF NOT EXISTS verified_outcomes (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    event_id TEXT NOT NULL,
                    merchant_id TEXT NOT NULL,
                    order_id TEXT NOT NULL,
                    outcome TEXT NOT NULL,
                    notes TEXT NOT NULL DEFAULT '',
                    retained_to_hindsight INTEGER NOT NULL DEFAULT 0,
                    created_at TEXT NOT NULL
                );
                CREATE INDEX IF NOT EXISTS idx_outcomes_merchant
                    ON verified_outcomes (merchant_id, event_id);

                CREATE TABLE IF NOT EXISTS merchant_schema_maps (
                    merchant_id TEXT PRIMARY KEY,
                    mapping_json TEXT NOT NULL,
                    sample_keys_json TEXT NOT NULL,
                    created_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS audit_logs (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    merchant_id TEXT NOT NULL,
                    event_id TEXT,
                    action TEXT NOT NULL,
                    detail_json TEXT NOT NULL,
                    created_at TEXT NOT NULL
                );
                """
            )

    def register_idempotency_key(
        self,
        dedupe_key: str,
        source_platform: str,
        merchant_id: str,
        event_id: str,
    ) -> bool:
        """Atomically record dedupe_key. Returns True if newly inserted, False if duplicate."""
        with self._connect() as conn:
            cur = conn.execute(
                """
                INSERT OR IGNORE INTO idempotency_keys
                (dedupe_key, source_platform, merchant_id, event_id, created_at)
                VALUES (?, ?, ?, ?, ?)
                """,
                (dedupe_key, source_platform, merchant_id, event_id, utc_now_iso()),
            )
            return cur.rowcount == 1

    def save_event(self, event_dict: dict[str, Any]) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                INSERT OR REPLACE INTO return_events
                (event_id, merchant_id, order_id, source_platform, data_origin,
                 payload_json, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    event_dict["event_id"],
                    event_dict["merchant_id"],
                    event_dict["order"]["order_id"],
                    event_dict["source_platform"],
                    event_dict.get("data_origin", "real_webhook"),
                    json.dumps(event_dict),
                    utc_now_iso(),
                ),
            )

    def get_event(self, event_id: str, merchant_id: str | None = None) -> dict[str, Any] | None:
        with self._connect() as conn:
            if merchant_id:
                row = conn.execute(
                    "SELECT payload_json FROM return_events WHERE event_id = ? AND merchant_id = ?",
                    (event_id, merchant_id),
                ).fetchone()
            else:
                row = conn.execute(
                    "SELECT payload_json FROM return_events WHERE event_id = ?",
                    (event_id,),
                ).fetchone()
            return json.loads(row["payload_json"]) if row else None

    def list_events(self, merchant_id: str, limit: int = 100) -> list[dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT payload_json FROM return_events
                WHERE merchant_id = ?
                ORDER BY created_at ASC, rowid ASC
                LIMIT ?
                """,
                (merchant_id, limit),
            ).fetchall()
            return [json.loads(r["payload_json"]) for r in rows]

    def save_decision(self, decision_dict: dict[str, Any]) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                INSERT OR REPLACE INTO decisions
                (event_id, merchant_id, order_id, score, band, mode_badge,
                 decision_json, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    decision_dict["event_id"],
                    decision_dict["merchant_id"],
                    decision_dict["order_id"],
                    int(decision_dict["score"]),
                    decision_dict["band"],
                    decision_dict["mode_badge"],
                    json.dumps(decision_dict),
                    decision_dict.get("evaluated_at", utc_now_iso()),
                ),
            )

    def get_decision(self, event_id: str, merchant_id: str | None = None) -> dict[str, Any] | None:
        with self._connect() as conn:
            if merchant_id:
                row = conn.execute(
                    "SELECT decision_json FROM decisions WHERE event_id = ? AND merchant_id = ?",
                    (event_id, merchant_id),
                ).fetchone()
            else:
                row = conn.execute(
                    "SELECT decision_json FROM decisions WHERE event_id = ?",
                    (event_id,),
                ).fetchone()
            return json.loads(row["decision_json"]) if row else None

    def list_decisions(self, merchant_id: str, limit: int = 100) -> list[dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT decision_json FROM decisions
                WHERE merchant_id = ?
                ORDER BY created_at DESC, rowid DESC
                LIMIT ?
                """,
                (merchant_id, limit),
            ).fetchall()
            return [json.loads(r["decision_json"]) for r in rows]

    def save_verified_outcome(
        self,
        *,
        event_id: str,
        merchant_id: str,
        order_id: str,
        outcome: str,
        notes: str,
        retained_to_hindsight: bool,
    ) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO verified_outcomes
                (event_id, merchant_id, order_id, outcome, notes, retained_to_hindsight, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    event_id,
                    merchant_id,
                    order_id,
                    outcome,
                    notes,
                    1 if retained_to_hindsight else 0,
                    utc_now_iso(),
                ),
            )

    def list_verified_outcomes(self, merchant_id: str) -> list[dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT event_id, merchant_id, order_id, outcome, notes,
                       retained_to_hindsight, created_at
                FROM verified_outcomes
                WHERE merchant_id = ?
                ORDER BY id DESC
                """,
                (merchant_id,),
            ).fetchall()
            return [dict(r) for r in rows]

    def save_schema_map(
        self, merchant_id: str, mapping: dict[str, Any], sample_keys: list[str]
    ) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                INSERT OR REPLACE INTO merchant_schema_maps
                (merchant_id, mapping_json, sample_keys_json, created_at)
                VALUES (?, ?, ?, ?)
                """,
                (
                    merchant_id,
                    json.dumps(mapping),
                    json.dumps(sample_keys),
                    utc_now_iso(),
                ),
            )

    def get_schema_map(self, merchant_id: str) -> dict[str, Any] | None:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT mapping_json FROM merchant_schema_maps WHERE merchant_id = ?",
                (merchant_id,),
            ).fetchone()
            return json.loads(row["mapping_json"]) if row else None

    def log_audit(
        self, merchant_id: str, action: str, detail: dict[str, Any], event_id: str | None = None
    ) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO audit_logs (merchant_id, event_id, action, detail_json, created_at)
                VALUES (?, ?, ?, ?, ?)
                """,
                (merchant_id, event_id, action, json.dumps(detail), utc_now_iso()),
            )

    def get_live_kpis(self, merchant_id: str) -> dict[str, Any]:
        """Compute honest cumulative KPIs directly from persisted SQLite events & decisions."""
        with self._connect() as conn:
            events_rows = conn.execute(
                "SELECT event_id, payload_json FROM return_events WHERE merchant_id = ?",
                (merchant_id,),
            ).fetchall()
            decisions_rows = conn.execute(
                "SELECT event_id, score, band, decision_json FROM decisions WHERE merchant_id = ?",
                (merchant_id,),
            ).fetchall()
            outcome_count = conn.execute(
                "SELECT COUNT(*) AS c FROM verified_outcomes WHERE merchant_id = ?",
                (merchant_id,),
            ).fetchone()["c"]

        events_by_id = {r["event_id"]: json.loads(r["payload_json"]) for r in events_rows}
        loss_prevented = 0.0
        fast_tracked_count = 0
        debias_skus: set[str] = set()
        band_counts: dict[str, int] = {
            "TRUSTED_FAST_TRACK": 0,
            "SOFT_VERIFY": 0,
            "QC_HOLD": 0,
            "MANUAL_REVIEW": 0,
        }

        for row in decisions_rows:
            band = row["band"]
            band_counts[band] = band_counts.get(band, 0) + 1
            ev = events_by_id.get(row["event_id"], {})
            order_val = float(ev.get("order", {}).get("value", 0.0))
            sku = ev.get("order", {}).get("sku")
            dec = json.loads(row["decision_json"])
            badges = dec.get("protection_badges", [])
            if band in ("QC_HOLD", "MANUAL_REVIEW"):
                loss_prevented += order_val
            if band == "TRUSTED_FAST_TRACK":
                fast_tracked_count += 1
            if sku and any(
                "SKU DEFECT" in b or "BAD-BATCH" in b or "ROUTE TAMPER" in b
                for b in badges
            ):
                debias_skus.add(sku)

        return {
            "merchant_id": merchant_id,
            "total_events": len(events_by_id),
            "total_decisions": len(decisions_rows),
            "loss_prevented_value": round(loss_prevented, 2),
            "honest_fast_tracked": fast_tracked_count,
            "patterns_learned": outcome_count,
            "active_debias_skus": len(debias_skus),
            "debias_sku_list": sorted(debias_skus),
            "band_counts": band_counts,
        }
