/* Hybrid Heating Controller — Built-in Lovelace Dashboard Card & Visual Editor (v1.8.2) */

(() => {
  const CARD_VERSION = "1.8.2";

  const I18N = {
    hu: {
      title_default: "Hibrid Fűtés",
      loading: "Hibrid Fűtés betöltése…",
      not_loaded: "A Hybrid Heating Controller integráció még nem aktív.",
      open_panel: "Teljes vezérlő",
      mode_auto: "Auto",
      mode_comfort: "Komfort",
      mode_cooling: "Hűtés",
      mode_paused: "Szünet",
      boost_btn: "Boost",
      boost_active: "Boost {min}p",
      clear_overrides: "Kézi törlése ({count})",
      away_active: "Távollét (Eco) aktív",
      away_clear: "Hazajöttem",
      fire_reminder: "Tűz megrakása javasolt — hűl a puffer!",
      overheat_alert: "Puffer túlmelegedés-védelem aktív!",
      frost_alert: "Fagyvédelem aktív!",
      sensor_fault: "Szenzorhiba — ellenőrizd a hőmérőket!",
      dew_guard: "Harmatpont-védelem aktív (párásodás ellen)",
      dry_run: "TESZT ÜZEMMÓD (nem küld parancsot)",
      buffer: "Puffer",
      return_short: "Visszat.",
      pump_on: "Szivattyú BE",
      pump_off: "Szivattyú KI",
      pv: "Napelem",
      cov_short: "Fedezet",
      battery: "Akku",
      temps: "Hőmérséklet",
      indoor: "Belső",
      outdoor: "Külső",
      dew_point: "Harmatp.",
      solar_thermal: "Napkollektor",
      a2w: "Hőszivattyú",
      gas: "Gázkazán",
      rooms_title: "Helyiségek",
      standalone_title: "További hőleadók",
      standby: "Készenlét",
      off: "Ki",
      manual_short: "Kézi",
      hybrid_short: "Hibrid",
      heating: "Fűtés",
      cooling: "Hűtés",
      active: "Aktív",
      idle: "Készenlét",
      min_short: "p",
      modes: {
        pure_pv: "Tiszta Napelem (PV)",
        battery_ac: "Akkumulátoros klíma",
        fancoil_buffer: "Pufferes / Fás fűtés",
        a2w_heating: "Hőszivattyús fűtés",
        a2w_pv_buffer: "Hőszivattyú PV-töltés",
        gas_heating: "Gázkazán fűtés",
        cooling_pv: "Napelemes hűtés",
        cooling_battery: "Akkus hűtés",
        cooling_ac: "Klímás hűtés",
        cooling_a2w: "Hőszivattyús hűtés",
        away_eco: "Távollét (Eco)",
        bivalent_comfort: "Bivalens komfort",
        min_temp_fallback: "Minimum hőfok védelem",
        standby: "Készenlét",
        paused: "Szüneteltetve",
        summer_standby: "Nyári készenlét",
        frost_only: "Fagyvédelem",
        sensor_fault: "Szenzorhiba",
        buffer_overheat: "Puffer túlmelegedés",
        boost: "Gyorsfűtés (Boost)",
      },
      reasons: {
        pv_surplus: "PV többlet fedezi a klímákat",
        battery_available: "Akku töltöttség elég a fűtéshez",
        buffer_ready: "Meleg puffer, vizes kör fűt",
        a2w_heating: "Levegő-víz hőszivattyú fűt",
        a2w_pv_buffer: "PV többlet puffert tölt",
        gas_heating: "Gázkazán fűt",
        cooling_pv: "PV többletből hűt",
        cooling_battery: "Akkuból hűt",
        cooling_ac: "Klímák hűtenek",
        cooling_a2w: "Vizes kör hűt",
        away_or_vacation: "Távollét / szabadság mód",
        mild_outdoor: "Enyhe külső idő — komfort klíma",
        indoor_below_minimum: "Belső hőmérséklet minimum alatt",
        no_heating_demand: "Nincs aktuális fűtési igény",
        manual_pause: "Kézzel szüneteltetve",
        summer_standby: "Nyári fűtés-tiltás",
        frost_protection: "Fagyvédelem aktív",
        sensor_fault: "Hiányzó hőmérséklet szenzor",
        buffer_overheat: "Vész-hőleadás aktív",
        boost_active: "Gyorsfűtés fut",
      },
      active_schedule: "Aktív órarend",
      normal_schedule: "Normál órarend",
      season_winter: "Téli",
      season_summer: "Nyári",
      editor: {
        title: "Kártya címe (opcionális)",
        title_placeholder: "Hibrid Fűtés",
        compact: "Kompakt elrendezés (telefon / családi nézet)",
        show_controls: "Üzemmódváltó és Boost sáv megjelenítése",
        show_schedule_selector: "Aktív fűtési órarend (sablon) és évszak választó",
        show_telemetry: "Puffer, napelem, akku és hőmérséklet csempék",
        show_rooms: "Helyiségek élő hőfok-vezérlése (− / +)",
        show_standalone: "Szobához nem rendelt önálló eszközök",
        show_panel_link: "„Teljes vezérlő” ugrógomb a fejlécben",
      },
    },
    en: {
      title_default: "Hybrid Heating",
      loading: "Loading Hybrid Heating…",
      not_loaded: "Hybrid Heating Controller integration is not loaded yet.",
      open_panel: "Full Panel",
      mode_auto: "Auto",
      mode_comfort: "Comfort",
      mode_cooling: "Cooling",
      mode_paused: "Pause",
      boost_btn: "Boost",
      boost_active: "Boost {min}m",
      clear_overrides: "Clear Manual ({count})",
      away_active: "Auto-Away Eco Active",
      away_clear: "I'm Home",
      fire_reminder: "Time to stoke the fire — buffer is cooling!",
      overheat_alert: "Buffer overheat dump active!",
      frost_alert: "Frost protection active!",
      sensor_fault: "Sensor fault — check temperature sensors!",
      dew_guard: "Dew-point guard active (condensation protection)",
      dry_run: "DRY-RUN MODE (no physical commands sent)",
      buffer: "Buffer",
      return_short: "Return",
      pump_on: "Pump ON",
      pump_off: "Pump OFF",
      pv: "Solar PV",
      cov_short: "Coverage",
      battery: "Battery",
      temps: "Temperatures",
      indoor: "Indoor",
      outdoor: "Outdoor",
      dew_point: "Dew pt.",
      solar_thermal: "Solar Thermal",
      a2w: "Heat Pump",
      gas: "Gas Boiler",
      rooms_title: "Rooms",
      standalone_title: "Other Emitters",
      standby: "Standby",
      off: "Off",
      manual_short: "Manual",
      hybrid_short: "Hybrid",
      heating: "Heating",
      cooling: "Cooling",
      active: "Active",
      idle: "Standby",
      min_short: "m",
      modes: {
        pure_pv: "Pure Solar PV",
        battery_ac: "Battery AC Heating",
        fancoil_buffer: "Wood / Buffer Heating",
        a2w_heating: "A2W Heat Pump",
        a2w_pv_buffer: "A2W PV Buffer Charge",
        gas_heating: "Gas Boiler Heating",
        cooling_pv: "Solar PV Cooling",
        cooling_battery: "Battery Cooling",
        cooling_ac: "AC Cooling",
        cooling_a2w: "Hydronic Cooling",
        away_eco: "Away Eco",
        bivalent_comfort: "Bivalent Comfort",
        min_temp_fallback: "Min Temp Fallback",
        standby: "Standby",
        paused: "Paused",
        summer_standby: "Summer Standby",
        frost_only: "Frost Protection",
        sensor_fault: "Sensor Fault",
        buffer_overheat: "Buffer Overheat",
        boost: "Boost Heating",
      },
      reasons: {
        pv_surplus: "PV surplus covers AC load",
        battery_available: "Battery SOC sufficient for heating",
        buffer_ready: "Buffer hot, hydronic loop heating",
        a2w_heating: "Air-to-water heat pump heating",
        a2w_pv_buffer: "PV surplus charging buffer tank",
        gas_heating: "Gas boiler heating",
        cooling_pv: "Cooling from PV surplus",
        cooling_battery: "Cooling from battery",
        cooling_ac: "Split ACs cooling",
        cooling_a2w: "Hydronic cooling active",
        away_or_vacation: "Away / vacation setback",
        mild_outdoor: "Mild outdoor — comfort AC",
        indoor_below_minimum: "Indoor below minimum threshold",
        no_heating_demand: "No active heating demand",
        manual_pause: "Paused manually",
        summer_standby: "Summer heating cutoff",
        frost_protection: "Frost protection active",
        sensor_fault: "Missing temperature sensor",
        buffer_overheat: "Emergency heat dump active",
        boost_active: "Boost heating active",
      },
      active_schedule: "Active schedule",
      normal_schedule: "Normal schedule",
      season_winter: "Winter",
      season_summer: "Summer",
      editor: {
        title: "Card title (optional)",
        title_placeholder: "Hybrid Heating",
        compact: "Compact layout (mobile / family view)",
        show_controls: "Show mode selector & Boost bar",
        show_schedule_selector: "Show active heating schedule (template) & season selector",
        show_telemetry: "Show buffer, solar PV, battery & temp tiles",
        show_rooms: "Show interactive room cards (− / +)",
        show_standalone: "Show unassigned standalone emitters",
        show_panel_link: "Show \"Full Panel\" button in header",
      },
    },
  };

  function esc(str) {
    return String(str ?? "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  function fmtTemp(v, digits = 1) {
    if (v === null || v === undefined || Number.isNaN(Number(v))) return "—";
    return `${Number(v).toFixed(digits)}°C`;
  }

  function fmtPower(w) {
    if (w === null || w === undefined || Number.isNaN(Number(w))) return "—";
    const num = Number(w);
    if (Math.abs(num) >= 1000) return `${(num / 1000).toFixed(2)} kW`;
    return `${Math.round(num)} W`;
  }

  function modeTheme(mode) {
    switch (mode) {
      case "fancoil_buffer":
        return { accent: "#ef6c00", bg: "rgba(239, 108, 0, 0.16)", icon: "🔥" };
      case "pure_pv":
      case "a2w_pv_buffer":
      case "cooling_pv":
        return { accent: "#f9a825", bg: "rgba(249, 168, 37, 0.18)", icon: "☀" };
      case "battery_ac":
      case "cooling_battery":
        return { accent: "#2e7d32", bg: "rgba(46, 125, 50, 0.18)", icon: "🔋" };
      case "bivalent_comfort":
      case "min_temp_fallback":
      case "a2w_heating":
        return { accent: "#0288d1", bg: "rgba(2, 136, 209, 0.16)", icon: "♨" };
      case "gas_heating":
        return { accent: "#d84315", bg: "rgba(216, 67, 21, 0.16)", icon: "🔥" };
      case "cooling_ac":
      case "cooling_a2w":
        return { accent: "#00acc1", bg: "rgba(0, 172, 193, 0.18)", icon: "❄" };
      case "boost":
        return { accent: "#e53935", bg: "rgba(229, 57, 53, 0.18)", icon: "🚀" };
      case "buffer_overheat":
      case "frost_only":
      case "sensor_fault":
        return { accent: "#c62828", bg: "rgba(198, 40, 40, 0.22)", icon: "⚠" };
      case "away_eco":
        return { accent: "#6a1b9a", bg: "rgba(106, 27, 154, 0.18)", icon: "🏠" };
      case "paused":
        return { accent: "#757575", bg: "rgba(117, 117, 117, 0.16)", icon: "⏸" };
      default:
        return { accent: "#546e7a", bg: "rgba(84, 110, 122, 0.16)", icon: "🌡" };
    }
  }

  class HybridHeatingCard extends HTMLElement {
    constructor() {
      super();
      this.attachShadow({ mode: "open" });
      this._hass = null;
      this._config = {};
      this._payload = null;
      this._error = "";
      this._busy = false;
      this._pollTimer = null;
      this._lastEntitySig = "";
      this._pendingTargets = {};
      this._debounceTimers = {};
    }

    static getConfigElement() {
      return document.createElement("hybrid-heating-card-editor");
    }

    static getStubConfig() {
      return {
        title: "",
        compact: false,
        show_controls: true,
        show_schedule_selector: true,
        show_telemetry: true,
        show_rooms: true,
        show_standalone: true,
        show_panel_link: true,
      };
    }

    setConfig(config) {
      this._config = {
        title: "",
        compact: false,
        show_controls: true,
        show_schedule_selector: true,
        show_telemetry: true,
        show_rooms: true,
        show_standalone: true,
        show_panel_link: true,
        ...(config || {}),
      };
      this._render();
    }

    getCardSize() {
      if (this._config.compact) return 4;
      const roomCount = Object.keys(this._payload?.status?.rooms || {}).length;
      return Math.max(4, 3 + Math.ceil(roomCount / 2) * 2);
    }

    getGridOptions() {
      return {
        columns: 12,
        min_columns: this._config.compact ? 6 : 6,
        rows: "auto",
        min_rows: 3,
      };
    }

    set hass(hass) {
      const first = !this._hass;
      this._hass = hass;
      if (!hass) return;

      // Detect state changes on our own Hybrid Heating entities for instant reactivity
      let sig = "";
      for (const [eid, st] of Object.entries(hass.states || {})) {
        if (eid.includes("hybrid_heating") && (eid.startsWith("sensor.") || eid.startsWith("select.") || eid.startsWith("switch."))) {
          sig += `${eid}:${st.state}:${st.last_updated}|`;
        }
      }

      if (first) {
        this._lastEntitySig = sig;
        this._fetchState();
      } else if (sig && sig !== this._lastEntitySig) {
        this._lastEntitySig = sig;
        this._fetchState();
      }
    }

    connectedCallback() {
      this._render();
      if (this._hass && !this._payload) {
        this._fetchState();
      }
      this._pollTimer = setInterval(() => {
        if (this._hass && !document.hidden && Object.keys(this._debounceTimers).length === 0) {
          this._fetchState();
        }
      }, 10000);
    }

    disconnectedCallback() {
      if (this._pollTimer) {
        clearInterval(this._pollTimer);
        this._pollTimer = null;
      }
      for (const t of Object.values(this._debounceTimers)) {
        clearTimeout(t);
      }
      this._debounceTimers = {};
    }

    _lang() {
      const raw = this._hass?.locale?.language || this._hass?.language || navigator.language || "en";
      return String(raw).toLowerCase().startsWith("hu") ? "hu" : "en";
    }

    _t(key, vars = {}) {
      const dict = I18N[this._lang()] || I18N.en;
      const parts = key.split(".");
      let val = dict;
      for (const p of parts) {
        val = val && val[p] !== undefined ? val[p] : undefined;
      }
      if (val === undefined) {
        val = I18N.en;
        for (const p of parts) {
          val = val && val[p] !== undefined ? val[p] : undefined;
        }
      }
      if (val === undefined) return key;
      return String(val).replace(/\{(\w+)\}/g, (_, k) => (vars[k] !== undefined ? String(vars[k]) : `{${k}}`));
    }

    async _fetchState() {
      if (!this._hass) return;
      try {
        const res = await this._hass.callWS({
          type: "hybrid_heating/get_card_state",
          ...(this._config.entry_id ? { entry_id: this._config.entry_id } : {}),
        });
        this._payload = res;
        this._error = "";
        this._render();
      } catch (err) {
        // Fallback to get_state if older backend briefly cached
        try {
          const res = await this._hass.callWS({
            type: "hybrid_heating/get_state",
            ...(this._config.entry_id ? { entry_id: this._config.entry_id } : {}),
          });
          const tplMap = res.schedule?.templates || {};
          const tplNames = Object.values(tplMap).map((t) => t?.name).filter(Boolean);
          this._payload = {
            entry_id: res.entry_id,
            version: res.version,
            panel_url: "/hybrid-heating",
            boost_delta_temp: res.config?.boost_delta_temp ?? 2.0,
            override_min_temp: res.config?.manual_override_min_temp ?? 16.0,
            override_max_temp: res.config?.manual_override_max_temp ?? 30.0,
            schedule_templates: ["__normal_schedule__", ...tplNames],
            selected_schedule_template: res.status?.selected_template || "__normal_schedule__",
            active_season: res.status?.season_profile || res.schedule?.active_season || "winter",
            status: res.status || {},
          };
          this._error = "";
          this._render();
        } catch (err2) {
          this._error = err2?.message || err?.message || this._t("not_loaded");
          this._render();
        }
      }
    }

    async _callAction(action, extra = {}) {
      if (!this._hass) return;
      this._busy = true;
      this._render();
      try {
        const res = await this._hass.callWS({
          type: "hybrid_heating/action",
          ...(this._payload?.entry_id ? { entry_id: this._payload.entry_id } : {}),
          action,
          ...extra,
        });
        if (this._payload && res?.status) {
          this._payload = {
            ...this._payload,
            status: res.status,
            ...(Array.isArray(res.schedule_templates) ? { schedule_templates: res.schedule_templates } : {}),
            ...(res.selected_schedule_template !== undefined ? { selected_schedule_template: res.selected_schedule_template } : {}),
            ...(res.active_season ? { active_season: res.active_season } : {}),
          };
        }
      } catch (err) {
        console.error("HybridHeatingCard action failed:", action, err);
      } finally {
        this._busy = false;
        this._render();
      }
    }

    _stepTarget(scope, id, currentVal, delta) {
      const key = `${scope}:${id}`;
      const base = this._pendingTargets[key] !== undefined ? this._pendingTargets[key] : Number(currentVal || 21.0);
      const next = Math.min(30.0, Math.max(16.0, Math.round((base + delta) * 2) / 2));
      this._pendingTargets[key] = next;
      this._render();

      if (this._debounceTimers[key]) {
        clearTimeout(this._debounceTimers[key]);
      }
      this._debounceTimers[key] = setTimeout(async () => {
        delete this._debounceTimers[key];
        const commitVal = this._pendingTargets[key];
        delete this._pendingTargets[key];
        if (scope === "room") {
          await this._callAction("set_room_override", { room_id: id, temp: commitVal });
        } else {
          await this._callAction("set_device_override", { entity_id: id, temp: commitVal });
        }
      }, 450);
    }

    _navigatePanel() {
      const path = this._payload?.panel_url || "/hybrid-heating";
      window.history.pushState(null, "", path);
      window.dispatchEvent(new CustomEvent("location-changed", { bubbles: true, composed: true }));
    }

    _render() {
      const root = this.shadowRoot;
      const cfg = this._config || {};
      const compact = Boolean(cfg.compact);
      const title = (cfg.title && String(cfg.title).trim()) || this._t("title_default");

      if (!this._payload) {
        root.innerHTML = `
          <ha-card>
            <div style="padding:18px;font-size:14px;color:var(--secondary-text-color)">
              ${esc(this._error || this._t("loading"))}
            </div>
          </ha-card>
        `;
        return;
      }

      const st = this._payload.status || {};
      const subs = st.subsystems || {};
      const mode = st.mode || "standby";
      const controlMode = st.control_mode || "automatic";
      const theme = modeTheme(mode);
      const boostDelta = this._payload.boost_delta_temp ?? 2.0;
      const scheduleTemplates = Array.isArray(this._payload.schedule_templates) && this._payload.schedule_templates.length
        ? this._payload.schedule_templates
        : ["__normal_schedule__"];
      const selectedTemplateOpt = this._payload.selected_schedule_template || "__normal_schedule__";
      const isCustomTemplate = selectedTemplateOpt !== "__normal_schedule__";
      const activeSeason = this._payload.active_season || st.season_profile || "winter";

      const roomsObj = st.rooms || {};
      const rooms = Object.values(roomsObj);
      const devicesObj = st.devices || {};
      const roomDevIds = new Set(rooms.flatMap((r) => r.devices || []));
      const standaloneDevs = Object.entries(devicesObj)
        .filter(([eid, d]) => d.enabled && !roomDevIds.has(eid))
        .map(([eid, d]) => ({ entity_id: eid, ...d }));

      // Alerts
      const alerts = [];
      if (st.dry_run) alerts.push({ cls: "warn", text: `🧪 ${this._t("dry_run")}` });
      if (st.sensor_fault) alerts.push({ cls: "err", text: `⚠ ${this._t("sensor_fault")}` });
      if (st.buffer_overheat) alerts.push({ cls: "err", text: `🔥 ${this._t("overheat_alert")}` });
      if (st.frost_any_active) alerts.push({ cls: "err", text: `❄ ${this._t("frost_alert")}` });
      if (st.dew_point_guard_active) alerts.push({ cls: "info", text: `💧 ${this._t("dew_guard")}` });
      if (st.fire_reminder_active) alerts.push({ cls: "warn", text: `🪵 ${this._t("fire_reminder")}` });

      // Telemetry tiles (adaptive to enabled subsystems!)
      const tiles = [];
      if (subs.has_buffer) {
        const trendIcon = st.buffer_trend === "rising" ? "↗" : st.buffer_trend === "cooling" ? "↘" : "→";
        const rateTxt = st.buffer_rate_c_per_h ? `${st.buffer_rate_c_per_h > 0 ? "+" : ""}${st.buffer_rate_c_per_h}°/h` : "";
        const subParts = [];
        if (st.return_temp !== null && st.return_temp !== undefined) {
          subParts.push(`${this._t("return_short")} ${fmtTemp(st.return_temp)}`);
        }
        if (st.pump_configured) {
          subParts.push(st.pump_running ? `● ${this._t("pump_on")}` : `○ ${this._t("pump_off")}`);
        }
        tiles.push({
          icon: "🔥",
          label: this._t("buffer"),
          value: `${fmtTemp(st.buffer_temp)} <span class="trend trend-${esc(st.buffer_trend || "stagnating")}">${trendIcon}${rateTxt ? ` ${esc(rateTxt)}` : ""}</span>`,
          sub: subParts.join(" · "),
          active: Boolean(st.fancoil_active || st.pump_running),
          accent: "#ef6c00",
        });
      }

      if (subs.has_pv) {
        const cov = st.pv_coverage_pct !== null && st.pv_coverage_pct !== undefined ? `${Math.round(st.pv_coverage_pct)}%` : "—";
        tiles.push({
          icon: "☀",
          label: this._t("pv"),
          value: fmtPower(st.pv_watts),
          sub: `${this._t("cov_short")} ${cov}${st.load_watts ? ` · ${fmtPower(st.load_watts)}` : ""}`,
          active: Boolean(st.pure_pv_active),
          accent: "#f9a825",
        });
      }

      if (subs.has_battery) {
        const soc = st.soc !== null && st.soc !== undefined ? Math.max(0, Math.min(100, Number(st.soc))) : null;
        const barColor = soc === null ? "#757575" : soc >= 50 ? "#2e7d32" : soc >= 25 ? "#f9a825" : "#c62828";
        tiles.push({
          icon: "🔋",
          label: this._t("battery"),
          value: soc !== null ? `${soc.toFixed(0)}%` : "—",
          subHtml: soc !== null
            ? `<div class="soc-bar"><div class="soc-fill" style="width:${soc}%;background:${barColor}"></div></div>`
            : "",
          active: Boolean(st.battery_heating_active),
          accent: "#2e7d32",
        });
      }

      if (st.outdoor_temp !== null || st.indoor_temp !== null) {
        const valStr = st.indoor_temp !== null && st.indoor_temp !== undefined
          ? fmtTemp(st.indoor_temp)
          : fmtTemp(st.outdoor_temp);
        const subParts = [];
        if (st.indoor_temp !== null && st.indoor_temp !== undefined && st.outdoor_temp !== null && st.outdoor_temp !== undefined) {
          subParts.push(`${this._t("outdoor")} ${fmtTemp(st.outdoor_temp)}`);
        }
        if (st.cooling_mode_active && st.indoor_dew_point !== null && st.indoor_dew_point !== undefined) {
          subParts.push(`${this._t("dew_point")} ${fmtTemp(st.indoor_dew_point)}`);
        }
        tiles.push({
          icon: "🌡",
          label: st.indoor_temp !== null && st.indoor_temp !== undefined ? this._t("indoor") : this._t("outdoor"),
          value: valStr,
          sub: subParts.join(" · "),
          active: false,
          accent: "#0288d1",
        });
      }

      if (st.a2w?.enabled) {
        tiles.push({
          icon: "♨",
          label: this._t("a2w"),
          value: st.a2w.active ? this._t("active") : this._t("idle"),
          sub: st.a2w.flow_temp !== null && st.a2w.flow_temp !== undefined ? `${fmtTemp(st.a2w.flow_temp)}${st.a2w.power_watts ? ` · ${fmtPower(st.a2w.power_watts)}` : ""}` : "",
          active: Boolean(st.a2w.active),
          accent: "#0288d1",
        });
      }
      if (st.gas?.enabled) {
        tiles.push({
          icon: "🔥",
          label: this._t("gas"),
          value: st.gas.active ? this._t("active") : this._t("idle"),
          sub: st.gas.flow_temp !== null && st.gas.flow_temp !== undefined ? fmtTemp(st.gas.flow_temp) : "",
          active: Boolean(st.gas.active),
          accent: "#d84315",
        });
      }
      if (st.solar_thermal?.enabled) {
        tiles.push({
          icon: "☀",
          label: this._t("solar_thermal"),
          value: st.solar_thermal.active ? this._t("active") : this._t("idle"),
          sub: st.solar_thermal.flow_temp !== null && st.solar_thermal.flow_temp !== undefined ? fmtTemp(st.solar_thermal.flow_temp) : "",
          active: Boolean(st.solar_thermal.active),
          accent: "#f9a825",
        });
      }

      root.innerHTML = `
        <style>
          :host { display: block; }
          ha-card {
            overflow: hidden;
            padding: ${compact ? "12px" : "16px"};
            background: var(--ha-card-background, var(--card-background-color, #1e1e1e));
            color: var(--primary-text-color, #eee);
          }
          * { box-sizing: border-box; }
          .hdr {
            display: flex; align-items: center; justify-content: space-between; gap: 10px;
            margin-bottom: ${compact ? "10px" : "14px"};
          }
          .hdr-left { display: flex; align-items: center; gap: 12px; min-width: 0; }
          .mode-orb {
            width: ${compact ? "38px" : "44px"}; height: ${compact ? "38px" : "44px"};
            border-radius: 12px; flex-shrink: 0;
            display: flex; align-items: center; justify-content: center;
            font-size: ${compact ? "18px" : "21px"};
            background: ${theme.bg};
            border: 1.5px solid ${theme.accent};
          }
          .hdr-text { min-width: 0; }
          .hdr-title {
            font-size: ${compact ? "15px" : "16px"}; font-weight: 700;
            display: flex; align-items: center; gap: 8px; flex-wrap: wrap;
          }
          .mode-pill {
            font-size: 11px; font-weight: 700; padding: 2px 8px; border-radius: 999px;
            background: ${theme.accent}; color: #fff; white-space: nowrap;
          }
          .hdr-sub {
            font-size: 12px; color: var(--secondary-text-color, #999);
            margin-top: 2px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis;
          }
          .icon-btn {
            border: 1px solid var(--divider-color, rgba(128,128,128,0.28));
            background: var(--secondary-background-color, rgba(128,128,128,0.1));
            color: var(--primary-text-color, #eee);
            border-radius: 10px; padding: 6px 10px; font-size: 12px; font-weight: 600;
            cursor: pointer; white-space: nowrap; transition: filter 0.15s ease;
          }
          .icon-btn:hover { filter: brightness(1.15); }

          .alerts { display: flex; flex-direction: column; gap: 6px; margin-bottom: 12px; }
          .alert {
            display: flex; align-items: center; justify-content: space-between; gap: 8px;
            padding: 8px 11px; border-radius: 10px; font-size: 12px; font-weight: 600;
          }
          .alert.warn { background: rgba(239,108,0,0.16); border: 1px solid rgba(239,108,0,0.45); color: #ffb74d; }
          .alert.err { background: rgba(198,40,40,0.18); border: 1px solid rgba(198,40,40,0.5); color: #ef9a9a; }
          .alert.info { background: rgba(2,136,209,0.16); border: 1px solid rgba(2,136,209,0.45); color: #81d4fa; }
          .alert.away { background: rgba(106,27,154,0.18); border: 1px solid rgba(106,27,154,0.45); color: #ce93d8; }
          .alert-btn {
            border: none; border-radius: 7px; padding: 4px 9px; font-size: 11px; font-weight: 700;
            background: rgba(255,255,255,0.18); color: inherit; cursor: pointer; white-space: nowrap;
          }

          .controls-row {
            display: flex; flex-wrap: wrap; align-items: center; gap: 8px;
            margin-bottom: ${compact ? "10px" : "14px"};
          }
          .seg-group {
            display: flex; flex: 1; min-width: 210px;
            background: var(--secondary-background-color, rgba(128,128,128,0.12));
            border-radius: 10px; padding: 3px; gap: 3px;
            border: 1px solid var(--divider-color, rgba(128,128,128,0.2));
          }
          .seg-btn {
            flex: 1; border: none; background: transparent; color: var(--secondary-text-color, #aaa);
            padding: 6px 6px; border-radius: 8px; font-size: 12px; font-weight: 600;
            cursor: pointer; transition: all 0.15s ease; white-space: nowrap;
          }
          .seg-btn.active {
            background: var(--primary-color, #03a9f4); color: #fff;
            box-shadow: 0 1px 4px rgba(0,0,0,0.25);
          }
          .seg-btn.active.cool { background: #00acc1; }
          .seg-btn.active.pause { background: #757575; }
          .act-pill {
            border: 1px solid var(--divider-color, rgba(128,128,128,0.3));
            background: var(--secondary-background-color, rgba(128,128,128,0.1));
            color: var(--primary-text-color, #eee);
            border-radius: 10px; padding: 7px 11px; font-size: 12px; font-weight: 600;
            cursor: pointer; white-space: nowrap;
          }
          .act-pill.boost-on { background: #e53935; border-color: #e53935; color: #fff; }
          .act-pill.ov-clear { background: rgba(239,108,0,0.18); border-color: #ef6c00; color: #ffb74d; }

          .schedule-row {
            display: flex; flex-wrap: wrap; align-items: center; gap: 8px;
            margin-bottom: ${compact ? "10px" : "14px"};
          }
          .sched-select-wrap {
            flex: 1; min-width: 195px;
            display: flex; align-items: center; gap: 8px;
            padding: 4px 10px; border-radius: 10px;
            background: var(--secondary-background-color, rgba(128,128,128,0.12));
            border: 1px solid var(--divider-color, rgba(128,128,128,0.22));
          }
          .sched-select-wrap.custom-active {
            border-color: rgba(106, 27, 154, 0.7);
            background: rgba(106, 27, 154, 0.14);
          }
          .sched-lbl {
            font-size: 11px; font-weight: 700; color: var(--secondary-text-color, #aaa);
            white-space: nowrap;
          }
          .sched-select {
            flex: 1; min-width: 110px; border: none; outline: none;
            background: transparent; color: var(--primary-text-color, #eee);
            font-size: 13px; font-weight: 600; padding: 4px 2px; cursor: pointer;
          }
          .sched-select option {
            background: var(--card-background-color, #1e1e1e);
            color: var(--primary-text-color, #eee);
          }
          .season-seg {
            display: flex; flex-shrink: 0;
            background: var(--secondary-background-color, rgba(128,128,128,0.12));
            border-radius: 10px; padding: 3px; gap: 3px;
            border: 1px solid var(--divider-color, rgba(128,128,128,0.2));
          }
          .season-btn {
            border: none; background: transparent; color: var(--secondary-text-color, #aaa);
            padding: 5px 9px; border-radius: 8px; font-size: 12px; font-weight: 600;
            cursor: pointer; white-space: nowrap;
          }
          .season-btn.active-winter { background: #1565c0; color: #fff; }
          .season-btn.active-summer { background: #ef6c00; color: #fff; }

          .telemetry-grid {
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(${compact ? "115px" : "130px"}, 1fr));
            gap: 8px;
            margin-bottom: ${compact ? "10px" : "14px"};
          }
          .tele-tile {
            padding: ${compact ? "8px 10px" : "10px 12px"};
            border-radius: 11px;
            background: var(--secondary-background-color, rgba(128,128,128,0.09));
            border: 1px solid var(--divider-color, rgba(128,128,128,0.18));
          }
          .tele-lbl {
            font-size: 11px; font-weight: 600; color: var(--secondary-text-color, #999);
            display: flex; align-items: center; gap: 5px;
          }
          .tele-val { font-size: ${compact ? "15px" : "17px"}; font-weight: 700; margin-top: 3px; }
          .tele-sub { font-size: 11px; color: var(--secondary-text-color, #999); margin-top: 2px; }
          .trend { font-size: 11px; font-weight: 600; margin-left: 3px; }
          .trend-rising { color: #ff8a65; }
          .trend-cooling { color: #4fc3f7; }
          .trend-stagnating { opacity: 0.65; }
          .soc-bar {
            height: 5px; width: 100%; border-radius: 999px; overflow: hidden;
            background: rgba(128,128,128,0.22); margin-top: 6px;
          }
          .soc-fill { height: 100%; border-radius: 999px; transition: width 0.3s ease; }

          .sec-title {
            font-size: 11px; font-weight: 700; text-transform: uppercase; letter-spacing: 0.5px;
            color: var(--secondary-text-color, #999); margin: 4px 0 8px 0;
          }
          .rooms-grid {
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(${compact ? "195px" : "220px"}, 1fr));
            gap: 8px;
          }
          .room-tile {
            padding: ${compact ? "9px 11px" : "11px 13px"};
            border-radius: 12px;
            background: var(--secondary-background-color, rgba(128,128,128,0.08));
            border: 1px solid var(--divider-color, rgba(128,128,128,0.2));
            display: flex; flex-direction: column; gap: 8px;
          }
          .room-tile.heating {
            border-color: rgba(239, 108, 0, 0.55);
            background: linear-gradient(135deg, rgba(239,108,0,0.12), rgba(128,128,128,0.05));
          }
          .room-tile.cooling {
            border-color: rgba(0, 172, 193, 0.55);
            background: linear-gradient(135deg, rgba(0,172,193,0.13), rgba(128,128,128,0.05));
          }
          .room-top { display: flex; justify-content: space-between; align-items: flex-start; gap: 8px; }
          .room-name { font-size: 14px; font-weight: 700; line-height: 1.2; }
          .room-temp { font-size: 16px; font-weight: 700; white-space: nowrap; }
          .room-hum { font-size: 11px; font-weight: 500; color: var(--secondary-text-color, #999); margin-left: 4px; }
          .room-meta { display: flex; flex-wrap: wrap; align-items: center; gap: 5px; font-size: 11px; }
          .src-chip {
            padding: 2px 7px; border-radius: 999px; font-weight: 600;
            background: rgba(128,128,128,0.16); color: var(--secondary-text-color, #aaa);
          }
          .src-chip.heat { background: rgba(239,108,0,0.22); color: #ffb74d; }
          .src-chip.cool { background: rgba(0,172,193,0.22); color: #4dd0e1; }
          .src-chip.hybrid { background: rgba(106,27,154,0.22); color: #ce93d8; }
          .ov-chip {
            display: inline-flex; align-items: center; gap: 4px;
            padding: 2px 7px; border-radius: 999px; font-size: 11px; font-weight: 700;
            background: rgba(239,108,0,0.24); color: #ffb74d; border: none; cursor: pointer;
          }

          .stepper {
            display: flex; align-items: center; justify-content: space-between;
            background: var(--ha-card-background, rgba(0,0,0,0.18));
            border: 1px solid var(--divider-color, rgba(128,128,128,0.22));
            border-radius: 10px; padding: 3px;
          }
          .step-btn {
            width: 34px; height: 30px; border: none; border-radius: 8px;
            background: var(--secondary-background-color, rgba(128,128,128,0.16));
            color: var(--primary-text-color, #eee);
            font-size: 18px; font-weight: 700; line-height: 1; cursor: pointer;
            display: flex; align-items: center; justify-content: center;
          }
          .step-btn:hover { background: var(--primary-color, #03a9f4); color: #fff; }
          .step-val { font-size: 15px; font-weight: 700; text-align: center; min-width: 60px; }
          .step-val.pending { color: var(--primary-color, #03a9f4); }

          .standalone-list { display: flex; flex-direction: column; gap: 6px; margin-top: 8px; }
          .standalone-row {
            display: flex; align-items: center; justify-content: space-between; flex-wrap: wrap; gap: 8px;
            padding: 8px 11px; border-radius: 10px;
            background: var(--secondary-background-color, rgba(128,128,128,0.08));
            border: 1px solid var(--divider-color, rgba(128,128,128,0.18));
          }
          .standalone-row.heating { border-color: rgba(239, 108, 0, 0.5); }
          .standalone-row.cooling { border-color: rgba(0, 172, 193, 0.5); }
          .standalone-left { display: flex; flex-direction: column; gap: 2px; min-width: 120px; }
          .standalone-name { font-size: 13px; font-weight: 600; }
          .standalone-sub { font-size: 11px; color: var(--secondary-text-color, #999); }
          .standalone-right { display: flex; align-items: center; gap: 6px; }
          .standalone-right .stepper { min-width: 132px; }
        </style>

        <ha-card>
          <div class="hdr">
            <div class="hdr-left">
              <div class="mode-orb">${theme.icon}</div>
              <div class="hdr-text">
                <div class="hdr-title">
                  <span>${esc(title)}</span>
                  <span class="mode-pill">${esc(this._t(`modes.${mode}`))}</span>
                </div>
                <div class="hdr-sub">${esc(this._t(`reasons.${st.mode_reason || "no_heating_demand"}`))}${st.selected_template ? ` · 📅 ${esc(st.selected_template)}` : ""}${st.active_special ? ` · ★ ${esc(st.active_special)}` : ""}</div>
              </div>
            </div>
            ${cfg.show_panel_link !== false ? `<button type="button" class="icon-btn" id="btn-open-panel">${esc(this._t("open_panel"))} ↗</button>` : ""}
          </div>

          ${(alerts.length || st.away_active) ? `
            <div class="alerts">
              ${alerts.map((a) => `<div class="alert ${a.cls}"><span>${esc(a.text)}</span></div>`).join("")}
              ${st.away_active ? `
                <div class="alert away">
                  <span>🏠 ${esc(this._t("away_active"))}</span>
                  <button type="button" class="alert-btn" id="btn-clear-away">${esc(this._t("away_clear"))}</button>
                </div>
              ` : ""}
            </div>
          ` : ""}

          ${cfg.show_controls !== false ? `
            <div class="controls-row">
              <div class="seg-group">
                <button type="button" class="seg-btn ${controlMode === "automatic" ? "active" : ""}" data-ctrl-mode="automatic">${esc(this._t("mode_auto"))}</button>
                <button type="button" class="seg-btn ${controlMode === "comfort" ? "active" : ""}" data-ctrl-mode="comfort">${esc(this._t("mode_comfort"))}</button>
                <button type="button" class="seg-btn ${controlMode === "cooling" ? "active cool" : ""}" data-ctrl-mode="cooling">❄ ${esc(this._t("mode_cooling"))}</button>
                <button type="button" class="seg-btn ${controlMode === "paused" ? "active pause" : ""}" data-ctrl-mode="paused">${esc(this._t("mode_paused"))}</button>
              </div>
              <button type="button" class="act-pill ${st.boost_active ? "boost-on" : ""}" id="btn-boost">
                🚀 ${st.boost_active ? esc(this._t("boost_active", { min: st.boost_remaining_min || 0 })) : `${esc(this._t("boost_btn"))} +${boostDelta}°`}
              </button>
              ${(st.manual_override_count || 0) > 0 ? `
                <button type="button" class="act-pill ov-clear" id="btn-clear-all-ov">
                  ↺ ${esc(this._t("clear_overrides", { count: st.manual_override_count }))}
                </button>
              ` : ""}
            </div>
          ` : ""}

          ${cfg.show_schedule_selector !== false ? `
            <div class="schedule-row">
              <div class="sched-select-wrap ${isCustomTemplate ? "custom-active" : ""}">
                <span class="sched-lbl">📅 ${esc(this._t("active_schedule"))}:</span>
                <select class="sched-select" id="sel-schedule-template">
                  ${scheduleTemplates.map((opt) => `
                    <option value="${esc(opt)}" ${opt === selectedTemplateOpt ? "selected" : ""}>
                      ${esc(opt === "__normal_schedule__" ? this._t("normal_schedule") : opt)}
                    </option>
                  `).join("")}
                </select>
              </div>
              <div class="season-seg">
                <button type="button" class="season-btn ${activeSeason === "winter" ? "active-winter" : ""}" data-season-val="winter">❄ ${esc(this._t("season_winter"))}</button>
                <button type="button" class="season-btn ${activeSeason === "summer" ? "active-summer" : ""}" data-season-val="summer">☀ ${esc(this._t("season_summer"))}</button>
              </div>
            </div>
          ` : ""}

          ${cfg.show_telemetry !== false && tiles.length ? `
            <div class="telemetry-grid">
              ${tiles.map((tl) => `
                <div class="tele-tile" style="${tl.active ? `border-color:${tl.accent}` : ""}">
                  <div class="tele-lbl"><span>${tl.icon}</span><span>${esc(tl.label)}</span></div>
                  <div class="tele-val">${tl.value}</div>
                  ${tl.subHtml ? tl.subHtml : (tl.sub ? `<div class="tele-sub">${esc(tl.sub)}</div>` : "")}
                </div>
              `).join("")}
            </div>
          ` : ""}

          ${cfg.show_rooms !== false && rooms.length ? `
            <div class="sec-title">${esc(this._t("rooms_title"))}</div>
            <div class="rooms-grid">
              ${rooms.map((rm) => {
                const key = `room:${rm.id}`;
                const isPending = this._pendingTargets[key] !== undefined;
                const tgt = isPending ? this._pendingTargets[key] : (rm.effective_target ?? 21.0);
                const stateCls = rm.active_heating ? "heating" : rm.active_cooling ? "cooling" : "";
                const srcNames = (rm.active_heat_source_names || []).join(", ");
                const srcChip = rm.active_heating
                  ? `<span class="src-chip heat">🔥 ${esc(srcNames || this._t("heating"))}</span>`
                  : rm.active_cooling
                  ? `<span class="src-chip cool">❄ ${esc(srcNames || this._t("cooling"))}</span>`
                  : `<span class="src-chip">${esc(this._t("standby"))}</span>`;
                return `
                  <div class="room-tile ${stateCls}">
                    <div class="room-top">
                      <div class="room-name">${esc(rm.name)}</div>
                      <div class="room-temp">
                        ${fmtTemp(rm.room_temp)}
                        ${rm.room_humidity !== null && rm.room_humidity !== undefined ? `<span class="room-hum">${Math.round(rm.room_humidity)}%</span>` : ""}
                      </div>
                    </div>
                    <div class="room-meta">
                      ${srcChip}
                      ${rm.mirror_mode === "follow_active" && (rm.hybrid_mirror_thermostats || []).length ? `<span class="src-chip hybrid">⇄ ${esc(this._t("hybrid_short"))}</span>` : ""}
                      ${rm.manual_override_active ? `
                        <button type="button" class="ov-chip" data-clr-room-ov="${esc(rm.id)}">
                          ${esc(this._t("manual_short"))} · ${rm.manual_override_remaining_min || 0}${esc(this._t("min_short"))} ×
                        </button>
                      ` : ""}
                    </div>
                    <div class="stepper">
                      <button type="button" class="step-btn" data-step-scope="room" data-step-id="${esc(rm.id)}" data-step-cur="${tgt}" data-step-delta="-0.5">−</button>
                      <span class="step-val ${isPending ? "pending" : ""}">${fmtTemp(tgt)}</span>
                      <button type="button" class="step-btn" data-step-scope="room" data-step-id="${esc(rm.id)}" data-step-cur="${tgt}" data-step-delta="0.5">+</button>
                    </div>
                  </div>
                `;
              }).join("")}
            </div>
          ` : ""}

          ${cfg.show_standalone !== false && standaloneDevs.length ? `
            <div class="sec-title" style="margin-top:12px">${esc(this._t("standalone_title"))}</div>
            <div class="standalone-list">
              ${standaloneDevs.map((d) => {
                const key = `device:${d.entity_id}`;
                const isPending = this._pendingTargets[key] !== undefined;
                const tgt = isPending
                  ? this._pendingTargets[key]
                  : (d.manual_override_temp ?? d.target_temp ?? d.schedule_temp ?? 21.0);
                const stateCls = d.active_heating ? "heating" : d.active_cooling ? "cooling" : "";
                const icon = d.type === "ac" ? "❄" : "🔥";
                return `
                  <div class="standalone-row ${stateCls}">
                    <div class="standalone-left">
                      <div class="standalone-name">${icon} ${esc(d.friendly_name || d.entity_id)}</div>
                      <div class="standalone-sub">
                        ${d.room_temp !== null && d.room_temp !== undefined ? `${fmtTemp(d.room_temp)} · ` : ""}
                        ${d.active_heating ? esc(this._t("heating")) : d.active_cooling ? esc(this._t("cooling")) : esc(this._t("standby"))}
                      </div>
                    </div>
                    <div class="standalone-right">
                      ${d.manual_override_active ? `
                        <button type="button" class="ov-chip" data-clr-dev-ov="${esc(d.entity_id)}">
                          ${esc(this._t("manual_short"))} · ${d.manual_override_remaining_min || 0}${esc(this._t("min_short"))} ×
                        </button>
                      ` : ""}
                      <div class="stepper">
                        <button type="button" class="step-btn" data-step-scope="device" data-step-id="${esc(d.entity_id)}" data-step-cur="${tgt}" data-step-delta="-0.5">−</button>
                        <span class="step-val ${isPending ? "pending" : ""}">${fmtTemp(tgt)}</span>
                        <button type="button" class="step-btn" data-step-scope="device" data-step-id="${esc(d.entity_id)}" data-step-cur="${tgt}" data-step-delta="0.5">+</button>
                      </div>
                    </div>
                  </div>
                `;
              }).join("")}
            </div>
          ` : ""}
        </ha-card>
      `;

      this._bindEvents();
    }

    _bindEvents() {
      const r = this.shadowRoot;
      const on = (sel, ev, fn) => {
        const el = r.querySelector(sel);
        if (el) el.addEventListener(ev, fn);
      };

      on("#btn-open-panel", "click", () => this._navigatePanel());
      on("#btn-clear-away", "click", () => this._callAction("clear_away_today"));
      on("#btn-clear-all-ov", "click", () => this._callAction("clear_manual_override"));
      on("#btn-boost", "click", () => {
        const active = Boolean(this._payload?.status?.boost_active);
        this._callAction(active ? "cancel_boost" : "start_boost");
      });

      r.querySelectorAll("[data-ctrl-mode]").forEach((btn) =>
        btn.addEventListener("click", () => {
          this._callAction("set_control_mode", { control_mode: btn.dataset.ctrlMode });
        })
      );
      on("#sel-schedule-template", "change", (e) => {
        this._callAction("select_schedule_template", { template_option: e.target.value });
      });
      r.querySelectorAll("[data-season-val]").forEach((btn) =>
        btn.addEventListener("click", () => {
          this._callAction("set_season_profile", { season: btn.dataset.seasonVal });
        })
      );
      r.querySelectorAll("[data-clr-room-ov]").forEach((btn) =>
        btn.addEventListener("click", () => {
          this._callAction("clear_room_override", { room_id: btn.dataset.clrRoomOv });
        })
      );
      r.querySelectorAll("[data-clr-dev-ov]").forEach((btn) =>
        btn.addEventListener("click", () => {
          this._callAction("clear_manual_override", { entity_id: btn.dataset.clrDevOv });
        })
      );
      r.querySelectorAll("[data-step-scope]").forEach((btn) =>
        btn.addEventListener("click", () => {
          this._stepTarget(
            btn.dataset.stepScope,
            btn.dataset.stepId,
            parseFloat(btn.dataset.stepCur),
            parseFloat(btn.dataset.stepDelta)
          );
        })
      );
    }
  }

  class HybridHeatingCardEditor extends HTMLElement {
    constructor() {
      super();
      this.attachShadow({ mode: "open" });
      this._hass = null;
      this._config = {};
    }

    set hass(hass) {
      this._hass = hass;
      this._render();
    }

    setConfig(config) {
      this._config = {
        title: "",
        compact: false,
        show_controls: true,
        show_schedule_selector: true,
        show_telemetry: true,
        show_rooms: true,
        show_standalone: true,
        show_panel_link: true,
        ...(config || {}),
      };
      this._render();
    }

    _t(key) {
      const raw = this._hass?.locale?.language || this._hass?.language || navigator.language || "en";
      const dict = String(raw).toLowerCase().startsWith("hu") ? I18N.hu : I18N.en;
      return dict.editor?.[key] || I18N.en.editor?.[key] || key;
    }

    _emit(patch) {
      this._config = { ...this._config, ...patch };
      this.dispatchEvent(new CustomEvent("config-changed", {
        detail: { config: this._config },
        bubbles: true,
        composed: true,
      }));
    }

    _render() {
      const c = this._config || {};
      const checks = [
        ["compact", false],
        ["show_controls", true],
        ["show_schedule_selector", true],
        ["show_telemetry", true],
        ["show_rooms", true],
        ["show_standalone", true],
        ["show_panel_link", true],
      ];
      this.shadowRoot.innerHTML = `
        <style>
          .ed { display: flex; flex-direction: column; gap: 12px; padding: 8px 0; font-family: var(--paper-font-body1_-_font-family, Roboto, sans-serif); }
          label.txt { display: flex; flex-direction: column; gap: 4px; font-size: 13px; color: var(--secondary-text-color, #999); }
          input[type="text"] {
            padding: 8px 10px; border-radius: 8px;
            border: 1px solid var(--divider-color, #555);
            background: var(--card-background-color, #1e1e1e);
            color: var(--primary-text-color, #eee); font-size: 14px;
          }
          label.chk { display: flex; align-items: center; gap: 10px; font-size: 14px; cursor: pointer; color: var(--primary-text-color, #eee); }
          input[type="checkbox"] { width: 17px; height: 17px; cursor: pointer; }
        </style>
        <div class="ed">
          <label class="txt">
            <span>${esc(this._t("title"))}</span>
            <input type="text" id="ed-title" value="${esc(c.title || "")}" placeholder="${esc(this._t("title_placeholder"))}">
          </label>
          ${checks.map(([k, def]) => `
            <label class="chk">
              <input type="checkbox" data-ed-chk="${k}" ${(c[k] ?? def) ? "checked" : ""}>
              <span>${esc(this._t(k))}</span>
            </label>
          `).join("")}
        </div>
      `;

      const inp = this.shadowRoot.querySelector("#ed-title");
      if (inp) {
        inp.addEventListener("change", (e) => this._emit({ title: e.target.value }));
      }
      this.shadowRoot.querySelectorAll("[data-ed-chk]").forEach((el) =>
        el.addEventListener("change", (e) => this._emit({ [el.dataset.edChk]: e.target.checked }))
      );
    }
  }

  if (!customElements.get("hybrid-heating-card")) {
    customElements.define("hybrid-heating-card", HybridHeatingCard);
  }
  if (!customElements.get("hybrid-heating-card-editor")) {
    customElements.define("hybrid-heating-card-editor", HybridHeatingCardEditor);
  }

  window.customCards = window.customCards || [];
  if (!window.customCards.some((c) => c.type === "hybrid-heating-card")) {
    window.customCards.push({
      type: "hybrid-heating-card",
      name: "Hybrid Heating Controller",
      description: "Live hybrid heating & cooling dashboard card with room steppers, buffer/PV/battery telemetry, mode pills & Boost.",
      preview: true,
    });
  }

  console.info(`%c HYBRID-HEATING-CARD %c v${CARD_VERSION} `, "background:#ef6c00;color:#fff;font-weight:700;padding:2px 6px;border-radius:4px 0 0 4px", "background:#1e1e1e;color:#eee;padding:2px 6px;border-radius:0 4px 4px 0");
})();
