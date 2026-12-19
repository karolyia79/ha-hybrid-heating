# Hybrid Heating Controller (HACS Integration)

> [!WARNING]
> **FEJLESZTÉS ALATT! / UNDER ACTIVE DEVELOPMENT!**
>
> **HU:** Ez az integráció aktív fejlesztés és tesztelés alatt áll — **használata kizárólag saját felelősségre történhet!** A szoftver fizikai fűtési eszközöket (fűtőköri szivattyú, szelepek, fancoilok, split klímák, vegyestüzelésű kazánhoz kapcsolt puffertartály) vezérel. Semmilyen garanciát nem vállalok a működésére vagy az esetleges anyagi, gépészeti, fagyási vagy túlmelegedési károkra. Mindig gondoskodj független hardveres biztonsági védelmekről (pl. kazán termikus elfolyószelep, szünetmentes szivattyútáp, független termosztát)!
>
> **EN:** This integration is under active development and testing — **use strictly at your own risk!** It controls physical heating equipment (circulation pump, circuit valves, fancoils, split ACs, solid-fuel buffer tank). Provided "AS IS" without warranty or liability of any kind. Always rely on independent hardware safety protections for solid-fuel heating systems.

---

Multilanguage, modular Home Assistant custom integration for automating hybrid heating systems combining any subset of: **solid-fuel boiler + buffer tank + multiple electrically controlled heating circuits + fancoils + split ACs + PV solar & battery**.

## Key Features (v1.3.0)

* **Modular Setup Wizard (Nothing Mandatory):** Choose at installation which subsystems exist in your home (Buffer/Boiler, Fancoils/Hydronic circuits, Split ACs, Solar PV, Battery). Only relevant entities and options are shown — works cleanly without PV, without battery, or without a buffer tank.
* **Live Settings Tab in Sidebar WebUI:** Every subsystem toggle, entity mapping, and parameter can be edited directly from the **Settings / Beállítások** tab in the sidebar panel, without leaving the UI.
* **2-Hour Manual Thermostat Override (Configurable):** Manual changes on any thermostat (fancoil or AC) are automatically detected, persisted across HA restarts, and held for 2 hours (configurable, 0–480 min) without reverting to the schedule. Safety protections (frost, overheat, window open) remain active; overrides can be cleared individually or globally from the Live Status tab.
* **Optional Heating Pump Shutoff:** Automatic shutoff of the circulation pump is opt-in (`pump_auto_shutoff`, default `OFF`) so the integration never fights external boiler/thermostat pump controls unless explicitly enabled.
* **Multiple Heating Circuits (Per-Circuit Electric Control):** Define multiple hydronic heating circuits controlled by `switch`, `valve`, `cover`, `input_boolean`, `number`, `input_number`, or `climate` entities, with optional per-circuit return temperature sensors, per-circuit auto-shutoff, and assigned fancoil groups.
* **Ventilation / Window Automation (Open + Close Delays):** Supports multiple window/door sensors per device with **both** a configurable opening delay (before pausing heating) and a configurable closing delay (before resuming heating).
* **Buffer, PV, Battery & Auto-Away Logic:** Buffer minimum + overheat dump (`80 °C`), return water override (`30 °C`), percentage PV coverage with staged AC startup, battery discharge heating (`35% → 30%`), outdoor bivalent point (with automatic `weather.forecast_home` fallback), and `17:00+` Auto-Away.
* **Seasonal 1–4 Week Rotation Calendar:** Independent Winter and Summer profiles, 7 individual days, per-hour ON/OFF + uncapped target temperatures, special days, custom 24h templates, and JSON backup export/import.
* **Multilanguage (HU / EN):** Native HA `strings.json` & `translations/` (`en`, `hu`) plus dictionary-based frontend locales (`frontend/locales/en.json`, `hu.json`).

## Installation via HACS

1. Upload the repository contents to GitHub (`hacs.json` and `custom_components/hybrid_heating/` at repo root).
2. In Home Assistant: **HACS → (⋮) → Custom repositories** → add your repo URL as **Integration** → install and restart Home Assistant.
3. Go to **Settings → Devices & Services → Add Integration → Hybrid Heating Controller**.
4. Open the **Hybrid Heating** / **Hibrid Fűtés** sidebar panel to configure devices, heating circuits, weekly schedules, and live settings.

## License / Licenc

Copyright (c) 2026 **Károlyi András**

This project is licensed under the **PolyForm Noncommercial License 1.0.0** (`PolyForm-Noncommercial-1.0.0`) — see the [LICENSE](LICENSE) file for full terms.

* **Engedélyezett:** Szabadon használható, módosítható és megosztható **kizárólag nem kereskedelmi, otthoni / hobbi célokra**.
* **Tiltott:** **Bármiféle kereskedelmi felhasználás szigorúan tilos** (továbbértékesítés, fizetős okosotthon-telepítésbe való beépítés, üzleti szolgáltatásként nyújtás stb.).
* **Felelősségkizárás:** A szoftver „ahogy van” (*AS IS*) alapon, mindenféle garancia és felelősségvállalás nélkül kerül átadásra.
