# Specificatie 01 — Intake en personalisatie

Vragenlijst V1.1, het inputbeleid, Personalization Logic PL-01 t/m PL-14, de Story Brief, de regels over
waarheid en de zes fictieve testprofielen, vastgelegd als uitvoerbare specificatie voor de productie-engine.

- **Soort document:** specificatie. De bron is Notion (alleen gelezen). Dit is geen ontwerp van code en geen
  bewijs dat iets werkt. Voor dit document is geen code gewijzigd en geen test gedraaid.
- **Gelezen op:** 18-12-2026, live uit Notion (alleen-lezen).
- **Gecontroleerd op:** 18-12-2026, door een onafhankelijke controleur die het document opnieuw naast de bron
  heeft gelegd en verbeterd (zie 9.4).
- **Voor wie:** de ontwerpers en bouwers van intake, personalisatie en verhaalengine, en de onafhankelijke
  controleur die dit document tegen de bron legt.

**Inhoud**

| Hoofdstuk | Wat staat er |
|---|---|
| 0. Leeswijzer | Hoe je ziet wat uit Notion komt en wat een voorstel is; afkortingen van de bronnen. |
| 1. Bronnen en status | Welke pagina's zijn gelezen, wanneer ze voor het laatst zijn bewerkt, en wat nu geldt. |
| 2. Vragenlijst V1.1 als contract | Alle 18 vraaggroepen met voorgestelde sleutels, keuzes, verplicht of optioneel, en voorwaarden. |
| 3. Validatieregels | Wanneer de productie stopt en vraagt, wat optioneel is, en welke tegenstrijdigheden mogen blijven. |
| 4. PL-01 t/m PL-14 | Elke regel met status, invoer, uitvoer, en of gewone code volstaat of een oordeel nodig is. |
| 5. De Story Brief | De opbouw van de bestaande briefs en een voorgestelde vaste opbouw. |
| 6. Regels over waarheid | Niets verzinnen als feit, geen ongevraagde onthulling, herkomst per feit. |
| 7. De zes testprofielen | Sophie, Noah, Emma, Lucas, Levi en Mila: wat Notion geeft, wat open is, en een bevestigde testvariant. |
| 8. Gaten en open vragen | Wat de code nodig heeft en Notion niet vastlegt, met een omkeerbaar voorstel per gat. |
| 9. Verantwoording van de controle | Wat is nagelopen, verschillen met eerdere notities, wat niet na te gaan was, en wat de onafhankelijke controle heeft verbeterd. |

## 0. Leeswijzer

**Wat komt uit Notion en wat is een voorstel?**

| Zo staat het er | Betekenis |
|---|---|
| Tekst met een bron tussen blokhaken, bijvoorbeeld [04·V1.1·Q5] | Staat zo in Notion. Tekst tussen "aanhalingstekens" is letterlijk overgenomen. Dubbele aanhalingstekens binnen zo'n citaat zijn enkele geworden; "…" betekent dat er iets is weggelaten. In de tabellen van hoofdstuk 7 staat de bron boven de tabel. |
| Aanhalingstekens zonder bron | Een voorbeeld of een eigen term van deze specificatie, bijvoorbeeld een voorgestelde vraagtekst of een label uit de bestaande code. |
| **(voorstel)** | Staat niet in Notion. Het is een voorstel van deze specificatie en is omkeerbaar. Dit geldt voor álle machinesleutels (`child_name`, `expected`, …), voor de regelnummers `IV-…`, `WR-…` en `GAP-…`, en voor elke "bevestigde testvariant". Notion bevat geen enkele machinesleutel. |
| **niet in Notion** | Notion zegt hier niets over. Er is niets bijverzonnen. |
| **VASTGESTELD** | Uitdrukkelijke eis of uitdrukkelijk besluit. |
| **VOORLOPIG** | Voorlopige werkstandaard ("kandidaat", "voorlopig", "werkbasis"). |
| **HYPOTHESE** | Voorstel, onbewezen idee, of materiaal dat Notion zelf historisch noemt. |

**Afkortingen van de bronnen**

| Afkorting | Bron |
|---|---|
| [04·…] | Notion-pagina 04 — Personalization Questionnaire. Na de punt staat de sectie: `V1.1·Q5` = sectie "V1.1 — kandidaatvragenlijst na vijf interne gevallen", vraaggroep 5; `Inputbeleid` = "V1.1 — inputbeleid voor ontbrekende en vage informatie"; `Regressie` = "Handmatige regressiecheck tegen de vijf gevallen"; `Besluit` = "Besluit — voorlopige afronding fase 1 (13 december 2026)"; `CRO` = "CRO/UX-laag — 14 december 2026"; `Test 01` … `Test 05` = de testsecties; `V1` = "V1 — Evidence-informed questionnaire (13 december 2026)" (historisch). |
| [06·…] | Notion-pagina 06 — Personalization Logic. `Audit` = "Regel-audit PL-01–13 — contrasten (handmatig)"; `V0.2` = "Personalization Logic V0.2 — geconsolideerde werkbasis"; `Ontwerpgat` = "Nieuw ontwerpgat — identiteit en bronversie"; `Vijf profielen` = "Vijf profielen en acceptatie"; `Aanvulling` = "Aanvulling — creatieve vrijheid en overdracht naar fase 3". |
| [M§A] … [M§H] | 00 — Master Production Standard & Handover V1.1, sectie A t/m H. |
| [Hub·…] | Projecthub "Children's Books — Product Development". |
| [05§3] | 05 — Projectrapport, sectie 3. |
| [07·…] | 07 — Editorial Framework. |
| [03·…], [08·…], [PI·Productkaders] | 03 — Blueprint V1 (historisch), 08 — Visual Framework, 00 — Project Instructions. |
| [Opdracht §1], [Opdracht §2], [Opdracht §3], [Opdracht §5], [Opdracht §6], [Opdracht §14] | `docs/OPDRACHT-AUTONOME-PRODUCTIE-ENGINE.md` in deze repository (de opdracht van de eigenaar; geen Notion). Het cijfer is het genummerde deel van de opdracht: 1 Hoofdopdracht, 2 Werkwijze en autonomie, 3 Voorlopige implementatiekeuzes, 5 Centrale Production Orchestrator, 6 Intake en personalisatie, 14 Verplichte teststrategie. |

**Privacy.** De eigenaar heet in dit document altijd "de eigenaar". Fictieve kinderen staan er met hun naam;
hun familieleden alleen met hun rol (mama, papa, mami, opa, oma). Notion geeft bij het profiel van Levi
voornamen voor vier familieleden; die zijn hier bewust weggelaten. Huisdieren en knuffels zijn verzonnen
verhaalelementen en houden hun naam (hond Bo, knuffel Dikkie).

## 1. Bronnen en status

### 1.1 Gelezen pagina's

Alle pagina's zijn op 18-12-2026 live gelezen. Notion markeert ze allemaal als "unverified" (geen
verificatiestempel in Notion zelf). Geen enkele pagina was afgekapt en er waren geen onleesbare blokken.

| Pagina | Pagina-id | Laatst bewerkt in Notion (UTC) | Titel zegt | Actueel inhoudslabel (dit geldt) |
|---|---|---|---|---|
| 04 — Personalization Questionnaire | `43511982eef481a5a4abf0894d90e3f8` | 2026-12-14 17:33:56 | "Working Draft V0.2" | **V1.1** ("V1.1 — kandidaatvragenlijst na vijf interne gevallen"), door het besluit van 13-12-2026 de "voorlopig geaccepteerde werkbasis", plus de "CRO/UX-laag — 14 december 2026". V0.1, V0.2, V0.3, V1 en de tests 01–05 staan er nog in als geschiedenis. |
| 06 — Personalization Logic | `43511982eef481969203e472e0e6cc07` | 2026-12-13 18:27:30 | "Working Draft V0.1" | **"Personalization Logic V0.2 — geconsolideerde werkbasis"**, met PL-01 t/m PL-14 en de Story Briefs V0.1. |
| 00 — Master Production Standard & Handover V1.1 | `43811982eef48172a7dafa7e7cc4ab12` | 2026-12-16 11:00:59 | "LEES EERST … V1.1" | "Actuele overdracht — 16 december 2026". **Leidend document.** |
| Projecthub "Children's Books — Product Development" | `43411982eef48188a0a5c425de278753` | 2026-12-16 11:01:26 (Notion geeft de inhoud zelf "as of" 2026-12-16 12:04:38) | — | "LEES EERST — Actueel hervatpunt 16 december 2026 (leidend)". Oudere statusblokken zijn geschiedenis. |
| 05 — Projectrapport | `43511982eef4814eab60f60eeeae8868` | 2026-12-13 17:05:28 | "Fase 1 afgesloten, fase 2 gestart" | "V1.0 — compact overdrachtsrapport" van 13-12-2026. Vat V1.1 samen. |
| 07 — Editorial Framework | `43511982eef48161a4ecde30d017f78c` | 2026-12-16 11:01:29 | "V0.1 & eerste schrijfexperiment" | "Editorial Framework V1.0 — voorlopige werkstandaard". **Enige bron van het profiel Mila.** |
| 03 — AI Book Production System | `43511982eef481f698a8e2b6bb4336af` | 2026-12-16 11:01:31 | "Technical & Editorial Blueprint V1" | Historisch: "historisch voorstel, niet goedgekeurd" [05§5]. Bron van de oudere Lucas (3,5 jaar). Het bovenste blok "Actuele architectuur — geconsolideerd ontwerpvoorstel" is een voorstel. |
| 08 — Visual Framework | `43511982eef48123907fdc0ed50eb7e6` | 2026-12-16 11:01:27 | "Working Draft V0.1" | Bovenaan staan "LEIDENDE AANVULLING — Gepersonaliseerde paginaornamenten, scènes en promptpariteit (16 december 2026)" en "LEIDEND — Visual & Spread Layout Standard V1.0 \| Besluit 16 december 2026"; die gaan over beeld en opmaak en vallen buiten dit document. Hier alleen gebruikt voor de ontwerpkeuzes rond Sophie en voor de vermelding van Mila in de kaft-testset. |
| 00 — Project Instructions | `43511982eef481b8853add6ced258c94` | 2026-12-13 20:39:05 | "Gefaseerd leren & ontwikkelen" | Sectie "Productkaders". |

### 1.2 Wat is leidend

1. **De Master is leidend.** "Waar dit document een expliciet nieuw besluit bevat, prevaleert dat boven oudere
   tegenstrijdige voorstellen." [M, inleiding] — VASTGESTELD.
2. De Master verwijst voor intake en personalisatie naar de bronpagina's: pagina 04 voor "Alle exacte
   vraaggroepen, conditionele logica, bronstatus en CRO" en pagina 06 voor "PL-01–14, Story Brief, onzekerheden
   en creatieve ruimte" [M§A, bronregister], en: "Zie alle PL-01–14 en exacte vragenlijst V1.1 in bronnen."
   [M§B]. Ook pagina 07 zegt: "PL-01–14 en vragenlijst V1.1 blijven bron." [07·Drie niveaus van sturing].
3. Binnen een pagina wint het nieuwste inhoudslabel van de paginatitel (zie de tabel hierboven).
4. Er is **geen tegenspraak gevonden** tussen de Master en de pagina's 04 en 06 op het gebied van intake en
   personalisatie. Eén spanning is wel genoteerd, zie GAP-22 (een scènenotitie in de Master toont een
   zwangere moeder, terwijl de vragenlijst niet vraagt wie zwanger is).
5. De opdracht van de eigenaar noemt hetzelfde contract: "Intakecontract: Questionnaire V1.1" [Opdracht §3]
   en "Implementeer alle relevante vraaggroepen uit Questionnaire V1.1 als versiegebonden contract."
   [Opdracht §6]. De keuzes in §3 noemt de opdracht zelf "omkeerbare technische werkdefaults, geen definitief
   goedgekeurde commerciële beslissingen" [Opdracht §3].

### 1.3 Status van de inhoud

| Onderdeel | Status in Notion | Label |
|---|---|---|
| Vragenlijst V1.1 | "Status: voorlopig ontwerp, ter goedkeuring, niet commercieel gevalideerd." [04·V1.1, kop]; "V1.1 is daarmee de voorlopig geaccepteerde werkbasis; niet definitief of commercieel gevalideerd. Nieuwe bevindingen in volgende fases mogen leiden tot V1.2." [04·Besluit] | VOORLOPIG |
| Inputbeleid V1.1 | Onderdeel van V1.1 [04·Inputbeleid]; samengevat in [05§3] | VOORLOPIG |
| CRO/UX-laag | De eis zelf heet in Notion een "Expliciete eis" van de eigenaar: "de ouder vooraf helder uitleggen waarom gerichte vragen betekenisvolle personalisatie mogelijk maken; duidelijke progress bar; tussentijdse complimenten of samenvattingen; zichtbare voortgang en visuele beloning". Verder: "Dit is een aanvulling op V1.1, geen nieuwe vragenlijst of projectfase. Nog niet gebouwd of met ouders getest." Alles daaronder staat onder het kopje "Voorgesteld ontwerp:". [04·CRO] | VASTGESTELD voor de eis zelf; HYPOTHESE voor het voorgestelde ontwerp (niet gebouwd, niet getest) |
| PL-01 t/m PL-11 | Kandidaatregels, in de audit "Behouden" [06·Audit]; samengebracht in V0.2 [06·V0.2] | VOORLOPIG |
| PL-12 en PL-13 | "Experimentele ontwerpkeuze, niet verplicht" en "Architectuurhypothese, fase 3 vergelijking" [06·Audit]; "PL-12/13 blijven hypotheses, geen bewezen vereisten" [Hub·Fase 2 interne stresstest afgerond] | HYPOTHESE |
| PL-14 | "PL-14 kandidaat" [06·Ontwerpgat]; "één nieuw technisch kandidaatprincipe PL-14" [Hub·Fase 2 interne stresstest afgerond] | VOORLOPIG |
| Story Briefs V0.1 | "redactioneel voorstel op basis van fictieve data, nog niet goedgekeurd via manuscript/voorleesproef" [06·Story Brief — Sophie V0.1] | VOORLOPIG (werkbriefs; niet goedgekeurd voor productie) |
| Harde grenzen (juiste identiteit, rol en babyfase; geen ongevraagde onthulling; geen onbevestigd feit als feit) | [M§H], [M§B], [07·Drie niveaus van sturing], [06·V0.2] | VASTGESTELD |
| V0.1–V1 van de vragenlijst, bevindingen F01–F11, oudere voorbeelden | Notion bewaart ze als geschiedenis | HYPOTHESE (historisch) |

Niets hiervan is met ouders, kinderen of echte klanten getest. Notion zegt dat zelf bij elk onderdeel
(bijvoorbeeld "Geen live formulier geïmplementeerd." [04·V1.1, kop] en "Geen empirische claims over het effect
van een specifieke regel." [06·V0.2]).

## 2. Vragenlijst V1.1 als contract

### 2.1 Uitgangspunten

- Wat de intake kan aanleveren, in de woorden van de Master: "Naam, uiterlijk, leeftijd, gezinsrollen,
  babyfase, beleving/observaties, voorkeuren, routines, interesses en ouderdoelen kunnen het verhaal sturen.
  Niet elk detail verplicht verwerken." [M§B] — VASTGESTELD.
- De vragenlijst heeft **vijf schermen en 18 vraaggroepen**, "inclusief conditionele/optionele stappen"
  [Hub·vijf interne vragenlijsttests en V1.1; 05§3]. "Aantal vraaggroepen is niet aantal velden of klikken."
  [04·V1.1·Q18]. (De oudere V1 had "13 kernvraaggroepen" [04·V1]; dat getal geldt niet meer.)
- De codes van Notion: "R = vereist antwoord (waar passend onbekend/geen voorkeur geldig); O = optioneel;
  C = conditioneel." [04·V1.1, kop].
- "Voorlopig pilot 2–5 jaar; leeftijd in halve jaren niet noodzakelijk, eventueel 'bijna 4' als ouder dat
  aangeeft. Nederlands." [04·V1.1, kop].
- "Geen nieuwe brede verplichtingen om ieder gat op te lossen." [04·V1.1, kop]. Niet elk gat wordt dus met een
  extra verplichte vraag gedicht.
- Het contract is versiegebonden. Voorstel: elke inzending draagt `questionnaire_version = "1.1"`. Een latere
  V1.2 is een nieuw contract naast dit contract, geen wijziging ervan.
- Notion bevat geen veldnamen. Alle sleutels hieronder zijn een **voorstel** (Engels, snake_case). De Nederlandse
  vraagtekst en de Nederlandse antwoorden komen uit Notion.

### 2.2 Toestanden van een antwoord

Notion onderscheidt drie toestanden die nooit op één hoop mogen. In het inputbeleid heeft de rij "Niet
ingevuld/onbekend/n.v.t." als verwerking: "Verschillende toestanden; geen gegevens verzinnen" [04·Inputbeleid].
De engine moet ze dus apart bewaren.

| Toestand (voorstel) | Betekenis | Wat het níét betekent | Bron |
|---|---|---|---|
| `answered` | De ouder gaf een inhoudelijk antwoord. | — | — |
| `unknown` | De ouder zegt uitdrukkelijk het niet te weten ("weet ik niet", "geen idee", "onbekend"). | Geen "nee" en geen "afwezig". "Onbekend is niet nee." [06·Noah — Feedback en research]; "onbekend ≠ begrijpt niets" [04·V1·Q08]; "Niet weten is niet hetzelfde als afwezigheid." [05§3] | [04·Inputbeleid] |
| `not_answered` | Het veld is leeg gelaten of overgeslagen. | Geen bewijs dat iets er niet is. "Lege velden zijn niet-ingevuld, geen bewijs van afwezigheid." [04·Tests 02–05, inleiding]; "leeg (onbekend/niet ingevuld, geen bewijs dat afwezig)" [04·Test 01] | [04·Inputbeleid] |
| `not_applicable` | De vraag is niet gesteld, omdat de voorwaarde niet gold (voorbeeld in Notion: "geen geboortevraag"). | Geen antwoord en geen ontkenning. | [04·Inputbeleid] |
| `no_preference` / `not_decided` | Een uitdrukkelijke keuze "geen voorkeur" (vraaggroep 12) of "weet nog niet" (vraaggroep 5). Dit is een geldig antwoord op een R-vraag. | Geen toestemming om zelf een ingrijpende keuze te maken (zie IV-10). | [04·V1.1, kop; Q5; Q12] |
| `design_freely` | Alleen bij uiterlijk: de ouder laat de illustratie aan ons over ("Onbekend/zelf laten ontwerpen expliciet mogelijk"). | Geen belofte van gelijkenis. | [04·V1.1·Q16] |
| "zeg ik liever niet" | **niet in Notion.** Vragenlijst V1.1 kent deze antwoordmogelijkheid niet. Voorstel: zie GAP-02. | — | — |

Twee markeringen komen daar los bij (voorstel voor de sleutels; de regels zelf staan in [04·Inputbeleid]):

| Markering (voorstel) | Wanneer | Verwerking volgens Notion |
|---|---|---|
| `vague` | Het antwoord is er, maar is vaag: "Een beetje", "beer". | "Bewaar letterlijk; geen extra specificiteit afleiden; optioneel verduidelijken als essentieel" |
| `conflict` | Antwoorden spreken elkaar tegen: "Zorg + geen zorg". | "UI exclusiviteit, bestaande ambiguïteit bevestigen als dit de plot wijzigt" |

### 2.3 Soorten feiten

Elk antwoord krijgt een soort. De soort bepaalt hoe het in het verhaal gebruikt mag worden. De eerste acht
soorten komen uit de intake; de laatste maakt de engine zelf.

| Sleutel (voorstel) | Soort | Type in het inputbeleid van Notion | Verwerking volgens Notion [04·Inputbeleid] |
|---|---|---|---|
| `parent_stated_fact` | Door de ouder opgegeven feit | "Bevestigde ouderinput" (voorbeeld: "Roepnaam, gekozen rollen") | "Behouden zoals opgegeven; ouderrapportage, geen onafhankelijke verificatie" |
| `parent_observation` | Observatie of uitspraak: wat het kind zegt of doet | "Observatie/uitspraak" | "Sterk narratief aanknopingspunt, niet als bewijs van specifieke oorzaak" |
| `parent_interpretation` | Interpretatie of inschatting van de ouder | "Ouderinterpretatie" (voorbeeld: "Onzeker") | "Alleen als gerapporteerde indruk; geen oorzaak/diagnose verzinnen" |
| `parent_expectation` | Voorspelling van de ouder over het kind | Geen eigen rij; wel in de vragen: "markeer voorspelling" [04·V1.1·Q8], "markeer als ouderverwachting" [04·V1.1·Q11] | "ouderverwachtingen zijn scenario's, niet ervaren emoties" [04·Test 01, audit] |
| `expected_plan` | Verwacht plan of verwachte gebeurtenis | "Verwachte gebeurtenis" (voorbeeld: "Oma misschien") | "Onzeker label; niet als vaststaand feit, weglaten of mogelijkheid" |
| `wish_or_goal` | Wens of doel van de ouder | "Ouderdoel" (voorbeeld: "Geruststellen") | "Doelrichting, geen bewijs bestaande angst" |
| `explicit_exclusion` | Uitdrukkelijke uitsluiting (het antwoord op "Is er iets dat we juist niet moeten noemen?") | Geen eigen rij; zie vraaggroep 17 | Harde grens zodra bevestigd: "geen strijd met expliciete grenzen" [07·Voorlopige rubric] |
| `visual_characteristic` | Uiterlijk kenmerk | "Visueel ontbrekend" (voorbeeld: "Haarkleur onbekend") | "Vragen of ouder illustratieve invulling accepteert en preview laten bevestigen" |
| `creative_fiction` | Verzonnen verhaalgebeurtenis (komt nooit uit de intake) | "Creatieve fictie" (voorbeeld: "Speelgoedauto rijdt onder tafel") | "Toegestaan als verhaalgebeurtenis zonder claim over werkelijk persoonlijk feit" |

De werkopdracht voor dit document (niet de opdracht van de eigenaar) noemde zes soorten. Notion onderscheidt
er meer: het projectrapport somt op
"ouderrapportage, observatie/quote, interpretatie, wens, toekomstplan, onbekend/leeg/n.v.t., conflict, creatieve
fictie" [05§3]. Daarom staan `parent_expectation` en `expected_plan` hier apart.

### 2.4 De 18 vraaggroepen

Per vraaggroep: de tekst van Notion, de velden met voorgestelde sleutels, wat "onbekend" en "leeg" betekenen, en
de regels die Notion erbij geeft. "Zo gelezen" betekent: Notion zegt het niet letterlijk; dit is de uitleg van
deze specificatie.

#### Scherm 1 — Hoofdpersoon en gebeurtenis

**Vraaggroep 1 — Roepnaam (R)**

Notion: "Hoe noemen jullie je kind? Roepnaam (R)." [04·V1.1·Q1]

| Sleutel (voorstel) | Type | Toegestane waarden | Verplicht | Voorwaarde | Soort feit |
|---|---|---|---|---|---|
| `child_name` | korte tekst | de roepnaam, vrij in te vullen | ja | geen | `parent_stated_fact` |

- Onbekend of leeg: geen geldig antwoord (de code R laat "onbekend" alleen toe "waar passend"; bij een naam
  past dat niet). Leeg ⇒ IV-01.
- De naam wordt gebruikt zoals opgegeven ("Behouden zoals opgegeven" [04·Inputbeleid]). Historische toelichting:
  "Voornaam of roepnaam … geen volledige naam" [04·V1·Q01].

**Vraaggroep 2 — Leeftijd en aanspreekvorm (R)**

Notion: "Hoe oud is [naam]? 2/3/4/5 jaar; anders → buiten pilot (R). Hoe spreken we over [naam]?
hij/zij/die/bij naam/anders (R, geen afleiding uit naam/beeld)." [04·V1.1·Q2]

| Sleutel (voorstel) | Type | Toegestane waarden | Verplicht | Voorwaarde | Soort feit |
|---|---|---|---|---|---|
| `child_age` | enkelvoudige keuze (geheel getal) | `2`, `3`, `4`, `5`; "anders" → `other` = buiten de pilot | ja | geen | `parent_stated_fact` |
| `child_age_note` (voorstel) | korte tekst | bijvoorbeeld "bijna 4" | nee | geen | `parent_stated_fact` |
| `child_address_form` | enkelvoudige keuze | hij → `he`; zij → `she`; die → `die`; bij naam → `by_name`; anders → `other` | ja | geen | `parent_stated_fact` |
| `child_address_form_other` | korte tekst | vrij in te vullen | ja, als `other` | `child_address_form = other` | `parent_stated_fact` |

- Onbekend of leeg: geen geldig antwoord voor beide vragen ⇒ IV-02 en IV-03.
- "anders → buiten pilot": het systeem maakt dan niet automatisch een boek (IV-02).
- "geen afleiding uit naam/beeld": de engine leidt de aanspreekvorm nooit af uit de naam, het uiterlijk of een
  foto. `by_name` betekent: altijd de naam gebruiken, geen voornaamwoord (zo gelezen).
- Leeftijd in halve jaren is "niet noodzakelijk"; een opmerking als "bijna 4" mag de ouder geven. Hoe dat wordt
  vastgelegd staat niet in Notion; `child_age_note` is een voorstel (GAP-11).

**Vraaggroep 3 — Babyfase en of het kind het weet (R; vervolgvraag C,R)**

Notion: "Is de baby op komst of al geboren? (R). Op komst: weet [naam] het al? ja/nee/niet duidelijk (C,R)."
[04·V1.1·Q3]

| Sleutel (voorstel) | Type | Toegestane waarden | Verplicht | Voorwaarde | Soort feit |
|---|---|---|---|---|---|
| `baby_phase` | enkelvoudige keuze | op komst → `expected`; al geboren → `born` | ja | geen | `parent_stated_fact` |
| `child_informed` | enkelvoudige keuze | ja → `yes`; nee → `no`; niet duidelijk → `unclear` | ja, als de vraag gesteld wordt | `baby_phase = expected` | `parent_stated_fact` (ouderrapportage) |

- `unclear` is een geldig antwoord en betekent niet "nee": "Onbekend is niet nee." [06·Noah — Feedback en
  research]. Het zet wel de onthullingspoort open (IV-10).
- Bij `baby_phase = born` is `child_informed` `not_applicable`. Vraaggroep 8 behandelt "baby al geboren" gelijk
  aan "kind op de hoogte".
- Historische toelichting: "Niet doen alsof aankondiging plaatsvond." [04·V1·Q03]. De derde optie uit V1
  ("anders/overleg") staat niet in V1.1 (GAP-08).

**Vraaggroep 4 — Broertje of zusje (R)**

Notion: "Krijgt of heeft [naam] een broertje of zusje? broertje/zusje/onbekend/neutraal (R); meerling of andere
situatie → handmatige scopebeoordeling." [04·V1.1·Q4]

| Sleutel (voorstel) | Type | Toegestane waarden | Verplicht | Voorwaarde | Soort feit |
|---|---|---|---|---|---|
| `sibling_kind` | enkelvoudige keuze | broertje → `brother`; zusje → `sister`; onbekend → `unknown`; neutraal → `neutral`; meerling of andere situatie → `multiple_or_other` | ja | geen | `parent_stated_fact` |

- `unknown` is hier een geldig antwoord: "R (onbekend geldig)" [04·V1·Q04]. Het boek gebruikt dan neutrale
  woorden: "baby/kleintje neutraal" [04·Test 05, mini brief]; "neutrale aanduiding baby" [06·Story Brief —
  Lucas V0.1]; "Neutrale verhaalmogelijkheid bij onbekend antwoord" [04·Huidig beslisregister].
- "Geen geslacht afleiden uit naam." [04·V1·Q04]; "Geen verzonnen geslacht" [04·Test 05, mini brief].
- `multiple_or_other` ⇒ "handmatige scopebeoordeling" (IV-06): geen automatische productie.
- Het verschil tussen "onbekend" en "neutraal" legt Notion niet uit (GAP-03).

**Vraaggroep 5 — Gebruiksmoment (R; "weet nog niet" is geldig)**

Notion: "Wanneer willen jullie het boek gebruiken? (R, weet nog niet geldig)" [04·V1.1·Q5]

| Sleutel (voorstel) | Type | Toegestane waarden | Verplicht | Voorwaarde | Soort feit |
|---|---|---|---|---|---|
| `usage_moment` | enkelvoudige keuze (zo gelezen; Notion zegt niet of meer keuzes mogen) | **Als de baby op komst is:** om het nieuws te vertellen → `tell_news`; nadat nieuws verteld is, ter voorbereiding → `after_news_preparation`; rond de geboorte → `around_birth`; hele overgang → `whole_transition`; weet nog niet → `not_decided`. **Als de baby geboren is:** wennen aan dagelijks leven → `daily_life`; terugblikken op kennismaking → `look_back_meeting`; persoonlijk verhaal zonder specifieke periode → `no_specific_period`; weet nog niet → `not_decided` | ja | de keuzelijst hangt af van `baby_phase` | `wish_or_goal`: een keuze van de ouder, die ook geldt als toestemming om het nieuws wel of niet te onthullen |

- Letterlijke regels: "Bij nee/onduidelijk geïnformeerd en onduidelijk gebruiksmoment: expliciet bevestigen
  voordat boek nieuws onthult; geen onverwachte onthulling. Gebruiksmoment ≠ huidige fase. Indien een gekozen
  periode toekomst bevat, toekomstige scènes als fictief of verwacht scenario, niet als feiten."
- `not_decided` is een geldig antwoord. Het betekent: de ouders hebben nog niet gekozen. De engine kiest dan
  nooit zelf een route die het nieuws onthult (IV-10 en de tabel in 3.3).
- Deze vraag is toegevoegd na test 01 (bevinding F01). Geen van de vijf testprofielen uit pagina 04 heeft er
  een antwoord op.

#### Scherm 2 — Gezin

**Vraaggroep 6 — Wie mogen in het boek voorkomen (R voor relevante relaties)**

Notion: "Wie mogen in het boek voorkomen? (R voor relevante relaties; geen preset mama/papa). Herhaalbare
personagekaarten met rol en hoe kind hen noemt, optionele naam; huisdier optioneel, geen volledige naam. Geen
familieleden automatisch toevoegen. Geen zwangerschapdrager of biologische relatie afleiden." [04·V1.1·Q6]

| Sleutel (voorstel) | Type | Toegestane waarden | Verplicht | Voorwaarde | Soort feit |
|---|---|---|---|---|---|
| `family_members[]` | herhaalbare kaart (lijst) | nul of meer kaarten; er is geen voorkeuze "mama en papa" | ja, "voor relevante relaties" (minimum: niet in Notion, zie GAP-07) | geen | `parent_stated_fact` |
| `family_members[].kind` (voorstel) | enkelvoudige keuze | `person`, `pet` | ja, per kaart | — | — |
| `family_members[].role` | korte tekst | vrij in te vullen. V1.1 geeft geen vaste lijst; V1 noemde als voorbeelden "mama, papa, verzorger, opa, oma, ander kind, huisdier" [04·V1·Q05] | ja, per kaart | — | `parent_stated_fact` |
| `family_members[].called_by_child` | korte tekst | hoe het kind deze persoon noemt, bijvoorbeeld "mama" of "mami" | ja, per persoonskaart (zo gelezen: de kaart bestaat uit "rol en hoe kind hen noemt"); niet verplicht bij een huisdierkaart (voorstel) | — | `parent_stated_fact` |
| `family_members[].name` | korte tekst | optionele naam; "geen volledige naam" | nee | — | `parent_stated_fact` |

- Huisdier: Notion zegt alleen "huisdier optioneel, geen volledige naam". Voorstel (zo gelezen): een
  huisdierkaart (`kind = pet`) heeft als `role` het soort dier in de woorden van de ouder (bijvoorbeeld "hond")
  en een optionele `name` (bijvoorbeeld "Bo"). Die naam is ook hoe het dier in het boek heet;
  `called_by_child` hoeft bij een huisdier niet. Een huisdierkaart telt niet mee voor het minimum van één
  persoonskaart (IV-08).
- Meer personen mogen dezelfde rol hebben: "Q6 herhaalbare mama/mami-rollen" [04·Regressie, Lucas].
- De engine voegt nooit zelf iemand toe ("Geen familieleden automatisch toevoegen."). De prompttemplate van de
  Master verbiedt hetzelfde: niet "add unconfirmed family members" [M§F, template].
- De engine leidt niet af wie zwanger is of wie biologisch verwant is. "Geen onnodige vragen over wie zwanger
  is tenzij gekozen scène dit essentieel maakt." [04·Regressie, Lucas].
- Iemand die alleen elders genoemd wordt (bijvoorbeeld "Oma misschien" als mogelijke opvang bij vraaggroep 7)
  is daarmee nog geen personage dat in het boek mag voorkomen (zo gelezen; zie het profiel Lucas).
- De baby zelf krijgt in V1.1 geen eigen kaart; die volgt uit vraaggroep 3 en 4. Naam en leeftijd van de baby
  worden nergens gevraagd (GAP-10).

**Vraaggroep 7 — Opvang rond de geboorte en eerste ontmoeting (C,O)**

Notion: "Alleen als gekozen verhaalperiode geboorte/kennismaking bevat: wie is bij [naam] tijdens de geboorte
of tijdelijke afwezigheid van een verzorger? En waar ontmoet [naam] de baby waarschijnlijk? (C,O). Selecteer
concreet uit personages / anders / onbekend; bij geboren alleen vragen naar werkelijk gebeurde kennismaking
indien gewenst. Geen exacte medische details. Onzekere plannen behouden als onzeker en zo nodig weglaten."
[04·V1.1·Q7]

| Sleutel (voorstel) | Type | Toegestane waarden | Verplicht | Voorwaarde | Soort feit |
|---|---|---|---|---|---|
| `birth_care_persons` | keuze uit de personagekaarten (meer dan één mag, zo gelezen), of "anders", of "onbekend" | verwijzing(en) naar `family_members[]`; `other` + tekst; `unknown` | nee | het gekozen gebruiksmoment bevat geboorte of kennismaking (welke waarden dat zijn: niet in Notion, zie GAP-05) én `baby_phase = expected` (zo gelezen, zie onder) | `expected_plan` |
| `first_meeting_place` | korte tekst, of "onbekend" | vrij in te vullen (bijvoorbeeld "thuis"); `unknown` | nee | het gekozen gebruiksmoment bevat geboorte of kennismaking (GAP-05) | `expected_plan`; bij `baby_phase = born`: `parent_stated_fact` (werkelijk gebeurd) |
| `plan_certainty` (voorstel), bij elk van beide antwoorden | enkelvoudige keuze | `expected` (verwacht plan), `uncertain` ("misschien", "en/of"), `happened` (alleen bij `born`) | — | — | — |

- Een plan blijft een plan: "Verwachte gebeurtenis … Onzeker label; niet als vaststaand feit, weglaten of
  mogelijkheid" [04·Inputbeleid]. Voorbeelden van foute afleidingen: "Oma misschien ≠ bij oma logeren" [06·Lucas,
  kritiek]; "opa en/of oma ≠ beide"; "ziekenhuis niet opgegeven" [06·Levi, kritiek].
- "Geen exacte medische details." Historisch: "geen aanname ziekenhuis of thuiskomst op bepaalde dag"
  [04·V1·Condities, Q14a].
- Als de baby al geboren is: "bij geboren alleen vragen naar werkelijk gebeurde kennismaking indien gewenst".
  Zo gelezen: de opvangvraag wordt dan niet gesteld (`birth_care_persons` is `not_applicable`). Alleen de
  kennismaking die werkelijk plaatsvond wordt gevraagd, en alleen als de ouder die wil invullen;
  `plan_certainty` is dan `happened`. De regressiecheck zegt hetzelfde: "Sophie: Q7 alleen terugblik indien
  relevant" [04·Regressie, Sophie].
- `unknown`: de ouders weten het nog niet. Het wordt niet ingevuld; de scène wordt weggelaten of blijft open.
- Is de voorwaarde niet vervuld, dan is het antwoord `not_applicable`.

#### Scherm 3 — Beleving en doel

**Vraaggroep 8 — Hoe het kind het nu lijkt te beleven (C,O)**

Notion: "Alleen indien kind op de hoogte is of baby al geboren: hoe lijkt [naam] het op dit moment te beleven?
blij, nieuwsgierig, onzeker/bang, boos/gefrustreerd, verdrietig, wisselend, geen duidelijke reactie, anders,
onbekend (C,O, meerdere gevoelens mogen samengaan). Optioneel 'Wat zegt of doet [naam] waardoor je dat merkt?'
Bewaar observatie/quote apart van interpretatie. Bij niet geïnformeerd of onduidelijk: geen aannames over
huidige reactie; vraag zo nodig alleen verwachtingen van ouders en markeer voorspelling." [04·V1.1·Q8]

| Sleutel (voorstel) | Type | Toegestane waarden | Verplicht | Voorwaarde | Soort feit |
|---|---|---|---|---|---|
| `child_feelings[]` | meervoudige keuze | blij → `happy`; nieuwsgierig → `curious`; onzeker/bang → `insecure_or_afraid`; boos/gefrustreerd → `angry_or_frustrated`; verdrietig → `sad`; wisselend → `changeable`; geen duidelijke reactie → `no_clear_reaction`; anders → `other` (+ tekst); onbekend → `unknown` | nee | `baby_phase = born` of `child_informed = yes` | `parent_interpretation` |
| `feelings_observation` | vrije tekst | wat het kind zegt of doet; letterlijk bewaren | nee | idem | `parent_observation` |
| `parent_expected_reaction` (voorstel voor "vraag zo nodig alleen verwachtingen van ouders") | vrije tekst | — | nee | `child_informed` is `no` of `unclear` | `parent_expectation` |

- "Bewaar observatie/quote apart van interpretatie": twee aparte velden met een eigen soort.
- `unknown` = de ouder weet het niet. `no_clear_reaction` = de ouder ziet geen duidelijke reactie; dat is wél
  een antwoord. Leeg of `not_applicable` = er is niets bekend over gevoelens; de engine verzint er geen (PL-11).
- Bij een kind dat het nog niet weet: "geen aannames over huidige reactie".
- Meer gevoelens tegelijk mogen. Of "onbekend" en "geen duidelijke reactie" hier exclusief zijn, zegt Notion
  alleen bij vraaggroep 11 en 12 (GAP-17).
- "Ouder rapporteert over kind; veronderstel niet dat de rapportage de innerlijke beleving perfect weergeeft."
  [PI·Productkaders] — VASTGESTELD.

**Vraaggroep 9 — Wat het kind verwacht (C,O)**

Notion: "Alleen indien geïnformeerd en relevant: wat denkt [naam] dat er gaat gebeuren / wat dacht [naam]
vooraf? Eigen woorden indien bekend (C,O). Bij geboren alleen als terugblik nodig." [04·V1.1·Q9]

| Sleutel (voorstel) | Type | Toegestane waarden | Verplicht | Voorwaarde | Soort feit |
|---|---|---|---|---|---|
| `child_expectation` | vrije tekst | de eigen woorden van het kind, als de ouder die kent | nee | `child_informed = yes`; bij `born` alleen "als terugblik nodig" | ouderrapportage over wat het kind verwacht: `parent_observation` als het een uitspraak van het kind is, anders `parent_interpretation` (voorstel: standaard `parent_interpretation`) |

- De verwachting wordt niet namens het kind ingevuld ("niet invullen namens kind" [04·V1·Q07]) en niet
  opgerekt: "Samen spelen ≠ samen dansen of bewezen onrealistische verwachting" [06·Emma, kritiek].
- "Geen idee" van de ouder is `unknown`.
- Wanneer de vraag "relevant" is, of wanneer een "terugblik nodig" is, legt Notion niet vast. De engine neemt
  het antwoord aan als het er is (zo gelezen).

**Vraaggroep 10 — Wat het kind al weet over baby's (O)**

Notion: "Wat weet [naam] volgens jullie al over baby's? (O) concrete keuzes: baby slaapt/drinkt/huilt veel;
baby kan nog niet spelen zoals grotere kinderen; baby heeft hulp nodig; baby komt bij gezin (alleen als op de
hoogte); weinig/weet niet/anders. Geen kennis afleiden uit 'een beetje'; gegroepeerde opties betekenen geen
beheersing van elk deel. Bij onbekend gebruik gewone babyuitleg passend bij leeftijd, geen diagnose of
individueel kennistekort." [04·V1.1·Q10]

| Sleutel (voorstel) | Type | Toegestane waarden | Verplicht | Voorwaarde | Soort feit |
|---|---|---|---|---|---|
| `baby_knowledge[]` | meervoudige keuze | baby slaapt/drinkt/huilt veel → `sleeps_drinks_cries`; baby kan nog niet spelen zoals grotere kinderen → `cannot_play_yet`; baby heeft hulp nodig → `needs_help`; baby komt bij gezin → `joins_family`; weinig → `little`; weet niet → `unknown`; anders → `other` (+ tekst) | nee | de optie `joins_family` alleen als het kind op de hoogte is | `parent_interpretation` ("volgens jullie") |

- Een gekozen groepsoptie zegt niet dat het kind elk onderdeel begrijpt ("gegroepeerde opties betekenen geen
  beheersing van elk deel").
- `unknown` of leeg: "gebruik gewone babyuitleg passend bij leeftijd, geen diagnose of individueel
  kennistekort". Het is geen "begrijpt niets" [04·V1·Q08].
- Een vaag vrij antwoord uit een ouder profiel ("een beetje") blijft letterlijk bewaard en krijgt de markering
  `vague`; er wordt geen optie uit afgeleid.

**Vraaggroep 11 — Waar het kind tegenop ziet of wat het lastig vindt (C,O)**

Notion: "Waar ziet [naam] tegenop / wat vindt [naam] sinds geboorte lastig? (C,O) aandacht, routine, tijdelijke
afwezigheid, huilen, speelgoed/ruimte delen, anders, niets opgemerkt, onbekend; optioneel voorbeeld. Niet
geïnformeerd: 'Zijn er veranderingen waarvan jullie denken dat [naam] ze mogelijk lastig zal vinden?' Zelfde
opties, markeer als ouderverwachting. 'Geen' en 'onbekend' exclusief met inhoudelijke opties; emoties zelf niet
exclusief." [04·V1.1·Q11]

| Sleutel (voorstel) | Type | Toegestane waarden | Verplicht | Voorwaarde | Soort feit |
|---|---|---|---|---|---|
| `child_concerns[]` | meervoudige keuze | aandacht → `sharing_attention`; routine → `routine_change`; tijdelijke afwezigheid → `temporary_absence`; huilen → `baby_crying`; speelgoed/ruimte delen → `sharing_toys_or_space`; anders → `other` (+ tekst); niets opgemerkt → `nothing_noticed`; onbekend → `unknown` | nee | de vraagtekst hangt af van de situatie (zie onder) | zie `concerns_basis` |
| `concerns_basis` (voorstel; wordt afgeleid, de ouder vult dit niet in) | enkelvoudige keuze | `observed` als de baby geboren is of het kind op de hoogte is; `parent_expectation` als `child_informed` `no` of `unclear` is | — | — | `observed` → `parent_interpretation` (ouderinschatting); `parent_expectation` → `parent_expectation` |
| `concerns_example` | vrije tekst | optioneel voorbeeld | nee | — | `parent_observation` |

- Drie varianten van de vraag: baby op komst en kind op de hoogte ("Waar ziet [naam] tegenop"); baby geboren
  ("wat vindt [naam] sinds geboorte lastig"); kind niet op de hoogte ("Zijn er veranderingen waarvan jullie
  denken dat [naam] ze mogelijk lastig zal vinden?"). Bij `unclear` geldt de derde variant (zo gelezen, naar
  analogie van vraaggroep 8: "Bij niet geïnformeerd of onduidelijk").
- Exclusief: `nothing_noticed` en `unknown` mogen niet samen met een inhoudelijke optie (IV-12). Notion noemt
  de optie in de keuzelijst "niets opgemerkt" en in de regel "Geen"; zo gelezen is dat dezelfde optie.
- Een verwachting van de ouder is geen gevoel van het kind: "De wens tot geruststelling bewijst geen bestaande
  angst; ouderverwachtingen zijn scenario's, niet ervaren emoties." [04·Test 01, audit]. "Ouderinschattingen
  onderscheiden van observaties, voorspellingen en creatief verzonnen acties." [04·Test 01, F09].

**Vraaggroep 12 — Wat de ouder hoopt dat het boek doet (R, hooguit 2)**

Notion: "Wat hoop je dat [naam] aan het boek heeft? (R, max 2): nieuws ontdekken (indien passend), samen praten,
begrijpen wat verandert, weten wat baby kan, zich geliefd voelen, wennen aan dagelijks leven, plezier,
anders/geen voorkeur. Geen voorkeur exclusief. Ouderdoel is redactionele richting, geen therapeutische
uitkomst. Indien wens kind beschamen of verantwoordelijk maken: herformuleer naar respectvolle steun, leg zo
nodig aan ouder voor." [04·V1.1·Q12]

| Sleutel (voorstel) | Type | Toegestane waarden | Verplicht | Voorwaarde | Soort feit |
|---|---|---|---|---|---|
| `parent_goals[]` | meervoudige keuze, één of twee | nieuws ontdekken → `discover_news` ("indien passend"); samen praten → `talk_together`; begrijpen wat verandert → `understand_changes`; weten wat baby kan → `know_what_baby_can_do`; zich geliefd voelen → `feel_loved`; wennen aan dagelijks leven → `get_used_to_daily_life`; plezier → `enjoyment`; anders → `other` (+ tekst); geen voorkeur → `no_preference` | ja | geen | `wish_or_goal` |

- `no_preference` is geldig en exclusief ("Geen voorkeur exclusief").
- Een doel is een richting, geen feit over het kind: "Ouderdoel … Doelrichting, geen bewijs bestaande angst"
  [04·Inputbeleid]; "Ouderdoel niet gelijk aan kindbehoefte." [05§3].
- Een wens die het kind beschaamt of verantwoordelijk maakt, wordt niet letterlijk uitgevoerd (PL-04).
- Wanneer "nieuws ontdekken" passend is, legt Notion niet vast (GAP-09).

#### Scherm 4 — Leefwereld

**Vraaggroep 13 — Interesses (O)**

Notion: "Waar wordt [naam] blij van? (O, 1–3 interesses, eigen woorden of suggesties). Normaliseer bouwen + LEGO
als één specifieke interesse, behoud brontekst." [04·V1.1·Q13]

| Sleutel (voorstel) | Type | Toegestane waarden | Verplicht | Voorwaarde | Soort feit |
|---|---|---|---|---|---|
| `interests[]` | lijst van korte teksten | nul tot drie; eigen woorden of een suggestie (V1.1 geeft geen vaste suggestielijst) | nee | geen | `parent_stated_fact` (ouderrapportage) |
| `interests[].source_text` (voorstel) | tekst | de letterlijke invoer ("behoud brontekst") | — | — | — |
| `interests[].normalized` (voorstel) | tekst | samengevoegde, specifieke interesse, bijvoorbeeld bouwen en LEGO als één interesse | — | — | afgeleid; de brontekst blijft leidend |

- Leeg: er wordt geen interesse verzonnen. Een verzonnen voorwerp in het verhaal mag, maar niet als echt bezit
  of echte favoriet: "niet doen alsof een bepaalde auto zijn echte lievelingsauto is" [06·Noah — Feedback en
  research].
- Uit een interesse wordt geen eigenschap of gevoel afgeleid: "Nooit uit voetbal competitiviteit, uit tekenen
  introversie of uit een gemelde interesse een angst afleiden." [04·V0.2 — Onderbouwing en beperkingen;
  historisch, sluit aan op PL-01].
- "Niet elk detail verplicht verwerken." [M§B] — VASTGESTELD.

**Vraaggroep 14 — Bijzonder moment samen (O)**

Notion: "Welk moment samen is bijzonder voor [naam], en met wie? (O, kort voorbeeld). Indien vaag en niet
essentieel, niet doorvragen. Bij weinig input optioneel één gerichte uitnodiging: 'Is er één klein moment dat
echt bij jullie past?' Geen geforceerde extra's." [04·V1.1·Q14]

| Sleutel (voorstel) | Type | Toegestane waarden | Verplicht | Voorwaarde | Soort feit |
|---|---|---|---|---|---|
| `special_moment` | korte vrije tekst | — | nee | geen | `parent_stated_fact` (ouderrapportage over een ritueel) |
| `special_moment_with` | verwijzing(en) naar `family_members[]`, of "anders" (tekst), of onbekend | — | nee | `special_moment` is ingevuld | `parent_stated_fact` |

- "Met wie" blijft onbekend als het niet is opgegeven: "'s avonds samen Het Klokhuis ≠ iedere avond met papa"
  [06·Levi, kritiek]. Ook de frequentie wordt niet verzonnen.
- Staat er een verandering in het antwoord ("Dat lukt nu niet altijd."), dan is dat een concrete persoonlijke
  verandering (PL-06). Herstel wordt niet beloofd.
- De "gerichte uitnodiging" is een hulpmiddel in het formulier (UX), geen extra veld.

**Vraaggroep 15 — Optionele extra's (O)**

Notion: "Optionele uitklapper: favoriete knuffel/speelgoed (naam/beschrijving; foto alleen na privacycheck),
lievelingskleur, eten, huisdier (alleen indien nog niet genoemd). Geen verplichting elke extra te gebruiken;
markeer maximaal enkele must-have details. Geen favoriet invullen wanneer leeg. Geen claims over exacte
gelijkenis van voorwerp zonder beschrijving/referentie." [04·V1.1·Q15]

| Sleutel (voorstel) | Type | Toegestane waarden | Verplicht | Voorwaarde | Soort feit |
|---|---|---|---|---|---|
| `favourite_toy.name` | korte tekst | — | nee | geen | `parent_stated_fact` |
| `favourite_toy.description` | korte tekst | — | nee | geen | `visual_characteristic` (van een voorwerp) |
| `favourite_color` | korte tekst | — | nee | geen | `parent_stated_fact` |
| `favourite_food` | korte tekst | — | nee | geen | `parent_stated_fact` |
| `pet` | personagekaart met `kind = pet` | "alleen indien nog niet genoemd" bij vraaggroep 6 | nee | huisdier staat nog niet bij vraaggroep 6 | `parent_stated_fact` |
| `must_have_details[]` | verwijzingen naar ingevulde details | "maximaal enkele" (het aantal: niet in Notion, zie GAP-12) | nee | — | `wish_or_goal` |

- Leeg blijft leeg: "Geen favoriet invullen wanneer leeg."
- Een voorkeur is geen feit over het huis: "roze = kleurvoorkeur, niet echte kamer" [06·Emma, kritiek].
- Zonder beschrijving geen gelijkenis: "Beer heeft onbekend uiterlijk; bruine illustratieve beer alleen als
  creatieve keuze, geen gelijkenisclaim" [06·Lucas, kritiek].
- Een foto van het voorwerp valt buiten deze fase (GAP-15).

#### Scherm 5 — Illustraties en bevestiging

**Vraaggroep 16 — Uiterlijk (Notion geeft in V1.1 geen code R, O of C)**

Notion: "Hoofdpersoon: afzonderlijke haarkleur, kapsel, huidtint, oogkleur, optionele kenmerken; of optionele
referentiefoto na privacy/providercheck. Per relevant afgebeeld personage herhaalbare compacte kaart, foto
optioneel. Onbekend/zelf laten ontwerpen expliciet mogelijk; illustratieve preview bevestigen, geen belofte
werkelijke gelijkenis bij ontbrekende informatie. Plaats kenmerken vanuit kindperspectief als onderscheid
relevant is. Geen ras/etniciteit of gender afleiden. Niet alle familieleden hoeven afgebeeld, afhankelijk van
oudervoorkeur en plot." [04·V1.1·Q16]

| Sleutel (voorstel) | Type | Toegestane waarden | Verplicht | Voorwaarde | Soort feit |
|---|---|---|---|---|---|
| `appearance.hair_color` | korte tekst, of `unknown`, of `design_freely` | Notion geeft geen waardenlijst | zie GAP-06 | geen | `visual_characteristic` |
| `appearance.hair_style` | idem | idem | idem | geen | `visual_characteristic` |
| `appearance.skin_tone` | idem | idem | idem | geen | `visual_characteristic` |
| `appearance.eye_color` | idem | idem | idem | geen | `visual_characteristic` |
| `appearance.distinguishing_features` | vrije tekst | optionele kenmerken, bijvoorbeeld een bril of een moedervlek | nee | geen | `visual_characteristic` |
| `family_members[].appearance.*` | dezelfde vijf velden | per personage dat wordt afgebeeld | nee | het personage wordt afgebeeld | `visual_characteristic` |
| `illustrative_design_consent` (voorstel), per personage | ja / nee / niet gevraagd | de ouder accepteert een illustratieve invulling van wat ontbreekt | nodig waar kenmerken ontbreken (IV-13) | — | toestemming |
| `reference_photo` | — | "optionele referentiefoto na privacy/providercheck" | valt buiten deze fase (GAP-15) | — | — |

- Haarkleur en kapsel zijn twee velden. Aanleiding: in test 01 stond in één veld "Kort krullend." en ontbrak
  de kleur (bevinding F03).
- `unknown` (de ouder weet of zegt het niet) en `design_freely` (de ouder laat het aan ons) zijn allebei
  toegestaan. In beide gevallen geldt: "illustratieve preview bevestigen, geen belofte werkelijke gelijkenis
  bij ontbrekende informatie."
- "Plaats kenmerken vanuit kindperspectief": links en rechts worden bekeken vanuit het kind. Voorbeeld:
  "moedervlek links boven lip (zijde indien nodig bevestigen)" [06·Story Brief — Levi V0.1].
- "Geen ras/etniciteit of gender afleiden." — ook niet uit een foto [04·V1·Q13].
- Niet elk gezinslid hoeft te worden afgebeeld. Wie dat bepaalt en wanneer, staat niet in Notion; voor de
  controle bij de intake (IV-13) telt daarom elke personagekaart als mogelijk afgebeeld (voorstel, GAP-33).
- Historische code: "R voor gepersonaliseerd uiterlijk, foto O" [04·V1·Q13].

**Vraaggroep 17 — Zeker meenemen en juist niet noemen (O)**

Notion: "Optioneel: 'Is er iets dat we zeker moeten meenemen?' en 'Is er iets dat we juist niet moeten noemen?'
Laat interpretatie van ambigue of tegenstrijdige wensen in samenvatting bevestigen. Vermijd extra verplichte
toonvraag; optionele stijlvoorkeur pas als redactioneel onderscheid leverbaar. Geen gevoelige gegevens in vrije
tekst vragen; menselijke review bij onveilige/gevoelige input." [04·V1.1·Q17]

| Sleutel (voorstel) | Type | Toegestane waarden | Verplicht | Voorwaarde | Soort feit |
|---|---|---|---|---|---|
| `must_include` | vrije tekst | — | nee | geen | `wish_or_goal` |
| `must_avoid` | vrije tekst | — | nee | geen | `explicit_exclusion` |
| `wish_interpretations[]` (voorstel) | per wens: `source_text`, `interpretation`, `confirmed` | de uitleg wordt opgesteld door de engine of een mens en door de ouder bevestigd in de samenvatting | nodig bij een ambigue of tegenstrijdige wens (IV-11) | — | — |

- Leeg betekent: geen wens opgegeven. Het betekent niet dat er niets vermeden hoeft te worden.
- Een bevestigde uitsluiting is een harde grens: "expliciete oudergrenzen respecteren" [07·Drie niveaus van
  sturing]; "geen strijd met expliciete grenzen" [07·Voorlopige rubric].
- Vrije tekst weegt niet vanzelf het zwaarst: "vrije tekst is niet automatisch het belangrijkste of
  betrouwbaarste gegeven" [06·Sophie — volledige eerste analyse, AI-feedback] (PL-03).
- Er is geen aparte vraag naar toon of stijl. Een stijlwens komt binnen via de vrije tekst (voorbeeld: "Graag
  een grappig verhaal." [07·Schrijfexperiment 03, Ruwe ouderinput]).
- Gevoelige of onveilige invoer gaat naar een mens (IV-14). Historisch: "Geen medische diagnoses, adres,
  geboortedatum of andere overbodige persoonlijke info vragen … Geen ongepaste input reproduceren."
  [04·V1·Condities, Q16].

**Vraaggroep 18 — Samenvatting en bevestiging ("Bevestig vóór productie")**

Notion: "Live volledige samenvatting: relevante antwoorden, verwachte plannen als onzeker, onbekenden,
ouderdoel, must/avoid, visuele keuzes en keuze gebruiksmoment; bewerken per blok zonder antwoorden kwijt te
raken. Bevestig vóór productie. 100% pas na afronden. Eén gerichte verduidelijking waar nodig, anders neutraal
alternatief of overslaan; geen technische flow gebouwd. Aantal vraaggroepen is niet aantal velden of klikken.
3–5 min blijft ontwerpdoel, niet gemeten." [04·V1.1·Q18]

| Sleutel (voorstel) | Type | Toegestane waarden | Verplicht | Voorwaarde | Soort feit |
|---|---|---|---|---|---|
| `summary_confirmed` | ja / nee | — | ja, vóór productie | geen | bevestiging (geen persoonlijk feit) |
| `summary_confirmed_at` (voorstel) | tijdstip | — | bij bevestiging | — | — |
| `summary_content_hash` (voorstel) | hash van de getoonde samenvatting | — | bij bevestiging | — | — |

- De samenvatting toont volgens Notion: de relevante antwoorden, verwachte plannen als onzeker, wat onbekend
  is, het ouderdoel, "must/avoid" met hun uitleg, de visuele keuzes en het gekozen gebruiksmoment.
- Een bevestiging dekt alleen wat getoond is. Bij Levi: "'samenvatting bevestigd' was geen bevestiging van die
  interpretatie want deze stond niet in samenvatting" [06·Levi, kritiek]. Daarom het voorstel om vast te
  leggen wát er bevestigd is (`summary_content_hash`).
- Waar iets wezenlijks openstaat: "Eén gerichte verduidelijking waar nodig, anders neutraal alternatief of
  overslaan". Hoe die vraag technisch loopt, staat niet in Notion ("geen technische flow gebouwd"; GAP-14).
- "bewerken per blok", "100% pas na afronden" en "3–5 min" horen bij het formulier, niet bij het datacontract.

### 2.5 Wat bij de CRO/UX-laag hoort en níét in het datacontract zit

De CRO/UX-laag van 14-12-2026 is "een aanvulling op V1.1, geen nieuwe vragenlijst of projectfase" [04·CRO]. Ze
verandert geen vraag en geen antwoord. Buiten het datacontract vallen:

| Onderdeel van de latere CRO/UX-laag | Bron |
|---|---|
| Introtekst vóór de start, verwachte invultijd ("3–5 min ontwerpdoel, pas als claim publiceren na meting"), uitleg over het gebruik van gegevens en de prijs vooraf | [04·CRO] |
| Vijf schermen, mobiel eerst, grote keuzevlakken, terug zonder dataverlies | [04·CRO] |
| Voortgangsbalk ("stap 3 van 5, 40% afgerond bij start stap 3; 100% pas na bevestiging") | [04·CRO] |
| De meegroeiende boekkaart en de korte teksten tussendoor ("microcopy") | [04·CRO] |
| Metingen: start, voltooiing per stap, invultijd, uitval, conversie; A/B-vergelijkingen | [04·CRO] |
| De "optionele uitklapper" en de "gerichte uitnodiging" als schermgedrag | [04·V1.1·Q14, Q15] |
| "bewerken per blok", "100% pas na afronden", het ontwerpdoel van 3–5 minuten | [04·V1.1·Q18] |

Vier zinnen uit dezelfde laag raken de engine wél. Ze staan alle vier onder "Voorgesteld ontwerp:" en zijn dus
voorstellen, geen besluiten (HYPOTHESE). Bij elke zin staat waarom de engine zich er toch aan houdt:

1. "vragenlijstconfiguratie en antwoordvalidatie in core, UX en progress in klantinterface, antwoorddata naar
   bestaande Story Bible; interne Lab gebruikt dezelfde gegevensstructuur." [04·CRO, implementatie]. Dit valt
   samen met de harde regel van deze repository (elke interface gebruikt dezelfde backend) en met "Bouw geen
   parallelle applicatie." [Opdracht §2].
2. "analytics uitsluitend stap-ID, tijd, status/versie en uitval; geen namen, foto's, vrije tekst, emotionele
   antwoorden of gezinsgegevens naar marketingpixels/analytics" [04·CRO, privacy]. Dit staat alleen hier.
   Voorstel: als grens aanhouden. In deze fase bestaat er geen analytics.
3. "Optionele foto pas na privacy- en providercheck." en "geen onbeperkte profielopslag" [04·CRO, privacy]. De
   foto staat ook in de vragenlijst zelf: "foto alleen na privacycheck" [04·V1.1·Q15] en "optionele
   referentiefoto na privacy/providercheck" [04·V1.1·Q16]. Een grens aan de opslag staat verder alleen in
   oudere, historische tekst (GAP-28).
4. "Geen fictieve familieleden/gevoelens afleiden" — ook niet voor een voorbeeldweergave [04·CRO, visuele
   beloning]. Dit valt samen met "Geen familieleden automatisch toevoegen." [04·V1.1·Q6] en met PL-11.

### 2.6 Dekking van de onderwerpen uit de opdracht

De opdracht noemt elf onderwerpen [Opdracht §6]. Zo dekt V1.1 ze:

| Onderwerp uit de opdracht | Vraaggroepen | Opmerking |
|---|---|---|
| Gezinssamenstelling en gezinsrollen | 6 (en 7) | Herhaalbare kaarten; geen voorkeuze. |
| Leeftijd en naam | 1, 2 | Pilot 2–5 jaar. |
| Babyfase en bekendheid met de gebeurtenis | 3, 5 | Vraaggroep 5 bepaalt of het boek het nieuws mag onthullen. |
| Broertje, zusje of onbekend geslacht | 4 | Ook "neutraal". |
| Ouderobservaties en interpretaties | 8, 9, 10, 11 | Observatie en interpretatie staan in aparte velden. |
| Gevoelens, verwachtingen en begrip | 8, 9, 10 | Alle drie optioneel. |
| Interesses, dagelijkse routines en persoonlijke eigenschappen | 13, 14, 15 | **V1.1 heeft geen vraag naar persoonlijke eigenschappen of karakter** (zie 2.7). |
| Ouderdoelen | 12 | Verplicht; "geen voorkeur" is geldig. |
| Expliciete voorkeuren en uitsluitingen | 17 (en de must-have-markering in 15) | Uitleg van een ambigue wens moet bevestigd worden. |
| Visuele kenmerken | 16 | Per afgebeeld personage. |
| Onbekende en ontbrekende gegevens | alle | Zie 2.2 en hoofdstuk 3. |

### 2.7 Wat de vragenlijst uitdrukkelijk níét vraagt

| Niet gevraagd | Bron |
|---|---|
| Karakter of persoonlijke eigenschappen van het kind. Ze worden ook niet afgeleid. | In het beslisregister staat bij "Persoonlijkheid" de status "Herzien", met de toelichting "Geen automatische koppeling met verteltoon." [04·Huidig beslisregister]; "Niet afleiden uit persoonlijkheid. Geen aparte persoonlijkheidstest." [04·V1·Condities, Q17] |
| Het geslacht van het kind. Er is alleen een aanspreekvorm. | [04·V1.1·Q2] |
| Wie zwanger is, en biologische verwantschap | [04·V1.1·Q6; 04·Regressie] |
| Volledige namen, adres, geboortedatum, medische gegevens | [04·V1.1·Q6; 04·V1·Condities, Q16] |
| Naam en leeftijd van de baby | niet in Notion; "leeftijd baby onbekend" [06·Story Brief — Sophie V0.1] |
| Verhaalstijl of toon als aparte vraag | "optionele stijlvoorkeur pas als redactioneel onderscheid leverbaar" [04·V1.1·Q17] |
| Een foto (alleen als latere, optionele route) | [04·V1.1·Q16; 04·CRO] |
| Taal. Het formulier is Nederlands. | [04·V1.1, kop]; "Taal instellen bij marktkeuze (NL default, expliciet bij meertaligheid)." [04·V1·Condities] |

## 3. Validatieregels

### 3.1 De beslisregel van Notion

Notion geeft één beslisregel voor alles wat ontbreekt of vaag is [04·Inputbeleid, Beslisregel]:

> "(1) ontbreekt een feit dat plot, gezinsrol, onthulling, veiligheid of beloofde gelijkenis wezenlijk raakt? Zo
> ja, één gerichte vraag/keuze of neutrale route. (2) Alleen decoratie? Weglaten of transparant fictief
> illustreren. (3) Tegenstrijdig? Niet stilzwijgend één antwoord kiezen; bevestig waar relevant. (4) Onveilige
> of onduidelijke ouderwens? Redactionele herformulering en zo nodig menselijke beoordeling."

Daarbij horen vier poorten die uitdrukkelijk moeten blijven: "Bestaande V1.1-gates (onthulling, rollen,
toestemming visuele weergave, ambigue must/avoid) expliciet behouden" [06·V0.2]. En de werkverdeling: "Harde
feiten/velden waar mogelijk deterministisch valideren; interpretaties vereisen redactionele beoordeling."
[06·V0.2, groep 1].

De opdracht van de eigenaar legt de grens op dezelfde plek: "Alleen wezenlijke onduidelijkheden mogen productie
blokkeren. Gebruik waar verantwoord neutrale creatieve oplossingen." [Opdracht §6] — VASTGESTELD. De regels
in 3.2 stoppen de productie daarom alleen bij iets wezenlijks: een verplicht kerngegeven, de onthulling, een
tegenstrijdigheid of wens die de plot raakt, veiligheid, beloofde gelijkenis, de bevestiging en het juiste
profiel. Al het andere krijgt een neutrale route of wordt weggelaten (3.4 en 3.5).

De gevolgen krijgen in dit document vier namen (voorstel):

| Gevolg (voorstel) | Betekenis |
|---|---|
| **STOP-VRAAG** | De productie start niet of gaat niet verder. Er gaat precies één gerichte vraag naar de ouder. |
| **STOP-MENS** | De productie start niet. Een mens moet eerst beoordelen (reikwijdte of veiligheid). |
| **MARKEER** | De productie gaat door. Het punt staat in de Story Brief als onzekerheid en wordt nooit als feit gebruikt. |
| **WEGLATEN** | Het gegeven wordt niet gebruikt, of het wordt zichtbaar als verzinsel getekend. |

Twee regels in 3.2 hebben een eigen gevolg. **Geen productie** (IV-15): zonder geldige bevestiging start er
niets; de ouder kan dit zelf oplossen door te bevestigen. **Weigeren** (IV-16): de invoer wordt niet aangenomen
en de reden wordt vastgelegd; dit is een fout in de aanlevering, geen vraag aan de ouder.

Aansluiting op de orchestrator (voorstel; het ontwerp van de orchestrator beslist). De opdracht noemt onder meer
de statussen `NEEDS_INPUT` en `BLOCKED` [Opdracht §5], maar zegt niet welke bij welk geval hoort. Voorstel:
STOP-VRAAG en een ontbrekende bevestiging (IV-15) geven `NEEDS_INPUT`; STOP-MENS en geweigerde invoer (IV-16)
geven `BLOCKED`. MARKEER en WEGLATEN veranderen de status niet.

### 3.2 Essentiële gegevens: ontbreekt het of klopt het niet, dan stoppen en vragen

De regelnummers `IV-…` zijn een voorstel. De inhoud en de bron komen uit Notion, tenzij er "voorstel" bij staat.

| Regel | Gegeven | Wanneer | Gevolg | Bron |
|---|---|---|---|---|
| IV-01 | `child_name` | leeg | STOP-VRAAG | [04·V1.1·Q1]; kerndata: "naam, gezinsrollen, babyfase, expliciete grenzen; streven naar geen fouten" [06·Aanvulling] |
| IV-02 | `child_age` | leeg, of `other` (buiten 2–5 jaar) | leeg ⇒ STOP-VRAAG; `other` ⇒ STOP-MENS ("anders → buiten pilot") | [04·V1.1·Q2; kop] |
| IV-03 | `child_address_form` | leeg, of `other` zonder tekst | STOP-VRAAG; nooit afleiden | [04·V1.1·Q2] |
| IV-04 | `baby_phase` | leeg | STOP-VRAAG | [04·V1.1·Q3]; harde fout bij "wrong identity/role/baby phase" [M§H] |
| IV-05 | `child_informed` | leeg terwijl de baby op komst is (`unclear` is wél een antwoord) | STOP-VRAAG | [04·V1.1·Q3] |
| IV-06 | `sibling_kind` | leeg, of `multiple_or_other` | leeg ⇒ STOP-VRAAG; `multiple_or_other` ⇒ STOP-MENS ("handmatige scopebeoordeling") | [04·V1.1·Q4] |
| IV-07 | `usage_moment` | leeg (`not_decided` is wél een antwoord; zie IV-10) | STOP-VRAAG | [04·V1.1·Q5] |
| IV-08 | `family_members[]` | geen enkele persoonskaart; een persoonskaart zonder rol of zonder aanspreeknaam; een huisdierkaart zonder rol | STOP-VRAAG | [04·V1.1·Q6]; het minimum van één persoonskaart is een voorstel (GAP-07), de huisdierkaart ook (vraaggroep 6) |
| IV-09 | `parent_goals[]` | leeg, meer dan twee, of `no_preference` samen met een ander doel | STOP-VRAAG | [04·V1.1·Q12] |
| IV-10 | Onthullingspoort | het kind weet het niet of dat is onduidelijk, én het gebruiksmoment is niet gekozen (letterlijk Notion). Voorstel: ook als het gebruiksmoment `whole_transition` is (zie 3.3) | STOP-VRAAG | [04·V1.1·Q5]; [04·Test 03, audit]; [06·Noah — Story Brief V0.1]; [06·Story Brief — Levi V0.1]; [07·Drie niveaus van sturing]; [05§3] |
| IV-11 | `must_include`, `must_avoid` | de wens is ambigu of tegenstrijdig en de uitleg ervan is niet door de ouder bevestigd | STOP-VRAAG: leg de uitleg voor | [04·V1.1·Q17]; "Bevestig ambigue ouderwens expliciet." [06·Story Brief — Levi V0.1]; poort "ambigue must/avoid" [06·V0.2] |
| IV-12 | Exclusieve opties | `nothing_noticed` of `unknown` samen met een inhoudelijke zorg (vraaggroep 11); `no_preference` samen met een doel (vraaggroep 12) | Markeer `conflict`; kies nooit zelf één antwoord. Notion vraagt een bevestiging "als dit de plot wijzigt". Voorstel voor de engine: STOP-VRAAG met één bevestiging; zie 3.5 en GAP-23 | [04·V1.1·Q11, Q12]; [04·Inputbeleid, Tegenstrijdig]; [04·Test 04, audit]; "relevante conflicten, gebruiksmoment en ambigue wensen expliciet bevestigen" [06·V0.2, groep 1] |
| IV-13 | Uiterlijk | bij een personage dat wordt afgebeeld ontbreken kenmerken, en de ouder heeft geen illustratieve invulling geaccepteerd. Wie als "afgebeeld" telt, staat niet in Notion; voorstel in GAP-33: de hoofdpersoon en elke personagekaart (vraaggroep 6, en het huisdier uit vraaggroep 15) | STOP-VRAAG: één keuze (aanvullen of laten ontwerpen) | [04·V1.1·Q16]; [04·Inputbeleid, Visueel ontbrekend]; poort "toestemming visuele weergave" [06·V0.2]; "Bevestig illustratieve keuzes bij ontbrekende referenties vóór productie, geen gelijkenisclaim." [06·Story Brief — Sophie V0.1] |
| IV-14 | Vrije tekst | onveilige of gevoelige invoer | STOP-MENS | "menselijke review bij onveilige/gevoelige input" [04·V1.1·Q17]; beslisregel (4) |
| IV-15 | `summary_confirmed` | niet bevestigd; of (voorstel, GAP-19) de bevestiging hoort niet bij de huidige intakeversie en bij wat de samenvatting toonde | geen productie | "Bevestig vóór productie." [04·V1.1·Q18]; de opdracht spreekt van "een bevestigde vragenlijstinzending" [Opdracht §1]; een bevestiging dekt alleen wat getoond is [06·Levi, kritiek] |
| IV-16 | Profiel en versie | invoer van een ander profiel, of van een niet-actuele intakeversie (PL-14) | weigeren | [06·Ontwerpgat]; "Start altijd met juiste project-ID, intakeversie, Story Brief …" [M§A] |
| IV-17 | Kerngegevens spreken elkaar tegen | bijvoorbeeld `sibling_kind = brother` en een kaart "zusje" voor dezelfde baby | STOP-VRAAG | beslisregel (3): "Niet stilzwijgend één antwoord kiezen"; de concrete kruiscontroles zijn een voorstel (GAP-30) |

Wie beslist: IV-01 t/m IV-10, IV-12, IV-13 en IV-15 t/m IV-17 zijn met gewone code te controleren. Of een wens
ambigu is (IV-11) en of een tekst onveilig of gevoelig is (IV-14; Notion: "onveilige/gevoelige input"), vraagt
een oordeel van een model of een mens (zie GAP-16).

Het projectrapport vat hetzelfde beleid in één zin samen: "Essentiële onzekerheid → gerichte verduidelijking,
neutraal alternatief of review; niet-essentieel → weglaten of transparant fictief illustreren." [05§3]

### 3.3 De onthullingspoort (IV-10) uitgewerkt

De regel van Notion: "Bij nee/onduidelijk geïnformeerd en onduidelijk gebruiksmoment: expliciet bevestigen
voordat boek nieuws onthult; geen onverwachte onthulling. Gebruiksmoment ≠ huidige fase." [04·V1.1·Q5]. De
tabel hieronder werkt die regel uit per combinatie. De uitwerking is een **voorstel**; alleen de laatste rij
staat letterlijk in Notion.

| Baby | Kind weet het | Gebruiksmoment | Gevolg |
|---|---|---|---|
| geboren | n.v.t. | elke waarde | Geen risico op onthulling. Bij `not_decided`: een verhaal zonder vaste periode; niets uit de toekomst als feit. |
| op komst | `yes` | `after_news_preparation`, `around_birth`, `whole_transition` | Het boek gaat ervan uit dat het kind het weet. |
| op komst | `yes` | `not_decided` | Geen risico op onthulling. Veilige route: voorbereiding tijdens de zwangerschap, "geboorte niet als bevestigd feit opnemen" [06·Story Brief — Emma V0.1]. De route staat in de samenvatting en wordt daar bevestigd ("veilige route zwangerschap/voorbereiding mits door ouder bevestigd" [04·Test 02, audit]). |
| op komst | `yes` | `tell_news` | Tegenstrijdig: het kind weet het al ⇒ STOP-VRAAG via IV-17 (voorstel, GAP-04). |
| op komst | `no` of `unclear` | `tell_news` | Het boek mag het nieuws vertellen; de ouders hebben dat gekozen. Het boek schrijft de reactie van het kind niet als feit: "Aankondiging heeft nog niet plaatsgevonden; geen reactie als feit schrijven." [04·Test 01, audit] |
| op komst | `no` of `unclear` | `after_news_preparation`, `around_birth` | Het boek onthult niets: de ouders vertellen het eerst zelf. Het boek mag ervan uitgaan dat het kind het bij het voorlezen weet. |
| op komst | `no` of `unclear` | `whole_transition` | Niet duidelijk of de aankondiging bij "hele overgang" hoort ⇒ STOP-VRAAG via IV-10 (voorstel, GAP-04). |
| op komst | `no` of `unclear` | `not_decided` of leeg | **STOP-VRAAG** via IV-10 (letterlijk Notion); bij leeg gaat ook IV-07 af. "Bij nog onbekend: niet definitief produceren met onthulling." [06·Noah — Story Brief V0.1] |

De vraag die Notion hiervoor geeft: "Willen jullie dit boek gebruiken om Noah te vertellen dat er een baby
komt, of pas nadat jullie hem dat zelf hebben verteld?" [06·Noah — Story Brief V0.1]. Notion noemt daarnaast
een tweede uitweg: "gewenste gebruiksmoment verduidelijken of voorbereidend neutraal boek" [04·Test 03, audit].
Welke van de twee de standaard is, staat niet vast (GAP-04).

### 3.4 Optionele gegevens: ontbreken blokkeert nooit

Optioneel zijn de vraaggroepen 7, 8, 9, 10, 11, 13, 14, 15 en 17, en de niet-verplichte velden van 16.

- Ontbreekt zo'n gegeven, dan wordt het niet verzonnen. Het verhaal neemt een neutrale route (PL-11) of laat
  het detail weg.
- Weinig invoer is geen afkeuring: "Niet automatisch afkeuren omdat weinig input." [04·Regressie, Noah].
- Weinig invoer is ook geen lager "soort" boek op basis van een telling: "Geen automatisch kwaliteitslabel
  'premium' op basis van aantal velden." [04·Inputbeleid, Beslisregel].
- Wel eerlijk zeggen wat kan: "Bij minimale input transparant uitleggen welke personalisatielagen wel/niet
  mogelijk zijn; niet meer personalisatie beloven dan geleverd." [04·Inputbeleid, Beslisregel]. De vier lagen
  zijn: "identiteit (naam/uiterlijk/leeftijd), leefwereld (interesses/favorieten), relationeel
  (gezinsleden/rituelen), situationeel (gebeurtenissen/gevoelens/verwachtingen/ ouderdoel)" [05§1].

### 3.5 Tegenstrijdigheden en vage antwoorden die mogen blijven staan

| Situatie | Voorbeeld uit Notion | Behandeling | Bron |
|---|---|---|---|
| Tegenstrijdige keuzes binnen één vraag | Sophie: "aandacht delen én geen specifieke zorgen" | Het formulier van V1.1 kan dit niet meer opleveren (exclusieve opties). Komt het toch binnen via oude of geïmporteerde invoer: markeer `conflict` en gebruik geen van beide als feit. Notion vraagt een bevestiging wanneer het antwoord de plot verandert. Draagt andere invoer het thema (zoals bij Sophie), dan mag de redactie daarop bouwen zonder het conflict als opgelost te behandelen. Is er geen andere bruikbare invoer: navragen als het essentieel is, anders neutraal houden of weglaten. | "UI exclusiviteit, bestaande ambiguïteit bevestigen als dit de plot wijzigt" [04·Inputbeleid, Tegenstrijdig]; "tegenstrijdige opties oplossen via exclusieve keuzes of één bevestiging als historisch geïmporteerd" [04·Test 04, audit]; "markeer als conflict, geen willekeurige oplossing. Andere input biedt bruikbaar thema." [06·Story Brief — Sophie V0.1]; "alleen gericht verduidelijken als conflict wezenlijke keuze raakt en niet veilig te omzeilen is" [06·Sophie — iteratie 2, AI-feedback]; "Bij conflict zonder bruikbare andere informatie: verduidelijken indien essentieel, anders neutraal houden of weglaten." [06·Sophie — iteratie 4, Feedback]. Of de productie in de engine hierop wacht: GAP-23. |
| Tegenstrijdigheid tussen verschillende velden | — | Markeer, weeg de andere invoer, en vraag alleen door "wanneer een wezenlijke keuze niet verantwoord anders kan" (PL-07). | "conflicten tussen velden kunnen blijven" [06·Sophie — iteratie 2, AI-feedback] |
| Vaag antwoord | "Een beetje", "beer" | Letterlijk bewaren; niets preciezer maken; alleen navragen als het essentieel is. | [04·Inputbeleid, Vaag] |
| Onzeker plan | "Oma misschien"; "Opa en/of oma" | Als onzeker bewaren; weglaten of als mogelijkheid tonen; nooit als feit. | [04·Inputbeleid, Verwachte gebeurtenis]; [04·V1.1·Q7] |
| Ouderdoel zonder gemelde zorg | doel "geruststellen" | Richting voor de redactie; geen bewijs van angst. | [04·Inputbeleid, Ouderdoel] |
| Wens die het kind beschaamt of verantwoordelijk maakt | Sophie: "… niet zo jaloers hoeft te zijn." | Niet letterlijk uitvoeren; vertalen naar "respectvolle steun". De letterlijke tekst blijft bewaard. Notion zegt: "leg zo nodig aan ouder voor". Voorstel (GAP-16a): de vertaling staat in de samenvatting naast de letterlijke tekst en wordt met de samenvatting bevestigd; zolang dat niet is gebeurd, geldt IV-11. | [04·V1.1·Q12]; beslisregel (4); PL-04 |
| Onbekend of leeg bij een optionele vraag | knuffel leeg | Niets invullen. | [04·Inputbeleid] |
| Ontbrekende decoratie | uiterlijk van een knuffel | "Weglaten of transparant fictief illustreren." | beslisregel (2) |
| Twee inzendingen van hetzelfde profiel | Levi, stap 4 | De laatste uitdrukkelijke correctie geldt. Een leeg veld in een latere versie is niet vanzelf een verwijdering. | [06·Ontwerpgat]; PL-14 |

Géén toelaatbare tegenstrijdigheid is de vraag of het kind het weet: "onzeker geïnformeerd is geen conflict maar
een relevante onbekende; gerichte vraag" [06·Eerste contrastcheck PL-01–10]. Dat valt onder IV-10.

### 3.6 Hoeveel er gevraagd mag worden

- Per essentieel open punt één gerichte vraag: "Eén gerichte verduidelijking waar nodig, anders neutraal
  alternatief of overslaan" [04·V1.1·Q18].
- Geen vragen over wat niet essentieel is: "Indien vaag en niet essentieel, niet doorvragen." [04·V1.1·Q14];
  PL-07 heeft als status "Behouden; geen onnodige vragen" [06·Audit].
- "Geen nieuwe brede verplichtingen om ieder gat op te lossen." [04·V1.1, kop].
- De samenvatting van V0.2: "neutrale passende route, één gerichte vraag waar essentiële keuze niet veilig kan
  worden gemaakt; geen diepe personalisatie beloven zonder input." [06·V0.2, groep 4]. En over plannen:
  "Onbekend plan mag weggelaten; keuze waar wezenlijk." [06·Vijf profielen en acceptatie]
- Niet alles wat onbekend is, is essentieel: "Niet alles is essentieel; geen onnodige vervolgvragen."
  [04·Test 01, audit]

## 4. Personalization Logic PL-01 t/m PL-14

### 4.1 Hoe Notion de regels wil gebruiken

- "Behoud PL-01–14 als traceerbare historische ID's, maak geen 14 onafhankelijke instructieblokken. Groepeer
  operationeel" [06·V0.2]. De vijf groepen:
  1. "Bronnen en toestemming (PL-01/05/07/14 + V1.1)"
  2. "Emotionele en ontwikkelingsgeloofwaardigheid (PL-02/04/09)"
  3. "Relevantie en samenhang (PL-03/06/08/10)"
  4. "Ontbrekende data (PL-07/11)"
  5. "Te toetsen opties (PL-12/13)"
- "Afkeur van onjuiste persoonlijke gegevens is hard; ruimte voor gemotiveerde redactionele afwijking van
  voorkeuren." [06·V0.2]
- De regels mogen fictie niet onmogelijk maken: "wees niet zo strikt dat fictie onmogelijk wordt" [06·Audit,
  slotrij]; "Vermijd overcorrectie: regels dienen kwaliteit, niet maximale letterlijke feitelijkheid of een
  gedwongen didactische boodschap." [06·Aanvulling]
- Het zijn ontwerpregels zonder bewezen effect: "Regels PL-01–10 zijn kandidaatregels, geen bewezen effecten."
  [06·Story Brief — Sophie V0.1]; over PL-11 t/m PL-13: "Alle drie voorlopig, geen bewezen kwaliteitsverbetering."
  [06·Nieuwe kandidaatregels]; "Geen empirische claims over het effect van een specifieke regel." [06·V0.2]

### 4.2 Overzicht

De kolom "Status in Notion" is letterlijk de kolom "Uitkomst / status" uit [06·Audit]. PL-14 staat niet in die
tabel (die loopt tot PL-13); de status komt uit [06·Ontwerpgat].

| ID | Status in Notion (letterlijk) | Label | Groep in V0.2 | Uit te voeren als |
|---|---|---|---|---|
| PL-01 | "Behouden; bronstatus als harde eis" | VOORLOPIG | 1 | code (bronstatus) + oordeel (tekst) |
| PL-02 | "Behouden als redactionele grens" | VOORLOPIG | 2 | oordeel; vaste grens in elke brief via code |
| PL-03 | "Behouden als weging, geen numerieke score verzinnen" | VOORLOPIG | 3 | oordeel |
| PL-04 | "Behouden" | VOORLOPIG | 2 | oordeel; vaste doelrichtingen via code |
| PL-05 | "Behouden; toekomststatus expliciet" | VOORLOPIG | 1 | code (labels) + oordeel (tekst) |
| PL-06 | "Behouden als voorkeur, geen verplichte opening" | VOORLOPIG | 3 | oordeel; overslaan via code als de invoer ontbreekt |
| PL-07 | "Behouden; geen onnodige vragen" | VOORLOPIG | 1 en 4 | code (vastgelegde tegenstrijdigheden) + oordeel (vrije tekst) |
| PL-08 | "Behouden als redactionele voorkeur, effect te testen" | VOORLOPIG | 3 | oordeel |
| PL-09 | "Behouden als geloofwaardigheid; leeftijdsspecifieke details nog broncheck" | VOORLOPIG | 2 | oordeel |
| PL-10 | "Samenvoegen uitvoerend met PL-08/09, traceer ID" | VOORLOPIG | 3 | oordeel, samen met PL-08 en PL-09 |
| PL-11 | "Behouden als fallback" | VOORLOPIG | 4 | code (wanneer) + oordeel (verhaal) |
| PL-12 | "Experimentele ontwerpkeuze, niet verplicht" | **HYPOTHESE** | 5 | optioneel, experimenteel |
| PL-13 | "Architectuurhypothese, fase 3 vergelijking" | **HYPOTHESE** | 5 | optioneel, experimenteel |
| PL-14 | "PL-14 kandidaat" [06·Ontwerpgat]; "één nieuw technisch kandidaatprincipe" [Hub] | VOORLOPIG (kandidaat) | 1 | volledig code |

"Code" betekent: voorspelbare, gewone programmacode zonder taalmodel. "Oordeel" betekent: een redactionele
beoordeling door een taalmodel of een mens. Die verdeling volgt de zin "Harde feiten/velden waar mogelijk
deterministisch valideren; interpretaties vereisen redactionele beoordeling." [06·V0.2, groep 1]; welke regel
waar valt, is per regel hieronder gemotiveerd en is waar Notion het niet zegt een voorstel.

### 4.3 De regels één voor één

**PL-01 — Boodschap is geen gedachte van het kind**

- Regel: "Scheid gewenste boodschap van onbewezen innerlijke gedachte." [06·Kandidaatregels voor feedbacklus]
- Af te keuren: "Emma verwacht te dansen / Levi heeft angst". Toegestaan: "Dansen als fictieve scène, algemene
  geruststelling zonder diagnose". [06·Audit]
- Invoer: `parent_goals`, `must_include`, `child_feelings`, `feelings_observation`, `child_expectation`,
  `child_concerns` met `concerns_basis`; elk met zijn soort (2.3).
- Uitvoer: in de Story Brief houdt elke persoonlijke uitspraak zijn soort en zijn herkomst. Een gewenste
  boodschap staat bij de ouderwens, nooit bij de emotionele context als gedachte van het kind. Vast
  afkeurcriterium: "Nieuwe persoonlijke feiten als waar presenteren".
- Uitvoering: **code** voor de bronstatus (de harde eis): elk persoonlijk feit in brief en Story Bible heeft
  een soort en een verwijzing naar veld en intakeversie; een doel kan niet als gevoel worden opgeslagen.
  **Oordeel** om in een tekst te zien of een onbewezen gedachte als feit wordt gebracht.

**PL-02 — Geen afgedwongen eindgevoel**

- Regel: "Geen geforceerde emotionele eindstaat." [06·Kandidaatregels voor feedbacklus]
- Af te keuren: "Sophie moet uitsluitend blij/trots eindigen". Toegestaan: "Warm slot met ruimte voor gemengde
  gevoelens". [06·Audit]
- Invoer: `child_feelings`, `parent_goals`, `must_include`.
- Uitvoer: een slotdoel zonder verplichte omslag ("Geen beloofde herstelling of verplichte emotionele omslag."
  [06·Story Brief — Sophie V0.1]). Vaste afkeurcriteria: verplichte trots, en "gegarandeerde routine/emotionele
  genezing" [06·Story Brief — Sophie V0.1].
- Uitvoering: **oordeel** bij het beoordelen van een tekst; **code** zet de vaste grens in elke brief.
  Verwant en VASTGESTELD: "Geen diagnose, garantie dat problemen verdwijnen, gedwongen trots of
  verantwoordelijkheid voor baby." [M§B]

**PL-03 — Wegen op bron, precisie en belang**

- Regel: "Weeg input naar bronstatus, specificiteit en relevantie, niet naar open/gesloten vraag alleen."
  [06·Kandidaatregels voor feedbacklus]
- Af te keuren: "Vrije tekst altijd belangrijkste". Toegestaan: "Specifieke en relevante wens zwaarder wegen na
  toetsing". [06·Audit]
- Invoer: alle antwoorden met hun soort, de markering `vague` en de letterlijke tekst.
- Uitvoer: de keuze van kernthema en anker, met de reden (welke invoer, waarom).
- Uitvoering: **oordeel**. Code kan alleen kandidaten aanleveren met soort en vaagheid. Er komen geen
  verzonnen cijfers: "geen numerieke score verzinnen" [06·Audit]; "Voorkeuren, geen harde gewichten of bewijs
  over engagement." [06·V0.2, groep 3]. Gebruikt een proefversie zonder model toch een vaste volgorde, dan moet
  die als voorlopige vuistregel herkenbaar zijn.

**PL-04 — Een ouderwens is een richting, geen diagnose**

- Regel: "Ouderwens is redactionele richting binnen kwaliteitsgrenzen, geen diagnose." [06·Kandidaatregels voor
  feedbacklus]
- Af te keuren: "Sophie moet niet jaloers zijn". Toegestaan: "Erkenning en nabijheid als redactionele
  vertaling". [06·Audit]
- Invoer: `parent_goals`, `must_include`, `must_avoid`.
- Uitvoer: de ouderwens met een respectvolle vertaling; waar nodig het sein dat de wens aan de ouder wordt
  voorgelegd ("leg zo nodig aan ouder voor" [04·V1.1·Q12]); de uitleg in `wish_interpretations[]`.
- Uitvoering: **oordeel** om een beschamende of dwingende wens te herkennen en te vertalen. **Code**: doelen
  uit de vaste lijst krijgen een vaste richting; een vrije wens gaat nooit letterlijk de schrijfopdracht in
  zonder uitlegstap. "'Jaloers' in extra wens is ouderkwalificatie, geen vastgestelde emotie." [06·Sophie —
  volledige eerste analyse, AI-feedback]

**PL-05 — Zekerheid is iets anders dan een geruststellende scène**

- Regel: "Onderscheid echte zekerheid van een geruststellende fictieve scène." [06·Kandidaatregels voor
  feedbacklus]
- Af te keuren: "Oma komt logeren / routine herstelt zeker". Toegestaan: "Bevestigd plan of duidelijk fictief
  scenario". [06·Audit]
- Invoer: `birth_care_persons`, `first_meeting_place`, `plan_certainty`, `usage_moment`, `special_moment`.
- Uitvoer: elke toekomstige gebeurtenis in de brief heeft een label: bevestigd plan, verwacht plan, onzeker,
  of fictief scenario. Een onzeker plan wordt weggelaten of als mogelijkheid getoond.
- Uitvoering: **code** voor de labels (ze volgen uit het veld en uit `plan_certainty`; "toekomstige scènes als
  fictief of verwacht scenario, niet als feiten" [04·V1.1·Q5]). **Oordeel** om een tekst hierop te toetsen.

**PL-06 — Een concrete persoonlijke verandering gaat vóór een algemeen voorbeeld**

- Regel (aangescherpt voorstel): "geef een relevante concrete persoonlijke verandering voorrang boven algemene
  voorbeelden van hetzelfde thema, zonder onbevestigd herstel te beloven." [06·Sophie — iteratie 4, Feedback]
- Af te keuren: "Concreet bedtijdritueel negeren voor standaardconflict". Toegestaan: "Andere plot als ritueel
  niet past; niet afdwingen bij Noah". [06·Audit]
- Invoer: `special_moment`, `feelings_observation`, `concerns_example`.
- Uitvoer: een kandidaat voor het narratieve anker, met de grens dat herstel niet wordt beloofd ("Geen beloofde
  herstelling of verplichte emotionele omslag." [06·Story Brief — Sophie V0.1]).
- Voorwaardelijk: is er geen persoonlijke verandering opgegeven, dan geldt de regel niet ("regel conditioneel,
  niet toepassen" [06·Eerste contrastcheck PL-01–10]).
- Uitvoering: **oordeel** (een concrete verandering herkennen in vrije tekst). **Code**: overslaan als de drie
  invoervelden leeg zijn.

**PL-07 — Tegenstrijdigheid markeren, niet zelf oplossen**

- Regel (aangescherpt voorstel): "markeer tegenstrijdigheid, beoordeel andere relevante input, maak een
  redactionele keuze zonder conflict als opgelost te behandelen; vraag gericht door wanneer een wezenlijke
  keuze niet verantwoord anders kan." [06·Sophie — iteratie 4, Feedback]
- Af te keuren: "Tegenstrijdigheid zelf verklaren". Toegestaan: "Andere bruikbare input gebruiken, conflict
  markeren; verduidelijken indien essentieel". [06·Audit]
- Wanneer wel en niet vragen: "alleen gericht verduidelijken als conflict wezenlijke keuze raakt en niet veilig
  te omzeilen is" [06·Sophie — iteratie 2, AI-feedback]; "Bij conflict zonder bruikbare andere informatie:
  verduidelijken indien essentieel, anders neutraal houden of weglaten." [06·Sophie — iteratie 4, Feedback].
  Een open vraag is geen tegenstrijdigheid: "onzeker geïnformeerd is geen conflict maar een relevante
  onbekende; gerichte vraag" [06·Eerste contrastcheck PL-01–10].
- Invoer: alle antwoorden, hun toestanden en de schendingen van exclusieve opties.
- Uitvoer: markeringen `conflict` bij de onzekerheden; hooguit één gerichte vraag bij een wezenlijke keuze.
- Uitvoering: **code** voor de vastgelegde tegenstrijdigheden (IV-12, IV-17) en voor de lijst van wezenlijke
  punten (hoofdstuk 3). **Oordeel** voor tegenstrijdigheden in vrije tekst en voor de vraag of de redactie
  verantwoord kan kiezen.

**PL-08 — Details verbinden tot één natuurlijke handeling**

- Regel: "combineer compatibele persoonlijke interesses en herkenbare details tot een natuurlijke fictieve
  handeling wanneer die het verhaal dient; behoud onderscheid tussen opgegeven feiten en verzonnen
  gebeurtenissen." [06·Sophie — iteratie 5, Kandidaatregels]
- Af te keuren: "Interesses als opsomming". Toegestaan: "Tekenen, dieren, Bo in één handeling; één interesse mag
  ook". [06·Audit]
- Invoer: `interests[]`, `favourite_toy`, `favourite_color`, `favourite_food`, `pet`, `special_moment`.
- Uitvoer: de creatieve ruimte: welke details bruikbaar zijn, met de aantekening dat de handeling verzonnen
  is. "Kies alleen wat de lijn dient." [06·Story Brief — Sophie V0.1]
- Uitvoering: **oordeel** (creatief combineren). **Code** levert de lijst met herkomst en bewaakt dat niets
  buiten de intake het label "opgegeven" krijgt.

**PL-09 — Elke creatieve keuze toetsen aan doel, leeftijd en boodschap**

- Regel: "toets elke creatieve toepassing ook aan het hoofddoel, leeftijdsrealistische interactie en emotionele
  boodschap; vermijd onbedoeld tegenstrijdige moraal (bijv. gezinswarmte verdienen door grotezusgedrag)."
  [06·Sophie — iteratie 5, Kandidaatregels]
- Af te keuren: "Baby leert dieren herkennen zonder passende context". Toegestaan: "Baby kijkt/luistert/reageert
  passend bij leeftijd". [06·Audit]
- Invoer: de brief (doel, leeftijd, babyfase) en de voorgestelde scènes.
- Uitvoer: afkeurcriteria zoals "liefde/aandacht als beloning", "onrealistische babyreactie", "beschaming of
  verplicht grotezusgedrag" [06·Story Brief — Sophie V0.1].
- Uitvoering: **oordeel**. Nog open in Notion: "exacte leeftijdsstandaarden in fase 3 onderbouwen" [06·V0.2,
  groep 2].

**PL-10 — Een scène moet de hoofdlijn dienen**

- Regel (kandidaat, niet getoetst): "beoordeel een creatieve scène op haar bijdrage aan de centrale
  verhaallijn; herkenbare details mogen als subtiele verrijking, maar niet ten koste van samenhang."
  [06·Sophie — iteratie 6, AI-feedback]
- Af te keuren: "Dierentuin neemt hoofdthema over". Toegestaan: "Dierentuin draagt bij aan verbinding, of
  subtiele decoratie". [06·Audit]
- Uitvoer: afkeurcriterium "verhaal waarin kern verdwijnt achter decoratie" [06·Story Brief — Sophie V0.1].
  Later toegepast als: "gezinsuitbreiding moet betekenisvol in de plot doorwerken, niet uitsluitend decor
  zijn; operationalisering bestaande PL-10" [07·Hertest 02C].
- Uitvoering: **oordeel**, in één redactionele toets samen met PL-08 en PL-09; de drie nummers blijven
  traceerbaar ("Samenvoegen uitvoerend met PL-08/09, traceer ID").

**PL-11 — Bij weinig invoer een neutrale route**

- Regel: "Bij ontbrekende emotionele of situationele input, gebruik een passende neutrale verhaalroute
  (ontdekking/spel) in plaats van een geforceerd persoonlijk conflict; alleen essentiële onzekerheden
  verduidelijken." [06·Nieuwe kandidaatregels]
- Af te keuren: "Noah krijgt verzonnen bestaande angst". Toegestaan: "Neutraal avontuur met klein fictief
  obstakel; geen echte angstclaim". [06·Audit]
- Invoer: de toestanden van `child_feelings`, `feelings_observation`, `child_concerns`, `child_expectation` en
  `special_moment`.
- Wat er dan wel komt: "Als specifieke input ontbreekt, kies een leeftijdsgerichte algemene ontdekking of klein
  speels obstakel dat in dezelfde verhaallijn past." en "algemene babybehoeften (slapen, huilen, drinken,
  nabijheid) als inhoud" [06·Noah — Feedback en research].
- Uitvoer: in de brief de aantekening dat de neutrale route geldt, met de eerlijke begrenzing: "Geen beloofde
  diepe situationele personalisatie bij ontbrekende data." [06·Noah — Story Brief V0.1]
- Uitvoering: **code** bepaalt wanneer de regel geldt (er is geen emotionele of situationele invoer).
  Voorstel voor die voorwaarde: geen van de vijf invoervelden heeft een inhoudelijk antwoord; `unknown`,
  `not_answered`, `not_applicable`, `no_clear_reaction` en `nothing_noticed` tellen niet als inhoudelijk. Van
  de zes testprofielen geldt dat alleen bij Noah. **Oordeel** voor het verhaal zelf.

**PL-12 — Optionele voorleesvraag (experimenteel)**

- Regel: "Optionele, leeftijdsgeschikte voorleesinteractie kan een onbekende reactie openlaten zonder het
  verhaal afhankelijk te maken van die reactie." [06·Nieuwe kandidaatregels]
- Af te keuren: "Verplicht blij/boos antwoord waarop plot afhangt". Toegestaan: "Optionele concrete vraag;
  verhaal blijft zelfstandig leesbaar". [06·Audit]
- Voorbeeld: "concrete vragen zoals 'Waar is de auto?' of 'Hoe doet de auto?' (ook aanwijzen of geluid maken
  is goed); geen verplicht antwoord" [06·Noah — Story Brief V0.1].
- Grens: "geen verplichte antwoorden en geen vervolgplot die afhankelijk is van een antwoord dat een gedrukt
  boek niet kan ontvangen" [06·Noah — Feedback en research].
- Uitvoering: **niet verplicht**. Een instelbare, experimentele mogelijkheid; voorstel: standaard uit. "niet
  als vereiste of bewezen superioriteit vastleggen" [06·V0.2, groep 5]. Ook het redactionele kader noemt
  "optionele voorleesinteractie" alleen bij de optionele technieken: "Alleen gebruiken als passend, niet
  verplicht." [07·Drie niveaus van sturing]

**PL-13 — Bouwen met verhaalfuncties in plaats van standaardalinea's (hypothese)**

- Regel: "Gebruik herbruikbare narratieve functies en gecontroleerde creatieve invulling in plaats van standaard
  alinea's voor elk ontbrekend veld; toets samenhang over de volledige plot." [06·Nieuwe kandidaatregels]
- Af te keuren: "Losse standaardalinea's opplakken". Toegestaan: "Narratieve functies selecteren en één
  samenhangende plot ontwerpen". [06·Audit]
- Het voorstel erachter: "vaste functie en toegestane input per scène, vrij geschreven invulling. Selectie op
  gebruiksmoment, leeftijd, beschikbare observaties en ouderdoel." en "Eén samenhangende plot ontwerpen, niet
  onafhankelijk losse blokken aan elkaar plakken." [06·Noah — Feedback en research]
- Stand na de schrijfproeven: "Geen methodewinnaar voor vrij/modulair." [07·Status en bewijsgrenzen]. Modulaire
  functies staan bij de "Optionele technieken" [07·Drie niveaus van sturing].
- Uitvoering: **niet verplicht**. Een instelbare schrijfmethode, experimenteel. Wat los daarvan wél vaststaat:
  "Geen ontbrekende persoonlijke zorg vervangen door een verzonnen zorg of losse standaardtekst." [06·Noah —
  Feedback en research]

**PL-14 — Het juiste profiel en de juiste versie (kandidaat)**

- Regel: "gebruik uitsluitend relevante input van het juiste profiel en de actuele goedgekeurde intakeversie;
  bewaak bronstatus per veld en versie, verwerk expliciete correcties. Technische invariant later te
  implementeren met profiel-ID/versie-ID en gecontroleerde inputselectie, niet alleen prompt." [06·Ontwerpgat]
- De drie testgevallen van Notion:
  1. "Negatief testgeval: Playmobil uit oude Lucas importeren in test 05 → weigeren, verkeerde profielbron."
  2. "Positief testgeval: voetbal uit huidige Lucas importeren → toegestaan."
  3. "Positief testgeval: LEGO en Het Klokhuis uit laatste Levi-inzending → toegestaan, huidige expliciete
     correctie."
- Ook: "Geen willekeurige merge van twee profielen, geen automatische interpretatie van lege velden als
  verwijdering zonder versie-/wijzigingslogica." En: "Naamovereenkomst en gedeelde hobby zijn geen bewijs dat
  records samenhoren." [06·Ontwerpgat]
- Invoer: profiel-ID, intakeversie, bronstatus per veld.
- Uitvoer: de brief noemt profiel en versie; invoer uit een andere bron wordt geweigerd.
- Uitvoering: **volledig code** ("niet alleen prompt"). Sluit aan op de Master: "Start altijd met juiste
  project-ID, intakeversie, Story Brief, manuscriptversie …" [M§A] en op het promptmanifest met
  `project_id`, `intake_version`, `story_bible_version` en "Require project/profile isolation." [M§F,
  technisch voorstel].

### 4.4 Wat hard is, wat een grens is en wat een voorkeur is

Deze indeling is een samenvatting van deze specificatie. De woorden komen uit Notion (de vijf groepen van V0.2
en de statuskolom van de audit); in welke rij een regel staat, is waar Notion het niet letterlijk zegt een
lezing.

| Soort | Regels | Wat het betekent | Bron |
|---|---|---|---|
| Hard, met code af te dwingen | PL-14; de bronstatus van PL-01; de toekomstlabels van PL-05; de vier poorten van V1.1 | Overtreding = weigeren of stoppen. | "Afkeur van onjuiste persoonlijke gegevens is hard" [06·V0.2]; [M§H] |
| Redactionele grens | PL-01 (tekst), PL-02, PL-04, PL-09 | Overtreding = afkeur van de tekst; vraagt een oordeel. | "Redactionele grenzen" staat bij groep 2 (PL-02/04/09), en die groep noemt ook de inhoud van PL-01: "gewenste boodschap niet gelijk aan kindgedachte" [06·V0.2, groep 2]. In de audit heeft alleen PL-02 letterlijk "Behouden als redactionele grens" [06·Audit]. |
| Redactionele voorkeur | PL-03, PL-06, PL-08, PL-10 | Gemotiveerd afwijken mag. | "Voorkeuren, geen harde gewichten of bewijs over engagement." [06·V0.2, groep 3]; "ruimte voor gemotiveerde redactionele afwijking van voorkeuren" [06·V0.2] |
| Terugvaloptie | PL-11 | Geldt alleen bij ontbrekende invoer. | "Behouden als fallback" [06·Audit] |
| Experimenteel | PL-12, PL-13 | Nooit verplicht; nooit als bewezen behandelen. | [06·V0.2, groep 5]; [Hub]; "Behandel experimentele opties niet als verplichte regels." [Opdracht §6] |

## 5. De Story Brief

### 5.1 Wat de Story Brief is

- Het doel van fase 2: "Een reproduceerbare methode van ruwe ouderinput naar gestructureerde story brief, nog
  geen verhaal, illustraties of agents. Brief moet duidelijk maken welke feiten behouden blijven, welke
  observaties/interpretaties/voorspellingen gelden, welke data bepalend zijn voor plot, relatie, decor/beeld,
  taal, beperkingen; wat ontbreekt of conflicteert en wat veilig fictief is." [06·Doel]
- De brief is geen verhaal: "eerste complete handmatige werkbrief, geen manuscript" [06·Story Brief — Sophie
  V0.1].
- Het verhaal wordt vanuit de brief geschreven: "Schrijf vanuit de goedgekeurde Story Brief een oorspronkelijk,
  leuk Nederlands voorleesverhaal …" [07·Compacte schrijfopdracht]. Ook de prompttemplate voor de illustraties
  vraagt erom: "STORY CONTEXT: [APPROVED STORY BRIEF, AGE, BABY STATUS, TIMELINE]." [M§F, template].
- De vijf bestaande briefs zijn niet goedgekeurd voor productie: "Geen productieklare goedkeuring, geen
  feitelijke antwoorden bijverzonnen om gaten te vullen." [06·Vijf profielen en acceptatie].

### 5.2 Het minimale uitvoercontract van Notion

Notion vraagt de vijf briefs samen te brengen tot één minimaal contract met acht delen: "consolideer naar
minimaal Story Brief-outputcontract (bron/versie, plotanker, ouderdoel, emotionele context, creatieve ruimte,
beeld, onbekenden/voorwaarden, afkeurcriteria)" [06·Vijf profielen en acceptatie]. Dit contract is in Notion
genoemd, niet verder uitgewerkt.

### 5.3 De exacte opbouw van de briefs V0.1

De briefs hebben niet allemaal dezelfde veldnamen. Dit zijn ze, in de volgorde van Notion:

| Brief | Vorm in Notion | Velden, in volgorde |
|---|---|---|
| Sophie V0.1 | tabel met de kolommen "Onderdeel" en "Instructie / bron" | Feitelijke basis · Emotionele context · Centraal thema · Narratief anker · Ouderwens · Creatieve ruimte · Slotdoel · Visueel · Onzekerheid · Afkeurcriteria (10 velden) |
| Noah V0.1 "(voorlopig, conditioneel)" | opsomming | Bron · Eerst noodzakelijke beslissing · Centraal verhaal · Motief · Voorbeeldfunctie · Interactie · Beeld · Acceptatie (8 punten) |
| Emma V0.1 | tabel met de kolommen "Onderdeel" en "Instructie" | Bron · Kern en doel · Persoonlijk anker · Creatieve ruimte · Afloop · Onzekerheid/voorwaarde · Beeld · Afkeur (8 velden) |
| Lucas V0.1 | tabel met de kolommen "Onderdeel" en "Instructie" | Bron · Kern · Anker · Creatieve ruimte · Afloop · Onzekerheden · Beeld · Afkeur (8 velden) |
| Levi V0.1 "(conditioneel)" | tabel met de kolommen "Onderdeel" en "Instructie" | Bron · Kern/ouders · Anker · Creatieve ruimte · Afloop · Voorwaarden · Beeld · Afkeur (8 velden) |
| Mila [07·Schrijfexperiment 03, Story Brief] | één alinea lopende tekst | geen velden |

Zo passen de veldnamen op de acht delen van het minimale contract:

| Deel van het contract | Sophie | Noah | Emma | Lucas | Levi |
|---|---|---|---|---|---|
| bron/versie | Feitelijke basis | Bron | Bron | Bron | Bron |
| plotanker | Centraal thema, Narratief anker | Centraal verhaal, Motief | Kern en doel, Persoonlijk anker | Kern, Anker | Kern/ouders, Anker |
| ouderdoel | Ouderwens | in "Bron" | Kern en doel | in "Bron" | Kern/ouders |
| emotionele context | Emotionele context | in "Bron" en "Centraal verhaal" | in "Bron" | in "Bron" | in "Bron" en "Kern/ouders" |
| creatieve ruimte | Creatieve ruimte, Slotdoel | Motief, Voorbeeldfunctie, Interactie | Creatieve ruimte, Afloop | Creatieve ruimte, Afloop | Creatieve ruimte, Afloop |
| beeld | Visueel | Beeld | Beeld | Beeld | Beeld |
| onbekenden/voorwaarden | Onzekerheid | Eerst noodzakelijke beslissing | Onzekerheid/voorwaarde | Onzekerheden | Voorwaarden |
| afkeurcriteria | Afkeurcriteria | Acceptatie | Afkeur | Afkeur | Afkeur |

Geen van de briefs noemt een intakeversie of profiel-ID. Het contract vraagt er wel om ("bron/versie"), en
PL-14 ook.

### 5.4 Voorgestelde vaste opbouw, met betekenis en herkomst per veld

Notion legt één vaste opbouw niet vast. Het voorstel hieronder volgt de brief van Sophie (de enige die samen
met de eigenaar volledig is uitgewerkt), aangevuld met "bron/versie" uit het minimale contract. De sleutels
zijn een **voorstel**.

| # | Veld (voorstel) | Naam in de briefs | Betekenis | Komt uit vraaggroepen | Regels |
|---|---|---|---|---|---|
| 1 | `source` | Bron; Feitelijke basis | Welk profiel en welke intakeversie. De bevestigde kerngegevens die gebruikt worden (naam, leeftijd, aanspreekvorm, babyfase, wel of niet op de hoogte, broertje of zusje, gezinsrollen). Vaste zin: "Dit is ouderrapportage, geen onafhankelijke verificatie." | 1–6 en de gegevens van de inzending | PL-14, PL-01 |
| 2 | `emotional_context` | Emotionele context (Sophie); bij de anderen in "Bron" | Wat de ouder meldt over gevoelens, uitspraak of observatie, verwachting, begrip en zorgen, elk met zijn soort. Plus wat er niet uit afgeleid mag worden ("geen diagnose, verplichte trots, verborgen angst of vastgestelde jaloezie"). | 8, 9, 10, 11 | PL-01, PL-02, PL-11 |
| 3 | `core_theme` | Centraal thema; Kern; Kern en doel; Centraal verhaal | Waar het verhaal over gaat. Een redactionele keuze, met de invoer waarop ze steunt. | 5, 8–12, 14 | PL-03, PL-06, PL-11 |
| 4 | `narrative_anchor` | Narratief anker; Persoonlijk anker; Anker; Motief | Het concrete persoonlijke gegeven waar de plot op aanhaakt (een uitspraak, een veranderd ritueel, een interesse). | 8 (observatie), 11 (voorbeeld), 13, 14 | PL-03, PL-06, PL-08 |
| 5 | `parent_goal` | Ouderwens; Kern en doel; Kern/ouders | De doelen van de ouder en de respectvolle vertaling van vrije wensen. Met de aantekening of de uitleg door de ouder is bevestigd. | 12, 17 | PL-01, PL-04 |
| 6 | `creative_space` | Creatieve ruimte; bij Noah ook Voorbeeldfunctie en Interactie | Welke details gebruikt mogen worden en hoe; wat verzonnen is; wat niet beweerd mag worden. | 13, 14, 15 | PL-08, PL-09, PL-10; optioneel PL-12 en PL-13 |
| 7 | `ending_goal` | Slotdoel; Afloop | Het beoogde slot, zonder afgedwongen gevoel en zonder beloofd herstel. | 8, 12 | PL-02, PL-05, PL-06 |
| 8 | `visual` | Visueel; Beeld | De opgegeven kenmerken, letterlijk. Wat ontbreekt. Waarvoor toestemming of een voorbeeldweergave nodig is. Geen gelijkenisclaim. | 16, en 6 en 15 | poort "toestemming visuele weergave" [06·V0.2] |
| 9 | `uncertainties_and_conditions` | Onzekerheid; Onzekerheid/voorwaarde; Onzekerheden; Voorwaarden; Eerst noodzakelijke beslissing | Gemarkeerde tegenstrijdigheden, wat onbekend is, onzekere plannen, en besluiten die vóór productie nodig zijn. | 3, 5, 7, 17 en de toestanden uit 2.2 | PL-05, PL-07, PL-11, PL-14 |
| 10 | `rejection_criteria` | Afkeurcriteria; Afkeur; Acceptatie | Waarop een tekst wordt afgekeurd. | alle | PL-01 t/m PL-11 |

Een brief met een open besluit is "conditioneel": bij Noah geldt "Voorbeeldroute hieronder is uitsluitend
conditioneel na akkoord." [06·Noah — Story Brief V0.1]. Voor de engine betekent dat: zolang veld 9 een open
besluit uit hoofdstuk 3 bevat, gaat de brief niet naar de schrijfstap (voorstel; het sluit aan op STOP-VRAAG).

### 5.5 Afkeurcriteria die in de briefs staan

| Brief | Afkeurcriteria, letterlijk |
|---|---|
| Sophie | "Nieuwe persoonlijke feiten als waar presenteren; liefde/aandacht als beloning; beschaming of verplicht grotezusgedrag; gegarandeerde routine/emotionele genezing; verhaal waarin kern verdwijnt achter decoratie; onrealistische babyreactie." |
| Noah ("Acceptatie") | "herkenning, eenvoudige actieve plot, geen verzonnen biografie/emotionele behoefte of ongevraagde onthulling; geen los educatief lijstje, geen generieke tekst die slechts naam verwisselt. Geen beloofde diepe situationele personalisatie bij ontbrekende data." |
| Emma | "Verwachting of emotie als feit verzinnen, baby te geavanceerde vaardigheden geven, onzekere geboorteplannen invullen, generieke opsomming." |
| Lucas | "Onjuiste rollen, verborgen angst, bevestigd logeren of geboorteplan, verkeerde data uit andere Lucas." |
| Levi | "Nieuws onbedoeld onthullen, toekomstige emoties als feiten, onzeker plan als feit, niet-bevestigde interpretatie van 'vermijden', alleen decoratieve LEGO/TV-details zonder verhaalcoherentie." |

## 6. Regels over waarheid

De kern in de woorden van Notion zelf:

- "Onderscheid bevestigde feiten, ouderrapportage, interpretatie, plannen, onzekerheden en fictieve creatieve
  keuzes." [M§B] — VASTGESTELD.
- De harde controles naast de zes redactionele criteria: "juiste profiel-/versiegegevens, geen ongevraagde
  onthulling, geen strijd met expliciete grenzen, geen persoonlijke claims uit onbekende data. Fictieve
  scènes/dialogen mogen." [07·Voorlopige rubric]
- In de schrijfopdracht: "Respecteer bevestigde kerndata en expliciete grenzen, laat onbekende persoonlijke
  feiten en onzekere plannen open waar nodig." [07·Compacte schrijfopdracht]
- Geen totaalcijfer dat een feitenfout kan verbergen: "Feitelijke kerndata en expliciete uitsluitingen als
  aparte afkeurcriteria; geen arbitraire totaalscore of 75%-norm." [06·Voorgestelde aanpak fase 3]
- De opdracht van de eigenaar: "Onbekende persoonlijke feiten mogen niet worden verzonnen als werkelijke
  feiten." [Opdracht §6]

De nummers `WR-…` zijn een voorstel; de regels en de citaten komen uit Notion. De laatste kolom zegt hoe de
regel te bewaken is (voorstel).

| Regel | Inhoud | Bronnen (letterlijk) | Bewaken met |
|---|---|---|---|
| WR-01 | **Een onbekend persoonlijk feit wordt nooit als echt feit verzonnen.** | "Verschillende toestanden; geen gegevens verzinnen" [04·Inputbeleid] · "geen verzonnen biografische feiten of opgelegde emoties" [06·Voorgestelde acceptatiecriteria] · "geen feitelijke antwoorden bijverzonnen om gaten te vullen" [06·Vijf profielen en acceptatie] · "geen onbevestigde persoonlijke feiten als feit" [07·Drie niveaus van sturing] · "meld concreet wat ontbreekt, niet gokken" [M§A] · "No accidental changes or unsupported personal details" [M§F, template] · geen "nieuw onbevestigd persoonlijk detail" [M§D, paginaornamenten] | code (alleen een gegeven met herkomst uit de intake mag "opgegeven" heten) en oordeel (tekst en beeld) |
| WR-02 | **Fictie mag, zolang ze als fictie wordt behandeld.** | "Fictieve scènes mogen nieuwe handelingen, dialogen, decor en plausibele emoties bevatten zolang zij niet worden gepresenteerd als bekende biografische feiten of geforceerde gewenste uitkomsten; wees niet zo strikt dat fictie onmogelijk wordt." [06·Audit, slotrij] · "Toegestaan als verhaalgebeurtenis zonder claim over werkelijk persoonlijk feit" [04·Inputbeleid] · "Een fictieve dierentuinreis is geen personalisatiefout; verkeerd gezinslid wel." [06·Aanvulling] · "Een getekende rode speelgoedauto kan fictief attribuut zijn, niet een beweerd persoonlijk bezit." [04·Test 03, mini brief] | oordeel |
| WR-03 | **Geen ongevraagde onthulling.** Een kind dat het nieuws nog niet kent, hoort het niet onverwacht uit het boek. | "expliciet bevestigen voordat boek nieuws onthult; geen onverwachte onthulling" [04·V1.1·Q5] · "Bij onduidelijke kennis van aankondiging geen onthulling zonder toestemming" [04·Test 03, audit] · "geen onthulling in een boek dat ouders nog niet willen inzetten" [06·Noah — Feedback en research] · "geen definitieve onthullende versie zonder akkoord" [06·Story Brief — Levi V0.1] · "geen ongevraagde onthulling" [07·Drie niveaus van sturing] | code (IV-10) en oordeel (staat er toch een aankondiging in de tekst?) |
| WR-04 | **De gebruikte kerngegevens kloppen altijd**: naam, gezinsrollen, babyfase en uitdrukkelijke grenzen. | "bevestigde kerndata (naam, gezinsrollen, babyfase, expliciete grenzen; streven naar geen fouten)" [06·Aanvulling] · "Afkeur van onjuiste persoonlijke gegevens is hard" [06·V0.2] · "hard failures include wrong identity/role/baby phase" [M§H] · "75% is geen gemeten of vastgestelde kwaliteitsdrempel." [06·Aanvulling] | code (vergelijken met de intake) en oordeel |
| WR-05 | **Elk persoonlijk feit houdt zijn herkomst.** | "bewaak bronstatus per veld en versie" [06·Ontwerpgat] · "Behouden; bronstatus als harde eis" [06·Audit, PL-01] · "traceerbaarheid naar intake" [06·Voorgestelde acceptatiecriteria] · "bronstatus bewaren (ouderrapportage, observatie/quote, interpretatie, wens, toekomstplan, onbekend/leeg/n.v.t., conflict, creatieve fictie)" [05§3] · "Versiebeheerde Story Bible per project: oudergegevens en bronstatus, brief, manuscript, …" [03·Actuele architectuur] · "Onderscheid bevestigde feiten, ouderrapportage, interpretatie, plannen, onzekerheden en fictieve creatieve keuzes." [M§B] · "Bewaar oorspronkelijke input en herkomst per relevant persoonlijk feit." [Opdracht §6] | code |
| WR-06 | **Wat de ouder meldt is niet de binnenwereld van het kind. Geen diagnose.** | "Ouder rapporteert over kind; veronderstel niet dat de rapportage de innerlijke beleving perfect weergeeft." [PI·Productkaders] · "Alleen als gerapporteerde indruk; geen oorzaak/diagnose verzinnen" [04·Inputbeleid] · "Geen diagnose, garantie dat problemen verdwijnen, gedwongen trots of verantwoordelijkheid voor baby." [M§B] · "Ouderquote is gerapporteerde uitspraak, geen bewijs dat mama nooit tijd heeft; niet letterlijk herhalen als feit." [04·Test 04, mini brief] | oordeel; vaste afkeurcriteria |
| WR-07 | **Plannen en toekomst zijn geen feiten.** | "toekomstige scènes als fictief of verwacht scenario, niet als feiten" [04·V1.1·Q5] · "Onzekere plannen behouden als onzeker en zo nodig weglaten." [04·V1.1·Q7] · "Onzeker label; niet als vaststaand feit, weglaten of mogelijkheid" [04·Inputbeleid] · "Geen zekerheid over toekomstige geboorte of emoties." [06·Noah — Story Brief V0.1] | code (labels, PL-05) en oordeel |
| WR-08 | **Vaag blijft vaag.** | "Bewaar letterlijk; geen extra specificiteit afleiden" [04·Inputbeleid] · "Geen kennis afleiden uit 'een beetje'" [04·V1.1·Q10] | code (letterlijk bewaren) en oordeel |
| WR-09 | **Niets afleiden wat niet is opgegeven.** | "geen afleiding uit naam/beeld" [04·V1.1·Q2] · "Geen ras/etniciteit of gender afleiden." [04·V1.1·Q16] · "Geen zwangerschapdrager of biologische relatie afleiden." en "Geen familieleden automatisch toevoegen." [04·V1.1·Q6] · "Geen favoriet invullen wanneer leeg." [04·V1.1·Q15] · "Nooit uit voetbal competitiviteit, uit tekenen introversie of uit een gemelde interesse een angst afleiden." [04·V0.2 — Onderbouwing en beperkingen] | code (geen afleidingsstappen) en oordeel |
| WR-10 | **Alleen het juiste profiel en de juiste versie.** | PL-14 [06·Ontwerpgat] · "Require project/profile isolation." [M§F, technisch voorstel] · "Klant- en testprojecten gescheiden" [03·Actuele architectuur] | code |
| WR-11 | **Niet meer beloven dan geleverd wordt; geen gelijkenisclaim zonder gegevens.** | "niet meer personalisatie beloven dan geleverd" [04·Inputbeleid] · "geen belofte werkelijke gelijkenis bij ontbrekende informatie" [04·V1.1·Q16] · "Geen premium-gelijkenisclaim zonder voldoende input." [04·Test 03, audit] · "Geen claims over exacte gelijkenis van voorwerp zonder beschrijving/referentie." [04·V1.1·Q15] | code (melding over de personalisatielagen) en oordeel |
| WR-12 | **Een bevestiging dekt alleen wat getoond is.** | "'samenvatting bevestigd' was geen bevestiging van die interpretatie want deze stond niet in samenvatting" [06·Levi, kritiek] | code |
| WR-13 | **Een uitdrukkelijke grens van de ouder is hard.** | "expliciete oudergrenzen respecteren" [07·Drie niveaus van sturing] · "geen strijd met expliciete grenzen" [07·Voorlopige rubric] | oordeel; de grens staat letterlijk in de brief |
| WR-14 | **In deze fase alleen verzonnen kindgegevens.** | "Geen echte kinderdata in experimenten zonder passende grondslag en providercontrole." [M§A] · "Gebruik tijdens ontwikkeling fictieve gegevens; verzamel later uitsluitend noodzakelijke gegevens, toets privacy en provider-voorwaarden." [PI·Productkaders] · "Gebruik geen echte kinderdata voor tests/training zonder passende privacygrondslag en toestemming waar vereist." [Hub·Kwaliteits- en leerprincipes] | werkafspraak; ook in `CLAUDE.md` |

Twee zinnen die het evenwicht bewaken: "Niet alle scènes hoeven werkelijk gebeurd te zijn." en "Vermijd
overcorrectie: regels dienen kwaliteit, niet maximale letterlijke feitelijkheid of een gedwongen didactische
boodschap." [06·Aanvulling]. De waarheidsregels gaan dus over **persoonlijke feiten**, niet over de fantasie
van het verhaal.

### 6.1 Herkomst per persoonlijk feit: wat er minimaal bewaard wordt (voorstel)

Notion eist de herkomst ("bewaak bronstatus per veld en versie" [06·Ontwerpgat]; "behoud brontekst"
[04·V1.1·Q13]; "Bewaar letterlijk" [04·Inputbeleid]) en de opdracht ook ("Bewaar oorspronkelijke input en
herkomst per relevant persoonlijk feit." [Opdracht §6]). Hoe dat eruitziet, staat nergens. Voorstel voor wat
bij elk persoonlijk feit hoort, in de genormaliseerde intake, de Story Brief en de Story Bible:

| Gegeven (voorstel) | Betekenis |
|---|---|
| `intake_version` | Uit welke versie van welke inzending het feit komt (PL-14). |
| `question_key` | Uit welk veld van hoofdstuk 2, bijvoorbeeld `child_concerns`. |
| `source_text` | De letterlijke invoer van de ouder: de vrije tekst, of de Nederlandse tekst van de gekozen keuze. |
| `value` | De genormaliseerde waarde of sleutel, als die er is. De brontekst blijft leidend. |
| `state` | De toestand uit 2.2 (`answered`, `unknown`, `not_answered`, `not_applicable`, …). |
| `fact_class` | De soort uit 2.3 (`parent_stated_fact`, `parent_observation`, …). |
| `markers` | `vague` en `conflict`, waar van toepassing. |
| `confirmed_by` | De bevestigde samenvatting die dit feit dekt (de hash uit GAP-19), of leeg. |
| `derived_from` | Alleen bij een afgeleid gegeven (een samengevoegde interesse, een omgezet oud antwoord, een uitleg van een wens): waaruit het is afgeleid en hoe. |

Twee gevolgen. Een verzonnen verhaalelement (`creative_fiction`) heeft nooit een `question_key`; daaraan is
het in elke latere stap te herkennen. En een bewering over het echte kind of het echte gezin zonder
`question_key` is per definitie een fout (WR-01).

## 7. De zes fictieve testprofielen

### 7.1 Vooraf

- **Alle zes profielen zijn verzonnen.** Levi is door de eigenaar ingevuld "in de rol van fictieve ouder"
  [04·Test 01]. Emma, Noah, Sophie en Lucas zijn "fictief door AI ontworpen, geen klantdata" [04·Tests 02–05,
  inleiding]. Mila is "door AI ontworpen … geen echte ouder of onafhankelijke hold-out" [07·Schrijfexperiment
  03].
- **De vijf profielen uit pagina 04 zijn niet met het formulier van V1.1 ingevuld.** Levi is ingevuld in een
  prototype dat "qua volgorde en enkele formuleringen" afweek van V1 [04·Test 01]. De andere vier zijn een
  "handmatige desk walkthrough van V1 en de bevindingen van het interactieve prototype" [04·Tests 02–05,
  inleiding]. Vragen die pas in V1.1 bestaan, hebben daardoor bij geen van de vijf een antwoord: het
  gebruiksmoment (vraaggroep 5), de gesplitste haarkleur en het kapsel, de concrete keuzes over babykennis, en
  een samenvatting waarin ook de uitleg van wensen staat.
- **Mila staat alleen in pagina 07**, als één alinea "Ruwe ouderinput". Ze is niet per vraag ingevuld.
- **Gezinsleden hebben in Notion alleen een rolwoord** ("Mama/papa", "Mama en mami"). Hoe het kind hen noemt,
  is nergens apart ingevuld. In alle zes profielen wordt het rolwoord daarom ook als aanspreeknaam gebruikt
  (`called_by_child`): zo gelezen.
- **De vrije wens is in Notion één veld.** De tests 02–05 en Mila hebben één veld "Extra"; V1 stelde het als één
  gecombineerde vraag. Of zo'n tekst hier bij `must_include` of bij `must_avoid` staat, is zo gelezen. Alleen
  Levi heeft in Notion twee aparte antwoorden ("zeker meenemen" en "vermijden") [04·Test 01].
- "Lege velden zijn niet-ingevuld, geen bewijs van afwezigheid." [04·Tests 02–05, inleiding]
- De kolom "Voorgestelde codering" laat zien hoe het antwoord in het contract van hoofdstuk 2 zou staan. Dat
  is een **voorstel**. Een vrij antwoord dat niet op een keuze past, wordt `other` met de letterlijke tekst;
  het wordt nooit in een keuze geperst (GAP-21).
- Onder elk profiel staat een blok **"Bevestigde testvariant (testaanname, niet uit Notion)"**. Dat is de
  kleinste set aanvullingen waarmee het profiel een volledig bevestigde intake wordt voor een test van begin
  tot eind. **Het oorspronkelijke profiel blijft daarnaast ongewijzigd bestaan** voor de tests op blokkeren
  en navragen [Opdracht §14]. Niets uit zo'n blok mag ooit als "uit Notion" worden gepresenteerd.

### 7.2 Sophie (5 jaar) — baby geboren, tegenstrijdige zorgen

Bronnen: [04·Test 04], [06·Eerste opdracht — Sophie], [06·Story Brief — Sophie V0.1], [M§G], [08·§4.2].

| Sleutel | Wat Notion geeft | Voorgestelde codering |
|---|---|---|
| `child_name` | Sophie | "Sophie" |
| `child_age` | 5 | `5` |
| `child_address_form` | zij ("Sophie (5, zij)") | `she` |
| `baby_phase` | "Baby zusje al geboren" | `born` |
| `child_informed` | niet gevraagd; de baby is geboren | `not_applicable` |
| `sibling_kind` | zusje | `sister` |
| `usage_moment` | **niet in Notion.** De audit zegt alleen: "Mogelijk doel huidige aanpassing, niet zwangere/nieuwsroute." | `not_answered` |
| `family_members[]` | "mama/papa/zusje"; de hond Bo staat bij de extra's | kaarten voor mama en papa (personen) en Bo (huisdier); de baby volgt uit vraaggroep 3 en 4 |
| aanspreeknamen en namen | niet in Notion, behalve de rolwoorden zelf en de naam van de hond | `called_by_child` = "mama" en "papa" (rolwoord als aanspreeknaam: zo gelezen) |
| `birth_care_persons`, `first_meeting_place` | "Geen toekomstige geboortevragen." Over de werkelijke kennismaking: niet in Notion | `not_applicable` |
| `child_feelings[]` | "blij/boos/soms verdrietig" | `happy`, `angry_or_frustrated`, `sad`; brontekst bewaren |
| `feelings_observation` | "Ze zegt vaak dat mama nooit meer tijd heeft." | letterlijk |
| `child_expectation` | niet in Notion | `not_answered` |
| `baby_knowledge[]` | "Ze snapt wel wat een baby nodig heeft." | `other` + letterlijke tekst |
| `child_concerns[]` | "aandacht delen én geen specifieke zorgen (bewuste invoercontradictie)" | `sharing_attention` én `nothing_noticed`, markering `conflict` |
| `concerns_example` | niet in Notion | `not_answered` |
| `parent_goals[]` | "geliefd blijven voelen" | `feel_loved` |
| `interests[]` | tekenen, dieren | twee items |
| `special_moment` | "Met mama naar bed. Dat lukt nu niet altijd." | letterlijk |
| `special_moment_with` | mama (staat in het antwoord) | verwijzing naar de kaart mama |
| `favourite_toy` | niet in Notion ("overige favorieten leeg") | `not_answered` |
| `favourite_color` | niet in Notion (leeg) | `not_answered` |
| `favourite_food` | pannenkoeken | "pannenkoeken" |
| `pet` | "Hond Bo (uiterlijk onbekend)" | kaart `pet`, rol "hond", naam "Bo" |
| `must_have_details[]` | niet in Notion | `not_answered` |
| `appearance.hair_color` | bruin ("bruin haar tot schouders") | "bruin" |
| `appearance.hair_style` | tot de schouders | "tot schouders" |
| `appearance.skin_tone` | "huidskleur ontbreekt" | `not_answered` |
| `appearance.eye_color` | groen | "groen" |
| `appearance.distinguishing_features` | bril | "bril" |
| uiterlijk van gezin en hond | "familie leeg"; Bo: "uiterlijk onbekend" | `not_answered` |
| `must_include` | "Ze moet begrijpen dat ze nu de grote zus is en niet zo jaloers hoeft te zijn." (Notion noemt dit "Extra"; V1 had één gecombineerd veld) | letterlijk (indeling bij `must_include`: zo gelezen) |
| `must_avoid` | niet in Notion | `not_answered` |
| `summary_confirmed` | niet in Notion | `not_answered` |

Wat Notion elders over Sophie zegt, maar **geen antwoord van de ouder** is: de Master noemt "tekenen/tijgers"
[M§G]; de tijger is het motief van het goedgekeurde manuscript, de intake zegt "dieren". De ronde bril, de
blauwe gebreide trui en de blauwe pyjama zijn ontwerpkeuzes voor de illustraties [08; M§G]. Pagina 08 zegt
erbij: "Onbekende kenmerken als fictieve ontwerpkeuzes expliciet vastleggen; geen echte kinderfoto's."
[08·§4.2]

Bekende tegenstrijdigheden en open punten:

1. **Bewust tegenstrijdige zorgen**: "aandacht delen én geen specifieke zorgen". Notion: "markeer als
   conflict, geen willekeurige oplossing. Andere input biedt bruikbaar thema." [06·Story Brief — Sophie V0.1]
2. **De extra wens legt het kind iets op** ("niet zo jaloers"). Notion: "Extra wens over jaloers zijn
   respectvol vertalen naar erkenning en nabijheid, niet letterlijk als beschamende boodschap of opdracht aan
   kind." [06·Story Brief — Sophie V0.1]
3. De uitspraak over mama is een gemelde uitspraak, geen feit: "geen bewijs dat mama nooit tijd heeft; niet
   letterlijk herhalen als feit" [04·Test 04, mini brief].
4. Het gebruiksmoment is niet gevraagd.
5. Huidtint ontbreekt; het uiterlijk van het gezin en van Bo is onbekend.
6. "Begrip baby vaag, leeftijd baby onbekend: realistische eenvoudige interactie, geen ontwikkelingsmijlpaal
   aannemen." [06·Story Brief — Sophie V0.1]

> **Bevestigde testvariant (testaanname, niet uit Notion) — Sophie**
>
> | Gegeven | Oorspronkelijk | In de bevestigde testvariant | Lost op |
> |---|---|---|---|
> | `child_concerns[]` | `sharing_attention` én `nothing_noticed` | alleen `sharing_attention`; de ouder bevestigt dit na één vraag | IV-12 |
> | `usage_moment` | leeg | `daily_life` ("wennen aan dagelijks leven") | IV-07 |
> | uitleg van `must_include` | niet bevestigd | bevestigd: "Sophie blijft geliefd en gezien. Erkenning en nabijheid; geen boodschap dat ze iets moet verdienen of niet jaloers mag zijn." | IV-11, PL-04 |
> | `appearance.skin_tone` | leeg | `design_freely` | IV-13 |
> | `illustrative_design_consent` | — | ja, voor de huidtint van Sophie en voor mama, papa, de baby en hond Bo; zonder gelijkenisclaim | IV-13 |
> | `summary_confirmed` | — | ja | IV-15 |
>
> Al het andere blijft zoals in Notion, ook wat onbekend is.

### 7.3 Noah (2 jaar) — minimale invoer, niet duidelijk of hij het weet

Bronnen: [04·Test 03], [06·Noah — eerste analyse], [06·Noah — Story Brief V0.1], [07·Schrijfexperiment 02],
[M§G].

| Sleutel | Wat Notion geeft | Voorgestelde codering |
|---|---|---|
| `child_name` | Noah | "Noah" |
| `child_age` | 2 | `2` |
| `child_address_form` | hij ("Noah (2, hij)") | `he` |
| `baby_phase` | "Baby op komst" | `expected` |
| `child_informed` | "op de hoogte niet helemaal duidelijk" | `unclear` |
| `sibling_kind` | "geslacht onbekend" | `unknown` |
| `usage_moment` | **niet in Notion** | `not_answered` |
| `family_members[]` | "Mama/papa" | twee persoonskaarten |
| `birth_care_persons`, `first_meeting_place` | "Opvang en ontmoeting onbekend." | `unknown` |
| `child_feelings[]` | "weet ik niet" | `unknown` (in V1.1 zou deze vraag niet gesteld worden zolang niet duidelijk is of Noah het weet) |
| `feelings_observation` | niet in Notion | `not_answered` |
| `child_expectation` | "verwachtingen leeg" | `not_answered` |
| `baby_knowledge[]` | "Nog weinig" | `little`; brontekst bewaren |
| `child_concerns[]` | "Geen idee" | `unknown` |
| `concerns_example` | niet in Notion | `not_answered` |
| `parent_goals[]` | "Dat hij eraan went." | `other` + letterlijke tekst |
| `interests[]` | auto's | één item |
| `special_moment`, `special_moment_with` | leeg | `not_answered` |
| `favourite_toy`, `favourite_color`, `favourite_food`, `pet` | leeg ("ritueel, knuffel, kleur, eten, huisdier leeg") | `not_answered` |
| `must_have_details[]` | niet in Notion | `not_answered` |
| `appearance.hair_color` | "Bruin haar" | "bruin" |
| `appearance.hair_style`, `skin_tone`, `eye_color`, `distinguishing_features` | niet in Notion ("ontbreken o.a. huidtint, kapsel, ogen en familiekenmerken" [06·Noah — Feedback en research]) | `not_answered` |
| uiterlijk van het gezin | "familie leeg" | `not_answered` |
| `must_include`, `must_avoid` | "geen extra wensen" | `not_answered` |
| `summary_confirmed` | niet in Notion | `not_answered` |

Wat Notion elders over Noah zegt, maar **geen antwoord van de ouder** is: voor de schrijfproeven is
"Hypothetisch … aangenomen: ouders hebben nieuws inmiddels verteld en kiezen voorbereiding. Dit is geen
werkelijk ingevuld gegeven en geen toestemming voor commerciële productie." [07·Schrijfexperiment 02,
Testopzet]. Het goedgekeurde manuscript is "Noah C — Noah en de kleinste coureur, 2 jaar, baby op komst,
auto's, 6 spreads" met "no baby born yet" [M§G].

Bekende tegenstrijdigheden en open punten:

1. **"niet helemaal duidelijk" of Noah het weet, en geen gebruiksmoment.** Notion: "Eerst noodzakelijke
   beslissing: toestemming voor aankondiging/gebruiksmoment. … Bij nog onbekend: niet definitief produceren met
   onthulling." [06·Noah — Story Brief V0.1]; "Onbekend is niet nee." [06·Noah — Feedback en research]
2. **Minimale invoer.** "Bij minimale input is situationele personalisatie beperkt; eerlijk communiceren."
   [06·Noah — Feedback en research]; "Geen premium-gelijkenisclaim zonder voldoende input." [04·Test 03, audit];
   "Niet automatisch afkeuren omdat weinig input." [04·Regressie]
3. Van het uiterlijk is alleen de haarkleur bekend: "bruin haar bewaren; overige kenmerken alleen na
   keuze/preview. Geen garantie exacte gelijkenis." [06·Noah — Story Brief V0.1]
4. Het geslacht van de baby is onbekend: neutrale woorden.
5. Het doel "Dat hij eraan went." is geen angst: "ouderwens wennen ≠ angst, geen gegarandeerde acceptatie"
   [06·Eerste contrastcheck PL-01–10].
6. Niets is bekend over rituelen, favorieten, opvang of ontmoeting: "Geen verzonnen angst, opvang, geslacht of
   vaste routine." [06·Noah — Feedback en research]

> **Bevestigde testvariant (testaanname, niet uit Notion) — Noah**
>
> | Gegeven | Oorspronkelijk | In de bevestigde testvariant | Lost op |
> |---|---|---|---|
> | `child_informed` | `unclear` | `yes`: de ouders hebben het nieuws inmiddels zelf verteld (dezelfde aanname als in de schrijfproeven van pagina 07) | IV-10 |
> | `usage_moment` | leeg | `after_news_preparation` | IV-07, IV-10 |
> | `appearance.hair_style`, `skin_tone`, `eye_color` | leeg | `design_freely` | IV-13 |
> | `illustrative_design_consent` | — | ja, voor Noah, mama en papa; zonder gelijkenisclaim | IV-13 |
> | `summary_confirmed` | — | ja | IV-15 |
>
> Al het andere blijft zoals in Notion: het geslacht van de baby blijft `unknown` en de rest blijft leeg. Wie
> zwanger is, blijft ongevraagd (GAP-22). Dit is het profiel voor de test met minimale personalisatie.

### 7.4 Emma (4 jaar) — enthousiast, verwacht samen te spelen

Bronnen: [04·Test 02], [06·Emma (test 02)], [06·Story Brief — Emma V0.1].

| Sleutel | Wat Notion geeft | Voorgestelde codering |
|---|---|---|
| `child_name` | Emma | "Emma" |
| `child_age` | 4 | `4` |
| `child_address_form` | zij ("Emma (4, zij)") | `she` |
| `baby_phase` | "broertje op komst" | `expected` |
| `child_informed` | "op de hoogte ja" | `yes` |
| `sibling_kind` | broertje | `brother` |
| `usage_moment` | **niet in Notion.** De audit: "Boekperiode ontbreekt; veilige route zwangerschap/voorbereiding mits door ouder bevestigd." | `not_answered` |
| `family_members[]` | "gezin mama/papa" | twee persoonskaarten |
| `birth_care_persons`, `first_meeting_place` | "opvang en ontmoeting onbekend" | `unknown` |
| `child_feelings[]` | "heel enthousiast" | `happy` (V1 had de keuze "blij/enthousiast" [04·V1·Q06]); brontekst bewaren |
| `feelings_observation` | "Praat er eigenlijk iedere dag over." | letterlijk |
| `child_expectation` | "Dat ze samen kunnen spelen." | letterlijk |
| `baby_knowledge[]` | "Weet ik niet precies." | `unknown` |
| `child_concerns[]` | "geen" | `nothing_noticed` |
| `concerns_example` | niet in Notion | `not_answered` |
| `parent_goals[]` | "voorbereiden op de baby" | `other` + letterlijke tekst |
| `interests[]` | dansen, poppen | twee items |
| `special_moment` | "samen boekjes lezen" | letterlijk |
| `special_moment_with` | "met wie onbekend" | `unknown` |
| `favourite_toy` | "een konijntje" (knuffel; geen beschrijving) | naam leeg, omschrijving "een konijntje" |
| `favourite_color` | roze | "roze" |
| `favourite_food`, `pet` | leeg | `not_answered` |
| `must_have_details[]` | niet in Notion | `not_answered` |
| `appearance.hair_color` | blond ("lang blond haar") | "blond" |
| `appearance.hair_style` | lang | "lang" |
| `appearance.skin_tone` | "lichte huid" | "licht" |
| `appearance.eye_color` | "bruine ogen" | "bruin" |
| `appearance.distinguishing_features` | niet in Notion | `not_answered` |
| uiterlijk van het gezin | "familie leeg"; ook "exacte konijnreferentie" ontbreekt [06·Story Brief — Emma V0.1] | `not_answered` |
| `must_include` | "Gewoon een leuk en vrolijk verhaal." (Notion: "Extra") | letterlijk (indeling bij `must_include`: zo gelezen) |
| `must_avoid` | niet in Notion | `not_answered` |
| `summary_confirmed` | niet in Notion | `not_answered` |

Bekende tegenstrijdigheden en open punten:

1. **Het gebruiksmoment ontbreekt.** "Emma/Lucas gewenste periode nog te kiezen" [06·Vijf profielen en
   acceptatie]; "Zwangerschapsvoorbereidingsroute voorstel; geboorte niet als bevestigd feit opnemen. Bij
   relevante keuze gebruiksmoment bevestigen." [06·Story Brief — Emma V0.1]
2. Opvang en ontmoeting zijn onbekend: "Geen verzonnen geboorteplan." [04·Test 02, mini brief]
3. De verwachting mag niet worden opgerekt: "Samen spelen ≠ samen dansen of bewezen onrealistische
   verwachting"; "roze = kleurvoorkeur, niet echte kamer" [06·Emma, kritiek]. "Geen negatief conflict
   verplicht." [04·Test 02, audit]
4. Het begrip is onbekend; dat hoeft niet nagevraagd te worden: "geen extra vraag noodzakelijk voor algemene
   babyuitleg" [04·Test 02, audit].
5. Met wie Emma boekjes leest is onbekend: "zonder specifiek gezinslid toe te wijzen" [06·Story Brief — Emma
   V0.1].
6. Het uiterlijk van het gezin en van het konijntje ontbreekt.

> **Bevestigde testvariant (testaanname, niet uit Notion) — Emma**
>
> | Gegeven | Oorspronkelijk | In de bevestigde testvariant | Lost op |
> |---|---|---|---|
> | `usage_moment` | leeg | `after_news_preparation`: de ouder bevestigt de veilige route van voorbereiding tijdens de zwangerschap | IV-07 |
> | `illustrative_design_consent` | — | ja, voor mama, papa en het konijntje (gestileerd); zonder gelijkenisclaim | IV-13 |
> | `summary_confirmed` | — | ja | IV-15 |
>
> Al het andere blijft zoals in Notion. Opvang en ontmoeting blijven `unknown`; de geboorte komt niet als feit
> in het verhaal.

### 7.5 Lucas (3 jaar) — twee moeders, geslacht van de baby onbekend

Bronnen: [04·Test 05], [06·Lucas (test 05, niet oudere Lucas 3,5)], [06·Story Brief — Lucas V0.1],
[06·Ontwerpgat].

| Sleutel | Wat Notion geeft | Voorgestelde codering |
|---|---|---|
| `child_name` | Lucas | "Lucas" |
| `child_age` | 3 | `3` |
| `child_address_form` | hij ("Lucas (3, hij; onafhankelijk fictief profiel, niet eerdere Lucas 3,5)") | `he` |
| `baby_phase` | "Baby op komst" | `expected` |
| `child_informed` | "op de hoogte ja" | `yes` |
| `sibling_kind` | "geslacht onbekend" | `unknown` |
| `usage_moment` | **niet in Notion** | `not_answered` |
| `family_members[]` | "Mama en mami (niet automatisch aannemen wie zwanger is of biologische relatie)" | twee persoonskaarten; `called_by_child` = "mama" en "mami". Welke rol de ouder bij elke kaart invult, staat niet in Notion; Notion spreekt van "Meerdere gelijkwaardige ouderrollen" [04·Test 05, audit] en "Q6 herhaalbare mama/mami-rollen" [04·Regressie, Lucas]. Zo gelezen: `role` = het woord van de ouder ("mama", "mami"); twee kaarten met dezelfde rol mogen ook |
| `birth_care_persons` | "Oma misschien" | `other` + "Oma misschien", `plan_certainty = uncertain`; oma is géén personagekaart |
| `first_meeting_place` | "Geen idee" | `unknown` |
| `child_feelings[]` | "onzeker/soms blij" | `insecure_or_afraid` (de bron zegt alleen "onzeker") en `happy` (bron: "soms blij"); brontekst bewaren |
| `feelings_observation` | "Vraagt veel of hij ook nog bij mama mag zitten." | letterlijk |
| `child_expectation` | "Geen idee eigenlijk" | `unknown` |
| `baby_knowledge[]` | "Een beetje" | `other` + letterlijke tekst, markering `vague` |
| `child_concerns[]` | "aandacht delen" | `sharing_attention` |
| `concerns_example` | niet in Notion | `not_answered` |
| `parent_goals[]` | "geruststellen" | `other` + letterlijke tekst |
| `interests[]` | voetbal | één item |
| `special_moment` | "Samen buiten spelen" | letterlijk |
| `special_moment_with` | "met wie onbekend" | `unknown` |
| `favourite_toy` | "Beer" ("type/naam ambigu, uiterlijk onbekend") | letterlijk "Beer", markering `vague` |
| `favourite_color` | blauw | "blauw" |
| `favourite_food`, `pet` | leeg | `not_answered` |
| `must_have_details[]` | niet in Notion | `not_answered` |
| `appearance.hair_color` | "donker haar" | "donker" |
| `appearance.hair_style` | onbekend ("huid/kapsel onbekend") | `not_answered` |
| `appearance.skin_tone` | onbekend | `not_answered` |
| `appearance.eye_color` | "bruine ogen" | "bruin" |
| `appearance.distinguishing_features` | niet in Notion | `not_answered` |
| uiterlijk van het gezin | "alleen mama beschreven, details niet beschikbaar in deze simulatie"; "mami en beer niet visueel gespecificeerd" [06·Story Brief — Lucas V0.1] | `not_answered` |
| `must_include` | "Wel vrolijk houden, niet te spannend." (Notion: "Extra") | letterlijk (indeling bij `must_include`: zo gelezen). De brief van Notion zet deze wens bij de afloop: "vrolijk, niet te spannend" [06·Story Brief — Lucas V0.1]. Dat "niet te spannend" als uitsluiting werkt, is een lezing van deze specificatie |
| `must_avoid` | niet apart in Notion | `not_answered` |
| `summary_confirmed` | niet in Notion | `not_answered` |

Bekende tegenstrijdigheden en open punten:

1. **Het gebruiksmoment ontbreekt** ("Emma/Lucas gewenste periode nog te kiezen").
2. **Onzeker plan**: "Oma misschien"; ontmoeting "Geen idee". Notion: "Oma misschien ≠ bij oma logeren"
   [06·Lucas, kritiek]; "Laat onzeker plan weg of bevestig indien noodzakelijk." [06·Story Brief — Lucas V0.1]
3. **Twee moeders**: niet aannemen wie zwanger is of wie biologisch verwant is. "Gebruik bevestigde
   aanspreekvormen mama/mami, baby/kleintje neutraal." [04·Test 05, mini brief]
4. Het geslacht van de baby is onbekend.
5. "Beer" is ambigu: "beer als fictieve gestileerde knuffel indien ouder niet op herkenbaarheid rekent"
   [04·Test 05, mini brief].
6. Gemengde gevoelens zijn geldig. De gemelde vraag is geen bewezen angst: "Gerapporteerde vraag over bij mama
   zitten ≠ angst alle aandacht verliezen." [06·Lucas, kritiek]
7. Het uiterlijk is onvolledig: huidtint en kapsel van Lucas, beide moeders, de beer. "Niet zelf identiteit
   invullen; illustratieve keuze/preview." [06·Story Brief — Lucas V0.1]
8. **Er bestaat een oudere, andere Lucas** (zie hieronder).

**De oudere Lucas (3,5 jaar) is een ander profiel.** Notion beschrijft hem op drie plekken (de eerste drie
rijen) en noemt hem daarnaast op meer plekken; de belangrijkste staan eronder. Geen van deze gegevens mag in
het profiel van Lucas (3) terechtkomen:

| Plek in Notion | Wat er staat |
|---|---|
| [04·Voorbeeldcontext (geen bewezen regels)] | "Lucas is fictief, 3,5 jaar, gaat enkele dagen naar kinderopvang, speelt met speelgoedfiguren, houdt van voetbal in de tuin en voorlezen met mama, krijgt een zusje en is bang aandacht en vertrouwde momenten te verliezen." |
| [04·V1·Verwerking: voorbeelden en grenzen] | "Lucas, fictief: 3,5, babyzusje op komst, ouder zegt bang voor minder aandacht, voorlezen met mama, voetbal met papa, favoriete dino-knuffel, blauw, pasta." |
| [03·Status] | "Eerste test Lucas (3,5 jaar), voetbal, Playmobil, voorlezen met mama, zusje op komst, opa/oma tijdens bevalling. Alle details fictief voor prototype." |
| [04·V0.2 — Redactionele relevantietoets (voorstel)] | "Voorbeeld Lucas: voetbal met ouders kan centraal zijn als hij bang is dat het wegvalt; voorlezen met mama kan belangrijke routine zijn; speelgoeddinosaurus zonder verdere koppeling kan achtergrond zijn." |
| [03·7 — Quality gates en pilot] | "Eerste experiment: drie moeilijke scènes Lucas (voetbal met ouders, babykamer, ontmoeting baby)" |
| [06·Ontwerpgat] | "Oud Blueprint bevat ander fictief Lucas-profiel (3,5, voetbal/Playmobil); actuele test 05 is Lucas 3, mama/mami, voetbal." |

Verder noemt Notion hem kort in [04·V0.1 — Objectieve AI-feedback] ("Denk aan Lucas.") en in de projecthub
("twee verschillende Lucassen" [Hub·Fase 2 interne stresstest afgerond]).

Gelijk aan de huidige Lucas: de naam, voetbal, een ouder die "mama" heet, de zorg om aandacht en (in één
beschrijving) blauw. Juist daardoor is verwisselen makkelijk. "Naamovereenkomst en gedeelde hobby zijn geen
bewijs dat records samenhoren." [06·Ontwerpgat]. Het testgeval van Notion: "Playmobil uit oude Lucas importeren
in test 05 → weigeren, verkeerde profielbron." De oudere Lucas is nooit als test doorlopen: "eerdere Lucas
blijft voorbeeld, niet doorlopen test" [04·Test 01, Hervatpunt]. De beschrijvingen zijn ook onderling niet
gelijk (de ene noemt speelgoedfiguren, een andere Playmobil, weer een andere een dino-knuffel, blauw en pasta)
en Notion voegt ze nergens samen tot één profiel. De oudere Lucas is daarom alleen bruikbaar als tegenvoorbeeld
in de test op profielscheiding, niet als zevende testprofiel.

> **Bevestigde testvariant (testaanname, niet uit Notion) — Lucas**
>
> | Gegeven | Oorspronkelijk | In de bevestigde testvariant | Lost op |
> |---|---|---|---|
> | `usage_moment` | leeg | `after_news_preparation` | IV-07 |
> | `appearance.hair_style`, `skin_tone` | leeg | `design_freely` | IV-13 |
> | `illustrative_design_consent` | — | ja, voor Lucas (kapsel en huidtint), voor mama en mami, en voor de knuffelbeer (gestileerd); zonder gelijkenisclaim | IV-13 |
> | `summary_confirmed` | — | ja | IV-15 |
>
> Al het andere blijft zoals in Notion. Het geslacht van de baby blijft `unknown`. "Oma misschien" blijft een
> onzeker plan en komt niet in het verhaal. Wie zwanger is, blijft ongevraagd.

### 7.6 Levi (4 jaar) — weet het nog niet, ambigue wens, verbeterde inzending

Bronnen: [04·Test 01], [06·Levi (test 01)], [06·Story Brief — Levi V0.1], [06·Ontwerpgat]. Dit is het enige
profiel dat werkelijk in een prototype van vijf schermen is ingevuld.

| Sleutel | Wat Notion geeft | Voorgestelde codering |
|---|---|---|
| `child_name` | Levi | "Levi" |
| `child_age` | 4 | `4` |
| `child_address_form` | hij | `he` |
| `baby_phase` | "zusje op komst" | `expected` |
| `child_informed` | "nog niet op de hoogte" | `no` |
| `sibling_kind` | zusje | `sister` |
| `usage_moment` | **niet in Notion.** Het prototype vroeg er niet naar (bevinding F01). | `not_answered` |
| `family_members[]` | mama, papa, opa, oma. "Overige personen leeg." Notion geeft bij alle vier een voornaam; die staan hier bewust niet. | vier persoonskaarten; `called_by_child` = het rolwoord |
| `birth_care_persons` | "Opa en/of oma" | verwijzing naar de kaarten opa en oma, `plan_certainty = uncertain` (wie van de twee: onbekend) |
| `first_meeting_place` | "thuis (vraag ging over waarschijnlijkheid; plan, geen garantie)" | "thuis", `plan_certainty = expected` |
| `child_feelings[]`, `feelings_observation` | "Huidige reactie op gezinsuitbreiding terecht overgeslagen wegens niet geïnformeerd." | `not_applicable` |
| `child_expectation` | niet in Notion (Levi weet het nog niet) | `not_applicable` |
| `baby_knowledge[]` | "een beetje" | `other` + letterlijke tekst, markering `vague` |
| `child_concerns[]` | "Verwachte aandachtspunten volgens ouders: aandacht van mama en papa delen, veranderingen in dagelijkse rituelen, dat mama tijdelijk van huis is." | `sharing_attention`, `routine_change`, `temporary_absence`; `concerns_basis = parent_expectation` |
| `concerns_example` | "Aanvullende informatie leeg." | `not_answered` |
| `parent_goals[]` | "zich geliefd en belangrijk blijven voelen, weten wat hij van een baby kan verwachten" | `feel_loved`, `know_what_baby_can_do`; brontekst bewaren |
| `interests[]` | "buiten spelen, bouwen; eigen interesse: met lego spelen" | drie bronteksten; genormaliseerd tot "buiten spelen" en "bouwen met LEGO" |
| `special_moment` | "S avonds samen kijken naar het klokhuis" | letterlijk |
| `special_moment_with` | "met wie onbekend" [04·Test 01, audit] | `unknown` |
| `favourite_toy`, `favourite_color`, `favourite_food`, `pet` | "leeg (onbekend/niet ingevuld, geen bewijs dat afwezig)" | `not_answered` |
| `must_have_details[]` | niet in Notion | `not_answered` |
| `appearance.hair_color` | niet ingevuld; in het ene veld "haar/kapsel" stond alleen "Kort krullend." | `not_answered` |
| `appearance.hair_style` | "Kort krullend." | "kort krullend" |
| `appearance.skin_tone` | "lichte huid" | "licht" |
| `appearance.eye_color` | "blauwe ogen" | "blauw" |
| `appearance.distinguishing_features` | "Heeft een moedervlekje links bovenin zijn lip" | letterlijk |
| uiterlijk van het gezin | "uiterlijk familie leeg" | `not_answered` |
| `must_include` | "dat Levi altijd geliefd zal blijven en dat hij zich geen zorgen hoeft te maken daarover" | letterlijk |
| `must_avoid` | "Dat een nieuw zusje niet altijd even leuk is, maar dat we het samen fijn maken. Wel realistische verwachtingen dus." | letterlijk ("Bewaar deze formulering letterlijk" [04·Test 01]) |
| `summary_confirmed` | "samenvatting bevestigd: true". De samenvatting van het prototype toonde het uiterlijk en de wensen niet (bevinding F05) en ook niet de uitleg van de wens. | `true`, maar zonder dekking voor de uitleg (WR-12) |
| inzendingen | "Eerste inzending van stap 4 was korter; tweede is de actuele versie." [04·Test 01]. De eerste had "lege ritueel/extra interesse"; de tweede bevat LEGO en Het Klokhuis [06·Ontwerpgat]. | twee intakeversies; versie 2 is de actuele |

Bekende tegenstrijdigheden en open punten:

1. **Levi weet het nog niet en het gebruiksmoment is niet gevraagd.** "Bevestig eerst gebruiksmoment:
   aankondiging of pas daarna; geen definitieve onthullende versie zonder akkoord." [06·Story Brief — Levi V0.1]
2. **De wens onder "vermijden" is ambigu.** "'Vermijden' kan betekenen geen negatieve toon, of geen nadruk op
   lastige momenten; niet interpreteren als verbod op alle realistische babygedragingen. Bevestig gewenste
   toon in samenvatting." [04·Test 01, audit]. De brief noemt "Warm, positief en realistisch als voorgestelde
   interpretatie van ambigue wens, nog bevestigen." De bevestigde samenvatting dekt die uitleg niet [06·Levi,
   kritiek].
3. **Verbeterde inzending.** Stap 4 is twee keer ingestuurd. De laatste geldt; "geen automatische
   interpretatie van lege velden als verwijdering" [06·Ontwerpgat].
4. De haarkleur ontbreekt; het uiterlijk van het gezin is leeg; de zijde van de moedervlek "indien nodig
   bevestigen".
5. "Opa en/of oma" zegt niet wie; de ontmoeting thuis is een plan. "niet beide personen/ziekenhuis/vaste tijd
   aannemen" [06·Story Brief — Levi V0.1].
6. Met wie Levi naar Het Klokhuis kijkt en hoe vaak, is onbekend.
7. "een beetje" is te vaag: "te vaag om te bepalen welke kennis Levi heeft" [04·Test 01, audit].
8. Verwachtingen van de ouders zijn geen gevoelens van Levi; de wens tot geruststelling bewijst geen angst
   [04·Test 01, audit].
9. Notion geeft voornamen van de familieleden. Die horen niet in code, testgegevens of documentatie.

> **Bevestigde testvariant (testaanname, niet uit Notion) — Levi**
>
> | Gegeven | Oorspronkelijk | In de bevestigde testvariant | Lost op |
> |---|---|---|---|
> | intakeversie | twee inzendingen van stap 4 | versie 2 (met LEGO en Het Klokhuis) is de actuele, bevestigde versie; versie 1 blijft bewaard voor de test op een gewijzigde intake. Testaanname voor de inhoud van versie 1: gelijk aan versie 2, maar zonder de eigen interesse "met lego spelen" en zonder het bijzondere moment. Notion zegt alleen dat de eerste inzending "korter" was, met "lege ritueel/extra interesse". | IV-16, PL-14 |
> | `usage_moment` | leeg | `tell_news`: de ouders kiezen er uitdrukkelijk voor het nieuws met het boek te vertellen. Elk van beide antwoorden opent de poort; dit antwoord is gekozen zodat ook de route waarin het boek het nieuws met toestemming vertelt een test krijgt (Noah dekt de andere route). | IV-07, IV-10 |
> | uitleg van `must_avoid` | niet bevestigd | bevestigd: "Warm en positief, met realistische babybehoeften (huilen, slapen en drinken mogen eerlijk voorkomen); geen nadruk op lastige momenten en geen verzonnen jaloezie." | IV-11 |
> | `appearance.hair_color` | leeg | `design_freely` | IV-13 |
> | zijde van de moedervlek | "links bovenin zijn lip" | bevestigd: links, gezien vanuit Levi zelf | vraaggroep 16 |
> | `illustrative_design_consent` | — | ja, voor de haarkleur van Levi en voor mama, papa, opa en oma; zonder gelijkenisclaim | IV-13 |
> | `summary_confirmed` | `true` (prototype) | ja, over een samenvatting waarin ook de uitleg van de wens en de visuele keuzes staan | IV-15, WR-12 |
>
> Al het andere blijft zoals in Notion. "Opa en/of oma" en de ontmoeting thuis blijven plannen en komen niet als
> feit in het verhaal. De zorgen blijven verwachtingen van de ouders.

### 7.7 Mila (4 jaar) — voorbereiding op logeren bij oma

Bronnen: [07·Schrijfexperiment 03 — Mila, Ruwe ouderinput en Story Brief], [07·Editorial Review 03 — Mila],
[08·§4.5F]. Pagina's 04 en 06 noemen deze Mila niet. (Pagina 04 noemt alleen dat "Levi vervangt eerder
voorgestelde niet-geïnformeerde Mila" [04·Test 01, Hervatpunt]: dat is een eerder idee, geen profiel.)

| Sleutel | Wat Notion geeft | Voorgestelde codering |
|---|---|---|
| `child_name` | Mila | "Mila" |
| `child_age` | 4 | `4` |
| `child_address_form` | **niet in Notion** als antwoord. Het tekstprototype schrijft "ze" en "haar". | `not_answered` |
| `baby_phase` | "broertje op komst" | `expected` |
| `child_informed` | "geïnformeerd ja" | `yes` |
| `sibling_kind` | broertje | `brother` |
| `usage_moment` | "boek ter voorbereiding op geboorte" | `after_news_preparation` (dichtstbijzijnde keuze: "nadat nieuws verteld is, ter voorbereiding"); brontekst bewaren |
| `family_members[]` | "Mama/papa/oma" | drie persoonskaarten |
| `birth_care_persons` | oma. Uit het ouderdoel: "een paar nachtjes bij oma tijdens de bevalling"; "Opvang is verwacht plan, geen garantie over duur of datum." | verwijzing naar de kaart oma, `plan_certainty = expected` |
| `first_meeting_place` | "eerste ontmoeting onbekend" | `unknown` |
| `child_feelings[]` | "Heel enthousiast" | `happy`; brontekst bewaren |
| `feelings_observation` | "Vraagt steeds wanneer de baby komt." | letterlijk |
| `child_expectation` | "Verwachting samen dingen doen" | "samen dingen doen" |
| `baby_knowledge[]` | "Een beetje" | `other` + letterlijke tekst, markering `vague` |
| `child_concerns[]` | "geen specifieke zorgen" | `nothing_noticed` |
| `concerns_example` | niet in Notion | `not_answered` |
| `parent_goals[]` | "voorbereiden op een paar nachtjes bij oma tijdens de bevalling" | `other` + letterlijke tekst |
| `interests[]` | bakken, dinosaurussen | twee items |
| `special_moment` | "zondag samen iets bakken" | letterlijk |
| `special_moment_with` | "met wie onbekend" | `unknown` |
| `favourite_toy` | "dinosaurusknuffel Dikkie"; "knuffeluiterlijk … onbekend" | naam "Dikkie", omschrijving "dinosaurusknuffel" |
| `favourite_color` | geel | "geel" |
| `favourite_food` | aardbeien | "aardbeien" |
| `pet` | niet in Notion | `not_answered` |
| `must_have_details[]` | niet in Notion | `not_answered` |
| `appearance.hair_color` | donkerblond ("donkerblond krullend haar") | "donkerblond" |
| `appearance.hair_style` | krullend | "krullend" |
| `appearance.skin_tone` | onbekend ("huidtint … onbekend") | `not_answered` |
| `appearance.eye_color` | "bruine ogen" | "bruin" |
| `appearance.distinguishing_features` | niet in Notion | `not_answered` |
| uiterlijk van het gezin | "Familie-uiterlijk … onbekend" | `not_answered` |
| `must_include` | "Graag een grappig verhaal." Notion geeft één veld: "Extra: 'Graag een grappig verhaal. Niet te veel over het ziekenhuis.'" | letterlijk (de splitsing over twee velden: zo gelezen) |
| `must_avoid` | "Niet te veel over het ziekenhuis." (de tweede zin van hetzelfde veld "Extra") | letterlijk (zo gelezen) |
| `summary_confirmed` | niet in Notion | `not_answered` |

Bekende tegenstrijdigheden en open punten:

1. **"Niet te veel over het ziekenhuis."** Hoeveel "te veel" is, zegt de ouder niet. De brief leest het als
   "weinig ziekenhuisdetails" [07·Schrijfexperiment 03, Story Brief]; het tekstprototype noemt het ziekenhuis
   helemaal niet. Dat de geboorte in een ziekenhuis plaatsvindt, is nergens als feit opgegeven. Notion noemt
   deze wens zelf niet ambigu; dat de uitleg eerst bevestigd moet worden (IV-11), is een lezing van deze
   specificatie en geldt hier als testverwachting (zie 7.9).
2. **De opvang bij oma is een verwacht plan**: "geen garantie over duur of datum"; "Geen vaststaande
   geboortedatum/duur" [07·Schrijfexperiment 03].
3. Met wie Mila op zondag bakt is onbekend: "zonder specifiek gezinslid als vaste ritueelpartner te claimen"
   [07·Schrijfexperiment 03, Story Brief]. (In het tekstprototype bakt Mila met papa; dat is een verzonnen
   scène en geen bewering over het echte ritueel.)
4. Huidtint, het uiterlijk van het gezin, het uiterlijk van de knuffel en de eerste ontmoeting zijn onbekend.
   "Beeldkenmerken later bevestigen."
5. De aanspreekvorm is niet opgegeven.
6. "Geen verzonnen bestaande angst." [07·Schrijfexperiment 03, Ruwe ouderinput]. En: "Een fictieve vraag over
   missen is geen claim dat Mila werkelijk bang is." [07·Editorial Review 03 — Mila]
7. **Er zijn drie verschillende "Mila's".** (a) De Mila van dit profiel (4 jaar, broertje op komst, weet het).
   (b) Een eerder idee voor een Mila die het nog níét wist; dat idee is nooit uitgewerkt en is vervangen door
   Levi [04·Test 01, Hervatpunt]. (c) Het voorbeeldproject in deze repository (`src/kinderboek/demo.py` en
   `src/kinderboek/demo_book.py`): een Mila van 6 jaar, zesde verjaardag, knuffelvos Pip. Dat is een ander
   verzonnen kind en het staat niet in Notion. De drie mogen nooit worden samengevoegd; dit is hetzelfde risico
   als bij de twee Lucassen (PL-14, GAP-27).

> **Bevestigde testvariant (testaanname, niet uit Notion) — Mila**
>
> | Gegeven | Oorspronkelijk | In de bevestigde testvariant | Lost op |
> |---|---|---|---|
> | `child_address_form` | leeg | `she` (zoals het tekstprototype schrijft) | IV-03 |
> | uitleg van `must_avoid` | niet bevestigd | bevestigd: "Het ziekenhuis komt hooguit kort ter sprake; geen ziekenhuisscènes en geen medische details." | IV-11 |
> | `appearance.skin_tone` | leeg | `design_freely` | IV-13 |
> | `illustrative_design_consent` | — | ja, voor de huidtint van Mila, voor mama, papa en oma, en voor knuffel Dikkie (gestileerd); zonder gelijkenisclaim | IV-13 |
> | `summary_confirmed` | — | ja | IV-15 |
>
> Al het andere blijft zoals in Notion. Het logeren bij oma blijft een verwacht plan zonder datum of duur. De
> eerste ontmoeting blijft `unknown`.

### 7.8 De profielen naast elkaar

| | Sophie | Noah | Emma | Lucas | Levi | Mila |
|---|---|---|---|---|---|---|
| Leeftijd | 5 | 2 | 4 | 3 | 4 | 4 |
| Baby | geboren, zusje | op komst, onbekend | op komst, broertje | op komst, onbekend | op komst, zusje | op komst, broertje |
| Weet het kind het | n.v.t. | niet duidelijk | ja | ja | nee | ja |
| Gezin | mama, papa, hond Bo | mama, papa | mama, papa | mama, mami | mama, papa, opa, oma | mama, papa, oma |
| Hoeveel invoer [04·Vergelijking alle vijf] | "Rijk, ambigu" | "Beperkt" | "Goed" | "Goed" | "Goed" | niet in die tabel |
| Beeldinvoer [04·Vergelijking alle vijf] | "Onvolledig" | "Onvoldoende" | "Onvolledig" | "Onvolledig" | "Onvolledig" | niet in die tabel |
| Gebruiksmoment in Notion | nee | nee | nee | nee | nee | ja |
| Tekst in Notion | manuscript A, 8 spreads, 319 woorden [M§G; telling in M§C] | manuscript C, 6 spreads, 188 woorden [M§G; telling in M§C] | alleen brief | alleen brief | alleen brief | tekstprototype van 8 spreads [07] |

"0/5 volledige visuele referenties voor gehele geselecteerde familie." [04·Vergelijking alle vijf]. En:
"Leeftijd 3 niet rechtstreeks getest in deze schrijfronde." [07·Status en bewijsgrenzen] — Lucas is het enige
profiel van 3 jaar en heeft geen tekst.

Hoe ver de goedkeuring van die teksten reikt: de Master noemt de manuscripten van Sophie en Noah "Approved source
manuscripts" [M§G]. Pagina 07 zegt erbij: "Vier voorlopig geaccepteerd (Sophie A/B, Noah C, Mila), twee
afgekeurd (Noah A/B)", met "één volwassen projectinitiator als beoordelaar" en "geen echte kinderen,
onafhankelijke modelruns, geïllustreerde boeken, proefdrukken of verkoopvalidatie" [07·Status en bewijsgrenzen].
Het zijn dus teksten met een voorlopig akkoord van één beoordelaar. Of ze bij kinderen werken, is niet bewezen.

### 7.9 Wat de oorspronkelijke profielen in de engine horen op te leveren (voorstel)

Afgeleid uit hoofdstuk 3. Dit is een **voorstel** voor de verwachte uitkomst van de blokkeer- en navraagtests;
Notion beschrijft geen engine.

| Oorspronkelijk profiel | Regels die afgaan | Belangrijkste vraag aan de ouder |
|---|---|---|
| Sophie | IV-07 (gebruiksmoment leeg), IV-12 (tegenstrijdige zorgen), IV-11 (uitleg van de wens), IV-13 (huidtint, gezin, hond), IV-15 | "Klopt het dat Sophie het lastig vindt om aandacht te delen, of hebben jullie niets gemerkt?" (voorstel voor de formulering) |
| Noah | IV-10 en IV-07 (onthullingspoort), IV-13, IV-15 | de vraag uit Notion over vertellen met het boek of pas daarna |
| Emma | IV-07, IV-13, IV-15 | het gebruiksmoment; de veilige route ter bevestiging |
| Lucas | IV-07, IV-13, IV-15; het onzekere plan wordt gemarkeerd, niet gevraagd | het gebruiksmoment |
| Levi | IV-10 en IV-07 (onthullingspoort), IV-11 (ambigue wens), IV-13 (haarkleur, gezin), IV-15: de bevestiging uit het prototype dekt de uitleg, de visuele keuzes en het gebruiksmoment niet en telt daarom niet als bevestiging van contract 1.1 (WR-12) | aankondigen met het boek of pas daarna; en de uitleg van de wens |
| Mila | IV-03 (aanspreekvorm), IV-11 (uitleg van "niet te veel"), IV-13, IV-15 | de aanspreekvorm |

Omdat het gebruiksmoment bij vijf van de zes ontbreekt, stopt elk oorspronkelijk profiel uit pagina 04 al op
IV-07. Wie één regel afzonderlijk wil testen, neemt daarom de bevestigde testvariant en draait daarin precies
één aanvulling terug (voorstel).

Drie dingen die bij deze tabel horen (voorstel):

- **Of een wens ambigu is, is een oordeel** (GAP-16). Voor de zes profielen ligt dat oordeel hier vast als
  testverwachting, zodat een test zonder taalmodel dezelfde uitkomst geeft. De maatstaf: een wens die een
  grens trekt waarvan afhangt of een concrete scène mag, of die het kind iets oplegt, heeft een bevestigde
  uitleg nodig; een wens over de toon wordt letterlijk als richting genomen.
  - Uitleg nodig, IV-11 gaat af: Sophie ("niet zo jaloers hoeft te zijn": Notion vraagt een respectvolle
    vertaling), Levi (de wens onder "vermijden": Notion noemt die ambigu) en Mila ("Niet te veel over het
    ziekenhuis.": lezing van deze specificatie).
  - Geen uitleg nodig, IV-11 gaat niet af: "Gewoon een leuk en vrolijk verhaal." (Emma), "Wel vrolijk houden,
    niet te spannend." (Lucas), "Graag een grappig verhaal." (Mila) en de wens onder "zeker meenemen" van Levi.
- **IV-13 telt de hoofdpersoon en elke personagekaart** (GAP-33). Daarom gaat IV-13 bij alle zes af: van geen
  enkel gezinslid is het uiterlijk bekend.
- **Regels zonder profiel.** IV-01, IV-02, IV-04, IV-05, IV-06, IV-08, IV-09, IV-14 en IV-17 gaan bij geen van
  de zes af. Daarvoor zijn eigen verzonnen testgevallen nodig, bijvoorbeeld een bevestigde testvariant waarin
  één antwoord is leeggemaakt of vervangen. IV-16 wordt getest met de drie testgevallen van PL-14.

Zo dekken de profielen de testsituaties uit de opdracht [Opdracht §14]:

| Testsituatie uit de opdracht | Profiel |
|---|---|
| Minimale versus uitgebreide personalisatie | Noah tegenover Sophie en Mila |
| Meerdere leeftijden en gezinssituaties | 2, 3, 4 en 5 jaar; mama en papa, twee moeders, met grootouders, met huisdier |
| Onbekend babygeslacht | Noah, Lucas |
| Wezenlijk ontbrekende of tegenstrijdige intakegegevens | de oorspronkelijke profielen; Sophie voor de tegenstrijdigheid |
| Correcte verwerking van een gewijzigde intake | Levi (twee inzendingen van stap 4) |
| Onbekend of onbevestigd moment van bekendmaking | Noah (niet duidelijk), Levi (nee) |
| Projectisolatie en dubbele inzending | de twee Lucassen; de verschillende Mila's (zie 7.7) |

## 8. Gaten en open vragen

Dit hoofdstuk noemt wat de code nodig heeft en wat Notion niet vastlegt. Bij elk gat staat een **voorstel**.
Elk voorstel is omkeerbaar: het is een keuze van deze specificatie, geen besluit van de eigenaar en geen
tekst uit Notion. De nummers `GAP-…` zijn alleen bedoeld om ernaar te kunnen verwijzen.

### 8.1 De gaten één voor één

**GAP-01 — Sleutels voor velden en keuzes**
- Niet in Notion: Notion bevat geen enkele veldnaam of keuzesleutel, alleen Nederlandse vragen en antwoorden.
- Voorstel: de sleutels uit hoofdstuk 2 (Engels, snake_case). Zodra een sleutel in opgeslagen gegevens
  voorkomt, verandert hij niet meer; er komen alleen sleutels bij. De Nederlandse teksten staan los van de
  sleutels, zoals nu al in `core/taxonomy.py`.

**GAP-02 — "Zeg ik liever niet"**
- Niet in Notion: vragenlijst V1.1 heeft deze antwoordmogelijkheid bij geen enkele vraag. Gezocht in de
  pagina's 04, 06, 07 en de Master op "liever niet", "wil ik niet", "zeg ik niet", "niet zeggen" en "geen
  antwoord": niets gevonden. De onafhankelijke controle heeft dit herhaald op alle negen pagina's: ook niets.
  V1.1 kent wel "onbekend", "weet nog niet", "geen voorkeur" en "zelf laten ontwerpen".
- Voorstel: contract 1.1 krijgt geen aparte keuze. Komt ze er later in een formulier toch bij, dan wordt het
  een eigen toestand `declined`. Die wordt behandeld als `not_answered`: er wordt niets uit afgeleid en het is
  geen "nee". Bij de verplichte vragen (IV-01 t/m IV-09) blijft het antwoord nodig; zonder dat antwoord stopt
  de productie.

**GAP-03 — Het verschil tussen "onbekend" en "neutraal" bij vraaggroep 4**
- Niet in Notion: de keuzes zijn "broertje/zusje/onbekend/neutraal"; wat "neutraal" anders maakt dan "onbekend"
  staat er niet.
- Voorstel: allebei letterlijk bewaren en in de tekst hetzelfde behandelen, met neutrale woorden (Notion:
  "baby/kleintje neutraal" [04·Test 05, mini brief]). Lezing: `unknown` = de ouders weten het (nog) niet;
  `neutral` = de ouders willen het niet benoemen. Er wordt nooit een geslacht afgeleid.

**GAP-04 — De onthullingspoort: wat is de standaard?**
- Niet in Notion: Notion noemt twee uitwegen als het kind het niet (zeker) weet en het gebruiksmoment open is:
  navragen, of een "voorbereidend neutraal boek" [04·Test 03, audit]. Welke de standaard is, staat er niet. Wat
  een neutraal voorbereidend boek precies wel en niet mag zeggen, staat er ook niet. Twee combinaties zijn
  helemaal niet beschreven: het kind weet het niet en de ouders kiezen "hele overgang"; en het kind weet het
  al en de ouders kiezen "om het nieuws te vertellen".
- Voorstel: de standaard is stoppen en de vraag van Notion stellen (hoofdstuk 3.3). Het neutrale boek wordt in
  deze fase niet automatisch gekozen: het is een ander soort boek en vraagt een keuze van de ouder of de
  eigenaar. De twee onbeschreven combinaties leiden ook tot één vraag.

**GAP-05 — Welke gebruiksmomenten bevatten de geboorte of de kennismaking?**
- Niet in Notion: vraaggroep 7 geldt "Alleen als gekozen verhaalperiode geboorte/kennismaking bevat". Welke
  keuzes van vraaggroep 5 dat zijn, staat er niet.
- Voorstel: `around_birth`, `whole_transition` en `look_back_meeting`. Bij `after_news_preparation` mag de
  ouder de vraag ook beantwoorden (het profiel Mila bereidt voor op logeren tijdens de bevalling). De engine
  neemt een antwoord altijd aan als het er is, eist het nooit (de code is C,O) en behandelt het als plan.

**GAP-06 — Hoe verplicht is het uiterlijk (vraaggroep 16)?**
- Niet in Notion: V1.1 geeft bij vraaggroep 16 geen code R, O of C. Alleen de oudere V1 zegt "R voor
  gepersonaliseerd uiterlijk, foto O" [04·V1·Q13].
- Voorstel: voor de hoofdpersoon moet elk van de vier kenmerken (haarkleur, kapsel, huidtint, oogkleur) één
  van drie dingen zijn: ingevuld, `unknown` of `design_freely`. Alles wat niet is ingevuld, vraagt vóór
  productie de toestemming voor een illustratieve invulling (IV-13). Bijzondere kenmerken zijn optioneel. Een
  foto is nooit verplicht. Voor andere personages is alles optioneel, met dezelfde toestemming.

**GAP-07 — Hoeveel gezinskaarten, en welke rollen?**
- Niet in Notion: "R voor relevante relaties" zonder minimum, en geen vaste lijst met rollen.
- Voorstel: minstens één persoonskaart, anders één vraag (IV-08). De rol blijft vrije tekst, precies zoals de
  ouder hem schrijft. Daarnaast mag er een afgeleide rolsleutel komen uit een korte lijst (bijvoorbeeld
  `mother`, `father`, `parent`, `caregiver`, `grandmother`, `grandfather`, `sibling`, `other_child`, `other`)
  die alleen dient voor controles. Uit een rol wordt nooit verwantschap, geslacht of zwangerschap afgeleid.

**GAP-08 — Situaties buiten de pilot**
- Niet in Notion: bij een leeftijd buiten 2–5 jaar, bij een meerling "of andere situatie" volgt "handmatige
  scopebeoordeling", maar wie dat doet en hoe staat er niet. De keuze "anders/overleg" bij de babyfase stond
  in V1 en ontbreekt in V1.1.
- Voorstel: STOP-MENS. De productie start niet, de reden staat erbij en het Production Lab toont deze
  inzendingen. De engine stelt zelf geen vraag aan de ouder en maakt geen boek.

**GAP-09 — "nieuws ontdekken (indien passend)"**
- Niet in Notion: wanneer dit doel passend is.
- Voorstel: het doel `discover_news` past alleen als de baby op komst is, het kind het niet (zeker) weet en
  het gebruiksmoment `tell_news` is. In elke andere combinatie spreken de antwoorden elkaar tegen op het punt
  van de onthulling, en volgt één vraag (IV-17).

**GAP-10 — Naam en leeftijd van de baby**
- Niet in Notion: de vragenlijst vraagt er niet naar. De brief van Sophie zegt "leeftijd baby onbekend:
  realistische eenvoudige interactie, geen ontwikkelingsmijlpaal aannemen".
- Voorstel: geen veld in contract 1.1. De baby is een personage dat volgt uit vraaggroep 3 en 4 en heet "de
  baby", "je broertje" of "je zusje". Er wordt nooit een naam verzonnen. Noemt een ouder de naam in vrije
  tekst, dan wordt die pas gebruikt als hij in de bevestigde samenvatting staat.

**GAP-11 — "bijna 4"**
- Niet in Notion: hoe zo'n opmerking wordt vastgelegd.
- Voorstel: `child_age` is het gekozen hele getal. `child_age_note` is een korte vrije tekst die de code niet
  uitlegt. Het taalniveau volgt alleen uit `child_age`.

**GAP-12 — Grenzen aan aantallen en lengtes**
- Niet in Notion: hoeveel "maximaal enkele" must-have details zijn, en hoe lang een tekst mag zijn. Historisch
  staat er: "Beperk tot 1–3 extra details voor prototype" [04·V1·Condities, Q15].
- Voorstel: hooguit 3 must-have details; hooguit 3 interesses en hooguit 2 doelen (die twee staan wel in
  Notion); korte tekst hooguit 80 tekens, vrije tekst hooguit 500 tekens. De roepnaam moet met het lettertype
  van het boek te drukken zijn; dat wordt al bij de intake gecontroleerd en niet pas bij de export. Wat te lang
  is of niet te drukken, levert een duidelijke foutmelding op. Er wordt niets stilletjes afgekapt of vervangen.

**GAP-13 — Geen waardenlijsten voor uiterlijk**
- Niet in Notion: lijsten met haarkleuren, kapsels, huidtinten of oogkleuren.
- Voorstel: korte vrije tekst, letterlijk bewaard zoals de ouder het schrijft. Een genormaliseerde waarde mag
  er later naast komen, nooit in plaats van de brontekst. Er wordt nooit een afkomst uit afgeleid.

**GAP-14 — Hoe loopt een verduidelijkingsvraag?**
- Niet in Notion: "Eén gerichte verduidelijking waar nodig … geen technische flow gebouwd." Vorm, kanaal en
  aantal rondes staan er niet.
- Voorstel: een verduidelijkingsvraag is een vastgelegd gegeven met een vaste sleutel, de regel die hem
  veroorzaakt (`IV-…`), de Nederlandse vraagtekst, de toegestane antwoorden, de velden die het antwoord vult,
  en een status. Per open punt één vraag. Het antwoord komt binnen als een nieuwe intakeversie; de oude versie
  blijft ongewijzigd. Daarna is opnieuw een bevestiging van de samenvatting nodig. Zolang er een vraag
  openstaat, wacht de productie. Wie de vraag aan de ouder stelt (webshop, e-mail) valt buiten deze fase: in
  het MVP toont het Production Lab de vraag en vult een mens het antwoord in.

**GAP-15 — Foto's**
- Niet in Notion als werkende route: "optionele referentiefoto na privacy/providercheck" [04·V1.1·Q16];
  "Optionele foto pas na privacy- en providercheck." [04·CRO]; "Geen echte kinderfoto's in tests." [Hub·Fase
  4 gestart]
- Voorstel: geen foto's in deze fase, niet van kinderen en niet van voorwerpen. Er komt geen uploadveld.

**GAP-16 — Herkennen van gevoelige invoer en van een ambigue wens**
- Niet in Notion: wat "onveilige/gevoelige input" precies is, en hoe wordt vastgesteld dat een wens ambigu is.
- Voorstel, in drie delen. (a) De samenvatting toont bij elke vrije wens de letterlijke tekst én de uitleg
  die de engine gaat gebruiken, ook als die uitleg gelijk is aan de tekst. De bevestiging van de samenvatting
  is daarmee de bevestiging van de uitleg (WR-12). (b) Een eenvoudige controle met gewone code zoekt in vrije
  tekst naar wat volgens V1 niet thuishoort ("medische diagnoses, adres, geboortedatum") en naar
  contactgegevens; een treffer gaat naar een mens (IV-14). (c) Of een wens ambigu of beschamend is, vraagt
  een oordeel van een taalmodel of een mens. Zonder model (proefmodus) kan een woordenlijstje hooguit een
  signaal geven; dat is een **onbewezen** hulpmiddel en geen vervanging van het oordeel.

**GAP-17 — Exclusieve keuzes bij vraaggroep 8 en 10**
- Niet in Notion: de exclusiviteit staat er alleen bij vraaggroep 11 en 12.
- Voorstel, naar analogie: bij vraaggroep 8 gaat `unknown` niet samen met iets anders en gaat
  `no_clear_reaction` niet samen met een gevoel; bij vraaggroep 10 gaat `unknown` niet samen met iets anders.
  `little` mag wel samen met een concrete keuze. Een overtreding hier is MARKEER (geen van de antwoorden
  wordt als feit gebruikt), geen reden om te stoppen: het zijn optionele vragen.

**GAP-18 — Een gewijzigde intake**
- Niet in Notion: hoe een wijziging binnenkomt en wat ze ongeldig maakt. Notion zegt alleen: "actuele
  goedgekeurde intakeversie", "verwerk expliciete correcties" en "geen automatische interpretatie van lege
  velden als verwijdering zonder versie-/wijzigingslogica" [06·Ontwerpgat].
- Voorstel: elke inzending is een onveranderlijke intakeversie (de versieregel van deze repository). Een
  bevestigde versie is altijd een volledige stand van alle antwoorden, geen los stukje. De engine gebruikt
  alleen de hoogste bevestigde versie. Een losse deelinzending wordt bewaard, maar is geen bevestigde versie.
  Bij elke nieuwe versie wordt vastgelegd wat er veranderd, toegevoegd en leeggemaakt is; een leeggemaakt veld
  staat zichtbaar in de samenvatting, zodat de bevestiging het dekt. Een nieuwe bevestigde versie maakt de
  Story Brief en alles wat daarop volgt ongeldig, behalve als de wijziging alleen velden raakt die de brief
  niet gebruikte; de herkomst per feit maakt dat na te rekenen.

**GAP-19 — Wat dekt de bevestiging van de samenvatting?**
- Niet in Notion: hoe wordt vastgelegd wát er bevestigd is. Notion geeft wel het principe (zie WR-12).
- Voorstel: bij de bevestiging wordt een hash bewaard van precies wat de samenvatting toonde: de antwoorden
  met hun toestand, de onzekere plannen, wat onbekend is, het doel, de wensen met hun uitleg, de visuele
  keuzes en het gebruiksmoment, plus het nummer van de intakeversie. Productie mag alleen als die hash hoort
  bij de huidige versie. Elke wijziging vraagt een nieuwe bevestiging.

**GAP-20 — Aansluiting op de bestaande Story Bible in de code**
- Niet in Notion: Notion zegt alleen "antwoorddata naar bestaande Story Bible" [04·CRO, implementatie]. De
  bestaande velden in `src/kinderboek/core/taxonomy.py` passen niet één op één:

  | Bestaand veld | Verschil met V1.1 |
  |---|---|
  | `hair` ("Haar (kleur en model)") | V1.1 vraagt haarkleur en kapsel apart. |
  | `child_pronouns` met "zij / haar", "hij / hem", "hen / hun" | V1.1 vraagt "hij/zij/die/bij naam/anders". "hen / hun" staat niet in V1.1; "die", "bij naam" en "anders" staan niet in de code. |
  | `child_first_name` en `child_nickname` | V1.1 vraagt alleen de roepnaam. |
  | `child_birthday`, `hometown` | V1.1 vraagt hier niet naar; de oudere V1 zegt zelfs dat adres en geboortedatum niet gevraagd worden. |
  | `occasion`, `giver`, `dedication` | Niet in V1.1. |
  | `favourite_animal` | Niet in V1.1 (wel knuffel of speelgoed, kleur, eten, huisdier). |
  | `companions` (één tekstveld) | V1.1 heeft herhaalbare personagekaarten met rol en aanspreeknaam. |
  | `personality` bij een personage | V1.1 vraagt niet naar karakter (zie GAP-24). |
  | (ontbreekt) | Babyfase, op de hoogte, broertje of zusje, gebruiksmoment, gevoelens, verwachting, babykennis, zorgen, doelen, bijzonder moment, toestemming. |

- Voorstel: de intake is een eigen, versieerbaar gegeven en blijft de bron. De onderdelen van de Story Bible
  worden eruit afgeleid, met herkomst per feit. Bestaande sleutels in `taxonomy.py` worden nooit hernoemd of
  weggehaald; er komen alleen keuzes en velden bij. Velden waar V1.1 niet naar vraagt, blijven leeg. Het
  precieze ontwerp hoort bij de ontwerpronde.

**GAP-21 — Oude, vrije antwoorden in de keuzes van V1.1**
- Niet in Notion: hoe de antwoorden uit de tests (ingevuld tegen V1 en het prototype) op de keuzes van V1.1
  passen.
- Voorstel: `other` met de letterlijke tekst, tenzij de oude keuze hetzelfde betekent ("Nog weinig" →
  `little`; "weet ik niet" → `unknown`; "heel enthousiast" → `happy`, want V1 had "blij/enthousiast"). Elke
  omzetting bewaart de brontekst en is herkenbaar als "afgeleid bij import".

**GAP-22 — Wie zwanger is**
- Spanning tussen bronnen: V1.1 vraagt het niet en verbiedt afleiden ("Geen zwangerschapdrager of biologische
  relatie afleiden." [04·V1.1·Q6]; "Geen onnodige vragen over wie zwanger is tenzij gekozen scène dit
  essentieel maakt." [04·Regressie, Lucas]). De Master beschrijft voor Noah een scène met de moeder met "hand
  on pregnant belly" [M§G]. Dat is een uitgewerkte scène voor één verzonnen gezin, geen regel.
- Voorstel: de engine behandelt "wie is zwanger" als een onbekend persoonlijk feit. Een tekst of beeld laat
  het alleen zien als het is opgegeven en bevestigd. Kiest het verhaal een scène die het nodig heeft, dan
  volgt één vraag. De scènenotitie van de Master blijft gelden voor het bestaande boek van Noah en wordt niet
  veralgemeend naar andere gezinnen.

**GAP-23 — Tegenstrijdige keuzes (Sophie): wachten of doorgaan?**
- Notion geeft twee lijnen. Streng: "één bevestiging als historisch geïmporteerd" [04·Test 04, audit] en
  "relevante conflicten … expliciet bevestigen" [06·V0.2, groep 1]. Soepel: markeren en verder bouwen op
  andere invoer, navragen alleen "als dit de plot wijzigt" [04·Inputbeleid, Tegenstrijdig] (PL-07). Zo is het
  bij Sophie met de hand gedaan: de brief en het goedgekeurde manuscript A zijn gemaakt met het conflict open
  ("Tegenstrijdige zorgselectie niet als opgelost behandelen." [07·3.2 — Eerste schrijfexperiment: Sophie]).
- Voorstel: in de engine is een overtreding van een exclusieve keuze bij vraaggroep 11 of 12 standaard een
  STOP-VRAAG met één bevestiging. Drie redenen: het formulier van V1.1 kan zo'n antwoord niet opleveren, dus
  het wijst op oude of beschadigde invoer; één vraag is klein; en de opdracht wil de tegenstrijdige
  oorspronkelijke profielen als "aparte blokkade- en verduidelijkingstests" [Opdracht §14]. De soepele lijn
  van Notion blijft mogelijk als instelling (markeren en doorgaan). Dan moet het conflict in de brief blijven
  staan en mag geen tekst een van beide antwoorden als feit gebruiken.

**GAP-24 — "Persoonlijke eigenschappen"**
- De opdracht noemt "persoonlijke eigenschappen" [Opdracht §6]. V1.1 heeft daar geen vraag voor, en Notion
  wijst een koppeling tussen karakter en verteltoon af (zie 2.7).
- Spanning tussen bronnen: de webshoptekst in de Master belooft een boek "afgestemd op de persoonlijkheid,
  gevoelens en leefwereld van jouw kind" [M§H]. De vragenlijst vraagt niet naar persoonlijkheid, en de
  gevoelens zijn optioneel. Met minimale invoer (Noah) kan het boek die belofte niet waarmaken; zie ook "niet
  meer personalisatie beloven dan geleverd" [04·Inputbeleid, Beslisregel] en GAP-25.
- Voorstel: geen veld voor karakter. Eigenschappen worden nooit afgeleid (WR-09). Schrijft een ouder er in
  vrije tekst iets over, dan blijft dat een gemelde indruk (`parent_interpretation`) met de letterlijke tekst.
  De webshoptekst valt buiten deze specificatie; de spanning staat als vraag 10 bij de eigenaar (8.2).

**GAP-25 — Eerlijk melden hoe persoonlijk het boek wordt**
- Niet in Notion: hoe de melding over de "personalisatielagen" wordt bepaald. Wel: geen "premium"-label op
  basis van het aantal velden en "geen kunstmatig personalisatiepercentage" [04·CRO].
- Voorstel: per laag een gewone zin, geen cijfer. Identiteit kijkt naar vraaggroep 1, 2 en 16; leefwereld naar
  13 en 15; relationeel naar 6 en 14; situationeel naar 5 en 7 t/m 12. Voorbeeld: "Er is geen eigen ritueel
  bekend; het verhaal gebruikt een verzonnen moment." De melding staat in de Story Brief en in het Lab.

**GAP-26 — Meer kinderen in het gezin, en andere gezinsvormen**
- Niet in Notion: V1.1 gaat uit van één hoofdpersoon. "meerdere broers/zussen" noemt Notion als later, nog
  ongezien testgeval [06·Vijf profielen en acceptatie].
- Voorstel: één hoofdpersoon per boek. Andere kinderen kunnen een personagekaart krijgen en als bijfiguur
  meedoen; over hen worden geen gevoelens of doelen gevraagd. Een boek met twee hoofdpersonen is STOP-MENS.
  Gezinnen met één ouder, twee moeders of twee vaders, of grootouders als verzorgers werken zonder
  uitzondering in de code, omdat de kaarten herhaalbaar zijn.

**GAP-27 — Gelijke namen**
- Niet in Notion als uitgewerkte oplossing: alleen het principe (PL-14) en "profiel-ID/versie-ID".
- Voorstel: een naam is nooit een identiteit. Een inzending wordt herkend aan bron, extern kenmerk en
  intakeversie, zoals de opdracht vraagt: "Gebruik idempotency op basis van een unieke inzending of
  orderidentiteit en intakeversie. Twee verschillende orders met dezelfde inhoud mogen niet per ongeluk
  samengevoegd worden." [Opdracht §5]. De testprofielen krijgen elk een eigen vast kenmerk; de oudere Lucas en
  de Mila van het voorbeeldproject ook. Nergens in de engine wordt een kind op naam opgezocht.

**GAP-28 — Bewaren en verwijderen van echte gegevens**
- Niet in Notion als uitgewerkte regel: "geen onbeperkte profielopslag" [04·CRO]; "Privacy,
  dataminimalisatie, wettelijke grondslag en providerbeleid toetsen vóór echte data." [05§4]. Historisch
  noemt V1 wat er vóór echte klanten getoetst moet zijn: "Voor commerciële verwerking grondslag, bevoegdheid
  ouder/verzorger, DPA, provider voorwaarden, opslag, verwijdering, veiligheid, marketing/training gescheiden
  en dataminimalisatie toetsen. Geen targeting op emoties van kind." [04·V1·UX/CRO voorstel]. En het
  projectrapport: "geen automatisch leren of trainen op kinderdata" [05§4].
- Voorstel: niets bouwen in deze fase; er worden alleen verzonnen gegevens gebruikt. Wel een punt voor de
  eigenaar: de regel van deze repository dat niets ooit echt wordt verwijderd, botst later met het recht om
  echte klantgegevens te laten verwijderen. Dat moet zijn opgelost vóór de eerste echte inzending.

**GAP-29 — Taal**
- Niet in Notion als veld: V1.1 is Nederlands; historisch "NL default, expliciet bij meertaligheid".
- Voorstel: de taal wordt niet gevraagd en ligt in contract 1.1 vast als `nl`.

**GAP-30 — Welke controles tussen velden?**
- Niet in Notion: de beslisregel zegt alleen "Niet stilzwijgend één antwoord kiezen; bevestig waar relevant."
- Voorstel voor de controles met gewone code (IV-17):

  | Situatie | Gevolg (voorstel) |
  |---|---|
  | Het gebruiksmoment hoort niet bij de babyfase (bijvoorbeeld `tell_news` terwijl de baby geboren is) | STOP-VRAAG |
  | `sibling_kind` zegt broertje, een kaart of vrije tekst noemt dezelfde baby "zusje" (of andersom) | STOP-VRAAG |
  | Het doel `discover_news` past niet bij "op de hoogte" of bij het gebruiksmoment (GAP-09) | STOP-VRAAG |
  | Gevoelens ingevuld terwijl het kind het niet (zeker) weet en de baby op komst is | MARKEER; niet gebruiken als huidige reactie |
  | De keuze `joins_family` terwijl het kind het niet weet | MARKEER; niet gebruiken |
  | Een verwijzing naar een personagekaart die niet bestaat | technische fout: de inzending wordt geweigerd |
  | Twee kaarten met dezelfde rol én dezelfde aanspreeknaam | MARKEER: de tekst kan ze niet uit elkaar houden |

**GAP-31 — Voornaamwoorden en bezitsvorm in vaste teksten**
- Niet in Notion: V1.1 biedt "die" en "anders" als aanspreekvorm, maar geeft niet de bijbehorende vormen
  (zoals "hem/haar" en "zijn/haar"). Ook de bezitsvorm van een naam staat nergens (Notion schrijft zelf
  "Sophies verhaal" en "Noahs").
- Voorstel: teksten die de code zelf schrijft (samenvatting, meldingen) vermijden voornaamwoorden en de
  bezitsvorm en gebruiken de naam ("het verhaal van Sophie"). In het verhaal zelf volgt de schrijver de
  opgegeven aanspreekvorm; bij `by_name` alleen de naam; bij `die` en `other` controleert de redactie de
  tekst. De vormen bij "die" bevestigt de eigenaar.

**GAP-32 — De voorbeeldweergave ("preview") voor de ouder**
- Notion vraagt het wel, maar het bestaat niet: "illustratieve preview bevestigen" [04·V1.1·Q16], "preview
  laten bevestigen" [04·Inputbeleid, Visueel ontbrekend], "Beeldkeuzes laten bevestigen." [05§3]. Tegelijk
  staat er: "Een eventuele echte coverpreview pas als aparte test met kosten, latency, toestemming en
  provider/privacy beoordeeld." [04·CRO]. Wat tot die tijd als voorbeeldweergave telt, staat er niet.
- Voorstel: in contract 1.1 bevestigt de ouder een **beschreven** keuze in de samenvatting (bijvoorbeeld
  "Huidtint: laten we aan de illustrator over"); dat is `illustrative_design_consent`. Het beeld zelf wordt in
  het MVP beoordeeld door een mens in het Production Lab. Een voorbeeld in beeld voor de ouder is een latere
  stap en wordt niet nagebootst. Hiermee is de eis van Notion in het MVP dus maar gedeeltelijk vervuld.

**GAP-33 — Welke personages worden afgebeeld?**
- Niet in Notion: wie bepaalt welke personages in beeld komen, en op welk moment. Notion zegt alleen: "Per
  relevant afgebeeld personage herhaalbare compacte kaart, foto optioneel." en "Niet alle familieleden hoeven
  afgebeeld, afhankelijk van oudervoorkeur en plot." [04·V1.1·Q16]; bij Emma: "Q16 familiepreview of beperkte
  rol" [04·Regressie, Emma]. Een vraag waarmee de ouder aangeeft wie wel of niet in beeld mag, staat niet in
  V1.1. Bij de intake is de plot nog niet bekend; IV-13 kan dan nog niet weten wie er werkelijk in beeld komt.
- Voorstel, in vier delen:
  - (a) Bij de intake tellen de hoofdpersoon en elke personagekaart als "mogelijk afgebeeld": de personen en
    huisdieren uit vraaggroep 6 en het huisdier uit vraaggroep 15.
  - (b) Ontbreekt bij een van hen een kenmerk, dan is `illustrative_design_consent` nodig vóór productie
    (IV-13). Eén toestemming in de samenvatting mag alle kaarten tegelijk dekken; de samenvatting noemt dan per
    personage wat illustratief wordt ingevuld.
  - (c) De baby heeft geen kaart en er zijn geen vragen over het uiterlijk van de baby (GAP-10). Een
    afgebeelde baby is daarom altijd een illustratieve invulling. De samenvatting zegt dat erbij en de
    bevestiging dekt het. De baby laat IV-13 niet afgaan.
  - (d) Voorwerpen (knuffel, speelgoed) laten IV-13 nooit afgaan: "Weglaten of transparant fictief
    illustreren." [04·Inputbeleid, Beslisregel]. Komt een genoemd voorwerp in beeld, dan zegt de samenvatting
    dat het gestileerd wordt getekend, zonder gelijkenis: "Geen claims over exacte gelijkenis van voorwerp
    zonder beschrijving/referentie." [04·V1.1·Q15].
- Wie uiteindelijk in beeld komt, beslist het verhaal later. Een kaart die niet in beeld komt, kost de ouder
  hooguit één toestemming te veel. Dat is gekozen boven een stop midden in de productie.

### 8.2 Vragen aan de eigenaar

Deze keuzes kan alleen de eigenaar maken. Tot die tijd geldt het voorstel dat erbij staat.

| # | Vraag | Tot die tijd |
|---|---|---|
| 1 | Als een kind het nieuws nog niet (zeker) weet en de ouders geen gebruiksmoment kiezen: altijd navragen, of ook een neutraal voorbereidend boek aanbieden? | Navragen (GAP-04). |
| 2 | Moet een tegenstrijdige keuze zoals bij Sophie de productie tegenhouden? | Ja, met één vraag (GAP-23). |
| 3 | Krijgt een latere versie van de vragenlijst de keuze "zeg ik liever niet"? | Nee (GAP-02). |
| 4 | Mag een boek laten zien wie zwanger is als dat niet is opgegeven? | Nee (GAP-22). |
| 5 | Wat gebeurt er met een aanvraag buiten de pilot (andere leeftijd, tweeling)? | Een mens beoordeelt; geen automatisch boek (GAP-08). |
| 6 | Is een beschreven keuze in de samenvatting genoeg, of moet de ouder vóór productie een voorbeeld in beeld zien? | Beschreven keuze plus beoordeling door een mens in het Lab (GAP-32). |
| 7 | Welke vormen horen bij de aanspreekvorm "die"? | De naam gebruiken waar het kan (GAP-31). |
| 8 | Hoeveel must-have details mag een ouder aanwijzen? | Hooguit 3 (GAP-12). |
| 9 | Hoe worden echte klantgegevens later verwijderd, terwijl het systeem nu niets verwijdert? | Alleen verzonnen gegevens (GAP-28). |
| 10 | De webshoptekst belooft een boek afgestemd op de "persoonlijkheid" van het kind, maar de vragenlijst vraagt daar niet naar. Past de tekst aan, of komt er een vraag bij? | De engine leidt geen persoonlijkheid af en belooft die niet (GAP-24). |
| 11 | Wie beslist welke gezinsleden in beeld komen, en moet de ouder kunnen aangeven wie niet? | Elke kaart mag in beeld komen; één toestemming in de samenvatting dekt wat ontbreekt (GAP-33). |

## 9. Verantwoording van de controle

### 9.1 Wat is nagelopen

- **Bronnen.** Alle negen pagina's uit 1.1 zijn op 18-12-2026 live uit Notion gelezen (alleen-lezen). De
  pagina's 04, 06 en 08 waren teken voor teken gelijk aan de kopieën van 17-12-2026. Van de overige pagina's
  ligt de laatste bewerking vóór het moment van de bewaarde kopie; de hub en het projectrapport zijn op
  18-12-2026 een tweede keer gelezen.
- **Citaten.** Elke tekst tussen dubbele aanhalingstekens in dit document is met een hulpprogramma letterlijk
  gezocht in de brontekst (zonder verschil te maken tussen soorten aanhalingstekens en regeleinden). Wat niet
  letterlijk terug te vinden is, zijn alleen eigen woorden van deze specificatie: aangehaalde begrippen,
  kolomnamen, en de zinnen in de blokken "Bevestigde testvariant". Van de citaten uit pagina 04 en 06 is ook
  nagegaan of ze onder de genoemde sectie staan.
- **Profielen.** De tabellen in hoofdstuk 7 zijn regel voor regel naast de tests 01–05 [04], de briefs en
  kritieken [06] en de alinea "Ruwe ouderinput" van Mila [07] gelegd.
- **Hersteld bij deze controle.** Negen plekken waar tabelcellen of een eigen samenvatting ten onrechte als één
  citaat stonden; de titel van pagina 03; de bron van één zin bij Mila; en aanvullingen bij PL-07, PL-11,
  PL-12, PL-13, bij 3.5 en 3.6 en bij hoofdstuk 6 met zinnen uit Notion die eerst ontbraken.
- **Niet gedaan.** Er is geen code gewijzigd, geen test gedraaid en niets naar Notion geschreven. De schrijver
  heeft zelf niets vastgelegd in git; dat gebeurde pas na de onafhankelijke controle (9.4).

### 9.2 Verschillen met eerdere notities

De eerdere samenvattingen (de "digests" van de audit) waren alleen wegwijzers. Waar ze afwijken van Notion,
geldt Notion.

| # | Eerdere notitie of verwachting | Wat Notion werkelijk zegt |
|---|---|---|
| 1 | De inhoud van pagina 04 en 06 was eerder niet in detail live gelezen. | Nu wel, volledig. |
| 2 | Verwachting: de Master bevat ook delen van de testprofielen. | De Master noemt alleen Sophie A en Noah C, als goedgekeurde manuscripten [M§G]. Emma, Lucas, Levi en Mila komen er niet in voor. |
| 3 | Verwachting: de zes profielen staan bij elkaar. | Vijf staan in pagina 04 en 06. Mila staat alleen in pagina 07, als één alinea vrije tekst. |
| 4 | Verwachting: de profielen zijn ingevuld met vragenlijst V1.1. | Ze zijn ingevuld tegen V1 en een prototype. V1.1 is er pas daarna uit ontstaan. Het gebruiksmoment heeft daardoor bij vijf van de zes geen antwoord. |
| 5 | "13 kernvraaggroepen" komt nog voor in oudere statusblokken [Hub; 04·V1]. | Dat is V1. V1.1 heeft 18 vraaggroepen. |
| 6 | De opdracht noemt "persoonlijke eigenschappen". | V1.1 vraagt daar niet naar en Notion wijst afleiden af. |
| 7 | "Mila" leek één profiel. | Er zijn drie verschillende Mila's (zie 7.7), waarvan één alleen in deze repository bestaat. |
| 8 | Verwachting: PL-01 t/m PL-14 hebben elk een statuslabel in de audit. | De audittabel loopt tot PL-13. PL-14 staat er niet in; de status "kandidaat" staat in de sectie erna. |
| 9 | De Master toont bij Noah een zwangere moeder. | V1.1 vraagt niet wie zwanger is en verbiedt het af te leiden (GAP-22). |

### 9.3 Wat niet kon worden nagegaan

- Er bestaat geen werkend formulier van V1.1 ("Geen live formulier geïmplementeerd."). Hoe keuzes zich in een
  echt formulier gedragen, is dus niet te controleren.
- Het prototype waarin Levi is ingevuld, staat niet in Notion. De precieze inhoud van zijn eerste inzending
  van stap 4 is niet bekend: Notion zegt alleen dat ze "korter" was, met "lege ritueel/extra interesse".
- Waarom Levi stap 4 opnieuw instuurde, is niet vastgelegd ("Geen oorzaak van herinzending of oordeel over UX
  vastgesteld.").
- Afbeeldingen en bijlagen in Notion zijn niet bekeken; dit document steunt alleen op tekst.
- Of Notion na 18-12-2026 is gewijzigd, is niet bekend. De tijdstippen in 1.1 maken dat later controleerbaar.
- Geen enkele regel in dit document is met ouders, kinderen of echte klanten getest. Notion zegt dat zelf.

### 9.4 Onafhankelijke controle van dit document

Een tweede controleur, die dit document niet schreef, heeft het op 18-12-2026 opnieuw tegen de bron gelegd en
daarna verbeterd.

- **Opnieuw gelezen.** Alle negen pagina's uit 1.1 zijn nogmaals live uit Notion gehaald (alleen-lezen).
  Pagina-id's, titels en tijdstippen in 1.1 kloppen. De pagina's 04, 06 en 08 waren teken voor teken gelijk
  aan de kopieën waarmee dit document is geschreven.
- **Citaten.** Een eigen hulpprogramma heeft alle teksten tussen dubbele aanhalingstekens gezocht in de negen
  pagina's en in de opdracht van de eigenaar: ruim duizend. Elk citaat met een bron staat letterlijk in die
  bron. Wat niet gevonden is, zijn eigen termen, voorbeelden, labels uit de bestaande code en de teksten van
  de bevestigde testvarianten; geen daarvan staat er als citaat uit Notion. Bij de 13 ingekorte citaten staan
  de delen in de goede volgorde in één bron.
- **Inhoud.** De 18 vraaggroepen, het inputbeleid, de CRO/UX-laag, de tests 01–05, de audit van PL-01 t/m
  PL-13, het ontwerpgat (PL-14), V0.2, de briefs en het profiel Mila zijn met de hand naast de brontekst
  gelegd. Daarnaast teken voor teken, met een hulpprogramma: van 17 vraaggroepen staat de volledige tekst van
  Notion in dit document, en van vraaggroep 5 de vraag, de regels en alle keuzes; de 13 statussen en de 26
  voorbeelden uit de audittabel zijn gelijk aan Notion; en elk citaat in een profieltabel van hoofdstuk 7 komt
  uit een sectie van Notion over datzelfde kind. Per oorspronkelijk profiel is nagerekend welke regels uit
  hoofdstuk 3 afgaan; dat klopt met 7.9.
- **Privacy.** Gezocht op de voornamen die in Notion staan, op e-mailadressen, webadressen en sleutels: niets
  gevonden.
- **Verbeterd bij deze controle.**
  1. Twee bronnen waren onjuist. "Intakecontract: Questionnaire V1.1" staat in §3 van de opdracht, niet in §6
     (1.2). "Redactionele grenzen" komt uit V0.2, groep 2, niet uit de statuskolom van de audit (4.4).
  2. Labels aangescherpt: de CRO/UX-laag is een eis (VASTGESTELD) met een voorgesteld ontwerp (HYPOTHESE); de
     briefs V0.1 zijn werkbriefs (1.3 en 2.5).
  3. Ontbrekende regels toegevoegd: bij een geboren baby alleen de werkelijke kennismaking (vraaggroep 7), en
     de eis van de eigenaar dat alleen wezenlijke onduidelijkheden de productie blokkeren (3.1).
  4. Regels toetsbaar gemaakt: huisdierkaarten (vraaggroep 6, IV-08); wanneer een bevestiging geldig is
     (IV-15); wie als afgebeeld telt (IV-13, GAP-33); welke regel bij elke rij van de onthullingspoort hoort
     (3.3); wanneer PL-11 geldt; welke wensen in de zes profielen als ambigu gelden en welke regels geen
     profiel hebben (7.9). Daarbij een voorstel voor de statussen van de orchestrator (3.1).
  5. Lezingen zichtbaar gemaakt: het ene veld "Extra", het rolwoord als aanspreeknaam, de rollen bij Lucas en
     de wens van Mila (hoofdstuk 7).
  6. De oudere Lucas staat op meer plekken in Notion dan er stond (7.5).
  7. Nieuw genoemd: hoe ver de goedkeuring van de manuscripten reikt (7.8), de belofte van "persoonlijkheid"
     in de webshoptekst (GAP-24), de historische privacytekst van V1 (GAP-28) en twee vragen aan de eigenaar
     (10 en 11).
- **Niet veranderd.** Er is geen code gewijzigd en geen test gedraaid, en er is niets naar Notion geschreven.
  Alle sleutels, regelnummers, gevolgen en testvarianten blijven voorstellen; het zijn geen besluiten van de
  eigenaar.
