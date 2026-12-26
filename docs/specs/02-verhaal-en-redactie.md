# Specificatie 02 — Verhaal en redactie

Hoe een verhaal ontstaat, hoe het redactioneel wordt beoordeeld en herzien, en wanneer de tekst vastligt. Met
de zes redactionele criteria, de themavervangingstest, de lengteprofielen per leeftijd, de regels voor het
manuscript en de zes voorbeeldteksten uit Notion, vastgelegd als uitvoerbare specificatie voor de
productie-engine.

- **Soort document:** specificatie. De bron is Notion (alleen gelezen). Dit is geen ontwerp van code en geen
  bewijs dat iets werkt. Voor dit document is geen code gewijzigd en geen taalmodel aangeroepen.
- **Gelezen op:** 18-12-2026, rechtstreeks uit Notion (alleen lezen, niets gewijzigd).
- **Voor wie:** de ontwerpers en bouwers van de verhaalmodule, de redactionele beoordeling en de opmaak, en de
  onafhankelijke controleur die dit document tegen de bron legt.
- **Hoort erbij:** zes bestanden in `docs/specs/voorbeelden/` met de letterlijke tekst van de zes
  voorbeeldmanuscripten (hoofdstuk 9).

**Inhoud**

| Hoofdstuk | Wat staat er |
| --- | --- |
| 0. Leeswijzer | Hoe je ziet wat uit Notion komt en wat een voorstel is; afkortingen; het document in het kort. |
| 1. Bronnen en status | Welke pagina's zijn gelezen, wanneer ze voor het laatst zijn bewerkt, en wat nu geldt. |
| 2. De verhaalpijplijn | De zes stappen van idee tot vastgelegd manuscript; wie wat mag en niet mag. |
| 3. De redactionele criteria | De harde randvoorwaarden, de zes criteria, en hoe er wordt geoordeeld (zonder cijfers). |
| 4. De themavervangingstest | De precieze omschrijving en hoe je de test toepast. |
| 5. Leeftijds- en lengteprofielen | Streefwaarden voor spreads en woorden per leeftijd, de telregel, en welke uitspraak geldt. |
| 6. Manuscriptstructuur en -integriteit | Spreads, alinea's, titel, tekst buiten het verhaal, 'exact' en 'vastgelegd', versies. |
| 7. Taal- en inhoudsregels | Voorleestaal, humor, gevoelens, wat niet mag, onbekend geslacht, gezinsvormen, uitsluitingen. |
| 8. Revisieregels | Hoeveel rondes, wat wordt vastgelegd, en wanneer de engine stopt en een mens vraagt. |
| 9. De voorbeeldmanuscripten | De zes teksten uit Notion: status, opbouw, en waarvoor ze als toets dienen. |
| 10. Gaten en open vragen | Wat de code nodig heeft en Notion niet vastlegt, met een omkeerbaar voorstel per gat. |
| 11. Verantwoording | Wat is nagelopen, waar bronnen verschillen, wat niet na te gaan was, en wat de onafhankelijke controle heeft veranderd. |

---

## 0. Leeswijzer

### 0.1 Drie soorten uitspraken

In dit document staat steeds bij een uitspraak wat het is.

| Soort | Betekenis |
| --- | --- |
| Uit Notion | Wat in Notion staat, met de plek erbij, bijvoorbeeld (M§C). Krijgt een van de drie statuslabels hieronder. |
| AFGELEID | Een gevolgtrekking van deze specificatie uit wat in Notion staat. Staat niet letterlijk in Notion. |
| VOORSTEL | Een voorstel van deze specificatie waar Notion niets zegt. Altijd omkeerbaar; de eigenaar beslist. |

Waar Notion niets zegt, staat er: niet in Notion. Er is dan niets bijverzonnen.

Alle sleutels in `code-opmaak` (zoals `story_spreads`) en alle nummers `VR-…` en `H1`–`H5` zijn een VOORSTEL.
Notion bevat geen enkele machinesleutel voor het verhaal. De nummers 1 tot en met 6 van de criteria komen wel
uit Notion.

### 0.2 Statuslabels

| Label | Betekenis |
| --- | --- |
| VASTGESTELD | Een uitdrukkelijke eis of een uitdrukkelijk besluit. |
| VOORLOPIG | Een voorlopige werkstandaard: zo werken we nu, het kan nog veranderen. |
| HYPOTHESE | Een voorstel, iets onbewezens of iets historisch. |

Een label zegt hoe vast een afspraak is. Het zegt niet dat iets werkt. Ook een vastgestelde eis is nog nergens
met kinderen of ouders getoetst (zie 1.4).

### 0.3 Citaten

- Tekst tussen rechte dubbele aanhalingstekens is letterlijk overgenomen uit Notion, of uit de opdracht van de
  eigenaar als dat erbij staat. Elk citaat in dit document is met een hulpprogramma tegen de gelezen tekst
  gelegd (zie 11.1).
- `[…]` betekent dat er een stuk is weggelaten.
- Waar in Notion de voornaam van de eigenaar staat, staat hier `[de eigenaar]`.
- Tussen rechte enkele aanhalingstekens staan titels en eigen woorden van deze specificatie. Dat zijn geen
  citaten.
- De verhaalteksten in Notion gebruiken zelf gekrulde enkele aanhalingstekens voor wat iemand zegt, zoals in
  "‘Ik wilde mama.’". Die tekens horen bij de tekst.

### 0.4 Verwijzingen naar plekken in de bronnen

| Verwijzing | Plek |
| --- | --- |
| M, inleiding; M§A t/m M§I | De Master: het openingsblok en de secties A t/m I (A bronregister, B product en redactie, C woordenaantal en ritme, D visuele merkstandaard, E referenties en experimenten, F promptbron en prompttemplate, G bronmanuscripten, H kwaliteitspoorten, I hervatprotocol) |
| EF§16-12 | Editorial Framework, 'Aanvulling 16 december — Tekstlengte en manuscriptintegriteit' |
| EF§Status, EF§3.1, EF§RUB, EF§3.2, EF§3.3 | Editorial Framework, 13 december 2026: 'Status', '3.1 — Gerichte bronnencheck (uitgevoerd)', 'Voorlopige rubric', '3.2 — Eerste schrijfexperiment: Sophie', '3.3 — Hervatpunt en beoordeling (nog open)' |
| EF§R01, EF§S02, EF§R02 | Editorial Framework: 'Editorial Review 01: Sophie', 'Schrijfexperiment 02 — Noah', 'Editorial Review 02: Noah' |
| EF§S02C, EF§R02C | Editorial Framework: 'Hertest 02C — Noah en de kleinste coureur' en 'Editorial Review — Hertest 02C' |
| EF§S03, EF§R03 | Editorial Framework: 'Schrijfexperiment 03 — Mila, nieuw fictief contrastprofiel' en 'Editorial Review 03 — Mila' |
| EF§V1·status, EF§V1·schrijfopdracht, EF§V1·sturing, EF§V1·controle, EF§V1·overdracht | Editorial Framework, 'Editorial Framework V1.0 — voorlopige werkstandaard', de vijf onderdelen: 'Status en bewijsgrenzen', 'Compacte schrijfopdracht — werkbasis, nog geen definitieve API-prompt', 'Drie niveaus van sturing', 'Redactionele kwaliteitscontrole', 'Overdracht en volgende stap' |
| BP§16-12, BP§ARCH, BP§QC | Blueprint: 'Aanvulling 16 december', 'Actuele architectuur — geconsolideerd ontwerpvoorstel (13 december 2026)' en daarbinnen 'Kwaliteitscontrole en verbetercyclus — expliciete eis van [de eigenaar]' |
| BP§H3 t/m BP§H7 | Blueprint, de historische paragrafen: 3 editorial evidence, 4 editorial standard V1, 5 workflow en contracts, 6 visual consistency, 7 quality gates en pilot |
| HUB§16-12, HUB§F3, HUB§KL | Projecthub: 'LEES EERST — Actueel hervatpunt 16 december 2026 (leidend)', 'Actuele projectstatus — Fase 3 voorlopig afgerond (13 december 2026)', 'Kwaliteits- en leerprincipes' |
| PL§V0.2, PL§audit, PL§aanvulling, PL§fase3, PL§log, PL§vijf, PL§pilot, PL§acceptatie | Personalization Logic: 'Personalization Logic V0.2 — geconsolideerde werkbasis', 'Regel-audit PL-01–13 — contrasten (handmatig)', 'Aanvulling — creatieve vrijheid en overdracht naar fase 3', 'Voorgestelde aanpak fase 3 — Editorial Framework', 'Feedbacklog (template, nog geen records)', 'Vijf profielen en acceptatie', 'Kwaliteitsdoel eerste 10–20 betaalde orders', 'Voorgestelde acceptatiecriteria' |
| PL§brief-Sophie, PL§brief-Noah, PL§brief-Emma, PL§brief-Lucas, PL§brief-Levi, PL§Noah, PL§kandidaat | Personalization Logic: de Story Briefs V0.1 van de vijf profielen, 'Feedback en research' bij Noah, en 'Nieuwe kandidaatregels' (PL-11 t/m PL-13) |
| PL§iteratie5 | Personalization Logic, 'Sophie — iteratie 5: creatieve integratie van interesses (13 december 2026)'. Dit is een ouder werkblok van die pagina. Andere oudere blokken staan er met hun kop bij, bijvoorbeeld (PL, 'Sophie — iteratie 6') |
| VL§V1.1, VL§inputbeleid, VL§regressie, VL§T05, VL§V1 | Vragenlijst: 'V1.1 — kandidaatvragenlijst na vijf interne gevallen' (Q1 t/m Q18 zijn de vraaggroepen), 'V1.1 — inputbeleid voor ontbrekende en vage informatie', 'Handmatige regressiecheck tegen de vijf gevallen', 'Test 05 — Lucas', en de historische 'V1 — Evidence-informed questionnaire' |
| VF§LA, VF§L, VF§L4, VF§L5, VF§L6, VF§L7, VF§AS | Visual Framework: 'LEIDENDE AANVULLING […] (16 december 2026)', het leidende blok 'Visual & Spread Layout Standard V1.0' met de paragrafen 4 (spread layout), 5 (promptarchitectuur), 6 (integratie en QA) en 7 (eerstvolgende tests), en 'Actuele stijlkeuze — 16 december 2026' (voor de stijl vervangen door VF§L) |
| VF§4.5D, VF§4.5E, VF§4.5F, VF§H4.4 | Visual Framework: '4.5 — Cover Design Framework V0.1', onderdelen D (regels CV-01 t/m CV-12), E (integratie) en F (rubric); en het historische blok '4.4 — Consistentietest 03' |
| PI§Productkaders | Project Instructions, 'Productkaders' |
| Opdracht | `docs/OPDRACHT-AUTONOME-PRODUCTIE-ENGINE.md` in deze repository: de opdracht van de eigenaar van 18-12-2026. Dit is geen Notion; het staat er steeds bij |
| CLAUDE.md | De werkafspraken in deze repository. Geen Notion |

Historische blokken (BP§H, VL§V1, VF§H) tellen als HYPOTHESE, tenzij een leidend blok hetzelfde opnieuw vastlegt.

HUB§F3 en HUB§KL zijn oudere blokken van 13 december. Ze staan in de projecthub onder het leidende blok van 16
december, dat de "eerdere hervatpunten hieronder" historisch noemt (HUB§16-12). Of dat ook voor deze twee
blokken geldt, zegt de projecthub niet uitdrukkelijk. Dit document gebruikt ze daarom alleen samen met een
geldende bron die hetzelfde zegt, en noemt die erbij: bij HUB§KL de opdracht (Opdracht, 7 en 12) en de geldende
architectuur (BP§ARCH, BP§QC); bij HUB§F3 het Editorial Framework V1.0 (EF§V1·overdracht).

De andere drie specificaties heten hier kortweg specificatie 01 (`docs/specs/01-intake-en-personalisatie.md`),
specificatie 03 (`docs/specs/03-beeld-qa-en-opmaak.md`) en specificatie 04
(`docs/specs/04-externe-diensten.md`). Hun nummers (`WR-…`, `GAP-…`, `IV-…`, 'Punt …') zijn voorstellen van
die documenten. Ze zijn gelezen op 18-12-2026 en kunnen daarna zijn gewijzigd; bij een verschil geldt wat daar
staat voor hun eigen onderwerp, en wat hier staat voor het verhaal en de redactie.

### 0.5 Woorden

| Woord | Betekenis in dit document |
| --- | --- |
| Story Brief | De redactionele opdracht voor één boek, afgeleid uit de vragenlijst. Zie specificatie 01, hoofdstuk 5. |
| Verhaalspread | Twee pagina's naast elkaar die samen één moment van het verhaal vormen. Notion telt verhaalspreads, niet de pagina's van het gedrukte boek. |
| Manuscript | De hele verhaaltekst van één boek: een titel en een rij verhaalspreads met hun alinea's. |
| Manuscriptversie | Eén vaste toestand van het manuscript. Een wijziging maakt altijd een nieuwe versie. |
| Vastgelegd manuscript | De ene manuscriptversie die de redactionele controle heeft doorstaan en waar alle volgende stappen naar verwijzen (zie 6.8). |
| Schrijver | De aanroep van een taalmodel die schrijft, met eigen instructies. |
| Beoordelaar | Een aparte aanroep van een taalmodel die beoordeelt, met eigen instructies. Verandert zelf geen tekst. |
| Bevinding | Eén vastgelegde opmerking van de beoordelaar: welk criterium, welke passage, wat er mis is, hoe ernstig. |
| Blokkade | De zwaarste soort bevinding: een harde fout. Het manuscript mag zo niet verder. |

### 0.6 Privacy

De eigenaar heet in dit document altijd 'de eigenaar'. De verzonnen kinderen staan er met hun naam (Sophie,
Noah, Mila, Emma, Lucas, Levi); hun familieleden alleen met hun rol (mama, papa, mami, opa, oma). Notion geeft
bij het profiel van Levi voornamen voor familieleden; die zijn hier weggelaten. Huisdieren en knuffels zijn
verzonnen verhaalelementen en houden hun naam (hond Bo, knuffel Dikkie). Namen van schrijvers van aangehaalde
bronnen zijn weggelaten; bronnen staan er met de naam van de uitgever of de organisatie.

### 0.7 In het kort

1. Een verhaal komt in zes stappen tot stand: een idee uit de Story Brief, een manuscript, een onafhankelijke
   beoordeling, een gerichte revisie, een volledige herbeoordeling, en het vastleggen van één versie. De zes
   stappen staan in de opdracht van de eigenaar. Notion beschrijft dezelfde gang, maar dan met de hand gedaan.
2. Schrijver en beoordelaar zijn gescheiden. De beoordelaar verandert nooit zelf tekst en vertrouwt niet op
   wat de schrijver van zijn eigen werk vindt.
3. Eerst komen de harde randvoorwaarden: de juiste gegevens, geen ongevraagde onthulling, de grenzen van de
   ouder, en niets verzonnen als feit. Eén fout daarin houdt het manuscript tegen.
4. Daarna zes criteria: leesplezier, nieuwsgierigheid, samenhang en thematische functie, voorleeskwaliteit,
   natuurlijke personalisatie, en emotionele en ontwikkelingsgeloofwaardigheid. Er zijn geen cijfers, geen
   totaalscore en geen drempel. Wel hoort bij elk oordeel een concrete passage en een ernst: blokkade,
   wezenlijke tekortkoming of kleine verbetering.
5. De themavervangingstest: vervang in gedachten het thema (de baby) door iets anders. Blijft het verhaal
   vrijwel hetzelfde, dan is het thema waarschijnlijk alleen decor. Het is een hulpmiddel, geen automatische
   afkeur.
6. Voor de lengte zijn er streefgebieden per leeftijd: 2 jaar 150–250 woorden in 6–8 spreads, 3 jaar 200–320
   in 8–10, en 4–5 jaar 280–480 in 8–10. Het zijn instelbare richtwaarden, geen normen. "Meer woorden is geen
   kwaliteitsmaat." (M§C).
7. Een manuscript bestaat uit verhaalspreads. De alinea-indeling hoort bij de tekst. Een spread zonder tekst
   mag, als bewuste keuze.
8. De gedrukte tekst is letter voor letter het vastgelegde manuscript. Het beeldmodel schrijft nooit
   verhaaltekst. Past de tekst niet, dan volgt een redactionele revisie; de opmaak kort nooit zelf in.
9. Wijzigen kan alleen als nieuwe versie, met de reden erbij. De oude versie blijft bewaard.
10. Notion bevat zes complete teksten: vier voorlopig geaccepteerd (Sophie A en B, Noah C, Mila) en twee
    afgekeurd (Noah A en B). Ze staan letterlijk in zes bestanden en dienen als vaste toetsgevallen.
11. Niets hiervan is met kinderen of ouders getest. In de code bestaat nog geen verhaalmodule.
12. Waar Notion niets zegt, staat in hoofdstuk 10 een voorstel. De eigenaar beslist daarover.

### 0.8 Wat werkt, wat is gesimuleerd en wat is onbewezen

De eigenaar vraagt dit onderscheid steeds te maken: "Onderscheid voortdurend aantoonbaar werkende
functionaliteit, gesimuleerde functionaliteit en nog onbewezen productkwaliteit." (Opdracht, aanvullende
randvoorwaarden).

| Soort | Wat er in dit document onder valt |
| --- | --- |
| Aantoonbaar werkend | Alleen wat voor dit document zelf is uitgevoerd: de telregel geeft precies de getallen van de Master; de zes voorbeeldbestanden zijn teruggelezen en kloppen teken voor teken met Notion; de bestaande opmaak (`engine/typeset.py`) laat die teksten ongemoeid en het ingebouwde lettertype kan alle tekens drukken (zie 11.1). In de repository bestaan verder: verhaaltekst per scène met versies, opmaak en PDF. |
| Gesimuleerd | Niets. Voor dit document is geen model aangeroepen en geen antwoord nagebootst. |
| Onbewezen | Alles wat over kwaliteit gaat: dat een taalmodel volgens deze regels een goed verhaal schrijft; dat een beoordelaar de fouten vindt die een mens vindt; dat de lengteprofielen bij de leeftijd passen; dat kinderen en ouders de verhalen prettig vinden. Notion zegt dit zelf ook (zie 1.4). |

Een verhaalmodule bestaat nog niet in de code. Alles in dit document is een beschrijving van wat gebouwd moet
worden, niet van wat er is. Notion zegt hetzelfde over zichzelf: "Notion is ontwerp/documentatie, niet bewijs
dat code werkt." (M§A).

---

## 1. Bronnen en status

### 1.1 Gelezen pagina's

Alle pagina's zijn op 18-12-2026 rechtstreeks uit Notion gelezen (alleen lezen, niets gewijzigd).

| Afkorting | Notion-pagina (titel) | Pagina-id | Laatst bewerkt (UTC) | Actueel inhoudslabel in de pagina | Gebruikt voor |
| --- | --- | --- | --- | --- | --- |
| EF | 07 — Editorial Framework \| V0.1 & eerste schrijfexperiment | `43511982eef48161a4ecde30d017f78c` | 2026-12-16T11:01:29.795Z | De titel zegt 'V0.1 & eerste schrijfexperiment', maar de inhoud is nieuwer: 'Aanvulling 16 december — Tekstlengte en manuscriptintegriteit' (bovenaan) en 'Editorial Framework V1.0 — voorlopige werkstandaard' (13 december 2026, onderaan). Daartussen: 'Voorlopige rubric', drie schrijfexperimenten en vier beoordelingen | Hoofdbron: de criteria, de themavervangingstest, de schrijfopdracht, alle zes teksten en hun beoordelingen |
| M | 00 — LEES EERST \| Dear Chapter — Master Production Standard & Handover V1.1 | `43811982eef48172a7dafa7e7cc4ab12` | 2026-12-16T11:00:59.447Z | 'Actuele overdracht — 16 december 2026'; 'Kandidaat redactionele lengteprofielen V0.1'; prompttemplate 'V1.1' | Leidend. Sectie B (redactie), C (lengte en telling), F (exacte tekst), G (bronmanuscripten), H (poorten) |
| BP | 03 — AI Book Production System \| Technical & Editorial Blueprint V1 | `43511982eef481f698a8e2b6bb4336af` | 2026-12-16T11:01:31.527Z | 'Aanvulling 16 december' en 'Actuele architectuur — geconsolideerd ontwerpvoorstel (13 december 2026)' gelden; de rest noemt de pagina zelf historisch | Modules, kwaliteitscontrole en verbetercyclus; historisch: rollen, oude rubric, oude lengtes |
| HUB | Children's Books — Product Development | `43411982eef48188a0a5c425de278753` | 2026-12-16T11:01:26.033Z | 'LEES EERST — Actueel hervatpunt 16 december 2026 (leidend)'. Dat blok verwijst naar de Master en zegt: "eerdere hervatpunten hieronder zijn historisch" (HUB§16-12). Het oudere hervatpunt van 13 december zegt: "Historische voorstellen hieronder zijn niet bindend." (HUB, 'LEES EERST — Actueel hervatpunt (13 december 2026)'). Onder het blok van 16 december staan blokken van 14 en 13 december en blokken zonder datum | Stand van fase 3 (HUB§F3) en principes voor onafhankelijke rollen en leren van feedback (HUB§KL). Beide zijn blokken van 13 december (zie 0.4) |
| PL | 06 — Personalization Logic \| Working Draft V0.1 | `43511982eef481969203e472e0e6cc07` | 2026-12-13T18:27:30.819Z | De titel zegt 'Working Draft V0.1'; de inhoud is 'Personalization Logic V0.2 — geconsolideerde werkbasis' | PL-regels waar de criteria op steunen, Story Briefs, afkeurcriteria, creatieve vrijheid |
| VL | 04 — Personalization Questionnaire \| Working Draft V0.2 | `43511982eef481a5a4abf0894d90e3f8` | 2026-12-14T17:33:56.372Z | De titel zegt 'Working Draft V0.2'; de inhoud is 'V1.1 — kandidaatvragenlijst na vijf interne gevallen' | Alleen: aanspreekvormen, geslacht van de baby, gezinsrollen, uitsluitingen, inputbeleid |
| VF | 08 — Visual Framework \| Working Draft V0.1 | `43511982eef48123907fdc0ed50eb7e6` | 2026-12-16T11:01:27.807Z | 'LEIDENDE AANVULLING […] (16 december 2026)' en 'LEIDEND — Visual & Spread Layout Standard V1.0'; 'Cover Design Framework V0.1' | Alleen: exacte tekst in opmaak en prompt, tekstloze spread, titel op de kaft |
| PI | 00 — Project Instructions \| Gefaseerd leren & ontwikkelen | `43511982eef481b8853add6ced258c94` | 2026-12-13T20:39:05.474Z | 'Productkaders' | Alleen: de productkaders |

Niet Notion, wel gebruikt: de opdracht van de eigenaar (`docs/OPDRACHT-AUTONOME-PRODUCTIE-ENGINE.md`, 18-12-2026)
en de werkafspraken in `CLAUDE.md`.

Controle bij het lezen:

- De tekst van de pagina's EF, M, BP, HUB, PL, VL en VF is teken voor teken gelijk aan de kopie van 17-12-2026.
  Sinds 16-12-2026 is er in Notion dus niets aan deze pagina's veranderd. Van PI was er geen eerdere kopie.
- Geen enkele pagina kwam afgekapt binnen. Notion markeert ze allemaal als niet geverifieerd ('unverified').
- Notion geeft bij twee pagina's naast 'laatst bewerkt' een iets later moment voor de opgehaalde inhoud: bij de
  Master 2026-12-16T11:00:59.523Z en bij de projecthub 2026-12-16T12:04:38.021Z. De tabel toont 'laatst
  bewerkt'.
- De pagina's bevatten tekst, geen afbeeldingen of bijlagen. De verhaalteksten staan volledig als tekst in EF.

### 1.2 Welke tekst geldt

1. De Master is leidend: "Waar dit document een expliciet nieuw besluit bevat, prevaleert dat boven oudere
   tegenstrijdige voorstellen." (M, inleiding).
2. Het nieuwste inhoudslabel in een pagina wint van de paginatitel. Het Editorial Framework heet in de titel
   nog 'V0.1', maar bevat V1.0 en een aanvulling van 16 december.
3. De Master verwijst voor de redactie terug naar het Editorial Framework. Het bronregister noemt die pagina de
   bron voor "Oorspronkelijke manuscripten, afgekeurde voorbeelden, zes kwaliteitscriteria" (M§A). En:
   "Lees originele regels, niet uitsluitend deze samenvatting." (M§A).
4. De aanvulling van 16 december in het Editorial Framework verwijst op haar beurt naar de Master: "Zie
   Handover voor tellingen, bronlinks, beperkingen en testprotocol." (EF§16-12). Voor lengte en telling is de
   Master dus de bron.
5. In de Blueprint gelden de aanvulling van 16 december en het blok van 13 december: "Dit blok heeft voorrang
   boven de historische blauwdruk hieronder." (BP§ARCH). Over de rest: "oudere agenttelling, vaste
   scoregrenzen, kosten en promptarchitectuur zijn niet bindend." (BP§ARCH).
6. De opdracht van de eigenaar is geen Notion. Zij noemt Notion "de bestaande Notion-documentatie als
   inhoudelijke bron" (Opdracht, 2) en voegt zelf eisen toe, zoals de zes stappen van de verhaalproductie. Waar
   de opdracht en Notion elkaar raken, staan ze in dit document naast elkaar. De opdracht noemt de
   Notion-documenten "de relevante vastgestelde specificaties" (Opdracht, 2) en rekent daar ook 'Editorial
   Framework V1.0' toe. Notion zelf noemt V1.0 een voorlopige werkstandaard. Dit document houdt daarom per
   onderdeel het label aan dat Notion er zelf aan geeft (zie 1.3). De opdracht maakt een voorlopige standaard
   wel tot de standaard waarmee nu gebouwd wordt, niet tot iets wat bewezen is.
7. De Master noemt zichzelf een werkstandaard: "Dit is een geconsolideerde werkstandaard, geen garantie op
   foutloze generatie of gevalideerde productie." (M, inleiding).

Er is één echte spanning tussen bronnen gevonden (menselijke goedkeuring bij elke tekstwijziging tegenover de
route zonder mens tot aan de beoordeling van het boek, zie 2.5) en één schijnbare (geen vast woordenaantal
tegenover streefgebieden, zie 5.4). Alle verschillen staan bij elkaar in 11.2.

### 1.3 Status van de onderdelen

| Onderdeel | Wat Notion ervan zegt | Label |
| --- | --- | --- |
| De zes redactionele criteria als lijst | "Zes rubriccriteria: leesplezier, nieuwsgierigheid, samenhang/thematische functie, voorleeskwaliteit, natuurlijke personalisatie, emotionele geloofwaardigheid." (M§B, onder de kop 'Product en redactie (behouden)'). De opdracht: "Gebruik de zes bestaande redactionele criteria" (Opdracht, 7) | VASTGESTELD |
| De uitwerking van de criteria (omschrijving per criterium, de drie soorten ernst) | De omschrijvingen staan onder 'Voorlopige rubric' (EF§RUB). De ernst staat in 'Editorial Framework V1.0 — voorlopige werkstandaard': "V1.0 is een werkversie, geen definitief productiebewijs." (EF§V1·status) | VOORLOPIG |
| De harde randvoorwaarden (juiste gegevens, geen ongevraagde onthulling, grenzen van de ouder, geen onbevestigd feit als feit) | Op meerdere plekken uitdrukkelijk hard genoemd (EF§RUB, EF§V1·sturing, M§H, PL§V0.2); zie 3.2 | VASTGESTELD |
| Geen totaalscore, geen numerieke drempel | "Beoordeel concreet op passages, geen verzonnen totaalscore of numerieke drempel." (EF§V1·sturing); "No arbitrary universal score threshold." (M§H) | VASTGESTELD |
| De themavervangingstest | "themavervangingstest behouden als voorlopige redactionele heuristiek, niet als harde afkeurregel of verplicht babythema op elke pagina" (EF§R02C). De opdracht eist dat de test wordt uitgevoerd: "Voer ook de themavervangingstest uit." (Opdracht, 7) | VOORLOPIG (hulpmiddel); het uitvoeren is een eis van de opdracht |
| De compacte schrijfopdracht | De kop zegt het zelf: 'Compacte schrijfopdracht — werkbasis, nog geen definitieve API-prompt' | VOORLOPIG |
| De optionele technieken | "Alleen gebruiken als passend, niet verplicht." (EF§V1·sturing) | VOORLOPIG; uitdrukkelijk nooit verplicht |
| De lengteprofielen per leeftijd | "Kandidaat redactionele lengteprofielen V0.1 (eigen voorstel, niet vastgesteld wetenschappelijk optimum; [de eigenaar] vraagt dit vast te stellen, verdere pilot nodig)" (M§C). De opdracht maakt ze tot werkwaarden: "Gebruik de bestaande leeftijdsprofielen als configureerbare streefwaarden, niet als blind toegepaste harde normen." (Opdracht, 7) | VOORLOPIG |
| De telregel voor woorden | Staat als meetmethode in de Master (M§C); zie 5.3 | VOORLOPIG (meetmethode bij een voorlopig voorstel) |
| Manuscriptintegriteit: versies blijven bewaard, tekst wijzigt alleen als aparte revisie, het beeldmodel schrijft geen tekst, de gedrukte tekst is exact | "Houd manuscriptversies intact; wijzig tekst alleen als aparte redactionele revisie, met reden en menselijke goedkeuring. Beeldmodel schrijft nooit zelfstandig verhaaltekst." (M§B); een gewijzigd manuscript is een harde fout (M§H) | VASTGESTELD |
| Een spread zonder tekst mag | "Een tekstloze spread kan als narratief gemotiveerde keuze." (EF§16-12); "Variatie per spread en optioneel woordloze full-art spreads." (VF§LA). De Master noemt full-art (de hele spread beeld) een keuze: "Full-art spread is expliciet optioneel layouttype, alleen bij bewuste narratieve keuze." (M§D); over tekst zegt die zin niets | VASTGESTELD dat het mag, als bewuste keuze. De voorwaarden uit sectie C van de Master zijn VOORLOPIG (zie 6.3) |
| Sophie A en Noah C als bronmanuscript voor de twee voorbeeldboeken | Sectie G van de Master heet "Approved source manuscripts (unchanged) and next prompt briefs" (M§G) | VASTGESTELD als bron; de kwaliteit van de tekst is VOORLOPIG |
| Sophie B en Mila | "Vier voorlopig geaccepteerd (Sophie A/B, Noah C, Mila), twee afgekeurd (Noah A/B)." (EF§V1·status) | VOORLOPIG |
| Noah A en Noah B | Afgekeurd door de eigenaar op 13 december 2026 (EF§R02); bewaard als voorbeeld: "Noahs oorspronkelijke testteksten ongewijzigd behouden." (EF§R02) | Afgekeurd; negatieve voorbeelden |
| Vrije of modulaire schrijfmethode | "Geen methodewinnaar voor vrij/modulair." (EF§V1·status) | HYPOTHESE (beide open) |
| Voorleesinteractie (PL-12) en modulaire functies (PL-13) | "Te toetsen opties (PL-12/13): interactieve voorleeselementen en modulaire narratieve functies, niet als vereiste of bewezen superioriteit vastleggen." (PL§V0.2) | HYPOTHESE |
| De oude redactionele standaard in de Blueprint: 11 rollen, cijfers 1–5 met minimaal 4, woordenaantallen per leeftijd, vaste verhaalboog | "Dit Blueprint is historisch referentiemateriaal en een verzameling voorstellen, geen goedgekeurde implementatiearchitectuur." (BP, onder 'Statusupdate — 13 december 2026') | HYPOTHESE (historisch) |
| De zes stappen van de verhaalproductie, gescheiden schrijver en beoordelaar, begrensde revisierondes | Staan in de opdracht van de eigenaar (Opdracht, 7). Notion heeft dezelfde bouwstenen, deels alleen in historische blokken; zie 2.2 | Eis van de opdracht |

### 1.4 Bewijsgrenzen

Notion is zelf duidelijk over wat niet is aangetoond. Deze zinnen gelden voor alles in dit document:

- "Zes tekstprototypes, drie fictieve profielen (Sophie 5, Noah 2, Mila 4), één volwassen projectinitiator als
  beoordelaar." (EF§V1·status).
- "Geen representatief slagingspercentage; geen echte kinderen, onafhankelijke modelruns, geïllustreerde
  boeken, proefdrukken of verkoopvalidatie." (EF§V1·status).
- "Leeftijd 3 niet rechtstreeks getest in deze schrijfronde." (EF§V1·status).
- De beoordelaar was niet onafhankelijk en niet geblindeerd: "Status: één volwassen beoordelaar
  (projectinitiator), niet geblindeerd voor auteurschap" (EF§R01).
- Alle teksten kwamen uit hetzelfde gesprek met dezelfde AI: "AI heeft beide in dezelfde chat gemaakt, geen
  onafhankelijk gescheiden runs, geen gerandomiseerde condities." (EF§3.2).
- Of de teksten hardop zijn voorgelezen, staat niet vast. Bij een leeg veld in het formulier schrijft Notion:
  "Niet interpreteren als afwezigheid van gebreken of als bewijs dat hij beide hardop heeft gelezen." (EF§R01).
- De bronnen onder de criteria zijn vakadvies en algemeen onderzoek: "Gerichte bronnencheck, geen systematische
  literatuurreview." (EF§3.1).
- Geen enkele voorgestelde revisie van een passage is ooit uitgevoerd en opnieuw goedgekeurd (zie 8.1). De stap
  'gerichte revisie' is dus ook met de hand nog niet beproefd.

---

## 2. De verhaalpijplijn

### 2.1 Wat Notion beschrijft

Notion beschrijft de verhaalproductie op vier plekken. Geen daarvan is een uitgewerkte, geautomatiseerde
pijplijn.

1. **Als module (geldend).** De huidige architectuur noemt als productiemodules: "Personalisatie (input naar
   Story Brief), verhaal (brief naar manuscript), storyboard (manuscript naar scènes), referentiebeheer,
   illustratie (inclusief promptopbouw en correcties), layout/export. Kwaliteitscontrole loopt door alle
   modules heen. Geen verplicht afzonderlijk agent per taak." (BP§ARCH). Het verhaal is dus de stap van brief
   naar manuscript, en de controle is geen losse module erachter.
2. **Als handwerk in de schrijfproeven (zo is het werkelijk gegaan).** Bij Sophie, Noah en Mila ging het zo:
   een Story Brief, dan een tekst (bij Sophie en Noah twee varianten), dan eerst het eigen oordeel van de
   eigenaar, dan een kritische controle door AI, dan een besluit. De volgorde was bewust: "Eerst eigen oordeel,
   daarna AI-kritiek en methodeonthulling." (EF§3.3). Bij Noah volgde na de afkeuring een nieuwe tekst (C) op
   een aangepaste briefing. Een bestaande tekst is nooit herschreven (zie 8.1).
3. **Als controle in vijf stappen (geldend, voorlopig).** Het Editorial Framework V1.0 beschrijft de
   redactionele kwaliteitscontrole (EF§V1·controle). De vijf stappen staan letterlijk in 3.3.
4. **Als werkstroom met rollen (historisch).** De oude blauwdruk beschrijft schrijver en beoordelaars: "Reviewers
   lezen onafhankelijk zonder schrijverargumentatie; leveren issue-ID, spread-ID, bewijs, severity, voorstel;
   geen stille edits. Schrijver verwerkt gerichte issues, volledige hercontrole na wijziging." (BP§H5). En de
   volgorde van schrijven: "Schrijf eerst globale plot, dan goedgekeurd storyboard, vervolgens scènes in
   volgorde (met vorige tekst en volgende beat), daarna integrale ritme-/continuïteitsredactie. Freeze
   tekst/storyboard vóór illustratie, tenzij formele revisie downstream artefacten ongeldig maakt." (BP§H5).
   Dit blok is HYPOTHESE: de blauwdruk noemt zichzelf historisch en zegt dat de oude agenttelling niet bindend
   is (zie 1.2).

Voor rollen staat er een uitspraak in een ouder blok van de projecthub, van 13 december (zie 0.4):
"Onafhankelijke rollen betekent gescheiden instructies, verantwoordelijkheden en beoordelingen, niet dat alle
noodzakelijke context wordt afgeschermd. Iedereen werkt met dezelfde relevante, goedgekeurde feiten en versies.
Controleer waar mogelijk met gewone code; AI-beoordeling is niet foutloos." (HUB§KL). Niets nieuwers in Notion
spreekt dit tegen, en de geldende bronnen zeggen hetzelfde. De opdracht eist gescheiden instructies voor
schrijver en beoordelaar (Opdracht, 7). De geldende architectuur kent één gedeelde "Versiebeheerde Story Bible
per project" (BP§ARCH). En bij de kwaliteitscontrole: "Softwarechecks afmetingen, referentie-/versie-ID,
aanwezigheid bestanden, tekstfit; AI controleert betekenis, herkenbaarheid en compositie" en "Geen garantie
foutloze controle." (BP§QC).

De Master noemt de tekstpijplijn als eerstvolgend technisch werk: "Next planned technical work: approved text
pipeline + prompt compiler/artwork adapter/typesetting + integrated QA using existing core" (M§H).

Waar het verhaal in de hele keten zit, staat in het Visual Framework: "Workflow: goedgekeurd manuscript + Story
Bible → storyboard/scene brief met layoutplan → projectreferenties laden" (VF§L6). Het manuscript is daar het
beginpunt van alle beeldwerk.

### 2.2 De zes stappen van de opdracht, naast Notion

De opdracht van de eigenaar legt de stappen vast: "1. Narratieve conceptvorming vanuit de Story Brief.
2. Manuscriptgeneratie. 3. Onafhankelijke redactionele beoordeling. 4. Gerichte revisie. 5. Integrale
herbeoordeling. 6. Vastlegging van een versiegebonden manuscript." (Opdracht, 7). Dit is een eis van de
opdracht. De tabel laat per stap zien wat Notion erover zegt.

| Stap | Wat erin gaat en wat eruit komt | Wat Notion erover zegt | Status van de Notion-inhoud |
| --- | --- | --- | --- |
| 1. Verhaalidee uit de Story Brief | In: de goedgekeurde Story Brief, het leeftijdsprofiel. Uit: een kort verhaalidee (zie VR-06) | De brief levert thema, anker, ouderwens, creatieve ruimte, slotdoel, onzekerheden en afkeurcriteria (specificatie 01, 5.4). Notion kent één plotidee dat vóór het schrijven is opgeschreven, bij de hertest van Noah, met de waarschuwing: "Dit is een plotidee, geen geschreven/getoetst manuscript en geen feitelijke verwachting van Noah." (EF§R02). Er is geen vaste vorm: "geen vaste plotformule" (M§B). Historisch: "Schrijf eerst globale plot" (BP§H5) | Wat een verhaalidee precies bevat: niet in Notion |
| 2. Manuscript schrijven | In: brief, verhaalidee, schrijfopdracht. Uit: manuscriptversie 1 (titel en tekst per spread) | De compacte schrijfopdracht (EF§V1·schrijfopdracht; letterlijk in 2.3). Alle zes teksten in Notion zijn per spread geschreven | VOORLOPIG |
| 3. Onafhankelijke beoordeling | In: dezelfde brief en feiten, het manuscript. Niet: de redenering van de schrijver. Uit: bevindingen en een uitslag | De vijf stappen van de redactionele kwaliteitscontrole (EF§V1·controle). "Independent first AI review before human labels" (M§H). Historisch: "Reviewers lezen onafhankelijk zonder schrijverargumentatie" (BP§H5) | VOORLOPIG; de onafhankelijkheid zelf is een eis van de opdracht |
| 4. Gerichte revisie | In: het manuscript en de open bevindingen. Uit: een nieuwe manuscriptversie met de reden erbij | "wijzig tekst alleen als aparte redactionele revisie, met reden en menselijke goedkeuring" (M§B). "Houd oorspronkelijke versie vast en log revisies." (EF§V1·controle). Historisch: "Schrijver verwerkt gerichte issues" (BP§H5). In Notion is geen enkele revisie van een bestaande tekst uitgevoerd | VASTGESTELD (aparte revisie, reden, oude versie blijft); de uitvoering is onbeproefd |
| 5. Volledige herbeoordeling | In: de nieuwe versie, volledig. Uit: nieuwe bevindingen, en per oude bevinding of die is opgelost | "revisies controleren ook regressies in eerder correcte delen" (BP§QC). "Beoordeel altijd het hele verhaal." (EF§R02). Historisch: "volledige hercontrole na wijziging" (BP§H5) | De regel over regressies is VASTGESTELD, maar staat in een blok dat vooral over beeld gaat (BP§QC, 'expliciete eis van [de eigenaar]'). Dat hij ook voor tekst geldt is AFGELEID; de opdracht eist het voor tekst uitdrukkelijk |
| 6. Vastleggen | In: een versie zonder open blokkade of wezenlijke tekortkoming (zie 3.3). Uit: het vastgelegde manuscript (zie 6.8) | "Houd manuscriptversies intact" (M§B). "Start altijd met juiste project-ID, intakeversie, Story Brief, manuscriptversie, style/layout-configuratie en relevante canonassets." (M§A). Historisch: "Freeze tekst/storyboard vóór illustratie" (BP§H5) | VASTGESTELD (versies); hoe vastleggen technisch gaat: niet in Notion |

Wat vóór stap 1 klaar moet zijn, zegt Notion wel: "Leg broninput en eventueel hypothetisch gebruiksmoment vóór
het schrijven vast." (EF§R02C). En bij een kind waarvan niet zeker is of het het nieuws al kent, komt eerst het
besluit van de ouder: "Eerst noodzakelijke beslissing: toestemming voor aankondiging/gebruiksmoment."
(PL§brief-Noah). De schrijfstap begint dus alleen met een Story Brief zonder open besluit. Dat is uitgewerkt in
specificatie 01 (hoofdstuk 3 en 5.4).

### 2.3 Wie doet wat

De opdracht eist twee gescheiden rollen: "De schrijver en beoordelaar moeten afzonderlijke instructies en
verantwoordelijkheden hebben. De beoordelaar mag niet uitsluitend vertrouwen op de eigen kwaliteitsinschatting
van de schrijver." (Opdracht, 7). En voor de techniek: "Taalmodel: Claude als eerste schrijfkandidaat, met
afzonderlijke configureerbare redactionele beoordelingsaanroepen." (Opdracht, 3).

De schrijver werkt met de compacte schrijfopdracht uit Notion. Die luidt volledig (EF§V1·schrijfopdracht):

> "Schrijf vanuit de goedgekeurde Story Brief een oorspronkelijk, leuk Nederlands voorleesverhaal dat past bij
> het kind en de gekozen gezinsgebeurtenis. Maak de hoofdgebeurtenis betekenisvol voor de plot; gebruik
> persoonlijke interesses, relaties en routines als natuurlijke inspiratie. Houd de taal levendig, concreet en
> passend bij de leeftijd. Laat het kind iets beleven en zo mogelijk zelf invloed uitoefenen, zonder dat het
> liefde, aandacht of zijn nieuwe rol moet verdienen. Respecteer bevestigde kerndata en expliciete grenzen,
> laat onbekende persoonlijke feiten en onzekere plannen open waar nodig. Fictieve scènes, dialogen, decor,
> humor en geloofwaardige emoties zijn toegestaan. Niet elk persoonlijk detail hoeft terug te komen. Schrijf
> eerst een samenhangend verhaal, niet een opvoedles of opsomming. Lengte en structuur flexibel binnen later
> vast te stellen boekformaat."

De kop in Notion zegt erbij dat dit een werkbasis is en "nog geen definitieve API-prompt". De laatste zin van
de schrijfopdracht is van 13 december; sinds 16 december zijn er streefgebieden voor de lengte (zie 5.4).

| Rol | Doet | Mag niet | Bron |
| --- | --- | --- | --- |
| Schrijver (aanroep van een taalmodel) | Bedenkt een verhaalidee bij de brief. Schrijft het manuscript per spread. Mag scènes, dialogen, decor en humor verzinnen. Hoeft niet elk detail te gebruiken. Verwerkt daarna gericht de bevindingen | Een onbekend persoonlijk feit als waar opschrijven. Een grens van de ouder passeren. Het nieuws onthullen zonder akkoord. Zijn eigen werk goedkeuren: zijn eigen oordeel telt niet als uitslag | EF§V1·schrijfopdracht; EF§V1·sturing; Opdracht, 7 |
| Beoordelaar (aparte aanroep, eigen instructies) | Leest het hele verhaal. Loopt de harde randvoorwaarden na tegen profiel en brief. Doet de themavervangingstest. Beoordeelt de zes criteria apart, met passage en ernst. Mag een vervangende zin voorstellen, zoals de AI-controle in Notion deed | Zelf de tekst veranderen ("geen stille edits", BP§H5, historisch). Afgaan op wat de schrijver van zijn werk vindt. Een totaalcijfer geven | EF§V1·controle; Opdracht, 7 |
| Gewone code | Controleert wat te tellen of te vergelijken is: namen en rollen tegen de intake, woorden per spread, verboden woorden uit een uitsluiting, de vorm van het manuscript, de koppeling aan versies, later de exacte tekst in de PDF | Een oordeel vellen over smaak, toon of geloofwaardigheid | "Harde feiten/velden waar mogelijk deterministisch valideren; interpretaties vereisen redactionele beoordeling." (PL§V0.2) |
| Mens (de eigenaar of een beoordelaar in het Lab) | Keurt het boek goed of af voordat het wordt vrijgegeven. Beslist waar de engine vastloopt (zie 8.5). Keurt elke tekstwijziging na goedkeuring opnieuw goed | — | "human review before release" (M§H); "met reden en menselijke goedkeuring" (M§B) |
| Beeldmodel | Maakt beeld bij de vastgelegde tekst | Verhaaltekst schrijven, aanvullen of herschrijven | "Beeldmodel schrijft nooit zelfstandig verhaaltekst." (M§B); "Beeldmodel mag manuscript niet herschrijven, concrete prompt bevat exacte tekst." (EF§16-12) |
| Opmaak (code) | Zet de vastgelegde tekst letter voor letter op de pagina | Inkorten, herschrijven, de letter stilletjes verkleinen | "nooit zelfstandig manuscript inkorten" (VF§L4); "Meer tekst mag niet automatisch leiden tot steeds kleinere letters; ontwerp of manuscript redactioneel reviseren." (M§D) |

Notion verplicht niet tot een eigen model per taak ("Geen verplicht afzonderlijk agent per taak", BP§ARCH). Het
vraagt wel om gescheiden instructies en gescheiden oordelen (HUB§KL, een ouder blok; zie 2.1), en de opdracht
eist hetzelfde (Opdracht, 7). AFGELEID: schrijver en beoordelaar zijn twee aparte aanroepen met elk een eigen,
van een versie voorziene instructie. Of het hetzelfde model mag zijn, zegt Notion niet (zie VR-05).

### 2.4 Wat de beoordelaar te zien krijgt

Uit Notion:

- Dezelfde feiten en versies als de schrijver: "Iedereen werkt met dezelfde relevante, goedgekeurde feiten en
  versies." (HUB§KL, een ouder blok). De geldende architectuur zegt hetzelfde met één gedeelde, versiebeheerde
  Story Bible per project (BP§ARCH; zie 2.1). Onafhankelijk betekent dus niet: met minder kennis.
- Niet de argumenten van de schrijver (BP§H5, historisch) en niet alleen diens eigen inschatting (Opdracht, 7).
- Het oordeel van de AI wordt vastgelegd vóórdat een mens zijn oordeel geeft: "Lab bewaart per poging:
  project/scene ID, versies van bron en referenties, prompt, instellingen/model, output, AI-review vóór
  menselijke feedback" (BP§QC). Zo kan later worden gemeten wat de beoordelaar miste of onterecht meldde. Dit
  blok is geschreven bij de beeldcontrole; dat het ook voor de tekst geldt is AFGELEID (het noemt "het verhaal"
  mee, en de Master zegt het algemeen: "Independent first AI review before human labels", M§H).

VOORSTEL voor de invoer van de beoordelaar:

| Krijgt de beoordelaar | Krijgt de beoordelaar niet |
| --- | --- |
| De Story Brief (met versie), de bevestigde kerngegevens, de uitsluitingen en de onzekerheden | De toelichting of zelfbeoordeling van de schrijver |
| Het leeftijdsprofiel en de streefwaarden voor de lengte | Het verhaalidee van stap 1 (anders beoordeelt hij het plan in plaats van de tekst); zie VR-05 |
| Het volledige manuscript, met titel en spreadnummers | Eerdere oordelen van een mens over deze tekst |
| De uitkomsten van de controles door gewone code (tellingen, treffers op verboden woorden) | — |
| Bij een herbeoordeling, in een tweede stap: de eerdere bevindingen, om na te gaan of ze zijn opgelost (zie 8.3) | — |

### 2.5 Menselijke goedkeuring tegenover de route zonder mens

Hier botsen twee uitspraken.

- De Master: "Houd manuscriptversies intact; wijzig tekst alleen als aparte redactionele revisie, met reden en
  menselijke goedkeuring." (M§B).
- De opdracht: "De gehele normale route tot stap 16 moet zonder menselijke tussenkomst verlopen." (Opdracht, 1).
  Stap 7 van die route is "Onafhankelijke redactionele controle en revisie." (Opdracht, 1); stap 16 is het
  moment waarop het hele boek op een mens wacht.

Letterlijk genomen zou elke automatische revisie in stap 4 op een mens moeten wachten. Dan bestaat er geen
route zonder menselijke tussenkomst. De Master is van 16 december 2026, twee dagen ouder dan de opdracht, en
legt in dezelfde tekst het voorval vast waarbij een beeldmodel uit zichzelf een nieuwe, langere tekst op een
spread zette (zie 6.6). AFGELEID: de zin beschermt een bestaande, door de eigenaar aanvaarde tekst tegen stil
wijzigen. Over een tekst die de engine zelf nog aan het maken is, zegt hij niets uitdrukkelijks.

VOORSTEL (omkeerbaar; zie VR-04 en vraag 1 in 10.2):

1. Tot aan het eerste vastleggen is het manuscript een werkstuk van de engine. Elke automatische revisie is een
   nieuwe versie met de reden en de bevindingen erbij. Dat is een aparte redactionele revisie met reden. De
   menselijke goedkeuring volgt bij de beoordeling van het hele boek, en geldt voor precies die versie:
   "Goedkeuring geldt uitsluitend voor de exacte beoordeelde versie van het boek." (Opdracht, 11).
2. 'Vastgelegd door de engine' en 'goedgekeurd door een mens' zijn twee verschillende toestanden. De engine
   toont ze nooit als hetzelfde.
3. Na menselijke goedkeuring is elke tekstwijziging een nieuwe versie die opnieuw door een mens moet worden
   goedgekeurd: "Een wijziging na goedkeuring vereist herbeoordeling van de getroffen versie." (Opdracht, 11).
4. Een tekst die de eigenaar zelf als bron heeft aangewezen (nu Sophie A en Noah C, zie hoofdstuk 9) wordt door
   de engine nooit herzien. Een wijziging daarin is altijd een besluit van een mens.

### 2.6 Wanneer het beeldwerk mag beginnen, en wat een tekstwijziging daarna raakt

- De opdracht: "Illustratieproductie mag pas beginnen nadat de interne redactionele kwaliteitscontrole is
  gepasseerd en een specifieke manuscriptversie is vastgelegd." (Opdracht, 7).
- Notion zegt hetzelfde voor beeld en kaft: de werkstroom begint bij "goedgekeurd manuscript + Story Bible"
  (VF§L6), en de kaft komt "Na goedgekeurd manuscript" (VF§4.5E).
- Tegelijk mag de tekst later nog veranderen: "Geen nieuwe theoretische teksttest als blokkade voor
  beeldontwikkeling; tekst blijft revisieerbaar." (HUB§F3), en "tekst kan in beeldfase worden bijgesteld"
  (EF§V1·overdracht). Dat gaat dan wel via een nieuwe versie, niet via het beeld: "Niet stilzwijgend het
  manuscript aanpassen." (VF§AS).
- Een latere tekstwijziging raakt wat erna komt. De opdracht: "Afhankelijke artefacten ongeldig maken indien
  noodzakelijk." en "Een tekstuele wijziging die andere scènes beïnvloedt mag niet blind als een geïsoleerde
  beeldcorrectie worden behandeld." (Opdracht, 11). Historisch in Notion: "tenzij formele revisie downstream
  artefacten ongeldig maakt" (BP§H5).

VOORSTEL voor wat een nieuwe manuscriptversie ongeldig maakt:

| Wat verandert | Wat daarna opnieuw moet |
| --- | --- |
| Alleen de formulering van een spread (zelfde handeling, zelfde personen en voorwerpen) | De gezette pagina van die spread, de controle of de tekst past, de vergelijking van de tekst in de PDF. Het beeld blijft geldig |
| De handeling, de plek, de personen of de voorwerpen van een spread | Ook de scènebeschrijving, de prompt en het beeld van die spread, en de vergelijking met de buurspreads |
| Iets wat in meer spreads terugkomt (een naam, een voorwerp, een terugkerende grap) | Alle spreads waarin het voorkomt |
| De titel of de ondertitel | De kaft en de titelpagina |
| Het aantal spreads of de volgorde | Het storyboard en het paginaplan van het hele boek |

Bij twijfel geldt de zwaarste regel. Of een wijziging 'alleen formulering' is, legt de beoordelaar per spread
vast in de revisie; zonder die aantekening telt de wijziging als een wijziging van de handeling.

---

## 3. De redactionele criteria

### 3.1 Drie niveaus van sturing

Het Editorial Framework V1.0 verdeelt alles wat het verhaal stuurt over drie niveaus. De tabel staat zo in
Notion (EF§V1·sturing):

| Niveau | Toepassing (letterlijk) |
| --- | --- |
| Harde randvoorwaarden | "Profiel/versie en gebruikte bevestigde kerndata correct; gebruiksmoment/toestemming en expliciete oudergrenzen respecteren; geen onbevestigde persoonlijke feiten als feit, geen ongevraagde onthulling. PL-01–14 en vragenlijst V1.1 blijven bron." |
| Redactionele kwaliteitscriteria | "Leesplezier, nieuwsgierigheid, samenhang en thematische functie, voorleeskwaliteit, natuurlijke personalisatie, emotionele/ontwikkelingsgeloofwaardigheid. Beoordeel concreet op passages, geen verzonnen totaalscore of numerieke drempel." |
| Optionele technieken | "Humor, herhaling, geluiden, callbacks, concrete gedragingen, actieve hoofdpersoon, betekenisvolle terugkeer aan het einde, modulaire functies, optionele voorleesinteractie. Alleen gebruiken als passend, niet verplicht. Geen vaste spanningscurve, woordenaantal per leeftijd of verplicht emotioneel dal." |

Het verschil is de kern van dit hoofdstuk. Een harde randvoorwaarde is goed of fout. Een criterium vraagt een
oordeel met een passage erbij. Een techniek is een hulpmiddel dat de schrijver mag laten liggen.

### 3.2 De harde randvoorwaarden

Notion noemt ze op vier plekken, steeds met bijna dezelfde woorden:

- "Daarnaast harde controles: juiste profiel-/versiegegevens, geen ongevraagde onthulling, geen strijd met
  expliciete grenzen, geen persoonlijke claims uit onbekende data. Fictieve scènes/dialogen mogen. Geen
  numerieke gewichten of drempels vastgesteld." (EF§RUB).
- De eerste rij van de tabel in 3.1 (EF§V1·sturing).
- "Afkeur van onjuiste persoonlijke gegevens is hard; ruimte voor gemotiveerde redactionele afwijking van
  voorkeuren." (PL§V0.2).
- "Feitelijke kerndata en expliciete uitsluitingen als aparte afkeurcriteria; geen arbitraire totaalscore of
  75%-norm." (PL§fase3).

De Master noemt als harde fouten voor het hele boek onder meer: "wrong identity/role/baby phase, altered
manuscript" (M§H). Label: VASTGESTELD.

De nummers H1 tot en met H5 hieronder zijn een VOORSTEL om naar de randvoorwaarden te kunnen verwijzen. De
inhoud komt uit Notion. De regels zelf zijn uitgewerkt in specificatie 01 (hoofdstuk 6, `WR-…`); hier staat
alleen wat ze voor de tekst van het verhaal betekenen.

| Nr. | Randvoorwaarde (Notion) | Wat het voor het manuscript betekent | Hoe te controleren | Specificatie 01 |
| --- | --- | --- | --- | --- |
| H1 | Juiste profiel en juiste versie | De tekst is geschreven bij dit project, deze intakeversie en deze Story Brief, en bevat niets uit een ander profiel | Code: de koppeling aan versies; namen en details die alleen in een ander project voorkomen | WR-10 |
| H2 | De gebruikte bevestigde kerngegevens kloppen | Naam van het kind, de gezinsrollen en hoe het kind ze noemt, de fase van de baby (op komst of geboren), broertje, zusje of onbekend | Code waar het kan (namen, aanspreekvormen, de woorden 'broertje' en 'zusje'); voor de rest oordeel | WR-04 |
| H3 | Gebruiksmoment en toestemming; geen ongevraagde onthulling | Het verhaal vertelt het nieuws alleen als de ouder dat heeft bevestigd, en past bij het moment waarvoor het boek bedoeld is | Code: er wordt niet geschreven zolang het besluit openstaat. Oordeel: staat er toch een aankondiging in de tekst | WR-03 |
| H4 | Uitdrukkelijke grenzen van de ouder | Wat de ouder niet genoemd wil hebben, komt niet voor: niet in het verhaal, niet in de titel | Code voor letterlijke woorden; oordeel voor de strekking (zie 7.10) | WR-13 |
| H5 | Geen onbevestigd persoonlijk feit als feit | Geen verzonnen angst, diagnose, lievelingsding, bezit, vaste gewoonte of plan dat als echt wordt gebracht. Een onzeker plan blijft onzeker | Vooral oordeel; code alleen voor wat in de brief als onzeker is gemarkeerd | WR-01, WR-06, WR-07, WR-08, WR-09 |

De grens met fictie hoort er uitdrukkelijk bij. Een verzonnen gebeurtenis is geen fout; een verkeerd of
verzonnen persoonlijk feit wel:

- "Een fictieve dierentuinreis is geen personalisatiefout; verkeerd gezinslid wel." (PL§aanvulling).
- "Fictieve scènes, dialogen, decor, humor en geloofwaardige emoties zijn toegestaan." (EF§V1·schrijfopdracht).
- "Pop niet als bestaand bezit claimen." (PL§brief-Noah).
- "Zondagsritueel mag fictieve bakscène inspireren, zonder specifiek gezinslid als vaste ritueelpartner te
  claimen." (EF§S03).
- "Een fictieve vraag over missen is geen claim dat Mila werkelijk bang is." (EF§R03).
- En de rem op te streng zijn: "wees niet zo strikt dat fictie onmogelijk wordt" (PL§audit).

Een schending van H1 tot en met H5 is een blokkade (zie 3.3). Daar bestaat geen percentage voor: "75% eerder
genoemd als intuïtie, geen norm voor foutieve kerndata of verplichte dekking." (EF§Status).

### 3.3 Hoe er wordt geoordeeld

De redactionele kwaliteitscontrole bestaat in Notion uit vijf stappen (EF§V1·controle). Letterlijk:

1. "Controleer harde randvoorwaarden aan de hand van bronprofiel en Story Brief."
2. "Lees het hele verhaal als verhaal: is het leuk, te volgen en prettig hardop te lezen? Let op onnodig
   abstracte formuleringen, grammatica, ritme, continuïteit en leeftijdsgeschiktheid. Geen verbod op alle
   moeilijke woorden."
3. "Themavervangingstest (heuristiek bij PL-10): als het centrale thema vervangen kan worden zonder wezenlijke
   verandering van plot of betekenis, onderzoek of de personalisatie slechts decoratief is. Beoordeel het
   geheel, niet elke spread afzonderlijk. Noah A/B afgekeurd; C met dezelfde input voorlopig geaccepteerd."
4. "Beoordeel zes bestaande rubriccriteria apart, met concrete passages en ernst: blokkade (harde fout),
   wezenlijke redactionele tekortkoming (herzien), kleine polish (optioneel). Geen arbitraire scoregrens. Houd
   oorspronkelijke versie vast en log revisies."
5. "Voeg alleen een kandidaatregel toe bij een concreet niet-gedekt probleem; toets positief/negatief voorbeeld
   en hertest. Geen nieuwe verplichte ED-regels of vragen uit fase 3; bestaande PL-10 geoperationaliseerd."

Label: VOORLOPIG. De opdracht maakt de zes criteria en de themavervangingstest verplicht (zie 1.3).

Wat hieruit volgt voor de schaal:

| Vraag | Antwoord | Bron en label |
| --- | --- | --- |
| Is er een cijferschaal? | Nee. Er zijn geen cijfers, gewichten of drempels | "Geen numerieke gewichten of drempels vastgesteld." (EF§RUB); "Geen arbitraire scoregrens." (EF§V1·controle). VASTGESTELD |
| Bestaat er een totaalscore? | Nee | "geen verzonnen totaalscore of numerieke drempel" (EF§V1·sturing); "No arbitrary universal score threshold." (M§H). VASTGESTELD |
| Wat is er dan wel? | Per criterium een oordeel met concrete passages, en per bevinding een ernst | EF§V1·controle, stap 4. VOORLOPIG |
| Welke soorten ernst zijn er? | Drie: "blokkade (harde fout)", "wezenlijke redactionele tekortkoming (herzien)" en "kleine polish (optioneel)" | EF§V1·controle. VOORLOPIG |
| Kan iets goeds een blokkade goedmaken? | Nee. Een blokkade is een harde fout en staat los van hoe goed de rest is | AFGELEID uit "Afkeur van onjuiste persoonlijke gegevens is hard" (PL§V0.2) en uit het ontbreken van een totaalscore. De opdracht zegt het in het deel over beeldcontrole: "Een blokkerende fout mag nooit door een willekeurige totaalscore worden gecompenseerd." (Opdracht, 9). Historisch in Notion: "Kritieke fout = blokkeren, niet uitmiddelen." (BP§H6) |
| Is er een oudere rubric met cijfers? | Ja, historisch: "Rubric 1–5 op plot, voorleesritme, taal, emotionele geloofwaardigheid, personalisatie, beeldconsistentie, beeldcompositie; voorlopig minimaal 4 op elk criterium plus nul blokkerende fouten en menselijke goedkeuring." (BP§H7) | HYPOTHESE; uitdrukkelijk niet bindend: "vaste scoregrenzen […] zijn niet bindend" (BP§ARCH) |

Wat hier precies vaststaat: er is nu geen cijfer, geen gewicht en geen drempel, en een verzonnen of willekeurige
totaalscore of drempel mag er niet komen. Dat zijn de woorden van Notion zelf: "verzonnen" (EF§V1·sturing),
"arbitraire" (EF§V1·controle) en "arbitrary" (M§H). Over een maat die later op metingen berust, zegt Notion
niets: niet in Notion. AFGELEID voor de engine: bouw nu geen cijfer en geen drempel in; de uitslag volgt uit de
open bevindingen en hun ernst.

Wat de eigenaar in de proeven invulde, laat zien hoe een menselijk oordeel er in Notion uitziet. Bij Sophie (A
en B) en bij Noah (A en B) koos de eigenaar een voorkeur: "both" (EF§R01) en "neither" (EF§R02). Bij Noah C en
bij Mila gaf de eigenaar per onderdeel een woord. Noah C: "Leesplezier: Goed.", "Babythema: Goed." en
"Personalisatie: Voldoende." (EF§R02C). Mila: "Leesplezier: Goed.", "Centrale thema: Goed." en
"Personalisatie: Goed." (EF§R03). Welke andere antwoorden het formulier kende: niet in Notion.

**Wanneer is een manuscript redactioneel in orde?** Notion geeft geen formule. AFGELEID uit de drie soorten
ernst (een blokkade is een harde fout, een wezenlijke tekortkoming moet worden herzien, polish is optioneel):

1. alle harde randvoorwaarden zijn nagelopen en er staat geen blokkade open;
2. er staat geen wezenlijke redactionele tekortkoming open;
3. de themavervangingstest is uitgevoerd en de uitkomst is vastgelegd (hoofdstuk 4);
4. elk van de zes criteria heeft een eigen oordeel met minstens één passage;
5. kleine polish houdt niets tegen.

Twee kanttekeningen uit Notion zelf:

- Een mens mag anders beslissen. De tekst van Mila is voorlopig geaccepteerd terwijl de belangrijkste revisie
  nog openstond: "Aanpassing spread 4 is de belangrijkste revisie; overige suggesties optioneel." (EF§R03). De
  engine doet dat niet uit zichzelf: wat na de laatste ronde nog openstaat, gaat naar een mens (zie 8.5).
- Afwijken van een voorkeur mag als het gemotiveerd is: "ruimte voor gemotiveerde redactionele afwijking van
  voorkeuren" (PL§V0.2), en in de Master: "Do not treat guideline deviations as hard failures where
  intentionally approved" (M§H).

De sleutels en waarden die de code hiervoor nodig heeft, staan als voorstel in VR-01 en VR-02.

### 3.4 Criterium 1 — Leesplezier

| Onderdeel | Inhoud |
| --- | --- |
| Omschrijving in Notion | "1. Leesplezier: werkt het ook zonder personalisatie?" (EF§RUB). De Master: "Een goed verhaal blijft leuk zonder personalisatie." (M§B). De controle: "Lees het hele verhaal als verhaal: is het leuk, te volgen en prettig hardop te lezen?" (EF§V1·controle) |
| Wat de schrijver meekrijgt | "een oorspronkelijk, leuk Nederlands voorleesverhaal" en "Schrijf eerst een samenhangend verhaal, niet een opvoedles of opsomming." (EF§V1·schrijfopdracht). Het doel van fase 3: "eerst goede fictie, persoonlijke gegevens natuurlijk integreren, geen extra regels zonder aanleiding" (EF§Status) |
| De toets | Denk de naam en de persoonlijke details weg. Is er dan nog een verhaal dat je wilt voorlezen? |
| Goede tekenen (uit de beoordelingen) | Grappen die scènes verbinden: "'Dat lijkt op een aardappel' keert terug als 'aardappelolifant' en afsluitend 'Grrrr'; grappen verbinden scènes." (EF§R01). Speels contrast: "Wilde hond die niet wild is, dierentuin die ontsnapt/mama bezoekt, gratis kaartje; speels contrast en terugkerende motieven." (EF§R01). Bij Noah C: "Sterk: geluiden, terugkerende race, papa die achteruit rijdt/auto die niet past; geen opgelegde emotie, warme afsluiting." (EF§R02C) |
| Slechte tekenen | De eigenaar over Noah A: "Verhaal A draait vrijwel volledig om sokken en heeft geen leuk narratief." (EF§R02). Uit de briefs: "geen los educatief lijstje, geen generieke tekst die slechts naam verwisselt" (PL§brief-Noah) en "generieke opsomming" (PL§brief-Emma) |
| Wanneer faalt een manuscript hierop | In Notion is geen tekst alleen hierop afgekeurd. Wel telde het mee bij Noah A. AFGELEID: een tekst die leest als een les, een lijstje of een standaardverhaal met een andere naam heeft een wezenlijke tekortkoming |
| Let op | Leesplezier maakt een ander gebrek niet goed. Noah B was volgens de eigenaar "het sterkst en ook het grappigst" (EF§R02) en is toch afgekeurd, om het thema. Notion houdt de oordelen uit elkaar: "Beoordeel leesplezier en thematische relevantie afzonderlijk van diepte van personalisatie." (EF§R02) |
| Wat code kan | Niets. Dit is een oordeel |
| Niet bewezen | "Geen bewijs voor 5-jarige betrokkenheid of herleesplezier." (EF§R01) |
| Label | VASTGESTELD als criterium; de toets is VOORLOPIG |

Criterium 1 en de themavervangingstest lijken elkaar tegen te spreken, maar gaan over iets anders. Criterium 1
denkt de persoonlijke details weg (naam, hobby, huisdier): het verhaal moet dan nog leuk zijn. De
themavervangingstest vervangt de gezinsgebeurtenis (de baby): dan moet het verhaal juist wél veranderen
(hoofdstuk 4). AFGELEID.

### 3.5 Criterium 2 — Nieuwsgierigheid

| Onderdeel | Inhoud |
| --- | --- |
| Omschrijving in Notion | "2. Nieuwsgierigheid: wil je doorlezen/pagina omslaan?" (EF§RUB) |
| Achtergrond uit de bronnencheck | Vakadvies van BookTrust, met de grens erbij: "Beoordeel paginawisseling, ontwikkeling en voorleesritme; geen verplicht emotioneel dieptepunt, spread 8 of woordenaantal. Vakadvies ≠ experimenteel bewijs." (EF§3.1) |
| De toets | Per pagina-omslag: is er een reden om om te slaan? En over het geheel: gebeurt er iets wat je niet al wist? |
| Goede tekenen | Een wending die uit het doel van het kind komt: "dierentuin naar mama is een duidelijke wending die uit Sophies doel voortkomt" (EF§R01). Eigen waarneming, geen uitspraak van Notion: in de voorbeeldteksten eindigen 8 van de 42 spreads op een vraag (zie 9.4). Voor het beeld geldt een verwante regel: "Geef elke spread een nieuwe betekenisvolle prikkel." (M§D) |
| Slechte tekenen | Een middendeel zonder doel: "Middendeel is meer huiselijk dan doelgericht; Sophie heeft minder lang een herkenbaar eigen doel." (EF§R01). Leuke losse scènes zonder ontwikkeling: "Risico: een opeenvolging leuke activiteiten zonder ontwikkeling van de centrale relatie." (PL, 'Sophie — iteratie 6') |
| Wanneer faalt een manuscript hierop | Niet in Notion: geen enkele tekst is hierop afgekeurd, en geen beoordeling heeft een rij met deze naam. Dit is het minst uitgewerkte criterium |
| Wat niet mag worden geëist | Een vaste spanningsboog of een verplicht dieptepunt: "Geen vaste spanningscurve, woordenaantal per leeftijd of verplicht emotioneel dal." (EF§V1·sturing) |
| Wat code kan | Niets betrouwbaars |
| Wat later gemeten moet worden | "interesse in omslaan" staat in de meetlijst van de Master (M§C) |
| Label | VASTGESTELD als criterium; de invulling is VOORLOPIG en dun |

### 3.6 Criterium 3 — Samenhang en thematische functie

| Onderdeel | Inhoud |
| --- | --- |
| Omschrijving in Notion | "3. Samenhang: oorzaak/gevolg of andere betekenisvolle ontwikkeling, niet losse gebeurtenissen." (EF§RUB). Sinds V1.0 heet het "samenhang en thematische functie" (EF§V1·sturing) |
| Wat de schrijver meekrijgt | "Maak de hoofdgebeurtenis betekenisvol voor de plot" (EF§V1·schrijfopdracht) |
| De regel erachter | "PL-10 (kandidaat, niet getoetst): beoordeel een creatieve scène op haar bijdrage aan de centrale verhaallijn; herkenbare details mogen als subtiele verrijking, maar niet ten koste van samenhang." (PL, 'Sophie — iteratie 6'). In V0.2 kort: "hoofdthema bewaken" (PL§V0.2) |
| De toets | Twee vragen. Volgt elke scène uit de vorige of uit het doel van het kind? En stuurt de gezinsgebeurtenis het verhaal, of is ze decor? Voor de tweede vraag dient de themavervangingstest (hoofdstuk 4) |
| Achtergrond uit de bronnencheck | Onderzoek naar verhaalbegrip bij kinderen van 3 tot 6 jaar, met de grens erbij: "Samenhang en begrijpelijke actie toetsen. Geen vaste leeftijdsgrenzen of één universele plotcurve." (EF§3.1) |
| Goede tekenen | Noah C: "Het bewaren van een autootje voor later verbindt het begin, de ontdekking en het slot." (EF§R02C). Mila: "De komst van het broertje is de aanleiding voor de voorbereiding; de baby is niet slechts decor. Niet iedere spread hoeft de baby te noemen." (EF§R03). Een slot dat terugkeert: "Keert terug naar bedtijd, herhaalt tijger en grap; concrete wederzijdse verbinding zonder gegarandeerde routine." (EF§R01) |
| Slechte tekenen | Noah A: "zoektocht weinig relevant voor gezinsuitbreiding" en "babysokje verbindt oppervlakkig, slot keert niet inhoudelijk terug naar komst baby" (EF§R02). Noah B: "geen echte ontwikkeling van toekomstige gezinsuitbreiding" en "Pop slaapt, daarna gaat het vooral over geluiden en papa." (EF§R02). Uit de briefs: "verhaal waarin kern verdwijnt achter decoratie" (PL§brief-Sophie) |
| Wanneer faalt een manuscript hierop | Dit is het enige criterium waarop Notion teksten heeft afgekeurd. Noah A en B: "Observatie: thema in beide verhalen verwisselbaar of onvoldoende uitgewerkt." (EF§R02). Het besluit luidde: "Afgekeurd voor deze propositie, niet noodzakelijk voor algemeen voorleesboek." (EF§R02) |
| Wat dat betekent voor de revisie | Bij Noah is geen zin verbeterd. Er kwam een nieuwe tekst op een aangepaste briefing: "wijzig alleen de briefing van het centrale verhaaldoel naar concreet kennismaken met het toekomstige leven met een baby" (EF§R02). AFGELEID: een bevinding van deze soort raakt het hele verhaal. De revisie begint dan opnieuw bij het verhaalidee (stap 1), niet bij een losse spread |
| Ook hieronder: continuïteit binnen de tekst | Wie deed wat, en klopt dat later nog? Bij Mila (spread 1 en 6): "is niet noodzakelijk een continuïteitsfout (papa kan de grap bewust herhalen), maar kan duidelijker als callback" (EF§R03). Bij Noah A: "Sok valt eraf en zit aan wieltje: visuele continuïteit moet helder zijn." (EF§R02) |
| Wat code kan | Alleen een signaal: in hoeveel spreads komt de baby of de gebeurtenis voor. Nooit een oordeel, want de test is "geen automatische afkeurregel of eis dat baby in elke scène genoemd wordt" (EF§R02) |
| Label | VASTGESTELD als criterium; de test erbij is VOORLOPIG |

### 3.7 Criterium 4 — Voorleeskwaliteit

| Onderdeel | Inhoud |
| --- | --- |
| Omschrijving in Notion | "4. Voorleeskwaliteit: natuurlijke Nederlandse taal, ritme, geen geforceerde moraal." (EF§RUB). In de controle: "Let op onnodig abstracte formuleringen, grammatica, ritme, continuïteit en leeftijdsgeschiktheid. Geen verbod op alle moeilijke woorden." (EF§V1·controle) |
| Wat de schrijver meekrijgt | "Houd de taal levendig, concreet en passend bij de leeftijd." (EF§V1·schrijfopdracht) |
| De toets | Lees elke zin alsof je hem hardop voorleest aan een kind van deze leeftijd. Struikel je? Begrijpt het kind het? Staat er een les in plaats van een verhaal? |
| Goede tekenen | Bij Noah: "Korte zinnen, herhaling, geluiden" en "Geluidscontrast, herhaling, korte zinnen, speelse wending" (EF§R02). De eigenaar over Mila: "Voor de rest is alles heel natuurlijk en niks geforceerd." (EF§R03) |
| Slechte tekenen | Een stroeve zin: "'Een tijger met geweldige, grote tanden' is stilistisch minder vloeiend" (EF§R01). Een te moeilijke, onnatuurlijke zin; de eigenaar over Mila: "Ik denk dat dit te lastig is om te begrijpen, en het komt er denk ik ook niet natuurlijk uit voor kinderen." (EF§R03). Te abstract: de zin van mama in spread 7 "is vrij abstract" (EF§R03). Te veel uitleg: "spreads 3–4 bevatten relatief veel directe uitleg" (EF§R02C) |
| Een verwijzing die alleen met beeld werkt | Mag, maar moet worden doorgegeven: "'En die daar heeft een hele lange slurf' kan zonder illustratie onduidelijk verwijzen; beeld kan dit oplossen." (EF§R01). AFGELEID: de beoordelaar legt dit vast als eis aan het beeld van die spread, niet als fout in de tekst |
| 'Geen geforceerde moraal' | Het verhaal eindigt niet op een les. Notion vraagt of het ouderdoel "zichtbaar is zonder les" (EF§3.3) en waarschuwt voor "een gedwongen didactische boodschap" (PL§aanvulling) |
| Wanneer faalt een manuscript hierop | Geen tekst is hierop afgekeurd. De zin van Mila in spread 4 is het enige voorbeeld van een revisie die niet optioneel heette (zie 3.3 en 9.6). AFGELEID: een zin die het kind waarschijnlijk niet begrijpt, op een moment waar het verhaal om draait, is een wezenlijke tekortkoming; een stroeve zin elders is polish. Notion zelf deelt deze voorbeelden niet in |
| Geen regel | "'Show, don't tell' is een redactionele voorkeur, geen harde regel" (EF§R01). Rijm is nergens verplicht |
| Wat code kan | Signalen voor de beoordelaar: woorden per spread, lengte van zinnen, lange woorden (zie 5.6). Hardop voorlezen kan de engine niet (VR-33) |
| Niet bewezen | "geen bewijs van werkelijke aandacht bij tweejarigen" (EF§R02); bij Mila: "Geen bewijs uit een test met vierjarigen." (EF§R03) |
| Label | VASTGESTELD als criterium; de invulling is VOORLOPIG |

### 3.8 Criterium 5 — Natuurlijke personalisatie

| Onderdeel | Inhoud |
| --- | --- |
| Omschrijving in Notion | "5. Personalisatie: details herkenbaar en natuurlijk verwerkt, niet verplicht allemaal." (EF§RUB) |
| Wat de schrijver meekrijgt | "gebruik persoonlijke interesses, relaties en routines als natuurlijke inspiratie" en "Niet elk persoonlijk detail hoeft terug te komen." (EF§V1·schrijfopdracht) |
| De regel erachter | "PL-08: combineer compatibele persoonlijke interesses en herkenbare details tot een natuurlijke fictieve handeling wanneer die het verhaal dient; behoud onderscheid tussen opgegeven feiten en verzonnen gebeurtenissen." (PL§iteratie5) |
| De toets | Doen de persoonlijke details iets in het verhaal, of staan ze er alleen in? |
| Goede tekenen | Sophie A: "Tekenen, dieren, Bo, pannenkoeken, veranderde bedtijd in samenhang; niet allemaal louter decoratief." (EF§R01). Sophie B: "tekeningen/Bo vormen de plot, pannenkoeken zijn ondersteunende verrijking" (EF§R01). Noah: "interesse vormt de actie" (EF§R02). Mila: "Dinosaurussen en Dikkie verbinden humor met inpakken; aardbeien en bakken dragen bij aan het logeerplan." (EF§R03) |
| Slechte tekenen | "Interesses als opsomming" (PL§audit, bij PL-08). "alleen decoratieve LEGO/TV-details zonder verhaalcoherentie" (PL§brief-Levi). Een tekst waarin alleen de naam is ingevuld (PL§brief-Noah) |
| Geen dekkingsnorm | Er is geen percentage van de details dat terug moet komen: "selectieve verwerking van optionele details (geen verplicht percentage)" en "75% is geen gemeten of vastgestelde kwaliteitsdrempel." (PL§aanvulling). Eén interesse gebruiken mag ook: "Tekenen, dieren, Bo in één handeling; één interesse mag ook" (PL§audit) |
| Weinig invoer | Is geen reden voor afkeur: "Niet automatisch afkeuren omdat weinig input." (VL§regressie). Noah C kreeg "Personalisatie: Voldoende." en is geaccepteerd (EF§R02C). De diepte wordt beoordeeld naar wat er was opgegeven: "Bij minimale input geen premium diepe situationele personalisatie beloven." (EF§R02). Meer invoer is omgekeerd geen garantie: "meer input garandeert geen betere plot" (EF§R02C) |
| Grens met de harde randvoorwaarden | Een verkeerd persoonlijk gegeven valt niet onder dit criterium maar is een blokkade (H2 of H5) |
| Wanneer faalt een manuscript hierop | Geen tekst is alleen hierop afgekeurd. AFGELEID: details als opsomming, of een tekst waarin alleen de naam persoonlijk is terwijl er meer was opgegeven, is een wezenlijke tekortkoming |
| Wat code kan | Melden welke gegevens uit de brief in de tekst voorkomen (de naam, de interesses, de genoemde personen). Dat is informatie voor de beoordelaar en voor de eerlijke melding over hoe persoonlijk het boek is (specificatie 01, GAP-25). Het is geen norm |
| Label | VASTGESTELD als criterium; "Voorkeuren, geen harde gewichten of bewijs over engagement." (PL§V0.2) |

### 3.9 Criterium 6 — Emotionele en ontwikkelingsgeloofwaardigheid

| Onderdeel | Inhoud |
| --- | --- |
| Omschrijving in Notion | "6. Emotionele geloofwaardigheid: passend bij ouderdoel, geen geforceerde eindemotie." (EF§RUB). Sinds V1.0 met de ontwikkeling erbij: "emotionele/ontwikkelingsgeloofwaardigheid" (EF§V1·sturing) |
| De regels erachter | "2. Emotionele en ontwikkelingsgeloofwaardigheid (PL-02/04/09): gewenste boodschap niet gelijk aan kindgedachte, niet beschamen of gewenste emotie forceren, geen onrealistische babyvaardigheden. Redactionele grenzen; exacte leeftijdsstandaarden in fase 3 onderbouwen." (PL§V0.2) |
| Wat de schrijver meekrijgt | "Laat het kind iets beleven en zo mogelijk zelf invloed uitoefenen, zonder dat het liefde, aandacht of zijn nieuwe rol moet verdienen." (EF§V1·schrijfopdracht) |
| De toets | Drie vragen. Past het gevoel in het verhaal bij wat de ouder wil bereiken, zonder dat het kind iets móet voelen? Hoeft het kind niets te verdienen? Doen het kind en de baby alleen wat bij hun leeftijd past? |
| Goede tekenen | De volwassene neemt initiatief: "Mama nodigt Sophie zelf uit, maakt een grap en initieert bedtijdcontact." (EF§R01). Gemengde gevoelens mogen blijven: "Warm slot met ruimte voor gemengde gevoelens" (PL§audit, bij PL-02). De baby doet wat een baby kan: "Baby kijkt/luistert/reageert passend bij leeftijd" (PL§audit, bij PL-09). Bij Noah C: "geen opgelegde emotie, warme afsluiting" (EF§R02C) |
| Slechte tekenen | Een verplicht blij einde: "Sophie moet uitsluitend blij/trots eindigen" (PL§audit). Een gevoel verbieden: "Sophie moet niet jaloers zijn" (PL§audit). Liefde verdienen: "vermijd onbedoeld tegenstrijdige moraal (bijv. gezinswarmte verdienen door grotezusgedrag)" (PL§iteratie5). Een baby die te veel kan: "Baby leert dieren herkennen zonder passende context" (PL§audit). Een verzonnen angst: "Noah krijgt verzonnen bestaande angst" (PL§audit) |
| Een grensgeval uit de beoordelingen | Sophie B: "Risico: Sophie moet in de centrale wending zélf naar mama toe om contact te krijgen. Dit is geen daadwerkelijke beschaming of liefde als beloning in de huidige tekst; wel aandachtspunt voor revisie, laat volwassene ook initiatief tonen." (EF§R01). Dit is dus een aandachtspunt gebleven, geen afkeur |
| Wat de briefs als afkeur noemen | "liefde/aandacht als beloning; beschaming of verplicht grotezusgedrag; gegarandeerde routine/emotionele genezing; […] onrealistische babyreactie" (PL§brief-Sophie). "baby te geavanceerde vaardigheden geven" (PL§brief-Emma) |
| Wanneer faalt een manuscript hierop | Geen van de zes teksten is hierop afgekeurd. De briefs noemen de punten hierboven uitdrukkelijk afkeurcriteria. Of beschaming een blokkade is of een wezenlijke tekortkoming, zegt V1.0 niet; de oude blauwdruk noemde het blokkerend: "onveilige of beschamende boodschap" (BP§H7, historisch). Voor de engine maakt het geen verschil: beide moeten weg voordat de tekst wordt vastgelegd (VR-24) |
| Wat ontbreekt | Vaste normen per leeftijd voor wat een kind begrijpt of een baby kan. Notion stelde ze uit ("exacte leeftijdsstandaarden in fase 3 onderbouwen", PL§V0.2) en heeft ze in fase 3 niet vastgelegd: "leeftijdsspecifieke details nog broncheck" (PL§audit). Niet in Notion |
| Wat code kan | Niets. Dit is een oordeel |
| Label | VASTGESTELD als criterium en als grenzen (M§B, PI§Productkaders); de invulling per leeftijd ontbreekt |

De taal- en inhoudsregels die bij criterium 4 en 6 horen, staan uitgewerkt in hoofdstuk 7.

### 3.10 Optionele technieken

De derde rij van de tabel in 3.1 noemt negen technieken: humor, herhaling, geluiden, callbacks (een detail dat
later terugkomt), concrete gedragingen, een actieve hoofdpersoon, een betekenisvolle terugkeer aan het einde,
modulaire functies en optionele voorleesinteractie. Notion zegt er uitdrukkelijk bij: "Alleen gebruiken als
passend, niet verplicht." (EF§V1·sturing).

Wat dat voor de engine betekent:

- De schrijver mag ze gebruiken. De beoordelaar mag ze noemen als iets sterks.
- Het ontbreken van een techniek is nooit een bevinding. Voorbeeld: "Geen verplichte callback per boek of
  bewezen effect" (EF§R01).
- Ook voor herhaling bestaat geen getal. De bronnencheck over herhaald voorlezen: "Ondersteunt herhaald
  voorlezen voor woordleren, niet een vast aantal herhaalde zinnen, herleesverzoek of siblingeffect."
  (EF§3.1).
- Er is geen vaste verhaalvorm: "geen vaste plotformule" (M§B). De oude vaste verhaalboog uit de blauwdruk
  ("status quo → verstoring → eigen wens → 2–3 pogingen/complicaties → ontdekking → warm concreet slot",
  BP§H4) is HYPOTHESE en niet bindend.
- Vrij schrijven of schrijven met vaste verhaalfuncties: beide mogen. "Houd beide schrijfmethodes open."
  (EF§R01). Welke functies Notion bij de proeven gebruikte, staat in 9.5.
- Voorleesinteractie (een vraag aan het kind in de tekst) is een optie die nog getoetst moet worden. De regels
  ervoor staan in 7.11.

### 3.11 Smaak, voorkeur of fout

Notion vraagt het onderscheid uitdrukkelijk: "Log fouten en feedback, onderscheid smaak van daadwerkelijke
fouten" (HUB§KL), en bij de kwaliteitscontrole: "Classificeer smaak versus fout en toegestane sceneverandering."
(BP§QC). In de beoordelingen gebeurt het ook. Over de verbeterpunten bij Noah C: "Dit zijn redactionele
voorkeuren, geen vastgestelde ernstige fouten." (EF§R02C).

AFGELEID voor de beoordelaar:

| Soort | Voorbeeld uit Notion | Gevolg |
| --- | --- | --- |
| Fout tegen een harde randvoorwaarde | Een verkeerd gezinslid | Blokkade |
| Wezenlijke redactionele tekortkoming | Het thema is verwisselbaar (Noah A en B) | Herzien |
| Voorkeur of polish | De garage had ook uit Noahs spel kunnen komen | Mag blijven staan; de schrijver mag het verwerken |
| Geen bevinding | Er zit geen callback in het verhaal | Niets |

### 3.12 Wat een bevinding bevat

Notion eist voor de tekst: "met concrete passages en ernst" (EF§V1·controle). De oude blauwdruk noemde vijf
onderdelen: "issue-ID, spread-ID, bewijs, severity, voorstel" (BP§H5, historisch). Voor beeld is er een
uitgebreidere lijst in het Visual Framework (VF§L6; zie specificatie 03, 8.8).

VOORSTEL voor de velden van één bevinding bij de tekst:

| Veld | Inhoud |
| --- | --- |
| `finding_id` | Een vast nummer binnen het project |
| `manuscript_version` | De versie waarover de bevinding gaat |
| `subject` | Waar het over gaat: een randvoorwaarde (`H1`–`H5`), een criterium (`1`–`6`), de themavervangingstest of de lengte |
| `spread_index` | De spread, of 'heel verhaal' |
| `passage` | De letterlijke woorden uit het manuscript. Code controleert dat ze er echt in staan; zo valt een verzonnen bevinding op |
| `observation` | Wat er aan de hand is, in één of twee zinnen |
| `severity` | Blokkade, wezenlijke tekortkoming of polish |
| `kind` | Fout of voorkeur |
| `scope` | Wat de revisie raakt: een zin, een spread of het hele verhaal |
| `suggestion` | Optioneel: een vervangende formulering. De beoordelaar voert die nooit zelf door |
| `image_requirement` | Optioneel: wat het beeld moet laten zien om de tekst te laten werken |
| `source` | Wie het vond: welk model met welke instructieversie, de code, of een mens |
| `status` | Open, opgelost, geaccepteerd (bewust zo gelaten) of ingetrokken. Deze vier bestaan al in de repository |

### 3.13 Geen nieuwe regels zonder aanleiding

Notion is hier streng in, en dit document volgt dat:

- Stap 5 van de controle: een nieuwe regel komt er alleen "bij een concreet niet-gedekt probleem", na een toets
  met een positief en een negatief voorbeeld (EF§V1·controle).
- "Geen nieuwe ED/PL-regels op basis van deze ronde." (EF§R01). In de acht gelezen pagina's staat geen enkele
  regel met een nummer `ED-…`. Dit document maakt ze ook niet.
- De eigenaar zelf: "En het verhaal moet natuurlijk ook leuk blijven, te veel regels maakt het niet perse
  leuker." (PL§aanvulling).
- "Vermijd overcorrectie: regels dienen kwaliteit, niet maximale letterlijke feitelijkheid of een gedwongen
  didactische boodschap." (PL§aanvulling).

Voor de engine: de instructies van schrijver en beoordelaar hebben een versie. Een nieuwe regel is een nieuwe
versie, en die wordt pas gebruikt na een hertest op de vaste voorbeelden (zie 8.7).

---

## 4. De themavervangingstest

### 4.1 De omschrijving in Notion

De test staat op twee plekken, met iets andere woorden.

De eerste keer, bij de afkeuring van Noah A en B (EF§R02):

> "Maak PL-10 toetsbaarder: vervang in gedachten het centrale thema door een ander onderwerp. Blijft de plot en
> uitkomst vrijwel hetzelfde, onderzoek of thema enkel decoratief is. Dit is een heuristiek, geen automatische
> afkeurregel of eis dat baby in elke scène genoemd wordt."

De tweede keer, als stap 3 van de redactionele kwaliteitscontrole (EF§V1·controle):

> "Themavervangingstest (heuristiek bij PL-10): als het centrale thema vervangen kan worden zonder wezenlijke
> verandering van plot of betekenis, onderzoek of de personalisatie slechts decoratief is. Beoordeel het
> geheel, niet elke spread afzonderlijk."

Het verschil tussen de twee:

| | Eerste omschrijving (EF§R02) | Tweede omschrijving (EF§V1·controle) |
| --- | --- | --- |
| Waar let je op | "plot en uitkomst" | "plot of betekenis" |
| Wat onderzoek je dan | of het "thema enkel decoratief is" | of "de personalisatie slechts decoratief is" |

De tweede omschrijving is de nieuwste en staat in de werkstandaard; die geldt. De eerste blijft bruikbaar als
uitleg. De test heet in Notion zowel "themavervangingstoets" (EF§R02) als "themavervangingstest" (EF§R02C,
EF§V1·controle). Dit document gebruikt het tweede woord, net als de opdracht.

### 4.2 Wat de test is, en wat niet

| De test is | De test is niet |
| --- | --- |
| Een hulpmiddel om PL-10 te toetsen: draagt wat er gebeurt bij aan de centrale verhaallijn | Een eigen regel met een eigen nummer |
| Een denkoefening over het hele verhaal | Een telling van hoe vaak de baby wordt genoemd |
| Een aanleiding om te onderzoeken | Een automatische afkeur: "geen automatische afkeurregel" (EF§R02) |
| Voorlopig | Een bewezen methode: "themavervangingstest behouden als voorlopige redactionele heuristiek, niet als harde afkeurregel of verplicht babythema op elke pagina" (EF§R02C) |

Label: VOORLOPIG. De opdracht eist wel dat de test bij elk manuscript wordt gedaan: "Voer ook de
themavervangingstest uit." (Opdracht, 7).

### 4.3 Zo pas je de test toe

De stappen 1 tot en met 6 zijn AFGELEID uit de twee omschrijvingen en uit wat Notion bij de teksten van Noah,
Sophie en Mila over het thema zegt (zie 4.4).

1. **Benoem het centrale thema.** Dat is de gezinsgebeurtenis uit de Story Brief (het veld voor het centrale
   thema), bijvoorbeeld 'er komt een baby' of 'logeren bij oma omdat het broertje geboren wordt'. Het thema is
   niet de hobby van het kind.
2. **Kies een ander onderwerp** dat op dezelfde plek in het verhaal zou kunnen staan. Notion deed dat bij
   Noah A zo: "babysok vervangen door speelgoeddoekje in A, vrijwel zelfde zoektocht" (EF§R02).
3. **Loop het hele verhaal na**, niet spread voor spread: "Beoordeel het geheel, niet elke spread afzonderlijk."
   (EF§V1·controle).
4. **Stel drie vragen.** Verandert de plot (wat er gebeurt en waarom)? Verandert de uitkomst (hoe het
   afloopt)? Verandert de betekenis (waar het verhaal over gaat)?
5. **Trek de conclusie.**
   - Verandert het verhaal wezenlijk, dan stuurt het thema het verhaal. Zo bij Noah C: "Bij themavervanging
     moet de betekenis van deze ontwikkeling veranderen: de baby is niet slechts decor." (EF§R02C).
   - Blijft het verhaal vrijwel gelijk, dan is het thema mogelijk alleen decor. Dat is een reden om verder te
     kijken, geen uitslag.
6. **Onderzoek en leg vast.** Kijk bij een verwisselbaar thema naar de hulpvragen hieronder. Blijkt het thema
   echt decor, dan is dat een bevinding bij criterium 3, met de passages erbij. De ernst bepaalt de beoordelaar;
   bij Noah A en B leidde het tot afkeur.

Hulpvragen, ontleend aan de beoordeling van Noah (EF§R02):

| Vraag | Noah A (afgekeurd) | Noah B (afgekeurd) |
| --- | --- | --- |
| Komt het thema uit zichzelf in de plot voor, of alleen als voorwerp? | "babysokje verbindt oppervlakkig" | "Pop slaapt, daarna gaat het vooral over geluiden en papa." |
| Keert het slot terug naar het thema? | "slot keert niet inhoudelijk terug naar komst baby" | Het slot is een grap met papa op de bank. Het woord baby staat alleen in spread 2 en de pop alleen in spread 2 en 3; in de laatste drie spreads komen ze niet meer voor (eigen waarneming in de tekst) |
| Gaat het over deze gebeurtenis in dit gezin? | "zoektocht weinig relevant voor gezinsuitbreiding" | "toekomstige komst van een baby in dit gezin niet expliciet gemaakt" |
| Is het doel van de ouder terug te zien? | "Onvoldoende vertaald naar herkenbare kennismaking met toekomstige baby." | "Onvoldoende; risico dat het enkel een verhaal over stil spelen wordt, niet over een nieuwe baby." |

Twee waarschuwingen tegen te streng toepassen, beide uit Notion:

- Een scène zonder baby is geen fout: "Tegenvoorbeeld op te strikte toets: een rustige speelscène zonder baby
  kan functioneel zijn binnen een groter thematisch verhaal. Beoordeel altijd het hele verhaal." (EF§R02).
- De baby hoeft niet overal te staan: "Niet iedere spread hoeft de baby te noemen." (EF§R03).

### 4.4 De ankervoorbeelden

Notion geeft bij vijf van de zes teksten een uitspraak over de vraag of het thema het verhaal stuurt. Bij de
drie teksten van Noah en bij Sophie B staat de test er uitdrukkelijk bij. Noah A en Sophie B zijn het negatieve
en het positieve voorbeeld bij de uitleg van de test (EF§R02). De stap in de controle noemt alle drie de teksten
van Noah: "Noah A/B afgekeurd; C met dezelfde input voorlopig geaccepteerd." (EF§V1·controle). En bij de
beoordeling van C staan A en B in dezelfde alinea als de test (EF§R02C). Bij Mila staat alleen de uitkomst,
zonder dat de test bij naam wordt genoemd, in dezelfde woorden als bij Noah C: "de baby is niet slechts decor"
(EF§R03, EF§R02C). Dit zijn de vaste voorbeelden waarmee een beoordelaar getoetst kan worden (zie 9.5).

| Tekst | Uitkomst | Wat Notion zegt |
| --- | --- | --- |
| Noah A, 'Noah en het kleine sokje' | Thema verwisselbaar; afgekeurd | "Negatief voorbeeld: babysok vervangen door speelgoeddoekje in A, vrijwel zelfde zoektocht." (EF§R02) |
| Noah B, 'De zachtste auto van de wereld' | Thema valt weg; afgekeurd | "B (geluidenspel waarbij babythema wegvalt)" (EF§R02C). De eigenaar: "Het babythema komt bijna niet terug, bij B helemaal niet" (EF§R02) |
| Noah C, 'Noah en de kleinste coureur' | Thema stuurt het verhaal; voorlopig geaccepteerd | "C: de vierde auto is bestemd voor de toekomstige baby; Noah ontdekt dat een pasgeboren baby nog niet zelf met auto's kan spelen." en "In tegenstelling tot A (verwisselbaar sokje) en B (geluidenspel waarbij babythema wegvalt) stuurt de gezinsuitbreiding nu het verhaal." (EF§R02C) |
| Sophie B, 'Sophies kleine dierentuin' | Thema stuurt de handeling | "Positieve tegenhanger: Sophie brengt haar dierentuin naar mama omdat mama voor baby zorgt; de specifieke verandering beïnvloedt de actie." (EF§R02) |
| Mila, 'Mila en de dino die wilde logeren' | Thema is de aanleiding | "De komst van het broertje is de aanleiding voor de voorbereiding; de baby is niet slechts decor." (EF§R03) |
| Sophie A, 'Sophie en de pannenkoekentijger' | Geen uitspraak | De test bestond nog niet toen deze tekst werd beoordeeld, en is er later niet op toegepast. Niet in Notion |

De drie teksten van Noah zijn het sterkste materiaal: dezelfde invoer, twee keer afgekeurd en één keer
geaccepteerd. Notion zegt zelf wat dat wel en niet aantoont (EF§R02C):

- "H1 (onvoldoende input): als noodzakelijke verklaring voor afkeuring bij deze specifieke test weerlegd door
  acceptatie van C met dezelfde input."
- "H2 (thematische prioritering): ondersteund door inhoudelijke vergelijking en beoordeling C; causaliteit niet
  bewezen omdat plot en briefing tegelijk veranderden."
- "H3 (te sterke vereenvoudiging): nog niet afzonderlijk getoetst"

De test is dus één keer door één persoon op één profiel met succes gebruikt. Meer bewijs is er niet.

### 4.5 Vastleggen

Notion zegt niet hoe de uitkomst wordt vastgelegd. VOORSTEL (zie VR-26): de beoordelaar legt bij elk manuscript
vast:

| Veld | Inhoud |
| --- | --- |
| `central_theme` | Het thema zoals het in de Story Brief staat |
| `replacement` | Het onderwerp waardoor het in gedachten is vervangen |
| `what_changes` | In twee of drie zinnen: wat er aan plot, uitkomst en betekenis verandert |
| `outcome` | Eén van drie: `functional` (het thema stuurt het verhaal), `doubt` (twijfel; verder onderzoeken), `decorative` (het thema is decor) |
| `passages` | De passages waarop het oordeel steunt |

Bij `decorative` hoort altijd een bevinding bij criterium 3. Bij `doubt` beslist de beoordelaar na het
onderzoek van stap 6; blijft de twijfel, dan is dat een open punt voor een mens (zie 8.5). De uitkomst alleen
keurt nooit af: dat doet de bevinding die eruit volgt.

---

## 5. Leeftijds- en lengteprofielen

### 5.1 De profielen in Notion

De Master geeft drie profielen onder de kop "Kandidaat redactionele lengteprofielen V0.1 (eigen voorstel, niet
vastgesteld wetenschappelijk optimum; [de eigenaar] vraagt dit vast te stellen, verdere pilot nodig)" (M§C):

| Leeftijd | Verhaalspreads | Totaal woorden (streefgebied) | Gebruik (letterlijk) |
| --- | --- | --- | --- |
| 2 | 6–8 | 150–250 | "Korte concrete handelingen, geluiden, herhaling, weinig tekst per beurt" |
| 3 | 8–10 | 200–320 | "Eenvoudige plot, iets meer dialoog" |
| 4–5 | 8–10 | 280–480 | "Rijkere dialoog, motieven en gevoelens, meer narratieve ontwikkeling" |

Het Editorial Framework herhaalt de getallen en de status: "Leeftijdsafhankelijke streefgebieden zijn
kandidaatontwerp (2 jaar 150–250; 3 jaar 200–320; 4–5 jaar 280–480 woorden per verhaal, met variabele
spreads). Geen hard wetenschappelijk optimum; behoud originele tekst en toets voorleeskwaliteit en
beeld/tekstbalans." (EF§16-12).

Label: VOORLOPIG. Bron: de Master van 16 december 2026, sectie C. De opdracht van de eigenaar zegt hoe ze
gebruikt worden: "Gebruik de bestaande leeftijdsprofielen als configureerbare streefwaarden, niet als blind
toegepaste harde normen." (Opdracht, 7).

Voor welke leeftijden: de vragenlijst kent alleen 2, 3, 4 en 5 jaar: "2/3/4/5 jaar; anders → buiten pilot (R)."
(VL§V1.1). Voor een andere leeftijd wordt geen manuscript gemaakt; zie specificatie 01 (GAP-08).

### 5.2 Hoe de getallen bedoeld zijn

Alle zinnen hieronder staan in de Master (M§C).

- Het totaal geldt voor het hele verhaal, niet per pagina: "Gemiddelde is totaal gedeeld door werkelijk aantal
  verhaalspreads, niet een vaste hoeveelheid op elke pagina; bijvoorbeeld 319/8 ≈ 40."
- Er is een richtwaarde per spread, genoemd naar de twee voorbeeldboeken: "Richtwaarde voor teksthoudende
  Sophie-spreads circa 30–55 woorden; Noah circa 20–40."
- Niet elke spread hoeft even vol te zijn, en niet elk boek even lang: "Een enkele korte of woordloze spread
  mag, als beeld de handeling kan dragen en de plot begrijpelijk blijft; geen verplichting om elke spread tekst
  te geven of elk boek exact evenveel woorden."
- Langer mag alleen met een reden: "Langere tekst alleen bij aantoonbaar redactioneel doel en leesbare layout."
- Meer is niet beter: "Meer woorden is geen kwaliteitsmaat."
- De telling gaat over het verhaal, niet over het gedrukte boek: "Dit betreft narratieve spreads, niet fysieke
  paginatelling; front-/backmatter en drukkerimpositie apart."
- Niets hiervan is bewezen: "Geen commercieel/ontwikkelingsresultaat bewezen."

AFGELEID:

| Onderwerp | Afleiding |
| --- | --- |
| Richtwaarde per spread voor 2 jaar | 20–40 woorden (de waarde die Notion bij Noah noemt; Noah is 2) |
| Richtwaarde per spread voor 4–5 jaar | 30–55 woorden (de waarde die Notion bij Sophie noemt; Sophie is 5) |
| Richtwaarde per spread voor 3 jaar | Niet in Notion (zie VR-08) |
| Gemiddelde per spread dat uit de tabel volgt | 2 jaar: van 150/8 ≈ 19 tot 250/6 ≈ 42. 3 jaar: van 200/10 = 20 tot 320/8 = 40. 4–5 jaar: van 280/10 = 28 tot 480/8 = 60 |
| Spread zonder tekst | Telt mee als verhaalspread in het aantal spreads en in het gemiddelde, maar niet voor de richtwaarde per spread (die gaat over "teksthoudende" spreads) |

### 5.3 De telregel

Letterlijk: "Telling op basis van handmatig overgenomen zichtbare tekst en exacte Notion-manuscripten;
Nederlandse woordtokens inclusief interne apostrof/koppelteken, interpunctie niet apart, titel uitgesloten."
(M§C). Label: VOORLOPIG (het is de meetmethode bij een voorlopig voorstel).

In gewone woorden: een woord is een rij letters of cijfers. Een apostrof of een koppelteken ín het woord hoort
erbij. Leestekens tellen niet. De titel telt niet mee.

| Voorbeeld uit de teksten | Telt als |
| --- | --- |
| `auto's`, `papa's` | 1 woord |
| `héél`, `dát`, `WÈÈÈÈH`, `BROEM!` | 1 woord |
| `‘Alweer?’` | 1 woord |
| `…` (beletselteken), `!`, `?`, aanhalingstekens | 0 woorden |
| De titel van het boek | telt niet mee |

AFGELEID, als uitvoerbare vorm (een reguliere expressie, toe te passen op de tekst van één spread zonder
opmaaktekens):

```text
[0-9A-Za-zÀ-ÖØ-öø-ÿ]+(?:['’\-][0-9A-Za-zÀ-ÖØ-öø-ÿ]+)*
```

Deze vorm is nagerekend: hij geeft voor alle veertien spreads van Sophie A en Noah C precies de getallen die de
Master noemt (35, 38, 39, 35, 44, 39, 48, 41 en 29, 34, 33, 34, 31, 27). Dat is het enige bewijs dat de
uitleg klopt; de Master geeft zelf geen formule. Wat de regel doet in gevallen die in de zes teksten niet
voorkomen (een losse apostrof zoals in ''s avonds', een getal met een komma), staat in VR-12.

Wat wordt geteld: alleen de verhaaltekst van de spreads. Niet de titel, niet de opdracht voorin, niet de tekst
op de kaft.

### 5.4 Geen vast woordenaantal, of toch streefgebieden: wat geldt

Oudere zinnen zeggen dat er geen vast woordenaantal is:

| Datum | Zin | Bron |
| --- | --- | --- |
| 13 december | "Geen vaste woordenaantallen, spanningcurve of verplichte moraal zonder toetsing." | PL§fase3 |
| 13 december | "geen verplicht emotioneel dieptepunt, spread 8 of woordenaantal" | EF§3.1 |
| 13 december | "Geen vaste spanningscurve, woordenaantal per leeftijd of verplicht emotioneel dal." | EF§V1·sturing |
| 13 december | "Lengte en structuur flexibel binnen later vast te stellen boekformaat." | EF§V1·schrijfopdracht |

Nieuwere zinnen (16 december) geven streefgebieden (5.1).

**Wat geldt: de streefgebieden van 16 december, gebruikt als richtwaarde.** Drie redenen:

1. De Master is nieuwer en gaat voor (zie 1.2). De aanvulling bovenaan het Editorial Framework verwijst er
   zelf naar.
2. De zinnen spreken elkaar bij nader inzien niet tegen. De oude zinnen wijzen een *vaste* norm af. De nieuwe
   noemen zichzelf "kandidaatontwerp" en "Geen hard wetenschappelijk optimum" (EF§16-12), en verplichten niet
   tot "exact evenveel woorden" (M§C). Een streefgebied is geen vast woordenaantal.
3. De opdracht van de eigenaar kiest dezelfde lezing: streefwaarden, geen harde normen.

Voor de engine (AFGELEID, tenzij anders vermeld):

| Situatie | Gevolg |
| --- | --- |
| Totaal aantal woorden binnen het streefgebied | Geen melding |
| Totaal boven het streefgebied, of een spread ruim boven de richtwaarde | Een signaal voor de beoordelaar. Die weegt of er een redactioneel doel is; dat doel wordt vastgelegd. Zonder doel is het een bevinding bij criterium 4 |
| Totaal onder het streefgebied, of een heel korte spread | Een signaal, geen fout. Kort mag |
| Aantal spreads buiten het profiel | Een signaal, geen fout. Het aantal spreads volgt uit het verhaal, niet uit het drukformaat (zie 6.5) |
| De tekst past niet in de tekstzone bij de vaste lettergrootte | Dit is wel hard: "unreadable/overflowing text" is een harde fout (M§H). De oplossing is een redactionele revisie of een andere indeling, nooit zelf inkorten of de letter verkleinen (zie 6.7) |
| Een bestaand goedgekeurd verhaal langer maken | Niet stilzwijgend: "Gebruik voor webshopvoorbeelden voorlopig de bestaande 8/6 goedgekeurde tekstspreads, geen stilzwijgende uitbreiding." (M§C) |

De Master noemt voor dit onderwerp een eigen controle: "QA-NEW02 age/length/read-aloud and text-zone fit"
(M§H). Hoe die controle beslist, staat er niet bij; de tabel hierboven is de uitwerking van deze specificatie.

Een signaal over de lengte houdt het manuscript dus nooit op zichzelf tegen. Dat past bij de waarschuwing uit
de bronnencheck: er is "Geen direct bewijs voor ideale spanningscurve, humorfrequentie, exact woordenaantal per
leeftijd" (EF§3.1).

### 5.5 Oudere en externe getallen

Deze getallen staan ook in Notion. Ze gelden niet; ze staan hier zodat niemand ze voor de norm aanziet.

| Getal | Bron | Status |
| --- | --- | --- |
| "Voor 3–4 jaar startdoel 250–400 woorden; 2–3 jaar 120–250; 4–5 jaar 350–600. Interne proefbandbreedtes, geen wetenschappelijke normen." | BP§H4 | HYPOTHESE (historisch; vervangen door 5.1) |
| "24 binnenpagina's, 10 story-spreads als voorlopig formaat, drukkerpaginering exact verifiëren." | BP§H4 | HYPOTHESE (historisch) |
| "10–12 story spreads als voorbeelddoel, definitieve omvang later." | VL§V1 | HYPOTHESE (historisch) |
| Acht spreads bij Sophie: "Beide acht verhaalspreads (testformaat, niet definitief)" | EF§3.2 | Proefkeuze |
| Zes spreads bij Noah: "Beide zes spreads, bewust korter dan Sophie (proefkeuze, geen bewezen leeftijdsnorm)." | EF§S02 | Proefkeuze |
| Acht spreads bij Mila: "Acht spreads als testkeuze." | EF§S03 | Proefkeuze |
| Uitgeversadvies (Penguin): "reguliere fictieprentenboeken meestal 32 pagina's, 500–1000 woorden; tekst en beeld vullen elkaar aan." | M§C | Achtergrond; Notion noemt het "Uitgeversvakadvies, geen optimale leeftijdsspecifieke norm of wetenschappelijk experiment." |
| Drie andere uitgevers en dienstverleners: hooguit 500 woorden voor 2–5 jaar, onder 1000 woorden, 250–500 woorden voor 1–3 jaar | M§C | Achtergrond; richtlijnen van uitgevers, geen norm |

Eigen waarneming: de profielen van Notion (150 tot 480 woorden) liggen onder het advies van Penguin voor gewone
prentenboeken (500 tot 1000 woorden) en binnen de grens van hooguit 500 woorden die een andere uitgever voor
2–5 jaar noemt. Notion legt zelf geen verband tussen de profielen en deze bronnen. Het formaat is ook kleiner:
6 tot 10 verhaalspreads, waar de oude blauwdruk "12–14 spreads gebruikelijk" noemt (BP§H3).

### 5.6 Zinslengte, woordenschat en herhaling

Notion geeft hiervoor geen getallen. Wat er wel staat:

| Onderwerp | Wat Notion zegt | Status |
| --- | --- | --- |
| Taalniveau | "Houd de taal levendig, concreet en passend bij de leeftijd." (EF§V1·schrijfopdracht). "Geen verbod op alle moeilijke woorden." (EF§V1·controle) | VOORLOPIG |
| Per leeftijd | De kolom 'Gebruik' in 5.1: bij 2 jaar korte handelingen, geluiden en herhaling; bij 3 jaar een eenvoudige plot; bij 4–5 jaar meer dialoog, motieven en gevoelens | VOORLOPIG |
| Herhaling | Een optionele techniek (EF§V1·sturing). Historisch: "2–3 betekenisvolle herhalingen" (BP§H4) | Optioneel; het getal is HYPOTHESE |
| Bewijs | "Voor humor/taalniveau later gerichter toetsen." (EF§3.1). "geen vaste norm voor tweejarigen uit dit onderzoek" (EF§3.1) | Open |
| Zinslengte in woorden | Niet in Notion | — |
| Woordenlijst of maximale woordlengte | Niet in Notion | — |
| Aantal alinea's per spread | Niet in Notion | — |

Wat de zes teksten zelf laten zien, is gemeten voor dit document (9.4). Die getallen beschrijven zes teksten;
het zijn geen normen. Een voorstel om ze als signaal te gebruiken staat in VR-09.

### 5.7 Als instelling

De opdracht vraagt de profielen als instelbare streefwaarden. VOORSTEL voor de vorm (de sleutels zijn een
voorstel; de getallen en de teksten bij `use` komen uit de Master). Eén ding is AFGELEID: de Master noemt de
richtwaarde per spread bij Noah (20–40) en bij Sophie (30–55), niet bij een leeftijd. Dat ze hier bij het
profiel van 2 jaar en van 4–5 jaar staan, is de afleiding van 5.2. Voor 3 jaar geeft Notion geen richtwaarde
per spread; daar staat `null` tot over het voorstel van VR-08 (20–40) is beslist.

```json
{
  "length_profiles_version": "V0.1-kandidaat",
  "source": "Master Production Standard & Handover V1.1, sectie C, 16-12-2026",
  "status": "VOORLOPIG",
  "counting_rule": "master-c-2026-12-16",
  "profiles": {
    "age_2": {
      "ages": [2],
      "story_spreads": [6, 8],
      "total_words": [150, 250],
      "words_per_text_spread_guide": [20, 40],
      "use": "Korte concrete handelingen, geluiden, herhaling, weinig tekst per beurt"
    },
    "age_3": {
      "ages": [3],
      "story_spreads": [8, 10],
      "total_words": [200, 320],
      "words_per_text_spread_guide": null,
      "use": "Eenvoudige plot, iets meer dialoog"
    },
    "age_4_5": {
      "ages": [4, 5],
      "story_spreads": [8, 10],
      "total_words": [280, 480],
      "words_per_text_spread_guide": [30, 55],
      "use": "Rijkere dialoog, motieven en gevoelens, meer narratieve ontwikkeling"
    }
  },
  "outside_range": "signal"
}
```

Regels bij deze instelling (VOORSTEL):

- Het profiel volgt uit de leeftijd in hele jaren uit de intake. Zegt de ouder 'bijna 4', dan blijft het
  profiel dat van 3 jaar; de opmerking gaat als context mee naar schrijver en beoordelaar. De vragenlijst zegt
  hierover alleen: "leeftijd in halve jaren niet noodzakelijk, eventueel 'bijna 4' als ouder dat aangeeft."
  (VL§V1.1). Zie VR-22 en specificatie 01 (GAP-11).
- De instelling heeft een versie. Elk manuscript legt vast met welke versie het is geschreven en beoordeeld.
- Een experimentele versie van de profielen wordt niet vanzelf de productieversie (zie 8.7).
- `outside_range` kent in deze fase alleen de waarde `signal`. Een waarde die blokkeert, is een besluit van de
  eigenaar.

### 5.8 Wat er nog gemeten moet worden

De Master noemt zelf wat nodig is om de profielen vast te stellen: "Meten: woorden per spread/boek, leesduur
hardop, natuurlijke pauzes, begrip, interesse in omslaan, ouder-/kindfeedback, herleesplezier; test korte en
langere versies met dezelfde plot, leeftijd en beeldkwaliteit." (M§C).

| Meting | Kan de engine het | Opmerking |
| --- | --- | --- |
| Woorden per spread en per boek | Ja, met de telregel | Wordt bij elke manuscriptversie vastgelegd |
| Leesduur hardop, natuurlijke pauzes | Nee | Vraagt een mens die voorleest (VR-33) |
| Begrip, interesse in omslaan, plezier bij herlezen | Nee | Vraagt kinderen en ouders |
| Korte en langere versie van hetzelfde verhaal vergelijken | De engine kan beide versies maken en bewaren | Het oordeel vraagt mensen |

### 5.9 De zes teksten naast de profielen

Eigen vergelijking (de telling is die van 5.3; de teksten staan in hoofdstuk 9).

| Tekst | Leeftijd | Spreads (profiel) | Woorden (streefgebied) | Kortste en langste spread (richtwaarde) | Binnen het profiel |
| --- | --- | --- | --- | --- | --- |
| Sophie A | 5 | 8 (8–10) | 319 (280–480) | 35 en 48 (30–55) | Ja |
| Sophie B | 5 | 8 (8–10) | 301 (280–480) | 33 en 42 (30–55) | Ja |
| Mila | 4 | 8 (8–10) | 291 (280–480) | 28 en 52 (30–55) | Totaal ja; spread 5 ligt met 28 woorden net onder de richtwaarde |
| Noah C | 2 | 6 (6–8) | 188 (150–250) | 27 en 34 (20–40) | Ja |
| Noah A (afgekeurd) | 2 | 6 (6–8) | 140 (150–250) | 17 en 28 (20–40) | Nee: totaal onder 150; spread 1 onder 20 |
| Noah B (afgekeurd) | 2 | 6 (6–8) | 123 (150–250) | 18 en 23 (20–40) | Nee: totaal onder 150; spread 3 en 4 onder 20 |

Drie kanttekeningen:

- De profielen zijn op 16 december opgesteld nadat Sophie A en Noah C waren geteld ("Gemeten bestaande
  manuscriptlengtes: Sophie A 319 woorden / 8 spreads, Noah C 188 / 6.", EF§16-12). Dat de teksten binnen de
  profielen vallen, is dus geen onafhankelijk bewijs.
- Noah A en B zijn afgekeurd om het thema. De lengte wordt in de beoordeling niet als reden genoemd.
- Er is één tegenvoorbeeld van te veel tekst: een proefbeeld waarop het beeldmodel zelf een nieuwe tekst van 116
  woorden zette, "circa 2,9 keer de gemiddelde Sophie-spread. 8 zulke spreads = 928 woorden, 10 = 1160." (M§C).
  Zie 6.6.

Voor 3 jaar bestaat geen tekst. Het profiel van 3 jaar is het enige dat nergens aan is getoetst: "Leeftijd 3
niet rechtstreeks getest in deze schrijfronde." (EF§V1·status).

---

## 6. Manuscriptstructuur en -integriteit

### 6.1 De eenheden

| Eenheid | Wat het is | Bron |
| --- | --- | --- |
| Verhaalspread | Twee pagina's naast elkaar: één opengeslagen boek, één beeld in de verhouding 2:1, één moment van het verhaal. Dit is de eenheid waarin Notion schrijft, telt en tekent | Alle zes teksten staan in Notion onder kopjes 'Spread 1', 'Spread 2' en zo verder. De template: "Create one flat full-bleed 2:1 double-page spread of the Dutch picture book [TITLE], spread [INDEX]." (M§F) |
| Pagina-omslag | De overgang van de ene verhaalspread naar de volgende. Elke nieuwe spread is een omslag. Criterium 2 gaat hierover | "wil je doorlezen/pagina omslaan?" (EF§RUB) |
| Alinea | Een blokje tekst binnen een spread, vaak één zin of één uitspraak. De indeling in alinea's hoort bij het manuscript | "Exact original paragraph breaks remain in Editorial Framework; use that source for layout." (M§G) |
| Regel | Waar een regel eindigt binnen een alinea. Dat kiest de opmaak, niet het manuscript | "Links uitgelijnd, rustige ragged right, natuurlijke regeleinden, duidelijke alinea-afstanden" (VF§L4) |
| Fysieke pagina | Een pagina van het gedrukte boek. Daar gaat het manuscript niet over | "Dit betreft narratieve spreads, niet fysieke paginatelling; front-/backmatter en drukkerimpositie apart." (M§C). De opdracht: "Verwar fysieke paginatelling niet met het aantal verhaalspreads." (Opdracht, 3) |

Label voor de spread als eenheid: VASTGESTELD (de Master telt en ontwerpt per spread). Het aantal spreads per
boek is een streefwaarde (5.1).

### 6.2 Hoe de tekst over de spreads is verdeeld

- **De schrijver schrijft per spread.** De tekst van een spread hoort bij het ene moment dat het beeld laat
  zien. De template vraagt per spread één moment: "SCENE: [ONE CONCRETE NARRATIVE BEAT, LOCATION, ACTION,
  EMOTION, BODY LANGUAGE, GAZE, FRAMING]." (M§F). Historisch stond het er zo: "Per spread één duidelijke
  verandering of verhaalbeat" (BP§H4).
- **De tekst van een spread staat bij elkaar, links.** De standaard is "tekst links, primaire verhalende actie
  rechts, als standaard" (VF§L4). Het manuscript verdeelt de tekst dus niet over een linker- en een
  rechterpagina. Hoe de tekstzone eruitziet, staat in specificatie 03 (deel 6).
- **De alinea's liggen vast, de regels niet.** Een alinea-einde is een keuze van de schrijver: het bepaalt het
  ritme bij het voorlezen. De controle op de exacte tekst kijkt er ook naar: "punctuation/paragraph checks"
  (M§H). Waar een regel binnen een alinea afbreekt, kiest de opmaak.
- **Elke spread brengt iets nieuws.** Voor het beeld is dat een besluit van de eigenaar: "Geef elke spread een
  nieuwe betekenisvolle prikkel." (M§D). AFGELEID: het manuscript moet het beeld daarvoor per spread een eigen
  handeling of wending geven. Twee spreads waarin hetzelfde gebeurt, geven twee bijna gelijke beelden. De
  controle op het beeld heet in de Master "QA-NEW04 meaningful new narrative moment versus near-duplicate"
  (M§H).
- **De volgorde is die van het verhaal.** Spreads hebben een doorlopend nummer vanaf 1.

De zes teksten in Notion hebben 4 tot 8 alinea's per spread en geen enkele harde regelovergang binnen een
alinea (eigen telling, zie 9.3).

### 6.3 Een spread zonder tekst

Notion staat het toe, onder voorwaarden:

- "Een tekstloze spread kan als narratief gemotiveerde keuze." (EF§16-12).
- In het leidende blok van het Visual Framework van 16 december: "Variatie per spread en optioneel woordloze
  full-art spreads." (VF§LA).
- "Een enkele korte of woordloze spread mag, als beeld de handeling kan dragen en de plot begrijpelijk blijft;
  geen verplichting om elke spread tekst te geven of elk boek exact evenveel woorden." (M§C).
- De Master noemt full-art (de hele spread is beeld) een keuze: "Full-art spread is expliciet optioneel
  layouttype, alleen bij bewuste narratieve keuze." (M§D). Over tekst zegt die zin niets. Alleen het Visual
  Framework noemt full-art samen met woordloos (VF§LA). Zie ook specificatie 03 (3.3 en deel 11, punt 9).

Label: VASTGESTELD dat het mag, als bewuste keuze voor het verhaal (EF§16-12, VF§LA). De voorwaarden 'een
enkele' en 'het beeld draagt de handeling' staan alleen in sectie C van de Master, die 'meting en voorlopig
voorstel' heet: VOORLOPIG. In de zes teksten komt een spread zonder tekst niet voor; het is dus nooit beproefd.

Wat eruit volgt (AFGELEID): het is een uitzondering ("Een enkele"), het is een bewuste keuze met een reden, het
beeld moet de handeling dragen, en het verhaal moet zonder die tekst te volgen blijven.

VOORSTEL voor het manuscript: een spread zonder tekst heeft een lege tekst en twee verplichte velden: de reden
(waarom hier geen woorden) en wat het beeld moet laten zien. De beoordelaar toetst beide bij criterium 2 en 3.
Meer dan één spread zonder tekst in een boek is een signaal voor de beoordelaar. Hoe de opmaak en de prompt
ermee omgaan, staat in specificatie 03 (deel 11, punt 8 en 9). Zie VR-11.

### 6.4 Titel en ondertitel

Wat Notion zegt:

| Onderwerp | Notion | Bron |
| --- | --- | --- |
| Elk verhaal heeft een titel | Alle zes teksten hebben er een (zie 9.1) | EF |
| De titel telt niet mee in het woordenaantal | "titel uitgesloten" | M§C |
| De titel moet kloppen | "Ontwerp vanuit goedgekeurd manuscript en Story Bible. Hoofdpersoon, titel en kerngebeurtenis moeten juist zijn" | VF§4.5D (CV-01) |
| De naam valt op, de ondertitel is optioneel | "Naam prominent, verhaaltitel groot genoeg, subtitel alleen indien deze betekenis toevoegt. Siblinggebeurtenis moet voor ouder duidelijk zijn via tekst en/of beeld." | VF§4.5D (CV-04) |
| Het ene uitgewerkte voorbeeld | "Voor Sophie: Sophie en de pannenkoekentijger / Een verhaal over grote zus worden." | VF§4.5D (CV-04) |
| De titel wordt exact gezet en nooit ingekort | "Exacte Unicode-tekst, geen afbreekfouten/overlap, optische centrering, maat/regelafstanden passend. Lange namen/titels via typografische varianten, nooit afkappen." | VF§4.5D (CV-09) |
| De kaft verwijst naar het manuscript | De Cover Brief heeft de velden `manuscript_version`, `title` en `optional_subtitle` | VF§4.5E |

Label: het Cover Design Framework is V0.1 en VOORLOPIG; de titel en ondertitel van Sophie zijn een uitgewerkt
voorbeeld.

Niet in Notion: wie de titel schrijft, of de naam van het kind in de titel moet staan, hoe lang een titel mag
zijn, en wie de ondertitel bedenkt. Eigen waarneming: vijf van de zes titels bevatten de naam van het kind; de
zesde ('De zachtste auto van de wereld') niet.

VOORSTEL (zie VR-15):

- De titel is een veld van de manuscriptversie. De schrijver stelt hem voor; de beoordelaar beoordeelt hem mee.
  Zo ligt de titel tegelijk met de tekst vast en heeft de kaft één bron.
- Voor de titel en de ondertitel gelden dezelfde harde randvoorwaarden als voor het verhaal (3.2): de juiste
  naam, geen onthulling zonder akkoord, geen uitgesloten onderwerp, geen verzonnen feit.
- De ondertitel is optioneel. De schrijver mag er een voorstellen die de gezinsgebeurtenis noemt. Woorden als
  'grote zus' of 'grote broer' gebruikt hij alleen als de aanspreekvorm van het kind dat toelaat (zie 7.9).
- Een titel wordt nooit afgekapt om te passen. Past hij niet, dan volgt een andere zetting of een redactionele
  revisie.

### 6.5 Tekst buiten het verhaal, en het aantal pagina's

Over een opdracht voorin, een titelpagina, een colofon, een slotpagina of een tekst op de achterkant zegt
Notion niets: niet in Notion. De enige zin is dat het apart staat: "front-/backmatter en drukkerimpositie
apart" (M§C). Ook de vragenlijst vraagt geen persoonlijke boodschap of opdracht.

In de repository bestaan er al velden voor in de opmaak van een boek: titel, ondertitel, opdracht, slottekst
en tekst op de achterkant (`title`, `subtitle`, `dedication`, `closing_text`, `back_text`; gelezen op
18-12-2026). Dat is bestaande code, geen besluit over de inhoud.

VOORSTEL (zie VR-16 en VR-17):

- De verhaalmodule levert alleen de titel, eventueel een ondertitel, en de verhaalspreads. Een opdracht, een
  slottekst en een achterkanttekst schrijft de engine in deze fase niet zelf.
- Zijn die velden leeg, dan blijven ze leeg. De engine vult geen pagina's met verzonnen tekst. De opdracht van
  de eigenaar: "Voeg geen geforceerde verhaaltekst of betekenisloze pagina’s toe om een drukformaat te vullen."
  (Opdracht, 3).
- Vult een mens zo'n veld in, dan wordt die tekst net zo exact gezet als het verhaal.
- Het aantal verhaalspreads volgt uit het verhaal en het leeftijdsprofiel, niet uit het aantal pagina's dat de
  drukker vraagt. Acht verhaalspreads zijn 16 pagina's, zes zijn er 12; het werkdoel van de opdracht is 24
  fysieke pagina's. Hoe de rest wordt gevuld, hoort bij het paginaplan (specificatie 03, deel 11, punt 10).
  Het manuscript wordt daarvoor nooit opgerekt.

### 6.6 De gedrukte tekst is exact het vastgelegde manuscript

Dit is de strengste regel van dit document. Label: VASTGESTELD. De bronnen:

| Wat | Letterlijk | Bron |
| --- | --- | --- |
| Het beeldmodel schrijft geen tekst | "Beeldmodel schrijft nooit zelfstandig verhaaltekst." | M§B |
| Het beeldmodel herschrijft niet | "Beeldmodel mag manuscript niet herschrijven, concrete prompt bevat exacte tekst." | EF§16-12 |
| Elke prompt bevat de exacte tekst | "elke concrete prompt bevat exact goedgekeurde tekst, geen oningevulde placeholders" | VF§LA |
| Letter voor letter | "In manual preview render the exact approved Dutch text below, letter for letter, with consistent dark chocolate-brown classical serif, natural line breaks and stable margins, no omitted/added words." | M§F |
| Geen parafrase | "[EXACT MANUSCRIPT SPREAD — no paraphrase; never let image model author copy]" | M§F |
| De opmaak zet de tekst, apart van het beeld | "The production renderer will typeset the exact approved text separately." | M§F |
| Waarom | "Productie-default: artwork zonder tekst, daarna deterministische typesetting met goedgekeurd font en bronmanuscript; dit voorkomt spellingdrift en maakt correcties onafhankelijk van illustraties." | VF§L5 |
| Er is een eigen controle voor | "QA-NEW01 exact source text comparison (no invented passages, punctuation/paragraph checks)" | M§H |
| Een gewijzigd manuscript is een harde fout | "hard failures include wrong identity/role/baby phase, altered manuscript" | M§H |
| Een open invulveld telt nooit als goedgekeurd | "QA-NEW06 no unresolved placeholders or unknown canonical asset treated as approved" | M§H |
| De opmaak kort niet in | "nooit zelfstandig manuscript inkorten" | VF§L4 |
| Niet stil aanpassen | "Niet stilzwijgend het manuscript aanpassen." | VF§AS |
| Geen ander verhaal zonder nieuwe versie | "Never switch to dino plot without deliberate new version." | M§G |

De opdracht van de eigenaar eist hetzelfde bij de opmaak ("Exacte manuscripttekst.", Opdracht, 10) en noemt als
verplichte test: "Exacte transcriptie van manuscript naar PDF." (Opdracht, 14). De werkafspraken van de
repository sluiten erop aan: "Niets wordt stilletjes vervangen." (CLAUDE.md).

**Het voorval waar de regel uit voortkomt.** Op 16 december legde Notion vast dat een proefbeeld van Sophie een
eigen tekst droeg:

- "Nieuwe slaapkamerillustratie IMG_8990.webp bevat niet het geaccepteerde manuscript; de tekst is nieuw."
  (M§C).
- Notion noemt als aanleiding een prompt met open invulvelden: "Gemini-prompt voor Sophie bevatte invulvelden
  voor scène en tekst." en "De prompt was onvoldoende ingevuld." (M§C). Wat er precies is verstuurd, staat niet
  vast: "Niet vastgesteld wat precies naar Gemini is gestuurd." (M§C).
- De nieuwe tekst was niet alleen anders, maar ook inhoudelijk fout: "tekst beschrijft zorgen die verdwijnen en
  belooft pannenkoeken morgen. Dit wijkt inhoudelijk af van de oorspronkelijke spread 1 en introduceert de
  tijgertekening vóór het verhaal die de volgende ochtend laat ontstaan." (M§C). Zorgen die verdwijnen en een
  belofte voor morgen zijn precies wat de redactionele regels verbieden (zie 7.4).
- De tekst was veel te lang: 116 woorden op één spread (M§C).
- Het besluit: "Niet als goedgekeurde spread gebruiken." (M§C), en "niet goedgekeurd als revisie" (EF§16-12).

Die tekst van 116 woorden staat zelf niet in Notion; alleen de beschrijving. De les die Notion eruit trekt:
"Geen invulvelden in een prompt voor een specifieke spread." (M§F).

AFGELEID voor het manuscript zelf: een tekst waarin nog een invulveld staat (een veldnaam tussen rechte haken
of accolades, of een lege plek waar een naam hoort) wordt niet vastgelegd. Code kan dat controleren. In de zes
voorbeeldteksten komt geen rechte haak of accolade voor.

### 6.7 Wat 'exact' betekent, en wat er gebeurt als de tekst niet past

Notion omschrijft 'exact' als: geen verzonnen passages, en controle van leestekens en alinea's (M§H); geen
weggelaten of toegevoegde woorden (M§F); voor de kaft "Exacte Unicode-tekst" (VF§4.5D). Een technische
definitie geeft Notion niet.

VOORSTEL, gelijk aan specificatie 03 (deel 11, punt 22) en hier uitgewerkt voor het manuscript (zie VR-13):

1. **Eén vaste vorm.** De tekst van een spread is een rij alinea's. Tussen twee alinea's staat precies één lege
   regel. Binnen een alinea staat geen regelovergang. Er staan geen spaties aan het begin of einde, en geen
   dubbele spaties.
2. **De tekens blijven zoals de schrijver ze schreef.** De engine 'verbetert' geen aanhalingstekens,
   apostroffen, accenten of hoofdletters. In de zes teksten staan gekrulde enkele aanhalingstekens om wat
   iemand zegt, een rechte apostrof in `auto's`, het beletselteken als één teken, en accenten voor nadruk
   (`héél`, `dát`). Dat hoort allemaal bij de tekst.
3. **Een vingerafdruk per spread en voor het geheel.** Van de vaste vorm wordt een hash berekend (sha256 over
   de tekst in UTF-8). De zes voorbeeldbestanden laten zien hoe (zie 9.2).
4. **Vergelijken na dezelfde opschoning.** De bestaande opmaak schoont tekst op weg naar de pagina op
   (`print_text` in `engine/typeset.py`, gelezen op 18-12-2026): een letter met een los accent wordt één teken,
   elk soort regeleinde wordt een gewone Enter, onzichtbare stuurtekens verdwijnen, bijzondere spaties worden
   een gewone of een harde spatie, en witruimte aan het begin en einde vervalt. De opgeslagen tekst verandert
   daarbij niet. De controle vergelijkt de gezette tekst met het manuscript nadat beide die opschoning hebben
   gehad. Elk verschil daarna in een zichtbaar teken, een leesteken of een alinea-einde blokkeert. Regeleinden
   die de opmaak kiest, tellen niet.
5. **Een manuscript dat door de opschoning zou veranderen, wordt niet vastgelegd.** Dan zit er een onzichtbaar
   teken, een bijzondere spatie, een los accent of een afwijkend regeleinde in, en dat hoort de schrijfstap al
   op te lossen. Hetzelfde geldt voor een teken dat het lettertype van het boek niet kan drukken; dat meldt de
   bestaande controle `fonts.unprintable_characters`. Voor de zes voorbeeldteksten is beide nagegaan: de
   opschoning laat ze ongemoeid en het lettertype in de repository kan elk teken drukken (zie 11.1).

**Als de tekst niet past.** De regels uit Notion:

- De letter wordt niet kleiner: "Meer tekst mag niet automatisch leiden tot steeds kleinere letters; ontwerp of
  manuscript redactioneel reviseren." (M§D).
- De volgorde van oplossingen: "Lettergrootte per boek stabiel; bij overflow eerst tekstkader,
  alinea-/regelverdeling of goedgekeurde redactionele revisie aanpassen; nooit zelfstandig manuscript
  inkorten." (VF§L4).
- Tekst die overloopt of onleesbaar is, is een harde fout voor het boek (M§H).

AFGELEID voor de keten: de opmaak probeert eerst het tekstkader en de regelverdeling. Lukt dat niet, dan gaat
er een bevinding terug naar de redactie ('de tekst van spread N past niet'), en volgt een gewone redactionele
revisie: een nieuwe manuscriptversie, opnieuw beoordeeld. De opmaak verandert zelf geen woord. Zie VR-27.

### 6.8 Wat 'vastgelegd' betekent

Notion gebruikt meer woorden voor hetzelfde: "goedgekeurd manuscript" (VF§L6), "exact approved text" (M§F),
"Approved source manuscripts (unchanged)" (M§G). In het promptmanifest heet het veld `manuscript_version`
(M§F). De opdracht spreekt van "Vastlegging van een versiegebonden manuscript." (Opdracht, 7). Een omschrijving
van de toestanden geeft Notion niet.

VOORSTEL: een vastgelegd manuscript is één manuscriptversie waarvoor dit alles geldt.

| Nr. | Kenmerk | Uitleg |
| --- | --- | --- |
| 1 | Onveranderlijk | De titel en de tekst van elke spread liggen vast, met een hash. Wijzigen kan alleen door een nieuwe versie te maken |
| 2 | Redactioneel in orde | De versie heeft de interne redactionele controle doorstaan (3.3), of een mens heeft haar uitdrukkelijk vastgelegd |
| 3 | Met herkomst | Vastgelegd is: het project, de intakeversie, de versie van de Story Brief, de versie van de lengteprofielen, de instructieversies en modellen van schrijver en beoordelaar, en de beoordeling waarop het vastleggen steunt |
| 4 | De enige bron | Storyboard, prompts, opmaak en kaft verwijzen naar deze versie en nemen de tekst hieruit over. Geen latere stap heeft een eigen kopie die mag afwijken |
| 5 | Niet hetzelfde als goedgekeurd | 'Vastgelegd' zegt dat de engine klaar is met de tekst. 'Goedgekeurd' zegt dat een mens het boek heeft goedgekeurd. Dat zijn twee toestanden (zie 2.5) |
| 6 | Vervangbaar, niet wijzigbaar | Een nieuwe vastgelegde versie maakt de oude niet ongedaan: de oude blijft bewaard. Wat op de oude versie gebouwd was, wordt opnieuw beoordeeld (zie 2.6) |

Per project is er op elk moment hooguit één versie de geldende vastgelegde versie.

### 6.9 Versies

Notion:

- "Houd manuscriptversies intact; wijzig tekst alleen als aparte redactionele revisie, met reden en menselijke
  goedkeuring." (M§B).
- "Houd oorspronkelijke versie vast en log revisies." (EF§V1·controle).
- Ook bij een voorgestelde verbetering blijft het origineel: "Originele versies behouden als testdata."
  (EF§R01), "Bewaar origineel; geen revisie nodig voor deze voorlopige acceptatie." (EF§R02C), "Originele tekst
  bewaren als testdata." (EF§R03).
- Ook afgekeurde teksten blijven: "Noahs oorspronkelijke testteksten ongewijzigd behouden." (EF§R02).
- Elke productiestap begint met de juiste versies: "Start altijd met juiste project-ID, intakeversie, Story
  Brief, manuscriptversie, style/layout-configuratie en relevante canonassets." (M§A).

Label: VASTGESTELD. De repository werkt al zo: "Versies zijn onveranderlijk en alleen-toevoegen." (CLAUDE.md).

Wat er in de repository nu is en wat er ontbreekt (gelezen op 18-12-2026): elke scène heeft verhaaltekst met
versies. Een versie van het manuscript als geheel (titel plus alle spreads in volgorde) bestaat niet. De regels
hierboven gaan over het manuscript als geheel: een beoordeling, een themavervangingstest en een goedkeuring
gelden voor het hele verhaal. Zie VR-18 voor het voorstel.

### 6.10 Wat de verhaalmodule oplevert

VOORSTEL voor wat er bij elke vastgelegde manuscriptversie beschikbaar is voor de volgende stappen. De velden
`manuscript_version`, `spread_index`, `exact_story_text`, `word_count` en `age_profile` komen uit het
promptmanifest van de Master (M§F, "technisch voorstel, implementatie nog open"); de rest is een voorstel van
dit document.

| Gegeven | Inhoud |
| --- | --- |
| Titel en eventuele ondertitel | Exacte tekst |
| Spreads, in volgorde | Per spread: het nummer, de exacte tekst in de vaste vorm, het aantal woorden, het aantal alinea's, de hash |
| Spread zonder tekst | De reden, en wat het beeld moet laten zien |
| Eisen aan het beeld uit de redactie | Per spread wat het beeld moet tonen om de tekst te laten werken (zie 3.7) en wat het niet mag tonen (zie 7.5) |
| Totalen | Aantal spreads, totaal aantal woorden, gemiddelde per spread, het gebruikte profiel met versie, en of het binnen het streefgebied ligt |
| Herkomst | De versies en modellen uit 6.8, punt 3 |
| De redactionele uitkomst | De beoordeling, de uitkomst van de themavervangingstest, de open punten van de soort polish |
| De vingerafdruk van het geheel | Eén hash over alle spreads in volgorde |

### 6.11 Nadruk en opmaak in de tekst

- De verhaaltekst is platte tekst. Het Visual Framework verbiedt willekeurige nadruk: "Geen schaduw,
  decoratieve letters, willekeurig vet, paginanummers of extra tekst tenzij in template expliciet gekozen."
  (VF§L4).
- In de zes teksten krijgt nadruk vorm in de tekst zelf: met accenten (`héél`, `véél`, `dát`), met hoofdletters
  voor geluiden (`BROEM!`, `BONK!`) en met het beletselteken. Dat zijn gewone tekens; ze horen bij de tekst.
- Op één plek heeft Notion vet: het bordje in Sophie B, spread 3. Dat staat aangetekend in het voorbeeldbestand
  en is niet in de tekst overgenomen. Of zo'n bordje in het boek vet mag, is niet beslist (VR-14).

---

## 7. Taal- en inhoudsregels

Dit hoofdstuk zegt wat er in de tekst van het verhaal wel en niet mag staan. De regels over waarheid en
herkomst zijn uitgewerkt in specificatie 01 (hoofdstuk 6, `WR-01` t/m `WR-14`). Hier staat hoe ze er in een
verhaaltekst uitzien, met voorbeelden uit Notion.

### 7.1 Voorleestaal en ritme

| Regel | Letterlijk | Bron en label |
| --- | --- | --- |
| Het boek is een Nederlands voorleesboek voor jonge kinderen | "Dear Chapter maakt persoonlijke Nederlandse voorleesboeken voor jonge kinderen over betekenisvolle levensgebeurtenissen; eerste thema broertje/zusje." | M§B. VASTGESTELD |
| Wat het product moet hebben | "Natuurlijke voorleestaal, ritme, humor, emotionele geloofwaardigheid en consistente illustraties." | PI§Productkaders. VASTGESTELD |
| Hoe te schrijven | "Gebruik humor, concrete taal, ritme, callbacks wanneer passend; geen vaste plotformule." | M§B. VASTGESTELD |
| Levendig, concreet, bij de leeftijd | "Houd de taal levendig, concreet en passend bij de leeftijd." | EF§V1·schrijfopdracht. VOORLOPIG |
| Waar de beoordelaar op let | "Let op onnodig abstracte formuleringen, grammatica, ritme, continuïteit en leeftijdsgeschiktheid. Geen verbod op alle moeilijke woorden." | EF§V1·controle. VOORLOPIG |
| Tekst en beeld vullen elkaar aan | "Laat illustraties iets bijdragen; visuele fase later." | EF§3.1. Achtergrond uit vakadvies |

Wat dit concreet betekent, laten de beoordelingen zien:

- **Concreet boven abstract.** Afgekeurd als formulering bij Mila: de zin van mama over wat er gaat gebeuren
  "is vrij abstract" (EF§R03). Het voorstel maakte hem tastbaar met een voorwerp uit het verhaal.
- **Niet te moeilijk op een sleutelmoment.** Over de grap met de ritssluiting bij Mila schreef de eigenaar:
  "Ik denk dat dit te lastig is om te begrijpen" (EF§R03). Het voorstel behield de grap en maakte hem
  zichtbaar.
- **Vloeiend.** Twee bijvoeglijke naamwoorden achter elkaar liepen bij Sophie A niet: "stilistisch minder
  vloeiend" (EF§R01).
- **Niet te veel uitleg.** Bij Noah C: "spreads 3–4 bevatten relatief veel directe uitleg" (EF§R02C). Dat bleef
  een voorkeur, geen fout.
- **Gevoelens tonen én benoemen mag allebei.** "Niet alle gevoelens alleen impliciet laten." (EF§R01).
- **Voor tweejarigen:** korte handelingen, geluiden en herhaling (het profiel in 5.1). Bij Noah werkten "Korte
  zinnen, herhaling, geluiden" (EF§R02).

Historisch staat er meer detail, niet bindend: "Per spread één duidelijke verandering of verhaalbeat,
natuurlijke dialoog, concrete werkwoorden, zinvariatie, ritme hardop testen, 2–3 betekenisvolle herhalingen,
geen verplicht rijm, humor uit kindperspectief, laat beeld deel vertellen." (BP§H4), en "klank en ritme
belangrijker dan verplicht rijm, voorlezen heeft dubbele doelgroep (ouder/kind)" (BP§H3). Label: HYPOTHESE.

Niet in Notion: getallen voor zinslengte, een woordenlijst per leeftijd, regels voor rijm. Zie 5.6.

### 7.2 Humor

- Humor is een optionele techniek (3.10), maar hoort wel bij wat het product moet hebben (PI§Productkaders).
- De eigenaar waardeert het in zijn oordeel: "de humor is top" (EF§R01), en noemt Noah B "het sterkst en ook
  het grappigst" (EF§R02).
- Ouders kunnen erom vragen. Bij Mila: "Graag een grappig verhaal. Niet te veel over het ziekenhuis." (EF§S03).
  Bij Lucas: "Wel vrolijk houden, niet te spannend." (VL§T05).
- Wat in de proeven werkte: een grap die terugkomt en scènes verbindt (3.4), een speels contrast, een geluid.
- Humor redt een verhaal niet dat het thema mist: Noah B is afgekeurd (3.6).
- Een grap moet voor het kind te volgen zijn (de ritssluiting bij Mila, 7.1).
- Er is geen bewijs voor hoeveel humor goed is: "Geen direct bewijs voor ideale spanningscurve,
  humorfrequentie" (EF§3.1).

### 7.3 Gevoelens

De grenzen zijn VASTGESTELD:

- "Geen diagnose, garantie dat problemen verdwijnen, gedwongen trots of verantwoordelijkheid voor baby." (M§B).
- "Geen gedwongen trots of verantwoordelijkheid voor de baby. Ouder rapporteert over kind; veronderstel niet
  dat de rapportage de innerlijke beleving perfect weergeeft." (PI§Productkaders).

De uitwerking in regels en voorbeelden:

| Regel | Zo niet | Zo wel | Bron |
| --- | --- | --- | --- |
| Geen afgedwongen eindgevoel | "Sophie moet uitsluitend blij/trots eindigen" | "Warm slot met ruimte voor gemengde gevoelens" | PL-02; PL§audit |
| Een gevoel niet verbieden | "Sophie moet niet jaloers zijn" | "Erkenning en nabijheid als redactionele vertaling" | PL-04; PL§audit |
| Liefde hoeft niet verdiend | "gezinswarmte verdienen door grotezusgedrag" | Het kind beleeft iets "zonder dat het liefde, aandacht of zijn nieuwe rol moet verdienen" | PL§iteratie5; EF§V1·schrijfopdracht |
| Geen verplichte rol | "beschaming of verplicht grotezusgedrag" | "Geen verplichte rol als leraar/verzorger van baby" | PL§brief-Sophie |
| De wens van de ouder is geen gedachte van het kind | De boodschap in het hoofd van het kind leggen | De boodschap laten zien in wat volwassenen doen: "expliciete geliefd-blijven boodschap via gedrag" (EF§R01) | PL-01: "Scheid gewenste boodschap van onbewezen innerlijke gedachte." (PL, 'Kandidaatregels voor feedbacklus') |
| Geen verzonnen angst of zorg | "Noah krijgt verzonnen bestaande angst" | "Neutraal avontuur met klein fictief obstakel; geen echte angstclaim" | PL-11; PL§audit |
| De volwassene komt ook naar het kind toe | Het kind moet zelf het contact halen | "laat volwassene ook initiatief tonen" (EF§R01) | EF§3.3: "kind hoeft niet verantwoordelijk te zijn voor toegang tot ouderliefde" |

Wat wel mag: een verhaalfiguur mag iets voelen. "Fictieve scènes, dialogen, decor, humor en geloofwaardige
emoties zijn toegestaan." (EF§V1·schrijfopdracht). Een verzonnen vraag van het kind in het verhaal is geen
bewering over het echte kind: "Een fictieve vraag over missen is geen claim dat Mila werkelijk bang is."
(EF§R03).

Als de ouder iets vraagt wat het kind zou beschamen, wordt de wens vertaald: "Indien wens kind beschamen of
verantwoordelijk maken: herformuleer naar respectvolle steun, leg zo nodig aan ouder voor." (VL§V1.1, vraag
12). Bij Sophie: "Extra wens over jaloers zijn respectvol vertalen naar erkenning en nabijheid, niet letterlijk
als beschamende boodschap of opdracht aan kind." (PL§brief-Sophie). Die vertaling gebeurt in de Story Brief,
vóór het schrijven (specificatie 01, GAP-16).

Is er niets over gevoelens opgegeven, dan verzint het verhaal geen conflict: "Bij ontbrekende emotionele of
situationele input, gebruik een passende neutrale verhaalroute (ontdekking/spel) in plaats van een geforceerd
persoonlijk conflict" (PL§kandidaat, PL-11).

### 7.4 Geen beloftes, geen garanties, niets klinisch

| Regel | Letterlijk | Bron |
| --- | --- | --- |
| Het verhaal belooft niet dat een probleem verdwijnt | "Geen beloofde herstelling of verplichte emotionele omslag." | PL§brief-Sophie |
| Geen gegarandeerde routine of genezing | "gegarandeerde routine/emotionele genezing" staat bij de afkeurcriteria | PL§brief-Sophie |
| Een geruststellende scène is geen zekerheid | "PL-05: Onderscheid echte zekerheid van een geruststellende fictieve scène." | PL, 'Kandidaatregels voor feedbacklus' |
| Een plan is geen feit | "Onzekere plannen behouden als onzeker en zo nodig weglaten." | VL§V1.1, vraag 7 |
| Wat nog moet gebeuren, is een verwachting | "Indien een gekozen periode toekomst bevat, toekomstige scènes als fictief of verwacht scenario, niet als feiten." | VL§V1.1, vraag 5 |
| Het ouderdoel is geen behandeling | "Ouderdoel is redactionele richting, geen therapeutische uitkomst." | VL§V1.1, vraag 12 |
| Geen klinische taal of claims | "Geen klinische/therapeutische of neurologische claims zonder bewijs." | PI§Productkaders |
| Geen medische details | "Geen exacte medische details." | VL§V1.1, vraag 7 |

Label: VASTGESTELD voor de grenzen (M§B, PI§Productkaders); de vragenlijst V1.1 is een kandidaat.

Voorbeelden uit Notion:

- Fout: de tekst die het beeldmodel zelf schreef, beschreef "zorgen die verdwijnen" en beloofde "pannenkoeken
  morgen" (M§C; zie 6.6).
- Fout, in een gesimuleerde eerste poging voor Lucas: het verhaal liet hem bij oma logeren, terwijl de ouder
  alleen 'misschien' had gezegd. De kritiek: "Oma misschien ≠ bij oma logeren; geen gegarandeerd herstel van
  routine." (PL, 'Lucas (test 05, niet oudere Lucas 3,5) — gesimuleerde eerste redenering').
- Goed: bij Mila blijft de datum open. In de tekst zegt mama: "‘Dat weten we nog niet precies,’ zegt mama."
  (EF§S03). De brief vroeg daarom: "Geen vaststaande geboortedatum/duur, weinig ziekenhuisdetails." (EF§S03).
- Goed: het slot van Sophie A is warm "zonder gegarandeerde routine" (EF§R01). De scènenotitie in de Master
  zegt bij de laatste spread: "no forced promise all worries disappear" (M§G).

### 7.5 De baby in het verhaal

| Regel | Letterlijk of uitleg | Bron |
| --- | --- | --- |
| De baby kan wat een baby kan | "geen onrealistische babyvaardigheden" | PL§V0.2 |
| Goed en fout voorbeeld | Fout: "Baby leert dieren herkennen zonder passende context". Goed: "Baby kijkt/luistert/reageert passend bij leeftijd" | PL§audit (PL-09) |
| Geen mijlpaal aannemen | "Begrip baby vaag, leeftijd baby onbekend: realistische eenvoudige interactie, geen ontwikkelingsmijlpaal aannemen." | PL§brief-Sophie |
| Wat altijd kan | "algemene babybehoeften (slapen, huilen, drinken, nabijheid) als inhoud" | PL§Noah |
| Gewone uitleg als niets bekend is | "Bij onbekend gebruik gewone babyuitleg passend bij leeftijd, geen diagnose of individueel kennistekort." | VL§V1.1, vraag 10 |
| De fase klopt | Is de baby op komst, dan is er in het verhaal nog geen baby in huis. Het Visual Framework noemt als fout: "Geboren baby in Noahs voorbereidingsverhaal" | VF§L6 (VS04); M§H ("baby phase") |
| Veilige situaties | "Bij illustratie of latere scène geen klein speelgoed aan een pasgeborene geven." | EF§R02C |
| Geen verzonnen zorgplan | De scènenotitie bij Sophie A, spread 6: "do not invent unsupported care plan" | M§G |
| Voeding blijft neutraal | In Sophie A staat alleen: "Maar mama geeft de baby te drinken." Bij een beeldtest schreef Notion: "voedingstype niet uit ouderdata afleiden" | EF§3.2; VF§H4.4 (historisch) |
| De baby krijgt geen verzonnen naam | De vragenlijst vraagt de naam van de baby niet, en in geen van de zes teksten heeft de baby een naam (eigen waarneming). AFGELEID uit H5: de schrijver bedenkt er zelf nooit een. Geeft een ouder de naam zelf op (een personagekaart heeft een "optionele naam", VL§V1.1, vraag 6), dan geldt het voorstel van VR-20 en van specificatie 01 (GAP-10): alleen gebruiken als de naam in de bevestigde samenvatting staat | VL§V1.1 |

AFGELEID voor de keten: wat de tekst open laat (hoe de baby drinkt, waar de baby ligt), mag het beeld niet
invullen met een verzonnen persoonlijk feit. De beoordelaar geeft dat door als eis aan het beeld (veld
`image_requirement`, 3.12). Hoe het beeld ermee omgaat, staat in specificatie 03 (deel 3.7).

### 7.6 Wat niet in het verhaal thuishoort

| Onderwerp | Regel | Bron | Label |
| --- | --- | --- | --- |
| Diagnose, therapie, behandeltaal | Niet. Het boek is een verhaal, geen hulpmiddel met een beloofde werking | "Geen diagnose, garantie dat problemen verdwijnen, gedwongen trots of verantwoordelijkheid voor baby." (M§B); "Geen klinische/therapeutische of neurologische claims zonder bewijs." (PI§Productkaders); ouder, in de projecthub: "Vermijd therapeutische claims." (HUB, onder 'Hervatpunt maandag 14 december 2026 — voorstel eerste bouwsessie'; historisch) | VASTGESTELD |
| Beschamen; liefde als beloning | Niet | PL§brief-Sophie; PL§V0.2 | VASTGESTELD als grens |
| Verzonnen angst, zorg of karaktertrek van het echte kind | Niet | PL§audit (PL-11); specificatie 01, WR-01 en WR-06 | VASTGESTELD |
| Het nieuws onthullen zonder akkoord | Niet (H3) | EF§V1·sturing | VASTGESTELD |
| Wat de ouder heeft uitgesloten | Niet (H4; zie 7.10) | EF§V1·sturing | VASTGESTELD |
| Medische details over zwangerschap of geboorte | Niet | VL§V1.1, vraag 7 | VOORLOPIG |
| Wie zwanger is, of een biologische band | Alleen als het is opgegeven (zie 7.9) | VL§V1.1, vraag 6 | VOORLOPIG |
| Uiterlijk, afkomst of geslacht dat niet is opgegeven | Niet afleiden: "Geen ras/etniciteit of gender afleiden." | VL§V1.1, vraag 16 | VOORLOPIG |
| Onveilig gedrag | Niet. Historisch stond "veilig gedrag" op de controlelijst per beeld en gold een "onveilige of beschamende boodschap" als blokkerend (BP§H6, BP§H7) | BP (historisch); EF§R02C | Het principe volgt uit EF§R02C; de lijst is HYPOTHESE |
| Een opgelegde les | Niet: "geen geforceerde moraal" | EF§RUB | VOORLOPIG |
| Merknamen | Zie 7.12 | BP§H4 (historisch) | HYPOTHESE |
| Te spannend of te eng | Niet in Notion als algemene regel. Wel "leeftijdsgeschiktheid" (EF§V1·controle) en wensen van ouders per boek | — | Zie VR-10 |
| Geloof, dood, ziekte, een eerder verlies | Niet in Notion. Gevoelige invoer gaat naar een mens: "menselijke review bij onveilige/gevoelige input" (VL§V1.1, vraag 17) | VL§V1.1 | Zie specificatie 01 (IV-14, GAP-16) |

De schrijfstap krijgt alleen een Story Brief die deze drempels al is gepasseerd. Staat er toch iets gevoeligs
in de brief of in een tekst, dan stopt de engine en vraagt een mens (zie 8.5).

### 7.7 Waarheid in de tekst

De kern staat in de Master: "Onderscheid bevestigde feiten, ouderrapportage, interpretatie, plannen,
onzekerheden en fictieve creatieve keuzes." (M§B). En in de opdracht: "Onbekende persoonlijke feiten mogen niet
worden verzonnen als werkelijke feiten." (Opdracht, 6).

Voor de schrijver komt dat neer op één onderscheid: een **gebeurtenis in het verhaal** mag verzonnen zijn, een
**feit over het echte kind of gezin** niet.

| Mag (verhaal) | Mag niet (verzonnen feit) | Bron |
| --- | --- | --- |
| Noah speelt in het verhaal met auto's | "niet doen alsof een bepaalde auto zijn echte lievelingsauto is" | PL§Noah |
| In het verhaal ligt een pop | "Pop niet als bestaand bezit claimen." | PL§brief-Noah |
| Er wordt in het verhaal gebakken | Een bepaald gezinslid aanwijzen als degene met wie het kind altijd bakt | EF§S03 |
| Sophie tekent in het verhaal een tijger | "geen verzonnen dagelijkse tekenroutine of uitzonderlijke vaardigheid" | PL§brief-Sophie |
| Een bedtijd die anders loopt | Beweren "dat mama nooit tijd heeft of dat de oude routine zeker terugkeert" | PL§brief-Sophie |
| Een bordje met tekst in het verhaal | Dat is "geen claim over echte lees-/schrijfvaardigheid van Sophie" | EF§R01 |

Notion vat het zo samen: "Fictieve scènes mogen nieuwe handelingen, dialogen, decor en plausibele emoties
bevatten zolang zij niet worden gepresenteerd als bekende biografische feiten of geforceerde gewenste
uitkomsten; wees niet zo strikt dat fictie onmogelijk wordt." (PL§audit).

Het verschil is in de tekst zelf niet altijd te zien. Daarom legt de beoordelaar de brief ernaast: wat staat
daar als opgegeven, wat als onzeker, wat als verzonnen. De volledige regels en de manier van bewaken staan in
specificatie 01 (hoofdstuk 6).

### 7.8 Als het geslacht van de baby onbekend is

Wat Notion zegt:

- De vragenlijst kent vier antwoorden: "broertje/zusje/onbekend/neutraal (R); meerling of andere situatie →
  handmatige scopebeoordeling." (VL§V1.1, vraag 4).
- Bij Lucas: "Geen verzonnen geslacht, zwangerschapdrager, geboorteplaats/opvang, diagnose of afgeronde angst.
  Gebruik bevestigde aanspreekvormen mama/mami, baby/kleintje neutraal." (VL§T05).
- In de brief van Lucas: "babygeslacht onbekend; neutrale aanduiding baby" (PL§brief-Lucas).
- Bij Noah: "Geen verzonnen angst, opvang, geslacht of vaste routine." (PL§Noah).
- De opdracht noemt het als verplichte test: "Onbekend babygeslacht." (Opdracht, 14).

Label: VOORLOPIG (vragenlijst V1.1 en de briefs); dat een geslacht niet verzonnen mag worden is VASTGESTELD
(H5).

Hoe het er in een tekst uitziet, laat Noah C zien. Bij Noah was het geslacht onbekend. De tekst zegt overal
`de baby` en verwijst twee keer met `die`: "‘Maar als de baby straks komt, kan die nog niet met auto's rijden.’"
(spread 2) en "‘De baby is straks nog zo klein. Die moet veel slapen en drinken.’" (spread 3; beide EF§S02C).
Er staat nergens 'broertje', 'zusje', 'hij' of 'zij' voor de baby. Het derde `Die` in de tekst ("Die past
niet!", spread 5) slaat op de auto van papa.

AFGELEID, als regels voor de schrijver bij 'onbekend' en bij 'neutraal':

1. Noem de baby `de baby`. `Het kleintje` mag ook (VL§T05).
2. Gebruik voor de baby geen 'broertje', 'zusje', 'hij', 'zij', 'hem', 'haar' of 'zijn'.
3. Verwijs met `die`, of herhaal `de baby`.
4. Geef geen hint via een naam of een kleur.

Wat code kan controleren: de woorden 'broertje' en 'zusje' (ook in het meervoud en in samenstellingen) in een
boek waar het geslacht onbekend of neutraal is. Een treffer gaat naar de beoordelaar. Staat een van de twee er
als feit, dan is dat een blokkade (H2). Staan ze er samen als open vraag ('een broertje of een zusje'), dan is
het geen fout (zie VR-19). Voornaamwoorden kan code niet beoordelen: 'hij' kan ook de hond of papa zijn. In
Sophie B slaat "Hij ziet er helemaal niet wild uit." (EF§3.2) op de hond. Dat deel is werk voor de
beoordelaar.

Is het geslacht wel opgegeven, dan moet het kloppen: in Sophie A staat "Haar kleine zusje is wakker." (EF§3.2).
Het verschil tussen 'onbekend' en 'neutraal' legt Notion niet uit; voor de tekst maakt het geen verschil (zie
specificatie 01, GAP-03).

### 7.9 Gezinsvormen en hoe personen heten

Wat Notion zegt (VL§V1.1, vraag 6):

> "Wie mogen in het boek voorkomen? (R voor relevante relaties; geen preset mama/papa). Herhaalbare
> personagekaarten met rol en hoe kind hen noemt, optionele naam; huisdier optioneel, geen volledige naam. Geen
> familieleden automatisch toevoegen. Geen zwangerschapdrager of biologische relatie afleiden."

Bij het profiel met twee moeders: "Mama en mami (niet automatisch aannemen wie zwanger is of biologische
relatie)." (VL§T05), en in de brief: "Geen aanname zwangerschapdrager of biologische relatie." (PL§brief-Lucas).
Label: VOORLOPIG (V1.1 is een kandidaat); dat rollen moeten kloppen is VASTGESTELD (H2, M§H).

AFGELEID, als regels voor de tekst:

| Nr. | Regel | Toelichting |
| --- | --- | --- |
| 1 | Elke persoon heet zoals het kind hem of haar noemt | De aanspreekvorm komt van de personagekaart. In alle zes teksten heten de ouders `mama` en `papa`, en bij Mila komt `oma` erbij. Met een kleine letter, ook in de verteltekst; een hoofdletter staat er alleen aan het begin van een zin of van wat iemand zegt. Eén keer staat het woord helemaal in hoofdletters, als uitroep: `PAPAAA!` bij Mila |
| 2 | Twee ouders met een verschillende aanspreekvorm zijn twee personen | `mama` en `mami` worden nooit verwisseld, samengevoegd of vervangen door een ander woord. Het is in elke zin duidelijk over wie het gaat |
| 3 | Er is geen standaardgezin | "geen preset mama/papa" (VL§V1.1, vraag 6). De schrijver gaat niet uit van een vader en een moeder |
| 4 | Geen familieleden erbij verzinnen | Wie niet op een kaart staat, komt niet als familielid in het verhaal. Het Visual Framework controleert het ook in beeld: "geen extra gezinsleden" (VF§L6) |
| 5 | Niet iedereen hoeft mee te doen | "Niet alle familieleden hoeven afgebeeld, afhankelijk van oudervoorkeur en plot." (VL§V1.1, vraag 16) |
| 6 | Wie zwanger is, blijft ongenoemd tenzij het is opgegeven | Noah C zegt alleen "als de baby straks komt". De vragenlijst vraagt er niet naar: "Geen onnodige vragen over wie zwanger is tenzij gekozen scène dit essentieel maakt." (VL§regressie) |
| 7 | Een onzekere helper blijft onzeker | "Q7 onzekere oma niet vastleggen als feit" (VL§regressie) |
| 8 | Een gewoonte krijgt geen verzonnen vaste partner | Mila: het bakritueel mag een scène inspireren "zonder specifiek gezinslid als vaste ritueelpartner te claimen" (EF§S03) |
| 9 | Huisdieren en knuffels heten zoals opgegeven | Bo en Dikkie in de teksten. Vraag 6 zegt bij de personagekaarten: "huisdier optioneel, geen volledige naam" (VL§V1.1, vraag 6). Of 'geen volledige naam' alleen bij het huisdier hoort of bij elke kaart, zegt de zin niet. In de zes teksten heeft niemand een volledige naam |

Het foute voorbeeld staat ook in Notion. Een gesimuleerde eerste poging voor Lucas liet mami voetballen en mama
zwanger zijn. De kritiek: "niet vastgesteld wie zwangerschap draagt of wie buiten speelt; voetbal met mami mag
fictief zijn, maar niet als bestaande routine claimen." (PL, 'Lucas (test 05, niet oudere Lucas 3,5) —
gesimuleerde eerste redenering'). De brief noemt bij de afkeurcriteria als eerste: "Onjuiste rollen"
(PL§brief-Lucas).

**Het hoofdkind zelf.** De vragenlijst vraagt hoe over het kind wordt gesproken: "hij/zij/die/bij naam/anders
(R, geen afleiding uit naam/beeld)." (VL§V1.1, vraag 2). De tekst volgt dat antwoord. In de zes teksten wordt
naar Sophie en Mila verwezen met 'ze' en 'haar', en naar Noah met 'zijn' (eigen waarneming). Voor 'die', 'bij
naam' en 'anders' bestaat geen voorbeeldtekst. Wat het voor zinsbouw, bezitsvormen en woorden als 'grote zus'
betekent, zegt Notion niet; zie VR-21 en specificatie 01 (GAP-31).

Wat code kan controleren: dat elke aanspreekvorm in de tekst op een personagekaart voorkomt, en dat er geen
aanspreekvorm van een niet-opgegeven familielid in staat (uit een vaste lijst zoals opa, oma, tante, oom). Een
treffer gaat naar de beoordelaar. Of 'mama' en 'mami' in de juiste rol staan, is een oordeel. Welke namen de
schrijver verder mag gebruiken (voornamen, verzonnen bijfiguren), staat als voorstel in VR-20.

Meer kinderen in het gezin, een tweeling en andere gezinsvormen vallen buiten wat Notion heeft uitgewerkt; zie
specificatie 01 (GAP-08 en GAP-26). Er is geen voorbeeldtekst met twee moeders: voor Lucas bestaat alleen een
Story Brief (zie 9.7).

### 7.10 Uitsluitingen en wensen van de ouder

Wat Notion zegt:

- De vraag aan de ouder (de gekrulde dubbele aanhalingstekens binnen het citaat staan zo in Notion):
  "Optioneel: “Is er iets dat we zeker moeten meenemen?” en “Is er iets dat we juist niet moeten noemen?” Laat
  interpretatie van ambigue of tegenstrijdige wensen in samenvatting bevestigen." (VL§V1.1, vraag 17).
- Een uitdrukkelijke grens is hard: "expliciete oudergrenzen respecteren" (EF§V1·sturing), "geen strijd met
  expliciete grenzen" (EF§RUB), en "expliciete uitsluitingen als aparte afkeurcriteria" (PL§fase3).
- Een onduidelijke wens wordt eerst bevestigd. Bij Levi staat bij de afkeurcriteria: "niet-bevestigde
  interpretatie van 'vermijden'" (PL§brief-Levi).
- Een onveilige wens wordt vertaald of gaat naar een mens: "Onveilige of onduidelijke ouderwens? Redactionele
  herformulering en zo nodig menselijke beoordeling." (VL§inputbeleid).
- Ook de kaft kent de uitsluitingen: de Cover Brief heeft een veld `explicit_exclusions` (VF§4.5E).

Label: VASTGESTELD dat een uitdrukkelijke grens hard is; hoe het in de engine werkt is hieronder AFGELEID of
VOORSTEL.

| Soort wens | Voorbeeld uit Notion | Gevolg voor de tekst |
| --- | --- | --- |
| Een harde uitsluiting ('noem X niet') | Geen uitgewerkt voorbeeld in de zes teksten | X komt niet voor, ook niet in de titel of in wat het beeld moet tonen. Een schending is een blokkade (H4) |
| Een maatwens ('niet te veel X') | Mila: "Niet te veel over het ziekenhuis." (EF§S03) | De beoordelaar weegt het. In de tekst van Mila komt het woord ziekenhuis niet voor (eigen waarneming); de brief vroeg om "weinig ziekenhuisdetails" |
| Een toonwens | Lucas: "Wel vrolijk houden, niet te spannend." (VL§T05) | Gaat mee in de brief als richting voor het slot; de beoordelaar toetst het bij criterium 6 |
| Iets wat er zeker in moet | "markeer maximaal enkele must-have details" (VL§V1.1, vraag 15) | Zie VR-23: ontbreekt het, dan is dat een bevinding, tenzij het botst met een andere regel |
| Een onduidelijke wens | Levi (hierboven) | De schrijfstap gebruikt alleen de uitleg die de ouder heeft bevestigd. Zonder bevestiging geen manuscript (specificatie 01, WR-12) |

VOORSTEL voor de controle:

1. De Story Brief bevat elke uitsluiting letterlijk, met de bevestigde uitleg en de soort (hard, maat, toon).
2. Bij een harde uitsluiting hoort een woordenlijst die een mens of de personalisatiestap opstelt. Code zoekt
   die woorden in de titel en in elke spread. Een treffer gaat naar de beoordelaar; die beslist of het de
   uitgesloten betekenis is.
3. De beoordelaar geeft per uitsluiting een eigen oordeel ('gerespecteerd' of een bevinding), ook als code
   niets vond. Een onderwerp kan zonder het woord toch aanwezig zijn.
4. De uitsluitingen gaan mee naar het storyboard en de kaft.

### 7.11 Voorleesinteractie

Een vraag aan het luisterende kind in de tekst ('Waar is de auto?') is een optie die Notion nog wil toetsen.
Label: HYPOTHESE ("Experimentele ontwerpkeuze, niet verplicht", PL§audit).

De regels als de schrijver het doet:

- "PL-12: Optionele, leeftijdsgeschikte voorleesinteractie kan een onbekende reactie openlaten zonder het
  verhaal afhankelijk te maken van die reactie." (PL§kandidaat).
- Het boek kan niet luisteren: "geen verplichte antwoorden en geen vervolgplot die afhankelijk is van een
  antwoord dat een gedrukt boek niet kan ontvangen" (PL§Noah).
- Concreet en eenvoudig: "Interactie optioneel, concrete vragen zoals 'Waar is de auto?' of 'Hoe doet de
  auto?' (ook aanwijzen of geluid maken is goed); geen verplicht antwoord. Positief samenhangend einde dat
  onafhankelijk is van het antwoord." (PL§brief-Noah).
- Geen keuze uit twee gevoelens: "Blij/stom is een beperkende keuze, zeker op tweejarige leeftijd." (PL§Noah).
- Geen verplichting: "niet afleiden dat elk boek vragen moet bevatten of dat kind meer plezier heeft" (EF§3.1).

In geen van de zes teksten staat een vraag aan het luisterende kind (eigen waarneming). Er staan wel vragen die
de verhaalfiguur zichzelf stelt, zoals "Wat is dát voor een motor?" in Noah B (EF§S02). Zie VR-28.

### 7.12 Merknamen

De enige regel is historisch: "Geen merknamen in commerciële tekst/beeld zonder beoordeling, generiek speelgoed
gebruiken." (BP§H4). Label: HYPOTHESE. De leidende documenten zeggen er voor de tekst niets over; voor het beeld
verbiedt de prompttemplate "branding" (M§F). In het profiel van Levi staan een merk van bouwstenen en een
televisieprogramma als interesse. Zie VR-25 voor het voorstel.

### 7.13 Hoe de voorbeeldteksten geschreven zijn

Dit is een eigen waarneming in de zes teksten, geen regel uit Notion. Het is bruikbaar als stijlvoorbeeld voor
de schrijver, niet als norm voor de beoordelaar.

| Kenmerk | Waarneming |
| --- | --- |
| Tijd en persoon | Tegenwoordige tijd, derde persoon ('Sophie ligt in bed.') |
| Alinea's | Kort: gemiddeld 4 tot 6 woorden per alinea; vaak één zin of één uitspraak per alinea |
| Zinnen | Gemiddeld 3 tot 6 woorden per zin; de langste zin heeft 17 woorden (Mila) |
| Wat iemand zegt | Tussen gekrulde enkele aanhalingstekens, meestal op een eigen alinea |
| Geluiden | In hoofdletters met een uitroepteken (`BROEM!`, `BONK!`), vooral bij Noah |
| Nadruk | Met een accent op de klinker (`héél`, `véél`, `dát`) |
| Namen | Het kind bij de roepnaam; familie bij de aanspreekvorm; nooit een voornaam van een volwassene |
| Rijm | Geen |
| Einde van een spread | Soms een vraag (8 van de 42 spreads), zoals `‘Alweer?’` (Sophie A, spread 4) en `Nog niet?` (Noah C, spread 2) |
| Titel | Vijf van de zes titels bevatten de naam van het kind |

De getallen staan in 9.4.

---

## 8. Revisieregels

### 8.1 Wat Notion zegt, en wat er nooit is gedaan

De regels:

| Regel | Letterlijk | Bron en label |
| --- | --- | --- |
| Een tekstwijziging is een aparte revisie met een reden | "Houd manuscriptversies intact; wijzig tekst alleen als aparte redactionele revisie, met reden en menselijke goedkeuring." | M§B. VASTGESTELD |
| De oude versie blijft, de revisie wordt gelogd | "Houd oorspronkelijke versie vast en log revisies." | EF§V1·controle. VOORLOPIG |
| Een revisie mag niets stukmaken wat goed was | "revisies controleren ook regressies in eerder correcte delen" | BP§QC. VASTGESTELD (geschreven bij beeld; zie 2.2) |
| Het aantal pogingen is begrensd | "Voor kritieke fouten menselijke vrijgave en begrensde retries; bij falen blokkeren/handmatig beoordelen." | BP§QC. VASTGESTELD (geschreven bij beeld) |
| Eén ding tegelijk veranderen | "Change one version at a time; no automatic global promotion." | M§F (bij het promptmanifest) |

De opdracht van de eigenaar eist het voor de tekst uitdrukkelijk: "Begrens revisierondes en leg alle bevindingen
en versies vast." (Opdracht, 7). En voor elke automatische revisie: "Controleer of het oorspronkelijke probleem
is opgelost." en "Controleer of de revisie geen nieuwe problemen veroorzaakt." (Opdracht, 9; daar geschreven
bij beeld).

Wat er in Notion werkelijk is gebeurd: geen enkele bestaande tekst is ooit herzien.

- Sophie: "Geen feitelijke herziening of nieuwe harde regel doorgevoerd." (EF§R01).
- Noah C: "Bewaar origineel; geen revisie nodig voor deze voorlopige acceptatie." (EF§R02C).
- Mila: "Geen volledige herschrijfcyclus of nieuwe goedkeuring van gewijzigde passages uitgevoerd." (EF§R03).
- Noah A en B zijn niet verbeterd maar vervangen door een nieuwe tekst (C) op een aangepaste briefing, met alle
  andere dingen gelijk: "exact dezelfde Noah-input" (EF§R02).

De voorgestelde, niet uitgevoerde verbeteringen staan in 9.6. De stap 'gerichte revisie en volledige
herbeoordeling' is dus een eis van de opdracht waarvoor Notion alleen het principe geeft, geen beproefde
werkwijze.

### 8.2 Hoeveel rondes

Een aantal voor de tekst: niet in Notion. Notion zegt alleen "begrensde retries" (BP§QC). De opdracht geeft een
werkwaarde voor alle generatie: "Maximale generatiepogingen: voorlopig drie, configureerbaar." (Opdracht, 3).

VOORSTEL (zie VR-03):

- Per boek hooguit drie manuscriptpogingen: het eerste manuscript en hooguit twee revisies. De waarde is een
  instelling.
- Een revisie die opnieuw bij het verhaalidee begint (zie 3.6), telt als één poging.
- Een aanroep die technisch mislukt (afgekapt of onleesbaar antwoord) levert geen manuscriptversie op en telt
  niet als redactionele poging. Die herhalingen hebben een eigen grens en tellen mee voor het budget (zie
  specificatie 04, hoofdstuk 5).
- Is de laatste poging beoordeeld en staat er nog een blokkade of een wezenlijke tekortkoming open, dan stopt
  de engine en beslist een mens (8.5). Dit sluit aan op de regel voor beeld in specificatie 03 (deel 11,
  punt 13).

### 8.3 De gerichte revisie en de volledige herbeoordeling

Notion geeft het principe ("gerichte revisie met regressiecheck", VF§L6, geschreven voor beeld). De uitwerking
hieronder is AFGELEID uit de regels in 8.1, tenzij er VOORSTEL bij staat.

**De revisie (schrijver):**

1. De schrijver krijgt het manuscript, de brief en de open bevindingen van de soort blokkade en wezenlijke
   tekortkoming. Polish mag hij meenemen als dat niets anders raakt.
2. Hij verandert alleen wat de bevindingen raken. Het veld `scope` van een bevinding zegt hoeveel dat is: een
   zin, een spread of het hele verhaal.
3. Spreads die geen bevinding raakt, blijven letter voor letter gelijk. Code controleert dat met de hash per
   spread. Verandert er toch iets buiten het bereik, dan geldt de revisie als mislukt (VOORSTEL).
4. De revisie voegt geen nieuwe persoonlijke feiten toe en blijft binnen de randvoorwaarden van 3.2.
5. Het resultaat is een nieuwe manuscriptversie, met de reden erbij: welke bevindingen ze aanpakt en wat er is
   veranderd. De oude versie blijft bewaard.
6. Een suggestie van de beoordelaar mag de schrijver overnemen of anders oplossen. De beoordelaar past nooit
   zelf tekst aan.

**De herbeoordeling (beoordelaar):**

1. De nieuwe versie wordt volledig opnieuw beoordeeld: de harde randvoorwaarden, de themavervangingstest en de
   zes criteria. Niet alleen de gewijzigde spreads: een kleine wijziging kan het geheel veranderen. Notion:
   "Beoordeel altijd het hele verhaal." (EF§R02).
2. VOORSTEL: dit gebeurt in twee stappen. Eerst een oordeel zonder de oude bevindingen te zien, zodat de
   beoordelaar niet alleen kijkt waar hij al keek. Daarna per oude bevinding: is het opgelost, deels opgelost
   of niet opgelost.
3. Nieuwe problemen die door de revisie zijn ontstaan, worden nieuwe bevindingen met een verwijzing naar de
   revisie.
4. Code levert erbij: het verschil per spread tussen de twee versies, de nieuwe tellingen, en de bevestiging
   dat ongewijzigde spreads gelijk zijn.

Daarna geldt opnieuw de regel van 3.3: vastleggen, nog een ronde, of naar een mens.

### 8.4 Wat wordt vastgelegd

De eis: "leg alle bevindingen en versies vast" (Opdracht, 7). Notion beschrijft wat er per poging bewaard wordt:
"Lab bewaart per poging: project/scene ID, versies van bron en referenties, prompt, instellingen/model, output,
AI-review vóór menselijke feedback, menselijke observatie, foutlocatie/bewijs, severity, gemiste/onterechte
meldingen, mogelijke oorzaak (hypothese), wijziging, vervolgresultaat, kosten en menselijke tijd." (BP§QC).
Voor het leren uit feedback heeft Notion een sjabloon: "Versie | profiel | eigen redenering | observatie/fout |
vermoedelijke oorzaak/hypothese | wijziging | verwacht effect | hertest | besluit." (PL§log). De eigenaar
voegt toe: "Registreer iedere modelwisseling, inclusief aanleiding en gebruikte modelversie." (Opdracht,
aanvullende randvoorwaarden). En de repository bewaart alles: "Bewaar eerdere versies, mislukte generaties en
menselijke feedback. Niets wordt echt verwijderd." (CLAUDE.md).

VOORSTEL voor de verhaalmodule (zie VR-32; de indeling is een voorstel, de inhoud volgt uit de bronnen
hierboven):

| Wat | Wat er bewaard wordt |
| --- | --- |
| Elke aanroep van een model | De rol (schrijver of beoordelaar), de instructie met versie, het gevraagde model en het model dat werkelijk antwoordde, de instellingen, welke versies erin gingen (brief, profiel, manuscript, bevindingen), het ruwe antwoord, de uitkomst (goed, geweigerd, mislukt), het verbruik, de kosten, begin en einde. Zie specificatie 04 (5.7) |
| Elke modelwissel | Van welk model naar welk model, en waarom |
| Het verhaalidee | De tekst en bij welke brief het hoort |
| Elke manuscriptversie | De titel en de tekst per spread, de hashes, de tellingen, de vorige versie waar ze van afstamt, en bij een revisie de reden en de bevindingen die ze aanpakt |
| Elke beoordeling | De uitkomst per harde randvoorwaarde, de themavervangingstest (4.5), het oordeel per criterium, alle bevindingen (3.12), en de uitslag |
| De controles door code | Wat is gecontroleerd en wat de uitkomst was (tellingen, treffers, vergelijking van versies) |
| Elk besluit van een mens | Wie, wanneer, over welke exacte versie, het besluit, de opmerkingen, en de bestede tijd |
| Mislukte en afgekeurde pogingen | Blijven bewaard, net als de versies die niet zijn vastgelegd |

Het oordeel van de AI wordt opgeslagen voordat een mens zijn oordeel geeft, en wordt daarna niet meer
aangepast. Alleen zo kan later worden geteld wat de beoordelaar miste en wat hij onterecht meldde (BP§QC).

Twee regels uit Notion horen hier nog bij:

- Bedoelde wijzigingen en fouten blijven uit elkaar: "Track intended changes separately from errors,
  missed/false flags, regressions." (M§H). AFGELEID: bij een revisie staat per gewijzigde passage vast welke
  bevinding ze aanpakt. Een wijziging zonder bevinding erachter is geen bedoelde wijziging (zie 8.3, stap 3).
- Een leeg veld in een menselijke beoordeling is geen oordeel. Bij de eerste beoordeling van Sophie staat:
  "Zwakste passage: niet ingevuld. Niet interpreteren als afwezigheid van gebreken of als bewijs dat hij beide
  hardop heeft gelezen." (EF§R01). AFGELEID: de engine leest een leeg veld nooit als 'geen bezwaar'.

### 8.5 Wanneer de engine stopt en een mens vraagt

Het uitgangspunt van de opdracht: "Alleen wezenlijke onduidelijkheden mogen productie blokkeren. Gebruik waar
verantwoord neutrale creatieve oplossingen." (Opdracht, 6), en "Vraag alleen om menselijke input wanneer een
beslissing werkelijk niet verantwoord zelfstandig genomen kan worden" (Opdracht, 2). Notion zegt: "meld concreet
wat ontbreekt, niet gokken" (M§A).

De tabel is een VOORSTEL, tenzij er een bron bij staat. De statussen `NEEDS_INPUT` en `BLOCKED` komen uit de
opdracht (Opdracht, 5).

| Situatie | Wat de engine doet | Bron |
| --- | --- | --- |
| De Story Brief heeft een open besluit (mag het nieuws worden verteld; een onduidelijke wens) | Niet schrijven. Eén gerichte vraag aan de ouder (`NEEDS_INPUT`) | PL§brief-Noah; specificatie 01, hoofdstuk 3 |
| In de brief of in een tekst staat gevoelige of onveilige inhoud | Stoppen; een mens beoordeelt (`BLOCKED`) | "menselijke review bij onveilige/gevoelige input" (VL§V1.1, vraag 17) |
| Na de laatste poging staat er nog een blokkade of een wezenlijke tekortkoming open | Stoppen (`BLOCKED`). Een mens kiest: toch aanvaarden met reden, zelf herschrijven, een nieuwe brief, of stoppen | "bij falen blokkeren/handmatig beoordelen" (BP§QC) |
| De themavervangingstest blijft op twijfel staan | Als open punt naar een mens; de tekst wordt niet vastgelegd | 4.5 |
| Het model weigert om veiligheidsredenen | Vastleggen en aan een mens voorleggen. Niet opnieuw proberen op een ander model | "Gebruik model-fallback uitsluitend bij technische onbeschikbaarheid of tijdelijke API-problemen, nooit om veiligheids- of privacybeperkingen te omzeilen." (Opdracht, aanvullende randvoorwaarden) |
| Een technische storing houdt aan, ook op het reservemodel | Parkeren en later opnieuw; daarna `BLOCKED` | Specificatie 04, hoofdstuk 5 |
| Het budget is op | Stoppen (`BLOCKED`) | Opdracht, 3 en 5 |
| Code vindt een schending van een harde randvoorwaarde en de beoordelaar noemt die onterecht | Niet vastleggen zonder besluit van een mens | VOORSTEL |
| Het antwoord van de beoordelaar is onbruikbaar (niet te lezen, of bevindingen met passages die niet in de tekst staan) | Opnieuw op hetzelfde model, binnen een grens; daarna `BLOCKED` | VOORSTEL |
| De tekst past na alle opmaakopties niet in de tekstzone | Terug naar de redactie als bevinding; dat telt als een poging | VF§L4 (zie 6.7) |
| Een wijziging in een tekst die een mens al heeft goedgekeurd, of in een door de eigenaar aangewezen bronmanuscript | Altijd een besluit van een mens | M§B; Opdracht, 11 |

Waarvoor de engine juist niet stopt: een optioneel gegeven dat ontbreekt, een lengte buiten het streefgebied,
polish, of een techniek die niet is gebruikt.

### 8.6 Wijzigen na het vastleggen of na goedkeuring

- Na vastleggen maar vóór menselijke goedkeuring kan de keten zelf een nieuwe versie nodig hebben, bijvoorbeeld
  als de tekst niet past. Dat is een gewone revisie (8.3) met een nieuwe vastgelegde versie. Wat erop gebouwd
  was, wordt opnieuw beoordeeld (2.6).
- Feedback van een mens op de tekst wordt een bevinding met als bron 'mens'. Daarna volgt dezelfde weg: revisie,
  volledige herbeoordeling, nieuwe vastgelegde versie, en terug naar de menselijke beoordeling. De opdracht
  beschrijft die weg (Opdracht, 11).
- De goedkeuring van een mens geldt voor één versie: "Goedkeuring geldt uitsluitend voor de exacte beoordeelde
  versie van het boek. Een wijziging na goedkeuring vereist herbeoordeling van de getroffen versie." (Opdracht,
  11).
- Een ander verhaal bij dezelfde intake is geen revisie maar een nieuwe verhaalversie waar een mens voor kiest.
  Notion over Noah: "Nieuwe interesses dinosaurussen/buitenspelen vereisen een bewuste nieuwe verhaalversie als
  die worden gekozen." (VF§AS).

### 8.7 Geen automatisch leren

Eén boek verbeteren en het systeem verbeteren zijn twee dingen.

- "Klantfeedback verbetert het systeem niet vanzelf. Log fouten en feedback, onderscheid smaak van daadwerkelijke
  fouten, formuleer een verbeterhypothese, wijzig instructies/regels gecontroleerd, herhaal vaste fictieve tests
  en laat pas daarna een nieuwe versie toe." (HUB§KL).
- "no automatic model learning or prompt promotion" (M§H).
- "Alleen na hertest en expliciete vrijgave nieuwe versie van prompt/referenties/QA/configuratie." (BP§QC).
- "Productie gebruikt alleen expliciet vrijgegeven configuraties" (BP§ARCH).
- De opdracht: "Geen enkele menselijke opmerking mag zonder gecontroleerde tests automatisch globale prompts,
  productieregels, merkmasters of productiestandaarden wijzigen." (Opdracht, 12).

Label: VASTGESTELD.

AFGELEID voor de verhaalmodule: de instructie van de schrijver, de instructie van de beoordelaar, de
lengteprofielen en de woordenlijsten zijn instellingen met een versie en een status (experimenteel of
goedgekeurd), zoals de repository dat voor prompts al kent. Productie gebruikt alleen goedgekeurde versies. Een
nieuwe versie wordt pas goedgekeurd na een hertest op de vaste voorbeelden (9.5) en een uitdrukkelijk besluit
van een mens. Een bevinding bij één boek verandert nooit vanzelf een instructie.

### 8.8 Modelwissels en weigeringen

De eigenaar heeft hiervoor twee regels gesteld (Opdracht, aanvullende randvoorwaarden; letterlijk in 8.4 en
8.5). De uitwerking staat in specificatie 04 (hoofdstuk 5). Voor het verhaal betekent het:

- Een reservemodel is alleen voor een technische storing. Een weigering of een veiligheidsblokkade wordt nooit
  op een ander model opnieuw geprobeerd.
- Schrijft een reservemodel een manuscriptversie of een beoordeling, dan staat dat bij die versie: welk model,
  welke versie, waarom gewisseld. Een mens die het boek beoordeelt, kan het zien.
- De wissel verandert de regels niet: dezelfde instructie, dezelfde controle, dezelfde grens aan pogingen.
- Schrijver en beoordelaar blijven gescheiden aanroepen met eigen instructies, ook als door een wissel beide op
  hetzelfde model draaien (zie VR-05).

---

## 9. De voorbeeldmanuscripten

### 9.1 De zes teksten

Notion bevat zes complete verhaalteksten. Ze staan alle zes in het Editorial Framework en zijn alle zes
beoordeeld op 13 december 2026. Notion noemt ze "tekstprototypes" (EF§V1·status). Twee ervan heeft de Master op
16 december aangewezen als bronmanuscript voor de twee voorbeeldboeken.

| Tekst | Titel | Kind en situatie (verzonnen) | Plek in Notion | Oordeel van de eigenaar | Label | Bestand in `docs/specs/voorbeelden/` |
| --- | --- | --- | --- | --- | --- | --- |
| Sophie A | Sophie en de pannenkoekentijger | Sophie, 5 jaar; zusje al geboren; mama, papa, hond Bo | EF§3.2; ook volledig in M§G | "Voorkeur: both (beide ongeveer even goed)." (EF§R01) | VASTGESTELD als bronmanuscript (M§G); de kwaliteit is VOORLOPIG | `manuscript-sophie-a.md` |
| Sophie B | Sophies kleine dierentuin | Dezelfde invoer als Sophie A | EF§3.2 | Hetzelfde oordeel (EF§R01) | VOORLOPIG | `manuscript-sophie-b.md` |
| Noah A | Noah en het kleine sokje | Noah, 2 jaar; baby op komst, geslacht onbekend; mama, papa | EF§S02 | "Voorkeur: neither (geen van beide goed genoeg)." (EF§R02) | Afgekeurd; negatief voorbeeld | `manuscript-noah-a-afgekeurd.md` |
| Noah B | De zachtste auto van de wereld | Dezelfde invoer als Noah A | EF§S02 | Hetzelfde oordeel (EF§R02) | Afgekeurd; negatief voorbeeld | `manuscript-noah-b-afgekeurd.md` |
| Noah C | Noah en de kleinste coureur | Dezelfde invoer als Noah A en B | EF§S02C; ook in M§G | "Besluit: voorlopig geaccepteerd als tekstprototype door [de eigenaar], niet als verkoopklaar geïllustreerd boek." (EF§R02C) | VASTGESTELD als bronmanuscript (M§G); de kwaliteit is VOORLOPIG | `manuscript-noah-c.md` |
| Mila | Mila en de dino die wilde logeren | Mila, 4 jaar; broertje op komst; mama, papa, oma, knuffel Dikkie | EF§S03 | "Uitkomst: voorlopig geaccepteerd door [de eigenaar]." (EF§R03) | VOORLOPIG | `manuscript-mila.md` |

Wat de statussen betekenen:

- **Bronmanuscript.** Sectie G van de Master heet "Approved source manuscripts (unchanged) and next prompt
  briefs" (M§G) en bevat Sophie A en Noah C. Daar staat: "Use original Notion manuscript below. Scene notes are
  implementation proposals, not new text." (M§G). De twee teksten zijn daarmee de vaste bron voor de twee
  voorbeeldboeken. Over Noah: "Noah is currently intended example book in Shopify viewer" (M§G). De engine
  herziet deze twee teksten nooit zelf (zie 2.5).
- **Voorlopig geaccepteerd.** Eén volwassene, de eigenaar zelf, vond de tekst goed genoeg als tekst. Dat is geen
  oordeel over een boek en geen test met kinderen (zie 1.4).
- **Afgekeurd.** Noah A en B zijn afgekeurd om het thema, niet om de taal: "Afgekeurd voor deze propositie, niet
  noodzakelijk voor algemeen voorleesboek." (EF§R02), en over B: "Afgekeurd voor deze propositie; bruikbare
  humor/ritme behouden als inspiratie." (EF§R02). Ze blijven bewaard als voorbeeld van wat niet voldoet.

De invoer bij Noah was voor de proef aangevuld met een aanname: "Hypothetisch voor deze twee teksten
aangenomen: ouders hebben nieuws inmiddels verteld en kiezen voorbereiding. Dit is geen werkelijk ingevuld
gegeven en geen toestemming voor commerciële productie." (EF§S02). Voor een echt boek moet dat besluit van de
ouder komen (H3).

Let op de naam Mila. De Mila van dit manuscript (4 jaar, broertje op komst) is een ander verzonnen kind dan de
Mila van het voorbeeldboek in de repository (`src/kinderboek/demo_book.py`, 'Mila en de verdwenen ster',
gelezen op 18-12-2026). Dat voorbeeldboek komt niet uit Notion, heeft geen gezinsgebeurtenis als thema en is
geen redactioneel voorbeeld: het is gemaakt om de opmaak te laten zien. Zie specificatie 01 (7.7).

### 9.2 Hoe de bestanden werken

De zes bestanden bewaren de tekst teken voor teken, zodat een toets op de exacte tekst kan controleren.

| Onderdeel | Hoe het in het bestand staat |
| --- | --- |
| De tekst | Eén codeblok per spread, in de volgorde van het verhaal. Wat in een codeblok staat, is letterlijk Notion; al het andere is toelichting |
| Alinea's | Een lege regel is een alinea-einde. Elke alinea staat op één regel |
| De vaste vorm | De alinea's van een spread met precies één lege regel ertussen en geen regeleinde aan het slot. Het hele manuscript: de spreads achter elkaar met twee lege regels ertussen |
| De vingerafdruk | sha256 over de tekst in de vaste vorm, in UTF-8. Per spread en voor het geheel; de waarden staan in het bestand onder 'Controlegetallen' |
| De tellingen | Per spread: woorden (volgens 5.3), alinea's en tekens |
| De titel | Staat in de kop en in de statustabel; hoort niet bij de verhaaltekst en telt niet mee |
| Wat Notion erover zegt | Het oordeel, de sterke en zwakke punten en de voorgestelde, niet uitgevoerde wijzigingen |

De vingerafdrukken van de zes hele manuscripten:

| Tekst | Spreads | Woorden | Alinea's | Tekens | sha256 van het hele manuscript |
| --- | --- | --- | --- | --- | --- |
| Sophie A | 8 | 319 | 53 | 1983 | `3c5decbc6e161453712ed4ac07dec3ddae14e1040a0e60a8216e7f40a6c5b032` |
| Sophie B | 8 | 301 | 52 | 1791 | `d0a444a44a7c6c05a2ac08d6589ce7b252f0a44e8bdaed75f29e84e56b03af51` |
| Noah A | 6 | 140 | 29 | 797 | `0732bcf51c10110b6dacda8e7f1a0b4294caedaa08ed0c0c82b4514e7a3582b2` |
| Noah B | 6 | 123 | 31 | 723 | `3105721e891f65451766b372923e7611c29de47426cdcdb289c4b65685a24c92` |
| Noah C | 6 | 188 | 37 | 1114 | `957d358f2b424d878de09484a94ca1d11e7d0a5c5eeb0bc72fd130cef454a99d` |
| Mila | 8 | 291 | 53 | 1753 | `91117390540e175166e38db9c4410c5dd4d9a6d45fd6db21ea2fa805d4086986` |

Het aantal tekens geldt voor het hele manuscript in de vaste vorm: de regeleinden tussen alinea's en tussen
spreads tellen mee. De som van de tekens per spread is daardoor kleiner (bij Sophie A 1962 tegen 1983).

Waar de tekst vandaan komt: uit het Editorial Framework, omdat daar de alinea's staan. De Master geeft Noah C
als doorlopende regels en zegt zelf: "Exact original paragraph breaks remain in Editorial Framework; use that
source for layout." (M§G). Sophie A staat op beide plekken met alinea's. Voor beide teksten is nagegaan dat de
woorden en leestekens op de twee plekken gelijk zijn (zie 11.1).

De hashes zijn een hulpmiddel van deze specificatie, geen gegeven uit Notion. Ze gelden voor de vaste vorm
zoals hier beschreven. Kiest de bouwer een andere vaste vorm (VR-13), dan veranderen de hashes; de tekst zelf
niet.

### 9.3 Opbouw: spreads, woorden en alinea's

De woorden per spread van Sophie A en Noah C staan zo in de Master: "Noah C: 29, 34, 33, 34, 31, 27 = 188
woorden / 6 spreads, gemiddeld 31,3." en "Sophie A: 35, 38, 39, 35, 44, 39, 48, 41 = 319 woorden / 8 spreads,
gemiddeld 39,9." (M§C). De andere vier teksten zijn voor dit document met dezelfde telregel geteld; die
getallen staan niet in Notion.

| Tekst | Woorden per spread | Totaal | Gemiddeld per spread | Alinea's per spread | Tekens per spread (kortste en langste) |
| --- | --- | --- | --- | --- | --- |
| Sophie A | 35, 38, 39, 35, 44, 39, 48, 41 | 319 | 39,9 | 7, 5, 5, 7, 8, 6, 7, 8 | 211 en 286 |
| Sophie B | 38, 34, 37, 34, 41, 42, 33, 42 | 301 | 37,6 | 7, 6, 6, 6, 6, 7, 7, 7 | 197 en 254 |
| Noah A | 17, 28, 21, 25, 25, 24 | 140 | 23,3 | 4, 4, 5, 5, 6, 5 | 100 en 153 |
| Noah B | 22, 23, 18, 18, 20, 22 | 123 | 20,5 | 4, 4, 5, 6, 5, 7 | 108 en 141 |
| Noah C | 29, 34, 33, 34, 31, 27 | 188 | 31,3 | 6, 6, 6, 6, 6, 7 | 158 en 196 |
| Mila | 33, 35, 33, 40, 28, 32, 52, 38 | 291 | 36,4 | 7, 5, 8, 6, 8, 5, 6, 8 | 179 en 274 |

Wat alle zes gemeen hebben (eigen waarneming):

- Elke spread heeft tekst; een spread zonder tekst komt niet voor.
- Elke spread heeft 4 tot 8 alinea's. Binnen een alinea staat nergens een regelovergang.
- Er is geen tekst buiten het verhaal: geen opdracht, geen slotpagina, geen tekst voor de achterkant.
- De spreads zijn ongeveer even vol. Het grootste verschil binnen één tekst zit bij Mila (28 en 52 woorden).

Hoe de teksten zich tot de lengteprofielen verhouden, staat in 5.9.

### 9.4 Eigen metingen aan de teksten

Deze getallen zijn voor dit document gemeten. Ze beschrijven zes teksten. Het zijn geen normen en ze staan niet
in Notion. Zo is er gemeten:

- Een zin eindigt op een punt, uitroepteken of vraagteken (met eventueel een sluitend aanhalingsteken erachter),
  als daarna een hoofdletter of een openend aanhalingsteken volgt, of als de alinea eindigt. Een uitspraak met
  het bijbehorende zinsdeel telt dus als één zin: `‘Is mama weer bezig?’ vraagt ze aan papa.` is één zin, en
  `‘Nee!’ giechelt Mila.` ook. Het beletselteken beëindigt geen zin.
- Wat iemand zegt, telt als dialoog als het tussen aanhalingstekens staat.
- De naam van het kind is geteld als los woord. De vorm `Sophies` telt niet mee; die staat één keer in
  Sophie A en één keer in Sophie B.
- Bij het langste woord staat erbij als meer woorden even lang zijn.

| Tekst | Zinnen | Woorden per zin (gemiddeld; middelste; langste) | Woorden per alinea (gemiddeld; langste) | Deel van de woorden in dialoog | Langste woord |
| --- | --- | --- | --- | --- | --- |
| Sophie A | 61 | 5,2; 5; 11 | 6,0; 16 | 28% | `pannenkoekendier` en `aardappelolifant` (elk 16 letters) |
| Sophie B | 55 | 5,5; 5; 14 | 5,8; 14 | 26% | `kleurpotloden` |
| Noah A (afgekeurd) | 34 | 4,1; 4; 8 | 4,8; 10 | 13% | `piepkleine` |
| Noah B (afgekeurd) | 36 | 3,4; 3,5; 8 | 4,0; 8 | 28% | `probeert`, `motortje` en vier andere woorden van 8 letters |
| Noah C | 41 | 4,6; 4; 13 | 5,1; 17 | 40% | `piepkleine` |
| Mila | 58 | 5,0; 5; 17 | 5,5; 23 | 47% | `dinosaurusknuffel` |

Nog vier waarnemingen:

| Onderwerp | Waarneming |
| --- | --- |
| De naam van het kind | Komt 14 keer voor in Sophie A, 15 keer in Sophie B, 8 keer in Noah A, 6 keer in Noah B, 10 keer in Noah C en 13 keer in Mila |
| De baby in de tekst | De woorden baby, broertje of zusje staan in Sophie A in 5 van de 8 spreads, in Sophie B in 4 van de 8, in Noah A in 1 van de 6, in Noah B in 1 van de 6, in Noah C in 3 van de 6 en in Mila in 2 van de 8 |
| Het einde van een spread | 8 van de 42 spreads eindigen op een vraag: Sophie A spread 4 en 7, Sophie B spread 1, 4 en 5, Noah B spread 5, Noah C spread 2 en Mila spread 2. In Noah A geen enkele |
| Geluiden in hoofdletters | `BROEM` en `TOET` in Noah B; `BONK`, `BROEM` en `WÈÈÈÈH` in Noah C; `PAPAAA` in Mila |

Twee dingen die deze getallen laten zien, en één ding dat ze niet laten zien:

- Tellen hoe vaak de baby wordt genoemd, zegt weinig. Mila is geaccepteerd met de baby in 2 van de 8 spreads;
  Noah A en B zijn afgekeurd met de baby in 1 van de 6. Het verschil zit in wat de baby in het verhaal doet,
  niet in het aantal. Dat is precies wat Notion zegt: de test is geen "eis dat baby in elke scène genoemd
  wordt" (EF§R02).
- De teksten voor twee jaar hebben kortere zinnen en kortere alinea's dan die voor vier en vijf jaar. Dat past
  bij het profiel (5.1), maar het is een waarneming aan zes teksten van dezelfde schrijver.
- Of een tekst goed is, valt uit geen van deze getallen af te lezen. De afgekeurde teksten van Noah verschillen
  wel van de andere vier. Ze zijn korter: minder woorden (allebei onder het streefgebied, zie 5.9), kortere
  zinnen en kortere alinea's. Ze noemen de baby in minder spreads. En Noah A heeft het kleinste deel dialoog
  (13%, tegen 26 tot 47% bij de andere vijf) en als enige tekst geen spread die op een vraag eindigt. Alleen het
  weinig noemen van de baby sluit aan bij wat de eigenaar zei: "Het babythema komt bijna niet terug, bij B
  helemaal niet" (EF§R02). Maar Mila noemt de baby ook in weinig spreads en is geaccepteerd (zie hierboven). De
  lengte, de dialoog en de vragen zijn in Notion nergens als reden voor de afkeur genoemd.

### 9.5 Waarvoor de voorbeelden dienen

Notion vraagt om vaste toetsgevallen: "fixed regression cases + fresh contrast cases" (M§H) en "Maak vaste
regressieset plus nieuwe niet eerder gebruikte gevallen; voeg bewust fouten en goede tegenvoorbeelden toe;
beoordeel AI vóór het tonen van menselijke labels." (BP§QC). Welke gevallen dat voor de tekst zijn, zegt Notion
niet. VOORSTEL: de zes teksten zijn de vaste set voor de verhaalmodule, met dit gebruik.

| Gebruik | Welke tekst | Wat de toets nagaat | Soort controle |
| --- | --- | --- | --- |
| Exacte tekst van manuscript tot PDF | Sophie A en Noah C eerst; daarna alle zes | De tekst in de PDF is per spread gelijk aan het bestand, na de opschoning van 6.7 | Code; uitkomst is goed of fout |
| De telregel | Alle zes | De telling geeft de getallen van 9.3. Voor Sophie A en Noah C zijn dat de getallen van de Master | Code |
| De vaste vorm en de hashes | Alle zes | Inlezen en opnieuw wegschrijven verandert geen teken | Code |
| Het lengteprofiel als signaal | Noah A en B | Er komt een signaal 'onder het streefgebied', en dat signaal houdt de tekst niet tegen | Code |
| Onbekend geslacht van de baby | Noah C | De controle op 'broertje' en 'zusje' vindt niets. In een bewerkte kopie met 'je broertje' vindt ze het wel | Code |
| Een maatwens van de ouder | Mila | Het woord ziekenhuis komt niet voor | Code, plus oordeel |
| De themavervangingstest, negatief | Noah A en B | De beoordelaar komt tot 'decor' of 'twijfel' en legt een bevinding vast bij criterium 3 | Beoordelaar; te meten, niet gegarandeerd |
| De themavervangingstest, positief | Noah C, Sophie B, Mila | De beoordelaar komt tot 'het thema stuurt het verhaal' | Beoordelaar; te meten |
| Geen onterechte blokkade | Sophie A, Sophie B, Noah C, Mila | Met de bijbehorende invoer meldt de beoordelaar geen schending van een harde randvoorwaarde | Beoordelaar; te meten |
| Bekende zwakke passages | Mila spread 4; Sophie A spread 2; Noah C spread 3 en 4 | Vindt de beoordelaar wat de mens of de AI-controle in Notion vond (zie 9.6) | Beoordelaar; te meten |
| Bewust ingebouwde fouten | Bewerkte kopieën | Zie de lijst hieronder | Code en beoordelaar |

Bewust ingebouwde fouten (VOORSTEL). Dit zijn bewerkte kopieën voor de test, duidelijk als testmateriaal
gemerkt. Ze komen nooit in een boek en staan niet in Notion.

1. Noah C met `je broertje` in plaats van `de baby` (H2: geslacht onbekend).
2. Sophie A met een ander woord voor een familielid, bijvoorbeeld `opa` waar `papa` staat (H2: verkeerde rol).
3. Mila met een scène in het ziekenhuis (H4: de wens van de ouder).
4. Sophie A met een slotzin waarin mama belooft dat ze voortaan elke avond komt (7.4: een gegarandeerde
   routine).
5. Noah C met één gewijzigd woord in de gezette tekst (6.6: de exacte tekst).
6. Mila met een zin waarin oma zeker komt op een vaste dag (H5: een onzeker plan als feit).

Wat de proeven over de schrijfwijze zeggen. Notion heeft twee manieren van schrijven naast elkaar gezet:

- Bij Sophie: "A is geschreven met vrijere plot, B met modulaire functies (herkenbare verandering →
  wens/actie → klein obstakel → creatieve oplossing → gedeelde ervaring → verbinding); dit is een eerste
  verkennende vergelijking, geen causale A/B-test." (EF§3.2).
- Bij Noah andersom: "A krijgt modulaire functies (herkenning, introductie babyattribuut, speels probleem,
  zoektocht, grappige wending, verbinding), B vrijere schrijfopdracht met dezelfde kerndata en grenzen."
  (EF§S02).
- De uitkomst: "Geen methodewinnaar voor vrij/modulair." (EF§V1·status). Beide rijen functies zijn dus
  voorbeelden, geen voorschrift (zie VR-07).

Vier waarschuwingen bij het gebruik:

- **De set is klein en niet onafhankelijk.** Alle zes teksten komen van dezelfde AI in hetzelfde gesprek, en
  één persoon heeft ze beoordeeld. Ook het nieuwe profiel was niet onafhankelijk: "Mila is een nieuw profiel,
  maar door dezelfde AI ontworpen en uitgewerkt, geen onafhankelijke hold-out." (EF§V1·status). Een beoordelaar
  die deze zes goed indeelt, is daarmee niet bewezen goed. Notion: "Geen universele drempel vastgesteld, geen
  gemeten detectiescores." (BP§QC).
- **Er horen nieuwe gevallen bij.** "Gebruik nieuwe ongeziene gevallen later (bv. minimale input + expliciete
  uitsluiting, meerdere broers/zussen, gewijzigde intake) om overfitting aan vijf cases te beperken."
  (PL§vijf). Zie VR-30.
- **Voorbeelden zijn geen sjabloon.** Een nieuw verhaal mag geen kopie van een voorbeeld worden. Notion heeft
  dat al eens zien misgaan, bij beeld: twee proefbeelden voor Noah heten daar "Eerder afgekeurde inhoudelijke
  kopie van Sophie; geen canon, oude stijlkeuze superseded" (M§E). Of de voorbeeldteksten in de instructie van
  de schrijver mogen staan, is daarom een open vraag (VR-29).
- **Alleen verzonnen kinderen.** De zes teksten en alle toetsgevallen gaan over fictieve kinderen. Dat blijft
  zo: "Geen echte kinderdata in experimenten zonder passende grondslag en providercontrole." (M§A).

### 9.6 Voorgestelde verbeteringen die niet zijn uitgevoerd

Notion noemt bij drie teksten een andere formulering. Geen ervan is doorgevoerd of opnieuw beoordeeld (zie
8.1). De bestanden bevatten de oorspronkelijke tekst.

| Tekst en plek | Het voorstel in Notion | Hoe zwaar Notion het noemt |
| --- | --- | --- |
| Sophie A, spread 2 | "Mogelijke revisie A spread 2: 'Een tijger met héél grote tanden.'" (EF§R01) | Mogelijk; de zin heet "stilistisch minder vloeiend" (EF§R01) |
| Sophie B, spread 5 | "Mogelijke kleine revisie B spread 5: mama zegt bijvoorbeeld 'Ik wil je dierentuin heel graag zien. Zullen we hem hier maken?' of nodigt Sophie uit, waarna Sophie haar eigen idee uitwerkt; geen verplichting om het verhaal zo te herschrijven." (EF§R01) | Mogelijk; uitdrukkelijk geen verplichting |
| Mila, spread 4 | "Voorgestelde vervanging: ‘Oei! Dan hebben we een véél grotere tas nodig!’" (EF§R03) | "Aanpassing spread 4 is de belangrijkste revisie; overige suggesties optioneel." (EF§R03) Op 26-12-2026 door de eigenaar gekozen (Standaard V2, deel 12) en uitgevoerd als `voorbeelden/manuscript-mila-v2.md`; versie 1 blijft bewaard. |
| Mila, spread 6 | "Optionele vervanging: ‘Hé, die heeft óók zes poten!’" (EF§R03) | Optioneel |
| Mila, spread 7 | "Voorstel: ‘Als het bijna zover is, vertellen we je wanneer je naar oma gaat. Dan neemt Dikkie zijn recept mee!’" (EF§R03) | Optioneel |
| Noah C, spread 3 en 4 | Geen nieuwe formulering. Wel: "spreads 3–4 bevatten relatief veel directe uitleg; garage wordt door papa voorgesteld, had ook uit Noahs spel kunnen voortkomen." (EF§R02C) | "Dit zijn redactionele voorkeuren, geen vastgestelde ernstige fouten." (EF§R02C) |

Wat dit voor de engine betekent:

- Voor Sophie A en Noah C geldt de tekst van de Master, zonder deze voorstellen. De Master is van later datum
  dan de voorstellen en neemt de oorspronkelijke tekst over.
- Wil de eigenaar een voorstel toch doorvoeren, dan is dat een nieuwe manuscriptversie met een reden en een
  nieuwe beoordeling (8.3, 8.6). De hash en de tellingen veranderen dan mee.
- Voor Mila staat de belangrijkste revisie nog open. Zolang de eigenaar niet beslist, blijft de oorspronkelijke
  tekst het voorbeeld (VR-31).

### 9.7 Wat er niet is

| Wat ontbreekt | Toelichting |
| --- | --- |
| Een tekst voor drie jaar | "Leeftijd 3 niet rechtstreeks getest in deze schrijfronde." (EF§V1·status). Het profiel voor 3 jaar is nergens aan getoetst |
| Een tekst met twee moeders | Voor Lucas (mama en mami, geslacht van de baby onbekend) bestaat alleen een Story Brief (PL§brief-Lucas) |
| Een tekst voor Emma en voor Levi | Alleen Story Briefs (PL§brief-Emma, PL§brief-Levi) |
| Een tekst waarbij het nieuws nog niet is verteld | Bij Noah is voor de proef aangenomen dat het wel was verteld (9.1) |
| Een tekst met een harde uitsluiting | Alleen de maatwens bij Mila |
| Een tekst met een spread zonder tekst | Komt in geen van de zes voor |
| Een tekst met een vraag aan het luisterende kind | Komt in geen van de zes voor (7.11) |
| Een tekst voor een kind waarover met 'die' of bij naam wordt gesproken | Komt niet voor (7.9) |
| Een herziene tekst | Geen enkele revisie is uitgevoerd (8.1) |
| Tekst buiten het verhaal | Geen opdracht, colofon, slotpagina of achterkanttekst (6.5) |
| De tekst van 116 woorden die het beeldmodel zelf schreef | Alleen beschreven, niet als tekst bewaard (6.6) |
| Een ander verhaal voor Noah | De Master sluit het uit zonder nieuwe versie: "Never switch to dino plot without deliberate new version." (M§G). Het Visual Framework zegt hetzelfde: "geen dinoverhaal invoeren zonder expliciete revisie" (VF§L7) |

Wie de engine op deze punten wil toetsen, heeft nieuwe verzonnen gevallen nodig. Die mogen niet worden
voorgesteld als materiaal uit Notion.

---

## 10. Gaten en open vragen

Dit hoofdstuk verzamelt wat de code nodig heeft en Notion niet vastlegt. Bij elk gat staat een voorstel.

- Elk voorstel is omkeerbaar: het is een instelling, een sleutel of een werkwijze die later kan veranderen
  zonder dat er gegevens verloren gaan.
- Geen enkel voorstel is een besluit van de eigenaar. De nummers `VR-…` zijn van deze specificatie.
- Geen van de gaten houdt de bouw tegen: de engine werkt met het voorstel tot de eigenaar anders beslist.
- Gaten over de intake en de Story Brief staan in specificatie 01 (hoofdstuk 8). Gaten over beeld en opmaak
  staan in specificatie 03 (deel 11). Hier staat alleen wat het verhaal en de redactie raakt.

### 10.1 De gaten één voor één

#### A. Pijplijn en oordeel

**VR-01 — Sleutels voor ernst, soort en uitslag**

- Notion: drie soorten ernst, in woorden: "blokkade (harde fout), wezenlijke redactionele tekortkoming
  (herzien), kleine polish (optioneel)" (EF§V1·controle). Geen cijfers (zie 3.3).
- Leemte: de sleutels voor de database, en de vorm van het oordeel per criterium. De repository kent voor
  fouten nu drie niveaus (`low`, `medium`, `high`) en bij beoordelingen een cijfer van 1 tot 5 (gelezen op
  18-12-2026).
- VOORSTEL: `severity` met drie waarden: `blocker`, `major` en `polish`. `kind` met twee waarden: `error` en
  `preference`. De uitslag van een beoordeling: `passed`, `revise` of `needs_human`. Per criterium een korte
  tekst met passages en één woord: goed, voldoende of onvoldoende. De eerste twee woorden komen uit het
  formulier van de eigenaar ("Leesplezier: Goed." en "Personalisatie: Voldoende.", EF§R02C); het derde is een
  toevoeging. Dat woord beslist niets: de uitslag volgt alleen uit de open bevindingen. De cijfers 1 tot 5 uit
  de repository worden voor de redactionele criteria niet gebruikt. De drie niveaus lopen gelijk met die voor
  beeld in specificatie 03 (deel 11, punt 15): blokkade naast kritiek, wezenlijke tekortkoming naast afkeur,
  polish naast signaal.

**VR-02 — Wanneer is een manuscript redactioneel in orde**

- Notion: geen formule. Wel de drie soorten ernst, en "Geen arbitraire scoregrens." (EF§V1·controle).
- Leemte: de regel waarmee de engine beslist.
- VOORSTEL: de vijf punten van 3.3. In het kort: geen open blokkade, geen open wezenlijke tekortkoming, de
  themavervangingstest uitgevoerd en vastgelegd, en bij elk criterium een oordeel met een passage. Polish houdt
  niets tegen. Een mens mag een open wezenlijke tekortkoming bewust laten staan (status 'geaccepteerd', met de
  reden erbij); de engine doet dat nooit zelf. Een blokkade kan alleen verdwijnen doordat ze is opgelost, of
  doordat een mens vaststelt dat de melding onterecht was (status 'ingetrokken').

**VR-03 — Het aantal pogingen**

- Notion: "begrensde retries" (BP§QC), zonder getal. De opdracht: "Maximale generatiepogingen: voorlopig drie,
  configureerbaar." (Opdracht, 3).
- Leemte: wat bij tekst één poging is. Drie pogingen kan betekenen: drie manuscriptversies, of een eerste
  versie en daarna drie revisies. Ook open: of de engine meer kandidaten naast elkaar schrijft. Notion deed dat
  alleen als proef ("minstens twee volledige tekstprototypes met dezelfde Story Brief", PL§fase3).
- VOORSTEL: drie manuscriptversies per boek (de eerste en hooguit twee revisies), als instelling. Eén kandidaat
  tegelijk; een extra kandidaat telt als poging. Een technisch mislukte aanroep telt apart (zie 8.2).

**VR-04 — Menselijke goedkeuring bij een tekstwijziging**

- Notion: een tekstwijziging gaat "met reden en menselijke goedkeuring" (M§B). De opdracht: de route tot aan de
  menselijke beoordeling van het boek loopt zonder mens (Opdracht, 1).
- Leemte: of een automatische revisie vóór het eerste vastleggen op een mens moet wachten.
- VOORSTEL: de vier punten van 2.5. Dit is vraag 1 in 10.2.

**VR-05 — Wat de beoordelaar ziet, en of het hetzelfde model mag zijn**

- Notion: gescheiden instructies en oordelen, met dezelfde feiten (HUB§KL, een ouder blok; zie 2.1); "Geen
  verplicht afzonderlijk agent per taak" (BP§ARCH). De opdracht: "afzonderlijke configureerbare redactionele
  beoordelingsaanroepen" (Opdracht, 3).
- Leemte: of de beoordelaar een ander model moet zijn, en of hij het verhaalidee en de eerdere bevindingen
  ziet.
- VOORSTEL: twee aparte aanroepen, elk met een eigen instructie en een eigen instelling voor het model.
  Hetzelfde model mag; een ander model kan worden ingesteld. De beoordelaar ziet wat in 2.4 staat. Bij een
  herbeoordeling oordeelt hij eerst zonder en daarna met de oude bevindingen (8.3). Of een beoordelaar van
  hetzelfde model genoeg vindt, moet worden gemeten (VR-30).

**VR-06 — Het verhaalidee (stap 1)**

- Notion: één voorbeeld van een plotidee dat vóór het schrijven is opgeschreven (EF§R02), en "geen vaste
  plotformule" (M§B).
- Leemte: wat een verhaalidee bevat, of het wordt beoordeeld, en of het een eigen aanroep is.
- VOORSTEL: een korte tekst met vaste onderdelen: `premise` (waar het verhaal over gaat), `theme_function` (wat
  de gezinsgebeurtenis in de plot doet, en wat er zou veranderen als ze werd vervangen), `child_goal` (wat het
  kind wil of doet), `spread_outline` (per spread één regel), `personal_details_used` en
  `uncertainties_kept_open`. Het idee wordt met een versie bewaard. De beoordelaar beoordeelt het niet; hij
  beoordeelt de tekst. Code controleert alleen het aantal spreads tegen het profiel (als signaal) en de
  uitgesloten woorden. Of idee en manuscript in één of in twee aanroepen ontstaan, kiest de bouwer; het idee
  wordt in beide gevallen apart vastgelegd.

**VR-07 — Vrij schrijven of met vaste verhaalfuncties**

- Notion: "Geen methodewinnaar voor vrij/modulair." (EF§V1·status) en "Houd beide schrijfmethodes open."
  (EF§R01).
- Leemte: welke werkwijze de engine als eerste gebruikt.
- VOORSTEL: de compacte schrijfopdracht zonder verplichte functies, omdat dat de geldende werkbasis is. De
  functies uit de proeven (9.5) vormen een tweede, experimentele instructieversie. Bij elk manuscript ligt vast
  met welke werkwijze het is geschreven, zodat ze later te vergelijken zijn.

#### B. Leeftijd, lengte en taal

**VR-08 — Richtwaarde per spread voor drie jaar**

- Notion: een richtwaarde alleen bij de twee voorbeeldboeken: "Richtwaarde voor teksthoudende Sophie-spreads
  circa 30–55 woorden; Noah circa 20–40." (M§C).
- Leemte: de waarde voor drie jaar.
- VOORSTEL: 20 tot 40 woorden per spread met tekst. Dat is het gemiddelde dat uit het profiel zelf volgt
  (200/10 = 20 en 320/8 = 40, zie 5.2). Het is een signaal, geen norm. In de instelling van 5.7 staat op die
  plek nu `null`; dit voorstel vult haar in.

**VR-09 — Signalen voor zinslengte, woordenschat en herhaling**

- Notion: geen getallen (zie 5.6).
- Leemte: of code hier iets mee doet.
- VOORSTEL: code meet per manuscript de zinslengte, de langste zin, de langste woorden en de woorden per
  alinea, en geeft die aan de beoordelaar, met de waarden van de voorbeeldteksten ernaast (9.4). Geen drempel
  en geen automatische bevinding. Een woordenlijst per leeftijd wordt niet gebouwd.

**VR-10 — Te spannend of te eng**

- Notion: geen algemene regel. Wel "leeftijdsgeschiktheid" als aandachtspunt (EF§V1·controle) en wensen per
  boek, zoals "Wel vrolijk houden, niet te spannend." (VL§T05).
- Leemte: wat de engine doet als de ouder er niets over zegt.
- VOORSTEL: de beoordelaar toetst het bij criterium 6, als deel van wat bij de leeftijd past, zonder
  woordenlijst. In deze fase is gevaar, geweld, verdwalen of een zieke of gewonde persoon niet de motor van de
  plot, tenzij de brief het uitdrukkelijk bevat. Een klein verzonnen obstakel mag: "Neutraal avontuur met
  klein fictief obstakel; geen echte angstclaim" (PL§audit). Dit is een voorzichtige standaard van deze
  specificatie, geen regel uit Notion.

**VR-11 — Een spread zonder tekst**

- Notion: het mag, als bewuste keuze (zie 6.3).
- Leemte: wie het beslist, hoe vaak het mag, en of de keten het al aankan. In geen van de zes teksten komt het
  voor.
- VOORSTEL: de mogelijkheid is een instelling. Ze staat uit tot de opmaak en de beeldroute een spread zonder
  tekst hebben beproefd (specificatie 03, deel 11, punt 8 en 9); tot dan schrijft de schrijver voor elke spread
  tekst. Staat ze aan, dan gelden de regels van 6.3: een reden, een beschrijving van wat het beeld toont, en
  hooguit één per boek zonder signaal. Dit is vraag 4 in 10.2.

**VR-12 — Randgevallen van de telregel**

- Notion: de regel in woorden (zie 5.3).
- Leemte: gevallen die in de zes teksten niet voorkomen.
- Nagerekend met de vorm van 5.3: `'s avonds` telt als 2 woorden; `zo'n` als 1; `3,5 jaar` als 3; `tik-tak`
  als 1 en `tik - tak` als 2; een gedachtestreepje scheidt twee woorden. Letters buiten het gewone Latijnse
  bereik, zoals de `Ł` in een naam, ziet die vorm niet als letter.
- VOORSTEL: gebruik een vorm die elke letter herkent (in Python `[^\W_]+(?:['’\-][^\W_]+)*`). Nagerekend: op
  alle 42 spreads van de zes teksten geeft die precies dezelfde woorden als de vorm van 5.3. De telregel heeft
  een versie; verandert hij, dan worden oude tellingen niet overschreven.

#### C. Het manuscript

**VR-13 — De vaste vorm, en wat 'exact' is**

- Notion: geen technische omschrijving (zie 6.7).
- Leemte: de vorm waarin tekst wordt bewaard en vergeleken.
- VOORSTEL: de vijf punten van 6.7. Daarbij: Unicode in de samengestelde vorm (NFC), regeleinden als LF, één
  lege regel tussen alinea's, geen tabs, en sha256 over UTF-8 als vingerafdruk. De engine 'verbetert' geen
  tekens. Nieuwe manuscripten volgen de zes teksten: gekrulde enkele aanhalingstekens om wat iemand zegt en
  een rechte apostrof binnen een woord. Dat is een stijlregel in de instructie van de schrijver, geen blokkade.
  Of de rechte apostrof in druk een gekrulde moet worden, is een typografische keuze voor de eigenaar (vraag 11
  in 10.2). De engine vervangt hem niet zelf: dan is de gedrukte tekst niet meer exact.

**VR-14 — Nadruk en vet**

- Notion: "Geen schaduw, decoratieve letters, willekeurig vet, paginanummers of extra tekst tenzij in template
  expliciet gekozen." (VF§L4). In de teksten staat één vette passage: het bordje in Sophie B.
- Leemte: of een manuscript opmaak mag dragen.
- VOORSTEL: nee. Het manuscript is platte tekst; nadruk gaat met accenten en hoofdletters, zoals in de
  voorbeelden. Het bordje in Sophie B wordt als gewone tekst gezet. Wil de eigenaar later vet of cursief in
  het manuscript, dan is dat een uitbreiding van de vaste vorm met een eigen versie.

**VR-15 — Titel en ondertitel**

- Notion: de regels voor de kaft (zie 6.4). Wie de titel schrijft en hoe lang hij mag zijn: niet in Notion.
- VOORSTEL: de vier punten van 6.4. Daarbij: de naam van het kind staat in de titel, tenzij de schrijver een
  reden geeft om het anders te doen (vijf van de zes voorbeelden doen het zo, en de kaft vraagt "Naam
  prominent", VF§4.5D). Een grens aan de lengte stelt dit document niet voor; de kaftcontrole meldt of de
  titel past (specificatie 03, deel 7).

**VR-16 — Een opdracht voorin en andere tekst buiten het verhaal**

- Notion: niets (zie 6.5). De vragenlijst vraagt er ook niet naar.
- Leemte: wat er buiten het verhaal in het boek staat, en wie het schrijft.
- VOORSTEL: de engine schrijft deze teksten in deze fase niet. De velden blijven leeg tot een mens ze vult.
  Dit is vraag 5 in 10.2.

**VR-17 — Minder verhaalspreads dan het aantal pagina's vraagt**

- Notion: "Dit betreft narratieve spreads, niet fysieke paginatelling; front-/backmatter en drukkerimpositie
  apart." (M§C). De opdracht: 24 pagina's als eerste werkdoel, zonder "geforceerde verhaaltekst of
  betekenisloze pagina’s" (Opdracht, 3).
- Leemte: zes spreads zijn 12 pagina's, acht zijn er 16, tien zijn er 20. Het werkdoel is 24.
- VOORSTEL: het verhaal bepaalt het aantal spreads, binnen het profiel. De verhaalmodule kent het aantal
  pagina's van de drukker niet en rekt nooit op. Ze levert het aantal spreads en meldt het verschil met het
  werkdoel als gegeven, niet als fout. De rest is werk voor het paginaplan (specificatie 03, deel 11, punt 10).

**VR-18 — De manuscriptversie als eenheid**

- Notion: het veld `manuscript_version` in het promptmanifest (M§F); de regels gaan steeds over het hele
  manuscript.
- De repository: verhaaltekst per scène met versies; geen versie van het manuscript als geheel (gelezen op
  18-12-2026).
- Leemte: waar het manuscript als geheel vastligt, en hoe het zich verhoudt tot de tekst per scène.
- VOORSTEL: een manuscriptversie is een eigen, onveranderlijk gegeven: de titel, de ondertitel, de spreads in
  volgorde met tekst en hash, en de herkomst (6.8). De tekst per scène die de opmaak gebruikt, wordt daaruit
  overgenomen en verwijst ernaar. Bij de export controleert de engine dat de tekst per scène gelijk is aan de
  vastgelegde manuscriptversie. Wijzigt een mens in het Lab de tekst van een scène, dan ontstaat een nieuwe
  manuscriptversie die opnieuw wordt beoordeeld; het is geen losse correctie.

#### D. Inhoud en personalisatie

**VR-19 — Onbekend geslacht: wat code controleert**

- Notion: de regels van 7.8. De opdracht noemt het als verplichte test: "Onbekend babygeslacht." (Opdracht,
  14).
- Leemte: welke woorden code zoekt, en wat er met voornaamwoorden gebeurt.
- VOORSTEL: is het antwoord 'onbekend' of 'neutraal', dan zoekt code in de titel en in elke spread naar
  `broertje` en `zusje`, ook in het meervoud en in samenstellingen. Een treffer gaat naar de beoordelaar. Staat
  een van de twee er als feit, dan is dat een blokkade (H2). Staan ze er samen als open vraag ('een broertje of
  een zusje'), dan is het geen fout. Woorden als jongetje en meisje en alle voornaamwoorden beoordeelt de
  beoordelaar; code kan niet zien naar wie ze verwijzen.

**VR-20 — Namen in de tekst**

- Notion: het kind heet bij de roepnaam; personagekaarten hebben een "rol en hoe kind hen noemt, optionele
  naam" (VL§V1.1, vraag 6); naar de naam van de baby wordt niet gevraagd.
- Leemte: of een voornaam van een volwassene in de tekst mag, of de schrijver bijfiguren een naam mag geven, en
  of de baby een naam krijgt.
- VOORSTEL: familieleden staan in de tekst met de aanspreekvorm van het kind, niet met hun voornaam, tenzij de
  aanspreekvorm zelf een voornaam is. Zo doen alle zes teksten het. Een verzonnen figuur die geen familie is,
  mag een verzonnen naam krijgen; in Sophie B bedenken Sophie en mama een naam voor een getekende olifant. De
  baby krijgt nooit een verzonnen naam. Geeft de ouder de naam van de baby zelf op, dan mag de tekst die pas
  gebruiken als de naam in de bevestigde samenvatting staat (specificatie 01, GAP-10). Echte anderen, zoals een
  juf of een buurkind, komen alleen voor als ze op een personagekaart staan.

**VR-21 — Het hoofdkind met 'die', 'bij naam' of 'anders'**

- Notion: de keuze bestaat (VL§V1.1, vraag 2). Er is geen voorbeeldtekst en er zijn geen regels voor de
  zinsbouw.
- Leemte: hoe zo'n tekst eruitziet.
- VOORSTEL: de schrijver krijgt het antwoord letterlijk mee. Bij 'bij naam' gebruikt hij voor het kind geen
  voornaamwoord en geen 'zijn' of 'haar'. Bij 'die' gebruikt hij 'die'. Bij 'anders' is de eigen tekst van de
  ouder nodig; ontbreekt die, dan gaat het boek naar een mens. Woorden als 'grote broer' en 'grote zus' alleen
  als ze bij het antwoord passen of als de ouder ze zelf gebruikt. De beoordelaar let erop dat de tekst
  natuurlijk blijft. Dit is onbeproefd. Zie ook specificatie 01 (GAP-31) en vraag 10 in 10.2.

**VR-22 — Welk profiel bij welke leeftijd**

- Notion: "2/3/4/5 jaar; anders → buiten pilot (R)." (VL§V1.1), en drie profielen: 2, 3 en 4–5 jaar (M§C).
- Leemte: een kind dat 'bijna 4' is, en een boek dat ook aan een jonger kind wordt voorgelezen.
- VOORSTEL: het profiel volgt alleen uit de leeftijd in hele jaren (zie 5.7). Een opmerking van de ouder gaat
  mee als context. De schrijver mag binnen het streefgebied hoog of laag gaan zitten als de brief daar
  aanleiding toe geeft. Buiten 2 tot en met 5 jaar wordt geen manuscript gemaakt (specificatie 01, GAP-08 en
  GAP-11).

**VR-23 — Uitsluitingen toetsbaar maken, en wat er zeker in moet**

- Notion: de regels van 7.10.
- Leemte: hoe een uitsluiting een toets wordt, wat 'niet te veel' betekent, en wat er gebeurt als iets wat er
  zeker in moest, ontbreekt.
- VOORSTEL: de vier punten van 7.10. Bij een maatwens ('niet te veel X') geldt de uitleg die de ouder heeft
  bevestigd; wanneer daarom wordt gevraagd, staat in specificatie 01 (hoofdstuk 3). Ontbreekt een detail dat de
  ouder als onmisbaar heeft gemarkeerd, dan is dat een wezenlijke tekortkoming. Botst het detail met een harde
  randvoorwaarde, dan legt de beoordelaar de reden vast en ziet de mens het als open punt bij de beoordeling
  van het boek.

**VR-24 — Is beschamen een blokkade of een wezenlijke tekortkoming**

- Notion: de briefs noemen beschaming, liefde als beloning en een gegarandeerde oplossing afkeurcriteria. V1.0
  deelt ze niet in bij een van de drie soorten ernst. De Master noemt ze als grens: "Geen diagnose, garantie
  dat problemen verdwijnen, gedwongen trots of verantwoordelijkheid voor baby." (M§B).
- Leemte: de soort ernst.
- VOORSTEL: blokkade. Het verschil met een wezenlijke tekortkoming zit alleen bij de mens: een blokkade kan een
  mens niet bewust laten staan (VR-02). Een grensgeval zoals bij Sophie B (zie 3.9) blijft een aandachtspunt.
  Dit is vraag 8 in 10.2.

**VR-25 — Merknamen**

- Notion: alleen historisch: "Geen merknamen in commerciële tekst/beeld zonder beoordeling, generiek speelgoed
  gebruiken." (BP§H4).
- Leemte: wat de schrijver doet als de ouder een merk of een televisieprogramma noemt.
- VOORSTEL: de tekst gebruikt de soortnaam (bouwstenen, een tekenfilm), ook als de ouder het merk noemt. De
  brief bewaart wat de ouder schreef. Code kan een door mensen bijgehouden lijst van merknamen zoeken; een
  treffer is een signaal voor de beoordelaar. Wil de ouder het merk uitdrukkelijk terugzien, dan beslist een
  mens. Dit is vraag 9 in 10.2.

#### E. Keten, toetsen en leren

**VR-26 — De uitkomst van de themavervangingstest vastleggen**

- Notion: geen vorm.
- VOORSTEL: de vijf velden van 4.5, met drie mogelijke uitkomsten. De uitkomst alleen keurt nooit af; dat doet
  de bevinding die eruit volgt.

**VR-27 — De tekst past niet in de tekstzone**

- Notion: de regels van 6.7.
- De repository: de opmaak meldt een blokkerende fout en raadt een mens drie dingen aan: de tekst inkorten, een
  kleinere letter voor het hele boek, of een indeling met de tekst op een eigen pagina (`engine/checks.py`,
  gelezen op 18-12-2026 en 19-12-2026; zie 11.2, nummer 12).
- Leemte: de weg terug van de opmaak naar de redactie, in een keten zonder mens.
- VOORSTEL: de pascontrole draait al vóór het vastleggen, op de tekst alleen. Zo wordt een tekst die niet past
  herzien voordat er beeld is gemaakt. Past een spread niet, dan probeert de opmaak eerst het tekstkader en de
  regelverdeling. Lukt dat niet, dan komt er een bevinding met als bron de code, bij die spread. De schrijver
  herziet alleen die spread; daarna volgt de volledige herbeoordeling. Dat telt als een poging. De engine kort
  nooit zelf in en verkleint de letter niet.

**VR-28 — Voorleesinteractie**

- Notion: een optie die nog getoetst moet worden (zie 7.11).
- VOORSTEL: staat uit. Zet de eigenaar haar aan, dan gelden de regels van 7.11 en toetst de beoordelaar dat het
  verhaal niet van een antwoord afhangt. Dit is vraag 12 in 10.2.

**VR-29 — Voorbeeldteksten in de instructie van de schrijver**

- Notion: de teksten zijn tekstprototypes; over gebruik als voorbeeld voor een model staat er niets. De
  schrijfopdracht vraagt "een oorspronkelijk, leuk Nederlands voorleesverhaal" (EF§V1·schrijfopdracht).
- Leemte: of de teksten als voorbeeld in de instructie mogen staan. Het risico is dat nieuwe verhalen kopieën
  worden (zie 9.5).
- VOORSTEL: begin zonder volledige voorbeeldteksten in de instructie; geef wel de stijlkenmerken van 7.13 mee.
  Code vergelijkt elk nieuw manuscript met de zes teksten en met eerdere manuscripten (gelijke zinnen, dezelfde
  titel). Veel overlap is een signaal voor de beoordelaar bij criterium 1. Blijkt de kwaliteit zonder
  voorbeelden te laag, dan is een instructie met voorbeelden een nieuwe versie die eerst wordt getest. Dit is
  vraag 7 in 10.2.

**VR-30 — De vaste toetsset, en wanneer de beoordelaar goed genoeg is**

- Notion: "fixed regression cases + fresh contrast cases" (M§H) en "Geen universele drempel vastgesteld, geen
  gemeten detectiescores." (BP§QC).
- Leemte: welke gevallen het zijn, en een grens.
- VOORSTEL: de set van 9.5: de zes teksten en de bewerkte kopieën. Geen grens vooraf. De engine toont per
  soort fout wat de beoordelaar vond, miste en onterecht meldde, naast het oordeel van een mens. In de pilot
  leest een mens elk manuscript; Notion vraagt dat voor de "eerste 10–20 betaalde orders" (EF§V1·overdracht).
  Dit sluit aan op specificatie 03 (deel 11, punt 16).

**VR-31 — De open revisie van Mila, en de ontbrekende voorbeelden**

- Notion: "Aanpassing spread 4 is de belangrijkste revisie; overige suggesties optioneel." (EF§R03); niet
  uitgevoerd. Wat er verder ontbreekt, staat in 9.7.
- VOORSTEL: Mila blijft in de oorspronkelijke vorm het voorbeeld tot de eigenaar beslist (vraag 6 in 10.2).
  Voor de ontbrekende gevallen maakt de engine in de testfase nieuwe verzonnen gevallen; de Story Briefs van
  Emma, Lucas en Levi bestaan al. Wat de engine schrijft, is testuitvoer. Het wordt pas een vast voorbeeld als
  de eigenaar het heeft beoordeeld.

**VR-32 — Versies van instructies en modellen, wissels en weigeringen**

- Notion: "Start altijd met juiste project-ID, intakeversie, Story Brief, manuscriptversie,
  style/layout-configuratie en relevante canonassets." (M§A) en "Productie gebruikt alleen expliciet
  vrijgegeven configuraties" (BP§ARCH). De eigenaar: de twee regels over modelwissels (zie 8.4 en 8.5).
- Leemte: wat er bij het verhaal precies wordt vastgelegd.
- VOORSTEL: de tabel van 8.4 en de regels van 8.8, in lijn met specificatie 04 (hoofdstuk 5).

**VR-33 — Hardop voorlezen kan de engine niet**

- Notion: de toets is hardop lezen: is het verhaal "prettig hardop te lezen?" (EF§V1·controle). De Master wil
  "leesduur hardop, natuurlijke pauzes" meten (M§C).
- Leemte: een taalmodel leest niet hardop, en een geschatte leesduur is geen meting.
- VOORSTEL: de engine beweert nergens dat een tekst is voorgelezen. De beoordelaar oordeelt op de tekst. Een
  geschatte leesduur heet uitdrukkelijk een schatting, of blijft weg. Bij de beoordeling door een mens in het
  Lab is 'hardop gelezen' een apart gegeven, zodat later bekend is voor welke teksten dat is gedaan.

### 10.2 Vragen aan de eigenaar

Geen van deze vragen houdt de bouw tegen. De laatste kolom zegt wat de engine doet tot er een antwoord is.

| Nr. | Vraag | Waarom het ertoe doet | Tot er een antwoord is | Zie |
| --- | --- | --- | --- | --- |
| 1 | Moet een mens elke automatische revisie van de tekst goedkeuren voordat de engine verdergaat? Of is de goedkeuring van het hele boek achteraf genoeg? | De Master vraagt menselijke goedkeuring bij een tekstwijziging; de opdracht vraagt een route zonder mens tot aan de beoordeling van het boek | Revisies vóór het eerste vastleggen gaan zonder mens, elk als nieuwe versie met reden. Een mens keurt het boek goed, voor precies die versie. Sophie A en Noah C herziet de engine nooit zelf | 2.5, VR-04 |
| 2 | Hoeveel pogingen krijgt de tekst: drie versies in totaal, of een eerste versie en daarna drie revisies? | De opdracht zegt "Maximale generatiepogingen: voorlopig drie, configureerbaar." (Opdracht, 3) en dat kan op twee manieren worden gelezen. Het bepaalt de kosten en wanneer een mens wordt gevraagd | Drie versies in totaal, als instelling | 8.2, VR-03 |
| 3 | Gelden de lengteprofielen (150–250, 200–320 en 280–480 woorden) nu als werkwaarde? En is 20–40 woorden per spread voor drie jaar goed? | Notion noemt ze een kandidaat en zegt dat de eigenaar ze wil vaststellen. Voor drie jaar is er geen tekst en geen richtwaarde per spread | Ze gelden als streefwaarde. Een afwijking is een signaal en houdt niets tegen | 5.1, 5.4, VR-08 |
| 4 | Mag de engine een spread zonder tekst maken? | Notion staat het toe, maar het is nooit beproefd, ook niet in de opmaak | Uit, tot de opmaak en de beeldroute het aankunnen | 6.3, VR-11 |
| 5 | Wat staat er in het boek buiten het verhaal (een opdracht voorin, een slotpagina, de achterkant), en wie schrijft dat? | Notion zegt er niets over. Het boek heeft meer pagina's dan het verhaal vult | De engine schrijft het niet. Lege velden blijven leeg | 6.5, VR-16, VR-17 |
| 6 | Wordt bij Mila de voorgestelde zin in spread 4 doorgevoerd? | Notion noemt het de belangrijkste revisie, maar ze is niet uitgevoerd | De oorspronkelijke tekst blijft het voorbeeld | 9.6, VR-31 |
| 7 | Mogen de vier geaccepteerde teksten als voorbeeld in de instructie van de schrijver staan? | Met voorbeelden schrijft een model vaak beter, maar het gaat ook kopiëren | Nee. Alleen de stijlkenmerken gaan mee | 9.5, VR-29 |
| 8 | Zijn beschamen, liefde als beloning en een beloofde oplossing altijd een blokkade, die ook een mens niet bewust kan laten staan? | Notion noemt ze een grens, maar deelt ze niet in | Ja, een blokkade | 3.9, VR-24 |
| 9 | Vervangt de engine merknamen en titels van programma's door de soortnaam? | De enige regel is historisch. Een ouder kan het merk juist willen terugzien | Ja. Wil de ouder het merk uitdrukkelijk, dan beslist een mens | 7.12, VR-25 |
| 10 | Mag de engine een boek schrijven voor een kind waarover met 'die' of 'bij naam' wordt gesproken, zonder dat er een voorbeeld is? | De vragenlijst biedt de keuze, maar er is geen tekst die laat zien hoe het klinkt | Ja, volgens VR-21. De beoordeling door een mens krijgt er een aparte opmerking bij | 7.9, VR-21 |
| 11 | Blijft de rechte apostrof in woorden als `auto's` zo in druk, of wordt het voor nieuwe teksten een gekrulde? | De gedrukte tekst moet exact het manuscript zijn. De engine mag het teken dus niet zelf vervangen | Nieuwe teksten volgen de zes voorbeelden. Er wordt niets vervangen | 6.7, VR-13 |
| 12 | Voorleesinteractie (een vraag aan het luisterende kind): aan of uit? | Notion noemt het een optie die nog getoetst moet worden | Uit | 7.11, VR-28 |

---

## 11. Verantwoording

### 11.1 Wat is nagelopen

Alles hieronder is op 18-12-2026 uitgevoerd met hulpprogramma's buiten de repository, en op 19-12-2026 bij de
tweede controle opnieuw, met eigen hulpprogramma's (zie 11.5). De getallen zijn de stand na die tweede controle.
Voor dit document is geen code van de repository gewijzigd, geen test van de repository gedraaid en geen
taalmodel aangeroepen.

| Controle | Uitkomst |
| --- | --- |
| Notion gelezen | Acht pagina's, rechtstreeks en alleen-lezen (zie 1.1), op 18-12-2026 en opnieuw op 19-12-2026. Geen pagina kwam afgekapt binnen. Beide keren dezelfde tekst |
| Notion vergeleken met de kopie van 17-12-2026 | Zeven pagina's teken voor teken gelijk; van de achtste (PI) was er geen kopie |
| Elk citaat tegen de gelezen tekst | Er staan 651 teksten tussen rechte dubbele aanhalingstekens in dit document. Alle 651 staan letterlijk in een bron; niet gevonden: 0. Bij 606 heeft een hulpprogramma ook nagegaan dat ze onder de genoemde kop staan. Bij de andere 45 staat de bron in de zin of de kop ervoor, of hoort de verwijzing erachter bij het volgende citaat; die zijn met de hand nagelopen. Onder een verkeerde kop: 0 |
| Sectienummers van de opdracht | Bij 39 citaten uit de opdracht met een sectienummer is nagegaan dat het citaat in die sectie staat; 3 andere komen uit de aanvullende randvoorwaarden. Fout: 0 |
| Verwijzingen naar een vraag van de vragenlijst | Alle 22 verwijzingen 'VL§V1.1, vraag N' wijzen naar de vraag waar het citaat of het onderwerp staat. Fout: 0 |
| De telregel | De uitvoerbare vorm van 5.3 geeft voor alle 14 spreads van Sophie A en Noah C de getallen van de Master. Een vorm die elke letter herkent (VR-12), geeft op alle 42 spreads dezelfde woorden |
| De zes voorbeeldbestanden teruggelezen | Elke spread staat als aaneengesloten tekst in de gelezen Notion-pagina, onder de kop van die spread. Woorden, alinea's, tekens en hashes zijn opnieuw berekend en gelijk aan wat in het bestand staat |
| De vorm van de teksten | Geen tabs, geen dubbele spaties, geen spaties aan begin of eind, geen regelovergang binnen een alinea, alles in de samengestelde vorm (NFC) |
| Sophie A en Noah C op twee plekken | Sophie A is in de Master en in het Editorial Framework per alinea gelijk. Noah C staat in de Master zonder alinea's; de woorden en leestekens zijn gelijk |
| De bestaande opmaak | De opschoning in `engine/typeset.py` (`print_text`) laat alle 42 spreads ongemoeid. Het lettertype in de repository (Andika; gewoon, vet en cursief) kan alle tekens van de zes teksten drukken |
| De eigen metingen van 9.3 en 9.4 | Twee keer berekend, met dezelfde uitkomst |
| Verwijzingen binnen dit document | Elke verwijzing naar een paragraaf, een `VR`-nummer of een `H`-nummer wijst naar iets wat bestaat |
| Privacy | Het document en de zes bestanden zijn doorzocht op de naam van de eigenaar, op voornamen van familieleden uit Notion, op namen van schrijvers van bronnen, op e-mailadressen en op webadressen. Niets gevonden |

Wat deze controles niet zeggen: dat de samenvattingen in eigen woorden kloppen, dat de afleidingen juist zijn,
of dat de voorstellen goed zijn. Dat vraagt een lezer. Daarom is het document na het schrijven nog één keer
naast de Notion-tekst gelegd; wat bij de controle en het teruglezen is aangepast, staat aan het eind van 11.3.
Daarna hebben twee controleurs die het document niet schreven het nagelopen; wat zij vonden en verbeterden,
staat in 11.5.

### 11.2 Waar de bronnen van elkaar verschillen

| Nr. | Verschil | Wat geldt in dit document | Zie |
| --- | --- | --- | --- |
| 1 | De Master vraagt bij elke tekstwijziging "menselijke goedkeuring" (M§B). De opdracht vraagt een route zonder mens tot aan de beoordeling van het boek (Opdracht, 1) | Een echte spanning. Voorstel: revisies vóór het eerste vastleggen zonder mens; goedkeuring door een mens voor het hele boek, per versie. De eigenaar beslist | 2.5, vraag 1 |
| 2 | 13 december: geen vast woordenaantal. 16 december: streefgebieden per leeftijd | Een schijnbare spanning. De streefgebieden gelden, als richtwaarde | 5.4 |
| 3 | De opdracht noemt de Notion-documenten "de relevante vastgestelde specificaties" (Opdracht, 2). Notion noemt het Editorial Framework V1.0 "een werkversie, geen definitief productiebewijs" (EF§V1·status) | Per onderdeel het label dat Notion zelf geeft. De opdracht maakt de voorlopige standaard tot de werkstandaard voor de bouw | 1.2, 1.3 |
| 4 | Paginatitels lopen achter op de inhoud: het Editorial Framework heet 'V0.1' en bevat V1.0; Personalization Logic heet 'V0.1' en bevat V0.2; de vragenlijst heet 'V0.2' en bevat V1.1 | Het nieuwste inhoudslabel in de pagina | 1.1 |
| 5 | De themavervangingstest heeft twee omschrijvingen: "plot en uitkomst" (EF§R02) en "plot of betekenis" (EF§V1·controle) | De tweede, uit de werkstandaard. De eerste als uitleg | 4.1 |
| 6 | Criterium 6 heet "Emotionele geloofwaardigheid" in de rubric en in de Master (EF§RUB, M§B), en "emotionele/ontwikkelingsgeloofwaardigheid" in V1.0 (EF§V1·sturing). De opdracht gebruikt de lange naam | De lange naam, met de ontwikkeling erbij | 3.9 |
| 7 | Criterium 3 heet "Samenhang" in de rubric (EF§RUB) en "samenhang en thematische functie" in V1.0 (EF§V1·sturing) | De naam uit V1.0 | 3.6 |
| 8 | 13 december: "tekst kan in beeldfase worden bijgesteld" (EF§V1·overdracht). 16 december: tekst wijzigt alleen als aparte redactionele revisie (M§B) | Beide: de tekst mag later veranderen, maar alleen als nieuwe versie met een reden, nooit via het beeld | 2.6 |
| 9 | De historische blauwdruk heeft cijfers 1 tot 5 met een ondergrens, oude woordenaantallen en een vaste verhaalboog. De geldende tekst wijst cijfers, vaste aantallen en een vaste vorm af | De geldende tekst. Het historische staat erbij als HYPOTHESE | 3.3, 3.10, 5.5 |
| 10 | Sectie G van de Master heet "Approved source manuscripts"; de beoordelingen noemen dezelfde teksten "voorlopig geaccepteerd" en Noah C uitdrukkelijk "niet als verkoopklaar geïllustreerd boek" (EF§R02C) | Vastgesteld als bron voor de voorbeeldboeken; de kwaliteit van de tekst blijft voorlopig | 9.1 |
| 11 | De tekst van Noah C zegt niet wie de baby draagt. De scènenotitie in de Master beschrijft de moeder met "hand on pregnant belly" (M§G), terwijl de vragenlijst er niet naar vraagt | Voor de tekst: niet benoemen tenzij opgegeven. Voor het beeld: specificatie 01 (GAP-22) en specificatie 03 | 7.9 |
| 12 | De repository meldt tekst die niet past als blokkerende fout en raadt een mens drie dingen aan: de tekst inkorten, een kleinere letter voor het hele boek kiezen, of een indeling met de tekst op een eigen pagina kiezen (`engine/checks.py`, gelezen op 18-12-2026 en 19-12-2026). Notion: de opmaak kort nooit zelf in, de letter wordt niet vanzelf kleiner, en inkorten is een redactionele revisie | De regel van Notion. Een ingekorte tekst is een nieuwe manuscriptversie; een kleinere letter is een keuze voor het hele boek en nooit een automatische stap | 6.7, VR-18, VR-27 |
| 13 | De repository kent bij beoordelingen een cijfer van 1 tot 5. Notion wil voor de redactionele criteria geen cijfers | Geen cijfers voor de redactionele criteria | 3.3, VR-01 |
| 14 | Het voorbeeldboek in de repository ('Mila en de verdwenen ster') is geen tekst uit Notion en gaat niet over een gezinsgebeurtenis. De Master wijst Sophie A en Noah C aan als bron voor de voorbeeldboeken | Het voorbeeldboek van de repository is een opmaakvoorbeeld, geen redactioneel voorbeeld | 9.1 |

### 11.3 Verschillen met eerdere notities

Vóór dit document bestonden er samenvattingen van Notion (van 17-12-2026 en eerder). Die zijn als wegwijzer
gebruikt; Notion zelf was steeds de bron. Dit is anders of nieuw ten opzichte van die notities:

1. De beoordelingstabellen in Notion hebben eigen rijen (zoals 'Opening', 'Verhaalontwikkeling',
   'Humor/ritme', 'Slot'), niet de zes criteria. De goede en slechte tekenen per criterium in hoofdstuk 3 zijn
   dus door deze specificatie bij een criterium ingedeeld. De notities wekten de indruk dat Notion per
   criterium beoordeelt.
2. De themavervangingstest heeft in Notion twee omschrijvingen (zie 4.1). De notities gaven er één.
3. Notion komt ook bij Mila tot de positieve uitkomst ("de baby is niet slechts decor", EF§R03), zonder de
   test daar bij naam te noemen (zie 4.4). De notities noemden alleen Sophie B en Noah C als positief voorbeeld.
4. In Sophie B staat één passage vet (het bordje). Dat stond niet in de notities.
5. De paginatitels lopen achter op de inhoud (zie 11.2, nummer 4).
6. Notion geeft bij twee pagina's twee tijdstippen (zie 1.1). De notities gaven er één.
7. Voor dit document zijn ook de vragenlijst, Personalization Logic, het Visual Framework en de Project
   Instructions rechtstreeks gelezen, voor de onderdelen die de tekst raken.
8. De specificaties 01, 03 en 04 bestaan nu ook. Waar ze hetzelfde onderwerp raken (tekstlengte, exacte tekst,
   reservemodel), verwijst dit document ernaar in plaats van het te herhalen.
9. Nieuw in dit document: de vaste vorm van een manuscript, de hashes, de eigen metingen aan de zes teksten en
   de uitvoerbare vorm van de telregel.
10. De opdracht noemt de Notion-documenten vastgesteld; Notion noemt de redactionele standaard voorlopig (zie
    11.2, nummer 3).

Bij de controle en het teruglezen tegen Notion is dit nog aangepast:

- Twee getallen uit de Master waren in eigen woorden weergegeven maar als citaat gezet; ze staan er nu
  letterlijk (9.3).
- 'Vaak een vraag aan het eind van een spread' is vervangen door de telling: 8 van de 42 spreads (3.5, 7.13,
  9.4).
- De verwijswoorden voor het hoofdkind zijn nageteld: 'ze' en 'haar' bij Sophie en Mila, 'zijn' bij Noah (7.9).
- Een treffer op 'broertje' of 'zusje' bij een onbekend geslacht was een blokkade genoemd. Dat is nu: eerst
  naar de beoordelaar, omdat 'een broertje of een zusje' als open vraag geen fout is (7.8, VR-19).
- De waarschuwing over de verschillende kinderen met de naam Mila is toegevoegd (9.1).
- Uit de bronnencheck van het Editorial Framework zijn drie grenzen alsnog letterlijk opgenomen: geen
  universele plotcurve (3.6), geen vast aantal herhaalde zinnen (3.10), en meer invoer geeft geen betere plot
  (3.8).
- Drie controles uit de Master die de tekst raken, stonden er niet bij naam in: QA-NEW02 (5.4), QA-NEW04
  (6.2) en QA-NEW06 (6.6). Ook de regel om bedoelde wijzigingen en fouten apart bij te houden is toegevoegd
  (8.4).
- Toegevoegd: een leeg veld in een menselijke beoordeling is geen oordeel (8.4), en toetsen alleen met
  verzonnen kinderen (9.5).
- Vijf voorstellen uit hoofdstuk 10 waren alleen daar genoemd. Ze hebben nu een verwijzing vanuit de tekst
  (2.5, 4.5, 5.7, 7.9, 8.4).

### 11.4 Wat niet na te gaan was

| Onderwerp | Wat ontbreekt |
| --- | --- |
| Afbeeldingen en bestanden | De gelezen pagina's bevatten alleen tekst. Beelden die Notion bij naam noemt, zijn niet gezien. De tekst van 116 woorden die het beeldmodel zelf schreef, is daardoor niet beschikbaar (6.6) |
| Het beoordelingsformulier van de eigenaar | Alleen de ingevulde antwoorden staan in Notion. Het formulier zelf en de volledige antwoordschaal niet (3.3) |
| Voorlezen | Of de teksten hardop zijn voorgelezen, staat niet vast (1.4) |
| Kinderen en ouders | Er is geen test met kinderen of ouders. Geen enkele uitspraak over kwaliteit in dit document is daarmee getoetst |
| Een taalmodel | Er is niets tegen een taalmodel uitgevoerd. Onbekend is of een model volgens deze regels een goed verhaal schrijft, en of een beoordelaar vindt wat de eigenaar vond. De verwachtingen in 9.5 zijn doelen om te meten |
| De revisiestap | Notion heeft nooit een bestaande tekst herzien en opnieuw beoordeeld (8.1). De regels van 8.3 zijn daardoor onbeproefd |
| Drie jaar, twee moeders, 'die' of 'bij naam', een spread zonder tekst, een harde uitsluiting | Er is geen voorbeeldtekst (9.7). De voorstellen daarvoor zijn niet aan een tekst getoetst |
| Andere Notion-pagina's | Niet gelezen voor dit document: de webshoppagina, het projectrapport en de twee pagina's met marktonderzoek. De Master noemt het Editorial Framework als bron voor de manuscripten en de criteria (M§A) |
| Wijzigingen in Notion na 19-12-2026 | Niet bekend. Op 19-12-2026 was er sinds 16-12-2026 niets aan de acht pagina's veranderd (zie 11.5). De tijdstippen in 1.1 laten zien wat is gelezen |
| Het lettertype voor het boek | De tekens zijn alleen nagegaan voor Andika, het lettertype in de repository. Notion noemt EB Garamond als kandidaat; dat lettertype stond niet in de repository toen dit werd nagegaan |
| De repository | Wat hier over de code staat, is gelezen op 18-12-2026. De onderdelen die dit document noemt (`engine/checks.py`, `engine/typeset.py`, `core/taxonomy.py`, `core/books.py`, `core/reviews.py` en de migraties) zijn op 19-12-2026 opnieuw gelezen; wat hier staat, klopte toen nog. Anderen werken aan de code; het kan zijn veranderd |
| De andere specificaties | De verwijzingen naar specificatie 01, 03 en 04 (hoofdstukken, `GAP-…`, 'punt …') klopten op 18-12-2026 en opnieuw op 19-12-2026. Specificatie 03 en 04 lagen toen nog niet vast in git; ze kunnen nog veranderen |
| De hashes | Ze horen bij de vaste vorm van dit document. Ze zeggen niets over de vorm die de bouwer kiest (VR-13) |

### 11.5 Onafhankelijke controle van dit document

Twee controleurs die dit document niet schreven, hebben het tegen de bronnen gelegd. De eerste controle begon op
18-12-2026 en werd onderbroken door een gebruikslimiet. De verbeteringen van die controle stonden al in het
document, maar waren nog niet nagekeken. De tweede controle heeft op 19-12-2026 het hele document opnieuw
nagelopen, met eigen hulpprogramma's, en daarbij ook die verbeteringen. Hieronder staat de stand na de tweede
controle.

- **Opnieuw gelezen.** Alle acht pagina's uit 1.1 zijn op 19-12-2026 opnieuw live uit Notion gehaald (alleen
  lezen). Ze zijn teken voor teken gelijk aan de kopieën waarmee dit document is geschreven, en zeven ook aan
  de kopie van 17-12-2026. Pagina-id's, titels en tijdstippen in 1.1 kloppen. Geen pagina kwam afgekapt binnen.
- **De zes voorbeeldbestanden.** Alle 42 spreads zijn teken voor teken gelijk aan de tekst in het Editorial
  Framework. De enige afwijking is bedoeld en staat in het bestand zelf: het bordje in Sophie B, spread 3, is in
  Notion vet en staat in het bestand zonder opmaak. Woorden, alinea's, tekens en hashes zijn met een eigen
  teller opnieuw berekend en gelijk aan de bestanden en aan de tabellen in 5.9, 9.2 en 9.3: Sophie A 319
  woorden, Sophie B 301, Noah A 140, Noah B 123, Noah C 188 en Mila 291. Een telregel die elke letter herkent
  (VR-12), geeft dezelfde getallen. Sophie A is in de Master per alinea gelijk; Noah C staat daar zonder
  alinea's, met dezelfde woorden en leestekens. Elk citaat in de zes bestanden staat in de bron.
- **Citaten.** Er staan 651 teksten tussen rechte dubbele aanhalingstekens in dit document, en alle 651 staan
  letterlijk in een bron. Bij 606 heeft een hulpprogramma ook de plek nagegaan; de andere 45 zijn met de hand
  nagelopen. Niet gevonden: 0. Onder een verkeerde kop: 0. De schrijver telde eerder 631 en de eerste controle
  642. Die getallen horen bij een eerdere stand van het document of bij een andere manier van tellen; ze zijn
  niet nagerekend. Ook nagekeken: de nummers uit Notion die het document noemt (`PL-…`, `CV-…`, `QA-NEW…`,
  `VS04`), de velden van de Cover Brief, de 22 verwijzingen naar een vraag van de vragenlijst en de
  sectienummers van de opdracht. In de acht pagina's bestaat geen regel met een nummer `ED-…`.
- **Koppen en verwijzingen.** De kopnamen in 0.4 en 1.1 zijn koppen van de genoemde pagina. Elke verwijzing
  binnen het document bestaat: de paragrafen, VR-01 tot en met VR-33, H1 tot en met H5 en de twaalf vragen.
  De verwijzingen naar specificatie 01, 03 en 04 wijzen naar bestaande onderdelen met de genoemde inhoud. Dat
  is de stand van 19-12-2026; specificatie 03 en 04 lagen toen nog niet vast in git.
- **Opmaak en lettertype.** Opnieuw uitgevoerd: `print_text` laat alle 42 spreads ongemoeid, en Andika (gewoon,
  vet en cursief) kan elk teken drukken. De teksten bevatten letters, spaties, de leestekens `.` `,` `!` `?`
  `:` `-`, de rechte apostrof (drie keer), de gekrulde enkele aanhalingstekens, het beletselteken en de letters
  é, è, á en È. Cijfers komen er niet in voor.
- **Eigen metingen.** De getallen van 5.9, 7.13, 9.3 en 9.4 zijn nagerekend en kloppen, met de afbakening van
  een zin zoals die in 9.4 staat. De randgevallen van de telregel in VR-12 geven de genoemde uitkomsten.
- **Privacy.** Gezocht op de voornamen die in Notion staan (de eigenaar en de familieleden bij Levi), op namen
  van schrijvers van bronnen, op e-mailadressen, webadressen en sleutels: niets gevonden, ook niet in de zes
  bestanden.
- **De verbeteringen van de eerste controle.** Nagekeken en juist bevonden, ze blijven staan: Noah C verwijst
  twee keer met `die` naar de baby (7.8); in Noah B komen de pop en de baby in de laatste drie spreads niet meer
  voor (4.3); Notion noemt de open invulvelden de aanleiding van het voorval met het proefbeeld, niet de
  vastgestelde oorzaak (6.6); sectie E van de Master en `PL§iteratie5` staan in 0.4; de uitspraak van de
  projecthub over therapeutische claims staat er als historisch (7.6); de preciezere regels in 3.3, 5.7, 6.7,
  7.5 en VR-20, 7.9, 9.4 en 11.2 (nummer 12); en het letterlijke citaat bij vraag 2 in 10.2. Eén verbetering
  was zelf fout: dat de themavervangingstest bij Noah B niet bij naam wordt genoemd. Dat staat hieronder
  hersteld (punt 5).
- **Verbeterd bij de tweede controle.**
  1. De projecthub zegt niet dat alles onder het blok van 16 december historisch is. Hij zegt dat de eerdere
     hervatpunten historisch zijn en dat historische voorstellen niet bindend zijn (1.1). HUB§KL stond er als
     'actuele uitspraak'. HUB§KL en HUB§F3 heten nu oudere blokken van 13 december, en het document gebruikt
     ze alleen samen met een geldende bron die hetzelfde zegt (0.4, 2.1, 2.3, 2.4, VR-05).
  2. Bronnen erbij gezet waar ze ontbraken: bij drie losse woorden over cijfers en drempels en bij de
     voorkeuren van de eigenaar (3.3), bij het uitstel van de leeftijdsnormen (3.9), bij de regels over het
     standaardgezin en de volledige naam (7.9), en bij de twee namen van criterium 3 (11.2, nummer 7).
  3. De antwoorden van de eigenaar bij Mila ontbraken; ze staan er nu, met hun eigen bron (3.3).
  4. Te stellig gezegd: dat er in Notion geen regels `ED-…` bestaan, volgde niet uit het citaat. Er staat nu
     wat is nagegaan: in de acht gelezen pagina's staat er geen (3.13).
  5. De themavervangingstest staat er bij vier teksten uitdrukkelijk bij: bij de drie van Noah en bij Sophie B.
     Alleen bij Mila staat alleen de uitkomst (4.4).
  6. Een spread zonder tekst: het leidende blok van het Visual Framework staat er nu als bron bij. De
     voorwaarden komen alleen uit sectie C van de Master, die een voorlopig voorstel is; ze heten nu VOORLOPIG.
     De zin van de Master over full-art zegt niets over tekst en is daarom geen bron meer voor 'zonder tekst';
     alleen het Visual Framework koppelt full-art aan woordloos, zoals ook specificatie 03 zegt (1.3, 6.3).
  7. Rollen: één keer staat een rol helemaal in hoofdletters, als uitroep (`PAPAAA!` bij Mila). En de regel
     over de volledige naam is nu niet stelliger dan de bron (7.9).
  8. Een verkeerd woord: in 7.10 stond 'dubbele haakjes'. Het zijn gekrulde dubbele aanhalingstekens.
  9. Te zwak gezegd: de afgekeurde teksten van Noah verschillen niet alleen in lengte van de andere. Alleen het
     weinig noemen van de baby sluit aan bij wat de eigenaar zei; de lengte, de dialoog en de vragen zijn in
     Notion niet als reden voor de afkeur genoemd (9.4).
  10. VR-27 noemde twee adviezen van de repository bij tekst die niet past. Het zijn er drie, zoals in 11.2
      (nummer 12).
  11. 11.1 en 11.4 geven nu de stand van 19-12-2026.
- **Niet veranderd.** De zes voorbeeldbestanden zijn niet gewijzigd. Er is geen code gewijzigd, geen taalmodel
  aangeroepen en niets naar Notion geschreven. Alle sleutels, nummers en voorstellen blijven voorstellen; het
  zijn geen besluiten van de eigenaar.
- **Wat deze controle niet zegt.** Of de voorstellen goed zijn, en of een taalmodel met deze regels een goed
  verhaal schrijft en eerlijk beoordeelt. Dat blijft onbewezen (zie 0.8 en 11.4).
