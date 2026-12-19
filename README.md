# Hybrid Heating Controller (HACS Integration)

> [!WARNING]
> **FEJLESZTÉS ALATT! / UNDER ACTIVE DEVELOPMENT!**
>
> **HU:** Ez az integráció aktív fejlesztés és tesztelés alatt áll — **használata kizárólag saját felelősségre történhet!** A szoftver fizikai fűtési eszközöket (fűtőköri szivattyú, szelepek, fancoilok, split klímák, vegyestüzelésű kazánhoz kapcsolt puffertartály) vezérel. Semmilyen garanciát nem vállalok a működésére vagy az esetleges anyagi, gépészeti, fagyási vagy túlmelegedési károkra. Mindig gondoskodj független hardveres biztonsági védelmekről (pl. kazán termikus elfolyószelep, szünetmentes szivattyútáp, független termosztát)!
>
> **EN:** This integration is under active development and testing — **use strictly at your own risk!** It controls physical heating equipment (circulation pump, circuit valves, fancoils, split ACs, solid-fuel buffer tank). Provided "AS IS" without warranty or liability of any kind. Always rely on independent hardware safety protections for solid-fuel heating systems.

---

Multilanguage, modular Home Assistant custom integration for automating hybrid heating systems combining any subset of: **solid-fuel boiler + buffer tank + multiple electrically controlled heating circuits + fancoils + split ACs / heat pumps + external/mirror thermostats + solar PV & battery storage**.

## Key Features

* **Modular Setup & Live Sidebar Settings:**
  * Nothing is mandatory — select only the subsystems you actually have (Buffer/Boiler, Fancoils/Circuits, Split ACs, Solar PV, Battery). Works cleanly without PV, without battery, or without a buffer tank.
  * Every subsystem toggle, entity assignment, and threshold can be adjusted live from the **Settings / Beállítások** tab in the sidebar panel.
* **Rooms / Zones, External Thermostats & Virtual Room Climates:**
  * Group multiple heat sources in the same room (e.g. fancoil + split AC + heat pump) and optionally attach any external, wall-mounted, or mirrored `climate` entities (Zigbee, Wi-Fi, ESPHome, `generic_thermostat`, etc.).
  * Adjusting **any** thermostat in a room triggers a configurable **120-minute room-level override** that steers only the currently active heat source — and seamlessly hands off if the system switches heat sources mid-override.
  * Keeps external/mirror thermostat displays synced without feedback loops, and creates one unified Home Assistant `climate` entity per room (dashboard & voice assistant ready).
* **Independent Per-Device 1–4 Week Schedules & Seasonal Profiles:**
  * Every fancoil and AC retains its own independent 7-day, 1–4 week rotation schedule (with separate Winter and Summer profiles, special days, yearly holidays, vacation return hour, custom 24h templates, and JSON backup/restore) for maximum energy savings.
* **Self-Learning Schedule Recorder:**
  * Passively observes all registered thermostats in the background (even while Automation is paused) for a selectable duration from **1 day up to 4 weeks** (or 1 day for a custom 24-hour template), builds a standardized hourly preview, and lets you apply or merge it into your schedule with one click.
* **Legacy Automation Takeover & Shutdown Snapshot:**
  * Optionally pauses existing Home Assistant automations (such as thermostat mirrors) while running and restores them on pause.
  * Saves a persistent pre-start snapshot; pausing from the sidebar opens a dialog to **Restore Pre-Start Snapshot** (with cold-buffer pump safety protection), **Pause Only**, or **Turn All Heating OFF**.
* **Energy & Hydronic Automation:**
  * Buffer minimum & overheat heat dump (`80 °C`), return water override (`30 °C`), optional circulation pump auto-shutoff, weekly pump anti-seize, and multiple electrically controlled heating circuits (`switch`, `valve`, `cover`, `number`, `climate`).
  * Percentage-based Direct PV heating with priority-ordered staged AC startup, stagger delay, and cloud filtering; optional extreme-cold defrost guard (keeps warm buffer below a configurable outdoor threshold so solar charges the battery instead of triggering AC defrost spikes); battery discharge heating (`35% → 30%`); outdoor bivalent point (with automatic `weather.forecast_home` fallback) and `17:00+` Auto-Away.
* **Comfort, Calibration & Safety:**
  * Hard minimum `16 °C` per-room frost protection via external room thermometers, multi-sensor window/door ventilation pause with separate opening and closing delays, per-device static offsets (`±5 °C`) + optional dynamic AC calibration, quiet/night AC fan profile, quick Boost mode, and cold-buffer fire-lighting reminder.
* **Dry-Run Mode, Live Decision Log & Recorder-Friendly Architecture:**
  * Toggle **Dry-Run (Test Mode)** directly from the panel to simulate decisions without sending real commands, inspect the Recorder-free 50-event RAM decision log, and check running version / release notes directly from the top bar.
* **Multilanguage (HU / EN):**
  * Native Home Assistant translations (`strings.json`, `translations/en.json`, `translations/hu.json`) plus dictionary-based panel locales (`frontend/locales/en.json`, `hu.json`).

## Installation via HACS

1. Open **HACS → (⋮) → Custom repositories**, add `https://github.com/karolyia79/ha-hybrid-heating` as **Integration**, and download it.
2. Restart Home Assistant.
3. Go to **Settings → Devices & Services → Add Integration → Hybrid Heating Controller** and walk through the 3-step modular wizard.
4. Hard-refresh your browser (**Ctrl + F5**) and open **Hybrid Heating** / **Hibrid Fűtés** from the sidebar to configure rooms, external thermostats, heating circuits, weekly schedules, and live settings.

## License / Licenc

Copyright (c) 2026 **Károlyi András**

This project is licensed under the **PolyForm Noncommercial License 1.0.0** (`PolyForm-Noncommercial-1.0.0`) — see the [LICENSE](LICENSE) file for full terms.

* **Engedélyezett:** Szabadon használható, módosítható és megosztható **kizárólag nem kereskedelmi, otthoni / hobbi célokra**.
* **Tiltott:** **Bármiféle kereskedelmi felhasználás szigorúan tilos** (továbbértékesítés, fizetős okosotthon-telepítésbe való beépítés, üzleti szolgáltatásként nyújtás stb.).
* **Felelősségkizárás:** A szoftver „ahogy van” (*AS IS*) alapon, mindenféle garancia és felelősségvállalás nélkül kerül átadásra.
