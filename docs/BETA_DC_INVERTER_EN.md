# 🧪 Hybrid Heating Controller — BETA DC-Inverter Engine & Optimizer Manual (`v2.5.0`)

This dedicated manual covers the strictly optional (OFF by default) experimental **BETA DC-Inverter Modulation Estimator & Optimization Suite (`v2.5.0`)**. All stable core features remain documented in [`DOCUMENTATION_EN.md`](DOCUMENTATION_EN.md).

---

## 1. Purpose of the BETA Engine

Many modern split AC integrations do not report `hvac_action: idle` and lack dedicated smart plugs or CT clamps — making it impossible to distinguish `~12 W` standby, `~85 W` tray heating, defrosting, or `700 W` compressor heating while the entity stays in `heat` state.

The BETA engine runs **completely independently of energy source or heating mode** (PV, partial PV, battery, or grid): it subtracts known electric heating loads (SCOP 1 heaters, `a2w_power_sensor`, metered ACs) from total house load (`load_power_sensor`) and combines net load delta, room thermal demand (`ΔT`), and an outdoor-temperature `SCOP` curve to estimate `0–100%` modulation and real power draw per AC unit.

* **Dedicated meter priority:** Whenever a split AC has a dedicated `power_sensor` assigned on the *Devices & Rooms* tab, real metered readings always take priority.
* **Header indicator:** When enabled, a clickable **`🧪 BETA active`** badge appears next to the version button in the panel header.

---

## 2. Baseline Learning Without `idle` or `off` States

The BETA engine uses a **4-tier idle baseline learner** that works even when ACs stay in `heat` mode 24/7:

1. **Manual baseline (`dc_inverter_manual_baseline_w > 0`) or 1-click capture (`🎯 Use current load as baseline`):** Locks current net house load (minus `~12 W` standby per ON AC) instantly.
2. **All-AC-OFF rolling median (`off_idle`):** Absorbs steady background loads (e.g. 3D printers) while rejecting transient kettle/oven spikes.
3. **Thermal plateau (`thermal_plateau`):** When all ON AC rooms are satisfied (`ΔT ≤ 0.15 °C`) on a steady load plateau (`≤ 65 W` spread for 3 ticks), automatically anchors the idle floor.
4. **Rolling P10 valley floor (`valley_p10`):** Learns the lower 10th-percentile floor and adapts downward even with zero OFF periods.

---

## 3. Phase Recognition & Anti-Bloat SQLite Storage (`analytics.db` Schema v2)

Fast (~30 s) monitoring runs strictly **in RAM** (`0 bytes` disk I/O), while `analytics.db` stores only three compact batched tables:

| Table | Contents | Anti-Bloat Guard |
| :--- | :--- | :--- |
| **`dc_beta_state`** | Learned baseline, valley history, per-AC profiles | **Fixed 1 row (~4 KB)** — automatically hydrated on HA restart (zero recalculation). |
| **`dc_beta_events`** | Event-driven samples (state transition, sustained `±80 W` / `±15%` step, `±0.5 °C` target change, tray heater, defrost) | Selectable **`24 / 72 / 168 h`** automatic rolling pruning + sampling mode (`event` / `state_only` / `hourly_only`). |
| **`dc_beta_hourly`** | Hourly per-AC rollup (`real_kwh`, `nominal_kwh`, `saved_kwh`, `pv_harvest_kwh`, avg modulation, `SCOP`, defrost/tray/offset counts) | Max 1 row / hour / AC; pruned by `analytics_retention_days`. |

### Detected Phases
* **`Standby (~10–40 W)`:** Excluded from active heating; optionally dims SCADA pipes & AC icons when `dc_inverter_show_power_flow` is enabled.
* **`Tray heater (~55–140 W)`:** Flat (`≤ 15 W` spread) resistive band at outdoor `≤ 3 °C` on a satisfied, non-warming room — prevented from poisoning the idle baseline.
* **`Defrosting`:** Signature power dip followed by a 4–10 min pulse without room warming at outdoor `≤ 5 °C`.
* **`Saturated (≥90%)`:** Compressor pinned at `≥ 90%` for `≥ 25 min` without `+0.2 °C` room temperature gain.

---

## 4. The 6 Independently Toggleable BETA Optimization Modules

All 6 modules live under **Operations & Entities** and default to `OFF`:

| # | Module / Config Key | Behavior & Measurable Impact |
| :--- | :--- | :--- |
| **1** | **Dynamic PV staging & `+1 °C` thermal storage** (`dc_inverter_opt_dynamic_pv`) | Stages PV using learned AC watts and adds `+1.0 °C` thermal storage when PV surplus `≥ 300 W` and modulation `< 65%` (`pv_harvest_kwh`). |
| **2** | **Proactive dynamic AC offset** (`dc_inverter_opt_proactive_offset`) | Adjusts AC offset (`±0.5 °C`) every 3 min when a room is `-0.4 °C` cold while stuck in standby or `+0.4 °C` warm while still heating at `≥ 40%` (`saved_kwh`). |
| **3** | **Saturation-based real bivalent switchover** (`dc_inverter_opt_saturation_bivalent`) | Allows buffer/fancoil or secondary heating whenever an AC physically saturates, regardless of fixed outdoor bivalent temperature. |
| **4** | **COP partial-load zone & short-cycle guard** (`dc_inverter_opt_cop_zone`) | Tracks the optimal `25–55%` COP band (`🌿 COP`) and `≥ 3` starts within 30 min (`🔁`), crediting partial-load efficiency gains. |
| **5** | **Defrost & tray-heater guard** (`dc_inverter_opt_defrost_guard`) | Pauses false offset/saturation actions during defrost cycles and protects heat-source watchdogs. |
| **6** | **Real battery autonomy & per-room analytics** (`dc_inverter_opt_battery_analytics`) | Forecasts remaining battery runtime (`hours` to `soc_stop`) from `battery_capacity_kwh` and feeds real estimated AC watts into Analytics. |

---

## 5. Analytics Integration & New Dashboard Card (`custom:hybrid-heating-beta-card`)

* **Analytics Tab:** When BETA is enabled (or has recorded data), adds a **5th BETA Savings KPI card**, a **BETA AC Energy & Savings SVG chart** (Saved `kWh`, Extra PV harvest, Real vs. Nominal `kWh`), and a per-AC/room breakdown table.
* **New Dashboard Card (`custom:hybrid-heating-beta-card`):** Dynamically appears in Home Assistant's card picker **only while BETA is enabled**. Displays live BETA engine mode, learned sample count & rolling window, baseline, battery autonomy forecast, **24h** and **All-Time saved `kWh`**, active module badges, and live per-AC modulation bars.
