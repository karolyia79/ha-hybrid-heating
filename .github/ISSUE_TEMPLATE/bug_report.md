---
name: Bug Report
about: Report a bug or unexpected behavior in Hybrid Heating Controller
title: "[Bug]: "
labels: bug
assignees: karolyia79
---

## Environment

- **Hybrid Heating Controller version:** `v2.5.2` *(check the top-left version badge in the panel)*
- **Home Assistant Core version:** *(e.g. `2025.x.x`)*
- **Installation method:** HACS / Manual

## Active Subsystems

Mark all subsystems enabled in your setup with `[x]`:

- [ ] Solid-Fuel Boiler + Buffer Tank
- [ ] Fancoils / Hydronic Circuits (radiators / underfloor / zone valves)
- [ ] Split ACs
- [ ] Solar PV
- [ ] Battery Storage (SOC)
- [ ] Solar Thermal Collectors
- [ ] Air-to-Water (A2W) Heat Pump
- [ ] Gas Boiler
- [ ] Direct Electric Heaters (SCOP 1)
- [ ] Gas Convectors (Smart / Passive)
- [ ] Pump Eco Mode
- [ ] Optional BETA DC-Inverter Engine
- [ ] Standalone ML-DB (`hybrid_heating_ml.db`) / AI–ML Bridge

## Bug Description

Describe clearly what went wrong.

## Steps to Reproduce

1. Go to '...'
2. Change / trigger '...'
3. Observe '...'

## Expected Behavior

What did you expect the controller or UI to do instead?

## Screenshots / SCADA View

*(Optional: attach a screenshot of the Live SCADA view, Config Health Checker banner, or Lovelace card.)*

## Home Assistant Logs

```text
Paste relevant entries from Settings -> System -> Logs (custom_components.hybrid_heating) here.
```

## Hybrid Heating Decision Log

```text
Paste the relevant lines from the Decision Log (Live Status / Operations & Entities tab) here.
```
