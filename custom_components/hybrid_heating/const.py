"""Constants for Hybrid Heating Controller."""

DOMAIN = "hybrid_heating"
VERSION = "1.6.0"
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
CONF_PV_POWER = "pv_power_sensor"
CONF_LOAD_POWER = "load_power_sensor"
CONF_BATTERY_SOC = "battery_soc_sensor"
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
CONF_WINDOW_DELAY_SEC = "window_open_delay_sec"
CONF_WINDOW_CLOSE_DELAY_SEC = "window_close_delay_sec"
CONF_MANUAL_OVERRIDE_MIN = "manual_override_minutes"

# Comfort & Calibration: Dynamic AC calibration, Night fan, Boost, Fire reminder
CONF_DYNAMIC_AC_CALIBRATION = "dynamic_ac_calibration"
CONF_NIGHT_FAN_ENABLED = "night_fan_enabled"
CONF_NIGHT_FAN_START_HOUR = "night_fan_start_hour"
CONF_NIGHT_FAN_END_HOUR = "night_fan_end_hour"
CONF_NIGHT_FAN_MODE = "night_fan_mode"
CONF_DAY_FAN_MODE = "day_fan_mode"
CONF_BOOST_MINUTES = "boost_minutes"
CONF_BOOST_DELTA_TEMP = "boost_delta_temp"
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
DEFAULT_PV_COVERAGE_PCT = 100.0
DEFAULT_AC_UNIT_WATTS = 700.0
DEFAULT_PV_START_DELAY = 180
DEFAULT_PV_STOP_DELAY = 300
DEFAULT_AC_STAGGER_SEC = 7
DEFAULT_SOC_START = 35.0
DEFAULT_SOC_STOP = 30.0
DEFAULT_SOLAR_PAUSE_MIN_OUTDOOR_ENABLED = True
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
DEFAULT_NIGHT_FAN_START_HOUR = 21
DEFAULT_NIGHT_FAN_END_HOUR = 7
DEFAULT_NIGHT_FAN_MODE = "quiet"
DEFAULT_DAY_FAN_MODE = "auto"
DEFAULT_BOOST_MINUTES = 60
DEFAULT_BOOST_DELTA_TEMP = 2.0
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
    }


RELEASE_INFO = {
    "version": VERSION,
    "repo_url": "https://github.com/karolyia79/ha-hybrid-heating",
    "releases_url": "https://github.com/karolyia79/ha-hybrid-heating/releases",
    "entries": [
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
