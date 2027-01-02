/* Hybrid Heating Controller — Built-in Lovelace Dashboard Card & Visual Editor (v2.5.2) */

(() => {
  const CARD_VERSION = "2.5.2";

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
      aux_heaters_title: "Elektromos & Gázkonvektor gyorsvezérlő",
      btn_turn_on: "BE",
      btn_turn_off: "KI",
      frost_only_badge: "Csak fagyvédelem",
      frost_min_badge: "Fagyv.: 1. fok.",
      frost_excl_badge: "Fagyv. KI",
      standby: "Készenlét",
      off: "Ki",
      manual_short: "Kézi",
      hybrid_short: "Hibrid",
      heating: "Fűtés",
      cooling: "Hűtés",
      passive_flow: "Passzív átfolyás",
      thermal_inertia: "Utóhő (tehetetl.)",
      valve_closed: "Szelep zárva",
      active: "Aktív",
      idle: "Készenlét",
      min_short: "p",
      open_dial_tip: "Koppints a körtermosztát megnyitásához",
      modes: {
        pure_pv: "Tiszta Napelem (PV)",
        pure_pv_heating: "Tiszta Napelem (PV)",
        battery_ac: "Akkumulátoros klíma",
        battery_heating: "Akkumulátoros klíma",
        fancoil_buffer: "Pufferes / Fás fűtés",
        fancoil_heating: "Pufferes / Fás fűtés",
        a2w_heating: "Hőszivattyús fűtés",
        a2w_pv_buffer: "Hőszivattyú PV-töltés",
        a2w_pv_buffer_heating: "Hőszivattyú PV-töltés",
        gas_heating: "Gázkazán fűtés",
      gas_convector_heating: "Gázkonvektoros fűtés",
      direct_electric_heating: "Közvetlen elektromos (SCOP 1)",
        cooling_pv: "Napelemes hűtés",
        cooling_battery: "Akkus hűtés",
        cooling_ac: "Klímás hűtés",
        cooling_a2w: "Hőszivattyús hűtés",
        away_eco: "Távollét (Eco)",
        away_eco_heating: "Távollét (Eco)",
        bivalent_comfort: "Bivalens komfort",
        bivalent_comfort_heating: "Bivalens komfort",
        min_temp_fallback: "Minimum hőfok védelem",
        min_temp_fallback_heating: "Minimum hőfok védelem",
        standby: "Készenlét",
        paused: "Szüneteltetve",
        summer_standby: "Nyári készenlét",
        frost_only: "Fagyvédelem",
        frost_protection_only: "Fagyvédelem",
        sensor_fault: "Szenzorhiba",
        buffer_overheat: "Puffer túlmelegedés",
        buffer_overheat_cooling: "Puffer túlmelegedés",
        boost: "Gyorsfűtés (Boost)",
        boost_heating: "Gyorsfűtés (Boost)",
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
        manual_comfort: "Komfort üzemmód aktív",
        selected_schedule_template: "Egyedi 24 órás sablon fut",
      },
      eco: {
        title: "Szivattyú Eco mód",
        badge_on: "Eco BE",
        badge_off: "Eco KI",
        badge_standby: "Eco szünet",
        badge_preheat: "Eco előforgat",
        badge_overrun: "Eco utókering.",
        mode_auto: "Automata",
        mode_manual: "Manuális",
        preheat_lbl: "Előforgatás",
        computed_lbl: "Számított",
        learning_lbl: "Adaptív 72ó",
        learning_ready: "Adaptív · 72ó: {samples} minta · k={k}",
        learning_collecting: "Gyűjtés ({samples}/3 minta)",
        learning_measuring: "Mérés folyamatban…",
        last_warmup: "Utolsó felfutás",
        next_heat: "Következő fűtés",
        next_heat_none: "Nincs a köv. 60 percben",
        saved_lbl: "Megtakarított futásidő",
        saved_today: "Ma",
        saved_total: "Össz.",
        demand_rooms: "Aktív igény",
        reset_btn: "Tanulás nullázása",
        states: {
          disabled: "Kikapcsolva",
          eco_standby: "Eco készenlét (szivattyú áll)",
          active_demand: "Aktív fűtési igény",
          preheat: "Előforgatás fut",
          pipe_priming: "Cső-előmelegítés (tartalék marad)",
          overrun: "Utókeringetés ({min}p)",
          min_off_hold: "Rángatásgátló ({min}p)",
          buffer_cold: "Puffer hideg (< min)",
          depletion_latch: "Puffer lemerült (újragyújtásra vár)",
          solar_paused: "Napelem / klíma előny",
          bypass_safety: "Biztonsági felülbírálás",
          inactive: "Inaktív",
        },
      },
      active_schedule: "Aktív órarend",
      normal_schedule: "Normál órarend",
      season_winter: "Téli",
      season_summer: "Nyári",
      editor: {
        title: "Kártya címe (opcionális)",
        title_placeholder: "Hibrid Fűtés",
        compact: "Kompakt elrendezés (telefon / családi nézet)",
        show_header: "Fejléc (cím, üzemmód és gomb) megjelenítése",
        show_eco_badge: "Szivattyú Eco jelvény a fejlécben",
        show_controls: "Üzemmódváltó és Boost sáv megjelenítése",
        show_eco_pump: "Szivattyú Eco vezérlés, tanulás és monitorozás blokk",
        show_schedule_selector: "Aktív fűtési órarend (sablon) és évszak választó",
        show_telemetry: "Puffer, napelem, akku és hőmérséklet csempék",
        show_rooms: "Helyiségek élő hőfok-vezérlése",
        show_sliders: "Hőmérséklet-csúszka megjelenítése a gombok alatt",
        show_standalone: "Szobához nem rendelt önálló eszközök",
        show_aux_heaters: "Közvetlen elektromos & gázkonvektor kézi kapcsolók / fokozatok",
        show_panel_link: "„Teljes vezérlő” ugrógomb a fejlécben",
        card_mode: "Kártya megjelenítési mód",
        card_mode_pro: "Pro (teljes vezérlő)",
        card_mode_family: "Családi (kerek érintős termosztát, fali tabletre)",
        card_mode_kids: "Gyerek (egyszerű, színes csúszka + szülői zár és PIN)",
        room_filter: "Megjelenített helyiségek (üres = összes)",
        room_filter_all: "Ha egyiket sem pipálod be, minden helyiség látszik.",
        section_order_title: "Blokkok sorrendje (Pro mód)",
        section_order_reset: "Alap sorrend",
        sec_controls: "Üzemmódváltó és Boost",
        sec_schedule: "Aktív órarend és évszak",
        sec_eco_pump: "Szivattyú Eco modul",
        sec_telemetry: "Telemetria csempék",
        sec_rooms: "Helyiségek",
        sec_standalone: "További hőleadók",
        sec_aux_heaters: "Elektromos & Gázkonvektor vezérlők",
      },
      family: {
        ok: "Pont jó",
        priming_now: "Előmelegítés…",
        waiting_heat: "Fűtésre vár",
        heating_now: "Fűtés folyamatban",
        cooling_now: "Hűtés folyamatban",
        passive_now: "Passzív átfolyás",
        inertia_now: "Utóhő (tehetetlenség)",
        valve_closed_now: "Szelep zárva",
        manual_until: "Kézi · {min}p múlva visszaáll",
        target_lbl: "Célhőmérséklet",
        simple_heat: "Fűtés",
        simple_cool: "Hűtés",
        simple_auto: "Auto",
        simple_comfort: "Komfort",
        friendly_pv: "Most a napelemről fűtenek a klímák",
        friendly_battery: "Most az akkumulátorról fűtenek a klímák",
        friendly_buffer: "A fás puffer melegíti a házat",
        friendly_comfort: "Kényelmi fűtés aktív",
        friendly_cooling: "Nyári hűtés aktív",
        friendly_standby: "Minden szoba kellemes hőmérsékletű",
        friendly_paused: "A fűtésvezérlés jelenleg szünetel",
        friendly_boost: "Gyorsfűtés / Boost aktív",
      },
      kids: {
        locked: "Szülői zár aktív",
        unlocked: "Állítható ({min}° – {max}°)",
        pin_unlocked: "PIN feloldva · {min}p",
        pin_unlock_btn: "PIN feloldás",
        pin_lock_btn: "Zárolás",
        pin_title: "Add meg a szülői PIN kódot",
        pin_wrong: "Hibás PIN kód!",
        pin_cancel: "Mégse",
        locked_hint: "Csak Anya vagy Apa tudja feloldani",
        mood_heating: "Melegszik a szoba!",
        mood_cooling: "Hűsöl a szoba!",
        mood_chilly: "Kicsit hűvös van",
        mood_warm: "Jó meleg van",
        mood_comfy: "Szuper kellemes!",
        target_lbl: "Kért hőfok",
        no_rooms: "Nincs kiválasztott szoba",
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
      aux_heaters_title: "Electric & Gas Convector Quick Control",
      btn_turn_on: "ON",
      btn_turn_off: "OFF",
      frost_only_badge: "Frost-only",
      frost_min_badge: "Frost: Stage 1",
      frost_excl_badge: "Frost OFF",
      standby: "Standby",
      off: "Off",
      manual_short: "Manual",
      hybrid_short: "Hybrid",
      heating: "Heating",
      cooling: "Cooling",
      passive_flow: "Passive flow",
      thermal_inertia: "Thermal inertia",
      valve_closed: "Valve closed",
      active: "Active",
      idle: "Standby",
      min_short: "m",
      open_dial_tip: "Tap to open circular thermostat dial",
      modes: {
        pure_pv: "Pure Solar PV",
        pure_pv_heating: "Pure Solar PV",
        battery_ac: "Battery AC Heating",
        battery_heating: "Battery AC Heating",
        fancoil_buffer: "Wood / Buffer Heating",
        fancoil_heating: "Wood / Buffer Heating",
        a2w_heating: "A2W Heat Pump",
        a2w_pv_buffer: "A2W PV Buffer Charge",
        a2w_pv_buffer_heating: "A2W PV Buffer Charge",
        gas_heating: "Gas Boiler Heating",
        gas_convector_heating: "Gas Convector Heating",
        direct_electric_heating: "Direct Electric (SCOP 1)",
        cooling_pv: "Solar PV Cooling",
        cooling_battery: "Battery Cooling",
        cooling_ac: "AC Cooling",
        cooling_a2w: "Hydronic Cooling",
        away_eco: "Away Eco",
        away_eco_heating: "Away Eco",
        bivalent_comfort: "Bivalent Comfort",
        bivalent_comfort_heating: "Bivalent Comfort",
        min_temp_fallback: "Min Temp Fallback",
        min_temp_fallback_heating: "Min Temp Fallback",
        standby: "Standby",
        paused: "Paused",
        summer_standby: "Summer Standby",
        frost_only: "Frost Protection",
        frost_protection_only: "Frost Protection",
        sensor_fault: "Sensor Fault",
        buffer_overheat: "Buffer Overheat",
        buffer_overheat_cooling: "Buffer Overheat",
        boost: "Boost Heating",
        boost_heating: "Boost Heating",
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
        manual_comfort: "Comfort mode active",
        selected_schedule_template: "Custom 24h template active",
      },
      eco: {
        title: "Pump Eco Mode",
        badge_on: "Eco ON",
        badge_off: "Eco OFF",
        badge_standby: "Eco standby",
        badge_preheat: "Eco preheat",
        badge_overrun: "Eco overrun",
        mode_auto: "Auto",
        mode_manual: "Manual",
        preheat_lbl: "Pre-circulation",
        computed_lbl: "Computed",
        learning_lbl: "Adaptive 72h",
        learning_ready: "Adaptive · 72h: {samples} · k={k}",
        learning_collecting: "Collecting ({samples}/3 samples)",
        learning_measuring: "Measuring warm-up…",
        last_warmup: "Last warm-up",
        next_heat: "Next heating",
        next_heat_none: "None in next 60m",
        saved_lbl: "Saved pump runtime",
        saved_today: "Today",
        saved_total: "Total",
        demand_rooms: "Active demand",
        reset_btn: "Reset learning",
        states: {
          disabled: "Disabled",
          eco_standby: "Eco standby (pump parked)",
          active_demand: "Active heating demand",
          preheat: "Pre-circulation running",
          pipe_priming: "Pipe priming (backup active)",
          overrun: "Post-heating overrun ({min}m)",
          min_off_hold: "Anti-short-cycle hold ({min}m)",
          buffer_cold: "Buffer cold (< min)",
          depletion_latch: "Buffer depleted (awaiting recharge)",
          solar_paused: "Solar / AC priority",
          bypass_safety: "Safety override",
          inactive: "Inactive",
        },
      },
      active_schedule: "Active schedule",
      normal_schedule: "Normal schedule",
      season_winter: "Winter",
      season_summer: "Summer",
      editor: {
        title: "Card title (optional)",
        title_placeholder: "Hybrid Heating",
        compact: "Compact layout (mobile / family view)",
        show_header: "Show card header (title, mode & panel button)",
        show_eco_badge: "Show Pump Eco status badge in header",
        show_controls: "Show mode selector & Boost bar",
        show_eco_pump: "Show Pump Eco controls, learning & monitoring section",
        show_schedule_selector: "Show active heating schedule (template) & season selector",
        show_telemetry: "Show buffer, solar PV, battery & temp tiles",
        show_rooms: "Show interactive room cards",
        show_sliders: "Show temperature slider under buttons",
        show_standalone: "Show unassigned standalone emitters",
        show_aux_heaters: "Direct electric & gas convector manual switches / stages",
        show_panel_link: "Show \"Full Panel\" button in header",
        card_mode: "Card display mode",
        card_mode_pro: "Pro (full engineering view)",
        card_mode_family: "Family (circular touch thermostat, wall tablet)",
        card_mode_kids: "Kids (simple colorful slider + parental lock & PIN)",
        room_filter: "Visible rooms (none checked = all rooms)",
        room_filter_all: "Leave all unchecked to show every room.",
        section_order_title: "Section order (Pro mode)",
        section_order_reset: "Reset order",
        sec_controls: "Mode bar & Boost",
        sec_schedule: "Active schedule & season",
        sec_eco_pump: "Pump Eco module",
        sec_telemetry: "Telemetry tiles",
        sec_rooms: "Rooms",
        sec_standalone: "Standalone emitters",
        sec_aux_heaters: "Electric & Gas Convector Controls",
      },
      family: {
        ok: "Just right",
        priming_now: "Priming pipes…",
        waiting_heat: "Waiting for heat",
        heating_now: "Heating now",
        cooling_now: "Cooling now",
        passive_now: "Passive flow",
        inertia_now: "Thermal inertia",
        valve_closed_now: "Valve closed",
        manual_until: "Manual · resets in {min}m",
        target_lbl: "Target",
        simple_heat: "Heat",
        simple_cool: "Cool",
        simple_auto: "Auto",
        simple_comfort: "Comfort",
        friendly_pv: "Solar panels are heating the home",
        friendly_battery: "Home battery is running the heating",
        friendly_buffer: "Buffer tank is heating the rooms",
        friendly_comfort: "Comfort heating is active",
        friendly_cooling: "Summer cooling is active",
        friendly_standby: "Every room is comfortable",
        friendly_paused: "Heating control is paused",
        friendly_boost: "Quick Boost is running",
      },
      kids: {
        locked: "Parent lock active",
        unlocked: "Adjustable ({min}° – {max}°)",
        pin_unlocked: "PIN unlocked · {min}m",
        pin_unlock_btn: "Unlock with PIN",
        pin_lock_btn: "Lock",
        pin_title: "Enter Parent PIN",
        pin_wrong: "Incorrect PIN!",
        pin_cancel: "Cancel",
        locked_hint: "Only Mom or Dad can unlock this",
        mood_heating: "Warming up!",
        mood_cooling: "Cooling down!",
        mood_chilly: "A bit chilly",
        mood_warm: "Nice and warm",
        mood_comfy: "Just right!",
        target_lbl: "Wanted temp",
        no_rooms: "No room selected",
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

  function clampHalf(val, minV, maxV) {
    const snapped = Math.round(Number(val) * 2) / 2;
    return Math.min(maxV, Math.max(minV, snapped));
  }

  const DEFAULT_SECTION_ORDER = ["controls", "schedule", "eco_pump", "telemetry", "rooms", "aux_heaters", "standalone"];
  const CARD_MODES = ["pro", "family", "kids"];

  function normalizeSectionOrder(raw) {
    const valid = Array.isArray(raw) ? raw.filter((s) => DEFAULT_SECTION_ORDER.includes(s)) : [];
    const seen = [];
    for (const s of valid) {
      if (!seen.includes(s)) seen.push(s);
    }
    for (const s of DEFAULT_SECTION_ORDER) {
      if (!seen.includes(s)) seen.push(s);
    }
    return seen;
  }

  function polarToCartesian(cx, cy, r, angleDeg) {
    const rad = (angleDeg * Math.PI) / 180;
    return {
      x: cx + r * Math.cos(rad),
      y: cy + r * Math.sin(rad),
    };
  }

  function describeDialArc(cx, cy, r, startDeg, endDeg) {
    const sweep = Math.max(0.5, endDeg - startDeg);
    const start = polarToCartesian(cx, cy, r, startDeg);
    const end = polarToCartesian(cx, cy, r, startDeg + sweep);
    const largeArc = sweep > 180 ? 1 : 0;
    return `M ${start.x.toFixed(2)} ${start.y.toFixed(2)} A ${r} ${r} 0 ${largeArc} 1 ${end.x.toFixed(2)} ${end.y.toFixed(2)}`;
  }

  function dialTempToAngle(temp, minT, maxT) {
    const frac = maxT > minT ? Math.max(0, Math.min(1, (temp - minT) / (maxT - minT))) : 0.5;
    return 135 + frac * 270;
  }

  function pointerToDialTemp(clientX, clientY, svgEl, minT, maxT) {
    const rect = svgEl.getBoundingClientRect();
    const cx = rect.left + rect.width / 2;
    const cy = rect.top + rect.height / 2;
    const dx = clientX - cx;
    const dy = clientY - cy;
    const ang = ((Math.atan2(dy, dx) * 180) / Math.PI + 360) % 360;
    let rel = (ang - 135 + 360) % 360;
    if (rel > 270) {
      rel = rel > 315 ? 0 : 270;
    }
    const frac = rel / 270;
    return clampHalf(minT + frac * (maxT - minT), minT, maxT);
  }

  function modeTheme(mode) {
    switch (mode) {
      case "fancoil_buffer":
      case "fancoil_heating":
        return { accent: "#ef6c00", bg: "rgba(239, 108, 0, 0.16)", icon: "🔥" };
      case "pure_pv":
      case "pure_pv_heating":
      case "a2w_pv_buffer":
      case "a2w_pv_buffer_heating":
      case "cooling_pv":
        return { accent: "#f9a825", bg: "rgba(249, 168, 37, 0.18)", icon: "☀" };
      case "battery_ac":
      case "battery_heating":
      case "cooling_battery":
        return { accent: "#2e7d32", bg: "rgba(46, 125, 50, 0.18)", icon: "🔋" };
      case "bivalent_comfort":
      case "bivalent_comfort_heating":
      case "min_temp_fallback":
      case "min_temp_fallback_heating":
      case "a2w_heating":
        return { accent: "#0288d1", bg: "rgba(2, 136, 209, 0.16)", icon: "♨" };
      case "gas_heating":
      case "gas_convector_heating":
        return { accent: "#d84315", bg: "rgba(216, 67, 21, 0.16)", icon: "🔥" };
      case "direct_electric_heating":
        return { accent: "#f59e0b", bg: "rgba(245, 158, 11, 0.16)", icon: "⚡" };
      case "cooling_ac":
      case "cooling_a2w":
        return { accent: "#00acc1", bg: "rgba(0, 172, 193, 0.18)", icon: "❄" };
      case "boost":
      case "boost_heating":
        return { accent: "#e53935", bg: "rgba(229, 57, 53, 0.18)", icon: "🚀" };
      case "buffer_overheat":
      case "buffer_overheat_cooling":
      case "frost_only":
      case "frost_protection_only":
      case "sensor_fault":
        return { accent: "#c62828", bg: "rgba(198, 40, 40, 0.22)", icon: "⚠" };
      case "away_eco":
      case "away_eco_heating":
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
      this._pollTimer = null;
      this._lastEntitySig = "";
      this._pendingTargets = {};
      this._debounceTimers = {};
      this._inFlightTargets = {};
      this._commitSeq = {};
      this._draggingKey = null;
      this._holdTimeout = null;
      this._holdInterval = null;
      this._deferredFetch = false;
      this._pinModalOpen = false;
      this._pinBuffer = "";
      this._pinError = "";
    }

    static getConfigElement() {
      return document.createElement("hybrid-heating-card-editor");
    }

    static getStubConfig() {
      return {
        card_mode: "pro",
        title: "",
        compact: false,
        show_header: true,
        show_eco_badge: true,
        show_controls: true,
        show_eco_pump: false,
        show_schedule_selector: true,
        show_telemetry: true,
        show_rooms: true,
        show_sliders: true,
        show_standalone: true,
        show_panel_link: true,
        room_ids: [],
        section_order: [...DEFAULT_SECTION_ORDER],
      };
    }

    setConfig(config) {
      const merged = {
        card_mode: "pro",
        title: "",
        compact: false,
        show_header: true,
        show_eco_badge: true,
        show_controls: true,
        show_eco_pump: false,
        show_schedule_selector: true,
        show_telemetry: true,
        show_rooms: true,
        show_sliders: true,
        show_standalone: true,
        show_panel_link: true,
        room_ids: [],
        section_order: [...DEFAULT_SECTION_ORDER],
        ...(config || {}),
      };
      if (!CARD_MODES.includes(merged.card_mode)) merged.card_mode = "pro";
      merged.room_ids = Array.isArray(merged.room_ids) ? merged.room_ids.filter(Boolean) : [];
      merged.section_order = normalizeSectionOrder(merged.section_order);
      this._config = merged;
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
        min_columns: 6,
        rows: "auto",
        min_rows: 3,
      };
    }

    _isInteracting() {
      return Boolean(
        this._draggingKey
        || this._pinModalOpen
        || Object.keys(this._debounceTimers).length > 0
        || Object.keys(this._inFlightTargets).length > 0
      );
    }

    set hass(hass) {
      const first = !this._hass;
      this._hass = hass;
      if (!hass) return;

      let sig = "";
      for (const [eid, st] of Object.entries(hass.states || {})) {
        if (eid.includes("hybrid_heating") && (eid.startsWith("sensor.") || eid.startsWith("select.") || eid.startsWith("switch."))) {
          sig += `${eid}:${st.state}:${st.last_updated}|`;
        }
      }

      // Live 0ms signature for tracked room devices (hvac_action/state/temp) & room thermometers!
      let liveSig = "";
      const payloadSt = this._payload?.status;
      if (payloadSt && hass.states) {
        for (const eid of Object.keys(payloadSt.devices || {})) {
          const dst = hass.states[eid];
          if (dst) {
            liveSig += `${eid}:${dst.state}:${dst.attributes?.hvac_action ?? ""}:${dst.attributes?.temperature ?? ""}|`;
          }
        }
        for (const rm of Object.values(payloadSt.rooms || {})) {
          if (rm.room_temp_sensor && hass.states[rm.room_temp_sensor]) {
            liveSig += `${rm.room_temp_sensor}:${hass.states[rm.room_temp_sensor].state}|`;
          }
          if (rm.room_humidity_sensor && hass.states[rm.room_humidity_sensor]) {
            liveSig += `${rm.room_humidity_sensor}:${hass.states[rm.room_humidity_sensor].state}|`;
          }
        }
      }

      if (first) {
        this._lastEntitySig = sig;
        this._lastLiveSig = liveSig;
        this._fetchState();
      } else if (sig && sig !== this._lastEntitySig) {
        this._lastEntitySig = sig;
        this._lastLiveSig = liveSig;
        if (this._isInteracting()) {
          this._deferredFetch = true;
        } else {
          this._fetchState();
        }
      } else if (liveSig && liveSig !== this._lastLiveSig) {
        this._lastLiveSig = liveSig;
        if (!this._isInteracting()) {
          this._render();
        }
      }
    }

    connectedCallback() {
      this._render();
      if (this._hass && !this._payload) {
        this._fetchState();
      }
      this._pollTimer = setInterval(() => {
        if (this._hass && !document.hidden && !this._isInteracting()) {
          this._fetchState();
        }
      }, 10000);
    }

    disconnectedCallback() {
      if (this._pollTimer) {
        clearInterval(this._pollTimer);
        this._pollTimer = null;
      }
      this._stopHold();
      for (const t of Object.values(this._debounceTimers)) {
        clearTimeout(t);
      }
      this._debounceTimers = {};
    }

    _stopHold() {
      if (this._holdTimeout) {
        clearTimeout(this._holdTimeout);
        this._holdTimeout = null;
      }
      if (this._holdInterval) {
        clearInterval(this._holdInterval);
        this._holdInterval = null;
      }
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

    _isKidsMode() {
      return (this._config?.card_mode || "pro") === "kids";
    }

    _isKidsLocked() {
      if (!this._isKidsMode()) return false;
      const kc = this._payload?.status?.kids_control || {};
      return !Boolean(kc.unlocked ?? (kc.enabled || kc.pin_unlocked));
    }

    async _submitKidsPin() {
      if (!this._hass || !this._pinBuffer) return;
      try {
        const res = await this._hass.callWS({
          type: "hybrid_heating/action",
          ...(this._payload?.entry_id ? { entry_id: this._payload.entry_id } : {}),
          action: "unlock_kids_pin",
          pin: this._pinBuffer,
        });
        if (this._payload && res?.status) {
          this._payload = { ...this._payload, status: res.status };
        }
        this._pinModalOpen = false;
        this._pinBuffer = "";
        this._pinError = "";
        this._render();
      } catch (err) {
        this._pinBuffer = "";
        this._pinError = this._t("kids.pin_wrong");
        this._render();
      }
    }

    _getTempBounds(currentVal) {
      if (this._isKidsMode()) {
        const kc = this._payload?.status?.kids_control || {};
        const lo = Number(kc.min_temp ?? 19.5);
        const hi = Number(kc.max_temp ?? 23.0);
        return { minT: lo, maxT: Math.max(lo + 0.5, hi) };
      }
      const cfgMin = Number(this._payload?.override_min_temp);
      const cfgMax = Number(this._payload?.override_max_temp);
      let minT = Number.isFinite(cfgMin) ? cfgMin : 16.0;
      let maxT = Number.isFinite(cfgMax) ? cfgMax : 28.0;
      if (maxT <= minT + 1.0) {
        minT = 16.0;
        maxT = 28.0;
      }
      const cur = Number(currentVal);
      if (Number.isFinite(cur)) {
        minT = Math.min(minT, Math.floor(cur));
        maxT = Math.max(maxT, Math.ceil(cur));
      }
      return { minT: Math.max(16.0, minT), maxT: Math.min(30.0, maxT) };
    }

    _getCurrentTarget(scope, id) {
      const key = `${scope}:${id}`;
      if (this._pendingTargets[key] !== undefined) {
        return this._pendingTargets[key];
      }
      if (scope === "room") {
        const rm = this._payload?.status?.rooms?.[id];
        return rm?.effective_target ?? 21.0;
      }
      const d = this._payload?.status?.devices?.[id];
      return d?.manual_override_temp ?? d?.target_temp ?? d?.schedule_temp ?? 21.0;
    }

    _findClimateEntityForDial(scope, id) {
      if (scope === "device") return id;
      for (const [eid, st] of Object.entries(this._hass?.states || {})) {
        if (eid.startsWith("climate.") && st.attributes?.room_id === id) {
          return eid;
        }
      }
      return null;
    }

    _openMoreInfo(entityId) {
      if (!entityId) return;
      this.dispatchEvent(new CustomEvent("hass-more-info", {
        detail: { entityId },
        bubbles: true,
        composed: true,
      }));
    }

    async _fetchState() {
      if (!this._hass) return;
      try {
        const res = await this._hass.callWS({
          type: "hybrid_heating/get_card_state",
          ...(this._config.entry_id ? { entry_id: this._config.entry_id } : {}),
        });
        if (this._isInteracting()) {
          this._deferredFetch = true;
          return;
        }
        this._payload = res;
        this._error = "";
        this._render();
      } catch (err) {
        try {
          const res = await this._hass.callWS({
            type: "hybrid_heating/get_state",
            ...(this._config.entry_id ? { entry_id: this._config.entry_id } : {}),
          });
          if (this._isInteracting()) {
            this._deferredFetch = true;
            return;
          }
          const tplMap = res.schedule?.templates || {};
          const tplNames = Object.values(tplMap).map((t) => t?.name).filter(Boolean);
          this._payload = {
            entry_id: res.entry_id,
            version: res.version,
            panel_url: "/hybrid-heating",
            boost_delta_temp: res.config?.boost_delta_temp ?? 2.0,
            boost_cool_delta_temp: res.config?.boost_cool_delta_temp ?? 1.0,
            override_min_temp: res.config?.manual_override_min_temp ?? 16.0,
            override_max_temp: res.config?.manual_override_max_temp ?? 30.0,
            schedule_templates: ["normal_schedule", ...tplNames],
            selected_schedule_template: res.status?.selected_template || "normal_schedule",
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

    async _callAction(action, extra = {}, { silentRender = false } = {}) {
      if (!this._hass) return null;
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
        if (!silentRender && !this._isInteracting()) {
          this._render();
        }
        return res;
      } catch (err) {
        console.error("HybridHeatingCard action failed:", action, err);
        if (!silentRender && !this._isInteracting()) {
          this._render();
        }
        return null;
      }
    }

    // Updates ONLY the affected target readout & slider in-place (ZERO innerHTML rebuild, 0ms tap latency!)
    _updateTargetInPlace(scope, id, val, isPending) {
      const key = `${scope}:${id}`;
      const r = this.shadowRoot;
      if (!r) return;
      const valEl = r.querySelector(`[data-val-key="${CSS.escape(key)}"]`);
      if (valEl) {
        valEl.textContent = fmtTemp(val);
        valEl.classList.toggle("pending", Boolean(isPending));
      }
      const sliderEl = r.querySelector(`[data-slider-key="${CSS.escape(key)}"]`);
      if (sliderEl) {
        const minV = parseFloat(sliderEl.min) || 16.0;
        const maxV = parseFloat(sliderEl.max) || 28.0;
        if (!this._isKidsMode()) {
          if (val < minV) sliderEl.min = String(Math.floor(val));
          if (val > maxV) sliderEl.max = String(Math.ceil(val));
        }
        sliderEl.value = String(val);
        const effMin = parseFloat(sliderEl.min);
        const effMax = parseFloat(sliderEl.max);
        const pct = effMax > effMin ? Math.max(0, Math.min(100, ((val - effMin) / (effMax - effMin)) * 100)) : 50;
        sliderEl.style.setProperty("--pct", `${pct}%`);
        sliderEl.classList.toggle("pending", Boolean(isPending));
      }
      // Family mode: update 270° circular SVG touch dial in-place (60fps, zero DOM rebuild!)
      const dialEl = r.querySelector(`[data-dial-key="${CSS.escape(key)}"]`);
      if (dialEl) {
        const minV = parseFloat(dialEl.dataset.dialMin) || 18.0;
        const maxV = parseFloat(dialEl.dataset.dialMax) || 26.0;
        const endDeg = dialTempToAngle(val, minV, maxV);
        const arcEl = dialEl.querySelector("[data-dial-arc]");
        if (arcEl) arcEl.setAttribute("d", describeDialArc(110, 110, 84, 135, endDeg));
        const thumbEl = dialEl.querySelector("[data-dial-thumb]");
        if (thumbEl) {
          const pt = polarToCartesian(110, 110, 84, endDeg);
          thumbEl.setAttribute("cx", pt.x.toFixed(2));
          thumbEl.setAttribute("cy", pt.y.toFixed(2));
        }
      }
    }

    async _commitTarget(scope, id, commitVal, seq) {
      const key = `${scope}:${id}`;
      this._inFlightTargets[key] = seq;
      try {
        if (scope === "room") {
          const extra = { room_id: id, temp: commitVal };
          if (this._isKidsMode()) extra.source = "kids";
          await this._callAction("set_room_override", extra, { silentRender: true });
        } else {
          await this._callAction("set_device_override", { entity_id: id, temp: commitVal }, { silentRender: true });
        }
      } finally {
        // Only clear pending & re-render if NO newer tap/drag happened while this request was in flight!
        if (this._commitSeq[key] === seq) {
          delete this._inFlightTargets[key];
          if (!this._debounceTimers[key] && this._draggingKey !== key) {
            delete this._pendingTargets[key];
          }
        }
        if (!this._isInteracting()) {
          if (this._deferredFetch) {
            this._deferredFetch = false;
            this._fetchState();
          } else {
            this._render();
          }
        }
      }
    }

    _scheduleCommit(scope, id, nextVal, delayMs) {
      const key = `${scope}:${id}`;
      const seq = (this._commitSeq[key] || 0) + 1;
      this._commitSeq[key] = seq;
      this._pendingTargets[key] = nextVal;
      this._updateTargetInPlace(scope, id, nextVal, true);

      if (this._debounceTimers[key]) {
        clearTimeout(this._debounceTimers[key]);
        delete this._debounceTimers[key];
      }

      if (delayMs <= 0) {
        this._commitTarget(scope, id, nextVal, seq);
      } else {
        this._debounceTimers[key] = setTimeout(() => {
          delete this._debounceTimers[key];
          if (this._commitSeq[key] === seq) {
            this._commitTarget(scope, id, this._pendingTargets[key], seq);
          }
        }, delayMs);
      }
    }

    _stepTarget(scope, id, delta) {
      if (this._isKidsLocked()) return;
      const cur = this._getCurrentTarget(scope, id);
      const { minT, maxT } = this._getTempBounds(cur);
      const next = clampHalf(cur + delta, minT, maxT);
      // 650ms debounce batches rapid 4x–8x taps cleanly into ONE backend request without DOM rebuild!
      this._scheduleCommit(scope, id, next, 650);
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
      const showSliders = cfg.show_sliders !== false;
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
      const boostCoolDelta = this._payload.boost_cool_delta_temp ?? 1.0;
      const isCoolingBoost = Boolean(st.cooling_mode_active || controlMode === "cooling" || (this._payload.active_season || st.season_profile) === "summer");
      const eco = st.pump_eco || {};
      const ecoEnabled = Boolean(eco.enabled);
      const ecoState = eco.state || (ecoEnabled ? "active_demand" : "disabled");
      const ecoMode = eco.mode || "auto";
      const ecoPreheatManual = Number(eco.preheat_min ?? 10);
      const ecoPreheatCalc = Number(eco.calculated_preheat_min ?? ecoPreheatManual);
      const ecoSamples = Number(eco.learned_samples ?? 0);
      const ecoProgressPct = Math.min(100, Math.round((ecoSamples / 3) * 100));
      const ecoBadgeText = !ecoEnabled
        ? this._t("eco.badge_off")
        : ecoState === "eco_standby"
        ? this._t("eco.badge_standby")
        : ecoState === "preheat"
        ? this._t("eco.badge_preheat")
        : ecoState === "overrun"
        ? this._t("eco.badge_overrun")
        : this._t("eco.badge_on");
      const ecoBadgeCls = !ecoEnabled ? "" : ecoState === "preheat" ? "preheat" : "on";
      const ecoStatePillCls = ecoState === "eco_standby" ? "standby" : ecoState === "preheat" ? "preheat" : ecoState === "active_demand" ? "demand" : "";
      const ecoStateText = this._t(`eco.states.${ecoState}`, {
        min: ecoState === "overrun" ? (eco.overrun_rem_min || 0) : (eco.min_off_rem_min || 0),
      });
      const fmtDur = (m) => {
        const mins = Math.max(0, Number(m || 0));
        if (mins >= 60) {
          const h = Math.floor(mins / 60);
          const rem = mins % 60;
          return `${h}h ${rem}${this._t("min_short")}`;
        }
        return `${mins}${this._t("min_short")}`;
      };
      const scheduleTemplates = Array.isArray(this._payload.schedule_templates) && this._payload.schedule_templates.length
        ? this._payload.schedule_templates
        : ["normal_schedule"];
      const selectedTemplateOpt = this._payload.selected_schedule_template || "normal_schedule";
      const isCustomTemplate = selectedTemplateOpt !== "normal_schedule" && selectedTemplateOpt !== "__normal_schedule__";
      const activeSeason = this._payload.active_season || st.season_profile || "winter";

      const cardMode = CARD_MODES.includes(cfg.card_mode) ? cfg.card_mode : "pro";
      const liveStates = this._hass?.states || {};
      // Overlay real-time hass.states onto devices & rooms for 0ms visual sync with native HA thermostats!
      const devicesObj = {};
      for (const [eid, rawDev] of Object.entries(st.devices || {})) {
        const dst = liveStates[eid];
        if (dst && dst.state !== "unavailable" && dst.state !== "unknown") {
          const isSw = eid.startsWith("switch.") || eid.startsWith("input_boolean.");
          const rawLiveHeat = isSw
            ? dst.state === "on"
            : ("hvac_action" in (dst.attributes || {}) ? dst.attributes.hvac_action === "heating" : (dst.state === "heat" || dst.state === "heat_cool" || dst.state === "auto"));
          const liveHeat = (rawDev.type === "fancoil")
            ? (rawDev.hydronic_valve_closed
                ? false
                : ((rawDev.emitter_type && rawDev.emitter_type !== "fancoil") ? (rawLiveHeat || Boolean(rawDev.hydronic_flow_open)) : rawLiveHeat))
            : rawLiveHeat;
          const liveCool = isSw
            ? false
            : ("hvac_action" in (dst.attributes || {}) ? dst.attributes.hvac_action === "cooling" : dst.state === "cool");
          devicesObj[eid] = {
            ...rawDev,
            hvac_mode: dst.state,
            active_heating: liveHeat,
            active_cooling: liveCool,
            current_target: dst.attributes?.temperature !== undefined ? dst.attributes.temperature : rawDev.current_target,
          };
        } else {
          devicesObj[eid] = rawDev;
        }
      }
      const roomsObj = {};
      for (const [rid, rawRm] of Object.entries(st.rooms || {})) {
        const rDevs = rawRm.devices || [];
        let liveTemp = rawRm.room_temp;
        if (rawRm.room_temp_sensor && liveStates[rawRm.room_temp_sensor]) {
          const parsedT = parseFloat(liveStates[rawRm.room_temp_sensor].state);
          if (Number.isFinite(parsedT)) liveTemp = Math.round(parsedT * 10) / 10;
        }
        let liveHum = rawRm.room_humidity;
        if (rawRm.room_humidity_sensor && liveStates[rawRm.room_humidity_sensor]) {
          const parsedH = parseFloat(liveStates[rawRm.room_humidity_sensor].state);
          if (Number.isFinite(parsedH)) liveHum = Math.round(parsedH);
        }
        const liveRoomHeat = rDevs.length
          ? (rDevs.some((d) => devicesObj[d]?.active_heating) || Boolean(rawRm.passive_gas_active))
          : Boolean(rawRm.active_heating);
        const liveRoomCool = rDevs.length
          ? rDevs.some((d) => devicesObj[d]?.active_cooling)
          : Boolean(rawRm.active_cooling);
        roomsObj[rid] = {
          ...rawRm,
          room_temp: liveTemp,
          room_humidity: liveHum,
          active_heating: liveRoomHeat,
          active_cooling: liveRoomCool,
        };
      }
      const allRooms = Object.values(roomsObj);
      const roomFilter = Array.isArray(cfg.room_ids) && cfg.room_ids.length ? cfg.room_ids : null;
      const rooms = roomFilter ? allRooms.filter((rm) => roomFilter.includes(rm.id)) : allRooms;
      const roomDevIds = new Set(rooms.flatMap((r) => r.devices || []));
      const standaloneDevs = Object.entries(devicesObj)
        .filter(([eid, d]) => d.enabled && !roomDevIds.has(eid) && d.type !== "direct_electric" && d.type !== "gas_convector")
        .map(([eid, d]) => ({ entity_id: eid, ...d }));
      const auxHeaters = Object.entries(devicesObj)
        .filter(([, d]) => d.enabled && (d.type === "direct_electric" || d.type === "gas_convector"))
        .map(([eid, d]) => ({ entity_id: eid, ...d }));

      const alerts = [];
      if (st.dry_run) alerts.push({ cls: "warn", text: `🧪 ${this._t("dry_run")}` });
      if (st.sensor_fault) alerts.push({ cls: "err", text: `⚠ ${this._t("sensor_fault")}` });
      if (st.buffer_overheat) alerts.push({ cls: "err", text: `🔥 ${this._t("overheat_alert")}` });
      if (st.frost_any_active) alerts.push({ cls: "err", text: `❄ ${this._t("frost_alert")}` });
      if (st.dew_point_guard_active) alerts.push({ cls: "info", text: `💧 ${this._t("dew_guard")}` });
      if (st.fire_reminder_active) alerts.push({ cls: "warn", text: `🪵 ${this._t("fire_reminder")}` });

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
        const battChg = Boolean(st.battery_charging || st.battery_state === "charging");
        const battDis = Boolean(!battChg && (st.battery_state === "discharging" || st.battery_heating_active));
        const battW = (st.battery_power_watts !== null && st.battery_power_watts !== undefined)
          ? Math.round(Number(st.battery_power_watts))
          : null;
        const barColor = battChg ? "#22c55e" : (soc === null ? "#757575" : soc >= 50 ? "#2e7d32" : soc >= 25 ? "#f9a825" : "#c62828");
        const pwrBadge = (battChg && battW != null && battW > 0)
          ? `<div style="font-size:11px;font-weight:700;color:#22c55e;margin-top:2px">⚡ +${Math.abs(battW)} W</div>`
          : (battDis && battW != null && Math.abs(battW) >= 50)
            ? `<div style="font-size:11px;font-weight:700;color:#0288d1;margin-top:2px">🔋 −${Math.abs(battW)} W</div>`
            : "";
        tiles.push({
          icon: battChg ? "⚡" : "🔋",
          label: this._t("battery"),
          value: soc !== null ? `${soc.toFixed(0)}%` : "—",
          subHtml: (soc !== null
            ? `<div class="soc-bar${battChg ? " charging" : ""}" style="--soc:${soc}%"><div class="soc-fill" style="width:${soc}%;background:${barColor}"></div>${battChg ? `<div class="soc-charge-wave"></div>` : ""}</div>`
            : "") + pwrBadge,
          active: Boolean(st.battery_heating_active || battChg),
          accent: battChg ? "#22c55e" : "#2e7d32",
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

      const renderTempControl = (scope, id, tgt, stateCls) => {
        const key = `${scope}:${id}`;
        const isPending = this._pendingTargets[key] !== undefined;
        const { minT, maxT } = this._getTempBounds(tgt);
        const pct = maxT > minT ? Math.max(0, Math.min(100, ((tgt - minT) / (maxT - minT)) * 100)) : 50;
        const dialEntity = this._findClimateEntityForDial(scope, id);
        const accent = stateCls === "cooling" ? "#00acc1" : stateCls === "heating" ? "#ef6c00" : "var(--primary-color, #03a9f4)";
        return `
          <div class="temp-ctrl">
            <div class="stepper">
              <button type="button" class="step-btn" data-step-scope="${scope}" data-step-id="${esc(id)}" data-step-delta="-0.5" aria-label="-0.5">−</button>
              <button type="button" class="step-val-btn ${isPending ? "pending" : ""}" data-val-key="${esc(key)}" ${dialEntity ? `data-dial-entity="${esc(dialEntity)}" title="${esc(this._t("open_dial_tip"))}"` : ""}>${fmtTemp(tgt)}</button>
              <button type="button" class="step-btn" data-step-scope="${scope}" data-step-id="${esc(id)}" data-step-delta="0.5" aria-label="+0.5">+</button>
            </div>
            ${showSliders ? `
              <div class="slider-row">
                <span class="slider-bound">${minT.toFixed(0)}°</span>
                <input
                  type="range"
                  class="temp-slider ${isPending ? "pending" : ""}"
                  data-slider-scope="${scope}"
                  data-slider-id="${esc(id)}"
                  data-slider-key="${esc(key)}"
                  min="${minT}"
                  max="${maxT}"
                  step="0.5"
                  value="${tgt}"
                  style="--pct:${pct}%;--slider-accent:${accent}"
                >
                <span class="slider-bound">${maxT.toFixed(0)}°</span>
              </div>
            ` : ""}
          </div>
        `;
      };

      const friendlyStatus = (() => {
        if (mode === "paused") return this._t("family.friendly_paused");
        if (mode === "boost" || mode === "boost_heating") return this._t("family.friendly_boost");
        if (mode.startsWith("cooling_")) return this._t("family.friendly_cooling");
        if (mode === "pure_pv" || mode === "pure_pv_heating" || mode === "a2w_pv_buffer" || mode === "a2w_pv_buffer_heating") return this._t("family.friendly_pv");
        if (mode === "battery_ac" || mode === "battery_heating") return this._t("family.friendly_battery");
        if (mode === "fancoil_buffer" || mode === "fancoil_heating") return this._t("family.friendly_buffer");
        if (mode === "bivalent_comfort" || mode === "bivalent_comfort_heating" || mode === "a2w_heating" || mode === "gas_heating") return this._t("family.friendly_comfort");
        return this._t("family.friendly_standby");
      })();

      if (cardMode === "family") {
        root.innerHTML = `
          <style>
            :host { display: block; }
            * { box-sizing: border-box; }
            ha-card {
              padding: ${compact ? "12px" : "16px"};
              color: var(--primary-text-color, #e5e7eb);
              font-family: var(--paper-font-body1_-_font-family, Roboto, sans-serif);
            }
            .fam-hdr {
              display: flex; align-items: center; justify-content: space-between; gap: 10px;
              margin-bottom: 14px; flex-wrap: wrap;
            }
            .fam-hdr-left { display: flex; align-items: center; gap: 10px; min-width: 0; }
            .fam-orb {
              width: 40px; height: 40px; border-radius: 50%; flex-shrink: 0;
              display: flex; align-items: center; justify-content: center; font-size: 20px;
              background: ${theme.bg}; border: 1.5px solid ${theme.accent};
            }
            .fam-title { font-size: 17px; font-weight: 700; line-height: 1.2; }
            .fam-sub { font-size: 13px; color: var(--secondary-text-color, #aaa); margin-top: 2px; }
            .fam-modes {
              display: flex; gap: 4px; padding: 3px; border-radius: 12px;
              background: var(--secondary-background-color, rgba(128,128,128,0.12));
              border: 1px solid var(--divider-color, rgba(128,128,128,0.22));
            }
            .fam-mode-btn {
              border: none; background: transparent; color: var(--secondary-text-color, #aaa);
              padding: 7px 13px; border-radius: 9px; font-size: 13px; font-weight: 700; cursor: pointer;
            }
            .fam-mode-btn.active { background: var(--primary-color, #03a9f4); color: #fff; }
            .fam-mode-btn.active-cool { background: #00acc1; color: #fff; }
            .fam-grid {
              display: grid;
              grid-template-columns: repeat(auto-fit, minmax(${compact ? "210px" : "245px"}, 1fr));
              gap: 14px;
            }
            .fam-room {
              padding: 14px; border-radius: 18px;
              background: var(--secondary-background-color, rgba(128,128,128,0.09));
              border: 1.5px solid var(--divider-color, rgba(128,128,128,0.22));
              display: flex; flex-direction: column; align-items: center; gap: 8px;
              transition: border-color 0.2s ease, background 0.2s ease;
            }
            .fam-room.heating {
              border-color: rgba(239, 108, 0, 0.65);
              background: linear-gradient(180deg, rgba(239,108,0,0.11), rgba(128,128,128,0.06));
            }
            .fam-room.cooling {
              border-color: rgba(0, 172, 193, 0.65);
              background: linear-gradient(180deg, rgba(0,172,193,0.11), rgba(128,128,128,0.06));
            }
            .fam-room-head {
              width: 100%; display: flex; align-items: center; justify-content: space-between; gap: 6px;
            }
            .fam-room-name { font-size: 16px; font-weight: 700; }
            .fam-pill {
              font-size: 11px; font-weight: 700; padding: 3px 9px; border-radius: 999px;
              background: rgba(76, 175, 80, 0.18); color: #81c784; white-space: nowrap;
            }
            .fam-pill.heat { background: rgba(239, 108, 0, 0.22); color: #ffb74d; }
            .fam-pill.passive { background: rgba(217, 119, 6, 0.16); color: #fbbf24; border: 1px dashed rgba(245, 158, 11, 0.45); }
            .fam-pill.cool { background: rgba(0, 172, 193, 0.22); color: #4dd0e1; }
            .dial-wrap {
              position: relative; width: ${compact ? "190px" : "216px"}; height: ${compact ? "190px" : "216px"};
              user-select: none; -webkit-user-select: none; touch-action: none;
            }
            .dial-svg { width: 100%; height: 100%; overflow: visible; cursor: pointer; touch-action: none; }
            .dial-track { fill: none; stroke: rgba(128,128,128,0.22); stroke-width: 14; stroke-linecap: round; }
            .dial-arc { fill: none; stroke-width: 14; stroke-linecap: round; transition: stroke 0.2s ease; }
            .dial-thumb {
              fill: #fff; stroke-width: 4; cursor: grab;
              filter: drop-shadow(0 2px 5px rgba(0,0,0,0.45));
            }
            .dial-cur-dot { fill: var(--primary-text-color, #fff); opacity: 0.72; }
            .dial-center {
              position: absolute; inset: 0; pointer-events: none;
              display: flex; flex-direction: column; align-items: center; justify-content: center;
              padding-bottom: 8px;
            }
            .dial-cur-temp { font-size: ${compact ? "30px" : "34px"}; font-weight: 800; line-height: 1.05; letter-spacing: -0.5px; }
            .dial-hum { font-size: 12px; color: var(--secondary-text-color, #aaa); margin-top: 2px; }
            .dial-tgt-box { margin-top: 6px; display: flex; flex-direction: column; align-items: center; }
            .dial-tgt-lbl { font-size: 10px; font-weight: 700; text-transform: uppercase; letter-spacing: 0.5px; color: var(--secondary-text-color, #999); }
            .dial-tgt-val {
              font-size: 19px; font-weight: 800; color: var(--primary-color, #03a9f4);
              font-variant-numeric: tabular-nums; transition: color 0.12s ease;
            }
            .dial-tgt-val.pending { color: #ff9800; }
            .dial-step-row {
              position: absolute; bottom: 4px; left: 50%; transform: translateX(-50%);
              display: flex; gap: 22px; pointer-events: auto;
            }
            .dial-step-btn {
              width: 40px; height: 40px; border-radius: 50%;
              border: 1.5px solid var(--divider-color, rgba(128,128,128,0.35));
              background: var(--ha-card-background, rgba(30,30,30,0.85));
              color: var(--primary-text-color, #fff);
              font-size: 22px; font-weight: 700; line-height: 1; cursor: pointer;
              display: flex; align-items: center; justify-content: center;
              touch-action: manipulation; user-select: none;
            }
            .dial-step-btn:active { transform: scale(0.92); background: rgba(128,128,128,0.3); }
            .fam-actions {
              width: 100%; display: flex; align-items: center; justify-content: center; gap: 8px; flex-wrap: wrap; margin-top: 2px;
            }
            .fam-boost-btn {
              border: 1px solid var(--divider-color, rgba(128,128,128,0.32));
              background: var(--ha-card-background, rgba(0,0,0,0.16));
              color: var(--primary-text-color, #eee);
              border-radius: 999px; padding: 6px 14px; font-size: 12px; font-weight: 700; cursor: pointer;
            }
            .fam-boost-btn.on { background: #e53935; border-color: #e53935; color: #fff; }
            .fam-boost-btn.on.cool { background: #00acc1; border-color: #00acc1; color: #fff; }
            .fam-ov-btn {
              border: none; border-radius: 999px; padding: 5px 12px;
              font-size: 11px; font-weight: 700; cursor: pointer;
              background: rgba(239, 108, 0, 0.22); color: #ffb74d;
            }
          </style>

          <ha-card>
            ${cfg.show_header !== false ? `
              <div class="fam-hdr">
                <div class="fam-hdr-left">
                  <div class="fam-orb">${theme.icon}</div>
                  <div>
                    <div class="fam-title">${esc(title)}</div>
                    <div class="fam-sub">${esc(friendlyStatus)}</div>
                  </div>
                </div>
                ${cfg.show_controls !== false ? `
                  <div class="fam-modes">
                    <button type="button" class="fam-mode-btn ${controlMode === "automatic" ? "active" : ""}" data-ctrl-mode="automatic">${esc(this._t("family.simple_auto"))}</button>
                    <button type="button" class="fam-mode-btn ${controlMode === "comfort" ? "active" : ""}" data-ctrl-mode="comfort">${esc(this._t("family.simple_comfort"))}</button>
                    <button type="button" class="fam-mode-btn ${controlMode === "cooling" ? "active-cool" : ""}" data-ctrl-mode="cooling">❄ ${esc(this._t("family.simple_cool"))}</button>
                  </div>
                ` : ""}
              </div>
            ` : ""}

            <div class="fam-grid">
              ${rooms.map((rm) => {
                const key = `room:${rm.id}`;
                const tgt = this._pendingTargets[key] !== undefined ? this._pendingTargets[key] : (rm.effective_target ?? 21.0);
                const isPending = this._pendingTargets[key] !== undefined;
                const { minT, maxT } = this._getTempBounds(tgt);
                const stateCls = rm.active_heating ? "heating" : rm.active_cooling ? "cooling" : "";
                const arcColor = rm.active_heating ? "#ef6c00" : rm.active_cooling ? "#00acc1" : "#26a69a";
                const endDeg = dialTempToAngle(tgt, minT, maxT);
                const thumbPt = polarToCartesian(110, 110, 84, endDeg);
                const trackPath = describeDialArc(110, 110, 84, 135, 405);
                const activePath = describeDialArc(110, 110, 84, 135, endDeg);
                const curDotPt = rm.room_temp !== null && rm.room_temp !== undefined
                  ? polarToCartesian(110, 110, 84, dialTempToAngle(rm.room_temp, minT, maxT))
                  : null;
                const roomLaggingHeat = (
                  !st.cooling_mode_active
                  && st.automation_enabled !== false
                  && rm.hvac_mode !== "off"
                  && rm.room_temp !== null && rm.room_temp !== undefined
                  && Number(tgt) - Number(rm.room_temp) >= 0.4
                );
                const statusPill = rm.active_heating
                  ? `<span class="fam-pill heat">🔥 ${esc(this._t("family.heating_now"))}</span>`
                  : rm.active_cooling
                  ? `<span class="fam-pill cool">❄ ${esc(this._t("family.cooling_now"))}</span>`
                  : (roomLaggingHeat && st.hydronic_priming)
                  ? `<span class="fam-pill heat">⏳ ${esc(this._t("family.priming_now"))}</span>`
                  : roomLaggingHeat
                  ? `<span class="fam-pill heat">⏳ ${esc(this._t("family.waiting_heat"))}</span>`
                  : rm.thermal_state === "passive_flow"
                  ? `<span class="fam-pill passive">~ ${esc(this._t("family.passive_now"))}</span>`
                  : rm.thermal_state === "inertia"
                  ? `<span class="fam-pill passive">〰 ${esc(this._t("family.inertia_now"))}</span>`
                  : rm.thermal_state === "valve_closed"
                  ? `<span class="fam-pill">⊗ ${esc(this._t("family.valve_closed_now"))}</span>`
                  : `<span class="fam-pill">✓ ${esc(this._t("family.ok"))}</span>`;
                return `
                  <div class="fam-room ${stateCls}">
                    <div class="fam-room-head">
                      <span class="fam-room-name">${esc(rm.name)}</span>
                      ${statusPill}
                    </div>
                    <div class="dial-wrap">
                      <svg class="dial-svg" viewBox="0 0 220 220" data-dial-key="${esc(key)}" data-dial-room="${esc(rm.id)}" data-dial-min="${minT}" data-dial-max="${maxT}">
                        <path class="dial-track" d="${trackPath}" />
                        <path class="dial-arc" data-dial-arc d="${activePath}" stroke="${arcColor}" />
                        ${curDotPt ? `<circle class="dial-cur-dot" cx="${curDotPt.x.toFixed(2)}" cy="${curDotPt.y.toFixed(2)}" r="4.5" />` : ""}
                        <circle class="dial-thumb" data-dial-thumb cx="${thumbPt.x.toFixed(2)}" cy="${thumbPt.y.toFixed(2)}" r="11" stroke="${arcColor}" />
                      </svg>
                      <div class="dial-center">
                        <div class="dial-cur-temp">${fmtTemp(rm.room_temp)}</div>
                        ${rm.room_humidity !== null && rm.room_humidity !== undefined ? `<div class="dial-hum">💧 ${Math.round(rm.room_humidity)}%</div>` : ""}
                        <div class="dial-tgt-box">
                          <span class="dial-tgt-lbl">${esc(this._t("family.target_lbl"))}</span>
                          <span class="dial-tgt-val ${isPending ? "pending" : ""}" data-val-key="${esc(key)}">${fmtTemp(tgt)}</span>
                        </div>
                      </div>
                      <div class="dial-step-row">
                        <button type="button" class="dial-step-btn" data-step-scope="room" data-step-id="${esc(rm.id)}" data-step-delta="-0.5" aria-label="-0.5">−</button>
                        <button type="button" class="dial-step-btn" data-step-scope="room" data-step-id="${esc(rm.id)}" data-step-delta="0.5" aria-label="+0.5">+</button>
                      </div>
                    </div>
                    <div class="fam-actions">
                      <button type="button" class="fam-boost-btn ${rm.room_boost_active ? `on ${(rm.boost_delta ?? 0) < 0 || isCoolingBoost ? "cool" : ""}` : ""}" data-room-boost="${esc(rm.id)}" data-room-boost-on="${rm.room_boost_active ? "1" : "0"}">
                        🚀 ${rm.room_boost_active
                          ? `${(rm.boost_delta ?? (isCoolingBoost ? -boostCoolDelta : boostDelta)) > 0 ? "+" : ""}${rm.boost_delta ?? (isCoolingBoost ? -boostCoolDelta : boostDelta)}° · ${rm.boost_remaining_min || 0}${esc(this._t("min_short"))} ×`
                          : `${esc(this._t("boost_btn"))} ${isCoolingBoost ? `−${boostCoolDelta}°` : `+${boostDelta}°`}`}
                      </button>
                      ${rm.manual_override_active ? `
                        <button type="button" class="fam-ov-btn" data-clr-room-ov="${esc(rm.id)}">
                          ${esc(this._t("family.manual_until", { min: rm.manual_override_remaining_min || 0 }))} ×
                        </button>
                      ` : ""}
                    </div>
                  </div>
                `;
              }).join("")}
            </div>
          </ha-card>
        `;
        this._bindEvents();
        return;
      }

      if (cardMode === "kids") {
        const kc = st.kids_control || {};
        const kidsSwitchOn = Boolean(kc.enabled);
        const kidsPinConfigured = Boolean(kc.pin_configured);
        const kidsPinUnlocked = Boolean(kc.pin_unlocked);
        const kidsUnlocked = Boolean(kc.unlocked ?? (kidsSwitchOn || kidsPinUnlocked));
        const kMin = Number(kc.min_temp ?? 19.5);
        const kMax = Math.max(kMin + 0.5, Number(kc.max_temp ?? 23.0));
        const pinDots = "•".repeat(this._pinBuffer.length) || "— — — —";

        root.innerHTML = `
          <style>
            :host { display: block; }
            * { box-sizing: border-box; }
            ha-card {
              padding: ${compact ? "14px" : "18px"};
              color: var(--primary-text-color, #e5e7eb);
              font-family: var(--paper-font-body1_-_font-family, Roboto, sans-serif);
            }
            .kids-grid { display: flex; flex-direction: column; gap: 14px; }
            .kids-card {
              padding: 18px; border-radius: 22px;
              border: 2px solid var(--divider-color, rgba(128,128,128,0.28));
              background: linear-gradient(145deg, rgba(46,125,50,0.16), rgba(3,169,244,0.08));
              display: flex; flex-direction: column; gap: 14px;
            }
            .kids-card.heating {
              border-color: rgba(255, 152, 0, 0.72);
              background: linear-gradient(145deg, rgba(255,152,0,0.22), rgba(239,108,0,0.08));
            }
            .kids-card.cooling {
              border-color: rgba(0, 188, 212, 0.72);
              background: linear-gradient(145deg, rgba(0,188,212,0.22), rgba(3,169,244,0.08));
            }
            .kids-card.chilly {
              border-color: rgba(66, 165, 245, 0.7);
              background: linear-gradient(145deg, rgba(66,165,245,0.20), rgba(30,136,229,0.07));
            }
            .kids-top { display: flex; align-items: center; justify-content: space-between; gap: 12px; }
            .kids-left { display: flex; align-items: center; gap: 14px; }
            .kids-emoji {
              width: 64px; height: 64px; border-radius: 20px; flex-shrink: 0;
              display: flex; align-items: center; justify-content: center; font-size: 36px;
              background: rgba(255,255,255,0.12); box-shadow: inset 0 0 0 1px rgba(255,255,255,0.18);
            }
            .kids-name { font-size: 20px; font-weight: 800; }
            .kids-mood { font-size: 14px; font-weight: 600; color: var(--secondary-text-color, #ccc); margin-top: 2px; }
            .kids-temp-big { font-size: 40px; font-weight: 900; line-height: 1; font-variant-numeric: tabular-nums; }
            .kids-lock-bar {
              display: flex; align-items: center; justify-content: space-between; gap: 8px; flex-wrap: wrap;
              padding: 8px 12px; border-radius: 12px; font-size: 13px; font-weight: 700;
              background: rgba(128,128,128,0.18); color: var(--secondary-text-color, #ccc);
            }
            .kids-lock-bar.unlocked { background: rgba(76, 175, 80, 0.22); color: #a5d6a7; }
            .kids-pin-btn {
              border: 1px solid rgba(255,255,255,0.28); background: rgba(255,255,255,0.12);
              color: var(--primary-text-color, #fff); border-radius: 999px;
              padding: 5px 12px; font-size: 12px; font-weight: 700; cursor: pointer;
            }
            .kids-pin-btn:active { transform: scale(0.95); }
            .pin-pad-box {
              padding: 14px; border-radius: 16px;
              background: var(--ha-card-background, rgba(15,15,20,0.88));
              border: 1.5px solid var(--primary-color, #03a9f4);
              display: flex; flex-direction: column; align-items: center; gap: 10px;
            }
            .pin-title { font-size: 14px; font-weight: 700; }
            .pin-dots {
              font-size: 26px; letter-spacing: 8px; font-weight: 800; min-height: 34px;
              padding: 4px 16px; border-radius: 10px; background: rgba(128,128,128,0.18);
            }
            .pin-err { font-size: 12px; font-weight: 700; color: #ef5350; min-height: 16px; }
            .pin-keys {
              display: grid; grid-template-columns: repeat(3, 64px); gap: 8px; justify-content: center;
            }
            .pin-key {
              height: 50px; border-radius: 12px; border: 1px solid var(--divider-color, rgba(128,128,128,0.32));
              background: var(--secondary-background-color, rgba(128,128,128,0.18));
              color: var(--primary-text-color, #fff); font-size: 20px; font-weight: 800; cursor: pointer;
              touch-action: manipulation; user-select: none;
            }
            .pin-key:active { transform: scale(0.94); background: rgba(128,128,128,0.35); }
            .pin-key.ok { background: #2e7d32; border-color: #2e7d32; color: #fff; }
            .pin-key.bk { background: rgba(239, 108, 0, 0.28); border-color: rgba(239,108,0,0.5); }
            .kids-ctrl {
              display: flex; flex-direction: column; gap: 12px;
              padding: 14px; border-radius: 16px;
              background: var(--ha-card-background, rgba(0,0,0,0.18));
              border: 1px solid var(--divider-color, rgba(128,128,128,0.2));
              transition: opacity 0.2s ease;
            }
            .kids-ctrl.locked { opacity: 0.52; pointer-events: none; }
            .kids-step-row { display: flex; align-items: center; justify-content: space-between; gap: 12px; }
            .kids-btn {
              width: 56px; height: 56px; border-radius: 50%; border: none;
              font-size: 28px; font-weight: 900; cursor: pointer; color: #fff;
              display: flex; align-items: center; justify-content: center;
              touch-action: manipulation; user-select: none;
              box-shadow: 0 3px 8px rgba(0,0,0,0.3);
            }
            .kids-btn.minus { background: linear-gradient(135deg, #29b6f6, #0288d1); }
            .kids-btn.plus { background: linear-gradient(135deg, #ffa726, #ef6c00); }
            .kids-btn:active { transform: scale(0.93); }
            .kids-tgt-wrap { display: flex; flex-direction: column; align-items: center; }
            .kids-tgt-lbl { font-size: 11px; font-weight: 700; text-transform: uppercase; letter-spacing: 0.5px; color: var(--secondary-text-color, #aaa); }
            .kids-tgt-val { font-size: 28px; font-weight: 900; font-variant-numeric: tabular-nums; }
            .kids-tgt-val.pending { color: #ff9800; }
            .kids-slider-row { display: flex; align-items: center; gap: 10px; }
            .kids-bound { font-size: 13px; font-weight: 800; color: var(--secondary-text-color, #bbb); min-width: 36px; text-align: center; }
            .kids-slider {
              -webkit-appearance: none; appearance: none; flex: 1; height: 16px; border-radius: 999px;
              outline: none; cursor: pointer; touch-action: pan-y;
              background: linear-gradient(to right, #29b6f6 0%, #66bb6a 50%, #ff9800 100%);
            }
            .kids-slider::-webkit-slider-thumb {
              -webkit-appearance: none; appearance: none; width: 32px; height: 32px; border-radius: 50%;
              background: #fff; border: 4px solid #ff9800; box-shadow: 0 2px 8px rgba(0,0,0,0.45);
            }
            .kids-slider::-moz-range-thumb {
              width: 32px; height: 32px; border-radius: 50%;
              background: #fff; border: 4px solid #ff9800; box-shadow: 0 2px 8px rgba(0,0,0,0.45);
            }
          </style>

          <ha-card>
            ${rooms.length ? `
              <div class="kids-grid">
                ${this._pinModalOpen && !kidsUnlocked ? `
                  <div class="pin-pad-box">
                    <div class="pin-title">🔑 ${esc(this._t("kids.pin_title"))}</div>
                    <div class="pin-dots" id="pin-dots">${esc(pinDots)}</div>
                    <div class="pin-err">${esc(this._pinError || "")}</div>
                    <div class="pin-keys">
                      ${["1","2","3","4","5","6","7","8","9"].map((d) => `<button type="button" class="pin-key" data-pin-digit="${d}">${d}</button>`).join("")}
                      <button type="button" class="pin-key bk" id="btn-pin-bk">⌫</button>
                      <button type="button" class="pin-key" data-pin-digit="0">0</button>
                      <button type="button" class="pin-key ok" id="btn-pin-ok">✓</button>
                    </div>
                    <button type="button" class="kids-pin-btn" id="btn-pin-cancel">${esc(this._t("kids.pin_cancel"))}</button>
                  </div>
                ` : ""}
                ${rooms.map((rm) => {
                  const key = `room:${rm.id}`;
                  const rawTgt = this._pendingTargets[key] !== undefined ? this._pendingTargets[key] : (rm.effective_target ?? 21.0);
                  const tgt = clampHalf(rawTgt, kMin, kMax);
                  const isPending = this._pendingTargets[key] !== undefined;
                  const rt = rm.room_temp;
                  let moodCls = "";
                  let emoji = "😊";
                  let moodText = this._t("kids.mood_comfy");
                  if (rm.active_heating) {
                    moodCls = "heating"; emoji = "🔥"; moodText = this._t("kids.mood_heating");
                  } else if (rm.active_cooling) {
                    moodCls = "cooling"; emoji = "❄️"; moodText = this._t("kids.mood_cooling");
                  } else if (rt !== null && rt !== undefined && rt < 19.5) {
                    moodCls = "chilly"; emoji = "🧣"; moodText = this._t("kids.mood_chilly");
                  } else if (rt !== null && rt !== undefined && rt >= 23.5) {
                    moodCls = "heating"; emoji = "☀️"; moodText = this._t("kids.mood_warm");
                  }
                  const pct = Math.max(0, Math.min(100, ((tgt - kMin) / (kMax - kMin)) * 100));
                  const lockLabel = kidsSwitchOn
                    ? `🔓 ${this._t("kids.unlocked", { min: kMin.toFixed(1), max: kMax.toFixed(1) })}`
                    : kidsPinUnlocked
                    ? `🔓 ${this._t("kids.pin_unlocked", { min: kc.pin_unlock_remaining_min || 1 })}`
                    : `🔒 ${this._t("kids.locked")}`;
                  return `
                    <div class="kids-card ${moodCls}">
                      <div class="kids-top">
                        <div class="kids-left">
                          <div class="kids-emoji">${emoji}</div>
                          <div>
                            <div class="kids-name">${esc(rm.name)}</div>
                            <div class="kids-mood">${esc(moodText)}</div>
                          </div>
                        </div>
                        <div class="kids-temp-big">${fmtTemp(rt)}</div>
                      </div>

                      <div class="kids-lock-bar ${kidsUnlocked ? "unlocked" : ""}">
                        <span>${esc(lockLabel)}</span>
                        ${!kidsUnlocked && kidsPinConfigured ? `
                          <button type="button" class="kids-pin-btn" data-open-pin="1">🔑 ${esc(this._t("kids.pin_unlock_btn"))}</button>
                        ` : kidsPinUnlocked && !kidsSwitchOn ? `
                          <button type="button" class="kids-pin-btn" data-lock-pin="1">🔒 ${esc(this._t("kids.pin_lock_btn"))}</button>
                        ` : !kidsUnlocked ? `
                          <span style="font-weight:500;opacity:0.85">${esc(this._t("kids.locked_hint"))}</span>
                        ` : ""}
                      </div>

                      <div class="kids-ctrl ${kidsUnlocked ? "" : "locked"}">
                        <div class="kids-step-row">
                          <button type="button" class="kids-btn minus" ${kidsUnlocked ? "" : "disabled"} data-step-scope="room" data-step-id="${esc(rm.id)}" data-step-delta="-0.5" aria-label="-0.5">−</button>
                          <div class="kids-tgt-wrap">
                            <span class="kids-tgt-lbl">${esc(this._t("kids.target_lbl"))}</span>
                            <span class="kids-tgt-val ${isPending ? "pending" : ""}" data-val-key="${esc(key)}">${fmtTemp(tgt)}</span>
                          </div>
                          <button type="button" class="kids-btn plus" ${kidsUnlocked ? "" : "disabled"} data-step-scope="room" data-step-id="${esc(rm.id)}" data-step-delta="0.5" aria-label="+0.5">+</button>
                        </div>
                        <div class="kids-slider-row">
                          <span class="kids-bound">${kMin.toFixed(1)}°</span>
                          <input
                            type="range"
                            class="kids-slider ${isPending ? "pending" : ""}"
                            min="${kMin}"
                            max="${kMax}"
                            step="0.5"
                            value="${tgt}"
                            ${kidsUnlocked ? "" : "disabled"}
                            style="--pct:${pct}%"
                            data-slider-scope="room"
                            data-slider-id="${esc(rm.id)}"
                            data-slider-key="${esc(key)}"
                          >
                          <span class="kids-bound">${kMax.toFixed(1)}°</span>
                        </div>
                      </div>
                    </div>
                  `;
                }).join("")}
              </div>
            ` : `<div style="padding:16px;text-align:center;opacity:0.75">${esc(this._t("kids.no_rooms"))}</div>`}
          </ha-card>
        `;
        this._bindEvents();
        return;
      }

      // PRO mode: assemble configurable section map so cfg.section_order controls exact block order!
      const sectionOrder = normalizeSectionOrder(cfg.section_order);
      const proSections = {
        controls: cfg.show_controls !== false ? `
            <div class="controls-row">
              <div class="seg-group">
                <button type="button" class="seg-btn ${controlMode === "automatic" ? "active" : ""}" data-ctrl-mode="automatic">${esc(this._t("mode_auto"))}</button>
                <button type="button" class="seg-btn ${controlMode === "comfort" ? "active" : ""}" data-ctrl-mode="comfort">${esc(this._t("mode_comfort"))}</button>
                <button type="button" class="seg-btn ${controlMode === "cooling" ? "active cool" : ""}" data-ctrl-mode="cooling">❄ ${esc(this._t("mode_cooling"))}</button>
                <button type="button" class="seg-btn ${controlMode === "paused" ? "active pause" : ""}" data-ctrl-mode="paused">${esc(this._t("mode_paused"))}</button>
              </div>
              <button type="button" class="act-pill ${st.boost_active ? `boost-on ${isCoolingBoost ? "cool" : ""}` : ""}" id="btn-boost">
                🚀 ${st.boost_active ? esc(this._t("boost_active", { min: st.boost_remaining_min || 0 })) : `${esc(this._t("boost_btn"))} ${isCoolingBoost ? `−${boostCoolDelta}°` : `+${boostDelta}°`}`}
              </button>
              ${(st.manual_override_count || 0) > 0 ? `
                <button type="button" class="act-pill ov-clear" id="btn-clear-all-ov">
                  ↺ ${esc(this._t("clear_overrides", { count: st.manual_override_count }))}
                </button>
              ` : ""}
            </div>
          ` : "",
        schedule: cfg.show_schedule_selector !== false ? `
            <div class="schedule-row">
              <div class="sched-select-wrap ${isCustomTemplate ? "custom-active" : ""}">
                <span class="sched-lbl">📅 ${esc(this._t("active_schedule"))}:</span>
                <select class="sched-select" id="sel-schedule-template">
                  ${scheduleTemplates.map((opt) => `
                    <option value="${esc(opt)}" ${opt === selectedTemplateOpt ? "selected" : ""}>
                      ${esc((opt === "normal_schedule" || opt === "__normal_schedule__") ? this._t("normal_schedule") : opt)}
                    </option>
                  `).join("")}
                </select>
              </div>
              <div class="season-seg">
                <button type="button" class="season-btn ${activeSeason === "winter" ? "active-winter" : ""}" data-season-val="winter">❄ ${esc(this._t("season_winter"))}</button>
                <button type="button" class="season-btn ${activeSeason === "summer" ? "active-summer" : ""}" data-season-val="summer">☀ ${esc(this._t("season_summer"))}</button>
              </div>
            </div>
          ` : "",
        eco_pump: cfg.show_eco_pump === true ? `
            <div class="eco-panel ${ecoEnabled ? "active" : ""}">
              <div class="eco-top">
                <div class="eco-title-wrap">
                  <span class="eco-title">🌿 ${esc(this._t("eco.title"))}</span>
                  <span class="eco-state-pill ${ecoStatePillCls}">${esc(ecoStateText)}</span>
                </div>
                <div class="eco-ctrls">
                  <button type="button" class="eco-toggle ${ecoEnabled ? "on" : ""}" id="btn-eco-enable">
                    ${ecoEnabled ? "● ON" : "○ OFF"}
                  </button>
                  <div class="eco-seg">
                    <button type="button" class="eco-seg-btn ${ecoMode === "auto" ? "active" : ""}" data-eco-mode="auto">${esc(this._t("eco.mode_auto"))}</button>
                    <button type="button" class="eco-seg-btn ${ecoMode === "manual" ? "active" : ""}" data-eco-mode="manual">${esc(this._t("eco.mode_manual"))}</button>
                  </div>
                </div>
              </div>

              <div class="eco-slider-box">
                <div class="eco-slider-head">
                  <span>⏱ ${esc(this._t("eco.preheat_lbl"))} (${ecoMode === "auto" ? esc(this._t("eco.mode_auto")) : esc(this._t("eco.mode_manual"))})</span>
                  <span id="eco-preheat-val">${ecoMode === "auto" ? `${esc(this._t("eco.computed_lbl"))}: ${ecoPreheatCalc}${esc(this._t("min_short"))} · ` : ""}${ecoPreheatManual}${esc(this._t("min_short"))}</span>
                </div>
                <div class="slider-row">
                  <span class="slider-bound">1${esc(this._t("min_short"))}</span>
                  <input
                    type="range"
                    class="temp-slider"
                    id="slider-eco-preheat"
                    min="1"
                    max="60"
                    step="1"
                    value="${ecoPreheatManual}"
                    style="--pct:${Math.round(((ecoPreheatManual - 1) / 59) * 100)}%;--slider-accent:#4caf50"
                  >
                  <span class="slider-bound">60${esc(this._t("min_short"))}</span>
                </div>
              </div>

              <div class="eco-grid">
                <div class="eco-stat">
                  <div class="eco-stat-lbl">🧠 ${esc(this._t("eco.learning_lbl"))}</div>
                  <div class="eco-stat-val">
                    ${eco.learning_active
                      ? esc(this._t("eco.learning_measuring"))
                      : eco.learning_ready
                      ? esc(this._t("eco.learning_ready", { samples: ecoSamples, k: eco.k_factor ?? 12.0 }))
                      : esc(this._t("eco.learning_collecting", { samples: ecoSamples }))}
                  </div>
                  <div class="eco-prog-bar"><div class="eco-prog-fill" style="width:${ecoProgressPct}%"></div></div>
                  ${`<div class="eco-stat-sub">${eco.last_warmup_min != null ? `${esc(this._t("eco.last_warmup"))}: ${eco.last_warmup_min}${esc(this._t("min_short"))}` : ""}${eco.outdoor_delta_t != null ? `${eco.last_warmup_min != null ? " · " : ""}ΔT ${Number(eco.outdoor_delta_t).toFixed(1)}°C` : ""}${eco.hx_drop_c != null ? ` · HX ${Number(eco.hx_drop_c).toFixed(1)}°C` : ""}</div>`}
                </div>

                <div class="eco-stat">
                  <div class="eco-stat-lbl">⏰ ${esc(this._t("eco.next_heat"))}</div>
                  <div class="eco-stat-val">
                    ${eco.next_heat_in_min !== null && eco.next_heat_in_min !== undefined
                      ? `${eco.next_heat_in_min}${esc(this._t("min_short"))}${eco.next_heat_label ? ` · ${esc(eco.next_heat_label)}` : ""}`
                      : esc(this._t("eco.next_heat_none"))}
                  </div>
                  <div class="eco-stat-sub">${esc(this._t("eco.demand_rooms"))}: ${eco.real_demand_count ?? 0} · ${st.pump_running ? esc(this._t("pump_on")) : esc(this._t("pump_off"))}</div>
                </div>

                <div class="eco-stat">
                  <div class="eco-stat-lbl">⚡ ${esc(this._t("eco.saved_lbl"))}</div>
                  <div class="eco-stat-val">${esc(this._t("eco.saved_today"))}: ${esc(fmtDur(eco.saved_min_today))}</div>
                  <div class="eco-stat-sub">${esc(this._t("eco.saved_total"))}: ${esc(fmtDur(eco.saved_min_total))}${(eco.saved_kwh_total > 0 || eco.saved_kwh_today > 0) ? ` · 🔥 ${Number(eco.saved_kwh_today || 0).toFixed(1)}/${Number(eco.saved_kwh_total || 0).toFixed(1)} kWh${eco.saved_buf_c_total != null ? ` (~${Number(eco.saved_buf_c_today || 0).toFixed(1)}/${Number(eco.saved_buf_c_total || 0).toFixed(1)}°C)` : ""}` : ""}</div>
                </div>

                <div class="eco-stat">
                  <div class="eco-stat-lbl">🌡 ${esc(this._t("buffer"))} / ${esc(this._t("return_short"))}</div>
                  <div class="eco-stat-val">${fmtTemp(st.buffer_temp)} / ${fmtTemp(st.return_temp)}</div>
                  <div class="eco-stat-sub">${st.buffer_rate_c_per_h ? `${st.buffer_rate_c_per_h > 0 ? "+" : ""}${st.buffer_rate_c_per_h}°/h · ` : ""}Min ${eco.min_run_min ?? 10}/${eco.min_off_min ?? 15}${esc(this._t("min_short"))}</div>
                </div>
              </div>

              <div class="eco-foot">
                <span>${esc(this._t("eco.computed_lbl"))}: <strong>${ecoPreheatCalc}${esc(this._t("min_short"))}</strong></span>
                <button type="button" class="icon-btn" id="btn-eco-reset" style="padding:4px 9px;font-size:11px">↺ ${esc(this._t("eco.reset_btn"))}</button>
              </div>
            </div>
          ` : "",
        telemetry: cfg.show_telemetry !== false && tiles.length ? `
            <div class="telemetry-grid">
              ${tiles.map((tl) => `
                <div class="tele-tile" style="${tl.active ? `border-color:${tl.accent}` : ""}">
                  <div class="tele-lbl"><span>${tl.icon}</span><span>${esc(tl.label)}</span></div>
                  <div class="tele-val">${tl.value}</div>
                  ${tl.subHtml ? tl.subHtml : (tl.sub ? `<div class="tele-sub">${esc(tl.sub)}</div>` : "")}
                </div>
              `).join("")}
            </div>
          ` : "",
        rooms: cfg.show_rooms !== false && rooms.length ? `
            <div class="sec-title">${esc(this._t("rooms_title"))}</div>
            <div class="rooms-grid">
              ${rooms.map((rm) => {
                const key = `room:${rm.id}`;
                const tgt = this._pendingTargets[key] !== undefined ? this._pendingTargets[key] : (rm.effective_target ?? 21.0);
                const stateCls = rm.active_heating ? "heating" : rm.active_cooling ? "cooling" : "";
                const srcNames = (rm.active_heat_source_names || []).join(", ");
                const srcChip = rm.active_heating
                  ? `<span class="src-chip heat">🔥 ${esc(srcNames || this._t("heating"))}</span>`
                  : rm.active_cooling
                  ? `<span class="src-chip cool">❄ ${esc(srcNames || this._t("cooling"))}</span>`
                  : rm.thermal_state === "passive_flow"
                  ? `<span class="src-chip passive">~ ${esc(this._t("passive_flow"))}</span>`
                  : rm.thermal_state === "inertia"
                  ? `<span class="src-chip passive">〰 ${esc(this._t("thermal_inertia"))}</span>`
                  : rm.thermal_state === "valve_closed"
                  ? `<span class="src-chip">⊗ ${esc(this._t("valve_closed"))}</span>`
                  : `<span class="src-chip">${esc(this._t("standby"))}</span>`;
                const betaSt = st.dc_inverter_beta || {};
                const betaDevsCard = betaSt.devices || {};
                const rmBetaChip = (() => {
                  if (!betaSt.enabled || (!betaSt.show_pct && !betaSt.show_watts)) return "";
                  const bl = (rm.devices || []).map((id) => betaDevsCard[id]).filter((b) => b && b.state !== "off");
                  if (!bl.length) return "";
                  const b = bl.find((x) => x.active_estimated) || bl[0];
                  if (b.state === "calibrating") return "";
                  const parts = [];
                  if (betaSt.show_pct) parts.push(`~${b.active_estimated ? (b.modulation_pct ?? 0) : 0}%`);
                  if (betaSt.show_watts && (b.active_estimated ? b.estimated_watts != null : b.raw_estimated_watts > 0)) {
                    parts.push(`~${Math.round(b.active_estimated ? b.estimated_watts : b.raw_estimated_watts)}W`);
                  }
                  if (!parts.length) return "";
                  return `<span class="src-chip" style="border:1px solid rgba(168,85,247,0.45);color:#c084fc">🧪 ${esc(parts.join(" · "))}</span>`;
                })();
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
                      ${rmBetaChip}
                      ${rm.mirror_mode === "follow_active" && (rm.hybrid_mirror_thermostats || []).length ? `<span class="src-chip hybrid">⇄ ${esc(this._t("hybrid_short"))}</span>` : ""}
                      <button type="button" class="room-boost-btn ${rm.room_boost_active ? `on ${(rm.boost_delta ?? 0) < 0 || isCoolingBoost ? "cool" : ""}` : ""}" data-room-boost="${esc(rm.id)}" data-room-boost-on="${rm.room_boost_active ? "1" : "0"}">
                        🚀 ${rm.room_boost_active
                          ? `${(rm.boost_delta ?? (isCoolingBoost ? -boostCoolDelta : boostDelta)) > 0 ? "+" : ""}${rm.boost_delta ?? (isCoolingBoost ? -boostCoolDelta : boostDelta)}° · ${rm.boost_remaining_min || 0}${esc(this._t("min_short"))} ×`
                          : `${esc(this._t("boost_btn"))} ${isCoolingBoost ? `−${boostCoolDelta}°` : `+${boostDelta}°`}`}
                      </button>
                      ${rm.manual_override_active ? `
                        <button type="button" class="ov-chip" data-clr-room-ov="${esc(rm.id)}">
                          ${esc(this._t("manual_short"))} · ${rm.manual_override_remaining_min || 0}${esc(this._t("min_short"))} ×
                        </button>
                      ` : ""}
                    </div>
                    ${renderTempControl("room", rm.id, tgt, stateCls)}
                  </div>
                `;
              }).join("")}
            </div>
          ` : "",
        aux_heaters: cfg.show_aux_heaters !== false && auxHeaters.length ? `
            <div class="sec-title" style="margin-top:12px">⚡ ${esc(this._t("aux_heaters_title"))}</div>
            <div class="standalone-list">
              ${auxHeaters.map((d) => {
                const key = `device:${d.entity_id}`;
                const tgt = this._pendingTargets[key] !== undefined
                  ? this._pendingTargets[key]
                  : (d.manual_override_temp ?? d.target_temp ?? d.schedule_temp ?? 21.0);
                const isOn = Boolean(d.active_heating || d.hvac_mode === "on" || d.hvac_mode === "heat" || d.hvac_mode === "heat_cool" || d.hvac_mode === "auto");
                const stateCls = isOn ? "heating" : "";
                const em = d.emitter_type || "";
                const icon = d.type === "gas_convector" ? "🔥" : (em === "infrared_panel" ? "🔆" : (em === "radiant_heater" ? "🟥" : (em === "fan_heater" ? "💨" : (em === "heating_film" ? "▤" : "⚡"))));
                const stages = Array.isArray(d.power_stages) ? d.power_stages : [];
                const activeStg = d.manual_override_stage_watts || d.active_stage_watts || (stages.length ? stages[stages.length - 1] : d.power_watts);
                const hasThermostat = Boolean(!d.is_switch_controlled || (d.room_temp !== null && d.room_temp !== undefined));
                return `
                  <div class="standalone-row ${stateCls}">
                    <div class="standalone-head">
                      <div style="min-width:0">
                        <div class="standalone-name">
                          ${icon} ${esc(d.friendly_name || d.entity_id)}
                          ${d.room_name ? `<span style="font-size:11px;font-weight:500;opacity:.7"> · ${esc(d.room_name)}</span>` : ""}
                        </div>
                        <div class="standalone-sub">
                          ${d.room_temp !== null && d.room_temp !== undefined ? `${fmtTemp(d.room_temp)} · ` : ""}
                          ${isOn ? esc(this._t("heating")) : esc(this._t("standby"))}
                          ${d.type === "direct_electric" && (d.live_power_watts || d.power_watts) ? ` · ${Math.round(isOn ? (d.live_power_watts || activeStg || d.power_watts) : d.power_watts)} W` : ""}
                          ${d.frost_only ? ` · ❄ ${esc(this._t("frost_only_badge"))}` : ""}${d.frost_behavior === "min_stage" ? ` · ${esc(this._t("frost_min_badge"))}` : d.frost_behavior === "exclude" ? ` · ${esc(this._t("frost_excl_badge"))}` : ""}
                        </div>
                      </div>
                      <div style="display:flex;align-items:center;gap:6px;flex-wrap:wrap">
                        ${d.manual_override_active ? `
                          <button type="button" class="ov-chip" data-clr-dev-ov="${esc(d.entity_id)}">
                            ${esc(this._t("manual_short"))} · ${d.manual_override_remaining_min || 0}${esc(this._t("min_short"))} ×
                          </button>
                        ` : ""}
                        <button type="button" class="aux-pwr-btn ${isOn ? "on" : ""}" data-aux-toggle="${esc(d.entity_id)}" data-aux-on="${isOn ? "1" : "0"}">
                          ⏻ ${esc(isOn ? this._t("btn_turn_on") : this._t("btn_turn_off"))}
                        </button>
                      </div>
                    </div>
                    ${stages.length > 1 ? `
                      <div class="aux-stages-row">
                        ${stages.map((w) => `
                          <button type="button" class="aux-stg-btn ${isOn && Number(activeStg) === Number(w) ? "active" : ""}" data-aux-stage-dev="${esc(d.entity_id)}" data-aux-stage-w="${w}">${w} W</button>
                        `).join("")}
                      </div>
                    ` : ""}
                    ${hasThermostat ? renderTempControl("device", d.entity_id, tgt, stateCls) : ""}
                  </div>
                `;
              }).join("")}
            </div>
          ` : "",
        standalone: cfg.show_standalone !== false && standaloneDevs.length ? `
            <div class="sec-title" style="margin-top:12px">${esc(this._t("standalone_title"))}</div>
            <div class="standalone-list">
              ${standaloneDevs.map((d) => {
                const key = `device:${d.entity_id}`;
                const tgt = this._pendingTargets[key] !== undefined
                  ? this._pendingTargets[key]
                  : (d.manual_override_temp ?? d.target_temp ?? d.schedule_temp ?? 21.0);
                const stateCls = d.active_heating ? "heating" : d.active_cooling ? "cooling" : "";
                const icon = d.type === "ac" ? "❄" : "🔥";
                return `
                  <div class="standalone-row ${stateCls}">
                    <div class="standalone-head">
                      <div>
                        <div class="standalone-name">${icon} ${esc(d.friendly_name || d.entity_id)}</div>
                        <div class="standalone-sub">
                          ${d.room_temp !== null && d.room_temp !== undefined ? `${fmtTemp(d.room_temp)} · ` : ""}
                          ${d.active_heating ? esc(this._t("heating")) : d.active_cooling ? esc(this._t("cooling")) : esc(this._t("standby"))}
                        </div>
                      </div>
                      ${d.manual_override_active ? `
                        <button type="button" class="ov-chip" data-clr-dev-ov="${esc(d.entity_id)}">
                          ${esc(this._t("manual_short"))} · ${d.manual_override_remaining_min || 0}${esc(this._t("min_short"))} ×
                        </button>
                      ` : ""}
                    </div>
                    ${renderTempControl("device", d.entity_id, tgt, stateCls)}
                  </div>
                `;
              }).join("")}
            </div>
          ` : "",
      };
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
          .eco-badge {
            font-size: 11px; font-weight: 700; padding: 2px 8px; border-radius: 999px;
            border: 1px solid rgba(128,128,128,0.3); background: rgba(128,128,128,0.16);
            color: var(--secondary-text-color, #aaa); white-space: nowrap;
            cursor: pointer; transition: filter 0.12s ease;
          }
          .eco-badge:hover { filter: brightness(1.18); }
          .eco-badge.on { background: rgba(46, 125, 50, 0.24); border-color: rgba(76, 175, 80, 0.65); color: #81c784; }
          .eco-badge.preheat { background: rgba(239, 108, 0, 0.25); border-color: rgba(255, 167, 38, 0.7); color: #ffb74d; }
          .eco-panel {
            padding: ${compact ? "10px 11px" : "12px 14px"};
            border-radius: 12px;
            background: var(--secondary-background-color, rgba(128,128,128,0.09));
            border: 1px solid var(--divider-color, rgba(128,128,128,0.22));
            margin-bottom: ${compact ? "10px" : "14px"};
            display: flex; flex-direction: column; gap: 10px;
          }
          .eco-panel.active {
            border-color: rgba(76, 175, 80, 0.55);
            background: linear-gradient(135deg, rgba(46,125,50,0.11), rgba(128,128,128,0.05));
          }
          .eco-top {
            display: flex; align-items: center; justify-content: space-between; gap: 8px; flex-wrap: wrap;
          }
          .eco-title-wrap { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; }
          .eco-title { font-size: 14px; font-weight: 700; }
          .eco-state-pill {
            font-size: 11px; font-weight: 700; padding: 2px 8px; border-radius: 999px;
            background: rgba(128,128,128,0.18); color: var(--secondary-text-color, #aaa);
          }
          .eco-state-pill.standby { background: rgba(46,125,50,0.24); color: #81c784; }
          .eco-state-pill.preheat { background: rgba(239,108,0,0.25); color: #ffb74d; }
          .eco-state-pill.demand { background: rgba(2,136,209,0.24); color: #4fc3f7; }
          .eco-ctrls { display: flex; align-items: center; gap: 6px; flex-wrap: wrap; }
          .eco-toggle {
            border: 1px solid var(--divider-color, rgba(128,128,128,0.3));
            background: rgba(128,128,128,0.14); color: var(--primary-text-color, #eee);
            border-radius: 9px; padding: 5px 11px; font-size: 12px; font-weight: 700; cursor: pointer;
          }
          .eco-toggle.on { background: #2e7d32; border-color: #2e7d32; color: #fff; }
          .eco-seg {
            display: flex; background: var(--ha-card-background, rgba(0,0,0,0.18));
            border: 1px solid var(--divider-color, rgba(128,128,128,0.22));
            border-radius: 9px; padding: 2px; gap: 2px;
          }
          .eco-seg-btn {
            border: none; background: transparent; color: var(--secondary-text-color, #aaa);
            padding: 4px 9px; border-radius: 7px; font-size: 12px; font-weight: 600; cursor: pointer;
          }
          .eco-seg-btn.active { background: var(--primary-color, #03a9f4); color: #fff; }
          .eco-slider-box {
            display: flex; flex-direction: column; gap: 4px;
            padding: 7px 10px; border-radius: 9px;
            background: var(--ha-card-background, rgba(0,0,0,0.15));
            border: 1px solid var(--divider-color, rgba(128,128,128,0.18));
          }
          .eco-slider-head {
            display: flex; justify-content: space-between; align-items: center; font-size: 12px; font-weight: 600;
          }
          .eco-grid {
            display: grid; grid-template-columns: repeat(auto-fit, minmax(130px, 1fr)); gap: 7px;
          }
          .eco-stat {
            padding: 7px 9px; border-radius: 9px;
            background: var(--ha-card-background, rgba(0,0,0,0.15));
            border: 1px solid var(--divider-color, rgba(128,128,128,0.16));
          }
          .eco-stat-lbl { font-size: 10px; font-weight: 700; text-transform: uppercase; letter-spacing: 0.4px; color: var(--secondary-text-color, #999); }
          .eco-stat-val { font-size: 13px; font-weight: 700; margin-top: 2px; }
          .eco-stat-sub { font-size: 11px; color: var(--secondary-text-color, #999); margin-top: 2px; }
          .eco-prog-bar {
            height: 5px; width: 100%; border-radius: 999px; overflow: hidden;
            background: rgba(128,128,128,0.22); margin-top: 5px;
          }
          .eco-prog-fill { height: 100%; border-radius: 999px; background: #4caf50; transition: width 0.3s ease; }
          .eco-foot { display: flex; justify-content: space-between; align-items: center; gap: 8px; flex-wrap: wrap; font-size: 11px; color: var(--secondary-text-color, #aaa); }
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
          .act-pill.boost-on.cool { background: #00acc1; border-color: #00acc1; color: #fff; }
          .room-boost-btn {
            display: inline-flex; align-items: center; gap: 3px;
            padding: 2px 8px; border-radius: 999px; font-size: 11px; font-weight: 700;
            border: 1px solid rgba(128,128,128,0.3);
            background: rgba(128,128,128,0.14); color: var(--primary-text-color, #eee);
            cursor: pointer; white-space: nowrap; transition: filter 0.12s ease;
          }
          .room-boost-btn:hover { filter: brightness(1.18); }
          .room-boost-btn.on { background: #e53935; border-color: #e53935; color: #fff; }
          .room-boost-btn.on.cool { background: #00acc1; border-color: #00acc1; color: #fff; }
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
            position: relative;
            height: 6px; width: 100%; border-radius: 999px; overflow: hidden;
            background: rgba(128,128,128,0.22); margin-top: 6px;
          }
          .soc-fill { position: relative; z-index: 2; height: 100%; border-radius: 999px; transition: width 0.3s ease; }
          .soc-charge-wave {
            position: absolute; top: 0; bottom: 0; left: 0; z-index: 1;
            width: var(--soc, 0%); border-radius: 999px;
            background: linear-gradient(90deg, #22c55e, #86efac);
            animation: hhSocCharge 2.1s ease-out infinite;
          }
          @keyframes hhSocCharge {
            0% { width: var(--soc, 0%); opacity: 0.78; }
            78% { width: 100%; opacity: 0.32; }
            100% { width: 100%; opacity: 0; }
          }

          .sec-title {
            font-size: 11px; font-weight: 700; text-transform: uppercase; letter-spacing: 0.5px;
            color: var(--secondary-text-color, #999); margin: 4px 0 8px 0;
          }
          .rooms-grid {
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(${compact ? "205px" : "235px"}, 1fr));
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
          .src-chip.passive { background: rgba(217,119,6,0.16); color: #fbbf24; border: 1px dashed rgba(245,158,11,0.45); }
          .src-chip.cool { background: rgba(0,172,193,0.22); color: #4dd0e1; }
          .src-chip.hybrid { background: rgba(106,27,154,0.22); color: #ce93d8; }
          .ov-chip {
            display: inline-flex; align-items: center; gap: 4px;
            padding: 2px 7px; border-radius: 999px; font-size: 11px; font-weight: 700;
            background: rgba(239,108,0,0.24); color: #ffb74d; border: none; cursor: pointer;
          }

          .temp-ctrl { display: flex; flex-direction: column; gap: 7px; width: 100%; }
          .stepper {
            display: flex; align-items: center; justify-content: space-between; gap: 4px;
            background: var(--ha-card-background, rgba(0,0,0,0.18));
            border: 1px solid var(--divider-color, rgba(128,128,128,0.22));
            border-radius: 10px; padding: 3px;
            user-select: none; -webkit-user-select: none;
          }
          .step-btn {
            width: 38px; height: 32px; border: none; border-radius: 8px;
            background: var(--secondary-background-color, rgba(128,128,128,0.16));
            color: var(--primary-text-color, #eee);
            font-size: 19px; font-weight: 700; line-height: 1; cursor: pointer;
            display: flex; align-items: center; justify-content: center;
            touch-action: manipulation; user-select: none;
            transition: background 0.1s ease, transform 0.08s ease;
          }
          .step-btn:hover { background: var(--primary-color, #03a9f4); color: #fff; }
          .step-btn:active { transform: scale(0.93); }
          .step-val-btn {
            flex: 1; border: none; background: transparent; color: var(--primary-text-color, #eee);
            font-size: 16px; font-weight: 700; text-align: center; padding: 4px 6px;
            border-radius: 8px; cursor: pointer; transition: color 0.12s ease, background 0.12s ease;
          }
          .step-val-btn:hover { background: rgba(128,128,128,0.14); }
          .step-val-btn.pending { color: var(--primary-color, #03a9f4); }

          .slider-row {
            display: flex; align-items: center; gap: 7px; padding: 0 2px;
          }
          .slider-bound {
            font-size: 10px; font-weight: 600; color: var(--secondary-text-color, #999);
            min-width: 20px; text-align: center; user-select: none;
          }
          .temp-slider {
            -webkit-appearance: none; appearance: none;
            flex: 1; height: 8px; border-radius: 999px; outline: none; cursor: pointer;
            background: linear-gradient(
              to right,
              var(--slider-accent, #03a9f4) 0%,
              var(--slider-accent, #03a9f4) var(--pct, 50%),
              rgba(128,128,128,0.26) var(--pct, 50%),
              rgba(128,128,128,0.26) 100%
            );
            touch-action: none;
          }
          .temp-slider.pending {
            --slider-accent: var(--primary-color, #03a9f4);
          }
          .temp-slider::-webkit-slider-thumb {
            -webkit-appearance: none; appearance: none;
            width: 22px; height: 22px; border-radius: 50%;
            background: #fff;
            border: 3px solid var(--slider-accent, #03a9f4);
            box-shadow: 0 1px 5px rgba(0,0,0,0.4);
            cursor: grab; transition: transform 0.1s ease;
          }
          .temp-slider::-webkit-slider-thumb:active {
            cursor: grabbing; transform: scale(1.12);
          }
          .temp-slider::-moz-range-thumb {
            width: 22px; height: 22px; border-radius: 50%;
            background: #fff;
            border: 3px solid var(--slider-accent, #03a9f4);
            box-shadow: 0 1px 5px rgba(0,0,0,0.4);
            cursor: grab;
          }

          .standalone-list { display: flex; flex-direction: column; gap: 8px; margin-top: 8px; }
          .standalone-row {
            display: flex; flex-direction: column; gap: 7px;
            padding: 9px 11px; border-radius: 10px;
            background: var(--secondary-background-color, rgba(128,128,128,0.08));
            border: 1px solid var(--divider-color, rgba(128,128,128,0.18));
          }
          .standalone-row.heating { border-color: rgba(239, 108, 0, 0.5); }
          .standalone-row.cooling { border-color: rgba(0, 172, 193, 0.5); }
          .standalone-head { display: flex; align-items: center; justify-content: space-between; gap: 8px; flex-wrap: wrap; }
          .standalone-name { font-size: 13px; font-weight: 700; }
          .standalone-sub { font-size: 11px; color: var(--secondary-text-color, #999); }
          .aux-pwr-btn {
            border: 1px solid var(--divider-color, rgba(128,128,128,0.35));
            background: rgba(128,128,128,0.14); color: var(--primary-text-color, #eee);
            border-radius: 999px; padding: 4px 11px; font-size: 12px; font-weight: 700; cursor: pointer;
          }
          .aux-pwr-btn.on { background: #ef6c00; border-color: #fb923c; color: #fff; }
          .aux-stages-row { display: flex; flex-wrap: wrap; gap: 6px; margin-top: 6px; }
          .aux-stg-btn {
            border: 1px solid var(--divider-color, rgba(128,128,128,0.35));
            background: rgba(128,128,128,0.10); color: var(--primary-text-color, #ddd);
            border-radius: 7px; padding: 3px 9px; font-size: 11.5px; font-weight: 700; cursor: pointer;
          }
          .aux-stg-btn.active { background: #f59e0b; border-color: #fbbf24; color: #111; }
        </style>

        <ha-card>
          ${cfg.show_header !== false ? `
            <div class="hdr">
              <div class="hdr-left">
                <div class="mode-orb">${theme.icon}</div>
                <div class="hdr-text">
                  <div class="hdr-title">
                    <span>${esc(title)}</span>
                    <span class="mode-pill">${esc(this._t(`modes.${mode}`))}</span>
                    ${cfg.show_eco_badge !== false && st.pump_configured ? `
                      <button type="button" class="eco-badge ${ecoBadgeCls}" id="btn-hdr-eco-toggle" title="${esc(ecoStateText)}">
                        🌿 ${esc(ecoBadgeText)}
                      </button>
                    ` : ""}
                  </div>
                  <div class="hdr-sub">${esc(this._t(`reasons.${st.mode_reason || "no_heating_demand"}`))}${st.selected_template ? ` · 📅 ${esc(st.selected_template)}` : ""}${st.active_special ? ` · ★ ${esc(st.active_special)}` : ""}</div>
                </div>
              </div>
              ${cfg.show_panel_link !== false ? `<button type="button" class="icon-btn" id="btn-open-panel">${esc(this._t("open_panel"))} ↗</button>` : ""}
            </div>
          ` : ""}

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

          ${sectionOrder.map((secKey) => proSections[secKey] || "").join("")}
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
      on("#btn-hdr-eco-toggle", "click", () => {
        const curEn = Boolean(this._payload?.status?.pump_eco?.enabled);
        this._callAction("set_pump_eco", { enabled: !curEn });
      });
      on("#btn-eco-enable", "click", () => {
        const curEn = Boolean(this._payload?.status?.pump_eco?.enabled);
        this._callAction("set_pump_eco", { enabled: !curEn });
      });
      r.querySelectorAll("[data-eco-mode]").forEach((btn) =>
        btn.addEventListener("click", () => {
          this._callAction("set_pump_eco", { eco_mode: btn.dataset.ecoMode });
        })
      );
      on("#btn-eco-reset", "click", () => this._callAction("reset_pump_eco_learning"));
      const ecoSlider = r.querySelector("#slider-eco-preheat");
      if (ecoSlider) {
        ecoSlider.addEventListener("pointerdown", () => { this._draggingKey = "eco:preheat"; });
        ecoSlider.addEventListener("input", (e) => {
          const v = parseInt(e.target.value, 10);
          if (Number.isNaN(v)) return;
          this._draggingKey = "eco:preheat";
          ecoSlider.style.setProperty("--pct", `${Math.round(((v - 1) / 59) * 100)}%`);
          const lbl = r.querySelector("#eco-preheat-val");
          if (lbl) lbl.textContent = `${v}${this._t("min_short")}`;
        });
        ecoSlider.addEventListener("change", (e) => {
          const v = parseInt(e.target.value, 10);
          if (this._draggingKey === "eco:preheat") this._draggingKey = null;
          if (!Number.isNaN(v)) {
            this._callAction("set_pump_eco", { preheat_min: v });
          }
        });
        ecoSlider.addEventListener("pointercancel", () => {
          if (this._draggingKey === "eco:preheat") this._draggingKey = null;
        });
      }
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
      r.querySelectorAll("[data-room-boost]").forEach((btn) =>
        btn.addEventListener("click", () => {
          const rid = btn.dataset.roomBoost;
          const isOn = btn.dataset.roomBoostOn === "1";
          this._callAction(isOn ? "cancel_room_boost" : "start_room_boost", { room_id: rid });
        })
      );
      r.querySelectorAll("[data-clr-room-ov]").forEach((btn) =>
        btn.addEventListener("click", () => {
          const rid = btn.dataset.clrRoomOv;
          const key = `room:${rid}`;
          if (this._debounceTimers[key]) {
            clearTimeout(this._debounceTimers[key]);
            delete this._debounceTimers[key];
          }
          delete this._pendingTargets[key];
          this._callAction("clear_room_override", { room_id: rid });
        })
      );
      r.querySelectorAll("[data-aux-toggle]").forEach((btn) =>
        btn.addEventListener("click", () => {
          const eid = btn.dataset.auxToggle;
          const currentlyOn = btn.dataset.auxOn === "1";
          this._callAction("set_device_override", {
            entity_id: eid,
            hvac_mode: currentlyOn ? "off" : "heat",
          });
        })
      );
      r.querySelectorAll("[data-aux-stage-dev]").forEach((btn) =>
        btn.addEventListener("click", () => {
          const eid = btn.dataset.auxStageDev;
          const w = parseInt(btn.dataset.auxStageW, 10);
          if (!eid || !Number.isFinite(w)) return;
          this._callAction("set_device_override", {
            entity_id: eid,
            hvac_mode: "heat",
            stage_watts: w,
          });
        })
      );
      r.querySelectorAll("[data-clr-dev-ov]").forEach((btn) =>
        btn.addEventListener("click", () => {
          const eid = btn.dataset.clrDevOv;
          const key = `device:${eid}`;
          if (this._debounceTimers[key]) {
            clearTimeout(this._debounceTimers[key]);
            delete this._debounceTimers[key];
          }
          delete this._pendingTargets[key];
          this._callAction("clear_manual_override", { entity_id: eid });
        })
      );

      // Tap target temperature value -> open native HA circular thermostat dial (more-info)
      r.querySelectorAll("[data-dial-entity]").forEach((btn) =>
        btn.addEventListener("click", () => {
          this._openMoreInfo(btn.dataset.dialEntity);
        })
      );

      // Fast, zero-DOM-rebuild -/+ buttons with press-and-hold auto-repeat
      r.querySelectorAll("[data-step-scope]").forEach((btn) => {
        const scope = btn.dataset.stepScope;
        const id = btn.dataset.stepId;
        const delta = parseFloat(btn.dataset.stepDelta);

        const triggerStep = () => this._stepTarget(scope, id, delta);

        btn.addEventListener("pointerdown", (e) => {
          if (e.button !== undefined && e.button !== 0) return;
          e.preventDefault();
          this._stopHold();
          triggerStep();
          this._holdTimeout = setTimeout(() => {
            this._holdInterval = setInterval(triggerStep, 140);
          }, 380);
        });
        btn.addEventListener("pointerup", () => this._stopHold());
        btn.addEventListener("pointercancel", () => this._stopHold());
        btn.addEventListener("pointerleave", () => this._stopHold());
        btn.addEventListener("keydown", (e) => {
          if (e.key === "Enter" || e.key === " ") {
            e.preventDefault();
            triggerStep();
          }
        });
      });

      // Smooth temperature slider: live 0ms visual preview while dragging, immediate commit on release
      r.querySelectorAll("[data-slider-scope]").forEach((slider) => {
        const scope = slider.dataset.sliderScope;
        const id = slider.dataset.sliderId;
        const key = slider.dataset.sliderKey;

        slider.addEventListener("pointerdown", () => {
          this._draggingKey = key;
        });
        slider.addEventListener("input", (e) => {
          const val = parseFloat(e.target.value);
          if (Number.isNaN(val)) return;
          this._draggingKey = key;
          this._pendingTargets[key] = val;
          this._updateTargetInPlace(scope, id, val, true);
        });
        slider.addEventListener("change", (e) => {
          const val = parseFloat(e.target.value);
          if (this._draggingKey === key) this._draggingKey = null;
          if (Number.isNaN(val)) return;
          this._scheduleCommit(scope, id, val, 0);
        });
        slider.addEventListener("pointercancel", () => {
          if (this._draggingKey === key) this._draggingKey = null;
        });
      });

      // Kids mode PIN keypad bindings
      r.querySelectorAll("[data-open-pin]").forEach((btn) =>
        btn.addEventListener("click", () => {
          this._pinModalOpen = true;
          this._pinBuffer = "";
          this._pinError = "";
          this._render();
        })
      );
      r.querySelectorAll("[data-lock-pin]").forEach((btn) =>
        btn.addEventListener("click", () => {
          this._pinModalOpen = false;
          this._pinBuffer = "";
          this._pinError = "";
          this._callAction("lock_kids_pin");
        })
      );
      r.querySelectorAll("[data-pin-digit]").forEach((btn) =>
        btn.addEventListener("click", () => {
          if (this._pinBuffer.length >= 8) return;
          this._pinBuffer += btn.dataset.pinDigit;
          this._pinError = "";
          const dotsEl = r.querySelector("#pin-dots");
          if (dotsEl) dotsEl.textContent = "•".repeat(this._pinBuffer.length);
        })
      );
      on("#btn-pin-bk", "click", () => {
        this._pinBuffer = this._pinBuffer.slice(0, -1);
        const dotsEl = r.querySelector("#pin-dots");
        if (dotsEl) dotsEl.textContent = "•".repeat(this._pinBuffer.length) || "— — — —";
      });
      on("#btn-pin-ok", "click", () => this._submitKidsPin());
      on("#btn-pin-cancel", "click", () => {
        this._pinModalOpen = false;
        this._pinBuffer = "";
        this._pinError = "";
        this._render();
      });

      // Family mode: direct 270° circular touch thermostat dragging (with pointer capture!)
      r.querySelectorAll("[data-dial-room]").forEach((svg) => {
        const rid = svg.dataset.dialRoom;
        const key = svg.dataset.dialKey;
        const minT = parseFloat(svg.dataset.dialMin) || 18.0;
        const maxT = parseFloat(svg.dataset.dialMax) || 26.0;
        let activePtr = null;
        let lastVal = null;

        const updateFromEvent = (e) => {
          const val = pointerToDialTemp(e.clientX, e.clientY, svg, minT, maxT);
          lastVal = val;
          this._draggingKey = key;
          this._pendingTargets[key] = val;
          this._updateTargetInPlace("room", rid, val, true);
        };

        svg.addEventListener("pointerdown", (e) => {
          if (e.button !== undefined && e.button !== 0) return;
          e.preventDefault();
          activePtr = e.pointerId;
          try { svg.setPointerCapture(e.pointerId); } catch (_) {}
          updateFromEvent(e);
        });
        svg.addEventListener("pointermove", (e) => {
          if (activePtr === null || e.pointerId !== activePtr) return;
          e.preventDefault();
          updateFromEvent(e);
        });
        const finishDrag = (e) => {
          if (activePtr === null || e.pointerId !== activePtr) return;
          activePtr = null;
          try { svg.releasePointerCapture(e.pointerId); } catch (_) {}
          if (this._draggingKey === key) this._draggingKey = null;
          if (lastVal !== null) {
            this._scheduleCommit("room", rid, lastVal, 0);
            lastVal = null;
          }
        };
        svg.addEventListener("pointerup", finishDrag);
        svg.addEventListener("pointercancel", finishDrag);
      });
    }
  }

  class HybridHeatingCardEditor extends HTMLElement {
    constructor() {
      super();
      this.attachShadow({ mode: "open" });
      this._hass = null;
      this._config = {};
      this._roomsCache = [];
      this._roomsLoaded = false;
    }

    set hass(hass) {
      const first = !this._hass;
      this._hass = hass;
      if (hass) {
        this._collectRoomsFromHass();
        if (first || !this._roomsLoaded) {
          this._fetchRoomsFromWs();
        }
      }
      this._render();
    }

    _collectRoomsFromHass() {
      if (!this._hass) return;
      const found = [];
      for (const [eid, st] of Object.entries(this._hass.states || {})) {
        if (eid.startsWith("climate.") && st.attributes?.room_id) {
          const rid = String(st.attributes.room_id);
          if (!found.some((x) => x.id === rid)) {
            found.push({ id: rid, name: String(st.attributes.room_name || st.attributes.friendly_name || rid) });
          }
        }
      }
      if (found.length) {
        this._roomsCache = found;
        this._roomsLoaded = true;
      }
    }

    async _fetchRoomsFromWs() {
      if (!this._hass?.callWS) return;
      try {
        const res = await this._hass.callWS({ type: "hybrid_heating/get_card_state" });
        const roomsObj = res?.status?.rooms || {};
        const list = Object.values(roomsObj).map((rm) => ({ id: rm.id, name: rm.name }));
        if (list.length) {
          this._roomsCache = list;
          this._roomsLoaded = true;
          this._render();
        }
      } catch (_) {}
    }

    setConfig(config) {
      const merged = {
        card_mode: "pro",
        title: "",
        compact: false,
        show_header: true,
        show_eco_badge: true,
        show_controls: true,
        show_eco_pump: false,
        show_schedule_selector: true,
        show_telemetry: true,
        show_rooms: true,
        show_sliders: true,
        show_standalone: true,
        show_panel_link: true,
        room_ids: [],
        section_order: [...DEFAULT_SECTION_ORDER],
        ...(config || {}),
      };
      if (!CARD_MODES.includes(merged.card_mode)) merged.card_mode = "pro";
      merged.room_ids = Array.isArray(merged.room_ids) ? merged.room_ids.filter(Boolean) : [];
      merged.section_order = normalizeSectionOrder(merged.section_order);
      this._config = merged;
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
      this._render();
    }

    _render() {
      const c = this._config || {};
      const cm = CARD_MODES.includes(c.card_mode) ? c.card_mode : "pro";
      const order = normalizeSectionOrder(c.section_order);
      const selectedRooms = Array.isArray(c.room_ids) ? c.room_ids : [];

      const checks = cm === "pro"
        ? [
            ["compact", false],
            ["show_header", true],
            ["show_eco_badge", true],
            ["show_controls", true],
            ["show_eco_pump", false],
            ["show_schedule_selector", true],
            ["show_telemetry", true],
            ["show_rooms", true],
            ["show_sliders", true],
            ["show_aux_heaters", true],
            ["show_standalone", true],
            ["show_panel_link", true],
          ]
        : cm === "family"
        ? [
            ["compact", false],
            ["show_header", true],
            ["show_controls", true],
          ]
        : [
            ["compact", false],
          ];

      this.shadowRoot.innerHTML = `
        <style>
          .ed { display: flex; flex-direction: column; gap: 12px; padding: 8px 0; font-family: var(--paper-font-body1_-_font-family, Roboto, sans-serif); }
          label.txt { display: flex; flex-direction: column; gap: 4px; font-size: 13px; color: var(--secondary-text-color, #999); }
          input[type="text"], select {
            padding: 8px 10px; border-radius: 8px;
            border: 1px solid var(--divider-color, #555);
            background: var(--card-background-color, #1e1e1e);
            color: var(--primary-text-color, #eee); font-size: 14px;
          }
          label.chk { display: flex; align-items: center; gap: 10px; font-size: 14px; cursor: pointer; color: var(--primary-text-color, #eee); }
          input[type="checkbox"] { width: 17px; height: 17px; cursor: pointer; }
          .ed-box {
            padding: 10px 12px; border-radius: 10px;
            border: 1px solid var(--divider-color, rgba(128,128,128,0.3));
            background: var(--secondary-background-color, rgba(128,128,128,0.08));
            display: flex; flex-direction: column; gap: 8px;
          }
          .ed-box-head { display: flex; justify-content: space-between; align-items: center; font-size: 13px; font-weight: 700; color: var(--primary-text-color, #eee); }
          .ed-hint { font-size: 12px; color: var(--secondary-text-color, #999); }
          .ord-row {
            display: flex; align-items: center; justify-content: space-between; gap: 8px;
            padding: 6px 9px; border-radius: 8px;
            background: var(--card-background-color, rgba(0,0,0,0.18));
            border: 1px solid var(--divider-color, rgba(128,128,128,0.2));
            font-size: 13px; color: var(--primary-text-color, #eee);
          }
          .ord-btns { display: flex; gap: 4px; }
          .ord-btn {
            border: 1px solid var(--divider-color, #555); background: transparent;
            color: var(--primary-text-color, #eee); border-radius: 6px;
            padding: 2px 8px; font-size: 12px; font-weight: 700; cursor: pointer;
          }
          .ord-btn:disabled { opacity: 0.3; cursor: default; }
          .rooms-chk-grid { display: flex; flex-wrap: wrap; gap: 10px; }
        </style>
        <div class="ed">
          <label class="txt">
            <span>${esc(this._t("card_mode"))}</span>
            <select id="ed-card-mode">
              <option value="pro" ${cm === "pro" ? "selected" : ""}>${esc(this._t("card_mode_pro"))}</option>
              <option value="family" ${cm === "family" ? "selected" : ""}>${esc(this._t("card_mode_family"))}</option>
              <option value="kids" ${cm === "kids" ? "selected" : ""}>${esc(this._t("card_mode_kids"))}</option>
            </select>
          </label>

          ${cm !== "kids" ? `
            <label class="txt">
              <span>${esc(this._t("title"))}</span>
              <input type="text" id="ed-title" value="${esc(c.title || "")}" placeholder="${esc(this._t("title_placeholder"))}">
            </label>
          ` : ""}

          ${this._roomsCache.length ? `
            <div class="ed-box">
              <div class="ed-box-head">${esc(this._t("room_filter"))}</div>
              <div class="ed-hint">${esc(this._t("room_filter_all"))}</div>
              <div class="rooms-chk-grid">
                ${this._roomsCache.map((rm) => `
                  <label class="chk">
                    <input type="checkbox" data-ed-room="${esc(rm.id)}" ${selectedRooms.includes(rm.id) ? "checked" : ""}>
                    <span>${esc(rm.name)}</span>
                  </label>
                `).join("")}
              </div>
            </div>
          ` : ""}

          ${checks.map(([k, def]) => `
            <label class="chk">
              <input type="checkbox" data-ed-chk="${k}" ${(c[k] ?? def) ? "checked" : ""}>
              <span>${esc(this._t(k))}</span>
            </label>
          `).join("")}

          ${cm === "pro" ? `
            <div class="ed-box">
              <div class="ed-box-head">
                <span>${esc(this._t("section_order_title"))}</span>
                <button type="button" class="ord-btn" id="ed-ord-reset">${esc(this._t("section_order_reset"))}</button>
              </div>
              ${order.map((sec, idx) => `
                <div class="ord-row">
                  <span>${idx + 1}. ${esc(this._t(`sec_${sec}`))}</span>
                  <div class="ord-btns">
                    <button type="button" class="ord-btn" data-ord-move="${idx}" data-ord-dir="-1" ${idx === 0 ? "disabled" : ""}>↑</button>
                    <button type="button" class="ord-btn" data-ord-move="${idx}" data-ord-dir="1" ${idx === order.length - 1 ? "disabled" : ""}>↓</button>
                  </div>
                </div>
              `).join("")}
            </div>
          ` : ""}
        </div>
      `;

      const modeSel = this.shadowRoot.querySelector("#ed-card-mode");
      if (modeSel) {
        modeSel.addEventListener("change", (e) => this._emit({ card_mode: e.target.value }));
      }
      const inp = this.shadowRoot.querySelector("#ed-title");
      if (inp) {
        inp.addEventListener("change", (e) => this._emit({ title: e.target.value }));
      }
      this.shadowRoot.querySelectorAll("[data-ed-chk]").forEach((el) =>
        el.addEventListener("change", (e) => this._emit({ [el.dataset.edChk]: e.target.checked }))
      );
      this.shadowRoot.querySelectorAll("[data-ed-room]").forEach((el) =>
        el.addEventListener("change", () => {
          const picked = [...this.shadowRoot.querySelectorAll("[data-ed-room]:checked")].map((x) => x.dataset.edRoom);
          this._emit({ room_ids: picked });
        })
      );
      const resetOrd = this.shadowRoot.querySelector("#ed-ord-reset");
      if (resetOrd) {
        resetOrd.addEventListener("click", () => this._emit({ section_order: [...DEFAULT_SECTION_ORDER] }));
      }
      this.shadowRoot.querySelectorAll("[data-ord-move]").forEach((btn) =>
        btn.addEventListener("click", () => {
          const idx = parseInt(btn.dataset.ordMove, 10);
          const dir = parseInt(btn.dataset.ordDir, 10);
          const next = [...order];
          const swap = idx + dir;
          if (swap >= 0 && swap < next.length) {
            [next[idx], next[swap]] = [next[swap], next[idx]];
            this._emit({ section_order: next });
          }
        })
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
      description: "Live hybrid heating & cooling dashboard card with smooth temperature sliders, fast steppers, schedule selector, telemetry & Boost.",
      preview: true,
    });
  }


  // v2.0.0: Per-user dynamic sidebar title sync (Hibrid Fűtés <-> Hybrid Heating)
  (function installSidebarLangSync() {
    if (window.__hhSidebarLangSyncInstalled) return;
    window.__hhSidebarLangSyncInstalled = true;
    const desiredTitle = (lang) => (String(lang || "en").toLowerCase().startsWith("hu") ? "Hibrid Fűtés" : "Hybrid Heating");
    const syncOnce = () => {
      try {
        const haEl = document.querySelector("home-assistant");
        if (!haEl || !haEl.hass) return;
        const lang = haEl.hass.language || haEl.hass.locale?.language || "en";
        const title = desiredTitle(lang);
        const panels = haEl.hass.panels;
        if (panels && panels["hybrid-heating"] && panels["hybrid-heating"].title !== title) {
          panels["hybrid-heating"].title = title;
        }
        const main = haEl.shadowRoot?.querySelector("home-assistant-main");
        const drawer = main?.shadowRoot?.querySelector("ha-drawer");
        const sidebar = drawer?.querySelector("ha-sidebar") || main?.shadowRoot?.querySelector("ha-sidebar");
        if (sidebar?.shadowRoot) {
          const item = sidebar.shadowRoot.querySelector('a[href="/hybrid-heating"], a[data-panel="hybrid-heating"]');
          if (item) {
            const txtEl = item.querySelector(".item-text") || item.querySelector("span.item-text");
            if (txtEl && txtEl.textContent?.trim() !== title) {
              txtEl.textContent = title;
            }
            if (item.getAttribute("aria-label") && item.getAttribute("aria-label") !== title) {
              item.setAttribute("aria-label", title);
            }
          }
        }
      } catch (_e) {}
    };
    window.setInterval(syncOnce, 2500);
    window.setTimeout(syncOnce, 500);
  })();

  console.info(`%c HYBRID-HEATING-CARD %c v${CARD_VERSION} `, "background:#ef6c00;color:#fff;font-weight:700;padding:2px 6px;border-radius:4px 0 0 4px", "background:#1e1e1e;color:#eee;padding:2px 6px;border-radius:0 4px 4px 0");
})();
