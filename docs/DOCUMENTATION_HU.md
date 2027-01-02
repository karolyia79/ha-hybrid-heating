# Hibrid Fűtésvezérlő (Hybrid Heating Controller) — Teljes Telepítési, Működési és Konfigurációs Kézikönyv

> **Verzió:** `v2.5.2`  
> **Integráció:** `karolyia79/ha-hybrid-heating` (Home Assistant / HACS)  
> **Nyelv:** Magyar (HU)

---

## Tartalomjegyzék

1. [Bevezetés és architektúra](#1-bevezetés-és-architektúra)
2. [Telepítés és első beüzemelés](#2-telepítés-és-első-beüzemelés)
   - [2.7 Előkészítő Home Assistant YAML minták (reléből termosztát, kW → W)](#27-előkészítő-home-assistant-yaml-minták-reléből-termosztát-kw--w)
3. [A vezérlőmotor működése és döntési logikája](#3-a-vezérlőmotor-működése-és-döntési-logikája)
   - [3.1 Téli fűtési prioritási sorrend](#31-téli-fűtési-prioritási-sorrend)
   - [3.2 Összes üzemmód áttekintése](#32-összes-üzemmód-áttekintése)
   - [3.3 Napelem (PV) és akkumulátor logika](#33-napelem-pv-és-akkumulátor-logika)
   - [3.4 Energiatakarékos szivattyú mód (Pump Eco)](#34-energiatakarékos-szivattyú-mód-pump-eco)
   - [3.5 Nyári HVAC hűtés és harmatponti védelem](#35-nyári-hvac-hűtés-és-harmatponti-védelem)
   - [3.6 Kézi felülbírálás, tükörtermosztátok és felhős klíma-védelem](#36-kézi-felülbírálás-tükörtermosztátok-és-felhős-klíma-védelem)
   - [3.7 Begyújtás-érzékelés, puffer trend és tűz-emlékeztető](#37-begyújtás-érzékelés-puffer-trend-és-tűz-emlékeztető)
   - [3.8 Napkollektor (Solar Thermal) és A2W leolvasztás-érzékelés](#38-napkollektor-solar-thermal-és-a2w-leolvasztás-érzékelés)
   - [3.9 Tiszta energiaspóroló motor (v2.0): Optimal Start/Stop, Előrejelzés, Fűtési görbe és Jelenlét](#39-tiszta-energiaspóroló-motor-v20-optimal-startstop-előrejelzés-fűtési-görbe-és-jelenlét)
   - [3.10 Közvetlen elektromos (SCOP 1), Gázkonvektoros fűtés és SCADA akku-szinkron (`v2.5.0`)](#310-közvetlen-elektromos-scop-1-gázkonvektoros-fűtés-és-scada-akku-szinkron-v240)
4. [A WebUI felület és az összes beállítás (v2.0 kategória-menü)](#4-a-webui-felület-és-az-összes-beállítás-v20-kategória-menü)
   - [4.1 A vezérlőpanel 9 füle](#41-a-vezérlőpanel-9-füle)
   - [4.2 Eszközök, szobák, hiszterézis és fűtőkörök](#42-eszközök-szobák-hiszterézis-és-fűtőkörök)
   - [4.3 Rendszerbeállítások teljes paraméter-referencia (v2.0 kategória-menü)](#43-rendszerbeállítások-teljes-paraméter-referencia-v20-kategória-menü)
   - [4.4 Az Öntanuló (Schedule Learner) használata lépésről lépésre](#44-az-öntanuló-schedule-learner-használata-lépésről-lépésre)
5. [Beépített Lovelace Dashboard kártya (Pro / Családi / Gyerek)](#5-beépített-lovelace-dashboard-kártya-pro--családi--gyerek)
   - [5.1 Fali tablet / Kiosk tippek és a `room_ids` megkeresése](#51-fali-tablet--kiosk-tippek-és-a-room_ids-megkeresése)
6. [Home Assistant entitások, események és kész automatizációk](#6-home-assistant-entitások-események-és-kész-automatizációk)
   - [6.1 Alapértelmezett entitások](#61-alapértelmezett-entitások)
   - [6.2 Opcionális diagnosztikai entitások](#62-opcionális-diagnosztikai-entitások)
   - [6.3 Kész Home Assistant automatizáció- és riasztási példák](#63-kész-home-assistant-automatizáció--és-riasztási-példák)
   - [6.4 Natív Home Assistant szolgáltatások (`services.yaml`, `v2.0.0+`)](#64-natív-home-assistant-szolgáltatások-servicesyaml-v200)
7. [Gyakorlati példa #1: Vegyestüzelésű puffer + Fancoil + Split klíma + PV + 20 kWh akkumulátor](#7-gyakorlati-példa-1-vegyestüzelésű-puffer--fancoil--split-klíma--pv--20-kwh-akkumulátor)
8. [Gyakorlati példa #2: Akku nélküli PV + Levegő–víz (A2W) hőszivattyú + Gázkazán hibrid rendszer](#8-gyakorlati-példa-2-akku-nélküli-pv--levegővíz-a2w-hőszivattyú--gázkazán-hibrid-rendszer)
9. [Gyakorlati példa #3: Csak gázkazán (többzónás radiátoros / padlófűtéses rendszer)](#9-gyakorlati-példa-3-csak-gázkazán-többzónás-radiátoros--padlófűtéses-rendszer)
10. [Gyakorlati példa #4: Napelem (PV) + Akkumulátor + Split klímák (teljesen elektromos rendszer)](#10-gyakorlati-példa-4-napelem-pv--akkumulátor--split-klímák-teljesen-elektromos-rendszer)
11. [Adattárolás, biztonsági mentés és szerverköltöztetés](#11-adattárolás-biztonsági-mentés-és-szerverköltöztetés)
12. [Hibaelhárítás és gyakori kérdések (GYIK)](#12-hibaelhárítás-és-gyakori-kérdések-gyik)

---

## 1. Bevezetés és architektúra

A **Hybrid Heating Controller** egy teljes mértékben lokálisan futó, moduláris Home Assistant integráció összetett (és egyszerűbb) lakossági fűtési-hűtési rendszerek központi irányítására. Úgy tervezték, hogy bármilyen hőtermelő- és hőleadó-kombinációt egyetlen koherens rendszerként tudjon összehangolni:

* **Teljesen moduláris (semmi sem kötelező):** 8 külön ki-/bekapcsolható alrendszerből építkezhetsz — vegyestüzelésű puffertartály, fancoilok / vizes fűtőkörök, split klímák, napelem (PV), akkumulátoros tároló, napkollektor, levegő–víz (A2W) központi hőszivattyú és gázkazán. Akár egyetlen fűtési típussal is használható.
* **30 másodperces determinisztikus vezérlési ciklus + valós idejű eseményfigyelés:** A koordinátor 30 másodpercenként értékeli ki a teljes ház állapotát (szenzorok, órarend, felülbírálások, időjárás, PV/akku, csőhőmérsékletek), az akkumulátor töltöttségét (`SOC`) pedig ezen felül valós idejű állapotváltozás-figyelővel (`async_track_state_change_event`) is követi.
* **Recorder-barát, SD-kártya- és SSD-kímélő:** Az oldalsávos **Hibrid Fűtés** panel és a beépített Lovelace kártya közvetlen WebSocket csatornán kéri le az élő telemetriát és az 50 soros döntésnaplót — nulla adatbázis-írással. A Home Assistantba csak a legszükségesebb entitások kerülnek be alapértelmezetten; a statisztikai / diagnosztikai szenzorok opcionálisak.
* **Biztonság mindenek felett (Fail-safe):** Szenzorhiba esetén a rendszer nem kapcsolgat vakon, hanem biztonságos állapotot tart; fagyvédelem (`min. 16 °C`) és puffer túlmelegedés-védelem minden más szabályt felülír; élesítés előtt **Dry-Run (Száraz teszt)** módban parancsküldés nélkül ellenőrizhető minden döntés.

---

## 2. Telepítés és első beüzemelés

### 2.1 Előfeltételek

| Követelmény | Részletek |
| :--- | :--- |
| **Home Assistant** | Naprakész Home Assistant Core / OS / Supervised példány |
| **HACS** | Ajánlott (automatikus frissítéskezeléshez), de manuálisan is telepíthető |
| **Hőmérséklet-szenzorok** | `°C` mértékegységű `sensor.*` entitások (puffer, visszatérő, szobahőmérők stb.) |
| **Teljesítmény- és akku-szenzorok** | PV és házterhelés `W`-ban (`sensor.*`), akkumulátor töltöttség `%`-ban (`sensor.*`) |
| **Hőleadók / hőtermelők** | `climate.*` entitások (fancoilok, split klímák, A2W, gázkazán) és/vagy `switch.*` / `valve.*` / `number.*` kapcsolók (szivattyú, zónaszelep, indító relé) |
| **Külső hőmérséklet** | Opcionális saját `sensor.*`; ha üresen marad, a vezérlő automatikusan a `weather.forecast_home` entitás hőmérsékletét használja |

> **Fontos:** A PV-teljesítmény és a ház összfogyasztása (`Load`) mindig **Watt (W)** mértékegységű legyen, ne kW! Ha az invertered kW-ban adja, készíts egy egyszerű Home Assistant Template szenzort (`{{ states('sensor.pv_kw') | float(0) * 1000 }}`).

---

### 2.2 Telepítés HACS-en keresztül (Ajánlott)

1. Nyisd meg a Home Assistantban a **HACS** oldalt.
2. Kattints a jobb felső sarokban a három pontra (`⋮`) → **Custom repositories** (Egyéni tárolók).
3. Add meg a repó URL-jét:
   ```text
   https://github.com/karolyia79/ha-hybrid-heating
   ```
4. Kategóriának válaszd az **Integration** opciót, majd kattints az **Add** gombra.
5. Keresd ki a **Hybrid Heating Controller** integrációt a HACS-ben, majd kattints a **Download** gombra.
   * *Pre-release / béta kiadásokhoz* kapcsold be a letöltési ablakban a **Need a different version?** / *Show beta versions* opciót, és válaszd a legfrissebb verziót (pl. `v1.9.7`).
6. **Indítsd újra a Home Assistantot** (**Beállítások → Rendszer → Újraindítás**).

### 2.3 Manuális telepítés (HACS nélkül)

1. Töltsd le a legfrissebb kiadás `.zip` csomagját a GitHub Releases oldaláról.
2. Másold a csomagból a `custom_components/hybrid_heating` mappát a Home Assistant `/config/custom_components/hybrid_heating` könyvtárába.
3. Indítsd újra a Home Assistantot.

### 2.4 Frissítési protokoll (új verzió telepítésekor)

1. Töltsd le az új verziót HACS-ben (vagy másold fel a fájlokat).
2. Indítsd újra a Home Assistantot.
3. A böngészőben a **Hibrid Fűtés** panelen nyomj **Ctrl + F5**-öt (teljes cache-törlés).
   * *Mobilon / fali tableten (HA Companion App):* **Beállítások → Alkalmazás → Hibaelhárítás → Webes gyorsítótár ürítése** (Clear frontend cache).
4. Ellenőrizd a bal felső sarokban a verzió-jelvényt (pl. `v1.9.7`) — erre kattintva a beépített változásnaplót is megnézheted.

---

### 2.5 Az integráció felvétele és első indítása

1. Lépj a **Beállítások → Eszközök és szolgáltatások → + Integráció hozzáadása** menübe.
2. Keresd meg és válaszd ki a **Hybrid Heating Controller** integrációt.
3. A 3 lépéses varázslóban:
   * **1. lépés — Aktív alrendszerek:** Pipáld ki, ami fizikailag létezik a házadban (pl. puffer + fancoil + klíma + PV + akku, vagy A2W + gáz + PV).
   * **2. lépés — Entitások hozzárendelése:** Rendeld hozzá a kiválasztott alrendszerekhez tartozó szenzorokat, szivattyút és termosztátokat. Ha vannak régi fűtési automatizációid (pl. korábbi termosztát-tükrök vagy klíma-kapcsolók), add meg őket a **Futás közben átveendő régi automatizációk** listában — a vezérlő induláskor automatikusan leállítja őket, szüneteltetéskor pedig vissza tudja kapcsolni.
   * **3. lépés — Alap paraméterek:** Ellenőrizd a fő küszöbértékeket. **Tipp:** Első indításnál kapcsold be a **Száraz teszt (Dry-Run)** módot!
4. Befejezés után az oldalsávban megjelenik a **Hibrid Fűtés** panel, a beépített Dashboard kártya (`custom:hybrid-heating-card`) pedig automatikusan regisztrálódik (nem kell külön Lovelace erőforrást felvenni).

### 2.6 Biztonságos élesítés (Dry-Run → Élő üzem)

1. **Dry-Run módban** menj végig az **Eszközök & Szobák** fülön: hozd létre a helyiségeket, rendeld össze az egy térben lévő hőtermelőket (pl. szobai fancoil + szobai klíma), add meg a szobahőmérőket és az esetleges fali tükörtermosztátokat.
2. Állítsd be az **Órarend (1–4 hét)** fülön a fűtési időpontokat és hőfokokat.
3. Nézd meg az **Élő állapot** fül tetején a sárga **Száraz teszt** dobozt: pontosan kilistázza, melyik eszköznek milyen parancsot küldene ki (`climate.xy -> heat 22.0°C`, `turn_on(switch.puffer_szivattyu)` stb.).
4. Ha minden logikus és a **Konfiguráció ellenőrző** zöld pipát mutat, kattints a **Száraz teszt kikapcsolása (Élesítés)** gombra.
   * *Bármikor visszaléphetsz:* Ha kikapcsolod a főkapcsolót (**Automata: KI**), a felugró ablakban választhatsz: visszaállítsa-e az **indulás előtti pillanatképet** (*Startup Snapshot*), hagyja-e meg a jelenlegi állapotot, vagy kapcsoljon le minden fűtést, és visszakapcsolja-e a régi automatizációkat.


### 2.7 Előkészítő Home Assistant YAML minták (reléből termosztát, kW → W)

Ha a fancoilod vagy zónaszeleped jelenleg csak egy `switch.*` relével és egy szobahőmérővel rendelkezik (még nincs belőle `climate.*` entitás), illetve ha az invertered kW-ban adja a napelem-teljesítményt, az alábbi két `configuration.yaml` részlettel (vagy a Home Assistant **Beállítások → Eszközök → Segédek** menüjében) pár perc alatt előkészítheted őket:

**1. Virtuális fancoil- vagy zónatermosztát létrehozása reléből + szobahőmérőből (`generic_thermostat`):**
```yaml
climate:
  - platform: generic_thermostat
    name: "Ebédlő Fancoil"
    unique_id: ebedlo_fancoil_thermostat
    heater: switch.ebedlo_fancoil_rele
    target_sensor: sensor.ebedlo_homero
    min_temp: 16
    max_temp: 28
    cold_tolerance: 0.3
    hot_tolerance: 0.2
    precision: 0.5
```
> **Fontos:** `generic_thermostat` esetén a Hibrid Fűtésvezérlő **Eszközök & Szobák** fülén hagyd a szoftveres hiszterézist **`0,0 / 0,0 °C`**-on, mert a fenti `cold_tolerance` / `hot_tolerance` már elvégzi a szabályozást!

**2. kW → W átváltó Template szenzor (ha az inverter kW-ban mér):**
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

## 3. A vezérlőmotor működése és döntési logikája

### 3.1 Téli fűtési prioritási sorrend

A vezérlő minden 30 másodperces ciklusban szigorúan fentről lefelé, a biztonságtól a gazdaságosság felé haladva dönt:

```text
[1] SZENZORHIBA? (hiányzó puffer- vagy visszatérő szenzor)
      └─ IGEN ──► Fail-safe (utolsó biztonságos állapot tartása, nincs vak kapcsolgatás)
[2] PUFFER TÚLMELEGEDÉS? (T_puffer >= buffer_max_safety, alap 80 °C; kioldás -4 °C-nál)
      └─ IGEN ──► VÉSZHŰTÉS: szivattyú BE, minden fancoil BE (min. 24 °C), klímák/A2W/gáz KI
[3] FAGYVÉDELEM? (bármely szoba < frost_protection_temp, min. 16 °C)
      └─ IGEN ──► Az adott szobában fűtés azonnal (puffer → A2W → gáz → klíma), ablak/szünet felett is
[4] ABLAKNYITÁS? (adott eszköz érzékelője nyitva >= window_open_delay_sec)
      └─ IGEN ──► Az adott eszköz szüneteltetve, amíg minden érzékelő zárva >= window_close_delay_sec
[5] FŐKAPCSOLÓ KI (Szünet) vagy NYÁRI KÜLSŐ TILTÁS (T_külső >= summer_outdoor_cutoff)?
      └─ IGEN ──► Normál fűtés áll (csak a heti szivattyú-megjáratás és fagyvédelem futhat)
[6] GYORSFŰTÉS (BOOST) AKTÍV? (globális vagy helyiségenkénti)
      └─ IGEN ──► Célhőfok + boost_delta_temp (+2 °C). Ha boost_dual_source BE: fancoil ÉS klíma együtt;
                  ha KI: csak az aktív vizes kör (vagy hideg puffernél a klíma)
[7] VEZÉRLÉSI MÓD = KOMFORT?
      └─ IGEN ──► Teljes órarendi komfort (kihagyja a PV/akku átváltást és a spórolós minimum-módot;
                  vizes kör viszi, ha van hő, különben klímák teljes órarenddel)
[8] DIREKT PV / AKKU ELSŐBBSÉG (Auto módban, ha engedélyezett és nem tiltja leolvasztás-védelem)
      ├─ Direkt PV aktív (1..N klíma 100%-os PV-fedezettel, nem blokkolja lemerült akku retesz)
      │    └─ A PV által lefedett klímák fűtenek; a nem lefedett szobák maradnak a meleg pufferen!
      └─ Akku merítés aktív (SOC retesz KÉSZ, és vagy nincs meleg puffer, vagy buffer_priority_over_battery = KI)
           └─ Ütemezett klímák fűtenek akkuról soc_stop-ig
[9] HIDRAULIKUS FORRÁSVÁLASZTÁS (Enyhe / Hideg prioritási sorrend alapján)
      ├─ Meleg puffer (T_puffer >= buffer_min_temp) ──► Szivattyú (vagy Pump Eco) + Fancoilok / körök
      ├─ A2W hőszivattyú (T_külső >= a2w_bivalent_temp) ──► Közvetlen körre vagy puffer töltés (+PV boost)
      └─ Gázkazán ──► Közvetlen körre vagy puffer töltés (gas_buffer_min..max hiszterézissel)
[10] HA NINCS ELÉG HŐ A VIZES OLDALON (pl. hideg puffer, nincs A2W/gáz) ──► SPLIT KLÍMA TARTALÉK
      ├─ Nyaralás / Auto-Away aktív ──► Távolléti / nyaralási célhőfok (ac_away_target)
      ├─ Enyhe idő (T_külső >= outdoor_bivalent_temp) ──► Bivalens komfort (teljes órarendi hőfok)
      └─ Hideg idő (T_külső < outdoor_bivalent_temp)  ──► Minimum belső hőfok garancia:
                                                          klímák folyamatosan heat módban min(órarend, indoor_min_temp)
```

> **Fontos garancia:** Ha nincs begyújtva (vagy kihűlt a puffer) és van klíma a rendszerben, a ház **soha nem marad fűtés nélkül** — sem a napelemre, sem a lemerült akkura nem vár, hanem automatikusan átveszik a fűtést a klímák.

---

### 3.2 Összes üzemmód áttekintése

A vezérlő az alábbi **22 kanonikus üzemmódot** különbözteti meg (ezek jelennek meg a `sensor.*_operating_mode` szenzoron, a panel fejlécében és a kártyán):

| Belső kód | Magyar megjelenített név | Mikor aktív? |
| :--- | :--- | :--- |
| `pure_pv_heating` | Direkt PV ingyenfűtés | Napelemes többlet fűti a klímákat (`1..N` fokozatban) |
| `battery_heating` | Akkumulátoros klímafűtés | A házi akkumulátor látja el a klímákat (`soc_start` felett indul, `soc_stop`-nál lezár) |
| `fancoil_heating` | Puffer + Fancoil fűtés | Meleg pufferes vizes fűtés aktív (Pump Eco készenlétet és csőfelfutást is beleértve) |
| `a2w_heating` | A2W hőszivattyú fűtés | A levegő–víz központi hőszivattyú fűti a kört vagy a puffert |
| `a2w_pv_buffer_heating` | A2W PV puffer-tárolás | Napelemes többletből túlfűti az A2W a puffertartályt (`+a2w_pv_boost_delta`) |
| `gas_heating` | Gázkazán fűtés | A központi gázkazán fűti a kört vagy tölti a puffert |
| `gas_convector_heating` | Gázkonvektoros fűtés | Okos (`climate.*`/`switch.*`) vagy jelzőszenzorral figyelt passzív gázkonvektor fűt (`v2.5.0`) |
| `direct_electric_heating` | Közvetlen elektromos fűtés (SCOP 1) | Elektromos konvektor, hőlégbefúvó, infrapanel vagy fűtőfilm aktív (`v2.5.0`) |
| `bivalent_comfort_heating` | Bivalens klíma (enyhe idő) | Nincs vizes hő (vagy klíma van prioritásban), enyhe időben teljes órarendi klímafűtés |
| `min_temp_fallback_heating` | Minimum hőfok pótfűtés | Hideg puffer + hideg külső idő (`< bivalens`): folyamatos klímafűtés `min(órarend, indoor_min_temp)` szinten |
| `away_eco_heating` | Távolléti (Eco / Nyaralás) mód | Auto-Away vagy naptári Nyaralás aktív |
| `boost_heating` | Boost gyors felfűtés | Globális Boost aktív (`+boost_delta_temp`) |
| `cooling_pv` | Direkt PV ingyenhűtés | Nyári hűtés tiszta napelemes többletről |
| `cooling_battery` | Akkumulátoros hűtés | Nyári hűtés házi akkumulátorról |
| `cooling_ac` | Split klíma hűtés | Nyári hűtés split klímákkal |
| `cooling_a2w` | Központi A2W hűtés | Nyári vizes hűtés A2W hőszivattyúval (harmatpont-védelemmel) |
| `buffer_overheat_cooling` | Puffer vészhűtés! | Puffer elérte a vészhatárt (`≥ 80 °C`), kényszerített hőelvonás fancoilokkal |
| `frost_protection_only` | Fagyvédelem aktív! | Szünet/nyári tiltás közben egy helyiség a fagyvédelmi küszöb alá esett |
| `summer_standby` | Nyári készenlét | Külső hőmérséklet `≥ summer_outdoor_cutoff` (és nincs aktív hűtés) |
| `paused` | Szüneteltetve (Főkapcsoló KI) | A vezérlő főkapcsolója ki van kapcsolva |
| `sensor_fault` | Szenzorhiba (Fail-safe) | Konfigurált puffer- vagy visszatérő hőmérő `unavailable` / `unknown` |
| `standby` | Készenlét | Nincs aktuális fűtési/hűtési igény egyetlen zónában sem |

---

### 3.3 Napelem (PV) és akkumulátor logika

#### Pontos, valós terhelésalapú PV-fedezet számítás

A vezérlő **soha nem becsül fantom 0 W alapterhelést** az aktuális terhelésből való kivonogatással. Ehelyett valós inverter-mérésből számol (`pv_watts < 250 W` alatt eleve 0 klímát engedélyez):

* **Új klíma beléptetésekor** (amikor jelenleg $r$ klíma fut, és $c > r$ klímát vizsgál):
  $$P_{\text{várható}}(c) = P_{\text{terhelés}} + (c - r) \cdot P_{\text{klíma}}$$
  A beléptetéshez teljesülnie kell, hogy:
  $$\frac{P_{\text{PV}}}{P_{\text{várható}}(c)} \ge \frac{\text{pv\_coverage\_percent}}{100}$$
* **Futó fokozat tartásakor** ($c = r$): csak egy szűk, **3%-os** zajcsillapító sávot enged (`ratio_hold = (pv_coverage_percent - 3) / 100`), hogy pár wattos felhőingadozásra ne kapcsolgasson.
* **Lépcsőzetes visszavételkor** ($c < r$): a csökkentett terhelést konzervatívan becsüli, és megköveteli a teljes `pv_coverage_percent` arányt — ha pl. 100%-ra van állítva, és 2 klímáról 1-re esik vissza, a fennmaradó 1 klímát is 100%-ban fedeznie kell a napelemnek.

> **Példa `100%` PV-fedezetnél és `600 W` klímánkénti értéknél:**  
> Ha a ház aktuális terhelése `500 W` (0 futó klíma), az 1. klíma indításához $500 + 600 = \mathbf{1100\text{ W}}$ PV kell `pv_start_delay_sec` (pl. 120–180 mp) időn át. Ha közben ez az 1 klíma elindul, és a ház valós fogyasztása vele együtt `1050 W` lesz, a 2. klíma akkor indulhat, ha a PV eléri az $1050 + 600 = \mathbf{1650\text{ W}}$-ot.

#### A négy kulcsfontosságú PV/akku védelmi mechanizmus

1. **Valós idejű akku-lemerülés retesz (`soc_stop` → `soc_start`):**
   * Az integráció közvetlen eseményfigyelővel (`async_track_state_change_event`) figyeli a `battery_soc_sensor` változásait.
   * Ha a töltöttség két 30 mp-es ciklus között akár csak egy pillanatra is eléri a `soc_stop` értéket (pl. `21%`), a retesz **azonnal és perzisztensen** (HA újraindítás után is megőrizve) lezárja a merítést.
   * Innentől +1% visszaugrásra sem engedi újra a merítést — kizárólag akkor nyit ki ismét, amikor a SOC eléri a `soc_start` küszöböt (pl. `35%`). Addig az **Élő állapot** fülön a jelvény pontosan mutatja: `Akku merítés: Töltésre vár (21% → 35%)`.
2. **Lemerült akkunál a Direkt PV is várja meg az indulási SOC küszöböt (`pv_wait_battery_recharge`, alapból BE):**
   * Ha az akku lemerült és reteszelt állapotban van, addig a Direkt PV klímamód sem indul el (a nap tisztán az akkut tölti, a házat a meleg puffer viszi).
   * Ha ezt a kapcsolót kikapcsolod, lemerült akkunál a rendszer akkor is védi a cellákat: felhősödéskor a megszokott `pv_stop_delay_sec` (pl. 300 mp) helyett **`≤ soc_stop`-nál azonnal (`0 mp`)**, reteszelt sávban pedig **legfeljebb `30 mp`** alatt elengedi a klímát.
3. **Meleg puffer elsőbbsége az akkus klímafűtéssel szemben (`buffer_priority_over_battery`, alapból BE):**
   * Ha a puffer meleg (`≥ buffer_min_temp`), és a Direkt PV fedezet felhősödés vagy naplemente miatt megszűnik, a rendszer **visszaáll a meleg pufferre** ahelyett, hogy a klímákkal lemerítené az akkut.
   * Akkumulátoros klímafűtés ilyenkor csak akkor indul, ha a puffer már hideg — vagy ha szándékosan kikapcsolod ezt a pipát (pl. mert 60%+ SOC felett akkuról is akarsz fát spórolni).
4. **Részleges napelemes átállás (`pv_allow_partial_staging`, alapból BE) és Leolvasztás-védelem:**
   * **BE:** Ha 3 klíma van ütemezve, de a PV csak 1-et bír el 100%-ban, akkor az 1. (legmagasabb PV-prioritású) klíma szobájában szünetelteti a fancoilt és klímával fűt, míg a másik 2 szoba zavartalanul megy tovább a meleg pufferről.
   * **KI:** Meleg puffer mellett csak akkor vált PV-re, ha az **összes** ütemezett klímát egyszerre elbírja a napelem.
   * **Leolvasztás-védelem (`solar_pause_min_outdoor_enabled`):** Ha a külső hőmérséklet a határérték (alap: `-5 °C`) alá esik **és** a puffer meleg, a vezérlő nem vált át PV/akkus klímára (elkerülve a jegesedés/leolvasztás miatti fogyasztási csúcsokat — a napelem közben az akkut tölti). Hideg puffernél ez a védelem természetesen nem tiltja a klímákat.

---

### 3.4 Energiatakarékos szivattyú mód (Pump Eco)

Hagyományos pufferes fűtésnél a fűtőköri szivattyú sokszor akkor is folyamatosan keringeti a vizet, amikor minden szoba elérte a célhőfokát — ez nemcsak felesleges villanyfogyasztás, hanem a visszatérő ágon **összekeveri és tönkreteszi a puffertartály hőmérsékleti rétegződését**. A **Pump Eco** ezt oldja meg teljesen automatikusan, öntanuló módon.

#### A Pump Eco állapotgépe

| Állapot (`state`) | Mit csinál a szivattyú? | Mikor lép ide? |
| :--- | :--- | :--- |
| `active_demand` | **BE** | Legalább egy (nem PV-vel szüneteltetett) vizes szobának valós hőigénye van |
| `overrun` | **BE** (visszaszámlál) | Minden szoba elérte a célhőfokát, de még fut az utókeringetés (`overrun`) vagy a min. futásidő (`min_run`) |
| `eco_standby` | **KI** (megtakarít) | Nincs hőigény, az utókeringetés lejárt — a szivattyú áll, a megtakarított futásidő ketyeg |
| `min_off_hold` | **KI** (rángatásgátló) | Kisebb nem-sürgős igény érkezett, de még nem telt le a `min_off` pihenőidő (sürgős `-0,6 °C` alatti igény vagy kézi felülbírálás/Boost átugorja!) |
| `preheat` | **BE** (előforgatás) | A következő órarendi fűtésindulás vagy hőfokemelés `≤ számított előforgatási idő` percen belül jön |
| `buffer_cold` | **KI** | A puffer lehűlt `buffer_min_temp` alá |
| `depletion_latch` | **KI** (lemerülési retesz) | Hűlő puffernél nem teljesíthető a csőfelfutás vagy elakadt az előmelegítés (`v2.2.0`) — begyújtáskor magától old |
| `solar_paused` | **KI** | PV vagy akkus klímamód teljesen átvette a fűtést |
| `bypass_safety` | **BE** | Puffer túlmelegedés — a biztonság minden Eco szabályt felülír |
| `inactive` / `disabled` | Hagyományos logika | Nyári szünet / főkapcsoló KI, vagy a Pump Eco funkció ki van kapcsolva |

#### 72 órás folyamatos, $\Delta T$-normalizált csőállandó ($k$), hőcserélő-esés és hibavisszacsatolás (`v2.2.0`)

A Pump Eco még kikapcsolt állapotban is csendben méri a valódi hideg csőfelfutásokat: amikor a szivattyú stabilan meleg, élhető pufferről indul el egy legalább `return_min_temp - 2,5 °C`-os visszatérő csővel, leméri, hány perc (`eff_min`) alatt éri el a visszatérő víz a `return_min_temp` értéket.

* **Passzívan tanult hőcserélő-esés (`ΔT_HX`) — priming- és letapadásgátló-szűréssel (`v2.5.1`):** Ha van előremenő hőmérő (`flow_temp_sensor`), a rendszer üzemi keringetés közben folyamatosan tanulja a puffer és az osztó előremenő közötti hőesést ($\Delta T_{\text{HX}} = T_{\text{puffer}} - T_{\text{előremenő}}$), így a képlet a ténylegesen rendelkezésre álló előremenő vízzel számol ($T_{\text{forrás}} = T_{\text{puffer}} - \Delta T_{\text{HX}}$). A `v2.5.1`-től mind a tanulás (`_update_hx_drop_learning`), mind az `analytics.db` normál `hx_drop` / `ΔT` átlagolása **kizárja a cső-előkeringetési (`priming`) és heti letapadásgátló (`anti-seize`) perceket** — ezeket külön számlálóban tárolja és ok-jelölő markerekkel mutatja az Elemzés trendgrafikonon.
* **Külső hőmérséklet-skálázás (`outdoor_delta_t`):** A csővezetékek hőveszteségét a lakószobák átlaga és a külső hőmérséklet különbségéhez ($\Delta T_{\text{külső}}$) skálázza ($s_{\Delta T} = 0{,}70 + 0{,}30 \cdot \Delta T_{\text{külső}}/20$, `0,75–1,45` közé korlátozva).
* **72 órás gördülő ablak + súlyozott medián + önjavító hibakorrekció (`error_corr`):** Az elmúlt 72 óra mintáit (minimum 3 minta biztonsági hálóval, 48 órás felezésű súlyozással) **súlyozott mediánnal** dolgozza fel, így egyetlen kiugró mérés sem tudja elrontani a modellt, és folyamatosan követi az időjárás-változást. A megjósolt és a tényleges felfutási idő arányából önjavító korrekciós szorzót (`error_corr`, `0,70–1,40`) tart karban:
  $$t_{\text{előforgatás}} = \lceil k \cdot \text{error\_corr} \cdot s_{\Delta T} \cdot \frac{T_{\text{ret,min}} - T_{\text{ret,aktuális}}}{T_{\text{forrás}} - T_{\text{ret,min}}} + 1{,}5 \rceil \quad (\text{min. } 2\text{ perc, max. } 45\text{ perc})$$
* **Kétlépcsős korai előforgatás (`v2.2.0`):** A következő órafordulón érkező órarendi fűtésindulás/hőfokemelés mellett az aktív, de pihenő elsődleges szobák tanult lehűlési üteméből is előrejelzi, ha `0,01–0,40 °C`-on belül közelítenek a bekapcsolási küszöbhöz, és időben elindítja az előforgatást.
* **Megtakarított hő becslése (`kWh` és puffer `°C`, `v2.1.0`):** A `buffer_volume_liters` (pl. `900 l`) és a `pump_eco_idle_loss_kw` (`0,0` = automatikus: `1,8 kW` szelepnélküli köröknél, `0,8 kW` szelepesnél) alapján a rendszer kiszámolja a mai és összes megtakarított hőenergiát `kWh`-ban és a puffertartályra vetített `°C`-nyereségben is.

#### Kétirányú puffer élhetőségi kapu és lemerülési retesz (`v2.2.0`)

Hűlő puffernél a `buffer_min_temp` (pl. `40 °C`) környéki cső-előmelegítés sokszor csak feleslegesen elpazarolja a maradék meleget anélkül, hogy a visszatérő elérné a `return_min_temp` küszöböt. Ezt a **kétirányú élhetőségi kapu** két külön ágon kezeli:

* **Hűlő és stagnáló ág (`buffer_trend == cooling` / `≤ -0,5 °C/h`, valamint `v2.5.1`-től `TREND_STAGNATING`):**
  * **Nincs `-2 °C`-os túllövés:** A `-2 °C`-os priming-ráhagyás kizárólag aktívan **emelkedő** puffernél (`buffer_is_rising`) engedélyezett; hűlő vagy stagnáló puffernél a vezérlő soha nem engedi `buffer_min_temp` alá a keringetést.
  * **Előzetes megvalósíthatóság és stagnáló puffer szűrése (`stagnant_low_margin`, `v2.5.1`):** Cső-előmelegítés vagy Pump Eco `preheat` indítása előtt ellenőrzi, hogy a hűlési ütemmel marad-e elég idő a felfutásra és a minimális futásidőre, stagnáló puffernél megvan-e a `buffer_min_temp + max(2 °C, cold_start_margin)` tartalék, illetve a várható előremenő ($T_{\text{puffer}} - \Delta T_{\text{HX}}$) eléri-e legalább a `return_min_temp + 3 °C`-ot. Ha nem, el sem indítja a szivattyút.
  * **3 perces elakadás-figyelő (`priming_stalled`):** Ha hűlő vagy stagnáló puffernél előmelegítés közben 3 perc alatt nem emelkedik legalább `+0,2 °C`-ot a visszatérő (vagy az előremenő `< return_min_temp + 2,5 °C`), azonnal leállítja a keringetést és lezárja a **`depletion_latch`** reteszt (`Lemerült (retesz)`), átadva a terhelést a tartalék forrásnak (pl. split klímáknak).
* **Emelkedő / begyújtási ág (automatikus oldás):**
  * Begyújtáskor a retesz magától old, amint a puffer stabilan emelkedve eléri a `buffer_min_temp + pump_cold_start_margin` szintet (vagy intenzív felfűtésnél `≥ +1,5 °C/h` emelkedéssel a vetített előremenő eléri a `return_min_temp + 5 °C`-ot), illetve `buffer_min_temp + pump_cold_start_margin + 2 °C` felett feltétel nélkül.

#### Kiemelt védelmek a Pump Eco-ban

* **Teljes rendszer-tudatosság (`hydronic_carrying_load`):** Élhető (nem reteszelt) puffernél a vezérlő az `eco_standby`, `overrun`, `min_off_hold`, `preheat` és az `active_demand` állapotokat is aktív vizes üzemként ismeri fel — így a szivattyú parkolásakor **soha nem indítja be tévesen a klímákat**. Lemerülési retesz (`depletion_latch`) esetén viszont azonnal elengedi a terhelést a tartaléknak.
* **Külső szobahőmérő elsőbbsége:** Amint a szobahőmérő eléri a `célhőfok + 0,1 °C`-ot, a szoba igénye azonnal megszűnik akkor is, ha a fancoil saját belső érzékelője hidegebbet mérve még `hvac_action: heating` állapotot jelezne.
* **3-állapotú fancoil / tehetetlenség és kör-/fancoil-szelepzárás (`v2.5.2`):** Futó szivattyú mellett a rendszer külön választja az **Aktív fűtést** (fancoil ventilátor BE / nyitott radiátor — élénk narancs), a **Passzív átfolyást** (fancoil ventilátor KI, de nyitott körön kering a meleg víz — halvány borostyán szaggatott cső és `~ Passzív átfolyás` jelzés), a **Tehetetlenségi utóhőt** (leállás vagy szelepzárás utáni 15 perces túllendülés, amelyből tanulja a szoba `overshoot_c` értékét és védi a `cool_rate` modellt) és a **Zárt szelep** állapotot. Körszintű osztószelepnél és közös körön lévő több fancoil egyedi elzárószelepénél (`isolation_valve`) a kielégített egység szelepét hiszterézissel automatikusan lezárja, ilyenkor a SCADA és a kártya nem jelez hamis passzív átfolyást.

---

### 3.5 Nyári HVAC hűtés és harmatponti védelem

A rendszer a **Nyári profil** mellett teljes értékű hűtésvezérlést is biztosít (kézi **Hűtés** módban, vagy az `auto_summer_cooling` kapcsolóval automatikusan, ha `T_külső ≥ cooling_outdoor_start_temp`, kioldás `-1,5 °C` hiszterézissel):

* **Split klímás hűtés:** Támogatja a Direkt PV ingyenhűtést (`cooling_pv`), az akkumulátoros hűtést (`cooling_battery`) és a normál klímás hűtést (`cooling_ac`). A split klímákat a harmatpont-védelem **soha nem korlátozza**, mert a kondenzvizet a csepptálca elvezeti.
* **Központi A2W vizes hűtés és harmatponti védelem:**
  * Szobánként kiszámítja a harmatpontot a szoba hőmérsékletéből és páratartalmából (Magnus-formula; ha nincs külön szobai páratartalom-szenzor, a központi `indoor_humidity_sensor` értéket használja).
  * A legkritikusabb (legmagasabb) szobai harmatponthoz hozzáadja az `a2w_dew_point_margin` biztonsági tartalékot (alap `+2,0 °C`), és összehasonlítja az abszolút minimum vízhőfokkal (`a2w_cool_min_flow_temp`, alap `14,0 °C`):
    $$T_{\text{víz,biztonságos}} = \max(T_{\text{min,előremenő}},\ T_{\text{harmatpont,max}} + \Delta T_{\text{margin}})$$
  * Ha az A2W előremenő vízhőmérséklete ez alá esik, aktiválódik a **Harmatpont-védelem** (leállítja a vizes hűtést a penészedés és padlókicsapódás ellen, és csak `+1,0 °C` visszamelegedésnél engedi vissza).
* **Radiátoros körök automatikus leválasztása:** Az **Eszközök & Szobák → Több fűtőkör** blokkban minden körnél külön beállítható a **Nyári hűtés engedélyezve** (`allow_cooling`) pipa. Radiátoros köröknél hagyd **kikapcsolva** — hűtés üzemmódban a vezérlő automatikusan elzárja a radiátor kör szelepeit/reléjét, így csak a fancoilok vagy a padlófűtés kap hideg vizet.

---

### 3.6 Kézi felülbírálás, tükörtermosztátok és felhős klíma-védelem

#### Tükörtermosztátok két működési módja

| Mód | Hogyan működik? | Mikor használd? |
| :--- | :--- | :--- |
| **Aktív forrást követő (Hibrid / `follow_active`)** | A szoba fali termosztátja (pl. Zigbee termosztát) mindig a szobában **éppen fűtő/hűtő** eszköz valós szobacélját mutatja (klíma-eltolás nélkül, ping-pong mentesen). Ha kézzel eltekered, **szobaszintű felülbírálás** jön létre: fancoil és klíma közötti átadáskor is megmarad a kézzel beállított hőfok! | **Ajánlott**, ha egy szobában fancoil és klíma is van egy közös fali termosztáttal |
| **Eszközönkénti (`per_device`)** | A tükörtermosztát kizárólag egyetlen kiválasztott eszközhöz (pl. csak a fancoilhoz) kötődik, a szoba többi eszközét nem érinti | Ha külön termosztátod van eszközenként, vagy nem szobákba rendezett hőleadód van |

* **Csak kijelző (Gyerekzár / `wall_display_only`):** Bekapcsolva a fali termosztát mutatja a célhőfokot, de ha valaki eltekeri rajta a gombot, a vezérlő figyelmen kívül hagyja és visszaszinkronizálja.
* **Védelmi korlátok:** Az indulási türelmi ablak (`startup_grace_sec`, alap `120 mp`), az újracsatlakozási védelem (`60 mp` egy `unavailable` állapot után) és a felülbírálási sáv (`manual_override_min_temp`..`max_temp`, alap `17–26 °C`) kiszűrik a Zigbee/Wi-Fi visszacsatlakozási és véletlen hibákat.

#### Felhős klímák nyugtázás-védelme (`ack` és `temp_ack`) és öngyógyító kikapcsolás (`v1.9.6`–`v1.9.7`)

A felhős alapú klímák (pl. AUX Cloud, Gree, Midea) gyakran lassan (10–30 mp múlva) frissítik vissza az állapotukat, vagy időnként eldobnak egy csomagot.

* **Öngyógyító `OFF` és újraküldés:** A vezérlő **soha nem hagy ki** egy `off` parancsot egy még ténylegesen `heat` módban ragadt klímánál csak azért, mert az előző parancskulcs megegyezett.
* **Mód- (`ack`) és hőfok- (`temp_ack`) nyugtázás:** Ha a vezérlő kiküld egy `off` vagy egy `set_temperature` (`20 → 22 °C`) parancsot, megjegyzi, hogy a klíma visszaigazolta-e már. Ha a felhő késése miatt a klíma 15–30 mp múlva még a régi állapotát/hőfokát mutatja, a rendszer **nem csinál belőle hamis 120 perces kézi felülbírálást**, hanem tisztán újraküldi a parancsot. Ha viszont a felhasználó ténylegesen elállítja a klímát (akár nyugtázás után, akár közben egy teljesen új hőfokra), azt azonnal rögzíti valódi kézi felülbírálásként.

#### Csendes újraindulás — klíma-csipogás elleni védelem (`v2.2.2`)

A split klímák többsége minden beérkező parancsra hangjelzéssel (csipogással) reagál, még akkor is, ha az adott parancs nem változtat a beállításon. Ennek elkerülésére a vezérlő háromszintű csendes védelemmel indul:

* **Idempotens állapot-egyeztetés és `target_temp_step` kerekítés (`_apply_climate`):** Soha nem küld parancsot `unavailable` / `unknown` állapotú klímára. A kért célhőfokot a készülék saját `target_temp_step` lépcsőjéhez igazítja (pl. `1,0 °C`-os klímáknál egész fokra kerekít), és ha a klíma már a kívánt üzemmódban és célhőfokon áll, **egyetlen parancsot sem küld ki** — csendben szinkronizálja a belső memóriáját. Újraindítás után 60 mp-ig, ha a mód már egyezik, de a `temperature` attribútum még `None`, türelmesen megvárja a frissítést.
* **45 mp-es indulási szenzor-kivárás (boot settle guard):** Home Assistant újraindítás után 45 mp-ig nem kapcsolgatja át a klímákat, amíg a konfigurált külső hőmérő (vagy az automatikusan felvett HA `weather.*` entitás), a szobahőmérő, a PV vagy az akku szenzor még nem jelentett érvényes adatot *(a puffer-túlmelegedés és a fagyvédelem azonnal felülírja)*.
* **Csendes ventilátor-szinkron (`_apply_ac_fan_mode`):** Kivár, amíg a klíma jelenti a jelenlegi `fan_mode` attribútumát, és a szinonimákat (pl. `silent` / `quiet`) azonosnak tekinti.
* **90 mp-es indulási szenzor-türelem (`v2.1.0`):** A puffer és visszatérő szenzoroknál HA újraindítás után legalább 90 mp-ig nem dob téves `sensor_fault` riasztást.

#### Dinamikus klíma-kalibráció

Mivel a split klímák a mennyezet alatt mérnek, gyakran `2–3 °C`-kal melegebbet hisznek a szobában a valósnál. Ha a szobához tartozik külső hőmérő, a dinamikus kalibráció `dynamic_ac_calib_interval_min` percenként (ajánlott: **`10–15 perc`**) összehasonlítja a szobahőmérőt a célhőfokkal:
* Ha az eltérés meghaladja a `±0,6 °C`-ot, `±0,5 °C`-kal korrigálja a klímának küldött eltolást (maximum `±3,0 °C`-ig).
* **Három megőrzési mód:** `persist` (HA újraindítás és klímaleállás után is megmarad), `session` (futásidőben megmarad, újraindításkor 0 °C), `reset_on_start` (minden klímainduláskor 0 °C-ról tanul).
* **Automatikus szünet Boost alatt (`v1.9.7`):** Globális vagy szobai Boost közben a dinamikus kalibráció automatikusan szünetel és nullázza a mintavételi időzítőt, hogy a hirtelen `+2 °C`-os Boost-ugrás ne tekerje fel maradandóan `+3 °C`-ig a klíma eltolását.

---

### 3.7 Begyújtás-érzékelés, puffer trend és tűz-emlékeztető

* **Puffer trend:** Az elmúlt ~15 perc gördülő ablakából folyamatosan számolja a puffer hőmérsékletének változási sebességét (`°C/h`), és 3 állapotba sorolja: **Emelkedik** (`rising`), **Stagnál** (`stagnating`) vagy **Hűl** (`cooling`).
* **Begyújtás-érzékelés ($\Delta T$):** Amikor a vizes fűtés áll, a rendszer megjegyzi a puffer mélypontját (`buffer_min_since_stop`). Amint a puffer legalább `away_buffer_delta_t` értékkel (alap `+2,0 °C`) megemelkedik, a rendszer tudja, hogy begyújtottál: azonnal feloldja az Auto-Away módot és elnémítja a tűz-emlékeztetőt.
* **Begyújtás-emlékeztető (`hybrid_heating_fire_reminder`):** Ha a beállított időablakon belül (alap: `7:00–22:00`) a puffer a `fire_reminder_buffer_temp` (alap `45 °C`) alá esik, nem emelkedik, és vagy kint hideg van (`< bivalens`), vagy a korábban meleg puffer épp hűl (`fire_reminder_on_dying_fire`), a rendszer `hybrid_heating_fire_reminder` eseményt dob a Home Assistant buszra (legfeljebb 6 óránként egyszer). PV/akkus fűtés és aktív napkollektoros töltés alatt automatikusan némítható (`fire_reminder_mute_during_solar`).


### 3.8 Napkollektor (Solar Thermal) és A2W leolvasztás-érzékelés

#### Napkollektoros fűtés és HMV-támogatás (`has_solar_thermal`)
A napkollektor alrendszer háromféle hidraulikai bekötést támogat:
* **`main_buffer` (Közös fő puffertartályra kötve):** A kollektor hőcserélője közvetlenül a fűtési puffert tölti. Amikor a kollektor ténylegesen hőt ad át, a rendszer automatikusan elnémítja a *Begyújtás-emlékeztetőt* (ha a `fire_reminder_mute_during_solar` engedélyezett).
* **`own_buffer` (Saját külön tartályra / HMV pufferre kötve):** Saját hőmérővel (`solar_thermal_buffer_sensor`) figyeli a HMV/külön tartály hőfokát, és a `solar_thermal_max_temp` (alap `80 °C`) elérésekor leállítja a kollektorszivattyút forrásvédelem céljából.
* **`direct` (Közvetlen / monitoring mód):** Akkor is hasznos, ha a kollektor saját gyári vezérlővel fut, és a Home Assistantban csak az előremenő/visszatérő $\Delta T$ alapján akarod látni a hozamát (ekkor a `solar_thermal_pump_switch` üresen maradhat).

A kollektorszivattyú vezérlése egyszerű, megbízható $\Delta T$-hiszterézissel dolgozik:
* **Indítás:** ha $(T_{\text{kollektor előremenő}} - T_{\text{visszatérő}}) \ge \text{start\_delta}$ (alap `+6,0 °C`) **és** a céltartály még a `max_temp` alatt van.
* **Leállítás:** ha a $\Delta T \le \text{stop\_delta}$ (alap `+2,0 °C`) **vagy** a tartály elérte a `max_temp` korlátot.

#### A2W hőszivattyú automatikus leolvasztás-érzékelése
Ha a levegő–víz (A2W) hőszivattyúhoz meg van adva mind az előremenő (`a2w_flow_sensor`), mind a visszatérő (`a2w_return_sensor`) vízhőmérő, a vezérlő aktív fűtés közben automatikusan felismeri a kültéri egység leolvasztási ciklusát, amint az előremenő víz hőmérséklete `0,5 °C`-kal a visszatérő alá esik ($T_{\text{előremenő}} < T_{\text{visszatérő}} - 0{,}5\text{ °C}$). Ezt az állapotot a WebUI és a kártya élő telemetriája külön jelzi, így egy pillanat alatt látható, hogy a hőszivattyú épp nem meghibásodott, hanem leolvaszt.

### 3.9 Tiszta energiaspóroló motor (v2.0): Optimal Start/Stop, Előrejelzés, Fűtési görbe és Jelenlét

A `v2.0.0` kizárólag **fizikai hatásfokra és kWh-megtakarításra** optimalizál — szándékosan mentes minden pénzügyi, tarifa- vagy spot-ár logikától, 100%-ban lokálisan és országfüggetlenül működik:

* **Öntanuló szobafizika — Optimal Start és Optimal Stop:**
  * A vezérlő eseményalapon (csak valódi, `≥ 0,2 °C`-os elmozdulásnál, 10–60 perces ablakban) méri minden szoba fűtési és természetes lehűlési sebességét, **72 órás gördülő ablakban** súlyozott mediánnal (`v2.2.0`): a hűlést a külső $\Delta T$-re (`cool_rate_per_dt`), a fűtést a víz–szoba $\Delta T$-re (`heat_rate_per_wdt`) normalizálja. Ablaknyitás, Boost és másodlagos (`can_trigger_pump: false`) szobák automatikusan kizárva maradnak.
  * **Optimal Start (`optimal_start_enabled`):** Ha közeledik egy órarendi fűtésindulás vagy hőfokemelés (legfeljebb `optimal_start_max_lead_min` percen belül), a szoba tanult felfűtési sebességéből kiszámolja, pontosan hány perccel hamarabb kell elindulnia ahhoz, hogy a célóra kezdetére meglegyen a kívánt hőfok.
  * **Optimal Stop (`optimal_stop_enabled`):** Órarendi visszavétel vagy leállás előtt (`optimal_stop_max_lead_min` ablakon belül) a szoba lehűlési rátájából ellenőrzi, hogy fűtés nélkül is a komfortsávban marad-e a hőmérséklet — ha igen, időben leállítja a hőtermelőt és a szoba hőtehetetlenségén „kigurul”, megspórolva az utolsó 15–45 perc felesleges fűtését.
  * **Passzív napsütés-felismerés (`passive_solar_gain_guard`):** Ha egy déli szoba álló fűtés mellett is legalább `+0,25 °C / 30 perc` ütemben melegszik a besütő naptól és már a célhőfok `0,4 °C`-os közelében jár, visszafogja a ráindítást a túlfűtés elkerülésére.
* **PV- és időjárás-előrejelzés alapú energiamenedzsment:**
  * **Napsütés-kivárás (`forecast_solar_wait_enabled`):** Opcionális PV-előrejelző szenzor (`pv_forecast_sensor`, pl. Forecast.Solar vagy Solcast, W vagy kW — automatikusan konvertálva) bekötésével, ha erős napsütés érkezik (`≥ forecast_solar_wait_watts`) és a szoba csak csekély mértékben (`≤ forecast_solar_wait_delta`) van cél alatt, kivárja az ingyen napenergiát.
  * **Fagy előtti hőtárolás (`forecast_preheat_enabled`):** Ha az időjárás-előrejelzés kemény fagyot mutat (`≤ forecast_preheat_cold_temp`) és épp van aktív PV-többlet, célzottan `+forecast_preheat_delta` (`+0,5…+2,0 °C`) értékkel előretárolja a hőt a ház tömegében.
* **Időjárás-követő fűtési görbe (`weather_comp_enabled` — A2W / Gázkazán):**
  * Két végpont (`wc_outdoor_high → wc_flow_low` és `wc_outdoor_low → wc_flow_high`) közötti lineáris interpolációval plusz a legnagyobb szobai hőigény visszacsatolásával (`wc_room_feedback_gain`) dinamikusan számolja a szükséges legkisebb vízhőfok-célt — maximalizálva a hőszivattyú COP-ját és a kondenzációs gázkazán hatásfokát. A Beállítások → *Okos spórolás* aloldalon élő SVG mini-grafikon mutatja a görbét és a pillanatnyi munkapontot.
* **Szobánkénti jelenlét-alapú Eco visszavétel (`presence_sensor`):**
  * Az **Eszközök & Szobák** fülön bármely helyiséghez rendelhető saját jelenlét-érzékelő (`PIR`, `mmWave`, `binary_sensor.*`). Ha a szoba a beállított ideje (`presence_away_delay_min`, alap `45 perc`) üres, automatikusan `-presence_setback_delta` (`-1,5 °C`) takarékos hőfokra lép, belépéskor azonnal visszaállítva az órarendet.
* **24 órás grafikus üzemmód-idővonal (`timeline_24h`):**
  * A koordinátor tömörített szegmensekben gyűjti az elmúlt 24 óra forrásváltásait (beleértve a Pump Eco készenléti ablakokat is), amelyeket a SCADA főablak alatti színes idővonal jelenít meg. A `v2.2.3`-tól aktív klíma- vagy A2W-üzem közben a tényleges áramforrás alapján 4 külön színnel bontja szét a **100% PV ingyenes** (`≥95%`), a **részleges PV** (`10–94%`, PV + Akku/Hálózat), a **tiszta akkumulátoros** és a **hálózati (Grid)** szakaszokat — ugyanezt 60 mp-es felhőszűréssel a döntésnaplóban is rögzítve.

---

### 3.10 Közvetlen elektromos (SCOP 1), Gázkonvektoros fűtés és SCADA akku-szinkron (`v2.5.0`)

A `v2.5.0` két új, önálló hőtermelő alrendszerrel bővíti a motort, a fizikai hatásfokuk (SCOP 1 vs. hőszivattyú vs. helyi gáz) tiszteletben tartásával:

#### Közvetlen elektromos fűtés — SCOP 1 (`has_direct_electric`)
* **5 dedikált hőleadó típus és SCADA vektorikon:** Elektromos konvektor (`electric_convector`), elektromos hőlégbefúvó (`fan_heater`), infrapanel (`infrared_panel`), **elektromos hősugárzó (`radiant_heater`, `v2.4.1`)** és fűtőfilm / fűtőszőnyeg (`heating_film`).
* **Termosztátos (`climate.*`) és on-off (`switch.*`) vezérlés egyaránt:** Az egyszerű okoskonnektorra/relére kötött fűtőtestekhez nem szükséges külön `generic_thermostat` YAML-t barkácsolni — a vezérlő a szobahőmérő alapján saját hiszterézissel (alap `0,3 °C` be / `0,2 °C` ki) és kattogás elleni relévédelemmel (`direct_electric_min_switch_sec`, alap `120 mp`) szabályozza őket.
* **Eszközönkénti teljesítmény és több fokozat (`power_watts`, `power_stages`, `power_stage_entity`, `power_sensor`):**
  * Fix on-off fűtőtestnél (pl. `500 W`-os fürdőszobai infrapanel) elegendő a névleges wattértéket megadni.
  * Több fokozatú fűtőtestnél vesszővel megadhatók a fokozatok (pl. `500, 1000, 1500`) és opcionálisan egy **fokozatváltó entitás** (`select.*`, `input_select.*`, `number.*`, `input_number.*` vagy második fokozatot kapcsoló **`switch.*` / `input_boolean.*`** booster relé — amely a fűtő leállásakor automatikusan ki is kapcsol), továbbá egy **valós teljesítménymérő szenzor (`sensor.*`)** a pontos kWh-elszámoláshoz.
* **SCOP 1 prioritás, PV-többlet dump-load és akkumulátor-védelem:**
  * Hatásfoka miatt mindig a meleg puffer, a hőszivattyúk (A2W / Split klíma) és a gáz mögött áll.
  * **PV-többlet dump-load (`direct_electric_pv_dump`, alap: BE):** Ha a napelem feleslege a klímák felett is megmarad, a rendszer automatikusan elindítja a közvetlen elektromos fűtőket, több fokozat esetén a maradék PV-többletbe még beleférő legmagasabb fokozaton.
  * **Akkumulátor-védelem (`direct_electric_allow_battery`, alap: KI):** Megakadályozza, hogy egy 1,5–2 kW-os ellenállásos fűtőtest feleslegesen lemerítse az akkut, ha a szobában más forrás is elérhető.
  * **4 színű áramforrás-követés:** Aktív futáskor a SCOP 1 fűtők is megjelennek a 24 órás idővonal, a SCADA és az SQLite Elemzés 4 színű áramforrás-bontásában (**100% PV** / **Részleges PV** / **Akku** / **Grid**).
* **„Csak fagyvédelem” mód (`frost_only`) és eszközönkénti fagyvédelmi fokozat/kizárás (`frost_behavior`, `v2.5.0`):** Az *Eszközök & Szobák* fülön eszközönként bepipálható a `frost_only` (teljesen kizárja az automata órarendből és a PV dump-loadból), mellette pedig külön választható a fagyvédelmi viselkedés: **Teljes teljesítmény (`full`)**, **1-es / legkisebb fokozat (`min_stage`)** (pl. több fokozatú hőlégbefúvó csak 1-es fokozaton fűthet fagyvédelemkor), vagy **Kizárva fagyvédelemből (`exclude`)** — miközben mindegyik eszköz **a Lovelace kártyáról vagy a SCADA szobafiókból kézzel bármikor és bármilyen fokozaton elindítható** még állandóan `KI` órarend mellett is.

#### Gázkonvektoros fűtés (`has_gas_convector`) — Okos és Passzív (buta) mód
* **Okos gázkonvektorok (`gas_convector_entities`):** `climate.*` vagy relés `switch.*` vezérlés teljes órarenddel, hiszterézissel és relévédelemmel (`gas_convector_min_switch_sec`, alap `180 mp`). Ha a szobában a meleg puffer, a klíma vagy a PV-többlet épp elviszi a terhelést, az okos gázkonvektor automatikusan átadja a helyet.
* **Passzív (entitás nélküli) fűtőeszközök (`passive_gas_convectors`, `v2.4.1`–`v2.5.0`):** Az *Eszközök & Szobák* → **🔥 Passzív (entitás nélküli) fűtőeszközök** kártya mindig elérhető külön Beállítások-kapcsoló nélkül is, saját típusválasztóval (Gázkonvektor, Elektromos konvektor, Hősugárzó, Infrapanel, Hőlégbefúvó, Fűtőfilm, Radiátor):
  * **Szelep nélküli vizes hőleadó (`follow_pump`, `v2.5.0`):** Radiátor / Fancoil / Padlófűtés / Mennyezet típusnál a jelzőszenzor legördülőben választható a **🔄 Fő szivattyúval együtt megy (nincs szelep)** opció — külön csőhőmérő és `⚠` figyelmeztetés nélkül, tisztán együtt világít a központi vizes fűtéssel a SCADA szobakártyán.
  * **Jelzőszenzorral:** Rendelj mellé felületi/közeli hőmérőt (`sensor.*`, alapértelmezett küszöb `≥ 38 °C`, `2 °C` leállási hiszterézissel) vagy bimetálos/ESP bináris kapcsolót (`binary_sensor.*`). Amint aktív lángot/meleget észlel, **letiltja az ugyanabban a szobában lévő okos fűtők egymásra fűtését**, megjelenik a SCADA szobakártyán, és bekerül az SQLite gázórák közé.
  * **Jelzőszenzor nélkül (vagy `unavailable` szenzorral):** A rendszer engedi felvenni, de **szigorúan kizárja minden fűtés- és egymásra fűtés számításból** (`unmonitored = true`), figyelmeztetést dob a **Konfiguráció ellenőrzőben**, a **SCADA szobakártyán szaggatott sárga/piros kerettel és `⚠ Gázkonv.` jelvénnyel** jelzi a hibát, a szobára kattintva pedig a **konfigurációs fiók tetején piros hibaüzenetet és közvetlen javító gombot** jelenít meg.

#### SCADA akkumulátor powerline és lakat (`🔒`) szinkron (`v2.3.1` → `v2.5.0`)
* A SCADA *Napelem/Akkumulátor → Inverter* összekötő vonala, az inverter kerete és a klíma/elektromos ágak most már a `coordinator.py` valós `electric_power_source` besorolását követik. Ha kényszerített/bivalens fűtés közben a hiszterézis-retesz alatt, de `soc_stop` felett ténylegesen az akku táplálja a fogyasztót, a félrevezető narancs lakat (`🔒`) eltűnik, a kártya és a vezeték **világoskék animációra** vált `🔋 %` címkével, teljes 4 színű összhangban a 24 órás idővonallal.

---

## 4. A WebUI felület és az összes beállítás (v2.0 kategória-menü)

### 4.1 A vezérlőpanel 9 füle

A bal oldalsáv **Hibrid Fűtés** menüpontjára kattintva nyílik meg a teljes vezérlőpanel. A fejléc bal oldalán (a verziószám mellett) a `v2.5.1`-től elérhető a **`🤖 AI`** gomb (zöld/piros anomália-jelző pöttyel) és két önálló jelvény: **`🧠 ML-DB`** (aktív numerikus adatgyűjtés) és **`🔗 AI-LINK`** (aktív AI–ML híd, alapból kikapcsolva). A fejléc jobb oldalán mindig elérhető a **Főkapcsoló (`Automata: BE/KI`)**, a **Vezérlési mód választó** (`Auto`, `Komfort`, `Hűtés`, `Szünet`), a globális **Boost**, az **Auto-Away** gyorskapcsoló és a **Frissítés** gomb.

| Fül neve | Funkciók és lehetőségek |
| :--- | :--- |
| **1. Élő állapot (Grafikus SCADA)** | **Dinamikus, 100% lokális SVG folyamatábra** (csak a meglévő hardverekkel és valós bekötésekkel): animált csőáramlások, rétegződő puffer belső hőcserélővel (`HX` hőlépcső + `kWh / °C` megtakarítás), forgó szivattyú-járókerék, 4 színű inverter/powerline és valós akku-merítés jelzés (`v2.5.0`), szobai fancoil/radiátor/padlófűtés/klíma + új **SCOP 1** és **Gázkonvektor** vektorikonok (jelzőszenzor nélküli passzív konvektornál szaggatott `⚠` figyelmeztetéssel). Kattintásra becsúszó **rátapintós oldalfiók** (közvetlen elektromos/gázkonvektor kézi BE/KI + fokozatváltó gombokkal és piros konfig-hiba dobozzal), **24 órás 4 színű idővonal** és **50 soros döntésnapló**. |
| **2. Órarend (1–4 hét)** | Külön **Téli** és **Nyári** szezonális profil (1–4 hetes rotáció), a `v2.5.0`-tól **2 al-füllel**: **📋 Fő órarend** (alapértelmezetten minden eszközre érvényes, chipekkel mutatva mely eszközök követik a Fő és melyek a Saját táblát) + **🎛 Eszközönkénti órarendek** (*Saját órarend használata* pipával és biztonságos migrációval a meglévő egyedi órarendekhez). **Oda-vissza másolás** (Fő ↔ Eszköz ↔ Összes), **kattintásos, nem egymás utáni többórás kijelölés** (`Shift+kattintás` tartomány, *Összes / Megfordítás / Törlés*) a közvetlen egyenkénti szerkesztés megtartásával, plusz JSON export/import. |
| **3. Különleges napok / Nyaralás** | Dátumtartományok (pl. ünnepek, szabadság, egyedi napok) felvétele. 3 típus: *Másik ciklusnap használata* (pl. ünnepnapon vasárnapi menetrend), *Egyedi 24 órás sablon alkalmazása*, vagy *Nyaralás / Távollét* (fix hőfok + opcionális hazaérkezési előfűtés órája). Egykattintásos **Magyar ünnepnapok betöltése** gomb. |
| **4. Egyedi sablonok** | Tetszőleges számú 24 órás sablon létrehozása (pl. *Home Office*, *Vendégek*, *Karácsony*). Egy sablon hozzárendelhető különleges naphoz, vagy a Dashboard kártyáról / `select.*_schedule_template` entitásról bármikor azonnal aktiválható. |
| **5. Öntanuló** | Háttérben futó passzív órarend-rögzítő (akkor is mér, ha az Automatika szünetel!). Két mód: **Heti rotációs ciklus (1 nap – 4 hét)** vagy **Egyedi 24 órás sablon** rögzítése. Valós idejű órás előnézet, majd megerősítéssel beilleszthető a Téli vagy Nyári profilba (csak a mintavételezett órák frissítésével vagy teljes felülírással). |
| **6. Eszközök & Szobák** | Helyiségek (virtuális szobatermosztátok), külső hőmérők, páratartalom, tükörtermosztátok, eltolás, hiszterézis, ablakérzékelők, PV-prioritás, **SCOP 1 teljesítmény / több fokozat / fokozatváltó entitás / wattmérő / `Csak fagyvédelem`**, **🔥 Passzív (buta) gázkonvektorok** tábla, több fűtőkör (zónaszelepek) és automatikus **Konfiguráció ellenőrző**. |
| **7. Beállítások (v2.0 kategória-menü)** | Bal oldali 7 kategóriás menü (*Rendszer & Bekötés*, *Hőforrások & Puffer*, *Napelem & Akku*, *Komfort & Gyerekzár*, *Okos spórolás*, *Adatbázis karbantartás*, *Biztonság & Mentés*), **azonnali élő kereső** mind a 153 paraméterre, **„Csak a módosítottak”** szűrő narancs jelölőpöttyel és kategória-visszaállítással, **Alap / Mérnöki** szétválasztás, **4 Rendszer-sablon** (gyors indítóprofil), élő PV/akku és fűtési görbe mini-előnézet, valamint Teljes konfig mentés/visszaállítás. Mobilon/Companion Appban a fejléc bal szélén automatikus **`☰` hamburger gomb** nyitja az oldalsávot, a cím pedig felhasználónként követi a nyelvet (`Hibrid Fűtés` ↔ `Hybrid Heating`). |
| **8. Működés és entitások** | Áttekintő referencia az aktív entitásokról, a Dry-Run tesztmód gyorskapcsolójáról, a rendszerlogikáról, valamint a **két különálló (magyar és angol) kézikönyv közvetlen GitHubos letöltéséről és megnyitásáról** (`v1.9.8+`). |
| **9. Elemzés (`v2.3.0`–`v2.5.1`)** | Saját, helyi WAL-módú SQLite adatbázisra épülő történeti statisztika (`24 óra / 7 nap / 30 nap / Szezon`), KPI kártyák, 100% lokális interaktív SVG grafikonok kapcsolható jelmagyarázattal — a hőcserélő-esés (`hx_drop`) trenden `v2.5.1`-től külön **ok-jelölő markerekkel és részletes tooltipekkel** (`◆` priming, `▲` letapadásgátló, `■` stagnáló puffer) —, 72 órás Pump Eco diagnosztika és SQLite eseménynapló. |

---

### 4.2 Eszközök, szobák, hiszterézis és fűtőkörök

Az **Eszközök & Szobák** fül a mindennapi kényelem lelke. Négy fő összecsukható blokkból áll:

1. **Helyiségek / Zónák és tükörtermosztátok:**
   * Vond egy helyiségbe az egy légtérben lévő hőtermelőket (pl. `Ebédlő`: `climate.ebedlo_fancoil` + `climate.ebedlo_klima`).
   * Rendelj hozzá **külső szobahőmérőt** (ezt használja a fagyvédelem, a hiszterézis, a Pump Eco és a dinamikus klíma-kalibráció is) és opcionálisan **szobai páratartalom-szenzort** (A2W hűtés harmatpont-számításához).
   * **Szobánkénti fagyvédelem (`frost_enabled` / `frost_temp`, `v2.1.0`):** Minden szobánál külön kikapcsolható a fagyvédelem vagy megadható egyedi hőfok (`3,0–20,0 °C`, üresen a globális fagyvédelmi küszöb érvényes — pl. garázsban `8 °C`, lakószobában `16 °C`).
   * Minden felvett szobához a Home Assistant automatikusan létrehoz egy **virtuális szobatermosztátot** (`climate.<szoba_neve>`), amely egyetlen entitás mögé rejti a fancoil–klíma átadást!
2. **Eszközök, eltolás, hiszterézis, ablakérzékelők és PV-prioritás:**
   * **Statikus eltolás (`temp_offset`):** Fix korrekció a készüléknek küldött hőfokra (pl. `+1,0 °C`, ha a készülék mindig 1 fokkal kevesebbre fűt).
   * **Hiszterézis (Be / Ki °C — Haladó nézetben):**
     * **`0,0 / 0,0 °C`:** Az eszköz saját belső termosztátja szabályoz. **Home Assistant `generic_thermostat` entitásoknál mindig hagyd `0 / 0`-n** a dupla szabályozás elkerülésére!
     * **Radiátor / padlófűtés (nagy hőtehetetlenség):** Ajánlott **`Be 0,5 °C / Ki 0,0 °C`** (a célhőfok elérésekor zár, nem fűt túl).
     * **Fali termosztátos fancoil (külső hőmérővel):** Ajánlott **`Be 0,3 °C / Ki 0,3 °C`**.
     * **Inverteres split klíma:** Szándékosan tiltva van — a ki-be kapcsolgatás rontja a COP-ot és koptatja a kompresszort; helyette az Eltolás + Dinamikus klíma-kalibráció való rá.
   * **Ablak-/ajtóérzékelők:** Több `binary_sensor.*` is hozzárendelhető egy eszközhöz. Bármelyik kinyílik, `window_open_delay_sec` után szünetel a fűtés/hűtés; csak akkor indul újra, ha az összes csukva marad `window_close_delay_sec` ideig.
   * **Szivattyú- és előfűtés-indítási engedély (`can_trigger_pump`, `v2.0.6`):** Vizes hőleadónként kapcsolható (alap: `BE`). Ha kikapcsolod (pl. Műhely, garázs, mellékhelyiség — *„potyautas / másodlagos zóna”*), a helyiség önmagában nem indítja el a szivattyút és a Pump Eco előforgatást (és ki van zárva a szobai fűtés-tanulásból), csak akkor fűt, ha egy elsődleges lakószoba miatt amúgy is megy a keringetés.
   * **PV-prioritás:** Meghatározza, hogy részleges napelemes többletnél milyen sorrendben induljanak a split klímák és a SCOP 1 fűtőtestek.
   * **SCOP 1 teljesítmény, fokozatok és „Csak fagyvédelem” (`v2.5.0`):** Közvetlen elektromos eszközöknél itt adható meg a hőleadó típusa (`Elektromos konvektor` / `Hőlégbefúvó` / `Infrapanel` / `Fűtőfilm`), a névleges teljesítmény (W), a több fokozat listája (pl. `500, 1000, 1500`), az opcionális fokozatváltó entitás (`select`/`number`/`switch`), a valós wattmérő szenzor, valamint a **`❄ Csak fagyvédelem` (`frost_only`)** pipa.
3. **Passzív (buta) gázkonvektorok (`v2.5.0`, ha aktív a Gázkonvektor alrendszer):**
   * Kézi vezérlésű gázkonvektorok felvétele szobához rendelve, opcionális fűtésjelző szenzorral (`sensor.*` felületi hőmérő egyedi `°C` küszöbbel vagy `binary_sensor.*` bimetálos/ESP kapcsoló). Jelzőszenzor nélkül is menthető, ilyenkor sárga kiemeléssel figyelmeztet, kimarad a fűtésmatekból, és a SCADA ábrán is `⚠` hibaikonnal jelenik meg.
4. **Több fűtőkör (Haladó nézetben vagy ha már van kör):**
   * Zónaszelepek, mágnesszelepek, körszivattyúk vagy keverőszelep-entitások (`switch.*`, `valve.*`, `number.*`) vezérlése.
   * Minden körhöz megadható saját visszatérő hőmérő, az automatikus zárás (`auto_shutoff`), a körbe tartozó fancoilok/termosztátok és a **Nyári hűtés engedélyezve** (`allow_cooling`) opció.

---

### 4.3 Rendszerbeállítások teljes paraméter-referencia (v2.0 kategória-menü)

> *Jelölések:* A **Nézet** oszlop mutatja, hogy a paraméter **Egyszerű** nézetben is látható, vagy csak **Haladó** nézetben jelenik meg.

#### 1. blokk — Aktív alrendszerek (Semmi sem kötelező)

| UI megnevezés | Belső kulcs | Alapért. | Magyarázat |
| :--- | :--- | :--- | :--- |
| Puffertartály / vegyestüzelésű kazán | `has_buffer` | Inferred | Bekapcsolja a pufferszenzor, vészhűtés, trend és begyújtás-jelző blokkokat |
| Fancoilok / vizes fűtőkörök | `has_fancoils` | Inferred | Bekapcsolja a vizes hőleadók, visszatérő küszöb, szivattyú és Pump Eco kezelését |
| Split klímák / hőszivattyúk | `has_acs` | Inferred | Bekapcsolja a split klímák, bivalens átadás, éjszakai ventilátor és dinamikus kalibráció kezelését |
| Napelemes rendszer (PV) | `has_pv` | Inferred | Bekapcsolja a Direkt PV klíma-lépcsőzést és az A2W PV puffer-túlfűtést |
| Akkumulátoros tároló | `has_battery` | Inferred | Bekapcsolja a SOC hiszterézist, valós idejű lemerülés-reteszt és akkus klímamódot |
| Napkollektoros fűtés | `has_solar_thermal` | `false` | Bekapcsolja a napkollektor $\Delta T$ szivattyúvezérlését és felügyeletét |
| Levegő–víz (A2W) központi hőszivattyú | `has_a2w_heatpump` | `false` | Bekapcsolja a központi A2W hőszivattyú fűtés/PV-töltés/hűtés vezérlését |
| Gázközponti fűtés (gázkazán) | `has_gas_boiler` | `false` | Bekapcsolja a gázkazán vezérlését (közvetlen vagy pufferes bekötéssel) |
| Közvetlen elektromos fűtés (SCOP 1) | `has_direct_electric` | Inferred | Bekapcsolja az elektromos konvektor, hőlégbefúvó, infrapanel és fűtőfilm vezérlését (`v2.5.0`) |
| Gázkonvektoros fűtés | `has_gas_convector` | Inferred | Bekapcsolja az okos (`climate`/`switch`) és a jelzőszenzoros passzív gázkonvektorokat (`v2.5.0`) |

#### 2. blokk — Entitások hozzárendelése

| UI megnevezés | Belső kulcs | Kötelező? | Megjegyzés |
| :--- | :--- | :--- | :--- |
| Puffertartály hőmérséklet szenzor | `buffer_temp_sensor` | Pufferhez | A tartály felső/fő hőmérője (`°C`) |
| Visszatérő ág hőmérséklet szenzor | `return_temp_sensor` | Fancoilhoz | A fűtőkör visszatérő csőhőmérője (`°C`); ez védi a fancoilt a hideg befúvástól |
| Fűtőköri szivattyú kapcsoló | `pump_switch` | Opcionális | `switch.*` relé a fő keringető szivattyúhoz |
| Fancoil / vizes termosztátok | `fancoil_climates` | Vizes körhöz | Összes vizes hőleadó `climate.*` entitása |
| Klíma termosztátok | `ac_climates` | Klímákhoz | Összes split klíma `climate.*` entitása |
| Közvetlen elektromos fűtőeszközök | `direct_electric_entities` | SCOP 1-hez | Összes közvetlen elektromos `climate.*` termosztát és `switch.*` on-off relé (`v2.5.0`) |
| Okos gázkonvektorok | `gas_convector_entities` | Gázkonv.-hoz | Összes okos gázkonvektor `climate.*` vagy `switch.*` entitása (`v2.5.0`) |
| Napelem össztermelés (W) | `pv_power_sensor` | PV-hez | Pillanatnyi PV teljesítmény Wattban |
| Ház összfogyasztása / Load (W) | `load_power_sensor` | PV-hez | Inverter házterhelés (Load) Wattban |
| Akkumulátor töltöttség (%) | `battery_soc_sensor` | Akkuhoz | Akkumulátor SOC `%`-ban (valós idejű eseményfigyeléssel) |
| Akkumulátor teljesítmény (W) | `battery_power_sensor` | Opcionális | Előjeles akku töltés/merítés Watt szenzor (`battery_power_invert_sign` előjel-fordítással pl. Deye inverterhez; üresen `PV − Ház` becslés, `v2.5.0`) |
| Belső referencia hőmérséklet | `indoor_temp_sensor` | Opcionális | Ha üres, a vezérlő automatikusan a szobahőmérők átlagát számolja |
| Belső referencia páratartalom (%) | `indoor_humidity_sensor` | A2W hűtéshez | Globális tartalék páratartalom a harmatponti számításhoz |
| Külső hőmérő vagy időjárás | `outdoor_temp_sensor` | Opcionális | Ha üres, automatikusan `weather.forecast_home` |
| Opcionális jelenlét entitás | `presence_entity` | Opcionális | Pl. `zone.home` vagy `binary_sensor.valaki_itthon` (Auto-Away-hez) |
| Átveendő régi automatizációk | `legacy_automations` | Opcionális | Futás közben automatikusan leállított `automation.*` entitások |

#### 3. blokk — Általános, szellőztetés, kézi felülbírálás és Gyerek kártya

| UI megnevezés | Belső kulcs | Alapért. | Nézet | Részletes magyarázat |
| :--- | :--- | :--- | :--- | :--- |
| Fagyvédelem (min. 16 °C) | `frost_protection_temp` | `16,0 °C` | Egyszerű | Abszolút alsó biztonsági küszöb (kód szinten sem vihető `16 °C` alá) |
| Nyári leállási külső hőfok (°C) | `summer_outdoor_cutoff` | `18,0 °C` | Egyszerű | Efelett téli fűtés tiltva (`summer_standby`); `-1,5 °C` hiszterézissel old ki |
| Kézi felülbírálás tartása (perc) | `manual_override_minutes` | `120` | Egyszerű | Ennyi percig tartja a kézzel eltekert hőfokot (`0` = kézi figyelés kikapcsolva) |
| Ablaknyitás szüneteltetési késleltetés (mp) | `window_open_delay_sec` | `30` | Haladó | Rövid ajtó-/ablaknyitásra ne kapcsoljon le feleslegesen (`0–600 mp`) |
| Ablakzárás újraindítási késleltetés (mp) | `window_close_delay_sec` | `10` | Haladó | Zárás után ennyi másodperccel indítja újra a fűtést (`0–600 mp`) |
| Indulási türelmi ablak (mp) | `startup_grace_sec` | `120` | Haladó | HA újraindítás után ennyi ideig figyelmen kívül hagyja a külső termosztátok ugrásait |
| Régi kézi felülbírálások törlése újraindításkor | `clear_overrides_on_restart` | `false` (`v2.5.2`) | Haladó | Alapértelmezetten **`false`** — HA újraindításkor megőrzi a még le nem járt kézi termosztát-felülírásokat és a futó Boostot; bepipálva tiszta órarenddel indul |
| Kézi felülbírálás min / max hőfok (°C) | `manual_override_min_temp` / `manual_override_max_temp` | `17,0` / `26,0` | Haladó | Ezen a sávon kívüli téves/hibás termosztát-értékeket a vezérlő elutasítja |
| Gyerek kártya állandó engedélyezése | `kids_control_enabled` | `false` | Egyszerű | Ha `false`, a Gyerek kártya zárolt, amíg nem engedélyezed vagy nem írják be a PIN-t |
| Gyerek kártya min / max hőfok (°C) | `kids_min_temp` / `kids_max_temp` | `19,5` / `23,0` | Egyszerű | Kemény sávkorlát a Gyerek kártya csúszkájához (backend oldalon is kényszerítve!) |
| Szülői PIN kód | `kids_pin` | `""` | Egyszerű | 4–8 számjegyű kód a fali tableten történő ideiglenes feloldáshoz (backend ellenőrzi) |
| PIN feloldás időtartama (perc) | `kids_pin_unlock_min` | `15` | Haladó | Ennyi perc után a PIN-nel feloldott Gyerek kártya magától visszazár |
| Diagnosztikai entitások (Recorder) | `enable_diagnostics` | `false` | Haladó | Bekapcsolva létrehozza a kWh/üzemóra/lefedettség/$\Delta T$ statisztikai HA szenzorokat |

#### 4. blokk — Puffer, szivattyú és vizes kör beállítások (beleértve a Pump Eco-t)

| UI megnevezés | Belső kulcs | Alapért. | Nézet | Részletes magyarázat |
| :--- | :--- | :--- | :--- | :--- |
| Puffer minimum (°C) | `buffer_min_temp` | `40,0 °C` | Egyszerű | Ez alatt a puffer hidegnek számít (újrainduláshoz `+1,5 °C` hiszterézis, kivéve Eco módban) |
| Puffer vészhőelvonás (°C) | `buffer_max_safety_temp` | `80,0 °C` | Egyszerű | Efelett azonnali vészhűtés minden fancoillal; `−4,0 °C`-nál old ki |
| Visszatérő minimum (°C) | `return_min_temp` | `30,0 °C` | Egyszerű | A fancoilok csak efelett indulnak el, így nem fújnak hideg levegőt csőfelfutáskor |
| Szivattyú automatikus lekapcsolása | `pump_auto_shutoff` | `false` | Egyszerű | Hideg puffernél vagy PV/akkus szünetnél lekapcsolja a szivattyút |
| Heti szivattyú-megjáratás (2 perc) | `pump_antiseize_enabled` | `true` | Haladó | Ha a szivattyú 7 napja nem ment, délben (`12:00`) 2 percre megjáratja letapadás ellen |
| **Pump Eco engedélyezése** | `pump_eco_enabled` | `false` | Egyszerű | Igényvezérelt szivattyú-leállítás, rétegződés-megőrzés és előforgatás |
| Előforgatás módja | `pump_eco_mode` | `auto` | Egyszerű | `auto` (öntanuló csőállandó 3 minta után) vagy `manual` (fix perc) |
| Előforgatási idő fűtés előtt (perc) | `pump_eco_preheat_min` | `10` | Egyszerű | Manuális módnál fix idő; Automata módnál az első 3 minta közbeni alapérték |
| Minimum szivattyú futásidő (perc) | `pump_eco_min_run_min` | `10` | Haladó | Rángatásgátló: bekapcsolás után ennyi ideig legalább megy a szivattyú |
| Minimum szivattyú állásidő (perc) | `pump_eco_min_off_min` | `15` | Haladó | Rángatásgátló: leállás után normál igénnyel ennyi ideig pihen (sürgős igény átugorja) |
| Utókeringetés fűtés után (perc) | `pump_eco_overrun_min` | `2` | Haladó | Igény megszűnése után ennyi percig még keringet, majd `eco_standby`-ba lép |
| Puffertartály térfogata (liter) (`v2.1.0`) | `buffer_volume_liters` | `500 l` | Alap | A tartály űrtartalma (`50–10000 l`, pl. `900 l`) — ebből számolja a Pump Eco a megtakarított `kWh`-hoz tartozó puffer `°C`-nyereséget |
| Üresjárati keringetési veszteség (kW) (`v2.1.0`) | `pump_eco_idle_loss_kw` | `0,0` (Auto) | Mérnöki | A felesleges szivattyú-keringetés becsült hővesztesége (`0,0–10,0 kW`); `0,0` értéknél automatikus (`1,8 kW` szelepnélküli köröknél, `0,8 kW` zónaszelepes rendszernél) |

#### 5. blokk — Napelem (PV) és akkumulátor beállítások

| UI megnevezés | Belső kulcs | Alapért. | Nézet | Részletes magyarázat |
| :--- | :--- | :--- | :--- | :--- |
| Szükséges PV-fedezet (%) | `pv_coverage_percent` | `100` | Egyszerű | A `(házterhelés + induló klímák)` hány százalékát kell fedeznie a PV-nek. **Tiszta ingyenfűtéshez: `100%`!** |
| Becsült fogyasztás klímánként (W) | `ac_unit_watts` | `700` | Egyszerű | Egy újonnan belépő klíma várható teljesítménye (ajánlott: `500–700 W`) |
| Direkt PV indítási késleltetés (mp) | `pv_start_delay_sec` | `180` | Egyszerű | Ennyi ideig kell folyamatosan fennállnia a PV-fedezetnek indulás előtt (rövid felhőrés szűrése) |
| Direkt PV leállási / felhő késleltetés (mp) | `pv_stop_delay_sec` | `300` | Egyszerű | Felhősödéskor ennyi ideig tartja a PV módot (ajánlott meleg puffernél: `120–180 mp`) |
| Akku merítés indítási SOC (%) | `soc_start_percent` | `35` | Egyszerű | Ezen töltöttség elérésekor nyit ki az akkus merítés retesze |
| Akku merítés leállítási SOC (%) | `soc_stop_percent` | `30` | Egyszerű | Ennek elérésekor azonnal (valós időben) lezárja az akkut `soc_start`-ig |
| PV / akkus klímamód alatt szüneteltesse a fancoilokat | `solar_pauses_fancoil` | `true` | Egyszerű | A napelemről/akkuról fűtött szobákban leállítja a fancoilt (a puffer hőjét megőrzi) |
| Meleg puffer elsőbbsége az akkus klímával szemben | `buffer_priority_over_battery` | `true` | Egyszerű | PV eltűnésekor meleg puffernél visszaáll fancoilra, nem meríti az akkut |
| Részleges napelemes átállás | `pv_allow_partial_staging` | `true` | Egyszerű | Meleg puffernél engedi, hogy 1–2 klíma menjen 100%-os PV-ről, a többi szoba pedig pufferről |
| Lemerült akkunál a Direkt PV is várja meg a `soc_start`-ot | `pv_wait_battery_recharge` | `true` | Egyszerű | Reteszelt (lemerült) akkunál a Direkt PV sem indul el +1% töltésre, amíg az akku vissza nem tölt `soc_start`-ig |
| Leolvasztás-védelem: nagy hidegben maradjon a meleg puffer | `solar_pause_min_outdoor_enabled` | `true` | Egyszerű | Megelőzi a fagyos, ködös leolvasztási csúcsokat meleg puffer mellett |
| Leolvasztás-védelem alsó külső hőfok-határa (°C) | `solar_pause_min_outdoor_temp` | `-5,0 °C` | Egyszerű | Ez alatt meleg puffernél nem vált át PV/akkus klímára (a PV közben az akkut tölti) |

#### 6. blokk — Klíma, bivalens és Auto-Away beállítások

| UI megnevezés | Belső kulcs | Alapért. | Nézet | Részletes magyarázat |
| :--- | :--- | :--- | :--- | :--- |
| Klímaindítási csúsztatás (mp) | `ac_stagger_sec` | `7` | Haladó | Több klíma indulása közti szünet, hogy ne egyszerre rántsák meg az invertert |
| Külső bivalens küszöb (°C) | `outdoor_bivalent_temp` | `0,0 °C` | Egyszerű | Hideg puffer esetén efelett Bivalens komfort (teljes órarend), ez alatt Minimum hőfok garancia fut |
| Minimum belső hőfok garancia (°C) | `indoor_min_temp` | `20,0 °C` | Egyszerű | Hideg puffer + bivalens alatti fagy esetén ezen a szinten (`min(órarend, indoor_min_temp)`) tartja a házat |
| Klíma min. futási idő (perc) | `ac_min_run_minutes` | `15` | Haladó | Kompresszorvédelem: bekapcsolás után ennyi percig nem állítja le (vészüzem átugorja) |
| Klíma min. pihenőidő (perc) | `ac_min_off_minutes` | `10` | Haladó | Kompresszorvédelem: leállás után ennyi percig nem indítja újra |
| Auto-Away kezdőóra | `away_start_hour` | `17` | Haladó | Ha eddig nem volt begyújtás és nincs jelenlét, aktiválódhat az Auto-Away (ha a kapcsolója BE) |
| Begyújtás-érzékelés puffer $\Delta T$ (+°C) | `away_buffer_delta_t` | `2,0 °C` | Haladó | Ennyi puffer-emelkedésnél azonnal feloldja az Auto-Away-t és elnémítja a tűz-jelzőt |
| Auto-Away klíma célhőfok (°C) | `ac_away_target_temp` | `17,0 °C` | Haladó | Távolléti klímacél (max. az órarendi hőfokig) |
| Auto-Away csak a bivalens pont alatt | `away_only_below_bivalent` | `false` | Haladó | Enyhe időben nem engedi az Auto-Away visszavételt |

#### 7. blokk — Kalibráció, éjszakai ventilátor, Boost, begyújtás-jelző és átvétel

| UI megnevezés | Belső kulcs | Alapért. | Nézet | Részletes magyarázat |
| :--- | :--- | :--- | :--- | :--- |
| Dinamikus klíma-kalibráció | `dynamic_ac_calibration` | `false` | Egyszerű | Külső szobahőmérő alapján automatikusan finomítja a klíma eltolását (max `±3,0 °C`; Boost alatt szünetel!) |
| Kalibráció megőrzési módja | `dynamic_ac_calib_mode` | `persist` | Haladó | `persist` (tartós), `session` (restartig), `reset_on_start` (minden induláskor 0-ról) |
| Kalibráció mintavételezési sűrűsége (perc) | `dynamic_ac_calib_interval_min` | `5` | Haladó | Milyen gyakran léphet `±0,5 °C`-ot (`10–15 perc` ajánlott a nyugodt szabályozáshoz) |
| Csendes / éjszakai ventilátor-profil | `night_fan_enabled` | `false` | Haladó | Éjszakai ablakban csendes fokozatra állítja a klímák ventilátorát |
| Éjszakai ventilátor kezdő / záróóra | `night_fan_start_hour` / `night_fan_end_hour` | `21` / `7` | Haladó | Éjszakai csendes sáv időablaka |
| Éjszakai / nappali ventilátor fokozat | `night_fan_mode` / `day_fan_mode` | `quiet` / `auto` | Haladó | A klíma által támogatott `fan_mode` nevek (pl. `low` / `auto`) |
| Boost időtartam (perc) | `boost_minutes` | `60` | Egyszerű | Globális és szobai Boost alapértelmezett hossza |
| Boost fűtési / hűtési eltolás (°C) | `boost_delta_temp` / `boost_cool_delta_temp` | `+2,0` / `-1,0` | Egyszerű | Ennyivel emeli (télen) vagy csökkenti (nyáron) az órarendi célhőfokot Boost alatt |
| Boost alatt fancoil ÉS klíma egyszerre fűtsön | `boost_dual_source` | `true` | Egyszerű | **BE:** maximális gyorsfűtés mindkét forrással. **KI:** meleg puffernél csak a fancoilt hajtja meg |
| Begyújtás-emlékeztető + puffer küszöb (°C) | `fire_reminder_enabled` / `buffer_temp` | `true` / `45,0 °C` | Egyszerű | Eseményt dob, ha a puffer e küszöb alá hűl |
| Begyújtás-jelző időablak (óra) | `fire_reminder_start_hour` / `fire_reminder_end_hour` | `7` / `22` | Haladó | Éjszaka ne küldjön felesleges értesítést |
| Emlékeztető némítása PV/akku alatt | `fire_reminder_mute_during_solar` | `true` | Haladó | Napelemes/akkus/napkollektoros fűtés közben nem szól |
| Leégő tűz jelzése enyhe időben is | `fire_reminder_on_dying_fire` | `true` | Haladó | Ha a puffer korábban meleg volt (`≥ küszöb + 10 °C`) és most hűl, enyhe időben is figyelmeztet |
| Régi automatizációk visszaállítása szünetkor | `restore_legacy_on_pause` | `true` | Haladó | Szüneteltetéskor automatikusan visszakapcsolja az átvett régi automatizációkat |
| HA főkapcsoló kikapcsolási alapművelet | `pause_behavior` | `pause_only` | Haladó | Natív `switch.*_automation_enabled` kikapcsolásakor: `pause_only`, `restore_snapshot` vagy `all_off` |
| Száraz teszt (Dry-Run) mód | `dry_run_mode` | `false` | Egyszerű | Teljes szimuláció valódi parancsküldés nélkül |

#### 8. blokk — Napkollektor, A2W hőszivattyú, gázkazán és prioritások

| UI megnevezés | Belső kulcs | Alapért. | Részletes magyarázat |
| :--- | :--- | :--- | :--- |
| Napkollektor bekötés + szenzorok/szivattyú | `solar_thermal_coupling`, `solar_thermal_flow_sensor`, `solar_thermal_return_sensor`, `solar_thermal_pump_switch`, `solar_thermal_buffer_sensor` | `main_buffer` | `main_buffer`, `own_buffer` vagy `direct` hidraulikai bekötés |
| Napkollektor indítási / leállítási $\Delta T$ és max °C | `solar_thermal_start_delta` / `solar_thermal_stop_delta` / `solar_thermal_max_temp` | `6,0` / `2,0` / `80,0` | A kollektor szivattyú $\Delta T \ge 6 °C$-nál indul, $\le 2 °C$-nál vagy `80 °C` tartálynál áll le |
| A2W hőszivattyú bekötés + entitások | `a2w_coupling`, `a2w_climate`, `a2w_switch`, `a2w_flow_sensor`, `a2w_return_sensor`, `a2w_buffer_sensor`, `a2w_power_sensor` | `direct` | `direct` (puffer nélkül), `main_buffer` (közös puffer), `own_buffer` (saját puffer saját hőmérővel) |
| A2W alsó bivalens külső küszöb (°C) | `a2w_bivalent_temp` | `-5,0 °C` | Ez alatt az A2W kiesik az elérhető forrásokból, és a vezérlő átadja a fűtést a következő forrásnak (pl. gázkazán) |
| A2W puffer célhőmérséklet (°C) | `a2w_buffer_target_temp` | `45,0 °C` | Pufferes bekötésnél eddig tölti a puffert (`-3 °C` hiszterézissel indul újra) |
| A2W PV puffer-túlfűtés (+°C) | `a2w_pv_boost_delta` | `+5,0 °C` | Ha a PV-fedezet `≥ pv_coverage_percent` és `PV ≥ 600 W`, ennyivel magasabbra tölti a puffert (akku helyett hőenergiaként tárolva, max `65 °C` / `buf_max - 5 °C`) |
| Gázkazán bekötés + entitások | `gas_coupling`, `gas_boiler_climate`, `gas_boiler_switch`, `gas_flow_sensor`, `gas_return_sensor`, `gas_buffer_sensor` | `direct` | OpenTherm/okos `climate.*` és/vagy indító relé/váltószelep `switch.*` |
| Gáz puffer indítási / leállítási hőfok (°C) | `gas_buffer_min_temp` / `gas_buffer_max_temp` | `45,0` / `55,0 °C` | Pufferes gázbekötésnél `≤ min`-nél indítja, `≥ max`-nál állítja le a kazánt |
| Enyhe idő forrásprioritás | `heating_priority_mild` | `buffer_a2w_ac_gas` | Források sorrendje `T_külső ≥ outdoor_bivalent_temp` esetén (4 előre definiált sorrend) |
| Hideg idő forrásprioritás | `heating_priority_cold` | `buffer_gas_a2w_ac` | Források sorrendje `T_külső < outdoor_bivalent_temp` esetén (4 előre definiált sorrend) |

#### 9. blokk — Nyári HVAC hűtés és A2W harmatponti védelem

| UI megnevezés | Belső kulcs | Alapért. | Részletes magyarázat |
| :--- | :--- | :--- | :--- |
| Automatikus nyári HVAC hűtés | `auto_summer_cooling` | `false` | Nyári profilnál automatikusan elindítja a hűtést, ha elég meleg van kint |
| Automatikus nyári hűtés indulási külső hőfok (°C) | `cooling_outdoor_start_temp` | `24,0 °C` | Efelett aktiválódik a nyári hűtés (`-1,5 °C` hiszterézissel kapcsol ki) |
| A2W engedélyezése nyári hűtésre | `a2w_cooling_enabled` | `true` | Engedélyezi a központi vizes hűtést A2W hőszivattyúval |
| A2W hűtés abszolút min. vízhőfok (°C) | `a2w_cool_min_flow_temp` | `14,0 °C` | Ennél hidegebb előremenő vizet soha nem enged a vizes hűtőkörbe |
| A2W harmatponti biztonsági $\Delta T$ (+°C) | `a2w_dew_point_margin` | `+2,0 °C` | Ennyivel tartja a vizet a legmagasabb szobai harmatpont felett (kizárólag vizes hűtésre, split klímát nem korlátoz) |


#### 10. blokk (`v2.0.0`) — Okos spórolás (Optimal Start/Stop, Előrejelzés, Időjárás-követő fűtési görbe)

| UI megnevezés | Belső kulcs | Alapért. | Nézet | Részletes magyarázat |
| :--- | :--- | :--- | :--- | :--- |
| Optimal Start (öntanuló előfűtés) | `optimal_start_enabled` | `false` | Alap | A szoba tanult felfűtési rátájából időben elindítja a fűtést a következő órarendi emelés előtt |
| Optimal Start max. előfűtési idő (perc) | `optimal_start_max_lead_min` | `90` | Alap | Legfeljebb hány perccel korábban indulhat az előfűtés (`10–180 perc`) |
| Optimal Stop (hőtehetetlenségi kigurulás) | `optimal_stop_enabled` | `false` | Alap | Visszavétel / kikapcsolás előtt időben leállítja a fűtést, ha a szoba a tanult hűlési rátával tartja a komfortot |
| Optimal Stop max. kigurulási ablak (perc) | `optimal_stop_max_lead_min` | `60` | Alap | Max. hány perccel a visszavétel előtt léphet kigurulásba (`5–120 perc`) |
| Passzív napsütés-felismerés | `passive_solar_gain_guard` | `false` | Alap | Álló fűtés melletti `+0,25 °C / 30p` emelkedésnél visszafogja a ráindítást |
| PV előrejelzés szenzor (opcionális) | `pv_forecast_sensor` | `null` | Alap | Forecast.Solar / Solcast teljesítmény-szenzor (W vagy kW — automatikusan W-ra váltva) |
| Napsütés-kivárás erős közelgő PV előtt | `forecast_solar_wait_enabled` | `false` | Alap | Kivárja a közelgő erős PV-t, ha a szoba csak kismértékben van cél alatt |
| Kiváráshoz szükséges várható PV (W) | `forecast_solar_wait_watts` | `1200 W` | Mérnöki | Ennyi várható PV felett aktiválódhat a kivárás (`300–15000 W`) |
| Max. szobai lemaradás kiváráskor (°C) | `forecast_solar_wait_delta` | `0,5 °C` | Mérnöki | Ennél nagyobb lehűlésnél nem vár ki, azonnal fűt (`0,2–2,0 °C`) |
| Előretárolás fagyos éjszaka előtt PV-ből | `forecast_preheat_enabled` | `false` | Alap | Aktív PV-többletnél és fagy-előrejelzésnél finoman előretárol a ház tömegébe |
| Előrejelzett hideg küszöb (°C) | `forecast_preheat_cold_temp` | `-2,0 °C` | Mérnöki | Ez alatti előrejelzett minimum külső hőmérsékletnél aktív (`-20…+10 °C`) |
| Előretárolási hőfok-emelés (+°C) | `forecast_preheat_delta` | `+0,5 °C` | Mérnöki | Ennyivel tolja feljebb a szobacélt PV-feleslegnél (`0,5–2,0 °C`) |
| Időjárás-követő fűtési görbe (A2W / Gáz) | `weather_comp_enabled` | `false` | Alap | Dinamikusan számolja az optimális vízhőfokot a külső hőfokból (élő SVG grafikonnal) |
| Görbe enyhe végpont — külső / min. víz (°C) | `wc_outdoor_high` / `wc_flow_low` | `15,0` / `30,0 °C` | Alap | Enyhe időben szükséges legkisebb előremenő/puffercél |
| Görbe hideg végpont — külső / max. víz (°C) | `wc_outdoor_low` / `wc_flow_high` | `-10,0` / `48,0 °C` | Alap | Kemény fagyban szükséges maximális előremenő/puffercél |
| Szobai hőigény visszacsatolás (°C/°C) | `wc_room_feedback_gain` | `1,0` | Mérnöki | Szobai lemaradás esetén legfeljebb `+5 °C`-ig finoman megemeli a görbe-célt (`0–4`) |
| Osztó előtti előremenő hőmérő (`v2.0.2`) | `flow_temp_sensor` | `null` | Alap | Opcionális központi előremenő hőmérő — valódi fűtőköri $\Delta T$, belső hőcserélő hőlépcső a SCADA ábrán és gyors keringéshiba-észlelés |
| Hidegindítási puffer-ráhagyás (`v2.0.2`) | `pump_cold_start_margin` | `+3,0 °C` | Mérnöki | Hideg pufferből ébredve ennyivel `buffer_min_temp` felett indítja a `pipe_priming` cső-előmelegítést (a klímák az átadásig zavartalanul tovább futnak, megszüntetve a felfűtési holtjáratot) |
| Forrás- / keringéshiba figyelő idő (`v2.0.2`) | `source_fault_timeout_min` | `12 perc` | Mérnöki | Proof-of-Heat Watchdog: ennyi perc hőemelkedés nélküli futás után a hibás forrást (A2W/gáz/szivattyú) 30 perces karanténba teszi és átadja a tartaléknak (`0` = ki) |
| Minimális forrástartási idő (`v2.0.2`) | `source_min_dwell_min` | `15 perc` | Mérnöki | Anti-flap védelem egészséges források között (`+1,5 °C` bivalens hiszterézissel együtt); hiba, túlmelegedés, fagy és Boost azonnal felülírja |
| Egyedi szelepnyitási idők (`v2.0.2`, Eszközök & Szobák fül) | `valve_open_delay_sec` / `isolation_valve_delay_sec` | `10 mp` | Kör / Hőleadó | Minden egyes zónaszelep és egyedi TRV saját nyitási ideje (`0–300 mp`) pontos `call_later` ébresztéssel: párhuzamos köröknél a leggyorsabb nyitott ág indítja a szivattyút, soros ágnál a kettő maximumát várja ki |

#### 11. blokk (`v2.3.0`–`v2.5.1`) — Közvetlen elektromos (SCOP 1), Gázkonvektorok, Elemző Adatbázis & Külön ML-DB / AI–ML Híd

| UI megnevezés | Belső kulcs | Alapért. | Nézet | Részletes magyarázat |
| :--- | :--- | :--- | :--- | :--- |
| SCOP 1 alapértelmezett teljesítmény (W) | `direct_electric_unit_watts` | `1500 W` | Alap | Névleges tartalék teljesítmény, ha az eszköznek az *Eszközök* fülön nincs külön wattértéke megadva (`100–15000 W`) |
| SCOP 1 fűtők használata PV-többletnél (dump-load) | `direct_electric_pv_dump` | `true` | Alap | A klímák feletti napelem-feleslegnél elindítja a közvetlen elektromos fűtőket a beleférő legmagasabb fokozaton |
| SCOP 1 fűtők engedélyezése akkumulátorról | `direct_electric_allow_battery` | `false` | Alap | Alapból KI, hogy a kis hatásfokú (SCOP 1) fűtőtestek ne rántsák le az akkut más forrás jelenlétében |
| SCOP 1 relé minimális kapcsolási idő (mp) | `direct_electric_min_switch_sec` | `120 mp` | Mérnöki | On-off konnektorok/relék kattogás elleni védelme két kapcsolás között (`0–600 mp`) |
| Passzív gázkonvektor alapért. fűtés-küszöb (°C) | `gas_convector_heat_threshold` | `38,0 °C` | Alap | Felületi hőmérőnél efelett tekinti aktívnak a kézi gázkonvektort (`2 °C` leállási hiszterézissel, `25–90 °C`) |
| Okos gázkonvektor relé min. kapcsolási idő (mp) | `gas_convector_min_switch_sec` | `180 mp` | Mérnöki | Relés okos gázkonvektor két kapcsolása közötti védelmi idő (`0–900 mp`) |
| Elemzési adatok megőrzési ideje (nap) | `analytics_retention_days` | `180 nap` | Alap (Adatbázis) | A helyi SQLite `analytics.db` napi automatikus takarítási korlátja (`0` = korlátlan megőrzés, `0–3650 nap`) |
| Különálló ML adatbázis-építő (`v2.5.1`) | `ml_collector_enabled` | `false` | Fejléci `AI` ablak | Alapból **`OFF`** (kikapcsolva); bekapcsolva nem blokkoló, tiszta numerikus mintagyűjtő a különálló `hybrid_heating_ml.db` (séma v2) adatbázisba + ML-oldali anomália-jelölés |
| AI–ML réteg / szolgáltató (`v2.5.1`) | `ai_ml_provider` | `none` | Fejléci `AI` ablak | `none` (passzív) / `local_http` (kompakt `HH-VEC` vektorprotokoll) / `gemini_api` (anonimizált `HH-CTX` kontextus + zárt JSON válasz) |
| AI végpont URL (`v2.5.1`) | `ai_ml_endpoint_url` | `""` | Fejléci `AI` ablak | Lokális LAN AI szerver URL (pl. `http://192.168.1.50:8080`; üresen `no_endpoint` állapot, nulla hálózati hívás) |
| AI modell azonosító (`v2.5.1`) | `ai_ml_model` | `""` | Fejléci `AI` ablak | Modellnév (pl. `gemini-2.5-flash` vagy lokális modell-tag) |
| AI API kulcs / Token (`v2.5.1`) | `ai_ml_api_key` | `""` | Fejléci `AI` ablak | Opcionális token / Gemini API kulcs (UI-ban maszkolva, minden backup exportból automatikusan kizárva) |
| AI lekérdezési ciklus (`v2.5.1`) | `ai_ml_poll_interval_min` | `60 perc` | Fejléci `AI` ablak | Ritkított hívási ablak (`10–1440 perc`) hálózat- és tokenkíméléshez |
| ML mintavételezési időköz (`v2.5.1`) | `ml_sample_interval_sec` | `600 mp` | Fejléci `AI` ablak | Numerikus rács sűrűsége: `600 mp` (10 perc, alapért.) vagy `300 mp` (5 perc) |
| ML-DB megőrzési idő (`v2.5.1`) | `ml_retention_days` | `365 nap` | Fejléci `AI` ablak | A `hybrid_heating_ml.db` minták és beavatkozások automatikus ablakozott megőrzése (`7–3650 nap`) |
| AI–ML kommunikációs híd (`v2.5.1`) | `ai_ml_link_enabled` | `false` | Fejléci `AI` ablak | Alapból **`OFF`** (kikapcsolva); élő fűtésvezérlést soha nem blokkol, csak jövőbeli külső AI-javaslatok szűrését nyitja meg |
| AI–ML híd módja (`v2.5.1`) | `ai_ml_bridge_mode` | `shadow_only` | Fejléci `AI` ablak | `off` / `shadow_only` (csak naplózott megfigyelés) / `advisory` (determinisztikus ML határellenőrzés és karantén) |
| Gyanús javaslat karanténba (`v2.5.1`) | `ai_ml_require_review` | `true` | Fejléci `AI` ablak | A határokon túlnyúló javaslatokat és ML-anomáliákat `pending_review` karanténba teszi tanításból való kizárással |
| HA értesítés új anomáliánál (`v2.5.1`) | `ai_ml_notify_review` | `true` | Fejléci `AI` ablak | Állandó Home Assistant értesítést (`persistent_notification`) küld új jóváhagyandó ML/AI anomália esetén |

##### Különálló ML adatbázis (`hybrid_heating_ml.db`) és Fejléci `🤖 AI` Anomália-kezelő (`v2.5.1`)

* **100% nem blokkoló gyűjtés (séma v2, alapból `OFF`):** Friss telepítéskor mind a gyűjtő (`ml_collector_enabled`), mind az AI–ML híd (`ai_ml_link_enabled`) kikapcsolva indul. Bekapcsoláskor külön szálon (`WAL` módú SQLite) tölti az 5 táblát: `ml_target_map` (stabil, anonimizált `target_idx ↔ entity_id` térkép), `ml_samples` (`proto_ver`, `feature_sig`, pozicionális `x_vec_json` + nevesített numerikus oszlopok), `ml_interventions` (zárt `op_code` kóddal), `ai_proposal_reviews` (`req_id`, `provider`, `op_code`, `reason_id`, `synced_to_ai`) és `ai_sync_state` (providerenként külön kurzor).
* **Zárt, szimmetrikus `op_code` (`0–5`) protokoll két réteggel:** Az ML diktálja a nyelvet (`0=NOOP`, `1=AC_OFFSET`, `2=PREHEAT_LEAD`, `3=PV_STORAGE`, `4=BIVALENT_BIAS`, `5=FLAG_ANOMALY`). A `local_http` réteg ultra-kompakt `HH-VEC` számtömböt küld (`/health`, `/infer`, `/sync`), a `gemini_api` réteg pedig személyes/entitásnevektől megtisztított `HH-CTX` összefoglalót küld szigorú JSON-válasszal — mindkettőt ugyanaz a dekóder és ML-biztonsági kapu ellenőrzi (verzió, `req_id`, `ttl`, fizikai határok). A 4 állapotú kapcsolatfigyelő (`disabled` / `no_endpoint` / `offline` 5 perces csendes backoffal / `online`) sosem blokkolja a fűtést.
* **ML-oldali anomália-jelölés és karantén:** Már kikapcsolt AI–ML híd mellett is jelöli a fizikai töréseket (`buffer_priming_stalled`, `hx_drop_spike`, enyhe időbeli telítődés, klíma teljesítmény-eltérés, gyors szobahűlés fűtés közben) `source = 'ml'` forrással a `pending_review` sorba, hogy később se szennyezzék a tanítást.
* **Fejléci `🤖 AI` ablak:** Egy helyen kapcsolható az `AI–ML` híd és az `ML-DB` gyűjtő, látható mind az `analytics.db`, mind a `hybrid_heating_ml.db` élő státusza (méret, sorok, utolsó minta), a **zöld/piros anomália gomb** pedig megnyitja a két füles (**Jóváhagyandó / Jóváhagyott**) listát. Minden nyitott tétel **jóváhagyható** (karantén feloldása) vagy fizikai okkal **megcímkézhető** (*Klímacsere*, *Ablaknyitás / huzat*, *Szenzorhiba*, *Kézi beavatkozás*, *Egyéb ok*; *Klímacsere* esetén a tanult profilok is tisztán újraindulnak).

### 4.4 Az Öntanuló (Schedule Learner) használata lépésről lépésre

Ha nem akarod kézzel végigkattintgatni egy többhetes órarend minden óráját — vagy már van egy jól bevált, régi termosztát-rendszered, amelynek a szokásait át akarod venni —, használd az **Öntanuló** fület!

1. **Válaszd ki a rögzítés célját:**
   * **Heti rotációs ciklus (1–4 hét):** `1 nap`, `1 hét`, `2 hét`, `3 hét` vagy `4 hét` időtartamra. Tökéletes többműszakos (pl. 2 vagy 4 hetes váltású) családokhoz.
   * **Egyedi 24 órás sablon:** 1 nap alatt felvesz egy komplett 24 órás napi profilt (pl. *Hétvége* vagy *Home Office*), amelyet a megadott néven az **Egyedi sablonok** közé ment.
2. **Válaszd ki a cél szezonális profilt** (*Téli* vagy *Nyári*), majd kattints a **Rögzítés indítása** gombra.
3. **Passzív megfigyelés (akár szüneteltetett automatikával!):** Az Öntanuló 30 másodpercenként csendben mintavételezi az összes regisztrált termosztát állapotát és célhőfokát — **akkor is, ha a Hibrid Fűtés főkapcsolója KI van kapcsolva** (vagy Dry-Run fut)! Az ablaknyitás miatti szüneteket automatikusan kiszűri, az óránkénti domináns (leggyakoribb) állapotot és hőfokot pedig élő előnézetben mutatja.
4. **Beillesztés az órarendbe:** A rögzítés végén (vagy bármikor a **Rögzítés leállítása** gomb után) nézd át az órás előnézetet, majd kattints az **Alkalmazás** gombra (megerősítő ablak kérdez rá a felülírás előtt).
   * **Csak a mintavételezett órák frissítése (ajánlott, alapból BE):** Csak azokat az órákat írja be, amelyekben valóban gyűlt minta; a kimaradt órákat érintetlenül hagyja.
   * **Pipát kivéve:** A nem mintavételezett órákat kikapcsoltra (`KI`) állítja (sablon módban pedig az utolsó ismert értéket viszi tovább).
---

## 5. Beépített Lovelace Dashboard kártya (Pro / Családi / Gyerek)

Az integráció beépítetten regisztrálja a **`custom:hybrid-heating-card`** kártyát (a `v2.4.1`-től közvetlen `0 mp`-es élő `hass.states` szoba-/eszköz-szinkronnal és `2,5 mp`-es backend utó-frissítéssel) teljes vizuális szerkesztővel (UI Editor). Három külön célközönségre szabott megjelenítési móddal rendelkezik:

| Kártyamód (`card_mode`) | Kinek szól? | Fő jellemzők |
| :--- | :--- | :--- |
| **`pro`** | Rendszergazdának / telefonra / műszaki dashboardra | Teljes élő telemetria csempék, üzemmód-gombok, órarend-sablon választó, opcionális Pump Eco panel, szobai csúszkák és gombok, közvetlen link a teljes vezérlőre |
| **`family`** | Családtagoknak / fali tabletre | Letisztult, nagyméretű **270°-os érintős körtermosztátok** szobánként (ujjal húzható tárcsa + nagy `+`/`−` gombok, szobai hőfok és páratartalom, opcionális Boost) |
| **`kids`** | Gyerekszobai fali tabletre | Játékos, színes, nagy csúszkás felület; a beállított biztonságos hőfoksávon belül marad (`19,5–23,0 °C`), és **szülői zár + 4–8 számjegyű backend-hitelesített PIN** védi az eltekeréstől |

### Összes YAML konfigurációs opció

| Opció | Típus | Alapértelmezett | Leírás |
| :--- | :--- | :--- | :--- |
| `card_mode` | `string` | `"pro"` | `"pro"`, `"family"` vagy `"kids"` |
| `title` | `string` | `""` | Egyéni kártyacím (üresen az alapértelmezett „Hibrid Fűtés”) |
| `compact` | `boolean` | `false` | Tömörebb elrendezés kisebb képernyőkhöz |
| `show_header` | `boolean` | `true` | Fejléc (ikon, cím, aktív mód jelvény) megjelenítése |
| `show_eco_badge` | `boolean` | `true` | Pump Eco állapotjelvény és gyorskapcsoló a fejlécben |
| `show_controls` | `boolean` | `true` | Auto / Komfort / Hűtés / Szünet + Boost vezérlősor |
| `show_eco_pump` | `boolean` | `false` | Részletes Pump Eco blokk (`v2.2.0`: 72 órás minta, `k`, `HX` hőcserélő-esés, `ΔT_külső`, lemerülési retesz és `kWh / °C` megtakarítás) |
| `show_schedule_selector` | `boolean` | `true` | Aktív órarend / 24 órás sablon + Téli/Nyári választó |
| `show_telemetry` | `boolean` | `true` | Élő szenzor-csempék (puffer, PV, akku, hőmérsékletek) |
| `show_rooms` | `boolean` | `true` | Szobák szekció megjelenítése |
| `show_sliders` | `boolean` | `true` | Hőfok-csúszkák megjelenítése a szobáknál (`pro` módban) |
| `show_aux_heaters` | `boolean` | `true` | **Elektromos & Gázkonvektor gyorsvezérlő** blokk (`v2.5.0`): egykattintásos `⏻ BE/KI`, termosztát, `500 W / 1000 W / 1500 W` fokozatgombok és manuális visszaszámláló (gyerek módban rejtve) |
| `show_standalone` | `boolean` | `true` | Szobához nem rendelt önálló eszközök megjelenítése |
| `show_panel_link` | `boolean` | `true` | „Teljes vezérlő ↗” gomb a fejlécben |
| `room_ids` | `list` | `[]` | Szűrés meghatározott szoba-azonosítókra (üresen minden szoba látszik) |
| `section_order` | `list` | `["controls", "schedule", "eco_pump", "telemetry", "rooms", "aux_heaters", "standalone"]` | A szekciók megjelenítési sorrendje |

### Példa YAML-ek a három kártyamódhoz

**1. Pro kártya (teljes felügyelet, Pump Eco blokkal):**
```yaml
type: custom:hybrid-heating-card
card_mode: pro
title: Hibrid Fűtésvezérlő
show_eco_pump: true
show_telemetry: true
show_controls: true
show_schedule_selector: true
```

**2. Családi fali tablet kártya (kerek érintős termosztátok, felesleges műszaki zaj nélkül):**
```yaml
type: custom:hybrid-heating-card
card_mode: family
show_header: false
show_controls: false
show_schedule_selector: false
show_telemetry: false
show_rooms: true
```

**3. Gyerekszobai fali tablet kártya (csak a Gyerekszoba, PIN-védelemmel):**
```yaml
type: custom:hybrid-heating-card
card_mode: kids
title: Gyerekszoba
room_ids:
  - gyerekszoba
show_panel_link: false
```


### 5.1 Fali tablet / Kiosk tippek és a `room_ids` megkeresése

* **Dedikált fali dashboard (`family` és `kids`):** Hozz létre egy külön Home Assistant dashboardot (pl. *Fali termosztát*) csak a `family` kártyával, és a gyerekszobai tabletre egy másikat csak a `kids` kártyával (`show_panel_link: false`). Androidos fali tableten a **Home Assistant Companion App** vagy a **Fully Kiosk Browser** teljes képernyős (Kiosk) módjával úgy működik, mint egy gyári okostermosztát.
* **Hogyan találd meg a `room_ids` pontos azonosítóit?**
  1. **Vizuális szerkesztővel (legegyszerűbb):** A dashboard szerkesztésében nyisd meg a kártya vizuális szerkesztőjét — a *Szűrés helyiségekre* listában egyszerűen pipáld ki a kívánt szobát, a YAML-t a kártya automatikusan kitölti.
  2. **Kézi YAML-hez:** Nyisd meg a **Fejlesztői eszközök → Állapotok** oldalt, keress rá a szoba virtuális termosztátjára (pl. `climate.hibrid_futesvezerlo_gyerekszoba`), és nézd meg a **`room_id`** attribútumának pontos értékét (pl. `room_1734521000` vagy `gyerekszoba`).
---

## 6. Home Assistant entitások, események és kész automatizációk

### 6.1 Alapértelmezett entitások

Az integráció az aktív alrendszerektől függően automatikusan az alábbi, Recorder-barát entitásokat hozza létre:

| Platform | Entitás kulcs (`translation_key`) | Magyar név (alap) | Szerepe és fontos attribútumai |
| :--- | :--- | :--- | :--- |
| `switch` | `automation_enabled` | Automatika | Főkapcsoló (BE / KI a beállított `pause_behavior` szerint) |
| `switch` | `auto_away_enabled` | Auto-Away | Auto-Away (távolléti mód) ki-/bekapcsolása |
| `switch` | `pump_eco_enabled` | Energiatakarékos szivattyú (Eco) | Pump Eco mód azonnali ki-/bekapcsolása automatizációkból is |
| `switch` | `kids_control_enabled` | Gyerek kártya vezérlés engedélyezése | Gyerek kártya szülői zárjának ki-/bekapcsolása |
| `select` | `control_mode` | Fűtési vezérlési mód | Vezérlési mód (`automatic`, `comfort`, `cooling`, `paused`) |
| `select` | `season_profile` | Szezonális órarend | Aktív szezonális profil (`winter`, `summer`) |
| `select` | `schedule_template` | Aktív fűtési órarend | Azonnali váltás a `Normál órarend` és a 24 órás egyedi sablonok között |
| `sensor` | `operating_mode` | Üzemmód | A 20 kanonikus üzemmód egyike. **Hasznos attribútumok:** `battery_can_discharge`, `battery_heating_active`, `pure_pv_active`, `fancoil_active`, `mode_reason`, `sensor_fault`, `manual_override_count` |
| `sensor` | `system_summary` | Fűtési rendszer összefoglaló | Összefoglaló állapot. **Hasznos attribútumok:** `buffer_temp`, `buffer_trend`, `return_temp`, `indoor_temp`, `outdoor_temp`, `pv_watts`, `load_watts`, `soc`, `pump_running`, `a2w_active`, `gas_active`, `solar_thermal_active`, `dew_point_guard_active`, `buffer_overheat`, `frost_any_active`, `sensor_fault` |
| `sensor` | `pv_runtime` / `pv_energy_estimate` | PV-fűtési idő / energia | *(Ha PV aktív)* Összesített PV-fűtési óra (`h`) és becsült energia (`kWh`, `TOTAL_INCREASING`) |
| `sensor` | `battery_runtime` / `battery_energy_estimate` | Akkus fűtési idő / energia | *(Ha Akku aktív)* Összesített akkus fűtési óra (`h`) és becsült energia (`kWh`, `TOTAL_INCREASING`) |
| `binary_sensor` | `away_active` | Távollét aktív | Igaz, ha az Auto-Away épp aktív |
| `climate` | `room_<id>` *(szobánként 1 db)* | Szoba neve | **Virtuális szobatermosztát** — egységes célhőfok- és módvezérlés a szoba összes hőtermelőjéhez (`room_id`, `active_heat_source`, `dew_point` attribútumokkal; Google Home / HomeKit kompatibilis) |

### 6.2 Opcionális diagnosztikai entitások

A 3. blokkban a **Diagnosztikai entitások és történet mentése (Recorder)** (`enable_diagnostics: true`) bekapcsolásakor jönnek létre — kikapcsoláskor a rendszer tisztán el is távolítja őket:

* `sensor`: `pv_coverage` (`%`), `pv_ac_stage` (aktív PV klímák száma), `buffer_delta_t` (`°C`)
* `binary_sensor`: `frost_active` (fagyvédelem aktív), `buffer_overheat` (puffer vészhűtés aktív)

> **Tipp:** A `buffer_overheat`, `frost_any_active`, `sensor_fault` és `battery_can_discharge` értékek **kikapcsolt diagnosztika mellett is** bármikor használhatók automatizációkban az `operating_mode` és `system_summary` szenzorok attribútumain keresztül!

---

### 6.3 Kész Home Assistant automatizáció- és riasztási példák

> **Entitásnevek ellenőrzése:** Az entitások pontos `entity_id`-ja a Home Assistant telepítéskori nyelvétől függ (magyar HA-nál tipikusan pl. `sensor.hibrid_futesvezerlo_uzemmod` vagy `sensor.hybrid_heating_operating_mode`). Kimásolás után a **Fejlesztői eszközök → Állapotok** oldalon nézd meg a saját entitásneveidet és a mobilod `notify.mobile_app_...` szolgáltatását, és cseréld ki őket a példákban!

#### 6.3.1 Begyújtás-emlékeztető mobilra (`hybrid_heating_fire_reminder`)

A vezérlő beépítetten figyeli a puffer lehűlését, a trendet és a napsütést, és amikor valóban érdemes begyújtani (legfeljebb 6 óránként egyszer, a 7. blokkban beállított időablakon belül), elküldi a `hybrid_heating_fire_reminder` eseményt.

```yaml
alias: "Hibrid Fűtés — Begyújtás emlékeztető mobilra"
mode: single
triggers:
  - trigger: event
    event_type: hybrid_heating_fire_reminder
actions:
  - action: notify.mobile_app_telefonom
    data:
      title: "🔥 Begyújtás javasolt!"
      message: >
        {% set ok = 'leégőben a tűz' if trigger.event.data.reason == 'dying_fire' else 'hideg van kint' %}
        A puffer {{ trigger.event.data.buffer_temp }} °C-ra hűlt ({{ ok }}).
        Kint: {{ trigger.event.data.outdoor_temp }} °C, bent: {{ trigger.event.data.indoor_temp }} °C.
```

#### 6.3.2 Akkumulátor lemerült (retesz lezárt) és visszatöltődött riasztás

Az `operating_mode` szenzor **`battery_can_discharge`** attribútuma pontosan a `v1.9.4+` valós idejű lemerülés-reteszét tükrözi: abban a pillanatban vált `false`-ra, amikor az akku elérte a `soc_stop` határt (és csak `soc_start`-nál vált vissza `true`-ra). Így nem fog spam-elni +1% ingadozáskor!

```yaml
alias: "Hibrid Fűtés — Akkumulátor lemerült / visszatöltődött értesítés"
mode: queued
triggers:
  - id: depleted
    trigger: state
    entity_id: sensor.hibrid_futesvezerlo_uzemmod
    attribute: battery_can_discharge
    from: true
    to: false
  - id: recharged
    trigger: state
    entity_id: sensor.hibrid_futesvezerlo_uzemmod
    attribute: battery_can_discharge
    from: false
    to: true
actions:
  - choose:
      - conditions:
          - condition: trigger
            id: depleted
        sequence:
          - action: notify.mobile_app_telefonom
            data:
              title: "🪫 Akku lemerült — merítés lezárva"
              message: >
                Az akkumulátor elérte a leállási küszöböt ({{ state_attr('sensor.hibrid_futesvezerlo_futesi_rendszer_osszefoglalo', 'soc') }}%).
                Az akkus fűtés reteszelve a minimum indulási szint eléréséig.
      - conditions:
          - condition: trigger
            id: recharged
        sequence:
          - action: notify.mobile_app_telefonom
            data:
              title: "🔋 Akku visszatöltődött — újra kész"
              message: >
                Az akkumulátor töltöttsége elérte az indulási szintet ({{ state_attr('sensor.hibrid_futesvezerlo_futesi_rendszer_osszefoglalo', 'soc') }}%).
```

#### 6.3.3 Értesítés, ha akkumulátoros fűtésre váltott a rendszer

```yaml
alias: "Hibrid Fűtés — Akkumulátoros fűtés indult"
mode: single
triggers:
  - trigger: state
    entity_id: sensor.hibrid_futesvezerlo_uzemmod
    to: "battery_heating"
    for:
      seconds: 30
actions:
  - action: notify.mobile_app_telefonom
    data:
      title: "🔋 Akkumulátoros klímafűtés aktív"
      message: >
        Innentől akkumulátorról fűtenek a klímák.
        Akku: {{ state_attr('sensor.hibrid_futesvezerlo_futesi_rendszer_osszefoglalo', 'soc') }}%,
        belső hőmérséklet: {{ state_attr('sensor.hibrid_futesvezerlo_futesi_rendszer_osszefoglalo', 'indoor_temp') }} °C.
```

#### 6.3.4 Értesítés, ha gázkazánra váltott a rendszer

Ideális A2W hőszivattyú + gázkazán (vagy klíma + gázkazán) hibrid rendszerekhez, ha tudni szeretnéd, mikor vette át a fűtést a gáz.

```yaml
alias: "Hibrid Fűtés — Gázkazánra váltott a rendszer"
mode: single
triggers:
  - trigger: state
    entity_id: sensor.hibrid_futesvezerlo_uzemmod
    to: "gas_heating"
    for:
      seconds: 30
actions:
  - action: notify.mobile_app_telefonom
    data:
      title: "🔥 Gázkazán átvette a fűtést"
      message: >
        A rendszer gázkazán módra váltott.
        Külső: {{ state_attr('sensor.hibrid_futesvezerlo_futesi_rendszer_osszefoglalo', 'outdoor_temp') }} °C,
        puffer: {{ state_attr('sensor.hibrid_futesvezerlo_futesi_rendszer_osszefoglalo', 'buffer_temp') }} °C.
```

#### 6.3.5 Univerzális üzemmód-váltás értesítő (minden fontos forrásváltásra egyben)

Ha nem szeretnél 4–5 külön automatizációt, ez az egyetlen recept szép magyar üzenettel értesít minden fontosabb forrásváltáskor (nyugodtan töröld ki a `to:` listából azokat, amelyekről nem kérsz értesítést):

```yaml
alias: "Hibrid Fűtés — Üzemmód váltás értesítő"
mode: queued
triggers:
  - trigger: state
    entity_id: sensor.hibrid_futesvezerlo_uzemmod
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
  - action: notify.mobile_app_telefonom
    data:
      title: "🏠 Fűtési mód váltás"
      message: >
        {% set nevek = {
          'pure_pv_heating': '☀️ Direkt PV ingyenfűtés',
          'battery_heating': '🔋 Akkumulátoros klímafűtés',
          'fancoil_heating': '🪵 Puffer + Fancoil fűtés',
          'a2w_heating': '♨️ Levegő–víz hőszivattyú fűtés',
          'a2w_pv_buffer_heating': '☀️ A2W napelemes puffer-túlfűtés',
          'gas_heating': '🔥 Gázkazán fűtés',
          'bivalent_comfort_heating': '❄️ Klímás komfort fűtés (hideg puffer)',
          'min_temp_fallback_heating': '🧊 Minimum hőfok tartalék klímafűtés'
        } %}
        Új mód: {{ nevek.get(trigger.to_state.state, trigger.to_state.state) }}
        (Puffer: {{ state_attr('sensor.hibrid_futesvezerlo_futesi_rendszer_osszefoglalo', 'buffer_temp') }} °C,
        Akku: {{ state_attr('sensor.hibrid_futesvezerlo_futesi_rendszer_osszefoglalo', 'soc') }}%,
        PV: {{ state_attr('sensor.hibrid_futesvezerlo_futesi_rendszer_osszefoglalo', 'pv_watts') }} W).
```

#### 6.3.6 Kritikus vészriasztás (Puffer túlmelegedés, Fagyvédelem, Szenzorhiba)

Működik **kikapcsolt diagnosztikai entitások mellett is**, mert a `system_summary` attribútumait és az `operating_mode` állapotát figyeli.

```yaml
alias: "Hibrid Fűtés — VÉSZRIASZTÁS (Túlmelegedés / Fagy / Szenzorhiba)"
mode: queued
triggers:
  - id: overheat
    trigger: state
    entity_id: sensor.hibrid_futesvezerlo_futesi_rendszer_osszefoglalo
    attribute: buffer_overheat
    to: true
  - id: frost
    trigger: state
    entity_id: sensor.hibrid_futesvezerlo_futesi_rendszer_osszefoglalo
    attribute: frost_any_active
    to: true
  - id: sensor_fault
    trigger: state
    entity_id: sensor.hibrid_futesvezerlo_uzemmod
    to: "sensor_fault"
    for:
      minutes: 2
actions:
  - action: notify.mobile_app_telefonom
    data:
      title: "🚨 FŰTÉS VÉSZRIASZTÁS!"
      message: >
        {% if trigger.id == 'overheat' %}
          PUFFER TÚLMELEGEDÉS! ({{ state_attr('sensor.hibrid_futesvezerlo_futesi_rendszer_osszefoglalo', 'buffer_temp') }} °C) — Vészhűtés aktív minden fancoillal!
        {% elif trigger.id == 'frost' %}
          FAGYVÉDELEM AKTÍV! Egy szoba a fagyvédelmi küszöb alá hűlt (belső átlag: {{ state_attr('sensor.hibrid_futesvezerlo_futesi_rendszer_osszefoglalo', 'indoor_temp') }} °C).
        {% else %}
          SZENZORHIBA (Fail-safe)! A puffer- vagy visszatérő hőmérő 2 perce nem elérhető — ellenőrizd az érzékelőket!
        {% endif %}
      data:
        ttl: 0
        priority: high
```

#### 6.3.7 Gyerek kártya időzített zárása és nyitása

Este lefekvéskor automatikusan lezárja a gyerekszobai tablet csúszkáját (PIN nélkül nem tekerhető el), reggel pedig feloldja:

```yaml
alias: "Hibrid Fűtés — Gyerek kártya esti zárás / reggeli nyitás"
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
      entity_id: switch.hibrid_futesvezerlo_gyerek_kartya_vezerles_engedelyezese
```

#### 6.3.8 Automatikus 24 órás sablonváltás (pl. Home Office naptárra)

Ha létrehoztál egy *Home Office* nevű 24 órás egyedi sablont a **4. Egyedi sablonok** fülön, egy naptár vagy segédkapcsoló alapján automatikusan átválthat rá, majd vissza a normál órarendre (`__normal_schedule__`):

```yaml
alias: "Hibrid Fűtés — Home Office sablon automatikus aktiválása"
mode: single
triggers:
  - trigger: state
    entity_id: input_boolean.home_office_ma
actions:
  - action: select.select_option
    target:
      entity_id: select.hibrid_futesvezerlo_aktiv_futesi_orarend
    data:
      option: "{{ 'Home Office' if is_state('input_boolean.home_office_ma', 'on') else '__normal_schedule__' }}"
```


### 6.4 Natív Home Assistant szolgáltatások (`services.yaml`, `v2.0.0+`)

A `v2.0.0`-tól az integráció **6 natív Home Assistant szolgáltatást** regisztrál (`hybrid_heating.*`), így automatizációkból, scriptekből, fali gombokról és hangasszisztensekből is közvetlenül hívható:

| Szolgáltatás | Paraméterek | Működés |
| :--- | :--- | :--- |
| `hybrid_heating.start_boost` | `room_id` *(opc.)*, `minutes` *(opc.)*, `delta_temp` *(opc.)* | Globális vagy szobaszintű Boost indítása |
| `hybrid_heating.cancel_boost` | `room_id` *(opc.)* | Aktív globális vagy szobai Boost azonnali leállítása |
| `hybrid_heating.set_room_override` | `room_id`, `temp`, `hvac_mode` (`heat`/`cool`/`off`) | Szobaszintű ideiglenes kézi felülbírálás (átadáskor is megmarad) |
| `hybrid_heating.clear_overrides` | *(nincs)* | Összes aktív kézi szobai és eszköz-felülbírálás törlése |
| `hybrid_heating.set_control_mode` | `mode` (`automatic`/`comfort`/`cooling`/`paused`) | Vezérlési mód váltása |
| `hybrid_heating.reset_calibration` | *(nincs)* | Összes tanult dinamikus klíma-eltolás nullázása (`0 °C`) |
| `hybrid_heating.reset_source_faults` | *(nincs)* | Karanténba helyezett forráshibák (A2W, gáz, puffer szivattyú, szolár) azonnali nyugtázása (`v2.0.2+`) |

---

## 7. Gyakorlati példa #1: Vegyestüzelésű puffer + Fancoil + Split klíma + PV + 20 kWh akkumulátor

Ez a referencia-konfiguráció egy szigetelt, ~190 m²-es családi ház valós, napi használatban bizonyított hibrid fűtési rendszerét mutatja be, ahol a fűtés gerince (~80%) a fás puffer + fancoil, a napelemes többletet és a begyújtás nélküli napokat (~20%) pedig 3 db inverteres split klíma viszi.

### 7.1 Hardver-topológia

* **Vizes fűtési kör:** Vegyestüzelésű kazán → **900 literes puffertartály** belső hőcserélővel → elektronikus fűtőköri szivattyú (`switch.puffer_szivattyu`, körönként ~3 l/perc beszabályozással) → 3 szobai fancoil (`climate.gyerekszoba_fancoil`, `climate.haloszoba_fancoil`, `climate.ebedlo_fancoil`).
* **Szenzorok a kazánházban:** Puffer hőmérő (`sensor.kazanhaz_puffer`), visszatérő ág hőmérő (`sensor.kazanhaz_visszatero`).
* **Kiegészítő / napelemes fűtés:** 3 db split klíma (`climate.ebedlo_klima`, `climate.gyerekszoba_klima`, `climate.halo_klima`).
* **Napelem és energiatároló:** 8,5 kWp napelem + 10 kW háromfázisú hibrid inverter (`sensor.inverter_pv_power`, `sensor.inverter_load_power`) + **20 kWh alacsonyfeszültségű (48 V) LFP akkumulátor** (`sensor.inverter_battery_soc`).
* **Szobai vezérlés:** Szobánként külső hőmérő + Zigbee fali tükörtermosztát + fali tabletek (Családi és PIN-védett Gyerek kártyával).

### 7.2 Ajánlott beállítások blokkonként

#### 1. Aktív alrendszerek
* **BE:** Puffertartály, Fancoilok / vizes fűtőkörök, Split klímák, Napelem (PV), Akkumulátor.
* **KI:** Napkollektor, A2W hőszivattyú, Gázkazán.

#### 3–7. blokk kulcsbeállításai és indoklása

| Blokk | Paraméter | Ajánlott érték | Miért ennyi? |
| :--- | :--- | :--- | :--- |
| **3.** | Fagyvédelem / Nyári leállás | `16,0 °C` / `18,0 °C` | Biztonságos alsó korlát, enyhe tavaszi napokon ne fűtsön feleslegesen |
| **3.** | Kézi felülbírálás / Min–Max sáv | `120 perc` / `17–26 °C` | Két óra kényelmesen elég egy esti rátekerésre, utána visszatér az órarendhez |
| **3.** | Gyerek kártya (PIN + sáv) | `Zárva`, `19,5–23,0 °C`, `4 jegyű PIN`, `15 perc` | A gyerekek tabletről nem tudják sem 16, sem 28 fokra tekerni a szobát |
| **4.** | Puffer min / Vész / Visszatérő min | `40 °C` / `80 °C` / `30 °C` | `30 °C` alatt a fancoil nem fúj hideget; `80 °C`-nál automatikusan elvonja a felesleges hőt |
| **4.** | Szivattyú auto lekapcsolás | **BE** | Hideg puffernél és PV szünetnél azonnal leállítja a szivattyút |
| **4.** | **Pump Eco mód** | **BE**, `Automata (öntanuló)`, `10p` előforg., `10p` min futás, `15p` min állás, `2p` utókering. | Megőrzi a 900 l puffer rétegződését; 3 hideg felfutás (kb. 5–6 perc) után magától pontosan számolja az előforgatást |
| **5.** | **Szükséges PV-fedezet (%)** | **`100%`** | Csak valódi, 100%-ban fedezett napelemes többletből indít klímát |
| **5.** | Becsült fogyasztás klímánként | `550–650 W` | Reális fűtési teljesítményfelvétel, így nem lépcsőzik fel túl korán |
| **5.** | Direkt PV indítási / leállási késleltetés | `120–180 mp` / `150–180 mp` | Nem ugrik fel rövid felhőrésre, de felhősödéskor 2,5–3 perc alatt visszaáll a meleg pufferre |
| **5.** | Akku indítási / leállítási SOC | **`35%` / `21%`** | Kényelmes ~2,8 kWh hiszterézis-sáv a 20 kWh akkun — nincs sűrű ciklusozás |
| **5.** | PV / akkus klímamód szüneteltesse a fancoilt | **BE** | Napelemes szobában spórolja a puffer meleg vizét |
| **5.** | **Meleg puffer elsőbbsége az akkuval szemben** | **BE** | Ha elmegy a nap és meleg a puffer, visszaáll fára — az akku megmarad az éjszakai házi fogyasztásra |
| **5.** | **Részleges napelemes átállás** | **BE** | Téli alacsony napsütésnél is kihasználja 1–2 klímával a PV-többletet, míg a többi szoba pufferről fűt |
| **5.** | **Lemerült akkunál a Direkt PV is várjon** | **BE** | Ha az akku elérte a `21%`-ot, `35%`-ig tisztán töltődik, +1%-nál nem rángatja a klíma |
| **5.** | Leolvasztás-védelem | **BE**, `-5,0 °C` | Kemény fagyban meleg puffernél kerüli a jegesedő klíma-leolvasztást |
| **6.** | Külső bivalens / Min. belső garancia | `-5,0 °C` / `20,0 °C` | Begyújtás nélküli napokon `-5 °C` felett teljes órarendet fűt a klíma, alatta `20 °C`-ot tart |
| **6.** | Klíma min. futás / pihenő / csúsztatás | `5–10 perc` / `5–10 perc` / `7 mp` | Kíméli a kompresszorokat és az invertert indításkor |
| **6.** | Auto-Away | **KI** (igény szerint BE) | Ha nincs napi távoli elutazás, kikapcsolva kiszámíthatóbb |
| **7.** | Dinamikus klíma-kalibráció | **BE**, `persist`, **`10–15 perc`** | Finoman kiegyenlíti a mennyezeti hőszenzor hibáját; Boost alatt automatikusan szünetel |
| **7.** | Boost idő / emelés / kettős forrás | `60 perc` / `+2,0 °C` / **KI** (vagy BE) | **KI** mellett meleg puffernél csak a fancoilt hajtja meg (nem kapcsolja be az elektromos klímát); **BE** mellett vészgyorsfűtéshez mindkettőt |
| **7.** | Begyújtás-emlékeztető | **BE**, `45 °C`, `7–22 óra`, PV némítás BE, leégő tűz BE | Pont akkor szól telefonra, amikor érdemes újrarakni a kazánt |

### 7.3 Eszközök & Szobák konfiguráció

| Helyiség | Hőtermelők a szobában | Külső hőmérő | Tükörtermosztát mód | Hiszterézis (fancoil) | PV-prioritás (klíma) |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **Ebédlő** | Ebédlő Fancoil + Ebédlő klíma | `sensor.ebedlo_homero` | Hibrid (`follow_active`) | `0 / 0 °C` (ha `generic_thermostat`) vagy `0,3 / 0,3 °C` | **1.** (elsőként indul PV-re) |
| **Gyerekszoba** | Gyerekszoba Fancoil + Gyerekszoba klíma | `sensor.gyerekszoba_homero` | Hibrid (`follow_active`) | `0 / 0 °C` vagy `0,3 / 0,3 °C` | **2.** |
| **Hálószoba** | Hálószoba Fancoil + Háló klíma | `sensor.haloszoba_homero` | Hibrid (`follow_active`) | `0 / 0 °C` vagy `0,3 / 0,3 °C` | **3.** |

### 7.4 Hogyan működik ez egy valós téli napon?

1. **07:00 — Reggeli fűtés pufferről:** A puffer `62 °C`. A Pump Eco `06:53`-kor (az öntanult `k` állandó alapján 7 perccel előbb) elindítja a szivattyút (`preheat`), így `07:00`-re már `32 °C` a visszatérő, a fancoilok hideg befúvás nélkül indulnak.
2. **09:30 — Szobák felmelegedtek:** Minden szobahőmérő elérte a `cél + 0,1 °C`-ot. A Pump Eco 2 perc utókeringetés (`overrun`) után leállítja a szivattyút (`eco_standby`) — a klímák **nem** indulnak el, a puffer rétegződése sértetlen marad.
3. **11:15 — Kisüt a nap (`1800 W` PV, házterhelés `500 W`, akku `48%`):** `120 mp` után elindul a **Direkt PV (1. klímalépcső)**: az `Ebédlő klíma` ingyen fűt napból, az `Ebédlő Fancoil` szünetel. A Gyerekszoba és Hálószoba továbbra is a pufferen marad. Ha a nap `2500 W` fölé megy, belép a 2. klíma is.
4. **13:40 — Befelhősödik (`400 W` PV):** Lejár a `180 mp`-es felhőkésleltetés → a rendszer **visszaadja az Ebédlőt a meleg puffernek** (mivel a *Meleg puffer elsőbbsége* BE van kapcsolva, az akkut egyáltalán nem meríti!).
5. **16:00 — Lemerült akku védelem:** Ha az akku napközben egyszer elérte a `21%`-ot, a valós idejű retesz lezárja (`Töltésre vár (21% → 35%)`), és egy hirtelen délutáni napsugárra sem enged klímát rángatni `35%`-ig.
6. **Másnap — Nincs kedvetek begyújtani:** A puffer `39 °C` alá hűl (`buffer_cold`). A rendszer nem vár sem PV-re, sem akkura: `−5 °C` felett **Bivalens komfort** módban a 3 klíma automatikusan átveszi a ház teljes fűtését az órarend szerint.

---

## 8. Gyakorlati példa #2: Akku nélküli PV + Levegő–víz (A2W) hőszivattyú + Gázkazán hibrid rendszer

Ez a példa egy modern, **akkumulátor nélküli** napelemes rendszerrel ellátott házat mutat be, ahol a fő hőtermelő egy **7–8 kW-os R290 monoblokk levegő–víz (A2W) hőszivattyú** (fűtés + nyári hűtés), a kemény téli fagyokban pedig egy **kondenzációs gázkazán** segít be (bivalens váltás). A rendszerben két külön fűtőkör van: a földszinten padlófűtés/fancoil (hűtéssel), az emeleten pedig radiátorok (hűtés tiltva).

### 8.1 Hardver- és hidraulikai topológia

* **Hőtermelők:**
  * **Levegő–víz hőszivattyú (A2W):** `climate.a2w_hoszivattyu` (vagy indító relé `switch.a2w_enable`), előremenő/visszatérő hőmérők (`sensor.a2w_eloremeno`, `sensor.a2w_visszatero`), fogyasztásmérő (`sensor.a2w_power`).
  * **Kondenzációs gázkazán:** OpenTherm / okos termosztát (`climate.gazkazan`) és/vagy 3-járatú váltószelep / indító relé (`switch.gazkazan_rele`).
* **Hidraulikai elrendezés (2 gyakori eset):**
  * **„A” változat (Ajánlott PV tároláshoz — `main_buffer`):** A hőszivattyú és a gázkazán egy **közös pufferre** (pl. 200–300 l hidraulikai váltó / puffer, `sensor.puffer_homerseklet`) dolgozik. Előnye: **akkumulátor nélkül is tudsz napenergiát tárolni** a vízben a `a2w_pv_boost_delta` (+5 °C túlfűtés) segítségével!
  * **„B” változat (Puffer nélkül — `direct`):** Ha nincs külön puffered (vagy csak egy 50–100 l soros visszatérő tartályod van), válaszd a `direct` bekötést — ekkor a vezérlő közvetlenül a szobai igények alapján kapcsolja az A2W-t vagy a gázkazánt.
  * *(Az alábbi táblázat az „A” — közös pufferes — változatot mutatja be, zárójelben jelezve a `direct` eltéréseket.)*
* **Fűtőkörök (zónaszelepekkel):**
  * **1. kör — Földszint (Padlófűtés / Fancoil):** `switch.kor_foldszint_szelep`, nyári hűtés **ENGEDÉLYEZVE**.
  * **2. kör — Emelet (Radiátorok):** `switch.kor_emelet_szelep`, nyári hűtés **TILTÁVA** (nyáron nem enged hideg vizet a radiátorokba).
* **Napelem (akku nélkül):** 6 kWp napelem + hálózatra visszatápláló inverter (`sensor.pv_teljesitmeny_w`, `sensor.haz_terheles_w`). **Nincs akkumulátor!**

### 8.2 Ajánlott beállítások blokkonként

#### 1. Aktív alrendszerek
* **BE:** Puffertartály *(„B” direct változatnál KI)*, Fancoilok / vizes fűtőkörök, Napelem (PV), **Levegő–víz (A2W) hőszivattyú**, **Gázkazán**.
* **KI:** Split klímák, Akkumulátor, Napkollektor.

#### 2–9. blokk kulcsbeállításai és indoklása

| Blokk | Paraméter | Ajánlott érték | Miért ennyi? |
| :--- | :--- | :--- | :--- |
| **2.** | Belső referencia páratartalom (%) | `sensor.nappali_paratartalom` | Kötelező tartalék a nyári A2W harmatponti védelemhez (szobánkénti szenzor még jobb) |
| **3.** | Fagyvédelem / Nyári leállás | `16,0 °C` / `18,0 °C` | `18 °C` kinti hőfok felett leállítja a fűtési szezont |
| **4.** | Puffer min / Vész / Visszatérő min | `32 °C` / `75 °C` / `25 °C` | Padlófűtés/alacsony hőmérsékletű rendszerhez alacsonyabb vízhőfok-küszöbök kellenek, mint fás kazánhoz! |
| **4.** | Szivattyú auto lekapcsolás + Pump Eco | **BE** + **Pump Eco BE** (`manual 5p` vagy `auto`) | Ha nincs szobai hőigény, leállítja a szekunder keringetőt |
| **5.** | **Szükséges PV-fedezet (%)** | **`100%`** | Akkumulátor nélkül csak akkor indítson A2W PV puffer-túlfűtést, ha valóban van szabad napelem-többlet (és `PV ≥ 600 W`) |
| **6.** | **Külső bivalens küszöb (°C)** | **`-3,0 °C`** (vagy `-5,0 °C`) | Ez a határ választja el az **Enyhe idő** és a **Hideg idő** forrásprioritását! |
| **8.** | **Enyhe idő forrásprioritás** | **`A2W → Meleg puffer → Split klíma → Gáz`** (`a2w_buffer_ac_gas`) | Enyhe időben (`≥ -3 °C`), ahol az A2W COP-ja magas (`3,5–5,0`), **mindig a hőszivattyú fűt** |
| **8.** | **Hideg idő forrásprioritás** | **`Gáz → Meleg puffer → A2W → Split klíma`** (`gas_buffer_a2w_ac`) | Kemény fagyban (`< -3 °C`), ahol a hőszivattyú COP-ja leesik és gyakran olvaszt, **automatikusan átveszi a gázkazán** |
| **8.** | A2W hidraulikai bekötés | `main_buffer` *(vagy `direct`)* | `main_buffer` esetén a közös pufferbe tölt és működik a PV puffer-túlfűtés |
| **8.** | **A2W alsó bivalens külső küszöb (°C)** | **`-5,0 °C`** | `-5 °C` alatt az A2W-t teljesen kíméli (elérhetetlennek jelöli), a fűtést kizárólag a gázkazán viszi |
| **8.** | A2W puffer célhőmérséklet (°C) | **`42,0 °C`** | Alacsony hőmérsékletű padló/fancoil rendszerhez optimális, magas COP mellett |
| **8.** | **A2W PV puffer-túlfűtés (+°C)** | **`+6,0 °C`** | **„Vízi akkumulátor”!** Ha délben süt a nap (`PV ≥ 600 W` és `≥ 100%` fedezet), `42 °C` helyett **`48 °C`-ra** tölti a puffert ingyen áramból |
| **8.** | Gázkazán hidraulikai bekötés | `main_buffer` *(vagy `direct`)* | Közös pufferre dolgozik (váltószeleppel/visszacsapókkal elválasztva az A2W-től) |
| **8.** | Gáz puffer indítási / leállítási hőfok | **`40,0 °C` / `50,0 °C`** | Hideg időben `≤ 40 °C`-nál indítja a gázkazánt, és `50 °C`-ig tölti (nincs sűrű kazánkapcsolgatás) |
| **9.** | **Automatikus nyári HVAC hűtés** | **BE**, indulás **`25,0 °C`** | Nyári profilnál `25 °C` külső hőfok felett automatikusan elindítja a vizes hűtést (`23,5 °C`-nál áll le) |
| **9.** | **A2W engedélyezése nyári hűtésre** | **BE** | Hűtés üzemmódban a gázkazán garantáltan `off` marad, csak az A2W dolgozik |
| **9.** | **A2W abszolút min. vízhőfok / Harmatponti $\Delta T$** | **`16,0 °C`** (padlónál) / **`+2,5 °C`** | Padlóhűtésnél szigorúbb, `16 °C` alsó korlát és `+2,5 °C` harmatpont-ráhagyás a páralecsapódás kizárására |

### 8.3 Fűtőkörök és hiszterézis beállítása (Eszközök & Szobák)

| Fűtőkör | Vezérlő entitás | Tartozó termosztátok | Automatikus zárás | Nyári hűtés (`allow_cooling`) | Ajánlott hiszterézis (Haladó nézet) |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **Földszint (Padló / Fancoil)** | `switch.kor_foldszint_szelep` | Nappali, Konyha | **BE** | **BE** | Padlófűtés: **`Be 0,5 °C / Ki 0,0 °C`** (hőtehetetlenség miatt ne fűtsön túl!) |
| **Emelet (Radiátorok)** | `switch.kor_emelet_szelep` | Háló, Dolgozó | **BE** | **KI** *(kötelező!)* | Radiátor: **`Be 0,4 °C / Ki 0,0 °C`** |

> **Figyelem:** Ha a szobai termosztátjaid Home Assistant `generic_thermostat` entitások (melyek már rendelkeznek saját `cold_tolerance` / `hot_tolerance` hiszterézissel), hagyd a vezérlőben a hiszterézist **`0,0 / 0,0 °C`**-on!

### 8.4 Hogyan működik ez a rendszer a négy évszakban?

1. **Őszi / enyhe téli nap (`+4 °C` kint, borult):** A külső hőmérséklet `≥ -3 °C`, ezért az enyhe prioritás lép életbe (`a2w_buffer_ac_gas`). A **levegő–víz hőszivattyú** `42 °C`-on tartja a puffert (vagy `direct` módban közvetlenül fűti a nyitott zónaszelepes köröket), a gázkazán végig áll.
2. **Napsütéses téli dél (`+2 °C` kint, `3200 W` PV, akku nincs):** A PV-fedezet eléri a `100%`-ot és `≥ 600 W` → aktiválódik az **`A2W PV puffer-tárolás`** (`a2w_pv_buffer_heating`). A hőszivattyú a szabad napelemes áramból **`48 °C`-ra (`42 + 6 °C`)** fűti fel a puffert, így este naplemente után több órán át a tárolt hőből fűt a ház hálózati vételezés nélkül.
3. **Kemény januári éjszaka (`-8 °C` kint):** A külső hőmérséklet átlépi a bivalens küszöböt (`-3 °C`) és az A2W alsó határát (`-5 °C`). A vezérlő leállítja a hőszivattyút, és a hideg prioritás (`gas_buffer_a2w_ac`) alapján átadja a fűtést a **gázkazánnak**, amely `40–50 °C` között hatékonyan, leolvasztás nélkül tartja a puffert. Reggel, amint melegszik az idő `-3 °C` fölé, automatikusan visszavált hőszivattyúra.
4. **Kánikulai júliusi délután (`+32 °C` kint, Nyári profil, `24 °C` / `60%` páratartalom bent):**
   * Az `auto_summer_cooling` automatikusan elindítja a **Központi A2W hűtést** (`cooling_a2w`).
   * A gázkazán biztosan `off`, az **Emeleti radiátor kör** zónaszelepe automatikusan **zárva marad** (`allow_cooling: false`), csak a **Földszinti kör** nyit ki.
   * A vezérlő kiszámítja a szobai harmatpontot (`24 °C` és `60%` RH mellett kb. **`15,8 °C`**), hozzáadja a `+2,5 °C` biztonsági tartalékot → a biztonságos alsó vízhőfok **`18,3 °C`**. Ha az A2W előremenő vize `18,3 °C` alá esne, a **Harmatpont-védelem** azonnal szünetelteti a vizes hűtést, megelőzve a padlón a páralecsapódást (`19,3 °C`-nál old ki).

---

## 9. Gyakorlati példa #3: Csak gázkazán (többzónás radiátoros / padlófűtéses rendszer)

Ez a példa azt mutatja meg, hogy a **Hybrid Heating Controller** egy egyszerű, **kizárólag gázkazános** lakásban vagy családi házban (puffer, klíma és napelem nélkül) is rendkívül átlátható és kényelmes: a nem használt alrendszerek (PV, akku, puffer, klíma) teljes egészében eltűnnek a felületről, miközben megkapod az 1–4 hetes órarendet, a különleges napokat és nyaralás-előfűtést, az ablaknyitás-védelmet, a zónaszelepes/okosradiátor-vezérlést, a fali tükörtermosztátokat és a Családi / PIN-védett Gyerek fali kártyákat.

### 9.1 Hardver-topológia

* **Hőtermelő:** Kondenzációs gázkazán — vezérelve OpenTherm / okos kazántermosztáttal (`climate.gazkazan`) és/vagy egy egyszerű szárazkontaktusos indító relével (`switch.gazkazan_rele`, pl. Shelly / Zigbee relé).
* **Hőleadók / zónák (két tipikus kiépítés):**
  * **Többzónás okos radiátoros / zónaszelepes kiépítés (ajánlott):** Szobánként Zigbee okos radiátorszelepek (TRV) vagy helyiségenkénti termosztátok (`climate.nappali_trv`, `climate.halo_trv`, `climate.gyerekszoba_trv`, `climate.furdo_trv`) + opcionálisan körönkénti zónaszelepek (`switch.kor_foldszint_szelep`, `switch.kor_emelet_szelep`) és külső szobahőmérők (`sensor.nappali_homero` stb.).
  * **Egyetlen központi termosztátos kiépítés (minimál):** Ha nincsenek okos szelepeid, elég csak a `has_gas_boiler` alrendszert bekapcsolni `gas_coupling: direct` módban a gázkazán `climate.*` / `switch.*` entitásával — ekkor egyetlen fűtési zónaként működik.
* **Nincs puffer, nincs szivattyú-különkapcsoló, nincs klíma és nincs napelem.**

### 9.2 Ajánlott beállítások blokkonként

#### 1. Aktív alrendszerek
* **BE:** **Gázközponti fűtés (gázkazán)**, valamint többzónás radiátor/padlófűtés esetén **Fancoilok / vizes fűtőkörök** (`has_fancoils`).
* **KI:** Puffertartály, Split klímák, Napelem (PV), Akkumulátor, Napkollektor, A2W hőszivattyú.

#### 2–8. blokk kulcsbeállításai és indoklása

| Blokk | Paraméter | Ajánlott érték | Miért ennyi? |
| :--- | :--- | :--- | :--- |
| **2.** | Fancoil / vizes termosztátok | Szobai TRV-k / zónatermosztátok (`climate.*`) | Ezeket vezérli a rendszer szobánként az órarend szerint; puffer hiányában (`has_buffer: KI`) nincs visszatérő csőküszöb-várakozás |
| **2.** | Külső hőmérő vagy időjárás | Üres (`weather.forecast_home`) vagy saját szenzor | Nyári fűtés-tiltáshoz (`summer_outdoor_cutoff`) használja |
| **3.** | Fagyvédelem / Nyári leállás | `16,0 °C` / `18,0 °C` | Tavasszal `18 °C` kinti hőmérséklet felett automatikusan leállítja a fűtést |
| **3.** | Kézi felülbírálás / Min–Max sáv | `120 perc` / `17–25 °C` | Ha valaki eltekeri a fali termosztátot vagy a TRV-t, 2 óráig tartja, utána visszaáll az órarendre |
| **3.** | Ablaknyitás / zárás késleltetés | `30 mp` / `10 mp` | Szellőztetésnél az adott szoba TRV-jét/termosztátját szünetelteti, így a gázkazán nem fűti az utcát |
| **3.** | Gyerek kártya (PIN + sáv) | `Zárva`, `19,5–23,0 °C`, `4 jegyű PIN`, `15 perc` | A gyerekszobában biztonságos sávban tartja a hőfokot |
| **7.** | Boost idő / emelés | `45–60 perc` / `+2,0 °C` | Egy gombnyomásos gyors felfűtés pl. esti fürdetéshez vagy hazaérkezéshez |
| **8.** | **Gázkazán hidraulikai bekötés** | **`direct`** *(Közvetlenül a fűtőkörökre, puffer nélkül)* | Nincs pufferhőfok-hiszterézis: közvetlenül a zónák valós fűtési igénye indítja és állítja le a kazánt |
| **8.** | Gázkazán `climate` / `switch` | `climate.gazkazan` és/vagy `switch.gazkazan_rele` | Ha bármely zóna fűtést kér, a kazán `heat` / `on` parancsot kap; ha minden zóna kielégült vagy kikapcsolt, azonnal `off` |
| **8.** | Enyhe / Hideg forrásprioritás | `Gáz → ...` (`gas_buffer_a2w_ac`) | Egyetlen hőtermelőnél mindig a gázkazán az aktív forrás (`gas_heating`) |

### 9.3 Eszközök, szobák és hiszterézis beállítása

| Helyiség | Hőleadó | Külső szobahőmérő | Ajánlott hiszterézis (Haladó nézet) | Ablakérzékelő |
| :--- | :--- | :--- | :--- | :--- |
| **Nappali (Padlófűtés)** | `climate.nappali_zona` | `sensor.nappali_homero` | **`Be 0,5 °C / Ki 0,0 °C`** *(vagy `0/0`, ha `generic_thermostat`)* | Teraszajtó szenzor |
| **Hálószoba (Radiátor)** | `climate.halo_trv` | `sensor.halo_homero` | **`Be 0,4 °C / Ki 0,0 °C`** *(vagy `0/0`, ha TRV sajátja jó)* | Háló ablak szenzor |
| **Gyerekszoba (Radiátor)** | `climate.gyerekszoba_trv` | `sensor.gyerekszoba_homero` | **`Be 0,4 °C / Ki 0,0 °C`** | Gyerekszoba ablak |

> **Miért előnyös a `Ki 0,0 °C` padlófűtésnél és radiátornál?** A forró radiátor és a vastag betonpadló leállás után még 20–40 percig adja le a hőt. Ha pontosan a célhőfokon (`Ki 0,0 °C`) elzárja a szelepet és leállítja a kazánt, nem fut túl `1–1,5 °C`-kal a szoba, ami közvetlenül gázt takarít meg.

### 9.4 Hogyan működik a mindennapokban?

1. **Reggel `06:00`:** A Nappali és a Fürdő órarendje `22 °C`-ra ugrik. A vezérlő nyitja az érintett zónákat és indítja a gázkazánt (`Gázkazán fűtés`), a Hálószoba marad `19 °C`-on.
2. **Szellőztetés `08:15`:** Kinyitják a hálószoba ablakát → `30 mp` múlva a háló szelepe lezár, a többi szoba zavartalanul működik tovább.
3. **Napközben (`09:00–16:00`):** Az órarend minden szobát `19,5 °C`-ra vesz vissza — ha egyetlen zóna sem kér hőt, a gázkazán teljesen leáll (`Készenlét`).
4. **Téli síelés (Különleges napok → Nyaralás):** 5 napig `16,5 °C`-on tartja a lakást, majd a hazaérkezés napján a beállított előfűtési órában (pl. `14:00`-kor) automatikusan visszaáll a normál órarendre, így meleg ház vár.

---

## 10. Gyakorlati példa #4: Napelem (PV) + Akkumulátor + Split klímák (teljesen elektromos rendszer)

Ez a konfiguráció egy **teljesen elektromos, vizes kör és puffer nélküli** házat mutat be, ahol a fűtést és a nyári hűtést is inverteres split klímák végzik, mögöttük napelemmel és házi akkumulátorral. A rendszer tökéletesen kiaknázza a vezérlő háromlépcsős energia-gazdálkodását (**Direkt PV → Akkumulátor → Hálózat**), miközben folyamatos inverter-modulációval, zajcsökkentett éjszakai profillal és felhős klíma-védelemmel üzemel.

### 10.1 Hardver-topológia

* **Hőtermelők / hőleadók:** 3–4 db inverteres split klíma (`climate.nappali_klima`, `climate.gyerekszoba_klima`, `climate.halo_klima`, `climate.dolgozo_klima`).
* **Napelem és akkumulátor:** Pl. 6–10 kWp napelem + hibrid inverter (`sensor.inverter_pv_power`, `sensor.inverter_load_power`) + 10–20 kWh akkumulátor (`sensor.inverter_battery_soc`).
* **Szobai szenzorok:** Szobánként külső szobahőmérő (`sensor.*_homero`) a pontos **dinamikus klíma-kalibrációhoz** (mivel a klímák a plafon alatt mérnek!), opcionálisan ablaknyitás-érzékelők és fali tükörtermosztátok.
* **Nincs puffer, nincs fancoil, nincs gázkazán.**

> **Fontos belső működés (`has_other_heating_subsystems = False`):** Mivel ebben a felállásban nincs más (vizes/gázos) tartalék hőtermelő, a vezérlő **soha nem kapcsolja ki** az ütemezett klímákat akkor sem, ha a napelem csak 1 klímát bír el, vagy ha lemerült az akkumulátor, és kemény fagyban sem csökkenti vissza a kényelmi hőfokot a minimum tartalékra — hanem zökkenőmentesen, kompresszor-rángatás nélkül tovább fűt hálózatról a teljes órarendi hőfokra, miközben pontosan méri a PV-s és akkus fűtési üzemórát és kWh-t!

### 10.2 Ajánlott beállítások blokkonként

#### 1. Aktív alrendszerek
* **BE:** **Split klímák / hőszivattyúk**, **Napelemes rendszer (PV)**, **Akkumulátoros tároló**.
* **KI:** Puffertartály, Fancoilok / vizes fűtőkörök, Napkollektor, A2W hőszivattyú, Gázkazán.

#### 3–9. blokk kulcsbeállításai és indoklása

| Blokk | Paraméter | Ajánlott érték | Miért ennyi? |
| :--- | :--- | :--- | :--- |
| **3.** | Fagyvédelem / Nyári leállás | `16,0 °C` / `18,0 °C` | `18 °C` kinti hőfok felett leállítja a téli fűtést |
| **3.** | Diagnosztikai entitások (Recorder) | **BE** (opcionális) | Létrehozza a `pv_runtime`, `battery_runtime`, `pv_energy_estimate`, `battery_energy_estimate` szenzorokat az energia-statisztikákhoz |
| **5.** | Szükséges PV-fedezet (%) | **`100%`** | Akkor minősíti Direkt PV üzemnek (`pure_pv_heating`), amikor a nap 100%-ban fedezi a házat + klímát |
| **5.** | Becsült fogyasztás klímánként | `550–700 W` | Inverteres klíma átlagos fűtési terhelése |
| **5.** | Direkt PV indítási / leállási késleltetés | `120 mp` / `180 mp` | Felhőszűrés: rövid átvonulásra ne ugráljon az üzemmód |
| **5.** | **Akku indítási / leállítási SOC (%)** | **`35%` / `20%`** | A valós idejű lemerülés-retesz `20%`-nál lezárja az akkus módot és csak `35%`-nál nyitja újra (nincs +1%-os rángatás) |
| **5.** | Lemerült akkunál a Direkt PV is várjon | **BE** (vagy KI) | **BE:** `20%` után a nap előbb feltölti `35%`-ig az akkut; **KI:** napsütésben azonnal PV-üzembe lép |
| **6.** | **Klímaindítási csúsztatás (mp)** | **`7–10 mp`** | Induláskor egymás után, 7–10 mp különbséggel kapcsolja a klímákat — kíméli az inverter csúcsterhelését |
| **6.** | **Klíma min. futási / pihenőidő** | **`10–15 perc` / `5–10 perc`** | Kompresszorvédelem: megakadályozza a rövid ciklusozást |
| **6.** | Auto-Away (opcionális) | `BE` (`18,0 °C`) + `zone.home` jelenlét | Ha senki nincs otthon (`presence_entity`), takarékos `18 °C`-ra veszi vissza a klímákat |
| **7.** | **Dinamikus klíma-kalibráció** | **BE**, `persist`, **`10–15 perc`** | Elengedhetetlen klímás fűtésnél: a külső szobahőmérő alapján `±3,0 °C`-ig korrigálja a mennyezeti érzékelő hibáját (Boost alatt automatikusan szünetel!) |
| **7.** | **Csendes / éjszakai ventilátor-profil** | **BE**, `21:00–07:00`, `quiet` / `auto` | Alvás közben automatikusan halk fokozatra kapcsolja a hálószobai és gyerekszobai klímákat |
| **7.** | Boost idő / fűtési / hűtési eltolás | `45 perc` / `+2,0 °C` / `-1,5 °C` | Gyors felfűtés télen vagy gyors hűtés nyáron hazaérkezéskor |
| **9.** | **Automatikus nyári HVAC hűtés** | **BE**, indulás **`25,0 °C`** | Nyári profilnál `25 °C` felett automatikusan hűt (`cooling_pv` → `cooling_battery` → `cooling_ac`), harmatpont-korlátozás nélkül |

### 10.3 Hogyan működik ez a rendszer egész évben?

1. **Téli napsütéses délelőtt (`10:30`):** A PV eléri a `100%`-os fedezetet → **Direkt PV ingyenfűtés** (`pure_pv_heating`). Az elsőként rangsorolt klímák (pl. Nappali, Gyerekszoba) napelemről mennek, a többi ütemezett szoba pedig szintén zavartalanul tartja az órarendi hőfokot (nem hűl ki egyetlen szoba sem).
2. **Délután naplemente után (`17:00`, akku `75%`):** A PV lecsökken, az akku retesze `KÉSZ` → átvált **Akkumulátoros klímafűtés** (`battery_heating`) módra, és méri az akkuról elhasznált üzemórát és energiát.
3. **Éjszaka (`21:00`):** Az éjszakai ventilátor-profil automatikusan **`quiet`** fokozatra váltja a klímákat a csendes alváshoz. Amikor hajnalban az akku eléri a `20%`-ot, a retesz lezár (`Töltésre vár (20% → 35%)`), a vezérlő pedig zökkenőmentesen, a klímák leállítása nélkül átlép **Bivalens komfort** (hálózati) üzembe, így reggelig pontosan tartja a beállított hőmérsékletet.
4. **Nyári kánikula (Nyári profil, `31 °C` kint):** Az `auto_summer_cooling` automatikusan bekapcsolja a hűtést: napközben **`Direkt PV ingyenhűtés`** (`cooling_pv`), kora este **`Akkumulátoros hűtés`** (`cooling_battery`), késő este pedig **`Split klíma hűtés`** (`cooling_ac`), a felhős klímák lassú visszajelzéseiből pedig a `v1.9.7` `ack`/`temp_ack` védelme miatt soha nem keletkezik hamis kézi felülbírálás.

> **Tipp — Ha a PV + Akku + Split klímák mellé meglévő gázkazánod is van (Gáz + Klíma + PV + Akku hibrid):**  
> Kapcsold be az 1. blokkban a **Gázkazán** (`gas_coupling: direct`) alrendszert is, a 6. blokkban állítsd a külső bivalens küszöböt pl. **`0 °C` vagy `-3 °C`**-ra, a 8. blokkban pedig válaszd enyhe időre a **`Split klíma → A2W → Meleg puffer → Gáz`** (`ac_a2w_buffer_gas`), hideg időre a **`Gáz → Meleg puffer → A2W → Split klíma`** (`gas_buffer_a2w_ac`) prioritást! Így enyhe időben és napsütésben a klímák fűtenek olcsón/ingyen, kemény fagyban viszont a gázkazán veszi át a fő fűtést.

---

## 11. Adattárolás, biztonsági mentés és szerverköltöztetés

### 11.1 Hol tárolja az integráció az adatokat?

A Hybrid Heating Controller minden adatát lokálisan, szabványos Home Assistant `.storage` JSON fájlokban őrzi (a `<entry_id>` az integráció egyedi azonosítója):

| Fájl / Tárolóhely | Mit tartalmaz? |
| :--- | :--- |
| `/config/.storage/core.config_entries` | Az integráció összes **Beállítások** fülön megadott paramétere és entitás-hozzárendelése (v2.0 kategória-menü) |
| `/config/.storage/hybrid_heating_schedule_<entry_id>` | Teljes **Téli és Nyári Fő órarend (`master_weeks`)** és eszközönkénti egyedi órarendek (1–4 hét), 24 órás sablonok, különleges napok, helyiségek, fűtőkörök, passzív gázkonvektorok, SCOP 1 teljesítmény/fokozat és `frost_only` beállítások, tükörtermosztátok, ablakérzékelők, eltolások és hiszterézisek |
| `/config/.storage/hybrid_heating_runtime_<entry_id>` | Futásidejű állapotok: főkapcsoló, vezérlési mód, akku-lemerülés retesz (`battery_can_discharge`), **puffer trend & 20 perces mintasor (`buffer_trend`, `buffer_rate_c_per_h`, `buffer_history_epoch`, `v2.5.2`)**, **futó Boost & kézi felülírások** (leálláskor is mentve), **Pump Eco öntanult csőállandó (`k_factor`)**, szobai **tehetetlenségi túllendülés (`overshoot_c`)**, tartós dinamikus klíma-eltolások, üzemóra/kWh számlálók, indulási pillanatkép |
| `/config/.storage/hybrid_heating_learning_<entry_id>` | Az **Öntanuló** rögzítő aktuális állapota és összegyűjtött órás mintái |
| `/config/.storage/hybrid_heating_analytics_<entry_id>.db` | Önálló, `WAL` módú helyi **SQLite elemző adatbázis** (`v2.3.0+`): `hourly_metrics` (`v2.5.1`-től külön `priming_sec`, `antiseize_sec`, `stagnant_buf_sec` és `hx_drop_priming` oszlopokkal) és `source_events` táblák 5 perces kötegelt mentéssel, 0 HA Recorder-terheléssel; a *Beállítások → Adatbázis karbantartás* menüből felügyelhető |
| `/config/.storage/hybrid_heating_ml_<entry_id>.db` | Különálló, `WAL` módú helyi **SQLite ML numerikus adatbázis** (`v2.5.1+`): `ml_samples` (5/10 perces rács), `ml_interventions` és `ai_proposal_reviews` (`pending_review` karantén, `ml`/`ai` forrásjelölés); a fejléci **`🤖 AI`** ablakból felügyelhető, az `analytics.db`-től teljesen független |
| Böngésző `localStorage` *(kliensoldali)* | Az **Egyszerű / Haladó** UI nézet (`hybrid_heating_ui_mode`) és a Beállítások / Eszközök fül összecsukott/kinyitott blokkjainak állapota (`hybrid_heating_card_states`) |

### 11.2 Teljes konfiguráció mentése és szelektív visszaállítása (`v1.9.9+`)

A **Beállítások** fül legfelső **💾 Teljes konfiguráció mentése és visszaállítása** kártyáján egyetlen gombnyomással kimentheted a teljes rendszert egy hordozható JSON fájlba (`hybrid-heating-backup-v2.5.2-ÉÉÉÉ-HH-NN.json`):

* **Egységes ZIP csomag és opcionális SQLite visszaállítás (`v2.3.0`):** A **Teljes mentés (ZIP)** gomb egyetlen `.zip` fájlba csomagolja a `config.json`-t és (ha be van pipálva) az online `sqlite3.backup()` API-val készült konzisztens `analytics.db` pillanatképet. Visszaállításkor a régi `.json` és az új `.zip` fájlok is feltölthetők, az `analytics.db` visszatöltése külön opcionális jelölőnégyzettel, útvonal-szűréssel és `PRAGMA integrity_check` vizsgálattal történik. A **Beállítások → Adatbázis karbantartás** menüben beállítható az automatikus megőrzés (`analytics_retention_days`, alapértelmezett `180` nap, `0` = korlátlan), illetve elvégezhető kézi tisztázás (`Purge`), tömörítés (`VACUUM`), épségellenőrzés és teljes nullázás.
* **Mit tartalmaz a teljes mentés?** Az összes aktív alrendszert (1. blokk), minden rendszer-entitást (2. blokk), mind a 153 paramétert és küszöbértéket, a teljes Téli és Nyári 1–4 hetes órarendet, a 24 órás egyedi sablonokat, a különleges napokat / nyaralásokat, az eszköz-finomhangolásokat (eltolások, hiszterézis, ablak- és tükörtermosztátok), a helyiségeket és fűtőköröket, a tanult Pump Eco csőállandót (`k`) és dinamikus klíma-eltolásokat, valamint minden mentett entitás barátságos nevét (`entity_labels`) a későbbi könnyű azonosításhoz.
* **Szelektív visszaállítás (checkboxokkal):** A **Konfig betöltése fájlból…** gomb megnyitja a visszaállítási varázslót (régebbi `.json` és új egységes `.zip` csomagokat is kezel!), ahol 8 külön pipával döntheted el, mit írj felül a futó rendszerben (köztük opcionálisan az **`analytics.db`** SQLite elemzési előzményeket és a **`master_weeks`** Fő órarendet is):
  1. *Paraméterek és küszöbértékek* (entitásfüggetlen — akkor is 100%-ban biztonságos, ha egy új szerveren minden entitásnév megváltozott!)
  2. *Aktív alrendszerek kapcsolói*
  3. *Rendszer-entitások* (szenzorok, szivattyú, klímák, fancoilok, A2W, gáz)
  4. *Órarendek* (Téli & Nyári 1–4 hét, sablonok, különleges napok)
  5. *Eszköz-beállítások* (eltolások, hiszterézis, PV-prioritás, ablak- és tükörtermosztátok)
  6. *Helyiségek (szobák) és fűtőkörök*
  7. *Tanult futásidejű értékek* (Pump Eco `k` állandó, dinamikus klíma-eltolások)
* **Intelligens entitás-átirányítás (Entity Remapping):** Ha egy új HA szerveren vagy eszközcsere után egy mentett termosztát, hőmérő, kapcsoló vagy ablakérzékelő már nem létezik a régi `entity_id`-ján, a varázsló kiemeli a hiányzó entitásokat (megjelenítve a régi barátságos nevüket is), és legördülő listából pontosan megadhatod, melyik új entitásra kerüljenek át az órarendjei, szobái, fűtőkörei és kalibrációi — vagy választhatod a *Kihagyás* / *Jelenlegi megtartása* opciót.
* **Órarend gyors mentése és teljes HA backup:** Az **Órarend (1–4 hét)** fülön továbbra is megmaradt a gyors órarend-export, a szabványos Home Assistant Full Backup pedig automatikusan menti a `/config/custom_components/hybrid_heating` és `/config/.storage/` mappákat is.

---

## 12. Hibaelhárítás és gyakori kérdések (GYIK)

### Miért kapcsolt be a split klíma, amikor a puffer meleg volt (`55–65 °C`)?
Ellenőrizd sorban az alábbi 5 pontot az **Élő állapot** fülön és a **Döntésnaplóban**:
1. **Aktív Boost + Kettős forrás:** Nézd meg a Helyiségek táblázat jobb szélén, nem világít-e narancssárgán egy `Boost +2°C` gomb (vagy fenn a globális Boost). Ha a 7. blokkban be van pipálva a *Boost alatt fancoil ÉS klíma egyszerre fűtsön*, a Boost szándékosan elindítja a klímát is.
2. **Túl alacsony PV-fedezet (%) beállítás:** Az 5. blokkban a `Szükséges PV-fedezet (%)` mező legyen **`100%`**. Ha pl. `40%` vagy `50%` van beírva, már részleges napsütésnél átvált klímára.
3. **Kézi felülbírálás a klímán:** Ha a fejléc alatt lila **Felülbírálás** jelvény látszik, valaki (vagy egy másik automatizáció) kézzel bekapcsolta a klímát. Kattints a *Felülbírálások törlése* gombra, és add hozzá a régi automatizációkat a 2. blokk *Átveendő régi automatizációk* listájához!
4. **Meleg puffer elsőbbsége kikapcsolva:** Ha az 5. blokkban nincs bepipálva a *Meleg puffer elsőbbsége az akkus klímafűtéssel szemben*, akkor `soc_start` feletti akkuval a vezérlő szándékosan átvált akkus klímára meleg puffer mellett is.
5. **Visszatérő cső `< return_min_temp` (kikapcsolt Pump Eco mellett):** Kikapcsolt Pump Eco esetén, amíg a szivattyú felfűti a hideg visszatérő csövet `30 °C`-ig, a fancoil még nem ad le hőt. Amint a visszatérő eléri a `30 °C`-ot (és lejár a klíma `ac_min_run_minutes` ideje), a klíma `0–30 mp` alatt kikapcsol.

### Miért írja az Élő állapot fül, hogy `Akku merítés: Töltésre vár (21% → 35%)`?
Ez a `v1.9.4`-ben bevezetett **valós idejű akku-lemerülés retesz** normál működése. Az akkumulátor töltöttsége elérte a beállított leállási küszöböt (`soc_stop`), ezért a rendszer lezárta a merítést — így +1% töltésnél sem rángatja újra az akkut. Amint a töltöttség eléri a `soc_start` küszöböt (`35%`), a retesz automatikusan felold, és a jelvény `KÉSZ` állapotba vált. *(Hideg puffer esetén ez a retesz természetesen nem akadályozza a klímák vész-/tartalék fűtését!)*

### Miért nem áll le a szivattyú Pump Eco módban?
Nézd meg az **Élő állapot → Pump Eco** kártyán az **Eco állapot** mezőt:
* **`overrun`:** A szobák már elérték a célhőfokot, de még fut az utókeringetés (`pump_eco_overrun_min`) vagy a minimum futásidő (`pump_eco_min_run_min`).
* **`preheat`:** A következő órafordulón fűtés vagy hőfokemelés következik, ezért már előforgat.
* **`active_demand`:** Legalább egy szoba még `cél + 0,1 °C` alatt van (vagy nincs külső szobahőmérője — szenzor nélkül biztonsági okból mindig igényt jelez).
* **`bypass_safety`:** Puffer túlmelegedés miatt kényszerített hőelvonás fut.
* **`depletion_latch` (`Lemerült (retesz)`, `v2.2.0`):** A szivattyú szándékosan áll, mert a hűlő puffer már nem tudta biztonsággal megemelni a visszatérő cső hőmérsékletét — begyújtáskor a puffer melegedésével a retesz automatikusan felold.

### Miért ugrott fel a klíma célhőfoka `26–28 °C`-ra, miközben az órarend `22 °C`?
A **Dinamikus klíma-kalibráció** (és/vagy a statikus `Eltolás`) dolgozik: a `Fűtőeszközök állapota` táblázat **Eltolás** oszlopában látod az aktuális értéket (pl. `+3°C (dyn +3)`). Ez szándékosan kompenzálja a klíma mennyezeti hőmérőjét, hogy a szobahőmérőnél legyen meg a `22 °C`. Ha túl gyorsan ugrál, emeld a 7. blokkban a `Kalibráció mintavételezési sűrűsége` mezőt **`10–15 percre`**, és a `Dinamikus eltolások nullázása` gombbal bármikor `0 °C`-ra állíthatod. *(A `v1.9.7`-től Boost alatt automatikusan szünetel.)*

### Miért nem csipognak (vagy miért nem kapcsolnak át azonnal) a klímák HA újraindításkor (`v2.2.2`)?
Ez a **Csendes újraindulás (Anti-Beep)** védelem normál működése: ha a klíma már a kívánt módban és célhőfokon áll (a saját `target_temp_step` lépcsőjéhez igazítva), a vezérlő csendben átveszi az állapotát parancsküldés nélkül. Újraindítás után 45 mp-ig akkor is várakozik, ha a külső hőmérő / `weather.*` / szobahőmérő / PV / akku szenzorok még `unavailable` állapotban vannak, hogy egy átmeneti szenzorhiány miatt ne kapcsolgassa feleslegesen a klímákat.

### Frissítés után nem látom az új funkciókat vagy régi verziószám látszik a fejlécben
A böngésző vagy a Home Assistant mobilalkalmazás a régi JavaScript fájlokat tartja a gyorsítótárban:
* Asztali böngészőben nyomj **`Ctrl + F5`**-öt (vagy `Ctrl + Shift + R`).
* Home Assistant Companion Appban: **Beállítások → Alkalmazás → Hibaelhárítás → Webes gyorsítótár ürítése**, majd indítsd újra az appot.

### Hogyan tudom menteni és visszaállítani a komplett órarendemet?
Az **Órarend (1–4 hét)** fül alján (vagy felső műveletsorán) kattints az **Órarend exportálása (JSON)** gombra — egyetlen fájlba menti mindkét szezont (Téli/Nyári), az összes 1–4 hetes táblázatot, egyedi sablont és különleges napot. Bármikor visszatölthető az **Importálás** gombbal.

---

*Készült a Hybrid Heating Controller `v2.5.2` kódbázisa alapján. Minden javaslat, hibajelentés és fejlesztési ötlet várható a GitHub tárolóban: `https://github.com/karolyia79/ha-hybrid-heating`.*
