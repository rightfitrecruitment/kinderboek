# Round 7: faults in the build orders (independent reader, 26-12-2026)

Read at commit 8830d1f; the cards, notes and attack lists of round 7 have not changed since 1edca24. "Proved" = I ran it (read only) against the
merged round-5a code or the unpacked packages. "Read" = both texts laid side by side. Nothing in the repository was changed.
Rounds 5 and 6 are not built yet, so a change in design §4 or in an order of round 5 still costs one line now.

Must be solved before the start: 1 to 6 (build fails or wrong result), 7 to 9 (money), 10 to 14.

## A. Main faults, most serious first

### 1. SV2 cannot pass tests/test_layers.py (proved)
- Where: SV2.json, acceptance: "`test_layers.py` ongewijzigd groen en een nieuw proces laadt geen van de drie pakketten";
  the file is in nobody's files_owned. extra-SV2 note 3: "they are imported ONLY inside the function that makes a real client".
- Contradicts: tests/test_layers.py l.66-68: "alleen lui, en alleen in deze drie modules van services",
  `PROVIDER_SDKS = ("anthropic", "google.genai", "httpx2")`, `SDK_MODULES = frozenset({"kinderboek.services.claude",
  "kinderboek.services.google_image", "kinderboek.services.classify"})`. Design §1.2 does allow it: "lazy `anthropic`,
  `google.genai`, `openai`, `httpx2` (alleen in `claude.py`, `google_image.py`, `openai_image.py`, `classify.py`)".
- Goes wrong: `import openai` in openai_image.py or classify.py is refused, also inside a function: "services mag openai niet
  gebruiken (§1.2, CLAUDE.md)". The builder may not touch the test (point B): red, or he evades the rule. `import pydantic`
  is refused too. Note 3 also forbids classify.py the import it needs for the exception classes.
- Replace:
  - SV2.json files_owned, add: "tests/test_layers.py (alleen: `openai` bij PROVIDER_SDKS, `kinderboek.services.openai_image`
    bij SDK_MODULES, de uitleg en de melding daarbij, en een goed en een fout voorbeeld)"
  - SV2.json acceptance: "`test_layers.py` groen met alleen die twee toevoegingen (§1.2 noemt ze al); een nieuw proces laadt
    geen van de pakketten `anthropic`, `google.genai`, `openai`, `httpx2` en `pydantic`."
  - note 3, second sentence: "They are ordinary dependencies, but our own code imports them only inside functions, never at
    module level (the function that makes a real client; in classify.py the functions that need the exception classes), and
    only in claude.py, google_image.py, openai_image.py and classify.py. Our own code never imports pydantic; it is in
    pyproject.toml only because the packages need it. tests/test_layers.py does not know openai yet: add 'openai' to
    PROVIDER_SDKS and 'kinderboek.services.openai_image' to SDK_MODULES, nothing else (design §1.2 already names both). A test
    proves in a fresh process that importing kinderboek.lab, kinderboek.engine, kinderboek.orchestrator and every module of
    kinderboek.services loads none of the five."

### 2. PROEF: the exam of the checker cannot go through judge_image as ordered (read)
- Where: extra-PROEF note 4: "Every item goes through judge_image (E-VQA) or the four readers and assemble_review [...] exactly
  like in a book"; "every item names in the data which questions do not count for it"; "The code checks that cannot hold for a
  small example (size, room, printed text) are reported apart and do not decide."
- Contradicts: §18.10 question 1 "onder 150 ppi critical (in een proefproductie een signaal)"; §18.9 point 5 "Zakt de plaat al op
  een `critical` van de code (maat, vlak, versies), dan volgt er geen betaalde lezing"; §18.10 "Kan een vraag die wél hoort niet
  gesteld worden (een voorbeeld ontbreekt), dan is dat een fout in de keten en stopt de stap"; §4.9 `judge_image(ctx, inp, *,
  story_text="", references=(), previous=None, attempt=1)`: no way to excuse a question.
- Goes wrong: the examples are 665 pixels wide, about 39 ppi. In live every item is critical and no reading follows; without a
  base, portrait or approved versions it is a ValidationError, also in mock. The items also lack what a book gives: the brief,
  the text of the plate, the family. The floor (-03) and the rug (-04) have no question of their own except 18, and 18 needs an
  earlier plate; -01 ("01 Uitgangspunt") is that plate. And the readers are three for a first version: §18.5 "Vanaf de tweede
  versie volgt [...] één aparte vraag (`followup_reading`)".
- Replace (before E-VQA starts):
  - design §4.9: `judge_image(ctx, inp, *, story_text="", references=(), previous=None, attempt=1, excused: Mapping[str, str] |
    None = None)`, comment: "excused: vraag -> Nederlandse reden, alleen voor de proef van de controleur (PROEF). Zo'n vraag wordt
    niet gemeten en niet gesteld, vraagt geen basis of voorbeeld, geeft geen bevinding en houdt de lezingen niet tegen"
  - extra-E-VQA note 5, add: "judge_image has one more argument, excused (question -> Dutch reason), only for the exam of the
    checker in round 7. An excused question, of the code or of the viewer, is not measured, not asked and needs no picture. No
    step of a book ever passes it: a test searches src/kinderboek/engine and orchestrator/runner.py for it."
    (E-VQA already being built? Then PROEF files_owned: "src/kinderboek/engine/visualqa.py (alleen het argument `excused`)".)
  - extra-PROEF note 4, second part, start: "Every picture goes through judge_image (E-VQA), every text through the three readers
    of a first version (facts_reading, fresh_reading, theme_test; followup_reading belongs to a later version) and
    assemble_review. Per picture the data also holds what a book would give: the brief of the plate (figures with words, outfit
    and adult; things; action; baby; plate), the text of the plate and the family. The questions that do not count go to
    judge_image as `excused` with their reason (question 1 for all: 39 ppi is critical in live and then no reading follows). -02,
    -03 and -04 get -01 ('Uitgangspunt') as the earlier plate in the same room: only then can question 18 find another floor or a
    moved rug. Per text the data holds the family with its answers, the brief and the analysis. The code checks are run
    separately with deterministic_checks and code_checks and reported apart."

### 3. T14 note 4 and PROEF note 4 say untrue things about the example texts (proved, with measure_story and by counting)
- Where: extra-T14 note 4: "The approved text Noah C passes the code checks; Noah A and B, which the owner rejected, do not all pass
  them". extra-PROEF note 4: "Noah A and B refused; Noah C, Sophie A and Mila version 2 pass". Test
  `test_scenarios_examples.py::test_approved_plates_code_checks`, while note 4 says "never call them approved".
- Contradicts: §18.5 "altijd precies 8 verhaalplaten met tekst", "Een recht teken dat er dan nog staat, is een blokkerende
  code-bevinding", "Verboden zinnen [...] ‘krijgt een idee’ [...] Blokkerend". Measured: Noah A, B and C all have 6 plates; a
  straight apostrophe in Noah C (auto's, plates 1 and 2) and Noah B (papa's, plate 6); Sophie A plate 3: "Ze krijgt een idee."
  Every plate of every example fits on the page. Mila version 2 is clean.
- Goes wrong: the test as described cannot pass; the builder bends the rule or touches the texts of the owner. In the exam two
  good texts end up as "wrongly refused" because of the code, not because of the readers.
- Replace:
  - extra-T14 note 4, first sentence: "The examples are older than the fixed form and are never retouched, not even an apostrophe.
    Measured: Noah A, B and C have 6 plates where manuscript_form@1.0 asks 8; a straight apostrophe in Noah C (auto's, plates 1
    and 2) and in Noah B (papa's, plate 6); no forbidden phrase in the three; every plate fits. So the code does NOT separate the
    approved text from the two rejected ones: only a reader can. Test exactly this list per text. Checks that need the
    questionnaire or the story card (names, who and what stands on a plate, excluded words) cannot be asked of these files: say so."
  - T14.json: `::test_approved_plates_code_checks` becomes `::test_homepage_plates_code_checks`
  - extra-PROEF note 4: "Noah A and B must be refused by the READERS; Noah C, Sophie A and Mila version 2 must pass the READERS. What
    the code says about these older texts is reported apart and does not decide (Noah C: 6 plates and straight apostrophes;
    Sophie A: 'krijgt een idee' on plate 3)."

### 4. KERN2 note 5: check_integrity would call ordinary books damaged (proved)
- Where: "a picture whose status differs from its last image.status_changed (or its start) is a problem in the list."
- Contradicts: core/images.py. Choosing another picture puts the old one back without a log line of its own (`_demote_selected`:
  `UPDATE images SET status = 'candidate'`; only `details["replaces_image_id"]` on the line of the NEW picture, at set_status and
  at an import as chosen). Archiving a chosen picture is only in `image.archived`, and moving one to another scene only in
  `image.updated` (details.status in both).
- Goes wrong: I played it with three pictures: choose the second, choose the third, archive the chosen one. All three would be
  reported; check_integrity is empty now. Every book in which a chosen plate or cover was ever replaced (each comment of a human on
  a plate) looks damaged, also after a back-up is restored.
- Replace: "The status a picture should have follows from ALL log lines, in order: image.imported (details.status);
  image.status_changed of this picture (details.new); image.status_changed or image.imported of another picture with
  details.replaces_image_id = this picture (then 'candidate'); image.updated and image.archived of this picture with
  details.status.new (an older image.archived line lacks that detail: a chosen picture then became 'candidate'). Only a status
  that these lines do not explain is a problem. Test: a second choice, an import as chosen, a chosen picture that is moved or
  archived, and a full mock production with a feedback round: check_integrity stays empty."

### 5. SV2 Google: the map of the area as second picture shifts every number in the prompt (read)
- Where: extra-SV2 note 10: "Send the base first and the map of the area second"; test `::test_base_and_area_map_first`.
- Contradicts: §18.7: "de basis is altijd beeld 1 [...] De losse voorbeelden tellen door vanaf beeld 2: portret, stijl, opmaak,
  dingen op deze plaat, vorige goede plaat". extra-E-VIS1 note 10: "Loose references count on from picture 2 [...] Each gets exactly
  one sentence that says what it is for." Those sentences are in the prompt, with these numbers.
- Goes wrong: "picture 2" (the portrait) is the black and white map, "picture 3" (the style) is the portrait, and so on. People
  look wrong, only at Google, and the proof plate compares the two services unfairly.
- Replace: "Send the base first, then the references in the given order, and the map of the area LAST, so that the numbers in the
  prompt stay right (design §18.7). Only when there is a base, ONE fixed English sentence stands in front of the prompt: picture
  1 is the approved painting; the last picture is a map of picture 1: white = may be painted, black = stays exactly as it is;
  never draw the map (constant with a version, recorded with the answer)." Test: `::test_base_first_references_in_order_map_last`.

### 6. SV2 OpenAI refuses the cover of every live book, when other pictures are already paid (proved)
- Where: extra-SV2 note 10: "a size the service does not allow (multiple of 16, at most 3840, the number of pixels) is a
  ValueError before sending."
- Contradicts: engine/context.py: `_ILLUSTRATOR_IMAGE = {"image_size": "4K", "aspect_ratio": "2:1"}`; the cover is 1:1 (§18.7);
  services/painter.py: `("1:1", "4K"): (4096, 4096)`. Spec 04 §10: "hooguit 3.840 pixels [...] samen 655.360 tot 8.294.400 pixels".
- Goes wrong: a ValueError is no ProviderError, so design §4.5: "Andere uitzonderingen zijn een programmeerfout (`internal_error`)". The
  book stops at the cover when the portrait, the objects and maybe all plates are paid. All other sizes are fine (checked).
- Replace: "Without a base, when the service does not allow the size of the table: ask the largest allowed size with exactly the
  same ratio (1:1 at 4K = 4096 x 4096 becomes 2880 x 2880, still more than 300 ppi on the front) and record the asked and the used
  size in usage.raw. A ValueError before sending only when there is a base (its size is fixed) or when no allowed size exists.
  Test with the cover at 4K." And extra-T14 note 5: see 15.

### 7. SV2 classify.py: the tables it must copy have four holes that the same spec points out (read)
- Where: extra-SV2 note 12: "services/classify.py holds the tables of spec 04 §5.9 and §10.1".
- Contradicts, all in spec 04:
  (a) §5.3 "**Bij 504 en bij elke time-out is niet bekend of er al een beeld is gemaakt en afgerekend.** [...] De engine telt zulke
      pogingen mee voor het budget", but §5.9 `GOOGLE_TEMPORARY_STATUS = {408, 429, 500, 502, 503, 504, 529}`, the same for Claude,
      and §10.1 "408, 500, 502, 503, 504 [...] `temporary`", with `"possibly_paid": kind == "temporary_outcome_unknown"`;
  (b) §5.2: a bare `httpx2.TransportError` at Claude is `permanent` in §5.9, "maar de poging wordt dan niet als "mogelijk betaald"
      gemerkt. De adapter hoort zo'n kale fout net zo in te delen als bij Google";
  (c) §11.2: "te vaak achter elkaar geeft een 429 of 529. Dat is een tijdelijke fout", but §5.9
      `CLAUDE_TEMPORARY_429_CODES = {None, "ramp_limit_exceeded"}` sends that code to a human;
  (d) §5.2 on 409 at Claude: "Het voorzichtige antwoord is: 409 van de witte lijst halen (dan wordt het `permanent`)".
- Goes wrong: a 504 after a long 4K picture counts as 0 in the budget (view provider_call_costs), so a production can spend more
  than was approved. A busy moment with new schemas stops a book for a human.
- Replace, add after the first sentence of note 12: "with these corrections, which the spec makes itself: (a) 504 at all three
  services = temporary_outcome_unknown and possibly paid, like a time-out; (b) a bare httpx2.TransportError at Claude is sorted
  exactly as at Google, with its own test; (c) a 429 with error_code 'schema_compilation_rate_limit_exceeded' = temporary; (d)
  409 at Claude = permanent." (The spec leaves (d) open as question 18 of §9.6, so the lead decides; (a) to (c) are its own text.)

### 8. SV2 live tests: a paid question without an approved budget and outside the ledger (read)
- Where: extra-SV2 note 15: "skipped unless KINDERBOEK_LIVE_TESTS is exactly '1' AND the paid switch AND the key are there. [...] It
  prints beforehand what it would send and what the ceiling of the costs is."
- Contradicts: CLAUDE.md "geen betaalde aanroep zonder vooraf goedgekeurd budget"; spec 04 §9.4 "Alleen met toestemming van de
  eigenaar, met een klein budget"; common point I "No test, no script and no check of yours ever opens a network connection, uses
  a real key or costs money."
- Goes wrong: once the owner has the switch and the keys for his first real book, one variable makes pytest spend money. Printing an
  amount is not approval, and nothing is written down.
- Replace: "skipped unless KINDERBOEK_LIVE_TESTS is exactly '1' AND the paid switch AND the key are there AND a human has set
  KINDERBOEK_LIVE_TESTS_MAX_USD (a number) and KINDERBOEK_LIVE_TESTS_APPROVED_BY (a name). These questions do not go through the
  ledger, so this is their budget: the test calculates the ceiling first and stops with a Dutch message when it is higher than the
  maximum; when a price is missing it says so and does not send." Point I, add: "(only exception: tests/test_services_live.py of
  SV2, which nobody in this round runs)".

### 9. PROEF plate: three holes around money and refusals (read)
- Where: extra-PROEF note 3: "The sequence of a proof picture is 1 plus the number of proof pictures this trial already has: the same
  command after an interruption costs nothing twice, and only --opnieuw makes a really new picture." Note 2: "a small separate
  production of its own, with its own budget". attacks-PROEF: "the budget of one can never be used by the other".
- Contradicts: (a) itself: after one finished picture the formula gives 2, so the same command, also after an interruption between the
  two services, buys a new picture without --opnieuw. (b) One production or two? §6.3 point 2: "`ledger.was_rejected(project_id, h)`
  -> `ProviderRejected`; geen rij, geen aanroep", and `request_hash` is "zonder model, provider": in one project a refusal by the
  first service makes the second look refused without being asked. In two projects a question that was refused for safety goes on to
  the other company by itself: CLAUDE.md "nooit om een veiligheids- of privacyweigering te omzeilen (die gaat naar een mens)".
  (c) Nothing says how the live production of a trial ends: left open, with a budget and an approver, it can be run as a book.
  (I am unsure how likely (c) is; it costs one sentence.)
- Replace, last sentence of note 3: "The sequence is the number of the newest proof picture of this service in this trial (1 when there
  is none): the same command never pays twice; only --opnieuw takes the next number. Each service has its own project,
  production, budget and approver. When a service refuses for safety or privacy, that is its result: the tool stops, says so and
  sends nothing to the other service; only a human starts that one, with a command of its own (--dienst). When the tool is ready or
  stops, it cancels its own production (api.cancel_job) with the reason; a next run makes a new one in the same project and gets
  the paid answers back from the ledger."

### 10. SV2: the instruction for the viewer does not say in which language to answer (read)
- Where: extra-SV2 note 7: "describe first what you see (observed), then the verdict; [...] not possible to judge = not_executable with
  the reason".
- Contradicts: §18.10: "`observed` is één Nederlandse zin (voor de mens) en bij `fail` is `reason` één Engelse zin: wat de volgende
  poging anders moet doen; die komt in `evidence.fix`"; §18.7, one gate for `evidence.fix`: "Engels, zonder aanhalingstekens [...]",
  else PromptCompileError.
- Goes wrong: a Dutch instruction gives a Dutch reason or none. The next attempt of a paid plate then stops in the gate or misses the
  correction. The mock answers in the right language, so no test sees it.
- Replace, add to note 7: "observed is one DUTCH sentence. At 'fail', reason is one ENGLISH sentence that says how the picture should be
  instead, without a name, without quotation marks and without a piece of the story; at 'not_executable', reason says in Dutch why."
  `::test_vision_instruction_versioned` also checks that both are in the instruction.

### 11. SV2: a good, paid answer without a model name crashes (proved)
- Where: extra-SV2 note 13: "served_model is what the ANSWER says; empty when the answer does not say it, never the requested name in
  its place."
- Contradicts: services/types.py: `_require_text(self.served_model, "served_model", allow_empty=self.outcome not in ("ok", "image"))`;
  migration 0006: `CHECK (status <> 'succeeded' OR length(trim(served_model)) > 0)`. Spec 04 §9.4 says that what Google really puts in
  `modelVersion` still has to be seen; in the package of OpenAI the field is optional.
- Goes wrong: ValueError "served_model mag niet leeg zijn." after the money is spent; the picture is lost.
- Replace: "served_model is what the ANSWER says. A usable answer must have one (ProviderResponse and 0006 refuse an empty one): when the
  answer does not say it, use the fixed text 'onbekend', never the requested name; the gateway then logs served_model_differs and the
  paid answer is kept. For every other outcome and in an error it stays empty."

### 12. LAB cannot know whether keys and the switch are there (proved)
- Where: extra-LAB note 3: "which keys are present (yes or no, never a part of a key), whether the switch for paid calls is on"; test
  `::test_live_start_needs_budget_name_and_switch`.
- Contradicts: tests/test_layers.py: "het Lab gebruikt van services alleen services.types" (services.settings is refused); §4.10 has no
  function that tells it; note 2: "report the exact function you miss [...] and show nothing invented in its place".
- Goes wrong: the acceptance test cannot be met without breaking a rule. A copy of the rule in a screen (os.environ) also risks a key on
  a page.
- Replace:
  - design §4.10 and extra-O1 (round 5; if O1 is already being built: LAB files_owned "src/kinderboek/orchestrator/api.py (alleen
    live_readiness)"): `@dataclass(frozen=True) class LiveReadiness: paid_calls_enabled: bool; keys: Mapping[str, bool]; refusals:
    tuple[str, ...]` and `def live_readiness(*, env: Mapping[str, str] | None = None) -> LiveReadiness   # leest alleen, via
    services.settings; geeft nooit een waarde van een sleutel; voor het Lab, de CLI en trials`
  - extra-LAB note 3, add: "Keys and switch come from api.live_readiness, never from the environment itself. The project budget
    and the acceptance of provisional standards go through api.decide, after submit_questionnaire and before start_background_run."

### 13. "Boek vrijgeven": the function named does not fit, and the hole behind it belongs to nobody (read)
- Where: extra-LAB note 13: "passes no notices to the export: route it through the same function as the release step".
- Contradicts: §4.9 `def notices_for(ctx: StepContext) -> tuple[str, ...]`: a screen has no StepContext. And extra-E-BOOK note 11(a) (small
  point L2R2-1-notice-after-release): "a
  newer release without notices (a button in the Lab that forgets them) lifts the block [...] describe in your report the smallest
  change in engine/book.py or core/books.py that closes it for every caller ('voor andere pakketten')": no card or note of round 7
  takes that change; KERN2 may change engine/book.py "(alleen L2-F3-F4)".
- Goes wrong: the button is mended, but any other caller of `engine.export_output(..., notices=())` still lifts the block, and a book on
  provisional standards can become 'final'.
- Replace:
  - design §4.9 (E-BOOK, round 6), add: `def notices_for_project(backend: Backend, project_id: int) -> tuple[str, ...]   # voor wie geen
    stap is (de knop in het Lab); notices_for gebruikt haar`
  - extra-LAB note 13: "[...] pass notices_for_project(backend, project_id) of E-BOOK as notices to engine.export_output"
  - KERN2.json: "src/kinderboek/engine/book.py (alleen L2-F3-F4 en de poort voor `final` uit E-BOOK, aanwijzing 11a)"; KERN2 note 2,
    first group, add: "L2R2-1-notice-after-release (the gate for 'final' in engine/book.py and core/books.py looks only at the newest
    released export: make a later release without notices unable to lift the block)"

### 14. SV2 Google: the raw answer is thrown away while the texts promise it is kept (read)
- Where: extra-SV2 note 10: "the size the model gave and the sha256 of the raw answer are recorded in usage.raw"; note 11: "The pixels
  that go on are lossless PNG after cutting". extra-PROEF note 3: "per service the picture, the raw answer".
- Contradicts: §18.9 point 3 "het ruwe antwoord van de dienst blijft in het grootboek"; spec 04 §2.2 "Het beeld wordt bewaard zoals het
  is binnengekomen, byte voor byte, met zijn hash", §2.7 "Het oorspronkelijke bestand wordt onveranderd bewaard".
- Goes wrong: ProviderResponse has one `image` and the ledger one file. After cutting only a sha256 of bytes that no longer exist is
  left, the origin data in the file is gone, and the report of the proof plate calls the cut picture "the raw answer".
- Replace, cheapest: note 10 add: "The raw answer itself is not kept: the ledger keeps the cut PNG and usage.raw says so (raw_kept false,
  size, cut-off share, sha256)"; PROEF note 3: "the answer as the ledger keeps it (for Google already cut to 2:1; say so)"; the same
  remark in §18.9 and spec 04 §2.7. Better but more work: the adapter returns the bytes as they came plus the cut as a fact, and
  paint_image (E-REF, round 6) cuts before paste_back.

## B. Smaller faults

### 15. T14: "exactly ONE book at 4K", but tests in three files, and the rehearsal does not say which size or which service
- Where: note 3 "exactly ONE book at 4K"; tests `test_scenarios_full.py::test_one_book_at_print_size`,
  `test_scenarios_review.py::test_released_at_print_size` and the rehearsal in test_scenarios_requests.py; note 11 "one shared,
  module-wide production"; §9.2: nobody changes tests/conftest.py.
- Goes wrong: two or three 4K books (minutes), or a rehearsal with small pictures that never sees fault 6. Note 5 "hand each of them to
  the real adapters of SV2" can also be read as: each picture question to one of the two picture services.
- Replace: note 5, add: "Use the requests of the 4K book of note 3 (only there the cover is asked at 4K) and hand every picture request
  to BOTH picture adapters, Google and OpenAI." Note 11, add: "tests/scenario_helpers.py makes the 4K book once per test run (a cached
  function with its own folder); the three files use it."

### 16. KERN2 note 6: there are five copies of the engine-name rule, not four, and the fifth is the strictest (proved)
- Where: "production, qa, artifacts, context, books, reviews and rooms use them. Remove the four copies."
- Contradicts: core/production.py, core/qa.py, core/artifacts.py, engine/context.py AND core/references.py (`_visible`, `_is_engine`,
  `_human`; also imported by core/rooms.py). References is not in the list.
- Goes wrong: masters, portrait and room plates keep a rule of their own, or the weaker rule wins.
- Replace: "production, qa, artifacts, context, books, reviews, references (and rooms through it), decisions (O1) and improvements (E-FB)
  use them. Remove the five copies; the strictest one, in core/references.py (only letters, digits, punctuation and symbols count as
  visible), becomes the rule."

### 17. KERN2 notes 2 and 8: defects that stand in no group
- Where: note 8 "The other xfails (wishes, no defects) stay."
- Contradicts: docs/ADVERSARIAL-ANALYSE.md: "**65 met de reden "BUG: ..."**: een echt gebrek dat nog bestaat"; only the 15 "VERWACHTING
  ACHTERHAALD" are no defects. In no group of note 2: singletons (2), Windows line endings (1), errors and counts in reviews and the
  negative limit (3), a rotated photo with a sloppy EXIF field (2).
- Two readings: they may stay silently, or they must be solved.
- Replace: note 2, second group, add: "singletons, Windows line endings, counts in reviews and the negative limit, the EXIF import".
  Note 8: "The 15 marks 'VERWACHTING ACHTERHAALD' stay. A mark 'BUG:' may only stay when your report says why it is still open."
  Also extra-LAB note 13, add N4 (misleading warning for an old age stored as text) and N5 (the English hint "Press Enter to submit
  form"), "if they still exist": the analysis gives both to "Lab-pakket LAB, ronde 7" and no order names them.

### 18. SV2: the model counts pictures from 1, the engine from 0
- Where: note 8 "With more than one picture a place needs image_index. A place without a valid picture number [...] is dropped".
- Contradicts: spec 04 §3.5 "geef elk beeld een korte naam in een tekstblok ervoor ("Image 1:")"; services/types.py
  `not 0 <= index < len(request.images)`. Nobody converts.
- Goes wrong: the place lands on the next picture; the places on the last picture are dropped.
- Replace, add to note 8: "Number the pictures for the model from 1 ('Beeld 1: <label>'). image_index in the answer of the adapter counts
  from 0 (services/types.py): subtract one in code. Test with a place on the first and on the last picture."

### 19. Ownership
- PROEF note 3 "one picture with both plates under each other" needs Pillow; tests/test_layers.py refuses it in the orchestrator (proved)
  and no function of engine/preview.py does it. PROEF files_owned, add: "src/kinderboek/engine/preview.py (alleen één functie die
  beelden onder elkaar zet)".
- extra-EF note 11 has the message "adapter nog niet gebouwd" built (and tested) in round 5; SV2 note 2: it "can no longer appear". SV2
  files_owned, add: "tests/test_providers_registry.py (alleen de tests die 'adapter nog niet gebouwd' verwachten)". Unsure: that test
  does not exist yet.
- tests/test_production.py is in T14 ("alleen C1-m6") and in KERN2 ("de bestaande tests van core"). Give C1-m6 to KERN2 and remove it from
  T14 (card and note 12), or write the exception in KERN2.json.

### 20. T14 starts from the wrong branch
- Where: launch-T14.json `"base": "<GOEDGEKEURDE TAK wt/r7-sv2>"`; stand-concept.txt "T14 [...] starts on the approved branch of SV2".
- Contradicts: stand-concept.txt "SV2 [...] may be built next to round 6, on the branch after round 5"; T14.json depends on all of round 6.
- Goes wrong: the base of T14 has no story brief, manuscript, references, plates, book or feedback; no scenario can run.
- Replace: base "<HOOFDTAK NA SAMENVOEGEN VAN RONDE 6 EN SV2>"; stand-concept: "T14 starts on the main branch after round 6 and SV2 have
  been merged".

### 21. Euros or dollars
- Where: §4.10 "`budget JOB --project EURO\|--job EURO --actor NAAM --reason TEKST`"; T14 note 7 gives no unit.
- Contradicts: §6.4 "Vier grenzen (micro-USD)"; extra-LAB note 10 "Amounts are shown in dollars".
- Goes wrong: the command line invents a rate, or stores euros as dollars.
- Replace: §4.10 "`budget JOB --project USD\|--job USD [...]`"; T14 note 7: "budget" (project and production, in dollars).

### 22. SV2 Google: the check beforehand and the number of pictures
- Where: `test_services_google.py::test_one_request_only`; attacks "OpenAI and Google: exactly one"; note 10 limits only OpenAI (16).
- Contradicts: spec 04 §2.1 "Voor de eerste betaalde aanroep vraagt de adapter de gegevens van het model op met
  `client.models.get(model=…)`"; §2.2 "Tot 14 referentiebeelden per verzoek", "de adapter begrenst daarom zelf het aantal en de grootte".
- Goes wrong: a builder who follows the spec makes two requests and fails the test; 15 pictures go out.
- Replace, add to note 10, Google: "At most 14 pictures together with the base and the map; more is a ValueError before sending.
  client.models.get is not in the adapter: it is a question of its own in tests/test_services_live.py and on the list for the owner."

## C. One line each

1. SV2 note 5 "store=False" and note 10 "without any picture: images.generate": `images.generate` in openai 3.76.1 has no `store` (proved
   on the signature; `images.edit` has it), so a TypeError. Add: "store=False only at images.edit; generate has no such field, and it is
   not smuggled in through extra_body". Same correction in spec 04 §10.1 rule 5.
2. OpenAI `quality` is decided nowhere (spec §10: "zonder keuze `auto`"), while price and comparison depend on it. Add to note 5: "quality
   is one constant <lead: 'high'?>, recorded; usage.raw keeps the quality that the answer reports".
3. SV2 note 3 takes "as in spec 04 §6.2", which says `anthropic>=2.22.0,<3`, while chapter 11 (schema_enforcement_failed,
   oversized_image) was read in 2.25.0. Say: "anthropic>=2.25.0,<3".
4. A vision question has no max_tokens (services/types.py). Note 5 "exactly what the request says" needs: "for a vision question the value of
   the constructor (16000, the same number the estimate uses)".
5. "a check id that comes back [...] twice" (attacks-SV2) has no rule; services/types.py accepts it. Say: "pass both on; the engine counts the
   worst", and test that in E-VQA (findings_from_readings).
6. §18.16 gives "prijzen opnieuw nakijken (`pricing@0.3`)" to SV2; note 14: "You make no new pricing standard: the lead does that". The notes
   win; adapt §18.16.
7. PROEF note 5 "per book it says 'binnen de grens' or 'erbuiten'" against the test `::test_series_unseen_book_is_never_within_the_limit`. Add
   a third value: 'nog niet nagekeken door een mens'.
8. PROEF note 1, the list for live lacks the released masters (VIS-S02, VIS-S03, VIS-L02), the accepted provisional standards and the price
   ceiling for a picture; without them the gateway refuses.
9. LAB note 5: a corrected questionnaire in a LIVE production makes a new production "zonder goedkeurder van betaalde aanroepen: die geeft een
   mens opnieuw" (core/production.py, supersede). Add: "for a live production ask the budget and the name again on the same page and pass
   them on; never copy the old name".
10. LAB note 11 "a human accepts or refuses it": §3.7 knows `proposed` -> `testing` or `rejected`, and `released` only from `testing` with
   test_evidence. Say that "accepts" = to 'testing'.
11. LAB note 8: the rule "only when every tick box is ticked" lives only in the screen; submit_review and the command `review --approve` do not
   know it and nothing is stored. Unsure whether that is meant. Smallest repair: the screen writes the ticked points in `note`, and the CLI
   prints human_checks and asks for `--gelezen`.
12. The prompt says "alleen in het witte deel van het masker" (§18.7), but at OpenAI that part is transparent, and note 10 says nothing about
   its colour. Add to note 10, OpenAI: "the colours of the mask file stay our own grey mask (white and black); only the alpha is new, so
   that the sentence about the white part is true here too".
13. LAB owns views/prompts.py, but no note says what to do with it. Add: "prompts.py: samenstellen gaat via compile_for_scene (§4.9), nooit met
   een eigen samensteller".

## D. Looked at and found in order

Thirteen room plates; Claude max_retries=2 (deliberate, spec §5.6); all plate sizes 1K, 2K and 4K at OpenAI; the base always has a size of the
table (plates.plate_size); padding and cutting for Google at 1K, 2K and 4K leaves enough pixels for paste_back; all ids named in KERN2 exist in
bouw/kleine-punten.json; the names in §4.5 match the SV2 card; the default of max_tokens (the base commit of round 5 also changes §4.5); no route
to a real order anywhere in the orders.

## E. Not checked

- I ran no tests of the repository and used no network. What the outside services do comes from spec 04 and from the packages that lay unpacked in
  the lead's scratch folder (openai 3.76.1, anthropic 2.25.0); I did not have google-genai.
- The code of rounds 5 and 6 does not exist yet; I judged round 7 against design §4 and the orders of those rounds.
- I measured the example pictures (size), I did not judge them by eye, and I did not check whether each known fault really shows in them.
- Behaviour of Streamlit, run times, Windows, and whether the budgets of time in T14 note 11 can be met.
- The workflow scripts and round 8 only in passing.
