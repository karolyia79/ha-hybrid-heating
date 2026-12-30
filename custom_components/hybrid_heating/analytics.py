"""Standalone local SQLite analytics database for Hybrid Heating Controller (v2.3.0).

Strictly isolated from Home Assistant Recorder and from live heating control / 72h ECO
adaptive learning. Uses WAL mode, periodic batched flushes to minimize flash wear,
and executes all SQLite I/O on Home Assistant's executor thread pool.
"""

from __future__ import annotations

import io
import json
import logging
import os
import re
import sqlite3
import tempfile
import threading
import time
import zipfile
from datetime import datetime
from pathlib import Path
from typing import Any

from homeassistant.core import HomeAssistant
from homeassistant.util import dt as dt_util

_LOGGER = logging.getLogger(__name__)

ANALYTICS_SCHEMA_VERSION = 1
FLUSH_INTERVAL_SEC = 300.0
EVENT_FLUSH_INTERVAL_SEC = 60.0
MAX_ZIP_BYTES = 16 * 1024 * 1024        # 16 MB compressed limit
MAX_UNZIPPED_DB_BYTES = 48 * 1024 * 1024  # 48 MB uncompressed SQLite limit
MAX_UNZIPPED_JSON_BYTES = 12 * 1024 * 1024  # 12 MB uncompressed JSON limit

ALLOWED_ZIP_MEMBERS = frozenset({"config.json", "analytics.db"})


def _safe_entry_slug(entry_id: str) -> str:
    slug = re.sub(r"[^a-zA-Z0-9_-]+", "_", str(entry_id or "default")).strip("_")
    return slug or "default"


def _resolve_db_path(hass: HomeAssistant, entry_id: str) -> Path:
    fname = f"hybrid_heating_analytics_{_safe_entry_slug(entry_id)}.db"
    cfg_obj = getattr(hass, "config", None)
    if cfg_obj is not None and callable(getattr(cfg_obj, "path", None)):
        return Path(cfg_obj.path(".storage", fname))
    return Path(tempfile.gettempdir()) / "hybrid_heating_storage" / fname


def _is_safe_zip_member(name: str) -> bool:
    if not name or "\\" in name or name.startswith("/") or ".." in name.split("/"):
        return False
    return name in ALLOWED_ZIP_MEMBERS


def inspect_backup_zip_bytes(zip_bytes: bytes) -> dict[str, Any]:
    """Safely inspects a hybrid-heating backup ZIP in memory with strict path-traversal checks."""
    if not zip_bytes or len(zip_bytes) > MAX_ZIP_BYTES:
        raise ValueError("ZIP file is empty or exceeds size limit (16 MB)")
    if not zip_bytes.startswith(b"PK"):
        raise ValueError("Not a valid ZIP archive")

    with zipfile.ZipFile(io.BytesIO(zip_bytes), "r") as zf:
        names = zf.namelist()
        for member in names:
            if not _is_safe_zip_member(member):
                raise ValueError(f"Unsupported or unsafe ZIP member: {member}")

        if "config.json" not in names:
            raise ValueError("ZIP archive does not contain config.json")

        cfg_info = zf.getinfo("config.json")
        if cfg_info.file_size > MAX_UNZIPPED_JSON_BYTES:
            raise ValueError("config.json inside ZIP exceeds size limit")
        raw_json = zf.read("config.json").decode("utf-8")
        backup_obj = json.loads(raw_json)
        if not isinstance(backup_obj, dict):
            raise ValueError("config.json is not a valid JSON object")

        has_analytics = "analytics.db" in names
        analytics_info: dict[str, Any] | None = None
        if has_analytics:
            db_info = zf.getinfo("analytics.db")
            if db_info.file_size > MAX_UNZIPPED_DB_BYTES:
                raise ValueError("analytics.db inside ZIP exceeds size limit")
            db_bytes = zf.read("analytics.db")
            analytics_info = validate_sqlite_snapshot_bytes(db_bytes)

        return {
            "backup": backup_obj,
            "has_analytics": has_analytics,
            "analytics_info": analytics_info,
        }


def extract_analytics_from_zip_bytes(zip_bytes: bytes) -> bytes | None:
    """Safely extracts only analytics.db from a backup ZIP (strict path-traversal checks)."""
    if not zip_bytes or len(zip_bytes) > MAX_ZIP_BYTES:
        raise ValueError("ZIP file is empty or exceeds size limit (16 MB)")
    with zipfile.ZipFile(io.BytesIO(zip_bytes), "r") as zf:
        for member in zf.namelist():
            if not _is_safe_zip_member(member):
                raise ValueError(f"Unsupported or unsafe ZIP member: {member}")
        if "analytics.db" not in zf.namelist():
            return None
        db_info = zf.getinfo("analytics.db")
        if db_info.file_size > MAX_UNZIPPED_DB_BYTES:
            raise ValueError("analytics.db inside ZIP exceeds size limit")
        return zf.read("analytics.db")


def validate_sqlite_snapshot_bytes(db_bytes: bytes) -> dict[str, Any]:
    """Validates raw SQLite bytes in an isolated temp file (header, integrity, schema, row counts)."""
    if not db_bytes or len(db_bytes) < 100 or not db_bytes.startswith(b"SQLite format 3\x00"):
        raise ValueError("Invalid SQLite database header")
    if len(db_bytes) > MAX_UNZIPPED_DB_BYTES:
        raise ValueError("SQLite database exceeds size limit")

    tmp_path: str | None = None
    conn: sqlite3.Connection | None = None
    try:
        with tempfile.NamedTemporaryFile(prefix="hh_val_", suffix=".db", delete=False) as tf:
            tf.write(db_bytes)
            tmp_path = tf.name
        conn = sqlite3.connect(f"file:{tmp_path}?mode=ro", uri=True, timeout=5.0)
        cur = conn.cursor()
        chk = cur.execute("PRAGMA integrity_check").fetchone()
        if not chk or str(chk[0]).lower() != "ok":
            raise ValueError(f"SQLite integrity check failed: {chk}")
        tables = {
            row[0]
            for row in cur.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()
        }
        if not {"meta", "hourly_metrics", "source_events"}.issubset(tables):
            raise ValueError("SQLite database is missing required Hybrid Heating analytics tables")
        sv_row = cur.execute("SELECT value FROM meta WHERE key='schema_version'").fetchone()
        schema_ver = int(sv_row[0]) if sv_row else 0
        if schema_ver < 1 or schema_ver > ANALYTICS_SCHEMA_VERSION:
            raise ValueError(f"Unsupported analytics schema version: {schema_ver}")
        h_row = cur.execute(
            "SELECT COUNT(*), MIN(hour_ts), MAX(hour_ts) FROM hourly_metrics"
        ).fetchone()
        e_row = cur.execute("SELECT COUNT(*) FROM source_events").fetchone()
        return {
            "valid": True,
            "schema_version": schema_ver,
            "size_bytes": len(db_bytes),
            "hourly_rows": int(h_row[0] or 0) if h_row else 0,
            "oldest_ts": float(h_row[1]) if (h_row and h_row[1] is not None) else None,
            "newest_ts": float(h_row[2]) if (h_row and h_row[2] is not None) else None,
            "event_rows": int(e_row[0] or 0) if e_row else 0,
        }
    finally:
        if conn is not None:
            try:
                conn.close()
            except Exception:
                pass
        if tmp_path:
            try:
                os.unlink(tmp_path)
            except OSError:
                pass


def build_backup_zip_bytes(backup_obj: dict[str, Any], analytics_db_bytes: bytes | None = None) -> bytes:
    """Packages config.json and optional analytics.db snapshot into a portable ZIP archive."""
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as zf:
        zf.writestr(
            "config.json",
            json.dumps(backup_obj, indent=2, ensure_ascii=False).encode("utf-8"),
        )
        if analytics_db_bytes is not None:
            zf.writestr("analytics.db", analytics_db_bytes)
    return buf.getvalue()


class HybridHeatingAnalyticsDB:
    """Thread-safe, WAL-mode local SQLite analytics store for the Analytics tab."""

    def __init__(self, hass: HomeAssistant, entry_id: str, retention_days: int = 180) -> None:
        self.hass = hass
        self.entry_id = entry_id
        self._db_path: Path = _resolve_db_path(hass, entry_id)
        self._retention_days: int = max(0, int(retention_days))
        self._lock = threading.RLock()
        self._conn: sqlite3.Connection | None = None
        self._initialized: bool = False
        self._closed: bool = False

        # Flash-friendly in-memory write buffer
        self._last_tick_ts: float | None = None
        self._pending_hours: dict[int, dict[str, float]] = {}
        self._pending_events: list[tuple[float, str, str, str]] = []
        self._last_flush_mono: float = time.monotonic()
        self._last_flush_ts: float | None = None
        self._last_retention_ts: float = 0.0
        self._flush_in_flight: bool = False
        self._last_integrity_ok: bool | None = None

    @property
    def db_path(self) -> Path:
        return self._db_path

    def set_retention_days(self, days: int) -> None:
        self._retention_days = max(0, int(days))

    async def _run_db(self, func, *args):
        executor = getattr(self.hass, "async_add_executor_job", None)
        if callable(executor):
            return await executor(func, *args)
        return func(*args)

    async def async_initialize(self) -> None:
        await self._run_db(self._init_sync)

    def _init_sync(self) -> None:
        with self._lock:
            self._closed = False
            self._db_path.parent.mkdir(parents=True, exist_ok=True)
            self._open_connection_locked()
            self._ensure_schema_locked()
            self._initialized = True

    def _open_connection_locked(self) -> None:
        if self._conn is not None:
            return
        conn = sqlite3.connect(
            str(self._db_path),
            timeout=10.0,
            check_same_thread=False,
        )
        conn.execute("PRAGMA journal_mode=WAL;")
        conn.execute("PRAGMA synchronous=NORMAL;")
        conn.execute("PRAGMA busy_timeout=5000;")
        conn.execute("PRAGMA temp_store=MEMORY;")
        self._conn = conn

    def _ensure_schema_locked(self) -> None:
        assert self._conn is not None
        cur = self._conn.cursor()
        cur.execute(
            """
            CREATE TABLE IF NOT EXISTS meta (
                key TEXT PRIMARY KEY,
                value TEXT NOT NULL
            )
            """
        )
        cur.execute(
            """
            CREATE TABLE IF NOT EXISTS hourly_metrics (
                hour_ts INTEGER PRIMARY KEY,
                sample_count INTEGER NOT NULL DEFAULT 0,
                outdoor_sum REAL NOT NULL DEFAULT 0.0,
                outdoor_cnt INTEGER NOT NULL DEFAULT 0,
                buffer_sum REAL NOT NULL DEFAULT 0.0,
                buffer_cnt INTEGER NOT NULL DEFAULT 0,
                flow_sum REAL NOT NULL DEFAULT 0.0,
                flow_cnt INTEGER NOT NULL DEFAULT 0,
                return_sum REAL NOT NULL DEFAULT 0.0,
                return_cnt INTEGER NOT NULL DEFAULT 0,
                delta_t_sum REAL NOT NULL DEFAULT 0.0,
                delta_t_cnt INTEGER NOT NULL DEFAULT 0,
                hx_drop_sum REAL NOT NULL DEFAULT 0.0,
                hx_drop_cnt INTEGER NOT NULL DEFAULT 0,
                eco_saved_sec REAL NOT NULL DEFAULT 0.0,
                eco_saved_kwh REAL NOT NULL DEFAULT 0.0,
                sec_fancoil REAL NOT NULL DEFAULT 0.0,
                sec_eco_standby REAL NOT NULL DEFAULT 0.0,
                sec_pv_free REAL NOT NULL DEFAULT 0.0,
                sec_pv_partial REAL NOT NULL DEFAULT 0.0,
                sec_battery REAL NOT NULL DEFAULT 0.0,
                sec_grid REAL NOT NULL DEFAULT 0.0,
                sec_gas REAL NOT NULL DEFAULT 0.0,
                sec_other REAL NOT NULL DEFAULT 0.0,
                kwh_pv_free REAL NOT NULL DEFAULT 0.0,
                kwh_pv_partial_pv REAL NOT NULL DEFAULT 0.0,
                kwh_pv_partial_backup REAL NOT NULL DEFAULT 0.0,
                kwh_battery REAL NOT NULL DEFAULT 0.0,
                kwh_grid REAL NOT NULL DEFAULT 0.0,
                updated_at REAL NOT NULL DEFAULT 0.0
            )
            """
        )
        cur.execute(
            """
            CREATE TABLE IF NOT EXISTS source_events (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                ts REAL NOT NULL,
                event_type TEXT NOT NULL,
                tag TEXT NOT NULL,
                details_json TEXT NOT NULL DEFAULT '{}'
            )
            """
        )
        cur.execute(
            "CREATE INDEX IF NOT EXISTS idx_source_events_ts ON source_events(ts)"
        )
        cur.execute(
            "INSERT OR IGNORE INTO meta (key, value) VALUES ('schema_version', ?)",
            (str(ANALYTICS_SCHEMA_VERSION),),
        )
        self._conn.commit()

    def _new_bucket(self) -> dict[str, float]:
        return {
            "sample_count": 0.0,
            "outdoor_sum": 0.0,
            "outdoor_cnt": 0.0,
            "buffer_sum": 0.0,
            "buffer_cnt": 0.0,
            "flow_sum": 0.0,
            "flow_cnt": 0.0,
            "return_sum": 0.0,
            "return_cnt": 0.0,
            "delta_t_sum": 0.0,
            "delta_t_cnt": 0.0,
            "hx_drop_sum": 0.0,
            "hx_drop_cnt": 0.0,
            "eco_saved_sec": 0.0,
            "eco_saved_kwh": 0.0,
            "sec_fancoil": 0.0,
            "sec_eco_standby": 0.0,
            "sec_pv_free": 0.0,
            "sec_pv_partial": 0.0,
            "sec_battery": 0.0,
            "sec_grid": 0.0,
            "sec_gas": 0.0,
            "sec_other": 0.0,
            "kwh_pv_free": 0.0,
            "kwh_pv_partial_pv": 0.0,
            "kwh_pv_partial_backup": 0.0,
            "kwh_battery": 0.0,
            "kwh_grid": 0.0,
            "updated_at": 0.0,
        }

    def record_tick(
        self,
        now_ts: float,
        effective_tag: str,
        *,
        outdoor_temp: float | None = None,
        buffer_temp: float | None = None,
        flow_temp: float | None = None,
        return_temp: float | None = None,
        hydronic_delta_t: float | None = None,
        hx_drop: float | None = None,
        pump_running: bool = False,
        eco_standby: bool = False,
        idle_loss_kw: float = 0.8,
        active_elec_watts: float = 0.0,
        electric_pv_pct: int | None = None,
    ) -> None:
        """Buffers a single coordinator tick in RAM (zero disk I/O); schedules periodic WAL flush."""
        if self._closed:
            return
        with self._lock:
            if self._last_tick_ts is None:
                elapsed = 0.0
            else:
                elapsed = min(max(float(now_ts) - self._last_tick_ts, 0.0), 90.0)
            self._last_tick_ts = float(now_ts)

            hour_ts = int(float(now_ts) // 3600) * 3600
            b = self._pending_hours.get(hour_ts)
            if b is None:
                b = self._new_bucket()
                self._pending_hours[hour_ts] = b

            b["sample_count"] += 1.0
            b["updated_at"] = float(now_ts)

            if outdoor_temp is not None:
                b["outdoor_sum"] += float(outdoor_temp)
                b["outdoor_cnt"] += 1.0
            if buffer_temp is not None:
                b["buffer_sum"] += float(buffer_temp)
                b["buffer_cnt"] += 1.0
            if flow_temp is not None:
                b["flow_sum"] += float(flow_temp)
                b["flow_cnt"] += 1.0
            if return_temp is not None:
                b["return_sum"] += float(return_temp)
                b["return_cnt"] += 1.0
            if pump_running:
                if hydronic_delta_t is not None and -5.0 <= float(hydronic_delta_t) <= 40.0:
                    b["delta_t_sum"] += float(hydronic_delta_t)
                    b["delta_t_cnt"] += 1.0
                if hx_drop is not None and -5.0 <= float(hx_drop) <= 40.0:
                    b["hx_drop_sum"] += float(hx_drop)
                    b["hx_drop_cnt"] += 1.0

            if elapsed > 0.0:
                if effective_tag == "pump_eco_standby" or eco_standby:
                    b["sec_eco_standby"] += elapsed
                    b["eco_saved_sec"] += elapsed
                    b["eco_saved_kwh"] += (elapsed / 3600.0) * max(0.0, float(idle_loss_kw))
                elif effective_tag == "fancoil_heating":
                    b["sec_fancoil"] += elapsed
                elif effective_tag == "electric_pv_free":
                    b["sec_pv_free"] += elapsed
                    b["kwh_pv_free"] += max(0.0, float(active_elec_watts)) * elapsed / 3_600_000.0
                elif effective_tag == "electric_pv_partial":
                    b["sec_pv_partial"] += elapsed
                    tot_kwh = max(0.0, float(active_elec_watts)) * elapsed / 3_600_000.0
                    frac = min(1.0, max(0.0, float(electric_pv_pct or 0) / 100.0))
                    b["kwh_pv_partial_pv"] += tot_kwh * frac
                    b["kwh_pv_partial_backup"] += tot_kwh * (1.0 - frac)
                elif effective_tag == "electric_battery":
                    b["sec_battery"] += elapsed
                    b["kwh_battery"] += max(0.0, float(active_elec_watts)) * elapsed / 3_600_000.0
                elif effective_tag == "electric_grid":
                    b["sec_grid"] += elapsed
                    b["kwh_grid"] += max(0.0, float(active_elec_watts)) * elapsed / 3_600_000.0
                elif effective_tag in ("gas_heating", "gas_convector_heating"):
                    b["sec_gas"] += elapsed
                else:
                    b["sec_other"] += elapsed

            now_mono = time.monotonic()
            should_flush = (
                (now_mono - self._last_flush_mono) >= FLUSH_INTERVAL_SEC
                or len(self._pending_hours) > 1
                or (self._pending_events and (now_mono - self._last_flush_mono) >= EVENT_FLUSH_INTERVAL_SEC)
            )
            if should_flush and self._initialized and not self._flush_in_flight:
                self._flush_in_flight = True
                if hasattr(self.hass, "async_create_task"):
                    self.hass.async_create_task(self._async_background_flush())

    def record_event(
        self,
        now_ts: float,
        event_type: str,
        tag: str,
        details: dict[str, Any] | None = None,
    ) -> None:
        """Queues a discrete mode/power-source/latch/fault event for batched persistence."""
        if self._closed:
            return
        with self._lock:
            self._pending_events.append(
                (
                    float(now_ts),
                    str(event_type)[:48],
                    str(tag)[:64],
                    json.dumps(details or {}, ensure_ascii=False),
                )
            )
            if len(self._pending_events) > 200:
                self._pending_events = self._pending_events[-200:]

    async def _async_background_flush(self) -> None:
        try:
            await self.async_flush()
        except Exception as err:
            _LOGGER.warning("Hybrid Heating analytics flush error: %s", err)
        finally:
            self._flush_in_flight = False

    async def async_flush(self) -> None:
        await self._run_db(self._flush_sync)

    def _flush_sync(self) -> None:
        with self._lock:
            if self._closed:
                return
            if not self._initialized:
                self._init_sync()
            assert self._conn is not None

            hours_batch = self._pending_hours
            events_batch = self._pending_events
            self._pending_hours = {}
            self._pending_events = []
            self._last_flush_mono = time.monotonic()

            now_ts = time.time()
            did_write = False
            try:
                cur = self._conn.cursor()
                for hour_ts, b in hours_batch.items():
                    cur.execute(
                        """
                        INSERT INTO hourly_metrics (
                            hour_ts, sample_count,
                            outdoor_sum, outdoor_cnt,
                            buffer_sum, buffer_cnt,
                            flow_sum, flow_cnt,
                            return_sum, return_cnt,
                            delta_t_sum, delta_t_cnt,
                            hx_drop_sum, hx_drop_cnt,
                            eco_saved_sec, eco_saved_kwh,
                            sec_fancoil, sec_eco_standby,
                            sec_pv_free, sec_pv_partial, sec_battery, sec_grid,
                            sec_gas, sec_other,
                            kwh_pv_free, kwh_pv_partial_pv, kwh_pv_partial_backup,
                            kwh_battery, kwh_grid, updated_at
                        ) VALUES (
                            ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?,
                            ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?
                        )
                        ON CONFLICT(hour_ts) DO UPDATE SET
                            sample_count = sample_count + excluded.sample_count,
                            outdoor_sum = outdoor_sum + excluded.outdoor_sum,
                            outdoor_cnt = outdoor_cnt + excluded.outdoor_cnt,
                            buffer_sum = buffer_sum + excluded.buffer_sum,
                            buffer_cnt = buffer_cnt + excluded.buffer_cnt,
                            flow_sum = flow_sum + excluded.flow_sum,
                            flow_cnt = flow_cnt + excluded.flow_cnt,
                            return_sum = return_sum + excluded.return_sum,
                            return_cnt = return_cnt + excluded.return_cnt,
                            delta_t_sum = delta_t_sum + excluded.delta_t_sum,
                            delta_t_cnt = delta_t_cnt + excluded.delta_t_cnt,
                            hx_drop_sum = hx_drop_sum + excluded.hx_drop_sum,
                            hx_drop_cnt = hx_drop_cnt + excluded.hx_drop_cnt,
                            eco_saved_sec = eco_saved_sec + excluded.eco_saved_sec,
                            eco_saved_kwh = eco_saved_kwh + excluded.eco_saved_kwh,
                            sec_fancoil = sec_fancoil + excluded.sec_fancoil,
                            sec_eco_standby = sec_eco_standby + excluded.sec_eco_standby,
                            sec_pv_free = sec_pv_free + excluded.sec_pv_free,
                            sec_pv_partial = sec_pv_partial + excluded.sec_pv_partial,
                            sec_battery = sec_battery + excluded.sec_battery,
                            sec_grid = sec_grid + excluded.sec_grid,
                            sec_gas = sec_gas + excluded.sec_gas,
                            sec_other = sec_other + excluded.sec_other,
                            kwh_pv_free = kwh_pv_free + excluded.kwh_pv_free,
                            kwh_pv_partial_pv = kwh_pv_partial_pv + excluded.kwh_pv_partial_pv,
                            kwh_pv_partial_backup = kwh_pv_partial_backup + excluded.kwh_pv_partial_backup,
                            kwh_battery = kwh_battery + excluded.kwh_battery,
                            kwh_grid = kwh_grid + excluded.kwh_grid,
                            updated_at = MAX(updated_at, excluded.updated_at)
                        """,
                        (
                            int(hour_ts),
                            int(round(b["sample_count"])),
                            b["outdoor_sum"], int(round(b["outdoor_cnt"])),
                            b["buffer_sum"], int(round(b["buffer_cnt"])),
                            b["flow_sum"], int(round(b["flow_cnt"])),
                            b["return_sum"], int(round(b["return_cnt"])),
                            b["delta_t_sum"], int(round(b["delta_t_cnt"])),
                            b["hx_drop_sum"], int(round(b["hx_drop_cnt"])),
                            b["eco_saved_sec"], b["eco_saved_kwh"],
                            b["sec_fancoil"], b["sec_eco_standby"],
                            b["sec_pv_free"], b["sec_pv_partial"],
                            b["sec_battery"], b["sec_grid"],
                            b["sec_gas"], b["sec_other"],
                            b["kwh_pv_free"], b["kwh_pv_partial_pv"],
                            b["kwh_pv_partial_backup"],
                            b["kwh_battery"], b["kwh_grid"],
                            b["updated_at"],
                        ),
                    )
                    did_write = True

                if events_batch:
                    cur.executemany(
                        "INSERT INTO source_events (ts, event_type, tag, details_json) VALUES (?, ?, ?, ?)",
                        events_batch,
                    )
                    did_write = True

                if self._retention_days > 0 and (now_ts - self._last_retention_ts) >= 86400.0:
                    cutoff = now_ts - (self._retention_days * 86400.0)
                    cur.execute("DELETE FROM hourly_metrics WHERE hour_ts < ?", (int(cutoff),))
                    cur.execute("DELETE FROM source_events WHERE ts < ?", (float(cutoff),))
                    self._last_retention_ts = now_ts
                    did_write = True

                if did_write:
                    self._conn.commit()
                    self._last_flush_ts = now_ts
            except Exception:
                for h_ts, b in hours_batch.items():
                    if h_ts not in self._pending_hours:
                        self._pending_hours[h_ts] = b
                self._pending_events = events_batch + self._pending_events
                raise

    async def async_close(self) -> None:
        await self._run_db(self._close_sync)

    def _close_sync(self) -> None:
        with self._lock:
            if self._closed:
                return
            try:
                if self._initialized and self._conn is not None:
                    self._flush_sync()
                    try:
                        self._conn.execute("PRAGMA wal_checkpoint(PASSIVE);")
                    except Exception:
                        pass
            except Exception as err:
                _LOGGER.debug("Analytics flush during close skipped: %s", err)
            finally:
                self._closed = True
                if self._conn is not None:
                    try:
                        self._conn.close()
                    except Exception:
                        pass
                    self._conn = None

    async def async_query(
        self,
        range_key: str = "24h",
        *,
        buffer_volume_liters: int = 500,
        now_ts: float | None = None,
    ) -> dict[str, Any]:
        return await self._run_db(
            self._query_sync,
            range_key,
            int(buffer_volume_liters),
            now_ts,
        )

    def _query_sync(
        self,
        range_key: str,
        buffer_volume_liters: int,
        now_ts: float | None,
    ) -> dict[str, Any]:
        with self._lock:
            if not self._initialized:
                self._init_sync()
            self._flush_sync()
            assert self._conn is not None

            ts_now = float(now_ts) if now_ts is not None else time.time()
            rk = range_key if range_key in ("24h", "7d", "30d", "season") else "24h"
            if rk == "24h":
                since_ts = int(ts_now - 24 * 3600)
            elif rk == "7d":
                since_ts = int(ts_now - 7 * 86400)
            elif rk == "30d":
                since_ts = int(ts_now - 30 * 86400)
            else:
                since_ts = int(ts_now - 180 * 86400)

            cur = self._conn.cursor()
            rows = cur.execute(
                """
                SELECT
                    hour_ts, sample_count,
                    outdoor_sum, outdoor_cnt,
                    buffer_sum, buffer_cnt,
                    flow_sum, flow_cnt,
                    return_sum, return_cnt,
                    delta_t_sum, delta_t_cnt,
                    hx_drop_sum, hx_drop_cnt,
                    eco_saved_sec, eco_saved_kwh,
                    sec_fancoil, sec_eco_standby,
                    sec_pv_free, sec_pv_partial, sec_battery, sec_grid,
                    sec_gas, sec_other,
                    kwh_pv_free, kwh_pv_partial_pv, kwh_pv_partial_backup,
                    kwh_battery, kwh_grid
                FROM hourly_metrics
                WHERE hour_ts >= ?
                ORDER BY hour_ts ASC
                """,
                (since_ts,),
            ).fetchall()

            local_tz = dt_util.now().tzinfo

            def _to_local_dt(epoch: float) -> datetime:
                return datetime.fromtimestamp(epoch, tz=local_tz) if local_tz else datetime.fromtimestamp(epoch)

            if rk == "24h":
                bucket_unit = "hour"
            elif rk in ("7d", "30d"):
                bucket_unit = "day"
            else:
                span_days = ((rows[-1][0] - rows[0][0]) / 86400.0) if len(rows) >= 2 else 0.0
                bucket_unit = "week" if span_days > 45.0 else "day"

            grouped: dict[str, dict[str, Any]] = {}
            group_order: list[str] = []

            for r in rows:
                h_ts = int(r[0])
                dt_obj = _to_local_dt(h_ts)
                if bucket_unit == "hour":
                    gkey = str(h_ts)
                    glabel = dt_obj.strftime("%H:00")
                    gfull = dt_obj.strftime("%m.%d %H:00")
                elif bucket_unit == "day":
                    gkey = dt_obj.strftime("%Y-%m-%d")
                    glabel = dt_obj.strftime("%m.%d")
                    gfull = dt_obj.strftime("%Y-%m-%d")
                else:
                    iso = dt_obj.isocalendar()
                    gkey = f"{iso[0]}-W{iso[1]:02d}"
                    glabel = f"W{iso[1]:02d}"
                    gfull = f"{iso[0]} W{iso[1]:02d}"

                g = grouped.get(gkey)
                if g is None:
                    g = {
                        "ts": h_ts,
                        "label": glabel,
                        "full_label": gfull,
                        "outdoor_sum": 0.0, "outdoor_cnt": 0,
                        "buffer_sum": 0.0, "buffer_cnt": 0,
                        "flow_sum": 0.0, "flow_cnt": 0,
                        "return_sum": 0.0, "return_cnt": 0,
                        "delta_t_sum": 0.0, "delta_t_cnt": 0,
                        "hx_drop_sum": 0.0, "hx_drop_cnt": 0,
                        "eco_saved_sec": 0.0, "eco_saved_kwh": 0.0,
                        "sec_fancoil": 0.0, "sec_eco_standby": 0.0,
                        "sec_pv_free": 0.0, "sec_pv_partial": 0.0,
                        "sec_battery": 0.0, "sec_grid": 0.0,
                        "sec_gas": 0.0, "sec_other": 0.0,
                        "kwh_pv_free": 0.0, "kwh_pv_partial_pv": 0.0,
                        "kwh_pv_partial_backup": 0.0,
                        "kwh_battery": 0.0, "kwh_grid": 0.0,
                    }
                    grouped[gkey] = g
                    group_order.append(gkey)

                g["outdoor_sum"] += r[2]; g["outdoor_cnt"] += r[3]
                g["buffer_sum"] += r[4]; g["buffer_cnt"] += r[5]
                g["flow_sum"] += r[6]; g["flow_cnt"] += r[7]
                g["return_sum"] += r[8]; g["return_cnt"] += r[9]
                g["delta_t_sum"] += r[10]; g["delta_t_cnt"] += r[11]
                g["hx_drop_sum"] += r[12]; g["hx_drop_cnt"] += r[13]
                g["eco_saved_sec"] += r[14]; g["eco_saved_kwh"] += r[15]
                g["sec_fancoil"] += r[16]; g["sec_eco_standby"] += r[17]
                g["sec_pv_free"] += r[18]; g["sec_pv_partial"] += r[19]
                g["sec_battery"] += r[20]; g["sec_grid"] += r[21]
                g["sec_gas"] += r[22]; g["sec_other"] += r[23]
                g["kwh_pv_free"] += r[24]; g["kwh_pv_partial_pv"] += r[25]
                g["kwh_pv_partial_backup"] += r[26]
                g["kwh_battery"] += r[27]; g["kwh_grid"] += r[28]

            buckets: list[dict[str, Any]] = []
            tot = {
                "eco_saved_sec": 0.0, "eco_saved_kwh": 0.0,
                "sec_fancoil": 0.0, "sec_eco_standby": 0.0,
                "sec_pv_free": 0.0, "sec_pv_partial": 0.0,
                "sec_battery": 0.0, "sec_grid": 0.0,
                "sec_gas": 0.0, "sec_other": 0.0,
                "kwh_pv_free": 0.0, "kwh_pv_partial_pv": 0.0,
                "kwh_pv_partial_backup": 0.0,
                "kwh_battery": 0.0, "kwh_grid": 0.0,
                "delta_t_sum": 0.0, "delta_t_cnt": 0,
                "hx_drop_sum": 0.0, "hx_drop_cnt": 0,
                "outdoor_sum": 0.0, "outdoor_cnt": 0,
            }

            def _avg(s: float, c: int) -> float | None:
                return round(s / c, 1) if c > 0 else None

            for gk in group_order:
                g = grouped[gk]
                buckets.append({
                    "ts": g["ts"],
                    "label": g["label"],
                    "full_label": g["full_label"],
                    "fancoil_h": round(g["sec_fancoil"] / 3600.0, 2),
                    "eco_h": round(g["sec_eco_standby"] / 3600.0, 2),
                    "pv_free_h": round(g["sec_pv_free"] / 3600.0, 2),
                    "pv_partial_h": round(g["sec_pv_partial"] / 3600.0, 2),
                    "battery_h": round(g["sec_battery"] / 3600.0, 2),
                    "grid_h": round(g["sec_grid"] / 3600.0, 2),
                    "gas_h": round(g["sec_gas"] / 3600.0, 2),
                    "other_h": round(g["sec_other"] / 3600.0, 2),
                    "eco_saved_min": int(round(g["eco_saved_sec"] / 60.0)),
                    "eco_saved_kwh": round(g["eco_saved_kwh"], 2),
                    "outdoor_avg": _avg(g["outdoor_sum"], g["outdoor_cnt"]),
                    "buffer_avg": _avg(g["buffer_sum"], g["buffer_cnt"]),
                    "flow_avg": _avg(g["flow_sum"], g["flow_cnt"]),
                    "return_avg": _avg(g["return_sum"], g["return_cnt"]),
                    "delta_t_avg": _avg(g["delta_t_sum"], g["delta_t_cnt"]),
                    "hx_drop_avg": _avg(g["hx_drop_sum"], g["hx_drop_cnt"]),
                    "kwh_pv_free": round(g["kwh_pv_free"], 2),
                    "kwh_pv_partial_pv": round(g["kwh_pv_partial_pv"], 2),
                    "kwh_battery": round(g["kwh_battery"], 2),
                    "kwh_grid": round(g["kwh_grid"], 2),
                })
                for k in tot:
                    tot[k] += g[k]

            buf_kwh_per_c = (max(0, buffer_volume_liters) * 0.0011628) if buffer_volume_liters > 0 else 0.0
            elec_sec = tot["sec_pv_free"] + tot["sec_pv_partial"] + tot["sec_battery"] + tot["sec_grid"]
            pv_weighted_sec = tot["sec_pv_free"] + 0.5 * tot["sec_pv_partial"]
            pv_kwh_total = tot["kwh_pv_free"] + tot["kwh_pv_partial_pv"]
            elec_kwh_total = pv_kwh_total + tot["kwh_pv_partial_backup"] + tot["kwh_battery"] + tot["kwh_grid"]
            if elec_kwh_total > 0.01:
                pv_free_share_pct = round((pv_kwh_total / elec_kwh_total) * 100.0, 1)
            elif elec_sec > 0.0:
                pv_free_share_pct = round((pv_weighted_sec / elec_sec) * 100.0, 1)
            else:
                pv_free_share_pct = None

            active_heat_sec = tot["sec_fancoil"] + elec_sec + tot["sec_gas"]
            kpi = {
                "eco_saved_kwh": round(tot["eco_saved_kwh"], 2),
                "eco_saved_min": int(round(tot["eco_saved_sec"] / 60.0)),
                "eco_saved_buf_c": round(tot["eco_saved_kwh"] / buf_kwh_per_c, 1) if buf_kwh_per_c > 0 else None,
                "pv_free_share_pct": pv_free_share_pct,
                "electric_total_h": round(elec_sec / 3600.0, 2),
                "pv_kwh": round(pv_kwh_total, 2),
                "battery_kwh": round(tot["kwh_battery"], 2),
                "grid_kwh": round(tot["kwh_grid"], 2),
                "avg_delta_t": _avg(tot["delta_t_sum"], tot["delta_t_cnt"]),
                "avg_hx_drop": _avg(tot["hx_drop_sum"], tot["hx_drop_cnt"]),
                "avg_outdoor": _avg(tot["outdoor_sum"], tot["outdoor_cnt"]),
                "active_heating_h": round(active_heat_sec / 3600.0, 2),
                "fancoil_h": round(tot["sec_fancoil"] / 3600.0, 2),
                "gas_h": round(tot["sec_gas"] / 3600.0, 2),
                "eco_standby_h": round(tot["sec_eco_standby"] / 3600.0, 2),
                "pv_free_h": round(tot["sec_pv_free"] / 3600.0, 2),
                "pv_partial_h": round(tot["sec_pv_partial"] / 3600.0, 2),
                "battery_h": round(tot["sec_battery"] / 3600.0, 2),
                "grid_h": round(tot["sec_grid"] / 3600.0, 2),
            }

            ev_rows = cur.execute(
                """
                SELECT id, ts, event_type, tag, details_json
                FROM source_events
                WHERE ts >= ?
                ORDER BY ts DESC, id DESC
                LIMIT 35
                """,
                (float(since_ts),),
            ).fetchall()
            recent_events = []
            for er in ev_rows:
                try:
                    det = json.loads(er[4]) if er[4] else {}
                except Exception:
                    det = {}
                recent_events.append({
                    "id": er[0],
                    "ts": float(er[1]),
                    "time_str": _to_local_dt(float(er[1])).strftime("%m.%d %H:%M"),
                    "event_type": er[2],
                    "tag": er[3],
                    "details": det,
                })

            return {
                "range": rk,
                "bucket_unit": bucket_unit,
                "buckets": buckets,
                "kpi": kpi,
                "recent_events": recent_events,
                "stats": self._get_stats_locked(),
            }

    def _file_sizes_locked(self) -> tuple[int, int]:
        db_size = self._db_path.stat().st_size if self._db_path.exists() else 0
        wal_path = Path(f"{self._db_path}-wal")
        wal_size = wal_path.stat().st_size if wal_path.exists() else 0
        return db_size, wal_size

    def _get_stats_locked(self) -> dict[str, Any]:
        if not self._initialized:
            self._init_sync()
        assert self._conn is not None
        cur = self._conn.cursor()
        h_row = cur.execute(
            "SELECT COUNT(*), MIN(hour_ts), MAX(hour_ts) FROM hourly_metrics"
        ).fetchone()
        e_row = cur.execute("SELECT COUNT(*), MIN(ts), MAX(ts) FROM source_events").fetchone()
        db_size, wal_size = self._file_sizes_locked()
        oldest_candidates = [
            x for x in (
                float(h_row[1]) if (h_row and h_row[1] is not None) else None,
                float(e_row[1]) if (e_row and e_row[1] is not None) else None,
            )
            if x is not None
        ]
        newest_candidates = [
            x for x in (
                float(h_row[2]) if (h_row and h_row[2] is not None) else None,
                float(e_row[2]) if (e_row and e_row[2] is not None) else None,
            )
            if x is not None
        ]
        return {
            "filename": self._db_path.name,
            "path": str(self._db_path),
            "size_bytes": db_size,
            "wal_size_bytes": wal_size,
            "total_size_bytes": db_size + wal_size,
            "hourly_rows": int(h_row[0] or 0) if h_row else 0,
            "event_rows": int(e_row[0] or 0) if e_row else 0,
            "pending_hours": len(self._pending_hours),
            "pending_events": len(self._pending_events),
            "oldest_ts": min(oldest_candidates) if oldest_candidates else None,
            "newest_ts": max(newest_candidates) if newest_candidates else None,
            "schema_version": ANALYTICS_SCHEMA_VERSION,
            "retention_days": self._retention_days,
            "integrity_ok": self._last_integrity_ok,
            "last_flush_ts": self._last_flush_ts,
        }

    async def async_get_stats(self) -> dict[str, Any]:
        return await self._run_db(self._get_stats_sync)

    def _get_stats_sync(self) -> dict[str, Any]:
        with self._lock:
            self._flush_sync()
            return self._get_stats_locked()

    async def async_purge(self, older_than_days: int) -> dict[str, Any]:
        return await self._run_db(self._purge_sync, max(1, int(older_than_days)))

    def _purge_sync(self, older_than_days: int) -> dict[str, Any]:
        with self._lock:
            self._flush_sync()
            assert self._conn is not None
            cutoff = time.time() - (older_than_days * 86400.0)
            cur = self._conn.cursor()
            cur.execute("DELETE FROM hourly_metrics WHERE hour_ts < ?", (int(cutoff),))
            del_h = cur.rowcount if cur.rowcount is not None and cur.rowcount >= 0 else 0
            cur.execute("DELETE FROM source_events WHERE ts < ?", (float(cutoff),))
            del_e = cur.rowcount if cur.rowcount is not None and cur.rowcount >= 0 else 0
            self._conn.commit()
            return {
                "ok": True,
                "older_than_days": older_than_days,
                "deleted_hourly": del_h,
                "deleted_events": del_e,
                "stats": self._get_stats_locked(),
            }

    async def async_vacuum(self) -> dict[str, Any]:
        return await self._run_db(self._vacuum_sync)

    def _vacuum_sync(self) -> dict[str, Any]:
        with self._lock:
            self._flush_sync()
            assert self._conn is not None
            before_db, before_wal = self._file_sizes_locked()
            before_total = before_db + before_wal
            self._conn.execute("PRAGMA wal_checkpoint(TRUNCATE);")
            self._conn.execute("VACUUM;")
            self._conn.execute("PRAGMA wal_checkpoint(TRUNCATE);")
            after_db, after_wal = self._file_sizes_locked()
            after_total = after_db + after_wal
            return {
                "ok": True,
                "before_bytes": before_total,
                "after_bytes": after_total,
                "saved_bytes": max(0, before_total - after_total),
                "stats": self._get_stats_locked(),
            }

    async def async_integrity_check(self) -> dict[str, Any]:
        return await self._run_db(self._integrity_check_sync)

    def _integrity_check_sync(self) -> dict[str, Any]:
        with self._lock:
            self._flush_sync()
            assert self._conn is not None
            rows = self._conn.execute("PRAGMA integrity_check;").fetchall()
            msg = "; ".join(str(r[0]) for r in rows) if rows else "unknown"
            ok = len(rows) == 1 and str(rows[0][0]).lower() == "ok"
            self._last_integrity_ok = ok
            return {
                "ok": ok,
                "message": msg,
                "stats": self._get_stats_locked(),
            }

    async def async_reset(self) -> dict[str, Any]:
        return await self._run_db(self._reset_sync)

    def _reset_sync(self) -> dict[str, Any]:
        with self._lock:
            if not self._initialized:
                self._init_sync()
            assert self._conn is not None
            self._pending_hours = {}
            self._pending_events = []
            self._last_tick_ts = None
            cur = self._conn.cursor()
            cur.execute("DELETE FROM hourly_metrics;")
            cur.execute("DELETE FROM source_events;")
            self._conn.commit()
            self._conn.execute("PRAGMA wal_checkpoint(TRUNCATE);")
            self._conn.execute("VACUUM;")
            self._last_integrity_ok = True
            return {
                "ok": True,
                "stats": self._get_stats_locked(),
            }

    async def async_export_snapshot_bytes(self) -> bytes:
        return await self._run_db(self._export_snapshot_sync)

    def _export_snapshot_sync(self) -> bytes:
        """Creates a 100% consistent single-file SQLite snapshot via sqlite3 online backup API."""
        with self._lock:
            self._flush_sync()
            assert self._conn is not None
            tmp_path: str | None = None
            dst_conn: sqlite3.Connection | None = None
            try:
                with tempfile.NamedTemporaryFile(prefix="hh_snap_", suffix=".db", delete=False) as tf:
                    tmp_path = tf.name
                dst_conn = sqlite3.connect(tmp_path, timeout=10.0)
                self._conn.backup(dst_conn)
                dst_conn.commit()
                dst_conn.close()
                dst_conn = None
                return Path(tmp_path).read_bytes()
            finally:
                if dst_conn is not None:
                    try:
                        dst_conn.close()
                    except Exception:
                        pass
                if tmp_path:
                    try:
                        os.unlink(tmp_path)
                    except OSError:
                        pass

    async def async_restore_from_bytes(self, db_bytes: bytes) -> dict[str, Any]:
        return await self._run_db(self._restore_from_bytes_sync, db_bytes)

    def _restore_from_bytes_sync(self, db_bytes: bytes) -> dict[str, Any]:
        """Validates snapshot bytes, pauses active connection, atomically replaces DB, and reopens."""
        info = validate_sqlite_snapshot_bytes(db_bytes)
        with self._lock:
            self._db_path.parent.mkdir(parents=True, exist_ok=True)
            tmp_target: str | None = None
            try:
                with tempfile.NamedTemporaryFile(
                    dir=str(self._db_path.parent),
                    prefix="hh_restore_",
                    suffix=".db",
                    delete=False,
                ) as tf:
                    tf.write(db_bytes)
                    tmp_target = tf.name

                self._pending_hours = {}
                self._pending_events = []
                self._last_tick_ts = None
                if self._conn is not None:
                    try:
                        self._conn.close()
                    except Exception:
                        pass
                    self._conn = None

                for suffix in ("-wal", "-shm"):
                    sidecar = Path(f"{self._db_path}{suffix}")
                    if sidecar.exists():
                        try:
                            sidecar.unlink()
                        except OSError:
                            pass

                os.replace(tmp_target, self._db_path)
                tmp_target = None

                self._closed = False
                self._open_connection_locked()
                self._ensure_schema_locked()
                self._initialized = True
                self._last_integrity_ok = True
                return {
                    "ok": True,
                    "restored_info": info,
                    "stats": self._get_stats_locked(),
                }
            finally:
                if tmp_target:
                    try:
                        os.unlink(tmp_target)
                    except OSError:
                        pass
