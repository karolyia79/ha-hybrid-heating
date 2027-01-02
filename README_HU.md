# 🔥 Hibrid Fűtésvezérlő (Hybrid Heating Controller)

**Hangold össze a fás/vegyestüzelésű puffert, fancoilokat, radiátorokat, split klímákat, napelemet, akkumulátort, hőszivattyút, gázkazánt és kiegészítő fűtőket egyetlen 100%-ban lokális Home Assistant integrációban — élő grafikus SCADA felülettel és beépített Dashboard kártyákkal.**

<p align="center">
  <a href="https://github.com/karolyia79/ha-hybrid-heating/releases">
    <img src="https://img.shields.io/github/v/release/karolyia79/ha-hybrid-heating?style=for-the-badge&color=f97316" alt="GitHub Release" />
  </a>
  <a href="https://hacs.xyz/">
    <img src="https://img.shields.io/badge/HACS-Custom-41BDF5.svg?style=for-the-badge" alt="HACS Custom" />
  </a>
  <a href="https://github.com/karolyia79/ha-hybrid-heating/actions/workflows/validate.yaml">
    <img src="https://img.shields.io/github/actions/workflow/status/karolyia79/ha-hybrid-heating/validate.yaml?branch=main&label=Validate&style=for-the-badge" alt="Validate Workflow" />
  </a>
  <a href="LICENSE">
    <img src="https://img.shields.io/badge/License-PolyForm%20Noncommercial%201.0.0-eab308.svg?style=for-the-badge" alt="Licenc" />
  </a>
  <a href="https://github.com/karolyia79/ha-hybrid-heating/releases">
    <img src="https://img.shields.io/github/downloads/karolyia79/ha-hybrid-heating/total?style=for-the-badge&color=22c55e" alt="Letöltések" />
  </a>
</p>

<p align="center">
  <a href="https://my.home-assistant.io/redirect/hacs_repository/?owner=karolyia79&repository=ha-hybrid-heating&category=integration">
    <img src="https://my.home-assistant.io/badges/hacs_repository.svg" alt="Megnyitás a Home Assistant HACS áruházban" />
  </a>
</p>

<p align="center">
  🇬🇧 <a href="README.md"><b>English README</b></a> &nbsp;·&nbsp;
  📗 <a href="docs/DOCUMENTATION_HU.md"><b>Teljes Kézikönyv (HU)</b></a> &nbsp;·&nbsp;
  📘 <a href="docs/DOCUMENTATION_EN.md"><b>Full Manual (EN)</b></a> &nbsp;·&nbsp;
  📖 <a href="https://github.com/karolyia79/ha-hybrid-heating/wiki"><b>Wiki (HU / EN)</b></a> &nbsp;·&nbsp;
  📜 <a href="CHANGELOG.md"><b>Verziótörténet</b></a>
</p>

---

<p align="center">
  <img src="docs/images/scada_preview.gif" alt="Hibrid Fűtésvezérlő Élő Animált SCADA Előnézet" width="100%" />
</p>

> [!WARNING]
> **Aktív fejlesztés & gépészeti biztonság — Mindig Teszt üzemmódban (Dry-Run) kezdj!**
>
> Ez az integráció fizikai fűtési és hűtési berendezéseket vezérel (keringetőszivattyúk, zónaszelepek, fancoilok, split klímák, hőszivattyú, gázkazán, napkollektor, elektromos fűtők, vegyestüzelésű kazánhoz kapcsolt puffertartály). A szoftver **„ahogy van” (AS IS)** alapon, garancia és felelősségvállalás nélkül használható.
>
> * **Indulj biztonságosan a beépített Teszt üzemmóddal (Dry-Run):** Bekapcsolva a vezérlő minden döntést kiszámol és élőben kiír, de egyetlen fizikai relét, szelepet vagy klímát sem kapcsol át.
> * **Ne hagyd el a hardveres védelmeket:** Mindig gondoskodj független fizikai biztonsági elemekről (biztonsági szelep, termikus elfolyószelep, vész-csőtermosztát, fagyvédelem, szünetmentes szivattyú-táp).

---

## ✨ Főbb funkciók

Semmi sem kötelező — pontosan azokat a fűtési, hűtési és energetikai alrendszereket kapcsolod be, amelyek nálad ténylegesen megvannak.

| Terület | Mit kapsz a gyakorlatban? |
| :--- | :--- |
| 🎛️ **Élő grafikus SCADA főablak** | 100%-ban lokális, animált SVG folyamatábra kizárólag a saját hardvereidből felépítve: élő csőáramlások, rétegződő puffertartály, forgó szivattyú, töltődő/merülő akkumulátor-animáció, szelepállapotok, lebegő tooltipek és rátapintós beállító fiókok. |
| 🔥 **Moduláris többforrásos vezérlés** | Összehangolja a vegyestüzelésű puffert, fancoilokat, radiátorokat, padló-/mennyezetfűtést, split klímákat, levegő–víz hőszivattyút, gázkazánt, napkollektort, közvetlen elektromos fűtőket és okos/passzív gázkonvektorokat időjárásfüggő prioritásokkal. |
| ☀️ **Napelem (PV) & Akkumulátor elsőbbség** | Valós idejű napelem-többletből és házi akkumulátorból fűt vagy hűt a klímákkal, hőszivattyúval vagy elektromos fűtőkkel — fokozatos lépcsőzéssel, akku-lemerülés retesszel, kompresszorvédelemmel és hideg időjárási leolvasztás-védelemmel. |
| 💧 **Okos vizes körök & Szivattyú Eco** | Fűtési igény nélkül leállítja a szivattyút a puffer rétegződésének megőrzéséhez, 72 órás ablakban öntanulja a csőfelfutást, különválasztja az aktív fancoil-fűtést a passzív átfolyástól és a tehetetlenségi utóhőtől, és automatikusan zárja a kielégített kör- vagy fancoil-szelepeket. |
| 🌡️ **Helyiségek, hibrid fali termosztátok & órarendek** | Egy szobába fogja a különböző hőleadókat natív Home Assistant termosztáttal; egyetlen közös fali termosztát ping-pong nélkül követi az épp aktív hőforrást, emellett 1–4 hetes Téli/Nyári órarendet, 24 órás sablonokat és háttérben futó öntanuló rögzítőt kapsz. |
| ❄️ **Nyári hűtés & harmatpont-védelem** | Teljes nyári HVAC hűtés split klímákkal vagy levegő–víz hőszivattyúval, automatikus radiátorkör-leválasztással és belső páratartalom/harmatpont alapú párásodás elleni védelemmel. |
| 🧠 **Hőfizikai energiaspóroló motor** | Öntanuló szobai Optimal Start és Optimal Stop kigurulás, passzív napsütés-felismerés, opcionális PV- és időjárás-előrejelzés, fűtési görbe, jelenlét-alapú Eco visszavétel, valamint csendes, csipogásmentes újraindulás a futó Boost, a kézi felülírások és a puffer-trend megőrzésével. |
| 📊 **Helyi analitika & választható ML/AI előkészítés** | Saját Elemzés fül könnyű helyi SQLite adatbázissal (a HA Recorder terhelése nélkül), 24 órás áramforrás-idővonallal, egykattintásos ZIP mentéssel és entitás-átirányítással, valamint opcionális (alapból KI) különálló numerikus ML adatgyűjtővel és két-rétegű AI híddal. |
| 📱 **Beépített Dashboard kártyák (`Pro / Családi / Gyerek`)** | Vizuális szerkesztővel ellátott Lovelace kártya három móddal: teljes **Pro** vezérlő, fali tabletre tervezett érintős **Családi** körtermosztátok és PIN-kóddal védhető **Gyerek** szobakártya — azonnali szinkronnal. |
| 🧪 **Opcionális BÉTA DC-Inverter csomag** | Külön bekapcsolható (alapból KI) kísérleti motor, amely egyedi klíma-fogyasztásmérők nélkül is becsüli az inverteres modulációt és a megtakarítást, 6 külön kapcsolható modullal és saját monitorkártyával — részletek: [BÉTA Kézikönyv (HU)](docs/BETA_DC_INVERTER_HU.md). |

---

## 🖼️ Felület előnézet

| Élő SCADA & Energiaáramlás | Helyi SQLite Elemzés | Kereshető kategória-beállítások |
| :---: | :---: | :---: |
| ![Élő SCADA nézet](docs/images/scada.png) | ![Elemzés fül](docs/images/analytics.png) | ![Beállítások felület](docs/images/settings.png) |

---

## 📦 Telepítés

**Követelmény:** Home Assistant **`2024.12.0`** vagy újabb (`local_push` — 100%-ban helyi működés, felhő nélkül).

### 1. opció: HACS (Ajánlott)

1. Kattints a lap tetején lévő **Megnyitás HACS-ben** gombra — *vagy* nyisd meg a **HACS → (⋮) → Egyéni tárolók** menüt, add hozzá a `https://github.com/karolyia79/ha-hybrid-heating` címet **Integráció** kategóriával, majd töltsd le.
2. **Indítsd újra a Home Assistantot.**
3. Lépj a **Beállítások → Eszközök és szolgáltatások → Integráció hozzáadása → Hybrid Heating Controller** menübe, és válaszd ki a meglévő alrendszereidet.
4. Nyomj **Ctrl + F5**-öt a böngészőben (mobilappban gyorsítótár-ürítés), majd nyisd meg bal oldalon a **Hibrid Fűtés** panelt.

### 2. opció: Manuális telepítés

1. Töltsd le a legfrissebb kiadás ZIP csomagját a [Releases oldalról](https://github.com/karolyia79/ha-hybrid-heating/releases).
2. Másold be a `custom_components/hybrid_heating` mappát a Home Assistant `/config/custom_components/` könyvtárába.
3. **Indítsd újra a Home Assistantot**, add hozzá a **Hybrid Heating Controller** integrációt, majd frissítsd a böngészőt (**`Ctrl + F5`**).

### Gyors beüzemelési lépések

1. **Kapcsold be a Teszt üzemmódot (Dry-Run)** a **Hibrid Fűtés → Működés és entitások / Súgó** részen élesítés előtt.
2. **Állítsd be a hardvereidet** a **Beállítások** fülön (használhatod a 4 egykattintásos Rendszer-sablont is kiindulásként).
3. **Rendezd össze a helyiségeket és fűtőköröket** az **Eszközök & Szobák** fülön, majd ellenőrizd az élő **Konfiguráció-ellenőrző** sávot.
4. **Készítsd el az órarendet** (vagy futtasd pár napig passzívan az **Öntanuló** rögzítőt).
5. **Tiltsd le a régi ütköző automatizmusokat**, kapcsold ki a **Dry-Run** módot, és add hozzá a **Hybrid Heating Controller** kártyát a főoldaladhoz.

> 📗 Részletes bekötési példákat, Lovelace YAML mintákat, teljes entitás- és szolgáltatáslistát, valamint kész HA automatizációkat a **[Teljes Magyar Kézikönyvben](docs/DOCUMENTATION_HU.md)** és a **[Wikiben](https://github.com/karolyia79/ha-hybrid-heating/wiki)** találsz.

---

## 💬 Támogatás, visszajelzés és közösség

* 🐛 **Hibát találtál?** Nyiss strukturált hibajelentést a **[GitHub Issues](https://github.com/karolyia79/ha-hybrid-heating/issues/new?template=bug_report.md)** oldalon (add meg a verziót, aktív alrendszereket és a Döntési naplót).
* 💡 **Kérdésed, rendszerötleted vagy funkciókérésed van?** Írj a **[GitHub Discussions](https://github.com/karolyia79/ha-hybrid-heating/discussions)** fórumba!
* 📖 **Dokumentáció & GYIK:** Böngészd a **[Kétnyelvű Wikit](https://github.com/karolyia79/ha-hybrid-heating/wiki)**, a **[Teljes Kézikönyvet](docs/DOCUMENTATION_HU.md)** és a **[Verziótörténetet](CHANGELOG.md)**.
* ⭐ **Tetszik az integráció?** Dobj egy csillagot a repóra GitHubon — sokat segít, hogy más Home Assistant felhasználók is megtalálják!

---

## ⚖️ Licenc

Copyright © 2026 **Károlyi András** (`@karolyia79`).  
A projekt a **[PolyForm Noncommercial License 1.0.0](LICENSE)** (`PolyForm-Noncommercial-1.0.0`) licenc alatt áll.

* **Engedélyezett:** Szabadon használható, módosítható és megosztható kizárólag nem kereskedelmi, otthoni / hobbi célokra.
* **Tiltott:** Bármiféle kereskedelmi felhasználás, továbbértékesítés, fizetős okosotthon-telepítésbe való beépítés vagy üzleti szolgáltatásként nyújtás szigorúan tilos.
