"""Constants for Hybrid Heating Controller."""

DOMAIN = "hybrid_heating"
VERSION = "2.5.2"
PANEL_URL_PATH = "hybrid-heating"
STATIC_URL_PATH = "/hybrid_heating_static"

PLATFORMS = ["switch", "binary_sensor", "sensor", "select", "climate"]

# Modular subsystem flags (nothing is mandatory)
CONF_HAS_BUFFER = "has_buffer"
CONF_HAS_FANCOILS = "has_fancoils"
CONF_HAS_ACS = "has_acs"
CONF_HAS_PV = "has_pv"
CONF_HAS_BATTERY = "has_battery"
CONF_HAS_SOLAR_THERMAL = "has_solar_thermal"
CONF_HAS_A2W = "has_a2w_heatpump"
CONF_HAS_GAS = "has_gas_boiler"
CONF_HAS_DIRECT_ELECTRIC = "has_direct_electric"
CONF_HAS_GAS_CONVECTOR = "has_gas_convector"

# Hydraulic coupling modes (per heat source)
COUPLING_MAIN_BUFFER = "main_buffer"
COUPLING_OWN_BUFFER = "own_buffer"
COUPLING_DIRECT = "direct"
COUPLING_MODES = [COUPLING_MAIN_BUFFER, COUPLING_OWN_BUFFER, COUPLING_DIRECT]

# Priority presets
PRIO_MILD_BUFFER_A2W_AC_GAS = "buffer_a2w_ac_gas"
PRIO_MILD_A2W_BUFFER_AC_GAS = "a2w_buffer_ac_gas"
PRIO_MILD_AC_A2W_BUFFER_GAS = "ac_a2w_buffer_gas"
PRIO_MILD_GAS_BUFFER_A2W_AC = "gas_buffer_a2w_ac"
PRIO_MILD_OPTIONS = [
    PRIO_MILD_BUFFER_A2W_AC_GAS,
    PRIO_MILD_A2W_BUFFER_AC_GAS,
    PRIO_MILD_AC_A2W_BUFFER_GAS,
    PRIO_MILD_GAS_BUFFER_A2W_AC,
]

PRIO_COLD_BUFFER_GAS_A2W_AC = "buffer_gas_a2w_ac"
PRIO_COLD_BUFFER_A2W_GAS_AC = "buffer_a2w_gas_ac"
PRIO_COLD_GAS_BUFFER_A2W_AC = "gas_buffer_a2w_ac"
PRIO_COLD_A2W_GAS_BUFFER_AC = "a2w_gas_buffer_ac"
PRIO_COLD_OPTIONS = [
    PRIO_COLD_BUFFER_GAS_A2W_AC,
    PRIO_COLD_BUFFER_A2W_GAS_AC,
    PRIO_COLD_GAS_BUFFER_A2W_AC,
    PRIO_COLD_A2W_GAS_BUFFER_AC,
]

# Core entities (all optional depending on selected subsystems)
CONF_BUFFER_TEMP = "buffer_temp_sensor"
CONF_RETURN_TEMP = "return_temp_sensor"
CONF_INDOOR_TEMP = "indoor_temp_sensor"
CONF_INDOOR_HUMIDITY = "indoor_humidity_sensor"
CONF_OUTDOOR_TEMP = "outdoor_temp_sensor"
CONF_PUMP_SWITCH = "pump_switch"
CONF_FANCOILS = "fancoil_climates"
CONF_ACS = "ac_climates"
CONF_DIRECT_ELECTRICS = "direct_electric_entities"
CONF_GAS_CONVECTORS = "gas_convector_entities"
CONF_PV_POWER = "pv_power_sensor"
CONF_LOAD_POWER = "load_power_sensor"
CONF_BATTERY_SOC = "battery_soc_sensor"
CONF_BATTERY_POWER = "battery_power_sensor"
CONF_BATTERY_POWER_INVERT = "battery_power_invert_sign"
CONF_DC_INVERTER_BETA_ENABLED = "dc_inverter_beta_enabled"
CONF_DC_INVERTER_COMPRESSOR_TYPE = "dc_inverter_compressor_type"
CONF_DC_INVERTER_SHOW_POWER_FLOW = "dc_inverter_show_power_flow"
CONF_DC_INVERTER_SHOW_WATTS = "dc_inverter_show_watts"
CONF_DC_INVERTER_SHOW_PCT = "dc_inverter_show_pct"
CONF_DC_INVERTER_MANUAL_BASELINE_W = "dc_inverter_manual_baseline_w"
CONF_DC_INVERTER_ROLLING_WINDOW_H = "dc_inverter_rolling_window_hours"
CONF_DC_INVERTER_SAMPLING_MODE = "dc_inverter_sampling_mode"
CONF_DC_INVERTER_OPT_DYNAMIC_PV = "dc_inverter_opt_dynamic_pv"
CONF_DC_INVERTER_OPT_PROACTIVE_OFFSET = "dc_inverter_opt_proactive_offset"
CONF_DC_INVERTER_OPT_SATURATION_BIVALENT = "dc_inverter_opt_saturation_bivalent"
CONF_DC_INVERTER_OPT_COP_ZONE = "dc_inverter_opt_cop_zone"
CONF_DC_INVERTER_OPT_DEFROST_GUARD = "dc_inverter_opt_defrost_guard"
CONF_DC_INVERTER_OPT_BATTERY_ANALYTICS = "dc_inverter_opt_battery_analytics"
CONF_BATTERY_CAPACITY_KWH = "battery_capacity_kwh"
DC_INVERTER_ROLLING_WINDOWS = (24, 72, 168)
DC_INVERTER_SAMPLING_MODES = ("event", "state_only", "hourly_only")
DC_INVERTER_COMPRESSOR_TYPES = ("ac", "ac_inverter", "dc_inverter")

# v2.5.1 Standalone ML Collector (hybrid_heating_ml.db) & Toggleable AI-ML Bridge
CONF_ML_COLLECTOR_ENABLED = "ml_collector_enabled"
CONF_ML_SAMPLE_INTERVAL_SEC = "ml_sample_interval_sec"
CONF_ML_RETENTION_DAYS = "ml_retention_days"
CONF_AI_ML_LINK_ENABLED = "ai_ml_link_enabled"
CONF_AI_ML_BRIDGE_MODE = "ai_ml_bridge_mode"
CONF_AI_ML_REQUIRE_REVIEW = "ai_ml_require_review"
CONF_AI_ML_NOTIFY_REVIEW = "ai_ml_notify_review"
CONF_AI_ML_PROVIDER = "ai_ml_provider"
CONF_AI_ML_ENDPOINT_URL = "ai_ml_endpoint_url"
CONF_AI_ML_MODEL = "ai_ml_model"
CONF_AI_ML_API_KEY = "ai_ml_api_key"
CONF_AI_ML_POLL_INTERVAL_MIN = "ai_ml_poll_interval_min"

ML_SAMPLE_INTERVALS = (300, 600)
AI_ML_BRIDGE_MODES = ("off", "shadow_only", "advisory")
AI_ML_PROVIDERS = ("none", "local_http", "gemini_api")
AI_ML_LINK_STATES = ("disabled", "no_endpoint", "offline", "online")
AI_ANOMALY_REASONS = ("ac_swap", "open_window", "sensor_fault", "manual_change", "other")

# Closed-vocabulary symmetric ML <-> AI protocol (v1)
AI_ML_PROTO_VER = 1
AI_ML_FEATURE_LAYOUT = (
    "buffer_top_c",
    "flow_c",
    "buffer_ret_c",
    "ambient_c",
    "indoor_avg_c",
    "in_energy_wh",
    "out_heat_wh",
    "delta_t_c",
    "hx_drop_c",
    "decay_dt_per_h",
    "is_mild_outside",
    "is_priming_or_antistick",
)
AI_ML_OP_CODES = {
    0: "NOOP",
    1: "AC_OFFSET",
    2: "PREHEAT_LEAD",
    3: "PV_STORAGE",
    4: "BIVALENT_BIAS",
    5: "FLAG_ANOMALY",
}
AI_ML_OP_BOUNDS = {
    0: (0, 0),
    1: (-10, 10),   # tenths of °C (±1.0 °C)
    2: (-10, 15),   # minutes (-10..+15 min)
    3: (0, 10),     # tenths of °C (0..+1.0 °C)
    4: (-20, 20),   # tenths of °C (±2.0 °C)
    5: (1, 5),      # reason_id (1..5), always pending_review
}
AI_ML_REASON_TO_ID = {
    "approved": 0,
    "ac_swap": 1,
    "open_window": 2,
    "sensor_fault": 3,
    "manual_change": 4,
    "other": 5,
}
AI_ML_ID_TO_REASON = {v: k for k, v in AI_ML_REASON_TO_ID.items()}
AI_ML_API_KEY_MASK = "__STORED_API_KEY__"

CONF_PRESENCE_ENTITY = "presence_entity"

# Solar Thermal entities & params
CONF_SOLAR_THERMAL_COUPLING = "solar_thermal_coupling"
CONF_SOLAR_THERMAL_FLOW = "solar_thermal_flow_sensor"
CONF_SOLAR_THERMAL_RETURN = "solar_thermal_return_sensor"
CONF_SOLAR_THERMAL_PUMP = "solar_thermal_pump_switch"
CONF_SOLAR_THERMAL_BUFFER = "solar_thermal_buffer_sensor"
CONF_SOLAR_THERMAL_START_DELTA = "solar_thermal_start_delta"
CONF_SOLAR_THERMAL_STOP_DELTA = "solar_thermal_stop_delta"
CONF_SOLAR_THERMAL_MAX_TEMP = "solar_thermal_max_temp"

# Air-to-Water Heat Pump entities & params
CONF_A2W_COUPLING = "a2w_coupling"
CONF_A2W_CLIMATE = "a2w_climate"
CONF_A2W_SWITCH = "a2w_switch"
CONF_A2W_FLOW = "a2w_flow_sensor"
CONF_A2W_RETURN = "a2w_return_sensor"
CONF_A2W_POWER = "a2w_power_sensor"
CONF_A2W_BUFFER = "a2w_buffer_sensor"
CONF_A2W_BIVALENT = "a2w_bivalent_temp"
CONF_A2W_BUFFER_TARGET = "a2w_buffer_target_temp"
CONF_A2W_PV_BOOST_DELTA = "a2w_pv_boost_delta"
CONF_A2W_COOLING_ENABLED = "a2w_cooling_enabled"
CONF_A2W_COOL_MIN_FLOW = "a2w_cool_min_flow_temp"
CONF_A2W_DEW_POINT_MARGIN = "a2w_dew_point_margin"

# Gas Central Heating Boiler entities & params
CONF_GAS_COUPLING = "gas_coupling"
CONF_GAS_CLIMATE = "gas_boiler_climate"
CONF_GAS_SWITCH = "gas_boiler_switch"
CONF_GAS_FLOW = "gas_flow_sensor"
CONF_GAS_RETURN = "gas_return_sensor"
CONF_GAS_BUFFER = "gas_buffer_sensor"
CONF_GAS_BUFFER_MIN = "gas_buffer_min_temp"
CONF_GAS_BUFFER_MAX = "gas_buffer_max_temp"

# Priorities & Summer HVAC Cooling
CONF_PRIORITY_MILD = "heating_priority_mild"
CONF_PRIORITY_COLD = "heating_priority_cold"
CONF_AUTO_SUMMER_COOLING = "auto_summer_cooling"
CONF_COOLING_OUTDOOR_START = "cooling_outdoor_start_temp"

# Legacy automation takeover & shutdown snapshot
CONF_LEGACY_AUTOMATIONS = "legacy_automations"
CONF_RESTORE_LEGACY_ON_PAUSE = "restore_legacy_on_pause"
CONF_PAUSE_BEHAVIOR = "pause_behavior"
CONF_DRY_RUN = "dry_run_mode"

# Buffer & Fancoil / Hydronic thresholds
CONF_BUFFER_MIN = "buffer_min_temp"
CONF_BUFFER_MAX_SAFETY = "buffer_max_safety_temp"
CONF_RETURN_MIN = "return_min_temp"
CONF_PUMP_AUTO_SHUTOFF = "pump_auto_shutoff"

# PV & Battery thresholds
CONF_PV_COVERAGE_PCT = "pv_coverage_percent"
CONF_AC_UNIT_WATTS = "ac_unit_watts"
CONF_PV_START_DELAY = "pv_start_delay_sec"
CONF_PV_STOP_DELAY = "pv_stop_delay_sec"
CONF_AC_STAGGER_SEC = "ac_stagger_sec"
CONF_SOC_START = "soc_start_percent"
CONF_SOC_STOP = "soc_stop_percent"
CONF_SOLAR_PAUSES_FANCOIL = "solar_pauses_fancoil"
CONF_BUFFER_PRIORITY_OVER_BATTERY = "buffer_priority_over_battery"
CONF_PV_ALLOW_PARTIAL_STAGING = "pv_allow_partial_staging"
CONF_PV_WAIT_BATTERY_RECHARGE = "pv_wait_battery_recharge"
CONF_SOLAR_PAUSE_MIN_OUTDOOR_ENABLED = "solar_pause_min_outdoor_enabled"
CONF_SOLAR_PAUSE_MIN_OUTDOOR_TEMP = "solar_pause_min_outdoor_temp"

# Bivalent, Fallback & Auto-Away
CONF_OUTDOOR_BIVALENT = "outdoor_bivalent_temp"
CONF_INDOOR_MIN_TEMP = "indoor_min_temp"
CONF_AWAY_START_HOUR = "away_start_hour"
CONF_AWAY_BUFFER_DELTA = "away_buffer_delta_t"
CONF_AC_AWAY_TARGET = "ac_away_target_temp"
CONF_AWAY_ONLY_BELOW_BIVALENT = "away_only_below_bivalent"

# Safety, Frost, Compressor, Summer, Anti-seize, Window & Manual Override
CONF_FROST_TEMP = "frost_protection_temp"
CONF_AC_MIN_RUN_MIN = "ac_min_run_minutes"
CONF_AC_MIN_OFF_MIN = "ac_min_off_minutes"
CONF_SUMMER_CUTOFF = "summer_outdoor_cutoff"
CONF_PUMP_ANTISEIZE = "pump_antiseize_enabled"
CONF_PUMP_ECO_ENABLED = "pump_eco_enabled"
CONF_PUMP_ECO_MODE = "pump_eco_mode"
CONF_PUMP_ECO_PREHEAT_MIN = "pump_eco_preheat_min"
CONF_PUMP_ECO_MIN_RUN_MIN = "pump_eco_min_run_min"
CONF_PUMP_ECO_MIN_OFF_MIN = "pump_eco_min_off_min"
CONF_PUMP_ECO_OVERRUN_MIN = "pump_eco_overrun_min"
CONF_BUFFER_VOLUME_LITERS = "buffer_volume_liters"
CONF_PUMP_ECO_IDLE_LOSS_KW = "pump_eco_idle_loss_kw"
CONF_ANALYTICS_RETENTION_DAYS = "analytics_retention_days"
CONF_DIRECT_ELECTRIC_UNIT_WATTS = "direct_electric_unit_watts"
CONF_DIRECT_ELECTRIC_ALLOW_BATTERY = "direct_electric_allow_battery"
CONF_DIRECT_ELECTRIC_PV_DUMP = "direct_electric_pv_dump"
CONF_DIRECT_ELECTRIC_MIN_SWITCH_SEC = "direct_electric_min_switch_sec"
CONF_GAS_CONVECTOR_HEAT_THRESHOLD = "gas_convector_heat_threshold"
CONF_GAS_CONVECTOR_MIN_SWITCH_SEC = "gas_convector_min_switch_sec"
CONF_KIDS_CONTROL_ENABLED = "kids_control_enabled"
CONF_KIDS_MIN_TEMP = "kids_min_temp"
CONF_KIDS_MAX_TEMP = "kids_max_temp"
CONF_KIDS_PIN = "kids_pin"
CONF_KIDS_PIN_UNLOCK_MIN = "kids_pin_unlock_min"
CONF_WINDOW_DELAY_SEC = "window_open_delay_sec"
CONF_WINDOW_CLOSE_DELAY_SEC = "window_close_delay_sec"
CONF_MANUAL_OVERRIDE_MIN = "manual_override_minutes"
CONF_STARTUP_GRACE_SEC = "startup_grace_sec"
CONF_CLEAR_OVERRIDES_ON_RESTART = "clear_overrides_on_restart"
CONF_OVERRIDE_MIN_TEMP = "manual_override_min_temp"
CONF_OVERRIDE_MAX_TEMP = "manual_override_max_temp"

# Comfort & Calibration: Dynamic AC calibration, Night fan, Boost, Fire reminder
CONF_DYNAMIC_AC_CALIBRATION = "dynamic_ac_calibration"
CONF_DYNAMIC_AC_CALIB_MODE = "dynamic_ac_calib_mode"
CONF_DYNAMIC_AC_CALIB_INTERVAL_MIN = "dynamic_ac_calib_interval_min"

CALIB_MODE_PERSIST = "persist"
CALIB_MODE_SESSION = "session"
CALIB_MODE_RESET_ON_START = "reset_on_start"
CALIB_MODES = [CALIB_MODE_PERSIST, CALIB_MODE_SESSION, CALIB_MODE_RESET_ON_START]
CONF_NIGHT_FAN_ENABLED = "night_fan_enabled"
CONF_NIGHT_FAN_START_HOUR = "night_fan_start_hour"
CONF_NIGHT_FAN_END_HOUR = "night_fan_end_hour"
CONF_NIGHT_FAN_MODE = "night_fan_mode"
CONF_DAY_FAN_MODE = "day_fan_mode"
CONF_BOOST_MINUTES = "boost_minutes"
CONF_BOOST_DELTA_TEMP = "boost_delta_temp"
CONF_BOOST_COOL_DELTA_TEMP = "boost_cool_delta_temp"
CONF_BOOST_DUAL_SOURCE = "boost_dual_source"
CONF_FIRE_REMINDER_ENABLED = "fire_reminder_enabled"
CONF_FIRE_REMINDER_BUFFER_TEMP = "fire_reminder_buffer_temp"
CONF_FIRE_REMINDER_START_HOUR = "fire_reminder_start_hour"
CONF_FIRE_REMINDER_END_HOUR = "fire_reminder_end_hour"
CONF_FIRE_REMINDER_MUTE_SOLAR = "fire_reminder_mute_during_solar"
CONF_FIRE_REMINDER_DYING_FIRE = "fire_reminder_on_dying_fire"

# Recorder / Diagnostics toggle
CONF_ENABLE_DIAGNOSTICS = "enable_diagnostics"

# Defaults
DEFAULT_BUFFER_MIN = 40.0
DEFAULT_BUFFER_MAX_SAFETY = 80.0
DEFAULT_RETURN_MIN = 30.0
DEFAULT_PUMP_AUTO_SHUTOFF = False
PUMP_ECO_MODE_AUTO = "auto"
PUMP_ECO_MODE_MANUAL = "manual"
PUMP_ECO_MODES = [PUMP_ECO_MODE_AUTO, PUMP_ECO_MODE_MANUAL]
DEFAULT_PUMP_ECO_ENABLED = False
DEFAULT_PUMP_ECO_MODE = PUMP_ECO_MODE_AUTO
DEFAULT_PUMP_ECO_PREHEAT_MIN = 10
DEFAULT_PUMP_ECO_MIN_RUN_MIN = 10
DEFAULT_PUMP_ECO_MIN_OFF_MIN = 15
DEFAULT_PUMP_ECO_OVERRUN_MIN = 2
DEFAULT_BUFFER_VOLUME_LITERS = 500
DEFAULT_PUMP_ECO_IDLE_LOSS_KW = 0.0
DEFAULT_ANALYTICS_RETENTION_DAYS = 180
DEFAULT_DIRECT_ELECTRIC_UNIT_WATTS = 1500.0
DEFAULT_DIRECT_ELECTRIC_ALLOW_BATTERY = False
DEFAULT_DIRECT_ELECTRIC_PV_DUMP = True
DEFAULT_DIRECT_ELECTRIC_MIN_SWITCH_SEC = 120
DEFAULT_GAS_CONVECTOR_HEAT_THRESHOLD = 38.0
DEFAULT_GAS_CONVECTOR_MIN_SWITCH_SEC = 180
DEFAULT_KIDS_CONTROL_ENABLED = False
DEFAULT_KIDS_MIN_TEMP = 19.5
DEFAULT_KIDS_MAX_TEMP = 23.0
DEFAULT_KIDS_PIN = ""
DEFAULT_KIDS_PIN_UNLOCK_MIN = 15
DEFAULT_PV_COVERAGE_PCT = 100.0
DEFAULT_AC_UNIT_WATTS = 700.0
DEFAULT_PV_START_DELAY = 180
DEFAULT_PV_STOP_DELAY = 300
DEFAULT_AC_STAGGER_SEC = 7
DEFAULT_SOC_START = 35.0
DEFAULT_SOC_STOP = 30.0
DEFAULT_BATTERY_POWER_INVERT = False
DEFAULT_DC_INVERTER_BETA_ENABLED = False
DEFAULT_DC_INVERTER_COMPRESSOR_TYPE = "dc_inverter"
DEFAULT_DC_INVERTER_SHOW_POWER_FLOW = False
DEFAULT_DC_INVERTER_SHOW_WATTS = True
DEFAULT_DC_INVERTER_SHOW_PCT = True
DEFAULT_DC_INVERTER_MANUAL_BASELINE_W = 0.0
DEFAULT_DC_INVERTER_ROLLING_WINDOW_H = 72
DEFAULT_DC_INVERTER_SAMPLING_MODE = "event"
DEFAULT_DC_INVERTER_OPT_DYNAMIC_PV = False
DEFAULT_DC_INVERTER_OPT_PROACTIVE_OFFSET = False
DEFAULT_DC_INVERTER_OPT_SATURATION_BIVALENT = False
DEFAULT_DC_INVERTER_OPT_COP_ZONE = False
DEFAULT_DC_INVERTER_OPT_DEFROST_GUARD = False
DEFAULT_DC_INVERTER_OPT_BATTERY_ANALYTICS = False

DEFAULT_ML_COLLECTOR_ENABLED = False
DEFAULT_ML_SAMPLE_INTERVAL_SEC = 600
DEFAULT_ML_RETENTION_DAYS = 365
DEFAULT_AI_ML_LINK_ENABLED = False
DEFAULT_AI_ML_BRIDGE_MODE = "shadow_only"
DEFAULT_AI_ML_REQUIRE_REVIEW = True
DEFAULT_AI_ML_NOTIFY_REVIEW = True
DEFAULT_AI_ML_PROVIDER = "none"
DEFAULT_AI_ML_ENDPOINT_URL = ""
DEFAULT_AI_ML_MODEL = ""
DEFAULT_AI_ML_API_KEY = ""
DEFAULT_AI_ML_POLL_INTERVAL_MIN = 60

DEFAULT_BATTERY_CAPACITY_KWH = 10.0
DEFAULT_SOLAR_PAUSE_MIN_OUTDOOR_ENABLED = True
DEFAULT_BUFFER_PRIORITY_OVER_BATTERY = True
DEFAULT_PV_ALLOW_PARTIAL_STAGING = True
DEFAULT_PV_WAIT_BATTERY_RECHARGE = True
DEFAULT_SOLAR_PAUSE_MIN_OUTDOOR_TEMP = -5.0
DEFAULT_OUTDOOR_BIVALENT = 0.0
DEFAULT_INDOOR_MIN_TEMP = 20.0
DEFAULT_AWAY_START_HOUR = 17
DEFAULT_AWAY_BUFFER_DELTA = 2.0
DEFAULT_AC_AWAY_TARGET = 17.0
DEFAULT_FROST_TEMP = 16.0
DEFAULT_AC_MIN_RUN_MIN = 15
DEFAULT_AC_MIN_OFF_MIN = 10
DEFAULT_SUMMER_CUTOFF = 18.0
DEFAULT_WINDOW_OPEN_DELAY_SEC = 30
DEFAULT_WINDOW_CLOSE_DELAY_SEC = 10
DEFAULT_MANUAL_OVERRIDE_MIN = 120
DEFAULT_STARTUP_GRACE_SEC = 120
DEFAULT_CLEAR_OVERRIDES_ON_RESTART = False
DEFAULT_OVERRIDE_MIN_TEMP = 17.0
DEFAULT_OVERRIDE_MAX_TEMP = 26.0
DEFAULT_NIGHT_FAN_START_HOUR = 21
DEFAULT_NIGHT_FAN_END_HOUR = 7
DEFAULT_NIGHT_FAN_MODE = "quiet"
DEFAULT_DAY_FAN_MODE = "auto"
DEFAULT_DYNAMIC_AC_CALIB_MODE = CALIB_MODE_PERSIST
DEFAULT_DYNAMIC_AC_CALIB_INTERVAL_MIN = 5
DEFAULT_BOOST_MINUTES = 60
DEFAULT_BOOST_DELTA_TEMP = 2.0
DEFAULT_BOOST_COOL_DELTA_TEMP = 1.0
DEFAULT_BOOST_DUAL_SOURCE = True
DEFAULT_FIRE_REMINDER_BUFFER_TEMP = 45.0
DEFAULT_FIRE_REMINDER_START_HOUR = 7
DEFAULT_FIRE_REMINDER_END_HOUR = 22
DEFAULT_FIRE_REMINDER_MUTE_SOLAR = True
DEFAULT_FIRE_REMINDER_DYING_FIRE = True

# New defaults (v1.6.0)
DEFAULT_SOLAR_THERMAL_COUPLING = COUPLING_MAIN_BUFFER
DEFAULT_SOLAR_THERMAL_START_DELTA = 6.0
DEFAULT_SOLAR_THERMAL_STOP_DELTA = 2.0
DEFAULT_SOLAR_THERMAL_MAX_TEMP = 80.0
DEFAULT_A2W_COUPLING = COUPLING_DIRECT
DEFAULT_A2W_BIVALENT = -5.0
DEFAULT_A2W_BUFFER_TARGET = 45.0
DEFAULT_A2W_PV_BOOST_DELTA = 5.0
DEFAULT_A2W_COOLING_ENABLED = True
DEFAULT_A2W_COOL_MIN_FLOW = 14.0
DEFAULT_A2W_DEW_POINT_MARGIN = 2.0
DEFAULT_GAS_COUPLING = COUPLING_DIRECT
DEFAULT_GAS_BUFFER_MIN = 45.0
DEFAULT_GAS_BUFFER_MAX = 55.0
DEFAULT_PRIORITY_MILD = PRIO_MILD_BUFFER_A2W_AC_GAS
DEFAULT_PRIORITY_COLD = PRIO_COLD_BUFFER_GAS_A2W_AC
DEFAULT_AUTO_SUMMER_COOLING = False
DEFAULT_COOLING_OUTDOOR_START = 24.0

TREND_RISING = "rising"
TREND_STAGNATING = "stagnating"
TREND_COOLING = "cooling"

PAUSE_BEHAVIOR_ONLY = "pause_only"
PAUSE_BEHAVIOR_RESTORE = "restore_snapshot"
PAUSE_BEHAVIOR_ALL_OFF = "all_off"
PAUSE_BEHAVIORS = [PAUSE_BEHAVIOR_ONLY, PAUSE_BEHAVIOR_RESTORE, PAUSE_BEHAVIOR_ALL_OFF]

# Modes (canonical translation keys)
MODE_PAUSED = "paused"
MODE_SUMMER_STANDBY = "summer_standby"
MODE_SENSOR_FAULT = "sensor_fault"
MODE_BUFFER_OVERHEAT = "buffer_overheat_cooling"
MODE_BOOST = "boost_heating"
MODE_PURE_PV = "pure_pv_heating"
MODE_BATTERY = "battery_heating"
MODE_FANCOIL = "fancoil_heating"
MODE_A2W_HEATING = "a2w_heating"
MODE_A2W_PV_BUFFER = "a2w_pv_buffer_heating"
MODE_GAS_HEATING = "gas_heating"
MODE_DIRECT_ELECTRIC = "direct_electric_heating"
MODE_GAS_CONVECTOR = "gas_convector_heating"
MODE_AWAY_ECO = "away_eco_heating"
MODE_BIVALENT_COMFORT = "bivalent_comfort_heating"
MODE_MIN_TEMP_FALLBACK = "min_temp_fallback_heating"
MODE_FROST_ONLY = "frost_protection_only"
MODE_COOLING_PV = "cooling_pv"
MODE_COOLING_BATTERY = "cooling_battery"
MODE_COOLING_AC = "cooling_ac"
MODE_COOLING_A2W = "cooling_a2w"
MODE_STANDBY = "standby"

CONTROL_MODE_AUTO = "automatic"
CONTROL_MODE_COMFORT = "comfort"
CONTROL_MODE_COOL = "cooling"
CONTROL_MODE_PAUSED = "paused"
CONTROL_MODES = [CONTROL_MODE_AUTO, CONTROL_MODE_COMFORT, CONTROL_MODE_COOL, CONTROL_MODE_PAUSED]

SEASON_WINTER = "winter"
SEASON_SUMMER = "summer"
SEASONS = [SEASON_WINTER, SEASON_SUMMER]

ALL_MODES = [
    MODE_PAUSED,
    MODE_SUMMER_STANDBY,
    MODE_SENSOR_FAULT,
    MODE_BUFFER_OVERHEAT,
    MODE_BOOST,
    MODE_PURE_PV,
    MODE_BATTERY,
    MODE_FANCOIL,
    MODE_A2W_HEATING,
    MODE_A2W_PV_BUFFER,
    MODE_GAS_HEATING,
    MODE_AWAY_ECO,
    MODE_BIVALENT_COMFORT,
    MODE_MIN_TEMP_FALLBACK,
    MODE_FROST_ONLY,
    MODE_COOLING_PV,
    MODE_COOLING_BATTERY,
    MODE_COOLING_AC,
    MODE_COOLING_A2W,
    MODE_STANDBY,
]

COOLING_MODES = frozenset({"cool", "dry", "fan_only"})

SIDEBAR_TITLES = {
    "hu": "Hibrid Fűtés",
    "en": "Hybrid Heating",
}

EVENT_FIRE_REMINDER = "hybrid_heating_fire_reminder"
DEFAULT_WEATHER_FALLBACK = "weather.forecast_home"
STORAGE_VERSION = 1


def infer_subsystems(cfg: dict) -> dict[str, bool]:
    """Infer active subsystem flags with backward compatibility for v1.2.x–v1.5.x configs."""
    return {
        CONF_HAS_BUFFER: bool(cfg.get(CONF_HAS_BUFFER, bool(cfg.get(CONF_BUFFER_TEMP)))),
        CONF_HAS_FANCOILS: bool(cfg.get(CONF_HAS_FANCOILS, bool(cfg.get(CONF_FANCOILS)))),
        CONF_HAS_ACS: bool(cfg.get(CONF_HAS_ACS, bool(cfg.get(CONF_ACS)))),
        CONF_HAS_PV: bool(cfg.get(CONF_HAS_PV, bool(cfg.get(CONF_PV_POWER)))),
        CONF_HAS_BATTERY: bool(cfg.get(CONF_HAS_BATTERY, bool(cfg.get(CONF_BATTERY_SOC)))),
        CONF_HAS_SOLAR_THERMAL: bool(cfg.get(CONF_HAS_SOLAR_THERMAL, bool(cfg.get(CONF_SOLAR_THERMAL_FLOW)))),
        CONF_HAS_A2W: bool(cfg.get(CONF_HAS_A2W, bool(cfg.get(CONF_A2W_CLIMATE) or cfg.get(CONF_A2W_SWITCH)))),
        CONF_HAS_GAS: bool(cfg.get(CONF_HAS_GAS, bool(cfg.get(CONF_GAS_CLIMATE) or cfg.get(CONF_GAS_SWITCH)))),
        CONF_HAS_DIRECT_ELECTRIC: bool(cfg.get(CONF_HAS_DIRECT_ELECTRIC, bool(cfg.get(CONF_DIRECT_ELECTRICS)))),
        CONF_HAS_GAS_CONVECTOR: bool(cfg.get(CONF_HAS_GAS_CONVECTOR, bool(cfg.get(CONF_GAS_CONVECTORS)))),
    }



# v2.0.0 Pure Energy-Saving Physics, Forecast, Weather Curve & Room Presence
CONF_OPTIMAL_START_ENABLED = "optimal_start_enabled"
CONF_OPTIMAL_START_MAX_LEAD_MIN = "optimal_start_max_lead_min"
CONF_OPTIMAL_STOP_ENABLED = "optimal_stop_enabled"
CONF_OPTIMAL_STOP_MAX_LEAD_MIN = "optimal_stop_max_lead_min"
CONF_PASSIVE_SOLAR_GAIN_GUARD = "passive_solar_gain_guard"

CONF_PV_FORECAST_SENSOR = "pv_forecast_sensor"
CONF_FORECAST_SOLAR_WAIT_ENABLED = "forecast_solar_wait_enabled"
CONF_FORECAST_SOLAR_WAIT_WATTS = "forecast_solar_wait_watts"
CONF_FORECAST_SOLAR_WAIT_DELTA = "forecast_solar_wait_delta"
CONF_FORECAST_PREHEAT_ENABLED = "forecast_preheat_enabled"
CONF_FORECAST_PREHEAT_COLD_TEMP = "forecast_preheat_cold_temp"
CONF_FORECAST_PREHEAT_DELTA = "forecast_preheat_delta"

CONF_WEATHER_COMP_ENABLED = "weather_comp_enabled"
CONF_WC_OUTDOOR_HIGH = "wc_outdoor_high"
CONF_WC_FLOW_LOW = "wc_flow_low"
CONF_WC_OUTDOOR_LOW = "wc_outdoor_low"
CONF_WC_FLOW_HIGH = "wc_flow_high"
CONF_WC_ROOM_FEEDBACK_GAIN = "wc_room_feedback_gain"

DEFAULT_OPTIMAL_START_ENABLED = False
DEFAULT_OPTIMAL_START_MAX_LEAD_MIN = 90
DEFAULT_OPTIMAL_STOP_ENABLED = False
DEFAULT_OPTIMAL_STOP_MAX_LEAD_MIN = 60
DEFAULT_PASSIVE_SOLAR_GAIN_GUARD = False

DEFAULT_FORECAST_SOLAR_WAIT_ENABLED = False
DEFAULT_FORECAST_SOLAR_WAIT_WATTS = 1200.0
DEFAULT_FORECAST_SOLAR_WAIT_DELTA = 0.5
DEFAULT_FORECAST_PREHEAT_ENABLED = False
DEFAULT_FORECAST_PREHEAT_COLD_TEMP = -2.0
DEFAULT_FORECAST_PREHEAT_DELTA = 0.5

DEFAULT_WEATHER_COMP_ENABLED = False
DEFAULT_WC_OUTDOOR_HIGH = 15.0
DEFAULT_WC_FLOW_LOW = 30.0
DEFAULT_WC_OUTDOOR_LOW = -10.0
DEFAULT_WC_FLOW_HIGH = 48.0
DEFAULT_WC_ROOM_FEEDBACK_GAIN = 1.0

EMITTER_TYPES = ["fancoil", "radiator", "underfloor", "ceiling"]
DIRECT_ELECTRIC_EMITTER_TYPES = ["electric_convector", "fan_heater", "infrared_panel", "radiant_heater", "heating_film"]
GAS_CONVECTOR_EMITTER_TYPE = "gas_convector"
FROST_BEHAVIOR_OPTIONS = ["full", "min_stage", "exclude"]


# v2.0.2 Cold-Start Pipe Priming, Flow/Circuit Sensors, Per-Valve Delays & Universal Source Watchdog
CONF_FLOW_TEMP = "flow_temp_sensor"
CONF_PUMP_COLD_START_MARGIN = "pump_cold_start_margin"
CONF_SOURCE_FAULT_TIMEOUT_MIN = "source_fault_timeout_min"
CONF_SOURCE_MIN_DWELL_MIN = "source_min_dwell_min"

DEFAULT_PUMP_COLD_START_MARGIN = 3.0
DEFAULT_SOURCE_FAULT_TIMEOUT_MIN = 12
DEFAULT_SOURCE_MIN_DWELL_MIN = 15
DEFAULT_VALVE_OPEN_DELAY_SEC = 10

SYSTEM_PRESETS = {
    "wood_buffer_hybrid": {
        "title_hu": "Vegyestüzelésű puffer + Fancoil + Klíma + PV + Akku",
        "title_en": "Wood Buffer + Fancoils + Split ACs + PV + Battery",
        "desc_hu": "40/30 °C puffer/visszatérő, 80 °C vészhűtés, Pump Eco öntanuló, 100% PV fedezet, 35%/21% akku retesz, meleg puffer elsőbbség és -5 °C leolvasztás-védelem.",
        "desc_en": "40/30 °C buffer/return, 80 °C overheat dump, self-learning Pump Eco, 100% PV coverage, 35%/21% battery latch, warm buffer priority & -5 °C defrost guard.",
        "params": {
            "buffer_min_temp": 40.0,
            "buffer_max_safety_temp": 80.0,
            "return_min_temp": 30.0,
            "pump_auto_shutoff": True,
            "pump_eco_enabled": True,
            "pump_eco_mode": "auto",
            "pump_eco_preheat_min": 10,
            "pump_eco_min_run_min": 10,
            "pump_eco_min_off_min": 15,
            "pump_eco_overrun_min": 2,
            "pv_coverage_percent": 100,
            "ac_unit_watts": 600,
            "pv_start_delay_sec": 150,
            "pv_stop_delay_sec": 180,
            "soc_start_percent": 35,
            "soc_stop_percent": 21,
            "solar_pauses_fancoil": True,
            "buffer_priority_over_battery": True,
            "pv_allow_partial_staging": True,
            "pv_wait_battery_recharge": True,
            "solar_pause_min_outdoor_enabled": True,
            "solar_pause_min_outdoor_temp": -5.0,
            "outdoor_bivalent_temp": -5.0,
            "indoor_min_temp": 20.0,
            "dynamic_ac_calibration": True,
            "dynamic_ac_calib_mode": "persist",
            "dynamic_ac_calib_interval_min": 12,
            "boost_dual_source": False,
            "fire_reminder_enabled": True,
            "fire_reminder_buffer_temp": 45.0,
        },
    },
    "a2w_gas_pv": {
        "title_hu": "Akku nélküli PV + A2W hőszivattyú + Gázkazán hibrid",
        "title_en": "Battery-Free PV + A2W Heat Pump + Gas Boiler Hybrid",
        "desc_hu": "Alacsony hőmérsékletű (32/25 °C) kör, -3 °C bivalens váltás (A2W ↔ Gáz), +6 °C PV puffer-túlfűtés, időjárás-követő fűtési görbe (30–46 °C) és 16 °C / +2,5 °C harmatpont-védelem.",
        "desc_en": "Low-temp (32/25 °C) loop, -3 °C bivalent handoff (A2W ↔ Gas), +6 °C PV buffer superheat, weather compensation curve (30–46 °C) & 16 °C / +2.5 °C dew-point guard.",
        "params": {
            "buffer_min_temp": 32.0,
            "buffer_max_safety_temp": 75.0,
            "return_min_temp": 25.0,
            "pump_auto_shutoff": True,
            "pump_eco_enabled": True,
            "pump_eco_mode": "auto",
            "pv_coverage_percent": 100,
            "outdoor_bivalent_temp": -3.0,
            "heating_priority_mild": "a2w_buffer_ac_gas",
            "heating_priority_cold": "gas_buffer_a2w_ac",
            "a2w_bivalent_temp": -5.0,
            "a2w_buffer_target_temp": 42.0,
            "a2w_pv_boost_delta": 6.0,
            "gas_buffer_min_temp": 40.0,
            "gas_buffer_max_temp": 50.0,
            "weather_comp_enabled": True,
            "wc_outdoor_high": 15.0,
            "wc_flow_low": 30.0,
            "wc_outdoor_low": -10.0,
            "wc_flow_high": 46.0,
            "wc_room_feedback_gain": 1.0,
            "auto_summer_cooling": True,
            "cooling_outdoor_start_temp": 25.0,
            "a2w_cooling_enabled": True,
            "a2w_cool_min_flow_temp": 16.0,
            "a2w_dew_point_margin": 2.5,
        },
    },
    "gas_only": {
        "title_hu": "Csak gázkazán (többzónás radiátor / padlófűtés)",
        "title_en": "Gas Boiler Only (Multi-Zone Radiator / Underfloor)",
        "desc_hu": "Közvetlen gázkazán bekötés, Optimal Start & Optimal Stop kigurulás, ablaknyitás-védelem (30/10 mp), 18 °C nyári leállás és kényelmes 2 órás felülbírálás.",
        "desc_en": "Direct gas boiler coupling, Optimal Start & Optimal Stop coast-down, window airing guard (30/10 s), 18 °C summer cutoff & 2h manual override.",
        "params": {
            "gas_coupling": "direct",
            "heating_priority_mild": "gas_buffer_a2w_ac",
            "heating_priority_cold": "gas_buffer_a2w_ac",
            "frost_protection_temp": 16.0,
            "summer_outdoor_cutoff": 18.0,
            "window_open_delay_sec": 30,
            "window_close_delay_sec": 10,
            "manual_override_minutes": 120,
            "boost_minutes": 45,
            "boost_delta_temp": 2.0,
            "optimal_start_enabled": True,
            "optimal_start_max_lead_min": 60,
            "optimal_stop_enabled": True,
            "optimal_stop_max_lead_min": 45,
        },
    },
    "all_electric_pv_ac": {
        "title_hu": "Napelem + Akkumulátor + Split klímák (teljesen elektromos)",
        "title_en": "Solar PV + Battery + Split ACs (All-Electric)",
        "desc_hu": "100% PV fedezet, 35%/20% akku retesz, 8 mp klíma-csúsztatás, 15p/10p kompresszorvédelem, tartós dinamikus klíma-kalibráció, éjszakai csendes ventilátor és automata nyári hűtés.",
        "desc_en": "100% PV coverage, 35%/20% battery latch, 8 s AC stagger, 15m/10m compressor guard, persistent dynamic AC calibration, quiet night fan & auto summer cooling.",
        "params": {
            "pv_coverage_percent": 100,
            "ac_unit_watts": 600,
            "pv_start_delay_sec": 120,
            "pv_stop_delay_sec": 180,
            "soc_start_percent": 35,
            "soc_stop_percent": 20,
            "ac_stagger_sec": 8,
            "ac_min_run_minutes": 15,
            "ac_min_off_minutes": 10,
            "dynamic_ac_calibration": True,
            "dynamic_ac_calib_mode": "persist",
            "dynamic_ac_calib_interval_min": 12,
            "night_fan_enabled": True,
            "night_fan_start_hour": 21,
            "night_fan_end_hour": 7,
            "night_fan_mode": "quiet",
            "day_fan_mode": "auto",
            "auto_summer_cooling": True,
            "cooling_outdoor_start_temp": 25.0,
            "optimal_start_enabled": True,
            "optimal_stop_enabled": True,
        },
    },
}

RELEASE_INFO = {
    "version": VERSION,
    "repo_url": "https://github.com/karolyia79/ha-hybrid-heating",
    "releases_url": "https://github.com/karolyia79/ha-hybrid-heating/releases",
    "entries": [
        {
            "version": "2.5.2",
            "title_hu": "3-állapotú Fancoil/Tehetetlenség & Szelepzárás Kezelés + Teljes Újraindítási Perzisztencia",
            "title_en": "3-State Fancoil/Thermal Inertia & Valve-Closure Handling + Full Restart Persistence",
            "changes_hu": [
                "Teljes újraindítási perzisztencia: a puffer hőmérséklet-trendje (buffer_trend, buffer_rate_c_per_h és az elmúlt 20 perc mintasora epoch-időbélyeggel) mentésre kerül és HA újraindítás / integráció-újratöltés után az első másodperctől pontos marad.",
                "Kézi felülírások és Boost megőrzése újraindításkor: a clear_overrides_on_restart alapértéke False lett; a HA szolgáltatások, a virtuális szobatermosztátok (climate.py) és az integráció leállási ága (async_unload_entry) azonnal mentik a futó Boostot, kézi felülírásokat és puffer-trendet.",
                "3-állapotú fancoil / vizes kör hőállapot és tehetetlenség-kezelés: a rendszer külön választja az Aktív fűtést (ventilátor BE / nyitott radiátor), a Passzív átfolyást (fancoil ventilátor KI, de meleg víz kering nyitott körön), a Tehetetlenségi utóhőt (leállás / szelepzárás utáni 15 perces túllendülés tanult overshoot_c méréssel) és a Zárt szelep / Készenlét állapotot.",
                "Jövőbiztos kör- és fancoil-szintű szelepzárás kezelése: körönkénti osztószelep és közös körön lévő több fancoil egyedi elzárószelepe (isolation_valve) esetén is intelligensen zárja a kielégített fancoil/kör szelepét (hiszterézissel és szivattyú-védelemmel), elkerüli a hamis passzív jelzést a SCADA-n és a kártyán, a szobai hőtani modell (heat_rate / cool_rate) pedig kizárja a passzív és tehetetlenségi ablakokat.",
            ],
            "changes_en": [
                "Full restart persistence: buffer temperature trend (buffer_trend, buffer_rate_c_per_h, and rolling 20-min epoch sample history) is persisted and hydrated immediately on HA restart or integration reload.",
                "Preserved manual overrides & Boost across restarts: clear_overrides_on_restart now defaults to False; HA services, virtual room climates (climate.py), and integration unload (async_unload_entry) immediately persist active Boost, overrides, and buffer trend.",
                "3-state fancoil / hydronic thermal state & thermal inertia tracking: cleanly separates Active Heating (fan ON / open radiator), Passive Flow (fancoil fan OFF with hot water circulating through an open loop), Thermal Inertia (15-min post-stop / post-valve-close coasting with learned overshoot_c), and Valve Closed / Standby.",
                "Future-proof per-circuit & per-fancoil valve closure handling: intelligently closes satisfied circuit valves and per-emitter isolation valves (even with multiple fancoils on one shared circuit, with hysteresis & pump relief safety), removes false active/passive visuals on SCADA & Lovelace Card, and excludes passive/inertia windows from room heat_rate/cool_rate learning.",
            ],
        },
        {
            "version": "2.5.1",
            "title_hu": "BÉTA Teljes Leválasztás, 4 Logikai Javítás, Puffer/HX Szétválasztás, Külön ML-DB & AI–ML Híd + Anomália-kezelő UI",
            "title_en": "Full BETA Decoupling, 4 Logic Fixes, Buffer/HX Separation, Standalone ML-DB & AI-ML Bridge + Anomaly Review UI",
            "changes_hu": [
                "BÉTA és alap hőkonfig teljes szétválasztása: aktív BÉTA alatt a motor elengedi az alap ac_unit_watts / power_watts mezőket, önkorrigáló átlag/csúcs profillal dolgozik az analytics.db (dc_beta_state) táblából, kikapcsoláskor maradéktalanul visszaáll az alapkonfig, az ecosystem_signature pedig csak valódi hardver-/ökoszisztéma-váltáskor nulláz.",
                "4 BÉTA-logikai javítás: (1) telítődés csak ΔT ≥ 0,4 °C mellett és az is_mild_outside védelme (nem húzza el az auto-away / időjárási ágat); (2) PV +1 °C hőtárolás hiszterézissel, a fali termosztátok megzavarása nélkül; (3) konzervatívabb PV-lépcsőzés hideg klímák indításakor; (4) proaktív offset lassítása (10–12 perc) stabil terhelés-ellenőrzéssel.",
                "Puffer és analitika rendbetétele: stagnáló pufferes előkeringetés-szűrés (stall-védelemmel) és a hx_drop / ΔT tanulás + statisztika szétválasztása a cső-előkeringetési (priming) és letapadásgátló (anti-seize) percektől.",
                "Új, különálló hybrid_heating_ml.db (séma v2) numerikus adatgyűjtő és AI–ML híd — friss telepítéskor mindkettő alapból KI állásban indul. Zárt, szimmetrikus op_code (0–5) protokoll két réteggel (kompakt HH-VEC lokális AI-hoz és anonimizált HH-CTX Gemini API-hoz), 4 állapotú kapcsolatfigyeléssel (disabled/no_endpoint/offline/online), kurzoros szinkronnal és ML-anomália karanténnal.",
                "Új fejléci AI gomb két külön badge-dzsel (ML-DB adatgyűjtés és AI-LINK kommunikáció), élő analytics.db + hybrid_heating_ml.db állapotkártyákkal, piros/zöld anomália-jelzővel és két füles (Jóváhagyandó / Jóváhagyott) ok-választó ablakkal.",
                "Grafikon- és kártya-javítások: BÉTA Dashboard kártya világos/sötét téma-kontraszt + szimmetrikus 2×2 Akku üzemidő rács, BÉTA Elemzés grafikon kWh Y-tengellyel, valamint ok-jelölő markerek + részletes tooltippek a hőcserélő-esés trenden.",
            ],
            "changes_en": [
                "Complete BETA vs. core thermal config decoupling: while BETA is active, base ac_unit_watts / per-AC power_watts are bypassed in favor of self-correcting average/peak profiles persisted in analytics.db (dc_beta_state); disabling BETA cleanly restores base config, and ecosystem_signature resets only on actual hardware topology changes.",
                "4 BETA logic fixes: (1) saturation requires ΔT ≥ 0.4 °C with protected is_mild_outside; (2) PV +1 °C thermal storage with hysteresis without disturbing wall thermostats; (3) conservative PV staging for cold-starting ACs; (4) slowed proactive offset (10–12 min) with load-stability verification.",
                "Buffer & analytics hygiene: stagnant-buffer pre-circulation filtering (with stall protection) and strict separation of hx_drop / ΔT metrics & learning from pipe-priming and pump anti-seize minutes.",
                "New standalone hybrid_heating_ml.db (Schema v2) numerical collector and AI-ML bridge — both OFF by default on fresh installs. Closed-vocabulary symmetric op_code (0–5) protocol with two transport profiles (compact HH-VEC for local AI and anonymized HH-CTX for Gemini API), 4-state link monitoring (disabled/no_endpoint/offline/online), cursor sync, and ML/AI anomaly quarantine.",
                "New topbar AI button with two separate badges (ML-DB collection & AI-LINK bridge), live analytics.db + hybrid_heating_ml.db status cards, red/green anomaly button, and two-tab (Pending / Approved) review modal with reason tagging.",
                "UI & chart upgrades: BETA Dashboard card light/dark theme contrast + balanced 2×2 Battery Autonomy grid, BETA Analytics SVG chart with kWh Y-axis, and cause markers + detailed tooltips on the heat-exchanger drop trend.",
            ],
        },
        {
            "version": "2.5.0",
            "title_hu": "BÉTA Teljes Optimalizáló Csomag (6 modul), eseményalapú SQLite v2 adatbázis, Elemzés BÉTA grafikon & új BÉTA Dashboard kártya",
            "title_en": "BETA Full Optimization Suite (6 Modules), Event-Driven SQLite v2 DB, Analytics BETA Chart & New BETA Dashboard Card",
            "changes_hu": [
                "Eseményalapú SQLite v2 (analytics.db) tárolás adatbázis-hízás ellen: új dc_beta_state (fix ~4 KB, újraindulás után 0 újrakalkulálás), dc_beta_events (csak állapot-, ±80 W / ±15%, ±0,5 °C, tálcafűtés- vagy leolvasztás-váltáskor ír, választható 24 / 72 / 168 órás gördülő ablakkal) és dc_beta_hourly óra-összesítő tábla.",
                "6 külön ki-/bekapcsolható BÉTA optimalizáló modul (alapból mind KI): (1) Dinamikus PV-lépcsőzés & +1 °C termikus betárolás, (2) Proaktív dinamikus klíma-offset, (3) Telítődés-alapú valós bivalens váltás, (4) COP részterhelési zóna & rövid ciklus védelem, (5) Leolvasztás (defrost) & tálcafűtés felismerés + hibadetektor-védelem, (6) Valós akku-üzemidő becslés (battery_capacity_kwh) & szobánkénti kWh analitika.",
                "Elemzés fül BÉTA KPI + grafikon + szobánkénti tábla (csak ha a BÉTA aktív), valamint új, csak aktív BÉTA esetén a HA kártyaválasztóban megjelenő custom:hybrid-heating-beta-card Dashboard kártya (élő BÉTA mód, tanult minták, 24 órás és totál megtakarított kWh).",
                "Különálló BÉTA dokumentációk (docs/BETA_DC_INVERTER_HU.md & EN.md), míg a fő kézikönyvek tiszták maradnak."
            ],
            "changes_en": [
                "Event-driven SQLite v2 (analytics.db) storage preventing DB bloat: new dc_beta_state (fixed ~4 KB, zero recalculation after HA restart), dc_beta_events (writes only on state, ±80 W / ±15%, ±0.5 °C, tray-heater, or defrost transitions with selectable 24 / 72 / 168h rolling pruning), and dc_beta_hourly rollup table.",
                "6 independently toggleable BETA optimization modules (all OFF by default): (1) Dynamic PV staging & +1 °C thermal storage, (2) Proactive dynamic AC offset, (3) Saturation-based real bivalent switchover, (4) COP partial-load zone & short-cycle guard, (5) Defrost & tray-heater detection + watchdog guard, (6) Real battery autonomy forecast (battery_capacity_kwh) & per-room kWh analytics.",
                "Analytics tab BETA KPI + SVG chart + per-AC table (shown when BETA is active) plus a brand-new custom:hybrid-heating-beta-card Dashboard card (auto-listed in the HA card picker only when BETA is enabled, displaying live mode, learned samples, 24h & all-time saved kWh).",
                "Dedicated BETA manuals (docs/BETA_DC_INVERTER_HU.md & EN.md) keeping the main documentation clean."
            ]
        },
        {
            "version": "2.4.6",
            "title_hu": "Opcionális BÉTA DC-inverter modulációbecslő (medián alapvonal + ΔW/ΔT/SCOP + tüskevédelem) a Működés és entitások fülön",
            "title_en": "Optional BETA DC-Inverter Modulation Estimator (Median Baseline + ΔW/ΔT/SCOP + Spike Guard) on Operations & Entities Tab",
            "changes_hu": [
                "Kísérleti (BÉTA, alapból KI) DC-inverter modulációbecslő a Működés és entitások fülön: a külön fogyasztásmérő nélküli split klímáknál a ház-összterhelésből (load_power_sensor) levonja az ismert elektromos fűtéseket (SCOP 1, A2W, dedikált mérős klímák), gördülő medián alapvonallal kiszűri az állandó háttérterhelést (pl. 3D nyomtatók) és a tüskéket, külső hőmérséklet-alapú SCOP-pal és ΔT-súlyozással osztja el a többklímás terhelést, elkülöníti a ~10–30 W-os készenlétet a valódi kompresszor-üzemtől, és HA-újraindítás után is megőrzi a tanult adatokat.",
                "Külön kapcsolható vizuális rétegek és kattintható BÉTA fejléc-jelvény: aktív BÉTA mellett a verziószám mellett megjelenik a „🧪 BÉTA aktív” jelvény; külön ki-/bekapcsolható a SCADA power-flow + klíma-ikon befolyásolása, a kalkulált ~W és a szobakártyás ~% kijelzése (SCADA-n és Lovelace kártyán egyaránt), élő eszközönkénti diagnosztikai táblával és 1 kattintásos nullázással.",
                "Dokumentációk frissítve: README.md, docs/DOCUMENTATION_HU.md és docs/DOCUMENTATION_EN.md teljes leírással kibővítve v2.4.6-ra."
            ],
            "changes_en": [
                "Experimental (BETA, OFF by default) DC-inverter modulation estimator on the Operations & Entities tab: for split ACs without a dedicated power sensor, subtracts known electric heating loads (SCOP 1, A2W, metered ACs) from load_power_sensor, uses a rolling-median baseline to absorb steady background loads (e.g. 3D printers) and reject spikes, allocates multi-AC load via ΔT weighting and outdoor-temperature SCOP, separates ~10–30 W standby from active compressor heating, and persists learned data across HA restarts.",
                "Granular display toggles & clickable BETA header badge: shows a localized '🧪 BETA active' badge next to the version when enabled; independently toggle SCADA power-flow/icon gating, calculated ~W, and room-card ~% readouts (on both SCADA and Lovelace Card), complete with a live per-AC diagnostics table and 1-click reset.",
                "Documentation updated: README.md, docs/DOCUMENTATION_HU.md, and docs/DOCUMENTATION_EN.md fully documented for v2.4.6."
            ]
        },
        {
            "version": "2.4.5",
            "title_hu": "Telefon-stílusú, arányos akkumulátor töltés-animáció a SCADA-n és a Lovelace kártyán",
            "title_en": "Smartphone-Style Proportional Battery Charging Animation on SCADA & Lovelace Card",
            "changes_hu": [
                "SCADA akku-ikon töltés-animáció: a 5 fix szegmens helyett valódi, SOC-arányos folyamatos töltöttségjelző (0–100%), amely töltés közben az aktuális százaléktól 100%-ig folyamatosan mozgó zöld töltéshullámmal, fénycsíkkal és villám ikonnal jelzi a töltést (pontosan, mint egy telefonnál).",
                "Lovelace kártya akku-sáv animáció: a kártya SOC-sávja is megkapta az arányos, az aktuális százaléktól jobbra futó zöld töltés-animációt."
            ],
            "changes_en": [
                "SCADA battery icon charging animation: upgraded from 5 discrete blocks to a true SOC-proportional continuous level bar (0–100%) with a smooth green rising charge wave sweeping from current SOC to 100%, moving sheen, and lightning bolt overlay — just like a smartphone.",
                "Lovelace Card battery bar animation: added matching proportional charging wave animation on the card's SOC progress bar."
            ]
        },
        {
            "version": "2.4.4",
            "title_hu": "Élő akkumulátor töltés/merítés kijelzés (előjeles W szenzorral vagy PV−Ház becsléssel) és kompakt SCADA elrendezés 6+ szobához",
            "title_en": "Live Battery Charging/Discharging Display (Signed Watt Sensor or PV−Load Estimation) & Compact SCADA Layout for 6+ Rooms",
            "changes_hu": [
                "Akkumulátor töltés / merítés felismerés és kijelzés: opcionális előjeles akku teljesítményszenzor (battery_power_sensor) + Előjel megfordítása (battery_power_invert_sign, pl. Deye inverterekhez, ahol a negatív érték a töltés), szenzor nélkül pedig automatikus PV − Ház többlet-becslés.",
                "SCADA & Lovelace kártya töltés-vizualizáció: aktív akkutöltésnél zöld, pulzáló akku-szegmensek, élő ⚡ +W felirat (retesz alatti visszatöltésnél is látszik a töltés a lakat mellett), „PV ingyenfűtés + akku töltés” fejléc-alcím, merítésnél pedig valós −W kijelzés.",
                "Kompakt SCADA magasság 6+ szobánál: 6 vagy több helyiség esetén feszesebb függőleges kiosztás, így az utolsó szobakártya (pl. Konyha) sem csúszik ki a képernyő aljáról."
            ],
            "changes_en": [
                "Live battery charging/discharging detection: optional signed battery power sensor (battery_power_sensor) with an Invert Sign toggle (battery_power_invert_sign, e.g. for Deye inverters where negative = charging), plus automatic PV − Load estimation when no dedicated sensor is configured.",
                "SCADA & Lovelace Card charging visuals: green pulsing battery segments with live ⚡ +W readout (visible even while recharging under SOC latch), 'Direct PV Heating + Battery Charging' SCADA subtitle, and live −W discharge readout.",
                "Compact SCADA vertical layout for 6+ rooms: tighter card spacing when 6 or more rooms exist so the bottom room card fits cleanly without clipping below the fold."
            ]
        },
        {
            "version": "2.4.3",
            "title_hu": "Tuya / heat_cool-only fűtők (pl. fali hőlégbefúvó) automatikus mód-kezelése és azonnali kézi BE/KI relékapcsolás",
            "title_en": "Automatic Tuya / heat_cool-only Heater Support & Instant Manual ON/OFF Relay Override",
            "changes_hu": [
                "Tuya és csak off / heat_cool (vagy auto) módú climate.* fűtőeszközök teljes támogatása: ha az eszköz hvac_modes listájában nincs külön heat mód, a vezérlő automatikusan heat_cool (ennek hiányában auto) parancsot küld, és a kártyán/SCADA-n is aktív fűtésként ismeri fel.",
                "Azonnali kézi BE/KI kapcsolás: a Lovelace kártyáról vagy SCADA szobafiókból indított kézi parancsok mostantól azonnal kapcsolják a SCOP 1 és gázkonvektor reléket a min_switch_sec (relévédelmi) várakozási idő megkerülésével."
            ],
            "changes_en": [
                "Full support for Tuya and off / heat_cool-only (or auto-only) climate.* heaters: when 'heat' is absent from hvac_modes, the controller automatically dispatches 'heat_cool' (or 'auto') and recognizes it as active heating across backend, SCADA, and Lovelace Card.",
                "Instant manual ON/OFF switching: manual overrides triggered from the Lovelace Card or SCADA room drawer now bypass min_switch_sec anti-chatter delay for immediate physical response."
            ]
        },
        {
            "version": "2.4.2",
            "title_hu": "Atombiztos konfig-mentés (SCADA fiók + reload javítás), eszközönkénti SCOP 1 fagyvédelmi fokozat/kizárás és szelep nélküli passzív radiátor mód",
            "title_en": "Rock-Solid Config Persistence (SCADA Drawer & Reload Fix), Per-Device SCOP 1 Frost Staging/Exclusion & Valve-less Passive Radiator Mode",
            "changes_hu": [
                "Konfiguráció-mentési hiba végleges javítása: a SCADA oldalfiókban (pl. Puffertartály → visszatérő minimum) módosított paraméterek mostantól élő eseménykezelővel és közvetlen DOM-szinkronnal mentődnek, a backend pedig mentéskor azonnal frissíti memóriában a futó konfigurációt (coord.cfg), így sem oldalfrissítéskor, sem HACS-frissítéskor nem ugorhat vissza egyetlen elmentett érték sem.",
                "Eszközönkénti fagyvédelmi viselkedés (frost_behavior) SCOP 1 fűtőkhöz: minden közvetlen elektromos eszköznél külön választható a „Teljes teljesítmény”, az „1-es (legkisebb) fokozat” (pl. több fokozatú hőlégbefúvónál) vagy a „Kizárva fagyvédelemből” opció — miközben mindegyik eszköz a Lovelace kártyáról kézzel bármikor indítható marad még állandóan KI órarend mellett is.",
                "Szelep nélküli passzív radiátor mód (follow_pump): a Passzív (entitás nélküli) fűtőeszközök táblában a vizes hőleadóknál (Radiátor, Fancoil, Padlófűtés, Mennyezet) a jelzőszenzor legördülőben választható a „Fő szivattyúval együtt megy (nincs szelep)” opció, így külön csőhőmérő és ⚠ figyelmeztetés nélkül, tisztán követi a központi vizes fűtést a SCADA szobakártyán."
            ],
            "changes_en": [
                "Permanent config persistence fix: SCADA slide-over drawer inputs (e.g. Buffer → return_min_temp) now attach live listeners and sync directly from DOM before saving, while the backend updates in-memory coord.cfg immediately on save — eliminating stale-value rollbacks on refresh or upgrade.",
                "Per-device SCOP 1 frost protection behavior (frost_behavior): choose 'Full power', 'Stage 1 (lowest stage)' (e.g. multi-stage fan heater), or 'Exclude from frost protection' per direct electric heater — while every unit stays manually controllable anytime from the Lovelace Card even when its schedule is always OFF.",
                "Valve-less passive radiator mode (follow_pump): hydronic emitters in the Passive (Entity-less) Heaters table (Radiator, Fancoil, Underfloor, Ceiling) now offer 'Follows main pump (no valve)' in the indicator dropdown, lighting up cleanly with central hydronic heating without requiring an extra pipe thermometer or triggering a ⚠ warning."
            ]
        },
        {
            "version": "2.4.1",
            "title_hu": "Azonnali kártya-frissítés (0 mp késés), teljes SCOP 1 / hősugárzó ikonok, mindig látható entitás nélküli fűtők és forró előremenős cső-előmelegítés",
            "title_en": "Instant Card Status Sync (0s lag), Full SCOP 1 / Radiant Heater Icons, Always-Visible Entity-less Heaters & Hot-Flow Pipe Priming",
            "changes_hu": [
                "Azonnali (0 mp-es) Lovelace kártya kijelzés: a hybrid-heating-card most már közvetlenül figyeli a szobákba rendelt climate.*/switch.* eszközök és szobahőmérők élő hass.states változásait, így amint elindul a fancoil vagy klíma, a Családi/Pro/Gyerek kártya hajszálpontosan a natív HA termosztáttal együtt vált narancsra (Fűtés folyamatban), emellett a backend parancsküldés után 2,5 mp múlva gyors utó-frissítést is futtat a SCADA-nak.",
                "Hiányzó hőleadó ikonok és típusválasztók pótlása: új Elektromos hősugárzó (radiant_heater) SCADA ikon és típus, valamint az Élő állapot fül Fűtőeszközök állapota táblájának legördülője is megkapta az összes hőleadó típust (Fancoil, Radiátor, Padlófűtés, Mennyezet, Elektromos konvektor, Hőlégbefúvó, Infrapanel, Elektromos hősugárzó, Fűtőfilm, Gázkonvektor).",
                "Entitás nélküli (passzív) fűtőeszközök mindig elérhető kártyája az Eszközök & Szobák fülön: külön Beállítások-kapcsoló nélkül is hozzáadható bármilyen entitás nélküli gázkonvektor, elektromos konvektor, hősugárzó, infrapanel, hőlégbefúvó, fűtőfilm vagy radiátor — jelzőszenzor nélkül továbbra is kimarad a matekból, sárga/piros figyelmeztetéssel a SCADA-n és a szobafiókban.",
                "Forró előremenő alapú cső-előmelegítés lezárás: ha van előremenő hőmérő és az előremenő már forró (≥ 42 °C és return_min + 8 °C), a visszatérő pedig legalább return_min − 4 °C, a cső-előmelegítés 30 mp után tisztán átadja a fűtést a fancoiloknak nagy ΔT-jű köröknél is."
            ],
            "changes_en": [
                "Instant (0s lag) Lovelace card status sync: hybrid-heating-card now directly subscribes to live hass.states of room climate.*/switch.* devices and room sensors so Family/Pro/Kids cards flip to active Heating at the exact millisecond the physical device starts, paired with a 2.5s post-command backend refresh for SCADA.",
                "Complete emitter icons & Live table dropdowns: added dedicated Electric Radiant Heater (radiant_heater) SCADA vector icon and upgraded the Live Status Emitters table dropdown to support all hydronic, SCOP 1, and gas convector emitter types.",
                "Always-visible Entity-less (Passive) Heaters card on Devices & Rooms: add any entity-less gas convector, electric convector, radiant heater, IR panel, fan heater, heating film, or radiator directly without enabling extra flags first — unmonitored units remain excluded from heating math with SCADA warning & drawer alert.",
                "Hot-flow pipe priming completion: when a flow thermometer reads hot water (≥ 42 °C and return_min + 8 °C) with circulating return (≥ return_min − 4 °C), pipe priming completes cleanly after 30s even on high-ΔT circuits."
            ]
        },
        {
            "version": "2.4.0",
            "title_hu": "Közvetlen elektromos (SCOP 1) & Gázkonvektoros (okos + passzív figyelmeztetéses) fűtés + SCADA akku javítás",
            "title_en": "Direct Electric (SCOP 1) & Gas Convector (Smart + Monitored Passive) Heating + SCADA Battery Fix",
            "changes_hu": [
                "Új Közvetlen elektromos fűtés (SCOP 1) alrendszer: elektromos konvektor, hőlégbefúvó, infrapanel és fűtőfilm saját SCADA ikonokkal; támogatja mind a termosztátos (climate.*), mind az egyszerű on-off (switch.*) eszközöket beépített hiszterézissel és relévédelemmel.",
                "Eszközönkénti teljesítmény és több fokozat kezelése (pl. 500 W on-off infrapanel vagy 500 / 1000 / 1500 W több fokozatú fűtőtest opcionális select/number fokozatváltóval és valós teljesítménymérővel) — PV-többletnél automatikus fokozatválasztással, alapértelmezett akkumulátor-védelemmel és 4 színű áramforrás-követéssel.",
                "Új Gázkonvektoros fűtés alrendszer: okos gázkonvektorok (climate.* vagy switch.*) teljes órarendes vezérléssel, valamint passzív (buta) gázkonvektorok felvétele — jelzőszenzor (felületi hőmérő vagy bimetálos/ESP binary_sensor) nélkül is felvehető, de kimarad a fűtésmatekból, figyelmeztetést dob a konfig-ellenőrző, a SCADA ábrán szaggatott sárga/piros figyelmeztető színnel (⚠) jelenik meg, és rákattintva részletes hibaüzenetet + javító gombot ad a konfigurációs fiókban.",
                "SCOP 1 „Csak fagyvédelem” mód (frost_only) + switch.* relés fokozatváltó + kézi vezérlők a Lovelace kártyán és a SCADA szobafiókban: egykattintásos BE/KI gomb, termosztát és teljesítményfokozat-választó (pl. fürdőszoba gyors felfűtése manuális visszaszámlálóval).",
                "Új 2 al-füles Órarend rendszer: Fő órarend (alapból mindenre érvényes, jelvényekkel mutatva mely eszközök követik) + Eszközönkénti órarendek (Saját órarend pipa), oda-vissza másolás (Fő ↔ Eszköz ↔ Összes), valamint kattintásos, nem egymás utáni többórás kijelölés (Shift+kattintás tartománnyal) az egyenkénti szerkesztés megtartásával.",
                "Tartalmazza a v2.3.1-es SCADA akkumulátor powerline és lakat (🔒) javítást is, teljes összhangban a 4 színű 24 órás idővonallal és az SQLite Elemzés füllel."
            ],
            "changes_en": [
                "New Direct Electric Heating (SCOP 1) subsystem: electric convector, fan heater, infrared panel, and heating film with dedicated SCADA vector icons; supports both thermostatic (climate.*) and simple on-off (switch.*) relays with built-in hysteresis and anti-chatter relay protection.",
                "Per-device wattage & multi-stage power support (e.g. 500 W on-off infrared panel or 500 / 1000 / 1500 W multi-stage heater with optional select/number stage entity and live power sensor) — automatic PV surplus dump-load staging, battery-drain protection enabled by default, and full 4-color power-source breakdown.",
                "New Gas Convector Heating subsystem: smart gas convectors (climate.* or switch.*) with full scheduled control, plus passive (dumb) gas convectors — allowed to be added even without an indicator sensor, but strictly excluded from heating calculations, flagged in the Config Health Checker, highlighted in warning amber/red (⚠) on the SCADA diagram, and showing a detailed error alert + quick-fix button when clicked.",
                "SCOP 1 'Frost protection only' mode (frost_only) + switch.* relay stage selector + manual controls on the Lovelace Card & SCADA room drawer: one-click ON/OFF button, thermostat setpoint, and power stage selector (e.g. bathroom quick heat-up with override timer).",
                "New 2-subtab Schedule UI: Master Schedule (applies to all devices by default with follower badges) + Per-Device Schedules ('Use custom schedule' checkbox), bidirectional copying (Master ↔ Device ↔ All), plus non-contiguous multi-hour click selection (with Shift+Click ranges) while keeping individual cell editing.",
                "Includes the v2.3.1 SCADA battery powerline & padlock (🔒) fix, fully unified with the 4-color 24h timeline and SQLite Analytics tab."
            ]
        },
        {
            "version": "2.3.1",
            "title_hu": "SCADA folyamatábra szinkronizálása a valós elektromos áramforrással (akku merítés & lakat javítás)",
            "title_en": "SCADA Flow Diagram Synced with Real Electric Power Source (Battery Discharge & Padlock Fix)",
            "changes_hu": [
                "Napelem/Akkumulátor → Inverter powerline animáció valós akkumulátoros táplálásnál is: amikor kényszerített/bivalens klímázás közben az akku aktívan táplálja az invertert (akár a hiszterézis-retesz alatt, soc_stop felett), a vezeték élő világoskék animációt és akku-% címkét kap.",
                "Felesleges akku-lakat (🔒) elrejtése aktív merítés közben: ha az akkumulátor épp táplálja a klímát/hőszivattyút, eltűnik a narancs lakat, és a kártya kerete, az akku-ikon és a töltöttségi felirat világoskékre vált; a lakat csak valós reteszelt (nem tápláló) állapotban jelenik meg.",
                "Teljes 4 színű összhang a SCADA ábra és a 24 órás idővonal között: az inverter kerete, a villám ikon, az állapotfelirat és az Inverter → Klímák ágak színe is pontosan követi a 100% PV (sárga), részleges PV (lime), akkumulátor (világoskék) és hálózati/Grid (piros-magenta) bontást."
            ],
            "changes_en": [
                "Solar/Battery → Inverter powerline animation during fallback battery discharge: whenever the battery is actively supplying AC/A2W load (even while voluntary battery heating is locked below soc_start), the powerline animates in sky blue with a live battery % badge.",
                "Hide misleading battery padlock (🔒) during active discharge: while the battery is actively supplying heating load, the padlock disappears and the node border, battery icon, and SOC readout turn sky blue; the padlock only displays when truly locked and idle.",
                "Full 4-color parity between SCADA diagram and 24h timeline: inverter border, lightning icon, status label, and Inverter → AC branches now match 100% Free PV (yellow), Partial PV (lime), Battery (sky blue), and Grid Power (rose/magenta)."
            ]
        },
        {
            "version": "2.3.0",
            "title_hu": "9. Elemzés fül + Helyi SQLite adatbázis + Adatbázis karbantartás & Egységes ZIP mentés",
            "title_en": "9th Analytics Tab + Local SQLite Database + DB Maintenance & Unified ZIP Backup",
            "changes_hu": [
                "Önálló, helyi SQLite elemző adatbázis (WAL mód, háttérszálon futó executor írás, 5 perces kötegelt mentés flash-kíméléshez, 0 Recorder-terhelés és 0 beavatkozás az élő vezérlés/72ó ECO matekba).",
                "Új „9. Elemzés” fül (a Működés és entitások után): 24 óra / 7 nap / 30 nap / Szezon időablakok, 4 KPI kártya, 100% lokális interaktív SVG grafikonok kapcsolható jelmagyarázattal (4 színű áramforrás-bontás, vizes puffer, Eco szünet, ΔT/HX és külső hőfok trendek), 72 órás Pump Eco modell-diagnosztika és SQLite eseménynapló.",
                "Új „Adatbázis karbantartás” kategória a Beállításokban (a Biztonság & Mentés fölött): élő fájlméret/sor-diagnosztika, állítható megőrzési idő (analytics_retention_days), kézi tisztázás (Purge), tömörítés (VACUUM + WAL checkpoint), épségellenőrzés (PRAGMA integrity_check) és teljes nullázás.",
                "Egységes ZIP mentés és opcionális visszaállítás: egyetlen .zip csomagban menti a config.json-t és az online sqlite3.backup() pillanatképpel készült analytics.db-t; visszaállításkor a régi .json és az új .zip is támogatott, az elemzési adatbázis visszatöltése külön opcionális jelölőnégyzettel, útvonal-szűréssel és integritás-ellenőrzéssel."
            ],
            "changes_en": [
                "Standalone local SQLite analytics database (WAL mode, background executor I/O, 5-minute batched flushes for flash endurance, zero Recorder bloat, strictly isolated from live control & 72h ECO learning).",
                "New 9th 'Analytics' tab (after How It Works & Entities): 24h / 7d / 30d / Season selector, 4 KPI cards, 100% local interactive SVG charts with toggleable legend series (4-color electric power sources, hydronic buffer, Eco standby, ΔT/HX & outdoor temp trends), 72h Pump Eco health panel, and SQLite source events feed.",
                "New 'Database Maintenance' category in Settings (above Safety & Backup): live file/WAL size & row diagnostics, configurable retention policy (analytics_retention_days), manual Purge, Compact (VACUUM + WAL checkpoint), Integrity Check (PRAGMA integrity_check), and full Reset.",
                "Unified ZIP Backup & Optional Restore: exports config.json plus a transactionally consistent sqlite3.backup() analytics.db snapshot in one .zip archive; restore wizard accepts both legacy .json and .zip files with path-traversal protection, integrity validation, and an optional checkbox to restore analytics history."
            ]
        },
        {
            "version": "2.2.3",
            "title_hu": "24 órás idővonal és döntésnapló: valós áramforrás szerinti bontás (100% PV / Részleges PV / Akku / Hálózat)",
            "title_en": "24h Timeline & Decision Log: Real Electric Power Source Breakdown (100% PV / Partial PV / Battery / Grid)",
            "changes_hu": [
                "Valós áramforrás-osztályozás a 24 órás SCADA idővonalon: klíma- vagy A2W hőszivattyú-üzem közben 4 külön színnel és felirattal választja szét a 100% PV ingyenes üzemet (napsárga, ≥95% fedezet), a részleges PV-t (lime, 10–94% PV + Akku vagy Hálózat), a tiszta akkumulátoros üzemet (világoskék) és a hálózati/Grid üzemet (élénk piros-magenta).",
                "Döntésnapló forráskövetés 60 mp-es felhőszűréssel: naplózza az elektromos fűtés/hűtés tényleges áramforrását és forrásváltásait (PV W, terhelés W, % fedezet, akku SOC), kiegészítve a hiányzó puffer-retesz magyar/angol naplószövegekkel.",
                "Pontosabb PV és akkumulátor energia-statisztika: a részleges PV-üzemből csak a ténylegesen napelemmel fedezett teljesítményhányadot számolja PV-energiaként, a hálózati (Grid) üzem pedig nem torzítja a PV/akku számlálókat."
            ],
            "changes_en": [
                "Real electric power source breakdown on the 24h SCADA timeline: during active AC or A2W operation, distinctly color-codes and labels 100% Free PV (yellow, ≥95% coverage), Partial PV (lime, 10–94% PV + Battery or Grid), Battery-only (sky blue), and Grid-powered (rose/magenta) operation.",
                "Decision log power-source tracking with 60s cloud debounce: logs actual electric heating/cooling source transitions with live PV watts, load watts, coverage %, and battery SOC, plus localized log strings for buffer viability/depletion events.",
                "More accurate PV & battery energy statistics: partial PV operation credits only the real solar-covered watt fraction to PV energy, while Grid operation never inflates PV/battery totals."
            ]
        },
        {
            "version": "2.2.2",
            "title_hu": "Hotfix: NameError (CONF_WEATHER_ENTITY) javítása automatikus HA időjárás-forrás esetén",
            "title_en": "Hotfix: Fix NameError (CONF_WEATHER_ENTITY) when using automatic HA weather fallback",
            "changes_hu": [
                "Javítva a v2.2.1-ben bekerült NameError (CONF_WEATHER_ENTITY) az indulási klíma-kivárásban (coordinator.py), amely akkor lépett fel, amikor külön külső hőmérő szenzor nincs megadva és a rendszer automatikusan a Home Assistant weather.* entitásából olvassa a külső hőmérsékletet.",
                "Az indulási kivárás most helyesen a konfigurált külső hőmérő (CONF_OUTDOOR_TEMP) vagy az aktív HA weather.* entitások alapján ellenőrzi a külső hőmérséklet rendelkezésre állását."
            ],
            "changes_en": [
                "Fixed a NameError (CONF_WEATHER_ENTITY) introduced in v2.2.1 in the boot sensor settle guard (coordinator.py) when no dedicated outdoor sensor was configured and the controller fell back to Home Assistant's automatic weather.* entity.",
                "The boot settle guard now correctly checks CONF_OUTDOOR_TEMP or available Home Assistant weather.* entities."
            ]
        },
        {
            "version": "2.2.1",
            "title_hu": "Csendes újraindulás (klíma-csipogás elleni védelem): idempotens állapot-egyeztetés, foklépcső-illesztés és indítási szenzor-kivárás",
            "title_en": "Silent Restart (Anti-Beep AC Protection): Idempotent State Matching, Temp-Step Snapping & Boot Sensor Settle",
            "changes_hu": [
                "Csendes újraindulás és szinkronizálás (_apply_climate): soha nem küld parancsot unavailable/unknown állapotú klímára, illetve ha a klíma már a kívánt üzemmódban és célhőfokon áll (az eszköz saját target_temp_step lépcsőjéhez igazítva, pl. egész fokos klímáknál 1 °C-ra kerekítve), egyetlen felesleges parancsot (csipogást) sem küld ki, csak csendben szinkronizálja a belső állapotát.",
                "Indulási klíma-kivárás (45 mp boot settle ablak): HA újraindításkor, amíg a külső hőmérő, a szobahőmérők, a napelem vagy az akku szenzorai még nem álltak fel, nem kapcsolgatja ide-oda a klímákat egyetlen átmeneti ciklusra (kivéve puffer-túlmelegedés és igazolt fagyvédelem).",
                "Csendes ventilátor-mód (_apply_ac_fan_mode): nem küld set_fan_mode parancsot, ha a klíma még nem jelentette a jelenlegi fan_mode attribútumát, illetve ha az aktuális mód szinonimája a kívántnak (pl. silent vs. quiet)."
            ],
            "changes_en": [
                "Silent restart & idempotent state matching (_apply_climate): never sends commands to unavailable/unknown climate entities, snaps desired temperature to the entity's target_temp_step (e.g., 1.0 °C for integer-only ACs), and silently adopts matching live device state without issuing redundant beeping commands.",
                "Boot sensor settle guard (45s window): prevents transient AC mode flips right after HA restart while outdoor, room, PV, or battery sensors are still initializing (safety bypasses for buffer overheat and confirmed frost remain immediate).",
                "Silent fan-mode sync (_apply_ac_fan_mode): waits if current fan_mode is not yet reported after boot and treats synonym fan labels (e.g. silent vs. quiet) as already matching."
            ]
        },
        {
            "version": "2.2.0",
            "title_hu": "Kétirányú puffer élhetőségi kapu, 72 órás adaptív ΔT-normalizált tanulás és frissített mobilos Eco kártya",
            "title_en": "Two-Way Buffer Viability Gate, 72h Adaptive ΔT-Normalized Learning & Upgraded Mobile Eco Card",
            "changes_hu": [
                "Kétirányú puffer élhetőségi kapu és lemerülési retesz: hűlő puffer esetén megszűnik a buf_min − 2 °C alatti felesleges cső-előmelegítési túlhúzás; a rendszer kiszámolja a tartály maradék használható idejét, és el sem indít felesleges előforgatást/előmelegítést, ha a puffer előbb lemerülne, mint hogy a cső átmelegedjen.",
                "Élő előremenő/visszatérő elakadás-figyelő és automatikus visszakapcsolás begyújtásnál: futó cső-előmelegítés közben 3 perc után leállítja a forgatást, ha a visszatérő elakad/csökken hűlő puffernél; begyújtáskor pedig a passzívan tanult hőcserélő-esés (ΔT_HX) és a puffer emelkedési üteme alapján automatikusan oldja a reteszt, amint a tendencia élhető.",
                "Pump Eco és cső-előmelegítés összehangolása: aktív Pump Eco mellett a cső-előmelegítés csak valódi szobaigénynél, előforgatásnál vagy fagyvédelemnél indulhat el — nem forgatja üresen a tartályt, ha minden fő lakószoba a célhőfok felett van.",
                "Folyamatos 72 órás, ΔT_külső-normalizált és önjavító csőállandó-modell (Pump Eco): a valódi előremenőt (vagy hőcserélő-korrigált puffert), a külső–belső ΔT-t, az aktív nyitott körszámot és a jósolt vs. valós felfutási idő hibavisszacsatolását is használja; min. 2,5 °C induló lehűlést kér, és 72 órás gördülő ablakban (min. 3 minta védőhálóval) folyamatosan alkalmazkodik az időjáráshoz.",
                "Eseményalapú 72 órás szobai hűlés/fűtés tanulás (csak >= 0,2 °C valódi elmozdulásnál rögzít) külső ΔT- és vízhőfok-skálázással, valamint kétlépcsős korai cső-előforgatás az ON állapotban pihenő, hűlő fő szobákhoz.",
                "Frissített mobilos Lovelace kártya és SCADA panelek: 'Kész' helyett élő 72 órás adaptív állapot (minta, k, ΔT_külső, ΔT_HX), lemerülési retesz kijelzés, valamint a megtakarított kWh és puffer °C kiírása a mobilos kártyán is."
            ],
            "changes_en": [
                "Two-way buffer viability gate & depletion latch: eliminates wasteful priming overshoot below buf_min on cooling buffers; evaluates remaining buffer runtime against preheat + useful run time and skips futile circulation near cutoff.",
                "Live priming stall guard & automatic firing recovery: aborts stalled/falling-return priming on a cooling buffer after a 3-minute flush window, and automatically clears the latch on boiler firing using passively learned heat-exchanger drop (ΔT_HX) and projected flow temperature.",
                "Pump Eco & pipe-priming coordination: when Pump Eco is enabled, pipe priming only runs for genuine room demand, scheduled/projected preheat, or frost protection — never circulating idle water when all primary rooms are satisfied.",
                "Continuous 72-hour ΔT_outdoor-normalized & self-correcting Pump Eco model: uses real manifold flow temp (or HX-corrected buffer), primary living-space indoor–outdoor ΔT, active circuit count, and predicted-vs-actual error feedback; requires >= 2.5 °C initial cooling and continuously adapts in a 72h rolling window (with 3-sample safety net).",
                "Event-driven 72-hour room thermal learning (records only on >= 0.2 °C actual movement) normalized to outdoor ΔT and supply water ΔT, plus two-stage early pipe pre-circulation for cooling primary rooms resting in ON slots.",
                "Upgraded mobile Lovelace card & SCADA panel: live adaptive 72h status (samples, k, outdoor ΔT, HX drop), depletion latch state indicator, and saved thermal kWh / buffer °C directly on the mobile card."
            ]
        },
        {
            "version": "2.1.0",
            "title_hu": "Stabilitás & finomhangolás: indítási szenzor-türelem, szobánkénti fagyvédelem, kWh/°C megtakarítás, pontosabb öntanulás és egységes 1 tizedes kijelzés",
            "title_en": "Stability & Tuning: Startup Sensor Grace, Per-Room Frost Protection, kWh/°C Savings, Cleaner Learning & 1-Decimal UI",
            "changes_hu": [
                "Indulási és átmeneti szenzor-türelmi ablak (startup_grace_sec / 90 mp): HA újraindítás után (pl. lassabban felálló Zigbee2MQTT vagy ESP hőmérők esetén) és rövid átmeneti kieséskor tartja az utolsó érvényes értéket vagy biztonságos készenlétet, így nem generál hamis piros Szenzorhiba csíkokat az idővonalon.",
                "Szobánkénti fagyvédelmi küszöb és 2 mintás tüske-szűrés: az Eszközök & Szobák táblázatban minden szobához külön kapcsolható vagy megadható saját fagyvédelmi hőfok (3–20 °C, pl. Műhely: 5–6 °C, üresen a globálisat örökli), és két egymást követő mérés szükséges a riasztáshoz.",
                "Másodlagos ('potyautas') zónák automatikus kizárása az Optimal Start/Stop-ból és a szobai fűtési ráta tanulásból, ha a szoba minden vizes hőleadóján ki van véve a 'Szivattyút / előfűtést indíthat' pipa.",
                "Szigorított Pump Eco csőállandó (k) tanulás: csak stabilan meleg puffer (puffer_min + 3 °C) és változatlan nyitott körszám mellett rögzít mintát, kiugró-érték szűréssel (outlier clamp).",
                "Valós megtakarított hőenergia (kWh és megmaradt puffer °C) számítása és kijelzése a SCADA Szivattyú tooltipben és a Klasszikus nézetben, állítható puffertérfogattal (liter) és opcionális üresjárati hőveszteséggel (kW).",
                "Egységes 1 tizedesjegyű hőmérséklet- és egész páratartalom-kerekítés a teljes SCADA ábrán, tooltipokban és a klasszikus nézet táblázataiban."
            ],
            "changes_en": [
                "Startup & transient sensor grace period (startup_grace_sec / 90s): holds last valid buffer/return readings or clean standby while Zigbee2MQTT/ESP sensors come online after HA restart, eliminating false red Sensor Fault spikes on the timeline.",
                "Per-room frost protection & 2-sample spike filter: each room in Devices & Rooms can now enable/disable frost protection or override the global threshold (3–20 °C, e.g., 5–6 °C for a workshop), requiring 2 consecutive low samples before triggering.",
                "Secondary ('hitchhiker') rooms where all hydronic emitters have can_trigger_pump disabled are automatically excluded from Optimal Start/Stop and heating-rate learning.",
                "Stricter Pump Eco k-factor learning: requires stably warm buffer (>= buf_min + 3 °C), unchanged active circuit count during the warm-up session, and outlier clamping after 2+ samples.",
                "Estimated saved thermal energy (kWh & buffer °C preserved) calculated from configurable buffer volume (L) and idle loop loss (kW, 0 = auto) and shown in the SCADA pump tooltip and Classic view.",
                "Unified 1-decimal temperature and whole-percent humidity rounding across all SCADA tooltips, room cards, and Classic view tables."
            ]
        },
        {
            "version": "2.0.6",
            "title_hu": "Hőleadónkénti szivattyú- és előfűtés-indítási engedély (Potyautas / másodlagos zóna mód)",
            "title_en": "Per-Emitter Pump & Preheat Trigger Permission (Secondary / Hitchhiker Zone Mode)",
            "changes_hu": [
                "Új, hőleadónként kapcsolható 'Szivattyút / előfűtést indíthat' (can_trigger_pump, alap: be) opció az Eszközök & Szobák fülön minden vizes hőleadóhoz (radiátor, fancoil, padló, mennyezet).",
                "Kikapcsolva az adott hőleadó (pl. műhely radiátor, okos TRV vagy későbbi műhely fancoil) soha nem indítja el a központi szivattyút, nem ébreszti fel a Pump Eco-t, nem kér cső-előforgatást (preheat) és hidegindítást (pipe_priming) — csak akkor fűt ('potyautasként'), amikor a lakóhelyiségek miatt amúgy is kering a víz.",
                "Ha az adott zónának van szelepe vagy TRV-je, az órarendje kikapcsolt (pl. éjszakai) sávjában vagy cél elérésekor automatikusan lezárja a kört (még hidegindításnál is, ha más kör nyitva van), így a puffer hőenergiája teljes egészében a lakóhelyiségeknek marad."
            ],
            "changes_en": [
                "Added per-emitter 'Can start pump / preheat' (can_trigger_pump, default: on) toggle in Devices & Rooms for every hydronic emitter (radiator, fancoil, underfloor, ceiling).",
                "When unchecked, the emitter (e.g., workshop radiator, smart TRV, or secondary fancoil) never starts the central pump, never wakes Pump Eco, and never triggers pipe preheat or cold-start pipe_priming — it only heats opportunistically ('hitchhiker mode') while primary rooms are already circulating water.",
                "If the secondary zone has a zone valve or TRV, it automatically stays closed during its OFF schedule (e.g., at night, even during pipe_priming when primary loops are open) or once satisfied, preserving buffer energy for the main living space."
            ]
        },
        {
            "version": "2.0.5",
            "title_hu": "SCADA passzív radiátor-fűtés figyelés (10p/1ó), folyamatos áramlásvonal és tiszta 1 tizedes kijelzés",
            "title_en": "SCADA Passive Radiator Warming Tracker (10m/1h), Continuous Unvalved Flow & 1-Decimal Display",
            "changes_hu": [
                "Passzív szobai hőmérséklet-emelkedés figyelés (10 percenkénti mintavétel, max. 1 órás gördülő ablak a memóriában): ha a fő szivattyú fut és egy szabályozatlan radiátoros helyiségben emelkedik a hőmérséklet (+0,1 °C), a SCADA radiátor ikonja és szobakerete aktív fűtést mutat.",
                "Folyamatos áramlásvonal és aktív osztó-csonk a szelep nélküli (szabad) radiátoros körökhöz, amíg a fő szivattyú fut; a hőleadóval rendelkező kikapcsolt körök már nem jelennek meg tévesen 'Ledugózva / tartalék' felirattal.",
                "A SCADA folyamatábrán a puffer, az előremenő és a visszatérő hőmérsékletek 1 tizedesjegyre kerekítve jelennek meg (pl. 62.9 °C a 62.875 °C helyett)."
            ],
            "changes_en": [
                "Passive room temperature-rise tracker (10-minute sampling, max 1-hour rolling window in memory): when the main pump runs and an uncontrolled radiator room warms up (+0.1 °C), its SCADA radiator icon and room border show active heating.",
                "Continuous animated flow pipe and active manifold port for unvalved hydronic loops while the main pump runs; disabled circuits with assigned emitters no longer falsely display as 'Capped / spare'.",
                "SCADA buffer, flow, and return temperatures are now rounded cleanly to 1 decimal place."
            ]
        },
        {
            "version": "2.0.4",
            "title_hu": "Hotfix: Beállítások többes eszközkijelölő (mentés gomb) és SCADA szoba-boost kikapcsolás javítása",
            "title_en": "Hotfix: Fix Settings Multi-Select Entity Checkboxes (Save Bar) & SCADA Room Boost Toggle",
            "changes_hu": [
                "Javítva a Beállítások → Rendszer & Bekötés fülön a többes kijelölő dobozok (Fancoil / vizes termosztátok, Klíma termosztátok, Régi automatizálások) attribútum-elírása (data-cfg-multi -> data-cfg-list), amely miatt pipáláskor nem jelent meg a Mentés sáv.",
                "Javítva a SCADA szobafiókban a Szobai Boost leállítása gomb attribútum-elírása (data-room-boost-active -> data-room-boost-on)."
            ],
            "changes_en": [
                "Fixed an attribute name mismatch (data-cfg-multi -> data-cfg-list) on Settings multi-select checkbox lists (Fancoil/Hydronic thermostats, AC thermostats, Legacy automations) that prevented the Save bar from appearing.",
                "Fixed an attribute mismatch (data-room-boost-active -> data-room-boost-on) on the Room Boost cancel button inside the SCADA room drawer."
            ]
        },
        {
            "version": "2.0.3",
            "title_hu": "Hotfix: Családi üzemmódú Lovelace kártya betöltési hiba javítása",
            "title_en": "Hotfix: Fix Family Mode Lovelace Card Loading Error",
            "changes_hu": [
                "Javítva a Családi (Family) módú Lovelace kártyán a 'Hibrid Fűtés betöltése...' elakadását okozó változónév-elírás (s -> st a szobai előmelegítés/várakozás jelvényben, hybrid-heating-card.js)."
            ],
            "changes_en": [
                "Fixed a ReferenceError (s -> st) in the Family mode Lovelace card status badge logic that caused Family mode cards to stay stuck on 'Loading Hybrid Heating...' (hybrid-heating-card.js)."
            ]
        },
        {
            "version": "2.0.2",
            "title_hu": "Hidegindítási cső-előmelegítés, előremenő/köri szenzorok, egyedi szelep-időzítések, körszivattyú- és forráshiba-védelem",
            "title_en": "Cold-Start Pipe Priming, Flow/Circuit Sensors, Per-Valve Delays, Circuit-Pump & Universal Source Watchdog",
            "changes_hu": [
                "Hidegindítási cső-előmelegítés (pipe_priming) állítható puffer-ráhagyással (pump_cold_start_margin, alap +3,0 °C): hideg pufferből (klímás nap után) ébredve a szivattyú mindenképp átmelegíti a visszatérő csövet a küszöbig, miközben a futó klímák/tartalék nem állnak le — megszűnik a felfűtési holtjárat, és csak egyszerre meleg puffernél és visszatérőnél történik egyetlen tiszta átadás.",
                "Központi osztó előtti előremenő hőmérő (flow_temp_sensor) és körökre lebontott előremenő + visszatérő szenzorok: valódi fűtőköri ΔT, belső hőcserélő hőlépcső a SCADA főablakon, körszintű nyári harmatpont-védelem és keringéshiba-észlelés.",
                "Vegyes körök egyedi hőleadó-leválasztása (isolation_valve + Mennyezet/Falfűtés ikon) és valódi 100%-os TRV-nyitás (climate.* fejeknél max_temp-re nyit, off/min_temp-re zár): egy körön osztozó radiátor (Zigbee TRV) és mennyezet/fancoil fűtéskor külön szabályozható, nyári hűtéskor a nem hűthető hőleadó automatikusan lezár.",
                "Egyedileg állítható szelepnyitási idők minden egyes szelepnél (0–300 mp, alap 10 mp) pontos ébresztő időzítővel (call_later): gyors 10 mp-es on-off szelepek, 30–45 mp-es Zigbee TRV-k és 120+ mp-es termoelektromos fejek szabadon keverhetők, párhuzamos és soros ágakkal, opcionális Bypass körrel, körönkénti szivattyú móddal (control_type = pump) és szabad (körön kívüli) hőleadók figyelembevételével.",
                "Egységes Forrás-egészség és Hőtermelés-figyelő (Proof-of-Heat Watchdog, source_fault_timeout_min) + bivalens hiszterézis (+1,5 °C) + minimális forrástartási idő (source_min_dwell_min) + napkollektor anti-short-cycle (3p/3p) és 105 °C stagnálás-védelem + Családi kártya jelvényjavítás (Előmelegítés / Fűtésre vár jelzés lemaradó szobánál)."
            ],
            "changes_en": [
                "Cold-Start Pipe Priming (pipe_priming) with configurable buffer margin (pump_cold_start_margin, default +3.0 °C): waking from a cold buffer warms the return loop to return_min_temp while active ACs/backup stay on — eliminating the warm-up dead-time gap and performing a single clean handover only when both buffer and return are ready.",
                "Central manifold flow thermometer (flow_temp_sensor) and per-circuit flow + return sensors: real loop ΔT, buffer coil drop on the SCADA schematic, per-circuit summer dew-point protection, and circulation fault detection.",
                "Mixed-circuit per-emitter isolation (isolation_valve + Ceiling/Wall icon) and true 100% TRV opening (sets climate.* TRVs to max_temp on open and off/min_temp on close): mixed radiator + ceiling/fancoil loops regulate independently in heating and auto-isolate non-cooling emitters in summer cooling.",
                "Per-valve individual opening delays on every circuit valve and emitter TRV (0–300 s, default 10 s) with exact wake-up scheduling (call_later): freely mix 10 s on-off valves, 30–45 s Zigbee TRVs, and 120+ s thermoelectric heads across parallel or series paths, plus optional Bypass loop, per-circuit pump mode (control_type = pump), and demand tracking for unassigned free emitters.",
                "Universal Source Health & Proof-of-Heat Watchdog (source_fault_timeout_min) + bivalent hysteresis (+1.5 °C) + min source dwell (source_min_dwell_min) + solar thermal anti-short-cycle (3m/3m) & 105 °C stagnation guard + Family Card badge fix (shows Priming / Waiting instead of Just Right when a room lags target)."
            ]
        },
        {
            "version": "2.0.1",
            "title_hu": "Hotfix: Home Assistant 2026+ import javítás és natív szolgáltatások javítása",
            "title_en": "Hotfix: Home Assistant 2026+ Import Fix & Native Service Handler Fix",
            "changes_hu": [
                "Eltávolítva a Home Assistant újabb verzióiban megszűnt homeassistant.const.EVENT_CORE_CONFIG_UPDATED import (__init__.py) — közvetlen 'core_config_updated' eseménynév használata a 100%-os verziókompatibilitáshoz.",
                "Javítva az 5 natív HA szolgáltatás (start_boost, cancel_boost, reset_calibration) metódushívása a koordinátor tényleges metódusneveire (activate_boost, activate_room_boost, cancel_boost, cancel_room_boost, reset_dynamic_calibration)."
            ],
            "changes_en": [
                "Removed deprecated homeassistant.const.EVENT_CORE_CONFIG_UPDATED import from __init__.py, using the canonical 'core_config_updated' event name directly for full HA version compatibility.",
                "Fixed native HA service handlers (start_boost, cancel_boost, reset_calibration) to call the coordinator's exact methods (activate_boost, activate_room_boost, cancel_boost, cancel_room_boost, reset_dynamic_calibration)."
            ]
        },
        {
            "version": "2.0.0",
            "title_hu": "Grafikus SCADA főablak, újratervezett Beállítások és tiszta energiaspóroló motor",
            "title_en": "Graphical SCADA Main View, Redesigned Settings & Pure Energy-Saving Engine",
            "changes_hu": [
                "Teljesen új, dinamikus grafikus SCADA főablak (Élő állapot fül): csak a ténylegesen meglévő hardvereket és hidraulikai bekötéseket rajzolja ki (animált csőáramlások, rétegződő puffer belső hőcserélővel, forgó szivattyú-járókerék, szegmentált LFP akku, napkollektor, A2W, gáz és szobai fancoil/radiátor/padlófűtés ikonok), lebegő egér-ráhúzásos tooltipekkel és rátapintós eszköz-beállító oldalfiókkal.",
                "Újratervezett, kategória-menüs Beállítások fül: élő keresővel mind a 140 paraméterre, „Csak a módosítottak” szűrővel, Alap / Mérnöki szétválasztással, 4 egykattintásos Rendszer-sablonnal, élő PV/akku/fűtési görbe előnézettel és kattintható „Javítás →” gombokkal az ellenőrzőlistában.",
                "Új tiszta hőfizikai energiaspóroló motor (pénzügyi/tarifa logika nélkül): öntanuló szobai Optimal Start & Optimal Stop kigurulás, passzív napsütés-felismerés, PV/időjárás-előrejelzés alapú napsütés-kivárás és fagy előtti hőtárolás, időjárás-követő fűtési görbe (A2W / gáz), szobai jelenlét-alapú Eco visszavétel és 24 órás grafikus üzemmód-idővonal.",
                "Mobilos / Companion App oldalsáv-javítás (☰ hamburger menü gomb), automatikus felhasználói nyelvszinkron az oldalsáv-címhez (Hibrid Fűtés ↔ Hybrid Heating) és 6 natív Home Assistant szolgáltatás (services.yaml)."
            ],
            "changes_en": [
                "Brand-new dynamic Graphical SCADA Main View (Live Status tab): renders only your real hardware and hydraulic couplings (animated pipe flows, stratified buffer with internal coil, spinning pump impeller, segmented LFP battery, solar thermal, A2W, gas & per-room fancoil/radiator/underfloor icons) with floating hover tooltips and tap-to-configure hardware drawers.",
                "Redesigned category-based Settings UI: instant live search across all 140 parameters, 'Modified Only' filter, Core vs. collapsible Engineering parameters, 4 one-click Quick-Start System Presets, live PV/battery/heating-curve previews, and clickable 'Fix →' buttons in the Health Check banner.",
                "Pure thermal-physics Energy-Saving Engine (100% local, zero tariff/pricing logic): self-learning per-room Optimal Start & Optimal Stop coast-down, passive solar gain guard, PV/weather forecast solar wait & pre-cold thermal storage, Weather Compensation heating curve (A2W / gas), room-level presence Eco setback, and a 24-hour graphical mode timeline.",
                "Mobile / Companion App sidebar menu button (☰), live per-user sidebar title language sync (Hybrid Heating ↔ Hibrid Fűtés), and 6 native Home Assistant services (services.yaml)."
            ]
        },
        {
            "version": "1.9.9",
            "title_hu": "Teljes konfiguráció mentése és szelektív visszaállítása entitás-átirányítással",
            "title_en": "Full Configuration Backup & Selective Restore with Smart Entity Remapping",
            "changes_hu": [
                "Teljes konfiguráció mentése egyetlen JSON fájlba (Beállítások fül tetején): elmenti az összes aktív alrendszert, minden rendszer-entitást, mind a 122 paramétert, a teljes Téli/Nyári 1–4 hetes órarendet, sablonokat, különleges napokat, helyiségeket, fűtőköröket, eszközbeállításokat, a tanult Pump Eco csőállandót (k) és dinamikus klíma-eltolásokat, valamint minden entitás barátságos nevét a későbbi könnyű azonosításhoz.",
                "Szelektív visszaállítási varázsló (checkboxokkal): fájlból való betöltéskor pontosan kiválaszthatod, mit írj felül a futó rendszerben (entitásfüggetlen paraméterek, alrendszerek, rendszer-entitások, órarendek, eszköz-finomhangolás, helyiségek/fűtőkörök, tanult értékek) — a régi, csak órarendet tartalmazó JSON mentéseket is felismeri.",
                "Intelligens entitás-átirányítás (Entity Remapping): ha egy új HA szerveren vagy átnevezés után egy mentett termosztát, szenzor vagy kapcsoló már nem létezik a régi nevén, a varázsló kiemeli a hiányzó entitásokat, és legördülő listából pontosan hozzárendelheted, melyik új entitásra kerüljenek át az órarendek, szobák, fűtőkörök és kalibrációk (vagy kihagyhatod/megtarthatod a jelenlegit)."
            ],
            "changes_en": [
                "One-click Full Configuration Backup (Settings tab): exports all active subsystems, system entities, all 122 parameters, complete Winter & Summer 1–4 week schedules, custom templates, special days, rooms, heating circuits, per-device tuning, learned Pump Eco pipe constant (k) & dynamic AC offsets, plus friendly names of all referenced entities into one portable JSON file.",
                "Selective Restore Wizard (with granular checkboxes): choose exactly which sections to overwrite on your running system (entity-independent parameters, subsystems, system entities, schedules, device tuning, rooms/circuits, learned runtime values) — also supports legacy schedule-only JSON backups.",
                "Smart Entity Remapping: automatically detects renamed or missing thermostats, sensors, switches, mirrors, and window sensors on a new HA server and lets you remap schedules, rooms, circuits, and calibration offsets to any new entity via domain-filtered dropdowns (or skip / keep current)."
            ]
        },
        {
            "version": "1.9.8",
            "title_hu": "Két különálló kézikönyv (HU + EN) és közvetlen GitHub letöltés a WebUI-ból",
            "title_en": "Two Separate Manuals (HU + EN) & Direct GitHub Download from the WebUI",
            "changes_hu": [
                "Két teljes, különálló 12 fejezetes telepítési, működési és konfigurációs kézikönyv a repó docs/ mappájában: magyarul (docs/DOCUMENTATION_HU.md) és angolul (docs/DOCUMENTATION_EN.md) — mind a 122 paraméterrel, 4 komplett gyakorlati rendszerpéldával, 8 kész Home Assistant riasztási automatizációval, Öntanuló, fali tablet, mentés és GYIK fejezetekkel.",
                "Új „Kézikönyvek letöltése GitHubról” kártya a WebUI „Működés és entitások” fülén: külön letöltés (.md) és közvetlen GitHub megnyitás gomb a Magyar és az Angol dokumentációhoz, így a csomag könnyű marad és mindig a legfrissebb verzió tölthető le."
            ],
            "changes_en": [
                "Added two separate, comprehensive 12-chapter Installation, Operation & Configuration Manuals in docs/: English (docs/DOCUMENTATION_EN.md) and Hungarian (docs/DOCUMENTATION_HU.md) — covering all 122 configuration keys, 4 complete system blueprints, 8 ready-to-paste HA alert & automation recipes, Self-Learning guide, wall tablet tips, backup/migration, and FAQ.",
                "Added a dedicated 'Download Manuals from GitHub' card to the WebUI 'How It Works & Entities' tab with separate .md Download and Open on GitHub buttons for both the Hungarian and English manuals."
            ]
        },
        {
            "version": "1.9.7",
            "title_hu": "Hőfok-ack felhős védelem, Pump Eco szobahőmérő elsőbbség és Boost alatti kalibráció szüneteltetése",
            "title_en": "Cloud Temperature ACK Guard, Pump Eco Room Sensor Priority & Boost Dynamic Calibration Pause",
            "changes_hu": [
                "Hőfok-nyugtázás (temp_ack) védelem felhős klímákhoz (_apply_climate + _detect_manual_overrides): ha egy felhős (pl. AUX) klíma lassan veszi át vagy eldobja a célhőfok-váltást (set_temperature), a rendszer nem hoz létre belőle hamis 120 perces kézi felülbírálást, hanem a következő ciklusban automatikusan újraküldi; valódi kézi hőfok-állítás esetén továbbra is azonnal rögzíti a felülbírálást.",
                "Pump Eco szobahőmérő elsőbbsége (_eval_pump_eco_room_demand): amint a külső szobahőmérő eléri a célhőfok + 0,1 °C-ot, a fancoil saját hidegebb belső érzékelőjéből érkező hvac_action=heating jelzés többé nem tartja feleslegesen futva a pufferszivattyút.",
                "Dinamikus klíma-kalibráció szüneteltetése Boost alatt (_update_dynamic_ac_calibration): globális és helyiség-szintű Boost idején a dinamikus eltolás-tanulás automatikusan szünetel és lenullázza a mintavételi időzítőt, így a hirtelen +2 °C-os Boost-ugrás nem tekeri fel maradandóan +3 °C-ig a klíma eltolását."
            ],
            "changes_en": [
                "Cloud temperature acknowledgment (temp_ack) guard (_apply_climate + _detect_manual_overrides): delayed or dropped set_temperature commands on cloud ACs no longer trigger phantom 120-minute manual overrides and are automatically retried on the next cycle, while genuine manual edits remain detected immediately.",
                "Pump Eco room thermometer priority (_eval_pump_eco_room_demand): once the room temperature sensor reaches target + 0.1 °C, a cooler internal fancoil sensor reporting hvac_action=heating can no longer keep the circulation pump running unnecessarily.",
                "Pause dynamic AC calibration during Boost (_update_dynamic_ac_calibration): global and per-room Boost automatically pause dynamic offset adjustment and reset the sampling timer so temporary Boost setpoint jumps never wind up persistent AC offsets."
            ]
        },
        {
            "version": "1.9.6",
            "title_hu": "Pump Eco teljes rendszer-integráció és klíma-beragadás végleges javítása",
            "title_en": "Full Pump Eco System Awareness & Self-Healing AC Turn-Off Fix",
            "changes_hu": [
                "Javítva a Pump Eco szivattyú-újraindulás (active_demand) közbeni téves klímaindítás: a hydronic_carrying_load mostantól az összes aktív/parkolt/felfutó Eco állapotot (eco_standby, overrun, min_off_hold, preheat, active_demand) egységesen fűtőképes vizes üzemként ismeri fel, így a csőfelfutás alatt sem indulnak rá a klímák.",
                "Öngyógyító klíma-leállítás (_apply_climate) és felhős késés elleni védelem (_detect_manual_overrides): a vezérlő soha nem hagyja ki az OFF parancsot egy még heat módban ragadt klímánál csak azért, mert a parancskulcs megegyezik; emellett egy lassú vagy eldobott OFF parancsból nem hoz létre hamis 120 perces kézi felülbírálást.",
                "Eco-tudatos puffer-hiszterézis és Auto-Away védelem: ha a Pump Eco parkolja le a szivattyút meleg puffernél, a 40–41,5 °C sávban sem minősíti tévesen hidegnek a puffert, és 17:00 után sem aktiválja tévesen az Auto-Away módot.",
                "Részleges PV + Pump Eco összhang és szobai Boost javítás: a részleges PV-klíma miatt szüneteltetett fancoilok nem tartják feleslegesen futva a pufferszivattyút, illetve kettős forrás nélküli szobai Boostnál sem indul el a klíma Eco felfutás alatt."
            ],
            "changes_en": [
                "Fixed false AC startups when Pump Eco wakes the pump (active_demand): hydronic_carrying_load now recognizes all Pump Eco states (eco_standby, overrun, min_off_hold, preheat, active_demand) so ACs never kick in during cold-pipe warm-up.",
                "Self-healing AC turn-off (_apply_climate) & cloud-lag override guard (_detect_manual_overrides): never skips sending OFF to a climate entity that is still physically heating, and tracks command acknowledgment so dropped/delayed cloud OFF responses never trigger phantom 120-minute manual overrides.",
                "Eco-aware buffer hysteresis & Auto-Away protection: parking the pump via Pump Eco no longer falsely flags a warm buffer as cold (within the buf_min..buf_min+1.5 °C band) or falsely triggers Auto-Away.",
                "Partial PV + Pump Eco & room Boost harmony: fancoils paused for partial-PV ACs no longer force the buffer pump on, and non-dual-source room boosts no longer fire ACs while hydronic/Eco is carrying the load."
            ]
        },
        {
            "version": "1.9.5",
            "title_hu": "WebUI javítások: nincs visszaugrás mentéskor + nyitott/becsukott blokkok megjegyzése",
            "title_en": "WebUI Fixes: Stay on Panel After Saving Settings + Persistent Collapsed/Expanded Card States",
            "changes_hu": [
                "Javítva a Beállítások mentése és újratöltése utáni visszaugrás a Home Assistant alapértelmezett nézetére: újratöltés közben az integráció többé nem távolítja el átmenetileg az oldalsávos panelt, így mentés után pontosan a Beállítások fülön marad a felület.",
                "Böngészőben (localStorage) tartósan megjegyzi a Beállítások és az Eszközök & Szobák fül minden lenyitható blokkjának nyitott/becsukott állapotát újratöltés, fülváltás és újralépés után is.",
                "Új „Mind kinyitása” / „Mind becsukása” gyorsgombok a Beállítások és az Eszközök & Szobák nézetsávjában."
            ],
            "changes_en": [
                "Fixed Home Assistant jumping back to the default dashboard when clicking Save Settings & Reload: reloads no longer temporarily unregister the sidebar panel, keeping you seamlessly on the Settings tab.",
                "Persisted open/closed state of all collapsible sections on the Settings and Devices & Rooms tabs in browser localStorage across reloads, tab switches, and revisits.",
                "Added quick 'Expand all' / 'Collapse all' buttons to the Settings and Devices & Rooms mode bar."
            ]
        },
        {
            "version": "1.9.4",
            "title_hu": "Valós idejű akku-lemerülés retesz (nincs 1%-os rángatás), Direkt PV akkuvédelem és részletes töltés-jelvény",
            "title_en": "Real-Time Battery Depletion Latch (No 1% Cycling), Direct PV Low-SOC Guard & Recharge Status Badge",
            "changes_hu": [
                "Valós idejű akkumulátor SOC eseményfigyelő (async_track_state_change_event): ha a töltöttség akár egy pillanatra is eléri a leállási küszöböt (soc_stop) két 30 mp-es ciklus között, a rendszer azonnal és perzisztensen lezárja az akkus merítést, és kizárólag a minimum indulási küszöb (soc_start) újbóli elérésekor engedélyezi ismét.",
                "Új opcionális beállítás: Lemerült akkunál a Direkt PV is várja meg az indulási SOC küszöböt (alapból BE) — így lemerülés után +1% töltésre sem indít klímát és nem rángatja az akkut, amíg az vissza nem töltődik a beállított indulási szintre (soc_start). Kikapcsolva is gyors (≤30 mp / azonnali) PV-leállás védi a lemerült akkut felhőátvonuláskor.",
                "Átlátható akku állapotjelvény és naplózás: lemerült reteszelt állapotban az Élő állapot fül pontosan kiírja a célküszöböt (pl. „Töltésre vár (21% → 35%)”), a döntésnapló pedig rögzíti a lezárást és az újbóli feloldást."
            ],
            "changes_en": [
                "Real-time battery SOC state-change latch (async_track_state_change_event): even a brief dip to <= soc_stop between 30s update cycles immediately latches and persists battery discharge lockout until SOC climbs back to >= soc_start.",
                "New optional setting: Hold Direct PV until battery reaches start SOC after depletion (default ON) — prevents +1% micro-charging from re-triggering ACs and yanking a depleted battery. Even when disabled, depleted batteries use a fast cloud exit (<=30s / immediate at <= soc_stop) instead of waiting the full pv_stop_delay_sec.",
                "Clear live badge & decision logs: displays exact recharge progress (e.g. 'Recharging (21% → 35%)') while locked out and logs both depletion lockout and recharge unlock events."
            ]
        },
        {
            "version": "1.9.3",
            "title_hu": "Napelemes/akkus visszaállás javítása meleg pufferre, pontos 100%-os PV-fedezet és Pump Eco klíma-védelem",
            "title_en": "Fix Solar/Battery Fallback to Warm Buffer, Strict 100% Per-AC PV Staging & Pump Eco AC Guard",
            "changes_hu": [
                "Javítva a fantom PV-fedezet számítás (_compute_pv_stage_capacity): visszamoduláló klímáknál többé nem számol hamis 0 W-os alapterhelést, így csak akkor tart fenn (vagy indít részlegesen) napelemes klímát, ha a valós napelem-termelés eléri a beállított fedezetet (alapból 100%-ot) az adott klímához.",
                "Új opcionális beállítás: Meleg puffer elsőbbsége az akkus klímafűtéssel szemben (alapból BE) — ha van bőven hő a pufferben és elfogy a 100%-os direkt PV-fedezet, a rendszer nem meríti az akkut a klímákkal, hanem tisztán visszaáll a meleg pufferre és a fancoilokra.",
                "Új opcionális beállítás: Részleges napelemes átállás engedélyezése (alapból BE) — bekapcsolva annyi klímát visz napelemről, amennyit 100%-ban el tud látni (a többi szoba marad a pufferen); kikapcsolva meleg puffernél csak akkor vált PV-re, ha az összes ütemezett klímát egyszerre el tudja látni.",
                "Javítva a Pump Eco és a klímavezérlés együttműködése: amikor a Pump Eco meleg puffer mellett készenlétbe (eco_standby) állítja a szivattyút, a rendszer vizes üzemnek tekinti és nem indítja rá tévesen a klímákat."
            ],
            "changes_en": [
                "Fixed phantom PV coverage calculation (_compute_pv_stage_capacity): modulated inverter ACs no longer clamp house base load to 0 W, ensuring direct PV mode (and partial staging) only runs when real PV output truly meets the configured coverage target (default 100%) for each AC.",
                "New optional setting: Warm buffer priority over battery AC heating (default ON) — when the buffer holds usable heat and 100% direct PV drops away, the controller returns cleanly to the warm buffer instead of draining the home battery with ACs.",
                "New optional setting: Allow partial solar PV staging (default ON) — when enabled, runs as many scheduled ACs on PV as can be 100% covered while remaining rooms stay on the warm buffer; when disabled on a warm buffer, only switches to PV when all scheduled ACs are covered.",
                "Fixed Pump Eco + AC interaction: when Pump Eco parks the pump in eco_standby on a warm buffer, hydronic heating is still considered carrying the load so split ACs do not falsely turn on."
            ]
        },
        {
            "version": "1.9.2",
            "title_hu": "Pro / Családi (kerek touch-termosztát) / Gyerek (szülői zár + PIN) kártyamódok, blokksorrend és Panel Eco státusz",
            "title_en": "Pro / Family (Circular Touch Dial) / Kids (Parental Lock & PIN) Card Modes, Section Order & Panel Eco Status",
            "changes_hu": [
                "Három választható Dashboard kártyamód (card_mode): Pro (teljes vezérlés), Családi (beépített, közvetlenül ujjal tekerhető 270°-os kerek touch-termosztát szobánként, központi fali tabletre) és Gyerek (nagy, színes, emojival és ujjbarát csúszkával ellátott kártya szobaszűrővel).",
                "Központi szülői engedélyező zár és beállítható PIN kód Gyerek módhoz: a Hibrid Fűtés oldalsávos panel Beállítások fülén megadható egy 4–8 számjegyű PIN kód, a PIN-feloldás időtartama (alapból 15 perc) és a biztonságos hőmérsékleti korlát (19,5–23,0 °C), emellett natív Home Assistant kapcsoló (switch) is tartozik hozzá. A PIN-ellenőrzés és a hőfok-korlát backend oldalon történik (a PIN nem kerül ki a kártya adataiba).",
                "Kártyán belüli blokksorrend (section_order) ↑/↓ gombokkal és szobaszűrő (room_ids) a vizuális szerkesztőben.",
                "Élő Pump Eco státuszkártya és gyors KI/BE gomb a Hibrid Fűtés panel Élő állapot fülén is + javítva a Beállítások fül pump_eco_mode mentése."
            ],
            "changes_en": [
                "Three Dashboard Card modes (card_mode): Pro (full engineering view), Family (built-in interactive 270° circular touch thermostat dial per room for wall tablets), and Kids (large color-coded emoji & slider card with room filter).",
                "Central Parental Lock & configurable PIN for Kids mode: set a 4–8 digit PIN, temporary unlock duration (default 15 min), and safe min/max °C bounds (default 19.5–23.0 °C) in the Hybrid Heating sidebar Settings tab, plus a native Home Assistant switch entity. PIN verification and temperature clamping are enforced on the backend without exposing the PIN to the card payload.",
                "Customizable Pro card section order (section_order) with ↑/↓ buttons and per-card room filter (room_ids) in the Visual Editor.",
                "Added live Pump Eco status card & quick toggle to the sidebar panel's Live Status tab and fixed saving pump_eco_mode from Settings."
            ]
        },
        {
            "version": "1.9.1",
            "title_hu": "Gyorsjavítás: szobához nem rendelt fancoil indulási hiba javítása (kártya betöltése)",
            "title_en": "Hotfix: Fix startup crash with standalone fancoils (restores custom card loading)",
            "changes_hu": [
                "Javítva az integráció indulási hibája (AttributeError: _friendly_name), amely akkor lépett fel, ha egy fancoil nem tartozott helyiséghez (önálló hőleadó) és a következő órában fűtési igénye volt — emiatt nem töltődött be a vezérlő és a custom:hybrid-heating-card sem."
            ],
            "changes_en": [
                "Fixed a startup crash (AttributeError: _friendly_name) triggered when a standalone fancoil (not assigned to a room) had an upcoming heating slot, which prevented the integration and custom:hybrid-heating-card from loading."
            ]
        },
        {
            "version": "1.9.0",
            "title_hu": "Energiatakarékos szivattyú mód (öntanuló előforgatással), Eco Dashboard blokk és kártya-javítások",
            "title_en": "Pump Eco Mode (Self-Learning Pre-Circulation), Eco Card Module & Mode Label Fixes",
            "changes_hu": [
                "Új Energiatakarékos szivattyú mód (Pump Eco): ha nincs valós szobai hőigény, utókeringetés után leállítja a pufferszivattyút (megőrizve a tartály rétegződését és csökkentve az üresjárati veszteséget), rángatásgátló min. futás-/állásidővel. Kikapcsolva a rendszer 100%-ban változatlanul a megszokott módon fut.",
                "Előretekintő előforgatás (Automata öntanuló / Manuális 1–60 perc): az órarend következő fűtési igénye előtt időben megindítja a keringetést, hogy a visszatérő ág elérje a minimum hőfokot. Automata módban minden hideg induláskor leméri a csőfelfutást az aktuális pufferhőmérséklethez viszonyítva, és öntanulással pontosítja az előforgatási időt.",
                "Új opcionális Eco szivattyú vezérlő és monitorozó modul a Dashboard kártyán (show_eco_pump) + fejléc Eco státuszjelvény (show_eco_badge) és elrejthető fejléc (show_header) a dedikált második kártyához.",
                "Új natív Home Assistant kapcsoló entitás az Energiatakarékos szivattyú módhoz.",
                "Javítva a Dashboard kártyán a modes.bivalent_comfort_heating és az összes többi üzemmód-felirat/szín téma illesztése."
            ],
            "changes_en": [
                "New Pump Eco Mode: parks the circulation pump after overrun when no room actually demands heat (preserving buffer stratification and reducing idle pipe losses), protected by anti-short-cycle min run/off timers. When disabled, behavior is 100% identical to prior versions.",
                "Lookahead Pre-Circulation (Auto Self-Learning / Manual 1–60 min): starts circulation ahead of the next scheduled heating transition so the return line reaches return_min_temp on time. Auto mode measures real cold-start warm-up times relative to buffer temperature and continuously refines its thermal constant.",
                "Added optional Pump Eco control & monitoring section to custom:hybrid-heating-card (show_eco_pump), header Eco status badge (show_eco_badge), and optional show_header toggle for dedicated secondary monitoring cards.",
                "Added native Home Assistant switch entity for Pump Eco Mode.",
                "Fixed mismatched operating mode labels and accent colors (e.g. bivalent_comfort_heating) on the Dashboard Card."
            ]
        },
        {
            "version": "1.8.4",
            "title_hu": "Helyiségenkénti Boost, nyári hűtés-boost (-1 °C) és kártyás/paneles vezérlés",
            "title_en": "Per-Room Boost, Summer Cooling Boost (-1 °C) & Card/Panel Controls",
            "changes_hu": [
                "Helyiségenkénti Boost: a globális Boost mellett bármelyik szoba önállóan is boostolható és leállítható a Dashboard kártyáról és a Hibrid Fűtés panel Élő állapot füléről is, anélkül hogy a többi helyiséget megemelné.",
                "Nyári / hűtéses Boost eltolás: hűtési üzemmódban a Boost (globális és szobai egyaránt) hűtő irányba tolja a célhőfokot (alapértelmezett: -1,0 °C, fűtésnél: +2,0 °C — mindkettő külön állítható a Beállításokban).",
                "A szobai Boost tiszteletben tartja a kétforrásos Boost beállítást, a vizes körök igényét, a klímákat és a fancoilokat is, valamint HA újraindítás után is megmarad a lejáratáig.",
                "Javítva a kártyán a boost_heating üzemmód feliratának megjelenítése."
            ],
            "changes_en": [
                "Per-room Boost: alongside global Boost, individual rooms can now be boosted and cancelled independently from both the Dashboard Card and the sidebar panel Live Status tab without affecting other rooms.",
                "Summer / Cooling Boost delta: in cooling mode, both global and per-room Boost shift targets downward (default: -1.0 °C; heating default: +2.0 °C — both configurable in Settings).",
                "Per-room Boost works across fancoils, ACs, dual-source boost, and hydronic circuits, and persists across HA restarts until expiry.",
                "Fixed boost_heating operating mode label display on the Dashboard Card."
            ]
        },
        {
            "version": "1.8.3",
            "title_hu": "Dashboard kártya: azonnali hőfok-csúszka, gyors −/+ léptetés és natív körtermosztát",
            "title_en": "Dashboard Card: Instant Temperature Slider, Race-Free Fast −/+ Stepping & Native Dial",
            "changes_hu": [
                "Javítva a kártyás − / + léptetés gyors kattintásnál fellépő visszaugrási hibája: a léptetés mostantól DOM-újraépítés nélkül, helyben frissíti a kijelzőt, összevonja a gyors egymás utáni kattintásokat egyetlen parancsba, és nem engedi, hogy háttérfrissítés visszaugorjon az előző értékre.",
                "Új, ujjal és egérrel is kényelmesen húzható hőmérséklet-csúszka minden szobakártyán és önálló hőleadón (azonnali küldéssel elengedéskor, a beállított kézi hőfoksávhoz igazítva).",
                "Nyomva tartással folyamatosan léptető − / + gombok, valamint egykattintásos natív Home Assistant körtermosztát megnyitás a hőfok-kijelzőre koppintva.",
                "A kártyaszerkesztőben külön ki-/bekapcsolható a csúszka megjelenítése (show_sliders)."
            ],
            "changes_en": [
                "Fixed rapid − / + click snap-back bug on the dashboard card: stepping now updates DOM values in place without rebuilding innerHTML, coalesces rapid taps into a single backend command, and blocks stale background polls during active edits.",
                "Added a smooth, touch-friendly temperature slider to every room card and standalone emitter (commits immediately on release, scaled to configured manual override bounds).",
                "Added press-and-hold auto-repeat on − / + buttons and 1-tap native Home Assistant circular thermostat dial (more-info) by tapping the target temperature readout.",
                "Added a show_sliders toggle in the Visual Card Editor."
            ]
        },
        {
            "version": "1.8.2",
            "title_hu": "Dashboard kártya: Aktív fűtési órarend (sablon) és szezonális profil választó",
            "title_en": "Dashboard Card: Active Heating Schedule (Template) & Season Selector",
            "changes_hu": [
                "A beépített Dashboard kártya (custom:hybrid-heating-card) közvetlen „Aktív fűtési órarend” választót kapott (Normál órarend vagy bármely elmentett 24 órás egyedi sablon, pl. Home Office, Vendégek), mellette egykattintásos Téli / Nyári profilváltóval.",
                "Ha egyedi sablon aktív, a kártya fejléce és a választó sáv is kiemelve jelzi.",
                "A kártya vizuális szerkesztőjében külön ki-/bekapcsolható az órarend- és szezonválasztó sáv (show_schedule_selector).",
                "Új WebSocket parancsok (select_schedule_template, set_season_profile) és azonnali kártya-állapot frissítés."
            ],
            "changes_en": [
                "Added an Active Heating Schedule selector directly to the built-in Dashboard Card (custom:hybrid-heating-card) to switch between Normal Schedule and any saved 24h custom template, paired with a 1-click Winter / Summer season toggle.",
                "Highlights active custom schedule templates both in the selector bar and the card header subtitle.",
                "Added a show_schedule_selector toggle to the Visual Card Editor.",
                "Added select_schedule_template and set_season_profile WebSocket actions with instant card state refresh."
            ]
        },
        {
            "version": "1.8.1",
            "title_hu": "Javítás: CustomElementRegistry duplikált panel-regisztráció védelem",
            "title_en": "Fix: CustomElementRegistry Guard for Panel Re-Registration",
            "changes_hu": [
                "A hybrid-heating-panel.js végén lévő customElements.define(...) hívás if (!customElements.get('hybrid-heating-panel')) védőfeltételt kapott, így integráció-újratöltéskor, frissítéskor vagy ismételt modulbetöltéskor nem dob CustomElementRegistry frontend hibát a Home Assistant naplóban."
            ],
            "changes_en": [
                "Guarded customElements.define('hybrid-heating-panel', ...) with if (!customElements.get('hybrid-heating-panel')) to prevent duplicate CustomElementRegistry errors in Home Assistant frontend logs on reload or update."
            ]
        },
        {
            "version": "1.8.0",
            "title_hu": "Beépített Dashboard kártya (Lovelace) vizuális szerkesztővel és élő szobavezérléssel",
            "title_en": "Built-in Lovelace Dashboard Card with Visual Editor & Live Room Controls",
            "changes_hu": [
                "Beépített, nulla konfigurációs Dashboard kártya (custom:hybrid-heating-card), amely automatikusan megjelenik a Home Assistant Kártya hozzáadása listájában (kézi Lovelace erőforrás felvétel nélkül, Nabu Casán és mobilappban is).",
                "Vizuális kártyaszerkesztő (cím, Kompakt/Teljes mód, vezérlősáv, telemetria, helyiségek, önálló eszközök és panel-ugrógomb ki/bekapcsolása YAML nélkül).",
                "Interaktív szobai és önálló eszköz célhőfok-léptetés (− / + 0,5 °C, pergésmentesített küldéssel), egygombos felülbírálás-törlés, üzemmódváltó (Auto / Komfort / Hűtés / Szünet), Boost gomb, adaptív puffer/PV/akku/hőmérséklet telemetria és riasztási sáv (tűz megrakása, fagy/túlmelegedés, Auto-Away).",
                "Új könnyűsúlyú WebSocket végpont (hybrid_heating/get_card_state) és kártyás felülbírálási parancsok (set_room_override, set_device_override) a gyors mobil- és tabletes frissítéshez."
            ],
            "changes_en": [
                "Built-in zero-config Lovelace Dashboard Card (custom:hybrid-heating-card) auto-registered into Home Assistant's Add Card picker (no manual Lovelace resource needed; works over Nabu Casa and Companion App).",
                "Visual Card Editor (custom title, Compact/Full mode, toggles for controls, telemetry, rooms, standalone emitters, and panel link — no YAML required).",
                "Interactive room and standalone emitter temperature steppers (− / + 0.5 °C with debounced commit), 1-click override clear, quick mode pills (Auto / Comfort / Cooling / Pause), Boost toggle, adaptive buffer/PV/battery/temperature telemetry, and smart alert banner.",
                "New lightweight WebSocket endpoint (hybrid_heating/get_card_state) plus set_room_override / set_device_override actions for instant dashboard responsiveness."
            ]
        },
        {
            "version": "1.7.1",
            "title_hu": "Dinamikus klíma-kalibráció: választható mentési mód és állítható mintavételezési idő",
            "title_en": "Dynamic AC Calibration: Selectable Persistence Mode & Configurable Sampling Interval",
            "changes_hu": [
                "Választható kalibráció-megőrzési mód a dinamikus klíma-kalibrációhoz: Tartós mentés (HA újraindítás és klímaleállás után is megmarad), Csak futásidőben (HA újraindításkor nulláz), vagy Minden klímainduláskor újrakalibrál (leálláskor 0 °C-ra áll vissza).",
                "Állítható mintavételezési sűrűség (1–60 perc, alapértelmezett: 5 perc) a korábbi fix 15 perc helyett.",
                "Egygombos „Dinamikus kalibráció nullázása” gomb és látható beállítások közvetlenül a Kényelem és riasztások kártyán (Egyszerű nézetben is elérhető, ha van klíma)."
            ],
            "changes_en": [
                "Selectable persistence mode for Dynamic AC Calibration: Save permanently (survives HA restarts and AC stops), Keep in RAM for session (resets on HA restart), or Recalibrate from 0 °C on every AC start.",
                "Configurable sampling interval (1–60 minutes, default: 5 min) replacing the hardcoded 15-minute interval.",
                "One-click Reset Dynamic Calibration button and immediate controls in the Calibration & Comfort card (also visible in Simple view when ACs are enabled)."
            ]
        },
        {
            "version": "1.7.0",
            "title_hu": "Hibrid aktív-forráskövető szobatermosztát, Konfiguráció-ellenőrző és Egyszerű/Haladó felület",
            "title_en": "Active-Source Hybrid Room Thermostat, Config Health Checker & Simple/Advanced UI",
            "changes_hu": [
                "Aktív hőforrást követő hibrid szobai tükörtermosztát mód: egyetlen fizikai fali termosztát (pl. Zigbee) automatikusan mindig az adott szobában éppen fűtő/hűtő eszköz valós szobacélját tükrözi (eltolás nélkül, ping-pong mentesen), eltekerve pedig szobaszinten vezérli az aktív hőforrást (puffer/fancoil és klíma közötti zökkenőmentes átadással). Az eszközönkénti mód továbbra is választható szobánként.",
                "Élő Konfiguráció-ellenőrző az Eszközök & Szobák fülön (és jelvény a fülön): azonnal jelzi a több szobába elpipált duplikált eszközöket, az ütköző tükörtermosztátokat, a hiányzó szobahőmérőket és a dupla generic_thermostat hiszterézist.",
                "Egyszerű / Haladó nézet kapcsoló és összecsukható kártyák az Eszközök & Szobák és a Beállítások füleken: letisztult napi nézet alapból, minden mély paraméter egyetlen kattintásra a Haladó nézetben.",
                "Az eszközönkénti független órarendek megmaradtak (költség/komfort optimalizáláshoz hőforrásonként, 1:1 másolással)."
            ],
            "changes_en": [
                "Active-Source-Following Hybrid Room Thermostat mode: a single physical wall thermostat (e.g. Zigbee) automatically mirrors the true room target of whichever emitter is currently active in that room (zero ping-pong, offset-compensated) and applies manual twists at room level with seamless handoff between hydronic fancoils and split ACs. Per-device mode remains selectable per room.",
                "Live Configuration Health Checker on the Devices & Rooms tab (plus tab warning badge): immediately flags duplicate devices assigned to multiple rooms, conflicting mirror thermostats, missing room thermometers, and double generic_thermostat hysteresis.",
                "Simple / Advanced UI view toggle and collapsible section cards on the Devices & Rooms and Settings tabs: clean everyday layout by default, with every deep tuning option one click away in Advanced mode.",
                "Independent per-device schedules remain intact for cost-vs-comfort tuning per heat source (with 1-click schedule copy)."
            ]
        },
        {
            "version": "1.6.4",
            "title_hu": "WebUI panel szintaxishiba javítása (üres oldal Nabu Casa / mobilapp elérésnél)",
            "title_en": "Fix: WebUI Panel JS Syntax Error (Blank Panel on Nabu Casa / Companion App)",
            "changes_hu": [
                "Kritikus WebUI javítás: a hybrid-heating-panel.js 1624. sorában lévő kóbor sablonlezárás (`;`) eltávolítva, ami friss betöltéskor (Nabu Casa, mobilapp vagy cache-ürítés után) üres fehér panelt és SyntaxError hibát okozott.",
                "Teljes JavaScript szintaxis- és sablonzárójel-ellenőrzés lefuttatva a teljes panel-fájlra (0 hiba)."
            ],
            "changes_en": [
                "Critical WebUI fix: removed a stray template-literal terminator (`;`) on line 1624 of hybrid-heating-panel.js that caused a SyntaxError and blank panel on fresh loads (Nabu Casa, Companion App, or after clearing browser cache).",
                "Verified full JavaScript syntax and nested template-literal balance across the entire panel bundle (0 errors)."
            ]
        },
        {
            "version": "1.6.3",
            "title_hu": "Eszközönkénti tükörtermosztátok szobán belül (nincs klíma-fancoil kereszt-felülbírálás)",
            "title_en": "Per-Device Mirror Thermostats Inside Rooms (No Cross-Device Override Loop)",
            "changes_hu": [
                "A külső/fizikai tükörtermosztátok mostantól szobán belül külön-külön az egyes fűtőeszközökhöz (pl. csak a fancoilhoz, a klímához nem) rendelhetők hozzá.",
                "Megszűnt a kereszt-felülbírálás: a fancoil tükörtermosztátja kizárólag a hozzárendelt fancoil célhőfokát tükrözi, és annak elállítása többé nem bírálja felül a szobában lévő split klímát (és fordítva sem).",
                "A helyiség továbbra is összefogja a fancoilt és a klímát (szobahőmérő, páratartalom, közös forrás-átadás és az egész szobát vezérlő Virtuális Szobatermosztát).",
                "Automatikus migráció: a korábbi szobaszintű tükörtermosztátok frissítéskor automatikusan a szoba fancoiljára kerülnek át."
            ],
            "changes_en": [
                "External/physical mirror thermostats are now bound per individual heating device inside each room (e.g., to a fancoil only, leaving residential split ACs without one).",
                "Eliminated cross-device override loops: a fancoil's mirror thermostat only mirrors that fancoil's own target and never overrides a same-room split AC (and vice versa).",
                "Rooms still unify same-room emitters for shared temperature/humidity sensors, heat-source handoff, and whole-room control via the Virtual Room Climate entity.",
                "Automatic migration: existing room-level wall thermostats are automatically migrated to the room's fancoil(s) on upgrade."
            ]
        },
        {
            "version": "1.6.2",
            "title_hu": "Külső termosztát újraindulás-védelem, gyerekzár és eszközönkénti hiszterézis",
            "title_en": "External Thermostat Restart Guard, Child Lock & Smart Per-Device Hysteresis",
            "changes_hu": [
                "Indulási türelmi ablak (alapból 120 mp) és visszacsatlakozás-védelem (60 mp): HA újraindítás vagy Zigbee/Wi-Fi megszakadás után a beragadt/régi termosztát-értékek többé nem hoznak létre hamis 120 perces felülbírálást.",
                "Visszapattanás-mentes külső termosztát-szinkron: csak a ténylegesen beolvasott állapothoz képesti valós elmozdulást tekinti kézi tekerésnek, 45 mp-es Zigbee nyugta-várakozással.",
                "Szobánkénti 'Csak kijelző (Gyerekzár)' opció a Helyiségek táblában, elfogadható kézi hőfok-sáv (alapból 17–26 °C) és automatikus régi override-törlés újraindításkor.",
                "Eszközönkénti aszimmetrikus hiszterézis (Bekapcs. / Kikapcs. ΔT) kizárólag ott, ahol szakmailag értelme van: külső szobahőmérővel rendelkező vizes hőleadóknál (radiátor, padlófűtés, fancoil), beépített generic_thermostat figyelmeztetéssel; inverteres split klímákon szándékosan tiltva (ott az Eltolás + Dinamikus kalibráció marad)."
            ],
            "changes_en": [
                "Startup grace window (default 120s) and reconnect guard (60s): stale thermostat values after HA restarts or Zigbee/Wi-Fi drops can no longer trigger false 120-min overrides.",
                "Bounce-back-proof wall thermostat sync: compares against actual observed device state with a 45s settle window so delayed Zigbee ACKs never self-trigger overrides.",
                "Per-room 'Display Only (Child Lock)' option, valid manual override temperature bounds (default 17–26 °C), and option to clear stale overrides on restart.",
                "Per-device asymmetric hysteresis (Turn-on / Turn-off ΔT) enabled ONLY where thermally meaningful: hydronic emitters (radiators, underfloor, fancoils) with a room thermometer, with built-in generic_thermostat double-hysteresis warnings; intentionally disabled on inverter split ACs (which use Offset + Dynamic Calibration)."
            ]
        },
        {
            "version": "1.6.1",
            "title_hu": "Klíma ki-be kapcsolgatás megszüntetése tartalék hőforrás hiányában",
            "title_en": "Fix: Never Turn Off Scheduled ACs Without an Alternative Heat Source",
            "changes_hu": [
                "Kritikus javítás: a vezérlő többé nem kapcsolja ki a naptár szerint bekapcsolt klímákat, ha nincs másik aktív/elérhető hőforrás (pl. hideg a puffer, nincs gáz vagy A2W).",
                "Részleges Direkt PV fokozatnál (pl. 3 klímából 2-re elég a napelem) hideg puffernél a maradék klíma is fűtésben marad, nem kapcsolgat ki-be felhősödéskor; meleg puffernél csak a PV-vel fedett helyiségek fancoilja szünetel, a többi a pufferről megy.",
                "Bivalens pont alatt (fagyban), más hőforrás hiányában a klímák folyamatosan fűtés módban maradnak a belső minimum hőfokon (sima inverteres moduláció), a 20,0–20,8 °C közötti ki-be kapcsolgatás helyett.",
                "Azonos helyiség felismerése szobahőmérő-egyezés alapján is (akkor is, ha nincs külön Helyiség felvéve).",
                "A2W PV puffer-tárolás közben sem kapcsolja le a helyiségeket fűtő klímákat."
            ],
            "changes_en": [
                "Critical fix: scheduled-ON ACs are no longer turned OFF when no alternative heat source (warm buffer + fancoil, A2W, or gas) is available to take over.",
                "Under partial Direct PV staging (e.g. 2 of 3 ACs covered), remaining ACs stay ON continuously when the buffer is cold instead of cycling with clouds; when the buffer is warm, only PV-covered rooms pause their fancoils while uncovered rooms keep heating from the buffer.",
                "Below the outdoor bivalent point with no other heat source, ACs stay continuously ON in heat mode at min(schedule, indoor_min_temp) for smooth inverter modulation instead of ON/OFF bang-bang cycling.",
                "Same-room fancoil/AC pairing now also matches via shared external room thermometer even without an explicit Room entry.",
                "Fixed A2W PV buffer pre-heating turning off scheduled ACs when hydronic emitters are not heating the rooms."
            ]
        },
        {
            "version": "1.6.0",
            "title_hu": "Napkollektor, A2W hőszivattyú, gázkazán, egyedi tartályok és nyári HVAC hűtés",
            "title_en": "Solar Thermal, A2W Heat Pump, Gas Boiler, Individual Tanks & Summer HVAC Cooling",
            "changes_hu": [
                "3 új moduláris alrendszer független hidraulikai pufferkapcsolattal (Közös fő puffer / Saját külön tartály külön hőmérővel / Közvetlen, puffer nélkül): Napkollektor, Levegő–víz (A2W) hőszivattyú és Gázközponti fűtés.",
                "Napkollektor: előremenő/visszatérő ΔT figyelés, opcionális differenciál-szivattyú vezérlés, saját tartály hőmérő támogatás és begyújtás-emlékeztető némítás aktív főpufferes szolár töltéskor.",
                "A2W hőszivattyú: saját climate vagy relé vezérlés, előremenő/visszatérő + leolvasztás-észlelés, saját tartály hőmérő, PV-felesleg puffer-hőtárolás és alsó bivalens pont.",
                "Gázkazán: támogatja a gyári/OpenTherm/ESP climate integrációt és a sima relé + csőhőmérős bekötést is (saját tartály hőmérővel vagy közvetlen üzemmel).",
                "Teljes nyári HVAC hűtési üzem (Központi Hűtés vezérlési mód + opcionális automatikus nyári hűtés): a 'Nyári hűtés engedélyezve' nélküli (radiátoros) fűtőköröket nyáron automatikusan elzárja!",
                "Állítható harmatponti kondenzáció-védelem központi A2W hűtéshez (szobai vagy belső páratartalom-mérő + állítható ΔT biztonsági tartalék) — a split klímák hűtését nem korlátozza.",
                "Virtuális szobatermosztátok bővítése Hűtés (cool) móddal és állítható enyhe/hideg fűtési forrás prioritással."
            ],
            "changes_en": [
                "3 new modular heat sources with independent per-source hydraulic coupling (Main Buffer / Own Separate Tank with dedicated thermometer / Direct without buffer): Solar Thermal, Air-to-Water (A2W) Heat Pump, and Gas Boiler.",
                "Solar Thermal: flow/return ΔT monitoring, optional differential pump control, dedicated tank thermometer support, and fire-reminder muting while charging the main buffer.",
                "A2W Heat Pump: climate or switch control, flow/return & defrost detection, dedicated tank thermometer, PV surplus buffer pre-heating, and lower bivalent point.",
                "Gas Boiler: supports both smart/OpenTherm/ESP climate integrations and simple relay + pipe thermometer setups (direct or buffered).",
                "Full Summer HVAC Cooling mode (dedicated Cooling control mode + optional automatic summer cooling): automatically isolates/closes non-cooling (radiator) circuits in summer.",
                "Configurable Dew-Point Condensation Guard for central A2W water cooling (room/indoor humidity sensor + adjustable ΔT safety margin) — split ACs remain unrestricted.",
                "Virtual room climates updated with full Cool mode support plus configurable mild/cold heating source priority."
            ]
        },
        {
            "version": "1.5.2",
            "title_hu": "Automatikus leolvasztás-védelem (PV klíma-átváltás alsó külső hőfok-határa)",
            "title_en": "Automatic Defrost Guard (Min Outdoor Temp for Solar AC Override)",
            "changes_hu": [
                "Ki/be kapcsolható külső hőmérséklet-határ a PV/akkus klíma-átváltáshoz (-5,0 °C, +1,0 °C hiszterézissel), hogy nagy hidegben maradjon a meleg puffer."
            ],
            "changes_en": [
                "Toggleable outdoor temperature limit (-5.0 °C, +1.0 °C hysteresis) so solar/battery keeps using a warm buffer in extreme cold."
            ]
        },
        {
            "version": "1.5.1",
            "title_hu": "Folyamatos puffer-trend és okosabb begyújtás-emlékeztető",
            "title_en": "Continuous Buffer Trend & Smarter Fire Reminder",
            "changes_hu": [
                "15 perces gördülő puffer-trend (Emelkedik / Stagnál / Hűl + °C/h), PV/akku alatti emlékeztető-némítás, éjszakai csendes idősáv és leégő tűz jelzés."
            ],
            "changes_en": [
                "Rolling 15-min buffer trend (Rising / Stagnating / Cooling + °C/h), solar/battery reminder muting, daytime window, and dying-fire detection."
            ]
        },
        {
            "version": "1.5.0",
            "title_hu": "Öntanuló órarend-rögzítő, WebUI javítás és verzió-infó",
            "title_en": "Schedule Learner, WebUI Input Fix & Release Info",
            "changes_hu": [
                "Öntanuló órarend-rögzítő (1 nap – 4 hét vagy 24 órás sablon), WebUI visszaugrási hiba javítása, kattintható verziógomb és Dry-Run gyorskapcsoló."
            ],
            "changes_en": [
                "Background Schedule Learner (1 day – 4 weeks or 24h template), WebUI input reset fix, clickable version button, and quick Dry-Run toggle."
            ]
        }
    ]
}
