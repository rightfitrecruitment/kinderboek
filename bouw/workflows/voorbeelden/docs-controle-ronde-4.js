export const meta = {
  name: 'docs-ronde-4-controle',
  description: 'De bijgewerkte README, CLAUDE.md, het logboek en de noot in het ontwerp onafhankelijk naleggen tegen de code en pas dan vastleggen',
  phases: [{ title: 'Controle', detail: 'elke bewering in de niet-gecommitte documentatie nagaan, verbeteren waar nodig, vastleggen' }],
}

const SCRATCH = args && args.scratch
const MAIN = args && args.main_tree
const VPY = (args && args.venv_python) || (/^[A-Za-z]:[\\/]/.test(MAIN || '') ? '.venv/Scripts/python.exe' : '.venv/bin/python')
const VPIP = VPY.replace(/python(\.exe)?$/, 'pip$1')
if (!SCRATCH || !MAIN) throw new Error('args.scratch (werkmap buiten de repository) en args.main_tree (hoofdmap van de repository) zijn verplicht; zie bouw/LEESMIJ.md')
const SCHEMA = {
  type: 'object',
  properties: {
    verdict: { type: 'string', enum: ['approved', 'rejected'] },
    claims_checked: { type: 'array', items: { type: 'string' }, description: 'each factual claim in the diff, with how you verified it and the outcome' },
    corrections: { type: 'array', items: { type: 'string' }, description: 'every wording or fact you corrected, file and line, before and after' },
    open_doubts: { type: 'array', items: { type: 'string' } },
    commit: { type: 'string' },
  },
  required: ['verdict', 'claims_checked', 'corrections', 'open_doubts', 'commit'],
}

const P = `
CONTEXT
You are an independent checker for "Dear Chapter", a production system for personalised children's books (repository ${MAIN}, branch claude/relaxed-bohr-f9c2vn; Python 3.13 virtualenv at ${MAIN}/${VPY}). Round 4 of the build has just been merged, independently approved and pushed: six packages C1 (production jobs, lease, recovery, fence), C2 (intake, brand masters and references, QA storage), CTX (artifacts, step context, pipeline), SV1 (provider layer with mocks only), ST (standards and six test profiles), L2 (cover, three output kinds review/released/final, book review and approval per version, page plan, contrast check, MOCK band, Lab typography controls). Merge commits 6c1ea60 .. ef3310a, integration commit f8f4a63 (HEAD). The lead updated the documentation and left the edits UNCOMMITTED in the main working tree:
- README.md: the user-facing parts that L2 made wrong (intro, the screen table, "Hoe zit het in elkaar", "Werkwijze", the Master paragraph, "Wat de controle doet", "Maten van de drukker", "Bekende beperkingen", "Kortste weg") and the section "Voortgang" (a round-4 entry, test counts, what is not built yet);
- CLAUDE.md (status line and component table, project structure, ENGINE_VERSION, the export-gate rule, two new rules for productions and intake/masters/QA/artifacts, one code rule about event labels and no_network);
- docs/IMPLEMENTATIELOGBOEK.md (round table, owner items, a new diary entry "20-12-2026 (ochtend)");
- docs/ONTWERP-PRODUCTIE-ENGINE.md (two lines in the header status block, and a note "Stand na de bouw, ronde 4" at the end of section 15).

Your job: check, independently, that every factual claim in 'git diff' is TRUE for the code at HEAD plus the reports, and that the text follows the project's rules. Assume the lead made mistakes. Sources you may use: the code itself, 'git log' / 'git show', running tests or small probes in ${SCRATCH}/impl/docs-r4-controle/ (never in the repository; use a temporary KINDERBOEK_DATA_DIR there), and the reports of the build: ${SCRATCH}/impl/integratie-r4/rapporten.md (builders and verifiers of the six packages) and ${SCRATCH}/impl/integratie-r4/resultaat.json (keys "integratie-ronde-4" and "samenhang-ronde-4": merge report, integration edits, problems, the coherence checker's end-to-end probes and findings).

Check in particular:
- Numbers: the full suite count 1435 and its split in README "Automatische tests" (378 / 195 / 291 / 55 / 245 / 161 / 26 / 84: run '${VPY} -m pytest --collect-only -q' and count per file; check every group adds up and that the files are in the group the text says); "349 tests in tests/test_integrity_*.py"; "592 nieuwe tests" (compare with the count at ca99331, which was 843); the design document line count "5.120 regels" (wc -l); ENGINE_VERSION 5; the commit hashes; which packages needed one fix round (C2, CTX, L2 per the reports) and which none; the parked suite 284 / 80 / 0 (run '${VPY} -m pytest tests/adversarial -q' once).
- Every behavioural claim, against the code: the three output kinds and what blocks each (engine/checks.py blocks_output, REVIEW_BLOCKING, FINAL_ONLY; engine/book.py output_blockers, _approval_findings, export_output, export_final); that recording a book review needs a review PDF of exactly that fingerprint (core/books.py record_review_in); that only the newest review counts (valid_approval); the core's own approval check for final only after the first review (design D18); the contrast check (thresholds 4.5 and 3.0, large text from 18 pt or 14 pt bold, ERROR text_low_contrast, review PDF still allowed); the warning page_target_missed; the Lab screen "Opmaak en export" with sections Preview/Opmaak/Drukspecificatie/"Beoordeling en export", the buttons "Review-PDF maken", "Boek vrijgeven", "Drukklare PDF's maken", "Beoordeling vastleggen", "Typografie van de Master invullen", the typography inputs, "Eerdere pogingen", and that the old "proef" export button is gone from the Lab; the cover placeholder "Nog geen kaft gekozen" and the claim that an interior illustration is never used as cover; mock rules (MOCK band text, never final); intake identity (source, external_id) and version rules; masters released only by a human; QA engine judgement never above the newest human review; artifacts with basis simulated/model_judgement only from a running run, simulated only with is_mock; the fence and ConflictError; acquire_lease running recover_interrupted on an expired lease; no_network is opt-in per test (not global); check_intake_shape is not yet called by IntakeService.receive; every name listed in the design note exists where it says.
- The end-to-end claims (Sophie becomes a project with a production and 13 steps; there is no runner yet and the checker simulated the runner rule with the real services; the demo book goes review -> approval -> released and final then waits only for confirmed dimensions; a mock production taken to completed by hand; fence takeover during export gives ConflictError): they must match resultaat.json "samenhang-ronde-4".end_to_end and must not overstate. If cheap, reproduce the demo-book part yourself with a small probe.
- The three evidence labels: "aantoonbaar werkend" only for what ran and was measured; "gesimuleerd" for mocks, placeholders and hand-made chains; "nog onbewezen productkwaliteit" for real story/illustration/print quality. Nothing may suggest that the system already generates books with AI, that a runner exists, or that real providers are connected.
- CLAUDE.md is loaded into the context of every agent of the next rounds: every name and rule must match the code exactly, nothing planned may be described as built, and it must stay compact (tighten rather than add; no narrative).
- README user-facing sections: the owner (a non-developer) follows them in the Lab. Each step must match what the screen really does now.
- Privacy and repository rules: no names of real persons (the owner is "de eigenaar"), no e-mail addresses, no secrets, no model identifiers of the build session in repository text (the log says "model A / model B" where needed). Plain, short Dutch.

If a claim is wrong or unclear: correct it yourself in the same file (smallest change) and list it under corrections. Do not touch any other file. Do not change code or tests.

Then run the full suite once ('cd ${MAIN} && ${VPY} -m pytest -q'): tests/test_interfaces.py, tests/test_pipeline.py and tests/test_profiles.py read docs/ONTWERP-PRODUCTIE-ENGINE.md, so the design edits must not break them.

THEN, if everything is true after your corrections: commit exactly these four files. Never use 'git add -A', 'git add .', 'git commit -a', 'git stash', 'git reset', 'git checkout --', 'git clean', 'git rebase', 'git push' or amend. Write the message to ${SCRATCH}/impl/docs-r4-controle/msg.txt, then run: git add README.md CLAUDE.md docs/IMPLEMENTATIELOGBOEK.md docs/ONTWERP-PRODUCTIE-ENGINE.md && git commit -F ${SCRATCH}/impl/docs-r4-controle/msg.txt -- README.md CLAUDE.md docs/IMPLEMENTATIELOGBOEK.md docs/ONTWERP-PRODUCTIE-ENGINE.md. The message is Dutch: subject "Documentatie bijgewerkt na ronde 4 (kernservices, stapcontext, nagebootste diensten, standaarden, opmaak deel 2)", a short body saying what was updated and that it was checked against the code, and it must end with exactly the attribution lines for commit messages that your own session's instructions prescribe (copy them literally; if none are prescribed, add none).
Mention no model name anywhere else. Check with 'git show --stat HEAD' that the commit holds exactly those four files. No other agent works in the main working tree during this task. If the commit fails on an index lock, wait ten seconds and retry.
If something is wrong that you cannot fix with a small text change, do NOT commit and answer verdict "rejected" with the reason.
Your final message is consumed by a script: return exactly the structured result.
`
phase('Controle')
const r = await agent(P, { label: 'docs-r4-controle', phase: 'Controle', schema: SCHEMA })
return r