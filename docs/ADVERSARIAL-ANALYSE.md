# Analyse van de geparkeerde stresstests (ronde 2)

Datum: 19 december 2026. Gemaakt in een aparte werkmap (worktree `wt/stresstests`, vanaf commit
70b3d05). Daarna bijgewerkt met de bevindingen van een onafhankelijke controle (STR-V1 tot en met STR-V5,
zie "Na de onafhankelijke controle").

## Waar gaat dit over

In `tests/adversarial` staan automatisch geschreven stresstests: ze proberen de kern (de backend) met
rare invoer en lastige volgordes kapot te krijgen. Ze horen niet bij de gewone testronde. Een test die
een bekend gebrek aanwijst, is "geparkeerd" met de markering `xfail` ("verwacht mislukt").

Na ronde 1 klopte de suite niet meer: sommige gebreken waren opgelost (de test slaagde onverwacht), en
sommige tests verwachtten gedrag dat ronde 1 bewust strenger heeft gemaakt. Deze analyse loopt elke
mislukking en elke `xfail` na en geeft er een oordeel over.

Wat dit document wel en niet bewijst (de drie labels):

- **Aantoonbaar werkend:** alles hieronder gaat over de kern, en elk oordeel is gemeten met een test die
  is gedraaid. De tellingen zijn echte uitkomsten van pytest.
- **Gesimuleerd:** niet van toepassing. Er zit geen nep-dienst of gesimuleerd antwoord in deze tests.
- **Onbewezen productkwaliteit:** dit document zegt niets over hoe een boek eruitziet of hoe goed een
  verhaal is.

## Tellingen

Gemeten met `python -m pytest tests/adversarial`.

| Moment | Geslaagd | Verwacht mislukt (xfail) | Mislukt | Totaal |
|---|---|---|---|---|
| Begin ronde 1 (14 december 2026, volgens de README) | 268 | 80 | 0 | 348 |
| Vóór deze analyse (commit 70b3d05, gemeten) | 252 | 69 | 27 | 348 |
| Na de eerste versie van deze analyse (gemeten) | 281 | 82 | 0 | 363 |
| Na de onafhankelijke controle (gemeten, de stand nu) | 284 | 80 | 0 | 364 |

De 27 mislukkingen vóór deze analyse waren 11 keer "XPASS(strict)" (een geparkeerde test slaagt
onverwacht: het gebrek is opgelost) en 16 gewone mislukkingen.

Per bestand:

| Bestand | Vóór: geslaagd / xfail / mislukt | Nu: geslaagd / xfail / mislukt |
|---|---|---|
| `test_adv_feedback_snapshots.py` | 79 / 25 / 2 | 81 / 27 / 0 |
| `test_adv_prompts_images.py` | 19 / 13 / 5 | 29 / 12 / 0 |
| `test_adv_storage.py` | 114 / 20 / 4 | 118 / 21 / 0 |
| `test_adv_versioning.py` | 40 / 11 / 16 | 56 / 20 / 0 |

Er zijn 16 tests bij gekomen: 15 bij oordeel c (ze doen dezelfde bewering langs een route die de regels
wel toestaan) en 1 bij de onafhankelijke controle (een wandeling langs statuswijzigingen waarin onderweg
nieuwe versies ontstaan, STR-V3). Er is geen test weggehaald of afgezwakt.

De 80 `xfail`-gevallen van nu zijn er twee soorten:

- **65 met de reden "BUG: ..."**: een echt gebrek dat nog bestaat. Met `--runxfail` nagelopen: elk van
  deze tests faalt nog precies om de reden die erbij staat (en niet om een andere reden, zoals een regel
  uit ronde 1 die de opzet van de test tegenhoudt). Het waren er 67; de 2 gevallen van
  `test_set_archived_with_a_truthy_non_bool_never_leaks_a_raw_sqlite_error` zijn na de controle opgelost.
- **15 met de reden "VERWACHTING ACHTERHAALD (514ce39): ..."**: de test verwacht iets wat een bewuste
  regel uit ronde 1 verbiedt. Elke markering zegt welke regel, en welke test de bewering nu wel doet.

Na de herstelronde opnieuw gedraaid met `--runxfail`: 80 mislukt, 284 geslaagd. Elk van de 80 faalt met
dezelfde melding, in hetzelfde bestand, als in de eerste versie van deze analyse; de wijzigingen van de
herstelronde hebben dus geen reden van falen veranderd.

De gewone testronde (`python -m pytest`), gemeten na de controle: **811 geslaagd, 0 mislukt** (de 777
bestaande tests plus 34 in `tests/test_integrity_extra.py`: 6 uit de eerste versie van deze analyse en 28
uit de herstelronde na de controle).

## Hoe er is geoordeeld

- **a. Opgelost in ronde 1.** Nagekeken dat de test echt het opgeloste gedrag test; de markering is weg.
- **b. Echt gebrek, nog aanwezig.** Gaat het om de integriteit van de bestaande backend (statusovergangen,
  bescherming van de geschiedenis, beschadigde bestanden, back-ups, projectgrens, de exportpoort en
  dergelijke) en is de reparatie klein en afgebakend, dan is het nu opgelost, met een regressietest in
  `tests/test_integrity_extra.py`. Anders staat het onder "Nog open".
- **c. De verwachting klopt niet meer**: ze botst met een vastgelegde regel. De test blijft
  ongewijzigd staan met een duidelijke reden. Drie varianten:
  - *c (bewering)*: wat de test beweert, is volgens de regel fout;
  - *c (bewering, deel)*: een deel van wat de test beweert, is volgens de regel fout; de rest klopt nog.
    Daarnaast staat dan een nieuwe test die het deel beweert dat klopt;
  - *c (alleen de route)*: de bewering klopt nog, maar de test komt er via een stap die nu niet meer mag.
    Daarnaast staat dan een nieuwe test die hetzelfde beweert via een toegestane stap.

## Per test

### test_adv_feedback_snapshots.py

| Test (aantal gevallen) | Wat de test beweert | Oordeel | Actie |
|---|---|---|---|
| `test_scores_in_the_wrong_shape_are_a_clean_input_error` (1) | Scores die geen lijst van naam/waarde zijn, geven een nette invoerfout. Nu: rauwe `AttributeError`. | b | Nog open (geen integriteit: er wordt niets fout opgeslagen). |
| `test_an_issue_cannot_be_resolved_in_the_very_image_that_shows_it` (1) | Een fout kan niet "opgelost in" het beeld zelf worden gezet waarin hij is gezien. | b | Nog open. |
| `test_open_issue_numbers_agree_after_archiving_an_image` (1) | Na archiveren van een beeld geven alle tellingen van open fouten hetzelfde getal (nu 2 tegen 1). | b | Nog open. |
| `test_a_negative_limit_never_returns_more_than_limit_zero` (1) | `events(limit=-1)` geeft niet het hele logboek terug. | b | Nog open. |
| `test_a_snapshot_document_never_points_at_something_it_does_not_contain` (1) | Een snapshot is zelfstandig: het verwijst niet naar gearchiveerde dingen die er niet in staan. | b | Nog open (vraagt een nieuwe versie van het snapshotformaat; niet klein). |
| `test_a_snapshot_tells_for_which_scene_version_an_image_was_made` (1) | Een snapshot zegt bij een beeld ook welke scèneversie dat was. | b | Nog open (zelfde reden). |
| `test_a_summary_is_never_empty_when_the_documents_differ` (10) | De samenvatting van verschillen is nooit leeg als de documenten verschillen. | b | Nog open. |
| `test_two_different_versions_never_render_to_the_same_text` (3) | Twee verschillende versies geven nooit dezelfde tekst (nu: leeg veld en de waarde "-" vallen samen). | b | Nog open. |
| `test_unstorable_text_in_feedback_is_a_clean_input_error` (6) | Tekst met een NUL-teken vooraan of een los surrogaat geeft een nette invoerfout. Nu: rauwe sqlite-/Unicode-fout; er wordt niets opgeslagen. | b | Nog open. |
| `test_same_state_gives_the_same_hash_whoever_asks_and_however_it_was_written` (1) | Dezelfde toestand geeft dezelfde hash. De opzet slaat leeftijd `"6.5"` op. | c (alleen de route) | Geparkeerd. Nieuw: `..._with_a_valid_age` (leeftijd als `Decimal("6")` en `6.0`). Een kommagetal kan nergens meer in de Story Bible staan; dat deel vervalt. |
| `test_every_real_change_flips_changed_since_latest_and_leaves_the_snapshot_alone[project-status]` (1) | Een statuswijziging van het project telt als wijziging. De opzet gaat van concept naar "ter beoordeling". | c (alleen de route) | Dit geval geparkeerd. Nieuw geval `project-status-start` (concept naar "in productie"). |

### test_adv_prompts_images.py

| Test (aantal gevallen) | Wat de test beweert | Oordeel | Actie |
|---|---|---|---|
| `test_copy_of_latest_version_is_refused_when_based_on_an_older_version` (1) | Een kopie van de nieuwste promptversie wordt geweigerd, ook als je op een oudere voortbouwt. | a (514ce39) | Markering weg. |
| `test_copy_of_latest_version_is_refused_when_based_on_another_prompt` (1) | Idem, met een afstamming uit een andere prompt. | a (514ce39) | Markering weg. |
| `test_text_starting_with_nul_character_never_leaks_a_raw_sqlite_error` (4) | Een naam of tekst die met een NUL-teken begint, geeft een nette invoerfout. Nu: rauwe `IntegrityError`; de database weigert het wel. | b | Nog open. |
| `test_set_archived_with_a_truthy_non_bool_never_leaks_a_raw_sqlite_error` (2) | `set_archived(…, 2)` geeft geen rauwe database-fout (een nette weigering mag). In de eerste versie van deze analyse stond dit als onschuldige rauwe fout; de onafhankelijke controle liet zien dat het erger was (STR-V1): met `"0"` of `0.5` schreven vier services een onware logregel "gearchiveerd" terwijl de rij actief bleef, en raakte een gekozen beeld zijn plek in het boek kwijt. | b, nu opgelost | Opgelost met `_shared.archive_choice` in alle vijf `set_archived`-methoden; markering weg; regressietest. Zie "Na de onafhankelijke controle". |
| `test_unarchiving_does_not_create_two_active_copies_of_the_same_file` (1) | Terughalen uit het archief maakt geen tweede actief beeld met hetzelfde bestand in een scène. | b | Nog open: de regel tegen dubbelen geldt alleen bij importeren, en de database bewaakt hem niet. |
| `test_moving_an_image_does_not_create_two_active_copies_of_the_same_file` (1) | Verhuizen naar een scène waar hetzelfde bestand al actief staat, maakt geen dubbel. | b | Nog open (zelfde reden). |
| `test_moving_an_image_logs_the_old_and_new_scene_version` (1) | Bij verhuizen komt ook de oude en nieuwe scèneversie in het logboek. | b, nu opgelost | Opgelost in `core/images.py` (`update_provenance`); markering weg; regressietest. Reden: de scèneversie is herkomst, en zonder logregel was nergens meer te zien voor welke scèneversie het beeld gemaakt was (bescherming van de geschiedenis). |
| `test_archiving_a_selected_image_logs_the_status_change` (1) | Archiveren van een gekozen beeld (dat daardoor kandidaat wordt) staat met die statuswijziging in het logboek. | b, nu opgelost | Opgelost in `core/images.py` (`set_archived`); markering weg; regressietest. Reden: een statusovergang zonder spoor; het logboek is de enige geschiedenis van statussen. |
| `test_new_reference_link_to_an_archived_entity_is_refused` (3) | Een referentiebeeld kan niet nieuw aan een gearchiveerd onderdeel worden gekoppeld. | b | Nog open. |
| `test_at_most_one_approved_version_after_any_sequence_of_status_changes` (1) | Na elke willekeurige reeks statuswijzigingen: hooguit één goedgekeurde versie, kloppend logboek. De reeks neemt aan dat elke overgang mag. | c (alleen de route) | Geparkeerd. Nieuw: `..._of_allowed_and_refused_status_changes`: dezelfde 160 stappen; een geweigerde overgang moet een nette invoerfout geven zonder spoor. Getoetst dat elke soort stap echt voorkomt. Gemeten (STR-V3): 115 stappen geweigerd, 37 leeg, maar 8 echte wijzigingen, waarvan 2 keer een goedgekeurde versie werd vervangen; met vaste eindstatussen zijn de acht versies snel "op". Daarom ook nieuw: `test_at_most_one_approved_version_while_new_versions_keep_arriving` (300 stappen, onderweg 93 nieuwe versies): 50 echte wijzigingen, 23 keer vervangen; de test eist er minstens 40 en 15. |
| `test_reapproving_a_superseded_version_swaps_the_roles` (1) | Een vervangen versie opnieuw goedkeuren ruilt de rollen om. | c (bewering) | Geparkeerd: "vervangen" is een eindstatus. Nieuw: `test_a_superseded_version_comes_back_as_a_new_version_that_swaps_the_roles` (de route die de regel aanwijst: een nieuwe versie maken). |
| `test_status_rules_for_archived_images` (1) | Een gearchiveerd beeld kan worden afgekeurd maar nooit gekozen. De opzet zet het afgekeurde beeld zonder nieuwe beoordeling terug naar kandidaat. | c (alleen de route) | Geparkeerd. Nieuw: `..._with_a_new_review` (eerst een goedkeurende beoordeling; ook daarna kan het gearchiveerde beeld niet gekozen worden). |

### test_adv_storage.py

| Test (aantal gevallen) | Wat de test beweert | Oordeel | Actie |
|---|---|---|---|
| `test_preview_of_a_16_bit_grayscale_png_is_made` (1) | Ook van een 16-bits grijs PNG komt een preview. | b | Nog open (alleen de preview; het origineel blijft goed). |
| `test_preview_of_a_png_with_color_key_transparency_gets_a_white_background` (2) | Transparantie via een kleursleutel wordt in de preview wit. | b | Nog open. |
| `test_preview_never_carries_a_color_profile_of_another_color_space` (2) | Een RGB-preview krijgt geen grijs- of CMYK-kleurprofiel mee. | b | Nog open. |
| `test_rotated_photo_with_a_sloppy_exif_field_never_leaks_a_raw_exception` (2) | Een gedraaide foto met een slordig EXIF-veld geeft geen rauwe fout. Nu: rauwe `struct.error`/`TypeError` uit Pillow al bij het importeren (`filestore.inspect_image`, het rechtzetten van de draaiing), vóór er iets is opgeslagen. Dit is dus geen preview-fout. | b | Nog open. |
| `test_input_that_is_not_bytes_gives_a_validation_error` (5) | Invoer die geen bytes is, geeft een nette invoerfout (nu `TypeError`). | b | Nog open. |
| `test_damaged_file_of_the_same_size_is_repaired_by_storing_the_same_bytes_again` (1) | Een beschadigd bestand van dezelfde grootte wordt hersteld als je het goede opnieuw aanbiedt. | a (514ce39) | Markering weg. |
| `test_preview_with_size_zero_falls_back_to_the_original` (1) | Preview met maat 0 geeft het origineel (nu deling door nul). | b | Nog open. |
| `test_first_start_waits_for_another_starter_instead_of_failing` (1) | De eerste start wacht op een andere starter in plaats van meteen "database is locked". | b | Nog open. |
| `test_unusable_data_directory_gives_a_kinderboek_error` (3) | Een onbruikbare datamap geeft een uitleg in plaats van een rauwe fout. | b | Nog open. |
| `test_relative_data_directory_keeps_pointing_at_the_same_place` (1) | Een relatieve datamap blijft na een wissel van werkmap naar dezelfde plek wijzen. | b | Nog open. |
| `test_migration_with_two_statements_on_one_line_is_applied` (1) | Twee SQL-opdrachten op één regel in een migratie werken. | b | Nog open. Let op voor S0 (zie onder). |
| `test_split_sql_accepts_a_closing_block_comment` (1) | Een migratie mag eindigen met een `/* blokcommentaar */`. | b | Nog open. Let op voor S0 (zie onder). |
| `test_two_backups_within_the_same_second_both_succeed` (1) | Twee back-ups binnen dezelfde seconde lukken allebei. | a (3794989) | Markering weg. |
| `test_truncated_file_is_repaired_by_importing_the_same_bytes_again` (1) | Een afgekapt bestand wordt hersteld door hetzelfde beeld opnieuw te importeren, en die import wordt als dubbel geweigerd. | c (bewering, deel) | Geparkeerd: sinds 514ce39 is een dubbel die herstelt bewust geen fout meer; het bestaande beeld komt terug en het herstel staat in het logboek. Nieuw: `test_truncated_file_is_repaired_and_the_existing_image_comes_back`. |
| `test_timestamps_written_by_the_services_use_that_same_format` (1) | Alle tijdstempels hebben één vast formaat, en die van het logboek staan op volgorde. | geen fout in de code: de test was verouderd | Aangepast: de test sneed de laatste twee stempels af (`stamps[:-2]`), alsof er precies twee migraties zijn. Nu worden de stempels van het logboek apart gelezen. De eis aan formaat en volgorde is gelijk gebleven; het aantal migraties maakt niet meer uit (ook niet als S0 er een bij zet). De oude test vergeleek daarbij toevallig ook het tijdstip van het beeld met de laatste logregel; dat staat er nu robuust in (het beeld is gemaakt tussen de eerste en de laatste logregel). |

### test_adv_versioning.py

| Test (aantal gevallen) | Wat de test beweert | Oordeel | Actie |
|---|---|---|---|
| `test_windows_line_endings_in_entity_text_are_no_change` (1) | Dezelfde tekst met Windows-regeleinden is geen nieuwe versie. | b | Nog open (de plek is `taxonomy.normalize_entity_data`; dat bestand is in deze ronde van S0). |
| `test_non_finite_numbers_are_rejected_as_input_errors` (7) | `nan`, `inf` en te grote getallen geven een nette invoerfout. | a (514ce39) | Markering weg. Bij de vier tekstwaarden komt de invoerfout nu uit de regel "geen tekst als getal". |
| `test_name_starting_with_nul_character_is_a_clean_input_error` (4) | Een naam of titel met een NUL-teken vooraan geeft een nette invoerfout. | b | Nog open (de database weigert het wel). |
| `test_text_with_lone_surrogate_is_a_clean_input_error` (2) | Tekst met een los surrogaat geeft een nette invoerfout. | b | Nog open. |
| `test_singleton_cannot_be_renamed_through_update_entity` (1) | Een enkelvoudig onderdeel (zoals Stijl) kan niet via `update_entity` worden hernoemd. | b | Nog open. |
| `test_get_singleton_refuses_kinds_that_are_not_singletons` (1) | `get_singleton` weigert een soort die niet enkelvoudig is. | b | Nog open. |
| `test_new_link_to_an_archived_entity_is_refused` (2) | Een gearchiveerd onderdeel kan niet nieuw aan een scène worden gekoppeld. | b | Nog open. |
| `test_number_spellings_of_the_same_value_are_no_change` (7 van de 9 gevallen: de tekstvormen) | `"6"`, `" 6 "`, `"6.0"`, `"06"`, `"6e0"`, `"\t6\n"` en `"６"` zijn hetzelfde als 6. | c (bewering) | Die 7 gevallen geparkeerd: de kern neemt geen tekst aan als getal (`taxonomy.FIELD_TYPES`); een formulier zet getypte tekst eerst om met `number_from_form`. `6.0` en `Decimal("6")` slagen nog steeds. Nieuw: `test_number_spellings_typed_in_a_form_are_no_change_or_a_clean_refusal` (7 gevallen). |
| `test_case_and_real_text_changes_do_count_as_changes` (1) | Een echte wijziging telt altijd als wijziging. Het laatste deel gebruikt leeftijd 6.5 en `"6"`. | c (alleen de route) | Geparkeerd. Nieuw: `..._with_valid_numbers` (6 en daarna 7.0). |
| `test_a_save_that_blows_up_leaves_nothing_half_written` (1) | Een mislukte opslag laat niets half achter; de volgende geldige poging is versie 1. Die poging gebruikt leeftijd -0.0. | c (alleen de route) | Geparkeerd: een leeftijd ligt tussen 1 en 12. Nieuw: `..._and_the_next_valid_save_is_version_1` (leeftijd 6.0). |

## Wat er in de code is veranderd

Alleen bestanden in `src/kinderboek/core`. In de eerste versie van deze analyse drie kleine wijzigingen in
`images.py` (punt 1 tot en met 3); na de onafhankelijke controle nog drie (punt 4 tot en met 6, uitleg onder
"Na de onafhankelijke controle"). Geen migratie, geen trigger, en `core/taxonomy.py` is niet aangeraakt.

1. **N3** (`_record_repairs`): een project dat het bestand nooit gebruikte, krijgt geen regel
   "file.repaired" meer, ook niet als het opgeslagen bestand beschadigd was. Voor een ontbrekend bestand
   gold dat al. Alleen de projecten die het bestand wel gebruikten, krijgen de herstelregel. Zo doet de
   code nu precies wat de uitleg bij `_import_image` al beloofde. Gevolg dat is afgewogen: een beschadigd
   bestand dat door geen enkel beeld wordt gebruikt (dat blijft alleen over na een import die ná het
   opslaan van het bestand misliep), wordt nu hersteld zonder logregel. Er is dan geen project waarvoor
   het herstel iets betekent; bij een ontbrekend bestand zonder gebruikers was dat al zo. Sinds de
   controle staat deze afweging ook in de uitleg in de code, en een test zet haar vast (STR-V2).
2. **Archiveren** (`set_archived`): wordt een gekozen beeld door archiveren weer kandidaat, dan staat dat
   nu in de logregel `image.archived`: `{"status": {"old": "selected", "new": "candidate"}}`. Verandert de
   status niet, dan blijft de logregel zoals hij was. Het logboekscherm van het Lab (`ui.describe_event`)
   toont deze extra gegevens niet: de regel ziet er daar hetzelfde uit als voorheen.
3. **Verhuizen** (`update_provenance`): verhuist een beeld naar een andere scène, dan staat ook de oude en
   nieuwe scèneversie in de logregel `image.updated` (`"scene_version_id": {"old": …, "new": …}`).
4. **Archiveren alleen met ja of nee** (STR-V1; `_shared.py`, en `set_archived` in `images.py`,
   `prompts.py`, `bible.py`, `scenes.py` en `projects.py`): alleen `True` of `False`, anders een
   Nederlandse invoerfout en verandert er niets.
5. **Eerst de tekst van een import toetsen, dan pas het bestand opslaan** (bij STR-V2; `images.py`,
   `_check_import_text`): een import die om zijn tekst of instellingen wordt geweigerd, raakt een
   beschadigd bestand niet meer aan. De uitleg in `images.py` en bij `_shared.record_file_repair` zegt nu
   precies wanneer een herstel in het logboek komt.
6. **Maten bevestigen alleen met ja of nee** (zelfde soort fout als STR-V1; `books.py`,
   `save_print_spec`): `confirmed` moet `True` of `False` zijn. De tekst `"0"` of `"nee"` legde de maten
   tot nu toe vast als bevestigd, en bevestigde maten zetten de definitieve export open.

## Nieuwe regressietests (`tests/test_integrity_extra.py`)

Elke test is nagelopen: zonder de bijbehorende reparatie of regel faalt hij.

| Test | Bewaakt | Bewijs dat hij faalt zonder de reparatie |
|---|---|---|
| `test_an_archived_rejected_image_still_keeps_its_file_out_of_the_book_in_the_database` | **N2**, deel 1: trigger `images_rejected_file_not_selected` (migratie 0004) telt ook een afgekeurd beeld dat gearchiveerd is. | Met een kopie van de trigger die gearchiveerde beelden overslaat (`AND a.is_archived = 0`): deze test faalt, de hele gewone suite (777) slaagt. |
| `test_an_approval_given_before_the_rejection_does_not_bring_the_file_back_in_the_database` | **N2**, deel 2: alleen een goedkeuring van ná de afkeuring telt. | Met een kopie van de trigger zonder de tijdsvoorwaarde: deze test faalt, de gewone suite (777) slaagt. |
| `test_a_corrupt_file_repaired_through_a_project_that_never_used_it_is_logged_only_where_it_was_used` | **N3** | Vóór de reparatie gedraaid: faalt (project B kreeg een regel "file.repaired"). |
| `test_restore_stops_when_something_appears_in_the_target_just_before_copying` | **M2**: de tweede leeg-controle bij het terugzetten van een back-up (`core/backend.py`, `_restore_backup`). Ook: een tweede terugzetactie die in die tijd dezelfde map vult, blijft heel. | Met een kopie van `backend.py` zonder die controle: deze test faalt (het terugzetten ging gewoon door naast het vreemde bestand), de gewone suite (777) slaagt. |
| `test_archiving_a_selected_image_logs_that_it_is_no_longer_selected` | De logregel bij archiveren (zie hierboven). | Vóór de reparatie gedraaid: faalt. |
| `test_moving_an_image_to_another_scene_logs_the_old_and_new_scene_version` | De logregel bij verhuizen (zie hierboven). | Vóór de reparatie gedraaid: faalt. |
| `test_set_archived_takes_only_true_or_false_and_otherwise_changes_nothing` (8 gevallen) | **STR-V1**: alle vijf services, archiveren en terugzetten, met `"0"`, `0.5`, `2`, `1`, `0`, `None`, `""` en `"nee"`: een invoerfout, en de hele database blijft gelijk (alle rijen, ook het logboek). Een gekozen beeld blijft gekozen. Met `True` en `False` gaat het gewoon. | Met een kopie van `_shared.py` waarin `archive_choice` niets controleert: alle 8 gevallen falen; de rest van de gewone suite (803 tests) slaagt. |
| `test_confirming_the_printer_dimensions_takes_only_true_or_false` (5 gevallen) | **Zelfde soort fout als STR-V1**, bij de maten van de drukker: `"0"`, `"nee"`, `0.5`, `1` en `None` geven een invoerfout; er komt geen versie en geen logregel. Met `True` en `False` gaat het gewoon. | Tegen de code van 70b3d05 gedraaid: alle 5 falen ("DID NOT RAISE"). Met een kopie van `books.py` zonder de controle: alle 5 falen; de rest van de gewone suite (806 tests) slaagt. |
| `test_an_import_refused_for_its_text_or_settings_leaves_a_damaged_file_alone` (14 gevallen) | **Bij STR-V2**: zeven soorten slechte invoer, elk via een ander project en via een dubbel in hetzelfde project: een invoerfout, het beschadigde bestand blijft onaangeraakt, geen rij en geen logregel. Daarna herstelt dezelfde import met goede invoer het bestand wél, met een logregel. | Met een kopie van `images.py` waarin `_check_import_text` niets doet: alle 14 gevallen falen; de rest van de gewone suite (797 tests) slaagt. |
| `test_a_damaged_file_that_no_image_used_is_repaired_without_a_repair_row` | **Bij STR-V2**: zet de afweging van N3 vast. Een beschadigd bestand dat geen enkel beeld gebruikt, wordt door een gewone import hersteld zonder regel "file.repaired". | Tegen de code van 70b3d05 (vóór N3) gedraaid: faalt (project A kreeg een regel over een bestand dat het nooit had gebruikt). |

De gewijzigde trigger, de gewijzigde `backend.py` en de kopieën van `_shared.py`, `images.py` en `books.py`
zonder controle bestonden alleen in een kladmap, om dit te bewijzen. In de code is de trigger niet veranderd.

## Na de onafhankelijke controle

Een onafhankelijke controle keek de eerste versie van deze analyse na en vond vijf punten (STR-V1 tot en
met STR-V5). Elk punt is eerst zelf nagespeeld met kleine probeerscripts in een kladmap (fictieve
gegevens), in deze werkmap en tegen de code van 70b3d05.

| Punt | Wat de controle vond | Zelf nagespeeld | Wat er nu is gedaan |
|---|---|---|---|
| STR-V1 (groot) | `set_archived` vergeleek met `bool(archived)` maar schreef `int(archived)`. Met `"0"` of `0.5` schreven beelden, prompts, Story Bible-onderdelen en projecten een logregel "gearchiveerd" terwijl de rij actief bleef. Een gekozen beeld werd daarbij stil weer kandidaat, en elke herhaling gaf weer zo'n onware regel. De analyse noemde dit een onschuldige rauwe fout. | Klopt, ook op 70b3d05. Breder gemeten (9 waarden die geen `True` of `False` zijn, 5 services, archiveren en terugzetten): een scène deed wat Python "waar" of "onwaar" noemt (`"0"`, `0.5`, `2` en `"nee"` archiveerden, `""`, `None` en `[]` haalden terug); bij de andere vier gaven `2`, `"nee"`, `""`, `None` en `[]` in de ene richting een rauwe fout en deden ze in de andere richting stilletjes niets (bij beelden nagemeten: `2` en `"nee"` gaven bij archiveren een rauwe fout en deden bij terugzetten niets; `""`, `None` en `[]` andersom). `check_integrity()` zag niets. | **Opgelost** (statusovergang en bescherming van de geschiedenis). Nieuw in `core/_shared.py`: `require_bool` en `archive_choice`. Alle vijf `set_archived`-methoden roepen het aan vóór de transactie. Alleen `True` of `False` mag; anders: "Archiveren of terugzetten kan alleen met ja of nee (True of False), niet met een andere waarde. Er is niets veranderd." Ook `0` en `1` worden nu geweigerd: bewust streng, net als de regel "geen tekst als getal" uit ronde 1. Geen enkele test of aanroep gebruikte `0` of `1`; het Lab geeft altijd `True` of `False` mee. De geparkeerde test met `2` slaagt nu (een nette weigering mag): markering weg. Dezelfde soort fout zat in `books.save_print_spec`: `confirmed="0"` of `"nee"` legde de maten van de drukker vast als bevestigd (nagespeeld). Omdat bevestigde maten de definitieve export openzetten, is dat meteen meegenomen: ook daar alleen `True` of `False` (`require_bool`). |
| STR-V2 (klein) | Na de reparatie van N3 beloofde de uitleg in de code nog dat elk herstel in het logboek komt. Een beschadigd bestand dat geen beeld gebruikt, wordt echter zonder logregel hersteld. | Klopt. Daarbij bleek nog iets ergers: een import die ná het opslaan van het bestand stukliep, herstelde een beschadigd bestand dat een ander beeld wél gebruikte, en de logregel verdween met de rest van de transactie. Dat gebeurde bij instellingen die geen namen met waarden zijn (wel een nette invoerfout, maar te laat) en bij een half teken (een los surrogaat, zoals een afgekapte emoji) in de titel, notitie, bestandsnaam, het programma, de instellingen of de naam van wie importeert (rauwe `UnicodeEncodeError`). Ook op 70b3d05. | De uitleg is rechtgezet in `core/images.py` (bovenaan, bij `_import_image` en `_record_repairs`) en bij `_shared.record_file_repair`. Het gat zelf is gedicht, want het gaat om beschadigde bestanden bij opnieuw importeren en om het logboek: `images._check_import_text` toetst al die invoer vóórdat het bestand wordt aangeraakt, met een Nederlandse invoerfout ("… bevat een teken dat niet kan worden opgeslagen …"). Een ongebruikt bestand blijft nu alleen nog over als een import na het opslaan om een andere reden misloopt, bijvoorbeeld doordat de computer uitvalt. De afweging bij zo'n bestand is met een test vastgezet. |
| STR-V3 (klein) | De wandeling "met dezelfde invarianten" maakte in 160 stappen maar 8 echte wijzigingen, waarvan 2 keer een vervanging van de goedgekeurde versie. | Klopt: 115 geweigerd, 37 leeg, 8 gewijzigd, 2 vervangen. | De aantallen staan nu bij de test en in de tabel hierboven. De eisen per stap staan in één gedeelde hulpfunctie (`status_step`); de eerste wandeling zet daarmee nog precies dezelfde 160 stappen (opnieuw gemeten: dezelfde aantallen). Nieuwe test `test_at_most_one_approved_version_while_new_versions_keep_arriving`, met onderweg nieuwe versies. Gemeten: 93 nieuwe versies, 109 geweigerd, 48 leeg, 50 echte wijzigingen, waarvan 23 keer een vervanging. De test eist minstens 40 echte wijzigingen en 15 vervangingen, en ook dat een nieuwe versie precies één logregel geeft en geen bestaande status raakt. |
| STR-V4 (klein) | Een paar zinnen in dit document klopten niet precies. | Klopt, alle vier. | Rechtgezet: de zin "nog niet gecommit" is weg; bij de rauwe fouten staat nu per soort waar de fout ontstaat; het EXIF-geval staat bij importeren in plaats van bij previews; "c (bewering, deel)" is uitgelegd onder "Hoe er is geoordeeld". |
| STR-V5 (klein) | `pyproject.toml` (regel 34) en `CLAUDE.md` (regel 152) noemen de geparkeerde suite nog "niet nagekeken". | Klopt. | Niet veranderd: beide bestanden vallen buiten deze eenheid. Doorgegeven aan de lead; die heeft ze bij het samenvoegen aangepast (ook de README). |

Wat dit wel en niet bewijst: alles in deze tabel is **aantoonbaar werkend** gemeten met tests en
probeerscripts op de kern. Er zit geen gesimuleerde dienst in, en het zegt niets over de kwaliteit van een
boek.

## Let op voor S0 (migratie 0006)

Twee beperkingen van de migratie-lezer (`core/db.py`, `split_sql`) zijn nog open (zie hierboven):

- zet nooit twee SQL-opdrachten op één regel;
- laat het bestand niet eindigen met een `/* blokcommentaar */`.

En (EXP-F4): `trim()` in SQLite haalt alleen spaties weg, geen tabs of regeleinden.

## Nog open

Eigenaar zoals opgegeven. "Voorstel" betekent: niemand heeft het nog toegewezen; dit is een voorstel.

### Minors uit ronde 1

| Punt | Wat | Eigenaar / stand |
|---|---|---|
| M1 | De kop van migratie 0003 noemt niet dat eigen code op een verbinding (een Python-SQL-functie met bijwerkingen, of een TEMP-trigger) `id_watermarks` tussen de controles kan verlagen. | backlog van de lead |
| M2 | De tweede leeg-controle bij terugzetten had geen test. | **afgehandeld** in deze analyse (test hierboven) |
| M3 | Twee mislukkingen in de geparkeerde suite door ronde 1, geen codefout. | **afgehandeld**: alle mislukkingen zijn hierboven ingedeeld; geen ervan was een codefout |
| H | `create_backup()` en `backup_database()` schrijven geen logregel (bewuste uitzondering). | backlog van de lead (wacht op bevestiging door de eigenaar) |
| J | README beschrijft de oude situatie. | documentatie: lead, nu |
| N1 | Een breuk met meer dan 4300 cijfers in een getalveld geeft een rauwe `ValueError`. | verhuisd naar S0 |
| N2 | Twee gevallen van trigger `images_rejected_file_not_selected` zonder test. | **afgehandeld** (twee tests hierboven) |
| N3 | Herstelregel bij een project dat het bestand nooit gebruikte. | **afgehandeld** (reparatie + test) |
| N4 | Een oude, als tekst opgeslagen leeftijd ("5") geeft een misleidende waarschuwing in het Lab. | Lab-pakket LAB, ronde 7 |
| N5 | Streamlit toont de Engelse hint "Press Enter to submit form", nu ook bij de leeftijd. | Lab-pakket LAB, ronde 7 |
| F2 | Opmaak opslaan van een afgerond of gearchiveerd project gaf een rauwe `IntegrityError`. | **afgehandeld** door de exporteenheid in 2c74e4e (`save_layout` gebruikt het slot; knoppen uit) |
| F3 | Een beschadigde PDF werd bij een nieuwe export stil hersteld. | **afgehandeld** door de exporteenheid in 2c74e4e (herstel staat in het logboek) |
| F5 | Omslag en kopieën van een afgekeurd plaatje. | **deels afgehandeld** in 2c74e4e: de omslag volgt nu de regel voor afgekeurde bestanden. **Nog open:** (1) een kopie die al gekozen was vóór de afkeuring, blijft gekozen: beslissing van de eigenaar nodig; voorstel: daarna L2, samen met GEH-K2. (2) GEH-K2: de regel reageert alleen op de status "afgekeurd", niet op een laatste beoordeling "Afgekeurd" (zie onder). |
| F10 | Onderhoud van de geparkeerde suite. | **afgehandeld** in deze analyse |
| F11 | README "Voortgang" en de datamodelregels in CLAUDE.md beschrijven ronde 1 niet. | documentatie: lead, nu |
| EXP-F1 | `complete_export` en misvormde verantwoordingen. | grotendeels opgelost in c07b12e; rest: GEH-G3-REST |
| EXP-F2 | Takken van de exportpoort zonder test (overlevende mutanten). | omslagtakken vastgezet in c07b12e; de rest: L2 |
| EXP-F3 | De kern neemt beweringen in de verantwoording aan die hij niet nakijkt. | voorstel: L2 (`core/books.py`) |
| EXP-F4 | De naamcontroles in de database gebruiken `trim()`; een naam van alleen tabs komt erdoor. | **databaseniveau**: nieuwe migratie na S0 (lead) |
| EXP-F5 | De lijst "Eerdere pogingen" loopt vast op een poging waarvan de redenen geen objecten zijn (alleen met kale SQL te bereiken). | **databaseniveau** (de controle eist alleen een JSON-lijst): nieuwe migratie na S0 (lead); het scherm zelf: voorstel LAB |
| EXP-F6 | `_make_export` belooft "nooit een kale foutmelding" maar vangt drie soorten fouten. | voorstel: L2 |
| EXP-F7 | Projectdocumentatie niet bijgewerkt voor de exportpoort. | documentatie: lead, nu |
| INT2-SR2-01 | De exportpoort vergelijkt de typografie in de verantwoording niet met de opmaakversie. | L2 |
| INT2-SR2-02 | Leesbaarheid van tekst op de illustratie wordt gemeten maar niet beoordeeld. | L2 (meten -> beoordelen; ook E-VQA/E-BOOK) |
| INT2-SR2-03 | Master-typografie niet in te stellen in het Lab. | L2 (`lab/views/book.py`) |
| INT2-SR2-04 | `engine.master_layout` zet altijd 24 pagina's. | L2 (paginaplan) |
| INT2-SR2-05 | Documentatie loopt achter (exportpoort, slot, aantal tests, lettertypen). | documentatie: lead, nu |
| INT2-SR2-06 | Pixeladvies voor een Master-spread wijkt af van het 2:1-beeld. | L2 (pixeladvies), E-ART leest het |
| GEH-G3-REST | Diepe nesting en ids met meer dan 4300 cijfers geven nog een rauwe fout bij `complete_export`. | L2 (`core/books.py`: `complete_export`) |
| GEH-K2 | De regel voor afgekeurde bestanden reageert alleen op de status "afgekeurd", niet op een laatste beoordeling "Afgekeurd". | L2 (`review_findings` in `core/books.py`); regel: laatste beoordeling "Afgekeurd" telt als afgekeurd |
| GEH-G-4 | Exporteren van een gearchiveerd project mag (nu met een test vastgezet). | beslissing van de eigenaar |
| GEH-G-5 | Een definitieve export vraagt geen positieve beoordeling. | L2 / E-BOOK (ontwerp §11) |
| GEH-G-6 | README en CLAUDE.md beschrijven de integriteitslaag niet; het logboek noemt de commits van ronde 1 niet. | documentatie: lead, nu |
| GEH-G-7 | Onderhoud van de geparkeerde suite. | **afgehandeld** in deze analyse |
| GEH-X1 | Ids buiten het 64-bitsbereik geven nog een rauwe `OverflowError` bij andere opzoekingen. | C1 (`require_project`) en L2 (`core/books.py`) |
| GEH-X2 | Een los surrogaat in de reden van een geblokkeerde of mislukte export geeft een rauwe fout. | L2 (`core/books.py`: `block_export`/`fail_export`) |

### Gebreken uit de geparkeerde suite (oordeel b, nog open)

Bij de rauwe fouten (eerste regel van de tabel) wordt niets opgeslagen, maar niet overal om dezelfde
reden. Bij een naam of tekst met een NUL-teken vooraan (9 gevallen) weigert de database de rij: voor
SQLite is zo'n tekst leeg, en de controle `length(trim(…)) > 0` slaat aan (`IntegrityError`). Bij een
los surrogaat (7 gevallen) kan Python de tekst niet aan de database doorgeven (`UnicodeEncodeError`); de
transactie gaat dan terug. Bij scores in de verkeerde vorm (1 geval, `AttributeError`) en bij invoer die
geen bytes is (5 gevallen, `TypeError`) loopt Python al vast vóór er iets naar de database gaat. Het
gebrek is in alle gevallen dat de gebruiker een technische fout ziet in plaats van een Nederlandse
uitleg. Twee gevallen bleken bij de onafhankelijke controle wél schade te doen en zijn nu opgelost (zie
"Na de onafhankelijke controle"): `set_archived` met een waarde die geen ja of nee is (STR-V1), en een
import die pas ná het opslaan van het bestand op zijn tekst stukliep (bij STR-V2). Bij een paar andere
punten komt wél iets in de database wat volgens de regels niet hoort: dubbele actieve beelden,
koppelingen aan gearchiveerde onderdelen, een hernoemd enkelvoudig onderdeel en snapshots die niet
zelfstandig zijn. Eigenaar: backlog van de lead, tenzij anders vermeld. Samen 65 gevallen.

| Onderwerp | Tests | Plek |
|---|---|---|
| Rauwe fout in plaats van een nette invoerfout bij NUL-tekens, losse surrogaten, verkeerde soorten invoer, scores in de verkeerde vorm | 22 | services in `core/`; de gedeelde tekstopschoning hoort in de kern (voorstel: na S0, want `taxonomy.py` is nu van S0). Bij het importeren van een beeld is de controle op losse surrogaten er sinds de herstelronde al (`images._check_import_text`); die kan dan mee naar de gedeelde opschoning. |
| Dubbele actieve beelden via terughalen uit het archief of verhuizen | 2 | `core/images.py` (`set_archived`, `update_provenance`); **databaseniveau**: geen unieke bewaking van actieve beelden per scène en bestand: nieuwe migratie na S0 (lead) |
| Nieuwe koppelingen aan gearchiveerde onderdelen | 5 | `core/scenes.py`, `core/images.py` |
| Enkelvoudige onderdelen (hernoemen, `get_singleton`) | 2 | `core/bible.py` |
| Windows-regeleinden tellen als wijziging | 1 | `taxonomy.normalize_entity_data` (na S0) |
| Snapshots niet zelfstandig (gearchiveerde verwijzingen, scèneversie) | 2 | `core/snapshots.py` (nieuwe formaatversie nodig) |
| Samenvatting en weergave van verschillen | 13 | `core/snapshots.py` (`summarize_changes`), `core/diffing.py` |
| Fouten en tellingen in beoordelingen; negatieve `limit` | 3 | `core/reviews.py`, `core/projects.py` |
| Previews (16-bits grijs, kleursleutel, kleurprofiel, maat 0) | 6 | `core/images.py`, `core/filestore.py` |
| Importeren van een gedraaide foto met een slordig EXIF-veld (rauwe fout van Pillow, er wordt niets opgeslagen) | 2 | `core/filestore.py` (`inspect_image`) |
| Opstarten (gelijktijdige eerste start, onbruikbare of relatieve datamap) | 5 | `core/db.py`, `core/backend.py`, `config.py` |
| Migratie-lezer `split_sql` | 2 | `core/db.py` (let op voor S0, zie boven) |

### Gezien bij de herstelronde (na de onafhankelijke controle)

| Punt | Wat | Eigenaar / stand |
|---|---|---|
| PDF-herstel en N3 | De exportkant volgt de regel van N3 nog niet. Was een PDF-bestand dat nog geen enkele export gebruikte beschadigd (een rest van een export die na het opslaan misliep), dan krijgt het exporterende project bij de volgende export wél een regel "file.repaired" (nagespeeld: `problem` "corrupt", `export_ids` alleen de nieuwe export). Bij beelden komt er in dat geval sinds N3 geen regel. Kies één regel voor beide. | voorstel: L2 (`core/books.py`, `_record_pdf_repairs`), gelijktrekken met `images._record_repairs` |
| STR-V5 | `pyproject.toml` (regel 34, commentaar bij de pytest-instellingen) en `CLAUDE.md` (regel 152, bij de commando's) noemen `tests/adversarial` nog "geparkeerde, niet nagekeken stresstests". Elke test is nu nagekeken in dit document. | **afgehandeld** door de lead bij het samenvoegen (`pyproject.toml`, `CLAUDE.md`, README) |
| Losse surrogaten elders | Buiten het importeren van een beeld geeft een los surrogaat nog steeds een rauwe fout, bijvoorbeeld bij `images.add_reference_from` en `images.update_details` (titel, notitie). Daar wordt geen bestand aangeraakt en niets opgeslagen. | hoort bij de rauwe fouten hierboven (backlog van de lead; gedeelde tekstopschoning na S0) |

### Ook gezien op databaseniveau

- De database dwingt niet af dat een statuswijziging van een beeld een logregel krijgt. De regels voor
  afgekeurde beelden (migratie 0004) lezen juist het logboek. Een kale `UPDATE` die een gekozen beeld
  terugzet naar kandidaat, blijft dus onzichtbaar. Eigenaar: nieuwe migratie na S0 (lead).
