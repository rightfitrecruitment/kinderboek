# Implementatielogboek — autonome productie-engine

Dit logboek is bedoeld voor wie het werk overneemt (mens of volgende sessie). Het zegt in gewone taal:
wat de opdracht is, wat al klaar is, wat nu loopt en hoe je verdergaat.
Werk het bij na elke afgeronde ronde. Schrijf alleen op wat echt gebeurd en gemeten is.

## De opdracht in het kort

Vanuit één bevestigde vragenlijst automatisch een compleet gepersonaliseerd kinderboek maken
(tekst, beeld, kaft, opmaak) en dat ter beoordeling voorleggen. Alleen de eindcontrole door een mens blijft.
De volledige opdrachttekst staat letterlijk in `docs/OPDRACHT-AUTONOME-PRODUCTIE-ENGINE.md`, met onderaan de
aanvullende randvoorwaarden die de eigenaar tijdens de uitvoering gaf. Het ontwerp komt in
`docs/ONTWERP-PRODUCTIE-ENGINE.md` (ronde 2).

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
- De workflowscripts van de rondes staan buiten de repository (sessiemap); wat ze opleveren staat hier.
- Branch: `claude/relaxed-bohr-f9c2vn`. Geen geschiedenis herschrijven.
- Tests: `.venv/bin/python -m pytest` (alles) en `.venv/bin/python -m pytest tests/adversarial` (stresstests).
- Specificaties uit Notion staan vastgelegd in `docs/specs/` (Notion zelf blijft de bron; alleen lezen).

## Rondes

| Ronde | Inhoud | Status |
|---|---|---|
| 1 | Kern beveiligen (§4) + specificaties vastleggen (`docs/specs/`) + officiële documentatie van de modellen nalopen | loopt |
| 2 | Ontwerp van de productie-engine + analyse van de 80 geparkeerde stresstests | nog niet |
| 3 | Orchestrator, datalaag en adapters voor taal-, beeld- en beoordelingsmodellen (mock + echt) | nog niet |
| 4 | Intake (vragenlijst V1.1), personalisatie (PL-01 t/m PL-14), Story Brief, Story Bible en verhaalengine | nog niet |
| 5 | Storyboard, referenties, promptcompiler, beeld- en kaftgeneratie, visuele controle, opmaak volgens de Master | nog niet |
| 6 | Beoordelen in het Lab, feedback en automatische revisie, verbeterkandidaten, koppelpunt, demo | nog niet |
| 7 | Eindtests met zes profielen, documentatie, bijgewerkte matrix, eindrapport | nog niet |

## Voorlopige keuzes (omkeerbaar, uit de opdracht)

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

## Modelwissels tijdens het bouwen

| Moment | Wat | Aanleiding | Model |
|---|---|---|---|
| 18-12-2026 | start van de implementatie | keuze van de eigenaar | claude-fable-5-2 (ingesteld en gebruikt; geen terugval) |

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
