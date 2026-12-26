/* Hybrid Heating Controller — Multilanguage Native Home Assistant Sidebar Panel (v1.9.9) */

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
    this._docDownloading = "";
    this._showRestoreModal = false;
    this._restoreState = null;
    this._restoringBackup = false;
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
    this._qState = { from: 6, to: 22, on: "1", temp: "" };
    this._tplQState = { from: 6, to: 22, on: "1", temp: "" };
    this._copyTargetDev = "";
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

  _detectLanguage(hass) {
    const raw = hass?.locale?.language || hass?.language || navigator.language || "en";
    return String(raw).split("-")[0].toLowerCase();
  }

  _staticBase() {
    return this._panel?.config?.static_url || this._data?.static_url || "/hybrid_heating_static";
  }

  _versionTag() {
    return this._data?.version || this._panel?.config?.version || "1.9.9";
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
        !this._showRestoreModal &&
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

  async _saveConfig() {
    if (!this._hass || !this._configDraft) return;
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
      await this._hass.callWS({
        type: "hybrid_heating/save_config",
        ...(entryId ? { entry_id: entryId } : {}),
        config: this._configDraft,
      });
      this._configDirty = false;
      this._showToast(this.t("toasts.settings_saved"));
      window.setTimeout(() => this._loadState(true, true), 1200);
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
    if (cb) cb.style.display = (this._configDirty && this._tab === "settings") ? "flex" : "none";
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
    for (const rm of rooms) {
      if (!(rm.devices || []).length) {
        warnings.push({
          level: "warn",
          text: this.t("devices.health_room_no_devices", { room: rm.name || rm.id }),
        });
      }
      if (!rm.room_temp_sensor) {
        warnings.push({
          level: "warn",
          text: this.t("devices.health_room_no_sensor", { room: rm.name || rm.id }),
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
          text: this.t("devices.health_fc_no_sensor", { device: this._devName(did) }),
        });
      }
      const isGeneric = Boolean(liveDevs[did]?.is_generic_thermostat);
      if (isGeneric && (Number(d.hysteresis_on || 0) > 0 || Number(d.hysteresis_off || 0) > 0)) {
        warnings.push({
          level: "warn",
          text: this.t("devices.health_generic_hyst", {
            device: this._devName(did),
            on: d.hysteresis_on ?? 0,
            off: d.hysteresis_off ?? 0,
          }),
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
        .badge-muted { background: var(--divider-color, #444); color: var(--primary-text-color, #eee); }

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
      </style>

      <div class="topbar">
        <h1>
          <span>${esc(this.t("app_title"))}</span>
          <button class="ver-btn" id="btn-version-info" title="${esc(this.t("release.title"))}">v${esc(ver)}</button>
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

        <div class="save-bar" id="save-bar-schedule" style="display:${(this._dirty && this._tab !== "settings") ? "flex" : "none"}">
          <span>${esc(this.t("save_bar.unsaved"))}</span>
          <div class="row">
            <button class="btn" id="btn-discard">${esc(this.t("buttons.discard"))}</button>
            <button class="btn btn-ok" id="btn-save" ${this._saving ? "disabled" : ""}>
              ${esc(this._saving ? this.t("buttons.saving") : this.t("buttons.save_apply"))}
            </button>
          </div>
        </div>

        <div class="save-bar" id="save-bar-config" style="display:${(this._configDirty && this._tab === "settings") ? "flex" : "none"}">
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
      ${this._showRestoreModal ? this._renderRestoreModal() : ""}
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

  async _exportFullBackup() {
    if (!this._hass) return;
    try {
      const entryId = this._panel?.config?.entry_id;
      const res = await this._hass.callWS({
        type: "hybrid_heating/export_backup",
        ...(entryId ? { entry_id: entryId } : {}),
      });
      const backup = res?.backup;
      if (!backup) throw new Error("Empty backup payload");
      const today = new Date().toISOString().slice(0, 10);
      const fileName = `hybrid-heating-full-backup-v${this._versionTag()}-${today}.json`;
      const blob = new Blob([JSON.stringify(backup, null, 2)], { type: "application/json;charset=utf-8" });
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
      const text = await file.text();
      const parsed = JSON.parse(text);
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
        "buffer_temp_sensor", "return_temp_sensor", "indoor_temp_sensor", "indoor_humidity_sensor",
        "outdoor_temp_sensor", "pump_switch", "pv_power_sensor", "load_power_sensor",
        "battery_soc_sensor", "presence_entity", "solar_thermal_flow_sensor", "solar_thermal_return_sensor",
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
        options: {
          restore_parameters: hasConfig,
          restore_subsystems: hasConfig,
          restore_system_entities: hasConfig && missingSysCount === 0,
          restore_schedules: hasSchedule,
          restore_device_settings: hasSchedule,
          restore_rooms_circuits: hasSchedule && (roomsCount > 0 || circuitsCount > 0),
          restore_runtime_tuning: hasRuntime,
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
        ["return_temp_sensor", "available_temp_sensors"],
        ["indoor_temp_sensor", "available_temp_sensors"],
        ["indoor_humidity_sensor", "available_humidity_sensors"],
        ["outdoor_temp_sensor", "available_outdoor_entities"],
        ["pump_switch", "available_switch_entities"],
        ["pv_power_sensor", "available_power_sensors"],
        ["load_power_sensor", "available_power_sensors"],
        ["battery_soc_sensor", "available_battery_sensors"],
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

  _renderLive(s) {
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
          ${subs.has_buffer ? `<div class="stat"><div class="lbl">${esc(this.t("live.buffer"))}</div><div class="val">${s.buffer_temp ?? "—"} °C</div>${s.buffer_trend ? `<div style="font-size:11px;opacity:.8;margin-top:2px">${esc(this.t(`live.trend_${s.buffer_trend}`))} (${s.buffer_rate_c_per_h > 0 ? "+" : ""}${s.buffer_rate_c_per_h ?? 0} °C/h)</div>` : ""}</div>` : ""}
          ${(subs.has_buffer || subs.has_fancoils) && s.return_temp != null ? `<div class="stat"><div class="lbl">${esc(this.t("live.return_water"))}</div><div class="val">${s.return_temp} °C</div></div>` : ""}
          ${subs.has_buffer ? `<div class="stat"><div class="lbl">${esc(this.t("live.buffer_delta"))}</div><div class="val">+${s.buffer_delta_t ?? 0} °C</div></div>` : ""}
          <div class="stat" title="${esc(s.outdoor_temp_source || "")}"><div class="lbl">${esc(this.t("live.indoor_outdoor"))}</div><div class="val">${s.indoor_temp ?? "—"} / ${s.outdoor_temp ?? "—"} °C</div>${s.outdoor_temp_source && s.outdoor_temp_source.startsWith("weather.") ? `<div style="font-size:10px;opacity:.7;margin-top:2px">${esc(s.outdoor_temp_source)}</div>` : ""}</div>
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
              <div class="lbl">${esc(this.t("live.pump_eco_learn_lbl"))}</div>
              <div class="val">${s.pump_eco.learned_samples ?? 0}/3 · k=${s.pump_eco.k_factor ?? 12.0}</div>
              <div style="font-size:11px;opacity:.8;margin-top:2px">${s.pump_eco.last_warmup_min != null ? `${s.pump_eco.last_warmup_min} min` : (s.pump_eco.learning_active ? "…" : "—")}</div>
            </div>
            <div class="stat">
              <div class="lbl">${esc(this.t("live.pump_eco_next_lbl"))}</div>
              <div class="val" style="font-size:15px">${s.pump_eco.next_heat_in_min != null ? `${s.pump_eco.next_heat_in_min} min` : esc(this.t("live.pump_eco_next_none"))}</div>
              ${s.pump_eco.next_heat_label ? `<div style="font-size:11px;opacity:.8;margin-top:2px">${esc(s.pump_eco.next_heat_label)}</div>` : ""}
            </div>
            <div class="stat">
              <div class="lbl">${esc(this.t("live.pump_eco_saved_lbl"))}</div>
              <div class="val">${s.pump_eco.saved_min_today ?? 0} / ${s.pump_eco.saved_min_total ?? 0} min</div>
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
                    <td>${rm.room_temp != null ? rm.room_temp + " °C" : "—"}</td>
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
                    <td>${c.return_temp != null ? c.return_temp + " °C" : "—"}</td>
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
                    <td>${esc(d.type === "ac" ? this.t("device_type_ac") : this.t("device_type_fancoil"))}</td>
                    <td><span class="badge ${d.enabled ? "badge-ok" : "badge-muted"}">${esc(d.enabled ? this.t("on") : this.t("off"))}</span></td>
                    <td>${esc(d.hvac_mode)}${d.fan_mode ? `<br><small style="opacity:.7">fan: ${esc(d.fan_mode)}</small>` : ""}</td>
                    <td>${d.current_target != null ? d.current_target + " °C" : "—"}</td>
                    <td>${d.scheduled_on ? d.scheduled_temp + " °C" : esc(this.t("off"))}</td>
                    <td>${esc(offTxt)}</td>
                    <td>${d.room_temp != null ? d.room_temp + " °C" : (d.room_sensor_fault ? esc(this.t("fault")) : "—")}</td>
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
    const devId = this._selectedDevice || devIds[0];
    const dev = sched.devices[devId];
    const cw = sched.cycle_weeks || 1;
    if (parseInt(this._selectedWeek, 10) > cw) this._selectedWeek = "1";
    const hours = dev.weeks[this._selectedWeek][this._selectedDay];
    const qTempVal = this._qState.temp !== "" ? this._qState.temp : (dev.type === "ac" ? "20" : "22");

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
        <div class="row" style="justify-content:space-between; margin-bottom:10px">
          <div class="row">
            ${devIds.map((eid) => {
              const d = sched.devices[eid];
              return `<button class="pill ${eid === devId ? "active" : ""}" data-sel-dev="${esc(eid)}">
                ${d.type === "ac" ? "❄" : "🔥"} ${esc(this._devName(eid))} ${d.enabled ? "" : `(${esc(this.t("off"))})`}
              </button>`;
            }).join("")}
          </div>
          <label class="inline-check">
            <input type="checkbox" id="chk-dev-enabled" ${dev.enabled ? "checked" : ""}>
            <strong>${esc(this.t("schedule.device_enabled"))}</strong>
          </label>
        </div>

        <div class="row" style="margin-bottom:10px">
          ${Array.from({ length: cw }, (_, i) => String(i + 1)).map((w) =>
            `<button class="pill ${this._selectedWeek === w ? "active" : ""}" data-sel-week="${w}">${esc(this.t("schedule.week_tab", { w }))}</button>`
          ).join("")}
          <span style="opacity:.4">|</span>
          ${DAY_KEYS.map((dk) =>
            `<button class="pill ${this._selectedDay === dk ? "active" : ""}" data-sel-day="${dk}">${esc(this.t(`days.${dk}`))}</button>`
          ).join("")}
        </div>

        <div class="row" style="padding:10px; border-radius:8px; background:rgba(128,128,128,0.08); margin-bottom:10px">
          <strong style="font-size:12px">${esc(this.t("schedule.quick_fill"))}</strong>
          <select id="q-from">${Array.from({ length: 24 }, (_, h) => `<option value="${h}" ${h === this._qState.from ? "selected" : ""}>${String(h).padStart(2, "0")}:00</option>`).join("")}</select>
          <span>–</span>
          <select id="q-to">${Array.from({ length: 24 }, (_, h) => `<option value="${h}" ${h === this._qState.to ? "selected" : ""}>${String(h).padStart(2, "0")}:59</option>`).join("")}</select>
          <select id="q-on"><option value="1" ${this._qState.on === "1" ? "selected" : ""}>${esc(this.t("on"))}</option><option value="0" ${this._qState.on === "0" ? "selected" : ""}>${esc(this.t("off"))}</option></select>
          <input type="number" id="q-temp" step="0.5" value="${esc(qTempVal)}" style="width:80px">
          <button class="btn btn-primary btn-sm" id="btn-quick-fill">${esc(this.t("buttons.apply"))}</button>
          <span style="opacity:.4">|</span>
          <button class="btn btn-sm" id="btn-copy-weekdays">${esc(this.t("buttons.copy_weekdays"))}</button>
          <button class="btn btn-sm" id="btn-copy-alldays">${esc(this.t("buttons.copy_alldays"))}</button>
          ${cw > 1 ? `<button class="btn btn-sm" id="btn-copy-allweeks">${esc(this.t("buttons.copy_allweeks"))}</button>` : ""}
          <select id="sel-copy-target-dev">
            <option value="">${esc(this.t("schedule.copy_device_placeholder"))}</option>
            ${devIds.filter((e) => e !== devId).map((e) => `<option value="${esc(e)}" ${this._copyTargetDev === e ? "selected" : ""}>${esc(this._devName(e))}</option>`).join("")}
          </select>
          <button class="btn btn-sm" id="btn-copy-dev">${esc(this.t("buttons.copy"))}</button>
        </div>

        <div class="hour-grid">
          ${hours.map((cell, h) => `
            <div class="hour-cell ${cell.on ? "" : "off"}">
              <div class="hour-hdr">
                <span>${String(h).padStart(2, "0")}:00</span>
                <button class="btn btn-sm ${cell.on ? "btn-ok" : ""}" data-toggle-hour="${h}">${esc(cell.on ? this.t("on") : this.t("off"))}</button>
              </div>
              <input type="number" step="0.5" data-temp-hour="${h}" value="${cell.temp}" ${cell.on ? "" : "disabled"}>
            </div>
          `).join("")}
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
             ${warnings.map((w) => `<li>${esc(w.text)}</li>`).join("")}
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
              <th>${esc(this.t("devices.room_devices"))}</th>
              <th>${esc(this.t("devices.room_wall_thermostats"))}</th>
              <th title="${esc(this.t("devices.room_wall_display_only_hint"))}">${esc(this.t("devices.room_wall_display_only"))}</th>
              <th></th>
            </tr>
          </thead>
          <tbody>
            ${rooms.length === 0 ? `<tr><td colspan="${adv ? 7 : 6}">${esc(this.t("devices.rooms_empty"))}</td></tr>` : ""}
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
              <th>${esc(this.t("devices.col_can_cool"))}</th>
              <th>${esc(this.t("devices.col_room_sensor"))}</th>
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
                <td>${esc(d.type === "ac" ? this.t("device_type_ac") : this.t("device_type_fancoil"))}</td>
                <td><input type="checkbox" data-dev-en="${esc(eid)}" ${d.enabled ? "checked" : ""}></td>
                <td>
                  ${d.type === "ac"
                    ? `<input type="number" min="1" max="10" style="width:65px" data-dev-prio="${esc(eid)}" value="${d.priority || 1}">`
                    : "—"}
                </td>
                <td>
                  <input type="number" min="-5" max="5" step="0.5" style="width:72px" data-dev-offset="${esc(eid)}" value="${d.temp_offset ?? 0}">
                </td>
                ${adv ? `<td>${hystCell}</td>` : ""}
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
              <th>${esc(this.t("devices.circuit_auto_shutoff"))}</th>
              <th>${esc(this.t("devices.circuit_allow_cooling"))}</th>
              <th>${esc(this.t("devices.circuit_return_sensor"))}</th>
              <th>${esc(this.t("devices.circuit_devices"))}</th>
              <th></th>
            </tr>
          </thead>
          <tbody>
            ${circuits.length === 0 ? `<tr><td colspan="8">${esc(this.t("devices.circuits_empty"))}</td></tr>` : ""}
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
                <td><input type="checkbox" data-circ-shutoff="${idx}" ${c.auto_shutoff !== false ? "checked" : ""}></td>
                <td><input type="checkbox" data-circ-cool="${idx}" ${c.allow_cooling ? "checked" : ""}></td>
                <td>
                  <select data-circ-ret="${idx}" style="max-width:220px">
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

  _renderSettings(c) {
    const adv = this._isAdvanced();
    const tempSensors = this._data?.available_temp_sensors || [];
    const humSensors = this._data?.available_humidity_sensors || [];
    const outdoorEntities = this._data?.available_outdoor_entities || [];
    const powerSensors = this._data?.available_power_sensors || [];
    const batterySensors = this._data?.available_battery_sensors || [];
    const switchEntities = this._data?.available_switch_entities || [];
    const climateEntities = this._data?.available_climate_entities || [];
    const presenceEntities = this._data?.available_presence_entities || [];
    const automations = this._data?.available_automations || [];

    const hasBuffer = Boolean(c.has_buffer);
    const hasFancoils = Boolean(c.has_fancoils);
    const hasAcs = Boolean(c.has_acs);
    const hasPv = Boolean(c.has_pv);
    const hasBattery = Boolean(c.has_battery);
    const hasSolarThermal = Boolean(c.has_solar_thermal);
    const hasA2W = Boolean(c.has_a2w_heatpump);
    const hasGas = Boolean(c.has_gas_boiler);
    const heatSourceCount = [hasBuffer, hasA2W, hasAcs, hasGas].filter(Boolean).length;
    const couplingSelect = (key, def) => {
      const val = c[key] || def;
      return `
        <label>${esc(this.t(`settings.${key}`))}
          <select data-cfg-str="${esc(key)}" data-cfg-structural="1">
            <option value="main_buffer" ${val === "main_buffer" ? "selected" : ""}>${esc(this.t("settings.coupling_main_buffer"))}</option>
            <option value="own_buffer" ${val === "own_buffer" ? "selected" : ""}>${esc(this.t("settings.coupling_own_buffer"))}</option>
            <option value="direct" ${val === "direct" ? "selected" : ""}>${esc(this.t("settings.coupling_direct"))}</option>
          </select>
        </label>
      `;
    };

    const numField = (key, def, min, max, step) => `
      <label>${esc(this.t(`settings.${key}`))}
        <input type="number" data-cfg-num="${esc(key)}" min="${min}" max="${max}" step="${step}" value="${c[key] ?? def}">
      </label>
    `;
    const strInput = (key, def) => `
      <label>${esc(this.t(`settings.${key}`))}
        <input type="text" data-cfg-text="${esc(key)}" value="${esc(c[key] ?? def)}">
      </label>
    `;
    const boolField = (key, def, structural = false) => `
      <label class="inline-check">
        <input type="checkbox" data-cfg-bool="${esc(key)}" ${structural ? 'data-cfg-structural="1"' : ""} ${(c[key] ?? def) ? "checked" : ""}>
        <span>${esc(this.t(`settings.${key}`))}</span>
      </label>
    `;

    const subsystemsBody = `
      <p style="font-size:13px; opacity:.8; margin-top:0">${esc(this.t("settings.hint"))}</p>
      <div class="grid-form">
        ${boolField("has_buffer", false, true)}
        ${boolField("has_fancoils", false, true)}
        ${boolField("has_acs", false, true)}
        ${boolField("has_pv", false, true)}
        ${boolField("has_battery", false, true)}
        ${boolField("has_solar_thermal", false, true)}
        ${boolField("has_a2w_heatpump", false, true)}
        ${boolField("has_gas_boiler", false, true)}
      </div>
    `;

    const entitiesBody = `
      <div class="grid-form">
        ${hasBuffer ? `
          <label>${esc(this.t("settings.buffer_temp_sensor"))}
            <select data-cfg-str="buffer_temp_sensor">${this._renderSelectOptionList(tempSensors, c.buffer_temp_sensor, this.t("none"))}</select>
          </label>
        ` : ""}
        ${(hasBuffer || hasFancoils) ? `
          <label>${esc(this.t("settings.return_temp_sensor"))}
            <select data-cfg-str="return_temp_sensor">${this._renderSelectOptionList(tempSensors, c.return_temp_sensor, this.t("none"))}</select>
          </label>
          <label>${esc(this.t("settings.pump_switch"))}
            <select data-cfg-str="pump_switch">${this._renderSelectOptionList(switchEntities, c.pump_switch, this.t("none"))}</select>
          </label>
        ` : ""}
        ${hasPv ? `
          <label>${esc(this.t("settings.pv_power_sensor"))}
            <select data-cfg-str="pv_power_sensor">${this._renderSelectOptionList(powerSensors, c.pv_power_sensor, this.t("none"))}</select>
          </label>
          <label>${esc(this.t("settings.load_power_sensor"))}
            <select data-cfg-str="load_power_sensor">${this._renderSelectOptionList(powerSensors, c.load_power_sensor, this.t("none"))}</select>
          </label>
        ` : ""}
        ${hasBattery ? `
          <label>${esc(this.t("settings.battery_soc_sensor"))}
            <select data-cfg-str="battery_soc_sensor">${this._renderSelectOptionList(batterySensors, c.battery_soc_sensor, this.t("none"))}</select>
          </label>
        ` : ""}
        ${hasSolarThermal ? `
          ${couplingSelect("solar_thermal_coupling", "main_buffer")}
          <label>${esc(this.t("settings.solar_thermal_flow_sensor"))}
            <select data-cfg-str="solar_thermal_flow_sensor">${this._renderSelectOptionList(tempSensors, c.solar_thermal_flow_sensor, this.t("none"))}</select>
          </label>
          <label>${esc(this.t("settings.solar_thermal_return_sensor"))}
            <select data-cfg-str="solar_thermal_return_sensor">${this._renderSelectOptionList(tempSensors, c.solar_thermal_return_sensor, this.t("none"))}</select>
          </label>
          <label>${esc(this.t("settings.solar_thermal_pump_switch"))}
            <select data-cfg-str="solar_thermal_pump_switch">${this._renderSelectOptionList(switchEntities, c.solar_thermal_pump_switch, this.t("none"))}</select>
          </label>
          ${(c.solar_thermal_coupling || "main_buffer") === "own_buffer" ? `
            <label>${esc(this.t("settings.solar_thermal_buffer_sensor"))}
              <select data-cfg-str="solar_thermal_buffer_sensor">${this._renderSelectOptionList(tempSensors, c.solar_thermal_buffer_sensor, this.t("none"))}</select>
            </label>
          ` : ""}
        ` : ""}
        ${hasA2W ? `
          ${couplingSelect("a2w_coupling", "direct")}
          <label>${esc(this.t("settings.a2w_climate"))}
            <select data-cfg-str="a2w_climate">${this._renderSelectOptionList(climateEntities, c.a2w_climate, this.t("none"))}</select>
          </label>
          <label>${esc(this.t("settings.a2w_switch"))}
            <select data-cfg-str="a2w_switch">${this._renderSelectOptionList(switchEntities, c.a2w_switch, this.t("none"))}</select>
          </label>
          <label>${esc(this.t("settings.a2w_flow_sensor"))}
            <select data-cfg-str="a2w_flow_sensor">${this._renderSelectOptionList(tempSensors, c.a2w_flow_sensor, this.t("none"))}</select>
          </label>
          <label>${esc(this.t("settings.a2w_return_sensor"))}
            <select data-cfg-str="a2w_return_sensor">${this._renderSelectOptionList(tempSensors, c.a2w_return_sensor, this.t("none"))}</select>
          </label>
          ${(c.a2w_coupling || "direct") === "own_buffer" ? `
            <label>${esc(this.t("settings.a2w_buffer_sensor"))}
              <select data-cfg-str="a2w_buffer_sensor">${this._renderSelectOptionList(tempSensors, c.a2w_buffer_sensor, this.t("none"))}</select>
            </label>
          ` : ""}
          <label>${esc(this.t("settings.a2w_power_sensor"))}
            <select data-cfg-str="a2w_power_sensor">${this._renderSelectOptionList(powerSensors, c.a2w_power_sensor, this.t("none"))}</select>
          </label>
        ` : ""}
        ${hasGas ? `
          ${couplingSelect("gas_coupling", "direct")}
          <label>${esc(this.t("settings.gas_boiler_climate"))}
            <select data-cfg-str="gas_boiler_climate">${this._renderSelectOptionList(climateEntities, c.gas_boiler_climate, this.t("none"))}</select>
          </label>
          <label>${esc(this.t("settings.gas_boiler_switch"))}
            <select data-cfg-str="gas_boiler_switch">${this._renderSelectOptionList(switchEntities, c.gas_boiler_switch, this.t("none"))}</select>
          </label>
          <label>${esc(this.t("settings.gas_flow_sensor"))}
            <select data-cfg-str="gas_flow_sensor">${this._renderSelectOptionList(tempSensors, c.gas_flow_sensor, this.t("none"))}</select>
          </label>
          <label>${esc(this.t("settings.gas_return_sensor"))}
            <select data-cfg-str="gas_return_sensor">${this._renderSelectOptionList(tempSensors, c.gas_return_sensor, this.t("none"))}</select>
          </label>
          ${(c.gas_coupling || "direct") === "own_buffer" ? `
            <label>${esc(this.t("settings.gas_buffer_sensor"))}
              <select data-cfg-str="gas_buffer_sensor">${this._renderSelectOptionList(tempSensors, c.gas_buffer_sensor, this.t("none"))}</select>
            </label>
          ` : ""}
        ` : ""}
        <label>${esc(this.t("settings.indoor_temp_sensor"))}
          <select data-cfg-str="indoor_temp_sensor">${this._renderSelectOptionList(tempSensors, c.indoor_temp_sensor, this.t("none"))}</select>
        </label>
        ${adv ? `
          <label>${esc(this.t("settings.indoor_humidity_sensor"))}
            <select data-cfg-str="indoor_humidity_sensor">${this._renderSelectOptionList(humSensors, c.indoor_humidity_sensor, this.t("none"))}</select>
          </label>
        ` : ""}
        <label>${esc(this.t("settings.outdoor_temp_sensor"))}
          <select data-cfg-str="outdoor_temp_sensor">${this._renderSelectOptionList(outdoorEntities, c.outdoor_temp_sensor, this.t("none"))}</select>
        </label>
        <label>${esc(this.t("settings.presence_entity"))}
          <select data-cfg-str="presence_entity">${this._renderSelectOptionList(presenceEntities, c.presence_entity, this.t("none"))}</select>
        </label>
      </div>

      <div class="grid-form" style="margin-top:12px">
        ${hasFancoils ? `
          <label>${esc(this.t("settings.fancoil_climates"))}
            <div class="multi-box">
              ${climateEntities.map((cl) => `<label class="inline-check" style="margin:3px 0">
                <input type="checkbox" data-cfg-list="fancoil_climates" value="${esc(cl.entity_id)}" ${(c.fancoil_climates || []).includes(cl.entity_id) ? "checked" : ""}>
                <span>${esc(cl.name)} <small style="opacity:.6">(${esc(cl.entity_id)})</small></span>
              </label>`).join("")}
            </div>
          </label>
        ` : ""}
        ${hasAcs ? `
          <label>${esc(this.t("settings.ac_climates"))}
            <div class="multi-box">
              ${climateEntities.map((cl) => `<label class="inline-check" style="margin:3px 0">
                <input type="checkbox" data-cfg-list="ac_climates" value="${esc(cl.entity_id)}" ${(c.ac_climates || []).includes(cl.entity_id) ? "checked" : ""}>
                <span>${esc(cl.name)} <small style="opacity:.6">(${esc(cl.entity_id)})</small></span>
              </label>`).join("")}
            </div>
          </label>
        ` : ""}
        ${adv ? `
          <label>${esc(this.t("settings.legacy_automations"))}
            <div class="multi-box">
              ${automations.map((au) => `<label class="inline-check" style="margin:3px 0">
                <input type="checkbox" data-cfg-list="legacy_automations" value="${esc(au.entity_id)}" ${(c.legacy_automations || []).includes(au.entity_id) ? "checked" : ""}>
                <span>${esc(au.name)} <small style="opacity:.6">(${esc(au.entity_id)})</small></span>
              </label>`).join("")}
              ${!automations.length ? `<small>${esc(this.t("none"))}</small>` : ""}
            </div>
          </label>
        ` : ""}
      </div>
    `;

    const generalBody = `
      ${!adv ? `<p style="font-size:12px;opacity:.75;margin-top:0">${esc(this.t("settings.simple_essentials_note"))}</p>` : ""}
      <div class="grid-form">
        ${numField("frost_protection_temp", 16.0, 16.0, 22.0, 0.5)}
        ${numField("manual_override_minutes", 120, 0, 480, 15)}
        ${adv ? numField("startup_grace_sec", 120, 0, 600, 15) : ""}
        ${adv ? numField("manual_override_min_temp", 17.0, 16.0, 22.0, 0.5) : ""}
        ${adv ? numField("manual_override_max_temp", 26.0, 20.0, 30.0, 0.5) : ""}
        ${adv ? numField("window_open_delay_sec", 30, 0, 600, 5) : ""}
        ${adv ? numField("window_close_delay_sec", 10, 0, 600, 5) : ""}
        ${numField("summer_outdoor_cutoff", 18.0, 12.0, 28.0, 0.5)}
        ${adv ? `
          <label>${esc(this.t("settings.pause_behavior"))}
            <select data-cfg-str="pause_behavior">
              <option value="pause_only" ${(c.pause_behavior || "pause_only") === "pause_only" ? "selected" : ""}>${esc(this.t("settings.pause_only"))}</option>
              <option value="restore_snapshot" ${c.pause_behavior === "restore_snapshot" ? "selected" : ""}>${esc(this.t("settings.restore_snapshot"))}</option>
              <option value="all_off" ${c.pause_behavior === "all_off" ? "selected" : ""}>${esc(this.t("settings.all_off"))}</option>
            </select>
          </label>
        ` : ""}
      </div>
      <div class="row" style="margin-top:12px">
        ${adv ? boolField("clear_overrides_on_restart", true) : ""}
        ${adv ? boolField("restore_legacy_on_pause", true) : ""}
        ${boolField("dry_run_mode", false)}
        ${adv ? boolField("enable_diagnostics", false) : ""}
      </div>
    `;

    const hydronicBody = `
      <div class="grid-form">
        ${hasBuffer ? numField("buffer_min_temp", 40.0, 25.0, 65.0, 0.5) : ""}
        ${hasBuffer ? numField("buffer_max_safety_temp", 80.0, 60.0, 95.0, 0.5) : ""}
        ${numField("return_min_temp", 30.0, 20.0, 50.0, 0.5)}
      </div>
      <div class="row" style="margin-top:12px">
        ${boolField("pump_auto_shutoff", false)}
        ${adv ? boolField("pump_antiseize_enabled", true) : ""}
      </div>
      <div style="margin-top:14px;padding-top:12px;border-top:1px solid var(--divider-color, rgba(128,128,128,0.22))">
        <div style="font-weight:700;margin-bottom:6px">${esc(this.t("settings.pump_eco_title"))}</div>
        <div class="hint" style="margin-bottom:10px">${esc(this.t("settings.pump_eco_hint"))}</div>
        <div class="row" style="margin-bottom:10px;justify-content:space-between">
          ${boolField("pump_eco_enabled", false)}
          <button type="button" class="btn btn-sm" id="btn-reset-eco-learn">${esc(this.t("buttons.reset_pump_eco_learning"))}</button>
        </div>
        <div class="grid-form">
          <label>${esc(this.t("settings.pump_eco_mode"))}
            <select data-cfg-str="pump_eco_mode">
              <option value="auto" ${(c.pump_eco_mode || "auto") === "auto" ? "selected" : ""}>${esc(this.t("settings.pump_eco_mode_auto"))}</option>
              <option value="manual" ${(c.pump_eco_mode || "auto") === "manual" ? "selected" : ""}>${esc(this.t("settings.pump_eco_mode_manual"))}</option>
            </select>
          </label>
          ${numField("pump_eco_preheat_min", 10, 1, 60, 1)}
          ${adv ? numField("pump_eco_min_run_min", 10, 2, 60, 1) : ""}
          ${adv ? numField("pump_eco_min_off_min", 15, 2, 60, 1) : ""}
          ${adv ? numField("pump_eco_overrun_min", 2, 0, 15, 1) : ""}
        </div>
      </div>
    `;

    const solarBody = `
      <div class="grid-form">
        ${hasPv ? numField("pv_coverage_percent", 100, 40, 150, 5) : ""}
        ${hasPv ? numField("ac_unit_watts", 700, 200, 3500, 50) : ""}
        ${hasPv && adv ? numField("pv_start_delay_sec", 180, 30, 900, 30) : ""}
        ${hasPv && adv ? numField("pv_stop_delay_sec", 300, 60, 1800, 30) : ""}
        ${hasBattery ? numField("soc_start_percent", 35, 20, 98, 1) : ""}
        ${hasBattery ? numField("soc_stop_percent", 30, 10, 90, 1) : ""}
      </div>
      ${(hasBuffer || hasFancoils) ? `
        <div class="row" style="margin-top:12px">
          ${boolField("solar_pauses_fancoil", true, true)}
          ${hasBattery ? boolField("buffer_priority_over_battery", true) : ""}
          ${hasPv ? boolField("pv_allow_partial_staging", true) : ""}
          ${hasPv && hasBattery ? boolField("pv_wait_battery_recharge", true) : ""}
          ${adv && (c.solar_pauses_fancoil ?? true) ? boolField("solar_pause_min_outdoor_enabled", true, true) : ""}
        </div>
        <p style="font-size:12px;opacity:.78;margin:6px 0 0 0">${esc(this.t("settings.solar_buffer_return_hint"))}</p>
        ${adv && (c.solar_pauses_fancoil ?? true) && (c.solar_pause_min_outdoor_enabled ?? true) ? `
          <div class="grid-form" style="margin-top:10px">
            ${numField("solar_pause_min_outdoor_temp", -5.0, -20.0, 10.0, 0.5)}
          </div>
        ` : ""}
        ${adv && (c.solar_pauses_fancoil ?? true) ? `<p style="font-size:12px;opacity:.78;margin:8px 0 0 0">${esc(this.t("settings.solar_pause_min_outdoor_hint"))}</p>` : ""}
      ` : ""}
    `;

    const acAwayBody = `
      <div class="grid-form">
        ${adv ? numField("ac_stagger_sec", 7, 0, 30, 1) : ""}
        ${numField("outdoor_bivalent_temp", 0.0, -15.0, 15.0, 0.5)}
        ${numField("indoor_min_temp", 20.0, 16.0, 25.0, 0.5)}
        ${adv ? numField("ac_min_run_minutes", 15, 0, 60, 1) : ""}
        ${adv ? numField("ac_min_off_minutes", 10, 0, 60, 1) : ""}
        ${numField("away_start_hour", 17, 12, 23, 1)}
        ${hasBuffer && adv ? numField("away_buffer_delta_t", 2.0, 0.5, 10.0, 0.5) : ""}
        ${numField("ac_away_target_temp", 17.0, 16.0, 22.0, 0.5)}
      </div>
      ${adv ? `
        <div class="row" style="margin-top:12px">
          ${boolField("away_only_below_bivalent", false)}
        </div>
      ` : ""}
    `;

    const comfortBody = `
      <div class="grid-form">
        ${numField("boost_minutes", 60, 10, 240, 10)}
        ${numField("boost_delta_temp", 2.0, 0.5, 5.0, 0.5)}
        ${numField("boost_cool_delta_temp", 1.0, 0.5, 5.0, 0.5)}
        ${hasBuffer ? numField("fire_reminder_buffer_temp", 45.0, 35.0, 65.0, 1.0) : ""}
        ${hasBuffer && adv ? numField("fire_reminder_start_hour", 7, 0, 23, 1) : ""}
        ${hasBuffer && adv ? numField("fire_reminder_end_hour", 22, 0, 23, 1) : ""}
        ${hasAcs && adv ? numField("night_fan_start_hour", 21, 0, 23, 1) : ""}
        ${hasAcs && adv ? numField("night_fan_end_hour", 7, 0, 23, 1) : ""}
        ${hasAcs && adv ? strInput("night_fan_mode", "quiet") : ""}
        ${hasAcs && adv ? strInput("day_fan_mode", "auto") : ""}
      </div>
      <div class="row" style="margin-top:12px">
        ${adv ? boolField("boost_dual_source", true) : ""}
        ${hasBuffer ? boolField("fire_reminder_enabled", true) : ""}
        ${hasBuffer && adv ? boolField("fire_reminder_mute_during_solar", true) : ""}
        ${hasBuffer && adv ? boolField("fire_reminder_on_dying_fire", true) : ""}
        ${hasAcs ? boolField("dynamic_ac_calibration", false, true) : ""}
        ${hasAcs && adv ? boolField("night_fan_enabled", false) : ""}
      </div>
      ${hasAcs && (c.dynamic_ac_calibration ?? false) ? `
        <div class="grid-form" style="margin-top:12px;padding-top:10px;border-top:1px solid var(--divider-color,rgba(128,128,128,0.2))">
          <label>${esc(this.t("settings.dynamic_ac_calib_mode"))}
            <select data-cfg-str="dynamic_ac_calib_mode">
              ${["persist", "reset_on_start", "session"].map((m) =>
                `<option value="${m}" ${(c.dynamic_ac_calib_mode || "persist") === m ? "selected" : ""}>${esc(this.t(`settings.calib_mode_${m}`))}</option>`
              ).join("")}
            </select>
          </label>
          ${numField("dynamic_ac_calib_interval_min", 5, 1, 60, 1)}
        </div>
        <div class="row" style="margin-top:8px;justify-content:space-between">
          <p style="font-size:12px;opacity:.78;margin:0;flex:1">${esc(this.t("settings.dynamic_ac_calib_hint"))}</p>
          <button type="button" class="btn btn-sm" id="btn-reset-dyn-calib">${esc(this.t("buttons.reset_dynamic_calib"))}</button>
        </div>
      ` : ""}
      <div style="margin-top:14px;padding-top:12px;border-top:1px solid var(--divider-color, rgba(128,128,128,0.22))">
        <div style="font-weight:700;margin-bottom:6px">${esc(this.t("settings.kids_control_title"))}</div>
        <div class="hint" style="margin-bottom:10px">${esc(this.t("settings.kids_control_hint"))}</div>
        <div class="row" style="margin-bottom:10px">
          ${boolField("kids_control_enabled", false)}
        </div>
        <div class="grid-form">
          <label>${esc(this.t("settings.kids_pin"))}
            <input type="password" inputmode="numeric" pattern="[0-9]*" maxlength="8" autocomplete="new-password" data-cfg-text="kids_pin" value="${esc(c.kids_pin ?? "")}" placeholder="${esc(this.t("settings.kids_pin_placeholder"))}">
          </label>
          ${numField("kids_pin_unlock_min", 15, 1, 120, 1)}
          ${numField("kids_min_temp", 19.5, 16.0, 24.0, 0.5)}
          ${numField("kids_max_temp", 23.0, 18.0, 26.0, 0.5)}
        </div>
      </div>
    `;

    const sourcesBody = `
      <div class="grid-form">
        ${heatSourceCount >= 2 ? `
          <label>${esc(this.t("settings.heating_priority_mild"))}
            <select data-cfg-str="heating_priority_mild">
              ${["buffer_a2w_ac_gas", "a2w_buffer_ac_gas", "ac_a2w_buffer_gas", "gas_buffer_a2w_ac"].map((k) =>
                `<option value="${k}" ${(c.heating_priority_mild || "buffer_a2w_ac_gas") === k ? "selected" : ""}>${esc(this.t(`settings.prio_mild_${k}`))}</option>`
              ).join("")}
            </select>
          </label>
          <label>${esc(this.t("settings.heating_priority_cold"))}
            <select data-cfg-str="heating_priority_cold">
              ${["buffer_gas_a2w_ac", "buffer_a2w_gas_ac", "gas_buffer_a2w_ac", "a2w_gas_buffer_ac"].map((k) =>
                `<option value="${k}" ${(c.heating_priority_cold || "buffer_gas_a2w_ac") === k ? "selected" : ""}>${esc(this.t(`settings.prio_cold_${k}`))}</option>`
              ).join("")}
            </select>
          </label>
        ` : ""}
        ${hasSolarThermal ? numField("solar_thermal_start_delta", 6.0, 2.0, 20.0, 0.5) : ""}
        ${hasSolarThermal ? numField("solar_thermal_stop_delta", 2.0, 0.5, 10.0, 0.5) : ""}
        ${hasSolarThermal ? numField("solar_thermal_max_temp", 80.0, 50.0, 95.0, 1.0) : ""}
        ${hasA2W ? numField("a2w_bivalent_temp", -5.0, -20.0, 10.0, 0.5) : ""}
        ${hasA2W && (c.a2w_coupling || "direct") !== "direct" ? numField("a2w_buffer_target_temp", 45.0, 30.0, 60.0, 0.5) : ""}
        ${hasA2W && (c.a2w_coupling || "direct") !== "direct" && hasPv ? numField("a2w_pv_boost_delta", 5.0, 0.0, 15.0, 0.5) : ""}
        ${hasGas && (c.gas_coupling || "direct") !== "direct" ? numField("gas_buffer_min_temp", 45.0, 30.0, 70.0, 0.5) : ""}
        ${hasGas && (c.gas_coupling || "direct") !== "direct" ? numField("gas_buffer_max_temp", 55.0, 35.0, 80.0, 0.5) : ""}
      </div>
    `;

    const coolingBody = `
      <div class="row" style="margin-bottom:12px">
        ${boolField("auto_summer_cooling", false, true)}
        ${hasA2W ? boolField("a2w_cooling_enabled", true, true) : ""}
      </div>
      <div class="grid-form">
        ${numField("cooling_outdoor_start_temp", 24.0, 18.0, 35.0, 0.5)}
        ${hasA2W && adv && (c.a2w_cooling_enabled ?? true) ? numField("a2w_cool_min_flow_temp", 14.0, 7.0, 22.0, 0.5) : ""}
        ${hasA2W && adv && (c.a2w_cooling_enabled ?? true) ? numField("a2w_dew_point_margin", 2.0, 0.5, 6.0, 0.5) : ""}
      </div>
      ${hasA2W && adv ? `<p style="font-size:12px;opacity:.78;margin:8px 0 0 0">${esc(this.t("settings.a2w_dew_point_hint"))}</p>` : ""}
    `;

    return `
      ${this._renderModeBar()}
      <div class="card">
        <div class="row" style="justify-content:space-between;align-items:center;flex-wrap:wrap;gap:12px">
          <div style="flex:1;min-width:260px">
            <h2 style="margin:0 0 6px 0">${esc(this.t("backup.card_title"))}</h2>
            <p style="font-size:13px;opacity:.85;margin:0">${esc(this.t("backup.card_desc"))}</p>
          </div>
          <div class="row" style="gap:8px;flex-wrap:wrap">
            <button type="button" class="btn btn-primary" id="btn-export-full-backup">⬇ ${esc(this.t("backup.btn_export_full"))}</button>
            <button type="button" class="btn btn-ok" id="btn-import-full-backup">⬆ ${esc(this.t("backup.btn_import_full"))}</button>
            <input type="file" id="inp-import-full-backup" accept=".json,application/json" hidden>
          </div>
        </div>
      </div>
      ${this._renderCollapsibleCard("cfg_subsystems", this.t("settings.subsystems_title"), subsystemsBody, { defaultOpen: true })}
      ${this._renderCollapsibleCard("cfg_entities", this.t("settings.entities_title"), entitiesBody, { defaultOpen: true })}
      ${this._renderCollapsibleCard("cfg_general", this.t("settings.params_general_title"), generalBody, { defaultOpen: true })}
      ${(hasBuffer || hasFancoils) ? this._renderCollapsibleCard("cfg_hydronic", this.t("settings.params_hydronic_title"), hydronicBody, { defaultOpen: true }) : ""}
      ${(hasPv || hasBattery) ? this._renderCollapsibleCard("cfg_solar", this.t("settings.params_solar_title"), solarBody, { defaultOpen: true }) : ""}
      ${hasAcs ? this._renderCollapsibleCard("cfg_ac_away", this.t("settings.params_ac_away_title"), acAwayBody, { defaultOpen: adv }) : ""}
      ${this._renderCollapsibleCard("cfg_comfort", this.t("settings.params_comfort_title"), comfortBody, { defaultOpen: true })}
      ${(hasSolarThermal || hasA2W || hasGas || heatSourceCount >= 2) ? this._renderCollapsibleCard("cfg_sources", this.t("settings.params_sources_title"), sourcesBody, { defaultOpen: adv }) : ""}
      ${(hasAcs || hasA2W) ? this._renderCollapsibleCard("cfg_cooling", this.t("settings.params_cooling_title"), coolingBody, { defaultOpen: adv }) : ""}
    `;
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

    on("#btn-version-info", "click", () => { this._showReleaseModal = true; this._render(); });
    on("#btn-close-release", "click", () => { this._showReleaseModal = false; this._render(); });
    on("#btn-export-full-backup", "click", () => this._exportFullBackup());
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
    on("#btn-help-toggle-dry", "click", () => this._runAction("toggle_dry_run"));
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
      b.addEventListener("click", () => { this._tab = b.dataset.tab; this._render(); })
    );
    r.querySelectorAll("[data-sel-dev]").forEach((b) =>
      b.addEventListener("click", () => {
        this._selectedDevice = b.dataset.selDev;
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
    if (this._configDraft && this._tab === "settings") {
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

    on("#q-from", "change", (e) => { this._qState.from = parseInt(e.target.value, 10); });
    on("#q-to", "change", (e) => { this._qState.to = parseInt(e.target.value, 10); });
    on("#q-on", "change", (e) => { this._qState.on = e.target.value; });
    on("#q-temp", "input", (e) => { this._qState.temp = e.target.value; });
    on("#sel-copy-target-dev", "change", (e) => { this._copyTargetDev = e.target.value; });

    r.querySelectorAll("[data-toggle-hour]").forEach((b) =>
      b.addEventListener("click", () => {
        const h = parseInt(b.dataset.toggleHour, 10);
        const cell = this._schedule.devices[this._selectedDevice].weeks[this._selectedWeek][this._selectedDay][h];
        cell.on = !cell.on;
        this._markDirty(); this._render();
      })
    );
    r.querySelectorAll("[data-temp-hour]").forEach((inp) =>
      inp.addEventListener("input", (e) => {
        const h = parseInt(inp.dataset.tempHour, 10);
        const val = parseFloat(e.target.value);
        if (!Number.isNaN(val)) {
          this._schedule.devices[this._selectedDevice].weeks[this._selectedWeek][this._selectedDay][h].temp = val;
          this._markDirty();
        }
      })
    );

    on("#btn-quick-fill", "click", () => {
      const from = parseInt(r.querySelector("#q-from").value, 10);
      const to = parseInt(r.querySelector("#q-to").value, 10);
      const isOn = r.querySelector("#q-on").value === "1";
      const temp = parseFloat(r.querySelector("#q-temp").value);
      const hrs = this._schedule.devices[this._selectedDevice].weeks[this._selectedWeek][this._selectedDay];
      for (let h = Math.min(from, to); h <= Math.max(from, to); h++) {
        hrs[h].on = isOn;
        if (!Number.isNaN(temp)) hrs[h].temp = temp;
      }
      this._markDirty(); this._render();
    });

    on("#btn-copy-weekdays", "click", () => {
      const wk = this._schedule.devices[this._selectedDevice].weeks[this._selectedWeek];
      const src = wk[this._selectedDay];
      ["mon", "tue", "wed", "thu", "fri"].forEach((d) => { wk[d] = JSON.parse(JSON.stringify(src)); });
      this._markDirty(); this._showToast(this.t("toasts.copied_weekdays"));
    });

    on("#btn-copy-alldays", "click", () => {
      const wk = this._schedule.devices[this._selectedDevice].weeks[this._selectedWeek];
      const src = wk[this._selectedDay];
      DAY_KEYS.forEach((d) => { wk[d] = JSON.parse(JSON.stringify(src)); });
      this._markDirty(); this._showToast(this.t("toasts.copied_alldays"));
    });

    on("#btn-copy-allweeks", "click", () => {
      const weeks = this._schedule.devices[this._selectedDevice].weeks;
      const src = weeks[this._selectedWeek];
      for (let w = 1; w <= 4; w++) weeks[String(w)] = JSON.parse(JSON.stringify(src));
      this._markDirty(); this._showToast(this.t("toasts.copied_allweeks"));
    });

    on("#btn-copy-dev", "click", () => {
      const target = r.querySelector("#sel-copy-target-dev")?.value;
      if (!target) return;
      this._schedule.devices[target].weeks = JSON.parse(
        JSON.stringify(this._schedule.devices[this._selectedDevice].weeks)
      );
      this._markDirty(); this._showToast(this.t("toasts.copied_device"));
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
