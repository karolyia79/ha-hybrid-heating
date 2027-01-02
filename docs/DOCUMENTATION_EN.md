# Hybrid Heating Controller — Complete Installation, Operation & Configuration Manual

> **Version:** `v2.5.2`  
> **Integration:** `karolyia79/ha-hybrid-heating` (Home Assistant / HACS)  
> **Language:** English (EN)

---

## Table of Contents

1. [Introduction & Architecture](#1-introduction--architecture)
2. [Installation & Initial Commissioning](#2-installation--initial-commissioning)
   - [2.7 Preparatory Home Assistant YAML Samples (Relay to Thermostat, kW → W)](#27-preparatory-home-assistant-yaml-samples-relay-to-thermostat-kw--w)
3. [Control Engine & Decision Logic](#3-control-engine--decision-logic)
   - [3.1 Winter Heating Priority Order](#31-winter-heating-priority-order)
   - [3.2 Complete Overview of Operating Modes](#32-complete-overview-of-operating-modes)
   - [3.3 Solar PV & Battery Storage Logic](#33-solar-pv--battery-storage-logic)
   - [3.4 Energy-Saving Circulation Pump Mode (Pump Eco)](#34-energy-saving-circulation-pump-mode-pump-eco)
   - [3.5 Summer HVAC Cooling & Dew-Point Protection](#35-summer-hvac-cooling--dew-point-protection)
   - [3.6 Manual Overrides, Mirror Thermostats & Cloud AC Protection](#36-manual-overrides-mirror-thermostats--cloud-ac-protection)
   - [3.7 Firing Detection, Buffer Trend & Fire Reminder](#37-firing-detection-buffer-trend--fire-reminder)
   - [3.8 Solar Thermal Collectors & A2W Defrost Detection](#38-solar-thermal-collectors--a2w-defrost-detection)
   - [3.9 Pure Energy-Saving Engine (v2.0): Optimal Start/Stop, Forecasts, Weather Curve & Presence](#39-pure-energy-saving-engine-v20-optimal-startstop-forecasts-weather-curve--presence)
   - [3.10 Direct Electric (SCOP 1), Gas Convectors & SCADA Battery Powerline Sync (`v2.5.0`)](#310-direct-electric-scop-1-gas-convectors--scada-battery-powerline-sync-v240)
4. [The WebUI Panel & Complete Parameter Reference (v2.0 Category Menu)](#4-the-webui-panel--complete-parameter-reference-v20-category-menu)
   - [4.1 The 9 Tabs of the Control Panel](#41-the-9-tabs-of-the-control-panel)
   - [4.2 Devices, Rooms, Hysteresis & Multi-Circuit Control](#42-devices-rooms-hysteresis--multi-circuit-control)
   - [4.3 System Settings Complete Parameter Reference (v2.0 Category Menu)](#43-system-settings-complete-parameter-reference-v20-category-menu)
   - [4.4 Using the Self-Learning Schedule Recorder Step by Step](#44-using-the-self-learning-schedule-recorder-step-by-step)
5. [Built-In Lovelace Dashboard Card (Pro / Family / Kids)](#5-built-in-lovelace-dashboard-card-pro--family--kids)
   - [5.1 Wall Tablet / Kiosk Tips & Finding `room_ids`](#51-wall-tablet--kiosk-tips--finding-room_ids)
6. [Home Assistant Entities, Events & Ready-to-Use Automations](#6-home-assistant-entities-events--ready-to-use-automations)
   - [6.1 Default Entities](#61-default-entities)
   - [6.2 Optional Diagnostic Entities](#62-optional-diagnostic-entities)
   - [6.3 Ready-to-Use Home Assistant Automation & Alert Recipes](#63-ready-to-use-home-assistant-automation--alert-recipes)
   - [6.4 Native Home Assistant Services (`services.yaml`, `v2.0.0+`)](#64-native-home-assistant-services-servicesyaml-v200)
7. [Practical Example #1: Wood-Fired Buffer + Fancoils + Split ACs + PV + 20 kWh Battery](#7-practical-example-1-wood-fired-buffer--fancoils--split-acs--pv--20-kwh-battery)
8. [Practical Example #2: Battery-Free PV + Air-to-Water (A2W) Heat Pump + Gas Boiler Hybrid](#8-practical-example-2-battery-free-pv--air-to-water-a2w-heat-pump--gas-boiler-hybrid)
9. [Practical Example #3: Gas Boiler Only (Multi-Zone Radiator / Underfloor System)](#9-practical-example-3-gas-boiler-only-multi-zone-radiator--underfloor-system)
10. [Practical Example #4: Solar PV + Battery + Split ACs (All-Electric System)](#10-practical-example-4-solar-pv--battery--split-acs-all-electric-system)
11. [Data Storage, Backups & Server Migration](#11-data-storage-backups--server-migration)
12. [Troubleshooting & FAQ](#12-troubleshooting--faq)

---

## 1. Introduction & Architecture

**Hybrid Heating Controller** is a 100% local, cloud-free, modular Home Assistant integration designed to orchestrate both complex multi-source and simple residential heating and cooling systems as a single cohesive controller:

* **Completely Modular (Nothing Is Mandatory):** Build from 8 independently toggleable subsystems — solid-fuel buffer tank, fancoils / hydronic heating circuits, split ACs / air-to-air heat pumps, solar PV, home battery storage, solar thermal collectors, air-to-water (A2W) central heat pump, and central gas boiler. Works seamlessly even with a single heat source.
* **30-Second Deterministic Control Loop + Real-Time Event Monitoring:** Every 30 seconds the coordinator evaluates the entire house (sensors, schedules, overrides, weather, PV/battery, pipe temperatures), while battery State of Charge (`SOC`) is additionally monitored via a real-time state-change listener (`async_track_state_change_event`).
* **Recorder-Friendly (SD Card & SSD Safe):** Both the sidebar **Hybrid Heating** panel and the built-in Lovelace card fetch live telemetry and the 50-line decision log over a direct WebSocket channel with zero database writes. Only essential entities are created by default; extra diagnostic sensors are opt-in.
* **Safety First (Fail-Safe):** On sensor faults the controller holds the last safe state rather than toggling blindly; frost protection (`min. 16 °C`) and buffer overheat dumping override every other rule; and **Dry-Run (Shadow Mode)** lets you inspect every planned command before going live.

---

## 2. Installation & Initial Commissioning

### 2.1 Prerequisites

| Requirement | Details |
| :--- | :--- |
| **Home Assistant** | Up-to-date Home Assistant Core / OS / Supervised installation |
| **HACS** | Recommended (for automatic update management), though manual install is also supported |
| **Temperature Sensors** | `sensor.*` entities in `°C` (buffer, return pipe, room thermometers, etc.) |
| **Power & Battery Sensors** | PV generation and house Load in **Watts (`W`)** (`sensor.*`), battery SOC in `%` (`sensor.*`) |
| **Emitters / Heat Sources** | `climate.*` entities (fancoils, split ACs, A2W, gas boiler) and/or `switch.*` / `valve.*` / `number.*` entities (circulation pump, zone valves, enable relays) |
| **Outdoor Temperature** | Optional dedicated `sensor.*`; if left empty, automatically falls back to `weather.forecast_home` |

> **Important:** Both PV generation and house total Load must be reported in **Watts (W)**, not kW! If your inverter reports kW, create a simple Home Assistant Template sensor (`{{ states('sensor.pv_kw') | float(0) * 1000 }}` — see [Section 2.7](#27-preparatory-home-assistant-yaml-samples-relay-to-thermostat-kw--w)).

---

### 2.2 Installation via HACS (Recommended)

1. Open **HACS** in Home Assistant.
2. Click the three-dot menu (`⋮`) in the top right → **Custom repositories**.
3. Enter the repository URL:
   ```text
   https://github.com/karolyia79/ha-hybrid-heating
   ```
4. Select **Integration** as the category and click **Add**.
5. Search for **Hybrid Heating Controller** in HACS and click **Download**.
   * *For pre-release / beta versions*, enable **Need a different version?** / *Show beta versions* in the download dialog and pick the latest release (e.g. `v1.9.8`).
6. **Restart Home Assistant** (**Settings → System → Restart**).

### 2.3 Manual Installation (Without HACS)

1. Download the latest release `.zip` archive from the GitHub Releases page.
2. Copy the `custom_components/hybrid_heating` folder from the archive into `/config/custom_components/hybrid_heating` on your Home Assistant instance.
3. Restart Home Assistant.

### 2.4 Upgrade Protocol (When Installing a New Version)

1. Download the new version in HACS (or copy the updated files).
2. Restart Home Assistant.
3. Open the **Hybrid Heating** sidebar panel and press **Ctrl + F5** to clear desktop browser cache.
   * *On mobile / wall tablets (HA Companion App):* **Settings → Companion App → Troubleshooting → Reset frontend cache**.
4. Verify the version badge in the top-left corner (e.g. `v1.9.8`) — clicking it also opens the built-in changelog modal.

---

### 2.5 Adding the Integration & First Start

1. Go to **Settings → Devices & Services → + Add Integration**.
2. Search for and select **Hybrid Heating Controller**.
3. Complete the 3-step setup wizard:
   * **Step 1 — Active Subsystems:** Check only the hardware physically installed in your home (e.g., buffer + fancoils + ACs + PV + battery, or A2W + gas + PV).
   * **Step 2 — Entity Mapping:** Assign sensors, pump switch, and climate entities for your selected subsystems. If you have older heating automations (e.g., legacy thermostat mirrors or AC schedulers), add them to **Legacy automations to take over** — the controller automatically disables them while running and can re-enable them when paused.
   * **Step 3 — Core Parameters:** Review your main thresholds. **Tip:** Enable **Dry-Run (Test Mode)** for your very first run!
4. Once finished, the **Hybrid Heating** sidebar panel appears automatically, and the built-in Dashboard card (`custom:hybrid-heating-card`) is auto-registered (no manual Lovelace resource entry needed).

### 2.6 Safe Commissioning (Dry-Run → Live Operation)

1. **While in Dry-Run mode**, open the **Devices & Rooms** tab: create rooms, group emitters sharing the same space (e.g., room fancoil + room AC), assign external room thermometers, and link any physical wall mirror thermostats.
2. Configure your heating time slots and temperatures on the **Schedule (1–4 weeks)** tab.
3. Check the yellow **Dry-Run** banner on the **Live Status** tab: it lists every exact command the engine would issue (`climate.xy -> heat 22.0°C`, `turn_on(switch.buffer_pump)`, etc.).
4. Once everything looks right and the **Configuration Health Check** banner is green, click **Disable Dry-Run (Go Live)**.
   * *Instant rollback anytime:* Turning off the master switch (**Automation: OFF**) opens a modal letting you choose whether to restore the **pre-startup snapshot**, pause in-place, or turn all heating OFF, and whether to re-enable legacy automations.

### 2.7 Preparatory Home Assistant YAML Samples (Relay to Thermostat, kW → W)

If a fancoil or zone valve currently only has a `switch.*` relay and a room thermometer (no `climate.*` entity yet), or if your inverter reports PV/Load in kW, add these snippets to `configuration.yaml` (or create them under **Settings → Devices & Services → Helpers**):

**1. Virtual fancoil or zone thermostat from relay + room sensor (`generic_thermostat`):**
```yaml
climate:
  - platform: generic_thermostat
    name: "Dining Room Fancoil"
    unique_id: dining_fancoil_thermostat
    heater: switch.dining_fancoil_relay
    target_sensor: sensor.dining_room_temperature
    min_temp: 16
    max_temp: 28
    cold_tolerance: 0.3
    hot_tolerance: 0.2
    precision: 0.5
```
> **Important:** For `generic_thermostat` entities, keep software hysteresis at **`0.0 / 0.0 °C`** on the Hybrid Heating **Devices & Rooms** tab so you do not double-regulate on top of `cold_tolerance` / `hot_tolerance`.

**2. kW → W Template Sensor (if your inverter reports kW):**
```yaml
template:
  - sensor:
      - name: "Inverter PV Power W"
        unique_id: inverter_pv_power_w
        unit_of_measurement: "W"
        device_class: power
        state_class: measurement
        state: "{{ (states('sensor.inverter_pv_kw') | float(0) * 1000) | round(0) }}"
      - name: "Inverter Load Power W"
        unique_id: inverter_load_power_w
        unit_of_measurement: "W"
        device_class: power
        state_class: measurement
        state: "{{ (states('sensor.inverter_load_kw') | float(0) * 1000) | round(0) }}"
```

---

## 3. Control Engine & Decision Logic

### 3.1 Winter Heating Priority Order

In every 30-second cycle, the controller evaluates decisions strictly from top (safety) to bottom (economy):

```text
[1] SENSOR FAULT? (configured buffer or return temperature sensor unavailable)
      └─ YES ──► Fail-safe (hold last safe state, zero blind switching)
[2] BUFFER OVERHEAT? (T_buffer >= buffer_max_safety, default 80 °C; clears at -4 °C)
      └─ YES ──► EMERGENCY DUMP: pump ON, all fancoils ON (min. 24 °C), ACs/A2W/gas OFF
[3] FROST PROTECTION? (any room < frost_protection_temp, hard min. 16 °C)
      └─ YES ──► Immediate heating in that room (buffer → A2W → gas → AC), overrides pause/windows
[4] WINDOW OPEN? (any bound window/door sensor open >= window_open_delay_sec)
      └─ YES ──► Pause that emitter until all bound sensors remain closed >= window_close_delay_sec
[5] MASTER PAUSED or SUMMER CUTOFF (T_outdoor >= summer_outdoor_cutoff)?
      └─ YES ──► Normal heating stops (only weekly pump anti-seize & frost protection remain active)
[6] BOOST ACTIVE? (global or per-room)
      └─ YES ──► Target + boost_delta_temp (+2 °C). If boost_dual_source ON: fancoil AND AC together;
                 if OFF: active hydronic circuit only (or AC if buffer is cold)
[7] CONTROL MODE = COMFORT?
      └─ YES ──► Full schedule comfort (skips PV/battery handoff and min-temp fallback;
                 hydronic carries load if warm, otherwise ACs heat to full schedule)
[8] PURE PV / BATTERY PRIORITY (in Auto mode, when enabled and not blocked by cold-defrost guard)
      ├─ Pure PV active (1..N ACs at 100% PV coverage, not blocked by depleted-battery latch)
      │    └─ PV-covered ACs heat; uncovered rooms continue on the warm buffer!
      └─ Battery heating active (SOC latch READY, and either buffer is cold or buffer_priority_over_battery = OFF)
           └─ Scheduled ACs heat from battery down to soc_stop
[9] HYDRONIC HEAT SOURCE SELECTION (based on Mild / Cold priority preset)
      ├─ Warm Buffer (T_buffer >= buffer_min_temp) ──► Pump (or Pump Eco) + Fancoils / circuits
      ├─ A2W Heat Pump (T_outdoor >= a2w_bivalent_temp) ──► Direct circuit or buffer charging (+PV boost)
      └─ Gas Boiler ──► Direct circuit or buffer charging (gas_buffer_min..max hysteresis)
[10] NO HYDRONIC HEAT AVAILABLE (e.g., cold buffer, no A2W/gas) ──► SPLIT AC BACKUP
      ├─ Vacation / Auto-Away active ──► Away / vacation target (ac_away_target)
      ├─ Mild weather (T_outdoor >= outdoor_bivalent_temp) ──► Bivalent Comfort (full schedule target)
      └─ Cold weather (T_outdoor < outdoor_bivalent_temp)  ──► Min-Temp Fallback:
                                                               ACs stay continuously in heat mode at min(schedule, indoor_min_temp)
```

> **Core Guarantee:** If you do not light a fire (or the buffer cools down) and split ACs are configured, the house **never goes cold** — it does not wait for PV or a depleted battery, and immediately hands heating over to the ACs.

---

### 3.2 Complete Overview of Operating Modes

The controller exposes **22 canonical operating modes** (shown on `sensor.*_operating_mode`, the panel header, and the dashboard card):

| Internal Code | Display Name (EN) | When Active |
| :--- | :--- | :--- |
| `pure_pv_heating` | Direct PV Free Heating | Solar PV surplus powers split ACs (`1..N` stages) |
| `battery_heating` | Battery AC Heating | Home battery supplies scheduled ACs (starts at `soc_start`, latches off at `soc_stop`) |
| `fancoil_heating` | Buffer + Fancoil Heating | Warm buffer hydronic heating active (including Pump Eco standby and pipe warm-up) |
| `a2w_heating` | A2W Heat Pump Heating | Central air-to-water heat pump heats circuits or charges buffer |
| `a2w_pv_buffer_heating` | A2W PV Buffer Storage | Excess PV superheats the buffer via A2W (`+a2w_pv_boost_delta`) |
| `gas_heating` | Gas Boiler Heating | Central gas boiler heats circuits or charges buffer |
| `gas_convector_heating` | Gas Convector Heating | Smart (`climate.*`/`switch.*`) or sensor-monitored passive gas convector is heating (`v2.5.0`) |
| `direct_electric_heating` | Direct Electric Heating (SCOP 1) | Electric convector, fan heater, infrared panel, or heating film is active (`v2.5.0`) |
| `bivalent_comfort_heating` | Bivalent AC (Mild Weather) | No hydronic heat (or AC outranks hydronic), full schedule AC comfort in mild weather |
| `min_temp_fallback_heating` | Min-Temp Backup Heating | Cold buffer + cold outdoor weather (`< bivalent`): continuous AC heating at `min(schedule, indoor_min_temp)` |
| `away_eco_heating` | Away / Vacation Eco Mode | Auto-Away or calendar Vacation active |
| `boost_heating` | Boost Fast Heating | Global Boost active (`+boost_delta_temp`) |
| `cooling_pv` | Direct PV Free Cooling | Summer cooling powered by solar PV surplus |
| `cooling_battery` | Battery Cooling | Summer cooling powered by home battery |
| `cooling_ac` | Split AC Cooling | Summer cooling via split ACs |
| `cooling_a2w` | Central A2W Cooling | Summer hydronic cooling via A2W heat pump (with dew-point protection) |
| `buffer_overheat_cooling` | Buffer Overheat Dump! | Buffer reached safety limit (`≥ 80 °C`), forced heat dump via all fancoils |
| `frost_protection_only` | Frost Protection Active! | Room dropped below frost threshold while paused or in summer standby |
| `summer_standby` | Summer Standby | Outdoor temperature `≥ summer_outdoor_cutoff` (with no active cooling) |
| `paused` | Paused (Master OFF) | Master automation switch is OFF |
| `sensor_fault` | Sensor Fault (Fail-Safe) | Configured buffer or return sensor is `unavailable` / `unknown` |
| `standby` | Standby | No active heating or cooling demand in any zone |

---

### 3.3 Solar PV & Battery Storage Logic

#### Real-Load-Based PV Coverage Calculation (Zero Phantom Base Load)

The controller **never subtracts nominal watts to guess a fake 0 W base load**. Instead it uses real inverter Load measurements (and always returns 0 ACs when `pv_watts < 250 W`):

* **Stepping UP to an additional AC** (when $r$ ACs are currently running and evaluating $c > r$):
  $$P_{\text{expected}}(c) = P_{\text{load}} + (c - r) \cdot P_{\text{ac}}$$
  Activation requires:
  $$\frac{P_{\text{PV}}}{P_{\text{expected}}(c)} \ge \frac{\text{pv\_coverage\_percent}}{100}$$
* **Holding the current stage** ($c = r$): applies a tight **3% jitter deadband** (`ratio_hold = (pv_coverage_percent - 3) / 100`) so tiny cloud flickers do not cause chatter.
* **Stepping DOWN** ($c < r$): conservatively estimates reduced load and demands full `pv_coverage_percent` — at `100%`, stepping down from 2 ACs to 1 still requires the remaining AC to be 100% covered by PV.

> **Example at `100%` PV coverage and `600 W` per AC:**  
> With `500 W` house Load (0 running ACs), starting AC #1 requires $500 + 600 = \mathbf{1100\text{ W}}$ PV sustained for `pv_start_delay_sec` (e.g., 120–180 s). Once AC #1 is running and real total Load reads `1050 W`, AC #2 can start when PV reaches $1050 + 600 = \mathbf{1650\text{ W}}$.

#### The Four Key PV & Battery Protections

1. **Real-Time Battery Depletion Latch (`soc_stop` → `soc_start`):**
   * A direct state-change listener (`async_track_state_change_event`) watches `battery_soc_sensor` continuously.
   * If SOC touches `soc_stop` (e.g. `21%`) even briefly between 30 s coordinator ticks, the latch **immediately and persistently** (surviving HA restarts) locks battery discharge.
   * It will never re-trigger on a +1% bounce — it only unlocks once SOC reaches `soc_start` (e.g. `35%`). Meanwhile the **Live Status** badge clearly shows: `Battery discharge: Waiting for recharge (21% → 35%)`.
2. **Wait for Recharge SOC Before Direct PV (`pv_wait_battery_recharge`, ON by default):**
   * While the battery is locked in recharge wait, Direct PV AC mode also holds off so solar charges the battery cleanly while the warm buffer heats the house.
   * If you disable this option, the cells remain protected via an accelerated cloud exit: when a cloud passes at `≤ soc_stop`, PV mode exits **immediately (`0 s`)**, or within **max `30 s`** while locked, rather than waiting the full `pv_stop_delay_sec`.
3. **Warm Buffer Priority Over Battery AC Heating (`buffer_priority_over_battery`, ON by default):**
   * When the buffer is warm (`≥ buffer_min_temp`) and PV coverage drops due to clouds or sunset, the controller **returns to the warm buffer** instead of draining the home battery on ACs.
   * Battery AC heating runs only when the buffer is cold — or if you intentionally uncheck this option (e.g. to save firewood from a high SOC).
4. **Partial Solar Staging (`pv_allow_partial_staging`, ON by default) & Cold-Weather Defrost Guard:**
   * **ON:** If 3 ACs are scheduled but PV only covers 1 at 100%, only the highest PV-priority room pauses its fancoil and runs its AC on solar; the other 2 rooms stay on the warm buffer.
   * **OFF:** With a warm buffer, PV mode only activates if solar can cover **all** scheduled ACs simultaneously.
   * **Defrost Guard (`solar_pause_min_outdoor_enabled`):** Below the outdoor threshold (default `-5 °C`) **while the buffer is warm**, the controller avoids switching to PV/battery ACs to prevent icy defrost power spikes (PV charges the battery instead). If the buffer is cold, ACs still run normally.

---

### 3.4 Energy-Saving Circulation Pump Mode (Pump Eco)

In conventional buffer-tank systems, the heating circulation pump often runs nonstop even when every room is already warm — wasting electricity and **destroying thermal stratification** inside the buffer tank. **Pump Eco** eliminates this automatically using self-learning pipe lookahead.

#### Pump Eco State Machine

| State (`state`) | Pump Action | When Entered |
| :--- | :--- | :--- |
| `active_demand` | **ON** | At least one non-PV-paused hydronic room has real heating demand |
| `overrun` | **ON** (countdown) | All rooms are satisfied, finishing `overrun` or `min_run` anti-short-cycle timer |
| `eco_standby` | **OFF** (saving) | No demand and overrun finished — pump parked, saved runtime accumulates |
| `min_off_hold` | **OFF** (anti-cycle) | Mild non-urgent demand arrived before `min_off` elapsed (urgent `-0.6 °C`, manual override, or Boost bypasses immediately!) |
| `preheat` | **ON** (pre-circulation) | Upcoming scheduled turn-on or temperature step-up is within `≤ calculated preheat minutes` |
| `buffer_cold` | **OFF** | Buffer cooled below `buffer_min_temp` |
| `depletion_latch` | **OFF** (depletion latch) | Cooling buffer cannot complete pipe warm-up or priming stalled (`v2.2.0`) — auto-unlatches on firing |
| `solar_paused` | **OFF** | PV or battery AC mode fully took over heating |
| `bypass_safety` | **ON** | Buffer overheat — safety always overrides Eco |
| `inactive` / `disabled` | Legacy behavior | Summer standby / paused, or Pump Eco disabled |

#### 72h Continuous $\Delta T$-Normalized Pipe Constant ($k$), HX Drop & Error Feedback (`v2.2.0`)

Even before enabling Pump Eco, the controller silently measures valid cold-pipe warm-ups: whenever the pump starts from a stably warm, viable buffer with a return pipe at least `2.5 °C` below `return_min_temp`, it times how many minutes (`eff_min`) the return takes to reach `return_min_temp`.

* **Passively Learned Heat-Exchanger Drop (`ΔT_HX`) — Separated from Priming & Anti-Seize (`v2.5.1`):** When a manifold flow thermometer (`flow_temp_sensor`) is present, the controller continuously learns the internal buffer coil drop ($\Delta T_{\text{HX}} = T_{\text{buffer}} - T_{\text{flow}}$) during steady circulation, computing preheat from the true effective supply temperature ($T_{\text{source}} = T_{\text{buffer}} - \Delta T_{\text{HX}}$). From `v2.5.1`, both passive learning (`_update_hx_drop_learning`) and steady-state `analytics.db` `hx_drop` / `ΔT` averages **strictly exclude pipe-priming and pump anti-seize minutes** — tracking them separately and displaying cause markers on the Analytics trend chart.
* **Outdoor Temperature Scaling (`outdoor_delta_t`):** Scales piping heat loss against the living-space indoor–outdoor temperature difference ($s_{\Delta T} = 0.70 + 0.30 \cdot \Delta T_{\text{outdoor}}/20$, clamped to `0.75–1.45`).
* **72h Rolling Window + Weighted Median + Self-Correcting Feedback (`error_corr`):** Samples from the last 72 hours (with a minimum-3 safety floor and 48h exponential recency decay) are aggregated using a **recency-weighted median** so single outliers cannot skew the model, while automatically tracking changing weather. Predicted vs. actual warm-up ratios continuously tune `error_corr` (`0.70–1.40`):
  $$t_{\text{preheat}} = \lceil k \cdot \text{error\_corr} \cdot s_{\Delta T} \cdot \frac{T_{\text{ret,min}} - T_{\text{ret,now}}}{T_{\text{source}} - T_{\text{ret,min}}} + 1.5 \rceil \quad (\text{min. } 2\text{ min, max. } 45\text{ min})$$
* **Two-Stage Early Pre-Circulation (`v2.2.0`):** In addition to upcoming hourly schedule starts/rises, monitors ON-but-resting primary rooms cooling within `0.01–0.40 °C` of their turn-on threshold and starts pre-circulation ahead of time based on each room's learned cooling rate.
* **Saved Heat Estimation (`kWh` & Buffer `°C`, `v2.1.0`):** Using `buffer_volume_liters` (e.g., `900 L`) and `pump_eco_idle_loss_kw` (`0.0` = automatic: `1.8 kW` for unvalved loops, `0.8 kW` for valved loops), tracks daily and total thermal savings in both `kWh` and equivalent buffer `°C`.

#### Two-Way Buffer Viability Gate & Depletion Latch (`v2.2.0`)

Starting pipe priming on a cooling buffer near `buffer_min_temp` (e.g., `40 °C`) often wastes residual heat without ever lifting the return pipe to `return_min_temp`. The **Two-Way Buffer Viability Gate** handles cooling and firing cleanly on separate paths:

* **Cooling & Stagnant Branch (`buffer_trend == cooling` / `≤ -0.5 °C/h`, plus `TREND_STAGNATING` in `v2.5.1`):**
  * **No `-2 °C` overshoot:** The `-2 °C` priming dip is strictly restricted to actively **rising** buffers (`buffer_is_rising`); on cooling or stagnating buffers, circulation is never allowed below `buffer_min_temp`.
  * **Pre-start feasibility & stagnant-buffer filtering (`stagnant_low_margin`, `v2.5.1`):** Before starting priming or Pump Eco `preheat`, verifies remaining buffer runtime on cooling buffers, checks `buffer_min_temp + max(2 °C, cold_start_margin)` headroom on stagnating buffers, and confirms projected supply ($T_{\text{buffer}} - \Delta T_{\text{HX}}$) reaches at least `return_min_temp + 3 °C`. If not, the pump stays off.
  * **3-Minute Stall Guard (`priming_stalled`):** If return temperature fails to rise by `+0.2 °C` within 3 minutes during cooling- or stagnant-buffer priming (or flow `< return_min_temp + 2.5 °C`), immediately aborts circulation, engages **`depletion_latch`**, and hands heating cleanly to backup sources (e.g., split ACs).
* **Rising / Firing Branch (Automatic Recovery):**
  * During boiler firing, the latch automatically clears once the buffer rises past `buffer_min_temp + pump_cold_start_margin` (or under rapid firing `≥ +1.5 °C/h` once projected supply reaches `return_min_temp + 5 °C`), or unconditionally above `buffer_min_temp + pump_cold_start_margin + 2 °C`.

#### Key Pump Eco Safeguards

* **Full System Awareness (`hydronic_carrying_load`):** On a viable (unlatched) buffer, `eco_standby`, `overrun`, `min_off_hold`, `preheat`, and `active_demand` are all recognized as active warm-buffer hydronic operation — so parking or waking the pump **never falsely triggers split ACs**. When `depletion_latch` engages, hydronic load is released immediately to backup heating.
* **External Room Sensor Priority:** Once the room thermometer reaches `target + 0.1 °C`, room demand immediately clears even if a fancoil's cooler internal sensor still reports `hvac_action: heating`.
* **3-State Fancoil / Thermal Inertia & Circuit/Per-Fancoil Valve Closure (`v2.5.2`):** While the pump runs, the engine cleanly separates **Active Heating** (fancoil fan ON / open radiator — vivid orange), **Passive Flow** (fancoil fan OFF on an open loop — thin amber dashed pipe & `~ Passive flow`), **Thermal Inertia** (15-min post-stop / post-valve-close coasting that learns per-room `overshoot_c` and excludes inertia from `cool_rate` learning), and **Valve Closed**. Both manifold circuit valves and per-fancoil isolation valves (`isolation_valve`, even with multiple fancoils on one shared circuit) close automatically with anti-chatter hysteresis once satisfied, eliminating false passive-flow indicators on SCADA and Lovelace cards.

---

### 3.5 Summer HVAC Cooling & Dew-Point Protection

With the **Summer** schedule profile, the integration provides full cooling management (manually via **Cooling** mode, or automatically via `auto_summer_cooling` when `T_outdoor ≥ cooling_outdoor_start_temp`, clearing at `-1.5 °C` hysteresis):

* **Split AC Cooling:** Supports Direct PV free cooling (`cooling_pv`), battery cooling (`cooling_battery`), and grid AC cooling (`cooling_ac`). Split ACs are **never restricted** by dew-point protection because condensate drains via their drip pan.
* **Central A2W Hydronic Cooling & Dew-Point Guard:**
  * Computes each room's dew point from its temperature and humidity (Magnus formula; falls back to global `indoor_humidity_sensor` if a room lacks a dedicated humidity sensor).
  * Adds `a2w_dew_point_margin` (default `+2.0 °C`) to the highest room dew point and enforces the absolute minimum flow temperature (`a2w_cool_min_flow_temp`, default `14.0 °C`):
    $$T_{\text{water,safe}} = \max(T_{\text{min,flow}},\ T_{\text{dew,max}} + \Delta T_{\text{margin}})$$
  * If A2W flow temperature drops below $T_{\text{water,safe}}$, **Dew-Point Protection** pauses hydronic cooling to prevent floor condensation and mold (resumes at `+1.0 °C` recovery).
* **Automatic Radiator Circuit Isolation:** In **Devices & Rooms → Multi-Circuit Control**, each circuit has an **Allow summer cooling** (`allow_cooling`) checkbox. Leave it **OFF** for radiator circuits — in cooling mode the controller automatically closes radiator valves/relays so only fancoils or underfloor loops receive chilled water.

---

### 3.6 Manual Overrides, Mirror Thermostats & Cloud AC Protection

#### Two Wall Mirror Thermostat Modes

| Mode | How It Works | When to Use |
| :--- | :--- | :--- |
| **Follow Active Source (Hybrid / `follow_active`)** | The room's physical wall thermostat (e.g. Zigbee) always displays the true room target of whichever heat source is currently active (without AC offset, zero ping-pong). Turning the dial creates a **room-level override** that seamlessly persists across fancoil ↔ AC handoffs! | **Recommended** whenever a room has both a fancoil and a split AC sharing one wall thermostat |
| **Per-Device (`per_device`)** | Binds the mirror thermostat strictly to one specific emitter without touching other devices in the room | When each emitter has its own wall thermostat or is unassigned to a room |

* **Display-Only Child Lock (`wall_display_only`):** Shows the active target on the wall thermostat while ignoring and reverting any physical dial turns.
* **Glitch Filters:** Startup grace window (`startup_grace_sec`, default `120 s`), reconnect guard (`60 s` after `unavailable`), and min/max override bounds (`manual_override_min_temp`..`max_temp`, default `17–26 °C`) prevent false overrides from Zigbee/Wi-Fi dropouts.

#### Cloud AC ACK Guard (`ack` & `temp_ack`) & Self-Healing Turn-Off (`v1.9.6`–`v1.9.7`)

Cloud-backed ACs (e.g. AUX Cloud, Gree, Midea) often take 10–30 s to report state updates or occasionally drop a packet.

* **Self-Healing `OFF` Enforcement:** `_apply_climate` **never skips** sending `off` to a climate entity that is still physically heating, even if the previous `command_key` matches.
* **Mode (`ack`) & Temperature (`temp_ack`) Acknowledgment:** When the controller sends `off` or `set_temperature` (`20 → 22 °C`), it records whether the device confirmed it. If cloud lag causes the old mode or stale pre-command setpoint to remain visible 15–30 s later, `_detect_manual_overrides` **does not create a phantom 120-minute manual override** — it clears the applied key and cleanly retries. Genuine user edits (after acknowledgment or to a brand-new setpoint) are still detected immediately.

#### Silent Restart — Anti-Beep AC Protection (`v2.2.2`)

Most split ACs emit an audible beep on every incoming command, even when the command repeats their current state. To prevent wake-up beeps after Home Assistant restarts, three safeguards work together:

* **Idempotent State Matching & `target_temp_step` Snapping (`_apply_climate`):** Never sends commands to `unavailable` / `unknown` climate entities. Snaps desired temperatures to each device's exposed `target_temp_step` (e.g., `1.0 °C` for integer-only ACs) and silently adopts matching live states with **zero redundant service calls**. During the first 60s after boot, if mode already matches while `temperature` is still `None`, waits silently instead of blind-beeping.
* **45-Second Boot Sensor Settle Guard:** During the first 45s after startup, holds non-emergency AC flips while configured outdoor (or automatic HA `weather.*`), room, PV, or battery sensors are still initializing *(overheat and frost safety bypasses remain immediate)*.
* **Silent Fan-Mode Sync (`_apply_ac_fan_mode`):** Waits until the AC reports its live `fan_mode` attribute and treats synonym labels (e.g. `silent` / `quiet`) as already matching.
* **90-Second Startup Sensor Fault Grace (`v2.1.0`):** Suppresses transient `sensor_fault` alarms on buffer/return sensors for at least 90s after Home Assistant restarts.

#### Dynamic AC Calibration

Because split ACs measure temperature near the ceiling, they often read `2–3 °C` warmer than living height. When an external room sensor is linked, dynamic calibration compares room temperature against target every `dynamic_ac_calib_interval_min` minutes (recommended: **`10–15 min`**):
* If error exceeds `±0.6 °C`, it adjusts the dynamic offset by `±0.5 °C` (clamped to `±3.0 °C`).
* **Three retention modes:** `persist` (survives restarts and stop/start), `session` (survives stop/start, resets on HA restart), `reset_on_start` (resets to `0 °C` whenever AC turns off).
* **Automatic Pause During Boost (`v1.9.7`):** Global and per-room Boost automatically pause dynamic calibration and reset the sampling timer so temporary `+2 °C` Boost jumps never wind up persistent AC offsets.

---

### 3.7 Firing Detection, Buffer Trend & Fire Reminder

* **Buffer Trend:** Continuously computes heating/cooling rate (`°C/h`) over a rolling ~15-minute window and classifies it as **Rising** (`rising`), **Stagnating** (`stagnating`), or **Cooling** (`cooling`).
* **Firing Detection ($\Delta T$):** While hydronic heating is stopped, the controller tracks the lowest buffer temperature (`buffer_min_since_stop`). Once the buffer rises by at least `away_buffer_delta_t` (default `+2.0 °C`), it recognizes a fresh fire, immediately clears Auto-Away, and mutes the fire reminder.
* **Fire Reminder (`hybrid_heating_fire_reminder`):** Inside the configured daytime window (default `7:00–22:00`), if the buffer drops below `fire_reminder_buffer_temp` (default `45 °C`), is not rising, and either outdoor weather is cold (`< bivalent`) or a previously hot buffer is cooling (`fire_reminder_on_dying_fire`), the controller fires a `hybrid_heating_fire_reminder` HA event (at most once every 6 hours). Automatically muted during PV/battery heating or active main-buffer solar thermal charging (`fire_reminder_mute_during_solar`).

---

### 3.8 Solar Thermal Collectors & A2W Defrost Detection

#### Solar Thermal Heating & DHW Assist (`has_solar_thermal`)
Supports three hydraulic coupling layouts:
* **`main_buffer` (Coupled to Main Heating Buffer):** Charges the main buffer directly and automatically mutes the *Fire Reminder* while actively delivering solar heat (`fire_reminder_mute_during_solar`).
* **`own_buffer` (Dedicated DHW / Separate Buffer):** Monitors its own tank sensor (`solar_thermal_buffer_sensor`) and stops the collector pump at `solar_thermal_max_temp` (default `80 °C`) for overheat protection.
* **`direct` (Direct / Monitoring Mode):** Useful when a factory solar controller drives the pump and you want Home Assistant to monitor collector $\Delta T$ yield (leave `solar_thermal_pump_switch` empty).

Collector pump control uses clean $\Delta T$ hysteresis:
* **Start:** $(T_{\text{flow}} - T_{\text{return}}) \ge \text{start\_delta}$ (default `+6.0 °C`) **and** target tank `< max_temp`.
* **Stop:** $\Delta T \le \text{stop\_delta}$ (default `+2.0 °C`) **or** target tank `≥ max_temp`.

#### Automatic A2W Defrost Detection
When both `a2w_flow_sensor` and `a2w_return_sensor` are configured, the controller automatically detects an active outdoor defrost cycle during heating whenever flow temperature drops `0.5 °C` below return temperature ($T_{\text{flow}} < T_{\text{return}} - 0.5\text{ °C}$), displaying it clearly in live telemetry.


### 3.9 Pure Energy-Saving Engine (v2.0): Optimal Start/Stop, Forecasts, Weather Curve & Presence

`v2.0.0` focuses exclusively on **physical thermal efficiency and kWh conservation** — intentionally free of tariffs, spot-price APIs, or currency logic, running 100% locally in any country:

* **Self-Learning Room Physics — Optimal Start & Optimal Stop:**
  * Event-driven observation (recording only on real `≥ 0.2 °C` movements within 10–60 min windows) over a **72-hour rolling window** using weighted medians (`v2.2.0`): normalizes cooling to indoor–outdoor $\Delta T$ (`cool_rate_per_dt`) and heating to supply–room $\Delta T$ (`heat_rate_per_wdt`). Open windows, Boost, and secondary (`can_trigger_pump: false`) rooms are automatically excluded.
  * **Optimal Start (`optimal_start_enabled`):** Ahead of an upcoming scheduled turn-on or step-up (within `optimal_start_max_lead_min`), computes the exact lead time needed so the room arrives at target temperature right on time.
  * **Optimal Stop (`optimal_stop_enabled`):** Ahead of a scheduled setback or turn-off (within `optimal_stop_max_lead_min`), projects whether thermal inertia will keep the room comfortable without heating — stopping early to eliminate wasted tail-end energy.
  * **Passive Solar Gain Guard (`passive_solar_gain_guard`):** If an unheated sunny room is warming by at least `+0.25 °C / 30 min` and sits within `0.4 °C` of target, holds back re-ignition to avoid overheating.
* **PV & Weather Forecast Energy Management:**
  * **Solar Wait (`forecast_solar_wait_enabled`):** With an optional PV forecast sensor (`pv_forecast_sensor`, e.g., Forecast.Solar or Solcast, auto-converting kW to W), waits for imminent strong solar (`≥ forecast_solar_wait_watts`) when a room is only slightly below target (`≤ forecast_solar_wait_delta`).
  * **Pre-Cold Thermal Storage (`forecast_preheat_enabled`):** When weather forecast predicts freezing lows (`≤ forecast_preheat_cold_temp`) during active PV surplus, pre-charges thermal mass by `+forecast_preheat_delta` (`+0.5…+2.0 °C`).
* **Weather Compensation Heating Curve (`weather_comp_enabled` — A2W / Gas Boiler):**
  * Interpolates the lowest required hydronic water target between mild (`wc_outdoor_high → wc_flow_low`) and cold (`wc_outdoor_low → wc_flow_high`) endpoints plus room-deficit feedback (`wc_room_feedback_gain`) — boosting heat pump COP and condensing boiler efficiency. Includes a live SVG mini-chart in Settings → *Smart Energy (v2.0)*.
* **Room-Level Presence Eco Setback (`presence_sensor`):**
  * Assign any `binary_sensor.*` (PIR, mmWave, occupancy) per room on the **Devices & Rooms** tab. Once unoccupied for `presence_away_delay_min` (default `45 min`), steps the room down by `-presence_setback_delta` (`-1.5 °C`), immediately restoring comfort upon entry.
* **24-Hour Graphical Mode Timeline (`timeline_24h`):**
  * Tracks compressed mode segments (including Pump Eco standby periods) across the last 24 hours, rendered as a color-coded timeline bar directly beneath the SCADA flow diagram. From `v2.2.3`, active AC/A2W periods are broken down into 4 distinct real power-source colors — **100% Free PV** (`≥95%`), **Partial PV** (`10–94%`, PV + Battery/Grid), **Battery-only**, and **Grid Power** — with matching 60s cloud-debounced entries in the decision log.

---

### 3.10 Direct Electric (SCOP 1), Gas Convectors & SCADA Battery Powerline Sync (`v2.5.0`)

`v2.5.0` adds two dedicated heat-source subsystems while strictly respecting thermodynamic efficiency (SCOP 1 resistive vs. heat pumps vs. local gas):

#### Direct Electric Heating — SCOP 1 (`has_direct_electric`)
* **5 dedicated emitter types & SCADA vector icons:** Electric convector (`electric_convector`), electric fan heater (`fan_heater`), infrared panel (`infrared_panel`), **electric radiant heater (`radiant_heater`, `v2.4.1`)**, and heating film / mat (`heating_film`).
* **Supports both thermostatic (`climate.*`) and simple on-off (`switch.*`) heaters:** Smart plugs and relay-controlled panels do not require manually crafting a HA `generic_thermostat` — the controller regulates them directly from the room thermometer using built-in hysteresis (default `0.3 °C` on / `0.2 °C` off) and anti-chatter relay protection (`direct_electric_min_switch_sec`, default `120 s`).
* **Per-device wattage & multi-stage power (`power_watts`, `power_stages`, `power_stage_entity`, `power_sensor`):**
  * For single-stage on-off devices (e.g., a `500 W` bathroom infrared panel), simply enter the nominal wattage.
  * For multi-stage heaters, enter comma-separated wattage levels (e.g., `500, 1000, 1500`) plus an optional **stage selector entity** (`select.*`, `input_select.*`, `number.*`, `input_number.*`, or a 2-stage booster relay **`switch.*` / `input_boolean.*`** that automatically turns OFF when the heater stops) and an optional **live watt meter (`sensor.*`)** for accurate kWh analytics.
* **SCOP 1 priority, PV surplus dump-load & battery protection:**
  * Because resistive heaters have a COP of 1, they always rank behind warm buffer hydronics, heat pumps (A2W / Split AC), and gas.
  * **PV surplus dump-load (`direct_electric_pv_dump`, default: ON):** When solar surplus remains above AC demand, activates SCOP 1 heaters automatically — picking the highest power stage that fits within the remaining PV surplus.
  * **Battery-drain protection (`direct_electric_allow_battery`, default: OFF):** Prevents 1.5–2 kW resistive heaters from draining the home battery when another heat source exists in the room.
  * **4-color power-source tracking:** Active SCOP 1 heaters are fully tracked in the 24h timeline, SCADA powerline, and SQLite Analytics (**100% PV** / **Partial PV** / **Battery** / **Grid**).
* **“Frost protection only” mode (`frost_only`) & per-device frost staging/exclusion (`frost_behavior`, `v2.5.0`):** Per-device `frost_only` checkbox on *Devices & Rooms* (excludes from auto schedules & PV dump-load), paired with a frost behavior selector: **Full power (`full`)**, **Stage 1 / lowest stage (`min_stage`)** (e.g., multi-stage fan heater capped at Stage 1 during frost protection), or **Excluded (`exclude`)** — while every unit **remains manually controllable at any power stage from the Lovelace Card or SCADA room drawer** even when its schedule is always OFF.

#### Gas Convector Heating (`has_gas_convector`) — Smart & Passive (Dumb) Modes
* **Smart gas convectors (`gas_convector_entities`):** Full scheduled control for `climate.*` or relay-switched `switch.*` gas convectors with hysteresis and anti-chatter protection (`gas_convector_min_switch_sec`, default `180 s`), automatically yielding whenever a warm buffer, split AC, or PV surplus is already heating the room.
* **Passive (entity-less) heaters (`passive_gas_convectors`, `v2.4.1`–`v2.5.0`):** The *Devices & Rooms* → **🔥 Passive (Entity-less) Heaters** card is always visible without enabling extra subsystem flags, with a per-unit type selector (Gas Convector, Electric Convector, Radiant Heater, IR Panel, Fan Heater, Heating Film, Radiator):
  * **Valve-less hydronic emitter (`follow_pump`, `v2.5.0`):** For Radiator / Fancoil / Underfloor / Ceiling types, select **🔄 Follows main pump (no valve)** in the indicator dropdown — cleanly mirrors central hydronic heating on the SCADA room card without needing an extra pipe thermometer or triggering a `⚠` warning.
  * **With a heat indicator sensor:** Bind a surface/proximity thermometer (`sensor.*`, default threshold `≥ 38 °C` with `2 °C` off hysteresis) or a bimetallic/ESP switch (`binary_sensor.*`). Whenever active heat is detected, **same-room smart heaters yield to prevent double-heating**, the SCADA room badge lights up, and runtime is logged under gas hours in SQLite Analytics.
  * **Without an indicator sensor (or when `unavailable`):** Allowed to be saved, but **strictly excluded from all heating and double-heating calculations** (`unmonitored = true`), flagged in the **Configuration Health Check**, highlighted with a **dashed amber/red border and `⚠ GasConv` badge on the SCADA room card**, and displaying a **red error box + direct quick-fix button** when clicking the room card.

#### SCADA Battery Powerline & Padlock (`🔒`) Sync (`v2.3.1` → `v2.5.0`)
* The SCADA *Solar/Battery → Inverter* powerline, inverter border, and electric room branches now follow the coordinator's real `electric_power_source`. Whenever the battery is actively supplying fallback AC/A2W/SCOP 1 heating (even while voluntary battery heating is locked below `soc_start`, above `soc_stop`), the misleading orange padlock (`🔒`) disappears and the node + powerline animate in **sky blue** with a `🔋 %` pill — in 100% 4-color parity with the 24h timeline.

---

## 4. The WebUI Panel & Complete Parameter Reference (v2.0 Category Menu)

### 4.1 The 9 Tabs of the Control Panel

Click **Hybrid Heating** in the Home Assistant sidebar to open the full panel. On the left side of the top bar (next to the version button), `v2.5.1` adds the **`🤖 AI`** button (with a green/red anomaly status dot) plus two independent badges: **`🧠 ML-DB`** (active standalone numerical collection) and **`🔗 AI-LINK`** (active AI–ML bridge, OFF by default). The right side always provides the **Master Switch (`Automation: ON/OFF`)**, **Control Mode Selector** (`Auto`, `Comfort`, `Cooling`, `Paused`), global **Boost**, **Auto-Away** toggle, and **Refresh** button.

| Tab Name | Features & Capabilities |
| :--- | :--- |
| **1. Live Status (Graphical SCADA)** | **Dynamic 100% local SVG schematic** showing only your actual hardware and hydraulic couplings: animated pipe flows, stratified buffer with internal coil (`HX` drop + `kWh / °C` savings), spinning pump impeller, 4-color inverter/powerline synced with real battery discharge (`v2.5.0`), room fancoil/radiator/underfloor/AC + new **SCOP 1** and **Gas Convector** icons (dashed `⚠` warning on unmonitored passive gas convectors). **Tap-to-configure slide-over drawers** (including manual ON/OFF + stage buttons and red config-error alerts), **24-hour 4-color timeline**, and **50-line decision log**. |
| **2. Schedule (1–4 weeks)** | Independent **Winter** and **Summer** seasonal profiles (1–4 week rotation), upgraded in `v2.5.0` to **2 sub-tabs**: **📋 Master Schedule** (default for all devices, with chips showing Master vs. Custom followers) + **🎛 Per-Device Schedules** (*Use custom schedule* checkbox with safe migration preserving existing custom schedules). **Bidirectional copy** (Master ↔ Device ↔ All), **non-contiguous multi-hour click selection** (`Shift+Click` ranges, *Select all / Invert / Clear*) while retaining direct per-cell editing, plus JSON Export / Import. |
| **3. Special Days / Vacation** | Date ranges for holidays, vacations, or custom events. 3 types: *Use another cycle day* (e.g. Sunday schedule on public holidays), *Apply custom 24h template*, or *Vacation / Away* (fixed temp + optional return-day preheat hour). One-click **Add Hungarian Holidays** button. |
| **4. Custom Templates** | Create unlimited 24-hour templates (e.g., *Home Office*, *Guests*, *Christmas*). Assign to special days or activate anytime directly from the Dashboard card or `select.*_schedule_template`. |
| **5. Self-Learning** | Background passive schedule recorder (records even while Automation is paused!). Two modes: **Weekly Rotation Cycle (1 day – 4 weeks)** or **Custom 24h Template**. Live hourly preview and confirmation dialog before applying to Winter or Summer profile. |
| **6. Devices & Rooms** | Rooms (virtual room thermostats), external thermometers, humidity sensors, mirror thermostats, static offsets, hysteresis, window sensors, PV priority, **SCOP 1 wattage / multi-stage / stage entity / watt meter / `Frost-only`**, **🔥 Passive (Dumb) Gas Convectors** table, multi-circuit zone valves, and automatic **Configuration Health Check**. |
| **7. Settings (v2.0 Category Menu)** | 7-category left sidebar (*System & Wiring*, *Heat Sources & Buffer*, *Solar PV & Battery*, *Comfort & Child Lock*, *Smart Energy*, *Database Maintenance*, *Safety & Backup*), **instant live search** across all 153 parameters, **Modified Only** filter with orange dot markers & per-category reset, Core vs. collapsible **Engineering Parameters**, **4 Quick-Start System Presets**, live PV/battery & heating-curve SVG previews, plus Full Config Backup/Restore. On mobile / Companion App, an automatic **`☰` hamburger button** opens the HA sidebar, and the sidebar title syncs per user language (`Hybrid Heating` ↔ `Hibrid Fűtés`). |
| **8. How It Works & Entities** | Overview of active entities, Dry-Run toggle, mode explanation, plus **direct GitHub download & viewing links for both separate Hungarian and English User Manuals** (`v1.9.8+`). |
| **9. Analytics (`v2.3.0`–`v2.5.1`)** | Standalone local WAL-mode SQLite historical analytics (`24h / 7d / 30d / Season`), KPI cards, 100% local interactive SVG charts with toggleable legend series — including `v2.5.1` **cause markers & detailed tooltips** on the heat-exchanger drop (`hx_drop`) trend (`◆` pipe priming, `▲` pump anti-seize, `■` stagnant buffer) —, 72h Pump Eco health diagnostics, and SQLite source events feed. |

---

### 4.2 Devices, Rooms, Hysteresis & Multi-Circuit Control

The **Devices & Rooms** tab organizes your physical home into four collapsible cards:

1. **Rooms / Zones & Mirror Thermostats:**
   * Group emitters sharing the same space (e.g., `Dining Room`: `climate.dining_fancoil` + `climate.dining_ac`).
   * Assign an **external room thermometer** (used by frost protection, hysteresis, Pump Eco, and dynamic AC calibration) and optionally a **room humidity sensor** (for A2W cooling dew-point protection).
   * **Per-Room Frost Protection (`frost_enabled` / `frost_temp`, `v2.1.0`):** Individually enable/disable frost protection per room or set a custom threshold (`3.0–20.0 °C`; blank inherits global frost temperature — e.g., `8 °C` in a garage, `16 °C` in bedrooms).
   * Every configured room automatically gets a unified **Virtual Room Climate** entity (`climate.<room_name>`) in Home Assistant!
2. **Devices, Offsets, Hysteresis, Window Sensors & PV Priority:**
   * **Static Offset (`temp_offset`):** Fixed correction applied to setpoints sent to a device (e.g. `+1.0 °C`).
   * **Hysteresis (On / Off °C — Advanced View):**
     * **`0.0 / 0.0 °C`:** Device uses its own internal thermostat. **Always leave `generic_thermostat` entities at `0 / 0`** to avoid double regulation!
     * **Radiators / Underfloor (high thermal inertia):** Recommended **`On 0.5 °C / Off 0.0 °C`** (closes right at target to prevent overshoot).
     * **Wall-thermostat fancoil (with external sensor):** Recommended **`On 0.3 °C / Off 0.3 °C`**.
     * **Inverter split ACs:** Intentionally disabled to protect compressors and COP (use Offset + Dynamic AC Calibration instead).
   * **Window / Door Sensors:** Bind multiple `binary_sensor.*` entities per device; pauses after `window_open_delay_sec` if any opens, resumes after all stay closed for `window_close_delay_sec`.
   * **Pump & Preheat Trigger Permission (`can_trigger_pump`, `v2.0.6`):** Per-emitter toggle for hydronic devices (default: `ON`). When disabled (e.g., workshop, garage, utility room — *“passive rider / secondary zone”*), the room never starts the circulation pump or Pump Eco preheat on its own (and is excluded from room heat-rate learning), receiving heat only when a primary living room is already circulating water.
   * **PV Priority:** Determines the activation order of split ACs and direct electric (SCOP 1) heaters during partial solar surplus.
   * **SCOP 1 Wattage, Multi-Stage & “Frost-Only” (`v2.5.0`):** For direct electric devices, configure the emitter type (`Electric Convector` / `Fan Heater` / `Infrared Panel` / `Heating Film`), nominal wattage (W), comma-separated power stages (e.g. `500, 1000, 1500`), optional stage selector entity (`select`/`number`/`switch`), live watt sensor, and the **`❄ Frost protection only` (`frost_only`)** checkbox.
3. **Passive (Dumb) Gas Convectors (`v2.5.0`, when Gas Convector subsystem is active):**
   * Register manually operated gas convectors assigned to a room with an optional heat indicator sensor (`sensor.*` surface thermometer with custom `°C` threshold, or `binary_sensor.*` bimetallic/ESP switch). Units without a sensor can still be saved, but display an inline warning, stay excluded from heating math, and show a `⚠` warning on SCADA.
4. **Multi-Circuit Control (Advanced View or when circuits exist):**
   * Control zone valves, solenoid valves, secondary pumps, or mixing entities (`switch.*`, `valve.*`, `number.*`) with optional per-circuit return sensor, `auto_shutoff`, assigned emitters, and **Allow summer cooling** (`allow_cooling`).

---

### 4.3 System Settings Complete Parameter Reference (v2.0 Category Menu)

> *Note:* The **View** column indicates whether a setting appears in **Simple** view or **Advanced** view only.

#### Section 1 — Active Subsystems (Nothing Is Mandatory)

| UI Label | Internal Key | Default | Description |
| :--- | :--- | :--- | :--- |
| Buffer tank / solid-fuel boiler | `has_buffer` | Inferred | Enables buffer sensor, overheat dump, trend, and fire-reminder controls |
| Fancoils / hydronic heating circuits | `has_fancoils` | Inferred | Enables hydronic emitters, return-pipe guard, circulation pump, and Pump Eco |
| Split ACs / air-to-air heat pumps | `has_acs` | Inferred | Enables split ACs, bivalent backup, night fan profile, and dynamic calibration |
| Solar PV system | `has_pv` | Inferred | Enables Direct PV AC staging and A2W PV buffer superheating |
| Home battery storage | `has_battery` | Inferred | Enables SOC hysteresis, real-time depletion latch, and battery AC mode |
| Solar thermal heating | `has_solar_thermal` | `false` | Enables solar thermal $\Delta T$ pump control and yield monitoring |
| Air-to-water (A2W) central heat pump | `has_a2w_heatpump` | `false` | Enables central A2W heating, PV buffer boost, and dew-point cooling |
| Central gas heating (gas boiler) | `has_gas_boiler` | `false` | Enables central gas boiler control (direct or buffer-coupled) |
| Direct Electric Heating (SCOP 1) | `has_direct_electric` | Inferred | Enables electric convectors, fan heaters, infrared panels, and heating films (`v2.5.0`) |
| Gas Convector Heating | `has_gas_convector` | Inferred | Enables smart (`climate`/`switch`) and sensor-monitored passive gas convectors (`v2.5.0`) |

#### Section 2 — Entity Assignments

| UI Label | Internal Key | Required? | Notes |
| :--- | :--- | :--- | :--- |
| Buffer tank temperature sensor | `buffer_temp_sensor` | For buffer | Upper/main tank thermometer (`°C`) |
| Return pipe temperature sensor | `return_temp_sensor` | For fancoils | Hydronic return thermometer (`°C`); prevents cold fancoil drafts |
| Heating circulation pump switch | `pump_switch` | Optional | `switch.*` relay for the main circulation pump |
| Fancoil / hydronic thermostats | `fancoil_climates` | For hydronic | All hydronic `climate.*` emitter entities |
| AC thermostats | `ac_climates` | For ACs | All split AC `climate.*` entities |
| Direct electric heaters | `direct_electric_entities` | For SCOP 1 | All direct electric `climate.*` thermostats and `switch.*` on-off relays (`v2.5.0`) |
| Smart gas convectors | `gas_convector_entities` | For gas conv. | All smart gas convector `climate.*` or `switch.*` entities (`v2.5.0`) |
| Solar PV total power (W) | `pv_power_sensor` | For PV | Instantaneous PV generation in Watts |
| House total consumption / Load (W) | `load_power_sensor` | For PV | Inverter total house Load in Watts |
| Battery state of charge (%) | `battery_soc_sensor` | For battery | Battery SOC in `%` (monitored in real time) |
| Battery power (W) | `battery_power_sensor` | Optional | Signed battery charging/discharging Watt sensor (with `battery_power_invert_sign` for Deye/other inverters; falls back to `PV − Load` estimation, `v2.5.0`) |
| Indoor reference temperature | `indoor_temp_sensor` | Optional | If empty, automatically averages configured room thermometers |
| Indoor reference humidity (%) | `indoor_humidity_sensor` | For A2W cooling | Global fallback humidity for dew-point protection |
| Outdoor sensor or weather entity | `outdoor_temp_sensor` | Optional | If empty, defaults to `weather.forecast_home` |
| Optional presence entity | `presence_entity` | Optional | E.g. `zone.home` or `binary_sensor.anyone_home` (for Auto-Away) |
| Legacy automations to take over | `legacy_automations` | Optional | Existing `automation.*` entities disabled while controller runs |

#### Section 3 — General, Ventilation, Manual Overrides & Kids Card

| UI Label | Internal Key | Default | View | Detailed Explanation |
| :--- | :--- | :--- | :--- | :--- |
| Frost protection (min. 16 °C) | `frost_protection_temp` | `16.0 °C` | Simple | Absolute lower safety floor (hard-clamped to `≥ 16 °C` in backend) |
| Summer outdoor heating cutoff (°C) | `summer_outdoor_cutoff` | `18.0 °C` | Simple | Disables winter heating above this temp (`summer_standby`; `-1.5 °C` hysteresis) |
| Manual thermostat override duration (min) | `manual_override_minutes` | `120` | Simple | Duration to honor manual dial edits (`0` = disable override detection) |
| Window open pause delay (s) | `window_open_delay_sec` | `30` | Advanced | Ignores brief door/window openings (`0–600 s`) |
| Window close resume delay (s) | `window_close_delay_sec` | `10` | Advanced | Resumes heating after all windows stay closed for this long (`0–600 s`) |
| Startup grace window (s) | `startup_grace_sec` | `120` | Advanced | Ignores external thermostat state spikes right after HA restarts |
| Clear old manual overrides on HA restart | `clear_overrides_on_restart` | `false` (`v2.5.2`) | Advanced | Defaults to **`false`** — preserves unexpired manual thermostat overrides and active Boost across HA restarts; check to reset cleanly on reboot |
| Manual override min / max temp (°C) | `manual_override_min_temp` / `manual_override_max_temp` | `17.0` / `26.0` | Advanced | Rejects out-of-range glitch values from external thermostats |
| Permanently unlock Kids card | `kids_control_enabled` | `false` | Simple | When `false`, Kids card stays locked until enabled or unlocked via PIN |
| Kids card min / max temperature (°C) | `kids_min_temp` / `kids_max_temp` | `19.5` / `23.0` | Simple | Hard temperature band enforced in both UI and backend |
| Parental PIN code | `kids_pin` | `""` | Simple | 4–8 digit backend-verified PIN for temporary unlock on wall tablets |
| PIN unlock duration (min) | `kids_pin_unlock_min` | `15` | Advanced | Automatically re-locks the Kids card after this many minutes |
| Diagnostic entities & Recorder history | `enable_diagnostics` | `false` | Advanced | Creates optional PV coverage, stage, $\Delta T$, and safety binary sensors |

#### Section 4 — Buffer, Pump & Hydronic Settings (Including Pump Eco)

| UI Label | Internal Key | Default | View | Detailed Explanation |
| :--- | :--- | :--- | :--- | :--- |
| Buffer minimum (°C) | `buffer_min_temp` | `40.0 °C` | Simple | Below this the buffer is considered cold (`+1.5 °C` restart hysteresis when pump is off, Eco-aware) |
| Buffer overheat dump (°C) | `buffer_max_safety_temp` | `80.0 °C` | Simple | Triggers immediate emergency heat dump via all fancoils; clears at `-4.0 °C` |
| Return pipe minimum (°C) | `return_min_temp` | `30.0 °C` | Simple | Fancoils wait until return reaches this temp to prevent cold drafts |
| Auto shutoff circulation pump | `pump_auto_shutoff` | `false` | Simple | Turns pump OFF when buffer is cold or paused by solar AC mode |
| Weekly pump anti-seize (2 min) | `pump_antiseize_enabled` | `true` | Advanced | Exercises pump for 2 min at 12:00 if idle for 7 consecutive days |
| **Enable Pump Eco Mode** | `pump_eco_enabled` | `false` | Simple | Demand-based pump shutoff, stratification preservation, and lookahead preheat |
| Pre-circulation mode | `pump_eco_mode` | `auto` | Simple | `auto` (self-learning pipe constant after 3 samples) or `manual` (fixed minutes) |
| Pre-circulation lead time (min) | `pump_eco_preheat_min` | `10` | Simple | Fixed lead time in manual mode; fallback before 3 learned samples in auto mode |
| Minimum pump run time (min) | `pump_eco_min_run_min` | `10` | Advanced | Anti-short-cycle minimum run duration once started |
| Minimum pump off time (min) | `pump_eco_min_off_min` | `15` | Advanced | Anti-short-cycle rest duration (urgent demand / Boost bypasses immediately) |
| Overrun after demand ends (min) | `pump_eco_overrun_min` | `2` | Advanced | Post-circulation time before parking pump in `eco_standby` |
| Buffer tank volume (liters) (`v2.1.0`) | `buffer_volume_liters` | `500 L` | Core | Tank capacity (`50–10000 L`, e.g., `900 L`) used to convert Pump Eco saved `kWh` into equivalent buffer `°C` retained |
| Idle circulation heat loss (kW) (`v2.1.0`) | `pump_eco_idle_loss_kw` | `0.0` (Auto) | Engineering | Estimated heat lost during idle circulation (`0.0–10.0 kW`); `0.0` auto-selects `1.8 kW` for unvalved loops or `0.8 kW` for valved loops |

#### Section 5 — Solar PV & Battery Settings

| UI Label | Internal Key | Default | View | Detailed Explanation |
| :--- | :--- | :--- | :--- | :--- |
| Required PV coverage (%) | `pv_coverage_percent` | `100` | Simple | Percentage of `(house Load + starting ACs)` PV must cover. **Use `100%` for pure free solar heating!** |
| Estimated wattage per AC (W) | `ac_unit_watts` | `700` | Simple | Expected heating draw of each newly added AC (recommended: `500–700 W`) |
| Direct PV start delay (s) | `pv_start_delay_sec` | `180` | Simple | Sustained PV coverage required before starting ACs (filters brief sun breaks) |
| Direct PV stop / cloud delay (s) | `pv_stop_delay_sec` | `300` | Simple | Hold duration through passing clouds (recommended with warm buffer: `120–180 s`) |
| Battery discharge start SOC (%) | `soc_start_percent` | `35` | Simple | SOC level that unlocks battery discharge latch |
| Battery discharge stop SOC (%) | `soc_stop_percent` | `30` | Simple | Real-time latch locks battery discharge immediately upon reaching this SOC |
| Pause fancoils during PV/battery AC mode | `solar_pauses_fancoil` | `true` | Simple | Pauses fancoils in solar-heated rooms to preserve buffer heat |
| Warm buffer priority over battery AC | `buffer_priority_over_battery` | `true` | Simple | Returns to warm buffer when PV fades instead of draining the battery on ACs |
| Partial solar staging | `pv_allow_partial_staging` | `true` | Simple | Allows 1–2 ACs to run on 100% PV while remaining rooms stay on the warm buffer |
| Wait for start SOC before Direct PV after depletion | `pv_wait_battery_recharge` | `true` | Simple | Holds Direct PV off after hitting `soc_stop` until battery recharges to `soc_start` |
| Defrost guard: keep warm buffer in severe cold | `solar_pause_min_outdoor_enabled` | `true` | Simple | Avoids icy AC defrost peaks while a warm buffer is available |
| Defrost guard lower outdoor threshold (°C) | `solar_pause_min_outdoor_temp` | `-5.0 °C` | Simple | Below this temp with a warm buffer, skips PV/battery AC handoff (PV charges battery) |

#### Section 6 — AC, Bivalent & Auto-Away Settings

| UI Label | Internal Key | Default | View | Detailed Explanation |
| :--- | :--- | :--- | :--- | :--- |
| AC startup stagger delay (s) | `ac_stagger_sec` | `7` | Advanced | Delay between starting multiple ACs to avoid inverter surge peaks |
| Outdoor bivalent threshold (°C) | `outdoor_bivalent_temp` | `0.0 °C` | Simple | Above: Bivalent Comfort (or Mild source priority); below: Min-Temp Fallback (or Cold priority) |
| Minimum indoor temperature guarantee (°C) | `indoor_min_temp` | `20.0 °C` | Simple | Continuous AC fallback floor (`min(schedule, indoor_min_temp)`) when buffer is cold in freezing weather |
| AC minimum run time (min) | `ac_min_run_minutes` | `15` | Advanced | Compressor protection: minimum ON time before normal turn-off (overridden by emergencies) |
| AC minimum off time (min) | `ac_min_off_minutes` | `10` | Advanced | Compressor protection: minimum OFF rest duration before restart |
| Auto-Away start hour | `away_start_hour` | `17` | Advanced | Hour after which Auto-Away may engage if no fire was lit and nobody is home |
| Firing detection buffer $\Delta T$ (+°C) | `away_buffer_delta_t` | `2.0 °C` | Advanced | Buffer rise that immediately cancels Auto-Away and mutes fire reminder |
| Auto-Away AC target (°C) | `ac_away_target_temp` | `17.0 °C` | Advanced | Eco setback target during Auto-Away (capped at schedule target) |
| Auto-Away only below bivalent point | `away_only_below_bivalent` | `false` | Advanced | Prevents Auto-Away setback during mild weather |

#### Section 7 — Calibration, Night Fan, Boost, Fire Reminder & Takeover

| UI Label | Internal Key | Default | View | Detailed Explanation |
| :--- | :--- | :--- | :--- | :--- |
| Dynamic AC calibration | `dynamic_ac_calibration` | `false` | Simple | Automatically trims AC offset (up to `±3.0 °C`) using external room thermometers (pauses during Boost!) |
| Calibration retention mode | `dynamic_ac_calib_mode` | `persist` | Advanced | `persist` (permanent), `session` (until HA restart), `reset_on_start` (resets on AC stop) |
| Calibration sampling interval (min) | `dynamic_ac_calib_interval_min` | `5` | Advanced | How often a `±0.5 °C` step may occur (`10–15 min` recommended for smooth convergence) |
| Enable quiet / night fan profile | `night_fan_enabled` | `false` | Advanced | Switches AC fan mode to quiet during sleeping hours |
| Night fan start / end hour | `night_fan_start_hour` / `night_fan_end_hour` | `21` / `7` | Advanced | Quiet schedule window |
| Night / day fan mode | `night_fan_mode` / `day_fan_mode` | `quiet` / `auto` | Advanced | Fan mode names supported by your AC integration (e.g. `low` / `auto`) |
| Boost duration (min) | `boost_minutes` | `60` | Simple | Default length for global and per-room Boost |
| Boost heating / cooling delta (°C) | `boost_delta_temp` / `boost_cool_delta_temp` | `+2.0` / `-1.0` | Simple | Temporary setpoint shift during Boost |
| Run both fancoil AND AC during Boost | `boost_dual_source` | `true` | Simple | **ON:** maximum fast warm-up using both sources. **OFF:** hydronic only when buffer is warm |
| Fire reminder + buffer threshold (°C) | `fire_reminder_enabled` / `fire_reminder_buffer_temp` | `true` / `45.0 °C` | Simple | Emits `hybrid_heating_fire_reminder` event when buffer cools below threshold |
| Fire reminder active window (hour) | `fire_reminder_start_hour` / `fire_reminder_end_hour` | `7` / `22` | Advanced | Suppresses overnight notifications |
| Mute reminder during PV / battery / solar | `fire_reminder_mute_during_solar` | `true` | Advanced | Stays quiet when solar/battery/solar-thermal is supplying heat |
| Warn on dying fire in mild weather too | `fire_reminder_on_dying_fire` | `true` | Advanced | Alerts even above bivalent temp if a previously hot buffer is cooling |
| Restore legacy automations on pause | `restore_legacy_on_pause` | `true` | Advanced | Automatically re-enables taken-over automations when paused |
| Native HA master switch OFF behavior | `pause_behavior` | `pause_only` | Advanced | Action when `switch.*_automation_enabled` turns OFF: `pause_only`, `restore_snapshot`, or `all_off` |
| Dry-Run (Shadow) mode | `dry_run_mode` | `false` | Simple | Full decision simulation without sending device commands |

#### Section 8 — Solar Thermal, A2W Heat Pump, Gas Boiler & Priorities

| UI Label | Internal Key | Default | Detailed Explanation |
| :--- | :--- | :--- | :--- |
| Solar thermal coupling + entities | `solar_thermal_coupling`, `solar_thermal_flow_sensor`, `solar_thermal_return_sensor`, `solar_thermal_pump_switch`, `solar_thermal_buffer_sensor` | `main_buffer` | `main_buffer`, `own_buffer`, or `direct` hydraulic layout |
| Solar thermal start/stop $\Delta T$ & max °C | `solar_thermal_start_delta` / `solar_thermal_stop_delta` / `solar_thermal_max_temp` | `6.0` / `2.0` / `80.0` | Pump starts at $\Delta T \ge 6 °C$, stops at $\le 2 °C$ or `80 °C` tank limit |
| A2W heat pump coupling + entities | `a2w_coupling`, `a2w_climate`, `a2w_switch`, `a2w_flow_sensor`, `a2w_return_sensor`, `a2w_buffer_sensor`, `a2w_power_sensor` | `direct` | `direct` (bufferless), `main_buffer` (shared), `own_buffer` (dedicated tank) |
| A2W lower bivalent outdoor cutoff (°C) | `a2w_bivalent_temp` | `-5.0 °C` | Below this temp, A2W becomes unavailable and heating hands off to next source (e.g. gas) |
| A2W buffer target temperature (°C) | `a2w_buffer_target_temp` | `45.0 °C` | Buffer charge target when buffer-coupled (restarts at `-3 °C` hysteresis) |
| A2W PV buffer superheat boost (+°C) | `a2w_pv_boost_delta` | `+5.0 °C` | When PV coverage `≥ pv_coverage_percent` and `PV ≥ 600 W`, superheats buffer as thermal storage (capped at `65 °C` / `buf_max - 5 °C`) |
| Gas boiler coupling + entities | `gas_coupling`, `gas_boiler_climate`, `gas_boiler_switch`, `gas_flow_sensor`, `gas_return_sensor`, `gas_buffer_sensor` | `direct` | OpenTherm/smart `climate.*` and/or enable relay/3-way valve `switch.*` |
| Gas buffer start / stop temps (°C) | `gas_buffer_min_temp` / `gas_buffer_max_temp` | `45.0` / `55.0 °C` | Starts boiler at `≤ min`, stops at `≥ max` when buffer-coupled |
| Mild-weather source priority | `heating_priority_mild` | `buffer_a2w_ac_gas` | Source order when `T_outdoor ≥ outdoor_bivalent_temp` (4 presets) |
| Cold-weather source priority | `heating_priority_cold` | `buffer_gas_a2w_ac` | Source order when `T_outdoor < outdoor_bivalent_temp` (4 presets) |

#### Section 9 — Summer HVAC Cooling & A2W Dew-Point Guard

| UI Label | Internal Key | Default | Detailed Explanation |
| :--- | :--- | :--- | :--- |
| Automatic summer HVAC cooling | `auto_summer_cooling` | `false` | Automatically starts cooling in Summer profile when outdoor weather gets hot |
| Auto summer cooling start temp (°C) | `cooling_outdoor_start_temp` | `24.0 °C` | Activates cooling above this outdoor temp (`-1.5 °C` hysteresis to stop) |
| Allow A2W for summer cooling | `a2w_cooling_enabled` | `true` | Enables central hydronic cooling with the A2W heat pump |
| A2W cooling absolute min. flow temp (°C) | `a2w_cool_min_flow_temp` | `14.0 °C` | Never allows chilled flow water colder than this limit |
| A2W dew-point safety margin (+°C) | `a2w_dew_point_margin` | `+2.0 °C` | Keeps hydronic cooling water above the highest room dew point (does not restrict split ACs) |

---

#### Section 10 (`v2.0.0`) — Smart Energy Saving (Optimal Start/Stop, Forecasts, Weather Curve)

| UI Label | Internal Key | Default | View | Detailed Explanation |
| :--- | :--- | :--- | :--- | :--- |
| Optimal Start (self-learning pre-heat) | `optimal_start_enabled` | `false` | Core | Uses each room's learned heating rate to pre-heat in time for scheduled step-ups |
| Optimal Start max lead time (min) | `optimal_start_max_lead_min` | `90` | Core | Maximum minutes ahead of schedule Optimal Start may begin (`10–180 min`) |
| Optimal Stop (coast-down on inertia) | `optimal_stop_enabled` | `false` | Core | Stops heating early before setbacks when thermal inertia keeps the room comfortable |
| Optimal Stop max coast window (min) | `optimal_stop_max_lead_min` | `60` | Core | Maximum coast-down window before setback (`5–120 min`) |
| Passive solar gain guard | `passive_solar_gain_guard` | `false` | Core | Holds back heating when an unheated sunny room warms `≥ +0.25 °C / 30 min` near target |
| PV forecast sensor (optional) | `pv_forecast_sensor` | `null` | Core | Forecast.Solar / Solcast power sensor (W or kW, auto-converted to W) |
| Solar wait ahead of imminent PV | `forecast_solar_wait_enabled` | `false` | Core | Waits for imminent strong solar when room deficit is tiny |
| Expected PV threshold for wait (W) | `forecast_solar_wait_watts` | `1200 W` | Engineering | Minimum forecasted PV required to trigger solar wait (`300–15000 W`) |
| Max allowed deficit while waiting (°C) | `forecast_solar_wait_delta` | `0.5 °C` | Engineering | Above this room deficit, heats immediately without waiting (`0.2–2.0 °C`) |
| Pre-cold thermal storage from PV | `forecast_preheat_enabled` | `false` | Core | Stores excess PV into room thermal mass before forecasted freezing nights |
| Forecasted cold-snap threshold (°C) | `forecast_preheat_cold_temp` | `-2.0 °C` | Engineering | Outdoor forecast minimum below which pre-storage activates (`-20…+10 °C`) |
| Thermal pre-charge boost (+°C) | `forecast_preheat_delta` | `+0.5 °C` | Engineering | Temporary room setpoint boost during PV surplus (`0.5–2.0 °C`) |
| Weather Compensation heating curve | `weather_comp_enabled` | `false` | Core | Dynamically computes optimal A2W / gas water target from outdoor temp (live SVG chart) |
| Mild curve endpoint — outdoor / min flow (°C) | `wc_outdoor_high` / `wc_flow_low` | `15.0` / `30.0 °C` | Core | Lowest flow/buffer target in mild outdoor weather |
| Cold curve endpoint — outdoor / max flow (°C) | `wc_outdoor_low` / `wc_flow_high` | `-10.0` / `48.0 °C` | Core | Highest flow/buffer target in deep winter frost |
| Room deficit feedback gain (°C/°C) | `wc_room_feedback_gain` | `1.0` | Engineering | Gently trims water target upward (up to `+5 °C`) when rooms lag (`0–4`) |
| Central manifold flow thermometer (`v2.0.2`) | `flow_temp_sensor` | `null` | Core | Optional manifold supply thermometer — real loop $\Delta T$, buffer coil drop on SCADA pipe, and fast circulation fault detection |
| Cold-start buffer margin (`v2.0.2`) | `pump_cold_start_margin` | `+3.0 °C` | Engineering | Headroom above `buffer_min_temp` before starting `pipe_priming` from a cold buffer (active ACs/backup stay on until clean handover, eliminating warm-up dead-time) |
| Proof-of-heat / circulation timeout (`v2.0.2`) | `source_fault_timeout_min` | `12 min` | Engineering | Quarantines a silent faulted source (A2W/gas/pump) for 30 min and switches to backup if no heat output occurs (`0` = disabled) |
| Minimum source dwell time (`v2.0.2`) | `source_min_dwell_min` | `15 min` | Engineering | Anti-flap hold time between healthy hydronic sources (paired with `+1.5 °C` bivalent hysteresis); bypassed on faults, overheat, frost, or Boost |
| Per-valve individual opening delays (`v2.0.2`, Devices & Rooms tab) | `valve_open_delay_sec` / `isolation_valve_delay_sec` | `10 s` | Circuit / Emitter | Each zone valve & emitter TRV has its own opening time (`0–300 s`) with exact `call_later` wake-up: parallel loops start as soon as the fastest open path is ready, series loops wait `max(circuit, TRV)` |

#### Section 11 (`v2.3.0`–`v2.5.1`) — Direct Electric (SCOP 1), Gas Convectors, Analytics Database & Standalone ML-DB / AI–ML Bridge

| UI Label | Internal Key | Default | View | Detailed Explanation |
| :--- | :--- | :--- | :--- | :--- |
| SCOP 1 default unit wattage (W) | `direct_electric_unit_watts` | `1500 W` | Core | Fallback nominal power when a direct electric heater has no per-device wattage on the *Devices* tab (`100–15000 W`) |
| Use SCOP 1 heaters on PV surplus (dump-load) | `direct_electric_pv_dump` | `true` | Core | Uses excess solar power above AC demand to run SCOP 1 heaters at the highest fitting stage |
| Allow SCOP 1 heaters on battery power | `direct_electric_allow_battery` | `false` | Core | Disabled by default to stop low-efficiency (SCOP 1) heaters from draining the battery when other sources exist |
| SCOP 1 relay min switch interval (sec) | `direct_electric_min_switch_sec` | `120 s` | Engineering | Anti-chatter delay between on/off relay transitions (`0–600 s`) |
| Passive gas convector default heat threshold (°C) | `gas_convector_heat_threshold` | `38.0 °C` | Core | Surface thermometer threshold above which a manual gas convector is considered heating (`2 °C` off hysteresis, `25–90 °C`) |
| Smart gas convector relay min switch interval (sec) | `gas_convector_min_switch_sec` | `180 s` | Engineering | Anti-chatter delay for relay-switched smart gas convectors (`0–900 s`) |
| Analytics data retention (days) | `analytics_retention_days` | `180 days` | Core (Database) | Automatic daily cleanup limit for the local SQLite `analytics.db` (`0` = unlimited retention, `0–3650 days`) |
| Standalone ML database builder (`v2.5.1`) | `ml_collector_enabled` | `false` | Topbar `AI` modal | **`OFF` by default**; when enabled, non-blocking pure numerical collector writing to standalone `hybrid_heating_ml.db` (Schema v2) + ML-side anomaly flagging |
| AI–ML provider layer (`v2.5.1`) | `ai_ml_provider` | `none` | Topbar `AI` modal | `none` (passive) / `local_http` (compact `HH-VEC` vector protocol) / `gemini_api` (anonymized `HH-CTX` context + strict JSON output) |
| AI endpoint URL (`v2.5.1`) | `ai_ml_endpoint_url` | `""` | Topbar `AI` modal | Local LAN AI server URL (e.g. `http://192.168.1.50:8080`; empty = `no_endpoint`, zero network calls) |
| AI model ID (`v2.5.1`) | `ai_ml_model` | `""` | Topbar `AI` modal | Model identifier (e.g. `gemini-2.5-flash` or local model tag) |
| AI API Key / Token (`v2.5.1`) | `ai_ml_api_key` | `""` | Topbar `AI` modal | Optional bearer token / Gemini API key (masked in UI, automatically stripped from all backup exports) |
| AI poll interval (`v2.5.1`) | `ai_ml_poll_interval_min` | `60 min` | Topbar `AI` modal | Throttled query cadence (`10–1440 min`) to save network & API tokens |
| ML sampling interval (`v2.5.1`) | `ml_sample_interval_sec` | `600 s` | Topbar `AI` modal | Numerical grid cadence: `600 s` (10 min, default) or `300 s` (5 min) |
| ML-DB retention (days) (`v2.5.1`) | `ml_retention_days` | `365 days` | Topbar `AI` modal | Automatic rolling retention for `hybrid_heating_ml.db` samples and interventions (`7–3650 days`) |
| AI–ML communication bridge (`v2.5.1`) | `ai_ml_link_enabled` | `false` | Topbar `AI` modal | **`OFF` by default**; never blocks live heating control, gating future external AI proposals only when enabled |
| AI–ML bridge mode (`v2.5.1`) | `ai_ml_bridge_mode` | `shadow_only` | Topbar `AI` modal | `off` / `shadow_only` (observation logging only) / `advisory` (deterministic ML bounds gate & quarantine) |
| Require review on anomaly (`v2.5.1`) | `ai_ml_require_review` | `true` | Topbar `AI` modal | Holds out-of-bounds proposals and ML anomalies in `pending_review` quarantine (excluded from training) |
| HA notification on anomaly (`v2.5.1`) | `ai_ml_notify_review` | `true` | Topbar `AI` modal | Fires a Home Assistant `persistent_notification` whenever a new ML/AI anomaly enters `pending_review` |

##### Standalone ML Database (`hybrid_heating_ml.db`) & Topbar `🤖 AI` Anomaly Review (`v2.5.1`)

* **100% Non-Blocking Collection (Schema v2, Default `OFF`):** On fresh installs, both `ml_collector_enabled` and `ai_ml_link_enabled` start OFF. When enabled, a background WAL-mode SQLite store populates 5 protocol-native tables: `ml_target_map` (stable anonymized `target_idx ↔ entity_id`), `ml_samples` (`proto_ver`, `feature_sig`, positional `x_vec_json` + named columns), `ml_interventions` (closed `op_code`), `ai_proposal_reviews` (`req_id`, `provider`, `op_code`, `reason_id`, `synced_to_ai`), and `ai_sync_state` (independent per-provider cursors).
* **Closed-Vocabulary Symmetric `op_code` (`0–5`) Protocol (Dual Layer):** The ML layer owns the vocabulary (`0=NOOP`, `1=AC_OFFSET`, `2=PREHEAT_LEAD`, `3=PV_STORAGE`, `4=BIVALENT_BIAS`, `5=FLAG_ANOMALY`). `local_http` exchanges ultra-compact `HH-VEC` arrays (`/health`, `/infer`, `/sync`), while `gemini_api` sends anonymized `HH-CTX` summaries with zero raw entity IDs and enforces the exact same JSON op response — validated by one single deterministic ML gate (`proto_ver`, `req_id`, `ttl`, physical bounds). 4-state link monitoring (`disabled` / `no_endpoint` / `offline` with silent 5-min backoff / `online`) never blocks live heating.
* **ML-Side Anomaly Detection & Quarantine:** Even with the AI–ML bridge OFF, physical breaks (`buffer_priming_stalled`, `hx_drop_spike`, mild-weather AC saturation, sustained AC power drift, rapid room cooling while heating) are recorded with `source = 'ml'` in `pending_review` so abnormal intervals never pollute future model training.
* **Topbar `🤖 AI` Modal:** Toggle the `AI–ML` bridge and `ML-DB` collector in one place, inspect live status cards for both `analytics.db` and `hybrid_heating_ml.db` (size, rows, last sample), and click the **green/red anomaly banner** to open the two-tab (**Pending Review / Approved**) review list. Each item can be **approved** (releasing training quarantine) or **labeled** with a physical cause (*AC Swap*, *Open Window / Draft*, *Sensor Fault*, *Manual Override*, *Other*; confirming *AC Swap* cleanly resets learned profiles).

### 4.4 Using the Self-Learning Schedule Recorder Step by Step

If you do not want to manually click through a multi-week schedule — or want to capture habits from an existing thermostat setup — use the **Self-Learning** tab:

1. **Choose the recording target:**
   * **Weekly Rotation Cycle (1–4 weeks):** Record for `1 day`, `1 week`, `2 weeks`, `3 weeks`, or `4 weeks` — ideal for rotating shift schedules.
   * **Custom 24h Template:** Captures a single 24-hour daily profile (e.g., *Weekend* or *Home Office*) and saves it under your chosen name in **Custom Templates**.
2. **Pick the target seasonal profile** (*Winter* or *Summer*) and click **Start Recording**.
3. **Passive observation (works even while Automation is paused!):** Every 30 seconds the recorder samples every registered thermostat's mode and target temperature — **even if the Hybrid Heating master switch is OFF** (or in Dry-Run). Window-open pauses are automatically filtered out, and dominant hourly modes/temperatures appear in the live preview.
4. **Apply to your schedule:** When recording finishes (or anytime after clicking **Stop Recording**), review the hourly preview and click **Apply** (a confirmation prompt protects against accidental overwrites).
   * **Update only sampled slots (recommended, ON by default):** Writes only hours that actually received samples and leaves unsampled hours untouched.
   * **Unchecked:** Sets unsampled cycle hours to `OFF` (or carries forward the last known slot in template mode).

---

## 5. Built-In Lovelace Dashboard Card (Pro / Family / Kids)

The integration auto-registers **`custom:hybrid-heating-card`** (featuring instant `0s` live `hass.states` room/device sync and `2.5s` post-command backend refresh since `v2.4.1`) with a full Visual UI Editor and three tailored display modes:

| Card Mode (`card_mode`) | Target Audience | Key Features |
| :--- | :--- | :--- |
| **`pro`** | Admin / phone / engineering dashboard | Full live telemetry tiles, mode controls, template/season selector, optional Pump Eco card, per-room sliders & Boost, direct link to full control panel |
| **`family`** | Household members / wall tablets | Clean, oversized **270° touch circular thermostats** per room (drag dial + big `+`/`−` buttons, room temp & humidity, optional Boost) |
| **`kids`** | Kids' room wall tablet | Friendly, colorful large-slider UI clamped to a safe temperature band (`19.5–23.0 °C`), protected by **parental lock + 4–8 digit backend-verified PIN** |

### Complete YAML Options

| Option | Type | Default | Description |
| :--- | :--- | :--- | :--- |
| `card_mode` | `string` | `"pro"` | `"pro"`, `"family"`, or `"kids"` |
| `title` | `string` | `""` | Custom card title (defaults to "Hybrid Heating") |
| `compact` | `boolean` | `false` | Denser layout for smaller displays |
| `show_header` | `boolean` | `true` | Show header (icon, title, active mode badge) |
| `show_eco_badge` | `boolean` | `true` | Show Pump Eco status badge / toggle in header |
| `show_controls` | `boolean` | `true` | Auto / Comfort / Cooling / Pause + Boost bar |
| `show_eco_pump` | `boolean` | `false` | Detailed Pump Eco block (`v2.2.0`: 72h samples, `k`, `HX` drop, `ΔT_out`, depletion latch & `kWh / °C` savings) |
| `show_schedule_selector` | `boolean` | `true` | Active schedule / 24h template + Winter/Summer selector |
| `show_telemetry` | `boolean` | `true` | Live sensor tiles (buffer, PV, battery, temps) |
| `show_rooms` | `boolean` | `true` | Show rooms section |
| `show_sliders` | `boolean` | `true` | Show room sliders (`pro` mode) |
| `show_aux_heaters` | `boolean` | `true` | **Electric & Gas Convector Quick Control** block (`v2.5.0`): one-click `⏻ ON/OFF`, thermostat, `500 W / 1000 W / 1500 W` stage buttons & override timer (hidden in Kids mode) |
| `show_standalone` | `boolean` | `true` | Show unassigned standalone devices |
| `show_panel_link` | `boolean` | `true` | "Full controller ↗" link button in header |
| `room_ids` | `list` | `[]` | Filter to specific room IDs (empty = show all rooms) |
| `section_order` | `list` | `["controls", "schedule", "eco_pump", "telemetry", "rooms", "aux_heaters", "standalone"]` | Display order of card sections |

### Sample YAML for All Three Card Modes

**1. Pro Card (full monitoring with Pump Eco block):**
```yaml
type: custom:hybrid-heating-card
card_mode: pro
title: Hybrid Heating Controller
show_eco_pump: true
show_telemetry: true
show_controls: true
show_schedule_selector: true
```

**2. Family Wall Tablet Card (clean circular touch thermostats only):**
```yaml
type: custom:hybrid-heating-card
card_mode: family
show_header: false
show_controls: false
show_schedule_selector: false
show_telemetry: false
show_rooms: true
```

**3. Kids' Room Wall Tablet Card (single room, PIN-protected):**
```yaml
type: custom:hybrid-heating-card
card_mode: kids
title: Kids Room
room_ids:
  - kids_room
show_panel_link: false
```

### 5.1 Wall Tablet / Kiosk Tips & Finding `room_ids`

* **Dedicated Wall Dashboards (`family` & `kids`):** Create a dedicated Home Assistant dashboard (e.g., *Wall Thermostat*) containing only the `family` card, and a separate one for a child's room with only the `kids` card (`show_panel_link: false`). On Android wall tablets, run **Home Assistant Companion App** or **Fully Kiosk Browser** in full-screen kiosk mode for a native smart-thermostat feel.
* **How to find exact `room_ids` values:**
  1. **Via the Visual Editor (easiest):** Open the card's visual editor and simply check the rooms you want under *Filter rooms* — the YAML updates automatically.
  2. **For manual YAML:** Open **Developer Tools → States**, locate your room's virtual climate entity (e.g., `climate.hybrid_heating_kids_room`), and copy the exact value of its **`room_id`** attribute.

---

## 6. Home Assistant Entities, Events & Ready-to-Use Automations

### 6.1 Default Entities

Depending on your enabled subsystems, the integration automatically creates these Recorder-friendly entities:

| Platform | Translation Key | Default Name (EN) | Role & Key Attributes |
| :--- | :--- | :--- | :--- |
| `switch` | `automation_enabled` | Automation | Master enable switch (OFF uses configured `pause_behavior`) |
| `switch` | `auto_away_enabled` | Auto-Away | Toggle Auto-Away setback mode |
| `switch` | `pump_eco_enabled` | Pump Eco Mode | Toggle Pump Eco mode from automations or dashboards |
| `switch` | `kids_control_enabled` | Kids Card Control | Toggle parental lock for Kids mode dashboard cards |
| `select` | `control_mode` | Heating Control Mode | Mode selector (`automatic`, `comfort`, `cooling`, `paused`) |
| `select` | `season_profile` | Seasonal Schedule | Active profile (`winter`, `summer`) |
| `select` | `schedule_template` | Active Heating Schedule | Instant switch between `Normal schedule` and custom 24h templates |
| `sensor` | `operating_mode` | Operating Mode | One of the 20 canonical modes. **Key attributes:** `battery_can_discharge`, `battery_heating_active`, `pure_pv_active`, `fancoil_active`, `mode_reason`, `sensor_fault`, `manual_override_count` |
| `sensor` | `system_summary` | Heating System Summary | Overview sensor. **Key attributes:** `buffer_temp`, `buffer_trend`, `return_temp`, `indoor_temp`, `outdoor_temp`, `pv_watts`, `load_watts`, `soc`, `pump_running`, `a2w_active`, `gas_active`, `solar_thermal_active`, `dew_point_guard_active`, `buffer_overheat`, `frost_any_active`, `sensor_fault` |
| `sensor` | `pv_runtime` / `pv_energy_estimate` | PV Runtime / Energy | *(If PV enabled)* Cumulative PV heating hours (`h`) and estimated energy (`kWh`, `TOTAL_INCREASING`) |
| `sensor` | `battery_runtime` / `battery_energy_estimate` | Battery Runtime / Energy | *(If Battery enabled)* Cumulative battery heating hours (`h`) and estimated energy (`kWh`, `TOTAL_INCREASING`) |
| `binary_sensor` | `away_active` | Away Active | `on` while Auto-Away is active |
| `climate` | `room_<id>` *(1 per room)* | Room Name | **Virtual Room Thermostat** — unified setpoint/mode control across all emitters in the room (`room_id`, `active_heat_source`, `dew_point` attributes; works with Google Home / HomeKit) |

### 6.2 Optional Diagnostic Entities

Created only when **Diagnostic entities & Recorder history** (`enable_diagnostics: true`) is enabled in Section 3 (cleanly removed when disabled):

* `sensor`: `pv_coverage` (`%`), `pv_ac_stage` (active PV AC count), `buffer_delta_t` (`°C`)
* `binary_sensor`: `frost_active` (frost protection active), `buffer_overheat` (buffer overheat dump active)

> **Tip:** `buffer_overheat`, `frost_any_active`, `sensor_fault`, and `battery_can_discharge` are **always accessible even with diagnostics disabled** via the attributes of `operating_mode` and `system_summary`!

---

### 6.3 Ready-to-Use Home Assistant Automation & Alert Recipes

> **Check your exact `entity_id`s:** Entity IDs depend on your Home Assistant language at install time (e.g. `sensor.hybrid_heating_operating_mode` and `sensor.hybrid_heating_heating_system_summary`). After pasting, verify your entity IDs under **Developer Tools → States** and replace `notify.mobile_app_my_phone` with your phone's notification service.

#### 6.3.1 Fire Reminder Mobile Notification (`hybrid_heating_fire_reminder`)

Fired automatically when the buffer cools below threshold inside your daytime window (max once every 6 hours, muted during PV/solar heating):

```yaml
alias: "Hybrid Heating — Fire Reminder Notification"
mode: single
triggers:
  - trigger: event
    event_type: hybrid_heating_fire_reminder
actions:
  - action: notify.mobile_app_my_phone
    data:
      title: "🔥 Time to Light / Reload the Boiler!"
      message: >
        {% set why = 'fire is dying down' if trigger.event.data.reason == 'dying_fire' else 'cold outdoor weather' %}
        Buffer cooled to {{ trigger.event.data.buffer_temp }} °C ({{ why }}).
        Outdoor: {{ trigger.event.data.outdoor_temp }} °C, Indoor: {{ trigger.event.data.indoor_temp }} °C.
```

#### 6.3.2 Battery Depleted (Latch Locked) & Recharged Alert

Tracks the `v1.9.4+` real-time depletion latch via the `battery_can_discharge` attribute (`true → false` on hitting `soc_stop`, `false → true` on reaching `soc_start`) — zero +1% bounce spam!

```yaml
alias: "Hybrid Heating — Battery Depleted / Recharged Alert"
mode: queued
triggers:
  - id: depleted
    trigger: state
    entity_id: sensor.hybrid_heating_operating_mode
    attribute: battery_can_discharge
    from: true
    to: false
  - id: recharged
    trigger: state
    entity_id: sensor.hybrid_heating_operating_mode
    attribute: battery_can_discharge
    from: false
    to: true
actions:
  - choose:
      - conditions:
          - condition: trigger
            id: depleted
        sequence:
          - action: notify.mobile_app_my_phone
            data:
              title: "🪫 Battery Depleted — Discharge Locked"
              message: >
                Battery reached stop threshold ({{ state_attr('sensor.hybrid_heating_heating_system_summary', 'soc') }}%).
                Battery heating is locked until recharge SOC is reached.
      - conditions:
          - condition: trigger
            id: recharged
        sequence:
          - action: notify.mobile_app_my_phone
            data:
              title: "🔋 Battery Recharged — Ready Again"
              message: >
                Battery reached start threshold ({{ state_attr('sensor.hybrid_heating_heating_system_summary', 'soc') }}%).
```

#### 6.3.3 Notification When Switching to Battery Heating

```yaml
alias: "Hybrid Heating — Battery Heating Started"
mode: single
triggers:
  - trigger: state
    entity_id: sensor.hybrid_heating_operating_mode
    to: "battery_heating"
    for:
      seconds: 30
actions:
  - action: notify.mobile_app_my_phone
    data:
      title: "🔋 Battery AC Heating Active"
      message: >
        Split ACs are now heating from the home battery.
        Battery: {{ state_attr('sensor.hybrid_heating_heating_system_summary', 'soc') }}%,
        Indoor: {{ state_attr('sensor.hybrid_heating_heating_system_summary', 'indoor_temp') }} °C.
```

#### 6.3.4 Notification When Switching to Gas Boiler

Ideal for A2W + gas (or AC + gas) hybrids when you want to know the moment the gas boiler takes over:

```yaml
alias: "Hybrid Heating — Switched to Gas Boiler"
mode: single
triggers:
  - trigger: state
    entity_id: sensor.hybrid_heating_operating_mode
    to: "gas_heating"
    for:
      seconds: 30
actions:
  - action: notify.mobile_app_my_phone
    data:
      title: "🔥 Gas Boiler Took Over Heating"
      message: >
        System switched to Gas Boiler mode.
        Outdoor: {{ state_attr('sensor.hybrid_heating_heating_system_summary', 'outdoor_temp') }} °C,
        Buffer: {{ state_attr('sensor.hybrid_heating_heating_system_summary', 'buffer_temp') }} °C.
```

#### 6.3.5 Universal Heat-Source Switch Notifier (All Major Modes in One)

A single automation that sends a clean human-readable alert whenever the active heat source changes (remove any modes from `to:` that you do not need alerts for):

```yaml
alias: "Hybrid Heating — Operating Mode Change Alert"
mode: queued
triggers:
  - trigger: state
    entity_id: sensor.hybrid_heating_operating_mode
    to:
      - "pure_pv_heating"
      - "battery_heating"
      - "fancoil_heating"
      - "a2w_heating"
      - "a2w_pv_buffer_heating"
      - "gas_heating"
      - "bivalent_comfort_heating"
      - "min_temp_fallback_heating"
    for:
      seconds: 30
actions:
  - action: notify.mobile_app_my_phone
    data:
      title: "🏠 Heating Source Changed"
      message: >
        {% set labels = {
          'pure_pv_heating': '☀️ Direct PV Free Heating',
          'battery_heating': '🔋 Battery AC Heating',
          'fancoil_heating': '🪵 Buffer + Fancoil Heating',
          'a2w_heating': '♨️ A2W Heat Pump Heating',
          'a2w_pv_buffer_heating': '☀️ A2W PV Buffer Superheating',
          'gas_heating': '🔥 Gas Boiler Heating',
          'bivalent_comfort_heating': '❄️ AC Comfort Backup (Cold Buffer)',
          'min_temp_fallback_heating': '🧊 AC Min-Temp Fallback Heating'
        } %}
        Active mode: {{ labels.get(trigger.to_state.state, trigger.to_state.state) }}
        (Buffer: {{ state_attr('sensor.hybrid_heating_heating_system_summary', 'buffer_temp') }} °C,
        SOC: {{ state_attr('sensor.hybrid_heating_heating_system_summary', 'soc') }}%,
        PV: {{ state_attr('sensor.hybrid_heating_heating_system_summary', 'pv_watts') }} W).
```

#### 6.3.6 Critical Safety Alert (Buffer Overheat, Frost Protection, Sensor Fault)

Works **even with optional diagnostics disabled** by monitoring `system_summary` attributes and `operating_mode`:

```yaml
alias: "Hybrid Heating — SAFETY ALERT (Overheat / Frost / Sensor Fault)"
mode: queued
triggers:
  - id: overheat
    trigger: state
    entity_id: sensor.hybrid_heating_heating_system_summary
    attribute: buffer_overheat
    to: true
  - id: frost
    trigger: state
    entity_id: sensor.hybrid_heating_heating_system_summary
    attribute: frost_any_active
    to: true
  - id: sensor_fault
    trigger: state
    entity_id: sensor.hybrid_heating_operating_mode
    to: "sensor_fault"
    for:
      minutes: 2
actions:
  - action: notify.mobile_app_my_phone
    data:
      title: "🚨 HEATING SAFETY ALERT!"
      message: >
        {% if trigger.id == 'overheat' %}
          BUFFER OVERHEAT! ({{ state_attr('sensor.hybrid_heating_heating_system_summary', 'buffer_temp') }} °C) — Emergency heat dump active on all fancoils!
        {% elif trigger.id == 'frost' %}
          FROST PROTECTION ACTIVE! A room dropped below the frost threshold (indoor avg: {{ state_attr('sensor.hybrid_heating_heating_system_summary', 'indoor_temp') }} °C).
        {% else %}
          SENSOR FAULT (Fail-safe)! Buffer or return sensor unavailable for 2+ minutes — check sensors immediately!
        {% endif %}
      data:
        ttl: 0
        priority: high
```

#### 6.3.7 Scheduled Kids Card Bedtime Lock & Morning Unlock

Automatically locks the Kids wall tablet at bedtime (requiring parental PIN) and unlocks it in the morning:

```yaml
alias: "Hybrid Heating — Kids Card Bedtime Lock / Morning Unlock"
mode: single
triggers:
  - id: lock
    trigger: time
    at: "20:00:00"
  - id: unlock
    trigger: time
    at: "07:30:00"
actions:
  - action: "{{ 'switch.turn_off' if trigger.id == 'lock' else 'switch.turn_on' }}"
    target:
      entity_id: switch.hybrid_heating_kids_card_control
```

#### 6.3.8 Automatic 24h Custom Template Switch (e.g. Home Office)

Assuming you created a custom 24h template named *Home Office* on the **Custom Templates** tab, automatically activate it based on a helper or calendar and return to `__normal_schedule__` otherwise:

```yaml
alias: "Hybrid Heating — Auto-Activate Home Office Template"
mode: single
triggers:
  - trigger: state
    entity_id: input_boolean.home_office_today
actions:
  - action: select.select_option
    target:
      entity_id: select.hybrid_heating_active_heating_schedule
    data:
      option: "{{ 'Home Office' if is_state('input_boolean.home_office_today', 'on') else '__normal_schedule__' }}"
```


### 6.4 Native Home Assistant Services (`services.yaml`, `v2.0.0+`)

Starting with `v2.0.0`, the integration registers **6 native Home Assistant services** (`hybrid_heating.*`) for clean use in automations, scripts, wall buttons, and voice assistants:

| Service | Parameters | Action |
| :--- | :--- | :--- |
| `hybrid_heating.start_boost` | `room_id` *(opt.)*, `minutes` *(opt.)*, `delta_temp` *(opt.)* | Starts global or per-room Boost |
| `hybrid_heating.cancel_boost` | `room_id` *(opt.)* | Cancels active global or per-room Boost |
| `hybrid_heating.set_room_override` | `room_id`, `temp`, `hvac_mode` (`heat`/`cool`/`off`) | Applies temporary room-level manual override (persists across source handoffs) |
| `hybrid_heating.clear_overrides` | *(none)* | Clears all active room and device manual overrides |
| `hybrid_heating.set_control_mode` | `mode` (`automatic`/`comfort`/`cooling`/`paused`) | Switches operating control mode |
| `hybrid_heating.reset_calibration` | *(none)* | Resets all learned dynamic AC offsets back to `0 °C` |
| `hybrid_heating.reset_source_faults` | *(none)* | Clears quarantined source faults (A2W, gas, pump, solar thermal) immediately (`v2.0.2+`) |

---

## 7. Practical Example #1: Wood-Fired Buffer + Fancoils + Split ACs + PV + 20 kWh Battery

This battle-tested reference configuration represents an insulated ~190 m² family home where ~80% of seasonal heat comes from a wood-fired boiler + buffer tank + fancoils, and ~20% (solar surplus & no-fire days) is handled by 3 inverter split ACs.

### 7.1 Hardware Topology

* **Hydronic Loop:** Wood-fired boiler → **900-liter buffer tank** with internal heat exchanger → electronic circulation pump (`switch.buffer_pump`, balanced to ~3 L/min per circuit) → 3 room fancoils (`climate.kids_fancoil`, `climate.bedroom_fancoil`, `climate.dining_fancoil`).
* **Boiler Room Sensors:** Buffer temperature (`sensor.boiler_room_buffer`), return pipe temperature (`sensor.boiler_room_return`).
* **Supplemental / Solar Heating:** 3 inverter split ACs (`climate.dining_ac`, `climate.kids_ac`, `climate.bedroom_ac`).
* **Solar & Storage:** 8.5 kWp PV array + 10 kW 3-phase hybrid inverter (`sensor.inverter_pv_power`, `sensor.inverter_load_power`) + **20 kWh 48 V low-voltage LFP battery** (`sensor.inverter_battery_soc`).
* **Room Controls:** External room thermometer + Zigbee physical wall mirror thermostat per room + wall tablets running Family and PIN-locked Kids cards.

### 7.2 Recommended Settings by Section

#### Section 1 — Active Subsystems
* **ON:** Buffer tank, Fancoils / hydronic circuits, Split ACs, Solar PV, Battery storage.
* **OFF:** Solar thermal, A2W heat pump, Gas boiler.

#### Sections 3–7 Key Parameters & Rationale

| Section | Parameter | Recommended Value | Why? |
| :--- | :--- | :--- | :--- |
| **3.** | Frost protection / Summer cutoff | `16.0 °C` / `18.0 °C` | Safe lower limit; avoids pointless heating on warm spring days |
| **3.** | Manual override / Min–Max bounds | `120 min` / `17–26 °C` | Two hours covers an evening tweak before returning to schedule |
| **3.** | Kids card (PIN + safe range) | `Locked`, `19.5–23.0 °C`, `4-digit PIN`, `15 min` | Prevents kids from cranking the room to 16 °C or 28 °C |
| **4.** | Buffer min / Overheat / Return min | `40 °C` / `80 °C` / `30 °C` | Prevents cold fancoil drafts below `30 °C`; dumps heat automatically at `80 °C` |
| **4.** | Auto shutoff pump | **ON** | Stops pump immediately on cold buffer or solar pause |
| **4.** | **Pump Eco Mode** | **ON**, `Auto (self-learning)`, `10m` lead, `10m` min run, `15m` min off, `2m` overrun | Preserves 900 L tank stratification; learns exact ~5–6 min pipe warm-up after 3 cold starts |
| **5.** | **Required PV coverage (%)** | **`100%`** | Only starts ACs on genuine 100%-covered PV surplus |
| **5.** | Estimated wattage per AC | `550–650 W` | Realistic heating draw prevents premature multi-stage ramp-up |
| **5.** | Direct PV start / stop delay | `120–180 s` / `150–180 s` | Filters brief sun breaks while returning swiftly to the warm buffer on clouds |
| **5.** | Battery start / stop SOC | **`35%` / `21%`** | Comfortable ~2.8 kWh hysteresis band on a 20 kWh pack — zero short-cycling |
| **5.** | Pause fancoils during PV/battery AC | **ON** | Saves buffer heat in solar-heated rooms |
| **5.** | **Warm buffer priority over battery AC** | **ON** | Returns to firewood when clouds arrive; saves battery for overnight house loads |
| **5.** | **Partial solar staging** | **ON** | Uses weak winter sun for 1–2 ACs while other rooms continue on the warm buffer |
| **5.** | **Wait for start SOC before Direct PV** | **ON** | After hitting `21%`, solar cleanly recharges the battery to `35%` without AC chatter |
| **5.** | Defrost guard | **ON**, `-5.0 °C` | Keeps warm buffer in deep frost to avoid icy AC defrost power spikes |
| **6.** | Outdoor bivalent / Min indoor floor | `-5.0 °C` / `20.0 °C` | On no-fire days, ACs heat to full schedule above `-5 °C` and hold `20 °C` below |
| **6.** | AC min run / min off / stagger | `5–10 min` / `5–10 min` / `7 s` | Protects compressors and avoids inverter startup surge |
| **6.** | Auto-Away | **OFF** (or ON if desired) | Predictable operation if someone is typically home |
| **7.** | Dynamic AC calibration | **ON**, `persist`, **`10–15 min`** | Smoothly corrects ceiling sensor error; auto-pauses during Boost |
| **7.** | Boost duration / delta / dual source | `60 min` / `+2.0 °C` / **OFF** (or ON) | **OFF** boosts via fancoil only when buffer is warm; **ON** fires both sources for max speed |
| **7.** | Fire reminder | **ON**, `45 °C`, `7–22 h`, mute solar ON, dying fire ON | Sends timely phone alert right when it is time to reload wood |

### 7.3 Devices & Rooms Layout

| Room | Emitters in Room | External Thermometer | Mirror Thermostat Mode | Hysteresis (Fancoil) | PV Priority (AC) |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **Dining Room** | Dining Fancoil + Dining AC | `sensor.dining_temp` | Hybrid (`follow_active`) | `0 / 0 °C` (if `generic_thermostat`) or `0.3 / 0.3 °C` | **1st** (starts first on PV) |
| **Kids Room** | Kids Fancoil + Kids AC | `sensor.kids_temp` | Hybrid (`follow_active`) | `0 / 0 °C` or `0.3 / 0.3 °C` | **2nd** |
| **Bedroom** | Bedroom Fancoil + Bedroom AC | `sensor.bedroom_temp` | Hybrid (`follow_active`) | `0 / 0 °C` or `0.3 / 0.3 °C` | **3rd** |

### 7.4 Walkthrough of a Typical Winter Day

1. **07:00 — Morning Buffer Heating:** Buffer is `62 °C`. Pump Eco starts pre-circulation at `06:53` (`preheat`, 7 min early based on learned `k`), so return water is already `32 °C` at `07:00` and fancoils start with warm air immediately.
2. **09:30 — Rooms Reach Target:** Every room thermometer reaches `target + 0.1 °C`. After 2 min `overrun`, Pump Eco parks the pump in `eco_standby` — ACs stay **OFF** and tank stratification stays intact.
3. **11:15 — Sun Comes Out (`1800 W` PV, `500 W` Load, `48%` SOC):** After `120 s`, **Direct PV (Stage 1)** engages: `Dining AC` heats free from solar, `Dining Fancoil` pauses, while Kids Room and Bedroom stay on the buffer. Above `2500 W` PV, Stage 2 engages.
4. **13:40 — Clouds Roll In (`400 W` PV):** After the `180 s` cloud delay, Dining Room smoothly **returns to the warm buffer** without touching the battery!
5. **16:00 — Depleted Battery Guard:** If SOC touched `21%` earlier, the real-time latch holds `Waiting for recharge (21% → 35%)`, preventing brief sun bursts from chattering ACs until `35%`.
6. **Next Day — No Fire Lit:** Buffer cools below `39 °C` (`buffer_cold`). The controller waits for neither PV nor battery: above `-5 °C`, **Bivalent Comfort** starts all 3 ACs seamlessly on schedule.

---

## 8. Practical Example #2: Battery-Free PV + Air-to-Water (A2W) Heat Pump + Gas Boiler Hybrid

This example showcases a modern **battery-free** solar home whose primary heat source is a **7–8 kW R290 monoblock air-to-water (A2W) heat pump** (heating + summer cooling), backed up by a **condensing gas boiler** during deep freezes (bivalent switchover). Two hydronic zones exist: ground-floor underfloor/fancoils (cooling allowed) and upstairs radiators (cooling blocked).

### 8.1 Hardware & Hydraulic Topology

* **Heat Sources:**
  * **Air-to-Water Heat Pump (A2W):** `climate.a2w_heatpump` (or relay `switch.a2w_enable`), flow/return sensors (`sensor.a2w_flow`, `sensor.a2w_return`), power meter (`sensor.a2w_power`).
  * **Condensing Gas Boiler:** OpenTherm / smart thermostat (`climate.gas_boiler`) and/or 3-way diverter valve / enable relay (`switch.gas_boiler_relay`).
* **Hydraulic Layout (2 Common Options):**
  * **Option A (Recommended for PV storage — `main_buffer`):** Both A2W and gas boiler feed a **shared buffer** (e.g., 200–300 L, `sensor.buffer_temp`). Benefit: **store solar energy as hot water without a battery** using `a2w_pv_boost_delta` (+6 °C superheating)!
  * **Option B (Bufferless — `direct`):** If you have no buffer (or only a small 50–100 L series return buffer), choose `direct` coupling — the controller switches A2W or gas directly on zone demand.
  * *(The table below shows Option A `main_buffer`, noting `direct` differences in parentheses.)*
* **Heating Circuits (Zone Valves):**
  * **Circuit 1 — Ground Floor (Underfloor / Fancoils):** `switch.circuit_ground_valve`, summer cooling **ENABLED**.
  * **Circuit 2 — Upstairs (Radiators):** `switch.circuit_upstairs_valve`, summer cooling **DISABLED** (never sends chilled water into radiators).
* **Solar PV (No Battery):** 6 kWp grid-tied PV inverter (`sensor.pv_power_w`, `sensor.house_load_w`). **No battery!**

### 8.2 Recommended Settings by Section

#### Section 1 — Active Subsystems
* **ON:** Buffer tank *(OFF for Option B `direct`)*, Fancoils / hydronic circuits, Solar PV, **A2W Heat Pump**, **Gas Boiler**.
* **OFF:** Split ACs, Battery storage, Solar thermal.

#### Sections 2–9 Key Parameters & Rationale

| Section | Parameter | Recommended Value | Why? |
| :--- | :--- | :--- | :--- |
| **2.** | Indoor reference humidity (%) | `sensor.living_room_humidity` | Fallback sensor for summer A2W dew-point guard (per-room sensors are even better) |
| **3.** | Frost protection / Summer cutoff | `16.0 °C` / `18.0 °C` | Stops heating automatically above `18 °C` outdoor |
| **4.** | Buffer min / Overheat / Return min | `32 °C` / `75 °C` / `25 °C` | Lower water temperatures suitable for underfloor / low-temp hydronics |
| **4.** | Auto shutoff pump + Pump Eco | **ON** + **Pump Eco ON** (`manual 5m` or `auto`) | Stops secondary pump whenever all zones are satisfied |
| **5.** | **Required PV coverage (%)** | **`100%`** | Without a battery, triggers A2W PV buffer superheating only on genuine excess PV (`≥ 600 W`) |
| **6.** | **Outdoor bivalent threshold (°C)** | **`-3.0 °C`** (or `-5.0 °C`) | Divides **Mild-weather** vs. **Cold-weather** source priority! |
| **8.** | **Mild-weather priority** | **`A2W → Warm buffer → AC → Gas`** (`a2w_buffer_ac_gas`) | Above `-3 °C`, where A2W COP is high (`3.5–5.0`), **A2W always leads** |
| **8.** | **Cold-weather priority** | **`Gas → Warm buffer → A2W → AC`** (`gas_buffer_a2w_ac`) | Below `-3 °C`, where A2W COP drops and defrosts increase, **gas automatically takes over** |
| **8.** | A2W hydraulic coupling | `main_buffer` *(or `direct`)* | Enables buffer charging & PV thermal storage |
| **8.** | **A2W lower bivalent cutoff (°C)** | **`-5.0 °C`** | Marks A2W unavailable below `-5 °C` to spare the compressor in deep frost |
| **8.** | A2W buffer target (°C) | **`42.0 °C`** | Optimal efficiency for low-temperature underfloor/fancoil circuits |
| **8.** | **A2W PV buffer superheat (+°C)** | **`+6.0 °C`** | **"Water Battery"!** Midday PV surplus superheats buffer from `42 °C` to **`48 °C`** for free |
| **8.** | Gas boiler coupling | `main_buffer` *(or `direct`)* | Feeds the shared buffer (hydraulically isolated via check/diverter valves) |
| **8.** | Gas buffer start / stop temps | **`40.0 °C` / `50.0 °C`** | Starts at `≤ 40 °C`, charges to `50 °C` to prevent short-cycling |
| **9.** | **Auto summer HVAC cooling** | **ON**, start at **`25.0 °C`** | Auto-starts cooling in Summer profile above `25 °C` (`23.5 °C` stop) |
| **9.** | **Allow A2W summer cooling** | **ON** | Gas boiler is guaranteed `off` in cooling mode; A2W handles cooling |
| **9.** | **A2W min flow / Dew-point margin** | **`16.0 °C`** (underfloor) / **`+2.5 °C`** | Strict floor-cooling limits to prevent any floor condensation |

### 8.3 Heating Circuits & Hysteresis (Devices & Rooms)

| Circuit | Control Entity | Assigned Thermostats | Auto Shutoff | Allow Cooling (`allow_cooling`) | Recommended Hysteresis (Advanced) |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **Ground Floor (Underfloor / Fancoil)** | `switch.circuit_ground_valve` | Living Room, Kitchen | **ON** | **ON** | Underfloor: **`On 0.5 °C / Off 0.0 °C`** (prevents thermal overshoot!) |
| **Upstairs (Radiators)** | `switch.circuit_upstairs_valve` | Bedroom, Office | **ON** | **OFF** *(mandatory!)* | Radiators: **`On 0.4 °C / Off 0.0 °C`** |

> **Note:** If your room thermostats are Home Assistant `generic_thermostat` entities (which already have `cold_tolerance` / `hot_tolerance`), leave hysteresis at **`0.0 / 0.0 °C`**.

### 8.4 How It Behaves Across All Four Seasons

1. **Autumn / Mild Winter Day (`+4 °C` outside, overcast):** Outdoor temp `≥ -3 °C` → Mild priority (`a2w_buffer_ac_gas`). The **A2W heat pump** maintains the buffer at `42 °C` (or heats open zones in `direct` mode); gas stays off.
2. **Sunny Winter Midday (`+2 °C` outside, `3200 W` PV, no battery):** PV hits `100%` coverage and `≥ 600 W` → **`A2W PV Buffer Storage`** (`a2w_pv_buffer_heating`) engages and superheats the buffer to **`48 °C` (`42 + 6 °C`)**, heating the home for hours after sunset using stored free solar heat.
3. **Freezing January Night (`-8 °C` outside):** Outdoor temp drops below `-3 °C` and A2W cutoff `-5 °C`. The controller stops A2W and switches via Cold priority (`gas_buffer_a2w_ac`) to the **gas boiler** (`40–50 °C` hysteresis). Once morning warms above `-3 °C`, it switches back to A2W automatically.
4. **Hot July Afternoon (`+32 °C` outside, Summer profile, `24 °C` / `60%` RH indoors):**
   * `auto_summer_cooling` starts **Central A2W Cooling** (`cooling_a2w`).
   * Gas boiler stays `off`, the **Upstairs Radiator Circuit** valve stays **closed** (`allow_cooling: false`), and only the **Ground Floor Circuit** opens.
   * Room dew point at `24 °C` / `60%` RH is ~**`15.8 °C`**; adding `+2.5 °C` safety margin yields a **`18.3 °C`** safe floor. If A2W flow drops below `18.3 °C`, **Dew-Point Protection** pauses hydronic cooling until flow recovers to `19.3 °C`.

---

## 9. Practical Example #3: Gas Boiler Only (Multi-Zone Radiator / Underfloor System)

This example demonstrates how clean **Hybrid Heating Controller** is in a simple **gas-boiler-only** apartment or home (no buffer, no ACs, no PV): unused subsystems vanish completely from the UI, while you get 1–4 week rotation schedules, special days & vacation preheat, window-open pausing, multi-zone TRV/valve control, physical wall mirror thermostats, and Family / PIN-locked Kids wall cards.

### 9.1 Hardware Topology

* **Heat Source:** Condensing gas boiler controlled via an OpenTherm / smart boiler thermostat (`climate.gas_boiler`) and/or a simple dry-contact relay (`switch.gas_boiler_relay`, e.g., Shelly / Zigbee relay).
* **Emitters / Zones (2 Common Setups):**
  * **Multi-Zone Smart TRV / Zone-Valve Setup (Recommended):** Per-room Zigbee TRVs or zone thermostats (`climate.living_trv`, `climate.bedroom_trv`, `climate.kids_trv`, `climate.bathroom_trv`) + optional floor zone valves (`switch.ground_valve`, `switch.upstairs_valve`) and external room thermometers (`sensor.living_temp`, etc.).
  * **Single Central Thermostat Setup (Minimal):** Without smart TRVs, simply enable `has_gas_boiler` in `gas_coupling: direct` mode with the boiler's `climate.*` / `switch.*` entity.
* **No buffer, no separate pump switch, no ACs, no PV.**

### 9.2 Recommended Settings by Section

#### Section 1 — Active Subsystems
* **ON:** **Central gas heating (gas boiler)**, plus **Fancoils / hydronic circuits** (`has_fancoils`) for multi-zone TRV / zone-valve control.
* **OFF:** Buffer tank, Split ACs, Solar PV, Battery, Solar thermal, A2W heat pump.

#### Sections 2–8 Key Parameters & Rationale

| Section | Parameter | Recommended Value | Why? |
| :--- | :--- | :--- | :--- |
| **2.** | Fancoil / hydronic thermostats | Room TRVs / zone thermostats (`climate.*`) | Controlled per room on schedule; with `has_buffer: OFF`, there is no return-pipe delay |
| **2.** | Outdoor sensor / weather | Empty (`weather.forecast_home`) or own sensor | Used for automatic summer heating cutoff |
| **3.** | Frost protection / Summer cutoff | `16.0 °C` / `18.0 °C` | Stops winter heating automatically on warm spring days |
| **3.** | Manual override / Min–Max bounds | `120 min` / `17–25 °C` | Holds manual wall/TRV adjustments for 2 hours, then resumes schedule |
| **3.** | Window open / close delay | `30 s` / `10 s` | Pauses that room's valve during airing so the gas boiler doesn't heat the street |
| **3.** | Kids card (PIN + safe range) | `Locked`, `19.5–23.0 °C`, `4-digit PIN`, `15 min` | Keeps the kids' room within a safe temperature range |
| **7.** | Boost duration / delta | `45–60 min` / `+2.0 °C` | One-tap rapid warm-up when coming home or before bath time |
| **8.** | **Gas boiler hydraulic coupling** | **`direct`** *(Direct to circuits, bufferless)* | No buffer hysteresis — fires and stops the boiler directly on real zone demand |
| **8.** | Gas boiler `climate` / `switch` | `climate.gas_boiler` and/or `switch.gas_boiler_relay` | Any demanding zone calls `heat` / `on`; when all zones are satisfied or off, turns `off` immediately |
| **8.** | Mild / Cold source priority | `Gas → ...` (`gas_buffer_a2w_ac`) | Single source: gas boiler is always active (`gas_heating`) |

### 9.3 Devices, Rooms & Hysteresis

| Room | Emitter | External Thermometer | Recommended Hysteresis (Advanced) | Window Sensor |
| :--- | :--- | :--- | :--- | :--- |
| **Living Room (Underfloor)** | `climate.living_zone` | `sensor.living_temp` | **`On 0.5 °C / Off 0.0 °C`** *(or `0/0` if `generic_thermostat`)* | Patio door sensor |
| **Bedroom (Radiator)** | `climate.bedroom_trv` | `sensor.bedroom_temp` | **`On 0.4 °C / Off 0.0 °C`** *(or `0/0` if TRV handles it well)* | Bedroom window |
| **Kids Room (Radiator)** | `climate.kids_trv` | `sensor.kids_temp` | **`On 0.4 °C / Off 0.0 °C`** | Kids room window |

> **Why `Off 0.0 °C` saves gas on radiators & underfloor:** Hot radiators and concrete slabs keep radiating heat for 20–40 minutes after shutoff. Closing the valve and stopping the boiler right at target (`Off 0.0 °C`) eliminates `1–1.5 °C` thermal overshoot.

### 9.4 Daily Operation

1. **06:00 Morning:** Living Room and Bathroom step up to `22 °C`. The controller opens those zones and fires the gas boiler (`Gas Boiler Heating`), while the Bedroom stays at `19 °C`.
2. **08:15 Airing:** Opening the bedroom window pauses the bedroom valve after `30 s` without disrupting other rooms.
3. **09:00–16:00 Daytime Setback:** All rooms drop to `19.5 °C` — with zero zone demand, the gas boiler stays completely `off` (`Standby`).
4. **Winter Ski Trip (Special Days → Vacation):** Holds `16.5 °C` for 5 days, then automatically resumes the normal schedule at your configured return-day preheat hour (e.g., `14:00`) so you walk into a warm home.

---

## 10. Practical Example #4: Solar PV + Battery + Split ACs (All-Electric System)

This setup represents a **100% electric, bufferless home** where inverter split ACs handle both winter heating and summer cooling, backed by solar PV and a home battery. It takes full advantage of the three-tier energy cascade (**Direct PV → Battery → Grid**) with smooth continuous inverter modulation, quiet night fans, and cloud AC ACK protection.

### 10.1 Hardware Topology

* **Heat Sources / Emitters:** 3–4 inverter split ACs (`climate.living_ac`, `climate.kids_ac`, `climate.bedroom_ac`, `climate.office_ac`).
* **Solar & Battery:** E.g. 6–10 kWp PV + hybrid inverter (`sensor.inverter_pv_power`, `sensor.inverter_load_power`) + 10–20 kWh battery (`sensor.inverter_battery_soc`).
* **Room Sensors:** Dedicated external room thermometer (`sensor.*_temp`) per room for accurate **dynamic AC calibration** (compensating for ceiling-level AC sensors), plus optional window sensors and wall mirror thermostats.
* **No buffer, no fancoils, no gas boiler.**

> **Important Internal Behavior (`has_other_heating_subsystems = False`):** Because there is no hydronic or gas backup source in this configuration, the controller **never switches off** remaining scheduled ACs when PV only covers 1 unit or when the battery hits `soc_stop`, nor does it drop comfort targets in deep frost — instead it transitions seamlessly onto grid power without compressor short-cycling, while accurately tracking PV and battery runtime & kWh!

### 10.2 Recommended Settings by Section

#### Section 1 — Active Subsystems
* **ON:** **Split ACs / air-to-air heat pumps**, **Solar PV**, **Home battery storage**.
* **OFF:** Buffer tank, Fancoils / hydronic circuits, Solar thermal, A2W heat pump, Gas boiler.

#### Sections 3–9 Key Parameters & Rationale

| Section | Parameter | Recommended Value | Why? |
| :--- | :--- | :--- | :--- |
| **3.** | Frost protection / Summer cutoff | `16.0 °C` / `18.0 °C` | Automatically disables winter heating above `18 °C` outdoor |
| **3.** | Diagnostic entities (Recorder) | **ON** (optional) | Adds PV coverage % and active PV AC stage sensors alongside PV/battery runtime & kWh |
| **5.** | Required PV coverage (%) | **`100%`** | Classifies operation as Direct PV (`pure_pv_heating`) once solar covers 100% of Load + AC |
| **5.** | Estimated wattage per AC | `550–700 W` | Average inverter AC heating consumption |
| **5.** | Direct PV start / stop delay | `120 s` / `180 s` | Smooths mode transitions through passing clouds |
| **5.** | **Battery start / stop SOC (%)** | **`35%` / `20%`** | Real-time depletion latch locks battery mode at `20%` and unlocks only at `35%` |
| **5.** | Wait for start SOC before Direct PV | **ON** (or OFF) | **ON:** solar recharges battery to `35%` first after hitting `20%`; **OFF:** enters PV mode immediately in sun |
| **6.** | **AC startup stagger (s)** | **`7–10 s`** | Staggers multi-AC startups to prevent inverter peak surges |
| **6.** | **AC min run / min off time** | **`10–15 min` / `5–10 min`** | Compressor protection against short-cycling |
| **6.** | Auto-Away (optional) | `ON` (`18.0 °C`) + `zone.home` | Steps ACs down to `18 °C` when nobody is home |
| **7.** | **Dynamic AC calibration** | **ON**, `persist`, **`10–15 min`** | Essential for AC heating: trims up to `±3.0 °C` against external room thermometers (auto-pauses during Boost!) |
| **7.** | **Quiet / night fan profile** | **ON**, `21:00–07:00`, `quiet` / `auto` | Automatically drops bedroom/kids ACs to quiet fan mode overnight |
| **7.** | Boost duration / heat / cool delta | `45 min` / `+2.0 °C` / `-1.5 °C` | Quick warm-up in winter or fast cooldown in summer |
| **9.** | **Auto summer HVAC cooling** | **ON**, start at **`25.0 °C`** | Auto-cools in Summer profile (`cooling_pv` → `cooling_battery` → `cooling_ac`), unrestricted by dew point |

### 10.3 Year-Round Walkthrough

1. **Sunny Winter Morning (`10:30`):** PV reaches `100%` coverage → **Direct PV Free Heating** (`pure_pv_heating`). Top-priority ACs heat from solar, while all other scheduled rooms also keep heating smoothly to their schedule target.
2. **Evening After Sunset (`17:00`, `75%` SOC):** PV fades and battery latch is `READY` → transitions to **Battery AC Heating** (`battery_heating`), accumulating battery runtime and kWh stats.
3. **Nighttime (`21:00`):** Night fan profile switches ACs to **`quiet`**. When battery hits `20%` overnight, the latch locks (`Waiting for recharge (20% → 35%)`), and the controller transitions seamlessly to **Bivalent Comfort** (grid) without stopping any AC compressor.
4. **Summer Heatwave (Summer profile, `31 °C` outside):** `auto_summer_cooling` runs **`cooling_pv`** during the day, **`cooling_battery`** in early evening, and **`cooling_ac`** at night — with `v1.9.7` `ack`/`temp_ack` guards ensuring slow cloud AC responses never create phantom overrides.

> **Tip — Adding an Existing Gas Boiler (Gas + Split AC + PV + Battery Hybrid):**  
> Enable **Gas Boiler** (`gas_coupling: direct`) in Section 1, set outdoor bivalent threshold in Section 6 to **`0 °C` or `-3 °C`**, and in Section 8 choose **`Split AC → A2W → Warm buffer → Gas`** (`ac_a2w_buffer_gas`) for mild weather and **`Gas → Warm buffer → A2W → Split AC`** (`gas_buffer_a2w_ac`) for cold weather. ACs will handle mild weather and free solar, while gas takes over in hard frost.

---

## 11. Data Storage, Backups & Server Migration

### 11.1 Where Does the Integration Store Data?

Hybrid Heating Controller stores everything locally in standard Home Assistant `.storage` JSON files (`<entry_id>` is the config entry's unique ID):

| File / Storage Location | Contents |
| :--- | :--- |
| `/config/.storage/core.config_entries` | All parameters and entity mappings from the **Settings** tab (v2.0 Category Menu) |
| `/config/.storage/hybrid_heating_schedule_<entry_id>` | Complete **Winter & Summer Master Schedule (`master_weeks`)** and per-device custom schedules (1–4 weeks), 24h templates, special days, rooms, heating circuits, passive gas convectors, SCOP 1 wattage/stages & `frost_only` flags, mirror thermostats, window sensors, offsets, and hysteresis |
| `/config/.storage/hybrid_heating_runtime_<entry_id>` | Runtime state: master switch, control mode, battery depletion latch (`battery_can_discharge`), **buffer trend & 20-min rolling epoch history (`buffer_trend`, `buffer_rate_c_per_h`, `buffer_history_epoch`, `v2.5.2`)**, **active Boost & manual overrides** (flushed on unload), **Pump Eco learned pipe constant (`k_factor`)**, per-room **thermal inertia overshoot (`overshoot_c`)**, persistent dynamic AC offsets, PV/battery runtime & kWh totals, pre-startup snapshot |
| `/config/.storage/hybrid_heating_learning_<entry_id>` | Active **Self-Learning** recorder state and collected hourly sample buckets |
| `/config/.storage/hybrid_heating_analytics_<entry_id>.db` | Standalone WAL-mode local **SQLite analytics database** (`v2.3.0+`): `hourly_metrics` (extended in `v2.5.1` with dedicated `priming_sec`, `antiseize_sec`, `stagnant_buf_sec`, and `hx_drop_priming` columns) & `source_events` tables flushed every 5 minutes with zero HA Recorder bloat; managed under *Settings → Database Maintenance* |
| `/config/.storage/hybrid_heating_ml_<entry_id>.db` | Standalone WAL-mode local **SQLite ML numerical database** (`v2.5.1+`): `ml_samples` (5/10-min grid), `ml_interventions`, and `ai_proposal_reviews` (`pending_review` quarantine with `ml`/`ai` source tagging); managed from the topbar **`🤖 AI`** modal, completely isolated from `analytics.db` |
| Browser `localStorage` *(client-side)* | **Simple / Advanced** UI view (`hybrid_heating_ui_mode`) and Settings / Devices collapsible card states (`hybrid_heating_card_states`) |

### 11.2 Full Configuration Backup & Selective Restore (`v1.9.9+`)

At the top of the **Settings** tab, the **💾 Full Configuration Backup & Selective Restore** card lets you export your entire system into one portable JSON file (`hybrid-heating-backup-v2.5.2-YYYY-MM-DD.json`):

* **Unified ZIP Archive & Optional SQLite Restore (`v2.3.0`):** **Full Backup (ZIP)** packages `config.json` together with an optional transactionally consistent `sqlite3.backup()` snapshot of `analytics.db` in a single `.zip` file. The restore wizard accepts both legacy `.json` and `.zip` backups, validating ZIP member safety and `PRAGMA integrity_check` before optionally restoring analytics history. Under **Settings → Database Maintenance**, you can configure automatic retention (`analytics_retention_days`, default `180` days, `0` = unlimited) and run manual `Purge`, `VACUUM`, `Integrity Check`, or `Full Reset`.
* **What is included?** All active subsystems (Section 1), all system entities (Section 2), all 153 parameters and thresholds, complete Winter & Summer 1–4 week schedules, 24h custom templates, special days / vacations, per-device tuning (offsets, hysteresis, window sensors, mirror thermostats), rooms & heating circuits, learned Pump Eco pipe constant (`k`) & dynamic AC calibration offsets, plus saved friendly names (`entity_labels`) for every referenced entity.
* **Selective Restore Wizard (granular checkboxes):** Click **Restore Config from File…** (supports both legacy `.json` files and unified `.zip` archives!) and choose with 8 checkboxes exactly what to overwrite in your running system (including optional **`analytics.db`** SQLite history and **`master_weeks`** Master Schedule):
  1. *Parameters & thresholds* (100% entity-independent — safe even if every entity ID changed on a new server!)
  2. *Active subsystem toggles*
  3. *System entities* (sensors, pump, ACs, fancoils, A2W, gas)
  4. *Schedules* (Winter & Summer 1–4 weeks, templates, special days)
  5. *Per-device tuning* (offsets, hysteresis, PV priority, window & mirror thermostats)
  6. *Rooms (zones) & heating circuits*
  7. *Learned runtime tuning* (Pump Eco `k` constant, dynamic AC offsets)
* **Smart Entity Remapping:** If a backed-up thermostat, sensor, switch, or window sensor was renamed or does not exist on your new HA server, the restore wizard highlights every missing entity (with its original friendly name) and lets you pick a replacement entity from domain-filtered dropdowns so schedules, rooms, circuits, and calibration offsets transfer cleanly — or choose *Skip* / *Keep current*.
* **Quick Schedule Export & Full HA Backup:** The quick schedule JSON export remains available on the **Schedule (1–4 weeks)** tab, and standard Home Assistant Full Backups automatically include `/config/custom_components/hybrid_heating` and `/config/.storage/`.

---

## 12. Troubleshooting & FAQ

### Why did a split AC turn on while the buffer was warm (`55–65 °C`)?
Check these 5 items on **Live Status** and in the **Decision Log**:
1. **Active Boost + Dual-Source Boost:** Check if any room shows an orange `Boost +2°C` badge (or global Boost at the top). If *Run both fancoil AND AC during Boost* is enabled in Section 7, Boost intentionally runs both sources.
2. **PV Coverage (%) set too low:** In Section 5, set `Required PV coverage (%)` to **`100%`**. Values like `40%` or `50%` allow ACs to start on partial sun.
3. **Manual Override on the AC:** If a purple **Override** badge appears, someone (or an old automation) manually turned the AC on. Click *Clear Overrides* and add legacy automations to Section 2's takeover list.
4. **Warm Buffer Priority unchecked:** If *Warm buffer priority over battery AC* is OFF in Section 5, the controller intentionally switches to battery AC mode above `soc_start` even with a warm buffer.
5. **Return pipe `< return_min_temp` (with Pump Eco OFF):** While the pump warms a cold return pipe up to `30 °C`, fancoils are not yet active. Once return hits `30 °C` (and `ac_min_run_minutes` elapses), the AC turns off within `0–30 s`.

### Why does Live Status show `Battery discharge: Waiting for recharge (21% → 35%)`?
This is the `v1.9.4+` **real-time battery depletion latch** working as designed. Battery SOC touched `soc_stop`, locking discharge so +1% fluctuations cannot chatter the battery. Once SOC reaches `soc_start` (`35%`), it automatically unlocks to `READY`. *(If the buffer goes cold, this latch never blocks backup AC heating.)*

### Why isn't the pump stopping in Pump Eco mode?
Check the **Eco State** tile on the **Live Status → Pump Eco** card:
* **`overrun`:** Rooms are satisfied, finishing `pump_eco_overrun_min` or `pump_eco_min_run_min`.
* **`preheat`:** An upcoming scheduled heat-up is within the calculated lookahead window.
* **`active_demand`:** At least one room is still below `target + 0.1 °C` (or has no external room thermometer — rooms without a sensor always keep fail-safe demand).
* **`bypass_safety`:** Buffer overheat dump is active.
* **`depletion_latch` (`Depleted (latched)`, `v2.2.0`):** Pump is intentionally parked because the cooling buffer can no longer sustain pipe warm-up — automatically unlatches once the buffer warms during the next firing.

### Why did the AC setpoint jump to `26–28 °C` when my schedule says `22 °C`?
**Dynamic AC Calibration** (and/or static `Offset`) is actively compensating for the AC's ceiling temperature sensor — see the **Offset** column in the Device Status table (e.g. `+3°C (dyn +3)`). To make it more gradual, raise `Calibration sampling interval` in Section 7 to **`10–15 min`**, or click *Reset dynamic offsets* to clear it to `0 °C` anytime. *(From `v1.9.7` onward, calibration automatically pauses during Boost.)*

### Why didn't my split ACs beep or switch immediately after an HA restart (`v2.2.2`)?
This is the **Silent Restart (Anti-Beep)** protection working as designed: when an AC is already in the right mode and setpoint (snapped to its `target_temp_step`), the controller silently adopts its state with zero commands. During the first 45s after boot, it also waits if outdoor / `weather.*` / room / PV / battery sensors are still `unavailable` so transient startup states never flip your ACs.

### After updating, I don't see the new UI features or the old version still appears
Browser or mobile app cache is serving the previous JS bundle:
* Desktop browser: press **`Ctrl + F5`** (or `Ctrl + Shift + R`).
* Home Assistant Companion App: **Settings → Companion App → Troubleshooting → Reset frontend cache**, then reopen the app.

### How do I back up and restore my full schedule?
On the **Schedule (1–4 weeks)** tab, click **Export Schedule (JSON)** to download a complete backup of both seasons, all 1–4 week grids, templates, and special days, and restore it anytime with **Import**.

---

*Written for Hybrid Heating Controller `v2.5.2`. Feedback, bug reports, and feature requests are welcome on GitHub: `https://github.com/karolyia79/ha-hybrid-heating`.*
