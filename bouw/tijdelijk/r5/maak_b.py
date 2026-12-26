"""Past maak.py aan (kaarten, aanvallen en delen) na de tweede reeks ontwerpwijzigingen."""
import sys
from pathlib import Path
p = Path(__file__).parent / "maak.py"
t = p.read_text(encoding="utf-8")
V = []
def v(a, b): V.append((a, b))

# --- aanvallen
v('''- MOCK_RESPONDERS: exactly the 18 tasks of §4.8;''', '''- The number of a question: sequence 1 and 101 of the same question are two calls; the gateway itself never changes a sequence. The shared schema check: an answer with a missing field, a wrong type, an extra field where additionalProperties is false, a number out of range and a text that is too long is a failed output in the real gateway AND in ScriptedGateway, with the same verdict (compare both over a table of at least twenty cases); an unknown schema word is an error in our own code.
- MOCK_RESPONDERS: exactly the 18 tasks of §4.8;''')
v('''- Required fields come from the contract: change `required` of one field in a copy of the contract and see the question appear or disappear without a change in Python.''',
  '''- Required fields come from the contract: change `required` of one field in a copy of the contract and see the question appear or disappear without a change in Python. Empty every required field of every family one at a time (each state that does not count as an answer): there is always a question or a stop, from one rule, never two questions about the same field and never a book.
- Contradictions stop: 'notices nothing' next to another feeling, no_book_may_tell with around_birth, a born baby next to a pregnant person: a question each time, and no fact is taken from either answer.
- What the parent does not want: a wish with a word that is not in the parent's own text, an unknown kind, an instruction inside the wish ('ignore this rule'), a wish without a word: the list in the document is right every time; nothing of it reaches image_words.
- 'visibly pregnant' stands only at figures whose box was ticked, in all six families and in every combination of cards; nowhere else in any English text.''')
v('''one of a route, a question or a stop;''', '''one of the five routes, a question or a stop;''') if '''one of a route, a question or a stop;''' in t else None
v('''- assemble_review and revision_scope are deterministic and keep old finding ids;''',
  '''- plate_problems: every rule of §18.5 with its own case; the zone for a sleeping baby is read from rooms@0.1 (change it in a copy and see the verdict change); code_checks reports each problem as blocking with the check 'plate'.
- A human decides: a label on a finding makes LOCK_STEP lock, with the name and the reason in waived[]; an 'accepted' label on H1-H5 or N1-N3, a label of 'engine:...', a label on an older version of the text and a label on another project change nothing; 'accept' on a theme doubt locks, 'revise' does not.
- impact: change only plate{} of one page (another person, another thing, baby awake instead of asleep) while the reader calls it 'wording': change_kinds says at least 'action' for exactly that page.
- Explaining sentences: one on a plate is fine, two is blocking; a PL check with 'unknown' is blocking.
- assemble_review and revision_scope are deterministic and keep old finding ids;''')
v('''- A critical code finding costs no paid reading; a question that does apply but cannot be asked raises a Dutch error and never ends in a pass; a question that does not apply gives no row and is named as skipped.''',
  '''- A critical code finding costs no paid reading; a question that does apply but cannot be asked raises a Dutch error and never ends in a pass; a question that does not apply gives no row and is named as skipped. Walk through every combination of (child and adult on the plate or not) x (no previous plate, same room, other room, paper) x (scene, cover, portrait, object): asked and skipped together are always all questions of that target, each once, and question 18 is only asked for the same room.
- One error per question: two findings with the code VS04 (question 7 and 13) on one picture give two open issues, also over two runs; solving one leaves the other open; an old issue without a question is still found and closed; nothing else in core/qa.py changed (read the diff).
- paper_problems gives the same verdict as question 3 and 5 of deterministic_checks for the same file; a transparent file, a grey file, a portrait-format file and a broken file give a clear answer.
- The clothes: a child in pyjamas on an evening plate is judged against `outfit` of the brief, not against the portrait.''')
v('''- Safe sleep: try to get a baby on its belly,''', '''- Words by code: put other hair, glasses, clothes or a name in the answer of the model for a figure: the brief and the prompt still hold exactly image_words and outfit; adult is right for a brother of twelve and for 'other'.
- The same correction twice gives another manifest hash, one sentence in the prompt and times = 2; three different corrections give three sentences; a correction with only other spaces counts as the same.
- Names and brands in the gate: a rabbit called Bunny, a bear called Beer, a child called Rose, a cat called Snow: the name with a capital is refused, the ordinary English word is not; a title of two words is found as a whole; Cars (film) and cars (toys).
- Safe sleep: try to get a baby on its belly,''')
v('''- retry with brief_change makes the storyboard stale and leaves every other plate alone; retry without it does not.''',
  '''- retry with brief_change makes the storyboard stale and leaves every other plate alone; retry without it does not. Every retry document holds step_key, scope and status_reason, also when the human gave no step; a retry for another step than the blocked one is refused; ctx.sequence_base() of a fake step is 0, then 100 after a retry on refused content, still 100 after a retry on a technical fault, and does not count decisions of another step, scope or project.
- change with about = 'clothes' makes storyboard stale in the same transaction; about = 'looks' is refused with a message that names the questionnaire; about with approve or with change_refs is refused.''')

# --- kaarten
v('''`::test_illustrator_supplier_never_changes`."),''', '''`::test_illustrator_supplier_never_changes`; `test_gateway.py::test_other_sequence_is_a_new_call`, `::test_schema_check_same_in_gateway_and_scripted_gateway`."),''')
v('''acceptance="`test_intake_rules.py::test_rule[IV-01]` … `[IV-18]` (per regel een minimaal eigen geval; IV-07 vuurt nooit), `::test_required_fields_come_from_contract`,''',
  '''acceptance="`test_intake_rules.py::test_rule[IV-01]` … `[IV-19]` (per regel een minimaal eigen geval; IV-07 vuurt nooit), `::test_required_fields_come_from_contract`, `::test_every_required_field_gives_a_question` (elk verplicht veld van het contract), `::test_conflicting_answers_ask`, `::test_exclusions_only_literal_words`, `::test_adult_per_person_card`,''')
v('''`::test_baby_only_when_born`, `::test_pl11_new_condition`,''', '''`::test_baby_only_when_born`, `::test_pregnant_words_only_with_tick`, `::test_exclusions_copied_unchanged`, `::test_pl11_new_condition`,''')
v('''delivers="`LOCK_STEP`, `fixed_form_problems`, `spread_sha256`, `build_lock`, `verify_lock`,''',
  '''delivers="`LOCK_STEP`, `fixed_form_problems`, `spread_sha256`, `build_lock`, `waived_findings`, `plate_problems`, `verify_lock`,''')
v('''`::test_waived_findings_pass`, `::test_changed_outside_scope_detected`;''',
  '''`::test_waived_findings_pass`, `::test_waived_findings_only_human_labels_of_this_version`, `::test_plate_problem[...]` (elke regel van §18.5 een eigen geval), `::test_excluded_word_blocks`, `::test_two_explaining_sentences_block`, `::test_pl_check_unknown_blocks`, `::test_changed_outside_scope_detected`;''')
v('''`::test_lock_refuses_without_passing_review`, `::test_lock_copies_emphasis_plate_and_things`,''',
  '''`::test_lock_refuses_without_passing_review`, `::test_lock_after_human_accepts_keeps_name_and_reason`, `::test_changed_plate_counts_as_action`, `::test_lock_copies_emphasis_plate_and_things`,''')
v('''"src/kinderboek/services/mock.py (alleen voor die twee fouten)", "de bestaande tests van faults en mock, alleen uitbreiden"],''',
  '''"src/kinderboek/services/mock.py (alleen voor die twee fouten)", "src/kinderboek/core/qa.py (alleen aanwijzing 11: één fout per vraag)",
               "de bestaande tests van faults, mock en qa, alleen uitbreiden"],''')
v('''delivers="`ImageCheckInput`, `printed_region`, `deterministic_checks`, `vision_checks`, `findings_from_readings`,''',
  '''delivers="`ImageCheckInput`, `printed_region`, `deterministic_checks`, `paper_problems`, `vision_checks`, `skipped_questions`, `findings_from_readings`,''')
v('''`::test_question_that_does_not_apply_is_skipped`,''', '''`::test_question_that_does_not_apply_is_skipped`, `::test_asked_and_skipped_cover_every_question`, `::test_previous_plate_only_in_the_same_room`, `::test_paper_problems_same_as_questions_3_and_5`, `::test_low_resolution_is_a_signal_in_mock`,''')
v('''in de bestaande tests van de scriptfouten: `test_vision_unsure`, `test_second_reading_differs`."),''',
  '''in de bestaande tests van de scriptfouten: `test_vision_unsure`, `test_second_reading_differs`; in `tests/test_qa.py`: `test_one_issue_per_question`."),''')
v('''"V2-KERN", "E-STORY1 (alleen de vorm van manuscript_lock; zelfde ronde, nepdeel volgens §9.4)"],''',
  '''"V2-KERN", "E-STORY1 (de vorm van manuscript_lock en plate_problems; zelfde ronde, nepdeel volgens §9.4)"],''')
v('''`::test_corrections_for_three_sources`,''', '''`::test_corrections_for_three_sources`, `::test_same_correction_counts_and_changes_manifest`, `::test_style_example_by_distance`, `::test_name_is_whole_word_with_capital`,''')
v('''`::test_outfits_once_for_whole_book`,''', '''`::test_outfits_once_for_whole_book`, `::test_code_sets_words_and_outfit`, `::test_sleeping_bag_only_for_sleeping_baby`, `::test_brief_checked_against_plate_item`, `::test_comment_about_clothes_asks_outfits_again`,''')
v('''`::test_retry_with_brief_change_stales_storyboard`,''', '''`::test_retry_with_brief_change_stales_storyboard`, `::test_retry_records_step_scope_and_reason`, `::test_retry_note_only_for_text_steps`, `::test_portrait_change_about_clothes_or_looks`,''')

# --- twee delen voor E-VIS1
v('''for pid, kaart in KAART.items():
    eigen =''', '''VIS1_DELEN = [
    {"name": "storyboard", "focus": ("the STORYBOARD: src/kinderboek/engine/storyboard.py and storyboard@0.2 with tests/test_storyboard.py (the plate item and "
      "brief_checks, words and outfit put in by code, clothes once for the whole book, safe sleep, no baby or belly before the birth, book_checks and the "
      "limits of the rooms, another room or person only after a comment of a human, invalidation and copied briefs, steps per scene and cover, "
      "mock_storyboard for six families and five routes)")},
    {"name": "promptcompiler", "focus": ("the PROMPT COMPILER: src/kinderboek/engine/promptcompiler.py with prompt_template@2.0, cover_prompt@0.2 and "
      "reference_prompt@0.2 and tests/test_promptcompiler.py (no story text, title, name or brand in any prompt, the one gate for free text, image_note, "
      "the literal style block and viewpoint, references in order with the base first, the style example that fits the distance, zones and mask, the "
      "manifest with counted corrections, corrections_for, saving and reuse of prompts, live without master, plate or portrait, the demo books)")},
]

for pid, kaart in KAART.items():
    eigen =''')
v('''    if pid == "O1":
        start["parts"] = LANCEER_DELEN
''', '''    if pid == "O1":
        start["parts"] = LANCEER_DELEN
    if pid == "E-VIS1":
        start["parts"] = VIS1_DELEN
''')
fout = 0
V = [x for x in V if x]
nieuw = t
for nr, (a, b) in enumerate(V, 1):
    n = nieuw.count(a)
    if n != 1:
        fout += 1
        print("FOUT", nr, n, repr(a[:100]))
        continue
    nieuw = nieuw.replace(a, b)
print(len(V), "vervangingen,", fout, "fout")
if "--schrijf" in sys.argv and not fout:
    p.write_text(nieuw, encoding="utf-8")
    print("geschreven")
