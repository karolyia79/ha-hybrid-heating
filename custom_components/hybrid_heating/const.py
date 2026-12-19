"""Constants for Hybrid Heating Controller."""

DOMAIN = "hybrid_heating"
VERSION = "1.5.2"
PANEL_URL_PATH = "hybrid-heating"
STATIC_URL_PATH = "/hybrid_heating_static"

PLATFORMS = ["switch", "binary_sensor", "sensor", "select", "climate"]

# Modular subsystem flags (nothing is mandatory)
CONF_HAS_BUFFER = "has_buffer"
CONF_HAS_FANCOILS = "has_fancoils"
CONF_HAS_ACS = "has_acs"
CONF_HAS_PV = "has_pv"
CONF_HAS_BATTERY = "has_battery"

# Core entities (all optional depending on selected subsystems)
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
    MODE_BOOST,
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

# Events & Storage
EVENT_FIRE_REMINDER = "hybrid_heating_fire_reminder"
DEFAULT_WEATHER_FALLBACK = "weather.forecast_home"
STORAGE_VERSION = 1


def infer_subsystems(cfg: dict) -> dict[str, bool]:
    """Infer active subsystem flags with backward compatibility for v1.2.x configs."""
    return {
        CONF_HAS_BUFFER: bool(cfg.get(CONF_HAS_BUFFER, bool(cfg.get(CONF_BUFFER_TEMP)))),
        CONF_HAS_FANCOILS: bool(cfg.get(CONF_HAS_FANCOILS, bool(cfg.get(CONF_FANCOILS)))),
        CONF_HAS_ACS: bool(cfg.get(CONF_HAS_ACS, bool(cfg.get(CONF_ACS)))),
        CONF_HAS_PV: bool(cfg.get(CONF_HAS_PV, bool(cfg.get(CONF_PV_POWER)))),
        CONF_HAS_BATTERY: bool(cfg.get(CONF_HAS_BATTERY, bool(cfg.get(CONF_BATTERY_SOC)))),
    }


RELEASE_INFO = {
    "version": VERSION,
    "repo_url": "https://github.com/karolyia79/ha-hybrid-heating",
    "releases_url": "https://github.com/karolyia79/ha-hybrid-heating/releases",
    "entries": [
        {
            "version": "1.5.2",
            "title_hu": "Automatikus leolvasztás-védelem (PV klíma-átváltás alsó külső hőfok-határa)",
            "title_en": "Automatic Defrost Guard (Min Outdoor Temp for Solar AC Override)",
            "changes_hu": [
                "Új, ki/be kapcsolható külső hőmérséklet-határ a PV/akkus klíma-átváltáshoz (alapból BE, -5,0 °C, +1,0 °C hiszterézissel).",
                "Extrém hidegben, ha van meleg tartalék a pufferben, nem erőlteti a klíma-átváltást (elkerülve a leolvasztási fogyasztási csúcsokat), a napenergia pedig közben az akkut tölti; hideg puffernél továbbra is átadja a klímáknak.",
                "Magyarázó szövegek a telepítőben és a Beállítások fülön, valamint élő Leolvasztás-védelem jelvény az Élő állapot fülön."
            ],
            "changes_en": [
                "New toggleable minimum outdoor temperature cutoff for solar/battery AC buffer override (default ON, -5.0 °C, +1.0 °C hysteresis).",
                "In severe cold with a warm buffer, keeps heating from the buffer to avoid AC defrost power spikes while solar charges the battery; still allows solar ACs when the buffer is cold.",
                "Added helper explanations in both the setup wizard and Settings tab, plus a live Defrost Guard badge on Live Status."
            ]
        },
        {
            "version": "1.5.1",
            "title_hu": "Folyamatos puffer-trend és okosabb begyújtás-emlékeztető",
            "title_en": "Continuous Buffer Trend & Smarter Fire Reminder",
            "changes_hu": [
                "Valós idejű, folyamatos puffer hőmérséklet-trend (Emelkedik / Stagnál / Hűl + °C/óra) az Élő állapot fülön — akkor is méri, amikor mennek a fancoilok.",
                "Begyújtás-emlékeztető némítása Direkt PV és akkus klímafűtés alatt (csak akkor jelez, ha elfogy a napenergia és a kazán jönne).",
                "Éjszakai csendes idősáv a begyújtás-emlékeztetőhöz (alapból 07:00–22:00 között riaszt).",
                "Leégő tűz figyelés enyhe időben is: ha a puffer 55+ °C-ról hűl vissza a küszöb alá, bivalens pont felett is szól, hogy ne aludjon ki a parázs.",
                "Tiszta prioritáskezelés, ha a 'PV/akku szüneteltesse a fancoilokat' opció ki van kapcsolva (előbb kifogyasztja a puffert)."
            ],
            "changes_en": [
                "Continuous real-time buffer thermal trend (Rising / Stagnating / Cooling + °C/h) on the Live Status tab — tracked even while fancoils are running.",
                "Mutes fire-lighting reminder during Direct PV and battery AC heating so it only alerts once solar energy ends.",
                "Configurable active hours / night quiet window for the fire reminder (default 07:00–22:00).",
                "Dying-fire detection even in mild weather: alerts if a recently heated buffer cools back below threshold so embers don't go out.",
                "Clean buffer-first priority when 'Pause fancoils during solar AC heating' is turned OFF."
            ]
        },
        {
            "version": "1.5.0",
            "title_hu": "Öntanuló órarend-rögzítő, WebUI javítás és verzió-infó",
            "title_en": "Schedule Learner, WebUI Input Fix & Release Info",
            "changes_hu": [
                "Öntanuló órarend-rögzítő: háttérben figyeli az összes termosztátot 1 naptól akár 4 hétig (vagy egyedi 24 órás sablonhoz), majd előnézettel alkalmazható a naptárra vagy új sablonként.",
                "Kritikus WebUI javítás: megszűnt a háttérfrissítés miatti visszaugrás minden fülön (idősávok, dátumok, mezők szerkesztése közben).",
                "Aktuális verzió gomb a felső sávban kattintható kiadási információkkal.",
                "Gyors Dry-Run (száraz teszt) ki/be kapcsoló közvetlenül a Működés és entitások fülön is.",
                "Általánosított külső/tükör termosztát kezelés (Zigbee, Wi-Fi, ESPHome, generic — szobánként 0, 1 vagy több külső termosztát is megadható).",
                "Frissített, verziószám-mentes README."
            ],
            "changes_en": [
                "Self-learning Schedule Recorder: observes all registered thermostats in the background from 1 day up to 4 weeks (or a 24h custom template), with preview and one-click apply.",
                "Critical WebUI fix: eliminated background-polling input resets across all tabs while editing times, dates, and fields.",
                "Clickable running version button in the top bar opening release notes.",
                "Direct Dry-Run quick toggle right on the About & Entities tab.",
                "Hardware-agnostic external/mirror thermostat naming and sync (works with Zigbee, Wi-Fi, ESPHome, generic, or none).",
                "Cleaned-up, version-agnostic README."
            ]
        },
        {
            "version": "1.4.1",
            "title_hu": "Felhasználóbarát telepítővarázsló",
            "title_en": "User-Friendly Setup Wizard",
            "changes_hu": [
                "Mezőnkénti magyar/angol magyarázó szövegek minden telepítési lépéshez és gyorsítótár-biztos lépésazonosítók."
            ],
            "changes_en": [
                "Per-field helper descriptions across all 3 setup steps and cache-safe step IDs."
            ]
        },
        {
            "version": "1.4.0",
            "title_hu": "Helyiségek, virtuális szobatermosztátok és kényelmi funkciók",
            "title_en": "Rooms, Virtual Room Climates & Comfort Features",
            "changes_hu": [
                "Helyiségszintű 120 perces felülbírálás hőforrás-átadással, virtuális szobatermosztátok, régi automatizációk átvétele, kikapcsolási pillanatkép-ablak, eltolás és dinamikus klíma-kalibráció, éjszakai ventilátor-profil, Boost, begyújtás-emlékeztető, Dry-Run és élő döntésnapló."
            ],
            "changes_en": [
                "120-minute room-level override with seamless heat-source handoff, virtual room climate entities, legacy automation takeover, shutdown snapshot modal, temperature offsets & dynamic AC calibration, night fan profile, Boost, fire reminder, Dry-Run, and live decision log."
            ]
        }
    ]
}
