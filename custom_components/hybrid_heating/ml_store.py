"""Standalone local SQLite numerical ML collector & AI-ML protocol store (v2.5.1, Schema v2).

Strictly decoupled from analytics.db and the live heating loop:
- Never blocks coordinator updates (RAM-buffered, periodic WAL flush via executor).
- Schema v2 natively stores the closed-vocabulary symmetric ML <-> AI protocol:
  1. ml_target_map      : stable anonymized target_idx <-> HA entity_id per eco_sig_id
  2. ml_samples         : 5/10-min numerical samples + exact positional x_vec_json & proto_ver/feature_sig
  3. ml_interventions   : manual/system/beta actions encoded with closed op_code (0..5)
  4. ai_proposal_reviews: ML & AI anomalies/proposals with req_id, provider, op_code, reason_id & synced_to_ai
  5. ai_sync_state      : independent per-provider cursors (local_http vs. gemini_api) & 4-state link status
- Automatic, lossless v1 -> v2 schema migration on existing databases.
"""

from __future__ import annotations

import json
import logging
from pathlib import Path
import re
import sqlite3
import tempfile
import threading
import time
from typing import Any

from homeassistant.core import HomeAssistant

from .const import AI_ML_PROTO_VER, AI_ML_REASON_TO_ID

_LOGGER = logging.getLogger(__name__)

ML_SCHEMA_VERSION = 2
ML_FLUSH_INTERVAL_SEC = 60.0
ML_MAX_PENDING_SAMPLES = 200
ML_MAX_PENDING_INTERVENTIONS = 300
ML_ANOMALY_DEDUP_SEC = 1800.0


def _safe_slug(entry_id: str) -> str:
    slug = re.sub(r"[^a-zA-Z0-9_-]+", "_", str(entry_id or "default")).strip("_")
    return slug or "default"


def _resolve_ml_db_path(hass: HomeAssistant, entry_id: str) -> Path:
    fname = f"hybrid_heating_ml_{_safe_slug(entry_id)}.db"
    cfg_obj = getattr(hass, "config", None)
    if cfg_obj is not None and callable(getattr(cfg_obj, "path", None)):
        return Path(cfg_obj.path(".storage", fname))
    return Path(tempfile.gettempdir()) / "hybrid_heating_storage" / fname


class HybridHeatingMLStore:
    """Thread-safe, WAL-mode standalone SQLite database for numerical ML telemetry, protocol & quarantine."""

    def __init__(
        self,
        hass: HomeAssistant,
        entry_id: str,
        retention_days: int = 365,
        sample_interval_sec: int = 600,
    ) -> None:
        self.hass = hass
        self.entry_id = entry_id
        self._db_path = _resolve_ml_db_path(hass, entry_id)
        self._retention_days = max(7, min(3650, int(retention_days or 365)))
        self._sample_interval_sec = 300 if int(sample_interval_sec or 600) <= 300 else 600

        self._lock = threading.Lock()
        self._conn: sqlite3.Connection | None = None
        self._initialized = False
        self._closed = False
        self._flush_in_flight = False
        self._last_flush_mono = time.monotonic()
        self._last_flush_ts: float = 0.0
        self._last_prune_ts: float = 0.0
        self._last_sample_ts: float = 0.0

        self._pending_targets: list[tuple[Any, ...]] = []
        self._pending_samples: list[tuple[Any, ...]] = []
        self._pending_interventions: list[tuple[Any, ...]] = []
        self._pending_reviews: list[tuple[Any, ...]] = []
        self._anomaly_dedup: dict[tuple[str, str, str], float] = {}

        # RAM target map cache: eco_sig_id -> {entity_id: (target_idx, target_role)}
        self._target_cache: dict[str, dict[str, tuple[int, str]]] = {}

        self._cached_samples_count: int = 0
        self._cached_interventions_count: int = 0
        self._cached_pending_reviews: int = 0
        self._cached_resolved_reviews: int = 0

    @property
    def db_path(self) -> Path:
        return self._db_path

    @property
    def cached_summary(self) -> dict[str, Any]:
        with self._lock:
            return {
                "samples_count": self._cached_samples_count + len(self._pending_samples),
                "interventions_count": self._cached_interventions_count + len(self._pending_interventions),
                "pending_anomalies_count": self._cached_pending_reviews + len(self._pending_reviews),
                "resolved_anomalies_count": self._cached_resolved_reviews,
                "last_sample_ts": round(self._last_sample_ts, 0) if self._last_sample_ts > 0 else None,
                "last_flush_ts": round(self._last_flush_ts, 0) if self._last_flush_ts > 0 else None,
                "schema_version": ML_SCHEMA_VERSION,
            }

    def configure(self, retention_days: int | None = None, sample_interval_sec: int | None = None) -> None:
        with self._lock:
            if retention_days is not None:
                self._retention_days = max(7, min(3650, int(retention_days)))
            if sample_interval_sec is not None:
                self._sample_interval_sec = 300 if int(sample_interval_sec) <= 300 else 600

    async def _run_db(self, func, *args):
        if hasattr(self.hass, "async_add_executor_job"):
            return await self.hass.async_add_executor_job(func, *args)
        return func(*args)

    async def async_initialize(self) -> None:
        await self._run_db(self._init_sync)

    def _init_sync(self) -> None:
        with self._lock:
            if self._closed:
                return
            self._open_connection_locked()
            self._ensure_schema_locked()
            self._load_target_cache_locked()
            self._refresh_counters_locked()
            self._initialized = True

    def _open_connection_locked(self) -> None:
        if self._conn is not None:
            return
        self._db_path.parent.mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(
            str(self._db_path),
            timeout=15.0,
            isolation_level=None,
            check_same_thread=False,
        )
        conn.execute("PRAGMA journal_mode=WAL")
        conn.execute("PRAGMA synchronous=NORMAL")
        conn.execute("PRAGMA temp_store=MEMORY")
        conn.execute("PRAGMA cache_size=-1024")
        conn.execute("PRAGMA busy_timeout=15000")
        self._conn = conn

    def _ensure_columns_locked(self, cur: sqlite3.Cursor, table: str, cols: list[tuple[str, str]]) -> None:
        existing = {row[1] for row in cur.execute(f"PRAGMA table_info({table})").fetchall()}
        for col_name, col_def in cols:
            if col_name not in existing:
                cur.execute(f"ALTER TABLE {table} ADD COLUMN {col_name} {col_def}")

    def _ensure_schema_locked(self) -> None:
        assert self._conn is not None
        cur = self._conn.cursor()
        cur.execute(
            """
            CREATE TABLE IF NOT EXISTS ml_meta (
                key TEXT PRIMARY KEY,
                value TEXT NOT NULL
            )
            """
        )
        cur.execute(
            """
            CREATE TABLE IF NOT EXISTS ml_target_map (
                eco_sig_id TEXT NOT NULL,
                target_idx INTEGER NOT NULL,
                target_role TEXT NOT NULL,
                entity_id TEXT NOT NULL,
                created_ts INTEGER NOT NULL,
                PRIMARY KEY (eco_sig_id, target_idx),
                UNIQUE (eco_sig_id, entity_id)
            )
            """
        )
        cur.execute(
            """
            CREATE TABLE IF NOT EXISTS ml_samples (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                ts_unix INTEGER NOT NULL,
                eco_sig_id TEXT NOT NULL,
                proto_ver INTEGER NOT NULL DEFAULT 1,
                feature_sig TEXT NOT NULL DEFAULT '',
                sample_sec INTEGER NOT NULL DEFAULT 600,
                x_vec_json TEXT NOT NULL DEFAULT '[]',
                in_energy_wh REAL,
                out_heat_wh REAL,
                delta_t_c REAL,
                decay_dt_per_h REAL,
                ambient_c REAL,
                buffer_top_c REAL,
                buffer_ret_c REAL,
                hx_drop_c REAL,
                is_mild_outside INTEGER NOT NULL DEFAULT 0,
                is_priming_or_antistick INTEGER NOT NULL DEFAULT 0,
                anomaly_flag INTEGER NOT NULL DEFAULT 0,
                exclude_training INTEGER NOT NULL DEFAULT 0,
                synced_to_ai INTEGER NOT NULL DEFAULT 0,
                meta_json TEXT NOT NULL DEFAULT '{}'
            )
            """
        )
        # Lossless v1 -> v2 column upgrades on ml_samples
        self._ensure_columns_locked(cur, "ml_samples", [
            ("proto_ver", "INTEGER NOT NULL DEFAULT 1"),
            ("feature_sig", "TEXT NOT NULL DEFAULT ''"),
            ("x_vec_json", "TEXT NOT NULL DEFAULT '[]'"),
            ("synced_to_ai", "INTEGER NOT NULL DEFAULT 0"),
        ])
        cur.execute("CREATE INDEX IF NOT EXISTS idx_ml_samples_ts ON ml_samples(ts_unix, eco_sig_id)")
        cur.execute("CREATE INDEX IF NOT EXISTS idx_ml_samples_sync ON ml_samples(synced_to_ai, id)")

        cur.execute(
            """
            CREATE TABLE IF NOT EXISTS ml_interventions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                ts_unix INTEGER NOT NULL,
                eco_sig_id TEXT NOT NULL,
                source TEXT NOT NULL,
                op_code INTEGER NOT NULL DEFAULT 0,
                target_idx INTEGER NOT NULL DEFAULT 0,
                val_int INTEGER NOT NULL DEFAULT 0,
                action_type TEXT NOT NULL,
                synced_to_ai INTEGER NOT NULL DEFAULT 0,
                payload_json TEXT NOT NULL DEFAULT '{}'
            )
            """
        )
        self._ensure_columns_locked(cur, "ml_interventions", [
            ("op_code", "INTEGER NOT NULL DEFAULT 0"),
            ("target_idx", "INTEGER NOT NULL DEFAULT 0"),
            ("val_int", "INTEGER NOT NULL DEFAULT 0"),
            ("synced_to_ai", "INTEGER NOT NULL DEFAULT 0"),
        ])
        cur.execute("CREATE INDEX IF NOT EXISTS idx_ml_interventions_ts ON ml_interventions(ts_unix)")

        cur.execute(
            """
            CREATE TABLE IF NOT EXISTS ai_proposal_reviews (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                req_id INTEGER,
                sample_ts_unix INTEGER NOT NULL,
                eco_sig_id TEXT NOT NULL,
                proto_ver INTEGER NOT NULL DEFAULT 1,
                provider TEXT NOT NULL DEFAULT 'ml',
                source TEXT NOT NULL DEFAULT 'ml',
                op_code INTEGER NOT NULL DEFAULT 5,
                target_idx INTEGER NOT NULL DEFAULT 0,
                val_int INTEGER NOT NULL DEFAULT 0,
                confidence INTEGER,
                ttl_sec INTEGER,
                anomaly_type TEXT NOT NULL DEFAULT 'generic',
                room_or_entity TEXT NOT NULL DEFAULT '',
                summary TEXT NOT NULL DEFAULT '',
                proposal_json TEXT NOT NULL DEFAULT '{}',
                ml_verdict TEXT NOT NULL DEFAULT 'hold',
                review_status TEXT NOT NULL DEFAULT 'pending_review',
                reason_id INTEGER,
                reason_code TEXT,
                train_quarantine INTEGER NOT NULL DEFAULT 1,
                resolved_ts_unix INTEGER,
                synced_to_ai INTEGER NOT NULL DEFAULT 0,
                note TEXT
            )
            """
        )
        self._ensure_columns_locked(cur, "ai_proposal_reviews", [
            ("req_id", "INTEGER"),
            ("proto_ver", "INTEGER NOT NULL DEFAULT 1"),
            ("provider", "TEXT NOT NULL DEFAULT 'ml'"),
            ("op_code", "INTEGER NOT NULL DEFAULT 5"),
            ("target_idx", "INTEGER NOT NULL DEFAULT 0"),
            ("val_int", "INTEGER NOT NULL DEFAULT 0"),
            ("confidence", "INTEGER"),
            ("ttl_sec", "INTEGER"),
            ("reason_id", "INTEGER"),
            ("synced_to_ai", "INTEGER NOT NULL DEFAULT 0"),
        ])
        cur.execute("CREATE INDEX IF NOT EXISTS idx_ai_reviews_status ON ai_proposal_reviews(review_status, sample_ts_unix)")
        cur.execute("CREATE INDEX IF NOT EXISTS idx_ai_reviews_sync ON ai_proposal_reviews(synced_to_ai, id)")

        cur.execute(
            """
            CREATE TABLE IF NOT EXISTS ai_sync_state (
                provider TEXT PRIMARY KEY,
                proto_ver INTEGER NOT NULL DEFAULT 1,
                last_req_id INTEGER NOT NULL DEFAULT 0,
                last_synced_sample_id INTEGER NOT NULL DEFAULT 0,
                last_synced_intervention_id INTEGER NOT NULL DEFAULT 0,
                last_synced_review_id INTEGER NOT NULL DEFAULT 0,
                link_state TEXT NOT NULL DEFAULT 'disabled',
                last_seen_ts INTEGER,
                last_error TEXT NOT NULL DEFAULT ''
            )
            """
        )
        cur.execute(
            "INSERT OR REPLACE INTO ml_meta(key, value) VALUES ('schema_version', ?)",
            (str(ML_SCHEMA_VERSION),),
        )
        self._conn.commit()

    def _load_target_cache_locked(self) -> None:
        if self._conn is None:
            return
        try:
            rows = self._conn.execute(
                "SELECT eco_sig_id, target_idx, target_role, entity_id FROM ml_target_map ORDER BY target_idx ASC"
            ).fetchall()
            self._target_cache.clear()
            for eco, tidx, trole, eid in rows:
                self._target_cache.setdefault(str(eco), {})[str(eid)] = (int(tidx), str(trole))
        except Exception as err:
            _LOGGER.debug("ML target cache load error: %s", err)

    def _refresh_counters_locked(self) -> None:
        if self._conn is None:
            return
        try:
            cur = self._conn.cursor()
            self._cached_samples_count = int(cur.execute("SELECT COUNT(*) FROM ml_samples").fetchone()[0] or 0)
            self._cached_interventions_count = int(cur.execute("SELECT COUNT(*) FROM ml_interventions").fetchone()[0] or 0)
            self._cached_pending_reviews = int(
                cur.execute("SELECT COUNT(*) FROM ai_proposal_reviews WHERE review_status = 'pending_review'").fetchone()[0] or 0
            )
            self._cached_resolved_reviews = int(
                cur.execute("SELECT COUNT(*) FROM ai_proposal_reviews WHERE review_status != 'pending_review'").fetchone()[0] or 0
            )
            row_ts = cur.execute("SELECT MAX(ts_unix) FROM ml_samples").fetchone()
            if row_ts and row_ts[0] is not None:
                self._last_sample_ts = max(self._last_sample_ts, float(row_ts[0]))
        except Exception as err:
            _LOGGER.debug("ML store counter refresh error: %s", err)

    def _schedule_flush_locked(self, force: bool = False) -> None:
        if self._closed or not self._initialized or self._flush_in_flight:
            return
        now_mono = time.monotonic()
        if force or (now_mono - self._last_flush_mono) >= ML_FLUSH_INTERVAL_SEC:
            self._flush_in_flight = True
            if hasattr(self.hass, "async_create_task"):
                self.hass.async_create_task(self._async_background_flush())

    # ------------------------------------------------------------------
    # Stable anonymized target_idx <-> entity_id mapping
    # ------------------------------------------------------------------
    def ensure_target_idx(self, eco_sig_id: str, entity_id: str, target_role: str = "system") -> int:
        """Returns stable integer target_idx for (eco_sig_id, entity_id). Index 0 is reserved for 'system'."""
        eco = str(eco_sig_id or "default")
        eid = str(entity_id or "system").strip() or "system"
        role = str(target_role or "system")[:24]
        if eid == "system" and role == "system":
            return 0
        with self._lock:
            emap = self._target_cache.setdefault(eco, {})
            if eid in emap:
                return emap[eid][0]
            used = {pair[0] for pair in emap.values()}
            next_idx = 1
            while next_idx in used:
                next_idx += 1
            emap[eid] = (next_idx, role)
            self._pending_targets.append((eco, next_idx, role, eid, int(time.time())))
            self._schedule_flush_locked(force=False)
            return next_idx

    def get_target_map(self, eco_sig_id: str) -> list[dict[str, Any]]:
        """Returns sorted target_map entries: [{idx, role, entity_id}, ...], always including idx=0 system."""
        eco = str(eco_sig_id or "default")
        with self._lock:
            emap = dict(self._target_cache.get(eco, {}))
        items = [{"idx": 0, "role": "system", "entity_id": "system"}]
        for eid, (tidx, trole) in sorted(emap.items(), key=lambda kv: kv[1][0]):
            items.append({"idx": int(tidx), "role": trole, "entity_id": eid})
        return items

    def resolve_entity_by_idx(self, eco_sig_id: str, target_idx: int) -> tuple[str, str] | None:
        """Resolves (entity_id, target_role) for a target_idx in eco_sig_id."""
        if int(target_idx) == 0:
            return ("system", "system")
        eco = str(eco_sig_id or "default")
        with self._lock:
            emap = self._target_cache.get(eco, {})
            for eid, (tidx, trole) in emap.items():
                if tidx == int(target_idx):
                    return (eid, trole)
        return None

    # ------------------------------------------------------------------
    # Non-blocking recording (samples, interventions, reviews)
    # ------------------------------------------------------------------
    def record_sample(
        self,
        ts_unix: float,
        eco_sig_id: str,
        *,
        proto_ver: int = AI_ML_PROTO_VER,
        feature_sig: str = "",
        x_vec: list[float] | None = None,
        sample_sec: int | None = None,
        in_energy_wh: float | None = None,
        out_heat_wh: float | None = None,
        delta_t_c: float | None = None,
        decay_dt_per_h: float | None = None,
        ambient_c: float | None = None,
        buffer_top_c: float | None = None,
        buffer_ret_c: float | None = None,
        hx_drop_c: float | None = None,
        is_mild_outside: bool = False,
        is_priming_or_antistick: bool = False,
        anomaly_flag: bool = False,
        exclude_training: bool = False,
        meta: dict[str, Any] | None = None,
    ) -> bool:
        """Queues a numerical sample if the configured sampling interval has elapsed (zero blocking I/O)."""
        if self._closed:
            return False
        ts_int = int(ts_unix)
        with self._lock:
            eff_interval = int(sample_sec or self._sample_interval_sec)
            if self._last_sample_ts > 0 and (ts_unix - self._last_sample_ts) < max(60, eff_interval - 5):
                return False
            self._last_sample_ts = float(ts_unix)
            excl = 1 if (exclude_training or is_priming_or_antistick) else 0
            x_str = json.dumps(x_vec if x_vec is not None else [], separators=(",", ":"))
            meta_str = json.dumps(meta or {}, ensure_ascii=False, separators=(",", ":"))
            self._pending_samples.append((
                ts_int,
                str(eco_sig_id or "default"),
                int(proto_ver),
                str(feature_sig or "")[:24],
                eff_interval,
                x_str,
                round(float(in_energy_wh), 2) if in_energy_wh is not None else None,
                round(float(out_heat_wh), 2) if out_heat_wh is not None else None,
                round(float(delta_t_c), 2) if delta_t_c is not None else None,
                round(float(decay_dt_per_h), 3) if decay_dt_per_h is not None else None,
                round(float(ambient_c), 2) if ambient_c is not None else None,
                round(float(buffer_top_c), 2) if buffer_top_c is not None else None,
                round(float(buffer_ret_c), 2) if buffer_ret_c is not None else None,
                round(float(hx_drop_c), 2) if hx_drop_c is not None else None,
                1 if is_mild_outside else 0,
                1 if is_priming_or_antistick else 0,
                1 if anomaly_flag else 0,
                excl,
                0,
                meta_str,
            ))
            if len(self._pending_samples) > ML_MAX_PENDING_SAMPLES:
                self._pending_samples = self._pending_samples[-ML_MAX_PENDING_SAMPLES:]
            self._schedule_flush_locked(force=True)
            return True

    def record_intervention(
        self,
        ts_unix: float,
        eco_sig_id: str,
        source: str,
        action_type: str,
        payload: dict[str, Any] | None = None,
        *,
        op_code: int = 0,
        target_idx: int = 0,
        val_int: int = 0,
    ) -> None:
        if self._closed:
            return
        with self._lock:
            self._pending_interventions.append((
                int(ts_unix),
                str(eco_sig_id or "default"),
                str(source or "system")[:32],
                int(op_code),
                int(target_idx),
                int(val_int),
                str(action_type or "event")[:64],
                0,
                json.dumps(payload or {}, ensure_ascii=False, separators=(",", ":")),
            ))
            if len(self._pending_interventions) > ML_MAX_PENDING_INTERVENTIONS:
                self._pending_interventions = self._pending_interventions[-ML_MAX_PENDING_INTERVENTIONS:]
            self._schedule_flush_locked(force=False)

    def record_anomaly_review(
        self,
        ts_unix: float,
        eco_sig_id: str,
        *,
        source: str = "ml",
        provider: str = "ml",
        req_id: int | None = None,
        proto_ver: int = AI_ML_PROTO_VER,
        op_code: int = 5,
        target_idx: int = 0,
        val_int: int = 0,
        confidence: int | None = None,
        ttl_sec: int | None = None,
        anomaly_type: str = "generic",
        room_or_entity: str = "",
        summary: str = "",
        proposal: dict[str, Any] | None = None,
        ml_verdict: str = "hold",
        dedup_sec: float = ML_ANOMALY_DEDUP_SEC,
    ) -> bool:
        """Flags an ML anomaly or AI coded proposal into pending_review quarantine (deduplicated)."""
        if self._closed:
            return False
        src = "ai" if str(source).lower() == "ai" else "ml"
        prov = str(provider or src)[:24]
        atype = str(anomaly_type or "generic")[:64]
        target = str(room_or_entity or "")[:128]
        dkey = (src, atype, target)
        with self._lock:
            last_t = self._anomaly_dedup.get(dkey, 0.0)
            if dedup_sec > 0 and (ts_unix - last_t) < dedup_sec:
                return False
            self._anomaly_dedup[dkey] = float(ts_unix)
            verdict = ml_verdict if ml_verdict in ("pass", "hold", "reject", "expired") else "hold"
            self._pending_reviews.append((
                int(req_id) if req_id is not None else None,
                int(ts_unix),
                str(eco_sig_id or "default"),
                int(proto_ver),
                prov,
                src,
                int(op_code),
                int(target_idx),
                int(val_int),
                int(confidence) if confidence is not None else None,
                int(ttl_sec) if ttl_sec is not None else None,
                atype,
                target,
                str(summary or atype)[:240],
                json.dumps(proposal or {}, ensure_ascii=False, separators=(",", ":")),
                verdict,
                "pending_review",
                None,
                None,
                1,
                None,
                0,
                None,
            ))
            self._schedule_flush_locked(force=True)
            return True

    async def _async_background_flush(self) -> None:
        try:
            await self.async_flush()
        except Exception as err:
            _LOGGER.debug("ML store background flush error: %s", err)
        finally:
            with self._lock:
                self._flush_in_flight = False

    async def async_flush(self) -> None:
        await self._run_db(self._flush_sync)

    def _flush_sync(self) -> None:
        with self._lock:
            if self._closed:
                return
            targets = self._pending_targets
            samples = self._pending_samples
            interventions = self._pending_interventions
            reviews = self._pending_reviews
            if not targets and not samples and not interventions and not reviews:
                return
            self._pending_targets = []
            self._pending_samples = []
            self._pending_interventions = []
            self._pending_reviews = []
            self._last_flush_mono = time.monotonic()

            try:
                self._open_connection_locked()
                assert self._conn is not None
                cur = self._conn.cursor()
                cur.execute("BEGIN IMMEDIATE")
                if targets:
                    cur.executemany(
                        """
                        INSERT OR IGNORE INTO ml_target_map(
                            eco_sig_id, target_idx, target_role, entity_id, created_ts
                        ) VALUES (?, ?, ?, ?, ?)
                        """,
                        targets,
                    )
                if samples:
                    cur.executemany(
                        """
                        INSERT INTO ml_samples(
                            ts_unix, eco_sig_id, proto_ver, feature_sig, sample_sec, x_vec_json,
                            in_energy_wh, out_heat_wh, delta_t_c, decay_dt_per_h,
                            ambient_c, buffer_top_c, buffer_ret_c, hx_drop_c,
                            is_mild_outside, is_priming_or_antistick,
                            anomaly_flag, exclude_training, synced_to_ai, meta_json
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                        """,
                        samples,
                    )
                if interventions:
                    cur.executemany(
                        """
                        INSERT INTO ml_interventions(
                            ts_unix, eco_sig_id, source, op_code, target_idx, val_int,
                            action_type, synced_to_ai, payload_json
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                        """,
                        interventions,
                    )
                if reviews:
                    cur.executemany(
                        """
                        INSERT INTO ai_proposal_reviews(
                            req_id, sample_ts_unix, eco_sig_id, proto_ver, provider, source,
                            op_code, target_idx, val_int, confidence, ttl_sec,
                            anomaly_type, room_or_entity, summary, proposal_json, ml_verdict,
                            review_status, reason_id, reason_code, train_quarantine,
                            resolved_ts_unix, synced_to_ai, note
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                        """,
                        reviews,
                    )
                now_ts = time.time()
                if (now_ts - self._last_prune_ts) >= 21600.0:
                    cutoff = int(now_ts - (self._retention_days * 86400))
                    cur.execute("DELETE FROM ml_samples WHERE ts_unix < ?", (cutoff,))
                    cur.execute("DELETE FROM ml_interventions WHERE ts_unix < ?", (cutoff,))
                    self._last_prune_ts = now_ts
                self._conn.commit()
                self._last_flush_ts = now_ts
                self._refresh_counters_locked()
            except Exception as err:
                _LOGGER.warning("ML store flush failed: %s", err)
                try:
                    if self._conn is not None:
                        self._conn.rollback()
                except Exception:
                    pass

    # ------------------------------------------------------------------
    # Per-provider sync state, req_id & cursor batching
    # ------------------------------------------------------------------
    async def async_next_req_id(self, provider: str) -> int:
        return await self._run_db(self._next_req_id_sync, provider)

    def _next_req_id_sync(self, provider: str) -> int:
        prov = str(provider or "local_http")[:32]
        with self._lock:
            self._open_connection_locked()
            assert self._conn is not None
            cur = self._conn.cursor()
            cur.execute("BEGIN IMMEDIATE")
            row = cur.execute(
                "SELECT last_req_id FROM ai_sync_state WHERE provider = ?", (prov,)
            ).fetchone()
            nxt = int(row[0] or 0) + 1 if row else 1
            cur.execute(
                """
                INSERT INTO ai_sync_state(provider, proto_ver, last_req_id)
                VALUES (?, ?, ?)
                ON CONFLICT(provider) DO UPDATE SET last_req_id = excluded.last_req_id
                """,
                (prov, AI_ML_PROTO_VER, nxt),
            )
            self._conn.commit()
            return nxt

    async def async_get_sync_state(self, provider: str) -> dict[str, Any]:
        return await self._run_db(self._get_sync_state_sync, provider)

    def _get_sync_state_sync(self, provider: str) -> dict[str, Any]:
        prov = str(provider or "none")[:32]
        with self._lock:
            if self._closed:
                return {"provider": prov, "link_state": "disabled"}
            self._open_connection_locked()
            assert self._conn is not None
            row = self._conn.execute(
                """
                SELECT provider, proto_ver, last_req_id,
                       last_synced_sample_id, last_synced_intervention_id, last_synced_review_id,
                       link_state, last_seen_ts, last_error
                FROM ai_sync_state WHERE provider = ?
                """,
                (prov,),
            ).fetchone()
            if not row:
                return {
                    "provider": prov,
                    "proto_ver": AI_ML_PROTO_VER,
                    "last_req_id": 0,
                    "last_synced_sample_id": 0,
                    "last_synced_intervention_id": 0,
                    "last_synced_review_id": 0,
                    "link_state": "disabled",
                    "last_seen_ts": None,
                    "last_error": "",
                }
            return {
                "provider": row[0],
                "proto_ver": int(row[1] or AI_ML_PROTO_VER),
                "last_req_id": int(row[2] or 0),
                "last_synced_sample_id": int(row[3] or 0),
                "last_synced_intervention_id": int(row[4] or 0),
                "last_synced_review_id": int(row[5] or 0),
                "link_state": str(row[6] or "disabled"),
                "last_seen_ts": int(row[7]) if row[7] is not None else None,
                "last_error": str(row[8] or ""),
            }

    async def async_update_sync_state(
        self,
        provider: str,
        *,
        link_state: str | None = None,
        last_seen_ts: float | None = None,
        last_error: str | None = None,
        last_synced_sample_id: int | None = None,
        last_synced_intervention_id: int | None = None,
        last_synced_review_id: int | None = None,
    ) -> dict[str, Any]:
        return await self._run_db(
            self._update_sync_state_sync,
            provider,
            link_state,
            last_seen_ts,
            last_error,
            last_synced_sample_id,
            last_synced_intervention_id,
            last_synced_review_id,
        )

    def _update_sync_state_sync(
        self,
        provider: str,
        link_state: str | None,
        last_seen_ts: float | None,
        last_error: str | None,
        last_synced_sample_id: int | None,
        last_synced_intervention_id: int | None,
        last_synced_review_id: int | None,
    ) -> dict[str, Any]:
        prov = str(provider or "none")[:32]
        with self._lock:
            if self._closed:
                return {"provider": prov, "link_state": "disabled"}
            self._open_connection_locked()
            assert self._conn is not None
            cur = self._conn.cursor()
            cur.execute("BEGIN IMMEDIATE")
            cur.execute(
                "INSERT OR IGNORE INTO ai_sync_state(provider, proto_ver) VALUES (?, ?)",
                (prov, AI_ML_PROTO_VER),
            )
            sets: list[str] = []
            args: list[Any] = []
            if link_state is not None:
                sets.append("link_state = ?")
                args.append(str(link_state)[:24])
            if last_seen_ts is not None:
                sets.append("last_seen_ts = ?")
                args.append(int(last_seen_ts))
            if last_error is not None:
                sets.append("last_error = ?")
                args.append(str(last_error)[:240])
            if last_synced_sample_id is not None:
                sets.append("last_synced_sample_id = MAX(last_synced_sample_id, ?)")
                args.append(int(last_synced_sample_id))
                cur.execute("UPDATE ml_samples SET synced_to_ai = 1 WHERE id <= ?", (int(last_synced_sample_id),))
            if last_synced_intervention_id is not None:
                sets.append("last_synced_intervention_id = MAX(last_synced_intervention_id, ?)")
                args.append(int(last_synced_intervention_id))
                cur.execute("UPDATE ml_interventions SET synced_to_ai = 1 WHERE id <= ?", (int(last_synced_intervention_id),))
            if last_synced_review_id is not None:
                sets.append("last_synced_review_id = MAX(last_synced_review_id, ?)")
                args.append(int(last_synced_review_id))
                cur.execute(
                    "UPDATE ai_proposal_reviews SET synced_to_ai = 1 WHERE id <= ? AND review_status != 'pending_review'",
                    (int(last_synced_review_id),),
                )
            if sets:
                args.append(prov)
                cur.execute(f"UPDATE ai_sync_state SET {', '.join(sets)} WHERE provider = ?", args)
            self._conn.commit()
        return self._get_sync_state_sync(prov)

    async def async_get_unsynced_batch(
        self,
        provider: str,
        *,
        eco_sig_id: str | None = None,
        max_samples: int = 48,
        max_interventions: int = 48,
        max_reviews: int = 32,
    ) -> dict[str, Any]:
        await self.async_flush()
        return await self._run_db(
            self._get_unsynced_batch_sync,
            provider,
            eco_sig_id,
            max_samples,
            max_interventions,
            max_reviews,
        )

    def _get_unsynced_batch_sync(
        self,
        provider: str,
        eco_sig_id: str | None,
        max_samples: int,
        max_interventions: int,
        max_reviews: int,
    ) -> dict[str, Any]:
        prov = str(provider or "local_http")[:32]
        st = self._get_sync_state_sync(prov)
        with self._lock:
            if self._closed:
                return {"samples": [], "interventions": [], "feedback": [], "cursors": st}
            self._open_connection_locked()
            assert self._conn is not None
            cur = self._conn.cursor()

            s_where = "WHERE id > ?"
            s_args: list[Any] = [int(st["last_synced_sample_id"])]
            if eco_sig_id:
                s_where += " AND eco_sig_id = ?"
                s_args.append(str(eco_sig_id))
            s_args.append(max(1, int(max_samples)))
            s_rows = cur.execute(
                f"""
                SELECT id, ts_unix, proto_ver, feature_sig, x_vec_json,
                       in_energy_wh, out_heat_wh, delta_t_c, ambient_c,
                       buffer_top_c, buffer_ret_c, hx_drop_c,
                       anomaly_flag, exclude_training
                FROM ml_samples {s_where}
                ORDER BY id ASC LIMIT ?
                """,
                s_args,
            ).fetchall()

            i_where = "WHERE id > ?"
            i_args: list[Any] = [int(st["last_synced_intervention_id"])]
            if eco_sig_id:
                i_where += " AND eco_sig_id = ?"
                i_args.append(str(eco_sig_id))
            i_args.append(max(1, int(max_interventions)))
            i_rows = cur.execute(
                f"""
                SELECT id, ts_unix, source, op_code, target_idx, val_int, action_type
                FROM ml_interventions {i_where}
                ORDER BY id ASC LIMIT ?
                """,
                i_args,
            ).fetchall()

            r_where = "WHERE id > ? AND review_status != 'pending_review'"
            r_args: list[Any] = [int(st["last_synced_review_id"])]
            if eco_sig_id:
                r_where += " AND eco_sig_id = ?"
                r_args.append(str(eco_sig_id))
            r_args.append(max(1, int(max_reviews)))
            r_rows = cur.execute(
                f"""
                SELECT id, req_id, sample_ts_unix, op_code, target_idx, val_int,
                       review_status, reason_id, reason_code, train_quarantine
                FROM ai_proposal_reviews {r_where}
                ORDER BY id ASC LIMIT ?
                """,
                r_args,
            ).fetchall()

            samples = []
            for r in s_rows:
                try:
                    xv = json.loads(r[4]) if r[4] else []
                except Exception:
                    xv = []
                samples.append({
                    "id": int(r[0]),
                    "ts": int(r[1]),
                    "v": int(r[2] or AI_ML_PROTO_VER),
                    "fsig": str(r[3] or ""),
                    "x": xv,
                    "in_wh": r[5],
                    "out_wh": r[6],
                    "dt": r[7],
                    "amb": r[8],
                    "buf": r[9],
                    "ret": r[10],
                    "hx": r[11],
                    "anom": int(r[12] or 0),
                    "excl": int(r[13] or 0),
                })

            interventions = [
                {
                    "id": int(r[0]),
                    "ts": int(r[1]),
                    "src": r[2],
                    "op": int(r[3] or 0),
                    "idx": int(r[4] or 0),
                    "val": int(r[5] or 0),
                    "act": r[6],
                }
                for r in i_rows
            ]

            feedback = [
                {
                    "id": int(r[0]),
                    "req": int(r[1]) if r[1] is not None else 0,
                    "ts": int(r[2]),
                    "op": int(r[3] or 5),
                    "idx": int(r[4] or 0),
                    "val": int(r[5] or 0),
                    "approved": 1 if r[6] == "approved" else 0,
                    "reason_id": int(r[7]) if r[7] is not None else int(AI_ML_REASON_TO_ID.get(str(r[8] or "other"), 5)),
                    "quarantine": int(r[9] or 0),
                }
                for r in r_rows
            ]

            return {
                "samples": samples,
                "interventions": interventions,
                "feedback": feedback,
                "max_sample_id": samples[-1]["id"] if samples else int(st["last_synced_sample_id"]),
                "max_intervention_id": interventions[-1]["id"] if interventions else int(st["last_synced_intervention_id"]),
                "max_review_id": feedback[-1]["id"] if feedback else int(st["last_synced_review_id"]),
                "cursors": st,
            }

    async def async_get_recent_context_summary(self, eco_sig_id: str, hours: int = 24) -> dict[str, Any]:
        await self.async_flush()
        return await self._run_db(self._get_recent_context_summary_sync, eco_sig_id, hours)

    def _get_recent_context_summary_sync(self, eco_sig_id: str, hours: int) -> dict[str, Any]:
        since_ts = int(time.time() - max(1, int(hours)) * 3600)
        with self._lock:
            if self._closed:
                return {"window_h": hours, "samples_n": 0, "recent_rows": []}
            self._open_connection_locked()
            assert self._conn is not None
            cur = self._conn.cursor()
            agg = cur.execute(
                """
                SELECT COUNT(*),
                       AVG(ambient_c), AVG(buffer_top_c), AVG(delta_t_c), AVG(hx_drop_c),
                       SUM(COALESCE(in_energy_wh, 0)), SUM(COALESCE(out_heat_wh, 0)),
                       SUM(CASE WHEN anomaly_flag = 1 THEN 1 ELSE 0 END)
                FROM ml_samples
                WHERE eco_sig_id = ? AND ts_unix >= ? AND exclude_training = 0
                """,
                (str(eco_sig_id), since_ts),
            ).fetchone()
            rec = cur.execute(
                """
                SELECT ts_unix, x_vec_json, anomaly_flag
                FROM ml_samples
                WHERE eco_sig_id = ? AND ts_unix >= ?
                ORDER BY ts_unix DESC LIMIT 12
                """,
                (str(eco_sig_id), since_ts),
            ).fetchall()
            recent_rows = []
            for r in reversed(rec):
                try:
                    xv = json.loads(r[1]) if r[1] else []
                except Exception:
                    xv = []
                recent_rows.append([int(r[0]), xv, int(r[2] or 0)])
            return {
                "window_h": int(hours),
                "samples_n": int(agg[0] or 0) if agg else 0,
                "avg_amb_c": round(float(agg[1]), 1) if (agg and agg[1] is not None) else None,
                "avg_buf_c": round(float(agg[2]), 1) if (agg and agg[2] is not None) else None,
                "avg_dt_c": round(float(agg[3]), 1) if (agg and agg[3] is not None) else None,
                "avg_hx_c": round(float(agg[4]), 1) if (agg and agg[4] is not None) else None,
                "sum_in_wh": round(float(agg[5] or 0.0), 1) if agg else 0.0,
                "sum_out_wh": round(float(agg[6] or 0.0), 1) if agg else 0.0,
                "anom_cnt": int(agg[7] or 0) if agg else 0,
                "recent_rows": recent_rows,
            }

    # ------------------------------------------------------------------
    # Reviews list & resolve
    # ------------------------------------------------------------------
    async def async_list_reviews(self, limit: int = 100) -> dict[str, Any]:
        await self.async_flush()
        return await self._run_db(self._list_reviews_sync, limit)

    def _list_reviews_sync(self, limit: int) -> dict[str, Any]:
        lim = max(10, min(300, int(limit or 100)))
        with self._lock:
            if self._closed:
                return {"pending": [], "resolved": [], "pending_count": 0, "resolved_count": 0}
            self._open_connection_locked()
            assert self._conn is not None
            cur = self._conn.cursor()

            def _row_to_dict(r) -> dict[str, Any]:
                try:
                    prop = json.loads(r[14]) if r[14] else {}
                except Exception:
                    prop = {}
                return {
                    "id": int(r[0]),
                    "req_id": int(r[1]) if r[1] is not None else None,
                    "sample_ts_unix": int(r[2]),
                    "eco_sig_id": r[3],
                    "proto_ver": int(r[4] or AI_ML_PROTO_VER),
                    "provider": str(r[5] or "ml"),
                    "source": str(r[6] or "ml"),
                    "op_code": int(r[7] if r[7] is not None else 5),
                    "target_idx": int(r[8] or 0),
                    "val_int": int(r[9] or 0),
                    "confidence": int(r[10]) if r[10] is not None else None,
                    "ttl_sec": int(r[11]) if r[11] is not None else None,
                    "anomaly_type": r[12],
                    "room_or_entity": r[13],
                    "summary": r[15],
                    "proposal": prop,
                    "ml_verdict": r[16],
                    "review_status": r[17],
                    "reason_id": int(r[18]) if r[18] is not None else None,
                    "reason_code": r[19],
                    "train_quarantine": bool(r[20]),
                    "resolved_ts_unix": int(r[21]) if r[21] is not None else None,
                    "synced_to_ai": bool(r[22]),
                    "note": r[23] or "",
                }

            cols = (
                "id, req_id, sample_ts_unix, eco_sig_id, proto_ver, provider, source, "
                "op_code, target_idx, val_int, confidence, ttl_sec, "
                "anomaly_type, room_or_entity, proposal_json, summary, ml_verdict, "
                "review_status, reason_id, reason_code, train_quarantine, resolved_ts_unix, synced_to_ai, note"
            )
            p_rows = cur.execute(
                f"SELECT {cols} FROM ai_proposal_reviews WHERE review_status = 'pending_review' "
                "ORDER BY sample_ts_unix DESC, id DESC LIMIT ?",
                (lim,),
            ).fetchall()
            r_rows = cur.execute(
                f"SELECT {cols} FROM ai_proposal_reviews WHERE review_status != 'pending_review' "
                "ORDER BY COALESCE(resolved_ts_unix, sample_ts_unix) DESC, id DESC LIMIT ?",
                (lim,),
            ).fetchall()
            self._refresh_counters_locked()
            return {
                "pending": [_row_to_dict(r) for r in p_rows],
                "resolved": [_row_to_dict(r) for r in r_rows],
                "pending_count": self._cached_pending_reviews,
                "resolved_count": self._cached_resolved_reviews,
            }

    async def async_resolve_review(
        self,
        review_id: int,
        decision: str,
        reason_code: str | None = None,
        note: str | None = None,
    ) -> dict[str, Any]:
        await self.async_flush()
        return await self._run_db(self._resolve_review_sync, review_id, decision, reason_code, note)

    def _resolve_review_sync(
        self,
        review_id: int,
        decision: str,
        reason_code: str | None,
        note: str | None,
    ) -> dict[str, Any]:
        with self._lock:
            if self._closed:
                return {"ok": False, "error": "db_closed"}
            self._open_connection_locked()
            assert self._conn is not None
            cur = self._conn.cursor()
            row = cur.execute(
                "SELECT id, sample_ts_unix, eco_sig_id FROM ai_proposal_reviews WHERE id = ?",
                (int(review_id),),
            ).fetchone()
            if not row:
                return {"ok": False, "error": "not_found"}

            now_int = int(time.time())
            dec = str(decision or "approve").lower()
            if dec == "approve":
                new_status = "approved"
                rc = "approved"
                rid = int(AI_ML_REASON_TO_ID["approved"])
                quarantine = 0
            else:
                new_status = "labeled"
                rc = str(reason_code or "other")[:32]
                rid = int(AI_ML_REASON_TO_ID.get(rc, AI_ML_REASON_TO_ID["other"]))
                quarantine = 1

            clean_note = str(note or "").strip()[:240]
            cur.execute("BEGIN IMMEDIATE")
            cur.execute(
                """
                UPDATE ai_proposal_reviews
                SET review_status = ?, reason_id = ?, reason_code = ?, train_quarantine = ?,
                    resolved_ts_unix = ?, synced_to_ai = 0, note = ?
                WHERE id = ?
                """,
                (new_status, rid, rc, quarantine, now_int, clean_note, int(review_id)),
            )
            sample_ts = int(row[1])
            if quarantine == 1:
                cur.execute(
                    """
                    UPDATE ml_samples
                    SET anomaly_flag = 1, exclude_training = 1
                    WHERE ts_unix BETWEEN ? AND ?
                    """,
                    (sample_ts - 600, sample_ts + 600),
                )
            self._conn.commit()
            self._refresh_counters_locked()
            return {
                "ok": True,
                "id": int(review_id),
                "review_status": new_status,
                "reason_id": rid,
                "reason_code": rc,
                "train_quarantine": bool(quarantine),
                "resolved_ts_unix": now_int,
                "pending_count": self._cached_pending_reviews,
                "resolved_count": self._cached_resolved_reviews,
            }

    # ------------------------------------------------------------------
    # Maintenance & stats
    # ------------------------------------------------------------------
    def _file_sizes_locked(self) -> tuple[int, int]:
        db_sz = self._db_path.stat().st_size if self._db_path.exists() else 0
        wal_p = Path(f"{self._db_path}-wal")
        wal_sz = wal_p.stat().st_size if wal_p.exists() else 0
        return int(db_sz), int(wal_sz)

    async def async_get_stats(self) -> dict[str, Any]:
        await self.async_flush()
        return await self._run_db(self._get_stats_sync)

    def _get_stats_sync(self) -> dict[str, Any]:
        with self._lock:
            if self._closed:
                return {"ok": False, "exists": False, "path": str(self._db_path)}
            try:
                self._open_connection_locked()
                self._refresh_counters_locked()
                db_sz, wal_sz = self._file_sizes_locked()
                cur = self._conn.cursor()
                tmap_cnt = int(cur.execute("SELECT COUNT(*) FROM ml_target_map").fetchone()[0] or 0)
                unsynced_s = int(cur.execute("SELECT COUNT(*) FROM ml_samples WHERE synced_to_ai = 0").fetchone()[0] or 0)
                unsynced_r = int(
                    cur.execute(
                        "SELECT COUNT(*) FROM ai_proposal_reviews WHERE synced_to_ai = 0 AND review_status != 'pending_review'"
                    ).fetchone()[0] or 0
                )
                return {
                    "ok": True,
                    "exists": self._db_path.exists(),
                    "path": str(self._db_path),
                    "db_size_bytes": db_sz,
                    "wal_size_bytes": wal_sz,
                    "total_size_bytes": db_sz + wal_sz,
                    "samples_count": self._cached_samples_count,
                    "interventions_count": self._cached_interventions_count,
                    "target_map_count": tmap_cnt,
                    "pending_reviews_count": self._cached_pending_reviews,
                    "resolved_reviews_count": self._cached_resolved_reviews,
                    "unsynced_samples_count": unsynced_s,
                    "unsynced_feedback_count": unsynced_r,
                    "last_sample_ts": round(self._last_sample_ts, 0) if self._last_sample_ts > 0 else None,
                    "last_flush_ts": round(self._last_flush_ts, 0) if self._last_flush_ts > 0 else None,
                    "retention_days": self._retention_days,
                    "sample_interval_sec": self._sample_interval_sec,
                    "schema_version": ML_SCHEMA_VERSION,
                }
            except Exception as err:
                return {"ok": False, "error": str(err), "path": str(self._db_path)}

    async def async_purge(self, older_than_days: int) -> dict[str, Any]:
        await self.async_flush()
        return await self._run_db(self._purge_sync, older_than_days)

    def _purge_sync(self, older_than_days: int) -> dict[str, Any]:
        days = max(1, int(older_than_days or self._retention_days))
        cutoff = int(time.time() - days * 86400)
        with self._lock:
            if self._closed:
                return {"ok": False}
            self._open_connection_locked()
            assert self._conn is not None
            cur = self._conn.cursor()
            cur.execute("BEGIN IMMEDIATE")
            cur.execute("DELETE FROM ml_samples WHERE ts_unix < ?", (cutoff,))
            del_s = cur.rowcount
            cur.execute("DELETE FROM ml_interventions WHERE ts_unix < ?", (cutoff,))
            del_i = cur.rowcount
            self._conn.commit()
            self._refresh_counters_locked()
            return {"ok": True, "deleted_samples": del_s, "deleted_interventions": del_i}

    async def async_reset(self) -> dict[str, Any]:
        return await self._run_db(self._reset_sync)

    def _reset_sync(self) -> dict[str, Any]:
        with self._lock:
            if self._closed:
                return {"ok": False}
            self._pending_targets.clear()
            self._pending_samples.clear()
            self._pending_interventions.clear()
            self._pending_reviews.clear()
            self._anomaly_dedup.clear()
            self._target_cache.clear()
            self._open_connection_locked()
            assert self._conn is not None
            cur = self._conn.cursor()
            cur.execute("BEGIN IMMEDIATE")
            cur.execute("DELETE FROM ml_target_map")
            cur.execute("DELETE FROM ml_samples")
            cur.execute("DELETE FROM ml_interventions")
            cur.execute("DELETE FROM ai_proposal_reviews")
            cur.execute("DELETE FROM ai_sync_state")
            self._conn.commit()
            try:
                cur.execute("VACUUM")
            except Exception:
                pass
            self._last_sample_ts = 0.0
            self._refresh_counters_locked()
            return {"ok": True}

    async def async_close(self) -> None:
        await self._run_db(self._close_sync)

    def _close_sync(self) -> None:
        with self._lock:
            if self._closed:
                return
        try:
            self._flush_sync()
        except Exception:
            pass
        with self._lock:
            self._closed = True
            if self._conn is not None:
                try:
                    self._conn.execute("PRAGMA wal_checkpoint(TRUNCATE)")
                except Exception:
                    pass
                try:
                    self._conn.close()
                except Exception:
                    pass
                self._conn = None
