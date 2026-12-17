# Hybrid Heating Controller (HACS Integration)

> [!WARNING]
> **FEJLESZTÉS ALATT! / UNDER ACTIVE DEVELOPMENT!**
>
> **HU:** Ez az integráció aktív fejlesztés és tesztelés alatt áll — **használata kizárólag saját felelősségre történhet!** A szoftver fizikai fűtési eszközöket (fűtőköri szivattyú, fancoilok, split klímák, vegyestüzelésű kazánhoz kapcsolt puffertartály) vezérel. Semmilyen garanciát nem vállalok a működésére vagy az esetleges anyagi, gépészeti, fagyási vagy túlmelegedési károkra. Mindig gondoskodj független hardveres biztonsági védelmekről (pl. kazán termikus elfolyószelep, szünetmentes szivattyútáp, független termosztát)!
>
> **EN:** This integration is under active development and testing — **use strictly at your own risk!** It controls physical heating equipment (circulation pump, fancoils, split ACs, solid-fuel buffer tank). Provided "AS IS" without warranty or liability of any kind. Always rely on independent hardware safety protections for solid-fuel heating systems.

---

Multilanguage Home Assistant custom integration for automating hybrid heating systems combining a **solid-fuel boiler + buffer tank + fancoils + split ACs + PV solar & battery**.

## Multilanguage Architecture (Home Assistant Compatible)

* **Backend & Entities (HA Native):**
  * `custom_components/hybrid_heating/strings.json` — canonical English source
  * `custom_components/hybrid_heating/translations/en.json` — English
  * `custom_components/hybrid_heating/translations/hu.json` — Hungarian (Magyar)
  * Native selectors provide automatic/comfort/paused control and the active winter/summer schedule.
  * A schedule-template selector can hold a selected custom template active until normal scheduling is explicitly restored.
  * The operating-mode and heating-system summary sensors are always available; optional diagnostic entities remain controlled by the diagnostics setting.
  * Entities use `_attr_has_entity_name = True` and `_attr_translation_key`, including translated enum states.
* **Sidebar Panel UI (Dictionary-Based):**
  * `custom_components/hybrid_heating/frontend/locales/en.json` — English UI dictionary
  * `custom_components/hybrid_heating/frontend/locales/hu.json` — Hungarian UI dictionary
  * The panel automatically follows the active Home Assistant user profile language (`hass.locale.language` / `hass.language`) and falls back to `en.json` if a language file is not present.
* **Adding a New Language (e.g. German `de`):**
  1. Copy `translations/en.json` to `translations/de.json` and translate the values.
  2. Copy `frontend/locales/en.json` to `frontend/locales/de.json` and translate the values.
  3. Optionally add `"de"` to `SIDEBAR_TITLES` in `const.py`.

## Key Features

* **Buffer & Fancoil Logic:** Pump cutoff below buffer minimum (`40 °C`, `+1.5 °C` hysteresis), return water override (`30 °C`), manual in-slot adjustment respect, and emergency overheat heat dump (`80 °C`, `4 °C` hysteresis).
* **Percentage PV Coverage & Staged ACs:** Configurable PV coverage (`%`) against expected load; staged priority-ordered AC startup with stagger delay and cloud filter timers. Direct PV ignores battery SOC (runs even at `20%`).
* **Battery Discharge Heating (`35% → 30%`):** Continues AC heating from battery after PV drops while allowing the wood boiler to charge the buffer tank.
* **Bivalent & Minimum Fallback Heating:** When no fire is burning, ACs take over regardless of SOC (`20%` included) — comfort schedule above the outdoor bivalent point, indoor minimum fallback (`20 °C`) below it.
* **Auto-Away (17:00+ buffer ΔT + optional presence):** Steps active ACs down to eco temp when no fire was lit; clears automatically on firing or manual override.
* **Per-Room Frost Protection (hard min `16 °C`):** Uses external room temperature sensors per device and overrides all other schedules/states.
* **1–4 Week Rotation Calendar Panel:** 7 individual days, per-hour ON/OFF + uncapped target temperature, per-device enable toggle, quick-fill/copy tools, special days (yearly holidays, vacation with return hour, custom 24h templates). Export and import a JSON backup of both seasonal schedules, templates, special days, and device settings; imported data is applied after Save & Apply.
* **Seasonal Schedules:** Independently saved winter and summer cycles, templates, and special days, selected from Home Assistant or the panel.
* **Window/Door Protection:** Multiple sensors per device; any open sensor pauses the device after a configurable 0–60 second delay.
* **Mode Insight & Statistics:** The system summary explains the active mode and exposes key live values; cumulative PV/battery heating time and estimated energy sensors are recorded. Energy is estimated from configured per-AC wattage, not a meter reading.
* **Protections:** Compressor short-cycle guard, summer/`cool` mode protection, weekly pump anti-seize, optional window-open pause, restart-safe runtime state persistence, sensor fault fail-safe.
* **Recorder-Friendly:** By default, only Auto-Away state is recorded; live view runs over WebSocket with zero DB overhead. Full diagnostic entities can be toggled on/off in Options.

## Installation via HACS

1. Upload the repository contents to GitHub (`hacs.json` and `custom_components/hybrid_heating/` at repo root).
2. In Home Assistant: **HACS → (⋮) → Custom repositories** → add your repo URL as **Integration** → install and restart Home Assistant.
3. Go to **Settings → Devices & Services → Add Integration → Hybrid Heating Controller**.
4. Open the **Hybrid Heating** / **Hibrid Fűtés** sidebar panel to map room thermometers, window sensors, AC PV priorities, and weekly schedules.
5. Disable any previous buffer/fancoil YAML automations so they do not conflict with the integration.

## License / Licenc

Copyright (c) 2026 **Károlyi András**

This project is licensed under the **PolyForm Noncommercial License 1.0.0** (`PolyForm-Noncommercial-1.0.0`) — see the [LICENSE](LICENSE) file for full terms.

* **Engedélyezett:** Szabadon használható, módosítható és megosztható **kizárólag nem kereskedelmi, otthoni / hobbi célokra**.
* **Tiltott:** **Bármiféle kereskedelmi felhasználás szigorúan tilos** (továbbértékesítés, fizetős okosotthon-telepítésbe való beépítés, üzleti szolgáltatásként nyújtás stb.).
* **Felelősségkizárás:** A szoftver „ahogy van” (*AS IS*) alapon, mindenféle garancia és felelősségvállalás nélkül kerül átadásra.
