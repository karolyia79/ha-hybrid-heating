# 🧪 Hybrid Heating Controller — BETA DC-Inverter Engine & Optimizer Manual (`v2.5.1`)

This dedicated manual covers the strictly optional (OFF by default) experimental **BETA DC-Inverter Modulation Estimator & Optimization Suite (`v2.5.1`)**. All stable core features (including buffer/analytics improvements and the standalone ML database) remain documented in [`DOCUMENTATION_EN.md`](DOCUMENTATION_EN.md).

---

## 1. Purpose of the BETA Engine & Core Config Decoupling

Many modern split AC integrations do not report `hvac_action: idle` and lack dedicated smart plugs or CT clamps — making it impossible to distinguish `~12 W` standby, `~85 W` tray heating, defrosting, or `700 W` compressor heating while the entity stays in `heat` state.

The BETA engine runs **completely independently of energy source or heating mode** (PV, partial PV, battery, or grid): it subtracts known electric heating loads (SCOP 1 heaters, `a2w_power_sensor`, metered ACs) from total house load (`load_power_sensor`) and combines net load delta, room thermal demand (`ΔT`), and an outdoor-temperature `SCOP` curve to estimate `0–100%` modulation and real power draw per AC unit.

* **Full Decoupling from Base Thermal Config (`v2.5.1`):** While BETA is active, the controller **completely bypasses** base `ac_unit_watts` and per-AC `power_watts` fields, using self-correcting per-AC **average (`avg_w`) and peak (`peak_w`)** wattage profiles persisted in `analytics.db` (`dc_beta_state`). Disabling BETA cleanly restores your base configuration with zero loss.
* **Hardware-Aware `ecosystem_signature` (`v2.5.1`):** Learned BETA state is bound to a deterministic hardware topology fingerprint (`ecosystem_signature`: ACs, fancoils, heat sources, load sensor, compressor type). Normal HA restarts or parameter tuning never wipe learned state; learned BETA profiles reset **only** when your actual hardware topology changes.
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
| **`dc_beta_state`** | `ecosystem_signature`, learned baseline, valley history, per-AC samples & self-correcting `avg_w` / `peak_w` profiles | **Fixed 1 row (~4 KB)** — automatically hydrated on HA restart (zero recalculation); resets only on hardware topology change. |
| **`dc_beta_events`** | Event-driven samples (state transition, sustained `±80 W` / `±15%` step, `±0.5 °C` target change, tray heater, defrost) | Selectable **`24 / 72 / 168 h`** automatic rolling pruning + sampling mode (`event` / `state_only` / `hourly_only`). |
| **`dc_beta_hourly`** | Hourly per-AC rollup (`real_kwh`, `nominal_kwh`, `saved_kwh`, `pv_harvest_kwh`, avg modulation, `SCOP`, defrost/tray/offset counts) | Max 1 row / hour / AC; pruned by `analytics_retention_days`. |

### Detected Phases
* **`Standby (~10–40 W)`:** Excluded from active heating; optionally dims SCADA pipes & AC icons when `dc_inverter_show_power_flow` is enabled.
* **`Tray heater (~55–140 W)`:** Flat (`≤ 15 W` spread) resistive band at outdoor `≤ 3 °C` on a satisfied, non-warming room — prevented from poisoning the idle baseline.
* **`Defrosting`:** Signature power dip followed by a 4–10 min pulse without room warming at outdoor `≤ 5 °C`.
* **`Saturated (≥90%)` (`v2.5.1`):** Compressor pinned at `≥ 90%` for `≥ 25 min` **with an active heating deficit (`ΔT ≥ 0.4 °C`)** and without `+0.2 °C` room temperature gain.

---

## 4. The 6 Independently Toggleable BETA Optimization Modules (`v2.5.1` Logic Refinements)

All 6 modules live under **Operations & Entities** and default to `OFF`:

| # | Module / Config Key | Behavior & Measurable Impact (`v2.5.1`) |
| :--- | :--- | :--- |
| **1** | **Dynamic PV staging & `+1 °C` thermal storage** (`dc_inverter_opt_dynamic_pv`) | Stages PV using self-correcting `avg_w`/`peak_w` profiles (decoupled from `ac_unit_watts`) with **conservative startup headroom for cold-starting ACs** (extra `×1.15` margin at outdoor `≤ 4 °C`). `+1.0 °C` thermal storage uses **hysteresis** (engages at `≥ 450 W` surplus & `< target + 0.8 °C`; holds down to `≥ 150 W` & `< target + 1.0 °C`) **without shifting mirrored wall thermostats** (`pv_harvest_kwh`). |
| **2** | **Proactive dynamic AC offset** (`dc_inverter_opt_proactive_offset`) | Slowed to an **11-minute (`660 s`, 10–12 min) cadence** with **load-stability verification** (`≤ 120 W` net spread, no spike guard) before adjusting `±0.5 °C` when a room stays `≤ -0.45 °C` cold in standby (≥10 min) or `≥ +0.45 °C` warm while still heating at `≥ 45%` (`saved_kwh`). |
| **3** | **Saturation-based real bivalent switchover** (`dc_inverter_opt_saturation_bivalent`) | Allows buffer/fancoil or secondary heating only on real saturation (`ΔT ≥ 0.4 °C`) via the priority flag while **preserving true `is_mild_outside`** so Auto-Away and weather logic are never disrupted. |
| **4** | **COP partial-load zone & short-cycle guard** (`dc_inverter_opt_cop_zone`) | Tracks the optimal `25–55%` COP band (`🌿 COP`) and `≥ 3` starts within 30 min (`🔁`), crediting partial-load efficiency gains. |
| **5** | **Defrost & tray-heater guard** (`dc_inverter_opt_defrost_guard`) | Pauses false offset/saturation actions during defrost cycles and protects heat-source watchdogs. |
| **6** | **Real battery autonomy & per-room analytics** (`dc_inverter_opt_battery_analytics`) | Forecasts remaining battery runtime (`hours` to `soc_stop`) from `battery_capacity_kwh` and feeds real estimated AC watts (falling back to BETA `avg_w` during calibration instead of `ac_unit_watts`) into Analytics. |

---

## 5. Analytics Integration & Dashboard Card (`custom:hybrid-heating-beta-card`)

* **Analytics Tab (`v2.5.1`):** When BETA is enabled (or has recorded data), adds a **5th BETA Savings KPI card**, a **BETA AC Energy & Savings SVG chart** with a dedicated **`kWh` Y-axis** (Saved `kWh`, Extra PV harvest, Real vs. Nominal `kWh`), and a per-AC/room breakdown table.
* **Dashboard Card (`custom:hybrid-heating-beta-card`, `v2.5.1`):** Dynamically appears in Home Assistant's card picker **only while BETA is enabled**. Upgraded in `v2.5.1` with a **light/dark HA theme-aware high-contrast palette** and a balanced **2×2 meta grid** showcasing the **`🔋 Battery Autonomy`** tile alongside 24h & All-Time saved `kWh`, learned samples, baseline, active module badges, and live per-AC modulation bars.
