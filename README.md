# W04 – Két megbeszélés összehasonlítása

**Gábor Dénes Egyetem** · Webalkalmazás-fejlesztés (EA60, LA60) · 2026/2027. tanév, őszi félév

Az Omega Meeting Notes webalkalmazást a W04 feladat keretében az **Összehasonlítás** nézettel bővítettem. Az eredeti felületen egyszerre egy megbeszélés eredményeit lehetett megtekinteni. Az új nézetben a bejelentkezett felhasználó két saját megbeszélés átiratát vagy összesítőjét olvashatja egymás mellett, a változások kiemelésével.

## A funkció bemutatása

A telepítés nélküli bemutatóhoz meg kell nyitni a letöltött projekt [W04_bemutato.html](W04_bemutato.html) fájlját Chrome vagy Edge böngészőben. A nyitóképernyő egy vacsora előkészítéséről szóló két megbeszélés átiratát mutatja. Az első egyeztetés óta négy részlet változott.

| Adat | A · Téli vacsora – első egyeztetés | B · Téli vacsora – végleges menü |
| --- | --- | --- |
| Létszám | 48 fő | 54 fő |
| Kezdés | 18 óra | 19 óra |
| Köret | Burgonyapüré | Basmati rizs |
| Desszert | Almás pite | Tiramisu |

Az **A** oszlopban narancssárga háttér és szaggatott aláhúzás, a **B** oszlopban zöld háttér és folytonos aláhúzás jelöli az eltéréseket. A nyilakkal az előző vagy a következő eltéréshez lehet ugrani. A **Közös részek kiemelése** kapcsoló kékkel jelöli az egyezéseket. Az **Összesítő** nézetben ugyanezeknek a megbeszéléseknek a rövid összefoglalói hasonlíthatók össze.

Az **5 példa ellenőrzése** gomb a beépített mintaadatokon futtatja a felületi teszteket. A bejelentkezés és a fiókváltás ellenőrzéséhez a teljes alkalmazást kell elindítani.

## A teljes alkalmazás telepítése és indítása

### Rendszerkövetelmények

- Windows 10 vagy 11, 64 bites kiadás
- [.NET 10 SDK](https://dotnet.microsoft.com/en-us/download/dotnet/10.0) Windows x64 rendszerhez
- [Python 3.12 x64](https://www.python.org/downloads/windows/) és elérhető `py` parancs
- Az első indításkor internetkapcsolat a Python- és a NuGet-csomagok letöltéséhez

### Indítás PowerShellből

1. Ki kell csomagolni a letöltött ZIP-fájlt, vagy Git használatával klónozni kell a tárolót.

   ```powershell
   git clone https://github.com/Berti123/webalkalmazas_projekt.git
   Set-Location .\webalkalmazas_projekt
   ```

2. A projekt gyökérkönyvtárában, ahol a [W04_INDITAS.bat](W04_INDITAS.bat) fájl található, ellenőrizni kell a telepített verziókat.

   ```powershell
   dotnet --list-sdks
   py -3.12 --version
   ```

3. Ha a listában szerepel a .NET 10 SDK, és a Python verziója 3.12.x, el kell indítani az alkalmazást.

   ```powershell
   .\W04_INDITAS.bat
   ```

4. Meg kell várni a terminálban a `[4/4]` jelzést. Ha a böngésző nem indul el automatikusan, meg kell nyitni a [http://localhost:5500](http://localhost:5500) címet.
5. A bejelentkezéshez az alábbi fiókok egyikét és a terminálban megjelenő jelszót kell használni. A két tesztfiók közös jelszava indításonként változik. Belépés után a bal oldali menüben az **Összehasonlítás** menüpontot kell kiválasztani.

| Tesztfiók | Elérhető adatok | Az ellenőrzés célja |
| --- | --- | --- |
| `bemutato@example.test` | Hét fiktív megbeszélés | Az átiratok és az összesítők összevetése, a hibakezelés vizsgálata |
| `masik@example.test` | Egy saját megbeszélés | A fiókváltás és az adatok elkülönítésének ellenőrzése |

Az indító külön Python-környezetet hoz létre, lefordítja a .NET alkalmazást, majd elindítja a webklienst és a két API-t. A teszteléshez előre elkészített szövegeket használtam. Új hangfelvételek feldolgozásához külön telepíteni kell a beszédfelismerő és a nyelvi modelleket.

### Leállítás

Futtatás közben a terminált nyitva kell hagyni. A leállításhoz a **Ctrl+C** billentyűkombinációt kell használni. Az indító ekkor törli az ideiglenes adatbázist, a tesztfiókokat és a hozzájuk tartozó helyi kulcsokat. A Python-környezet a következő indításhoz megmarad.

## API-konfiguráció és adatkezelés

Az összehasonlításhoz a kiadott szerverek meglévő végpontjait használtam. A [helyi indító](Bemutato/helyi_inditas.py) ellenőrzi a portok elérhetőségét, és automatikusan beállítja a szolgáltatások közötti kapcsolatot.

| Összetevő | Helyi cím | Feladat |
| --- | --- | --- |
| HTML5 webkliens | `http://localhost:5500` | A [config.js](MeetingNotes_HTML5/js/config.js) a gépnév alapján választja ki a .NET API címét. |
| MeetingNotesAPI | `http://localhost:5200` | Ellenőrzi a munkamenetet és a felhasználó hozzáférését a kiválasztott megbeszéléshez. |
| OmegaAI | `http://127.0.0.1:8768` | Visszaadja a feldolgozás állapotát és az elkészült szövegeket. |

A .NET alkalmazás a `MeetingNotes__OmegaAi__BaseUrl` és a `MeetingNotes__OmegaAi__ApiKey` környezeti változókból kapja az OmegaAI címét és kulcsát. Az indító ezeket futáskor állítja be. Az API-kulcs a szerveren marad.

A kliens a `GET /api/meetings` végponton kéri le a felhasználó saját megbeszéléseit. A két kiválasztott megbeszélés állapotát párhuzamosan ellenőrzi a `GET /api/meetings/{id}` végponton. Ezután az elérhető szövegeket a `GET /api/meetings/{id}/transcript` vagy a `GET /api/meetings/{id}/summary` végpontról tölti be.

## Az összehasonlítás megvalósítása

Az összehasonlítást a webkliensben valósítottam meg. A szövegek illesztéséhez a leghosszabb közös részsorozat (LCS) algoritmusát alkalmaztam. Az algoritmus a szavak, számok és írásjelek sorrendjét vizsgálja. Két egyezés között az összefüggő módosítás egy eltérésnek számít. Így a „burgonyapürét” helyett szereplő „basmati rizst” a felület egyetlen változásként jelöli.

Ha a pontos illesztéshez szükséges táblázat mérete meghaladná a kétmillió cellát, a program közelítő keresésre vált. Emiatt hosszú, ismétlődő szövegeknél a kiemelés a szükségesnél nagyobb szakaszt is érinthet.

A megjelenítéshez szövegcsomópontokat és a `textContent` tulajdonságot használtam. Így az átiratban szereplő HTML-jelöléseket a böngésző szövegként kezeli. Új megbeszélés kiválasztásakor a kliens megszakítja az előző lekéréseket, hogy a későn érkező válaszok ne írják felül az aktuális eredményt.

### Új és módosított fájlok

| Fájl | Módosítás |
| --- | --- |
| [index.html](MeetingNotes_HTML5/index.html) | Az új menüpont, a két legördülő lista, a nézetváltó és az eredményoszlopok kialakítása. |
| [app.js](MeetingNotes_HTML5/js/app.js) | Az új nézet összekapcsolása a navigációval és a meglévő munkamenettel. A tartalom törlése kijelentkezéskor és a nézet elhagyásakor. |
| [compare.js](MeetingNotes_HTML5/js/compare.js) | Új modul a párhuzamos lekérésekhez, a szövegek összevetéséhez, a kiemeléshez, a léptetéshez és a hibakezeléshez. |
| [compare.css](MeetingNotes_HTML5/css/compare.css) | Új stíluslap az eltérések jelöléséhez és az oszlopok képernyőmérethez igazításához. |
| [Bemutato](Bemutato/) és [W04_INDITAS.bat](W04_INDITAS.bat) | A helyi tesztkörnyezet elindítása, a mintaadatok betöltése és az önálló HTML-bemutató előállítása. |

## Tesztelés és eredmények

Az összehasonlítást 2026. december 12-én a helyben futó alkalmazásban teszteltem Windows alatt, Chrome böngészőben (.NET SDK 10.0.405, Python 3.12.7). **Mind a hat tesztesetben a várt eredményt kaptam.**

| Teszteset | Elvégzett művelet | Tapasztalt eredmény |
| --- | --- | --- |
| 1. Azonos átiratok | Összevetettem a *Téli vacsora – végleges menü* és a *Téli vacsora – visszaigazolás* átiratát. | A felület jelezte a teljes egyezést. A különböző címek és dátumok mellett sem jelent meg téves kiemelés. |
| 2. Eltérő átiratok | Az első egyeztetés és a végleges menü átiratát választottam ki. | A felület pontosan négy változást jelölt meg. A létszám, a kezdési időpont, a köret és a desszert tért el. |
| 3. HTML-tartalom | Megnyitottam a *Webes étlap – szövegterv* és a *Webes étlap – ellenőrzés* átiratát. | A `<strong>` és a `<script>` jelölések szövegként jelentek meg. A mintakód nem módosította a böngészőlap címét. |
| 4. Hiányzó összesítő | A *Téli vacsora – helyszínbejárás* és a végleges menü kiválasztása után az **Összesítő** nézetre váltottam. | Az A oszlopban megjelent a hiányzó összesítőre vonatkozó üzenet. A B oszlop olvasható maradt. |
| 5. Folyamatban lévő feldolgozás | A végleges menü mellé az *Év végi rendezvény – beosztás* című mintát választottam, majd mindkét nézetet ellenőriztem. | A felület mindkét nézetben jelezte, hogy a feldolgozás még tart. A másik megbeszélés szövege látható maradt. |
| 6. Fiókváltás | Kijelentkeztem, majd a `masik@example.test` fiókkal újra megnyitottam az összehasonlítást. | Az előző fiók szövegei eltűntek. A felület egy elérhető megbeszélést jelzett, és letiltotta a két választót. |

## Felhasznált fejlesztési eszközök

A helyi alkalmazást a Visual Studio Code PowerShell-termináljából indítottam el. A kliensmodul, a mintaadatok és a leírás elkészítéséhez a ChatGPT és a Codex segítségét vettem igénybe.
