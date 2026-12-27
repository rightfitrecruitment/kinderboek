**Stand na de bouw, ronde 5a ({DATUM_KORT}).** Ronde 5a is gebouwd, samengevoegd en op samenhang gecontroleerd
({COMMIT_INTEGRATIE}). Waar de code afwijkt of meer heeft dan §4.5 tot en met §4.7, §4.12 en dit hoofdstuk, gaat de code
voor. Bewust anders of erbij:

- **Standaarden (V2-STD).** `standards.choice_label` en `standards.image_words` geven het Nederlandse label en de Engelse
  woorden van een keuze. `StandardSet.get` geeft een eigen kopie. `person.relation` en `pet.species` staan ook als
  `card_only`-veld in het contract. In de vorm `care` vervalt de keuze `happened`. `load_profile` en `all_profiles` hebben
  `contract_version`; `Profile` heeft `contract_version`, `provenance` en `not_carried_over`.
- **Beeld (V2-BEELD).** `choose_views` kiest eerst zo weinig mogelijk platen zonder kamer, ook vóór de wensen; daarna
  kijkhoek, stand, afstand, zo weinig mogelijk kamers en zo weinig mogelijk dezelfde kijkhoek achter elkaar. Kan een boek
  niet binnen de grenzen, dan zijn er alleen problemen en geen halve lijst. Dag en avond van één kijkhoek tellen als
  dezelfde kijkhoek. `plates.py` weigert kleuren die niet betrouwbaar om te zetten zijn (CMYK, doorzichtig, kapot profiel).
  Een productie van vóór deze ronde laadt ongewijzigd: `openai` mag ontbreken in `temporary_retries` zolang geen rol die
  dienst gebruikt. Vragen aan een dienst: hooguit 500.000 tekens per tekst en 200 per label. Extra namen:
  `rooms.box_problem`, `NO_ROOM`, `QUIET_ZONE`; `plates.SOFT_EDGE`, `MODEL_CHANGE`; `painter.QUIET_ZONE_V2`;
  `types.GOOGLE_ASPECT_RATIOS`, `MAX_REQUEST_CHARS`, `MAX_LABEL_CHARS`.
{NOOT_KERN}
{NOOT_OPM}
- **Wijzigingen van de lead bij het samenvoegen** (al verwerkt in §4.6, §4.12 en §17.3 tot en met §17.6): het vlak `cot`
  met `RoomZone.fits`, het verplichte uiterlijk en `parent_expected_reaction` in het contract, de derde master `VIS-S03`,
  `hides_hair` en vijf extra vachtkleuren in het contract, en `core.filestore.mock_mark`: een bestand dat zelf zegt dat het
  een proefbeeld is, wordt nooit een kamerplaat of merkmaster.
