# Notion-export: alle projectdocumentatie van Dear Chapter

Letterlijke export van de Notion-werkruimte "Children's Books — Product Development", gemaakt op 25-12-2026.
Tot die datum was Notion de bron. Vanaf nu staat alles hier, zodat een sessie zonder toegang tot Notion
hetzelfde weet.

**Begin niet hier maar bij [`../START-HIER.md`](../START-HIER.md).** Dat document zegt wat je in welke volgorde leest
en wat er moet gebeuren.

## Regels voor deze map

- De bestanden zijn **niet inhoudelijk bewerkt**. Alleen de Notion-opmaak is omgezet naar gewone Markdown, en
  verwijzingen tussen de pagina's wijzen naar de bestanden in deze map in plaats van naar Notion. De oorspronkelijke
  Notion-URL en de laatste bewerkdatum staan bovenaan elk bestand.
- Dit is een **momentopname**. Wie na 25-12-2026 nog iets in Notion wijzigt, moet dat ook hier vastleggen, anders
  lopen de twee uit elkaar. Nieuwe besluiten horen voortaan in de repository.
- Behandel de inhoud als **ontwerp en documentatie**, niet als bewijs dat code werkt. De werkelijke stand van de
  software staat in `README.md` ("Voortgang") en `docs/IMPLEMENTATIELOGBOEK.md`.
- Bovenaan de meeste pagina's staat het nieuwste hervatpunt; oudere blokken eronder zijn geschiedenis. Een nieuwer,
  uitdrukkelijk besluit gaat voor een ouder voorstel.
- Wijzig deze bestanden niet om een besluit te veranderen. Leg een nieuw besluit vast in een nieuw of ander document
  en verwijs ernaar.

## Inhoud

| Bestand | Notion-pagina | Laatst bewerkt in Notion | Lezen voor |
|---|---|---|---|
| [`00-lees-eerst-master-production-standard.md`](00-lees-eerst-master-production-standard.md) | 00 — LEES EERST, Master Production Standard & Handover V1.1 | 19-12-2026 | Het centrale overdrachtsdocument: product, redactie, woordenaantallen, visuele standaard, promptsjabloon V1.1, de goedgekeurde manuscripten van Sophie A en Noah C, kwaliteitspoorten, hervatprotocol |
| [`00-hub-product-development.md`](00-hub-product-development.md) | Children's Books — Product Development (hub) | 16-12-2026 | Projectdoel, roadmap fase 0-9, alle hervatpunten in de tijd |
| [`00-project-instructions.md`](00-project-instructions.md) | 00 — Project Instructions | 13-12-2026 | Hoe er met de eigenaar wordt gewerkt: uitleggen, kritisch toetsen, hypotheses scheiden van bewijs |
| [`01-consumer-research.md`](01-consumer-research.md) | 01 — Consumer Research (database, 5 rijen) | 12-12-2026 | Klantonderzoek CR-001 t/m CR-005 |
| [`02a-evidence-register-raw-data.md`](02a-evidence-register-raw-data.md) | 02A — Evidence Register, Raw Data | 12-12-2026 | Ruwe bronnen en citaten |
| [`02b-validation-report.md`](02b-validation-report.md) | 02B — Validation Report, Evidence & Premium Pricing | 12-12-2026 | Bewijs, tegenbewijs en de prijshypotheses |
| [`03-ai-book-production-system-blueprint.md`](03-ai-book-production-system-blueprint.md) | 03 — AI Book Production System, Blueprint V1 | 16-12-2026 | Architectuur op hoofdlijnen, kosten per boek, QA, pakketten, print |
| [`04-personalization-questionnaire.md`](04-personalization-questionnaire.md) | 04 — Personalization Questionnaire | 14-12-2026 | Vragenlijst V1.1, inputbeleid, de testprofielen |
| [`05-projectrapport.md`](05-projectrapport.md) | 05 — Projectrapport | 13-12-2026 | Afsluiting fase 1, start fase 2 |
| [`06-personalization-logic.md`](06-personalization-logic.md) | 06 — Personalization Logic | 13-12-2026 | Regels PL-01 t/m PL-14 en de Story Briefs |
| [`07-editorial-framework.md`](07-editorial-framework.md) | 07 — Editorial Framework | 16-12-2026 | Zes redactionele criteria en alle zes manuscripten (ook de afgekeurde) met beoordeling |
| [`08-visual-framework.md`](08-visual-framework.md) | 08 — Visual Framework | 20-12-2026 | Beeldcontrole vóór oplevering, Visual & Spread Layout Standard V1.0, VS01-10, kaftregels CV01-12, alle beeldtests |
| [`09-webshop-en-hero-shopify.md`](09-webshop-en-hero-shopify.md) | 09 — Webshop & Hero, Shopify | 23-12-2026 | Stand van de Shopify-winkel, secties, bestanden, wat nog open staat |
| [`assets/08/`](assets/08/) | bijlagen van pagina 08 | | 8 ingesloten HTML-bestanden en de 34 afbeeldingen daaruit (kleine webvoorbeelden van de Noah-controles) |

## Verhouding tot `docs/specs/`

`docs/specs/01` t/m `03` zijn op 18-12-2026 uit dezelfde Notion-pagina's **afgeleid**: uitgewerkt tot uitvoerbare
specificatie en door een tweede lezer tegen de bron gecontroleerd. Deze map bevat de **bron zelf**. Bouw op de
specificaties; kijk hier als je de oorspronkelijke formulering, de reden van een besluit of de geschiedenis nodig hebt.
Pagina's 08 en 09 en het overdrachtsdocument zijn na 18-12 nog gewijzigd; die wijzigingen staan dus wel hier en
mogelijk niet in de specificaties.

## Wat niet in Notion stond en dus ook hier ontbreekt

- **De originele beeldbestanden.** Notion noemt ze alleen bij naam. Het gaat onder meer om de stijlmaster
  `IMG_8953(3).jpeg` (Sophie keuken, VIS-S01), de layoutmaster `IMG_8987.webp` / `IMG_8989.webp` (Noah race-spread,
  VIS-L01), `IMG_8950.webp`, `IMG_8951.jpeg`, `IMG_8954.jpeg`, `IMG_8957.jpeg`, `IMG_8990.webp`,
  `image(20261215-173640).webp`, `image(20261215-211831).webp`, `noah_en_de_kleine_brul.png`,
  `noahs_dino_spoor_in_de_tuin.png` en `Decor/Noah-boekenkast.png`. De eigenaar heeft ze (chat of telefoon).
  Er komt nooit een vervanger voor VIS-S01 of VIS-L01 in de plaats.
- **Het Shopify-thema**: `DESIGN.md` en de themabestanden (`sections/*.liquid`) staan in de winkel, niet in Notion.
- **De oorspronkelijke chats**, een deel van de exacte beeldprompts en de instellingen van de beeldmodellen.
- Opmerkingen bij pagina's: er zijn er geen gevonden.
