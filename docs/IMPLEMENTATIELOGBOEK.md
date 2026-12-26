# Implementatielogboek — autonome productie-engine

Dit logboek is bedoeld voor wie het werk overneemt (mens of volgende sessie). Het zegt in gewone taal:
wat de opdracht is, wat al klaar is, wat nu loopt en hoe je verdergaat.
Werk het bij na elke afgeronde ronde. Schrijf alleen op wat echt gebeurd en gemeten is.

## De opdracht in het kort

Vanuit één bevestigde vragenlijst automatisch een compleet gepersonaliseerd kinderboek maken
(tekst, beeld, kaft, opmaak) en dat ter beoordeling voorleggen. Alleen de eindcontrole door een mens blijft.
De volledige opdrachttekst staat letterlijk in `docs/OPDRACHT-AUTONOME-PRODUCTIE-ENGINE.md`, met onderaan de
aanvullende randvoorwaarden die de eigenaar tijdens de uitvoering gaf. Het ontwerp staat in
`docs/ONTWERP-PRODUCTIE-ENGINE.md` (vastgelegd in `3889bc7`).

Vaste grenzen:

- Geen betaalde aanroepen, bestellingen, deployments of drukorders. Betaalde aanroepen staan standaard uit.
- Alleen verzonnen klantgegevens. Geen API-sleutels in de code.
- Een mock is altijd herkenbaar als mock en telt nooit als bewijs voor echte beeld- of tekstkwaliteit.
- De originele masterbeelden (VIS-S01, VIS-L01) ontbreken nog. Er komt nooit een vervanger voor in de plaats.
- Maten van de drukker bevestigt alleen een mens.
- Terugvallen op een ander model mag alleen bij een technische storing of een tijdelijk API-probleem,
  nooit om een veiligheids- of privacyweigering te omzeilen. Elke modelwissel wordt vastgelegd
  (aanleiding + gebruikte modelversie).
- Pas om input van de eigenaar vragen als al het werk dat zonder hem kan, klaar is.

Drie bewijsniveaus, overal apart benoemd:

1. **Aantoonbaar werkend**: gedraaid en gemeten (tests, een echt gemaakte PDF).
2. **Gesimuleerd**: werkt met nagebootste modellen of nagebootste antwoorden van een dienst.
3. **Nog onbewezen productkwaliteit**: hoe goed echte tekst en echte beelden worden, weten we pas na echte proefboeken.

## Vertrekpunt

- Commit `4107524` (18-12-2026): kern, Production Lab met 14 schermen, opmaak en PDF-export.
  335 tests groen; 80 geparkeerde stresstests verwacht-falend (`tests/adversarial`).
- Audit van 18-12-2026: 23 van de 165 eisen werkten aantoonbaar. De matrix en de bevindingen staan in
  `docs/audit-2026-12-18/` (kopie van de auditbestanden; paden naar `/tmp/...` daarin bestaan niet meer).

## Werkwijze

- Werken in rondes. Elke eenheid werk: bouwen (zonder commit) -> een andere, onafhankelijke agent probeert het
  stuk te krijgen en controleert het tegen de opdracht -> zo nodig herstellen en opnieuw controleren ->
  pas dan committen. Ook de specificatiedocumenten worden door een tweede agent tegen de bron nagekeken.
- Na elke ronde: alle tests, de geparkeerde stresstests en (zodra die bestaat) een volledige proefproductie
  met nagebootste modellen; daarna pushen en dit logboek bijwerken.
- De workflowscripts van de rondes staan sinds 25-12-2026 in `bouw/workflows/` (daarvoor in de sessiemap, buiten de
  repository); wat ze opleveren staat hier.
- Branch: `claude/relaxed-bohr-f9c2vn`. Geen geschiedenis herschrijven.
- Tests: `.venv/bin/python -m pytest` (alles) en `.venv/bin/python -m pytest tests/adversarial` (stresstests); op
  Windows `.venv/Scripts/python.exe` in plaats van `.venv/bin/python`.
- Specificaties uit Notion staan vastgelegd in `docs/specs/` (Notion zelf blijft de bron; alleen lezen).

## Rondes

De indeling volgt het ontwerp (§9: pakketten, rondes, volgorde van samenvoegen en eigenaars). De eerste planning van 18-12 had zeven rondes met een
andere verdeling; die is vervangen toen het ontwerp klaar was.

| Ronde | Inhoud | Status |
|---|---|---|
| 1 | Kern beveiligen (§4): database (`3794989`), statusregels en strenge velden (`514ce39`), exportpoort (`2c74e4e`), herstel na de eindcontrole van de hele laag (`c07b12e`); specificaties `docs/specs/01..04`; documentatie van de modellen | klaar: elke eenheid en daarna de hele laag onafhankelijk goedgekeurd en vastgelegd |
| 2 | Ontwerp van de productie-engine (`3889bc7`), opmaak deel 1 volgens de Master, analyse van de geparkeerde stresstests | klaar: ontwerp vastgelegd; opmaak deel 1 samengevoegd (`70b3d05`); stresstestanalyse samengevoegd (`e7091fd`) |
| 3 | S0: het hele nieuwe databaseschema in één migratie (0006) | klaar: S0 (`53a8b2b`) en S0-herstel (`34baa94`) elk onafhankelijk goedgekeurd; samengevoegd (`641e87d`) en de samenhang goedgekeurd (`e7ac5a6`) |
| 4 | C1 productie, lease, herstel; C2 intake, merkmasters, referenties, QA-opslag; CTX stapcontext en pijplijn; SV1 providerinterfaces, mocks, prijzen; ST standaarden en testprofielen; L2 kaft, drie uitvoersoorten, paginaplan | klaar: C1 (`2125457`), C2 (`6d5517d`), CTX (`de7c533`), SV1 (`43f25ab`), ST (`26c1ce3`) en L2 (`e1a41cb`) elk onafhankelijk goedgekeurd (C2, CTX en L2 na één herstelronde); samengevoegd (`6c1ea60` t/m `ef3310a`) en de samenhang goedgekeurd (`f8f4a63`) |
| 5a | Standaard V2 verwerken (`docs/STANDAARD-V2.md`, deel 12): nieuwe standaarden en vragenlijst 1.2, opmaak, vaste kamers, bijgewerkt ontwerp en aanwijzingen | nog niet begonnen; komt vóór ronde 5 |
| 5 | EF gateway, providerregister, grootboek; E-IN inputvalidatie en personalisatie; E-STORY1 vaste vorm en vergrendeling; E-VIS1 storyboard en promptcompiler; E-VQA visuele controles; O1 runner, ingangen en besluiten | begonnen vanaf `588988c`, niet af: onderbroken door de weeklimiet (20-12 t/m 25-12) en daarna overgedragen naar de pc van de eigenaar; het halve werk staat ongecontroleerd in `bouw/rondes/r5/half-werk/` (zie `bouw/LEESMIJ.md`) |
| 6 | E-BRIEF Story Brief en Story Bible; E-STORY2 schrijven, beoordelen, herzien; E-REF referenties; E-ART illustraties, kaft, gerichte correctie; E-BOOK opmaak, integrale controle, reviewpakket; E-FB feedback en verbeterkandidaten. Eerste volledige mock-productie tot "wacht op beoordeling" | nog niet |
| 7 | SV2 echte adapters; LAB productieoverzicht en beoordelen; T14 scenario's, CLI en demo | nog niet |
| 8 | DOC documentatie en dekkingsmatrix; eindrapport | nog niet |

## Voorlopige keuzes (omkeerbaar, uit de opdracht)

Sinds 26-12-2026 gaat `docs/STANDAARD-V2.md` vóór. Voor lettertype, lettergroottes, kleur, tekstvak, aantal platen en
beeldmodel gelden de keuzes daar; de lijst hieronder beschrijft wat de code nu nog doet.

- Beeldmodel: Nano Banana (Google) als eerste kandidaat, achter een verwisselbare adapter.
- Taalmodel: Claude als eerste schrijver; de redactie is een aparte, instelbare aanroep.
- Hoogstens drie generatiepogingen (instelbaar). Budget per project en per poging instelbaar.
- Lettertype EB Garamond, 20 pt als proefbasis, tekstkleur `#503C2C`.
- Pagina 21 × 21 cm, spreads 2:1, links een warme ivoren tekstzone, rechts de illustratie.
- Eerste werkdoel 24 fysieke pagina's; er komen geen betekenisloze pagina's bij om een drukformaat te vullen.

## Nog nodig van de eigenaar (pas aan het eind vragen)

- Sleutels voor de modellen en een goedgekeurd budget voor de eerste echte proefboeken.
- De originele masterbestanden VIS-S01 en VIS-L01.
- Bevestiging van de maten van de drukker (voor het drukklare bestand).
- Goedkeuring van de voorlopige standaarden (intakecontract 1.1, rollen van referenties, paginaplan, prijzen) en van
  de voorlopige drempels, zoals het contrast van tekst op een illustratie (4,5 : 1 en 3 : 1).
- Controle van de prijzen en voorwaarden van de diensten vóór de eerste betaalde aanroep (van het beeldmodel
  ontbreekt nog de invoerprijs; zonder prijs weigert de kostenraming).
- Besluiten over drie bewuste keuzes die nu met tests vastliggen:
  - een back-up schrijft geen regel in het logboek (`events`), zodat hij ook werkt terwijl een ander schrijft;
    het bestand `manifest.json` in de back-up is de verantwoording;
  - een gearchiveerd project mag nog worden geëxporteerd (wel via de hele controle);
  - een kopie die al gekozen was vóórdat het origineel werd afgekeurd, blijft gekozen (de export houdt zo'n
    bestand wel tegen).

## Modelwissels tijdens het bouwen

| Moment | Wat | Aanleiding | Model |
|---|---|---|---|
| 18-12-2026 | start van de implementatie | keuze van de eigenaar | model A (ingesteld en gebruikt; geen terugval) |
| 18-12-2026, ca. 21:50 UTC | alle lopende agents stopten midden in hun werk, zonder rapport | gebruikslimiet van model A bereikt (tot 25-12-2026 18:00 UTC): technische onbeschikbaarheid, geen veiligheids- of privacyblokkade | — |
| 19-12-2026, ca. 10:10 UTC | de eigenaar zette de sessie om; alle agents draaien vanaf dan op model B | gebruikslimiet van model A | model B |
| 20-12-2026 (ochtend) | alle zes pakketten van ronde 5 stopten midden in hun werk, zonder rapport en zonder commit | weeklimiet van het account bereikt (tot 25-12-2026 18:00 UTC): technische onbeschikbaarheid, geen veiligheids- of privacyblokkade | — (geen wissel) |
| 25-12-2026, ca. 18:55 UTC | ronde 5 opnieuw gestart na de reset; kort daarna gestopt voor de overdracht naar de pc | — | model B (geen wissel) |
| 25-12-2026, 19:06 UTC | een andere sessie van de eigenaar zette alle Notion-documentatie in de repository (`698c504`: alleen documenten, geen code) | aparte sessie naast de bouw, geen terugval | model A (volgens de attributie van die commit) |

Welke modellen A en B precies zijn, staat in het verslag aan de eigenaar in het gesprek: de werkregels van deze
ontwikkelomgeving staan modelnamen van de bouwsessie zelf niet toe in de repository. In de productiesoftware wordt
elke modelwissel wél met de exacte modelnaam vastgelegd, per aanroep in de database (zo staat het in het ontwerp).

## Dagboek

### 18-12-2026 — start

- Auditbestanden naar `docs/audit-2026-12-18/` gekopieerd, dit logboek aangemaakt.
- Ronde 1 gestart.

### 18-12-2026 — aanvullende randvoorwaarden en herstart van ronde 1

- De eigenaar gaf zes aanvullende randvoorwaarden (terugvalbeleid, modelwissels vastleggen, onafhankelijke
  controle voor integratie, samenhang van de keten bewaken, eerst alles afmaken, drie bewijsniveaus).
  Ze staan onderaan de opdrachttekst en in "Vaste grenzen" hierboven.
- De eerste start van ronde 1 was onderbroken voordat er iets in de repository was veranderd. Ronde 1 is
  opnieuw gestart in drie werkstromen: (a) specificaties uit Notion naar `docs/specs/01..03`, elk nagekeken;
  (b) de kern beveiligen in drie eenheden (database, services, exportpoort), elk met een onafhankelijke
  controle als poort, en daarna een aanval op het geheel; (c) de officiele documentatie van de modellen
  naar `docs/specs/04-externe-diensten.md`.
- Beperking: de documentatiesite `ai.google.dev` is vanuit deze werkomgeving niet bereikbaar. De technische
  vorm van de aanroepen komt daarom uit de officiele API-beschrijving (discovery-document) en de officiele
  SDK-broncode; prijzen en modelstatus blijven "onbevestigd" tot de eigenaar die site toestaat (aan het eind vragen).

### 18-12-2026 (avond) — ronde 2 vervroegd gestart, werkwijze voor de bouwrondes

- Stand ronde 1 om 20:45 UTC: specificaties 01 (intake) en 03 (beeld, QA, opmaak) in concept af, 01 wordt nagekeken;
  04 (externe diensten) in eindcontrole; 02 (verhaal) wordt geschreven. De database-eenheid van de kernbeveiliging
  (migratie 0003, volledige back-up met terugzetproef) is gebouwd en wordt onafhankelijk gecontroleerd; de eenheden
  services en exportpoort volgen. Nog niets van ronde 1 is vastgelegd. (Momentopname; inmiddels achterhaald,
  zie 19-12-2026 (middag) en (avond).)
- Om geen tijd te verliezen zijn twee onderdelen van ronde 2 alvast gestart:
  1. **Opmaak deel 1** (lettertype EB Garamond, typografie als opmaakgegevens, de Master-spread met tekstzone, een
     vaste lettergrootte per boek) in een **eigen werkkopie** (git-worktree, tak `wt/opmaak-typografie`), zodat het
     niet botst met de kernbeveiliging in de hoofdmap. Na onafhankelijke controle wordt de tak samengevoegd.
  2. **Het ontwerpdocument** `docs/ONTWERP-PRODUCTIE-ENGINE.md`: een schrijver, twee onafhankelijke tegenlezers
     (inhoud/dekking en techniek/uitvoerbaarheid), een bijwerkronde en een eindcontrole die het document vastlegt.
- **Werkwijze voor de bouwrondes (3 en verder), zo vastgelegd in de ontwerpopdracht:**
  - Eerst één **schemapakket** dat het hele nieuwe databaseschema toevoegt (de migratie-runner eist doorlopende
    nummers; twee parallelle pakketten kunnen dus niet allebei een migratie toevoegen). Latere pakketten voegen
    alleen Python toe.
  - Daarna rondes van hooguit zes pakketten naast elkaar, **elk in een eigen werkkopie** met eigen tak:
    bouwer (legt niets vast) -> onafhankelijke controleur (poort; legt vast op de pakkettak) -> zo nodig herstel
    en hercontrole.
  - Dan **integratie**: de pakkettakken één voor één samenvoegen in de hoofdtak met na elke stap alle tests, gevolgd
    door een onafhankelijke **samenhangcontrole** (sluiten de modules echt op elkaar aan, zonder nepstukken?) en
    een volledige mock-productie van begin tot eind. Pas daarna pushen.
  - Per ronde is één pakket eigenaar van elk gedeeld bestand (zoals `core/backend.py`, `taxonomy.py`, het menu).
- Hulpmiddelen voor wie hervat (sessiemap, niet in git): bouwscripts `build_r2.py` en `build_pakket.py`
  (maken `ronde-2-*.js`, `pakket.js`, `integratie.js`), `mk_r1_summary.py` (stand van ronde 1 uit de rapporten),
  `wait_labels.py`, en `dry/dryrun.js` (droogloop van een script met nep-agents). Raakt de sessiemap verloren, dan
  beschrijft dit logboek genoeg om ze opnieuw te maken.

### 19-12-2026 — onderbreking door een gebruikslimiet en hervatting

- Op 18-12 rond 21:50 UTC stopten alle lopende agents tegelijk: het bouwmodel had zijn gebruikslimiet bereikt.
  Niets daarvan is ongezien vastgelegd: werk dat midden in een stap werd afgebroken, staat alleen als
  niet-gecontroleerde wijziging in de werkmap (of de eigen werkkopie van de opmaak).
- Wat wel af en vastgelegd was: de specificatie intake en personalisatie (`docs/specs/01`, na onafhankelijke controle).
- Wat als concept klaar was maar nog niet nagekeken: de specificaties verhaal (02), beeld/QA/opmaak (03) en externe
  diensten (04). De database-eenheid van de kernbeveiliging was gebouwd en door de controleur **afgekeurd** (twee
  blokkerende bevindingen: oude versies waren via een omweg toch te overschrijven, en het terugzetten van een back-up
  kon bij een vreemd opgegeven map de gegevens in gebruik overschrijven of wissen; plus een ernstige bevinding over
  dubbele sleutels in de opmaakgegevens). De hersteller was halverwege toen de limiet viel.
- Afgebroken zonder resultaat: de opmaak deel 1 (halverwege, in de eigen werkkopie) en het ontwerp (het databaseschema
  was als kladwerk klaar, het document nog niet).
- Hervat op 19-12 rond 10:20 UTC, op het andere model, in vier werkstromen: (1) de drie specificaties nakijken en
  vastleggen; (2) de database-eenheid afmaken en opnieuw laten controleren, daarna services, exportpoort en een aanval op
  het geheel; (3) opmaak deel 1 afmaken; (4) het ontwerp afmaken met twee tegenlezers en een eindcontrole. Elke
  vervolgagent begint met vaststellen wat zijn afgebroken voorganger al had gedaan; dat geldt als ongecontroleerd.
- De vaste afsluitregel van commits noemt vanaf nu het nieuwe bouwmodel.

### 19-12-2026 (middag) — ronde 1 vastgelegd, ontwerp vastgelegd, opmaak deel 1 goedgekeurd

- **Specificaties** 02 (verhaal en redactie), 03 (beeld, kwaliteitscontrole en opmaak) en 04 (externe diensten)
  zijn nagekeken en vastgelegd (`235e998`, `a048ff8`, `3944299`). Samen met 01 zijn dat ruim 10.000 regels.
- **Kernbeveiliging, drie eenheden**, elk door een onafhankelijke controleur nagelopen voordat er iets werd vastgelegd:
  - database (`3794989`): eerst afgekeurd (twee blokkerende en één ernstige bevinding), na één herstelronde goedgekeurd;
  - statusregels, slot op afgeronde projecten, strenge velden, bestandsherstel (`514ce39`): eerst afgekeurd (het
    leeftijdsveld in het Lab maakte van 3,5 stilletjes 3 en van "1,0" 10), na één herstelronde goedgekeurd;
  - exportpoort (`2c74e4e`): in één keer goedgekeurd. Een export bestaat alleen nog als gecontroleerde, afgeronde
    poging; tegengehouden en mislukte pogingen blijven bewaard met hun redenen. De controleur bouwde 65 kleine
    fouten in; de tests vingen er 58 (2 van de 7 andere veranderen niets aan het gedrag).
  - Tests: 335 → 634 geslaagd. De database kreeg 95 nieuwe bewakingsregels (triggers).
- **Geparkeerde stresstests** (`tests/adversarial`, niet nagekeken): 27 mislukt, 252 geslaagd, 69 verwacht-falend.
  Volgens de controleurs is dat geen nieuwe fout: 11 zoeken naar fouten die nu zijn opgelost (strikte XPASS),
  15 verwachten de oude, lossere regels, 1 rekent met een oude telling. Geen ervan gaat over de export.
  De stresstestanalyse loopt ze een voor een na.
- **Ontwerp** (`3889bc7`): 5.076 regels, 23 pakketten in rondes 3 t/m 8 (zie de tabel). Twee tegenlezers vonden
  samen 39 punten; een eindcontrole keurde het goed. Het schema van ronde 3 is vooraf op een proefdatabase getest.
- **Opmaak deel 1** (tak `wt/opmaak-typografie`, `98e44e2`): eerst afgekeurd (opslaan in het Lab zette de typografie
  van een Master-boek stilletjes terug), na één herstelronde goedgekeurd. Een proefmerge met de database-eenheid gaf
  geen conflicten en geen nieuwe stresstestfouten. Het samenvoegen met de hele ronde 1 gebeurt in een eigen
  integratiewerkkopie (tak `wt/integratie-l1`) met daarna een onafhankelijke samenhangcontrole.
- **Bewust afgeweken van het ontwerp (omkeerbaar, om tijd te winnen):**
  - opmaak deel 1 vóór de stresstestanalyse, zodat die analyse de echte eindstand van ronde 1 ziet;
  - het samenvoegen van opmaak deel 1 loopt in een eigen werkkopie, tegelijk met de eindcontrole van de hele laag;
  - S0 (ronde 3) wacht niet op de stresstestanalyse (aanname A1, risico R3). Daarom voegt de stresstestanalyse geen
    migratie en geen trigger toe; gaten op databaseniveau die ze vindt, worden gemeld en later in een nieuwe migratie
    opgelost. De kleine bevinding N1 (een enorm getal met breuk gaf een kale foutmelding) gaat naar S0, omdat S0
    eigenaar is van `taxonomy.py`.
- **Open kleine punten** van ronde 1: zie het stuk van de avond hieronder. Bewijsniveau van alles hierboven:
  aantoonbaar werkend (gedraaid en gemeten); de illustraties in het voorbeeldboek zijn proefbeelden (gesimuleerd);
  de kwaliteit van echte boeken is nog onbewezen.

### 19-12-2026 (avond) — ronde 1 af, opmaak deel 1 in de hoofdtak, ronde 3 gestart

- **Eindcontrole van de hele integriteitslaag** (database, services en exportpoort samen aangevallen): eerst
  afgekeurd. De ernstigste bevinding: de regel dat een afgekeurd plaatje niet terugkomt via een kopie met precies
  hetzelfde bestand, werkte wel, maar geen test bewaakte hem; hij kon dus ongemerkt verdwijnen. Na één herstelronde
  goedgekeurd (`c07b12e`): die regel staat nu in tests (ook voor een kopie als omslag), de kern controleert een eigen
  omslagbeeld zelf, de exportpoort weigert invoer die de database niet kan bewaren met een gewone reden in plaats van
  een technische fout, en een export komt eerst in de database en pas daarna als PDF op schijf.
- **Opmaak deel 1 samengevoegd**, eerst in een eigen integratiewerkkopie (tak `wt/integratie-l1`): samenvoegen
  (`3fcd34b`), daarna een onafhankelijke samenhangcontrole. Eén test faalde na het samenvoegen: een export zonder naam
  van wie exporteert, wat de nieuwe exportpoort terecht weigert. Hersteld door de naam mee te geven; de test is daarmee
  strenger geworden, niet zwakker (`0f080d3`, 753 tests geslaagd, bestaande boeken byte voor byte gelijk). Daarna in
  de hoofdtak samengevoegd (`70b3d05`), zonder conflicten.
- **Gemeten op `70b3d05`:** 777 tests geslaagd; geparkeerde stresstests ongewijzigd (27 mislukt, 252 geslaagd,
  69 verwacht-falend); het voorbeeldboek wordt gemaakt en de integriteitscontrole van de backend vindt niets.
- **Tegelijk gestart**, elk op een eigen tak en elk met een onafhankelijke controle voordat er iets wordt vastgelegd:
  - S0, het hele nieuwe databaseschema (ronde 3), tak `wt/r3-s0` vanaf `0f080d3` (dus nog zonder `c07b12e`; de
    twee raken tot nu toe verschillende bestanden en komen bij de integratie van ronde 3 samen);
  - de stresstestanalyse, tak `wt/stresstests` vanaf `70b3d05`. Ze mag geen migratie, geen trigger en geen
    `taxonomy.py` aanraken (dat doet S0 nu) en herstelt drie kleine punten van ronde 1 (N2, N3, M2);
  - README ("Voortgang") en CLAUDE.md bijwerken naar wat er nu echt is, met een tweede agent die elke bewering
    tegen de code nakijkt.
- **Open kleine punten** van ronde 1 en de integratie: 34 op de lijst, elk met een eigenaar, plus twee die de
  hersteller van de eindcontrole meldde. De lijst komt in `docs/ADVERSARIAL-ANALYSE.md` onder "Nog open" zodra de
  stresstestanalyse is samengevoegd. In het kort:
  - pakket L2 (ronde 4): de exportpoort vergelijkt de typografie in de verantwoording niet met de opmaakversie;
    de leesbaarheid van tekst op de illustratie wordt gemeten maar niet beoordeeld; de Master-typografie is in het
    Lab niet in te stellen; `master_layout` zet altijd 24 pagina's; het pixeladvies voor een Master-spread wijkt af
    van het 2:1-beeld; een heel diep geneste zelfgemaakte verantwoording geeft nog een technische fout; de regel voor
    afgekeurde bestanden kijkt alleen naar de status en niet naar een laatste beoordeling "Afgekeurd"; de definitieve
    export vraagt nog geen goedgekeurde beoordeling (de opdracht eist die, voor precies de beoordeelde versie; in het
    ontwerp bouwt L2 dat); overige kleine punten van de exportpoort;
  - pakketten C1 en L2 (ronde 4), de twee extra punten: een id groter dan 64 bit geeft bij een paar opzoekingen nog
    een technische fout in plaats van "bestaat niet", en een half teken in de reden van een tegengehouden of mislukte
    exportpoging ook (die reden komt in de praktijk uit de engine, dus dat gebeurt alleen bij een directe aanroep);
  - pakket LAB (ronde 7): een misleidende waarschuwing bij een oude leeftijd als tekst, en de Engelse hint
    "Press Enter to submit form";
  - S0 (nu): een enorm getal met breuk in een getalveld geeft een kale foutmelding (N1);
  - stresstestanalyse (nu): N2, N3 en M2 (zie hierboven) en het onderhoud van de geparkeerde stresstests;
  - documentatie (nu): README en CLAUDE.md; de lead: de kop van migratie 0003 noemt niet dat eigen code op
    een verbinding (een eigen SQL-functie of een tijdelijke trigger) het id-watermerk tussen twee controles kan
    verlagen (M1);
  - besluit van de eigenaar (zie "Nog nodig van de eigenaar").
- **Hulpmiddelen** (sessiemap, niet in git), naast die van 18-12: `rondes/mk_worktree.sh` (werkkopie met een eigen
  Python-omgeving), `rondes/prep_ronde.py` (zet de pakketten van een ronde klaar uit het ontwerp), `wf/pakket.js`
  (bouwen -> controle -> herstel, vastleggen op de pakkettak), `wf/integratie.js` en `wf/integratie-wt.js`
  (samenvoegen + samenhangcontrole, in de hoofdmap of in een werkkopie), `wf/ronde-2-stress-b.js` en
  `wf/docs-ronde1.js`.
- Bewijsniveau: de beveiliging, de exportpoort en de Master-opmaak zijn aantoonbaar werkend (gedraaid en gemeten);
  de illustraties van het voorbeeldboek zijn getekende proefbeelden (gesimuleerd); hoe goed echte boeken worden,
  is nog onbewezen.

### 19-12-2026 (late avond) — stresstestanalyse samengevoegd, S0 goedgekeurd

- **Stresstestanalyse** (tak `wt/stresstests`, `3c8fd28`): de 80 geparkeerde stresstests zijn een voor een
  beoordeeld in `docs/ADVERSARIAL-ANALYSE.md`. De eerste controle keurde af. De ernstigste bevinding:
  archiveren met een waarde die geen ja of nee is (`"0"`, `0.5`) liet een gekozen beeld stilletjes weer kandidaat
  worden, met een onware logregel. Bij de maten van de drukker gold `"0"` of `"nee"` zelfs als bevestigd, en dat
  gaf de definitieve export vrij. Na één herstelronde goedgekeurd: archiveren, terugzetten en het bevestigen van
  maten aanvaarden nu alleen ja of nee; een import controleert zijn tekst vóórdat het bestand wordt opgeslagen;
  `file.repaired` komt alleen in projecten die het bestand gebruikten (N3); er zijn tests voor N2 en M2.
  Samengevoegd in de hoofdtak (`e7091fd`), zonder conflicten.
- **Gemeten na het samenvoegen:** 811 tests geslaagd (777 + 34 nieuwe); geparkeerde stresstests 284 geslaagd,
  80 verwacht-falend, 0 mislukt (65 bekende kleine fouten met een eigenaar, 15 achterhaalde verwachtingen met
  telkens een vervangende test); voorbeeldboek en voorbeeldproject werken; de integriteitscontrole vindt niets.
- **S0** (ronde 3, `53a8b2b` op `wt/r3-s0`): in één keer goedgekeurd. Migratie 0006 met 14 tabellen en 105
  triggers; elke trigger is door een test met zijn eigen melding geraakt. De controleur vond zeven kleine punten.
  Twee daarvan gaan naar ronde 4 (L2: een review- of vrijgave-export geeft nu een kale databasefout; C1: de
  integriteitscontrole en de back-up zien de nieuwe tabellen nog niet). De andere vijf worden vóór het
  samenvoegen hersteld, met een nieuwe controle. De belangrijkste: de database liet een productie meteen als
  "afgerond" aanmaken, of een stap als "bezig", zonder de gewone route. 0006 wordt daarvoor aangepast; dat mag,
  want hij is nog nergens buiten de tests toegepast. Dat wordt een bewuste afwijking van bijlage A van het ontwerp.
- **Later in een eigen migratie (na S0):** gaten die alleen op databaseniveau te dichten zijn: geen bewaking tegen
  twee actieve beelden met hetzelfde bestand in een scène, geen verplichte logregel bij een statuswijziging van
  een beeld, en een naam van alleen tabs bij bevestigde maten (EXP-F4).

### 20-12-2026 (nacht) — S0 hersteld, ronde 3 samengevoegd, ronde 4 gestart

- **S0-herstel** (`34baa94` op `wt/r3-s0`): de vijf punten die vóór het samenvoegen moesten worden opgelost, zijn
  opgelost. De nieuwe controle vond daarna nog twee echte gaten (N1, N2). Het waren oudere gaten, al aanwezig in
  de eerste S0, en dit herstel heeft ze niet veroorzaakt. Na één herstelronde goedgekeurd.
  - Een nieuwe rij begint altijd in de begintoestand: een productie in de wachtrij, een stap als nog niet
    begonnen, een uitvoering als bezig, een aanroep als verstuurd, een master als geïmporteerd, een referentie als
    kandidaat, een verbeterkandidaat als voorgesteld. Elke latere toestand loopt via een bewaakte wijziging. Zo kan
    niemand meer een productie aanmaken die meteen "afgerond" of "goedgekeurd" is.
  - N1 en N2: met een lege waarde (NULL) in een kolom met een standaardwaarde konden `INSERT OR REPLACE` en
    `UPDATE OR REPLACE` een vastgelegde rij stil vervangen of een status terugzetten. Een goedgekeurde productie
    kon zo weer in de wachtrij komen, of een vrijgegeven master weer op "geïmporteerd". De database weigert dat nu
    met een Nederlandse melding, ook op een verbinding die de applicatie omzeilt.
  - Hetzelfde NULL-pad bestond bij drie tabellen van ronde 1: een afgerond project kon weer op "concept", een
    goedgekeurde promptversie weer op "experimenteel", en er kon een bevestigde maat zonder naam ontstaan. Een
    nieuw deel 10 van 0006 sluit die drie gaten.
  - Tests leggen vast dat de regels over de projectgrens ook een koppeling naar iets wat niet bestaat weigeren. Van
    30 kunstmatig ingebouwde fouten (mutanten) in die regels vingen de oude tests er 1, de nieuwe tests alle 30.
  - De beschrijving van `canonical_json` klopt nu precies, met voorbeelden die als test draaien.
- **Bewuste afwijkingen van bijlage A van het ontwerp** (het ontwerp verwijst nu naar dit logboek):
  - 0006 heeft 115 triggers met 206 meldingen in plaats van 105 met 184. In deel 8 liet de eerste S0 al drie
    meldingen weg, omdat 0005 die regels al afdwingt; er bleven er 181 over. Daarna zijn er 7 begintoestand-triggers
    en 3 triggers in deel 10 bijgekomen, plus een NULL-melding in 15 bestaande triggers.
  - Een expliciete NULL in een kolom met een standaardwaarde geeft bij het toevoegen aan een nieuwe tabel nu een
    Nederlandse melding in plaats van SQLite's Engelse "NOT NULL constraint failed".
  - `INSERT OR IGNORE` met zo'n NULL slaat de rij niet meer stil over, maar weigert haar.
  - Nieuw is `taxonomy.INITIAL_STATUSES`.
  - 0006 is ter plekke aangepast. Dat mocht, want hij was nog nergens buiten de tests toegepast; na het
    samenvoegen kan dat niet meer.
- **Samengevoegd in de hoofdtak** (`641e87d`), zonder conflicten. De onafhankelijke controle van de samenhang keurde
  het in één keer goed (`e7ac5a6`, alleen twee hernoemingen in tests).
  - Gemeten: 843 tests geslaagd, en de geparkeerde stresstests 284 geslaagd, 80 verwacht-falend, 0 mislukt. Met
    `--runxfail` falen de 80 om precies dezelfde redenen als vóór S0.
  - Het voorbeeldboek is pixel voor pixel gelijk.
  - Een echte database van ronde 1 (met export, bevestigde maten, afgerond project) gaat zonder verlies naar
    schema 6, met back-up en terugzetten.
  - Alle 14 schermen openen erop zonder fout.
  - De hele keten van het ontwerp, met losse opdrachten in de volgorde van de services (*gesimuleerd*, want de
    services bestaan nog niet), wordt aanvaard; 46 kortere routes worden geweigerd.
- **Kleine punten met een eigenaar:**
  - L2: een drukklare export na een boekbeoordeling met een andere vingerafdruk geeft nog een kale databasefout.
    Alleen het bevestigen van de maten verandert die vingerafdruk al; volgens het ontwerp mag dat een goedkeuring
    niet ongeldig maken.
  - C1: bij het overnemen van een productie moet eerst het herstel van de onderbroken uitvoering komen, want de
    database weigert een eigenaarswissel met een lopende uitvoering niet zelf.
  - CTX: een document met een echt of gesimuleerd modeloordeel mag alleen uit een lopende uitvoering komen (besluit
    van de lead). De databaseregel daarvoor komt later.
  - EF: twee schemaregels voor het projectbudget en het reservemodel krijgen een vastzettende test.
  - Een latere migratie: een project of promptversie kan nog direct in een latere status worden toegevoegd. Die
    komt samen met de gaten bij beelden en EXP-F4.
- **Ronde 4 gestart:** de zes pakketten (C1, C2, CTX, SV1, ST, L2) zijn tegelijk begonnen vanaf `641e87d`, elk in
  een eigen werkkopie met een eigen bouwer en daarna een eigen onafhankelijke controleur. L2 neemt de open punten
  uit ronde 1 en 2 mee, plus de kale databasefout bij een review- of vrijgave-export (F4); C1 de
  integriteitscontrole en back-up van de nieuwe tabellen (F7).

### 20-12-2026 (ochtend) — ronde 4 af en samengevoegd

- **Zes pakketten**, elk gebouwd door één agent en daarna door een andere agent onafhankelijk gecontroleerd, elk in
  een eigen werkkopie vanaf `641e87d`:
  - C1 (`2125457`, in één keer goedgekeurd): producties met versies van de instellingen (betaalde aanroepen alleen
    met een mens als goedkeurder), budget per project, stappen en uitvoeringen, de reservering (lease), herstel na een
    onderbreking en de afscherming (`Fence`, `ConflictError`). De integriteitscontrole en de back-up kennen nu ook de
    nieuwe tabellen en bestanden (F7).
  - C2 (`6d5517d`, na één herstelronde): de intake (precies één keer per inzending), merkmasters en referenties
    (vrijgeven alleen door een mens), de opslag van QA-uitkomsten met het oordeel van een mens erover.
  - CTX (`de7c533`, na één herstelronde): de documentenservice, de stapcontext, de lijst van de 17 stappen (20
    knopen: per stap één per soort scope) met hun afhankelijkheden, en de bouwregels als tests (`test_layers`,
    `test_interfaces`).
  - SV1 (`43f25ab`, in één keer goedgekeurd): de dienstenlaag, alleen nagebootst: mocks, de mockschilder, ingebouwde
    storingen, prijzen per aanroep en het netwerkslot voor tests.
  - ST (`26c1ce3`, in één keer goedgekeurd): vier standaarden met een vaste inhoudshash (alle voorlopig), de
    vormcontrole van de intake en zes fictieve testprofielen.
  - L2 (`e1a41cb`, na één herstelronde): de kaft, de drie soorten uitvoer (review, vrijgegeven, drukklaar), de
    beoordeling van het boek per versie, het paginaplan zonder opvulpagina's, de contrastcontrole, de MOCK-balk,
    de controle van de exacte tekst in de PDF en knoppen voor de typografie in het Lab. `ENGINE_VERSION` is 5.
- **Samengevoegd** in de volgorde C1, C2, CTX, SV1, ST, L2, zonder conflicten (`6c1ea60` t/m `ef3310a`). Daarna zijn
  de pakketten op elkaar aangesloten en heeft een onafhankelijke controleur de samenhang in één keer goedgekeurd
  (`f8f4a63`): een ontbrekend label in het logboek, de volgorde van de stappen, de tests van C1 op de echte services
  van C2 en L2 in plaats van losse SQL, de echte standaarden in de testhulp, en 14 tests voor de samenhang.
  - Gemeten: 1435 tests geslaagd; de geparkeerde stresstests 284 geslaagd, 80 verwacht-falend, 0 mislukt (gelijk
    aan vóór ronde 4).
  - De keten zo ver als hij nu gaat, met de echte services (*aantoonbaar werkend*): een fictieve inzending (Sophie)
    wordt een project met een productie en 13 stappen. De runner bestaat nog niet; de controleur deed zijn regel
    (§6.1/§6.2) met de hand na (*gesimuleerd*), en de productie ging bij de eerste stap naar `blocked` met "stap nog
    niet gebouwd" (juist: de stappen komen in ronde 5 en 6). Herstel na een onderbreking, dezelfde inzending twee keer,
    twee bestellingen met gelijke inhoud, twee versies van één bestelling, back-up en terugzetten werken. Een
    nagespeelde runner die zijn reservering kwijt is, krijgt midden in een export `ConflictError`; er komt dan geen
    export.
  - Het voorbeeldboek: review-PDF (kaft en 24 pagina's), goedkeuring, vrijgegeven boek; de drukklare bestanden
    wachten dan alleen op bevestigde maten. Verandert het boek, dan is de goedkeuring niet meer geldig.
  - *Gesimuleerd*: een productie met mockinhoud is met de hand tot "afgerond" gebracht, omdat de stappen nog niet
    bestaan. Elke pagina draagt "MOCK - geen echte productie" en drukklare bestanden worden geweigerd. De pagina's
    en het scherm *Opmaak en export* zijn als beeld bekeken.
- **Besluiten van de lead:** een drukklare export houdt de logregel `book.exported`; het label "Definitieve
  drukbestanden" blijft; L2 mocht `tests/test_integrity_export.py` aanpassen. De afwijkingen van het ontwerp staan
  in het ontwerp bij §15 ("Stand na de bouw, ronde 4").
- **Kleine punten:**
  - O1 (ronde 5): `pipeline.dependencies_met` noemt de vergelijkende beeldcontrole al uitvoerbaar zolang er nog geen
    beeldstappen bestaan. Onschuldig zolang de runner de eerste uitvoerbare stap in volgorde neemt, maar O1 moet het
    afvangen en testen.
  - EF en O1 (ronde 5), E-FB (ronde 6): een paar tests maken nog rijen met losse SQL, gemarkeerd met
    "INTEGRATIE (ronde N, pakket)"; die gaan naar de echte services zodra die er zijn.
  - Een latere migratie: de regel tegen een kopie van een afgekeurd beeld (`images.rejected_file_problem`) en EXP-F4
    ook in de database.
  - Een geladen standaard is in het geheugen nog te wijzigen (de hash wordt alleen bij het laden gecontroleerd).
  - LAB (ronde 7): de voorbeeldnaam in het naamveld van het Lab.
  - De tests van C1 duren samen ongeveer 15 seconden langer, omdat ze nu echte PDF's maken.
- **Niet te bewijzen zonder externe toegang:** echte diensten en een echte terugval naar een ander model; de echte
  maten van de drukker (in de proef bevestigde een fictieve testpersoon ze); de kwaliteit van verhaal, beelden en
  boek; de echte prijzen; `.gitattributes` op Windows.
- **Nog niet gedaan:** "Review-PDF maken" en "Drukklare PDF's maken" in de nieuwe volgorde in een browser klikken
  (wel rooktests). "Beoordeling vastleggen" en "Boek vrijgeven" zijn bij de controle van L2 in een browser geklikt
  (Chrome zonder venster), met een review-PDF uit een script.

### 25-12-2026 — alle documentatie uit Notion in de repository

- Alle dertien Notion-pagina's van het project staan letterlijk in `docs/notion/` (index: `docs/notion/README.md`),
  met de bijlagen van pagina 08 in `docs/notion/assets/08/`. Alleen de opmaak is omgezet; verwijzingen tussen de
  pagina's wijzen naar de bestanden in de repository.
- Nieuw: `docs/START-HIER.md`, het beginpunt voor iedere sessie. `CLAUDE.md` verwijst ernaar.
- Notion is vanaf nu niet meer de bron. De regel "Notion zelf blijft de bron" hierboven en in de README beschrijft
  de situatie tot deze datum.
- Er is geen code gewijzigd en er zijn geen tests gedraaid.
- Niet in Notion aanwezig en dus niet overgezet: de originele beeldbestanden (waaronder VIS-S01 en VIS-L01) en het
  Shopify-thema.

### 25-12-2026 — ronde 5 onderbroken en overgedragen naar de pc van de eigenaar

- **Onderbreking.** Ronde 5 begon op 20-12 in de ochtend, met zes pakketten tegelijk vanaf `588988c`. Na ongeveer een
  uur stopten alle zes tegelijk: de weeklimiet van het account was bereikt (tot 25-12 18:00 UTC). Dat is een technische
  onbeschikbaarheid. Er was geen modelwissel en er is niets vastgelegd. De bouwers lieten wel half werk achter in hun
  werkkopieën.
- **Hervatting.** Op 25-12 rond 18:55 UTC zijn de zes pakketten opnieuw gestart. Elke bouwer kreeg de opdracht het
  halve werk eerst te lezen en het te behandelen als een ongecontroleerde eerste versie.
- **Overdracht.** Kort daarna besloot de eigenaar de bouw voort te zetten met Claude Code in VS Code op de eigen pc.
  Daarom:
  - zijn de lopende pakketten gestopt;
  - is het halve werk per pakket als patch bewaard (`bouw/rondes/r5/half-werk/`). Het is ongecontroleerd, niet
    samengevoegd en zit dus niet in de code;
  - staat het hele bouwplan nu in de repository: pakketkaarten voor ronde 5 tot en met 8, de aanwijzingen en
    aanvallen van ronde 5, de kleine punten van de controles van ronde 1 tot en met 4 en de workflowscripts, met de
    paden als parameter.
  - De handleiding is `bouw/LEESMIJ.md`: deel A voor de eigenaar (de pc klaarzetten), deel B voor Claude Code op de pc.
- **Samengevoegd met de Notion-export.** Tegelijk zette een andere sessie van de eigenaar alle Notion-documentatie op
  dezelfde branch (`698c504`, hierboven). De overdracht staat daar bovenop: er is geen geschiedenis herschreven en
  van de export is niets veranderd of weggelaten. Alleen `docs/START-HIER.md` is bijgewerkt: ronde 5 heet daar nu
  begonnen, niet af, en wie verder bouwt, leest ook `bouw/LEESMIJ.md`.
- **Stand.** `src/` en `tests/` zijn gelijk aan `588988c`.
  - De volledige suite is na de overdracht opnieuw gedraaid, op Linux: 1435 geslaagd.
  - Op Windows is nog niets gemeten: dat is de eerste stap op de pc (`bouw/LEESMIJ.md`, B2).
- **Uit de documentatie van Anthropic** (code.claude.com en support.claude.com):
  - cloud, desktop-app, VS Code en chat delen dezelfde gebruikslimieten;
  - een lokale sessie leest CLAUDE.md zelf;
  - workflows bestaan ook in de VS Code-extensie.

### 26-12-2026 — Standaard V2 goedgekeurd en vastgelegd

- De eigenaar koos de nieuwste Noah-platen als stijl voor alle boeken en wil vaste kamers. Daarna gaf hij akkoord op
  Standaard V2: vaste maten, een vast huis, vragenlijst 1.2, het verhaalsysteem met routes en vaste onderdelen, en
  controles waarbij "geen oordeel" stoppen betekent. Alles staat in `docs/STANDAARD-V2.md`. Dat document gaat vóór op
  oudere documenten.
- Er komt een ronde 5a vóór ronde 5. Anders bouwt ronde 5 verder op de oude stijl en vragenlijst 1.1. De startopdracht in
  `bouw/LEESMIJ.md` is daarop aangepast.
- Bij het nalopen van de code en het ontwerp bleek dat oude regels botsen met Standaard V2. Ze staan in deel 12, met wat er
  nu geldt. De belangrijkste gaten: merkmasters kennen geen rol voor kamerplaten, en de beeldvraag kent geen basisplaat,
  geen masker en geen verhouding van 2 op 1.
- Nog geen goedgekeurde manuscripten: het testverhaal van Lucas en de tekst van Noah 5 tot en met 8.
- Er is geen code gewijzigd: alleen documenten.

### 26-12-2026 — verder in een cloudsessie; ronde 5a voorbereid

- **Weer in de cloud.** De eigenaar besloot dat de bouw verdergaat in een cloudsessie, niet op de eigen pc. De werkwijze
  van `bouw/LEESMIJ.md` (deel B) blijft gelden; de Windows-stappen vervallen voorlopig. Op Windows is dus nog steeds
  niets gemeten.
- **Meting vooraf**, op Linux met Python 3.13.18 en op `4c3c3a6`:
  - de volledige suite: 1435 geslaagd;
  - de geparkeerde stresstests: 283 geslaagd, 80 verwacht-falend en 1 mislukt. Dat was er eerst geen. Het gaat om
    `test_split_sql_counts_statements_in_edge_cases[line_comment_after_statement]`: een nieuwere SQLite (3.55) noemt een
    opdracht met een los commentaar erachter niet meer "af". Het zit in het hulpmiddel dat migraties in opdrachten knipt,
    niet in de gegevens. Pakket V2-KERN lost het op;
  - `python -m kinderboek.demo_book` werkt, en alle 14 schermen van het Lab openen in een browser zonder fout.
- **Ontwerp bijgewerkt** (`63dbb35`): hoofdstuk 17 en §4.12 van `docs/ONTWERP-PRODUCTIE-ENGINE.md` vertalen Standaard V2
  naar bouwregels: wat er verandert, wie wat bouwt, vragenlijst 1.2, prijzen, kamers, opmaak, en wat aan de eigenaar is.
- **Vier pakketten** (`bouw/rondes/r5a/`), in volgorde van samenvoegen: V2-STD (standaarden, vragenlijst 1.2, zes
  testgezinnen), V2-KERN (nieuwe rollen voor vaste kamers in de opslag), V2-BEELD (basisbeeld, masker, terugplakken,
  kamerstandaard) en V2-OPM (de boekvorm van Standaard V2).
- **OpenAI als tweede beeldmodel:** wat we weten staat in `docs/specs/04-externe-diensten.md`, hoofdstuk 10. Het komt
  alleen uit zoekresultaten en is dus onbevestigd. Er is niets aangeroepen en niets betaald.
