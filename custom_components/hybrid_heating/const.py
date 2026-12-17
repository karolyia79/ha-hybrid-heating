"""Constants for Hybrid Heating Controller."""

DOMAIN = "hybrid_heating"
VERSION = "1.2.3"
PANEL_URL_PATH = "hybrid-heating"
STATIC_URL_PATH = "/hybrid_heating_static"

PLATFORMS = ["switch", "binary_sensor", "sensor", "select"]

# Core entities
CONF_BUFFER_TEMP = "buffer_temp_sensor"
CONF_RETURN_TEMP = "return_temp_sensor"
CONF_INDOOR_TEMP = "indoor_temp_sensor"
CONF_OUTDOOR_TEMP = "outdoor_temp_sensor"
CONF_PUMP_SWITCH = "pump_switch"
CONF_FANCOILS = "fancoil_climates"
CONF_ACS = "ac_climates"
CONF_PV_POWER = "pv_power_sensor"
CONF_LOAD_POWER = "load_power_sensor"
CONF_BATTERY_SOC = "battery_soc_sensor"
CONF_PRESENCE_ENTITY = "presence_entity"

# Buffer & Fancoil thresholds
CONF_BUFFER_MIN = "buffer_min_temp"
CONF_BUFFER_MAX_SAFETY = "buffer_max_safety_temp"
CONF_RETURN_MIN = "return_min_temp"

# PV & Battery thresholds
CONF_PV_COVERAGE_PCT = "pv_coverage_percent"
CONF_AC_UNIT_WATTS = "ac_unit_watts"
CONF_PV_START_DELAY = "pv_start_delay_sec"
CONF_PV_STOP_DELAY = "pv_stop_delay_sec"
CONF_AC_STAGGER_SEC = "ac_stagger_sec"
CONF_SOC_START = "soc_start_percent"
CONF_SOC_STOP = "soc_stop_percent"
CONF_SOLAR_PAUSES_FANCOIL = "solar_pauses_fancoil"

# Bivalent, Fallback & Auto-Away
CONF_OUTDOOR_BIVALENT = "outdoor_bivalent_temp"
CONF_INDOOR_MIN_TEMP = "indoor_min_temp"
CONF_AWAY_START_HOUR = "away_start_hour"
CONF_AWAY_BUFFER_DELTA = "away_buffer_delta_t"
CONF_AC_AWAY_TARGET = "ac_away_target_temp"
CONF_AWAY_ONLY_BELOW_BIVALENT = "away_only_below_bivalent"

# Safety, Frost, Compressor, Summer, Anti-seize, Window
CONF_FROST_TEMP = "frost_protection_temp"
CONF_AC_MIN_RUN_MIN = "ac_min_run_minutes"
CONF_AC_MIN_OFF_MIN = "ac_min_off_minutes"
CONF_SUMMER_CUTOFF = "summer_outdoor_cutoff"
CONF_PUMP_ANTISEIZE = "pump_antiseize_enabled"
CONF_WINDOW_DELAY_SEC = "window_open_delay_sec"

# Recorder / Diagnostics toggle
CONF_ENABLE_DIAGNOSTICS = "enable_diagnostics"

# Defaults
DEFAULT_BUFFER_MIN = 40.0
DEFAULT_BUFFER_MAX_SAFETY = 80.0
DEFAULT_RETURN_MIN = 30.0
DEFAULT_PV_COVERAGE_PCT = 100.0
DEFAULT_AC_UNIT_WATTS = 700.0
DEFAULT_PV_START_DELAY = 180
DEFAULT_PV_STOP_DELAY = 300
DEFAULT_AC_STAGGER_SEC = 7
DEFAULT_SOC_START = 35.0
DEFAULT_SOC_STOP = 30.0
DEFAULT_OUTDOOR_BIVALENT = 0.0
DEFAULT_INDOOR_MIN_TEMP = 20.0
DEFAULT_AWAY_START_HOUR = 17
DEFAULT_AWAY_BUFFER_DELTA = 2.0
DEFAULT_AC_AWAY_TARGET = 17.0
DEFAULT_FROST_TEMP = 16.0
DEFAULT_AC_MIN_RUN_MIN = 15
DEFAULT_AC_MIN_OFF_MIN = 10
DEFAULT_SUMMER_CUTOFF = 18.0
DEFAULT_WINDOW_DELAY_SEC = 10

# Modes (canonical translation keys)
MODE_PAUSED = "paused"
MODE_SUMMER_STANDBY = "summer_standby"
MODE_SENSOR_FAULT = "sensor_fault"
MODE_BUFFER_OVERHEAT = "buffer_overheat_cooling"
MODE_PURE_PV = "pure_pv_heating"
MODE_BATTERY = "battery_heating"
MODE_FANCOIL = "fancoil_heating"
MODE_AWAY_ECO = "away_eco_heating"
MODE_BIVALENT_COMFORT = "bivalent_comfort_heating"
MODE_MIN_TEMP_FALLBACK = "min_temp_fallback_heating"
MODE_FROST_ONLY = "frost_protection_only"
MODE_STANDBY = "standby"

CONTROL_MODE_AUTO = "automatic"
CONTROL_MODE_COMFORT = "comfort"
CONTROL_MODE_PAUSED = "paused"
CONTROL_MODES = [CONTROL_MODE_AUTO, CONTROL_MODE_COMFORT, CONTROL_MODE_PAUSED]

SEASON_WINTER = "winter"
SEASON_SUMMER = "summer"
SEASONS = [SEASON_WINTER, SEASON_SUMMER]

ALL_MODES = [
    MODE_PAUSED,
    MODE_SUMMER_STANDBY,
    MODE_SENSOR_FAULT,
    MODE_BUFFER_OVERHEAT,
    MODE_PURE_PV,
    MODE_BATTERY,
    MODE_FANCOIL,
    MODE_AWAY_ECO,
    MODE_BIVALENT_COMFORT,
    MODE_MIN_TEMP_FALLBACK,
    MODE_FROST_ONLY,
    MODE_STANDBY,
]

# Cooling / non-heating modes that must never be interrupted
COOLING_MODES = frozenset({"cool", "dry", "fan_only"})

# Sidebar titles by language
SIDEBAR_TITLES = {
    "hu": "Hibrid Fűtés",
    "en": "Hybrid Heating",
}

# Storage
DEFAULT_WEATHER_FALLBACK = "weather.forecast_home"

STORAGE_VERSION = 1
