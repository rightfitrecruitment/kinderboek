"""Werkt de aanwijzingen van ronde 6 bij naar het ontwerp van 26-12-2026 (één keer draaien, met --schrijf)."""
import sys
from pathlib import Path

HIER = Path(__file__).parent
SCHRIJF = "--schrijf" in sys.argv
teksten, fouten = {}, []


def r(naam, oud, nieuw):
    pad = HIER / naam
    tekst = teksten.setdefault(naam, pad.read_text(encoding="utf-8"))
    n = tekst.count(oud)
    if n != 1:
        fouten.append(f"PAST NIET ({n}x) {naam}: {oud[:100]!r}")
        return
    teksten[naam] = tekst.replace(oud, nieuw)


# ---------------------------------------------------------------- voor iedereen
r("algemeen.txt", "a json_schema uses only plain JSON Schema words.".replace("a json", "A json"),
  """A json_schema uses only plain JSON Schema words.
V. Asking again (design §6.3 point 1). The ledger gives a paid answer back when the same question is asked again; that is right after an interruption and wrong when the content was refused. So: the sequence of a PICTURE is 1 plus the number of pictures of this scope in this project that already have an image_qa_report; the sequence of ANY OTHER question is ctx.sequence_base() plus your own number under 100 (the version, the round, the reading). The two readings of one picture are 1 and 2 without a base (judge_image does that itself). Test for every question of your step: after a human 'retry' that followed a refusal of the content a really new question is asked; after a crash the paid answer comes back and nothing is paid twice.
W. A step whose fingerprint equals that of its last succeeded run is not run again (§6.1 point 5.6). Whoever wants a step to run again must make sure that its inputs differ; say in your report, for every way back in your package, WHAT differs. The inputs of a step are the table of §6.2 with the changes of §18.14: nothing more (a new room plate or a new book of another family must not make a running story stale) and nothing less.
X. Who and what is on a plate is checked by ONE function, plate_problems (engine/manuscript.py, E-STORY1): for the card, the text and a brief_change. How somebody looks and what somebody wears comes from code (words, outfit), never from a model.""")

# ---------------------------------------------------------------- E-BRIEF
r("E-BRIEF.txt", "literally and with its fact_id, so that the writer sees it and the facts reader can check it.",
  "literally and with its fact_id, so that the writer sees it and the facts reader can check it. The analysis already has "
  "exclusions[{fact_id, kind, text, words}] (kind hard, measure or tone, §18.3): story_brief.exclusions[] takes that list over unchanged; "
  "the writer, the readers, the storyboard and the cover read it from there. Add nothing, leave nothing out, never change a word.")
r("E-BRIEF.txt", "the candidates are ordered by question number, not by your taste.",
  "the candidates are ordered by question number, not by your taste. The length of the text comes from analysis.child.length and is not looked up again.")

# ---------------------------------------------------------------- E-STORY2
r("E-STORY2.txt", "say in the instruction that 'unknown' is a good answer.",
  "say in the instruction that 'unknown' is a good answer. The fresh reader also names every sentence that EXPLAINS instead of showing "
  "(explaining[]: more than one on a page is a finding, assemble_review decides that) and gives every stumbling sentence a severity (major "
  "or polish); its instruction says in plain Dutch what the difference is, with a short example of each.")
r("E-STORY2.txt", "Similarity with earlier books is code only, needs no model and never leaves the machine; the threshold is a HYPOTHESE.",
  "Similarity with earlier books is code only, needs no model and never leaves the machine; the threshold is a HYPOTHESE. The writer fills in "
  "per thing whether it is small (fits in a baby's mouth; when in doubt true) and per page what the baby does ('' = no baby on this plate, awake, "
  "asleep). card_problems first lets choose_views pick the viewpoints and then calls plate_problems per page WITH the chosen viewpoint: that is how a "
  "card falls off in which the baby sleeps on a plate without the cot (only hall_nursery door_open has it).")
r("E-STORY2.txt", "Three versions in total. A technical failure or an unusable answer is not a version.",
  "Three versions in total, counted since the last lock or the last human decision about this step (whichever is later). A technical failure or an "
  "unusable answer is not a version. What a human accepted or called a false alarm comes from waived_findings (E-STORY1): those findings no longer count, "
  "for passes, for revision_scope and for the question which version is good; when nothing blocking is left the step finishes with that version "
  "without asking a model anything. Therefore every row in qa_results about the text has evidence.finding_id (at a code check code:<check>:<page>).")
r("E-STORY2.txt", "9. Feedback of a human (revision_plan.text_changes) comes in as an assignment for the plates it is about, literally between quotation marks and marked as an instruction of a human, never as text to copy.",
  "9. Feedback of a human (revision_plan.text_changes, and the note of a 'retry' decision about this step) comes in as an assignment for the plates it is about (a note without a page: the whole text), literally between quotation marks and marked as an instruction of a human, never as text to copy. After a retry the writer gets the last version and its open findings again, with a new sequence (point V): never the old answer.")

# ---------------------------------------------------------------- E-REF
r("E-REF.txt", "the message names exactly which ones. In mock the proof rooms are project references MOCK-<plate_key> (role location, is_mock) and the masters MOCK-VIS-S02 and MOCK-VIS-L02.",
  "the message names exactly which ones. Every plate that will be used is measured here with paper_problems of E-VQA (left side empty, colour of the paper): "
  "nobody paints that zone, so a room plate that fails there makes every attempt fail; that is master_missing too, with the reason, before the first paid "
  "picture, in mock as well as live. There are three masters: VIS-S02 (style, a whole room), VIS-S03 (style, closer) and VIS-L02 (layout); "
  "config.masters has the keys style_master, style_master_close and layout_master, and an older configuration may lack style_master_close (then the first one "
  "is used for both, said so in the plan). In mock the proof rooms are project references MOCK-<plate_key> (role location, is_mock) and the masters "
  "MOCK-VIS-S02, MOCK-VIS-S03 and MOCK-VIS-L02.")
r("E-REF.txt", "calls the gateway (role illustrator, purpose and sequence from the caller), pastes back",
  "calls the gateway (role illustrator, purpose and sequence from the caller; for a picture the sequence is always 1 plus the number of pictures of this scope that already have an image_qa_report, general point V), pastes back")
r("E-REF.txt", "-> import as reference -> judge_image -> qa.record_results -> corrections_from for the next attempt.",
  "-> import as reference -> judge_image -> qa.record_results and an image_qa_report (also for an object and the portrait: the number of the next attempt is counted from these reports) -> corrections_from for the next attempt.")
r("E-REF.txt", "After change the words of the human go into the next request through promptcompiler.image_note (E-VIS1, round 5), never literally: Dutch may not reach the painter.",
  "After change there are three kinds (answers.about, decided and stored by O1, §18.8): image = how it was drawn: the words of the human go into the next request "
  "through promptcompiler.image_note (E-VIS1, round 5), never literally, because Dutch may not reach the painter; clothes = the storyboard thinks up other clothes "
  "first, and you simply see a plan item with a different outfit; looks is refused by O1. The same comment given twice must give a new picture both times. Every version keeps "
  "generation_settings['plan_sha256']: the hash of its plan item and of the objects it shows. An approval counts only as long as that hash equals the plan of now; "
  "other clothes or another toy = a new portrait that waits for a human again.")
r("E-REF.txt", "9. names[] and the order from left to right come from portrait_order and are the same",
  "9. names[] and the order from left to right come from portrait_order(figures, toy=...) and are the same")
r("E-REF.txt", "the toy in the hand of the child; the pet beside them.",
  "the toy in the hand of the child; the pet beside them. Per figure the plan item has adult, words (figures[].image_words, literally) and outfit (storyboard.outfits), never a name; the names are only in names[].")

# ---------------------------------------------------------------- E-ART
r("E-ART.txt", "Different = the manifest is old: stale for prompt_compile of that scope, no call. Test it with a room plate that was replaced in between.",
  "The room plate is another one than in the manifest, or was retired: the plan is old, stale for references '' . Only the mask differs: stale for prompt_compile of that scope. In both cases no call. Test them separately, with a room plate that was replaced and one that was retired in between, and prove that the chain really gets out of it (a step whose fingerprint did not change is not run again).")
r("E-ART.txt", "Three attempts, then blocked visual_qa_not_passed. A human can retry, accept the finding, or ask for an easier pose.",
  "Three attempts, then blocked visual_qa_not_passed. A human can retry, accept the finding, or ask for an easier pose. The same correction twice in a row is written once in the request and counted in the manifest (corrections[].times): so the manifest differs and there really is a new attempt; test it with a painter that makes the same mistake twice. An attempt that gives no correction at all (an unusable picture, or only questions without a slot) changes nothing in the request: then scene_art itself makes the next attempt in the same run, with the next sequence; ends it that way after three, the message says 'de dienst gaf geen bruikbaar beeld'.")
r("E-ART.txt", "10. Resume: interrupt after the call, after the import, after recording the results: never a second picture for the same call, never a second payment.",
  "10. Resume: interrupt after the call, after the import, after recording the results, after the report and before the choice: never a second picture for the same call, never a second payment. The step first looks at the image_qa_reports that exist for this manifest since the last human decision (§18.9 point 8): one that passed is chosen, one that asked for a correction gives that same outcome again; only otherwise comes the next attempt.")
r("E-ART.txt", "It sends back only the scenes it names, with corrections[], never the portrait:",
  "Its question gets a sequence with ctx.sequence_base() (general point V). The clothes are compared with what the brief of that plate says (pyjamas are not a mistake). It sends back only the scenes it names, with corrections[], never the portrait:")
r("E-ART.txt", "8. The cover: 1:1, no base;",
  "8. Question 6 (approved versions): 'used' comes from the manifest, 'approved' is what counts NOW: the locked text of the page, the room plate, the masters, the portrait and the objects, all with status approved; the previous plate is not in it (it may still change). The cover: 1:1, no base;")

# ---------------------------------------------------------------- E-BOOK
r("E-BOOK.txt", "the dedication of question 18, the back pages and the colophon of page_plan@0.2. Nothing is invented: an empty dedication gives no dedication line.",
  "the dedication of question 18, the back pages and the colophon of taxonomy.V2_BOOK_LAYOUT (a proposal until the owner gives one; not from page_plan@0.2). Nothing is invented: an empty dedication gives no dedication line, and one of the two parts ('Voor …' or 'van …') may be empty, also in a confirmed questionnaire.")
r("E-BOOK.txt", "The five things must be really on the plate according to the scene brief or be a fixed thing of the room;",
  "You ask for seven and take the first five that are right. Every thing says what = {kind, ref}: thing (a thing_id), figure (a figure_id), clothing (something that figure wears on that plate) or room (a fixed thing of that room, the line of rooms@0.1). The five are five different 'what' from at least three plates, and are really on the plate according to the scene brief or a fixed thing of the room;")
r("E-BOOK.txt", "When it does not work after one repeat: blocked book_check_failed with a message a human can act on.",
  "When it does not work after one repeat: blocked book_check_failed with a message a human can act on. After a human retry new questions are asked (ctx.sequence_base(), general point V; the same for the integral check of book_assemble).")
r("E-BOOK.txt", "6. AWAIT_STEP: review_package as in §2.3 plus §18.13, with human_checks[]",
  "6. AWAIT_STEP: review_package as in §2.3 plus §18.13 (human_checks[], portrait{}, objects[], route), with human_checks[]")

# ---------------------------------------------------------------- E-FB
r("E-FB.txt", "5. reference_changes[{ref_key, comment, corrections[]}] for the route portrait. You change NO status of a reference: the request stands in the revision plan, you make the step ref:<KEY> stale, E-REF makes a new version that waits for a human before any plate is painted.",
  "5. reference_changes[{ref_key, about, comment, corrections[{slot, text}]}] for the route portrait. You change NO status of a reference: the request stands in the revision plan. about = image: you make the step ref:<KEY> stale, E-REF makes a new version that waits for a human before any plate is painted. about = clothes (the clothes of somebody in the whole book): you make storyboard stale, it thinks up the clothes again and the portrait and the plates follow by themselves. about = looks (hair, skin or glasses as they are in the questionnaire): nothing is repainted; the step ends waiting_input with clarification_needed and says that this needs a corrected questionnaire. In doubt between image and clothes: ask nothing, choose image, and say so.")

# ---------------------------------------------------------------- kaarten en aanvallen
M = "maak.py"
r(M, "- must_avoid reaches avoid and rejection_criteria literally, with its fact_id; an ambiguous wish without a confirmed reading reaches nothing.",
  "- must_avoid reaches avoid and rejection_criteria literally, with its fact_id; an ambiguous wish without a confirmed reading reaches nothing. exclusions[] of the analysis arrives unchanged, in the same order, with the same words.")
r(M, "a baby before the birth, rooms that cannot, a forbidden phrase,",
  "a baby before the birth, a baby that sleeps on a plate without the cot, rooms that cannot, a forbidden phrase,")
r(M, "- Resume after a crash between write and check, between the readings, and after the last reading: no question is asked twice, no version is saved twice.",
  "- Resume after a crash between write and check, between the readings, and after the last reading: no question is asked twice, no version is saved twice. A human 'retry' after editorial_not_passed really asks the writer again (search the ledger for a new key); a retry after a network failure does not pay again for what was already paid.\n"
  "- Accepted findings and false alarms: the step finishes with that version without one call; a blocker (H1-H5, N1-N3) can only be waived as a false alarm; a finding of an older version with the same words is not waived by accident.")
r(M, "- Live without a released master, without a released room plate, with a room plate whose file is damaged: blocked master_missing before any paid call, with the exact names; the paper plate is always available.",
  "- Live without a released master (each of the three), without a released room plate, with a room plate whose file is damaged, whose left side is not empty or whose paper has another colour: blocked master_missing before any paid call, with the exact names and the reason; the paper plate is always available. An old configuration without style_master_close still works.")
r(M, "change_refs repaints only that object and after it the portrait; three attempts per window.",
  "change_refs repaints only that object and after it the portrait; three attempts per window. The same note twice gives two new portraits; an approval of a portrait whose clothes or toy changed afterwards does not count any more.")
r(M, "- A stale manifest (room plate replaced, zones changed) costs no paid call and sends only that scope back.",
  "- A stale manifest costs no paid call: another or a retired room plate goes back to references '', only another mask goes back to prompt_compile of that scope; follow both through the real runner until the plate is painted again, without a loop.\n"
  "- The same mistake twice in a row: the correction stands once in the request, times counts to 2, the picture is a new one with a new sequence. An answer that is no usable picture: the next attempt in the same run, no more than three, and the message says that the service gave no usable picture.")
r(M, "twice the same thing, five things from one plate: all refused;",
  "twice the same thing (also with other words), five things from one or two plates, clothing that somebody does not wear on that plate: all refused;")
r(M, "- system comments (the room, the style, the way of working) change nothing in this book and say so to the human.",
  "- system comments (the room, the style, the way of working) change nothing in this book and say so to the human.\n"
  "- Three comments that look alike: 'papa's shirt must be blue in the whole book' (starts at storyboard, all plates again), 'papa has black hair' (needs a corrected questionnaire, nothing is painted), 'papa's face on the portrait is crooked' (only the portrait, and then what follows from it). Count the pictures of each.")

r(M, "`::test_avoid_goes_to_rejection_criteria`,", "`::test_avoid_goes_to_rejection_criteria`, `::test_exclusions_passed_on_unchanged`,")
r(M, "`::test_plates_fixed_by_choose_views`, `::test_available_plates_not_in_inputs`,",
  "`::test_plates_fixed_by_choose_views`, `::test_sleeping_baby_needs_the_cot`, `::test_available_plates_not_in_inputs`,")
r(M, "`::test_resume_asks_nothing_twice`, `::test_mock_text_passes_the_real_checks`",
  "`::test_resume_asks_nothing_twice`, `::test_retry_asks_again`, `::test_waived_findings_finish_without_a_call`, `::test_mock_text_passes_the_real_checks`")
r(M, "`::test_live_without_master_or_plate_blocks_before_paid_call`, `::test_mock_stand_ins_never_carry_a_master_name`,",
  "`::test_live_without_master_or_plate_blocks_before_paid_call`, `::test_bad_room_plate_stops_before_paying`, `::test_mock_stand_ins_never_carry_a_master_name`,")
r(M, "`::test_change_starts_new_window_with_english_instruction`,",
  "`::test_change_starts_new_window_with_english_instruction`, `::test_same_note_twice_gives_new_portrait`, `::test_old_approval_does_not_count_after_new_outfit`, `::test_every_attempt_has_a_report`,")
r(M, "`::test_old_manifest_is_stale_without_a_call`,", "`::test_old_manifest_is_stale_without_a_call`, `::test_other_mask_goes_to_prompt_compile`,")
r(M, "`::test_attempt_limit_blocks`, `::test_no_second_reading_after_critical_code_finding`, `::test_resume_after_call_import_and_results`,",
  "`::test_attempt_limit_blocks`, `::test_same_correction_twice_gives_new_attempt`, `::test_unusable_answer_tries_again_in_same_run`, `::test_no_second_reading_after_critical_code_finding`, `::test_resume_after_call_import_and_results`, `::test_resume_uses_existing_report`,")
r(M, "`test_back_pages.py::test_things_are_on_the_plate`,", "`test_back_pages.py::test_things_are_on_the_plate`, `::test_five_different_things_from_three_plates`, `::test_retry_asks_again`,")
r(M, "`::test_portrait_route_repaints_after_human_approval`,",
  "`::test_portrait_route_repaints_after_human_approval`, `::test_clothes_for_the_whole_book_start_at_storyboard`, `::test_looks_need_a_better_questionnaire`,")

print(len(teksten), "bestanden,", len(fouten), "fout")
print("\n".join(fouten))
if SCHRIJF and not fouten:
    for naam, tekst in teksten.items():
        (HIER / naam).write_text(tekst, encoding="utf-8")
    print("geschreven")
