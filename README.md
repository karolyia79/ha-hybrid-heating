# 🔥 Hybrid Heating Controller

**Coordinate your wood/biomass buffer, fancoils, radiators, split ACs, solar PV, battery, heat pump, gas boiler, and auxiliary heaters in one 100% local Home Assistant integration — complete with a live graphical SCADA view and built-in dashboard cards.**

<p align="center">
  <a href="https://github.com/karolyia79/ha-hybrid-heating/releases">
    <img src="https://img.shields.io/github/v/release/karolyia79/ha-hybrid-heating?style=for-the-badge&color=f97316" alt="GitHub Release" />
  </a>
  <a href="https://hacs.xyz/">
    <img src="https://img.shields.io/badge/HACS-Custom-41BDF5.svg?style=for-the-badge" alt="HACS Custom" />
  </a>
  <a href="https://github.com/karolyia79/ha-hybrid-heating/actions/workflows/validate.yaml">
    <img src="https://img.shields.io/github/actions/workflow/status/karolyia79/ha-hybrid-heating/validate.yaml?branch=main&label=Validate&style=for-the-badge" alt="Validate Workflow" />
  </a>
  <a href="LICENSE">
    <img src="https://img.shields.io/badge/License-PolyForm%20Noncommercial%201.0.0-eab308.svg?style=for-the-badge" alt="License" />
  </a>
  <a href="https://github.com/karolyia79/ha-hybrid-heating/releases">
    <img src="https://img.shields.io/github/downloads/karolyia79/ha-hybrid-heating/total?style=for-the-badge&color=22c55e" alt="GitHub Downloads" />
  </a>
</p>

<p align="center">
  <a href="https://my.home-assistant.io/redirect/hacs_repository/?owner=karolyia79&repository=ha-hybrid-heating&category=integration">
    <img src="https://my.home-assistant.io/badges/hacs_repository.svg" alt="Open your Home Assistant instance and open a repository inside the Home Assistant Community Store." />
  </a>
</p>

<p align="center">
  🇭🇺 <a href="README_HU.md"><b>Magyar README</b></a> &nbsp;·&nbsp;
  📘 <a href="docs/DOCUMENTATION_EN.md"><b>Full Manual (EN)</b></a> &nbsp;·&nbsp;
  📗 <a href="docs/DOCUMENTATION_HU.md"><b>Teljes Kézikönyv (HU)</b></a> &nbsp;·&nbsp;
  📖 <a href="https://github.com/karolyia79/ha-hybrid-heating/wiki"><b>Wiki (HU / EN)</b></a> &nbsp;·&nbsp;
  📜 <a href="CHANGELOG.md"><b>Changelog</b></a>
</p>

---

<p align="center">
  <img src="docs/images/scada_preview.gif" alt="Hybrid Heating Controller Live Animated SCADA Preview" width="100%" />
</p>

> [!WARNING]
> **Active Development & Physical Hardware Safety — Always Start in Dry-Run Mode!**
>
> This integration controls physical heating and cooling equipment (circulation pumps, zone valves, fancoils, split ACs, heat pumps, gas boilers, solar thermal pumps, electric heaters, and solid-fuel buffer tanks). It is provided **"AS IS"** without warranty or liability of any kind.
>
> * **Start safely with built-in Dry-Run Mode:** Enable **Dry-Run Mode** first so the controller calculates every decision and displays simulated commands live without switching any physical relay, valve, or AC.
> * **Never replace hardware protections:** Always maintain independent physical safety devices (pressure relief valves, thermal discharge valves, mechanical overheat pipe thermostats, freeze protection, and UPS pump backup).

---

## ✨ Key Features

Nothing is mandatory — enable only the heating, cooling, and energy subsystems actually installed in your home.

| Area | What You Get |
| :--- | :--- |
| 🎛️ **Live Graphical SCADA** | A 100% local animated SVG schematic built dynamically from your real hardware — showing live pipe flows, stratified buffer tank, spinning pump, battery charge/discharge animation, valve states, hover tooltips, and tap-to-edit drawers. |
| 🔥 **Modular Multi-Source Orchestration** | Seamlessly coordinates solid-fuel buffer tanks, fancoils, radiators, underfloor/ceiling loops, split ACs, air-to-water heat pumps, gas boilers, solar thermal collectors, direct electric heaters, and smart/passive gas convectors with weather-based priorities. |
| ☀️ **Solar PV & Battery First** | Uses surplus solar power and home battery reserves to heat or cool with split ACs, heat pumps, or dump-load electric heaters — complete with gradual staging, battery depletion latch, compressor guards, and cold-weather defrost protection. |
| 💧 **Smart Hydronics & Pump Eco** | Parks the circulation pump when rooms are satisfied to preserve buffer stratification, learns your pipe warm-up time over a 72-hour rolling window, separates active fancoil heating from passive water flow and thermal inertia, and closes satisfied circuit or per-fancoil valves automatically. |
| 🌡️ **Rooms, Hybrid Wall Thermostats & Schedules** | Groups multiple heaters into unified rooms with native Home Assistant thermostats, supports one shared wall thermostat following whichever source is active without override loops, plus 1–4 week Winter/Summer schedules, custom 24h templates, and a passive self-learning recorder. |
| ❄️ **Summer Cooling & Dew-Point Guard** | Runs summer HVAC cooling with split ACs or air-to-water heat pumps, automatically shuts off radiator-only circuits, and monitors indoor humidity/dew point to protect hydronic pipes and fancoils from condensation. |
| 🧠 **Pure Physics Energy Savings** | Self-learning per-room Optimal Start & Optimal Stop coast-down, passive solar gain detection, optional PV/weather forecast integration, weather-compensated heating curves, presence-based Eco setback, and silent anti-beep restarts that preserve active Boost, manual overrides, and buffer trends. |
| 📊 **Local Analytics & Optional ML/AI Ready** | Built-in Analytics tab backed by a lightweight local SQLite database (zero Home Assistant Recorder bloat), 24h power-source timelines, one-click ZIP backups with entity remapping, plus an optional (default-OFF) standalone numerical ML collector and dual-layer AI bridge. |
| 📱 **Built-In Dashboard Cards (`Pro / Family / Kids`)** | Includes a zero-config Lovelace card with Visual Editor: full **Pro** controls, touch-friendly **Family** circular wall-tablet dials, and PIN-locked **Kids** room cards — all synced in real time. |
| 🧪 **Optional BETA DC-Inverter Suite** | Opt-in experimental engine (OFF by default) that estimates real-time inverter modulation and savings without per-AC power meters, with 6 toggleable modules and a dedicated monitor card — see [BETA Manual (EN)](docs/BETA_DC_INVERTER_EN.md). |

---

## 🖼️ Interface Preview

| Live SCADA & Power Flow | Local SQLite Analytics | Searchable Category Settings |
| :---: | :---: | :---: |
| ![Live SCADA View](docs/images/scada.png) | ![Analytics Dashboard](docs/images/analytics.png) | ![Settings Panel](docs/images/settings.png) |

---

## 📦 Installation

**Requirements:** Home Assistant **`2024.12.0`** or newer (`local_push` — 100% local execution, no cloud required).

### Option 1: HACS (Recommended)

1. Click the **Open in HACS** button at the top of this page — *or* open **HACS → (⋮) → Custom repositories**, add `https://github.com/karolyia79/ha-hybrid-heating` with category **Integration**, and click **Download**.
2. **Restart Home Assistant.**
3. Go to **Settings → Devices & Services → Add Integration → Hybrid Heating Controller** and select your installed subsystems.
4. Hard-refresh your browser (**`Ctrl + F5`**) and open **Hybrid Heating** from the left sidebar.

### Option 2: Manual Installation

1. Download the latest release ZIP from the [Releases page](https://github.com/karolyia79/ha-hybrid-heating/releases).
2. Copy the `custom_components/hybrid_heating` folder into your Home Assistant `/config/custom_components/` directory.
3. **Restart Home Assistant**, add **Hybrid Heating Controller** under **Devices & Services**, and hard-refresh your browser (**`Ctrl + F5`**).

### Quick Start Checklist

1. **Enable Dry-Run Mode** on the **Hybrid Heating → Help** tab before connecting live controls.
2. **Configure your hardware** under **Settings** (choose one of the 4 Quick-Start System Presets or map your sensors and devices manually).
3. **Group rooms & hydronic circuits** on the **Devices & Rooms** tab and review the live **Configuration Health Checker** banner.
4. **Set up your schedule** (or let the background **Self-Learning Recorder** capture your existing routine for a few days).
5. **Disable conflicting legacy automations**, turn off **Dry-Run Mode**, and add the built-in **Hybrid Heating Controller** card to your dashboard.

> 📘 Looking for full wiring examples, Lovelace card YAML snippets, exposed Home Assistant entities, native services, and automation blueprints? Read the **[Complete English Manual](docs/DOCUMENTATION_EN.md)** or browse the **[Wiki](https://github.com/karolyia79/ha-hybrid-heating/wiki)**.

---

## 💬 Support, Feedback & Community

* 🐛 **Found a bug?** Open a structured report on **[GitHub Issues](https://github.com/karolyia79/ha-hybrid-heating/issues/new?template=bug_report.md)** (include your version, active subsystems, and Decision Log).
* 💡 **Questions, system setups, or feature ideas?** Join **[GitHub Discussions](https://github.com/karolyia79/ha-hybrid-heating/discussions)** to share your heating topology and get help.
* 📖 **Documentation & FAQ:** Browse the **[Bilingual Wiki](https://github.com/karolyia79/ha-hybrid-heating/wiki)**, **[Complete Manual](docs/DOCUMENTATION_EN.md)**, and **[Full Changelog](CHANGELOG.md)**.
* ⭐ **Like the project?** Give the repository a star on GitHub — it helps other Home Assistant users discover it!

---

## ⚖️ License

Copyright © 2026 **Károlyi András** (`@karolyia79`).  
Licensed under the **[PolyForm Noncommercial License 1.0.0](LICENSE)** (`PolyForm-Noncommercial-1.0.0`).

* **Permitted:** Free to use, modify, and share strictly for personal, noncommercial / hobby home automation.
* **Prohibited:** Commercial use, resale, paid smart-home installations, or commercial service offerings are strictly prohibited.
