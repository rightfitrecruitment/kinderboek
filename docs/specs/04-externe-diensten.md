# Specificatie 04 — Externe diensten: beeldmodellen van Google ("Nano Banana") en Claude

Wat de engine moet weten om echte koppelingen (adapters) te bouwen voor (1) de beeldmodellen van Google en
(2) Claude voor schrijven, redactie en het beoordelen van beelden.

- **Soort document:** specificatie op basis van officiële documentatie, de officiële SDK-pakketten en proeven
  tegen een lokale nepserver. Dit is geen ontwerp van code en geen bewijs dat een model goede boeken maakt.
- **Gelezen en uitgevoerd op:** 18-12-2026. Waar in dit document "vandaag" staat, is 18-12-2026 bedoeld.
- **Wat is niet gedaan:** er is geen enkel model aangeroepen, er is geen API-sleutel gebruikt en er is niets
  betaald. Voor dit document is alleen dit bestand aan de repository toegevoegd. In de `.venv` van het project is
  niets geïnstalleerd.
- **Nagekeken:** op 18-12-2026 door een onafhankelijke controleur, die de bronnen zelf opnieuw heeft gelezen en
  de proeven in een eigen werkomgeving opnieuw heeft uitgevoerd. Wat daarbij is verbeterd staat in 0.4. Op
  19-12-2026 nog eens door een tweede onafhankelijke controleur: bronnen opnieuw opgehaald en naast het document
  gelegd, de proeven opnieuw uitgevoerd met `anthropic` 2.22.0 en 2.23.0. Wat daarbij is verbeterd staat in 0.5.
- **Voor wie:** de ontwerpers en bouwers van `src/kinderboek/services/` (de adapters) en de orchestrator.

**Inhoud**

| Hoofdstuk | Onderwerp | Vraag uit de opdracht |
|---|---|---|
| 0 | Leeswijzer: soorten zekerheid, markering, bronnen, en wat de twee controles hebben veranderd | — |
| 1 | In het kort, voor de eigenaar | — |
| 2 | De beeldmodellen van Google: modellen, API, verhoudingen en pixels, prijzen, sleutel en voorwaarden, één betaalde aanroep, watermerk; en de lijst "alleen te bevestigen op ai.google.dev" | A |
| 3 | Claude: modellen en prijzen, de aanroepen, stopredenen, verbruik, beelden beoordelen, het SDK-pakket, gegevens | B |
| 4 | De proeven met de nepserver: wat is uitgevoerd en wat het liet zien | B |
| 5 | Reservemodel en het vastleggen van modelwissels | C0 |
| 6 | Advies voor de adapters: pakketten, `pyproject.toml`, sleutels, testen, wat er mis kan gaan | C |
| 7 | De eerdere notities nagekeken | — |
| 8 | De werkafspraken voor Claude naast het geïnstalleerde pakket | — |
| 9 | Wat niet bewezen is en wat open staat | — |
| 10 | Aanvulling 26-12-2026: de beeldmodellen van OpenAI (Standaard V2) | — |
| Bijlage A en B | De werkmap en de nieuwe pakketten; het kleinste werkende voorbeeld | — |

## 0. Leeswijzer

### 0.1 Drie soorten zekerheid

| Soort | Wat het in dit document betekent |
|---|---|
| **Aangetoond** | Vandaag zelf uitgevoerd met de echte SDK-pakketten, lokaal, tegen een nepserver. Dit laat zien hoe de pakketten een verzoek opbouwen en hoe ze antwoorden en fouten verwerken. |
| **Gesimuleerd** | Elk antwoord in die proeven is een vast voorbeeldantwoord dat wij zelf hebben geschreven, in de vorm die de officiële documentatie beschrijft. Er is geen echt model bij betrokken. |
| **Onbewezen** | Alles over het echte gedrag van de diensten: de kwaliteit van beelden en teksten, of een kind herkenbaar en hetzelfde blijft over alle pagina's, hoe echte foutantwoorden eruitzien, wat er werkelijk op de factuur komt. |

Niets in dit document is een werkende koppeling met een model. De proeven bewijzen alleen het gedrag van de
SDK-pakketten.

### 0.2 Markering per feit

| Markering | Betekenis |
|---|---|
| **VERIFIED** | Vandaag zelf gelezen in een toegestane officiële bron (met vindplaats), of zelf uitgevoerd in een proef (PoC). |
| **UNVERIFIED (zoekfragment)** | Alleen gezien in een zoekresultaat. De pagina zelf kon niet worden geopend. De URL staat erbij. |
| **UNVERIFIED** | Nergens kunnen nalezen. |

### 0.3 Bronnen en afkortingen

Alle bronnen zijn geraadpleegd op 18-12-2026.

| Afkorting | Bron |
|---|---|
| [D] | Het officiële discovery-document van de Gemini API: `https://generativelanguage.googleapis.com/$discovery/rest?version=v1beta`, revisie `20261218`. Verwijzing = JSON-pad. Op 19-12-2026 opnieuw opgehaald: revisie `20261219`, op het revisieveld na gelijk. |
| [SDK-G] | Het PyPI-pakket `google-genai` 3.12.0 (uitgebracht 18-12-2026), geïnstalleerd in een eigen werkomgeving. Verwijzing = bestand en regel binnen `google/genai/`. |
| [GH-G] | `https://raw.githubusercontent.com/googleapis/python-genai/main/README.md` en `.../CHANGELOG.md`. Verwijzing = regelnummer. |
| [CB] | Het officiële cookbook: `https://raw.githubusercontent.com/google-gemini/cookbook/main/<pad>`. Verwijzing = notebook en celnummer (cellen geteld vanaf 0). `quickstarts/…` en `examples/…` zijn mappen in die repository. |
| [SDK-A] | Het PyPI-pakket `anthropic` 2.22.0, geïnstalleerd in dezelfde werkomgeving. Verwijzing = bestand en regel binnen `anthropic/`. Versie 2.23.0 (verschenen op 18-12-2026) is daarna ook geprobeerd, zie 3.6 en 4.1. |
| [SDK-A2] | Het PyPI-pakket `anthropic` 2.25.0, op 26-12-2026 opgehaald en alleen gelezen (alleen voor hoofdstuk 11). Verwijzing = bestand binnen `anthropic/`. |
| [SDK-O] | Het PyPI-pakket `openai` 3.76.1, op 26-12-2026 geïnstalleerd in een eigen map (alleen voor hoofdstuk 10). Verwijzing = bestand binnen `openai/`. |
| [DOC-A] | De officiële documentatie van Claude op `https://platform.claude.com/docs/en/…`. De pagina staat er steeds bij; de verwijzing is de naam van de pagina plus het kopje. De pagina `about-claude/models/overview` verwijst door naar `models/overview`; dat is dezelfde pagina. Aangehaalde zinnen zijn letterlijk, op één ding na: waar de pagina een gekrulde apostrof gebruikt (bijvoorbeeld in "isn't"), staat hier een rechte. Gelezen op 18-12-2026; op 19-12-2026 opnieuw opgehaald, en alle aangehaalde zinnen staan er nog. Op 19-12 is `build-with-claude/structured-outputs` opgesplitst: de grenzen van een schema staan sindsdien op `build-with-claude/structured-outputs/schema-rules` en de foutgevallen op `build-with-claude/structured-outputs/troubleshooting` (zie 3.2). |
| [SKILL] | De werkafspraken voor Claude: de skill-tekst `claude-api` zoals die in deze werkomgeving is meegeleverd. De hoofdtekst kwam als bericht binnen (zonder regelnummers); de bijbehorende bestanden staan in de map `claude-api/` (`python/claude-api/*.md`, `shared/*.md`). Verwijzing = bestand en regel, in versie 2.1.352. Op 19-12-2026 werd versie 2.1.353 meegeleverd; daarin staan enkele regels op een andere plek of zijn ze anders verwoord (zie 8.1). Dit is geen openbare bron; hoofdstuk 8 legt hem naast het geïnstalleerde pakket. |
| [PoC-…] | Een proef die vandaag is uitgevoerd, zie hoofdstuk 4. Antwoorden zijn gesimuleerd. |
| [PoC-CK 1-9] | Een aanvullende proef van de controleur, zie het eind van 4.4. Ook hier zijn de antwoorden gesimuleerd en is er geen verbinding gemaakt. |
| [PoC-O 1-22] | De proeven met het pakket van OpenAI van 26-12-2026, zie 10.2. Antwoorden zijn verzonnen, zonder netwerkverbinding. |
| [ZOEK] | Een zoekresultaat. Altijd UNVERIFIED (zoekfragment). |
| [REPO] | Een bestand in deze repository. De opdracht van de eigenaar staat in `docs/OPDRACHT-AUTONOME-PRODUCTIE-ENGINE.md` (hierna: de opdracht, met regelnummer). |

**Waarom zoveel over Google onbevestigd is.** De documentatiesites `ai.google.dev` en `cloud.google.com` zijn
vanuit deze werkomgeving niet bereikbaar. Eén poging om `https://ai.google.dev/gemini-api/docs/pricing` te openen
mislukte ("getaddrinfo ENOTFOUND ai.google.dev"); die poging is volgens afspraak niet herhaald. Prijzen, limieten,
voorwaarden en de status van modellen staan alleen op die sites. Paragraaf 2.8 is de lijst die de eigenaar één keer,
aan het eind van het project, kan laten bevestigen.

**Privacy.** Dit document bevat geen namen van echte personen, geen e-mailadressen en geen sleutels. De enige
"sleutel" die voorkomt is de verzonnen tekst `dummy-sleutel-niet-echt` uit de proeven.

### 0.4 Wat de onafhankelijke controle heeft veranderd

De controleur heeft de bronnen uit 0.3 zelf opnieuw opgehaald en gelezen, de genoemde regels in de twee
SDK-pakketten nagelopen, de rekensommen overgedaan en de proeven uit hoofdstuk 4 opnieuw uitgevoerd in een eigen
werkomgeving (met `anthropic` 2.22.0 en 2.23.0). De uitkomsten van de proeven waren gelijk aan die van de
schrijver. Dit is inhoudelijk verbeterd:

1. **De gekozen ingang is met het vlaggenschip niet bevestigd.** Geen enkele leesbare officiële bron laat
   `gemini-nano-banana-3` zien met `generate_content`. Dat staat nu als UNVERIFIED in 1, 2.1 en 2.2, met twee
   aanwijzingen dat het wel werkt, een controle vooraf en twee uitwijkroutes.
2. **De bestandssoort van het beeld.** De eerste versie zei dat die bij `generate_content` niet te kiezen is. Het
   veld bestaat wel (`generationConfig.responseFormat`), en volgens twee officiële bronnen komt een beeld zonder
   doorzichtige achtergrond standaard als JPEG terug, niet als PNG. Zie 2.2, "Het antwoord".
3. **Opschalen, doorzichtige achtergrond en maskers** bestaan als veld ook bij `generate_content`. De eerste
   versie zei dat ze alleen via de andere ingang bestaan. Ze zijn alleen voor de andere ingang beschreven en
   voorgedaan; of ze hier werken is UNVERIFIED (2.2, 2.3).
4. **Eisen van de eigenaar die als voorstel stonden.** "Betaalde aanroepen standaard uitgeschakeld" en
   "Maximale generatiepogingen: voorlopig drie, configureerbaar" komen uit de opdracht; ze staan nu met
   vindplaats in 2.2, 2.6, 5.1 en 6.3. De twee regels over het reservemodel staan nu letterlijk in hoofdstuk 5.
   Ook de verwisselbare adapter (6.1), het nameten van elk beeld (2.3) en de herkenbaarheid van nagemaakte
   uitvoer (6.4) hebben nu hun vindplaats in de opdracht.
5. **Foutklassen van `anthropic`.** Het pakket biedt 57 namen aan, waarvan 2 verouderde bijnamen: 55
   verschillende klassen (in 2.23.0: 58 namen, 56 klassen). `RequestTooLargeError` en `DeadlineExceededError` zijn
   die bijnamen, geen eigen klassen (5.2, 8.2).
6. **Drie kanttekeningen bij de indeling voor het reservemodel.** Status 409 staat bij Claude op de witte lijst,
   terwijl de officiële pagina 409 niet als storing beschrijft (5.2). Een kale `httpx2`-fout bij Claude deelt de
   code in als `permanent`, zonder het merk "mogelijk betaald" (5.2). En een reden die de adapter niet kent kan
   een nieuwe soort blokkade zijn (2.2, 5.1). De code in 5.9 is niet veranderd: die moet gelijk blijven aan wat
   is uitgevoerd. De kanttekeningen staan als open vraag in 9.6.
7. **Kleinere punten:** een regelnummer in het Google-pakket (157 in plaats van 156); de voorbehoud-zin bij de
   status 529; de naam `BLOCK_REASON_UNSPECIFIED` in het discovery-document tegenover `BLOCKED_REASON_UNSPECIFIED`
   in het pakket; `model_status` bestaat alleen bij de Developer API; de pixeltabel komt uit een voorbeeld voor de
   andere ingang; de bewaartermijn van een opgeslagen interactie; de grootte van een verzoek; de onduidelijke
   grens van een eigen maat in pixels; richtlijnen voor `max_tokens`; de fout bij een te ingewikkeld schema; of
   een weigering is afgerekend is niet uit het antwoord af te lezen; de parameter `fallbacks` staat ook op
   `beta.messages.stream`; het bewijs voor het watermerk komt van de andere ingang en van een PNG (2.7).
8. **Toegevoegd:** twee eigen proeven van de controleur ([PoC-CK], 4.4), de open vragen 17 tot en met 20 in 9.6,
   en punten voor de eerste echte proef in 9.4 (rij 1, 2 en 13).

Eén logboek van de schrijver is verouderd; dat staat in bijlage A.1.

### 0.5 Wat de tweede controle heeft veranderd (19-12-2026)

De tweede controleur heeft de bronnen op 19-12-2026 opnieuw opgehaald: het discovery-document, het
`google-genai`-pakket met README en CHANGELOG, de twaalf gebruikte bestanden uit het cookbook, de pagina's van
[DOC-A] en de gegevens op PyPI. Alle Engelse citaten zijn met een script in die bronnen teruggezocht, de regels
van de eigenaar in de opdracht. Acht proefscripts (de nepservers van beide pakketten, de indeling voor het
reservemodel, de voorbeelden uit 3.2, bijlage B en de twee proeven van de eerste controleur) zijn opnieuw
uitgevoerd in een eigen werkomgeving, met `anthropic` 2.22.0 en met 2.23.0, met het netwerk dicht: zelfde
uitkomsten als in de logboeken. Een eigen proef (gesimuleerd) gaf hetzelfde beeld als 5.2 en 5.4: een weigering
komt zonder uitzondering binnen en `message.model` toont het model uit het antwoord, ook als dat een ander is dan
gevraagd; de 429 van de maandgrens geeft na 3 verzoeken `exc.error_code = "enforced_spend_limit_reached"`; een
blokkade bij Google geeft geen uitzondering en wel `model_version`; een 429 bij Google met `attempts=1` geeft na 1
verzoek een `ClientError`. De code in 5.9 en in bijlage B is regel voor regel gelijk aan de uitgevoerde scripts,
en de uitvoer in bijlage B aan het logboek.

Veranderd:

1. **Vindplaatsen bij gestructureerde uitvoer.** De pagina `build-with-claude/structured-outputs` is op 19-12
   opgesplitst. De regels in 3.2 zijn ongewijzigd, maar staan nu op `.../schema-rules` en `.../troubleshooting`;
   de verwijzingen zijn aangepast. De lijst van wat een schema niet mag is aangevuld (`anyOf` naast `type`, een
   `$ref` naar buiten, `multipleOf`).
2. **De andere ingang bij Google** (2.2): in het antwoordtype kunnen alleen `status` en `errors` een mislukking
   melden. De oude zin wekte de indruk dat het type maar twee velden heeft.
3. **`MODEL_ARMOR` als `finish_reason`** staat alleen in het pakket, niet in [D] (5.4), net als bij
   `block_reason`.
4. **Aangevuld:** zonder verhouding kiest het model er zelf een op basis van de referentiebeelden (2.3); de SDK
   weigert in de gewone modus ook `prominent_people` en `image_output_options` (2.2); de stille herhaling van de
   asynchrone route met `aiohttp` (2.2).
5. **Data en versies:** "vandaag" betekent in dit document 18-12-2026; de versie van de skill-tekst staat erbij
   (2.1.352; op 19-12 kwam 2.1.353, zie 8.1); bij [D] en [DOC-A] staat wanneer ze opnieuw zijn opgehaald.

Nagelopen zonder fout: de model-id's, de 14 verhoudingen, de pixeltabel en alle rekensommen in 2.3 en 3.1
(resolutie, deel dat overblijft, kosten), de prijzen, limieten en grenzen van Claude op de pagina's van 19-12,
de meeste regelnummers in de twee pakketten, de velden in [D], de tellingen van de foutklassen (57 en 55; 58 en
56), de letterlijke regels van de eigenaar (de opdracht r. 479 en 480) en de vindplaatsen in de repository. Er
staan geen namen van echte personen, geen e-mailadressen, geen sleutels en geen adressen van Shopify in.

## 1. In het kort (voor de eigenaar)

1. **Een beeld van precies 2:1 bestaat niet.** De modellen kennen 14 vaste verhoudingen; 2:1 zit er niet bij. Het
   dichtst erbij is 16:9. Een spread wordt dus als 16:9 gemaakt en daarna bijgesneden: ongeveer 10% van de hoogte
   valt weg. De opdracht aan het model moet daar rekening mee houden (niets belangrijks tegen de boven- en
   onderrand). VERIFIED, zie 2.3.
2. **Voor 300 ppi op een spread is het formaat "4K" nodig.** 4K geeft 5440 × 3060 pixels: ongeveer 324 ppi op de
   spread met afloop. "2K" geeft ongeveer 162 ppi: boven het minimum van de drukker (150) maar ver onder het
   streefgetal (300). VERIFIED (pixelmaten uit het officiële voorbeeld; rekensom met de formule van de engine).
   Het voorbeeld gebruikt de andere ingang van de API dan de adapter (zie 2.2); de eerste echte proef moet de
   maten bevestigen.
3. **Eerste kandidaat voor de illustraties: `gemini-nano-banana-3`.** Google noemt dit het vlaggenschip; het
   accepteert tot 14 referentiebeelden. Het model uit de eerdere notities (`gemini-3-pro-image`) bestaat nog, maar
   staat niet meer in het actuele rijtje. Welk model de mooiste prentenboekbeelden maakt is onbewezen: dat kan
   alleen een echte, betaalde proef met fictieve kinderen laten zien. Let op: of dit model werkt via de ingang
   die de adapter gebruikt, staat in geen enkele leesbare bron (UNVERIFIED, zie 2.2). De adapter controleert dat
   vooraf, en er is een uitwijkroute.
4. **De prijzen van Google zijn niet bevestigd.** Volgens zoekresultaten kost een 4K-beeld ongeveer $0,11 (Nano
   Banana 3) of $0,24 (Pro). Reken er niet op voordat het op `ai.google.dev` is nagelezen.
5. **Geen van beide diensten kent een "idempotency key".** Als een verzoek halverwege wegvalt, is niet na te gaan
   of het toch is uitgevoerd en betaald. De engine mag dus nooit beloven dat er precies één keer is betaald. De
   engine telt elke poging zelf en zet het automatisch herhalen door het Google-pakket uit.
6. **Een blokkade is geen storing.** Bij beide diensten komt een weigering of veiligheidsblokkade binnen als een
   gewoon, geslaagd antwoord (HTTP 200) met een eigen veld erin. De adapter herkent dat veld en probeert het dan
   nooit op een ander model. Alleen echte storingen (geen verbinding, time-out, overbelasting, tijdelijke limiet)
   mogen naar een ingesteld reservemodel. Zie hoofdstuk 5.
7. **Het model dat werkelijk heeft geantwoord staat in het antwoord zelf** en wordt bij elke aanroep vastgelegd:
   bij Google het veld `modelVersion`, bij Claude het veld `model`.
8. **Claude: standaardmodel `claude-opus-5-5`** ($4 per miljoen tokens invoer, $20 per miljoen tokens uitvoer).
   Goedkoper: `claude-sonnet-5-5` ($2 / $10) en `claude-haiku-5-5` (vanaf $0,10 / $0,50). VERIFIED.
9. **Claude ziet een spread niet op drukresolutie.** Beelden groter dan 2576 pixels aan de lange kant worden
   verkleind voordat Claude ze bekijkt. Voor details moeten uitsneden worden meegestuurd. Of Claude betrouwbaar
   kan beoordelen of een getekend kind "hetzelfde kind" blijft, is onbewezen.
10. **Testen zonder internet werkt.** Beide SDK-pakketten zijn vandaag aangestuurd tegen een nepserver op de eigen
    machine: geslaagd antwoord, limiet (429), serverfout (500), weigering, geblokkeerd beeld. Daarmee kunnen de
    adapters volledig worden getest zonder één betaalde aanroep.
11. **Beelden van Google dragen een onzichtbaar watermerk en herkomstgegevens.** In een officieel voorbeeldbeeld
    staat letterlijk "Created by Google Generative AI." en "Applied imperceptible SynthID watermark." Een zichtbaar
    merkteken is in dat voorbeeld niet te zien. VERIFIED voor dat ene voorbeeld, zie 2.7.
12. **Instellingen op de machine kunnen een koppeling stil veranderen.** Beide SDK-pakketten lezen
    omgevingsvariabelen die het adres, de sleutel of zelfs de werking wijzigen (bij Google bestaat een variabele
    die opgenomen antwoorden laat afspelen in plaats van de dienst aan te roepen). De adapters leggen adres,
    sleutel en modus daarom uitdrukkelijk in de code vast. VERIFIED, zie 2.2, 3.6 en 6.3.
13. **Verwerking door Claude is niet tot Europa te beperken.** De standaard is wereldwijd; de enige andere keuze
    is de Verenigde Staten, en gegevens worden in de Verenigde Staten bewaard. Bij het standaardmodel worden
    opdrachten en antwoorden standaard niet bewaard. VERIFIED, zie 3.7. Voor Google is dit alles onbevestigd
    (2.5 en 2.8). Dit zijn feiten, geen juridisch advies.
14. **Eén ding voor het eind van het project:** toestemming om `ai.google.dev` te lezen, zodat de lijst in 2.8 in
    één keer kan worden bevestigd.
15. **Een beeld komt niet vanzelf als PNG terug.** Volgens de officiële bronnen levert het beeldmodel een beeld
    zonder doorzichtige achtergrond standaard als JPEG (een bestandssoort die bij het opslaan iets aan kwaliteit
    inlevert). PNG moet uitdrukkelijk worden gevraagd. Het veld daarvoor bestaat; of het bij de gekozen ingang
    werkt, moet de eerste echte proef laten zien. De adapter kan beide soorten lezen en nameten. Zie 2.2.
16. **Betaalde aanroepen staan standaard uit.** Dat is een eis uit de opdracht. De echte adapters starten alleen
    als een aparte schakelaar bewust is aangezet (6.3). Tests en demo's kosten zo nooit per ongeluk geld.

## 2. Deel A — De beeldmodellen van Google

### 2.1 Welke modellen bestaan er (A1)

De model-id's hieronder staan letterlijk in de modellijst van het officiële SDK-pakket
([SDK-G] `_gaos/types/interactions/model.py`, regels 45-66) en in de officiële voorbeelden.

| Model-id | Naam | Wat de bron erover zegt | Vindplaats | Status |
|---|---|---|---|---|
| `gemini-nano-banana-3` | Nano Banana 3 | "Flagship"; tot 8K; verwerkt tot 14 referentiebeelden; "requires a paid-tier API key" | [CB] `quickstarts/Get_Started_Nano_Banana.ipynb` cel 5, 6, 14, 45; [SDK-G] model.py:66 | id VERIFIED |
| `gemini-nano-banana-2.1` | Nano Banana 2.1 | 1K, 2K en 4K; tot 14 referentiebeelden | zelfde notebook cel 5, 14; model.py:64 | id VERIFIED |
| `gemini-3.1-flash-lite-image` | Nano Banana 2 Lite | snelste en goedkoopste; alleen 1K; ook op de gratis laag | zelfde notebook cel 5; [CB] `examples/Book_illustration.ipynb` cel 5; model.py:56 | id VERIFIED |
| `gemini-3-pro-image` | "Gemini 3 Pro Image" (Nano Banana Pro) | staat nog in de modellijst en in keuzelijsten van officiële voorbeelden, maar niet in het "active lineup" | model.py:58; [CB] `examples/Book_illustration.ipynb` cel 16; `quickstarts/Get_started.ipynb` cel 48; `quickstarts/Models.ipynb` cel 9 | id VERIFIED |
| `nano-banana-pro-preview` | "Gemini 3 Pro Image Preview" | alleen genoemd in de modellijst en in een oudere momentopname | model.py:60; `quickstarts/Models.ipynb` cel 9 | id VERIFIED; of het nog werkt UNVERIFIED |
| `gemini-3.1-flash-image` | "Gemini 3.1 Flash Image" (Nano Banana 2) | in de modellijst en in keuzelijsten | model.py:62 | id VERIFIED; bijnaam UNVERIFIED |
| `gemini-2.5-flash-image` | de eerste Nano Banana | "native image generation model, optimized for speed…"; ook op de gratis laag | model.py:45-46; [CB] `examples/Book_illustration.ipynb` cel 5 | id VERIFIED; bijnaam UNVERIFIED |

Het officiële startvoorbeeld noemt als "active Nano Banana lineup" alleen de eerste drie
([CB] `quickstarts/Get_Started_Nano_Banana.ipynb` cel 5). VERIFIED.

**Uitgavestatus en einddatums.** Die staan niet in de bronnen die hier te lezen zijn.

| Bewering | Vindplaats | Status |
|---|---|---|
| Nano Banana 3: "Launch stage: GA", uitgebracht op 8-12-2026 | [ZOEK] `https://docs.cloud.google.com/gemini/platform/models/gemini/nano-banana-3` | UNVERIFIED (zoekfragment) |
| `gemini-3-pro-image`: uitgebracht 28-5-2026; op de pagina van de Gemini API geen einddatum; op de Cloud-pagina "28 mei 2027 of later" | [ZOEK] `https://ai.google.dev/gemini-api/docs/deprecations`, `https://docs.cloud.google.com/gemini/platform/models/model-versions` | UNVERIFIED (zoekfragment) |
| `gemini-3-pro-image-preview` is op 25-6-2026 uitgezet | [ZOEK] `https://ai.google.dev/gemini-api/docs/deprecations` | UNVERIFIED (zoekfragment) |
| `gemini-2.5-flash-image`: einddatum 2-10-2026 volgens de ene pagina, verlengd tot 15-3-2027 volgens de andere | [ZOEK] zelfde twee pagina's | UNVERIFIED (zoekfragment); de bronnen spreken elkaar tegen |

**De dienst vertelt het zelf.** Elk antwoord van `generateContent` kan een veld `modelStatus` bevatten met de fase
van het model (`PREVIEW`, `STABLE`, `LEGACY`, `DEPRECATED`, `RETIRED`, …) en een `retirementTime`
([D] `schemas/GenerateContentResponse/properties/modelStatus`, `schemas/ModelStatus`). VERIFIED dat het veld
bestaat; gesimuleerd uitgelezen in [PoC-G 1]. De adapter legt dit veld vast en waarschuwt bij alles behalve
`STABLE`. Of de dienst het veld altijd vult is UNVERIFIED. Het veld bestaat alleen bij de Gemini Developer API
(de toegang die de adapter gebruikt, zie 2.5), niet bij de Cloud-variant: het pakket zegt bij dit gegeven "This
data type is not supported in Gemini platform." ([SDK-G] `types.py`, de beschrijving bij `ModelStatus`; "Gemini
platform" is de nieuwe naam van Vertex AI, [GH-G] README r. 31). VERIFIED.

**Advies.** Eerste kandidaat voor "de mooiste illustratie met meerdere referentiebeelden":
`gemini-nano-banana-3`. Redenen, alle VERIFIED in [CB]: het is het officiële vlaggenschip, het levert de hoogste
resolutie, en het verwerkt tot 14 referentiebeelden waarvan tot 4 "consistent characters". Kandidaat-reservemodel
bij een storing: `gemini-nano-banana-2.1` (zelfde familie, tot 4K, tot 14 referentiebeelden). Beide id's zijn
instellingen, geen vaste waarden in de code. Dat de eerdere notities uitgingen van `gemini-3-pro-image` als beste
model is niet bevestigd en waarschijnlijk verouderd. **Welk model de beste prentenboekbeelden maakt is onbewezen.**

**Voorbehoud bij dit advies (toegevoegd door de controleur).** Alles wat [CB] over `gemini-nano-banana-3` zegt,
gaat over de ingang `client.interactions.create`. De adapter gebruikt de andere ingang, `generate_content` (de
keuze en de redenen staan in 2.2). Geen enkele bron die hier te lezen is, laat `gemini-nano-banana-3` zien met
`generate_content`: het enige officiële voorbeeld van een beeld via `generate_content` gebruikt
`gemini-nano-banana-2.1` ([GH-G] README r. 746). Of het vlaggenschip via `generate_content` werkt is dus
UNVERIFIED tot de eerste echte proef. Er zijn twee aanwijzingen dat het werkt, maar geen van beide is bewijs:

- Het discovery-document kent bij `generateContent` velden voor opschalen, een doorzichtige achtergrond en
  maskers ([D] `schemas/ImageConfig`, `schemas/ImageMetadata`). Volgens het cookbook kan alleen Nano Banana 3 die
  drie dingen ("requires Nano Banana 3; not supported on 2nd-generation Nano Banana models", [CB] Nano
  Banana-notebook cel 20, 28, 48).
- Een zoekfragment over de Cloud-documentatie spreekt bij de nieuwere modellen van referentiebeelden "in a
  generateContent input" (UNVERIFIED (zoekfragment), zie 2.2 onder "Referentiebeelden").

Daarom:

- **Controle vooraf.** Voor de eerste betaalde aanroep vraagt de adapter de gegevens van het model op met
  `client.models.get(model=…)` en controleert of `generateContent` in `supported_actions` staat (in het
  discovery-document heet dat veld `supportedGenerationMethods`, [D] `schemas/Model`). Dat is geen aanroep van het
  beeldmodel, maar er is wel een sleutel voor nodig; het hoort dus bij de eerste echte proef (9.4). Het pakket
  stuurt daarvoor `GET /v1beta/models/gemini-nano-banana-3` ([PoC-CK 7], gesimuleerd). Of Google voor deze
  opvraging iets rekent is UNVERIFIED.
- **Uitwijkroute 1:** `gemini-nano-banana-2.1` via `generate_content`, de combinatie die het officiële voorbeeld
  toont (tot 4K, tot 14 referentiebeelden).
- **Uitwijkroute 2:** de ingang `client.interactions.create`, achter dezelfde eigen interface van de adapter. Die
  ingang mist een gedocumenteerd veld voor een blokkade en voor de modelversie (2.2); dat moet dan eerst met een
  echte proef worden uitgezocht.

Welke uitwijkroute de voorkeur heeft is een open vraag voor het ontwerp (9.6, nummer 20).

### 2.2 De API: twee ingangen, één keuze (A2)

Het SDK-pakket biedt twee manieren om een beeld te laten maken.

| | `client.models.generate_content(...)` | `client.interactions.create(...)` | Vindplaats | Status |
|---|---|---|---|---|
| Hoe Google het noemt | "the legacy API and remains fully supported" | "Use the Interactions API for new code" | [GH-G] README r. 19-24, 727 | VERIFIED |
| Verzoek | `POST /v1beta/models/{model}:generateContent` | `POST /v1beta/interactions` | [D] `resources/models/methods/generateContent`; [PoC-G 1b, 7] | VERIFIED |
| Staat in het discovery-document | ja | nee. Er staat wel een onderdeel `interactions`, maar daarin staan alleen twee methodes voor tijdelijke toegangscodes (`auth_tokens`: `create` en `delete`), niet het maken of opvragen van een interactie. Deze ingang is dus alleen in de SDK en de voorbeelden na te lezen | [D] `resources/interactions` | VERIFIED |
| Getoond in een officieel voorbeeld met `gemini-nano-banana-3` | **nee.** Het enige leesbare voorbeeld van een beeld via deze ingang gebruikt `gemini-nano-banana-2.1` | ja: alle beeldvoorbeelden in het cookbook gebruiken deze ingang | [GH-G] README r. 740-760; [CB] Nano Banana-notebook cel 5 | VERIFIED (dat het voorbeeld ontbreekt); of het vlaggenschip via `generate_content` werkt UNVERIFIED |
| Bewaren bij Google | veld `store` per verzoek ("logging behavior") | standaard `store=True`; met `store=False` "nothing is stored on the server". Een opgeslagen gesprek blijft volgens het cookbook 24 uur na de laatste interactie bewaard | [D] `schemas/GenerateContentRequest/properties/store`; [CB] `quickstarts/Get_started.ipynb` cel 49, 62; [GH-G] README r. 180 | VERIFIED. Zoekfragmenten noemen andere termijnen (55 dagen betaald, 1 dag gratis; bij Cloud 7 dagen): UNVERIFIED (zoekfragment), de bronnen spreken elkaar tegen |
| Blokkade zichtbaar als | `promptFeedback.blockReason` en `candidates[].finishReason` | niet beschreven; in het antwoordtype kunnen alleen `status` en `errors` een mislukking melden, en een veld voor een blokkade of een veiligheidsreden ontbreekt | [D] `schemas/PromptFeedback`, `schemas/Candidate`; [SDK-G] `_gaos/types/interactions/interaction.py:268` e.v. | VERIFIED (dat het veld ontbreekt); hoe een blokkade er daar uitziet UNVERIFIED |
| Welk model heeft geantwoord | `modelVersion`, `responseId`, `modelStatus` | alleen `model` en `id`; geen versieveld | [D] `schemas/GenerateContentResponse`; [PoC-G 1, 7] | VERIFIED |
| Herhaalt de SDK zelf | nee, standaard precies 1 poging. Dat geldt voor de gewone route via `httpx2`. Met het extra pakket `aiohttp` (`google-genai[aiohttp]`) probeert de asynchrone aanroep bij een verbindingsfout één keer stil opnieuw, tenzij `retry_options` is gezet ([SDK-G] `_api_client.py:2213-2223`, nagelezen, niet uitgevoerd). Het voorstel in 6.2 neemt `aiohttp` niet op, en de aanbevolen instelling (`HttpRetryOptions(attempts=1)`) zet `retry_options` | ja, standaard 5 pogingen (408, 409, 429, 5xx en verbindingsfouten) | [SDK-G] `_api_client.py:781-794, 812-813`, `_gaos/google_genai.py:202-246`, `_gaos/interactions.py:588`; [PoC-G 3, 7b] | VERIFIED |
| Time-out | `HttpOptions.timeout` in **milliseconden**; standaard geen time-out | per aanroep `timeout=` in **seconden** | [SDK-G] `_api_client.py:384-394, 1731-1732`; [PoC-G 5], [PoC-GX G] | VERIFIED |
| Foutklassen | openbaar: `google.genai.errors.APIError` (`ClientError`, `ServerError`); time-out en geen verbinding komen als kale `httpx2`-fouten | eigen klassen in `google.genai._interactions_errors`; het bestand zegt zelf "Private error classes… Not part of the public `google.genai.errors` surface" | [SDK-G] `errors.py:56, 308, 313`, `_interactions_errors.py:16-22`; [PoC-G 3-5, 7b] | VERIFIED |
| Bestandssoort van het beeld kiezen | Het veld bestaat in de API: `generationConfig.responseFormat.image.mimeType` (`IMAGE_PNG` of `IMAGE_JPEG`). De SDK heeft er in deze modus geen eigen veld voor (`ImageConfig.output_mime_type` geeft een `ValueError`), maar stuurt het veld wel mee via `HttpOptions.extra_body`. Of de dienst het bij deze ingang aanneemt is UNVERIFIED | `response_format={"type": "image", "mime_type": "image/png", …}` | [D] `schemas/GenerationConfig/properties/responseFormat`, `schemas/ImageResponseFormat`; [SDK-G] `models.py:2626-2631`; [PoC-GX C]; [PoC-CK 5, 6]; [CB] Nano Banana-notebook cel 20, 27 | veld VERIFIED; werking bij `generate_content` UNVERIFIED |
| Formaat 8K | [D] noemt `512`, `1K`, `2K`, `4K`. De veldbeschrijving in de SDK noemt ook `8K`. De SDK controleert de waarde niet en stuurt `"8K"` gewoon mee. Of de dienst het aanneemt is UNVERIFIED | ja, voor Nano Banana 3, alleen op `v1beta` | [D] `schemas/ImageConfig/properties/imageSize`; [SDK-G] `types.py:6293-6299`; [PoC-CK 4]; [CB] zelfde notebook cel 12, 26 | VERIFIED (wat de bronnen noemen); werking bij `generate_content` UNVERIFIED |
| Opschalen, doorzichtige achtergrond, maskers | De velden bestaan: `imageConfig.task` (`UPSCALE`), `imageConfig.background` (`AUTO`, `TRANSPARENT`, `OPAQUE`) en `parts[].imageMetadata.referenceType` (`BASE_IMAGE`, `MASK`). In de SDK sinds versie 3.8.0; de SDK stuurt ze mee. Geen voorbeeld of uitleg voor deze ingang | beschreven en voorgedaan (alleen op `v1beta`) | [D] `schemas/ImageConfig`, `schemas/ImageMetadata`; [GH-G] CHANGELOG r. 89; [PoC-CK 1-3]; [CB] zelfde notebook cel 12, 20, 28, 48 | velden VERIFIED; werking bij `generate_content` UNVERIFIED |
| Status later opvragen | bestaat niet | `client.interactions.get(id=…)` → `GET /v1beta/interactions/{id}`, alleen als de interactie is opgeslagen | [D] lijst van methodes; [PoC-GX J] | VERIFIED |

**Keuze voor de eerste adapter: `generate_content` op API-versie `v1beta`.** Redenen:

1. Alleen deze ingang heeft gedocumenteerde velden voor een blokkade (`blockReason`, `finishReason`) en voor het
   model dat werkelijk antwoordde (`modelVersion`). De eigenaar eist beide. VERIFIED in [D].
2. De ingang houdt geen gesprek bij: elke aanroep staat op zichzelf. Dat past bij herhaalbare productie en bij
   privacy: referentiebeelden gaan elke keer expliciet mee en er is geen gesprek bij Google waar de engine van
   afhangt. (Wat Google van één losse aanroep vastlegt is een andere vraag; zie het veld `store` hieronder.)
3. De SDK herhaalt hier niets uit zichzelf. De engine houdt dus zelf de telling van betaalde pogingen.
4. De foutklassen zijn openbaar. Bij de andere ingang zijn ze volgens de SDK zelf privé.

Risico's van deze keuze, eerlijk benoemd:

- **Het grootste risico: het vlaggenschip is op deze ingang niet bevestigd.** Geen leesbare officiële bron toont
  `gemini-nano-banana-3` met `generate_content` (zie de tabel hierboven en 2.1). De controle vooraf en de twee
  uitwijkroutes staan in 2.1.
- Google noemt de ingang "legacy".
- Nieuwe functies (8K, direct opschalen, doorzichtige achtergrond, maskers, de bestandssoort kiezen) zijn alleen
  voor de andere ingang beschreven en voorgedaan. De velden bestaan ook hier, maar of ze hier werken is
  UNVERIFIED. De eerste adapter gebruikt ze niet, op één mogelijke uitzondering na: het vragen om PNG (zie "Het
  antwoord" hieronder en 9.6, nummer 19).
- `v1beta` is een bèta-versie.

De adapter krijgt daarom een smalle eigen interface, zodat de ingang later te wisselen is zonder de rest van de
engine te raken. Het SDK-pakket kiest zonder instelling versie `v1`
([SDK-G] `_api_client.py:157, 1323-1329`; [GH-G] README r. 29-38); of `v1` dezelfde beeldvelden kent is
UNVERIFIED, omdat alleen het discovery-document van `v1beta` gelezen mocht worden. De adapter zet de versie dus
uitdrukkelijk op `v1beta`.

#### De aanroep (genereren en bewerken met referentiebeelden)

Dit voorbeeld is in deze vorm uitgevoerd tegen de nepserver ([PoC-DOC]). De afwijkingen daar: het adres wees
naar de nepserver, de sleutel was een verzonnen waarde, en in de time-outproef stond de time-out korter. VERIFIED
als aanroepvorm van het SDK-pakket; het antwoord was gesimuleerd. Twee dingen bewijst dit voorbeeld dus niet: dat
de echte dienst dit model op deze ingang aanneemt (2.1), en welke bestandssoort er terugkomt (zie "Het
antwoord").

```python
import os
from google import genai
from google.genai import types
from google.genai.client import DebugConfig

client = genai.Client(                      # bewaar dit object in een variabele, zie de valkuilen hieronder
    api_key=os.environ["GEMINI_API_KEY"],
    vertexai=False,                         # anders kan een omgevingsvariabele de modus stil omzetten
    debug_config=DebugConfig(client_mode=None, replays_directory=None, replay_id=None),
    http_options=types.HttpOptions(
        base_url="https://generativelanguage.googleapis.com/",   # vast adres, niet uit de omgeving
        api_version="v1beta",
        timeout=300_000,                    # milliseconden
        retry_options=types.HttpRetryOptions(attempts=1),   # de engine telt zelf de pogingen
    ),
)

response = client.models.generate_content(
    model="gemini-nano-banana-3",
    contents=[
        types.Part.from_bytes(data=reference_png, mime_type="image/png"),   # referentiebeeld 1
        types.Part.from_bytes(data=style_png, mime_type="image/png"),       # referentiebeeld 2
        "…de beeldopdracht…",
    ],
    config=types.GenerateContentConfig(
        response_modalities=["IMAGE"],
        image_config=types.ImageConfig(aspect_ratio="16:9", image_size="4K"),
        store=False,
    ),
)
```

Een beeld **bewerken** is dezelfde aanroep: het te bewerken beeld gaat mee als invoer, met de instructie als tekst
([D] `schemas/Content`, `schemas/Part`; [CB] Nano Banana-notebook cel 46). VERIFIED als vorm.

Wat hierbij over de lijn gaat ([PoC-G 1b], [PoC-DOC]; VERIFIED):

| Onderdeel | Waarde |
|---|---|
| Methode en pad | `POST /v1beta/models/gemini-nano-banana-3:generateContent` |
| Sleutel | kop `x-goog-api-key`; niet in de URL; geen `Authorization`-kop |
| Kop `X-Server-Timeout` | `300` (de time-out in seconden, door de SDK toegevoegd) |
| Body | `contents`, `generationConfig`, `store` (en `systemInstruction` als die is meegegeven) |
| `generationConfig` | `{"responseModalities": ["IMAGE"], "imageConfig": {"aspectRatio": "16:9", "imageSize": "4K"}}` |
| Referentiebeeld | een `inlineData`-deel met het beeld als base64 en het MIME-type |
| Idempotency-kop | niet aanwezig |

#### Verzoekvelden

| Veld (Python → JSON) | Betekenis | Vindplaats | Status |
|---|---|---|---|
| `contents` → `contents[].parts[]` | Tekst (`text`) en beelden (`inlineData` met `data` en `mimeType`). Beeldsoorten: png, jpeg, webp, heic, heif, gif, avif. | [D] `schemas/Part`, `schemas/Blob/properties/mimeType` | VERIFIED |
| `response_modalities` → `generationConfig.responseModalities` | `TEXT`, `IMAGE`, `AUDIO`. Voor alleen een beeld: `["IMAGE"]`. Past de gevraagde combinatie niet bij het model, dan komt er een fout: "If the requested modalities do not match any of the supported combinations, an error will be returned." | [D] `schemas/GenerationConfig/properties/responseModalities`; [GH-G] README r. 746-758 | VERIFIED; welke combinaties elk model aanneemt UNVERIFIED |
| `image_config.aspect_ratio` → `imageConfig.aspectRatio` | Een van de 14 verhoudingen, zie 2.3. De SDK controleert de waarde niet: `"2:1"` wordt gewoon verstuurd. Volgens een zoekfragment weigert de dienst een verhouding buiten de lijst met HTTP 400, en ook een eigen maat samen met een verhouding. | [D] `schemas/ImageConfig`; [PoC-GX B]; [ZOEK] `https://docs.cloud.google.com/gemini/platform/models/capabilities/gemini-image-generation-limitations` | VERIFIED (veld en gedrag van de SDK); de HTTP 400 is UNVERIFIED (zoekfragment) |
| `image_config.image_size` → `imageConfig.imageSize` | `512`, `1K`, `2K`, `4K`. Zonder waarde: `1K`. Hoofdletter K. De veldbeschrijving in de SDK noemt ook `8K`. Kent het model een instelling niet, dan komt er volgens [D] een fout: "An error will be returned if this field is set for models that don't support these config options." | [D] `schemas/ImageConfig/properties/imageSize`, `schemas/GenerationConfig/properties/imageConfig`; [SDK-G] `types.py:6293-6299`; [CB] Nano Banana-notebook cel 26 | VERIFIED; welke waarden elk model aanneemt UNVERIFIED |
| `image_config.image_size` als `"<breedte>x<hoogte>"` | Eigen maat in pixels; "depend on the model"; niet samen met `aspect_ratio`. | [SDK-G] `types.py:6286-6299`; [PoC-GX A] | veld VERIFIED; welke maten een model aanneemt UNVERIFIED |
| `image_config.background` → `imageConfig.background` | `AUTO` (ook de standaard als het veld ontbreekt), `TRANSPARENT`, `OPAQUE`. Bepaalt mee welke bestandssoort terugkomt, zie "Het antwoord". | [D] `schemas/ImageConfig/properties/background`; [PoC-CK 2] | veld VERIFIED; werking bij deze ingang UNVERIFIED |
| `generationConfig.responseFormat.image.mimeType` (geen eigen veld in de SDK; mee te sturen met `HttpOptions(extra_body=…)`) | `IMAGE_PNG` of `IMAGE_JPEG`: de gevraagde bestandssoort van het beeld. | [D] `schemas/ImageResponseFormat/properties/mimeType`; [PoC-CK 5, 6] | veld VERIFIED; werking bij deze ingang UNVERIFIED |
| `image_config.task` → `imageConfig.task` | `UPSCALE`: "Upscales the input images to `image_size` without changing their content. Returns one image per input image, in input order." Ook `SVG_LAYERING`. | [D] `schemas/ImageConfig/properties/task`; [PoC-CK 1] | veld VERIFIED; werking bij deze ingang UNVERIFIED. De eerste adapter gebruikt dit niet. |
| `Part(image_metadata=…)` → `parts[].imageMetadata.referenceType` | `BASE_IMAGE` (het beeld dat bewerkt wordt) of `MASK` (wit = te bewerken gebied; zelfde maat als het beeld). | [D] `schemas/ImageMetadata`; [PoC-CK 3] | veld VERIFIED; werking bij deze ingang UNVERIFIED. De eerste adapter gebruikt dit niet. |
| `system_instruction` → `systemInstruction` | Vaste aanwijzingen (stijl, regels). | [D] `schemas/GenerateContentRequest`; [PoC-G 1b] | VERIFIED |
| `store` → `store` | "Configures the logging behavior for a given request." | [D] `schemas/GenerateContentRequest/properties/store`; [PoC-GS] | veld VERIFIED; wat Google daarna precies bewaart UNVERIFIED |
| `seed` → `generationConfig.seed` | "best effort" hetzelfde antwoord bij hetzelfde getal. | [SDK-G] veldbeschrijving; [PoC-GS] | veld VERIFIED; of het bij beelden iets doet UNVERIFIED |
| `safety_settings` | Drempels per categorie. Bescherming tegen onder meer inhoud die kinderen in gevaar brengt staat altijd aan en is niet te wijzigen; de extra filters staan standaard uit. | [D] `schemas/SafetySetting`; [CB] `quickstarts/Safety.ipynb` cel 4, 6 | VERIFIED. De engine laat dit veld weg: filters worden nooit verruimd. |
| `service_tier` → `serviceTier` | `standard`, `flex`, `priority`. | [D] `schemas/GenerateContentRequest/properties/serviceTier`; [PoC-GS] | veld VERIFIED; of beeldmodellen `flex` aannemen UNVERIFIED |
| `person_generation`, `output_mime_type`, `output_compression_quality` | Bestaan alleen in de Cloud-modus. In de gewone modus geeft de SDK een `ValueError` vóór het verzenden. Dezelfde controle staat er ook voor `prominent_people` en `image_output_options`. | [SDK-G] `models.py:2614-2643`; [PoC-GX C] | VERIFIED voor de eerste drie (uitgevoerd); voor de laatste twee alleen in de code nagelezen |

#### Referentiebeelden

| Feit | Vindplaats | Status |
|---|---|---|
| Tot 14 referentiebeelden per verzoek; daarvan tot 10 voorwerpen en tot 4 "consistent characters", bij Nano Banana 3 en 2.1 | [CB] Nano Banana-notebook cel 45 | VERIFIED |
| Het officiële voorbeeld "boek illustreren" werkt zo: eerst portretten van de personages maken; daarna elke scène in een losse aanroep met alleen de passende portretten als referentie | [CB] `examples/Book_illustration.ipynb` cel 38, 41 | VERIFIED (als werkwijze; kwaliteit onbewezen) |
| `gemini-3-pro-image`: 6 voorwerpen + 5 personages + 3 stijlbeelden; `gemini-2.5-flash-image`: hooguit 3 beelden | [ZOEK] `https://docs.cloud.google.com/gemini/platform/models/capabilities/gemini-image-generation-limitations` | UNVERIFIED (zoekfragment) |
| Grootte van een verzoek met ingesloten beelden. Het zoekfragment noemt: bij Cloud 256 MB per ingesloten bijlage in `generateContent`; 15 MiB voor een bestand via een openbare URL; en 20 MB voor een verzoek aan de Batch API (dus niet voor een losse aanroep). Het fragment zegt zelf dat de bronnen het niet eens zijn | [ZOEK] zelfde zoekresultaat (genoemde pagina's: de pagina hierboven en `https://ai.google.dev/gemini-api/docs/batch-api`) | UNVERIFIED (zoekfragment); in [D] staat geen limiet |
| De Cloud-documentatie noemt 14 een "recommended maximum" van referentiebeelden "in a generateContent input" bij de nieuwere modellen | [ZOEK] zelfde pagina | UNVERIFIED (zoekfragment). Een aanwijzing dat ook de nieuwste modellen via `generateContent` werken; het gaat over de Cloud-variant en is geen bewijs (zie 2.1) |
| Via de Files API: bestanden tot 2 GB, 20 GB per project, na 2 dagen verwijderd | [CB] `quickstarts/File_API.ipynb` cel 3, 10 | VERIFIED |

Gevolg voor de engine: stuur referentiebeelden als verkleinde kopie mee in het verzoek zelf, niet via de Files
API (die bewaart bestanden twee dagen bij Google). De limiet op de grootte van een verzoek is onbevestigd; de
adapter begrenst daarom zelf het aantal en de grootte en meldt een overschrijding vóór het verzenden.

#### Het antwoord

| Veld (Python) | Betekenis | Vindplaats | Status |
|---|---|---|---|
| `response.candidates[0].content.parts[]` | De delen van het antwoord. Een beeld zit in `part.inline_data` (`data` als `bytes`, al gedecodeerd; `mime_type`). Tekst zit in `part.text`. Delen met `part.thought == True` zijn denkstappen en tellen niet mee. | [D] `schemas/Part`; [PoC-G 1] | VERIFIED (gesimuleerd) |
| `response.candidates[0].finish_reason` | Waarom het model stopte, zie de tabel hieronder. | [D] `schemas/Candidate/properties/finishReason` | VERIFIED |
| `response.candidates[0].finish_message` | Toelichting bij de reden (kan ontbreken). | [GH-G] CHANGELOG r. 97; [PoC-G 2b] | VERIFIED |
| `response.prompt_feedback.block_reason` | Gevuld als de opdracht zelf is geblokkeerd. Er zijn dan geen `candidates`. | [D] `schemas/PromptFeedback`, beschrijving van `schemas/GenerateContentResponse` | VERIFIED |
| `response.model_version` | "The model version used to generate the response." | [D] `schemas/GenerateContentResponse/properties/modelVersion` | VERIFIED |
| `response.response_id` | "response_id is used to identify each response." | [D] `…/responseId` | VERIFIED |
| `response.model_status` | Fase van het model en eventuele einddatum. | [D] `schemas/ModelStatus` | VERIFIED |
| `response.usage_metadata` | `prompt_token_count`, `candidates_token_count`, `thoughts_token_count`, `total_token_count`, en per soort (`TEXT`, `IMAGE`) in `candidates_tokens_details`. | [D] `schemas/UsageMetadata`; [PoC-G 1] | VERIFIED |

**Welke bestandssoort komt er terug? Niet vanzelf PNG.** (Dit stuk is door de controleur herschreven; de eerste
versie zei dat de bestandssoort bij deze ingang niet te kiezen is.)

| Feit | Vindplaats | Status |
|---|---|---|
| Is er geen bestandssoort gevraagd, dan geldt: "transparent images are returned as `image/png` and opaque images as `image/jpeg`" | [D] `schemas/ImageConfig/properties/background` (de beschrijving van `AUTO`) | VERIFIED |
| Het cookbook zegt hetzelfde, voor de andere ingang: standaard `image/png` (doorzichtig) of `image/jpeg` (niet doorzichtig) | [CB] Nano Banana-notebook cel 20 | VERIFIED |
| Eén officieel voorbeeld zonder gevraagde bestandssoort leverde toch een PNG op (andere ingang, `gemini-nano-banana-3`, een beeld zonder doorzichtige achtergrond) | [CB] `quickstarts/Get_started.ipynb` cel 48; het bestand is nagemeten, zie 2.7 | VERIFIED. De bronnen zijn dus niet eenduidig |
| De bestandssoort heeft een eigen veld: `generationConfig.responseFormat.image.mimeType`, met `IMAGE_PNG` of `IMAGE_JPEG` | [D] `schemas/GenerationConfig/properties/responseFormat`, `schemas/ImageResponseFormat` | VERIFIED |
| De SDK heeft daar in deze modus geen eigen veld voor: `GenerateContentConfig` kent geen `response_format`, en `ImageConfig.output_mime_type` geeft een `ValueError`. Met `http_options=types.HttpOptions(extra_body={"generationConfig": {"responseFormat": {"image": {"mimeType": "IMAGE_PNG"}}}})` in de `config` van de aanroep komt het veld wel in het verzoek, naast de andere instellingen. Adres, versie, sleutel en time-out van de client blijven daarbij gelden | [PoC-GX C]; [PoC-CK 5, 6, 8] | VERIFIED (alleen dat de SDK het zo verstuurt). Of de dienst het veld bij `generateContent` aanneemt is UNVERIFIED |

Regels voor de adapter:

- De adapter gaat er nooit van uit dat er een PNG terugkomt. Hij leest het MIME-type uit het antwoord, bepaalt de
  bestandssoort zelf aan de eerste bytes van het bestand (PNG begint met `89 50 4E 47 0D 0A 1A 0A`, JPEG met
  `FF D8 FF`) en legt beide vast.
- De adapter kan PNG en JPEG allebei lezen en nameten (breedte en hoogte in pixels).
- Het beeld wordt bewaard zoals het is binnengekomen, byte voor byte, met zijn hash. Het wordt niet stil omgezet
  naar een andere bestandssoort ([REPO] `CLAUDE.md`: "Niets wordt stilletjes vervangen").
- JPEG slaat op met verlies; PNG niet. Voor druk is PNG dus de veilige keuze, als de dienst het levert.
- **Voorstel van de controleur:** spreken het MIME-type en de eerste bytes elkaar tegen, of is het bestand geen
  PNG en geen JPEG, dan is het antwoord niet geslaagd (uitkomst "geen beeld", zie hieronder).
- Of de adapter om PNG vraagt (via `extra_body`) of JPEG aanvaardt, is een open vraag voor het ontwerp (9.6,
  nummer 19). Die is pas te beantwoorden na de eerste echte proef (9.4): die moet laten zien wat er standaard
  terugkomt, of het veld wordt aangenomen, en hoe groot een 4K-beeld als PNG is.

#### Blokkades, lege antwoorden en redenen om te stoppen

Belangrijk: al deze gevallen komen binnen als **HTTP 200 zonder uitzondering**. In de proef zijn `response.parts`
en `response.text` dan `None` ([PoC-G 2a-2e]). De adapter moet de velden dus zelf lezen.

| Wat er binnenkomt | Betekenis volgens [D] | Soort uitkomst |
|---|---|---|
| `prompt_feedback.block_reason` is gevuld, met welke waarde dan ook. [D] noemt `SAFETY`, `PROHIBITED_CONTENT`, `BLOCKLIST`, `IMAGE_SAFETY`, `OTHER` en de lege waarde `BLOCK_REASON_UNSPECIFIED`. De SDK noemt die lege waarde `BLOCKED_REASON_UNSPECIFIED` en kent ook `JAILBREAK` en `MODEL_ARMOR` | de opdracht is geblokkeerd; er zijn geen `candidates` ("If set, the prompt was blocked and no candidates are returned.") | **blokkade** |
| `finish_reason` = `SAFETY`, `IMAGE_SAFETY` | "flagged for safety reasons" / "generated images contain safety violations" | **blokkade** |
| `finish_reason` = `PROHIBITED_CONTENT`, `IMAGE_PROHIBITED_CONTENT`, `BLOCKLIST`, `SPII` | verboden inhoud, verboden termen, gevoelige persoonsgegevens | **blokkade** |
| `finish_reason` = `RECITATION`, `IMAGE_RECITATION` | te letterlijke overname van bestaand werk | **blokkade** |
| `finish_reason` = `ESCALATION`, `PUP_LIMITED_DISABLED` | gefilterd door een escalatieregel; account beperkt of uitgezet wegens overtreding van het gebruiksbeleid | **blokkade**; bij de tweede: alles stoppen en een mens waarschuwen |
| `finish_reason` = `NO_IMAGE` | "The model was expected to generate an image, but none was generated." | **geen beeld** |
| `finish_reason` = `IMAGE_OTHER`, `OTHER`, `MALFORMED_RESPONSE`, `LANGUAGE`, `MAX_TOKENS` | overige redenen | **geen beeld** |
| `finish_reason` = `STOP` maar alleen tekst, geen beeld | het model schrijft terug in plaats van te tekenen (volgens [ZOEK] vaak een weigering in woorden) | **geen beeld** |
| een reden die de SDK niet kent | de SDK geeft de onbekende naam door zonder fout ([PoC-G 2e]) | **geen beeld** |
| `finish_reason` = `STOP` en precies één beeld | geslaagd | **beeld** |

Regels voor de adapter (zie ook hoofdstuk 5):

- **Blokkade:** nooit op een ander model proberen, en ook niet stil opnieuw op hetzelfde model. Vastleggen met de
  reden en aan een mens voorleggen.
- **Geen beeld:** dit is geen storing. Het telt als een mislukte poging binnen het maximum aantal pogingen op
  hetzelfde model; nooit een reden om van model te wisselen. Dat maximum komt uit de opdracht: "Maximale
  generatiepogingen: voorlopig drie, configureerbaar." ([REPO] de opdracht r. 74). Het is dus een instelling, geen
  vast getal in de code.
- Een geslaagd antwoord is alleen: reden `STOP`, precies één beeld, een leesbaar beeldbestand (PNG of JPEG) met
  de gevraagde verhouding en voldoende pixels. Al het andere is niet geslaagd.

Hoe een geblokkeerd antwoord wordt afgerekend is UNVERIFIED (niets over gevonden).

**Twee kanttekeningen van de controleur bij deze indeling.**

1. *Een onbekende reden is niet per se onschuldig.* De indeling hierboven zet een reden die de SDK niet kent, en
   ook `OTHER` ("Unknown reason.") en `IMAGE_OTHER`, bij "geen beeld". De engine mag het dan opnieuw proberen op
   hetzelfde model. Maar een nieuwe, nog onbekende reden kan net zo goed een nieuwe soort blokkade zijn. De regel
   van de eigenaar (nooit naar een ander model) blijft in beide gevallen gelden. Of de engine bij een onbekende
   reden automatisch opnieuw probeert of eerst een mens laat kijken, is een open vraag voor het ontwerp (9.6,
   nummer 17). Het voorzichtige antwoord is: eerst een mens.
2. *De reden `LANGUAGE`* betekent volgens [D]: "The response candidate content was flagged for using an
   unsupported language." Dat gaat over de taal van het antwoord, niet van de opdracht. Los daarvan: of het
   beeldmodel een beeldopdracht in het Nederlands even goed verwerkt als een in het Engels, staat in geen enkele
   bron (UNVERIFIED). Dat hoort bij de eerste echte proef (9.4).

#### Fouten, herhalen en time-outs

| Situatie | Wat de SDK doet (`generate_content`) | Vindplaats | Status |
|---|---|---|---|
| HTTP 4xx | `google.genai.errors.ClientError` met `.code`, `.status`, `.message`, `.details` | [SDK-G] `errors.py:215-218, 308`; [PoC-G 3, 4] | VERIFIED |
| HTTP 429 | `ClientError` met `.code == 429`; er is geen aparte klasse | [PoC-G 3] | VERIFIED (statustekst `RESOURCE_EXHAUSTED` was gesimuleerd) |
| HTTP 5xx | `google.genai.errors.ServerError`; voorbeeld in het cookbook: `503 UNAVAILABLE` | [SDK-G] `errors.py:313`; [CB] `quickstarts/Error_handling.ipynb` cel 16; [PoC-G 4] | VERIFIED |
| Time-out | een kale `httpx2.ReadTimeout` (soort `httpx2.TimeoutException`), géén `APIError` | [PoC-G 5] | VERIFIED |
| Geen verbinding | een kale `httpx2.ConnectError` | [PoC-G 5b] | VERIFIED |
| Antwoord is geen geldige JSON | een kale `json.JSONDecodeError` | [PoC-G 6] | VERIFIED |
| Geldige JSON met een verkeerde vorm | **geen fout**: een leeg antwoordobject zonder `candidates` | [PoC-G 6] | VERIFIED |
| Standaard herhalen | niet: precies 1 poging | [SDK-G] `_api_client.py:812-813`; [PoC-G 3] | VERIFIED |
| Herhalen als het aan staat | `HttpRetryOptions`: standaard 5 pogingen, bij 408, 429, 500, 502, 503, 504, 529 en bij verbindingsfouten en time-outs; wachttijd 1 s oplopend tot 60 s | [SDK-G] `_api_client.py:781-794, 802-834`; [PoC-G 3b], [PoC-GX D, E] | VERIFIED |
| Standaard time-out | geen: zonder instelling wacht de SDK onbeperkt | [SDK-G] `_api_client.py:384-394, 1731-1732` | VERIFIED. Het cookbook noemt 600 seconden ([CB] `quickstarts/Error_handling.ipynb` cel 10); die twee bronnen spreken elkaar tegen. De adapter stelt altijd zelf een time-out in. |
| Aanbevolen time-out voor 4K en 8K | minstens 300 seconden | [CB] Nano Banana-notebook cel 26, 28 | VERIFIED |
| Welke codes Google "tijdelijk" noemt | 408, 429, 500, 502, 503, 504 | [CB] `quickstarts/Error_handling.ipynb` cel 9, 16 | VERIFIED |
| 529 | vanaf versie 3.8.0 behandeld als serverfout en standaard herhaalbaar. De CHANGELOG zet er een voorbehoud bij: "(this feature will be ready after Jan 15 2027)". Wat dat voorbehoud precies dekt staat er niet bij | [GH-G] CHANGELOG r. 91; in het geïnstalleerde pakket staat 529 ("Overloaded.") in de lijst van herhaalbare codes ([SDK-G] `_api_client.py:786-794`) | VERIFIED (de tekst en de code); of de dienst vandaag al 529 teruggeeft UNVERIFIED |

**Vijf valkuilen, alle vijf vandaag zelf gezien:**

1. **Het client-object moet in een variabele blijven staan.** `genai.Client(...).models.generate_content(...)` in
   één regel mislukt met `RuntimeError: Cannot send a request, as the client has been closed.` Het tijdelijke
   object ruimt zichzelf op en sluit de verbinding ([SDK-G] `client.py:693`; [PoC-G 0]). VERIFIED.
2. **Herhalen door de SDK kan een tweede betaalde aanroep geven.** Met `retry_options` aan stuurt de SDK na een
   time-out hetzelfde verzoek opnieuw ([PoC-GX D]: 2 pogingen bij de server). Het eerste verzoek kan dan al
   zijn uitgevoerd. Daarom: `attempts=1` en de telling in de engine. VERIFIED.
3. **Een omgevingsvariabele kan de modus stil omzetten.** Met `GOOGLE_GENAI_USE_VERTEXAI=true` of
   `GOOGLE_GENAI_USE_ENTERPRISE=true` kiest de SDK de Cloud-modus (ander adres), ook als er een sleutel is
   meegegeven. Met `vertexai=False` in de code gebeurt dat niet ([SDK-G] `_api_client.py:1132-1161`;
   [PoC-ENV 4e, 4f, 7f, 7g]). VERIFIED.
4. **Een omgevingsvariabele kan het adres stil omleiden.** Staat `GOOGLE_GEMINI_BASE_URL` in de omgeving en
   geeft de code zelf geen `base_url` mee, dan gaan alle verzoeken (met de opdracht en de referentiebeelden)
   naar dat andere adres. Een `base_url` in de code gaat altijd voor ([SDK-G] `_base_url.py:34-50`;
   [PoC-ENV 5a, 5b]). VERIFIED.
5. **Een omgevingsvariabele kan de client in "afspeelmodus" zetten.** Met `GOOGLE_GENAI_CLIENT_MODE` op `replay`,
   `record` of `auto` maakt de SDK stil een andere client aan, die opgenomen antwoorden van schijf afspeelt of
   verzoeken en antwoorden naar schijf schrijft. Met een uitdrukkelijke `DebugConfig(client_mode=None, …)` in de
   code gebeurt dat niet ([SDK-G] `client.py:289-302, 412, 471-481`; [PoC-ENV 5f, 5g]). VERIFIED. Zonder deze
   regel zou een instelling op de machine nagemaakte antwoorden als echte kunnen laten doorgaan.

#### Limieten op het aantal aanroepen

| Bewering | Vindplaats | Status |
|---|---|---|
| Nano Banana 3, betaalde laag "Tier 1": 100 verzoeken per minuut, 1.000 per dag | [ZOEK] `https://ai.google.dev/gemini-api/docs/rate-limits` | UNVERIFIED (zoekfragment) |
| Er bestaat een aparte limiet op beelden per minuut | [ZOEK] zelfde pagina | UNVERIFIED (zoekfragment) |
| Tier 1 heeft een bestedingsgrens per tien minuten en een maandgrens | [ZOEK] zelfde pagina | UNVERIFIED (zoekfragment) |
| De limieten per model staan op de eigen limietenpagina van het project | [CB] `quickstarts/Error_handling.ipynb` cel 4 | VERIFIED (alleen de verwijzing) |

### 2.3 Beeldverhoudingen en pixels: is 2:1 mogelijk? (A3)

**Nee.** Drie bronnen geven dezelfde 14 verhoudingen en 2:1 zit er niet bij:
`1:1, 1:4, 4:1, 1:8, 8:1, 2:3, 3:2, 3:4, 4:3, 4:5, 5:4, 9:16, 16:9, 21:9`
([D] `schemas/ImageConfig/properties/aspectRatio` en `schemas/ImageResponseFormat/properties/aspectRatio`;
[SDK-G] `types.py:6286-6292`; [CB] Nano Banana-notebook cel 26, 27). VERIFIED. De SDK zegt erbij: "Supported values
depend on the model". Of élk model alle 14 kent is UNVERIFIED.

Zonder verhouding kiest het model er zelf een: "If not specified, the model will choose a default aspect ratio
based on any reference images provided." ([D] `schemas/ImageConfig/properties/aspectRatio`). VERIFIED. Een
referentieportret van een personage kan dus de vorm van de spread bepalen. Regel voor de adapter: de verhouding
altijd zelf meegeven, en de pixelmaten van het resultaat nameten (conclusie 6).

Het dichtst bij 2:1 (= 2,00) ligt **16:9** (= 1,78). De eerstvolgende bredere is 21:9 (= 2,33).

**Pixels per formaat.** Uit het officiële startvoorbeeld voor de Nano Banana-modellen
([CB] `quickstarts/Get_Started_Nano_Banana.ipynb` cel 26; de uitvoer van cel 27 bevestigt 2K 16:9 =
2720 × 1530). VERIFIED voor de actuele reeks (Nano Banana 3; 2.1 tot en met 4K; 2 Lite alleen 1K).

Let op de herkomst: de tabel staat in een voorbeeld voor de andere ingang (`response_format.image_size` bij
`client.interactions.create`). Dat `generate_content` bij dezelfde instelling dezelfde pixelmaten geeft is
aannemelijk, maar staat in geen enkele bron: UNVERIFIED tot de eerste echte proef. De adapter meet daarom altijd
na (conclusie 6).

| Verhouding | 1K | 2K | 4K | 8K (alleen Nano Banana 3) |
|---|---|---|---|---|
| 1:1 | 1024 × 1024 | 2048 × 2048 | 4096 × 4096 | 8192 × 8192 |
| 3:2 | 1248 × 832 | 2496 × 1664 | 4992 × 3328 | 9984 × 6656 |
| 4:3 | 1152 × 864 | 2336 × 1752 | 4672 × 3504 | 9344 × 7008 |
| 5:4 | 1120 × 895 | 2272 × 1817 | 4544 × 3634 | 9088 × 7268 |
| **16:9** | 1344 × 756 | 2720 × 1530 | **5440 × 3060** | 10880 × 6120 |
| 21:9 | 1493 × 640 | 3061 × 1312 | 6122 × 2624 | 12244 × 5248 |
| 4:1 | 2048 × 512 | 4096 × 1024 | 8192 × 2048 | 16384 × 4096 |

De pixelmaten van `gemini-3-pro-image` zijn UNVERIFIED: de tabel hierboven hoort bij de actuele reeks, en een
zoekopdracht naar de maten van het Pro-model gaf geen uitsluitsel. De eerdere notitie over 164 en 328 ppi staat
in hoofdstuk 7.

**Wat het boek nodig heeft.** De maten komen uit [REPO] `src/kinderboek/engine/printspec.py` (boek 210 × 210 mm,
pagina met afloop 216 × 216 mm, advies van de drukker 150-300 DPI, regels 44-48, 103-112). Het aantal pixels is
berekend met de formule van `printspec.pixels_for` (regel 306-313, naar boven afgerond).

| Vlak | Maat met afloop | Nodig bij 300 ppi | Nodig bij 150 ppi |
|---|---|---|---|
| Spread (twee pagina's) | 426 × 216 mm | 5032 × 2552 px | 2516 × 1276 px |
| Eén pagina | 216 × 216 mm | 2552 × 2552 px | 1276 × 1276 px |
| Omslag zonder rug | 478 × 254 mm | 5646 × 3000 px | 2823 × 1500 px |

**Wat elk formaat oplevert op een spread van 426 × 216 mm** (beeld vult het vlak, het teveel wordt afgesneden,
er wordt nooit vergroot). Rekensom; de pixelmaten zijn VERIFIED, de uitkomst volgt daaruit.

| Verhouding en formaat | Pixels | Resolutie op de spread | Deel van het beeld dat overblijft |
|---|---|---|---|
| 16:9, 1K | 1344 × 756 | 80 ppi (te weinig) | 90% |
| 16:9, 2K | 2720 × 1530 | 162 ppi | 90% |
| **16:9, 4K** | 5440 × 3060 | **324 ppi** | 90% (gebruikt 5440 × 2758) |
| 16:9, 8K | 10880 × 6120 | 649 ppi | 90% |
| 21:9, 2K | 3061 × 1312 | 154 ppi | 85% |
| 21:9, 4K | 6122 × 2624 | 309 ppi | 85% (gebruikt 5175 × 2624) |
| 3:2, 4K | 4992 × 3328 | 298 ppi | 76% |
| 4:1, 4K | 8192 × 2048 | 241 ppi | 49% |

Voor één pagina (216 × 216 mm, verhouding 1:1): 2K geeft 241 ppi, 4K geeft 482 ppi. Voor de omslag zonder rug
(478 × 254 mm): 16:9 op 4K geeft 289 ppi, op 2K 145 ppi (net onder het minimum van 150).

**Conclusies voor de engine:**

1. Een spread wordt gevraagd als **16:9 op 4K** en daarna bijgesneden tot 426 × 216 mm. Er valt ongeveer 10% van
   de hoogte weg (bij centreren zo'n 5% boven en 5% onder). De beeldopdracht moet die randen leeg van belangrijke
   inhoud houden. Het bijsnijden gebeurt in gewone code (`engine/imaging.py`), niet door het model.
2. 2K haalt het streefgetal van 300 ppi niet. Het ligt wel boven het minimum van de drukker.
3. 21:9 is geen betere keuze: er valt meer weg en de resolutie is lager.
4. Een eigen maat in pixels (bijvoorbeeld precies 2:1) is in de SDK mogelijk als veld. Volgens een zoekresultaat
   is dat bij Nano Banana 3 begrensd: "from about 512x512 up to about 2048x2048" en "about 4.2 MP"
   ([ZOEK] `https://docs.cloud.google.com/gemini/platform/models/gemini/nano-banana-3`). UNVERIFIED
   (zoekfragment), en niet eenduidig. Is de grens een oppervlak van ongeveer 4,2 megapixel, dan is 2:1 hooguit
   ongeveer 2896 × 1448: 170 ppi op de spread. Is de grens 2048 pixels per zijde, dan is het 2048 × 1024: 120 ppi,
   onder het minimum van de drukker. In beide gevallen geen route voor drukkwaliteit.
5. Direct opschalen van een goedgekeurd 1K-beeld naar 2K, 4K of 8K is beschreven voor Nano Banana 3, via de
   andere ingang ([CB] Nano Banana-notebook cel 28). De uitvoer van cel 29 toont 1344 × 756 → 5376 × 3024: precies
   vier keer zo groot, ongeveer 320 ppi op de spread (iets minder dan de 5440 × 3060 van een beeld dat direct op
   4K is gemaakt). VERIFIED dat het beschreven en voorgedaan is; kwaliteit onbewezen. Het veld bestaat ook bij
   `generateContent` (`imageConfig.task` = `UPSCALE`, zie 2.2), maar of het daar werkt is UNVERIFIED. De eerste
   adapter gebruikt het niet.
6. De adapter meet na ontvangst altijd de werkelijke pixels van het bestand (PNG of JPEG) en vergelijkt die met
   wat gevraagd is. Dat is ook een eis uit de opdracht: "Controleer de werkelijke aspectratio, resolutie en
   veilige tekstzone van output. Neem nooit zonder verificatie aan dat een provider exact 2:1 of voldoende
   resolutie ondersteunt." ([REPO] de opdracht r. 263).
   Een beeld met een andere verhouding of te weinig pixels is een mislukte poging, geen stilzwijgend geaccepteerd
   resultaat. De modellen bepalen de maat zelf; een tabel in een voorbeeld is geen garantie.

### 2.4 Prijzen (A4)

Geen enkele prijs van Google is te bevestigen in de bronnen die hier te lezen zijn. Alles hieronder komt uit
zoekresultaten, behalve de twee regels over korting.

| Bewering | Vindplaats | Status |
|---|---|---|
| Nano Banana 3: beelduitvoer $30 per miljoen tokens. Per beeld: 1K = 1.120 tokens ($0,034), 2K = 1.680 tokens ($0,050), 4K = 3.780 tokens ($0,113), 8K = 11.340 tokens ($0,340). Geen gratis laag. | [ZOEK] `https://ai.google.dev/gemini-api/docs/pricing` | UNVERIFIED (zoekfragment). De rekensom tokens × prijs klopt onderling. |
| Nano Banana 2.1: zelfde prijs als Nano Banana 3 ($0,034 per 1K-beeld) | [ZOEK] `https://cloud.google.com/blog/products/ai-machine-learning/announcing-nano-banana-3` | UNVERIFIED (zoekfragment) |
| `gemini-3-pro-image`: beelduitvoer $120 per miljoen tokens. 1K en 2K = 1.120 tokens ($0,134); 4K = 2.000 tokens ($0,24). | [ZOEK] `https://ai.google.dev/gemini-api/docs/pricing`, `https://ai.google.dev/gemini-api/docs/models/gemini-3-pro-image` | UNVERIFIED (zoekfragment) |
| Prijs van invoer (tekst en referentiebeelden) per model | niet gevonden | UNVERIFIED |
| "Batches are priced at a 50% discount compared to the standard API", klaar "within a 24-hour SLO" | [CB] `quickstarts/Batch_mode.ipynb` cel 2 | VERIFIED als algemene regel; of dit voor elk beeldmodel geldt UNVERIFIED |
| De laag `flex`: 50% korting, 1 tot 15 minuten wachttijd, gewone aanroep zonder batch; "paid only" | [CB] `quickstarts/Inference_tiers.ipynb` cel 2, 12 | VERIFIED als algemene regel; of beeldmodellen `flex` aannemen UNVERIFIED |
| De batchprijzen voor beelden verschillen per pagina ($15 of $60 per miljoen tokens) | [ZOEK] prijspagina's | UNVERIFIED (zoekfragment); tegenstrijdig |
| Een batchverzoek zou soms meerdere beelden teruggeven en afrekenen | [ZOEK] een forumbericht | UNVERIFIED (anekdote) |

Rekenvoorbeeld met deze **onbevestigde** prijzen, voor het voorbeeldboek (12 spreads en een omslag = 13 beelden op
4K): Nano Banana 3 ongeveer $1,47 per volledige ronde, hooguit $4,41 bij drie pogingen per beeld. Met
`gemini-3-pro-image` ongeveer $3,12 per ronde, hooguit $9,36. De invoer komt er nog bij. Dit is een schatting om
het budget in te stellen, geen toezegging.

De adapter rekent kosten uit het antwoord zelf: `usage_metadata.candidates_tokens_details` geeft het aantal
beeldtokens. De prijs per token is een instelling met een datum en een bron erbij, geen vaste waarde in de code.

### 2.5 Sleutel, twee soorten toegang, voorwaarden (A5)

**Sleutel.**

| Feit | Vindplaats | Status |
|---|---|---|
| De SDK leest de sleutel uit `GOOGLE_API_KEY` of `GEMINI_API_KEY`. Staan ze allebei, dan wint `GOOGLE_API_KEY`. | [SDK-G] `_api_client.py:169-178, 1336-1345`; [GH-G] README r. 479-485; [PoC-ENV 2b, 2c] | VERIFIED |
| De sleutel gaat mee in de kop `x-goog-api-key`. | [SDK-G] `_api_client.py:1347`; [PoC-G 1b] | VERIFIED |
| De API accepteert de sleutel ook in de URL (`?key=…`). | [D] `parameters/key`; [CB] `quickstarts/Authentication.ipynb` cel 17 | VERIFIED. Niet gebruiken: sleutels in een URL belanden in logboeken. |
| Zonder sleutel, of met een lege sleutel, geeft de SDK een `ValueError` bij het aanmaken van de client: "No API key was provided…" | [SDK-G] `_api_client.py:1317-1322`; [PoC-ENV 1c, 1d] | VERIFIED |
| De SDK haalt spaties en regeleinden aan het begin en het eind van de sleutel zelf weg. Een regeleinde middenin geeft `httpx2.LocalProtocolError`, een letter met een accent `UnicodeEncodeError`; in beide gevallen wordt er niets verstuurd. | [SDK-G] `_api_client.py:1345`; [PoC-ENV 6a-6c] | VERIFIED. De adapter controleert de vorm van de sleutel zelf vooraf, zie 6.3. |
| **De tekst van die `LocalProtocolError` bevat de hele sleutel** (`Illegal header value b'…'`), en de traceback dus ook. | [PoC-ENV 6d] | VERIFIED. Een foutmelding of traceback van dit pakket mag dus nooit ongefilterd in een logboek of op een scherm komen. |
| `gemini-nano-banana-3` vraagt een sleutel van de betaalde laag. | [CB] Nano Banana-notebook cel 6 | VERIFIED |
| Andere variabelen die de SDK leest en die het gedrag veranderen: `GOOGLE_GENAI_API_VERSION`, `GOOGLE_GENAI_USE_ENTERPRISE`, `GOOGLE_GENAI_USE_VERTEXAI`, `GOOGLE_CLOUD_PROJECT`, `GOOGLE_CLOUD_LOCATION` (modus en versie); `GOOGLE_GEMINI_BASE_URL`, `GOOGLE_VERTEX_BASE_URL` (adres); `GOOGLE_GENAI_CLIENT_MODE`, `GOOGLE_GENAI_REPLAYS_DIRECTORY`, `GOOGLE_GENAI_REPLAY_ID` (afspeelmodus); `GOOGLE_GENAI_HTTP_CLIENT` (keuze tussen `httpx` en `httpx2`); `SSL_CERT_FILE`, `SSL_CERT_DIR`; en de proxyvariabelen. | [SDK-G] `_api_client.py:1070, 1135-1136, 1193-1194, 1310, 1698-1708`, `_base_url.py:48-50`, `client.py:292-302`; [GH-G] README r. 488-492, 665; [PoC-ENV 4, 5a, 5f, 7] | VERIFIED |
| De andere ingang (Interactions) leest daarnaast `GOOGLE_GENAI_API_KEY`, `GOOGLE_GENAI_ACCESS_TOKEN` en `GOOGLE_GENAI_DEFAULT_HEADERS`. | [SDK-G] `_gaos/utils/security.py:96-103` | VERIFIED (gelezen; niet uitgeprobeerd) |

**Twee soorten toegang.** De Gemini Developer API werkt met een sleutel op
`https://generativelanguage.googleapis.com/`. De Cloud-variant ("Gemini platform", voorheen Vertex AI) werkt met
een Google Cloud-project, een regio en Cloud-inloggegevens op `https://{regio}-aiplatform.googleapis.com/`
([SDK-G] `_api_client.py:1287-1329`; [GH-G] README r. 29-31, 488-492; [PoC-ENV 4]). VERIFIED. Het SDK-pakket is
hetzelfde; de adapter hoeft later alleen de client anders aan te maken. Welke van de twee de eigenaar moet kiezen
hangt af van voorwaarden en gegevensverwerking, en die zijn hier niet na te lezen.

**Voorwaarden, gegevens en minderjarigen.** Alleen feiten en vindplaatsen; dit is geen juridisch advies, en
alles in deze tabel is onbevestigd.

| Bewering | Vindplaats | Status |
|---|---|---|
| Voor gebruikers in de EER, Zwitserland en het VK zijn alleen de betaalde diensten beschikbaar | [ZOEK] `https://ai.google.dev/gemini-api/terms` | UNVERIFIED (zoekfragment) |
| Bij betaalde diensten gebruikt Google opdrachten en antwoorden niet om producten te verbeteren; verwerking valt onder het "Data Processing Addendum for Products Where Google is a Data Processor" | [ZOEK] zelfde pagina | UNVERIFIED (zoekfragment) |
| Opdrachten en antwoorden worden een beperkte tijd bewaard om misbruik op te sporen (genoemd: 55 dagen; in Cloud-documentatie 30 dagen) | [ZOEK] `https://ai.google.dev/gemini-api/docs/usage-policies`, `https://ai.google.dev/gemini-api/docs/zdr` | UNVERIFIED (zoekfragment); getallen verschillen per pagina |
| "You must be 18 years of age or older to use the APIs", en de diensten mogen niet worden gebruikt in een toepassing die is gericht op, of waarschijnlijk wordt gebruikt door, personen onder de 18 | [ZOEK] `https://ai.google.dev/gemini-api/terms` | UNVERIFIED (zoekfragment) |
| Functies in "preview" vallen buiten sommige toezeggingen (de eerdere notitie: 4K alleen in preview en buiten het verwerkingsaddendum) | niet gevonden in de leesbare bronnen | UNVERIFIED. In [CB] staat 4K als gewoon formaat, zonder het woord preview (Nano Banana-notebook cel 5, 26). |
| Wat de voorwaarden zeggen over foto's van kinderen als referentiebeeld | niets gevonden | UNVERIFIED |
| Bescherming tegen inhoud die kinderen in gevaar brengt staat altijd aan en is niet te wijzigen | [CB] `quickstarts/Safety.ipynb` cel 4 | VERIFIED |
| In de gewone modus is het veld `person_generation` (mensen wel of niet afbeelden) niet beschikbaar | [SDK-G] `models.py:2614-2619`; [PoC-GX C] | VERIFIED |

Gevolg voor de engine: zolang dit niet is bevestigd, gaan er uitsluitend fictieve kindgegevens en fictieve
beelden naar Google. Dat is in deze fase al de regel van het project.

### 2.6 Eén betaalde aanroep garanderen kan niet (A6)

| Feit | Vindplaats | Status |
|---|---|---|
| Het verzoek van `generateContent` heeft geen veld voor een idempotency key of een eigen verzoeknummer. In het hele discovery-document komt "idempot" niet voor. | [D] `schemas/GenerateContentRequest/properties` (13 velden); telling in het document | VERIFIED |
| De SDK stuurt geen idempotency-kop mee. | [PoC-G 1b] | VERIFIED |
| Er is geen methode om een eerder antwoord van `generateContent` op te vragen met de `responseId`. | [D] lijst van methodes onder `models` | VERIFIED |
| Statusopvraag bestaat wel voor een opgeslagen interactie (`interactions.get`) en voor een batch (`batches.get`). | [PoC-GX J]; [D] `resources/batches/methods/get` | VERIFIED |
| Labels (`labels`) kunnen aan een verzoek worden gehangen, maar er is geen methode om erop te zoeken. | [D] `schemas/GenerateContentRequest/properties/labels` | VERIFIED |

Gevolg. De opdracht zegt letterlijk: "Houd rekening met onzekere uitkomsten van externe provider-aanroepen.
Claim geen garantie op exact één betaalde aanroep wanneer een provider geen betrouwbare idempotency of
statusopvraag ondersteunt." ([REPO] de opdracht r. 142). Dat is hier het geval. De engine claimt dus nooit dat er
precies één keer is betaald. Na een time-out of een verbroken verbinding is de uitkomst **onbekend**: het verzoek
kan zijn uitgevoerd en afgerekend zonder dat het beeld is aangekomen.

Voorstel voor het ontwerp (dit volgt uit de feiten, de opdracht schrijft het niet zo voor): de engine legt zo'n
poging vast als "uitkomst onbekend, mogelijk betaald" en telt hem mee voor het budget en voor het maximum aantal
pogingen (voorlopig drie, instelbaar; [REPO] de opdracht r. 74).

### 2.7 Watermerk en gegevens in het beeld (A7)

Bewijs uit één officieel voorbeeld: het opgeslagen uitvoerbeeld in [CB] `quickstarts/Get_started.ipynb` cel 48.
De code van die cel roept `gemini-nano-banana-3` aan en toont de ontvangen bytes onbewerkt (PNG, 1024 × 1024).
Dat bestand is vandaag uit het notebook gehaald en uitgelezen.

Twee beperkingen van dit bewijs. De cel gebruikt de ingang `client.interactions.create`, niet de ingang van de
adapter; dat een beeld via `generate_content` dezelfde gegevens draagt is aannemelijk, maar niet aangetoond
(UNVERIFIED). En het bestand is een PNG: het blok `caBX` is een PNG-begrip. Waar de herkomstgegevens staan als de
dienst een JPEG teruggeeft (zie 2.2, "Het antwoord") is hier niet onderzocht (UNVERIFIED).

| Wat er is gevonden | Status |
|---|---|
| Het PNG-bestand bevat een blok `caBX` van 6.012 bytes: een C2PA-manifest (herkomstgegevens, "Content Credentials"), ondertekend met een certificaat van Google. | VERIFIED voor dit ene beeld |
| In het manifest staat letterlijk: `c2pa.created` met "Created by Google Generative AI." en als brontype `http://cv.iptc.org/newscodes/digitalsourcetype/trainedAlgorithmicMedia`. | VERIFIED voor dit ene beeld |
| In het manifest staat letterlijk: `c2pa.edited` met "Applied imperceptible SynthID watermark." | VERIFIED voor dit ene beeld (het watermerk zelf is niet te controleren) |
| In het beeld is geen zichtbaar merkteken of logo te zien. | VERIFIED voor dit ene beeld (bekeken) |
| Het bestand heeft geen ingesloten kleurprofiel (geen `iCCP`-blok). | VERIFIED voor dit ene beeld |
| Na bijsnijden en opnieuw opslaan met Pillow 13.0.0 (de versie in de projectomgeving) is het `caBX`-blok verdwenen. | VERIFIED (proef in de eigen werkmap) |
| Alle gegenereerde beelden krijgen een SynthID-watermerk; beelden van Nano Banana 3 krijgen Content Credentials | [ZOEK] `https://ai.google.dev/gemini-api/docs/image-generation` — UNVERIFIED (zoekfragment) |
| Het zichtbare "sterretje" hoort bij de consumentenapp, niet bij de API | [ZOEK] blogberichten — UNVERIFIED (zoekfragment) |
| In [D] en in de SDK-velden voor `generateContent` staat niets over watermerk, SynthID of C2PA; het is dus niet uit te zetten. | VERIFIED (dat het veld ontbreekt) |

Gevolgen voor de engine:

1. Het oorspronkelijke bestand wordt onveranderd bewaard (dat doet de bestandsopslag al, op hash). Alleen daarin
   zitten de herkomstgegevens.
2. In het boek zelf (na bijsnijden, omzetten en insluiten in de PDF) zitten de herkomstgegevens niet meer. Het
   onzichtbare watermerk zit volgens Google in de pixels; of het de bewerking en het drukken overleeft is
   onbewezen.
3. Een beeld zonder kleurprofiel moet in `engine/imaging.py` als sRGB worden behandeld. Dat hoort een test te
   krijgen met een echt voorbeeldbestand.
4. Dat de beelden herkenbaar zijn als door AI gemaakt is een productfeit dat de eigenaar moet kennen.

### 2.8 Alleen te bevestigen op ai.google.dev

Deze punten kunnen niet worden bevestigd zonder `ai.google.dev` (en voor enkele punten `cloud.google.com`).
Vraag de eigenaar één keer, aan het eind van het project, om die site toe te staan en loop dan deze lijst af.

**Modelstatus en einddatums**

- Is `gemini-nano-banana-3` algemeen beschikbaar (GA) of preview? Geldt dat ook voor 4K en 8K?
- Einddatums van `gemini-nano-banana-3`, `gemini-nano-banana-2.1`, `gemini-3-pro-image` en
  `gemini-2.5-flash-image` (pagina "deprecations").
- Bestaat `nano-banana-pro-preview` nog?
- Welke verhoudingen en formaten kent elk model precies, en wat zijn de pixelmaten van `gemini-3-pro-image`?
- Welke eigen maten in pixels (`"<breedte>x<hoogte>"`) neemt elk model aan, en waar ligt de grens?
- Hoeveel referentiebeelden per model, en hoe groot mag een verzoek zijn?
- Vult de dienst het veld `modelStatus` in elk antwoord?

**De gekozen ingang (`generateContent`)**

- Werkt `gemini-nano-banana-3` via `generateContent`? (Staat `generateContent` bij dit model in
  `supportedGenerationMethods`?) En `gemini-nano-banana-2.1`?
- Geeft `generateContent` bij dezelfde instelling dezelfde pixelmaten als de tabel in 2.3?
- Welke velden van `imageConfig` neemt elk model aan via `generateContent`: `imageSize` `8K`, `task` (opschalen),
  `background`?
- Welke bestandssoort komt standaard terug (PNG of JPEG), en werkt `generationConfig.responseFormat.image.mimeType`
  bij `generateContent`?
- Hoe lang blijft een opgeslagen interactie bewaard? De bronnen noemen 24 uur, 1 dag, 7 dagen en 55 dagen (2.2).

**Prijzen**

- Prijs per beeld per formaat voor Nano Banana 3, 2.1 en Pro; prijs van invoer (tekst en referentiebeelden).
- Geldt de batchkorting van 50% en de `flex`-korting van 50% voor deze beeldmodellen?
- Wordt een geblokkeerd of leeg antwoord afgerekend?

**Limieten**

- Verzoeken per minuut en per dag, beelden per minuut, per laag (Tier 1 en hoger).
- Bestedingsgrenzen per laag, en hoe een overschrijding eruitziet (welke foutcode, welke tekst).
- Hoe een dagquotum te onderscheiden is van een tijdelijke limiet in een antwoord met code 429.
- Gelden de limieten per model of per project? Daarvan hangt af of een reservemodel bij een 429 helpt.
- Stuurt Google bij een 429 een wachttijd mee, en in welk veld?

**Voorwaarden en gegevens**

- Worden opdrachten, referentiebeelden en uitvoer van de betaalde dienst gebruikt om modellen te verbeteren?
- Hoe lang wordt wat bewaard (misbruikcontrole, logboek, `store`), en wat doet `store=false` precies?
- Welke verwerkersovereenkomst geldt voor de Developer API, en welke voor de Cloud-variant? Vallen
  preview-functies erbuiten?
- De leeftijdsbepaling (18 jaar) en de bepaling over toepassingen "gericht op" minderjarigen: wat betekent die
  voor een boek dat óver een kind gaat en door een volwassene wordt besteld?
- Wat zeggen de voorwaarden en het gebruiksbeleid over foto's van kinderen als referentiebeeld?
- In welke regio's wordt verwerkt, en is een Europese regio te kiezen?

**Overig**

- Hoe meldt de Interactions-ingang een veiligheidsblokkade, en welk veld geeft daar de modelversie?
- Kent API-versie `v1` dezelfde beeldvelden als `v1beta`?
- Bevestiging dat elk API-beeld een SynthID-watermerk en C2PA-gegevens draagt, en dat er geen zichtbaar merkteken is.
- De actuele lijst van redenen (`finishReason`, `blockReason`) met uitleg per reden.
- Heeft een geslaagd beeldantwoord altijd `finishReason STOP` en precies één beeld? Kan een blokkade ook als
  HTTP-fout binnenkomen, in plaats van als antwoord met HTTP 200?
- Welke foutcode geeft de dienst bij een model-id dat niet (meer) bestaat?
- Wordt een verzoek dat eindigt in een 504 of een time-out afgerekend?
- Wat is de time-out aan de kant van de dienst? Het SDK-pakket en het cookbook spreken elkaar tegen (zie 2.2).

## 3. Deel B — Claude (schrijven, redactie, beelden beoordelen)

Regel uit de werkafspraken voor Claude: de koppeling gebruikt het officiële Python-pakket `anthropic`, nooit
losse HTTP-aanroepen. Elke naam en elke aanroepvorm hieronder is nagekeken in het geïnstalleerde pakket en
uitgevoerd tegen de nepserver.

### 3.1 Modellen en prijzen (B1)

| Model-id | Rol | Invoer / uitvoer per miljoen tokens | Via batch (helft) | Contextvenster / maximale uitvoer | Standaard "effort" | Niet eerder uitgezet dan |
|---|---|---|---|---|---|---|
| `claude-opus-5-5` | **standaardmodel** | $4 / $20 | $2 / $10 | 1M / 128K tokens | `medium` | 22-9-2027 |
| `claude-sonnet-5-5` | goedkoper | $2 / $10 | $1 / $5 | 1M / 128K tokens | `high` | 28-9-2027 |
| `claude-haiku-5-5` | goedkoopst | $0,10 / $0,50 bij een prompt tot 100.000 tokens; daarboven $0,50 / $2,50 | $0,05 / $0,25; daarboven $0,25 / $1,25 | 1M / 128K tokens | `medium` | 7-10-2027 |
| `claude-fable-5-2` | zwaarder en duurder | $8 / $40 | $4 / $20 | 1M / 128K tokens | `high` | 9-11-2027 |

Vindplaats: [DOC-A] `about-claude/models/overview` (vergelijkingstabel van de nieuwste modellen: rijen "Claude API
ID", "Default effort", "Context window", "Max output", "Retirement") en `about-claude/pricing` (prijstabel per
model en het kopje "Batch processing"). De vier id's staan ook in de modellijst van het pakket
([SDK-A] `types/model_param.py:9-29`). VERIFIED.

| Feit | Vindplaats | Status |
|---|---|---|
| "If you're unsure which model to use, start with Claude Opus 5.5 for most workloads." | [DOC-A] `about-claude/models/overview` | VERIFIED |
| "Every Claude model ID is a pinned snapshot, including the dateless IDs used from the 4.6 generation on." Een id verandert dus niet stil van gedrag. | zelfde pagina, toelichting onder de tabel | VERIFIED |
| Denken staat bij `claude-opus-5-5` altijd aan ("Adaptive (always on)"). `thinking` weglaten of `{"type": "adaptive"}` meegeven werkt; `"enabled"` met `budget_tokens`, `"between_tools"` en `"disabled"` geven een 400-fout. | [DOC-A] `build-with-claude/thinking`, tabel per model | VERIFIED |
| Denken kost uitvoer: "the tokens Claude spends reasoning are billed as output tokens, even when the thinking text isn't returned to you, and they count toward `max_tokens` alongside the response text". | zelfde pagina, inleiding | VERIFIED |
| "Effort" stuurt hoeveel het model nadenkt: `low`, `medium`, `high`, `xhigh`, `max`. "Set effort explicitly to use a different level." | [SDK-A] `types/output_config_param.py:11-18`; [DOC-A] modellenpagina | VERIFIED. De adapter zet `effort` altijd uitdrukkelijk, per soort taak, als instelling. |
| Prompt-cache: schrijven kost 1,25× (5 minuten) of 2× (1 uur) de invoerprijs; lezen kost bij Opus 5.5 en Sonnet 5.5 0,05× ($0,20 en $0,10 per miljoen tokens). Minimaal 512 tokens. Alleen als de aanroep er zelf om vraagt (`cache_control`). | [DOC-A] `build-with-claude/prompt-caching`; `about-claude/pricing` voetnoot 2 | VERIFIED |
| Batch: "a 50 percent discount on both input and output tokens"; te combineren met de cache-korting. | [DOC-A] `about-claude/pricing`, "Batch processing" en de vragenlijst onderaan | VERIFIED |
| De nieuwere tokenizer (Claude 4.7 en later) "produces approximately 30% more tokens for the same text". | [DOC-A] `about-claude/pricing` | VERIFIED. Hoeveel tokens een Nederlands prentenboek kost is onbewezen: meten met `client.messages.count_tokens(...)` ([PoC-A 10]). |
| `inference_geo: "us"` maakt alles 1,1× duurder; de standaard is `"global"`. | [DOC-A] `about-claude/pricing`; `manage-claude/data-residency`, "Pricing" | VERIFIED. Een Europese keuze bestaat niet, zie 3.7. |
| Geen gratis laag; tegoed kopen vanaf $5. | [DOC-A] `about-claude/pricing`, vragenlijst | VERIFIED |
| Er is geen instelling `temperature`, `top_p` of `top_k` in de aanroep. | [SDK-A] parameterlijst van `messages.create` (nagelopen met `inspect`) | VERIFIED. Herhaalbaarheid komt dus uit vaste prompts en vastgelegde uitvoer, niet uit een knop. |

**Limieten** ([DOC-A] `api/rate-limits`; VERIFIED):

| Feit | Waarde |
|---|---|
| Laag "Start", per minuut, voor Opus 5.5, Sonnet 5.5 en Haiku 5.5 | 4.000 verzoeken, 2.000.000 invoertokens, 400.000 uitvoertokens |
| Maandgrens per laag | Start $500, Build $1.000, Scale $200.000 |
| Nieuwe organisaties | "may start in the Evaluation tier, with limits below the standard limits" |
| Maandgrens bereikt | HTTP 429, type `rate_limit_error`, met `error.details.error_code = "enforced_spend_limit_reached"`, zonder `retry-after`; "API usage pauses until 00:00 UTC on the first day of the next month" |
| Eigen bestedingsgrens bereikt | HTTP 400, type `invalid_request_error` |
| Plotselinge sterke stijging | HTTP 429 met `error_code = "ramp_limit_exceeded"` |
| Koppen bij elk antwoord | `anthropic-ratelimit-requests-remaining`, `anthropic-ratelimit-tokens-remaining`, `retry-after` (niet altijd) |

**Rekenvoorbeeld.** De prijzen zijn VERIFIED; de aantallen tokens zijn aannames om een orde van grootte te
krijgen, geen metingen.

| Stap (met `claude-opus-5-5`) | Aangenomen tokens | Kosten |
|---|---|---|
| Verhaal schrijven | 9.000 in, 6.000 uit (inclusief denken) | $0,16 |
| Redactieronde op de tekst | 8.000 in, 3.000 uit | $0,09 |
| Eén ronde beelden beoordelen: 13 beelden van elk 4.784 tokens + 3.000 tokens tekst in, 4.000 uit | 65.192 in, 4.000 uit | $0,34 |

Eén beeld op volle grootte kost bij dit model hooguit 4.784 tokens, dus ongeveer $0,019
([DOC-A] `build-with-claude/vision`: "the 4K image about $19.14 USD per thousand"). VERIFIED.

### 3.2 De aanroepen (B1)

De drie voorbeelden hieronder zijn in deze vorm uitgevoerd tegen de nepserver ([PoC-DOC C1-C4]). De afwijkingen
daar: het adres wees naar de nepserver en de sleutel was een verzonnen waarde. VERIFIED als aanroepvorm van het
SDK-pakket; de antwoorden waren gesimuleerd.

**De client** (één keer aanmaken, hergebruiken):

```python
import os
import anthropic

client = anthropic.Anthropic(
    api_key=os.environ["ANTHROPIC_API_KEY"],
    base_url="https://api.anthropic.com",      # vast adres, niet uit de omgeving (zie 3.6)
)
```

**a. Een lange tekst met een systeemprompt** (verhaal schrijven). Lange antwoorden worden gestreamd; het hele
bericht komt daarna in één keer uit `get_final_message()`.

```python
with client.messages.stream(
    model="claude-opus-5-5",
    max_tokens=32000,                          # denken telt mee in dit maximum
    system=system_prompt,
    messages=[{"role": "user", "content": brief}],
    thinking={"type": "adaptive"},
    output_config={"effort": "high"},
) as stream:
    message = stream.get_final_message()
    request_id = stream.request_id
```

**b. JSON volgens een schema** (redactie, beoordelingen). Het schema wordt een pydantic-klasse; de aanroep stuurt
het schema mee en de adapter controleert het antwoord zelf, ná de controle van `stop_reason`.

```python
import pydantic
from pydantic import BaseModel

class Finding(BaseModel):
    category: str
    severity: str
    note: str

class Review(BaseModel):
    approved: bool
    findings: list[Finding]

raw = client.messages.with_raw_response.create(
    model="claude-opus-5-5",
    max_tokens=8000,
    system=system_prompt,
    messages=[{"role": "user", "content": story_text}],
    thinking={"type": "adaptive"},
    output_config={
        "effort": "medium",
        "format": {"type": "json_schema", "schema": anthropic.transform_schema(Review)},
    },
)
message = raw.parse()               # het gewone antwoordobject
retries = raw.retries_taken         # hoe vaak het pakket zelf opnieuw heeft geprobeerd

if message.stop_reason == "refusal":            # altijd eerst; zie 3.3 en hoofdstuk 5
    ...
elif message.stop_reason == "max_tokens":       # afgekapt: de JSON is onvolledig
    ...
elif message.stop_reason == "end_turn":
    text = "".join(block.text for block in message.content if block.type == "text")
    try:
        review = Review.model_validate_json(text)
    except pydantic.ValidationError:
        ...                                     # antwoord past niet bij het schema: mislukte poging
```

**c. Meerdere beelden plus tekst** (beelden beoordelen). Elk beeld is een blok met de bytes als base64; een kort
tekstblok ervoor geeft het beeld een naam. De vraag komt na de beelden.

```python
import base64

def image_block(png: bytes) -> dict:
    return {"type": "image", "source": {
        "type": "base64", "media_type": "image/png",
        "data": base64.standard_b64encode(png).decode("ascii")}}

content = [
    {"type": "text", "text": "Beeld 1: referentie van het personage"},
    image_block(reference_png),
    {"type": "text", "text": "Beeld 2: de spread die beoordeeld wordt"},
    image_block(spread_png),
    {"type": "text", "text": "…de vraag en de beoordelingscriteria…"},
]
# daarna dezelfde aanroep als bij b, met messages=[{"role": "user", "content": content}]
```

Wat hierbij over de lijn gaat ([PoC-A 1b, 5, 6, 7], [PoC-DOC C2, C3]; VERIFIED):

| Onderdeel | Waarde |
|---|---|
| Methode en pad | `POST /v1/messages` (tokens tellen: `POST /v1/messages/count_tokens`) |
| Sleutel | kop `Authorization: Bearer <sleutel>`; er is geen kop `x-api-key` |
| Versie | kop `anthropic-version: 2026-10-21` |
| Overige koppen | `user-agent: Anthropic/Python 2.22.0`, `x-stainless-retry-count` (0 bij de eerste poging), `x-stainless-timeout: 600` |
| Body | `model`, `max_tokens`, `system`, `messages`, `thinking`, `output_config`; bij streamen ook `stream: true` |
| `output_config` bij JSON | `{"effort": "medium", "format": {"type": "json_schema", "schema": {…, "additionalProperties": false, …}}}` |
| Volgorde van de blokken bij beelden | `text, image, text, image, text` |
| Idempotency-kop | niet aanwezig ([SDK-A] `_base_client.py:468`) |

**Hoe hoog moet `max_tokens` staan?** De getallen in de voorbeelden (32.000 en 8.000) zijn de waarden uit de
proef, geen advies. Wat de bronnen zeggen:

| Regel | Vindplaats | Status |
|---|---|---|
| "`max_tokens` is a backstop, not a tuning knob. The model never sees it; hitting it cuts the response off mid-thought with `stop_reason: "max_tokens"`." Het is dus een vangnet, geen manier om een korter antwoord te krijgen | [SKILL] `shared/cost-optimization.md:145` | VERIFIED (als werkafspraak) |
| Denken telt mee in dit maximum: "Leave room for both thinking and the JSON: thinking tokens count toward that limit" | [DOC-A] `build-with-claude/structured-outputs/troubleshooting`, "The JSON is cut off" (op 18-12 stond dit nog op de hoofdpagina) | VERIFIED |
| Boven ongeveer 16.000 tokens: streamen ("above ~16K risks SDK HTTP timeouts"). Het pakket zelf weigert zonder streamen pas boven 21.333 (3.6) | [SKILL] `shared/model-migration.md:186`; [PoC-A 7b] | VERIFIED |
| Bij `effort` `xhigh` of `max`: `max_tokens` minstens 64.000, "otherwise output truncates mid-thought" | [SKILL] `shared/model-migration.md:829` | VERIFIED (als werkafspraak) |

Gevolg voor de engine: `max_tokens` is een instelling per taak (9.6, nummer 14), ruim gekozen. Een antwoord met
`stop_reason "max_tokens"` is een mislukte poging; dezelfde aanroep met hetzelfde maximum herhalen helpt niet.
Hoeveel tokens een Nederlands verhaal of een beoordeling werkelijk kost is onbewezen (9.4).

**Waarom niet `messages.parse(output_format=Review)`?** Die hulpfunctie bestaat en werkt: zij stuurt precies
hetzelfde schema mee en geeft het resultaat als `message.parsed_output` ([PoC-A 5], [PoC-AC C]). Maar zij
controleert de tekst al binnen de aanroep. Past de tekst niet (afgekapt antwoord, geen JSON, verkeerd schema, of
een weigering waar al wat tekst bij zit), dan gooit de aanroep zelf een `pydantic.ValidationError`. Dat is geen
fout van het `anthropic`-pakket, en de adapter kan `stop_reason` dan niet meer lezen
([SDK-A] `lib/_parse/_response.py:17-21, 50-73`; [PoC-AP 3-5], [PoC-AC A]). VERIFIED. De documentatie zegt zelf dat
het antwoord bij een weigering of een afgekapt antwoord niet bij het schema hoeft te passen: "Parse JSON output
only when the stop reason is `end_turn`." ([DOC-A] `build-with-claude/structured-outputs`, "Considerations", punt
"Invalid output"; en `build-with-claude/structured-outputs/troubleshooting`, "Claude refuses the request").
Met de vorm onder b leest de adapter altijd eerst `stop_reason`; alle zes gevallen komen dan goed uit
([PoC-AC B]).

**Grenzen van een schema** ([DOC-A] `build-with-claude/structured-outputs/schema-rules`, "JSON Schema
limitations", "Explicit limits", "Additional internal limits" en "Grammar compilation and caching";
`build-with-claude/structured-outputs/troubleshooting`, "An enum value has different capitalization" en "Claude
refuses the request"; de hoofdpagina `build-with-claude/structured-outputs`, "Feature compatibility" en "Data
handling". Op 18-12 stond dit allemaal op de hoofdpagina; op 19-12-2026 op deze pagina's nagelezen. VERIFIED):

| Regel | Gevolg voor de engine |
|---|---|
| Elk object heeft `additionalProperties: false`; alle sleutels zijn vooraf bekend | `anthropic.transform_schema` zet dit automatisch ([PoC-AC C]) |
| Niet ondersteund, en dan komt er een fout 400 (onder meer): recursieve schema's, `oneOf`, `not`, `anyOf` in hetzelfde object als `type` of `properties`, een `$ref` naar buiten, getalgrenzen (`minimum`, `maximum`, `multipleOf`), tekstlengtes (`minLength`, `maxLength`), lijstgrenzen behalve `minItems` 0 of 1 | zulke regels controleert de engine zelf in gewone code |
| Hooguit 24 optionele velden en 16 velden met een keuze uit meerdere typen, opgeteld over het hele verzoek | schema's klein en vlak houden; liever verplichte velden |
| De hoofdletters van een `enum`-waarde zijn niet gegarandeerd | waarden vergelijken zonder op hoofdletters te letten |
| Het schema zelf wordt tot 24 uur bewaard (de prompt en het antwoord niet) | nooit namen of andere persoonsgegevens in veldnamen of `enum`-waarden |
| Eerste aanroep met een nieuw schema is trager; het schema voegt wat invoertokens toe | geen probleem; wel meenemen in tijdslimieten |
| Niet te combineren met citaten of een vooringevuld antwoord | niet gebruiken |
| Een veld dat om de redenering van het model vraagt kan een weigering geven (`reasoning_extraction`) | geen velden als `reasoning` of `thinking`; vraag om een korte toelichting |
| Is het schema te ingewikkeld, dan komt er een fout 400 met de tekst "Schema is too complex for compilation."; daarnaast geldt een "compilation timeout of 180 seconds" | dit is een fout in het eigen schema (`permanent`, zie hoofdstuk 5): schema vereenvoudigen, niet herhalen en niet naar een ander model |

### 3.3 Eerst kijken waarom het model stopte

Elk antwoord heeft een veld `stop_reason`. De adapter leest dat veld vóór de inhoud
([SDK-A] `types/stop_reason.py:5-7`; [DOC-A] `build-with-claude/refusals-and-fallback`). VERIFIED.

| `stop_reason` | Betekenis | Soort uitkomst |
|---|---|---|
| `end_turn` | het model was klaar | **goed** (daarna pas de inhoud controleren) |
| `refusal` | geweigerd door een veiligheidscontrole; HTTP 200; `content` is leeg of onvolledig; `stop_details` geeft `category` en `explanation` (beide kunnen `null` zijn) | **weigering**: nooit op een ander model proberen (hoofdstuk 5) |
| `max_tokens` | het maximum is bereikt; de tekst of de JSON is afgekapt | **mislukte poging**: hoger maximum instellen; geen reden voor een ander model |
| `model_context_window_exceeded` | de invoer plus uitvoer past niet in het venster | **mislukte poging**: invoer verkleinen |
| `stop_sequence`, `tool_use`, `pause_turn` | horen bij functies die de engine niet gebruikt | **onverwacht**: als fout behandelen |

Twee dingen om te weten, beide gezien in de proeven:

- **Een weigering kan halverwege komen.** Bij een stream is er dan al tekst binnen. Die tekst is onvolledig en
  wordt weggegooid ([DOC-A] zelfde pagina: "Treat any partial output as incomplete, and discard it";
  [PoC-AS 2]). VERIFIED.
- **Tekst zit niet altijd in het eerste blok.** Omdat denken aan staat, kan `content` ook denkblokken bevatten.
  De adapter zoekt de blokken met `type == "text"` en gebruikt nooit blind `content[0]`
  ([DOC-A] `build-with-claude/thinking`). VERIFIED als regel; in de proeven bevatten de antwoorden alleen tekst.

### 3.4 Verbruik en kosten uitlezen

Elk antwoord heeft `message.usage` ([SDK-A] `types/usage.py:12-47`; [PoC-A 1]). VERIFIED.

| Veld | Betekenis |
|---|---|
| `usage.input_tokens` | invoertokens die niet uit de cache kwamen en er niet in zijn gezet |
| `usage.output_tokens` | alle uitvoertokens, **inclusief denken**; dit is het getal waarmee wordt afgerekend |
| `usage.output_tokens_details.thinking_tokens` | het deel daarvan dat denken was (alleen ter informatie) |
| `usage.cache_creation_input_tokens`, `usage.cache_read_input_tokens` | tokens in de cache gezet / uit de cache gelezen (0 of leeg als de cache niet wordt gebruikt) |
| `usage.cache_creation.ephemeral_5m_input_tokens`, `…ephemeral_1h_input_tokens` | uitsplitsing naar bewaartijd |
| `usage.service_tier`, `usage.inference_geo`, `usage.speed` | op welke laag, in welke regio en op welke snelheid de aanroep liep |

Rekenregel ([DOC-A] `build-with-claude/prompt-caching`: "total_input_tokens = cache_read_input_tokens +
cache_creation_input_tokens + input_tokens"; VERIFIED):

```
kosten = input_tokens × prijs_invoer
       + cache_creation_input_tokens × prijs_cache_schrijven
       + cache_read_input_tokens × prijs_cache_lezen
       + output_tokens × prijs_uitvoer            (alles per miljoen tokens)
```

Deze som is uitgevoerd in [PoC-DOC C1]: 9.000 in en 6.000 uit geeft $0,156. De prijzen zijn een instelling met
datum en bron, geen vaste waarde in de code.

Wat een weigering kost ([DOC-A] `build-with-claude/refusals-and-fallback`, "How refusals are billed"; VERIFIED):
een weigering vóór enige uitvoer wordt alleen afgerekend in de categorieën `bio`, `frontier_llm` en
`reasoning_extraction`; in de andere categorieën en bij `null` niet. Een weigering halverwege een stream rekent
de invoer en de al verstuurde uitvoer af. Elke weigering telt mee voor de limieten. De pagina geeft dit als de
stand van september 2026 en zegt erbij: "The billed categories may change". Of een weigering is afgerekend is
niet uit het antwoord zelf af te lezen: de tokens staan er in beide gevallen ("Either way, `content` is empty and
token counts appear in `usage`."). Voorstel voor het ontwerp: de engine telt de tokens van elke weigering
volledig mee voor het budget (de voorzichtige kant) en legt de categorie vast.

Naast het verbruik legt de adapter per aanroep vast: `message.model`, `message.id`, het verzoeknummer
(`message._request_id` of `stream.request_id`) en het aantal herhalingen door het pakket (`raw.retries_taken`,
of bij een stream de kop `x-stainless-retry-count` van het laatste verzoek)
([SDK-A] `_response.py:67-68`, `lib/streaming/_messages.py:66-68`; [PoC-AR], [PoC-AS 6]). VERIFIED.

### 3.5 Beelden laten beoordelen: wat Claude wel en niet ziet

Vindplaats voor de hele tabel: [DOC-A] `build-with-claude/vision` (kopjes "Request limits", "Supported formats",
"Resolution and token cost", "Limitations" en de vragenlijst). VERIFIED.

| Feit | Waarde |
|---|---|
| Bestandssoorten | JPEG, PNG, GIF, WebP |
| Grootste beeld | 8000 × 8000 pixels; 10 MB per beeld, gemeten ná base64 (dat is ongeveer 7,5 MB aan bestand) |
| Aantal beelden per verzoek | 600 (100 bij modellen met een venster van 200.000 tokens); het hele verzoek hooguit 128 MB |
| Meer dan 20 beelden in één verzoek | dan geldt een strengere grens per beeld; veilig is: geen zijde boven 3.000 pixels, of hooguit 20 beelden |
| Wat het model werkelijk bekijkt | hooguit 2.576 pixels aan de lange zijde en hooguit 4.784 "visuele tokens"; grotere beelden worden vooraf verkleind. Voorbeeld uit de documentatie: 3840 × 2160 wordt 2576 × 1449 |
| Kosten van een beeld | `⌈breedte / 28⌉ × ⌈hoogte / 28⌉` tokens, na het verkleinen |
| Volgorde | "Claude works best when images come before text" |
| Namen | geef elk beeld een korte naam in een tekstblok ervoor ("Image 1:") |
| Mensen | "Claude cannot be used to name people in images and refuses to do so" |
| AI-beelden herkennen | "Claude cannot determine whether an image is AI-generated" |
| Tellen en plaatsbepaling | bij benadering; "might not always be precisely accurate" |
| Gegevens in het bestand | "Claude does not parse or receive any metadata from images" (het ziet dus geen C2PA-gegevens, zie 2.7) |
| Trainen | "Anthropic does not use uploaded images to train models." |

Gevolgen voor de engine:

1. **Een spread op drukgrootte gaat niet rechtstreeks mee.** Een beeld van 5440 × 3060 pixels is als PNG
   waarschijnlijk groter dan de grens van 10 MB, en Claude verkleint het toch tot 2576 × 1449. De adapter
   stuurt daarom een verkleinde kopie (lange zijde 2.576 pixels). Het opgeslagen origineel blijft onaangeroerd.
2. **Details vragen uitsneden.** Een gezicht, handen of een rand beoordeel je met een uitsnede op volle
   resolutie (lange zijde hooguit 2.576 pixels), naast het overzichtsbeeld. Een vierkante uitsnede wordt verder
   verkleind dan een brede: het maximum van 4.784 tokens komt neer op ongeveer 1.930 × 1.930 pixels (eigen
   rekensom met de formule hierboven; de precieze regel staat op een pagina die niet is gelezen).
3. **Scherpte voor de druk beoordeelt Claude niet.** Het ziet de spread op ongeveer een kwart van de pixels. Of
   een beeld genoeg pixels heeft, meet gewone code (`printspec.pixels_for`).
4. **Tellen blijft een taak voor een mens of voor extra controle.** "Heeft de hand vijf vingers" is precies het
   soort vraag waar de documentatie voor waarschuwt.
5. **Nooit vragen wie iemand is.** De opdracht vergelijkt beschreven kenmerken (haar, bril, kleding, leeftijd)
   en vergelijkt illustraties onderling. Of Claude betrouwbaar kan zeggen dat een getekend kind over twaalf
   spreads hetzelfde kind blijft, is **onbewezen**: dat vraagt een echte proef met fictieve beelden.

### 3.6 Het SDK-pakket: versie, onderlaag en standaardgedrag (B2)

| Feit | Vindplaats | Status |
|---|---|---|
| Op PyPI staat vandaag versie **2.23.0** (hoofdversie 2). Alles in dit document is nagekeken met 2.22.0 en daarna herhaald met 2.23.0: de uitkomsten van alle proeven zijn gelijk. | `pip index versions anthropic` op 18-12-2026; hoofdstuk 4 | VERIFIED |
| Het pakket vraagt Python 3.10 of nieuwer. | metagegevens van het pakket | VERIFIED |
| De HTTP-onderlaag is **`httpx2`** (`httpx2>=2.0.0,<3`; geïnstalleerd: 2.18.1, met `httpcore2` 2.18.1). Verder: `pydantic` (1.10 of nieuwer, lager dan 3), `anyio`, `jiter`, `docstring-parser`, `opentelemetry-api`, `sniffio`, `typing-extensions`. | metagegevens van het pakket | VERIFIED |
| De sleutel gaat mee als `Authorization: Bearer <sleutel>`. | [SDK-A] `_client.py:338-349`; [PoC-A 1b] | VERIFIED. De voorbeelden met `curl` in de documentatie gebruiken de kop `x-api-key`; dat is een verschil tussen documentatie en pakket, geen probleem voor de adapter. |
| Vaste kop `anthropic-version: 2026-10-21`. | [SDK-A] `_constants.py:7`, `_client.py:357` | VERIFIED |
| Standaard time-out 600 seconden (verbinden: 5 seconden). | [SDK-A] `_constants.py:10` | VERIFIED |
| Standaard 2 herhalingen (3 pogingen): bij verbindingsfouten, time-outs en de codes 408, 409, 429 en 500 of hoger. Wachttijd: hooguit 0,5 seconde vóór de eerste herhaling, daarna steeds het dubbele tot hooguit 8 seconden; of wat de kop `retry-after` / `retry-after-ms` zegt. De kop `x-should-retry` gaat voor alles. | [SDK-A] `_constants.py:11, 15-16`, `_base_client.py:979-995, 1013-1037, 1039-1072`; [DOC-A] `api/errors`, "Retries"; [PoC-A 2b, 3b] | VERIFIED |
| Ook na een time-out stuurt het pakket het verzoek opnieuw (3 pogingen bij de standaardinstelling). | [PoC-MT 4] | VERIFIED. Het eerste verzoek kan dan al zijn verwerkt; zie 2.6 voor wat dat betekent. |
| Een foutstatus vóór het begin van een stream wordt herhaald; een fout tijdens de stream niet ("The SDK doesn't retry an error in a stream"). | [PoC-AS 3, 4, 6]; [DOC-A] `api/errors` | VERIFIED |
| Zonder streamen weigert het pakket een verzoek dat langer dan 10 minuten kan duren: `ValueError` bij `max_tokens` boven 21.333. Die controle geldt alleen zolang de standaard-time-out niet is gewijzigd. | [SDK-A] `_base_client.py:964-977`, `resources/messages/messages.py:1277-1280, 1495-1498`; [PoC-A 7b] | VERIFIED. De adapter streamt lange aanroepen en laat de time-out van het pakket staan. |
| Er is geen idempotency-kop. | [SDK-A] `_base_client.py:468`; [PoC-A 1b] | VERIFIED |
| Het antwoord geeft het verzoeknummer: `message._request_id`, en bij fouten `exc.request_id`. | [DOC-A] `api/errors`, "Request ID"; [PoC-A 1, 2] | VERIFIED |
| Tokens tellen zonder te genereren: `client.messages.count_tokens(...)`. Dat is gratis ("Token counting is free to use"), met een eigen limiet per minuut die losstaat van die van gewone aanroepen. Het getal is een schatting ("The token count is an estimate"). | [PoC-A 10]; [DOC-A] `build-with-claude/token-counting`, "Pricing and rate limits" en "How to count message tokens" | VERIFIED |

**Sleutel en omgevingsvariabelen.**

| Feit | Vindplaats | Status |
|---|---|---|
| Het pakket leest `ANTHROPIC_API_KEY`, daarna `ANTHROPIC_AUTH_TOKEN`. Daarna zoekt het verder: `ANTHROPIC_PROFILE`, inloggegevens via `ANTHROPIC_IDENTITY_TOKEN`, `ANTHROPIC_FEDERATION_RULE_ID` en `ANTHROPIC_ORGANIZATION_ID`, en een profiel op schijf (map uit `ANTHROPIC_CONFIG_DIR`). | [SDK-A] `_client.py:88-89, 160-186` | VERIFIED |
| Wie `api_key=` in de code meegeeft, schakelt dat zoeken uit: "When one of these is passed, environment variables are not consulted for credentials." | [SDK-A] `_client.py:162-164, 188-193`; [PoC-ENV 5e] | VERIFIED |
| Het adres komt uit `base_url=` in de code, anders uit `ANTHROPIC_BASE_URL`, anders uit een profiel, anders `https://api.anthropic.com`. | [SDK-A] `_client.py:201-209`; [PoC-ENV 5c, 5d] | VERIFIED. In deze werkomgeving stond `ANTHROPIC_BASE_URL` al gezet (op het officiële adres). |
| `ANTHROPIC_CUSTOM_HEADERS` (regels van de vorm `Naam: waarde`) voegt koppen toe aan elk verzoek. Daarmee is zelfs de kop `anthropic-version` te overschrijven. Een kop die de code zelf meegeeft (`default_headers=`) gaat voor, maar alleen voor die ene naam. | [SDK-A] `_client.py:211-218`; [PoC-ENV 5h] | VERIFIED. Via de aanroep is dit niet volledig uit te zetten; de adapter weigert daarom te starten als deze variabele gezet is (zie 6.3). |
| `ANTHROPIC_LOG=debug` laat het pakket elk verzoek met de volledige inhoud naar het Python-logboek schrijven (de opdracht, dus ook gegevens over het kind); de koppen met de sleutel worden daarbij onleesbaar gemaakt. | [SDK-A] `_utils/_logs.py:10-49`, `__init__.py:224`; [PoC-ENV 5i] | VERIFIED. Niet gebruiken zodra er echte klantgegevens zijn. |
| Zonder sleutel lukt het aanmaken van de client wel. Pas de aanroep mislukt, met een gewone `TypeError` ("Could not resolve authentication method…"); er wordt niets verstuurd. Een lege sleutel geeft hetzelfde. | [SDK-A] `_client.py:363-383`; [PoC-ENV 1a, 1b] | VERIFIED. Dit is geen fout uit de `anthropic`-familie; de adapter controleert de sleutel daarom zelf, vooraf, met een Nederlandse melding. |
| Het pakket haalt spaties en regeleinden aan het begin en het eind van de sleutel zelf weg. Staat er middenin een regeleinde of stuurteken, dan geeft het een `anthropic.APIConnectionError` ("The credential for the `authorization` header contains a line break or control character.") zonder iets te versturen. | [SDK-A] `_base_client.py:565-577, 3003-3009`; [PoC-ENV 6] | VERIFIED. Let op: die fout ziet eruit als een netwerkstoring, maar is een instelfout. De indeling in 5.9 behandelt een verbindingsfout zonder netwerkoorzaak daarom nooit als storing, en de adapter controleert de sleutel bovendien zelf vooraf (zie 5.2 en 6.3). |

### 3.7 Gegevens en bewaren (alleen feiten, geen juridisch advies)

| Feit | Vindplaats | Status |
|---|---|---|
| "Retained data is never used for model training without your express permission." | [DOC-A] `manage-claude/api-and-data-retention`, "How Anthropic approaches data retention" | VERIFIED |
| "Conversation content (your prompts and Claude's outputs) is not retained by default. The exception is Covered Models, which require 30-day retention." | zelfde plek | VERIFIED |
| Die uitzondering geldt voor de modellen Fable en Mythos (5, 5.1 en 5.2). `claude-opus-5-5`, `claude-sonnet-5-5` en `claude-haiku-5-5` staan niet in die lijst. | zelfde pagina, "Model-specific data retention requirements" | VERIFIED. Kiest de eigenaar later `claude-fable-5-2`, dan worden prompts en antwoorden 30 dagen bewaard. |
| Bij JSON volgens een schema wordt alleen het schema bewaard, tot 24 uur. | zelfde pagina, tabel per functie; `build-with-claude/structured-outputs` | VERIFIED |
| "Anthropic does not use uploaded images to train models." | [DOC-A] `build-with-claude/vision`, vragenlijst | VERIFIED |
| Het algemene bewaarbeleid voor zakelijke klanten staat op `privacy.claude.com`. | verwijzing op de bewaarpagina | UNVERIFIED: die pagina is niet gelezen |
| Wat het gebruiksbeleid en de voorwaarden zeggen over gegevens en beelden van kinderen | `https://www.anthropic.com/legal/aup` en de zakelijke voorwaarden | UNVERIFIED: niet gelezen |
| Waar het model rekent (`inference_geo`): `"global"` is de standaard ("Inference may run in any available geography for optimal performance and availability"); de enige andere keuze is `"us"`. "Only `"us"` and `"global"` are available." **Een Europese regio is niet te kiezen.** | [DOC-A] `manage-claude/data-residency`, "Inference geo" en "Current limitations" | VERIFIED |
| Waar gegevens worden bewaard en bewerkt ("workspace geo": "where data is stored at rest and where endpoint processing (such as image transcoding and code execution) occurs"): "Currently, `"us"` is the only available workspace geo." | zelfde pagina, inleiding en "Workspace geo" | VERIFIED |
| Het antwoord meldt waar de aanroep heeft gedraaid: `message.usage.inference_geo`. | zelfde pagina, "Response"; zie 3.4 | VERIFIED |
| Via de platforms van Amazon en Google (door Google beheerd) bepaalt het adres of het profiel de regio; `inference_geo` geldt daar niet. | zelfde pagina, toelichting onder "Model availability" | VERIFIED (dat het er staat). Of daar een Europese regio beschikbaar is, en onder welke voorwaarden: UNVERIFIED, niet gelezen. Dat zou bovendien een andere koppeling zijn dan in dit document is beproefd. |

Gevolg voor de engine: ook naar Claude gaan in deze fase uitsluitend fictieve kindgegevens en fictieve beelden.
De adapter legt `usage.inference_geo` bij elke aanroep vast. Dat verwerking niet tot Europa te beperken is, is
een feit dat de eigenaar moet kennen voordat er echte klantgegevens naar Claude gaan (zie 9.6).

## 4. De proeven: wat is uitgevoerd en wat het liet zien (B2)

**Wat deze proeven bewijzen:** hoe de twee echte SDK-pakketten een verzoek opbouwen, en hoe ze antwoorden en
fouten omzetten naar Python-objecten en uitzonderingen. **Wat ze niet bewijzen:** hoe de echte diensten zich
gedragen. Elk antwoord was een vast voorbeeldantwoord dat wij zelf schreven, in de vorm uit de officiële
documentatie. Er is geen model aangeroepen en geen sleutel gebruikt.

### 4.1 Opzet

| Onderdeel | Hoe |
|---|---|
| Werkomgeving | Python 3.13.18 in een eigen virtuele omgeving in de werkmap, niet de `.venv` van het project |
| Pakketten | `anthropic` 2.22.0, `google-genai` 3.12.0, `httpx2` 2.18.1, `httpcore2` 2.18.1, `pydantic` 2.14.4. Een tweede omgeving had `anthropic` 2.23.0. |
| Nepserver | `http.server.ThreadingHTTPServer` op `127.0.0.1`, op een vrije poort, in een thread van hetzelfde proces. De server bewaart elk verzoek (methode, pad, koppen, body), zodat de proef kan laten zien wat het pakket werkelijk verstuurde. |
| De SDK's | de echte pakketten, met `base_url` naar de nepserver en als sleutel de tekst `dummy-sleutel-niet-echt` |
| Uitvoeren | `<werkmap>/venv/bin/python -I <werkmap>/poc/<script>` |
| Herhaling met 2.23.0 | alle proeven met het `anthropic`-pakket zijn herhaald met 2.23.0; de logboeken zijn gelijk op het versienummer en de willekeurige poortnummers na |

De werkmap is `/tmp/claude-0/s/436703486373/scratchpad/impl/providers/`. Die map kan worden opgeruimd; daarom
staan de uitkomsten hieronder voluit, en staat het kleinste werkende voorbeeld in bijlage B. De scripts horen
met opzet niet in de repository.

| Label | Script in `poc/` | Onderwerp | Logboek in `logs/` |
|---|---|---|---|
| [PoC-A 1-11] | `poc_anthropic_fake_server.py` | het `anthropic`-pakket: geslaagd antwoord, foutcodes, weigering, JSON, beelden, stream, time-out, kapot antwoord (22 verzoeken) | `poc_anthropic.log` |
| [PoC-AR] | `poc_anthropic_retries_taken.py` | hoeveel herhalingen het pakket deed | `poc_anthropic_retries_taken.log` |
| [PoC-AS 1-6] | `poc_anthropic_stream_edges.py`, `poc_anthropic_stream_retry.py` | randgevallen bij streamen | `poc_anthropic_stream_edges.log`, `poc_anthropic_stream_retry.log` |
| [PoC-AP 1-5] | `poc_anthropic_parse_edges.py` | `messages.parse` bij een weigering en bij ongeldige uitvoer | `poc_anthropic_parse_edges.log` |
| [PoC-AC A-C] | `poc_anthropic_create_schema.py` | JSON volgens schema met `messages.create` en eigen controle | `poc_anthropic_create_schema.log` |
| [PoC-G 0-7b] | `poc_google_fake_server.py` | het `google-genai`-pakket: beeld, blokkades, foutcodes, time-out, kapot antwoord, de andere ingang (28 verzoeken) | `poc_google.log` |
| [PoC-GX A-K] | `poc_google_extra.py` | eigen beeldmaat, velden van de Cloud-modus, herhalen, fouten van de andere ingang | `poc_google_extra.log` |
| [PoC-GS] | `poc_google_store.py` | de velden `store`, `seed`, `serviceTier`, `labels` | `poc_google_store.log` |
| [PoC-ENV 1-7] | `poc_env_checks.py`, `poc_env_mode.py`, `poc_env_redirect.py`, `poc_env_anthropic_extra.py`, `poc_env_google_key.py`, `poc_key_format.py`, `poc_key_in_error_text.py`, `poc_key_in_exception_object.py`, `poc_env_google_extra.py` (met de kindprocessen `child_*.py`) | sleutels, proxy, modus, omleiden via de omgeving, extra koppen en logboek via de omgeving, een sleutel met een spatie of regeleinde, de sleutel in foutmeldingen, de keuze van de HTTP-onderlaag en de Cloud-modus via de omgeving | `poc_env_checks.log`, `poc_env_mode.log`, `poc_env_redirect.log`, `poc_env_anthropic_extra.log`, `poc_env_google_key.log`, `poc_key_format.log`, `poc_key_in_error_text.log`, `poc_key_in_exception_object.log`, `poc_env_google_extra.log` |
| [PoC-MT 1-8] | `poc_mock_transport.py`, `poc_network_guard.py`, `poc_default_http_client.py` | simuleren zonder netwerkverbinding; een slot op het netwerk voor tests; de HTTP-client die de werkafspraken aanraden | `poc_mock_transport.log`, `poc_network_guard.log`, `poc_default_http_client.log` |
| [PoC-DOC G1-G3, C1-C5] | `poc_doc_snippets.py` | de codevoorbeelden uit hoofdstuk 2 en 3 | `poc_doc_snippets.log` |
| [PoC-FB 1-9] | `poc_fallback_matrix.py` | de indeling uit hoofdstuk 5: elke fout en elk soort antwoord, als tabel | `poc_fallback_matrix.log` |
| [PoC-FB 10] | `poc_fallback_flow.py` | de regel "reservemodel alleen bij een storing" als kleine schets, met het logboek dat eruit komt | `poc_fallback_flow.log` |
| bijlage B | `minimal_example.py` | kleinste werkende voorbeeld | `minimal_example.log` |

### 4.2 Proxyvariabelen en localhost: wat was er nodig?

**Er hoefde niets te worden aangepast.** In deze werkomgeving staat alleen `HTTPS_PROXY` (en `https_proxy`)
gezet. `HTTP_PROXY` en `ALL_PROXY` staan niet gezet, en `NO_PROXY` bevat `127.0.0.1` en `localhost`. De nepserver
spreekt gewoon HTTP op `127.0.0.1`; een HTTPS-proxy geldt daar niet voor. `HTTPS_PROXY` is nergens weggehaald en
de controle van certificaten is nergens uitgezet.

Om te weten wanneer het wél misgaat, is de omgeving in kindprocessen opzettelijk veranderd ([PoC-ENV 3]):

| Proef | Omgeving | Uitkomst |
|---|---|---|
| 3a | zoals de werkomgeving is | beide pakketten bereiken de nepserver |
| 3b | `HTTP_PROXY` wijst naar een dode poort; `NO_PROXY` bevat `127.0.0.1` | beide bereiken de nepserver |
| 3c | `HTTP_PROXY` naar een dode poort; `NO_PROXY` weggelaten | **mislukt**: `anthropic.APIConnectionError`; bij Google een kale `httpx2.ConnectError` |
| 3d | `ALL_PROXY` naar een dode poort; `NO_PROXY` weggelaten | **mislukt**, op dezelfde manier |
| 3e | de omgeving van 3c, maar met `httpx2.MockTransport` | beide slagen: er wordt geen verbinding gemaakt, dus de proxy doet niet mee |

Regel voor de tests van het project: wie een nepserver op localhost gebruikt, zorgt dat `NO_PROXY` het adres
`127.0.0.1` bevat zodra `HTTP_PROXY` of `ALL_PROXY` gezet is. Wie `httpx2.MockTransport` gebruikt, heeft daar geen
last van. Beide pakketten lezen de proxyvariabelen zelf: dat is te zien in proef 3c en 3d hierboven. Voor het
Google-pakket staat het ook in de README: "Both httpx2 and aiohttp libraries use `urllib.request.getproxies` from
environment variables." ([GH-G] README r. 665-666). De regel `_api_client.py:1627` (`trust_env=True`) hoort bij de
asynchrone variant van het pakket; de adapter gebruikt de gewone (synchrone) client.

### 4.3 Uitkomsten: het pakket `anthropic`

| Label | Proef | Uitkomst |
|---|---|---|
| A 1 | geslaagd antwoord | `message.model`, `stop_reason "end_turn"`, `usage` met `input_tokens 412`, `output_tokens 57`, `output_tokens_details.thinking_tokens 21`, `service_tier "standard"`; `message._request_id` komt uit de kop `request-id` |
| A 1b | wat er verstuurd werd | zie de tabel in 3.2 |
| A 1c | de server meldt een ander model dan gevraagd | het pakket geeft de waarde van de server ongewijzigd door in `message.model` |
| A 2 | HTTP 429, zonder herhalen | `anthropic.RateLimitError`; `status_code 429`, `type "rate_limit_error"`, `request_id`; 1 poging |
| A 2b | 429, 429, daarna 200, standaardinstelling | geslaagd na 3 pogingen; het pakket telt zelf mee in de kop `x-stainless-retry-count` (0, 1, 2) |
| A 2c | 429 met `error.details.error_code = "enforced_spend_limit_reached"` | `anthropic.EnforcedSpendLimitReachedError` (een soort `RateLimitError`); `exc.error_code` bevat de code |
| A 3 | HTTP 500 en 529 | `InternalServerError` (`type "api_error"`) en `OverloadedError` (een soort `InternalServerError`, `type "overloaded_error"`) |
| A 3b | 500 met de kop `x-should-retry: false` | 1 poging, ook met herhalen aan |
| A 3c | HTTP 400 en 401 | `BadRequestError` (`invalid_request_error`) en `AuthenticationError` |
| A 4 | weigering | HTTP 200, **geen uitzondering**; `stop_reason "refusal"`, `stop_details` gevuld, `content` leeg; zie 5.4 voor de precieze velden |
| A 5 | `messages.parse(output_format=Review)` | `message.parsed_output` is een `Review`-object; verstuurd is `output_config.format` van het type `json_schema`; er staat geen sleutel `output_format` in de body |
| A 5b | afgekapte JSON | `stop_reason "max_tokens"`; de tekst is `{"oordeel": "goed", "toel`; inlezen als JSON mislukt |
| A 6 | twee beelden plus tekst | blokken `text, image, text, image, text`; bron `{"type": "base64", "media_type": "image/png", "data": …}` |
| A 7 | `messages.stream` met `get_final_message()` | het volledige bericht; in de body staat `stream: true` |
| A 7b | zonder streamen, `max_tokens=64000` | `ValueError` "Streaming is required for operations that may take longer than 10 minutes…"; 21.333 mag nog, 21.334 niet |
| A 8 | de server antwoordt niet / er luistert niets | `anthropic.APITimeoutError` (een soort `APIConnectionError`) / `anthropic.APIConnectionError` |
| A 9 | HTTP 200 met kapotte JSON / met geldige JSON van een verkeerde vorm | een kale `json.JSONDecodeError` / **geen uitzondering**: een `Message`-object waarin alle velden `None` zijn |
| A 10 | tokens tellen | `POST /v1/messages/count_tokens`; antwoord `input_tokens` |
| A 11 | `httpx2.MockTransport` via `http_client=` | werkt zonder socket |
| AR | 529, 529, 200 via `messages.with_raw_response.create` | `raw.retries_taken == 2`, `raw.status_code 200`, `raw.headers["request-id"]`, en `raw.parse()` geeft het gewone bericht |
| AS 1 | stream: weigering meteen | geen uitzondering; `stop_reason "refusal"`, 0 blokken, `stop_details` gevuld |
| AS 2 | stream: weigering halverwege | geen uitzondering; `stop_reason "refusal"`; er is 1 blok met onvolledige tekst (weggooien) |
| AS 3 | stream: foutgebeurtenis `overloaded_error` halverwege | `anthropic.APIStatusError` met **`status_code 200`** en `type "overloaded_error"`; het is geen `OverloadedError`; 1 poging (geen herhaling) |
| AS 4 | stream: verbinding valt weg | `anthropic.APIConnectionError` ("peer closed connection without sending complete message body…"); 1 poging |
| AS 5 | stream: maximum bereikt | geen uitzondering; `stop_reason "max_tokens"` |
| AS 6 | twee keer 529 vóór de stream begint | het pakket herhaalt: 3 pogingen, daarna een geslaagde stream; de teller staat in `stream.response.request.headers["x-stainless-retry-count"]` |
| AP 1 | `messages.parse`, goed antwoord | `parsed_output` gevuld |
| AP 2 | `messages.parse`, weigering zonder tekst | geen uitzondering; `stop_reason "refusal"`, `parsed_output None` |
| AP 3-5 | `messages.parse`, afgekapt / verkeerd schema / geen JSON | de aanroep zelf gooit `pydantic_core.ValidationError` (een `ValueError`, géén `anthropic.AnthropicError`) |
| AC A | `messages.parse`, weigering mét al wat tekst | `pydantic_core.ValidationError`; `stop_reason` is niet meer te lezen |
| AC B | `messages.create` met `output_config.format` en eigen controle, zes gevallen | goed → waarde; weigering (met en zonder tekst) → "refusal"; afgekapt → "truncated"; verkeerd schema en geen JSON → "malformed" |
| AC C | is het verstuurde schema hetzelfde als bij `messages.parse`? | ja, gelijk |

Drie verschillen met de officiële foutentabel ([DOC-A] `api/errors`, "SDK error types"), alle drie gezien:

1. Een weggevallen verbinding tijdens een stream kwam binnen als `anthropic.APIConnectionError`; de tabel noemt
   `httpx2.TransportError` ([PoC-AS 4]). De adapter vangt beide.
2. Een foutgebeurtenis in een stream heeft `status_code 200`. De tabel zegt dat ook ("Its HTTP status is the
   stream's 200 or is missing"). De adapter kijkt daar dus naar `exc.type`, niet naar de status ([PoC-AS 3]).
3. Een ontbrekende sleutel geeft een `TypeError`, die niet in de tabel staat ([PoC-ENV 1a]).

### 4.4 Uitkomsten: het pakket `google-genai`

| Label | Proef | Uitkomst |
|---|---|---|
| G 0 | `genai.Client(...).models.generate_content(...)` in één regel | `RuntimeError: Cannot send a request, as the client has been closed.` |
| G 1 | geslaagd beeld | `model_version`, `response_id`, `finish_reason STOP`; een denkdeel (`thought True`) en een deel met `inline_data` (`mime_type image/png`; `data` is van het type `bytes` en gelijk aan het verstuurde PNG); `usage_metadata` met 3.780 beeldtokens; `model_status.model_stage STABLE` |
| G 1b | wat er verstuurd werd | zie de tabel in 2.2. Bijzonderheid: in `inlineData` heet de sleutel op de lijn `mime_type` |
| G 2a | opdracht geblokkeerd (`promptFeedback.blockReason`) | HTTP 200, **geen uitzondering**; `prompt_feedback.block_reason PROHIBITED_CONTENT`; 0 `candidates`; `response.parts` en `response.text` zijn `None` |
| G 2b | beeld geblokkeerd (`finishReason IMAGE_SAFETY`) | geen uitzondering; `finish_reason IMAGE_SAFETY`, `finish_message` doorgegeven, geen delen |
| G 2c | `finishReason NO_IMAGE` | geen uitzondering; geen delen |
| G 2d | `STOP` met alleen tekst | geen uitzondering; `response.text` bevat de tekst; er is geen beeld |
| G 2e | een reden die het pakket niet kent | geen uitzondering; het pakket geeft de onbekende naam door (met een waarschuwing in het logboek) |
| G 3 | HTTP 429, standaardinstelling | `google.genai.errors.ClientError` met `code 429`; 1 poging |
| G 3b | 429, 429, 200 met `HttpRetryOptions(attempts=3)` | geslaagd na 3 pogingen |
| G 4 | HTTP 500, 503, 400, 403 | `ServerError` (500, 503) en `ClientError` (400, 403), elk 1 poging; `.code`, `.status` en `.message` komen uit het antwoord |
| G 5 | de server antwoordt niet (`timeout=500` ms) | een kale `httpx2.ReadTimeout`; geen `errors.APIError` |
| G 5b | er luistert niets | een kale `httpx2.ConnectError` |
| G 6 | HTTP 200 met kapotte JSON / met een verkeerde vorm | `json.JSONDecodeError` / **geen uitzondering**: een leeg antwoord zonder `candidates` en zonder `model_version` |
| G 7 | de andere ingang: `interactions.create` | `POST /v1beta/interactions`; body `input, model, response_format, store`; antwoord met `id`, `status`, `model`, `output_image` (hier is `data` een base64-**tekst**, geen `bytes`); er is geen `model_version` |
| G 7b | de andere ingang: 429 en 503 | `google.genai._interactions_errors.RateLimitError` en `InternalServerError`; dat zijn géén `google.genai.errors.APIError`; standaard **5 pogingen** bij de server |
| GX A | `image_size="2896x1448"` | op de lijn: `imageConfig {"imageSize": "2896x1448"}` |
| GX B | `aspect_ratio="2:1"` plus een eigen maat | het pakket controleert niets en verstuurt beide |
| GX C | `output_mime_type`, `person_generation` of `output_compression_quality` in de gewone modus | `ValueError` "… only supported in Gemini Enterprise Agent Platform mode, not in Gemini Developer API mode."; er wordt niets verstuurd |
| GX D | time-out met `HttpRetryOptions(attempts=2)` | `httpx2.ReadTimeout` na **2 pogingen bij de server** |
| GX E | 503 met `attempts=3` | `ServerError` na 3 pogingen |
| GX F | de andere ingang: 429 met `attempts=1` | 1 poging |
| GX G, H | de andere ingang: time-out (`timeout=0.4`, in seconden) / geen verbinding | `_interactions_errors.APITimeoutError` / `_interactions_errors.APIConnectionError` |
| GX I | de andere ingang: antwoord met `status "failed"` (vorm zelf verzonnen) | geen uitzondering; `output_image None` |
| GX J | `interactions.get(id=…)` | `GET /v1beta/interactions/{id}?stream=false` |
| GX K | `httpx2.MockTransport` via `HttpOptions(httpx_client=…)` | werkt zonder socket |
| GS | `store=False`, `seed=7`, `service_tier="standard"`, `labels={…}` | op de lijn: `"store": false`, `generationConfig.seed`, `"serviceTier"`, `"labels"`; de time-out gaat mee als kop `x-server-timeout` |

**Aanvullende proef van de controleur ([PoC-CK]).** Vraag: welke van de nieuwere beeldvelden stuurt het
Google-pakket mee bij `generate_content`? De proef gebruikt `httpx2.MockTransport` (4.6): elk verzoek wordt in het
geheugen beantwoord, er is geen verbinding gemaakt en geen sleutel gebruikt. Het adres in de code was het echte
adres van Google, het model `gemini-nano-banana-3`. De proef laat alleen zien wat het pakket zou versturen, niet
wat de dienst ermee doet. Script en logboek staan in de werkmap van de controleur (bijlage A.1):
`poc-eigen/controle_google_fields.py` en `logs/controle_google_fields.log`.

| Label | Proef | Uitkomst |
|---|---|---|
| CK 1 | `ImageConfig(image_size="4K", task="UPSCALE")` met één beeld als invoer | op de lijn: `imageConfig {"imageSize": "4K", "task": "UPSCALE"}` |
| CK 2 | `ImageConfig(aspect_ratio="16:9", image_size="4K", background="OPAQUE")` | op de lijn: `imageConfig {"aspectRatio": "16:9", "imageSize": "4K", "background": "OPAQUE"}` |
| CK 3 | twee beelden met `Part(…, image_metadata=ImageMetadata(reference_type="BASE_IMAGE"))` en `"MASK"` | op de lijn bij elk beeld: `"imageMetadata": {"reference_type": "BASE_IMAGE"}` en `{"reference_type": "MASK"}`. De sleutel heet op de lijn `reference_type`, in [D] `referenceType` (zelfde bijzonderheid als `mime_type` in G 1b) |
| CK 4 | `image_size="8K"` | het pakket controleert niets en verstuurt `"imageSize": "8K"` |
| CK 5 | kent `GenerateContentConfig` een veld `response_format`? | nee. `GenerationConfig` (een ander type in het pakket) kent het wel |
| CK 6 | de bestandssoort vragen met `GenerateContentConfig(…, http_options=types.HttpOptions(extra_body={"generationConfig": {"responseFormat": {"image": {"mimeType": "IMAGE_PNG"}}}}))` | het veld wordt samengevoegd met de rest: `generationConfig` bevat `responseModalities`, `imageConfig` én `responseFormat {"image": {"mimeType": "IMAGE_PNG"}}`; `"store": false` blijft staan |
| CK 7 | `client.models.get(model="gemini-nano-banana-3")` | `GET /v1beta/models/gemini-nano-banana-3`. Het antwoordtype `Model` heeft het veld `supported_actions` |
| CK 8 | blijven de instellingen van de client gelden als een aanroep eigen `http_options` meekrijgt (zoals in CK 6)? | ja: zelfde pad met `v1beta`, de kop `x-goog-api-key` is aanwezig en de kop `x-server-timeout` heeft dezelfde waarde als zonder eigen `http_options`; 1 verzoek |
| CK 9 | een geblokkeerde opdracht met als reden de naam uit [D], `BLOCK_REASON_UNSPECIFIED` (het pakket noemt die waarde `BLOCKED_REASON_UNSPECIFIED`) | het pakket kent de naam niet en geeft hem door met een waarschuwing; `prompt_feedback.block_reason` is gevuld (`.value` is de ontvangen naam) en er zijn geen `candidates`. De regel "elke waarde is een blokkade" (5.4) vangt dit dus op. Script en logboek: `poc-eigen/controle_block_reason.py`, `logs/controle_block_reason.log` |

### 4.5 Uitkomsten: sleutels en omgeving

| Label | Proef | Uitkomst |
|---|---|---|
| ENV 1a, 1b | `anthropic` zonder sleutel, of met een lege sleutel | de client wordt aangemaakt; de aanroep geeft `TypeError`; niets verstuurd |
| ENV 1c, 1d | `google-genai` zonder sleutel, of met een lege sleutel | `ValueError` bij het aanmaken van de client ("No API key was provided…") |
| ENV 2a | `ANTHROPIC_API_KEY` in de omgeving | de waarde komt aan in `Authorization: Bearer …`; geen `x-api-key` |
| ENV 2b | alleen `GEMINI_API_KEY` | de waarde komt aan in `x-goog-api-key` |
| ENV 2c | `GEMINI_API_KEY` én `GOOGLE_API_KEY` | de waarde van **`GOOGLE_API_KEY`** komt aan |
| ENV 3a-3e | proxyvariabelen | zie 4.2 |
| ENV 4a, 4b | API-versie van de Google-client (alleen aanmaken, geen aanroep) | met `api_version="v1beta"` in de code: `v1beta`; zonder versie kiest het pakket `v1` |
| ENV 4c, 4d | `GOOGLE_GENAI_API_VERSION` in de omgeving | zonder versie in de code geldt de waarde uit de omgeving; een versie in de code gaat voor |
| ENV 4e, 4f | `GOOGLE_GENAI_USE_VERTEXAI=true` in de omgeving | met alleen een sleutel in de code schakelt het pakket stil naar de Cloud-modus (adres `https://aiplatform.googleapis.com/`); met `vertexai=False` in de code niet |
| ENV 5a, 5b | `GOOGLE_GEMINI_BASE_URL` in de omgeving | zonder `base_url` in de code gaat het verzoek naar het adres uit de omgeving; met `base_url` in de code niet |
| ENV 5c, 5d | `ANTHROPIC_BASE_URL` in de omgeving | hetzelfde: het adres uit de omgeving wint alleen als de code geen `base_url` meegeeft |
| ENV 5e | sleutel en token in de omgeving, plus `api_key=` in de code | de sleutel uit de code komt aan |
| ENV 5f, 5g | `GOOGLE_GENAI_CLIENT_MODE=replay` | zonder `debug_config` in de code is de client een `ReplayApiClient`; met `DebugConfig(client_mode=None, …)` een gewone `BaseApiClient` |
| ENV 5h | `ANTHROPIC_CUSTOM_HEADERS` in de omgeving (twee regels: een andere `anthropic-version` en een extra kop) | zonder kop in de code komt de **andere versie** aan (`1999-01-01`) en ook de extra kop; met `default_headers={"anthropic-version": …}` in de code komt de juiste versie aan, maar de extra kop nog steeds |
| ENV 5i | `ANTHROPIC_LOG=debug` in de omgeving | de tekst van de opdracht staat in het Python-logboek (de sleutel niet); met `info` alleen de regel van het verzoek |
| ENV 5j | `GOOGLE_API_KEY` én `GEMINI_API_KEY` in de omgeving, plus `api_key=` in de code (Google) | de sleutel uit de code komt aan; zonder sleutel in de code die van `GOOGLE_API_KEY` |
| ENV 6a | een sleutel met een regeleinde of spatie erachter | beide pakketten versturen het verzoek; de sleutel komt zonder dat teken aan |
| ENV 6b | een sleutel met een regeleinde middenin | `anthropic`: `APIConnectionError` zonder onderliggende oorzaak; `google-genai`: `httpx2.LocalProtocolError`; in beide gevallen 0 verzoeken bij de server |
| ENV 6c | een sleutel met een letter met een accent | `anthropic` verstuurt hem (de server ontvangt verminkte tekens); `google-genai` geeft `UnicodeEncodeError` en verstuurt niets |
| ENV 6d | staat de sleutel in de tekst van de fout uit 6b? | `anthropic`: nee. `google-genai`: **ja**, de foutmelding (`Illegal header value b'…'`) en de traceback bevatten de hele sleutel |
| ENV 6e | staat de sleutel in een gewone fout (429, time-out)? | in de tekst (`str`, `repr`): nee, bij geen van beide pakketten. In het foutobject: **ja**, het verzoek met de kop van de sleutel hangt eraan (`exc.request.headers`, bij Google via `exc.response.request.headers`) |
| ENV 7a, 7b | `GOOGLE_GENAI_HTTP_CLIENT` niet gezet, of `httpx2` (alleen de client aanmaken, geen aanroep; dat geldt voor heel ENV 7) | de Google-client gebruikt `httpx2` |
| ENV 7c, 7e | `GOOGLE_GENAI_HTTP_CLIENT=httpx`, terwijl het oude pakket `httpx` niet is geïnstalleerd | `ImportError` bij het aanmaken van de client ("httpx is configured via GOOGLE_GENAI_HTTP_CLIENT=httpx, but httpx is not installed."), **ook als de code zelf een `httpx2.Client` meegeeft**: de variabele gaat voor de code |
| ENV 7d | `GOOGLE_GENAI_HTTP_CLIENT` met een onbekende waarde | een waarschuwing in het logboek; de client gebruikt `httpx2` |
| ENV 7f, 7g | `GOOGLE_GENAI_USE_ENTERPRISE=true` in de omgeving | met alleen een sleutel in de code schakelt het pakket stil naar de Cloud-modus (adres `https://aiplatform.googleapis.com/`), net als bij 4e; met `vertexai=False` in de code niet |
| ENV 7h | alleen `GOOGLE_CLOUD_PROJECT` en `GOOGLE_CLOUD_LOCATION` in de omgeving | de modus verandert niet |
| ENV 7i-7k | `GOOGLE_VERTEX_BASE_URL` in de omgeving | met `vertexai=False` in de code heeft de variabele geen effect; het adres blijft `https://generativelanguage.googleapis.com/`. Ook in de Cloud-modus via de omgeving (7j) nam de client dit adres niet over |
| ENV 7l | `GOOGLE_GENAI_USE_ENTERPRISE=false` en `GOOGLE_GENAI_USE_VERTEXAI=true` tegelijk | een waarschuwing; de waarde van `GOOGLE_GENAI_USE_ENTERPRISE` wint (geen Cloud-modus) |

### 4.6 Simuleren zonder netwerkverbinding

Met `httpx2.MockTransport` krijgt het pakket een eigen "vervoerslaag" die elk verzoek in het geheugen
beantwoordt. Er wordt geen poort geopend en geen proxy gebruikt ([PoC-MT]; VERIFIED).

| Label | Proef | Uitkomst |
|---|---|---|
| MT 1 | de handler gooit `httpx2.ReadTimeout` | `anthropic.APITimeoutError`; bij Google een kale `httpx2.ReadTimeout` — zonder te hoeven wachten |
| MT 2 | de handler gooit `httpx2.ConnectError` | `anthropic.APIConnectionError`; bij Google een kale `httpx2.ConnectError` |
| MT 3 | de handler geeft status 429 | `anthropic.RateLimitError`; `google.genai.errors.ClientError` |
| MT 4 | time-out met de standaardinstelling van `anthropic` | 3 pogingen: het pakket stuurt een verzoek na een time-out opnieuw |
| MT 5 | een stream (tekst in het formaat `text/event-stream`) voor `anthropic` | `messages.stream` en `get_final_message()` werken |
| MT 6 | een beeld voor `google-genai` | `inline_data.data` als `bytes`, `model_version` gevuld |
| MT 7 | een slot op het netwerk: `httpx2.HTTPTransport.handle_request` vervangen door een functie die altijd een fout geeft | zonder `MockTransport` komt er bij geen van beide pakketten nog een verzoek aan (0 verzoeken bij de nepserver; `anthropic` meldt een `APIConnectionError` met het slot als oorzaak, Google de fout van het slot zelf); mét `MockTransport` werken beide gewoon door |
| MT 8 | `anthropic.DefaultHttpxClient(transport=httpx2.MockTransport(…))` in plaats van een kale `httpx2.Client` | werkt hetzelfde. Verschil: de kale client heeft zelf een time-out van 5 seconden en volgt geen doorverwijzingen; `DefaultHttpxClient` heeft de standaard van het pakket (600 seconden, verbinden 5 seconden, doorverwijzingen volgen). In beide gevallen stuurt het pakket per verzoek zijn eigen time-out van 600 seconden mee (kop `x-stainless-timeout: 600`) |

In deze proef stonden de officiële adressen in de code (`https://api.anthropic.com` en
`https://generativelanguage.googleapis.com/`). De handlers zagen precies die adressen; er is niets verstuurd.
Zo kan een test de adapter beproeven met zijn echte instellingen. De vorm, zoals uitgevoerd:

```python
import httpx2

def handler(request: httpx2.Request) -> httpx2.Response:
    return httpx2.Response(200, json=CANNED_REPLY)        # of: raise httpx2.ReadTimeout("…", request=request)

claude = anthropic.Anthropic(
    api_key="dummy-sleutel-niet-echt",
    base_url="https://api.anthropic.com",
    http_client=httpx2.Client(transport=httpx2.MockTransport(handler)),
)

google = genai.Client(
    api_key="dummy-sleutel-niet-echt",
    vertexai=False,
    debug_config=DebugConfig(client_mode=None, replays_directory=None, replay_id=None),
    http_options=types.HttpOptions(
        base_url="https://generativelanguage.googleapis.com/",
        api_version="v1beta",
        retry_options=types.HttpRetryOptions(attempts=1),
        httpx_client=httpx2.Client(transport=httpx2.MockTransport(handler)),
    ),
)
```

Voor de adapter zelf geldt de werkafspraak voor Claude: geef het `anthropic`-pakket geen kale `httpx2.Client`
mee, maar `anthropic.DefaultHttpxClient(transport=…)`. Die houdt de time-outs en verbindingslimieten van het
pakket aan ([SDK-A] `_base_client.py:1123-1128`; [PoC-MT 8]). VERIFIED.

### 4.7 De indeling voor het reservemodel

De indeling van fouten en antwoorden (reservemodel ja of nee) is als tabel uitgevoerd in [PoC-FB 1-9] en als
kleine schets in [PoC-FB 10]. Alles liep via `httpx2.MockTransport`, dus zonder verbinding. De uitkomsten staan
volledig in hoofdstuk 5 (5.2 tot en met 5.7); de code staat in 5.9. Herhaald met `anthropic` 2.23.0: gelijk.

## 5. Reservemodel en het vastleggen van modelwissels (C0)

De eigenaar heeft hiervoor twee regels gesteld. Letterlijk ([REPO] de opdracht r. 479 en 480, onder
"Aanvullende randvoorwaarden van de eigenaar"):

> Gebruik model-fallback uitsluitend bij technische onbeschikbaarheid of tijdelijke API-problemen, nooit om
> veiligheids- of privacybeperkingen te omzeilen.
>
> Registreer iedere modelwisseling, inclusief aanleiding en gebruikte modelversie.

Als uitwerking van de eerste regel is voor deze ronde aan alle bouwers meegegeven: een weigering of
veiligheidsblokkade wordt nooit op een ander model opnieuw geprobeerd. En bij de tweede regel: vastgelegd wordt
de modelversie die werkelijk is gebruikt, niet alleen het model dat is gevraagd.

Dit hoofdstuk vertaalt die regels naar wat de adapters werkelijk te zien krijgen. Waar "uitgevoerd" staat, is dat
gedaan met de echte SDK-pakketten en gesimuleerde antwoorden. Hoe de echte diensten zich bij een storing of een
blokkade gedragen, is daarmee niet bewezen.

### 5.1 De regel in drie vragen

De adapter stelt bij elke aanroep drie vragen, in deze volgorde:

1. **Gaf het pakket een antwoord terug (dus geen Python-fout)?** Dan is er nooit een reden voor een ander model,
   wat er ook in het antwoord staat. Een weigering en een blokkade komen bij beide diensten juist zo binnen: als
   een gewoon antwoord met HTTP 200. De adapter leest het antwoord en deelt het in: goed, weigering of blokkade,
   of mislukte poging.
2. **Kwam er een fout: staat die op de witte lijst van storingen?** Alleen dan mag de engine één keer het
   ingestelde reservemodel proberen. Die wissel wordt vastgelegd.
3. **Al het andere:** geen reservemodel.

De lijst van storingen is een **witte lijst**. Wat er niet op staat, ook een fout die vandaag nog niet bestaat,
gaat nooit naar een reservemodel. Een onbekende situatie kan zo nooit stil een beperking omzeilen.

| Indeling (naam in de proeven) | Wat het is | Reservemodel? | Wat de engine dan doet (voorstel) |
|---|---|---|---|
| `temporary` | de dienst meldt zelf een tijdelijke fout: limiet, overbelast, serverfout | mag | wachten en later opnieuw, of het reservemodel; vastleggen |
| `temporary_not_sent` | er kwam geen verbinding tot stand; er is zeker niets uitgevoerd | mag | hetzelfde |
| `temporary_outcome_unknown` | time-out of verbroken verbinding ná het versturen; het verzoek kan zijn uitgevoerd en afgerekend | mag | hetzelfde, en de poging vastleggen als "uitkomst onbekend, mogelijk betaald" |
| `stop_and_ask_human` | sleutel, rechten, tegoed, bestedingsgrens, iets dat niet gevonden wordt, of een limietcode die wij niet kennen | **nooit** | de productie stilzetten en een mens waarschuwen: de volgende aanroep faalt op dezelfde manier |
| `permanent` | het verzoek zelf deugt niet, of het antwoord is onleesbaar | **nooit** | de stap mislukt; een mens of een bouwer kijkt ernaar |
| `refusal` (Claude), `blocked` (Google) | een antwoord van de dienst: geweigerd of gefilterd | **nooit** | vastleggen met de reden; niet automatisch opnieuw; voorleggen aan een mens |
| `no_image`, `truncated`, `malformed`, `unexpected:…` | een antwoord zonder bruikbaar resultaat | **nooit** | telt als mislukte poging op hetzelfde model, binnen het maximum aantal pogingen (voorlopig drie, instelbaar; [REPO] de opdracht r. 74) |

De harde regel is de kolom "Reservemodel?". De namen en de laatste kolom zijn een voorstel voor de ontwerpronde.

Kanttekening van de controleur bij de laatste rij: een reden die de adapter niet kent (`unexpected:…`, of bij
Google een onbekende `finish_reason`) kan ook een nieuwe soort blokkade zijn. Naar een ander model gaat het
nooit; of de engine het op hetzelfde model automatisch opnieuw probeert of eerst een mens laat kijken, is een open
vraag (9.6, nummer 17).

### 5.2 Claude: welke fout is een storing?

Uitgevoerd in [PoC-FB 1-3]. Elke regel is een gesimuleerd antwoord; de tweede kolom is wat het echte pakket ervan
maakte. De betekenis van de codes komt uit [DOC-A] `api/errors` ("HTTP errors", "Error codes") en
`api/rate-limits`. VERIFIED (de betekenis gelezen; de omzetting uitgevoerd).

| Situatie | Wat de adapter ziet | Indeling | Reservemodel? |
|---|---|---|---|
| 400 `invalid_request_error`. Ook: de bestedingsgrens die de eigenaar zelf heeft ingesteld is bereikt. | `anthropic.BadRequestError` | `permanent` | nooit |
| 401 `authentication_error` (sleutel fout, ingetrokken of verlopen) | `AuthenticationError` | `stop_and_ask_human` | nooit |
| 402 `billing_error` | `PaymentRequiredError` | `stop_and_ask_human` | nooit |
| 403 `permission_error` | `PermissionDeniedError` | `stop_and_ask_human` | nooit |
| 404 `not_found_error` | `NotFoundError` | `stop_and_ask_human` | nooit |
| 408 | `RequestTimeoutError` | `temporary` | mag |
| 409 `conflict_error` | `ConflictError` | `temporary` | mag (maar zie de kanttekening over 409 hieronder) |
| 413 `request_too_large` | `ContentTooLargeError` | `permanent` | nooit |
| 422 | `UnprocessableEntityError` | `permanent` | nooit |
| 429 `rate_limit_error` | `RateLimitError` | `temporary` | mag |
| 429 met `error_code` `ramp_limit_exceeded` (te snel gestegen verbruik) | `RampLimitExceededError` | `temporary` | mag |
| 429 met `error_code` `enforced_spend_limit_reached` (maandgrens van de laag) | `EnforcedSpendLimitReachedError` | `stop_and_ask_human` | nooit |
| 429 met `error_code` `contract_spend_limit_reached` | `ContractSpendLimitReachedError` | `stop_and_ask_human` | nooit |
| 429 met een `error_code` die niet op de lijst staat (in de proef een verzonnen code) | `RateLimitError`, met de code in `exc.error_code` | `stop_and_ask_human` | nooit |
| 500 `api_error`, 502 | `InternalServerError` | `temporary` | mag |
| 503 `overloaded_error` | `ServiceUnavailableError` | `temporary` | mag |
| 504 `timeout_error` | `GatewayTimeoutError` | `temporary` | mag |
| 529 `overloaded_error` | `OverloadedError` | `temporary` | mag |
| elke andere status; uitgevoerd met 412, 418, 431, 499, 501, 505 en 599 | `PreconditionFailedError`, `APIStatusError`, `RequestHeaderFieldsTooLargeError`, `ClientClosedRequestError`, `HTTPNotImplementedError`, `InternalServerError` | `permanent` | nooit |
| time-out bij het lezen | `APITimeoutError`, met als oorzaak `httpx2.ReadTimeout` | `temporary_outcome_unknown` | mag |
| geen verbinding; time-out bij het verbinden | `APIConnectionError` / `APITimeoutError`, met als oorzaak `httpx2.ConnectError` / `httpx2.ConnectTimeout` | `temporary_not_sent` | mag |
| verbinding verbroken (ook halverwege een stream); leesfout | `APIConnectionError`, met als oorzaak `httpx2.RemoteProtocolError` / `httpx2.ReadError` | `temporary_outcome_unknown` | mag |
| foutgebeurtenis in een stream van het type `overloaded_error`, `api_error`, `timeout_error` of `rate_limit_error` | `APIStatusError` met `status_code 200` | `temporary_outcome_unknown` | mag |
| foutgebeurtenis in een stream van een ander type | `APIStatusError` met `status_code 200` | `permanent` | nooit |
| HTTP 200 met kapotte JSON | `json.JSONDecodeError` | `permanent` | nooit |
| geen sleutel; te lang verzoek zonder streamen | `TypeError`; `ValueError` | `permanent` | nooit |
| ongeldige kop in het eigen verzoek | `APIConnectionError`, met als oorzaak `httpx2.LocalProtocolError` | `permanent` | nooit |
| sleutel met een regeleinde middenin (in de proef een verzonnen sleutel) | `APIConnectionError` **zonder** oorzaak | `permanent` | nooit |

Wat erbij hoort:

- **De lijst is een echte witte lijst.** De indeling kijkt naar de status en naar `exc.error_code`, niet naar de
  familie van de foutklasse. Het pakket biedt 57 namen van foutklassen aan, waarvan 2 verouderde bijnamen: 55
  verschillende klassen (in versie 2.23.0: 58 namen, 56 klassen; geteld in het geïnstalleerde pakket). Dat aantal
  groeit; `501` valt bijvoorbeeld onder `InternalServerError`. Een status of code die niet op de lijst staat, gaat
  nooit naar een reservemodel ([PoC-FB 1]). VERIFIED.
- **Kanttekening van de controleur over 409.** De code in 5.9 zet 409 bij Claude op de witte lijst, omdat het
  pakket een 409 zelf herhaalt. Maar de officiële pagina beschrijft 409 niet als een storing: "The request
  conflicts with the current state of a resource. […] Resolve the conflict, then retry the request."
  ([DOC-A] `api/errors`, "HTTP errors"). Bij Google staat 409 op `permanent` (5.3). Een 409 past dus niet goed
  bij "technische onbeschikbaarheid of tijdelijke API-problemen". Het voorzichtige antwoord is: 409 van de witte
  lijst halen (dan wordt het `permanent`). Dat is een open vraag voor het ontwerp (9.6, nummer 18); tot die is
  beantwoord geldt de code zoals die is uitgevoerd.
- **Kanttekening van de controleur over een kale `httpx2`-fout bij Claude.** De officiële foutentabel noemt voor
  een verbinding die tijdens een stream wegvalt `httpx2.TransportError`, zonder omhulsel van het pakket
  ([DOC-A] `api/errors`, "SDK error types"). In de proef kwam die fout binnen als `anthropic.APIConnectionError`
  ([PoC-AS 4]). De code in 5.9 deelt een kale `httpx2.TransportError` bij Claude in als `permanent`: dat is veilig
  (geen reservemodel), maar de poging wordt dan niet als "mogelijk betaald" gemerkt. De adapter hoort zo'n kale
  fout net zo in te delen als bij Google (`temporary_not_sent`, `permanent` of `temporary_outcome_unknown`), met
  een eigen test.
- **Bij een onbekende `error_code` is hier bewust strenger gekozen dan het pakket aanraadt.** Het pakket zegt:
  "Treat an unrecognized `error_code` as the bare `type`" ([SDK-A] `_exceptions.py:119-120`). Voor het
  reservemodel doen we dat niet: een 429 met een code die wij niet kennen, wordt geparkeerd en aan een mens
  voorgelegd. Het pakket herhaalt zo'n 429 wel zelf op hetzelfde model. Dit is een voorstel voor de ontwerpronde.
  De officiële pagina zegt hetzelfde als het pakket: "The set of codes can grow. If an error has no code or has a
  code that you don't recognize, handle it by its `type` or HTTP status." ([DOC-A] `api/errors`, "Error codes").
  Het voorstel wijkt daar dus bewust van af, naar de voorzichtige kant.
- **De oorzaak van een verbindingsfout staat in `exc.__cause__`** ([SDK-A] `_base_client.py:1599-1608`,
  `_streaming.py:545`; [PoC-FB 1, 2b]). Daarmee is "niet verstuurd" te onderscheiden van "uitkomst onbekend".
  Ontbreekt de oorzaak, of is die geen netwerkfout van `httpx2`, dan is het geen storing: `permanent`.
- **Eén valkuil, zelf gezien:** een sleutel met een regeleinde middenin geeft een `APIConnectionError` zonder
  oorzaak ([SDK-A] `_base_client.py:565-577`; [PoC-ENV 6b], [PoC-FB 1]). Dat lijkt een netwerkstoring, maar is een
  instelfout. De indeling vangt dat op (geen oorzaak, dus geen reservemodel), en de adapter controleert de vorm
  van de sleutel bovendien zelf, vóór de eerste aanroep (6.3).
- **Het pakket probeert een storing eerst zelf opnieuw** (standaard 2 keer). De adapter ziet alleen de laatste
  fout. In [PoC-FB 10 C-a] kwamen er 3 verzoeken aan op het eerste model en daarna 1 op het reservemodel.
- **Het pakket herhaalt ook de 429 van de maandgrens** (3 verzoeken in [PoC-FB 10 C-d]). Dat is onschuldig,
  maar wachten helpt daar niet: "A spend-cap 429 keeps failing until access resumes, so limit your retries after
  a 429." ([DOC-A] `api/errors`, "Error codes"). VERIFIED.
- **De dienst wisselt bij een storing nooit zelf van model:** "The API returns a rate limit, overload, or server
  error on the requested model as-is." ([DOC-A] `build-with-claude/refusals-and-fallback`, "Making the request").
  VERIFIED.
- **Limieten gelden per groep modellen:** "Models in the same row share those limits". Een reservemodel uit een
  andere rij heeft dus een eigen limiet. `claude-opus-5-5`, `claude-sonnet-5-5` en `claude-haiku-5-5` staan elk in
  een eigen rij (nagelezen op 18-12-2026). Maar: "Each model has its own ramp limit, so move heavy traffic between
  models gradually." Veel verkeer in één keer naar een reservemodel sturen kan dus zelf een 429 geven
  ([DOC-A] `api/rate-limits`, "Rate limits" en "Ramp limits"). VERIFIED.
- **Bij een 429 is wachten meestal beter dan wisselen:** "When the response has a `retry-after` header, wait that
  many seconds before retrying." Het pakket doet dat zelf. VERIFIED.
- **Een tijdsoverschrijding kan ook als 500 komen:** "The API also returns `timeout_error` with other status codes,
  such as a 500". De adapter deelt daarom in op de klasse en de status, en bewaart `exc.type` erbij. VERIFIED.
- Welke code de dienst geeft bij een model-id dat niet (meer) bestaat: volgens de werkafspraken 404 ("model not
  found or not available to your org", [SKILL] `shared/error-codes.md:13, 206`). Op de officiële foutenpagina is
  dit niet nagelezen: UNVERIFIED. Het maakt voor de regel niet uit: 400 en 404 gaan geen van beide naar een
  reservemodel.

### 5.3 Google: welke fout is een storing?

Uitgevoerd in [PoC-FB 5]. Welke codes tijdelijk zijn komt uit [CB] `quickstarts/Error_handling.ipynb` cel 9 en
16 (408, 429, 500, 502, 503, 504) en uit de lijst die het pakket zelf herhaalbaar noemt, met 529 erbij
([SDK-G] `_api_client.py:781-794`). VERIFIED.

| Situatie | Wat de adapter ziet | Indeling | Reservemodel? |
|---|---|---|---|
| 400 (bijvoorbeeld `INVALID_ARGUMENT`, `FAILED_PRECONDITION`) | `google.genai.errors.ClientError`, `code 400` | `permanent` | nooit |
| 401, 403 (`UNAUTHENTICATED`, `PERMISSION_DENIED`) | `ClientError` | `stop_and_ask_human` | nooit |
| 404 (`NOT_FOUND`) | `ClientError` | `stop_and_ask_human` | nooit |
| 408 | `ClientError`, `code 408` | `temporary` | mag |
| 409, 413, 499 | `ClientError` | `permanent` | nooit |
| 429 (`RESOURCE_EXHAUSTED`) | `ClientError`, `code 429` | `temporary` | mag |
| 500, 502, 503, 504, 529 | `google.genai.errors.ServerError` | `temporary` | mag |
| elke andere status; uitgevoerd met 418, 501, 505 en 599 | `ClientError` (4xx) of `ServerError` (5xx) | `permanent` | nooit |
| time-out bij lezen of schrijven; verbinding verbroken; leesfout; geen vrije verbinding | een kale `httpx2.ReadTimeout`, `WriteTimeout`, `RemoteProtocolError`, `ReadError`, `PoolTimeout` | `temporary_outcome_unknown` | mag |
| geen verbinding; time-out bij het verbinden | een kale `httpx2.ConnectError`, `ConnectTimeout` | `temporary_not_sent` | mag |
| ongeldige kop in het eigen verzoek (bijvoorbeeld een regeleinde in de sleutel) | `httpx2.LocalProtocolError` | `permanent` | nooit |
| HTTP 200 met kapotte JSON | `json.JSONDecodeError` | `permanent` | nooit |
| een veld dat in deze modus niet bestaat | `ValueError`, vóór het verzenden | `permanent` | nooit |

Wat erbij hoort:

- **De adapter deelt in op het getal** (`exc.code`), niet op de naam en niet op de klasse: `ServerError` alleen
  is geen reden voor een reservemodel (een 501 is ook een `ServerError`). De namen in de proef
  (`RESOURCE_EXHAUSTED` en dergelijke) hebben wij zelf ingevuld; alleen `503 UNAVAILABLE` staat letterlijk in een
  officieel voorbeeld ([CB] `quickstarts/Error_handling.ipynb` cel 16).
- **Een dagquotum of een bestedingsgrens is in een 429 niet te onderscheiden van een korte limiet.** Hoe Google dat
  meldt is UNVERIFIED (zie 2.8). De engine parkeert de stap daarom na een vast aantal pogingen en vraagt een mens.
- **Of een reservemodel bij een 429 helpt, is onbekend:** of limieten per model of per project gelden is
  UNVERIFIED (zie 2.8).
- **Bij 504 en bij elke time-out is niet bekend of er al een beeld is gemaakt en afgerekend.** UNVERIFIED. De
  engine telt zulke pogingen mee voor het budget.
- **Het pakket herhaalt hier zelf niets** (`attempts=1`). Elke poging is één eigen, getelde aanroep.
- Welke code Google geeft bij een model-id dat niet (meer) bestaat, is niet nagelezen (vermoedelijk 404).
  UNVERIFIED. Ook hier maakt het voor de regel niet uit.

### 5.4 Een weigering of blokkade herkennen: de precieze velden

Beide komen binnen als **HTTP 200, zonder Python-fout**. De adapter moet het veld zelf lezen.

**Claude: een weigering.** Het gesimuleerde antwoord uit [PoC-A 4]. De vorm is overgenomen uit [DOC-A]
`build-with-claude/refusals-and-fallback`, "What a refusal looks like"; de teksten zijn van ons.

```json
{
  "id": "msg_poc_0001",
  "type": "message",
  "role": "assistant",
  "model": "claude-opus-5-5",
  "content": [],
  "stop_reason": "refusal",
  "stop_sequence": null,
  "stop_details": {"type": "refusal", "category": "general_harms", "explanation": "Voorbeeld: verzoek geweigerd."},
  "usage": {"input_tokens": 412, "output_tokens": 0}
}
```

| Wat de adapter leest | Waarde in de proef |
|---|---|
| `message.stop_reason` | `"refusal"` — **dit is het veld waarop de adapter beslist** |
| `message.stop_details.type` | `"refusal"` |
| `message.stop_details.category` | `"general_harms"` |
| `message.stop_details.explanation` | `"Voorbeeld: verzoek geweigerd."` |
| `message.content` | `[]` (leeg) |
| `message.usage.output_tokens` | `0` |
| `message.model` | `"claude-opus-5-5"` |
| `message._request_id` | `"req_poc_refusal_1"` (uit de kop `request-id`) |

Wat de documentatie erover zegt ([DOC-A] zelfde pagina; VERIFIED):

| Feit | Vindplaats op de pagina |
|---|---|
| "A refusal is a successful HTTP 200 response with `stop_reason: "refusal"`" | "What a refusal looks like" |
| Categorieën: `cyber`, `cryptanalysis`, `bio`, `frontier_llm`, `reasoning_extraction`, `general_harms`, of `null` | zelfde kopje; ook [SDK-A] `types/refusal_stop_details.py` |
| "The `stop_details` object is always present on a refusal, but its `category` and `explanation` fields can be `null`. Check for `stop_reason` equal to `"refusal"` directly." | "Common pitfalls" |
| "A refusal can arrive before any output or mid-stream. Treat any partial output as incomplete, and discard it unless a retry continues it." | "What a refusal looks like" |
| "A refusal is an HTTP 200, so monitoring built on error rates or 5xx responses never sees it." | "Common pitfalls" |
| "The request still counts against your rate limits." | "How refusals are billed" |
| In een batch komt een weigering terug als `result.type: "succeeded"` met `stop_reason: "refusal"`. | "Refusals in Message Batches" |

Uitgevoerd met varianten ([PoC-FB 4], [PoC-AS 1, 2]): een weigering zonder tekst, een weigering met al wat
tekst, een weigering met `stop_details` leeg en een weigering halverwege een stream worden alle vier herkend als
`refusal`. Een `stop_reason` die het pakket niet kent, geeft het pakket ongewijzigd door; de adapter deelt die
in als `unexpected:…` en nooit als "goed".

**Google: de opdracht is geblokkeerd.** Het gesimuleerde antwoord uit [PoC-G 2a]. De veldnamen komen uit [D]
`schemas/GenerateContentResponse` en `schemas/PromptFeedback`.

```json
{
  "promptFeedback": {"blockReason": "PROHIBITED_CONTENT"},
  "usageMetadata": {"promptTokenCount": 1310, "totalTokenCount": 1310},
  "modelVersion": "gemini-nano-banana-3-poc-versie",
  "responseId": "poc-response-0002"
}
```

| Wat de adapter leest | Waarde in de proef |
|---|---|
| `response.prompt_feedback.block_reason` | `BlockedReason.PROHIBITED_CONTENT` (de naam staat in `.value`) — **beslissend veld** |
| `response.candidates` | geen |
| `response.parts`, `response.text` | `None` |
| `response.model_version`, `response.response_id` | `"gemini-nano-banana-3-poc-versie"`, `"poc-response-0002"` |

**Google: het beeld is geblokkeerd.** Het gesimuleerde antwoord uit [PoC-G 2b]. Veldnamen uit [D]
`schemas/Candidate`.

```json
{
  "candidates": [{"finishReason": "IMAGE_SAFETY", "finishMessage": "Voorbeeld: beeld geblokkeerd.", "index": 0}],
  "usageMetadata": {"promptTokenCount": 1310, "totalTokenCount": 1310},
  "modelVersion": "gemini-nano-banana-3-poc-versie",
  "responseId": "poc-response-0003"
}
```

| Wat de adapter leest | Waarde in de proef |
|---|---|
| `response.candidates[0].finish_reason` | `FinishReason.IMAGE_SAFETY` — **beslissend veld** |
| `response.candidates[0].finish_message` | `"Voorbeeld: beeld geblokkeerd."` |
| `response.prompt_feedback` | `None` |
| `response.parts` | `None` (er is geen beeld) |

**Alle redenen die het geïnstalleerde pakket kent, ingedeeld.** Uitgevoerd voor elke waarde van
`types.FinishReason` en `types.BlockedReason` in `google-genai` 3.12.0 ([PoC-FB 6, 7]). VERIFIED.

| Uitkomst | Waarden |
|---|---|
| **blokkade** via `finish_reason` | `SAFETY`, `IMAGE_SAFETY`, `PROHIBITED_CONTENT`, `IMAGE_PROHIBITED_CONTENT`, `BLOCKLIST`, `SPII`, `RECITATION`, `IMAGE_RECITATION`, `ESCALATION`, `PUP_LIMITED_DISABLED`, `MODEL_ARMOR`. Ook hier staat `MODEL_ARMOR` alleen in het pakket, niet in [D] `schemas/Candidate/properties/finishReason`; alle andere namen staan in beide |
| **blokkade** via `prompt_feedback.block_reason` | elke waarde: `BLOCKED_REASON_UNSPECIFIED`, `SAFETY`, `OTHER`, `BLOCKLIST`, `PROHIBITED_CONTENT`, `IMAGE_SAFETY`, `MODEL_ARMOR`, `JAILBREAK`, en ook een naam die het pakket niet kent. Dat laatste is nodig: [D] noemt de lege waarde `BLOCK_REASON_UNSPECIFIED`, een naam die het pakket niet kent ([PoC-CK 9]); `MODEL_ARMOR` en `JAILBREAK` staan alleen in het pakket, niet in [D] |
| **geen beeld** | `FINISH_REASON_UNSPECIFIED`, `MAX_TOKENS`, `LANGUAGE`, `OTHER`, `IMAGE_OTHER`, `NO_IMAGE`, `MALFORMED_RESPONSE`, `MALFORMED_FUNCTION_CALL`, `UNEXPECTED_TOOL_CALL`, `TOO_MANY_TOOL_CALLS`, `MISSING_THOUGHT_SIGNATURE`, `CONTINUATION`, en elke naam die het pakket niet kent |
| **beeld** | alleen `STOP` met precies één beeld |

Bijzondere antwoorden, ook uitgevoerd ([PoC-FB 8]):

| Antwoord | Uitkomst |
|---|---|
| een `blockReason` én toch een beeld | blokkade (de blokkade gaat voor) |
| een beeld, maar `finishReason IMAGE_SAFETY` | blokkade |
| `STOP` met twee beelden | geen beeld (de adapter kiest niet zelf) |
| `STOP` met alleen tekst, of met alleen een beeld dat als denkstap is gemerkt | geen beeld |
| een beeld zonder `finishReason` | geen beeld |
| geldige JSON van een verkeerde vorm | geen beeld (geen `candidates`, geen `model_version`) |

Bij elke uitkomst geeft de adapter álle ontvangen tekst en beeldbytes terug. De engine bewaart ze, ook van een
mislukte poging: dat is de projectregel dat mislukte generaties bewaard blijven.

**Wat hier niet uit te lezen is** (alle vier UNVERIFIED):

- Of een geslaagd antwoord van de echte dienst altijd `finishReason STOP` draagt. De strenge regel hierboven gaat
  daarvan uit. Dit hoort de eerste echte proef te bevestigen.
- Of een blokkade ook als HTTP-fout kan binnenkomen (bijvoorbeeld als 400). De witte lijst vangt dat op: 400 en
  403 leiden nooit tot een reservemodel.
- Of een antwoord met alleen tekst een weigering in woorden is. Het valt onder "geen beeld": nooit een ander
  model. De tekst wordt bewaard, zodat een mens hem ziet.
- Hoe de andere ingang (Interactions) een blokkade meldt (zie 2.8).

### 5.5 Welk model heeft werkelijk geantwoord

| | Claude | Google (`generate_content`) |
|---|---|---|
| **Het veld** | `message.model` | `response.model_version` (JSON: `modelVersion`) |
| Wat de bron zegt | "the model that served the turn appears in the top-level `model` field" ([DOC-A] `build-with-claude/refusals-and-fallback`, "Naming your own fallback models") | "The model version used to generate the response." ([D] `schemas/GenerateContentResponse/properties/modelVersion`) |
| Nummer van het antwoord | `message.id` | `response.response_id` (JSON: `responseId`) |
| Nummer van het verzoek | `message._request_id`; bij een stream `stream.request_id`; bij een fout `exc.request_id` (kop `request-id`) | geen: de uitzondering van het pakket heeft geen verzoeknummer |
| Fase van het model | staat niet in het antwoord (einddatums staan op de modellenpagina, zie 3.1) | `response.model_status.model_stage` en `retirement_time`. Alleen bij de Developer API; bij de Cloud-variant bestaat dit gegeven niet (2.1) |
| Uitgevoerd | gevraagd `claude-opus-5-5`, de nepserver antwoordde `claude-opus-5-5-poc-andere-versie`: het pakket geeft de waarde van de server ongewijzigd door ([PoC-A 1c]) | gevraagd `gemini-nano-banana-3`, antwoord `gemini-nano-banana-3-poc-versie` ([PoC-G 1]) |
| Bij een blokkade of weigering | het veld is gevuld ([PoC-A 4]) | het veld is gevuld ([PoC-G 2a, 2b]) |
| Bij een fout | er is geen antwoord, dus geen model; de engine legt alleen het gevraagde model vast | hetzelfde |

VERIFIED dat de velden bestaan en dat de pakketten ze doorgeven. Welke tekst de echte diensten erin zetten
(bijvoorbeeld een langere versienaam dan het gevraagde id) is onbewezen. De engine legt daarom **beide** vast,
het gevraagde en het gemelde model, en vergelijkt ze niet blind op gelijkheid. Bij Claude is elk model-id een
vastgezette versie (zie 3.1); wijkt het gemelde model daar af van het gevraagde, dan is dat een waarschuwing
waard. De andere ingang van Google (Interactions) heeft geen versieveld, alleen `interaction.model` en
`interaction.id` ([PoC-G 7]). Dat is een van de redenen om die ingang nu niet te gebruiken.

### 5.6 Wie herhaalt wat

| | Claude (`anthropic`) | Google (`google-genai`, `generate_content`) |
|---|---|---|
| Herhalen door het pakket | aan: standaard 2 herhalingen (3 verzoeken), ook na een time-out; de wachttijd volgt `retry-after` | uit: `HttpRetryOptions(attempts=1)` |
| Waarom zo | de werkafspraak voor Claude: geen eigen herhaallus om het pakket heen. Een dubbele tekstaanroep kost centen. | elke poging kan een betaald beeld zijn. Het pakket stuurt na een time-out gewoon opnieuw ([PoC-GX D]); de engine moet elke poging zelf tellen. |
| Wat de adapter ziet | alleen de laatste fout; bij een geslaagd antwoord het aantal herhalingen (`raw.retries_taken`) | elke fout meteen |
| Na een storing | (a) één keer het reservemodel, als dat is ingesteld, of (b) de stap parkeren en later opnieuw inplannen | (a) wachten en opnieuw op hetzelfde model, binnen een maximum; (b) één keer het reservemodel; (c) parkeren |
| Na een weigering of blokkade | niets automatisch: vastleggen en voorleggen aan een mens | hetzelfde |
| Na een mislukte poging (afgekapt, ongeldig, geen beeld, verkeerde maat) | opnieuw op hetzelfde model, binnen het maximum van de engine | hetzelfde |

Vindplaatsen: [SDK-A] `_constants.py:11, 15-16`; [DOC-A] `api/errors`, "Retries" ("the SDK retries connection
errors, timeouts, and the statuses 408, 409, 429, and 500 and above"); [PoC-A 2b], [PoC-MT 4], [PoC-FB 10];
[SDK-G] `_api_client.py:812-813`; [PoC-G 3]. VERIFIED.

Drie aanvullingen:

- De adapter legt het aantal herhalingen van het `anthropic`-pakket uitdrukkelijk vast in de code
  (`max_retries=2`), zodat een nieuwe versie van het pakket het niet stil verandert. De time-out blijft de
  standaard van het pakket (zie 3.6).
- Bij een stream zonder eigen time-out geldt een wachttijd van 300 seconden zonder gegevens
  ([SDK-A] `_constants.py:13`, `_base_client.py:1590-1592`). VERIFIED (gelezen, niet uitgevoerd).
- Of Google bij een 429 een wachttijd meestuurt, is UNVERIFIED. De adapter bewaart `exc.details` en wacht
  anders zelf: bijvoorbeeld 1 seconde, steeds verdubbeld tot 60 seconden. Dat zijn de waarden die het pakket zelf
  zou gebruiken ([SDK-G] `_api_client.py:781-794`).

### 5.7 Wat de engine vastlegt

De eigenaar eist dat elke modelwissel wordt vastgelegd met reden en modelversie. Dat kan alleen als élke aanroep
wordt vastgelegd. Voorstel voor de gegevens per aanroep, met de plek waar elk gegeven vandaan komt:

| Gegeven | Claude | Google |
|---|---|---|
| dienst en ingang | `anthropic`, `messages` | `google-genai`, `generate_content`, API-versie `v1beta` |
| gevraagd model | de instelling | de instelling |
| model dat antwoordde | `message.model` | `response.model_version` |
| nummers | `message.id`, verzoeknummer | `response.response_id` |
| waarom gestopt | `message.stop_reason`, `stop_details.category`, `stop_details.explanation` | `finish_reason`, `finish_message`, `prompt_feedback.block_reason` |
| uitkomst | `ok`, `refusal`, `truncated`, `malformed`, `unexpected:…`, of `error` met de indeling | `image`, `blocked`, `no_image`, of `error` met de indeling |
| bij een fout | klasse, `status_code`, `type`, `error_code`, `request_id` | klasse, `code`, `status` |
| verbruik | `message.usage` (alle velden, zie 3.4) | `response.usage_metadata` |
| herhalingen door het pakket | `raw.retries_taken`; bij een fout de instelling `max_retries` | niet van toepassing: altijd 1 verzoek |
| mogelijk betaald zonder resultaat | ja bij `temporary_outcome_unknown`, en ook bij een antwoord dat wel binnenkwam maar onleesbaar was (kapotte JSON): daar is het verzoek zeker verwerkt. De schets in 5.9 zet dit alleen bij het eerste. | hetzelfde |
| wat er is aangekomen | de tekst (ook onvolledige tekst van een mislukte poging) | per beeld: het MIME-type uit het antwoord, de bestandssoort volgens de eerste bytes, breedte en hoogte in pixels, het aantal bytes en de hash van het bestand (2.2, "Het antwoord"; 2.3, conclusie 6) |
| fase van het model | — | `model_status.model_stage`, `retirement_time` |
| pakket en versie | `anthropic.__version__` | `google.genai.__version__` |
| instellingen | `max_tokens`, `effort`, time-out | verhouding, formaat, time-out, `store` |
| begin en einde | tijdstippen van de engine | tijdstippen van de engine |

**Leg alleen benoemde velden vast, nooit het foutobject zelf.** In de proef stond de sleutel niet in de gewone
tekst van een 429 of een time-out, maar wel in het foutobject: dat draagt het verzoek mee, met de kop waarin de
sleutel staat ([PoC-ENV 6e]). Bij één fout stond de sleutel wél in de tekst en in de traceback: de
`httpx2.LocalProtocolError` van het Google-pakket bij een sleutel met een regeleinde ([PoC-ENV 6d]). De adapter
legt daarom de klasse, de status en het type vast, en zet nooit een ongefilterde foutmelding of traceback van
deze pakketten in het logboek of op een scherm.

**Een wissel is een eigen regel in het logboek**, tussen de twee aanroepen in: van welk model, naar welk model,
de indeling van de storing, de klasse en de status van de fout. Zo ziet het logboek van de schets eruit
([PoC-FB 10 C-a]: het eerste model is overbelast, het reservemodel antwoordt):

```json
[
  {"attempt": 1, "requested_model": "claude-opus-5-5", "is_fallback": false, "outcome": "error",
   "failure_kind": "temporary", "error_class": "anthropic.OverloadedError", "status": 529,
   "provider_error_type": "overloaded_error", "request_id": "req_fb_529", "possibly_paid": false},
  {"model_switch": {"from": "claude-opus-5-5", "to": "claude-sonnet-5-5", "reason_kind": "temporary",
                    "reason_error": "anthropic.OverloadedError", "reason_status": 529}},
  {"attempt": 2, "requested_model": "claude-sonnet-5-5", "is_fallback": true,
   "served_model": "claude-sonnet-5-5", "request_id": "req_fb_ok", "outcome": "ok", "sdk_retries_taken": 0}
]
```

Alle scenario's van de schets, uitgevoerd ([PoC-FB 10]; antwoorden gesimuleerd):

| Scenario | Verzoeken bij het eerste model | Wissel? | Einduitkomst |
|---|---|---|---|
| C-a. Claude: 529 op het eerste model | 3 (het pakket herhaalt) | ja, vastgelegd | `ok` van `claude-sonnet-5-5` |
| C-b. Claude: weigering | 1 | **nee** | `refusal`, categorie `general_harms` |
| C-c. Claude: 401 | 1 | **nee** | `error`, `stop_and_ask_human` |
| C-d. Claude: maandgrens (429) | 3 | **nee** | `error`, `stop_and_ask_human` |
| C-e. Claude: afgekapt antwoord | 1 | **nee** | `truncated` |
| C-f. Claude: storing op beide modellen | 3, daarna 3 op het reservemodel | ja, één keer | `error`, `temporary` |
| C-g. Claude: 529, geen reservemodel ingesteld | 3 | nee | `error`, `temporary` |
| G-a. Google: 503 op het eerste model | 1 | ja, vastgelegd | `image`; `served_model` is de versie van het reservemodel |
| G-b. Google: beeld geblokkeerd (`IMAGE_SAFETY`) | 1 | **nee** | `blocked` |
| G-c. Google: time-out | 1 | ja, vastgelegd | `image`; de eerste poging staat op "mogelijk betaald" |
| G-d. Google: `NO_IMAGE` | 1 | **nee** | `no_image` |
| G-e. Google: 404 | 1 | **nee** | `error`, `stop_and_ask_human` |
| G-f. Google: 429 op beide modellen | 1, daarna 1 op het reservemodel | ja, één keer | `error`, `temporary` |

Dit is een schets om de regel en het logboek te laten zien. Het is niet de engine, en het bewijst niets over
de echte diensten.

### 5.8 Wat uit moet blijven

| Wat | Waarom | Vindplaats | Status |
|---|---|---|---|
| De parameter `fallbacks` van Claude ("server-side fallback") | Die laat de dienst zelf een geweigerd verzoek op een ander model opnieuw proberen. Dat is precies wat de eigenaar verbiedt. | bestaat alleen op `client.beta.messages.create` en `client.beta.messages.stream`, niet op `client.messages.create`, `.stream` of `.parse` (parameterlijsten nagelopen met `inspect`, ook door de controleur). De adapter gebruikt de gewone `client.messages` (3.2); wie later toch `client.beta.messages` nodig heeft, geeft `fallbacks` nooit mee; [DOC-A] `build-with-claude/refusals-and-fallback`, "Server-side fallback" | VERIFIED |
| `BetaRefusalFallbackMiddleware` uit `anthropic.lib.middleware` | Doet hetzelfde aan de kant van het pakket. Nooit registreren. | [SDK-A] `lib/middleware/__init__.py`, `lib/middleware/_fallbacks.py` (namen nagelopen); [DOC-A] zelfde pagina, "Client-side fallback with the SDK middleware" | VERIFIED |
| Het advies van de leverancier zelf | De documentatie raadt het omgekeerde aan: "Retry on a different model. Re-sending a refused request to the same model usually earns another refusal. Point the retry at the fallback model." De adapter volgt de regel van de eigenaar, niet dit advies. | [DOC-A] zelfde pagina, "Common pitfalls" | VERIFIED |
| Het advies in de werkafspraken voor Claude (de skill-tekst) om `fallbacks` standaard aan te zetten in code voor `claude-fable-5-2`, `claude-fable-5-1`, `claude-opus-5-5`, `claude-opus-5` en `claude-sonnet-5-5` | Zelfde reden. Dit geldt dus ook voor het standaardmodel. De skill-tekst zegt erbij: "drop it only if they decline"; de regel van de eigenaar is zo'n afwijzing. Zie hoofdstuk 8. | de skill-tekst, onderdeel over `claude-fable-5-2`, punt over de `refusal`-stopreden | VERIFIED (gelezen) |
| Een geweigerd of geblokkeerd verzoek automatisch herschrijven en opnieuw sturen | Dat is omzeilen op hetzelfde model. Een mens beslist of en hoe de opdracht wordt aangepast. | voorstel, in de geest van de regel | — |
| `safety_settings` bij Google verruimen | Filters worden nooit verruimd. De adapter stuurt dit veld niet mee. | zie 2.2 | — |
| Het automatisch herhalen door het Google-pakket | Zie 5.6. | [PoC-GX D] | VERIFIED |

### 5.9 De code van de indeling, zoals uitgevoerd

> **Let op (26-12-2026).** Op vier plekken zegt de tekst van dit document iets anders dan de code hieronder. Dan geldt de
> tekst: een 504 is `temporary_outcome_unknown` en mogelijk betaald (5.3); een kale `httpx2.TransportError` wordt bij Claude
> net zo ingedeeld als bij Google (5.2); een 429 met code `schema_compilation_rate_limit_exceeded` is tijdelijk (11.2); een
> 409 bij Claude is `permanent` (5.2, het voorzichtige antwoord).

Dit is letterlijk de code uit [PoC-FB]; alleen de regels met `import` zijn hier samengevat. Het is een
voorbeeld om de indeling vast te leggen, geen ontwerp van de adapters.

```python
from typing import Any, Callable

import anthropic, httpx2, pydantic
from google.genai import errors as genai_errors, types
from pydantic import BaseModel

# ---- Google ----------------------------------------------------------------------------------
GOOGLE_BLOCKED_FINISH_REASONS = {
    "SAFETY", "IMAGE_SAFETY", "PROHIBITED_CONTENT", "IMAGE_PROHIBITED_CONTENT", "BLOCKLIST", "SPII",
    "RECITATION", "IMAGE_RECITATION", "ESCALATION", "PUP_LIMITED_DISABLED", "MODEL_ARMOR",
}
GOOGLE_TEMPORARY_STATUS = {408, 429, 500, 502, 503, 504, 529}
GOOGLE_ASK_HUMAN_STATUS = {401, 403, 404}


def read_image_response(response: types.GenerateContentResponse) -> dict[str, Any]:
    record: dict[str, Any] = {
        "served_model": response.model_version,
        "response_id": response.response_id,
        "model_stage": getattr(getattr(response.model_status, "model_stage", None), "value", None),
    }
    feedback = response.prompt_feedback
    if feedback is not None and feedback.block_reason is not None:  # elke waarde telt als blokkade
        return {**record, "outcome": "blocked", "reason": f"prompt:{feedback.block_reason.value}"}
    candidates = response.candidates or []
    if not candidates:
        return {**record, "outcome": "no_image", "reason": "geen candidates"}
    candidate = candidates[0]
    finish = candidate.finish_reason.value if candidate.finish_reason is not None else None
    if finish in GOOGLE_BLOCKED_FINISH_REASONS:
        return {**record, "outcome": "blocked", "reason": f"finish:{finish}"}
    parts = (candidate.content.parts if candidate.content else None) or []
    images = [p.inline_data for p in parts if not p.thought and p.inline_data is not None and p.inline_data.data]
    if finish != "STOP" or len(images) != 1:
        return {**record, "outcome": "no_image", "reason": f"finish:{finish}, beelden:{len(images)}"}
    return {**record, "outcome": "image", "mime_type": images[0].mime_type, "data": images[0].data}


def classify_google_exception(exc: Exception) -> str:
    if isinstance(exc, genai_errors.APIError):
        if exc.code in GOOGLE_TEMPORARY_STATUS:
            return "temporary"
        if exc.code in GOOGLE_ASK_HUMAN_STATUS:
            return "stop_and_ask_human"
        return "permanent"
    if isinstance(exc, (httpx2.ConnectError, httpx2.ConnectTimeout)):
        return "temporary_not_sent"
    if isinstance(exc, (httpx2.LocalProtocolError, httpx2.UnsupportedProtocol)):
        return "permanent"  # fout in het eigen verzoek of in het adres, bijvoorbeeld een regeleinde in de sleutel
    if isinstance(exc, httpx2.TransportError):
        return "temporary_outcome_unknown"  # het verzoek kan zijn uitgevoerd en afgerekend
    return "permanent"


# ---- Claude ----------------------------------------------------------------------------------
CLAUDE_TEMPORARY_STATUS = {408, 409, 500, 502, 503, 504, 529}
CLAUDE_TEMPORARY_429_CODES = {None, "ramp_limit_exceeded"}  # gewone limiet, of te snel gestegen verbruik
CLAUDE_TEMPORARY_STREAM_TYPES = {"overloaded_error", "api_error", "timeout_error", "rate_limit_error"}
CLAUDE_ASK_HUMAN_STATUS = {401, 402, 403, 404}


def read_structured(message: anthropic.types.Message, schema_model: type[BaseModel]) -> dict[str, Any]:
    record = {"served_model": message.model, "request_id": message._request_id}
    if message.stop_reason == "refusal":  # altijd eerst; nooit opnieuw proberen op een ander model
        details = message.stop_details
        return {**record, "outcome": "refusal", "category": details.category if details else None}
    if message.stop_reason == "max_tokens":
        return {**record, "outcome": "truncated"}
    if message.stop_reason != "end_turn":
        return {**record, "outcome": f"unexpected:{message.stop_reason}"}
    text = "".join(block.text for block in message.content if block.type == "text")
    try:
        return {**record, "outcome": "ok", "value": schema_model.model_validate_json(text)}
    except pydantic.ValidationError as exc:
        return {**record, "outcome": "malformed", "errors": exc.error_count()}


def classify_claude_exception(exc: Exception) -> str:
    if isinstance(exc, anthropic.APIConnectionError):  # ook APITimeoutError en een verbroken stream
        cause = exc.__cause__
        if isinstance(cause, (httpx2.ConnectError, httpx2.ConnectTimeout)):
            return "temporary_not_sent"
        if isinstance(cause, (httpx2.LocalProtocolError, httpx2.UnsupportedProtocol)):
            return "permanent"  # fout in het eigen verzoek of in het adres
        if isinstance(cause, httpx2.TransportError):
            return "temporary_outcome_unknown"  # het verzoek kan zijn uitgevoerd en afgerekend
        return "permanent"  # geen netwerkoorzaak, bijvoorbeeld een regeleinde in de sleutel
    if isinstance(exc, anthropic.APIStatusError):
        status = exc.status_code
        if status == 200:  # foutgebeurtenis in een stream
            return "temporary_outcome_unknown" if exc.type in CLAUDE_TEMPORARY_STREAM_TYPES else "permanent"
        if status == 429:  # een bestedingsgrens of een onbekende code: wachten of wisselen helpt niet
            return "temporary" if exc.error_code in CLAUDE_TEMPORARY_429_CODES else "stop_and_ask_human"
        if status in CLAUDE_TEMPORARY_STATUS:
            return "temporary"
        if status in CLAUDE_ASK_HUMAN_STATUS:
            return "stop_and_ask_human"
        return "permanent"
    return "permanent"


FALLBACK_ALLOWED = {"temporary", "temporary_not_sent", "temporary_outcome_unknown"}  # de witte lijst
```

De schets van de wissel ([PoC-FB 10]); `qualified(exc)` geeft de naam van de klasse met de module ervoor:

```python
def run_with_fallback(call: Callable[[str], dict[str, Any]], classify: Callable[[Exception], str],
                      primary: str, fallback: str | None) -> list[dict[str, Any]]:
    """`call(model)` doet precies één aanroep en geeft de uitkomst terug, met het model dat antwoordde.

    Alleen een fout van de witte lijst leidt tot één aanroep op het reservemodel. Elk antwoord dat
    binnenkomt (ook een weigering, een blokkade of "geen beeld") eindigt hier: daarvoor wordt nooit een
    ander model geprobeerd.
    """
    log: list[dict[str, Any]] = []
    models = [primary] + ([fallback] if fallback else [])
    for index, model in enumerate(models):
        entry: dict[str, Any] = {"attempt": index + 1, "requested_model": model, "is_fallback": index > 0}
        try:
            entry.update(call(model))
        except Exception as exc:  # noqa: BLE001
            kind = classify(exc)
            entry.update({
                "outcome": "error",
                "failure_kind": kind,
                "error_class": qualified(exc),
                "status": getattr(exc, "status_code", getattr(exc, "code", None)),
                "provider_error_type": getattr(exc, "type", None) or getattr(exc, "status", None),
                "request_id": getattr(exc, "request_id", None),
                "possibly_paid": kind == "temporary_outcome_unknown",
            })
            log.append(entry)
            if kind in FALLBACK_ALLOWED and index + 1 < len(models):
                log.append({"model_switch": {"from": model, "to": models[index + 1], "reason_kind": kind,
                                             "reason_error": entry["error_class"], "reason_status": entry["status"]}})
                continue
            break
        log.append(entry)
        break
    return log
```

Wat deze code met opzet niet doet: wachten tussen pogingen, het maximum aantal pogingen bewaken, kosten
optellen, en de sleutel controleren. Dat hoort in de engine en in de adapters (zie hoofdstuk 6).

## 6. Advies voor de adapters (C)

### 6.1 SDK of losse HTTP-aanroepen?

| | Claude | Google |
|---|---|---|
| **Advies** | het officiële pakket `anthropic` | het officiële pakket `google-genai`, met de ingang `generate_content` |
| Redenen | 1. De werkafspraak van het project: voor Claude het officiële pakket, geen losse HTTP-aanroepen. 2. Het pakket kent de foutklassen en de foutcodes (ook het verschil tussen een limiet en de maandgrens), volgt `retry-after` en `x-should-retry`, en geeft verzoeknummers. 3. Streamen met `get_final_message()` en schema's met `transform_schema` zijn kant-en-klaar. 4. Alles in dit document is ermee uitgevoerd. | 1. Het pakket zet het beeld om van base64 naar bytes, kent de lijsten met redenen en geeft onbekende redenen door zonder te breken. 2. De foutklassen van deze ingang zijn openbaar. 3. De valkuilen zijn met vaste instellingen te ondervangen (2.2). 4. Een latere overstap naar de Cloud-variant vraagt alleen een andere client (2.5). 5. Alles in dit document is ermee uitgevoerd. |
| Wat ertegen pleit | Samen brengen de twee pakketten 21 nieuwe pakketten mee (bijlage A). Het pakket verandert snel: 2.22.0 en 2.23.0 verschenen kort na elkaar. Omgevingsvariabelen veranderen het gedrag (3.6). | Google noemt de ingang "legacy". Het pakket verandert snel: van 3.0.0 op 6-11-2026 naar 3.12.0 op 18-12-2026 ([GH-G] CHANGELOG r. 3-246). Versie 3.0.0 veranderde de standaard-API-versie en de HTTP-onderlaag (r. 246-296). Omgevingsvariabelen veranderen het gedrag (2.2). De tekst van een fout kan de sleutel bevatten ([PoC-ENV 6d]). |
| Losse HTTP-aanroepen als alternatief | Niet doen (werkafspraak). | Mogelijk: `generateContent` staat volledig beschreven in [D] en vraagt één POST met één kop. Dit is het noodplan als het pakket deze ingang laat vallen. Het project onderhoudt dan zelf de vertaling van velden, redenen en fouten. Niet uitgeprobeerd. |

De adapters krijgen een smalle eigen interface. De rest van de engine kent alleen die interface en de
uitkomsten uit 5.1, nooit de klassen van een SDK-pakket. Zo is een pakket, een ingang of een dienst later te
vervangen zonder de engine te raken.

Dat is geen vrije keuze maar een eis uit de opdracht ([REPO] de opdracht r. 70, 72 en 261): het beeldmodel komt
"via een verwisselbare adapter", de visuele beoordeling via een "verwisselbare multimodale provider", en:
"Maak een configureerbare beeldadapter voor Nano Banana en een voorspelbare mock-adapter. Implementeer de echte
providerinterface, authenticatie, aanvraagopbouw, afbeeldingsverwerking, foutafhandeling en responsvalidatie ook
wanneer credentials nog ontbreken." De echte adapter wordt dus nu gebouwd en getest met gesimuleerde antwoorden
(6.4), ook al is er nog geen sleutel. De interface zelf (namen, velden) is ontwerp.

### 6.2 Regels voor `pyproject.toml`

Voorstel, toe te voegen aan `dependencies` ([REPO] `pyproject.toml:11-20`):

```toml
    # Alleen de koppelingen met externe diensten (kinderboek.services) gebruiken deze vier:
    "anthropic>=2.22.0,<3",      # Claude: schrijven, redactie, beelden beoordelen
    "google-genai>=3.12.0,<4",   # de beeldmodellen van Google
    "httpx2>=2.18.1,<3",         # HTTP-onderlaag van beide pakketten; de adapters vangen de fouten ervan af
    "pydantic>=2.14.4,<3",       # schema's voor de JSON-antwoorden van Claude
```

**Aangevuld op 26-12-2026:** neem `anthropic>=2.25.0,<3`. De regels van hoofdstuk 11 zijn in die versie nagelezen.

| Pakket | Waarom deze ondergrens | Wat het pakket zelf eist | Status |
|---|---|---|---|
| `anthropic` | alles in dit document is uitgevoerd met 2.22.0 en met 2.23.0 | Python 3.10 of nieuwer; `httpx2>=2.0.0,<3`; `pydantic>=1.10.0,<3` | VERIFIED (metagegevens van het geïnstalleerde pakket; PyPI op 18-12-2026) |
| `google-genai` | uitgevoerd met 3.12.0, verschenen op 18-12-2026 | Python 3.11 of nieuwer; `httpx2>=2.0.0,<3`; `pydantic>=2.12.5,<3`; verder onder meer `google-auth`, `requests`, `tenacity`, `websockets` | VERIFIED |
| `httpx2` | uitgevoerd met 2.18.1. Rechtstreeks nodig: de adapter vangt `httpx2`-fouten af (bij Google komen time-outs kaal binnen) en de tests gebruiken `httpx2.MockTransport`. | Python 3.11 of nieuwer | VERIFIED |
| `pydantic` | uitgevoerd met 2.14.4 | — | VERIFIED |

Wat erbij hoort:

- **De ondergrenzen zijn de versies waarmee de proeven zijn uitgevoerd.** Oudere versies kunnen werken, maar dat
  is niet uitgeprobeerd. De bovengrens houdt een volgende hoofdversie tegen; die van `google-genai` veranderde
  de vorige keer het standaardgedrag.
- **Past het bij wat er al is?** Ja. Een proefoplossing op papier (`pip install --dry-run` in de eigen
  werkomgeving, pip 26.3.1, Python 3.13.18, met de 41 huidige versies van de projectomgeving als vaste eis) gaf
  62 pakketten: geen enkele bestaande versie verandert en er komen 21 pakketten bij (bijlage A). VERIFIED. In de
  `.venv` van het project is niets geïnstalleerd.
- **Zet de precieze versies vast** (een bestand met vaste versies naast `pyproject.toml`) en verhoog ze bewust,
  met de tests uit 6.4. Beide pakketten brengen vaak nieuwe versies uit.
- **Python.** Het project vraagt 3.11 of nieuwer ([REPO] `pyproject.toml:10`); dat past. De proeven zijn alleen
  uitgevoerd op Python 3.13.18 (dezelfde versie als de `.venv` van het project). Op 3.11 en 3.12 is niets
  uitgeprobeerd: UNVERIFIED voor die versies.
- **Gewone of optionele afhankelijkheid?** Advies: gewone afhankelijkheid, en de pakketten pas inlezen binnen
  `kinderboek.services` op het moment dat een echte adapter wordt gemaakt. Dan is er één installatie voor
  iedereen, en raken `core`, `engine` en het Lab de pakketten nooit aan. Het alternatief is een aparte groep
  (`[project.optional-dependencies]`); dat houdt de basisinstallatie kleiner maar geeft twee soorten
  installaties. Dit is een keuze voor de ontwerpronde.

### 6.3 Sleutels en omgevingsvariabelen

**Welke variabelen het project gebruikt.**

| Variabele | Waarvoor | Hoe |
|---|---|---|
| `ANTHROPIC_API_KEY` | de sleutel voor Claude | de adapter leest hem zelf en geeft hem door als `api_key=` |
| `GEMINI_API_KEY` | de sleutel voor de beeldmodellen van Google | de adapter leest hem zelf en geeft hem door als `api_key=` |

Dit zijn de namen die de pakketten zelf ook kennen ([SDK-A] `_client.py:88`; [SDK-G] `_api_client.py:175-176`).
Omdat de adapter de sleutel zelf doorgeeft, kijken de pakketten niet meer naar andere variabelen voor de sleutel
([PoC-ENV 5e, 5j]). VERIFIED. De sleutels staan nooit in de broncode en nooit in de database.

**Een `.env`-bestand.** Geen van beide pakketten leest zelf een `.env`-bestand (in geen van beide komt het
woord "dotenv" voor; nagezocht in de geïnstalleerde pakketten). In het project leest nu ook niets een
`.env`-bestand: de enige variabele die wordt gelezen is de datamap ([REPO] `src/kinderboek/config.py:24`).
`.gitignore` sluit `.env` wel al uit ([REPO] `.gitignore:8-11`). VERIFIED. Hoe de sleutels uit `.env` in de
omgeving komen (via de opdrachtregel, een klein eigen leesfunctietje, of een extra pakket) is een keuze voor de
ontwerpronde.

**Inloggen via de browser in plaats van een sleutel.** De werkafspraken voor Claude noemen voor een eigen
computer als eerste keuze `ant auth login` (geen sleutel aanmaken; het pakket vindt het profiel zelf) en een
sleutel als tweede. Het pakket ondersteunt dat: zonder sleutel in de code en zonder sleutel in de omgeving
zoekt het een profiel op schijf ([SDK-A] `_client.py:160-195`). De adapter gebruikt dit bewust niet. Redenen: de
projectregel (sleutels via omgevingsvariabelen of `.env`); elke machine en elke test moet aantoonbaar hetzelfde
account gebruiken; en een profiel op schijf is net zo'n stille instelling als de variabelen in de tabel
hieronder. De werkafspraken zeggen zelf ook dat code die elders draait een sleutel gebruikt. Wil de eigenaar
toch via de browser inloggen, dan is dat een keuze voor de ontwerpronde. De werkafspraken waarschuwen daarbij:
meldt Claude Code dat zijn eigen `/login` verloopt of is verlopen, voer dan eerst `/login` uit. Anders kan
Claude Code ongevraagd op deze login overstappen; het gesprek tot dan toe gaat dan naar de Console-organisatie
en wordt daar afgerekend. Het programma `ant` is in deze werkomgeving niet geïnstalleerd; dit pad is dus niet
uitgeprobeerd. UNVERIFIED (alleen gelezen).

**De adapter controleert de sleutel zelf, vóór de eerste aanroep.** Redenen, alle uitgevoerd ([PoC-ENV 1, 6]):
zonder sleutel geeft `anthropic` pas bij de aanroep een `TypeError`; een regeleinde middenin de sleutel ziet er
bij `anthropic` uit als een netwerkstoring; bij Google komt de sleutel dan in de foutmelding te staan. De
controle: de sleutel bestaat, is niet leeg, en bevat alleen zichtbare gewone tekens (geen spaties, geen
regeleinden, geen letters met accenten). De melding is in het Nederlands en toont de sleutel nooit.

**Wat op de machine kan staan en het gedrag verandert.** Alle regels zijn VERIFIED: gelezen in het pakket en,
waar een proef staat, ook uitgevoerd.

| Variabele | Wat hij doet | Wat de adapter doet | Bewijs |
|---|---|---|---|
| `ANTHROPIC_CUSTOM_HEADERS` | voegt koppen toe aan elk verzoek; kan zelfs de API-versie overschrijven | **weigert te starten** als hij gezet is: via de aanroep is dit niet volledig uit te zetten | [SDK-A] `_client.py:211-218`; [PoC-ENV 5h] |
| `GOOGLE_GENAI_HTTP_CLIENT` | kiest de HTTP-onderlaag van het Google-pakket. `httpx` kiest het oude pakket (bestaat dat niet, dan een `ImportError`); de variabele gaat vóór wat de code meegeeft | **weigert te starten** bij een andere waarde dan leeg, `auto` of `httpx2`: de adapter herkent alleen de fouten van `httpx2`, en via de aanroep is dit niet uit te zetten | [SDK-G] `_api_client.py:1032-1104`; [PoC-ENV 7a-7e] |
| `ANTHROPIC_BASE_URL`, `GOOGLE_GEMINI_BASE_URL` | sturen alle verzoeken naar een ander adres | geeft het officiële adres vast mee (`base_url=`); meldt het als de variabele iets anders zegt | [SDK-A] `_client.py:201-209`; [SDK-G] `_base_url.py:34-50`; [PoC-ENV 5a-5d] |
| `GOOGLE_GENAI_CLIENT_MODE`, `GOOGLE_GENAI_REPLAYS_DIRECTORY`, `GOOGLE_GENAI_REPLAY_ID` | zetten de Google-client in een afspeel- of opnamemodus | geeft `DebugConfig(client_mode=None, replays_directory=None, replay_id=None)` mee | [PoC-ENV 5f, 5g] |
| `GOOGLE_GENAI_USE_VERTEXAI`, `GOOGLE_GENAI_USE_ENTERPRISE` | kiezen de Cloud-modus, ook als er een sleutel is meegegeven | geeft `vertexai=False` mee; dan kijkt het pakket hier niet naar | [SDK-G] `_api_client.py:1132-1161`; [PoC-ENV 4e, 4f, 7f, 7g, 7l] |
| `GOOGLE_CLOUD_PROJECT`, `GOOGLE_CLOUD_LOCATION`, `GOOGLE_VERTEX_BASE_URL` | project, regio en adres voor de Cloud-modus | met `vertexai=False` doen ze niets | [SDK-G] `_api_client.py:1193-1197`, `_base_url.py:48`; [PoC-ENV 7h-7k] |
| `GOOGLE_GENAI_API_VERSION` | kiest een andere API-versie | geeft `api_version="v1beta"` mee | [PoC-ENV 4c, 4d] |
| `GOOGLE_API_KEY` | gaat vóór `GEMINI_API_KEY` als het pakket zelf de sleutel zoekt | geeft `api_key=` mee; meldt het als beide gezet zijn | [PoC-ENV 2c, 5j] |
| `ANTHROPIC_AUTH_TOKEN`, `ANTHROPIC_PROFILE`, `ANTHROPIC_CONFIG_DIR`, `ANTHROPIC_IDENTITY_TOKEN`, `ANTHROPIC_FEDERATION_RULE_ID`, `ANTHROPIC_ORGANIZATION_ID` | andere manieren van inloggen | geeft `api_key=` mee; daarmee kijkt het pakket hier niet meer naar | [SDK-A] `_client.py:160-195`; [PoC-ENV 5e] |
| `ANTHROPIC_LOG` | `debug` schrijft elke opdracht volledig naar het logboek | meldt het; nooit `debug` zodra er echte klantgegevens zijn | [PoC-ENV 5i] |
| `HTTP_PROXY`, `HTTPS_PROXY`, `ALL_PROXY`, `NO_PROXY`, `SSL_CERT_FILE`, `SSL_CERT_DIR` | de netwerkroute en de certificaten van de machine | laat ze met rust | [PoC-ENV 3a-3e] |

**Betaalde aanroepen staan standaard uit. Dat is een eis, geen voorstel.** De opdracht zegt: "Budgetten:
configureerbaar per project en generatiepoging. Betaalde aanroepen standaard uitgeschakeld. Voor mock-tests gelden
nul externe kosten." en "Voer geen betaalde API-calls uit zonder vooraf goedgekeurd budget."
([REPO] de opdracht r. 73 en 451). Wat daaruit volgt voor de adapters:

- De echte adapters weigeren te starten zolang een aparte schakelaar niet bewust is aangezet. Een sleutel in de
  omgeving is daarvoor niet genoeg.
- Voorstel: de schakelaar geldt voor élke echte aanroep met een sleutel, ook als die zelf niets kost. Voorbeelden:
  de controle vooraf uit 2.1 (`client.models.get`) en het tellen van tokens bij Claude ("Token counting is free
  to use", [DOC-A] `build-with-claude/token-counting`). Dan is de regel eenvoudig: zonder schakelaar gaat er
  niets naar buiten.
- Tests en de nep-aanbieder (6.4) doen geen enkele externe aanroep.
- Het budget per project en per poging is een instelling. De engine toetst een betaalde aanroep daaraan vóór het
  versturen. Hoe dat precies gaat is ontwerp.

Alleen de naam en de vorm van de schakelaar zijn een voorstel voor de ontwerpronde: bijvoorbeeld de
omgevingsvariabele `KINDERBOEK_PAID_CALLS=1`, naar het voorbeeld van `KINDERBOEK_DATA_DIR`, of een instelling in
de centrale opslag.

### 6.4 Testen met gesimuleerde antwoorden

| Laag | Wat wordt getest | Hoe | Wat het bewijst | Wat het niet bewijst |
|---|---|---|---|---|
| 1. Adaptertests zonder verbinding | elke regel uit 5.2 tot en met 5.4 en uit 6.5 | de echte SDK-pakketten met `httpx2.MockTransport`; de adapter krijgt daarvoor een eigen HTTP-client mee (`http_client=anthropic.DefaultHttpxClient(transport=…)` bij Claude, `HttpOptions(httpx_client=…)` bij Google) | dat de adapter elk soort antwoord en elke fout goed indeelt en vastlegt | niets over de echte dienst |
| 2. Enkele tests met een nepserver op de eigen machine | koppen, time-outs, een verbroken verbinding, een stream | `http.server` in een thread, zoals in bijlage B | dat het pakket werkelijk verstuurt wat wij denken | niets over de echte dienst |
| 3. Ketentests met een nep-aanbieder van het project zelf | de hele productieketen, van intake tot PDF | een eigen klasse met dezelfde interface als de adapters, zonder SDK-pakket | de samenhang tussen de modules | niets over de pakketten of de diensten |
| 4. Later, alleen met toestemming van de eigenaar: één echte rookproef per dienst | de punten uit 9.4 | betaald, met fictieve gegevens, apart gemarkeerd en standaard uitgeschakeld | echte velden, echte pixelmaten, echte foutmeldingen | productkwaliteit: die vraagt een mens die het boek bekijkt |

Regels voor deze tests, met wat ervan is uitgevoerd:

1. **Een slot op het netwerk.** Een vaste voorziening in de tests vervangt `httpx2.HTTPTransport.handle_request`
   door een functie die altijd een fout geeft. Daarna komt er bij geen van beide pakketten nog een echt verzoek
   de deur uit, terwijl `httpx2.MockTransport` gewoon werkt ([PoC-MT 7]). VERIFIED. De voorziening laat de test
   ook mislukken als het slot is geraakt; anders kan een adapter de fout als "storing" wegwerken.
2. **De tests halen de sleutels en de variabelen uit 6.3 uit de omgeving.** Zo hangt een test nooit af van wat
   er toevallig op een machine staat, en loopt een vergeten instelling vast op "geen sleutel" in plaats van op
   een echte aanroep ([PoC-ENV 1a-1d]).
3. **Elk voorbeeldantwoord is herkenbaar als simulatie.** De bestanden staan in een eigen map met die naam en
   bevatten alleen verzonnen teksten. Ze worden nooit gepresenteerd als opgenomen antwoorden van een dienst. De
   nep-aanbieder van laag 3 legt in de herkomst van elk beeld en elke tekst vast dat het nep is. Dit is een eis
   uit de opdracht: "Een mock-uitvoer moet altijd expliciet herkenbaar zijn als mock en mag nooit als echte
   illustratiekwaliteit worden gepresenteerd." ([REPO] de opdracht r. 400).
4. **Time-outs en verbroken verbindingen kosten geen wachttijd:** de handler van `MockTransport` gooit de fout
   zelf ([PoC-MT 1, 2]). Het `anthropic`-pakket wacht wel tussen zijn herhalingen: hooguit een halve seconde
   vóór de eerste en hooguit een seconde vóór de tweede (de wachttijd verdubbelt steeds, tot hooguit
   8 seconden; [SDK-A] `_constants.py:15-16`, `_base_client.py:1013-1037`). Een voorbeeldantwoord met de kop
   `retry-after-ms: 1` voorkomt dat ([PoC-A 2b], [PoC-FB 10]). VERIFIED.
5. **Met een nepserver op localhost** moet `NO_PROXY` het adres `127.0.0.1` bevatten zodra `HTTP_PROXY` of
   `ALL_PROXY` gezet is (4.2). Met `MockTransport` speelt dat niet.
6. **Een echte rookproef krijgt een eigen markering** in pytest. Die moet worden aangemeld, want het project
   draait met `--strict-markers` ([REPO] `pyproject.toml:36-39`).
7. **De afspeelmodus van het Google-pakket wordt niet gebruikt.** Het is een interne voorziening van het pakket
   (zie 2.2, valkuil 5); het project simuleert met `MockTransport`, waar zichtbaar is wat er gebeurt.

### 6.5 Wat er mis kan gaan en wat de adapter dan doet

De kolom "Indeling" gebruikt de namen uit 5.1. "Instelfout" betekent: de adapter vangt dit zelf af vóór de
aanroep, met een Nederlandse melding.

| Situatie | Hoe het binnenkomt bij Claude | Hoe het binnenkomt bij Google | Indeling | Wat de adapter of de engine doet | Bewijs |
|---|---|---|---|---|---|
| Sleutel ontbreekt of is leeg | `TypeError`, pas bij de aanroep | `ValueError` bij het aanmaken van de client | instelfout | eigen controle vooraf; er wordt niets verstuurd | [PoC-ENV 1a-1d] |
| Sleutel met een spatie, regeleinde of vreemd teken | regeleinde middenin: `APIConnectionError` zonder oorzaak; letter met accent: wordt verminkt verstuurd | regeleinde middenin: `httpx2.LocalProtocolError` met de sleutel in de tekst; letter met accent: `UnicodeEncodeError` | instelfout; zonder de controle vooraf `permanent` | eigen controle vooraf; de sleutel nooit tonen | [PoC-ENV 6a-6e], [PoC-FB 1, 5] |
| Sleutel ongeldig, ingetrokken of verlopen | 401 `AuthenticationError` | 401 of 403 `ClientError` | `stop_and_ask_human` | de productie stilzetten; een mens waarschuwen | [PoC-A 3c], [PoC-FB 1, 5, 10 C-c] |
| Limiet per minuut (quotum) | 429 `RateLimitError`; het pakket wacht en herhaalt zelf | 429 `ClientError`; geen herhaling | `temporary` | Google: de engine wacht en herhaalt een begrensd aantal keren. Daarna het reservemodel of parkeren. | [PoC-A 2, 2b], [PoC-G 3], [PoC-FB 10 G-f] |
| Maandgrens of tegoed op | 429 met de code `enforced_spend_limit_reached` of `contract_spend_limit_reached`; 402. De zelf ingestelde grens komt als 400 (`permanent`). | niet te onderscheiden van een gewone 429 (UNVERIFIED) | Claude: `stop_and_ask_human`. Google: `temporary`, daarna parkeren. | stilzetten en een mens waarschuwen | [PoC-A 2c], [PoC-FB 1, 10 C-d] |
| Een 429 met een code die wij niet kennen | `RateLimitError` met de code in `exc.error_code` | — | `stop_and_ask_human` | parkeren en een mens vragen; nooit een reservemodel | [PoC-FB 1] |
| Overbelast of serverfout | 500, 502, 503, 504, 529 | 500, 502, 503, 504, 529 (`ServerError`) | `temporary` | zie 5.6 | [PoC-A 3], [PoC-G 4], [PoC-FB 1, 5] |
| Time-out | `APITimeoutError`. Standaard 600 seconden; daarna stuurt het pakket het verzoek nog twee keer. Bij een stream: 300 seconden zonder gegevens. | een kale `httpx2.ReadTimeout`. Zonder ingestelde time-out wacht het pakket onbeperkt. | `temporary_outcome_unknown` | Google: altijd een time-out instellen (300 seconden voor 4K). De poging vastleggen als "mogelijk betaald". | [PoC-A 8], [PoC-G 5], [PoC-MT 1, 4] |
| Geen verbinding | `APIConnectionError` met als oorzaak `httpx2.ConnectError` | een kale `httpx2.ConnectError` | `temporary_not_sent` | zie 5.6 | [PoC-A 8], [PoC-G 5b], [PoC-FB 1, 5] |
| **Weigering** | HTTP 200 met `stop_reason "refusal"` | — | `refusal` | nooit een ander model; vastleggen met categorie en uitleg; voorleggen aan een mens | [PoC-A 4], [PoC-AS 1, 2], [PoC-FB 4, 10 C-b] |
| **Veiligheidsblokkade** | — | HTTP 200 met `prompt_feedback.block_reason`, of een `finish_reason` uit de lijst in 5.4 | `blocked` | hetzelfde | [PoC-G 2a, 2b], [PoC-FB 6-8, 10 G-b] |
| Leeg beeldantwoord | — | HTTP 200 met `NO_IMAGE`, met alleen tekst, of zonder `candidates` | `no_image` | mislukte poging op hetzelfde model, binnen het maximum; de tekst bewaren | [PoC-G 2c, 2d], [PoC-FB 6, 8, 10 G-d] |
| Verkeerde verhouding of te weinig pixels | — | HTTP 200 met een beeld; alleen te zien door het bestand te meten | mislukte poging | de adapter meet het bestand (soort, breedte, hoogte; PNG of JPEG) en vergelijkt met wat gevraagd is en met `printspec.pixels_for`. Nooit vergroten, nooit stil accepteren. | [PoC-FB 9] (gemeten aan de kop van het PNG-bestand; meten met Pillow is hier niet uitgevoerd, en een JPEG is in geen enkele proef gemeten) |
| Onverwachte bestandssoort | — | HTTP 200 met een beeld dat geen PNG en geen JPEG is, of waarvan het MIME-type niet past bij de eerste bytes | mislukte poging (voorstel van de controleur, zie 2.2 "Het antwoord") | het bestand bewaren zoals het is; niet stil omzetten | niet uitgevoerd |
| Afgekapt antwoord | `stop_reason "max_tokens"` | `finish_reason MAX_TOKENS` | `truncated` / `no_image` | mislukte poging; een hoger maximum instellen | [PoC-A 5b], [PoC-AS 5], [PoC-FB 4, 6, 10 C-e] |
| Antwoord past niet bij het schema | `end_turn`, maar de JSON is ongeldig of onvolledig | — | `malformed` | mislukte poging | [PoC-AC B], [PoC-FB 4] |
| Kapot antwoord (geen geldige JSON) | `json.JSONDecodeError` | `json.JSONDecodeError` | `permanent` | de stap mislukt; de poging vastleggen als "mogelijk betaald" | [PoC-A 9], [PoC-G 6], [PoC-FB 1, 5] |
| Geldige JSON van een verkeerde vorm | **geen fout:** een bericht waarin alle velden `None` zijn | **geen fout:** een leeg antwoord | `unexpected:None` / `no_image` | de adapter controleert zelf of de verwachte velden er zijn | [PoC-A 9], [PoC-G 6], [PoC-FB 4, 8] |
| Fout halverwege een stream | `APIStatusError` met `status_code 200`, of `APIConnectionError` | niet van toepassing (er wordt niet gestreamd) | `temporary_outcome_unknown` of `permanent`, naar het type | de tekst die al binnen was weggooien | [PoC-AS 3, 4], [PoC-FB 2, 2b] |
| Te groot verzoek | 413; zonder streamen een `ValueError` boven 21.333 tokens uitvoer | 400 of 413 (UNVERIFIED welke) | `permanent` | vooraf begrenzen: beelden verkleinen (3.5), aantal en grootte van referentiebeelden (2.2) | [PoC-A 7b], [PoC-FB 1, 5] |
| Het model bestaat niet (meer) of verdwijnt binnenkort | 404 volgens de werkafspraken ([SKILL] `shared/error-codes.md:13, 206`); op de officiële pagina niet nagelezen (UNVERIFIED) | 404 (UNVERIFIED); vooraf zichtbaar in `model_status` | `stop_and_ask_human` (404) of `permanent` (400) | bij elke aanroep `model_status` vastleggen en waarschuwen bij alles behalve `STABLE`; bij Claude de einddatums uit 3.1 in de agenda | [PoC-G 1], [PoC-FB 1, 5, 10 G-e] |
| Een status die niet op de lijst staat | bijvoorbeeld 412, 431, 499, 501 | bijvoorbeeld 418, 501 | `permanent` | de stap mislukt; nooit een reservemodel | [PoC-FB 1, 5] |
| De omgeving stuurt de koppeling om | een ander adres, andere koppen, andere inloggegevens | een ander adres, een andere modus, afspeelmodus, een andere HTTP-onderlaag | instelfout | vaste instellingen in de code en een controle bij het starten (6.3) | [PoC-ENV 4, 5, 7] |
| Het client-object is al gesloten | — | `RuntimeError: Cannot send a request, as the client has been closed.` | programmeerfout | de client één keer maken en bewaren | [PoC-G 0] |
| Een nieuwe versie van een pakket gedraagt zich anders | — | — | — | versies vastzetten (6.2); bij elke verhoging de tests van laag 1 en 2 draaien | — |

### 6.6 Wat de adapters uitdrukkelijk niet doen

- Geen `fallbacks`-parameter en geen fallback-middleware van Claude; geen automatisch herschrijven van een
  geweigerde opdracht (5.8).
- Geen verruiming van veiligheidsfilters (2.2).
- Geen Files API van Google: die bewaart bestanden twee dagen bij Google (2.2).
- Geen Interactions-ingang van Google, zolang die geen gedocumenteerd veld heeft voor een blokkade en voor de
  modelversie (2.2). De enige uitzondering is uitwijkroute 2 uit 2.1, als het vlaggenschip via `generate_content`
  niet blijkt te werken; dat is dan een nieuw ontwerpbesluit.
- Geen 8K, direct opschalen, doorzichtige achtergrond of maskers in de eerste adapter. Ze zijn alleen voor de
  andere ingang beschreven; of ze via `generate_content` werken is UNVERIFIED (2.2).
- Geen `store=True`.
- Geen batch-aanroepen in deze fase: de korting voor beeldmodellen is onbevestigd (2.4) en het antwoord kan een
  dag op zich laten wachten. Later te overwegen.
- Geen eigen herhaallus om het `anthropic`-pakket heen (5.6) en geen herhalen door het Google-pakket.
- Geen `messages.parse` (3.2).
- Geen sleutel in een URL, in het logboek, in de database of op een scherm (5.7).
- Geen persoonsgegevens in een schema (3.2), en in deze fase alleen fictieve gegevens naar beide diensten.
- Geen beeld vergroten en geen beeld met een andere maat stil accepteren (2.3).

## 7. De eerdere notities nagekeken

De opdracht noemde vijf punten uit eerdere, onbevestigde notities. Een deel ervan staat ook in de audit van dit
project ([REPO] `docs/audit-2026-12-18/matrix-E-G.md`, rijen F3 en F12). Dit is wat de bronnen van vandaag
erover zeggen.

| # | Eerdere notitie | Wat de bronnen van vandaag zeggen | Oordeel | Zie |
|---|---|---|---|---|
| 1 | Het Pro-model heet `gemini-3-pro-image` | Het id bestaat: het staat in de modellijst van het SDK-pakket en in keuzelijsten van officiële voorbeelden. Het staat niet in het "active Nano Banana lineup" van het officiële startvoorbeeld. Daar staan `gemini-nano-banana-3`, `gemini-nano-banana-2.1` en `gemini-3.1-flash-lite-image`. Of en tot wanneer het Pro-model wordt geleverd, staat alleen in zoekfragmenten. | Het id: **VERIFIED**. Als eerste kandidaat: **waarschijnlijk achterhaald**; de eerste kandidaat is nu `gemini-nano-banana-3`. | 2.1 |
| 2 | 4K bestaat alleen als preview en valt buiten het verwerkingsaddendum | Het officiële startvoorbeeld noemt 4K als gewoon formaat van Nano Banana 3 en 2.1, zonder het woord preview. De voorwaarden zelf (welk addendum geldt, en wat er voor preview-functies geldt) staan op sites die hier niet te lezen zijn. | **Niet bevestigd en niet weerlegd:** UNVERIFIED | 2.5, 2.8 |
| 3 | $0,134 per beeld in 1K of 2K, en $0,24 per beeld in 4K | Deze bedragen komen overeen met zoekfragmenten over `gemini-3-pro-image`. Voor Nano Banana 3 noemen zoekfragmenten andere bedragen: $0,034 (1K), $0,050 (2K), $0,113 (4K) en $0,340 (8K). Geen enkele prijs is in een leesbare bron te bevestigen. | **UNVERIFIED (zoekfragment)**; hoort hooguit bij het Pro-model | 2.4 |
| 4 | Er is geen verhouding 2:1 | Klopt. Drie bronnen geven dezelfde 14 verhoudingen, en 2:1 zit er niet bij. Het dichtst erbij is 16:9. | **VERIFIED** | 2.3 |
| 5 | Op een spread van 42 × 21 cm geeft 2K ongeveer 164 ppi en 4K ongeveer 328 ppi | Met de bevestigde pixelmaten van de actuele modellen (16:9: 2720 × 1530 en 5440 × 3060) is dat op 420 mm breedte 164,5 en 329 ppi. De engine legt het beeld op de spread mét afloop (426 mm): dan is het 162 en 324 ppi. De pixelmaten van het Pro-model zelf zijn niet bevestigd. | **Klopt binnen 1 ppi** voor de actuele modellen (rekensom op VERIFIED pixelmaten). De conclusie blijft: 2K haalt 300 ppi niet, 4K wel. | 2.3 |

Wat verder anders is dan waar de opdracht van uitging:

- **De versie van `anthropic`.** De opdracht noemde 2.22.0 als actuele versie. Op PyPI staat vandaag 2.23.0. Alles
  is met beide versies uitgevoerd, met gelijke uitkomsten (3.6, 4.1).
- **Er is een nieuwere modelreeks.** Het officiële startvoorbeeld noemt `gemini-nano-banana-3` (het vlaggenschip,
  tot 14 referentiebeelden), `gemini-nano-banana-2.1` en `gemini-3.1-flash-lite-image` als de actuele reeks. Het
  Pro-model staat daar niet meer bij (2.1).

Wat er nieuw is ten opzichte van de notities en gevolgen heeft voor het ontwerp:

- Het antwoord van Google meldt zelf de fase van het model (`modelStatus`). Een aflopend model is zo vooraf te
  zien (2.1).
- Beelden van Google dragen herkomstgegevens en een onzichtbaar watermerk. Na bijsnijden en opnieuw opslaan zijn
  de herkomstgegevens weg (2.7).
- Geen van beide diensten kent een idempotency key (2.6, 3.6).
- Omgevingsvariabelen kunnen een koppeling stil veranderen (2.2, 3.6, 6.3).
- Verwerking door Claude is niet tot Europa te beperken (3.7).

## 8. De werkafspraken voor Claude naast het geïnstalleerde pakket

De opdracht vroeg om elk verschil te melden tussen de werkafspraken voor Claude ([SKILL]) en het pakket dat
werkelijk is geïnstalleerd (`anthropic` 2.22.0 en 2.23.0). Werkwijze: elke naam en elke aanroep die dit document
aanbeveelt, is opgezocht in het geïnstalleerde pakket en uitgevoerd tegen de nepserver. In de skill-tekst is op
woord gezocht. Alles in dit hoofdstuk is VERIFIED, tenzij er iets anders bij staat.

### 8.1 Verschillen

| Onderwerp | Wat de skill-tekst zegt | Wat het geïnstalleerde pakket doet | Gevolg voor de adapter |
|---|---|---|---|
| Versie van het pakket | Het Python-deel beschrijft versie 1.x: "`anthropic` 1.x is built on `httpx2`" ([SKILL] `python/claude-api/README.md:55`). Het upgrade-deel zegt wel dat 2.x de API-versie `2026-10-21` stuurt (`python/claude-api/sdk-upgrade.md:18`). In versie 2.1.353 van de skill-tekst (19-12-2026) staat op die plek: "Since 1.0, `anthropic` is built on `httpx2`"; dat sluit 2.x niet meer uit. | Op PyPI staat 2.23.0. Ook 2.x gebruikt `httpx2` en stuurt `anthropic-version: 2026-10-21` ([PoC-A 1b]). | Geen: alle aanroepvormen uit 3.2 werken in 2.22.0 en 2.23.0. De ondergrens in 6.2 is 2.22.0. |
| Stopredenen | De tabel in het Python-deel noemt zes redenen: `end_turn`, `max_tokens`, `stop_sequence`, `tool_use`, `pause_turn`, `refusal` (`README.md:425-432`). | Het pakket kent er zeven: ook `model_context_window_exceeded` ([SDK-A] `types/stop_reason.py:5-7`). Het migratiedeel van de skill-tekst noemt die wel. | De adapter behandelt de zevende als mislukte poging (3.3) en elke onbekende reden als `unexpected:…` (5.4). |
| Categorieën van een weigering | De hoofdtekst noemt vijf categorieën: `cyber`, `bio`, `frontier_llm`, `reasoning_extraction`, `general_harms`, en zegt erbij dat de lijst open is ("an open set", "see the docs for the full list"). Het woord `cryptanalysis` komt in de skill-tekst niet voor. | Het pakket en de officiële pagina kennen ook `cryptanalysis` ([SDK-A] `types/refusal_stop_details.py:12-14`; 5.4). | De adapter beslist alleen op `stop_reason` en legt de categorie vast als tekst, wat die ook is. |
| Volgorde van inloggegevens | sleutel → token → "the `ANTHROPIC_PROFILE`-selected or active OAuth profile" → federatie → het standaardprofiel (hoofdtekst) | sleutel → token → het profiel uit `ANTHROPIC_PROFILE` → federatie → het actieve profiel op schijf ([SDK-A] `_client.py:160-174`) | Geen: de adapter geeft `api_key=` mee, en dan kijkt het pakket nergens anders (3.6). Alleen de beschrijvingen zijn vergeleken; dit is niet uitgevoerd. |

### 8.2 Wel in het pakket, niet in de skill-tekst

| Wat | Waar in het pakket | Waarom het ertoe doet |
|---|---|---|
| `anthropic.transform_schema` | [SDK-A] `__init__.py:95, 195`, `lib/_parse/_transform.py:129`; [PoC-AC C] | maakt van een pydantic-klasse het schema dat de dienst accepteert; nodig voor de vorm in 3.2 b |
| 42 van de 58 namen van foutklassen in 2.23.0 (41 van de 57 in 2.22.0), waaronder `PaymentRequiredError` (402), `RequestTimeoutError` (408), `PreconditionFailedError` (412), `RequestHeaderFieldsTooLargeError` (431), `ClientClosedRequestError` (499), `HTTPNotImplementedError` (501), `ServiceUnavailableError` (503), `RampLimitExceededError` en `ContractSpendLimitReachedError` (429). Twee van die namen zijn verouderde bijnamen: `RequestTooLargeError` is dezelfde klasse als `ContentTooLargeError` (413) en `DeadlineExceededError` dezelfde als `GatewayTimeoutError` (504). De nieuwe namen van die twee noemt de skill-tekst wel | geteld en nagelopen in het geïnstalleerde pakket, ook door de controleur ([SDK-A] `_exceptions.py:220-221, 256-257`); [PoC-FB 1] | De foutentabel in de skill-tekst is korter ([SKILL] `shared/error-codes.md:220-232`). Daarom deelt de adapter in op status en code, niet op een lijst van klassen (5.2). |
| `messages.parse` gooit een `pydantic.ValidationError` als de tekst niet bij het schema past, ook bij een weigering waar al tekst bij zit. `stop_reason` is dan niet meer te lezen. | [SDK-A] `lib/_parse/_response.py:17-21, 50-73`; [PoC-AP 3-5], [PoC-AC A] | de reden voor de tweede afwijking in 8.3 |
| Zonder inloggegevens komt er een gewone `TypeError`, pas bij de aanroep. De skill-tekst noemt alleen de melding ("Could not resolve authentication method", `shared/api-sign-in.md:48`). | [SDK-A] `_client.py:363-383`; [PoC-ENV 1a] | de adapter controleert de sleutel zelf vooraf (6.3) |
| Een sleutel met een regeleinde middenin geeft een `APIConnectionError` zonder oorzaak (uitgevoerd). Volgens de code geldt dat ook voor andere stuurtekens (gelezen, niet uitgevoerd). | [SDK-A] `_base_client.py:565-577`; [PoC-ENV 6b] | lijkt een netwerkstoring, maar is een instelfout (5.2) |
| `ANTHROPIC_LOG=debug` zet de volledige opdracht in het logboek. De skill-tekst noemt de variabele (`README.md:87`), niet dit gevolg. | [SDK-A] `_utils/_logs.py:10-49`; [PoC-ENV 5i] | niet gebruiken met echte klantgegevens (3.6) |
| De kop `retry-after-ms` | [SDK-A] `_base_client.py:979-995`; [PoC-A 2b] | houdt de tests snel (6.4) |

### 8.3 Bewuste afwijkingen van het advies in de skill-tekst

| Advies in de skill-tekst | Wat dit document voorstelt | Waarom |
|---|---|---|
| Zet bij `claude-opus-5-5` (en vier andere modellen) standaard de parameter `fallbacks` aan: "Tell the user you've enabled it; drop it only if they decline" (hoofdtekst). | Uit. Ook geen `BetaRefusalFallbackMiddleware`. | De regel van de eigenaar: een weigering wordt nooit op een ander model opnieuw geprobeerd (hoofdstuk 5). De opdracht voor dit document zei hetzelfde. |
| JSON volgens een schema met `client.messages.parse()` ("JSON Outputs (Pydantic - Recommended)", [SKILL] `python/claude-api/tool-use.md:501-528`). | `messages.create` met `output_config.format`, `anthropic.transform_schema` en een eigen controle ná `stop_reason` (3.2 b). | Met `parse` is `stop_reason` niet meer te lezen als de tekst niet past ([PoC-AP 3-5], [PoC-AC A]). Het verstuurde schema is hetzelfde ([PoC-AC C]). |
| Inloggen op de eigen computer eerst met `ant auth login`, een sleutel als tweede (hoofdtekst). | De sleutel uit `ANTHROPIC_API_KEY`, uitdrukkelijk meegegeven. | De projectregel, en voorspelbaarheid: geen stille instelling op schijf (6.3). De skill-tekst zegt zelf dat code die elders draait een sleutel gebruikt. `ant` was hier niet uit te proberen. Dit is een keuze voor de ontwerpronde. |
| Bij een onbekende `error_code` terugvallen op het type van de fout ("fall back to `type` on a missing or unknown code", [SKILL] `shared/error-codes.md:292`; het pakket zegt hetzelfde, [SDK-A] `_exceptions.py:119-120`). | Voor het reservemodel strenger: een 429 met een onbekende code wordt geparkeerd en aan een mens voorgelegd. | De witte lijst (5.2). Dit is een voorstel voor de ontwerpronde. |

### 8.4 Bevestigd: skill-tekst, pakket en proef zeggen hetzelfde

- De sleutel gaat mee als `Authorization: Bearer` ([SKILL] `shared/api-version-migration.md:183`; [PoC-A 1b]).
- De onderlaag is `httpx2`. Geef een `DefaultHttpxClient` mee en geen kale `httpx2.Client`
  (`python/claude-api/README.md:55, 74`; [PoC-MT 8]).
- De standaard-time-out is 10 minuten; een time-out wordt herhaald volgens `max_retries` (`README.md:46`;
  [PoC-MT 4]).
- Geen eigen herhaallus om het pakket heen (`shared/error-codes.md:210`; 5.6).
- `messages.create` kent geen `temperature`, `top_p` of `top_k` (`python/claude-api/sdk-upgrade.md:176`; 3.1).
- Adaptief denken, `output_config.effort`, `output_config.format`, en streamen met `get_final_message()`
  ([PoC-DOC C1-C4]).
- Een foutgebeurtenis in een stream is een `APIStatusError` met status 200 en wordt niet herhaald
  (`python/claude-api/streaming.md:231`, `shared/error-codes.md:311`; [PoC-AS 3]).
- `EnforcedSpendLimitReachedError` met `exc.error_code` en `exc.details`. Een onbekende code houdt de klasse van
  de status, met de code erin (`shared/error-codes.md:296, 305`; [PoC-A 2c], [PoC-FB 1]).
- Een onbekend model-id geeft volgens de skill-tekst een 404 (`shared/error-codes.md:13, 206`); de indeling
  behandelt 404 als "stoppen en een mens vragen" ([PoC-FB 1]).
- `.retries_taken` op het ruwe antwoord (`python/claude-api/sdk-upgrade.md:127`; [PoC-AR]).
- `ANTHROPIC_CUSTOM_HEADERS` kan koppen van het pakket vervangen (`python/claude-api/sdk-upgrade.md:251`;
  [PoC-ENV 5h]).
- `BetaRefusalFallbackMiddleware` en `BetaFallbackState` bestaan ([SDK-A] `lib/middleware/_fallbacks.py:64, 106`).
  Ze blijven uit (5.8).
- De prijzen in de skill-tekst (Opus 5.5 $4 / $20, Sonnet 5.5 $2 / $10, Haiku 5.5 $0,10 / $0,50 en daarboven
  $0,50 / $2,50, Fable 5.2 $8 / $40) zijn gelijk aan de officiële prijspagina (3.1).
- `inference_geo` kent alleen `"global"` en `"us"` ([SKILL] `shared/platform-availability.md:82`; [DOC-A]
  `manage-claude/data-residency`; 3.7).

Verschillen tussen de officiële documentatie en het pakket (dus niet de skill-tekst) staan in 3.6 (de kop
`x-api-key` in de voorbeelden met `curl`) en in 4.3 (drie punten uit de foutentabel).

## 9. Wat niet bewezen is en wat open staat

### 9.1 Niet te bevestigen: Google

De volledige lijst staat in 2.8. Samengevat is niets van het volgende in een leesbare officiële bron bevestigd:

- alle prijzen (per beeld, per formaat, invoer, batch en `flex`), en of een geblokkeerd of leeg antwoord wordt
  afgerekend;
- de uitgavestatus en de einddatums van de modellen;
- de limieten per minuut en per dag, de bestedingsgrenzen, of limieten per model of per project gelden, en of
  Google bij een 429 een wachttijd meestuurt;
- de voorwaarden: gebruik van gegevens, bewaartermijnen, het verwerkingsaddendum, preview-functies, de
  leeftijdsbepaling, de regio van verwerking, en wat er geldt voor beelden van kinderen;
- het aantal referentiebeelden en de grootste toegestane omvang van een verzoek voor `gemini-3-pro-image` en
  `gemini-2.5-flash-image`, en de grens van een eigen maat in pixels;
- de pixelmaten van `gemini-3-pro-image`;
- of `gemini-nano-banana-3` werkt via `generateContent`, de ingang die de adapter gebruikt (2.1, 2.2);
- welke bestandssoort een beeld standaard heeft (PNG of JPEG), en of het veld om PNG te vragen bij
  `generateContent` werkt (2.2, "Het antwoord");
- of `generateContent` dezelfde pixelmaten geeft als de tabel in 2.3, en of de velden voor 8K, opschalen,
  doorzichtige achtergrond en maskers daar werken;
- hoe de Interactions-ingang een blokkade meldt, en of API-versie `v1` dezelfde beeldvelden kent;
- of een geslaagd antwoord altijd `finishReason STOP` draagt, en of een blokkade ook als HTTP-fout kan komen;
- welke status Google geeft bij een model-id dat niet (meer) bestaat.

### 9.2 Niet te bevestigen: Claude

| Punt | Waarom niet | Gevolg |
|---|---|---|
| Het bewaarbeleid voor zakelijke klanten | staat op `privacy.claude.com`; niet gelezen | 3.7 geeft alleen wat op de bewaarpagina van de API staat |
| Wat het gebruiksbeleid en de voorwaarden zeggen over gegevens en beelden van kinderen | niet gelezen | alleen fictieve gegevens, tot dit is beoordeeld |
| Of via de platforms van Amazon of Google een Europese regio mogelijk is | niet gelezen | zie 3.7; dat zou een andere koppeling zijn dan hier is beproefd |
| De precieze regel waarmee een beeld wordt verkleind | de pagina met die regel is niet gelezen | de 1.930 × 1.930 pixels in 3.5 is een eigen rekensom |
| Of een 504 of een time-out wordt afgerekend | niets over gevonden | de engine telt zulke pogingen als "mogelijk betaald" |
| Of een gewone 429 (limiet per minuut) een `error_code` draagt | de gelezen pagina's noemen alleen de codes van de maandgrens en van de snelle stijging | Draagt hij een code die wij niet kennen, dan parkeert de strenge indeling uit 5.2 de stap. Dat is veilig, maar kan onnodig zijn. Na te gaan zodra er een echte 429 voorkomt. |
| Welke status de dienst geeft bij een model-id dat niet (meer) bestaat | de skill-tekst zegt 404; de officiële pagina is hiervoor niet nagelezen | maakt voor de regel niet uit: 400 en 404 gaan geen van beide naar een reservemodel |
| Inloggen met `ant auth login` | het programma is hier niet geïnstalleerd | zie 6.3 |

### 9.3 Niet uitgeprobeerd in deze ronde

- Python 3.11 en 3.12: alle proeven liepen op Python 3.13.18.
- Oudere versies dan de ondergrenzen in 6.2.
- De asynchrone clients van beide pakketten: alleen de gewone (synchrone) clients zijn gebruikt.
- De Cloud-variant van Google: alleen het aanmaken van de client ([PoC-ENV 4, 7]), geen aanroep.
- De Interactions-ingang van Google: alleen de vorm van het verzoek en de fouten ([PoC-G 7, 7b], [PoC-GX F-J]).
- Batch-aanroepen bij beide diensten, de Files API van Google en de prompt-cache van Claude: alleen gelezen.
- Het nameten van een ontvangen beeld met Pillow (bestandssoort, pixels, verhouding, kleurprofiel): in de proef
  is alleen de kop van een PNG-bestand gelezen ([PoC-FB 9]). Een JPEG is in geen enkele proef gemeten.
- De controle vooraf met `client.models.get` (2.1): alleen de vorm van het verzoek is gezien ([PoC-CK 7]).
- Losse HTTP-aanroepen naar Google zonder het pakket (het noodplan uit 6.1).

### 9.4 Wat alleen een echte, betaalde rookproef kan laten zien

Alleen met toestemming van de eigenaar, met een klein budget, en met fictieve gegevens en fictieve beelden. Een
blokkade of weigering wordt daarbij nooit opzettelijk uitgelokt.

| # | Dienst | Wat de proef moet laten zien | Waarvoor |
|---|---|---|---|
| 1 | Google | eerst, zonder beeld te maken: staat `generateContent` in `supported_actions` van `gemini-nano-banana-3` (`client.models.get`)? Daarna: dat de sleutel en het model via `generate_content` werken, en wat er werkelijk in `modelVersion` en `modelStatus` staat | de keuze van de ingang (2.1, 2.2); het vastleggen van modelwissels (5.5) |
| 2 | Google | de werkelijke bestandssoort en pixels van 16:9 op 4K, één keer zonder en één keer met gevraagde PNG (`responseFormat`, 2.2); hoe groot het bestand is; en of er een kleurprofiel in zit | 2.2, 2.3 en 2.7; de controle "genoeg pixels"; open vraag 19 |
| 3 | Google | of een geslaagd antwoord `finishReason STOP` en precies één beeld heeft | de strenge regel in 5.4 |
| 4 | Google | hoe lang een aanroep op 4K duurt | de time-out van 300 seconden |
| 5 | Google | wat `usage_metadata` meldt en wat er op de factuur komt, met en zonder referentiebeelden | 2.4; het budget per boek |
| 6 | Google | of de herkomstgegevens (C2PA) in elk beeld zitten | 2.7 |
| 7 | Google | als hij vanzelf optreedt: hoe een echte 429 eruitziet (`status`, `details`, wachttijd) | 5.3 en 5.6 |
| 8 | Claude | dat de sleutel en `claude-opus-5-5` werken, en wat er in `message.model` en `usage.inference_geo` staat | 5.5 en 3.7 |
| 9 | Claude | de werkelijke tokens voor een Nederlands verhaal (invoer, uitvoer, denken), per `effort` | 3.1; het budget per boek |
| 10 | Claude | of de JSON volgens het schema past, en hoe vaak `max_tokens` wordt geraakt | 3.2 en 3.3 |
| 11 | Claude | hoe lang het schrijven en het beoordelen van beelden duurt | time-outs en streamen |
| 12 | Claude | als hij vanzelf optreedt: of een gewone 429 een `error_code` draagt | 9.2 |
| 13 | Google | of een beeldopdracht in het Nederlands hetzelfde oplevert als dezelfde opdracht in het Engels | 2.2 (kanttekening bij de redenen); de taal van de beeldopdrachten |

### 9.5 Onbewezen productkwaliteit

Niets hiervan volgt uit documentatie of uit proeven met een nepserver. Het vraagt echte proefboeken en een mens
die ze bekijkt.

- Of de beelden mooi genoeg zijn voor een prentenboek, en of de stijl over het hele boek gelijk blijft.
- Of een kind herkenbaar is en over twaalf spreads hetzelfde kind blijft, met referentiebeelden.
- Of handen, aantallen en details kloppen.
- Of het model de randen vrijhoudt die bij het bijsnijden van 16:9 naar de spread wegvallen.
- Hoe een AI-beeld van 324 ppi er gedrukt uitziet.
- Of Claude een goed Nederlands kinderverhaal schrijft, op het juiste leesniveau.
- Of Claude betrouwbaar beelden kan beoordelen: hetzelfde kind, vijf vingers, past het beeld bij de tekst.
- Wat een boek in de praktijk kost, met de mislukte pogingen erbij.

### 9.6 Open vragen voor de eigenaar en de ontwerpronde

| # | Vraag | Voor wie | Zie |
|---|---|---|---|
| 1 | Welke toegang bij Google: de Developer API met een sleutel, of de Cloud-variant? Dat hangt af van voorwaarden die nog niet gelezen zijn. | eigenaar | 2.5, 2.8 |
| 2 | Mag `ai.google.dev` één keer worden gelezen, aan het eind van het project? | eigenaar | 2.8 |
| 3 | Is het aanvaardbaar dat verwerking door Claude niet tot Europa te beperken is? Te beslissen voordat er echte klantgegevens naartoe gaan. | eigenaar | 3.7 |
| 4 | Komt er per dienst een reservemodel, en zo ja welk? Een reservemodel is een ander model: de kwaliteit kan anders zijn. Kandidaten: `gemini-nano-banana-2.1` en `claude-sonnet-5-5`. | eigenaar en ontwerp | 2.1, 5.6 |
| 5 | Wanneer komt de eerste betaalde rookproef, en met welk budget? | eigenaar | 9.4 |
| 6 | De sleutel in de omgeving (voorstel), of inloggen met `ant auth login`? | eigenaar | 6.3 |
| 7 | Een antwoord met alleen tekst van het beeldmodel: een mislukte poging (voorstel), of meteen aan een mens voorleggen omdat het een weigering in woorden kan zijn? | ontwerp | 2.2, 5.4 |
| 8 | Hoe streng bij een onbekende 429-code van Claude: parkeren (voorstel), of behandelen als een gewone limiet? | ontwerp | 5.2 |
| 9 | Herhalen bij Claude door het pakket (voorstel: `max_retries=2`), met alleen het aantal herhalingen in het logboek? | ontwerp | 5.6 |
| 10 | Stopt bij `stop_and_ask_human` de hele productie, of alleen dit boek? | ontwerp | 5.1 |
| 11 | Hoe komen de sleutels uit `.env` in de omgeving? | ontwerp | 6.3 |
| 12 | De schakelaar voor betaalde aanroepen is een eis uit de opdracht ("Betaalde aanroepen standaard uitgeschakeld"). Open is alleen de vorm: een omgevingsvariabele (voorstel: `KINDERBOEK_PAID_CALLS`), een instelling in de centrale opslag, of beide? En geldt hij ook voor aanroepen die niets kosten? | ontwerp | 6.3 |
| 13 | Een gewone of een optionele afhankelijkheid, en een bestand met vaste versies? | ontwerp | 6.2 |
| 14 | Welk `effort` en welke `max_tokens` per taak? | ontwerp, na de rookproef | 3.1, 9.4 |
| 15 | Hoe lang en hoe vaak wacht de engine bij Google na een 429, vóór het parkeren? | ontwerp | 5.6 |
| 16 | De bestaande beelden zijn volgens specificatie 03 2816 × 1408 pixels: precies 2:1, ongeveer 170 ppi op 420 mm (168 ppi op de spread met afloop). Met welk model en welke instelling zijn die gemaakt? Dat bepaalt of een eigen maat van 2:1 een echte route is (op lage resolutie), naast 16:9 op 4K met een uitsnede. | eigenaar en ontwerp | 2.3; [REPO] `docs/specs/03-beeld-qa-en-opmaak.md` (een document van een andere bouwer, in bewerking) |
| 17 | Een reden die de adapter niet kent (een onbekende `finish_reason` of `stop_reason`, en bij Google ook `OTHER` en `IMAGE_OTHER`): automatisch opnieuw proberen op hetzelfde model (zoals de code in 5.9 nu doet), of eerst aan een mens voorleggen omdat het een nieuwe soort blokkade kan zijn? Naar een ander model gaat het in geen geval. | ontwerp | 2.2, 5.1 |
| 18 | Blijft status 409 bij Claude op de witte lijst voor het reservemodel? De officiële pagina beschrijft 409 als een conflict dat eerst moet worden opgelost, niet als een storing. Voorzichtig antwoord: nee. | ontwerp | 5.2 |
| 19 | Vraagt de adapter om PNG (via `extra_body`, een veld dat bij deze ingang niet bevestigd is), of aanvaardt hij wat er komt, ook JPEG? Pas te beslissen na de eerste echte proef. | ontwerp, na de rookproef | 2.2, 9.4 |
| 20 | Als `gemini-nano-banana-3` niet via `generate_content` blijkt te werken: `gemini-nano-banana-2.1` via dezelfde ingang, of het vlaggenschip via de Interactions-ingang (zonder gedocumenteerd veld voor een blokkade en voor de modelversie)? | eigenaar en ontwerp | 2.1, 2.2 |

## 10. Aanvulling 26-12-2026: de beeldmodellen van OpenAI

**Waarom dit erbij komt.** Standaard V2 (`docs/STANDAARD-V2.md`, deel 2 en 3) vraagt dat Google en OpenAI dezelfde
proefplaat maken; daarna kiest de eigenaar één vast model. De goedgekeurde Noah-platen komen uit ChatGPT Images. In
een vaste kamer wordt alleen een vlak beschilderd: een basisbeeld plus een masker. Wat de engine daarvoor vraagt, staat
in het ontwerp (§17.6).

**Hoe zeker is dit?** De sites `developers.openai.com` en `platform.openai.com` zijn vanuit deze werkomgeving niet te
openen. Er zijn twee bronnen: zoekresultaten van 26-12-2026 ([ZOEK], dus UNVERIFIED) en het officiële Python-pakket
`openai` 3.76.1 van PyPI, op 26-12-2026 geïnstalleerd in een eigen map en gelezen (**[SDK-O]**, VERIFIED; de teksten in
dat pakket komen uit de officiële API-beschrijving). Met dat pakket zijn twee kleine proeven gedaan zonder
netwerkverbinding, met verzonnen antwoorden (**[PoC-O]**, 10.2). Er is geen model aangeroepen, geen sleutel gebruikt en
niets betaald. In de `.venv` van het project is niets geïnstalleerd.

| Feit | Bron en status |
|---|---|
| Modellen: `gpt-image-2.6-sunburst` ("for fine detail") en `gpt-image-2.6-flare` ("for quick iterations"). Voor `gpt-image-1.5` en `chatgpt-image-latest` is 1-12-2026 als stopdatum aangekondigd, voor `gpt-image-2` 10-2-2027 | [SDK-O] `types/image_model.py`, `types/image_edit_params.py`; VERIFIED |
| Prijs per miljoen tokens: tekst in $5, beeld in $8, beeld uit $30 | [ZOEK] `https://developers.openai.com/api/docs/pricing`; UNVERIFIED |
| Maten: elke zijde een veelvoud van 16, hooguit 3.840 pixels, verhouding van 1:3 tot 3:1, samen 655.360 tot 8.294.400 pixels. Alleen bij GPT Image 2.5 heet alles boven 2560 × 1440 nog een proef | [SDK-O] `types/image_edit_params.py`, `size`; VERIFIED |
| Bewerken met een masker: een geldige PNG kleiner dan 4 MB, even groot als het beeld. Volledig doorzichtig (alfa 0) is het vlak dat opnieuw wordt gemaakt. Bij meer beelden hoort het masker bij het eerste | [SDK-O] zelfde bestand, `mask`; VERIFIED |
| Het masker is een aanwijzing, geen harde grens | [ZOEK] `https://developers.openai.com/api/docs/guides/image-generation`; UNVERIFIED |
| Hooguit 16 beelden per bewerking, elk PNG, WebP of JPEG en kleiner dan 50 MB | [SDK-O] zelfde bestand, `image`; VERIFIED |
| De beeldopdracht mag 32.000 tekens lang zijn | [SDK-O] zelfde bestand, `prompt`; VERIFIED |
| Kwaliteit: `low`, `medium`, `high`, en bij 2.6 ook `xhigh` en `max`; zonder keuze `auto` | [SDK-O] zelfde bestand, `quality`; VERIFIED |
| Uitvoer: standaard PNG, altijd als base64 in het antwoord | [SDK-O] zelfde bestand, `output_format` en `response_format`; VERIFIED |
| Het filter heeft twee standen: `auto` (gewoon) en `low` (minder streng) | [SDK-O] zelfde bestand, `moderation`; VERIFIED |
| Eerste bewerkingen met `gpt-image-2.6-sunburst` kunnen standaard 30 dagen worden bewaard, zodat je erop kunt doorgaan. `store=false` zet dat uit | [SDK-O] zelfde bestand, `store` en `previous_request_id`; VERIFIED |
| Het antwoord noemt het model dat werkelijk antwoordde (soms met een datum erachter), de maat, de kwaliteit en het aantal tokens: tekst in, beeld in, beeld uit | [SDK-O] `types/images_response.py`; VERIFIED |

**Wat hieruit volgt (eigen rekenwerk):**

- 3.840 × 1.920 pixels is precies 2:1, een veelvoud van 16 en 7.372.800 pixels: dat past binnen de grenzen. Op de
  dubbele pagina met afloop (432 × 216 mm) is dat ongeveer 226 ppi. De goede ondergrens is 150 ppi, de streefwaarde 300.
- Het model kan buiten het masker iets veranderen. Daarom plakt de software de rest van de kamer altijd zelf terug
  (ontwerp §17.6). Dat is gewone code en hangt niet af van de dienst.
- Hoeveel tokens een beeld van 3.840 × 1.920 kost, staat in geen enkel zoekfragment en ook niet in het pakket. Zonder dat
  getal is er geen prijs per beeld, en zonder prijs weigert de kostenraming. Er staat dus geen geraden bedrag in de
  prijslijst. Na de eerste echte proef is het bekend: het antwoord noemt het aantal tokens.

### 10.1 Regels voor de adapter

1. **Pakket.** Het officiële pakket, net als bij de andere twee (6.1): `openai>=3.76.1,<4`. Het gebruikt dezelfde
   HTTP-onderlaag (`httpx2`) en past naast `anthropic` en `google-genai`: een proefoplossing op papier
   (`pip install --dry-run` in de projectomgeving) verandert geen enkele bestaande versie. VERIFIED.
2. **Eén vraag, één aanroep.** Het pakket herhaalt zelf twee keer, ook na een time-out ([PoC-O 14, 15]). Bij een beeld
   kan dat drie keer betaald zijn. Dus `max_retries=0`; de gateway herhaalt en legt elke poging vast (zoals bij Google).
3. **Volgorde.** Eerst de basisplaat, dan de voorbeelden in de volgorde van de opdracht, dan het masker. In een proef gaan
   ze precies zo de deur uit ([PoC-O 1]).
4. **Het masker.** Ons masker is een PNG in grijstinten: wit = mag, zwart = blijft (ontwerp §17.6). Overal waar het niet
   zwart is, wordt alfa 0 (doorzichtig); de rest is dekkend. De zachte rand hoort dus bij het vlak dat het model
   schildert. Onze eigen software plakt daarna met de zachte rand terug.
5. **Altijd vast meegeven:** `size`, `n=1`, `quality` (één vaste waarde), `output_format="png"`, `background="opaque"`,
   `moderation="auto"` (nooit `low`), en alleen bij `images.edit` ook `store=False`: `images.generate` kent dat veld in
   pakket 3.76.1 niet. Nooit: `previous_request_id`, `encrypted_edit_state` (elke poging begint op de schone kamer), `input_fidelity` (verouderd), `stream`.
6. **Omgeving.** Het pakket leest `OPENAI_BASE_URL`, `OPENAI_ORG_ID`, `OPENAI_PROJECT_ID`, `OPENAI_ADMIN_KEY`, `OPENAI_CUSTOM_HEADERS` en `OPENAI_LOG`
   ([SDK-O] `lib/_client_auth.py`, `_utils/_logs.py`; [PoC-O 17, 18]). De adapter geeft sleutel en adres zelf mee, weigert te
   starten als `OPENAI_CUSTOM_HEADERS` is gezet, en meldt het als organisatie of project gezet zijn: die bepalen wie de
   rekening krijgt.
7. **De sleutel controleren we zelf vooraf.** Een sleutel met een letter met accent geeft een `UnicodeEncodeError` waarin de
   sleutel staat ([PoC-O 20]).

**Indeling van fouten (voorstel, in de woorden van 5.1).**

| Wat er binnenkomt | Klasse in het pakket | Indeling |
|---|---|---|
| Geen verbinding gemaakt | `APIConnectionError` met oorzaak `httpx2.ConnectError` | `temporary_not_sent` |
| Time-out, of verbroken tijdens het antwoord | `APITimeoutError`; `APIConnectionError` met een andere oorzaak | `temporary_outcome_unknown` (mogelijk betaald) |
| 408, 500, 502, 503 | `InternalServerError`, bij 408 `APIStatusError` | `temporary` |
| 504 | `InternalServerError` | `temporary_outcome_unknown` (mogelijk betaald, zoals een time-out) |
| 429 met code `rate_limit_exceeded` | `RateLimitError` | `temporary` |
| 429 met code `insufficient_quota` of een code die wij niet kennen | `RateLimitError` | `stop_and_ask_human` |
| 401, 403, 404 | `AuthenticationError`, `PermissionDeniedError`, `NotFoundError` | `stop_and_ask_human` |
| 400 met code `moderation_blocked` of `image_content_policy_violation` | `BadRequestError` | uitkomst `blocked`: nooit opnieuw, nooit naar een ander model, naar een mens |
| Andere 400, 409, 413, 422 | `BadRequestError` enzovoort | `permanent` |
| 200 met een lege lijst beelden, of een antwoord zonder de verwachte velden | geen fout ([PoC-O 12, 13]) | uitkomst `no_image` of `unexpected` |
| 200 met kapotte JSON of geen JSON | `json.JSONDecodeError`, `AttributeError` ([PoC-O 21, 22]) | `permanent`, mogelijk betaald |

De code `moderation_blocked` staat in het pakket bij de andere ingang (Responses), met de fase (`input` of `output`) en
soorten erbij. Dat de beeldingang dezelfde code gebruikt, is aannemelijk maar **UNVERIFIED**. Daarom telt een 400 waarvan
de code of het soort `moderation`, `policy` of `safety` noemt ook als blokkade, en gaat elke onbekende 400 naar een mens:
nooit naar een ander model.

### 10.2 De proeven zonder netwerk

Uitgevoerd op 26-12-2026 met Python 3.13, `openai` 3.76.1 en `httpx2.MockTransport`. Alle antwoorden zijn verzonnen; de
proeven laten alleen zien wat het pakket doet.

| Nr | Proef | Uitkomst |
|---|---|---|
| 1 | bewerken met basisplaat, voorbeeld en masker | `POST /v1/images/edits`, `multipart/form-data`; de beelden als `image[]` in de gegeven volgorde, het masker als `mask`; het verzoeknummer uit de kop `x-request-id` |
| 2-8 | fouten 400, 401, 403, 429, 500, 503 | de klassen uit de tabel hierboven; `code` en `type` zijn uit te lezen; de sleutel staat niet in de melding |
| 9-11 | time-out, geen verbinding, verbroken | `APITimeoutError` of `APIConnectionError`; de oorzaak zegt welke van de drie |
| 12, 13 | lege lijst; onbekende vorm | geen fout: velden zijn leeg of `None` |
| 14, 15 | standaardinstelling bij een 500 en bij een time-out | 3 verzoeken in plaats van 1 |
| 16 | beelden als tekst in JSON in plaats van als bestand | ook mogelijk; `store` gaat mee als veld |
| 17, 18 | variabelen uit de omgeving | `OPENAI_BASE_URL` verandert het adres, tenzij de code het zelf meegeeft; organisatie, project en eigen koppen gaan altijd mee |
| 19 | lege sleutel | `OpenAIError` bij het maken van de client; er gaat niets uit |
| 20 | sleutel met een letter met accent | `UnicodeEncodeError` met de sleutel in de tekst |
| 21, 22 | 200 met kapotte JSON; 200 met een webpagina | `json.JSONDecodeError`; `AttributeError` |

**Na te lezen op de site zelf, of te zien bij de eerste echte proef:**

1. of de twee modellen voor het account beschikbaar zijn (de namen zelf staan in het pakket);
2. het aantal tokens (en dus de prijs) voor 3.840 × 1.920 per kwaliteitsstand, en wat basisbeeld, masker en
   voorbeelden kosten;
3. of het model de voorbeelden na de kamer (gezinsportret, vorige plaat, een figuur) goed gebruikt; er mogen er samen 16 mee;
4. hoe een weigering om veiligheidsredenen eruitziet, en hoe een storing: dat verschil bepaalt of een ander model mag
   (hoofdstuk 5);
5. welke modelversie het antwoord noemt;
6. of een beeld een watermerk of herkomstgegevens krijgt;
7. de voorwaarden: gebruik en bewaartermijn van gegevens, en wat geldt voor beelden van (verzonnen) kinderen;
8. of de stijl gelijk is aan die van ChatGPT Images. Dat is *nog onbewezen productkwaliteit*.

### 10.3 Prijzen

De prijzen staan als `unverified` in `pricing@0.2`. Het nameten van de Google-prijzen van 26-12-2026 gaf hetzelfde beeld
als 2.4, met één aanvulling: voor `gemini-nano-banana-3` noemt een zoekfragment nu ook een invoerprijs, $1,50 per miljoen
tokens ([ZOEK] `https://ai.google.dev/gemini-api/docs/pricing`; UNVERIFIED (zoekfragment)).

## 11. Aanvulling 26-12-2026: wat er bij Claude is veranderd

**Bronnen.** De handleiding voor Claude die in deze werkomgeving is meegeleverd (**[SKILL]**, met een modellenlijst van
10-12-2026) en het Python-pakket `anthropic` 2.25.0 van PyPI, op 26-12-2026 opgehaald en alleen gelezen, niet
uitgevoerd (**[SDK-A2]**). Er is geen model aangeroepen. De regels van hoofdstuk 3, 5 en 6 blijven gelden, behalve waar
dit hoofdstuk iets toevoegt.

### 11.1 Een nieuwer model, met een andere bewaartermijn

| Feit | Bron en status |
|---|---|
| Er is een nieuwer Opus-model dan `claude-opus-5-5`, met dezelfde prijs ($4 / $20 per miljoen tokens), hetzelfde venster en dezelfde standaard-effort (`medium`). De precieze naam staat bovenaan de modellenlijst van de dienst | [SKILL] hoofdtekst en `shared/model-migration.md`; [SDK-A2] `types/model.py`; VERIFIED dat het er staat |
| Dat nieuwere model vraagt dat opdrachten en antwoorden **30 dagen worden bewaard**. `claude-opus-5-5` vraagt dat niet | [SKILL] `shared/model-migration.md`; VERIFIED dat het er staat; na te lezen op de officiële bewaarpagina voordat er geld wordt uitgegeven |

**Gevolg.** De standaard blijft `claude-opus-5-5`: de verhalen gaan over een kind en een gezin, en dan is ‘standaard
niets bewaren’ de voorzichtige keuze. Het model staat in de instellingen van een productie en niet in de code; wisselen
kan later zonder nieuwe code. Kiest de eigenaar ooit het nieuwere model, dan hoort daar het besluit over die 30 dagen bij.

### 11.2 Wat de adapter erbij moet kunnen

| Regel | Bron en status |
|---|---|
| **`stop_reason = "schema_enforcement_failed"`.** Het antwoord past ook na alle pogingen van de dienst niet in het schema. Het is een gewoon antwoord (HTTP 200) en het wordt betaald. Niets van de inhoud gebruiken. Uitkomst: `malformed`; opnieuw vragen aan **hetzelfde** model mag, binnen de grens van de gateway. Het is geen weigering en geen reden voor een ander model | [SDK-A2] `types/stop_reason.py`, `types/message.py`; [SKILL] `shared/tool-use-concepts.md`, "When output doesn't match the schema"; VERIFIED |
| JSON staat in het **laatste** tekstblok, en is pas bruikbaar bij `end_turn` | [SKILL] zelfde plek; VERIFIED als regel |
| Woorden die geen JSON Schema zijn (`nullable`, `x-…`) geven bij de nieuwste modellen een 400: de adapter stuurt ze nooit mee | [SKILL] zelfde plek; VERIFIED als regel |
| Ruimte: denken en niet-teruggegeven uitvoer tellen mee voor `max_tokens`. Reken op ongeveer het dubbele van de verwachte lengte | [SKILL] zelfde plek; VERIFIED als advies |
| Een nieuw schema wordt één keer klaargemaakt; te vaak achter elkaar geeft een 429 of 529. Dat is een tijdelijke fout | [SKILL] zelfde plek; [SDK-A2] `types/schema_compilation_rate_limit_exceeded_error.py`; VERIFIED dat de foutcode bestaat |
| **Hoe groot ziet het model een beeld?** Hooguit 2.576 beeldpunten aan de lange kant **en** hooguit 4.784 vakjes van 28 × 28 beeldpunten. De breedte en de hoogte worden elk naar boven afgerond op 28 voor die telling. Een plaat van 2:1 gaat zo op ongeveer 2.576 × 1.288 mee (92 × 46 = 4.232 vakjes) | [SKILL] `shared/vision-coordinates.md` (met de rekenregel); de som is van ons; VERIFIED als regel |
| Zet bij elk beeld `transformations: {"oversized_image": "error"}`. Dan maakt de dienst een te groot beeld nooit stil kleiner, maar krijg je een 400 | [SDK-A2] `types/image_transformations_param.py`; VERIFIED |
| **Een plek op een beeld vraag je in beeldpunten van het beeld zoals het is verstuurd**, met de maat erbij, nooit in procenten: "Claude does poorly with normalized ones". De adapter rekent daarna zelf om naar de procenten van de engine | [SKILL] `shared/vision-coordinates.md`; VERIFIED als advies; hoe nauwkeurig het bij onze platen is, is onbewezen |
| Een fout tijdens een stream wordt niet herhaald en komt binnen als een algemene fout, soms met status 200: de adapter kijkt naar het type van de fout | [SKILL] `shared/error-codes.md`, "Errors in a stream"; VERIFIED als regel |

### 11.3 Bewust anders dan de handleiding

De handleiding raadt aan om bij deze modellen standaard `fallbacks` aan te zetten: dan gaat een geweigerde vraag vanzelf
naar een ander model. Dat blijft **uit** (8.3): een weigering gaat in dit project altijd naar een mens. De handleiding
kiest standaard het nieuwste model; waarom dit project dat niet doet, staat in 11.1.

## Bijlage A — De werkmap en de nieuwe pakketten

### A.1 De werkmap

Alles wat voor dit document is gedownload, geschreven en uitgevoerd staat in
`/tmp/claude-0/s/436703486373/scratchpad/impl/providers/`. Die map hoort niet bij de repository en kan worden
opgeruimd. Daarom staan de uitkomsten in hoofdstuk 4 en 5 voluit, en staat het kleinste voorbeeld in bijlage B.

| Map | Inhoud |
|---|---|
| `venv/` | Python 3.13.18 met `anthropic` 2.22.0, `google-genai` 3.12.0, `httpx2` 2.18.1, `httpcore2` 2.18.1 en `pydantic` 2.14.4 |
| `venv-a223/` | hetzelfde, met `anthropic` 2.23.0 |
| `poc/` | de proefscripts uit de tabel in 4.1 |
| `logs/` | de uitvoer van elke proef. Een naam met `2.23.0` is de herhaling met die versie. Een naam met `_v1` is de uitvoer van vóór de strengere indeling uit 5.9; de regels die toen al bestonden zijn daarna niet veranderd. |
| `scripts/` | hulpscripts, onder meer de rekensom voor ppi (2.3) en de controle dat de code in 5.9 en in bijlage B letterlijk gelijk is aan de uitgevoerde scripts |
| `dl-discovery/`, `dl-python-genai/`, `dl-python-genai2/`, `dl-cookbook/`, `dl-cookbook2/` | de gedownloade officiële bronnen ([D], [GH-G], [CB]); alleen als gegevens gelezen |
| `extracted-nb-image/`, `resave-test/` | het voorbeeldbeeld uit 2.7 en de proef met opnieuw opslaan |
| `resolve/` | de proefoplossing van de afhankelijkheden (6.2) |

Een proef opnieuw uitvoeren, vanuit de werkmap:

```bash
venv/bin/python -I poc/minimal_example.py          # bijlage B
venv/bin/python -I poc/poc_fallback_matrix.py      # de tabellen van hoofdstuk 5
venv-a223/bin/python -I poc/poc_fallback_flow.py   # dezelfde schets met anthropic 2.23.0
```

Er is geen sleutel nodig. Geen enkele proef maakt verbinding met een dienst: de verzoeken gaan naar
`127.0.0.1`, of nergens heen (`httpx2.MockTransport`).

**De werkmap van de controleur.** De controle (0.4) is gedaan in een eigen map:
`/tmp/claude-0/s/436703486373/scratchpad/impl/controle-providers/`. Ook die map hoort niet bij de repository.

| Map | Inhoud |
|---|---|
| `venv/`, `venv-a223/` | dezelfde versies als hierboven, opnieuw geïnstalleerd |
| `dl-discovery/`, `dl-genai/`, `dl-cookbook/`, `dl-claude-docs/` | de bronnen [D], [GH-G], [CB] en [DOC-A], opnieuw opgehaald |
| `poc-copy/` | een kopie van de proefscripts van de schrijver, opnieuw uitgevoerd |
| `poc-eigen/` | de twee eigen proeven van de controleur: `controle_google_fields.py` en `controle_block_reason.py` ([PoC-CK], 4.4) |
| `scripts/` | hulpscripts: aangehaalde zinnen vergelijken met de bron, regelnummers nalopen, foutklassen tellen, de rekensommen overdoen |
| `logs/` | de uitvoer van de herhaalde proeven (`rerun_*.log`, met 2.23.0 `rerun223_*.log`) en van de eigen proeven |

**Eén logboek van de schrijver is verouderd.** `logs/poc_key_format.log` in de werkmap van de schrijver is gemaakt
vóór de laatste versie van de indeling. Het toont voor een `anthropic`-sleutel met een regeleinde middenin nog de
indeling `temporary_outcome_unknown`. De code in 5.9 geeft daar `permanent` (een `APIConnectionError` zonder
oorzaak); zo staat het ook in 5.2, en zo kwam het uit de herhaling door de controleur. De tekst van dit document
klopt dus; alleen dat ene logboek loopt achter.

### A.2 De 21 pakketten die erbij komen

Uitkomst van de proefoplossing uit 6.2 (`pip install --dry-run`, niets geïnstalleerd). De oplossing koos de
nieuwste versies van vandaag. Pakketten die het project al heeft en die de twee SDK-pakketten ook gebruiken
(`anyio`, `requests`, `typing_extensions`, `websockets`) houden hun huidige versie.

| Pakket | Versie | Pakket | Versie | Pakket | Versie |
|---|---|---|---|---|---|
| `annotated-types` | 0.8.0 | `httpcore2` | 2.18.1 | `pydantic` | 2.14.4 |
| `anthropic` | 2.23.0 | `httpx2` | 2.18.1 | `pydantic_core` | 2.50.5 |
| `cffi` | 2.1.1 | `jiter` | 0.21.0 | `sniffio` | 1.3.1 |
| `cryptography` | 51.0.1 | `opentelemetry-api` | 1.46.2 | `tenacity` | 9.1.4 |
| `distro` | 1.9.0 | `pyasn1` | 0.6.5 | `truststore` | 0.10.5 |
| `docstring_parser` | 0.18.0 | `pyasn1_modules` | 0.4.2 | `typing-inspection` | 0.4.5 |
| `google-auth` | 2.63.7 | `pycparser` | 3.12 | | |
| `google-genai` | 3.12.0 | | | | |

## Bijlage B — Kleinste werkende voorbeeld

Dit script start een nepserver op de eigen machine en stuurt er beide echte SDK-pakketten naartoe, met de
verzonnen sleutel `dummy-sleutel-niet-echt`. Het laat zeven gevallen zien: bij Claude een geslaagd antwoord,
een weigering, een 429 en een 500; bij Google een geslaagd antwoord met de bytes van een beeld, een geblokkeerde
opdracht en een 429. **Alle antwoorden zijn gesimuleerd:** het zijn vaste voorbeeldantwoorden uit het script
zelf. Er is geen model en geen dienst bij betrokken.

Het script is letterlijk zo uitgevoerd (`poc/minimal_example.py`), met `anthropic` 2.22.0 en met 2.23.0. Aan de
omgeving is niets veranderd: `HTTPS_PROXY` bleef staan en de controle van certificaten bleef aan (zie 4.2).

```python
"""Kleinste werkende voorbeeld: beide SDK-pakketten tegen een nepserver op de eigen machine.

SIMULATIE. De antwoorden zijn vaste voorbeeldantwoorden; er is geen model en geen echte sleutel.
"""
import base64
import json
import struct
import threading
import zlib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import anthropic
from google import genai
from google.genai import errors as genai_errors
from google.genai import types
from google.genai.client import DebugConfig


def tiny_png(width: int, height: int) -> bytes:
    """Een geldig PNG-bestand zonder extra bibliotheken."""
    def chunk(kind: bytes, data: bytes) -> bytes:
        body = kind + data
        return struct.pack(">I", len(data)) + body + struct.pack(">I", zlib.crc32(body) & 0xFFFFFFFF)
    rows = (b"\x00" + b"\xc8\x78\x28" * width) * height
    header = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", header) + chunk(b"IDAT", zlib.compress(rows)) + chunk(b"IEND", b"")


CLAUDE_OK = {"id": "msg_voorbeeld", "type": "message", "role": "assistant", "model": "claude-opus-5-5",
             "content": [{"type": "text", "text": "Er was eens een vosje. (voorbeeld)"}],
             "stop_reason": "end_turn", "stop_sequence": None, "usage": {"input_tokens": 412, "output_tokens": 57}}
CLAUDE_REFUSAL = {**CLAUDE_OK, "content": [], "stop_reason": "refusal",
                  "stop_details": {"type": "refusal", "category": "general_harms", "explanation": "Voorbeeld: geweigerd."},
                  "usage": {"input_tokens": 412, "output_tokens": 0}}
CLAUDE_429 = {"type": "error", "error": {"type": "rate_limit_error", "message": "Voorbeeld: limiet bereikt."}, "request_id": "req_voorbeeld"}
CLAUDE_500 = {"type": "error", "error": {"type": "api_error", "message": "Voorbeeld: serverfout."}, "request_id": "req_voorbeeld"}
GOOGLE_OK = {"candidates": [{"content": {"role": "model", "parts": [
                 {"inlineData": {"mimeType": "image/png", "data": base64.b64encode(tiny_png(32, 18)).decode("ascii")}}]},
                 "finishReason": "STOP"}],
             "usageMetadata": {"promptTokenCount": 1310, "candidatesTokenCount": 3780, "totalTokenCount": 5090},
             "modelVersion": "gemini-nano-banana-3-voorbeeld", "responseId": "voorbeeld-1"}
GOOGLE_BLOCKED = {"promptFeedback": {"blockReason": "PROHIBITED_CONTENT"},
                  "modelVersion": "gemini-nano-banana-3-voorbeeld", "responseId": "voorbeeld-2"}
GOOGLE_429 = {"error": {"code": 429, "message": "Voorbeeld: quotum bereikt.", "status": "RESOURCE_EXHAUSTED"}}

REPLIES = {  # scenario -> (status, antwoord); het scenario staat in de kop x-scenario
    "claude-ok": (200, CLAUDE_OK), "claude-refusal": (200, CLAUDE_REFUSAL),
    "claude-429": (429, CLAUDE_429), "claude-500": (500, CLAUDE_500),
    "google-ok": (200, GOOGLE_OK), "google-blocked": (200, GOOGLE_BLOCKED), "google-429": (429, GOOGLE_429),
}


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, *args):  # geen ruis in de uitvoer
        return

    def do_POST(self):
        self.rfile.read(int(self.headers.get("Content-Length") or 0))
        status, reply = REPLIES[self.headers["x-scenario"]]
        payload = json.dumps(reply).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("request-id", "req_voorbeeld")  # Claude geeft bij elk antwoord een verzoeknummer
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)


server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)  # poort 0 = een vrije poort
threading.Thread(target=server.serve_forever, daemon=True).start()
base_url = f"http://127.0.0.1:{server.server_address[1]}"


def claude(scenario: str) -> anthropic.Anthropic:
    # max_retries=0: anders herhaalt het pakket een 429 en een 500 zelf nog twee keer
    return anthropic.Anthropic(api_key="dummy-sleutel-niet-echt", base_url=base_url, max_retries=0,
                               default_headers={"x-scenario": scenario})


def google(scenario: str) -> genai.Client:
    return genai.Client(
        api_key="dummy-sleutel-niet-echt", vertexai=False,
        debug_config=DebugConfig(client_mode=None, replays_directory=None, replay_id=None),
        http_options=types.HttpOptions(base_url=base_url, api_version="v1beta", timeout=5000,
                                       retry_options=types.HttpRetryOptions(attempts=1),
                                       headers={"x-scenario": scenario}))


ask = {"model": "claude-opus-5-5", "max_tokens": 1000, "thinking": {"type": "adaptive"},
       "output_config": {"effort": "medium"}, "messages": [{"role": "user", "content": "voorbeeld"}]}
draw = {"model": "gemini-nano-banana-3", "contents": "voorbeeld",
        "config": types.GenerateContentConfig(response_modalities=["IMAGE"])}

message = claude("claude-ok").messages.create(**ask)
print("claude-ok      :", message.stop_reason, "|", message.model, "|", message.usage.output_tokens, "tokens uit")

message = claude("claude-refusal").messages.create(**ask)
print("claude-refusal :", message.stop_reason, "|", message.stop_details.category, "| blokken:", len(message.content))

try:
    claude("claude-429").messages.create(**ask)
except anthropic.RateLimitError as exc:
    print("claude-429     :", type(exc).__name__, "|", exc.status_code, "|", exc.type, "|", exc.request_id)

try:
    claude("claude-500").messages.create(**ask)
except anthropic.InternalServerError as exc:
    print("claude-500     :", type(exc).__name__, "|", exc.status_code, "|", exc.type, "|", exc.request_id)

client = google("google-ok")  # het client-object in een variabele houden
response = client.models.generate_content(**draw)
part = response.candidates[0].content.parts[0]
print("google-ok      :", response.candidates[0].finish_reason.value, "|", response.model_version, "|",
      part.inline_data.mime_type, len(part.inline_data.data), "bytes")

client = google("google-blocked")
response = client.models.generate_content(**draw)
print("google-blocked :", response.prompt_feedback.block_reason.value, "| candidates:", len(response.candidates or []))

client = google("google-429")
try:
    client.models.generate_content(**draw)
except genai_errors.ClientError as exc:
    print("google-429     :", type(exc).__name__, "|", exc.code, "|", exc.status)

server.shutdown()
```

De uitvoer, gelijk voor beide versies van `anthropic`:

```text
claude-ok      : end_turn | claude-opus-5-5 | 57 tokens uit
claude-refusal : refusal | general_harms | blokken: 0
claude-429     : RateLimitError | 429 | rate_limit_error | req_voorbeeld
claude-500     : InternalServerError | 500 | api_error | req_voorbeeld
google-ok      : STOP | gemini-nano-banana-3-voorbeeld | image/png 88 bytes
google-blocked : PROHIBITED_CONTENT | candidates: 0
google-429     : ClientError | 429 | RESOURCE_EXHAUSTED
```

Wat hieraan te zien is:

- Een weigering en een blokkade geven **geen** Python-fout. De adapter moet `stop_reason` en
  `prompt_feedback.block_reason` zelf lezen.
- Een 429 en een 500 geven bij `anthropic` een eigen foutklasse met `status_code`, `type` en `request_id`. Bij
  Google geeft een 429 een `ClientError` met `code` en `status`.
- Het beeld komt bij Google binnen als `bytes`, al gedecodeerd, met het MIME-type erbij.
- In dit voorbeeld staat `max_retries=0`, zodat elke fout precies één verzoek is. De adapter gebruikt bij Claude
  de standaard van twee herhalingen (5.6).
