# Reader's report: the build orders of round 6

Read against `docs/STANDAARD-V2.md` and the design at HEAD 5df2ae1. That commit changed note 11 of E-BOOK, note 4 of E-REF
and their cards; I read those again. All quotes below were checked literally against that version. The build of round 5 has
not started, so the sentences for O1, E-VIS1 and E-VQA can still go into their round-5 orders.

"§" = `docs/ONTWERP-PRODUCTIE-ENGINE.md`; "E-ART 9" = note 9 for that package in `bouw/rondes/r6/extra-E-ART.txt` ("r5" = the
same in `bouw/rondes/r5`); "general V" = a general note in every r6 `extra-*.txt`.

11 serious, 7 medium, 9 small. The serious ones each end in a dead end for a human, in paid work for nothing, or in a
human's decision that is undone.

## A. Serious

### 1. A comment that changes nothing ends the production in a fault (E-FB, O1)

1. Where: `attacks-E-FB.txt`: "system comments (the room, the style, the way of working) change nothing in this book and say so
   to the human."
2. Against: §6.1 point 5.6: "Geen handler, geen aanroep, de afhankelijke stappen blijven zoals ze zijn"; §6.1 point 6: "Geen
   uitvoerbare stap en geen overgang → `blocked` `internal_error`"; §6.2, input of `await_review`: "nieuwste `book_qa_report` en
   de review-export (id, fingerprint)".
3. Goes wrong: a review with only "de bank hoort groen" makes nothing stale, so nothing is runnable: `blocked internal_error`.
   No step is blocked, so `retry` has nothing to put back; only cancel is left. The same when a comment leads to exactly the
   same book, when `choose_cover` names the cover already in the book, and with `resume_job` without a change. The unchecked
   O1 draft solves this (`NEVER_REUSED`, `_review_to_offer_again` in `bouw/rondes/r5/half-werk/O1.patch`), but no order, test or
   design line asks for it and §6.1 says the opposite, so a careful builder or checker takes it out.
4. Replace by:
   - §6.1 point 5.6, add: "Twee stappen worden nooit hergebruikt: `await_review` en `release`. Hun werk is de overgang van de
     productie, niet hun uitvoer."
   - §6.1 point 6, first sentence: "Geen uitvoerbare stap en geen overgang. Zijn alle stappen `succeeded` of `skipped`, dan is
     er niets veranderd: de runner zet `await_review` één keer op `stale` ('Geen wijziging gevonden: het boek gaat opnieuw ter
     beoordeling.') en de productie wacht weer op een mens, met dezelfde fingerprint. Anders → `blocked` `internal_error` ('geen
     uitvoerbare stap'); dat kan alleen bij een fout in de pijplijn."
   - r5 O1, new note 17: "await_review and release are never reused by fingerprint, and when every step has succeeded and
     nothing is runnable the book is offered again once (design §6.1 points 5.6 and 6; the draft already does this, keep it).
     Tests: test_orchestrator_runner.py::test_nothing_changed_offers_the_book_again (a comment that changes nothing, resume_job
     without a change, choose_cover with the same cover), ::test_await_review_is_never_reused."
   - E-FB 3, add: "A review with only comments of class 'system' makes nothing stale: the same book goes back to the human
     with the same fingerprint, and the message says which comments were kept as a proposal and that this book does not
     change. Test: test_feedback.py::test_only_system_comments_go_back_to_review."

### 2. A picture that a human accepted is painted again after all (E-ART, E-VIS1)

1. Where: E-ART 9: "accept_findings of a human lets the step choose the rejected attempt again without a call and without new
   results."; E-ART 10: "The step first looks at the image_qa_reports that exist for this manifest since the last human
   decision".
2. Against: §6.2 (Correcties) counts automatic corrections "alleen zolang hun `brief_sha256` gelijk is aan de huidige brief van
   X", with no exception for what a human accepted; §6.1 point 4: "voor elke `succeeded` stap `inputs()` en `input_fingerprint`
   opnieuw; anders dan `production_steps.input_fingerprint` → `mark_stale`"; §18.7: "een andere titel of een andere formulering
   verandert geen enkele beeldopdracht. Het beeld blijft dan staan".
3. Goes wrong: the report of the third, refused attempt holds corrections of its own. After `accept_findings` the runner
   revalidates, finds new input for `prompt_compile X` and makes a new manifest before `scene_art X` runs.
   - The accepted picture was made with the older manifest, without those corrections. `can_keep` compares with that one
     (§5.4), so the first new wording paints the accepted picture again, for money.
   - The instruction that belongs to a false alarm stays in every later request for that plate.
   - There is no report "for this manifest" any more, so a builder who does note 10 before note 9 pays for a new picture at
     once. A step test with one manifest shows none of this.
   - For `comparative_qa` it is worse: the `send_back` of the accepted report makes exactly the accepted plates stale.
4. Replace by:
   - §6.2 Correcties, after (2): "(3) Een correctie bij een bevinding die een mens aanvaardde of vals alarm noemde (`qa_labels`,
     via `result_ids`), telt niet mee. Zo verandert `accept_findings` de beeldopdracht niet, en houdt een latere nieuwe
     formulering het aanvaarde beeld."
   - r5 E-VIS1 13, add: "A correction that belongs to a finding a human accepted or called a false alarm does not count
     (labels, through result_ids of the report). Test: test_promptcompiler.py::test_waived_finding_gives_no_correction."
   - E-ART 9, add: "This comes before point 10 and does not look at the manifest: the decision names the attempt. Test with
     the real runner: three refused attempts, accept_findings, then a new wording: no new picture
     (test_illustration.py::test_accepted_picture_stays_through_the_real_runner). The same for comparative_qa: after
     accept_findings no plate is painted again."

### 3. The comparison of the whole book: all pictures side by side, or groups of four? (E-ART)

1. Where: E-ART 7: "eight plates, the cover and the portrait side by side (VS09), one reading, 'unknown' is no; groups and rounds
   as in §6.2 (max_comparative_rounds)"; card and §18.18: `::test_comparative_groups_of_four_overlap_one`.
2. Against: Standaard V2 part 7, gate 5: "AI, alle platen naast elkaar"; §18.9: "legt de acht platen, de kaft en het portret naast
   elkaar (VS09)". §6.2 says nothing about groups; only the older §10.6 ("groepen van vier, overlap één") and spec 03 do.
3. Goes wrong: two readings. (i) One question with all ten pictures. (ii) Several questions with four pictures each: plates 1
   and 8 then never lie side by side, and a toy that changes colour between them is not seen, while §18.18 lists this very
   test as the guard of "alle platen naast elkaar". In (ii) it is also open in which group the portrait is and whether a last
   question with everything follows.
4. Replace by: E-ART 7: "one question with all ten pictures, scaled down; no groups (ten pictures fit in one question, spec 04
   §3.5); groups[] in the report holds that one list; rounds as in §6.2 (max_comparative_rounds)". Card, §10.6 and §18.18:
   `test_illustration.py::test_comparative_all_ten_pictures_in_one_question`. Spec 03 §9.4 does allow groups, because one large
   question may be read less well. If the lead prefers that: write in §18.9 that the portrait is in every group and that one
   last question with all ten pictures follows.

### 4. `comparative_qa` can stand still for ever, and its question is not ready (E-ART, E-VQA, E-BOOK, O1)

1. Where: E-ART 7: "It sends back only the scenes it names, with corrections[], never the portrait: a doubt about the portrait
   itself is a finding for a human."; §6.2: "de eigen rapporten van deze productie sinds de laatste uitgevoerde `await_review`; na
   `max_comparative_rounds` met nog een blokkerende bevinding: `visual_qa_not_passed`"; §18.14: "ook het portret; besluiten
   `retry` over deze stap".
2. Against: §6.8: "Elk besluit opent voor die stap een nieuw venster van de tellers (§6.2)."; §5.6: "`false_positive` en `accepted`
   bij een uitkomst van een stap zijn invoer van die stap"; §18.10: "VS09 (hele boek), VS10 (na een correctie is niets anders
   stukgegaan, code) en QA-NEW01, 02, 04 en 05 blijven zoals ze zijn"; r5 E-VQA 2: "applies_to (scene, cover, portrait, object)".
3. Goes wrong:
   - Counted as §6.2 says, the rounds are still at the maximum of 2 after a `retry`: it blocks again and sends nothing back.
   - `accept_findings` is described only for `scene_art`; the comparison would ask again and block again.
   - A finding or an 'unknown' that names no plate, or only the portrait, has nothing to send back. Go on, repeat or block?
     Not said.
   - r5 O1 6 says "for a picture it writes ONE human review 'approved'", but one comparison refuses several pictures
     (`attacks-E-ART.txt`: "a comparative reject reopens it"). The others stay refused and stop the released book.
   - VS09 "blijft zoals ze is": in the draft standard that is one question at level `integral`, severity critical (a human can
     then only call it a false alarm), without a fixed English sentence for the correction. visual_checks@1.2 may not
     change after round 5 (general C). So E-ART has no question for its level and nothing to put in corrections[], and
     E-BOOK's integral check ("the integral check runs", E-BOOK 5) asks the same thing a second time.
4. Replace by:
   - §6.2: "… sinds de laatste uitgevoerde `await_review` of het laatste besluit van een mens over deze stap, wat later is; …"
   - §18.14 `comparative_qa`: "ook het portret; de labels `false_positive`/`accepted` bij uitkomsten van deze stap en het laatste
     besluit van een mens over deze stap"
   - E-ART 7, add: "After accept_findings this step first judges its own last report again, without a call; when every blocking
     finding is waived it succeeds. After retry the rounds start again. A blocking finding (or 'unknown') that names no plate,
     or only the portrait, sends nothing back: the step ends blocked visual_qa_not_passed at once and the message names the
     ways out (accept it and, if needed, ask for another portrait at the review; or try again). Tests:
     test_illustration.py::test_comparative_accept_finishes_without_a_call, ::test_comparative_retry_starts_new_rounds,
     ::test_comparative_finding_without_a_plate_waits_for_a_human."
   - r5 O1 6: "for pictures it writes one human review 'approved' for EVERY picture the accepted findings are about"
   - r5 E-VQA 2, add: "Two questions about several pictures are in the file too, under their own key. VS09 for the comparison
     (task comparative_qa, asked by E-ART): severity reject, slot P07, one fixed English sentence, and per finding the plates it
     is about. And the question of the whole-book check (task integral_qa, asked by E-BOOK): about the printed book as a whole,
     not the family again. vision_checks keeps its four targets." In §18.10 take VS09 out of "blijven zoals ze zijn".

### 5. An accepted object can never be chosen (E-REF; seen in the code)

1. Where: E-REF 5: "An OBJECT becomes provisional after a passing check and rejected after a failing one."; "After three failed
   attempts: blocked visual_qa_not_passed; accept_findings lets the step choose that attempt without a call".
2. Against: `src/kinderboek/core/taxonomy.py`, `REFERENCE_TRANSITIONS`: `"rejected": ()`; `core/references.py`, `add_reference`: "het
   komt niet terug als referentie, ook niet onder een andere sleutel of als kopie."
3. Goes wrong: a rejected reference and its file are refused for ever. The human accepts, the step cannot choose the attempt:
   `internal_error`, or still blocked. No test in the card covers it.
4. Replace by:
   - E-REF 5: "An OBJECT becomes provisional after a passing check. After a failing one it stays candidate: its review and
     findings say that it failed. Only when a later version is provisional does the engine reject the failed ones, with the
     reason. (core refuses a rejected reference and its file for ever; otherwise accept_findings could never choose that
     attempt.) Only a provisional or approved object is an example; current_references also returns a candidate. Test:
     test_reference_engine.py::test_accepted_object_becomes_provisional_without_a_call."
   - §18.8, instead of "Een voorwerp krijgt wel `provisional` of `rejected` van de engine.": "Een voorwerp wordt `provisional` na
     een geslaagde controle; een mislukte poging blijft `candidate` tot een latere versie is geslaagd en wordt dan `rejected`."

### 6. When a new correction of a human replaces an earlier one is written nowhere (E-FB)

1. Where: `attacks-E-FB.txt`: "A second round of comments replaces the earlier correction for the same plate where the design says
   so and leaves the others"; card: `::test_replaces_previous_correction`.
2. Against: the design never says so. §6.2 has only: "een correctie met `replaces_previous` vervangt de eerdere correcties van een
   mens voor X"; r5 E-VIS1 13: "a correction of a human stays until it is replaced".
3. Goes wrong: two readings. If a second comment on the same plate always replaces, the first is lost, because every attempt
   starts on the clean room plate (round 1 'papa lacht', round 2 'de bal is rood': papa no longer laughs). And the same comment
   twice then gives an equal manifest (`times` stays 1), so no new picture, against §18.18: "vraagt een mens iets opnieuw, dan
   komt er echt iets nieuws". That row names "lead, E-REF, E-ART, E-STORY2", not E-FB.
4. Replace by:
   - E-FB, new note 11: "replaces_previous is true only when the new comment takes back or contradicts an earlier comment of a
     human on the same plate; in doubt false, because every attempt starts on the clean room plate and what is replaced is
     gone. A correction with the same slot and text as one that already counts never replaces: then times becomes 2 and a new
     picture really comes (§18.7). Tests: test_feedback.py::test_second_comment_keeps_the_first,
     ::test_same_comment_twice_gives_new_picture."
   - §6.2, after the quoted sentence: "Dat is alleen zo als de nieuwe opmerking een eerdere terugneemt of tegenspreekt; bij
     twijfel niet." §18.18, that row: add E-FB and the last test.

### 7. `book_assemble` blocked: `retry` is the only decision and it changes nothing (E-ART, E-BOOK)

1. Where: `attacks-E-BOOK.txt`: "a plate rejected by a human in the Lab, a portrait that is no longer approved, changed_outside not 0:
   the assembly stops and names the page and the way out"; E-BOOK 3: "the same for the integral check of book_assemble".
2. Against: §6.8 allows `accept_findings` only at "`blocked` `editorial_not_passed` of `visual_qa_not_passed`"; the inputs of
   `scene_art X` (§6.2, §18.14) hold no refusal that a human gave in the Lab, while the portrait does have "de status van het
   portret zelf".
3. Goes wrong: (a) After a refusal in the Lab no step paints the plate again, and `retry` finds the same refused plate. The
   only way out, choosing or approving a picture by hand in the Lab, is described nowhere. (b) It is not said whether a
   finding of the viewer in the integral check blocks. If it does, a false alarm that the viewer repeats can never be
   accepted: an endless loop.
4. Replace by:
   - §18.14 `scene_art X`, add: "; de afkeurende beoordelingen van een mens bij beelden van X (id en oordeel; niet de status van het
     beeld, want die zet de stap zelf)".
   - E-ART, new note 13: "A chosen picture that a human refuses in the Lab makes this step run again: a new attempt on the
     clean plate. A report whose picture a human refused afterwards no longer counts in point 10, otherwise the refused
     picture is chosen again. Test: test_illustration.py::test_plate_refused_in_the_lab_is_painted_again."
   - E-BOOK 5, add: "What code finds here blocks (book_check_failed). What the viewer of the integral check finds, 'unknown'
     too, never blocks: it goes with its page to open_findings and to review_package.findings, because a human looks at the
     whole book right after and cannot accept a finding at book_check_failed (§6.8). Gate 5 of Standaard V2 is comparative_qa,
     and that one does block."

### 8. An answer the step cannot use comes back unchanged, also after a human `retry` (general K and V; E-STORY2, E-REF, E-BOOK, E-FB)

1. Where: general K: "An answer that is not usable is a failed attempt within failed_output_attempts"; §18.5: "maakt het antwoord
   onbruikbaar (`reading_problems`): dezelfde vraag nog eens, binnen `failed_output_attempts`".
2. Against: §6.3 point 3: the same question with the same number gives "het antwoord uit het grootboek"; §6.3 point 1: "Een `retry` na
   een storing telt niet mee"; §3.1: "`provider_needs_human` (`stop_and_ask_human`, `permanent`, mislukte uitvoer na de grens)".
3. Goes wrong: an answer that follows the JSON schema but holds, for example, a quotation that is not in the text is
   'succeeded' for the ledger. Asking 'dezelfde vraag nog eens' under the same number gives the same answer three times.
   When the step then ends `provider_needs_human` (the reason §3.1 names) or `internal_error`, `sequence_base()` does not move,
   and a human who chooses 'opnieuw proberen' gets the same answers again. ScriptedGateway has no ledger, so step tests do
   not show it.
4. Replace by, at the end of general V: "An answer that follows the schema but fails the check of your own step is 'succeeded'
   in the ledger: every repeat gets its own next number under 100. If it still fails after failed_output_attempts, end
   blocked with a reason that counts as refused content: editorial_not_passed (text), visual_qa_not_passed (a request for a
   picture), book_check_failed (the rest); never provider_needs_human or internal_error, because then a human 'retry' gets the
   same answers again. Test it with the real gateway."

### 9. One comment that a model reads as 'looks' stops the whole review, and the human cannot correct it (E-FB)

1. Where: E-FB 5: "the step ends waiting_input with clarification_needed and says that this needs a corrected questionnaire."
2. Against: E-FB 2: "Every comment of a human gets a class and a route; nothing disappears."; §6.8: "Een vraag aan de ouder
   (`clarification_needed`) wordt beantwoord met een nieuwe intakeversie, niet hier"; §6.2 reads only the plans of this
   production.
3. Goes wrong: a model chooses the class. If it is wrong ('papa's haar valt hier voor zijn oog'), the human cannot say so; only
   cancel or a new questionnaire is left. If it is right, the other comments of the same review are not read by the new
   production: they are lost.
4. Replace by:
   - E-FB 5: "about = looks (…): nothing is repainted. The step ends waiting_input with reason brief_open_decision and one
     question (the shape of §18.4): is this really wrong in the questionnaire? Yes = a corrected questionnaire, which replaces
     this production (§6.8); the message lists the other comments literally, because a new production does not read them. The
     answer 'not_meant' (resolve_open_decision) lets the step run again: it carries out all comments and treats this one as
     about = image. test_looks_need_a_better_questionnaire covers both ways."
   - §18.12, instead of "dan eindigt de stap `waiting_input` met `clarification_needed`": "dan eindigt de stap `waiting_input` met
     `brief_open_decision` en de vraag of dat echt de bedoeling is". §18.14 `feedback review:N`, add: "; besluiten
     `resolve_open_decision` over deze stap".

### 10. "Refused" for an answer to a question that does not exist (E-BRIEF)

1. Where: E-BRIEF 5: "An answer to a question that does not exist is refused by the step with a clear message."; also §18.4 ("weigert
   de stap met een duidelijke melding") and `::test_answer_to_unknown_question_refused`.
2. Against: r5 O1 10: "core stores the answers as given"; §6.1 point 5.8: "een andere `Exception` → `status='failed'`"; §6.8 does not
   allow `resolve_open_decision` at `internal_error`.
3. Goes wrong: two readings. If 'refuse' is an exception, the decision, which never changes, is read again in every run:
   `internal_error` for ever. If it means ignore, the step simply asks again.
4. Replace by, in E-BRIEF 5: "An answer to a question or with an option that does not exist changes nothing: the step names it
   in its message and waits again for the open questions, never with an exception. Per question the newest valid answer
   counts. Test: first a wrong key, then the right one: the brief finishes." §18.4: "een antwoord op een vraag die er niet is,
   verandert niets: de stap noemt het in de melding en vraagt opnieuw; per vraag telt het laatste geldige antwoord".

### 11. A comment about the dedication or the colophon has no field and no maker (E-FB, E-BOOK)

1. Where: E-FB 4: "layout_changes[] has part search, talk, colophon, dedication or ''"; "question 18 belongs to the parent; a human may
   correct it, the reason is stored."; §18.13: "`layout_changes[{part, comment}]`".
2. Against: E-BOOK 9 handles only "A comment of a human about the search or talk page"; §18.11 takes the dedication from "vraag 18,
   door code" and the colophon from "de tekst uit `taxonomy.V2_BOOK_LAYOUT`".
3. Goes wrong: `layout` runs again and makes exactly the same page; the human gets the same book back, as often as he asks. For
   part '' nobody says what may change at all: Standaard V2 fixes letters, sizes and page order.
4. Replace by:
   - §18.13 and E-FB 4: "`layout_changes[{part, comment, text}]`; `text` only for dedication and colophon: the new words, literally
     as the human put them between quotation marks. Without such words nothing becomes stale and the message asks for the
     literal text. A comment with part '' about letters, sizes or the order of pages is of class system."
   - E-BOOK 9, add: "For dedication and colophon you print layout_changes.text literally, in this book only; the newest counts;
     the questionnaire does not change."

## B. Medium

### 12. A crash after the report costs a second paid portrait or object (E-REF)

1. Where: `attacks-E-REF.txt`: "No double import: interrupt after the call, after the import and after the results; run again: one picture
   per call."; E-REF 1: "together with §18.9 points 1 to 3".
2. Against: §18.9 point 8: "Zo kost een onderbreking nooit een tweede beeld". Only E-ART gets that point (E-ART 10).
3. Goes wrong: once the `image_qa_report` exists, the number of the next picture is one higher (general V). A crash between the
   report and the end of the run therefore buys a new picture, also when the last one had passed.
4. Replace by, in E-REF 5: "A resume first looks at the image_qa_reports of this scope with the same plan_sha256 since the last human
   decision or change request: one that passed = that version is used; failed ones count as attempts already made. Test:
   test_reference_engine.py::test_resume_uses_existing_report." In the attack: "… after the results and after the report".

### 13. Which differences keep the picture? (E-ART, E-VIS1)

1. Where: E-ART 5: "the manifest differs only in spread_sha256. Then the picture stays".
2. Against: §5.4: the manifest also holds `word_count` and, in `references[…]`, the previous plate, and keeps a picture only "met gelijke
   referenties"; §18.7: "een andere titel of een andere formulering verandert geen enkele beeldopdracht. Het beeld blijft dan
   staan".
3. Goes wrong: a new wording also changes `word_count`; and if plate 3 was painted again earlier, the first new wording on plate 4
   gives a manifest with another previous plate: a needless paid picture. The cover: `cover_brief` holds the title (§18.6), so a
   new title changes `brief_sha256`, the automatic corrections lapse (§18.13), and a cover that needed two attempts is painted
   again without the correction it needed.
4. Replace by: E-ART 5: "the picture stays when slots, plate, style, template, model, corrections and references are equal; spread{},
   scene_brief_sha256 and PREVIOUS_SPREAD may differ", and extend test_new_wording_keeps_the_picture_and_asks_again with a
   previous plate that was painted again in between. §18.13, last paragraph, add: "Bij de kaft telt de brief daarvoor zonder
   `title` en `subtitle`: een nieuwe titel laat geen correctie vervallen en geeft geen nieuwe kaft." Test:
   test_promptcompiler.py::test_new_title_keeps_cover_corrections.

### 14. "Only the mask differs" cannot get out (E-ART, E-VIS1)

1. Where: E-ART 2: "Only the mask differs: stale for prompt_compile of that scope"; `::test_other_mask_goes_to_prompt_compile`.
2. Against: §18.14 `prompt_compile X`: the inputs hold no mask; general W: "nothing more (…) and nothing less".
3. Goes wrong: with the same brief, rooms and size `prompt_compile X` has the same fingerprint and is reused; the old manifest
   stays, and the production ends without a runnable step. The note itself asks to prove the opposite.
4. Replace by: §18.14 `prompt_compile X`, add: "; de sha256 van het masker (`build_mask(used_zones(…), maat)`)", and the same in r5
   E-VIS1 9. (Or call it a code fault: blocked internal_error with both hashes, and drop the test.)

### 15. E-FB must test with steps that do not exist in its branch

1. Where: E-FB 9: "test every route with a complete mock production and count which steps really ran again and how many pictures were
   made"; attack: "The full loop with real steps".
2. Against: `r6/stand-concept.txt`: "A neighbour of this round does not exist in your branch: fake it in your tests only".
3. Goes wrong: a complete mock production needs E-BRIEF, E-STORY2, E-REF, E-ART and E-BOOK, all built at the same time. The table the
   lead wants then comes from fakes, or not at all, and `r6/integratie.txt` does not ask for it either.
4. Replace by: E-FB 9: "in your branch test every route with the real runner and small fake steps with the real scopes and the inputs
   of §6.2/§18.14, and count which handlers ran again". `r6/integratie.txt` point 1, add: "e. For every feedback route: which
   steps ran again and how many pictures were made, next to the table of E-FB."

### 16. Question 6 refuses every plate if it is built as written (E-ART)

1. Where: E-ART 8: "the locked text of the page, the room plate, the masters, the portrait and the objects, all with status approved".
2. Against: masters and room plates never have that status, theirs is `released` (§3.6, §17.5); in mock a room is the stand-in
   `MOCK-<plate_key>` (§17.6), which nobody approves; §18.10 says only "wat nu geldt".
3. Goes wrong: question 6 is `critical`. Built literally no plate ever passes; otherwise every builder makes up his own rule.
4. Replace by: "all in the version that counts now: the room plate and the masters released (in mock the stand-ins that
   reference_plan names), the portrait and the objects approved by a human".

### 17. An older cover choice hides the new cover (E-BOOK)

1. Where: §18.11: "het besluit van een mens, anders het voorstel van `scene_art cover`".
2. Against: §5.9: the route `cover_image` makes a new cover after a comment.
3. Goes wrong: the human once chose cover A and later asks for another cover; cover B is painted and paid, but A stays in the book.
   Also `revision_plan.cover_choice` (route `cover_choice`) is named in none of E-BOOK's notes.
4. Replace by: "het laatste besluit van een mens (`choose_cover` of `revision_plan.cover_choice`), zolang er daarna geen nieuwe kaft is
   gemaakt na een opmerking (`cover_image`); anders het voorstel van `scene_art cover`". Test:
   test_bookflow.py::test_new_cover_after_comment_replaces_older_choice.

### 18. After a refusal by a service nobody can change the question (O1, E-ART). Unsure whether this is meant

1. Where: §6.8, `retry`: "geweigerd bij `provider_rejected` ("een geweigerde vraag wordt nooit opnieuw gestuurd; pas de invoer aan of
   stop")"; r5 O1 11: "A retry after a refusal of the provider stays refused."
2. Against: the same sentence says "pas de invoer aan", but `brief_change` and `note`, the only ways to do that, belong to `retry`.
3. Goes wrong: an image service that refuses one plate (a child in pyjamas, a baby in a cot) ends the whole book: cancel or another
   questionnaire.
4. Replace by: "bij `provider_rejected` alleen met een wijziging: `data.brief_change` (een plaat) of `data.note` (`story_concept`,
   `manuscript`, `storyboard`, `layout`); precies dezelfde vraag blijft geweigerd (gateway en database)". Or, if it is meant: let
   the message say "stop, of dien een andere vragenlijst in".

## C. Small

- E-REF 4 "purpose and sequence from the caller": `paint_image` in §4.9 has no argument for the purpose. Write "purpose =
  request.task, sequence from the caller".
- E-STORY2 9 names only "the note of a 'retry' decision". Add: "and the note with answers.choice = 'revise' after a theme doubt
  (§6.8)", and say whether text comments of an earlier review that were already carried out go along again (proposal: no, only
  those since the last lock).
- `accept_findings` at `story_concept`: §6.8 allows it at `editorial_not_passed`, but that step has no `qa_results` to accept, and
  §18.14 gives it only `retry` decisions. The same block comes back. Let O1 refuse it there with a message that names 'retry' with
  a note.
- E-BOOK 6: add "manuscript_lock.waived[] goes into accepted_findings, with name and reason, also an accepted theme doubt".
- General S, "the only exceptions are written in chapter 18: the similarity with earlier books": there is a second one, question 1
  under 150 ppi (§18.10, §18.17 point 14). Name both, or somebody 'repairs' it.
- `attacks-E-BOOK.txt`, "a position on a person's face" must be refused: no data or rule about faces exists (§18.11 point 3 knows only the
  painted areas and fixed spots). Take it out, or add to the question search_places: "answer fail when the place is a face".
- E-FB 7, label 'missed': not in the inputs of `feedback review:N` (§18.14), and never read when the book is approved at once. Add "de
  labels `missed` van deze productie" there, and let LAB (round 7) call improvements.propose when the label is given.
- `revision_plan`: §2.3 gives it basis `deterministic`, but it now holds model text (image_note), so its basis is that of its weakest
  part (general J). Its function has no ctx and `feedback_analysis.items` has no place for the English text: add to §18.13
  "`feedback_analysis.items[]` ook met `corrections[{slot, text}]`, `about` en `part`".
- `E-STORY2.json`: "§17.4 (`choose_views`)" must be "§17.6 (`choose_views`)".

## Looked at and found right

Every test of §18.18 that belongs to a round-6 package is in the right card. These ways back really have other inputs: a room plate
that was replaced or retired → `references ''`; other clothes → storyboard → portrait → plates; objects → portrait; `retry` on a plate
(the corrections of the last attempt and a new picture number); `retry` with `brief_change`; a comment on the search or talk page.
`feedback review:N` becoming stale after a new `await_review` is harmless, because its inputs are pinned.

## Not checked

- No code and no tests were run. The findings rest on the texts; 5 also on the code in the trial merge of round 5a (not approved yet),
  and 1 and 4 also on the unchecked drafts of O1 and E-VQA.
- Only searched, not read through: design chapters 7, 8 and 10-16, §4.5-4.8 and §4.10-4.12 outside the quoted places, specs 01-04, and
  the orders of round 7.
- Whether the texts for the models (writer, readers, viewer) will work well: that does not exist yet.
