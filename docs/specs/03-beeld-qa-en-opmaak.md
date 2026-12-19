# 03 — Beeld, visuele kwaliteitscontrole en opmaak

Specificatie uit de Notion-documentatie van Dear Chapter, vastgelegd voor de bouw van de productie-engine.

## Leeswijzer

**Wat is dit?** Dit document zet op een rij wat in Notion staat over illustraties, de kaft, de opmaak en de
kwaliteitscontrole van een boek. De engine wordt hiernaar gebouwd. Notion blijft de bron: staat daar iets
anders, dan geldt Notion en moet dit document worden bijgewerkt.

**Wat is dit niet?** Dit document beschrijft geen code en bewijst niet dat iets werkt. Notion zegt het zelf zo:
"Notion is ontwerp/documentatie, niet bewijs dat code werkt." (M§A). Er is met geen enkel beeldmodel getest
voor dit document. De productkwaliteit van echte beelden is onbewezen.

**Drie soorten uitspraken.** In dit document staat steeds bij een uitspraak wat het is:

| Soort | Betekenis |
| --- | --- |
| Uit Notion | Wat in Notion staat, met de plek erbij, bijvoorbeeld (M§D). Krijgt een van de drie statuslabels hieronder. |
| AFGELEID | Een gevolgtrekking van deze specificatie uit wat in Notion staat. Staat niet letterlijk in Notion. |
| VOORSTEL | Een voorstel van deze specificatie waar Notion niets zegt. Altijd omkeerbaar; de eigenaar beslist. |

Waar Notion niets zegt, staat er: niet in Notion.

**Statuslabels uit Notion.**

| Label | Betekenis |
| --- | --- |
| VASTGESTELD | Een uitdrukkelijke eis of een uitdrukkelijk besluit. |
| VOORLOPIG | Een voorlopige werkstandaard: zo werken we nu, het kan nog veranderen. |
| HYPOTHESE | Een voorstel, iets onbewezens of iets historisch. |

**Citaten.** Tekst tussen rechte dubbele aanhalingstekens is letterlijk uit Notion overgenomen (of uit de
opdracht van de eigenaar, als dat erbij staat). `[…]` betekent dat er een stuk is weggelaten. Waar in Notion de
voornaam van de eigenaar staat, staat hier `[de eigenaar]`. De fictieve kinderen (Sophie, Noah, Mila) worden bij
naam genoemd; hun familieleden alleen met hun rol.

**De vaste promptteksten** staan teken voor teken in `docs/specs/voorbeelden/prompttemplate-v1.1.md`.

### In het kort

1. Een verhaalbeeld is één doorlopend beeld over twee pagina's, twee keer zo breed als hoog (2:1). Links zit een
   lichte ivoren zone voor de tekst. Die zone is in het beeld geschilderd en loopt zacht over in de scène. Het
   beeldmodel levert die verhouding volgens de specificatie over externe diensten niet op drukgrootte. Het
   voorstel is daarom het beeld ruimer te laten maken en bij te snijden. Dat staat niet in Notion; de eigenaar
   beslist (deel 10.8; deel 11, punt 3).
2. Het beeldmodel maakt alleen het beeld. De tekst komt er later op, door gewone code, letterlijk uit het
   goedgekeurde manuscript. In productie staat er nooit tekst in het beeld zelf.
3. Er is één bron voor alle prompts: prompttemplate V1.1, met twaalf invulvelden. Een prompt waarin nog een
   invulveld openstaat, wordt geweigerd.
4. Het merk heeft twee masterbeelden: VIS-S01 voor de schilderstijl (Sophie) en VIS-L01 voor de opmaak (Noah).
   Beide bestanden ontbreken nog, in Notion en in de repository.
5. Elk beeld en elk boek gaat langs 28 genummerde controles ('poorten'). Een harde fout houdt het boek altijd
   tegen. Er bestaat geen totaalscore die een fout kan goedmaken.
6. Er wordt op drie niveaus gekeken: één beeld, beelden onderling, en het hele boek met de kaft.
7. Eerst oordeelt een AI zelfstandig, daarna een mens. Bij de eerste 10 tot 20 bestellingen kijkt een mens alles
   na.
8. De kaft is een eigen ontwerp met eigen regels. De titel wordt door gewone code gezet.
9. Bijna alle getallen zijn startwaarden. De proefdruk beslist.
10. Waar Notion niets zegt, staat in deel 11 een voorstel. De eigenaar beslist daarover.

### Inhoud

| Deel | Onderwerp |
| --- | --- |
| 1 | Bronnen en status |
| 2 | De keten van beeldproductie |
| 3 | Storyboard en scene brief |
| 4 | Het referentiesysteem en de merkmasters |
| 5 | De promptcompiler en prompttemplate V1.1 |
| 6 | Opmaak en typografie |
| 7 | De kaft (CV-01 t/m CV-12) |
| 8 | De poorten van de kwaliteitscontrole (VS01 t/m VS10, QA-NEW01 t/m QA-NEW06), meten en de pilot |
| 9 | Beoordelen op drie niveaus |
| 10 | Technische feiten uit de documenten |
| 11 | Leemtes en open vragen, met voorstellen |
| 12 | Verantwoording |

---

## Deel 1 — Bronnen en status

### 1.1 Gelezen pagina's

Alle pagina's zijn op 18-12-2026 rechtstreeks uit Notion gelezen (alleen lezen, niets gewijzigd).

| Afkorting | Notion-pagina (titel) | Pagina-id | Laatst bewerkt (UTC) | Actueel inhoudslabel in de pagina | Gebruikt voor |
| --- | --- | --- | --- | --- | --- |
| M | 00 — LEES EERST \| Dear Chapter — Master Production Standard & Handover V1.1 | `43811982eef48172a7dafa7e7cc4ab12` | 2026-12-16T11:00:59.447Z | 'Actuele overdracht — 16 december 2026'; prompttemplate 'V1.1'; lengteprofielen 'V0.1' | Leidend voor alles |
| VF | 08 — Visual Framework \| Working Draft V0.1 | `43511982eef48123907fdc0ed50eb7e6` | 2026-12-16T11:01:27.807Z | De titel zegt 'Working Draft V0.1', maar de inhoud is nieuwer: 'LEIDENDE AANVULLING […] (16 december 2026)' en 'LEIDEND — Visual & Spread Layout Standard V1.0 \| Besluit 16 december 2026'. Verder 'Cover Design Framework V0.1' (15 december 2026) en historische blokken van 13 december 2026 | Stijl, opmaak, referenties, VS01–VS10, kaft |
| BP | 03 — AI Book Production System \| Technical & Editorial Blueprint V1 | `43511982eef481f698a8e2b6bb4336af` | 2026-12-16T11:01:31.527Z | 'Aanvulling 16 december' en 'Actuele architectuur — geconsolideerd ontwerpvoorstel (13 december 2026)' gelden; de rest noemt de pagina zelf historisch | Promptcompiler, kwaliteitscontrole in drie niveaus, prijzen en kosten |
| HUB | Children's Books — Product Development | `43411982eef48188a0a5c425de278753` | 2026-12-16T11:01:26.033Z | 'LEES EERST — Actueel hervatpunt 16 december 2026 (leidend)'; alles daaronder is historisch | Stand van het project |
| EF | 07 — Editorial Framework \| V0.1 & eerste schrijfexperiment | `43511982eef48161a4ecde30d017f78c` | 2026-12-16T11:01:29.795Z | 'Aanvulling 16 december — Tekstlengte en manuscriptintegriteit'; 'Editorial Framework V1.0 — voorlopige werkstandaard' | Alleen: tekst in de prompt, tekstloze spread, pilot, de ernstniveaus van de redactionele controle, en het uiterlijk van Mila |
| PL | 06 — Personalization Logic \| Working Draft V0.1 | `43511982eef481969203e472e0e6cc07` | 2026-12-13T18:27:30.819Z | De titel zegt 'Working Draft V0.1', maar de inhoud is nieuwer: 'Personalization Logic V0.2 — geconsolideerde werkbasis' en 'Aanvulling — creatieve vrijheid en overdracht naar fase 3 (13 december 2026)'. De pagina gaat over de vragenlijst en de personalisatie | Alleen: de pilot ('Kwaliteitsdoel eerste 10–20 betaalde orders'), en wat de werkbrieven zeggen over het uiterlijk van Sophie en Noah en over ontbrekende kenmerken |
| WS | 09 — Webshop & Hero \| Shopify-implementatie Dear Chapter | `43711982eef4812b8122f0d52e76df0a` | 2026-12-16T12:04:38.021Z | Stand 15 december 2026, bijgewerkt tot en met 16 december | Alleen: feiten over de bestanden van Noah spread 1, de belofte 'geen foto nodig', de omvang van het boek, en het palet en de lettertypes van de website (ter afbakening) |

Controle bij het lezen:

- De tekst van alle zeven pagina's is byte voor byte gelijk aan de kopie van 17-12-2026. Sinds 16-12-2026 is er
  in Notion dus niets aan deze pagina's veranderd.
- Geen enkele pagina kwam afgekapt binnen. Notion markeert alle zeven als niet geverifieerd ('unverified').
- In de pagina's staan geen afbeeldingen of bestanden, alleen bestandsnamen. Notion zegt dat zelf:
  "Bestanden zijn niet door deze Notion-write als binary opgeslagen." (M§E),
  "Niet beweren dat afbeeldingen al in Notion staan." (VF§L1) en
  "Niet alle afbeeldingen zijn binair gearchiveerd in Notion." (HUB§16-12).

### 1.2 Welke tekst geldt

1. De Master is leidend: "Waar dit document een expliciet nieuw besluit bevat, prevaleert dat boven oudere
   tegenstrijdige voorstellen." (M, inleiding).
2. Het nieuwste inhoudslabel in een pagina wint van de paginatitel.
3. In het Visual Framework gelden de twee blokken van 16 december. De aanvulling zegt: "Deze aanvulling
   vervangt alleen tegenstrijdige oudere verplichtingen (plantje op iedere spread, vaste layout overal);
   overige standaarden en testhistorie blijven gelden." (VF§LA). Het blok 'Actuele stijlkeuze — 16 december
   2026' is vervangen door het besluit erboven (VF§L).
4. In de Blueprint gelden de aanvulling van 16 december en het blok van 13 december: "Dit blok heeft voorrang
   boven de historische blauwdruk hieronder." (BP§ARCH). Over de rest: "oudere agenttelling, vaste
   scoregrenzen, kosten en promptarchitectuur zijn niet bindend." (BP§ARCH, onder 'Afbakening en hervatpunt').
5. De Master noemt zichzelf een werkstandaard: "Dit is een geconsolideerde werkstandaard, geen garantie op
   foutloze generatie of gevalideerde productie." (M, inleiding).

### 1.3 Verwijzingen naar plekken in Notion

| Verwijzing | Plek |
| --- | --- |
| M§A t/m M§I | De secties A t/m I van de Master (A bronregister, B product en redactie, C woordenaantal, D visuele merkstandaard, E referenties, F promptbron, G manuscripten en scènenotities, H kwaliteitspoorten, I hervatprotocol) |
| VF§LA | Visual Framework, 'LEIDENDE AANVULLING — Gepersonaliseerde paginaornamenten, scènes en promptpariteit (16 december 2026)' |
| VF§L | Visual Framework, 'LEIDEND — Visual & Spread Layout Standard V1.0', het besluit bovenaan |
| VF§L1 t/m VF§L7 | De zeven paragrafen van dat leidende blok: 1 referentieregister, 2 vergelijking, 3 art direction, 4 spread layout, 5 promptarchitectuur, 6 integratie en QA, 7 eerstvolgende tests |
| VF§AS | Visual Framework, 'Actuele stijlkeuze — 16 december 2026' (vervangen door VF§L) |
| VF§H4.1 t/m VF§H4.4b | Visual Framework, de historische blokken van 13 december 2026. Notion gebruikt de nummers 4.2 en 4.3 elk twee keer; daarom staat er steeds een woord bij: VF§H4.1 ('Bronnencheck en actuele shortlist'), VF§H4.2 testopzet ('Voorgestelde testopzet'), VF§H4.3 opmaak ('Boekopmaak en formaat'), VF§H stijlproef ('4.2 — Visuele stijlproef Sophie'), VF§H4.3 slaapkamer ('Consistentietest 02: slaapkamer'), VF§H4.4, VF§H4.4a en VF§H4.4b (de keukentests) |
| VF§4.5A t/m VF§4.5G | Visual Framework, '4.5 — Cover Design Framework V0.1', onderdelen A t/m G |
| BP§16-12 | Blueprint, 'Aanvulling 16 december — Gemeenschappelijke promptcompiler en hervatstatus' |
| BP§QC | Blueprint, 'Kwaliteitscontrole en verbetercyclus — expliciete eis van [de eigenaar]' (13 december 2026) |
| BP§ARCH | Blueprint, 'Actuele architectuur — geconsolideerd ontwerpvoorstel (13 december 2026)', met de onderdelen 'Eén systeem, vijf samenhangende gebieden' en 'Afbakening en hervatpunt' |
| BP§H1 t/m BP§H7 | Blueprint, de historische paragrafen 1 t/m 7 (1 brongegevens, 2 kostenscenario, 4 editorial standard, 5 workflow, 6 visual consistency, 7 quality gates) |
| BP (Status), BP (prijshypothese), BP (Print API-uitbreidingen) | Blueprint, de historische blokken 'Status', 'Commerciële prijshypothese — 13 december 2026' en 'Print API — uitbreidingsmogelijkheden en upsells (14 december 2026)', met daaronder het besluit over drie pakketten |
| HUB§16-12 | Projecthub, 'LEES EERST — Actueel hervatpunt 16 december 2026 (leidend)' |
| HUB (historisch blok) | Projecthub, de oudere blokken daaronder (hervatpunten, projectstatus en ontwikkelstrategie van 13 en 14 december 2026, met daarin 'Kwaliteits- en leerprincipes') |
| EF§16-12, EF§V1 | Editorial Framework, 'Aanvulling 16 december — Tekstlengte en manuscriptintegriteit' en 'Editorial Framework V1.0 — voorlopige werkstandaard' |
| EF (review van Noah C), EF (schrijfexperiment Mila) | Editorial Framework, 'Editorial Review — Hertest 02C (13 december 2026)' en 'Schrijfexperiment 03 — Mila, nieuw fictief contrastprofiel (13 december 2026)' |
| PL§pilot, PL (Story Brief Noah), PL (Story Brief Sophie), PL (analyse Noah), PL (V0.2) | Personalization Logic, 'Kwaliteitsdoel eerste 10–20 betaalde orders', 'Noah — Story Brief V0.1 (voorlopig, conditioneel)', 'Story Brief — Sophie V0.1 (eerste complete handmatige werkbrief, geen manuscript)', 'Feedback en research' bij de eerste analyse van Noah, en 'Personalization Logic V0.2 — geconsolideerde werkbasis' |
| WS§1, WS§3, WS§5, WS§5b, WS§5d, WS§8 | Webshop-pagina, paragraaf 1 (stand in het kort), 3 (merkidentiteit), 5 (afbeeldingen), 5b (versie B van de hero), 5d (sectie 2 van de homepage) en 8 (openstaand) |
| Opdracht | `docs/OPDRACHT-AUTONOME-PRODUCTIE-ENGINE.md` in deze repository. Dit is geen Notion; het staat er steeds bij |

Historische blokken (VF§H, BP§H) tellen als HYPOTHESE, tenzij een leidend blok hetzelfde opnieuw vastlegt.

---

## Deel 2 — De keten van beeldproductie

### 2.1 De keten zoals die in Notion staat

Letterlijk (VF§L6, status VASTGESTELD als werkwijze):

"Workflow: goedgekeurd manuscript + Story Bible → storyboard/scene brief met layoutplan → projectreferenties
laden → Nano Banana-poging → canon/style/layout/narrative review → gerichte revisie met regressiecheck →
goedgekeurde artworkversie → typesetting → integrale spread- en boekreview → menselijke vrijgave →
PDF/preview."

Erbij staat: "Geen nieuwe projectfase of extra losse app." en "Coverregels sectie 4.5 blijven leidend voor
aparte kaftcompositie." (VF§L6). De kaft heeft dus een eigen keten; die staat in deel 7. De bestaande opslag en
de bestaande beoordelingen worden hergebruikt: "Hergebruik centrale opslag en reviewrecords" (VF§L6).

| Nr | Stap | Wat Notion erover vastlegt | Status |
| --- | --- | --- | --- |
| 1 | Goedgekeurd manuscript en Story Bible | "Start altijd met juiste project-ID, intakeversie, Story Brief, manuscriptversie, style/layout-configuratie en relevante canonassets." en "Bij ontbrekende toegang of asset: meld concreet wat ontbreekt, niet gokken." (M§A). "Houd manuscriptversies intact; wijzig tekst alleen als aparte redactionele revisie, met reden en menselijke goedkeuring. Beeldmodel schrijft nooit zelfstandig verhaaltekst." (M§B) | VASTGESTELD |
| 2 | Storyboard: per spread een scene brief met layoutplan | De velden staan in deel 3. Notion noemt een beoordeling van het storyboard ("with storyboard review", M§G) maar beschrijft die niet. Historisch: "Freeze tekst/storyboard vóór illustratie, tenzij formele revisie downstream artefacten ongeldig maakt." (BP§H5, HYPOTHESE) | VASTGESTELD als stap; de inhoud van de beoordeling: niet in Notion |
| 3 | Projectreferenties laden | Per generatie gaan de referenties mee in vaste rollen (deel 4). "Project-specific approved character, location and object references govern identity and continuity." (template V1.1). Een onbekend asset telt nooit als goedgekeurd (QA-NEW06) | VASTGESTELD |
| 4 | Generatiepoging | De prompt komt uit de ene promptcompiler (deel 5), die een prompt met open invulvelden weigert (QA-NEW06). Productie maakt alleen het beeld, zonder letters (`ARTWORK_ONLY`). "Leg de volledige samengestelde prompt, modelversie, instellingen, assetversies en kosten per poging vast." (VF§L5) | Stap en vastlegging VASTGESTELD; de modelkeuze VOORLOPIG (deel 10) |
| 5 | Beoordeling van canon, stijl, opmaak en verhaal | De poorten VS01–VS05, VS07, VS08 (het bestand), QA-NEW03 en QA-NEW04 (deel 8). Eerst beoordeelt een AI zelfstandig, daarna een mens: "Beoordeel beeld eerst zonder menselijke foutlabels; vergelijk daarna tegen menselijke annotaties." (VF§L6) | VASTGESTELD |
| 6 | Gerichte revisie met regressiecontrole | Na elke correctie opnieuw controleren of wat goed was, goed is gebleven (VS10). "Voor kritieke fouten menselijke vrijgave en begrensde retries; bij falen blokkeren/handmatig beoordelen." (BP§QC). Hoeveel pogingen: niet in Notion | VASTGESTELD |
| 7 | Goedgekeurde artworkversie | "one spread at a time, QA before promotion to canon" (M§I, punt 2). Een goedgekeurd beeld mag daarna als bewijs van continuïteit dienen voor volgende spreads | VASTGESTELD |
| 8 | Typesetting | De tekst komt uit het bronmanuscript en wordt door gewone code gezet, als aparte laag (deel 6). "Production default artwork-only + deterministic renderer (approved licensed font, exact text, spacing, layout)" (M§F) | VASTGESTELD |
| 9 | Beoordeling van elke spread en van het hele boek | VS06, VS09, QA-NEW01, QA-NEW02 en QA-NEW05 (deel 8 en 9). "Review every spread and entire sequence/cover." (M§H) | VASTGESTELD |
| 10 | Menselijke vrijgave | "human review before release" (M§H). "Geen fictieve totaalscores of ongetoetste automatische vrijgave." (VF§L6) | VASTGESTELD |
| 11 | PDF en preview | De maten van het drukbestand volgen de drukker: "uiteindelijke afloop, veilige marges, rug en bestandsformaat volgens actuele drukkerstemplate" (VF§L4). VS08 controleert de export | VASTGESTELD als stap; de maten staan niet in Notion (deel 10) |

Welke poort bij welke stap hoort, is AFGELEID: Notion noemt de stappen en de poorten, maar koppelt ze niet
uitdrukkelijk aan elkaar. De tabel noemt per stap de belangrijkste poorten. De volledige verdeling staat in de
kolom 'Wanneer' van deel 8.5 en 8.7: daar komen VS03, VS05, VS07 en QA-NEW04 in stap 9 terug en hoort QA-NEW02
ook bij stap 2. Bij verschil geldt die kolom.

### 2.2 Drie niveaus van controle

De eigenaar eist een controle die verder gaat dan losse beelden (BP§QC, VASTGESTELD):

"Drie niveaus: (1) individuele scène versus brief (2) vergelijkende continuïteitsanalyse van relevante beelden
en vaste referenties, met onderscheid bedoelde veranderingen versus fouten (3) integrale boekreview over
tijdlijn, verhaal, alle spreads en terugkerende entiteiten."

De aanleiding staat erbij: "AI miste eerder deze afwijkingen; menselijke onafhankelijke beoordeling en meetbare
detectiekwaliteit zijn daarom noodzakelijk." Deel 9 werkt de drie niveaus uit.

### 2.3 Regels die voor de hele keten gelden

| Regel | Bron | Status |
| --- | --- | --- |
| Handmatige route en API-route gebruiken dezelfde promptbron en leggen hetzelfde vast: "Handmatig importeren bewaart dezelfde manifest/provenance als API." | M§F | VASTGESTELD |
| Lab en productie delen één backend: "Lab and production share backend." Het Lab is "niet een tweede generator of wegwerpapplicatie" | M§H, BP§ARCH | VASTGESTELD |
| "Productie gebruikt alleen expliciet vrijgegeven configuraties; experimenten mogen handmatig starten, instellingen aanpassen, resultaten importeren en vergelijken." En: "Klant- en testprojecten gescheiden; nieuwe productieversie niet automatisch uit experiment." | BP§ARCH | VOORLOPIG |
| Niets wordt vanzelf standaard: "no automatic model learning or prompt promotion" en "Alleen na hertest en expliciete vrijgave nieuwe versie van prompt/referenties/QA/configuratie." | M§H, BP§QC | VASTGESTELD |
| Alles blijft bewaard: "Behoud originele en afgekeurde beelden.", "Bewaar eerste resultaten, ook afgekeurde." en "Keep old results and original sources." | BP§QC, VF§L7, M§I (punt 4) | VASTGESTELD |
| Geen echte kindgegevens in tests: "Geen echte kinderdata in experimenten zonder passende grondslag en providercontrole." | M§A | VASTGESTELD |
| De modules van de beeldketen: "storyboard (manuscript naar scènes), referentiebeheer, illustratie (inclusief promptopbouw en correcties), layout/export" | BP§ARCH | VOORLOPIG |
| Gewone code stuurt de keten aan: "Gewone software voert productieworkflow uit, kiest goedgekeurde configuratie, haalt relevante context op, bewaakt status, afhankelijkheden, versie, pogingen, kosten en menselijke vrijgave." | BP§ARCH | VOORLOPIG |
| Kwaliteitscontrole loopt door alle modules heen; er is geen verplichte aparte agent per taak: "Geen verplicht afzonderlijk agent per taak." | BP§ARCH | VOORLOPIG |
| Alleen de context die nodig is, en versies die niet meer veranderen: "Gebruik alleen relevante context en immutable versies." | BP§H5 | HYPOTHESE (historisch) |
| Beelden in de webshop zijn voorbeelden, geen bewijs: "Show AI-sfeerbeelden as examples, not real customer reactions or proof of print quality." | M§H | VASTGESTELD |

### 2.4 Wat per poging wordt bewaard

Letterlijk (BP§QC, VASTGESTELD): "Lab bewaart per poging: project/scene ID, versies van bron en referenties,
prompt, instellingen/model, output, AI-review vóór menselijke feedback, menselijke observatie,
foutlocatie/bewijs, severity, gemiste/onterechte meldingen, mogelijke oorzaak (hypothese), wijziging,
vervolgresultaat, kosten en menselijke tijd."

De Master voegt toe wat bij de prompt wordt bewaard: "preserve assembled prompt, prompt hash, model response,
generated image, reviewer, corrections, costs and timestamps" (M§F, onder 'Prompt manifest'). De velden van het
manifest staan in deel 5.5.

---

## Deel 3 — Storyboard en scene brief

### 3.1 Wat Notion wel en niet geeft

Notion bevat geen los schema met de naam scene brief. De velden hieronder zijn samengebracht uit vier plekken:

1. de lijst van wat aan een generatie wordt doorgegeven (VF§L5): "Aan generatie doorgeven:
   style_reference_ids, layout_reference_ids, character_reference_ids, location_reference_ids,
   object_reference_ids, scene_brief_id, manuscript_version, spread_index, intended_changes, locked_elements,
   output_ratio, text_safe_zone, gutter_safe_zone.";
2. het promptmanifest (M§F), dat Notion zelf een "technisch voorstel, implementatie nog open" noemt;
3. de twaalf invulvelden van prompttemplate V1.1 (M§F), hier P01 t/m P12 genoemd;
4. de besluiten van de eigenaar over paginaornamenten en vernieuwing per scène (M§D).

Een ouder voorstel noemde per scène al "illustration brief, state in/out, prop IDs, locks" (BP§H5, HYPOTHESE).

De veldnamen komen letterlijk uit Notion. Het samenvoegen tot één tabel is AFGELEID. De opdracht van de
eigenaar noemt dezelfde onderwerpen als minimum voor elke scène (Opdracht, onderdeel Storyboard).

### 3.2 De velden van een scene brief

| Veld (naam uit Notion) | Wat het is | Waarden en regels uit Notion | Bron | Status |
| --- | --- | --- | --- | --- |
| `scene_brief_id` | Sleutel van deze scene brief | — | VF§L5, M§F | VASTGESTELD (staat in de doorgeeflijst) |
| `project_id`, `intake_version`, `story_bible_version`, `manuscript_version` | Bij welk project en welke versies van de bron de scène hoort | Altijd de juiste versies gebruiken (M§A); projecten blijven gescheiden: "Require project/profile isolation." (M§F) | M§A, M§F | VASTGESTELD |
| `spread_index` | Nummer van de verhaalspread | Telt verhaalspreads, geen fysieke pagina's: "Dit betreft narratieve spreads, niet fysieke paginatelling; front-/backmatter en drukkerimpositie apart." (M§C). AFGELEID: die zin gaat in M§C over de lengteprofielen; de Master nummert de spreads ook zo ('Sophie spread 1', M§I) | VF§L5, M§C | VASTGESTELD als veld |
| `exact_story_text`, `word_count` | De exacte goedgekeurde tekst van deze spread en het aantal woorden | Tekst letterlijk uit het manuscript, met de alinea-indeling uit het Editorial Framework: "Exact original paragraph breaks remain in Editorial Framework; use that source for layout." (M§G). Telregel: "Nederlandse woordtokens inclusief interne apostrof/koppelteken, interpunctie niet apart, titel uitgesloten" (M§C) | M§F, M§C, M§G | Tekst VASTGESTELD; manifestveld HYPOTHESE |
| `age_profile` | Leeftijdsprofiel van het kind | Kandidaatprofielen V0.1 voor 2, 3 en 4–5 jaar (M§C); zie deel 6.6 | M§F, M§C | VOORLOPIG |
| Verhaalcontext (invulveld P04) | Goedgekeurde story brief, leeftijd, babystatus en tijdlijn | `[APPROVED STORY BRIEF, AGE, BABY STATUS, TIMELINE]`. Babystatus in de voorbeelden: Sophie "zusje al geboren", Noah "baby op komst" (M§G). Een vaste lijst van waarden: niet in Notion | M§F, M§G | VASTGESTELD als invulveld |
| `narrative_beat` (invulveld P05) | Narratieve functie: één concreet verhaalmoment | "ONE CONCRETE NARRATIVE BEAT"; "Geef elke spread een nieuwe betekenisvolle prikkel." (M§D) | M§F, M§D | VASTGESTELD |
| `time_and_location` (P05, P04, P07) | Locatie, tijdstip en plaats in de tijdlijn | Licht past bij het tijdstip (VS07). Een uniek verhaalobject komt pas in beeld nadat het in het verhaal is ontstaan (3.7) | M§F, VF§L6 | VASTGESTELD |
| `characters_and_poses` (P05) | Wie in beeld is en wie bewust buiten beeld blijft; per personage handeling, emotie, lichaamstaal en blikrichting | "ACTION, EMOTION, BODY LANGUAGE, GAZE". Alleen bevestigde gezinsleden (VS04: "geen extra gezinsleden"). Zie 3.6 | M§F, M§D | VASTGESTELD |
| Camera en compositie (P05, 'FRAMING') | Kadrering en camerastandpunt | "Geen verplichte vaste camerahoek of compositie op iedere spread." (M§D). "Camerawissels zijn toegestaan wanneer gepland en verhaalmatig functioneel." en "bij dezelfde locatie ruimtelijke geometrie en objectcontinuïteit behouden" (VF§L3). Standaard: "tekst links, primaire verhalende actie rechts, als standaard" (VF§L4) | M§D, VF§L3, VF§L4 | VASTGESTELD |
| `props` | Relevante objecten in de scène | Terugkerende objecten blijven gelijk (VS03). "Geen willekeurige herinrichting of nieuwe objecten puur voor variatie." (M§D) | M§F, M§D | VASTGESTELD |
| `locked_elements` (P07) | Wat in deze scène niet mag veranderen | `[CHARACTER, CLOTHING CONTEXT, ROOM GEOMETRY, PROPS, LIGHT/TIME, OTHER RELEVANT CANON]`. "Houd canonidentiteit, ruimte, meubels, relevante objecten en licht/tijdlijn intact tenzij bedoelde wijziging." (M§D) | M§F, M§D, VF§L5 | VASTGESTELD |
| `intended_changes` (P06) | Wat bewust anders is dan in de vorige spread | `[SPECIFIC CHANGES]`. "Noteer locked_elements en intended_changes; vergelijk vorige én overige relevante spreads." (M§D). Het manifest schrijft dit veld als `intentional_changes` (zie de opmerking onder de tabel) | M§F, M§D, VF§L5 | VASTGESTELD |
| Scènespecifieke uitsluitingen (P12) | Wat in deze scène uitdrukkelijk niet in beeld mag | `[SCENE-SPECIFIC NEGATIVES]`. Het manifest heeft hiervoor geen veld | M§F | VASTGESTELD als invulveld |
| `layout_type` (P08) | Layouttype van de spread | `TEXT_PLUS_ART` of `FULL_ART` (3.3) | M§F | VASTGESTELD |
| `text_safe_zone` | Het vlak dat vrij blijft voor de tekst | Startwaarden in deel 6.2. Eenheid en vorm van het veld: niet in Notion | VF§L5, M§F | VASTGESTELD als veld; de waarden HYPOTHESE |
| `gutter_safe_zone` | De zone rond de middenvouw waar niets kritieks mag staan | De vouw ligt op x=50% (VF§L4). Breedte van de zone: niet in Notion | VF§L5, M§F | VASTGESTELD als veld |
| `accent_brief` (P09) | Het gepersonaliseerde paginaornament | Een goedgekeurd subtiel motief of `NONE` (3.5) | M§F, M§D | VASTGESTELD |
| `render_mode` (P10) | Tekstmodus van de generatie | `MANUAL_PREVIEW_WITH_TEXT` of `ARTWORK_ONLY` (3.4) | M§F | VASTGESTELD |
| `output_ratio`, `target_resolution`, `expected_output` | Gewenste verhouding, gewenste resolutie en verwachte uitvoer | Verhouding 2:1. Resolutie in de template: "highest available resolution". Wat `expected_output` precies bevat: niet in Notion | VF§L5, M§F | `output_ratio`: VASTGESTELD (staat in de doorgeeflijst; 2:1 is de vaste basis, M§D). `target_resolution` en `expected_output`: HYPOTHESE (manifestvelden) |
| `style_reference_ids`, `layout_reference_ids`, `character_reference_ids`, `location_reference_ids`, `object_reference_ids` | Welke referenties bij deze scène horen, per rol | Zie deel 4 | VF§L5 | VASTGESTELD |
| `style_profile_version`, `layout_profile_version`, `prompt_template_version` | Met welke merkprofielen en welke templateversie is gewerkt | Zie deel 5 | M§F | HYPOTHESE (manifestvelden); het gebruik van versies is VASTGESTELD |

Opmerking over één naam. Notion schrijft hetzelfde veld op drie manieren: `intended_changes` (VF§L5 en M§D),
`intentional_changes` (manifest, M§F) en `intentional_change` (in het logboek van een bevinding, VF§L6). De
template gebruikt de woorden 'INTENDED CHANGES'. VOORSTEL: gebruik overal `intended_changes` voor de lijst in de
scene brief en `intentional_change` alleen als ja/nee-kenmerk van een bevinding.

Opmerking over de status. De kolom 'Status' zegt of het gegeven er volgens Notion moet zijn. Dat is iets anders
dan de naam van het veld. Een naam ligt alleen vast waar die ook in de doorgeeflijst van VF§L5 staat
(`scene_brief_id`, `manuscript_version`, `spread_index`, `intended_changes`, `locked_elements`, `output_ratio`,
`text_safe_zone`, `gutter_safe_zone` en de vijf lijsten met referenties). De andere namen, zoals
`narrative_beat`, `time_and_location`, `characters_and_poses`, `props`, `layout_type`, `accent_brief` en
`render_mode`, komen alleen uit het manifest. Dat noemt Notion een voorstel: die namen zijn HYPOTHESE en mogen
bij de bouw nog veranderen. Het gegeven zelf niet, want de template vraagt erom.

### 3.3 Layouttypen

Notion kent precies twee layouttypen (M§F, invulveld P08).

| Waarde | Betekenis | Regels | Status |
| --- | --- | --- | --- |
| `TEXT_PLUS_ART` | De standaard: tekstzone links, verhalende scène rechts | "For text-plus-art, reserve approx. 35–38% of the spread at left for a light warm ivory paper zone, with natural painterly transition to the right-side narrative scene; adapt to exact text length and gutter safety." (template V1.1). Maten in deel 6 | VASTGESTELD |
| `FULL_ART` | De hele spread is illustratie | "Full-art spread is expliciet optioneel layouttype, alleen bij bewuste narratieve keuze." (M§D). "Variatie per spread en optioneel woordloze full-art spreads." (VF§LA). "Een enkele korte of woordloze spread mag, als beeld de handeling kan dragen en de plot begrijpelijk blijft" (M§C). "Een tekstloze spread kan als narratief gemotiveerde keuze." (EF§16-12) | VASTGESTELD |

Niet in Notion: of een `FULL_ART`-spread ook tekst mag dragen en hoe die dan wordt gezet. De Master (M§D) en
de template noemen full-art zonder iets over tekst te zeggen; alleen de aanvulling in het Visual Framework
(VF§LA) noemt full-art samen met woordloos. Zie deel 11, punt 9.

### 3.4 Tekstmodus van de generatie

| Waarde | Betekenis | Regels | Status |
| --- | --- | --- | --- |
| `ARTWORK_ONLY` | Het beeldmodel maakt alleen het beeld, zonder letters. Gewone code zet de tekst er later op | "In artwork-only mode render no lettering; reserve the same typesetting zone. The production renderer will typeset the exact approved text separately." (template V1.1). "Production default artwork-only + deterministic renderer" (M§F) | VASTGESTELD als standaard voor productie |
| `MANUAL_PREVIEW_WITH_TEXT` | Alleen voor handmatige proeven: het beeldmodel zet de exacte tekst zelf in het beeld | "Manual mode includes exact story text for webshop experiments, visual text-check required." (M§F). "alleen voor handmatige visuele tests mag de exacte goedgekeurde Nederlandse verhaaltekst direct aan het beeldmodel worden gegeven met typografie-instructies; beoordeel spelling en tekstplaatsing afzonderlijk." (VF§L5) | VASTGESTELD als uitzondering voor proeven |

### 3.5 Het gepersonaliseerde paginaornament

Besluit van de eigenaar (M§D, 'Nieuw besluit [de eigenaar] — gepersonaliseerde paginaornamenten'; VASTGESTELD):

| Regel | Letterlijk |
| --- | --- |
| Geen vast plantje voor elk boek | "de bladertak van Noah is een mooi voorbeeld van organische omlijsting, geen universeel verplicht plantje" |
| Het accent past bij het kind | "Iedere boekidentiteit krijgt een passend subtiel accent afgeleid van bevestigde interesses, leefwereld, verhaal of passende neutrale decoratie." |
| Voorbeeld Sophie | "Sophie: kleine getapete schetsjes/tekeningen boven de tekst, niet altijd tijgers." |
| Voorbeeld Sophie, spread 1 | "Voor Sophie spread 1 liever eenvoudige bestaande dieren-/bloemenschetsjes als decoratief motief, niet de latere centrale tijgertekening of een door AI verzonnen familiefoto." |
| Voorbeeld Noah | "Noah: bladertak mag behouden worden; eventueel klein autogerelateerd motief als expliciete keuze." |
| Andere kinderen | "Andere kinderen: passende subtiele motieven, niet standaard kopiëren." |
| Niet verplicht op elke spread | "Accent hoeft niet op elke spread; kan variëren binnen dezelfde stijl, schaal en plaatsingslogica." |
| Het ornament is geen gebeurtenis | "Ontwerpornament ≠ feitelijke gebeurtenis in verhaal." |
| Vier verboden | "Geen visuele spoiler, verwarrende herhaling van een uniek verhaalobject vóór zijn ontstaan, onjuiste familieafbeelding of nieuw onbevestigd persoonlijk detail." |
| Ondergeschikt aan de tekst | "Accent ondersteunt tekst, neemt niet een groot deel van tekstzone in. Bewaak rustige ruimte en visuele hiërarchie." |
| Les uit de proef IMG_8990 | "neem principe over, niet exacte schaal" |

De template herhaalt dit in het Engels (blok B08): "Never force a universal botanical branch, duplicate the
unique plot object before its introduction, or add unconfirmed family members. Do not make the ornament a
second narrative scene."

Over de plek en de uitvoering zegt VF§L4 (onder 'Botanisch motief') iets over de bladertak: die staat
"linksboven", is "zacht geschilderd, geïntegreerd met papierzone en rand", is "niet concurrerend met tekst" en is
geen voorwerp in de kamer ("geen letterlijk in kamer hangende boom"). "Laat onder de bladeren voldoende
witruimte." Variatie mag: "kleine variaties toegestaan, geen identieke gestempelde versiering verplicht". Status
van deze regels: VOORLOPIG. De bladertak is als verplichting vervallen (VF§LA); deze regels over plek en
uitvoering zijn niet uitdrukkelijk ingetrokken. AFGELEID: ze gelden ook voor een ander accent. Voor Sophie noemt
de Master de plek "boven de tekst" (M§D); dat past daarbij.

Dezelfde alinea vroeg om een "Terugkerende familie van botanische accenten, passend bij setting/jaargetijde"
(VF§L4). De aanvulling erboven (VF§LA) en het besluit in de Master (M§D) laten het accent nu het kind en het
verhaal volgen. AFGELEID: deze zin geldt alleen nog voor een boek waarin het gekozen motief botanisch is, zoals
de bladertak bij Noah. Wat blijft, is het idee van een familie: de accenten van één boek horen bij elkaar in
stijl, schaal en plek (M§D, de regel 'Niet verplicht op elke spread' hierboven).

Wie het motief goedkeurt en hoe het uit de intake wordt afgeleid: niet in Notion (deel 11, punt 12).

### 3.6 Vernieuwing per scène

Besluit van de eigenaar (M§D, 'Nieuw besluit [de eigenaar] — visuele vernieuwing per scène'; VASTGESTELD):

- "dezelfde wereld betekent niet bijna dezelfde afbeelding."
- "Verander niet alleen hoofdhandeling kind, maar waar verhaalfunctie vereist ook lichaamstaal, positie,
  hoofdhoek, blik, gebaren, uitdrukkingen en microacties van andere zichtbare personages."
- "Wissel camerakadrering doelbewust als passend; niet dwingen bij stille of minimalistische momenten."
- "Geef elke spread een nieuwe betekenisvolle prikkel."
- "Houd canonidentiteit, ruimte, meubels, relevante objecten en licht/tijdlijn intact tenzij bedoelde wijziging."
- "Geen willekeurige herinrichting of nieuwe objecten puur voor variatie."
- "Check op near-duplicate pose/compositie als aparte QA-signaal, niet automatisch afkeur van bewuste herhaling."

De template zegt hetzelfde (blok B05): "Create a new meaningful visual moment, not a near-duplicate. When
appropriate change the visible family members' poses and interaction, not only the child. Maintain identity and
spatial logic."

Het Visual Framework vat het besluit in één zin samen (VF§LA): "Nieuwe betekenisvolle lichaamstaal en acties per
scène zonder identiteit/ruimtelijke drift."

### 3.7 Tijdlijn, babyfase en veilige situaties

| Regel | Letterlijk of voorbeeld | Bron | Status |
| --- | --- | --- | --- |
| Een uniek verhaalobject niet te vroeg tonen | Bij Sophie spread 1: "no tiger drawing introduced as unique object yet". De proef IMG_8990 ging hier de fout in: die "introduceert de tijgertekening vóór het verhaal die de volgende ochtend laat ontstaan" | M§G, M§C | VASTGESTELD |
| Het storyboard legt timing en terugkerende voorwerpen vast | "storyboard moet de timing en terugkerende attributen vastleggen" | VF§H4.3 slaapkamer | HYPOTHESE (historisch), bevestigd door M§D |
| De babyfase klopt met het verhaal | Fout voorbeeld: "Geboren baby in Noahs voorbereidingsverhaal". Bij Noah: "no baby born yet" | VF§L6 (VS04), M§G | VASTGESTELD |
| Geen extra of verkeerde gezinsleden | VS04: "geen extra gezinsleden"; fout voorbeeld: "copy van Sophie-hond" | VF§L6 | VASTGESTELD |
| De baby is altijd in een veilige, geloofwaardige situatie | "baby in safe appropriate supervised situation (do not invent unsupported care plan; choose visible/ offscreen staging with storyboard review)" | M§G (scènenotitie spread 6) | HYPOTHESE (scènenotitie), zie de opmerking hieronder |
| Geen verzonnen zorgdetails | Het soort voeding niet zelf invullen: "voedingstype niet uit ouderdata afleiden". De uitweg: "Als fles niet gewenst, kies passende ouderbevestigde voeding of scène waarin duidelijk is dat mama net gevoed heeft en pas zo nodig tekst aan." In de test was de fles een uitdrukkelijke keuze: "Flesvoeding alleen expliciete fictieve testkeuze." | VF§H4.4; VF§H4.4b | HYPOTHESE (historisch) |
| Geen merken in beeld; speelgoed zonder merk | "Geen merknamen in commerciële tekst/beeld zonder beoordeling, generiek speelgoed gebruiken." De template verbiedt "branding" in het beeld (blok B11) | BP§H4; M§F | HYPOTHESE (historisch); het verbod in de template is VASTGESTELD |
| Geen klein speelgoed bij een pasgeborene | "Bij illustratie of latere scène geen klein speelgoed aan een pasgeborene geven." | EF (review van Noah C) | HYPOTHESE (redactionele opmerking) |
| Kleding hoort bij scène en tijdstip | "exact clothing per approved scene/time"; fout voorbeeld bij VS07: "verkeerde dagkleding" | M§G, VF§L6 | VASTGESTELD |
| Geen ander verhaal zonder nieuwe versie | "Never switch to dino plot without deliberate new version." | M§G | VASTGESTELD |

Opmerking. De drie regels over de veiligheid van de baby staan in Notion alleen als notitie of historische
opmerking. VOORSTEL: behandel ze in de engine als harde scèneregels, omdat een onveilige situatie met een baby in
een kinderboek niet te herstellen is na druk. De eigenaar beslist.

### 3.8 De scènenotities in de Master

De Master geeft bij de goedgekeurde manuscripten per spread een scènenotitie. Notion zegt erbij: "Scene notes
are implementation proposals, not new text." (M§G). De manuscripten zelf zijn VASTGESTELD ("Approved source
manuscripts (unchanged)"); de notities zijn HYPOTHESE. Ze zijn bruikbaar als eerste testgevallen voor het
storyboard.

Sophie A, 'Sophie en de pannenkoekentijger' (5 jaar, zusje al geboren; 8 spreads, 319 woorden). Voor alle
spreads: "Preserve canonical blue pajamas in bedroom, blue knitted sweater for morning if consistent with
approved references; exact clothing per approved scene/time. Confirm bedroom and kitchen refs. Sophie drawings
accent should fit chronology."

| Spread | Woorden | Scènenotitie (letterlijk) |
| --- | --- | --- |
| 1 | 35 | "bedroom evening; Sophie under duvet, father in doorway, expression disappointed, baby and mother offscreen; no tiger drawing introduced as unique object yet. Use existing bedroom canon, soft warm lamp/night outside, small neutral taped sketches in upper-left page zone if appropriate. This is the next concrete prompt to produce." |
| 2 | 38 | "morning, Sophie drawing at kitchen table, Bo nearby, preserve room and drawing canon; focus on the tiger and interaction, father not necessary focal point." |
| 3 | 39 | "same kitchen, Sophie turns toward father/stove, father responds; dynamic change in their posture and gaze, drawing remains." |
| 4 | 35 | "show finished pancake face and Sophie's deflated reaction; mother feeding baby nearby, safe credible position, no exaggerated distress; preserve food/object timeline." |
| 5 | 44 | "mother close to Sophie, baby still with her, Sophie holding/showing same paper tiger; intended chair shift per manuscript, table/room unchanged; warm responsive body language." |
| 6 | 39 | "new shared playful action at same table, mother makes funny pancake animal, Sophie laughs and Bo tilts head; baby in safe appropriate supervised situation (do not invent unsupported care plan; choose visible/ offscreen staging with storyboard review)." |
| 7 | 48 | "return to established bedroom, Sophie in pajamas, papa nearby and mama in doorway; different action and expression from spread 1; same room geometry and evening light." |
| 8 | 41 | "intimate closing, mother beside Sophie in same bed, paper tiger on nightstand, gentle giggle; no forced promise all worries disappear." |

Noah C, 'Noah en de kleinste coureur' (2 jaar, baby op komst; 6 spreads, 188 woorden; per spread 29, 34, 33,
34, 31 en 27 woorden).

| Spread | Wat Notion vastlegt |
| --- | --- |
| 1 | "Noah spread 1 approved as creative/layout direction" (M§G). Dit beeld is de layoutmaster (deel 4.3) |
| 2 | "Noah upright on knees holding tiny yellow fourth car looking down, mother legs folded to side with hand on pregnant belly and explanatory gesture, father stops racing and rests forearm on raised knee, three prior red/blue/green cars remain visible. Exact room canon from full Noah master, no baby born yet." |
| 3–6 | "Subsequent scenes change all relevant poses naturally." Verdere notities per spread: niet in Notion |

Een volledig ingevulde, concrete prompt staat nergens in Notion. De Master noemt Sophie spread 1 alleen als
eerstvolgende opdracht: "This is the next concrete prompt to produce." (M§G).

---

## Deel 4 — Het referentiesysteem

### 4.1 De rollen

Elke referentie doet mee in een uitdrukkelijke rol. De rollen staan in de doorgeeflijst van VF§L5 en in blok B02
van de template.

| Rol | Naam in de prompt en veld | Wat de rol vastlegt | Bron | Status |
| --- | --- | --- | --- | --- |
| Stijlmaster | `STYLE_MASTER`; `style_reference_ids` | De schildertechniek van het merk: "STYLE_MASTER defines the original Sophie's refined hand-painted gouache-like technique: expressive organic layered brushwork, matte pigment, delicate paper texture, nuanced light, natural semi-realistic anatomy, recognizable age-appropriate faces and rich but controlled materials." | M§F, M§D | VASTGESTELD |
| Layoutmaster | `LAYOUT_MASTER`; `layout_reference_ids` | De opmaak van het merk: "LAYOUT_MASTER defines Noah's calm warm ivory text zone, organic transition into the illustration and refined editorial typography." | M§F, M§D | VASTGESTELD |
| Personagereferenties | `character_reference_ids` | De identiteit van de personages van dit ene project | VF§L5, M§F | VASTGESTELD |
| Locatiereferenties | `location_reference_ids` | De eigen ruimtes van dit project | VF§L5, M§F | VASTGESTELD |
| Objectreferenties | `object_reference_ids` | De eigen terugkerende voorwerpen van dit project | VF§L5, M§F | VASTGESTELD |
| Eerdere illustraties | Onderdeel van de geordende referentielijst | Bewijs van continuïteit: "Previous spreads are continuity evidence, not poses to copy." | M§F | VASTGESTELD |

Hoe de rollen gescheiden zijn, stond het scherpst in het vervangen blok VF§AS: "style_reference_ids bevatten
uitsluitend artistieke techniek; character_reference_ids uitsluitend goedgekeurde identiteit;
location_reference_ids uitsluitend eigen locaties; object_reference_ids uitsluitend eigen terugkerende
objecten." De stijlkeuze van dat blok is vervangen, de scheiding niet: VF§L5 heet 'Promptarchitectuur en
gescheiden referenties' en de template zegt hetzelfde. De oudste formulering is van 13 december: "Scheid
identiteit, stijl, locatie, compositie en handeling." (VF§H stijlproef, HYPOTHESE).

### 4.2 Regels voor het gebruik van referenties

| Regel | Letterlijk | Bron | Status |
| --- | --- | --- | --- |
| Een rol wordt uitdrukkelijk toegewezen | "Een afbeelding mag meer rollen hebben binnen eigen project maar alleen expliciet toegewezen." | VF§L5 | VASTGESTELD |
| Stijl en opmaak van een ander project worden nooit identiteit | "Cross-project stijl/layout mag nooit identiteitscanon worden." | VF§L5 | VASTGESTELD |
| Niets overnemen tussen verhalen | "Geen kopie van gezin, hond, interieur of compositie tussen verhalen.", "Do not copy their family, objects, settings or story into another project." en "Geen herontwerp van Sophie of Noah als inhoudelijke wereld; geen kopie van gezin, hond, huis of verhaal tussen projecten." | M§D, M§F, VF§L | VASTGESTELD |
| Projectreferenties bepalen identiteit en continuïteit | "Project-specific approved character, location and object references govern identity and continuity." | M§F | VASTGESTELD |
| De lijst is geordend, met rol en versie | Invulveld P03 `[ORDERED ASSETS WITH ROLE AND VERSION]`; manifestveld `ordered_reference_assets (IDs, versions, hashes, role per image)` | M§F | VASTGESTELD als eis; de volgorde zelf: niet in Notion |
| Nooit alleen het vorige beeld als referentie | "Voor elke scene oorspronkelijke referenties + relevante vorige goedgekeurde afbeelding + scene brief; nooit alleen vorige beeld als referentie (drift)." Ook: "Vaste referentie per generatie i.p.v. uitsluitend vorige spread." Notion noemt het zelf nog een hypothese: "vaste karakter- en stijlreferentie per spread vermindert drift t.o.v. alleen vorige spread als referentie; nog toetsen" | BP§H6; VF§H stijlproef; VF§H4.2 testopzet | HYPOTHESE (historisch, niet getoetst); sluit aan op de template |
| Waaruit de referenties van een gezin bestaan | "Eerst karakterreferenties per gezin (front/3-kwart/zijaanzicht of goedgekeurd model sheet, uiterlijk, proporties, vaste kleding per dag), stijlkaart, ruimtes/props." | BP§H6 | HYPOTHESE (historisch); de leidende blokken leggen dit niet vast |
| Onbekende kenmerken zijn uitdrukkelijke ontwerpkeuzes | "Onbekende kenmerken als fictieve ontwerpkeuzes expliciet vastleggen; geen echte kinderfoto's." Ook: "ontbrekende visuele eigenschappen expliciet als fictieve ontwerpkeuzes vastleggen" | VF§H4.2 testopzet; EF§V1 | HYPOTHESE (historisch); in EF§V1 VOORLOPIG |
| Zulke keuzes vóór productie laten bevestigen; geen belofte van gelijkenis | "Bevestig illustratieve keuzes bij ontbrekende referenties vóór productie, geen gelijkenisclaim." | PL (Story Brief Sophie) | HYPOTHESE (werkbrief) |
| Een losse referentie voor een voorwerp dat gelijk moet blijven | "Hypothese: losse objectreferentie + expliciete handeling verbeteren continuïteit; nog niet getest." | VF§H4.4 | HYPOTHESE (niet getoetst) |
| Een afgekeurde kaft wordt geen referentie | "Voorkom dat een afgekeurde cover referentie wordt voor binnenillustraties." | VF§4.5E | VOORLOPIG |
| Kaften van anderen zijn geen canon | "Externe coverreferenties alleen als abstracte ontwerpprincipes, niet als productiecanon." | VF§4.5D (CV-11) | VOORLOPIG |
| Een onbekend asset telt nooit als goedgekeurd | QA-NEW06: "no unresolved placeholders or unknown canonical asset treated as approved" | M§H | VASTGESTELD |
| Geen foto's van echte kinderen in tests | "Geen echte kinderfoto's in tests" | HUB (historisch blok), M§A | VASTGESTELD |
| Het product belooft dat er geen foto nodig is | Bij het voorbeeld in de webshop: "Erbij staat 'Dit is Sophie' en 'Geen foto nodig. Jij beschrijft, wij tekenen.'" Met de waarschuwing: "'Geen foto nodig' moet waar zijn voor dit voorbeeld. Is de tekening met een foto gemaakt, dan belooft de hero meer gelijkenis dan een klant met alleen een beschrijving krijgt." | WS§5b | Tekst en waarschuwing op de webshop-pagina; geen besluit in de Master |
| Schermafdrukken zijn geen drukbestand | "Screenshot en ongecontroleerde beeldgeneraties niet als drukbestand." | M§E | VASTGESTELD |

AFGELEID uit de laatste twee regels: personagereferenties ontstaan in deze fase uit een beschrijving en uit
uitdrukkelijke ontwerpkeuzes, niet uit een foto van het kind. Hoe de ouder die keuzes te zien krijgt, hoort bij
de specificatie over intake en personalisatie (`docs/specs/01-intake-en-personalisatie.md`); zie ook 4.6. Die
specificatie meldt dat de vragenlijst een referentiefoto alleen noemt als latere, optionele route, na een
controle op privacy en op de leverancier, en stelt voor in deze fase geen foto's te gebruiken. De pagina van de
vragenlijst is voor dit document niet gelezen.

Hoeveel referenties tegelijk mee mogen, hangt van het model af. Notion noemt alleen voor een ouder model een
grens (deel 10.4). Voor het gekozen model: niet in Notion.

### 4.3 De twee merkmasters

Het besluit waar beide masters op steunen (VF§L, 'Besluit [de eigenaar]' van 16 december 2026; VASTGESTELD):
"behoud de oorspronkelijke artistieke richting van Sophie; neem de opmaak, typografie, rustige tekstzone en
botanische omlijsting van de nieuwe eerste Noah-spread over." De aanvulling van dezelfde dag bevestigt het:
"Noah blijft layoutmaster, Sophie oorspronkelijke stijlmaster." (VF§LA). De botanische omlijsting is daarbij geen
verplichting voor elk boek meer (deel 3.5). Notion zegt erbij wat het besluit niet is: "Dit is een goedgekeurde
creatieve richting, niet bewijs van technisch gevalideerde productiekwaliteit." (VF§L).

**VIS-S01, de stijlmaster.**

| Kenmerk | Wat Notion zegt | Bron |
| --- | --- | --- |
| Rol | "Primaire stijlmaster en uitsluitend voor Sophie ook personage-/locatie-/objectreferentie voor zichtbare elementen". De Master: "Sophie oorspronkelijke keukenillustratie VIS-S01 blijft artistieke master" en "niet hergebruiken als Noah-familie" | VF§L1, M§D, M§E |
| Bestandsnaam | `IMG_8953(3).jpeg`. In de historische blokken heet hetzelfde beeld `IMG_8953.jpeg` | VF§L1, M§E, VF§H |
| Maat en kleur | "2816 × 1408 px, RGB"; verhouding 2:1; in de metadata 72 dpi; op 42 × 21 cm ongeveer 170 ppi | VF§L1, VF§L4, VF§H |
| Wat erop staat | "2:1, Sophie met ronde bril en blauwe gebreide trui tekent tijger, Bo links, vader in keuken bakt pannenkoeken, warme daglichtinval, houten tafel en crèmekleurige keuken" | VF§L1 |
| Plaats in het verhaal | "Scene combineert Sophie tekenen en papa bakken, elementen uit spreads 2–3 van Pannenkoekentijger; geen vastgestelde storyboardplaatsing." Het beeld is dus een voorbeeld van de stijl en niet vanzelf spread 2 of 3 van het boek | VF§H stijlproef |
| Stijl in woorden | "organisch gouache-achtig, matte pigmenttextuur, subtiele randen, natuurlijke semirealistische anatomie, genuanceerde huid/licht/materialen, gedempte aardetinten" | M§D |
| Herkomst | Door de eigenaar extern aangeleverd (testblok van 13-12-2026), gemaakt "na prompts voor Nano Banana". "Exacte API-modelversie, instellingen, seed en kosten niet onafhankelijk vastgesteld." | VF§H stijlproef |
| Status | VASTGESTELD als stijlmaster (besluit van de eigenaar van 16-12-2026, VF§L) | VF§L, M§D |
| Beschikbaar? | Nee. Niet in Notion: "Bronbestanden zelf konden niet in Notion worden geplaatst". Niet in deze repository (audit van 18-12-2026, `docs/audit-2026-12-18/matrix-E-G.md`, regel E11). Hash: niet in Notion | VF§L1, audit |

Of `IMG_8953(3).jpeg` en `IMG_8953.jpeg` byte voor byte hetzelfde bestand zijn, staat niet in Notion. De
toevoeging '(3)' wijst op een opnieuw opgeslagen kopie; dat is een vermoeden, geen feit.

**VIS-L01, de layoutmaster.**

| Kenmerk | Wat Notion zegt | Bron |
| --- | --- | --- |
| Rol | "Primaire spread-layoutreferentie; voorlopig ook Noah-canon voor zichtbare personages, woonkamer en speelgoed na bevestiging met volledige bronexport". De Master: "Noah race-spread VIS-L01 is opmaakmaster." | VF§L1, M§D |
| Bestandsnaam volgens het Visual Framework | `IMG_8987.webp`: "Noah spread 1 zoals zichtbaar in screenshot, 706 × 1536 px inclusief telefooninterface"; "Eigen illustratiegebied ongeveer 706 × 353 px, 2:1" | VF§L1 |
| Bestandsnamen volgens de Master | `IMG_8987(1).webp`: "Nieuw ontvangen Noah-screenshot, 706×1536 inclusief telefooninterface; illustratiegebied circa 706×353, geen drukasset". `IMG_8989.webp`: "Volledige Noah race-spread eerder aangeleverd; referentie voor layout en eigen gezin/woonkamer/auto's; controleer originele export en tekst" | M§E |
| Een grotere versie | De webshop-pagina meldt dat spread 1 van Noah op 16-12-2026 in een chat is aangeleverd, 2816 × 1408 pixels. Een bestandsnaam staat er niet bij | WS§5d |
| Wat erop staat | "links lichte tekstzone met groene bladertak, rechts Noah met mama en papa en drie auto's op kleed" | VF§L1 |
| Beperking | "De Noah-bron is een screenshot, geen oorspronkelijke hoge-resolutiegeneratie; fijne textuur, lettertype-identiteit, werkelijke resolutie, kleurprofiel en drukgeschiktheid kunnen daarmee niet definitief beoordeeld worden." | VF§L1 |
| Bekende gebreken in het beeld | "Noahs moeder ligt visueel nabij de middenvouw; controleer uiteindelijke drukmarges." En: "Op de boekenplank in spread 1 staan twee boekjes met onzintekst op de kaft (bijvoorbeeld 'The Niking'); dat valt in een echt boek op." | VF§L4, WS§5d |
| Status | VASTGESTELD als layoutmaster (besluit van de eigenaar van 16-12-2026). Welk bestand het is: niet eenduidig, zie hieronder | VF§L, M§D |
| Beschikbaar? | Nee. Niet in Notion en niet in deze repository (audit, regel E12). Hash: niet in Notion | VF§L1, audit |

Het Visual Framework koppelt VIS-L01 aan de schermafdruk; de Master noemt de schermafdruk "geen drukasset" (M§E)
en noemt daarnaast een volledige export. De Master is leidend, en het Visual Framework vraagt zelf om de export:
"Bewaar originele bestanden duurzaam in projectassets, bij voorkeur originele Noah-export (niet screenshot)."
(VF§L1). AFGELEID: de volledige export van spread 1 is het bedoelde masterbestand. Dat `IMG_8989.webp` die export van
2816 × 1408 is, staat nergens; een mens moet bij het importeren bevestigen welk bestand VIS-L01 is (deel 11,
punt 2). De eerstvolgende test in Notion is precies dit: "haal originele hoge-resolutie-export op, controleer
tekst letterlijk tegen origineel 'Noah en de kleinste coureur' […], bevestig zichtbare personages, woonkamer
en drie auto's als projectcanon." (VF§L7, punt 1).

Over beide masters zegt het Visual Framework: "Beide bestanden daadwerkelijk geopend en visueel beoordeeld." Dat
gebeurde in de sessie waarin het blok is geschreven; voor dit document zijn de bestanden niet gezien. Erbij
staat: "Geen exacte overeenkomstpercentage claimen." (VF§L1).

Stijl en opmaak horen bij elkaar maar komen uit twee beelden: "Sophie is de referentie voor expressieve
verfstreken en materiaaltextuur; Noah voor geïntegreerde layout." En de waarschuwing: "Binnen één boek moet de
techniek veel nauwer overeenkomen dan tussen deze twee voorbeelden; dit vereist nieuwe tests." (VF§L2).

### 4.4 Andere beelden die Notion noemt

| Bestand | Rol of status volgens Notion | Bron |
| --- | --- | --- |
| `IMG_8954.jpeg` (Sophie, slaapkamer) | "Gebruik als slaapkamerreferentie wanneer originele asset bevestigd/beschikbaar; niet nieuw IMG_8990 als vervanging promoten zonder QA". 2816 × 1408 px. Aandachtspunt: er hangt al een tijgertekening aan de muur | M§E, VF§H4.3 slaapkamer |
| `IMG_8957.jpeg` en revisies (Sophie, moeder en baby in de keuken) | "eerdere ruimtelijke drift, V3 nog niet finaal goedgekeurd; controleer werkelijke referentieversie". 2816 × 1408 px | M§E, VF§H4.4 |
| `IMG_8990.webp` (Sophie, slaapkamer, nieuwe proef) | 1536 × 768 px. "tekst 116 woorden niet uit manuscript, stijl iets sterker omlijnd, ornament te prominent, kamer/props en tijdlijn opnieuw controleren. Niet verkoopklaar." Waar de proef wel voor dient: "Wel bruikbaar als experiment met kind-specifieke ornamenten en hogere tekstdichtheid." | M§E, M§C |
| `image(20261215-173640).webp` (Sophie, tuinkaft) | Kandidaat voor de kaft: "toets CV01–12". Zie deel 7 | M§E, VF§4.5 |
| `image(20261215-211831).webp` | "Sophie unboxing AI-sfeerbeeld, geen echte klantreview of fysiek drukbewijs" | M§E |
| `noah_en_de_kleine_brul.png`, `noahs_dino_spoor_in_de_tuin.png` | "Eerder afgekeurde inhoudelijke kopie van Sophie; geen canon, oude stijlkeuze superseded". En: "De afgekeurde Noah-tuinkaft en dino-spread zijn niet langer primaire stijl- of inhoudsreferenties." | M§E, VF§L |
| `IMG_8950.webp` | Een voorbeeld van de gewenste schilderstijl (een voorleesscène), van onbekende herkomst: "Referentie is alleen artistieke richting, niet te kopiëren compositie/personages. Herkomst en rechten niet onderzocht; geen hergebruik als boekillustratie." AFGELEID: geen referentie voor de engine zolang herkomst en rechten niet zijn onderzocht; de stijlmaster is VIS-S01 | VF§H stijlproef |
| `IMG_8951.jpeg` | Eerste keukenresultaat, 2816 × 1408 px; voorloper van de stijlmaster | VF§H stijlproef |
| `image(1).webp`, `image(2).webp` | Keuken met vader en keuken met moeder, beide 2048 × 1024 px. Notion noemt `image(1).webp` "dezelfde afbeelding" als IMG_8953, hier in een kleinere maat | VF§H4.4a, VF§H4.4b |
| `image(3).webp` | Hertest V2, 1408 × 704 px, afgekeurd door de eigenaar. Daarna: "Niet image(2) of image(3) als referentie gebruiken." | VF§H4.4b |
| `image(4).webp` | Hertest V3: "nog niet volledig beoordeeld of geaccepteerd" | HUB (historisch blok) |
| `image(20261215-173330).webp`, `image(20261215-173345).webp` | Twee kaften van anderen (V01 en V02 in de vergelijkingsset): alleen als ontwerpprincipe, niet kopiëren | VF§4.5C |

Geen van deze bestanden staat in Notion of in de repository.

### 4.5 Wat per referentie wordt vastgelegd

Notion noemt twee lijsten. Samen (AFGELEID) geven ze dit register per bestand:

| Gegeven | Master (M§E) | Visual Framework (VF§L1) |
| --- | --- | --- |
| Asset-ID | — | "asset-ID" |
| Oorspronkelijke bestandsnaam | "originele bestandsnaam/hash" | "bestandsnaam" |
| Hash | "originele bestandsnaam/hash" | "hash" |
| Bron of herkomst | "bron" | "herkomst" |
| Formaat en afmetingen | "formaat" | "afmetingen" |
| Model en instellingen | "generatie-instellingen" | "model-ID" |
| Promptversie | — | "promptversie" |
| Rechten | "rechten" | — |
| Versie | "versie" | — |
| Goedkeuringsstatus | "goedkeuringsstatus" | "goedkeuringsstatus" |
| Rol | "expliciete rollen" | "toegestane referentierol" |

De volledige zinnen: "Houd assets duurzaam in projectbestandsopslag met originele bestandsnaam/hash, bron,
formaat, generatie-instellingen, rechten, versie, goedkeuringsstatus en expliciete rollen." (M§E) en "Koppel
asset-ID, bestandsnaam, hash, herkomst, model-ID, promptversie, afmetingen, goedkeuringsstatus en toegestane
referentierol." (VF§L1). Status: VASTGESTELD.

Notion waarschuwt dat het zelf geen archief is: "No guarantee that Notion alone preserves every binary asset,
external chat, exact prompt or code commit; explicit asset archival and repo sync required." (M§I, punt 4).
De projecthub zei het op 13 december al: "Bestanden apart duurzaam opslaan vóór afhankelijkheid van
chatbijlagen." (HUB (historisch blok)).
Welke waarden de goedkeuringsstatus kan hebben: niet in Notion. Van de bestaande beelden is de herkomst niet
volledig: "Sommige exacte originele prompts/modelinstellingen ontbreken nog." (M§E).

### 4.6 Wie mag wat goedkeuren

| Onderwerp | Wat Notion zegt | Status |
| --- | --- | --- |
| Een beeld wordt pas canon na controle | "one spread at a time, QA before promotion to canon" (M§I, punt 2) | VASTGESTELD |
| Vrijgave van een boek | "human review before release" (M§H) | VASTGESTELD |
| Merkmasters | Gekozen bij besluit van de eigenaar (VF§L: "Besluit [de eigenaar]"). Een nieuw beeld vervangt een referentie niet vanzelf: "niet nieuw IMG_8990 als vervanging promoten zonder QA" (M§E) | VASTGESTELD |
| Prompts, referenties en instellingen voor het hele merk | "Change one version at a time; no automatic global promotion." (M§F). "Nooit prompt- of referentiewijzigingen automatisch wereldwijd vrijgeven." (VF§4.5E). "Alleen na hertest en expliciete vrijgave nieuwe versie van prompt/referenties/QA/configuratie." (BP§QC) | VASTGESTELD |
| Projectcanon van Noah | Voorlopig, "na bevestiging met volledige bronexport" (VF§L1). Wie bevestigt: niet in Notion | VOORLOPIG |
| Ontbrekende uiterlijke kenmerken | "Voor herkenbare illustraties ontbreken o.a. huidtint, kapsel, ogen en familiekenmerken: ouder kan deze aanvullen of expliciet fictieve preview goedkeuren." (PL (analyse Noah)) | HYPOTHESE (werkbrief) |
| Toestemming voor de visuele weergave | De vragenlijst heeft daar een eigen poort voor: "Bestaande V1.1-gates (onthulling, rollen, toestemming visuele weergave, ambigue must/avoid) expliciet behouden" (PL (V0.2)). De inhoud hoort bij de specificatie over intake en personalisatie | HYPOTHESE (werkbasis) |
| Projectreferenties automatisch goedkeuren | Niet in Notion. Notion eist alleen controle vóór canon en menselijke beoordeling vóór vrijgave | — |

Wat de opdracht van de eigenaar hieraan toevoegt (geen Notion): "Bewaar automatisch goedgekeurde
projectreferenties als voorlopige canon. Globale merkmasters mogen niet autonoom worden vervangen of
gepromoveerd." en "Gebruik geen vervangende afbeelding alsof deze de originele VIS-S01 of VIS-L01 is."
(Opdracht). Samen betekent dat (AFGELEID):

| Wat | Mag automatisch? |
| --- | --- |
| Een referentie van één project (personage, locatie, object) na geslaagde controle als voorlopige canon bewaren | Ja, volgens de opdracht. Het blijft voorlopig tot een mens het boek vrijgeeft |
| Een merkmaster (VIS-S01, VIS-L01) kiezen, vervangen of een nieuwe versie ervan vrijgeven | Nee, alleen een mens |
| Een ander beeld gebruiken alsof het de merkmaster is | Nooit |
| Een prompt, profiel of instelling voor het hele merk vrijgeven | Nee, alleen een mens, na hertest |

### 4.7 De vaste stijlbasis die bij de stijlmaster hoort

De stijl van het merk ligt niet alleen in het masterbeeld vast, maar ook in woorden. Het Visual Framework noemt
dit de 'Art direction (vaste stijlbasis)' (VF§L3, VASTGESTELD). Het is de inhoud van het merkbrede
`style_profile` (deel 5.2).

| Nr | Letterlijk |
| --- | --- |
| 1 | "Traditioneel gouache-achtig, semirealistisch prentenboekschilderwerk: zichtbare organische gelaagde penseelstreken, matte pigmentuitstraling, subtiele papiertextuur, zachte maar doelbewuste randen, genuanceerde huidtinten, stof/haar/hout/vacht met natuurlijke textuur." |
| 2 | "Geloofwaardige, warme, emotioneel expressieve personages; leeftijdspassende anatomie, natuurlijke gebaren en gezichtsuitdrukkingen. Niet elk kind dezelfde ogen, neus of kapsel." |
| 3 | "Rijke maar beheerste detailweergave; natuurlijke perspectief- en lichtlogica; geen plastic 3D, harde cartooncontouren, fotorealistische collage, gladde digitale gradients als vervanging voor schilderwerk, overdreven ogen of decoratieve ruis." |
| 4 | "Palet per boek uit Story Bible: gedempte natuurlijke kleuren, warme ivoor-/papierbasis, gecontroleerde verzadiging. Geen verplichte Sophie-blauwe trui of Noah-salie in andere boeken." |
| 5 | "Art direction vast, verhaalscène variabel. Geen verplicht identieke camerahoek op iedere spread; bij dezelfde locatie ruimtelijke geometrie en objectcontinuïteit behouden. Camerawissels zijn toegestaan wanneer gepland en verhaalmatig functioneel." |

De template zegt hetzelfde in het Engels, in de vaste tekst van blok B02 (stijl) en B11 (wat te vermijden). De
stijl is vast; wat per boek verschilt, komt uit de Story Bible: palet, personages, ruimtes en voorwerpen.

### 4.8 De vergelijking van de twee masters

Het Visual Framework legt de twee masterbeelden naast elkaar (VF§L2, 'Vergelijking stijl en lay-out'). De kolom
'Norm' is letterlijk de kolom 'Evaluatie en norm' uit Notion. Die normen zijn de maatstaf bij het beoordelen van
een nieuw beeld (VS01, VS02, VS05, VS07). Status: VASTGESTELD als deel van het leidende blok. De waarnemingen bij
Noah steunen op een schermafdruk.

| Dimensie | Wat Notion ziet (samengevat) | Norm (letterlijk) |
| --- | --- | --- |
| Mediumuitstraling | Sophie: duidelijke verfstreken en een matte afwerking. Noah: zachter, op de schermafdruk minder uitgesproken | "Goede overeenkomst op hoofdniveau; behoud de originele Sophie-verftextuur; geen exacte identiteit vastgesteld" |
| Gezicht en anatomie | Beide expressief en herkenbaar; de twee gezinnen lijken niet op elkaar | "Leeftijdspassende verhoudingen, geen overdreven ogen of generieke identieke gezichten" |
| Licht | Sophie: warm daglicht uit de ramen. Noah: zacht raamlicht van rechts | "Consistente lichtlogica binnen scène; dag/avond mag bewust variëren, geen vast universeel lichtschema" |
| Kleur | Twee verschillende paletten (deel 10.3) | "Zelfde natuurlijke, gedempte kleurfamilie; verschillende projectpaletten toegestaan en gewenst" |
| Detail | Sophie: dichtbij, met veel voorwerpen. Noah: een breder kader met meubels, boeken en speelgoed | "Detaillering afhankelijk van verhaalfunctie en camerastandpunt; niet elk boek dezelfde decoraties" |
| Ruimte | Sophie: de hele spread is illustratie, zonder tekstzone. Noah: links ongeveer een derde rustige ivoren ruimte | "Noah-layout is beter geschikt voor geïntegreerde verhaaltekst; Sophie niet simpelweg overschrijven met tekst of uitrekken" |
| Typografie | Sophie: geen tekst. Noah: een donkere klassieke schreefletter, links uitgelijnd | "Consistente typesetting per boek/serie; exacte fontnaam niet afleidbaar uit screenshot" |
| Botanisch accent | Sophie: een plant die bij de kamer hoort. Noah: een geschilderde bladertak linksboven als ornament | "Subtiel terugkerend editoriaal motief; niet letterlijk een boom die binnenshuis groeit". De tak is als verplichting vervallen (deel 3.5) |
| Verhaalinformatie | Elk beeld vertelt zijn eigen verhaal | "Beeld ondersteunt eigen verhaal; geen gedeelde personages/props tussen gezinnen" |

De conclusie van Notion (VF§L2): "beide illustraties behoren overtuigend tot dezelfde brede artistieke familie
(warm semirealistisch, traditioneel schilderachtig)." Met twee voorbehouden: "Noah is iets zachter en heeft ander
camerastandpunt; screenshotkwaliteit bemoeilijkt detailvergelijking." en "Niet alle verschillen zijn
stijlproblemen: scène, afstand en licht zijn ook anders."

### 4.9 Het uiterlijk van de fictieve testpersonages

De beelden ontbreken. Wat Notion in woorden over de testpersonages vastlegt, is daarom voorlopig het enige houvast
voor een proefproject. Het komt uit de historische testblokken, de scènenotities en de werkbrieven. Status:
HYPOTHESE. Het zijn fictieve ontwerpkeuzes, geen goedgekeurde referentiebladen. In een echt project is de Story
Bible van dat project de bron.

| Personage | Wat Notion vastlegt | Bron |
| --- | --- | --- |
| Sophie (5 jaar) | "Sophie 5, bruin schouderlang haar, bril, groene ogen". Op de stijlmaster: "Sophie met ronde bril en blauwe gebreide trui". In de slaapkamer: "blauwe pyjama" | VF§H4.2 testopzet, VF§L1, VF§H4.3 slaapkamer |
| Wat van Sophie en haar gezin niet bekend was | "Bruin haar tot schouders, bril, groene ogen; huidskleur en familie-uiterlijk onbekend, Bo's uiterlijk onbekend." Huidskleur, het uiterlijk van de ouders en dat van de hond zijn in de beelden dus ontwerpkeuzes | PL (Story Brief Sophie) |
| De vader van Sophie | "Papa herkenbaar qua bruin haar, stoppelbaard, gezicht en bouw" en "Zelfde olijfkleurige trui en jeans zonder schort is plausibel." | VF§H4.3 slaapkamer |
| De moeder en de baby van Sophie | "(bruin schouderlang haar, crème vest; pasgeboren baby in saliegroen)" | VF§H4.4b |
| De hond van Sophie | "Bo herkenbaar door vacht en kopvorm" | VF§H4.4 |
| De tekening van de tijger | Een tekening op papier die Sophie zelf maakt. Ze moet tussen de beelden gelijk blijven; dat ging in de tests mis (deel 9.6, geval 2) | VF§H4.4 |
| Noah (2 jaar) | "Beeld: bruin haar bewaren; overige kenmerken alleen na keuze/preview. Geen garantie exacte gelijkenis." | PL (Story Brief Noah) |
| Noah en zijn ouders op de layoutmaster | "rechts Noah met mama en papa en drie auto's op kleed". De moeder is zwanger: "hand on pregnant belly". Drie auto's in rood, blauw en groen ("three prior red/blue/green cars remain visible") en een vierde, kleine gele ("tiny yellow fourth car") | VF§L1, M§G |
| Mila (4 jaar) | "donkerblond krullend haar, bruine ogen". Verder: "Familie-uiterlijk, huidtint, knuffeluiterlijk en eerste ontmoeting onbekend." Notion noemt geen beeld van Mila | EF (schrijfexperiment Mila) |

Welke kleding bij welk moment hoort, staat in de scènenotities (deel 3.8). De volledige werkbrieven per kind
horen bij de specificatie over intake en personalisatie.

---

## Deel 5 — De promptcompiler

### 5.1 De eis

Er is één bron voor alle illustratieprompts. Dat is een harde eis (M§F, kop 'Eén promptbron voor handmatige
webshopbeelden én productie-engine', label 'Nieuwe harde functionele eis'; VASTGESTELD):

- "handmatige illustratieprompts voor Gemini en toekomstige API-generatie gebruiken dezelfde goedgekeurde,
  versieerbare style_profile, layout_profile, Story Bible, scene brief en prompttemplate. Niet twee los van
  elkaar evoluerende workflows."
- "Lab biedt zowel 'copy complete prompt' + geordende referentielijst voor handmatige Gemini-test, als
  API-adapter met dezelfde samengestelde semantische prompt en inputs."
- "Handmatig importeren bewaart dezelfde manifest/provenance als API."
- "Exact gelijke pixels zijn niet te beloven door stochastische modellen, UI/API-instellingen of
  modelversies; doel is gelijkwaardige stijl, inhoud, layout en kwaliteit."
- "Leg alle settings waar beschikbaar vast en toets beide routes op dezelfde testset."

De Blueprint bevestigt het (BP§16-12, VASTGESTELD): "Functionele eis: één centrale versieerbare prompttemplate,
style/layout-configuratie, Story Bible, scene brief en geordende referentieassets voor zowel handmatige
copy-paste Gemini-tests in Lab als latere API-productie. Volledige manifest/provenance opslaan; geen
oningevulde placeholders, exacte bronmanuscript, leeftijdsprofiel, persoonlijk ornament, intended
changes/locked elements; productie bij voorkeur artwork-only + deterministische typesetting met visuele
pariteit. Test kwaliteit en consistentie, niet pixelgelijkheid beloven."

Het eerstvolgende technische werk volgens de Master (M§H): "Next planned technical work: approved text pipeline +
prompt compiler/artwork adapter/typesetting + integrated QA using existing core, exact scope after inspection."

Voor de code geldt (M§I, punt 3): "implement the shared prompt compiler/manifest, visual and text standards as
versioned data/config in existing Lab/engine, not a parallel manual workflow. Test parity and regressions
before production."

### 5.2 Waaruit de compiler put

| Bron | Niveau | Wat erin zit volgens Notion | Bron in Notion |
| --- | --- | --- | --- |
| `style_profile` | Merkbreed, met versies | De vaste stijlbasis (VF§L3) en de stijlmaster. De precieze velden: niet in Notion | VF§L5: "Gebruik centraal versieerbaar style_profile + layout_profile (merkbreed) en Story Bible (per boek)." |
| `layout_profile` | Merkbreed, met versies | De opmaakstandaard (deel 6) en de layoutmaster. De precieze velden: niet in Notion | VF§L5 |
| Story Bible | Per boek | Personages, locaties, objecten, tijdlijn en het palet: "Palet per boek uit Story Bible" (VF§L3). De hele inhoud: "Versiebeheerde Story Bible per project: oudergegevens en bronstatus, brief, manuscript, scènes/tijdlijn, personen/stijl/locaties/objecten, referenties, prompts, uitvoer, QA en kosten." (BP§ARCH) | VF§L5, BP§ARCH |
| Manuscript | Per boek, met versies | De exacte tekst per spread | M§G |
| Scene brief | Per spread | De velden van deel 3 | VF§L5, M§F |
| Geordende referenties | Per generatie | Per beeld: id, versie, hash en rol (deel 4) | M§F |
| Prompttemplate | Merkbreed, versie V1.1 | De vaste tekst en de twaalf invulvelden (5.3) | M§F |

Waar het wordt bewaard: "Database bewaart structuur/metadata, bestandsopslag bewaart beelden en exports."
(BP§ARCH, VOORLOPIG). Het oudste voorstel somde de inhoud van de Story Bible zo op (BP§H5, HYPOTHESE): "Story
Bible: order ID, locale, age band, approved family facts, unknowns, approved character assets, style bible,
chronology, scene state, spread IDs, manuscript version, text, illustration brief, state in/out, prop IDs, locks,
cost logs."

### 5.3 Opbouw van prompttemplate V1.1

De template heet in Notion "Canonical English prompt template V1.1 (for assembly, not paste as unfinished
spread prompt)" (M§F). Het is één tekst van 12 regels met 12 invulvelden. De volgorde ligt vast. De letterlijke
tekst, de hashes en de opdeling staan in `docs/specs/voorbeelden/prompttemplate-v1.1.md`.

De kolom 'Gevuld uit' is een VOORSTEL van deze specificatie: Notion zegt niet welk manifestveld bij welk
invulveld hoort.

| Blok | Regel | Naam | Invulvelden | Wat de vaste tekst regelt | Gevuld uit (VOORSTEL) |
| --- | --- | --- | --- | --- | --- |
| B01 | 1 | OPENING | P01 `[TITLE]`, P02 `[INDEX]` | De opdracht: één vlakke 2:1-spread van een Nederlands prentenboek | Titel van het boek (het manifest heeft geen titelveld); `spread_index` |
| B02 | 2 | REFERENCE ROLES | P03 `[ORDERED ASSETS WITH ROLE AND VERSION]` | Wat de stijlmaster en de layoutmaster bepalen; niets overnemen in een ander project; projectreferenties bepalen identiteit; eerdere spreads zijn bewijs, geen pose om te kopiëren | `ordered_reference_assets`: per beeld rol en versie, in vaste volgorde |
| B03 | 3 | STORY CONTEXT | P04 `[APPROVED STORY BRIEF, AGE, BABY STATUS, TIMELINE]` | Geen vaste tekst behalve het label | Goedgekeurde story brief, `age_profile`, babystatus en tijdlijn uit de Story Bible |
| B04 | 4 | SCENE | P05 `[ONE CONCRETE NARRATIVE BEAT, LOCATION, ACTION, EMOTION, BODY LANGUAGE, GAZE, FRAMING]` | Geen vaste tekst behalve het label | `narrative_beat`, `time_and_location`, `characters_and_poses`, `props`, kadrering |
| B05 | 5 | INTENDED CHANGES FROM PRIOR SPREAD | P06 `[SPECIFIC CHANGES]` | Een nieuw betekenisvol moment, geen bijna-kopie; ook de houding van gezinsleden verandert; identiteit en ruimte blijven kloppen | `intended_changes` |
| B06 | 6 | LOCKED | P07 `[CHARACTER, CLOTHING CONTEXT, ROOM GEOMETRY, PROPS, LIGHT/TIME, OTHER RELEVANT CANON]` | Geen toevallige wijzigingen en geen onbevestigde persoonlijke details | `locked_elements` |
| B07 | 7 | LAYOUT | P08 `[TEXT_PLUS_ART OR FULL_ART]` | Bij tekst plus beeld: links ongeveer 35–38% lichte warme ivoren papierzone met geschilderde overgang; aanpassen aan tekstlengte en vouw; niets kritieks bij rug en snijrand | `layout_type` |
| B08 | 8 | PERSONALIZED PAGE ACCENT | P09 `[APPROVED SUBTLE MOTIF OR NONE]` | Het accent past bij kind en verhaal en blijft rustig; geen verplichte tak, geen verhaalobject te vroeg, geen onbevestigde gezinsleden, geen tweede scène | `accent_brief` |
| B09 | 9 | TEXT MODE | P10 `[MANUAL_PREVIEW_WITH_TEXT OR ARTWORK_ONLY]` | Wat het model doet in elk van de twee tekstmodi | `render_mode` |
| B10 | 10–11 | EXACT APPROVED DUTCH STORY TEXT | P11 `[EXACT MANUSCRIPT SPREAD — no paraphrase; never let image model author copy]` | Alleen het label; daaronder de exacte tekst | `exact_story_text` |
| B11 | 12 | OUTPUT | P12 `[SCENE-SPECIFIC NEGATIVES]` | Vlak liggend 2:1, hoogste resolutie; geen mockup, rug, kromming, paginanummers, merk of losse tekst; wat te vermijden; 'Same illustrator, same book, new narrative beat.' | Scènespecifieke uitsluitingen (het manifest heeft hiervoor geen veld) |

Wat aan de template opvalt (feiten over de tekst):

- Er zijn geen voorwaardelijke blokken. Alle vaste tekst staat in elke prompt, wat het layouttype of de
  tekstmodus ook is. De zinnen zijn zelf voorwaardelijk geschreven ("For text-plus-art, […]", "In manual
  preview […]", "In artwork-only mode […]"). AFGELEID: de compiler laat geen zinnen weg en herschrijft niets.
- De tekstzone en de vouwzone hebben geen eigen invulveld. De template noemt alleen "approx. 35–38%" en
  "adapt to exact text length and gutter safety". De manifestvelden `text_safe_zone` en `gutter_safe_zone`
  komen dus niet als getal in prompt V1.1.
- De verhouding en de resolutie staan als vaste tekst in de prompt ("flat landscape 2:1, highest available
  resolution"), niet als invulveld.
- De rolnamen `STYLE_MASTER` en `LAYOUT_MASTER` staan in de vaste tekst. De referentielijst (P03) moet die
  namen dus gebruiken, anders verwijst de vaste tekst naar niets. Dat laatste is AFGELEID.

### 5.4 Regels voor de compiler

| Regel | Letterlijk | Bron | Status |
| --- | --- | --- | --- |
| Geen open invulvelden | "Geen invulvelden in een prompt voor een specifieke spread. Algemene template mag placeholders bevatten, maar de compiler weigert oningevulde velden voordat een concrete prompt wordt uitgegeven." | M§F | VASTGESTELD |
| Dezelfde regel als kwaliteitspoort | QA-NEW06: "no unresolved placeholders or unknown canonical asset treated as approved" | M§H | VASTGESTELD |
| De exacte tekst staat in elke concrete prompt | "elke concrete prompt bevat exact goedgekeurde tekst, geen oningevulde placeholders" (VF§LA). "Beeldmodel mag manuscript niet herschrijven, concrete prompt bevat exacte tekst." (EF§16-12) | VF§LA, EF§16-12 | VASTGESTELD |
| Het beeldmodel schrijft geen tekst | "Beeldmodel schrijft nooit zelfstandig verhaaltekst." (M§B). In P11: "no paraphrase; never let image model author copy" | M§B, M§F | VASTGESTELD |
| Samenstellen met gewone code waar het kan | "Compile deterministic where possible; preserve assembled prompt, prompt hash, model response, generated image, reviewer, corrections, costs and timestamps." | M§F | HYPOTHESE (staat onder het manifestvoorstel) |
| Projecten gescheiden houden | "Require project/profile isolation." | M§F | HYPOTHESE (idem); de scheiding zelf is VASTGESTELD (deel 4.2) |
| Eén wijziging tegelijk | "Change one version at a time; no automatic global promotion." | M§F | HYPOTHESE (idem); geen automatische promotie is VASTGESTELD (M§H) |
| Eén kopieerbaar blok voor de handmatige route | Het Lab biedt 'copy complete prompt' met de geordende referentielijst (5.1). Elders: "(één kopieerbaar blok)" | M§F | VASTGESTELD |

Waarom de regel over invulvelden bestaat: bij de proef `IMG_8990.webp` was de prompt niet af. De Master:
"Gemini-prompt voor Sophie bevatte invulvelden voor scène en tekst." en "De prompt was onvoldoende ingevuld." Het
beeld bevat 116 woorden die niet uit het manuscript komen, en een andere scène. Wat er precies is verstuurd, is
onbekend: "Niet vastgesteld wat precies naar Gemini is gestuurd." (alle drie M§C).

Hoe een open invulveld wordt herkend, zegt Notion niet. VOORSTEL: de compiler weigert een prompt als (a) een van
de twaalf invulvelden nog letterlijk in de tekst staat, (b) een waarde leeg is, of (c) er nog een tekst tussen
rechte haken in de prompt staat. Waarden die zelf rechte haken bevatten, worden geweigerd. Dat is streng en
makkelijk te versoepelen.

Soms valt er echt niets in te vullen: de eerste spread heeft geen vorige spread (P06), een scène heeft geen
eigen uitsluitingen (P12) of een spread heeft geen tekst (P11). VOORSTEL: dan komt er een vaste waarde in het
invulveld en geen lege plek. Een vaste waarde voor 'niets' noemt Notion alleen bij het ornament (`NONE`); zie
deel 11, punt 8.

De compiler is gewone code (VOORSTEL, in de lijn van "Compile deterministic where possible", M§F): dezelfde
invoer geeft teken voor teken dezelfde prompt en dus dezelfde hash. Daarop steunt de vergelijking van de
handmatige route en de API-route (QA-NEW05, deel 5.7). Dit is met een test te bewijzen: twee keer samenstellen
met dezelfde invoer geeft twee keer dezelfde hash, en de vaste stukken van de prompt zijn gelijk aan die in het
voorbeeldbestand.

### 5.5 Het promptmanifest

Notion noemt de velden een voorstel: "Prompt manifest (technisch voorstel, implementatie nog open)" (M§F). De
veldenlijst is dus HYPOTHESE. Dat er een volledig manifest wordt bewaard is VASTGESTELD ("Volledige
manifest/provenance opslaan", BP§16-12).

De 28 velden, letterlijk en in de volgorde van Notion:

| Nr | Veld | Nr | Veld |
| --- | --- | --- | --- |
| 1 | `project_id` | 15 | `locked_elements` |
| 2 | `intake_version` | 16 | `style_profile_version` |
| 3 | `story_bible_version` | 17 | `layout_profile_version` |
| 4 | `manuscript_version` | 18 | `layout_type` |
| 5 | `spread_index` | 19 | `accent_brief` |
| 6 | `exact_story_text` | 20 | `text_safe_zone` |
| 7 | `word_count` | 21 | `gutter_safe_zone` |
| 8 | `age_profile` | 22 | `ordered_reference_assets` "(IDs, versions, hashes, role per image)" |
| 9 | `scene_brief_id` | 23 | `prompt_template_version` |
| 10 | `narrative_beat` | 24 | `render_mode` |
| 11 | `time_and_location` | 25 | `model_id/settings` |
| 12 | `characters_and_poses` | 26 | `output_ratio` |
| 13 | `props` | 27 | `target_resolution` |
| 14 | `intentional_changes` | 28 | `expected_output` |

Daarnaast wordt bewaard (M§F): de samengestelde prompt, de hash van de prompt, het antwoord van het model, het
gemaakte beeld, de beoordelaar, de correcties, de kosten en de tijdstippen. Het Visual Framework zegt hetzelfde
korter: "Leg de volledige samengestelde prompt, modelversie, instellingen, assetversies en kosten per poging
vast." (VF§L5, VASTGESTELD).

Wat het manifest van Notion mist (AFGELEID uit de template en uit de opdracht):

- de titel van het boek (invulveld P01) en de scènespecifieke uitsluitingen (P12);
- het nummer van de poging en de uitkomst van de controles;
- welk model werkelijk is gebruikt als er is gewisseld. De opdracht eist dat: "Registreer iedere
  modelwisseling, inclusief aanleiding en gebruikte modelversie." (Opdracht, aanvullende randvoorwaarden).

### 5.6 De tekst en de tekstmodus

- In beide tekstmodi staat de exacte tekst in de prompt (blok B10). De template kent geen versie zonder.
- In `ARTWORK_ONLY` mag het model die tekst niet in het beeld zetten: "When artwork-only, exact text may remain
  in manifest for context, but no text rendered by image model." (M§F).
- In `MANUAL_PREVIEW_WITH_TEXT` zet het model de tekst wel, "letter for letter" (blok B09), en is een
  controle met het oog verplicht: "visual text-check required" (M§F).
- Het doel van productie zonder tekst in het beeld: "dit voorkomt spellingdrift en maakt correcties
  onafhankelijk van illustraties" (VF§L5).
- Een prompt alleen garandeert niets: "Geen claim dat een tekstprompt op zichzelf alle gewenste resultaten
  garandeert." (VF§L5).

Twee dingen legt Notion hier niet vast: of de tekst in `ARTWORK_ONLY` echt naar het model moet (het risico is dat
het model de tekst toch tekent), en wat er in P11 komt bij een spread zonder tekst. Zie deel 11, punt 7 en 8.

### 5.7 Gelijkwaardigheid van de handmatige route en de API-route

QA-NEW05 (M§H, VASTGESTELD): "same prompt manifest for manual/API, visual parity of final typeset output". De
werkwijze (M§F): "Compare rendered production spread with manually approved visual target, validate
font/size/margins/line breaks. If manual and production look different, investigate layout/render settings, do
not silently approve." En de grens: "No promise of perfect automated output."

### 5.8 Andere promptteksten in Notion

| Tekst | Plek | Status | Opmerking |
| --- | --- | --- | --- |
| 'Herbruikbaar Engels promptblok — VISUAL_STYLE_V1 + SPREAD_LAYOUT_V1' | VF§L5 | VOORLOPIG; als promptbron achterhaald door de template van de Master | Eén alinea. Gebruikt de namen `STYLE_REFERENCE`, `LAYOUT_REFERENCE` en `SCENE_BRIEF`. De zin over de bladertak linksboven is vervangen door het besluit over ornamenten (M§D, VF§LA). Eindigt met: "OUTPUT: artwork only, no letters, words, page numbers or branding. Reserve the specified safe text zone for later typesetting." |
| 'Kandidaatprompt voor beeld (zonder letters)' voor de kaft | VF§4.5E | HYPOTHESE | Eén alinea voor een vierkant kaftbeeld zonder letters. Zie deel 7 |

Beide staan letterlijk in het voorbeeldbestand. Een vastgestelde template voor de kaft: niet in Notion.

---

## Deel 6 — Opmaak en typografie

### 6.1 Formaat van pagina en spread

| Onderwerp | Waarde | Letterlijk | Bron | Status |
| --- | --- | --- | --- | --- |
| Vorm van een verhaalbeeld | Eén vlak, doorlopend beeld over twee pagina's, verhouding 2:1 (liggend) | "vlakke full-bleed 2:1-spread" | M§D ('Vaste basis') | VASTGESTELD |
| Paginamaat | 21 × 21 cm | "21×21 cm per pagina / 42×21 cm open als werkmaat" | M§D, VF§L4 | VOORLOPIG (werkmaat) |
| Spreadmaat | 42 × 21 cm (open boek) | idem; "huidige productwerkmaat" | M§D, VF§L4 | VOORLOPIG (werkmaat) |
| Wat er niet in het beeld mag | Geen mockup, rug, omkrullende pagina, rand, schaduw buiten de pagina of schermelementen | "geen mockup/spine/page curl/buitenrand"; "zonder fysieke mockup, zichtbare boekrug, paginakromming, rand, schaduw buiten de pagina of gebruikersinterface" | M§D, VF§L4 | VASTGESTELD |
| Afloop, veilige marges, rug, bestandsformaat | Volgen de drukker; Notion geeft geen maten | "uiteindelijke afloop, veilige marges, rug en bestandsformaat volgens actuele drukkerstemplate" | VF§L4 | VASTGESTELD als regel; de maten: niet in Notion |
| Rekenvoorbeeld afloop | 3 mm aan de buitenranden geeft een spread van 426 × 216 mm | "puur rekenvoorbeeld; drukker kan andere pagina-/bindspecificaties vereisen" | VF§H4.3 opmaak | HYPOTHESE (historisch) |
| Vouw | Het midden van de spread, x=50% | "Kritieke gezichten, handen, objecten en tekst niet over de middelste vouw x=50% of drukkeronveilige randen plaatsen; decor mag doorlopen." | VF§L4 | VASTGESTELD |
| Veilige zones | Tekst en belangrijke beeldelementen blijven weg van vouw en snijrand; maten in mm: niet in Notion | "Kritieke elementen en tekst buiten vouw en snijmarges." | M§D | VASTGESTELD als regel |
| Resolutie | Werkdoel 300 ppi | "300 ppi werkdoel vóór afloop ≈ 4961 × 2480 px" | VF§L4, M§E | VOORLOPIG (werkdoel); zie deel 10 |

De verhouding 2:1 is die van het beeld in het boek. Of het beeldmodel die verhouding rechtstreeks kan leveren,
staat niet in Notion. Volgens de specificatie over externe diensten kan het dat niet; wat dat voor het
bijsnijden betekent, staat in deel 10.8.

### 6.2 De ivoren tekstzone

| Onderwerp | Waarde | Letterlijk | Bron | Status |
| --- | --- | --- | --- | --- |
| Plek | Links op de spread | "rustige warme ivoor/papierzone links" | M§D | VASTGESTELD |
| Breedte | Ongeveer 35–38% van de spreadbreedte; breder bij meer tekst | "(circa 35–38% breedte, variabel bij tekst)" | M§D | VASTGESTELD, met 'circa' |
| Overgang naar de scène | Geschilderd en natuurlijk, geen harde rand | "natuurlijke geschilderde overgang naar scène rechts" | M§D | VASTGESTELD |
| Kleur | Licht, warm ivoor, als papier. Een kleurcode: niet in Notion | "a light warm ivory paper zone" | M§F | VASTGESTELD (omschrijving) |
| Starttemplate in procenten van de spreadbreedte | Rustige zone 0–38%; zachte overgang 32–43%; tekstkader 6–32%; hoogte van het tekstkader hangt af van tekst en ornament | "Starttemplate: rustige zone x=0–38%, zachte natuurlijke overgang x=32–43%, tekstkader x=6–32%, verticale positie afhankelijk van tekst en bladertak; illustratie vult resterend gebied." | VF§L4 | HYPOTHESE: "Deze waarden zijn praktische ontwerphypotheses, niet exacte productiecoördinaten." |
| Gemeten in de schermafdruk van Noah | Rustige zone ongeveer 33–35%; overgang ongeveer 33–40%; tekstblok x=6,5–31% en y=25–79% | "(handmatige schatting, geen fontmeting)" | VF§L4 | HYPOTHESE (schatting) |
| Inhoud van de zone | Licht, ruim en leeg; geen belangrijke voorwerpen | "Keep the text zone light, spacious and uncluttered; no important objects in the text zone or binding gutter." | VF§L5 (ouder promptblok) | VOORLOPIG |
| Meer tekst | Meer ruimte, geen kleinere letters | "Reserveer meer ruimte bij langere teksten; niet simpelweg letters steeds kleiner maken." | VF§L4 | VASTGESTELD |
| Hoe de zone in het beeld komt | Het beeldmodel schildert de zone en de overgang als deel van de illustratie | "reserve approx. 35–38% of the spread at left for a light warm ivory paper zone, with natural painterly transition to the right-side narrative scene"; in `ARTWORK_ONLY`: "reserve the same typesetting zone" | M§F | VASTGESTELD |

De zone is dus geen vlak dat de opmaak achteraf over een volle illustratie legt. Notion zegt dat ook bij de
proef met Sophie: "Hercomponeren is bewust toegestaan om tekstzone te reserveren […] Niet simpelweg over
bestaande afbeelding heen zetten of andere kamer verzinnen." (VF§L7, punt 3) en "Sophie niet simpelweg
overschrijven met tekst of uitrekken" (VF§L2). Een harde verticale snede is een afkeurvoorbeeld bij VS05:
"abrupt verticaal afsnijden van scène".

Of een zone werkt, blijkt pas als de tekst er echt staat. Bij een van de keukenbeelden schreef Notion: "tekst
moet daadwerkelijk worden gezet en contrast/marges gecontroleerd" (VF§H4.4, HYPOTHESE).

De procenten omgerekend naar millimeters op een spread van 420 mm breed en 210 mm hoog (AFGELEID; Notion geeft
alleen procenten):

| Onderdeel | Procenten | Millimeters vanaf de linkerrand |
| --- | --- | --- |
| Tekstzone volgens de Master | 35–38% breed | tot 147,0–159,6 mm |
| Rustige zone, starttemplate | 0–38% | 0–159,6 mm |
| Overgang, starttemplate | 32–43% | 134,4–180,6 mm |
| Tekstkader, starttemplate | 6–32% | 25,2–134,4 mm (109,2 mm breed) |
| Middenvouw | 50% | 210 mm |
| Tekstblok in de schermafdruk van Noah | x=6,5–31%; y=25–79% | x 27,3–130,2 mm (102,9 mm breed); y 52,5–165,9 mm (113,4 mm hoog) |

De tekstzone en het tekstkader liggen in de starttemplate helemaal op de linkerpagina. Het tekstkader eindigt
75,6 mm vóór de vouw.

### 6.3 Typografie

| Onderwerp | Waarde | Letterlijk | Bron | Status |
| --- | --- | --- | --- | --- |
| Soort letter | Klassieke, goed leesbare schreefletter | "Klassieke leesbare serif in donker chocoladebruin (kandidaat #503C2C), stabiele fontgrootte, regelafstand, marges en linkeruitlijning." | M§D | VASTGESTELD |
| Lettertype | Kandidaat: EB Garamond, of een andere schreefletter met licentie | "Exact font niet afleidbaar uit beelden; EB Garamond als kandidaat"; "EB Garamond of een andere gelicentieerde serif als kandidaat, exacte screenshotfont onbekend" | M§D, VF§L4 | VOORLOPIG |
| Licentie | Alleen een goedgekeurd lettertype met licentie | "approved licensed font" | M§F | VASTGESTELD |
| Kleur van de tekst | Donker, warm chocoladebruin; kandidaat `#503C2C` | "donker warm chocoladebruin (kandidaatkleur #503C2C)" | M§D, VF§L4 | Kleurfamilie VASTGESTELD; de kleurcode VOORLOPIG |
| Lettergrootte | Proefbasis 18–22 pt voor de lopende tekst | "18–22 pt proefbasis"; "Proefbasis body 18–22 pt en regelafstand ca. 1,3–1,5, aan te passen aan font, leeftijd, manuscriptlengte en proefdruk." | M§D, VF§L4 | VOORLOPIG |
| Lettergrootte binnen één boek | Overal gelijk | "Lettergrootte per boek stabiel" | VF§L4, M§D | VASTGESTELD |
| Eén zetwijze per boek of serie | Dezelfde typografie door het hele boek en de serie | "Consistente typesetting per boek/serie; exacte fontnaam niet afleidbaar uit screenshot" | VF§L2 | VASTGESTELD |
| Regelafstand | Ongeveer 1,3 tot 1,5 maal de lettergrootte | "1,3–1,5 regelafstand" | M§D, VF§L4 | VOORLOPIG |
| Uitlijning | Links, met een rustige onregelmatige rechterrand | "Links uitgelijnd, rustige ragged right, natuurlijke regeleinden, duidelijke alinea-afstanden, beperkt hiërarchieverschil bij openingsdialoog." | VF§L4 | VASTGESTELD (links uitgelijnd staat ook in M§D) |
| Regeleinden | Natuurlijk; de alinea's volgen het manuscript | idem; "Exact original paragraph breaks remain in Editorial Framework; use that source for layout." | VF§L4, M§G | VASTGESTELD |
| Alinea-afstand | Duidelijk zichtbaar; een maat: niet in Notion | "duidelijke alinea-afstanden" | VF§L4 | VASTGESTELD als regel |
| Eerste zin groter? | Hooguit een klein verschil, en niet op elke spread | "Eerste dialoog niet op iedere spread als kunstmatige kop vergroten." In de schermafdruk van Noah was de eerste dialoog "iets groter" | VF§L4, VF§L2 | VASTGESTELD als regel; hoeveel groter: niet in Notion |
| Wat niet mag | Geen schaduw, sierletters, losse vette woorden, paginanummers of extra tekst | "Geen schaduw, decoratieve letters, willekeurig vet, paginanummers of extra tekst tenzij in template expliciet gekozen." | VF§L4 | VASTGESTELD |
| Marges | Stabiel; maten in mm: niet in Notion | "stabiele fontgrootte, regelafstand, marges en linkeruitlijning" | M§D | VASTGESTELD als regel |
| Als de tekst niet past | Eerst het kader of de verdeling aanpassen, anders een goedgekeurde redactionele revisie; nooit zelf inkorten en nooit steeds kleinere letters | "bij overflow eerst tekstkader, alinea-/regelverdeling of goedgekeurde redactionele revisie aanpassen; nooit zelfstandig manuscript inkorten." en "Meer tekst mag niet automatisch leiden tot steeds kleinere letters; ontwerp of manuscript redactioneel reviseren." | VF§L4, M§D | VASTGESTELD |
| Wat beslist | De proefdruk en de leesbaarheid | "proefdruk/leesbaarheid leidend"; "Test print en mobiele zoomviewer." | M§D, VF§L4 | VASTGESTELD |

Over alle getallen zegt Notion: "Waarden zijn interne startvoorstellen, geen wetenschappelijke of definitieve
druknorm." (VF§L4).

Wat de opdracht van de eigenaar hieruit kiest als werkstandaard (geen Notion): "Lettertype: EB Garamond, mits
correct gelicentieerd en beschikbaar; 20 pt als proefbasis." en "Tekstkleur: #503C2C." Met erbij: "Dit zijn
omkeerbare technische werkdefaults, geen definitief goedgekeurde commerciële beslissingen." (Opdracht).

Niet verwarren met de website. Het logo is daar gezet in EB Garamond; de eigenaar "kreeg vier lettertypes te
zien (1 Cormorant Garamond, 2 Instrument Serif, 3 Playfair Display, 4 EB Garamond); hij koos nummer 4, EB
Garamond, en dat staat er nu in." (WS§1). Dat is een keuze voor het logo, geen besluit over de tekst in het boek.
De hero van de website gebruikt andere letters: "Lettertypes: Fraunces voor koppen (medium, met cursief als
accent), DM Sans voor tekst en knop." (WS§3). Die gelden alleen voor de website.

### 6.4 Regels voor de plek van tekst en beeld

| Regel | Letterlijk | Bron | Status |
| --- | --- | --- | --- |
| Tekst links, handeling rechts | "tekst links, primaire verhalende actie rechts, als standaard" | VF§L4 | VASTGESTELD als standaard |
| Geen vaste compositie | "Geen verplichte vaste camerahoek of compositie op iedere spread." | M§D | VASTGESTELD |
| Niets belangrijks in de vouw of bij de snijrand | "Keep critical details clear of binding and trim." | M§F | VASTGESTELD |
| Tekst nooit over een gezicht of een druk deel | Afkeurvoorbeeld bij VS05: "Tekst over gezicht" | VF§L6 | VASTGESTELD |
| Het ornament laat ruimte | "Accent ondersteunt tekst, neemt niet een groot deel van tekstzone in." | M§D | VASTGESTELD |
| Geen paginanummers of merk in het beeld | "no physical mockup, visible spine, binding, curvature, extra page numbers, branding or extraneous text" | M§F | VASTGESTELD |

### 6.5 Wie maakt wat: het beeldmodel en de opmaak

| Onderdeel | Wie maakt het | Regel | Status |
| --- | --- | --- | --- |
| De illustratie, met de ivoren zone, de overgang en het ornament | Het beeldmodel | Deel 6.2 en 3.5 | VASTGESTELD |
| De verhaaltekst in het boek | Gewone code (de opmaak), uit het bronmanuscript | "Production default artwork-only + deterministic renderer (approved licensed font, exact text, spacing, layout); same visual benchmark and scene inputs, not separate art direction." (M§F). "Productie-default: artwork zonder tekst, daarna deterministische typesetting met goedgekeurd font en bronmanuscript" (VF§L5) | VASTGESTELD |
| Tekst in het beeld zelf | Niemand, in productie | "In artwork-only mode render no lettering" (M§F). "OUTPUT: artwork only, no letters, words, page numbers or branding." (VF§L5) | VASTGESTELD |
| Tekst in het beeld bij een handmatige proef | Het beeldmodel, alleen in `MANUAL_PREVIEW_WITH_TEXT` | Altijd met controle door een mens (deel 3.4) | VASTGESTELD als uitzondering |
| De titel op de kaft | Gewone code, los van het beeld | CV-09 (deel 7) | VOORLOPIG |

Twee keer zag Notion toevallige letters in een beeld dat geen tekst mocht bevatten: "Kleine letterachtige
tekens op boekomslagen" in de slaapkamerproef (VF§H4.3 slaapkamer) en de boekjes met onzintekst in spread 1 van Noah
(WS§5d). De template verbiedt "extraneous text", maar Notion wijst voor losse letters in het beeld geen eigen
poort aan (deel 11, punt 14).

De opmaak mag er niet anders uitzien dan het goedgekeurde voorbeeld zonder dat iemand het merkt: "If manual and
production look different, investigate layout/render settings, do not silently approve." (M§F).

Het principe is ouder dan de Master. Op 13 december stond er al: "AI genereert illustraties zonder definitieve
tekst." en "Afzonderlijke deterministische opmaaklaag plaatst tekst, gebruikt vaste typografie, leesbare zones,
wisselende composities, marges en afloop; controle op vouw/veiligheidszones." (VF§H4.3 opmaak, HYPOTHESE). En in
de Blueprint: "Genereer zonder tekst." (BP§H6, HYPOTHESE).

### 6.6 Tekstlengte en passen in de zone

De hoeveelheid tekst bepaalt of de zone volstaat (poort QA-NEW02). Notion legt dit vast (M§C):

| Gegeven | Waarde | Status |
| --- | --- | --- |
| Sophie A, woorden per spread | 35, 38, 39, 35, 44, 39, 48, 41; samen 319 in 8 spreads; gemiddeld 39,9 | Gemeten |
| Noah C, woorden per spread | 29, 34, 33, 34, 31, 27; samen 188 in 6 spreads; gemiddeld 31,3 | Gemeten |
| Richtwaarde per spread met tekst | "Richtwaarde voor teksthoudende Sophie-spreads circa 30–55 woorden; Noah circa 20–40." | VOORLOPIG |
| Kandidaatprofiel 2 jaar | 6–8 verhaalspreads, 150–250 woorden in totaal | VOORLOPIG |
| Kandidaatprofiel 3 jaar | 8–10 verhaalspreads, 200–320 woorden in totaal | VOORLOPIG |
| Kandidaatprofiel 4–5 jaar | 8–10 verhaalspreads, 280–480 woorden in totaal | VOORLOPIG |
| Te vol | De proef `IMG_8990.webp` had 116 woorden op één spread, "circa 2,9 keer de gemiddelde Sophie-spread" | Gemeten; afgekeurd als spread |
| Langere tekst | "Langere tekst alleen bij aantoonbaar redactioneel doel en leesbare layout." | VOORLOPIG (staat in het voorlopige voorstel van M§C) |

Het totaal van een profiel is geen vaste hoeveelheid per pagina: "Gemiddelde is totaal gedeeld door werkelijk
aantal verhaalspreads, niet een vaste hoeveelheid op elke pagina" (M§C). Voor de voorbeeldboeken geldt: "Gebruik
voor webshopvoorbeelden voorlopig de bestaande 8/6 goedgekeurde tekstspreads, geen stilzwijgende uitbreiding."
(M§C). En: "Meer woorden is geen kwaliteitsmaat." (M§C).

De profielen heten in Notion "Kandidaat redactionele lengteprofielen V0.1" en zijn een eigen voorstel. De
redactionele kant ervan hoort bij de specificatie over verhaal en redactie in `docs/specs/`.

### 6.7 Verhaalspreads en fysieke pagina's

Notion telt verhaalspreads, niet de pagina's van het gedrukte boek: "Dit betreft narratieve spreads, niet
fysieke paginatelling; front-/backmatter en drukkerimpositie apart." (M§C). Hoe het voorwerk en het nawerk
eruitzien (titelpagina, colofon, schutbladen): niet in Notion. Over het aantal pagina's is Notion niet
eenduidig, en geen van de getallen is een besluit:

| Getal | Letterlijk | Bron | Status |
| --- | --- | --- | --- |
| 24 binnenpagina's | "24 binnenpagina's, 10 story-spreads als voorlopig formaat, drukkerpaginering exact verifiëren" | BP§H4 | HYPOTHESE (historisch) |
| 32 pagina's, in het rekenvoorbeeld van de prijs | "32 pagina's dus €8,61" | BP (prijshypothese) | HYPOTHESE |
| Ongeveer 32 pagina's | "een echt prentenboek van ongeveer 32 pagina's" | WS§5b | Terloops genoemd bij een mock-up; geen besluit |

De opdracht kiest als werkdoel: "Boekomvang: configureerbaar, 24 fysieke pagina’s als eerste werkdoel."
(Opdracht). Zie deel 11, punt 10.

---

## Deel 7 — De kaft (Cover Design Framework)

### 7.1 Status en uitgangspunt

De regels voor de kaft staan in het Visual Framework, '4.5 — Cover Design Framework V0.1 \| Onderzoek en
implementatievoorstel (15 december 2026)'.

- Wat de eigenaar wil: "[de eigenaar] wil doelbewust ontworpen, gecentreerde kaften met sterke typografie en
  consistente personages, niet een bijgesneden binnenillustratie met tekst eroverheen." (VF§4.5).
- Status volgens Notion zelf: "kandidaatstandaard voor Dear Chapter, nog geen commerciële validatie of
  implementatie" (VF§4.5) en "Kandidaatstandaard, voorlopig voor sibling-boeken 2–5 […] Niet elk principe is
  wetenschappelijk gevalideerd." (VF§4.5D).
- Toch geldt het raamwerk: "Coverregels sectie 4.5 blijven leidend voor aparte kaftcompositie." (VF§L6, 16
  december) en "Use Visual Framework VS01–10 and Cover Framework CV01–12" (M§H).

Label voor de regels CV-01 t/m CV-12: VOORLOPIG (een kandidaatstandaard die gebruikt moet worden). Label voor
de keten, de velden en de rubric: HYPOTHESE (implementatievoorstel).

Het onderzoek achter de regels is beperkt: "Geen systematische literatuurreview, representatieve marktsample,
verkoopattributie, of eigen A/B-test." (VF§4.5A). Notion vat het zelf zo samen (VF§4.5B, 'Synthese'): "geen gevonden
betrouwbare studie bepaalt ideale procentuele compositie, centrering, serif, 3 regels, naamgrootte, gouden
ratio of exact kleurgebruik voor onze doelgroep. De gewenste stijl is een merkbesluit dat we toetsen." Het
bronnenregister (C01–C08, P01–P02) en de vergelijkingsset van kaften (V01–V07) staan in VF§4.5B en VF§4.5C; ze
zijn hier niet overgenomen.

Schrijfwijze van de nummers: het Visual Framework schrijft `CV-01`, de Master `CV01–12`. Het zijn dezelfde
regels. Dit document schrijft `CV-01`.

### 7.2 De keten voor de kaft

Letterlijk (VF§4.5E, HYPOTHESE): "Na goedgekeurd manuscript: Cover Brief → 1–3 compositievarianten/beeld zonder
tekst (bij eerste pilot desnoods handmatig) → canonreview → deterministische titelopmaak → integrale
cover-QA → menselijke vrijgave → drukexport en mockups met exact dezelfde goedgekeurde asset."

| Nr | Stap | Wat Notion erover vastlegt |
| --- | --- | --- |
| 1 | Cover Brief | De opdracht voor de kaft, afgeleid van het goedgekeurde manuscript en de Story Bible (CV-01). Velden in 7.3 |
| 2 | Eén tot drie composities, als beeld zonder tekst | Het beeldmodel maakt alleen het beeld. Kandidaatprompt in het voorbeeldbestand. "bij eerste pilot desnoods handmatig" |
| 3 | Beoordeling tegen de canon | Gezicht, leeftijd, haar, kleding en stijl volgens de goedgekeurde referenties (CV-05) |
| 4 | Titel zetten met gewone code | Exacte tekst, lettertype met licentie, niet afkappen (CV-09) |
| 5 | Beoordeling van de hele kaft | De rubric van 7.6 en de regels CV-01 t/m CV-12 |
| 6 | Menselijke vrijgave | "Menselijke vrijgave na visuele vergelijking en drukcontrole." (VF§4.5F) |
| 7 | Drukexport en mockups | Met "exact dezelfde goedgekeurde asset": het beeld op de site en in de drukproef is hetzelfde bestand |

Erbij staat: "Hergebruik centrale Story Bible, assetreferenties, versiebeheer en reviewrecords", "Geen nieuwe
agent verplicht; één module met heldere contracten." en "Voorkom dat een afgekeurde cover referentie wordt voor
binnenillustraties." (VF§4.5E). En bij het hervatten: "CoverBrief en QA aansluiten op bestaande kern, niet
opnieuw bouwen." (VF§4.5G).

### 7.3 De velden

Alle veldnamen letterlijk uit VF§4.5E (HYPOTHESE). De kolom 'Hoort bij' is AFGELEID uit de regels.

**CoverBrief (16 velden).**

| Veld | Hoort bij |
| --- | --- |
| `project_id`, `story_bible_version`, `manuscript_version` | CV-01: de kaft volgt het goedgekeurde manuscript en de Story Bible |
| `theme` | CV-04: de gebeurtenis (broertje of zusje) moet duidelijk zijn |
| `title`, `optional_subtitle` | CV-04 en CV-09: naam, titel en eventuele ondertitel |
| `protagonist_reference_ids` | CV-02 en CV-05: de hoofdpersoon |
| `supporting_character_ids` | CV-02: bijfiguren ondersteunen, verdringen niet |
| `motif_ids` | CV-06: één kernmotief en enkele ondersteunende details |
| `approved_setting_ids / thematic-setting flag` | CV-01: een goedgekeurde locatie, of een vlag dat de kaft een thematische scène toont die niet in het verhaal voorkomt |
| `tone` | CV-07: toon en palet |
| `style_reference_ids` | CV-05: dezelfde schildertechniek als het binnenwerk |
| `layout_template_version` | CV-03 en CV-09: de opmaak van de titel |
| `title_safe_zone` | CV-03: de rustige ruimte voor de titel |
| `output_format` | CV-10: maat en bestandsvorm |
| `explicit_exclusions` | CV-04 en CV-11: wat er niet op mag |

**CoverAttempt (10 velden).** `brief_version`, `model/settings`, `prompt_version`, `artwork_asset_id`,
`type_layout_version`, `render_asset_id`, `reference_hashes`, `timestamp`, `cost`, `review_status`. Welke
waarden `review_status` kan hebben: niet in Notion.

**Bevinding bij de kaft (9 velden).** `rule_id`, `severity`, `observed`, `expected`, `region`, `evidence`,
`certainty`, `revision_target`, `reviewer`.

Regel bij deze velden: "Nooit prompt- of referentiewijzigingen automatisch wereldwijd vrijgeven." (VF§4.5E).

### 7.4 De regels CV-01 t/m CV-12

De kolommen 'Regel' en 'Type' zijn letterlijk uit VF§4.5D. Status van alle twaalf: VOORLOPIG.

| ID | Regel / acceptatie (letterlijk) | Type (letterlijk) |
| --- | --- | --- |
| CV-01 | "Ontwerp vanuit goedgekeurd manuscript en Story Bible. Hoofdpersoon, titel en kerngebeurtenis moeten juist zijn; beeld mag een thematische compositie zijn, maar geen misleidende verhaalsituatie of onbevestigd persoonlijk feit introduceren." | "Harde inhoudscontrole" |
| CV-02 | "Eén dominante protagonist; standaard gecentreerd onder de titel. Secundaire personages ondersteunen de verhaalkern, niet verdringen. Optionele uitzondering wanneer andere compositie aantoonbaar beter werkt en mens goedkeurt." | "Merkdefault" |
| CV-03 | "Reserveer rustige titelruimte bovenaan. Startheuristiek 35–40% hoog, beeldzone 50–60%, randen variabel. Geen hard wetenschappelijk percentage; aanpassen aan titel, gezicht en formaat. Geen tekst over drukke details." | "Ontwerpheuristiek" |
| CV-04 | "Naam prominent, verhaaltitel groot genoeg, subtitel alleen indien deze betekenis toevoegt. Siblinggebeurtenis moet voor ouder duidelijk zijn via tekst en/of beeld. Voor Sophie: Sophie en de pannenkoekentijger / Een verhaal over grote zus worden. Geen dear chapter.-tekst op voorkant op wens [de eigenaar] voor deze cover; geen universeel verbod op uitgeversmerk elders." | "Merkdefault + feitelijke tekstcheck" |
| CV-05 | "Behoud gezicht, leeftijd, bril, haar, kledingcontext en terugkerende personages volgens goedgekeurde referenties. Gelijke stijl in penseelwerk, randzachtheid, anatomie, textuur, toon en kleurgebruik. Geen generieke 3D/cartoonstijl of ongewenste stijlverschuiving." | "Harde canoncontrole met menselijke review" |
| CV-06 | "Persoonlijke details selectief inzetten: een kernmotief + relevante ondersteunende details (bij Sophie tijgertekening, Bo, baby). Niet elk vragenlijstveld afbeelden; geen stereotype rol of geforceerde emoties." | "Redactionele controle" |
| CV-07 | "Warm, genuanceerd merkpalet; contrast en rustige achtergrond rond tekst. Kleur mag verhaal/moment volgen. Geen universele claim dat gedempte kleuren beter zijn voor kinderen; test met doelgroep." | "Merkdefault" |
| CV-08 | "Test op werkelijk weergegeven mobiele/productthumbnail (voorlopig 160 en 320 px breed), volledige digitale cover en proefdruk. Hoofdtitel moet op klein formaat leesbaar zijn; subtitel ten minste op normale productweergave en druk. Geen vaste puntenmaat zonder formaat." | "Interne teststandaard" |
| CV-09 | "Tekst bij voorkeur afzonderlijk deterministisch opmaken met gelicentieerde fonts, niet afhankelijk van beeldmodelspelling. Exacte Unicode-tekst, geen afbreekfouten/overlap, optische centrering, maat/regelafstanden passend. Lange namen/titels via typografische varianten, nooit afkappen." | "Technische controle" |
| CV-10 | "Flat artwork zonder mockup, aparte cover-export volgens actuele drukkerstemplate incl. afloop, veilige marges, rug en achterkaft waar nodig. 21 × 21 cm bij 300 ppi = circa 2480 × 2480 px vóór afloop als werkdoel; exacte leverancierseisen eerst verifiëren. Upscaling alleen herbeoordeeld; geen echte detailwinst veronderstellen." | "Technische gate" |
| CV-11 | "Voorkom ongeautoriseerde herkenbare kinderfoto's en het kopiëren van andermans kaften, logo's, personages of specifieke typografische composities. Externe coverreferenties alleen als abstracte ontwerpprincipes, niet als productiecanon." | "Rechten/privacy" |
| CV-12 | "Controleer na iedere revisie of eerder correcte eigenschappen zijn behouden. Geen auto-acceptatie op basis van één AI-score." | "QA-gate" |

### 7.5 Bewijs, soort controle en blokkade per regel

Deze tabel is AFGELEID. Notion geeft per regel alleen het type en zegt daarnaast wat altijd blokkeert: "Elke
kritieke fout (verkeerde persoon/naam/rol, onleesbare titel, ernstige anatomie, rechten, incorrecte export)
blokkeert." (VF§4.5F). De soorten controle zijn: **code** (gewone software: tekst, pixels, bestandsgegevens,
administratie), **model** (een multimodaal model moet het beeld begrijpen) en **mens**.

In de kolom 'Blokkerend?' is 'ja' de uitkomst 'blokkeert altijd' van deel 8.3. 'Nee' betekent: geen harde fout.
Een afwijking is dan een bevinding voor de beoordelaar, en een mens beslist of de kaft wordt gereviseerd of zo
wordt goedgekeurd (AFGELEID uit de rubric van 7.6 en uit de uitzondering in CV-02).

| ID | Benodigd bewijs | Soort controle | Blokkerend? |
| --- | --- | --- | --- |
| CV-01 | Cover Brief met de versies van manuscript en Story Bible; de goedgekeurde titel; het kaftbeeld | Code: brief volledig, versies kloppen, titel gelijk aan de bron. Model en mens: juiste hoofdpersoon, geen misleidende situatie, geen onbevestigd feit | Ja: 'Harde inhoudscontrole'; verkeerde persoon, naam of rol is kritiek |
| CV-02 | Kaftbeeld; referenties van de hoofdpersoon; de brief | Model en mens | Nee, het is een merkstandaard. Afwijken mag alleen als een mens het goedkeurt |
| CV-03 | Kaftbeeld zonder tekst; `title_safe_zone`; de gezette titel | Code: ligt de titel in de zone, en hoe druk is het beeld onder de letters (contrast en detail in pixels). Model of mens voor het geheel | Nee, het is een heuristiek. Wel als de titel er onleesbaar door wordt |
| CV-04 | De exacte naam, titel en ondertitel uit de bron; `explicit_exclusions` | Code: de gezette tekst is gelijk aan de bron en er staat geen niet-gevraagde tekst. Mens: is de gebeurtenis duidelijk | Ja bij een verkeerde naam of titel ('feitelijke tekstcheck'). De rest is merkstandaard |
| CV-05 | Goedgekeurde personagereferenties; de stijlmaster; het kaftbeeld | Model, en altijd ook een mens ('met menselijke review') | Ja: 'Harde canoncontrole' |
| CV-06 | De bevestigde persoonlijke details uit de Story Bible; `motif_ids` | Model en mens (redactioneel) | Nee. Een onbevestigd persoonlijk feit valt onder CV-01 en blokkeert wel |
| CV-07 | De kaft met gezette titel | Code: contrast tussen letters en achtergrond. Model of mens: het palet | Nee, het is een merkstandaard |
| CV-08 | De gezette kaft verkleind tot 160 en 320 pixels breed; de volledige digitale kaft; een proefdruk | Code maakt de verkleiningen. Model of mens beoordeelt de leesbaarheid. De proefdruk beoordeelt alleen een mens | Ja als de hoofdtitel klein onleesbaar is. Of een proefdruk per boek nodig is: niet in Notion |
| CV-09 | De exacte Unicode-tekst uit de bron; het lettertype met licentie; de gezette titel | Code: tekst komt uit de bron, geen afkapping, geen overlap, geen foute afbreking | Ja bij afwijkende of afgekapte tekst |
| CV-10 | Bestandsgegevens (pixels, verhouding); de bevestigde maten van de drukker; het exportbestand | Code | Ja: 'Technische gate'; een incorrecte export is kritiek |
| CV-11 | Herkomst en rechten van elke gebruikte referentie; geen kaft van een ander en geen foto van een echt kind als referentie | Code voor de administratie. Mens: lijkt het op een bestaande kaft, een logo of een personage van een ander | Ja: rechten zijn kritiek |
| CV-12 | De vorige en de nieuwe versie; de lijst van wat al goed was | Model en mens. Code bewaakt dat één AI-score nooit vanzelf goedkeurt | Ja als een kritieke eigenschap door de revisie fout is geworden; anders revisie |

### 7.6 De rubric voor de kaft

Letterlijk (VF§4.5F, 'Voorstel'; HYPOTHESE): "0–2 per dimensie (0 = fout, 1 = revisie nodig, 2 = overtuigend):
identiteit/canon; thematische duidelijkheid; inhoudelijke trouw; visuele hiërarchie; typografische
leesbaarheid; schildertechniek/merkconsistentie; anatomie/artefacten; technische export. Geen gewogen
totaalscore of arbitraire 90%-gate."

- Acht dimensies, elk 0, 1 of 2. De scores worden niet opgeteld.
- Kritieke fouten blokkeren altijd (zie 7.5).
- "Menselijke vrijgave na visuele vergelijking en drukcontrole."
- "OCR kan helpen, maar deterministische tekstbron en visuele beoordeling blijven leidend."

### 7.7 Testgevallen voor de kaft

Uit VF§4.5F (HYPOTHESE):

| Soort | Gevallen |
| --- | --- |
| Profielen | Sophie (baby geboren, lang titelwoord); Noah (2 jaar, baby op komst, weinig invoer); Mila (ander thema binnen broertje of zusje en eigen voorkeur); een nieuw, ongezien fictief profiel "met lange naam, onbekend babygeslacht of andere gezinsvorm" |
| Bewust foute gevallen | "verkeerd kapsel/ogen, fout gespelde titel, baby ontbreekt terwijl tekst ook onduidelijk is, onrustige titelzone, onbedoeld cartoony, generieke stijl" |
| Goed tegenvoorbeeld | "goede asymmetrische cover als tegenvoorbeeld": een goede kaft die van de standaard afwijkt mag niet worden afgekeurd |
| Wat wordt gemeten | "Meet precision/recall per fouttype, correcties, regressies, kosten en tijd. Bewaar positief én negatief voorbeeld, oorspronkelijke input en versie." |

Notion beschrijft ook een verkennende test met 5 tot 10 gezinnen en later een test in de webshop. Dat is geen
onderdeel van de engine. De grens die erbij staat: "Geen fictieve uplift."

### 7.8 De kaft van Sophie

| Onderwerp | Wat Notion zegt | Bron |
| --- | --- | --- |
| Bestand | `image(20261215-173640).webp`, een vierkante kaft met een tuinscène, ontvangen op 15 december 2026. "Beeld zelf niet in Notion geüpload." | VF§4.5 |
| Wat erop staat | "Sophie centraal op kleed; titel in rustige ivoorruimte met bladomlijsting; tekening en Bo vooraan; mama met baby linksachter." De Master: "gecentreerde hoofdpersoon, grote titel, familie/baby, geen publishertekst op voorkant" | VF§4.5C (V07), M§E |
| Tekst op de kaft | Titel 'Sophie en de pannenkoekentijger', ondertitel 'Een verhaal over grote zus worden'. Geen merknaam op de voorkant van deze kaft | VF§4.5D (CV-04) |
| Oordeel | "Sterke kandidaat voor merkbenchmark. Controleer gelijkenis, subtitelgrootte, mogelijke dubbelzinnigheid blikrichting/tekening en trouw aan manuscript. Tuin is promotionele themascène, niet vastgesteld als gebeurtenis in verhaal." | VF§4.5C (V07) |
| Status | "Huidige Sophie-cover is kandidaat, niet bewezen schaalbare output." en "Geen goedkeuring van drukbestand." | VF§4.5G, VF§4.5 |
| Notitie bij de kandidaatprompt | "tuin is voorgestelde thematische scène, mama met baby in groene kleding, Sophie met blauwe trui en tijgertekening, Bo; geen wijziging van bestaande keukenassets." | VF§4.5E |

### 7.9 Wat het onderzoek en de voorbeelden voor het ontwerp betekenen

Notion haalt uit het bronnenregister en de vergelijkingsset een paar ontwerpprincipes. Ze staan hier met het
nummer van de bron; de bronnen zelf staan in Notion (VF§4.5B en VF§4.5C). Status: HYPOTHESE, want Notion noemt
het aanwijzingen en vakadvies, geen bewijs. Voor de bouw geldt: "Voor de volgende implementatie moet onderscheid
blijven bestaan tussen bronbevinding, ontwerpinterpretatie, merkkeuze en toetsbare hypothese." (VF§4.5A).

| Bron | Wat het voor de kaft betekent (letterlijk) |
| --- | --- |
| C01 | "Herkenbare protagonist en begrijpelijk beeld zijn plausibele uitgangspunten." |
| C02 | "Ontwerp voor twee gebruikers: kind wil ontdekken, ouder beoordeelt geschiktheid." |
| C04 | "Beoordeel afbeelding, titel, informatie en fysieke indruk gezamenlijk." |
| C05 | "voorkom concurrerende details bij titel en kernhandeling" |
| C07 | "test werkelijke leesbaarheid en lettergrootte" |
| P01 | "origineel concept, sterke typografie, passend bij markt, aantrekkingskracht voor kind én volwassene, werking op klein digitaal formaat" |
| P02 | "Ontwerp kaft vanuit manuscript en coverbrief; tekst en beeld samen plannen, afzonderlijk kunnen uitvoeren." |
| V01 | "Sterk silhouet en rustige titelzone" |
| V02 | "Organische omlijsting, centrum versus randen, duidelijke titel/beeldhiërarchie." |
| V03 | "Thematische herkenning en personalisatie direct zichtbaar" |
| V04 | "Eén directe relatie kan thema dragen zonder uitgebreide omgeving." |
| V05 | "asymmetrie en kleine personages zijn geldige tegenvoorbeelden tegen universele centrering/grootte" |
| V06 | "Geen universele lay-out; consistentie binnen eigen serie ≠ één compositie voor alle verhalen." |

Wat het onderzoek niet aantoont, zegt Notion er steeds bij. De samenvatting van Notion zelf (VF§4.5B): "direct
bewijs ondersteunt betekenis van kaft en herkenbare beeldinhoud voor keuze; geen gevonden betrouwbare studie
bepaalt ideale procentuele compositie, centrering, serif, 3 regels, naamgrootte, gouden ratio of exact
kleurgebruik voor onze doelgroep. De gewenste stijl is een merkbesluit dat we toetsen." Twee grenzen die voor de
engine tellen: er is geen bewezen beste compositie, en een goede kaft die van de standaard afwijkt, is geen fout
(V05, V06 en het tegenvoorbeeld in 7.7).

### 7.10 Wat Notion over de kaft niet vastlegt

Niet in Notion: het ontwerp van de achterkant en de rug (CV-10 noemt alleen "rug en achterkaft waar nodig"), het
lettertype, de kleur en de grootte van de titel, de titelzone in millimeters, een vastgestelde prompttemplate
voor de kaft, hoe uit één tot drie varianten wordt gekozen, en of de titelzone net als in het binnenwerk een
geschilderde ivoren zone is. Zie deel 11, punt 11.

Niet verwarren met de website. In de hero van de webshop staat een getekend boek: "Versie A: staand boek, kaft
in Forest Ink met gouden titel 'Sophie wordt grote zus'." Notion zegt daarover: "De boeken zijn tijdelijke
mock-ups. Kaft, plaat en het stukje verhaal zijn verzonnen voorbeelden met het fictieve profiel Sophie." (beide
WS§5). Dat is dus geen ontwerp voor de kaft van het boek, en de titel is een andere dan die van het manuscript
(7.8). De kleuren van de website staan in deel 10.3.

---

## Deel 8 — Visuele kwaliteitscontrole: de poorten

### 8.1 Welke poorten er zijn

De Master noemt drie groepen (M§H): "Use Visual Framework VS01–10 and Cover Framework CV01–12, plus additions:
QA-NEW01 […]". Samen zijn dat 28 poorten.

| Groep | Aantal | Waar | Status |
| --- | --- | --- | --- |
| VS01 t/m VS10 | 10 | VF§L6 (leidend blok van 16 december 2026) | VASTGESTELD |
| QA-NEW01 t/m QA-NEW06 | 6 | M§H | VASTGESTELD |
| CV-01 t/m CV-12 | 12 | VF§4.5D; uitgewerkt in deel 7 | VOORLOPIG |

Een poort is een vaste controlevraag met een eigen nummer. Het nummer komt in elke bevinding terug (`rule_id`,
zie 8.8). Zo is later te tellen welke soort fout vaak voorkomt en welke de controle mist.

### 8.2 Regels voor oordelen en scoren

| Regel | Letterlijk | Bron | Status |
| --- | --- | --- | --- |
| Geen totaalscore | "Geen fictieve totaalscores of ongetoetste automatische vrijgave." | VF§L6 | VASTGESTELD |
| Geen algemene drempel | "No arbitrary universal score threshold." en "Geen universele drempel vastgesteld, geen gemeten detectiescores." Voor de tekst geldt hetzelfde: "Beoordeel concreet op passages, geen verzonnen totaalscore of numerieke drempel." | M§H, BP§QC, EF§V1 | VASTGESTELD; in EF§V1 VOORLOPIG |
| Een harde fout blokkeert altijd | "Kritieke verkeerde identiteit/verhaaltekst/inhoud, ernstige anatomie of technische fouten blokkeren." | VF§L6 | VASTGESTELD |
| De lijst van harde fouten | "hard failures include wrong identity/role/baby phase, altered manuscript, serious anatomy, unreadable/overflowing text, privacy/rights and failed technical checks" | M§H | VASTGESTELD |
| Een blokkerende fout wordt nooit weggemiddeld | "Kritieke fout = blokkeren, niet uitmiddelen." | BP§H6 | HYPOTHESE (historisch); de opdracht legt het vast, zie onder de tabel |
| De oudere lijst van blokkerende fouten | "Blokkerend: onjuiste identiteit/gezinsgegevens, onveilige of beschamende boodschap, ernstige anatomie, inconsistente illustratie, foutieve PDF, verkeerde versie, privacyprobleem." | BP§H7 | HYPOTHESE (historisch). Noemt drie dingen die niet in de lijst van de Master staan: een onveilige of beschamende boodschap, een inconsistente illustratie en een verkeerde versie |
| Een onjuist persoonlijk gegeven is altijd afkeur; een voorkeur niet | "Afkeur van onjuiste persoonlijke gegevens is hard; ruimte voor gemotiveerde redactionele afwijking van voorkeuren." | PL (V0.2) | HYPOTHESE (werkbasis van de vragenlijst). Past bij de harde fout over identiteit en rol in de lijst van de Master |
| Een bewust goedgekeurde afwijking is geen harde fout | "Do not treat guideline deviations as hard failures where intentionally approved" | M§H | VASTGESTELD |
| Smaak, bedoelde wijziging en fout uit elkaar houden | "Maak onderscheid tussen smaak, bewuste scenewijziging en fout." en "Classificeer smaak versus fout en toegestane sceneverandering." | VF§L6, BP§QC | VASTGESTELD |
| Bedoelde wijzigingen apart bijhouden | "Track intended changes separately from errors, missed/false flags, regressions." | M§H | VASTGESTELD |
| Eerst de AI, zonder menselijke labels | "Independent first AI review before human labels" en "Beoordeel beeld eerst zonder menselijke foutlabels; vergelijk daarna tegen menselijke annotaties." | M§H, VF§L6 | VASTGESTELD |
| Een mens beoordeelt vóór vrijgave | "human review before release" | M§H | VASTGESTELD |
| Het oordeel van de mens is de maatstaf | "menselijke QA bepaalt voorlopige ground truth" | BP§QC | VASTGESTELD |
| Elke spread en het geheel | "Review every spread and entire sequence/cover." | M§H | VASTGESTELD |
| Begrensd aantal pogingen | "Voor kritieke fouten menselijke vrijgave en begrensde retries; bij falen blokkeren/handmatig beoordelen." | BP§QC | VASTGESTELD; het aantal: niet in Notion |
| Eén AI-score keurt nooit vanzelf goed | "Geen auto-acceptatie op basis van één AI-score." | VF§4.5D (CV-12) | VOORLOPIG |
| Niets leert of promoveert vanzelf | "no automatic model learning or prompt promotion" en "Feedback maakt modelgewichten niet automatisch slimmer; systeemgedrag verbetert door gecontroleerde wijzigingen" | M§H, BP§QC | VASTGESTELD |
| Geen belofte | "Geen garantie foutloze controle." Eerder al: "Geen garantie dat AI afwijkingen ziet; in pilot menselijke controle." | BP§QC, BP§H6 | VASTGESTELD; de tweede zin HYPOTHESE (historisch) |

De opdracht van de eigenaar zegt het zo (geen Notion): "Een blokkerende fout mag nooit door een willekeurige
totaalscore worden gecompenseerd." (Opdracht).

Een ouder voorstel werkte wel met cijfers (BP§H7, HYPOTHESE (historisch)): "Rubric 1–5 op plot, voorleesritme,
taal, emotionele geloofwaardigheid, personalisatie, beeldconsistentie, beeldcompositie; voorlopig minimaal 4 op
elk criterium plus nul blokkerende fouten en menselijke goedkeuring." Ook daar telde een blokkerende fout dus
apart en keurde een mens goed. De cijfers gelden niet meer. De Blueprint zegt zelf dat "vaste scoregrenzen" uit
het oude deel "niet bindend" zijn (BP§ARCH, onder 'Afbakening en hervatpunt'). In hetzelfde blok staat: "Geen
universele drempel vastgesteld" (BP§QC). Voor de kaft bestaat een rubric van 0 tot 2 per dimensie, zonder
optelling (deel 7.6).

### 8.3 Drie soorten controle

Notion verdeelt het werk zo (BP§QC, VASTGESTELD): "Softwarechecks afmetingen, referentie-/versie-ID,
aanwezigheid bestanden, tekstfit; AI controleert betekenis, herkenbaarheid en compositie; menselijke QA bepaalt
voorlopige ground truth."

| Soort | Wat het is | Wat Notion eraan toewijst |
| --- | --- | --- |
| Code | Gewone software. Geeft bij dezelfde invoer altijd dezelfde uitkomst. Werkt op pixels, bestandsgegevens, tekst en administratie | Afmetingen, nummers en versies van referenties, aanwezigheid van bestanden, of de tekst past |
| Model | Een AI-model dat beelden kan beoordelen. Kan fouten missen en fouten melden die er niet zijn | Betekenis, herkenbaarheid en compositie |
| Mens | Een persoon die kijkt en beslist | De maatstaf waartegen de AI wordt gemeten, en de vrijgave |

Vier grenzen die Notion noemt:

- Gewone code waar het kan, en geen blind vertrouwen in het model: "Controleer waar mogelijk met gewone code;
  AI-beoordeling is niet foutloos." (HUB (historisch blok), HYPOTHESE).
- Beelden op elkaar leggen werkt alleen bij dezelfde camerastand: "Voor vaste camera overlay/beeldregistratie
  waar nuttig; andere hoek vereist visuele beoordeling, geen pixelgelijkheid." (BP§QC).
- Tekst herkennen in een beeld is een hulpmiddel, geen bewijs: "OCR kan helpen, maar deterministische tekstbron
  en visuele beoordeling blijven leidend." (VF§4.5F).
- Controles met code vangen niet alles: "Schemas en deterministic checks voorkomen ontbrekende velden maar niet
  alle inhoudsfouten." (BP§H5, HYPOTHESE).

In de tabellen van 8.5 en 8.7 staat per poort wat elk van de drie kan doen. Die verdeling per poort is AFGELEID:
Notion geeft alleen de algemene verdeling hierboven.

De kolom 'Blokkerend?' gebruikt drie uitkomsten. Ook die indeling is AFGELEID, uit de regels van 8.2.

| Uitkomst | Betekenis | Grond in Notion |
| --- | --- | --- |
| Blokkeert altijd | Een harde fout. Het beeld of het boek gaat niet verder. Geen score en geen andere poort maakt het goed | De lijst van harde fouten (M§H) en VF§L6 |
| Afkeur | Het beeld wordt zo niet goedgekeurd: reviseren, of een mens keurt de afwijking bewust goed | De kolom 'Afkeur/revisievoorbeeld' (VF§L6) en de regel over bewust goedgekeurde afwijkingen (M§H) |
| Signaal | Een melding voor de beoordelaar; geen afkeur | "als aparte QA-signaal, niet automatisch afkeur van bewuste herhaling" (M§D) |

### 8.4 VS01 t/m VS10: de tekst uit Notion

De kolommen 'Controle' en 'Afkeur- of revisievoorbeeld' zijn letterlijk uit VF§L6. Status van alle tien:
VASTGESTELD.

| ID | Controle (letterlijk) | Afkeur- of revisievoorbeeld (letterlijk) |
| --- | --- | --- |
| VS01 | "Schildertechniek, randen, materiaal- en gezichtstextuur matchen stijlmaster" | "Plots cartoonachtig of glad 3D; style drift" |
| VS02 | "Identiteit, leeftijd, haar, kledingcontext en anatomie" | "Verkeerde bril, andere moeder, volwassen peuter; character drift" |
| VS03 | "Eigen locatie, meubilair en terugkerende objecten bij scene/time continuity" | "Verplaatste ramen/radiator, andere auto, onverklaarde ontbrekende stoel; spatial/object drift" |
| VS04 | "Manuscript en scène kloppen, verhaalfase baby correct, geen extra gezinsleden" | "Geboren baby in Noahs voorbereidingsverhaal; verkeerd aantal auto's; copy van Sophie-hond" |
| VS05 | "Rustige titelvrije tekstzone, natuurlijk geschilderde overgang en bladaccent" | "Tekst over gezicht, abrupt verticaal afsnijden van scène, planten die als nieuw kamerobject worden gelezen" |
| VS06 | "Typografische exactheid, contrast, regels, marges en vouwveiligheid" | "Verkeerde spelling, gemiste zin, overloop, onleesbare tekst of gezicht in rug" |
| VS07 | "Licht, tijdlijn en kleuren consistent of bewust veranderd" | "Nacht buiten maar harde directe zonnestralen binnen; verkeerde dagkleding" |
| VS08 | "Technische export" | "Verkeerde aspectratio, screenshot als drukasset, onvoldoende resolutie, foutieve bleed" |
| VS09 | "Integrale consistentie over alle spreads én cover" | "Individueel mooie beelden maar verschillende gezinnen, techniek of onveranderde objecten wisselen" |
| VS10 | "Regressie na revisie" | "Correctie stijl verandert eerder juiste locatie of personage" |

Opmerking bij VS05. Het woord 'bladaccent' stamt uit de tijd dat de bladertak van Noah op elke spread moest
komen. Die verplichting is vervallen: "botanische tak is geen universele verplichting; accent volgt
kind/verhaal" (VF§LA). AFGELEID: lees 'bladaccent' als het paginaornament van dit kind (deel 3.5). QA-NEW03 werkt
die controle verder uit.

### 8.5 VS01 t/m VS10: bewijs, soort controle en blokkade

Deze tabel is AFGELEID (zie 8.3). 'Wanneer' verwijst naar de stappen van deel 2.1.

| ID | Benodigd bewijs | Wat code kan | Waarvoor een model of een mens nodig is | Blokkerend? | Wanneer |
| --- | --- | --- | --- | --- | --- |
| VS01 | De stijlmaster VIS-S01 als bestand; het beeld op de oorspronkelijke resolutie; de versie van het stijlprofiel | Alleen de randvoorwaarden: is de master aanwezig, in de juiste versie en met de juiste hash | Model en mens: de schildertechniek vergelijken. Zolang de master ontbreekt, is deze poort niet uit te voeren (deel 11, punt 1) | Afkeur. Stijl staat niet in de lijst van harde fouten | Stap 5; over het hele boek in stap 9 (VS09) |
| VS02 | De goedgekeurde personagereferenties van dit project; de scene brief (wie, welke kleding, welk tijdstip); de leeftijd uit de Story Bible; het beeld | Administratie: de referenties bestaan, zijn goedgekeurd en horen bij dit project | Model en mens: gezicht, leeftijd, haar, bril, kleding, handen en ledematen | Blokkeert altijd bij een verkeerde identiteit of rol en bij ernstige anatomie. Een kleine afwijking: afkeur | Stap 5 |
| VS03 | Locatie- en objectreferenties; eerdere goedgekeurde spreads van dezelfde plek; `locked_elements` en `intended_changes` | Bij dezelfde camerastand: beelden op elkaar leggen als hulpmiddel. Verder alleen administratie | Model: vergelijken met de andere beelden. Mens: altijd, want juist hier miste de AI eerder fouten (BP§QC) | Afkeur. De eigenaar wees zo'n fout aan in het keukenbeeld met moeder en baby en keurde daarna de hertest V2 af (deel 9.6, geval 1 en 4); de projecthub vat samen: "keuken V1/V2 afgekeurd op meubel/objectcontinuïteit" (HUB (historisch blok)). Staat niet in de lijst van harde fouten | Stap 5 en 9 |
| VS04 | De exacte tekst van de spread; de scene brief; gezin, babystatus en tijdlijn uit de Story Bible; het beeld | De scene brief vergelijken met de Story Bible: komen er alleen bevestigde gezinsleden in voor, klopt de babyfase | Model en mens: wat er werkelijk in beeld staat (wie, hoeveel, welke handeling) | Blokkeert altijd bij een verkeerde rol, een verkeerde babyfase of een extra gezinslid. Een andere afwijking van tekst of scène, bijvoorbeeld een verkeerd aantal voorwerpen: afkeur | Stap 5 |
| VS05 | Het beeld; `layout_type`; `text_safe_zone`; `accent_brief`; het gezette tekstblok | Pixels meten in de zone: hoe licht, hoe egaal, hoeveel detail, is er een harde rechte rand. Controleren dat het tekstblok binnen de rustige zone valt | Model en mens: is de overgang natuurlijk geschilderd, leest het ornament als ornament, staat er niets belangrijks of geen letter in de zone | Afkeur. Wordt de gezette tekst er onleesbaar door, bijvoorbeeld over een gezicht of een druk deel, dan blokkeert het altijd (harde fout "unreadable/overflowing text", M§H) | Stap 5 voor het beeld; stap 9 met de gezette tekst |
| VS06 | De gezette spread; het bronmanuscript; het opmaakprofiel (lettertype, grootte, regelafstand, marges); de vouwzone | Bij gezette tekst alles: tekst gelijk aan de bron, geen overloop, marges, niets in de vouw, contrast gemeten onder de letters, lettertype ingesloten | Model of mens: staat er een gezicht in de vouw. Bij een handmatige proef met tekst in het beeld: tekstherkenning als hulp en altijd een mens | Blokkeert altijd bij gewijzigde tekst, overloop of onleesbare tekst, en bij tekst buiten de veilige marge van het drukbestand (een mislukte technische controle). Anders afkeur: een gezicht in de vouw, een marge die smaller is dan het opmaakprofiel vraagt maar binnen de veilige marge blijft, of te weinig contrast terwijl de tekst nog leesbaar is | Stap 9. Bij een handmatige proef ook stap 5 |
| VS07 | Tijdstip en plek uit de scene brief; de spreads ervoor en erna; het palet uit de Story Bible; `intended_changes` | Weinig; kleurverschillen meten kan hooguit een signaal geven | Model en mens: klopt het licht met het tijdstip, klopt de kleding met het moment | Afkeur | Stap 5 en 9 |
| VS08 | Bestandsgegevens: pixels, verhouding, bestandsvorm, kleurmodus, herkomst; de maten van de drukker; het exportbestand | Alles: verhouding, aantal pixels, ppi op de geplaatste maat, afloop, herkomst (geen schermafdruk), hash | Niets. De proefdruk beoordeelt een mens, buiten de engine | Blokkeert altijd (mislukte technische controle). Voor de resolutie geldt het voorstel van deel 11, punt 4: blokkeren onder het minimum van de drukker (150 ppi); tussen 150 en 300 ppi een waarschuwing met de gemeten waarde. Of 300 ppi moet blokkeren, beslist de eigenaar | Stap 5 voor het bestand van het model; stap 11 voor de export |
| VS09 | Alle goedgekeurde beelden, de kaft, de referenties en het manuscript; een overzicht van alle spreads naast elkaar | Volledigheid: alle spreads aanwezig, dezelfde profielversies, het overzicht maken | Model: in overlappende groepen met daarna één samenvatting (deel 9.4). Mens: het eindoordeel | Blokkeert altijd als het gezin tussen spreads verschilt. Anders afkeur | Stap 9 |
| VS10 | De versie vóór en na de revisie; de eerdere bevindingen; wat al goed was; `intended_changes` | Alle controles met code opnieuw draaien. Bij een plaatselijke correctie: pixels buiten het gecorrigeerde gebied vergelijken | Model en mens: oud en nieuw naast elkaar | Blokkeert altijd als de revisie een harde fout heeft gemaakt. Anders afkeur: opnieuw reviseren | Stap 6, na elke revisie |

Bij VS08 hoort de waarschuwing dat een etiket niets bewijst: "Werkelijke modeluitvoer inspecteren, niet uit
screenshot of 4K-label afleiden." (VF§L4). De opdracht zegt hetzelfde: "Controleer de werkelijke aspectratio,
resolutie en veilige tekstzone van output. Neem nooit zonder verificatie aan dat een provider exact 2:1 of
voldoende resolutie ondersteunt." (Opdracht).

### 8.6 QA-NEW01 t/m QA-NEW06: de tekst uit Notion

Letterlijk uit M§H. Status van alle zes: VASTGESTELD.

| ID | Definitie (letterlijk) |
| --- | --- |
| QA-NEW01 | "exact source text comparison (no invented passages, punctuation/paragraph checks)" |
| QA-NEW02 | "age/length/read-aloud and text-zone fit" |
| QA-NEW03 | "child-specific accent appropriate/subordinate/timeline-safe" |
| QA-NEW04 | "meaningful new narrative moment versus near-duplicate" |
| QA-NEW05 | "same prompt manifest for manual/API, visual parity of final typeset output" |
| QA-NEW06 | "no unresolved placeholders or unknown canonical asset treated as approved" |

### 8.7 QA-NEW01 t/m QA-NEW06: bewijs, soort controle en blokkade

Deze tabel is AFGELEID (zie 8.3).

| ID | Benodigd bewijs | Wat code kan | Waarvoor een model of een mens nodig is | Blokkerend? | Wanneer |
| --- | --- | --- | --- | --- | --- |
| QA-NEW01 | De goedgekeurde versie van het manuscript met de alinea-indeling; de tekst die op de pagina is gezet | Alles bij gezette tekst: teken voor teken vergelijken, met leestekens en alinea's | Bij een handmatige proef met tekst in het beeld: tekstherkenning als hulp en altijd een mens | Blokkeert altijd (gewijzigd manuscript) | Stap 9. Bij een handmatige proef ook stap 5 |
| QA-NEW02 | Het leeftijdsprofiel; het aantal woorden per spread en in totaal; de uitkomst van het zetten | Woorden tellen en vergelijken met het kandidaatprofiel (deel 6.6). Meten of de tekst in het kader past | Voorleeskwaliteit: een taalmodel of een mens. Dat hoort bij de redactionele specificatie | Blokkeert altijd bij overloop. Een lengte buiten het kandidaatprofiel is een signaal: de profielen zijn VOORLOPIG | Stap 2 (lengte) en stap 9 (passen) |
| QA-NEW03 | `accent_brief`; de bevestigde interesses en het gezin uit de Story Bible; de tijdlijn van het manuscript; het beeld | Is er een goedgekeurd motief of de waarde `NONE` | Model en mens: past het bij dit kind, blijft het ondergeschikt aan de tekst, verklapt het niets en toont het geen verhaalobject te vroeg | Blokkeert altijd bij twee van de vier verboden van deel 3.5: een onjuiste familieafbeelding en een nieuw onbevestigd persoonlijk detail. Afkeur bij de andere twee (een spoiler, een verhaalobject vóór zijn ontstaan) en bij een accent dat niet ondergeschikt blijft aan de tekst | Stap 5 |
| QA-NEW04 | Deze spread en de andere relevante spreads; `intended_changes`; het verhaalmoment uit de scene brief | Een maat voor gelijkenis tussen twee beelden, als eerste signaal. Een grens daarvoor: niet in Notion | Model en mens: is dit een nieuw betekenisvol moment | Signaal | Stap 5 en 9 |
| QA-NEW05 | De manifesten van de handmatige route en de API-route; de gezette productiespread; het handmatig goedgekeurde voorbeeld | De manifesten vergelijken: dezelfde templateversie, profielen, invoer en hash van de prompt. Lettertype, grootte, marges en regeleinden vergelijken | Model of mens: zien de twee er gelijkwaardig uit. Gelijke pixels zijn geen eis | Afkeur tot het verschil is onderzocht: "do not silently approve" (M§F) | Stap 9, en bij elke wijziging van template of profiel |
| QA-NEW06 | De samengestelde prompt; de status van elk gebruikt asset | Alles | Niets | Blokkeert altijd: de compiler geeft de prompt niet uit | Stap 3 en 4, vóór elke generatie |

Bij QA-NEW05 hoort de grens die Notion zelf trekt: "Exact gelijke pixels zijn niet te beloven door stochastische
modellen, UI/API-instellingen of modelversies; doel is gelijkwaardige stijl, inhoud, layout en kwaliteit."
(M§F).

Bij QA-NEW03 is 'blokkeert altijd' voor een onbevestigd persoonlijk detail een strenge lezing van deze
specificatie (AFGELEID). De lijst van harde fouten in de Master noemt identiteit en rol, niet uitdrukkelijk elk
persoonlijk detail. Voor de kaft noemt Notion het wel een harde controle (CV-01: geen "onbevestigd persoonlijk
feit"), en de template verbiedt "unsupported personal details" (blok B06). De eigenaar kan dit versoepelen tot
afkeur.

Losse letters in het beeld. De template verbiedt "extraneous text" en in `ARTWORK_ONLY` elke letter. Toch wijst
Notion daarvoor geen eigen poort aan. Zie deel 11, punt 14.

### 8.8 Wat per bevinding wordt vastgelegd

Letterlijk (VF§L6, VASTGESTELD): "Log per bevinding: rule_id, scene_id, referentieversie, expected/observed,
locatie/regio, bewijs, severity, zekerheid, intentional_change, revision_target, reviewer."

| Veld | Betekenis | Waarden |
| --- | --- | --- |
| `rule_id` | De poort: VS01–VS10, QA-NEW01–06 of CV-01–CV-12 | De 28 nummers |
| `scene_id` | De scène of spread | — |
| `referentieversie` | Tegen welke versie van welke referentie is vergeleken | — |
| `expected/observed` | Wat er had moeten zijn en wat er te zien is | Vrije tekst |
| `locatie/regio` | Waar in het beeld | Vorm (bijvoorbeeld een rechthoek in procenten): niet in Notion |
| `bewijs` | Waaruit het blijkt (een uitsnede, een meting, een vergelijking) | — |
| `severity` | Hoe ernstig | Een schaal voor beelden: niet in Notion. Wel het onderscheid tussen kritiek (blokkeert) en de rest. Voor de tekst noemt Notion drie niveaus (EF§V1, VOORLOPIG): "blokkade (harde fout), wezenlijke redactionele tekortkoming (herzien), kleine polish (optioneel)" |
| `zekerheid` | Hoe zeker de beoordelaar is | Een schaal: niet in Notion |
| `intentional_change` | Is dit een bedoelde wijziging en dus geen fout | Ja of nee (AFGELEID) |
| `revision_target` | Wat er moet worden aangepast | — |
| `reviewer` | Wie de bevinding deed: welk model of welke mens | — |

De kaft heeft een eigen, kortere lijst van negen velden (deel 7.3). De twee lijsten verschillen in de namen
(Engels bij de kaft), in de velden `scene_id`, `referentieversie` en `intentional_change`, die bij de kaft
ontbreken, en in `expected/observed`: dat zijn bij de kaft twee velden (`observed` en `expected`). VOORSTEL: één
vorm voor alle bevindingen, met de elf velden van deze lijst; een bevinding over de kaft verwijst dan naar de
kaft in plaats van naar een scène.

Daarnaast bewaart het Lab per poging (BP§QC, zie deel 2.4): de AI-beoordeling van vóór de menselijke feedback,
de menselijke observatie, "gemiste/onterechte meldingen", de "mogelijke oorzaak (hypothese)", de wijziging, het
vervolgresultaat, de kosten en de menselijke tijd.

Een ouder voorschrift voor beoordelaars vraagt bijna dezelfde velden en voegt één regel toe (BP§H5, HYPOTHESE
(historisch)): "Reviewers lezen onafhankelijk zonder schrijverargumentatie; leveren issue-ID, spread-ID, bewijs,
severity, voorstel; geen stille edits." Een beoordelaar past dus zelf niets aan. Hij meldt, een ander wijzigt,
en daarna volgt een "volledige hercontrole na wijziging" (BP§H5).

### 8.9 Meten of de controle werkt

De controle zelf moet gemeten worden. Notion geeft de definities (BP§QC, VASTGESTELD): "Meet detectie op
gelabelde voorbeelden: recall = gevonden echte fouten / alle gelabelde echte fouten, precision = echte fouten /
alle meldingen, false negatives en false positives per fouttype; revisies controleren ook regressies in eerder
correcte delen."

| Begrip | Betekenis in gewone woorden |
| --- | --- |
| Recall | Van alle echte fouten: welk deel heeft de controle gevonden |
| Precision | Van alle meldingen van de controle: welk deel was een echte fout |
| False negative | Een echte fout die de controle miste |
| False positive | Een melding die geen fout bleek |
| Regressie | Iets dat goed was en door een revisie fout is geworden |

Rekenvoorbeeld met verzonnen getallen (AFGELEID). Mensen hebben in een testset 20 echte fouten aangewezen. De AI
doet 18 meldingen; 15 daarvan zijn echte fouten. Dan is de recall 15 van 20 (75%) en de precision 15 van 18
(83%). Er zijn 5 gemiste fouten en 3 onterechte meldingen.

De regels eromheen:

| Regel | Letterlijk | Bron | Status |
| --- | --- | --- | --- |
| Per soort fout meten | "false negatives en false positives per fouttype" | BP§QC | VASTGESTELD |
| Ook goede voorbeelden meten | "Vergelijk ook correcte voorbeelden en toegestane variatie, meet precision/recall, false positives/negatives en regressies." | VF§L6 | VASTGESTELD |
| De AI oordeelt vóór de labels zichtbaar zijn | "beoordeel AI vóór het tonen van menselijke labels" | BP§QC | VASTGESTELD |
| Er is nog niets gemeten | "Geen universele drempel vastgesteld, geen gemeten detectiescores." | BP§QC | Feit op 13 december 2026 |
| Een nieuwe versie pas na hertest | "Alleen na hertest en expliciete vrijgave nieuwe versie van prompt/referenties/QA/configuratie." | BP§QC | VASTGESTELD |
| Geen echte kindgegevens | "Geen echte kinderdata voor tests zonder passende grondslag." | BP§QC | VASTGESTELD |
| Wat verder te meten valt | "Maak 5 uiteenlopende fictieve gezinsprofielen en meet first-pass yield, kosten P50/P90, uitval, correctieaantallen, menselijke minuten." | BP§H7 | HYPOTHESE (historisch) |
| Wat per proef wordt vastgelegd | "log input/output tokens, kosten, retries, doorlooptijd, reviewfouten en oordeel" | BP§H7 | HYPOTHESE (historisch) |
| Alle pogingen tellen mee, niet alleen de mooiste | "Beoordeel zo mogelijk blind; niet alleen mooiste resultaat selecteren; registreer alle pogingen, kritieke fouten, correctietijd, werkelijke kosten en spreiding." | VF§H4.2 testopzet | HYPOTHESE (historisch) |
| Een kleine proef geeft geen slagingspercentage | "Geen betrouwbaar slagingspercentage uit zo'n kleine pilot." | VF§H4.2 testopzet | HYPOTHESE (historisch) |
| Regels alleen toevoegen op grond van echte fouten | "Beperk regels, voeg alleen toe op concrete fouten/tegenvoorbeelden." | VF§H4.2 testopzet | HYPOTHESE (historisch) |
| Modellen vergelijken onder gelijke omstandigheden | "Identieke beoogde aspectratio en vergelijkbare uiteindelijke uitvoerresolutie, geen selectieve promptverbetering per model in eerste vergelijking; modelinstellingen loggen." | VF§H4.2 testopzet | HYPOTHESE (historisch) |
| De verbetercyclus in één zin | "Klantfeedback verbetert het systeem niet vanzelf. Log fouten en feedback, onderscheid smaak van daadwerkelijke fouten, formuleer een verbeterhypothese, wijzig instructies/regels gecontroleerd, herhaal vaste fictieve tests en laat pas daarna een nieuwe versie toe." | HUB (historisch blok) | HYPOTHESE (historisch); komt overeen met de regels uit BP§QC hierboven |

### 8.10 De regressieset

Letterlijk (BP§QC, VASTGESTELD): "Maak vaste regressieset plus nieuwe niet eerder gebruikte gevallen; voeg
bewust fouten en goede tegenvoorbeelden toe". De Master noemt het "fixed regression cases + fresh contrast
cases" (M§H).

| Onderdeel | Wat erin hoort | Bron |
| --- | --- | --- |
| Vaste gevallen | Steeds dezelfde voorbeelden, zodat een wijziging aan prompt, referenties of controle te vergelijken is met de vorige versie | BP§QC, M§H |
| Nieuwe gevallen | Voorbeelden die nog niet eerder zijn gebruikt, zodat de controle niet alleen de bekende gevallen kent | BP§QC, M§H |
| Bewust foute gevallen | Voorbeelden met een ingebouwde fout. Historisch: "Injecteer testfouten (verkeerde kleding/naam, extra personage) en meet reviewer detection/false positives." | BP§QC; BP§H7 (HYPOTHESE) |
| Goede tegenvoorbeelden | Goede beelden, ook met toegestane variatie, die niet afgekeurd mogen worden | BP§QC, VF§L6 |
| Contrastgevallen | "Test minimaal één andere locatie met zelfde merkstijl, en contrastgevallen met langere tekst, andere lichtsituatie en andere gezinsvorm." | VF§L7, punt 4 (VOORLOPIG) |
| Gevallen voor de kaft | Deel 7.7 | VF§4.5F (HYPOTHESE) |

De echte fouten die Notion beschrijft, staan in deel 9.6. Ze zijn het eerste materiaal voor de vaste gevallen.
Hoe groot de set moet zijn en welke uitkomst goed genoeg is: niet in Notion.

### 8.11 De pilot: de eerste 10 tot 20 bestellingen

| Onderdeel | Wat Notion zegt | Bron | Status |
| --- | --- | --- | --- |
| Het principe | "Menselijke controle eerste boeken en betaalde pilot." | VF§L6 | VASTGESTELD |
| Het aantal | "eerste 10–20 betaalde orders handmatig volledig controleren" | EF§V1 | VASTGESTELD als doel van de eigenaar |
| Wat het aantal is | "aantal 10–20 is gebruikersdoel, geen statistisch bewijs of garantie" | PL§pilot | — |
| Stand | "Physical sample, actual print specs, privacy/provider agreements and controlled first 10–20 orders with human QA remain open." | M§H | Nog niet gedaan |
| Het protocol | "Dit is een voorgesteld pilotprotocol, nog niet geïmplementeerd" | PL§pilot | HYPOTHESE |
| Niet vanzelf naar de drukker | "Human approval in pilot, geen automatische print bij fail/budgetoverschrijding." | BP§H5 | HYPOTHESE (historisch) |

Het voorgestelde protocol, letterlijk (PL§pilot):

| Stap | Letterlijk |
| --- | --- |
| Vooraf | "eerst complete fictieve testboeken en eigen proefdruk" |
| De lat | "vóór livegang een minimale kwaliteitslat met feitelijke juistheid, verhaalcoherentie, voorleestaal, beeldcontinuïteit, ouderwensen en technische drukkwaliteit" |
| De controle | "Eerste 10–20 echte orders beperkt en handmatig volledig controleren vóór verzending/print, klantpreview en correctieroute, hergeneratie of menselijke revisie wanneer nodig, geen verzending onder de kwaliteitslat, transparante levering." |
| Leren | "Klantfeedback vrijwillig verzamelen, fouten loggen en versiebeheer + regressietests uitvoeren vóór wijzigingen breed vrijgeven." |
| Grenzen | "Geen ongecontroleerde automatische promptupdates, geen training op kinderdata zonder passende grondslag." |
| Meten | "Werkelijke handmatige kosten en doorlooptijd later meten." |

Voor de engine betekent dit (AFGELEID): in de pilot gaat geen boek naar de drukker of de klant zonder dat een
mens elke spread en het hele boek heeft bekeken en vrijgegeven, wat de automatische controle ook zegt. De
automatische controle draait wel mee, zodat haar uitkomst met het menselijke oordeel te vergelijken is (8.9).

---

## Deel 9 — Beoordelen op drie niveaus

### 9.1 De drie niveaus

De eis staat in deel 2.2 (BP§QC, VASTGESTELD). De kolom 'Poorten' is AFGELEID.

| Niveau | Wat wordt vergeleken | Poorten | Wie |
| --- | --- | --- | --- |
| 1. Eén beeld | "individuele scène versus brief": het beeld tegen zijn eigen scene brief en referenties | VS01, VS02, VS04, VS05, VS07, VS08, QA-NEW03 | Code, model en mens |
| 2. Beelden onderling | "vergelijkende continuïteitsanalyse van relevante beelden en vaste referenties, met onderscheid bedoelde veranderingen versus fouten" | VS03, VS10, QA-NEW04 | Vooral model en mens; code als hulp |
| 3. Het hele boek | "integrale boekreview over tijdlijn, verhaal, alle spreads en terugkerende entiteiten", met de kaft erbij | VS09 en QA-NEW05; per gezette spread ook VS06, QA-NEW01 en QA-NEW02 | Code, model en mens; de mens geeft vrij |

QA-NEW06 hoort bij geen van de drie niveaus: die poort werkt vóór de generatie, in de promptcompiler (deel 5.4).

De aanleiding voor niveau 2 en 3: de eigenaar wil dat het systeem "niet alleen losse mooie beelden beoordeelt,
maar een integrale, cross-image vergelijking maakt van alle illustraties, het verhaal en de referenties,
inclusief subtiele ruimtelijke afwijkingen zoals de tafel en stoel t.o.v. radiator en uitstekende muur."
(BP§QC).

### 9.2 Niveau 1: één beeld tegen de scene brief

Waar de beoordelaar op let, volgens Notion:

| Onderwerp | Waar op gelet wordt | Bron | Poort |
| --- | --- | --- | --- |
| Identiteit en leeftijd | Gezicht, haar, bril, leeftijd en rol kloppen met de referenties. "Leeftijdspassende verhoudingen, geen overdreven ogen of generieke identieke gezichten" en "Niet elk kind dezelfde ogen, neus of kapsel." | VF§L2, VF§L3 | VS02 |
| Anatomie | "leeftijdspassende anatomie, natuurlijke gebaren en gezichtsuitdrukkingen". Historisch ook: handen en ledematen, proporties | VF§L3; BP§H6 (HYPOTHESE) | VS02 |
| Schildertechniek | "zichtbare organische gelaagde penseelstreken, matte pigmentuitstraling, subtiele papiertextuur, zachte maar doelbewuste randen". Niet: "plastic 3D, harde cartooncontouren, fotorealistische collage, gladde digitale gradients als vervanging voor schilderwerk, overdreven ogen of decoratieve ruis" | VF§L3 | VS01 |
| Overeenkomst met de referenties | Stijl volgt de stijlmaster, opmaak de layoutmaster, identiteit de projectreferenties. Niets van een ander gezin of verhaal | Deel 4 | VS01, VS02, VS03 |
| Verhaalinhoud | Het beeld toont het moment uit de tekst, met de juiste personen, de juiste babyfase en de juiste voorwerpen. "Beeld ondersteunt eigen verhaal; geen gedeelde personages/props tussen gezinnen" | VF§L2, VF§L6 | VS04 |
| Compositie | Tekst links en handeling rechts als standaard; niets kritieks in de vouw of bij de rand; "Detaillering afhankelijk van verhaalfunctie en camerastandpunt" | VF§L4, VF§L2 | VS05, VS06 |
| Licht en kleur | "Consistente lichtlogica binnen scène; dag/avond mag bewust variëren, geen vast universeel lichtschema". "Palet per boek uit Story Bible: gedempte natuurlijke kleuren, warme ivoor-/papierbasis, gecontroleerde verzadiging." | VF§L2, VF§L3 | VS07 |
| Tekstzone | Licht, rustig, leeg, met een geschilderde overgang; het ornament ondergeschikt | Deel 6.2 en 3.5 | VS05, QA-NEW03 |
| Technische kwaliteit | Verhouding, aantal pixels, herkomst van het bestand | Deel 10 | VS08 |
| Veilig gedrag | Historisch stond 'veilig gedrag' in de lijst per beeld; zie de regels over de baby in deel 3.7 | BP§H6 (HYPOTHESE) | VS04 |

De oudste lijst per beeld staat in de Blueprint (BP§H6, HYPOTHESE): "QA per beeld op personen/identiteit,
haar/ogen, huidskleur, leeftijd, kleding, proporties, gezinsrollen, baby/groei, handen/ledematen, props,
locatie, kleur/stijl, tekstmatch, uitsnede, veilig gedrag." Het Visual Framework noemde in de eerste testopzet
(VF§H4.2 testopzet, HYPOTHESE): "identiteit (haar, bril, leeftijd, rollen, huid/ogen indien bekend),
consistente stijl, geloofwaardige anatomie/expressie, scène en verhaalcorrectheid, visuele vertelkwaliteit,
compositie/tekstvlak, technische afdrukbaarheid. Afkeur op wezenlijke fouten; kleine afwijking niet automatisch
fataal."

Wat realisme hier betekent (VF§H4.2 testopzet, HYPOTHESE): "Realisme = geloofwaardige leeftijdsproporties, anatomie,
expressie, perspectief, licht en baby-interactie, niet fotorealisme."

### 9.3 Niveau 2: beelden onderling vergelijken

Notion gebruikt drie woorden voor wat er tussen beelden mis kan gaan. Ze staan in de voorbeelden van VS01 t/m
VS03.

| Soort verschuiving | Woord in Notion | Voorbeeld uit Notion | Poort |
| --- | --- | --- | --- |
| De stijl verschuift | "style drift" | "Plots cartoonachtig of glad 3D" | VS01, VS09 |
| Een personage verschuift | "character drift" | "Verkeerde bril, andere moeder, volwassen peuter" | VS02, VS09 |
| De ruimte of een voorwerp verschuift | "spatial/object drift" | "Verplaatste ramen/radiator, andere auto, onverklaarde ontbrekende stoel" | VS03, VS09 |

Regels voor het vergelijken:

| Regel | Letterlijk | Bron | Status |
| --- | --- | --- | --- |
| Niet alleen met het vorige beeld vergelijken | "Noteer locked_elements en intended_changes; vergelijk vorige én overige relevante spreads." | M§D | VASTGESTELD |
| Ook met de vaste referenties | "vergelijkende continuïteitsanalyse van relevante beelden en vaste referenties" | BP§QC | VASTGESTELD |
| Dezelfde plek: dezelfde ruimte | "bij dezelfde locatie ruimtelijke geometrie en objectcontinuïteit behouden" | VF§L3 | VASTGESTELD |
| Een andere camerastand mag | "Camerawissels zijn toegestaan wanneer gepland en verhaalmatig functioneel." | VF§L3 | VASTGESTELD |
| Herkenbaar is niet hetzelfde als gelijk | "onderscheid architectuur/herkenbaarheid en exacte plaatsing meubilair" | VF§H4.4a | HYPOTHESE (les uit een test) |
| Bij een botsing gaat de ruimte voor | "Bij conflict behoud geometrie boven positie personages/tekstzone." | VF§H4.4a | HYPOTHESE (instructie bij één test) |
| Op elkaar leggen alleen bij dezelfde camerastand | "Voor vaste camera overlay/beeldregistratie waar nuttig; andere hoek vereist visuele beoordeling, geen pixelgelijkheid." | BP§QC | VASTGESTELD |
| Na een plaatselijke correctie ook de rest bekijken | "Lokale edit waar mogelijk; controleer ook onveranderde delen." | BP§H6 | HYPOTHESE (historisch); sluit aan op VS10 |
| Een vaste camera waar de continuïteit het vraagt | "kandidaatprincipe vaste camera/locatie voor scènes waar continuïteit dit vereist, niet alle scènes verplicht dezelfde hoek" | VF§H4.4a | HYPOTHESE (kandidaatprincipe) |
| Een voorwerp exact herhalen is nog niet opgelost | "Exacte objectreproductie blijft open; bij herhaling apart testen met crop/masker/compositing." | VF§H4.4b | HYPOTHESE (open punt; deel 11, punt 23) |
| Bijna dezelfde compositie is een signaal | "Check op near-duplicate pose/compositie als aparte QA-signaal, niet automatisch afkeur van bewuste herhaling." | M§D | VASTGESTELD |
| Dezelfde wereld, een ander beeld | "dezelfde wereld betekent niet bijna dezelfde afbeelding." | M§D | VASTGESTELD |

Bijna dezelfde compositie (QA-NEW04). Twee dingen moeten tegelijk waar zijn: de wereld blijft gelijk (VS03) en
het moment is nieuw (QA-NEW04). Een beeld dat bijna gelijk is aan het vorige, is niet vanzelf fout: herhaling
kan bedoeld zijn, bijvoorbeeld bij "stille of minimalistische momenten" (M§D). Daarom is het een signaal en geen
afkeur. Een grens voor 'bijna gelijk': niet in Notion.

Hulpmiddelen om te vergelijken. Notion noemt voor het Lab (VF§H4.4b, HYPOTHESE (historisch)):
"referentiebeheer, versiebeheer prompts/scènes, handmatige resultaatimport, side-by-side/overlay, menselijke QA
en foutlog; daarna één modeladapter met echte API-toegang, resolutie/kosten/retries meten, gerichte revisies."
Beelden naast elkaar leggen en beelden op elkaar leggen zijn dus de twee hulpmiddelen voor de mens. Op elkaar
leggen werkt alleen bij dezelfde camerastand (zie de tabel).

### 9.4 Niveau 3: het hele boek

| Onderwerp | Wat Notion zegt | Bron | Status |
| --- | --- | --- | --- |
| Wat wordt bekeken | "integrale boekreview over tijdlijn, verhaal, alle spreads en terugkerende entiteiten" | BP§QC | VASTGESTELD |
| De kaft hoort erbij | VS09: "Integrale consistentie over alle spreads én cover" | VF§L6 | VASTGESTELD |
| Veel beelden: in groepen | "Bij veel beelden mag review in overlappende groepen + integrale synthese, niet aannemen dat één groot AI-contextvenster alles betrouwbaar ziet." | BP§QC | VASTGESTELD |
| Alles naast elkaar | "Contact sheet voor volledige reeks." | BP§H6 | HYPOTHESE (historisch) |
| Binnen één boek dezelfde techniek | "Binnen één boek moet de techniek veel nauwer overeenkomen dan tussen deze twee voorbeelden; dit vereist nieuwe tests." | VF§L2 | VASTGESTELD als eis; onbewezen |
| Geen twee stijlen in één boek | "voorkom twee conflicterende stijlen binnen één boek" | VF§AS | HYPOTHESE (vervangen blok); komt overeen met de regel hierboven |
| Beoordelen op echte grootte | "Vergelijk pas op originele resolutie en proefdruk." | VF§L7, punt 4 | VOORLOPIG |
| Geen beloftes vooraf | "Geen claims van perfecte consistentie vóór deze test." | VF§L7, punt 4 | VOORLOPIG |
| De tekst in het hele boek | QA-NEW01 en QA-NEW02 over alle spreads; VS06 per gezette spread | M§H | VASTGESTELD |
| Daarna de mens | "human review before release" | M§H | VASTGESTELD |

Hoe groot een groep is en hoeveel de groepen overlappen: niet in Notion. Zie deel 11, punt 16.

### 9.5 Bedoelde wijziging, smaak of fout

Elke afwijking die een beoordelaar ziet, is één van drie dingen (VF§L6, BP§QC):

| Soort | Betekenis | Wat ermee gebeurt |
| --- | --- | --- |
| Bedoelde wijziging | Staat in `intended_changes` van de scene brief, of volgt uit de tekst | Geen fout. Wordt apart bijgehouden: "Track intended changes separately from errors" (M§H) |
| Smaak | Een voorkeur, geen regel die geschonden is | Geen fout; de beoordelaar mag het noteren |
| Fout | Strijdig met de scene brief, de referenties, de tekst of een poort | Een bevinding met `rule_id` (8.8) |

Een voorbeeld van een bedoelde wijziging uit de Master (M§G, scènenotitie bij Sophie, spread 5): "intended chair
shift per manuscript, table/room unchanged". De stoel verschuift dus, omdat de tekst dat zegt; de tafel en de
kamer niet. Zonder die notitie zou de verschoven stoel een fout bij VS03 zijn. Noah, spread 2, is het
tegenovergestelde geval dat Notion wil testen: "actie wijzigt en vierde kleine auto verschijnt zoals manuscript.
Controleer expliciet toegestane verandering versus regressie." (VF§L7, punt 2).

Twee bronnen van verwarring die Notion zelf vond:

- Een onduidelijke opdracht. "'Preserve setting' was ambigu: kamer als soort omgeving versus exact ruimtelijk
  ontwerp." (VF§H stijlproef). De scene brief moet dus zeggen wat precies vastligt.
- Te veel tegelijk vragen. "Twee referenties en lange instructies zijn een mogelijke oorzaak, niet bewezen"
  (VF§H4.4b). Eerder al (VF§H4.4a): "Hypothese: eerdere instructie tegelijk meubels bewaren, personages rechts
  verplaatsen, vrije tekstzone links maken en camerawijziging toestaan, heeft hercompositie uitgelokt. Niet
  bewezen." De eigenaar vroeg daarna om eenvoud: "Het moet gewoon een nieuwe scene in die bestaande ruimte
  maken." (VF§H4.4b).

Voor die ene test gold toen: "Geen verplichte nieuwe tekstzone of vaste rechtercompositie; tekst later opmaken."
(VF§H4.4b, HYPOTHESE). Dat is geen regel meer. De standaard van 16 december vraagt de rustige zone links wel,
geschilderd in het beeld (deel 6.2). De spanning blijft bestaan: de ruimte gelijk houden en tegelijk plaats
maken voor tekst. Notion heeft daar geen bewezen oplossing voor; het is een van de eerstvolgende tests (9.7,
test 3).

### 9.6 Echte fouten uit Notion: eerste materiaal voor de regressieset

Deze gevallen staan in Notion beschreven. De beelden zelf zijn er niet (deel 4.4). De kolom 'Poort' is
AFGELEID.

| Nr | Geval | Wat er misging | Poort | Bron |
| --- | --- | --- | --- | --- |
| 1 | Keuken met moeder en baby (`IMG_8957.jpeg`) | Tafel en stoelen stonden anders dan in het eerste keukenbeeld: "linkerstoel stond voor radiator en staat nu voorbij radiatorkraan; één versus drie zichtbare stoelen; tafelranden verschoven ten opzichte van uitstekende muur". De AI had dit eerst gemist: "Eerder oordeel over omgevingsconsistentie te positief" | VS03; een gemiste fout van de AI | VF§H4.4a |
| 2 | Dezelfde twee keukenbeelden | De tekening van de tijger was veranderd: "gewijzigde staartcurve, strepen, snuit en poten" | VS03 | VF§H4.4 |
| 3 | Hetzelfde beeld | De voeding was niet te herkennen: het voorwerp "oogt eerder als speen dan herkenbare voeding". Notion noemt het een "tekortkoming in resultaat én ambiguïteit van briefing" | VS04 | VF§H4.4 |
| 4 | Hertest V2 (`image(3).webp`) | De correctie herstelde de meubels niet: "tafel en stoelen blijven grotendeels de afwijkende configuratie uit de moederillustratie volgen". Afgekeurd door de eigenaar | VS03, VS10 | VF§H4.4b |
| 5 | Slaapkamer (`IMG_8954.jpeg`) | "een tijgertekening hangt al aan de muur in de openingsscène, terwijl de volgende ochtend een tijger getekend wordt" | VS04, VS07 (tijdlijn) | VF§H4.3 slaapkamer |
| 6 | Hetzelfde beeld | "Kleine letterachtige tekens op boekomslagen" | Geen eigen poort (deel 11, punt 14) | VF§H4.3 slaapkamer |
| 7 | Nieuwe slaapkamerproef (`IMG_8990.webp`) | Een prompt met open invulvelden. Het beeld bevat 116 woorden die niet uit het manuscript komen en toont een andere scène: "Niet als goedgekeurde spread gebruiken." Wat er precies naar het model is gestuurd, is niet vastgesteld | QA-NEW06, QA-NEW01, QA-NEW02, VS04 | M§C |
| 8 | Hetzelfde beeld | "stijl iets sterker omlijnd, ornament te prominent" | VS01, QA-NEW03 | M§E |
| 9 | Noah, spread 1 | Twee boekjes met onzintekst op de boekenplank; de moeder "visueel nabij de middenvouw" | Geen eigen poort (letters); VS06 (vouw) | WS§5d, VF§L4 |
| 10 | Noah, de schermafdruk | Een schermafdruk van 706 × 1536 pixels is geen drukbestand | VS08 | M§E |
| 11 | Sophie, de eerste beelden | "Hoogste uitvoerresolutie gevraagd, maar bestand niet groter dan eerder. Oorzaak onbekend" | VS08 | VF§H4.3 slaapkamer |
| 12 | Twee eerdere Noah-boeken | "Eerder afgekeurde inhoudelijke kopie van Sophie; geen canon" | VS04 (niets overnemen tussen verhalen) | M§E |
| 13 | De eerste stijlproeven | Afgekeurd door de eigenaar als te kunstmatig: "Nee dit ziet er gewoon echt als AI uit." | VS01 | VF§H stijlproef |
| 14 | Eerste en tweede keukenbeeld | "Keukenindeling, fornuis, kasten, raam en tafelconfiguratie veranderd; camerastandpunt kan een deel verklaren." | VS03 | VF§H stijlproef |

Geval 1 is het belangrijkste: het is de reden dat de eigenaar een vergelijkende controle en een gemeten
detectiekwaliteit eist (BP§QC).

### 9.7 De eerstvolgende tests volgens Notion

Uit VF§L7 (VOORLOPIG). Geen van deze tests is volgens Notion uitgevoerd.

| Nr | Test | Wat ermee wordt getoetst |
| --- | --- | --- |
| 1 | De oorspronkelijke export van Noah spread 1 ophalen, de tekst letterlijk vergelijken met het manuscript, en personages, woonkamer en drie auto's bevestigen als projectcanon | Het masterbestand VIS-L01 (deel 4.3), QA-NEW01 |
| 2 | Noah spread 2 maken op basis van spread 1 en vaste profielen | Bedoelde wijziging tegenover regressie (VS03, VS10, QA-NEW04) |
| 3 | Een scène van Sophie maken in haar eigen stijl en keuken, met de opmaak van Noah | Stijl en opmaak uit twee masters samen (VS01, VS05) |
| 4 | Een andere locatie in dezelfde merkstijl, en contrastgevallen met langere tekst, ander licht en een andere gezinsvorm | De regressieset (8.10) |
| 5 | De profielen bouwen als hergebruik van de bestaande kern | "Geen herbouw van gehele systeem." |

De Master noemt als eerstvolgende stap voor de voorbeeldboeken (M§I, punt 2): "generate a single complete
copyable prompt for Sophie spread 1 from exact approved text, actual bedroom/character references and Noah
layout; use child-specific subtle sketches, no invented text." Daarna: "Finish Noah 6 and Sophie 8 spreads; use
approved visuals in viewer and mockups." De projecthub zegt hetzelfde (HUB§16-12): "Actief: Sophie opnieuw
illustreren vanaf spread 1 met bestaande goedgekeurde tekst en Noah-layout; Noah vervolgen vanaf spread 2;
voorbeeldboek Noah in Shopify."

Het Editorial Framework gaf bij de overdracht naar de beeldfase dezelfde richting (EF§V1): "Test dezelfde
personages in verschillende scènes, poses, emoties, camerastandpunten, licht en kleding; controleer uiterlijk,
gezinsrollen, attributen, sfeer, beeld-tekstrelatie en ruimte voor tekst."

---

## Deel 10 — Technische feiten uit de documenten

### 10.1 Hoe dit deel te lezen

Elke regel in dit deel is **vermeld in Notion, gelezen op 18-12-2026**. Het is geen feit dat voor dit document
is nagemeten. Er is geen bestand geopend (de bestanden zijn er niet), geen model aangeroepen en geen drukker
geraadpleegd. Waar Notion zelf een meting meldt, bijvoorbeeld "Lokaal met Pillow vastgesteld"
(VF§H4.3 slaapkamer), is dat een meting volgens Notion.

Wat van een leverancier afhangt (het beeldmodel, de drukker) moet tegen de officiële documentatie van die
leverancier worden gecontroleerd. Dat hoort in de specificatie over externe diensten
(`docs/specs/04-externe-diensten.md`, volgens het implementatielogboek), niet hier.

Rekenwerk van deze specificatie staat apart en heet AFGELEID.

Over de stand van de code zegt Notion: "Local single-user context, no confirmed external AI
generation/orchestrator/webshop/printing integration." Notion noemt die stand zelf "not independently
repo-verified" (beide M§H).

De oudere blokken zeggen over het geheel: "Nog geen API-productietest, geen gemeten beeldconsistentie, geen
goedgekeurde commerciële architectuur." (BP (Status), 13 december 2026) en "Geen gevalideerde QA, definitieve
beeldmodelkeuze of proefdruk." (HUB (historisch blok)). Notion bewaart bovendien niet alles: "Notion bevat
kernbesluiten, analyses en werkversies, niet alle oorspronkelijke chats, exacte beeldprompts, raw
beelden/video's of externe modelinstellingen." (HUB (historisch blok)).

### 10.2 Resolutie en ppi

| Onderwerp | Vermeld in Notion, gelezen 18-12-2026 (letterlijk) | Bron | Kanttekening van Notion zelf |
| --- | --- | --- | --- |
| Werkdoel | "300 ppi werkdoel vóór afloop ≈ 4961 × 2480 px" | VF§L4 | Werkdoel, geen eis van de drukker |
| Werkdoel, Master | "werkdoel 300 ppi = 4961×2480 vóór afloop" | M§E | "Geen verliesloze/drukklare garantie." |
| Per pagina en per spread | "300 ppi geeft circa 2480×2480 px per afgewerkte pagina en 4961×2480 px voor dubbele pagina vóór afloop" | VF§H4.3 opmaak | Historisch voorstel |
| Met afloop | "Bij 3 mm afloop aan buitenranden is een doorlopend spreadcanvas 426×216 mm circa 5031×2551 px, puur rekenvoorbeeld; drukker kan andere pagina-/bindspecificaties vereisen." | VF§H4.3 opmaak | "puur rekenvoorbeeld" |
| De beelden van Sophie | "2816×1408 px, 2:1, metadata 72 dpi. Effectieve resolutie bij 420×210 mm ca. 170 ppi (metadata is niet werkelijke drukresolutie)." | VF§H stijlproef | Gaat over `IMG_8951` en `IMG_8953`. Dezelfde maat meldt Notion voor `IMG_8954` (VF§H4.3 slaapkamer) en `IMG_8957` (VF§H4.4) |
| Niet vanzelf drukgeschikt | "Sophie-bron 2816 × 1408 komt overeen met ca. 170 ppi op die maat; niet automatisch drukgeschikt verklaren." | VF§L4 | — |
| Het tekort | "300 ppi vraagt circa 4961×2480 px vóór afloop, factor 1,76 lineair; meer pixels door opschalen is niet automatisch meer echte detailkwaliteit." | VF§H stijlproef | — |
| De proef `IMG_8990.webp` | "1536×768 op 42×21 cm is ca. 93 ppi" | M§E | — |
| De schermafdruk van Noah | "706×1536 inclusief telefooninterface; illustratiegebied circa 706×353, geen drukasset" | M§E | — |
| Noah spread 1, grotere versie | Aangeleverd in een chat op 16 december, "2816 x 1408" | WS§5d | Staat volgens Notion niet in de webshop; bestandsnaam onbekend |
| Keukenbeelden in kleinere maat | `image(1).webp` en `image(2).webp`: "2048×1024 px"; `image(3).webp`: "1408×704 px, 2:1. Dit bewijst niet de oorspronkelijke modelresolutie." | VF§H4.4a, VF§H4.4b | — |
| Hoogste resolutie gevraagd, niet gekregen | "Hoogste uitvoerresolutie gevraagd, maar bestand niet groter dan eerder. Oorzaak onbekend (interface/export/instellingen/compressie)" | VF§H4.3 slaapkamer | Oorzaak onbekend |
| Een etiket is geen maat | "4K/8K marketinglabel niet automatisch voldoende voor elke beeldverhouding, werkelijk pixelbestand en effectieve ppi controleren." | VF§H4.3 opmaak | — |
| Idem, Master | "4K instelling indien beschikbaar; daadwerkelijke pixelresolutie/leveranciersspecificaties controleren." | M§E | — |
| Idem, Blueprint | "4K-label is geen garantie op voldoende pixels voor dubbelspread; echte outputafmetingen en printproef checken; alternatieven losse pagina's, kaders, hogere resolutie." | BP§H6 | Historisch |
| Opschalen | "Upscaling alleen herbeoordeeld; geen echte detailwinst veronderstellen." | VF§4.5D (CV-10) | — |
| De kaft | "21 × 21 cm bij 300 ppi = circa 2480 × 2480 px vóór afloop als werkdoel; exacte leverancierseisen eerst verifiëren." | VF§4.5D (CV-10) | — |
| Kleine weergave van de kaft | "(voorlopig 160 en 320 px breed)" | VF§4.5D (CV-08) | Voorlopig |
| Beelden voor de webshop | "(2:1, liefst 2400 x 1200 of groter)" | WS§8 | Geldt voor de website, niet voor druk |
| Tekst bij de beelden in de webshop | "Bij elke spread hoort een beschrijving met de tekst van de pagina's, voor schermlezers." | WS§5d | Geldt voor het voorbeeldboek op de website, niet voor druk |
| Richtlijn van een andere drukker | "300 ppi op eindformaat als richtlijn, leveranciersspecificaties leidend" | BP§H1 | Een bron over een andere leverancier dan het gekozen drukproduct |

Nagerekend (AFGELEID). Pixels zijn millimeters gedeeld door 25,4 maal de ppi.

| Maat | Bij 300 ppi (exact) | Notion schrijft | Naar boven afgerond | Bij 150 ppi, naar boven afgerond |
| --- | --- | --- | --- | --- |
| 210 mm | 2480,3 | 2480 | 2481 | 1241 |
| 420 mm | 4960,6 | 4961 | 4961 | 2481 |
| 216 mm | 2551,2 | 2551 | 2552 | 1276 |
| 426 mm | 5031,5 | 5031 | 5032 | 2516 |

Notion rondt af naar het dichtstbijzijnde getal. De repository rondt naar boven af (`printspec.pixels_for`),
zodat een vlak nooit een pixel te weinig krijgt. Het verschil is hooguit één pixel.

Wat de genoemde bestanden opleveren op een spread van 420 × 210 mm (AFGELEID):

| Bestand in pixels | ppi op 420 × 210 mm | Notion schrijft |
| --- | --- | --- |
| 2816 × 1408 | 170,3 | "ca. 170 ppi" (VF§L4) |
| 2048 × 1024 | 123,9 | — |
| 1536 × 768 | 92,9 | "ca. 93 ppi" (M§E) |
| 1408 × 704 | 85,2 | — |
| 706 × 353 | 42,7 | — |

Een beeld van 2:1 past niet precies in een spread met afloop (AFGELEID). Een spread van 426 × 216 mm heeft de
verhouding 1,972 op 1. Een beeld van precies 2:1 dat het vlak moet vullen, wordt op de hoogte gepast (216 mm)
en is dan 432 mm breed: links en rechts valt 3 mm buiten het vlak (0,69% van de breedte per kant). Voor 300 ppi
is dan een beeld van minstens 5104 × 2552 pixels nodig; voor 150 ppi minstens 2552 × 1276. Een beeld van 2816 ×
1408 pixels haalt zo 165,6 ppi. Daarna wordt de afloop zelf nog afgesneden: in het afgewerkte boek is van zo'n
beeld het middelste stuk van 420 × 210 mm te zien, dat is 97,2% van de breedte en van de hoogte. Aan elke rand
verdwijnt dus 1,4% van het beeld. De vouw blijft in het midden; de zones uit deel 6.2 schuiven aan de
buitenkant iets op (de lijn op 38% van het beeld ligt in het boek op 37,7%). Zie deel 11, punt 4. Levert het
model geen 2:1, dan geldt de rekensom van 10.8.

### 10.3 Kleur

| Onderwerp | Vermeld in Notion, gelezen 18-12-2026 | Bron |
| --- | --- | --- |
| Kleurmodus van de stijlmaster | "2816 × 1408 px, RGB" | VF§L1 |
| Kleurprofiel van de layoutmaster | Niet te beoordelen: bij een schermafdruk kunnen "fijne textuur, lettertype-identiteit, werkelijke resolutie, kleurprofiel en drukgeschiktheid" niet definitief beoordeeld worden | VF§L1 |
| Tekstkleur | Kandidaat `#503C2C` (deel 6.3) | M§D, VF§L4 |
| Palet van het merk | "gedempte natuurlijke kleuren, warme ivoor-/papierbasis, gecontroleerde verzadiging" | VF§L3 |
| Palet van Sophie | "Gedempt blauw, crème, hout, olijf en warm bruin" | VF§L2 |
| Palet van Noah | "Salie, oker, oudroze, navy, licht eiken en crème" | VF§L2 |
| Geen vast palet voor elk boek | "Zelfde natuurlijke, gedempte kleurfamilie; verschillende projectpaletten toegestaan en gewenst" | VF§L2 |
| Scherm tegenover druk | "Proefdruk naast scherm vergelijken en fouten loggen." | VF§4.5F |
| Palet van de website (geen besluit over het boek) | Zes kleuren, elk met het gebruik in de hero: Paper White `#F8F5EF` ("Papier, tekst op de knop"), Warm Linen `#EDE4D6` ("Warme schaduw in wolken"), Forest Ink `#33483E` ("Tekst, knop, boekkaft"), Soft Sage `#A8B4A0` ("Heuvels"), Clay Rose `#C88E78` ("Ballon, initiaal in het boek") en Storybook Gold `#D8B477` ("Sterren, titel op de kaft") | WS§3 |

Niet in Notion: een kleurcode voor de ivoren zone, de kleurruimte van het drukbestand (RGB of CMYK), een
kleurprofiel en hoe kleur van scherm naar druk wordt omgezet. De repository rekent met sRGB (10.7).

Het palet van de website (de laatste rij) geldt voor de website en voor de tijdelijke mock-up van een boek in
de hero. Het is geen besluit over de kleuren in het boek of op de kaft (zie ook deel 6.3 en 7.10). 'Paper
White' is wel de enige kleurcode in Notion voor een papierkleur; dat de ivoren zone die code krijgt, staat
nergens. Zie deel 11, punt 5 en 17.

### 10.4 Het beeldmodel

**De keuze.** Status VOORLOPIG: een eerste keuze voor tests, geen gevalideerde productiekeuze.

| Vermeld in Notion, gelezen 18-12-2026 (letterlijk) | Bron |
| --- | --- |
| "Nano Banana Pro via Gemini is eerste keuze voor handmatige tests; exacte model-ID/API, instellingen, kosten en reproduceerbaarheid nog vaststellen." | M§D |
| "Nano Banana Pro (door [de eigenaar] aangeduid als Nano Banana Pro 3) is de gekozen eerste beeldgenerator voor de volgende praktische tests; exacte model-ID, API-instellingen en reproduceerbaarheid nog vaststellen. Dit is een goedgekeurde creatieve richting, niet bewijs van technisch gevalideerde productiekwaliteit." | VF§L |
| "In productie is Nano Banana Pro eerste keuze voor beeldgeneratie; exacte API/model nog verifiëren. Niet alle parameters zijn bij elk model beschikbaar." | VF§L5 |

De naam is niet eenduidig. Notion schrijft 'Nano Banana Pro', 'Nano Banana Pro 3' en in de keten kortweg
"Nano Banana-poging" (VF§L6). In de historische lijst van 13 december was 'Nano Banana 3' de eerste kandidaat
en stond 'Nano Banana Pro / Midjourney' als "Reserve" (VF§H4.1). Welk model-ID bedoeld is: niet in Notion.

De opdracht van de eigenaar (geen Notion): "Beeldmodel: Nano Banana als eerste testkandidaat, via een
verwisselbare adapter." Wisselen van model mag alleen om een technische reden: "Gebruik model-fallback
uitsluitend bij technische onbeschikbaarheid of tijdelijke API-problemen, nooit om veiligheids- of
privacybeperkingen te omzeilen." en "Registreer iedere modelwisseling, inclusief aanleiding en gebruikte
modelversie." (Opdracht). Notion zegt in dezelfde lijn: "Geen veiligheidsfilters omzeilen." (BP§H6). Dat modellen
via een adapter worden aangesloten, staat ook in Notion: "Taal- en beeldmodellen via adapters/API, later betaling
en drukker/fulfilment." (BP§ARCH).

**Bekende grenzen.** Voor het gekozen model staan er in Notion geen grenzen. Wat er wel staat, gaat over
oudere of andere modellen en is HYPOTHESE (historisch bronnenonderzoek van 13 december 2026).

| Onderwerp | Vermeld in Notion, gelezen 18-12-2026 | Over welk model | Bron |
| --- | --- | --- | --- |
| Beeldverhoudingen | Voor het gekozen model: niet in Notion. Over een ander model: "2:1 niet expliciet als standaardverhouding genoemd" | Kling Image 4.0 | VF§H4.1 |
| Afmetingen | "native 1K/2K en opschaling tot 8K, aangepaste afmetingen, lokale edits, API" | Nano Banana 3 | VF§H4.1 |
| Wat er werkelijk uit kwam | Beelden van 2816 × 1408 pixels, "na prompts voor Nano Banana". "Exacte API-modelversie, instellingen, seed en kosten niet onafhankelijk vastgesteld." | Onbekende versie | VF§H stijlproef |
| Aantal referenties | "2.1 ondersteunt maximaal 14 referentiebeelden, waaronder maximaal vier karakterreferenties. Geen garantie op consistentie." | Nano Banana 2.1 | BP§H1 |
| Verwerking in een batch | "50% standaardkosten, target 24 uur per batch, geen garantie" en "Afhankelijke batches vertragen productie." Dat telt hier, want een spread gebruikt eerdere goedgekeurde beelden als referentie (deel 4.2) | De batchdienst van de leverancier | BP§H1 |
| Een reeks tegenover losse beelden | "Hypothese: series mode levert minder drift dan losse generatie; nog toetsen." | Modellen die een reeks beelden in één keer maken | VF§H4.2 testopzet |
| Een goedkopere variant | "Lite 1K $0,0336, niet geoptimaliseerd voor meerdere karakterreferenties." | Een variant die de prijslijst 'Lite' noemt | BP§H1 |
| De kandidatenlijst van 13 december 2026 | Vier hoofdkandidaten: Nano Banana 3, Kling Image 4.0, GPT Image 2.6 Sunburst en MAI Image 2.7. Aanvullend: Seedream 5.5 en FLUX 3.1 Image Quality. "Geen bewijs voor beste kinderboekmodel, geen rangnummer als selectiecriterium." Geen van deze modellen is toen aangeroepen: "Geen API-toegang of credentials in deze chat voor alle kandidaten; geen extern model uitgevoerd." | Alle kandidaten van toen | VF§H4.1 |
| Dezelfde invoer, een ander beeld | "Exact gelijke pixels zijn niet te beloven door stochastische modellen, UI/API-instellingen of modelversies" | Alle modellen | M§F |
| Voorwaarden van de leverancier | De voorwaarden "vereisen 18+ en verbieden API-clients gericht op of waarschijnlijk toegankelijk voor minderjarigen". Daarom: "Voor commerciële oudergerichte workflow en kindercontent eerst schriftelijk duidelijkheid over toepasselijkheid" | De API van de leverancier | BP§H6 |
| Echte foto's van kinderen | "Test met fictieve data, geen echte kinderfoto's totdat voorwaarden, AVG-grondslag, DPA, opslag, bewaartermijn, verwijdering, beveiliging en toestemming/bevoegdheid zijn beoordeeld." | — | BP§H6 |
| Echte klantgegevens | "Privacy/voorwaarden: voor echte klantdata en kinderfoto's eerst providervoorwaarden, bewaarbeleid, verwerkersovereenkomst, doorgifte en juridische grondslag beoordelen; geen aanname dat commerciële API automatisch geschikt is." | Elke leverancier | VF§H4.2 testopzet |
| Als de voorwaarden niet passen | "Zo nodig geschikte alternatieve provider/architectuur kiezen." | — | BP§H6 |

Gevolg voor de engine (AFGELEID): de engine mag van geen enkel model aannemen dat het 2:1 levert, hoeveel pixels
het levert of hoeveel referenties het aanneemt. Die waarden horen als instelling bij de adapter van het model,
en elke uitvoer wordt nagemeten (VS08). Wat de specificatie over externe diensten over het model vond, staat in
10.8.

### 10.5 Kosten

Alle bedragen zijn HYPOTHESE. De Blueprint noemt ze "tarieven in USD, per 13 december 2026" (BP§H1) en het
scenario "aannames, geen meting" (BP§H2). Over het hele historische deel zegt de Blueprint dat de kosten daar
"niet bindend" zijn (BP§ARCH, onder 'Afbakening en hervatpunt').

| Onderwerp | Vermeld in Notion, gelezen 18-12-2026 (letterlijk) | Bron |
| --- | --- | --- |
| Prijs per beeld | "Nano Banana 2.1 en 3 standaard 1K $0,0336; 2K $0,0504; 4K $0,113. Batch 1K $0,0168; 2K $0,0252; 4K $0,0567." | BP§H1 |
| Prijs per beeld, andere modellen | "Oude Nano Banana 2 2K $0,101, 4K $0,151. Pro 2K $0,134, 4K $0,24." | BP§H1 |
| Voorbehoud | "Prijzen per beeldoutput, aspectratio/werkelijk verbruik controleren." Ook: "Input/denken extra." | BP§H1 |
| Prijs volgens de aankondiging | "opgegeven prijs circa $0.034 per 1K beeld, gelijk aan 2.1; niet gelijk aan kosten van 4K/8K boekspread of totale productie" | VF§H4.1 |
| Scenario voor één boek, het beelddeel | "4 referenties 1K batch $0,0672, 11 illustraties incl omslag 4K batch $0,6237, 3 correcties $0,1701" | BP§H2 |
| Scenario voor één boek, totaal | "Totaal $1,9166. Standaard API voor alle beelden in dit scenario: $2,772." | BP§H2 |
| Doel | "Doel circa €2 AI-kosten per voltooid boek, kwaliteit boven harde budgetgrens" | BP (Status) |
| Meer pogingen | "Meer retries kunnen budget overschrijden." | BP§H2 |
| Wat het scenario niet meetelt | "Geen hosting, previews niet-kopers, btw, fx, menselijke tijd, print. $2 is conservatief planningsbedrag, geen actuele valutaconversie." | BP§H2 |
| Wat gemeten moet worden | "Kosten per goedgekeurd beeld en per geleverd boek loggen. Ook afgekeurde boeken, mislukte jobs en previews in echte unit economics verwerken." | BP§H2 |
| Idem | "Werkelijke prijs per goedgekeurd beeld incl. referenties, retries, QA en verwerking meten." | VF§H4.1 |
| Kwaliteit boven prijs | "Kwaliteit per goedgekeurde spread belangrijker dan laagste nominale prijs." | VF§H4.3 opmaak |
| Kosten in het rekenvoorbeeld van de verkoopprijs | "druk €8,61, verzending/handling €5, AI €3, menselijke QA €5" | BP (prijshypothese) |

Het scenario van ongeveer twee dollar rekent met de batchprijs die de prijslijst bij 'Nano Banana 2.1 en 3'
noemt (4K in een batch: $0,0567 per beeld). De huidige eerste keuze heet in Notion 'Nano Banana Pro'. Als dat het
model 'Pro' uit de prijslijst is (dat staat niet in Notion), kosten 11 beelden en 3 correcties op 4K tegen de
genoemde prijs 14 × $0,24 = $3,36 (AFGELEID). Het doel van ongeveer twee euro is dus niet doorgerekend voor de
gekozen richting.

De opdracht van de eigenaar (geen Notion): "Budgetten: configureerbaar per project en generatiepoging. Betaalde
aanroepen standaard uitgeschakeld." en "Maximale generatiepogingen: voorlopig drie, configureerbaar."

### 10.6 Het drukproduct

| Onderwerp | Vermeld in Notion, gelezen 18-12-2026 (letterlijk) | Bron | Status |
| --- | --- | --- | --- |
| Product en prijs | "Print API publiceert 21×21 hardcover 24 pagina's €7,17 excl., +€0,18/pagina, 32 pagina's dus €8,61; vlakliggend 24 pagina's €14,88 excl." | BP (prijshypothese, 13 december) | HYPOTHESE |
| Geen gekozen leverancier op die datum | "Geen offerte/proefdruk of definitief gekozen leverancier." | BP (prijshypothese) | Feit op 13 december 2026 |
| De export hangt af van de maten | "final export dependent on exact Print API dimensions" | M§H | Gerapporteerd, niet door Notion gecontroleerd |
| Nog open | "Physical sample, actual print specs, privacy/provider agreements and controlled first 10–20 orders with human QA remain open." | M§H | Open |
| Omvang | "24 binnenpagina's, 10 story-spreads als voorlopig formaat, drukkerpaginering exact verifiëren" | BP§H4 | HYPOTHESE. Elders noemt Notion ongeveer 32 pagina's; zie deel 6.7 |
| Tekst in het drukbestand | "Tekst door PDF-renderer (fonts embedden, bleed/safe zones, gutter, juiste volgorde)." | BP§H6 | HYPOTHESE (historisch); komt overeen met deel 6.5 |
| De maten volgen de drukker | "uiteindelijke afloop, veilige marges, rug en bestandsformaat volgens actuele drukkerstemplate" | VF§L4 | VASTGESTELD |
| De kaft | "aparte cover-export volgens actuele drukkerstemplate incl. afloop, veilige marges, rug en achterkaft waar nodig" | VF§4.5D (CV-10) | VOORLOPIG |
| Proefdruk | "Proefdruk vereist." | VF§H4.3 opmaak | Nog niet gedaan |

De maten van het drukbestand (afloop, rug, kaft) staan niet in Notion.

Andere producten met dezelfde beelden. Notion noemt als latere uitbreiding onder meer een kleurboek, een
memoryspel en een poster. Twee van de drie pakketten waarvoor de eigenaar op 14 december 2026 koos, bevatten er
een: "Complete €54,95 hardcover + digitaal luisterboek + fysiek kleurboek; Premium €74,95 voorgaande +
gepersonaliseerd memoryspel". De prijzen zijn "nog niet gevalideerd". In het voorstel erboven staat voor de
bouw: "Hergebruik goedgekeurde assets vanuit Story Bible, per SKU aparte opmaak/QA/export, geen nieuwe centrale
engine." en "Geen nieuwe bouwfase, geen uitbreiding huidige MVP" (alles BP (Print API-uitbreidingen); het
voorstel is HYPOTHESE). Deze specificatie gaat alleen over het boek. Het enige gevolg voor nu (AFGELEID): de
goedgekeurde illustratie blijft als eigen bestand bewaard, zonder gezette tekst en met herkomst. Dat is al de
regel (deel 2.4 en 6.5).

### 10.7 Wat de repository hierover al vastlegt (geen Notion)

Ter vergelijking, uit `src/kinderboek/engine/printspec.py` op 18-12-2026. Dit is code, geen Notion, en het staat
hier alleen omdat de engine erop verder bouwt.

| Onderwerp | Waarde in de repository | Zekerheid volgens de repository |
| --- | --- | --- |
| Product | Print API, 'Boek Hardcover 21 x 21 cm' | Geverifieerd op de openbare pagina's van de drukker |
| Afgewerkte pagina | 210 × 210 mm | Idem |
| PDF-pagina van het binnenwerk | 216 × 216 mm, inclusief 3 mm afloop rondom | Overgenomen uit de besloten portal van de drukker op 17-12-2026. Een mens moet dit bevestigen; tot dan gaat de definitieve export niet door |
| PDF van de kaft | 478 mm plus extra rugdikte breed, 254 mm hoog, met 19 mm omslagrand | Idem |
| Rug | 6 mm bij 24 tot en met 36 pagina's | Geverifieerd op de openbare pagina's van de drukker |
| Resolutie | Minimaal 150 ppi (advies van de drukker: 150 tot 300), streefwaarde 300 | Geverifieerd; onder het minimum is een blokkerende fout, onder de streefwaarde een waarschuwing |
| Kleurruimte | sRGB; de export zet beelden om naar sRGB | Staat in de repository bij de geverifieerde waarden |
| Veilige marge voor tekst | 12 mm vanaf de snijlijn, 4 mm extra bij de rug, 10 mm op de kaft | Eigen keuze van de repository |

Twee dingen vallen op naast Notion (AFGELEID):

- Het werkdoel van Notion (300 ppi) is strenger dan het minimum van de drukker in de repository (150 ppi). Een
  beeld van 2816 × 1408 pixels haalt het minimum wel (165,6 ppi) en het werkdoel niet.
- De huidige opmaak in de repository zet de tekst op een effen vlak dat over de illustratie wordt gelegd, of op
  een eigen pagina naast het beeld, in het lettertype Andika en in zwart of wit. De standaard van Notion vraagt
  een geschilderde ivoren zone in het beeld, een schreefletter en chocoladebruine tekst (deel 6). Dat verschil
  moet de engine overbruggen; zie deel 11, punt 6.

### 10.8 Wat de specificatie over externe diensten toevoegt (geen Notion)

Notion zegt niet wat het gekozen model kan (10.4). De specificatie over externe diensten
(`docs/specs/04-externe-diensten.md`) heeft daarvoor de officiële documentatie van de leveranciers gelezen. De
regels hieronder zijn daaruit overgenomen, in de stand van 18-12-2026. Bij de onafhankelijke controle van dit
document zijn ze opnieuw naast die specificatie gelegd (12.3). Tegen de documentatie van de leveranciers zelf
zijn ze voor dit document niet nagelopen. Die specificatie kan nog veranderen: bij verschil geldt die
specificatie, en dan moet dit deel worden bijgewerkt. Ook daar is geen model aangeroepen.

| Onderwerp | Wat die specificatie zegt | Wat het in dit document raakt |
| --- | --- | --- |
| Beeldverhouding | De beeldmodellen van de leverancier kennen 14 vaste verhoudingen. 2:1 zit er niet bij; het dichtst erbij ligt 16:9 | De standaard van 2:1 (deel 6.1), blok B01 van de template, VS08; deel 11, punt 3 |
| Pixels | 16:9 op het formaat '4K' is 5440 × 3060 pixels; op '2K' 2720 × 1530 pixels | Het werkdoel van 300 ppi (10.2); deel 11, punt 4 |
| Eigen maat in pixels | Een eigen maat (bijvoorbeeld precies 2:1) kan als veld worden meegestuurd; het softwarepakket controleert de waarde niet. Welke maten een model aanneemt, is daar niet bevestigd. Er is alleen een zoekresultaat dat die specificatie niet kon bevestigen en dat niet eenduidig is. Is de grens bij 'Nano Banana 3' een oppervlak van ongeveer 4,2 megapixel, dan is 2:1 hooguit ongeveer 2896 × 1448 pixels: 170 ppi op de spread. Is de grens 2048 pixels per zijde, dan is het 2048 × 1024 pixels: ongeveer 120 ppi, onder het minimum van de drukker. Die specificatie noemt het in beide gevallen geen route voor drukkwaliteit | De keuze tussen 2:1 op lage resolutie en 16:9 met een uitsnede; deel 11, punt 3 |
| Aantal referenties | Hooguit 14 referentiebeelden per verzoek, waarvan hooguit 4 voor personages die gelijk moeten blijven en hooguit 10 voor voorwerpen | De referentierollen (deel 4.1); deel 11, punt 18 |
| Eerste kandidaat | Het model dat de leverancier 'Nano Banana 3' noemt. Het model dat bij de naam 'Nano Banana Pro' hoort, bestaat nog, maar staat niet meer in het actuele rijtje van de leverancier | De naam in Notion (10.4); deel 12.1, nr 3 |
| Kleurprofiel | Eén onderzocht voorbeeldbeeld had geen ingesloten kleurprofiel | Deel 11, punt 17 |
| Herkomst in het bestand | Eén onderzocht voorbeeldbeeld droeg herkomstgegevens in het bestand. Na bijsnijden en opnieuw opslaan waren die weg. Of elk beeld ze draagt, is daar niet bevestigd | Het oorspronkelijke bestand bewaren (deel 2.4) |
| Wat het beoordelende model ziet | Hooguit 2576 pixels aan de lange zijde; een groter beeld wordt eerst verkleind. Tellen en plaats bepalen gaat bij benadering. Het model zegt niet wie iemand is | De verdeling tussen code, model en mens (8.3, 8.5 en 8.7); deel 11, punt 20 |

Wat dat voor de opmaak betekent (AFGELEID, met de maten uit 10.7):

- Een beeld van 16:9 wordt op de breedte gepast in het vlak van 426 × 216 mm. Bij 5440 × 3060 pixels geeft dat
  324 ppi. Van de 3060 pixels hoogte zijn er 2758 nodig. De andere 302 pixels (9,9% van de hoogte) vallen weg:
  bij centreren de helft boven en de helft onder.
- Daarna gaat de afloop eraf. In het afgewerkte boek is van het gemaakte beeld 98,6% van de breedte en 87,6% van
  de hoogte te zien. Boven en onder is dus elk ongeveer 6% van het beeld niet te zien.
- De zones van deel 6.2 zijn procenten van de breedte. Die blijven bijna gelijk: de lijn op 38% van het beeld
  ligt in het boek op 37,8%.
- De compositie moet er vooraf rekening mee houden: niets belangrijks in de bovenste en de onderste strook. De
  template zegt daar niets over. Zie deel 11, punt 3.
- Een eigen maat van precies 2:1 komt op zijn best uit rond 170 ppi: boven het minimum van de drukker (150 ppi)
  en onder het werkdoel (300 ppi). Klopt de andere lezing van de grens (2048 pixels per zijde), dan blijft het
  bij ongeveer 120 ppi en is het te weinig voor de drukker. Beide getallen zijn gerekend zoals in 10.2: het beeld
  op de hoogte gepast in het vlak met afloop (216 mm). Op de afgewerkte breedte van 420 mm is het 175 en 124 ppi.
  De beelden die Notion beschrijft, zijn 2816 × 1408 pixels, ongeveer 4,0 megapixel (10.2): dat past bij de
  eerste lezing en niet bij de tweede. Met welke instellingen ze zijn gemaakt, is volgens Notion niet vastgesteld
  (10.4).
- Een gezin kan meer dan vier figuren tellen. Bij Sophie zijn het er vijf: het kind, de moeder, de vader, de
  baby en de hond. Zie deel 11, punt 18.
- Het beoordelende model ziet een spread op hooguit 2576 pixels breed, ongeveer de helft van de breedte op
  drukgrootte. Scherpte en pixelmaten meet daarom gewone code; gezichten, handen en randen vragen een uitsnede.
  Zie deel 11, punt 20.

---

## Deel 11 — Leemtes en open vragen, met voorgestelde standaardkeuzes

Dit deel bevat geen eisen uit Notion. Elk punt noemt eerst wat Notion zegt en waar het ophoudt. Daarna volgt
een VOORSTEL: een standaardkeuze waarmee de engine nu kan werken. Elk voorstel is omkeerbaar (een instelling of
een versie, geen vaste code) en de eigenaar beslist. Geen van de voorstellen is een goedgekeurd besluit.

### Punt 1 — De masterbestanden ontbreken

- Wat Notion zegt: VIS-S01 en VIS-L01 zijn de masters van het merk (deel 4.3). De bestanden staan niet in
  Notion: "Bronbestanden zelf konden niet in Notion worden geplaatst" (VF§L1). Ze staan ook niet in de
  repository.
- Leemte: zonder de bestanden kan geen prompt de masters meesturen en kan VS01 niet worden uitgevoerd.
- VOORSTEL: (a) de engine krijgt een importroute voor een masterbestand: bestand, hash, herkomst, rol en een
  vrijgave door een mens, als nieuwe versie van het merkprofiel; (b) zolang er geen vrijgegeven master is,
  melden de controles die hem nodig hebben 'niet uitvoerbaar: master ontbreekt'. Dat is geen 'goed' en geen
  'fout', en een echt boek kan zo niet worden vrijgegeven; (c) een proefrun met nagebootste beelden gebruikt
  een referentie met een duidelijk ander nummer, nooit VIS-S01 of VIS-L01.
- Grond: "Bij ontbrekende toegang of asset: meld concreet wat ontbreekt, niet gokken." (M§A) en, uit de
  opdracht, "Gebruik geen vervangende afbeelding alsof deze de originele VIS-S01 of VIS-L01 is."

### Punt 2 — Welk bestand is VIS-L01

- Wat Notion zegt: het Visual Framework koppelt VIS-L01 aan een schermafdruk (`IMG_8987.webp`); de Master noemt
  de schermafdruk `IMG_8987(1).webp` "geen drukasset" en noemt daarnaast `IMG_8989.webp` als volledige spread
  (M§E); de webshop-pagina meldt een versie van 2816 x 1408 zonder bestandsnaam (WS§5d; deel 4.3).
- Leemte: welk bestand de master is, en of `IMG_8989.webp` de versie van 2816 x 1408 is.
- VOORSTEL: alleen de volledige export geldt als VIS-L01. Een mens wijst bij het importeren het bestand aan; de
  engine legt naam, hash en pixelmaat vast. De schermafdruk blijft bewaard als bewijs, maar gaat niet als
  referentie naar het model: er staat een telefoonscherm omheen.

### Punt 3 — Het beeldmodel: welk model, welke verhoudingen, welke maten, hoeveel referenties

- Wat Notion zegt: 'Nano Banana Pro' is de eerste keuze voor tests; "exacte model-ID, API-instellingen en
  reproduceerbaarheid nog vaststellen" (VF§L). Grenzen staan er alleen voor oudere of andere modellen (10.4).
- Leemte: het model-ID, of het model 2:1 kan leveren, hoeveel pixels het levert en hoeveel referenties het
  aanneemt.
- Wat de specificatie over externe diensten vond (geen Notion; zie 10.8): 2:1 zit niet bij de vaste
  verhoudingen van het model. Het dichtst erbij ligt 16:9, en dan valt bij het passen in de spread ongeveer 10%
  van de hoogte weg. Een eigen maat van precies 2:1 kan misschien wel, maar volgens een onbevestigd en niet
  eenduidig zoekresultaat alleen op lage resolutie: op zijn best rond 170 ppi op de spread, onder het werkdoel
  van 300 ppi, en misschien maar rond 120 ppi, onder het minimum van de drukker.
- VOORSTEL: (a) verhouding, formaat en aantal referenties zijn instellingen van de adapter, ingevuld uit de
  officiële documentatie van de leverancier (`docs/specs/04-externe-diensten.md`), niet uit Notion; (b) de
  engine vraagt de best passende verhouding (volgens die specificatie nu 16:9 op het formaat '4K') en meet
  elke uitvoer na. Een beeld wordt nooit uitgerekt; (c) de
  uitsnede die daarbij hoort, is een vaste stap die vooraf bekend is. Welke strook wegvalt, staat als
  instelling bij het opmaakprofiel voor dat model en in het manifest. De uitsnede gebeurt in gewone code, gelijk
  verdeeld over beide kanten, en het oorspronkelijke bestand blijft bewaard; (d) de controles op opmaak en
  tekst (VS05, VS06) kijken naar het beeld ná de uitsnede; (e) wijkt de gemeten verhouding meer af van wat de
  adapter vroeg dan een instelbare marge (voorgestelde startwaarde: 2%), of is er meer bijsnijden nodig dan de
  instelling toestaat, dan gaat dat beeld niet verder: VS08 blokkeert (mislukte technische controle, 8.5) en de
  poging telt als mislukt;
  (f) opschalen gebeurt nooit stilzwijgend en een opgeschaald beeld wordt opnieuw beoordeeld (CV-10).
- Nog te beslissen door de eigenaar: de template vraagt om een spread van 2:1 (blok B01) en zegt niets over een
  strook die wegvalt. De compiler wijkt niet zelf van de template af. VOORSTEL: een nieuwe, experimentele
  versie van de template met één zin over de randen (niets belangrijks in de bovenste en de onderste strook),
  te testen naast V1.1 en pas te gebruiken na vrijgave door de eigenaar. Tot dan staat die aanwijzing per scène
  in het veld voor scènespecifieke uitsluitingen (P12), zichtbaar in het manifest. Wat een model doet met een
  opdracht voor 2:1 op een doek van 16:9, is onbewezen; dat moet een proef laten zien.

### Punt 4 — Afloop, veilige zones en aantal pixels

- Wat Notion zegt: de maten volgen de drukker; Notion geeft alleen een rekenvoorbeeld met 3 mm afloop (10.2).
- Leemte: de echte maten, de breedte van de veilige zones, en wat er gebeurt met een beeld van 2:1 in een vlak
  dat niet precies 2:1 is.
- VOORSTEL: (a) afloop en paginamaat komen alleen uit de maten van de drukker in de centrale backend, na
  bevestiging door een mens; (b) de zones (tekstzone, vouwzone) worden vastgelegd in procenten van de
  afgewerkte spread (420 × 210 mm) en per beeld omgerekend naar pixels; (c) een beeld van 2:1 wordt op de
  hoogte gepast, waardoor links en rechts 3 mm extra wegvalt (10.2), en een beeld van 16:9 op de breedte,
  waardoor boven en onder samen ongeveer 10% van de hoogte wegvalt (10.8); (d) het aantal pixels rekent
  `printspec.pixels_for`; onder het minimum van de drukker (150 ppi) blokkeert de export, tussen 150 en 300 ppi
  volgt een waarschuwing met de gemeten waarde. Of het werkdoel van 300 ppi moet blokkeren, beslist de
  eigenaar; Notion noemt het een "werkdoel" (VF§L4).

### Punt 5 — De ivoren zone en de typografie in maten

- Wat Notion zegt: procenten als "praktische ontwerphypotheses" (VF§L4; deel 6.2) en kandidaten voor lettertype,
  grootte, kleur en regelafstand (deel 6.3).
- Leemte: een kleurcode voor de zone, marges in millimeters, de afstand tussen alinea's, de hoogte waarop de
  tekst begint, hoe het kader groeit bij meer tekst, en de vorm van de velden `text_safe_zone` en
  `gutter_safe_zone`.
- VOORSTEL, als eerste versie van een `layout_profile` met de status experimenteel:

| Instelling | Voorgestelde startwaarde | Waar het op steunt |
| --- | --- | --- |
| Tekstkader | x = 6–32% van de spreadbreedte (25,2–134,4 mm) | Starttemplate VF§L4 |
| Rustige zone | x = 0–38% | Starttemplate VF§L4; M§D noemt 35–38% |
| Verticale plek | Het tekstblok midden op de pagina, binnen de veilige marges; het ornament erboven | De schatting bij Noah: y = 25–79% |
| Lettertype en grootte | EB Garamond, 20 pt | Opdracht; binnen 18–22 pt van Notion |
| Regelafstand | 1,4 | Het midden van 1,3–1,5 |
| Tekstkleur | `#503C2C` | M§D, Opdracht |
| Afstand tussen alinea's | Een halve regel extra | Niet in Notion; alleen "duidelijke alinea-afstanden" (VF§L4) |
| Veilige marge voor tekst | 12 mm vanaf de snijlijn | De huidige eigen keuze in de repository |
| Vouwzone voor gezichten, handen en tekst | 16 mm aan elke kant van de vouw | De repository houdt tekst 12 + 4 mm van de rug; voor beeld is dit nieuw |
| Vorm van de zonevelden | Een rechthoek in procenten van de afgewerkte spread: links, rechts, boven, onder | Niet in Notion |
| Kleur van de zone | Geen vaste kleurcode. De zone wordt geschilderd; de engine meet alleen of hij licht en rustig genoeg is | Notion geeft geen code |

- Geen van deze getallen komt uit een proefdruk. Notion: "proefdruk/leesbaarheid leidend" (M§D).

### Punt 6 — Als de geschilderde zone niet goed genoeg is

- Wat Notion zegt: de zone hoort in het beeld te zitten, met een geschilderde overgang (deel 6.2). Een beeld
  wordt niet achteraf met tekst overschreven of uitgerekt.
- Leemte: wat de opmaak doet als de zone te donker of te druk is voor de tekst. En: de huidige opmaak in de
  repository werkt met een effen tekstvlak over het beeld (10.7).
- VOORSTEL: is de zone onder het tekstkader niet licht en rustig genoeg, dan wordt het beeld afgekeurd (VS05)
  en gereviseerd. De opmaak legt er nooit stilzwijgend een vlak overheen. Een effen vlak als noodoplossing kan
  alleen als uitdrukkelijke, vastgelegde keuze van een mens voor die ene spread; of dat mag, beslist de
  eigenaar. Welke meetwaarde 'licht en rustig genoeg' is, wordt afgesteld op de layoutmaster zodra die er is;
  tot dan toont de engine de meting zonder oordeel.

### Punt 7 — Gaat de tekst in `ARTWORK_ONLY` naar het beeldmodel

- Wat Notion zegt: "elke concrete prompt bevat exact goedgekeurde tekst" (VF§LA), en de template heeft het
  tekstblok in beide tekstmodi. Tegelijk: "When artwork-only, exact text may remain in manifest for context,
  but no text rendered by image model." (M§F).
- Leemte: of de tekst in `ARTWORK_ONLY` echt in de prompt moet staan. Het risico is dat het model de tekst toch
  in het beeld zet.
- VOORSTEL: volg de template letterlijk (de tekst staat in de prompt) en controleer elk beeld op letters
  (punt 14). Blijkt uit tests dat het model de tekst toch tekent, dan beslist de eigenaar over een nieuwe
  templateversie zonder tekstblok voor `ARTWORK_ONLY`. De compiler wijkt niet zelf van de template af.

### Punt 8 — Wat komt er in een invulveld als er niets in te vullen is

- Wat Notion zegt: een woordloze spread mag (deel 3.3). De template heeft altijd het invulveld P11 en open
  invulvelden zijn verboden. Alleen voor het ornament noemt de template zelf een waarde voor 'niets': `NONE`
  (P09).
- Leemte: wat de compiler invult als er niets is. Dat speelt op drie plekken: (1) P11 bij een spread zonder
  tekst; (2) P06 `[SPECIFIC CHANGES]` bij de eerste spread, want die heeft geen vorige spread; (3) P12
  `[SCENE-SPECIFIC NEGATIVES]` bij een scène zonder eigen uitsluitingen. Het tweede geval komt meteen voor: de
  eerste prompt die de Master wil laten maken, is die voor spread 1 van Sophie (deel 3.8).
- VOORSTEL: voor elk van de drie een vaste, van een versie voorziene waarde in het Engels, naar het voorbeeld
  van `NONE` bij het ornament. Bijvoorbeeld `NONE (wordless spread: render no text)` voor P11,
  `NONE (first spread: no prior spread)` voor P06 en `NONE` voor P12. Leeg laten mag niet: dat is een open
  invulveld. De gekozen waarde staat in het manifest.
- Onbewezen: blok B05 vraagt ook bij de eerste spread om een nieuw moment dat geen bijna-kopie is. Wat een model
  met die zin doet als er geen vorige spread is, moet een proef laten zien.

### Punt 9 — `FULL_ART` met tekst

- Wat Notion zegt: full-art is een optioneel layouttype "alleen bij bewuste narratieve keuze" (M§D). De
  template noemt `FULL_ART` als waarde van P08 en geeft alleen voor tekst plus beeld een tekstzone. De enige zin
  die full-art aan tekst koppelt, noemt full-art woordloos: "optioneel woordloze full-art spreads" (VF§LA). Dat
  een full-art spread tekst mag dragen, staat nergens; dat het verboden is ook niet.
- Leemte: of een spread zonder ivoren zone toch tekst mag dragen, en hoe die dan wordt gezet.
- VOORSTEL: in de eerste versie betekent `FULL_ART` altijd een spread zonder verhaaltekst. Een spread met tekst
  gebruikt `TEXT_PLUS_ART`. De engine weigert `FULL_ART` met tekst, met de reden erbij, tot de eigenaar daar
  een opmaak voor kiest.

### Punt 10 — Voorwerk, nawerk en aantal pagina's

- Wat Notion zegt: de tellingen gaan over verhaalspreads; "front-/backmatter en drukkerimpositie apart" (M§C).
  Over het aantal pagina's noemt Notion drie getallen, en geen daarvan is een besluit: 24 binnenpagina's
  (BP§H4), 32 pagina's in een rekenvoorbeeld van de prijs (BP (prijshypothese)) en ongeveer 32 pagina's op de
  website (WS§5b). Zie deel 6.7.
- Leemte: welke pagina's er vóór en na het verhaal komen en hoeveel pagina's het boek krijgt. De drukker vraagt
  minstens 24 pagina's (repository); Sophie heeft 8 verhaalspreads (16 pagina's), Noah 6 (12 pagina's).
- VOORSTEL: het paginaplan is een instelling met versies (welke pagina's, in welke volgorde), met 24 pagina's
  als eerste werkdoel volgens de opdracht. Lege pagina's worden uitdrukkelijk gemeld en nooit stilzwijgend
  gevuld. De opdracht: "Voeg geen geforceerde verhaaltekst of betekenisloze pagina’s toe om een drukformaat te
  vullen." Wat er op het voorwerk en nawerk staat, beslist de eigenaar.

### Punt 11 — De kaft: achterkant, rug, titel en prompt

- Wat Notion zegt: de regels CV-01 t/m CV-12 en een keten (deel 7). Voor Sophie staan titel en ondertitel vast.
- Leemte: de achterkant en de rug, het lettertype en de kleur van de titel, de titelzone in maten, een
  vastgestelde prompttemplate, en hoe uit meerdere composities wordt gekozen.
- VOORSTEL: (a) de titel wordt gezet met het lettertype en de tekstkleur van het boek, tot de eigenaar een
  eigen keuze voor de kaft maakt; (b) de titelzone start op de bovenste 35–40% van de voorkant (CV-03), als
  instelling; (c) per poging één compositie, en een mens kiest; (d) de kandidaatprompt uit het Visual Framework
  is een experimentele templateversie, geen goedgekeurde; (e) rug en achterkant blijven effen en zonder tekst
  tot er een besluit is; (f) een binnenillustratie wordt nooit vanzelf als kaft gebruikt. Dat laatste staat in
  de opdracht: "Verwijder automatische ongewenste terugval op bestaande binnenillustraties als kaft."

### Punt 12 — Het ornament: afleiden en goedkeuren

- Wat Notion zegt: het accent is "afgeleid van bevestigde interesses, leefwereld, verhaal of passende neutrale
  decoratie" (M§D), en de prompt vraagt een goedgekeurd motief of `NONE`.
- Leemte: wie het motief voorstelt, wie het goedkeurt en waar het wordt vastgelegd.
- VOORSTEL: de personalisatiestap stelt een motief voor, alleen uit bevestigde gegevens, en legt het met de
  bron vast in de Story Bible als `accent_brief`. `NONE` is altijd geldig. Na de automatische controle op de
  vier verboden (deel 3.5) telt het motief als voorlopige canon van het project; een mens keurt het definitief
  goed bij de vrijgave van het boek.

### Punt 13 — Aantal pogingen en budget

- Wat Notion zegt: "begrensde retries; bij falen blokkeren/handmatig beoordelen" (BP§QC). Een aantal of een
  bedrag staat er niet.
- VOORSTEL: volg de opdracht: "Maximale generatiepogingen: voorlopig drie, configureerbaar." en "Budgetten:
  configureerbaar per project en generatiepoging. Betaalde aanroepen standaard uitgeschakeld." Na de laatste
  poging blijft de spread geblokkeerd tot een mens beslist.

### Punt 14 — Losse letters in het beeld hebben geen eigen poort

- Wat Notion zegt: in `ARTWORK_ONLY` geen letters ("render no lettering") en nooit "extraneous text" (template).
  Notion zag het twee keer misgaan (deel 9.6, geval 6 en 9).
- Leemte: geen van de 28 poorten controleert dit uitdrukkelijk.
- VOORSTEL: een eigen controle van de engine, met een eigen nummer buiten de 28 poorten, zodat de telling per
  poort zuiver blijft. Een model of tekstherkenning zoekt naar letters; een mens beslist. De uitkomst is afkeur
  (reviseren of bewust goedkeuren). De eigenaar beslist of dit een officiële poort wordt.

### Punt 15 — Statussen en schalen

- Leemte: Notion noemt "goedkeuringsstatus" (M§E, VF§L1), `review_status`, `severity` en `zekerheid`, maar geeft
  voor beelden geen waarden. Alleen voor de redactionele controle van de tekst staan er drie niveaus van ernst
  (EF§V1; deel 8.8).
- VOORSTEL: sluit aan op wat de repository al heeft (beelden: kandidaat, gekozen, afgekeurd; prompts:
  experimenteel, goedgekeurd, afgekeurd, vervangen). Voor referenties: kandidaat, voorlopige canon (automatisch,
  na geslaagde controle), goedgekeurd (door een mens), afgekeurd. Voor de ernst van een bevinding: kritiek
  (blokkeert altijd), afkeur, signaal, gelijk aan 8.3. Dat zijn er drie, in dezelfde volgorde als de drie
  niveaus die Notion voor de tekst noemt. Voor zekerheid: laag, midden, hoog. Voor de plek in het beeld: een
  rechthoek in procenten.

### Punt 16 — Wanneer is de controle goed genoeg

- Wat Notion zegt: "Geen universele drempel vastgesteld, geen gemeten detectiescores." (BP§QC).
- Leemte: een grens voor recall en precision, de grootte van de groepen bij het vergelijken en een grens voor
  'bijna gelijk'.
- VOORSTEL: stel geen grens voordat er gemeten is. De engine toont de meting per soort fout. In de pilot kijkt
  een mens alles na. Voor het vergelijken in groepen: instelbaar, met als start groepen van vier beelden die
  elk één beeld overlappen en daarna één samenvattende ronde. Voor 'bijna gelijk': toon de gelijkenis als getal
  en laat model en mens oordelen.

### Punt 17 — Kleur van scherm naar druk

- Leemte: Notion zegt niets over kleurruimte of kleurprofiel (10.3).
- VOORSTEL: volg de repository (sRGB, omzetten bij de export). Het oorspronkelijke bestand van het model blijft
  onaangeroerd bewaard. Een beeld zonder ingesloten kleurprofiel telt als sRGB; volgens de specificatie over
  externe diensten kan dat bij dit model voorkomen (10.8). Kleur wordt beoordeeld op een proefdruk, door een
  mens.

### Punt 18 — Inhoud van de profielen, volgorde van referenties en ontbrekende manifestvelden

- Wat Notion zegt: er zijn een `style_profile` en een `layout_profile` met versies, en een geordende lijst van
  referenties (deel 5).
- Leemte: de velden van de profielen, de volgorde van de referenties, en wat er gebeurt als een model minder
  referenties aanneemt dan er zijn. Volgens de specificatie over externe diensten (geen Notion; 10.8) is de
  grens hooguit 14 beelden per verzoek, waarvan hooguit 4 voor personages en hooguit 10 voor voorwerpen.
- VOORSTEL: (a) `style_profile`: nummer, versie, status, de stijlmaster (nummer en hash) en de vaste
  stijlbeschrijving; `layout_profile`: nummer, versie, status, de layoutmaster en de waarden van punt 5;
  (b) volgorde: stijlmaster, layoutmaster, personages, locatie, objecten, eerdere spreads; (c) per spread gaan
  alleen de referenties mee van wie en wat in die scène voorkomt. Passen ze dan nog niet alle, dan vallen eerst
  de eerdere spreads af en daarna de objecten, en de engine legt vast wat is weggelaten. Masters en personages
  vallen nooit af: kan dat niet, bijvoorbeeld bij meer personages in één scène dan het model aankan, dan stopt
  de generatie met een melding en beslist een mens;
  (d) het manifest krijgt velden voor de titel, de scènespecifieke uitsluitingen, het nummer van de poging en
  het werkelijk gebruikte model (deel 5.5);
  (e) in de prompt staat de lijst (P03) als gewone tekst: per beeld een volgnummer, de rol en de versie, in
  dezelfde volgorde als waarin de beelden meegaan. De template geeft alleen voor de twee masters een rolnaam
  (`STYLE_MASTER` en `LAYOUT_MASTER`). Voor de andere rollen zijn vaste Engelse namen nodig, bijvoorbeeld
  `CHARACTER`, `LOCATION`, `OBJECT` en `PREVIOUS_SPREAD`. Hoe een regel van de lijst precies wordt geschreven,
  is een instelling met een versie: die schrijfwijze bepaalt mee de hash van de prompt.
- Onzeker: of de twee masters meetellen bij de grens van 10 voor voorwerpen, zegt de specificatie over externe
  diensten niet. De adapter legt per verzoek vast hoeveel beelden in welke rol zijn meegegaan.

### Punt 19 — De beoordeling van het storyboard

- Wat Notion zegt: de keten bevat een storyboard, en de Master noemt "storyboard review" (M§G), zonder inhoud.
- VOORSTEL: een controle met code op elke scene brief (alle velden gevuld; alleen bevestigde gezinsleden; de
  babyfase gelijk aan de Story Bible; geen uniek verhaalobject vóór zijn ontstaan; vanaf spread 2 lijsten van
  wat vastligt en wat verandert; elke alinea van het manuscript precies één keer toegewezen), en in de pilot
  een goedkeuring door een mens. Na goedkeuring ligt het storyboard vast; een wijziging is een nieuwe versie en
  maakt de beelden van de geraakte spreads ongeldig.

### Punt 20 — De verdeling tussen code, model en mens per poort

- De tabellen in 7.5, 8.5 en 8.7 zijn afgeleid, niet uit Notion.
- VOORSTEL: leg bij elke bevinding vast wie hem deed (`reviewer`), zodat te meten is welke poort een model
  aankan en welke niet. Pas de verdeling aan op die metingen, niet op verwachting. Houd rekening met wat het
  beoordelende model werkelijk ziet (10.8): een verkleinde spread. Voor gezichten, handen en randen krijgt het
  een uitsnede erbij; scherpte en pixelmaten meet gewone code; tellen (vingers, voorwerpen) controleert een
  mens.

### Punt 21 — De pilot

- Het protocol voor de eerste 10 tot 20 bestellingen is in Notion een voorstel (8.11). Open: wie controleert,
  hoe de klant een preview krijgt en hoe een correctie loopt. Dat raakt de webshop en valt buiten dit document.

### Punt 22 — Wat 'exact' betekent bij de tekst

- Wat Notion zegt: "exact source text comparison (no invented passages, punctuation/paragraph checks)" (M§H) en
  voor de kaft "Exacte Unicode-tekst" (CV-09).
- Leemte: de opmaak in de repository schoont tekst eerst op (onzichtbare tekens, spaties, regeleinden). Telt dat
  als wijziging?
- VOORSTEL: vergelijk de gezette tekst met het manuscript nadat beide dezelfde, beschreven opschoning hebben
  gehad. Elk verschil daarna in een zichtbaar teken, een leesteken of een alinea-einde blokkeert. Regeleinden
  die de opmaak zelf kiest, tellen niet mee.

### Punt 23 — Een voorwerp exact herhalen

- Wat Notion zegt: een terugkerend voorwerp moet gelijk blijven (VS03). In de tests veranderde de tekening van
  de tijger tussen twee beelden (deel 9.6, geval 2). Notion laat de oplossing open: "Exacte objectreproductie
  blijft open; bij herhaling apart testen met crop/masker/compositing." (VF§H4.4b).
- Leemte: hoe de engine een uniek voorwerp, zoals een tekening van het kind, over meerdere spreads precies
  gelijk houdt.
- VOORSTEL: in de eerste versie krijgt zo'n voorwerp een eigen objectreferentie, staat het in `locked_elements`
  en vergelijken model en mens het bij elke spread met die referentie (VS03). De engine plakt geen uitsnede in
  een beeld. Of dat later wel mag, beslist de eigenaar na een test.

### Voorstellen die elders in dit document staan

| Plek | Voorstel |
| --- | --- |
| Deel 3.2 | Eén naam voor de lijst van bedoelde wijzigingen: `intended_changes` |
| Deel 3.7 | De regels over de veiligheid van de baby als harde scèneregels behandelen |
| Deel 5.3 | Welk manifestveld welk invulveld van de template vult |
| Deel 5.4 | Hoe de compiler een open invulveld herkent; dezelfde invoer geeft dezelfde prompt en dezelfde hash |
| Deel 8.8 | Eén vorm voor bevindingen over het binnenwerk en over de kaft |

---

## Deel 12 — Verantwoording

### 12.1 Waar de bronnen van elkaar verschillen

| Nr | Onderwerp | Wat de bronnen zeggen | Hoe dit document ermee omgaat |
| --- | --- | --- | --- |
| 1 | Welk bestand VIS-L01 is | VF§L1: de schermafdruk `IMG_8987.webp`. M§E: de schermafdruk heet `IMG_8987(1).webp` en is "geen drukasset"; `IMG_8989.webp` is de volledige spread. WS§5d: een versie van 2816 x 1408, zonder naam | De Master is leidend: de volledige export is bedoeld. Een mens bevestigt het bestand (deel 4.3; deel 11, punt 2) |
| 2 | De naam van het bestand achter VIS-S01 | VF§L1 en M§E: `IMG_8953(3).jpeg`. De historische blokken: `IMG_8953.jpeg`. M§E schrijft erbij '(Sophie keuken, eerder VIS-S01)' | Gelezen als: eerder al geregistreerd als VIS-S01. M§D noemt het beeld de master die blijft. Of de twee bestanden gelijk zijn, is onbekend (deel 4.3) |
| 3 | De naam van het beeldmodel | 'Nano Banana Pro', 'Nano Banana Pro 3', 'Nano Banana'; historisch 'Nano Banana 3' als eerste kandidaat en 'Pro' als reserve | Geen model-ID in dit document; dat hoort bij de specificatie over externe diensten. Die stelt 'Nano Banana 3' voor als eerste kandidaat, niet 'Pro' (deel 10.4 en 10.8; deel 11, punt 3). De eigenaar beslist |
| 4 | De breedte van de tekstzone | M§D: "circa 35–38% breedte". VF§L2: "Links circa een derde rustige ivoorruimte". VF§L4: gemeten 33–35%, starttemplate 0–38% | De Master is leidend: 35–38%, met 'circa'. De starttemplate past daarbij (deel 6.2) |
| 5 | De bladertak | Het oudere promptblok en VS05 noemen een bladertak of 'bladaccent'. Het besluit van 16 december maakt het accent per kind | Het besluit geldt (deel 3.5 en 8.4) |
| 6 | De schrijfwijze van de poortnummers | Visual Framework: `VS01` en `CV-01`. Master: 'CV01–12' | Dit document schrijft `VS01`, `CV-01` en `QA-NEW01` |
| 7 | De naam van één veld | `intended_changes`, `intentional_changes` en `intentional_change` | Voorstel voor één naam (deel 3.2) |
| 8 | Pixelgetallen | Notion rondt af (4961 × 2480; 5031 × 2551). De repository rondt naar boven af | Beide vermeld (deel 10.2) |
| 9 | Een scoregrens | BP§H7: minimaal 4 op een schaal van 1 tot 5. BP§QC en M§H: geen algemene drempel | De nieuwere regel geldt: geen drempel, geen totaalscore (deel 8.2) |
| 10 | De omvang van het boek | BP§H4: "24 binnenpagina's, 10 story-spreads". BP (prijshypothese) rekent met "32 pagina's" en WS§5b noemt "ongeveer 32 pagina's". De goedgekeurde manuscripten: 8 en 6 spreads. De kandidaatprofielen: 6 tot 10 spreads | Het aantal verhaalspreads volgt het manuscript; het paginaplan is een open punt (deel 6.7; deel 11, punt 10) |
| 11 | Kosten en modelkeuze | Het kostenscenario rekent met de batchprijs van 'Nano Banana 2.1 en 3'. De huidige eerste keuze heet 'Nano Banana Pro'; de prijslijst noemt voor 'Pro' een hogere prijs | Vermeld als onzeker: Notion zegt niet of dat hetzelfde model is (deel 10.5) |
| 12 | Het aantal rollen of agents | BP§H5: "11 rollen". BP§ARCH: "Geen verplicht afzonderlijk agent per taak." VF§H4.4b: "Geen negen afzonderlijke agents vereist." | De nieuwere regel geldt (deel 2.3) |
| 13 | De prijs van het duurste pakket | M§H: "Premium €74.95". WS§8: "(€39,95, €54,95, €79,95)" | Valt buiten dit document; alleen gemeld |
| 14 | De titel van de pagina van het Visual Framework | De titel zegt 'Working Draft V0.1'; de inhoud bevat 'Standard V1.0' van 16 december | Het nieuwste inhoudslabel geldt (deel 1.2) |
| 15 | Is elke spread tot aan de rand gevuld | VF§H stijlproef: "Niet alle spreads moeten full bleed zijn." M§D ('Vaste basis'): "vlakke full-bleed 2:1-spread" | De Master geldt (deel 6.1) |
| 16 | De beeldverhouding van 2:1 | Notion vraagt een beeld van 2:1 (M§D; template, blok B01) en de bestaande beelden zijn 2816 × 1408 pixels. De specificatie over externe diensten (geen Notion) vond dat 2:1 niet bij de vaste verhoudingen van het model zit; het dichtst erbij ligt 16:9. Een eigen maat van 2:1 kan volgens die specificatie misschien, maar dan op lage resolutie (10.8) | Het boek blijft 2:1. VOORSTEL: het beeld ruimer laten maken en bijsnijden. De uitsnede en de tekst van de template zijn een open punt; de eigenaar beslist (deel 10.8; deel 11, punt 3) |

### 12.2 Verschil met eerdere notities

Bij de audit van 18-12-2026 zijn samenvattingen van dezelfde Notion-pagina's gemaakt. Die zijn hier alleen als
wegwijzer gebruikt; elke uitspraak in dit document is opnieuw tegen Notion gelegd.

- De tekst van alle zeven pagina's is gelijk aan de kopie van 17-12-2026 waarop die samenvattingen steunen. Er
  is geen inhoudelijk verschil gevonden tussen de samenvattingen en Notion.
- Wat dit document toevoegt of scherper stelt:
  1. de letterlijke tekst van alle 28 poorten, van de manifestvelden en van de prompttemplate (de samenvattingen
     gaven die in eigen woorden);
  2. de tegenstrijdigheid over het bestand achter VIS-L01, met de versie van 2816 x 1408 van de webshop-pagina
     erbij;
  3. dat de template geen voorwaardelijke blokken en geen getallen voor de zones heeft (deel 5.3);
  4. dat losse letters in het beeld geen eigen poort hebben (deel 11, punt 14);
  5. dat een beeld van 2:1 niet precies in een spread met afloop past (deel 10.2);
  6. dat het kostenscenario niet voor de gekozen modelrichting is doorgerekend (deel 10.5);
  7. de verdeling per poort tussen code, model en mens. Die is afgeleid en staat zo niet in Notion.

### 12.3 Hoe dit document is gecontroleerd

| Controle | Uitkomst |
| --- | --- |
| Alle zeven pagina's op 18-12-2026 opnieuw uit Notion gelezen en vergeleken met de kopie van 17-12-2026 | Gelijk, byte voor byte |
| Elk letterlijk citaat (tekst tussen rechte dubbele aanhalingstekens) met een script gezocht in de brontekst | 806 citaatdelen gecontroleerd (de stand na de onafhankelijke controle hieronder; een citaat met […] telt per deel), alle gevonden. Notion zet soms een schuine streep vóór een leesteken en gebruikt opmaaktekens; die zijn bij het vergelijken weggelaten |
| De vaste promptblokken in `docs/specs/voorbeelden/prompttemplate-v1.1.md` teken voor teken vergeleken met Notion | Gelijk; de hashes staan in dat bestand |
| Privacy: geen naam van een echt persoon, geen e-mailadres, geen webadres | Niets gevonden. De voornaam van de eigenaar staat in Notion in koppen en zinnen; hier staat steeds 'de eigenaar' |
| Het document daarna nog één keer naast de Notion-tekst gelegd. Per sectie van Notion is geteld welke zinnen niet door een citaat worden geraakt; die zijn één voor één bekeken | Aangevuld: het stijlbesluit zelf (4.3), de vaste stijlbasis (4.7), de vergelijking van de masters (4.8), de testpersonages (4.9), de ontwerpprincipes voor de kaft (7.9) en een aantal losse regels uit de historische blokken |
| Tot slot alle zeven pagina's met een script doorzocht op vakwoorden (beeld, kaft, opmaak, controle, referentie, prompt, resolutie, kosten) in zinnen die nog door geen citaat werden geraakt | Aangevuld vanuit de zijpagina's en de historische blokken: de belofte 'geen foto nodig' en wat dat betekent voor referenties (4.2, 4.6, 4.9), de drie getallen voor het aantal pagina's (6.7), het palet, de lettertypes en de mock-up van de website als afbakening (6.3, 7.10, 10.3), de ernstniveaus van de redactionele controle (8.8), oudere regels voor beoordelen en meten (8.2, 8.3, 8.9), de oude kandidatenlijst van modellen (10.4), wat het kostenscenario niet meetelt (10.5) en andere producten die dezelfde beelden hergebruiken (10.6). Ook het inhoudslabel van de pagina over personalisatie is scherper gemaakt (1.1). Eén eigen formulering over de proef `IMG_8990.webp` was te stellig en is verbeterd (5.4, 9.6) |

Het eerste script controleert of een citaat ergens in de bronnen staat. Een tweede script controleert of het
citaat ook staat in de sectie van Notion die er in dezelfde regel of alinea bij wordt genoemd. Wat dat tweede
script niet zelf kon plaatsen, is met de hand nagelopen: 21 citaatdelen in tabellen waar de bron in de
kop of in de inleiding staat, en de citaten die alleen via een poortnummer, het woord 'template' of het woord
'opdracht' aan hun bron zijn gekoppeld. Daarbij zijn enkele bronvermeldingen aangevuld of scherper gemaakt. Dat
sluit een fout in een bronvermelding niet helemaal uit.

**Onafhankelijke controle (18 en 19-12-2026).** Vóór het vastleggen in de repository is dit document nagelopen
door een andere controleur dan de schrijver. Een eerste controleronde op 18-12-2026 werd onderbroken. Een tweede
ronde op 19-12-2026 heeft de wijzigingen uit die eerste ronde één voor één nagelopen en het hele document opnieuw
gecontroleerd, met eigen scripts. De tabel geeft wat in die tweede ronde is gecontroleerd. Die scripts delen de
citaten anders in dan de scripts van de schrijver hierboven; daardoor verschillen de aantallen per groep.

| Controle | Uitkomst |
| --- | --- |
| De zeven pagina's op 19-12-2026 opnieuw rechtstreeks uit Notion gelezen | Byte voor byte gelijk aan de kopie van 17-12-2026 en aan de kopie waarmee dit document is geschreven; geen pagina afgekapt |
| Elk citaat opnieuw gezocht: in Notion, en bij 'Opdracht' in het opdrachtbestand | 806 citaatdelen, alle gevonden. Bij 697 staat de genoemde bron in dezelfde tabelrij of alinea, bij 106 in de kop of de inleiding van de tabel; de laatste 3 zijn met de hand bekeken. Elke bronvermelding wijst naar een sectie waarin het citaat staat |
| De tabellen met vaste tekst | VS01–VS10 (beide kolommen), CV-01–CV-12 (regel en type) en QA-NEW01–06 zijn teken voor teken gelijk aan Notion, in dezelfde volgorde. Dat geldt ook voor de veldenlijsten: het manifest (28 velden), de doorgeeflijst van VF§L5 (13), CoverBrief (16), CoverAttempt (10), de bevinding bij de kaft (9) en de bevinding (11) |
| Het voorbeeldbestand met de promptteksten | De 15 tekstblokken (A, B01–B11, E, F en G) zijn gelijk aan Notion; bij blok F na het weglaten van de drie schuine strepen die Notion daar vóór een liggend streepje (_) zet. De 15 hashes en de aantallen tekens zijn nagerekend. De stukken van deel D geven aaneengeplakt precies de template van deel A. Alleen deel H van dat bestand is aangevuld |
| Rekensommen | De millimeters (6.2; deel 11, punt 5), de pixels en de ppi (10.2 en 10.8), de uitsnede bij 2:1 en bij 16:9 (10.2 en 10.8), het rekenvoorbeeld (8.9) en de kosten (10.5) kloppen |
| Interne verwijzingen | Alle verwijzingen naar de 23 punten van deel 11, de 14 gevallen van 9.6, de 16 nummers van 12.1 en de delen 1.1 t/m 12.4 bestaan en wijzen naar het juiste onderwerp |
| Privacy | Geen naam van een echt persoon (ook niet de voornaam van de eigenaar), geen e-mailadres, geen webadres of domeinnaam, geen sleutel |
| Feiten uit de repository | 10.7 klopt met `src/kinderboek/engine/printspec.py`. De audit (regels E11 en E12) bevestigt dat de masterbestanden ontbreken. De specificatie over intake en personalisatie noemt een foto alleen als latere, optionele route. De lengteprofielen zijn ook in de specificatie over verhaal en redactie VOORLOPIG |
| Deel 10.8 naast de specificatie over externe diensten gelegd, zoals die op 19-12-2026 in de werkmap stond (laatst gewijzigd op 18-12-2026) | Alle overgenomen regels staan daar zo. Ze zijn niet nagelopen tegen de documentatie van de leveranciers zelf |

Wat bij de controle is verbeterd (beide rondes samen):

- **Een fout over full-art (3.3; deel 11, punt 9).** Er stond dat Notion full-art alleen samen met woordloos
  noemt. De Master noemt full-art zonder iets over tekst te zeggen; alleen VF§LA koppelt het aan woordloos.
- **Statuslabels.** De regel 'Langere tekst alleen bij aantoonbaar redactioneel doel' staat in het voorlopige
  voorstel van M§C en is nu VOORLOPIG (6.6). De regel dat de eerste dialoog niet op elke spread groter wordt, is
  nu VASTGESTELD als regel, net als de rij over de uitlijning, die uit dezelfde alinea van VF§L4 komt; hoeveel
  groter staat niet in Notion (6.3). `output_ratio` staat in de doorgeeflijst van VF§L5 en is dus geen
  voorstel; een veldnaam die alleen in het manifest staat wel (3.2). Bij `spread_index` staat nu dat de
  betekenis is afgeleid (3.2).
- **Het ornament (3.5).** De regels over plek en uitvoering gaan in Notion over de bladertak; dat ze voor elk
  accent gelden, staat nu als AFGELEID. De regel over een familie van accenten is aangevuld en duidelijker
  verwoord.
- **De uitkomst per poort (8.5 en 8.7).** Bij QA-NEW03 sprak de tekst zichzelf tegen. Bij VS04, VS05, VS06 en
  VS10 ontbrak wat er gebeurt bij een minder ernstige afwijking. Bij VS05 stond te stellig dat tekst over een
  gezicht altijd blokkeert. Bij VS06 staat nu dat tekst buiten de veilige marge van het drukbestand altijd
  blokkeert (een mislukte technische controle) en dat een smallere marge daarbinnen afkeur is. Bij VS08 staat nu
  het voorstel voor de resolutie uit deel 11, punt 4 (onder 150 ppi blokkeren, tussen 150 en 300 ppi
  waarschuwen). Een afwijkende beeldverhouding blokkeert overal (deel 11, punt 3). Bij VS03 staat nu ook wat de
  projecthub zegt.
- **Voorstellen gescheiden van Notion.** Dat er een vaste waarde komt als er niets in te vullen is, staat nu als
  VOORSTEL (5.4). Dat bijsnijden een voorstel is en geen besluit (leeswijzer; 12.1, nr 16).
- **Aangevuld.** Wat er in een invulveld komt als er niets in te vullen is, ook bij de eerste spread (deel 11,
  punt 8). De rolnamen en de schrijfwijze van de referentielijst in de prompt (deel 11, punt 18). Dat de compiler
  bij dezelfde invoer dezelfde hash geeft (5.4). Welke poorten in stap 9 terugkomen (2.1). Wat 'ja' en 'nee'
  betekenen in de tabel van de kaft (7.5).
- **Preciezer gemaakt.** Het beeld `IMG_8950.webp` (4.4), het verschil tussen de twee lijsten voor bevindingen
  (8.8), over welke bestanden de maat van 2816 × 1408 pixels gaat (10.2), wat de specificatie over externe
  diensten wel en niet bevestigt, en hoe de 170 en 120 ppi van een eigen maat van 2:1 zijn gerekend (10.8).

Samenhang met de andere specificaties. Dit document is op 18-12-2026 naast de specificatie over externe diensten
en die over intake en personalisatie gelegd, zoals ze toen in `docs/specs/` stonden. Vier punten raakten dit
document en zijn verwerkt: 2:1 zit niet bij de vaste verhoudingen van het beeldmodel (10.8; deel 11, punt 3 en
4), het aantal referenties voor personages is begrensd (punt 18), het beoordelende model ziet een verkleind beeld
(punt 20), en een foto is in de vragenlijst alleen een latere, optionele route (4.2). Op 19-12-2026 zijn die
vier punten opnieuw nagelopen; ze kloppen nog. Die specificaties kunnen daarna nog zijn gewijzigd.

### 12.4 Wat niet gecontroleerd kon worden

- **De beelden.** Geen van de genoemde bestanden is beschikbaar. Pixelmaten, kleurmodus en wat erop staat, komen
  uit de beschrijving in Notion.
- **Het beeldmodel.** Er is geen model aangeroepen. Welke verhoudingen, maten en aantallen referenties het
  gekozen model aankan, staat niet in Notion en is hier niet onderzocht. Wat de specificatie over externe
  diensten daarover vond, staat in 10.8. Dat is naast die specificatie gelegd, niet naast de documentatie van
  de leveranciers. Of een model op een doek van 16:9 een bruikbare spread van 2:1 schildert, met de ivoren zone
  op de goede plek, heeft niemand geprobeerd.
- **De drukker.** De maten in de repository komen uit een besloten portal en wachten op bevestiging door een
  mens. Ze zijn hier niet nagelezen.
- **De kwaliteit.** Notion bevat geen gemeten detectiescores, geen proefdruk en geen test met de volledige
  keten. Alles in dit document over kwaliteit is een eis of een voorstel, geen bewezen resultaat.
- **Notion zelf.** Alle zeven pagina's staan in Notion als niet geverifieerd, en Notion zegt over de technische
  stand van de repository dat die "not independently repo-verified" is (M§H).

