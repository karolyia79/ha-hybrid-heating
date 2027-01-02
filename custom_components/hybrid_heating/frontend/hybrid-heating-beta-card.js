/* Hybrid Heating Controller — Optional BETA Monitor Lovelace Card (v2.5.2)
 * Registered in HA's card picker ONLY while the BETA DC-Inverter engine is enabled.
 */
(() => {
  const BETA_CARD_VERSION = "2.5.2";
  const BETA_CARD_TYPE = "hybrid-heating-beta-card";

  const I18N = {
    hu: {
      title: "Hibrid Fűtés BÉTA Monitor",
      desc: "DC-inverter BÉTA motor állapota, tanult minták, 24 órás és totál megtakarítás.",
      disabled_title: "A BÉTA motor jelenleg ki van kapcsolva",
      disabled_sub: "Engedélyezd a Hibrid Fűtés → Működés és entitások fülön a használatához.",
      mode_disabled: "Kikapcsolva",
      mode_off: "Klímák KI",
      mode_calibrating: "Kalibrálás…",
      mode_standby: "Készenlét (~10–40 W)",
      mode_tray_heater: "Tálcafűtés",
      mode_heating: "Aktív fűtés",
      mode_defrost: "Leolvasztás",
      mode_saturated: "Telítődött (≥90%)",
      saved_24h: "24 órás megtakarítás",
      saved_total: "Totál megtakarítás",
      samples: "Tanult minták",
      baseline: "Alapvonal",
      autonomy: "Akku üzemidő",
      pv_harvest: "PV betárolás",
      real_vs_nom: "Valós / Névleges (24ó)",
      window_lbl: "Ablak",
      modules_lbl: "Aktív modulok",
      no_modules: "Csak megfigyelés (0 optimalizáló)",
      mod_dynamic_pv: "Din. PV",
      mod_proactive_offset: "Offset",
      mod_saturation_bivalent: "Bivalens",
      mod_cop_zone: "COP zóna",
      mod_defrost_guard: "Defrost",
      mod_battery_analytics: "Akku & Analitika",
      devices_title: "Klímák élő modulációja",
      ed_title: "Kártya címe (opcionális)",
      ed_show_devices: "Klímánkénti modulációs sávok mutatása",
      ed_show_modules: "Aktív optimalizáló jelvények mutatása",
      ed_compact: "Kompakt elrendezés",
      loading: "BÉTA adatok betöltése…",
      err_load: "Nem sikerült betölteni a BÉTA adatokat.",
      src_none: "nincs",
      src_manual: "kézi W",
      src_captured: "rögzített",
      src_off_idle: "KI-ablak",
      src_thermal_plateau: "plató",
      src_valley_p10: "völgy P10",
    },
    en: {
      title: "Hybrid Heating BETA Monitor",
      desc: "DC-inverter BETA engine mode, learned samples, 24h & all-time energy savings.",
      disabled_title: "BETA engine is currently disabled",
      disabled_sub: "Enable it under Hybrid Heating → Operations & Entities to use this card.",
      mode_disabled: "Disabled",
      mode_off: "ACs OFF",
      mode_calibrating: "Calibrating…",
      mode_standby: "Standby (~10–40 W)",
      mode_tray_heater: "Tray Heater",
      mode_heating: "Active Heating",
      mode_defrost: "Defrosting",
      mode_saturated: "Saturated (≥90%)",
      saved_24h: "24h Saved Energy",
      saved_total: "Total Saved Energy",
      samples: "Learned Samples",
      baseline: "Baseline",
      autonomy: "Battery Autonomy",
      pv_harvest: "PV Harvest",
      real_vs_nom: "Real / Nominal (24h)",
      window_lbl: "Window",
      modules_lbl: "Active modules",
      no_modules: "Observation only (0 optimizers)",
      mod_dynamic_pv: "Dyn. PV",
      mod_proactive_offset: "Offset",
      mod_saturation_bivalent: "Bivalent",
      mod_cop_zone: "COP Zone",
      mod_defrost_guard: "Defrost",
      mod_battery_analytics: "Batt & Analytics",
      devices_title: "Live AC Modulation",
      ed_title: "Card title (optional)",
      ed_show_devices: "Show per-AC modulation bars",
      ed_show_modules: "Show active optimizer badges",
      ed_compact: "Compact layout",
      loading: "Loading BETA data…",
      err_load: "Failed to load BETA telemetry.",
      src_none: "none",
      src_manual: "manual W",
      src_captured: "captured",
      src_off_idle: "OFF idle",
      src_thermal_plateau: "plateau",
      src_valley_p10: "valley P10",
    },
  };

  function esc(s) {
    return String(s ?? "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  function syncBetaCardPickerRegistration(enabled, langHint) {
    window.customCards = window.customCards || [];
    const idx = window.customCards.findIndex((c) => c.type === BETA_CARD_TYPE);
    if (enabled) {
      if (idx === -1) {
        const l = String(langHint || navigator.language || "en").toLowerCase().startsWith("hu") ? "hu" : "en";
        window.customCards.push({
          type: BETA_CARD_TYPE,
          name: I18N[l].title,
          description: I18N[l].desc,
          preview: true,
        });
      }
    } else if (idx !== -1) {
      window.customCards.splice(idx, 1);
    }
  }

  window.__hhSyncBetaCardPicker = syncBetaCardPickerRegistration;

  let _probedPicker = false;
  function probeBetaPicker() {
    if (_probedPicker) return;
    const haEl = document.querySelector("home-assistant");
    const hass = haEl && haEl.hass;
    if (!hass || typeof hass.callWS !== "function") return;
    _probedPicker = true;
    hass.callWS({ type: "hybrid_heating/get_card_state" })
      .then((res) => {
        const en = Boolean(res?.config?.dc_inverter_beta_enabled || res?.status?.dc_inverter_beta?.enabled);
        syncBetaCardPickerRegistration(en, hass.language);
      })
      .catch(() => {
        _probedPicker = false;
      });
  }
  window.setTimeout(probeBetaPicker, 1200);
  window.setTimeout(probeBetaPicker, 4500);

  class HybridHeatingBetaCard extends HTMLElement {
    constructor() {
      super();
      this.attachShadow({ mode: "open" });
      this._config = {};
      this._hass = null;
      this._data = null;
      this._error = null;
      this._timer = null;
      this._fetching = false;
    }

    static getConfigElement() {
      return document.createElement("hybrid-heating-beta-card-editor");
    }

    static getStubConfig() {
      return {
        title: "",
        show_devices: true,
        show_modules: true,
        compact: false,
      };
    }

    setConfig(config) {
      this._config = {
        title: "",
        show_devices: true,
        show_modules: true,
        compact: false,
        ...(config || {}),
      };
      this._render();
    }

    set hass(hass) {
      const first = !this._hass && Boolean(hass);
      this._hass = hass;
      if (first) {
        this._fetch();
        if (!this._timer) {
          this._timer = window.setInterval(() => this._fetch(), 15000);
        }
      }
    }

    disconnectedCallback() {
      if (this._timer) {
        window.clearInterval(this._timer);
        this._timer = null;
      }
    }

    getCardSize() {
      return this._config.compact ? 3 : 4;
    }

    _lang() {
      const l = String(this._hass?.language || navigator.language || "en").toLowerCase();
      return l.startsWith("hu") ? "hu" : "en";
    }

    _t(k) {
      const dict = I18N[this._lang()] || I18N.en;
      return dict[k] ?? I18N.en[k] ?? k;
    }

    async _fetch() {
      if (!this._hass || this._fetching) return;
      this._fetching = true;
      try {
        const res = await this._hass.callWS({ type: "hybrid_heating/get_card_state" });
        this._data = res;
        this._error = null;
        const en = Boolean(res?.config?.dc_inverter_beta_enabled || res?.status?.dc_inverter_beta?.enabled);
        syncBetaCardPickerRegistration(en, this._hass.language);
      } catch (e) {
        this._error = e?.message || this._t("err_load");
      } finally {
        this._fetching = false;
        this._render();
      }
    }

    _isDarkTheme() {
      if (this._hass?.themes && typeof this._hass.themes.darkMode === "boolean") {
        return this._hass.themes.darkMode;
      }
      return window.matchMedia && window.matchMedia("(prefers-color-scheme: dark)").matches;
    }

    _modeStyle(mode) {
      const dark = this._isDarkTheme();
      switch (mode) {
        case "heating":
          return { bg: dark ? "rgba(249,115,22,0.20)" : "rgba(234,88,12,0.14)", fg: dark ? "#fb923c" : "#c2410c", icon: "🔥" };
        case "saturated":
          return { bg: dark ? "rgba(239,68,68,0.22)" : "rgba(220,38,38,0.14)", fg: dark ? "#f87171" : "#b91c1c", icon: "🚨" };
        case "defrost":
          return { bg: dark ? "rgba(56,189,248,0.20)" : "rgba(2,132,199,0.14)", fg: dark ? "#38bdf8" : "#0369a1", icon: "❄️" };
        case "tray_heater":
          return { bg: dark ? "rgba(234,179,8,0.20)" : "rgba(202,138,4,0.16)", fg: dark ? "#facc15" : "#a16207", icon: "🌡️" };
        case "standby":
          return { bg: dark ? "rgba(148,163,184,0.18)" : "rgba(100,116,139,0.14)", fg: dark ? "#cbd5e1" : "#475569", icon: "💤" };
        case "calibrating":
          return { bg: dark ? "rgba(168,85,247,0.22)" : "rgba(147,51,234,0.14)", fg: dark ? "#c084fc" : "#7e22ce", icon: "🧪" };
        default:
          return { bg: dark ? "rgba(148,163,184,0.16)" : "rgba(100,116,139,0.12)", fg: dark ? "#cbd5e1" : "#475569", icon: "⏸️" };
      }
    }

    _render() {
      if (!this.shadowRoot) return;
      const c = this._config || {};
      const compact = Boolean(c.compact);
      const status = this._data?.status;
      const b = status?.dc_inverter_beta;
      const title = c.title || this._t("title");

      const dark = this._isDarkTheme();
      const surfBg = dark ? "rgba(255,255,255,0.06)" : "rgba(15,23,42,0.045)";
      const surfBorder = dark ? "rgba(255,255,255,0.09)" : "rgba(15,23,42,0.10)";
      const subFg = dark ? "rgba(226,232,240,0.78)" : "rgba(30,41,59,0.74)";
      const purpleFg = dark ? "#c084fc" : "#7e22ce";
      const purpleBg = dark ? "rgba(168,85,247,0.20)" : "rgba(147,51,234,0.12)";
      const purpleBrd = dark ? "rgba(168,85,247,0.42)" : "rgba(147,51,234,0.34)";
      const greenAccent = dark ? "#22c55e" : "#15803d";

      const css = `
        :host { display: block; color: var(--primary-text-color, ${dark ? "#f1f5f9" : "#0f172a"}); }
        ha-card { padding: ${compact ? "12px" : "16px"}; border-radius: var(--ha-card-border-radius, 12px); color: var(--primary-text-color, ${dark ? "#f1f5f9" : "#0f172a"}); }
        .hdr { display: flex; align-items: center; justify-content: space-between; gap: 8px; flex-wrap: wrap; margin-bottom: 10px; }
        .title { font-size: ${compact ? "14px" : "16px"}; font-weight: 700; display: flex; align-items: center; gap: 6px; color: var(--primary-text-color, inherit); }
        .pill { font-size: 11px; font-weight: 700; padding: 3px 9px; border-radius: 999px; display: inline-flex; align-items: center; gap: 4px; }
        .beta-tag { background: ${purpleBg}; color: ${purpleFg}; border: 1px solid ${purpleBrd}; }
        .kpi-grid { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 8px; margin-bottom: 10px; }
        .kpi { background: ${surfBg}; border: 1px solid ${surfBorder}; border-radius: 10px; padding: ${compact ? "8px 10px" : "10px 12px"}; border-left: 3px solid ${purpleFg}; }
        .kpi.tot { border-left-color: ${greenAccent}; }
        .kpi-l { font-size: 11px; color: ${subFg}; font-weight: 600; }
        .kpi-v { font-size: ${compact ? "17px" : "20px"}; font-weight: 800; margin-top: 2px; color: var(--primary-text-color, inherit); }
        .kpi-s { font-size: 10.5px; color: ${subFg}; margin-top: 2px; }
        .meta-grid { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 7px; margin-bottom: 10px; }
        .meta { background: ${surfBg}; border: 1px solid ${surfBorder}; border-radius: 8px; padding: 7px 10px; display: flex; flex-direction: column; justify-content: center; }
        .meta.autonomy { border-left: 3px solid ${dark ? "#38bdf8" : "#0284c7"}; }
        .meta-l { font-size: 10.5px; color: ${subFg}; font-weight: 600; }
        .meta-v { font-size: 13px; font-weight: 700; margin-top: 2px; color: var(--primary-text-color, inherit); }
        .chips { display: flex; flex-wrap: wrap; gap: 5px; margin-bottom: 10px; }
        .chip { font-size: 10.5px; font-weight: 600; padding: 2px 8px; border-radius: 999px; background: ${purpleBg}; color: ${purpleFg}; border: 1px solid ${purpleBrd}; }
        .dev-list { display: flex; flex-direction: column; gap: 6px; margin-top: 6px; }
        .dev-row { display: flex; flex-direction: column; gap: 4px; background: ${surfBg}; border: 1px solid ${surfBorder}; border-radius: 8px; padding: 7px 10px; }
        .dev-top { display: flex; justify-content: space-between; align-items: center; font-size: 12px; font-weight: 600; gap: 6px; }
        .bar { height: 6px; border-radius: 999px; background: ${dark ? "rgba(255,255,255,0.14)" : "rgba(15,23,42,0.12)"}; overflow: hidden; }
        .bar-fill { height: 100%; border-radius: 999px; transition: width 0.3s ease; }
        .muted { font-size: 12.5px; color: ${subFg}; line-height: 1.4; }
      `;

      if (!this._data && !this._error) {
        this.shadowRoot.innerHTML = `<style>${css}</style><ha-card><div class="muted">🧪 ${esc(this._t("loading"))}</div></ha-card>`;
        return;
      }

      if (this._error && !b) {
        this.shadowRoot.innerHTML = `<style>${css}</style><ha-card><div class="muted">⚠ ${esc(this._error)}</div></ha-card>`;
        return;
      }

      if (!b || !b.enabled) {
        this.shadowRoot.innerHTML = `
          <style>${css}</style>
          <ha-card>
            <div class="hdr">
              <div class="title">🧪 ${esc(title)} <span class="pill beta-tag">v${BETA_CARD_VERSION}</span></div>
            </div>
            <div class="muted"><strong>${esc(this._t("disabled_title"))}</strong><br>${esc(this._t("disabled_sub"))}</div>
          </ha-card>`;
        return;
      }

      const mode = b.engine_mode || "off";
      const ms = this._modeStyle(mode);
      const mods = Array.isArray(b.active_modules) ? b.active_modules : [];
      const devsMap = status?.devices || {};
      const bDevs = Object.entries(b.devices || {});
      const blSrc = this._t(`src_${b.baseline_source || "none"}`);

      this.shadowRoot.innerHTML = `
        <style>${css}</style>
        <ha-card>
          <div class="hdr">
            <div class="title">🧪 ${esc(title)} <span class="pill beta-tag">${this._lang() === "hu" ? "BÉTA" : "BETA"}</span></div>
            <span class="pill" style="background:${ms.bg};color:${ms.fg}">${ms.icon} ${esc(this._t(`mode_${mode}`))}</span>
          </div>

          <div class="kpi-grid">
            <div class="kpi">
              <div class="kpi-l">${esc(this._t("saved_24h"))}</div>
              <div class="kpi-v">${Number(b.saved_24h_kwh || 0).toFixed(2)} kWh</div>
              <div class="kpi-s">${esc(this._t("pv_harvest"))}: +${Number(b.pv_harvest_24h_kwh || 0).toFixed(2)} kWh</div>
            </div>
            <div class="kpi tot">
              <div class="kpi-l">${esc(this._t("saved_total"))}</div>
              <div class="kpi-v">${Number(b.saved_total_kwh || 0).toFixed(2)} kWh</div>
              <div class="kpi-s">${esc(this._t("pv_harvest"))}: +${Number(b.pv_harvest_total_kwh || 0).toFixed(2)} kWh</div>
            </div>
          </div>

          <div class="meta-grid">
            <div class="meta">
              <div class="meta-l">${esc(this._t("samples"))}</div>
              <div class="meta-v">${b.learned_samples_total ?? 0} <span style="font-size:10.5px;opacity:.7">(${b.rolling_window_hours || 72}h)</span></div>
            </div>
            <div class="meta">
              <div class="meta-l">${esc(this._t("baseline"))}</div>
              <div class="meta-v">${b.baseline_watts != null ? `${Math.round(b.baseline_watts)} W` : "—"} <span style="font-size:10px;opacity:.7">${esc(blSrc)}</span></div>
            </div>
            <div class="meta">
              <div class="meta-l">${esc(this._t("real_vs_nom"))}</div>
              <div class="meta-v">${Number(b.real_24h_kwh || 0).toFixed(1)} / ${Number(b.nominal_24h_kwh || 0).toFixed(1)} kWh</div>
            </div>
            <div class="meta autonomy">
              <div class="meta-l">🔋 ${esc(this._t("autonomy"))}</div>
              <div class="meta-v">${b.battery_autonomy_hours != null ? `~${Number(b.battery_autonomy_hours).toFixed(1)} h` : "—"}</div>
            </div>
          </div>

          ${c.show_modules !== false ? `
            <div class="chips">
              ${mods.length
                ? mods.map((m) => `<span class="chip">✓ ${esc(this._t(`mod_${m}`))}</span>`).join("")
                : `<span class="chip" style="opacity:.7">${esc(this._t("no_modules"))}</span>`}
            </div>
          ` : ""}

          ${c.show_devices !== false && bDevs.length ? `
            <div class="dev-list">
              ${bDevs.map(([eid, bd]) => {
                const name = devsMap[eid]?.friendly_name || eid;
                const dms = this._modeStyle(bd.state || "off");
                const pct = Math.max(0, Math.min(100, Number(bd.raw_modulation_pct || 0)));
                const wTxt = bd.raw_estimated_watts != null ? `~${Math.round(bd.raw_estimated_watts)} W` : "—";
                return `
                  <div class="dev-row">
                    <div class="dev-top">
                      <span>${dms.icon} ${esc(name)}</span>
                      <span style="color:${dms.fg}">${bd.state === "heating" || bd.state === "saturated" ? `~${pct}% · ${wTxt}` : `${esc(this._t(`mode_${bd.state || "off"}`))} (${wTxt})`}</span>
                    </div>
                    <div class="bar"><div class="bar-fill" style="width:${pct}%;background:${dms.fg}"></div></div>
                  </div>`;
              }).join("")}
            </div>
          ` : ""}
        </ha-card>`;
    }
  }

  class HybridHeatingBetaCardEditor extends HTMLElement {
    constructor() {
      super();
      this.attachShadow({ mode: "open" });
      this._config = {};
      this._hass = null;
    }

    setConfig(config) {
      this._config = { title: "", show_devices: true, show_modules: true, compact: false, ...(config || {}) };
      this._render();
    }

    set hass(hass) {
      this._hass = hass;
      if (!this.shadowRoot.innerHTML) this._render();
    }

    _t(k) {
      const l = String(this._hass?.language || navigator.language || "en").toLowerCase().startsWith("hu") ? "hu" : "en";
      return I18N[l][k] ?? I18N.en[k] ?? k;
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
      this.shadowRoot.innerHTML = `
        <style>
          .wrap { display: flex; flex-direction: column; gap: 10px; padding: 8px 0; font-size: 13px; }
          label { display: flex; align-items: center; gap: 8px; }
          input[type="text"] { width: 100%; padding: 6px 8px; border-radius: 6px; border: 1px solid var(--divider-color, #444); background: var(--card-background-color, transparent); color: inherit; }
        </style>
        <div class="wrap">
          <div>
            <div style="margin-bottom:4px;opacity:.8">${esc(this._t("ed_title"))}</div>
            <input type="text" id="ed-title" value="${esc(c.title || "")}">
          </div>
          <label><input type="checkbox" id="ed-devs" ${c.show_devices !== false ? "checked" : ""}><span>${esc(this._t("ed_show_devices"))}</span></label>
          <label><input type="checkbox" id="ed-mods" ${c.show_modules !== false ? "checked" : ""}><span>${esc(this._t("ed_show_modules"))}</span></label>
          <label><input type="checkbox" id="ed-cmp" ${c.compact ? "checked" : ""}><span>${esc(this._t("ed_compact"))}</span></label>
        </div>`;
      const r = this.shadowRoot;
      r.getElementById("ed-title")?.addEventListener("input", (e) => this._emit({ title: e.target.value }));
      r.getElementById("ed-devs")?.addEventListener("change", (e) => this._emit({ show_devices: e.target.checked }));
      r.getElementById("ed-mods")?.addEventListener("change", (e) => this._emit({ show_modules: e.target.checked }));
      r.getElementById("ed-cmp")?.addEventListener("change", (e) => this._emit({ compact: e.target.checked }));
    }
  }

  if (!customElements.get(BETA_CARD_TYPE)) {
    customElements.define(BETA_CARD_TYPE, HybridHeatingBetaCard);
  }
  if (!customElements.get(`${BETA_CARD_TYPE}-editor`)) {
    customElements.define(`${BETA_CARD_TYPE}-editor`, HybridHeatingBetaCardEditor);
  }
})();
