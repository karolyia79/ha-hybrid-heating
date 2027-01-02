"""Main state machine coordinator for Hybrid Heating Controller (v1.4.0)."""

from __future__ import annotations

import asyncio
import copy
from collections import deque
from datetime import timedelta
import hashlib
import logging
import hmac
import math
import re
import time
from typing import Any

from homeassistant.components import persistent_notification
from homeassistant.core import HomeAssistant
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.storage import Store
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator
from homeassistant.util import dt as dt_util

from .const import *
from .analytics import HybridHeatingAnalyticsDB
from .ml_store import HybridHeatingMLStore
from .ai_bridge import FEATURE_SIG, HybridHeatingAIBridge, build_feature_vector
from .learning import ScheduleLearner
from .schedule import ScheduleManager

_LOGGER = logging.getLogger(__name__)

FAN_SYNONYMS = {
    "quiet": ["quiet", "silent", "mute", "low", "min", "1"],
    "low": ["low", "quiet", "silent", "min", "1"],
    "auto": ["auto", "medium", "mid", "normal"],
    "medium": ["medium", "mid", "auto", "normal"],
    "high": ["high", "max", "turbo", "auto"],
}


def build_device_info(entry_id: str) -> DeviceInfo:
    return DeviceInfo(
        identifiers={(DOMAIN, entry_id)},
        name="Hybrid Heating Controller",
        manufacturer="karolyia79",
        model="Hybrid Heating Controller",
        sw_version=VERSION,
    )


class HybridHeatingCoordinator(DataUpdateCoordinator):
    """Coordinates modular buffer, circuits, rooms, wall thermostats, fancoils, ACs, PV/battery, frost, window & overrides."""

    def __init__(self, hass: HomeAssistant, entry_id: str, config: dict[str, Any]):
        super().__init__(
            hass,
            _LOGGER,
            name=DOMAIN,
            update_interval=timedelta(seconds=30),
        )
        self.entry_id = entry_id
        self.cfg = config
        subs = infer_subsystems(config)
        self.subsystems = subs
        self.schedule = ScheduleManager(
            hass,
            entry_id,
            list(config.get(CONF_FANCOILS, [])) if subs[CONF_HAS_FANCOILS] else [],
            list(config.get(CONF_ACS, [])) if subs[CONF_HAS_ACS] else [],
            list(config.get(CONF_DIRECT_ELECTRICS, [])) if subs[CONF_HAS_DIRECT_ELECTRIC] else [],
            list(config.get(CONF_GAS_CONVECTORS, [])) if subs[CONF_HAS_GAS_CONVECTOR] else [],
        )
        self.learner = ScheduleLearner(hass, entry_id)
        self._state_store = Store(hass, STORAGE_VERSION, f"{DOMAIN}_runtime_{entry_id}")

        # Persistent switches & runtime flags
        self.automation_enabled: bool = True
        self.control_mode: str = CONTROL_MODE_AUTO
        self.auto_away_enabled: bool = True
        self._battery_can_discharge: bool = False
        self._soc_unsub: Any = None
        self._away_active: bool = False
        self._away_suppressed_date: str | None = None
        self._buffer_min_since_stop: float | None = None
        self._last_pump_run_ts: float = time.time()

        # Persisted overrides, boost, startup snapshot & legacy takeover
        self._manual_overrides: dict[str, dict[str, Any]] = {}
        self._room_overrides: dict[str, dict[str, Any]] = {}
        self._startup_snapshot: dict[str, Any] | None = None
        self._legacy_automation_states: dict[str, str] = {}
        self._boost_until: float = 0.0
        self._boost_delta: float = DEFAULT_BOOST_DELTA_TEMP
        self._room_boosts: dict[str, dict[str, Any]] = {}

        # Tracking last commanded states (for manual edit detection without ping-pong)
        self._last_commanded: dict[str, dict[str, Any]] = {}
        self._started_at_mono: float = time.monotonic()
        self._last_wall_synced: dict[str, dict[str, Any]] = {}
        self._last_wall_observed: dict[str, dict[str, Any]] = {}
        self._last_wall_sync_sent: dict[str, dict[str, Any]] = {}
        self._unavailable_entities: set[str] = set()
        self._reconnected_at: dict[str, float] = {}
        self._hysteresis_demand: dict[str, bool] = {}
        self._hysteresis_satisfied: dict[str, bool] = {}
        self._last_fan_mode: dict[str, str] = {}

        # Dynamic AC calibration (RAM)
        self._dynamic_offsets: dict[str, float] = {}
        self._dynamic_calib_ts: dict[str, float] = {}

        # Volatile runtime state
        self._pure_pv_active: bool = False
        self._pure_pv_stage: int = 0
        self._battery_heating_active: bool = False
        self._buffer_overheat: bool = False
        self._summer_standby: bool = False
        self._min_temp_active: bool = False
        self._antiseize_started_at: float | None = None

        # Pump Eco Mode (demand-based pump parking, pre-circulation & self-learning warm-up)
        self._eco_fc_demand: dict[str, bool] = {}
        self._eco_last_pump_on_ts: float = 0.0
        self._eco_last_pump_off_ts: float = 0.0
        self._eco_last_demand_ts: float = 0.0
        self._eco_prev_pump_on: bool | None = None
        self._eco_state: str = "disabled"
        self._eco_k_factor: float = 12.0
        self._eco_learned_samples: int = 0
        self._eco_last_warmup_min: float | None = None
        self._eco_warmup_session: dict[str, Any] | None = None
        self._eco_saved_sec_today: float = 0.0
        self._eco_saved_sec_total: float = 0.0
        self._eco_saved_date: str = ""
        self._eco_last_tick_ts: float = 0.0
        self._eco_next_heat_in_min: int | None = None
        self._eco_next_heat_label: str | None = None
        self._eco_calculated_preheat_min: int = DEFAULT_PUMP_ECO_PREHEAT_MIN
        self._eco_overrun_rem_min: int = 0
        self._eco_min_off_rem_min: int = 0
        self._eco_real_demand_count: int = 0
        # v2.2.0 Continuous 72h Adaptive Model & Two-Way Buffer Viability Gate
        self._eco_warmup_samples: list[dict[str, Any]] = []
        self._eco_error_corr: float = 1.0
        self._eco_hx_drop_c: float | None = None
        self._eco_hx_samples: int = 0
        self._eco_outdoor_delta_t: float | None = None
        self._buffer_depletion_latched: bool = False
        self._buffer_viability_reason: str = "ok"
        self._priming_started_mono: float | None = None
        self._priming_best_return: float | None = None
        self._priming_last_progress_mono: float | None = None
        self._room_last_recorded_temp: dict[str, tuple[float, float]] = {}
        self._kids_pin_unlock_until: float = 0.0
        self._away_applied_at: float | None = None
        self._fire_reminder_active: bool = False
        self._fire_reminder_sent_ts: float = 0.0
        self._buffer_history: deque[tuple[float, float]] = deque(maxlen=40)
        self._buffer_trend: str = TREND_STAGNATING
        self._buffer_rate_c_per_h: float = 0.0
        self._buffer_was_warm_recently: bool = False
        self._solar_pause_blocked_by_cold: bool = False
        self._auto_cooling_active: bool = False
        self._dew_point_guard_active: bool = False
        self._solar_thermal_pump_active: bool = False
        self._a2w_buffer_charging: bool = False
        self._gas_buffer_charging: bool = False
        self._a2w_defrosting: bool = False

        # Cloud filter timers
        self._pv_on_since: float | None = None
        self._pv_off_since: float | None = None

        # Per-device tracking
        self._frost_active: dict[str, bool] = {}
        self._frost_pending_count: dict[str, int] = {}
        self._last_valid_buffer_temp: tuple[float, float] | None = None
        self._last_valid_return_temp: tuple[float, float] | None = None
        self._sensor_fault_since_mono: float | None = None
        self._window_open_since: dict[str, float] = {}
        self._window_closed_since: dict[str, float] = {}
        self._window_paused: dict[str, bool] = {}
        self._ac_last_on_ts: dict[str, float] = {}
        self._ac_last_off_ts: dict[str, float] = {}
        self._last_applied_key: dict[str, str] = {}
        self._fancoil_group_ready: bool = False

        # Recorder-free RAM decision log (last 50 events) & dry-run action buffer
        self._decision_log: deque[dict[str, Any]] = deque(maxlen=50)
        self._last_log_dedup: dict[str, float] = {}
        self._dry_run_actions: list[str] = []

        self.current_mode: str = MODE_STANDBY
        self._last_reported_mode: str | None = None
        self._last_saved_snapshot: dict[str, Any] = {}
        self._mode_runtime_seconds: dict[str, float] = {"pv": 0.0, "battery": 0.0}
        self._mode_energy_kwh: dict[str, float] = {"pv": 0.0, "battery": 0.0}
        self._stats_last_update: float | None = None
        self._stats_last_mode: str | None = None
        self._stats_last_power_watts = 0.0
        self._stats_last_persist = time.monotonic()
        self._active_notifications: dict[str, str] = {}
        self._notifications_initialized = False

        # v2.0.0 Pure Energy-Saving Physics, Room Presence, Weather Curve & 24h Timeline
        self._room_temp_history: dict[str, deque[tuple[float, float]]] = {}
        self._room_thermal_models: dict[str, dict[str, Any]] = {}
        self._room_unoccupied_since: dict[str, float] = {}
        self._room_presence_away: dict[str, bool] = {}
        self._room_smart_status: dict[str, dict[str, Any]] = {}
        self._weather_comp_target: float | None = None
        self._pv_forecast_watts: float | None = None
        self._forecast_min_outdoor: float | None = None
        self._timeline_24h: list[dict[str, Any]] = []
        self._last_electric_source: str | None = None
        self._pending_electric_source: str | None = None
        self._pending_electric_source_since: float = 0.0

        # v2.0.2 Cold-Start Pipe Priming, Bivalent Hysteresis, Source Dwell, Universal Watchdog & Per-Valve Delays
        self._hydronic_priming: bool = False
        self._hydronic_primed: bool = False
        self._outdoor_is_mild: bool | None = None
        self._a2w_temp_ok: bool | None = None
        self._active_hydronic_source: str | None = None
        self._active_hydronic_source_since: float = 0.0
        self._source_faults: dict[str, dict[str, Any]] = {}
        self._dc_beta_samples: dict[str, list[float]] = {}
        self._dc_beta_base_ring: list[float] = []
        self._dc_beta_valley_ring: list[float] = []
        self._dc_beta_recent_net: list[float] = []
        self._dc_beta_baseline_w: float | None = None
        self._dc_beta_baseline_source: str = "none"
        self._dc_beta_last_net_load: float | None = None
        self._dc_beta_last_active_unmonitored: int = 0
        self._dc_beta_prev_on: dict[str, bool] = {}
        self._dc_beta_step_watch: dict[str, dict[str, Any]] = {}
        self._dc_beta_last_estimates: dict[str, dict[str, Any]] = {}
        self._dc_beta_last_tick_ts: float | None = None
        self._dc_beta_last_state: dict[str, str] = {}
        self._dc_beta_last_target: dict[str, float | None] = {}
        self._dc_beta_last_ev_w: dict[str, float] = {}
        self._dc_beta_last_ev_pct: dict[str, float] = {}
        self._dc_beta_pending_jump: dict[str, int] = {}
        self._dc_beta_room_hist: dict[str, list[tuple[float, float]]] = {}
        self._dc_beta_defrost_watch: dict[str, dict[str, Any]] = {}
        self._dc_beta_sat_watch: dict[str, dict[str, Any]] = {}
        self._dc_beta_standby_since: dict[str, float] = {}
        self._dc_beta_heat_since: dict[str, float] = {}
        self._dc_beta_starts_30m: dict[str, list[float]] = {}
        self._dc_beta_proactive_ts: dict[str, float] = {}
        self._dc_beta_pending_offset_adj: dict[str, int] = {}
        self._dc_beta_pending_saved_kwh: dict[str, float] = {}
        self._dc_beta_pending_pv_harvest_kwh: dict[str, float] = {}
        self._dc_beta_totals: dict[str, Any] = {
            "saved_24h_kwh": 0.0,
            "pv_harvest_24h_kwh": 0.0,
            "real_24h_kwh": 0.0,
            "nominal_24h_kwh": 0.0,
            "saved_total_kwh": 0.0,
            "pv_harvest_total_kwh": 0.0,
            "real_total_kwh": 0.0,
            "nominal_total_kwh": 0.0,
            "offset_total_cnt": 0,
            "defrost_total_cnt": 0,
            "tray_total_cnt": 0,
            "events_count": 0,
        }
        self._source_heat_watch: dict[str, dict[str, Any]] = {}
        self._solar_thermal_last_switch_ts: float = 0.0
        self._circuit_dew_guards: dict[str, bool] = {}
        self._valve_opened_at: dict[str, float] = {}
        self._valve_wakeup_handle: Any = None
        self._valve_wakeup_at: float = 0.0
        self._circuit_pump_meta: dict[str, dict[str, Any]] = {}
        self._room_temp_samples: dict[str, list[tuple[float, float]]] = {}
        # v2.5.2 Thermal inertia, 3-state hydronic & per-emitter/circuit valve satisfaction tracking
        self._room_inertia_state: dict[str, dict[str, Any]] = {}
        self._room_last_thermal_state: dict[str, str] = {}
        self._valve_demand_satisfied: dict[str, bool] = {}
        self._relay_last_switch_mono: dict[str, float] = {}
        self._direct_elec_active_stage: dict[str, int] = {}
        self._passive_gas_active_state: dict[str, bool] = {}
        self._post_cmd_refresh_task: asyncio.Task | None = None
        self.analytics = HybridHeatingAnalyticsDB(
            hass,
            entry_id,
            retention_days=int(self.cfg.get(CONF_ANALYTICS_RETENTION_DAYS, DEFAULT_ANALYTICS_RETENTION_DAYS)),
        )
        # v2.5.1 BETA decoupling & self-correcting avg/peak profile + PV storage hysteresis
        self._dc_beta_peak_w: dict[str, float] = {}
        self._dc_beta_avg_w: dict[str, float] = {}
        self._dc_beta_eco_sig: str = ""
        self._dc_beta_pv_storage_active: dict[str, bool] = {}
        # v2.5.1 Standalone ML collector & toggleable AI-ML bridge (non-blocking)
        self.ml_store = HybridHeatingMLStore(
            hass,
            entry_id,
            retention_days=int(self.cfg.get(CONF_ML_RETENTION_DAYS, DEFAULT_ML_RETENTION_DAYS) or DEFAULT_ML_RETENTION_DAYS),
            sample_interval_sec=int(self.cfg.get(CONF_ML_SAMPLE_INTERVAL_SEC, DEFAULT_ML_SAMPLE_INTERVAL_SEC) or DEFAULT_ML_SAMPLE_INTERVAL_SEC),
        )
        self._ml_last_acc_ts: float | None = None
        self._ml_in_energy_wh_acc: float = 0.0
        self._ml_out_heat_wh_acc: float = 0.0
        self._ml_room_prev: dict[str, tuple[float, float]] = {}
        self.ai_bridge = HybridHeatingAIBridge(hass, self.ml_store)
        self._ai_ml_last_verdict: str = "off"
        self._ai_ml_last_bridge_ts: float = 0.0
        self._ml_last_x_vec: list[float] = []

    @property
    def dry_run(self) -> bool:
        return bool(self.cfg.get(CONF_DRY_RUN, False))

    def _log_decision(self, key: str, params: dict[str, Any] | None = None, level: str = "info") -> None:
        """Records an in-memory event for the Live Decision Log (zero Recorder writes)."""
        p = params or {}
        dedup_sig = f"{key}:{sorted(p.items())}"
        now_m = time.monotonic()
        last_t = self._last_log_dedup.get(dedup_sig)
        if last_t is not None and (now_m - last_t) < 60.0:
            return
        self._last_log_dedup[dedup_sig] = now_m
        self._decision_log.appendleft({
            "ts": dt_util.now().strftime("%H:%M:%S"),
            "key": key,
            "params": p,
            "level": level,
        })
        if key in (
            "mode_changed",
            "electric_power_source",
            "electric_power_source_partial",
            "buffer_depletion_latched",
            "buffer_priming_stalled",
            "buffer_viability_restored",
            "source_fault_detected",
            "source_faults_cleared",
        ):
            ev_tag = str(
                p.get("source")
                or p.get("mode")
                or key
            )
            now_ev_ts = time.time()
            self.analytics.record_event(now_ev_ts, key, ev_tag, dict(p))
            if (
                hasattr(self, "ml_store")
                and self.ml_store is not None
                and bool(self.cfg.get(CONF_ML_COLLECTOR_ENABLED, DEFAULT_ML_COLLECTOR_ENABLED))
            ):
                try:
                    self.ml_store.record_intervention(
                        now_ev_ts,
                        self._compute_ecosystem_signature(),
                        "system",
                        key,
                        dict(p),
                    )
                except Exception:
                    pass

    def clear_decision_log(self) -> None:
        self._decision_log.clear()
        self._last_log_dedup.clear()

    async def async_initialize(self) -> None:
        self._started_at_mono = time.monotonic()
        await self.schedule.async_load()
        await self.learner.async_load()
        self.analytics.set_dc_beta_rolling_window_hours(
            int(self.cfg.get(CONF_DC_INVERTER_ROLLING_WINDOW_H, DEFAULT_DC_INVERTER_ROLLING_WINDOW_H) or 72)
        )
        await self.analytics.async_initialize()
        await self.ml_store.async_initialize()
        self._dc_beta_eco_sig = self._compute_ecosystem_signature()
        self._register_ml_targets(self._dc_beta_eco_sig)
        self.ai_bridge.resolve_config_state(self.cfg)
        db_beta = await self.analytics.async_load_dc_beta_state()
        if isinstance(db_beta, dict):
            self._hydrate_dc_beta_state(db_beta)
        try:
            self._dc_beta_totals = await self.analytics.async_get_dc_beta_totals()
        except Exception:
            pass
        saved = await self._state_store.async_load()
        if isinstance(saved, dict):
            self.automation_enabled = bool(saved.get("automation_enabled", True))
            saved_mode = saved.get("control_mode")
            self.control_mode = (
                saved_mode
                if saved_mode in CONTROL_MODES
                else (CONTROL_MODE_AUTO if self.automation_enabled else CONTROL_MODE_PAUSED)
            )
            self.automation_enabled = self.control_mode != CONTROL_MODE_PAUSED
            self.auto_away_enabled = bool(saved.get("auto_away_enabled", True))
            self._battery_can_discharge = bool(saved.get("battery_can_discharge", False))
            self._away_active = bool(saved.get("away_active", False))
            self._away_suppressed_date = saved.get("away_suppressed_date")

            if isinstance(saved.get("startup_snapshot"), dict):
                self._startup_snapshot = saved["startup_snapshot"]
            if isinstance(saved.get("legacy_automation_states"), dict):
                self._legacy_automation_states = {
                    str(k): str(v) for k, v in saved["legacy_automation_states"].items()
                }

            now_ts = time.time()
            clear_ov_on_restart = bool(
                self.cfg.get(CONF_CLEAR_OVERRIDES_ON_RESTART, DEFAULT_CLEAR_OVERRIDES_ON_RESTART)
            )
            raw_ov = {} if clear_ov_on_restart else saved.get("manual_overrides", {})
            if isinstance(raw_ov, dict):
                for eid, ov in raw_ov.items():
                    if isinstance(ov, dict) and float(ov.get("until", 0)) > now_ts:
                        self._manual_overrides[str(eid)] = {
                            "until": float(ov["until"]),
                            "mode": str(ov.get("mode", "heat")),
                            "temp": float(ov["temp"]) if ov.get("temp") is not None else None,
                            "set_at": float(ov.get("set_at", now_ts)),
                            "source": str(ov.get("source", "device")),
                        }
            raw_rov = {} if clear_ov_on_restart else saved.get("room_overrides", {})
            if isinstance(raw_rov, dict):
                for rid, ov in raw_rov.items():
                    if isinstance(ov, dict) and float(ov.get("until", 0)) > now_ts:
                        self._room_overrides[str(rid)] = {
                            "until": float(ov["until"]),
                            "mode": str(ov.get("mode", "heat")),
                            "temp": float(ov["temp"]) if ov.get("temp") is not None else None,
                            "set_at": float(ov.get("set_at", now_ts)),
                            "source": str(ov.get("source", "room")),
                        }

            boost_until = float(saved.get("boost_until", 0.0) or 0.0)
            if boost_until > now_ts:
                self._boost_until = boost_until
                self._boost_delta = float(saved.get("boost_delta", DEFAULT_BOOST_DELTA_TEMP))

            raw_rboost = saved.get("room_boosts", {})
            if isinstance(raw_rboost, dict):
                for rid, rb in raw_rboost.items():
                    if isinstance(rb, dict) and float(rb.get("until", 0)) > now_ts:
                        self._room_boosts[str(rid)] = {
                            "until": float(rb["until"]),
                            "delta": max(-5.0, min(5.0, float(rb.get("delta", DEFAULT_BOOST_DELTA_TEMP)))),
                            "cooling": bool(rb.get("cooling", False)),
                        }

            stats = saved.get("mode_runtime_seconds", {})
            energy_stats = saved.get("mode_energy_kwh", {})
            if isinstance(stats, dict):
                for key in self._mode_runtime_seconds:
                    try:
                        self._mode_runtime_seconds[key] = max(0.0, float(stats.get(key, 0.0)))
                    except (TypeError, ValueError):
                        continue
            if isinstance(energy_stats, dict):
                for key in self._mode_energy_kwh:
                    try:
                        self._mode_energy_kwh[key] = max(0.0, float(energy_stats.get(key, 0.0)))
                    except (TypeError, ValueError):
                        continue
            bmin = saved.get("buffer_min_since_stop")
            self._buffer_min_since_stop = float(bmin) if bmin is not None else None
            lp = saved.get("last_pump_run_ts")
            if lp is not None:
                self._last_pump_run_ts = float(lp)
            # v2.5.2 Restore buffer trend, rate & rolling history across HA restarts
            bt_saved = saved.get("buffer_trend")
            if bt_saved in (TREND_RISING, TREND_STAGNATING, TREND_COOLING):
                self._buffer_trend = str(bt_saved)
            br_saved = saved.get("buffer_rate_c_per_h")
            if br_saved is not None:
                try:
                    self._buffer_rate_c_per_h = round(float(br_saved), 2)
                except (TypeError, ValueError):
                    pass
            raw_bhist = saved.get("buffer_history_epoch")
            if isinstance(raw_bhist, list):
                now_m_init = time.monotonic()
                restored_pts: list[tuple[float, float]] = []
                for pt in raw_bhist[-40:]:
                    if isinstance(pt, (list, tuple)) and len(pt) >= 2:
                        try:
                            pt_ts = float(pt[0])
                            pt_temp = float(pt[1])
                            age = now_ts - pt_ts
                            if 0.0 <= age <= 1200.0 and -20.0 <= pt_temp <= 120.0:
                                restored_pts.append((now_m_init - age, pt_temp))
                        except (TypeError, ValueError):
                            continue
                restored_pts.sort(key=lambda x: x[0])
                self._buffer_history = deque(restored_pts[-40:], maxlen=40)

            eco_saved = saved.get("pump_eco", {})
            if isinstance(eco_saved, dict):
                k_val = eco_saved.get("k_factor")
                if k_val is not None:
                    self._eco_k_factor = max(2.0, min(60.0, float(k_val)))
                self._eco_learned_samples = max(0, int(eco_saved.get("learned_samples", 0) or 0))
                lw = eco_saved.get("last_warmup_min")
                self._eco_last_warmup_min = float(lw) if lw is not None else None
                self._eco_saved_sec_total = max(0.0, float(eco_saved.get("saved_sec_total", 0.0) or 0.0))
                raw_ws = eco_saved.get("warmup_samples_72h")
                if isinstance(raw_ws, list):
                    self._eco_warmup_samples = [
                        s for s in raw_ws[-40:]
                        if isinstance(s, dict) and s.get("norm_k") is not None
                    ]
                    if self._eco_warmup_samples:
                        self._eco_learned_samples = len(self._eco_warmup_samples)
                ec = eco_saved.get("error_corr")
                if ec is not None:
                    self._eco_error_corr = max(0.70, min(1.40, float(ec)))
                hxd = eco_saved.get("hx_drop_c")
                if hxd is not None:
                    self._eco_hx_drop_c = max(0.0, min(15.0, float(hxd)))
                self._eco_hx_samples = max(0, int(eco_saved.get("hx_samples", 0) or 0))
                self._buffer_depletion_latched = bool(eco_saved.get("depletion_latched", False))
                self._eco_saved_date = str(eco_saved.get("saved_date", "") or "")
                today_iso = dt_util.now().date().isoformat()
                if self._eco_saved_date == today_iso:
                    self._eco_saved_sec_today = max(0.0, float(eco_saved.get("saved_sec_today", 0.0) or 0.0))
                else:
                    self._eco_saved_date = today_iso
                    self._eco_saved_sec_today = 0.0

            calib_mode = self.cfg.get(CONF_DYNAMIC_AC_CALIB_MODE, DEFAULT_DYNAMIC_AC_CALIB_MODE)
            if self.cfg.get(CONF_DYNAMIC_AC_CALIBRATION, False) and calib_mode == CALIB_MODE_PERSIST:
                raw_dyn = saved.get("dynamic_offsets", {})
                if isinstance(raw_dyn, dict):
                    for eid, val in raw_dyn.items():
                        try:
                            clamped = max(-3.0, min(3.0, round(float(val) * 2) / 2))
                            if abs(clamped) >= 0.05:
                                self._dynamic_offsets[str(eid)] = clamped
                        except (TypeError, ValueError):
                            continue

            raw_tm = saved.get("room_thermal_models", {})
            if isinstance(raw_tm, dict):
                for rid, tm in raw_tm.items():
                    if isinstance(tm, dict):
                        try:
                            self._room_thermal_models[str(rid)] = {
                                "heat_rate": max(0.2, min(6.0, float(tm.get("heat_rate", 1.2)))),
                                "cool_rate": max(0.05, min(3.0, float(tm.get("cool_rate", 0.4)))),
                                "heat_samples": max(0, int(tm.get("heat_samples", 0))),
                                "cool_samples": max(0, int(tm.get("cool_samples", 0))),
                                "cool_rate_per_dt": (
                                    max(0.002, min(0.25, float(tm["cool_rate_per_dt"])))
                                    if tm.get("cool_rate_per_dt") is not None else None
                                ),
                                "heat_rate_per_wdt": (
                                    max(0.005, min(0.40, float(tm["heat_rate_per_wdt"])))
                                    if tm.get("heat_rate_per_wdt") is not None else None
                                ),
                                "cool_events": [e for e in (tm.get("cool_events") or [])[-40:] if isinstance(e, dict)],
                                "heat_events": [e for e in (tm.get("heat_events") or [])[-40:] if isinstance(e, dict)],
                                "overshoot_c": round(max(0.0, min(3.0, float(tm.get("overshoot_c", 0.0) or 0.0))), 2),
                            }
                        except (TypeError, ValueError):
                            continue
            raw_tl = saved.get("timeline_24h", [])
            if isinstance(raw_tl, list):
                cutoff_ts = now_ts - 86400.0
                self._timeline_24h = [
                    seg for seg in raw_tl
                    if isinstance(seg, dict) and float(seg.get("end", 0)) >= cutoff_ts
                ][-288:]

            raw_dc_beta = saved.get("dc_inverter_beta")
            if isinstance(raw_dc_beta, dict) and self._dc_beta_baseline_w is None and not self._dc_beta_samples:
                try:
                    bw = raw_dc_beta.get("baseline_w")
                    if bw is not None:
                        self._dc_beta_baseline_w = max(0.0, float(bw))
                    bsrc = raw_dc_beta.get("baseline_source")
                    if isinstance(bsrc, str) and bsrc:
                        self._dc_beta_baseline_source = bsrc
                except (TypeError, ValueError):
                    pass
                vring = raw_dc_beta.get("valley_ring")
                if isinstance(vring, list):
                    cleaned_v: list[float] = []
                    for v in vring[-180:]:
                        try:
                            fv = float(v)
                            if 0.0 <= fv <= 30000.0:
                                cleaned_v.append(round(fv, 1))
                        except (TypeError, ValueError):
                            continue
                    self._dc_beta_valley_ring = cleaned_v
                ring = raw_dc_beta.get("base_ring")
                if isinstance(ring, list):
                    cleaned_ring: list[float] = []
                    for v in ring[-24:]:
                        try:
                            fv = float(v)
                            if 0.0 <= fv <= 30000.0:
                                cleaned_ring.append(round(fv, 1))
                        except (TypeError, ValueError):
                            continue
                    self._dc_beta_base_ring = cleaned_ring
                raw_smap = raw_dc_beta.get("samples")
                if isinstance(raw_smap, dict):
                    for eid, arr in raw_smap.items():
                        if isinstance(arr, list):
                            cleaned_arr: list[float] = []
                            for v in arr[-48:]:
                                try:
                                    fv = float(v)
                                    if 20.0 <= fv <= 10000.0:
                                        cleaned_arr.append(round(fv, 1))
                                except (TypeError, ValueError):
                                    continue
                            if cleaned_arr:
                                self._dc_beta_samples[str(eid)] = cleaned_arr

            self._last_saved_snapshot = dict(saved)

        self._setup_soc_listener()

    def schedule_post_command_refresh(self, delay_sec: float = 2.5) -> None:
        """Schedules a single fast follow-up refresh so SCADA/sensors pick up physical hvac_action feedback."""
        if self._post_cmd_refresh_task and not self._post_cmd_refresh_task.done():
            self._post_cmd_refresh_task.cancel()

        async def _delayed() -> None:
            try:
                await asyncio.sleep(max(0.5, float(delay_sec)))
                await self.async_request_refresh()
            except asyncio.CancelledError:
                return
            except Exception as err:  # noqa: BLE001
                _LOGGER.debug("Post-command fast refresh skipped: %s", err)

        try:
            self._post_cmd_refresh_task = self.hass.async_create_task(_delayed())
        except Exception:  # noqa: BLE001
            self._post_cmd_refresh_task = None

    def async_shutdown(self) -> None:
        if self._post_cmd_refresh_task and not self._post_cmd_refresh_task.done():
            self._post_cmd_refresh_task.cancel()
        self._post_cmd_refresh_task = None
        """Cleans up real-time event listeners on integration unload/reload."""
        if callable(self._soc_unsub):
            try:
                self._soc_unsub()
            except Exception:
                pass
            self._soc_unsub = None
        if self._valve_wakeup_handle is not None:
            try:
                self._valve_wakeup_handle.cancel()
            except Exception:
                pass
            self._valve_wakeup_handle = None
            self._valve_wakeup_at = 0.0

    async def async_close_analytics(self) -> None:
        """Flushes pending analytics & ML store deltas and closes SQLite cleanly on unload."""
        if hasattr(self, "analytics") and self.analytics is not None:
            await self.analytics.async_close()
        if hasattr(self, "ml_store") and self.ml_store is not None:
            await self.ml_store.async_close()

    def _setup_soc_listener(self) -> None:
        """Tracks real-time battery SOC dips so even a brief touch of <= soc_stop latches immediately."""
        self.async_shutdown()
        subs = infer_subsystems(self.cfg)
        soc_entity = self.cfg.get(CONF_BATTERY_SOC) if subs[CONF_HAS_BATTERY] else None
        if not soc_entity:
            return
        try:
            from homeassistant.helpers.event import async_track_state_change_event
        except Exception:
            return

        def _on_soc_event(event: Any) -> None:
            new_state = event.data.get("new_state") if hasattr(event, "data") and isinstance(event.data, dict) else None
            if new_state is None or new_state.state in ("unknown", "unavailable", "none", ""):
                return
            try:
                val = float(new_state.state)
            except (TypeError, ValueError):
                return
            soc_start = float(self.cfg.get(CONF_SOC_START, DEFAULT_SOC_START))
            soc_stop = float(self.cfg.get(CONF_SOC_STOP, DEFAULT_SOC_STOP))
            changed = self._update_battery_discharge_latch(val, soc_start, soc_stop)
            if changed:
                self.hass.async_create_task(self._async_persist_runtime())

        try:
            self._soc_unsub = async_track_state_change_event(self.hass, [soc_entity], _on_soc_event)
        except Exception:
            self._soc_unsub = None

    def _update_battery_discharge_latch(self, soc_val: float | None, soc_start: float, soc_stop: float) -> bool:
        """Strict hysteresis latch: once <= soc_stop, stays locked OFF until >= soc_start."""
        if soc_val is None:
            return False
        prev = self._battery_can_discharge
        if soc_val <= soc_stop:
            if prev:
                self._battery_can_discharge = False
                self._log_decision("battery_depleted_locked", {
                    "soc": round(soc_val, 1),
                    "stop": round(soc_stop, 1),
                    "start": round(soc_start, 1),
                })
                return True
        elif soc_val >= soc_start:
            if not prev:
                self._battery_can_discharge = True
                self._log_decision("battery_recharged_ready", {
                    "soc": round(soc_val, 1),
                    "start": round(soc_start, 1),
                })
                return True
        return False

    async def _async_persist_runtime(self) -> None:
        snapshot = {
            "automation_enabled": self.automation_enabled,
            "control_mode": self.control_mode,
            "auto_away_enabled": self.auto_away_enabled,
            "battery_can_discharge": self._battery_can_discharge,
            "away_active": self._away_active,
            "away_suppressed_date": self._away_suppressed_date,
            "buffer_min_since_stop": self._buffer_min_since_stop,
            "buffer_trend": self._buffer_trend,
            "buffer_rate_c_per_h": round(float(self._buffer_rate_c_per_h or 0.0), 2),
            "buffer_history_epoch": [
                [round(time.time() - max(0.0, time.monotonic() - float(m_ts)), 1), round(float(t_val), 2)]
                for (m_ts, t_val) in list(self._buffer_history)[-40:]
            ],
            "last_pump_run_ts": round(self._last_pump_run_ts, 0),
            "pump_eco": {
                "k_factor": round(self._eco_k_factor, 2),
                "learned_samples": self._eco_learned_samples,
                "last_warmup_min": self._eco_last_warmup_min,
                "saved_sec_today": round(self._eco_saved_sec_today, 0),
                "saved_sec_total": round(self._eco_saved_sec_total, 0),
                "saved_date": self._eco_saved_date,
                "warmup_samples_72h": self._eco_warmup_samples[-40:],
                "error_corr": round(self._eco_error_corr, 3),
                "hx_drop_c": round(self._eco_hx_drop_c, 2) if self._eco_hx_drop_c is not None else None,
                "hx_samples": self._eco_hx_samples,
                "depletion_latched": self._buffer_depletion_latched,
            },
            "startup_snapshot": self._startup_snapshot,
            "legacy_automation_states": self._legacy_automation_states,
            "boost_until": round(self._boost_until, 0) if self._boost_until > time.time() else 0.0,
            "boost_delta": self._boost_delta,
            "room_boosts": {
                rid: {
                    "until": round(rb["until"], 0),
                    "delta": rb["delta"],
                    "cooling": bool(rb.get("cooling", False)),
                }
                for rid, rb in self._room_boosts.items()
                if float(rb.get("until", 0)) > time.time()
            },
            "manual_overrides": {
                eid: {
                    "until": round(ov["until"], 0),
                    "mode": ov["mode"],
                    "temp": ov["temp"],
                    "set_at": round(ov["set_at"], 0),
                    "source": ov.get("source", "device"),
                }
                for eid, ov in self._manual_overrides.items()
            },
            "room_overrides": {
                rid: {
                    "until": round(ov["until"], 0),
                    "mode": ov["mode"],
                    "temp": ov["temp"],
                    "set_at": round(ov["set_at"], 0),
                    "source": ov.get("source", "room"),
                }
                for rid, ov in self._room_overrides.items()
            },
            "dynamic_offsets": (
                {
                    eid: round(float(val), 1)
                    for eid, val in self._dynamic_offsets.items()
                    if abs(float(val)) >= 0.05
                }
                if (
                    self.cfg.get(CONF_DYNAMIC_AC_CALIBRATION, False)
                    and self.cfg.get(CONF_DYNAMIC_AC_CALIB_MODE, DEFAULT_DYNAMIC_AC_CALIB_MODE) == CALIB_MODE_PERSIST
                )
                else {}
            ),
            "room_thermal_models": {
                rid: {
                    "heat_rate": round(float(tm.get("heat_rate", 1.2)), 2),
                    "cool_rate": round(float(tm.get("cool_rate", 0.4)), 2),
                    "heat_samples": int(tm.get("heat_samples", 0)),
                    "cool_samples": int(tm.get("cool_samples", 0)),
                    "cool_rate_per_dt": round(float(tm["cool_rate_per_dt"]), 4) if tm.get("cool_rate_per_dt") is not None else None,
                    "heat_rate_per_wdt": round(float(tm["heat_rate_per_wdt"]), 4) if tm.get("heat_rate_per_wdt") is not None else None,
                    "cool_events": (tm.get("cool_events") or [])[-40:],
                    "heat_events": (tm.get("heat_events") or [])[-40:],
                    "overshoot_c": round(float(tm.get("overshoot_c", 0.0) or 0.0), 2),
                }
                for rid, tm in self._room_thermal_models.items()
            },
            "timeline_24h": self._timeline_24h[-288:],
            "dc_inverter_beta": {
                "baseline_w": round(self._dc_beta_baseline_w, 1) if self._dc_beta_baseline_w is not None else None,
                "baseline_source": self._dc_beta_baseline_source,
                "base_ring": [round(float(v), 1) for v in self._dc_beta_base_ring[-24:]],
                "valley_ring": [round(float(v), 1) for v in self._dc_beta_valley_ring[-180:]],
                "samples": {
                    str(eid): [round(float(v), 1) for v in arr[-48:]]
                    for eid, arr in self._dc_beta_samples.items()
                    if arr
                },
            },
        }
        now = time.monotonic()
        if (
            now - self._stats_last_persist >= 900
            or "mode_runtime_seconds" not in self._last_saved_snapshot
            or "mode_energy_kwh" not in self._last_saved_snapshot
        ):
            snapshot["mode_runtime_seconds"] = {
                key: round(value, 1)
                for key, value in self._mode_runtime_seconds.items()
            }
            snapshot["mode_energy_kwh"] = {
                key: round(value, 4)
                for key, value in self._mode_energy_kwh.items()
            }
            self._stats_last_persist = now
        elif (
            "mode_runtime_seconds" in self._last_saved_snapshot
            and "mode_energy_kwh" in self._last_saved_snapshot
        ):
            snapshot["mode_runtime_seconds"] = self._last_saved_snapshot["mode_runtime_seconds"]
            snapshot["mode_energy_kwh"] = self._last_saved_snapshot["mode_energy_kwh"]
        if snapshot != self._last_saved_snapshot:
            self._last_saved_snapshot = snapshot
            await self._state_store.async_save(snapshot)

    # ------------------------------------------------------------------
    # Startup Snapshot, Legacy Automations & Shutdown Restore
    # ------------------------------------------------------------------
    def export_runtime_backup(self) -> dict[str, Any]:
        """Exports portable learned runtime tuning & control state for full configuration backups."""
        return {
            "control_mode": self.control_mode,
            "auto_away_enabled": bool(self.auto_away_enabled),
            "pump_eco": {
                "k_factor": round(float(self._eco_k_factor), 2),
                "learned_samples": int(self._eco_learned_samples),
                "last_warmup_min": self._eco_last_warmup_min,
            },
            "dynamic_offsets": {
                str(eid): round(float(val), 1)
                for eid, val in self._dynamic_offsets.items()
                if abs(float(val)) >= 0.05
            },
            "room_thermal_models": copy.deepcopy(self._room_thermal_models),
        }

    async def async_restore_runtime_backup(
        self,
        runtime_data: dict[str, Any],
        device_mapping: dict[str, str] | None = None,
    ) -> dict[str, Any]:
        """Restores learned Pump Eco k_factor & dynamic AC offsets (with optional device remapping)."""
        if not isinstance(runtime_data, dict):
            return {"restored": False}
        dmap = device_mapping or {}
        applied_items: list[str] = []

        eco = runtime_data.get("pump_eco")
        if isinstance(eco, dict):
            if eco.get("k_factor") is not None:
                try:
                    self._eco_k_factor = max(2.0, min(60.0, float(eco["k_factor"])))
                    applied_items.append("pump_eco_k_factor")
                except (TypeError, ValueError):
                    pass
            if eco.get("learned_samples") is not None:
                try:
                    self._eco_learned_samples = max(0, int(eco["learned_samples"]))
                except (TypeError, ValueError):
                    pass
            if "last_warmup_min" in eco:
                lw = eco.get("last_warmup_min")
                try:
                    self._eco_last_warmup_min = float(lw) if lw is not None else None
                except (TypeError, ValueError):
                    pass

        raw_dyn = runtime_data.get("dynamic_offsets")
        if isinstance(raw_dyn, dict):
            new_offsets: dict[str, float] = {}
            for old_eid, val in raw_dyn.items():
                old_s = str(old_eid).strip()
                if old_s in dmap:
                    target_eid = str(dmap[old_s] or "").strip()
                else:
                    target_eid = old_s
                if not target_eid:
                    continue
                try:
                    clamped = max(-3.0, min(3.0, round(float(val) * 2) / 2))
                    if abs(clamped) >= 0.05:
                        new_offsets[target_eid] = clamped
                except (TypeError, ValueError):
                    continue
            self._dynamic_offsets = new_offsets
            self._dynamic_calib_ts.clear()
            applied_items.append("dynamic_offsets")

        raw_tm = runtime_data.get("room_thermal_models")
        if isinstance(raw_tm, dict):
            for rid, tm in raw_tm.items():
                if isinstance(tm, dict):
                    try:
                        self._room_thermal_models[str(rid)] = {
                            "heat_rate": max(0.2, min(6.0, float(tm.get("heat_rate", 1.2)))),
                            "cool_rate": max(0.05, min(3.0, float(tm.get("cool_rate", 0.4)))),
                            "heat_samples": max(0, int(tm.get("heat_samples", 0))),
                            "cool_samples": max(0, int(tm.get("cool_samples", 0))),
                        }
                    except (TypeError, ValueError):
                        continue
            applied_items.append("room_thermal_models")

        if "auto_away_enabled" in runtime_data:
            self.auto_away_enabled = bool(runtime_data["auto_away_enabled"])
            applied_items.append("auto_away_enabled")

        await self._async_persist_runtime()
        return {"restored": True, "items": applied_items}

    def _capture_startup_snapshot(self) -> dict[str, Any]:
        subs = infer_subsystems(self.cfg)
        pump_id = self.cfg.get(CONF_PUMP_SWITCH) if (subs[CONF_HAS_BUFFER] or subs[CONF_HAS_FANCOILS]) else None
        pump_val = None
        if pump_id and (pst := self.hass.states.get(pump_id)):
            pump_val = pst.state == "on"

        devices_snap: dict[str, dict[str, Any]] = {}
        extra_climates = [c for c in (self.cfg.get(CONF_A2W_CLIMATE), self.cfg.get(CONF_GAS_CLIMATE)) if c]
        for dev_id in (list(self.cfg.get(CONF_FANCOILS, [])) + list(self.cfg.get(CONF_ACS, [])) + extra_climates):
            st = self.hass.states.get(dev_id)
            if st and st.state not in ("unknown", "unavailable"):
                raw_t = st.attributes.get("temperature")
                devices_snap[dev_id] = {
                    "mode": st.state,
                    "temp": float(raw_t) if raw_t is not None else None,
                }

        circuits_snap: dict[str, dict[str, Any]] = {}
        for circ in self.schedule.get_circuits():
            ctrl = circ.get("control_entity")
            if ctrl:
                circuits_snap[circ["id"]] = {
                    "entity": ctrl,
                    "active": self._is_circuit_entity_on(ctrl),
                }

        legacy_snap: dict[str, str] = {}
        for aid in self.cfg.get(CONF_LEGACY_AUTOMATIONS, []) or []:
            st = self.hass.states.get(aid)
            if st and st.state in ("on", "off"):
                legacy_snap[aid] = st.state

        snap = {
            "captured_at": dt_util.now().strftime("%Y-%m-%d %H:%M"),
            "pump_entity": pump_id,
            "pump_on": pump_val,
            "devices": devices_snap,
            "circuits": circuits_snap,
            "legacy_automations": legacy_snap,
        }
        self._startup_snapshot = snap
        self._log_decision("snapshot_captured", {"count": len(devices_snap)})
        return snap

    async def _async_takeover_legacy_automations(self) -> None:
        legacy_list = list(self.cfg.get(CONF_LEGACY_AUTOMATIONS, []) or [])
        if not legacy_list:
            return
        for aid in legacy_list:
            st = self.hass.states.get(aid)
            if not st or st.state in ("unknown", "unavailable"):
                continue
            if aid not in self._legacy_automation_states:
                self._legacy_automation_states[aid] = st.state
            if st.state == "on":
                if self.dry_run:
                    self._dry_run_actions.append(f"automation.turn_off({aid})")
                else:
                    await self.hass.services.async_call(
                        "automation", "turn_off", {"entity_id": aid, "stop_actions": False}
                    )
                    self._log_decision("legacy_taken_over", {"entity": aid})

    async def _async_restore_legacy_automations(self) -> None:
        if not self._legacy_automation_states:
            return
        restored = 0
        for aid, orig_state in list(self._legacy_automation_states.items()):
            if orig_state == "on":
                if self.dry_run:
                    self._dry_run_actions.append(f"automation.turn_on({aid})")
                else:
                    await self.hass.services.async_call("automation", "turn_on", {"entity_id": aid})
                    restored += 1
        self._legacy_automation_states.clear()
        if restored:
            self._log_decision("legacy_restored", {"count": restored})

    async def async_set_control_mode(self, mode: str) -> None:
        if mode not in CONTROL_MODES:
            raise ValueError(f"Unknown control mode: {mode}")
        was_paused = self.control_mode == CONTROL_MODE_PAUSED
        self.control_mode = mode
        self.automation_enabled = mode != CONTROL_MODE_PAUSED
        if was_paused and self.automation_enabled:
            self._capture_startup_snapshot()
            await self._async_takeover_legacy_automations()
        self.reset_applied_keys()

    def set_control_mode(self, mode: str) -> None:
        if mode not in CONTROL_MODES:
            raise ValueError(f"Unknown control mode: {mode}")
        was_paused = self.control_mode == CONTROL_MODE_PAUSED
        self.control_mode = mode
        self.automation_enabled = mode != CONTROL_MODE_PAUSED
        if was_paused and self.automation_enabled:
            self._capture_startup_snapshot()
        self.reset_applied_keys()

    async def async_pause_with_mode(
        self,
        pause_mode: str = PAUSE_BEHAVIOR_ONLY,
        restore_legacy: bool | None = None,
    ) -> None:
        """Pauses automation with selectable behavior: pause_only, restore_snapshot, or all_off."""
        if pause_mode not in PAUSE_BEHAVIORS:
            pause_mode = PAUSE_BEHAVIOR_ONLY
        should_restore_legacy = (
            bool(self.cfg.get(CONF_RESTORE_LEGACY_ON_PAUSE, True))
            if restore_legacy is None
            else bool(restore_legacy)
        )

        self.control_mode = CONTROL_MODE_PAUSED
        self.automation_enabled = False
        self._boost_until = 0.0
        self.reset_applied_keys()

        subs = infer_subsystems(self.cfg)
        buf_temp = self._get_float(self.cfg.get(CONF_BUFFER_TEMP)) if subs[CONF_HAS_BUFFER] else None
        buf_min = float(self.cfg.get(CONF_BUFFER_MIN, DEFAULT_BUFFER_MIN))

        if pause_mode == PAUSE_BEHAVIOR_RESTORE and self._startup_snapshot:
            snap = self._startup_snapshot
            for dev_id, dstate in snap.get("devices", {}).items():
                await self._apply_climate(
                    dev_id,
                    dstate.get("mode", "off"),
                    dstate.get("temp"),
                    f"restore:{dev_id}",
                    force=True,
                    respect_cooling=False,
                )
            for cid, cstate in snap.get("circuits", {}).items():
                if cstate.get("entity") and cstate.get("active") is not None:
                    await self._set_circuit_entity(cstate["entity"], bool(cstate["active"]))
            pump_ent = snap.get("pump_entity")
            pump_on = snap.get("pump_on")
            if pump_ent and pump_on is not None:
                if pump_on and buf_temp is not None and buf_temp < buf_min:
                    self._log_decision("restore_pump_skipped_cold", {"temp": buf_temp}, level="warn")
                else:
                    await self._set_switch(pump_ent, bool(pump_on))
            self._log_decision("shutdown_restored", {"at": snap.get("captured_at", "")})
        elif pause_mode == PAUSE_BEHAVIOR_ALL_OFF:
            for dev_id in (list(self.cfg.get(CONF_FANCOILS, [])) + list(self.cfg.get(CONF_ACS, []))):
                await self._apply_climate(dev_id, "off", None, f"all_off:{dev_id}", force=True, respect_cooling=True)
            await self._async_set_source_state(self.cfg.get(CONF_A2W_CLIMATE), self.cfg.get(CONF_A2W_SWITCH), "off", None, "all_off_a2w")
            await self._async_set_source_state(self.cfg.get(CONF_GAS_CLIMATE), self.cfg.get(CONF_GAS_SWITCH), "off", None, "all_off_gas")
            for circ in self.schedule.get_circuits():
                if circ.get("control_entity"):
                    await self._set_circuit_entity(circ["control_entity"], False)
            pump_id = self.cfg.get(CONF_PUMP_SWITCH) if (subs[CONF_HAS_BUFFER] or subs[CONF_HAS_FANCOILS]) else None
            if pump_id and not self._buffer_overheat:
                await self._set_switch(pump_id, False)
            self._log_decision("shutdown_all_off")
        else:
            self._log_decision("shutdown_pause_only")

        if should_restore_legacy:
            await self._async_restore_legacy_automations()

        await self._async_persist_runtime()

    # ------------------------------------------------------------------
    # Boost, Away, Overrides helpers
    # ------------------------------------------------------------------
    def _effective_boost_delta(self, cooling: bool, delta: float | None = None) -> float:
        if delta is not None:
            return max(-5.0, min(5.0, round(float(delta) * 2) / 2))
        if cooling:
            cool_d = abs(float(self.cfg.get(CONF_BOOST_COOL_DELTA_TEMP, DEFAULT_BOOST_COOL_DELTA_TEMP)))
            return -max(0.5, min(5.0, round(cool_d * 2) / 2))
        heat_d = abs(float(self.cfg.get(CONF_BOOST_DELTA_TEMP, DEFAULT_BOOST_DELTA_TEMP)))
        return max(0.5, min(5.0, round(heat_d * 2) / 2))

    def _is_boost_cooling_context(self, cooling: bool | None) -> bool:
        if cooling is not None:
            return bool(cooling)
        return bool(
            self._is_cooling_mode_now()
            or self.control_mode == CONTROL_MODE_COOL
            or self.schedule.active_season == "summer"
        )

    def activate_boost(
        self,
        minutes: int | None = None,
        delta: float | None = None,
        cooling: bool | None = None,
    ) -> None:
        mins = minutes if minutes is not None else int(self.cfg.get(CONF_BOOST_MINUTES, DEFAULT_BOOST_MINUTES))
        is_cool = self._is_boost_cooling_context(cooling)
        d_temp = self._effective_boost_delta(is_cool, delta)
        self._boost_until = time.time() + max(5, mins) * 60.0
        self._boost_delta = d_temp
        self.reset_applied_keys()
        self._log_decision("boost_started", {"min": mins, "delta": f"{d_temp:+.1f}"})

    def cancel_boost(self) -> None:
        if self._boost_until > 0:
            self._boost_until = 0.0
            self.reset_applied_keys()
            self._log_decision("boost_ended")

    def is_boost_active(self, now_ts: float) -> bool:
        if self._boost_until > 0 and now_ts >= self._boost_until:
            self._boost_until = 0.0
            self.reset_applied_keys()
            self._log_decision("boost_ended")
            return False
        return self._boost_until > now_ts

    def activate_room_boost(
        self,
        room_id: str,
        minutes: int | None = None,
        delta: float | None = None,
        cooling: bool | None = None,
    ) -> None:
        mins = minutes if minutes is not None else int(self.cfg.get(CONF_BOOST_MINUTES, DEFAULT_BOOST_MINUTES))
        is_cool = self._is_boost_cooling_context(cooling)
        d_temp = self._effective_boost_delta(is_cool, delta)
        self._room_boosts[room_id] = {
            "until": time.time() + max(5, mins) * 60.0,
            "delta": d_temp,
            "cooling": is_cool,
        }
        room = self.schedule.get_room(room_id)
        if room:
            for d in room.get("devices", []):
                self._last_applied_key.pop(d, None)
        self._log_decision("room_boost_started", {
            "room": room["name"] if room else room_id,
            "min": mins,
            "delta": f"{d_temp:+.1f}°C",
        })

    def cancel_room_boost(self, room_id: str) -> None:
        if room_id in self._room_boosts:
            self._room_boosts.pop(room_id, None)
            room = self.schedule.get_room(room_id)
            if room:
                for d in room.get("devices", []):
                    self._last_applied_key.pop(d, None)
            self._log_decision("room_boost_ended", {"room": room["name"] if room else room_id})

    def get_room_boost(self, room_id: str | None, now_ts: float) -> dict[str, Any] | None:
        if not room_id or not self.automation_enabled:
            return None
        rb = self._room_boosts.get(room_id)
        if not rb:
            return None
        if float(rb.get("until", 0)) <= now_ts:
            self._room_boosts.pop(room_id, None)
            room = self.schedule.get_room(room_id)
            if room:
                for d in room.get("devices", []):
                    self._last_applied_key.pop(d, None)
            self._log_decision("room_boost_ended", {"room": room["name"] if room else room_id})
            return None
        return rb

    def _prune_expired_room_boosts(self, now_ts: float) -> None:
        for rid in list(self._room_boosts.keys()):
            rb = self._room_boosts.get(rid)
            if rb and float(rb.get("until", 0)) <= now_ts:
                self._room_boosts.pop(rid, None)
                room = self.schedule.get_room(rid)
                if room:
                    for d in room.get("devices", []):
                        self._last_applied_key.pop(d, None)
                self._log_decision("room_boost_ended", {"room": room["name"] if room else rid})

    # ------------------------------------------------------------------
    # Pump Eco Mode (Demand-Based Parking, Lookahead Pre-Circulation & Self-Learning)
    # ------------------------------------------------------------------
    async def async_set_pump_eco_config(
        self,
        enabled: bool | None = None,
        mode: str | None = None,
        preheat_min: int | None = None,
    ) -> None:
        """Updates Pump Eco settings live and persists them into config entry options."""
        changed = False
        if enabled is not None:
            new_en = bool(enabled)
            if bool(self.cfg.get(CONF_PUMP_ECO_ENABLED, DEFAULT_PUMP_ECO_ENABLED)) != new_en:
                self.cfg[CONF_PUMP_ECO_ENABLED] = new_en
                self._log_decision("pump_eco_toggled", {"state": "ON" if new_en else "OFF"})
                changed = True
        if mode is not None and mode in PUMP_ECO_MODES:
            if self.cfg.get(CONF_PUMP_ECO_MODE, DEFAULT_PUMP_ECO_MODE) != mode:
                self.cfg[CONF_PUMP_ECO_MODE] = mode
                changed = True
        if preheat_min is not None:
            clamped = max(1, min(60, int(round(float(preheat_min)))))
            if int(self.cfg.get(CONF_PUMP_ECO_PREHEAT_MIN, DEFAULT_PUMP_ECO_PREHEAT_MIN)) != clamped:
                self.cfg[CONF_PUMP_ECO_PREHEAT_MIN] = clamped
                changed = True

        if changed:
            entry = (
                self.hass.config_entries.async_get_entry(self.entry_id)
                if hasattr(self.hass, "config_entries")
                else None
            )
            if entry is not None:
                merged = {
                    **entry.data,
                    **entry.options,
                    CONF_PUMP_ECO_ENABLED: bool(self.cfg.get(CONF_PUMP_ECO_ENABLED, DEFAULT_PUMP_ECO_ENABLED)),
                    CONF_PUMP_ECO_MODE: self.cfg.get(CONF_PUMP_ECO_MODE, DEFAULT_PUMP_ECO_MODE),
                    CONF_PUMP_ECO_PREHEAT_MIN: int(self.cfg.get(CONF_PUMP_ECO_PREHEAT_MIN, DEFAULT_PUMP_ECO_PREHEAT_MIN)),
                }
                self.hass.config_entries.async_update_entry(entry, options=merged)

    async def async_reset_pump_eco_learning(self) -> None:
        """Resets learned pipe warm-up constant, 72h sample history, error correction and depletion latch."""
        self._eco_k_factor = 12.0
        self._eco_learned_samples = 0
        self._eco_last_warmup_min = None
        self._eco_warmup_session = None
        self._eco_warmup_samples = []
        self._eco_error_corr = 1.0
        self._buffer_depletion_latched = False
        self._buffer_viability_reason = "ok"
        self._log_decision("pump_eco_learning_reset")
        await self._async_persist_runtime()

    def is_kids_pin_unlocked(self, now_ts: float | None = None) -> bool:
        ts = time.time() if now_ts is None else now_ts
        if self._kids_pin_unlock_until > ts:
            return True
        if self._kids_pin_unlock_until > 0.0:
            self._kids_pin_unlock_until = 0.0
        return False

    def is_kids_control_allowed(self, now_ts: float | None = None) -> bool:
        return bool(self.cfg.get(CONF_KIDS_CONTROL_ENABLED, DEFAULT_KIDS_CONTROL_ENABLED)) or self.is_kids_pin_unlocked(now_ts)

    def try_unlock_kids_pin(self, entered_pin: str) -> tuple[bool, str]:
        """Verifies Kids PIN on the backend using constant-time comparison."""
        stored = re.sub(r"\D", "", str(self.cfg.get(CONF_KIDS_PIN, DEFAULT_KIDS_PIN) or ""))
        if not stored:
            return False, "pin_not_configured"
        candidate = re.sub(r"\D", "", str(entered_pin or ""))
        if not candidate or not hmac.compare_digest(candidate, stored):
            return False, "invalid_pin"
        mins = max(1, min(120, int(self.cfg.get(CONF_KIDS_PIN_UNLOCK_MIN, DEFAULT_KIDS_PIN_UNLOCK_MIN))))
        self._kids_pin_unlock_until = time.time() + (mins * 60.0)
        self._log_decision("kids_pin_unlocked", {"minutes": mins})
        return True, "ok"

    def lock_kids_pin(self) -> None:
        """Immediately revokes temporary PIN unlock."""
        if self._kids_pin_unlock_until > 0.0:
            self._kids_pin_unlock_until = 0.0
            self._log_decision("kids_pin_locked")

    async def async_set_kids_control_config(
        self,
        enabled: bool | None = None,
        min_temp: float | None = None,
        max_temp: float | None = None,
    ) -> None:
        """Updates Kids card parental permission lock & safe bounds and persists into options."""
        changed = False
        if enabled is not None:
            new_en = bool(enabled)
            if bool(self.cfg.get(CONF_KIDS_CONTROL_ENABLED, DEFAULT_KIDS_CONTROL_ENABLED)) != new_en:
                self.cfg[CONF_KIDS_CONTROL_ENABLED] = new_en
                if not new_en:
                    self._kids_pin_unlock_until = 0.0
                self._log_decision("kids_control_toggled", {"state": "ON" if new_en else "OFF"})
                changed = True
        cur_min = float(self.cfg.get(CONF_KIDS_MIN_TEMP, DEFAULT_KIDS_MIN_TEMP))
        cur_max = float(self.cfg.get(CONF_KIDS_MAX_TEMP, DEFAULT_KIDS_MAX_TEMP))
        if min_temp is not None:
            new_min = round(max(16.0, min(24.0, float(min_temp))) * 2) / 2
            if new_min != cur_min:
                cur_min = new_min
                self.cfg[CONF_KIDS_MIN_TEMP] = cur_min
                changed = True
        if max_temp is not None:
            new_max = round(max(18.0, min(26.0, float(max_temp))) * 2) / 2
            if new_max != cur_max:
                cur_max = new_max
                self.cfg[CONF_KIDS_MAX_TEMP] = cur_max
                changed = True
        if cur_max < cur_min + 0.5:
            cur_max = min(26.0, round((cur_min + 0.5) * 2) / 2)
            self.cfg[CONF_KIDS_MAX_TEMP] = cur_max
            changed = True

        if changed:
            entry = (
                self.hass.config_entries.async_get_entry(self.entry_id)
                if hasattr(self.hass, "config_entries")
                else None
            )
            if entry is not None:
                merged = {
                    **entry.data,
                    **entry.options,
                    CONF_KIDS_CONTROL_ENABLED: bool(self.cfg.get(CONF_KIDS_CONTROL_ENABLED, DEFAULT_KIDS_CONTROL_ENABLED)),
                    CONF_KIDS_MIN_TEMP: float(self.cfg.get(CONF_KIDS_MIN_TEMP, DEFAULT_KIDS_MIN_TEMP)),
                    CONF_KIDS_MAX_TEMP: float(self.cfg.get(CONF_KIDS_MAX_TEMP, DEFAULT_KIDS_MAX_TEMP)),
                }
                self.hass.config_entries.async_update_entry(entry, options=merged)

    def _friendly_name(self, entity_id: str) -> str:
        st = self.hass.states.get(entity_id)
        if st:
            return str(st.attributes.get("friendly_name") or entity_id)
        return entity_id

    def _get_fancoil_temp_for_eco(self, fc: str, frost_info: dict[str, dict[str, Any]]) -> float | None:
        t = frost_info.get(fc, {}).get("temp")
        if t is not None:
            return t
        st = self.hass.states.get(fc)
        if st:
            ct = st.attributes.get("current_temperature")
            if ct is not None:
                try:
                    return float(ct)
                except (TypeError, ValueError):
                    pass
        return None

    def _eval_pump_eco_room_demand(
        self,
        fancoils: list[str],
        enabled_circuits: list[dict[str, Any]],
        circuit_demands: dict[str, bool],
        slots: dict[str, dict[str, Any]],
        frost_info: dict[str, dict[str, Any]],
        boost_active: bool,
        now_ts: float,
        solar_paused_fancoils: set[str] | None = None,
    ) -> tuple[bool, bool, int]:
        """Returns (has_real_demand, is_urgent_demand, demanding_device_count)."""
        has_demand = False
        is_urgent = False
        demanding_count = 0

        # Only controlled hydronic circuits (with a valve/pump entity) without assigned fancoils keep fail-safe demand;
        # empty/plugged circuits with no control_entity are purely informational and never block Pump Eco.
        for circ in enabled_circuits:
            cid = circ["id"]
            c_devs = [d for d in circ.get("devices", []) if d in slots]
            if not c_devs and circ.get("control_entity") and circuit_demands.get(cid, False):
                has_demand = True
                demanding_count += 1

        paused_fcs = solar_paused_fancoils or set()
        for fc in fancoils:
            if self._window_paused.get(fc, False) or fc in paused_fcs:
                self._eco_fc_demand[fc] = False
                continue
            if (not self._can_trigger_pump(fc)) and (not frost_info.get(fc, {}).get("frost")):
                self._eco_fc_demand[fc] = False
                continue

            slot = slots[fc]
            ov, _ = self._get_effective_override(fc, now_ts)
            room = self.schedule.get_room_for_device(fc)
            rb = self.get_room_boost(room["id"] if room else None, now_ts)

            want_heat = False
            tgt: float | None = None
            fc_urgent = False

            if frost_info.get(fc, {}).get("frost"):
                want_heat = True
                tgt = float(frost_info.get(fc, {}).get("target") or self.cfg.get(CONF_FROST_TEMP, DEFAULT_FROST_TEMP))
                fc_urgent = True
            elif ov is not None:
                want_heat = ov["mode"] == "heat"
                tgt = ov["temp"]
                fc_urgent = want_heat
            elif rb is not None:
                want_heat = True
                tgt = min(30.0, round((slot["temp"] + abs(rb["delta"])) * 2) / 2)
                fc_urgent = True
            elif boost_active:
                want_heat = True
                tgt = min(30.0, round((slot["temp"] + abs(self._boost_delta)) * 2) / 2)
                fc_urgent = True
            elif slot["on"]:
                want_heat = True
                tgt = slot["temp"]

            if not want_heat:
                self._eco_fc_demand[fc] = False
                continue

            r_t = self._get_fancoil_temp_for_eco(fc, frost_info)
            st = self.hass.states.get(fc)
            hvac_action = str(st.attributes.get("hvac_action", "")).lower() if st else ""

            if r_t is None or tgt is None:
                # Fail-safe: never starve a room that has no temperature sensor
                dev_demands = True
            else:
                dev_cfg = self.schedule.get_device_config(fc)
                h_on = float(dev_cfg.get("hysteresis_on", 0.0) or 0.0)
                h_off = float(dev_cfg.get("hysteresis_off", 0.0) or 0.0)
                if h_on > 0.0 or h_off > 0.0:
                    dev_demands = self._eval_hysteresis(fc, tgt, r_t, mode="heat", commit=False)
                    if r_t <= (tgt - max(0.6, h_on + 0.3)):
                        fc_urgent = True
                else:
                    prev_d = self._eco_fc_demand.get(fc, False)
                    if r_t >= (tgt + 0.1):
                        # External room thermometer (or active temp sensor) has priority:
                        # once target + 0.1°C is reached, do not let a colder internal fancoil
                        # sensor's hvac_action=="heating" keep the circulation pump running.
                        dev_demands = False
                    elif hvac_action == "heating" or r_t <= (tgt - 0.3) or fc_urgent:
                        dev_demands = True
                    else:
                        dev_demands = prev_d
                    if r_t <= (tgt - 0.6):
                        fc_urgent = True

            self._eco_fc_demand[fc] = dev_demands
            if dev_demands:
                has_demand = True
                demanding_count += 1
                if fc_urgent:
                    is_urgent = True

        return has_demand, is_urgent, demanding_count

    @staticmethod
    def _weighted_median(items: list[tuple[float, float]]) -> float:
        """Computes a recency-weighted median from (value, weight) pairs."""
        valid = [(float(v), max(0.01, float(w))) for v, w in items]
        if not valid:
            return 12.0
        valid.sort(key=lambda x: x[0])
        total_w = sum(w for _, w in valid)
        acc = 0.0
        half = total_w / 2.0
        for v, w in valid:
            acc += w
            if acc >= half:
                return v
        return valid[-1][0]

    @staticmethod
    def _outdoor_dt_scale(outdoor_delta_t: float | None) -> float:
        """Physics scaling factor for active pipe heat loss relative to a 20 °C indoor-outdoor ΔT baseline."""
        if outdoor_delta_t is None:
            return 1.0
        return max(0.75, min(1.45, 0.70 + 0.30 * (max(2.0, float(outdoor_delta_t)) / 20.0)))

    def _compute_living_indoor_avg(
        self,
        frost_info: dict[str, dict[str, Any]],
        fallback_indoor: float | None,
    ) -> float | None:
        """Averages current room temperatures across primary living rooms (excluding secondary-only zones)."""
        temps: list[float] = []
        for room in self.schedule.get_rooms():
            if self._is_secondary_only_room(room):
                continue
            rt = self._get_float(room.get("room_temp_sensor"))
            if rt is None:
                for d in room.get("devices", []):
                    t = frost_info.get(d, {}).get("temp")
                    if t is not None:
                        rt = float(t)
                        break
            if rt is not None:
                temps.append(rt)
        if temps:
            return round(sum(temps) / len(temps), 2)
        return fallback_indoor

    def _update_hx_drop_learning(
        self,
        pump_running: bool,
        buffer_temp: float | None,
        flow_temp: float | None,
        return_temp: float | None,
        ret_min: float,
        *,
        is_priming: bool = False,
        is_antiseize: bool = False,
    ) -> None:
        """Passively learns internal buffer heat-exchanger drop (buffer_temp - flow_temp) during steady circulation.
        Excludes pipe-priming and pump anti-seize minutes so cold slug transients never pollute HX drop."""
        if (
            not pump_running
            or is_priming
            or is_antiseize
            or buffer_temp is None
            or flow_temp is None
            or return_temp is None
            or return_temp < ret_min
            or buffer_temp <= flow_temp
        ):
            return
        drop = max(0.0, min(15.0, float(buffer_temp) - float(flow_temp)))
        if self._eco_hx_drop_c is None or self._eco_hx_samples == 0:
            self._eco_hx_drop_c = drop
        else:
            alpha = 0.25 if self._eco_hx_samples < 5 else 0.12
            self._eco_hx_drop_c = (self._eco_hx_drop_c * (1.0 - alpha)) + (drop * alpha)
        self._eco_hx_samples = min(999, self._eco_hx_samples + 1)

    def _effective_hx_drop(self, has_flow_sensor: bool) -> float:
        if self._eco_hx_drop_c is not None:
            return float(self._eco_hx_drop_c)
        return 4.0 if has_flow_sensor else 0.0

    def _recompute_eco_adaptive_k(self, now_ts: float, open_circuits_count: int | None = None) -> None:
        """Maintains a 72h rolling window (with min-3 safety net) and computes recency-weighted median k & error correction."""
        cutoff = now_ts - 259200.0  # 72 hours
        if len(self._eco_warmup_samples) > 3:
            fresh = [s for s in self._eco_warmup_samples if float(s.get("ts", 0)) >= cutoff]
            if len(fresh) >= 3:
                self._eco_warmup_samples = fresh[-40:]
            else:
                self._eco_warmup_samples = self._eco_warmup_samples[-3:]
        self._eco_learned_samples = len(self._eco_warmup_samples)
        if not self._eco_warmup_samples:
            return

        # Prefer samples matching active circuit count if at least 2 exist
        matching = (
            [s for s in self._eco_warmup_samples if s.get("open_circuits") == open_circuits_count]
            if open_circuits_count is not None
            else []
        )
        pool = matching if len(matching) >= 2 else self._eco_warmup_samples

        k_weighted: list[tuple[float, float]] = []
        err_weighted: list[tuple[float, float]] = []
        for s in pool:
            age_h = max(0.0, (now_ts - float(s.get("ts", now_ts))) / 3600.0)
            w = math.exp(-age_h / 48.0)  # Smooth 48h half-decay inside 72h window
            nk = s.get("norm_k")
            if nk is not None:
                k_weighted.append((float(nk), w))
            er = s.get("err_ratio")
            if er is not None:
                err_weighted.append((float(er), w))

        if k_weighted:
            self._eco_k_factor = max(2.0, min(45.0, self._weighted_median(k_weighted)))
        if len(err_weighted) >= 2:
            med_err = self._weighted_median(err_weighted)
            target_corr = max(0.70, min(1.40, 0.5 * 1.0 + 0.5 * med_err))
            self._eco_error_corr = round(0.6 * self._eco_error_corr + 0.4 * target_corr, 3)

    def _compute_eco_preheat_lead_min(
        self,
        eco_mode: str,
        manual_preheat_min: int,
        buffer_temp: float | None,
        return_temp: float | None,
        ret_min: float,
        flow_temp: float | None = None,
        outdoor_delta_t: float | None = None,
        pump_running: bool = False,
    ) -> int:
        if eco_mode != PUMP_ECO_MODE_AUTO:
            return max(1, min(60, manual_preheat_min))

        if return_temp is not None and return_temp >= ret_min:
            return 2

        eff_supply: float | None = None
        if flow_temp is not None and (pump_running or (return_temp is not None and flow_temp > (return_temp + 2.0))):
            eff_supply = float(flow_temp)
        elif buffer_temp is not None:
            has_flow_cfg = bool(self.cfg.get(CONF_FLOW_TEMP))
            eff_supply = float(buffer_temp) - self._effective_hx_drop(has_flow_cfg)

        dt_scale = self._outdoor_dt_scale(outdoor_delta_t)

        if (
            self._eco_learned_samples >= 3
            and eff_supply is not None
            and return_temp is not None
        ):
            denom = max(5.0, eff_supply - ret_min)
            numer = max(0.0, ret_min - return_temp)
            ratio = numer / denom
            est = (self._eco_k_factor * ratio * dt_scale * self._eco_error_corr) + 1.5
            return int(round(max(3.0, min(45.0, est))))

        if eff_supply is not None and return_temp is not None and return_temp < ret_min:
            denom = max(5.0, eff_supply - ret_min)
            numer = max(0.0, ret_min - return_temp)
            est = (12.0 * (numer / denom) * dt_scale) + 2.0
            blended = (manual_preheat_min + est) / 2.0
            return int(round(max(3.0, min(45.0, blended))))
        return max(3, min(45, manual_preheat_min))

    def _can_trigger_pump(self, dev_id: str) -> bool:
        """Returns True if this hydronic emitter is allowed to wake pumps, sources, preheat, or priming."""
        return bool(self.schedule.get_device_config(dev_id).get("can_trigger_pump", True))

    def _find_upcoming_hydronic_need(
        self,
        fancoils: list[str],
        slots: dict[str, dict[str, Any]],
        frost_info: dict[str, dict[str, Any]],
        now_local: datetime,
        now_ts: float,
    ) -> tuple[int | None, str | None]:
        """Looks ahead 1..60 min for (1) next-hour schedule starts/rises AND (2) ON-but-resting primary rooms projected to cross turn-on threshold."""
        if not fancoils:
            return None, None
        mins_until_next_hour = max(1, 60 - now_local.minute)
        next_hour_dt = (now_local.replace(minute=0, second=0, microsecond=0) + timedelta(hours=1))

        best_min: int | None = None
        best_label: str | None = None

        for fc in fancoils:
            if not self._can_trigger_pump(fc):
                continue
            if self._window_paused.get(fc, False):
                continue
            ov, _ = self._get_effective_override(fc, now_ts)
            if ov is not None and ov["mode"] == "off":
                continue

            cur_slot = slots[fc]
            nxt_slot = self.schedule.resolve_device_slot(fc, next_hour_dt)
            r_t = self._get_fancoil_temp_for_eco(fc, frost_info)
            room = self.schedule.get_room_for_device(fc)
            label = room["name"] if room else self._friendly_name(fc)

            # 1. Next-hour schedule turn-on or setpoint rise
            if nxt_slot["on"]:
                is_turn_on = (not cur_slot["on"]) and nxt_slot["on"]
                is_temp_rise = nxt_slot["temp"] > cur_slot["temp"]
                room_needs_next = (r_t is None) or (r_t < (nxt_slot["temp"] + 0.2))
                if (is_turn_on or is_temp_rise) and room_needs_next:
                    if best_min is None or mins_until_next_hour < best_min:
                        best_min = mins_until_next_hour
                        best_label = label

            # 2. Two-stage early pre-circulation for ON-but-resting primary rooms cooling toward threshold
            if cur_slot["on"] and r_t is not None and room is not None:
                sm = self._room_smart_status.get(room["id"], {})
                eff_cool = float(sm.get("cool_rate", 0.0) or 0.0)
                cool_samples = int(sm.get("cool_samples", 0) or 0)
                if cool_samples >= 2 and eff_cool >= 0.08:
                    hyst = float(self.schedule.get_device_config(fc).get("hysteresis", 0.3) or 0.3)
                    turn_on_t = float(cur_slot["temp"]) - hyst
                    margin = r_t - turn_on_t
                    if 0.01 <= margin <= 0.40:
                        proj_min = int(round((margin / eff_cool) * 60.0))
                        if 1 <= proj_min <= 45 and (best_min is None or proj_min < best_min):
                            best_min = proj_min
                            best_label = label

        return best_min, best_label

    def _update_eco_warmup_learning(
        self,
        pump_is_on: bool,
        buffer_temp: float | None,
        return_temp: float | None,
        buf_min: float,
        ret_min: float,
        now_ts: float,
        open_circuits_count: int | None = None,
        flow_temp: float | None = None,
        outdoor_delta_t: float | None = None,
        viable: bool = True,
        predicted_min: int | None = None,
    ) -> None:
        """Continuously measures valid cold-pipe warm-ups into a 72h ΔT-normalized rolling window."""
        if buffer_temp is None or return_temp is None:
            return

        sess = self._eco_warmup_session
        min_stable_buf = buf_min + 3.0
        if not pump_is_on or (not viable) or self._buffer_depletion_latched or buffer_temp < min_stable_buf:
            if sess is not None:
                self._eco_warmup_session = None
            return

        # Require at least 2.5 °C initial cooling below ret_min so small ΔT starts cannot blow up k
        if sess is None:
            if return_temp <= (ret_min - 2.5):
                has_flow_cfg = bool(self.cfg.get(CONF_FLOW_TEMP))
                init_src = (
                    float(flow_temp)
                    if (flow_temp is not None and flow_temp > (return_temp + 3.0))
                    else (float(buffer_temp) - self._effective_hx_drop(has_flow_cfg))
                )
                self._eco_warmup_session = {
                    "ts": now_ts,
                    "start_ret": float(return_temp),
                    "start_buf": float(buffer_temp),
                    "ret_min": float(ret_min),
                    "open_circuits": open_circuits_count,
                    "predicted_min": float(predicted_min) if predicted_min is not None else float(self._eco_calculated_preheat_min),
                    "outdoor_delta_t": float(outdoor_delta_t) if outdoor_delta_t is not None else None,
                    "src_sum": init_src,
                    "src_cnt": 1,
                }
            return

        if open_circuits_count is not None and sess.get("open_circuits") is not None and open_circuits_count != sess.get("open_circuits"):
            self._eco_warmup_session = None
            return

        elapsed_min = (now_ts - float(sess["ts"])) / 60.0
        if elapsed_min > 60.0:
            self._eco_warmup_session = None
            return

        has_flow_cfg = bool(self.cfg.get(CONF_FLOW_TEMP))
        cur_src = (
            float(flow_temp)
            if (flow_temp is not None and flow_temp > (float(sess["start_ret"]) + 3.0))
            else (float(buffer_temp) - self._effective_hx_drop(has_flow_cfg))
        )
        sess["src_sum"] = float(sess.get("src_sum", cur_src)) + cur_src
        sess["src_cnt"] = int(sess.get("src_cnt", 0)) + 1

        if return_temp >= float(sess["ret_min"]):
            eff_min = max(1.0, elapsed_min)
            avg_src = float(sess["src_sum"]) / max(1, int(sess["src_cnt"]))
            denom = max(5.0, avg_src - float(sess["ret_min"]))
            numer = max(2.5, float(sess["ret_min"]) - float(sess["start_ret"]))
            ratio = numer / denom
            odt = sess.get("outdoor_delta_t")
            dt_scale = self._outdoor_dt_scale(odt)
            norm_k = max(2.0, min(45.0, eff_min / max(0.15, ratio * dt_scale)))
            pred = float(sess.get("predicted_min") or 0.0)
            err_ratio = max(0.5, min(2.0, eff_min / pred)) if pred >= 2.0 else None

            self._eco_warmup_samples.append({
                "ts": round(now_ts, 0),
                "actual_min": round(eff_min, 1),
                "predicted_min": round(pred, 1) if pred > 0 else None,
                "start_ret": round(float(sess["start_ret"]), 1),
                "target_ret": round(float(sess["ret_min"]), 1),
                "avg_source_temp": round(avg_src, 1),
                "outdoor_delta_t": round(float(odt), 1) if odt is not None else None,
                "open_circuits": open_circuits_count,
                "norm_k": round(norm_k, 2),
                "err_ratio": round(err_ratio, 3) if err_ratio is not None else None,
            })
            self._recompute_eco_adaptive_k(now_ts, open_circuits_count=open_circuits_count)
            self._eco_last_warmup_min = round(eff_min, 1)
            self._eco_warmup_session = None
            self._log_decision("pump_eco_learned", {
                "min": self._eco_last_warmup_min,
                "k": round(self._eco_k_factor, 1),
                "samples": self._eco_learned_samples,
            })

    def clear_away_for_today(self) -> None:
        today_str = dt_util.now().date().isoformat()
        self._away_active = False
        self._away_applied_at = None
        self._away_suppressed_date = today_str
        for ac in self.cfg.get(CONF_ACS, []):
            self._last_applied_key.pop(ac, None)

    def set_room_manual_override(
        self,
        room_id: str,
        mode: str,
        temp: float | None,
        source: str = "room",
    ) -> None:
        """Sets a room-level manual override for configured manual_override_minutes (default 120m)."""
        mins = max(1, int(self.cfg.get(CONF_MANUAL_OVERRIDE_MIN, DEFAULT_MANUAL_OVERRIDE_MIN) or DEFAULT_MANUAL_OVERRIDE_MIN))
        now_ts = time.time()
        clamped_temp = min(30.0, max(16.0, round(float(temp) * 2) / 2)) if temp is not None else None
        room = self.schedule.get_room(room_id)
        self._room_overrides[room_id] = {
            "until": now_ts + (mins * 60.0),
            "mode": mode,
            "temp": clamped_temp,
            "set_at": now_ts,
            "source": source,
        }
        if room:
            for dev_id in room.get("devices", []):
                self._manual_overrides.pop(dev_id, None)
                self._last_applied_key.pop(dev_id, None)
            self._log_decision("room_override_set", {
                "room": room["name"],
                "temp": f"{clamped_temp}°C" if clamped_temp is not None else mode,
                "min": mins,
            })
        ac_away_target = float(self.cfg.get(CONF_AC_AWAY_TARGET, DEFAULT_AC_AWAY_TARGET))
        if self._away_active and mode == "heat" and clamped_temp is not None and clamped_temp > (ac_away_target + 0.5):
            self.clear_away_for_today()

    def set_device_manual_override(
        self,
        entity_id: str,
        mode: str,
        temp: float | None,
        source: str = "dashboard_card",
        stage_watts: int | None = None,
    ) -> None:
        """Sets a device-level manual override for configured manual_override_minutes."""
        mins = max(1, int(self.cfg.get(CONF_MANUAL_OVERRIDE_MIN, DEFAULT_MANUAL_OVERRIDE_MIN) or DEFAULT_MANUAL_OVERRIDE_MIN))
        now_ts = time.time()
        clamped_temp = min(30.0, max(16.0, round(float(temp) * 2) / 2)) if temp is not None else None
        ov_entry: dict[str, Any] = {
            "until": now_ts + (mins * 60.0),
            "mode": mode,
            "temp": clamped_temp,
            "set_at": now_ts,
            "source": source,
        }
        if stage_watts is not None and int(stage_watts) >= 50:
            ov_entry["stage_watts"] = int(stage_watts)
        self._manual_overrides[entity_id] = ov_entry
        self._last_applied_key.pop(entity_id, None)
        self._log_decision("device_override_set", {
            "entity": entity_id,
            "temp": f"{clamped_temp}°C" if clamped_temp is not None else mode,
            "min": mins,
        })
        ac_away_target = float(self.cfg.get(CONF_AC_AWAY_TARGET, DEFAULT_AC_AWAY_TARGET))
        if self._away_active and mode == "heat" and clamped_temp is not None and clamped_temp > (ac_away_target + 0.5):
            self.clear_away_for_today()

    def clear_manual_override(self, entity_id: str | None = None, room_id: str | None = None) -> None:
        if room_id:
            self._room_overrides.pop(room_id, None)
            room = self.schedule.get_room(room_id)
            if room:
                for dev_id in room.get("devices", []):
                    self._manual_overrides.pop(dev_id, None)
                    self._last_applied_key.pop(dev_id, None)
                self._log_decision("override_cleared", {"target": room["name"]})
        elif entity_id:
            self._manual_overrides.pop(entity_id, None)
            self._last_applied_key.pop(entity_id, None)
            room = self.schedule.get_room_for_device(entity_id)
            if room and room["id"] in self._room_overrides:
                self._room_overrides.pop(room["id"], None)
                for dev_id in room.get("devices", []):
                    self._last_applied_key.pop(dev_id, None)
            self._log_decision("override_cleared", {"target": entity_id})
        else:
            self._manual_overrides.clear()
            self._room_overrides.clear()
            self._last_applied_key.clear()
            self._log_decision("override_cleared", {"target": "ALL"})

    def reset_applied_keys(self) -> None:
        self._last_applied_key.clear()

    # ------------------------------------------------------------------
    # Sensor Readers
    # ------------------------------------------------------------------
    def _get_float(self, entity_id: str | None) -> float | None:
        if not entity_id:
            return None
        state = self.hass.states.get(entity_id)
        if not state or state.state in ("unknown", "unavailable", "none", ""):
            return None
        try:
            return float(state.state)
        except ValueError:
            return None

    def _read_weather_temp(self, entity_id: str) -> float | None:
        state = self.hass.states.get(entity_id)
        if not state or state.state in ("unknown", "unavailable", "none", ""):
            return None
        val = state.attributes.get("temperature")
        if val is None:
            return None
        try:
            return float(val)
        except (TypeError, ValueError):
            return None

    def _get_outdoor_temp(self) -> tuple[float | None, str | None]:
        configured = self.cfg.get(CONF_OUTDOOR_TEMP)
        if configured:
            if configured.startswith("weather."):
                val = self._read_weather_temp(configured)
                if val is not None:
                    return val, configured
            else:
                val = self._get_float(configured)
                if val is not None:
                    return val, configured
                val = self._read_weather_temp(configured)
                if val is not None:
                    return val, configured

        val = self._read_weather_temp(DEFAULT_WEATHER_FALLBACK)
        if val is not None:
            return val, DEFAULT_WEATHER_FALLBACK

        for st in self.hass.states.async_all("weather"):
            val = self._read_weather_temp(st.entity_id)
            if val is not None:
                return val, st.entity_id

        return None, None

    def _get_indoor_temp(self, frost_info: dict[str, dict[str, Any]]) -> float | None:
        val = self._get_float(self.cfg.get(CONF_INDOOR_TEMP))
        if val is not None:
            return val
        room_vals = [
            info["temp"]
            for info in frost_info.values()
            if info.get("temp") is not None
        ]
        if room_vals:
            return round(sum(room_vals) / len(room_vals), 1)
        return None

    def _is_someone_home(self) -> bool | None:
        ent = self.cfg.get(CONF_PRESENCE_ENTITY)
        if not ent:
            return None
        state = self.hass.states.get(ent)
        if not state or state.state in ("unknown", "unavailable"):
            return None
        s = state.state.lower()
        if s in ("home", "on", "true"):
            return True
        if s in ("not_home", "away", "off", "false"):
            return False
        try:
            return int(float(s)) > 0
        except ValueError:
            return None

    def _is_climate_in_cooling(self, entity_id: str) -> bool:
        state = self.hass.states.get(entity_id)
        return state is not None and state.state in COOLING_MODES

    # ------------------------------------------------------------------
    # Offset & Dynamic Calibration
    # ------------------------------------------------------------------
    def _get_device_total_offset(self, entity_id: str) -> tuple[float, float, float]:
        """Returns (static_offset, dynamic_offset, total_offset)."""
        static_off = float(self.schedule.get_device_config(entity_id).get("temp_offset", 0.0) or 0.0)
        dyn_off = float(self._dynamic_offsets.get(entity_id, 0.0)) if self.cfg.get(CONF_DYNAMIC_AC_CALIBRATION) else 0.0
        return static_off, dyn_off, round((static_off + dyn_off) * 2) / 2

    def _to_device_setpoint(self, entity_id: str, room_target: float | None) -> float | None:
        if room_target is None:
            return None
        _, _, total_off = self._get_device_total_offset(entity_id)
        sp = round((room_target + total_off) * 2) / 2
        if entity_id in self.schedule.acs:
            sp = max(16.0, sp)
        return sp

    def _to_room_target(self, entity_id: str, device_setpoint: float | None) -> float | None:
        if device_setpoint is None:
            return None
        _, _, total_off = self._get_device_total_offset(entity_id)
        return round((device_setpoint - total_off) * 2) / 2

    def reset_dynamic_calibration(self) -> None:
        """Clears all learned dynamic AC calibration offsets immediately."""
        had_any = any(abs(v) >= 0.05 for v in self._dynamic_offsets.values())
        for ac in list(self._dynamic_offsets.keys()):
            self._last_applied_key.pop(ac, None)
        self._dynamic_offsets.clear()
        self._dynamic_calib_ts.clear()
        if had_any:
            self._log_decision("dynamic_calib_reset")

    def _update_dynamic_ac_calibration(
        self,
        acs: list[str],
        desired_room_targets: dict[str, float],
        frost_info: dict[str, dict[str, Any]],
        now: float,
        boost_active: bool = False,
        now_ts: float | None = None,
    ) -> None:
        if not self.cfg.get(CONF_DYNAMIC_AC_CALIBRATION, False):
            if self._dynamic_offsets:
                for ac in list(self._dynamic_offsets.keys()):
                    self._last_applied_key.pop(ac, None)
                self._dynamic_offsets.clear()
            self._dynamic_calib_ts.clear()
            return

        calib_mode = self.cfg.get(CONF_DYNAMIC_AC_CALIB_MODE, DEFAULT_DYNAMIC_AC_CALIB_MODE)
        try:
            interval_min = float(self.cfg.get(CONF_DYNAMIC_AC_CALIB_INTERVAL_MIN, DEFAULT_DYNAMIC_AC_CALIB_INTERVAL_MIN))
        except (TypeError, ValueError):
            interval_min = float(DEFAULT_DYNAMIC_AC_CALIB_INTERVAL_MIN)
        interval_sec = max(60.0, min(3600.0, interval_min * 60.0))

        for ac in acs:
            ac_room = self.schedule.get_room_for_device(ac)
            ac_in_boost = bool(
                boost_active
                or (
                    ac_room is not None
                    and now_ts is not None
                    and self.get_room_boost(ac_room["id"], now_ts) is not None
                )
            )
            if ac_in_boost:
                # Pause dynamic calibration during global or room Boost so temporary
                # Boost setpoint jumps never wind up persistent AC offsets
                self._dynamic_calib_ts.pop(ac, None)
                continue
            st = self.hass.states.get(ac)
            if not st or st.state != "heat":
                # Reset sampling timer whenever AC is not actively heating
                self._dynamic_calib_ts.pop(ac, None)
                if calib_mode == CALIB_MODE_RESET_ON_START:
                    prev = self._dynamic_offsets.pop(ac, 0.0)
                    if abs(prev) >= 0.05:
                        self._last_applied_key.pop(ac, None)
                continue
            room_temp = frost_info.get(ac, {}).get("temp")
            desired_room = desired_room_targets.get(ac)
            if room_temp is None or desired_room is None:
                continue
            beta_on = bool(self.cfg.get(CONF_DC_INVERTER_BETA_ENABLED, DEFAULT_DC_INVERTER_BETA_ENABLED))
            opt_proactive = bool(beta_on and self.cfg.get(CONF_DC_INVERTER_OPT_PROACTIVE_OFFSET, DEFAULT_DC_INVERTER_OPT_PROACTIVE_OFFSET))
            opt_defrost_g = bool(beta_on and self.cfg.get(CONF_DC_INVERTER_OPT_DEFROST_GUARD, DEFAULT_DC_INVERTER_OPT_DEFROST_GUARD))
            b_est = self._dc_beta_last_estimates.get(ac) if beta_on else None
            if opt_defrost_g and b_est and b_est.get("defrosting"):
                continue

            cur_dyn = self._dynamic_offsets.get(ac, 0.0)
            diff = room_temp - desired_room

            if opt_proactive and b_est and b_est.get("confidence") not in ("calibrating", "low"):
                last_p = self._dc_beta_proactive_ts.get(ac, 0.0)
                # v2.5.1: slowed to 11 min (660 s, within 10-12 min target) + steady-load & no-spike check
                net_stable = (
                    not bool(b_est.get("spike_guarded"))
                    and (
                        len(self._dc_beta_recent_net) < 3
                        or (max(self._dc_beta_recent_net[-3:]) - min(self._dc_beta_recent_net[-3:])) <= 120.0
                    )
                )
                if (now - last_p) >= 660.0 and net_stable:
                    b_state = b_est.get("state")
                    b_pct = int(b_est.get("raw_modulation_pct") or 0)
                    sb_since = self._dc_beta_standby_since.get(ac)
                    sb_dur = (now - sb_since) if sb_since is not None else 0.0
                    h_since = self._dc_beta_heat_since.get(ac)
                    h_dur = (now - h_since) if h_since is not None else 0.0
                    pro_dyn = cur_dyn
                    if diff <= -0.45 and b_state == "standby" and sb_dur >= 600.0:
                        pro_dyn = min(3.0, round((cur_dyn + 0.5) * 2) / 2)
                    elif diff >= 0.45 and b_state == "heating" and b_pct >= 45 and h_dur >= 600.0:
                        pro_dyn = max(-3.0, round((cur_dyn - 0.5) * 2) / 2)
                        est_w = float(b_est.get("raw_estimated_watts") or 250.0)
                        self._dc_beta_pending_saved_kwh[ac] = self._dc_beta_pending_saved_kwh.get(ac, 0.0) + (est_w * 0.25 / 1000.0) * 0.35
                    if pro_dyn != cur_dyn:
                        self._dc_beta_proactive_ts[ac] = now
                        self._dynamic_calib_ts[ac] = now
                        self._dynamic_offsets[ac] = pro_dyn
                        self._last_applied_key.pop(ac, None)
                        self._dc_beta_pending_offset_adj[ac] = self._dc_beta_pending_offset_adj.get(ac, 0) + 1
                        self._log_decision("dynamic_calib_adjusted", {"entity": ac, "offset": pro_dyn, "proactive_beta": True})
                        continue

            last_t = self._dynamic_calib_ts.get(ac)
            if last_t is None:
                self._dynamic_calib_ts[ac] = now
                continue
            if (now - last_t) < interval_sec:
                continue
            self._dynamic_calib_ts[ac] = now
            new_dyn = cur_dyn
            if diff > 0.6:
                new_dyn = max(-3.0, round((cur_dyn - 0.5) * 2) / 2)
            elif diff < -0.6:
                new_dyn = min(3.0, round((cur_dyn + 0.5) * 2) / 2)
            if new_dyn != cur_dyn:
                self._dynamic_offsets[ac] = new_dyn
                self._last_applied_key.pop(ac, None)
                self._log_decision("dynamic_calib_adjusted", {"entity": ac, "offset": new_dyn})

    # ------------------------------------------------------------------
    # Night / Quiet Fan Profile
    # ------------------------------------------------------------------
    def _update_buffer_trend(self, buffer_temp: float | None, now_mono: float, buffer_delta_t: float, away_delta_t: float) -> tuple[str, float]:
        """Continuously classifies buffer as rising / stagnating / cooling using a rolling ~15-min window."""
        if buffer_temp is None:
            self._buffer_trend = TREND_STAGNATING
            self._buffer_rate_c_per_h = 0.0
            return self._buffer_trend, self._buffer_rate_c_per_h

        self._buffer_history.append((now_mono, buffer_temp))
        # Prune samples older than 15 minutes
        while len(self._buffer_history) > 2 and (now_mono - self._buffer_history[0][0]) > 900.0:
            self._buffer_history.popleft()

        oldest_t, oldest_temp = self._buffer_history[0]
        dt_sec = now_mono - oldest_t
        if dt_sec < 120.0:
            if buffer_delta_t >= away_delta_t:
                self._buffer_trend = TREND_RISING
            return self._buffer_trend, self._buffer_rate_c_per_h

        delta_w = buffer_temp - oldest_temp
        rate = round(delta_w / (dt_sec / 3600.0), 2)
        self._buffer_rate_c_per_h = rate

        if (rate >= 1.0 and delta_w >= 0.2) or buffer_delta_t >= away_delta_t:
            self._buffer_trend = TREND_RISING
        elif rate <= -0.8 and delta_w <= -0.2:
            self._buffer_trend = TREND_COOLING
        else:
            self._buffer_trend = TREND_STAGNATING

        return self._buffer_trend, self._buffer_rate_c_per_h

    @staticmethod
    def _is_hour_in_window(hour: int, start_h: int, end_h: int) -> bool:
        if start_h == end_h:
            return True
        if start_h < end_h:
            return start_h <= hour < end_h
        return hour >= start_h or hour < end_h

    def _is_night_fan_window(self, now_local) -> bool:
        start_h = int(self.cfg.get(CONF_NIGHT_FAN_START_HOUR, DEFAULT_NIGHT_FAN_START_HOUR))
        end_h = int(self.cfg.get(CONF_NIGHT_FAN_END_HOUR, DEFAULT_NIGHT_FAN_END_HOUR))
        h = now_local.hour
        if start_h == end_h:
            return False
        if start_h < end_h:
            return start_h <= h < end_h
        return h >= start_h or h < end_h

    def _pick_supported_fan_mode(self, available: list[str], desired: str) -> str | None:
        if not available:
            return None
        lower_map = {str(m).lower(): str(m) for m in available}
        d_low = str(desired or "").lower()
        if d_low in lower_map:
            return lower_map[d_low]
        for syn in FAN_SYNONYMS.get(d_low, []):
            if syn in lower_map:
                return lower_map[syn]
        return None

    async def _apply_ac_fan_mode(self, ac: str, now_local) -> None:
        if not self.cfg.get(CONF_NIGHT_FAN_ENABLED, False):
            return
        st = self.hass.states.get(ac)
        if not st or st.state not in ("heat", "cool"):
            return
        available = st.attributes.get("fan_modes")
        if not isinstance(available, list) or not available:
            return
        is_night = self._is_night_fan_window(now_local)
        desired = (
            self.cfg.get(CONF_NIGHT_FAN_MODE, DEFAULT_NIGHT_FAN_MODE)
            if is_night
            else self.cfg.get(CONF_DAY_FAN_MODE, DEFAULT_DAY_FAN_MODE)
        )
        matched = self._pick_supported_fan_mode(available, desired)
        if not matched:
            return
        cur_fan = st.attributes.get("fan_mode")
        # Never send speculative set_fan_mode before the AC integration reports its live fan_mode after restart
        if cur_fan is None or str(cur_fan).strip().lower() in ("", "none", "unknown", "unavailable"):
            return
        cur_low = str(cur_fan).strip().lower()
        desired_low = str(desired or "").strip().lower()
        equiv = {matched.lower(), desired_low} | {s.lower() for s in FAN_SYNONYMS.get(desired_low, [])}
        if cur_low in equiv:
            self._last_fan_mode[ac] = matched
            return
        if self._last_fan_mode.get(ac) == matched:
            return
        self._last_fan_mode[ac] = matched
        if self.dry_run:
            self._dry_run_actions.append(f"climate.set_fan_mode({ac} -> {matched})")
            return
        await self.hass.services.async_call(
            "climate", "set_fan_mode", {"entity_id": ac, "fan_mode": matched}
        )
        self._log_decision("fan_mode_set", {"entity": ac, "fan": matched})

    # ------------------------------------------------------------------
    # Actuators (all respect Dry-Run mode!)
    # ------------------------------------------------------------------
    async def _set_switch(self, entity_id: str | None, turn_on: bool) -> None:
        if not entity_id:
            return
        state = self.hass.states.get(entity_id)
        if not state:
            return
        is_on = state.state == "on"
        if turn_on and not is_on:
            if self.dry_run:
                self._dry_run_actions.append(f"turn_on({entity_id})")
                return
            await self.hass.services.async_call("homeassistant", "turn_on", {"entity_id": entity_id})
        elif not turn_on and is_on:
            if self.dry_run:
                self._dry_run_actions.append(f"turn_off({entity_id})")
                return
            await self.hass.services.async_call("homeassistant", "turn_off", {"entity_id": entity_id})

    def _is_circuit_entity_on(self, entity_id: str | None) -> bool | None:
        if not entity_id:
            return None
        state = self.hass.states.get(entity_id)
        if not state or state.state in ("unknown", "unavailable"):
            return None
        domain = entity_id.split(".", 1)[0]
        if domain in ("valve", "cover"):
            return state.state in ("open", "opening")
        if domain in ("number", "input_number"):
            try:
                min_v = float(state.attributes.get("min", 0.0))
                return float(state.state) > min_v
            except (TypeError, ValueError):
                return None
        if domain == "climate":
            return state.state != "off"
        return state.state == "on"

    async def _set_circuit_entity(self, entity_id: str | None, turn_on: bool) -> None:
        if not entity_id:
            return
        state = self.hass.states.get(entity_id)
        if not state:
            return
        domain = entity_id.split(".", 1)[0]
        cur_on = self._is_circuit_entity_on(entity_id)

        if domain == "valve":
            if turn_on and cur_on is not True:
                if self.dry_run:
                    self._dry_run_actions.append(f"valve.open({entity_id})")
                    return
                await self.hass.services.async_call("valve", "open_valve", {"entity_id": entity_id})
            elif not turn_on and cur_on is not False:
                if self.dry_run:
                    self._dry_run_actions.append(f"valve.close({entity_id})")
                    return
                await self.hass.services.async_call("valve", "close_valve", {"entity_id": entity_id})
        elif domain == "cover":
            if turn_on and cur_on is not True:
                if self.dry_run:
                    self._dry_run_actions.append(f"cover.open({entity_id})")
                    return
                await self.hass.services.async_call("cover", "open_cover", {"entity_id": entity_id})
            elif not turn_on and cur_on is not False:
                if self.dry_run:
                    self._dry_run_actions.append(f"cover.close({entity_id})")
                    return
                await self.hass.services.async_call("cover", "close_cover", {"entity_id": entity_id})
        elif domain in ("number", "input_number"):
            min_v = float(state.attributes.get("min", 0.0))
            max_v = float(state.attributes.get("max", 100.0))
            target_v = max_v if turn_on else min_v
            try:
                cur_v = float(state.state)
            except (TypeError, ValueError):
                cur_v = None
            if cur_v is None or abs(cur_v - target_v) >= 0.1:
                if self.dry_run:
                    self._dry_run_actions.append(f"{domain}.set_value({entity_id}={target_v})")
                    return
                await self.hass.services.async_call(
                    domain, "set_value", {"entity_id": entity_id, "value": target_v}
                )
        elif domain == "climate":
            hvac_modes = list(state.attributes.get("hvac_modes") or [])
            max_t = float(state.attributes.get("max_temp", 30.0) or 30.0)
            min_t = float(state.attributes.get("min_temp", 5.0) or 5.0)
            cur_t = state.attributes.get("temperature")
            if turn_on:
                desired_mode = "heat" if ("heat" in hvac_modes or not hvac_modes) else hvac_modes[0]
                if state.state != desired_mode:
                    if self.dry_run:
                        self._dry_run_actions.append(f"climate.set_hvac_mode({entity_id}={desired_mode})")
                    else:
                        await self.hass.services.async_call(
                            "climate", "set_hvac_mode", {"entity_id": entity_id, "hvac_mode": desired_mode}
                        )
                if cur_t is None or abs(float(cur_t) - max_t) >= 0.4:
                    if self.dry_run:
                        self._dry_run_actions.append(f"climate.set_temperature({entity_id}={max_t})")
                    else:
                        await self.hass.services.async_call(
                            "climate", "set_temperature", {"entity_id": entity_id, "temperature": max_t}
                        )
            else:
                supports_off = ("off" in hvac_modes) or (not hvac_modes)
                if supports_off:
                    if state.state != "off":
                        if self.dry_run:
                            self._dry_run_actions.append(f"climate.set_hvac_mode({entity_id}=off)")
                        else:
                            await self.hass.services.async_call(
                                "climate", "set_hvac_mode", {"entity_id": entity_id, "hvac_mode": "off"}
                            )
                else:
                    if cur_t is None or abs(float(cur_t) - min_t) >= 0.4:
                        if self.dry_run:
                            self._dry_run_actions.append(f"climate.set_temperature({entity_id}={min_t})")
                        else:
                            await self.hass.services.async_call(
                                "climate", "set_temperature", {"entity_id": entity_id, "temperature": min_t}
                            )
        else:
            if turn_on and cur_on is not True:
                if self.dry_run:
                    self._dry_run_actions.append(f"turn_on({entity_id})")
                    return
                await self.hass.services.async_call("homeassistant", "turn_on", {"entity_id": entity_id})
            elif not turn_on and cur_on is not False:
                if self.dry_run:
                    self._dry_run_actions.append(f"turn_off({entity_id})")
                    return
                await self.hass.services.async_call("homeassistant", "turn_off", {"entity_id": entity_id})

    @staticmethod
    def _snap_temp_to_device_step(state: Any, desired_temp: float | None) -> tuple[float | None, float]:
        """Snaps desired_temp to the climate entity's supported target_temp_step and returns (snapped, tolerance)."""
        if desired_temp is None:
            return None, 0.15
        raw_step = state.attributes.get("target_temp_step") if state is not None else None
        step = 0.5
        try:
            if raw_step is not None and float(raw_step) > 0:
                step = float(raw_step)
        except (TypeError, ValueError):
            step = 0.5
        if step >= 1.0:
            snapped = round(float(desired_temp) / step) * step
            tol = max(0.25, step * 0.45)
        else:
            snapped = round(float(desired_temp) / step) * step
            tol = max(0.15, step * 0.45)
        # Clamp to device min/max bounds if exposed
        for attr_k, is_min in (("min_temp", True), ("max_temp", False)):
            raw_b = state.attributes.get(attr_k) if state is not None else None
            try:
                if raw_b is not None:
                    bv = float(raw_b)
                    snapped = max(bv, snapped) if is_min else min(bv, snapped)
            except (TypeError, ValueError):
                pass
        return round(snapped, 1), tol

    async def _apply_climate(
        self,
        entity_id: str,
        desired_mode: str,
        desired_temp: float | None,
        command_key: str,
        force: bool = False,
        respect_cooling: bool = True,
    ) -> bool:
        state = self.hass.states.get(entity_id)
        if not state or state.state in ("unavailable", "unknown"):
            # Never fire speculative commands (beeps!) at an AC/thermostat that is still booting or offline
            return False

        if respect_cooling and state.state in COOLING_MODES:
            return False

        # Tuya / fan-heater compatibility: some climate.* heaters only expose ["off", "heat_cool"] or ["off", "auto"]
        if desired_mode == "heat":
            avail_modes = state.attributes.get("hvac_modes") or []
            if avail_modes and "heat" not in avail_modes:
                if "heat_cool" in avail_modes:
                    desired_mode = "heat_cool"
                elif "auto" in avail_modes:
                    desired_mode = "auto"

        prev_key = self._last_applied_key.get(entity_id)
        last_cmd = self._last_commanded.get(entity_id)
        raw_pre_t = state.attributes.get("temperature")
        try:
            pre_temp = float(raw_pre_t) if raw_pre_t is not None else None
        except (TypeError, ValueError):
            pre_temp = None

        snapped_temp, temp_tol = self._snap_temp_to_device_step(state, desired_temp)

        # Idempotent silent state match: if the device is ALREADY in the exact right mode & setpoint
        # (including right after HA restart when _last_applied_key is empty), adopt its live state
        # silently without sending a single redundant command (zero beeps!).
        mode_already_matches = state.state == desired_mode
        temp_already_matches = (
            desired_mode == "off"
            or snapped_temp is None
            or (pre_temp is not None and abs(pre_temp - snapped_temp) < temp_tol)
        )
        if mode_already_matches and temp_already_matches:
            self._last_applied_key[entity_id] = command_key
            if last_cmd is None or not last_cmd.get("ack", True) or not last_cmd.get("temp_ack", True):
                self._last_commanded[entity_id] = {
                    "mode": desired_mode,
                    "temp": snapped_temp if desired_mode != "off" else None,
                    "prev_temp": pre_temp if desired_mode != "off" else None,
                    "ts": time.monotonic(),
                    "ack": True,
                    "temp_ack": True,
                }
            return False

        # During the first 60s after boot or entity reconnection, if the device is ALREADY in desired_mode
        # but hasn't reported its temperature attribute yet (pre_temp is None), wait instead of blind-beeping!
        now_m = time.monotonic()
        if (
            not force
            and mode_already_matches
            and desired_mode != "off"
            and pre_temp is None
            and (
                (now_m - self._started_at_mono) < 60.0
                or (now_m - self._reconnected_at.get(entity_id, -9999.0)) < 30.0
            )
        ):
            return False

        # Self-healing OFF enforcement & unacknowledged mode/temperature command retry:
        # NEVER skip turning OFF a device that is still physically ON (e.g. dropped AUX cloud packet),
        # and retry if a previous mode or temperature command was never acknowledged by device state.
        stuck_on_off_mismatch = desired_mode == "off" and state.state != "off"
        unacked_mode_mismatch = (
            last_cmd is not None
            and not last_cmd.get("ack", True)
            and state.state != desired_mode
        )
        unacked_temp_mismatch = (
            desired_mode != "off"
            and snapped_temp is not None
            and last_cmd is not None
            and not last_cmd.get("temp_ack", True)
            and (pre_temp is None or abs(pre_temp - snapped_temp) >= temp_tol)
        )
        if (
            not force
            and prev_key == command_key
            and not stuck_on_off_mismatch
            and not unacked_mode_mismatch
            and not unacked_temp_mismatch
        ):
            return False

        if self.dry_run:
            t_str = f" {snapped_temp}°C" if snapped_temp is not None and desired_mode != "off" else ""
            self._dry_run_actions.append(f"{entity_id} -> {desired_mode}{t_str}")
            self._last_applied_key[entity_id] = command_key
            return desired_mode != "off" and state.state != desired_mode

        turned_on = False
        if desired_mode == "off":
            if state.state != "off":
                await self.hass.services.async_call(
                    "climate", "set_hvac_mode", {"entity_id": entity_id, "hvac_mode": "off"}
                )
        else:
            if state.state != desired_mode:
                await self.hass.services.async_call(
                    "climate", "set_hvac_mode", {"entity_id": entity_id, "hvac_mode": desired_mode}
                )
                turned_on = True
            if snapped_temp is not None:
                if pre_temp is None or abs(pre_temp - snapped_temp) >= temp_tol:
                    await self.hass.services.async_call(
                        "climate",
                        "set_temperature",
                        {"entity_id": entity_id, "temperature": snapped_temp},
                    )

        post_state = self.hass.states.get(entity_id)
        post_ack = post_state is not None and post_state.state == desired_mode
        if desired_mode == "off" or snapped_temp is None:
            post_temp_ack = True
        else:
            raw_post_t = post_state.attributes.get("temperature") if post_state else None
            try:
                post_t = float(raw_post_t) if raw_post_t is not None else None
            except (TypeError, ValueError):
                post_t = None
            post_temp_ack = post_t is not None and abs(post_t - snapped_temp) < max(0.2, temp_tol)

        self._last_applied_key[entity_id] = command_key
        self._last_commanded[entity_id] = {
            "mode": desired_mode,
            "temp": snapped_temp if desired_mode != "off" else None,
            "prev_temp": pre_temp if desired_mode != "off" else None,
            "ts": time.monotonic(),
            "ack": post_ack,
            "temp_ack": post_temp_ack,
        }
        return turned_on

    def _is_generic_thermostat(self, entity_id: str) -> bool:
        """Detects whether a climate entity is backed by HA's generic_thermostat platform."""
        try:
            from homeassistant.helpers import entity_registry as er
            ent_reg = er.async_get(self.hass)
            if ent_reg is not None:
                reg_entry = ent_reg.async_get(entity_id)
                if reg_entry is not None and getattr(reg_entry, "platform", None) == "generic_thermostat":
                    return True
        except Exception:
            pass
        return False

    def _eval_hysteresis(
        self,
        dev_id: str,
        target_temp: float | None,
        room_temp: float | None,
        mode: str = "heat",
        commit: bool = True,
    ) -> bool:
        """Asymmetric hysteresis for hydronic emitters (fancoil/radiator/underfloor) with a room sensor.

        Inverter split ACs intentionally bypass hysteresis (always returns True).
        Returns True if emitter should run, False if room target is satisfied within the hysteresis band.
        """
        if (
            dev_id not in self.schedule.fancoils
            and dev_id not in self.schedule.direct_electrics
            and dev_id not in self.schedule.gas_convectors
        ):
            if commit:
                self._hysteresis_satisfied[dev_id] = False
            return True

        dev_cfg = self.schedule.get_device_config(dev_id)
        h_on = float(dev_cfg.get("hysteresis_on", 0.0) or 0.0)
        h_off = float(dev_cfg.get("hysteresis_off", 0.0) or 0.0)
        if h_on <= 0.0 and h_off <= 0.0 and self._is_switch_controlled(dev_id):
            h_on = 0.2
            h_off = 0.2
        if (h_on <= 0.0 and h_off <= 0.0) or room_temp is None or target_temp is None:
            if commit:
                self._hysteresis_satisfied[dev_id] = False
            return True

        prev = self._hysteresis_demand.get(dev_id)
        if mode == "cool":
            if room_temp >= (target_temp + h_on):
                demand = True
            elif room_temp <= (target_temp - h_off):
                demand = False
            else:
                demand = prev if prev is not None else (room_temp > target_temp)
        else:
            if room_temp <= (target_temp - h_on):
                demand = True
            elif room_temp >= (target_temp + h_off):
                demand = False
            else:
                demand = prev if prev is not None else (room_temp < target_temp)

        if commit:
            self._hysteresis_demand[dev_id] = demand
            self._hysteresis_satisfied[dev_id] = not demand
        return demand

    async def _sync_wall_thermostat(self, wall_id: str, target_temp: float | None, mode: str) -> None:
        """Keeps an external/mirror thermostat display aligned without bounce-back false overrides."""
        if target_temp is None or self.dry_run:
            return
        st = self.hass.states.get(wall_id)
        if not st or st.state in ("unknown", "unavailable"):
            return

        now_m = time.monotonic()
        cur_t_raw = st.attributes.get("temperature")
        try:
            cur_t = float(cur_t_raw) if cur_t_raw is not None else None
        except (TypeError, ValueError):
            cur_t = None

        last_sent = self._last_wall_sync_sent.get(wall_id)
        # Avoid spamming slow Zigbee thermostats while waiting for ACK of the same target
        if (
            last_sent
            and abs((last_sent.get("temp") or 0.0) - target_temp) < 0.1
            and (now_m - last_sent.get("ts", 0.0)) < 35.0
        ):
            return

        if cur_t is None or abs(cur_t - target_temp) >= 0.1:
            await self.hass.services.async_call(
                "climate", "set_temperature", {"entity_id": wall_id, "temperature": target_temp}
            )
            self._last_wall_sync_sent[wall_id] = {
                "mode": mode,
                "temp": target_temp,
                "ts": time.monotonic(),
            }
            self._last_wall_synced[wall_id] = {
                "mode": st.state,
                "temp": target_temp,
                "ts": time.monotonic(),
            }

    async def _sync_all_mirror_thermostats(
        self,
        all_devices: list[str],
        slots: dict[str, dict[str, Any]],
        room_active_targets: dict[str, float],
        room_active_sources: dict[str, list[str]],
        device_active_targets: dict[str, float],
        device_active_modes: dict[str, str],
        now_ts: float,
    ) -> None:
        """Syncs both Hybrid (follow_active) room mirror thermostats and Per-Device mirror thermostats without ping-pong."""
        hybrid_room_ids: set[str] = set()
        synced_mirrors: set[str] = set()

        # 1) Hybrid active-source-following room thermostats
        for room in self.schedule.get_rooms():
            if room.get("mirror_mode") != "follow_active":
                continue
            rid = room["id"]
            hybrid_room_ids.add(rid)
            h_mirrors = list(room.get("hybrid_mirror_thermostats") or [])
            if not h_mirrors:
                continue

            rov = self._room_overrides.get(rid)
            active_srcs = room_active_sources.get(rid, [])
            sync_temp: float | None = None
            sync_mode = "off"

            if rov and now_ts < rov["until"]:
                sync_temp = rov["temp"]
                sync_mode = rov["mode"]
            elif active_srcs:
                primary_dev = active_srcs[0]
                sync_temp = device_active_targets.get(primary_dev, room_active_targets.get(rid))
                sync_mode = device_active_modes.get(primary_dev, "cool" if self._is_cooling_mode_now() else "heat")
            elif rid in room_active_targets:
                # E.g. hydronic emitter satisfied by hysteresis
                sync_temp = room_active_targets[rid]
                sync_mode = "off"
            else:
                # Standby: mirror first scheduled-ON emitter (or first emitter in room)
                r_devs = room.get("devices", [])
                for d in r_devs:
                    if d in slots and slots[d].get("on"):
                        sync_temp = slots[d]["temp"]
                        break
                if sync_temp is None:
                    for d in r_devs:
                        if d in slots:
                            sync_temp = slots[d]["temp"]
                            break
                sync_mode = "off"

            for wt_id in h_mirrors:
                if wt_id in synced_mirrors:
                    continue
                synced_mirrors.add(wt_id)
                await self._sync_wall_thermostat(wt_id, sync_temp, sync_mode)

        # 2) Per-device mirror thermostats (skipped for rooms in follow_active mode and already-synced mirrors)
        for dev_id in all_devices:
            room = self.schedule.get_room_for_device(dev_id)
            if room and room["id"] in hybrid_room_ids:
                continue
            mirrors = self.schedule.get_device_mirror_thermostats(dev_id)
            if not mirrors:
                continue
            ov, _ = self._get_effective_override(dev_id, now_ts)
            sync_temp = (
                ov["temp"]
                if (ov and ov["temp"] is not None)
                else device_active_targets.get(dev_id, slots[dev_id]["temp"])
            )
            sync_mode = ov["mode"] if ov else device_active_modes.get(dev_id, "off")
            for wt_id in mirrors:
                if wt_id in synced_mirrors:
                    continue
                synced_mirrors.add(wt_id)
                await self._sync_wall_thermostat(wt_id, sync_temp, sync_mode)

    # ------------------------------------------------------------------
    # Manual Override Detection (Startup Grace, Reconnect Guard, Child Lock & Bounds)
    # ------------------------------------------------------------------
    def _get_effective_override(self, entity_id: str, now_ts: float) -> tuple[dict[str, Any] | None, str | None]:
        """Returns (override_dict, room_id_if_room_override). Device-specific override wins over room override."""
        ov = self._manual_overrides.get(entity_id)
        if ov:
            if now_ts >= ov["until"]:
                self._manual_overrides.pop(entity_id, None)
                self._last_applied_key.pop(entity_id, None)
            else:
                return ov, None
        room = self.schedule.get_room_for_device(entity_id)
        if room:
            rov = self._room_overrides.get(room["id"])
            if rov:
                if now_ts >= rov["until"]:
                    self._room_overrides.pop(room["id"], None)
                    for d in room.get("devices", []):
                        self._last_applied_key.pop(d, None)
                else:
                    return rov, room["id"]
        return None, None

    def _detect_manual_overrides(
        self,
        all_devices: list[str],
        acs: list[str],
        ac_away_target: float,
        now: float,
        now_ts: float,
        override_sec: float,
    ) -> None:
        """Detects genuine manual edits while ignoring restart/reconnect glitches, child-locked walls & out-of-range tweaks."""
        # Expire elapsed overrides
        for dev_id in list(self._manual_overrides.keys()):
            if now_ts >= self._manual_overrides[dev_id]["until"]:
                self._manual_overrides.pop(dev_id, None)
                self._last_applied_key.pop(dev_id, None)
        for rid in list(self._room_overrides.keys()):
            if now_ts >= self._room_overrides[rid]["until"]:
                room = self.schedule.get_room(rid)
                self._room_overrides.pop(rid, None)
                if room:
                    for d in room.get("devices", []):
                        self._last_applied_key.pop(d, None)

        if override_sec <= 0:
            self._manual_overrides.clear()
            self._room_overrides.clear()
            return

        startup_grace = max(0.0, float(self.cfg.get(CONF_STARTUP_GRACE_SEC, DEFAULT_STARTUP_GRACE_SEC)))
        in_startup_grace = (now - self._started_at_mono) < startup_grace
        ov_min_temp = float(self.cfg.get(CONF_OVERRIDE_MIN_TEMP, DEFAULT_OVERRIDE_MIN_TEMP))
        ov_max_temp = float(self.cfg.get(CONF_OVERRIDE_MAX_TEMP, DEFAULT_OVERRIDE_MAX_TEMP))

        # 1A) Check HYBRID active-source-following room mirror thermostats (follow_active mode)
        hybrid_room_ids: set[str] = set()
        hybrid_mirror_ids: set[str] = set()
        for room in self.schedule.get_rooms():
            if room.get("mirror_mode") != "follow_active":
                continue
            rid = room["id"]
            hybrid_room_ids.add(rid)
            display_only = bool(room.get("wall_display_only", False))
            for wt_id in room.get("hybrid_mirror_thermostats", []):
                hybrid_mirror_ids.add(wt_id)
                st = self.hass.states.get(wt_id)
                if not st or st.state in ("unknown", "unavailable"):
                    self._unavailable_entities.add(wt_id)
                    self._last_wall_observed.pop(wt_id, None)
                    continue

                raw_t = st.attributes.get("temperature")
                try:
                    cur_temp = float(raw_t) if raw_t is not None else None
                except (TypeError, ValueError):
                    cur_temp = None
                cur_mode = st.state

                if wt_id in self._unavailable_entities:
                    self._unavailable_entities.discard(wt_id)
                    self._reconnected_at[wt_id] = now
                    self._last_wall_observed[wt_id] = {"mode": cur_mode, "temp": cur_temp, "ts": now}
                    continue

                last_obs = self._last_wall_observed.get(wt_id)
                if last_obs is None:
                    self._last_wall_observed[wt_id] = {"mode": cur_mode, "temp": cur_temp, "ts": now}
                    continue

                if in_startup_grace or (now - self._reconnected_at.get(wt_id, -9999.0)) < 60.0 or display_only:
                    self._last_wall_observed[wt_id] = {"mode": cur_mode, "temp": cur_temp, "ts": now}
                    continue

                last_sent = self._last_wall_sync_sent.get(wt_id)
                if last_sent is not None:
                    if (now - last_sent["ts"]) < 45.0:
                        self._last_wall_observed[wt_id] = {"mode": cur_mode, "temp": cur_temp, "ts": now}
                        continue
                    if (
                        cur_temp is not None
                        and last_sent.get("temp") is not None
                        and abs(cur_temp - last_sent["temp"]) < 0.2
                        and cur_mode == last_obs.get("mode")
                    ):
                        self._last_wall_observed[wt_id] = {"mode": cur_mode, "temp": cur_temp, "ts": now}
                        continue

                temp_changed = (
                    cur_temp is not None
                    and last_obs.get("temp") is not None
                    and abs(cur_temp - last_obs["temp"]) >= 0.4
                )
                mode_changed = cur_mode in ("heat", "cool", "off") and cur_mode != last_obs.get("mode")

                self._last_wall_observed[wt_id] = {"mode": cur_mode, "temp": cur_temp, "ts": now}

                if temp_changed or mode_changed:
                    if cur_mode == "off":
                        eff_mode = "off"
                    elif cur_mode == "cool" or self._is_cooling_mode_now():
                        eff_mode = "cool"
                    else:
                        eff_mode = "heat"

                    if eff_mode != "off" and cur_temp is not None and (cur_temp < ov_min_temp or cur_temp > ov_max_temp):
                        self._last_wall_sync_sent.pop(wt_id, None)
                        self._log_decision("override_rejected_range", {
                            "entity": wt_id,
                            "temp": cur_temp,
                            "min": ov_min_temp,
                            "max": ov_max_temp,
                        }, level="warn")
                        continue

                    # Hybrid room thermostat sets a room-level override so active source (and any handoff) follows it!
                    self._room_overrides[rid] = {
                        "until": now_ts + override_sec,
                        "mode": eff_mode,
                        "temp": cur_temp,
                        "set_at": now_ts,
                        "source": wt_id,
                    }
                    for d in room.get("devices", []):
                        self._manual_overrides.pop(d, None)
                        self._last_applied_key.pop(d, None)
                    self._log_decision("room_override_set", {
                        "room": room["name"],
                        "temp": f"{cur_temp}°C" if cur_temp is not None else eff_mode,
                        "min": int(round(override_sec / 60)),
                    })
                    if self._away_active and eff_mode == "heat" and cur_temp is not None and cur_temp > (ac_away_target + 0.5):
                        self.clear_away_for_today()

        # 1B) Check external/mirror thermostats bound PER DEVICE (skipped for follow_active rooms)
        seen_per_device_mirrors: set[str] = set()
        for dev_id in all_devices:
            room = self.schedule.get_room_for_device(dev_id)
            if room and room["id"] in hybrid_room_ids:
                continue
            mirrors = self.schedule.get_device_mirror_thermostats(dev_id)
            if not mirrors:
                continue
            display_only = bool(room.get("wall_display_only", False)) if room else False
            for wt_id in mirrors:
                if wt_id in hybrid_mirror_ids or wt_id in seen_per_device_mirrors:
                    continue
                seen_per_device_mirrors.add(wt_id)
                st = self.hass.states.get(wt_id)
                if not st or st.state in ("unknown", "unavailable"):
                    self._unavailable_entities.add(wt_id)
                    self._last_wall_observed.pop(wt_id, None)
                    continue

                raw_t = st.attributes.get("temperature")
                try:
                    cur_temp = float(raw_t) if raw_t is not None else None
                except (TypeError, ValueError):
                    cur_temp = None
                cur_mode = st.state

                if wt_id in self._unavailable_entities:
                    self._unavailable_entities.discard(wt_id)
                    self._reconnected_at[wt_id] = now
                    self._last_wall_observed[wt_id] = {"mode": cur_mode, "temp": cur_temp, "ts": now}
                    continue

                last_obs = self._last_wall_observed.get(wt_id)
                if last_obs is None:
                    self._last_wall_observed[wt_id] = {"mode": cur_mode, "temp": cur_temp, "ts": now}
                    continue

                # Ignore during startup grace, reconnect grace (60s), or room Child-Lock display-only mode
                if in_startup_grace or (now - self._reconnected_at.get(wt_id, -9999.0)) < 60.0 or display_only:
                    self._last_wall_observed[wt_id] = {"mode": cur_mode, "temp": cur_temp, "ts": now}
                    continue

                # Ignore while our own sync command is settling (45s), OR if value matches what we synced (delayed ACK)
                last_sent = self._last_wall_sync_sent.get(wt_id)
                if last_sent is not None:
                    if (now - last_sent["ts"]) < 45.0:
                        self._last_wall_observed[wt_id] = {"mode": cur_mode, "temp": cur_temp, "ts": now}
                        continue
                    if (
                        cur_temp is not None
                        and last_sent.get("temp") is not None
                        and abs(cur_temp - last_sent["temp"]) < 0.2
                        and cur_mode == last_obs.get("mode")
                    ):
                        self._last_wall_observed[wt_id] = {"mode": cur_mode, "temp": cur_temp, "ts": now}
                        continue

                temp_changed = (
                    cur_temp is not None
                    and last_obs.get("temp") is not None
                    and abs(cur_temp - last_obs["temp"]) >= 0.4
                )
                mode_changed = cur_mode in ("heat", "cool", "off") and cur_mode != last_obs.get("mode")

                self._last_wall_observed[wt_id] = {"mode": cur_mode, "temp": cur_temp, "ts": now}

                if temp_changed or mode_changed:
                    if cur_mode == "off":
                        eff_mode = "off"
                    elif cur_mode == "cool" or self._is_cooling_mode_now():
                        eff_mode = "cool"
                    else:
                        eff_mode = "heat"

                    if eff_mode != "off" and cur_temp is not None and (cur_temp < ov_min_temp or cur_temp > ov_max_temp):
                        self._last_wall_sync_sent.pop(wt_id, None)
                        self._log_decision("override_rejected_range", {
                            "entity": wt_id,
                            "temp": cur_temp,
                            "min": ov_min_temp,
                            "max": ov_max_temp,
                        }, level="warn")
                        continue

                    # Override ONLY the bound device (never hijacks a same-room AC or other emitter!)
                    self._manual_overrides[dev_id] = {
                        "until": now_ts + override_sec,
                        "mode": eff_mode,
                        "temp": cur_temp,
                        "set_at": now_ts,
                        "source": wt_id,
                    }
                    self._last_applied_key.pop(dev_id, None)
                    self._log_decision("device_override_set", {
                        "entity": f"{dev_id} ({wt_id})",
                        "temp": f"{cur_temp}°C" if cur_temp is not None else eff_mode,
                        "min": int(round(override_sec / 60)),
                    })
                    if (
                        self._away_active
                        and dev_id in acs
                        and eff_mode == "heat"
                        and cur_temp is not None
                        and cur_temp > (ac_away_target + 0.5)
                    ):
                        self.clear_away_for_today()

        # 2) Check heating/cooling devices themselves (fancoils / ACs -> device-scoped override only!)
        for dev_id in all_devices:
            st = self.hass.states.get(dev_id)
            if not st or st.state in ("unknown", "unavailable"):
                self._unavailable_entities.add(dev_id)
                continue
            if dev_id in self._unavailable_entities:
                self._unavailable_entities.discard(dev_id)
                self._reconnected_at[dev_id] = now
                continue
            if in_startup_grace or (now - self._reconnected_at.get(dev_id, -9999.0)) < 60.0:
                continue
            if st.state in ("dry", "fan_only"):
                continue
            if st.state == "cool" and not self._is_cooling_mode_now():
                continue
            if self._buffer_overheat or self._frost_active.get(dev_id) or self._window_paused.get(dev_id):
                continue

            last_cmd = self._last_commanded.get(dev_id)
            if not last_cmd or (now - last_cmd["ts"]) < 15.0:
                continue

            cur_mode = st.state
            raw_t = st.attributes.get("temperature")
            try:
                cur_temp = float(raw_t) if raw_t is not None else None
            except (TypeError, ValueError):
                cur_temp = None

            if cur_mode == last_cmd["mode"]:
                last_cmd["ack"] = True
            if (
                last_cmd.get("temp") is None
                or (cur_temp is not None and abs(cur_temp - last_cmd["temp"]) < 0.2)
            ):
                last_cmd["temp_ack"] = True

            mode_changed = cur_mode != last_cmd["mode"]
            # If our last mode command (e.g. OFF to a cloud AC) was NEVER acknowledged yet,
            # do NOT mistake the lagging/dropped state for a 120-min manual user override —
            # instead clear the applied key so _apply_climate cleanly retries it this cycle!
            if mode_changed and not last_cmd.get("ack", True):
                self._last_applied_key.pop(dev_id, None)
                continue

            temp_changed = (
                cur_mode in ("heat", "cool")
                and last_cmd["mode"] == cur_mode
                and cur_temp is not None
                and last_cmd["temp"] is not None
                and abs(cur_temp - last_cmd["temp"]) >= 0.4
            )
            # Similarly, if our last set_temperature command was NEVER acknowledged yet and the
            # device is still reporting its stale pre-command setpoint, retry instead of creating
            # a phantom 120-min manual override (a genuinely new user setpoint still registers!).
            if temp_changed and not last_cmd.get("temp_ack", True):
                prev_t = last_cmd.get("prev_temp")
                if prev_t is None or abs(cur_temp - prev_t) < 0.2:
                    self._last_applied_key.pop(dev_id, None)
                    continue

            if mode_changed or temp_changed:
                room_temp_target = self._to_room_target(dev_id, cur_temp) if cur_temp is not None else None
                if (
                    cur_mode in ("heat", "cool")
                    and room_temp_target is not None
                    and (room_temp_target < ov_min_temp or room_temp_target > ov_max_temp)
                ):
                    self._last_applied_key.pop(dev_id, None)
                    self._log_decision("override_rejected_range", {
                        "entity": dev_id,
                        "temp": room_temp_target,
                        "min": ov_min_temp,
                        "max": ov_max_temp,
                    }, level="warn")
                    continue

                self._manual_overrides[dev_id] = {
                    "until": now_ts + override_sec,
                    "mode": cur_mode,
                    "temp": room_temp_target,
                    "set_at": now_ts,
                    "source": dev_id,
                }
                self._last_applied_key.pop(dev_id, None)
                self._log_decision("device_override_set", {
                    "entity": dev_id,
                    "temp": f"{room_temp_target}°C" if room_temp_target is not None else cur_mode,
                    "min": int(round(override_sec / 60)),
                })

                self._last_commanded[dev_id] = {"mode": cur_mode, "temp": cur_temp, "prev_temp": cur_temp, "ts": now, "ack": True, "temp_ack": True}
                if (
                    self._away_active
                    and dev_id in acs
                    and cur_mode == "heat"
                    and cur_temp is not None
                    and cur_temp > (ac_away_target + 0.5)
                ):
                    self.clear_away_for_today()

    # ------------------------------------------------------------------
    # Window & Frost Updates
    # ------------------------------------------------------------------
    def _update_window_states(
        self,
        all_devices: list[str],
        now: float,
        open_delay_sec: float,
        close_delay_sec: float,
    ) -> None:
        for dev_id in all_devices:
            dcfg = self.schedule.get_device_config(dev_id)
            window_sensors = dcfg.get("window_sensors", [])
            if not window_sensors and dcfg.get("window_sensor"):
                window_sensors = [dcfg["window_sensor"]]
            if not window_sensors:
                self._window_open_since.pop(dev_id, None)
                self._window_closed_since.pop(dev_id, None)
                self._window_paused[dev_id] = False
                continue

            is_open = any(
                (st := self.hass.states.get(entity_id)) is not None and st.state == "on"
                for entity_id in window_sensors
            )

            was_paused = self._window_paused.get(dev_id, False)
            if is_open:
                self._window_closed_since.pop(dev_id, None)
                if not was_paused:
                    if open_delay_sec <= 0:
                        self._window_paused[dev_id] = True
                        self._window_open_since.pop(dev_id, None)
                        self._log_decision("window_paused", {"entity": dev_id}, level="warn")
                    else:
                        if dev_id not in self._window_open_since:
                            self._window_open_since[dev_id] = now
                        if (now - self._window_open_since[dev_id]) >= open_delay_sec:
                            self._window_paused[dev_id] = True
                            self._window_open_since.pop(dev_id, None)
                            self._log_decision("window_paused", {"entity": dev_id}, level="warn")
            else:
                self._window_open_since.pop(dev_id, None)
                if was_paused:
                    if close_delay_sec <= 0:
                        self._window_paused[dev_id] = False
                        self._window_closed_since.pop(dev_id, None)
                        self._log_decision("window_resumed", {"entity": dev_id})
                    else:
                        if dev_id not in self._window_closed_since:
                            self._window_closed_since[dev_id] = now
                        if (now - self._window_closed_since[dev_id]) >= close_delay_sec:
                            self._window_paused[dev_id] = False
                            self._window_closed_since.pop(dev_id, None)
                            self._log_decision("window_resumed", {"entity": dev_id})
                else:
                    self._window_closed_since.pop(dev_id, None)
                    self._window_paused[dev_id] = False

    def _update_frost_states(self, all_devices: list[str], frost_temp: float) -> dict[str, dict[str, Any]]:
        info: dict[str, dict[str, Any]] = {}
        for dev_id in all_devices:
            sensor_id = self.schedule.get_effective_room_temp_sensor(dev_id)
            temp = self._get_float(sensor_id)
            was_frost = self._frost_active.get(dev_id, False)
            room = self.schedule.get_room_for_device(dev_id)
            room_frost_en = bool(room.get("frost_enabled", True)) if room else True
            eff_frost_temp = (
                float(room["frost_temp"])
                if (room and room.get("frost_temp") is not None)
                else float(frost_temp)
            )

            if temp is None:
                self._frost_active[dev_id] = False
                self._frost_pending_count[dev_id] = 0
                info[dev_id] = {
                    "sensor": sensor_id,
                    "temp": None,
                    "frost": False,
                    "target": eff_frost_temp,
                    "enabled": room_frost_en,
                    "fault": bool(sensor_id),
                }
                continue

            if not room_frost_en:
                self._frost_active[dev_id] = False
                self._frost_pending_count[dev_id] = 0
            elif not was_frost and temp < eff_frost_temp:
                # 2-consecutive-sample spike filter prevents single noisy readings from tripping frost mode
                cnt = self._frost_pending_count.get(dev_id, 0) + 1
                self._frost_pending_count[dev_id] = cnt
                if cnt >= 2:
                    self._frost_active[dev_id] = True
                    self._log_decision("frost_triggered", {"entity": dev_id, "temp": round(temp, 1), "threshold": eff_frost_temp}, level="error")
            elif was_frost and temp >= (eff_frost_temp + 0.8):
                self._frost_active[dev_id] = False
                self._frost_pending_count[dev_id] = 0
            else:
                if not was_frost:
                    self._frost_pending_count[dev_id] = 0
                self._frost_active[dev_id] = was_frost

            info[dev_id] = {
                "sensor": sensor_id,
                "temp": temp,
                "frost": self._frost_active[dev_id],
                "target": eff_frost_temp,
                "enabled": room_frost_en,
                "fault": False,
            }
        return info

    def _detect_manual_away_override(self, acs: list[str], away_target: float, now: float) -> bool:
        if not self._away_active or self._away_applied_at is None:
            return False
        if (now - self._away_applied_at) < 60:
            return False
        for ac in acs:
            st = self.hass.states.get(ac)
            if not st or st.state != "heat":
                continue
            temp = st.attributes.get("temperature")
            if temp is not None and float(temp) > (away_target + 0.5):
                return True
        return False

    def _can_ac_change_state(self, ac: str, want_on: bool, now: float, min_run_sec: float, min_off_sec: float) -> bool:
        st = self.hass.states.get(ac)
        is_on = st is not None and st.state in ("heat", "cool")
        if want_on == is_on:
            return True
        if want_on and not is_on:
            last_off = self._ac_last_off_ts.get(ac)
            if last_off is not None and (now - last_off) < min_off_sec:
                return False
            return True
        if not want_on and is_on:
            last_on = self._ac_last_on_ts.get(ac)
            if last_on is not None and (now - last_on) < min_run_sec:
                return False
            return True
        return True

    def _is_switch_controlled(self, entity_id: str) -> bool:
        return str(entity_id).startswith(("switch.", "input_boolean."))

    def _get_direct_electric_stages(self, entity_id: str) -> list[int]:
        dcfg = self.schedule.get_device_config(entity_id)
        stages = [int(x) for x in (dcfg.get("power_stages") or []) if int(x) >= 50]
        if stages:
            return sorted(set(stages))
        pw = int(dcfg.get("power_watts") or 0)
        if pw >= 50:
            return [pw]
        return [int(round(float(self.cfg.get(CONF_DIRECT_ELECTRIC_UNIT_WATTS, DEFAULT_DIRECT_ELECTRIC_UNIT_WATTS) or 1500.0)))]

    def _get_direct_electric_live_watts(self, entity_id: str, is_active: bool) -> float:
        dcfg = self.schedule.get_device_config(entity_id)
        ps = str(dcfg.get("power_sensor") or "").strip()
        if ps:
            val = self._get_float(ps)
            if val is not None and val >= 0.0:
                return float(val)
        if not is_active:
            return 0.0
        active_stage = self._direct_elec_active_stage.get(entity_id)
        if active_stage and active_stage >= 50:
            return float(active_stage)
        stages = self._get_direct_electric_stages(entity_id)
        return float(stages[-1])

    async def _apply_power_stage_entity(self, entity_id: str, target_watts: int, stages: list[int]) -> None:
        """Sets an optional select/input_select/number entity to match the chosen power stage."""
        dcfg = self.schedule.get_device_config(entity_id)
        stage_ent = str(dcfg.get("power_stage_entity") or "").strip()
        if not stage_ent or not stages:
            return
        st = self.hass.states.get(stage_ent)
        if st is None or st.state in ("unknown", "unavailable"):
            return
        domain = stage_ent.split(".", 1)[0]
        if domain in ("switch", "input_boolean"):
            want_high = bool(len(stages) >= 2 and int(target_watts) > int(stages[0]))
            await self._set_switch(stage_ent, want_high)
            return
        if domain in ("number", "input_number"):
            cur_v = self._get_float(stage_ent)
            mn = float(st.attributes.get("min", 0) or 0)
            mx = float(st.attributes.get("max", 15000) or 15000)
            if mx <= max(10.0, float(len(stages) + 1)):
                idx = stages.index(target_watts) + 1 if target_watts in stages else len(stages)
                desired = max(mn, min(mx, float(idx)))
            else:
                desired = max(mn, min(mx, float(target_watts)))
            if cur_v is None or abs(cur_v - desired) >= 0.5:
                if self.dry_run:
                    self._dry_run_actions.append(f"stage {stage_ent} -> {desired}")
                else:
                    await self.hass.services.async_call(
                        domain, "set_value", {"entity_id": stage_ent, "value": desired}
                    )
        elif domain in ("select", "input_select"):
            options = [str(o) for o in (st.attributes.get("options") or [])]
            if not options:
                return
            chosen = None
            w_str = str(int(target_watts))
            for opt in options:
                if w_str in opt:
                    chosen = opt
                    break
            if chosen is None and target_watts in stages:
                non_off = [o for o in options if o.lower() not in ("off", "ki", "0", "none", "standby")]
                pool = non_off if len(non_off) >= len(stages) else options
                s_idx = min(len(pool) - 1, stages.index(target_watts))
                chosen = pool[s_idx]
            if chosen and str(st.state) != chosen:
                if self.dry_run:
                    self._dry_run_actions.append(f"stage {stage_ent} -> {chosen}")
                else:
                    await self.hass.services.async_call(
                        domain, "select_option", {"entity_id": stage_ent, "option": chosen}
                    )

    async def _apply_switch_or_climate_heater(
        self,
        entity_id: str,
        want_on: bool,
        target_temp: float | None,
        cmd_key: str,
        *,
        now_mono: float,
        min_switch_sec: float,
        force: bool = False,
    ) -> bool:
        """Controls either a climate.* heater or a simple switch.* relay heater with anti-chatter."""
        if not self._is_switch_controlled(entity_id):
            await self._apply_climate(
                entity_id,
                "heat" if want_on else "off",
                self._to_device_setpoint(entity_id, target_temp) if (want_on and target_temp is not None) else None,
                cmd_key,
                force=force,
                respect_cooling=False,
            )
            return want_on

        st = self.hass.states.get(entity_id)
        if st is None or st.state in ("unknown", "unavailable"):
            return False
        is_on = st.state == "on"
        if want_on == is_on:
            return is_on
        last_sw = self._relay_last_switch_mono.get(entity_id, 0.0)
        if (not force) and min_switch_sec > 0 and (now_mono - last_sw) < min_switch_sec:
            return is_on
        await self._set_switch(entity_id, want_on)
        self._relay_last_switch_mono[entity_id] = now_mono
        return want_on

    def _eval_passive_gas_convectors(
        self,
        has_gas_convector: bool,
        frost_temp: float,
        hydronic_pump_active: bool = False,
    ) -> tuple[list[dict[str, Any]], set[str], bool]:
        """Evaluates passive (entity-less) heaters.
        - Hydronic emitters (radiator/fancoil/underfloor/ceiling) with follow_pump=True mirror the central
          hydronic pump without requiring a pipe thermometer and never trigger an unmonitored warning.
        - Other entries WITHOUT a valid indicator sensor (or unavailable sensor) are kept in live_list
          with unmonitored=True so SCADA/drawer can highlight the error, while STRICTLY excluded
          from active_rooms and all heating calculations!
        Returns (live_list, active_rooms, any_passive_gas_heating).
        """
        items = self.schedule.get_passive_gas_convectors()
        if not has_gas_convector and not items:
            return [], set(), False
        live_list: list[dict[str, Any]] = []
        active_rooms: set[str] = set()
        any_passive_gas_heating = False
        global_thr = float(self.cfg.get(CONF_GAS_CONVECTOR_HEAT_THRESHOLD, DEFAULT_GAS_CONVECTOR_HEAT_THRESHOLD) or 38.0)

        for item in items:
            if not item.get("enabled", True):
                continue
            cid = item["id"]
            rid = item.get("room_id") or ""
            pem = str(item.get("emitter_type") or GAS_CONVECTOR_EMITTER_TYPE)
            ind = str(item.get("indicator_entity") or "").strip()
            follow_pump = bool(item.get("follow_pump", False)) and (pem in EMITTER_TYPES) and (not ind)
            thr = float(item.get("heat_threshold_c") or global_thr)

            if follow_pump:
                active = bool(hydronic_pump_active)
                self._passive_gas_active_state[cid] = active
                if active and rid:
                    active_rooms.add(rid)
                live_list.append({
                    "id": cid,
                    "name": item.get("name") or cid,
                    "emitter_type": pem,
                    "room_id": rid,
                    "indicator_entity": "",
                    "follow_pump": True,
                    "indicator_type": "pump",
                    "indicator_value": "on" if active else "off",
                    "heat_threshold_c": thr,
                    "available": True,
                    "missing_indicator": False,
                    "unmonitored": False,
                    "active_heating": active,
                })
                continue

            missing_indicator = not (ind and (ind.startswith("sensor.") or ind.startswith("binary_sensor.")))
            if missing_indicator:
                self._passive_gas_active_state[cid] = False
                live_list.append({
                    "id": cid,
                    "name": item.get("name") or cid,
                    "emitter_type": pem,
                    "room_id": rid,
                    "indicator_entity": "",
                    "follow_pump": False,
                    "indicator_type": "none",
                    "indicator_value": None,
                    "heat_threshold_c": thr,
                    "available": False,
                    "missing_indicator": True,
                    "unmonitored": True,
                    "active_heating": False,
                })
                continue

            st = self.hass.states.get(ind)
            available = st is not None and st.state not in ("unknown", "unavailable")
            prev_active = bool(self._passive_gas_active_state.get(cid, False))
            active = False
            ind_val: Any = None
            ind_type = "binary" if ind.startswith("binary_sensor.") else "temp"

            if available and st is not None:
                if ind_type == "binary":
                    active = st.state == "on"
                    ind_val = st.state
                else:
                    val = self._get_float(ind)
                    ind_val = round(val, 1) if val is not None else None
                    if val is not None:
                        if prev_active:
                            active = val >= (thr - 2.0)
                        else:
                            active = val >= thr
            self._passive_gas_active_state[cid] = active
            if active:
                if rid:
                    active_rooms.add(rid)
                if pem == GAS_CONVECTOR_EMITTER_TYPE:
                    any_passive_gas_heating = True
            live_list.append({
                "id": cid,
                "name": item.get("name") or cid,
                "emitter_type": pem,
                "room_id": rid,
                "indicator_entity": ind,
                "follow_pump": False,
                "indicator_type": ind_type,
                "indicator_value": ind_val,
                "heat_threshold_c": thr,
                "available": available,
                "missing_indicator": False,
                "unmonitored": not available,
                "active_heating": active,
            })
        return live_list, active_rooms, any_passive_gas_heating

    def _compute_pv_stage_capacity(
        self,
        ordered_candidate_acs: list[str],
        pv_watts: float,
        load_watts: float,
        coverage_pct: float,
        ac_unit_watts: float,
    ) -> tuple[int, float]:
        if not ordered_candidate_acs or pv_watts < 250.0:
            cur_pct = round((pv_watts / load_watts) * 100.0, 1) if load_watts > 10 else 0.0
            return 0, cur_pct

        running_set = {
            ac for ac in ordered_candidate_acs
            if (st := self.hass.states.get(ac)) is not None and st.state in ("heat", "cool")
        }
        cur_pct = round((pv_watts / load_watts) * 100.0, 1) if load_watts > 10 else 0.0

        running_cnt = len(running_set)
        ratio_req = coverage_pct / 100.0
        # Small 3% jitter deadband ONLY for holding the currently running stage;
        # starting new ACs or stepping down to partial staging requires full coverage_pct (e.g. 100%).
        ratio_hold = max(0.35, (coverage_pct - 3.0) / 100.0)

        beta_enabled = bool(self.cfg.get(CONF_DC_INVERTER_BETA_ENABLED, DEFAULT_DC_INVERTER_BETA_ENABLED))
        use_beta_pv = bool(
            beta_enabled
            and self.cfg.get(CONF_DC_INVERTER_OPT_DYNAMIC_PV, DEFAULT_DC_INVERTER_OPT_DYNAMIC_PV)
        )
        ctype = str(self.cfg.get(CONF_DC_INVERTER_COMPRESSOR_TYPE, DEFAULT_DC_INVERTER_COMPRESSOR_TYPE) or "dc_inverter")
        outdoor_ent = self.cfg.get(CONF_OUTDOOR_TEMP)
        outdoor_t = self._get_float(outdoor_ent) if outdoor_ent else None

        # v2.5.1: Under active BETA, fully decouple from base ac_unit_watts and use self-correcting avg/peak profile.
        # For cold-starting ACs (not yet running, or cold outdoor <= 4°C), apply conservative startup margin!
        if beta_enabled:
            avg_ws = [self._get_dc_beta_avg_w(ac, ctype) for ac in ordered_candidate_acs]
            peak_ws = [self._get_dc_beta_peak_w(ac, ctype) for ac in ordered_candidate_acs]
            beta_avg_w = (sum(avg_ws) / len(avg_ws)) if avg_ws else 600.0
            beta_peak_w = (sum(peak_ws) / len(peak_ws)) if peak_ws else 950.0
            if use_beta_pv:
                cold_factor = 1.15 if (outdoor_t is not None and outdoor_t <= 4.0) else 1.0
                cold_start_step_w = max(beta_avg_w * 1.28, beta_peak_w * 0.85, 580.0) * cold_factor
                learned_step_w = max(320.0, min(2600.0, cold_start_step_w))
            else:
                learned_step_w = max(320.0, min(2400.0, beta_avg_w))
            eff_unit_ref_w = max(280.0, beta_avg_w)
        else:
            learned_step_w = ac_unit_watts
            eff_unit_ref_w = ac_unit_watts

        supported = 0
        for count in range(1, len(ordered_candidate_acs) + 1):
            if count > running_cnt:
                expected_load = load_watts + ((count - running_cnt) * learned_step_w)
                req = ratio_req
            elif count == running_cnt:
                # Exact real-time measured load for the currently running ACs
                expected_load = max(load_watts, count * 200.0)
                req = ratio_hold
            else:
                # Stepping down (count < running_cnt): conservative estimate so house base load never vanishes to 0W
                est_per_running_ac = min(eff_unit_ref_w, (load_watts * 0.65) / max(1, running_cnt))
                reduced_load = load_watts - ((running_cnt - count) * est_per_running_ac)
                expected_load = min(load_watts, max(count * eff_unit_ref_w, reduced_load))
                req = ratio_req

            if expected_load > 0 and (pv_watts / expected_load) >= req:
                supported = count
            else:
                break

        return supported, cur_pct

    # ------------------------------------------------------------------
    # Dew-Point, Solar Thermal, A2W, Gas & Summer Cooling Helpers (v1.6.0)
    # ------------------------------------------------------------------
    @staticmethod
    def _calc_dew_point(temp_c: float | None, rh_pct: float | None) -> float | None:
        """Magnus-Tetens dew-point formula (°C) for A2W central cooling condensation guard."""
        if temp_c is None or rh_pct is None:
            return None
        rh = max(1.0, min(100.0, float(rh_pct)))
        a = 17.625
        b = 243.04
        gamma = ((a * float(temp_c)) / (b + float(temp_c))) + math.log(rh / 100.0)
        denom = a - gamma
        if abs(denom) < 1e-6:
            return None
        return round((b * gamma) / denom, 1)

    def _is_cooling_mode_now(self) -> bool:
        if self.control_mode == CONTROL_MODE_PAUSED:
            return False
        if self.control_mode == CONTROL_MODE_COOL:
            return True
        return bool(self._auto_cooling_active)

    @staticmethod
    def _parse_priority_order(preset: str) -> list[str]:
        parts = [p.strip() for p in str(preset or "").split("_") if p.strip()]
        valid = [p for p in parts if p in ("buffer", "a2w", "ac", "gas")]
        for fallback in ("buffer", "a2w", "ac", "gas"):
            if fallback not in valid:
                valid.append(fallback)
        return valid

    def _devices_share_space(self, dev_a: str, dev_b: str) -> bool:
        """Returns True if two devices are in the same configured Room OR share the same room thermometer."""
        room_a = self.schedule.get_room_for_device(dev_a)
        room_b = self.schedule.get_room_for_device(dev_b)
        if room_a and room_b and room_a["id"] == room_b["id"]:
            return True
        sens_a = self.schedule.get_effective_room_temp_sensor(dev_a)
        sens_b = self.schedule.get_effective_room_temp_sensor(dev_b)
        return bool(sens_a and sens_b and sens_a == sens_b)

    async def _async_set_source_state(
        self,
        climate_id: str | None,
        switch_id: str | None,
        desired_mode: str,
        target_temp: float | None,
        key_prefix: str,
    ) -> None:
        if climate_id and not self._is_entity_unavailable(climate_id):
            await self._apply_climate(
                climate_id,
                desired_mode,
                target_temp if desired_mode != "off" else None,
                f"{key_prefix}:{desired_mode}:{target_temp}",
                force=False,
                respect_cooling=False,
            )
        if switch_id and not self._is_entity_unavailable(switch_id):
            await self._set_circuit_entity(switch_id, desired_mode != "off")

    async def _async_update_solar_thermal(
        self,
        has_solar_thermal: bool,
        main_buffer_temp: float | None,
        normal_allowed: bool,
    ) -> dict[str, Any]:
        """Monitors & optionally pumps Solar Thermal collectors with 3m anti-short-cycle & 105°C stagnation guard."""
        if not has_solar_thermal:
            self._solar_thermal_pump_active = False
            self._source_faults.pop("solar_thermal", None)
            return {"enabled": False, "active": False}

        now_ts = time.time()
        coupling = self.cfg.get(CONF_SOLAR_THERMAL_COUPLING, DEFAULT_SOLAR_THERMAL_COUPLING)
        flow_eid = self.cfg.get(CONF_SOLAR_THERMAL_FLOW)
        flow_t = self._get_float(flow_eid)
        ret_t = self._get_float(self.cfg.get(CONF_SOLAR_THERMAL_RETURN))
        pump_id = self.cfg.get(CONF_SOLAR_THERMAL_PUMP)
        own_buf_t = self._get_float(self.cfg.get(CONF_SOLAR_THERMAL_BUFFER))

        target_tank_t = (
            main_buffer_temp
            if coupling == COUPLING_MAIN_BUFFER
            else (own_buf_t if coupling == COUPLING_OWN_BUFFER else None)
        )

        delta_t = round(flow_t - ret_t, 1) if (flow_t is not None and ret_t is not None) else None
        start_d = float(self.cfg.get(CONF_SOLAR_THERMAL_START_DELTA, DEFAULT_SOLAR_THERMAL_START_DELTA))
        stop_d = float(self.cfg.get(CONF_SOLAR_THERMAL_STOP_DELTA, DEFAULT_SOLAR_THERMAL_STOP_DELTA))
        max_t = float(self.cfg.get(CONF_SOLAR_THERMAL_MAX_TEMP, DEFAULT_SOLAR_THERMAL_MAX_TEMP))

        tank_full = target_tank_t is not None and target_tank_t >= max_t
        stagnation = flow_t is not None and flow_t >= 105.0
        sensor_fault = bool(flow_eid) and flow_t is None

        if stagnation:
            self._mark_source_fault("solar_thermal", "stagnation_overheat", now_ts, hard=True, cooldown_sec=600.0)
        elif sensor_fault:
            self._mark_source_fault("solar_thermal", "sensor_unavailable", now_ts, hard=True, cooldown_sec=300.0)
        else:
            self._source_faults.pop("solar_thermal", None)

        min_cycle_sec = 180.0
        if pump_id:
            pst = self.hass.states.get(pump_id)
            pump_on = pst is not None and pst.state == "on"
            elapsed = now_ts - self._solar_thermal_last_switch_ts if self._solar_thermal_last_switch_ts > 0 else min_cycle_sec
            if stagnation or sensor_fault or tank_full:
                if pump_on:
                    await self._set_switch(pump_id, False)
                    pump_on = False
                    self._solar_thermal_last_switch_ts = now_ts
                    self._log_decision("solar_thermal_pump_off", {"delta": delta_t})
            elif normal_allowed and delta_t is not None:
                if delta_t <= stop_d:
                    if pump_on and elapsed >= min_cycle_sec:
                        await self._set_switch(pump_id, False)
                        pump_on = False
                        self._solar_thermal_last_switch_ts = now_ts
                        self._log_decision("solar_thermal_pump_off", {"delta": delta_t})
                elif delta_t >= start_d:
                    if not pump_on and elapsed >= min_cycle_sec:
                        await self._set_switch(pump_id, True)
                        pump_on = True
                        self._solar_thermal_last_switch_ts = now_ts
                        self._log_decision("solar_thermal_pump_on", {"delta": delta_t})
            self._solar_thermal_pump_active = pump_on
            active_yield = (not stagnation and not sensor_fault) and (pump_on or (delta_t is not None and delta_t >= 3.0))
        else:
            self._solar_thermal_pump_active = False
            active_yield = (not stagnation and not sensor_fault and not tank_full and delta_t is not None and delta_t >= 3.0)

        return {
            "enabled": True,
            "coupling": coupling,
            "flow_temp": flow_t,
            "return_temp": ret_t,
            "delta_t": delta_t,
            "buffer_temp": target_tank_t,
            "pump_configured": bool(pump_id),
            "pump_running": self._solar_thermal_pump_active,
            "tank_full": tank_full,
            "stagnation": stagnation,
            "sensor_fault": sensor_fault,
            "active": active_yield,
        }

    # ------------------------------------------------------------------
    # v2.0.2 Universal Source Health, Proof-of-Heat Watchdog & Per-Valve Exact Timing Guard
    # ------------------------------------------------------------------
    def reset_source_faults(self, source: str | None = None) -> None:
        """Clears quarantined heat-source faults immediately (UI button or HA service)."""
        if source:
            self._source_faults.pop(source, None)
            self._source_heat_watch.pop(source, None)
        else:
            self._source_faults.clear()
            self._source_heat_watch.clear()
        self.reset_applied_keys()
        self._log_decision("source_faults_cleared", {"source": source or "all"})

    def _compute_ecosystem_signature(self) -> str:
        """Deterministic hardware topology fingerprint; resets BETA learned profiles ONLY on real hardware changes."""
        parts = {
            "acs": sorted(str(x) for x in (self.cfg.get(CONF_ACS) or [])),
            "fancoils": sorted(str(x) for x in (self.cfg.get(CONF_FANCOILS) or [])),
            "de": sorted(str(x) for x in (self.cfg.get(CONF_DIRECT_ELECTRICS) or [])),
            "gc": sorted(str(x) for x in (self.cfg.get(CONF_GAS_CONVECTORS) or [])),
            "buffer": str(self.cfg.get(CONF_BUFFER_TEMP) or ""),
            "load": str(self.cfg.get(CONF_LOAD_POWER) or ""),
            "a2w": str(self.cfg.get(CONF_A2W_CLIMATE) or self.cfg.get(CONF_A2W_SWITCH) or ""),
            "gas": str(self.cfg.get(CONF_GAS_CLIMATE) or self.cfg.get(CONF_GAS_SWITCH) or ""),
            "ctype": str(self.cfg.get(CONF_DC_INVERTER_COMPRESSOR_TYPE, DEFAULT_DC_INVERTER_COMPRESSOR_TYPE) or "dc_inverter"),
        }
        raw = "|".join(f"{k}={parts[k]}" for k in sorted(parts))
        return hashlib.sha1(raw.encode("utf-8")).hexdigest()[:12]

    def _get_dc_beta_peak_w(self, ac: str, ctype: str) -> float:
        p = self._dc_beta_peak_w.get(ac)
        if p is not None and p >= 250.0:
            return float(p)
        samples = self._dc_beta_samples.get(ac) or []
        if samples:
            q90 = self._quantile_float(samples, 0.90)
            return max(450.0, min(3500.0, round(q90 * 1.15, 1)))
        return {"ac": 1200.0, "ac_inverter": 1050.0, "dc_inverter": 950.0}.get(ctype, 950.0)

    def _get_dc_beta_avg_w(self, ac: str, ctype: str) -> float:
        a = self._dc_beta_avg_w.get(ac)
        if a is not None and a >= 120.0:
            return float(a)
        samples = self._dc_beta_samples.get(ac) or []
        if samples:
            return max(150.0, min(3000.0, round(self._median_float(samples), 1)))
        return {"ac": 850.0, "ac_inverter": 620.0, "dc_inverter": 520.0}.get(ctype, 520.0)

    def _hydrate_dc_beta_state(self, data: dict[str, Any]) -> None:
        """Restores learned BETA baseline, rings, avg/peak & per-AC samples from analytics.db.
        Resets ONLY if ecosystem_signature actually changed due to hardware topology modification."""
        cur_sig = self._compute_ecosystem_signature()
        stored_sig = str(data.get("ecosystem_signature") or "").strip()
        if stored_sig and stored_sig != cur_sig:
            _LOGGER.info(
                "BETA ecosystem_signature changed (%s -> %s); resetting learned BETA profiles.",
                stored_sig, cur_sig,
            )
            self.reset_dc_inverter_beta()
            self._dc_beta_eco_sig = cur_sig
            self.analytics.stage_dc_beta_state(self._export_dc_beta_state_dict())
            self._log_decision("dc_beta_ecosystem_changed", {"old": stored_sig, "new": cur_sig})
            return
        self._dc_beta_eco_sig = cur_sig
        try:
            bw = data.get("baseline_w")
            if bw is not None:
                self._dc_beta_baseline_w = max(0.0, float(bw))
            bsrc = data.get("baseline_source")
            if isinstance(bsrc, str) and bsrc:
                self._dc_beta_baseline_source = bsrc
        except (TypeError, ValueError):
            pass
        for field_name, attr_name, limit in (
            ("base_ring", "_dc_beta_base_ring", 24),
            ("valley_ring", "_dc_beta_valley_ring", 180),
        ):
            raw_r = data.get(field_name)
            if isinstance(raw_r, list):
                cleaned: list[float] = []
                for v in raw_r[-limit:]:
                    try:
                        fv = float(v)
                        if 0.0 <= fv <= 30000.0:
                            cleaned.append(round(fv, 1))
                    except (TypeError, ValueError):
                        continue
                setattr(self, attr_name, cleaned)
        raw_smap = data.get("samples")
        if isinstance(raw_smap, dict):
            for eid, arr in raw_smap.items():
                if isinstance(arr, list):
                    cleaned_a: list[float] = []
                    for v in arr[-48:]:
                        try:
                            fv = float(v)
                            if 20.0 <= fv <= 10000.0:
                                cleaned_a.append(round(fv, 1))
                        except (TypeError, ValueError):
                            continue
                    if cleaned_a:
                        self._dc_beta_samples[str(eid)] = cleaned_a
        for field_name, attr_name in (("peak_w", "_dc_beta_peak_w"), ("avg_w", "_dc_beta_avg_w")):
            raw_m = data.get(field_name)
            if isinstance(raw_m, dict):
                target_d = getattr(self, attr_name)
                for eid, v in raw_m.items():
                    try:
                        fv = float(v)
                        if 80.0 <= fv <= 6000.0:
                            target_d[str(eid)] = round(fv, 1)
                    except (TypeError, ValueError):
                        continue

    def _export_dc_beta_state_dict(self) -> dict[str, Any]:
        sig = self._dc_beta_eco_sig or self._compute_ecosystem_signature()
        return {
            "ecosystem_signature": sig,
            "baseline_w": round(self._dc_beta_baseline_w, 1) if self._dc_beta_baseline_w is not None else None,
            "baseline_source": self._dc_beta_baseline_source,
            "base_ring": [round(float(v), 1) for v in self._dc_beta_base_ring[-24:]],
            "valley_ring": [round(float(v), 1) for v in self._dc_beta_valley_ring[-180:]],
            "peak_w": {str(k): round(float(v), 1) for k, v in self._dc_beta_peak_w.items()},
            "avg_w": {str(k): round(float(v), 1) for k, v in self._dc_beta_avg_w.items()},
            "samples": {
                str(eid): [round(float(v), 1) for v in arr[-48:]]
                for eid, arr in self._dc_beta_samples.items()
                if arr
            },
        }

    def reset_dc_inverter_beta(self) -> None:
        """Clears learned DC-inverter BETA modulation samples, baseline rings, and phase watchers."""
        self._dc_beta_samples.clear()
        self._dc_beta_peak_w.clear()
        self._dc_beta_avg_w.clear()
        self._dc_beta_pv_storage_active.clear()
        self._dc_beta_base_ring.clear()
        self._dc_beta_valley_ring.clear()
        self._dc_beta_recent_net.clear()
        self._dc_beta_baseline_w = None
        self._dc_beta_baseline_source = "none"
        self._dc_beta_prev_on.clear()
        self._dc_beta_step_watch.clear()
        self._dc_beta_last_estimates.clear()
        self._dc_beta_last_state.clear()
        self._dc_beta_last_target.clear()
        self._dc_beta_last_ev_w.clear()
        self._dc_beta_last_ev_pct.clear()
        self._dc_beta_pending_jump.clear()
        self._dc_beta_room_hist.clear()
        self._dc_beta_defrost_watch.clear()
        self._dc_beta_sat_watch.clear()
        self._dc_beta_standby_since.clear()
        self._dc_beta_heat_since.clear()
        self._dc_beta_starts_30m.clear()
        self._dc_beta_proactive_ts.clear()
        self._dc_beta_pending_offset_adj.clear()
        self._dc_beta_pending_saved_kwh.clear()
        self._dc_beta_pending_pv_harvest_kwh.clear()
        self._dc_beta_totals["events_count"] = 0
        self._log_decision("dc_inverter_beta_reset", {})

    def capture_dc_inverter_beta_baseline(self) -> float | None:
        """1-click anchor: locks current net house load (minus ~12 W standby per ON AC) as idle baseline."""
        net_load = self._dc_beta_last_net_load
        if net_load is None:
            load_ent = self.cfg.get(CONF_LOAD_POWER)
            raw_l = self._get_float(load_ent) if load_ent else None
            if raw_l is None:
                return None
            net_load = max(0.0, float(raw_l))
        standby_overhead = max(0, int(self._dc_beta_last_active_unmonitored)) * 12.0
        captured = round(max(0.0, float(net_load) - standby_overhead), 1)
        self._dc_beta_base_ring = [captured, captured, captured]
        self._dc_beta_baseline_w = captured
        self._dc_beta_baseline_source = "captured"
        self.analytics.stage_dc_beta_state(self._export_dc_beta_state_dict())
        self._log_decision("dc_inverter_beta_baseline_captured", {"baseline_w": captured})
        return captured

    @staticmethod
    def _estimate_ac_scop(outdoor_temp: float | None, ctype: str) -> float:
        t_out = 4.0 if outdoor_temp is None else float(outdoor_temp)
        if t_out >= 12.0:
            base = 4.5
        elif t_out >= 7.0:
            base = 3.8 + (t_out - 7.0) * 0.14
        elif t_out >= 0.0:
            base = 3.0 + (t_out / 7.0) * 0.8
        elif t_out >= -7.0:
            base = 2.4 + ((t_out + 7.0) / 7.0) * 0.6
        else:
            base = max(1.8, 2.4 + (t_out + 7.0) * 0.075)
        mult = {"ac": 0.82, "ac_inverter": 0.93, "dc_inverter": 1.0}.get(ctype, 1.0)
        return round(max(1.8, min(4.8, base * mult)), 2)

    @staticmethod
    def _median_float(values: list[float]) -> float:
        s = sorted(values)
        n = len(s)
        if n == 0:
            return 0.0
        mid = n // 2
        return s[mid] if (n % 2 == 1) else (s[mid - 1] + s[mid]) / 2.0

    @staticmethod
    def _quantile_float(values: list[float], q: float) -> float:
        s = sorted(values)
        n = len(s)
        if n == 0:
            return 0.0
        idx = max(0, min(n - 1, int(round((n - 1) * q))))
        return s[idx]

    def _compute_dc_beta_battery_autonomy(
        self,
        soc: float,
        load_watts: float,
        pv_watts: float,
        battery_power_watts: float | None,
    ) -> float | None:
        if not self.subsystems.get(CONF_HAS_BATTERY):
            return None
        cap_kwh = max(1.0, float(self.cfg.get(CONF_BATTERY_CAPACITY_KWH, DEFAULT_BATTERY_CAPACITY_KWH) or 10.0))
        soc_stop = float(self.cfg.get(CONF_SOC_STOP, DEFAULT_SOC_STOP))
        usable_pct = max(0.0, float(soc) - soc_stop)
        usable_kwh = cap_kwh * (usable_pct / 100.0)
        if usable_kwh <= 0.01:
            return 0.0
        if battery_power_watts is not None and battery_power_watts < -40.0:
            draw_w = abs(float(battery_power_watts))
        else:
            draw_w = max(0.0, float(load_watts) - max(0.0, float(pv_watts)))
            if draw_w < 50.0:
                est_ac_w = sum(
                    float(b.get("raw_estimated_watts") or 0.0)
                    for b in self._dc_beta_last_estimates.values()
                    if b.get("active_estimated")
                )
                draw_w = max(100.0, float(self._dc_beta_baseline_w or 300.0) + est_ac_w)
        return round(min(99.9, usable_kwh / (draw_w / 1000.0)), 1)

    def _eval_dc_inverter_beta(
        self,
        acs: list[str],
        load_watts: float,
        now_mono: float,
        frost_info: dict[str, dict[str, Any]],
        outdoor_temp: float | None,
        known_other_heat_w: float,
        slots: dict[str, dict[str, Any]],
        room_active_targets: dict[str, float],
    ) -> dict[str, dict[str, Any]]:
        """Full v2.5.0 BETA DC-inverter estimator + phase recognizer + event-driven analytics.db logger."""
        enabled = bool(self.cfg.get(CONF_DC_INVERTER_BETA_ENABLED, DEFAULT_DC_INVERTER_BETA_ENABLED))
        ctype = str(self.cfg.get(CONF_DC_INVERTER_COMPRESSOR_TYPE, DEFAULT_DC_INVERTER_COMPRESSOR_TYPE) or "dc_inverter")
        if ctype not in DC_INVERTER_COMPRESSOR_TYPES:
            ctype = "dc_inverter"
        show_pf = bool(self.cfg.get(CONF_DC_INVERTER_SHOW_POWER_FLOW, DEFAULT_DC_INVERTER_SHOW_POWER_FLOW))
        show_w = bool(self.cfg.get(CONF_DC_INVERTER_SHOW_WATTS, DEFAULT_DC_INVERTER_SHOW_WATTS))
        show_pct = bool(self.cfg.get(CONF_DC_INVERTER_SHOW_PCT, DEFAULT_DC_INVERTER_SHOW_PCT))
        manual_bl = float(self.cfg.get(CONF_DC_INVERTER_MANUAL_BASELINE_W, DEFAULT_DC_INVERTER_MANUAL_BASELINE_W) or 0.0)
        rolling_h = int(self.cfg.get(CONF_DC_INVERTER_ROLLING_WINDOW_H, DEFAULT_DC_INVERTER_ROLLING_WINDOW_H) or 72)
        if rolling_h not in DC_INVERTER_ROLLING_WINDOWS:
            rolling_h = 72
        self.analytics.set_dc_beta_rolling_window_hours(rolling_h)
        sampling_mode = str(self.cfg.get(CONF_DC_INVERTER_SAMPLING_MODE, DEFAULT_DC_INVERTER_SAMPLING_MODE) or "event")
        if sampling_mode not in DC_INVERTER_SAMPLING_MODES:
            sampling_mode = "event"

        opt_cop = bool(self.cfg.get(CONF_DC_INVERTER_OPT_COP_ZONE, DEFAULT_DC_INVERTER_OPT_COP_ZONE))
        opt_defrost = bool(self.cfg.get(CONF_DC_INVERTER_OPT_DEFROST_GUARD, DEFAULT_DC_INVERTER_OPT_DEFROST_GUARD))

        if not enabled:
            self._dc_beta_last_tick_ts = None
            self._dc_beta_pv_storage_active.clear()
            return {}
        cur_sig = self._compute_ecosystem_signature()
        if self._dc_beta_eco_sig and self._dc_beta_eco_sig != cur_sig:
            self.reset_dc_inverter_beta()
            self._dc_beta_eco_sig = cur_sig
            self._log_decision("dc_beta_ecosystem_changed", {"new": cur_sig})
        elif not self._dc_beta_eco_sig:
            self._dc_beta_eco_sig = cur_sig

        ts_now = time.time()
        dt_sec = 30.0 if self._dc_beta_last_tick_ts is None else max(1.0, min(180.0, ts_now - self._dc_beta_last_tick_ts))
        self._dc_beta_last_tick_ts = ts_now

        idle_floor = {"ac": 35.0, "ac_inverter": 40.0, "dc_inverter": 45.0}[ctype]
        min_active_w = {"ac": 240.0, "ac_inverter": 130.0, "dc_inverter": 95.0}[ctype]
        standby_weight = {"ac": 0.0, "ac_inverter": 0.05, "dc_inverter": 0.08}[ctype]
        scop_est = self._estimate_ac_scop(outdoor_temp, ctype)

        metered_ac_w = 0.0
        unmonitored_acs: list[str] = []
        active_unmonitored: list[str] = []
        ac_states: dict[str, tuple[bool, Any, dict[str, Any]]] = {}

        for ac in acs:
            dcfg = self.schedule.get_device_config(ac)
            st = self.hass.states.get(ac)
            is_on = bool(st and st.state in ("heat", "heat_cool", "auto"))
            ps = str(dcfg.get("power_sensor") or "").strip()
            ps_val = self._get_float(ps) if ps else None
            if ps and ps_val is not None:
                metered_ac_w += max(0.0, ps_val)
                ac_states[ac] = (is_on, st, dcfg)
                continue
            unmonitored_acs.append(ac)
            ac_states[ac] = (is_on, st, dcfg)
            if is_on:
                active_unmonitored.append(ac)

        net_load = max(0.0, float(load_watts) - max(0.0, float(known_other_heat_w)) - metered_ac_w)
        self._dc_beta_last_net_load = round(net_load, 1)
        self._dc_beta_last_active_unmonitored = len(active_unmonitored)

        ac_meta: dict[str, dict[str, Any]] = {}
        total_weight = 0.0
        total_nominal_on = 0.0
        all_on_satisfied = bool(active_unmonitored)

        for ac in unmonitored_acs:
            is_on, st, dcfg = ac_states[ac]
            room = self.schedule.get_room_for_device(ac)
            rid = room["id"] if room else None
            room_name = room["name"] if room else (st.attributes.get("friendly_name") if st else ac)
            room_t = frost_info.get(ac, {}).get("temp")
            if room_t is not None:
                rh = self._dc_beta_room_hist.setdefault(ac, [])
                rh.append((now_mono, float(room_t)))
                while len(rh) > 2 and (now_mono - rh[0][0]) > 300.0:
                    rh.pop(0)
            room_trend = 0.0
            rh_cur = self._dc_beta_room_hist.get(ac) or []
            if len(rh_cur) >= 2:
                # Compare latest sample against the oldest sample within the last 180s (if >= 60s apart)
                ref_pts = [p for p in rh_cur if (rh_cur[-1][0] - p[0]) <= 180.0]
                ref_p = ref_pts[0] if (len(ref_pts) >= 2 and (rh_cur[-1][0] - ref_pts[0][0]) >= 60.0) else rh_cur[0]
                if (rh_cur[-1][0] - ref_p[0]) >= 60.0:
                    room_trend = rh_cur[-1][1] - ref_p[1]

            target_t: float | None = None
            if rid and rid in room_active_targets:
                target_t = float(room_active_targets[rid])
            elif ac in slots and slots[ac].get("temp") is not None:
                target_t = float(slots[ac]["temp"])
            elif st is not None:
                try:
                    raw_t = st.attributes.get("temperature")
                    if raw_t is not None:
                        target_t = float(raw_t)
                except (TypeError, ValueError):
                    target_t = None
            delta_t = round(max(0.0, target_t - room_t), 2) if (target_t is not None and room_t is not None) else 0.0
            hvac_act = str(st.attributes.get("hvac_action") or "").lower() if st is not None else ""
            explicit_idle = (hvac_act == "idle")
            # v2.5.1: Under active BETA, bypass base ac_unit_watts / power_watts and use self-correcting BETA peak/avg
            nominal_w = self._get_dc_beta_peak_w(ac, ctype)
            if is_on and not explicit_idle:
                total_nominal_on += nominal_w
                if delta_t > 0.15 or target_t is None or room_t is None:
                    all_on_satisfied = False
                if delta_t <= 0.05:
                    w = standby_weight * (nominal_w / 700.0)
                else:
                    w = max(0.3, min(4.0, delta_t)) * (nominal_w / 700.0)
                total_weight += w
            else:
                w = 0.0
            ac_meta[ac] = {
                "is_on": is_on,
                "explicit_idle": explicit_idle,
                "room_name": str(room_name or ac),
                "room_t": room_t,
                "room_trend": room_trend,
                "target_t": target_t,
                "delta_t": delta_t,
                "nominal_w": nominal_w,
                "weight": w,
            }

        self._dc_beta_recent_net.append(round(net_load, 1))
        if len(self._dc_beta_recent_net) > 4:
            del self._dc_beta_recent_net[:-4]
        standby_overhead = len(active_unmonitored) * 12.0
        net_minus_standby = round(max(0.0, net_load - standby_overhead), 1)
        self._dc_beta_valley_ring.append(net_minus_standby)
        if len(self._dc_beta_valley_ring) > 180:
            del self._dc_beta_valley_ring[:-180]

        if manual_bl > 0.0:
            base_w: float | None = round(manual_bl, 1)
            eff_bl_source = "manual"
        else:
            if not active_unmonitored and net_load >= 0.0:
                if len(self._dc_beta_base_ring) >= 3:
                    cur_med = self._median_float(self._dc_beta_base_ring)
                    if net_load <= cur_med + 900.0:
                        self._dc_beta_base_ring.append(round(net_load, 1))
                else:
                    self._dc_beta_base_ring.append(round(net_load, 1))
                if len(self._dc_beta_base_ring) > 24:
                    del self._dc_beta_base_ring[:-24]
                self._dc_beta_baseline_w = round(self._median_float(self._dc_beta_base_ring), 1)
                self._dc_beta_baseline_source = "off_idle"
            elif all_on_satisfied and len(self._dc_beta_recent_net) >= 3:
                last3 = self._dc_beta_recent_net[-3:]
                steady = (max(last3) - min(last3)) <= 65.0
                cand = net_minus_standby
                is_freezing_tray = (
                    outdoor_temp is not None and outdoor_temp <= 3.0
                    and self._dc_beta_baseline_w is not None
                    and 55.0 <= (cand - self._dc_beta_baseline_w) <= 145.0
                )
                plausible_floor = (
                    self._dc_beta_baseline_w is None
                    or (cand <= self._dc_beta_baseline_w + 140.0 and not is_freezing_tray)
                )
                if steady and plausible_floor:
                    self._dc_beta_base_ring.append(cand)
                    if len(self._dc_beta_base_ring) > 24:
                        del self._dc_beta_base_ring[:-24]
                    self._dc_beta_baseline_w = round(self._median_float(self._dc_beta_base_ring), 1)
                    if self._dc_beta_baseline_source not in ("off_idle", "captured"):
                        self._dc_beta_baseline_source = "thermal_plateau"

            if len(self._dc_beta_valley_ring) >= 8:
                p10 = round(self._quantile_float(self._dc_beta_valley_ring, 0.10), 1)
                if self._dc_beta_baseline_w is None:
                    self._dc_beta_baseline_w = p10
                    self._dc_beta_baseline_source = "valley_p10"
                elif p10 < self._dc_beta_baseline_w - 60.0 and self._dc_beta_baseline_source != "captured":
                    recent_p10 = round(self._quantile_float(self._dc_beta_valley_ring[-24:], 0.10), 1)
                    if recent_p10 < self._dc_beta_baseline_w - 60.0:
                        self._dc_beta_baseline_w = round(0.5 * self._dc_beta_baseline_w + 0.5 * recent_p10, 1)
                        self._dc_beta_baseline_source = "valley_p10"

            base_w = self._dc_beta_baseline_w
            eff_bl_source = self._dc_beta_baseline_source

        for ac in unmonitored_acs:
            is_on, _, _ = ac_states[ac]
            prev_on = self._dc_beta_prev_on.get(ac)
            if prev_on is False and is_on:
                self._dc_beta_step_watch[ac] = {"started_mono": now_mono, "pre_load": net_load, "captured": False}
            elif not is_on:
                self._dc_beta_step_watch.pop(ac, None)
            self._dc_beta_prev_on[ac] = is_on

        has_baseline = base_w is not None
        total_delta = max(0.0, net_load - base_w - standby_overhead) if has_baseline else 0.0
        net_spread_3 = (max(self._dc_beta_recent_net[-3:]) - min(self._dc_beta_recent_net[-3:])) if len(self._dc_beta_recent_net) >= 3 else 999.0

        spike_detected = bool(
            has_baseline
            and active_unmonitored
            and total_delta > max(1200.0, total_nominal_on * 1.65 + 350.0)
        )

        out: dict[str, dict[str, Any]] = {}
        for ac in unmonitored_acs:
            m = ac_meta[ac]
            is_on = m["is_on"]
            explicit_idle = m["explicit_idle"]
            delta_t = m["delta_t"]
            room_t = m["room_t"]
            room_trend = m["room_trend"]
            target_t = m["target_t"]
            nominal_w = m["nominal_w"]
            samples = self._dc_beta_samples.get(ac) or []

            sw = self._dc_beta_step_watch.get(ac)
            step_delta_w: float | None = None
            if sw and is_on:
                age = now_mono - float(sw["started_mono"])
                if 20.0 <= age <= 180.0:
                    jump = max(0.0, net_load - float(sw["pre_load"]))
                    if min_active_w <= jump <= nominal_w * 1.45 and not spike_detected:
                        step_delta_w = jump
                        if not sw.get("captured"):
                            samples = self._dc_beta_samples.setdefault(ac, [])
                            samples.append(round(jump, 1))
                            if len(samples) > 48:
                                del samples[:-48]
                            sw["captured"] = True
                elif age > 180.0:
                    self._dc_beta_step_watch.pop(ac, None)

            defrosting = False
            saturated = False
            short_cycling = False
            cop_optimal = False
            tray_event_inc = 0
            defrost_event_inc = 0

            if not is_on:
                est_w = 0.0
                pct = 0
                active_est = False
                state_lbl = "off"
                confidence = "idle"
                self._dc_beta_standby_since.pop(ac, None)
                self._dc_beta_heat_since.pop(ac, None)
                self._dc_beta_sat_watch.pop(ac, None)
                self._dc_beta_defrost_watch.pop(ac, None)
            elif explicit_idle:
                est_w = 12.0
                pct = 0
                active_est = False
                state_lbl = "standby"
                confidence = "high"
                self._dc_beta_standby_since.setdefault(ac, now_mono)
                self._dc_beta_sat_watch.pop(ac, None)
            elif (not has_baseline) and (step_delta_w is None):
                est_w = 0.0
                pct = 0
                active_est = False
                state_lbl = "calibrating"
                confidence = "calibrating"
            else:
                if has_baseline:
                    if total_weight > 1e-6:
                        alloc_w = total_delta * (m["weight"] / total_weight)
                    elif len(active_unmonitored) == 1 and delta_t <= 0.05:
                        alloc_w = min(total_delta, nominal_w * 0.45) if not spike_detected else 0.0
                    else:
                        alloc_w = 0.0
                else:
                    alloc_w = float(step_delta_w or 0.0)

                if spike_detected:
                    if delta_t <= 0.05:
                        alloc_w = 0.0
                    else:
                        learned_med = self._median_float(samples) if samples else min(nominal_w * 0.7, max(min_active_w, delta_t * 240.0 * (3.2 / scop_est)))
                        alloc_w = min(nominal_w, learned_med)

                alloc_w = min(alloc_w, nominal_w * 1.35)

                dw = self._dc_beta_defrost_watch.get(ac)
                if outdoor_temp is not None and outdoor_temp <= 5.0:
                    prev_st = self._dc_beta_last_state.get(ac)
                    if dw is None:
                        h_since = self._dc_beta_heat_since.get(ac)
                        heated_long_enough = (h_since is not None and (now_mono - float(h_since)) >= 600.0)
                        if prev_st in ("heating", "saturated") and heated_long_enough and alloc_w < 90.0:
                            self._dc_beta_defrost_watch[ac] = {"phase": "dip", "ts": now_mono}
                    else:
                        age_dw = now_mono - float(dw["ts"])
                        if dw["phase"] == "dip":
                            if 120.0 <= alloc_w <= 600.0 and room_trend <= 0.05 and age_dw <= 240.0:
                                dw["phase"] = "active"
                                dw["ts"] = now_mono
                                defrosting = True
                                defrost_event_inc = 1
                            elif age_dw > 240.0:
                                self._dc_beta_defrost_watch.pop(ac, None)
                        elif dw["phase"] == "active":
                            if age_dw <= 600.0 and room_trend <= 0.1 and alloc_w >= 80.0:
                                defrosting = True
                            else:
                                self._dc_beta_defrost_watch.pop(ac, None)
                else:
                    self._dc_beta_defrost_watch.pop(ac, None)

                is_tray_heater = bool(
                    not defrosting
                    and not spike_detected
                    and outdoor_temp is not None
                    and outdoor_temp <= 3.0
                    and delta_t <= 0.15
                    and room_trend <= 0.05
                    and 55.0 <= alloc_w <= 140.0
                    and net_spread_3 <= 15.0
                )

                eff_min_active_w = min_active_w * 1.45 if delta_t <= 0.05 else min_active_w

                if defrosting:
                    est_w = round(max(120.0, alloc_w), 0)
                    pct = 0
                    active_est = False
                    state_lbl = "defrost"
                    confidence = "medium"
                    self._dc_beta_sat_watch.pop(ac, None)
                elif is_tray_heater:
                    est_w = round(alloc_w, 0)
                    pct = 0
                    active_est = False
                    state_lbl = "tray_heater"
                    confidence = "medium"
                    if self._dc_beta_last_state.get(ac) != "tray_heater":
                        tray_event_inc = 1
                    self._dc_beta_sat_watch.pop(ac, None)
                elif alloc_w < idle_floor:
                    est_w = 0.0
                    pct = 0
                    active_est = False
                    state_lbl = "standby"
                    confidence = "low" if spike_detected else ("high" if (eff_bl_source in ("manual", "captured", "off_idle") or len(self._dc_beta_base_ring) >= 3) else "medium")
                    self._dc_beta_standby_since.setdefault(ac, now_mono)
                    self._dc_beta_heat_since.pop(ac, None)
                    self._dc_beta_sat_watch.pop(ac, None)
                elif alloc_w < eff_min_active_w:
                    est_w = round(alloc_w, 0)
                    pct = 0
                    active_est = False
                    state_lbl = "standby"
                    confidence = "low" if spike_detected else "medium"
                    self._dc_beta_standby_since.setdefault(ac, now_mono)
                    self._dc_beta_heat_since.pop(ac, None)
                    self._dc_beta_sat_watch.pop(ac, None)
                else:
                    self._dc_beta_standby_since.pop(ac, None)
                    self._dc_beta_heat_since.setdefault(ac, now_mono)
                    plausible_thermal = (delta_t >= 0.15) or (alloc_w <= nominal_w * 1.25)
                    if (not spike_detected) and plausible_thermal and alloc_w <= max(nominal_w * 1.45, 2200.0):
                        samples = self._dc_beta_samples.setdefault(ac, [])
                        samples.append(round(alloc_w, 1))
                        if len(samples) > 48:
                            del samples[:-48]
                        new_avg = round(self._median_float(samples), 1)
                        self._dc_beta_avg_w[ac] = new_avg
                        cur_pk = self._dc_beta_peak_w.get(ac)
                        cand_pk = max(new_avg * 1.35, self._quantile_float(samples, 0.95), alloc_w)
                        cand_pk = max(350.0, min(3500.0, cand_pk))
                        if cur_pk is None:
                            self._dc_beta_peak_w[ac] = round(cand_pk, 1)
                        elif cand_pk > cur_pk:
                            self._dc_beta_peak_w[ac] = round(cur_pk * 0.75 + cand_pk * 0.25, 1)
                        else:
                            self._dc_beta_peak_w[ac] = round(cur_pk * 0.985 + cand_pk * 0.015, 1)
                        nominal_w = self._dc_beta_peak_w[ac]
                    med_w = self._median_float(samples) if samples else alloc_w
                    thermal_hint = min(nominal_w, max(min_active_w, delta_t * 260.0 * (3.2 / scop_est))) if delta_t > 0.05 else med_w
                    prior_w = min(nominal_w, 0.6 * med_w + 0.4 * thermal_hint)
                    est_w = round(max(min_active_w, min(nominal_w * 1.25, 0.75 * alloc_w + 0.25 * prior_w)), 0)
                    pct = int(max(5, min(100, round((est_w / max(200.0, nominal_w)) * 100.0))))
                    active_est = True
                    cop_optimal = (25 <= pct <= 55)
                    state_lbl = "heating"

                    # v2.5.1 Fix 1: Saturation requires real heating deficit ΔT >= 0.4 °C
                    if pct >= 90 and delta_t >= 0.4 and not (opt_defrost and defrosting):
                        satw = self._dc_beta_sat_watch.get(ac)
                        if satw is None:
                            self._dc_beta_sat_watch[ac] = {"start_mono": now_mono, "base_temp": room_t}
                        else:
                            bt = satw.get("base_temp")
                            if room_t is not None and bt is not None and room_t >= (float(bt) + 0.2):
                                satw["start_mono"] = now_mono
                                satw["base_temp"] = room_t
                            elif (now_mono - float(satw["start_mono"])) >= 1500.0:
                                saturated = True
                                state_lbl = "saturated"
                    else:
                        self._dc_beta_sat_watch.pop(ac, None)

                    if spike_detected:
                        confidence = "low"
                    elif len(samples) >= 6 and plausible_thermal and (eff_bl_source in ("manual", "captured", "off_idle") or len(self._dc_beta_base_ring) >= 2):
                        confidence = "high"
                    elif len(samples) >= 1 and plausible_thermal:
                        confidence = "medium"
                    else:
                        confidence = "low"

            prev_st_for_cycle = self._dc_beta_last_state.get(ac)
            starts = self._dc_beta_starts_30m.setdefault(ac, [])
            starts[:] = [t for t in starts if (now_mono - t) <= 1800.0]
            if prev_st_for_cycle in ("off", "standby", "tray_heater") and state_lbl in ("heating", "saturated"):
                starts.append(now_mono)
            short_cycling = len(starts) >= 3

            saved_inc = self._dc_beta_pending_saved_kwh.pop(ac, 0.0)
            pv_harv_inc = self._dc_beta_pending_pv_harvest_kwh.pop(ac, 0.0)
            off_adj_inc = self._dc_beta_pending_offset_adj.pop(ac, 0)
            if opt_cop and cop_optimal and state_lbl == "heating":
                saved_inc += (est_w * dt_sec / 3_600_000.0) * 0.12

            self.analytics.record_dc_beta_tick(
                ts_now,
                ac,
                m["room_name"],
                dt_sec,
                state=state_lbl,
                raw_watts=est_w,
                nominal_watts=nominal_w,
                mod_pct=pct,
                scop_est=scop_est,
                defrosting=defrosting,
                saturated=saturated,
                saved_kwh_inc=saved_inc,
                pv_harvest_kwh_inc=pv_harv_inc,
                offset_adj_inc=off_adj_inc,
                defrost_event_inc=defrost_event_inc,
                tray_event_inc=tray_event_inc,
            )

            if saved_inc > 0:
                self._dc_beta_totals["saved_24h_kwh"] = round(float(self._dc_beta_totals.get("saved_24h_kwh", 0.0)) + saved_inc, 3)
                self._dc_beta_totals["saved_total_kwh"] = round(float(self._dc_beta_totals.get("saved_total_kwh", 0.0)) + saved_inc, 3)
            if pv_harv_inc > 0:
                self._dc_beta_totals["pv_harvest_24h_kwh"] = round(float(self._dc_beta_totals.get("pv_harvest_24h_kwh", 0.0)) + pv_harv_inc, 3)
                self._dc_beta_totals["pv_harvest_total_kwh"] = round(float(self._dc_beta_totals.get("pv_harvest_total_kwh", 0.0)) + pv_harv_inc, 3)
            if off_adj_inc > 0:
                self._dc_beta_totals["offset_total_cnt"] = int(self._dc_beta_totals.get("offset_total_cnt", 0)) + off_adj_inc
            if defrost_event_inc > 0:
                self._dc_beta_totals["defrost_total_cnt"] = int(self._dc_beta_totals.get("defrost_total_cnt", 0)) + defrost_event_inc
            if tray_event_inc > 0:
                self._dc_beta_totals["tray_total_cnt"] = int(self._dc_beta_totals.get("tray_total_cnt", 0)) + tray_event_inc

            prev_st = self._dc_beta_last_state.get(ac)
            prev_tgt = self._dc_beta_last_target.get(ac)
            prev_ew = self._dc_beta_last_ev_w.get(ac, 0.0)
            prev_ep = self._dc_beta_last_ev_pct.get(ac, 0.0)
            ev_type: str | None = None
            if sampling_mode != "hourly_only":
                if prev_st is not None and state_lbl != prev_st:
                    ev_type = f"state:{prev_st}->{state_lbl}"
                elif prev_tgt is not None and target_t is not None and abs(target_t - prev_tgt) >= 0.5:
                    ev_type = "target_change"
                elif sampling_mode == "event" and (abs(est_w - prev_ew) >= 80.0 or abs(pct - prev_ep) >= 15.0):
                    cnt_j = self._dc_beta_pending_jump.get(ac, 0) + 1
                    self._dc_beta_pending_jump[ac] = cnt_j
                    if cnt_j >= 2:
                        ev_type = "power_step"
                        self._dc_beta_pending_jump[ac] = 0
                else:
                    self._dc_beta_pending_jump[ac] = 0

                if ev_type is not None:
                    self.analytics.record_dc_beta_event(
                        ts_now,
                        ac,
                        ev_type,
                        state_lbl,
                        est_w,
                        pct,
                        delta_t,
                        outdoor_temp,
                        {"confidence": confidence, "scop": scop_est, "spike": spike_detected},
                    )
                    self._dc_beta_last_ev_w[ac] = est_w
                    self._dc_beta_last_ev_pct[ac] = pct
                    self._dc_beta_totals["events_count"] = int(self._dc_beta_totals.get("events_count", 0)) + 1

            self._dc_beta_last_state[ac] = state_lbl
            self._dc_beta_last_target[ac] = target_t

            out[ac] = {
                "enabled": True,
                "compressor_type": ctype,
                "state": state_lbl,
                "active_estimated": active_est,
                "defrosting": defrosting,
                "saturated": saturated,
                "short_cycling": short_cycling,
                "cop_optimal": cop_optimal,
                "estimated_watts": est_w if show_w else None,
                "raw_estimated_watts": est_w,
                "modulation_pct": pct if show_pct else None,
                "raw_modulation_pct": pct,
                "delta_t": delta_t,
                "scop_est": scop_est,
                "spike_guarded": spike_detected,
                "confidence": confidence,
                "samples": len(self._dc_beta_samples.get(ac, [])),
                "learned_avg_watts": round(self._dc_beta_avg_w[ac], 0) if ac in self._dc_beta_avg_w else None,
                "learned_peak_watts": round(self._dc_beta_peak_w[ac], 0) if ac in self._dc_beta_peak_w else None,
                "baseline_watts": round(base_w, 0) if base_w is not None else None,
                "baseline_source": eff_bl_source,
                "show_power_flow": show_pf,
                "show_watts": show_w,
                "show_pct": show_pct,
                "updated_mono": now_mono,
            }

        self.analytics.stage_dc_beta_state(self._export_dc_beta_state_dict())
        self._dc_beta_last_estimates = out
        return out


    def _is_entity_unavailable(self, entity_id: str | None) -> bool:
        if not entity_id:
            return False
        st = self.hass.states.get(entity_id)
        return st is None or st.state in ("unavailable", "unknown")

    def _mark_source_fault(
        self,
        src: str,
        reason: str,
        now_ts: float,
        hard: bool = False,
        cooldown_sec: float = 1800.0,
    ) -> None:
        prev = self._source_faults.get(src)
        if prev is None or prev.get("reason") != reason:
            self._log_decision("source_fault_detected", {"source": src, "reason": reason}, level="error")
        self._source_faults[src] = {
            "source": src,
            "reason": reason,
            "hard": bool(hard),
            "since": prev["since"] if prev else round(now_ts, 0),
            "until": round(now_ts + cooldown_sec, 0),
        }

    def _is_source_faulted(self, src: str, now_ts: float) -> bool:
        f = self._source_faults.get(src)
        if not f:
            return False
        if not f.get("hard") and now_ts >= float(f.get("until", 0.0)):
            self._source_faults.pop(src, None)
            self._source_heat_watch.pop(src, None)
            return False
        return True

    def _update_source_heat_watchdog(
        self,
        src: str,
        active: bool,
        probe_temp: float | None,
        ready_threshold: float,
        timeout_min: int,
        now_ts: float,
        defrosting: bool = False,
    ) -> bool:
        """Soft Proof-of-Heat / Circulation Watchdog. Returns True if source just faulted."""
        if timeout_min <= 0 or not active or probe_temp is None:
            self._source_heat_watch.pop(src, None)
            return False

        if probe_temp >= ready_threshold:
            self._source_heat_watch.pop(src, None)
            if src in self._source_faults and not self._source_faults[src].get("hard"):
                self._source_faults.pop(src, None)
            return False

        w = self._source_heat_watch.get(src)
        if w is None:
            self._source_heat_watch[src] = {
                "start_ts": now_ts,
                "base_temp": probe_temp,
                "defrost_sec": 0.0,
                "last_ts": now_ts,
            }
            return False

        dt = max(0.0, min(120.0, now_ts - float(w["last_ts"])))
        w["last_ts"] = now_ts
        if defrosting and float(w["defrost_sec"]) < 900.0:
            w["defrost_sec"] = float(w["defrost_sec"]) + dt
            return False

        if probe_temp >= (float(w["base_temp"]) + 0.5):
            w["base_temp"] = probe_temp
            w["start_ts"] = now_ts
            return False

        effective_elapsed = (now_ts - float(w["start_ts"])) - float(w["defrost_sec"])
        if effective_elapsed >= (timeout_min * 60.0):
            self._mark_source_fault(src, "no_heat_output", now_ts, hard=False, cooldown_sec=1800.0)
            self._source_heat_watch.pop(src, None)
            return True
        return False

    async def _set_valve_with_tracking(self, entity_id: str | None, turn_on: bool, now_ts: float) -> None:
        if not entity_id:
            return
        if turn_on:
            # If valve was already physically open before we tracked it, don't artificially delay it
            if entity_id not in self._valve_opened_at and self._is_circuit_entity_on(entity_id) is True:
                self._valve_opened_at[entity_id] = now_ts - 600.0
            else:
                self._valve_opened_at.setdefault(entity_id, now_ts)
        else:
            self._valve_opened_at.pop(entity_id, None)
        await self._set_circuit_entity(entity_id, turn_on)

    def _valve_remaining_delay_sec(self, entity_id: str | None, now_ts: float, delay_sec: float) -> float:
        """Returns remaining seconds until this specific valve is physically open (0.0 = ready now)."""
        if not entity_id or delay_sec <= 0:
            return 0.0
        opened_at = self._valve_opened_at.get(entity_id)
        if opened_at is None:
            if self._is_circuit_entity_on(entity_id) is True:
                self._valve_opened_at[entity_id] = now_ts - delay_sec
                return 0.0
            return float(delay_sec)
        return max(0.0, float(delay_sec) - (now_ts - opened_at))

    def _schedule_valve_wakeup(self, remaining_sec: float) -> None:
        """Schedules a one-shot exact refresh so a 10s valve wakes the pump in 10s (not 30s)."""
        wait_s = max(0.5, min(29.0, float(remaining_sec) + 0.3))
        now_m = time.monotonic()
        target_m = now_m + wait_s
        if self._valve_wakeup_handle is not None and self._valve_wakeup_at > now_m:
            if self._valve_wakeup_at <= target_m + 0.2:
                return
            try:
                self._valve_wakeup_handle.cancel()
            except Exception:
                pass
            self._valve_wakeup_handle = None
        try:
            loop = asyncio.get_running_loop()
        except RuntimeError:
            return

        def _fire() -> None:
            self._valve_wakeup_handle = None
            self._valve_wakeup_at = 0.0
            self.hass.async_create_task(self.async_request_refresh())

        self._valve_wakeup_at = target_m
        self._valve_wakeup_handle = loop.call_later(wait_s, _fire)

    async def _drive_circuit_pump(
        self,
        cid: str,
        ctrl: str,
        want_on: bool,
        auto_shutoff: bool,
        urgent: bool,
        can_flow: bool,
        now_ts: float,
        now_local: datetime,
        min_run_sec: float,
        min_off_sec: float,
        overrun_sec: float,
        antiseize_enabled: bool,
    ) -> bool:
        """Applies min_run, min_off, overrun, anti-seize & closed-TRV dead-head protection to per-circuit pumps."""
        cur_on = self._is_circuit_entity_on(ctrl) is True
        meta = self._circuit_pump_meta.setdefault(cid, {
            "on_ts": now_ts if cur_on else 0.0,
            "off_ts": 0.0 if cur_on else (now_ts - min_off_sec),
            "last_demand_ts": now_ts if cur_on else 0.0,
            "last_run_ts": now_ts,
            "antiseize_start": None,
        })
        if cur_on:
            meta["last_run_ts"] = now_ts

        if meta["antiseize_start"] is not None:
            if (now_ts - float(meta["antiseize_start"])) >= 120.0:
                meta["antiseize_start"] = None
                await self._set_circuit_entity(ctrl, False)
                meta["off_ts"] = now_ts
                return False
            await self._set_circuit_entity(ctrl, True)
            return True
        if (
            antiseize_enabled
            and not cur_on
            and not want_on
            and can_flow
            and (now_ts - float(meta["last_run_ts"])) >= (7 * 86400)
            and now_local.hour == 12
        ):
            meta["antiseize_start"] = now_ts
            await self._set_circuit_entity(ctrl, True)
            return True

        # Dead-head protection: never run a circuit pump against closed TRVs/valves!
        if not can_flow and not urgent:
            if cur_on:
                await self._set_circuit_entity(ctrl, False)
                meta["off_ts"] = now_ts
            return False

        if want_on:
            meta["last_demand_ts"] = now_ts
            if cur_on:
                return True
            if urgent or (now_ts - float(meta["off_ts"])) >= min_off_sec:
                await self._set_circuit_entity(ctrl, True)
                meta["on_ts"] = now_ts
                return True
            return False

        if not auto_shutoff:
            return cur_on
        if cur_on:
            rem_run = max(0.0, min_run_sec - (now_ts - float(meta["on_ts"])))
            rem_over = max(0.0, overrun_sec - (now_ts - float(meta["last_demand_ts"])))
            if max(rem_run, rem_over) > 0.0:
                return True
            await self._set_circuit_entity(ctrl, False)
            meta["off_ts"] = now_ts
            return False
        return False

    # ------------------------------------------------------------------
    # Main 30s Update Cycle
    # ------------------------------------------------------------------
    # ------------------------------------------------------------------
    # v2.0.0 Pure Energy-Saving Physics: Optimal Start/Stop, Passive Solar,
    # Forecast-Aware Management, Weather Compensation Curve, Room Presence & 24h Timeline
    # ------------------------------------------------------------------
    def _read_pv_forecast_watts(self) -> float | None:
        eid = self.cfg.get(CONF_PV_FORECAST_SENSOR)
        if not eid:
            return None
        st = self.hass.states.get(eid)
        if st is None or st.state in ("unknown", "unavailable", "none", ""):
            return None
        try:
            val = float(st.state)
        except (TypeError, ValueError):
            return None
        unit = str(st.attributes.get("unit_of_measurement") or "").strip().lower()
        if unit in ("kw", "kwh"):
            val *= 1000.0
        return round(max(0.0, val), 0)

    def _read_forecast_min_outdoor(self, current_outdoor: float | None) -> float | None:
        """Reads lowest upcoming outdoor temperature from weather entity attributes if available."""
        out_eid = self.cfg.get(CONF_OUTDOOR_TEMP) or "weather.forecast_home"
        st = self.hass.states.get(out_eid)
        if st is None and out_eid != "weather.forecast_home":
            st = self.hass.states.get("weather.forecast_home")
        if st is not None:
            fc = st.attributes.get("forecast")
            if isinstance(fc, list) and fc:
                temps: list[float] = []
                for item in fc[:12]:
                    if not isinstance(item, dict):
                        continue
                    for k in ("templow", "temperature"):
                        v = item.get(k)
                        if v is not None:
                            try:
                                temps.append(float(v))
                            except (TypeError, ValueError):
                                pass
                if temps:
                    return round(min(temps), 1)
        return current_outdoor

    def _is_secondary_only_room(self, room: dict[str, Any]) -> bool:
        """Returns True if the room only contains secondary/hitchhiker hydronic emitters (can_trigger_pump=False)."""
        devs = list(room.get("devices") or [])
        if not devs:
            return False
        has_hydronic = False
        for d in devs:
            dcfg = self.schedule.get_device_config(d)
            if dcfg.get("type") == "ac":
                return False
            has_hydronic = True
            if bool(dcfg.get("can_trigger_pump", True)):
                return False
        return has_hydronic

    def _update_room_thermal_learning(
        self,
        now_ts: float,
        frost_info: dict[str, Any],
        outdoor_temp: float | None = None,
        supply_temp: float | None = None,
    ) -> dict[str, dict[str, Any]]:
        """Event-driven 72h ΔT-normalized room thermal learning (records only on >= 0.2 °C real movement)."""
        room_metrics: dict[str, dict[str, Any]] = {}
        cutoff_72h = now_ts - 259200.0
        for room in self.schedule.get_rooms():
            rid = room["id"]
            r_temp = self._get_float(room.get("room_temp_sensor"))
            if r_temp is None:
                for d in room.get("devices", []):
                    if d in frost_info and frost_info[d].get("temp") is not None:
                        r_temp = frost_info[d]["temp"]
                        break
            if r_temp is None:
                continue

            hist = self._room_temp_history.setdefault(rid, deque(maxlen=90))
            hist.append((now_ts, r_temp))
            while len(hist) > 2 and (now_ts - hist[0][0]) > 2700.0:
                hist.popleft()

            any_heating = False
            any_window_open = False
            for d in room.get("devices", []):
                if self._window_paused.get(d, False):
                    any_window_open = True
                dst = self.hass.states.get(d)
                if dst is not None and dst.state == "heat":
                    act = str(dst.attributes.get("hvac_action") or "").lower()
                    if act in ("heating", ""):
                        any_heating = True

            room_boost_now = self.get_room_boost(rid, now_ts) is not None or self._boost_until > now_ts
            cur_odt = max(4.0, r_temp - float(outdoor_temp)) if outdoor_temp is not None else 20.0
            cur_wdt = max(10.0, float(supply_temp) - r_temp) if supply_temp is not None else 25.0

            rate_c_per_h: float | None = None
            delta_30m: float | None = None
            if len(hist) >= 2:
                oldest_ts, oldest_t = hist[0]
                dt_sec = now_ts - oldest_ts
                if dt_sec >= 900.0:
                    dt_h = dt_sec / 3600.0
                    delta = r_temp - oldest_t
                    rate_c_per_h = round(delta / dt_h, 2)
                    delta_30m = round(delta * (1800.0 / dt_sec), 2)

            tm = self._room_thermal_models.setdefault(rid, {
                "heat_rate": 1.2,
                "cool_rate": 0.4,
                "heat_samples": 0,
                "cool_samples": 0,
                "cool_rate_per_dt": None,
                "heat_rate_per_wdt": None,
                "cool_events": [],
                "heat_events": [],
                "overshoot_c": 0.0,
            })

            prev_rec = self._room_last_recorded_temp.get(rid)
            if prev_rec is None:
                self._room_last_recorded_temp[rid] = (now_ts, r_temp)
            else:
                prev_ts, prev_t = prev_rec
                ev_dt_sec = now_ts - prev_ts
                ev_delta = r_temp - prev_t
                if abs(ev_delta) >= 0.2 and 600.0 <= ev_dt_sec <= 3600.0 and not any_window_open:
                    ev_rate = ev_delta / (ev_dt_sec / 3600.0)
                    if any_heating and (not room_boost_now) and (not self._is_secondary_only_room(room)) and 0.2 <= ev_rate <= 6.0:
                        norm_wdt = ev_rate / cur_wdt
                        hev = list(tm.get("heat_events") or [])
                        hev.append({"ts": round(now_ts, 0), "rate": round(ev_rate, 3), "norm_wdt": round(norm_wdt, 4), "wdt": round(cur_wdt, 1)})
                        fresh_h = [e for e in hev if float(e.get("ts", 0)) >= cutoff_72h]
                        tm["heat_events"] = (fresh_h if len(fresh_h) >= 3 else hev[-3:])[-40:]
                        w_items = [(float(e["norm_wdt"]), math.exp(-max(0.0, (now_ts - float(e["ts"])) / 3600.0) / 48.0)) for e in tm["heat_events"] if e.get("norm_wdt")]
                        if w_items:
                            tm["heat_rate_per_wdt"] = round(self._weighted_median(w_items), 4)
                            tm["heat_rate"] = round(max(0.2, min(6.0, tm["heat_rate_per_wdt"] * 25.0)), 2)
                        tm["heat_samples"] = len(tm["heat_events"])
                    elif (
                        (not any_heating)
                        and self._room_last_thermal_state.get(rid) not in ("passive_flow", "inertia")
                        and -3.0 <= ev_rate <= -0.05
                    ):
                        cool_mag = abs(ev_rate)
                        norm_dt = cool_mag / cur_odt
                        cev = list(tm.get("cool_events") or [])
                        cev.append({"ts": round(now_ts, 0), "rate": round(cool_mag, 3), "norm_dt": round(norm_dt, 4), "odt": round(cur_odt, 1)})
                        fresh_c = [e for e in cev if float(e.get("ts", 0)) >= cutoff_72h]
                        tm["cool_events"] = (fresh_c if len(fresh_c) >= 3 else cev[-3:])[-40:]
                        w_items = [(float(e["norm_dt"]), math.exp(-max(0.0, (now_ts - float(e["ts"])) / 3600.0) / 48.0)) for e in tm["cool_events"] if e.get("norm_dt")]
                        if w_items:
                            tm["cool_rate_per_dt"] = round(self._weighted_median(w_items), 4)
                            tm["cool_rate"] = round(max(0.05, min(3.0, tm["cool_rate_per_dt"] * 20.0)), 2)
                        tm["cool_samples"] = len(tm["cool_events"])
                    self._room_last_recorded_temp[rid] = (now_ts, r_temp)
                elif ev_dt_sec > 3600.0 or any_window_open:
                    self._room_last_recorded_temp[rid] = (now_ts, r_temp)

            eff_cool_rate = (
                round(max(0.05, min(3.0, float(tm["cool_rate_per_dt"]) * cur_odt)), 2)
                if tm.get("cool_rate_per_dt") is not None
                else float(tm.get("cool_rate", 0.4))
            )
            eff_heat_rate = (
                round(max(0.2, min(6.0, float(tm["heat_rate_per_wdt"]) * cur_wdt)), 2)
                if tm.get("heat_rate_per_wdt") is not None
                else float(tm.get("heat_rate", 1.2))
            )

            room_metrics[rid] = {
                "temp": r_temp,
                "any_heating": any_heating,
                "rate_c_per_h": rate_c_per_h,
                "delta_30m": delta_30m,
                "heat_rate": eff_heat_rate,
                "cool_rate": eff_cool_rate,
                "heat_samples": int(tm.get("heat_samples", 0)),
                "cool_samples": int(tm.get("cool_samples", 0)),
            }
        return room_metrics

    def _apply_v2_smart_slot_adjustments(
        self,
        slots: dict[str, dict[str, Any]],
        now_local: datetime,
        now_ts: float,
        frost_temp: float,
        frost_info: dict[str, Any],
        outdoor_temp: float | None,
        pv_watts: float,
        load_watts: float,
        pv_cov_pct: float,
        cooling_mode_active: bool,
        supply_temp: float | None = None,
    ) -> dict[str, dict[str, Any]]:
        """Applies v2.0.0+ room presence, ΔT-scaled Optimal Start/Stop, passive solar gain & forecast rules to slots."""
        room_metrics = self._update_room_thermal_learning(now_ts, frost_info, outdoor_temp=outdoor_temp, supply_temp=supply_temp)
        self._room_smart_status = {}
        self._pv_forecast_watts = self._read_pv_forecast_watts()
        self._forecast_min_outdoor = self._read_forecast_min_outdoor(outdoor_temp)

        if cooling_mode_active or self.control_mode in (CONTROL_MODE_PAUSED, CONTROL_MODE_COMFORT):
            return slots

        opt_start_en = bool(self.cfg.get(CONF_OPTIMAL_START_ENABLED, DEFAULT_OPTIMAL_START_ENABLED))
        opt_start_max = int(self.cfg.get(CONF_OPTIMAL_START_MAX_LEAD_MIN, DEFAULT_OPTIMAL_START_MAX_LEAD_MIN))
        opt_stop_en = bool(self.cfg.get(CONF_OPTIMAL_STOP_ENABLED, DEFAULT_OPTIMAL_STOP_ENABLED))
        opt_stop_max = int(self.cfg.get(CONF_OPTIMAL_STOP_MAX_LEAD_MIN, DEFAULT_OPTIMAL_STOP_MAX_LEAD_MIN))
        solar_gain_en = bool(self.cfg.get(CONF_PASSIVE_SOLAR_GAIN_GUARD, DEFAULT_PASSIVE_SOLAR_GAIN_GUARD))

        fc_wait_en = bool(self.cfg.get(CONF_FORECAST_SOLAR_WAIT_ENABLED, DEFAULT_FORECAST_SOLAR_WAIT_ENABLED))
        fc_wait_watts = float(self.cfg.get(CONF_FORECAST_SOLAR_WAIT_WATTS, DEFAULT_FORECAST_SOLAR_WAIT_WATTS))
        fc_wait_delta = float(self.cfg.get(CONF_FORECAST_SOLAR_WAIT_DELTA, DEFAULT_FORECAST_SOLAR_WAIT_DELTA))

        fc_preheat_en = bool(self.cfg.get(CONF_FORECAST_PREHEAT_ENABLED, DEFAULT_FORECAST_PREHEAT_ENABLED))
        fc_preheat_cold = float(self.cfg.get(CONF_FORECAST_PREHEAT_COLD_TEMP, DEFAULT_FORECAST_PREHEAT_COLD_TEMP))
        fc_preheat_delta = float(self.cfg.get(CONF_FORECAST_PREHEAT_DELTA, DEFAULT_FORECAST_PREHEAT_DELTA))

        pv_surplus_now = bool(
            self.subsystems.get(CONF_HAS_PV)
            and pv_watts >= 600.0
            and (load_watts <= 0 or (pv_watts / max(load_watts, 1.0) * 100.0) >= pv_cov_pct)
        )
        cold_snap_coming = (
            self._forecast_min_outdoor is not None and self._forecast_min_outdoor <= fc_preheat_cold
        )
        strong_pv_soon = (
            self._pv_forecast_watts is not None
            and self._pv_forecast_watts >= fc_wait_watts
            and not pv_surplus_now
        )

        adjusted = {k: dict(v) for k, v in slots.items()}

        for room in self.schedule.get_rooms():
            rid = room["id"]
            r_devs = [d for d in room.get("devices", []) if d in adjusted]
            if not r_devs:
                continue

            rm_m = room_metrics.get(rid, {})
            r_temp = rm_m.get("temp")
            heat_rate = float(rm_m.get("heat_rate", 1.2))
            cool_rate = float(rm_m.get("cool_rate", 0.4))
            delta_30m = rm_m.get("delta_30m")

            r_info: dict[str, Any] = {
                "state": "normal",
                "presence_away": False,
                "presence_occupied": None,
                "optimal_start_active": False,
                "optimal_stop_active": False,
                "passive_solar_active": False,
                "forecast_solar_wait": False,
                "forecast_preheat": False,
                "lead_min": 0,
                "heat_rate": heat_rate,
                "cool_rate": cool_rate,
                "heat_samples": int(rm_m.get("heat_samples", 0)),
                "cool_samples": int(rm_m.get("cool_samples", 0)),
            }

            # 1. Room-level Presence Setback
            pres_sensor = room.get("presence_sensor") or ""
            pres_en = bool(room.get("presence_enabled", False)) and bool(pres_sensor)
            if pres_en:
                pst = self.hass.states.get(pres_sensor)
                if pst is not None and pst.state not in ("unknown", "unavailable", "none", ""):
                    occupied = pst.state.lower() in ("on", "home", "true", "detected", "occupied")
                    r_info["presence_occupied"] = occupied
                    if occupied:
                        self._room_unoccupied_since.pop(rid, None)
                        self._room_presence_away[rid] = False
                    else:
                        since = self._room_unoccupied_since.setdefault(rid, now_ts)
                        delay_sec = float(room.get("presence_away_delay_min", 45)) * 60.0
                        if (now_ts - since) >= delay_sec:
                            self._room_presence_away[rid] = True
                            setback = float(room.get("presence_setback_delta", 1.5))
                            r_info["presence_away"] = True
                            r_info["state"] = "presence_eco"
                            for d in r_devs:
                                if adjusted[d]["on"]:
                                    new_t = max(frost_temp, round((adjusted[d]["temp"] - setback) * 2) / 2)
                                    adjusted[d]["temp"] = new_t
                                    adjusted[d]["slot_key"] = f"{adjusted[d]['slot_key']}:pres"
            else:
                self._room_unoccupied_since.pop(rid, None)
                self._room_presence_away[rid] = False

            _rov = self._room_overrides.get(rid)
            has_room_ov = bool(_rov and float(_rov.get("until", 0)) > now_ts) or self.get_room_boost(rid, now_ts) is not None
            if r_info["presence_away"] or has_room_ov or r_temp is None or self._is_secondary_only_room(room):
                self._room_smart_status[rid] = r_info
                continue

            primary_dev = r_devs[0]
            cur_slot = adjusted[primary_dev]

            # 2. Optimal Start
            if opt_start_en:
                nxt = self.schedule.find_next_slot_change(primary_dev, now_local, max_lookahead_min=opt_start_max)
                if nxt and nxt["direction"] == "up" and nxt["next_on"]:
                    deficit = max(0.0, float(nxt["next_temp"]) - r_temp)
                    if deficit >= 0.3:
                        needed_min = int(math.ceil((deficit / max(0.2, heat_rate)) * 60.0))
                        lead_min = max(5, min(opt_start_max, needed_min))
                        if nxt["minutes_until"] <= lead_min:
                            r_info["optimal_start_active"] = True
                            r_info["lead_min"] = lead_min
                            r_info["state"] = "optimal_start"
                            for d in r_devs:
                                adjusted[d]["on"] = True
                                adjusted[d]["temp"] = max(adjusted[d]["temp"], nxt["next_temp"])
                                adjusted[d]["slot_key"] = f"{adjusted[d]['slot_key']}:opt_start"

            # 3. Optimal Stop
            if opt_stop_en and not r_info["optimal_start_active"] and cur_slot["on"]:
                nxt = self.schedule.find_next_slot_change(primary_dev, now_local, max_lookahead_min=opt_stop_max)
                if nxt and nxt["direction"] == "down":
                    mins_left = float(nxt["minutes_until"])
                    projected_drop = cool_rate * (mins_left / 60.0)
                    projected_temp = r_temp - projected_drop
                    floor_ok = (cur_slot["temp"] - 0.5) if nxt["next_on"] else max(frost_temp + 0.5, cur_slot["temp"] - 0.8)
                    if projected_temp >= floor_ok and mins_left <= opt_stop_max:
                        r_info["optimal_stop_active"] = True
                        r_info["lead_min"] = int(round(mins_left))
                        r_info["state"] = "optimal_stop"
                        for d in r_devs:
                            if not nxt["next_on"]:
                                adjusted[d]["on"] = False
                            else:
                                adjusted[d]["temp"] = min(adjusted[d]["temp"], nxt["next_temp"])
                            adjusted[d]["slot_key"] = f"{adjusted[d]['slot_key']}:opt_stop"

            # 4. Passive Solar Gain Guard
            if (
                solar_gain_en
                and r_info["state"] == "normal"
                and cur_slot["on"]
                and not rm_m.get("any_heating", False)
                and delta_30m is not None
                and delta_30m >= 0.25
                and (cur_slot["temp"] - r_temp) <= 0.4
            ):
                r_info["passive_solar_active"] = True
                r_info["state"] = "solar_gain_hold"
                for d in r_devs:
                    adjusted[d]["temp"] = max(frost_temp, round((cur_slot["temp"] - 0.5) * 2) / 2)
                    adjusted[d]["slot_key"] = f"{adjusted[d]['slot_key']}:solar_gain"

            # 5. PV Forecast Solar Wait
            if (
                fc_wait_en
                and r_info["state"] == "normal"
                and cur_slot["on"]
                and strong_pv_soon
                and 0.0 < (cur_slot["temp"] - r_temp) <= fc_wait_delta
            ):
                r_info["forecast_solar_wait"] = True
                r_info["state"] = "forecast_solar_wait"
                for d in r_devs:
                    adjusted[d]["temp"] = max(frost_temp, round((r_temp - 0.2) * 2) / 2)
                    adjusted[d]["slot_key"] = f"{adjusted[d]['slot_key']}:fc_wait"

            # 6. Pre-Cold Thermal Storage
            if (
                fc_preheat_en
                and r_info["state"] == "normal"
                and cur_slot["on"]
                and pv_surplus_now
                and cold_snap_coming
            ):
                r_info["forecast_preheat"] = True
                r_info["state"] = "forecast_preheat"
                for d in r_devs:
                    adjusted[d]["temp"] = min(26.0, round((cur_slot["temp"] + fc_preheat_delta) * 2) / 2)
                    adjusted[d]["slot_key"] = f"{adjusted[d]['slot_key']}:fc_preheat"

            self._room_smart_status[rid] = r_info

        return adjusted

    def _calc_weather_comp_target(
        self,
        outdoor_temp: float | None,
        slots: dict[str, dict[str, Any]],
        frost_info: dict[str, Any],
    ) -> float | None:
        """Calculates optimal hydronic flow/buffer target from outdoor weather curve + room feedback."""
        if not bool(self.cfg.get(CONF_WEATHER_COMP_ENABLED, DEFAULT_WEATHER_COMP_ENABLED)):
            self._weather_comp_target = None
            return None
        t_out_hi = float(self.cfg.get(CONF_WC_OUTDOOR_HIGH, DEFAULT_WC_OUTDOOR_HIGH))
        t_flow_lo = float(self.cfg.get(CONF_WC_FLOW_LOW, DEFAULT_WC_FLOW_LOW))
        t_out_lo = float(self.cfg.get(CONF_WC_OUTDOOR_LOW, DEFAULT_WC_OUTDOOR_LOW))
        t_flow_hi = float(self.cfg.get(CONF_WC_FLOW_HIGH, DEFAULT_WC_FLOW_HIGH))
        gain = float(self.cfg.get(CONF_WC_ROOM_FEEDBACK_GAIN, DEFAULT_WC_ROOM_FEEDBACK_GAIN))

        if outdoor_temp is None or abs(t_out_hi - t_out_lo) < 1.0:
            base = (t_flow_lo + t_flow_hi) / 2.0
        else:
            ratio = (t_out_hi - outdoor_temp) / (t_out_hi - t_out_lo)
            ratio = max(0.0, min(1.0, ratio))
            base = t_flow_lo + ratio * (t_flow_hi - t_flow_lo)

        max_deficit = 0.0
        for dev_id, sl in slots.items():
            if sl.get("on") and dev_id in frost_info and frost_info[dev_id].get("temp") is not None:
                diff = float(sl["temp"]) - float(frost_info[dev_id]["temp"])
                if diff > max_deficit:
                    max_deficit = diff
        feedback = min(5.0, max(0.0, max_deficit * gain))
        lo_bound = min(t_flow_lo, t_flow_hi)
        hi_bound = max(t_flow_lo, t_flow_hi) + 5.0
        target = round(max(lo_bound, min(hi_bound, base + feedback)) * 2) / 2
        self._weather_comp_target = target
        return target

    def _classify_electric_power_source(
        self,
        pv_watts: float,
        load_watts: float,
        soc: float,
    ) -> tuple[str, int, str]:
        """Classifies real electrical power source for active AC/A2W operation -> (tag, pv_pct, backup)."""
        pv_w = max(0.0, float(pv_watts or 0.0))
        load_w = max(0.0, float(load_watts or 0.0))
        if load_w > 10.0:
            real_cov_pct = min(100.0, (pv_w / load_w) * 100.0)
        else:
            real_cov_pct = 100.0 if pv_w >= 250.0 else 0.0

        has_pv = bool(self.subsystems.get(CONF_HAS_PV) and self.cfg.get(CONF_PV_POWER))
        has_batt = bool(self.subsystems.get(CONF_HAS_BATTERY) and self.cfg.get(CONF_BATTERY_SOC))
        soc_stop = float(self.cfg.get(CONF_SOC_STOP, DEFAULT_SOC_STOP))
        batt_supplying = bool(has_batt and float(soc) > (soc_stop + 1.0))
        backup = "battery" if batt_supplying else "grid"

        if has_pv and pv_w >= 250.0 and real_cov_pct >= 95.0:
            tag = "electric_pv_free"
        elif has_pv and pv_w >= 250.0 and real_cov_pct >= 10.0:
            tag = "electric_pv_partial"
        elif batt_supplying:
            tag = "electric_battery"
        else:
            tag = "electric_grid"

        return tag, int(round(real_cov_pct)), backup

    def _record_timeline_point(
        self,
        now_ts: float,
        mode: str,
        eco_standby: bool,
        pv_stage: int,
        electric_source: str | None = None,
        pv_pct: int | None = None,
        soc: float | None = None,
        backup: str | None = None,
    ) -> None:
        """Records compressed 24h operating mode timeline segments for the SCADA visual bar."""
        if mode == MODE_FANCOIL and eco_standby:
            effective_tag = "pump_eco_standby"
        elif electric_source is not None:
            effective_tag = electric_source
        else:
            effective_tag = mode
        cutoff = now_ts - 86400.0
        self._timeline_24h = [
            seg for seg in self._timeline_24h if float(seg.get("end", 0)) >= cutoff
        ]
        if self._timeline_24h:
            last = self._timeline_24h[-1]
            same_tag = last.get("tag") == effective_tag
            same_sub = (
                (last.get("backup") == backup if effective_tag == "electric_pv_partial" else True)
                if electric_source is not None
                else (int(last.get("pv_stage", 0)) == int(pv_stage))
            )
            if same_tag and same_sub and (now_ts - float(last.get("end", 0))) <= 180.0:
                last["end"] = round(now_ts, 0)
                if pv_pct is not None:
                    last["pv_pct"] = int(pv_pct)
                if soc is not None:
                    last["soc"] = int(round(float(soc)))
                if backup is not None and effective_tag == "electric_pv_partial":
                    last["backup"] = backup
                return
        seg_entry: dict[str, Any] = {
            "start": round(now_ts, 0),
            "end": round(now_ts, 0),
            "mode": mode,
            "tag": effective_tag,
            "pv_stage": int(pv_stage),
        }
        if electric_source is not None:
            if pv_pct is not None:
                seg_entry["pv_pct"] = int(pv_pct)
            if soc is not None:
                seg_entry["soc"] = int(round(float(soc)))
            if backup is not None and effective_tag == "electric_pv_partial":
                seg_entry["backup"] = backup
        self._timeline_24h.append(seg_entry)
        if len(self._timeline_24h) > 288:
            self._timeline_24h = self._timeline_24h[-288:]

    async def _async_update_data(self) -> dict[str, Any]:
        now = time.monotonic()
        now_ts = time.time()
        now_local = dt_util.now()
        today_str = now_local.date().isoformat()
        self._dry_run_actions = []

        subs = infer_subsystems(self.cfg)
        self.subsystems = subs

        has_buffer = subs[CONF_HAS_BUFFER]
        has_fancoils = subs[CONF_HAS_FANCOILS]
        has_acs = subs[CONF_HAS_ACS]
        has_pv = subs[CONF_HAS_PV]
        has_battery = subs[CONF_HAS_BATTERY]
        has_solar_thermal = subs[CONF_HAS_SOLAR_THERMAL]
        has_a2w = subs[CONF_HAS_A2W]
        has_gas = subs[CONF_HAS_GAS]
        has_direct_electric = subs[CONF_HAS_DIRECT_ELECTRIC]
        has_gas_convector = subs[CONF_HAS_GAS_CONVECTOR]

        fancoils: list[str] = list(self.cfg.get(CONF_FANCOILS, [])) if has_fancoils else []
        acs: list[str] = self.schedule.get_ordered_acs() if has_acs else []
        direct_electrics: list[str] = self.schedule.get_ordered_direct_electrics() if has_direct_electric else []
        gas_convectors: list[str] = list(self.cfg.get(CONF_GAS_CONVECTORS, [])) if has_gas_convector else []
        all_devices = fancoils + acs + direct_electrics + gas_convectors

        # Ensure startup snapshot & legacy automation takeover when active
        if self.automation_enabled:
            if self._startup_snapshot is None and not self.dry_run:
                self._capture_startup_snapshot()
            await self._async_takeover_legacy_automations()

        buffer_entity = self.cfg.get(CONF_BUFFER_TEMP) if has_buffer else None
        flow_entity = self.cfg.get(CONF_FLOW_TEMP) if (has_buffer or has_fancoils or has_a2w or has_gas) else None
        return_entity = self.cfg.get(CONF_RETURN_TEMP) if (has_buffer or has_fancoils) else None
        pump_id: str | None = self.cfg.get(CONF_PUMP_SWITCH) if (has_buffer or has_fancoils) else None
        pv_entity = self.cfg.get(CONF_PV_POWER) if has_pv else None
        load_entity = self.cfg.get(CONF_LOAD_POWER) if (has_pv or self.cfg.get(CONF_DC_INVERTER_BETA_ENABLED)) else None
        soc_entity = self.cfg.get(CONF_BATTERY_SOC) if has_battery else None
        batt_power_entity = self.cfg.get(CONF_BATTERY_POWER) if has_battery else None

        buffer_temp = self._get_float(buffer_entity)
        flow_temp = self._get_float(flow_entity)
        return_temp = self._get_float(return_entity)
        outdoor_temp, outdoor_temp_source = self._get_outdoor_temp()
        pv_watts = (self._get_float(pv_entity) or 0.0) if pv_entity else 0.0
        load_watts = (self._get_float(load_entity) or 0.0) if load_entity else 0.0
        raw_soc = self._get_float(soc_entity) if soc_entity else None
        soc = raw_soc if raw_soc is not None else 0.0
        raw_batt_power = self._get_float(batt_power_entity) if batt_power_entity else None
        batt_power_invert = bool(self.cfg.get(CONF_BATTERY_POWER_INVERT, DEFAULT_BATTERY_POWER_INVERT))
        battery_power_watts: float | None = None
        battery_state: str = "idle"
        battery_power_estimated: bool = False
        if has_battery:
            if raw_batt_power is not None:
                norm_w = -raw_batt_power if batt_power_invert else raw_batt_power
                battery_power_watts = round(norm_w, 0)
                battery_power_estimated = False
                if norm_w >= 50.0:
                    battery_state = "charging"
                elif norm_w <= -50.0:
                    battery_state = "discharging"
                else:
                    battery_state = "idle"
            else:
                battery_power_estimated = True
                est_surplus = (pv_watts - load_watts) if (has_pv and pv_entity) else 0.0
                if est_surplus >= 80.0 and (raw_soc is None or raw_soc < 99.0):
                    battery_power_watts = round(est_surplus, 0)
                    battery_state = "charging"
                else:
                    battery_power_watts = 0.0
                    battery_state = "idle"

        frost_temp = max(16.0, float(self.cfg.get(CONF_FROST_TEMP, DEFAULT_FROST_TEMP)))
        window_open_delay = min(600.0, max(0.0, float(self.cfg.get(CONF_WINDOW_DELAY_SEC, DEFAULT_WINDOW_OPEN_DELAY_SEC))))
        window_close_delay = min(600.0, max(0.0, float(self.cfg.get(CONF_WINDOW_CLOSE_DELAY_SEC, DEFAULT_WINDOW_CLOSE_DELAY_SEC))))
        manual_override_sec = max(0.0, float(self.cfg.get(CONF_MANUAL_OVERRIDE_MIN, DEFAULT_MANUAL_OVERRIDE_MIN)) * 60.0)
        summer_cutoff = float(self.cfg.get(CONF_SUMMER_CUTOFF, DEFAULT_SUMMER_CUTOFF))
        ac_away_target = float(self.cfg.get(CONF_AC_AWAY_TARGET, DEFAULT_AC_AWAY_TARGET))

        slots = {dev: self.schedule.resolve_device_slot(dev, now_local) for dev in all_devices}
        frost_info = self._update_frost_states(all_devices, frost_temp)
        indoor_temp = self._get_indoor_temp(frost_info)
        self._update_window_states(all_devices, now, window_open_delay, window_close_delay)

        # Passive self-learning Schedule Recorder (runs even when paused or dry-run)
        if await self.learner.async_record_tick(
            now_local, now_ts, all_devices, self._window_paused, self._to_room_target
        ):
            self._log_decision("learning_completed", {"samples": self.learner.state.get("total_samples", 0)})

        # Detect manual edits on wall thermostats & heating devices
        self._detect_manual_overrides(all_devices, acs, ac_away_target, now, now_ts, manual_override_sec)

        cycle_week, cycle_day = self.schedule.get_cycle_position(now_local.date())
        active_special = self.schedule.get_active_special(now_local)
        boost_active = self.is_boost_active(now_ts) and self.automation_enabled
        self._prune_expired_room_boosts(now_ts)
        boost_dual_source = bool(self.cfg.get(CONF_BOOST_DUAL_SOURCE, DEFAULT_BOOST_DUAL_SOURCE))

        if pump_id:
            pump_state = self.hass.states.get(pump_id)
            pump_currently_on = pump_state is not None and pump_state.state == "on"
            if pump_currently_on:
                self._last_pump_run_ts = now_ts
        else:
            pump_currently_on = True

        any_fc_frost = any(frost_info[fc]["frost"] for fc in fancoils)

        # Startup & transient sensor grace period (prevents false red Sensor Fault spikes while Zigbee2MQTT/ESP boots)
        sensor_grace_sec = max(90.0, float(self.cfg.get(CONF_STARTUP_GRACE_SEC, DEFAULT_STARTUP_GRACE_SEC)))
        in_boot_grace = (now - self._started_at_mono) < sensor_grace_sec
        if buffer_temp is not None:
            self._last_valid_buffer_temp = (now, buffer_temp)
        elif self._last_valid_buffer_temp is not None and (now - self._last_valid_buffer_temp[0]) < 90.0:
            buffer_temp = self._last_valid_buffer_temp[1]
        if return_temp is not None:
            self._last_valid_return_temp = (now, return_temp)
        elif self._last_valid_return_temp is not None and (now - self._last_valid_return_temp[0]) < 90.0:
            return_temp = self._last_valid_return_temp[1]

        # Sensor fault ONLY when a configured buffer sensor stays unavailable beyond grace window
        buffer_fault = bool(buffer_entity) and buffer_temp is None
        return_fault = bool(return_entity) and return_temp is None
        if buffer_fault or (bool(buffer_entity) and return_fault):
            if self._sensor_fault_since_mono is None:
                self._sensor_fault_since_mono = now
            fault_elapsed = now - self._sensor_fault_since_mono
            if in_boot_grace or fault_elapsed < 90.0:
                _LOGGER.debug(
                    "Buffer/return sensor still initializing (boot_grace=%s, elapsed=%.0fs); holding standby.",
                    in_boot_grace, fault_elapsed,
                )
                self.current_mode = MODE_STANDBY
                return self._build_status(
                    slots, frost_info, buffer_temp, return_temp, indoor_temp, outdoor_temp,
                    pv_watts, load_watts, soc, 0.0, 0.0, bool(pump_id and pump_currently_on), False,
                    cycle_week, cycle_day, active_special, sensor_fault=False,
                    outdoor_temp_source=outdoor_temp_source, circuits_live=[],
                    room_active_targets={}, room_active_sources={}, now_ts=now_ts,
                )
            _LOGGER.warning("Configured buffer or return temperature sensor unavailable; holding last safe state.")
            self.current_mode = MODE_SENSOR_FAULT
            self._log_decision("sensor_fault", level="error")
            return self._build_status(
                slots, frost_info, buffer_temp, return_temp, indoor_temp, outdoor_temp,
                pv_watts, load_watts, soc, 0.0, 0.0, bool(pump_id and pump_currently_on), False,
                cycle_week, cycle_day, active_special, sensor_fault=True,
                outdoor_temp_source=outdoor_temp_source, circuits_live=[],
                room_active_targets={}, room_active_sources={}, now_ts=now_ts,
            )
        else:
            self._sensor_fault_since_mono = None

        # Read new v1.6.0 subsystem sensors & parameters
        indoor_humidity = self._get_float(self.cfg.get(CONF_INDOOR_HUMIDITY))
        solar_thermal_live = await self._async_update_solar_thermal(
            has_solar_thermal, buffer_temp, self.control_mode != CONTROL_MODE_PAUSED
        )

        # A2W Heat Pump telemetry & config (supports dedicated own_buffer thermometer)
        a2w_coupling = self.cfg.get(CONF_A2W_COUPLING, DEFAULT_A2W_COUPLING)
        a2w_climate = self.cfg.get(CONF_A2W_CLIMATE) if has_a2w else None
        a2w_switch = self.cfg.get(CONF_A2W_SWITCH) if has_a2w else None
        a2w_flow = self._get_float(self.cfg.get(CONF_A2W_FLOW)) if has_a2w else None
        a2w_return = self._get_float(self.cfg.get(CONF_A2W_RETURN)) if has_a2w else None
        a2w_power = self._get_float(self.cfg.get(CONF_A2W_POWER)) if has_a2w else None
        a2w_own_buf = self._get_float(self.cfg.get(CONF_A2W_BUFFER)) if has_a2w else None
        a2w_bivalent = float(self.cfg.get(CONF_A2W_BIVALENT, DEFAULT_A2W_BIVALENT))
        a2w_buf_target = float(self.cfg.get(CONF_A2W_BUFFER_TARGET, DEFAULT_A2W_BUFFER_TARGET))
        a2w_pv_boost = float(self.cfg.get(CONF_A2W_PV_BOOST_DELTA, DEFAULT_A2W_PV_BOOST_DELTA))
        a2w_cool_enabled = bool(self.cfg.get(CONF_A2W_COOLING_ENABLED, DEFAULT_A2W_COOLING_ENABLED))
        a2w_cool_min_flow = float(self.cfg.get(CONF_A2W_COOL_MIN_FLOW, DEFAULT_A2W_COOL_MIN_FLOW))
        a2w_dew_margin = float(self.cfg.get(CONF_A2W_DEW_POINT_MARGIN, DEFAULT_A2W_DEW_POINT_MARGIN))

        # Gas Boiler telemetry & config (supports dedicated own_buffer thermometer)
        gas_coupling = self.cfg.get(CONF_GAS_COUPLING, DEFAULT_GAS_COUPLING)
        gas_climate = self.cfg.get(CONF_GAS_CLIMATE) if has_gas else None
        gas_switch = self.cfg.get(CONF_GAS_SWITCH) if has_gas else None
        gas_flow = self._get_float(self.cfg.get(CONF_GAS_FLOW)) if has_gas else None
        gas_return = self._get_float(self.cfg.get(CONF_GAS_RETURN)) if has_gas else None
        gas_own_buf = self._get_float(self.cfg.get(CONF_GAS_BUFFER)) if has_gas else None
        gas_buf_min = float(self.cfg.get(CONF_GAS_BUFFER_MIN, DEFAULT_GAS_BUFFER_MIN))
        gas_buf_max = float(self.cfg.get(CONF_GAS_BUFFER_MAX, DEFAULT_GAS_BUFFER_MAX))

        # Summer Standby vs Active Summer HVAC Cooling
        auto_summer_cooling = bool(self.cfg.get(CONF_AUTO_SUMMER_COOLING, DEFAULT_AUTO_SUMMER_COOLING))
        cool_start_temp = float(self.cfg.get(CONF_COOLING_OUTDOOR_START, DEFAULT_COOLING_OUTDOOR_START))

        if auto_summer_cooling and self.schedule.active_season == SEASON_SUMMER and outdoor_temp is not None:
            if not self._auto_cooling_active and outdoor_temp >= cool_start_temp:
                self._auto_cooling_active = True
            elif self._auto_cooling_active and outdoor_temp <= (cool_start_temp - 1.5):
                self._auto_cooling_active = False
        else:
            self._auto_cooling_active = False

        cooling_mode_active = (
            self.control_mode != CONTROL_MODE_PAUSED
            and (self.control_mode == CONTROL_MODE_COOL or self._auto_cooling_active)
            and (has_acs or (has_a2w and a2w_cool_enabled))
        )

        if outdoor_temp is not None:
            if not self._summer_standby and outdoor_temp >= summer_cutoff:
                self._summer_standby = True
            elif self._summer_standby and outdoor_temp <= (summer_cutoff - 1.5):
                self._summer_standby = False

        # Pump anti-seize
        antiseize_enabled = bool(self.cfg.get(CONF_PUMP_ANTISEIZE, True)) and bool(pump_id)
        if self._antiseize_started_at is not None:
            if (now - self._antiseize_started_at) >= 120:
                self._antiseize_started_at = None
                await self._set_switch(pump_id, False)
                pump_currently_on = False
            else:
                await self._set_switch(pump_id, True)
                pump_currently_on = True
        elif (
            antiseize_enabled
            and not pump_currently_on
            and (now_ts - self._last_pump_run_ts) >= (7 * 86400)
            and now_local.hour == 12
        ):
            _LOGGER.info("Starting weekly 2-minute pump anti-seize exercise.")
            self._antiseize_started_at = now
            await self._set_switch(pump_id, True)
            pump_currently_on = True

        buf_min = float(self.cfg.get(CONF_BUFFER_MIN, DEFAULT_BUFFER_MIN))
        buf_max_safety = float(self.cfg.get(CONF_BUFFER_MAX_SAFETY, DEFAULT_BUFFER_MAX_SAFETY))
        ret_min = float(self.cfg.get(CONF_RETURN_MIN, DEFAULT_RETURN_MIN))
        pump_auto_shutoff = bool(self.cfg.get(CONF_PUMP_AUTO_SHUTOFF, DEFAULT_PUMP_AUTO_SHUTOFF))

        pv_cov_pct = float(self.cfg.get(CONF_PV_COVERAGE_PCT, DEFAULT_PV_COVERAGE_PCT))
        ac_unit_watts = float(self.cfg.get(CONF_AC_UNIT_WATTS, DEFAULT_AC_UNIT_WATTS))
        pv_start_delay = float(self.cfg.get(CONF_PV_START_DELAY, DEFAULT_PV_START_DELAY))
        pv_stop_delay = float(self.cfg.get(CONF_PV_STOP_DELAY, DEFAULT_PV_STOP_DELAY))
        ac_stagger_sec = float(self.cfg.get(CONF_AC_STAGGER_SEC, DEFAULT_AC_STAGGER_SEC))
        soc_start = float(self.cfg.get(CONF_SOC_START, DEFAULT_SOC_START))
        soc_stop = float(self.cfg.get(CONF_SOC_STOP, DEFAULT_SOC_STOP))
        solar_pauses_fancoil = bool(self.cfg.get(CONF_SOLAR_PAUSES_FANCOIL, True))
        solar_min_out_enabled = bool(
            self.cfg.get(CONF_SOLAR_PAUSE_MIN_OUTDOOR_ENABLED, DEFAULT_SOLAR_PAUSE_MIN_OUTDOOR_ENABLED)
        )
        solar_min_out_temp = float(
            self.cfg.get(CONF_SOLAR_PAUSE_MIN_OUTDOOR_TEMP, DEFAULT_SOLAR_PAUSE_MIN_OUTDOOR_TEMP)
        )
        if solar_pauses_fancoil and solar_min_out_enabled and outdoor_temp is not None:
            if not self._solar_pause_blocked_by_cold and outdoor_temp < solar_min_out_temp:
                self._solar_pause_blocked_by_cold = True
                self._log_decision("solar_pause_blocked_cold", {
                    "outdoor": outdoor_temp,
                    "limit": solar_min_out_temp,
                })
            elif self._solar_pause_blocked_by_cold and outdoor_temp >= (solar_min_out_temp + 1.0):
                self._solar_pause_blocked_by_cold = False
        else:
            self._solar_pause_blocked_by_cold = False

        effective_solar_pauses_fancoil = solar_pauses_fancoil and (not self._solar_pause_blocked_by_cold)

        normal_heating_allowed = (
            self.control_mode != CONTROL_MODE_PAUSED
            and not self._summer_standby
            and not cooling_mode_active
        )

        outdoor_bivalent = float(self.cfg.get(CONF_OUTDOOR_BIVALENT, DEFAULT_OUTDOOR_BIVALENT))
        indoor_min_temp = float(self.cfg.get(CONF_INDOOR_MIN_TEMP, DEFAULT_INDOOR_MIN_TEMP))
        away_start_hour = int(self.cfg.get(CONF_AWAY_START_HOUR, DEFAULT_AWAY_START_HOUR))
        away_delta_t = float(self.cfg.get(CONF_AWAY_BUFFER_DELTA, DEFAULT_AWAY_BUFFER_DELTA))
        away_only_below_biv = bool(self.cfg.get(CONF_AWAY_ONLY_BELOW_BIVALENT, False))
        min_run_sec = float(self.cfg.get(CONF_AC_MIN_RUN_MIN, DEFAULT_AC_MIN_RUN_MIN)) * 60.0
        min_off_sec = float(self.cfg.get(CONF_AC_MIN_OFF_MIN, DEFAULT_AC_MIN_OFF_MIN)) * 60.0

        # 0/A. Buffer overheat protection
        if buffer_temp is not None:
            if not self._buffer_overheat and buffer_temp >= buf_max_safety:
                self._buffer_overheat = True
                self._log_decision("buffer_overheat", {"temp": buffer_temp}, level="error")
            elif self._buffer_overheat and buffer_temp <= (buf_max_safety - 4.0):
                self._buffer_overheat = False
        else:
            self._buffer_overheat = False

        # 1. Battery discharge hysteresis (strict latch: once <= soc_stop, locked OFF until >= soc_start)
        if has_battery and soc_entity:
            self._update_battery_discharge_latch(raw_soc, soc_start, soc_stop)
        else:
            self._battery_can_discharge = False

        # Compute per-room dew points (used ONLY for central A2W cooling condensation guard)
        room_dew_points: dict[str, float] = {}
        for room in self.schedule.get_rooms():
            r_t = self._get_float(room.get("room_temp_sensor"))
            if r_t is None:
                for d in room.get("devices", []):
                    if d in frost_info and frost_info[d].get("temp") is not None:
                        r_t = frost_info[d]["temp"]
                        break
            r_h = self._get_float(room.get("room_humidity_sensor"))
            if r_h is None:
                r_h = indoor_humidity
            dp = self._calc_dew_point(r_t, r_h)
            if dp is not None:
                room_dew_points[room["id"]] = dp

        indoor_dew_point = self._calc_dew_point(indoor_temp, indoor_humidity)
        max_cooling_dew_point = max(room_dew_points.values()) if room_dew_points else indoor_dew_point
        safe_min_cool_flow = (
            max(a2w_cool_min_flow, round(max_cooling_dew_point + a2w_dew_margin, 1))
            if max_cooling_dew_point is not None
            else a2w_cool_min_flow
        )

        # Effective A2W cooling water temp for dew-point check (flow sensor -> own_buffer fallback -> main_buffer fallback)
        a2w_cool_water_temp = (
            a2w_flow
            if a2w_flow is not None
            else (
                a2w_own_buf
                if a2w_coupling == COUPLING_OWN_BUFFER
                else (buffer_temp if a2w_coupling == COUPLING_MAIN_BUFFER else None)
            )
        )

        room_active_targets: dict[str, float] = {}
        room_active_sources: dict[str, list[str]] = {}
        device_active_targets: dict[str, float] = {}
        device_active_modes: dict[str, str] = {}
        circuits_live: list[dict[str, Any]] = []
        circuits = self.schedule.get_circuits() if (has_fancoils or has_buffer or has_a2w or has_gas) else []
        enabled_circuits = [c for c in circuits if c.get("enabled")]
        pump_running = pump_currently_on
        any_fancoil_heating = False
        buffer_delta_t = 0.0
        current_pv_pct = 0.0
        a2w_active_now = False
        a2w_pv_boost_active = False
        gas_active_now = False
        active_hydronic_source: str | None = None
        passive_gas_live: list[dict[str, Any]] = []

        # v2.0.0 Pure Energy-Saving Slot Adjustments (Room Presence, Optimal Start/Stop, Passive Solar, Forecast)
        _eff_room_supply = flow_temp if (flow_temp is not None and flow_temp >= 28.0) else (
            (buffer_temp - self._effective_hx_drop(bool(flow_entity))) if buffer_temp is not None else None
        )
        slots = self._apply_v2_smart_slot_adjustments(
            slots, now_local, now_ts, frost_temp, frost_info,
            outdoor_temp, pv_watts, load_watts, pv_cov_pct, cooling_mode_active,
            supply_temp=_eff_room_supply,
        )
        wc_target = self._calc_weather_comp_target(outdoor_temp, slots, frost_info)
        if wc_target is not None:
            a2w_buf_target = wc_target
            gas_buf_max = max(gas_buf_min + 3.0, wc_target)

        # ==================================================================
        # BRANCH A: ACTIVE SUMMER HVAC COOLING MODE
        # ==================================================================
        if cooling_mode_active and not self._buffer_overheat:
            self._fire_reminder_active = False
            self._away_active = False
            self._min_temp_active = False
            self._a2w_defrosting = False
            self._a2w_buffer_charging = False
            self._gas_buffer_charging = False

            if has_gas:
                await self._async_set_source_state(gas_climate, gas_switch, "off", None, "gas_cool_off")
            for de_id in direct_electrics:
                await self._apply_switch_or_climate_heater(de_id, False, None, "de_cool_off", now_mono=now, min_switch_sec=0.0, force=True)
            for gc_id in gas_convectors:
                await self._apply_switch_or_climate_heater(gc_id, False, None, "gc_cool_off", now_mono=now, min_switch_sec=0.0, force=True)

            cool_scheduled_acs = [
                ac for ac in acs
                if (
                    slots[ac]["on"]
                    or ((ov := self._get_effective_override(ac, now_ts)[0]) is not None and ov["mode"] == "cool")
                )
                and not self._window_paused.get(ac, False)
            ]

            if has_pv and pv_entity and has_acs and acs:
                supported_ac_count, current_pv_pct = self._compute_pv_stage_capacity(
                    cool_scheduled_acs, pv_watts, load_watts, pv_cov_pct, ac_unit_watts
                )
            else:
                supported_ac_count, current_pv_pct = 0, 0.0

            pv_wait_batt = bool(self.cfg.get(CONF_PV_WAIT_BATTERY_RECHARGE, DEFAULT_PV_WAIT_BATTERY_RECHARGE))
            batt_locked_for_recharge = bool(has_battery and soc_entity and (not self._battery_can_discharge))
            if pv_wait_batt and batt_locked_for_recharge:
                supported_ac_count = 0
            eff_pv_stop_delay = (
                0.0
                if (batt_locked_for_recharge and raw_soc is not None and raw_soc <= soc_stop)
                else (min(pv_stop_delay, 30.0) if batt_locked_for_recharge else pv_stop_delay)
            )

            if has_pv and pv_entity and has_acs and self.control_mode != CONTROL_MODE_COMFORT:
                if not self._pure_pv_active:
                    if supported_ac_count > 0:
                        if self._pv_on_since is None:
                            self._pv_on_since = now
                        elif (now - self._pv_on_since) >= pv_start_delay:
                            self._pure_pv_active = True
                            self._pure_pv_stage = supported_ac_count
                            self._pv_off_since = None
                    else:
                        self._pv_on_since = None
                else:
                    if supported_ac_count > 0:
                        self._pv_off_since = None
                        self._pure_pv_stage = supported_ac_count
                    else:
                        if self._pv_off_since is None:
                            self._pv_off_since = now
                        if (now - self._pv_off_since) >= eff_pv_stop_delay:
                            self._pure_pv_active = False
                            self._pure_pv_stage = 0
                            self._pv_on_since = None
            else:
                self._pure_pv_active = False
                self._pure_pv_stage = 0

            self._battery_heating_active = (
                has_battery
                and bool(soc_entity)
                and has_acs
                and (not self._pure_pv_active)
                and self._battery_can_discharge
                and (raw_soc is not None and raw_soc > soc_stop)
                and (len(cool_scheduled_acs) > 0)
            )

            # Central A2W Dew-Point Condensation Guard (Split ACs are NEVER blocked!)
            if has_a2w and a2w_cool_enabled and a2w_cool_water_temp is not None:
                if not self._dew_point_guard_active and a2w_cool_water_temp < safe_min_cool_flow:
                    self._dew_point_guard_active = True
                    self._log_decision("dew_point_guard_triggered", {
                        "flow": a2w_cool_water_temp,
                        "limit": safe_min_cool_flow,
                    }, level="warn")
                elif self._dew_point_guard_active and a2w_cool_water_temp >= (safe_min_cool_flow + 1.0):
                    self._dew_point_guard_active = False
                    self._log_decision("dew_point_guard_cleared", {"flow": a2w_cool_water_temp})
            else:
                self._dew_point_guard_active = False

            a2w_cool_ready = has_a2w and a2w_cool_enabled and (not self._dew_point_guard_active)
            any_a2w_cool_demand = False
            active_cool_fc_rooms: set[str] = set()

            for circ in circuits:
                cid = circ["id"]
                ctrl = circ.get("control_entity")
                ctrl_type = circ.get("control_type", "valve")
                is_enabled = bool(circ.get("enabled", True))
                allow_cool = bool(circ.get("allow_cooling", False))
                c_devs = [d for d in circ.get("devices", []) if d in slots]
                c_flow_sensor = circ.get("flow_temp_sensor")
                c_ret_sensor = circ.get("return_temp_sensor")
                c_flow = self._get_float(c_flow_sensor) if c_flow_sensor else flow_temp
                c_ret = self._get_float(c_ret_sensor) if c_ret_sensor else return_temp
                c_dt = round(c_flow - c_ret, 1) if (c_flow is not None and c_ret is not None) else None

                c_dew_blocked = False
                if allow_cool and c_flow_sensor and c_flow is not None:
                    c_room_dps = []
                    for d in c_devs:
                        rm_c = self.schedule.get_room_for_device(d)
                        if rm_c and rm_c["id"] in room_dew_points:
                            c_room_dps.append(room_dew_points[rm_c["id"]])
                    c_dp_max = max(c_room_dps) if c_room_dps else max_cooling_dew_point
                    if c_dp_max is not None:
                        c_min_safe = max(a2w_cool_min_flow, round(c_dp_max + a2w_dew_margin, 1))
                        prev_cdg = self._circuit_dew_guards.get(cid, False)
                        if not prev_cdg and c_flow < c_min_safe:
                            self._circuit_dew_guards[cid] = True
                            self._log_decision("dew_point_guard_triggered", {"flow": c_flow, "limit": c_min_safe}, level="warn")
                        elif prev_cdg and c_flow >= (c_min_safe + 1.0):
                            self._circuit_dew_guards[cid] = False
                        c_dew_blocked = self._circuit_dew_guards.get(cid, False)
                else:
                    self._circuit_dew_guards[cid] = False

                if not is_enabled or not allow_cool or c_dew_blocked:
                    if ctrl:
                        await self._set_valve_with_tracking(ctrl, False, now_ts)
                    ctrl_state = self._is_circuit_entity_on(ctrl) if ctrl else False
                    circuits_live.append({
                        "id": cid,
                        "name": circ["name"],
                        "enabled": is_enabled,
                        "allow_cooling": allow_cool,
                        "control_type": ctrl_type,
                        "valve_open_delay_sec": int(circ.get("valve_open_delay_sec", 10)),
                        "is_bypass_circuit": bool(circ.get("is_bypass_circuit", False)),
                        "isolated_for_cooling": (not allow_cool) or c_dew_blocked,
                        "dew_point_guard_active": c_dew_blocked,
                        "control_entity": ctrl,
                        "auto_shutoff": bool(circ.get("auto_shutoff", True)),
                        "demanding": False,
                        "active": bool(ctrl_state),
                        "flow_temp": c_flow,
                        "return_temp": c_ret,
                        "delta_t": c_dt,
                        "devices": list(circ.get("devices", [])),
                    })
                    continue

                c_demand = False
                if a2w_cool_ready:
                    for d in c_devs:
                        if self._window_paused.get(d, False):
                            continue
                        if not self.schedule.get_device_config(d).get("can_cool", False):
                            continue
                        ov, _ = self._get_effective_override(d, now_ts)
                        d_room_c = self.schedule.get_room_for_device(d)
                        d_rb_c = self.get_room_boost(d_room_c["id"] if d_room_c else None, now_ts)
                        if ov is not None:
                            if ov["mode"] == "cool":
                                c_demand = True
                                break
                        elif d_rb_c is not None or boost_active or slots[d]["on"]:
                            c_demand = True
                            break
                if c_demand:
                    any_a2w_cool_demand = True

                if ctrl:
                    if c_demand:
                        await self._set_valve_with_tracking(ctrl, True, now_ts)
                    elif circ.get("auto_shutoff", True):
                        await self._set_valve_with_tracking(ctrl, False, now_ts)

                ctrl_state = self._is_circuit_entity_on(ctrl) if ctrl else c_demand
                circuits_live.append({
                    "id": cid,
                    "name": circ["name"],
                    "enabled": is_enabled,
                    "allow_cooling": allow_cool,
                    "control_type": ctrl_type,
                    "valve_open_delay_sec": int(circ.get("valve_open_delay_sec", 10)),
                    "is_bypass_circuit": bool(circ.get("is_bypass_circuit", False)),
                    "isolated_for_cooling": False,
                    "dew_point_guard_active": False,
                    "control_entity": ctrl,
                    "auto_shutoff": bool(circ.get("auto_shutoff", True)),
                    "demanding": c_demand,
                    "active": ctrl_state if ctrl_state is not None else c_demand,
                    "flow_temp": c_flow,
                    "return_temp": c_ret,
                    "delta_t": c_dt,
                    "devices": list(circ.get("devices", [])),
                })

            for fc in fancoils:
                slot = slots[fc]
                win_paused = self._window_paused.get(fc, False)
                ov, _ = self._get_effective_override(fc, now_ts)
                room = self.schedule.get_room_for_device(fc)
                circ = self.schedule.get_circuit_for_device(fc)
                dev_cfg_c = self.schedule.get_device_config(fc)
                dev_can_cool = bool(dev_cfg_c.get("can_cool", False))
                iso_valve_c = dev_cfg_c.get("isolation_valve") or ""
                circ_dew_blk = bool(circ and self._circuit_dew_guards.get(circ["id"], False))
                circ_allows_cool = True if circ is None else (bool(circ.get("allow_cooling", False)) and not circ_dew_blk)

                if not a2w_cool_ready or not dev_can_cool or not circ_allows_cool or win_paused:
                    await self._apply_climate(fc, "off", None, "fc_cool_blocked", force=False, respect_cooling=False)
                    if iso_valve_c:
                        await self._set_valve_with_tracking(iso_valve_c, False, now_ts)
                    continue

                room_rb_c = self.get_room_boost(room["id"] if room else None, now_ts)
                want_cool = False
                room_target_used: float | None = None
                if ov is not None:
                    want_cool = ov["mode"] == "cool"
                    room_target_used = ov["temp"]
                elif room_rb_c is not None or boost_active:
                    want_cool = True
                    cool_drop = abs(room_rb_c["delta"]) if room_rb_c is not None else abs(self._effective_boost_delta(True))
                    room_target_used = max(16.0, round((slot["temp"] - cool_drop) * 2) / 2)
                elif slot["on"]:
                    want_cool = True
                    room_target_used = slot["temp"]

                if want_cool:
                    fc_room_temp = frost_info.get(fc, {}).get("temp")
                    hyst_needs_cool = self._eval_hysteresis(fc, room_target_used, fc_room_temp, mode="cool", commit=True)
                    if hyst_needs_cool:
                        dev_sp = self._to_device_setpoint(fc, room_target_used)
                        if iso_valve_c:
                            await self._set_valve_with_tracking(iso_valve_c, True, now_ts)
                        await self._apply_climate(fc, "cool", dev_sp, f"fc_cool:{slot['slot_key']}:{dev_sp}", force=False, respect_cooling=False)
                        any_a2w_cool_demand = True
                        any_fancoil_heating = True
                        device_active_modes[fc] = "cool"
                        if room_target_used is not None:
                            device_active_targets[fc] = room_target_used
                        if room:
                            active_cool_fc_rooms.add(room["id"])
                            room_active_sources.setdefault(room["id"], []).append(fc)
                            if room_target_used is not None:
                                room_active_targets[room["id"]] = room_target_used
                    else:
                        await self._apply_climate(fc, "off", None, f"fc_cool_hyst_sat:{slot['slot_key']}", force=False, respect_cooling=False)
                        if iso_valve_c:
                            await self._set_valve_with_tracking(iso_valve_c, False, now_ts)
                        if room:
                            active_cool_fc_rooms.add(room["id"])
                            if room_target_used is not None:
                                room_active_targets[room["id"]] = room_target_used
                else:
                    self._hysteresis_satisfied[fc] = False
                    await self._apply_climate(fc, "off", None, f"fc_cool_off:{slot['slot_key']}", force=False, respect_cooling=False)
                    if iso_valve_c:
                        await self._set_valve_with_tracking(iso_valve_c, False, now_ts)

            if has_a2w:
                if a2w_cool_ready and any_a2w_cool_demand:
                    await self._async_set_source_state(a2w_climate, a2w_switch, "cool", safe_min_cool_flow, "a2w_cool")
                    a2w_active_now = True
                    active_hydronic_source = "a2w"
                else:
                    await self._async_set_source_state(a2w_climate, a2w_switch, "off", None, "a2w_cool_off")
                    a2w_active_now = False

            if pump_id and self._antiseize_started_at is None:
                if a2w_active_now and a2w_coupling == COUPLING_MAIN_BUFFER:
                    await self._set_switch(pump_id, True)
                    pump_running = True
                elif pump_auto_shutoff:
                    await self._set_switch(pump_id, False)
                    pump_running = False

            turned_on_count = 0
            any_ac_cooling = False
            for ac in acs:
                slot = slots[ac]
                win_paused = self._window_paused.get(ac, False)
                ov, _ = self._get_effective_override(ac, now_ts)
                room = self.schedule.get_room_for_device(ac)
                fc_cooling_same_room = bool(room and room["id"] in active_cool_fc_rooms)

                want_on = False
                room_target_used: float | None = None
                cmd_key = ""

                if win_paused:
                    want_on = False
                    cmd_key = "ac_cool_window_off"
                elif fc_cooling_same_room and not self._pure_pv_active and not (((room_rb_ac := self.get_room_boost(room["id"] if room else None, now_ts)) is not None or boost_active) and boost_dual_source):
                    want_on = False
                    cmd_key = "ac_cool_yield_a2w"
                elif ov is not None:
                    want_on = ov["mode"] == "cool"
                    room_target_used = ov["temp"]
                    cmd_key = f"ac_cool_manual:{ov['set_at']}:{ov['mode']}:{room_target_used}"
                elif (room_rb_ac2 := self.get_room_boost(room["id"] if room else None, now_ts)) is not None or boost_active:
                    want_on = True
                    cool_drop = abs(room_rb_ac2["delta"]) if room_rb_ac2 is not None else abs(self._effective_boost_delta(True))
                    room_target_used = max(16.0, round((slot["temp"] - cool_drop) * 2) / 2)
                    cmd_key = f"ac_cool_boost:{room_target_used}"
                elif slot["on"]:
                    want_on = True
                    room_target_used = slot["temp"]
                    cmd_key = f"ac_cool_sched:{slot['slot_key']}"
                else:
                    want_on = False
                    cmd_key = f"ac_cool_off:{slot['slot_key']}"

                dev_target = self._to_device_setpoint(ac, room_target_used) if want_on else None
                if dev_target is not None:
                    cmd_key = f"{cmd_key}:sp={dev_target}"

                if not self._can_ac_change_state(ac, want_on, now, min_run_sec, min_off_sec):
                    continue

                cur_st = self.hass.states.get(ac)
                was_active = cur_st is not None and cur_st.state in ("heat", "cool")
                if want_on and not was_active and turned_on_count > 0 and ac_stagger_sec > 0 and not self.dry_run:
                    await asyncio.sleep(ac_stagger_sec)

                did_turn_on = await self._apply_climate(
                    ac,
                    "cool" if want_on else "off",
                    dev_target,
                    cmd_key,
                    force=False,
                    respect_cooling=False,
                )
                if did_turn_on:
                    self._ac_last_on_ts[ac] = time.monotonic()
                    turned_on_count += 1
                elif not want_on and was_active:
                    self._ac_last_off_ts[ac] = time.monotonic()

                if want_on:
                    any_ac_cooling = True
                    device_active_modes[ac] = "cool"
                    if room_target_used is not None:
                        device_active_targets[ac] = room_target_used
                    await self._apply_ac_fan_mode(ac, now_local)
                    if room:
                        room_active_sources.setdefault(room["id"], []).append(ac)
                        if room_target_used is not None and room["id"] not in room_active_targets:
                            room_active_targets[room["id"]] = room_target_used

            if self._pure_pv_active and any_ac_cooling:
                self.current_mode = MODE_COOLING_PV
            elif self._battery_heating_active and any_ac_cooling:
                self.current_mode = MODE_COOLING_BATTERY
            elif a2w_active_now:
                self.current_mode = MODE_COOLING_A2W
            elif any_ac_cooling:
                self.current_mode = MODE_COOLING_AC
            else:
                self.current_mode = MODE_STANDBY

            if self.current_mode != self._last_reported_mode:
                self._log_decision("mode_changed", {"mode": self.current_mode})
                self._last_reported_mode = self.current_mode

            await self._sync_all_mirror_thermostats(
                all_devices, slots, room_active_targets, room_active_sources,
                device_active_targets, device_active_modes, now_ts,
            )

        # ==================================================================
        # BRANCH B: HEATING & MULTI-SOURCE MODE
        # ==================================================================
        else:
            self._dew_point_guard_active = False

            scheduled_acs = [
                ac for ac in acs
                if (
                    slots[ac]["on"]
                    or ((ov := self._get_effective_override(ac, now_ts)[0]) is not None and ov["mode"] == "heat")
                )
                and not self._is_climate_in_cooling(ac)
                and not self._window_paused.get(ac, False)
            ]

            pump_eco_cfg_enabled = bool(self.cfg.get(CONF_PUMP_ECO_ENABLED, DEFAULT_PUMP_ECO_ENABLED))
            cold_start_margin = max(0.0, float(self.cfg.get(CONF_PUMP_COLD_START_MARGIN, DEFAULT_PUMP_COLD_START_MARGIN)))
            source_fault_timeout_min = int(self.cfg.get(CONF_SOURCE_FAULT_TIMEOUT_MIN, DEFAULT_SOURCE_FAULT_TIMEOUT_MIN))
            source_min_dwell_sec = max(0, int(self.cfg.get(CONF_SOURCE_MIN_DWELL_MIN, DEFAULT_SOURCE_MIN_DWELL_MIN))) * 60.0
            past_startup_grace = (now - self._started_at_mono) >= max(0.0, float(self.cfg.get(CONF_STARTUP_GRACE_SEC, DEFAULT_STARTUP_GRACE_SEC)))

            if past_startup_grace:
                if has_buffer and pump_id:
                    if self._is_entity_unavailable(pump_id):
                        self._mark_source_fault("buffer", "pump_unavailable", now_ts, hard=True, cooldown_sec=300.0)
                    elif self._source_faults.get("buffer", {}).get("hard"):
                        self._source_faults.pop("buffer", None)
                if has_a2w and (a2w_climate or a2w_switch):
                    if (a2w_climate and self._is_entity_unavailable(a2w_climate)) or (a2w_switch and self._is_entity_unavailable(a2w_switch)):
                        self._mark_source_fault("a2w", "entity_unavailable", now_ts, hard=True, cooldown_sec=300.0)
                    elif self._source_faults.get("a2w", {}).get("hard"):
                        self._source_faults.pop("a2w", None)
                if has_gas and (gas_climate or gas_switch):
                    if (gas_climate and self._is_entity_unavailable(gas_climate)) or (gas_switch and self._is_entity_unavailable(gas_switch)):
                        self._mark_source_fault("gas", "entity_unavailable", now_ts, hard=True, cooldown_sec=300.0)
                    elif self._source_faults.get("gas", {}).get("hard"):
                        self._source_faults.pop("gas", None)

            buffer_faulted = self._is_source_faulted("buffer", now_ts)
            a2w_faulted = self._is_source_faulted("a2w", now_ts)
            gas_faulted = self._is_source_faulted("gas", now_ts)

            # v2.2.0: Compute living-space indoor–outdoor ΔT & fresh buffer trend BEFORE evaluating buffer viability
            living_indoor_avg = self._compute_living_indoor_avg(frost_info, indoor_temp)
            outdoor_delta_t = (
                round(max(2.0, float(living_indoor_avg) - float(outdoor_temp)), 1)
                if (living_indoor_avg is not None and outdoor_temp is not None)
                else None
            )
            self._eco_outdoor_delta_t = outdoor_delta_t

            _pre_buf_delta = (
                round(buffer_temp - self._buffer_min_since_stop, 2)
                if (buffer_temp is not None and self._buffer_min_since_stop is not None)
                else 0.0
            )
            buffer_trend, _buffer_rate = self._update_buffer_trend(buffer_temp, now, _pre_buf_delta, away_delta_t)
            buffer_is_cooling = bool(buffer_trend == TREND_COOLING or _buffer_rate <= -0.5)
            buffer_is_rising = bool(buffer_trend == TREND_RISING or (_buffer_rate >= 1.5 and _pre_buf_delta >= 0.3))
            buffer_is_stagnating = bool((not buffer_is_rising) and (not buffer_is_cooling) and buffer_trend == TREND_STAGNATING)
            hx_drop_est = self._effective_hx_drop(bool(flow_entity))

            # Two-Way Buffer Viability Gate: automatic recovery on firing vs. depletion latch on cooling
            self._buffer_viability_reason = "ok"
            if has_buffer and buffer_temp is not None:
                if self._buffer_overheat:
                    self._buffer_depletion_latched = False
                elif self._buffer_depletion_latched:
                    est_lead_proj = min(15.0, max(3.0, float(self._eco_calculated_preheat_min)))
                    proj_flow_rise = buffer_temp + max(0.0, _buffer_rate) * (est_lead_proj / 60.0) - hx_drop_est
                    if buffer_temp >= (buf_min + cold_start_margin + 2.0):
                        self._buffer_depletion_latched = False
                        self._log_decision("buffer_viability_restored", {"buffer": round(buffer_temp, 1), "reason": "recharged"})
                    elif buffer_is_rising and buffer_temp >= buf_min and (
                        buffer_temp >= (buf_min + cold_start_margin)
                        or (proj_flow_rise >= (ret_min + 5.0) and _buffer_rate >= 1.5)
                    ):
                        self._buffer_depletion_latched = False
                        self._log_decision("buffer_viability_restored", {"buffer": round(buffer_temp, 1), "proj_flow": round(proj_flow_rise, 1)})
                    else:
                        self._buffer_viability_reason = "depletion_latch"

                # Cooling branch: never allow -2°C priming overshoot below buf_min on a cooling buffer!
                if (not self._buffer_overheat) and buffer_is_cooling and buffer_temp < buf_min:
                    if not self._buffer_depletion_latched:
                        self._log_decision("buffer_depletion_latched", {"buffer": round(buffer_temp, 1), "rate": _buffer_rate})
                    self._buffer_depletion_latched = True
                    self._buffer_viability_reason = "depletion_latch"
                    self._hydronic_priming = False
                    self._hydronic_primed = False

            eco_managing_warm_buffer = bool(
                pump_eco_cfg_enabled
                and (not self._buffer_depletion_latched)
                and self._eco_state in ("eco_standby", "min_off_hold", "overrun", "preheat", "active_demand")
            )
            # v2.5.1: Only allow -2°C priming dip when buffer is actively RISING (not cooling or stagnating!)
            if self._hydronic_priming and buffer_is_rising:
                buf_threshold = max(20.0, buf_min - 2.0)
            elif self._hydronic_priming:
                buf_threshold = buf_min
            elif (pump_currently_on or eco_managing_warm_buffer or self._hydronic_primed) and not self._buffer_depletion_latched:
                buf_threshold = buf_min
            else:
                buf_threshold = buf_min + cold_start_margin

            main_buffer_ready = (
                has_buffer
                and (not buffer_faulted or self._buffer_overheat)
                and (not self._buffer_depletion_latched or self._buffer_overheat)
                and (
                    buffer_temp is None
                    or self._buffer_overheat
                    or buffer_temp >= buf_threshold
                )
            )
            if has_buffer and not main_buffer_ready and not self._buffer_overheat:
                self._hydronic_priming = False
                self._hydronic_primed = False
                self._priming_started_mono = None
                self._priming_best_return = None
                self._priming_last_progress_mono = None
            buffer_priority_over_battery = bool(
                self.cfg.get(CONF_BUFFER_PRIORITY_OVER_BATTERY, DEFAULT_BUFFER_PRIORITY_OVER_BATTERY)
            )
            pv_allow_partial_staging = bool(
                self.cfg.get(CONF_PV_ALLOW_PARTIAL_STAGING, DEFAULT_PV_ALLOW_PARTIAL_STAGING)
            )
            pv_wait_batt = bool(
                self.cfg.get(CONF_PV_WAIT_BATTERY_RECHARGE, DEFAULT_PV_WAIT_BATTERY_RECHARGE)
            )
            batt_locked_for_recharge = bool(has_battery and soc_entity and (not self._battery_can_discharge))

            if has_pv and pv_entity and has_acs and acs:
                supported_ac_count, current_pv_pct = self._compute_pv_stage_capacity(
                    scheduled_acs, pv_watts, load_watts, pv_cov_pct, ac_unit_watts
                )
                if pv_wait_batt and batt_locked_for_recharge:
                    supported_ac_count = 0
                elif (
                    not pv_allow_partial_staging
                    and main_buffer_ready
                    and len(scheduled_acs) > 1
                    and 0 < supported_ac_count < len(scheduled_acs)
                ):
                    supported_ac_count = 0
            elif has_pv and pv_entity:
                supported_ac_count = 0
                current_pv_pct = round((pv_watts / load_watts) * 100.0, 1) if load_watts > 10 else 0.0
            else:
                supported_ac_count, current_pv_pct = 0, 0.0

            eff_pv_stop_delay = (
                0.0
                if (batt_locked_for_recharge and ((raw_soc is not None and raw_soc <= soc_stop) or pv_wait_batt))
                else (min(pv_stop_delay, 30.0) if batt_locked_for_recharge else pv_stop_delay)
            )

            if not (has_pv and pv_entity and has_acs) or self.control_mode != CONTROL_MODE_AUTO or not normal_heating_allowed:
                self._pure_pv_active = False
                self._pure_pv_stage = 0
                self._pv_on_since = None
                self._pv_off_since = None
            elif not self._pure_pv_active:
                if supported_ac_count > 0:
                    if self._pv_on_since is None:
                        self._pv_on_since = now
                    elif (now - self._pv_on_since) >= pv_start_delay:
                        self._pure_pv_active = True
                        self._pure_pv_stage = supported_ac_count
                        self._pv_off_since = None
                        self._log_decision("pv_stage_on", {"stage": supported_ac_count})
                else:
                    self._pv_on_since = None
            else:
                if supported_ac_count > 0:
                    self._pv_off_since = None
                    if supported_ac_count != self._pure_pv_stage:
                        self._pure_pv_stage = supported_ac_count
                        self._log_decision("pv_stage_on", {"stage": supported_ac_count})
                else:
                    if self._pv_off_since is None:
                        self._pv_off_since = now
                    if (now - self._pv_off_since) >= eff_pv_stop_delay:
                        self._pure_pv_active = False
                        self._pure_pv_stage = 0
                        self._pv_on_since = None
                        self._log_decision("pv_stage_off")

            any_vacation = any(slots[d]["is_vacation"] for d in all_devices)
            fancoil_was_running = (
                bool(fancoils)
                and (
                    (
                        pump_currently_on
                        and (return_temp is None or return_temp >= ret_min or self._buffer_overheat)
                    )
                    or eco_managing_warm_buffer
                    or (pump_eco_cfg_enabled and main_buffer_ready)
                )
                and (buffer_temp is None or buffer_temp >= buf_min or self._buffer_overheat)
            )
            someone_home = self._is_someone_home()
            if outdoor_temp is None:
                is_mild_outside = True
                self._outdoor_is_mild = True
            else:
                if self._outdoor_is_mild is None:
                    self._outdoor_is_mild = outdoor_temp >= outdoor_bivalent
                elif self._outdoor_is_mild and outdoor_temp < outdoor_bivalent:
                    self._outdoor_is_mild = False
                elif (not self._outdoor_is_mild) and outdoor_temp >= (outdoor_bivalent + 1.5):
                    self._outdoor_is_mild = True
                is_mild_outside = self._outdoor_is_mild
            # v2.5.1 Fix 1: Keep true weather is_mild_outside intact (protects auto_away & weather logic);
            # apply BETA saturation bivalent switchover via dedicated effective flag ONLY for heating priority.
            beta_saturation_bivalent_active = bool(
                self.cfg.get(CONF_DC_INVERTER_BETA_ENABLED, DEFAULT_DC_INVERTER_BETA_ENABLED)
                and self.cfg.get(CONF_DC_INVERTER_OPT_SATURATION_BIVALENT, DEFAULT_DC_INVERTER_OPT_SATURATION_BIVALENT)
                and any(
                    bool(self._dc_beta_last_estimates.get(ac, {}).get("saturated"))
                    and float(self._dc_beta_last_estimates.get(ac, {}).get("delta_t") or 0.0) >= 0.4
                    and not bool(self._dc_beta_last_estimates.get(ac, {}).get("defrosting"))
                    for ac in scheduled_acs
                )
            )
            eff_mild_for_prio = is_mild_outside and (not beta_saturation_bivalent_active)

            if fancoil_was_running and buffer_temp is not None:
                self._buffer_min_since_stop = None
                if self._away_active or now_local.hour >= away_start_hour:
                    self.clear_away_for_today()
            else:
                if buffer_temp is not None:
                    if self._buffer_min_since_stop is None:
                        self._buffer_min_since_stop = buffer_temp
                    elif buffer_temp < self._buffer_min_since_stop:
                        self._buffer_min_since_stop = buffer_temp
                    buffer_delta_t = round(buffer_temp - self._buffer_min_since_stop, 2)

                if buffer_temp is not None and buffer_delta_t >= away_delta_t:
                    self.clear_away_for_today()
                elif self._detect_manual_away_override(acs, ac_away_target, now):
                    self.clear_away_for_today()
                elif someone_home is True:
                    if self._away_active:
                        self._away_active = False
                        self._away_applied_at = None
                elif (
                    self.auto_away_enabled
                    and has_acs
                    and not boost_active
                    and (buffer_temp is not None or someone_home is False)
                    and not self._away_active
                    and not self._pure_pv_active
                    and not any_vacation
                    and now_local.hour >= away_start_hour
                    and self._away_suppressed_date != today_str
                    and (not away_only_below_biv or not is_mild_outside)
                ):
                    self._away_active = True
                    self._away_applied_at = now
                    self._log_decision("auto_away_on")

            if not self.auto_away_enabled and self._away_active:
                self._away_active = False
                self._away_applied_at = None

            if buffer_delta_t >= away_delta_t:
                self._buffer_trend = TREND_RISING
                buffer_trend = TREND_RISING

            self._battery_heating_active = (
                has_battery
                and bool(soc_entity)
                and has_acs
                and normal_heating_allowed
                and not boost_active
                and self.control_mode == CONTROL_MODE_AUTO
                and (not self._pure_pv_active)
                and self._battery_can_discharge
                and (raw_soc is not None and raw_soc > soc_stop)
                and (not self._away_active)
                and (not any_vacation)
                and (not self._buffer_overheat)
                and (not (buffer_priority_over_battery and main_buffer_ready))
                and (len(scheduled_acs) > 0)
            )

            solar_priority_active = (
                normal_heating_allowed
                and not boost_active
                and self.control_mode == CONTROL_MODE_AUTO
                and (self._pure_pv_active or self._battery_heating_active)
                and (not self._buffer_overheat)
            )

            fire_rem_enabled = bool(self.cfg.get(CONF_FIRE_REMINDER_ENABLED, True)) and has_buffer
            fire_rem_temp = float(self.cfg.get(CONF_FIRE_REMINDER_BUFFER_TEMP, DEFAULT_FIRE_REMINDER_BUFFER_TEMP))
            fire_rem_start_h = int(self.cfg.get(CONF_FIRE_REMINDER_START_HOUR, DEFAULT_FIRE_REMINDER_START_HOUR))
            fire_rem_end_h = int(self.cfg.get(CONF_FIRE_REMINDER_END_HOUR, DEFAULT_FIRE_REMINDER_END_HOUR))
            fire_rem_mute_solar = bool(self.cfg.get(CONF_FIRE_REMINDER_MUTE_SOLAR, DEFAULT_FIRE_REMINDER_MUTE_SOLAR))
            fire_rem_dying_fire = bool(self.cfg.get(CONF_FIRE_REMINDER_DYING_FIRE, DEFAULT_FIRE_REMINDER_DYING_FIRE))

            if buffer_temp is not None:
                if buffer_temp >= (fire_rem_temp + 10.0):
                    self._buffer_was_warm_recently = True
                elif buffer_temp < (buf_min - 5.0):
                    self._buffer_was_warm_recently = False

            in_fire_rem_window = self._is_hour_in_window(now_local.hour, fire_rem_start_h, fire_rem_end_h)
            buffer_has_usable_heat = (buffer_temp is None) or (buffer_temp >= buf_min)
            solar_thermal_charging_main = (
                solar_thermal_live.get("active", False)
                and solar_thermal_live.get("coupling") == COUPLING_MAIN_BUFFER
            )
            muted_by_solar = (
                fire_rem_mute_solar
                and (
                    (solar_priority_active and (effective_solar_pauses_fancoil or not buffer_has_usable_heat))
                    or solar_thermal_charging_main
                )
            )

            if fire_rem_enabled and buffer_temp is not None:
                if buffer_temp >= (fire_rem_temp + 5.0) or buffer_trend == TREND_RISING or muted_by_solar:
                    self._fire_reminder_active = False
                else:
                    cold_outside = outdoor_temp is not None and outdoor_temp < outdoor_bivalent
                    dying_fire_condition = (
                        fire_rem_dying_fire
                        and self._buffer_was_warm_recently
                        and buffer_trend == TREND_COOLING
                    )
                    if (
                        normal_heating_allowed
                        and in_fire_rem_window
                        and not self._away_active
                        and not any_vacation
                        and buffer_temp < fire_rem_temp
                        and buffer_delta_t < away_delta_t
                        and (cold_outside or dying_fire_condition)
                    ):
                        self._fire_reminder_active = True
                        if (now_ts - self._fire_reminder_sent_ts) >= (6 * 3600):
                            self._fire_reminder_sent_ts = now_ts
                            reason_tag = "dying_fire" if (dying_fire_condition and not cold_outside) else "cold_weather"
                            self._log_decision("fire_reminder", {
                                "buffer": buffer_temp,
                                "outdoor": outdoor_temp if outdoor_temp is not None else "—",
                            }, level="warn")
                            if not self.dry_run and hasattr(self.hass, "bus"):
                                self.hass.bus.async_fire(EVENT_FIRE_REMINDER, {
                                    "buffer_temp": buffer_temp,
                                    "outdoor_temp": outdoor_temp,
                                    "indoor_temp": indoor_temp,
                                    "buffer_trend": buffer_trend,
                                    "reason": reason_tag,
                                })
            else:
                self._fire_reminder_active = False

            allowed_pv_acs: set[str] = (
                set(scheduled_acs[: max(1, self._pure_pv_stage)])
                if self._pure_pv_active and scheduled_acs
                else set()
            )
            all_scheduled_acs_covered_by_solar = (
                self._battery_heating_active
                or (self._pure_pv_active and len(allowed_pv_acs) >= len(scheduled_acs) and len(scheduled_acs) > 0)
            )
            pause_fancoil_for_solar = (
                solar_priority_active
                and effective_solar_pauses_fancoil
                and (not any_fc_frost)
                and all_scheduled_acs_covered_by_solar
            )

            if outdoor_temp is None:
                self._a2w_temp_ok = True
            else:
                if self._a2w_temp_ok is None:
                    self._a2w_temp_ok = outdoor_temp >= a2w_bivalent
                elif self._a2w_temp_ok and outdoor_temp < a2w_bivalent:
                    self._a2w_temp_ok = False
                elif (not self._a2w_temp_ok) and outdoor_temp >= (a2w_bivalent + 1.5):
                    self._a2w_temp_ok = True
            a2w_available = has_a2w and (not a2w_faulted) and bool(self._a2w_temp_ok)
            gas_available = has_gas and (not gas_faulted)

            any_hydronic_demand = False
            if self._buffer_overheat or any_fc_frost:
                any_hydronic_demand = True
            elif normal_heating_allowed and not pause_fancoil_for_solar:
                if fancoils:
                    for fc in fancoils:
                        if not self._can_trigger_pump(fc):
                            continue
                        if self._window_paused.get(fc, False):
                            continue
                        ov, _ = self._get_effective_override(fc, now_ts)
                        fc_rm_h = self.schedule.get_room_for_device(fc)
                        fc_rb_h = self.get_room_boost(fc_rm_h["id"] if fc_rm_h else None, now_ts)
                        if (ov is not None and ov["mode"] == "heat") or (ov is None and (slots[fc]["on"] or boost_active or fc_rb_h is not None)):
                            any_hydronic_demand = True
                            break
                elif enabled_circuits or has_a2w or has_gas:
                    any_hydronic_demand = True

            prio_preset = (
                self.cfg.get(CONF_PRIORITY_MILD, DEFAULT_PRIORITY_MILD)
                if eff_mild_for_prio
                else self.cfg.get(CONF_PRIORITY_COLD, DEFAULT_PRIORITY_COLD)
            )
            prio_order = self._parse_priority_order(prio_preset)

            ac_outranks_hydronic = False
            if self._buffer_overheat:
                active_hydronic_source = "buffer"
            elif normal_heating_allowed and not pause_fancoil_for_solar:
                for src in prio_order:
                    if src == "buffer" and main_buffer_ready and any_hydronic_demand:
                        active_hydronic_source = "buffer"
                        break
                    if src == "a2w" and a2w_available and any_hydronic_demand:
                        active_hydronic_source = "a2w"
                        break
                    if src == "gas" and gas_available and any_hydronic_demand:
                        active_hydronic_source = "gas"
                        break
                    if src == "ac" and has_acs and acs and scheduled_acs and eff_mild_for_prio:
                        ac_outranks_hydronic = True
                        break
            elif any_fc_frost:
                if main_buffer_ready:
                    active_hydronic_source = "buffer"
                elif a2w_available:
                    active_hydronic_source = "a2w"
                elif gas_available:
                    active_hydronic_source = "gas"

            prev_src = self._active_hydronic_source
            if (
                source_min_dwell_sec > 0
                and prev_src is not None
                and active_hydronic_source is not None
                and active_hydronic_source != prev_src
                and not self._buffer_overheat
                and not any_fc_frost
                and not boost_active
                and (now - self._active_hydronic_source_since) < source_min_dwell_sec
            ):
                prev_still_healthy = (
                    (prev_src == "buffer" and main_buffer_ready and not buffer_faulted)
                    or (prev_src == "a2w" and a2w_available)
                    or (prev_src == "gas" and gas_available)
                )
                if prev_still_healthy:
                    active_hydronic_source = prev_src

            if active_hydronic_source != self._active_hydronic_source:
                self._active_hydronic_source = active_hydronic_source
                self._active_hydronic_source_since = now

            # A2W PV Surplus Buffer Pre-Heating (main_buffer OR own_buffer with its own thermometer!)
            a2w_tank_temp = (
                buffer_temp
                if a2w_coupling == COUPLING_MAIN_BUFFER
                else (a2w_own_buf if a2w_coupling == COUPLING_OWN_BUFFER else None)
            )
            pv_surplus_for_a2w = (
                has_pv
                and bool(pv_entity)
                and has_a2w
                and a2w_available
                and a2w_coupling in (COUPLING_MAIN_BUFFER, COUPLING_OWN_BUFFER)
                and a2w_pv_boost > 0
                and normal_heating_allowed
                and not self._buffer_overheat
                and current_pv_pct >= pv_cov_pct
                and pv_watts >= 600.0
            )
            if pv_surplus_for_a2w and a2w_tank_temp is not None:
                boost_cap = min(65.0, buf_max_safety - 5.0, a2w_buf_target + a2w_pv_boost)
                if a2w_tank_temp < (boost_cap - 1.5):
                    a2w_pv_boost_active = True

            if has_a2w:
                if not normal_heating_allowed and not any_fc_frost:
                    pass
                elif self._buffer_overheat:
                    await self._async_set_source_state(a2w_climate, a2w_switch, "off", None, "a2w_overheat_off")
                    self._a2w_buffer_charging = False
                elif active_hydronic_source == "a2w" or a2w_pv_boost_active:
                    if a2w_coupling == COUPLING_DIRECT:
                        await self._async_set_source_state(a2w_climate, a2w_switch, "heat", wc_target, "a2w_direct")
                        a2w_active_now = True
                    else:
                        tgt = (
                            min(65.0, buf_max_safety - 5.0, a2w_buf_target + a2w_pv_boost)
                            if a2w_pv_boost_active
                            else a2w_buf_target
                        )
                        if a2w_tank_temp is None:
                            self._a2w_buffer_charging = True
                        elif a2w_tank_temp >= (tgt + 0.5):
                            self._a2w_buffer_charging = False
                        elif a2w_tank_temp <= (tgt - 3.0) or (a2w_pv_boost_active and a2w_tank_temp < (tgt - 1.5)):
                            self._a2w_buffer_charging = True
                        if self._a2w_buffer_charging:
                            await self._async_set_source_state(a2w_climate, a2w_switch, "heat", tgt, "a2w_buf_heat")
                            a2w_active_now = True
                        else:
                            await self._async_set_source_state(a2w_climate, a2w_switch, "off", None, "a2w_buf_idle")
                else:
                    await self._async_set_source_state(a2w_climate, a2w_switch, "off", None, "a2w_standby_off")
                    self._a2w_buffer_charging = False

                a2w_running_hw = a2w_active_now or (
                    a2w_climate and (ast_ := self.hass.states.get(a2w_climate)) is not None and ast_.state == "heat"
                )
                self._a2w_defrosting = bool(
                    a2w_running_hw
                    and a2w_flow is not None
                    and a2w_return is not None
                    and a2w_flow < (a2w_return - 0.5)
                )
            else:
                self._a2w_defrosting = False

            gas_tank_temp = (
                buffer_temp
                if gas_coupling == COUPLING_MAIN_BUFFER
                else (gas_own_buf if gas_coupling == COUPLING_OWN_BUFFER else None)
            )
            if has_gas:
                if not normal_heating_allowed and not any_fc_frost:
                    pass
                elif self._buffer_overheat:
                    await self._async_set_source_state(gas_climate, gas_switch, "off", None, "gas_overheat_off")
                    self._gas_buffer_charging = False
                elif active_hydronic_source == "gas":
                    if gas_coupling == COUPLING_DIRECT:
                        await self._async_set_source_state(gas_climate, gas_switch, "heat", wc_target, "gas_direct")
                        gas_active_now = True
                    else:
                        if gas_tank_temp is None:
                            self._gas_buffer_charging = True
                        elif gas_tank_temp >= gas_buf_max:
                            self._gas_buffer_charging = False
                        elif gas_tank_temp <= gas_buf_min:
                            self._gas_buffer_charging = True
                        if self._gas_buffer_charging:
                            await self._async_set_source_state(gas_climate, gas_switch, "heat", gas_buf_max, "gas_buf_heat")
                            gas_active_now = True
                        else:
                            await self._async_set_source_state(gas_climate, gas_switch, "off", None, "gas_buf_idle")
                else:
                    await self._async_set_source_state(gas_climate, gas_switch, "off", None, "gas_standby_off")
                    self._gas_buffer_charging = False

            if has_a2w:
                a2w_probe = a2w_flow if a2w_flow is not None else (a2w_own_buf if a2w_coupling == COUPLING_OWN_BUFFER else (flow_temp if flow_temp is not None else buffer_temp))
                a2w_ready_t = min(a2w_buf_target - 3.0, ret_min) if a2w_coupling != COUPLING_DIRECT else ret_min
                if self._update_source_heat_watchdog(
                    "a2w", a2w_active_now and past_startup_grace, a2w_probe, a2w_ready_t,
                    source_fault_timeout_min, now_ts, defrosting=self._a2w_defrosting,
                ):
                    await self._async_set_source_state(a2w_climate, a2w_switch, "off", None, "a2w_fault_off")
                    a2w_active_now = False
                    a2w_available = False
                    if active_hydronic_source == "a2w":
                        active_hydronic_source = "gas" if gas_available else ("buffer" if main_buffer_ready else None)
            if has_gas:
                gas_probe = gas_flow if gas_flow is not None else (gas_own_buf if gas_coupling == COUPLING_OWN_BUFFER else (flow_temp if flow_temp is not None else buffer_temp))
                gas_ready_t = min(gas_buf_min, ret_min) if gas_coupling != COUPLING_DIRECT else ret_min
                if self._update_source_heat_watchdog(
                    "gas", gas_active_now and past_startup_grace, gas_probe, gas_ready_t,
                    source_fault_timeout_min, now_ts, defrosting=False,
                ):
                    await self._async_set_source_state(gas_climate, gas_switch, "off", None, "gas_fault_off")
                    gas_active_now = False
                    gas_available = False
                    if active_hydronic_source == "gas":
                        active_hydronic_source = "a2w" if a2w_available else ("buffer" if main_buffer_ready else None)

            hydronic_supply_ready = False
            if active_hydronic_source == "a2w":
                if a2w_coupling == COUPLING_DIRECT:
                    hydronic_supply_ready = a2w_active_now
                elif a2w_coupling == COUPLING_OWN_BUFFER:
                    hydronic_supply_ready = (a2w_own_buf is None) or (a2w_own_buf >= buf_min) or a2w_active_now
                else:
                    hydronic_supply_ready = main_buffer_ready or a2w_active_now
            elif active_hydronic_source == "gas":
                if gas_coupling == COUPLING_DIRECT:
                    hydronic_supply_ready = gas_active_now
                elif gas_coupling == COUPLING_OWN_BUFFER:
                    hydronic_supply_ready = (gas_own_buf is None) or (gas_own_buf >= buf_min) or gas_active_now
                else:
                    hydronic_supply_ready = main_buffer_ready or gas_active_now
            elif not has_buffer and not has_a2w and not has_gas:
                hydronic_supply_ready = True
            elif has_buffer:
                hydronic_supply_ready = main_buffer_ready
            else:
                hydronic_supply_ready = False

            circuit_demands: dict[str, bool] = {}
            circuit_pump_demands: dict[str, bool] = {}
            circuit_returns: dict[str, float | None] = {}
            for circ in enabled_circuits:
                cid = circ["id"]
                c_ret_sensor = circ.get("return_temp_sensor")
                c_ret = self._get_float(c_ret_sensor) if c_ret_sensor else return_temp
                circuit_returns[cid] = c_ret
                c_devs = [d for d in circ.get("devices", []) if d in slots]
                if self._buffer_overheat:
                    demand = True
                    pump_demand = True
                elif any(frost_info.get(d, {}).get("frost") for d in c_devs):
                    demand = hydronic_supply_ready
                    pump_demand = hydronic_supply_ready
                elif not normal_heating_allowed or pause_fancoil_for_solar or not hydronic_supply_ready or ac_outranks_hydronic:
                    demand = False
                    pump_demand = False
                elif c_devs:
                    demand = False
                    pump_demand = False
                    for d in c_devs:
                        if self._window_paused.get(d, False):
                            continue
                        ov, _ = self._get_effective_override(d, now_ts)
                        d_room_t = frost_info.get(d, {}).get("temp")
                        d_needs = False
                        d_target_eval: float | None = None
                        if ov is not None:
                            if ov["mode"] == "heat" and self._eval_hysteresis(d, ov["temp"], d_room_t, mode="heat", commit=False):
                                d_needs = True
                                d_target_eval = ov["temp"]
                        elif (d_room_b := self.schedule.get_room_for_device(d)) and (d_rb_b := self.get_room_boost(d_room_b["id"], now_ts)):
                            b_t = min(30.0, round((slots[d]["temp"] + abs(d_rb_b["delta"])) * 2) / 2)
                            if self._eval_hysteresis(d, b_t, d_room_t, mode="heat", commit=False):
                                d_needs = True
                                d_target_eval = b_t
                        elif boost_active:
                            b_t = min(30.0, round((slots[d]["temp"] + abs(self._boost_delta)) * 2) / 2)
                            if self._eval_hysteresis(d, b_t, d_room_t, mode="heat", commit=False):
                                d_needs = True
                                d_target_eval = b_t
                        elif slots[d]["on"] and self._eval_hysteresis(d, slots[d]["temp"], d_room_t, mode="heat", commit=False):
                            d_needs = True
                            d_target_eval = slots[d]["temp"]
                        # v2.5.2: For valved circuits/fancoils, close valve when emitter is satisfied (fan OFF/idle at target)
                        if d_needs and self._is_hydronic_emitter_valve_satisfied(d, d_target_eval, d_room_t, commit=False):
                            d_needs = False
                        if d_needs:
                            demand = True
                            if self._can_trigger_pump(d):
                                pump_demand = True
                else:
                    # Empty circuit without any valve/pump actuator (e.g. capped/future manifold port) is passive/idle
                    demand = bool(circ.get("control_entity"))
                    pump_demand = demand
                circuit_demands[cid] = demand
                circuit_pump_demands[cid] = pump_demand

            circ_assigned_fcs = {d for c in enabled_circuits for d in c.get("devices", [])}
            unassigned_fcs = [fc for fc in fancoils if fc not in circ_assigned_fcs]

            def _fc_wants_heat_now(fc_id: str) -> bool:
                if self._buffer_overheat or frost_info.get(fc_id, {}).get("frost"):
                    return True
                if not normal_heating_allowed or pause_fancoil_for_solar or ac_outranks_hydronic:
                    return False
                if self._window_paused.get(fc_id, False):
                    return False
                ov_f, _ = self._get_effective_override(fc_id, now_ts)
                d_rt = frost_info.get(fc_id, {}).get("temp")
                tgt_f: float | None = None
                wants = False
                if ov_f is not None:
                    wants = ov_f["mode"] == "heat"
                    tgt_f = ov_f.get("temp")
                else:
                    rm_f = self.schedule.get_room_for_device(fc_id)
                    if rm_f and (rb_f := self.get_room_boost(rm_f["id"], now_ts)) is not None:
                        wants = True
                        tgt_f = min(30.0, round((slots[fc_id]["temp"] + abs(rb_f["delta"])) * 2) / 2)
                    elif boost_active:
                        wants = True
                        tgt_f = min(30.0, round((slots[fc_id]["temp"] + abs(self._boost_delta)) * 2) / 2)
                    elif slots[fc_id]["on"]:
                        wants = True
                        tgt_f = slots[fc_id]["temp"]
                if wants and self._is_hydronic_emitter_valve_satisfied(fc_id, tgt_f, d_rt, commit=False):
                    return False
                return wants

            unassigned_fc_demand = any(_fc_wants_heat_now(fc) and (self._can_trigger_pump(fc) or self._buffer_overheat or frost_info.get(fc, {}).get('frost')) for fc in unassigned_fcs)
            # Free unvalved path exists if any unassigned emitter has no isolation valve, OR any enabled circuit has no valve and at least one unvalved emitter (or no emitters)
            has_free_unvalved_loop = any(
                not (self.schedule.get_device_config(fc).get("isolation_valve") or "")
                for fc in unassigned_fcs
            ) or any(
                (not c.get("control_entity"))
                and (
                    bool(c.get("is_bypass_circuit", False))
                    or (
                        bool(c.get("devices"))
                        and any(not (self.schedule.get_device_config(d).get("isolation_valve") or "") for d in c.get("devices", []))
                    )
                )
                for c in enabled_circuits
            )

            using_independent_source = (
                (active_hydronic_source == "a2w" and a2w_coupling != COUPLING_MAIN_BUFFER)
                or (active_hydronic_source == "gas" and gas_coupling != COUPLING_MAIN_BUFFER)
            )

            # v2.2.0: Pre-evaluate Pump Eco demand, upcoming need & buffer cooling feasibility BEFORE pipe priming!
            _pre_eco_mode = str(self.cfg.get(CONF_PUMP_ECO_MODE, DEFAULT_PUMP_ECO_MODE))
            _pre_eco_manual = int(self.cfg.get(CONF_PUMP_ECO_PREHEAT_MIN, DEFAULT_PUMP_ECO_PREHEAT_MIN))
            _pre_eco_min_run_m = max(2, int(self.cfg.get(CONF_PUMP_ECO_MIN_RUN_MIN, DEFAULT_PUMP_ECO_MIN_RUN_MIN)))
            self._eco_calculated_preheat_min = self._compute_eco_preheat_lead_min(
                _pre_eco_mode, _pre_eco_manual, buffer_temp, return_temp, ret_min,
                flow_temp=flow_temp, outdoor_delta_t=outdoor_delta_t, pump_running=pump_currently_on,
            )
            self._eco_next_heat_in_min, self._eco_next_heat_label = self._find_upcoming_hydronic_need(
                fancoils, slots, frost_info, now_local, now_ts
            )
            _pre_solar_paused_fcs = (
                {
                    fc for fc in fancoils
                    if (not frost_info[fc]["frost"])
                    and any(self._devices_share_space(fc, pv_ac) for pv_ac in allowed_pv_acs)
                }
                if (solar_priority_active and effective_solar_pauses_fancoil and self._pure_pv_active and allowed_pv_acs)
                else set()
            )
            _pre_eco_real, _pre_eco_urgent, _pre_eco_cnt = self._eval_pump_eco_room_demand(
                fancoils, enabled_circuits, circuit_pump_demands, slots, frost_info, boost_active, now_ts,
                solar_paused_fancoils=_pre_solar_paused_fcs,
            )
            self._eco_real_demand_count = _pre_eco_cnt

            _buf_near_cutoff_cooling = bool(
                has_buffer
                and not using_independent_source
                and buffer_temp is not None
                and buffer_is_cooling
                and buffer_temp < (buf_min + cold_start_margin)
            )
            _buf_rem_min = (
                ((buffer_temp - buf_min) / abs(_buffer_rate)) * 60.0
                if (has_buffer and not using_independent_source and buffer_temp is not None and buffer_is_cooling and _buffer_rate <= -0.5)
                else 999.0
            )
            _proj_flow_now = (
                float(flow_temp)
                if (pump_currently_on and flow_temp is not None)
                else ((float(buffer_temp) - hx_drop_est) if buffer_temp is not None else None)
            )
            _preheat_viable = True
            _priming_start_viable = True
            _buf_stagnant_low = bool(
                has_buffer
                and not using_independent_source
                and buffer_temp is not None
                and buffer_is_stagnating
                and not self._buffer_overheat
                and (
                    buffer_temp < (buf_min + max(2.0, cold_start_margin))
                    or (_proj_flow_now is not None and _proj_flow_now < (ret_min + 3.0))
                )
            )
            if has_buffer and not using_independent_source and buffer_temp is not None and (buffer_is_cooling or buffer_is_stagnating) and not self._buffer_overheat:
                _needed_preheat_m = float(self._eco_calculated_preheat_min) + float(_pre_eco_min_run_m)
                _needed_prime_m = float(self._eco_calculated_preheat_min) + max(5.0, float(_pre_eco_min_run_m) * 0.5)
                if _buf_near_cutoff_cooling or _buf_stagnant_low or _buf_rem_min < _needed_preheat_m or (_proj_flow_now is not None and _proj_flow_now < (ret_min + 3.0)):
                    _preheat_viable = False
                    if self._buffer_viability_reason == "ok":
                        self._buffer_viability_reason = "stagnant_low_margin" if _buf_stagnant_low else "insufficient_margin"
                if _buf_near_cutoff_cooling or _buf_stagnant_low or _buf_rem_min < _needed_prime_m or (_proj_flow_now is not None and _proj_flow_now < (ret_min + 3.0)):
                    _priming_start_viable = False
                    if self._buffer_viability_reason == "ok":
                        self._buffer_viability_reason = "stagnant_low_margin" if _buf_stagnant_low else "insufficient_margin"

            _pre_eco_preheat_due = bool(
                pump_eco_cfg_enabled
                and _preheat_viable
                and self._eco_next_heat_in_min is not None
                and self._eco_next_heat_in_min <= self._eco_calculated_preheat_min
            )
            _prime_demand_ok = (
                bool(any_fc_frost or _pre_eco_real or _pre_eco_urgent or _pre_eco_preheat_due)
                if pump_eco_cfg_enabled
                else bool(any_hydronic_demand)
            )

            # Live stall guard while priming on a cooling buffer
            if self._hydronic_priming and return_temp is not None:
                if self._priming_started_mono is None:
                    self._priming_started_mono = now
                    self._priming_best_return = float(return_temp)
                    self._priming_last_progress_mono = now
                elif self._priming_best_return is None or float(return_temp) >= (self._priming_best_return + 0.2):
                    self._priming_best_return = float(return_temp)
                    self._priming_last_progress_mono = now

                priming_elapsed = now - self._priming_started_mono
                stall_elapsed = now - (self._priming_last_progress_mono or self._priming_started_mono)
                if (
                    has_buffer
                    and not using_independent_source
                    and buffer_temp is not None
                    and (buffer_is_cooling or buffer_is_stagnating)
                    and buffer_temp < (buf_min + 3.0)
                    and priming_elapsed >= 180.0
                    and (
                        stall_elapsed >= 180.0
                        or (flow_temp is not None and flow_temp < (ret_min + 2.5))
                    )
                ):
                    self._hydronic_priming = False
                    self._hydronic_primed = False
                    self._buffer_depletion_latched = True
                    self._buffer_viability_reason = "priming_stalled"
                    self._priming_started_mono = None
                    self._priming_best_return = None
                    self._priming_last_progress_mono = None
                    hydronic_supply_ready = False
                    main_buffer_ready = False
                    self._log_decision("buffer_priming_stalled", {
                        "buffer": round(buffer_temp, 1),
                        "return": round(return_temp, 1),
                        "flow": round(flow_temp, 1) if flow_temp is not None else None,
                    })

            has_circuit_pumps = any(c.get("control_entity") and c.get("control_type") == "pump" for c in enabled_circuits)
            need_global_cold_prime = bool(
                (pump_id or has_circuit_pumps)
                and hydronic_supply_ready
                and _prime_demand_ok
                and not self._buffer_overheat
                and normal_heating_allowed
                and not pause_fancoil_for_solar
                and not ac_outranks_hydronic
                and return_temp is not None
                and not self._hydronic_primed
                and (
                    self._hydronic_priming
                    or (return_temp < ret_min and _priming_start_viable)
                )
            )
            _hot_flow_primed = bool(
                self._hydronic_priming
                and self._priming_started_mono is not None
                and (now - self._priming_started_mono) >= 30.0
                and flow_temp is not None
                and flow_temp >= max(ret_min + 8.0, 42.0)
                and return_temp is not None
                and return_temp >= (ret_min - 4.0)
            )
            if need_global_cold_prime and (return_temp >= ret_min or _hot_flow_primed) and (not has_buffer or buffer_temp is None or buffer_temp >= buf_min):
                self._hydronic_priming = False
                self._hydronic_primed = True
                self._priming_started_mono = None
                self._priming_best_return = None
                self._priming_last_progress_mono = None
                self._log_decision("pump_pipe_priming_done", {"return": round(return_temp, 1), "buffer": round(buffer_temp, 1) if buffer_temp is not None else None})
                need_global_cold_prime = False
            elif need_global_cold_prime:
                if not self._hydronic_priming:
                    self._hydronic_priming = True
                    self._priming_started_mono = now
                    self._priming_best_return = float(return_temp)
                    self._priming_last_progress_mono = now
                    self._log_decision("pump_pipe_priming_start", {"buffer": round(buffer_temp, 1) if buffer_temp is not None else None, "return": round(return_temp, 1)})
            else:
                if self._hydronic_priming:
                    self._hydronic_priming = False
                    self._priming_started_mono = None
                    self._priming_best_return = None
                    self._priming_last_progress_mono = None
                if _buf_near_cutoff_cooling and return_temp is not None and return_temp < ret_min and not self._hydronic_primed and not self._buffer_overheat:
                    self._buffer_depletion_latched = True
                    if self._buffer_viability_reason == "ok":
                        self._buffer_viability_reason = "insufficient_margin"
                    hydronic_supply_ready = False
                    main_buffer_ready = False
                elif hydronic_supply_ready and not self._hydronic_priming and (return_temp is None or return_temp >= ret_min):
                    self._hydronic_primed = True

            # Pre-open valve-type circuits & per-emitter TRVs using EACH VALVE'S INDIVIDUAL OPENING DELAY!
            # Series path delay = max(circuit_valve_rem, emitter_trv_rem); Parallel paths = min across open paths!
            valve_circuits = [c for c in enabled_circuits if c.get("control_entity") and c.get("control_type", "valve") != "pump"]
            any_valve_circuit_demanding = any(
                circuit_pump_demands.get(c["id"], False) or (pump_currently_on and circuit_demands.get(c["id"], False))
                for c in valve_circuits
            )
            need_bypass_relief = bool(
                (self._hydronic_priming or self._buffer_overheat or (pump_currently_on and not has_free_unvalved_loop and not any_valve_circuit_demanding))
                and not has_free_unvalved_loop
            )
            path_remaining_delays: list[float] = []

            for circ in valve_circuits:
                cid = circ["id"]
                ctrl = circ.get("control_entity")
                c_delay = float(circ.get("valve_open_delay_sec", DEFAULT_VALVE_OPEN_DELAY_SEC))
                is_bp = bool(circ.get("is_bypass_circuit", False))
                c_wants_open_now = circuit_pump_demands.get(cid, False) or (pump_currently_on and circuit_demands.get(cid, False))
                prime_needs_this_circ = self._hydronic_priming and (c_wants_open_now or is_bp or (not has_free_unvalved_loop and not any_valve_circuit_demanding))
                demanding_v = (
                    c_wants_open_now
                    or prime_needs_this_circ
                    or self._buffer_overheat
                    or (is_bp and need_bypass_relief)
                )
                if normal_heating_allowed or self._buffer_overheat or any_fc_frost:
                    if demanding_v:
                        await self._set_valve_with_tracking(ctrl, True, now_ts)
                        c_rem = self._valve_remaining_delay_sec(ctrl, now_ts, c_delay)
                        c_devs = [d for d in circ.get("devices", []) if d in slots]
                        if not c_devs:
                            path_remaining_delays.append(c_rem)
                        else:
                            em_rems: list[float] = []
                            for d in c_devs:
                                d_wants = _fc_wants_heat_now(d) or self._hydronic_priming or self._buffer_overheat or (is_bp and need_bypass_relief)
                                if not d_wants:
                                    continue
                                d_cfg = self.schedule.get_device_config(d)
                                iv_d = d_cfg.get("isolation_valve") or ""
                                if iv_d:
                                    iv_delay = float(d_cfg.get("isolation_valve_delay_sec", DEFAULT_VALVE_OPEN_DELAY_SEC))
                                    await self._set_valve_with_tracking(iv_d, True, now_ts)
                                    em_rems.append(self._valve_remaining_delay_sec(iv_d, now_ts, iv_delay))
                                else:
                                    em_rems.append(0.0)
                            if em_rems:
                                # Series: circuit valve + fastest demanding emitter on this circuit
                                path_remaining_delays.append(max(c_rem, min(em_rems)))
                            else:
                                path_remaining_delays.append(c_rem)
                    elif circ.get("auto_shutoff", True) and not pump_currently_on:
                        await self._set_valve_with_tracking(ctrl, False, now_ts)

            # Also handle emitter-level isolation valves on unvalved circuits or unassigned emitters
            for fc in fancoils:
                fc_circ = self.schedule.get_circuit_for_device(fc)
                if fc_circ is not None and fc_circ.get("control_entity"):
                    continue  # Already handled above (or handled in pump circuit loop below)
                d_cfg = self.schedule.get_device_config(fc)
                iv_f = d_cfg.get("isolation_valve") or ""
                if not iv_f:
                    continue
                fc_iso_can_open = _fc_wants_heat_now(fc) and (self._can_trigger_pump(fc) or pump_currently_on or frost_info.get(fc, {}).get('frost'))
                if fc_iso_can_open or (self._hydronic_priming and not has_free_unvalved_loop and not any_valve_circuit_demanding) or self._buffer_overheat:
                    iv_delay = float(d_cfg.get("isolation_valve_delay_sec", DEFAULT_VALVE_OPEN_DELAY_SEC))
                    await self._set_valve_with_tracking(iv_f, True, now_ts)
                    path_remaining_delays.append(self._valve_remaining_delay_sec(iv_f, now_ts, iv_delay))

            min_valve_wait_sec = (
                0.0
                if (has_free_unvalved_loop or not path_remaining_delays or self._buffer_overheat)
                else min(path_remaining_delays)
            )
            valves_ready_for_pump = min_valve_wait_sec <= 0.0
            if not valves_ready_for_pump and hydronic_supply_ready:
                self._schedule_valve_wakeup(min_valve_wait_sec)

            if pump_id and self._antiseize_started_at is None:
                any_circuit_or_fc_demand = (
                    (any(circuit_pump_demands.values()) or unassigned_fc_demand)
                    if enabled_circuits
                    else (
                        any_fc_frost
                        or (
                            normal_heating_allowed
                            and not pause_fancoil_for_solar
                            and not ac_outranks_hydronic
                            and (
                                not fancoils
                                or any(_fc_wants_heat_now(fc) and self._can_trigger_pump(fc) for fc in fancoils)
                            )
                        )
                    )
                )

                pump_eco_enabled = bool(self.cfg.get(CONF_PUMP_ECO_ENABLED, DEFAULT_PUMP_ECO_ENABLED))
                pump_eco_mode = str(self.cfg.get(CONF_PUMP_ECO_MODE, DEFAULT_PUMP_ECO_MODE))
                pump_eco_preheat_min = int(self.cfg.get(CONF_PUMP_ECO_PREHEAT_MIN, DEFAULT_PUMP_ECO_PREHEAT_MIN))
                pump_eco_min_run_sec = max(120, int(self.cfg.get(CONF_PUMP_ECO_MIN_RUN_MIN, DEFAULT_PUMP_ECO_MIN_RUN_MIN)) * 60)
                pump_eco_min_off_sec = max(120, int(self.cfg.get(CONF_PUMP_ECO_MIN_OFF_MIN, DEFAULT_PUMP_ECO_MIN_OFF_MIN)) * 60)
                pump_eco_overrun_sec = max(0, int(self.cfg.get(CONF_PUMP_ECO_OVERRUN_MIN, DEFAULT_PUMP_ECO_OVERRUN_MIN)) * 60)

                # Track pump state transitions for anti-short-cycle timers & midnight reset for saved time
                if self._eco_saved_date != today_str:
                    self._eco_saved_date = today_str
                    self._eco_saved_sec_today = 0.0
                dt_eco_tick = min(120.0, max(0.0, now_ts - self._eco_last_tick_ts)) if self._eco_last_tick_ts > 0 else 0.0
                self._eco_last_tick_ts = now_ts

                if self._eco_prev_pump_on is None:
                    self._eco_prev_pump_on = pump_currently_on
                    if pump_currently_on:
                        self._eco_last_pump_on_ts = now_ts
                    else:
                        self._eco_last_pump_off_ts = now_ts - pump_eco_min_off_sec
                elif pump_currently_on and not self._eco_prev_pump_on:
                    self._eco_last_pump_on_ts = now_ts
                    self._eco_prev_pump_on = True
                elif not pump_currently_on and self._eco_prev_pump_on:
                    self._eco_last_pump_off_ts = now_ts
                    self._eco_prev_pump_on = False

                self._eco_overrun_rem_min = 0
                self._eco_min_off_rem_min = 0
                eco_real_demand, eco_urgent_demand, eco_demand_cnt = _pre_eco_real, _pre_eco_urgent, _pre_eco_cnt

                # Absolute safety & existing priority layer FIRST (Eco NEVER overrides safety!)
                if self._buffer_overheat:
                    await self._set_switch(pump_id, True)
                    pump_running = True
                    self._eco_state = "bypass_safety" if pump_eco_enabled else "disabled"
                elif not normal_heating_allowed and not any_fc_frost:
                    self._eco_state = "inactive" if pump_eco_enabled else "disabled"
                elif not using_independent_source and buffer_temp is not None and (not main_buffer_ready):
                    if pump_auto_shutoff or self._buffer_depletion_latched:
                        await self._set_switch(pump_id, False)
                        pump_running = False
                    self._hydronic_priming = False
                    self._hydronic_primed = False
                    self._eco_state = ("depletion_latch" if self._buffer_depletion_latched else "buffer_cold") if pump_eco_enabled else "disabled"
                elif pause_fancoil_for_solar or ac_outranks_hydronic:
                    if pump_auto_shutoff:
                        await self._set_switch(pump_id, False)
                        pump_running = False
                    self._hydronic_priming = False
                    self._eco_state = "solar_paused" if pump_eco_enabled else "disabled"
                elif not valves_ready_for_pump:
                    if pump_currently_on:
                        pump_running = True
                    else:
                        pump_running = False
                    self._eco_state = "pipe_priming" if self._hydronic_priming else ("preheat" if pump_eco_enabled else "disabled")
                elif not pump_eco_enabled:
                    self._eco_state = "disabled"
                    if hydronic_supply_ready and (any_circuit_or_fc_demand or self._hydronic_priming):
                        await self._set_switch(pump_id, True)
                        pump_running = True
                    elif pump_auto_shutoff and enabled_circuits and not any_circuit_or_fc_demand:
                        await self._set_switch(pump_id, False)
                        pump_running = False
                elif hydronic_supply_ready:
                    if self._hydronic_priming:
                        await self._set_switch(pump_id, True)
                        pump_running = True
                        self._eco_state = "pipe_priming"
                        if not self._eco_prev_pump_on:
                            self._eco_last_pump_on_ts = now_ts
                            self._eco_prev_pump_on = True
                    else:
                        # Normal Pump Eco Gate active
                        preheat_needed = (
                            _preheat_viable
                            and self._eco_next_heat_in_min is not None
                            and self._eco_next_heat_in_min <= self._eco_calculated_preheat_min
                        )
                        prev_eco_state = self._eco_state

                        if any_fc_frost or eco_urgent_demand:
                            self._eco_last_demand_ts = now_ts
                            await self._set_switch(pump_id, True)
                            pump_running = True
                            self._eco_state = "active_demand"
                        elif eco_real_demand:
                            self._eco_last_demand_ts = now_ts
                            if pump_currently_on:
                                await self._set_switch(pump_id, True)
                                pump_running = True
                                self._eco_state = "active_demand"
                            else:
                                off_elapsed = now_ts - self._eco_last_pump_off_ts
                                if off_elapsed >= pump_eco_min_off_sec:
                                    await self._set_switch(pump_id, True)
                                    pump_running = True
                                    self._eco_state = "active_demand"
                                else:
                                    self._eco_min_off_rem_min = max(1, int(round((pump_eco_min_off_sec - off_elapsed) / 60.0)))
                                    pump_running = False
                                    self._eco_state = "min_off_hold"
                        elif preheat_needed:
                            await self._set_switch(pump_id, True)
                            pump_running = True
                            self._eco_state = "preheat"
                            if prev_eco_state != "preheat":
                                self._log_decision("pump_eco_preheat", {
                                    "lead": self._eco_calculated_preheat_min,
                                    "in_min": self._eco_next_heat_in_min,
                                })
                        else:
                            if pump_currently_on:
                                run_elapsed = now_ts - self._eco_last_pump_on_ts
                                overrun_elapsed = (now_ts - self._eco_last_demand_ts) if self._eco_last_demand_ts > 0 else pump_eco_overrun_sec
                                rem_run = max(0.0, pump_eco_min_run_sec - run_elapsed)
                                rem_over = max(0.0, pump_eco_overrun_sec - overrun_elapsed)
                                rem_total = max(rem_run, rem_over)
                                if rem_total > 0.0:
                                    await self._set_switch(pump_id, True)
                                    pump_running = True
                                    self._eco_overrun_rem_min = max(1, int(round(rem_total / 60.0)))
                                    self._eco_state = "overrun"
                                else:
                                    await self._set_switch(pump_id, False)
                                    pump_running = False
                                    self._eco_last_pump_off_ts = now_ts
                                    self._eco_prev_pump_on = False
                                    self._eco_state = "eco_standby"
                                    if prev_eco_state != "eco_standby":
                                        self._log_decision("pump_eco_standby")
                            else:
                                pump_running = False
                                self._eco_state = "eco_standby"
                                if any_circuit_or_fc_demand and dt_eco_tick > 0:
                                    self._eco_saved_sec_today += dt_eco_tick
                                    self._eco_saved_sec_total += dt_eco_tick

                        # Sync pump transition timestamps if Eco just switched pump ON
                        if pump_running and not self._eco_prev_pump_on:
                            self._eco_last_pump_on_ts = now_ts
                            self._eco_prev_pump_on = True
                else:
                    self._eco_state = "buffer_cold"

                # Passive pipe warm-up learning runs whenever pump runs from a cold return pipe (even before enabling Eco!)
                _open_c_cnt = sum(1 for c in enabled_circuits if circuit_demands.get(c['id'], False) or (not c.get('control_entity') and bool(c.get('devices'))))
                _any_antiseize_now = bool(
                    self._antiseize_started_at is not None
                    or any(m.get("antiseize_start") is not None for m in self._circuit_pump_meta.values())
                )
                self._update_hx_drop_learning(
                    pump_running, buffer_temp, flow_temp, return_temp, ret_min,
                    is_priming=self._hydronic_priming,
                    is_antiseize=_any_antiseize_now,
                )
                self._update_eco_warmup_learning(
                    pump_running, buffer_temp, return_temp, buf_min, ret_min, now_ts,
                    open_circuits_count=_open_c_cnt,
                    flow_temp=flow_temp,
                    outdoor_delta_t=outdoor_delta_t,
                    viable=(not self._buffer_depletion_latched and not _buf_near_cutoff_cooling),
                    predicted_min=self._eco_calculated_preheat_min,
                )
                circ_probe = flow_temp if flow_temp is not None else return_temp
                circ_ready_t = (ret_min + 2.0) if flow_temp is not None else ret_min
                if (
                    has_buffer
                    and not using_independent_source
                    and buffer_temp is not None
                    and buffer_temp >= (buf_min + 5.0)
                    and not self._buffer_overheat
                ):
                    if self._update_source_heat_watchdog(
                        "buffer", pump_running and past_startup_grace, circ_probe, circ_ready_t,
                        source_fault_timeout_min, now_ts, defrosting=False,
                    ):
                        await self._set_switch(pump_id, False)
                        pump_running = False
                        self._hydronic_priming = False
                        self._hydronic_primed = False
                        hydronic_supply_ready = False

            cp_min_run_sec = max(120, int(self.cfg.get(CONF_PUMP_ECO_MIN_RUN_MIN, DEFAULT_PUMP_ECO_MIN_RUN_MIN)) * 60)
            cp_min_off_sec = max(120, int(self.cfg.get(CONF_PUMP_ECO_MIN_OFF_MIN, DEFAULT_PUMP_ECO_MIN_OFF_MIN)) * 60)
            cp_overrun_sec = max(0, int(self.cfg.get(CONF_PUMP_ECO_OVERRUN_MIN, DEFAULT_PUMP_ECO_OVERRUN_MIN)) * 60)
            cp_antiseize = bool(self.cfg.get(CONF_PUMP_ANTISEIZE, True))
            any_circuit_pump_running = False

            for circ in circuits:
                cid = circ["id"]
                ctrl = circ.get("control_entity")
                ctrl_type = circ.get("control_type", "valve")
                is_bp = bool(circ.get("is_bypass_circuit", False))
                is_enabled = bool(circ.get("enabled", True))
                demanding = circuit_demands.get(cid, False) if is_enabled else False
                c_flow_s = circ.get("flow_temp_sensor")
                c_flow_v = self._get_float(c_flow_s) if c_flow_s else flow_temp
                c_ret = circuit_returns.get(cid, return_temp)
                c_dt_v = round(c_flow_v - c_ret, 1) if (c_flow_v is not None and c_ret is not None) else None

                if is_enabled and ctrl and (normal_heating_allowed or self._buffer_overheat or any_fc_frost):
                    if ctrl_type == "pump":
                        c_devs = [d for d in circ.get("devices", []) if d in slots]
                        has_free_dev_on_circ = (not c_devs) or any(
                            not (self.schedule.get_device_config(d).get("isolation_valve") or "")
                            for d in c_devs
                        )
                        cp_wait_rems: list[float] = []
                        for d in c_devs:
                            d_cfg = self.schedule.get_device_config(d)
                            iv = d_cfg.get("isolation_valve") or ""
                            if not iv:
                                continue
                            d_wants = _fc_wants_heat_now(d) or self._hydronic_priming or self._buffer_overheat
                            if d_wants:
                                iv_del = float(d_cfg.get("isolation_valve_delay_sec", DEFAULT_VALVE_OPEN_DELAY_SEC))
                                await self._set_valve_with_tracking(iv, True, now_ts)
                                cp_wait_rems.append(self._valve_remaining_delay_sec(iv, now_ts, iv_del))
                        cp_min_wait = 0.0 if (has_free_dev_on_circ or self._buffer_overheat) else (min(cp_wait_rems) if cp_wait_rems else 999.0)
                        can_circ_flow = cp_min_wait <= 0.0
                        c_pump_dem = circuit_pump_demands.get(cid, False)
                        want_cp_on = bool(
                            hydronic_supply_ready
                            and (c_pump_dem or (self._hydronic_priming and any_hydronic_demand) or self._buffer_overheat)
                            and not pause_fancoil_for_solar
                            and not ac_outranks_hydronic
                        )
                        if want_cp_on and not can_circ_flow and cp_min_wait < 999.0:
                            self._schedule_valve_wakeup(cp_min_wait)
                        cp_on = await self._drive_circuit_pump(
                            cid, ctrl, want_cp_on, bool(circ.get("auto_shutoff", True)),
                            urgent=bool(self._buffer_overheat or any_fc_frost or self._hydronic_priming),
                            can_flow=can_circ_flow, now_ts=now_ts, now_local=now_local,
                            min_run_sec=cp_min_run_sec, min_off_sec=cp_min_off_sec,
                            overrun_sec=cp_overrun_sec, antiseize_enabled=cp_antiseize,
                        )
                        if cp_on:
                            any_circuit_pump_running = True
                    else:
                        c_pump_dem = circuit_pump_demands.get(cid, False)
                        c_should_open = demanding and (pump_running or c_pump_dem)
                        keep_open = (
                            c_should_open
                            or (self._hydronic_priming and (c_should_open or is_bp or (not has_free_unvalved_loop and not any_valve_circuit_demanding)))
                            or self._buffer_overheat
                            or (is_bp and pump_running and not has_free_unvalved_loop and not any_valve_circuit_demanding)
                        )
                        if keep_open:
                            await self._set_valve_with_tracking(ctrl, True, now_ts)
                        elif circ.get("auto_shutoff", True):
                            if (not pump_running) or has_free_unvalved_loop or any_valve_circuit_demanding:
                                await self._set_valve_with_tracking(ctrl, False, now_ts)

                ctrl_state = self._is_circuit_entity_on(ctrl) if ctrl else None
                circuits_live.append({
                    "id": cid,
                    "name": circ["name"],
                    "enabled": is_enabled,
                    "allow_cooling": bool(circ.get("allow_cooling", False)),
                    "control_type": ctrl_type,
                    "valve_open_delay_sec": int(circ.get("valve_open_delay_sec", DEFAULT_VALVE_OPEN_DELAY_SEC)),
                    "is_bypass_circuit": is_bp,
                    "isolated_for_cooling": False,
                    "dew_point_guard_active": False,
                    "control_entity": ctrl,
                    "auto_shutoff": bool(circ.get("auto_shutoff", True)),
                    "demanding": demanding,
                    "active": ctrl_state if ctrl_state is not None else demanding,
                    "flow_temp": c_flow_v,
                    "return_temp": c_ret,
                    "delta_t": c_dt_v,
                    "devices": list(circ.get("devices", [])),
                })

            if not pump_id and has_circuit_pumps:
                pump_running = any_circuit_pump_running

            using_independent_hydronic = (
                (active_hydronic_source == "a2w" and a2w_coupling != COUPLING_MAIN_BUFFER)
                or (active_hydronic_source == "gas" and gas_coupling != COUPLING_MAIN_BUFFER)
            )
            global_water_ready = (
                (pump_running or using_independent_hydronic)
                and hydronic_supply_ready
                and (
                    using_independent_hydronic
                    or return_temp is None
                    or return_temp >= ret_min
                    or self._buffer_overheat
                )
            )
            any_water_ready_fc = False
            active_fancoil_rooms: set[str] = set()
            active_fancoils_list: list[str] = []
            satisfied_fancoil_rooms: set[str] = set()
            satisfied_fancoils_list: list[str] = []
            desired_ac_room_targets: dict[str, float] = {}

            if fancoils:
                just_became_ready = global_water_ready and (not self._fancoil_group_ready)
                self._fancoil_group_ready = global_water_ready

                for fc in fancoils:
                    slot = slots[fc]
                    is_frost = frost_info[fc]["frost"]
                    win_paused = self._window_paused.get(fc, False)
                    ov, _ = self._get_effective_override(fc, now_ts)
                    room = self.schedule.get_room_for_device(fc)

                    circ = self.schedule.get_circuit_for_device(fc)
                    fc_ret = circuit_returns.get(circ["id"], return_temp) if circ else return_temp
                    _hot_flow_ok = bool(
                        flow_temp is not None
                        and flow_temp >= max(ret_min + 8.0, 42.0)
                        and (fc_ret is None or fc_ret >= (ret_min - 4.0))
                    )
                    fc_water_ready = (
                        (pump_running or using_independent_hydronic)
                        and hydronic_supply_ready
                        and (
                            using_independent_hydronic
                            or fc_ret is None
                            or fc_ret >= ret_min
                            or _hot_flow_ok
                            or self._buffer_overheat
                        )
                    )
                    if fc_water_ready:
                        any_water_ready_fc = True

                    fc_heating_this_cycle = False
                    room_target_used: float | None = None

                    if not fc_water_ready:
                        self._hysteresis_satisfied[fc] = False
                        await self._apply_climate(fc, "off", None, "fc_hard_off", force=True, respect_cooling=False)
                    elif self._buffer_overheat:
                        self._hysteresis_satisfied[fc] = False
                        room_target_used = max(slot["temp"], 24.0)
                        await self._apply_climate(fc, "heat", self._to_device_setpoint(fc, room_target_used), "fc_overheat", force=True, respect_cooling=False)
                        fc_heating_this_cycle = True
                    elif is_frost:
                        self._hysteresis_satisfied[fc] = False
                        fc_frost_t = float(frost_info[fc].get("target") or frost_temp)
                        room_target_used = fc_frost_t
                        await self._apply_climate(fc, "heat", self._to_device_setpoint(fc, fc_frost_t), f"fc_frost:{fc_frost_t}", force=True, respect_cooling=False)
                        fc_heating_this_cycle = True
                    elif win_paused:
                        await self._apply_climate(fc, "off", None, "fc_window_off", force=True, respect_cooling=False)
                    elif not normal_heating_allowed:
                        continue
                    elif (
                        pause_fancoil_for_solar
                        or ac_outranks_hydronic
                        or (
                            solar_priority_active
                            and effective_solar_pauses_fancoil
                            and not is_frost
                            and self._pure_pv_active
                            and any(self._devices_share_space(fc, pv_ac) for pv_ac in allowed_pv_acs)
                        )
                    ):
                        await self._apply_climate(fc, "off", None, "fc_solar_pause", force=True, respect_cooling=False)
                    elif ov is not None:
                        room_target_used = ov["temp"]
                        fc_room_t = frost_info.get(fc, {}).get("temp")
                        if ov["mode"] == "heat" and not self._eval_hysteresis(fc, room_target_used, fc_room_t, mode="heat", commit=True):
                            await self._apply_climate(fc, "off", None, f"fc_hyst_sat:ov:{ov['set_at']}", force=just_became_ready, respect_cooling=False)
                            satisfied_fancoils_list.append(fc)
                            if room:
                                satisfied_fancoil_rooms.add(room["id"])
                                if room_target_used is not None:
                                    room_active_targets[room["id"]] = room_target_used
                        else:
                            if ov["mode"] != "heat":
                                self._hysteresis_satisfied[fc] = False
                            dev_sp = self._to_device_setpoint(fc, room_target_used) if ov["mode"] == "heat" else None
                            restore_key = f"fc_manual:{ov['set_at']}:{ov['mode']}:{dev_sp}"
                            await self._apply_climate(fc, ov["mode"], dev_sp, restore_key, force=just_became_ready, respect_cooling=False)
                            fc_heating_this_cycle = ov["mode"] == "heat"
                    elif (fc_room_rb := self.get_room_boost(room["id"] if room else None, now_ts)) is not None or boost_active:
                        heat_add = abs(fc_room_rb["delta"]) if fc_room_rb is not None else abs(self._boost_delta)
                        room_target_used = min(30.0, round((slot["temp"] + heat_add) * 2) / 2)
                        fc_room_t = frost_info.get(fc, {}).get("temp")
                        if not self._eval_hysteresis(fc, room_target_used, fc_room_t, mode="heat", commit=True):
                            await self._apply_climate(fc, "off", None, f"fc_hyst_sat:boost:{room_target_used}", force=just_became_ready, respect_cooling=False)
                            satisfied_fancoils_list.append(fc)
                            if room:
                                satisfied_fancoil_rooms.add(room["id"])
                                room_active_targets[room["id"]] = room_target_used
                        else:
                            dev_sp = self._to_device_setpoint(fc, room_target_used)
                            await self._apply_climate(fc, "heat", dev_sp, f"fc_boost:{dev_sp}", force=just_became_ready, respect_cooling=False)
                            fc_heating_this_cycle = True
                    elif slot["on"]:
                        room_target_used = slot["temp"]
                        fc_room_t = frost_info.get(fc, {}).get("temp")
                        if not self._eval_hysteresis(fc, room_target_used, fc_room_t, mode="heat", commit=True):
                            await self._apply_climate(fc, "off", None, f"fc_hyst_sat:{slot['slot_key']}", force=just_became_ready, respect_cooling=False)
                            satisfied_fancoils_list.append(fc)
                            if room:
                                satisfied_fancoil_rooms.add(room["id"])
                                room_active_targets[room["id"]] = room_target_used
                        else:
                            dev_sp = self._to_device_setpoint(fc, room_target_used)
                            await self._apply_climate(fc, "heat", dev_sp, f"fc_sched:{slot['slot_key']}:{dev_sp}", force=just_became_ready, respect_cooling=False)
                            fc_heating_this_cycle = True
                    else:
                        self._hysteresis_satisfied[fc] = False
                        await self._apply_climate(fc, "off", None, f"fc_sched_off:{slot['slot_key']}", force=just_became_ready, respect_cooling=False)

                    iso_valve_h = self.schedule.get_device_config(fc).get("isolation_valve") or ""
                    if iso_valve_h:
                        _fc_room_t_iso = frost_info.get(fc, {}).get("temp")
                        _fc_val_sat = (
                            (not self._buffer_overheat)
                            and (not is_frost)
                            and self._is_hydronic_emitter_valve_satisfied(fc, room_target_used, _fc_room_t_iso, commit=True)
                        )
                        _fc_active_water_need = bool(fc_heating_this_cycle and (not _fc_val_sat))
                        fc_iso_allowed_pre = _fc_wants_heat_now(fc) and (not _fc_val_sat) and (self._can_trigger_pump(fc) or pump_running or is_frost)
                        keep_iso_open = bool(
                            self._buffer_overheat
                            or is_frost
                            or (
                                normal_heating_allowed
                                and (
                                    _fc_active_water_need
                                    or (self._hydronic_priming and (_fc_active_water_need or fc_iso_allowed_pre or (not has_free_unvalved_loop and not any_valve_circuit_demanding)))
                                    or (not valves_ready_for_pump and fc_iso_allowed_pre)
                                    or (circ is not None and circ.get("control_type") == "pump" and fc_iso_allowed_pre)
                                )
                            )
                        )
                        await self._set_valve_with_tracking(iso_valve_h, keep_iso_open, now_ts)

                    if fc_heating_this_cycle:
                        any_fancoil_heating = True
                        active_fancoils_list.append(fc)
                        device_active_modes[fc] = "heat"
                        if room_target_used is not None:
                            device_active_targets[fc] = room_target_used
                        if room:
                            active_fancoil_rooms.add(room["id"])
                            room_active_sources.setdefault(room["id"], []).append(fc)
                            if room_target_used is not None:
                                room_active_targets[room["id"]] = room_target_used

            ac_mode_group = MODE_STANDBY
            eco_hydronic_standby = bool(
                bool(self.cfg.get(CONF_PUMP_ECO_ENABLED, DEFAULT_PUMP_ECO_ENABLED))
                and hydronic_supply_ready
                and not self._hydronic_priming
                and not pause_fancoil_for_solar
                and not ac_outranks_hydronic
                and self._eco_state in ("eco_standby", "overrun", "min_off_hold", "preheat", "active_demand")
            )
            hydronic_carrying_load = (not self._hydronic_priming) and (
                (any_water_ready_fc and (any_fancoil_heating or bool(satisfied_fancoils_list)))
                or eco_hydronic_standby
                or (not fancoils and (any(circuit_demands.values()) or a2w_active_now or gas_active_now))
            )
            has_other_heating_subsystems = bool(has_buffer or has_a2w or has_gas or has_gas_convector)
            hydronic_mode_name = (
                MODE_A2W_HEATING
                if active_hydronic_source == "a2w" and a2w_active_now
                else (MODE_GAS_HEATING if active_hydronic_source == "gas" and gas_active_now else MODE_FANCOIL)
            )

            if self._buffer_overheat:
                ac_mode_group = MODE_BUFFER_OVERHEAT
                self._min_temp_active = False
            elif not normal_heating_allowed:
                ac_mode_group = MODE_STANDBY
                self._min_temp_active = False
            elif boost_active and has_acs and acs and (boost_dual_source or not hydronic_carrying_load):
                ac_mode_group = MODE_BOOST
                self._min_temp_active = False
            elif self.control_mode == CONTROL_MODE_COMFORT:
                if any_vacation or self._away_active:
                    ac_mode_group = MODE_AWAY_ECO
                elif hydronic_carrying_load:
                    ac_mode_group = hydronic_mode_name
                elif has_acs and acs:
                    ac_mode_group = MODE_BIVALENT_COMFORT
                else:
                    ac_mode_group = MODE_STANDBY
                self._min_temp_active = False
            elif hydronic_carrying_load and not effective_solar_pauses_fancoil:
                ac_mode_group = hydronic_mode_name
                self._min_temp_active = False
            elif self._pure_pv_active:
                ac_mode_group = MODE_PURE_PV
                self._min_temp_active = False
            elif self._battery_heating_active:
                ac_mode_group = MODE_BATTERY
                self._min_temp_active = False
            elif a2w_pv_boost_active and not hydronic_carrying_load:
                ac_mode_group = MODE_A2W_PV_BUFFER
                self._min_temp_active = False
            elif hydronic_carrying_load:
                ac_mode_group = hydronic_mode_name
                self._min_temp_active = False
            elif (any_vacation or self._away_active) and has_acs and acs:
                ac_mode_group = MODE_AWAY_ECO
                self._min_temp_active = False
            elif has_acs and acs:
                # No alternative heat source is carrying the load -> NEVER switch scheduled ACs OFF/ON!
                # Keep them continuously in heat mode so their inverters modulate smoothly.
                if is_mild_outside or not has_other_heating_subsystems:
                    ac_mode_group = MODE_BIVALENT_COMFORT
                    self._min_temp_active = False
                else:
                    self._min_temp_active = True
                    ac_mode_group = MODE_MIN_TEMP_FALLBACK
            else:
                ac_mode_group = MODE_STANDBY

            any_ac_frost = False
            turned_on_count = 0

            for ac in acs:
                if self._is_climate_in_cooling(ac):
                    continue

                slot = slots[ac]
                is_frost = frost_info[ac]["frost"]
                win_paused = self._window_paused.get(ac, False)
                ov, ov_room_id = self._get_effective_override(ac, now_ts)
                room = self.schedule.get_room_for_device(ac)
                fc_active_in_same_room = bool(
                    (room and (room["id"] in active_fancoil_rooms or room["id"] in satisfied_fancoil_rooms))
                    or any(self._devices_share_space(fc, ac) for fc in active_fancoils_list)
                    or any(self._devices_share_space(fc, ac) for fc in satisfied_fancoils_list)
                )

                ac_room_sensor = self.schedule.get_effective_room_temp_sensor(ac)
                fc_handles_same_room_frost = (
                    is_frost
                    and any_water_ready_fc
                    and bool(ac_room_sensor)
                    and any(
                        self.schedule.get_effective_room_temp_sensor(fc) == ac_room_sensor
                        for fc in fancoils
                    )
                )

                want_on = False
                room_target_used: float | None = None
                cmd_key = ""
                safety_bypass = False

                if self._buffer_overheat:
                    want_on = False
                    cmd_key = "ac_overheat_off"
                    safety_bypass = True
                elif is_frost and not fc_handles_same_room_frost:
                    want_on = True
                    ac_frost_t = float(frost_info[ac].get("target") or frost_temp)
                    room_target_used = ac_frost_t
                    cmd_key = f"ac_frost:{ac_frost_t}"
                    safety_bypass = True
                    any_ac_frost = True
                elif win_paused:
                    want_on = False
                    cmd_key = "ac_window_off"
                elif not normal_heating_allowed:
                    continue
                elif fc_active_in_same_room and not ((boost_active or (self.get_room_boost(room["id"] if room else None, now_ts) is not None)) and boost_dual_source):
                    # Alternative heat source (fancoil) IS actively heating this room -> AC can turn off cleanly
                    want_on = False
                    cmd_key = "ac_yield_to_room_fancoil"
                elif ov is not None:
                    if ov_room_id is None or not hydronic_carrying_load or ac_mode_group in (
                        MODE_PURE_PV, MODE_BATTERY, MODE_BIVALENT_COMFORT, MODE_MIN_TEMP_FALLBACK,
                        MODE_AWAY_ECO, MODE_BOOST, MODE_A2W_PV_BUFFER, MODE_STANDBY
                    ):
                        want_on = ov["mode"] == "heat"
                        room_target_used = ov["temp"]
                        cmd_key = f"ac_manual:{ov['set_at']}:{ov['mode']}:{room_target_used}"
                    else:
                        want_on = False
                        cmd_key = f"ac_room_ov_idle:{ac_mode_group}"
                elif (
                    (ac_room_rb := self.get_room_boost(room["id"] if room else None, now_ts)) is not None
                    and (boost_dual_source or not hydronic_carrying_load)
                ) or ac_mode_group == MODE_BOOST:
                    want_on = True
                    heat_add = abs(ac_room_rb["delta"]) if ac_room_rb is not None else abs(self._boost_delta)
                    room_target_used = min(30.0, round((slot["temp"] + heat_add) * 2) / 2)
                    cmd_key = f"ac_boost:{room_target_used}"
                elif ac_mode_group == MODE_PURE_PV:
                    if ac in allowed_pv_acs:
                        want_on = True
                        room_target_used = slot["temp"]
                        pv_boost_applied = False
                        _pv_surplus = float(pv_watts) - float(load_watts)
                        if (
                            self.cfg.get(CONF_DC_INVERTER_BETA_ENABLED, DEFAULT_DC_INVERTER_BETA_ENABLED)
                            and self.cfg.get(CONF_DC_INVERTER_OPT_DYNAMIC_PV, DEFAULT_DC_INVERTER_OPT_DYNAMIC_PV)
                        ):
                            _be_pv = self._dc_beta_last_estimates.get(ac) or {}
                            _rm_t_pv = frost_info.get(ac, {}).get("temp")
                            _prev_th = bool(self._dc_beta_pv_storage_active.get(ac, False))
                            _mod_ok = int(_be_pv.get("raw_modulation_pct") or 0) < (75 if _prev_th else 65)
                            if _prev_th:
                                _keep_th = (
                                    _pv_surplus >= 150.0
                                    and _mod_ok
                                    and (_rm_t_pv is None or _rm_t_pv < (slot["temp"] + 1.0))
                                )
                            else:
                                _keep_th = (
                                    _pv_surplus >= 450.0
                                    and _mod_ok
                                    and (_rm_t_pv is None or _rm_t_pv < (slot["temp"] + 0.8))
                                )
                            self._dc_beta_pv_storage_active[ac] = _keep_th
                            if _keep_th:
                                room_target_used = min(26.5, round((slot["temp"] + 1.0) * 2) / 2)
                                pv_boost_applied = True
                                self._dc_beta_pending_pv_harvest_kwh[ac] = self._dc_beta_pending_pv_harvest_kwh.get(ac, 0.0) + (
                                    min(450.0, max(150.0, _pv_surplus * 0.45)) * 30.0 / 3_600_000.0
                                )
                        else:
                            self._dc_beta_pv_storage_active.pop(ac, None)
                        cmd_key = f"ac_pv:{slot['slot_key']}{':th' if pv_boost_applied else ''}"
                    elif slot["on"] and not hydronic_carrying_load:
                        # No alternative heat source available -> do NOT shut off remaining scheduled ACs!
                        want_on = True
                        room_target_used = (
                            slot["temp"]
                            if (is_mild_outside or not has_other_heating_subsystems)
                            else min(slot["temp"], indoor_min_temp)
                        )
                        cmd_key = f"ac_pv_cont:{room_target_used}:{slot['slot_key']}"
                    else:
                        want_on = False
                        cmd_key = f"ac_pv_off:{slot['slot_key']}"
                elif ac_mode_group in (MODE_BATTERY, MODE_BIVALENT_COMFORT):
                    self._dc_beta_pv_storage_active.pop(ac, None)
                    if slot["on"]:
                        want_on = True
                        room_target_used = slot["temp"]
                        cmd_key = f"ac_{ac_mode_group}:{slot['slot_key']}"
                    else:
                        want_on = False
                        cmd_key = f"ac_sched_off:{slot['slot_key']}"
                elif ac_mode_group == MODE_MIN_TEMP_FALLBACK:
                    if slot["on"]:
                        # Keep AC continuously ON at min(schedule, indoor_min_temp) — no bang-bang OFF/ON cycling!
                        want_on = True
                        room_target_used = min(slot["temp"], indoor_min_temp)
                        cmd_key = f"ac_min_fallback:{room_target_used}:{slot['slot_key']}"
                    else:
                        want_on = False
                        cmd_key = f"ac_sched_off:{slot['slot_key']}"
                elif ac_mode_group == MODE_A2W_PV_BUFFER:
                    if slot["on"] and not hydronic_carrying_load:
                        want_on = True
                        room_target_used = (
                            slot["temp"]
                            if is_mild_outside
                            else min(slot["temp"], indoor_min_temp)
                        )
                        cmd_key = f"ac_a2w_pv_cont:{room_target_used}:{slot['slot_key']}"
                    else:
                        want_on = False
                        cmd_key = f"ac_a2w_pv_off:{slot['slot_key']}"
                elif ac_mode_group == MODE_AWAY_ECO:
                    if slot["is_vacation"]:
                        want_on = slot["on"]
                        room_target_used = slot["temp"]
                        cmd_key = f"ac_vac:{slot['slot_key']}"
                    elif slot["on"]:
                        want_on = True
                        room_target_used = min(slot["temp"], ac_away_target)
                        cmd_key = f"ac_away:{room_target_used}:{slot['slot_key']}"
                    else:
                        want_on = False
                        cmd_key = f"ac_away_off:{slot['slot_key']}"
                else:
                    want_on = False
                    cmd_key = f"ac_standby_off:{ac_mode_group}"

                if want_on and room_target_used is not None:
                    desired_ac_room_targets[ac] = room_target_used

                dev_target = self._to_device_setpoint(ac, room_target_used) if want_on else None
                if dev_target is not None:
                    cmd_key = f"{cmd_key}:sp={dev_target}"

                cur_st = self.hass.states.get(ac)
                if cur_st is None or cur_st.state in ("unavailable", "unknown"):
                    continue

                # Silent Boot Settle Guard (first 45s after HA restart):
                # Do NOT flip or adjust ACs while configured decision sensors (outdoor/SOC/PV/room) are still booting,
                # unless it is a hard safety bypass (overheat/frost) or the AC already matches and can be adopted silently.
                if not safety_bypass and (now - self._started_at_mono) < 45.0:
                    _out_unready = bool(self.cfg.get(CONF_OUTDOOR_TEMP) or self.hass.states.async_all("weather")) and outdoor_temp is None
                    _soc_unready = bool(has_battery and soc_entity) and raw_soc is None
                    _pv_unready = bool(has_pv and pv_entity) and self._get_float(pv_entity) is None
                    _rm_unready = bool(ac_room_sensor) and frost_info.get(ac, {}).get("temp") is None
                    if _out_unready or _soc_unready or _pv_unready or _rm_unready:
                        continue

                if not safety_bypass and not self._can_ac_change_state(ac, want_on, now, min_run_sec, min_off_sec):
                    continue

                was_heating = cur_st.state == "heat"
                if want_on and not was_heating and turned_on_count > 0 and ac_stagger_sec > 0 and not self.dry_run:
                    await asyncio.sleep(ac_stagger_sec)

                did_turn_on = await self._apply_climate(
                    ac,
                    "heat" if want_on else "off",
                    dev_target,
                    cmd_key,
                    force=safety_bypass,
                    respect_cooling=True,
                )

                if did_turn_on:
                    self._ac_last_on_ts[ac] = time.monotonic()
                    turned_on_count += 1
                elif not want_on and was_heating:
                    self._ac_last_off_ts[ac] = time.monotonic()

                if want_on:
                    device_active_modes[ac] = "heat"
                    _mirror_target = (
                        slot["temp"]
                        if (ac_mode_group == MODE_PURE_PV and self._dc_beta_pv_storage_active.get(ac))
                        else room_target_used
                    )
                    if _mirror_target is not None:
                        device_active_targets[ac] = _mirror_target
                    await self._apply_ac_fan_mode(ac, now_local)
                    if room:
                        room_active_sources.setdefault(room["id"], []).append(ac)
                        if _mirror_target is not None and room["id"] not in room_active_targets:
                            room_active_targets[room["id"]] = _mirror_target

            self._update_dynamic_ac_calibration(
                acs, desired_ac_room_targets, frost_info, now,
                boost_active=boost_active, now_ts=now_ts,
            )

            # Evaluate passive (entity-less) heaters (unmonitored units stay excluded; valve-less hydronics mirror pump)
            _hydronic_pump_hot = bool(pump_running and hydronic_supply_ready and not self._hydronic_priming)
            passive_gas_live, passive_gas_active_rooms, any_passive_gas_heating = self._eval_passive_gas_convectors(
                has_gas_convector, frost_temp, hydronic_pump_active=_hydronic_pump_hot
            )

            # ------------------------------------------------------------------
            # SMART GAS CONVECTORS (climate.* or switch.*)
            # ------------------------------------------------------------------
            any_gc_heating = False
            any_gc_frost = False
            gc_active_rooms: set[str] = set(passive_gas_active_rooms)
            _raw_gc_sw = self.cfg.get(CONF_GAS_CONVECTOR_MIN_SWITCH_SEC, DEFAULT_GAS_CONVECTOR_MIN_SWITCH_SEC)
            gc_min_sw_sec = max(0.0, float(DEFAULT_GAS_CONVECTOR_MIN_SWITCH_SEC if _raw_gc_sw is None else _raw_gc_sw))

            for gc in gas_convectors:
                slot = slots[gc]
                room = self.schedule.get_room_for_device(gc)
                rid = room["id"] if room else None
                room_t = frost_info.get(gc, {}).get("temp")
                is_frost = bool(frost_info.get(gc, {}).get("frost", False))
                ov, _ = self._get_effective_override(gc, now_ts)
                room_boost = self.get_room_boost(rid, now_ts) if rid else None
                gc_boost = boost_active or (room_boost is not None)
                win_paused = bool(self._window_paused.get(gc, False))

                room_carried_by_higher = bool(
                    rid and (
                        rid in active_fancoil_rooms
                        or rid in satisfied_fancoil_rooms
                        or any(src in acs for src in room_active_sources.get(rid, []))
                        or rid in passive_gas_active_rooms
                    )
                )

                want_on = False
                room_target_used: float | None = None
                cmd_key = "gc_off"

                if self._buffer_overheat:
                    want_on = False
                    cmd_key = "gc_overheat_off"
                elif is_frost and not win_paused:
                    want_on = True
                    any_gc_frost = True
                    room_target_used = float(frost_info.get(gc, {}).get("frost_temp") or frost_temp)
                    cmd_key = f"gc_frost:{room_target_used}"
                elif (not normal_heating_allowed) or win_paused or (not slot["enabled"]):
                    want_on = False
                    cmd_key = "gc_paused_or_win"
                elif ov is not None:
                    if ov["mode"] == "off":
                        want_on = False
                        cmd_key = "gc_ov_off"
                    else:
                        if ov.get("temp") is not None:
                            room_target_used = float(ov["temp"])
                            want_on = self._eval_hysteresis(gc, room_target_used, room_t, mode="heat", commit=True)
                        else:
                            room_target_used = float(slot["temp"])
                            want_on = True
                        cmd_key = f"gc_ov:{room_target_used}"
                elif gc_boost and slot["on"] and (boost_dual_source or not room_carried_by_higher):
                    b_delta = float(room_boost["delta"] if room_boost else self._boost_delta)
                    room_target_used = min(28.0, round((slot["temp"] + b_delta) * 2) / 2)
                    want_on = self._eval_hysteresis(gc, room_target_used, room_t, mode="heat", commit=True)
                    cmd_key = f"gc_boost:{room_target_used}"
                elif room_carried_by_higher:
                    want_on = False
                    cmd_key = "gc_yield_higher"
                elif slot["on"]:
                    room_target_used = float(slot["temp"])
                    want_on = self._eval_hysteresis(gc, room_target_used, room_t, mode="heat", commit=True)
                    cmd_key = f"gc_sched:{slot['slot_key']}:{room_target_used}"
                else:
                    self._hysteresis_satisfied[gc] = False
                    want_on = False
                    cmd_key = f"gc_sched_off:{slot['slot_key']}"

                is_running = await self._apply_switch_or_climate_heater(
                    gc,
                    want_on,
                    room_target_used,
                    cmd_key,
                    now_mono=now,
                    min_switch_sec=gc_min_sw_sec,
                    force=is_frost or self._buffer_overheat or (ov is not None),
                )
                if is_running:
                    any_gc_heating = True
                    device_active_modes[gc] = "heat"
                    if room_target_used is not None:
                        device_active_targets[gc] = room_target_used
                    if rid:
                        gc_active_rooms.add(rid)
                        room_active_sources.setdefault(rid, []).append(gc)
                        if room_target_used is not None and rid not in room_active_targets:
                            room_active_targets[rid] = room_target_used

            # ------------------------------------------------------------------
            # DIRECT ELECTRIC HEATING (SCOP 1 — convector / fan heater / IR / film)
            # ------------------------------------------------------------------
            any_de_heating = False
            any_de_frost = False
            _raw_de_sw = self.cfg.get(CONF_DIRECT_ELECTRIC_MIN_SWITCH_SEC, DEFAULT_DIRECT_ELECTRIC_MIN_SWITCH_SEC)
            de_min_sw_sec = max(0.0, float(DEFAULT_DIRECT_ELECTRIC_MIN_SWITCH_SEC if _raw_de_sw is None else _raw_de_sw))
            de_allow_batt = bool(self.cfg.get(CONF_DIRECT_ELECTRIC_ALLOW_BATTERY, DEFAULT_DIRECT_ELECTRIC_ALLOW_BATTERY))
            de_pv_dump = bool(self.cfg.get(CONF_DIRECT_ELECTRIC_PV_DUMP, DEFAULT_DIRECT_ELECTRIC_PV_DUMP))

            de_running_watts_now = sum(
                self._get_direct_electric_live_watts(
                    de_x,
                    (st_x := self.hass.states.get(de_x)) is not None and st_x.state in ("on", "heat", "heat_cool", "auto"),
                )
                for de_x in direct_electrics
            )
            base_load_without_de = max(0.0, load_watts - de_running_watts_now)
            pv_surplus_remaining = max(0.0, pv_watts - base_load_without_de) if (has_pv and pv_entity and pv_watts >= 250.0) else 0.0
            if has_battery and soc_entity and (not self._battery_can_discharge) and bool(self.cfg.get(CONF_PV_WAIT_BATTERY_RECHARGE, DEFAULT_PV_WAIT_BATTERY_RECHARGE)):
                pv_surplus_remaining = 0.0

            for de in direct_electrics:
                slot = slots[de]
                room = self.schedule.get_room_for_device(de)
                rid = room["id"] if room else None
                room_t = frost_info.get(de, {}).get("temp")
                is_frost = bool(frost_info.get(de, {}).get("frost", False))
                ov, _ = self._get_effective_override(de, now_ts)
                room_boost = self.get_room_boost(rid, now_ts) if rid else None
                de_boost = boost_active or (room_boost is not None)
                win_paused = bool(self._window_paused.get(de, False))
                stages = self._get_direct_electric_stages(de)
                min_stage_w = stages[0]
                max_stage_w = stages[-1]

                room_has_higher_active = bool(
                    rid and (
                        rid in active_fancoil_rooms
                        or rid in satisfied_fancoil_rooms
                        or rid in gc_active_rooms
                        or any(src in acs for src in room_active_sources.get(rid, []))
                    )
                )
                room_has_other_heater = bool(
                    room and any(
                        d_other != de and (d_other in fancoils or d_other in acs or d_other in gas_convectors)
                        for d_other in (room.get("devices") or [])
                    )
                )

                pv_stage_fit = 0
                if de_pv_dump and pv_surplus_remaining >= min_stage_w:
                    fit_candidates = [w for w in stages if w <= pv_surplus_remaining]
                    pv_stage_fit = fit_candidates[-1] if fit_candidates else 0

                batt_currently_powering = bool(
                    has_battery and soc_entity and (raw_soc is not None and raw_soc > (soc_stop + 1.0)) and pv_stage_fit == 0
                )
                batt_blocks_voluntary = bool(
                    batt_currently_powering and (not de_allow_batt) and room_has_other_heater
                )

                want_on = False
                chosen_stage_w = max_stage_w
                room_target_used: float | None = None
                cmd_key = "de_off"

                de_dev_cfg = self.schedule.get_device_config(de)
                de_frost_only = bool(de_dev_cfg.get("frost_only", False))
                de_frost_behavior = str(de_dev_cfg.get("frost_behavior") or "full")
                if de_frost_behavior not in FROST_BEHAVIOR_OPTIONS:
                    de_frost_behavior = "full"
                if self._buffer_overheat:
                    want_on = False
                    cmd_key = "de_overheat_off"
                elif is_frost and not win_paused and de_frost_behavior != "exclude":
                    want_on = True
                    any_de_frost = True
                    chosen_stage_w = min_stage_w if de_frost_behavior == "min_stage" else max_stage_w
                    room_target_used = float(frost_info.get(de, {}).get("frost_temp") or frost_temp)
                    cmd_key = f"de_frost:{room_target_used}:{chosen_stage_w}W"
                elif (not normal_heating_allowed) or win_paused or (not slot["enabled"]):
                    want_on = False
                    cmd_key = "de_paused_or_win"
                elif ov is not None:
                    if ov["mode"] == "off":
                        want_on = False
                        cmd_key = "de_ov_off"
                    else:
                        ov_stage = ov.get("stage_watts")
                        chosen_stage_w = int(ov_stage) if (ov_stage and int(ov_stage) in stages) else max_stage_w
                        if ov.get("temp") is not None:
                            room_target_used = float(ov["temp"])
                            want_on = self._eval_hysteresis(de, room_target_used, room_t, mode="heat", commit=True)
                        else:
                            room_target_used = float(slot["temp"])
                            want_on = True
                        cmd_key = f"de_ov:{room_target_used}:{chosen_stage_w}W"
                elif de_frost_only:
                    if room_boost is not None:
                        b_delta = float(room_boost["delta"])
                        room_target_used = min(28.0, round((slot["temp"] + b_delta) * 2) / 2)
                        want_on = self._eval_hysteresis(de, room_target_used, room_t, mode="heat", commit=True)
                        chosen_stage_w = max_stage_w
                        cmd_key = f"de_room_boost:{room_target_used}"
                    else:
                        want_on = False
                        cmd_key = "de_frost_only_idle"
                elif de_boost and slot["on"] and (boost_dual_source or not room_has_higher_active):
                    b_delta = float(room_boost["delta"] if room_boost else self._boost_delta)
                    room_target_used = min(28.0, round((slot["temp"] + b_delta) * 2) / 2)
                    want_on = self._eval_hysteresis(de, room_target_used, room_t, mode="heat", commit=True)
                    chosen_stage_w = max_stage_w
                    cmd_key = f"de_boost:{room_target_used}"
                elif slot["on"]:
                    room_target_used = float(slot["temp"])
                    needs_heat = self._eval_hysteresis(de, room_target_used, room_t, mode="heat", commit=True)
                    if not needs_heat:
                        want_on = False
                        cmd_key = f"de_hyst_sat:{slot['slot_key']}"
                    elif pv_stage_fit > 0 and (not room_has_higher_active or not hydronic_carrying_load):
                        want_on = True
                        chosen_stage_w = pv_stage_fit
                        cmd_key = f"de_pv_dump:{chosen_stage_w}W"
                    elif room_has_higher_active:
                        want_on = False
                        cmd_key = "de_yield_higher"
                    elif batt_blocks_voluntary:
                        want_on = False
                        cmd_key = "de_batt_protect"
                    else:
                        want_on = True
                        chosen_stage_w = max_stage_w
                        cmd_key = f"de_sched:{slot['slot_key']}:{room_target_used}"
                else:
                    self._hysteresis_satisfied[de] = False
                    want_on = False
                    cmd_key = f"de_sched_off:{slot['slot_key']}"

                if want_on and len(stages) > 1:
                    await self._apply_power_stage_entity(de, chosen_stage_w, stages)

                is_running = await self._apply_switch_or_climate_heater(
                    de,
                    want_on,
                    room_target_used,
                    cmd_key,
                    now_mono=now,
                    min_switch_sec=de_min_sw_sec,
                    force=is_frost or self._buffer_overheat or (ov is not None),
                )
                if is_running:
                    any_de_heating = True
                    self._direct_elec_active_stage[de] = chosen_stage_w
                    if pv_surplus_remaining >= chosen_stage_w:
                        pv_surplus_remaining = max(0.0, pv_surplus_remaining - chosen_stage_w)
                    device_active_modes[de] = "heat"
                    if room_target_used is not None:
                        device_active_targets[de] = room_target_used
                    if rid:
                        room_active_sources.setdefault(rid, []).append(de)
                        if room_target_used is not None and rid not in room_active_targets:
                            room_active_targets[rid] = room_target_used
                else:
                    self._direct_elec_active_stage.pop(de, None)
                    _st_ent_off = str(self.schedule.get_device_config(de).get("power_stage_entity") or "").strip()
                    if _st_ent_off.startswith(("switch.", "input_boolean.")):
                        await self._set_switch(_st_ent_off, False)

            if self._buffer_overheat:
                self.current_mode = MODE_BUFFER_OVERHEAT
            elif any_ac_frost or any_fc_frost or any_gc_frost or any_de_frost:
                self.current_mode = MODE_FROST_ONLY
            elif self.control_mode == CONTROL_MODE_PAUSED:
                self.current_mode = MODE_PAUSED
            elif self._summer_standby:
                self.current_mode = MODE_SUMMER_STANDBY
            elif boost_active:
                self.current_mode = MODE_BOOST
            elif ac_mode_group != MODE_STANDBY:
                self.current_mode = ac_mode_group
            elif any_gc_heating or any_passive_gas_heating:
                self.current_mode = MODE_GAS_CONVECTOR
            elif any_de_heating:
                self.current_mode = MODE_DIRECT_ELECTRIC
            else:
                self.current_mode = MODE_STANDBY

            if self.current_mode != self._last_reported_mode:
                self._log_decision("mode_changed", {"mode": self.current_mode})
                self._last_reported_mode = self.current_mode

            if normal_heating_allowed:
                await self._sync_all_mirror_thermostats(
                    all_devices, slots, room_active_targets, room_active_sources,
                    device_active_targets, device_active_modes, now_ts,
                )

        a2w_live = {
            "enabled": has_a2w,
            "coupling": a2w_coupling,
            "active": a2w_active_now,
            "mode": "cool" if (cooling_mode_active and a2w_active_now) else ("heat" if a2w_active_now else "off"),
            "pv_boost": a2w_pv_boost_active,
            "defrosting": self._a2w_defrosting,
            "flow_temp": a2w_flow,
            "return_temp": a2w_return,
            "delta_t": round(a2w_flow - a2w_return, 1) if (a2w_flow is not None and a2w_return is not None) else None,
            "power_watts": round(a2w_power, 0) if a2w_power is not None else None,
            "buffer_temp": (
                buffer_temp if a2w_coupling == COUPLING_MAIN_BUFFER
                else (a2w_own_buf if a2w_coupling == COUPLING_OWN_BUFFER else None)
            ),
            "cooling_enabled": a2w_cool_enabled,
            "dew_point_c": max_cooling_dew_point,
            "dew_point_margin_c": a2w_dew_margin,
            "safe_min_cool_flow_c": safe_min_cool_flow,
            "dew_point_guard_active": self._dew_point_guard_active,
        }

        gas_delta = round(gas_flow - gas_return, 1) if (gas_flow is not None and gas_return is not None) else None
        gas_external_firing = bool(gas_delta is not None and gas_delta >= 3.0)
        gas_live = {
            "enabled": has_gas,
            "coupling": gas_coupling,
            "active": gas_active_now or gas_external_firing,
            "external_firing": gas_external_firing and not gas_active_now,
            "flow_temp": gas_flow,
            "return_temp": gas_return,
            "delta_t": gas_delta,
            "buffer_temp": (
                buffer_temp if gas_coupling == COUPLING_MAIN_BUFFER
                else (gas_own_buf if gas_coupling == COUPLING_OWN_BUFFER else None)
            ),
        }

        _known_other_heat_w = sum(
            self._get_direct_electric_live_watts(
                de_x,
                (st_x := self.hass.states.get(de_x)) is not None and st_x.state in ("on", "heat", "heat_cool", "auto"),
            )
            for de_x in direct_electrics
        )
        if a2w_power is not None and a2w_power > 0:
            _known_other_heat_w += float(a2w_power)
        dc_beta_map = self._eval_dc_inverter_beta(
            acs, load_watts, now, frost_info, outdoor_temp, _known_other_heat_w, slots, room_active_targets
        )
        self._last_extras = {
            "dc_inverter_beta": dc_beta_map,
            "battery_power_watts": battery_power_watts,
            "battery_state": battery_state,
            "battery_charging": battery_state == "charging",
            "battery_power_estimated": battery_power_estimated,
            "cooling_mode_active": cooling_mode_active,
            "indoor_humidity": indoor_humidity,
            "indoor_dew_point": max_cooling_dew_point,
            "safe_min_cool_flow": safe_min_cool_flow,
            "dew_point_guard_active": self._dew_point_guard_active,
            "solar_thermal": solar_thermal_live,
            "a2w": a2w_live,
            "gas": gas_live,
            "passive_gas_convectors": passive_gas_live,
            "room_dew_points": room_dew_points,
            "flow_temp": flow_temp,
            "hydronic_delta_t": round(flow_temp - return_temp, 1) if (flow_temp is not None and return_temp is not None) else None,
            "heat_exchanger_drop": round(buffer_temp - flow_temp, 1) if (buffer_temp is not None and flow_temp is not None) else None,
            "hydronic_priming": self._hydronic_priming,
        }

        await self._async_persist_runtime()

        return self._build_status(
            slots, frost_info, buffer_temp, return_temp, indoor_temp, outdoor_temp,
            pv_watts, load_watts, soc, current_pv_pct, buffer_delta_t,
            bool(pump_id and pump_running), any_fancoil_heating, cycle_week, cycle_day, active_special,
            sensor_fault=False,
            outdoor_temp_source=outdoor_temp_source,
            circuits_live=circuits_live,
            room_active_targets=room_active_targets,
            room_active_sources=room_active_sources,
            now_ts=now_ts,
        )

    def _is_hydronic_emitter_valve_satisfied(
        self,
        dev_id: str,
        target_temp: float | None,
        room_temp: float | None,
        *,
        commit: bool = False,
    ) -> bool:
        """Returns True when a valved hydronic emitter (circuit valve or per-fancoil isolation_valve)
        is thermally satisfied so its valve can close cleanly without chattering."""
        dcfg = self.schedule.get_device_config(dev_id)
        if dcfg.get("type") != "fancoil":
            return False
        has_iso = bool(str(dcfg.get("isolation_valve") or "").strip())
        circ = self.schedule.get_circuit_for_device(dev_id)
        has_circ_ctrl = bool(circ and str(circ.get("control_entity") or "").strip())
        if not (has_iso or has_circ_ctrl):
            return False

        st = self.hass.states.get(dev_id)
        em_type = str(dcfg.get("emitter_type") or "fancoil")
        hvac_act = str(st.attributes.get("hvac_action") or "").lower() if st is not None else ""
        has_hvac_act = bool(st is not None and "hvac_action" in st.attributes)
        prev_sat = bool(self._valve_demand_satisfied.get(dev_id, False))

        if em_type == "fancoil" and hvac_act == "heating":
            if commit:
                self._valve_demand_satisfied[dev_id] = False
            return False

        if prev_sat:
            if room_temp is not None and target_temp is not None and float(room_temp) <= (float(target_temp) - 0.15):
                if commit:
                    self._valve_demand_satisfied[dev_id] = False
                return False
            return True

        if em_type == "fancoil" and has_hvac_act and hvac_act == "idle":
            if room_temp is None or target_temp is None or float(room_temp) >= (float(target_temp) - 0.05):
                if commit:
                    self._valve_demand_satisfied[dev_id] = True
                return True
        if room_temp is not None and target_temp is not None and float(room_temp) >= (float(target_temp) + 0.15):
            if commit:
                self._valve_demand_satisfied[dev_id] = True
            return True
        return False

    def _eval_hydronic_device_flow(
        self,
        dev_id: str,
        device_config: dict[str, Any],
        pump_running: bool,
        is_cool_now: bool,
    ) -> dict[str, Any]:
        """Evaluates circuit-level and per-emitter isolation valves for a hydronic device.
        Handles unvalved loops, per-circuit manifold valves, AND per-fancoil actuators on shared circuits."""
        circ = self.schedule.get_circuit_for_device(dev_id)
        iso_valve = str(device_config.get("isolation_valve") or "").strip()

        circuit_has_valve = False
        circuit_closed = False
        circuit_pump_on = bool(pump_running)

        if circ is not None:
            c_enabled = bool(circ.get("enabled", True))
            c_ctrl = str(circ.get("control_entity") or "").strip()
            c_type = str(circ.get("control_type") or "valve")
            if not c_enabled:
                circuit_closed = True
                circuit_pump_on = False
            elif c_ctrl:
                is_on = self._is_circuit_entity_on(c_ctrl) is True
                if c_type == "pump":
                    circuit_pump_on = is_on
                    if not is_on:
                        circuit_closed = True
                else:
                    circuit_has_valve = True
                    if not is_on:
                        circuit_closed = True

        emitter_has_valve = bool(iso_valve)
        emitter_valve_closed = bool(iso_valve and (self._is_circuit_entity_on(iso_valve) is not True))

        valve_closed = bool(circuit_closed or emitter_valve_closed)
        flow_open = bool(circuit_pump_on and (not is_cool_now) and (not valve_closed))
        return {
            "circuit_has_valve": circuit_has_valve,
            "circuit_valve_closed": circuit_closed,
            "emitter_has_valve": emitter_has_valve,
            "emitter_valve_closed": emitter_valve_closed,
            "hydronic_valve_closed": valve_closed,
            "hydronic_flow_open": flow_open,
        }

    def _build_status(
        self,
        slots: dict[str, dict[str, Any]],
        frost_info: dict[str, dict[str, Any]],
        buffer_temp: float | None,
        return_temp: float | None,
        indoor_temp: float | None,
        outdoor_temp: float | None,
        pv_watts: float,
        load_watts: float,
        soc: float,
        pv_coverage_pct: float,
        buffer_delta_t: float,
        pump_running: bool,
        fancoil_active: bool,
        cycle_week: int,
        cycle_day: str,
        active_special: dict[str, Any] | None,
        sensor_fault: bool,
        outdoor_temp_source: str | None = None,
        circuits_live: list[dict[str, Any]] | None = None,
        room_active_targets: dict[str, float] | None = None,
        room_active_sources: dict[str, list[str]] | None = None,
        now_ts: float | None = None,
    ) -> dict[str, Any]:
        ts_now = now_ts if now_ts is not None else time.time()
        room_targets = room_active_targets or {}
        room_sources = room_active_sources or {}

        devices_live = {}
        for dev_id, slot in slots.items():
            st = self.hass.states.get(dev_id)
            device_config = self.schedule.get_device_config(dev_id)
            configured_window_sensors = device_config.get("window_sensors", [])
            if not configured_window_sensors and device_config.get("window_sensor"):
                configured_window_sensors = [device_config["window_sensor"]]
            window_sensor_fault = any(
                (window_state := self.hass.states.get(sensor_id)) is None
                or window_state.state in ("unknown", "unavailable")
                for sensor_id in configured_window_sensors
            )
            ov, ov_room_id = self._get_effective_override(dev_id, ts_now)
            ov_remaining_min = max(1, int(round((ov["until"] - ts_now) / 60.0))) if ov else 0
            static_off, dyn_off, total_off = self._get_device_total_offset(dev_id)
            room = self.schedule.get_room_for_device(dev_id)

            _dev_type = device_config.get("type", "unknown")
            _em_type = device_config.get("emitter_type", "ac" if _dev_type == "ac" else "fancoil")
            _is_cool_status = bool(getattr(self, "_last_extras", {}).get("cooling_mode_active", False))
            _raw_act_heat = (
                bool(st and st.state == "on")
                if self._is_switch_controlled(dev_id)
                else (
                    st.attributes.get("hvac_action") == "heating"
                    if st and "hvac_action" in st.attributes
                    else bool(st and st.state in ("heat", "heat_cool", "auto"))
                )
            )
            _raw_act_cool = (
                st.attributes.get("hvac_action") == "cooling"
                if st and "hvac_action" in st.attributes
                else bool(st and st.state == "cool")
            )
            if _dev_type == "fancoil":
                _hf = self._eval_hydronic_device_flow(dev_id, device_config, pump_running, _is_cool_status)
                if _em_type == "fancoil":
                    _eff_act_heat = bool(_raw_act_heat and (not _hf["hydronic_valve_closed"]))
                    if _raw_act_cool:
                        _dev_th_state = "cooling"
                    elif _eff_act_heat:
                        _dev_th_state = "active"
                    elif _hf["hydronic_valve_closed"]:
                        _dev_th_state = "valve_closed"
                    elif _hf["hydronic_flow_open"]:
                        _dev_th_state = "passive_flow"
                    else:
                        _dev_th_state = "idle"
                else:
                    _eff_act_heat = bool((_raw_act_heat and (not _hf["hydronic_valve_closed"])) or _hf["hydronic_flow_open"])
                    if _raw_act_cool:
                        _dev_th_state = "cooling"
                    elif _eff_act_heat:
                        _dev_th_state = "active"
                    elif _hf["hydronic_valve_closed"]:
                        _dev_th_state = "valve_closed"
                    else:
                        _dev_th_state = "idle"
            else:
                _hf = {
                    "circuit_has_valve": False,
                    "circuit_valve_closed": False,
                    "emitter_has_valve": False,
                    "emitter_valve_closed": False,
                    "hydronic_valve_closed": False,
                    "hydronic_flow_open": False,
                }
                _eff_act_heat = _raw_act_heat
                _dev_th_state = "cooling" if _raw_act_cool else ("active" if _eff_act_heat else "idle")

            devices_live[dev_id] = {
                "friendly_name": st.attributes.get("friendly_name", dev_id) if st else dev_id,
                "type": _dev_type,
                "emitter_type": _em_type,
                "isolation_valve": device_config.get("isolation_valve") or "",
                "isolation_valve_delay_sec": int(device_config.get("isolation_valve_delay_sec", DEFAULT_VALVE_OPEN_DELAY_SEC) if _dev_type == "fancoil" else 0),
                "hydronic_flow_open": _hf["hydronic_flow_open"],
                "hydronic_valve_closed": _hf["hydronic_valve_closed"],
                "circuit_valve_closed": _hf["circuit_valve_closed"],
                "emitter_valve_closed": _hf["emitter_valve_closed"],
                "thermal_state": _dev_th_state,
                "room_id": room["id"] if room else None,
                "room_name": room["name"] if room else None,
                "hvac_mode": st.state if st else "unavailable",
                "active_heating": _eff_act_heat,
                "is_switch_controlled": self._is_switch_controlled(dev_id),
                "frost_only": bool(device_config.get("frost_only", False)),
                "frost_behavior": str(device_config.get("frost_behavior") or "full"),
                "use_custom_schedule": bool(device_config.get("use_custom_schedule", False)),
                "power_watts": int(device_config.get("power_watts") or 0),
                "power_stages": list(device_config.get("power_stages") or []),
                "power_stage_entity": str(device_config.get("power_stage_entity") or ""),
                "active_stage_watts": self._direct_elec_active_stage.get(dev_id),
                "manual_override_stage_watts": ov.get("stage_watts") if ov else None,
                "manual_override_mode": ov.get("mode") if ov else None,
                "live_power_watts": (
                    round(
                        self._get_direct_electric_live_watts(
                            dev_id,
                            bool(st and st.state == "on") if self._is_switch_controlled(dev_id) else bool(st and st.state in ("heat", "heat_cool", "auto")),
                        ),
                        0,
                    )
                    if device_config.get("type") == "direct_electric"
                    else None
                ),
                "active_cooling": (
                    st.attributes.get("hvac_action") == "cooling"
                    if st and "hvac_action" in st.attributes
                    else bool(st and st.state == "cool")
                ),
                "can_cool": bool(device_config.get("can_cool", device_config.get("type") == "ac")),
                "can_trigger_pump": bool(device_config.get("can_trigger_pump", True)) if device_config.get("type") == "fancoil" else False,
                "hysteresis_on": float(device_config.get("hysteresis_on", 0.0) or 0.0),
                "hysteresis_off": float(device_config.get("hysteresis_off", 0.0) or 0.0),
                "hysteresis_satisfied": bool(self._hysteresis_satisfied.get(dev_id, False)),
                "is_generic_thermostat": self._is_generic_thermostat(dev_id),
                "mirror_thermostats": self.schedule.get_device_mirror_thermostats(dev_id),
                "current_target": st.attributes.get("temperature") if st else None,
                "fan_mode": st.attributes.get("fan_mode") if st else None,
                "temp_offset": static_off,
                "dynamic_offset": dyn_off,
                "total_offset": total_off,
                "enabled": slot["enabled"],
                "scheduled_on": slot["on"],
                "scheduled_temp": slot["temp"],
                "source": slot["source"],
                "frost_active": frost_info.get(dev_id, {}).get("frost", False),
                "room_temp": frost_info.get(dev_id, {}).get("temp"),
                "room_sensor_fault": frost_info.get(dev_id, {}).get("fault", False),
                "window_sensor_fault": window_sensor_fault,
                "window_paused": self._window_paused.get(dev_id, False),
                "window_open_pending": dev_id in self._window_open_since,
                "window_resume_pending": dev_id in self._window_closed_since,
                "manual_override_active": ov is not None,
                "manual_override_is_room": ov_room_id is not None,
                "manual_override_remaining_min": ov_remaining_min,
                "manual_override_mode": ov["mode"] if ov else None,
                "manual_override_temp": ov["temp"] if ov else None,
                "cooling_protected": self._is_climate_in_cooling(dev_id),
            }

        # Build rooms live dictionary (also powers virtual climate.py entities!)
        boost_rem = max(0, int(round((self._boost_until - ts_now) / 60.0))) if self._boost_until > ts_now else 0
        rooms_live: dict[str, dict[str, Any]] = {}
        for room in self.schedule.get_rooms():
            rid = room["id"]
            r_sensor = room.get("room_temp_sensor") or ""
            r_temp = self._get_float(r_sensor) if r_sensor else None
            if r_temp is None:
                for d in room.get("devices", []):
                    if d in frost_info and frost_info[d].get("temp") is not None:
                        r_temp = frost_info[d]["temp"]
                        break
            rov = self._room_overrides.get(rid)
            rov_active = rov is not None and ts_now < rov["until"]
            rov_rem = max(1, int(round((rov["until"] - ts_now) / 60.0))) if rov_active else 0

            active_srcs = room_sources.get(rid, [])
            _room_pgas = [
                pg for pg in getattr(self, "_last_extras", {}).get("passive_gas_convectors", [])
                if pg.get("room_id") == rid
            ]
            _room_pgas_active = any(pg.get("active_heating") and not pg.get("unmonitored") for pg in _room_pgas)
            _room_pgas_warn = any(pg.get("unmonitored") for pg in _room_pgas)
            r_dev_objs = [devices_live[d] for d in room.get("devices", []) if d in devices_live]
            active_heating = any(d.get("active_heating") for d in r_dev_objs) or _room_pgas_active
            active_cooling = any(d.get("active_cooling") for d in r_dev_objs)
            hydro_devs_in_room = [d for d in r_dev_objs if d.get("type") == "fancoil"]
            has_passive_flow = bool(
                (not active_heating)
                and (not active_cooling)
                and any(d.get("thermal_state") == "passive_flow" for d in hydro_devs_in_room)
            )
            all_hydro_valves_closed = bool(
                hydro_devs_in_room
                and all(d.get("hydronic_valve_closed") for d in hydro_devs_in_room)
            )

            # v2.5.2 Thermal inertia & post-heating overshoot tracker (15-min coasting window)
            inert = self._room_inertia_state.setdefault(rid, {
                "was_active": False,
                "stopped_ts": 0.0,
                "stop_temp": None,
                "peak_temp": None,
                "overshoot_c": 0.0,
                "committed": True,
            })
            thermal_inertia_active = False
            inertia_overshoot_c = 0.0
            if active_heating:
                inert["was_active"] = True
                inert["committed"] = False
                if r_temp is not None:
                    inert["stop_temp"] = float(r_temp)
                    inert["peak_temp"] = float(r_temp)
            else:
                if inert.get("was_active"):
                    inert["was_active"] = False
                    inert["stopped_ts"] = ts_now
                    if r_temp is not None:
                        inert["stop_temp"] = float(r_temp)
                        inert["peak_temp"] = float(r_temp)
                    inert["overshoot_c"] = 0.0
                    inert["committed"] = False
                stopped_ts = float(inert.get("stopped_ts") or 0.0)
                if stopped_ts > 0.0:
                    elapsed_stop = ts_now - stopped_ts
                    if r_temp is not None and inert.get("stop_temp") is not None:
                        if float(r_temp) > float(inert.get("peak_temp") or r_temp):
                            inert["peak_temp"] = float(r_temp)
                        cur_ov = round(max(0.0, float(inert["peak_temp"]) - float(inert["stop_temp"])), 2)
                        inert["overshoot_c"] = cur_ov
                    if elapsed_stop <= 900.0 and not active_cooling:
                        if r_temp is None or inert.get("stop_temp") is None or float(r_temp) >= (float(inert["stop_temp"]) - 0.05):
                            thermal_inertia_active = True
                            inertia_overshoot_c = float(inert.get("overshoot_c") or 0.0)
                    elif not inert.get("committed"):
                        inert["committed"] = True
                        ov_val = float(inert.get("overshoot_c") or 0.0)
                        if 0.0 <= ov_val <= 3.0:
                            tm_ov = self._room_thermal_models.setdefault(rid, {
                                "heat_rate": 1.2, "cool_rate": 0.4, "heat_samples": 0, "cool_samples": 0,
                                "cool_rate_per_dt": None, "heat_rate_per_wdt": None,
                                "cool_events": [], "heat_events": [], "overshoot_c": 0.0,
                            })
                            prev_ov = float(tm_ov.get("overshoot_c", 0.0) or 0.0)
                            tm_ov["overshoot_c"] = round((prev_ov * 0.7 + ov_val * 0.3) if prev_ov > 0 else ov_val, 2)

            passive_warming = False
            passive_temp_delta: float | None = None
            if r_temp is not None:
                samples = self._room_temp_samples.setdefault(rid, [])
                if not samples or (ts_now - samples[-1][0]) >= 600.0:
                    samples.append((ts_now, float(r_temp)))
                cutoff_1h = ts_now - 3600.0
                samples[:] = [pt for pt in samples if pt[0] >= cutoff_1h][-7:]
                if samples:
                    oldest_t = samples[0][1]
                    passive_temp_delta = round(float(r_temp) - oldest_t, 2)
                    if (
                        pump_running
                        and (not active_heating)
                        and (not all_hydro_valves_closed)
                        and not bool(getattr(self, "_last_extras", {}).get("cooling_mode_active", False))
                        and passive_temp_delta >= 0.1
                    ):
                        passive_warming = True

            if active_cooling:
                room_thermal_state = "cooling"
            elif active_heating:
                room_thermal_state = "active"
            elif has_passive_flow:
                room_thermal_state = "passive_flow"
            elif thermal_inertia_active:
                room_thermal_state = "inertia"
            elif all_hydro_valves_closed and pump_running:
                room_thermal_state = "valve_closed"
            else:
                room_thermal_state = "idle"
            self._room_last_thermal_state[rid] = room_thermal_state
            learned_overshoot = round(float((self._room_thermal_models.get(rid) or {}).get("overshoot_c", 0.0) or 0.0), 2)
            extras = getattr(self, "_last_extras", {})
            is_cool_now = bool(extras.get("cooling_mode_active", False))
            r_hum = self._get_float(room.get("room_humidity_sensor"))
            if r_hum is None:
                r_hum = extras.get("indoor_humidity")
            r_dp = extras.get("room_dew_points", {}).get(rid) or self._calc_dew_point(r_temp, r_hum)

            eff_target = rov["temp"] if (rov_active and rov["temp"] is not None) else room_targets.get(rid)
            if eff_target is None:
                for d in room.get("devices", []):
                    if d in slots:
                        eff_target = slots[d]["temp"]
                        break
            default_active_mode = "cool" if is_cool_now else "heat"
            r_hvac_mode = (
                rov["mode"]
                if rov_active
                else (default_active_mode if (active_srcs or any(slots.get(d, {}).get("on") for d in room.get("devices", []))) else "off")
            )
            rooms_live[rid] = {
                "id": rid,
                "name": room["name"],
                "room_temp_sensor": r_sensor,
                "room_temp": r_temp,
                "room_humidity": r_hum,
                "dew_point": r_dp,
                "effective_target": eff_target,
                "hvac_mode": r_hvac_mode,
                "active_heating": active_heating,
                "active_cooling": active_cooling,
                "thermal_state": room_thermal_state,
                "passive_flow": has_passive_flow,
                "thermal_inertia": thermal_inertia_active,
                "inertia_overshoot_c": inertia_overshoot_c,
                "learned_overshoot_c": learned_overshoot,
                "hydronic_valve_closed": all_hydro_valves_closed,
                "passive_warming": passive_warming,
                "passive_temp_delta": passive_temp_delta,
                "frost_enabled": bool(room.get("frost_enabled", True)),
                "frost_temp": room.get("frost_temp"),
                "active_heat_source": ", ".join(active_srcs) if active_srcs else None,
                "active_heat_source_names": [devices_live[d]["friendly_name"] for d in active_srcs if d in devices_live],
                "devices": list(room.get("devices", [])),
                "mirror_mode": room.get("mirror_mode", "per_device"),
                "hybrid_mirror_thermostats": list(room.get("hybrid_mirror_thermostats", [])),
                "wall_thermostats": (
                    list(room.get("hybrid_mirror_thermostats", []))
                    if room.get("mirror_mode") == "follow_active"
                    else list(dict.fromkeys(
                        wt for d in room.get("devices", []) for wt in self.schedule.get_device_mirror_thermostats(d)
                    ))
                ),
                "device_mirrors": [
                    {
                        "device_id": d,
                        "device_name": devices_live[d]["friendly_name"] if d in devices_live else d,
                        "mirrors": self.schedule.get_device_mirror_thermostats(d),
                    }
                    for d in room.get("devices", [])
                    if self.schedule.get_device_mirror_thermostats(d)
                ],
                "wall_display_only": bool(room.get("wall_display_only", False)),
                "manual_override_active": rov_active,
                "manual_override_remaining_min": rov_rem,
                "manual_override_source": rov.get("source") if rov_active else None,
                "boost_active": bool((rb_live := self.get_room_boost(rid, ts_now)) or (boost_rem > 0)),
                "room_boost_active": bool(rb_live),
                "boost_remaining_min": (
                    max(0, int(round((rb_live["until"] - ts_now) / 60.0)))
                    if rb_live
                    else (boost_rem if boost_rem > 0 else 0)
                ),
                "boost_delta": (
                    rb_live["delta"]
                    if rb_live
                    else (self._boost_delta if boost_rem > 0 else None)
                ),
                "room_temp_sensor": room.get("room_temp_sensor", ""),
                "room_humidity_sensor": room.get("room_humidity_sensor", ""),
                "presence_sensor": room.get("presence_sensor", ""),
                "presence_enabled": bool(room.get("presence_enabled", False)),
                "passive_gas_convectors": _room_pgas,
                "passive_gas_active": _room_pgas_active,
                "passive_gas_warning": _room_pgas_warn,
                "smart": self._room_smart_status.get(rid, {"state": "normal"}),
            }

        active_ac_count = sum(
            1
            for device in devices_live.values()
            if device["type"] == "ac" and (device["active_heating"] or device["active_cooling"])
        )
        any_ac_on = any(
            device["type"] == "ac" and device["hvac_mode"] in ("heat", "cool")
            for device in devices_live.values()
        )
        _a2w_live_info = getattr(self, "_last_extras", {}).get("a2w", {})
        a2w_active = bool(isinstance(_a2w_live_info, dict) and _a2w_live_info.get("active", False))
        active_de_watts = sum(
            float(device.get("live_power_watts") or 0.0)
            for device in devices_live.values()
            if device["type"] == "direct_electric" and device["active_heating"]
        )
        any_de_active = any(
            device["type"] == "direct_electric" and device["active_heating"]
            for device in devices_live.values()
        )
        _electric_modes = (
            MODE_PURE_PV,
            MODE_BATTERY,
            MODE_BIVALENT_COMFORT,
            MODE_MIN_TEMP_FALLBACK,
            MODE_AWAY_ECO,
            MODE_A2W_HEATING,
            MODE_A2W_PV_BUFFER,
            MODE_DIRECT_ELECTRIC,
            MODE_COOLING_PV,
            MODE_COOLING_BATTERY,
            MODE_COOLING_AC,
            MODE_COOLING_A2W,
        )
        electric_active = bool(
            (self.current_mode in _electric_modes and (any_ac_on or a2w_active or any_de_active))
            or (
                self.current_mode in (MODE_BOOST, MODE_FROST_ONLY)
                and (active_ac_count > 0 or a2w_active or any_de_active)
                and not fancoil_active
            )
        )

        electric_source_tag: str | None = None
        electric_pv_pct: int | None = None
        electric_backup: str | None = None
        if electric_active:
            electric_source_tag, electric_pv_pct, electric_backup = self._classify_electric_power_source(
                pv_watts, load_watts, soc
            )
            now_mono = time.monotonic()
            _log_key = (
                "electric_power_source_partial"
                if electric_source_tag == "electric_pv_partial"
                else "electric_power_source"
            )
            _log_params = {
                "source": electric_source_tag,
                "backup": electric_backup,
                "pv_w": int(round(max(0.0, float(pv_watts or 0.0)))),
                "load_w": int(round(max(0.0, float(load_watts or 0.0)))),
                "pv_pct": electric_pv_pct,
                "soc": int(round(float(soc))),
            }
            if self._last_electric_source is None:
                self._last_electric_source = electric_source_tag
                self._pending_electric_source = None
                self._pending_electric_source_since = 0.0
                self._log_decision(_log_key, _log_params)
            elif electric_source_tag != self._last_electric_source:
                if self._pending_electric_source != electric_source_tag:
                    self._pending_electric_source = electric_source_tag
                    self._pending_electric_source_since = now_mono
                elif (now_mono - self._pending_electric_source_since) >= 60.0:
                    self._last_electric_source = electric_source_tag
                    self._pending_electric_source = None
                    self._pending_electric_source_since = 0.0
                    self._log_decision(_log_key, _log_params)
            else:
                self._pending_electric_source = None
                self._pending_electric_source_since = 0.0
        else:
            self._last_electric_source = None
            self._pending_electric_source = None
            self._pending_electric_source_since = 0.0

        a2w_w = float(_a2w_live_info.get("power_watts") or 0.0) if a2w_active else 0.0
        _beta_live_devs = getattr(self, "_last_extras", {}).get("dc_inverter_beta", {})
        _beta_on_now = bool(self.cfg.get(CONF_DC_INVERTER_BETA_ENABLED, DEFAULT_DC_INVERTER_BETA_ENABLED))
        if (
            _beta_on_now
            and self.cfg.get(CONF_DC_INVERTER_OPT_BATTERY_ANALYTICS, DEFAULT_DC_INVERTER_OPT_BATTERY_ANALYTICS)
            and _beta_live_devs
        ):
            _ctype_now = str(self.cfg.get(CONF_DC_INVERTER_COMPRESSOR_TYPE, DEFAULT_DC_INVERTER_COMPRESSOR_TYPE) or "dc_inverter")
            _ac_elec_w = 0.0
            for eid_x, d_x in devices_live.items():
                if d_x["type"] == "ac" and (d_x["active_heating"] or d_x["active_cooling"]):
                    b_x = _beta_live_devs.get(eid_x)
                    if b_x and b_x.get("confidence") != "calibrating":
                        _ac_elec_w += float(b_x.get("raw_estimated_watts") or 12.0)
                    else:
                        _ac_elec_w += self._get_dc_beta_avg_w(eid_x, _ctype_now)
        else:
            _ac_elec_w = active_ac_count * float(self.cfg.get(CONF_AC_UNIT_WATTS, DEFAULT_AC_UNIT_WATTS))
        active_elec_watts = _ac_elec_w + a2w_w + active_de_watts
        runtime_mode = None
        estimated_watts = 0.0
        if electric_active and active_elec_watts > 0.0:
            if electric_source_tag == "electric_pv_free":
                runtime_mode = "pv"
                estimated_watts = active_elec_watts
            elif electric_source_tag == "electric_pv_partial":
                runtime_mode = "pv"
                estimated_watts = active_elec_watts * ((electric_pv_pct or 0) / 100.0)
            elif electric_source_tag == "electric_battery":
                runtime_mode = "battery"
                estimated_watts = active_elec_watts
        self._update_mode_statistics(runtime_mode, estimated_watts)
        self._record_timeline_point(
            ts_now,
            self.current_mode,
            bool(self._eco_state in ("eco_standby", "min_off_hold")),
            int(self._pure_pv_stage if self._pure_pv_active else 0),
            electric_source=electric_source_tag,
            pv_pct=electric_pv_pct,
            soc=soc if electric_active else None,
            backup=electric_backup if electric_source_tag == "electric_pv_partial" else None,
        )

        override_total = len(self._room_overrides) + len(self._manual_overrides)

        _cfg_idle_kw = float(self.cfg.get(CONF_PUMP_ECO_IDLE_LOSS_KW, DEFAULT_PUMP_ECO_IDLE_LOSS_KW) or 0.0)
        if _cfg_idle_kw > 0:
            _eco_idle_kw = _cfg_idle_kw
        else:
            _has_unvalved_loop = any(
                c.get("enabled", True) and (not c.get("control_entity")) and bool(c.get("devices"))
                for c in self.schedule.get_circuits()
            )
            _eco_idle_kw = 1.8 if _has_unvalved_loop else 0.8
        _buf_vol_l = max(0, int(self.cfg.get(CONF_BUFFER_VOLUME_LITERS, DEFAULT_BUFFER_VOLUME_LITERS) or 0))
        _buf_kwh_per_c = (_buf_vol_l * 0.0011628) if _buf_vol_l > 0 else 0.0

        _an_eco_standby = bool(self._eco_state in ("eco_standby", "min_off_hold"))
        if self.current_mode == MODE_FANCOIL and _an_eco_standby:
            _an_tag = "pump_eco_standby"
        elif electric_source_tag is not None:
            _an_tag = electric_source_tag
        else:
            _an_tag = self.current_mode
        _an_extras = getattr(self, "_last_extras", {})
        _is_antiseize_tick = bool(
            self._antiseize_started_at is not None
            or any(m.get("antiseize_start") is not None for m in self._circuit_pump_meta.values())
        )
        _is_stagnant_buf_tick = bool(
            self.subsystems.get(CONF_HAS_BUFFER)
            and self._buffer_trend == TREND_STAGNATING
            and abs(float(self._buffer_rate_c_per_h or 0.0)) < 0.5
        )
        self.analytics.record_tick(
            ts_now,
            _an_tag,
            outdoor_temp=outdoor_temp,
            buffer_temp=buffer_temp,
            flow_temp=_an_extras.get("flow_temp"),
            return_temp=return_temp,
            hydronic_delta_t=_an_extras.get("hydronic_delta_t"),
            hx_drop=_an_extras.get("heat_exchanger_drop"),
            pump_running=pump_running,
            eco_standby=_an_eco_standby and self.current_mode == MODE_FANCOIL,
            idle_loss_kw=_eco_idle_kw,
            active_elec_watts=active_elec_watts,
            electric_pv_pct=electric_pv_pct,
            is_priming=bool(self._hydronic_priming),
            is_antiseize=_is_antiseize_tick,
            is_stagnant_buffer=_is_stagnant_buf_tick,
        )
        try:
            self._feed_ml_store_and_anomalies(
                ts_now=ts_now,
                outdoor_temp=outdoor_temp,
                buffer_temp=buffer_temp,
                flow_temp=_an_extras.get("flow_temp"),
                return_temp=return_temp,
                hydronic_delta_t=_an_extras.get("hydronic_delta_t"),
                hx_drop=_an_extras.get("heat_exchanger_drop"),
                pump_running=pump_running,
                active_elec_watts=active_elec_watts,
                rooms_live=rooms_live,
                beta_devs=_beta_live_devs,
                is_mild_outside=bool(self._outdoor_is_mild),
                is_priming_or_antistick=bool(self._hydronic_priming or _is_antiseize_tick),
            )
        except Exception as _ml_err:
            _LOGGER.debug("Standalone ML collector hook error (non-blocking): %s", _ml_err)

        status = {
            "mode": self.current_mode,
            "control_mode": self.control_mode,
            "dry_run": self.dry_run,
            "dry_run_actions": list(self._dry_run_actions),
            "boost_active": boost_rem > 0,
            "boost_remaining_min": boost_rem,
            "boost_delta": self._boost_delta if boost_rem > 0 else None,
            "room_boost_count": sum(1 for r in rooms_live.values() if r.get("room_boost_active")),
            "fire_reminder_active": self._fire_reminder_active,
            "legacy_taken_over_count": sum(1 for v in self._legacy_automation_states.values() if v == "on"),
            "subsystems": dict(self.subsystems),
            "season_profile": self.schedule.active_season,
            "selected_template": self.schedule.get_selected_template_name(),
            "mode_reason": self._get_mode_reason(sensor_fault),
            "automation_enabled": self.automation_enabled,
            "auto_away_enabled": self.auto_away_enabled,
            "away_active": self._away_active,
            "pure_pv_active": self._pure_pv_active,
            "pure_pv_stage": self._pure_pv_stage,
            "solar_pause_blocked_by_cold": self._solar_pause_blocked_by_cold,
            "battery_can_discharge": self._battery_can_discharge,
            "battery_heating_active": self._battery_heating_active,
            "soc_start_percent": float(self.cfg.get(CONF_SOC_START, DEFAULT_SOC_START)),
            "soc_stop_percent": float(self.cfg.get(CONF_SOC_STOP, DEFAULT_SOC_STOP)),
            "buffer_overheat": self._buffer_overheat,
            "summer_standby": self._summer_standby,
            "sensor_fault": sensor_fault,
            "pump_configured": bool(self.cfg.get(CONF_PUMP_SWITCH) and (self.subsystems[CONF_HAS_BUFFER] or self.subsystems[CONF_HAS_FANCOILS])),
            "pump_auto_shutoff": bool(self.cfg.get(CONF_PUMP_AUTO_SHUTOFF, DEFAULT_PUMP_AUTO_SHUTOFF)),
            "pump_running": pump_running,
            "pump_eco": {
                "enabled": bool(self.cfg.get(CONF_PUMP_ECO_ENABLED, DEFAULT_PUMP_ECO_ENABLED)),
                "mode": self.cfg.get(CONF_PUMP_ECO_MODE, DEFAULT_PUMP_ECO_MODE),
                "preheat_min": int(self.cfg.get(CONF_PUMP_ECO_PREHEAT_MIN, DEFAULT_PUMP_ECO_PREHEAT_MIN)),
                "calculated_preheat_min": self._eco_calculated_preheat_min,
                "state": self._eco_state if bool(self.cfg.get(CONF_PUMP_ECO_ENABLED, DEFAULT_PUMP_ECO_ENABLED)) else "disabled",
                "k_factor": round(self._eco_k_factor, 1),
                "learned_samples": self._eco_learned_samples,
                "learning_ready": self._eco_learned_samples >= 3,
                "learning_active": self._eco_warmup_session is not None,
                "last_warmup_min": self._eco_last_warmup_min,
                "next_heat_in_min": self._eco_next_heat_in_min,
                "next_heat_label": self._eco_next_heat_label,
                "overrun_rem_min": self._eco_overrun_rem_min,
                "min_off_rem_min": self._eco_min_off_rem_min,
                "real_demand_count": self._eco_real_demand_count,
                "saved_min_today": int(round(self._eco_saved_sec_today / 60.0)),
                "saved_min_total": int(round(self._eco_saved_sec_total / 60.0)),
                "buffer_volume_liters": int(self.cfg.get(CONF_BUFFER_VOLUME_LITERS, DEFAULT_BUFFER_VOLUME_LITERS)),
                "idle_loss_kw_used": round(_eco_idle_kw, 2),
                "saved_kwh_today": round((self._eco_saved_sec_today / 3600.0) * _eco_idle_kw, 2),
                "saved_kwh_total": round((self._eco_saved_sec_total / 3600.0) * _eco_idle_kw, 2),
                "saved_buf_c_today": round(((self._eco_saved_sec_today / 3600.0) * _eco_idle_kw) / _buf_kwh_per_c, 1) if _buf_kwh_per_c > 0 else None,
                "saved_buf_c_total": round(((self._eco_saved_sec_total / 3600.0) * _eco_idle_kw) / _buf_kwh_per_c, 1) if _buf_kwh_per_c > 0 else None,
                "min_run_min": int(self.cfg.get(CONF_PUMP_ECO_MIN_RUN_MIN, DEFAULT_PUMP_ECO_MIN_RUN_MIN)),
                "min_off_min": int(self.cfg.get(CONF_PUMP_ECO_MIN_OFF_MIN, DEFAULT_PUMP_ECO_MIN_OFF_MIN)),
                "overrun_min": int(self.cfg.get(CONF_PUMP_ECO_OVERRUN_MIN, DEFAULT_PUMP_ECO_OVERRUN_MIN)),
                "window_hours": 72,
                "error_corr": round(self._eco_error_corr, 2),
                "hx_drop_c": round(self._eco_hx_drop_c, 1) if self._eco_hx_drop_c is not None else None,
                "outdoor_delta_t": self._eco_outdoor_delta_t,
                "depletion_latched": self._buffer_depletion_latched,
                "viability_reason": self._buffer_viability_reason,
            },
            "kids_control": {
                "enabled": bool(self.cfg.get(CONF_KIDS_CONTROL_ENABLED, DEFAULT_KIDS_CONTROL_ENABLED)),
                "pin_configured": bool(re.sub(r"\D", "", str(self.cfg.get(CONF_KIDS_PIN, DEFAULT_KIDS_PIN) or ""))),
                "pin_unlocked": self.is_kids_pin_unlocked(now_ts),
                "pin_unlock_remaining_min": (
                    max(1, int(math.ceil((self._kids_pin_unlock_until - now_ts) / 60.0)))
                    if self.is_kids_pin_unlocked(now_ts)
                    else 0
                ),
                "pin_unlock_min": int(self.cfg.get(CONF_KIDS_PIN_UNLOCK_MIN, DEFAULT_KIDS_PIN_UNLOCK_MIN)),
                "unlocked": self.is_kids_control_allowed(now_ts),
                "min_temp": float(self.cfg.get(CONF_KIDS_MIN_TEMP, DEFAULT_KIDS_MIN_TEMP)),
                "max_temp": float(self.cfg.get(CONF_KIDS_MAX_TEMP, DEFAULT_KIDS_MAX_TEMP)),
            },
            "fancoil_active": fancoil_active,
            "frost_any_active": any(v.get("frost") for v in frost_info.values()),
            "manual_override_count": override_total,
            "startup_grace_active": (time.monotonic() - self._started_at_mono) < max(0.0, float(self.cfg.get(CONF_STARTUP_GRACE_SEC, DEFAULT_STARTUP_GRACE_SEC))),
            "buffer_temp": buffer_temp,
            "flow_temp": getattr(self, "_last_extras", {}).get("flow_temp"),
            "return_temp": return_temp,
            "hydronic_delta_t": getattr(self, "_last_extras", {}).get("hydronic_delta_t"),
            "heat_exchanger_drop": getattr(self, "_last_extras", {}).get("heat_exchanger_drop"),
            "hydronic_priming": bool(getattr(self, "_last_extras", {}).get("hydronic_priming", False)),
            "source_faults": copy.deepcopy(self._source_faults),
            "indoor_temp": indoor_temp,
            "outdoor_temp": outdoor_temp,
            "outdoor_temp_source": outdoor_temp_source,
            "pv_watts": round(pv_watts, 0),
            "load_watts": round(load_watts, 0),
            "soc": round(soc, 1),
            "battery_power_watts": (
                -round(max(0.0, load_watts - pv_watts), 0)
                if (
                    getattr(self, "_last_extras", {}).get("battery_power_estimated")
                    and getattr(self, "_last_extras", {}).get("battery_state") == "idle"
                    and (
                        electric_source_tag == "electric_battery"
                        or (electric_source_tag == "electric_pv_partial" and electric_backup == "battery")
                    )
                    and (load_watts - pv_watts) >= 50.0
                )
                else getattr(self, "_last_extras", {}).get("battery_power_watts")
            ),
            "battery_state": (
                "discharging"
                if (
                    getattr(self, "_last_extras", {}).get("battery_power_estimated")
                    and getattr(self, "_last_extras", {}).get("battery_state") == "idle"
                    and (
                        electric_source_tag == "electric_battery"
                        or (electric_source_tag == "electric_pv_partial" and electric_backup == "battery")
                    )
                    and (load_watts - pv_watts) >= 50.0
                )
                else getattr(self, "_last_extras", {}).get("battery_state", "idle")
            ),
            "battery_charging": bool(getattr(self, "_last_extras", {}).get("battery_charging", False)),
            "battery_power_estimated": bool(getattr(self, "_last_extras", {}).get("battery_power_estimated", False)),
            "pv_coverage_pct": pv_coverage_pct,
            "buffer_delta_t": buffer_delta_t,
            "buffer_trend": self._buffer_trend,
            "buffer_rate_c_per_h": self._buffer_rate_c_per_h,
            "buffer_min_since_stop": self._buffer_min_since_stop,
            "cycle_week": cycle_week,
            "cycle_day": cycle_day,
            "active_special": active_special["name"] if active_special else None,
            "pv_runtime_hours": round(self._mode_runtime_seconds["pv"] / 3600, 2),
            "battery_runtime_hours": round(self._mode_runtime_seconds["battery"] / 3600, 2),
            "pv_estimated_energy_kwh": round(self._mode_energy_kwh["pv"], 4),
            "battery_estimated_energy_kwh": round(self._mode_energy_kwh["battery"], 4),
            "cooling_mode_active": bool(getattr(self, "_last_extras", {}).get("cooling_mode_active", False)),
            "indoor_humidity": getattr(self, "_last_extras", {}).get("indoor_humidity"),
            "indoor_dew_point": getattr(self, "_last_extras", {}).get("indoor_dew_point"),
            "safe_min_cool_flow": getattr(self, "_last_extras", {}).get("safe_min_cool_flow"),
            "dew_point_guard_active": bool(getattr(self, "_last_extras", {}).get("dew_point_guard_active", False)),
            "solar_thermal": getattr(self, "_last_extras", {}).get("solar_thermal", {"enabled": False}),
            "a2w": getattr(self, "_last_extras", {}).get("a2w", {"enabled": False}),
            "gas": getattr(self, "_last_extras", {}).get("gas", {"enabled": False}),
            "passive_gas_convectors": getattr(self, "_last_extras", {}).get("passive_gas_convectors", []),
            "direct_electric_watts": round(active_de_watts, 0),
            "circuits": circuits_live or [],
            "rooms": rooms_live,
            "devices": devices_live,
            "dc_inverter_beta": {
                "enabled": bool(self.cfg.get(CONF_DC_INVERTER_BETA_ENABLED, DEFAULT_DC_INVERTER_BETA_ENABLED)),
                "compressor_type": str(self.cfg.get(CONF_DC_INVERTER_COMPRESSOR_TYPE, DEFAULT_DC_INVERTER_COMPRESSOR_TYPE) or "dc_inverter"),
                "rolling_window_hours": int(self.cfg.get(CONF_DC_INVERTER_ROLLING_WINDOW_H, DEFAULT_DC_INVERTER_ROLLING_WINDOW_H) or 72),
                "sampling_mode": str(self.cfg.get(CONF_DC_INVERTER_SAMPLING_MODE, DEFAULT_DC_INVERTER_SAMPLING_MODE) or "event"),
                "show_power_flow": bool(self.cfg.get(CONF_DC_INVERTER_SHOW_POWER_FLOW, DEFAULT_DC_INVERTER_SHOW_POWER_FLOW)),
                "show_watts": bool(self.cfg.get(CONF_DC_INVERTER_SHOW_WATTS, DEFAULT_DC_INVERTER_SHOW_WATTS)),
                "show_pct": bool(self.cfg.get(CONF_DC_INVERTER_SHOW_PCT, DEFAULT_DC_INVERTER_SHOW_PCT)),
                "active_modules": [
                    k for k, ck in (
                        ("dynamic_pv", CONF_DC_INVERTER_OPT_DYNAMIC_PV),
                        ("proactive_offset", CONF_DC_INVERTER_OPT_PROACTIVE_OFFSET),
                        ("saturation_bivalent", CONF_DC_INVERTER_OPT_SATURATION_BIVALENT),
                        ("cop_zone", CONF_DC_INVERTER_OPT_COP_ZONE),
                        ("defrost_guard", CONF_DC_INVERTER_OPT_DEFROST_GUARD),
                        ("battery_analytics", CONF_DC_INVERTER_OPT_BATTERY_ANALYTICS),
                    )
                    if bool(self.cfg.get(ck, False))
                ],
                "engine_mode": (
                    "disabled"
                    if not bool(self.cfg.get(CONF_DC_INVERTER_BETA_ENABLED, DEFAULT_DC_INVERTER_BETA_ENABLED))
                    else (
                        "defrost"
                        if any(b.get("state") == "defrost" for b in getattr(self, "_last_extras", {}).get("dc_inverter_beta", {}).values())
                        else (
                            "saturated"
                            if any(b.get("state") == "saturated" for b in getattr(self, "_last_extras", {}).get("dc_inverter_beta", {}).values())
                            else (
                                "heating"
                                if any(b.get("state") == "heating" for b in getattr(self, "_last_extras", {}).get("dc_inverter_beta", {}).values())
                                else (
                                    "tray_heater"
                                    if any(b.get("state") == "tray_heater" for b in getattr(self, "_last_extras", {}).get("dc_inverter_beta", {}).values())
                                    else (
                                        "standby"
                                        if any(b.get("state") == "standby" for b in getattr(self, "_last_extras", {}).get("dc_inverter_beta", {}).values())
                                        else (
                                            "calibrating"
                                            if any(b.get("state") == "calibrating" for b in getattr(self, "_last_extras", {}).get("dc_inverter_beta", {}).values())
                                            else "off"
                                        )
                                    )
                                )
                            )
                        )
                    )
                ),
                "baseline_watts": (
                    round(float(self.cfg.get(CONF_DC_INVERTER_MANUAL_BASELINE_W)), 0)
                    if float(self.cfg.get(CONF_DC_INVERTER_MANUAL_BASELINE_W, 0.0) or 0.0) > 0.0
                    else (round(self._dc_beta_baseline_w, 0) if self._dc_beta_baseline_w is not None else None)
                ),
                "baseline_source": (
                    "manual"
                    if float(self.cfg.get(CONF_DC_INVERTER_MANUAL_BASELINE_W, 0.0) or 0.0) > 0.0
                    else self._dc_beta_baseline_source
                ),
                "net_load_watts": round(self._dc_beta_last_net_load, 0) if self._dc_beta_last_net_load is not None else None,
                "baseline_samples": len(self._dc_beta_base_ring),
                "valley_samples": len(self._dc_beta_valley_ring),
                "learned_samples_total": (
                    sum(len(v) for v in self._dc_beta_samples.values())
                    + int(self._dc_beta_totals.get("events_count", 0))
                ),
                "battery_autonomy_hours": (
                    self._compute_dc_beta_battery_autonomy(
                        soc, load_watts, pv_watts, getattr(self, "_last_extras", {}).get("battery_power_watts")
                    )
                    if bool(self.cfg.get(CONF_DC_INVERTER_BETA_ENABLED, DEFAULT_DC_INVERTER_BETA_ENABLED))
                    else None
                ),
                "saved_24h_kwh": round(float(self._dc_beta_totals.get("saved_24h_kwh", 0.0)), 3),
                "saved_total_kwh": round(float(self._dc_beta_totals.get("saved_total_kwh", 0.0)), 3),
                "pv_harvest_24h_kwh": round(float(self._dc_beta_totals.get("pv_harvest_24h_kwh", 0.0)), 3),
                "pv_harvest_total_kwh": round(float(self._dc_beta_totals.get("pv_harvest_total_kwh", 0.0)), 3),
                "real_24h_kwh": round(float(self._dc_beta_totals.get("real_24h_kwh", 0.0)), 3),
                "nominal_24h_kwh": round(float(self._dc_beta_totals.get("nominal_24h_kwh", 0.0)), 3),
                "events_count": int(self._dc_beta_totals.get("events_count", 0)),
                "scop_est": self._estimate_ac_scop(
                    outdoor_temp,
                    str(self.cfg.get(CONF_DC_INVERTER_COMPRESSOR_TYPE, DEFAULT_DC_INVERTER_COMPRESSOR_TYPE) or "dc_inverter"),
                ),
                "ecosystem_signature": self._dc_beta_eco_sig or self._compute_ecosystem_signature(),
                "learned_avg_watts_map": {k: round(v, 0) for k, v in self._dc_beta_avg_w.items()},
                "learned_peak_watts_map": {k: round(v, 0) for k, v in self._dc_beta_peak_w.items()},
                "devices": getattr(self, "_last_extras", {}).get("dc_inverter_beta", {}),
            },
            "ai_ml": {
                "collector_enabled": bool(self.cfg.get(CONF_ML_COLLECTOR_ENABLED, DEFAULT_ML_COLLECTOR_ENABLED)),
                "sample_interval_sec": int(self.cfg.get(CONF_ML_SAMPLE_INTERVAL_SEC, DEFAULT_ML_SAMPLE_INTERVAL_SEC) or DEFAULT_ML_SAMPLE_INTERVAL_SEC),
                "retention_days": int(self.cfg.get(CONF_ML_RETENTION_DAYS, DEFAULT_ML_RETENTION_DAYS) or DEFAULT_ML_RETENTION_DAYS),
                "link_enabled": bool(self.cfg.get(CONF_AI_ML_LINK_ENABLED, DEFAULT_AI_ML_LINK_ENABLED)),
                "bridge_mode": str(self.cfg.get(CONF_AI_ML_BRIDGE_MODE, DEFAULT_AI_ML_BRIDGE_MODE) or DEFAULT_AI_ML_BRIDGE_MODE),
                "provider": str(self.cfg.get(CONF_AI_ML_PROVIDER, DEFAULT_AI_ML_PROVIDER) or DEFAULT_AI_ML_PROVIDER),
                "endpoint_url": str(self.cfg.get(CONF_AI_ML_ENDPOINT_URL, DEFAULT_AI_ML_ENDPOINT_URL) or ""),
                "model": str(self.cfg.get(CONF_AI_ML_MODEL, DEFAULT_AI_ML_MODEL) or ""),
                "has_api_key": bool(str(self.cfg.get(CONF_AI_ML_API_KEY, "") or "").strip()),
                "poll_interval_min": int(self.cfg.get(CONF_AI_ML_POLL_INTERVAL_MIN, DEFAULT_AI_ML_POLL_INTERVAL_MIN) or DEFAULT_AI_ML_POLL_INTERVAL_MIN),
                "link_state": self.ai_bridge.resolve_config_state(self.cfg)[0],
                "last_seen_ts": round(self.ai_bridge.last_seen_ts, 0) if self.ai_bridge.last_seen_ts else None,
                "last_error": self.ai_bridge.last_error,
                "proto_ver": AI_ML_PROTO_VER,
                "feature_sig": FEATURE_SIG,
                "require_review": bool(self.cfg.get(CONF_AI_ML_REQUIRE_REVIEW, DEFAULT_AI_ML_REQUIRE_REVIEW)),
                "notify_review": bool(self.cfg.get(CONF_AI_ML_NOTIFY_REVIEW, DEFAULT_AI_ML_NOTIFY_REVIEW)),
                "eco_sig_id": self._dc_beta_eco_sig or self._compute_ecosystem_signature(),
                "last_verdict": self.ai_bridge.last_verdict if self.ai_bridge.last_verdict != "off" else self._ai_ml_last_verdict,
                **self.ml_store.cached_summary,
            },
            "smart_energy": {
                "optimal_start_enabled": bool(self.cfg.get(CONF_OPTIMAL_START_ENABLED, DEFAULT_OPTIMAL_START_ENABLED)),
                "optimal_stop_enabled": bool(self.cfg.get(CONF_OPTIMAL_STOP_ENABLED, DEFAULT_OPTIMAL_STOP_ENABLED)),
                "passive_solar_gain_guard": bool(self.cfg.get(CONF_PASSIVE_SOLAR_GAIN_GUARD, DEFAULT_PASSIVE_SOLAR_GAIN_GUARD)),
                "weather_comp_enabled": bool(self.cfg.get(CONF_WEATHER_COMP_ENABLED, DEFAULT_WEATHER_COMP_ENABLED)),
                "weather_comp_target": self._weather_comp_target,
                "pv_forecast_watts": self._pv_forecast_watts,
                "forecast_min_outdoor": self._forecast_min_outdoor,
                "active_optimal_start_rooms": [rid for rid, st in self._room_smart_status.items() if st.get("optimal_start_active")],
                "active_optimal_stop_rooms": [rid for rid, st in self._room_smart_status.items() if st.get("optimal_stop_active")],
                "active_presence_eco_rooms": [rid for rid, st in self._room_smart_status.items() if st.get("presence_away")],
                "active_solar_gain_rooms": [rid for rid, st in self._room_smart_status.items() if st.get("passive_solar_active")],
                "active_forecast_wait_rooms": [rid for rid, st in self._room_smart_status.items() if st.get("forecast_solar_wait")],
                "active_forecast_preheat_rooms": [rid for rid, st in self._room_smart_status.items() if st.get("forecast_preheat")],
            },
            "electric_power_source": {
                "active": electric_active,
                "source": electric_source_tag,
                "pv_pct": electric_pv_pct,
                "backup": electric_backup,
                "active_ac_count": active_ac_count,
                "a2w_active": a2w_active,
            },
            "timeline_24h": list(self._timeline_24h),
            "decision_log": list(self._decision_log),
            "startup_snapshot": self._startup_snapshot,
            "learning": self.learner.get_status(list(self.schedule.fancoils) + list(self.schedule.acs) + list(self.schedule.direct_electrics) + list(self.schedule.gas_convectors), list(self.schedule.acs)),
        }
        self.hass.async_create_task(self._sync_notifications(status))
        return status

    def _get_mode_reason(self, sensor_fault: bool) -> str:
        if sensor_fault:
            return "sensor_fault"
        if self._buffer_overheat:
            return "buffer_overheat"
        if self.current_mode == MODE_FROST_ONLY:
            return "frost_protection"
        if self.control_mode == CONTROL_MODE_PAUSED:
            return "manual_pause"
        if self._summer_standby and not getattr(self, "_last_extras", {}).get("cooling_mode_active", False):
            return "summer_standby"
        if self.current_mode == MODE_BOOST:
            return "boost_active"
        if (
            self.control_mode == CONTROL_MODE_COMFORT
            and self.current_mode == MODE_BIVALENT_COMFORT
        ):
            return "manual_comfort"
        if self.schedule.selected_template_id:
            return "selected_schedule_template"
        return {
            MODE_PURE_PV: "pv_surplus",
            MODE_BATTERY: "battery_available",
            MODE_FANCOIL: "buffer_ready",
            MODE_A2W_HEATING: "a2w_heating",
            MODE_A2W_PV_BUFFER: "a2w_pv_buffer",
            MODE_GAS_HEATING: "gas_heating",
            MODE_COOLING_PV: "cooling_pv",
            MODE_COOLING_BATTERY: "cooling_battery",
            MODE_COOLING_AC: "cooling_ac",
            MODE_COOLING_A2W: "cooling_a2w",
            MODE_AWAY_ECO: "away_or_vacation",
            MODE_BIVALENT_COMFORT: "mild_outdoor",
            MODE_MIN_TEMP_FALLBACK: "indoor_below_minimum",
            MODE_STANDBY: "no_heating_demand",
            MODE_PAUSED: "manual_pause",
            MODE_SUMMER_STANDBY: "summer_standby",
            MODE_SENSOR_FAULT: "sensor_fault",
            MODE_BUFFER_OVERHEAT: "buffer_overheat",
            MODE_BOOST: "boost_active",
        }.get(self.current_mode, "no_heating_demand")

    def _update_mode_statistics(self, runtime_mode: str | None, active_power_watts: float) -> None:
        now = time.monotonic()
        previous_mode = self._stats_last_mode
        if self._stats_last_update is not None:
            elapsed = min(max(now - self._stats_last_update, 0.0), 90.0)
            if previous_mode == "pv":
                self._mode_runtime_seconds["pv"] += elapsed
                self._mode_energy_kwh["pv"] += (
                    self._stats_last_power_watts * elapsed / 3_600_000
                )
            elif previous_mode == "battery":
                self._mode_runtime_seconds["battery"] += elapsed
                self._mode_energy_kwh["battery"] += (
                    self._stats_last_power_watts * elapsed / 3_600_000
                )
        self._stats_last_update = now
        mode_changed = self._stats_last_mode != runtime_mode
        self._stats_last_mode = runtime_mode
        self._stats_last_power_watts = active_power_watts
        if (
            mode_changed
            or now - self._stats_last_persist >= 900
            or "mode_runtime_seconds" not in self._last_saved_snapshot
            or "mode_energy_kwh" not in self._last_saved_snapshot
        ):
            self._stats_last_persist = now - 901
            self.hass.async_create_task(self._async_persist_runtime())

    async def _sync_notifications(self, status: dict[str, Any]) -> None:
        is_hungarian = (self.hass.config.language or "en").lower().startswith("hu")
        title = "Hibrid fűtésvezérlő" if is_hungarian else "Hybrid Heating Controller"
        desired: dict[str, str] = {}
        if status["sensor_fault"]:
            desired["sensor_fault"] = (
                "A puffertartály vagy a visszatérő ág hőmérséklet-érzékelője nem érhető el."
                if is_hungarian
                else "The buffer or return-water temperature sensor is unavailable."
            )
        if status["buffer_overheat"]:
            desired["buffer_overheat"] = (
                f"Puffertúlmelegedés-védelem aktív ({status['buffer_temp']} °C)."
                if is_hungarian
                else f"Buffer overheat protection is active ({status['buffer_temp']} °C)."
            )
        if status.get("fire_reminder_active"):
            desired["fire_reminder"] = (
                f"Ideje begyújtani: a puffer {status['buffer_temp']} °C, kint {status['outdoor_temp']} °C."
                if is_hungarian
                else f"Time to light the boiler: buffer is {status['buffer_temp']} °C, outdoor is {status['outdoor_temp']} °C."
            )
        unavailable = [
            device["friendly_name"]
            for device in status["devices"].values()
            if device["hvac_mode"] in ("unknown", "unavailable")
        ]
        if unavailable:
            desired["unavailable_devices"] = (
                ("Nem elérhető fűtőeszközök: " if is_hungarian else "Unavailable heating devices: ")
                + ", ".join(unavailable)
            )
        sensor_issues = [
            device["friendly_name"]
            for device in status["devices"].values()
            if device["room_sensor_fault"] or device["window_sensor_fault"]
        ]
        if sensor_issues:
            desired["room_sensor_fault"] = (
                (
                    "Helyiségi hőmérő vagy ablak-/ajtóérzékelő nem érhető el: "
                    if is_hungarian
                    else "Room temperature or window/door sensor unavailable: "
                )
                + ", ".join(sensor_issues)
            )

        for key, message in desired.items():
            if self._active_notifications.get(key) != message:
                persistent_notification.async_create(
                    self.hass,
                    message,
                    title=title,
                    notification_id=f"{DOMAIN}_{self.entry_id}_{key}",
                )
                self._active_notifications[key] = message
        active_s_faults = status.get("source_faults") or {}
        if active_s_faults:
            f_desc = ", ".join(f"{k} ({v.get('reason', 'fault')})" for k, v in active_s_faults.items())
            desired["source_fault"] = (
                f"Hőforrás/keringés hiba észlelve, tartalékra váltva: {f_desc}."
                if is_hungarian
                else f"Heat source / circulation fault detected, switched to backup: {f_desc}."
            )
        notification_keys = {
            "sensor_fault",
            "buffer_overheat",
            "fire_reminder",
            "unavailable_devices",
            "room_sensor_fault",
            "source_fault",
        }
        stale = set(self._active_notifications) - set(desired)
        if not self._notifications_initialized:
            stale.update(notification_keys - set(desired))
            self._notifications_initialized = True
        for key in stale:
            persistent_notification.async_dismiss(self.hass, f"{DOMAIN}_{self.entry_id}_{key}")
            self._active_notifications.pop(key, None)

    def _notify_pending_anomaly(self, anomaly_type: str, summary: str) -> None:
        if not bool(self.cfg.get(CONF_AI_ML_NOTIFY_REVIEW, DEFAULT_AI_ML_NOTIFY_REVIEW)):
            return
        try:
            lang = str(getattr(getattr(self.hass, "config", None), "language", "en") or "en").lower()
            is_hu = lang.startswith("hu")
            title = "Hybrid Heating — ML/AI anomália felülvizsgálat" if is_hu else "Hybrid Heating — ML/AI Anomaly Review"
            msg = (
                f"Új jóváhagyásra váró tétel ({anomaly_type}): {summary}. "
                "Nyisd meg a Hibrid Fűtés panel fejlécében az AI gombot az ok megjelöléséhez vagy jóváhagyásához."
                if is_hu
                else f"New item awaiting review ({anomaly_type}): {summary}. "
                "Open the AI button in the Hybrid Heating topbar to approve or label the physical cause."
            )
            persistent_notification.async_create(
                self.hass, msg, title=title, notification_id=f"{DOMAIN}_ai_ml_review"
            )
        except Exception:
            pass

    def _register_ml_targets(self, eco_sig: str) -> None:
        """Registers stable anonymized integer indices (ml_target_map) for all configured devices/zones."""
        if not hasattr(self, "ml_store") or self.ml_store is None:
            return
        for ac in sorted(str(x) for x in (self.cfg.get(CONF_ACS) or [])):
            self.ml_store.ensure_target_idx(eco_sig, ac, "ac")
        for fc in sorted(str(x) for x in (self.cfg.get(CONF_FANCOILS) or [])):
            self.ml_store.ensure_target_idx(eco_sig, fc, "fancoil")
        if self.cfg.get(CONF_BUFFER_TEMP):
            self.ml_store.ensure_target_idx(eco_sig, "buffer", "buffer")
            self.ml_store.ensure_target_idx(eco_sig, "buffer_hx", "buffer")
        for room in (self.schedule.get_rooms() or []):
            rid = str(room.get("id") or "")
            if rid:
                self.ml_store.ensure_target_idx(eco_sig, f"room:{rid}", "room")

    def evaluate_ai_proposal_gate(
        self,
        proposal: dict[str, Any],
        *,
        ts_unix: float | None = None,
        provider: str | None = None,
    ) -> dict[str, Any]:
        """Deterministic ML safety gate accepting either closed-vocabulary {'v','req','ops'} or legacy proposals.
        Never mutates live heating directly."""
        from .ai_bridge import decode_and_validate_ops
        now_ts = float(ts_unix or time.time())
        link_on = bool(self.cfg.get(CONF_AI_ML_LINK_ENABLED, DEFAULT_AI_ML_LINK_ENABLED))
        mode = str(self.cfg.get(CONF_AI_ML_BRIDGE_MODE, DEFAULT_AI_ML_BRIDGE_MODE) or "shadow_only")
        if not link_on or mode == "off":
            self._ai_ml_last_verdict = "off"
            return {"verdict": "off", "applied": False, "quarantined": False}

        eco_sig = self._dc_beta_eco_sig or self._compute_ecosystem_signature()
        self._register_ml_targets(eco_sig)
        req_review = bool(self.cfg.get(CONF_AI_ML_REQUIRE_REVIEW, DEFAULT_AI_ML_REQUIRE_REVIEW))
        eff_prov = str(provider or self.cfg.get(CONF_AI_ML_PROVIDER, DEFAULT_AI_ML_PROVIDER) or "local_http")

        if isinstance(proposal, dict) and "ops" in proposal:
            tmap = self.ml_store.get_target_map(eco_sig)
            valid_indices = {int(m["idx"]) for m in tmap}
            res = decode_and_validate_ops(
                proposal,
                expected_req_id=proposal.get("req"),
                valid_target_indices=valid_indices,
                issued_ts=float(proposal.get("issued_ts") or now_ts),
                now_ts=now_ts,
                bridge_mode=mode,
                require_review=req_review,
            )
            if not res["ok"]:
                self._ai_ml_last_verdict = "reject"
                return {"verdict": "reject", "applied": False, "quarantined": False, "error": res.get("error")}
            quarantined = False
            last_v = "pass"
            for dec in res["decisions"]:
                last_v = dec["verdict"]
                if dec.get("quarantine"):
                    quarantined = True
                    resolved = self.ml_store.resolve_entity_by_idx(eco_sig, dec["target_idx"])
                    tlbl = resolved[0] if resolved else f"idx_{dec['target_idx']}"
                    op_name = AI_ML_OP_CODES.get(dec["op_code"], str(dec["op_code"]))
                    summ = f"{eff_prov} [{op_name} idx={dec['target_idx']} val={dec['val_int']} conf={dec['confidence']}%] — {dec['reason']}"
                    added = self.ml_store.record_anomaly_review(
                        now_ts, eco_sig, source="ai", provider=eff_prov,
                        req_id=res.get("req_id"), proto_ver=AI_ML_PROTO_VER,
                        op_code=dec["op_code"], target_idx=dec["target_idx"],
                        val_int=dec["val_int"], confidence=dec["confidence"], ttl_sec=dec["ttl_sec"],
                        anomaly_type=dec["reason"], room_or_entity=tlbl, summary=summ,
                        proposal=proposal, ml_verdict=dec["verdict"], dedup_sec=0.0,
                    )
                    if added:
                        self._notify_pending_anomaly(dec["reason"], summ)
            self._ai_ml_last_verdict = last_v
            self._ai_ml_last_bridge_ts = now_ts
            return {"verdict": last_v, "applied": False, "quarantined": quarantined, "decisions": res["decisions"]}

        # Legacy dict fallback -> translate into op_code=1 (AC_OFFSET) tenths of °C
        delta_t_req = float(proposal.get("target_delta_c") or 0.0)
        val_tenths = int(round(delta_t_req * 10.0))
        target_str = str(proposal.get("target") or "system")
        tidx = self.ml_store.ensure_target_idx(eco_sig, target_str, "ac" if target_str.startswith("climate.") else "system")
        suspicious = abs(delta_t_req) > 2.0 or bool(proposal.get("force_override"))
        if suspicious and req_review:
            self._ai_ml_last_verdict = "hold"
            self._ai_ml_last_bridge_ts = now_ts
            summary = str(proposal.get("summary") or f"AI javaslat kilengés (ΔT={delta_t_req:+.1f} °C)")
            added = self.ml_store.record_anomaly_review(
                now_ts, eco_sig, source="ai", provider=eff_prov,
                op_code=1, target_idx=tidx, val_int=val_tenths, confidence=int(proposal.get("confidence") or 50),
                anomaly_type="ai_proposal_out_of_bounds", room_or_entity=target_str,
                summary=summary, proposal=proposal, ml_verdict="hold",
            )
            if added:
                self._notify_pending_anomaly("ai_proposal_out_of_bounds", summary)
            return {"verdict": "hold", "applied": False, "quarantined": True}

        self._ai_ml_last_verdict = "shadow_pass" if mode == "shadow_only" else "pass"
        self._ai_ml_last_bridge_ts = now_ts
        return {"verdict": self._ai_ml_last_verdict, "applied": False, "quarantined": False}

    def _feed_ml_store_and_anomalies(
        self,
        *,
        ts_now: float,
        outdoor_temp: float | None,
        buffer_temp: float | None,
        flow_temp: float | None,
        return_temp: float | None,
        hydronic_delta_t: float | None,
        hx_drop: float | None,
        pump_running: bool,
        active_elec_watts: float,
        rooms_live: dict[str, dict[str, Any]],
        beta_devs: dict[str, dict[str, Any]],
        is_mild_outside: bool,
        is_priming_or_antistick: bool,
    ) -> None:
        """Non-blocking standalone ML numerical collector & closed-vocabulary AI bridge trigger.
        When BOTH ml_collector_enabled and ai_ml_link_enabled are False (default), does ZERO work."""
        collector_on = bool(self.cfg.get(CONF_ML_COLLECTOR_ENABLED, DEFAULT_ML_COLLECTOR_ENABLED))
        sample_sec = int(self.cfg.get(CONF_ML_SAMPLE_INTERVAL_SEC, DEFAULT_ML_SAMPLE_INTERVAL_SEC) or DEFAULT_ML_SAMPLE_INTERVAL_SEC)
        ret_days = int(self.cfg.get(CONF_ML_RETENTION_DAYS, DEFAULT_ML_RETENTION_DAYS) or DEFAULT_ML_RETENTION_DAYS)
        self.ml_store.configure(retention_days=ret_days, sample_interval_sec=sample_sec)

        eco_sig = self._dc_beta_eco_sig or self._compute_ecosystem_signature()
        link_state_hint, _prov, _ep, _mod, _key = self.ai_bridge.resolve_config_state(self.cfg)
        if link_state_hint == "disabled":
            self._ai_ml_last_verdict = "off"

        if not collector_on and link_state_hint in ("disabled", "no_endpoint"):
            self._ml_last_acc_ts = None
            return

        self._register_ml_targets(eco_sig)

        dt_s = 0.0
        if self._ml_last_acc_ts is not None:
            dt_s = max(0.0, min(120.0, ts_now - self._ml_last_acc_ts))
        self._ml_last_acc_ts = ts_now
        if dt_s > 0.0:
            self._ml_in_energy_wh_acc += max(0.0, float(active_elec_watts)) * (dt_s / 3600.0)
            scop_avg = self._estimate_ac_scop(
                outdoor_temp,
                str(self.cfg.get(CONF_DC_INVERTER_COMPRESSOR_TYPE, DEFAULT_DC_INVERTER_COMPRESSOR_TYPE) or "dc_inverter"),
            )
            hydronic_w = 0.0
            if pump_running and hydronic_delta_t is not None and hydronic_delta_t > 0.2 and not is_priming_or_antistick:
                hydronic_w = max(0.0, float(hydronic_delta_t) * 210.0)
            self._ml_out_heat_wh_acc += (max(0.0, float(active_elec_watts)) * scop_avg + hydronic_w) * (dt_s / 3600.0)

        room_temps = [float(r["current_temp"]) for r in (rooms_live or {}).values() if r.get("current_temp") is not None]
        indoor_avg_c = (sum(room_temps) / len(room_temps)) if room_temps else None

        decay_rates: list[float] = []
        anomaly_hit = False
        if collector_on:
            if self._buffer_viability_reason == "priming_stalled":
                anomaly_hit = True
                tidx = self.ml_store.ensure_target_idx(eco_sig, "buffer", "buffer")
                summ = f"Puffer előkeringetés elakadt (puffer={buffer_temp}°C, visszatérő={return_temp}°C)"
                if self.ml_store.record_anomaly_review(
                    ts_now, eco_sig, source="ml", provider="ml",
                    op_code=5, target_idx=tidx, val_int=5,
                    anomaly_type="buffer_priming_stalled", room_or_entity="buffer", summary=summ,
                    proposal={"buffer_temp": buffer_temp, "return_temp": return_temp, "flow_temp": flow_temp},
                    ml_verdict="hold",
                ):
                    self._notify_pending_anomaly("buffer_priming_stalled", summ)

            if (
                pump_running
                and not is_priming_or_antistick
                and hx_drop is not None
                and self._eco_hx_drop_c is not None
                and self._eco_hx_samples >= 5
                and float(hx_drop) >= max(9.0, float(self._eco_hx_drop_c) + 5.0)
            ):
                anomaly_hit = True
                tidx = self.ml_store.ensure_target_idx(eco_sig, "buffer_hx", "buffer")
                summ = f"Hőcserélő-esés kiugrás: {round(float(hx_drop), 1)} °C (tanult: {round(float(self._eco_hx_drop_c), 1)} °C)"
                if self.ml_store.record_anomaly_review(
                    ts_now, eco_sig, source="ml", provider="ml",
                    op_code=5, target_idx=tidx, val_int=3,
                    anomaly_type="hx_drop_spike", room_or_entity="buffer_hx", summary=summ,
                    proposal={"hx_drop": round(float(hx_drop), 2), "learned_hx_drop": round(float(self._eco_hx_drop_c), 2)},
                    ml_verdict="hold",
                ):
                    self._notify_pending_anomaly("hx_drop_spike", summ)

            for ac_eid, bd in (beta_devs or {}).items():
                tidx = self.ml_store.ensure_target_idx(eco_sig, ac_eid, "ac")
                if bool(bd.get("saturated")) and is_mild_outside and outdoor_temp is not None and outdoor_temp >= 4.0:
                    anomaly_hit = True
                    summ = f"Klíma telítődés enyhe időben ({ac_eid}, kint={outdoor_temp}°C, ΔT={bd.get('delta_t')}°C)"
                    if self.ml_store.record_anomaly_review(
                        ts_now, eco_sig, source="ml", provider="ml",
                        op_code=5, target_idx=tidx, val_int=1,
                        anomaly_type="ac_saturation_mild", room_or_entity=ac_eid, summary=summ,
                        proposal={"outdoor_temp": outdoor_temp, "delta_t": bd.get("delta_t"), "est_w": bd.get("raw_estimated_watts")},
                        ml_verdict="hold",
                    ):
                        self._notify_pending_anomaly("ac_saturation_mild", summ)
                elif (
                    bd.get("state") == "heating"
                    and not bd.get("spike_guarded")
                    and ac_eid in self._dc_beta_avg_w
                    and len(self._dc_beta_samples.get(ac_eid) or []) >= 12
                ):
                    avg_w = float(self._dc_beta_avg_w[ac_eid])
                    est_w = float(bd.get("raw_estimated_watts") or 0.0)
                    if avg_w >= 200.0 and abs(est_w - avg_w) / avg_w >= 0.70 and est_w >= 350.0:
                        anomaly_hit = True
                        summ = f"Klíma teljesítmény-eltérés ({ac_eid}: ~{int(est_w)}W vs tanult ~{int(avg_w)}W)"
                        if self.ml_store.record_anomaly_review(
                            ts_now, eco_sig, source="ml", provider="ml",
                            op_code=5, target_idx=tidx, val_int=1,
                            anomaly_type="ac_power_drift", room_or_entity=ac_eid, summary=summ,
                            proposal={"est_w": est_w, "learned_avg_w": avg_w, "delta_t": bd.get("delta_t")},
                            ml_verdict="hold",
                        ):
                            self._notify_pending_anomaly("ac_power_drift", summ)

            for rid, rinfo in (rooms_live or {}).items():
                rt = rinfo.get("current_temp")
                if rt is None:
                    continue
                rt_f = float(rt)
                prev = self._ml_room_prev.get(rid)
                if prev is not None:
                    dt_r = ts_now - prev[0]
                    if dt_r >= 300.0:
                        rate_h = ((rt_f - prev[1]) / dt_r) * 3600.0
                        decay_rates.append(rate_h)
                        if (
                            rinfo.get("active_heating")
                            and not rinfo.get("window_open")
                            and (prev[1] - rt_f) >= 1.2
                            and dt_r <= 900.0
                        ):
                            anomaly_hit = True
                            rname = str(rinfo.get("name") or rid)
                            tidx = self.ml_store.ensure_target_idx(eco_sig, f"room:{rid}", "room")
                            summ = f"Gyors szobahűlés fűtés közben ({rname}: -{round(prev[1] - rt_f, 1)} °C / {int(round(dt_r/60))} perc)"
                            if self.ml_store.record_anomaly_review(
                                ts_now, eco_sig, source="ml", provider="ml",
                                op_code=5, target_idx=tidx, val_int=2,
                                anomaly_type="rapid_room_cooling", room_or_entity=rname, summary=summ,
                                proposal={"room_id": rid, "prev_temp": prev[1], "curr_temp": rt_f, "dt_sec": round(dt_r, 0)},
                                ml_verdict="hold",
                            ):
                                self._notify_pending_anomaly("rapid_room_cooling", summ)
                        self._ml_room_prev[rid] = (ts_now, rt_f)
                else:
                    self._ml_room_prev[rid] = (ts_now, rt_f)

        avg_decay = (sum(decay_rates) / len(decay_rates)) if decay_rates else None
        x_vec = build_feature_vector(
            buffer_top_c=buffer_temp,
            flow_c=flow_temp,
            buffer_ret_c=return_temp,
            ambient_c=outdoor_temp,
            indoor_avg_c=indoor_avg_c,
            in_energy_wh=self._ml_in_energy_wh_acc,
            out_heat_wh=self._ml_out_heat_wh_acc,
            delta_t_c=hydronic_delta_t,
            hx_drop_c=hx_drop,
            decay_dt_per_h=avg_decay,
            is_mild_outside=is_mild_outside,
            is_priming_or_antistick=is_priming_or_antistick,
        )
        self._ml_last_x_vec = x_vec

        if collector_on:
            wrote = self.ml_store.record_sample(
                ts_now,
                eco_sig,
                proto_ver=AI_ML_PROTO_VER,
                feature_sig=FEATURE_SIG,
                x_vec=x_vec,
                sample_sec=sample_sec,
                in_energy_wh=self._ml_in_energy_wh_acc,
                out_heat_wh=self._ml_out_heat_wh_acc,
                delta_t_c=hydronic_delta_t,
                decay_dt_per_h=avg_decay,
                ambient_c=outdoor_temp,
                buffer_top_c=buffer_temp,
                buffer_ret_c=return_temp,
                hx_drop_c=hx_drop,
                is_mild_outside=is_mild_outside,
                is_priming_or_antistick=is_priming_or_antistick,
                anomaly_flag=anomaly_hit,
                exclude_training=bool(is_priming_or_antistick or anomaly_hit),
                meta={
                    "mode": self.current_mode,
                    "pump": bool(pump_running),
                    "beta_on": bool(self.cfg.get(CONF_DC_INVERTER_BETA_ENABLED, False)),
                    "passive_flow_rooms": sum(1 for r in (rooms_live or {}).values() if r.get("thermal_state") == "passive_flow"),
                    "inertia_rooms": sum(1 for r in (rooms_live or {}).values() if r.get("thermal_state") == "inertia"),
                    "valve_closed_rooms": sum(1 for r in (rooms_live or {}).values() if r.get("hydronic_valve_closed")),
                },
            )
            if wrote:
                self._ml_in_energy_wh_acc = 0.0
                self._ml_out_heat_wh_acc = 0.0

        # Non-blocking background AI bridge cycle ONLY if enabled & endpoint/key configured
        if link_state_hint not in ("disabled", "no_endpoint") and hasattr(self.hass, "async_create_task"):
            self.hass.async_create_task(
                self.ai_bridge.async_run_cycle(
                    dict(self.cfg),
                    eco_sig_id=eco_sig,
                    x_vec=list(x_vec),
                    on_quarantine=self._notify_pending_anomaly,
                    force=False,
                )
            )
