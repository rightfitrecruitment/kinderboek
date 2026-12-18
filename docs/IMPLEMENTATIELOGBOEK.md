# Implementatielogboek — autonome productie-engine

Dit logboek is bedoeld voor wie het werk overneemt (mens of volgende sessie). Het zegt in gewone taal:
wat de opdracht is, wat al klaar is, wat nu loopt en hoe je verdergaat.
Werk het bij na elke afgeronde ronde. Schrijf alleen op wat echt gebeurd en gemeten is.

## De opdracht in het kort

Vanuit één bevestigde vragenlijst automatisch een compleet gepersonaliseerd kinderboek maken
(tekst, beeld, kaft, opmaak) en dat ter beoordeling voorleggen. Alleen de eindcontrole door een mens blijft.
De volledige opdrachttekst ("Dear Chapter — Autonomous Production Engine Implementation") staat in de sessie;
de zeventien stappen en de eisen per onderdeel staan samengevat in `docs/ONTWERP-PRODUCTIE-ENGINE.md`
(komt in ronde 2).

Vaste grenzen:

- Geen betaalde aanroepen, bestellingen, deployments of drukorders. Betaalde aanroepen staan standaard uit.
- Alleen verzonnen klantgegevens. Geen API-sleutels in de code.
- Een mock is altijd herkenbaar als mock en telt nooit als bewijs voor echte beeld- of tekstkwaliteit.
- De originele masterbeelden (VIS-S01, VIS-L01) ontbreken nog. Er komt nooit een vervanger voor in de plaats.
- Maten van de drukker bevestigt alleen een mens.

## Vertrekpunt

- Commit `4107524` (18-12-2026): kern, Production Lab met 14 schermen, opmaak en PDF-export.
  335 tests groen; 80 geparkeerde stresstests verwacht-falend (`tests/adversarial`).
- Audit van 18-12-2026: 23 van de 165 eisen werkten aantoonbaar. De matrix en de bevindingen staan in
  `docs/audit-2026-12-18/` (kopie van de auditbestanden; paden naar `/tmp/...` daarin bestaan niet meer).

## Werkwijze

- Werken in rondes. Elke ronde: bouwen, tests draaien, zelf nakijken, committen en pushen, dit logboek bijwerken.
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

## Dagboek

### 18-12-2026 — start

- Auditbestanden naar `docs/audit-2026-12-18/` gekopieerd, dit logboek aangemaakt.
- Ronde 1 gestart.
