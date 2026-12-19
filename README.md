# Hybrid Heating Controller (HACS Integration)

> [!WARNING]
> **FEJLESZTÉS ALATT! / UNDER ACTIVE DEVELOPMENT!**
>
> **HU:** Ez az integráció aktív fejlesztés és tesztelés alatt áll — **használata kizárólag saját felelősségre történhet!** A szoftver fizikai fűtési eszközöket (fűtőköri szivattyú, szelepek, fancoilok, split klímák, vegyestüzelésű kazánhoz kapcsolt puffertartály) vezérel. Semmilyen garanciát nem vállalok a működésére vagy az esetleges anyagi, gépészeti, fagyási vagy túlmelegedési károkra. Mindig gondoskodj független hardveres biztonsági védelmekről (pl. kazán termikus elfolyószelep, szünetmentes szivattyútáp, független termosztát)!
>
> **EN:** This integration is under active development and testing — **use strictly at your own risk!** It controls physical heating equipment (circulation pump, circuit valves, fancoils, split ACs, solid-fuel buffer tank). Provided "AS IS" without warranty or liability of any kind. Always rely on independent hardware safety protections for solid-fuel heating systems.

---

Multilanguage, modular Home Assistant custom integration for automating hybrid heating systems combining any subset of: **solid-fuel boiler + buffer tank + multiple electrically controlled heating circuits + fancoils + split ACs + physical Zigbee/wall thermostats + PV solar & battery**.

## Key Features (v1.4.0)

* **Rooms / Zones, Physical Wall Thermostats & Virtual Room Climates:**
  * Group multiple heat sources in the same space (fancoil + AC + heat pump) and bind physical Zigbee or logical wall thermostats.
  * Adjusting **any** thermostat in the room triggers a **120-minute room-level override** that only drives the currently active heat source — and seamlessly hands off if the system switches heat sources mid-override.
  * Keeps physical wall thermostat displays synced without feedback loops.
  * Automatically creates a unified Home Assistant `climate` entity per room (dashboard & Google Home ready).
  * **Per-device independent schedules are 100% preserved** so each device can still run its own energy-optimized temperature profile.
* **Legacy Automation Takeover & Shutdown Snapshot Modal:**
  * Select existing HA `automation.*` entities (e.g. ZB thermostat mirrors) to pause automatically while Hybrid Heating runs, and restore when paused.
  * Captures a persistent pre-start snapshot of all devices; turning off Automation from the sidebar opens a modal to **Restore Pre-Start Snapshot** (with cold-buffer pump safety guard), **Pause Only**, or **Turn All Heating OFF**.
* **Per-Device Temperature Offset & Dynamic AC Calibration:** Static `±5 °C` offset per device plus optional slow dynamic calibration (`±0.5 °C` every 15 min) driven by the external room thermometer.
* **Quiet / Night Fan Profile:** Optional night window automatically switches heating ACs to `quiet`/`low` fan mode and back to `auto`/`medium` during daytime.
* **Quick Boost & Boiler Fire-Lighting Reminder:** One-click Boost (`+2 °C`, 60 min, optional simultaneous dual-source heating) and cold-buffer fire reminder notification + `hybrid_heating_fire_reminder` HA event.
* **Dry-Run / Shadow Mode & Live Decision Log:** Simulate every decision without sending real commands, backed by a Recorder-free 50-event RAM decision log in the Live Status tab.
* **Modular Setup & Live Sidebar Settings Tab:** Nothing is mandatory (works cleanly without PV, battery, or buffer); all entities and options can be edited live from the **Settings / Beállítások** tab.
* **Multiple Heating Circuits, Optional Pump Shutoff & Window Open/Close Delays:** Per-circuit actuators (`switch`, `valve`, `cover`, `number`, `climate`), opt-in pump auto-shutoff, and separate window opening & closing delays.
* **Seasonal 1–4 Week Rotation Calendar & Multilanguage (HU / EN):** Independent Winter/Summer schedules, special days, templates, JSON backup/restore, and full HA-compatible HU/EN dictionaries.

## Installation via HACS

1. Upload the repository contents to GitHub (`hacs.json` and `custom_components/hybrid_heating/` at repo root).
2. In Home Assistant: **HACS → (⋮) → Custom repositories** → add your repo URL as **Integration** → install and restart Home Assistant.
3. Go to **Settings → Devices & Services → Add Integration → Hybrid Heating Controller**.
4. Open the **Hybrid Heating** / **Hibrid Fűtés** sidebar panel to configure rooms, physical wall thermostats, devices, heating circuits, weekly schedules, and live settings.

## License / Licenc

Copyright (c) 2026 **Károlyi András**

This project is licensed under the **PolyForm Noncommercial License 1.0.0** (`PolyForm-Noncommercial-1.0.0`) — see the [LICENSE](LICENSE) file for full terms.

* **Engedélyezett:** Szabadon használható, módosítható és megosztható **kizárólag nem kereskedelmi, otthoni / hobbi célokra**.
* **Tiltott:** **Bármiféle kereskedelmi felhasználás szigorúan tilos** (továbbértékesítés, fizetős okosotthon-telepítésbe való beépítés, üzleti szolgáltatásként nyújtás stb.).
* **Felelősségkizárás:** A szoftver „ahogy van” (*AS IS*) alapon, mindenféle garancia és felelősségvállalás nélkül kerül átadásra.
