# START HIER — Dear Chapter van A tot Z

Dit is het eerste document voor iedere nieuwe sessie (mens of AI). Het zegt wat dit project is, waar alles staat,
wat er af is en wat er in welke volgorde moet gebeuren. Alle informatie staat in deze repository; je hebt Notion
niet meer nodig.

Dit document vat samen en verwijst. Het bevat geen nieuwe besluiten. Waar het afwijkt van een document waarnaar het
verwijst, geldt dat document.

## 1. Wat we bouwen

**Dear Chapter**: persoonlijke Nederlandse voorleesboeken voor jonge kinderen over een betekenisvolle
levensgebeurtenis. Het eerste thema is de komst van een broertje of zusje. Een ouder vult een vragenlijst in; het
systeem maakt daaruit een compleet boek (verhaal, illustraties, kaft, opmaak, drukklare PDF) en legt dat ter
beoordeling voor aan een mens. Alleen die eindcontrole blijft handwerk.

De eigenaar leert tijdens het bouwen. Leg belangrijke beslissingen kort en begrijpelijk uit, toets kritisch, en houd
hypotheses gescheiden van bewijs (`docs/notion/00-project-instructions.md`).

## 2. Lees in deze volgorde

| # | Document | Waarom |
|---|---|---|
| 1 | `CLAUDE.md` | Werkafspraken, architectuur, regels van het datamodel, codeafspraken, commando's. Bindend. |
| 2 | `docs/STANDAARD-V2.md` | De leidende standaard sinds 26-12-2026: stijl, vaste kamers, vragenlijst 1.2, verhaalsysteem, controles. Goedgekeurd door de eigenaar. Bindend, en gaat vóór waar een ouder document iets anders zegt. |
| 3 | `docs/OPDRACHT-AUTONOME-PRODUCTIE-ENGINE.md` | De letterlijke opdracht van de eigenaar, met de aanvullende randvoorwaarden. Bindend, behalve waar Standaard V2 (deel 12) een regel vervangt. |
| 4 | `docs/IMPLEMENTATIELOGBOEK.md` | Wat er per ronde is gebouwd, de vaste grenzen, wat de eigenaar nog moet aanleveren. |
| 5 | `README.md`, sectie "Voortgang" | De actuele stand van de software, met bewijsniveau per onderdeel. |
| 6 | `docs/notion/00-lees-eerst-master-production-standard.md` | De vorige inhoudelijke werkstandaard, geldt nog waar Standaard V2 niets zegt: product, redactie, beeld, promptsjabloon, goedgekeurde manuscripten, kwaliteitspoorten. |
| 7 | `docs/ONTWERP-PRODUCTIE-ENGINE.md` | Het ontwerp van de engine. Lees §0, §1 en §9, en verder alleen wat je pakket nodig heeft (het is groot). |
| 8 | `docs/specs/01` t/m `04` | Uitvoerbare specificaties: intake en personalisatie, verhaal en redactie, beeld/QA/opmaak, externe diensten. |
| 9 | `docs/notion/README.md` | Index van alle overige projectdocumentatie (onderzoek, vragenlijst, frameworks, webshop). |

Lees de bron die bij je taak hoort helemaal, niet alleen een samenvatting.

**Ga je verder met bouwen (ronde 5 t/m 8)?** Lees dan ook `bouw/LEESMIJ.md`, deel B: waar de bouw staat, de vaste
werkwijze met de workflowscripts en pakketkaarten, en het ongecontroleerde halve werk van ronde 5. Sinds 25-12-2026
gaat de bouw verder met Claude Code in VS Code op de pc van de eigenaar.

## 3. Waar staat wat

| Onderwerp | Plek |
|---|---|
| **Leidende standaard**: stijl, kamers, vragenlijst 1.2, verhaal, controles | `docs/STANDAARD-V2.md` |
| Code | `src/kinderboek/` (`core` opslag, `engine` productie, `services` externe diensten, `orchestrator` aansturing, `lab` schermen) |
| Tests | `tests/` (`python -m pytest`), geparkeerde stresstests in `tests/adversarial/` |
| Opdracht, ontwerp, logboek | `docs/OPDRACHT-*.md`, `docs/ONTWERP-*.md`, `docs/IMPLEMENTATIELOGBOEK.md` |
| Audit van 18-12-2026 | `docs/audit-2026-12-18/` |
| Specificaties | `docs/specs/` (met voorbeeldmanuscripten en promptsjabloon V1.1 in `voorbeelden/`) |
| Klantonderzoek en prijshypotheses | `docs/notion/01`, `02a`, `02b` |
| Vragenlijst V1.1 | `docs/notion/04`, uitgewerkt in `docs/specs/01` |
| Personalisatieregels PL-01 t/m PL-14 | `docs/notion/06`, uitgewerkt in `docs/specs/01` |
| Redactie en alle manuscripten | `docs/notion/07`, uitgewerkt in `docs/specs/02` |
| Beeldstandaard, kaftregels, beeldcontrole | `docs/notion/08`, uitgewerkt in `docs/specs/03` |
| Architectuur op hoofdlijnen, kosten per boek | `docs/notion/03` |
| Webshop (Shopify) | `docs/notion/09` |
| Roadmap fase 0-9 en geschiedenis | `docs/notion/00-hub-product-development.md` |

## 4. Waar we staan (25-12-2026)

Onderscheid steeds: **aantoonbaar werkend**, **gesimuleerd** (mock, proefbeeld) en **nog onbewezen productkwaliteit**.

**Software.** Rondes 1 t/m 4 van het ontwerp zijn gebouwd, elk onafhankelijk gecontroleerd: beveiligde kern,
databaseschema voor de productie-engine, producties met lease en herstel, intake, merkmasters en referenties,
QA-opslag, stapcontext en de lijst van 17 stappen, nagebootste externe diensten met prijsberekening, standaarden en
zes testprofielen, opmaak volgens de Master, kaft, drie soorten uitvoer en PDF-export. Het Production Lab draait.
**Er is nog geen uitvoerder (runner) en geen enkele productiestap; er is geen echte koppeling met een taal- of
beeldmodel.** Het systeem kan dus nog geen boek maken uit een vragenlijst. De precieze stand staat in `README.md`
("Voortgang"); controleer die en draai de tests voordat je iets beweert.

**Inhoud.** Vragenlijst V1.1, personalisatieregels, redactioneel kader en beeldstandaard liggen vast op
ontwerpniveau. Goedgekeurde manuscripten: Sophie A (8 spreads, 319 woorden) en Noah C "Noah en de kleinste coureur"
(6 spreads, 188 woorden). Niets hiervan is getest met echte ouders of kinderen.

**Beeld.** Handmatige proeven, geen vrijgave. Noah: vier pagina's staan als voorbeeld in de webshop; de reeks voor
de homepage is nog niet door de eigenaar goedgekeurd; twee pagina's ontbreken. Sophie: opnieuw illustreren vanaf
spread 1 met de goedgekeurde tekst en de Noah-layout staat nog open. Lees vóór iedere illustratiesessie het blok
"Beeldcontrole vóór oplevering" bovenaan `docs/notion/08-visual-framework.md`.

**Webshop.** Shopify-proefwinkel, live achter een wachtwoord, met de geschilderde homepage en het voorbeeldboek van
Noah. Geen echte producten, geen bestelroute, geen koppeling met de engine. De open punten staan bovenaan
`docs/notion/09-webshop-en-hero-shopify.md`.

**Nog nergens bewezen:** echte tekst- en beeldkwaliteit uit de engine, een gedrukt boek, kosten per boek,
klantvraag, betalingsbereidheid en marge.

## 5. Wat er moet gebeuren, in volgorde

### A. De productie-engine afbouwen (rondes 5 t/m 8)

Volgens `docs/ONTWERP-PRODUCTIE-ENGINE.md` §9 en met de werkwijze uit het logboek: per pakket bouwen, een andere
agent controleert onafhankelijk, dan pas committen; na elke ronde alle tests, de stresstests en een volledige
mockproductie; daarna README "Voortgang" en het logboek bijwerken.

| Ronde | Pakketten | Resultaat |
|---|---|---|
| 5a (eerst, niet begonnen) | Standaard V2 verwerken: nieuwe standaarden, opmaak, vaste kamers, bijgewerkte aanwijzingen (`docs/STANDAARD-V2.md`, deel 12) | Ronde 5 bouwt op de nieuwe stijl, vragenlijst en werkwijze |
| 5 (begonnen, niet af) | EF gateway, providerregister, grootboek · E-IN inputvalidatie en personalisatie · E-STORY1 vaste vorm en vergrendeling · E-VIS1 storyboard en promptcompiler · E-VQA visuele controles · O1 runner, ingangen en besluiten | De eerste stappen draaien onder een runner |
| 6 | E-BRIEF Story Brief en Story Bible · E-STORY2 schrijven, beoordelen, herzien · E-REF referenties · E-ART illustraties, kaft, gerichte correctie · E-BOOK opmaak, integrale controle, reviewpakket · E-FB feedback | Eerste volledige **mock**productie van vragenlijst tot "wacht op beoordeling" |
| 7 | SV2 echte adapters · LAB productieoverzicht en beoordelen · T14 scenario's, CLI en demo | Echte modellen aansluitbaar (betaalde aanroepen blijven standaard uit) |
| 8 | DOC documentatie en dekkingsmatrix · eindrapport | Opdracht afgerond en verantwoord |

Ronde 5 is op 20-12-2026 begonnen en twee keer onderbroken: door de weeklimiet van het account en door de verhuizing
naar de pc. Het halve werk staat ongecontroleerd in `bouw/rondes/r5/half-werk/` en zit niet in de code; hoe het verder
gaat, staat in `bouw/LEESMIJ.md` (B4).

Eis uit het overdrachtsdocument (sectie F) die hierin moet landen: **één promptbron** voor handmatige beelden en
voor de engine. Dezelfde versieerbare stijl- en layoutprofielen, Story Bible, scènebrief en promptsjabloon; het Lab
biedt zowel "kopieer de complete prompt" als de API-route, met dezelfde verantwoording. Geen tweede, losse werkwijze.

### B. Parallel, buiten de code

Sinds Standaard V2 heeft elk boek 8 verhaalplaten. De tekst van Noah 5 tot en met 8 en het testverhaal van Lucas (deel 9
en 10 daar) wachten nog op het oordeel van de eigenaar.

1. **Voorbeeldboeken afmaken.** Noah (6 spreads) en Sophie (8 spreads), één spread tegelijk, met QA vóór een beeld
   canon wordt. Volg het hervatprotocol in sectie I van het overdrachtsdocument.
2. **Webshop.** De open punten van pagina 09 afwerken: ontbrekende Noah-pagina's, echte producten, teksten laten
   goedkeuren, winkelnaam, toestemming voor de foto.

### C. Na ronde 7: van gesimuleerd naar echt

Dit kan pas als de eigenaar heeft aangeleverd wat in §6 staat.

1. Eerste echte proefboeken met een goedgekeurd budget; kosten per goedgekeurd beeld en per boek meten.
2. Handmatige en automatische route vergelijken op dezelfde testset.
3. Maten van de drukker laten bevestigen, een **proefdruk** maken en beoordelen (leesbaarheid, kleur, snijrand).

### D. Valideren en lanceren (roadmap fase 8 en 9)

1. Kwalitatieve tests met ouders op een fysiek exemplaar.
2. Kleine betaalde pilot (eerste 10-20 bestellingen) met menselijke controle op elk boek; meten: aankoopgedrag,
   acquisitiekosten, uitval, correcties, tijd.
3. Privacy en voorwaarden regelen vóór echte kindgegevens: grondslag, toestemming, afspraken met de aanbieders van
   de modellen.
4. Webshop koppelen aan de engine: bestelling → intake → productie → beoordeling → drukker. Betaling en
   print-on-demand zijn nu alleen nagebootst.
5. Gecontroleerde groei met een versieerbare verbetercyclus: feedback vastleggen, één wijziging tegelijk, vaste
   regressietests, pas daarna een nieuwe versie toelaten.

Prijzen (Original €39,95, Complete €54,95, Premium €74,95, extra exemplaar €24,95) zijn voornemens en hypotheses,
geen bewezen aanbod.

## 6. Wat alleen de eigenaar kan aanleveren

- De zes nieuwste **Noah-platen zonder tekst**: dat worden de nieuwe masters VIS-S02 (stijl) en VIS-L02 (opmaak) van
  Standaard V2. En de geschilderde, goedgekeurde kamerplaten.
- De originele masterbeelden **VIS-S01** (Sophie keuken, `IMG_8953(3).jpeg`) en **VIS-L01** (Noah race-spread), en
  de overige referentiebeelden; de lijst staat in `docs/notion/README.md`. Zonder deze kan de beeldroute niet echt
  worden getest.
- API-sleutels (nooit in de code; alleen via omgevingsvariabelen) en een goedgekeurd budget.
- Controle van prijzen en voorwaarden van de diensten vóór de eerste betaalde aanroep.
- Bevestiging van de maten van de drukker.
- Goedkeuring van de voorlopige standaarden en drempels, en de besluiten die in het logboek onder "Nog nodig van de
  eigenaar" staan.
- Schriftelijke toestemming voor de foto die op de webshop bij Sophie wordt gebruikt.
- Het Shopify-thema (`DESIGN.md` en de themabestanden), als de webshop ook vanuit deze repository onderhouden moet
  worden. Dat staat nu alleen in de winkel.

Vraag pas om input als al het werk dat zonder de eigenaar kan, klaar is.

## 7. Vaste grenzen

- Geen betaalde aanroepen zonder vooraf goedgekeurd budget. Nooit echte bestellingen, betalingen, deployments of
  drukorders.
- Uitsluitend verzonnen klantgegevens; geen echte kinderfoto's of kindgegevens in tests.
- Een mock is altijd herkenbaar als mock en telt nooit als bewijs voor kwaliteit.
- Nooit een vervanger uitgeven als VIS-S01 of VIS-L01. Maten van de drukker bevestigt alleen een mens.
- Het beeldmodel schrijft nooit verhaaltekst; tekst is altijd een aparte laag. Manuscripten wijzigen alleen als
  aparte redactionele revisie, met reden en menselijke goedkeuring.
- Terugvallen op een ander model alleen bij een technische storing, nooit om een weigering te omzeilen; elke
  modelwissel wordt vastgelegd.
- Geen therapeutische claims. AI-sfeerbeelden nooit presenteren als klantreactie of als bewijs van drukkwaliteit.
- Geen geschiedenis herschrijven in git. Niets beweren over de code zonder het te hebben gedraaid.

## 8. Na elke sessie

Leg vast wat er is besloten en gedaan: README "Voortgang" en `docs/IMPLEMENTATIELOGBOEK.md` voor de software;
een nieuw of bestaand document in `docs/` voor inhoudelijke besluiten. De bestanden in `docs/notion/` blijven een
ongewijzigde momentopname. Commit en push, zodat de volgende sessie verder kan waar deze ophield.
