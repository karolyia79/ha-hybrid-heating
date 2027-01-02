/* Hybrid Heating Controller — Multilanguage Native Home Assistant Sidebar Panel (v2.5.0) */

const DAY_KEYS = ["mon", "tue", "wed", "thu", "fri", "sat", "sun"];

function esc(str) {
  return String(str ?? "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

function getNested(obj, path) {
  if (!obj) return undefined;
  return path.split(".").reduce((acc, part) => (acc && acc[part] !== undefined ? acc[part] : undefined), obj);
}

class HybridHeatingPanel extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({ mode: "open" });
    this._hass = null;
    this._panel = null;
    this._lang = null;
    this._dict = null;
    this._fallbackDict = null;
    this._tab = "live";
    this._data = null;
    this._schedule = null;
    this._configDraft = null;
    this._dirty = false;
    this._configDirty = false;
    this._saving = false;
    this._savingConfig = false;
    this._showPauseModal = false;
    this._showReleaseModal = false;
    this._showAiModal = false;
    this._aiModalView = "overview";
    this._aiReviewTab = "pending";
    this._aiStatusData = null;
    this._aiLoading = false;
    this._aiError = "";
    this._aiActionBusy = false;
    this._docDownloading = "";
    this._showRestoreModal = false;
    this._restoreState = null;
    this._restoringBackup = false;
    this._backupIncludeAnalytics = true;
    this._analyticsRange = "24h";
    this._analyticsData = null;
    this._analyticsLoading = false;
    this._analyticsError = "";
    this._analyticsHiddenSeries = {};
    this._analyticsDbStats = null;
    this._analyticsDbBusy = "";
    this._analyticsPurgeDays = 90;
    this._narrow = false;
    this._liveViewMode = "scada";
    this._liveDetailsOpen = false;
    this._scadaDrawer = null;
    this._settingsCat = "setup";
    this._settingsSearch = "";
    this._settingsModifiedOnly = false;
    this._engOpen = {};
    this._pauseRestoreLegacy = true;
    this._toast = "";
    this._selectedDevice = null;
    this._selectedWeek = "1";
    this._selectedDay = "mon";
    this._selectedTemplate = null;
    this._learnPreviewWeek = "1";
    this._learnPreviewDay = "mon";
    this._pollTimer = null;
    this._loadedOnce = false;
    this._draftRevision = 0;
    this._loadSequence = 0;
    let savedUiMode = "simple";
    try {
      const m = window.localStorage.getItem("hybrid_heating_ui_mode");
      if (m === "simple" || m === "advanced") savedUiMode = m;
    } catch (_e) {}
    this._uiMode = savedUiMode;
    let savedCardStates = {};
    try {
      const rawCards = window.localStorage.getItem("hybrid_heating_card_states");
      if (rawCards) {
        const parsed = JSON.parse(rawCards);
        if (parsed && typeof parsed === "object" && !Array.isArray(parsed)) {
          savedCardStates = parsed;
        }
      }
    } catch (_e) {}
    this._cardStates = savedCardStates;

    // Persistent transient UI form states (prevents any control from ever snapping back to defaults!)
    const todayIso = new Date().toISOString().slice(0, 10);
    this._schedSubTab = "master";
    this._selectedHours = new Set();
    this._lastClickedHour = null;
    this._qState = { from: 6, to: 22, on: "1", temp: "" };
    this._tplQState = { from: 6, to: 22, on: "1", temp: "" };
    this._copyTargetDev = "";
    this._copyMasterTarget = "__all__";
    this._newTplName = "";
    this._spDraft = {
      name: "",
      start: todayIso,
      end: todayIso,
      type: "use_cycle_day",
      repeat: false,
      week: 1,
      day: "sun",
      vacTemp: 16.5,
      retHour: "",
      tpl: "",
    };
    this._learnDraft = {
      mode: "cycle",
      durationDays: 7,
      season: "winter",
      templateName: "",
      mergeOnly: true,
    };
  }

  set hass(hass) {
    this._hass = hass;
    if (!hass) return;
    const nextLang = this._detectLanguage(hass);
    if (nextLang !== this._lang) {
      this._lang = nextLang;
      this._loadLocale(nextLang);
    }
    if (!this._loadedOnce) {
      this._loadedOnce = true;
      this._loadState(true, true);
    }
  }

  set panel(panel) {
    this._panel = panel;
  }

  set narrow(value) {
    const next = Boolean(value);
    if (next !== this._narrow) {
      this._narrow = next;
      if (this._data) this._render();
    }
  }

  _detectLanguage(hass) {
    const raw = hass?.locale?.language || hass?.language || navigator.language || "en";
    return String(raw).split("-")[0].toLowerCase();
  }

  _staticBase() {
    return this._panel?.config?.static_url || this._data?.static_url || "/hybrid_heating_static";
  }

  _versionTag() {
    return this._data?.version || this._panel?.config?.version || "2.5.0";
  }

  _hasActiveInputFocus() {
    const ae = this.shadowRoot?.activeElement;
    if (!ae) return false;
    return ["INPUT", "SELECT", "TEXTAREA"].includes(ae.tagName);
  }

  async _fetchLocaleJson(lang) {
    const url = `${this._staticBase()}/locales/${encodeURIComponent(lang)}.json?v=${encodeURIComponent(this._versionTag())}`;
    const resp = await fetch(url, { cache: "no-cache" });
    if (!resp.ok) throw new Error(`HTTP ${resp.status}`);
    return await resp.json();
  }

  async _loadLocale(lang) {
    try {
      if (!this._fallbackDict) {
        this._fallbackDict = await this._fetchLocaleJson("en");
      }
    } catch (e) {
      console.error("Failed to load fallback en.json:", e);
    }

    if (lang === "en") {
      this._dict = this._fallbackDict || {};
      this._render();
      return;
    }

    try {
      this._dict = await this._fetchLocaleJson(lang);
    } catch (_err) {
      this._dict = this._fallbackDict || {};
    }
    this._render();
  }

  t(key, vars = {}) {
    let text = getNested(this._dict, key);
    if (text === undefined) text = getNested(this._fallbackDict, key);
    if (text === undefined) return key;
    return String(text).replace(/\{(\w+)\}/g, (_, k) => (vars[k] !== undefined ? String(vars[k]) : `{${k}}`));
  }

  connectedCallback() {
    this._render();
    if (this._hass && !this._loadedOnce) {
      this._loadedOnce = true;
      this._loadState(true, true);
    }
    this._pollTimer = setInterval(() => {
      // ONLY poll on live monitoring tabs, and NEVER while user is interacting with inputs/dropdowns/modals!
      const isLiveTab = this._tab === "live" || this._tab === "learning";
      if (
        isLiveTab &&
        !this._dirty &&
        !this._configDirty &&
        !this._showPauseModal &&
        !this._showReleaseModal &&
        !this._showAiModal &&
        !this._showRestoreModal &&
        !this._scadaDrawer &&
        !this._hasActiveInputFocus() &&
        this._hass
      ) {
        this._pollState();
      }
    }, 5000);
  }

  async _pollState() {
    await this._loadState(false, false, true);
    if (
      !this._dirty &&
      !this._hasActiveInputFocus() &&
      this._schedule?.active_season !== this._data?.status?.season_profile
    ) {
      await this._loadState(true, false, true);
    }
  }

  disconnectedCallback() {
    if (this._pollTimer) {
      clearInterval(this._pollTimer);
      this._pollTimer = null;
    }
  }

  async _loadState(overwriteSchedule = false, discardDraft = false, isBackgroundPoll = false) {
    if (!this._hass) return;
    const requestId = ++this._loadSequence;
    const draftRevision = this._draftRevision;
    try {
      const entryId = this._panel?.config?.entry_id;
      const res = await this._hass.callWS({
        type: "hybrid_heating/get_state",
        ...(entryId ? { entry_id: entryId } : {}),
      });
      if (requestId !== this._loadSequence) return;
      // If user started editing an input while background poll was in flight, do NOT clobber the DOM!
      if (isBackgroundPoll && (this._hasActiveInputFocus() || this._dirty || this._configDirty)) {
        return;
      }
      this._data = res;
      if (typeof window.__hhSyncBetaCardPicker === "function") {
        window.__hhSyncBetaCardPicker(Boolean(res?.config?.dc_inverter_beta_enabled || res?.status?.dc_inverter_beta?.enabled), this._lang);
      }
      if (!this._configDraft || discardDraft || !this._configDirty) {
        this._configDraft = JSON.parse(JSON.stringify(res.config || {}));
        this._configDirty = false;
      }
      if (
        (overwriteSchedule || !this._schedule) &&
        draftRevision === this._draftRevision &&
        (discardDraft || !this._dirty)
      ) {
        this._schedule = JSON.parse(JSON.stringify(res.schedule));
        if (!Array.isArray(this._schedule.heating_circuits)) this._schedule.heating_circuits = [];
        if (!Array.isArray(this._schedule.rooms)) this._schedule.rooms = [];
        const devIds = Object.keys(this._schedule.devices || {});
        if (!this._selectedDevice || !devIds.includes(this._selectedDevice)) {
          this._selectedDevice = devIds[0] || null;
        }
        const tIds = Object.keys(this._schedule.templates || {});
        if (!this._selectedTemplate || !tIds.includes(this._selectedTemplate)) {
          this._selectedTemplate = tIds[0] || null;
        }
        if (res.schedule?.active_season) {
          this._learnDraft.season = res.schedule.active_season;
        }
        this._dirty = false;
      }
      this._render();
      return true;
    } catch (err) {
      console.error("Hybrid Heating WS error:", err);
      if (!isBackgroundPoll) {
        this._showToast(this.t("toasts.load_error", { err: err.message || err }));
      }
      return false;
    }
  }

  async _saveSchedule() {
    if (!this._hass || !this._schedule) return;
    this._storeActiveProfile();
    const saveRevision = this._draftRevision;
    const scheduleSnapshot = JSON.parse(JSON.stringify(this._schedule));
    this._saving = true;
    this._render();
    try {
      const entryId = this._panel?.config?.entry_id;
      const res = await this._hass.callWS({
        type: "hybrid_heating/save_schedule",
        ...(entryId ? { entry_id: entryId } : {}),
        schedule: scheduleSnapshot,
      });
      if (this._data) this._data.status = res.status;
      if (saveRevision === this._draftRevision) {
        this._schedule = JSON.parse(JSON.stringify(res.schedule));
        if (!Array.isArray(this._schedule.heating_circuits)) this._schedule.heating_circuits = [];
        if (!Array.isArray(this._schedule.rooms)) this._schedule.rooms = [];
        this._dirty = false;
        this._showToast(res.reloaded_rooms ? this.t("toasts.rooms_reloaded") : this.t("toasts.saved"));
        if (res.reloaded_rooms) {
          this._reloadStateAfterSave(3);
        }
      } else {
        this._dirty = true;
        this._showToast(this.t("toasts.saved_with_pending_changes"));
      }
    } catch (err) {
      this._showToast(this.t("toasts.save_error", { err: err.message || err }));
    } finally {
      this._saving = false;
      this._render();
    }
  }

  _syncVisibleConfigInputsToDraft() {
    const r = this.shadowRoot;
    if (!r || !this._configDraft) return;
    r.querySelectorAll("[data-cfg-bool]").forEach((chk) => {
      this._configDraft[chk.dataset.cfgBool] = Boolean(chk.checked);
    });
    r.querySelectorAll("[data-cfg-str]").forEach((sel) => {
      this._configDraft[sel.dataset.cfgStr] = sel.value || null;
    });
    r.querySelectorAll("[data-cfg-text]").forEach((inp) => {
      this._configDraft[inp.dataset.cfgText] = inp.value.trim() || null;
    });
    r.querySelectorAll("[data-cfg-num]").forEach((inp) => {
      const val = parseFloat(inp.value);
      if (!Number.isNaN(val)) {
        this._configDraft[inp.dataset.cfgNum] = val;
      }
    });
  }

  async _saveConfig() {
    if (!this._hass || !this._configDraft) return;
    this._syncVisibleConfigInputsToDraft();
    const c = this._configDraft;
    if (c.has_battery && Number(c.soc_stop_percent ?? 30) >= Number(c.soc_start_percent ?? 35)) {
      this._showToast(this.t("settings.err_soc_stop_must_be_lower"));
      return;
    }
    if (c.has_solar_thermal && Number(c.solar_thermal_stop_delta ?? 2) >= Number(c.solar_thermal_start_delta ?? 6)) {
      this._showToast(this.t("settings.err_solar_stop_must_be_lower"));
      return;
    }
    if (c.has_gas_boiler && Number(c.gas_buffer_min_temp ?? 45) >= Number(c.gas_buffer_max_temp ?? 55)) {
      this._showToast(this.t("settings.err_gas_min_must_be_lower"));
      return;
    }
    if (Number(c.manual_override_min_temp ?? 17) >= Number(c.manual_override_max_temp ?? 26)) {
      this._showToast(this.t("settings.err_override_min_must_be_lower"));
      return;
    }
    if (Number(c.frost_protection_temp ?? 16) < 16) {
      this._showToast(this.t("settings.err_frost_min_16"));
      return;
    }

    this._savingConfig = true;
    this._render();
    try {
      const entryId = this._panel?.config?.entry_id;
      const saveRes = await this._hass.callWS({
        type: "hybrid_heating/save_config",
        ...(entryId ? { entry_id: entryId } : {}),
        config: this._configDraft,
      });
      if (saveRes?.config) {
        this._configDraft = JSON.parse(JSON.stringify(saveRes.config));
        if (this._data) this._data.config = JSON.parse(JSON.stringify(saveRes.config));
      }
      this._configDirty = false;
      this._showToast(this.t("toasts.settings_saved"));
      this._reloadStateAfterSave(3);
    } catch (err) {
      const msg = err?.message === "soc_stop_must_be_lower"
        ? this.t("settings.err_soc_stop_must_be_lower")
        : err?.message === "solar_stop_must_be_lower"
        ? this.t("settings.err_solar_stop_must_be_lower")
        : err?.message === "gas_min_must_be_lower"
        ? this.t("settings.err_gas_min_must_be_lower")
        : err?.message === "override_min_must_be_lower"
        ? this.t("settings.err_override_min_must_be_lower")
        : err?.message === "frost_min_16"
        ? this.t("settings.err_frost_min_16")
        : (err?.message || String(err));
      this._showToast(this.t("toasts.settings_error", { err: msg }));
    } finally {
      this._savingConfig = false;
      this._render();
    }
  }

  _reloadStateAfterSave(retriesLeft = 3) {
    window.setTimeout(async () => {
      if (!this._hass) return;
      const ok = await this._loadState(true, true);
      if (!ok && retriesLeft > 1) {
        this._reloadStateAfterSave(retriesLeft - 1);
      }
    }, 900);
  }

  _isRecord(value) {
    return value !== null && typeof value === "object" && !Array.isArray(value);
  }

  _isValidBackupProfile(profile) {
    if (
      !this._isRecord(profile) ||
      !Number.isInteger(profile.cycle_weeks) ||
      profile.cycle_weeks < 1 ||
      profile.cycle_weeks > 4 ||
      !this._isRecord(profile.devices) ||
      !this._isRecord(profile.templates) ||
      !Array.isArray(profile.special_days)
    ) return false;

    const isHourList = (hours) =>
      Array.isArray(hours) &&
      hours.length === 24 &&
      hours.every((cell) =>
        this._isRecord(cell) &&
        typeof cell.on === "boolean" &&
        Number.isFinite(cell.temp)
      );

    for (const device of Object.values(profile.devices)) {
      if (!this._isRecord(device) || !this._isRecord(device.weeks)) return false;
      for (let week = 1; week <= profile.cycle_weeks; week += 1) {
        const days = device.weeks[String(week)];
        if (!this._isRecord(days) || !DAY_KEYS.every((day) => isHourList(days[day]))) return false;
      }
    }

    for (const template of Object.values(profile.templates)) {
      if (!this._isRecord(template) || typeof template.name !== "string" || !this._isRecord(template.devices)) return false;
      const deviceIds = Object.keys(profile.devices);
      if (
        Object.keys(template.devices).length !== deviceIds.length ||
        !deviceIds.every((deviceId) => isHourList(template.devices[deviceId]))
      ) return false;
    }

    return profile.special_days.every((day) => this._isRecord(day));
  }

  async _exportSchedule() {
    if (!this._schedule || this._saving) return;
    try {
      this._storeActiveProfile();
      const backup = {
        format: "hybrid_heating_schedule",
        version: 1,
        exported_at: new Date().toISOString(),
        schedule: JSON.parse(JSON.stringify(this._schedule)),
      };
      const blob = new Blob([JSON.stringify(backup, null, 2)], { type: "application/json" });
      const url = URL.createObjectURL(blob);
      const link = document.createElement("a");
      link.href = url;
      link.download = `hybrid-heating-schedule-${new Date().toISOString().slice(0, 10)}.json`;
      link.click();
      window.setTimeout(() => URL.revokeObjectURL(url), 1000);
      this._showToast(this.t("toasts.backup_exported"));
    } catch (err) {
      this._showToast(this.t("toasts.backup_error", { err: err.message || err }));
    }
  }

  async _importScheduleFile(file) {
    if (!file) return;
    if (this._saving) {
      this._showToast(this.t("toasts.backup_busy"));
      return;
    }
    if (!window.confirm(this.t("schedule.import_confirm"))) return;

    try {
      if (file.size > 5 * 1024 * 1024) throw new Error(this.t("toasts.backup_too_large"));
      const backup = JSON.parse(await file.text());
      const season = backup?.schedule?.active_season;
      const profiles = backup?.schedule?.profiles;
      if (
        backup?.format !== "hybrid_heating_schedule" ||
        backup?.version !== 1 ||
        !["winter", "summer"].includes(season) ||
        !this._isRecord(profiles) ||
        !this._isValidBackupProfile(profiles.winter) ||
        !this._isValidBackupProfile(profiles.summer)
      ) {
        throw new Error(this.t("toasts.backup_invalid"));
      }

      const importedProfiles = JSON.parse(JSON.stringify(profiles));
      this._schedule = {
        ...importedProfiles[season],
        active_season: season,
        selected_template_id: backup.schedule.selected_template_id ?? null,
        heating_circuits: Array.isArray(backup.schedule.heating_circuits)
          ? JSON.parse(JSON.stringify(backup.schedule.heating_circuits))
          : (this._schedule.heating_circuits || []),
        rooms: Array.isArray(backup.schedule.rooms)
          ? JSON.parse(JSON.stringify(backup.schedule.rooms))
          : (this._schedule.rooms || []),
        profiles: importedProfiles,
      };
      const deviceIds = Object.keys(this._schedule.devices);
      if (!deviceIds.includes(this._selectedDevice)) this._selectedDevice = deviceIds[0] || null;
      const templateIds = Object.keys(this._schedule.templates);
      if (!templateIds.includes(this._selectedTemplate)) this._selectedTemplate = templateIds[0] || null;
      this._selectedWeek = "1";
      this._draftRevision += 1;
      this._loadSequence += 1;
      this._dirty = true;
      this._render();
      this._showToast(this.t("toasts.backup_imported"));
    } catch (err) {
      this._showToast(this.t("toasts.backup_import_error", { err: err.message || err }));
    }
  }

  async _runAction(action, extraPayload = {}) {
    if (!this._hass) return;
    try {
      const entryId = this._panel?.config?.entry_id;
      const res = await this._hass.callWS({
        type: "hybrid_heating/action",
        ...(entryId ? { entry_id: entryId } : {}),
        lang: this._lang || "en",
        action,
        ...extraPayload,
      });
      if (this._data) {
        this._data.status = res.status;
        this._data.schedule = res.schedule;
        if (action === "toggle_dry_run" && res.dry_run !== undefined) {
          if (this._data.config) this._data.config.dry_run_mode = res.dry_run;
          if (this._configDraft) this._configDraft.dry_run_mode = res.dry_run;
        }
      }
      if (action === "add_hu_holidays") {
        this._schedule = JSON.parse(JSON.stringify(res.schedule));
        this._dirty = false;
        this._showToast(this.t("toasts.holidays_added", { count: res.added || 0 }));
      } else if (action === "toggle_dry_run") {
        this._showToast(this.t(res.dry_run ? "toasts.dry_run_on" : "toasts.dry_run_off"));
      } else if (action === "learning_start") {
        this._showToast(this.t("toasts.learning_started"));
      } else if (action === "learning_stop") {
        this._showToast(this.t("toasts.learning_stopped"));
      } else if (action === "learning_apply") {
        this._schedule = JSON.parse(JSON.stringify(res.schedule));
        this._dirty = false;
        this._showToast(this.t("toasts.learning_applied", { slots: res.applied?.applied_slots || 0 }));
      } else if (action === "learning_discard") {
        this._showToast(this.t("toasts.learning_discarded"));
      } else if (action === "clear_manual_override" || action === "clear_room_override") {
        this._showToast(this.t("toasts.override_cleared"));
      } else if (action === "start_boost") {
        this._showToast(this.t("toasts.boost_started"));
      } else if (action === "cancel_boost") {
        this._showToast(this.t("toasts.boost_cancelled"));
      } else if (action === "start_room_boost") {
        this._showToast(this.t("toasts.room_boost_started"));
      } else if (action === "cancel_room_boost") {
        this._showToast(this.t("toasts.room_boost_cancelled"));
      } else if (action === "set_dc_inverter_beta_baseline") {
        const w = res.baseline_watts;
        this._showToast(w != null ? this.t("toasts.beta_baseline_captured", { w: Math.round(w) }) : this.t("toasts.beta_baseline_missing"));
      } else if (action === "reset_dc_inverter_beta") {
        this._showToast(this.t("toasts.beta_reset_done"));
      } else if (action === "set_pump_eco") {
        this._showToast(this.t("toasts.pump_eco_updated"));
      } else if (action === "reset_pump_eco_learning") {
        this._showToast(this.t("toasts.pump_eco_learning_reset"));
      } else if (action === "set_kids_control") {
        this._showToast(this.t("toasts.kids_control_updated"));
      } else {
        this._showToast(this.t("toasts.action_done"));
      }
      this._showPauseModal = false;
      this._render();
    } catch (err) {
      this._showToast(this.t("toasts.action_error", { err: err.message || err }));
    }
  }

  _showToast(msg) {
    this._toast = msg;
    const toastEl = this.shadowRoot?.querySelector("#toast-box");
    if (toastEl) {
      toastEl.textContent = msg;
      toastEl.style.display = msg ? "block" : "none";
    } else {
      this._render();
    }
    clearTimeout(this._toastTimer);
    this._toastTimer = setTimeout(() => {
      this._toast = "";
      const el = this.shadowRoot?.querySelector("#toast-box");
      if (el) {
        el.style.display = "none";
      }
    }, 3500);
  }

  _devName(entityId) {
    return (
      this._data?.status?.devices?.[entityId]?.friendly_name ||
      this._hass?.states?.[entityId]?.attributes?.friendly_name ||
      entityId
    );
  }

  _syncSaveBarsInPlace() {
    const sb = this.shadowRoot?.querySelector("#save-bar-schedule");
    if (sb) sb.style.display = (this._dirty && this._tab !== "settings") ? "flex" : "none";
    const cb = this.shadowRoot?.querySelector("#save-bar-config");
    if (cb) cb.style.display = (this._configDirty && (this._tab === "settings" || this._tab === "help")) ? "flex" : "none";
  }

  _markDirty() {
    this._draftRevision += 1;
    this._dirty = true;
    this._syncSaveBarsInPlace();
  }

  _markConfigDirty() {
    this._configDirty = true;
    this._syncSaveBarsInPlace();
  }

  _storeActiveProfile() {
    if (!this._schedule?.profiles || !this._schedule.active_season) return;
    const { active_season, profiles, heating_circuits, rooms, selected_template_id, ...activeData } = this._schedule;
    profiles[active_season] = JSON.parse(JSON.stringify(activeData));
  }

  _selectScheduleSeason(season) {
    if (!this._schedule?.profiles || !this._schedule.profiles[season]) return;
    this._storeActiveProfile();
    this._schedule.active_season = season;
    Object.assign(
      this._schedule,
      JSON.parse(JSON.stringify(this._schedule.profiles[season]))
    );
    this._selectedTemplate = null;
    this._markDirty();
    this._render();
  }

  _formatLogItem(item) {
    const params = { ...(item.params || {}) };
    if (item.key === "mode_changed" && params.mode) {
      params.mode = this.t(`modes.${params.mode}`);
    }
    if ((item.key === "electric_power_source" || item.key === "electric_power_source_partial") && params.source) {
      params.source = this._scadaLabelForTag(params.source);
      if (params.backup) {
        params.backup = this.t(params.backup === "battery" ? "scada.src_battery" : "scada.src_grid");
      }
    }
    return this.t(`log.${item.key}`, params);
  }

  _isAdvanced() {
    return this._uiMode === "advanced";
  }

  _setUiMode(mode) {
    this._uiMode = mode === "advanced" ? "advanced" : "simple";
    try {
      window.localStorage.setItem("hybrid_heating_ui_mode", this._uiMode);
    } catch (_e) {}
    this._render();
  }

  _persistCardStates() {
    try {
      window.localStorage.setItem("hybrid_heating_card_states", JSON.stringify(this._cardStates || {}));
    } catch (_e) {}
  }

  _setAllVisibleCards(openState) {
    const r = this.shadowRoot;
    if (!r) return;
    r.querySelectorAll("details.card-details[data-card-id]").forEach((det) => {
      const cid = det.dataset.cardId;
      det.open = Boolean(openState);
      this._cardStates[cid] = Boolean(openState);
    });
    this._persistCardStates();
  }

  _renderModeBar() {
    const adv = this._isAdvanced();
    return `
      <div class="mode-bar">
        <div class="row" style="gap:8px;flex-wrap:wrap">
          <button type="button" class="pill ${!adv ? "active" : ""}" data-ui-mode="simple">${esc(this.t("ui_mode.simple"))}</button>
          <button type="button" class="pill ${adv ? "active" : ""}" data-ui-mode="advanced">${esc(this.t("ui_mode.advanced"))}</button>
          <button type="button" class="btn btn-sm" id="btn-cards-expand-all">${esc(this.t("ui_mode.expand_all"))}</button>
          <button type="button" class="btn btn-sm" id="btn-cards-collapse-all">${esc(this.t("ui_mode.collapse_all"))}</button>
        </div>
        <span style="font-size:12px;opacity:.8">${esc(this.t(adv ? "ui_mode.advanced_hint" : "ui_mode.simple_hint"))}</span>
      </div>
    `;
  }

  _renderCollapsibleCard(cardId, title, bodyHtml, { defaultOpen = false, badge = "", rightHtml = "", extraClass = "" } = {}) {
    const isOpen = Object.prototype.hasOwnProperty.call(this._cardStates || {}, cardId)
      ? Boolean(this._cardStates[cardId])
      : Boolean(defaultOpen);
    return `
      <details class="card card-details ${extraClass}" data-card-id="${esc(cardId)}" ${isOpen ? "open" : ""}>
        <summary class="card-summary">
          <div class="row" style="gap:8px">
            <span class="card-chevron">▾</span>
            <span class="card-summary-title">${esc(title)}</span>
            ${badge ? `<span class="badge badge-muted">${esc(badge)}</span>` : ""}
          </div>
          ${rightHtml ? `<div class="summary-actions">${rightHtml}</div>` : ""}
        </summary>
        <div class="card-details-body">
          ${bodyHtml}
        </div>
      </details>
    `;
  }

  _collectConfigWarnings(sched) {
    const warnings = [];
    if (!sched) return warnings;
    const devs = sched.devices || {};
    const rooms = sched.rooms || [];
    const liveDevs = this._data?.status?.devices || {};

    // 1) Duplicate devices across rooms
    const devRoomMap = {};
    for (const rm of rooms) {
      const rName = rm.name || rm.id;
      for (const did of (rm.devices || [])) {
        if (!devRoomMap[did]) devRoomMap[did] = [];
        devRoomMap[did].push(rName);
      }
    }
    for (const [did, rList] of Object.entries(devRoomMap)) {
      if (rList.length > 1) {
        warnings.push({
          level: "error",
          text: this.t("devices.health_dup_device", { device: this._devName(did), rooms: rList.join(", ") }),
        });
      }
    }

    // 2) Duplicate / conflicting mirror thermostats across active targets
    const hybridRoomIds = new Set(rooms.filter((rm) => rm.mirror_mode === "follow_active").map((rm) => rm.id));
    const mirrorTargetMap = {};
    const addMirrorRef = (mid, label) => {
      if (!mirrorTargetMap[mid]) mirrorTargetMap[mid] = [];
      mirrorTargetMap[mid].push(label);
    };
    for (const rm of rooms) {
      if (rm.mirror_mode === "follow_active") {
        const hm = rm.hybrid_mirror_thermostats || [];
        if (!hm.length) {
          warnings.push({
            level: "warn",
            text: this.t("devices.health_hybrid_empty", { room: rm.name || rm.id }),
          });
        }
        for (const mid of hm) addMirrorRef(mid, rm.name || rm.id);
      }
    }
    for (const [did, d] of Object.entries(devs)) {
      const ownerRoom = rooms.find((rm) => (rm.devices || []).includes(did));
      if (ownerRoom && hybridRoomIds.has(ownerRoom.id)) continue;
      for (const mid of (d.mirror_thermostats || [])) {
        addMirrorRef(mid, this._devName(did));
      }
    }
    for (const [mid, targets] of Object.entries(mirrorTargetMap)) {
      if (targets.length > 1) {
        warnings.push({
          level: "error",
          text: this.t("devices.health_dup_mirror", { mirror: this._devName(mid), targets: targets.join(", ") }),
        });
      }
    }

    // 3) Room completeness checks
    const pgasList = sched.passive_gas_convectors || [];
    for (const rm of rooms) {
      const hasRoomPgas = pgasList.some((pg) => pg.enabled !== false && pg.room_id === rm.id);
      if (!(rm.devices || []).length && !hasRoomPgas) {
        warnings.push({
          level: "warn",
          text: this.t("devices.health_room_no_devices", { room: rm.name || rm.id }),
        });
      }
      if (!rm.room_temp_sensor) {
        warnings.push({
          level: "warn",
          text: this.t("devices.health_room_no_sensor", { room: rm.name || rm.id }), fixTab: "devices",
        });
      }
    }

    // 4) Per-device sensor & generic_thermostat double-hysteresis checks
    for (const [did, d] of Object.entries(devs)) {
      if (!d.enabled) continue;
      const ownerRoom = rooms.find((rm) => (rm.devices || []).includes(did));
      const hasRoomSensor = Boolean(d.room_temp_sensor || ownerRoom?.room_temp_sensor);
      if (d.type === "fancoil" && !hasRoomSensor) {
        warnings.push({
          level: "warn",
          text: this.t("devices.health_fc_no_sensor", { device: this._devName(did) }), fixTab: "devices",
        });
      }
      const isSwHeater = (d.type === "direct_electric" || d.type === "gas_convector") && (did.startsWith("switch.") || did.startsWith("input_boolean."));
      if (isSwHeater && !hasRoomSensor) {
        warnings.push({
          level: "warn",
          text: this.t("devices.health_switch_heater_no_sensor", { device: this._devName(did) }), fixTab: "devices",
        });
      }
      const isGeneric = Boolean(liveDevs[did]?.is_generic_thermostat);
      if (isGeneric && (Number(d.hysteresis_on || 0) > 0 || Number(d.hysteresis_off || 0) > 0)) {
        warnings.push({
          level: "warn",
          fixTab: "devices", text: this.t("devices.health_generic_hyst", {
            device: this._devName(did),
            on: d.hysteresis_on ?? 0,
            off: d.hysteresis_off ?? 0,
          }),
        });
      }
    }
    // 5) Mixed cooling circuit isolation check
    for (const circ of (sched.heating_circuits || [])) {
      if (!circ.enabled || !circ.allow_cooling) continue;
      for (const did of (circ.devices || [])) {
        const d = devs[did];
        if (!d || d.type !== "fancoil") continue;
        if (!d.can_cool && !d.isolation_valve) {
          warnings.push({
            level: "warn",
            fixTab: "devices",
            text: this.t("devices.health_mixed_cool_unisolated", { circuit: circ.name || circ.id, device: this._devName(did) }),
          });
        }
      }
    }
    // 6) Passive (dumb) gas convector indicator-sensor checks
    const livePgasMap = {};
    (this._data?.status?.passive_gas_convectors || []).forEach((pg) => { livePgasMap[pg.id] = pg; });
    for (const pg of (sched.passive_gas_convectors || [])) {
      if (pg.enabled === false) continue;
      const pgName = pg.name || pg.id;
      const ind = String(pg.indicator_entity || "").trim();
      const isHydrFollowPump = Boolean(pg.follow_pump) && ["radiator", "fancoil", "underfloor", "ceiling"].includes(pg.emitter_type || "");
      if (isHydrFollowPump) {
        // Valve-less hydronic emitter mirroring central pump — intentionally no separate pipe sensor needed!
      } else if (!ind) {
        warnings.push({
          level: "warn",
          fixTab: "devices",
          text: this.t("devices.health_pgas_no_indicator", { name: pgName }),
        });
      } else if (livePgasMap[pg.id] && !livePgasMap[pg.id].available) {
        warnings.push({
          level: "warn",
          fixTab: "devices",
          text: this.t("devices.health_pgas_sensor_unavail", { name: pgName, sensor: ind }),
        });
      }
      if (!pg.room_id) {
        warnings.push({
          level: "warn",
          fixTab: "devices",
          text: this.t("devices.health_pgas_no_room", { name: pgName }),
        });
      }
    }
    return warnings;
  }

  _render() {
    const root = this.shadowRoot;
    if (!this._dict && !this._fallbackDict) {
      root.innerHTML = `<div style="padding:24px;font-family:Roboto,sans-serif;color:var(--primary-text-color,#eee)">Loading...</div>`;
      return;
    }

    const status = this._data?.status || {};
    const sched = this._schedule;
    const cfg = this._data?.config || {};
    const modeLabel = status.mode ? this.t(`modes.${status.mode}`) : this.t("loading");
    const boostDelta = cfg.boost_delta_temp ?? 2.0;
    const boostCoolDelta = cfg.boost_cool_delta_temp ?? 1.0;
    const isCoolBoostNow = Boolean(status.cooling_mode_active || status.control_mode === "cooling" || status.season_profile === "summer");
    const ver = this._versionTag();
    const learningActive = Boolean(status.learning?.active);

    root.innerHTML = `
      <style>
        :host {
          display: block;
          min-height: 100vh;
          background: var(--primary-background-color, #111);
          color: var(--primary-text-color, #eee);
          font-family: var(--paper-font-body1_-_font-family, Roboto, sans-serif);
          box-sizing: border-box;
        }
        * { box-sizing: border-box; }
        .topbar {
          display: flex; align-items: center; justify-content: space-between; flex-wrap: wrap; gap: 12px;
          padding: 14px 20px;
          background: var(--app-header-background-color, var(--primary-color, #03a9f4));
          color: var(--app-header-text-color, #fff);
        }
        .topbar h1 { margin: 0; font-size: 20px; font-weight: 600; display: flex; align-items: center; gap: 10px; flex-wrap: wrap; }
        .badge {
          display: inline-block; padding: 4px 10px; border-radius: 999px; font-size: 12px; font-weight: 600;
          background: rgba(255,255,255,0.2);
        }
        .ver-btn {
          padding: 4px 10px; border-radius: 999px; font-size: 12px; font-weight: 700;
          background: rgba(0,0,0,0.22); color: inherit; border: 1px solid rgba(255,255,255,0.35);
          cursor: pointer;
        }
        .ver-btn:hover { background: rgba(0,0,0,0.38); }
        .badge-ok { background: #2e7d32; color: #fff; }
        .badge-warn { background: #ef6c00; color: #fff; }
        .badge-err { background: #c62828; color: #fff; }
        .badge-info { background: #1565c0; color: #fff; }
        .badge-purple { background: #6a1b9a; color: #fff; }
        .badge-teal { background: #0f766e; color: #fff; }
        .badge-indigo { background: #4338ca; color: #fff; }
        .badge-muted { background: var(--divider-color, #444); color: var(--primary-text-color, #eee); }
        .ai-btn {
          display: inline-flex; align-items: center; gap: 6px; padding: 4px 11px; border-radius: 999px;
          font-size: 12px; font-weight: 700; cursor: pointer;
          background: rgba(0,0,0,0.26); color: #fff; border: 1px solid rgba(255,255,255,0.38);
        }
        .ai-btn:hover { background: rgba(0,0,0,0.42); }
        .ai-dot { width: 8px; height: 8px; border-radius: 50%; display: inline-block; }
        .ai-dot.ok { background: #22c55e; box-shadow: 0 0 6px rgba(34,197,94,0.8); }
        .ai-dot.alert { background: #ef4444; box-shadow: 0 0 8px rgba(239,68,68,0.9); }
        .ai-anom-banner {
          width: 100%; display: flex; align-items: center; justify-content: space-between; gap: 10px;
          padding: 12px 14px; border-radius: 10px; font-weight: 700; font-size: 13.5px; cursor: pointer;
          border: 1px solid transparent; margin: 12px 0; text-align: left; color: #fff;
        }
        .ai-anom-banner.ok { background: linear-gradient(135deg, #15803d, #16a34a); border-color: rgba(74,222,128,0.45); }
        .ai-anom-banner.alert { background: linear-gradient(135deg, #b91c1c, #dc2626); border-color: rgba(248,113,113,0.55); }
        .ai-db-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(230px, 1fr)); gap: 10px; margin: 10px 0; }
        .ai-db-card { background: var(--secondary-background-color, rgba(128,128,128,0.12)); border: 1px solid var(--divider-color, rgba(148,163,184,0.22)); border-radius: 10px; padding: 10px 12px; font-size: 12px; }
        .ai-tabs { display: flex; gap: 6px; margin-bottom: 12px; border-bottom: 1px solid var(--divider-color, #333); padding-bottom: 8px; }
        .ai-rev-item { background: var(--secondary-background-color, rgba(128,128,128,0.10)); border: 1px solid var(--divider-color, rgba(148,163,184,0.22)); border-radius: 10px; padding: 10px 12px; margin-bottom: 9px; font-size: 12.5px; }
        .ai-reason-row { display: flex; flex-wrap: wrap; gap: 5px; margin-top: 8px; }

        .tabs {
          display: flex; gap: 4px; padding: 0 16px; overflow-x: auto;
          background: var(--card-background-color, #1c1c1c);
          border-bottom: 1px solid var(--divider-color, #333);
        }
        .tab {
          padding: 12px 16px; cursor: pointer; border: none; background: transparent;
          color: var(--secondary-text-color, #aaa); font-size: 14px; font-weight: 500;
          border-bottom: 3px solid transparent; white-space: nowrap;
        }
        .tab.active {
          color: var(--primary-color, #03a9f4);
          border-bottom-color: var(--primary-color, #03a9f4);
        }
        .container { max-width: 1280px; margin: 0 auto; padding: 18px; }
        .card {
          background: var(--card-background-color, #1e1e1e);
          border: 1px solid var(--divider-color, #333);
          border-radius: 12px; padding: 16px; margin-bottom: 16px;
        }
        .card-warn {
          border-color: #ef6c00;
          background: rgba(239, 108, 0, 0.12);
        }
        .card-ok {
          border-color: #2e7d32;
          background: rgba(46, 125, 50, 0.10);
        }
        .card-err {
          border-color: #c62828;
          background: rgba(198, 40, 40, 0.12);
        }
        .mode-bar {
          display: flex; align-items: center; justify-content: space-between; flex-wrap: wrap; gap: 10px;
          padding: 10px 14px; margin-bottom: 14px; border-radius: 10px;
          background: var(--card-background-color, #1e1e1e);
          border: 1px solid var(--divider-color, #333);
        }
        details.card-details { padding: 0; }
        details.card-details > summary.card-summary {
          list-style: none; cursor: pointer; padding: 14px 16px;
          display: flex; align-items: center; justify-content: space-between; gap: 10px; flex-wrap: wrap;
          user-select: none;
        }
        details.card-details > summary.card-summary::-webkit-details-marker { display: none; }
        .card-summary-title { font-size: 16px; font-weight: 600; }
        .card-chevron { display: inline-block; transition: transform 0.18s ease; opacity: .75; font-size: 14px; }
        details.card-details:not([open]) .card-chevron { transform: rotate(-90deg); }
        .card-details-body { padding: 14px 16px 16px 16px; border-top: 1px solid var(--divider-color, rgba(128,128,128,0.18)); }
        .card h2 { margin: 0 0 12px 0; font-size: 16px; font-weight: 600; }
        .card h3 { margin: 14px 0 8px 0; font-size: 14px; font-weight: 600; }
        .row { display: flex; flex-wrap: wrap; gap: 12px; align-items: center; }
        .grid-stats { display: grid; grid-template-columns: repeat(auto-fit, minmax(150px, 1fr)); gap: 10px; }
        .grid-form { display: grid; grid-template-columns: repeat(auto-fit, minmax(260px, 1fr)); gap: 12px; }
        .stat {
          background: var(--secondary-background-color, rgba(128,128,128,0.08));
          border-radius: 8px; padding: 10px 12px;
        }
        .stat .lbl { font-size: 11px; color: var(--secondary-text-color, #aaa); text-transform: uppercase; }
        .stat .val { font-size: 18px; font-weight: 700; margin-top: 2px; }
        .btn {
          padding: 8px 14px; border-radius: 8px; border: 1px solid var(--divider-color, #444);
          background: var(--secondary-background-color, #2a2a2a); color: var(--primary-text-color, #eee);
          cursor: pointer; font-size: 13px; font-weight: 500;
        }
        .btn:hover { filter: brightness(1.12); }
        .btn-primary { background: var(--primary-color, #03a9f4); color: #fff; border-color: transparent; }
        .btn-danger { background: #c62828; color: #fff; border-color: transparent; }
        .btn-warn { background: #ef6c00; color: #fff; border-color: transparent; }
        .btn-ok { background: #2e7d32; color: #fff; border-color: transparent; }
        .btn-sm { padding: 5px 10px; font-size: 12px; }
        .pill {
          padding: 6px 12px; border-radius: 999px; border: 1px solid var(--divider-color, #444);
          background: transparent; color: var(--primary-text-color, #eee); cursor: pointer; font-size: 13px;
        }
        .pill.active { background: var(--primary-color, #03a9f4); color: #fff; border-color: transparent; }
        input, select {
          padding: 7px 10px; border-radius: 6px; border: 1px solid var(--divider-color, #555);
          background: var(--primary-background-color, #111); color: var(--primary-text-color, #eee);
          font-size: 13px;
        }
        table { width: 100%; border-collapse: collapse; font-size: 13px; }
        th, td { padding: 8px 10px; text-align: left; border-bottom: 1px solid var(--divider-color, #333); vertical-align: top; }
        th { color: var(--secondary-text-color, #aaa); font-weight: 600; font-size: 12px; }

        .hour-grid {
          display: grid; grid-template-columns: repeat(auto-fill, minmax(125px, 1fr)); gap: 8px; margin-top: 12px;
        }
        .hour-cell {
          border: 1px solid var(--divider-color, #444); border-radius: 8px; padding: 8px;
          background: var(--secondary-background-color, rgba(128,128,128,0.06));
          display: flex; flex-direction: column; gap: 6px;
        }
        .hour-cell.off { opacity: 0.55; }
        .hour-cell.empty { opacity: 0.35; border-style: dashed; }
        .hour-hdr { display: flex; justify-content: space-between; align-items: center; font-weight: 600; font-size: 13px; }
        .hour-cell input[type="number"] { width: 100%; text-align: center; font-weight: 600; }
        .multi-box {
          max-height: 160px; overflow: auto; border: 1px solid var(--divider-color, #444);
          border-radius: 6px; padding: 6px 8px; background: var(--primary-background-color, #111);
        }
        .progress-track {
          width: 100%; height: 12px; border-radius: 999px; overflow: hidden;
          background: rgba(128,128,128,0.22); margin: 10px 0;
        }
        .progress-fill {
          height: 100%; background: var(--primary-color, #03a9f4); transition: width 0.3s ease;
        }
        .log-list {
          max-height: 260px; overflow: auto; font-family: monospace; font-size: 12px;
          display: flex; flex-direction: column; gap: 4px;
        }
        .log-item { padding: 5px 8px; border-radius: 6px; background: rgba(128,128,128,0.08); }
        .log-item.warn { border-left: 3px solid #ef6c00; }
        .log-item.error { border-left: 3px solid #c62828; }
        .log-item.info { border-left: 3px solid #03a9f4; }
        .modal-backdrop {
          position: fixed; inset: 0; z-index: 100; background: rgba(0,0,0,0.65);
          display: flex; align-items: center; justify-content: center; padding: 16px;
        }
        .modal {
          background: var(--card-background-color, #222); border: 1px solid var(--divider-color, #444);
          border-radius: 14px; max-width: 620px; width: 100%; max-height: 85vh; overflow: auto; padding: 20px;
          box-shadow: 0 12px 32px rgba(0,0,0,0.6);
        }
        .modal h2 { margin: 0 0 10px 0; font-size: 18px; }
        .modal-actions { display: flex; flex-direction: column; gap: 8px; margin-top: 14px; }
        .save-bar {
          position: sticky; bottom: 12px; z-index: 20;
          display: flex; justify-content: space-between; align-items: center; flex-wrap: wrap; gap: 10px;
          padding: 12px 16px; border-radius: 10px;
          background: #1565c0; color: #fff; box-shadow: 0 4px 16px rgba(0,0,0,0.4);
          margin-top: 14px;
        }
        .toast {
          position: fixed; right: 20px; bottom: 20px; z-index: 120;
          background: #323232; color: #fff; padding: 10px 16px; border-radius: 8px;
          box-shadow: 0 4px 14px rgba(0,0,0,0.4); font-size: 13px;
        }
        label { font-size: 12px; color: var(--secondary-text-color, #aaa); display: flex; flex-direction: column; gap: 4px; }
        .inline-check { flex-direction: row; align-items: center; gap: 6px; font-size: 13px; color: var(--primary-text-color, #eee); cursor: pointer; }
        .doc-grid {
          display: grid; grid-template-columns: repeat(auto-fit, minmax(290px, 1fr)); gap: 12px; margin-top: 12px;
        }
        .doc-item {
          padding: 14px; border-radius: 10px;
          border: 1px solid var(--divider-color, #333);
          background: rgba(127, 127, 127, 0.06);
          display: flex; flex-direction: column; justify-content: space-between; gap: 10px;
        }
        .doc-item-title { font-size: 14.5px; font-weight: 700; margin: 0 0 4px 0; }
        .doc-item-sub { font-size: 12.5px; opacity: .82; margin: 0; line-height: 1.45; }
        .doc-btn-link {
          display: inline-flex; align-items: center; justify-content: center; gap: 4px;
          padding: 8px 12px; border-radius: 8px; font-size: 13px; font-weight: 600;
          text-decoration: none; border: 1px solid var(--divider-color, #444);
          color: var(--primary-text-color, #eee); background: transparent; cursor: pointer;
        }
        .doc-btn-link:hover { background: rgba(127, 127, 127, 0.16); }
        .modal-wide { max-width: 820px; width: 96vw; max-height: 88vh; overflow-y: auto; }
        .restore-opt {
          display: flex; align-items: flex-start; gap: 10px; padding: 10px 12px;
          border-radius: 8px; border: 1px solid var(--divider-color, #333);
          background: rgba(127, 127, 127, 0.05); margin-bottom: 8px; cursor: pointer;
        }
        .restore-opt.disabled { opacity: .45; cursor: not-allowed; }
        .restore-opt input[type="checkbox"] { margin-top: 3px; width: 16px; height: 16px; flex-shrink: 0; }
        .restore-opt-title { font-weight: 700; font-size: 13.5px; color: var(--primary-text-color, #eee); }
        .restore-opt-hint { font-size: 12px; opacity: .78; margin-top: 2px; line-height: 1.4; }
        .restore-warn { font-size: 12px; color: #ffb74d; margin-top: 4px; font-weight: 600; }
        .remap-table { width: 100%; border-collapse: collapse; font-size: 12.5px; margin-top: 8px; }
        .remap-table th, .remap-table td { border-bottom: 1px solid var(--divider-color, #333); padding: 7px 8px; text-align: left; vertical-align: middle; }
        .remap-table select { width: 100%; max-width: 320px; }
        .remap-missing-row { background: rgba(239, 108, 0, 0.08); }
        .menu-btn {
          display: inline-flex; align-items: center; justify-content: center;
          width: 38px; height: 38px; border-radius: 50%; border: none;
          background: rgba(255,255,255,0.14); color: inherit; cursor: pointer;
          margin-right: 4px; flex-shrink: 0;
        }
        .menu-btn:hover { background: rgba(255,255,255,0.26); }

        .scada-shell {
          position: relative; border-radius: 14px; overflow: hidden;
          border: 1px solid var(--divider-color, #2d3748);
          background: radial-gradient(circle at 20% 15%, rgba(14,165,233,0.10), transparent 55%),
                      radial-gradient(circle at 82% 80%, rgba(249,115,22,0.08), transparent 55%),
                      var(--card-background-color, #161b22);
          padding: 14px; margin-bottom: 14px;
        }
        .scada-hdr {
          display: flex; align-items: center; justify-content: space-between;
          flex-wrap: wrap; gap: 10px; margin-bottom: 10px;
        }
        .scada-svg-wrap { width: 100%; overflow-x: auto; position: relative; }
        .scada-svg { width: 100%; min-width: 760px; height: auto; display: block; user-select: none; }
        .scada-node { cursor: pointer; transition: filter 0.18s ease, transform 0.18s ease; }
        .scada-node:hover { filter: drop-shadow(0 0 8px rgba(56,189,248,0.45)); }
        .scada-pipe-hit { cursor: help; stroke: transparent; stroke-width: 16; fill: none; }
        .scada-flow { stroke-dasharray: 10 8; animation: hhFlow 1.2s linear infinite; }
        .scada-flow-slow { stroke-dasharray: 8 10; animation: hhFlow 2.2s linear infinite; }
        .scada-flow-rev { stroke-dasharray: 10 8; animation: hhFlowRev 1.2s linear infinite; }
        .scada-flow-passive { stroke-dasharray: 4 7; animation: hhFlow 3.0s linear infinite; opacity: 0.72; }
        .scada-spin { transform-box: fill-box; transform-origin: center; animation: hhSpin 1.8s linear infinite; }
        .scada-pulse { animation: hhPulse 1.6s ease-in-out infinite; }
        @keyframes hhFlow { from { stroke-dashoffset: 36; } to { stroke-dashoffset: 0; } }
        @keyframes hhFlowRev { from { stroke-dashoffset: 0; } to { stroke-dashoffset: 36; } }
        @keyframes hhSpin { from { transform: rotate(0deg); } to { transform: rotate(360deg); } }
        @keyframes hhPulse { 0%,100% { opacity: 1; } 50% { opacity: 0.45; } }
        .scada-wave { animation: hhWave 1.8s ease-in-out infinite; }
        @keyframes hhWave { 0%,100% { opacity: 0.95; transform: translateY(0px); } 50% { opacity: 0.35; transform: translateY(-2px); } }
        .scada-flame { transform-box: fill-box; transform-origin: center bottom; animation: hhFlame 1.1s ease-in-out infinite alternate; }
        @keyframes hhFlame { from { transform: scaleY(0.92) scaleX(0.96); } to { transform: scaleY(1.08) scaleX(1.04); } }
        .scada-tooltip {
          position: fixed; z-index: 200; pointer-events: none;
          max-width: 310px; padding: 10px 12px; border-radius: 10px;
          background: rgba(15, 23, 42, 0.96); color: #f1f5f9;
          border: 1px solid rgba(56, 189, 248, 0.45);
          box-shadow: 0 10px 28px rgba(0, 0, 0, 0.55);
          font-size: 12px; line-height: 1.45; display: none;
        }
        .scada-tooltip h4 { margin: 0 0 6px 0; font-size: 13px; color: #38bdf8; }
        .scada-tt-row { display: flex; justify-content: space-between; gap: 12px; margin: 2px 0; }
        .scada-tt-k { opacity: .75; }
        .scada-tt-v { font-weight: 600; text-align: right; }

        .tl-bar {
          display: flex; width: 100%; height: 22px; border-radius: 8px; overflow: hidden;
          background: rgba(128,128,128,0.16); border: 1px solid var(--divider-color, #333);
        }
        .tl-seg { height: 100%; min-width: 2px; transition: opacity .15s; cursor: help; }
        .tl-seg:hover { opacity: .82; }
        .tl-legend { display: flex; flex-wrap: wrap; gap: 10px; margin-top: 8px; font-size: 11.5px; opacity: .88; }
        .tl-dot { display: inline-block; width: 10px; height: 10px; border-radius: 3px; margin-right: 4px; vertical-align: middle; }
        .an-kpi-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(210px, 1fr)); gap: 12px; margin-bottom: 14px; }
        .an-kpi { background: var(--card-background-color, #1e1e1e); border: 1px solid var(--divider-color, #2f3542); border-radius: 12px; padding: 14px 16px; position: relative; overflow: hidden; }
        .an-kpi-bar { position: absolute; top: 0; left: 0; right: 0; height: 3px; }
        .an-kpi-lbl { font-size: 11.5px; opacity: .72; text-transform: uppercase; letter-spacing: .4px; }
        .an-kpi-val { font-size: 24px; font-weight: 800; margin: 4px 0 2px; line-height: 1.15; }
        .an-kpi-sub { font-size: 12px; opacity: .78; }
        .an-legend { display: flex; flex-wrap: wrap; gap: 6px; margin-top: 8px; }
        .an-leg-btn { display: inline-flex; align-items: center; gap: 6px; padding: 4px 9px; border-radius: 999px; font-size: 11.5px; cursor: pointer; border: 1px solid var(--divider-color, #334155); background: rgba(148,163,184,0.08); color: inherit; transition: opacity .15s; }
        .an-leg-btn.off { opacity: .38; text-decoration: line-through; }
        .an-svg-wrap { width: 100%; overflow-x: auto; }
        .an-svg-wrap svg { width: 100%; height: auto; display: block; }
        .db-stat-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(150px, 1fr)); gap: 10px; margin: 10px 0 14px; }
        .db-stat-box { background: rgba(148,163,184,0.07); border: 1px solid var(--divider-color, #334155); border-radius: 10px; padding: 10px 12px; }
        .db-stat-box .k { font-size: 11px; opacity: .72; }
        .db-stat-box .v { font-size: 15px; font-weight: 700; margin-top: 2px; }
        .sched-subtabs { display: flex; gap: 8px; flex-wrap: wrap; margin-bottom: 12px; }
        .sched-subtab { padding: 8px 14px; border-radius: 9px; font-weight: 700; font-size: 13px; cursor: pointer; border: 1px solid var(--divider-color, #334155); background: rgba(148,163,184,0.08); color: inherit; }
        .sched-subtab.active { background: var(--primary-color, #03a9f4); border-color: var(--primary-color, #03a9f4); color: #fff; }
        .master-dev-chips { display: flex; flex-wrap: wrap; gap: 6px; margin-bottom: 10px; }
        .master-dev-chip { font-size: 11.5px; padding: 3px 9px; border-radius: 999px; border: 1px solid rgba(74,222,128,0.45); background: rgba(74,222,128,0.12); color: #86efac; }
        .master-dev-chip.custom { border-color: rgba(148,163,184,0.35); background: rgba(148,163,184,0.1); color: #94a3b8; }
        .hour-cell { transition: border-color .12s, box-shadow .12s, background .12s; }
        .hour-cell.selectable .hour-hdr { cursor: pointer; user-select: none; }
        .hour-cell.selected { border-color: #38bdf8 !important; box-shadow: 0 0 0 2px rgba(56,189,248,0.45); background: rgba(56,189,248,0.14) !important; }
        .hour-cell.readonly-master { opacity: .62; }

        .drawer-bg {
          position: fixed; inset: 0; z-index: 140; background: rgba(0,0,0,0.48);
          display: flex; justify-content: flex-end;
        }
        .drawer-panel {
          width: min(440px, 95vw); height: 100%; overflow-y: auto;
          background: var(--card-background-color, #1e1e1e);
          border-left: 1px solid var(--divider-color, #333);
          padding: 18px 20px; box-shadow: -8px 0 32px rgba(0,0,0,0.5);
          display: flex; flex-direction: column; gap: 12px;
        }

        .cfg-v2-toolbar {
          display: flex; align-items: center; gap: 10px; flex-wrap: wrap;
          margin-bottom: 14px; padding: 12px 14px; border-radius: 12px;
          background: var(--card-background-color, #1c1c1c);
          border: 1px solid var(--divider-color, #333);
        }
        .cfg-v2-search { flex: 1; min-width: 220px; padding: 8px 12px; font-size: 13.5px; }
        .cfg-v2-layout { display: grid; grid-template-columns: 230px 1fr; gap: 14px; align-items: start; }
        @media (max-width: 820px) { .cfg-v2-layout { grid-template-columns: 1fr; } }
        .cfg-v2-nav {
          display: flex; flex-direction: column; gap: 6px;
          background: var(--card-background-color, #1c1c1c);
          border: 1px solid var(--divider-color, #333);
          border-radius: 12px; padding: 10px; position: sticky; top: 12px;
        }
        .cfg-v2-nav-btn {
          display: flex; align-items: center; justify-content: space-between; gap: 8px;
          width: 100%; text-align: left; padding: 9px 12px; border-radius: 8px;
          border: 1px solid transparent; background: transparent;
          color: var(--primary-text-color, #eee); cursor: pointer; font-size: 13px; font-weight: 600;
        }
        .cfg-v2-nav-btn:hover { background: rgba(127,127,127,0.12); }
        .cfg-v2-nav-btn.active { background: rgba(3,169,244,0.18); border-color: rgba(3,169,244,0.5); color: var(--primary-color, #4fc3f7); }
        .cfg-mod-dot {
          display: inline-block; width: 7px; height: 7px; border-radius: 50%;
          background: #ff9800; margin-left: 5px; vertical-align: middle;
        }
        .cfg-eng-box {
          margin-top: 14px; border: 1px dashed var(--divider-color, #444);
          border-radius: 10px; padding: 10px 12px; background: rgba(127,127,127,0.04);
        }
        .cfg-eng-btn {
          width: 100%; display: flex; justify-content: space-between; align-items: center;
          background: transparent; border: none; color: var(--primary-text-color, #eee);
          font-size: 13px; font-weight: 700; cursor: pointer; padding: 2px 0;
        }
        .cfg-live-box {
          margin-top: 12px; padding: 10px 14px; border-radius: 10px;
          border-left: 3px solid #03a9f4; background: rgba(3,169,244,0.09);
          font-size: 12.5px; line-height: 1.5;
        }
        .preset-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(230px, 1fr)); gap: 10px; margin-top: 10px; }
        .preset-card {
          padding: 12px; border-radius: 10px; border: 1px solid var(--divider-color, #333);
          background: rgba(127,127,127,0.06); display: flex; flex-direction: column; justify-content: space-between; gap: 8px;
        }
      </style>

      <div class="topbar">
        <h1>
          ${(this._narrow || this._hass?.dockedSidebar === "always_hidden") ? `
            <button type="button" class="menu-btn" id="btn-ha-menu" aria-label="${esc(this.t("menu_aria"))}">
              <svg viewBox="0 0 24 24" width="22" height="22" fill="currentColor"><path d="M3,6H21V8H3V6M3,11H21V13H3V11M3,16H21V18H3V16Z"/></svg>
            </button>
          ` : ""}
          <span>${esc(this.t("app_title"))}</span>
          <button class="ver-btn" id="btn-version-info" title="${esc(this.t("release.title"))}">v${esc(ver)}</button>
          ${(() => {
            const aiSt = status?.ai_ml || {};
            const cfgAi = this._data?.config || {};
            const mlOn = aiSt.collector_enabled !== undefined ? Boolean(aiSt.collector_enabled) : Boolean(cfgAi.ml_collector_enabled);
            const linkOn = aiSt.link_enabled !== undefined ? Boolean(aiSt.link_enabled) : Boolean(cfgAi.ai_ml_link_enabled);
            const linkState = aiSt.link_state || (linkOn ? "no_endpoint" : "disabled");
            const pendCnt = Number(aiSt.pending_anomalies_count || 0);
            const linkCls = linkState === "online" ? "badge-indigo" : (linkState === "offline" ? "badge-warn" : "badge-muted");
            const linkSuffix = linkState === "online" ? "" : (linkState === "offline" ? ` · ${this.t("ai_ml.state_offline_short")}` : ` · ${this.t("ai_ml.state_no_ep_short")}`);
            return `
              <button type="button" class="ai-btn" id="btn-header-ai" title="${esc(this.t("ai_ml.header_btn_title"))}">
                <span class="ai-dot ${pendCnt > 0 ? "alert" : "ok"}"></span>
                <span>🤖 AI${pendCnt > 0 ? ` (${pendCnt})` : ""}</span>
              </button>
              ${mlOn ? `<button type="button" class="badge badge-teal" id="btn-header-ml-badge" style="cursor:pointer;border:1px solid rgba(45,212,191,0.45)" title="${esc(this.t("ai_ml.badge_ml_title"))}">🧠 ${esc(this.t("ai_ml.badge_ml_short"))}</button>` : ""}
              ${linkOn ? `<button type="button" class="badge ${linkCls}" id="btn-header-ailink-badge" style="cursor:pointer;border:1px solid rgba(255,255,255,0.35)" title="${esc(this.t("ai_ml.badge_link_title"))}">🔗 ${esc(this.t("ai_ml.badge_link_short"))}${esc(linkSuffix)}</button>` : ""}
            `;
          })()}
          ${(this._data?.config?.dc_inverter_beta_enabled || status?.dc_inverter_beta?.enabled) ? `<button type="button" class="badge badge-purple" id="btn-header-beta-badge" style="cursor:pointer;border:1px solid rgba(168,85,247,0.45)" title="${esc(this.t("help.beta_badge_title"))}">🧪 ${esc(this.t("help.beta_badge_short"))}</button>` : ""}
          <span class="badge">${esc(modeLabel)}</span>
          ${status.cooling_mode_active ? `<span class="badge badge-info">❄ ${esc(this.t("live.cooling_mode_badge"))}</span>` : ""}
          ${status.dry_run ? `<span class="badge badge-warn">${esc(this.t("live.dry_run_badge"))}</span>` : ""}
          ${learningActive ? `<span class="badge badge-purple">● REC</span>` : ""}
        </h1>
        <div class="row">
          <button class="btn ${status.automation_enabled ? "btn-ok" : "btn-danger"}" id="btn-toggle-auto">
            ${esc(this.t("buttons.automation", { state: status.automation_enabled ? this.t("on") : this.t("off") }))}
          </button>
          ${status.automation_enabled ? `
            <select id="sel-top-control-mode" style="background:rgba(0,0,0,0.22);color:#fff;border-color:rgba(255,255,255,0.35);font-weight:600">
              <option value="automatic" ${status.control_mode === "automatic" ? "selected" : ""}>${esc(this.t("buttons.mode_auto"))}</option>
              <option value="comfort" ${status.control_mode === "comfort" ? "selected" : ""}>${esc(this.t("buttons.mode_comfort"))}</option>
              <option value="cooling" ${status.control_mode === "cooling" ? "selected" : ""}>❄ ${esc(this.t("buttons.mode_cooling"))}</option>
            </select>
            <button class="btn ${status.boost_active ? "btn-warn" : "btn-primary"}" id="btn-boost">
              ${esc(status.boost_active
                ? this.t("buttons.boost_cancel", { min: status.boost_remaining_min })
                : (isCoolBoostNow
                    ? this.t("buttons.boost_start_cool", { delta: boostCoolDelta })
                    : this.t("buttons.boost_start", { delta: boostDelta })))}
            </button>
          ` : ""}
          <button class="btn ${status.auto_away_enabled ? "btn-primary" : ""}" id="btn-toggle-away">
            ${esc(this.t("buttons.auto_away", { state: status.auto_away_enabled ? this.t("on") : this.t("off") }))}
          </button>
          ${status.away_active ? `<button class="btn btn-danger" id="btn-clear-away">${esc(this.t("buttons.clear_away_today"))}</button>` : ""}
          ${(status.manual_override_count || 0) > 0 ? `<button class="btn btn-danger" id="btn-clear-all-ov">${esc(this.t("buttons.clear_all_overrides"))} (${status.manual_override_count})</button>` : ""}
          <button class="btn" id="btn-refresh">${esc(this.t("buttons.refresh"))}</button>
        </div>
      </div>

      <div class="tabs">
        <button class="tab ${this._tab === "live" ? "active" : ""}" data-tab="live">${esc(this.t("tabs.live"))}</button>
        <button class="tab ${this._tab === "schedule" ? "active" : ""}" data-tab="schedule">${esc(this.t("tabs.schedule"))}</button>
        <button class="tab ${this._tab === "special" ? "active" : ""}" data-tab="special">${esc(this.t("tabs.special"))}</button>
        <button class="tab ${this._tab === "templates" ? "active" : ""}" data-tab="templates">${esc(this.t("tabs.templates"))}</button>
        <button class="tab ${this._tab === "learning" ? "active" : ""}" data-tab="learning">${esc(this.t("tabs.learning"))}${learningActive ? " ●" : ""}</button>
        <button class="tab ${this._tab === "devices" ? "active" : ""}" data-tab="devices">${esc(this.t("tabs.devices"))}${(sched && this._collectConfigWarnings(sched).length) ? ` <span class="badge badge-warn" style="margin-left:4px;padding:1px 6px;font-size:11px">⚠ ${this._collectConfigWarnings(sched).length}</span>` : ""}</button>
        <button class="tab ${this._tab === "settings" ? "active" : ""}" data-tab="settings">${esc(this.t("tabs.settings"))}</button>
        <button class="tab ${this._tab === "help" ? "active" : ""}" data-tab="help">${esc(this.t("tabs.help"))}</button>
        <button class="tab ${this._tab === "analytics" ? "active" : ""}" data-tab="analytics">📊 ${esc(this.t("tabs.analytics"))}</button>
      </div>

      <div class="container">
        ${!sched ? `<div class="card">${esc(this.t("loading_data"))}</div>` : ""}
        ${sched && this._tab === "live" ? this._renderLive(status) : ""}
        ${sched && this._tab === "schedule" ? this._renderSchedule(sched) : ""}
        ${sched && this._tab === "special" ? this._renderSpecial(sched) : ""}
        ${sched && this._tab === "templates" ? this._renderTemplates(sched) : ""}
        ${sched && this._tab === "learning" ? this._renderLearning(status, sched) : ""}
        ${sched && this._tab === "devices" ? this._renderDevices(sched) : ""}
        ${this._configDraft && this._tab === "settings" ? this._renderSettings(this._configDraft) : ""}
        ${sched && this._tab === "help" ? this._renderHelp(status) : ""}
        ${sched && this._tab === "analytics" ? this._renderAnalytics(status) : ""}

        <div class="save-bar" id="save-bar-schedule" style="display:${(this._dirty && this._tab !== "settings") ? "flex" : "none"}">
          <span>${esc(this.t("save_bar.unsaved"))}</span>
          <div class="row">
            <button class="btn" id="btn-discard">${esc(this.t("buttons.discard"))}</button>
            <button class="btn btn-ok" id="btn-save" ${this._saving ? "disabled" : ""}>
              ${esc(this._saving ? this.t("buttons.saving") : this.t("buttons.save_apply"))}
            </button>
          </div>
        </div>

        <div class="save-bar" id="save-bar-config" style="display:${(this._configDirty && (this._tab === "settings" || this._tab === "help")) ? "flex" : "none"}">
          <span>${esc(this.t("settings.unsaved_settings"))}</span>
          <div class="row">
            <button class="btn" id="btn-discard-config">${esc(this.t("buttons.discard"))}</button>
            <button class="btn btn-ok" id="btn-save-config" ${this._savingConfig ? "disabled" : ""}>
              ${esc(this._savingConfig ? this.t("buttons.saving") : this.t("buttons.save_settings"))}
            </button>
          </div>
        </div>
      </div>

      ${this._showPauseModal ? this._renderPauseModal(status) : ""}
      ${this._showReleaseModal ? this._renderReleaseModal() : ""}
      ${this._showAiModal ? this._renderAiModal(status) : ""}
      ${this._showRestoreModal ? this._renderRestoreModal() : ""}
      ${this._scadaDrawer ? this._renderScadaDrawer(status) : ""}
      <div class="scada-tooltip" id="scada-tooltip"></div>
      <div class="toast" id="toast-box" style="display:${this._toast ? "block" : "none"}">${esc(this._toast)}</div>
    `;

    this._bindEvents();
  }

  _haEntityExists(entityId) {
    if (!entityId) return true;
    return Boolean(this._hass && this._hass.states && this._hass.states[entityId]);
  }

  _entityLabelFromBackup(entityId, labels) {
    const saved = labels && labels[entityId];
    const live = this._hass?.states?.[entityId]?.attributes?.friendly_name;
    const name = live || saved || "";
    return name && name !== entityId ? `${name} (${entityId})` : entityId;
  }

  _bytesToBase64(bytes) {
    let bin = "";
    const chunk = 0x8000;
    for (let i = 0; i < bytes.length; i += chunk) {
      bin += String.fromCharCode.apply(null, bytes.subarray(i, i + chunk));
    }
    return window.btoa(bin);
  }

  _base64ToBytes(b64) {
    const bin = window.atob(b64);
    const out = new Uint8Array(bin.length);
    for (let i = 0; i < bin.length; i++) out[i] = bin.charCodeAt(i);
    return out;
  }

  _fmtBytes(bytes) {
    const n = Number(bytes || 0);
    if (n < 1024) return `${n} B`;
    if (n < 1024 * 1024) return `${(n / 1024).toFixed(1)} KB`;
    return `${(n / (1024 * 1024)).toFixed(2)} MB`;
  }

  _fmtEpochDate(ts) {
    if (!ts) return "—";
    try {
      const d = new Date(Number(ts) * 1000);
      return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")} ${String(d.getHours()).padStart(2, "0")}:${String(d.getMinutes()).padStart(2, "0")}`;
    } catch (_e) {
      return "—";
    }
  }

  async _loadAnalytics(force = false) {
    if (!this._hass) return;
    if (this._analyticsLoading && !force) return;
    this._analyticsLoading = true;
    this._analyticsError = "";
    this._render();
    try {
      const entryId = this._panel?.config?.entry_id;
      const res = await this._hass.callWS({
        type: "hybrid_heating/analytics_query",
        range: this._analyticsRange || "24h",
        ...(entryId ? { entry_id: entryId } : {}),
      });
      this._analyticsData = res || null;
      if (res?.stats) this._analyticsDbStats = res.stats;
    } catch (err) {
      this._analyticsError = err?.message || String(err);
    } finally {
      this._analyticsLoading = false;
      this._render();
    }
  }

  async _loadAnalyticsStats() {
    if (!this._hass) return;
    this._analyticsDbBusy = "stats";
    this._render();
    try {
      const entryId = this._panel?.config?.entry_id;
      const res = await this._hass.callWS({
        type: "hybrid_heating/analytics_maintenance",
        action: "stats",
        ...(entryId ? { entry_id: entryId } : {}),
      });
      if (res?.stats) this._analyticsDbStats = res.stats;
    } catch (err) {
      this._showToast(this.t("db_maint.err_action", { err: err?.message || String(err) }));
    } finally {
      this._analyticsDbBusy = "";
      this._render();
    }
  }

  async _runAnalyticsMaint(action, extra = {}) {
    if (!this._hass) return;
    this._analyticsDbBusy = action;
    this._render();
    try {
      const entryId = this._panel?.config?.entry_id;
      const res = await this._hass.callWS({
        type: "hybrid_heating/analytics_maintenance",
        action,
        ...extra,
        ...(entryId ? { entry_id: entryId } : {}),
      });
      if (res?.stats) this._analyticsDbStats = res.stats;
      if (action === "purge") {
        this._showToast(this.t("db_maint.toast_purged", {
          days: res?.older_than_days ?? extra.older_than_days ?? 90,
          hourly: res?.deleted_hourly ?? 0,
          events: res?.deleted_events ?? 0,
        }));
      } else if (action === "vacuum") {
        this._showToast(this.t("db_maint.toast_vacuumed", {
          before: this._fmtBytes(res?.before_bytes || 0),
          after: this._fmtBytes(res?.after_bytes || 0),
        }));
      } else if (action === "integrity_check") {
        this._showToast(res?.ok
          ? this.t("db_maint.toast_integrity_ok")
          : this.t("db_maint.toast_integrity_fail", { msg: res?.message || "error" }));
      } else if (action === "reset") {
        this._analyticsData = null;
        this._showToast(this.t("db_maint.toast_reset"));
      }
      if (this._analyticsData) {
        this._analyticsData = { ...this._analyticsData, stats: res?.stats || this._analyticsData.stats };
      }
    } catch (err) {
      this._showToast(this.t("db_maint.err_action", { err: err?.message || String(err) }));
    } finally {
      this._analyticsDbBusy = "";
      this._render();
    }
  }

  async _exportFullBackup(format = "zip") {
    if (!this._hass) return;
    try {
      const entryId = this._panel?.config?.entry_id;
      const isZip = format === "zip";
      const res = await this._hass.callWS({
        type: "hybrid_heating/export_backup",
        format: isZip ? "zip" : "json",
        include_analytics: isZip ? Boolean(this._backupIncludeAnalytics) : false,
        ...(entryId ? { entry_id: entryId } : {}),
      });
      let blob;
      let fileName;
      if (isZip && res?.zip_base64) {
        const bytes = this._base64ToBytes(res.zip_base64);
        blob = new Blob([bytes], { type: "application/zip" });
        fileName = res.filename || `hybrid-heating-backup-v${this._versionTag()}-${new Date().toISOString().slice(0, 10)}.zip`;
      } else {
        const backup = res?.backup;
        if (!backup) throw new Error("Empty backup payload");
        const today = new Date().toISOString().slice(0, 10);
        fileName = `hybrid-heating-full-backup-v${this._versionTag()}-${today}.json`;
        blob = new Blob([JSON.stringify(backup, null, 2)], { type: "application/json;charset=utf-8" });
      }
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = fileName;
      a.click();
      window.setTimeout(() => URL.revokeObjectURL(url), 1000);
      this._showToast(this.t("backup.toast_exported", { file: fileName }));
    } catch (err) {
      this._showToast(this.t("backup.err_invalid_file", { err: err?.message || String(err) }));
    }
  }

  async _openFullBackupFile(file) {
    if (!file) return;
    try {
      const buf = await file.arrayBuffer();
      const bytes = new Uint8Array(buf);
      const isZip = file.name.toLowerCase().endsWith(".zip") || (bytes.length >= 2 && bytes[0] === 0x50 && bytes[1] === 0x4b);
      let parsed = null;
      let hasAnalyticsDb = false;
      let analyticsInfo = null;
      let analyticsZipBase64 = null;

      if (isZip) {
        const entryId = this._panel?.config?.entry_id;
        const b64 = this._bytesToBase64(bytes);
        const inspected = await this._hass.callWS({
          type: "hybrid_heating/inspect_backup_zip",
          zip_base64: b64,
          ...(entryId ? { entry_id: entryId } : {}),
        });
        parsed = inspected?.backup;
        hasAnalyticsDb = Boolean(inspected?.has_analytics);
        analyticsInfo = inspected?.analytics_info || null;
        if (hasAnalyticsDb) analyticsZipBase64 = b64;
      } else {
        const text = new TextDecoder("utf-8").decode(bytes);
        parsed = JSON.parse(text);
      }
      if (!parsed || typeof parsed !== "object") throw new Error("Not a JSON object");

      const hasConfig = Boolean(parsed.config && typeof parsed.config === "object");
      const schedObj = (parsed.schedule && typeof parsed.schedule === "object")
        ? parsed.schedule
        : ((parsed.profiles && typeof parsed.profiles === "object") || (parsed.devices && typeof parsed.devices === "object") ? parsed : null);
      const hasSchedule = Boolean(schedObj);
      const hasRuntime = Boolean(parsed.runtime && typeof parsed.runtime === "object");
      if (!hasConfig && !hasSchedule) {
        throw new Error("Missing config and schedule sections");
      }

      const labels = (parsed.entity_labels && typeof parsed.entity_labels === "object") ? parsed.entity_labels : {};

      const backupDevices = [];
      const seenDev = new Set();
      const addDev = (eid, dtype) => {
        const s = String(eid || "").trim();
        if (!s || seenDev.has(s)) return;
        seenDev.add(s);
        backupDevices.push({ entity_id: s, type: dtype || "device" });
      };
      if (hasConfig) {
        (parsed.config.fancoil_climates || []).forEach((e) => addDev(e, "fancoil"));
        (parsed.config.ac_climates || []).forEach((e) => addDev(e, "ac"));
      }
      if (hasSchedule) {
        const profs = (schedObj.profiles && typeof schedObj.profiles === "object")
          ? schedObj.profiles
          : { winter: schedObj };
        Object.values(profs).forEach((prof) => {
          if (!prof || typeof prof !== "object" || !prof.devices) return;
          Object.entries(prof.devices).forEach(([eid, dcfg]) => addDev(eid, dcfg?.type || "device"));
        });
      }

      const curCfg = this._data?.config || {};
      const activeTargetSet = new Set([
        ...(curCfg.fancoil_climates || []),
        ...(curCfg.ac_climates || []),
      ]);

      const deviceMapping = {};
      backupDevices.forEach((d) => {
        if (activeTargetSet.has(d.entity_id) || this._haEntityExists(d.entity_id)) {
          deviceMapping[d.entity_id] = d.entity_id;
        } else {
          deviceMapping[d.entity_id] = "";
        }
      });

      const singleSysKeys = [
        "buffer_temp_sensor", "flow_temp_sensor", "return_temp_sensor", "indoor_temp_sensor", "indoor_humidity_sensor",
        "outdoor_temp_sensor", "pump_switch", "pv_power_sensor", "load_power_sensor",
        "battery_soc_sensor", "battery_power_sensor", "presence_entity", "solar_thermal_flow_sensor", "solar_thermal_return_sensor",
        "solar_thermal_pump_switch", "solar_thermal_buffer_sensor", "a2w_climate", "a2w_switch",
        "a2w_flow_sensor", "a2w_return_sensor", "a2w_power_sensor", "a2w_buffer_sensor",
        "gas_boiler_climate", "gas_boiler_switch", "gas_flow_sensor", "gas_return_sensor", "gas_buffer_sensor",
      ];
      let missingSysCount = 0;
      const entityMapping = {};
      if (hasConfig) {
        singleSysKeys.forEach((k) => {
          const val = parsed.config[k];
          if (val && !this._haEntityExists(val)) {
            missingSysCount += 1;
            entityMapping[val] = "__keep__";
          }
        });
        (parsed.config.legacy_automations || []).forEach((aid) => {
          if (aid && !this._haEntityExists(aid)) {
            missingSysCount += 1;
            entityMapping[aid] = "";
          }
        });
        [...(parsed.config.fancoil_climates || []), ...(parsed.config.ac_climates || [])].forEach((cid) => {
          if (cid && !this._haEntityExists(cid)) missingSysCount += 1;
        });
      }

      const roomsCount = Array.isArray(schedObj?.rooms) ? schedObj.rooms.length : 0;
      const circuitsCount = Array.isArray(schedObj?.heating_circuits) ? schedObj.heating_circuits.length : 0;
      const wProf = schedObj?.profiles?.winter || schedObj || {};
      const templatesCount = Object.keys(wProf.templates || {}).length;
      const specialsCount = Array.isArray(wProf.special_days) ? wProf.special_days.length : 0;
      const paramCount = hasConfig ? Object.keys(parsed.config).length : 0;

      this._restoreState = {
        fileName: file.name,
        backup: parsed,
        schedObj,
        labels,
        hasConfig,
        hasSchedule,
        hasRuntime,
        isLegacy: !hasConfig && hasSchedule,
        backupDevices,
        missingSysCount,
        counts: {
          params: paramCount,
          devices: backupDevices.length,
          rooms: roomsCount,
          circuits: circuitsCount,
          templates: templatesCount,
          specials: specialsCount,
        },
        hasAnalyticsDb,
        analyticsInfo,
        analyticsZipBase64,
        options: {
          restore_parameters: hasConfig,
          restore_subsystems: hasConfig,
          restore_system_entities: hasConfig && missingSysCount === 0,
          restore_schedules: hasSchedule,
          restore_device_settings: hasSchedule,
          restore_rooms_circuits: hasSchedule && (roomsCount > 0 || circuitsCount > 0),
          restore_runtime_tuning: hasRuntime,
          restore_analytics_db: hasAnalyticsDb,
        },
        deviceMapping,
        entityMapping,
      };
      this._showRestoreModal = true;
      this._render();
    } catch (err) {
      this._showToast(this.t("backup.err_invalid_file", { err: err?.message || String(err) }));
    }
  }

  _collectMissingAuxEntities(rs) {
    const items = [];
    const seen = new Set();
    const addMissing = (oldId, label, pickerKey, allowKeep) => {
      const s = String(oldId || "").trim();
      if (!s || this._haEntityExists(s) || seen.has(s)) return;
      seen.add(s);
      if (!(s in rs.entityMapping)) {
        rs.entityMapping[s] = allowKeep ? "__keep__" : "";
      }
      items.push({ oldId: s, label, pickerKey, allowKeep });
    };

    const opts = rs.options;
    if (opts.restore_system_entities && rs.hasConfig) {
      const cfg = rs.backup.config || {};
      const fieldPickers = [
        ["buffer_temp_sensor", "available_temp_sensors"],
        ["flow_temp_sensor", "available_temp_sensors"],
        ["return_temp_sensor", "available_temp_sensors"],
        ["indoor_temp_sensor", "available_temp_sensors"],
        ["indoor_humidity_sensor", "available_humidity_sensors"],
        ["outdoor_temp_sensor", "available_outdoor_entities"],
        ["pump_switch", "available_switch_entities"],
        ["pv_power_sensor", "available_power_sensors"],
        ["load_power_sensor", "available_power_sensors"],
        ["battery_soc_sensor", "available_battery_sensors"],
        ["battery_power_sensor", "available_power_sensors"],
        ["presence_entity", "available_presence_entities"],
        ["solar_thermal_flow_sensor", "available_temp_sensors"],
        ["solar_thermal_return_sensor", "available_temp_sensors"],
        ["solar_thermal_pump_switch", "available_switch_entities"],
        ["solar_thermal_buffer_sensor", "available_temp_sensors"],
        ["a2w_climate", "available_climate_entities"],
        ["a2w_switch", "available_switch_entities"],
        ["a2w_flow_sensor", "available_temp_sensors"],
        ["a2w_return_sensor", "available_temp_sensors"],
        ["a2w_power_sensor", "available_power_sensors"],
        ["a2w_buffer_sensor", "available_temp_sensors"],
        ["gas_boiler_climate", "available_climate_entities"],
        ["gas_boiler_switch", "available_switch_entities"],
        ["gas_flow_sensor", "available_temp_sensors"],
        ["gas_return_sensor", "available_temp_sensors"],
        ["gas_buffer_sensor", "available_temp_sensors"],
      ];
      fieldPickers.forEach(([k, pk]) => {
        if (cfg[k]) addMissing(cfg[k], this.t(`settings.${k}`), pk, true);
      });
      (cfg.legacy_automations || []).forEach((aid) => {
        addMissing(aid, this.t("backup.field_legacy_auto"), "available_automations", false);
      });
    }

    if (opts.restore_device_settings && rs.schedObj) {
      const profs = (rs.schedObj.profiles && typeof rs.schedObj.profiles === "object")
        ? rs.schedObj.profiles
        : { winter: rs.schedObj };
      Object.values(profs).forEach((prof) => {
        Object.entries(prof?.devices || {}).forEach(([devId, dcfg]) => {
          if (!dcfg || typeof dcfg !== "object") return;
          const dName = rs.labels[devId] || devId;
          if (dcfg.room_temp_sensor) {
            addMissing(dcfg.room_temp_sensor, this.t("backup.field_room_temp", { name: dName }), "available_temp_sensors", false);
          }
          if (dcfg.isolation_valve) {
            addMissing(dcfg.isolation_valve, this.t("backup.field_iso_valve", { name: dName }), "available_circuit_control_entities", false);
          }
          (dcfg.window_sensors || []).forEach((ws) => {
            addMissing(ws, this.t("backup.field_window", { name: dName }), "available_window_sensors", false);
          });
          (dcfg.mirror_thermostats || []).forEach((mt) => {
            addMissing(mt, this.t("backup.field_mirror", { name: dName }), "available_climate_entities", false);
          });
        });
      });
    }

    if (opts.restore_rooms_circuits && rs.schedObj) {
      (rs.schedObj.rooms || []).forEach((rm) => {
        const rName = rm.name || rm.id || "Room";
        if (rm.room_temp_sensor) {
          addMissing(rm.room_temp_sensor, this.t("backup.field_room_temp", { name: rName }), "available_temp_sensors", false);
        }
        if (rm.room_humidity_sensor) {
          addMissing(rm.room_humidity_sensor, this.t("backup.field_room_hum", { name: rName }), "available_humidity_sensors", false);
        }
        [...(rm.hybrid_mirror_thermostats || []), ...(rm.wall_thermostats || [])].forEach((mt) => {
          addMissing(mt, this.t("backup.field_mirror", { name: rName }), "available_climate_entities", false);
        });
      });
      (rs.schedObj.heating_circuits || []).forEach((circ) => {
        const cName = circ.name || circ.id || "Circuit";
        if (circ.control_entity) {
          addMissing(circ.control_entity, this.t("backup.field_circuit_ctrl", { name: cName }), "available_circuit_control_entities", false);
        }
        if (circ.flow_temp_sensor) {
          addMissing(circ.flow_temp_sensor, this.t("backup.field_circuit_flow", { name: cName }), "available_temp_sensors", false);
        }
        if (circ.return_temp_sensor) {
          addMissing(circ.return_temp_sensor, this.t("backup.field_circuit_ret", { name: cName }), "available_temp_sensors", false);
        }
      });
    }

    return items;
  }

  async _applyFullRestore() {
    const rs = this._restoreState;
    if (!this._hass || !rs) return;
    const anySelected = Object.values(rs.options).some(Boolean);
    if (!anySelected) {
      this._showToast(this.t("backup.err_no_section"));
      return;
    }

    this._restoringBackup = true;
    this._render();
    try {
      const entryId = this._panel?.config?.entry_id;
      const res = await this._hass.callWS({
        type: "hybrid_heating/restore_backup",
        ...(entryId ? { entry_id: entryId } : {}),
        backup: rs.backup,
        options: rs.options,
        device_mapping: rs.deviceMapping,
        entity_mapping: rs.entityMapping,
        ...(rs.options.restore_analytics_db && rs.analyticsZipBase64 ? { analytics_zip_base64: rs.analyticsZipBase64 } : {}),
      });
      this._showRestoreModal = false;
      this._restoreState = null;
      this._configDirty = false;
      this._dirty = false;
      const sectionsCnt = (res?.restored_sections || []).length;
      const remappedCnt = (res?.remapped_devices || 0) + (res?.remapped_entities || 0);
      this._showToast(this.t("backup.toast_restored", { sections: sectionsCnt, remapped: remappedCnt }));
      const delayMs = res?.reloaded ? 1400 : 300;
      window.setTimeout(() => this._loadState(true, true), delayMs);
    } catch (err) {
      this._showToast(this.t("backup.err_invalid_file", { err: err?.message || String(err) }));
    } finally {
      this._restoringBackup = false;
      this._render();
    }
  }

  _renderRestoreModal() {
    const rs = this._restoreState;
    if (!rs) return "";
    const opts = rs.options;
    const curCfg = this._data?.config || {};
    const activeFcs = curCfg.fancoil_climates || [];
    const activeAcs = curCfg.ac_climates || [];
    const activeAll = [...activeFcs, ...activeAcs];
    const activeSet = new Set(activeAll);
    const allClimates = this._data?.available_climate_entities || [];

    const needDeviceMapping = rs.backupDevices.length > 0 && (
      opts.restore_schedules || opts.restore_device_settings || opts.restore_rooms_circuits ||
      opts.restore_runtime_tuning || opts.restore_system_entities
    );
    const isDevicePresent = (eid) => opts.restore_system_entities
      ? this._haEntityExists(eid)
      : activeSet.has(eid);
    const missingDevCount = rs.backupDevices.filter((d) => !isDevicePresent(d.entity_id)).length;

    const missingAuxItems = this._collectMissingAuxEntities(rs);
    const ecoInfo = rs.backup?.runtime?.pump_eco || {};
    const expDate = rs.backup?.exported_at ? String(rs.backup.exported_at).replace("T", " ").slice(0, 19) : "—";
    const anyChecked = Object.values(opts).some(Boolean);

    const optRow = (key, enabled, title, hint, extraWarn = "") => `
      <label class="restore-opt ${enabled ? "" : "disabled"}">
        <input type="checkbox" data-restore-opt="${key}" ${opts[key] && enabled ? "checked" : ""} ${enabled ? "" : "disabled"}>
        <div>
          <div class="restore-opt-title">${esc(title)}</div>
          <div class="restore-opt-hint">${esc(hint)}</div>
          ${extraWarn ? `<div class="restore-warn">${esc(extraWarn)}</div>` : ""}
        </div>
      </label>
    `;

    return `
      <div class="modal-backdrop" id="restore-modal-bg">
        <div class="modal modal-wide">
          <h2 style="margin-top:0">${esc(this.t("backup.modal_title"))}</h2>
          <div class="stat" style="margin-bottom:12px">
            <div style="font-weight:700;font-size:13px">${esc(this.t("backup.meta_summary", {
              file: rs.fileName,
              ver: rs.backup?.app_version || "?",
              date: expDate,
            }))}</div>
            <div style="font-size:12px;opacity:.82;margin-top:4px">${esc(this.t("backup.meta_counts", rs.counts))}</div>
            ${rs.isLegacy ? `<div class="restore-warn" style="margin-top:6px">${esc(this.t("backup.legacy_notice"))}</div>` : ""}
          </div>

          <h3 style="margin:12px 0 8px 0">${esc(this.t("backup.step_sections"))}</h3>
          ${optRow("restore_parameters", rs.hasConfig, this.t("backup.opt_parameters"), this.t("backup.opt_parameters_hint"))}
          ${optRow("restore_subsystems", rs.hasConfig, this.t("backup.opt_subsystems"), this.t("backup.opt_subsystems_hint"))}
          ${optRow(
            "restore_system_entities",
            rs.hasConfig,
            this.t("backup.opt_system_entities"),
            this.t("backup.opt_system_entities_hint"),
            rs.missingSysCount > 0 ? this.t("backup.opt_system_entities_missing", { count: rs.missingSysCount }) : ""
          )}
          ${optRow("restore_schedules", rs.hasSchedule, this.t("backup.opt_schedules"), this.t("backup.opt_schedules_hint"))}
          ${optRow("restore_device_settings", rs.hasSchedule, this.t("backup.opt_device_settings"), this.t("backup.opt_device_settings_hint"))}
          ${optRow("restore_rooms_circuits", rs.hasSchedule && (rs.counts.rooms > 0 || rs.counts.circuits > 0), this.t("backup.opt_rooms_circuits"), this.t("backup.opt_rooms_circuits_hint"))}
          ${optRow(
            "restore_runtime_tuning",
            rs.hasRuntime,
            this.t("backup.opt_runtime_tuning"),
            this.t("backup.opt_runtime_tuning_hint", {
              samples: ecoInfo.learned_samples ?? 0,
              k: ecoInfo.k_factor ?? "—",
            })
          )}
          ${optRow(
            "restore_analytics_db",
            Boolean(rs.hasAnalyticsDb),
            this.t("backup.opt_analytics_db"),
            rs.hasAnalyticsDb
              ? this.t("backup.opt_analytics_db_hint", {
                  size: this._fmtBytes(rs.analyticsInfo?.size_bytes || 0),
                  hourly: rs.analyticsInfo?.hourly_rows ?? 0,
                  events: rs.analyticsInfo?.event_rows ?? 0,
                })
              : this.t("backup.opt_analytics_db_none")
          )}

          ${needDeviceMapping ? `
            <h3 style="margin:16px 0 6px 0">${esc(this.t("backup.step_devices"))}</h3>
            <p style="font-size:12.5px;opacity:.82;margin:0 0 8px 0">${esc(this.t("backup.step_devices_hint"))}</p>
            <div style="font-size:12.5px;font-weight:600;margin-bottom:6px;color:${missingDevCount > 0 ? "#ffb74d" : "#81c784"}">
              ${esc(missingDevCount > 0
                ? this.t("backup.devices_some_missing", { total: rs.backupDevices.length, missing: missingDevCount })
                : this.t("backup.devices_all_ok", { total: rs.backupDevices.length }))}
            </div>
            <div style="overflow-x:auto">
              <table class="remap-table">
                <thead>
                  <tr>
                    <th>${esc(this.t("backup.col_backup_dev"))}</th>
                    <th>${esc(this.t("backup.col_status"))}</th>
                    <th>${esc(this.t("backup.col_target_dev"))}</th>
                  </tr>
                </thead>
                <tbody>
                  ${rs.backupDevices.map((d) => {
                    const present = isDevicePresent(d.entity_id);
                    const curVal = (d.entity_id in rs.deviceMapping) ? rs.deviceMapping[d.entity_id] : (present ? d.entity_id : "");
                    const effectiveVal = (!opts.restore_system_entities && curVal && !activeSet.has(curVal)) ? "" : curVal;
                    if (effectiveVal !== rs.deviceMapping[d.entity_id]) {
                      rs.deviceMapping[d.entity_id] = effectiveVal;
                    }
                    const otherClimates = opts.restore_system_entities
                      ? allClimates.filter((c) => !activeSet.has(c.entity_id))
                      : [];
                    return `
                      <tr class="${present ? "" : "remap-missing-row"}">
                        <td>
                          <div style="font-weight:600">${esc(this._entityLabelFromBackup(d.entity_id, rs.labels))}</div>
                          <span class="badge badge-muted" style="font-size:10.5px;margin-top:2px">${esc(d.type === "ac" ? "AC / Klíma" : "Fancoil / Vizes")}</span>
                        </td>
                        <td>
                          <span class="badge ${present ? "badge-ok" : "badge-warn"}">${esc(this.t(present ? "backup.status_ok" : "backup.status_missing"))}</span>
                        </td>
                        <td>
                          <select data-restore-dev-map="${esc(d.entity_id)}">
                            <option value="" ${effectiveVal === "" ? "selected" : ""}>${esc(this.t("backup.opt_skip_device"))}</option>
                            <optgroup label="${esc(this.t("backup.grp_active_devices"))}">
                              ${activeAll.map((tid) => {
                                const fn = this._hass?.states?.[tid]?.attributes?.friendly_name;
                                const lbl = fn && fn !== tid ? `${fn} (${tid})` : tid;
                                return `<option value="${esc(tid)}" ${effectiveVal === tid ? "selected" : ""}>${esc(lbl)}</option>`;
                              }).join("")}
                            </optgroup>
                            ${otherClimates.length ? `
                              <optgroup label="${esc(this.t("backup.grp_all_climates"))}">
                                ${otherClimates.map((c) => `<option value="${esc(c.entity_id)}" ${effectiveVal === c.entity_id ? "selected" : ""}>${esc(c.name)} (${esc(c.entity_id)})</option>`).join("")}
                              </optgroup>
                            ` : ""}
                          </select>
                        </td>
                      </tr>
                    `;
                  }).join("")}
                </tbody>
              </table>
            </div>
          ` : ""}

          ${missingAuxItems.length > 0 ? `
            <h3 style="margin:16px 0 6px 0;color:#ffb74d">${esc(this.t("backup.step_missing_entities", { count: missingAuxItems.length }))}</h3>
            <p style="font-size:12.5px;opacity:.82;margin:0 0 8px 0">${esc(this.t("backup.step_missing_entities_hint"))}</p>
            <div style="overflow-x:auto">
              <table class="remap-table">
                <thead>
                  <tr>
                    <th>${esc(this.t("backup.col_field"))}</th>
                    <th>${esc(this.t("backup.col_old_entity"))}</th>
                    <th>${esc(this.t("backup.col_new_entity"))}</th>
                  </tr>
                </thead>
                <tbody>
                  ${missingAuxItems.map((it) => {
                    const choices = this._data?.[it.pickerKey] || [];
                    const selVal = rs.entityMapping[it.oldId] ?? (it.allowKeep ? "__keep__" : "");
                    return `
                      <tr class="remap-missing-row">
                        <td style="font-weight:600">${esc(it.label)}</td>
                        <td>${esc(this._entityLabelFromBackup(it.oldId, rs.labels))}</td>
                        <td>
                          <select data-restore-ent-map="${esc(it.oldId)}">
                            ${it.allowKeep ? `<option value="__keep__" ${selVal === "__keep__" ? "selected" : ""}>${esc(this.t("backup.opt_keep_current"))}</option>` : ""}
                            <option value="" ${selVal === "" ? "selected" : ""}>${esc(this.t("backup.opt_clear_skip"))}</option>
                            ${choices.map((c) => `<option value="${esc(c.entity_id)}" ${selVal === c.entity_id ? "selected" : ""}>${esc(c.name)} (${esc(c.entity_id)})</option>`).join("")}
                          </select>
                        </td>
                      </tr>
                    `;
                  }).join("")}
                </tbody>
              </table>
            </div>
          ` : (opts.restore_system_entities ? `<p style="font-size:12.5px;color:#81c784;margin:12px 0 0 0">${esc(this.t("backup.all_sys_entities_ok"))}</p>` : "")}

          <div class="row" style="justify-content:flex-end;gap:8px;margin-top:18px">
            <button type="button" class="btn" id="btn-cancel-restore" ${this._restoringBackup ? "disabled" : ""}>${esc(this.t("buttons.cancel"))}</button>
            <button type="button" class="btn btn-ok" id="btn-apply-restore" ${(!anyChecked || this._restoringBackup) ? "disabled" : ""}>
              ${esc(this.t(this._restoringBackup ? "backup.btn_restoring" : "backup.btn_apply_restore"))}
            </button>
          </div>
        </div>
      </div>
    `;
  }

  _renderReleaseModal() {
    const rel = this._data?.release_info || { version: this._versionTag(), entries: [] };
    const isHu = (this._lang || "en").startsWith("hu");
    const entries = rel.entries || [];
    return `
      <div class="modal-backdrop" id="release-modal-bg">
        <div class="modal">
          <h2>${esc(this.t("release.title"))}</h2>
          <p style="margin-top:0"><strong>${esc(this.t("release.running_version", { version: rel.version || this._versionTag() }))}</strong></p>
          ${entries.map((e) => `
            <div class="stat" style="margin-bottom:10px">
              <div style="font-weight:700;margin-bottom:6px">v${esc(e.version)} — ${esc(isHu ? e.title_hu : e.title_en)}</div>
              <ul style="margin:0;padding-left:18px;font-size:13px;line-height:1.45">
                ${(isHu ? (e.changes_hu || []) : (e.changes_en || [])).map((c) => `<li>${esc(c)}</li>`).join("")}
              </ul>
            </div>
          `).join("")}
          <div class="row" style="justify-content:space-between;margin-top:14px">
            ${rel.releases_url ? `<a class="btn btn-primary" style="text-decoration:none" href="${esc(rel.releases_url)}" target="_blank" rel="noopener">${esc(this.t("release.open_github"))}</a>` : "<span></span>"}
            <button class="btn" id="btn-close-release">${esc(this.t("buttons.close"))}</button>
          </div>
        </div>
      </div>
    `;
  }


  async _loadAiStatus() {
    if (!this._hass) return;
    this._aiLoading = true;
    this._aiError = "";
    this._render();
    try {
      const res = await this._hass.callWS({ type: "hybrid_heating/ai_ml_status" });
      this._aiStatusData = res;
    } catch (e) {
      this._aiError = e?.message || String(e);
    } finally {
      this._aiLoading = false;
      this._render();
    }
  }

  async _runAiAction(action, params = {}) {
    if (!this._hass || this._aiActionBusy) return;
    this._aiActionBusy = true;
    this._aiError = "";
    this._render();
    try {
      const res = await this._hass.callWS({
        type: "hybrid_heating/ai_ml_action",
        action,
        ...params,
      });
      this._aiStatusData = { ...(this._aiStatusData || {}), ...res };
      if (res.status && this._data) {
        this._data.status = res.status;
      }
      if (res.config && this._data) {
        this._data.config = { ...this._data.config, ...res.config };
        this._configDraft = { ...this._configDraft, ...res.config };
      }
      this._showToast(this.t("ai_ml.toast_updated"));
    } catch (e) {
      this._aiError = e?.message || String(e);
    } finally {
      this._aiActionBusy = false;
      this._render();
    }
  }

  async _resolveAiReview(reviewId, decision, reasonCode = "", note = "") {
    if (!this._hass || this._aiActionBusy) return;
    this._aiActionBusy = true;
    this._aiError = "";
    this._render();
    try {
      const res = await this._hass.callWS({
        type: "hybrid_heating/ai_ml_resolve",
        review_id: Number(reviewId),
        decision,
        reason_code: reasonCode || undefined,
        note: note || undefined,
      });
      if (res.reviews) {
        this._aiStatusData = { ...(this._aiStatusData || {}), reviews: res.reviews };
        if (this._data?.status?.ai_ml) {
          this._data.status.ai_ml.pending_anomalies_count = res.reviews.pending_count ?? 0;
          this._data.status.ai_ml.resolved_anomalies_count = res.reviews.resolved_count ?? 0;
        }
      }
      this._showToast(decision === "approve" ? this.t("ai_ml.toast_approved") : this.t("ai_ml.toast_labeled"));
    } catch (e) {
      this._aiError = e?.message || String(e);
    } finally {
      this._aiActionBusy = false;
      this._render();
    }
  }

  _fmtTsShort(tsSec) {
    if (!tsSec) return "—";
    try {
      const d = new Date(Number(tsSec) * 1000);
      return d.toLocaleString(this._lang?.startsWith("hu") ? "hu-HU" : "en-GB", {
        month: "2-digit", day: "2-digit", hour: "2-digit", minute: "2-digit",
      });
    } catch (_e) {
      return String(tsSec);
    }
  }

  _renderAiModal(status) {
    const aiSt = status?.ai_ml || {};
    const d = this._aiStatusData || {};
    const mlOn = d.collector_enabled !== undefined ? Boolean(d.collector_enabled) : Boolean(aiSt.collector_enabled);
    const linkOn = d.link_enabled !== undefined ? Boolean(d.link_enabled) : Boolean(aiSt.link_enabled);
    const bridgeMode = d.bridge_mode || aiSt.bridge_mode || "shadow_only";
    const provider = d.provider || aiSt.provider || "none";
    const endpointUrl = d.endpoint_url !== undefined ? String(d.endpoint_url || "") : String(aiSt.endpoint_url || "");
    const modelName = d.model !== undefined ? String(d.model || "") : String(aiSt.model || "");
    const hasApiKey = d.has_api_key !== undefined ? Boolean(d.has_api_key) : Boolean(aiSt.has_api_key);
    const pollMin = Number(d.poll_interval_min || aiSt.poll_interval_min || 60);
    const linkState = d.link_state || aiSt.link_state || (linkOn ? "no_endpoint" : "disabled");
    const lastErr = d.last_error || aiSt.last_error || "";
    const lastSeen = d.last_seen_ts || aiSt.last_seen_ts || null;
    const sampleSec = Number(d.sample_interval_sec || aiSt.sample_interval_sec || 600);
    const reqRev = d.require_review !== undefined ? Boolean(d.require_review) : (aiSt.require_review !== false);
    const notRev = d.notify_review !== undefined ? Boolean(d.notify_review) : (aiSt.notify_review !== false);
    const ecoSig = d.eco_sig_id || aiSt.eco_sig_id || "—";
    const protoVer = d.proto_ver || aiSt.proto_ver || 1;
    const featSig = d.feature_sig || aiSt.feature_sig || "—";
    const syncSt = d.sync_state || {};

    const anDb = d.analytics_db || {};
    const anDbOk = Boolean(anDb.exists || anDb.ok || Number(anDb.total_size_bytes || anDb.size_bytes || 0) > 0);
    const mlDb = d.ml_db || {};
    const mlDbOk = Boolean(mlDb.exists || mlDb.ok);
    const reviews = d.reviews || { pending: [], resolved: [], pending_count: aiSt.pending_anomalies_count || 0, resolved_count: aiSt.resolved_anomalies_count || 0 };
    const pendCnt = Number(reviews.pending_count ?? (reviews.pending || []).length ?? 0);
    const resCnt = Number(reviews.resolved_count ?? (reviews.resolved || []).length ?? 0);

    const reasons = [
      ["ac_swap", this.t("ai_ml.reason_ac_swap")],
      ["open_window", this.t("ai_ml.reason_open_window")],
      ["sensor_fault", this.t("ai_ml.reason_sensor_fault")],
      ["manual_change", this.t("ai_ml.reason_manual_change")],
      ["other", this.t("ai_ml.reason_other")],
    ];

    const stateBadgeMap = {
      disabled: { cls: "badge-muted", txt: this.t("ai_ml.state_disabled") },
      no_endpoint: { cls: "badge-warn", txt: this.t("ai_ml.state_no_endpoint") },
      offline: { cls: "badge-err", txt: this.t("ai_ml.state_offline") },
      online: { cls: "badge-ok", txt: this.t("ai_ml.state_online") },
    };
    const stInfo = stateBadgeMap[linkState] || stateBadgeMap.disabled;

    const renderReviewCard = (it, isPending) => {
      const provLbl = it.provider === "gemini_api" ? "GEMINI" : (it.provider === "local_http" ? "LOCAL" : (it.source === "ai" ? "AI" : "ML"));
      const srcBadge = it.source === "ai"
        ? `<span class="badge badge-indigo">${esc(provLbl)}</span>`
        : `<span class="badge badge-teal">${esc(provLbl)}</span>`;
      const statusBadge = isPending
        ? `<span class="badge badge-err">${esc(this.t("ai_ml.status_pending"))}</span>`
        : (it.review_status === "approved"
            ? `<span class="badge badge-ok">${esc(this.t("ai_ml.status_approved"))}</span>`
            : `<span class="badge badge-warn">${esc(this.t(`ai_ml.reason_${it.reason_code || "other"}`))}</span>`);
      const opChip = `<code style="font-size:10.5px;opacity:.85">op=${it.op_code ?? 5} · idx=${it.target_idx ?? 0} · val=${it.val_int ?? 0}${it.confidence != null ? ` · ${it.confidence}%` : ""}</code>`;
      return `
        <div class="ai-rev-item">
          <div class="row" style="justify-content:space-between;align-items:center;gap:6px;flex-wrap:wrap">
            <div class="row" style="gap:6px;align-items:center;flex-wrap:wrap">
              ${srcBadge}
              <strong>${esc(it.anomaly_type || "anomaly")}</strong>
              ${it.room_or_entity ? `<code style="font-size:11px;opacity:.85">${esc(it.room_or_entity)}</code>` : ""}
              ${opChip}
            </div>
            <div class="row" style="gap:6px;align-items:center">
              ${statusBadge}
              <span style="font-size:11px;opacity:.7">${esc(this._fmtTsShort(it.sample_ts_unix))}</span>
            </div>
          </div>
          <div style="margin-top:6px;line-height:1.4">${esc(it.summary || "—")}</div>
          ${!isPending ? `
            <div style="margin-top:5px;font-size:11.5px;opacity:.78">
              ${it.train_quarantine ? `🛡 ${esc(this.t("ai_ml.quarantined_lbl"))}` : `✓ ${esc(this.t("ai_ml.released_lbl"))}`}
              ${it.synced_to_ai ? ` · 🔗 ${esc(this.t("ai_ml.synced_lbl"))}` : ""}
              ${it.resolved_ts_unix ? ` · ${esc(this._fmtTsShort(it.resolved_ts_unix))}` : ""}
              ${it.note ? ` · „${esc(it.note)}”` : ""}
            </div>
          ` : `
            <div style="margin-top:8px">
              <input type="text" class="ai-note-inp" data-ai-note="${it.id}" placeholder="${esc(this.t("ai_ml.note_placeholder"))}" style="width:100%;padding:5px 8px;font-size:12px">
            </div>
            <div class="ai-reason-row">
              <button type="button" class="btn btn-sm btn-ok" data-ai-approve="${it.id}" ${this._aiActionBusy ? "disabled" : ""}>✓ ${esc(this.t("ai_ml.btn_approve"))}</button>
              ${reasons.map(([rk, rl]) => `
                <button type="button" class="btn btn-sm" data-ai-label="${it.id}" data-ai-reason="${rk}" ${this._aiActionBusy ? "disabled" : ""}>🏷 ${esc(rl)}</button>
              `).join("")}
            </div>
          `}
        </div>`;
    };

    const bodyHtml = this._aiModalView === "reviews" ? `
      <div class="row" style="justify-content:space-between;align-items:center;margin-bottom:10px;gap:8px;flex-wrap:wrap">
        <button type="button" class="btn btn-sm" id="btn-ai-back-overview">← ${esc(this.t("ai_ml.btn_back_overview"))}</button>
        <button type="button" class="btn btn-sm" id="btn-ai-refresh" ${this._aiLoading ? "disabled" : ""}>🔄 ${esc(this.t("buttons.refresh"))}</button>
      </div>
      <div class="ai-tabs">
        <button type="button" class="pill ${this._aiReviewTab === "pending" ? "active" : ""}" id="btn-ai-tab-pending">
          🔴 ${esc(this.t("ai_ml.tab_pending"))} (${pendCnt})
        </button>
        <button type="button" class="pill ${this._aiReviewTab === "resolved" ? "active" : ""}" id="btn-ai-tab-resolved">
          🟢 ${esc(this.t("ai_ml.tab_resolved"))} (${resCnt})
        </button>
      </div>
      <div style="max-height:420px;overflow-y:auto;padding-right:4px">
        ${this._aiReviewTab === "pending"
          ? ((reviews.pending || []).length
              ? (reviews.pending || []).map((it) => renderReviewCard(it, true)).join("")
              : `<div class="stat" style="text-align:center;opacity:.8">✅ ${esc(this.t("ai_ml.empty_pending"))}</div>`)
          : ((reviews.resolved || []).length
              ? (reviews.resolved || []).map((it) => renderReviewCard(it, false)).join("")
              : `<div class="stat" style="text-align:center;opacity:.8">${esc(this.t("ai_ml.empty_resolved"))}</div>`)}
      </div>
    ` : `
      <div class="stat" style="margin-bottom:10px">
        <div class="row" style="justify-content:space-between;align-items:center;gap:10px;flex-wrap:wrap">
          <div>
            <strong>🔗 ${esc(this.t("ai_ml.link_toggle_title"))}</strong>
            <span class="badge ${stInfo.cls}" style="margin-left:6px;font-size:10.5px">${esc(stInfo.txt)}</span>
            <div style="font-size:11.5px;opacity:.78;margin-top:2px">${esc(this.t("ai_ml.link_toggle_desc"))}</div>
          </div>
          <label style="display:flex;align-items:center;gap:8px;cursor:pointer;font-weight:700">
            <input type="checkbox" id="chk-ai-link-enabled" ${linkOn ? "checked" : ""} ${this._aiActionBusy ? "disabled" : ""}>
            <span>${esc(linkOn ? this.t("on") : this.t("off"))}</span>
          </label>
        </div>

        <div class="row" style="gap:10px;margin-top:10px;flex-wrap:wrap;align-items:center">
          <label style="font-size:12px;display:flex;align-items:center;gap:6px">
            <span>${esc(this.t("ai_ml.provider_lbl"))}:</span>
            <select id="sel-ai-provider" ${this._aiActionBusy ? "disabled" : ""}>
              <option value="none" ${provider === "none" ? "selected" : ""}>${esc(this.t("ai_ml.provider_none"))}</option>
              <option value="local_http" ${provider === "local_http" ? "selected" : ""}>${esc(this.t("ai_ml.provider_local"))}</option>
              <option value="gemini_api" ${provider === "gemini_api" ? "selected" : ""}>${esc(this.t("ai_ml.provider_gemini"))}</option>
            </select>
          </label>
          <label style="font-size:12px;display:flex;align-items:center;gap:6px">
            <span>${esc(this.t("ai_ml.bridge_mode_lbl"))}:</span>
            <select id="sel-ai-bridge-mode" ${this._aiActionBusy ? "disabled" : ""}>
              <option value="shadow_only" ${bridgeMode === "shadow_only" ? "selected" : ""}>${esc(this.t("ai_ml.mode_shadow"))}</option>
              <option value="advisory" ${bridgeMode === "advisory" ? "selected" : ""}>${esc(this.t("ai_ml.mode_advisory"))}</option>
              <option value="off" ${bridgeMode === "off" ? "selected" : ""}>${esc(this.t("off"))}</option>
            </select>
          </label>
          <label style="font-size:12px;display:flex;align-items:center;gap:6px">
            <span>${esc(this.t("ai_ml.poll_min_lbl"))}:</span>
            <input type="number" id="inp-ai-poll-min" min="10" max="1440" step="5" value="${pollMin}" style="width:72px;padding:3px 6px" ${this._aiActionBusy ? "disabled" : ""}>
          </label>
        </div>

        <div class="grid-form" style="margin-top:8px;gap:8px">
          <div>
            <label style="font-size:11.5px;opacity:.85;display:block;margin-bottom:3px">${esc(this.t("ai_ml.endpoint_lbl"))}</label>
            <input type="text" id="inp-ai-endpoint" value="${esc(endpointUrl)}" placeholder="${provider === "gemini_api" ? "https://generativelanguage.googleapis.com/v1beta/models" : "http://192.168.1.50:8080"}" style="width:100%;padding:5px 8px;font-size:12px" ${this._aiActionBusy ? "disabled" : ""}>
          </div>
          <div>
            <label style="font-size:11.5px;opacity:.85;display:block;margin-bottom:3px">${esc(this.t("ai_ml.model_lbl"))}</label>
            <input type="text" id="inp-ai-model" value="${esc(modelName)}" placeholder="${provider === "gemini_api" ? "gemini-2.5-flash" : "hh-vec-v1"}" style="width:100%;padding:5px 8px;font-size:12px" ${this._aiActionBusy ? "disabled" : ""}>
          </div>
          <div>
            <label style="font-size:11.5px;opacity:.85;display:block;margin-bottom:3px">${esc(this.t("ai_ml.api_key_lbl"))} ${hasApiKey ? `<span class="badge badge-ok" style="font-size:9.5px">${esc(this.t("ai_ml.key_saved"))}</span>` : ""}</label>
            <input type="password" id="inp-ai-api-key" value="" placeholder="${hasApiKey ? "••••••••••••" : esc(this.t("ai_ml.api_key_placeholder"))}" style="width:100%;padding:5px 8px;font-size:12px" ${this._aiActionBusy ? "disabled" : ""}>
          </div>
        </div>

        <div class="row" style="gap:10px;margin-top:8px;flex-wrap:wrap;align-items:center;justify-content:space-between">
          <div class="row" style="gap:10px;flex-wrap:wrap">
            <label style="font-size:12px;display:flex;align-items:center;gap:6px;cursor:pointer">
              <input type="checkbox" id="chk-ai-req-review" ${reqRev ? "checked" : ""} ${this._aiActionBusy ? "disabled" : ""}>
              <span>${esc(this.t("ai_ml.require_review_lbl"))}</span>
            </label>
            <label style="font-size:12px;display:flex;align-items:center;gap:6px;cursor:pointer">
              <input type="checkbox" id="chk-ai-notify-review" ${notRev ? "checked" : ""} ${this._aiActionBusy ? "disabled" : ""}>
              <span>${esc(this.t("ai_ml.notify_review_lbl"))}</span>
            </label>
          </div>
          <div class="row" style="gap:6px;flex-wrap:wrap">
            <button type="button" class="btn btn-sm btn-primary" id="btn-ai-save-conn" ${this._aiActionBusy ? "disabled" : ""}>💾 ${esc(this.t("ai_ml.btn_save_conn"))}</button>
            <button type="button" class="btn btn-sm" id="btn-ai-test-conn" ${this._aiActionBusy ? "disabled" : ""}>🩺 ${esc(this.t("ai_ml.btn_test_conn"))}</button>
            <button type="button" class="btn btn-sm" id="btn-ai-sync-now" ${this._aiActionBusy ? "disabled" : ""}>⇄ ${esc(this.t("ai_ml.btn_sync_now"))}</button>
          </div>
        </div>

        <div style="font-size:11px;opacity:.76;margin-top:6px">
          <code>v${protoVer} · fsig=${esc(featSig)} · req=#${syncSt.last_req_id ?? 0}</code>
          ${lastSeen ? ` · ${esc(this.t("ai_ml.last_seen_lbl"))}: ${esc(this._fmtTsShort(lastSeen))}` : ""}
          ${lastErr ? ` · <span style="color:#f87171">${esc(lastErr)}</span>` : ""}
        </div>
      </div>

      <div class="stat" style="margin-bottom:10px">
        <div class="row" style="justify-content:space-between;align-items:center;gap:10px;flex-wrap:wrap">
          <div>
            <strong>🧠 ${esc(this.t("ai_ml.collector_toggle_title"))}</strong>
            <div style="font-size:11.5px;opacity:.78;margin-top:2px">${esc(this.t("ai_ml.collector_toggle_desc"))}</div>
          </div>
          <label style="display:flex;align-items:center;gap:8px;cursor:pointer;font-weight:700">
            <input type="checkbox" id="chk-ml-collector-enabled" ${mlOn ? "checked" : ""} ${this._aiActionBusy ? "disabled" : ""}>
            <span>${esc(mlOn ? this.t("on") : this.t("off"))}</span>
          </label>
        </div>
        <div class="row" style="gap:10px;margin-top:8px;flex-wrap:wrap;align-items:center">
          <label style="font-size:12px;display:flex;align-items:center;gap:6px">
            <span>${esc(this.t("ai_ml.sample_interval_lbl"))}:</span>
            <select id="sel-ml-sample-sec" ${this._aiActionBusy ? "disabled" : ""}>
              <option value="600" ${sampleSec === 600 ? "selected" : ""}>10 min (600s)</option>
              <option value="300" ${sampleSec === 300 ? "selected" : ""}>5 min (300s)</option>
            </select>
          </label>
          <span style="font-size:11.5px;opacity:.75"><code>eco_sig: ${esc(ecoSig)} · schema v${mlDb.schema_version ?? 2}</code></span>
        </div>
      </div>

      <button type="button" class="ai-anom-banner ${pendCnt > 0 ? "alert" : "ok"}" id="btn-ai-open-reviews">
        <span>${pendCnt > 0 ? `🚨 ${esc(this.t("ai_ml.anomaly_btn_alert", { count: pendCnt }))}` : `✅ ${esc(this.t("ai_ml.anomaly_btn_ok"))}`}</span>
        <span style="font-size:12px;opacity:.92">${esc(this.t("ai_ml.anomaly_btn_open", { pending: pendCnt, resolved: resCnt }))} →</span>
      </button>

      <div class="ai-db-grid">
        <div class="ai-db-card">
          <div style="font-weight:700;margin-bottom:5px">🗄️ analytics.db ${anDbOk ? `<span class="badge badge-ok" style="font-size:10px">OK</span>` : `<span class="badge badge-muted" style="font-size:10px">…</span>`}</div>
          <div>${esc(this.t("ai_ml.db_size"))}: <strong>${esc(this._fmtBytes(anDb.total_size_bytes || anDb.size_bytes || 0))}</strong></div>
          <div>${esc(this.t("ai_ml.db_rows"))}: <strong>${anDb.hourly_rows ?? "—"}</strong> h · ${anDb.event_rows ?? "—"} ev</div>
          <div>BÉTA: <strong>${anDb.dc_beta_hourly_rows ?? 0}</strong> h · ${anDb.dc_beta_event_rows ?? 0} ev</div>
        </div>
        <div class="ai-db-card">
          <div style="font-weight:700;margin-bottom:5px">🧠 hybrid_heating_ml.db ${mlDbOk ? `<span class="badge badge-ok" style="font-size:10px">v${mlDb.schema_version ?? 2}</span>` : `<span class="badge badge-muted" style="font-size:10px">…</span>`}</div>
          <div>${esc(this.t("ai_ml.db_size"))}: <strong>${esc(this._fmtBytes(mlDb.total_size_bytes || 0))}</strong></div>
          <div>${esc(this.t("ai_ml.ml_samples_lbl"))}: <strong>${mlDb.samples_count ?? aiSt.samples_count ?? 0}</strong> · ${esc(this.t("ai_ml.ml_events_lbl"))}: <strong>${mlDb.interventions_count ?? aiSt.interventions_count ?? 0}</strong></div>
          <div>${esc(this.t("ai_ml.last_write_lbl"))}: <strong>${esc(this._fmtTsShort(mlDb.last_sample_ts || aiSt.last_sample_ts))}</strong></div>
        </div>
      </div>

      <div class="row" style="justify-content:space-between;margin-top:10px;gap:8px;flex-wrap:wrap">
        <div class="row" style="gap:6px;flex-wrap:wrap">
          <button type="button" class="btn btn-sm" id="btn-ai-refresh" ${this._aiLoading ? "disabled" : ""}>🔄 ${esc(this.t("buttons.refresh"))}</button>
          <button type="button" class="btn btn-sm" id="btn-ai-flush" ${this._aiActionBusy ? "disabled" : ""}>💾 ${esc(this.t("ai_ml.btn_flush"))}</button>
          <button type="button" class="btn btn-sm btn-danger" id="btn-ai-reset-ml" ${this._aiActionBusy ? "disabled" : ""}>🗑 ${esc(this.t("ai_ml.btn_reset_ml"))}</button>
        </div>
      </div>
    `;

    return `
      <div class="modal-backdrop" id="ai-modal-bg">
        <div class="modal" style="max-width:740px;width:95vw">
          <div class="row" style="justify-content:space-between;align-items:center;margin-bottom:8px">
            <h2 style="margin:0">🤖 ${esc(this.t("ai_ml.modal_title"))}</h2>
            <button type="button" class="btn btn-sm" id="btn-close-ai">✕ ${esc(this.t("buttons.close"))}</button>
          </div>
          ${this._aiError ? `<div class="stat" style="border-color:#ef4444;color:#fca5a5;margin-bottom:8px">⚠ ${esc(this._aiError)}</div>` : ""}
          ${this._aiLoading && !this._aiStatusData ? `<div class="stat">${esc(this.t("loading_data"))}</div>` : bodyHtml}
        </div>
      </div>`;
  }

  _renderPauseModal(status) {
    const snap = status.startup_snapshot;
    const snapSummary = snap
      ? this.t("modal.snapshot_info", {
          at: snap.captured_at || "—",
          count: Object.keys(snap.devices || {}).length,
          pump: snap.pump_on === true ? this.t("on") : (snap.pump_on === false ? this.t("off") : "—"),
        })
      : this.t("modal.no_snapshot");

    return `
      <div class="modal-backdrop" id="pause-modal-bg">
        <div class="modal">
          <h2>${esc(this.t("modal.pause_title"))}</h2>
          <p style="font-size:13px;opacity:.85;margin-top:0">${esc(this.t("modal.pause_desc"))}</p>
          <div class="stat" style="margin-bottom:10px;font-size:12px">${esc(snapSummary)}</div>
          <label class="inline-check" style="margin:10px 0">
            <input type="checkbox" id="chk-modal-restore-legacy" ${this._pauseRestoreLegacy ? "checked" : ""}>
            <span>${esc(this.t("modal.restore_legacy_chk"))}</span>
          </label>
          <div class="modal-actions">
            ${snap ? `<button class="btn btn-ok" id="btn-modal-restore">${esc(this.t("modal.btn_restore"))}</button>` : ""}
            <button class="btn btn-primary" id="btn-modal-pause-only">${esc(this.t("modal.btn_pause_only"))}</button>
            <button class="btn btn-danger" id="btn-modal-all-off">${esc(this.t("modal.btn_all_off"))}</button>
            <button class="btn" id="btn-modal-cancel">${esc(this.t("buttons.cancel"))}</button>
          </div>
        </div>
      </div>
    `;
  }

  _scadaColorForMode(tag) {
    return ({
      electric_pv_free: "#facc15",
      electric_pv_partial: "#a3e635",
      electric_battery: "#38bdf8",
      electric_grid: "#f43f5e",
      pure_pv_heating: "#facc15",
      battery_heating: "#38bdf8",
      fancoil_heating: "#f97316",
      pump_eco_standby: "#4ade80",
      a2w_heating: "#fb7185",
      a2w_pv_buffer_heating: "#eab308",
      gas_heating: "#ef4444",
      gas_convector_heating: "#fb7185",
      direct_electric_heating: "#f59e0b",
      bivalent_comfort_heating: "#60a5fa",
      min_temp_fallback_heating: "#818cf8",
      away_eco_heating: "#94a3b8",
      boost_heating: "#fb923c",
      cooling_pv: "#2dd4bf",
      cooling_battery: "#06b6d4",
      cooling_ac: "#0ea5e9",
      cooling_a2w: "#3b82f6",
      buffer_overheat_cooling: "#dc2626",
      frost_protection_only: "#a855f7",
      summer_standby: "#64748b",
      paused: "#475569",
      sensor_fault: "#b91c1c",
      standby: "#334155",
    })[tag] || "#475569";
  }

  _scadaLabelForTag(tag) {
    if (tag === "pump_eco_standby") return this.t("scada.state_eco_parked");
    if (tag === "electric_pv_free") return this.t("scada.tl_electric_pv_free");
    if (tag === "electric_pv_partial") return this.t("scada.tl_electric_pv_partial");
    if (tag === "electric_battery") return this.t("scada.tl_electric_battery");
    if (tag === "electric_grid") return this.t("scada.tl_electric_grid");
    return this.t(`modes.${tag}`) || tag;
  }

  _renderTimeline24h(s) {
    const segs = Array.isArray(s.timeline_24h) ? s.timeline_24h : [];
    if (!segs.length) {
      return `
        <div class="card" style="padding:12px 16px">
          <div style="font-size:13px;font-weight:700;margin-bottom:4px">${esc(this.t("scada.timeline_title"))}</div>
          <div style="font-size:12px;opacity:.7">${esc(this.t("scada.timeline_empty"))}</div>
        </div>`;
    }
    const minTs = Math.min(...segs.map((x) => Number(x.start || 0)));
    const maxTs = Math.max(...segs.map((x) => Number(x.end || x.start || 0)), minTs + 30);
    const span = Math.max(60, maxTs - minTs);
    const usedTags = [...new Set(segs.map((x) => x.tag || x.mode))];
    const fmtClock = (ts) => {
      try {
        const d = new Date(Number(ts) * 1000);
        return `${String(d.getHours()).padStart(2, "0")}:${String(d.getMinutes()).padStart(2, "0")}`;
      } catch (_e) { return ""; }
    };
    return `
      <div class="card" style="padding:12px 16px">
        <div class="row" style="justify-content:space-between;margin-bottom:6px">
          <strong style="font-size:13px">${esc(this.t("scada.timeline_title"))}</strong>
          <span style="font-size:11.5px;opacity:.75">${esc(fmtClock(minTs))} → ${esc(fmtClock(maxTs))}</span>
        </div>
        <div class="tl-bar">
          ${segs.map((seg) => {
            const dur = Math.max(30, Number(seg.end || seg.start) - Number(seg.start) + 30);
            const pct = Math.max(0.5, (dur / span) * 100);
            const tag = seg.tag || seg.mode;
            const col = this._scadaColorForMode(tag);
            let detail = "";
            if (tag === "electric_pv_free" && seg.pv_pct != null) {
              detail = ` (${seg.pv_pct}% PV)`;
            } else if (tag === "electric_pv_partial" && seg.pv_pct != null) {
              const bk = seg.backup === "battery" ? this.t("scada.src_battery") : this.t("scada.src_grid");
              detail = ` (${seg.pv_pct}% PV + ${bk})`;
            } else if (tag === "electric_battery" && seg.soc != null) {
              detail = ` (${this.t("scada.src_battery")} ${seg.soc}%)`;
            } else if (tag === "electric_grid") {
              detail = seg.soc != null ? ` (${this.t("scada.src_grid")} · ${this.t("scada.src_battery")} ${seg.soc}%)` : ` (${this.t("scada.src_grid")})`;
            }
            const lbl = `${fmtClock(seg.start)}–${fmtClock(seg.end)}: ${this._scadaLabelForTag(tag)}${detail}`;
            return `<div class="tl-seg" style="flex:${pct.toFixed(2)} 1 0%;background:${col}" title="${esc(lbl)}"></div>`;
          }).join("")}
        </div>
        <div class="tl-legend">
          ${usedTags.map((tg) => `<span><span class="tl-dot" style="background:${this._scadaColorForMode(tg)}"></span>${esc(this._scadaLabelForTag(tg))}</span>`).join("")}
        </div>
      </div>`;
  }

  _scadaRoomSmartBadges(rm) {
    const sm = rm?.smart || {};
    const out = [];
    if (sm.optimal_start_active) out.push(this.t("scada.smart_optimal_start"));
    if (sm.optimal_stop_active) out.push(this.t("scada.smart_optimal_stop"));
    if (sm.presence_away) out.push(this.t("scada.smart_presence_eco"));
    if (sm.passive_solar_active) out.push(this.t("scada.smart_solar_gain"));
    if (sm.forecast_solar_wait) out.push(this.t("scada.smart_forecast_wait"));
    if (sm.forecast_preheat) out.push(this.t("scada.smart_forecast_preheat"));
    return out;
  }

  _renderScadaEmitterBadge(d, bx, by, bw, bh, isCoolGlobal, roomPassiveMode = "") {
    const et = d.emitter_type || (d.type === "ac" ? "ac" : "fancoil");
    const isWarn = Boolean(d.unmonitored || d.missing_indicator);
    const isValveClosed = Boolean(d.hydronic_valve_closed);
    const isCool = Boolean(!isWarn && d.active_cooling);
    const isHeat = Boolean(!isWarn && !isValveClosed && d.active_heating);
    const isPassive = Boolean(
      !isWarn && !isHeat && !isCool && !isValveClosed && d.type === "fancoil" && (
        d.thermal_state === "passive_flow"
        || roomPassiveMode === "passive_flow"
        || roomPassiveMode === "inertia"
      )
    );
    const on = isHeat || isCool;
    const col = isWarn ? "#f59e0b" : (isCool ? "#38bdf8" : (isHeat ? "#f97316" : (isPassive ? "#d97706" : "#64748b")));
    const bg = isWarn ? "rgba(245,158,11,0.18)" : (isCool ? "rgba(56,189,248,0.14)" : (isHeat ? "rgba(249,115,22,0.18)" : (isPassive ? "rgba(217,119,6,0.12)" : "rgba(30,41,59,0.85)")));
    const stroke = isWarn ? "#ef4444" : (isCool ? "#38bdf8" : (isHeat ? "#f97316" : (isPassive ? "rgba(245,158,11,0.55)" : "#334155")));
    const hasValve = Boolean(d.isolation_valve);
    const ix = bx + Math.round((bw - 30) / 2);
    const iy = by + 4;

    let art = "";
    let lbl = this.t("scada.emitter_fancoil");

    if (et === "ac") {
      lbl = this.t("scada.emitter_ac");
      art = `
        <rect x="${ix}" y="${iy + 2}" width="30" height="12" rx="3" fill="#1e293b" stroke="${col}" stroke-width="1.4"/>
        <line x1="${ix + 4}" y1="${iy + 10}" x2="${ix + 26}" y2="${iy + 10}" stroke="${col}" stroke-width="1.2"/>
        <circle cx="${ix + 25}" cy="${iy + 6}" r="1.3" fill="${on ? col : "#475569"}"/>
        ${on ? `
          <g class="scada-wave" stroke="${col}" stroke-width="1.3" stroke-linecap="round" fill="none">
            <path d="M ${ix + 7} ${iy + 15} L ${ix + 4} ${iy + 21}"/>
            <path d="M ${ix + 15} ${iy + 15} L ${ix + 15} ${iy + 22}"/>
            <path d="M ${ix + 23} ${iy + 15} L ${ix + 26} ${iy + 21}"/>
          </g>
        ` : `<line x1="${ix + 5}" y1="${iy + 14}" x2="${ix + 25}" y2="${iy + 14}" stroke="#475569" stroke-width="1"/>`}`;
    } else if (et === "radiator") {
      lbl = this.t("scada.emitter_radiator");
      art = `
        ${on ? `
          <g class="scada-wave" stroke="${col}" stroke-width="1.2" stroke-linecap="round" fill="none">
            <path d="M ${ix + 7} ${iy + 4} Q ${ix + 9} ${iy + 2} ${ix + 7} ${iy}"/>
            <path d="M ${ix + 14} ${iy + 4} Q ${ix + 16} ${iy + 2} ${ix + 14} ${iy}"/>
            <path d="M ${ix + 21} ${iy + 4} Q ${ix + 23} ${iy + 2} ${ix + 21} ${iy}"/>
          </g>
        ` : ""}
        <line x1="${ix + 2}" y1="${iy + 8}" x2="${ix + 26}" y2="${iy + 8}" stroke="${col}" stroke-width="1.4"/>
        <line x1="${ix + 2}" y1="${iy + 18}" x2="${ix + 26}" y2="${iy + 18}" stroke="${col}" stroke-width="1.4"/>
        ${[0, 1, 2, 3, 4].map((k) => `<rect x="${ix + 3 + k * 4.8}" y="${iy + 6}" width="3.2" height="14" rx="1.4" fill="${on ? col : "#334155"}" stroke="${col}" stroke-width="0.9"/>`).join("")}
        ${hasValve ? `<rect x="${ix + 26}" y="${iy + 6}" width="4" height="5" rx="1" fill="#38bdf8" stroke="#0f172a" stroke-width="0.6"/>` : ""}`;
    } else if (et === "underfloor") {
      lbl = this.t("scada.emitter_underfloor_short");
      art = `
        <line x1="${ix + 1}" y1="${iy + 5}" x2="${ix + 29}" y2="${iy + 5}" stroke="#94a3b8" stroke-width="1.3"/>
        <path d="M ${ix + 3} ${iy + 10} H ${ix + 25} C ${ix + 28} ${iy + 10}, ${ix + 28} ${iy + 15}, ${ix + 25} ${iy + 15} H ${ix + 5} C ${ix + 2} ${iy + 15}, ${ix + 2} ${iy + 20}, ${ix + 5} ${iy + 20} H ${ix + 27}" fill="none" stroke="${col}" stroke-width="2" stroke-linecap="round"/>
        ${on ? `
          <g class="scada-wave" stroke="${col}" stroke-width="1.1" stroke-linecap="round" fill="none">
            <path d="M ${ix + 9} ${iy + 3} L ${ix + 9} ${iy}"/>
            <path d="M ${ix + 15} ${iy + 3} L ${ix + 15} ${iy}"/>
            <path d="M ${ix + 21} ${iy + 3} L ${ix + 21} ${iy}"/>
          </g>
        ` : ""}`;
    } else if (et === "ceiling") {
      lbl = this.t("scada.emitter_ceiling_short");
      art = `
        <line x1="${ix + 1}" y1="${iy + 2}" x2="${ix + 29}" y2="${iy + 2}" stroke="#94a3b8" stroke-width="1.6"/>
        <path d="M ${ix + 3} ${iy + 6} H ${ix + 25} C ${ix + 28} ${iy + 6}, ${ix + 28} ${iy + 11}, ${ix + 25} ${iy + 11} H ${ix + 5} C ${ix + 2} ${iy + 11}, ${ix + 2} ${iy + 15}, ${ix + 5} ${iy + 15} H ${ix + 27}" fill="none" stroke="${col}" stroke-width="1.8" stroke-linecap="round"/>
        ${on ? `
          <g class="scada-wave" stroke="${col}" stroke-width="1.2" stroke-linecap="round" fill="none">
            <path d="M ${ix + 9} ${iy + 17} L ${ix + 9} ${iy + 21}"/>
            <path d="M ${ix + 15} ${iy + 17} L ${ix + 15} ${iy + 21}"/>
            <path d="M ${ix + 21} ${iy + 17} L ${ix + 21} ${iy + 21}"/>
          </g>
        ` : ""}`;
    } else if (et === "electric_convector") {
      lbl = this.t("scada.emitter_electric_convector_short");
      art = `
        ${on ? `
          <g class="scada-wave" stroke="${col}" stroke-width="1.2" stroke-linecap="round" fill="none">
            <path d="M ${ix + 8} ${iy + 4} Q ${ix + 10} ${iy + 2} ${ix + 8} ${iy}"/>
            <path d="M ${ix + 15} ${iy + 4} Q ${ix + 17} ${iy + 2} ${ix + 15} ${iy}"/>
            <path d="M ${ix + 22} ${iy + 4} Q ${ix + 24} ${iy + 2} ${ix + 22} ${iy}"/>
          </g>
        ` : ""}
        <rect x="${ix + 2}" y="${iy + 6}" width="26" height="14" rx="2.5" fill="#1e293b" stroke="${col}" stroke-width="1.4"/>
        <path d="M ${ix + 16} ${iy + 8} L ${ix + 12} ${iy + 13} H ${ix + 15} L ${ix + 13} ${iy + 18} L ${ix + 19} ${iy + 12} H ${ix + 16} Z" fill="${on ? "#facc15" : "#64748b"}"/>`;
    } else if (et === "fan_heater") {
      lbl = this.t("scada.emitter_fan_heater_short");
      art = `
        <rect x="${ix + 3}" y="${iy + 4}" width="24" height="17" rx="3.5" fill="#1e293b" stroke="${col}" stroke-width="1.4"/>
        <circle cx="${ix + 12}" cy="${iy + 12.5}" r="5.5" fill="none" stroke="${col}" stroke-width="1.2"/>
        <circle cx="${ix + 12}" cy="${iy + 12.5}" r="1.6" fill="${col}"/>
        <line x1="${ix + 20}" y1="${iy + 8}" x2="${ix + 24}" y2="${iy + 8}" stroke="${on ? "#facc15" : "#475569"}" stroke-width="1.3"/>
        <line x1="${ix + 20}" y1="${iy + 12.5}" x2="${ix + 24}" y2="${iy + 12.5}" stroke="${on ? col : "#475569"}" stroke-width="1.3"/>
        <line x1="${ix + 20}" y1="${iy + 17}" x2="${ix + 24}" y2="${iy + 17}" stroke="${on ? col : "#475569"}" stroke-width="1.3"/>`;
    } else if (et === "infrared_panel") {
      lbl = this.t("scada.emitter_infrared_panel_short");
      art = `
        <rect x="${ix + 2}" y="${iy + 3}" width="26" height="12" rx="2" fill="${on ? "rgba(239,68,68,0.28)" : "#1e293b"}" stroke="${on ? "#ef4444" : col}" stroke-width="1.4"/>
        <line x1="${ix + 6}" y1="${iy + 9}" x2="${ix + 24}" y2="${iy + 9}" stroke="${on ? "#fb923c" : "#475569"}" stroke-width="1.3"/>
        ${on ? `
          <g class="scada-wave" stroke="#ef4444" stroke-width="1.2" stroke-linecap="round" fill="none">
            <path d="M ${ix + 8} ${iy + 16} L ${ix + 6} ${iy + 21}"/>
            <path d="M ${ix + 15} ${iy + 16} L ${ix + 15} ${iy + 22}"/>
            <path d="M ${ix + 22} ${iy + 16} L ${ix + 24} ${iy + 21}"/>
          </g>
        ` : ""}`;
    } else if (et === "radiant_heater") {
      lbl = isWarn ? `⚠ ${this.t("scada.emitter_radiant_heater_short")}` : this.t("scada.emitter_radiant_heater_short");
      art = `
        <rect x="${ix + 2}" y="${iy + 3}" width="26" height="17" rx="3" fill="#1e293b" stroke="${col}" stroke-width="1.4" ${isWarn ? 'stroke-dasharray="3,2"' : ""}/>
        <line x1="${ix + 6}" y1="${iy + 8.5}" x2="${ix + 24}" y2="${iy + 8.5}" stroke="${isWarn ? "#f59e0b" : (on ? "#ef4444" : "#475569")}" stroke-width="2.2" stroke-linecap="round"/>
        <line x1="${ix + 6}" y1="${iy + 14.5}" x2="${ix + 24}" y2="${iy + 14.5}" stroke="${isWarn ? "#f59e0b" : (on ? "#fb923c" : "#475569")}" stroke-width="2.2" stroke-linecap="round"/>
        ${on ? `
          <g class="scada-wave" stroke="#ef4444" stroke-width="1.1" stroke-linecap="round" fill="none">
            <path d="M ${ix + 9} ${iy + 21} L ${ix + 9} ${iy + 24}"/>
            <path d="M ${ix + 15} ${iy + 21} L ${ix + 15} ${iy + 24}"/>
            <path d="M ${ix + 21} ${iy + 21} L ${ix + 21} ${iy + 24}"/>
          </g>
        ` : ""}`;
    } else if (et === "heating_film") {
      lbl = this.t("scada.emitter_heating_film_short");
      art = `
        <rect x="${ix + 2}" y="${iy + 7}" width="26" height="13" rx="2" fill="#1e293b" stroke="${col}" stroke-width="1.3"/>
        ${[0, 1, 2, 3].map((k) => `<line x1="${ix + 6 + k * 6}" y1="${iy + 9.5}" x2="${ix + 6 + k * 6}" y2="${iy + 17.5}" stroke="${on ? "#facc15" : "#475569"}" stroke-width="2"/>`).join("")}
        ${on ? `
          <g class="scada-wave" stroke="${col}" stroke-width="1.1" stroke-linecap="round" fill="none">
            <path d="M ${ix + 9} ${iy + 5} L ${ix + 9} ${iy + 1}"/>
            <path d="M ${ix + 15} ${iy + 5} L ${ix + 15} ${iy + 1}"/>
            <path d="M ${ix + 21} ${iy + 5} L ${ix + 21} ${iy + 1}"/>
          </g>
        ` : ""}`;
    } else if (et === "gas_convector") {
      lbl = isWarn ? `⚠ ${this.t("scada.emitter_gas_convector_short")}` : this.t("scada.emitter_gas_convector_short");
      art = `
        <rect x="${ix + 2}" y="${iy + 4}" width="26" height="17" rx="2.5" fill="#1e293b" stroke="${col}" stroke-width="1.4" ${isWarn ? 'stroke-dasharray="3,2"' : ""}/>
        <path d="M ${ix + 15} ${iy + 7} C ${ix + 19} ${iy + 11}, ${ix + 19} ${iy + 16}, ${ix + 15} ${iy + 18} C ${ix + 11} ${iy + 16}, ${ix + 11} ${iy + 11}, ${ix + 15} ${iy + 7} Z" fill="${isWarn ? "#f59e0b" : (on ? "#f97316" : "#475569")}"/>
        ${on ? `<path d="M ${ix + 15} ${iy + 11} C ${ix + 17} ${iy + 13}, ${ix + 17} ${iy + 16}, ${ix + 15} ${iy + 17} C ${ix + 13} ${iy + 16}, ${ix + 13} ${iy + 13}, ${ix + 15} ${iy + 11} Z" fill="#38bdf8"/>` : ""}`;
    } else {
      // Fancoil unit: cabinet with top louver discharge, front intake grille & spinning micro-fan/air waves
      lbl = this.t("scada.emitter_fancoil");
      art = `
        ${on ? `
          <g class="scada-wave" stroke="${col}" stroke-width="1.2" stroke-linecap="round" fill="none">
            <path d="M ${ix + 8} ${iy + 4} L ${ix + 8} ${iy}"/>
            <path d="M ${ix + 15} ${iy + 4} L ${ix + 15} ${iy}"/>
            <path d="M ${ix + 22} ${iy + 4} L ${ix + 22} ${iy}"/>
          </g>
        ` : ""}
        <rect x="${ix + 2}" y="${iy + 6}" width="26" height="15" rx="2.5" fill="#1e293b" stroke="${col}" stroke-width="1.4"/>
        <line x1="${ix + 6}" y1="${iy + 9.5}" x2="${ix + 24}" y2="${iy + 9.5}" stroke="${col}" stroke-width="1.1"/>
        <line x1="${ix + 6}" y1="${iy + 13}" x2="${ix + 24}" y2="${iy + 13}" stroke="${col}" stroke-width="1.1" opacity="0.75"/>
        <line x1="${ix + 6}" y1="${iy + 16.5}" x2="${ix + 24}" y2="${iy + 16.5}" stroke="${col}" stroke-width="1.1" opacity="0.5"/>
        ${isPassive ? `<text x="${ix + 15}" y="${iy + 4.5}" text-anchor="middle" fill="#fbbf24" font-size="6.8" font-weight="700">~</text>` : ""}
        ${hasValve ? `<circle cx="${ix + 28}" cy="${iy + 18}" r="2.5" fill="${isValveClosed ? "#ef4444" : "#22c55e"}" stroke="#0f172a" stroke-width="0.7"/>` : ""}`;
    }

    const dashAttr = isWarn ? 'stroke-dasharray="4,2"' : (isPassive ? 'stroke-dasharray="3,2"' : "");
    return `
      <g>
        <rect x="${bx}" y="${by}" width="${bw}" height="${bh}" rx="6" fill="${bg}" stroke="${stroke}" stroke-width="${isWarn ? 1.6 : 1.1}" ${dashAttr}/>
        ${art}
        <text x="${bx + bw / 2}" y="${by + bh - 3}" text-anchor="middle" fill="${on ? "#f8fafc" : (isPassive ? "#fcd34d" : "#94a3b8")}" font-size="8.8" font-weight="700">${esc(lbl)}</text>
      </g>`;
  }

  _f1(v) {
    return (v != null && Number.isFinite(Number(v))) ? Number(v).toFixed(1) : "—";
  }

  _f0(v) {
    return (v != null && Number.isFinite(Number(v))) ? String(Math.round(Number(v))) : "—";
  }

  _renderScadaSvg(s) {
    const cfg = this._data?.config || {};
    const subs = s.subsystems || {};
    const hasBuffer = Boolean(subs.has_buffer);
    const hasFancoils = Boolean(subs.has_fancoils);
    const hasAcs = Boolean(subs.has_acs);
    const hasPv = Boolean(subs.has_pv);
    const hasBatt = Boolean(subs.has_battery);
    const hasST = Boolean(subs.has_solar_thermal);
    const hasA2W = Boolean(subs.has_a2w_heatpump);
    const hasGas = Boolean(subs.has_gas_boiler);
    const hasDirectElectric = Boolean(subs.has_direct_electric);
    const hasGasConvector = Boolean(subs.has_gas_convector);
    const hasHydronic = Boolean(hasBuffer || hasFancoils || hasA2W || hasGas);

    const roomsList = Object.values(s.rooms || {});
    const devsMap = s.devices || {};
    const circuits = Array.isArray(s.circuits) ? s.circuits : [];
    const eco = s.pump_eco || {};
    const smart = s.smart_energy || {};
    const isCool = Boolean(s.cooling_mode_active);
    const sFaults = s.source_faults || {};

    const roomNodes = roomsList.length
      ? roomsList
      : Object.entries(devsMap).map(([eid, d]) => ({
          id: `dev:${eid}`,
          name: d.friendly_name || eid,
          room_temp: d.room_temp,
          effective_target: d.current_target ?? d.scheduled_temp,
          active_heating: d.active_heating,
          active_cooling: d.active_cooling,
          devices: [eid],
          boost_active: false,
          manual_override_active: d.manual_override_active,
          smart: { state: "normal" },
        }));

    const leftNodes = [];
    if (hasPv || hasBatt) leftNodes.push("solar_elec");
    if (hasST) leftNodes.push("solar_thermal");
    if (hasBuffer) leftNodes.push("buffer");
    if (hasA2W) leftNodes.push("a2w");
    if (hasGas) leftNodes.push("gas");

    const showManifold = hasHydronic && circuits.length > 0;
    const rightCount = Math.max(1, roomNodes.length);
    const leftCount = Math.max(1, leftNodes.length);
    const midMinH = (hasPv || hasBatt || hasAcs || hasDirectElectric ? 115 : 0) + (hasHydronic ? 125 : 0) + (showManifold ? 105 : 0) + 50;
    const roomSlotBase = rightCount >= 6 ? 94 : (rightCount === 5 ? 104 : 116);
    const svgH = Math.max(410, midMinH, Math.max(leftCount * 130, rightCount * roomSlotBase) + 38);
    const svgW = 1080;

    const f1 = (v) => (v != null && Number.isFinite(Number(v))) ? Number(v).toFixed(1) : "—";
    const ttAttr = (title, rows) =>
      `data-tt="${esc(JSON.stringify({ title, rows: rows.filter((r) => r && r[1] !== undefined && r[1] !== null && r[1] !== "") }))}"`;

    const pos = {};
    leftNodes.forEach((key, idx) => {
      const slotH = (svgH - 48) / leftCount;
      const h = 104;
      const y = 24 + idx * slotH + (slotH - h) / 2;
      pos[key] = { x: 20, y: Math.max(18, y), w: 252, h, cx: 146, cy: Math.max(18, y) + h / 2 };
    });

    const midX = 392;
    const midW = 226;
    if (hasPv || hasBatt || hasAcs || hasDirectElectric) {
      const elY = hasHydronic ? 28 : Math.round((svgH - 88) / 2);
      pos.elec_hub = { x: midX, y: elY, w: midW, h: 88, cx: midX + midW / 2, cy: elY + 44 };
    }
    if (hasHydronic) {
      const topLim = pos.elec_hub ? (pos.elec_hub.y + pos.elec_hub.h + 30) : 34;
      const botReserve = showManifold ? 118 : 24;
      const avail = Math.max(96, svgH - topLim - botReserve);
      const py = Math.round(topLim + Math.max(0, (avail - 96) / 2));
      pos.pump = { x: midX, y: py, w: midW, h: 96, cx: midX + midW / 2, cy: py + 48 };
      if (showManifold) {
        const my = pos.pump.y + pos.pump.h + 20;
        pos.manifold = { x: midX, y: my, w: midW, h: 88, cx: midX + midW / 2, cy: my + 44 };
      }
    }

    const roomX = 738;
    const roomW = 322;
    const roomStep = (svgH - 28) / rightCount;
    const roomPos = roomNodes.map((rm, idx) => {
      const h = Math.min(102, Math.max(78, roomStep - 8));
      const y = 14 + idx * roomStep + (roomStep - h) / 2;
      return { rm, x: roomX, y, w: roomW, h, cy: y + h / 2 };
    });

    const pipes = [];
    const pipePills = [];
    const bezier = (x1, y1, x2, y2) => {
      const mx = (x1 + x2) / 2;
      return `M ${x1} ${y1} C ${mx} ${y1}, ${mx} ${y2}, ${x2} ${y2}`;
    };
    const addPipe = (d, color, active, slow, ttTitle, ttRows, reverse = false, passive = false) => {
      const cls = active
        ? (reverse ? "scada-flow-rev" : (slow ? "scada-flow-slow" : "scada-flow"))
        : (passive ? "scada-flow-passive" : "");
      const baseStroke = active ? color : (passive ? "#d97706" : "#334155");
      const baseWidth = active ? 5 : (passive ? 3.0 : 2.6);
      const baseOp = active ? 0.30 : (passive ? 0.24 : 0.45);
      pipes.push(`
        <g>
          <path d="${d}" fill="none" stroke="${baseStroke}" stroke-width="${baseWidth}" stroke-linecap="round" opacity="${baseOp}"/>
          ${active ? `<path d="${d}" fill="none" stroke="${color}" stroke-width="3.2" stroke-linecap="round" class="${cls}"/>` : ""}
          ${(!active && passive) ? `<path d="${d}" fill="none" stroke="#f59e0b" stroke-width="1.8" stroke-linecap="round" class="${cls}"/>` : ""}
          <path d="${d}" class="scada-pipe-hit" ${ttAttr(ttTitle, ttRows)}/>
        </g>`);
    };
    const addPipePill = (cx, cy, text, color) => {
      const w = Math.max(54, text.length * 6.5 + 14);
      pipePills.push(`
        <g pointer-events="none">
          <rect x="${cx - w / 2}" y="${cy - 9.5}" width="${w}" height="19" rx="9.5" fill="#0b1220" stroke="${color}" stroke-width="1.2"/>
          <text x="${cx}" y="${cy + 3.5}" text-anchor="middle" fill="#f8fafc" font-size="10" font-weight="700">${esc(text)}</text>
        </g>`);
    };

    const hydronicColor = isCool ? "#38bdf8" : (s.buffer_overheat ? "#ef4444" : "#f97316");
    const hydronicActive = Boolean(s.pump_running || s.fancoil_active || s.a2w?.active || s.gas?.active);
    const pvActive = Number(s.pv_watts || 0) >= 100;
    const elecSrc = s.electric_power_source?.active ? s.electric_power_source.source : null;
    const elecBackup = s.electric_power_source?.backup || null;
    const battCharging = Boolean(hasBatt && (s.battery_charging || s.battery_state === "charging"));
    const battW = (s.battery_power_watts !== null && s.battery_power_watts !== undefined)
      ? Math.round(Number(s.battery_power_watts))
      : null;
    const battEst = Boolean(s.battery_power_estimated);
    const battSupplying = Boolean(
      hasBatt && !battCharging && (
        s.battery_heating_active
        || s.battery_state === "discharging"
        || elecSrc === "electric_battery"
        || (elecSrc === "electric_pv_partial" && elecBackup === "battery")
      )
    );
    const betaInfo = s.dc_inverter_beta || {};
    const betaEnabled = Boolean(betaInfo.enabled);
    const betaDevs = betaInfo.devices || {};
    const betaGatePf = Boolean(betaEnabled && betaInfo.show_power_flow);
    const isAcVisActive = (eid, d) => {
      if (!d) return false;
      if (d.active_cooling) return true;
      if (!d.active_heating) return false;
      if (betaGatePf && d.type === "ac" && betaDevs[eid] && betaDevs[eid].confidence !== "calibrating") {
        return Boolean(betaDevs[eid].active_estimated);
      }
      return true;
    };
    const acElectricActive = Boolean(
      Object.entries(devsMap).some(([eid, d]) => d.type === "ac" && isAcVisActive(eid, d))
      || (!betaGatePf && s.electric_power_source?.active)
      || Object.values(devsMap).some((d) => d.type === "direct_electric" && d.active_heating)
    );
    const acPowerColor = elecSrc === "electric_pv_free"
      ? "#facc15"
      : (elecSrc === "electric_pv_partial"
          ? "#a3e635"
          : (battSupplying
              ? "#38bdf8"
              : (elecSrc === "electric_grid"
                  ? "#f43f5e"
                  : (s.pure_pv_active ? "#facc15" : (isCool ? "#0ea5e9" : "#818cf8")))));

    if (pos.solar_elec && pos.elec_hub) {
      const x1 = pos.solar_elec.x + pos.solar_elec.w;
      const y1 = pos.solar_elec.cy;
      const x2 = pos.elec_hub.x;
      const y2 = pos.elec_hub.cy;
      const pCol = (elecSrc === "electric_pv_free" || s.pure_pv_active)
        ? "#facc15"
        : (elecSrc === "electric_pv_partial"
            ? "#a3e635"
            : (battSupplying ? "#38bdf8" : "#4ade80"));
      addPipe(
        bezier(x1, y1, x2, y2),
        pCol,
        pvActive || battSupplying,
        false,
        this.t("scada.pipe_pv_flow"),
        [
          ["PV", `${Math.round(s.pv_watts || 0)} W`],
          hasBatt ? [this.t("scada.node_battery"), `${Math.round(s.soc || 0)}%${battSupplying ? ` (${this.t("scada.state_running")})` : ""}`] : null,
          [this.t("scada.tt_load"), `${Math.round(s.load_watts || 0)} W`],
          [this.t("scada.tt_pv_cov"), `${s.pv_coverage_pct ?? 0}%`],
          [this.t("scada.tt_pv_stage"), `${s.pure_pv_stage ?? 0}`],
        ]
      );
      if (pvActive && battSupplying) {
        addPipePill((x1 + x2) / 2, (y1 + y2) / 2, `☀ ${Math.round(s.pv_watts || 0)}W + 🔋`, "#a3e635");
      } else if (pvActive) {
        addPipePill((x1 + x2) / 2, (y1 + y2) / 2, `☀ ${Math.round(s.pv_watts || 0)}W`, "#facc15");
      } else if (battSupplying) {
        addPipePill((x1 + x2) / 2, (y1 + y2) / 2, `🔋 ${Math.round(s.soc || 0)}%`, "#38bdf8");
      }
    }
    if (pos.solar_thermal) {
      const stCoup = cfg.solar_thermal_coupling || "main_buffer";
      const stTarget = (stCoup === "main_buffer" && pos.buffer) ? pos.buffer : pos.pump;
      if (stTarget) {
        addPipe(
          bezier(pos.solar_thermal.x + pos.solar_thermal.w, pos.solar_thermal.cy, stTarget.x, stTarget.cy - 14),
          "#fb923c",
          Boolean(s.solar_thermal?.active),
          true,
          this.t("scada.pipe_st_flow"),
          [
            ["ΔT", s.solar_thermal?.delta_t != null ? `${s.solar_thermal.delta_t} °C` : "—"],
            ["Bekötés", stCoup],
          ]
        );
      }
    }
    if (pos.buffer && pos.pump) {
      const bx2 = pos.buffer.x + pos.buffer.w;
      const px1 = pos.pump.x;
      const fy1 = pos.buffer.cy - 16;
      const fy2 = pos.pump.cy - 14;
      const ry1 = pos.pump.cy + 16;
      const ry2 = pos.buffer.cy + 18;
      addPipe(
        bezier(bx2, fy1, px1, fy2),
        hydronicColor,
        hydronicActive,
        false,
        this.t("scada.pipe_hydronic_flow"),
        [
          ["Puffer", s.buffer_temp != null ? `${f1(s.buffer_temp)} °C` : "—"],
          s.flow_temp != null ? [this.t("scada.tt_flow_temp"), `${f1(s.flow_temp)} °C`] : null,
          [this.t("scada.pipe_hydronic_return"), s.return_temp != null ? `${f1(s.return_temp)} °C` : "—"],
          s.hydronic_delta_t != null ? [this.t("scada.tt_loop_dt"), `${s.hydronic_delta_t} °C`] : null,
          s.heat_exchanger_drop != null ? [this.t("scada.tt_coil_drop"), `${s.heat_exchanger_drop} °C`] : null,
          [this.t("scada.tt_buf_trend"), `${s.buffer_trend || "—"} (${s.buffer_rate_c_per_h ?? 0} °C/h)`],
        ]
      );
      addPipe(
        bezier(px1, ry1, bx2, ry2),
        isCool ? "#0284c7" : "#3b82f6",
        hydronicActive,
        true,
        this.t("scada.pipe_hydronic_return"),
        [
          [this.t("scada.pipe_hydronic_return"), s.return_temp != null ? `${f1(s.return_temp)} °C` : "—"],
          ["Min.", `${cfg.return_min_temp ?? 30} °C`],
        ]
      );
      const supplyShown = s.flow_temp != null ? s.flow_temp : s.buffer_temp;
      if (supplyShown != null) {
        addPipePill((bx2 + px1) / 2, (fy1 + fy2) / 2, `↗ ${f1(supplyShown)}°C`, hydronicActive ? hydronicColor : "#475569");
      }
      if (s.return_temp != null) {
        addPipePill((bx2 + px1) / 2, (ry1 + ry2) / 2, `↩ ${f1(s.return_temp)}°C`, hydronicActive ? "#3b82f6" : "#475569");
      }
    }
    if (pos.pump && pos.manifold) {
      addPipe(
        `M ${pos.pump.cx} ${pos.pump.y + pos.pump.h} L ${pos.manifold.cx} ${pos.manifold.y}`,
        hydronicColor,
        hydronicActive,
        false,
        this.t("scada.node_manifold"),
        [
          [this.t("scada.tt_circuits_open"), `${circuits.filter((c) => c.active).length} / ${circuits.length}`],
        ]
      );
    }
    if (pos.a2w) {
      const a2wCoup = cfg.a2w_coupling || "direct";
      const a2wTarget = (a2wCoup === "main_buffer" && pos.buffer) ? pos.buffer : pos.pump;
      if (a2wTarget) {
        addPipe(
          bezier(pos.a2w.x + pos.a2w.w, pos.a2w.cy, a2wTarget.x, a2wTarget.cy + 6),
          isCool ? "#38bdf8" : (s.mode === "a2w_pv_buffer_heating" ? "#facc15" : "#fb7185"),
          Boolean(s.a2w?.active),
          false,
          this.t("scada.pipe_a2w_flow"),
          [
            ["Bekötés", a2wCoup],
            [this.t("scada.tt_wc_target"), smart.weather_comp_target != null ? `${smart.weather_comp_target} °C` : "—"],
            [this.t("scada.tt_dew_point"), s.indoor_dew_point != null ? `${s.indoor_dew_point} °C / min ${s.safe_min_cool_flow ?? "—"} °C` : "—"],
          ]
        );
      }
    }
    if (pos.gas) {
      const gasCoup = cfg.gas_coupling || "direct";
      const gasTarget = (gasCoup === "main_buffer" && pos.buffer) ? pos.buffer : pos.pump;
      if (gasTarget) {
        addPipe(
          bezier(pos.gas.x + pos.gas.w, pos.gas.cy, gasTarget.x, gasTarget.cy + 16),
          "#ef4444",
          Boolean(s.gas?.active),
          false,
          this.t("scada.pipe_gas_flow"),
          [
            ["Bekötés", gasCoup],
            [this.t("scada.tt_wc_target"), smart.weather_comp_target != null ? `${smart.weather_comp_target} °C` : "—"],
          ]
        );
      }
    }

    const hydroSourceNode = pos.manifold || pos.pump;
    roomPos.forEach((rp) => {
      const rDevIds = rp.rm.devices || [];
      const rDevs = rDevIds.map((id) => devsMap[id]).filter(Boolean);
      const hasRoomHydro = rDevs.some((d) => d.type === "fancoil");
      const hasRoomAc = rDevs.some((d) => d.type === "ac" || d.type === "direct_electric");
      const hydroDevs = rDevs.filter((d) => d.type === "fancoil");
      const hydroOn = hydroDevs.some((d) => !d.hydronic_valve_closed && (d.active_heating || d.active_cooling));
      const hydroValveClosed = Boolean(hydroDevs.length && hydroDevs.every((d) => d.hydronic_valve_closed));
      const passiveFlow = Boolean(
        hydronicActive
        && !isCool
        && !hydroOn
        && !hydroValveClosed
        && (
          rp.rm.passive_flow
          || hydroDevs.some((d) => d.thermal_state === "passive_flow" || d.hydronic_flow_open)
          || (!hasRoomHydro && !hasRoomAc && rp.rm.passive_warming)
        )
      );
      const acOn = rDevIds.some((id) => {
        const d = devsMap[id];
        if (!d) return false;
        if (d.type === "direct_electric") return Boolean(d.active_heating);
        if (d.type === "ac") return isAcVisActive(id, d);
        return false;
      });

      if (hydroSourceNode && (hasRoomHydro || (!hasRoomAc && hasHydronic))) {
        const pipeStateLbl = (hydroOn && hydronicActive)
          ? this.t("scada.thermal_state_active")
          : (hydroValveClosed
              ? this.t("scada.thermal_state_valve_closed")
              : (passiveFlow ? this.t("scada.thermal_state_passive_flow") : this.t("scada.state_idle")));
        addPipe(
          bezier(hydroSourceNode.x + hydroSourceNode.w, hydroSourceNode.cy, rp.x, rp.cy + (hasRoomAc ? 14 : 0)),
          hydronicColor,
          Boolean(hydroOn && hydronicActive),
          false,
          `${this.t("scada.pipe_hydronic_flow")} → ${rp.rm.name}`,
          [
            [this.t("scada.tt_thermal_state"), pipeStateLbl],
            ["Szoba", rp.rm.room_temp != null ? `${f1(rp.rm.room_temp)} °C` : "—"],
            ["Cél", rp.rm.effective_target != null ? `${rp.rm.effective_target} °C` : "—"],
          ],
          false,
          passiveFlow
        );
      }
      if (pos.elec_hub && hasRoomAc) {
        addPipe(
          bezier(pos.elec_hub.x + pos.elec_hub.w, pos.elec_hub.cy, rp.x, rp.cy - (hasRoomHydro ? 14 : 0)),
          acPowerColor,
          acOn,
          false,
          `${this.t("scada.pipe_ac_power")} → ${rp.rm.name}`,
          [
            ["Forrás", this._scadaLabelForTag(elecSrc || s.mode)],
            ["Cél", rp.rm.effective_target != null ? `${rp.rm.effective_target} °C` : "—"],
          ]
        );
      }
    });

    const nodes = [];

    // 1. SOLAR PV PANEL + 48V LFP BATTERY TOWER
    if (pos.solar_elec) {
      const p = pos.solar_elec;
      const soc = Math.max(0, Math.min(100, Number(s.soc || 0)));
      const battLocked = hasBatt && !s.battery_can_discharge && !battSupplying;
      const segs = Math.round(soc / 20);
      const pvBorder = (s.pure_pv_active || elecSrc === "electric_pv_free")
        ? "#facc15"
        : (elecSrc === "electric_pv_partial"
            ? "#a3e635"
            : (battCharging ? "#22c55e" : (battSupplying ? "#38bdf8" : (battLocked ? "#f59e0b" : "#334155"))));
      const battStateTxt = battCharging
        ? this.t("scada.state_charging")
        : (battSupplying
            ? this.t("scada.state_discharging")
            : (battLocked ? this.t("scada.state_locked") : this.t("scada.state_ready")));
      const battStroke = battCharging ? "#22c55e" : (battLocked && !battSupplying ? "#f59e0b" : "#38bdf8");
      const battTextCol = battCharging ? "#4ade80" : (battLocked && !battSupplying ? "#fbbf24" : "#38bdf8");
      const battPwrLabel = (battCharging && battW != null && battW > 0)
        ? ` ⚡+${Math.abs(battW)}W`
        : (battSupplying && battW != null && Math.abs(battW) >= 50)
          ? ` −${Math.abs(battW)}W`
          : "";
      const battPwrTt = (battW != null && Math.abs(battW) >= 50)
        ? `${battW > 0 ? "+" : "−"}${Math.abs(battW)} W (${battStateTxt}${battEst ? ` · ${this.t("scada.estimated_short")}` : ""})`
        : battStateTxt;
      const tt = ttAttr(`${this.t("scada.node_pv")} & ${this.t("scada.node_battery")}`, [
        ["PV", `${Math.round(s.pv_watts || 0)} W`],
        [this.t("scada.tt_load"), `${Math.round(s.load_watts || 0)} W`],
        [this.t("scada.tt_pv_cov"), `${s.pv_coverage_pct ?? 0}%`],
        ["PV előrejelzés", smart.pv_forecast_watts != null ? `${Math.round(smart.pv_forecast_watts)} W` : "—"],
        hasBatt ? ["Akku SOC", `${soc.toFixed(0)}% (${battStateTxt})`] : null,
        hasBatt ? [this.t("scada.tt_batt_power"), battPwrTt] : null,
        hasBatt ? [this.t("scada.tt_soc_band"), `${s.soc_stop_percent ?? 21}% → ${s.soc_start_percent ?? 35}%`] : null,
      ]);
      nodes.push(`
        <g class="scada-node" data-scada-open="solar" ${tt}>
          <rect x="${p.x}" y="${p.y}" width="${p.w}" height="${p.h}" rx="12" fill="#0f172a" stroke="${pvBorder}" stroke-width="2"/>
          <!-- Perspective Photovoltaic Solar Panel Array -->
          ${pvActive ? `
            <circle cx="${p.x + 22}" cy="${p.y + 18}" r="6.5" fill="#facc15" class="scada-pulse"/>
            <g stroke="#fde047" stroke-width="1.3" stroke-linecap="round" class="scada-pulse">
              <line x1="${p.x + 22}" y1="${p.y + 8}" x2="${p.x + 22}" y2="${p.y + 5}"/>
              <line x1="${p.x + 12}" y1="${p.y + 18}" x2="${p.x + 9}" y2="${p.y + 18}"/>
              <line x1="${p.x + 15}" y1="${p.y + 11}" x2="${p.x + 13}" y2="${p.y + 9}"/>
              <line x1="${p.x + 29}" y1="${p.y + 11}" x2="${p.x + 31}" y2="${p.y + 9}"/>
            </g>
          ` : `<circle cx="${p.x + 22}" cy="${p.y + 18}" r="5.5" fill="#475569"/>`}
          <polygon points="${p.x + 24},${p.y + 20} ${p.x + 76},${p.y + 20} ${p.x + 68},${p.y + 49} ${p.x + 14},${p.y + 49}" fill="${pvActive ? "#1d4ed8" : "#1e293b"}" stroke="${pvActive ? "#93c5fd" : "#64748b"}" stroke-width="1.6" stroke-linejoin="round"/>
          <line x1="${p.x + 41}" y1="${p.y + 20}" x2="${p.x + 32}" y2="${p.y + 49}" stroke="${pvActive ? "#60a5fa" : "#475569"}" stroke-width="1"/>
          <line x1="${p.x + 59}" y1="${p.y + 20}" x2="${p.x + 50}" y2="${p.y + 49}" stroke="${pvActive ? "#60a5fa" : "#475569"}" stroke-width="1"/>
          <line x1="${p.x + 19}" y1="${p.y + 34}" x2="${p.x + 72}" y2="${p.y + 34}" stroke="${pvActive ? "#60a5fa" : "#475569"}" stroke-width="1"/>
          <text x="${p.x + 88}" y="${p.y + 26}" fill="#94a3b8" font-size="11" font-weight="600">${esc(this.t("scada.node_pv"))}</text>
          <text x="${p.x + 88}" y="${p.y + 46}" fill="#f8fafc" font-size="18" font-weight="800">${Math.round(s.pv_watts || 0)} W</text>
          ${hasBatt ? (() => {
            const bx = p.x + 19;
            const by = p.y + 65;
            const bw = 52;
            const bh = 20;
            const socPct = Math.max(0, Math.min(100, Number(soc || 0)));
            const socW = Math.max(socPct > 0 ? 2 : 0, Math.round((socPct / 100) * bw * 10) / 10);
            const boltCx = bx + bw / 2;
            const boltCy = by + bh / 2;
            return `
            <!-- 48V LFP Battery Module (proportional smartphone-style level & charging animation) -->
            <defs>
              <clipPath id="hh-batt-inner-clip">
                <rect x="${bx}" y="${by}" width="${bw}" height="${bh}" rx="2.5"/>
              </clipPath>
              <linearGradient id="hh-batt-sheen" x1="0" y1="0" x2="1" y2="0">
                <stop offset="0%" stop-color="#ffffff" stop-opacity="0"/>
                <stop offset="50%" stop-color="#dcfce7" stop-opacity="0.55"/>
                <stop offset="100%" stop-color="#ffffff" stop-opacity="0"/>
              </linearGradient>
            </defs>
            <rect x="${p.x + 16}" y="${p.y + 62}" width="58" height="26" rx="4" fill="#0f172a" stroke="${battStroke}" stroke-width="1.7"/>
            <rect x="${p.x + 74}" y="${p.y + 69}" width="4.5" height="12" rx="1.5" fill="${battStroke}"/>
            <g clip-path="url(#hh-batt-inner-clip)">
              <rect x="${bx}" y="${by}" width="${bw}" height="${bh}" fill="#0f172a"/>
              <!-- Proportional solid base fill matching exact SOC% -->
              <rect x="${bx}" y="${by}" width="${socW}" height="${bh}" fill="${battStroke}"/>
              ${battCharging ? `
                <!-- Smartphone-style animated charge fill growing from current SOC% up to 100% -->
                <rect x="${bx}" y="${by}" width="${socW}" height="${bh}" fill="#4ade80" opacity="0.65">
                  <animate attributeName="width" values="${socW};${bw};${bw}" keyTimes="0;0.78;1" dur="2.1s" repeatCount="indefinite"/>
                  <animate attributeName="opacity" values="0.72;0.34;0" keyTimes="0;0.78;1" dur="2.1s" repeatCount="indefinite"/>
                </rect>
                <!-- Sweeping highlight sheen -->
                <rect x="${bx - 16}" y="${by}" width="16" height="${bh}" fill="url(#hh-batt-sheen)">
                  <animate attributeName="x" values="${bx - 16};${bx + bw + 4}" dur="2.1s" repeatCount="indefinite"/>
                </rect>
              ` : (battSupplying && socW > 4 ? `
                <!-- Subtle right-to-left discharge flow inside proportional level -->
                <rect x="${bx}" y="${by}" width="14" height="${bh}" fill="#bae6fd" opacity="0.35">
                  <animate attributeName="x" values="${bx + socW};${bx - 14}" dur="2.2s" repeatCount="indefinite"/>
                </rect>
              ` : "")}
              <!-- Subtle 20% scale dividers -->
              ${[1, 2, 3, 4].map((t) => `<line x1="${bx + (bw * t) / 5}" y1="${by}" x2="${bx + (bw * t) / 5}" y2="${by + bh}" stroke="#0f172a" stroke-width="1.2" opacity="0.55"/>`).join("")}
            </g>
            ${battCharging ? `
              <!-- Crisp charging bolt overlay -->
              <path d="M ${boltCx + 1.5} ${boltCy - 7} L ${boltCx - 4.5} ${boltCy + 0.8} L ${boltCx - 0.5} ${boltCy + 0.8} L ${boltCx - 1.8} ${boltCy + 7} L ${boltCx + 4.5} ${boltCy - 0.8} L ${boltCx + 0.5} ${boltCy - 0.8} Z" fill="#fef08a" stroke="#0f172a" stroke-width="1.0" stroke-linejoin="round"/>
            ` : ""}
            <text x="${p.x + 88}" y="${p.y + 73}" fill="${battCharging ? "#86efac" : "#94a3b8"}" font-size="10.5" font-weight="600">${esc(this.t("scada.node_battery"))}${battCharging ? ` · ${esc(this.t("scada.state_charging"))}` : ""}</text>
            <text x="${p.x + 88}" y="${p.y + 91}" fill="${battTextCol}" font-size="${battPwrLabel ? "13.5" : "15.5"}" font-weight="800">${socPct.toFixed(0)}%${battPwrLabel}${battLocked ? " 🔒" : ""}</text>
          `;
          })() : `
            <text x="${p.x + 88}" y="${p.y + 76}" fill="#94a3b8" font-size="11.5">${esc(this.t("scada.tt_pv_cov"))}: <tspan fill="#f8fafc" font-weight="700">${s.pv_coverage_pct ?? 0}%</tspan></text>
          `}
        </g>`);
    }

    // 2. STRATIFIED BUFFER TANK WITH DOMED CAPS, FEET & INTERNAL HEAT-EXCHANGER COIL
    if (pos.buffer) {
      const p = pos.buffer;
      const bt = s.buffer_temp;
      const warm = bt != null && bt >= Number(cfg.buffer_min_temp ?? 40);
      const topCol = s.buffer_overheat ? "#ef4444" : (warm ? "#f97316" : "#3b82f6");
      const midCol = s.buffer_overheat ? "#f97316" : (warm ? "#fb923c" : "#2563eb");
      const botCol = warm ? "#1d4ed8" : "#1e3a8a";
      const trendIcon = s.buffer_trend === "rising" ? "↗" : (s.buffer_trend === "cooling" ? "↘" : "→");
      const tt = ttAttr(this.t("scada.node_buffer"), [
        ["Puffer", bt != null ? `${bt} °C` : "—"],
        ["Min / Vész", `${cfg.buffer_min_temp ?? 40} °C / ${cfg.buffer_max_safety_temp ?? 80} °C`],
        [this.t("scada.tt_buf_trend"), `${trendIcon} ${s.buffer_rate_c_per_h ?? 0} °C/h`],
        s.flow_temp != null ? [this.t("scada.tt_flow_temp"), `${f1(s.flow_temp)} °C`] : null,
        ["Visszatérő", s.return_temp != null ? `${f1(s.return_temp)} °C` : "—"],
        s.heat_exchanger_drop != null ? [this.t("scada.tt_coil_drop"), `${f1(s.heat_exchanger_drop)} °C${s.pump_eco?.hx_drop_c != null ? ` (tanult: ${f1(s.pump_eco.hx_drop_c)} °C)` : ""}`] : null,
        s.pump_eco?.depletion_latched ? [this.t("scada.tt_buf_viability"), this.t("scada.viability_latched")] : null,
      ]);
      nodes.push(`
        <g class="scada-node" data-scada-open="buffer" ${tt}>
          <defs>
            <linearGradient id="hhBufGrad" x1="0" y1="0" x2="0" y2="1">
              <stop offset="0%" stop-color="${topCol}"/>
              <stop offset="48%" stop-color="${midCol}"/>
              <stop offset="100%" stop-color="${botCol}"/>
            </linearGradient>
          </defs>
          <rect x="${p.x}" y="${p.y}" width="${p.w}" height="${p.h}" rx="12" fill="#0f172a" stroke="${s.buffer_overheat ? "#ef4444" : (warm ? "#f97316" : "#334155")}" stroke-width="${s.buffer_overheat ? 3 : 2}" class="${s.buffer_overheat ? "scada-pulse" : ""}"/>
          <!-- Tank Standing Feet & Pipe Stubs -->
          <line x1="${p.x + 28}" y1="${p.y + 90}" x2="${p.x + 24}" y2="${p.y + 97}" stroke="#64748b" stroke-width="3" stroke-linecap="round"/>
          <line x1="${p.x + 56}" y1="${p.y + 90}" x2="${p.x + 60}" y2="${p.y + 97}" stroke="#64748b" stroke-width="3" stroke-linecap="round"/>
          <line x1="${p.x + 66}" y1="${p.y + 28}" x2="${p.x + 76}" y2="${p.y + 28}" stroke="${topCol}" stroke-width="3.2" stroke-linecap="round"/>
          <line x1="${p.x + 66}" y1="${p.y + 74}" x2="${p.x + 76}" y2="${p.y + 74}" stroke="#3b82f6" stroke-width="3.2" stroke-linecap="round"/>
          <!-- Insulated Cylinder Body -->
          <rect x="${p.x + 18}" y="${p.y + 10}" width="48" height="82" rx="18" fill="url(#hhBufGrad)" stroke="#cbd5e1" stroke-width="1.8"/>
          <!-- Internal Spiral Heat-Exchanger Coil -->
          <path d="M ${p.x + 66} ${p.y + 28} H ${p.x + 30} C ${p.x + 24} ${p.y + 28}, ${p.x + 24} ${p.y + 39}, ${p.x + 30} ${p.y + 39} H ${p.x + 54} C ${p.x + 60} ${p.y + 39}, ${p.x + 60} ${p.y + 50}, ${p.x + 54} ${p.y + 50} H ${p.x + 30} C ${p.x + 24} ${p.y + 50}, ${p.x + 24} ${p.y + 61}, ${p.x + 30} ${p.y + 61} H ${p.x + 54} C ${p.x + 60} ${p.y + 61}, ${p.x + 60} ${p.y + 74}, ${p.x + 54} ${p.y + 74} H ${p.x + 66}" fill="none" stroke="rgba(255,255,255,0.78)" stroke-width="2" stroke-linecap="round"/>
          <!-- Side Thermometer Dial -->
          <circle cx="${p.x + 18}" cy="${p.y + 34}" r="6" fill="#0f172a" stroke="#e2e8f0" stroke-width="1.3"/>
          <line x1="${p.x + 18}" y1="${p.y + 34}" x2="${p.x + 21}" y2="${p.y + 31}" stroke="${topCol}" stroke-width="1.4" stroke-linecap="round"/>
          <text x="${p.x + 86}" y="${p.y + 30}" fill="#94a3b8" font-size="11.5" font-weight="600">${esc(this.t("scada.node_buffer"))}</text>
          <text x="${p.x + 86}" y="${p.y + 59}" fill="#f8fafc" font-size="23" font-weight="800">${bt != null ? `${f1(bt)}°C` : "—"}</text>
          <text x="${p.x + 86}" y="${p.y + 82}" fill="${s.buffer_overheat ? "#f87171" : (s.buffer_trend === "rising" ? "#fb923c" : "#94a3b8")}" font-size="11.5" font-weight="600">${s.buffer_overheat ? esc(this.t("scada.state_overheat")) : `${trendIcon} ${s.buffer_rate_c_per_h ?? 0} °C/h`}</text>
        </g>`);
    }

    // 3. SOLAR THERMAL VACUUM-TUBE / ROOF COLLECTOR
    if (pos.solar_thermal) {
      const p = pos.solar_thermal;
      const stOn = Boolean(s.solar_thermal?.active);
      const stFault = Boolean(sFaults.solar_thermal);
      const stCol = stFault ? "#ef4444" : (stOn ? "#fb923c" : "#64748b");
      const tt = ttAttr(this.t("scada.node_solar_thermal"), [
        ["ΔT", s.solar_thermal?.delta_t != null ? `${s.solar_thermal.delta_t} °C` : "—"],
        ["Bekötés", cfg.solar_thermal_coupling || "main_buffer"],
      ]);
      nodes.push(`
        <g class="scada-node" data-scada-open="sources" ${tt}>
          <rect x="${p.x}" y="${p.y}" width="${p.w}" height="${p.h}" rx="12" fill="#0f172a" stroke="${stFault ? "#ef4444" : (stOn ? "#fb923c" : "#334155")}" stroke-width="2"/>
          <!-- Sloped Vacuum Tube Solar Thermal Collector -->
          <rect x="${p.x + 22}" y="${p.y + 18}" width="50" height="8" rx="3" fill="#b45309" stroke="#f59e0b" stroke-width="1.2"/>
          ${[0, 1, 2, 3, 4].map((k) => `
            <line x1="${p.x + 28 + k * 9.5}" y1="${p.y + 26}" x2="${p.x + 18 + k * 9.5}" y2="${p.y + 84}" stroke="${stCol}" stroke-width="5" stroke-linecap="round"/>
            <line x1="${p.x + 28 + k * 9.5}" y1="${p.y + 26}" x2="${p.x + 18 + k * 9.5}" y2="${p.y + 84}" stroke="${stOn ? "#fde047" : "#334155"}" stroke-width="1.4" stroke-linecap="round"/>
          `).join("")}
          <text x="${p.x + 86}" y="${p.y + 32}" fill="#94a3b8" font-size="11.5" font-weight="600">${esc(this.t("scada.node_solar_thermal"))}</text>
          <text x="${p.x + 86}" y="${p.y + 58}" fill="#f8fafc" font-size="19" font-weight="800">${s.solar_thermal?.delta_t != null ? `Δ${s.solar_thermal.delta_t}°C` : (stOn ? "ON" : "OFF")}</text>
          <text x="${p.x + 86}" y="${p.y + 80}" fill="${stCol}" font-size="11.5" font-weight="600">${esc(stFault ? this.t("scada.state_fault") : this.t(stOn ? "scada.state_running" : "scada.state_idle"))}</text>
        </g>`);
    }

    // 4. AIR-TO-WATER (A2W) MONOBLOCK HEAT PUMP OUTDOOR UNIT
    if (pos.a2w) {
      const p = pos.a2w;
      const a2wOn = Boolean(s.a2w?.active);
      const defrost = Boolean(s.a2w?.defrosting);
      const a2wFault = Boolean(sFaults.a2w);
      const pvBoost = s.mode === "a2w_pv_buffer_heating";
      const stLbl = a2wFault ? this.t("scada.state_fault") : (defrost ? this.t("scada.state_defrost") : (pvBoost ? this.t("scada.state_pv_boost") : (a2wOn ? (isCool ? this.t("scada.state_cooling") : this.t("scada.state_running")) : this.t("scada.state_idle"))));
      const accent = a2wFault ? "#ef4444" : (defrost ? "#38bdf8" : (pvBoost ? "#facc15" : (a2wOn ? (isCool ? "#0ea5e9" : "#fb7185") : "#334155")));
      const fanCol = a2wOn ? accent : "#64748b";
      const tt = ttAttr(this.t("scada.node_a2w"), [
        ["Állapot", stLbl],
        ["Bekötés", cfg.a2w_coupling || "direct"],
        [this.t("scada.tt_wc_target"), smart.weather_comp_target != null ? `${smart.weather_comp_target} °C` : `${cfg.a2w_buffer_target_temp ?? 45} °C`],
        [this.t("scada.tt_dew_point"), s.indoor_dew_point != null ? `${s.indoor_dew_point} °C / min ${s.safe_min_cool_flow ?? "—"} °C` : "—"],
      ]);
      const fx = p.x + 36, fy = p.y + 50;
      nodes.push(`
        <g class="scada-node" data-scada-open="sources" ${tt}>
          <rect x="${p.x}" y="${p.y}" width="${p.w}" height="${p.h}" rx="12" fill="#0f172a" stroke="${accent}" stroke-width="2"/>
          <!-- Outdoor Monoblock Heat Pump Casing & Mounting Feet -->
          <rect x="${p.x + 14}" y="${p.y + 18}" width="64" height="62" rx="6" fill="#1e293b" stroke="${a2wOn ? accent : "#64748b"}" stroke-width="1.6"/>
          <rect x="${p.x + 20}" y="${p.y + 80}" width="10" height="5" rx="1" fill="#64748b"/>
          <rect x="${p.x + 62}" y="${p.y + 80}" width="10" height="5" rx="1" fill="#64748b"/>
          <!-- Right Control Louver Panel -->
          <line x1="${p.x + 62}" y1="${p.y + 28}" x2="${p.x + 73}" y2="${p.y + 28}" stroke="#64748b" stroke-width="1.6" stroke-linecap="round"/>
          <line x1="${p.x + 62}" y1="${p.y + 35}" x2="${p.x + 73}" y2="${p.y + 35}" stroke="#64748b" stroke-width="1.6" stroke-linecap="round"/>
          <line x1="${p.x + 62}" y1="${p.y + 42}" x2="${p.x + 73}" y2="${p.y + 42}" stroke="#64748b" stroke-width="1.6" stroke-linecap="round"/>
          <circle cx="${p.x + 68}" cy="${p.y + 66}" r="3" fill="${a2wFault ? "#ef4444" : (a2wOn ? "#4ade80" : "#475569")}"/>
          <!-- Recessed Circular Fan Shroud & 3-Blade Aerodynamic Fan -->
          <circle cx="${fx}" cy="${fy}" r="19" fill="#0f172a" stroke="${fanCol}" stroke-width="1.6"/>
          <g class="${a2wOn ? "scada-spin" : ""}">
            <path d="M ${fx} ${fy} C ${fx - 6} ${fy - 10}, ${fx + 6} ${fy - 17}, ${fx + 9} ${fy - 12} C ${fx + 10} ${fy - 6}, ${fx + 4} ${fy - 2}, ${fx} ${fy} Z" fill="${fanCol}"/>
            <path d="M ${fx} ${fy} C ${fx + 12} ${fy - 2}, ${fx + 14} ${fy + 10}, ${fx + 7} ${fy + 13} C ${fx + 2} ${fy + 13}, ${fx + 1} ${fy + 5}, ${fx} ${fy} Z" fill="${fanCol}"/>
            <path d="M ${fx} ${fy} C ${fx - 5} ${fy + 12}, ${fx - 16} ${fy + 7}, ${fx - 15} ${fy} C ${fx - 13} ${fy - 5}, ${fx - 5} ${fy - 2}, ${fx} ${fy} Z" fill="${fanCol}"/>
          </g>
          <circle cx="${fx}" cy="${fy}" r="4" fill="#cbd5e1"/>
          <text x="${p.x + 88}" y="${p.y + 32}" fill="#94a3b8" font-size="11.5" font-weight="600">${esc(this.t("scada.node_a2w"))}</text>
          <text x="${p.x + 88}" y="${p.y + 57}" fill="#f8fafc" font-size="16" font-weight="800">${esc(stLbl)}</text>
          <text x="${p.x + 88}" y="${p.y + 79}" fill="#94a3b8" font-size="11">${smart.weather_comp_target != null ? `📈 ${smart.weather_comp_target}°C` : ""}</text>
        </g>`);
    }

    // 5. WALL-HUNG CONDENSING GAS BOILER WITH CHIMNEY & BURNER WINDOW
    if (pos.gas) {
      const p = pos.gas;
      const gasOn = Boolean(s.gas?.active);
      const gasFault = Boolean(sFaults.gas);
      const gBorder = gasFault ? "#ef4444" : (gasOn ? "#ef4444" : "#334155");
      const tt = ttAttr(this.t("scada.node_gas"), [
        ["Állapot", gasFault ? this.t("scada.state_fault") : this.t(gasOn ? "scada.state_running" : "scada.state_idle")],
        ["Bekötés", cfg.gas_coupling || "direct"],
        [this.t("scada.tt_wc_target"), smart.weather_comp_target != null ? `${smart.weather_comp_target} °C` : "—"],
      ]);
      nodes.push(`
        <g class="scada-node" data-scada-open="sources" ${tt}>
          <rect x="${p.x}" y="${p.y}" width="${p.w}" height="${p.h}" rx="12" fill="#0f172a" stroke="${gBorder}" stroke-width="2"/>
          <!-- Coaxial Flue Chimney -->
          <rect x="${p.x + 38}" y="${p.y + 8}" width="12" height="12" rx="2" fill="#475569" stroke="#94a3b8" stroke-width="1.2"/>
          <!-- Wall-Hung Boiler Cabinet -->
          <rect x="${p.x + 20}" y="${p.y + 19}" width="48" height="64" rx="6" fill="#1e293b" stroke="${gasOn ? "#f87171" : "#94a3b8"}" stroke-width="1.7"/>
          <!-- Bottom Pipe Stubs -->
          <line x1="${p.x + 30}" y1="${p.y + 83}" x2="${p.x + 30}" y2="${p.y + 93}" stroke="#ef4444" stroke-width="2.6"/>
          <line x1="${p.x + 44}" y1="${p.y + 83}" x2="${p.x + 44}" y2="${p.y + 93}" stroke="#facc15" stroke-width="2.4"/>
          <line x1="${p.x + 58}" y1="${p.y + 83}" x2="${p.x + 58}" y2="${p.y + 93}" stroke="#3b82f6" stroke-width="2.6"/>
          <!-- Combustion Flame Viewing Window -->
          <rect x="${p.x + 28}" y="${p.y + 27}" width="32" height="32" rx="5" fill="#090d16" stroke="#475569" stroke-width="1.2"/>
          <g class="${gasOn ? "scada-flame" : ""}">
            <path d="M ${p.x + 44} ${p.y + 32} C ${p.x + 52} ${p.y + 42} ${p.x + 53} ${p.y + 54} ${p.x + 44} ${p.y + 56} C ${p.x + 35} ${p.y + 54} ${p.x + 36} ${p.y + 42} ${p.x + 44} ${p.y + 32} Z" fill="${gasOn ? "#ef4444" : "#334155"}"/>
            <path d="M ${p.x + 44} ${p.y + 41} C ${p.x + 49} ${p.y + 47} ${p.x + 49} ${p.y + 54} ${p.x + 44} ${p.y + 55} C ${p.x + 39} ${p.y + 54} ${p.x + 39} ${p.y + 47} ${p.x + 44} ${p.y + 41} Z" fill="${gasOn ? "#38bdf8" : "#475569"}"/>
          </g>
          <!-- Boiler Control Bar & Pressure Gauge -->
          <circle cx="${p.x + 34}" cy="${p.y + 71}" r="4.5" fill="#0f172a" stroke="#94a3b8" stroke-width="1.1"/>
          <rect x="${p.x + 44}" y="${p.y + 68}" width="16" height="6" rx="2" fill="${gasOn ? "#4ade80" : "#334155"}"/>
          <text x="${p.x + 86}" y="${p.y + 34}" fill="#94a3b8" font-size="11.5" font-weight="600">${esc(this.t("scada.node_gas"))}</text>
          <text x="${p.x + 86}" y="${p.y + 59}" fill="#f8fafc" font-size="17" font-weight="800">${esc(gasFault ? this.t("scada.state_fault") : this.t(gasOn ? "scada.state_running" : "scada.state_idle"))}</text>
          <text x="${p.x + 86}" y="${p.y + 80}" fill="#94a3b8" font-size="11">${smart.weather_comp_target != null ? `📈 ${smart.weather_comp_target}°C` : ""}</text>
        </g>`);
    }

    // 6. HYBRID INVERTER & HOUSE LOAD HUB
    if (pos.elec_hub) {
      const p = pos.elec_hub;
      const tt = ttAttr(this.t("scada.node_inverter"), [
        [this.t("scada.tt_load"), `${Math.round(s.load_watts || 0)} W`],
        [this.t("scada.tt_pv_cov"), `${s.pv_coverage_pct ?? 0}%`],
        [this.t("scada.tt_pv_stage"), `${s.pure_pv_stage ?? 0}`],
      ]);
      nodes.push(`
        <g class="scada-node" data-scada-open="solar" ${tt}>
          <rect x="${p.x}" y="${p.y}" width="${p.w}" height="${p.h}" rx="12" fill="#0f172a" stroke="${acElectricActive ? acPowerColor : "#334155"}" stroke-width="2"/>
          <!-- Wall-Mounted Hybrid Inverter Box with Top Heatsink Fins & LCD Screen -->
          ${[0, 1, 2, 3, 4].map((k) => `<line x1="${p.x + 20 + k * 7}" y1="${p.y + 11}" x2="${p.x + 20 + k * 7}" y2="${p.y + 17}" stroke="#64748b" stroke-width="2" stroke-linecap="round"/>`).join("")}
          <rect x="${p.x + 15}" y="${p.y + 16}" width="38" height="56" rx="5" fill="#1e293b" stroke="${acElectricActive ? acPowerColor : "#94a3b8"}" stroke-width="1.6"/>
          <rect x="${p.x + 21}" y="${p.y + 23}" width="26" height="16" rx="2.5" fill="#0c4a6e" stroke="#38bdf8" stroke-width="1"/>
          <path d="M ${p.x + 25} ${p.y + 31} Q ${p.x + 29} ${p.y + 26} ${p.x + 34} ${p.y + 31} T ${p.x + 43} ${p.y + 31}" fill="none" stroke="#38bdf8" stroke-width="1.4"/>
          <path d="M ${p.x + 36} ${p.y + 45} L ${p.x + 29} ${p.y + 56} H ${p.x + 34} L ${p.x + 31} ${p.y + 65} L ${p.x + 40} ${p.y + 53} H ${p.x + 35} Z" fill="${pvActive ? "#facc15" : (battSupplying ? "#38bdf8" : (elecSrc === "electric_grid" ? "#f43f5e" : "#94a3b8"))}"/>
          <circle cx="${p.x + 22}" cy="${p.y + 63}" r="2.2" fill="${pvActive || acElectricActive || battSupplying ? "#4ade80" : "#475569"}"/>
          <text x="${p.x + 64}" y="${p.y + 28}" fill="#94a3b8" font-size="11" font-weight="600">${esc(this.t("scada.node_inverter"))}</text>
          <text x="${p.x + 64}" y="${p.y + 52}" fill="#f8fafc" font-size="18" font-weight="800">${Math.round(s.load_watts || 0)} W</text>
          <text x="${p.x + 64}" y="${p.y + 72}" fill="${s.pure_pv_active || elecSrc === "electric_pv_free" ? "#facc15" : (elecSrc === "electric_pv_partial" ? "#a3e635" : (battSupplying ? "#38bdf8" : (elecSrc === "electric_grid" ? "#f43f5e" : "#94a3b8")))}" font-size="11" font-weight="600">${s.pure_pv_active ? `☀ PV #${s.pure_pv_stage}` : (elecSrc === "electric_pv_partial" ? `☀ ${s.pv_coverage_pct ?? 0}% PV` : (battSupplying ? `🔋 ${esc(this.t("scada.src_battery"))} ${Math.round(s.soc || 0)}%` : (elecSrc === "electric_grid" ? `⚡ ${esc(this.t("scada.src_grid"))}` : `${s.pv_coverage_pct ?? 0}% PV`)))}</text>
        </g>`);
    }

    // 7. CENTRIFUGAL CIRCULATION PUMP WITH VOLUTE HOUSING & CURVED IMPELLER
    if (pos.pump) {
      const p = pos.pump;
      const ecoParked = eco.enabled && (eco.state === "eco_standby" || eco.state === "min_off_hold");
      const pumpOn = Boolean(s.pump_running);
      const openCircs = circuits.filter((c) => c.active).length;
      const pumpSub = sFaults.buffer
        ? this.t("scada.state_fault")
        : eco.depletion_latched
        ? `🧊 ${this.t("scada.state_depletion_latch")}`
        : (s.hydronic_priming || eco.state === "pipe_priming")
        ? `🔥 ${this.t("scada.state_pipe_priming")}`
        : ecoParked
        ? `🍃 ${this.t("scada.state_eco_parked")}`
        : (eco.state === "preheat" ? `⏱ ${this.t("scada.state_preheat")}` : (pumpOn ? this.t("scada.state_running") : this.t("scada.state_idle")));
      const ringCol = sFaults.buffer ? "#ef4444" : (s.hydronic_priming ? "#f59e0b" : (ecoParked ? "#4ade80" : (pumpOn ? hydronicColor : "#475569")));
      const tt = ttAttr(this.t("scada.node_pump"), [
        ["Állapot", pumpSub],
        s.flow_temp != null ? [this.t("scada.tt_flow_temp"), `${f1(s.flow_temp)} °C`] : null,
        [this.t("scada.pipe_hydronic_return"), s.return_temp != null ? `${f1(s.return_temp)} °C` : "—"],
        eco.enabled ? [this.t("scada.tt_eco_adaptive"), `k=${f1(eco.k_factor)} · 72ó: ${eco.learned_samples ?? 0} minta${eco.outdoor_delta_t != null ? ` · ΔT ${f1(eco.outdoor_delta_t)} °C` : ""}`] : null,
        eco.enabled ? [this.t("scada.tt_eco_saved"), `${eco.saved_min_today ?? 0} p ma / ${eco.saved_min_total ?? 0} p össz`] : null,
        (eco.enabled && (eco.saved_kwh_total > 0 || eco.saved_kwh_today > 0)) ? [this.t("scada.tt_eco_saved_heat"), `${f1(eco.saved_kwh_today)} / ${f1(eco.saved_kwh_total)} kWh${eco.saved_buf_c_total != null ? ` (~${f1(eco.saved_buf_c_today)}/${f1(eco.saved_buf_c_total)} °C)` : ""}`] : null,
        circuits.length ? [this.t("scada.tt_circuits_open"), `${openCircs} / ${circuits.length}`] : null,
      ]);
      const pcx = p.x + 38, pcy = p.y + 48;
      nodes.push(`
        <g class="scada-node" data-scada-open="pump" ${tt}>
          <rect x="${p.x}" y="${p.y}" width="${p.w}" height="${p.h}" rx="12" fill="#0f172a" stroke="${ringCol}" stroke-width="2"/>
          <!-- Volute Flanges (Inlet Left / Discharge Right) -->
          <rect x="${p.x + 11}" y="${pcy - 7}" width="10" height="14" rx="2" fill="#334155" stroke="#94a3b8" stroke-width="1.2"/>
          <rect x="${p.x + 55}" y="${pcy - 18}" width="10" height="12" rx="2" fill="#334155" stroke="#94a3b8" stroke-width="1.2"/>
          <!-- Centrifugal Pump Volute Snail Body -->
          <circle cx="${pcx}" cy="${pcy}" r="22" fill="#1e293b" stroke="${ringCol}" stroke-width="2.2"/>
          <circle cx="${pcx}" cy="${pcy}" r="16" fill="#0f172a" stroke="#334155" stroke-width="1"/>
          <!-- 4 Curved Centrifugal Impeller Vanes -->
          <g class="${pumpOn ? "scada-spin" : ""}" stroke="${pumpOn ? ringCol : "#64748b"}" stroke-width="2.6" stroke-linecap="round" fill="none">
            <path d="M ${pcx} ${pcy} Q ${pcx + 7} ${pcy - 6} ${pcx + 2} ${pcy - 13}"/>
            <path d="M ${pcx} ${pcy} Q ${pcx + 6} ${pcy + 7} ${pcx + 13} ${pcy + 2}"/>
            <path d="M ${pcx} ${pcy} Q ${pcx - 7} ${pcy + 6} ${pcx - 2} ${pcy + 13}"/>
            <path d="M ${pcx} ${pcy} Q ${pcx - 6} ${pcy - 7} ${pcx - 13} ${pcy - 2}"/>
          </g>
          <circle cx="${pcx}" cy="${pcy}" r="4.2" fill="#e2e8f0"/>
          <text x="${p.x + 72}" y="${p.y + 28}" fill="#94a3b8" font-size="11" font-weight="600">${esc(this.t("scada.node_pump"))}</text>
          <text x="${p.x + 72}" y="${p.y + 52}" fill="#f8fafc" font-size="14" font-weight="800">${esc(pumpSub)}</text>
          <text x="${p.x + 72}" y="${p.y + 75}" fill="#94a3b8" font-size="11">${s.flow_temp != null ? `↗${f1(s.flow_temp)}° ` : ""}${s.return_temp != null ? `↩${f1(s.return_temp)}°` : ""}${circuits.length ? ` · ${openCircs}/${circuits.length}` : ""}</text>
        </g>`);
    }

    // 8. VISUAL MANIFOLD COLLECTOR BAR (OSZTÓ-GYŰJTŐ) WHEN CIRCUITS ARE CONFIGURED
    if (pos.manifold) {
      const m = pos.manifold;
      const nC = circuits.length;
      const barX = m.x + 16;
      const barW = m.w - 32;
      const stepX = barW / Math.max(1, nC);
      const portElems = circuits.map((c, idx) => {
        const px = barX + stepX * idx + stepX / 2;
        const hasDevs = Array.isArray(c.devices) && c.devices.length > 0;
        const isCapped = (!hasDevs && !c.control_entity);
        const isUnvalvedOpen = Boolean(c.enabled && !c.control_entity && hasDevs);
        const cOn = Boolean((c.active || isUnvalvedOpen) && hydronicActive && !isCapped && c.enabled);
        const portCol = isCapped ? "#475569" : (!c.enabled ? "#475569" : (c.isolated_for_cooling ? "#f59e0b" : (cOn ? hydronicColor : "#64748b")));
        const cStatus = isCapped
          ? this.t("scada.manifold_capped")
          : (!c.enabled
            ? this.t("off")
            : (!c.control_entity ? this.t("scada.manifold_passive") : (c.active ? this.t("live.circuit_open") : this.t("live.circuit_closed"))));
        const ctt = ttAttr(`${c.name}`, [
          ["Állapot", cStatus],
          c.flow_temp != null ? [this.t("scada.tt_flow_temp"), `${f1(c.flow_temp)} °C`] : null,
          c.return_temp != null ? [this.t("scada.pipe_hydronic_return"), `${f1(c.return_temp)} °C`] : null,
          c.delta_t != null ? [this.t("scada.tt_loop_dt"), `${f1(c.delta_t)} °C`] : null,
          c.devices?.length ? ["Hőleadók", c.devices.map((id) => this._devName(id)).join(", ")] : null,
        ]);
        return `
          <g class="scada-node" ${ctt}>
            ${isCapped ? `
              <!-- Capped / Plugged Spare Port -->
              <line x1="${px}" y1="${m.y + 38}" x2="${px}" y2="${m.y + 52}" stroke="#475569" stroke-width="2.4"/>
              <line x1="${px - 5}" y1="${m.y + 52}" x2="${px + 5}" y2="${m.y + 52}" stroke="#94a3b8" stroke-width="2.5" stroke-linecap="round"/>
            ` : `
              <!-- Active / Open Loop Port -->
              <line x1="${px}" y1="${m.y + 38}" x2="${px}" y2="${m.y + 64}" stroke="${portCol}" stroke-width="${cOn ? 3.2 : 2.2}"/>
              <circle cx="${px}" cy="${m.y + 51}" r="4" fill="${cOn ? portCol : "#0f172a"}" stroke="${portCol}" stroke-width="1.5"/>
            `}
            <text x="${px}" y="${m.y + 78}" text-anchor="middle" fill="${isCapped ? "#64748b" : "#cbd5e1"}" font-size="9" font-weight="700">${idx + 1}</text>
          </g>`;
      }).join("");
      nodes.push(`
        <g>
          <rect x="${m.x}" y="${m.y}" width="${m.w}" height="${m.h}" rx="12" fill="#0f172a" stroke="#334155" stroke-width="1.6"/>
          <text x="${m.x + 14}" y="${m.y + 18}" fill="#94a3b8" font-size="10.5" font-weight="700">${esc(this.t("scada.node_manifold"))} (${nC})</text>
          <!-- Supply (Hot) & Return (Cool) Collector Bars -->
          <rect x="${barX}" y="${m.y + 28}" width="${barW}" height="8" rx="4" fill="${hydronicActive ? hydronicColor : "#475569"}"/>
          <rect x="${barX}" y="${m.y + 62}" width="${barW}" height="6" rx="3" fill="${hydronicActive ? "#3b82f6" : "#334155"}"/>
          ${portElems}
        </g>`);
    }

    // 9. ROOM CARDS WITH CRISP VECTOR EMITTER ILLUSTRATIONS (FANCOIL / RADIATOR / FLOOR / CEILING / SPLIT AC)
    roomPos.forEach((rp) => {
      const rm = rp.rm;
      const rDevIds = rm.devices || [];
      const rDevs = rDevIds.map((id) => {
        const d = devsMap[id];
        if (!d) return null;
        if (betaGatePf && d.type === "ac" && betaDevs[id] && betaDevs[id].confidence !== "calibrating") {
          return { ...d, active_heating: Boolean(betaDevs[id].active_estimated) };
        }
        return d;
      }).filter(Boolean);
      const rmActiveFromDevs = rDevs.some((d) => d.active_heating);
      const isActiveHeat = Boolean((betaGatePf && rDevIds.some((id) => betaDevs[id])) ? rmActiveFromDevs : rm.active_heating);
      const isActiveCool = Boolean(rm.active_cooling);
      const rmThermalState = rm.thermal_state || (isActiveCool ? "cooling" : (isActiveHeat ? "active" : (rm.passive_warming && hydronicActive && !isCool ? "passive_flow" : "idle")));
      const isPassiveFlow = Boolean(!isActiveHeat && !isActiveCool && (rmThermalState === "passive_flow" || rm.passive_flow));
      const isInertia = Boolean(!isActiveHeat && !isActiveCool && !isPassiveFlow && (rmThermalState === "inertia" || rm.thermal_inertia));
      const isValveClosed = Boolean(!isActiveHeat && !isActiveCool && (rmThermalState === "valve_closed" || rm.hydronic_valve_closed));
      const roomPassiveMode = isPassiveFlow ? "passive_flow" : (isInertia ? "inertia" : "");
      const roomPgas = Array.isArray(rm.passive_gas_convectors) ? rm.passive_gas_convectors : [];
      const hasPgasWarn = Boolean(rm.passive_gas_warning || roomPgas.some((pg) => pg.unmonitored || pg.missing_indicator));
      const winPaused = rDevs.some((d) => d.window_paused);
      const borderCol = hasPgasWarn
        ? "#f59e0b"
        : (winPaused
            ? "#64748b"
            : (rm.boost_active
                ? "#fb923c"
                : (isActiveCool
                    ? "#38bdf8"
                    : (isActiveHeat
                        ? "#f97316"
                        : ((isPassiveFlow || isInertia) ? "rgba(217,119,6,0.65)" : "#334155")))));
      const smBadges = this._scadaRoomSmartBadges(rm);

      const badgeW = 54;
      const badgeH = 38;
      const badgeGap = 6;
      const pgasBadges = roomPgas.map((pg) => ({
        type: "gas_convector",
        emitter_type: pg.emitter_type || "gas_convector",
        active_heating: Boolean(pg.active_heating && !pg.unmonitored),
        active_cooling: false,
        unmonitored: Boolean(pg.unmonitored || pg.missing_indicator),
        missing_indicator: Boolean(pg.missing_indicator),
      }));
      const shownDevs = [...rDevs, ...pgasBadges].slice(0, 3);
      let emitterSvg = "";
      if (shownDevs.length) {
        const totalW = shownDevs.length * badgeW + (shownDevs.length - 1) * badgeGap;
        const startBx = rp.x + rp.w - 12 - totalW;
        const startBy = rp.y + rp.h - badgeH - 10;
        emitterSvg = shownDevs.map((d, k) =>
          this._renderScadaEmitterBadge(d, startBx + k * (badgeW + badgeGap), startBy, badgeW, badgeH, isCool, roomPassiveMode)
        ).join("");
      } else {
        // Monitor-only room (e.g. dumb radiator + thermometer)
        const mx = rp.x + rp.w - 84;
        const my = rp.y + rp.h - 36;
        emitterSvg = `
          <g>
            <rect x="${mx}" y="${my}" width="72" height="24" rx="6" fill="rgba(30,41,59,0.85)" stroke="#334155" stroke-width="1"/>
            <text x="${mx + 36}" y="${my + 15.5}" text-anchor="middle" fill="#94a3b8" font-size="9.5" font-weight="600">🌡 ${esc(this.t("scada.emitter_monitor"))}</text>
          </g>`;
      }

      const sm = rm.smart || {};
      const tt = ttAttr(rm.name, [
        ["Hőmérséklet / Cél", `${rm.room_temp != null ? `${f1(rm.room_temp)} °C` : "—"} → ${rm.effective_target != null ? `${f1(rm.effective_target)} °C` : "—"}`],
        rm.room_humidity != null ? ["Páratartalom / Harmatpont", `${this._f0(rm.room_humidity)}% / ${rm.dew_point != null ? f1(rm.dew_point) : "—"} °C`] : null,
        [this.t("scada.tt_thermal_state"), this.t(`scada.thermal_state_${rmThermalState}`)],
        (isInertia || rm.inertia_overshoot_c > 0 || rm.learned_overshoot_c > 0)
          ? [this.t("scada.tt_inertia"), `+${f1(rm.inertia_overshoot_c || 0)} °C${rm.learned_overshoot_c > 0 ? ` (tanult: +${f1(rm.learned_overshoot_c)} °C)` : ""}`]
          : null,
        rm.active_heat_source_names?.length ? ["Aktív forrás", rm.active_heat_source_names.join(", ")] : null,
        sm.heat_rate ? [this.t("scada.tt_room_rates"), `+${sm.heat_rate} / -${sm.cool_rate} °C/h`] : null,
        smBadges.length ? ["Okos spórolás", smBadges.join(" · ")] : null,
        winPaused ? ["Ablak", "Nyitva (szünet)"] : null,
        hasPgasWarn ? ["⚠ Figyelmeztetés", this.t("scada.pgas_warn_short")] : null,
        ...(() => {
          if (!betaEnabled) return [];
          const bList = rDevIds.map((id) => betaDevs[id]).filter((b) => b && b.state !== "off");
          if (!bList.length) return [];
          const b0 = bList[0];
          const parts = [];
          if (b0.state === "calibrating") parts.push(this.t("help.beta_state_calibrating"));
          else if (b0.state === "standby") parts.push(this.t("help.beta_state_standby"));
          else parts.push(this.t("help.beta_state_heating"));
          if (b0.raw_modulation_pct != null) parts.push(`~${b0.raw_modulation_pct}%`);
          if (b0.raw_estimated_watts != null) parts.push(`~${Math.round(b0.raw_estimated_watts)} W`);
          parts.push(`SCOP ~${b0.scop_est ?? "—"}`);
          return [[`🧪 ${this.t("help.beta_title")}`, `${parts.join(" · ")} (${this.t(`help.beta_conf_${b0.confidence || "low"}`)})`]];
        })(),
      ]);

      const rmBetaPill = (() => {
        if (!betaEnabled || (!betaInfo.show_pct && !betaInfo.show_watts)) return null;
        const bList = rDevIds.map((id) => betaDevs[id]).filter((b) => b && b.state !== "off");
        if (!bList.length) return null;
        const b = bList.find((x) => x.active_estimated) || bList[0];
        if (b.state === "calibrating") return { text: `🧪 ${this.t("help.beta_cal_short")}`, col: "#a78bfa" };
        if (b.state === "standby") {
          const stParts = [];
          if (betaInfo.show_pct) stParts.push("~0%");
          if (betaInfo.show_watts && b.raw_estimated_watts > 0) stParts.push(`~${Math.round(b.raw_estimated_watts)}W`);
          return { text: `🧪 ${stParts.join(" · ") || this.t("help.beta_standby_short")}`, col: "#94a3b8" };
        }
        const parts = [];
        if (betaInfo.show_pct && b.modulation_pct != null) parts.push(`~${b.modulation_pct}%`);
        if (betaInfo.show_watts && b.estimated_watts != null) parts.push(`~${Math.round(b.estimated_watts)}W`);
        if (!parts.length) return null;
        return { text: `🧪 ${parts.join(" · ")}`, col: b.confidence === "low" ? "#fbbf24" : "#c084fc" };
      })();

      nodes.push(`
        <g class="scada-node" data-scada-open="room:${esc(rm.id)}" ${tt}>
          <rect x="${rp.x}" y="${rp.y}" width="${rp.w}" height="${rp.h}" rx="12" fill="#0f172a" stroke="${borderCol}" stroke-width="${(hasPgasWarn || isActiveHeat || isActiveCool || rm.boost_active) ? 2.2 : 1.5}" ${hasPgasWarn ? 'stroke-dasharray="6,3"' : ((isPassiveFlow || isInertia) ? 'stroke-dasharray="5,3"' : "")}/>
          <text x="${rp.x + 14}" y="${rp.y + 23}" fill="#e2e8f0" font-size="13.5" font-weight="700">${esc(rm.name)}${hasPgasWarn ? " ⚠️" : ""}${winPaused ? " 🪟" : ""}${rm.manual_override_active ? " ✋" : ""}${rm.boost_active ? " 🚀" : ""}</text>
          ${rmBetaPill
            ? `<text x="${rp.x + rp.w - 12}" y="${rp.y + 22}" text-anchor="end" fill="${rmBetaPill.col}" font-size="10" font-weight="700">${esc(rmBetaPill.text)}${smBadges.length ? ` · ${esc(smBadges[0])}` : ""}</text>`
            : (smBadges.length
                ? `<text x="${rp.x + rp.w - 12}" y="${rp.y + 22}" text-anchor="end" fill="#4ade80" font-size="10" font-weight="700">${esc(smBadges[0])}</text>`
                : (isPassiveFlow
                    ? `<text x="${rp.x + rp.w - 12}" y="${rp.y + 22}" text-anchor="end" fill="#fbbf24" font-size="9.5" font-weight="700">~ ${esc(this.t("scada.thermal_state_passive_short"))}</text>`
                    : (isInertia
                        ? `<text x="${rp.x + rp.w - 12}" y="${rp.y + 22}" text-anchor="end" fill="#fcd34d" font-size="9.5" font-weight="700">〰 ${esc(this.t("scada.thermal_state_inertia_short"))}</text>`
                        : (isValveClosed
                            ? `<text x="${rp.x + rp.w - 12}" y="${rp.y + 22}" text-anchor="end" fill="#94a3b8" font-size="9.5" font-weight="700">⊗ ${esc(this.t("scada.thermal_state_valve_closed_short"))}</text>`
                            : ""))))}
          <text x="${rp.x + 14}" y="${rp.y + 56}" fill="#f8fafc" font-size="21" font-weight="800">${rm.room_temp != null ? `${f1(rm.room_temp)}°C` : "—"}</text>
          <text x="${rp.x + 14}" y="${rp.y + 76}" fill="${isActiveCool ? "#38bdf8" : "#fb923c"}" font-size="12.5" font-weight="700">→ ${rm.effective_target != null ? `${rm.effective_target}°C` : "—"}${rm.room_humidity != null ? `  💧${Math.round(rm.room_humidity)}%` : ""}</text>
          ${emitterSvg}
        </g>`);
    });

    return `
      <svg class="scada-svg" viewBox="0 0 ${svgW} ${svgH}" xmlns="http://www.w3.org/2000/svg">
        ${pipes.join("")}
        ${pipePills.join("")}
        ${nodes.join("")}
      </svg>`;
  }

  _renderScadaDrawer(s) {
    const target = this._scadaDrawer;
    if (!target) return "";
    const c = this._configDraft || this._data?.config || {};
    const numF = (key, def, min, max, step) => `
      <label>${esc(this.t(`settings.${key}`))}
        <input type="number" data-cfg-num="${esc(key)}" min="${min}" max="${max}" step="${step}" value="${c[key] ?? def}">
      </label>`;
    const boolF = (key, def) => `
      <label class="inline-check">
        <input type="checkbox" data-cfg-bool="${esc(key)}" ${(c[key] ?? def) ? "checked" : ""}>
        <span>${esc(this.t(`settings.${key}`))}</span>
      </label>`;

    let title = "";
    let body = "";
    let isRoom = false;
    let openCat = "sources";

    if (target.startsWith("room:")) {
      isRoom = true;
      const rid = target.slice(5);
      const rm = (s.rooms || {})[rid];
      if (!rm) return "";
      title = `🏠 ${rm.name}`;
      const curT = Number(rm.effective_target ?? 21.0);
      const sm = rm.smart || {};
      const smBadges = this._scadaRoomSmartBadges(rm);
      const roomPgas = Array.isArray(rm.passive_gas_convectors) ? rm.passive_gas_convectors : [];
      const badPgas = roomPgas.filter((pg) => pg.unmonitored || pg.missing_indicator);
      const okPgas = roomPgas.filter((pg) => !pg.unmonitored && !pg.missing_indicator);
      const pgasWarnBox = badPgas.length ? `
        <div class="card card-err" style="margin:0;padding:12px 14px;border:1px solid #ef4444;background:rgba(239,68,68,0.12)">
          <div style="font-weight:800;font-size:13.5px;color:#fca5a5;margin-bottom:6px">⚠️ ${esc(this.t("scada.drawer_pgas_err_title"))}</div>
          <ul style="margin:0 0 10px 0;padding-left:18px;font-size:12.5px;line-height:1.45">
            ${badPgas.map((pg) => `<li><strong>${esc(pg.name)}</strong>: ${esc(pg.missing_indicator ? this.t("scada.drawer_pgas_missing_msg") : this.t("scada.drawer_pgas_unavail_msg", { sensor: pg.indicator_entity }))}</li>`).join("")}
          </ul>
          <button type="button" class="btn btn-warn btn-sm" id="btn-drawer-open-devices">🔧 ${esc(this.t("scada.drawer_pgas_fix_btn"))}</button>
        </div>` : "";
      const pgasOkBox = okPgas.length ? `
        <div class="stat" style="font-size:12.5px;line-height:1.5">
          <strong>🔥 ${esc(this.t("devices.pgas_title"))}</strong><br>
          ${okPgas.map((pg) => {
            const valTxt = pg.indicator_type === "pump" ? this.t("devices.pgas_follow_pump_short") : (pg.indicator_type === "binary" ? (pg.active_heating ? this.t("on") : this.t("off")) : (pg.indicator_value != null ? `${pg.indicator_value} °C` : "—"));
            return `<div>${esc(pg.name)}: <strong>${esc(pg.active_heating ? this.t("scada.state_running") : this.t("scada.state_idle"))}</strong> (${esc(valTxt)})</div>`;
          }).join("")}
        </div>` : "";
      body = `
        ${pgasWarnBox}
        <div class="stat">
          <div style="font-size:12px;opacity:.75">${esc(this.t("scada.drawer_room_target"))}</div>
          <div class="row" style="justify-content:space-between;align-items:center;margin-top:8px">
            <button type="button" class="btn" id="btn-drawer-room-minus" data-room-id="${esc(rid)}" data-cur="${curT}">− 0.5°C</button>
            <strong style="font-size:24px">${curT.toFixed(1)} °C</strong>
            <button type="button" class="btn" id="btn-drawer-room-plus" data-room-id="${esc(rid)}" data-cur="${curT}">+ 0.5°C</button>
          </div>
        </div>
        <div class="row" style="gap:8px;flex-wrap:wrap">
          <button type="button" class="btn ${rm.room_boost_active ? "btn-warn" : "btn-primary"}" data-room-boost="${esc(rid)}" data-room-boost-on="${rm.room_boost_active ? "1" : "0"}">
            ${esc(this.t(rm.room_boost_active ? "scada.drawer_room_boost_cancel" : "scada.drawer_room_boost"))}
          </button>
          ${rm.manual_override_active ? `<button type="button" class="btn" id="btn-drawer-room-clear-ov" data-room-id="${esc(rid)}">${esc(this.t("scada.drawer_room_clear_ov"))}</button>` : ""}
        </div>
        <div class="stat" style="font-size:12.5px;line-height:1.5">
          <strong>${esc(this.t("scada.drawer_room_smart_info"))}</strong><br>
          ${esc(this.t("scada.tt_room_rates"))}: <strong>+${sm.heat_rate ?? 1.2} / -${sm.cool_rate ?? 0.4} °C/h</strong> (${sm.heat_samples ?? 0}/${sm.cool_samples ?? 0})<br>
          ${smBadges.length ? `<strong>${esc(smBadges.join(" · "))}</strong>` : ""}
        </div>
        ${pgasOkBox}
        ${(() => {
          const auxRoomDevs = (rm.devices || [])
            .map((eid) => ({ entity_id: eid, ...(s.devices?.[eid] || {}) }))
            .filter((d) => d.type === "direct_electric" || d.type === "gas_convector");
          if (!auxRoomDevs.length) return "";
          return `
            <div class="stat" style="font-size:12.5px;display:flex;flex-direction:column;gap:8px">
              <strong>⚡ ${esc(this.t("scada.drawer_aux_heaters_title"))}</strong>
              ${auxRoomDevs.map((d) => {
                const isOn = Boolean(d.active_heating || d.hvac_mode === "on" || d.hvac_mode === "heat" || d.hvac_mode === "heat_cool" || d.hvac_mode === "auto");
                const stages = Array.isArray(d.power_stages) ? d.power_stages : [];
                const activeStg = d.manual_override_stage_watts || d.active_stage_watts || (stages.length ? stages[stages.length - 1] : d.power_watts);
                return `
                  <div style="padding:8px;border-radius:8px;border:1px solid var(--divider-color,#334155);background:rgba(148,163,184,0.06)">
                    <div class="row" style="justify-content:space-between;align-items:center;gap:6px">
                      <div>
                        <strong>${esc(d.friendly_name || d.entity_id)}</strong>
                        ${d.frost_only ? `<span class="badge badge-muted" style="margin-left:4px;font-size:10px">❄ ${esc(this.t("devices.frost_only_short"))}</span>` : ""}
                      </div>
                      <button type="button" class="btn btn-sm ${isOn ? "btn-warn" : "btn-ok"}" data-drawer-aux-toggle="${esc(d.entity_id)}" data-drawer-aux-on="${isOn ? "1" : "0"}">
                        ⏻ ${esc(isOn ? this.t("off") : this.t("on"))}
                      </button>
                    </div>
                    ${stages.length > 1 ? `
                      <div class="row" style="gap:4px;margin-top:6px;flex-wrap:wrap">
                        ${stages.map((w) => `
                          <button type="button" class="pill ${isOn && Number(activeStg) === Number(w) ? "active" : ""}" style="padding:3px 8px;font-size:11px" data-drawer-aux-stage="${esc(d.entity_id)}" data-drawer-aux-w="${w}">${w} W</button>
                        `).join("")}
                      </div>
                    ` : ""}
                    ${d.manual_override_active ? `
                      <div class="row" style="justify-content:space-between;align-items:center;margin-top:6px;font-size:11px;opacity:.85">
                        <span>✋ ${esc(this.t("scada.drawer_aux_manual_rem", { min: d.manual_override_remaining_min || 0 }))}</span>
                        <button type="button" class="btn btn-sm" style="padding:2px 7px;font-size:11px" data-drawer-aux-clr="${esc(d.entity_id)}">✕</button>
                      </div>
                    ` : ""}
                  </div>`;
              }).join("")}
            </div>`;
        })()}`;
    } else if (target === "buffer") {
      title = `🪵 ${this.t("scada.node_buffer")}`;
      openCat = "sources";
      body = `
        <div class="grid-form">
          ${numF("buffer_min_temp", 40.0, 25, 65, 0.5)}
          ${numF("buffer_max_safety_temp", 80.0, 60, 95, 1.0)}
          ${numF("return_min_temp", 30.0, 20, 50, 0.5)}
          ${numF("fire_reminder_buffer_temp", 45.0, 35, 65, 1.0)}
        </div>
        ${boolF("fire_reminder_enabled", true)}`;
    } else if (target === "pump") {
      title = `⚙️ ${this.t("scada.node_pump")} & Pump Eco`;
      openCat = "sources";
      body = `
        ${boolF("pump_auto_shutoff", false)}
        ${boolF("pump_eco_enabled", false)}
        <div class="grid-form">
          ${numF("pump_eco_preheat_min", 10, 1, 60, 1)}
          ${numF("pump_eco_min_run_min", 10, 2, 60, 1)}
          ${numF("pump_eco_min_off_min", 15, 2, 60, 1)}
          ${numF("pump_eco_overrun_min", 2, 0, 15, 1)}
        </div>`;
    } else if (target === "solar") {
      title = `☀️ ${this.t("scada.node_pv")} & ${this.t("scada.node_battery")}`;
      openCat = "solar";
      body = `
        <div class="grid-form">
          ${numF("pv_coverage_percent", 100, 40, 150, 5)}
          ${numF("ac_unit_watts", 700, 200, 3500, 50)}
          ${numF("soc_start_percent", 35, 20, 98, 1)}
          ${numF("soc_stop_percent", 30, 10, 90, 1)}
        </div>
        ${boolF("buffer_priority_over_battery", true)}
        ${boolF("pv_allow_partial_staging", true)}
        ${boolF("pv_wait_battery_recharge", true)}
        ${c.battery_power_sensor ? boolF("battery_power_invert_sign", false) : ""}
        ${boolF("solar_pause_min_outdoor_enabled", true)}`;
    } else {
      title = `🔥 ${this.t("settings_v2.cat_sources")}`;
      openCat = "sources";
      body = `
        <div class="grid-form">
          ${c.has_a2w_heatpump ? numF("a2w_bivalent_temp", -5, -20, 10, 0.5) : ""}
          ${c.has_a2w_heatpump ? numF("a2w_buffer_target_temp", 45, 30, 60, 0.5) : ""}
          ${c.has_a2w_heatpump ? numF("a2w_pv_boost_delta", 5, 0, 15, 0.5) : ""}
          ${c.has_gas_boiler ? numF("gas_buffer_min_temp", 45, 30, 70, 0.5) : ""}
          ${c.has_gas_boiler ? numF("gas_buffer_max_temp", 55, 35, 80, 0.5) : ""}
        </div>`;
    }

    return `
      <div class="drawer-bg" id="scada-drawer-bg">
        <div class="drawer-panel">
          <div class="row" style="justify-content:space-between;align-items:center">
            <h2 style="margin:0;font-size:17px">${esc(title)}</h2>
            <button type="button" class="btn btn-sm" id="btn-close-scada-drawer">✕</button>
          </div>
          ${body}
          <div class="row" style="justify-content:space-between;margin-top:auto;padding-top:12px;border-top:1px solid var(--divider-color,#333)">
            ${!isRoom ? `
              <button type="button" class="btn btn-sm" id="btn-drawer-open-settings" data-cat="${esc(openCat)}">${esc(this.t("scada.drawer_open_full_settings"))}</button>
              <button type="button" class="btn btn-ok" id="btn-drawer-save-cfg">${esc(this.t("scada.drawer_save_close"))}</button>
            ` : `
              <span></span>
              <button type="button" class="btn" id="btn-close-scada-drawer-2">${esc(this.t("scada.drawer_close"))}</button>
            `}
          </div>
        </div>
      </div>`;
  }

  _renderLive(s) {
    if (this._liveViewMode === "classic") {
      return `
        <div class="row" style="justify-content:flex-end;margin-bottom:10px">
          <button type="button" class="pill" data-live-view="scada">${esc(this.t("scada.view_scada"))}</button>
          <button type="button" class="pill active" data-live-view="classic">${esc(this.t("scada.view_classic"))}</button>
        </div>
        ${this._renderLiveClassic(s)}`;
    }
    const modeLabel = this.t(`modes.${s.mode || "standby"}`);
    const reasonLabel = this.t(`reasons.${s.mode_reason || "no_heating_demand"}`);
    return `
      ${Object.keys(s.source_faults || {}).length ? `
        <div class="card card-err" style="padding:10px 14px;margin-bottom:12px">
          <div class="row" style="justify-content:space-between;align-items:center;gap:10px;flex-wrap:wrap">
            <div>
              <strong>⚠ ${esc(this.t("scada.fault_banner_title"))}</strong>
              <div style="font-size:12px;opacity:.9;margin-top:3px">
                ${Object.values(s.source_faults || {}).map((f) => `${esc(f.source)} (${esc(f.reason)})`).join(" · ")}
              </div>
            </div>
            <button type="button" class="btn btn-sm btn-warn" id="btn-reset-source-faults">${esc(this.t("scada.btn_reset_faults"))}</button>
          </div>
        </div>
      ` : ""}
      ${s.dry_run ? `
        <div class="card card-warn" style="padding:10px 14px;margin-bottom:12px">
          <strong>🧪 ${esc(this.t("live.dry_run_badge"))}</strong> — ${esc(this.t("live.dry_run_banner"))}
          ${(s.dry_run_actions || []).length ? `<div style="margin-top:6px;font-family:monospace;font-size:12px">${(s.dry_run_actions || []).slice(0, 6).map((a) => `<div>• ${esc(a)}</div>`).join("")}</div>` : ""}
        </div>
      ` : ""}
      <div class="scada-shell">
        <div class="scada-hdr">
          <div>
            <strong style="font-size:15px">${esc(this.t("scada.title"))}</strong>
            <div style="font-size:12px;opacity:.75;margin-top:2px">${esc(modeLabel)} — ${esc(reasonLabel)}${s.battery_charging ? ` · <span style="color:#4ade80;font-weight:700">⚡ ${esc(this.t("scada.batt_charging_badge", { w: Math.abs(Math.round(s.battery_power_watts || 0)) }))}</span>` : ""}</div>
          </div>
          <div class="row" style="gap:6px;align-items:center">
            <span class="badge badge-muted" style="font-size:11.5px">🌡 ${s.outdoor_temp != null ? `${this._f1(s.outdoor_temp)}°C` : "—"} / 🏠 ${s.indoor_temp != null ? `${this._f1(s.indoor_temp)}°C` : "—"}</span>
            <button type="button" class="pill active" data-live-view="scada">${esc(this.t("scada.view_scada"))}</button>
            <button type="button" class="pill" data-live-view="classic">${esc(this.t("scada.view_classic"))}</button>
          </div>
        </div>
        <div class="scada-svg-wrap">${this._renderScadaSvg(s)}</div>
        <div style="font-size:11.5px;opacity:.68;text-align:center;margin-top:6px">${esc(this.t("scada.tap_hint"))}</div>
      </div>

      ${this._renderTimeline24h(s)}

      <div class="card" style="padding:10px 14px">
        <button type="button" class="cfg-eng-btn" id="btn-toggle-live-details">
          <span>📋 ${esc(this.t("scada.details_drawer_title"))}</span>
          <span>${this._liveDetailsOpen ? "▲" : "▼"}</span>
        </button>
        ${this._liveDetailsOpen ? `<div style="margin-top:12px">${this._renderLiveClassic(s)}</div>` : ""}
      </div>`;
  }

  _renderLiveClassic(s) {
    const subs = s.subsystems || {};
    const devs = s.devices || {};
    const circuits = s.circuits || [];
    const rooms = Object.values(s.rooms || {});
    const decisionLog = s.decision_log || [];
    const dayLabel = s.cycle_day ? this.t(`days.${s.cycle_day}`) : "";
    const battState = s.battery_heating_active
      ? this.t("active")
      : (s.battery_can_discharge
        ? this.t("ready")
        : (s.soc_start_percent != null
          ? this.t("live.battery_recharging", { soc: Math.round(s.soc ?? 0), start: Math.round(s.soc_start_percent) })
          : this.t("off")));

    return `
      ${s.dry_run ? `
        <div class="card card-warn">
          <div class="row" style="justify-content:space-between">
            <strong>${esc(this.t("live.dry_run_banner"))}</strong>
            <button class="btn btn-ok btn-sm" id="btn-live-dry-off">${esc(this.t("buttons.dry_run_turn_off"))}</button>
          </div>
          ${(s.dry_run_actions || []).length ? `
            <div style="margin-top:8px;font-size:12px">
              <strong>${esc(this.t("live.dry_run_actions_title"))}</strong>
              <ul style="margin:4px 0 0 18px;padding:0">
                ${s.dry_run_actions.map((a) => `<li><code>${esc(a)}</code></li>`).join("")}
              </ul>
            </div>
          ` : ""}
        </div>
      ` : ""}

      <div class="card">
        <h2>${esc(this.t("live.snapshot_title"))}</h2>
        <div class="grid-stats">
          ${subs.has_buffer ? `<div class="stat"><div class="lbl">${esc(this.t("live.buffer"))}</div><div class="val">${s.buffer_temp != null ? this._f1(s.buffer_temp) : "—"} °C</div>${s.buffer_trend ? `<div style="font-size:11px;opacity:.8;margin-top:2px">${esc(this.t(`live.trend_${s.buffer_trend}`))} (${s.buffer_rate_c_per_h > 0 ? "+" : ""}${s.buffer_rate_c_per_h ?? 0} °C/h)</div>` : ""}</div>` : ""}
          ${(subs.has_buffer || subs.has_fancoils) && s.return_temp != null ? `<div class="stat"><div class="lbl">${esc(this.t("live.return_water"))}</div><div class="val">${this._f1(s.return_temp)} °C</div></div>` : ""}
          ${subs.has_buffer ? `<div class="stat"><div class="lbl">${esc(this.t("live.buffer_delta"))}</div><div class="val">+${this._f1(s.buffer_delta_t ?? 0)} °C</div></div>` : ""}
          <div class="stat" title="${esc(s.outdoor_temp_source || "")}"><div class="lbl">${esc(this.t("live.indoor_outdoor"))}</div><div class="val">${s.indoor_temp != null ? this._f1(s.indoor_temp) : "—"} / ${s.outdoor_temp != null ? this._f1(s.outdoor_temp) : "—"} °C</div>${s.outdoor_temp_source && s.outdoor_temp_source.startsWith("weather.") ? `<div style="font-size:10px;opacity:.7;margin-top:2px">${esc(s.outdoor_temp_source)}</div>` : ""}</div>
          ${subs.has_pv ? `<div class="stat"><div class="lbl">${esc(this.t("live.pv_load"))}</div><div class="val">${s.pv_watts ?? 0} / ${s.load_watts ?? 0} W</div></div>` : ""}
          ${subs.has_pv ? `<div class="stat"><div class="lbl">${esc(this.t("live.pv_coverage"))}</div><div class="val">${s.pv_coverage_pct ?? 0} %</div></div>` : ""}
          ${subs.has_battery ? `<div class="stat"><div class="lbl">${esc(this.t("live.battery_soc"))}</div><div class="val">${s.soc ?? 0} %</div></div>` : ""}
          ${subs.has_pv ? `<div class="stat"><div class="lbl">${esc(this.t("live.pv_runtime"))}</div><div class="val">${s.pv_runtime_hours ?? 0} h</div></div>` : ""}
          ${subs.has_battery ? `<div class="stat"><div class="lbl">${esc(this.t("live.battery_runtime"))}</div><div class="val">${s.battery_runtime_hours ?? 0} h</div></div>` : ""}
          ${subs.has_pv ? `<div class="stat"><div class="lbl">${esc(this.t("live.pv_energy_estimate"))}</div><div class="val">${s.pv_estimated_energy_kwh ?? 0} kWh</div></div>` : ""}
          ${subs.has_battery ? `<div class="stat"><div class="lbl">${esc(this.t("live.battery_energy_estimate"))}</div><div class="val">${s.battery_estimated_energy_kwh ?? 0} kWh</div></div>` : ""}
          <div class="stat"><div class="lbl">${esc(this.t("live.active_season"))}</div><div class="val">${esc(this.t(`schedule.${s.season_profile || "winter"}_profile`))}</div></div>
          <div class="stat"><div class="lbl">${esc(this.t("live.active_calendar"))}</div><div class="val" style="font-size:14px">${
            s.active_special
              ? esc(s.active_special)
              : esc(this.t("live.week_day", { week: s.cycle_week || 1, day: dayLabel }))
          }</div></div>
        </div>
        <p><strong>${esc(this.t("live.mode_reason"))}</strong> ${esc(this.t(`reasons.${s.mode_reason || "no_heating_demand"}`))}</p>
        <div class="row" style="margin-top:12px">
          ${s.pump_configured ? `<span class="badge ${s.pump_running ? "badge-ok" : "badge-muted"}">${esc(this.t("live.pump_badge", { state: s.pump_running ? this.t("on") : this.t("off") }))}</span>` : ""}
          ${subs.has_pv ? `<span class="badge ${s.pure_pv_active ? "badge-ok" : "badge-muted"}">${esc(s.pure_pv_active ? this.t("live.direct_pv_badge_on", { stage: s.pure_pv_stage }) : this.t("live.direct_pv_badge_off"))}</span>` : ""}
          ${subs.has_battery ? `<span class="badge ${s.battery_can_discharge ? "badge-info" : "badge-muted"}">${esc(this.t("live.battery_badge", { state: battState }))}</span>` : ""}
          <span class="badge ${s.away_active ? "badge-warn" : "badge-muted"}">${esc(this.t("live.away_badge", { state: s.away_active ? this.t("active") : this.t("off") }))}</span>
          ${(s.legacy_taken_over_count || 0) > 0 ? `<span class="badge badge-info">${esc(this.t("live.legacy_badge", { count: s.legacy_taken_over_count }))}</span>` : ""}
          ${s.startup_grace_active ? `<span class="badge badge-info">${esc(this.t("live.startup_grace_badge"))}</span>` : ""}
          ${(s.manual_override_count || 0) > 0 ? `<span class="badge badge-purple">${esc(this.t("live.override_badge", { count: s.manual_override_count }))}</span>` : ""}
          ${s.solar_pause_blocked_by_cold ? `<span class="badge badge-info">${esc(this.t("live.defrost_guard_badge"))}</span>` : ""}
          ${s.dew_point_guard_active ? `<span class="badge badge-err">${esc(this.t("live.dew_point_guard_badge"))}</span>` : ""}
          ${s.a2w?.defrosting ? `<span class="badge badge-warn">${esc(this.t("live.a2w_defrost_badge"))}</span>` : ""}
          ${s.solar_thermal?.enabled ? `<span class="badge ${s.solar_thermal.active ? "badge-ok" : "badge-muted"}">${esc(s.solar_thermal.active ? this.t("live.solar_thermal_badge_on", { delta: s.solar_thermal.delta_t ?? 0 }) : this.t("live.solar_thermal_badge_off"))}</span>` : ""}
          ${s.a2w?.enabled ? `<span class="badge ${s.a2w.active ? "badge-ok" : "badge-muted"}">${esc(s.a2w.active ? this.t("live.a2w_badge_on", { mode: s.a2w.mode }) : this.t("live.a2w_badge_off"))}</span>` : ""}
          ${s.gas?.enabled ? `<span class="badge ${s.gas.active ? "badge-warn" : "badge-muted"}">${esc(s.gas.active ? this.t("live.gas_badge_on") : this.t("live.gas_badge_off"))}</span>` : ""}
          ${s.fire_reminder_active ? `<span class="badge badge-warn">${esc(this.t("live.fire_reminder_badge"))}</span>` : ""}
          ${s.buffer_overheat ? `<span class="badge badge-err">${esc(this.t("live.overheat_badge"))}</span>` : ""}
          ${s.frost_any_active ? `<span class="badge badge-err">${esc(this.t("live.frost_badge"))}</span>` : ""}
          ${s.sensor_fault ? `<span class="badge badge-err">${esc(this.t("live.fault_badge"))}</span>` : ""}
          ${s.kids_control ? `<span class="badge ${s.kids_control.unlocked ? "badge-ok" : "badge-muted"}">${esc(
            s.kids_control.enabled
              ? this.t("live.kids_badge_on", { min: s.kids_control.min_temp, max: s.kids_control.max_temp })
              : s.kids_control.pin_unlocked
              ? this.t("live.kids_badge_pin", { rem: s.kids_control.pin_unlock_remaining_min || 1 })
              : this.t("live.kids_badge_off")
          )}</span>` : ""}
        </div>
      </div>

      ${s.pump_configured && s.pump_eco ? `
        <div class="card">
          <div class="row" style="justify-content:space-between;align-items:center;margin-bottom:10px">
            <h2 style="margin:0">${esc(this.t("live.pump_eco_card_title"))}</h2>
            <div class="row">
              <button type="button" class="btn btn-sm ${s.pump_eco.enabled ? "btn-primary" : ""}" id="btn-live-eco-toggle" data-eco-en="${s.pump_eco.enabled ? "1" : "0"}">
                ${esc(s.pump_eco.enabled ? this.t("live.pump_eco_toggle_off") : this.t("live.pump_eco_toggle_on"))}
              </button>
              <button type="button" class="btn btn-sm" id="btn-live-eco-reset">${esc(this.t("buttons.reset_pump_eco_learning"))}</button>
            </div>
          </div>
          <div class="grid-stats">
            <div class="stat">
              <div class="lbl">${esc(this.t("live.pump_eco_state_lbl"))}</div>
              <div class="val" style="font-size:15px">${esc(s.pump_eco.enabled ? s.pump_eco.state : this.t("off"))}</div>
            </div>
            <div class="stat">
              <div class="lbl">${esc(this.t("live.pump_eco_lead_lbl"))}</div>
              <div class="val">${s.pump_eco.calculated_preheat_min ?? s.pump_eco.preheat_min ?? 10} min</div>
              <div style="font-size:11px;opacity:.8;margin-top:2px">${esc(s.pump_eco.mode === "manual" ? this.t("settings.pump_eco_mode_manual") : this.t("settings.pump_eco_mode_auto"))} (${s.pump_eco.preheat_min ?? 10} min)</div>
            </div>
            <div class="stat">
              <div class="lbl">${esc(this.t("live.pump_eco_adaptive_lbl"))}</div>
              <div class="val">72h: ${s.pump_eco.learned_samples ?? 0} · k=${this._f1(s.pump_eco.k_factor ?? 12.0)}</div>
              <div style="font-size:11px;opacity:.8;margin-top:2px">${s.pump_eco.last_warmup_min != null ? `${s.pump_eco.last_warmup_min} min` : (s.pump_eco.learning_active ? "…" : "—")}${s.pump_eco.outdoor_delta_t != null ? ` · ΔT ${this._f1(s.pump_eco.outdoor_delta_t)}°C` : ""}${s.pump_eco.hx_drop_c != null ? ` · HX ${this._f1(s.pump_eco.hx_drop_c)}°C` : ""}</div>
            </div>
            <div class="stat">
              <div class="lbl">${esc(this.t("live.pump_eco_next_lbl"))}</div>
              <div class="val" style="font-size:15px">${s.pump_eco.next_heat_in_min != null ? `${s.pump_eco.next_heat_in_min} min` : esc(this.t("live.pump_eco_next_none"))}</div>
              ${s.pump_eco.next_heat_label ? `<div style="font-size:11px;opacity:.8;margin-top:2px">${esc(s.pump_eco.next_heat_label)}</div>` : ""}
            </div>
            <div class="stat">
              <div class="lbl">${esc(this.t("live.pump_eco_saved_lbl"))}</div>
              <div class="val">${s.pump_eco.saved_min_today ?? 0} / ${s.pump_eco.saved_min_total ?? 0} min</div>
              <div style="font-size:11px;opacity:.85;margin-top:2px">🔥 ${this._f1(s.pump_eco.saved_kwh_today ?? 0)} / ${this._f1(s.pump_eco.saved_kwh_total ?? 0)} kWh${s.pump_eco.saved_buf_c_total != null ? ` (~${this._f1(s.pump_eco.saved_buf_c_today ?? 0)} / ${this._f1(s.pump_eco.saved_buf_c_total ?? 0)} °C)` : ""}</div>
            </div>
          </div>
        </div>
      ` : ""}

      ${(s.solar_thermal?.enabled || s.a2w?.enabled || s.gas?.enabled) ? `
        <div class="card">
          <h2>${esc(this.t("live.sources_title"))}</h2>
          <div class="grid-stats">
            ${s.solar_thermal?.enabled ? `
              <div class="stat">
                <div class="lbl">${esc(this.t("live.solar_thermal_lbl"))} (${esc(this.t(`live.coupling_${s.solar_thermal.coupling || "main_buffer"}`))})</div>
                <div class="val">${s.solar_thermal.flow_temp ?? "—"} / ${s.solar_thermal.return_temp ?? "—"} °C</div>
                <div style="font-size:11px;opacity:.8;margin-top:2px">ΔT: ${s.solar_thermal.delta_t ?? "—"} °C${s.solar_thermal.buffer_temp != null ? ` • Tank: ${s.solar_thermal.buffer_temp} °C` : ""}</div>
              </div>
            ` : ""}
            ${s.a2w?.enabled ? `
              <div class="stat">
                <div class="lbl">${esc(this.t("live.a2w_lbl"))} (${esc(this.t(`live.coupling_${s.a2w.coupling || "direct"}`))})</div>
                <div class="val">${s.a2w.flow_temp ?? "—"} / ${s.a2w.return_temp ?? "—"} °C</div>
                <div style="font-size:11px;opacity:.8;margin-top:2px">${esc(s.a2w.mode || "off")}${s.a2w.power_watts != null ? ` • ${s.a2w.power_watts} W` : ""}${s.a2w.buffer_temp != null ? ` • Tank: ${s.a2w.buffer_temp} °C` : ""}</div>
              </div>
            ` : ""}
            ${s.a2w?.enabled && s.a2w.cooling_enabled ? `
              <div class="stat">
                <div class="lbl">${esc(this.t("live.dew_point_lbl"))}</div>
                <div class="val">${s.a2w.dew_point_c ?? "—"} / ≥${s.a2w.safe_min_cool_flow_c ?? "—"} °C</div>
                <div style="font-size:11px;opacity:.8;margin-top:2px">+${s.a2w.dew_point_margin_c ?? 2} °C ΔT${s.indoor_humidity != null ? ` • RH ${s.indoor_humidity}%` : ""}</div>
              </div>
            ` : ""}
            ${s.gas?.enabled ? `
              <div class="stat">
                <div class="lbl">${esc(this.t("live.gas_lbl"))} (${esc(this.t(`live.coupling_${s.gas.coupling || "direct"}`))})</div>
                <div class="val">${s.gas.flow_temp ?? "—"} / ${s.gas.return_temp ?? "—"} °C</div>
                <div style="font-size:11px;opacity:.8;margin-top:2px">ΔT: ${s.gas.delta_t ?? "—"} °C${s.gas.buffer_temp != null ? ` • Tank: ${s.gas.buffer_temp} °C` : ""}</div>
              </div>
            ` : ""}
          </div>
        </div>
      ` : ""}

      ${rooms.length ? `
        <div class="card">
          <h2>${esc(this.t("live.rooms_title"))}</h2>
          <div style="overflow-x:auto">
            <table>
              <thead>
                <tr>
                  <th>${esc(this.t("live.col_room"))}</th>
                  <th>${esc(this.t("live.col_room_temp"))}</th>
                  <th>${esc(this.t("live.col_room_target"))}</th>
                  <th>${esc(this.t("live.col_active_source"))}</th>
                  <th>${esc(this.t("live.col_wall_ctrls"))}</th>
                  <th>${esc(this.t("live.col_state"))}</th>
                </tr>
              </thead>
              <tbody>
                ${rooms.map((rm) => `
                  <tr>
                    <td><strong>${esc(rm.name)}</strong>${rm.wall_display_only ? ` <span class="badge badge-info">${esc(this.t("live.room_child_lock_badge"))}</span>` : ""}</td>
                    <td>${rm.room_temp != null ? this._f1(rm.room_temp) + " °C" : "—"}</td>
                    <td><strong>${rm.effective_target != null ? rm.effective_target + " °C" : "—"}</strong></td>
                    <td>${(rm.active_heat_source_names || []).map((n) => `<span class="badge badge-ok">${esc(n)}</span>`).join(" ") || "—"}</td>
                    <td>${
                      rm.mirror_mode === "follow_active"
                        ? `<div style="margin-bottom:3px"><span class="badge badge-purple">${esc(this.t("live.room_hybrid_mirror_badge"))}</span>${(rm.active_heat_source_names || []).length ? ` <small style="opacity:.8">${esc(this.t("live.room_hybrid_following", { source: rm.active_heat_source_names[0] }))}</small>` : ""}</div>${(rm.hybrid_mirror_thermostats || []).map((w) => `<code>${esc(w)}</code>`).join("<br>") || "—"}`
                        : (rm.device_mirrors || []).length
                        ? rm.device_mirrors.map((dm) =>
                            `<div><small style="opacity:.75">${esc(dm.device_name)} →</small> ${(dm.mirrors || []).map((w) => `<code>${esc(w)}</code>`).join(", ")}</div>`
                          ).join("")
                        : ((rm.wall_thermostats || []).map((w) => `<code>${esc(w)}</code>`).join("<br>") || "—")
                    }</td>
                    <td>
                      <div class="row" style="gap:6px">
                        ${(() => {
                          const cfgB = this._data?.config || {};
                          const bHeat = cfgB.boost_delta_temp ?? 2.0;
                          const bCool = cfgB.boost_cool_delta_temp ?? 1.0;
                          const coolNow = Boolean(status.cooling_mode_active || status.control_mode === "cooling" || status.season_profile === "summer");
                          const dVal = rm.boost_delta ?? (coolNow ? -bCool : bHeat);
                          const dLbl = rm.room_boost_active
                            ? `${dVal > 0 ? "+" : ""}${dVal}°C`
                            : (coolNow ? `−${bCool}°C` : `+${bHeat}°C`);
                          return `<button class="btn btn-sm ${rm.room_boost_active ? "btn-warn" : ""}" data-room-boost="${esc(rm.id)}" data-room-boost-on="${rm.room_boost_active ? "1" : "0"}">${esc(rm.room_boost_active ? this.t("buttons.room_boost_cancel", { delta: dLbl, min: rm.boost_remaining_min || 0 }) : this.t("buttons.room_boost_start", { delta: dLbl }))}</button>`;
                        })()}
                        ${rm.manual_override_active ? `
                          <span class="badge badge-purple">${esc(this.t("live.prot_room_override", { min: rm.manual_override_remaining_min }))}</span>
                          <button class="btn btn-sm" data-clear-room-ov="${esc(rm.id)}">${esc(this.t("buttons.clear_override"))}</button>
                        ` : ""}
                      </div>
                    </td>
                  </tr>
                `).join("")}
              </tbody>
            </table>
          </div>
        </div>
      ` : ""}

      ${circuits.length ? `
        <div class="card">
          <h2>${esc(this.t("live.circuits_title"))}</h2>
          <div style="overflow-x:auto">
            <table>
              <thead>
                <tr>
                  <th>${esc(this.t("live.col_circuit"))}</th>
                  <th>${esc(this.t("live.col_control"))}</th>
                  <th>${esc(this.t("live.col_return"))}</th>
                  <th>${esc(this.t("live.col_circuit_devices"))}</th>
                  <th>${esc(this.t("live.col_circuit_state"))}</th>
                </tr>
              </thead>
              <tbody>
                ${circuits.map((c) => `
                  <tr>
                    <td><strong>${esc(c.name)}</strong> ${c.enabled ? "" : `<span class="badge badge-muted">${esc(this.t("off"))}</span>`}</td>
                    <td><code>${esc(c.control_entity || "—")}</code></td>
                    <td>${c.flow_temp != null ? `↗ ${this._f1(c.flow_temp)} °C / ` : ""}${c.return_temp != null ? `↩ ${this._f1(c.return_temp)} °C` : "—"}${c.delta_t != null ? ` <small style="opacity:.75">(Δ${this._f1(c.delta_t)}°C)</small>` : ""}</td>
                    <td>${(c.devices || []).map((d) => esc(this._devName(d))).join(", ") || "—"}</td>
                    <td>
                      ${c.isolated_for_cooling
                        ? `<span class="badge badge-warn">${esc(this.t("live.circuit_isolated_cooling"))}</span>`
                        : `<span class="badge ${c.active ? "badge-ok" : "badge-muted"}">${esc(c.active ? this.t("live.circuit_open") : this.t("live.circuit_closed"))}</span>
                           <small style="opacity:.75;margin-left:6px">${esc(c.demanding ? this.t("live.circuit_demand") : this.t("live.circuit_idle"))}</small>`}
                    </td>
                  </tr>
                `).join("")}
              </tbody>
            </table>
          </div>
        </div>
      ` : ""}

      <div class="card">
        <h2>${esc(this.t("live.devices_title"))}</h2>
        <div style="overflow-x:auto">
          <table>
            <thead>
              <tr>
                <th>${esc(this.t("live.col_device"))}</th>
                <th>${esc(this.t("live.col_type"))}</th>
                <th>${esc(this.t("live.col_enabled"))}</th>
                <th>${esc(this.t("live.col_mode"))}</th>
                <th>${esc(this.t("live.col_target"))}</th>
                <th>${esc(this.t("live.col_schedule"))}</th>
                <th>${esc(this.t("live.col_offset"))}</th>
                <th>${esc(this.t("live.col_room_temp"))}</th>
                <th>${esc(this.t("live.col_state"))}</th>
              </tr>
            </thead>
            <tbody>
              ${Object.entries(devs).map(([eid, d]) => {
                const hasSpecialState =
                  d.frost_active || d.window_paused || d.window_open_pending || d.window_resume_pending ||
                  d.manual_override_active || d.room_sensor_fault || d.window_sensor_fault || d.cooling_protected ||
                  d.hysteresis_satisfied;
                const offTxt = d.total_offset
                  ? `${d.total_offset > 0 ? "+" : ""}${d.total_offset}°C${d.dynamic_offset ? ` (dyn ${d.dynamic_offset > 0 ? "+" : ""}${d.dynamic_offset})` : ""}`
                  : "0°C";
                return `
                  <tr>
                    <td><strong>${esc(d.friendly_name)}</strong>${d.room_name ? ` <span class="badge badge-muted">${esc(d.room_name)}</span>` : ""}<br><small style="opacity:.65">${esc(eid)}</small></td>
                    <td>
                  ${d.type === "ac"
                    ? `❄ ${esc(this.t("device_type_ac"))}`
                    : d.type === "gas_convector"
                    ? `🔥 ${esc(this.t("device_type_gas_convector"))}`
                    : d.type === "direct_electric"
                    ? `<select data-dev-emitter-type="${esc(eid)}" title="${esc(this.t("devices.col_emitter_type"))}" style="font-size:12px;padding:4px 6px">
                        <option value="electric_convector" ${(d.emitter_type || "electric_convector") === "electric_convector" ? "selected" : ""}>⚡ ${esc(this.t("scada.emitter_electric_convector"))}</option>
                        <option value="fan_heater" ${d.emitter_type === "fan_heater" ? "selected" : ""}>💨 ${esc(this.t("scada.emitter_fan_heater"))}</option>
                        <option value="infrared_panel" ${d.emitter_type === "infrared_panel" ? "selected" : ""}>🔆 ${esc(this.t("scada.emitter_infrared_panel"))}</option>
                        <option value="radiant_heater" ${d.emitter_type === "radiant_heater" ? "selected" : ""}>🟥 ${esc(this.t("scada.emitter_radiant_heater"))}</option>
                        <option value="heating_film" ${d.emitter_type === "heating_film" ? "selected" : ""}>▤ ${esc(this.t("scada.emitter_heating_film"))}</option>
                      </select>`
                    : `<select data-dev-emitter-type="${esc(eid)}" title="${esc(this.t("devices.col_emitter_type"))}" style="font-size:12px;padding:4px 6px">
                        <option value="fancoil" ${(d.emitter_type || "fancoil") === "fancoil" ? "selected" : ""}>🌀 ${esc(this.t("scada.emitter_fancoil"))}</option>
                        <option value="radiator" ${d.emitter_type === "radiator" ? "selected" : ""}>▤ ${esc(this.t("scada.emitter_radiator"))}</option>
                        <option value="underfloor" ${d.emitter_type === "underfloor" ? "selected" : ""}>〰 ${esc(this.t("scada.emitter_underfloor"))}</option>
                        <option value="ceiling" ${d.emitter_type === "ceiling" ? "selected" : ""}>▬ ${esc(this.t("scada.emitter_ceiling"))}</option>
                      </select>`}
                </td>
                    <td><span class="badge ${d.enabled ? "badge-ok" : "badge-muted"}">${esc(d.enabled ? this.t("on") : this.t("off"))}</span></td>
                    <td>${esc(d.hvac_mode)}${d.fan_mode ? `<br><small style="opacity:.7">fan: ${esc(d.fan_mode)}</small>` : ""}</td>
                    <td>${d.current_target != null ? d.current_target + " °C" : "—"}</td>
                    <td>${d.scheduled_on ? d.scheduled_temp + " °C" : esc(this.t("off"))}</td>
                    <td>${esc(offTxt)}</td>
                    <td>${d.room_temp != null ? this._f1(d.room_temp) + " °C" : (d.room_sensor_fault ? esc(this.t("fault")) : "—")}</td>
                    <td>
                      ${d.frost_active ? `<span class="badge badge-err">${esc(this.t("live.prot_frost"))}</span>` : ""}
                      ${d.window_paused ? `<span class="badge badge-warn">${esc(this.t("live.prot_window"))}</span>` : ""}
                      ${!d.window_paused && d.window_open_pending ? `<span class="badge badge-warn">${esc(this.t("live.prot_window_opening"))}</span>` : ""}
                      ${d.window_paused && d.window_resume_pending ? `<span class="badge badge-info">${esc(this.t("live.prot_window_closing"))}</span>` : ""}
                      ${d.manual_override_active ? `
                        <span class="badge badge-purple">${esc(d.manual_override_is_room
                          ? this.t("live.prot_room_override", { min: d.manual_override_remaining_min })
                          : this.t("live.prot_manual_override", { min: d.manual_override_remaining_min }))}</span>
                        <button class="btn btn-sm" style="margin-left:4px" data-clear-ov="${esc(eid)}">${esc(this.t("buttons.clear_override"))}</button>
                      ` : ""}
                      ${d.room_sensor_fault || d.window_sensor_fault ? `<span class="badge badge-warn">${esc(this.t("live.prot_sensor_fault"))}</span>` : ""}
                      ${d.hysteresis_satisfied ? `<span class="badge badge-ok">${esc(this.t("live.prot_hyst_satisfied"))}</span>` : ""}
                      ${d.cooling_protected ? `<span class="badge badge-info">${esc(this.t("live.prot_cooling"))}</span>` : ""}
                      ${!hasSpecialState ? esc(this.t("normal")) : ""}
                    </td>
                  </tr>
                `;
              }).join("")}
            </tbody>
          </table>
        </div>
      </div>

      <div class="card">
        <div class="row" style="justify-content:space-between; margin-bottom:10px">
          <h2 style="margin:0">${esc(this.t("live.decision_log_title"))}</h2>
          ${decisionLog.length ? `<button class="btn btn-sm" id="btn-clear-log">${esc(this.t("buttons.clear_log"))}</button>` : ""}
        </div>
        ${decisionLog.length === 0
          ? `<p style="font-size:13px;opacity:.7;margin:0">${esc(this.t("live.decision_log_empty"))}</p>`
          : `<div class="log-list">
              ${decisionLog.map((item) => `
                <div class="log-item ${esc(item.level || "info")}">
                  <strong>[${esc(item.ts)}]</strong> ${esc(this._formatLogItem(item))}
                </div>
              `).join("")}
            </div>`}
      </div>
    `;
  }

  _ensureMasterWeeks(sched) {
    if (!sched) return null;
    if (!sched.master_weeks || typeof sched.master_weeks !== "object") {
      const firstDev = Object.values(sched.devices || {})[0];
      if (firstDev && firstDev.weeks) {
        sched.master_weeks = JSON.parse(JSON.stringify(firstDev.weeks));
      } else {
        const mw = {};
        for (let w = 1; w <= 4; w++) {
          mw[String(w)] = {};
          DAY_KEYS.forEach((dk) => {
            mw[String(w)][dk] = Array.from({ length: 24 }, () => ({ on: true, temp: 21.0 }));
          });
        }
        sched.master_weeks = mw;
      }
    }
    return sched.master_weeks;
  }

  _activeScheduleWeeksRef() {
    if (!this._schedule) return null;
    if (this._schedSubTab === "master") {
      return this._ensureMasterWeeks(this._schedule);
    }
    return this._schedule.devices?.[this._selectedDevice]?.weeks || null;
  }

  _renderSchedule(sched) {
    const devIds = Object.keys(sched.devices || {});
    const backupControls = `
      <div class="card">
        <h2>${esc(this.t("schedule.backup_title"))}</h2>
        <p style="font-size:13px; opacity:.8">${esc(this.t("schedule.backup_hint"))}</p>
        <div class="row">
          <button class="btn btn-primary" id="btn-export-schedule" ${this._saving ? "disabled" : ""}>${esc(this.t("buttons.export_schedule"))}</button>
          <button class="btn" id="btn-import-schedule" ${this._saving ? "disabled" : ""}>${esc(this.t("buttons.import_schedule"))}</button>
          <input type="file" id="inp-import-schedule" accept=".json,application/json" hidden>
        </div>
      </div>
    `;
    if (!devIds.length) return `${backupControls}<div class="card">${esc(this.t("schedule.no_devices"))}</div>`;

    const masterWeeks = this._ensureMasterWeeks(sched);
    const devId = (this._selectedDevice && sched.devices[this._selectedDevice]) ? this._selectedDevice : devIds[0];
    this._selectedDevice = devId;
    const dev = sched.devices[devId];
    const cw = sched.cycle_weeks || 1;
    if (parseInt(this._selectedWeek, 10) > cw) this._selectedWeek = "1";

    const isMasterTab = this._schedSubTab !== "devices";
    const devUsesCustom = Boolean(dev.use_custom_schedule);
    const isReadonlyMasterView = (!isMasterTab) && (!devUsesCustom);
    const hours = (isMasterTab || isReadonlyMasterView)
      ? masterWeeks[this._selectedWeek][this._selectedDay]
      : dev.weeks[this._selectedWeek][this._selectedDay];

    const masterFollowers = devIds.filter((eid) => !sched.devices[eid].use_custom_schedule);
    const customDevices = devIds.filter((eid) => Boolean(sched.devices[eid].use_custom_schedule));
    const selCount = this._selectedHours.size;
    const qTempVal = this._qState.temp !== "" ? this._qState.temp : (isMasterTab ? "21" : (dev.type === "ac" ? "20" : "22"));
    const devIcon = (d) => d.type === "ac" ? "❄" : (d.type === "direct_electric" ? "⚡" : "🔥");

    return `
      ${backupControls}
      <div class="card">
        <h2>${esc(this.t("schedule.cycle_title"))}</h2>
        <div class="row">
          <label>${esc(this.t("schedule.season_profile"))}
            <select id="sel-season-profile">
              <option value="winter" ${sched.active_season === "winter" ? "selected" : ""}>${esc(this.t("schedule.winter_profile"))}</option>
              <option value="summer" ${sched.active_season === "summer" ? "selected" : ""}>${esc(this.t("schedule.summer_profile"))}</option>
            </select>
          </label>
          <label>${esc(this.t("schedule.cycle_length"))}
            <select id="sel-cycle-weeks">
              ${[1, 2, 3, 4].map((n) => `<option value="${n}" ${cw === n ? "selected" : ""}>${esc(this.t("schedule.weeks_option", { n }))}</option>`).join("")}
            </select>
          </label>
          <label>${esc(this.t("schedule.cycle_start"))}
            <input type="date" id="inp-cycle-start" value="${esc(sched.cycle_start_monday)}">
          </label>
        </div>
      </div>

      <div class="card">
        <div class="sched-subtabs">
          <button type="button" class="sched-subtab ${isMasterTab ? "active" : ""}" data-sched-subtab="master">
            📋 ${esc(this.t("schedule.subtab_master"))} (${masterFollowers.length}/${devIds.length})
          </button>
          <button type="button" class="sched-subtab ${!isMasterTab ? "active" : ""}" data-sched-subtab="devices">
            🎛 ${esc(this.t("schedule.subtab_devices"))} (${customDevices.length})
          </button>
        </div>

        ${isMasterTab ? `
          <div style="margin-bottom:10px;padding:10px 12px;border-radius:8px;background:rgba(56,189,248,0.08);border:1px solid rgba(56,189,248,0.25)">
            <div style="font-size:12.5px;margin-bottom:6px"><strong>${esc(this.t("schedule.master_applies_title"))}</strong> — ${esc(this.t("schedule.master_applies_hint"))}</div>
            <div class="master-dev-chips">
              ${devIds.map((eid) => {
                const d = sched.devices[eid];
                const isCust = Boolean(d.use_custom_schedule);
                return `<span class="master-dev-chip ${isCust ? "custom" : ""}" title="${esc(isCust ? this.t("schedule.badge_custom_tip") : this.t("schedule.badge_master_tip"))}">
                  ${devIcon(d)} ${esc(this._devName(eid))} · <strong>${esc(isCust ? this.t("schedule.badge_custom") : this.t("schedule.badge_master"))}</strong>
                </span>`;
              }).join("")}
            </div>
          </div>
        ` : `
          <div class="row" style="justify-content:space-between; margin-bottom:10px; flex-wrap:wrap; gap:8px">
            <div class="row" style="flex-wrap:wrap;gap:6px">
              ${devIds.map((eid) => {
                const d = sched.devices[eid];
                const isCust = Boolean(d.use_custom_schedule);
                return `<button class="pill ${eid === devId ? "active" : ""}" data-sel-dev="${esc(eid)}">
                  ${devIcon(d)} ${esc(this._devName(eid))}
                  <span style="opacity:.75;font-size:10.5px;margin-left:3px">[${esc(isCust ? this.t("schedule.badge_custom") : this.t("schedule.badge_master"))}]</span>
                  ${d.enabled ? "" : ` (${esc(this.t("off"))})`}
                </button>`;
              }).join("")}
            </div>
            <div class="row" style="gap:14px;flex-wrap:wrap">
              <label class="inline-check">
                <input type="checkbox" id="chk-dev-use-custom" ${devUsesCustom ? "checked" : ""}>
                <strong>${esc(this.t("schedule.use_custom_schedule"))}</strong>
              </label>
              <label class="inline-check">
                <input type="checkbox" id="chk-dev-enabled" ${dev.enabled ? "checked" : ""}>
                <strong>${esc(this.t("schedule.device_enabled"))}</strong>
              </label>
            </div>
          </div>
          ${!devUsesCustom ? `
            <div style="margin-bottom:10px;padding:9px 12px;border-radius:8px;background:rgba(74,222,128,0.10);border:1px solid rgba(74,222,128,0.35);font-size:12.5px;display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:8px">
              <span>📋 ${esc(this.t("schedule.following_master_banner"))}</span>
              <button type="button" class="btn btn-sm" id="btn-jump-master">${esc(this.t("schedule.btn_edit_master"))} →</button>
            </div>
          ` : ""}
        `}

        <div class="row" style="margin-bottom:10px;flex-wrap:wrap">
          ${Array.from({ length: cw }, (_, i) => String(i + 1)).map((w) =>
            `<button class="pill ${this._selectedWeek === w ? "active" : ""}" data-sel-week="${w}">${esc(this.t("schedule.week_tab", { w }))}</button>`
          ).join("")}
          <span style="opacity:.4">|</span>
          ${DAY_KEYS.map((dk) =>
            `<button class="pill ${this._selectedDay === dk ? "active" : ""}" data-sel-day="${dk}">${esc(this.t(`days.${dk}`))}</button>`
          ).join("")}
        </div>

        ${!isReadonlyMasterView ? `
          <div class="row" style="padding:10px; border-radius:8px; background:rgba(128,128,128,0.08); margin-bottom:8px; flex-wrap:wrap; gap:6px">
            <strong style="font-size:12px">${esc(selCount > 0 ? this.t("schedule.selected_fill", { count: selCount }) : this.t("schedule.quick_fill"))}</strong>
            ${selCount === 0 ? `
              <select id="q-from">${Array.from({ length: 24 }, (_, h) => `<option value="${h}" ${h === this._qState.from ? "selected" : ""}>${String(h).padStart(2, "0")}:00</option>`).join("")}</select>
              <span>–</span>
              <select id="q-to">${Array.from({ length: 24 }, (_, h) => `<option value="${h}" ${h === this._qState.to ? "selected" : ""}>${String(h).padStart(2, "0")}:59</option>`).join("")}</select>
            ` : ""}
            <select id="q-on"><option value="1" ${this._qState.on === "1" ? "selected" : ""}>${esc(this.t("on"))}</option><option value="0" ${this._qState.on === "0" ? "selected" : ""}>${esc(this.t("off"))}</option></select>
            <input type="number" id="q-temp" step="0.5" value="${esc(qTempVal)}" style="width:78px">
            <button class="btn btn-primary btn-sm" id="btn-quick-fill">${esc(selCount > 0 ? this.t("schedule.apply_selected", { count: selCount }) : this.t("buttons.apply"))}</button>
            <span style="opacity:.4">|</span>
            <button type="button" class="btn btn-sm" id="btn-sel-all-hours">${esc(this.t("schedule.sel_all"))}</button>
            <button type="button" class="btn btn-sm" id="btn-sel-inv-hours">${esc(this.t("schedule.sel_invert"))}</button>
            ${selCount > 0 ? `<button type="button" class="btn btn-sm" id="btn-sel-clr-hours">${esc(this.t("schedule.sel_clear"))} (${selCount})</button>` : ""}
          </div>

          <div class="row" style="padding:8px 10px; border-radius:8px; background:rgba(128,128,128,0.06); margin-bottom:10px; flex-wrap:wrap; gap:6px">
            <button class="btn btn-sm" id="btn-copy-weekdays">${esc(this.t("buttons.copy_weekdays"))}</button>
            <button class="btn btn-sm" id="btn-copy-alldays">${esc(this.t("buttons.copy_alldays"))}</button>
            ${cw > 1 ? `<button class="btn btn-sm" id="btn-copy-allweeks">${esc(this.t("buttons.copy_allweeks"))}</button>` : ""}
            <span style="opacity:.4">|</span>
            ${isMasterTab ? `
              <select id="sel-copy-master-target">
                <option value="__all__" ${this._copyMasterTarget === "__all__" ? "selected" : ""}>${esc(this.t("schedule.copy_master_to_all"))}</option>
                ${devIds.map((e) => `<option value="${esc(e)}" ${this._copyMasterTarget === e ? "selected" : ""}>→ ${esc(this._devName(e))}</option>`).join("")}
              </select>
              <button class="btn btn-sm" id="btn-copy-master-to-dev">${esc(this.t("buttons.copy"))}</button>
            ` : `
              <select id="sel-copy-target-dev">
                <option value="">${esc(this.t("schedule.copy_device_placeholder"))}</option>
                <option value="__master__" ${this._copyTargetDev === "__master__" ? "selected" : ""}>📋 ${esc(this.t("schedule.copy_to_master"))}</option>
                ${devIds.filter((e) => e !== devId).map((e) => `<option value="${esc(e)}" ${this._copyTargetDev === e ? "selected" : ""}>→ ${esc(this._devName(e))}</option>`).join("")}
              </select>
              <button class="btn btn-sm" id="btn-copy-dev">${esc(this.t("buttons.copy"))}</button>
              <button class="btn btn-sm" id="btn-copy-from-master">📋 ${esc(this.t("schedule.copy_from_master"))}</button>
            `}
          </div>
          <div style="font-size:11.5px;opacity:.72;margin-bottom:8px">💡 ${esc(this.t("schedule.multiselect_hint"))}</div>
        ` : ""}

        <div class="hour-grid">
          ${hours.map((cell, h) => {
            const isSel = (!isReadonlyMasterView) && this._selectedHours.has(h);
            return `
            <div class="hour-cell ${cell.on ? "" : "off"} ${isReadonlyMasterView ? "readonly-master" : "selectable"} ${isSel ? "selected" : ""}" data-hour-box="${h}">
              <div class="hour-hdr" data-select-hour="${h}" title="${esc(isReadonlyMasterView ? "" : this.t("schedule.multiselect_cell_tip"))}">
                <span>${!isReadonlyMasterView ? (isSel ? "☑ " : "☐ ") : ""}${String(h).padStart(2, "0")}:00</span>
                <button class="btn btn-sm ${cell.on ? "btn-ok" : ""}" data-toggle-hour="${h}" ${isReadonlyMasterView ? "disabled" : ""}>${esc(cell.on ? this.t("on") : this.t("off"))}</button>
              </div>
              <input type="number" step="0.5" data-temp-hour="${h}" value="${cell.temp}" ${(cell.on && !isReadonlyMasterView) ? "" : "disabled"}>
            </div>`;
          }).join("")}
        </div>
      </div>
    `;
  }

  _renderSpecial(sched) {
    const tpls = sched.templates || {};
    const specials = sched.special_days || [];
    const cw = sched.cycle_weeks || 1;
    const sp = this._spDraft;

    return `
      <div class="card">
        <div class="row" style="justify-content:space-between">
          <div class="row">
            <h2>${esc(this.t("special.add_title"))}</h2>
            <label>${esc(this.t("schedule.season_profile"))}
              <select id="sel-season-profile">
                <option value="winter" ${sched.active_season === "winter" ? "selected" : ""}>${esc(this.t("schedule.winter_profile"))}</option>
                <option value="summer" ${sched.active_season === "summer" ? "selected" : ""}>${esc(this.t("schedule.summer_profile"))}</option>
              </select>
            </label>
          </div>
          <button class="btn btn-primary btn-sm" id="btn-add-hu-holidays">${esc(this.t("buttons.add_hu_holidays"))}</button>
        </div>
        <div class="row" style="margin-top:10px">
          <label>${esc(this.t("special.name"))} <input type="text" id="sp-name" value="${esc(sp.name)}" placeholder="${esc(this.t("special.name_placeholder"))}"></label>
          <label>${esc(this.t("special.start_date"))} <input type="date" id="sp-start" value="${esc(sp.start)}"></label>
          <label>${esc(this.t("special.end_date"))} <input type="date" id="sp-end" value="${esc(sp.end)}"></label>
          <label>${esc(this.t("special.type"))}
            <select id="sp-type">
              <option value="use_cycle_day" ${sp.type === "use_cycle_day" ? "selected" : ""}>${esc(this.t("special.type_cycle_day"))}</option>
              <option value="vacation" ${sp.type === "vacation" ? "selected" : ""}>${esc(this.t("special.type_vacation"))}</option>
              <option value="template" ${sp.type === "template" ? "selected" : ""}>${esc(this.t("special.type_template"))}</option>
            </select>
          </label>
          <label class="inline-check" style="margin-top:16px">
            <input type="checkbox" id="sp-repeat" ${sp.repeat ? "checked" : ""}> ${esc(this.t("special.repeat_yearly"))}
          </label>
        </div>

        <div class="row" style="margin-top:10px">
          <label>${esc(this.t("special.cycle_week"))}
            <select id="sp-week">
              ${Array.from({ length: cw }, (_, i) => `<option value="${i + 1}" ${sp.week === (i + 1) ? "selected" : ""}>${esc(this.t("schedule.week_tab", { w: i + 1 }))}</option>`).join("")}
            </select>
          </label>
          <label>${esc(this.t("special.cycle_day"))}
            <select id="sp-day">
              ${DAY_KEYS.map((dk) => `<option value="${dk}" ${sp.day === dk ? "selected" : ""}>${esc(this.t(`days.${dk}`))}</option>`).join("")}
            </select>
          </label>
          <label>${esc(this.t("special.vacation_temp"))}
            <input type="number" id="sp-vac-temp" step="0.5" min="16" value="${esc(sp.vacTemp)}" style="width:100px">
          </label>
          <label>${esc(this.t("special.return_hour"))}
            <input type="number" id="sp-ret-hour" min="0" max="23" value="${esc(sp.retHour)}" placeholder="${esc(this.t("special.return_hour_placeholder"))}" style="width:110px">
          </label>
          <label>${esc(this.t("special.template"))}
            <select id="sp-tpl">
              <option value="">${esc(this.t("select_placeholder"))}</option>
              ${Object.entries(tpls).map(([tid, t]) => `<option value="${esc(tid)}" ${sp.tpl === tid ? "selected" : ""}>${esc(t.name)}</option>`).join("")}
            </select>
          </label>
          <button class="btn btn-ok" id="btn-add-special" style="margin-top:16px">${esc(this.t("buttons.add"))}</button>
        </div>
      </div>

      <div class="card">
        <h2>${esc(this.t("special.list_title", { count: specials.length }))}</h2>
        <table>
          <thead>
            <tr>
              <th>${esc(this.t("special.col_name"))}</th>
              <th>${esc(this.t("special.col_range"))}</th>
              <th>${esc(this.t("special.col_repeat"))}</th>
              <th>${esc(this.t("special.col_details"))}</th>
              <th></th>
            </tr>
          </thead>
          <tbody>
            ${specials.length === 0 ? `<tr><td colspan="5">${esc(this.t("special.empty"))}</td></tr>` : ""}
            ${specials.map((item, i) => {
              let desc = "";
              if (item.type === "use_cycle_day") {
                desc = this.t("special.desc_cycle_day", { week: item.cycle_week, day: this.t(`days.${item.cycle_day}`) });
              } else if (item.type === "vacation") {
                desc = item.return_hour != null
                  ? this.t("special.desc_vacation_return", { temp: item.vacation_temp, hour: item.return_hour })
                  : this.t("special.desc_vacation", { temp: item.vacation_temp });
              } else {
                desc = this.t("special.desc_template", { name: tpls[item.template_id]?.name || item.template_id });
              }
              return `
                <tr>
                  <td><strong>${esc(item.name)}</strong></td>
                  <td>${esc(item.start_date)} → ${esc(item.end_date)}</td>
                  <td>${esc(item.repeat_yearly ? this.t("special.yearly") : this.t("special.once"))}</td>
                  <td>${esc(desc)}</td>
                  <td><button class="btn btn-danger btn-sm" data-del-special="${i}">${esc(this.t("buttons.delete"))}</button></td>
                </tr>
              `;
            }).join("")}
          </tbody>
        </table>
      </div>
    `;
  }

  _renderTemplates(sched) {
    const tpls = sched.templates || {};
    const tIds = Object.keys(tpls);
    const devIds = Object.keys(sched.devices || {});
    const selTpl = this._selectedTemplate && tpls[this._selectedTemplate] ? this._selectedTemplate : (tIds[0] || null);
    const devId = this._selectedDevice || devIds[0];
    const tplTempVal = this._tplQState.temp !== ""
      ? this._tplQState.temp
      : (selTpl && devId && tpls[selTpl].devices[devId] ? String(tpls[selTpl].devices[devId][0].temp) : "21");

    return `
      <div class="card">
        <div class="row">
          <h2>${esc(this.t("templates.title"))}</h2>
          <label>${esc(this.t("schedule.season_profile"))}
            <select id="sel-season-profile">
              <option value="winter" ${sched.active_season === "winter" ? "selected" : ""}>${esc(this.t("schedule.winter_profile"))}</option>
              <option value="summer" ${sched.active_season === "summer" ? "selected" : ""}>${esc(this.t("schedule.summer_profile"))}</option>
            </select>
          </label>
        </div>
        <div class="row">
          <input type="text" id="inp-new-tpl-name" value="${esc(this._newTplName)}" placeholder="${esc(this.t("templates.name_placeholder"))}">
          <button class="btn btn-primary" id="btn-create-tpl">${esc(this.t("buttons.create_template"))}</button>
        </div>
        <div class="row" style="margin-top:12px">
          ${tIds.map((tid) => `
            <button class="pill ${tid === selTpl ? "active" : ""}" data-sel-tpl="${esc(tid)}">${esc(tpls[tid].name)}</button>
          `).join("")}
          ${selTpl ? `<button class="btn btn-danger btn-sm" id="btn-del-tpl">${esc(this.t("buttons.delete_template"))}</button>` : ""}
        </div>
      </div>

      ${selTpl && devId && tpls[selTpl].devices[devId] ? `
        <div class="card">
          <div class="row" style="margin-bottom:10px">
            ${devIds.map((eid) => `
              <button class="pill ${eid === devId ? "active" : ""}" data-sel-dev="${esc(eid)}">${esc(this._devName(eid))}</button>
            `).join("")}
          </div>
          <div class="row" style="padding:10px; border-radius:8px; background:rgba(128,128,128,0.08); margin-bottom:10px">
            <strong style="font-size:12px">${esc(this.t("templates.quick_fill"))}</strong>
            <label>${esc(this.t("templates.from"))}
              <select id="tpl-q-from">${Array.from({ length: 24 }, (_, h) => `<option value="${h}" ${h === this._tplQState.from ? "selected" : ""}>${String(h).padStart(2, "0")}:00</option>`).join("")}</select>
            </label>
            <label>${esc(this.t("templates.to"))}
              <select id="tpl-q-to">${Array.from({ length: 24 }, (_, h) => `<option value="${h}" ${h === this._tplQState.to ? "selected" : ""}>${String(h).padStart(2, "0")}:59</option>`).join("")}</select>
            </label>
            <select id="tpl-q-on"><option value="1" ${this._tplQState.on === "1" ? "selected" : ""}>${esc(this.t("on"))}</option><option value="0" ${this._tplQState.on === "0" ? "selected" : ""}>${esc(this.t("off"))}</option></select>
            <input type="number" id="tpl-q-temp" step="0.5" value="${esc(tplTempVal)}" style="width:80px">
            <button class="btn btn-primary btn-sm" id="btn-template-quick-fill">${esc(this.t("buttons.apply"))}</button>
          </div>
          <div class="hour-grid">
            ${tpls[selTpl].devices[devId].map((cell, h) => `
              <div class="hour-cell ${cell.on ? "" : "off"}">
                <div class="hour-hdr">
                  <span>${String(h).padStart(2, "0")}:00</span>
                  <button class="btn btn-sm ${cell.on ? "btn-ok" : ""}" data-tpl-toggle="${h}">${esc(cell.on ? this.t("on") : this.t("off"))}</button>
                </div>
                <input type="number" step="0.5" data-tpl-temp="${h}" value="${cell.temp}" ${cell.on ? "" : "disabled"}>
              </div>
            `).join("")}
          </div>
        </div>
      ` : ""}
    `;
  }

  _renderLearning(status, sched) {
    const lr = status.learning || {};
    const ld = this._learnDraft;
    const devIds = Object.keys(sched.devices || {});
    const devId = this._selectedDevice && devIds.includes(this._selectedDevice) ? this._selectedDevice : devIds[0];
    const statusBadge = lr.active
      ? `<span class="badge badge-purple">● ${esc(this.t("learning.status_active"))}</span>`
      : (lr.has_data
        ? `<span class="badge badge-ok">${esc(this.t("learning.status_completed"))}</span>`
        : `<span class="badge badge-muted">${esc(this.t("learning.status_idle"))}</span>`);

    const preview = lr.preview || {};
    let previewHours = [];
    if (devId && preview[devId]) {
      if (lr.mode === "template") {
        previewHours = Array.isArray(preview[devId]) ? preview[devId] : [];
      } else {
        previewHours = preview[devId]?.[this._learnPreviewWeek]?.[this._learnPreviewDay] || [];
      }
    }
    const maxWeeks = Math.max(1, Math.min(4, lr.recorded_weeks || 1));

    return `
      <div class="card">
        <div class="row" style="justify-content:space-between; margin-bottom:8px">
          <h2 style="margin:0">${esc(this.t("learning.title"))}</h2>
          ${statusBadge}
        </div>
        <p style="font-size:13px; opacity:.85; margin-top:0">${esc(this.t("learning.hint"))}</p>

        <div class="grid-form">
          <label>${esc(this.t("learning.mode"))}
            <select id="lr-mode" ${lr.active ? "disabled" : ""}>
              <option value="cycle" ${ld.mode === "cycle" ? "selected" : ""}>${esc(this.t("learning.mode_cycle"))}</option>
              <option value="template" ${ld.mode === "template" ? "selected" : ""}>${esc(this.t("learning.mode_template"))}</option>
            </select>
          </label>
          ${ld.mode === "cycle" ? `
            <label>${esc(this.t("learning.duration"))}
              <select id="lr-duration" ${lr.active ? "disabled" : ""}>
                <option value="1" ${ld.durationDays === 1 ? "selected" : ""}>${esc(this.t("learning.dur_1d"))}</option>
                <option value="7" ${ld.durationDays === 7 ? "selected" : ""}>${esc(this.t("learning.dur_1w"))}</option>
                <option value="14" ${ld.durationDays === 14 ? "selected" : ""}>${esc(this.t("learning.dur_2w"))}</option>
                <option value="21" ${ld.durationDays === 21 ? "selected" : ""}>${esc(this.t("learning.dur_3w"))}</option>
                <option value="28" ${ld.durationDays === 28 ? "selected" : ""}>${esc(this.t("learning.dur_4w"))}</option>
              </select>
            </label>
          ` : `
            <label>${esc(this.t("learning.template_name"))}
              <input type="text" id="lr-tpl-name" value="${esc(ld.templateName)}" placeholder="${esc(this.t("learning.template_name_placeholder"))}" ${lr.active ? "disabled" : ""}>
            </label>
          `}
          <label>${esc(this.t("learning.target_season"))}
            <select id="lr-season" ${lr.active ? "disabled" : ""}>
              <option value="winter" ${ld.season === "winter" ? "selected" : ""}>${esc(this.t("schedule.winter_profile"))}</option>
              <option value="summer" ${ld.season === "summer" ? "selected" : ""}>${esc(this.t("schedule.summer_profile"))}</option>
            </select>
          </label>
        </div>

        <div class="row" style="margin-top:14px">
          ${!lr.active ? `<button class="btn btn-ok" id="btn-lr-start">${esc(this.t("buttons.learning_start"))}</button>` : ""}
          ${lr.active ? `<button class="btn btn-warn" id="btn-lr-stop">${esc(this.t("buttons.learning_stop"))}</button>` : ""}
          ${lr.has_data ? `<button class="btn btn-primary" id="btn-lr-apply">${esc(this.t("buttons.learning_apply"))}</button>` : ""}
          ${(lr.active || lr.has_data) ? `<button class="btn btn-danger" id="btn-lr-discard">${esc(this.t("buttons.learning_discard"))}</button>` : ""}
        </div>

        ${lr.has_data ? `
          <div style="margin-top:10px">
            <label class="inline-check">
              <input type="checkbox" id="lr-merge-only" ${ld.mergeOnly ? "checked" : ""}>
              <span>${esc(this.t("learning.merge_only"))}</span>
            </label>
          </div>
        ` : ""}
      </div>

      ${(lr.active || lr.has_data) ? `
        <div class="card">
          <h2>${esc(this.t("learning.status_title"))}</h2>
          <div class="progress-track"><div class="progress-fill" style="width:${Math.min(100, lr.progress_pct || 0)}%"></div></div>
          <div class="grid-stats">
            <div class="stat"><div class="lbl">${esc(this.t("learning.progress"))}</div><div class="val">${lr.progress_pct ?? 0} %</div></div>
            <div class="stat"><div class="lbl">${esc(this.t("learning.started_at"))}</div><div class="val" style="font-size:14px">${esc(lr.started_at || "—")}</div></div>
            <div class="stat"><div class="lbl">${esc(this.t("learning.ends_at"))}</div><div class="val" style="font-size:14px">${esc(lr.ends_at || "—")}</div></div>
            <div class="stat"><div class="lbl">${esc(this.t("learning.samples"))}</div><div class="val">${lr.total_samples ?? 0}</div></div>
            <div class="stat"><div class="lbl">${esc(this.t("learning.sampled_slots"))}</div><div class="val">${lr.sampled_slots ?? 0}</div></div>
          </div>
        </div>
      ` : ""}

      <div class="card">
        <h2>${esc(this.t("learning.preview_title"))}</h2>
        ${!lr.has_data || !devId ? `<p style="font-size:13px;opacity:.75;margin:0">${esc(this.t("learning.preview_empty"))}</p>` : `
          <div class="row" style="margin-bottom:10px">
            ${devIds.map((eid) => `<button class="pill ${eid === devId ? "active" : ""}" data-sel-dev="${esc(eid)}">${esc(this._devName(eid))}</button>`).join("")}
          </div>
          ${lr.mode !== "template" ? `
            <div class="row" style="margin-bottom:10px">
              ${Array.from({ length: maxWeeks }, (_, i) => String(i + 1)).map((w) =>
                `<button class="pill ${this._learnPreviewWeek === w ? "active" : ""}" data-lr-week="${w}">${esc(this.t("schedule.week_tab", { w }))}</button>`
              ).join("")}
              <span style="opacity:.4">|</span>
              ${DAY_KEYS.map((dk) =>
                `<button class="pill ${this._learnPreviewDay === dk ? "active" : ""}" data-lr-day="${dk}">${esc(this.t(`days.${dk}`))}</button>`
              ).join("")}
            </div>
          ` : ""}
          <div class="hour-grid">
            ${Array.from({ length: 24 }, (_, h) => {
              const cell = previewHours[h];
              if (!cell) {
                return `
                  <div class="hour-cell empty">
                    <div class="hour-hdr"><span>${String(h).padStart(2, "0")}:00</span><span>${esc(this.t("learning.no_sample"))}</span></div>
                  </div>
                `;
              }
              return `
                <div class="hour-cell ${cell.on ? "" : "off"}">
                  <div class="hour-hdr">
                    <span>${String(h).padStart(2, "0")}:00</span>
                    <span class="badge ${cell.on ? "badge-ok" : "badge-muted"}">${esc(cell.on ? this.t("on") : this.t("off"))}</span>
                  </div>
                  <div style="text-align:center;font-weight:700;font-size:15px">${cell.on ? cell.temp + " °C" : esc(this.t("off"))}</div>
                  <div style="text-align:center;font-size:11px;opacity:.7">${esc(this.t("learning.samples_abbr", { n: cell.samples }))}</div>
                </div>
              `;
            }).join("")}
          </div>
        `}
      </div>
    `;
  }

  _renderDevices(sched) {
    const adv = this._isAdvanced();
    const devs = sched.devices || {};
    const allDevIds = Object.keys(devs);
    const fancoilIds = Object.entries(devs).filter(([, d]) => d.type === "fancoil").map(([eid]) => eid);
    const circuits = sched.heating_circuits || [];
    const rooms = sched.rooms || [];
    const tempSensors = this._data?.available_temp_sensors || [];
    const humSensors = this._data?.available_humidity_sensors || [];
    const winSensors = this._data?.available_window_sensors || [];
    const ctrlEntities = this._data?.available_circuit_control_entities || [];
    const powerSensors = this._data?.available_power_sensors || [];
    const stageEntities = this._data?.available_stage_entities || [];
    const gasIndEntities = this._data?.available_gas_indicator_entities || [];
    const pgasList = sched.passive_gas_convectors || [];
    const hasGasConvSub = Boolean(this._data?.status?.subsystems?.has_gas_convector || this._configDraft?.has_gas_convector);
    const wallCandidates = (this._data?.available_climate_entities || []).filter((cl) => !allDevIds.includes(cl.entity_id));
    const warnings = this._collectConfigWarnings(sched);
    const hasErr = warnings.some((w) => w.level === "error");

    const healthBanner = warnings.length === 0
      ? `<div class="card card-ok" style="padding:10px 14px;font-size:13px"><strong>✓ ${esc(this.t("devices.health_title"))}:</strong> ${esc(this.t("devices.health_ok"))}</div>`
      : `<div class="card ${hasErr ? "card-err" : "card-warn"}" style="padding:12px 16px">
           <div class="row" style="justify-content:space-between;margin-bottom:6px">
             <strong>⚠ ${esc(this.t("devices.health_title"))}</strong>
             <span class="badge ${hasErr ? "badge-err" : "badge-warn"}">${esc(this.t("devices.health_issues_count", { count: warnings.length }))}</span>
           </div>
           <ul style="margin:0;padding-left:18px;font-size:13px;line-height:1.45">
             ${warnings.map((w) => `<li style="margin:3px 0">${esc(w.text)}${w.fixTab ? ` <button type="button" class="btn btn-sm" style="margin-left:6px;padding:2px 8px;font-size:11px" data-fix-tab="${esc(w.fixTab)}" data-fix-cat="${esc(w.fixCat || "")}" data-fix-search="${esc(w.fixSearch || "")}">${esc(this.t("settings_v2.fix_btn"))}</button>` : ""}</li>`).join("")}
           </ul>
         </div>`;

    const groupedIds = new Set(rooms.flatMap((rm) => rm.devices || []));
    const standaloneIds = allDevIds.filter((did) => !groupedIds.has(did));

    const roomsBody = `
      <p style="font-size:13px; opacity:.8; margin-top:0">${esc(this.t("devices.rooms_hint"))}</p>
      <div style="overflow-x:auto">
        <table>
          <thead>
            <tr>
              <th>${esc(this.t("devices.room_name"))}</th>
              <th>${esc(this.t("devices.room_temp_sensor"))}</th>
              ${adv ? `<th>${esc(this.t("devices.room_humidity_sensor"))}</th>` : ""}
              <th>${esc(this.t("devices.room_presence_col"))}</th>
              <th title="${esc(this.t("devices.room_frost_hint"))}">${esc(this.t("devices.room_frost_col"))}</th>
              <th>${esc(this.t("devices.room_devices"))}</th>
              <th>${esc(this.t("devices.room_wall_thermostats"))}</th>
              <th title="${esc(this.t("devices.room_wall_display_only_hint"))}">${esc(this.t("devices.room_wall_display_only"))}</th>
              <th></th>
            </tr>
          </thead>
          <tbody>
            ${rooms.length === 0 ? `<tr><td colspan="${adv ? 9 : 8}">${esc(this.t("devices.rooms_empty"))}</td></tr>` : ""}
            ${rooms.map((rm, idx) => {
              const mMode = rm.mirror_mode === "follow_active" ? "follow_active" : "per_device";
              const hybridAssigned = rm.hybrid_mirror_thermostats || [];
              const hybridAvailable = wallCandidates.filter((cl) => !hybridAssigned.includes(cl.entity_id));
              return `
              <tr>
                <td><input type="text" data-room-name="${idx}" value="${esc(rm.name)}" placeholder="${esc(this.t("devices.room_name_placeholder"))}" style="min-width:130px"></td>
                <td>
                  <select data-room-sensor="${idx}" style="max-width:200px">
                    <option value="">${esc(this.t("none_selected"))}</option>
                    ${tempSensors.map((s) => `<option value="${esc(s.entity_id)}" ${rm.room_temp_sensor === s.entity_id ? "selected" : ""}>${esc(s.name)}</option>`).join("")}
                  </select>
                </td>
                ${adv ? `
                  <td>
                    <select data-room-hum="${idx}" style="max-width:190px">
                      <option value="">${esc(this.t("none"))}</option>
                      ${humSensors.map((s) => `<option value="${esc(s.entity_id)}" ${rm.room_humidity_sensor === s.entity_id ? "selected" : ""}>${esc(s.name)}</option>`).join("")}
                    </select>
                  </td>
                ` : ""}
                <td>
                  <div style="min-width:190px;display:flex;flex-direction:column;gap:4px">
                    <label class="inline-check" style="font-size:12px">
                      <input type="checkbox" data-room-pres-en="${idx}" ${rm.presence_enabled ? "checked" : ""}>
                      <span>${esc(this.t("devices.room_presence_en"))}</span>
                    </label>
                    <select data-room-pres-sensor="${idx}" style="font-size:12px;padding:4px 6px">
                      <option value="">${esc(this.t("none"))}</option>
                      ${(this._data?.available_presence_entities || []).map((ps) => `<option value="${esc(ps.entity_id)}" ${rm.presence_sensor === ps.entity_id ? "selected" : ""}>${esc(ps.name)}</option>`).join("")}
                    </select>
                    ${rm.presence_enabled ? `
                      <div class="row" style="gap:4px;font-size:11px">
                        <input type="number" min="5" max="240" step="5" style="width:62px;padding:3px 5px" title="${esc(this.t("devices.room_presence_delay"))}" data-room-pres-delay="${idx}" value="${rm.presence_away_delay_min ?? 45}">
                        <span>p</span>
                        <input type="number" min="0.5" max="5" step="0.5" style="width:56px;padding:3px 5px" title="${esc(this.t("devices.room_presence_delta"))}" data-room-pres-delta="${idx}" value="${rm.presence_setback_delta ?? 1.5}">
                        <span>°C</span>
                      </div>
                    ` : ""}
                  </div>
                </td>
                <td>
                  <div style="min-width:125px;display:flex;flex-direction:column;gap:4px" title="${esc(this.t("devices.room_frost_hint"))}">
                    <label class="inline-check" style="font-size:12px">
                      <input type="checkbox" data-room-frost-en="${idx}" ${rm.frost_enabled !== false ? "checked" : ""}>
                      <span>${esc(this.t("devices.room_frost_en"))}</span>
                    </label>
                    ${rm.frost_enabled !== false ? `
                      <div class="row" style="gap:4px;font-size:11px;align-items:center">
                        <input type="number" min="3" max="20" step="0.5" style="width:68px;padding:3px 5px" placeholder="${esc(this.t("devices.room_frost_placeholder"))}" data-room-frost-temp="${idx}" value="${rm.frost_temp != null ? rm.frost_temp : ""}">
                        <span>°C</span>
                      </div>
                    ` : ""}
                  </div>
                </td>
                <td>
                  <div style="max-height:145px;overflow:auto;min-width:185px">
                    ${allDevIds.map((did) => `<label class="inline-check" style="margin:3px 0">
                      <input type="checkbox" data-room-dev="${idx}" value="${esc(did)}" ${(rm.devices || []).includes(did) ? "checked" : ""}>
                      <span>${esc(this._devName(did))}</span>
                    </label>`).join("")}
                    ${!allDevIds.length ? `<small>${esc(this.t("none"))}</small>` : ""}
                  </div>
                </td>
                <td>
                  <div style="min-width:250px;display:flex;flex-direction:column;gap:8px">
                    <select data-room-mirror-mode="${idx}" style="width:100%;font-size:12px;font-weight:600">
                      <option value="follow_active" ${mMode === "follow_active" ? "selected" : ""}>★ ${esc(this.t("devices.room_mirror_mode_hybrid"))}</option>
                      <option value="per_device" ${mMode === "per_device" ? "selected" : ""}>${esc(this.t("devices.room_mirror_mode_per_device"))}</option>
                    </select>
                    ${mMode === "follow_active" ? `
                      <div style="padding:7px 9px;border-radius:6px;background:rgba(106,27,154,0.12);border:1px solid rgba(106,27,154,0.35)">
                        <div style="font-size:11px;opacity:.85;margin-bottom:6px;line-height:1.35">${esc(this.t("devices.room_hybrid_mirror_hint"))}</div>
                        ${hybridAssigned.length ? `
                          <div class="row" style="gap:4px;margin-bottom:6px">
                            ${hybridAssigned.map((mid) => `
                              <span class="badge badge-purple" style="display:inline-flex;align-items:center;gap:4px">
                                <span>${esc(this._devName(mid))}</span>
                                <button type="button" data-del-room-hybrid-mirror="${idx}" data-mirror-id="${esc(mid)}" style="border:none;background:transparent;color:#fff;cursor:pointer;font-weight:700;padding:0 2px">×</button>
                              </span>
                            `).join("")}
                          </div>
                        ` : ""}
                        <select data-add-room-hybrid-mirror="${idx}" style="width:100%;font-size:12px;padding:4px 6px">
                          <option value="">${esc(this.t("devices.add_mirror_placeholder"))}</option>
                          ${hybridAvailable.map((cl) => `<option value="${esc(cl.entity_id)}">${esc(cl.name)} (${esc(cl.entity_id)})</option>`).join("")}
                        </select>
                      </div>
                    ` : `
                      ${!(rm.devices || []).length
                        ? `<small style="opacity:.65">${esc(this.t("devices.no_room_devices_yet"))}</small>`
                        : (rm.devices || []).map((did) => {
                            const dObj = devs[did];
                            if (!dObj) return "";
                            const assigned = dObj.mirror_thermostats || [];
                            const available = wallCandidates.filter((cl) => !assigned.includes(cl.entity_id));
                            return `
                              <div style="padding:6px 8px;border-radius:6px;background:rgba(128,128,128,0.08)">
                                <div style="font-size:12px;font-weight:600;margin-bottom:4px">
                                  ${dObj.type === "ac" ? "❄" : "🔥"} ${esc(this._devName(did))}
                                </div>
                                ${assigned.length ? `
                                  <div class="row" style="gap:4px;margin-bottom:4px">
                                    ${assigned.map((mid) => `
                                      <span class="badge badge-info" style="display:inline-flex;align-items:center;gap:4px">
                                        <span>${esc(this._devName(mid))}</span>
                                        <button type="button" data-del-dev-mirror="${esc(did)}" data-mirror-id="${esc(mid)}" style="border:none;background:transparent;color:#fff;cursor:pointer;font-weight:700;padding:0 2px">×</button>
                                      </span>
                                    `).join("")}
                                  </div>
                                ` : ""}
                                <select data-add-dev-mirror="${esc(did)}" style="width:100%;font-size:12px;padding:4px 6px">
                                  <option value="">${esc(this.t("devices.add_mirror_placeholder"))}</option>
                                  ${available.map((cl) => `<option value="${esc(cl.entity_id)}">${esc(cl.name)} (${esc(cl.entity_id)})</option>`).join("")}
                                </select>
                              </div>
                            `;
                          }).join("")}
                    `}
                  </div>
                </td>
                <td style="text-align:center"><input type="checkbox" title="${esc(this.t("devices.room_wall_display_only_hint"))}" data-room-display-only="${idx}" ${rm.wall_display_only ? "checked" : ""}></td>
                <td><button class="btn btn-danger btn-sm" data-del-room="${idx}">${esc(this.t("buttons.delete"))}</button></td>
              </tr>
              `;
            }).join("")}
          </tbody>
        </table>
      </div>
      ${standaloneIds.length ? `
        <div style="margin-top:14px;padding-top:12px;border-top:1px solid var(--divider-color,#333)">
          <h3 style="margin:0 0 4px 0">${esc(this.t("devices.unassigned_mirrors_title"))}</h3>
          <p style="font-size:12px;opacity:.75;margin:0 0 8px 0">${esc(this.t("devices.unassigned_mirrors_hint"))}</p>
          <div class="grid-form">
            ${standaloneIds.map((did) => {
              const dObj = devs[did];
              const assigned = dObj?.mirror_thermostats || [];
              const available = wallCandidates.filter((cl) => !assigned.includes(cl.entity_id));
              return `
                <div class="stat">
                  <div style="font-size:12px;font-weight:600;margin-bottom:6px">${dObj.type === "ac" ? "❄" : "🔥"} ${esc(this._devName(did))}</div>
                  ${assigned.length ? `
                    <div class="row" style="gap:4px;margin-bottom:6px">
                      ${assigned.map((mid) => `
                        <span class="badge badge-info" style="display:inline-flex;align-items:center;gap:4px">
                          <span>${esc(this._devName(mid))}</span>
                          <button type="button" data-del-dev-mirror="${esc(did)}" data-mirror-id="${esc(mid)}" style="border:none;background:transparent;color:#fff;cursor:pointer;font-weight:700;padding:0 2px">×</button>
                        </span>
                      `).join("")}
                    </div>
                  ` : ""}
                  <select data-add-dev-mirror="${esc(did)}" style="width:100%;font-size:12px;padding:4px 6px">
                    <option value="">${esc(this.t("devices.add_mirror_placeholder"))}</option>
                    ${available.map((cl) => `<option value="${esc(cl.entity_id)}">${esc(cl.name)} (${esc(cl.entity_id)})</option>`).join("")}
                  </select>
                </div>
              `;
            }).join("")}
          </div>
        </div>
      ` : ""}
    `;

    const emittersBody = `
      <p style="font-size:13px; opacity:.8; margin-top:0">${esc(this.t("devices.hint"))}</p>
      ${adv ? `
        <p style="font-size:13px; opacity:.8">${esc(this.t("devices.window_sensor_hint"))}</p>
        <div class="stat" style="margin:10px 0 12px 0; border-left:3px solid #ef6c00; font-size:12px; line-height:1.45">
          <strong>⚠ ${esc(this.t("devices.hyst_warning_title"))}</strong><br>
          ${esc(this.t("devices.hyst_warning_body"))}
        </div>
      ` : `<p style="font-size:12px; opacity:.75; margin-top:0">${esc(this.t("devices.hyst_hidden_simple_hint"))}</p>`}
      <div style="overflow-x:auto">
        <table>
          <thead>
            <tr>
              <th>${esc(this.t("devices.col_device"))}</th>
              <th>${esc(this.t("devices.col_type"))}</th>
              <th>${esc(this.t("devices.col_enabled"))}</th>
              <th>${esc(this.t("devices.col_priority"))}</th>
              <th>${esc(this.t("devices.col_offset"))}</th>
              ${adv ? `<th>${esc(this.t("devices.col_hysteresis"))}</th>` : ""}
              <th title="${esc(this.t("devices.can_trigger_pump_hint"))}">${esc(this.t("devices.col_can_trigger_pump"))}</th>
              <th>${esc(this.t("devices.col_can_cool"))}</th>
              <th>${esc(this.t("devices.col_room_sensor"))}</th>
              <th>${esc(this.t("devices.col_isolation_valve"))}</th>
              <th>${esc(this.t("devices.col_window_sensor"))}</th>
            </tr>
          </thead>
          <tbody>
            ${Object.entries(devs).map(([eid, d]) => {
              const liveDev = this._data?.status?.devices?.[eid] || {};
              const assignedRoom = rooms.find((rm) => (rm.devices || []).includes(eid));
              const hasRoomSensor = Boolean(d.room_temp_sensor || assignedRoom?.room_temp_sensor);
              const isGeneric = Boolean(liveDev.is_generic_thermostat);
              const hystCell = d.type === "ac"
                ? `<span style="font-size:11px;opacity:.65" title="${esc(this.t("devices.hyst_ac_disabled_tip"))}">${esc(this.t("devices.hyst_ac_disabled"))}</span>`
                : !hasRoomSensor
                ? `<span style="font-size:11px;opacity:.65">${esc(this.t("devices.hyst_need_sensor"))}</span>`
                : `<div class="row" style="gap:4px;flex-wrap:nowrap">
                     <input type="number" min="0" max="3" step="0.1" style="width:62px" title="${esc(this.t("devices.hyst_on_lbl"))}" placeholder="${esc(this.t("devices.hyst_on_lbl"))}" data-dev-hyst-on="${esc(eid)}" value="${d.hysteresis_on ?? 0}">
                     <span style="opacity:.5">/</span>
                     <input type="number" min="0" max="3" step="0.1" style="width:62px" title="${esc(this.t("devices.hyst_off_lbl"))}" placeholder="${esc(this.t("devices.hyst_off_lbl"))}" data-dev-hyst-off="${esc(eid)}" value="${d.hysteresis_off ?? 0}">
                   </div>
                   ${isGeneric ? `<div style="font-size:10px;color:#ffb74d;margin-top:3px;max-width:170px">⚠ ${esc(this.t("devices.hyst_generic_warn"))}</div>` : ""}`;
              return `
              <tr>
                <td><strong>${esc(this._devName(eid))}</strong><br><small style="opacity:.65">${esc(eid)}</small></td>
                <td>
                  ${d.type === "ac"
                    ? esc(this.t("device_type_ac"))
                    : d.type === "gas_convector"
                    ? `<div><strong>🔥 ${esc(this.t("device_type_gas_convector"))}</strong><br><small style="opacity:.7">${esc(eid.startsWith("switch.") || eid.startsWith("input_boolean.") ? "On/Off relé" : "Termosztát")}</small></div>`
                    : d.type === "direct_electric"
                    ? `<div style="display:flex;flex-direction:column;gap:4px;min-width:170px">
                        <select data-dev-emitter-type="${esc(eid)}" style="font-size:12px;padding:4px 6px">
                          <option value="electric_convector" ${(d.emitter_type || "electric_convector") === "electric_convector" ? "selected" : ""}>⚡ ${esc(this.t("scada.emitter_electric_convector"))}</option>
                          <option value="fan_heater" ${d.emitter_type === "fan_heater" ? "selected" : ""}>💨 ${esc(this.t("scada.emitter_fan_heater"))}</option>
                          <option value="infrared_panel" ${d.emitter_type === "infrared_panel" ? "selected" : ""}>🔆 ${esc(this.t("scada.emitter_infrared_panel"))}</option>
                          <option value="radiant_heater" ${d.emitter_type === "radiant_heater" ? "selected" : ""}>🟥 ${esc(this.t("scada.emitter_radiant_heater"))}</option>
                          <option value="heating_film" ${d.emitter_type === "heating_film" ? "selected" : ""}>▤ ${esc(this.t("scada.emitter_heating_film"))}</option>
                        </select>
                        <small style="opacity:.72">SCOP 1 · ${esc(eid.startsWith("switch.") || eid.startsWith("input_boolean.") ? "On/Off relé" : "Termosztát")}</small>
                      </div>`
                    : `<select data-dev-emitter-type="${esc(eid)}" title="${esc(this.t("devices.col_emitter_type"))}" style="font-size:12px;padding:4px 6px">
                        <option value="fancoil" ${(d.emitter_type || "fancoil") === "fancoil" ? "selected" : ""}>🌀 ${esc(this.t("scada.emitter_fancoil"))}</option>
                        <option value="radiator" ${d.emitter_type === "radiator" ? "selected" : ""}>▤ ${esc(this.t("scada.emitter_radiator"))}</option>
                        <option value="underfloor" ${d.emitter_type === "underfloor" ? "selected" : ""}>〰 ${esc(this.t("scada.emitter_underfloor"))}</option>
                        <option value="ceiling" ${d.emitter_type === "ceiling" ? "selected" : ""}>▬ ${esc(this.t("scada.emitter_ceiling"))}</option>
                      </select>`}
                </td>
                <td><input type="checkbox" data-dev-en="${esc(eid)}" ${d.enabled ? "checked" : ""}></td>
                <td>
                  ${(d.type === "ac" || d.type === "direct_electric")
                    ? `<input type="number" min="1" max="10" style="width:65px" data-dev-prio="${esc(eid)}" value="${d.priority || 1}">`
                    : "—"}
                </td>
                <td>
                  <input type="number" min="-5" max="5" step="0.5" style="width:72px" data-dev-offset="${esc(eid)}" value="${d.temp_offset ?? 0}">
                </td>
                ${adv ? `<td>${hystCell}</td>` : ""}
                <td style="text-align:center" title="${esc(this.t("devices.can_trigger_pump_hint"))}">
                  ${d.type === "fancoil"
                    ? `<input type="checkbox" data-dev-pump-trig="${esc(eid)}" ${d.can_trigger_pump !== false ? "checked" : ""}>`
                    : "—"}
                </td>
                <td>
                  <input type="checkbox" data-dev-cool="${esc(eid)}" ${(d.can_cool ?? (d.type === "ac")) ? "checked" : ""}>
                </td>
                <td>
                  <select data-dev-room="${esc(eid)}" style="max-width:240px">
                    <option value="">${esc(this.t("none_selected"))}</option>
                    ${tempSensors.map((s) => `<option value="${esc(s.entity_id)}" ${d.room_temp_sensor === s.entity_id ? "selected" : ""}>${esc(s.name)} (${esc(s.entity_id)})</option>`).join("")}
                  </select>
                </td>
                <td>
                  ${d.type === "fancoil"
                    ? `<div style="display:flex;flex-direction:column;gap:4px;min-width:190px">
                        <select data-dev-iso-valve="${esc(eid)}" style="max-width:210px;font-size:12px">
                          <option value="">${esc(this.t("none"))}</option>
                          ${ctrlEntities.filter((e) => e.entity_id !== eid).map((e) => `<option value="${esc(e.entity_id)}" ${d.isolation_valve === e.entity_id ? "selected" : ""}>${esc(e.name)} (${esc(e.entity_id)})</option>`).join("")}
                        </select>
                        ${d.isolation_valve ? `
                          <div class="row" style="gap:5px;align-items:center;font-size:11.5px" title="${esc(this.t("devices.valve_delay_hint"))}">
                            <span style="opacity:.8">${esc(this.t("devices.valve_delay_lbl"))}:</span>
                            <input type="number" min="0" max="300" step="5" style="width:66px;padding:3px 5px" data-dev-iso-delay="${esc(eid)}" value="${d.isolation_valve_delay_sec ?? 10}">
                          </div>
                        ` : ""}
                      </div>`
                    : d.type === "direct_electric"
                    ? `<div style="display:flex;flex-direction:column;gap:4px;min-width:210px;font-size:11.5px">
                        <div class="row" style="gap:4px;align-items:center">
                          <span style="opacity:.8">${esc(this.t("devices.power_watts_lbl"))}:</span>
                          <input type="number" min="50" max="15000" step="50" style="width:74px;padding:3px 5px" data-dev-power-w="${esc(eid)}" value="${d.power_watts || 1500}">
                          <span>W</span>
                        </div>
                        <input type="text" style="width:100%;padding:3px 6px;font-size:11.5px" placeholder="${esc(this.t("devices.power_stages_ph"))}" title="${esc(this.t("devices.power_stages_hint"))}" data-dev-power-stages="${esc(eid)}" value="${esc((d.power_stages || []).join(", "))}">
                        <select data-dev-stage-ent="${esc(eid)}" style="max-width:220px;font-size:11.5px" title="${esc(this.t("devices.power_stage_ent_hint"))}">
                          <option value="">${esc(this.t("devices.power_stage_ent_none"))}</option>
                          ${stageEntities.map((e) => `<option value="${esc(e.entity_id)}" ${d.power_stage_entity === e.entity_id ? "selected" : ""}>${esc(e.name)}</option>`).join("")}
                        </select>
                        <select data-dev-power-sensor="${esc(eid)}" style="max-width:220px;font-size:11.5px" title="${esc(this.t("devices.power_sensor_hint"))}">
                          <option value="">${esc(this.t("devices.power_sensor_none"))}</option>
                          ${powerSensors.map((e) => `<option value="${esc(e.entity_id)}" ${d.power_sensor === e.entity_id ? "selected" : ""}>${esc(e.name)}</option>`).join("")}
                        </select>
                        <label class="inline-check" style="margin-top:2px;font-size:11.5px" title="${esc(this.t("devices.frost_only_hint"))}">
                          <input type="checkbox" data-dev-frost-only="${esc(eid)}" ${d.frost_only ? "checked" : ""}>
                          <span>❄ ${esc(this.t("devices.frost_only_lbl"))}</span>
                        </label>
                        <select data-dev-frost-behavior="${esc(eid)}" style="max-width:220px;font-size:11.5px" title="${esc(this.t("devices.frost_behavior_hint"))}">
                          <option value="full" ${(d.frost_behavior || "full") === "full" ? "selected" : ""}>❄ ${esc(this.t("devices.frost_behavior_full"))}</option>
                          <option value="min_stage" ${d.frost_behavior === "min_stage" ? "selected" : ""}>❄ ${esc(this.t("devices.frost_behavior_min_stage"))}</option>
                          <option value="exclude" ${d.frost_behavior === "exclude" ? "selected" : ""}>🚫 ${esc(this.t("devices.frost_behavior_exclude"))}</option>
                        </select>
                      </div>`
                    : d.type === "ac"
                    ? `<div style="display:flex;flex-direction:column;gap:4px;min-width:200px;font-size:11.5px">
                        <div class="row" style="gap:4px;align-items:center">
                          <span style="opacity:.8">${esc(this.t("devices.power_watts_lbl"))}:</span>
                          <input type="number" min="0" max="15000" step="50" style="width:74px;padding:3px 5px" data-dev-power-w="${esc(eid)}" value="${d.power_watts || 0}" placeholder="auto">
                          <span>W</span>
                        </div>
                        <select data-dev-power-sensor="${esc(eid)}" style="max-width:220px;font-size:11.5px" title="${esc(this.t("devices.power_sensor_hint"))}">
                          <option value="">${esc(this.t("devices.power_sensor_none"))}</option>
                          ${powerSensors.map((e) => `<option value="${esc(e.entity_id)}" ${d.power_sensor === e.entity_id ? "selected" : ""}>${esc(e.name)}</option>`).join("")}
                        </select>
                      </div>`
                    : "—"}
                </td>
                <td>
                  <div style="max-height:150px;overflow:auto;min-width:210px">
                    ${winSensors.map((s) => `<label class="inline-check" style="margin:4px 0">
                      <input type="checkbox" data-dev-win="${esc(eid)}" value="${esc(s.entity_id)}" ${(d.window_sensors || (d.window_sensor ? [d.window_sensor] : [])).includes(s.entity_id) ? "checked" : ""}>
                      <span>${esc(s.name)}</span>
                    </label>`).join("")}
                    ${!winSensors.length ? `<small>${esc(this.t("none"))}</small>` : ""}
                  </div>
                </td>
              </tr>
              `;
            }).join("")}
          </tbody>
        </table>
      </div>
    `;

    const circuitsBody = `
      <p style="font-size:13px; opacity:.8; margin-top:0">${esc(this.t("devices.circuits_hint"))}</p>
      <p style="font-size:12px; opacity:.8; margin-top:0">${esc(this.t("devices.circuits_cooling_hint"))}</p>
      <div style="overflow-x:auto">
        <table>
          <thead>
            <tr>
              <th>${esc(this.t("devices.circuit_name"))}</th>
              <th>${esc(this.t("devices.col_enabled"))}</th>
              <th>${esc(this.t("devices.circuit_control"))}</th>
              <th>${esc(this.t("devices.circuit_ctrl_type"))}</th>
              <th>${esc(this.t("devices.circuit_auto_shutoff"))}</th>
              <th>${esc(this.t("devices.circuit_allow_cooling"))}</th>
              <th title="${esc(this.t("devices.circuit_bypass_hint"))}">${esc(this.t("devices.circuit_bypass"))}</th>
              <th>${esc(this.t("devices.circuit_flow_sensor"))}</th>
              <th>${esc(this.t("devices.circuit_return_sensor"))}</th>
              <th>${esc(this.t("devices.circuit_devices"))}</th>
              <th></th>
            </tr>
          </thead>
          <tbody>
            ${circuits.length === 0 ? `<tr><td colspan="11">${esc(this.t("devices.circuits_empty"))}</td></tr>` : ""}
            ${circuits.map((c, idx) => `
              <tr>
                <td><input type="text" data-circ-name="${idx}" value="${esc(c.name)}" placeholder="${esc(this.t("devices.circuit_name_placeholder"))}" style="min-width:140px"></td>
                <td><input type="checkbox" data-circ-en="${idx}" ${c.enabled ? "checked" : ""}></td>
                <td>
                  <select data-circ-ctrl="${idx}" style="max-width:240px">
                    <option value="">${esc(this.t("none_selected"))}</option>
                    ${ctrlEntities.map((e) => `<option value="${esc(e.entity_id)}" ${c.control_entity === e.entity_id ? "selected" : ""}>${esc(e.name)} (${esc(e.entity_id)})</option>`).join("")}
                  </select>
                </td>
                <td>
                  <div style="display:flex;flex-direction:column;gap:4px;min-width:155px">
                    <select data-circ-ctrl-type="${idx}" style="font-size:12px;padding:4px 6px">
                      <option value="valve" ${(c.control_type || "valve") === "valve" ? "selected" : ""}>${esc(this.t("devices.circuit_ctrl_valve"))}</option>
                      <option value="pump" ${c.control_type === "pump" ? "selected" : ""}>${esc(this.t("devices.circuit_ctrl_pump"))}</option>
                    </select>
                    ${c.control_entity && (c.control_type || "valve") !== "pump" ? `
                      <div class="row" style="gap:5px;align-items:center;font-size:11.5px" title="${esc(this.t("devices.valve_delay_hint"))}">
                        <span style="opacity:.8">${esc(this.t("devices.valve_delay_lbl"))}:</span>
                        <input type="number" min="0" max="300" step="5" style="width:66px;padding:3px 5px" data-circ-valve-delay="${idx}" value="${c.valve_open_delay_sec ?? 10}">
                      </div>
                    ` : ""}
                  </div>
                </td>
                <td><input type="checkbox" data-circ-shutoff="${idx}" ${c.auto_shutoff !== false ? "checked" : ""}></td>
                <td><input type="checkbox" data-circ-cool="${idx}" ${c.allow_cooling ? "checked" : ""}></td>
                <td style="text-align:center"><input type="checkbox" title="${esc(this.t("devices.circuit_bypass_hint"))}" data-circ-bypass="${idx}" ${c.is_bypass_circuit ? "checked" : ""}></td>
                <td>
                  <select data-circ-flow="${idx}" style="max-width:200px">
                    <option value="">${esc(this.t("none"))}</option>
                    ${tempSensors.map((s) => `<option value="${esc(s.entity_id)}" ${c.flow_temp_sensor === s.entity_id ? "selected" : ""}>${esc(s.name)}</option>`).join("")}
                  </select>
                </td>
                <td>
                  <select data-circ-ret="${idx}" style="max-width:200px">
                    <option value="">${esc(this.t("none"))}</option>
                    ${tempSensors.map((s) => `<option value="${esc(s.entity_id)}" ${c.return_temp_sensor === s.entity_id ? "selected" : ""}>${esc(s.name)}</option>`).join("")}
                  </select>
                </td>
                <td>
                  <div style="max-height:130px;overflow:auto;min-width:190px">
                    ${fancoilIds.map((fid) => `<label class="inline-check" style="margin:3px 0">
                      <input type="checkbox" data-circ-dev="${idx}" value="${esc(fid)}" ${(c.devices || []).includes(fid) ? "checked" : ""}>
                      <span>${esc(this._devName(fid))}</span>
                    </label>`).join("")}
                    ${!fancoilIds.length ? `<small>${esc(this.t("none"))}</small>` : ""}
                  </div>
                </td>
                <td><button class="btn btn-danger btn-sm" data-del-circ="${idx}">${esc(this.t("buttons.delete"))}</button></td>
              </tr>
            `).join("")}
          </tbody>
        </table>
      </div>
    `;

    const pgasBody = `
      <p style="font-size:12.5px; opacity:.82; margin-top:0">${esc(this.t("devices.pgas_hint"))}</p>
      <div style="overflow-x:auto">
        <table>
          <thead>
            <tr>
              <th>${esc(this.t("devices.pgas_col_name"))}</th>
              <th>${esc(this.t("devices.col_type"))}</th>
              <th>${esc(this.t("devices.pgas_col_room"))}</th>
              <th>${esc(this.t("devices.pgas_col_indicator"))}</th>
              <th>${esc(this.t("devices.pgas_col_threshold"))}</th>
              <th>${esc(this.t("devices.col_enabled"))}</th>
              <th></th>
            </tr>
          </thead>
          <tbody>
            ${pgasList.length === 0 ? `<tr><td colspan="7">${esc(this.t("devices.pgas_empty"))}</td></tr>` : ""}
            ${pgasList.map((pg, idx) => {
              const pem = pg.emitter_type || "gas_convector";
              const isHydr = ["radiator", "fancoil", "underfloor", "ceiling"].includes(pem);
              const isFollowPump = Boolean(pg.follow_pump) && isHydr && !String(pg.indicator_entity || "").trim();
              const noInd = (!isFollowPump) && !String(pg.indicator_entity || "").trim();
              const isBin = String(pg.indicator_entity || "").startsWith("binary_sensor.");
              return `
              <tr style="${noInd ? "background:rgba(245,158,11,0.12)" : ""}">
                <td><input type="text" data-pgas-name="${idx}" value="${esc(pg.name || "")}" style="min-width:130px"></td>
                <td>
                  <select data-pgas-type="${idx}" style="font-size:12px;padding:4px 6px">
                    <option value="gas_convector" ${pem === "gas_convector" ? "selected" : ""}>🔥 ${esc(this.t("scada.emitter_gas_convector"))}</option>
                    <option value="electric_convector" ${pem === "electric_convector" ? "selected" : ""}>⚡ ${esc(this.t("scada.emitter_electric_convector"))}</option>
                    <option value="radiant_heater" ${pem === "radiant_heater" ? "selected" : ""}>🟥 ${esc(this.t("scada.emitter_radiant_heater"))}</option>
                    <option value="infrared_panel" ${pem === "infrared_panel" ? "selected" : ""}>🔆 ${esc(this.t("scada.emitter_infrared_panel"))}</option>
                    <option value="fan_heater" ${pem === "fan_heater" ? "selected" : ""}>💨 ${esc(this.t("scada.emitter_fan_heater"))}</option>
                    <option value="heating_film" ${pem === "heating_film" ? "selected" : ""}>▤ ${esc(this.t("scada.emitter_heating_film"))}</option>
                    <option value="radiator" ${pem === "radiator" ? "selected" : ""}>▤ ${esc(this.t("scada.emitter_radiator"))}</option>
                  </select>
                </td>
                <td>
                  <select data-pgas-room="${idx}" style="max-width:190px">
                    <option value="">${esc(this.t("none_selected"))}</option>
                    ${rooms.map((rm) => `<option value="${esc(rm.id)}" ${pg.room_id === rm.id ? "selected" : ""}>${esc(rm.name)}</option>`).join("")}
                  </select>
                </td>
                <td>
                  <select data-pgas-ind="${idx}" style="max-width:250px;${noInd ? "border-color:#ef4444" : ""}">
                    <option value="" ${noInd ? "selected" : ""}>${esc(this.t("devices.pgas_ind_none"))}</option>
                    ${isHydr ? `<option value="__follow_pump__" ${isFollowPump ? "selected" : ""}>🔄 ${esc(this.t("devices.pgas_follow_pump_opt"))}</option>` : ""}
                    ${gasIndEntities.map((s) => `<option value="${esc(s.entity_id)}" ${pg.indicator_entity === s.entity_id ? "selected" : ""}>${esc(s.name)} (${esc(s.entity_id)})</option>`).join("")}
                  </select>
                  ${noInd ? `<div style="font-size:11px;color:#fbbf24;margin-top:3px">⚠️ ${esc(this.t("devices.pgas_no_ind_inline"))}</div>` : ""}
                </td>
                <td>
                  ${isFollowPump
                    ? `<span style="font-size:11.5px;opacity:.75">🔄 ${esc(this.t("devices.pgas_follow_pump_short"))}</span>`
                    : isBin
                    ? `<span style="font-size:11.5px;opacity:.7">${esc(this.t("devices.pgas_binary_auto"))}</span>`
                    : `<div class="row" style="gap:4px;align-items:center">
                        <input type="number" min="25" max="90" step="1" style="width:66px" data-pgas-thr="${idx}" value="${pg.heat_threshold_c ?? 38}">
                        <span>°C</span>
                      </div>`}
                </td>
                <td style="text-align:center"><input type="checkbox" data-pgas-en="${idx}" ${pg.enabled !== false ? "checked" : ""}></td>
                <td><button type="button" class="btn btn-danger btn-sm" data-del-pgas="${idx}">${esc(this.t("buttons.delete"))}</button></td>
              </tr>`;
            }).join("")}
          </tbody>
        </table>
      </div>
    `;

    return `
      ${this._renderModeBar()}
      ${healthBanner}
      ${this._renderCollapsibleCard("dev_rooms", this.t("devices.rooms_title"), roomsBody, {
        defaultOpen: true,
        badge: String(rooms.length),
        rightHtml: `<button type="button" class="btn btn-primary btn-sm" id="btn-add-room">${esc(this.t("buttons.add_room"))}</button>`,
      })}
      ${this._renderCollapsibleCard("dev_emitters", this.t("devices.title"), emittersBody, {
        defaultOpen: true,
        badge: String(allDevIds.length),
      })}
      ${this._renderCollapsibleCard("dev_pgas", this.t("devices.pgas_title"), pgasBody, {
        defaultOpen: Boolean(hasGasConvSub || pgasList.length > 0),
        badge: String(pgasList.length),
        rightHtml: `<button type="button" class="btn btn-primary btn-sm" id="btn-add-pgas">+ ${esc(this.t("buttons.add_pgas"))}</button>`,
      })}
      ${(adv || circuits.length > 0) ? this._renderCollapsibleCard("dev_circuits", this.t("devices.circuits_title"), circuitsBody, {
        defaultOpen: circuits.length > 0,
        badge: String(circuits.length),
        rightHtml: `<button type="button" class="btn btn-primary btn-sm" id="btn-add-circuit">${esc(this.t("buttons.add_circuit"))}</button>`,
      }) : ""}
    `;
  }

  _renderSelectOptionList(items, selectedVal, emptyLabel) {
    return `
      <option value="">${esc(emptyLabel)}</option>
      ${(items || []).map((s) => `<option value="${esc(s.entity_id)}" ${selectedVal === s.entity_id ? "selected" : ""}>${esc(s.name)} (${esc(s.entity_id)})</option>`).join("")}
    `;
  }

  _isSettingModified(key, val) {
    const defs = this._data?.config_defaults || {};
    if (!(key in defs)) return false;
    const d = defs[key];
    if (typeof d === "boolean") return Boolean(val ?? d) !== d;
    if (typeof d === "number") return Math.abs(Number(val ?? d) - d) > 1e-6;
    return String(val ?? d) !== String(d);
  }

  _renderWeatherCurveSvg(c, outdoorNow) {
    const oHi = Number(c.wc_outdoor_high ?? 15);
    const fLo = Number(c.wc_flow_low ?? 30);
    const oLo = Number(c.wc_outdoor_low ?? -10);
    const fHi = Number(c.wc_flow_high ?? 48);
    const xMap = (t) => 36 + ((t - (-20)) / 40) * 264;
    const yMap = (f) => 112 - ((f - 20) / 50) * 94;
    const x1 = xMap(oLo), y1 = yMap(fHi), x2 = xMap(oHi), y2 = yMap(fLo);
    const curOut = outdoorNow != null ? Number(outdoorNow) : 2.0;
    const ratio = Math.abs(oHi - oLo) >= 1 ? Math.max(0, Math.min(1, (oHi - curOut) / (oHi - oLo))) : 0.5;
    const curFlow = Math.round((fLo + ratio * (fHi - fLo)) * 2) / 2;
    const cx = xMap(Math.max(-20, Math.min(20, curOut))), cy = yMap(Math.max(20, Math.min(70, curFlow)));
    return {
      curFlow,
      svg: `
        <svg viewBox="0 0 320 132" style="width:100%;max-width:360px;height:auto;display:block;margin-top:8px">
          <rect x="36" y="14" width="264" height="98" rx="6" fill="rgba(0,0,0,0.22)" stroke="#334155"/>
          <line x1="36" y1="${yMap(30)}" x2="300" y2="${yMap(30)}" stroke="#334155" stroke-dasharray="3 3"/>
          <line x1="36" y1="${yMap(45)}" x2="300" y2="${yMap(45)}" stroke="#334155" stroke-dasharray="3 3"/>
          <line x1="36" y1="${yMap(60)}" x2="300" y2="${yMap(60)}" stroke="#334155" stroke-dasharray="3 3"/>
          <line x1="${x1}" y1="${y1}" x2="${x2}" y2="${y2}" stroke="#38bdf8" stroke-width="3" stroke-linecap="round"/>
          <circle cx="${x1}" cy="${y1}" r="4.5" fill="#fb7185"/>
          <circle cx="${x2}" cy="${y2}" r="4.5" fill="#4ade80"/>
          <circle cx="${cx}" cy="${cy}" r="6" fill="#facc15" stroke="#0f172a" stroke-width="2"/>
          <text x="6" y="${yMap(60)+4}" fill="#94a3b8" font-size="10">60°</text>
          <text x="6" y="${yMap(45)+4}" fill="#94a3b8" font-size="10">45°</text>
          <text x="6" y="${yMap(30)+4}" fill="#94a3b8" font-size="10">30°</text>
          <text x="${xMap(-15)}" y="126" fill="#94a3b8" font-size="10">-15°C</text>
          <text x="${xMap(0)}" y="126" fill="#94a3b8" font-size="10">0°C</text>
          <text x="${xMap(15)}" y="126" fill="#94a3b8" font-size="10">+15°C</text>
        </svg>`,
    };
  }

  _renderSettings(c) {
    const tempSensors = this._data?.available_temp_sensors || [];
    const humSensors = this._data?.available_humidity_sensors || [];
    const outdoorEntities = this._data?.available_outdoor_entities || [];
    const powerSensors = this._data?.available_power_sensors || [];
    const pvForecastSensors = this._data?.available_pv_forecast_sensors || powerSensors;
    const batterySensors = this._data?.available_battery_sensors || [];
    const switchEntities = this._data?.available_switch_entities || [];
    const climateEntities = this._data?.available_climate_entities || [];
    const presenceEntities = this._data?.available_presence_entities || [];
    const automations = this._data?.available_automations || [];
    const heaterEntities = this._data?.available_heater_entities || [...climateEntities, ...switchEntities];
    const status = this._data?.status || {};
    const presets = this._data?.system_presets || {};
    const isHu = (this._lang || "en").startsWith("hu");

    const hasBuffer = Boolean(c.has_buffer);
    const hasFancoils = Boolean(c.has_fancoils);
    const hasAcs = Boolean(c.has_acs);
    const hasPv = Boolean(c.has_pv);
    const hasBattery = Boolean(c.has_battery);
    const hasSolarThermal = Boolean(c.has_solar_thermal);
    const hasA2W = Boolean(c.has_a2w_heatpump);
    const hasGas = Boolean(c.has_gas_boiler);
    const hasDirectElectric = Boolean(c.has_direct_electric);
    const hasGasConvector = Boolean(c.has_gas_convector);
    const heatSourceCount = [hasBuffer, hasA2W, hasAcs, hasGas].filter(Boolean).length;

    const q = String(this._settingsSearch || "").trim().toLowerCase();
    const modOnly = Boolean(this._settingsModifiedOnly);
    const defs = this._data?.config_defaults || {};
    const totalModified = Object.keys(defs).filter((k) => this._isSettingModified(k, c[k])).length;

    const matchField = (key, label) => {
      const isMod = this._isSettingModified(key, c[key]);
      if (modOnly && !isMod) return false;
      if (!q) return true;
      return key.toLowerCase().includes(q) || String(label || "").toLowerCase().includes(q);
    };

    const dot = (key) => (this._isSettingModified(key, c[key]) ? `<span class="cfg-mod-dot" title="${esc(this.t("settings_v2.modified_badge"))}"></span>` : "");

    const fNum = (key, def, min, max, step, eng = false) => {
      const lbl = this.t(`settings.${key}`);
      if (!matchField(key, lbl)) return null;
      return {
        key, eng,
        html: `<label><span>${esc(lbl)}${dot(key)}</span>
          <input type="number" data-cfg-num="${esc(key)}" min="${min}" max="${max}" step="${step}" value="${c[key] ?? def}">
        </label>`,
      };
    };
    const fBool = (key, def, eng = false, structural = false) => {
      const lbl = this.t(`settings.${key}`);
      if (!matchField(key, lbl)) return null;
      return {
        key, eng,
        html: `<label class="inline-check">
          <input type="checkbox" data-cfg-bool="${esc(key)}" ${structural ? 'data-cfg-structural="1"' : ""} ${(c[key] ?? def) ? "checked" : ""}>
          <span>${esc(lbl)}${dot(key)}</span>
        </label>`,
      };
    };
    const fSel = (key, optionsHtml, eng = false, structural = false) => {
      const lbl = this.t(`settings.${key}`);
      if (!matchField(key, lbl)) return null;
      return {
        key, eng,
        html: `<label><span>${esc(lbl)}${dot(key)}</span>
          <select data-cfg-str="${esc(key)}" ${structural ? 'data-cfg-structural="1"' : ""}>${optionsHtml}</select>
        </label>`,
      };
    };
    const fTxt = (key, def, eng = false, isPin = false) => {
      const lbl = this.t(`settings.${key}`);
      if (!matchField(key, lbl)) return null;
      return {
        key, eng,
        html: `<label><span>${esc(lbl)}${dot(key)}</span>
          <input type="${isPin ? "password" : "text"}" ${isPin ? 'inputmode="numeric" maxlength="8" autocomplete="new-password"' : ""} data-cfg-text="${esc(key)}" value="${esc(c[key] ?? def)}">
        </label>`,
      };
    };
    const couplingOpts = (key, def) => {
      const val = c[key] || def;
      return ["main_buffer", "own_buffer", "direct"]
        .map((m) => `<option value="${m}" ${val === m ? "selected" : ""}>${esc(this.t(`settings.coupling_${m}`))}</option>`)
        .join("");
    };
    const multiCheckBox = (key, items) => {
      const lbl = this.t(`settings.${key}`);
      if (modOnly) return null;
      if (q && !key.toLowerCase().includes(q) && !lbl.toLowerCase().includes(q)) return null;
      const curList = Array.isArray(c[key]) ? c[key] : [];
      return {
        key, eng: false,
        html: `<div class="stat" style="margin-top:8px">
          <div style="font-size:12.5px;font-weight:700;margin-bottom:6px">${esc(lbl)}</div>
          <div style="max-height:150px;overflow:auto;display:grid;grid-template-columns:repeat(auto-fill,minmax(210px,1fr));gap:4px">
            ${items.map((it) => `<label class="inline-check"><input type="checkbox" data-cfg-list="${esc(key)}" value="${esc(it.entity_id)}" ${curList.includes(it.entity_id) ? "checked" : ""}><span>${esc(it.name)}</span></label>`).join("")}
            ${!items.length ? `<small style="opacity:.65">${esc(this.t("none"))}</small>` : ""}
          </div>
        </div>`,
      };
    };

    const renderGroup = (catId, items, extraHtml = "") => {
      const valid = items.filter(Boolean);
      const core = valid.filter((x) => !x.eng);
      const eng = valid.filter((x) => x.eng);
      if (!valid.length && !extraHtml) return "";
      const engOpen = Boolean(this._engOpen[catId] || q || modOnly);
      return `
        ${core.length ? `<div class="grid-form">${core.map((x) => x.html).join("")}</div>` : ""}
        ${extraHtml}
        ${eng.length ? `
          <div class="cfg-eng-box">
            <button type="button" class="cfg-eng-btn" data-toggle-eng="${esc(catId)}">
              <span>🔧 ${esc(this.t("settings_v2.engineering_toggle", { count: eng.length }))}</span>
              <span>${engOpen ? "▲" : "▼"}</span>
            </button>
            ${engOpen ? `<div class="grid-form" style="margin-top:10px">${eng.map((x) => x.html).join("")}</div>` : ""}
          </div>
        ` : ""}`;
    };

    const catDefs = [
      { id: "setup", icon: "🧩", title: this.t("settings_v2.cat_setup"), visible: true },
      { id: "sources", icon: "🔥", title: this.t("settings_v2.cat_sources"), visible: hasBuffer || hasFancoils || hasSolarThermal || hasA2W || hasGas || hasDirectElectric || hasGasConvector },
      { id: "solar", icon: "☀️", title: this.t("settings_v2.cat_solar"), visible: hasPv || hasBattery },
      { id: "comfort", icon: "🏠", title: this.t("settings_v2.cat_comfort"), visible: true },
      { id: "smart", icon: "🧠", title: this.t("settings_v2.cat_smart"), visible: true },
      { id: "database", icon: "🗄️", title: this.t("settings_v2.cat_database"), visible: true },
      { id: "backup", icon: "💾", title: this.t("settings_v2.cat_backup"), visible: true },
    ].filter((x) => x.visible);

    if (!catDefs.some((x) => x.id === this._settingsCat)) {
      this._settingsCat = "setup";
    }

    const renderCatContent = (catId) => {
      if (catId === "setup") {
        const subItems = [
          fBool("has_buffer", false, false, true),
          fBool("has_fancoils", false, false, true),
          fBool("has_acs", false, false, true),
          fBool("has_pv", false, false, true),
          fBool("has_battery", false, false, true),
          fBool("has_solar_thermal", false, false, true),
          fBool("has_a2w_heatpump", false, false, true),
          fBool("has_gas_boiler", false, false, true),
          fBool("has_direct_electric", false, false, true),
          fBool("has_gas_convector", false, false, true),
        ];
        const entItems = [
          hasBuffer ? fSel("buffer_temp_sensor", this._renderSelectOptionList(tempSensors, c.buffer_temp_sensor, this.t("none"))) : null,
          (hasBuffer || hasFancoils || hasA2W || hasGas) ? fSel("flow_temp_sensor", this._renderSelectOptionList(tempSensors, c.flow_temp_sensor, this.t("none"))) : null,
          (hasBuffer || hasFancoils) ? fSel("return_temp_sensor", this._renderSelectOptionList(tempSensors, c.return_temp_sensor, this.t("none"))) : null,
          (hasBuffer || hasFancoils) ? fSel("pump_switch", this._renderSelectOptionList(switchEntities, c.pump_switch, this.t("none"))) : null,
          hasPv ? fSel("pv_power_sensor", this._renderSelectOptionList(powerSensors, c.pv_power_sensor, this.t("none"))) : null,
          hasPv ? fSel("load_power_sensor", this._renderSelectOptionList(powerSensors, c.load_power_sensor, this.t("none"))) : null,
          hasBattery ? fSel("battery_soc_sensor", this._renderSelectOptionList(batterySensors, c.battery_soc_sensor, this.t("none"))) : null,
          hasBattery ? fSel("battery_power_sensor", this._renderSelectOptionList(powerSensors, c.battery_power_sensor, this.t("none"))) : null,
          hasSolarThermal ? fSel("solar_thermal_coupling", couplingOpts("solar_thermal_coupling", "main_buffer"), false, true) : null,
          hasSolarThermal ? fSel("solar_thermal_flow_sensor", this._renderSelectOptionList(tempSensors, c.solar_thermal_flow_sensor, this.t("none"))) : null,
          hasSolarThermal ? fSel("solar_thermal_return_sensor", this._renderSelectOptionList(tempSensors, c.solar_thermal_return_sensor, this.t("none"))) : null,
          hasSolarThermal ? fSel("solar_thermal_pump_switch", this._renderSelectOptionList(switchEntities, c.solar_thermal_pump_switch, this.t("none"))) : null,
          hasSolarThermal && (c.solar_thermal_coupling === "own_buffer") ? fSel("solar_thermal_buffer_sensor", this._renderSelectOptionList(tempSensors, c.solar_thermal_buffer_sensor, this.t("none"))) : null,
          hasA2W ? fSel("a2w_coupling", couplingOpts("a2w_coupling", "direct"), false, true) : null,
          hasA2W ? fSel("a2w_climate", this._renderSelectOptionList(climateEntities, c.a2w_climate, this.t("none"))) : null,
          hasA2W ? fSel("a2w_switch", this._renderSelectOptionList(switchEntities, c.a2w_switch, this.t("none"))) : null,
          hasA2W ? fSel("a2w_flow_sensor", this._renderSelectOptionList(tempSensors, c.a2w_flow_sensor, this.t("none")), true) : null,
          hasA2W ? fSel("a2w_return_sensor", this._renderSelectOptionList(tempSensors, c.a2w_return_sensor, this.t("none")), true) : null,
          hasA2W ? fSel("a2w_power_sensor", this._renderSelectOptionList(powerSensors, c.a2w_power_sensor, this.t("none")), true) : null,
          hasA2W && (c.a2w_coupling === "own_buffer") ? fSel("a2w_buffer_sensor", this._renderSelectOptionList(tempSensors, c.a2w_buffer_sensor, this.t("none"))) : null,
          hasGas ? fSel("gas_coupling", couplingOpts("gas_coupling", "direct"), false, true) : null,
          hasGas ? fSel("gas_boiler_climate", this._renderSelectOptionList(climateEntities, c.gas_boiler_climate, this.t("none"))) : null,
          hasGas ? fSel("gas_boiler_switch", this._renderSelectOptionList(switchEntities, c.gas_boiler_switch, this.t("none"))) : null,
          hasGas ? fSel("gas_flow_sensor", this._renderSelectOptionList(tempSensors, c.gas_flow_sensor, this.t("none")), true) : null,
          hasGas ? fSel("gas_return_sensor", this._renderSelectOptionList(tempSensors, c.gas_return_sensor, this.t("none")), true) : null,
          hasGas && (c.gas_coupling === "own_buffer") ? fSel("gas_buffer_sensor", this._renderSelectOptionList(tempSensors, c.gas_buffer_sensor, this.t("none"))) : null,
          fSel("indoor_temp_sensor", this._renderSelectOptionList(tempSensors, c.indoor_temp_sensor, this.t("none")), true),
          fSel("indoor_humidity_sensor", this._renderSelectOptionList(humSensors, c.indoor_humidity_sensor, this.t("none")), true),
          fSel("outdoor_temp_sensor", this._renderSelectOptionList(outdoorEntities, c.outdoor_temp_sensor, this.t("none"))),
          fSel("presence_entity", this._renderSelectOptionList(presenceEntities, c.presence_entity, this.t("none")), true),
        ];
        const multiHtml = [
          hasFancoils ? multiCheckBox("fancoil_climates", climateEntities) : null,
          hasAcs ? multiCheckBox("ac_climates", climateEntities) : null,
          hasDirectElectric ? multiCheckBox("direct_electric_entities", heaterEntities) : null,
          hasGasConvector ? multiCheckBox("gas_convector_entities", heaterEntities) : null,
        ].filter(Boolean).map((x) => x.html).join("");

        const presetHtml = (!q && !modOnly) ? `
          <div class="card">
            <h3 style="margin:0 0 4px 0">${esc(this.t("settings_v2.presets_title"))}</h3>
            <p style="font-size:12.5px;opacity:.8;margin:0">${esc(this.t("settings_v2.presets_desc"))}</p>
            <div class="preset-grid">
              ${Object.entries(presets).map(([pid, pr]) => `
                <div class="preset-card">
                  <div>
                    <div style="font-weight:700;font-size:13px">${esc(isHu ? pr.title_hu : pr.title_en)}</div>
                    <div style="font-size:11.5px;opacity:.78;margin-top:4px;line-height:1.4">${esc(isHu ? pr.desc_hu : pr.desc_en)}</div>
                  </div>
                  <button type="button" class="btn btn-sm btn-primary" data-apply-preset="${esc(pid)}" data-preset-name="${esc(isHu ? pr.title_hu : pr.title_en)}">${esc(this.t("settings_v2.preset_apply"))}</button>
                </div>`).join("")}
            </div>
          </div>` : "";

        const b1 = renderGroup("setup_sub", subItems);
        const b2 = renderGroup("setup_ent", entItems, multiHtml);
        return `
          ${presetHtml}
          ${b1 ? `<div class="card"><h3 style="margin:0 0 8px 0">${esc(this.t("settings.subsystems_title"))}</h3>${b1}</div>` : ""}
          ${b2 ? `<div class="card"><h3 style="margin:0 0 8px 0">${esc(this.t("settings.entities_title"))}</h3>${b2}</div>` : ""}`;
      }

      if (catId === "sources") {
        const prioMildOpts = ["buffer_a2w_ac_gas", "a2w_buffer_ac_gas", "ac_a2w_buffer_gas", "gas_buffer_a2w_ac"]
          .map((k) => `<option value="${k}" ${(c.heating_priority_mild || "buffer_a2w_ac_gas") === k ? "selected" : ""}>${esc(this.t(`settings.prio_mild_${k}`))}</option>`).join("");
        const prioColdOpts = ["buffer_gas_a2w_ac", "buffer_a2w_gas_ac", "gas_buffer_a2w_ac", "a2w_gas_buffer_ac"]
          .map((k) => `<option value="${k}" ${(c.heating_priority_cold || "buffer_gas_a2w_ac") === k ? "selected" : ""}>${esc(this.t(`settings.prio_cold_${k}`))}</option>`).join("");
        const ecoModeOpts = ["auto", "manual"]
          .map((m) => `<option value="${m}" ${(c.pump_eco_mode || "auto") === m ? "selected" : ""}>${esc(this.t(`settings.pump_eco_mode_${m}`))}</option>`).join("");
        const items = [
          hasBuffer ? fNum("buffer_min_temp", 40.0, 25, 65, 0.5) : null,
          hasBuffer ? fNum("buffer_max_safety_temp", 80.0, 60, 95, 1.0) : null,
          (hasBuffer || hasFancoils) ? fNum("return_min_temp", 30.0, 20, 50, 0.5) : null,
          (hasBuffer || hasFancoils) ? fBool("pump_auto_shutoff", false) : null,
          (hasBuffer || hasFancoils) ? fBool("pump_eco_enabled", false) : null,
          (hasBuffer || hasFancoils) ? fSel("pump_eco_mode", ecoModeOpts) : null,
          (hasBuffer || hasFancoils) ? fNum("pump_eco_preheat_min", 10, 1, 60, 1) : null,
          (hasBuffer || hasFancoils) ? fNum("pump_eco_min_run_min", 10, 2, 60, 1, true) : null,
          (hasBuffer || hasFancoils) ? fNum("pump_eco_min_off_min", 15, 2, 60, 1, true) : null,
          (hasBuffer || hasFancoils) ? fNum("pump_eco_overrun_min", 2, 0, 15, 1, true) : null,
          hasBuffer ? fNum("buffer_volume_liters", 500, 0, 5000, 50) : null,
          (hasBuffer || hasFancoils) ? fNum("pump_eco_idle_loss_kw", 0.0, 0, 15, 0.1, true) : null,
          hasBuffer ? fNum("pump_cold_start_margin", 3.0, 0, 10, 0.5, true) : null,
          fNum("source_fault_timeout_min", 12, 0, 45, 1, true),
          fNum("source_min_dwell_min", 15, 0, 60, 1, true),
          (hasBuffer || hasFancoils) ? fBool("pump_antiseize_enabled", true, true) : null,
          heatSourceCount >= 2 ? fSel("heating_priority_mild", prioMildOpts) : null,
          heatSourceCount >= 2 ? fSel("heating_priority_cold", prioColdOpts) : null,
          hasSolarThermal ? fNum("solar_thermal_start_delta", 6.0, 2, 20, 0.5) : null,
          hasSolarThermal ? fNum("solar_thermal_stop_delta", 2.0, 0.5, 10, 0.5) : null,
          hasSolarThermal ? fNum("solar_thermal_max_temp", 80.0, 50, 95, 1.0, true) : null,
          hasA2W ? fNum("a2w_bivalent_temp", -5.0, -20, 10, 0.5) : null,
          hasA2W ? fNum("a2w_buffer_target_temp", 45.0, 30, 60, 0.5) : null,
          hasA2W && hasPv ? fNum("a2w_pv_boost_delta", 5.0, 0, 15, 0.5) : null,
          hasGas ? fNum("gas_buffer_min_temp", 45.0, 30, 70, 0.5) : null,
          hasGas ? fNum("gas_buffer_max_temp", 55.0, 35, 80, 0.5) : null,
          hasDirectElectric ? fNum("direct_electric_unit_watts", 1500, 100, 15000, 50) : null,
          hasDirectElectric && hasPv ? fBool("direct_electric_pv_dump", true) : null,
          hasDirectElectric && hasBattery ? fBool("direct_electric_allow_battery", false) : null,
          hasDirectElectric ? fNum("direct_electric_min_switch_sec", 120, 0, 600, 10, true) : null,
          hasGasConvector ? fNum("gas_convector_heat_threshold", 38.0, 25, 90, 1.0) : null,
          hasGasConvector ? fNum("gas_convector_min_switch_sec", 180, 0, 900, 15, true) : null,
        ];
        const body = renderGroup("sources", items);
        return body ? `<div class="card"><div class="row" style="justify-content:space-between;margin-bottom:8px"><h3 style="margin:0">🔥 ${esc(this.t("settings_v2.cat_sources"))}</h3><button type="button" class="btn btn-sm" data-reset-cat="sources">${esc(this.t("settings_v2.reset_cat_defaults"))}</button></div>${body}</div>` : "";
      }

      if (catId === "solar") {
        const items = [
          hasPv ? fNum("pv_coverage_percent", 100, 40, 150, 5) : null,
          hasPv ? fNum("ac_unit_watts", 700, 200, 3500, 50) : null,
          hasBattery ? fNum("soc_start_percent", 35, 20, 98, 1) : null,
          hasBattery ? fNum("soc_stop_percent", 30, 10, 90, 1) : null,
          hasBattery && c.battery_power_sensor ? fBool("battery_power_invert_sign", false) : null,
          fBool("solar_pauses_fancoil", true),
          hasBuffer && hasBattery ? fBool("buffer_priority_over_battery", true) : null,
          hasPv && hasAcs ? fBool("pv_allow_partial_staging", true) : null,
          hasPv && hasBattery ? fBool("pv_wait_battery_recharge", true) : null,
          fBool("solar_pause_min_outdoor_enabled", true),
          fNum("solar_pause_min_outdoor_temp", -5.0, -20, 10, 0.5, true),
          hasPv ? fNum("pv_start_delay_sec", 180, 30, 900, 15, true) : null,
          hasPv ? fNum("pv_stop_delay_sec", 300, 60, 1800, 15, true) : null,
        ];
        const curLoad = Math.round(Number(status.load_watts || 500));
        const cov = Number(c.pv_coverage_percent ?? 100);
        const unitW = Number(c.ac_unit_watts ?? 700);
        const w1 = Math.round((curLoad + unitW) * cov / 100);
        const w2 = Math.round((curLoad + 2 * unitW) * cov / 100);
        const sStop = Number(c.soc_stop_percent ?? 30);
        const sStart = Number(c.soc_start_percent ?? 35);
        const livePreview = (!q && !modOnly) ? `
          <div class="cfg-live-box">
            <strong>💡 ${esc(this.t("settings_v2.live_pv_preview_title"))}</strong><br>
            ${hasPv ? `${esc(this.t("settings_v2.live_pv_preview_text", { load: curLoad, cov, w1, w2 }))}<br>` : ""}
            ${(c.dc_inverter_beta_enabled || status?.dc_inverter_beta?.enabled) ? `<span style="color:#c084fc;font-weight:600">🧪 ${esc(this.t("settings_v2.beta_decoupled_watts_hint"))}</span><br>` : ""}
            ${hasBattery ? esc(this.t("settings_v2.live_batt_preview_text", { stop: sStop, start: sStart, band: Math.max(0, sStart - sStop) })) : ""}
          </div>` : "";
        const body = renderGroup("solar", items, livePreview);
        return body ? `<div class="card"><div class="row" style="justify-content:space-between;margin-bottom:8px"><h3 style="margin:0">☀️ ${esc(this.t("settings_v2.cat_solar"))}</h3><button type="button" class="btn btn-sm" data-reset-cat="solar">${esc(this.t("settings_v2.reset_cat_defaults"))}</button></div>${body}</div>` : "";
      }

      if (catId === "comfort") {
        const calibOpts = ["persist", "session", "reset_on_start"]
          .map((m) => `<option value="${m}" ${(c.dynamic_ac_calib_mode || "persist") === m ? "selected" : ""}>${esc(this.t(`settings.calib_mode_${m}`))}</option>`).join("");
        const items = [
          fNum("frost_protection_temp", 16.0, 16, 22, 0.5),
          fNum("summer_outdoor_cutoff", 18.0, 12, 28, 0.5),
          fNum("manual_override_minutes", 120, 0, 480, 10),
          fNum("boost_minutes", 60, 10, 240, 5),
          fNum("boost_delta_temp", 2.0, 0.5, 5.0, 0.5),
          fNum("boost_cool_delta_temp", 1.0, 0.5, 5.0, 0.5, true),
          (hasFancoils && hasAcs) ? fBool("boost_dual_source", true) : null,
          fBool("kids_control_enabled", false),
          fTxt("kids_pin", "", false, true),
          fNum("kids_min_temp", 19.5, 16, 24, 0.5),
          fNum("kids_max_temp", 23.0, 18, 26, 0.5),
          fNum("kids_pin_unlock_min", 15, 1, 120, 1, true),
          hasAcs ? fNum("outdoor_bivalent_temp", 0.0, -15, 15, 0.5) : null,
          hasAcs ? fNum("indoor_min_temp", 20.0, 16, 25, 0.5) : null,
          hasAcs ? fBool("dynamic_ac_calibration", false) : null,
          hasAcs ? fSel("dynamic_ac_calib_mode", calibOpts, true) : null,
          hasAcs ? fNum("dynamic_ac_calib_interval_min", 5, 1, 60, 1, true) : null,
          hasAcs ? fBool("night_fan_enabled", false, true) : null,
          hasAcs ? fNum("night_fan_start_hour", 21, 0, 23, 1, true) : null,
          hasAcs ? fNum("night_fan_end_hour", 7, 0, 23, 1, true) : null,
          hasAcs ? fTxt("night_fan_mode", "quiet", true) : null,
          hasAcs ? fTxt("day_fan_mode", "auto", true) : null,
          hasAcs ? fNum("ac_stagger_sec", 7, 0, 30, 1, true) : null,
          hasAcs ? fNum("ac_min_run_minutes", 15, 0, 60, 1, true) : null,
          hasAcs ? fNum("ac_min_off_minutes", 10, 0, 60, 1, true) : null,
          hasAcs ? fNum("away_start_hour", 17, 12, 23, 1, true) : null,
          hasBuffer ? fNum("away_buffer_delta_t", 2.0, 0.5, 10, 0.5, true) : null,
          hasAcs ? fNum("ac_away_target_temp", 17.0, 16, 22, 0.5, true) : null,
          hasAcs ? fBool("away_only_below_bivalent", false, true) : null,
          hasBuffer ? fBool("fire_reminder_enabled", true) : null,
          hasBuffer ? fNum("fire_reminder_buffer_temp", 45.0, 35, 65, 1.0) : null,
          hasBuffer ? fNum("fire_reminder_start_hour", 7, 0, 23, 1, true) : null,
          hasBuffer ? fNum("fire_reminder_end_hour", 22, 0, 23, 1, true) : null,
          hasBuffer ? fBool("fire_reminder_mute_during_solar", true, true) : null,
          hasBuffer ? fBool("fire_reminder_on_dying_fire", true, true) : null,
          fNum("window_open_delay_sec", 30, 0, 600, 5, true),
          fNum("window_close_delay_sec", 10, 0, 600, 5, true),
          fNum("startup_grace_sec", 120, 0, 600, 10, true),
          fBool("clear_overrides_on_restart", true, true),
          fNum("manual_override_min_temp", 17.0, 16, 22, 0.5, true),
          fNum("manual_override_max_temp", 26.0, 20, 30, 0.5, true),
          (hasAcs || hasA2W) ? fBool("auto_summer_cooling", false) : null,
          (hasAcs || hasA2W) ? fNum("cooling_outdoor_start_temp", 24.0, 18, 35, 0.5) : null,
          hasA2W ? fBool("a2w_cooling_enabled", true) : null,
          hasA2W ? fNum("a2w_cool_min_flow_temp", 14.0, 7, 22, 0.5, true) : null,
          hasA2W ? fNum("a2w_dew_point_margin", 2.0, 0.5, 6.0, 0.5, true) : null,
        ];
        const extraBtns = hasAcs && !q && !modOnly ? `<div class="row" style="margin-top:8px;justify-content:flex-end"><button type="button" class="btn btn-sm" id="btn-reset-dyn-calib">${esc(this.t("buttons.reset_dynamic_calib"))}</button></div>` : "";
        const body = renderGroup("comfort", items, extraBtns);
        return body ? `<div class="card"><div class="row" style="justify-content:space-between;margin-bottom:8px"><h3 style="margin:0">🏠 ${esc(this.t("settings_v2.cat_comfort"))}</h3><button type="button" class="btn btn-sm" data-reset-cat="comfort">${esc(this.t("settings_v2.reset_cat_defaults"))}</button></div>${body}</div>` : "";
      }

      if (catId === "smart") {
        const thermalItems = [
          fBool("optimal_start_enabled", false),
          fNum("optimal_start_max_lead_min", 90, 10, 180, 5),
          fBool("optimal_stop_enabled", false),
          fNum("optimal_stop_max_lead_min", 60, 5, 120, 5),
          fBool("passive_solar_gain_guard", false),
        ];
        const forecastItems = [
          fSel("pv_forecast_sensor", this._renderSelectOptionList(pvForecastSensors, c.pv_forecast_sensor, this.t("none"))),
          fBool("forecast_solar_wait_enabled", false),
          fNum("forecast_solar_wait_watts", 1200, 300, 15000, 100, true),
          fNum("forecast_solar_wait_delta", 0.5, 0.2, 2.0, 0.1, true),
          fBool("forecast_preheat_enabled", false),
          fNum("forecast_preheat_cold_temp", -2.0, -20, 10, 0.5, true),
          fNum("forecast_preheat_delta", 0.5, 0.5, 2.0, 0.5, true),
        ];
        const wcItems = [
          fBool("weather_comp_enabled", false),
          fNum("wc_outdoor_high", 15.0, 5, 25, 0.5),
          fNum("wc_flow_low", 30.0, 20, 50, 0.5),
          fNum("wc_outdoor_low", -10.0, -25, 5, 0.5),
          fNum("wc_flow_high", 48.0, 30, 75, 0.5),
          fNum("wc_room_feedback_gain", 1.0, 0, 4.0, 0.2, true),
        ];
        const wcVis = this._renderWeatherCurveSvg(c, status.outdoor_temp);
        const wcBox = (!q && !modOnly) ? `
          <div class="cfg-live-box">
            <strong>📈 ${esc(this.t("settings_v2.wc_preview_title"))}</strong><br>
            ${esc(this.t("settings_v2.wc_current_point", { out: status.outdoor_temp ?? 2.0, target: wcVis.curFlow }))}
            ${wcVis.svg}
          </div>` : "";
        const b1 = renderGroup("smart_th", thermalItems);
        const b2 = renderGroup("smart_fc", forecastItems);
        const b3 = renderGroup("smart_wc", wcItems, wcBox);
        return `
          ${b1 ? `<div class="card"><div class="row" style="justify-content:space-between;margin-bottom:8px"><h3 style="margin:0">⚡ ${esc(this.t("settings_v2.smart_thermal_title"))}</h3><button type="button" class="btn btn-sm" data-reset-cat="smart">${esc(this.t("settings_v2.reset_cat_defaults"))}</button></div>${b1}<p style="font-size:12px;opacity:.75;margin:8px 0 0 0">🚶 ${esc(this.t("settings_v2.smart_presence_hint"))}</p></div>` : ""}
          ${b2 ? `<div class="card"><h3 style="margin:0 0 8px 0">🌤 ${esc(this.t("settings_v2.smart_forecast_title"))}</h3>${b2}</div>` : ""}
          ${b3 ? `<div class="card"><h3 style="margin:0 0 8px 0">📈 ${esc(this.t("settings_v2.smart_wc_title"))}</h3>${b3}</div>` : ""}`;
      }

      if (catId === "database") {
        const retItems = [fNum("analytics_retention_days", 180, 0, 3650, 1)];
        const retBody = renderGroup("database_ret", retItems);
        const st = this._analyticsDbStats;
        const busy = Boolean(this._analyticsDbBusy);
        const intLabel = st
          ? (st.integrity_ok === true
              ? `✅ ${this.t("db_maint.integrity_ok")}`
              : (st.integrity_ok === false ? `⚠ ${this.t("db_maint.integrity_fail")}` : this.t("db_maint.integrity_unchecked")))
          : "—";
        const maintCard = (!q && !modOnly) ? `
          <div class="card">
            <div class="row" style="justify-content:space-between;align-items:center;flex-wrap:wrap;gap:10px">
              <div>
                <h3 style="margin:0 0 4px 0">🗄️ ${esc(this.t("db_maint.card_title"))}</h3>
                <p style="font-size:12.5px;opacity:.82;margin:0">${esc(this.t("db_maint.card_desc"))}</p>
              </div>
              <button type="button" class="btn btn-sm" id="btn-db-refresh" ${busy ? "disabled" : ""}>🔄 ${esc(this.t("db_maint.btn_refresh"))}</button>
            </div>
            <div class="db-stat-grid">
              <div class="db-stat-box">
                <div class="k">${esc(this.t("db_maint.stat_size"))}</div>
                <div class="v">${st ? esc(this._fmtBytes(st.total_size_bytes)) : "…"}</div>
                <div class="k" style="margin-top:2px">${st ? `DB ${esc(this._fmtBytes(st.size_bytes))} + WAL ${esc(this._fmtBytes(st.wal_size_bytes))}` : ""}</div>
              </div>
              <div class="db-stat-box">
                <div class="k">${esc(this.t("db_maint.stat_hourly_rows"))}</div>
                <div class="v">${st ? esc(st.hourly_rows) : "…"}</div>
                <div class="k" style="margin-top:2px">${st ? esc(this.t("db_maint.stat_events_sub", { n: st.event_rows })) : ""}</div>
              </div>
              <div class="db-stat-box">
                <div class="k">${esc(this.t("db_maint.stat_span"))}</div>
                <div class="v" style="font-size:12.5px">${st ? esc(this._fmtEpochDate(st.oldest_ts)) : "…"}</div>
                <div class="k" style="margin-top:2px">→ ${st ? esc(this._fmtEpochDate(st.newest_ts)) : "—"}</div>
              </div>
              <div class="db-stat-box">
                <div class="k">${esc(this.t("db_maint.stat_health"))}</div>
                <div class="v" style="font-size:13px">${esc(intLabel)}</div>
                <div class="k" style="margin-top:2px">Schema v${st?.schema_version ?? 1} · WAL</div>
              </div>
            </div>
            <div style="display:flex;flex-wrap:wrap;gap:8px;align-items:center;padding-top:10px;border-top:1px solid var(--divider-color,#2f3542)">
              <div class="row" style="gap:6px;align-items:center">
                <label style="font-size:12px;opacity:.85" for="inp-db-purge-days">${esc(this.t("db_maint.purge_label"))}</label>
                <input type="number" id="inp-db-purge-days" min="1" max="3650" step="1" value="${esc(this._analyticsPurgeDays)}" style="width:74px;padding:5px 7px">
                <button type="button" class="btn" id="btn-db-purge" ${busy ? "disabled" : ""}>🧹 ${esc(this.t("db_maint.btn_purge"))}</button>
              </div>
              <button type="button" class="btn btn-primary" id="btn-db-vacuum" ${busy ? "disabled" : ""}>📦 ${esc(this.t("db_maint.btn_vacuum"))}</button>
              <button type="button" class="btn" id="btn-db-check" ${busy ? "disabled" : ""}>🔍 ${esc(this.t("db_maint.btn_check"))}</button>
              <button type="button" class="btn btn-danger" id="btn-db-reset" style="margin-left:auto" ${busy ? "disabled" : ""}>🗑 ${esc(this.t("db_maint.btn_reset"))}</button>
            </div>
          </div>` : "";
        return `${maintCard}${retBody ? `<div class="card"><div class="row" style="justify-content:space-between;margin-bottom:8px"><h3 style="margin:0">⏳ ${esc(this.t("db_maint.retention_title"))}</h3><button type="button" class="btn btn-sm" data-reset-cat="database">${esc(this.t("settings_v2.reset_cat_defaults"))}</button></div>${retBody}</div>` : ""}`;
      }

      if (catId === "backup") {
        const pauseOpts = ["pause_only", "restore_snapshot", "all_off"]
          .map((m) => `<option value="${m}" ${(c.pause_behavior || "pause_only") === m ? "selected" : ""}>${esc(this.t(`settings.pause_behavior_${m}`))}</option>`).join("");
        const items = [
          fBool("dry_run_mode", false),
          fBool("enable_diagnostics", false),
          fBool("restore_legacy_on_pause", true, true),
          fSel("pause_behavior", pauseOpts, true),
        ];
        const legMulti = multiCheckBox("legacy_automations", automations);
        const body = renderGroup("backup_sys", items, legMulti ? legMulti.html : "");
        const backupCard = (!q && !modOnly) ? `
          <div class="card">
            <div class="row" style="justify-content:space-between;align-items:flex-start;flex-wrap:wrap;gap:12px">
              <div style="flex:1;min-width:260px">
                <h3 style="margin:0 0 6px 0">${esc(this.t("backup.card_title"))}</h3>
                <p style="font-size:12.5px;opacity:.85;margin:0 0 10px 0">${esc(this.t("backup.card_desc"))}</p>
                <label style="display:inline-flex;align-items:center;gap:8px;font-size:12.5px;cursor:pointer">
                  <input type="checkbox" id="chk-backup-include-analytics" ${this._backupIncludeAnalytics ? "checked" : ""}>
                  <span>${esc(this.t("backup.chk_include_analytics"))}</span>
                </label>
              </div>
              <div class="row" style="gap:8px;flex-wrap:wrap;align-items:center">
                <button type="button" class="btn btn-primary" id="btn-export-full-backup-zip">⬇ ${esc(this.t("backup.btn_export_zip"))}</button>
                <button type="button" class="btn" id="btn-export-full-backup">⬇ ${esc(this.t("backup.btn_export_full"))}</button>
                <button type="button" class="btn btn-ok" id="btn-import-full-backup">⬆ ${esc(this.t("backup.btn_import_full"))}</button>
                <input type="file" id="inp-import-full-backup" accept=".zip,.json,application/zip,application/json" hidden>
              </div>
            </div>
          </div>` : "";
        return `${backupCard}${body ? `<div class="card"><h3 style="margin:0 0 8px 0">🛡 ${esc(this.t("settings_v2.cat_backup"))}</h3>${body}</div>` : ""}`;
      }
      return "";
    };

    const mainHtml = (q || modOnly)
      ? catDefs.map((cd) => renderCatContent(cd.id)).filter(Boolean).join("") || `<div class="card"><p style="margin:0;opacity:.75">${esc(this.t("settings_v2.search_empty"))}</p></div>`
      : renderCatContent(this._settingsCat);

    return `
      <div class="cfg-v2-toolbar">
        <input type="search" class="cfg-v2-search" id="inp-settings-search" placeholder="${esc(this.t("settings_v2.search_placeholder"))}" value="${esc(this._settingsSearch)}">
        <button type="button" class="pill ${!modOnly ? "active" : ""}" id="btn-cfg-filter-all">${esc(this.t("settings_v2.filter_all"))}</button>
        <button type="button" class="pill ${modOnly ? "active" : ""}" id="btn-cfg-filter-mod">${esc(this.t("settings_v2.filter_modified", { count: totalModified }))}</button>
      </div>
      <div class="cfg-v2-layout">
        <nav class="cfg-v2-nav">
          ${catDefs.map((cd) => `
            <button type="button" class="cfg-v2-nav-btn ${(!q && !modOnly && this._settingsCat === cd.id) ? "active" : ""}" data-cfg-cat="${esc(cd.id)}">
              <span>${cd.icon} ${esc(cd.title)}</span>
            </button>`).join("")}
        </nav>
        <div>${mainHtml}</div>
      </div>`;
  }

  _docGithubUrls(lang) {
    const fileName = lang === "hu" ? "DOCUMENTATION_HU.md" : "DOCUMENTATION_EN.md";
    const repoUrl = String(this._data?.release_info?.repo_url || "https://github.com/karolyia79/ha-hybrid-heating").replace(/\/+$/, "");
    const m = /^https?:\/\/github\.com\/([^/]+)\/([^/]+)$/i.exec(repoUrl);
    const ownerRepo = m ? `${m[1]}/${m[2]}` : "karolyia79/ha-hybrid-heating";
    return {
      fileName,
      blobUrl: `${repoUrl}/blob/main/docs/${fileName}`,
      rawUrl: `https://raw.githubusercontent.com/${ownerRepo}/main/docs/${fileName}`,
    };
  }

  async _downloadDocFromGithub(lang) {
    const code = lang === "hu" ? "hu" : "en";
    const { fileName, rawUrl } = this._docGithubUrls(code);
    this._docDownloading = code;
    this._render();
    try {
      const resp = await fetch(rawUrl, { cache: "no-cache" });
      if (!resp.ok) throw new Error(`HTTP ${resp.status}`);
      const text = await resp.text();
      const blob = new Blob([text], { type: "text/markdown;charset=utf-8" });
      const url = URL.createObjectURL(blob);
      const link = document.createElement("a");
      link.href = url;
      link.download = fileName;
      link.click();
      window.setTimeout(() => URL.revokeObjectURL(url), 1000);
      this._showToast(this.t("help.doc_downloaded", { file: fileName }));
    } catch (_err) {
      window.open(rawUrl, "_blank", "noopener");
      this._showToast(this.t("help.doc_fallback", { file: fileName }));
    } finally {
      this._docDownloading = "";
      this._render();
    }
  }

  _renderAnalyticsSvgBars(buckets, seriesDefs) {
    const visible = seriesDefs.filter((s) => !this._analyticsHiddenSeries[s.key]);
    const W = 760, H = 225, padL = 42, padR = 14, padT = 16, padB = 34;
    const plotW = W - padL - padR;
    const plotH = H - padT - padB;
    const totals = buckets.map((b) => visible.reduce((acc, s) => acc + Math.max(0, Number(b[s.key] || 0)), 0));
    const maxVal = Math.max(0.5, ...totals);
    const n = Math.max(1, buckets.length);
    const step = plotW / n;
    const barW = Math.max(4, Math.min(34, step * 0.68));
    const gridLines = [0, 0.25, 0.5, 0.75, 1].map((frac) => {
      const y = padT + plotH * (1 - frac);
      const val = (maxVal * frac).toFixed(maxVal >= 5 ? 0 : 1);
      return `<line x1="${padL}" y1="${y.toFixed(1)}" x2="${W - padR}" y2="${y.toFixed(1)}" stroke="rgba(148,163,184,0.16)" stroke-dasharray="3,3"/>
        <text x="${padL - 6}" y="${(y + 3.5).toFixed(1)}" text-anchor="end" fill="#94a3b8" font-size="10">${val}h</text>`;
    }).join("");

    const labelStep = n > 18 ? 3 : (n > 10 ? 2 : 1);
    const bars = buckets.map((b, idx) => {
      const cx = padL + idx * step + step / 2;
      const x = cx - barW / 2;
      let yCursor = padT + plotH;
      const parts = [];
      const tipLines = [`${b.full_label}`];
      visible.forEach((s) => {
        const v = Math.max(0, Number(b[s.key] || 0));
        if (v <= 0) return;
        const h = (v / maxVal) * plotH;
        yCursor -= h;
        parts.push(`<rect x="${x.toFixed(1)}" y="${yCursor.toFixed(1)}" width="${barW.toFixed(1)}" height="${Math.max(1, h).toFixed(1)}" rx="2" fill="${s.color}"/>`);
        tipLines.push(`${s.label}: ${v.toFixed(2)} h`);
      });
      if (b.eco_saved_kwh > 0) tipLines.push(`Eco: ${b.eco_saved_kwh} kWh (${b.eco_saved_min} min)`);
      const showLbl = idx % labelStep === 0 || idx === n - 1;
      return `<g>
        <title>${esc(tipLines.join("\n"))}</title>
        ${parts.join("")}
        ${showLbl ? `<text x="${cx.toFixed(1)}" y="${H - 10}" text-anchor="middle" fill="#94a3b8" font-size="10">${esc(b.label)}</text>` : ""}
      </g>`;
    }).join("");

    return `<div class="an-svg-wrap"><svg viewBox="0 0 ${W} ${H}" preserveAspectRatio="xMidYMid meet">${gridLines}${bars}</svg></div>`;
  }

  _renderAnalyticsSvgLines(buckets, lineDefs, opts = {}) {
    const unit = opts.unit || "°C";
    const isEnergy = unit === "kWh";
    const causeMarkers = Boolean(opts.causeMarkers);
    const visible = lineDefs.filter((s) => !this._analyticsHiddenSeries[s.key]);
    const W = 760, H = 220, padL = isEnergy ? 54 : 46, padR = 16, padT = 18, padB = 34;
    const plotW = W - padL - padR;
    const plotH = H - padT - padB;
    const allVals = [];
    buckets.forEach((b) => visible.forEach((s) => {
      if (b[s.key] !== null && b[s.key] !== undefined) allVals.push(Number(b[s.key]));
    }));
    const rawMin = allVals.length ? Math.min(...allVals, 0) : (isEnergy ? 0 : -5);
    const rawMax = allVals.length ? Math.max(...allVals, isEnergy ? 0.5 : 10) : (isEnergy ? 2 : 25);
    const minV = isEnergy ? 0 : Math.floor(rawMin - 1);
    const maxV = isEnergy ? Math.max(0.5, Number((rawMax * 1.15).toFixed(2))) : Math.ceil(rawMax + 1);
    const span = Math.max(isEnergy ? 0.5 : 2, maxV - minV);
    const n = Math.max(1, buckets.length);
    const xFor = (i) => padL + (n === 1 ? plotW / 2 : (i / (n - 1)) * plotW);
    const yFor = (v) => padT + plotH * (1 - (v - minV) / span);

    const gridLines = [0, 0.25, 0.5, 0.75, 1].map((frac) => {
      const val = minV + span * frac;
      const y = yFor(val);
      const yLbl = isEnergy ? `${val.toFixed(val < 2 ? 2 : 1)} kWh` : `${val.toFixed(0)}°C`;
      return `<line x1="${padL}" y1="${y.toFixed(1)}" x2="${W - padR}" y2="${y.toFixed(1)}" stroke="rgba(148,163,184,0.16)" stroke-dasharray="3,3"/>
        <text x="${padL - 6}" y="${(y + 3.5).toFixed(1)}" text-anchor="end" fill="#94a3b8" font-size="10">${yLbl}</text>`;
    }).join("");

    const zeroLine = (!isEnergy && minV < 0 && maxV > 0)
      ? `<line x1="${padL}" y1="${yFor(0).toFixed(1)}" x2="${W - padR}" y2="${yFor(0).toFixed(1)}" stroke="rgba(148,163,184,0.4)" stroke-width="1"/>`
      : "";

    const causeMeta = {
      priming: { color: "#38bdf8", shape: "diamond", label: this.t("analytics.hx_cause_priming") },
      antiseize: { color: "#a855f7", shape: "triangle", label: this.t("analytics.hx_cause_antiseize") },
      stagnant: { color: "#f43f5e", shape: "square", label: this.t("analytics.hx_cause_stagnant") },
      normal: { color: "#22c55e", shape: "dot", label: this.t("analytics.hx_cause_normal") },
    };

    const markersSvg = [];
    const paths = visible.map((s) => {
      let d = "";
      const dots = [];
      buckets.forEach((b, idx) => {
        const v = b[s.key];
        if (v === null || v === undefined) return;
        const x = xFor(idx);
        const y = yFor(Number(v));
        d += (d ? " L " : "M ") + `${x.toFixed(1)} ${y.toFixed(1)}`;
        let ttText = `${b.full_label || b.label} — ${s.label}: ${isEnergy ? Number(v).toFixed(2) : v} ${unit}`;
        if (causeMarkers && s.key === "hx_drop_avg") {
          const cm = causeMeta[b.hx_cause] || causeMeta.normal;
          const extraParts = [`${this.t("analytics.hx_cause_lbl")}: ${cm.label}`];
          if (b.priming_min > 0) extraParts.push(`${this.t("analytics.hx_cause_priming")}: ${b.priming_min} min${b.hx_drop_priming_avg != null ? ` (HX ${b.hx_drop_priming_avg} °C)` : ""}`);
          if (b.antiseize_min > 0) extraParts.push(`${this.t("analytics.hx_cause_antiseize")}: ${b.antiseize_min} min`);
          if (b.stagnant_min > 0) extraParts.push(`${this.t("analytics.hx_cause_stagnant")}: ${b.stagnant_min} min`);
          ttText += ` | ${extraParts.join(" · ")}`;
        }
        dots.push(`<circle cx="${x.toFixed(1)}" cy="${y.toFixed(1)}" r="3.4" fill="${s.color}"><title>${esc(ttText)}</title></circle>`);
      });
      return `${d ? `<path d="${d}" fill="none" stroke="${s.color}" stroke-width="2.2" ${s.dash ? `stroke-dasharray="${s.dash}"` : ""}/>` : ""}${dots.join("")}`;
    }).join("");

    if (causeMarkers && !this._analyticsHiddenSeries["hx_drop_avg"]) {
      buckets.forEach((b, idx) => {
        if (!b.hx_cause || b.hx_cause === "normal") return;
        const cm = causeMeta[b.hx_cause];
        if (!cm) return;
        const yVal = b.hx_drop_avg ?? b.hx_drop_priming_avg ?? b.delta_t_avg ?? 0;
        const x = xFor(idx);
        const y = yFor(Number(yVal));
        const tt = `${b.full_label || b.label} — ${cm.label}`
          + (b.priming_min > 0 ? ` · ${b.priming_min} min` : "")
          + (b.antiseize_min > 0 ? ` · ${b.antiseize_min} min` : "")
          + (b.stagnant_min > 0 ? ` · ${b.stagnant_min} min` : "")
          + (b.hx_drop_priming_avg != null ? ` · HX(${this.t("analytics.hx_cause_priming")}): ${b.hx_drop_priming_avg} °C` : "");
        if (cm.shape === "diamond") {
          markersSvg.push(`<polygon points="${x.toFixed(1)},${(y - 6.5).toFixed(1)} ${(x + 5.5).toFixed(1)},${y.toFixed(1)} ${x.toFixed(1)},${(y + 6.5).toFixed(1)} ${(x - 5.5).toFixed(1)},${y.toFixed(1)}" fill="${cm.color}" stroke="#0f172a" stroke-width="1.1"><title>${esc(tt)}</title></polygon>`);
        } else if (cm.shape === "triangle") {
          markersSvg.push(`<polygon points="${x.toFixed(1)},${(y - 6.5).toFixed(1)} ${(x + 5.8).toFixed(1)},${(y + 4.8).toFixed(1)} ${(x - 5.8).toFixed(1)},${(y + 4.8).toFixed(1)}" fill="${cm.color}" stroke="#0f172a" stroke-width="1.1"><title>${esc(tt)}</title></polygon>`);
        } else {
          markersSvg.push(`<rect x="${(x - 4.5).toFixed(1)}" y="${(y - 4.5).toFixed(1)}" width="9" height="9" rx="1.5" fill="${cm.color}" stroke="#0f172a" stroke-width="1.1"><title>${esc(tt)}</title></rect>`);
        }
      });
    }

    const labelStep = n > 18 ? 3 : (n > 10 ? 2 : 1);
    const xLabels = buckets.map((b, idx) => (
      (idx % labelStep === 0 || idx === n - 1)
        ? `<text x="${xFor(idx).toFixed(1)}" y="${H - 10}" text-anchor="middle" fill="#94a3b8" font-size="10">${esc(b.label)}</text>`
        : ""
    )).join("");

    return `<div class="an-svg-wrap"><svg viewBox="0 0 ${W} ${H}" preserveAspectRatio="xMidYMid meet">${gridLines}${zeroLine}${paths}${markersSvg.join("")}${xLabels}</svg></div>`;
  }

  _renderAnalytics(status) {
    if (!this._analyticsData && !this._analyticsLoading && !this._analyticsError) {
      window.setTimeout(() => this._loadAnalytics(), 0);
    }
    const ad = this._analyticsData;
    const kpi = ad?.kpi || {};
    const buckets = ad?.buckets || [];
    const events = ad?.recent_events || [];
    const eco = status?.pump_eco || {};

    const rangeOpts = [
      ["24h", this.t("analytics.range_24h")],
      ["7d", this.t("analytics.range_7d")],
      ["30d", this.t("analytics.range_30d")],
      ["season", this.t("analytics.range_season")],
    ];

    const modeSeries = [
      { key: "pv_free_h", color: "#facc15", label: this.t("scada.tl_electric_pv_free") },
      { key: "pv_partial_h", color: "#a3e635", label: this.t("scada.tl_electric_pv_partial") },
      { key: "battery_h", color: "#38bdf8", label: this.t("scada.tl_electric_battery") },
      { key: "grid_h", color: "#f43f5e", label: this.t("scada.tl_electric_grid") },
      { key: "fancoil_h", color: "#f97316", label: this.t("modes.fancoil_heating") },
      { key: "eco_h", color: "#4ade80", label: this.t("scada.state_eco_parked") },
      { key: "gas_h", color: "#ef4444", label: this.t("modes.gas_heating") },
    ];

    const tempSeries = [
      { key: "delta_t_avg", color: "#f97316", label: this.t("analytics.series_delta_t") },
      { key: "hx_drop_avg", color: "#eab308", label: this.t("analytics.series_hx_drop"), dash: "5,3" },
      { key: "outdoor_avg", color: "#38bdf8", label: this.t("analytics.series_outdoor") },
    ];

    const renderLegend = (defs) => `
      <div class="an-legend">
        ${defs.map((s) => `
          <button type="button" class="an-leg-btn ${this._analyticsHiddenSeries[s.key] ? "off" : ""}" data-an-series="${esc(s.key)}">
            <span class="tl-dot" style="background:${s.color};margin:0"></span>
            <span>${esc(s.label)}</span>
          </button>`).join("")}
      </div>`;

    const pvShareTxt = kpi.pv_free_share_pct != null ? `${kpi.pv_free_share_pct}%` : "—";
    const dtTxt = kpi.avg_delta_t != null ? `${kpi.avg_delta_t} °C` : "—";
    const betaCfgOn = Boolean(this._data?.config?.dc_inverter_beta_enabled || status?.dc_inverter_beta?.enabled);
    const betaAn = ad?.dc_beta_summary || null;
    const betaBuckets = ad?.dc_beta_buckets || [];
    const showBetaAn = Boolean(betaCfgOn || (betaAn && (betaAn.saved_total_kwh > 0 || (betaAn.devices || []).length > 0)));
    const betaChartSeries = [
      { key: "saved_kwh", color: "#a855f7", label: this.t("analytics.beta_series_saved") },
      { key: "pv_harvest_kwh", color: "#facc15", label: this.t("analytics.beta_series_pv") },
      { key: "real_kwh", color: "#38bdf8", label: this.t("analytics.beta_series_real") },
      { key: "nominal_kwh", color: "#94a3b8", label: this.t("analytics.beta_series_nom"), dash: "5,3" },
    ];

    return `
      <div class="card" style="padding:12px 16px">
        <div class="row" style="justify-content:space-between;align-items:center;flex-wrap:wrap;gap:10px">
          <div>
            <h2 style="margin:0;font-size:16px">📊 ${esc(this.t("analytics.title"))}</h2>
            <div style="font-size:12px;opacity:.75;margin-top:2px">${esc(this.t("analytics.subtitle"))}</div>
          </div>
          <div class="row" style="gap:6px;flex-wrap:wrap">
            ${rangeOpts.map(([rk, rl]) => `
              <button type="button" class="pill ${this._analyticsRange === rk ? "active" : ""}" data-an-range="${rk}">${esc(rl)}</button>`).join("")}
            <button type="button" class="btn btn-sm" id="btn-an-refresh" ${this._analyticsLoading ? "disabled" : ""}>🔄 ${esc(this.t("buttons.refresh"))}</button>
          </div>
        </div>
      </div>

      ${this._analyticsError ? `<div class="card" style="border-color:#ef4444;color:#fca5a5">${esc(this._analyticsError)}</div>` : ""}

      <div class="an-kpi-grid">
        <div class="an-kpi">
          <div class="an-kpi-bar" style="background:#4ade80"></div>
          <div class="an-kpi-lbl">${esc(this.t("analytics.kpi_eco_title"))}</div>
          <div class="an-kpi-val">${esc(kpi.eco_saved_kwh ?? 0)} kWh</div>
          <div class="an-kpi-sub">${esc(this.t("analytics.kpi_eco_sub", { min: kpi.eco_saved_min ?? 0, deg: kpi.eco_saved_buf_c ?? "—" }))}</div>
        </div>
        <div class="an-kpi">
          <div class="an-kpi-bar" style="background:#facc15"></div>
          <div class="an-kpi-lbl">${esc(this.t("analytics.kpi_pv_title"))}</div>
          <div class="an-kpi-val">${esc(pvShareTxt)}</div>
          <div class="an-kpi-sub">${esc(this.t("analytics.kpi_pv_sub", { pv: kpi.pv_kwh ?? 0, batt: kpi.battery_kwh ?? 0, grid: kpi.grid_kwh ?? 0 }))}</div>
        </div>
        <div class="an-kpi">
          <div class="an-kpi-bar" style="background:#f97316"></div>
          <div class="an-kpi-lbl">${esc(this.t("analytics.kpi_dt_title"))}</div>
          <div class="an-kpi-val">${esc(dtTxt)}</div>
          <div class="an-kpi-sub">${esc(this.t("analytics.kpi_dt_sub", { hx: kpi.avg_hx_drop ?? "—", out: kpi.avg_outdoor ?? "—" }))}</div>
        </div>
        <div class="an-kpi">
          <div class="an-kpi-bar" style="background:#38bdf8"></div>
          <div class="an-kpi-lbl">${esc(this.t("analytics.kpi_hours_title"))}</div>
          <div class="an-kpi-val">${esc(kpi.active_heating_h ?? 0)} h</div>
          <div class="an-kpi-sub">${esc(this.t("analytics.kpi_hours_sub", { fc: kpi.fancoil_h ?? 0, el: kpi.electric_total_h ?? 0, eco: kpi.eco_standby_h ?? 0 }))}</div>
        </div>
        ${showBetaAn ? `
          <div class="an-kpi">
            <div class="an-kpi-bar" style="background:#a855f7"></div>
            <div class="an-kpi-lbl">🧪 ${esc(this.t("analytics.kpi_beta_title"))}</div>
            <div class="an-kpi-val">${esc(betaAn?.range_saved_kwh ?? status?.dc_inverter_beta?.saved_24h_kwh ?? 0)} kWh</div>
            <div class="an-kpi-sub">${esc(this.t("analytics.kpi_beta_sub", {
              pv: betaAn?.range_pv_harvest_kwh ?? 0,
              tot: betaAn?.saved_total_kwh ?? status?.dc_inverter_beta?.saved_total_kwh ?? 0,
              real: betaAn?.range_real_kwh ?? 0,
              nom: betaAn?.range_nominal_kwh ?? 0,
            }))}</div>
          </div>
        ` : ""}
      </div>

      <div class="card">
        <div class="row" style="justify-content:space-between;align-items:center;margin-bottom:6px">
          <h3 style="margin:0;font-size:14px">${esc(this.t("analytics.chart_modes_title"))}</h3>
          <span style="font-size:11.5px;opacity:.7">${esc(this.t("analytics.chart_toggle_hint"))}</span>
        </div>
        ${buckets.length
          ? `${this._renderAnalyticsSvgBars(buckets, modeSeries)}${renderLegend(modeSeries)}`
          : `<p style="font-size:12.5px;opacity:.75;margin:8px 0">${esc(this._analyticsLoading ? this.t("loading_data") : this.t("analytics.empty_hint"))}</p>`}
      </div>

      <div class="card">
        <div class="row" style="justify-content:space-between;align-items:center;margin-bottom:6px">
          <h3 style="margin:0;font-size:14px">${esc(this.t("analytics.chart_temps_title"))}</h3>
          <span style="font-size:11.5px;opacity:.7">${esc(this.t("analytics.chart_temps_sub"))}</span>
        </div>
        ${buckets.length
          ? `${this._renderAnalyticsSvgLines(buckets, tempSeries, { unit: "°C", causeMarkers: true })}${renderLegend(tempSeries)}
             <div class="an-legend" style="margin-top:4px;font-size:11px;opacity:.85;gap:12px">
               <span>◆ <span style="color:#38bdf8">${esc(this.t("analytics.hx_cause_priming"))}</span></span>
               <span>▲ <span style="color:#a855f7">${esc(this.t("analytics.hx_cause_antiseize"))}</span></span>
               <span>■ <span style="color:#f43f5e">${esc(this.t("analytics.hx_cause_stagnant"))}</span></span>
             </div>`
          : `<p style="font-size:12.5px;opacity:.75;margin:8px 0">${esc(this._analyticsLoading ? this.t("loading_data") : this.t("analytics.empty_hint"))}</p>`}
      </div>

      ${showBetaAn ? `
        <div class="card" style="border-color:rgba(168,85,247,0.4)">
          <div class="row" style="justify-content:space-between;align-items:center;margin-bottom:6px;flex-wrap:wrap;gap:6px">
            <h3 style="margin:0;font-size:14px">🧪 ${esc(this.t("analytics.beta_chart_title"))}</h3>
            <span style="font-size:11.5px;opacity:.75">${esc(this.t("analytics.beta_chart_sub", {
              s24: betaAn?.saved_24h_kwh ?? status?.dc_inverter_beta?.saved_24h_kwh ?? 0,
              stot: betaAn?.saved_total_kwh ?? status?.dc_inverter_beta?.saved_total_kwh ?? 0,
            }))}</span>
          </div>
          ${betaBuckets.length
            ? `${this._renderAnalyticsSvgLines(betaBuckets, betaChartSeries, { unit: "kWh" })}${renderLegend(betaChartSeries)}`
            : `<p style="font-size:12.5px;opacity:.75;margin:8px 0">${esc(this.t("analytics.beta_no_data"))}</p>`}
          ${(betaAn?.devices || []).length ? `
            <div style="overflow-x:auto;margin-top:12px">
              <table>
                <thead>
                  <tr>
                    <th>${esc(this.t("help.beta_col_dev"))}</th>
                    <th>${esc(this.t("analytics.beta_col_hours"))}</th>
                    <th>${esc(this.t("analytics.beta_col_mod"))}</th>
                    <th>SCOP</th>
                    <th>${esc(this.t("analytics.beta_col_kwh"))}</th>
                    <th>${esc(this.t("analytics.beta_col_saved"))}</th>
                    <th>${esc(this.t("analytics.beta_col_events"))}</th>
                  </tr>
                </thead>
                <tbody>
                  ${(betaAn.devices || []).map((d) => `
                    <tr>
                      <td><strong>${esc(d.room_name || d.entity_id)}</strong><br><small style="opacity:.65"><code>${esc(d.entity_id)}</code></small></td>
                      <td>${d.active_h}h / ${d.standby_h}h</td>
                      <td>${d.avg_mod_pct != null ? `~${Math.round(d.avg_mod_pct)}%` : "—"}${d.avg_watts != null ? ` (~${Math.round(d.avg_watts)}W)` : ""}</td>
                      <td>${d.avg_scop ?? "—"}</td>
                      <td><strong>${d.real_kwh}</strong> / ${d.nominal_kwh} kWh</td>
                      <td style="color:#c084fc;font-weight:700">+${d.saved_kwh} kWh${d.pv_harvest_kwh > 0 ? ` <small style="color:#facc15">(☀ +${d.pv_harvest_kwh})</small>` : ""}</td>
                      <td>❄ ${d.defrost_cnt || 0} · 🌡 ${d.tray_cnt || 0} · 🎯 ${d.offset_adj_cnt || 0}</td>
                    </tr>`).join("")}
                </tbody>
              </table>
            </div>
          ` : ""}
        </div>
      ` : ""}

      <div class="card">
        <h3 style="margin:0 0 8px 0;font-size:14px">🧠 ${esc(this.t("analytics.eco_health_title"))}</h3>
        <div class="db-stat-grid" style="margin:0">
          <div class="db-stat-box">
            <div class="k">${esc(this.t("scada.tt_eco_adaptive"))}</div>
            <div class="v">k = ${esc(eco.k_factor ?? "—")}</div>
            <div class="k">${esc(this.t("analytics.eco_samples", { n: eco.learned_samples ?? 0 }))}</div>
          </div>
          <div class="db-stat-box">
            <div class="k">${esc(this.t("analytics.eco_idle_loss"))}</div>
            <div class="v">${esc(eco.idle_loss_kw_used ?? 0.8)} kW</div>
            <div class="k">${esc(eco.buffer_volume_liters ?? 500)} L</div>
          </div>
          <div class="db-stat-box">
            <div class="k">${esc(this.t("analytics.eco_saved_today_total"))}</div>
            <div class="v">${esc(eco.saved_kwh_today ?? 0)} / ${esc(eco.saved_kwh_total ?? 0)} kWh</div>
            <div class="k">${esc(eco.saved_min_today ?? 0)} / ${esc(eco.saved_min_total ?? 0)} min</div>
          </div>
          <div class="db-stat-box">
            <div class="k">${esc(this.t("scada.tt_buf_viability"))}</div>
            <div class="v" style="font-size:13px">${esc(eco.depletion_latched ? this.t("scada.viability_latched") : this.t("scada.viability_ok"))}</div>
            <div class="k">ΔT_out: ${esc(eco.outdoor_delta_t ?? "—")} °C · HX: ${esc(eco.hx_drop_c ?? "—")} °C</div>
          </div>
        </div>
      </div>

      <div class="card">
        <div class="row" style="justify-content:space-between;align-items:center;margin-bottom:8px">
          <h3 style="margin:0;font-size:14px">📜 ${esc(this.t("analytics.events_title"))}</h3>
          <button type="button" class="btn btn-sm" id="btn-an-open-db">🗄️ ${esc(this.t("settings_v2.cat_database"))}</button>
        </div>
        ${events.length
          ? `<div style="max-height:240px;overflow-y:auto;font-size:12.5px">
              ${events.map((ev) => `
                <div style="padding:5px 0;border-bottom:1px solid rgba(148,163,184,0.12);display:flex;gap:8px;align-items:baseline">
                  <span style="opacity:.65;white-space:nowrap;font-family:monospace">[${esc(ev.time_str)}]</span>
                  <span>${esc(this._formatLogItem({ key: ev.event_type, params: ev.details || {} }))}</span>
                </div>`).join("")}
            </div>`
          : `<p style="font-size:12.5px;opacity:.75;margin:0">${esc(this.t("analytics.events_empty"))}</p>`}
      </div>`;
  }

  _renderHelp(status) {
    const diagnostics = Boolean(this._data?.config?.enable_diagnostics);
    const isDry = Boolean(status.dry_run);
    const huDoc = this._docGithubUrls("hu");
    const enDoc = this._docGithubUrls("en");
    const isHuPrimary = (this._lang || "en").startsWith("hu");
    const docsOrder = isHuPrimary
      ? [
          { code: "hu", titleKey: "help.doc_hu_title", subKey: "help.doc_hu_sub", urls: huDoc },
          { code: "en", titleKey: "help.doc_en_title", subKey: "help.doc_en_sub", urls: enDoc },
        ]
      : [
          { code: "en", titleKey: "help.doc_en_title", subKey: "help.doc_en_sub", urls: enDoc },
          { code: "hu", titleKey: "help.doc_hu_title", subKey: "help.doc_hu_sub", urls: huDoc },
        ];
    return `
      <div class="card">
        <h2 style="margin:0 0 6px 0">${esc(this.t("help.doc_title"))}</h2>
        <p style="font-size:13px;opacity:.88;margin:0">${esc(this.t("help.doc_desc"))}</p>
        <div class="doc-grid">
          ${docsOrder.map((d) => `
            <div class="doc-item">
              <div>
                <div class="doc-item-title">${esc(this.t(d.titleKey))}</div>
                <p class="doc-item-sub">${esc(this.t(d.subKey))}</p>
              </div>
              <div class="row" style="gap:8px;flex-wrap:wrap">
                <button type="button" class="btn btn-primary" data-doc-download-gh="${d.code}" ${this._docDownloading === d.code ? "disabled" : ""}>
                  ⬇ ${esc(this.t(this._docDownloading === d.code ? "help.doc_downloading" : "help.doc_download_gh"))}
                </button>
                <a class="doc-btn-link" href="${esc(d.urls.blobUrl)}" target="_blank" rel="noopener">
                  ${esc(this.t("help.doc_open_gh"))}
                </a>
              </div>
            </div>
          `).join("")}
        </div>
      </div>

      ${(() => {
        const c = this._configDraft || this._data?.config || {};
        const bEnabled = Boolean(c.dc_inverter_beta_enabled);
        const bType = c.dc_inverter_compressor_type || "dc_inverter";
        const bWin = Number(c.dc_inverter_rolling_window_hours || 72);
        const bSamp = c.dc_inverter_sampling_mode || "event";
        const bStatus = status.dc_inverter_beta || {};
        const bDevs = bStatus.devices || {};
        const devsMap = status.devices || {};
        const bEntries = Object.entries(bDevs);
        const sampleTotal = bStatus.learned_samples_total ?? bEntries.reduce((acc, [, d]) => acc + (Number(d?.samples) || 0), 0);
        const betaDocFile = (this._lang || "en").startsWith("hu") ? "BETA_DC_INVERTER_HU.md" : "BETA_DC_INVERTER_EN.md";
        const betaDocUrl = `https://github.com/karolyia79/ha-hybrid-heating/blob/main/docs/${betaDocFile}`;
        return `
      <div class="card" id="beta-dc-inverter-card" style="${bEnabled ? "border-color:rgba(168,85,247,0.45)" : ""}">
        <div class="row" style="justify-content:space-between;align-items:center;flex-wrap:wrap;gap:8px">
          <div>
            <h2 style="margin:0 0 4px 0">🧪 ${esc(this.t("help.beta_title"))} <span class="badge badge-purple">${esc(this.t("help.beta_tag"))}</span></h2>
            <p style="font-size:13px;opacity:.85;margin:0">${esc(this.t("help.beta_desc"))}</p>
          </div>
          <div class="row" style="gap:6px;flex-wrap:wrap">
            <a class="doc-btn-link" href="${esc(betaDocUrl)}" target="_blank" rel="noopener">📘 ${esc(this.t("help.beta_doc_link"))}</a>
            <button type="button" class="btn btn-primary btn-sm" id="btn-capture-dc-beta-bl" title="${esc(this.t("help.beta_capture_hint"))}">🎯 ${esc(this.t("help.beta_capture_bl"))}</button>
            <button type="button" class="btn btn-sm" id="btn-reset-dc-beta">${esc(this.t("help.beta_reset"))}</button>
          </div>
        </div>

        <div class="grid-form" style="margin-top:12px">
          <label class="inline-check">
            <input type="checkbox" data-cfg-bool="dc_inverter_beta_enabled" data-cfg-structural="1" ${bEnabled ? "checked" : ""}>
            <span><strong>${esc(this.t("help.beta_enable"))}</strong></span>
          </label>
          <label>
            <span>${esc(this.t("help.beta_type"))}</span>
            <select data-cfg-str="dc_inverter_compressor_type">
              <option value="ac" ${bType === "ac" ? "selected" : ""}>AC (fix / on-off)</option>
              <option value="ac_inverter" ${bType === "ac_inverter" ? "selected" : ""}>AC-Inverter</option>
              <option value="dc_inverter" ${bType === "dc_inverter" ? "selected" : ""}>DC-Inverter</option>
            </select>
          </label>
          <label title="${esc(this.t("help.beta_window_hint"))}">
            <span>${esc(this.t("help.beta_window"))}</span>
            <select data-cfg-num-sel="dc_inverter_rolling_window_hours">
              <option value="24" ${bWin === 24 ? "selected" : ""}>24 h</option>
              <option value="72" ${bWin === 72 ? "selected" : ""}>72 h (${esc(this.t("help.beta_recommended"))})</option>
              <option value="168" ${bWin === 168 ? "selected" : ""}>168 h (7 d)</option>
            </select>
          </label>
          <label title="${esc(this.t("help.beta_sampling_hint"))}">
            <span>${esc(this.t("help.beta_sampling"))}</span>
            <select data-cfg-str="dc_inverter_sampling_mode">
              <option value="event" ${bSamp === "event" ? "selected" : ""}>${esc(this.t("help.beta_samp_event"))}</option>
              <option value="state_only" ${bSamp === "state_only" ? "selected" : ""}>${esc(this.t("help.beta_samp_state"))}</option>
              <option value="hourly_only" ${bSamp === "hourly_only" ? "selected" : ""}>${esc(this.t("help.beta_samp_hourly"))}</option>
            </select>
          </label>
          <label title="${esc(this.t("help.beta_manual_bl_hint"))}">
            <span>${esc(this.t("help.beta_manual_bl"))}</span>
            <input type="number" min="0" max="10000" step="10" data-cfg-num="dc_inverter_manual_baseline_w" value="${Number(c.dc_inverter_manual_baseline_w || 0)}">
          </label>
          <label title="${esc(this.t("help.beta_batt_cap_hint"))}">
            <span>${esc(this.t("help.beta_batt_cap"))}</span>
            <input type="number" min="1" max="200" step="0.5" data-cfg-num="battery_capacity_kwh" value="${Number(c.battery_capacity_kwh ?? 10)}">
          </label>
        </div>

        <div style="margin-top:12px;padding-top:10px;border-top:1px solid rgba(148,163,184,0.16)">
          <div style="font-size:12px;font-weight:700;opacity:.85;margin-bottom:6px">👁 ${esc(this.t("help.beta_visual_hdr"))}</div>
          <div class="grid-form">
            <label class="inline-check">
              <input type="checkbox" data-cfg-bool="dc_inverter_show_power_flow" ${(c.dc_inverter_show_power_flow ?? false) ? "checked" : ""}>
              <span>${esc(this.t("help.beta_show_pf"))}</span>
            </label>
            <label class="inline-check">
              <input type="checkbox" data-cfg-bool="dc_inverter_show_watts" ${(c.dc_inverter_show_watts ?? true) ? "checked" : ""}>
              <span>${esc(this.t("help.beta_show_w"))}</span>
            </label>
            <label class="inline-check">
              <input type="checkbox" data-cfg-bool="dc_inverter_show_pct" ${(c.dc_inverter_show_pct ?? true) ? "checked" : ""}>
              <span>${esc(this.t("help.beta_show_pct"))}</span>
            </label>
          </div>
        </div>

        <div style="margin-top:12px;padding-top:10px;border-top:1px solid rgba(148,163,184,0.16)">
          <div style="font-size:12px;font-weight:700;opacity:.85;margin-bottom:6px">⚡ ${esc(this.t("help.beta_opt_hdr"))}</div>
          <div class="grid-form">
            <label class="inline-check" title="${esc(this.t("help.beta_opt_pv_hint"))}">
              <input type="checkbox" data-cfg-bool="dc_inverter_opt_dynamic_pv" ${c.dc_inverter_opt_dynamic_pv ? "checked" : ""}>
              <span>${esc(this.t("help.beta_opt_pv"))}</span>
            </label>
            <label class="inline-check" title="${esc(this.t("help.beta_opt_offset_hint"))}">
              <input type="checkbox" data-cfg-bool="dc_inverter_opt_proactive_offset" ${c.dc_inverter_opt_proactive_offset ? "checked" : ""}>
              <span>${esc(this.t("help.beta_opt_offset"))}</span>
            </label>
            <label class="inline-check" title="${esc(this.t("help.beta_opt_biv_hint"))}">
              <input type="checkbox" data-cfg-bool="dc_inverter_opt_saturation_bivalent" ${c.dc_inverter_opt_saturation_bivalent ? "checked" : ""}>
              <span>${esc(this.t("help.beta_opt_biv"))}</span>
            </label>
            <label class="inline-check" title="${esc(this.t("help.beta_opt_cop_hint"))}">
              <input type="checkbox" data-cfg-bool="dc_inverter_opt_cop_zone" ${c.dc_inverter_opt_cop_zone ? "checked" : ""}>
              <span>${esc(this.t("help.beta_opt_cop"))}</span>
            </label>
            <label class="inline-check" title="${esc(this.t("help.beta_opt_defrost_hint"))}">
              <input type="checkbox" data-cfg-bool="dc_inverter_opt_defrost_guard" ${c.dc_inverter_opt_defrost_guard ? "checked" : ""}>
              <span>${esc(this.t("help.beta_opt_defrost"))}</span>
            </label>
            <label class="inline-check" title="${esc(this.t("help.beta_opt_batt_hint"))}">
              <input type="checkbox" data-cfg-bool="dc_inverter_opt_battery_analytics" ${c.dc_inverter_opt_battery_analytics ? "checked" : ""}>
              <span>${esc(this.t("help.beta_opt_batt"))}</span>
            </label>
          </div>
        </div>

        <div class="row" style="justify-content:space-between;align-items:center;margin-top:12px;flex-wrap:wrap;gap:8px">
          <div style="font-size:12px;opacity:.88">
            ${esc(this.t("help.beta_stats", {
              net: bStatus.net_load_watts != null ? `${Math.round(bStatus.net_load_watts)} W` : "—",
              base: bStatus.baseline_watts != null ? `${Math.round(bStatus.baseline_watts)} W (${this.t(`help.beta_src_${bStatus.baseline_source || "none"}`)})` : this.t("help.beta_cal_short"),
              scop: bStatus.scop_est ?? "—",
              samples: sampleTotal,
            }))}
            ${bEnabled ? `<div style="margin-top:3px;color:#c084fc;font-weight:600">💾 24h: +${Number(bStatus.saved_24h_kwh || 0).toFixed(2)} kWh · ${esc(this.t("help.beta_total_short"))}: +${Number(bStatus.saved_total_kwh || 0).toFixed(2)} kWh${bStatus.battery_autonomy_hours != null ? ` · 🔋 ~${bStatus.battery_autonomy_hours} h` : ""}</div>` : ""}
          </div>
          <button type="button" class="btn btn-ok btn-sm" id="btn-save-beta-cfg">${esc(this.t("buttons.save_settings"))}</button>
        </div>

        ${bEnabled && bEntries.length ? `
          <div style="overflow-x:auto;margin-top:12px">
            <table>
              <thead>
                <tr>
                  <th>${esc(this.t("help.beta_col_dev"))}</th>
                  <th>${esc(this.t("help.beta_col_state"))}</th>
                  <th>${esc(this.t("help.beta_col_est"))}</th>
                  <th>ΔT</th>
                  <th>${esc(this.t("help.beta_col_conf"))}</th>
                  <th>${esc(this.t("help.beta_col_samples"))}</th>
                </tr>
              </thead>
              <tbody>
                ${bEntries.map(([eid, bd]) => {
                  const dName = devsMap[eid]?.friendly_name || eid;
                  const stLbl = this.t(`help.beta_state_${bd.state || "off"}`);
                  const confLbl = this.t(`help.beta_conf_${bd.confidence || "idle"}`);
                  const estTxt = (bd.state === "heating" || bd.state === "saturated")
                    ? `~${bd.raw_modulation_pct ?? 0}% / ~${Math.round(bd.raw_estimated_watts || 0)} W`
                    : (bd.state === "standby" || bd.state === "tray_heater" || bd.state === "defrost"
                        ? `~${Math.round(bd.raw_estimated_watts || 0)} W`
                        : "—");
                  const extraFlags = [
                    bd.cop_optimal ? "🌿 COP" : "",
                    bd.short_cycling ? "🔁" : "",
                    bd.spike_guarded ? "⚠" : "",
                  ].filter(Boolean).join(" ");
                  return `
                    <tr>
                      <td><strong>${esc(dName)}</strong><br><small style="opacity:.65"><code>${esc(eid)}</code></small></td>
                      <td><span class="badge ${bd.active_estimated ? "badge-ok" : (bd.state === "defrost" ? "badge-info" : (bd.state === "tray_heater" ? "badge-warn" : "badge-muted"))}">${esc(stLbl)}</span></td>
                      <td>${esc(estTxt)} ${extraFlags ? `<small style="opacity:.8">${esc(extraFlags)}</small>` : ""}</td>
                      <td>${bd.delta_t != null ? `${Number(bd.delta_t).toFixed(1)} °C` : "—"}</td>
                      <td>${esc(confLbl)}</td>
                      <td>${bd.samples ?? 0}</td>
                    </tr>`;
                }).join("")}
              </tbody>
            </table>
          </div>
        ` : ""}
      </div>`;
      })()}
      <div class="card ${isDry ? "card-warn" : ""}">
        <div class="row" style="justify-content:space-between">
          <div>
            <h2 style="margin:0 0 6px 0">${esc(this.t("help.dry_run_title"))}</h2>
            <p style="font-size:13px;opacity:.9;margin:0">${esc(this.t(isDry ? "help.dry_run_on_desc" : "help.dry_run_off_desc"))}</p>
          </div>
          <button class="btn ${isDry ? "btn-ok" : "btn-warn"}" id="btn-help-toggle-dry">
            ${esc(this.t(isDry ? "buttons.dry_run_turn_off" : "buttons.dry_run_turn_on"))}
          </button>
        </div>
      </div>

      <div class="card">
        <h2>${esc(this.t("help.title"))}</h2>
        <p>${esc(this.t("help.description"))}</p>
        <h3>${esc(this.t("help.reason_title"))}</h3>
        <p><strong>${esc(this.t(`modes.${status.mode || "standby"}`))}:</strong>
          ${esc(this.t(`reasons.${status.mode_reason || "no_heating_demand"}`))}</p>
      </div>
      <div class="card">
        <h2>${esc(this.t("help.entities_title"))}</h2>
        <h3>${esc(this.t("help.core_entities"))}</h3>
        <ul>
          <li><strong>${esc(this.t("help.entity_control_mode"))}</strong> — ${esc(this.t("help.mode_select"))}</li>
          <li><strong>${esc(this.t("help.entity_season_profile"))}</strong> — ${esc(this.t("help.season_select"))}</li>
          <li><strong>${esc(this.t("help.entity_schedule_template"))}</strong> — ${esc(this.t("help.schedule_template_select"))}</li>
          <li><strong>${esc(this.t("help.entity_summary_sensor"))}</strong> — ${esc(this.t("help.summary_sensor"))}</li>
          <li><strong>${esc(this.t("help.entity_mode_sensor"))}</strong> — ${esc(this.t("help.mode_sensor"))}</li>
          <li><strong>${esc(this.t("help.entity_runtime_sensors"))}</strong> — ${esc(this.t("help.runtime_sensors"))}</li>
          <li><strong>${esc(this.t("help.entity_energy_sensors"))}</strong> — ${esc(this.t("help.energy_sensors"))}</li>
          <li><strong>${esc(this.t("help.entity_switches"))}</strong> — ${esc(this.t("help.switches"))}</li>
          <li><strong>${esc(this.t("help.entity_away_binary"))}</strong> — ${esc(this.t("help.away_sensor"))}</li>
        </ul>
        ${diagnostics ? `
          <h3>${esc(this.t("help.optional_entities"))}</h3>
          <ul>
            <li><strong>${esc(this.t("help.entity_optional_sensors"))}</strong> — ${esc(this.t("help.diagnostics"))}</li>
            <li><strong>${esc(this.t("help.entity_optional_binary_sensors"))}</strong> — ${esc(this.t("help.safety_sensors"))}</li>
          </ul>
        ` : ""}
      </div>
    `;
  }

  _bindEvents() {
    const r = this.shadowRoot;
    const on = (sel, ev, fn) => { const el = r.querySelector(sel); if (el) el.addEventListener(ev, fn); };
    const status = this._data?.status || {};

    on("#btn-ha-menu", "click", () => {
      this.dispatchEvent(new CustomEvent("hass-toggle-menu", { bubbles: true, composed: true }));
    });
    on("#btn-version-info", "click", () => { this._showReleaseModal = true; this._render(); });
    const openAiModal = (view = "overview") => {
      this._showAiModal = true;
      this._aiModalView = view;
      this._loadAiStatus();
    };
    on("#btn-header-ai", "click", () => openAiModal("overview"));
    on("#btn-header-ml-badge", "click", () => openAiModal("overview"));
    on("#btn-header-ailink-badge", "click", () => openAiModal("overview"));

    r.querySelectorAll("[data-live-view]").forEach((btn) =>
      btn.addEventListener("click", () => {
        this._liveViewMode = btn.dataset.liveView;
        this._render();
      })
    );
    on("#btn-toggle-live-details", "click", () => {
      this._liveDetailsOpen = !this._liveDetailsOpen;
      this._render();
    });
    const ttEl = r.querySelector("#scada-tooltip");
    if (ttEl) {
      r.querySelectorAll("[data-tt]").forEach((el) => {
        el.addEventListener("mouseenter", (e) => {
          try {
            const payload = JSON.parse(el.dataset.tt || "{}");
            const rowsHtml = (payload.rows || []).map(([k, v]) => `<div class="scada-tt-row"><span class="scada-tt-k">${esc(k)}</span><span class="scada-tt-v">${esc(v)}</span></div>`).join("");
            ttEl.innerHTML = `<h4>${esc(payload.title || "")}</h4>${rowsHtml}`;
            ttEl.style.display = "block";
            ttEl.style.left = `${Math.min(window.innerWidth - 325, e.clientX + 14)}px`;
            ttEl.style.top = `${Math.min(window.innerHeight - 180, e.clientY + 14)}px`;
          } catch (_e) {}
        });
        el.addEventListener("mousemove", (e) => {
          ttEl.style.left = `${Math.min(window.innerWidth - 325, e.clientX + 14)}px`;
          ttEl.style.top = `${Math.min(window.innerHeight - 180, e.clientY + 14)}px`;
        });
        el.addEventListener("mouseleave", () => { ttEl.style.display = "none"; });
      });
    }
    r.querySelectorAll("[data-scada-open]").forEach((el) =>
      el.addEventListener("click", () => {
        this._scadaDrawer = el.dataset.scadaOpen;
        this._render();
      })
    );
    const closeDrawer = () => { this._scadaDrawer = null; this._render(); };
    on("#btn-close-scada-drawer", "click", closeDrawer);
    on("#btn-close-scada-drawer-2", "click", closeDrawer);
    on("#scada-drawer-bg", "click", (e) => { if (e.target.id === "scada-drawer-bg") closeDrawer(); });
    on("#btn-drawer-open-settings", "click", (e) => {
      this._settingsCat = e.currentTarget.dataset.cat || "setup";
      this._scadaDrawer = null;
      this._tab = "settings";
      this._render();
    });
    on("#btn-drawer-save-cfg", "click", async () => {
      this._syncVisibleConfigInputsToDraft();
      this._scadaDrawer = null;
      await this._saveConfig();
    });
    on("#btn-drawer-room-minus", "click", (e) => {
      const rid = e.currentTarget.dataset.roomId;
      const nxt = Math.max(16, Math.round((Number(e.currentTarget.dataset.cur) - 0.5) * 2) / 2);
      this._runAction("set_room_override", { room_id: rid, temp: nxt, hvac_mode: this._data?.status?.cooling_mode_active ? "cool" : "heat" });
    });
    on("#btn-drawer-room-plus", "click", (e) => {
      const rid = e.currentTarget.dataset.roomId;
      const nxt = Math.min(28, Math.round((Number(e.currentTarget.dataset.cur) + 0.5) * 2) / 2);
      this._runAction("set_room_override", { room_id: rid, temp: nxt, hvac_mode: this._data?.status?.cooling_mode_active ? "cool" : "heat" });
    });
    on("#btn-drawer-room-clear-ov", "click", (e) => {
      this._runAction("clear_room_override", { room_id: e.currentTarget.dataset.roomId });
    });

    r.querySelectorAll("[data-fix-tab]").forEach((btn) =>
      btn.addEventListener("click", () => {
        this._tab = btn.dataset.fixTab || "devices";
        if (btn.dataset.fixCat) this._settingsCat = btn.dataset.fixCat;
        if (btn.dataset.fixSearch) this._settingsSearch = btn.dataset.fixSearch;
        this._render();
      })
    );

    r.querySelectorAll("[data-cfg-cat]").forEach((btn) =>
      btn.addEventListener("click", () => {
        this._settingsCat = btn.dataset.cfgCat;
        this._settingsSearch = "";
        this._settingsModifiedOnly = false;
        this._render();
        if (this._settingsCat === "database") this._loadAnalyticsStats();
      })
    );
    const searchInp = r.querySelector("#inp-settings-search");
    if (searchInp) {
      searchInp.addEventListener("input", (e) => {
        this._settingsSearch = e.target.value;
        const posEnd = e.target.selectionStart;
        this._render();
        const ref = this.shadowRoot.querySelector("#inp-settings-search");
        if (ref) { ref.focus(); try { ref.setSelectionRange(posEnd, posEnd); } catch (_err) {} }
      });
    }
    on("#btn-cfg-filter-all", "click", () => { this._settingsModifiedOnly = false; this._render(); });
    on("#btn-cfg-filter-mod", "click", () => { this._settingsModifiedOnly = true; this._render(); });
    r.querySelectorAll("[data-toggle-eng]").forEach((btn) =>
      btn.addEventListener("click", () => {
        const k = btn.dataset.toggleEng;
        this._engOpen[k] = !this._engOpen[k];
        this._render();
      })
    );
    r.querySelectorAll("[data-apply-preset]").forEach((btn) =>
      btn.addEventListener("click", async () => {
        const pid = btn.dataset.applyPreset;
        const pname = btn.dataset.presetName || pid;
        if (!window.confirm(this.t("settings_v2.preset_confirm", { name: pname }))) return;
        await this._runAction("apply_preset", { preset_id: pid });
        this._showToast(this.t("settings_v2.preset_applied", { name: pname }));
        window.setTimeout(() => this._loadState(true, true), 1300);
      })
    );
    r.querySelectorAll("[data-reset-cat]").forEach((btn) =>
      btn.addEventListener("click", () => {
        if (!this._configDraft) return;
        const cat = btn.dataset.resetCat;
        const defs = this._data?.config_defaults || {};
        const catKeys = {
          sources: ["direct_electric_unit_watts","direct_electric_pv_dump","direct_electric_allow_battery","direct_electric_min_switch_sec","gas_convector_heat_threshold","gas_convector_min_switch_sec","buffer_min_temp","buffer_max_safety_temp","return_min_temp","pump_auto_shutoff","pump_eco_enabled","pump_eco_mode","pump_eco_preheat_min","pump_eco_min_run_min","pump_eco_min_off_min","pump_eco_overrun_min","buffer_volume_liters","pump_eco_idle_loss_kw","pump_cold_start_margin","source_fault_timeout_min","source_min_dwell_min","pump_antiseize_enabled","heating_priority_mild","heating_priority_cold","solar_thermal_start_delta","solar_thermal_stop_delta","solar_thermal_max_temp","a2w_bivalent_temp","a2w_buffer_target_temp","a2w_pv_boost_delta","gas_buffer_min_temp","gas_buffer_max_temp"],
          solar: ["pv_coverage_percent","ac_unit_watts","soc_start_percent","soc_stop_percent","solar_pauses_fancoil","buffer_priority_over_battery","pv_allow_partial_staging","pv_wait_battery_recharge","solar_pause_min_outdoor_enabled","solar_pause_min_outdoor_temp","pv_start_delay_sec","pv_stop_delay_sec"],
          comfort: ["frost_protection_temp","summer_outdoor_cutoff","manual_override_minutes","boost_minutes","boost_delta_temp","boost_cool_delta_temp","boost_dual_source","kids_control_enabled","kids_min_temp","kids_max_temp","kids_pin_unlock_min","outdoor_bivalent_temp","indoor_min_temp","dynamic_ac_calibration","dynamic_ac_calib_mode","dynamic_ac_calib_interval_min","night_fan_enabled","night_fan_start_hour","night_fan_end_hour","night_fan_mode","day_fan_mode","ac_stagger_sec","ac_min_run_minutes","ac_min_off_minutes","away_start_hour","away_buffer_delta_t","ac_away_target_temp","away_only_below_bivalent","fire_reminder_enabled","fire_reminder_buffer_temp","fire_reminder_start_hour","fire_reminder_end_hour","fire_reminder_mute_during_solar","fire_reminder_on_dying_fire","window_open_delay_sec","window_close_delay_sec","startup_grace_sec","clear_overrides_on_restart","manual_override_min_temp","manual_override_max_temp","auto_summer_cooling","cooling_outdoor_start_temp","a2w_cooling_enabled","a2w_cool_min_flow_temp","a2w_dew_point_margin"],
          smart: ["optimal_start_enabled","optimal_start_max_lead_min","optimal_stop_enabled","optimal_stop_max_lead_min","passive_solar_gain_guard","forecast_solar_wait_enabled","forecast_solar_wait_watts","forecast_solar_wait_delta","forecast_preheat_enabled","forecast_preheat_cold_temp","forecast_preheat_delta","weather_comp_enabled","wc_outdoor_high","wc_flow_low","wc_outdoor_low","wc_flow_high","wc_room_feedback_gain"],
          database: ["analytics_retention_days"],
        }[cat] || [];
        catKeys.forEach((k) => { if (k in defs) this._configDraft[k] = defs[k]; });
        this._markConfigDirty();
        this._showToast(this.t("settings_v2.reset_cat_done"));
        this._render();
      })
    );

    r.querySelectorAll("[data-room-pres-en]").forEach((chk) =>
      chk.addEventListener("change", (e) => {
        const idx = parseInt(chk.dataset.roomPresEn, 10);
        if (this._schedule?.rooms?.[idx]) {
          this._schedule.rooms[idx].presence_enabled = e.target.checked;
          this._markDirty();
          this._render();
        }
      })
    );
    r.querySelectorAll("[data-room-pres-sensor]").forEach((sel) =>
      sel.addEventListener("change", (e) => {
        const idx = parseInt(sel.dataset.roomPresSensor, 10);
        if (this._schedule?.rooms?.[idx]) {
          this._schedule.rooms[idx].presence_sensor = e.target.value;
          this._markDirty();
        }
      })
    );
    r.querySelectorAll("[data-room-pres-delay]").forEach((inp) =>
      inp.addEventListener("change", (e) => {
        const idx = parseInt(inp.dataset.roomPresDelay, 10);
        if (this._schedule?.rooms?.[idx]) {
          this._schedule.rooms[idx].presence_away_delay_min = parseInt(e.target.value, 10) || 45;
          this._markDirty();
        }
      })
    );
    r.querySelectorAll("[data-room-frost-en]").forEach((chk) =>
      chk.addEventListener("change", (e) => {
        const idx = parseInt(chk.dataset.roomFrostEn, 10);
        if (this._schedule?.rooms?.[idx]) {
          this._schedule.rooms[idx].frost_enabled = e.target.checked;
          this._markDirty();
          this._render();
        }
      })
    );
    r.querySelectorAll("[data-room-frost-temp]").forEach((inp) =>
      inp.addEventListener("change", (e) => {
        const idx = parseInt(inp.dataset.roomFrostTemp, 10);
        if (this._schedule?.rooms?.[idx]) {
          const raw = String(e.target.value || "").trim();
          if (!raw) {
            this._schedule.rooms[idx].frost_temp = null;
          } else {
            const v = parseFloat(raw);
            if (!Number.isNaN(v)) this._schedule.rooms[idx].frost_temp = Math.max(3, Math.min(20, v));
          }
          this._markDirty();
        }
      })
    );
    r.querySelectorAll("[data-room-pres-delta]").forEach((inp) =>
      inp.addEventListener("change", (e) => {
        const idx = parseInt(inp.dataset.roomPresDelta, 10);
        if (this._schedule?.rooms?.[idx]) {
          this._schedule.rooms[idx].presence_setback_delta = parseFloat(e.target.value) || 1.5;
          this._markDirty();
        }
      })
    );
    on("#btn-reset-source-faults", "click", () => this._runAction("reset_source_faults"));
    r.querySelectorAll("[data-circ-ctrl-type]").forEach((sel) =>
      sel.addEventListener("change", (e) => {
        const idx = parseInt(sel.dataset.circCtrlType, 10);
        if (this._schedule?.heating_circuits?.[idx]) {
          this._schedule.heating_circuits[idx].control_type = e.target.value;
          this._markDirty();
          this._render();
        }
      })
    );
    r.querySelectorAll("[data-circ-valve-delay]").forEach((inp) =>
      inp.addEventListener("change", (e) => {
        const idx = parseInt(inp.dataset.circValveDelay, 10);
        if (this._schedule?.heating_circuits?.[idx]) {
          this._schedule.heating_circuits[idx].valve_open_delay_sec = Math.max(0, Math.min(300, parseInt(e.target.value, 10) || 0));
          this._markDirty();
        }
      })
    );
    r.querySelectorAll("[data-circ-bypass]").forEach((chk) =>
      chk.addEventListener("change", (e) => {
        const idx = parseInt(chk.dataset.circBypass, 10);
        if (this._schedule?.heating_circuits?.[idx]) {
          this._schedule.heating_circuits[idx].is_bypass_circuit = e.target.checked;
          this._markDirty();
        }
      })
    );
    r.querySelectorAll("[data-circ-flow]").forEach((sel) =>
      sel.addEventListener("change", (e) => {
        const idx = parseInt(sel.dataset.circFlow, 10);
        if (this._schedule?.heating_circuits?.[idx]) {
          this._schedule.heating_circuits[idx].flow_temp_sensor = e.target.value;
          this._markDirty();
        }
      })
    );
    r.querySelectorAll("[data-dev-iso-valve]").forEach((sel) =>
      sel.addEventListener("change", (e) => {
        const eid = sel.dataset.devIsoValve;
        if (this._schedule?.devices?.[eid]) {
          this._schedule.devices[eid].isolation_valve = e.target.value;
          if (e.target.value && this._schedule.devices[eid].isolation_valve_delay_sec === undefined) {
            this._schedule.devices[eid].isolation_valve_delay_sec = 10;
          }
          this._markDirty();
          this._render();
        }
      })
    );
    r.querySelectorAll("[data-dev-iso-delay]").forEach((inp) =>
      inp.addEventListener("change", (e) => {
        const eid = inp.dataset.devIsoDelay;
        if (this._schedule?.devices?.[eid]) {
          this._schedule.devices[eid].isolation_valve_delay_sec = Math.max(0, Math.min(300, parseInt(e.target.value, 10) || 0));
          this._markDirty();
        }
      })
    );
    r.querySelectorAll("[data-dev-emitter-type]").forEach((sel) =>
      sel.addEventListener("change", (e) => {
        const eid = sel.dataset.devEmitterType;
        if (this._schedule?.devices?.[eid]) {
          this._schedule.devices[eid].emitter_type = e.target.value;
          this._markDirty();
        }
      })
    );
    r.querySelectorAll("[data-dev-power-w]").forEach((inp) =>
      inp.addEventListener("change", (e) => {
        const eid = inp.dataset.devPowerW;
        const dev = this._schedule?.devices?.[eid];
        if (dev) {
          const parsed = parseInt(e.target.value, 10);
          if (dev.type === "ac") {
            dev.power_watts = Math.max(0, Math.min(15000, Number.isNaN(parsed) ? 0 : parsed));
          } else {
            dev.power_watts = Math.max(50, Math.min(15000, parsed || 1500));
          }
          this._markDirty();
        }
      })
    );
    r.querySelectorAll("[data-dev-power-stages]").forEach((inp) =>
      inp.addEventListener("change", (e) => {
        const eid = inp.dataset.devPowerStages;
        if (this._schedule?.devices?.[eid]) {
          const vals = String(e.target.value || "")
            .split(/[,;\-\s]+/)
            .map((x) => parseInt(x.trim(), 10))
            .filter((n) => Number.isFinite(n) && n >= 50 && n <= 15000);
          const uniq = [...new Set(vals)].sort((a, b) => a - b);
          this._schedule.devices[eid].power_stages = uniq;
          if (uniq.length) this._schedule.devices[eid].power_watts = uniq[uniq.length - 1];
          this._markDirty();
          this._render();
        }
      })
    );
    r.querySelectorAll("[data-dev-stage-ent]").forEach((sel) =>
      sel.addEventListener("change", (e) => {
        const eid = sel.dataset.devStageEnt;
        if (this._schedule?.devices?.[eid]) {
          this._schedule.devices[eid].power_stage_entity = e.target.value;
          this._markDirty();
        }
      })
    );
    r.querySelectorAll("[data-dev-power-sensor]").forEach((sel) =>
      sel.addEventListener("change", (e) => {
        const eid = sel.dataset.devPowerSensor;
        if (this._schedule?.devices?.[eid]) {
          this._schedule.devices[eid].power_sensor = e.target.value;
          this._markDirty();
        }
      })
    );
    r.querySelectorAll("[data-dev-frost-only]").forEach((cb) =>
      cb.addEventListener("change", (e) => {
        const eid = cb.dataset.devFrostOnly;
        if (this._schedule?.devices?.[eid]) {
          this._schedule.devices[eid].frost_only = e.target.checked;
          this._markDirty();
        }
      })
    );
    r.querySelectorAll("[data-dev-frost-behavior]").forEach((sel) =>
      sel.addEventListener("change", (e) => {
        const eid = sel.dataset.devFrostBehavior;
        if (this._schedule?.devices?.[eid]) {
          this._schedule.devices[eid].frost_behavior = e.target.value;
          this._markDirty();
        }
      })
    );
    r.querySelectorAll("[data-drawer-aux-toggle]").forEach((btn) =>
      btn.addEventListener("click", () => {
        const eid = btn.dataset.drawerAuxToggle;
        const isOn = btn.dataset.drawerAuxOn === "1";
        this._runAction("set_device_override", { entity_id: eid, hvac_mode: isOn ? "off" : "heat" });
      })
    );
    r.querySelectorAll("[data-drawer-aux-stage]").forEach((btn) =>
      btn.addEventListener("click", () => {
        const eid = btn.dataset.drawerAuxStage;
        const w = parseInt(btn.dataset.drawerAuxW, 10);
        if (!eid || !Number.isFinite(w)) return;
        this._runAction("set_device_override", { entity_id: eid, hvac_mode: "heat", stage_watts: w });
      })
    );
    r.querySelectorAll("[data-drawer-aux-clr]").forEach((btn) =>
      btn.addEventListener("click", () => {
        this._runAction("clear_manual_override", { entity_id: btn.dataset.drawerAuxClr });
      })
    );
    on("#btn-drawer-open-devices", "click", () => {
      this._scadaDrawer = null;
      this._tab = "devices";
      this._render();
    });
    on("#btn-add-pgas", "click", () => {
      if (!this._schedule) return;
      if (!Array.isArray(this._schedule.passive_gas_convectors)) this._schedule.passive_gas_convectors = [];
      const n = this._schedule.passive_gas_convectors.length + 1;
      const firstRoomId = this._schedule.rooms?.[0]?.id || "";
      this._schedule.passive_gas_convectors.push({
        id: `pgas_${Date.now()}_${n}`,
        name: `${this.t("device_type_gas_convector")} ${n}`,
        emitter_type: "gas_convector",
        room_id: firstRoomId,
        indicator_entity: "",
        heat_threshold_c: Number(this._data?.config?.gas_convector_heat_threshold ?? 38),
        enabled: true,
      });
      this._markDirty();
      this._render();
    });
    r.querySelectorAll("[data-pgas-name]").forEach((inp) =>
      inp.addEventListener("input", (e) => {
        const idx = parseInt(inp.dataset.pgasName, 10);
        if (this._schedule?.passive_gas_convectors?.[idx]) {
          this._schedule.passive_gas_convectors[idx].name = e.target.value;
          this._markDirty();
        }
      })
    );
    r.querySelectorAll("[data-pgas-type]").forEach((sel) =>
      sel.addEventListener("change", (e) => {
        const idx = parseInt(sel.dataset.pgasType, 10);
        const pg = this._schedule?.passive_gas_convectors?.[idx];
        if (pg) {
          pg.emitter_type = e.target.value;
          if (!["radiator", "fancoil", "underfloor", "ceiling"].includes(pg.emitter_type)) {
            pg.follow_pump = false;
          }
          this._markDirty();
          this._render();
        }
      })
    );
    r.querySelectorAll("[data-pgas-room]").forEach((sel) =>
      sel.addEventListener("change", (e) => {
        const idx = parseInt(sel.dataset.pgasRoom, 10);
        if (this._schedule?.passive_gas_convectors?.[idx]) {
          this._schedule.passive_gas_convectors[idx].room_id = e.target.value;
          this._markDirty();
          this._render();
        }
      })
    );
    r.querySelectorAll("[data-pgas-ind]").forEach((sel) =>
      sel.addEventListener("change", (e) => {
        const idx = parseInt(sel.dataset.pgasInd, 10);
        const pg = this._schedule?.passive_gas_convectors?.[idx];
        if (pg) {
          if (e.target.value === "__follow_pump__") {
            pg.indicator_entity = "";
            pg.follow_pump = true;
          } else {
            pg.indicator_entity = e.target.value;
            pg.follow_pump = false;
          }
          this._markDirty();
          this._render();
        }
      })
    );
    r.querySelectorAll("[data-pgas-thr]").forEach((inp) =>
      inp.addEventListener("change", (e) => {
        const idx = parseInt(inp.dataset.pgasThr, 10);
        if (this._schedule?.passive_gas_convectors?.[idx]) {
          this._schedule.passive_gas_convectors[idx].heat_threshold_c = Math.max(25, Math.min(90, parseFloat(e.target.value) || 38));
          this._markDirty();
        }
      })
    );
    r.querySelectorAll("[data-pgas-en]").forEach((cb) =>
      cb.addEventListener("change", (e) => {
        const idx = parseInt(cb.dataset.pgasEn, 10);
        if (this._schedule?.passive_gas_convectors?.[idx]) {
          this._schedule.passive_gas_convectors[idx].enabled = e.target.checked;
          this._markDirty();
          this._render();
        }
      })
    );
    r.querySelectorAll("[data-del-pgas]").forEach((btn) =>
      btn.addEventListener("click", () => {
        const idx = parseInt(btn.dataset.delPgas, 10);
        if (this._schedule?.passive_gas_convectors?.[idx]) {
          this._schedule.passive_gas_convectors.splice(idx, 1);
          this._markDirty();
          this._render();
        }
      })
    );
    on("#btn-close-release", "click", () => { this._showReleaseModal = false; this._render(); });
    on("#btn-close-ai", "click", () => { this._showAiModal = false; this._render(); });
    on("#ai-modal-bg", "click", (e) => { if (e.target.id === "ai-modal-bg") { this._showAiModal = false; this._render(); } });
    on("#btn-ai-refresh", "click", () => this._loadAiStatus());
    on("#btn-ai-open-reviews", "click", () => { this._aiModalView = "reviews"; this._render(); });
    on("#btn-ai-back-overview", "click", () => { this._aiModalView = "overview"; this._render(); });
    on("#btn-ai-tab-pending", "click", () => { this._aiReviewTab = "pending"; this._render(); });
    on("#btn-ai-tab-resolved", "click", () => { this._aiReviewTab = "resolved"; this._render(); });
    on("#chk-ai-link-enabled", "change", (e) => this._runAiAction("set_config", { ai_ml_link_enabled: e.target.checked }));
    on("#sel-ai-provider", "change", (e) => this._runAiAction("set_config", { ai_ml_provider: e.target.value }));
    on("#sel-ai-bridge-mode", "change", (e) => this._runAiAction("set_config", { ai_ml_bridge_mode: e.target.value }));
    on("#btn-ai-save-conn", "click", () => {
      const payload = {
        ai_ml_provider: r.querySelector("#sel-ai-provider")?.value || "none",
        ai_ml_endpoint_url: (r.querySelector("#inp-ai-endpoint")?.value || "").trim(),
        ai_ml_model: (r.querySelector("#inp-ai-model")?.value || "").trim(),
        ai_ml_poll_interval_min: parseInt(r.querySelector("#inp-ai-poll-min")?.value || "60", 10) || 60,
      };
      const rawKey = (r.querySelector("#inp-ai-api-key")?.value || "").trim();
      if (rawKey) payload.ai_ml_api_key = rawKey;
      this._runAiAction("set_config", payload);
    });
    on("#btn-ai-test-conn", "click", () => this._runAiAction("test_connection"));
    on("#btn-ai-sync-now", "click", () => this._runAiAction("sync_now"));
    on("#chk-ai-req-review", "change", (e) => this._runAiAction("set_config", { ai_ml_require_review: e.target.checked }));
    on("#chk-ai-notify-review", "change", (e) => this._runAiAction("set_config", { ai_ml_notify_review: e.target.checked }));
    on("#chk-ml-collector-enabled", "change", (e) => this._runAiAction("set_config", { ml_collector_enabled: e.target.checked }));
    on("#sel-ml-sample-sec", "change", (e) => this._runAiAction("set_config", { ml_sample_interval_sec: parseInt(e.target.value, 10) || 600 }));
    on("#btn-ai-flush", "click", () => this._runAiAction("flush"));
    on("#btn-ai-reset-ml", "click", () => {
      if (!window.confirm(this.t("ai_ml.confirm_reset_ml"))) return;
      this._runAiAction("reset_ml_db");
    });
    r.querySelectorAll("[data-ai-approve]").forEach((btn) =>
      btn.addEventListener("click", () => {
        const rid = btn.dataset.aiApprove;
        const note = r.querySelector(`[data-ai-note="${rid}"]`)?.value || "";
        this._resolveAiReview(rid, "approve", "approved", note);
      })
    );
    r.querySelectorAll("[data-ai-label]").forEach((btn) =>
      btn.addEventListener("click", () => {
        const rid = btn.dataset.aiLabel;
        const reason = btn.dataset.aiReason || "other";
        const note = r.querySelector(`[data-ai-note="${rid}"]`)?.value || "";
        this._resolveAiReview(rid, "label", reason, note);
      })
    );
    on("#btn-export-full-backup-zip", "click", () => this._exportFullBackup("zip"));
    on("#btn-export-full-backup", "click", () => this._exportFullBackup("json"));
    on("#chk-backup-include-analytics", "change", (e) => { this._backupIncludeAnalytics = e.target.checked; });
    on("#btn-db-refresh", "click", () => this._loadAnalyticsStats());
    on("#inp-db-purge-days", "change", (e) => { this._analyticsPurgeDays = Math.max(1, parseInt(e.target.value, 10) || 90); });
    on("#btn-db-purge", "click", () => {
      const days = Math.max(1, parseInt(r.querySelector("#inp-db-purge-days")?.value || this._analyticsPurgeDays, 10) || 90);
      this._analyticsPurgeDays = days;
      if (!window.confirm(this.t("db_maint.confirm_purge", { days }))) return;
      this._runAnalyticsMaint("purge", { older_than_days: days });
    });
    on("#btn-db-vacuum", "click", () => this._runAnalyticsMaint("vacuum"));
    on("#btn-db-check", "click", () => this._runAnalyticsMaint("integrity_check"));
    on("#btn-db-reset", "click", () => {
      if (!window.confirm(this.t("db_maint.confirm_reset"))) return;
      this._runAnalyticsMaint("reset");
    });
    on("#btn-an-refresh", "click", () => this._loadAnalytics(true));
    on("#btn-an-open-db", "click", () => {
      this._tab = "settings";
      this._settingsCat = "database";
      this._render();
      this._loadAnalyticsStats();
    });
    r.querySelectorAll("[data-an-range]").forEach((btn) =>
      btn.addEventListener("click", () => {
        this._analyticsRange = btn.dataset.anRange || "24h";
        this._loadAnalytics(true);
      })
    );
    r.querySelectorAll("[data-an-series]").forEach((btn) =>
      btn.addEventListener("click", () => {
        const k = btn.dataset.anSeries;
        if (!k) return;
        this._analyticsHiddenSeries[k] = !this._analyticsHiddenSeries[k];
        this._render();
      })
    );
    on("#btn-import-full-backup", "click", () => r.querySelector("#inp-import-full-backup")?.click());
    on("#inp-import-full-backup", "change", (e) => {
      this._openFullBackupFile(e.target.files?.[0]);
      e.target.value = "";
    });
    on("#btn-cancel-restore", "click", () => {
      if (this._restoringBackup) return;
      this._showRestoreModal = false;
      this._restoreState = null;
      this._render();
    });
    on("#restore-modal-bg", "click", (e) => {
      if (e.target.id === "restore-modal-bg" && !this._restoringBackup) {
        this._showRestoreModal = false;
        this._restoreState = null;
        this._render();
      }
    });
    on("#btn-apply-restore", "click", () => this._applyFullRestore());
    r.querySelectorAll("[data-restore-opt]").forEach((cb) =>
      cb.addEventListener("change", (e) => {
        if (!this._restoreState) return;
        this._restoreState.options[cb.dataset.restoreOpt] = e.target.checked;
        this._render();
      })
    );
    r.querySelectorAll("[data-restore-dev-map]").forEach((sel) =>
      sel.addEventListener("change", (e) => {
        if (!this._restoreState) return;
        this._restoreState.deviceMapping[sel.dataset.restoreDevMap] = e.target.value;
      })
    );
    r.querySelectorAll("[data-restore-ent-map]").forEach((sel) =>
      sel.addEventListener("change", (e) => {
        if (!this._restoreState) return;
        this._restoreState.entityMapping[sel.dataset.restoreEntMap] = e.target.value;
      })
    );
    on("#release-modal-bg", "click", (e) => {
      if (e.target.id === "release-modal-bg") { this._showReleaseModal = false; this._render(); }
    });

    on("#btn-toggle-auto", "click", () => {
      if (status.automation_enabled) {
        this._pauseRestoreLegacy = Boolean(this._data?.config?.restore_legacy_on_pause ?? true);
        this._showPauseModal = true;
        this._render();
      } else {
        this._runAction("toggle_automation");
      }
    });
    on("#sel-top-control-mode", "change", (e) => {
      this._runAction("set_control_mode", { control_mode: e.target.value });
    });
    on("#btn-boost", "click", () => {
      this._runAction(status.boost_active ? "cancel_boost" : "start_boost");
    });
    on("#btn-toggle-away", "click", () => this._runAction("toggle_auto_away"));
    on("#btn-clear-away", "click", () => this._runAction("clear_away_today"));
    on("#btn-clear-all-ov", "click", () => this._runAction("clear_manual_override"));
    on("#btn-clear-log", "click", () => this._runAction("clear_decision_log"));
    on("#btn-reset-dyn-calib", "click", () => this._runAction("reset_dynamic_calibration"));
    on("#btn-reset-eco-learn", "click", () => this._runAction("reset_pump_eco_learning"));
    on("#btn-live-eco-reset", "click", () => this._runAction("reset_pump_eco_learning"));
    on("#btn-live-eco-toggle", "click", (e) => {
      const isOn = e.currentTarget.dataset.ecoEn === "1";
      this._runAction("set_pump_eco", { enabled: !isOn });
    });
    on("#btn-header-beta-badge", "click", () => {
      this._tab = "help";
      this._render();
      window.setTimeout(() => {
        this.shadowRoot?.getElementById("beta-dc-inverter-card")?.scrollIntoView({ behavior: "smooth", block: "start" });
      }, 60);
    });
    on("#btn-help-toggle-dry", "click", () => this._runAction("toggle_dry_run"));
    on("#btn-save-beta-cfg", "click", () => this._saveConfig());
    on("#btn-capture-dc-beta-bl", "click", () => this._runAction("set_dc_inverter_beta_baseline"));
    on("#btn-reset-dc-beta", "click", () => this._runAction("reset_dc_inverter_beta"));
    r.querySelectorAll("[data-doc-download-gh]").forEach((btn) =>
      btn.addEventListener("click", () => this._downloadDocFromGithub(btn.dataset.docDownloadGh))
    );
    on("#btn-live-dry-off", "click", () => this._runAction("toggle_dry_run"));
    on("#btn-refresh", "click", () => this._loadState(!this._dirty, false));
    on("#btn-save", "click", () => this._saveSchedule());
    on("#btn-discard", "click", () => this._loadState(true, true));
    on("#btn-save-config", "click", () => this._saveConfig());
    on("#btn-discard-config", "click", () => {
      this._configDraft = JSON.parse(JSON.stringify(this._data?.config || {}));
      this._configDirty = false;
      this._render();
    });
    on("#btn-export-schedule", "click", () => this._exportSchedule());
    on("#btn-import-schedule", "click", () => r.querySelector("#inp-import-schedule")?.click());
    on("#inp-import-schedule", "change", (e) => {
      this._importScheduleFile(e.target.files?.[0]);
      e.target.value = "";
    });

    // Pause Modal bindings
    on("#chk-modal-restore-legacy", "change", (e) => { this._pauseRestoreLegacy = e.target.checked; });
    on("#btn-modal-restore", "click", () =>
      this._runAction("pause_with_mode", { pause_mode: "restore_snapshot", restore_legacy: this._pauseRestoreLegacy })
    );
    on("#btn-modal-pause-only", "click", () =>
      this._runAction("pause_with_mode", { pause_mode: "pause_only", restore_legacy: this._pauseRestoreLegacy })
    );
    on("#btn-modal-all-off", "click", () =>
      this._runAction("pause_with_mode", { pause_mode: "all_off", restore_legacy: this._pauseRestoreLegacy })
    );
    on("#btn-modal-cancel", "click", () => { this._showPauseModal = false; this._render(); });

    r.querySelectorAll("[data-clear-ov]").forEach((b) =>
      b.addEventListener("click", () => this._runAction("clear_manual_override", { entity_id: b.dataset.clearOv }))
    );
    r.querySelectorAll("[data-room-boost]").forEach((b) =>
      b.addEventListener("click", () => {
        const rid = b.dataset.roomBoost;
        const isOn = b.dataset.roomBoostOn === "1";
        this._runAction(isOn ? "cancel_room_boost" : "start_room_boost", { room_id: rid });
      })
    );
    r.querySelectorAll("[data-clear-room-ov]").forEach((b) =>
      b.addEventListener("click", () => this._runAction("clear_room_override", { room_id: b.dataset.clearRoomOv }))
    );

    r.querySelectorAll(".tab").forEach((b) =>
      b.addEventListener("click", () => {
        this._tab = b.dataset.tab;
        this._render();
        if (this._tab === "analytics") this._loadAnalytics(true);
        if (this._tab === "settings" && this._settingsCat === "database") this._loadAnalyticsStats();
      })
    );
    r.querySelectorAll("[data-sel-dev]").forEach((b) =>
      b.addEventListener("click", () => {
        this._selectedDevice = b.dataset.selDev;
        this._selectedHours.clear();
        this._lastClickedHour = null;
        this._qState.temp = "";
        this._tplQState.temp = "";
        this._render();
      })
    );
    r.querySelectorAll("[data-sel-week]").forEach((b) =>
      b.addEventListener("click", () => { this._selectedWeek = b.dataset.selWeek; this._render(); })
    );
    r.querySelectorAll("[data-sel-day]").forEach((b) =>
      b.addEventListener("click", () => { this._selectedDay = b.dataset.selDay; this._render(); })
    );
    r.querySelectorAll("[data-sel-tpl]").forEach((b) =>
      b.addEventListener("click", () => {
        this._selectedTemplate = b.dataset.selTpl;
        this._tplQState.temp = "";
        this._render();
      })
    );

    // Learning tab bindings
    on("#lr-mode", "change", (e) => { this._learnDraft.mode = e.target.value; this._render(); });
    on("#lr-duration", "change", (e) => { this._learnDraft.durationDays = parseInt(e.target.value, 10) || 7; });
    on("#lr-season", "change", (e) => { this._learnDraft.season = e.target.value; });
    on("#lr-tpl-name", "input", (e) => { this._learnDraft.templateName = e.target.value; });
    on("#lr-merge-only", "change", (e) => { this._learnDraft.mergeOnly = e.target.checked; });
    on("#btn-lr-start", "click", () => this._runAction("learning_start", {
      learning_mode: this._learnDraft.mode,
      duration_days: this._learnDraft.mode === "template" ? 1 : this._learnDraft.durationDays,
      target_season: this._learnDraft.season,
      template_name: this._learnDraft.templateName,
    }));
    on("#btn-lr-stop", "click", () => this._runAction("learning_stop"));
    on("#btn-lr-discard", "click", () => this._runAction("learning_discard"));
    on("#btn-lr-apply", "click", () => {
      if (!window.confirm(this.t("learning.apply_confirm"))) return;
      this._runAction("learning_apply", {
        target_season: this._learnDraft.season,
        template_name: this._learnDraft.templateName,
        merge_only_sampled: this._learnDraft.mergeOnly,
      });
    });
    r.querySelectorAll("[data-lr-week]").forEach((b) =>
      b.addEventListener("click", () => { this._learnPreviewWeek = b.dataset.lrWeek; this._render(); })
    );
    r.querySelectorAll("[data-lr-day]").forEach((b) =>
      b.addEventListener("click", () => { this._learnPreviewDay = b.dataset.lrDay; this._render(); })
    );

    // Settings tab bindings (no destructive full _render on text/number edits!)
    if (this._configDraft && (this._tab === "settings" || this._tab === "help" || this._scadaDrawer)) {
      r.querySelectorAll("[data-cfg-bool]").forEach((chk) =>
        chk.addEventListener("change", (e) => {
          this._configDraft[chk.dataset.cfgBool] = e.target.checked;
          this._markConfigDirty();
          if (chk.dataset.cfgStructural === "1") this._render();
        })
      );
      r.querySelectorAll("[data-cfg-str]").forEach((sel) =>
        sel.addEventListener("change", (e) => {
          this._configDraft[sel.dataset.cfgStr] = e.target.value || null;
          this._markConfigDirty();
          if (sel.dataset.cfgStructural === "1") this._render();
        })
      );
      r.querySelectorAll("[data-cfg-num-sel]").forEach((sel) =>
        sel.addEventListener("change", (e) => {
          const v = parseInt(e.target.value, 10);
          if (!Number.isNaN(v)) {
            this._configDraft[sel.dataset.cfgNumSel] = v;
            this._markConfigDirty();
          }
        })
      );
      r.querySelectorAll("[data-cfg-text]").forEach((inp) =>
        inp.addEventListener("input", (e) => {
          this._configDraft[inp.dataset.cfgText] = e.target.value.trim() || null;
          this._markConfigDirty();
        })
      );
      r.querySelectorAll("[data-cfg-num]").forEach((inp) =>
        inp.addEventListener("input", (e) => {
          const val = parseFloat(e.target.value);
          if (!Number.isNaN(val)) {
            this._configDraft[inp.dataset.cfgNum] = val;
            this._markConfigDirty();
          }
        })
      );
      r.querySelectorAll("[data-cfg-list]").forEach((chk) =>
        chk.addEventListener("change", () => {
          const key = chk.dataset.cfgList;
          const values = [...r.querySelectorAll(`[data-cfg-list="${key}"]:checked`)].map((el) => el.value);
          this._configDraft[key] = values;
          this._markConfigDirty();
        })
      );
    }

    if (!this._schedule) return;

    // Schedule tab bindings (transient controls stored in _qState; inputs never clobbered!)
    on("#sel-cycle-weeks", "change", (e) => {
      this._schedule.cycle_weeks = parseInt(e.target.value, 10);
      this._markDirty(); this._render();
    });
    on("#sel-season-profile", "change", (e) => {
      this._selectScheduleSeason(e.target.value);
    });
    on("#inp-cycle-start", "change", (e) => {
      this._schedule.cycle_start_monday = e.target.value;
      this._markDirty();
    });
    on("#chk-dev-enabled", "change", (e) => {
      this._schedule.devices[this._selectedDevice].enabled = e.target.checked;
      this._markDirty(); this._render();
    });

    r.querySelectorAll("[data-sched-subtab]").forEach((b) =>
      b.addEventListener("click", () => {
        this._schedSubTab = b.dataset.schedSubtab || "master";
        this._selectedHours.clear();
        this._lastClickedHour = null;
        this._qState.temp = "";
        this._render();
      })
    );
    on("#btn-jump-master", "click", () => {
      this._schedSubTab = "master";
      this._selectedHours.clear();
      this._lastClickedHour = null;
      this._render();
    });
    on("#chk-dev-use-custom", "change", (e) => {
      const d = this._schedule?.devices?.[this._selectedDevice];
      if (!d) return;
      d.use_custom_schedule = e.target.checked;
      this._selectedHours.clear();
      this._lastClickedHour = null;
      this._markDirty();
      this._render();
    });
    on("#q-from", "change", (e) => { this._qState.from = parseInt(e.target.value, 10); });
    on("#q-to", "change", (e) => { this._qState.to = parseInt(e.target.value, 10); });
    on("#q-on", "change", (e) => { this._qState.on = e.target.value; });
    on("#q-temp", "input", (e) => { this._qState.temp = e.target.value; });
    on("#sel-copy-target-dev", "change", (e) => { this._copyTargetDev = e.target.value; });
    on("#sel-copy-master-target", "change", (e) => { this._copyMasterTarget = e.target.value; });

    r.querySelectorAll("[data-select-hour]").forEach((hdr) =>
      hdr.addEventListener("click", (e) => {
        if (e.target.closest("button") || e.target.closest("input")) return;
        if (this._schedSubTab === "devices" && !this._schedule?.devices?.[this._selectedDevice]?.use_custom_schedule) return;
        const h = parseInt(hdr.dataset.selectHour, 10);
        if (Number.isNaN(h)) return;
        if (e.shiftKey && this._lastClickedHour !== null) {
          const lo = Math.min(this._lastClickedHour, h);
          const hi = Math.max(this._lastClickedHour, h);
          for (let i = lo; i <= hi; i++) this._selectedHours.add(i);
        } else {
          if (this._selectedHours.has(h)) this._selectedHours.delete(h);
          else this._selectedHours.add(h);
        }
        this._lastClickedHour = h;
        this._render();
      })
    );
    on("#btn-sel-all-hours", "click", () => {
      for (let h = 0; h < 24; h++) this._selectedHours.add(h);
      this._render();
    });
    on("#btn-sel-clr-hours", "click", () => {
      this._selectedHours.clear();
      this._lastClickedHour = null;
      this._render();
    });
    on("#btn-sel-inv-hours", "click", () => {
      for (let h = 0; h < 24; h++) {
        if (this._selectedHours.has(h)) this._selectedHours.delete(h);
        else this._selectedHours.add(h);
      }
      this._render();
    });

    r.querySelectorAll("[data-toggle-hour]").forEach((b) =>
      b.addEventListener("click", (e) => {
        e.stopPropagation();
        const weeks = this._activeScheduleWeeksRef();
        if (!weeks) return;
        const h = parseInt(b.dataset.toggleHour, 10);
        const cell = weeks[this._selectedWeek][this._selectedDay][h];
        cell.on = !cell.on;
        this._markDirty(); this._render();
      })
    );
    r.querySelectorAll("[data-temp-hour]").forEach((inp) =>
      inp.addEventListener("input", (e) => {
        const weeks = this._activeScheduleWeeksRef();
        if (!weeks) return;
        const h = parseInt(inp.dataset.tempHour, 10);
        const val = parseFloat(e.target.value);
        if (!Number.isNaN(val)) {
          weeks[this._selectedWeek][this._selectedDay][h].temp = val;
          this._markDirty();
        }
      })
    );

    on("#btn-quick-fill", "click", () => {
      const weeks = this._activeScheduleWeeksRef();
      if (!weeks) return;
      const isOn = r.querySelector("#q-on").value === "1";
      const temp = parseFloat(r.querySelector("#q-temp").value);
      const hrs = weeks[this._selectedWeek][this._selectedDay];
      if (this._selectedHours.size > 0) {
        this._selectedHours.forEach((h) => {
          hrs[h].on = isOn;
          if (!Number.isNaN(temp)) hrs[h].temp = temp;
        });
      } else {
        const from = parseInt(r.querySelector("#q-from").value, 10);
        const to = parseInt(r.querySelector("#q-to").value, 10);
        for (let h = Math.min(from, to); h <= Math.max(from, to); h++) {
          hrs[h].on = isOn;
          if (!Number.isNaN(temp)) hrs[h].temp = temp;
        }
      }
      this._markDirty(); this._render();
    });

    on("#btn-copy-weekdays", "click", () => {
      const weeks = this._activeScheduleWeeksRef();
      if (!weeks) return;
      const wk = weeks[this._selectedWeek];
      const src = wk[this._selectedDay];
      ["mon", "tue", "wed", "thu", "fri"].forEach((d) => { wk[d] = JSON.parse(JSON.stringify(src)); });
      this._markDirty(); this._showToast(this.t("toasts.copied_weekdays"));
    });

    on("#btn-copy-alldays", "click", () => {
      const weeks = this._activeScheduleWeeksRef();
      if (!weeks) return;
      const wk = weeks[this._selectedWeek];
      const src = wk[this._selectedDay];
      DAY_KEYS.forEach((d) => { wk[d] = JSON.parse(JSON.stringify(src)); });
      this._markDirty(); this._showToast(this.t("toasts.copied_alldays"));
    });

    on("#btn-copy-allweeks", "click", () => {
      const weeks = this._activeScheduleWeeksRef();
      if (!weeks) return;
      const src = weeks[this._selectedWeek];
      for (let w = 1; w <= 4; w++) weeks[String(w)] = JSON.parse(JSON.stringify(src));
      this._markDirty(); this._showToast(this.t("toasts.copied_allweeks"));
    });

    on("#btn-copy-master-to-dev", "click", () => {
      const target = r.querySelector("#sel-copy-master-target")?.value || "__all__";
      const mw = this._ensureMasterWeeks(this._schedule);
      if (!mw) return;
      if (target === "__all__") {
        Object.values(this._schedule.devices || {}).forEach((d) => {
          d.weeks = JSON.parse(JSON.stringify(mw));
        });
        this._markDirty();
        this._showToast(this.t("toasts.copied_master_all"));
      } else if (this._schedule.devices?.[target]) {
        this._schedule.devices[target].weeks = JSON.parse(JSON.stringify(mw));
        this._schedule.devices[target].use_custom_schedule = true;
        this._markDirty();
        this._showToast(this.t("toasts.copied_device"));
      }
      this._render();
    });

    on("#btn-copy-from-master", "click", () => {
      const mw = this._ensureMasterWeeks(this._schedule);
      const d = this._schedule?.devices?.[this._selectedDevice];
      if (!mw || !d) return;
      d.weeks = JSON.parse(JSON.stringify(mw));
      d.use_custom_schedule = true;
      this._markDirty();
      this._showToast(this.t("toasts.copied_from_master"));
      this._render();
    });

    on("#btn-copy-dev", "click", () => {
      const target = r.querySelector("#sel-copy-target-dev")?.value;
      if (!target) return;
      const srcWeeks = this._schedule.devices[this._selectedDevice].weeks;
      if (target === "__master__") {
        this._schedule.master_weeks = JSON.parse(JSON.stringify(srcWeeks));
        this._markDirty();
        this._showToast(this.t("toasts.copied_to_master"));
      } else if (this._schedule.devices?.[target]) {
        this._schedule.devices[target].weeks = JSON.parse(JSON.stringify(srcWeeks));
        this._schedule.devices[target].use_custom_schedule = true;
        this._markDirty();
        this._showToast(this.t("toasts.copied_device"));
      }
      this._render();
    });

    // Special days bindings (persist draft state on every edit!)
    on("#sp-name", "input", (e) => { this._spDraft.name = e.target.value; });
    on("#sp-start", "change", (e) => { this._spDraft.start = e.target.value; });
    on("#sp-end", "change", (e) => { this._spDraft.end = e.target.value; });
    on("#sp-type", "change", (e) => { this._spDraft.type = e.target.value; });
    on("#sp-repeat", "change", (e) => { this._spDraft.repeat = e.target.checked; });
    on("#sp-week", "change", (e) => { this._spDraft.week = parseInt(e.target.value, 10) || 1; });
    on("#sp-day", "change", (e) => { this._spDraft.day = e.target.value; });
    on("#sp-vac-temp", "input", (e) => { this._spDraft.vacTemp = e.target.value; });
    on("#sp-ret-hour", "input", (e) => { this._spDraft.retHour = e.target.value; });
    on("#sp-tpl", "change", (e) => { this._spDraft.tpl = e.target.value; });

    on("#btn-add-hu-holidays", "click", () => this._runAction("add_hu_holidays"));
    on("#btn-add-special", "click", () => {
      const name = this._spDraft.name.trim() || this.t("special.default_name");
      const start = this._spDraft.start;
      const end = this._spDraft.end || start;
      if (!start) return;
      const retRaw = String(this._spDraft.retHour ?? "").trim();
      this._schedule.special_days.push({
        id: "sp_" + Date.now(),
        name,
        start_date: start,
        end_date: end,
        repeat_yearly: Boolean(this._spDraft.repeat),
        type: this._spDraft.type,
        cycle_week: parseInt(this._spDraft.week, 10) || 1,
        cycle_day: this._spDraft.day || "sun",
        vacation_temp: Math.max(16, parseFloat(this._spDraft.vacTemp) || 16.5),
        return_hour: retRaw === "" ? null : parseInt(retRaw, 10),
        template_id: this._spDraft.tpl || "",
      });
      this._spDraft.name = "";
      this._markDirty(); this._render();
    });

    r.querySelectorAll("[data-del-special]").forEach((b) =>
      b.addEventListener("click", () => {
        this._schedule.special_days.splice(parseInt(b.dataset.delSpecial, 10), 1);
        this._markDirty(); this._render();
      })
    );

    // Templates bindings
    on("#inp-new-tpl-name", "input", (e) => { this._newTplName = e.target.value; });
    on("#tpl-q-from", "change", (e) => { this._tplQState.from = parseInt(e.target.value, 10); });
    on("#tpl-q-to", "change", (e) => { this._tplQState.to = parseInt(e.target.value, 10); });
    on("#tpl-q-on", "change", (e) => { this._tplQState.on = e.target.value; });
    on("#tpl-q-temp", "input", (e) => { this._tplQState.temp = e.target.value; });

    on("#btn-create-tpl", "click", () => {
      const name = this._newTplName.trim();
      if (!name) return;
      const tid = "tpl_" + Date.now();
      const devs = {};
      Object.entries(this._schedule.devices).forEach(([eid, d]) => {
        const defT = d.type === "ac" ? 19.5 : 22.0;
        devs[eid] = Array.from({ length: 24 }, () => ({ on: true, temp: defT }));
      });
      this._schedule.templates[tid] = { name, devices: devs };
      this._selectedTemplate = tid;
      this._newTplName = "";
      this._markDirty(); this._render();
    });

    on("#btn-template-quick-fill", "click", () => {
      const from = parseInt(r.querySelector("#tpl-q-from").value, 10);
      const to = parseInt(r.querySelector("#tpl-q-to").value, 10);
      const isOn = r.querySelector("#tpl-q-on").value === "1";
      const temp = parseFloat(r.querySelector("#tpl-q-temp").value);
      const hours = this._schedule.templates[this._selectedTemplate]
        .devices[this._selectedDevice];
      for (let h = Math.min(from, to); h <= Math.max(from, to); h++) {
        hours[h].on = isOn;
        if (!Number.isNaN(temp)) hours[h].temp = temp;
      }
      this._markDirty(); this._render();
    });

    on("#btn-del-tpl", "click", () => {
      if (!this._selectedTemplate) return;
      delete this._schedule.templates[this._selectedTemplate];
      this._selectedTemplate = Object.keys(this._schedule.templates)[0] || null;
      this._markDirty(); this._render();
    });

    r.querySelectorAll("[data-tpl-toggle]").forEach((b) =>
      b.addEventListener("click", () => {
        const h = parseInt(b.dataset.tplToggle, 10);
        const cell = this._schedule.templates[this._selectedTemplate].devices[this._selectedDevice][h];
        cell.on = !cell.on;
        this._markDirty(); this._render();
      })
    );
    r.querySelectorAll("[data-tpl-temp]").forEach((inp) =>
      inp.addEventListener("input", (e) => {
        const h = parseInt(inp.dataset.tplTemp, 10);
        const val = parseFloat(e.target.value);
        if (!Number.isNaN(val)) {
          this._schedule.templates[this._selectedTemplate].devices[this._selectedDevice][h].temp = val;
          this._markDirty();
        }
      })
    );

    // Devices bindings (no full _render on typing/checkbox changes!)
    r.querySelectorAll("[data-dev-en]").forEach((chk) =>
      chk.addEventListener("change", (e) => {
        this._schedule.devices[chk.dataset.devEn].enabled = e.target.checked;
        this._markDirty();
      })
    );
    r.querySelectorAll("[data-dev-prio]").forEach((inp) =>
      inp.addEventListener("input", (e) => {
        const v = parseInt(e.target.value, 10);
        if (!Number.isNaN(v)) {
          this._schedule.devices[inp.dataset.devPrio].priority = v;
          this._markDirty();
        }
      })
    );
    r.querySelectorAll("[data-dev-offset]").forEach((inp) =>
      inp.addEventListener("input", (e) => {
        const val = parseFloat(e.target.value);
        if (!Number.isNaN(val)) {
          this._schedule.devices[inp.dataset.devOffset].temp_offset = Math.max(-5, Math.min(5, val));
          this._markDirty();
        }
      })
    );
    r.querySelectorAll("[data-dev-pump-trig]").forEach((chk) =>
      chk.addEventListener("change", (e) => {
        this._schedule.devices[chk.dataset.devPumpTrig].can_trigger_pump = e.target.checked;
        this._markDirty();
      })
    );
    r.querySelectorAll("[data-dev-cool]").forEach((chk) =>
      chk.addEventListener("change", (e) => {
        this._schedule.devices[chk.dataset.devCool].can_cool = e.target.checked;
        this._markDirty();
      })
    );
    r.querySelectorAll("[data-dev-hyst-on]").forEach((inp) =>
      inp.addEventListener("input", (e) => {
        const val = parseFloat(e.target.value);
        if (!Number.isNaN(val)) {
          this._schedule.devices[inp.dataset.devHystOn].hysteresis_on = Math.max(0, Math.min(3, Math.round(val * 10) / 10));
          this._markDirty();
        }
      })
    );
    r.querySelectorAll("[data-dev-hyst-off]").forEach((inp) =>
      inp.addEventListener("input", (e) => {
        const val = parseFloat(e.target.value);
        if (!Number.isNaN(val)) {
          this._schedule.devices[inp.dataset.devHystOff].hysteresis_off = Math.max(0, Math.min(3, Math.round(val * 10) / 10));
          this._markDirty();
        }
      })
    );
    r.querySelectorAll("[data-dev-room]").forEach((sel) =>
      sel.addEventListener("change", (e) => {
        this._schedule.devices[sel.dataset.devRoom].room_temp_sensor = e.target.value;
        this._markDirty();
        this._render();
      })
    );
    r.querySelectorAll("[data-dev-win]").forEach((sel) =>
      sel.addEventListener("change", () => {
        const deviceId = sel.dataset.devWin;
        const sensors = [...r.querySelectorAll("[data-dev-win]:checked")]
          .filter((checkbox) => checkbox.dataset.devWin === deviceId)
          .map((checkbox) => checkbox.value);
        this._schedule.devices[deviceId].window_sensors = sensors;
        delete this._schedule.devices[deviceId].window_sensor;
        this._markDirty();
      })
    );

    // Rooms / Zones bindings
    on("#btn-add-room", "click", () => {
      if (!Array.isArray(this._schedule.rooms)) this._schedule.rooms = [];
      const n = this._schedule.rooms.length + 1;
      this._schedule.rooms.push({
        id: "room_" + Date.now(),
        name: `Room ${n}`,
        room_temp_sensor: "",
        room_humidity_sensor: "",
        frost_enabled: true,
        frost_temp: null,
        wall_display_only: false,
        mirror_mode: "follow_active",
        hybrid_mirror_thermostats: [],
        devices: [],
        wall_thermostats: [],
      });
      this._markDirty(); this._render();
    });
    r.querySelectorAll("[data-room-name]").forEach((inp) =>
      inp.addEventListener("input", (e) => {
        const idx = parseInt(inp.dataset.roomName, 10);
        this._schedule.rooms[idx].name = e.target.value.trim() || `Room ${idx + 1}`;
        this._markDirty();
      })
    );
    r.querySelectorAll("[data-room-sensor]").forEach((sel) =>
      sel.addEventListener("change", (e) => {
        const idx = parseInt(sel.dataset.roomSensor, 10);
        this._schedule.rooms[idx].room_temp_sensor = e.target.value;
        this._markDirty();
        this._render();
      })
    );
    r.querySelectorAll("[data-room-hum]").forEach((sel) =>
      sel.addEventListener("change", (e) => {
        const idx = parseInt(sel.dataset.roomHum, 10);
        this._schedule.rooms[idx].room_humidity_sensor = e.target.value;
        this._markDirty();
      })
    );
    r.querySelectorAll("[data-room-dev]").forEach((chk) =>
      chk.addEventListener("change", () => {
        const idx = parseInt(chk.dataset.roomDev, 10);
        const devs = [...r.querySelectorAll(`[data-room-dev="${idx}"]:checked`)].map((el) => el.value);
        this._schedule.rooms[idx].devices = devs;
        this._markDirty();
        this._render();
      })
    );
    // Simple / Advanced UI view toggle & collapsible card state persistence
    r.querySelectorAll("[data-ui-mode]").forEach((btn) =>
      btn.addEventListener("click", () => this._setUiMode(btn.dataset.uiMode))
    );
    on("#btn-cards-expand-all", "click", () => this._setAllVisibleCards(true));
    on("#btn-cards-collapse-all", "click", () => this._setAllVisibleCards(false));
    r.querySelectorAll("details.card-details[data-card-id]").forEach((det) =>
      det.addEventListener("toggle", () => {
        const cid = det.dataset.cardId;
        this._cardStates[cid] = Boolean(det.open);
        this._persistCardStates();
      })
    );
    r.querySelectorAll(".summary-actions button").forEach((btn) =>
      btn.addEventListener("click", (e) => e.stopPropagation())
    );

    // Hybrid vs Per-Device room mirror mode bindings
    r.querySelectorAll("[data-room-mirror-mode]").forEach((sel) =>
      sel.addEventListener("change", (e) => {
        const idx = parseInt(sel.dataset.roomMirrorMode, 10);
        const rm = this._schedule.rooms[idx];
        const nextMode = e.target.value === "follow_active" ? "follow_active" : "per_device";
        rm.mirror_mode = nextMode;
        if (nextMode === "follow_active" && !(rm.hybrid_mirror_thermostats || []).length) {
          const pre = [];
          for (const did of (rm.devices || [])) {
            for (const m of (this._schedule.devices?.[did]?.mirror_thermostats || [])) {
              if (!pre.includes(m)) pre.push(m);
            }
          }
          rm.hybrid_mirror_thermostats = pre;
        }
        this._markDirty();
        this._render();
      })
    );
    r.querySelectorAll("[data-add-room-hybrid-mirror]").forEach((sel) =>
      sel.addEventListener("change", (e) => {
        const idx = parseInt(sel.dataset.addRoomHybridMirror, 10);
        const mid = e.target.value;
        const rm = this._schedule.rooms[idx];
        if (!mid || !rm) return;
        const cur = rm.hybrid_mirror_thermostats || [];
        if (!cur.includes(mid)) {
          rm.hybrid_mirror_thermostats = [...cur, mid];
          this._markDirty();
          this._render();
        }
      })
    );
    r.querySelectorAll("[data-del-room-hybrid-mirror]").forEach((btn) =>
      btn.addEventListener("click", () => {
        const idx = parseInt(btn.dataset.delRoomHybridMirror, 10);
        const mid = btn.dataset.mirrorId;
        const rm = this._schedule.rooms[idx];
        if (!rm) return;
        rm.hybrid_mirror_thermostats = (rm.hybrid_mirror_thermostats || []).filter((x) => x !== mid);
        this._markDirty();
        this._render();
      })
    );

    r.querySelectorAll("[data-add-dev-mirror]").forEach((sel) =>
      sel.addEventListener("change", (e) => {
        const did = sel.dataset.addDevMirror;
        const mid = e.target.value;
        if (!mid || !this._schedule.devices[did]) return;
        const cur = this._schedule.devices[did].mirror_thermostats || [];
        if (!cur.includes(mid)) {
          this._schedule.devices[did].mirror_thermostats = [...cur, mid];
          this._markDirty();
          this._render();
        }
      })
    );
    r.querySelectorAll("[data-del-dev-mirror]").forEach((btn) =>
      btn.addEventListener("click", () => {
        const did = btn.dataset.delDevMirror;
        const mid = btn.dataset.mirrorId;
        if (!this._schedule.devices[did]) return;
        this._schedule.devices[did].mirror_thermostats = (this._schedule.devices[did].mirror_thermostats || []).filter((x) => x !== mid);
        this._markDirty();
        this._render();
      })
    );
    r.querySelectorAll("[data-room-wall]").forEach((chk) =>
      chk.addEventListener("change", () => {
        const idx = parseInt(chk.dataset.roomWall, 10);
        const walls = [...r.querySelectorAll(`[data-room-wall="${idx}"]:checked`)].map((el) => el.value);
        this._schedule.rooms[idx].wall_thermostats = walls;
        this._markDirty();
      })
    );
    r.querySelectorAll("[data-room-display-only]").forEach((chk) =>
      chk.addEventListener("change", (e) => {
        const idx = parseInt(chk.dataset.roomDisplayOnly, 10);
        this._schedule.rooms[idx].wall_display_only = e.target.checked;
        this._markDirty();
      })
    );
    r.querySelectorAll("[data-del-room]").forEach((b) =>
      b.addEventListener("click", () => {
        const idx = parseInt(b.dataset.delRoom, 10);
        this._schedule.rooms.splice(idx, 1);
        this._markDirty(); this._render();
      })
    );

    // Heating Circuits bindings
    on("#btn-add-circuit", "click", () => {
      if (!Array.isArray(this._schedule.heating_circuits)) this._schedule.heating_circuits = [];
      const n = this._schedule.heating_circuits.length + 1;
      this._schedule.heating_circuits.push({
        id: "circuit_" + Date.now(),
        name: `Circuit ${n}`,
        enabled: true,
        control_entity: "",
        auto_shutoff: true,
        allow_cooling: false,
        control_type: "valve",
        valve_open_delay_sec: 10,
        is_bypass_circuit: false,
        flow_temp_sensor: "",
        return_temp_sensor: "",
        devices: [],
      });
      this._markDirty(); this._render();
    });
    r.querySelectorAll("[data-circ-name]").forEach((inp) =>
      inp.addEventListener("input", (e) => {
        const idx = parseInt(inp.dataset.circName, 10);
        this._schedule.heating_circuits[idx].name = e.target.value.trim() || `Circuit ${idx + 1}`;
        this._markDirty();
      })
    );
    r.querySelectorAll("[data-circ-en]").forEach((chk) =>
      chk.addEventListener("change", (e) => {
        const idx = parseInt(chk.dataset.circEn, 10);
        this._schedule.heating_circuits[idx].enabled = e.target.checked;
        this._markDirty();
      })
    );
    r.querySelectorAll("[data-circ-ctrl]").forEach((sel) =>
      sel.addEventListener("change", (e) => {
        const idx = parseInt(sel.dataset.circCtrl, 10);
        this._schedule.heating_circuits[idx].control_entity = e.target.value;
        this._markDirty();
        this._render();
      })
    );
    r.querySelectorAll("[data-circ-shutoff]").forEach((chk) =>
      chk.addEventListener("change", (e) => {
        const idx = parseInt(chk.dataset.circShutoff, 10);
        this._schedule.heating_circuits[idx].auto_shutoff = e.target.checked;
        this._markDirty();
      })
    );
    r.querySelectorAll("[data-circ-cool]").forEach((chk) =>
      chk.addEventListener("change", (e) => {
        const idx = parseInt(chk.dataset.circCool, 10);
        this._schedule.heating_circuits[idx].allow_cooling = e.target.checked;
        this._markDirty();
      })
    );
    r.querySelectorAll("[data-circ-ret]").forEach((sel) =>
      sel.addEventListener("change", (e) => {
        const idx = parseInt(sel.dataset.circRet, 10);
        this._schedule.heating_circuits[idx].return_temp_sensor = e.target.value;
        this._markDirty();
      })
    );
    r.querySelectorAll("[data-circ-dev]").forEach((chk) =>
      chk.addEventListener("change", () => {
        const idx = parseInt(chk.dataset.circDev, 10);
        const devs = [...r.querySelectorAll(`[data-circ-dev="${idx}"]:checked`)].map((el) => el.value);
        this._schedule.heating_circuits[idx].devices = devs;
        this._markDirty();
      })
    );
    r.querySelectorAll("[data-del-circ]").forEach((b) =>
      b.addEventListener("click", () => {
        const idx = parseInt(b.dataset.delCirc, 10);
        this._schedule.heating_circuits.splice(idx, 1);
        this._markDirty(); this._render();
      })
    );
  }
}

if (!customElements.get("hybrid-heating-panel")) {
  customElements.define("hybrid-heating-panel", HybridHeatingPanel);
}
