# Hybrid Heating Controller (HACS Integration)

> [!WARNING]
> **FEJLESZTÉS ALATT! / UNDER ACTIVE DEVELOPMENT!**
>
> **HU:** Ez az integráció aktív fejlesztés és tesztelés alatt áll — **használata kizárólag saját felelősségre történhet!** A szoftver fizikai fűtési és hűtési eszközöket (fűtőköri szivattyú, szelepek, fancoilok, split klímák, hőszivattyú, gázkazán, napkollektor, vegyestüzelésű kazánhoz kapcsolt puffertartály) vezérel. Semmilyen garanciát nem vállalok a működésére vagy az esetleges anyagi, gépészeti, fagyási, kondenzációs vagy túlmelegedési károkra. Mindig gondoskodj független hardveres biztonsági védelmekről!
>
> **EN:** This integration is under active development and testing — **use strictly at your own risk!** It controls physical heating and cooling equipment (circulation pump, circuit valves, fancoils, split ACs, heat pumps, gas boilers, solar thermal pumps, solid-fuel buffer tanks). Provided "AS IS" without warranty or liability of any kind. Always rely on independent hardware safety protections.

---

Multilanguage, modular Home Assistant custom integration for automating hybrid heating & summer HVAC cooling systems combining any subset of: **solid-fuel boiler + buffer tank + solar thermal collectors + central air-to-water (A2W) heat pump + gas central heating boiler + multiple electrically controlled circuits + fancoils + split ACs + external/mirror thermostats + solar PV & battery storage**.

## Key Features

* **Modular Setup & Independent Hydraulic Coupling:**
  * Nothing is mandatory — enable only the subsystems you have (Buffer/Wood Boiler, Fancoils/Circuits, Split ACs, Solar PV, Battery, Solar Thermal, A2W Heat Pump, Gas Boiler).
  * **Per-Source Hydraulic Coupling & Dedicated Tank Sensors:** Solar Thermal, A2W Heat Pump, and Gas Boiler each independently select whether they feed the **Main Shared Buffer**, their **Own Separate Tank** (with a dedicated tank thermometer entity per source), or operate **Directly** on the circuits (no buffer required).
  * **Configurable Source Priorities:** Separate mild-weather and cold-weather priority orders across your active heat sources.
* **Solar Thermal, A2W Heat Pump & Gas Boiler Support:**
  * **Solar Thermal:** Flow/return ΔT monitoring, optional differential pump control, max tank cutoff (main or own tank), and fire-reminder muting when charging the main buffer.
  * **Air-to-Water (A2W) Heat Pump:** Climate and/or relay/valve control, flow/return & defrost detection, PV surplus buffer pre-heating (main or own tank), and lower bivalent point.
  * **Gas Central Heating Boiler:** Works with both smart/OpenTherm/ESP `climate` integrations and simple relay + pipe thermometer setups (direct, main buffer, or own tank with external firing detection via ΔT).
* **Full Summer HVAC Cooling & Condensation Protection:**
  * Dedicated **Cooling** control mode plus optional **Automatic Summer Cooling** (tied to the Summer schedule profile).
  * **Automatic Radiator Circuit Isolation:** Circuits without *Allow Summer Cooling* enabled are automatically closed via their valve/switch in summer cooling mode.
  * **Central A2W Dew-Point Condensation Guard:** Uses room/indoor humidity sensors + an adjustable ΔT safety margin (`0.5–6.0 °C`) and hard minimum supply water temp to prevent pipe/fancoil condensation. **Split ACs are never restricted** by dew-point guard (condensate drains via their drip tray).
  * Direct PV & battery priority, window delays, night fan mode, 120-minute room overrides, and virtual room thermostats all work in both **Heat** and **Cool** modes.
* **Rooms / Zones, External Thermostats & Virtual Room Climates:**
  * Group multiple heat/cool sources in the same room and choose per room between **Active-Source-Following Hybrid Mirror Mode** (one physical Zigbee/Wi-Fi/ESPHome thermostat automatically mirrors whichever emitter is currently heating/cooling the room and overrides at room level with seamless handoff, zero ping-pong) or **Per-Device Mirror Mode** (independent mirrors per emitter).
  * Built-in **Simple / Advanced UI view toggle**, collapsible section cards, and a real-time **Configuration Health Checker** that flags duplicate room devices, conflicting mirrors, missing room thermometers, or double `generic_thermostat` hysteresis.
  * 120-minute room-level manual override with startup/reconnect grace protection, bounce-back-proof thermostat sync, per-room **Display Only (Child Lock)** mode, configurable valid override temperature bounds (`17–26 °C`), seamless heat-source handoff, and native Home Assistant `climate` entities (`heat` / `cool` / `off`) per room.
  * Optional per-device asymmetric hysteresis (Turn-on / Turn-off `ΔT`) enabled exclusively on hydronic emitters with a room thermometer (with `generic_thermostat` double-hysteresis warnings and intentional lock-out on inverter split ACs).
* **Independent Per-Device 1–4 Week Schedules & Self-Learning Recorder:**
  * Separate Winter & Summer profiles, 7 individual days, per-hour ON/OFF + uncapped target temp, special days, custom 24h templates, JSON backup/restore, and a background **Self-Learning Schedule Recorder** (1 day up to 4 weeks or 24h template).
* **Protections, Calibration & Comfort:**
  * Buffer minimum, continuous rolling thermal trend (`°C/h`), overheat dump (`80 °C`), smart fire-lighting reminder (with solar mute, night quiet window, dying-fire detection), optional pump auto-shutoff, weekly anti-seize, extreme-cold PV defrost guard, `16 °C` frost protection, window open/close delays, static + dynamic AC calibration, night quiet fan profile, quick Boost, legacy automation takeover, shutdown snapshot restore, Dry-Run mode, and Recorder-free 50-event decision log.
* **Multilanguage (HU / EN):** Native HA translations plus dictionary-based sidebar locales.

## Installation via HACS

1. Open **HACS → (⋮) → Custom repositories**, add `https://github.com/karolyia79/ha-hybrid-heating` as **Integration**, and download it.
2. Restart Home Assistant.
3. Go to **Settings → Devices & Services → Add Integration → Hybrid Heating Controller**.
4. Hard-refresh your browser (**Ctrl + F5**) and open **Hybrid Heating** / **Hibrid Fűtés** from the sidebar.

## License / Licenc

Copyright (c) 2026 **Károlyi András**

This project is licensed under the **PolyForm Noncommercial License 1.0.0** (`PolyForm-Noncommercial-1.0.0`) — see the [LICENSE](LICENSE) file for full terms.

* **Engedélyezett:** Szabadon használható, módosítható és megosztható **kizárólag nem kereskedelmi, otthoni / hobbi célokra**.
* **Tiltott:** **Bármiféle kereskedelmi felhasználás szigorúan tilos** (továbbértékesítés, fizetős okosotthon-telepítésbe való beépítés, üzleti szolgáltatásként nyújtás stb.).
* **Felelősségkizárás:** A szoftver „ahogy van” (*AS IS*) alapon, mindenféle garancia és felelősségvállalás nélkül kerül átadásra.
