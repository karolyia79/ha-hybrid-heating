# Hybrid Heating Controller (Home Assistant / HACS)

**Moduláris hibrid fűtés- és hűtésvezérlő Home Assistant integráció beépített vezérlőpanellel és Dashboard kártyával.**  
**Modular hybrid heating & cooling Home Assistant integration with a built-in control panel and Lovelace Dashboard card.**

👉 **[🇭🇺 Magyar leírás](#magyar-leírás)** &nbsp;|&nbsp; **[🇬🇧 English Overview](#english-documentation)** &nbsp;|&nbsp; **[⚖️ Licenc / License](#licenc--license)**

📘 **Teljes kézikönyv / Complete User Manual:** **[🇭🇺 Magyar kézikönyv (`docs/DOCUMENTATION_HU.md`)](docs/DOCUMENTATION_HU.md)** &nbsp;|&nbsp; **[🇬🇧 English Manual (`docs/DOCUMENTATION_EN.md`)](docs/DOCUMENTATION_EN.md)**

---

> [!WARNING]
> **FEJLESZTÉS ALATT! / UNDER ACTIVE DEVELOPMENT!**
>
> **HU:** Ez az integráció aktív fejlesztés és tesztelés alatt áll — **használata kizárólag saját felelősségre történhet!** A szoftver fizikai fűtési és hűtési eszközöket (fűtőköri szivattyú, szelepek, fancoilok, split klímák, hőszivattyú, gázkazán, napkollektor, vegyestüzelésű kazánhoz kapcsolt puffertartály) vezérel. Semmilyen garanciát nem vállalok a működésére vagy az esetleges anyagi, gépészeti, fagyási, kondenzációs vagy túlmelegedési károkra. Mindig gondoskodj független hardveres biztonsági védelmekről!
>
> **EN:** This integration is under active development and testing — **use strictly at your own risk!** It controls physical heating and cooling equipment (circulation pumps, circuit valves, fancoils, split ACs, heat pumps, gas boilers, solar thermal pumps, solid-fuel buffer tanks). Provided "AS IS" without warranty or liability of any kind. Always rely on independent hardware safety protections.

---

<a id="magyar-leírás"></a>
## 🇭🇺 Magyar leírás

### Mit tud az integráció?

A **Hybrid Heating Controller** egyetlen helyi (felhőmentes) rendszerben hangolja össze az otthoni fűtési és nyári hűtési forrásokat. **Semmi sem kötelező** — pontosan azokat az alrendszereket kapcsolod be, amelyek nálad ténylegesen megvannak.

#### 🚀 Kiemelt újdonságok (`v2.0` – `v2.5.2`: Grafikus SCADA, 3-állapotú Tehetetlenség/Szelepek & Külön ML-DB)

* **Tisztán grafikus, dinamikus SCADA főablak:** Az **Élő állapot** fül önálló, 100%-ban lokális SVG folyamatábrát rajzol ki **kizárólag a nálad létező hardverekből és hidraulikai bekötésekből** (rétegződő puffer belső hőcserélővel, forgó szivattyú-járókerék, szegmentált LFP akku, animált csőáramlások, napkollektor, A2W, gázkazán, valamint fancoil / radiátor / padlófűtés szobai ikonok). A nem kardinális műszaki részletek lebegő **egér-ráhúzásos tooltipeken** jelennek meg, bármelyik eszközre kattintva pedig becsúszik a saját **rátapintós beállító fiókja**.
* **Újratervezett, kereshető Beállítások felület:** Bal oldali kategória-menü, **azonnali élő kereső** mind a 153 paraméterre, **„Csak a módosítottak”** szűrő, Alap / Mérnöki szétválasztás (egyetlen paraméter sem tűnt el!), **4 egykattintásos Rendszer-sablon** (gyors indítóprofil), élő PV/akku/fűtési görbe előnézet és kattintható **„Javítás →”** gombok az ellenőrzőlistában.
* **Tiszta hőfizikai energiaspóroló motor (pénzügyi és tarifaoptimalizálás nélkül):** Öntanuló szobai **Optimal Start** és **Optimal Stop** kigurulás, **passzív napsütés-felismerés**, opcionális **PV- és időjárás-előrejelzés** alapú napsütés-kivárás és fagy előtti hőtárolás, **időjárás-követő fűtési görbe** (A2W / gáz), **szobai jelenlét-alapú Eco visszavétel**, **24 órás grafikus üzemmód-idővonal** és **6 natív Home Assistant szolgáltatás** (`services.yaml`).
* **Mobilos és többnyelvű csiszolások:** Automatikus **`☰` hamburger menü gomb** a Home Assistant Companion Appban és elrejtett asztali oldalsávnál, valamint felhasználói profilhoz kötött, valós idejű **`Hibrid Fűtés` ↔ `Hybrid Heating`** oldalsáv-cím szinkron.
* **Hidegindítási cső-előmelegítés, előremenő/köri szenzorok, egyedi szelep-időzítések, vegyes kör leválasztás és többpumpás/forráshiba-védelem (`v2.0.2`):** Állítható hidegindítási puffer-ráhagyás (`+3,0 °C`) holtjárat nélküli klíma → puffer átadással, központi és körönkénti előremenő + visszatérő hőmérők (valódi $\Delta T$ és körszintű harmatpont-védelem), egyedi hőleadó leválasztó szelep/TRV vegyes körökhöz valódi 100%-os `climate.*` TRV-nyitással, **szelepenként egyedileg állítható nyitási idő** (`0–300 mp`, alap `10 mp`) pontos `call_later` ébresztéssel, opcionális Bypass kör, körönkénti szivattyú mód (`control_type = pump`), valamint egységes Proof-of-Heat forráshiba-figyelő, bivalens hiszterézis (`+1,5 °C`) és minimális forrástartási idő.
* **Kétirányú puffer élhetőségi kapu és lemerülési retesz (`v2.2.0`):** Hűlő puffernél (`buffer_trend == cooling` vagy `≤ -0,5 °C/h`) tiltja a `buffer_min_temp` alatti felesleges keringetést és előre ellenőrzi, hogy a tartály képes-e végigvinni a csőfelfutást. Ha nem (vagy 3 percig elakad a visszatérő emelkedése), lezárja a **lemerülési reteszt** (`depletion_latch`), leállítja a szivattyút és tisztán átadja a fűtést a tartaléknak; begyújtáskor a passzívan tanult belső hőcserélő-esés (`ΔT_HX`) és a puffer melegedési üteme alapján automatikusan old.
* **72 órás folyamatos, $\Delta T$-normalizált adaptív tanulás és `kWh / °C` megtakarítás (`v2.1.0`–`v2.2.0`):** A Pump Eco csőállandója (`k`) és a szobai fűtési/hűlési modellek 72 órás gördülő ablakban, külső/víz $\Delta T$-re normalizálva, súlyozott mediánnal és önjavító hibavisszacsatolással frissülnek. Beállítható puffertérfogattal (`buffer_volume_liters`) és üresjárati veszteséggel (`pump_eco_idle_loss_kw`) élőben számolja a megspórolt `kWh`-t és puffer `°C`-ot.
* **Másodlagos („potyautas”) zónák, szobánkénti fagyvédelem és 90 mp-es szenzor-türelem (`v2.0.5`–`v2.1.0`):** Hőleadónként tiltható a szivattyúindítás (`can_trigger_pump`, pl. műhely/garázs), szobánként állítható a fagyvédelem (`frost_enabled` / `frost_temp`), SCADA passzív radiátor-figyelés, egységes `0,1 °C` kijelzés és 90 mp-es indulási szenzor-türelem.
* **3-állapotú fancoil/tehetetlenség & szelepzárás kezelés + teljes újraindítási perzisztencia (`v2.5.2`):** Külön választja az aktív ventilátoros fűtést a passzív átfolyástól, a 15 perces leállás utáni utóhőtől (tanult `overshoot_c`) és a zárt kör-/fancoil-szelepektől (közös körön lévő több fancoil egyedi elzárószelepével is), továbbá HA újraindításkor megőrzi a puffer delta irányát, a futó Boostot és a kézi termosztát-felülírásokat (`clear_overrides_on_restart = false`).
* **Különálló ML adatbázis (`hybrid_heating_ml.db` v2), zárt AI–ML protokoll & puffer/HX finomítások (`v2.5.1`):** Alapból `OFF` (kikapcsolt) 5/10 perces numerikus gyűjtő és két-rétegű (`local_http` HH-VEC + `gemini_api` HH-CTX) szimmetrikus `op_code` (`0–5`) AI–ML híd 4 állapotú kapcsolatfigyeléssel, fejléci **`🤖 AI`** ablakkal (`ML-DB` / `AI-LINK` badge-ek, *Jóváhagyandó / Jóváhagyott* fülek), plusz stagnáló pufferes előkeringetés-szűrés és priming/letapadásgátló-mentesített `hx_drop` trend ok-jelölőkkel.
* **Opcionális BÉTA DC-inverter motor & optimalizáló csomag (`v2.5.0`–`v2.5.1`, alapból KI):** Teljesen leválasztva az alap `ac_unit_watts` konfigról (`ecosystem_signature` védelemmel), eseményalapú SQLite v2 tárolással (`24/72/168 óra`), 6 külön kapcsolható optimalizáló modullal, `kWh` Elemzés grafikonnal és kontrasztos **`custom:hybrid-heating-beta-card`** Dashboard kártyával — részletes leírás: **[`docs/BETA_DC_INVERTER_HU.md`](docs/BETA_DC_INVERTER_HU.md)**.
* **Élő akkumulátor töltés/merítés kijelzés, telefon-stílusú töltés-animáció & kompakt SCADA (`v2.4.4`–`v2.4.5`):** Opcionális előjeles akku teljesítményszenzor (`battery_power_sensor` + előjel-inverzió Deye/egyéb inverterekhez) vagy automatikus `PV − Ház` többlet-becslés; zöld pulzáló akku-szegmensek, élő `⚡ +W` / `−W` kijelzés a SCADA-n és a Lovelace kártyán (retesz alatti visszatöltésnél is), „PV ingyenfűtés + akku töltés” fejléc, valamint kompakt SCADA magasság 6+ szobához.
* **Kártya 0 mp szinkron, atombiztos mentés, SCOP 1 fagyvédelmi fokozat, Tuya `heat_cool` és passzív radiátor (`v2.4.1`–`v2.4.3`):** Valós idejű `hass.states` kártya-szinkron (0 mp késés) + `2,5 mp`-es utó-frissítés, végleges SCADA fiók & reload konfig-mentés javítás, eszközönkénti SCOP 1 fagyvédelmi szerep (**Teljes / 1-es fokozat / Kizárva**), **Elektromos hősugárzó (`radiant_heater`)** ikon, mindig látható **Passzív (entitás nélküli) fűtők** kártya *Fő szivattyúval együtt (nincs szelep)* móddal, és forró előremenős cső-előmelegítés.
* **Közvetlen elektromos (SCOP 1) & Gázkonvektoros fűtés (`v2.4.0`):** Elektromos konvektor, hőlégbefúvó, infrapanel és fűtőfilm (termosztátos `climate.*` és on-off `switch.*`, eszközönkénti W és több fokozat pl. `500/1000/1500 W`, PV-többlet fokozatválasztás, akku-védelem) + okos és passzív (buta) gázkonvektorok (jelzőszenzor nélkül is felvehető, de kimarad a matekból, figyelmeztet a konfig-ellenőrző, a SCADA-n szaggatott `⚠` színnel jelez és rákattintva hibaüzenetet + javító gombot ad) + SCOP 1 „Csak fagyvédelem” mód, Lovelace kártya & SCADA kézi BE/KI + fokozatváltó gombok + 2 al-füles **Fő órarend / Eszközönkénti órarendek** rendszer nem egymás utáni órakijelöléssel + SCADA akku powerline/lakat javítás.
* **9. Elemzés fül, helyi SQLite adatbázis és egységes ZIP mentés (`v2.3.0`):** Saját, HA Recorder-mentes `WAL` módú SQLite elemző adatbázis, `24ó / 7n / 30n / Szezon` interaktív SVG grafikonok kapcsolható sorokkal, dedikált **Adatbázis karbantartás** menü (`Purge`, `VACUUM`, `integrity_check`, `Reset`, `analytics_retention_days`), valamint egyetlen `.zip` csomagban menthető és opcionálisan visszaállítható `config.json` + `analytics.db`.
* **Valós áramforrás szerinti 24 órás idővonal és döntésnapló (`v2.2.3`):** Klíma- vagy A2W-üzemnél 4 külön színnel és felirattal választja szét a **100% PV (ingyenes)**, a **részleges PV (PV + Akku/Hálózat)**, a **tiszta akkumulátoros** és a **hálózati (Grid)** üzemet, 60 mp-es felhőszűrt naplózással és pontosabb PV/akku kWh-elszámolással.
* **Csendes újraindulás — klíma-csipogás elleni védelem (`v2.2.2`):** Idempotens klíma-szinkron (`target_temp_step` lépcsőhöz igazítva), 45 mp-es indulási szenzor-kivárás (automatikus HA `weather.*` kezeléssel) és csendes ventilátor-szinkron — a már jó módban és hőfokon álló klímák HA újraindításkor egyetlen felesleges parancsot (csipogást) sem kapnak.
* **Teljes konfiguráció mentése és szelektív visszaállítása (`v1.9.9+`):** Egyetlen hordozható JSON mentés mind a 153 paraméterrel, entitással, órarenddel és tanult állandóval, 7 checkboxos szelektív visszaállítással és intelligens **entitás-átirányítással** új HA szerverhez.

#### 1. Moduláris alrendszerek és hőforrás-prioritás
* **Támogatott alrendszerek:** Vegyestüzelésű kazán + Puffertartály, Fancoilok és elektromosan vezérelt fűtési körök (radiátor / padlófűtés / szelepek), Split klímák, Napelem (PV) termelés és akkumulátor (SOC), Napkollektor (Solar Thermal), Levegő-víz (A2W) hőszivattyú, valamint Gázkazán.
* **Független hidraulikus csatolás forrásonként:** A napkollektor, a hőszivattyú és a gázkazán külön-külön beállítható úgy, hogy a **közös fő pufferre**, **saját külön tartályra** (önálló hőmérővel), vagy **közvetlenül a fűtési körökre** dolgozzon.
* **Időjárásfüggő prioritási sorrend:** Külön hőforrás-sorrend állítható be **enyhe időre** (bivalens küszöb felett) és **hideg időre** (bivalens küszöb alatt).
* **Napelem (PV) és akkumulátor elsőbbség:** Valós idejű PV-többlet számítás (fokozatos klíma-bekapcsolással, indulási/leállási késleltetéssel és kompresszor-védelemmel), akku-SOC alapú fűtés/hűtés, opcionális fancoil-szüneteltetés PV/akku többlet esetén, valamint extrém hidegben PV-leolvasztás védelem.

#### 2. Helyiségek, hibrid fali termosztátok és virtuális klímák
* **Helyiségalapú csoportosítás:** Egy szobán belül több hőleadó (pl. fancoil + split klíma) is kezelhető közösen, és minden helyiség kap egy natív Home Assistant `climate` entitást (`heat` / `cool` / `off`).
* **Aktív forrást követő (Hibrid) fali termosztát:** Egyetlen fizikai Zigbee/Wi-Fi/ESPHome fali termosztát automatikusan azt az eszközt tükrözi, amelyik éppen fűti vagy hűti a szobát — **ping-pong és hamis felülbírálás nélkül**. Kézi eltekeréskor szobaszintű felülbírálást indít, amely forrásváltáskor (pl. klíma → puffer) is zökkenőmentesen viszi tovább a kért hőfokot. Igény esetén *Eszközönkénti tükörmód* és *Csak kijelző (Gyerekzár)* mód is választható.
* **Dinamikus klímakalibráció és aszimmetrikus hiszterézis:** A split klímák magasra szerelt belső szenzorának eltérését statikus eltolással és opcionális **dinamikus önkalibrációval** (választható mentési mód és 1–60 perces mintavételezés) kompenzálja. A vizes hőleadókhoz (fancoil/körök) opcionális be-/kikapcsolási hiszterézis (`ΔT`) állítható.

#### 3. Önálló órarendek, sablonok és öntanuló rögzítő
* **1–4 hetes ismétlési ciklus eszközönként:** Külön **Téli** és **Nyári** profil, hét minden napjára és minden órájára külön KI/BE + célhőmérséklet, különleges napok (ünnepnapok, szabadság) és egyedi 24 órás sablonok (pl. *Home Office*, *Vendégek*).
* **Öntanuló órarend-rögzítő:** Háttérben figyeli a valós szokásokat (1 naptól 4 hétig vagy 24 órás sablonként), és egy kattintással alkalmazható javaslatot készít.
* **JSON mentés és visszaállítás:** Egyetlen fájlba exportálható és bármikor visszatölthető a teljes órarend-, sablon- és szobakonfiguráció.

#### 4. Teljes nyári hűtés és harmatpont-védelem
* **Automatikus radiátorkör-leválasztás:** A hűtésre nem engedélyezett vizes köröket (pl. radiátorok) a rendszer nyári hűtés módban automatikusan lezárja.
* **Központi harmatpont-védelem:** Belső hőmérséklet és páratartalom alapján számolja a harmatpontot, és biztonsági `ΔT` margóval védi a vizes csöveket/fancoilokat a páralecsapódástól (a cseppvíz-elvezetéses split klímákat nem korlátozza).

#### 5. Beépített vezérlőpanel és Lovelace Dashboard kártya
* **Oldalsávos vezérlőpanel (*Hibrid Fűtés*):** **Egyszerű / Haladó nézet** kapcsoló, összecsukható beállításkártyák, **Élő Konfiguráció-ellenőrző** (kiszűri a duplikált eszközöket, ütköző termosztátokat, hiányzó szenzorokat és dupla hiszterézist), valamint Recorder-kímélő 50 soros döntési napló.
* **Beépített Dashboard kártya (`custom:hybrid-heating-card`) 3 megjelenítési móddal (`Pro / Családi / Gyerek`):**
  * **Pro mód:** Teljes vezérlés átrendezhető blokksorrenddel (`section_order`), élő üzemmód-jelzéssel, **Aktív fűtési órarend és Téli/Nyári profilválasztóval**, opcionális **Pump Eco** vezérlő- és monitorblokkal, adaptív telemetriával, globális és szobai Boosttal, valamint csúszkás / gyors `−` `+` szobavezérléssel.
  * **Családi mód (`family`):** Központi fali tabletekre optimalizált, sallangmentes felület — szobánként **beépített, közvetlenül ujjal tekerhető 270°-os kerek touch-termosztáttal**, közérthető állapotjelzéssel és szobai Boosttal.
  * **Gyerek mód (`kids`):** Gyerekszobai tabletre tervezett nagy, színes, emojival ellátott csúszkás kártya szobaszűrővel (`room_ids`), **központi szülői engedélyező zárral** (natív `switch` entitással), **beállítható 4–8 számjegyű PIN-kódos ideiglenes feloldással** és biztonságos hőmérsékleti korláttal.
* **Energiatakarékos szivattyú mód (Pump Eco Gate):** Igényvezérelt pufferszivattyú-leállítás utókeringetéssel és rángatásgátlóval (`min_run` / `min_off`), valamint előretekintő **öntanuló vagy manuális (`1–60 perc`) előforgatással**, amely megőrzi a puffer rétegződését és méri a megtakarított szivattyú-futásidőt.

#### 6. Biztonság, kényelem és hibabiztos üzem
* **Védelmek:** Puffer minimum hiszterézissel (`+1,5 °C`), puffer túlmelegedés elleni vész-hőleadás (`80 °C`), okos begyújtás-emlékeztető (éjszakai csendes sávval és napkollektor-némítással), heti szivattyú-megjáratás (*anti-seize*), `16 °C` fagyvédelem, ablaknyitás/-csukás késleltetés, éjszakai halk ventilátor-mód, automatikus távollét (*Auto-Away*).
* **Biztonságos bevezetés:** **Teszt üzemmód (Dry-Run)** éles parancsküldés nélkül, régi HA automatizmusok automatikus szüneteltetése/visszaállítása, valamint indulási pillanatkép (*snapshot*) visszaállítás szüneteltetéskor.

---

### Telepítés (HACS)

1. Nyisd meg a **HACS → (⋮) → Egyéni tárolók** menüt, add hozzá a `https://github.com/karolyia79/ha-hybrid-heating` repót **Integráció** kategóriával, majd töltsd le.
2. Indítsd újra a Home Assistantot.
3. Lépj a **Beállítások → Eszközök és szolgáltatások → Integráció hozzáadása → Hybrid Heating Controller** menübe, és pipáld ki a meglévő alrendszereidet.
4. Nyomj **Ctrl + F5**-öt a böngészőben (mobilappban előtér-gyorsítótár törlése), majd nyisd meg bal oldalon a **Hibrid Fűtés** panelt.

---

### Hogyan érdemes beállítani? (Ajánlott lépések)

1. **Kezdd Teszt üzemmódban (Dry-Run):** A **Hibrid Fűtés → Súgó** fülön kapcsold be a *Teszt üzemmódot*. Így a vezérlő még nem kapcsol fizikai reléket és klímákat, de az *Élő állapot* fülön tételesen kiírja, mit tenne minden ciklusban.
2. **Kapcsold be csak a valódi alrendszereket:** A **Beállítások → 1. Aktív alrendszerek** blokkban csak azt pipáld be, ami ténylegesen működik a házban, majd a **2. Entitások** blokkban rendeld hozzá a hőmérőket és eszközöket.
3. **Állítsd össze a helyiségeket:** A **Helyiségek és körök** fülön csoportosítsd szobánként a hőleadókat. Ha egy szobában fancoil és klíma is van, és közös fali termosztátot használsz, válaszd a **★ Aktív forrást követő (Hibrid)** módot.
4. **Ellenőrizd a Konfiguráció-ellenőrzőt:** A *Beállítások* és *Helyiségek* fül tetején lévő ellenőrző sáv azonnal szól, ha hiányzik egy szobahőmérő, duplikált egy tükörtermosztát, vagy egy `generic_thermostat` dupla hiszterézist okozna.
5. **Tiltsd le a régi ütköző szabályokat:** Mielőtt élesíted, kapcsold ki (vagy vedd fel a *Régi automatizmusok* listába) azokat a korábbi HA automatizmusokat, `generic_thermostat` segédeket és Node-RED flow-kat, amelyek ugyanazt a szivattyút, szelepet vagy klímát vezérelnék.
6. **Készíts órarendet és élesíts:** Állítsd be a heti órarendet (vagy futtasd pár napig az *Öntanuló rögzítőt*), kapcsold ki a **Dry-Run** módot, és add hozzá a **Hybrid Heating Controller** kártyát a főoldaladhoz.

---

### Beállítási példák

#### 1. példa: Vegyestüzelésű kazán + Puffertartály + Fancoilok + Split klímák + Napelem & Akku
*Tipikus hibrid családi ház: alapvetően fa/puffer fűt, de napsütésben vagy begyújtás előtt/után a napelemről és akkuról hajtott split klímák segítenek be.*

* **Aktív alrendszerek:** `Puffertartály`, `Fancoilok / vizes körök`, `Split klímák`, `Napelem (PV)`, `Akkumulátor (SOC)`.
* **Vizes kör paraméterek:**
  * Puffer minimum: **`40 °C`** (a szivattyú `+1,5 °C` hiszterézissel **`41,5 °C`**-nál indul, `40 °C` alatt leáll).
  * Visszatérő minimum (hidegfújás-védelem): **`30 °C`** (a fancoil csak meleg vízzel indul el, ekkor állnak le a klímák).
  * Puffer vész-hőleadás: **`80 °C`**, *Szivattyú automatikus leállítása*: **BE**.
* **Napelem és akku:**
  * PV fedezet küszöb: **`100%`**, klíma egységfogyasztás: **`800–1000 W`**.
  * Akku fűtés indítás / leállítás: **`60% / 30%`**.
  * *Napelem/akku szünetelteti a fancoilokat*: **BE** (opcionálisan hideg-küszöbbel, pl. **`0 °C`** alatt a fa/puffer élvezzen elsőbbséget).
* **Prioritás:** Hideg és enyhe időben is `Puffer → Klíma` (vagy enyhe időben `Klíma → Puffer`, ha ősszel/tavasszal inkább klímával fűtesz).
* **Helyiségek és klímakalibráció:** Egy szobában a fancoil + klíma közös helyiségbe kerül, a fali Zigbee termosztát **Hibrid (`follow_active`)** módban követi az épp aktív forrást; a klímánál bekapcsolható a **Dinamikus klímakalibráció** (*Mentés tartósan* vagy *Újrakalibrálás induláskor*, `10–15 perc` mintavételezéssel).

#### 2. példa: Levegő-víz (A2W) hőszivattyú + Fancoil és radiátor körök + Napelem (fűtés + nyári hűtés)
*Egész éves hőszivattyús üzem, ahol nyáron a fancoilok hűtenek, a radiátoros helyiségek pedig automatikusan leválasztódnak.*

* **Aktív alrendszerek:** `Fancoilok / vizes körök`, `Levegő-víz hőszivattyú`, `Napelem (PV)` (opcionálisan `Puffertartály`).
* **Hőszivattyú csatolás:** `Közvetlen` (puffer nélkül) vagy `Közös fő puffer` / `Saját tartály` + **PV többlet puffertöltés** (pl. `+5 °C` napközbeni előtárolás).
* **Fűtési körök (Helyiségek és körök fül):**
  * *Fancoil kör:* **Nyári hűtés engedélyezése = BE**.
  * *Radiátor kör:* **Nyári hűtés engedélyezése = KI** → hűtés üzemmódban a szelep/relé automatikusan zár.
* **Nyári hűtés és harmatpont:** Add meg a szobai páratartalom szenzort, állíts **`2,0–3,0 °C`** harmatpont `ΔT` biztonsági margót és **`16–18 °C`** minimum előremenő vízhőmérsékletet. Nyári Boost esetén a célhőfok alapból **`−1,0 °C`**-kal csökken.

#### 3. példa: Gázkazán + Split klímák (bivalens rendszer)
*Enyhe időben a magas COP-jú klímák fűtenek olcsóbban, fagyban pedig automatikusan átveszi a gázkazán.*

* **Aktív alrendszerek:** `Gázkazán`, `Split klímák` (ha van keverőszelep vagy zónaszelep: `Fancoilok / vizes körök`).
* **Bivalens küszöb:** **`2–4 °C`** külső hőmérséklet.
* **Prioritás:** Enyhe időben `Klíma → Gázkazán`, hideg időben `Gázkazán → Klíma`.
* **Gázkazán csatolás:** `Közvetlen` (OpenTherm/okos `climate` vagy egyszerű relé + előremenő hőmérő).

#### 4. példa: Dashboard kártya hozzáadása (`custom:hybrid-heating-card`)
A kártya a **Szerkesztés → Kártya hozzáadása → Hybrid Heating Controller** menüből vizuális szerkesztővel is felvehető, vagy YAML-ben testreszabható:

```yaml
# Teljes vezérlőkártya (főoldalra)
type: custom:hybrid-heating-card
title: Hibrid Fűtés
compact: false
show_controls: true
show_schedule_selector: true
show_telemetry: true
show_rooms: true
show_sliders: true
show_standalone: true
show_panel_link: true
```

```yaml
# Családi fali tablet kártya (beépített kerek érintős termosztátokkal)
type: custom:hybrid-heating-card
card_mode: family
title: Otthon hőmérséklete
show_header: true
show_controls: true
```

```yaml
# Gyerekszobai tablet kártya (szobaszűréssel, szülői zárral és PIN-nel)
type: custom:hybrid-heating-card
card_mode: kids
room_ids:
  - gyerekszoba
```

```yaml
# Külön szivattyú Eco vezérlő- és monitorozó kártya
type: custom:hybrid-heating-card
card_mode: pro
show_header: false
show_eco_badge: false
show_controls: false
show_eco_pump: true
show_schedule_selector: false
show_telemetry: false
show_rooms: false
show_standalone: false
show_panel_link: false
```

---

### Létrehozott Home Assistant entitások

| Típus | Entitás / Szerep | Mire használható? |
| :--- | :--- | :--- |
| `climate` | Helyiségenkénti virtuális termosztát | Natív körtermosztát kártyák, hangvezérlés, 120 perces szobai felülbírálás |
| `select` | Fűtési vezérlési mód (`automatic` / `comfort` / `cooling` / `paused`) | Gyors üzemmódváltás automatizmusból vagy dashboardról |
| `select` | Szezonális órarend (`winter` / `summer`) | Téli és nyári profil váltása |
| `select` | Aktív fűtési órarend (Normál órarend vagy egyedi 24 órás sablon) | Pl. *Home Office* vagy *Vendégek* sablon aktiválása |
| `switch` | Automatika, Automatikus távollét, Szivattyú Eco & Gyerek kártya engedély | Főkapcsoló, Auto-Away, Pump Eco és szülői zár automatizmusokhoz |
| `sensor` | Aktív üzemmód, rendszer-összefoglaló, PV/akku üzemidő és energia, PV fedezet, puffer ΔT, PV klíma fokozat | Energia-követés, értesítések, statisztikák |
| `binary_sensor` | Távollét aktív, Fagyvédelem aktív, Puffer túlmelegedés | Riasztások és állapotjelzők |

---

<a id="english-documentation"></a>
## 🇬🇧 English Documentation

### What It Can Do

**Hybrid Heating Controller** orchestrates your home's heating and summer cooling sources locally (100% cloud-free) inside Home Assistant. **Nothing is mandatory** — enable only the subsystems installed in your home.

#### 🚀 Highlights (`v2.0` – `v2.5.2`: Graphical SCADA, 3-State Inertia/Valves & Standalone ML-DB)

* **Dynamic Graphical SCADA Main View:** The **Live Status** tab renders a 100% local animated SVG schematic **tailored strictly to your real hardware and hydraulic couplings** (stratified buffer tank with internal coil, spinning pump impeller, segmented LFP battery, animated pipe flows, solar thermal, A2W, gas boiler, and fancoil / radiator / underfloor room icons). Non-critical technical details appear cleanly in **floating hover tooltips**, and clicking any hardware node opens its **tap-to-configure slide-over drawer**.
* **Redesigned Searchable Settings UI:** Left category sidebar, **instant live search** across all 153 parameters, **Modified Only** filter, Core vs. collapsible Engineering split (zero parameters removed!), **4 one-click Quick-Start System Presets**, live PV/battery/heating-curve previews, and clickable **Fix →** buttons in the Health Check banner.
* **Pure Thermal-Physics Energy-Saving Engine (Zero Tariffs / Pricing):** Self-learning per-room **Optimal Start** & **Optimal Stop** coast-down, **passive solar gain guard**, optional **PV & weather forecast** solar wait and pre-cold thermal storage, **Weather Compensation heating curve** (A2W / gas), **room-level presence Eco setback**, **24-hour graphical mode timeline**, and **6 native Home Assistant services** (`services.yaml`).
* **Mobile & Multilanguage Polish:** Automatic **`☰` hamburger menu button** in the Home Assistant Companion App and when the desktop sidebar is hidden, plus live per-user **`Hybrid Heating` ↔ `Hibrid Fűtés`** sidebar title language sync.
* **Cold-Start Pipe Priming, Flow/Circuit Sensors, Per-Valve Open Delays, Mixed-Circuit Isolation & Multi-Pump / Source Watchdog (`v2.0.2`):** Configurable cold-start buffer headroom (`+3.0 °C`) for zero-dead-time AC → buffer handover, central & per-circuit flow + return thermometers (real loop $\Delta T$ and per-circuit dew-point protection), per-emitter isolation valve/TRV for mixed circuits with true 100% `climate.*` TRV opening, **per-valve individual opening delays** (`0–300 s`, default `10 s`) with exact `call_later` wake-up, optional Bypass relief loop, per-circuit pump mode (`control_type = pump`), plus Proof-of-Heat fault watchdog, bivalent hysteresis (`+1.5 °C`), and minimum source dwell time.
* **Two-Way Buffer Viability Gate & Depletion Latch (`v2.2.0`):** On a cooling buffer (`buffer_trend == cooling` or `≤ -0.5 °C/h`), blocks wasteful circulation below `buffer_min_temp` and verifies whether enough buffer headroom remains to complete pipe priming. If not (or if return temperature stalls for 3 min), engages the **depletion latch** (`depletion_latch`), stops the pump, and hands off cleanly to backup heating; automatically unlatches during boiler firing using passively learned internal heat-exchanger drop (`ΔT_HX`) and buffer rise rate.
* **72h Continuous $\Delta T$-Normalized Adaptive Learning & `kWh / °C` Savings (`v2.1.0`–`v2.2.0`):** Pump Eco pipe constant (`k`) and per-room heating/cooling models adapt continuously over a 72-hour rolling window with outdoor/water $\Delta T$ normalization, recency-weighted medians, and self-correcting prediction feedback. Configurable buffer volume (`buffer_volume_liters`) and idle loss (`pump_eco_idle_loss_kw`) compute live saved `kWh` and equivalent buffer `°C`.
* **Secondary (“Passive Rider”) Zones, Per-Room Frost Protection & 90s Sensor Grace (`v2.0.5`–`v2.1.0`):** Per-emitter `can_trigger_pump` toggle (e.g., workshop/garage), per-room `frost_enabled` / `frost_temp`, SCADA passive radiator detection, unified `0.1 °C` rounding, and 90-second startup sensor fault grace.
* **3-State Fancoil/Thermal Inertia & Valve-Closure Handling + Full Restart Persistence (`v2.5.2`):** Separates active fan heating from passive hot-water flow, 15-min post-stop thermal inertia (learned `overshoot_c`), and closed circuit or per-fancoil isolation valves (including shared circuits with multiple fancoils), while persisting buffer delta trend, active Boost, and manual overrides across HA restarts (`clear_overrides_on_restart = false`).
* **Standalone ML Database (`hybrid_heating_ml.db` v2), Closed AI–ML Protocol & Buffer/HX Hygiene (`v2.5.1`):** Default-`OFF` 5/10-min numerical collector and dual-layer (`local_http` HH-VEC + `gemini_api` HH-CTX) symmetric `op_code` (`0–5`) AI–ML bridge with 4-state link monitoring, topbar **`🤖 AI`** modal (`ML-DB` / `AI-LINK` badges + *Pending / Approved* tabs), plus stagnant-buffer pre-circulation filtering and priming/anti-seize-separated `hx_drop` trend cause markers.
* **Optional BETA DC-Inverter Engine & Optimization Suite (`v2.5.0`–`v2.5.1`, OFF by default):** Fully decoupled from base `ac_unit_watts` (with `ecosystem_signature` guard), event-driven SQLite v2 storage (`24/72/168h`), 6 toggleable optimization modules, `kWh` Analytics chart, and theme-contrast **`custom:hybrid-heating-beta-card`** Dashboard card — full guide: **[`docs/BETA_DC_INVERTER_EN.md`](docs/BETA_DC_INVERTER_EN.md)**.
* **Live Battery Charging/Discharging Display, Smartphone Charging Animation & Compact SCADA (`v2.4.4`–`v2.4.5`):** Optional signed battery power sensor (`battery_power_sensor` + sign inversion for Deye/other inverters) or automatic `PV − Load` estimation; green pulsing battery segments with live `⚡ +W` / `−W` readouts on SCADA & Lovelace Card (including recharging under SOC latch), 'Direct PV Heating + Battery Charging' subtitle, and compact SCADA layout for 6+ rooms.
* **0s Card Sync, Rock-Solid Config Save, Per-Device Frost Staging, Tuya `heat_cool` & Passive Radiator (`v2.4.1`–`v2.4.3`):** Direct `hass.states` live card sync (0s lag) + 2.5s post-command refresh, permanent SCADA drawer & reload config persistence fix, per-device SCOP 1 frost protection mode (**Full / Stage 1 / Excluded**), **Electric Radiant Heater (`radiant_heater`)** icon, always-visible **Passive (Entity-less) Heaters** card with *Follows main pump (no valve)* mode, and hot-flow pipe priming.
* **Direct Electric (SCOP 1) & Gas Convector Heating (`v2.4.0`):** Electric convector, fan heater, infrared panel, and heating film (thermostatic `climate.*` and on-off `switch.*`, per-device watts & multi-stage `500/1000/1500 W`, PV surplus dump-load staging, battery protection) + smart and passive (dumb) gas convectors (unmonitored units allowed with Config Health warning, SCADA amber/red `⚠` indicator, drawer error alert, and strict exclusion from heating math) + SCOP 1 'Frost-only' mode, Lovelace Card & SCADA manual ON/OFF + stage controls + 2-subtab **Master / Per-Device Schedule** with non-contiguous multi-hour selection + SCADA battery powerline/padlock fix.
* **9th Analytics Tab, Local SQLite DB & Unified ZIP Backup (`v2.3.0`):** Standalone WAL-mode local SQLite analytics database (zero HA Recorder bloat), interactive SVG charts (`24h / 7d / 30d / Season`) with toggleable series, dedicated **Database Maintenance** menu (`Purge`, `VACUUM`, `integrity_check`, `Reset`, `analytics_retention_days`), and unified `.zip` backup/restore packaging `config.json` + optional online snapshot `analytics.db`.
* **Real Electric Power-Source Breakdown on 24h Timeline & Decision Log (`v2.2.3`):** During active AC or A2W operation, clearly separates **100% Free PV**, **Partial PV (PV + Battery/Grid)**, **Battery-only**, and **Grid Power** with distinct colors, tooltips, 60s cloud-debounced log entries, and accurate PV/battery kWh accounting.
* **Silent Restart — Anti-Beep AC Protection (`v2.2.2`):** Idempotent climate sync snapped to each unit's `target_temp_step`, 45-second boot sensor settle guard (including automatic HA `weather.*` fallback), and silent fan-mode sync — ACs already in the right mode and setpoint receive zero redundant beeping commands after Home Assistant restarts.
* **Full Configuration Backup & Selective Restore (`v1.9.9+`):** One-click portable JSON backup of all 153 parameters, entities, schedules, and learned constants, with a 7-checkbox selective restore wizard and **smart entity remapping** for server migrations.

#### 1. Modular Subsystems & Weather-Aware Source Priorities
* **Supported subsystems:** Solid-Fuel Boiler + Buffer Tank, Fancoils & Electrically Controlled Hydronic Circuits (radiators / underfloor / valves), Split ACs, Solar PV & Battery Storage (SOC), Solar Thermal Collectors, Air-to-Water (A2W) Heat Pump, and Gas Central Heating Boiler.
* **Independent per-source hydraulic coupling:** Solar Thermal, A2W Heat Pump, and Gas Boiler each independently select whether they feed the **Main Shared Buffer**, their **Own Separate Tank** (with a dedicated tank thermometer), or operate **Directly** on the circuits.
* **Configurable source priorities:** Define separate priority orders for **mild weather** (above the bivalent threshold) and **cold weather** (below the bivalent threshold).
* **Solar PV & battery priority:** Real-time PV surplus staging across split ACs (with start/stop delays and compressor min run/off protection), battery SOC thresholds, optional hydronic pause during solar surplus, and extreme-cold PV defrost protection.

#### 2. Rooms / Zones, Hybrid Wall Thermostats & Virtual Room Climates
* **Room grouping & native `climate` entities:** Group multiple emitters (e.g., fancoil + split AC) per room; each room exposes a native Home Assistant `climate` entity (`heat` / `cool` / `off`).
* **Active-Source-Following Hybrid Mirror Mode:** A single physical Zigbee/Wi-Fi/ESPHome wall thermostat automatically mirrors whichever emitter is actively heating or cooling the room — **zero ping-pong, zero bounce-back false overrides**. Turning it manually starts a room-level override that carries cleanly across source handoffs (e.g., AC → buffer). *Per-Device Mirror Mode* and *Display Only (Child Lock)* are also supported per room.
* **Dynamic AC calibration & asymmetric hydronic hysteresis:** Compensates ceiling-mounted AC sensor drift with static offsets plus optional **dynamic self-calibration** (selectable persistence mode and 1–60 minute sampling). Hydronic emitters support optional turn-on/turn-off `ΔT` hysteresis.

#### 3. Per-Device 1–4 Week Schedules & Self-Learning Recorder
* **Flexible multi-week scheduling:** Independent **Winter** and **Summer** profiles, 1–4 week rotation cycles, 7 individual days, hourly ON/OFF + target temperature, special days (holidays/vacations), and 24-hour custom templates (e.g., *Home Office*, *Guests*).
* **Background Self-Learning Recorder:** Passively observes manual/actual temperatures (from 1 day up to 4 weeks or a 24h template) and lets you apply the learned schedule in one click.
* **JSON backup & restore:** Export and restore all schedules, templates, rooms, and device settings in a single file.

#### 4. Full Summer HVAC Cooling & Condensation Protection
* **Automatic radiator circuit isolation:** Hydronic circuits without *Allow Summer Cooling* enabled are automatically shut off in cooling mode.
* **Central A2W dew-point guard:** Calculates indoor dew point from humidity sensors and enforces an adjustable `ΔT` safety margin plus minimum supply water temperature to prevent condensation on pipes/fancoils (split ACs are never restricted since they drain condensate).

#### 5. Built-In Control Panel & Lovelace Dashboard Card
* **Sidebar Control Panel (*Hybrid Heating*):** **Simple / Advanced UI view toggle**, collapsible section cards, real-time **Configuration Health Checker** (detects duplicate devices, conflicting mirror thermostats, missing sensors, and `generic_thermostat` double hysteresis), and a Recorder-free 50-event decision log.
* **Built-In Dashboard Card (`custom:hybrid-heating-card`) with 3 Display Modes (`Pro / Family / Kids`):**
  * **Pro mode:** Full control view with customizable `section_order`, live mode banner, **Active Heating Schedule & Winter/Summer selector**, optional **Pump Eco** monitoring/control section, adaptive telemetry, global & per-room Boost, smooth sliders, and fast `−` `+` steppers.
  * **Family mode (`family`):** Clean wall-tablet interface with **built-in draggable 270° circular touch thermostat dials** per room, plain-language status labels, and per-room Boost.
  * **Kids mode (`kids`):** Kid-friendly large colorful emoji & slider card with per-card room filtering (`room_ids`), a **central backend-enforced Parental Permission Lock** (native `switch` entity), optional **4–8 digit parent PIN temporary unlock**, and safe min/max °C bounds.
* **Pump Eco Mode (Demand-Based Parking & Pre-Circulation):** Parks the circulation pump after overrun when no room demands heat (preserving buffer stratification) with anti-short-cycle timers (`min_run` / `min_off`), lookahead **self-learning or manual (`1–60 min`) pre-circulation**, and saved runtime tracking.

#### 6. Protections, Comfort & Safe Rollout
* **Safety & comfort:** Buffer minimum with `+1.5 °C` start hysteresis, `80 °C` overheat dump, smart fire-lighting reminder (with night quiet window & solar mute), weekly pump anti-seize, `16 °C` frost protection, window open/close delays, night quiet fan mode, and Auto-Away setback.
* **Safe onboarding:** Built-in **Dry-Run Mode** (simulates actions without touching physical hardware), automatic legacy HA automation takeover/restore, and startup snapshot restore on pause.

---

### Installation via HACS

1. Open **HACS → (⋮) → Custom repositories**, add `https://github.com/karolyia79/ha-hybrid-heating` as **Integration**, and download it.
2. Restart Home Assistant.
3. Go to **Settings → Devices & Services → Add Integration → Hybrid Heating Controller** and select your active subsystems.
4. Hard-refresh your browser (**Ctrl + F5**) and open **Hybrid Heating** from the sidebar.

---

### Recommended Setup Workflow

1. **Start in Dry-Run Mode:** Open **Hybrid Heating → Help** and enable **Dry-Run Mode**. The controller will calculate everything and show simulated commands on the *Live Status* tab without switching any physical relays or ACs.
2. **Enable only your real subsystems:** Under **Settings → 1. Active Subsystems**, tick only what exists in your home, then map sensors and devices in **2. Entities**.
3. **Create rooms & mirrors:** On the **Rooms & Circuits** tab, group emitters by room. If a room has both a fancoil and a split AC sharing one physical wall thermostat, set it to **★ Follow Active Source (Hybrid)**.
4. **Check the Configuration Health Checker:** Review the live warning banner at the top of *Settings* and *Rooms* to resolve any missing room thermometers, conflicting mirrors, or double-hysteresis `generic_thermostat` entities.
5. **Disable conflicting legacy rules:** Before going live, disable (or add to *Legacy Automations*) any existing HA automations, `generic_thermostat` helpers, or Node-RED flows that control the same circulation pump, valves, or climate entities.
6. **Build your schedule & go live:** Configure your weekly schedule (or run the *Self-Learning Recorder*), turn off **Dry-Run Mode**, and add the **Hybrid Heating Controller** card to your dashboard.

---

### Configuration Examples

#### Example 1: Solid-Fuel Boiler + Buffer Tank + Fancoils + Split ACs + Solar PV & Battery
*Classic hybrid home: primarily heated with wood/buffer, assisted by solar-powered split ACs during sunshine or before lighting the fire.*

* **Active subsystems:** `Buffer Tank`, `Fancoils / Hydronic Circuits`, `Split ACs`, `Solar PV`, `Battery (SOC)`.
* **Hydronic settings:**
  * Buffer minimum: **`40 °C`** (pump starts at **`41.5 °C`** with `+1.5 °C` hysteresis, stops below `40 °C`).
  * Return minimum (cold-blow protection): **`30 °C`** (fancoils start once warm water reaches them, then ACs turn off).
  * Buffer overheat safety: **`80 °C`**, *Pump auto-shutoff*: **ON**.
* **Solar PV & Battery:**
  * PV coverage threshold: **`100%`**, AC unit wattage: **`800–1000 W`**.
  * Battery heating start / stop SOC: **`60% / 30%`**.
  * *Solar/battery pauses fancoils*: **ON** (optionally with an outdoor cold limit, e.g., **`0 °C`**, so wood/buffer takes priority in deep freeze).
* **Priorities:** `Buffer → AC` in cold weather (and either `Buffer → AC` or `AC → Buffer` in mild weather).
* **Rooms & AC calibration:** Group each room's fancoil + AC together, set the shared wall thermostat to **Hybrid (`follow_active`)**, and enable **Dynamic AC Calibration** (`10–15 min` sampling) to keep ceiling-mounted split ACs accurate to your room thermometer.

#### Example 2: Air-to-Water (A2W) Heat Pump + Fancoil & Radiator Circuits + Solar PV (Heating & Cooling)
*Year-round heat pump setup where fancoils provide summer cooling while radiator zones automatically isolate.*

* **Active subsystems:** `Fancoils / Hydronic Circuits`, `A2W Heat Pump`, `Solar PV` (and optionally `Buffer Tank`).
* **A2W coupling:** `Direct` (no tank) or `Main Shared Buffer` / `Own Tank` + **PV Surplus Buffer Pre-Heating** (e.g., `+5 °C` daytime thermal storage).
* **Hydronic circuits (Rooms & Circuits tab):**
  * *Fancoil circuit:* **Allow Summer Cooling = ON**.
  * *Radiator circuit:* **Allow Summer Cooling = OFF** → its valve/switch automatically closes in cooling mode.
* **Summer cooling & dew point:** Map your indoor humidity sensor, set a **`2.0–3.0 °C`** dew-point `ΔT` margin and **`16–18 °C`** minimum cooling supply water temperature. Summer Boost automatically drops targets by **`−1.0 °C`** (configurable).

#### Example 3: Gas Boiler + Split ACs (Bivalent System)
*High-COP split ACs heat cheaply in mild weather; the gas boiler takes over automatically in freezing weather.*

* **Active subsystems:** `Gas Boiler`, `Split ACs` (plus `Fancoils / Hydronic Circuits` if using zone valves).
* **Outdoor bivalent point:** **`2–4 °C`**.
* **Priorities:** `AC → Gas` in mild weather, `Gas → AC` in cold weather.
* **Gas coupling:** `Direct` (OpenTherm/smart `climate` or simple relay + supply pipe thermometer).

#### Example 4: Built-In Dashboard Card (`custom:hybrid-heating-card`)
Add via **Edit Dashboard → Add Card → Hybrid Heating Controller** (Visual Editor included) or YAML:

```yaml
# Full control card (main dashboard)
type: custom:hybrid-heating-card
title: Hybrid Heating
compact: false
show_controls: true
show_schedule_selector: true
show_telemetry: true
show_rooms: true
show_sliders: true
show_standalone: true
show_panel_link: true
```

```yaml
# Family wall-tablet card (built-in circular touch thermostat dials)
type: custom:hybrid-heating-card
card_mode: family
title: Home Temperatures
show_header: true
show_controls: true
```

```yaml
# Kids room wall-tablet card (filtered to one room + parental lock & PIN)
type: custom:hybrid-heating-card
card_mode: kids
room_ids:
  - kids_room
```

```yaml
# Dedicated Pump Eco control & monitoring card
type: custom:hybrid-heating-card
card_mode: pro
show_header: false
show_eco_badge: false
show_controls: false
show_eco_pump: true
show_schedule_selector: false
show_telemetry: false
show_rooms: false
show_standalone: false
show_panel_link: false
```

---

### Exposed Home Assistant Entities

| Platform | Entity / Role | Purpose |
| :--- | :--- | :--- |
| `climate` | Per-room virtual thermostat | Native circular thermostat cards, voice assistants, 120-min room overrides |
| `select` | Heating Control Mode (`automatic` / `comfort` / `cooling` / `paused`) | Quick mode switching via dashboards or automations |
| `select` | Seasonal Schedule (`winter` / `summer`) | Switch between Winter and Summer schedule profiles |
| `select` | Active Heating Schedule (Normal schedule or custom 24h template) | Activate templates such as *Home Office* or *Guests* |
| `switch` | Automation, Auto-Away, Pump Eco Mode & Kids Card Control | Master enable, Auto-Away, Pump Eco & parental lock switches |
| `sensor` | Operating mode, system summary, PV/battery runtime & energy estimates, PV coverage, buffer ΔT, PV AC stage | Energy dashboards, notifications, statistics |
| `binary_sensor` | Auto-Away Active, Frost Protection Active, Buffer Overheat | Alerts and safety indicators |

---

<a id="licenc--license"></a>
## ⚖️ Licenc / License

Copyright (c) 2026 **Károlyi András**

This project is licensed under the **PolyForm Noncommercial License 1.0.0** (`PolyForm-Noncommercial-1.0.0`) — see the [LICENSE](LICENSE) file for full terms.

* **HU — Engedélyezett:** Szabadon használható, módosítható és megosztható **kizárólag nem kereskedelmi, otthoni / hobbi célokra**.
* **HU — Tiltott:** **Bármiféle kereskedelmi felhasználás szigorúan tilos** (továbbértékesítés, fizetős okosotthon-telepítésbe való beépítés, üzleti szolgáltatásként nyújtás stb.).
* **EN — Permitted:** Free to use, modify, and share **strictly for noncommercial, personal / hobby purposes**.
* **EN — Prohibited:** **Any commercial use is strictly prohibited** (resale, paid smart-home installations, commercial service offerings, etc.).
* **Warranty / Felelősségkizárás:** Provided "AS IS" without warranty or liability of any kind / A szoftver „ahogy van” (*AS IS*) alapon, mindenféle garancia és felelősségvállalás nélkül kerül átadásra.
