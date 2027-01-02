"""Persistent schedule, multi-week rotation, special days, templates, devices, rooms and heating circuits."""

from __future__ import annotations

import copy
from datetime import date, datetime, timedelta
from typing import Any
from homeassistant.core import HomeAssistant
from homeassistant.helpers.storage import Store
from .const import DIRECT_ELECTRIC_EMITTER_TYPES, DOMAIN, EMITTER_TYPES, FROST_BEHAVIOR_OPTIONS, GAS_CONVECTOR_EMITTER_TYPE, STORAGE_VERSION

DAY_KEYS = ["mon", "tue", "wed", "thu", "fri", "sat", "sun"]
NORMAL_SCHEDULE_OPTION = "normal_schedule"

HUNGARIAN_FIXED_HOLIDAYS = [
    {"id": "hu_01_01", "name_hu": "Újév", "name_en": "New Year's Day", "month": 1, "day": 1, "end_month": 1, "end_day": 1},
    {"id": "hu_03_15", "name_hu": "Nemzeti ünnep (március 15.)", "name_en": "National Day (March 15)", "month": 3, "day": 15, "end_month": 3, "end_day": 15},
    {"id": "hu_05_01", "name_hu": "A munka ünnepe", "name_en": "Labour Day", "month": 5, "day": 1, "end_month": 5, "end_day": 1},
    {"id": "hu_08_20", "name_hu": "Államalapítás ünnepe", "name_en": "State Foundation Day", "month": 8, "day": 20, "end_month": 8, "end_day": 20},
    {"id": "hu_10_23", "name_hu": "Nemzeti ünnep (október 23.)", "name_en": "National Day (October 23)", "month": 10, "day": 23, "end_month": 10, "end_day": 23},
    {"id": "hu_11_01", "name_hu": "Mindenszentek", "name_en": "All Saints' Day", "month": 11, "day": 1, "end_month": 11, "end_day": 1},
    {"id": "hu_12_25", "name_hu": "Karácsony", "name_en": "Christmas", "month": 12, "day": 25, "end_month": 12, "end_day": 26},
]


def _default_day_hours(default_temp: float, default_on: bool = True) -> list[dict[str, Any]]:
    return [{"on": default_on, "temp": default_temp} for _ in range(24)]


def _nearest_monday_iso(ref: date | None = None) -> str:
    d = ref or date.today()
    monday = d - timedelta(days=d.weekday())
    return monday.isoformat()


class ScheduleManager:
    """Manages 1-4 week rotation schedules, special days, templates, devices, rooms, and heating circuits."""

    def __init__(
        self,
        hass: HomeAssistant,
        entry_id: str,
        fancoils: list[str],
        acs: list[str],
        direct_electrics: list[str] | None = None,
        gas_convectors: list[str] | None = None,
    ):
        self.hass = hass
        self.entry_id = entry_id
        self.fancoils = list(fancoils)
        self.acs = list(acs)
        self.direct_electrics = list(direct_electrics or [])
        self.gas_convectors = list(gas_convectors or [])
        self._store = Store(hass, STORAGE_VERSION, f"{DOMAIN}_schedule_{entry_id}")
        self.data: dict[str, Any] = {}
        self.active_season = "winter"
        self.profiles: dict[str, dict[str, Any]] = {}
        self.selected_template_id: str | None = None
        self.heating_circuits: list[dict[str, Any]] = []
        self.rooms: list[dict[str, Any]] = []
        self.passive_gas_convectors: list[dict[str, Any]] = []

    async def async_load(self) -> dict[str, Any]:
        loaded = await self._store.async_load()
        if not isinstance(loaded, dict):
            loaded = {}
        if isinstance(loaded.get("profiles"), dict):
            self.profiles = {
                season: self._normalize(loaded["profiles"].get(season, {}))
                for season in ("winter", "summer")
            }
            self.active_season = loaded.get("active_season", "winter")
            if self.active_season not in self.profiles:
                self.active_season = "winter"
            selected_template_id = loaded.get("selected_template_id")
            self.selected_template_id = (
                str(selected_template_id) if selected_template_id is not None else None
            )
            self.heating_circuits = self._normalize_circuits(loaded.get("heating_circuits", []))
            self.rooms = self._normalize_rooms(loaded.get("rooms", []))
            self.passive_gas_convectors = self._normalize_passive_gas_convectors(
                loaded.get("passive_gas_convectors", [])
            )
        else:
            legacy_profile = self._normalize(loaded)
            self.profiles = {
                "winter": copy.deepcopy(legacy_profile),
                "summer": copy.deepcopy(legacy_profile),
            }
            self.selected_template_id = None
            self.heating_circuits = self._normalize_circuits(loaded.get("heating_circuits", []))
            self.rooms = self._normalize_rooms(loaded.get("rooms", []))
            self.passive_gas_convectors = self._normalize_passive_gas_convectors(
                loaded.get("passive_gas_convectors", [])
            )
        self._migrate_room_wall_thermostats_to_devices()
        self.data = self.profiles[self.active_season]
        if self._find_template(self.selected_template_id) is None:
            self.selected_template_id = None
        await self._persist()
        return self.get_snapshot()

    async def async_save(self, new_data: dict[str, Any] | None = None) -> dict[str, Any]:
        if new_data is not None:
            season = new_data.get("active_season", self.active_season)
            if season in ("winter", "summer"):
                self.active_season = season
            if "heating_circuits" in new_data:
                self.heating_circuits = self._normalize_circuits(new_data.get("heating_circuits", []))
            if "rooms" in new_data:
                self.rooms = self._normalize_rooms(new_data.get("rooms", []))
            if "passive_gas_convectors" in new_data:
                self.passive_gas_convectors = self._normalize_passive_gas_convectors(
                    new_data.get("passive_gas_convectors", [])
                )
            elif "rooms" in new_data:
                self.passive_gas_convectors = self._normalize_passive_gas_convectors(
                    self.passive_gas_convectors
                )
            incoming_profiles = new_data.get("profiles")
            if isinstance(incoming_profiles, dict):
                for profile_season in ("winter", "summer"):
                    raw_profile = incoming_profiles.get(profile_season)
                    if isinstance(raw_profile, dict):
                        self.profiles[profile_season] = self._normalize(raw_profile)
            active_profile = {
                key: value
                for key, value in new_data.items()
                if key not in ("active_season", "profiles", "heating_circuits", "rooms", "passive_gas_convectors", "selected_template_id")
            }
            if active_profile:
                self.profiles[self.active_season] = self._normalize(active_profile)
                shared_device_fields = (
                    "enabled",
                    "priority",
                    "temp_offset",
                    "hysteresis_on",
                    "hysteresis_off",
                    "can_cool",
                    "can_trigger_pump",
                    "room_temp_sensor",
                    "window_sensors",
                    "mirror_thermostats",
                    "emitter_type",
                    "isolation_valve",
                    "isolation_valve_delay_sec",
                    "power_watts",
                    "power_stages",
                    "power_stage_entity",
                    "power_sensor",
                    "frost_only",
                    "frost_behavior",
                    "use_custom_schedule",
                )
                for entity_id, active_device in self.profiles[self.active_season]["devices"].items():
                    for s_name in ("winter", "summer"):
                        target = self.profiles[s_name]["devices"].get(entity_id)
                        if target is not None:
                            for field in shared_device_fields:
                                target[field] = copy.deepcopy(active_device[field])
            self.data = self.profiles[self.active_season]
            if self._find_template(self.selected_template_id) is None:
                self.selected_template_id = None
        await self._persist()
        return self.get_snapshot()

    def _normalize_circuits(self, raw_circuits: Any) -> list[dict[str, Any]]:
        if not isinstance(raw_circuits, list):
            return []
        valid_fancoils = set(self.fancoils)
        result: list[dict[str, Any]] = []
        seen_ids: set[str] = set()
        for idx, c in enumerate(raw_circuits):
            if not isinstance(c, dict):
                continue
            cid = str(c.get("id") or f"circuit_{idx + 1}")
            if cid in seen_ids:
                cid = f"{cid}_{idx + 1}"
            seen_ids.add(cid)
            raw_devs = c.get("devices", [])
            if isinstance(raw_devs, list):
                devs = list(dict.fromkeys(str(d) for d in raw_devs if str(d) in valid_fancoils))
            else:
                devs = []
            result.append({
                "id": cid,
                "name": str(c.get("name") or f"Circuit {idx + 1}").strip() or f"Circuit {idx + 1}",
                "enabled": bool(c.get("enabled", True)),
                "control_entity": str(c.get("control_entity") or "").strip(),
                "control_type": "pump" if str(c.get("control_type")) == "pump" else "valve",
                "valve_open_delay_sec": max(0, min(300, int(c.get("valve_open_delay_sec", 10) if c.get("valve_open_delay_sec") is not None else 10))),
                "is_bypass_circuit": bool(c.get("is_bypass_circuit", False)),
                "auto_shutoff": bool(c.get("auto_shutoff", True)),
                "allow_cooling": bool(c.get("allow_cooling", False)),
                "flow_temp_sensor": str(c.get("flow_temp_sensor") or "").strip(),
                "return_temp_sensor": str(c.get("return_temp_sensor") or "").strip(),
                "devices": devs,
            })
        return result

    def _normalize_rooms(self, raw_rooms: Any) -> list[dict[str, Any]]:
        if not isinstance(raw_rooms, list):
            return []
        valid_devices = set(self.fancoils) | set(self.acs) | set(self.direct_electrics) | set(self.gas_convectors)
        result: list[dict[str, Any]] = []
        seen_ids: set[str] = set()
        for idx, r in enumerate(raw_rooms):
            if not isinstance(r, dict):
                continue
            rid = str(r.get("id") or f"room_{idx + 1}")
            if rid in seen_ids:
                rid = f"{rid}_{idx + 1}"
            seen_ids.add(rid)
            raw_devs = r.get("devices", [])
            devs = (
                list(dict.fromkeys(str(d) for d in raw_devs if str(d) in valid_devices))
                if isinstance(raw_devs, list)
                else []
            )
            raw_walls = r.get("wall_thermostats", [])
            walls = (
                list(dict.fromkeys(str(w).strip() for w in raw_walls if str(w).strip() and str(w).strip() not in valid_devices))
                if isinstance(raw_walls, list)
                else []
            )
            raw_hybrid = r.get("hybrid_mirror_thermostats", [])
            hybrid_mirrors = (
                list(dict.fromkeys(str(w).strip() for w in raw_hybrid if str(w).strip() and str(w).strip() not in valid_devices))
                if isinstance(raw_hybrid, list)
                else []
            )
            mirror_mode = str(r.get("mirror_mode") or "per_device")
            if mirror_mode not in ("per_device", "follow_active"):
                mirror_mode = "per_device"
            result.append({
                "id": rid,
                "name": str(r.get("name") or f"Room {idx + 1}").strip() or f"Room {idx + 1}",
                "room_temp_sensor": str(r.get("room_temp_sensor") or "").strip(),
                "room_humidity_sensor": str(r.get("room_humidity_sensor") or "").strip(),
                "presence_sensor": str(r.get("presence_sensor") or "").strip(),
                "presence_enabled": bool(r.get("presence_enabled", False)),
                "presence_away_delay_min": max(5, min(240, int(r.get("presence_away_delay_min", 45) or 45))),
                "presence_setback_delta": max(0.5, min(5.0, round(float(r.get("presence_setback_delta", 1.5) or 1.5) * 2) / 2)),
                "frost_enabled": bool(r.get("frost_enabled", True)),
                "frost_temp": (
                    max(3.0, min(20.0, round(float(r.get("frost_temp")) * 2) / 2))
                    if r.get("frost_temp") not in (None, "")
                    else None
                ),
                "wall_display_only": bool(r.get("wall_display_only", False)),
                "mirror_mode": mirror_mode,
                "hybrid_mirror_thermostats": hybrid_mirrors,
                "devices": devs,
                "wall_thermostats": walls,
            })
        return result

    def _normalize_passive_gas_convectors(self, raw_items: Any) -> list[dict[str, Any]]:
        """Normalizes passive (dumb) gas convectors. Allows unmonitored entries (empty indicator_entity) so UI/health checker can flag them while coordinator excludes them from math."""
        if not isinstance(raw_items, list):
            return []
        valid_room_ids = {r["id"] for r in self.rooms}
        result: list[dict[str, Any]] = []
        seen_ids: set[str] = set()
        for idx, item in enumerate(raw_items):
            if not isinstance(item, dict):
                continue
            ind = str(item.get("indicator_entity") or "").strip()
            if ind and not (ind.startswith("sensor.") or ind.startswith("binary_sensor.")):
                ind = ""
            rid = str(item.get("room_id") or "").strip()
            if valid_room_ids and rid and rid not in valid_room_ids:
                rid = ""
            cid = str(item.get("id") or f"pgas_{idx + 1}").strip() or f"pgas_{idx + 1}"
            if cid in seen_ids:
                cid = f"{cid}_{idx + 1}"
            seen_ids.add(cid)
            try:
                thr = round(max(25.0, min(90.0, float(item.get("heat_threshold_c", 38.0) or 38.0))), 1)
            except (TypeError, ValueError):
                thr = 38.0
            raw_pem = str(item.get("emitter_type") or GAS_CONVECTOR_EMITTER_TYPE).strip()
            valid_pem = set(DIRECT_ELECTRIC_EMITTER_TYPES) | {GAS_CONVECTOR_EMITTER_TYPE, "radiator", "fancoil", "underfloor", "ceiling"}
            pem = raw_pem if raw_pem in valid_pem else GAS_CONVECTOR_EMITTER_TYPE
            follow_pump = bool(item.get("follow_pump", False)) and (pem in EMITTER_TYPES) and (not ind)
            result.append({
                "id": cid,
                "name": str(item.get("name") or f"Passzív fűtő {idx + 1}").strip() or f"Passzív fűtő {idx + 1}",
                "emitter_type": pem,
                "room_id": rid,
                "indicator_entity": ind,
                "follow_pump": follow_pump,
                "heat_threshold_c": thr,
                "enabled": bool(item.get("enabled", True)),
            })
        return result

    def get_passive_gas_convectors(self) -> list[dict[str, Any]]:
        return copy.deepcopy(self.passive_gas_convectors)

    def get_circuits(self) -> list[dict[str, Any]]:
        return self.heating_circuits

    def get_circuit_for_device(self, entity_id: str) -> dict[str, Any] | None:
        for circuit in self.heating_circuits:
            if circuit.get("enabled") and entity_id in circuit.get("devices", []):
                return circuit
        return None

    def get_rooms(self) -> list[dict[str, Any]]:
        return self.rooms

    def get_room(self, room_id: str) -> dict[str, Any] | None:
        for room in self.rooms:
            if room["id"] == room_id:
                return room
        return None

    def get_room_for_device(self, entity_id: str) -> dict[str, Any] | None:
        for room in self.rooms:
            if entity_id in room.get("devices", []):
                return room
        return None

    def _migrate_room_wall_thermostats_to_devices(self) -> None:
        """One-time migration: moves legacy room-level wall_thermostats onto the room's fancoil(s)."""
        for room in self.rooms:
            legacy_walls = list(room.get("wall_thermostats") or [])
            if not legacy_walls:
                continue
            r_devs = list(room.get("devices") or [])
            if not r_devs:
                continue
            targets = [d for d in r_devs if d in self.fancoils]
            if not targets:
                targets = [r_devs[0]]
            any_already = any(
                bool(self.profiles[self.active_season].get("devices", {}).get(d, {}).get("mirror_thermostats"))
                for d in r_devs
            )
            if not any_already:
                for t_dev in targets:
                    for s_name in ("winter", "summer"):
                        dev_dict = self.profiles.get(s_name, {}).get("devices", {}).get(t_dev)
                        if isinstance(dev_dict, dict):
                            cur = list(dev_dict.get("mirror_thermostats") or [])
                            dev_dict["mirror_thermostats"] = list(dict.fromkeys(cur + legacy_walls))
            room["wall_thermostats"] = []

    def get_device_mirror_thermostats(self, entity_id: str) -> list[str]:
        return list(self.get_device_config(entity_id).get("mirror_thermostats") or [])

    def get_device_for_mirror_thermostat(self, mirror_id: str) -> str | None:
        for dev_id, dcfg in self.data.get("devices", {}).items():
            if mirror_id in (dcfg.get("mirror_thermostats") or []):
                return dev_id
        return None

    def get_room_hybrid_mirrors(self, room: dict[str, Any]) -> list[str]:
        if room.get("mirror_mode") != "follow_active":
            return []
        return list(room.get("hybrid_mirror_thermostats") or [])

    def get_room_for_wall_thermostat(self, entity_id: str) -> dict[str, Any] | None:
        for room in self.rooms:
            if room.get("mirror_mode") == "follow_active" and entity_id in (room.get("hybrid_mirror_thermostats") or []):
                return room
        owner = self.get_device_for_mirror_thermostat(entity_id)
        if owner:
            return self.get_room_for_device(owner)
        for room in self.rooms:
            if entity_id in room.get("wall_thermostats", []):
                return room
        return None

    def get_effective_room_temp_sensor(self, entity_id: str) -> str:
        dev_sensor = self.get_device_config(entity_id).get("room_temp_sensor") or ""
        if dev_sensor:
            return dev_sensor
        room = self.get_room_for_device(entity_id)
        return (room.get("room_temp_sensor") or "") if room else ""

    def get_effective_room_humidity_sensor(self, entity_id: str) -> str:
        room = self.get_room_for_device(entity_id)
        return (room.get("room_humidity_sensor") or "") if room else ""

    async def async_set_active_season(self, season: str) -> None:
        if season not in ("winter", "summer"):
            raise ValueError(f"Unknown heating season: {season}")
        self.active_season = season
        self.data = self.profiles[season]
        await self._persist()

    @property
    def data_templates(self) -> dict[str, dict[str, Any]]:
        return self.data.get("templates", {})

    def get_template_select_options(self) -> list[str]:
        return [
            NORMAL_SCHEDULE_OPTION,
            *(option for option, _ in self._available_template_options()),
        ]

    def get_selected_template_option(self) -> str:
        if self._find_template(self.selected_template_id) is None:
            return NORMAL_SCHEDULE_OPTION
        return next(
            option
            for option, template_id in self._available_template_options()
            if template_id == self.selected_template_id
        )

    def get_selected_template_name(self) -> str | None:
        selected = self._find_template(self.selected_template_id)
        return selected[1]["name"] if selected else None

    async def async_select_template_option(self, option: str) -> None:
        if option in (NORMAL_SCHEDULE_OPTION, "__normal_schedule__"):
            self.selected_template_id = None
        else:
            template_id = next(
                (template_id for label, template_id in self._available_template_options() if label == option),
                None,
            )
            if template_id is None:
                raise ValueError(f"Unknown template option: {option}")
            self.selected_template_id = template_id
        await self._persist()

    def _available_template_options(self) -> list[tuple[str, str]]:
        templates = dict(self.data_templates)
        if self.selected_template_id and self.selected_template_id not in templates:
            selected = self._find_template(self.selected_template_id)
            if selected:
                templates[self.selected_template_id] = selected[1]

        name_counts: dict[str, int] = {}
        for template in templates.values():
            name_counts[template["name"]] = name_counts.get(template["name"], 0) + 1
        return [
            (
                template["name"]
                if name_counts[template["name"]] == 1
                else f"{template['name']} ({template_id})",
                template_id,
            )
            for template_id, template in templates.items()
        ]

    def _find_template(self, template_id: str | None) -> tuple[str, dict[str, Any]] | None:
        if template_id is None:
            return None
        for season, profile in self.profiles.items():
            template = profile.get("templates", {}).get(template_id)
            if template is not None:
                return season, template
        return None

    async def _persist(self) -> None:
        await self._store.async_save({
            "active_season": self.active_season,
            "selected_template_id": self.selected_template_id,
            "heating_circuits": self.heating_circuits,
            "rooms": self.rooms,
            "passive_gas_convectors": self.passive_gas_convectors,
            "profiles": self.profiles,
        })

    def get_snapshot(self) -> dict[str, Any]:
        return {
            "active_season": self.active_season,
            "selected_template_id": self.selected_template_id,
            "heating_circuits": copy.deepcopy(self.heating_circuits),
            "rooms": copy.deepcopy(self.rooms),
            "passive_gas_convectors": copy.deepcopy(self.passive_gas_convectors),
            "profiles": copy.deepcopy(self.profiles),
            **copy.deepcopy(self.data),
        }

    def _normalize(self, raw: dict[str, Any]) -> dict[str, Any]:
        cycle_weeks = int(raw.get("cycle_weeks", 1))
        if cycle_weeks not in (1, 2, 3, 4):
            cycle_weeks = 1

        cycle_start = raw.get("cycle_start_monday")
        try:
            parsed = date.fromisoformat(cycle_start) if cycle_start else date.today()
            parsed = parsed - timedelta(days=parsed.weekday())
            cycle_start = parsed.isoformat()
        except (TypeError, ValueError):
            cycle_start = _nearest_monday_iso()

        raw_devices = raw.get("devices", {}) if isinstance(raw.get("devices"), dict) else {}
        devices: dict[str, dict[str, Any]] = {}

        def _norm_weeks_dict(raw_w: Any, def_t: float) -> dict[str, dict[str, list[dict[str, Any]]]]:
            rw = raw_w if isinstance(raw_w, dict) else {}
            out_w: dict[str, dict[str, list[dict[str, Any]]]] = {}
            for w in range(1, 5):
                wk = str(w)
                w_data = rw.get(wk, {}) if isinstance(rw.get(wk), dict) else {}
                week_norm: dict[str, list[dict[str, Any]]] = {}
                for day in DAY_KEYS:
                    hours = w_data.get(day)
                    if isinstance(hours, list) and len(hours) == 24:
                        norm_hours = []
                        for h in hours:
                            if isinstance(h, dict):
                                is_on = bool(h.get("on", True))
                                try:
                                    t_val = float(h.get("temp", def_t))
                                except (TypeError, ValueError):
                                    t_val = def_t
                                norm_hours.append({"on": is_on, "temp": round(t_val * 2) / 2})
                            else:
                                norm_hours.append({"on": True, "temp": def_t})
                        week_norm[day] = norm_hours
                    else:
                        week_norm[day] = _default_day_hours(def_t, True)
                out_w[wk] = week_norm
            return out_w

        had_master_weeks = isinstance(raw.get("master_weeks"), dict)
        if had_master_weeks:
            master_weeks = _norm_weeks_dict(raw.get("master_weeks"), 21.0)
        else:
            seed_weeks = None
            for _d in raw_devices.values():
                if isinstance(_d, dict) and isinstance(_d.get("weeks"), dict):
                    seed_weeks = _d["weeks"]
                    break
            master_weeks = _norm_weeks_dict(seed_weeks, 21.0)

        all_entities = (
            [(e, "fancoil", 22.0, 0) for e in self.fancoils]
            + [(e, "ac", 19.5, idx + 1) for idx, e in enumerate(self.acs)]
            + [(e, "direct_electric", 20.5, idx + 1) for idx, e in enumerate(self.direct_electrics)]
            + [(e, "gas_convector", 21.0, 0) for e in self.gas_convectors]
        )

        for entity_id, dev_type, def_temp, def_prio in all_entities:
            existing = raw_devices.get(entity_id, {}) if isinstance(raw_devices.get(entity_id), dict) else {}
            raw_weeks = existing.get("weeks", {}) if isinstance(existing.get("weeks"), dict) else {}
            weeks: dict[str, dict[str, list[dict[str, Any]]]] = {}
            for w in range(1, 5):
                wk = str(w)
                w_data = raw_weeks.get(wk, {}) if isinstance(raw_weeks.get(wk), dict) else {}
                week_norm: dict[str, list[dict[str, Any]]] = {}
                for day in DAY_KEYS:
                    hours = w_data.get(day)
                    if isinstance(hours, list) and len(hours) == 24:
                        norm_hours = []
                        for h in hours:
                            if isinstance(h, dict):
                                is_on = bool(h.get("on", True))
                                try:
                                    t = float(h.get("temp", def_temp))
                                except (TypeError, ValueError):
                                    t = def_temp
                                norm_hours.append({"on": is_on, "temp": round(t * 2) / 2})
                            else:
                                norm_hours.append({"on": True, "temp": def_temp})
                        week_norm[day] = norm_hours
                    else:
                        week_norm[day] = _default_day_hours(def_temp, True)
                weeks[wk] = week_norm

            try:
                raw_offset = float(existing.get("temp_offset", 0.0))
            except (TypeError, ValueError):
                raw_offset = 0.0
            temp_offset = max(-5.0, min(5.0, round(raw_offset * 2) / 2))

            is_switch_ent = str(entity_id).startswith(("switch.", "input_boolean."))
            if dev_type in ("fancoil", "direct_electric", "gas_convector"):
                def_h_on = 0.3 if (is_switch_ent and dev_type in ("direct_electric", "gas_convector")) else 0.0
                def_h_off = 0.2 if (is_switch_ent and dev_type in ("direct_electric", "gas_convector")) else 0.0
                try:
                    raw_hon = existing.get("hysteresis_on", def_h_on)
                    h_on = round(max(0.0, min(3.0, float(def_h_on if raw_hon is None else raw_hon))), 1)
                except (TypeError, ValueError):
                    h_on = def_h_on
                try:
                    raw_hoff = existing.get("hysteresis_off", def_h_off)
                    h_off = round(max(0.0, min(3.0, float(def_h_off if raw_hoff is None else raw_hoff))), 1)
                except (TypeError, ValueError):
                    h_off = def_h_off
            else:
                h_on = 0.0
                h_off = 0.0

            raw_em = str(existing.get("emitter_type") or "")
            if dev_type == "fancoil":
                norm_em = raw_em if raw_em in ("fancoil", "radiator", "underfloor", "ceiling") else "fancoil"
            elif dev_type == "direct_electric":
                norm_em = raw_em if raw_em in DIRECT_ELECTRIC_EMITTER_TYPES else "electric_convector"
            elif dev_type == "gas_convector":
                norm_em = GAS_CONVECTOR_EMITTER_TYPE
            else:
                norm_em = "ac"

            norm_stages: list[int] = []
            if dev_type == "direct_electric":
                raw_stages = existing.get("power_stages", [])
                if isinstance(raw_stages, str):
                    parts = [p.strip() for p in raw_stages.replace(";", ",").replace("-", ",").split(",") if p.strip()]
                elif isinstance(raw_stages, list):
                    parts = raw_stages
                else:
                    parts = []
                parsed_s: list[int] = []
                for ps in parts:
                    try:
                        sv = int(round(float(ps)))
                        if 50 <= sv <= 15000:
                            parsed_s.append(sv)
                    except (TypeError, ValueError):
                        continue
                norm_stages = sorted(set(parsed_s))
                try:
                    raw_pw = existing.get("power_watts", norm_stages[-1] if norm_stages else 1500)
                    norm_pw = max(50, min(15000, int(round(float(raw_pw or 1500)))))
                except (TypeError, ValueError):
                    norm_pw = norm_stages[-1] if norm_stages else 1500
                stage_ent = str(existing.get("power_stage_entity") or "").strip()
                pwr_sensor = str(existing.get("power_sensor") or "").strip()
            elif dev_type == "ac":
                try:
                    raw_pw = existing.get("power_watts", 0)
                    norm_pw = max(0, min(15000, int(round(float(raw_pw or 0)))))
                except (TypeError, ValueError):
                    norm_pw = 0
                stage_ent = ""
                pwr_sensor = str(existing.get("power_sensor") or "").strip()
            else:
                norm_pw = 0
                stage_ent = ""
                pwr_sensor = ""

            devices[entity_id] = {
                "type": dev_type,
                "emitter_type": norm_em,
                "enabled": bool(existing.get("enabled", True)),
                "priority": int(existing.get("priority", def_prio)) if dev_type in ("ac", "direct_electric") else 0,
                "temp_offset": temp_offset,
                "hysteresis_on": h_on,
                "hysteresis_off": h_off,
                "can_cool": bool(existing.get("can_cool", dev_type == "ac")) if dev_type in ("ac", "fancoil") else False,
                "can_trigger_pump": bool(existing.get("can_trigger_pump", True)) if dev_type == "fancoil" else False,
                "room_temp_sensor": existing.get("room_temp_sensor") or "",
                "window_sensors": self._normalize_window_sensors(existing),
                "mirror_thermostats": self._normalize_mirror_thermostats(existing),
                "isolation_valve": str(existing.get("isolation_valve") or "").strip() if dev_type == "fancoil" else "",
                "isolation_valve_delay_sec": max(0, min(300, int(existing.get("isolation_valve_delay_sec", 10) if existing.get("isolation_valve_delay_sec") is not None else 10))) if dev_type == "fancoil" else 0,
                "power_watts": norm_pw,
                "power_stages": norm_stages,
                "power_stage_entity": stage_ent,
                "power_sensor": pwr_sensor,
                "frost_only": bool(existing.get("frost_only", False)) if dev_type == "direct_electric" else False,
                "frost_behavior": (
                    str(existing.get("frost_behavior"))
                    if dev_type == "direct_electric" and str(existing.get("frost_behavior")) in FROST_BEHAVIOR_OPTIONS
                    else "full"
                ),
                "use_custom_schedule": bool(
                    existing.get(
                        "use_custom_schedule",
                        bool((not had_master_weeks) and (entity_id in raw_devices)),
                    )
                ),
                "weeks": weeks,
            }

        raw_templates = raw.get("templates", {}) if isinstance(raw.get("templates"), dict) else {}
        templates: dict[str, dict[str, Any]] = {}
        for tid, tpl in raw_templates.items():
            if not isinstance(tpl, dict):
                continue
            tpl_devs = tpl.get("devices", {}) if isinstance(tpl.get("devices"), dict) else {}
            norm_tpl_devs = {}
            for entity_id, _, def_temp, _ in all_entities:
                hours = tpl_devs.get(entity_id)
                if isinstance(hours, list) and len(hours) == 24:
                    norm_tpl_devs[entity_id] = [
                        {
                            "on": bool(h.get("on", True)) if isinstance(h, dict) else True,
                            "temp": round(float(h.get("temp", def_temp)) * 2) / 2
                            if isinstance(h, dict)
                            else def_temp,
                        }
                        for h in hours
                    ]
                else:
                    norm_tpl_devs[entity_id] = _default_day_hours(def_temp, True)
            templates[str(tid)] = {
                "name": str(tpl.get("name", tid)),
                "devices": norm_tpl_devs,
            }

        raw_specials = raw.get("special_days", []) if isinstance(raw.get("special_days"), list) else []
        special_days: list[dict[str, Any]] = []
        for idx, sp in enumerate(raw_specials):
            if not isinstance(sp, dict):
                continue
            start_s = str(sp.get("start_date", ""))
            end_s = str(sp.get("end_date", start_s))
            try:
                d1 = date.fromisoformat(start_s)
                d2 = date.fromisoformat(end_s)
                if d2 < d1:
                    d2 = d1
            except ValueError:
                continue

            sp_type = sp.get("type", "use_cycle_day")
            if sp_type not in ("use_cycle_day", "vacation", "template"):
                sp_type = "use_cycle_day"

            ret_hour = sp.get("return_hour")
            if ret_hour in ("", None):
                ret_hour_val = None
            else:
                try:
                    ret_hour_val = max(0, min(23, int(ret_hour)))
                except (TypeError, ValueError):
                    ret_hour_val = None

            try:
                vac_temp = round(float(sp.get("vacation_temp", 16.5)) * 2) / 2
            except (TypeError, ValueError):
                vac_temp = 16.5

            special_days.append({
                "id": str(sp.get("id") or f"sp_{idx}_{start_s}"),
                "name": str(sp.get("name") or "Special Day"),
                "start_date": d1.isoformat(),
                "end_date": d2.isoformat(),
                "repeat_yearly": bool(sp.get("repeat_yearly", False)),
                "type": sp_type,
                "cycle_week": max(1, min(4, int(sp.get("cycle_week", 1)))),
                "cycle_day": sp.get("cycle_day") if sp.get("cycle_day") in DAY_KEYS else "sun",
                "vacation_temp": vac_temp,
                "return_hour": ret_hour_val,
                "template_id": str(sp.get("template_id") or ""),
            })

        return {
            "cycle_weeks": cycle_weeks,
            "cycle_start_monday": cycle_start,
            "master_weeks": master_weeks,
            "devices": devices,
            "templates": templates,
            "special_days": special_days,
        }

    def _normalize_mirror_thermostats(self, device: dict[str, Any]) -> list[str]:
        valid_controlled = set(self.fancoils) | set(self.acs) | set(self.direct_electrics) | set(self.gas_convectors)
        raw = device.get("mirror_thermostats")
        if isinstance(raw, list):
            return list(dict.fromkeys(
                str(s).strip() for s in raw if str(s).strip() and str(s).strip() not in valid_controlled
            ))
        return []

    @staticmethod
    def _normalize_window_sensors(device: dict[str, Any]) -> list[str]:
        sensors = device.get("window_sensors")
        if isinstance(sensors, list):
            return list(dict.fromkeys(str(sensor) for sensor in sensors if sensor))
        legacy_sensor = device.get("window_sensor")
        return [str(legacy_sensor)] if legacy_sensor else []

    def add_hungarian_fixed_holidays(self, lang: str = "en", year: int | None = None) -> int:
        yr = year or date.today().year
        use_hu = (lang or "en").lower().startswith("hu")
        existing_keys = {
            (sp["start_date"][5:], sp["end_date"][5:], sp["repeat_yearly"])
            for sp in self.data.get("special_days", [])
        }
        added = 0
        for hol in HUNGARIAN_FIXED_HOLIDAYS:
            s_md = f"{hol['month']:02d}-{hol['day']:02d}"
            e_md = f"{hol['end_month']:02d}-{hol['end_day']:02d}"
            if (s_md, e_md, True) in existing_keys:
                continue
            self.data["special_days"].append({
                "id": hol["id"],
                "name": hol["name_hu"] if use_hu else hol["name_en"],
                "start_date": f"{yr}-{s_md}",
                "end_date": f"{yr}-{e_md}",
                "repeat_yearly": True,
                "type": "use_cycle_day",
                "cycle_week": 1,
                "cycle_day": "sun",
                "vacation_temp": 16.5,
                "return_hour": None,
                "template_id": "",
            })
            added += 1
        return added

    def get_cycle_position(self, today: date) -> tuple[int, str]:
        cycle_weeks = self.data.get("cycle_weeks", 1)
        start = date.fromisoformat(self.data["cycle_start_monday"])
        delta_days = (today - start).days
        week_num = ((delta_days // 7) % cycle_weeks) + 1
        day_key = DAY_KEYS[today.weekday()]
        return week_num, day_key

    def _matches_special(self, sp: dict[str, Any], now_local: datetime) -> tuple[bool, bool]:
        today = now_local.date()
        d1 = date.fromisoformat(sp["start_date"])
        d2 = date.fromisoformat(sp["end_date"])

        if sp.get("repeat_yearly"):
            md_today = (today.month, today.day)
            md1 = (d1.month, d1.day)
            md2 = (d2.month, d2.day)
            if md1 <= md2:
                in_range = md1 <= md_today <= md2
            else:
                in_range = md_today >= md1 or md_today <= md2
            is_last_day = md_today == md2
        else:
            in_range = d1 <= today <= d2
            is_last_day = today == d2

        if not in_range:
            return False, False

        if sp["type"] == "vacation" and is_last_day and sp.get("return_hour") is not None:
            if now_local.hour >= int(sp["return_hour"]):
                return False, True

        return True, False

    def get_active_special(self, now_local: datetime) -> dict[str, Any] | None:
        prio = {"vacation": 3, "template": 2, "use_cycle_day": 1}
        matched = []
        for sp in self.data.get("special_days", []):
            ok, _ = self._matches_special(sp, now_local)
            if ok:
                matched.append(sp)
        if not matched:
            return None
        matched.sort(key=lambda x: prio.get(x["type"], 0), reverse=True)
        return matched[0]

    def get_device_config(self, entity_id: str) -> dict[str, Any]:
        if entity_id in self.acs:
            fb_type = "ac"
        elif entity_id in self.direct_electrics:
            fb_type = "direct_electric"
        elif entity_id in self.gas_convectors:
            fb_type = "gas_convector"
        else:
            fb_type = "fancoil"
        return self.data.get("devices", {}).get(entity_id, {
            "type": fb_type,
            "emitter_type": (
                "electric_convector" if fb_type == "direct_electric"
                else (GAS_CONVECTOR_EMITTER_TYPE if fb_type == "gas_convector" else fb_type)
            ),
            "enabled": True,
            "priority": 1,
            "temp_offset": 0.0,
            "hysteresis_on": 0.0,
            "hysteresis_off": 0.0,
            "can_cool": fb_type == "ac",
            "can_trigger_pump": fb_type == "fancoil",
            "room_temp_sensor": "",
            "window_sensors": [],
            "mirror_thermostats": [],
            "power_watts": 1500 if fb_type == "direct_electric" else 0,
            "power_stages": [],
            "power_stage_entity": "",
            "power_sensor": "",
            "frost_only": False,
            "frost_behavior": "full",
            "use_custom_schedule": False,
        })

    def get_ordered_acs(self) -> list[str]:
        return sorted(
            self.acs,
            key=lambda e: (self.get_device_config(e).get("priority", 99), self.acs.index(e)),
        )

    def get_ordered_direct_electrics(self) -> list[str]:
        return sorted(
            self.direct_electrics,
            key=lambda e: (self.get_device_config(e).get("priority", 99), self.direct_electrics.index(e)),
        )

    def resolve_device_slot(self, entity_id: str, now_local: datetime) -> dict[str, Any]:
        dev = self.get_device_config(entity_id)
        enabled = bool(dev.get("enabled", True))
        hour = now_local.hour
        week_num, day_key = self.get_cycle_position(now_local.date())
        selected_template_entry = self._find_template(self.selected_template_id)
        selected_template = selected_template_entry[1] if selected_template_entry else None
        if selected_template and entity_id in selected_template.get("devices", {}):
            cell = selected_template["devices"][entity_id][hour]
            return {
                "enabled": enabled,
                "on": enabled and bool(cell["on"]),
                "temp": float(cell["temp"]),
                "slot_key": (
                    f"selected_template:{self.selected_template_id}:"
                    f"{hour}:{cell['on']}:{cell['temp']}"
                ),
                "source": "selected_template",
                "is_vacation": False,
                "special_name": selected_template["name"],
                "cycle_week": week_num,
                "cycle_day": day_key,
            }
        special = self.get_active_special(now_local)

        if special is not None:
            sp_type = special["type"]
            sp_name = special["name"]
            if sp_type == "vacation":
                temp = float(special.get("vacation_temp", 16.5))
                return {
                    "enabled": enabled,
                    "on": enabled,
                    "temp": temp,
                    "slot_key": f"vac:{special['id']}:{temp}",
                    "source": "vacation",
                    "is_vacation": True,
                    "special_name": sp_name,
                    "cycle_week": week_num,
                    "cycle_day": day_key,
                }
            if sp_type == "template":
                tpl = self.data.get("templates", {}).get(special.get("template_id", ""))
                if tpl and entity_id in tpl.get("devices", {}):
                    cell = tpl["devices"][entity_id][hour]
                    return {
                        "enabled": enabled,
                        "on": enabled and bool(cell["on"]),
                        "temp": float(cell["temp"]),
                        "slot_key": f"tpl:{special['template_id']}:{hour}:{cell['on']}:{cell['temp']}",
                        "source": "special_template",
                        "is_vacation": False,
                        "special_name": sp_name,
                        "cycle_week": week_num,
                        "cycle_day": day_key,
                    }
            use_custom = bool(dev.get("use_custom_schedule", False))
            weeks_src = (
                dev["weeks"]
                if (use_custom or not isinstance(self.data.get("master_weeks"), dict))
                else self.data["master_weeks"]
            )
            if sp_type == "use_cycle_day":
                w_str = str(special.get("cycle_week", 1))
                d_key = special.get("cycle_day", "sun")
                cell = weeks_src[w_str][d_key][hour]
                return {
                    "enabled": enabled,
                    "on": enabled and bool(cell["on"]),
                    "temp": float(cell["temp"]),
                    "slot_key": f"spday:{special['id']}:{'c' if use_custom else 'm'}:{w_str}:{d_key}:{hour}:{cell['on']}:{cell['temp']}",
                    "source": "special_cycle",
                    "is_vacation": False,
                    "special_name": sp_name,
                    "cycle_week": int(w_str),
                    "cycle_day": d_key,
                    "uses_master": not use_custom,
                }

        use_custom = bool(dev.get("use_custom_schedule", False))
        weeks_src = (
            dev["weeks"]
            if (use_custom or not isinstance(self.data.get("master_weeks"), dict))
            else self.data["master_weeks"]
        )
        cell = weeks_src[str(week_num)][day_key][hour]
        return {
            "enabled": enabled,
            "on": enabled and bool(cell["on"]),
            "temp": float(cell["temp"]),
            "slot_key": f"cyc:{'c' if use_custom else 'm'}:{week_num}:{day_key}:{hour}:{cell['on']}:{cell['temp']}",
            "source": "cycle" if use_custom else "master_cycle",
            "is_vacation": False,
            "special_name": None,
            "cycle_week": week_num,
            "cycle_day": day_key,
            "uses_master": not use_custom,
        }


    def find_next_slot_change(
        self, entity_id: str, now_local: datetime, max_lookahead_min: int = 180
    ) -> dict[str, Any] | None:
        """Looks ahead hour-by-hour up to max_lookahead_min for the next setpoint or on/off transition."""
        cur = self.resolve_device_slot(entity_id, now_local)
        cur_on = bool(cur.get("on", False))
        cur_temp = float(cur.get("temp", 21.0))

        next_hour_dt = now_local.replace(minute=0, second=0, microsecond=0) + timedelta(hours=1)
        for step in range(max(1, (max_lookahead_min // 60) + 2)):
            probe = next_hour_dt + timedelta(hours=step)
            mins_until = (probe - now_local).total_seconds() / 60.0
            if mins_until <= 0:
                continue
            if mins_until > max_lookahead_min:
                break
            fut = self.resolve_device_slot(entity_id, probe)
            fut_on = bool(fut.get("on", False))
            fut_temp = float(fut.get("temp", 21.0))
            if fut_on != cur_on or abs(fut_temp - cur_temp) >= 0.4:
                return {
                    "minutes_until": round(mins_until, 1),
                    "target_hour": probe.strftime("%H:%M"),
                    "next_on": fut_on,
                    "next_temp": fut_temp,
                    "cur_on": cur_on,
                    "cur_temp": cur_temp,
                    "direction": (
                        "up"
                        if (fut_on and (not cur_on or fut_temp > cur_temp + 0.3))
                        else "down"
                    ),
                }
        return None
