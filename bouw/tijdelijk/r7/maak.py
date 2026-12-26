"""Zet de bouwopdrachten van ronde 7 in bouw/rondes/r7 (aanwijzingen, aanvallen, kaarten, startbestanden)."""
import json
from pathlib import Path

HIER = Path(__file__).parent
DOEL = Path("/home/user/kinderboek/bouw/rondes/r7")
algemeen = (HIER / "algemeen.txt").read_text(encoding="utf-8").rstrip("\n")

AANVAL = {
"SV2": """- Start rules: every combination of switch ('1', '1 ', '01', 'true', empty, missing), key (missing, empty, space, line break in the middle, letter with accent, right shape) and refusing variables, for all four adapters, also when a fake client is handed in: nothing is sent and no client is made unless everything is right. os.environ is never read: put real-looking values there and prove it.
- The key: raise every exception class of the three packages with the key hidden in the message, in the cause, in a header and in a body; no str(), repr(), traceback of a ProviderError, log line or usage.raw shows it, also not a part of it or a base64 form.
- One question, one call: count the requests at the transport for a 500, a 429, a time-out, a broken connection and a refusal, per service. OpenAI and Google: exactly one. Claude: what spec 04 allows, with sdk_retries recorded.
- Refusals: every finish_reason, block_reason, stop_reason and error code in the installed packages (read the enumerations from the package itself, not from the specification) goes through classify: which one ends as 'temporary' although it may be a safety stop? Unknown values never lead to another model.
- possibly_paid: walk through the table and ask for each row: could money have been spent? Any row that says no while the answer is unknown is a finding.
- Schema cleaning: feed every json_schema that exists in src/kinderboek (search for them) and nasty ones (nested anyOf, a recursive $ref, enum with numbers, additionalProperties true, 30 optional fields): the original is untouched, the copy is acceptable for the rules of spec 04 §3.2, an impossible one is refused before sending with the path.
- Vision: labels in the right place, a check id that comes back with other capitals, twice, missing or invented, certainty in another language, an answer with text around the JSON, 25 pictures, a picture of 5440 x 3060, a picture with transparency, a CMYK picture. The fixed instruction: read it as a model and look for anything that tells it which answer is wanted.
- Base and mask for OpenAI: sizes, order, alpha exactly 0 wherever the mask is not black (also the soft edge), the first picture is the base, 16 against 17 pictures, a mask above 4 MB, a base whose size the service does not allow.
- Google 16:9: a dot on the base at ten places comes back at the same place after adding, answering at another size and cutting (use a fake answer that returns the padded base, larger); answers of 16:9 within and outside one percent, JPEG and PNG, too small; nothing is enlarged or squeezed; the raw facts are recorded.
- metadata, labels with names and the request hash never leave the machine: search the bytes of the recorded requests.
- Lazy imports: in a fresh process import every module of the project and look in sys.modules; make the packages impossible to import and prove that a mock production and the Lab still work and that a live start gives a clear Dutch message.
- pip install of the project in an empty environment with constraints.txt works; no existing version of the project changes (compare pip list).
- The live tests are skipped with the switch and a dummy key present; nothing in the suite can reach them.
- Usage and costs: tokens to money for one answer of each service by hand; a missing usage block; negative or absurd numbers.""",
"LAB": """- Click through the whole life of a mock production in a real browser, as the owner would, without knowing the code: start, wait, a question of the parent, the portrait (first refuse with a reason, then approve), the book, a comment on plate 3 and on the talk page, approve, released. Write down every place where you do not know what to do next, every English word, every step key and every status that contradicts another part of the page.
- Can the page do something the rules forbid: approve an older version, approve without the tick boxes, start a live production without a budget, a name or a switch, accept a critical finding as 'accepted', release without approval, order something? Try it with two browser tabs, a double click, a reload in the middle and the back button.
- Two humans at once: one approves the portrait while the other refuses it; one cancels while the other answers.
- Typing is not lost when the page refreshes itself; a chosen item stays chosen when labels change.
- No key, no part of a key and no full answers of another family is ever on a page, in the URL or in the HTML source.
- MOCK and the banner of provisional standards on every page where they belong, also in the pictures and the export button of the old book screen.
- Sources: search the lab for SQL, for file paths, for rules (numbers such as 48, 3, 24, 0.2857) that belong to core or engine.
- Errors: every message a screen can show comes from the services and is plain Dutch; stop the background process in the middle and look at what the page says and offers.
- Empty and strange states: no projects, a project without a production, a production that was cancelled, blocked for each reason of §6.7, an intake with answers 'weet ik niet', a very long name and text, a room plate of the wrong ratio, a file that is not a picture.
- The page of one production with 8 plates of 3 attempts at 4K: how long does it take to open, and how much memory?
- Smoke tests that would still pass when a screen shows nothing are a finding.""",
"T14": """- Does each scenario prove what its name says? Break the product on purpose (switch a check off, let the engine approve the portrait, let a text differ by one character, let a rejected picture back in, use the same reading twice) and see which scenario turns red; a scenario that stays green while its subject is broken is a finding.
- Mock is good for the right reason: search the tests and helpers for places that skip a check, patch a rule or write a row themselves.
- Count again by hand for one book: steps, calls per role, pictures, versions; compare with the numbers in the test and with chapter 18.
- The rehearsal of the real services: change one request (a mask of another size, a schema word that is not supported, a name in a picture prompt, 17 pictures) and prove that the rehearsal finds it; is EVERY recorded request really handed to an adapter (count them)?
- The CLI: every command with wrong, missing and strange input; exit codes; Windows-like paths and spaces in the data folder; no answers of a family and no key on the screen; a second start while a runner is busy.
- The demo: in an empty folder, twice in a row, with a data folder that already has a book, interrupted half-way; does it ever touch the default data folder without being asked?
- Honesty about the examples of the owner: does any test or text suggest that the system judged Noah A, B or C, while a mock answered?
- Run time: which tests are slow, and does a shared production hide a dependency between tests (run them alone and in reverse order)?
- Look at the pages of two books yourself and compare with the description of the builder.""",
"PROEF": """- Is anything of a trial ever part of a book: a picture of the proof plate, a finding of the exam, a cost, a reference, a decision? Search the database after each trial next to a running production of a book.
- The proof plate: same base, same mask, same prompt, same examples for both services (compare the bytes); the budget of one can never be used by the other; live refuses without keys, budget, switch, a name or a released room plate, with everything that is missing in one message; an interruption leaves nothing half-finished and a repeat costs nothing twice; it chooses nothing.
- The exam: change the scripted answers so that a known fault is missed, found by one reading only, answered 'unknown', found under another question, or a good plate is refused: is every case in the right column, and is the summary still honest? Is the exam asked in exactly the same way as in a book (compare the requests with those of a real production)? Does the question give away which answer is expected or that it is an exam?
- The set: read every known fault back in the source document; a fault that is not there, or a question number that does not fit, is a finding.
- The series: count one production by hand (attempts, findings, calls, costs, human corrections) and compare; the same comment twice, a comment withdrawn, a finding labelled 'false_positive', a book that was never finished, a book of another mode in the same set.
- 'Within the limit' may never be printed for a book that no human has looked at.
- MOCK in every title, file and picture of a mock trial; no text that says that the checker 'works' or that a service is 'better'.
- Look at the picture with the two plates and read the three reports as the owner.""",
"KERN2": """- Old databases: build one per schema version 0001-0007 with rows that 0008 would refuse today (two active copies, a project started as completed, a prompt version started as approved, a document without a run, a name of invisible characters); migrate, open, read, export, back up, restore. Nothing breaks and nothing is changed silently.
- Every trigger of 0008 with plain SQL: INSERT, UPDATE, INSERT OR REPLACE, UPDATE OR REPLACE, UPSERT, with NULL, with other capitals, inside a transaction that later fails.
- The services against the triggers: is there any normal action of the Lab or the engine that a new trigger refuses? Unarchive a picture, move a picture to another scene, choose a cover, reopen a finished project, take over an expired lease, restore a back-up.
- The twin rule: copies in one project and in two projects, a rejection that was later followed by an approval, a rejection by the engine and an approval by a human and the other way around.
- Names: the same list of odd names (invisible characters, right-to-left marks, 'ENGINE:', 'engine :', a cyrillic letter that looks like a Latin one, 10,000 characters) through every service that asks for a human; where do two services still answer differently?
- Ids: every lookup of core with 2**63, -1, 0, True, '1', 1.0, [], None, 10**5000: always the same two kinds of error, always a readable message.
- Did a mark of a parked test disappear without the defect being gone? Undo the fix and see the test fail.
- A full mock production before and after: same steps, same calls, same pictures, same pages.
- Mutate every new trigger and every new check (copy in a temporary folder) and see a test turn red.""",
}

SVC, STEP, VIEW = "src/kinderboek/services/", "src/kinderboek/orchestrator/", "src/kinderboek/lab/views/"
KAART = {
"SV2": dict(title="Echte koppelingen: Claude, Google en OpenAI", depends_on=["SV1", "EF", "V2-BEELD"], migration="none",
  files_owned=[SVC + "claude.py", SVC + "google_image.py", SVC + "openai_image.py", SVC + "classify.py", "pyproject.toml (alleen de pakketten en de markering live)",
               "constraints.txt", "tests/test_services_claude.py", "tests/test_services_google.py", "tests/test_services_openai.py",
               "tests/test_services_classify.py", "tests/test_services_live.py", "tests/fake_transport.py"],
  design_sections="§4.5, §6.3, §17.6, §18.9, §18.16, spec 04 volledig (hoofdstuk 10 voor OpenAI).",
  delivers="`ClaudeTextProvider`, `ClaudeVisionProvider`, `GoogleImageProvider`, `OpenAIImageProvider`, `classify_anthropic_error`, `classify_google_error`, `classify_openai_error`, `anthropic_outcome`, `google_outcome`, `openai_outcome`.",
  acceptance="(echte pakketten met een nep-transport, `no_network` aan) `test_services_claude.py::test_request_shape`, `::test_outcomes_refusal_truncated_unexpected`, `::test_sdk_retries_recorded`, `::test_never_fallbacks_param`, `::test_key_never_in_error`, `::test_schema_is_cleaned_in_a_copy`, `::test_vision_images_downscaled`, `::test_vision_answer_shape`, `::test_vision_instruction_versioned`; `test_services_google.py::test_request_shape`, `::test_base_and_area_map_first`, `::test_two_to_one_via_sixteen_nine_keeps_every_point_in_place`, `::test_blocked_finish_reasons`, `::test_no_image`, `::test_timeout_outcome_unknown`, `::test_one_request_only`; `test_services_openai.py::test_edit_with_base_and_mask`, `::test_mask_alpha_zero_wherever_paint_is_allowed`, `::test_reference_order_and_limit`, `::test_generate_without_pictures`, `::test_fixed_settings_store_false_moderation_auto`, `::test_policy_error_is_blocked`, `::test_one_request_only`, `::test_usage_and_served_model`; `test_services_classify.py::test_status_table[...]` (elke status en uitzondering van drie pakketten), `::test_unknown_never_goes_to_another_model`; voor alle vier: `::test_refuses_to_start[...]`, `::test_metadata_never_leaves`; `test_services_live.py::test_live_is_skipped_without_the_extra_switch`; `test_layers.py` ongewijzigd groen en een nieuw proces laadt geen van de drie pakketten."),
"PROEF": dict(title="De proefplaat, de proef van de controleur en de testreeks", migration="none",
  depends_on=["O1", "V2-BEELD", "V2-KERN", "V2-STD", "EF", "E-VQA", "E-VIS1", "E-STORY1", "E-STORY2", "E-REF", "E-ART", "E-FB"],
  files_owned=[STEP + "trials.py", STEP + "data/checker_exam@0.1.json", "tests/test_trials.py", "pyproject.toml (alleen als het gegevensbestand anders niet meegaat in het pakket)"],
  design_sections="Standaard V2 deel 2 (Scherpte), 4 en 7, §4.10, §6.3, §6.8, §18.9, §18.10, §18.16, docs/notion/08-visual-framework.md.",
  delivers="`python -m kinderboek.orchestrator.trials plate | checker | series`.",
  acceptance="`test_trials.py::test_plate_same_question_for_both_services`, `::test_plate_own_budget_and_ledger`, `::test_live_refuses_until_everything_is_there[...]`, `::test_plate_report_and_side_by_side`, `::test_checker_set_quotes_exist_in_the_sources`, `::test_checker_asks_exactly_like_a_book`, `::test_checker_found_missed_wrongly_refused[...]`, `::test_checker_sets_no_status`, `::test_series_counts_match_by_hand`, `::test_series_same_numbers_twice`, `::test_series_unseen_book_is_never_within_the_limit`, `::test_nothing_of_a_trial_reaches_a_book`, `::test_interrupted_trial_costs_nothing_twice`, `::test_mock_is_visible_everywhere`."),
"LAB": dict(title="Productie starten, volgen, beoordelen en beslissen in het Lab", migration="none",
  depends_on=["O1", "V2-STD", "V2-KERN", "V2-OPM", "EF", "E-IN", "E-STORY1", "E-VQA", "E-VIS1", "E-BRIEF", "E-STORY2", "E-REF", "E-ART", "E-BOOK", "E-FB"],
  files_owned=[VIEW + "production.py", VIEW + "new_production.py", VIEW + "masters.py", VIEW + "improvements.py", VIEW + "qa_labels.py", VIEW + "prompts.py",
               VIEW + "book.py (alleen de knop Boek vrijgeven)", VIEW + "history.py (alleen de tekst bij job.archived)", "src/kinderboek/lab/app.py",
               "src/kinderboek/lab/ui.py", "src/kinderboek/lab/nav.py", "tests/test_ui.py", "tests/test_ui_production.py"],
  design_sections="§0.3, §4.10, §4.11, §6.7, §6.8, §18.8, §18.10-18.12, §18.16, CLAUDE.md (de regels voor Streamlit).",
  delivers="de schermen van §4.11 en §18.16.",
  acceptance="`test_ui_production.py::test_new_production_from_profile`, `::test_live_start_needs_budget_name_and_switch`, `::test_parent_question_makes_new_intake_version`, `::test_portrait_approve_and_refuse_with_reason`, `::test_portrait_clothes_and_looks_go_their_own_way`, `::test_portrait_changed_meanwhile`, `::test_overview_sections`, `::test_story_cards_with_reader_verdict`, `::test_plate_shows_both_readings_and_unknown_counts_as_no`, `::test_human_checks_must_be_ticked`, `::test_approve_only_this_version`, `::test_targeted_reject`, `::test_decisions_only_when_possible`, `::test_masters_and_room_plates_human_only`, `::test_missing_plates_list`, `::test_provisional_standards_banner`, `::test_mock_label_visible`, `::test_evidence_note_shown_for_human`, `::test_background_run_started_not_inline`, `::test_no_key_on_any_page`; rooktests van elk scherm in `test_ui.py`; een verslag met schermfoto's uit een echte browser."),
"T14": dict(title="De scenario's, de generale repetitie, de CLI en de demo", migration="none",
  depends_on=["SV2 (zelfde ronde: alleen voor de generale repetitie)", "O1", "V2-STD", "V2-KERN", "V2-BEELD", "V2-OPM", "EF", "E-IN", "E-STORY1", "E-VQA", "E-VIS1",
              "E-BRIEF", "E-STORY2", "E-REF", "E-ART", "E-BOOK", "E-FB"],
  files_owned=["src/kinderboek/demo_production.py", STEP + "__main__.py", "tests/test_scenarios_full.py", "tests/test_scenarios_intake.py",
               "tests/test_scenarios_faults.py", "tests/test_scenarios_review.py", "tests/test_scenarios_requests.py", "tests/test_scenarios_examples.py",
               "tests/test_demo_production.py", "tests/test_orchestrator_cli.py", "tests/scenario_helpers.py",
               "tests/test_profiles.py (alleen ST-M7)", "tests/test_production.py (alleen C1-m6)"],
  design_sections="§4.10-4.11, §5, §6, §8, §9.5-9.6, hoofdstuk 18 volledig.",
  delivers="`python -m kinderboek.demo_production`, `python -m kinderboek.orchestrator`, de scenario's van §9.6.",
  acceptance="elke test van §9.6 (aangepast aan hoofdstuk 18), `test_scenarios_full.py::test_book_rules[<gezin>]` (24 pagina's, 8 platen, 10 beelden, kamers, tekst, `changed_outside`, geen naam in een beeldopdracht), `::test_baby_joins_in`, `::test_one_book_at_print_size`; `test_scenarios_requests.py::test_every_request_of_a_full_book_is_accepted_by_the_real_adapters`; `test_scenarios_examples.py::test_noah_texts_code_checks`, `::test_approved_plates_code_checks`; `test_scenarios_review.py::test_counts_after_each_kind_of_comment[...]`, `::test_repeat_without_change_makes_no_call`, `::test_same_comment_twice_gives_new_work`, `::test_released_at_print_size`; `test_orchestrator_cli.py::test_submit_run_status_review_outputs`, `::test_decide_budget_masters`, `::test_wrong_use_exit_codes`; `test_demo_production.py::test_demo_stops_at_the_portrait`, `::test_demo_runs_to_awaiting_review`, `::test_demo_leaves_default_data_alone`."),
"KERN2": dict(title="Achterstand van de kern, met migratie 0008", migration="0008 (alleen bewaking, geen wijziging van bestaande rijen)",
  depends_on=["alle pakketten van ronde 6"],
  files_owned=["src/kinderboek/core/ (alles behalve de migraties 0001-0007)", "src/kinderboek/core/migrations/0008_guards.sql", "src/kinderboek/engine/context.py (alleen CTX-M2, CTX-M3 en de regel voor namen)",
               "src/kinderboek/engine/book.py (alleen L2-F3-F4)", "tests/test_schema_guards.py", "tests/test_core_backlog.py", "de bestaande tests van core",
               "tests/adversarial (alleen het weghalen van een xfail die nu slaagt)"],
  design_sections="§3, §15, docs/ADVERSARIAL-ANALYSE.md, bouw/kleine-punten.json.",
  delivers="migratie 0008, `taxonomy.is_engine_actor`, `taxonomy.is_visible_name`.",
  acceptance="`test_schema_guards.py::test_each_trigger_hit_with_its_own_message[...]`, `::test_old_databases_migrate_with_odd_rows[...]`, `::test_restore_of_an_old_backup`; `test_core_backlog.py::test_twin_of_rejected_picture_cannot_be_selected`, `::test_no_second_active_copy_by_move_or_unarchive`, `::test_same_name_rule_everywhere[...]`, `::test_impossible_ids_everywhere[...]`, `::test_status_without_log_line_is_reported`, `::test_no_raw_errors[...]`; de geparkeerde suite: minder xfails, geen enkele nieuwe mislukking; een volledige proefproductie voor en na met dezelfde stappen, aanroepen en pagina's."),
}

for pid, kaart in KAART.items():
    eigen = (HIER / f"{pid}.txt").read_text(encoding="utf-8").rstrip("\n")
    (DOEL / f"extra-{pid}.txt").write_text(algemeen + "\n\n" + eigen + "\n", encoding="utf-8")
    (DOEL / f"attacks-{pid}.txt").write_text(AANVAL[pid] + "\n", encoding="utf-8")
    vol = {"id": pid, "title": kaart["title"], "round": 7, "depends_on": kaart["depends_on"], "files_owned": kaart["files_owned"],
           "migration": kaart["migration"], "design_sections": kaart["design_sections"], "delivers": kaart["delivers"], "acceptance": kaart["acceptance"]}
    (DOEL / f"{pid}.json").write_text(json.dumps(vol, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    tak = "wt/r7-" + pid.lower()
    start = {"package_id": pid, "package_file": f"bouw/rondes/r7/{pid}.json", "worktree": f"<WERKMAP>/{tak}", "branch": tak,
             "base": "<GOEDGEKEURDE TAK wt/r7-sv2>" if pid == "T14" else "<BASIS>",
             "stand_file": "bouw/rondes/r7/stand.txt", "extra_file": f"bouw/rondes/r7/extra-{pid}.txt",
             "extra_attacks_file": f"bouw/rondes/r7/attacks-{pid}.txt",
             "scratch": "<WERKMAP>", "main_tree": "<REPO>", "venv_python": ".venv/bin/python"}
    (DOEL / f"launch-{pid}.json").write_text(json.dumps(start, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(pid, "extra", len((DOEL / f"extra-{pid}.txt").read_text(encoding="utf-8")), "aanval", len(AANVAL[pid]))
