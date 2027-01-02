# 🧪 Hibrid Fűtésvezérlő — BÉTA DC-Inverter Motor & Optimalizáló Kézikönyv (`v2.5.1`)

Ez a különálló kézikönyv kizárólag a **Hibrid Fűtésvezérlő (`v2.5.1`)** opcionális, alapértelmezetten **kikapcsolt** kísérleti (BÉTA) DC-inverteres modulációbecslőjével és optimalizáló moduljaival foglalkozik. A fő rendszer stabil funkciói (beleértve a puffer- és analitika-javításokat, valamint a különálló ML-adatbázist) a [`DOCUMENTATION_HU.md`](DOCUMENTATION_HU.md) fájlban találhatók.

---

## 1. Mire való a BÉTA motor és hogyan válik le az alapkonfigról?

Sok modern split klíma integrációja (pl. Gree, Midea, Daikin, Fisher stb.) nem küld `hvac_action: idle` állapotot, és nincs külön okoskonnektorral vagy áramváltóval mérve — így a rendszer nem tudja eldönteni, hogy a `heat` állapotban lévő klíma épp **`~12 W` készenlétben** áll, **`~85 W` tálcafűtést** futtat, **leolvaszt**, vagy **`700 W`-on fűt**.

A BÉTA motor **teljesen energiaforrás- és üzemmódfüggetlenül** (PV, részleges PV, akkumulátor, hálózat/grid egyaránt) a teljes házi terhelésből (`load_power_sensor`) levonja az ismert elektromos fűtéseket (SCOP 1, `a2w_power_sensor`, dedikált mérős klímák), és a nettó görbéből, a szobák `ΔT` hőigényéből, valamint a külső hőmérséklet-alapú `SCOP` görbéből becsüli meg klímánként a `0–100%` modulációt és a valós fogyasztást.

* **Teljes szétválasztás az alap hőkonfigtól (`v2.5.1`):** Aktív BÉTA alatt a vezérlő **teljesen elengedi** az alap `ac_unit_watts` és a klímánkénti `power_watts` mezőket; helyettük klímánként **önkorrigáló átlag (`avg_w`) és csúcs (`peak_w`)** teljesítményprofilt tanul és ment az `analytics.db` (`dc_beta_state`) táblába. A BÉTA kikapcsolásakor a rendszer maradéktalanul, adatvesztés nélkül visszaáll a megőrzött alapkonfigurációra.
* **Hardver-érzékeny `ecosystem_signature` (`v2.5.1`):** A tanult BÉTA-állapot egy determinisztikus hardver-ujjlenyomathoz (`ecosystem_signature`: klímák, fancoilok, hőforrások, terhelésszenzor, kompresszortípus) kötődik. Normál HA-újraindításkor vagy paraméter-finomhangoláskor **nem nullázódik**, viszont tényleges hardver-/ökoszisztéma-változáskor (pl. klíma hozzáadása/cseréje) automatikusan tiszta lapot nyit.
* **Elsőbbségi szabály:** Ha egy klímához van külön `power_sensor` beállítva az *Eszközök & Szobák* fülön, mindig a valós mérés az elsődleges.
* **Fejléc-jelzés:** Bekapcsolt BÉTA esetén a panel fejlécében a verziószám mellett megjelenik a kattintható **`🧪 BÉTA aktív`** jelvény.

---

## 2. Alapvonal-tanulás `idle` és `off` állapot nélkül is

A BÉTA motor **4 szintű alapvonal-tanulást** használ, így akkor is működik, ha a klímák 0–24 órában `heat` módban maradnak:

1. **Manuális alapvonal (`dc_inverter_manual_baseline_w > 0`) vagy 1 kattintásos rögzítés (`🎯 Jelenlegi terhelés = Alapvonal`):** Ha biztosan tudod, hogy most egyik klíma sem fűt, egy kattintással rögzíti az aktuális nettó házterhelést (levonva klímánként `~12 W` készenlétet).
2. **`KI`-ablak gördülő medián (`off_idle`):** Amikor minden mérő nélküli klíma `off` állapotban van, tüskeálló mediánból tanulja meg az alapjáratot (elnyelve az állandó háttérterhelést, pl. 3D nyomtatók, és eldobva a hirtelen vízforraló/sütő tüskéket).
3. **Termikus plató (`thermal_plateau`):** Ha a bekapcsolt klímák szobái elérték a célhőfokot (`ΔT ≤ 0,15 °C`) és a nettó terhelés 3 egymást követő cikluson át stabil (`≤ 65 W` szórás), automatikusan felismeri a készenléti alapvonalat.
4. **Gördülő P10 völgy-padló (`valley_p10`):** A nettó terhelés alsó 10%-os sávjából még akkor is megtalálja az alapjáratot és követi lefelé a háttérterhelés megszűnését, ha a klímák sosem kapcsolnak ki.

---

## 3. Fázisfelismerés & Adatbázis-védelem (`analytics.db` séma v2)

A gyors (~30 mp-es) figyelés **kizárólag a RAM-ban** fut (`0 bájt` lemezírás), a helyi SQLite adatbázisba (`analytics.db`) pedig három karcsú táblába, kötegelve (5 percenként) ment:

| Tábla | Mit tárol? | Méret-védelem |
| :--- | :--- | :--- |
| **`dc_beta_state`** | `ecosystem_signature`, tanult alapvonal, völgy-előzmények, klímánkénti minták és önkorrigáló `avg_w` / `peak_w` profilok | **Fix 1 sor (~4 KB)** — HA-újraindulás után innen tölt vissza (nulla újrakalkulálás); csak valódi hardverváltozáskor nulláz. |
| **`dc_beta_events`** | Eseményalapú minták (állapotváltás, `±80 W` / `±15%` tartós ugrás, `±0,5 °C` célváltás, tálcafűtés, leolvasztás) | Választható **`24 / 72 / 168 óra`** gördülő automatikus törlés + választható mintavételezési mód (`event` / `state_only` / `hourly_only`). |
| **`dc_beta_hourly`** | Órás összesítő klímánként (`real_kwh`, `nominal_kwh`, `saved_kwh`, `pv_harvest_kwh`, átlagos moduláció, `SCOP`, defrost/tálca/offset számlálók) | Max 1 sor / óra / klíma; a fő `analytics_retention_days` takarítja. |

### Felismert üzemállapotok
* **`Készenlét (~10–40 W)`:** Elért célhőfoknál vagy alacsony delta mellett nem számolja fűtésnek; `Power-flow` kapcsolóval a SCADA ábrán eltompítja a csövet és a klíma-ikont.
* **`Tálcafűtés (~55–140 W)`:** `≤ 3 °C` külső hőfoknál megjelenő, lapos (`≤ 15 W` szórású) rezisztív többlet kielégített, nem melegedő szobánál — nem mérgezi az alapvonalat.
* **`Leolvasztás (defrost)`:** `≤ 5 °C` külső hőfoknál aktív fűtésből hirtelen esés, majd 4–10 perces teljesítmény-púp szobamelegedés nélkül.
* **`Telítődött (≥90%)` (`v2.5.1`):** Legalább 25 perce folyamatosan `≥ 90%`-on járó kompresszor **valódi fűtési deficit (`ΔT ≥ 0,4 °C`) mellett**, legalább `+0,2 °C` szobamelegedés nélkül.

---

## 4. A 6 külön kapcsolható BÉTA optimalizáló modul (`v2.5.1` logikai javításokkal)

Mind a 6 modul a **Működés és entitások** fül BÉTA blokkjában külön-külön kapcsolható (alapértelmezetten mind `KI`):

| # | Modul / Konfig kulcs | Működés és mérhető hatás (`v2.5.1`) |
| :--- | :--- | :--- |
| **1** | **Dinamikus PV-lépcsőzés & `+1 °C` termikus betárolás** (`dc_inverter_opt_dynamic_pv`) | A PV-lépcsőző az alap `ac_unit_watts` helyett a tanult `avg_w`/`peak_w` profillal számol, **hideg indulású klímáknál konzervatív indítási rátartással** (hideg kinti időben `≤ 4 °C` extra `×1,15` biztonsági tényezővel). A `+1,0 °C` termikus betárolás **hiszterézissel** működik (bekapcsol `≥ 450 W` szabad PV-feleslegnél és `< cél + 0,8 °C`-nál; tartja `≥ 150 W` és `< cél + 1,0 °C`-ig), miközben **a tükrözött fali termosztátokat nem tolja el** (`pv_harvest_kwh`). |
| **2** | **Proaktív dinamikus klíma-offset** (`dc_inverter_opt_proactive_offset`) | Lassított, **11 perces (`660 mp`, 10–12 perces sáv)** ablakban, **stabil nettó terhelés-ellenőrzéssel** (`≤ 120 W` szórás, tüske nélkül) korrigálja az offsetet (`±0,5 °C`), ha a szoba `≤ -0,45 °C`-kal hidegebb és a klíma legalább 10 perce készenlétben ragadt, vagy `≥ +0,45 °C`-kal melegebb és a kompresszor még `≥ 45%`-on fűt (`saved_kwh`). |
| **3** | **Telítődés-alapú valós bivalens váltás** (`dc_inverter_opt_saturation_bivalent`) | Csak valódi `ΔT ≥ 0,4 °C` mellett bekövetkező telítődésnél engedi belépni a puffer/fancoil vagy másodlagos hőforrást, **a valós `is_mild_outside` időjárás-állapot megóvásával** (nem rántja el az Auto-Away és egyéb külső hőfok alapú szabályokat). |
| **4** | **COP-zóna & rövid ciklus védelem** (`dc_inverter_opt_cop_zone`) | Jelzi a `25–55%` optimális COP sávot (`🌿 COP`) és a 30 percen belüli `≥ 3` kompresszor-indítást (`🔁`), mérve a részterhelési megtakarítást. |
| **5** | **Leolvasztás & tálcafűtés védelem** (`dc_inverter_opt_defrost_guard`) | Leolvasztás alatt szünetelteti a téves offset/telítődés beavatkozásokat és védi a hibadetektort. |
| **6** | **Valós akku-üzemidő & szobánkénti analitika** (`dc_inverter_opt_battery_analytics`) | A `battery_capacity_kwh` alapján számolja a hátralévő üzemidőt (`óra` a `soc_stop`-ig), és a valós becsült (kalibrálás alatt a BÉTA `avg_w`) wattokat adja át az Elemzésnek az alap `ac_unit_watts` helyett. |

---

## 5. Elemzés fül & Dashboard kártya (`custom:hybrid-heating-beta-card`)

* **Elemzés (`Analytics`) fül (`v2.5.1`):** Aktív BÉTA (vagy meglévő adat) esetén megjelenik az **5. BÉTA megtakarítás KPI kártya**, a **BÉTA klímaenergia & megtakarítás SVG grafikon** (dedikált **`kWh` Y-tengellyel**: Megtakarított `kWh`, Extra PV betárolás, Valós vs. Névleges `kWh`), valamint a klímánkénti részletes táblázat.
* **Dashboard kártya (`custom:hybrid-heating-beta-card`, `v2.5.1`):** A Home Assistant kártyaválasztójában **csak akkor jelenik meg**, ha a BÉTA motor be van kapcsolva. A `v2.5.1`-ben **világos és sötét HA-témához igazodó, nagy kontrasztú színpalettát** és **szimmetrikus 2×2-es meta-rácsot** kapott a dedikált **`🔋 Akku üzemidő`** mezővel — a 24 órás és totál megtakarított `kWh`, tanult mintaszám, alapvonal, aktív modulok és klímánkénti modulációs sávok mellett.
