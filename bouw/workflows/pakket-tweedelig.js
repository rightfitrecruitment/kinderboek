export const meta = {
  name: 'pakket-tweedelig',
  description: 'Een groot pakket uit het ontwerp bouwen in een eigen werkkopie, in twee delen onafhankelijk laten controleren en pas na goedkeuring van beide delen op de pakkettak vastleggen',
  phases: [
    { title: 'Pakket', detail: 'bouwen, in twee delen onafhankelijk controleren, zo nodig herstellen en opnieuw controleren, daarna vastleggen' },
  ],
}

const SCRATCH = args && args.scratch
const MAIN = args && args.main_tree
const VPY = (args && args.venv_python) || (/^[A-Za-z]:[\\/]/.test(MAIN || '') ? '.venv/Scripts/python.exe' : '.venv/bin/python')
const VPIP = VPY.replace(/python(\.exe)?$/, 'pip$1')
if (!SCRATCH || !MAIN) throw new Error('args.scratch (werkmap buiten de repository) en args.main_tree (hoofdmap van de repository) zijn verplicht; zie bouw/LEESMIJ.md')
const P = args.package || { id: args.package_id }
const PKG = args.package_file
  ? `Your package is ${P.id}. Its complete definition (title, round, dependencies, the files you own, the migration if any, the design sections to read, what it delivers and its acceptance tests) is in the JSON file ${args.package_file}: read it first, completely.`
  : `Your package: ${JSON.stringify(P, null, 1)}`
const WT = args.worktree
const BRANCH = args.branch
const BASE = args.base
const STAND = args.stand_file
  ? `The lead's note on where the build stands is in the file ${args.stand_file}. Read it completely before anything else: it is part of these instructions and it is binding.`
  : (args.stand || '(no note was passed; read docs/IMPLEMENTATIELOGBOEK.md)')
const EXTRA = args.extra_file
  ? `read the file ${args.extra_file} completely before you start: the lead's notes for every package of this round and for yours. They are binding and take precedence over the package card where they differ.`
  : (args.extra || '')
const EXTRA_ATTACKS = args.extra_attacks_file
  ? `- Package-specific attacks from the lead: read the file ${args.extra_attacks_file} completely and carry out every attack in it. Also read the lead's notes for this package in ${args.extra_file || '(none)'}: the implementation must follow them, so check that it does.`
  : (args.extra_attacks || '')
const PARTS = args.parts  // [{name, focus}, {name, focus}]: twee delen van de controle (ontwerp, risico R4)
if (!Array.isArray(PARTS) || PARTS.length !== 2 || !PARTS.every(p => p && p.name && p.focus)) throw new Error('args.parts is verplicht: precies twee delen van de controle, elk met name en focus (zie bouw/rondes/r5/launch-O1.json)')

const COMMON = `
CONTEXT
You are working on "Dear Chapter": a production system for fully personalised children's books (Python, SQLite, a Streamlit "Production Lab", a PDF engine). The owner ordered the "Autonomous Production Engine Implementation": from one confirmed questionnaire submission the system must automatically produce a complete book and present it for human review. The verbatim assignment is docs/OPDRACHT-AUTONOME-PRODUCTIE-ENGINE.md. The binding design, written and independently checked before the build started, is docs/ONTWERP-PRODUCTIE-ENGINE.md. The content specifications (from the owner's Notion, independently checked) are under docs/specs/. The diary of the build is docs/IMPLEMENTATIELOGBOEK.md.

WHERE THE BUILD STANDS (from the lead):
${STAND}

ADDITIONAL CONSTRAINTS OF THE OWNER (given during execution; they are at the end of the assignment document and are binding):
- Model fallback only for technical unavailability or temporary API problems, never to get around safety or privacy restrictions. A refusal or safety block is never retried on another model.
- Every model switch is recorded, with its reason and the model version actually used.
- Agents check each other's implementations independently BEFORE parts are integrated: an implementer never commits; an independent verifier checks first.
- Guard above all the coherence between modules and the complete end-to-end production chain.
- Distinguish at all times: demonstrably working functionality, simulated functionality (mock providers, simulated responses) and still unproven product quality. Use these three labels in documents, screens and reports and never present one as another.

RULES FOR EVERY AGENT
- YOU WORK IN A SEPARATE GIT WORKTREE, not in the main working tree. Your repository root is ${WT} (branch ${BRANCH}, created from commit ${BASE} of the main branch claude/relaxed-bohr-f9c2vn; it has its own virtualenv with the project installed). Every relative path in this assignment and in the design (src/..., tests/..., docs/...) means a path under ${WT}. Use ${WT}/${VPY}; it imports kinderboek from ${WT}/src (check once: cd ${WT} && ${VPY} -c "import kinderboek; print(kinderboek.__file__)"). Full test suite: "cd ${WT} && ${VPY} -m pytest -q". Parked stress tests: "cd ${WT} && ${VPY} -m pytest tests/adversarial -q". The shell starts EVERY command in ${MAIN} (the MAIN tree): begin every command with "cd ${WT} &&" and use absolute paths under ${WT} for reading, creating and editing files. If your package needs a new dependency that the design names, add it to pyproject.toml only if that file is yours, and install it into ${WT}/.venv with "cd ${WT} && ${VPIP} install -e '.[dev]'"; never install anything else.
- The project's CLAUDE.md applies in full. In particular: identifiers English; comments, docstrings, error messages, UI text and documentation Dutch; all SQL lives in core/; a schema change is a NEW migration file and an applied migration is never edited; one service method = one transaction + one row in the events log; input errors are a ValidationError with a Dutch text; new core/engine functionality gets tests; screens contain no SQL and no business rules; layout rules are also tested with a non-square page and LOOKED at.
- The main working tree ${MAIN} and the other worktrees under ${SCRATCH}/wt/ belong to other agents who build other packages of the same round at the same time. NEVER create, edit or delete anything outside ${WT} (except your scratch directory) and run no git command outside ${WT}. The lead merges the package branches into the main branch afterwards, one by one. To keep that merge clean: create and modify ONLY the files your package owns; never reformat or reorder code you do not need to change; never touch a shared file that another package owns (if you need a line in such a file, the design says who adds it; otherwise report it in not_done). Never run 'git add -A', 'git add .', 'git commit -a', 'git stash', 'git reset', 'git checkout -- <path>', 'git clean', 'git merge', 'git rebase' or 'git push'.
- Scratch files (probes, logs, temporary data directories, rendered pages) go under ${SCRATCH}/impl/<your-label>/ and never into the repository.
- Privacy: never write names of real persons (the owner is always "de eigenaar"), no e-mail addresses, no API keys or other secrets, no Shopify CDN URLs. Only fictitious child data.
- No paid API calls, no calls to model providers, no orders, no deployments. Notion is READ-ONLY. Do not touch Shopify.
- Do not lower quality standards to get tests green. If you deliberately tighten previously tested behaviour, update the affected test and put a comment next to it with the concrete motivation.
- Write for a non-developer owner where text is user-facing: short, plain Dutch.
- Your final message is consumed by a script, not read by a human: return exactly the structured result that is asked for, with concrete facts (numbers, file paths), no pleasantries.
`

const COMMIT = `
DO NOT COMMIT. The owner requires that an independent agent checks your work before it is integrated: leave your changes in the working tree, uncommitted, and report every file you created or changed (complete paths) in files_changed. For the field "commit" answer "none - wacht op onafhankelijke controle".
`

const IMPL_SCHEMA = {
  type: 'object',
  properties: {
    summary: { type: 'string', description: 'What now works, in at most 12 sentences' },
    files_changed: { type: 'array', items: { type: 'string' } },
    decisions: { type: 'array', items: { type: 'string' } },
    public_interface: { type: 'array', items: { type: 'string' }, description: 'New or changed public functions/classes other packages will call, with signatures' },
    full_suite: { type: 'string' },
    existing_tests_changed: {
      type: 'array',
      items: { type: 'object', properties: { test: { type: 'string' }, why: { type: 'string' } }, required: ['test', 'why'] },
    },
    looked_at: { type: 'array', items: { type: 'string' }, description: 'Rendered pages you actually looked at and what you saw' },
    commit: { type: 'string' },
    not_done: { type: 'array', items: { type: 'string' } },
    design_deviations: { type: 'array', items: { type: 'string' }, description: 'Every point where you could not follow the design exactly, with the reason and what you did instead' },
    fakes_for_neighbours: { type: 'array', items: { type: 'string' }, description: 'Fakes you used for packages that do not exist yet in your branch: where, and which design signature they implement' },
    evidence: { type: 'array', items: { type: 'string' }, description: 'Per capability: demonstrably working / simulated / unproven product quality, with the proof' },
  },
  required: ['summary', 'files_changed', 'decisions', 'public_interface', 'full_suite', 'existing_tests_changed', 'commit', 'not_done', 'design_deviations', 'fakes_for_neighbours', 'evidence'],
}

const GATE_SCHEMA = {
  type: 'object',
  properties: {
    verdict: { type: 'string', enum: ['approved', 'rejected'] },
    verified_ok: { type: 'array', items: { type: 'string' } },
    findings: {
      type: 'array',
      items: {
        type: 'object',
        properties: {
          id: { type: 'string' },
          severity: { type: 'string', enum: ['blocker', 'major', 'minor'] },
          title: { type: 'string' },
          reproduction: { type: 'string' },
          expected: { type: 'string' },
          actual: { type: 'string' },
          location: { type: 'string' },
        },
        required: ['id', 'severity', 'title', 'reproduction', 'expected', 'actual', 'location'],
      },
    },
    test_changes_review: { type: 'array', items: { type: 'string' } },
    suite_results: { type: 'string' },
    could_not_verify: { type: 'array', items: { type: 'string' } },
    commit: { type: 'string' },
  },
  required: ['verdict', 'verified_ok', 'findings', 'test_changes_review', 'suite_results', 'could_not_verify', 'commit'],
}

const COMMIT_HOW = `
How to commit (only where your task tells you to): other agents commit in the same repository at the same time, so never rely on the shared index. Write the message to a file in your scratch directory. Then run 'git add <path1> <path2> ...' followed by 'git commit -F <message file> -- <path1> <path2> ...' with exactly the same explicit paths (the pathspec makes git commit only these files, whatever else happens to be staged). The message is Dutch: a short subject line and a body that says in plain language what changed and why. It must end with exactly the attribution lines for commit messages that your own session's instructions prescribe (copy them literally; if your session prescribes none, add none).
Do not push, amend or rebase. Mention no model name anywhere else. If the commit fails on an index lock, wait ten seconds and try again. After committing, check with 'git show --stat HEAD' that the commit contains exactly your paths.
`

const stripCommon = (p) => p.split(COMMON).join('')
const brief = (label, r) => r ? `--- ${label} ---\n${JSON.stringify(r, null, 1)}` : `--- ${label} --- (agent returned nothing)`
const blocking = (v) => !v || v.verdict !== 'approved' || (v.findings || []).some(f => f.severity === 'blocker' || f.severity === 'major')

const P_GATE = (unit, task, report, attacks, recheck) => COMMON + `
TASK (label: controle-${unit}). You are the independent verifier and the gate for one unit of work. You did not write this code: assume it contains mistakes and try to break it. Nothing is integrated before you approve.
${recheck ? 'THIS IS A RE-CHECK AFTER A FIX. First reproduce every earlier finding below and confirm it is really fixed; then look afresh for regressions the fix introduced.\nEARLIER FINDINGS:\n' + recheck + '\n' : ''}
THE ASSIGNMENT OF THE UNIT WAS:
<<<
${task}
>>>
THE REPORTS OF THE IMPLEMENTER (AND ANY FIXER):
${report}

What to do:
1. Read the actual changes in the worktree ('cd ${WT} && git status --short', 'git diff' for tracked files; read new files completely). Do not trust the reports: check every requirement of the assignment against the code — is it implemented, is it correct, and is it covered by a test that would fail without the change? Prove that last point for the most important tests, for example in a copy of src/ and tests/ in your scratch directory in which you neutralise the fix (run with PYTHONPATH pointing at the copy and confirm with python -c "import kinderboek; print(kinderboek.__file__)" that the copy is used). Never neutralise anything in the repository itself.
2. Attack it:
${attacks}
3. Test honesty: run 'git diff -- tests/' (and 'git diff HEAD~5 -- tests/' for the bigger picture). For every existing test that was changed or removed: was previously tested behaviour weakened, and is there a concrete motivation in a comment? Flag anything that lowers a standard to get green.
4. Project rules (CLAUDE.md): SQL only in core/; screens without SQL or business rules; the engine without SQL; Dutch comments, messages and UI text; one transaction plus one events row per write; migrations only added and never edited (no migration file that exists in HEAD may differ: 'git diff HEAD --stat -- src/kinderboek/core/migrations' shows nothing, new files are untracked); ValidationError for input errors.
5. Coherence: does this unit fit what was integrated before it (shared helpers used, no duplicated rule, no contradictory status tables, the demo scripts still work)? Run the full suite and the parked stress tests and report the exact numbers and every XPASS.
You may not change files under src/ or tests/. Probe scripts go in your scratch directory.

THE GATE. Severity "blocker" = wrong or unsafe behaviour, data loss, a requirement of the assignment that is not met, or a red suite. "major" = a real defect or gap that must be fixed before others build on this unit. "minor" = everything else.
- If you have NO blocker and NO major finding and the full suite is green in the worktree: commit the unit IN THE WORKTREE on its branch (${BRANCH}); the lead merges that branch into the main branch afterwards. Commit exactly the files that belong to this unit: the files listed in the reports — check with 'git status --short' that you miss none of them (the specification documents and the design document are never part of a unit). Answer verdict "approved" and give the commit hash.
- Otherwise: do NOT commit. Answer verdict "rejected" and commit "none".
Return every finding with an exact reproduction (commands or a script path), expected and actual behaviour and the file and line responsible. Also say what you verified and found correct, and what you could not verify.
` + COMMIT_HOW

const P_GATE_PART = (unit, part, other, task, report, attacks, recheck) => COMMON + `
TASK (label: controle-${unit}-${part.name}). You are one of TWO independent verifiers of one large unit of work; together you are its gate. The design (risk R4) prescribes that this unit is checked in two parts, so that each check can be deep. YOUR PART: ${part.focus}. The other verifier checks, at the same time and independently: ${other.focus}. Concentrate on your part and go deep; still report anything wrong you happen to see elsewhere. You did not write this code: assume it contains mistakes and try to break it. Nothing is integrated before both parts are approved.
${recheck ? 'THIS IS A RE-CHECK AFTER A FIX. First reproduce every earlier finding below and confirm it is really fixed; then look afresh for regressions the fix introduced.\nEARLIER FINDINGS:\n' + recheck + '\n' : ''}
THE ASSIGNMENT OF THE UNIT WAS:
<<<
${task}
>>>
THE REPORTS OF THE IMPLEMENTER (AND ANY FIXER):
${report}

What to do:
1. Read the actual changes in the worktree ('cd ${WT} && git status --short', 'git diff' for tracked files; read new files completely). Do not trust the reports: check every requirement of the assignment against the code — is it implemented, is it correct, and is it covered by a test that would fail without the change? Prove that last point for the most important tests, for example in a copy of src/ and tests/ in your scratch directory in which you neutralise the fix (run with PYTHONPATH pointing at the copy and confirm with python -c "import kinderboek; print(kinderboek.__file__)" that the copy is used). Never neutralise anything in the repository itself.
2. Attack it:
${attacks}
3. Test honesty: run 'git diff -- tests/' (and 'git diff HEAD~5 -- tests/' for the bigger picture). For every existing test that was changed or removed: was previously tested behaviour weakened, and is there a concrete motivation in a comment? Flag anything that lowers a standard to get green.
4. Project rules (CLAUDE.md): SQL only in core/; screens without SQL or business rules; the engine without SQL; Dutch comments, messages and UI text; one transaction plus one events row per write; migrations only added and never edited (no migration file that exists in HEAD may differ: 'git diff HEAD --stat -- src/kinderboek/core/migrations' shows nothing, new files are untracked); ValidationError for input errors.
5. Coherence: does this unit fit what was integrated before it (shared helpers used, no duplicated rule, no contradictory status tables, the demo scripts still work)? Run the full suite and the parked stress tests and report the exact numbers and every XPASS.
You may not change files under src/ or tests/. Probe scripts go in your scratch directory.

THE GATE OF YOUR PART. Severity "blocker" = wrong or unsafe behaviour, data loss, a requirement of the assignment that is not met, or a red suite. "major" = a real defect or gap that must be fixed before others build on this unit. "minor" = everything else.
- DO NOT COMMIT, whatever your verdict: the unit is committed by a separate step only after BOTH parts are approved. For the field "commit" answer "none - vastleggen na goedkeuring van beide delen".
- Answer verdict "approved" if you have NO blocker and NO major finding in your part (or elsewhere) and the full suite is green in the worktree; otherwise "rejected".
Return every finding with an exact reproduction (commands or a script path), expected and actual behaviour and the file and line responsible. Also say what you verified and found correct, and what you could not verify.
`


const P_FIXUNIT = (unit, task, report, findings) => COMMON + `
TASK (label: herstel-${unit}). An independent verifier rejected a unit of work. Fix its findings: every "blocker" and "major" must be fixed; "minor" when it is cheap; for anything you do not fix, say why. First reproduce each finding yourself; if a finding turns out to be wrong, say so with evidence instead of changing code.
THE ASSIGNMENT OF THE UNIT WAS:
<<<
${task}
>>>
REPORTS SO FAR:
${report}
FINDINGS OF THE VERIFIER:
${findings}
Scope: the files of this unit (see its assignment) plus what the findings strictly require; a new migration file for schema changes. Add or extend regression tests so that every fixed finding is covered. Run the full suite and the parked stress tests and report exact numbers.
` + COMMIT


const P_COMMIT = (unit, report, verdicts) => COMMON + `
TASK (label: vastleggen-${unit}). Two independent verifiers have each approved their part of unit ${unit} in the worktree ${WT} (their verdicts are below; neither found a blocker or a major). Commit the unit IN THE WORKTREE on its branch (${BRANCH}); the lead merges that branch afterwards. Before you commit: (1) 'cd ${WT} && git status --short' and compare with the files listed in the reports: commit exactly the files that belong to this unit and miss none (the specification documents and the design document are never part of a unit); (2) check that no migration file that exists in HEAD differs ('git diff HEAD --stat -- src/kinderboek/core/migrations' shows nothing); (3) run the unit's own test files once and confirm they pass. If any of these checks fails, do not commit and say why in the field "problem"; if everything is in order, "problem" is the empty string "" and "commit" is the full hash of your commit. Do not change any file.
REPORTS:
${report}
VERDICTS OF THE TWO VERIFIERS:
${verdicts}
` + COMMIT_HOW

const COMMIT_SCHEMA = {
  type: 'object',
  properties: { commit: { type: 'string' }, files: { type: 'array', items: { type: 'string' } }, problem: { type: 'string' } },
  required: ['commit', 'files', 'problem'],
}

const gatedTwo = async (unit, implPrompt, attacks, phase) => {
  const task = stripCommon(implPrompt)
  const impl = await agent(implPrompt, { label: `bouw-${unit}`, phase, schema: IMPL_SCHEMA })
  let report = brief(`bouw-${unit}`, impl)
  const check = (recheck, n) => parallel(PARTS.map((part, i) => () => agent(
    P_GATE_PART(unit, part, PARTS[1 - i], task, report, attacks, recheck ? recheck[i] : ''),
    { label: `${n ? 'hercontrole' : 'controle'}-${unit}-${part.name}${n ? '-' + n : ''}`, phase, schema: GATE_SCHEMA })))
  let verdicts = await check(null, 0)
  let rounds = 0
  while (verdicts.some(blocking) && rounds < 2) {
    rounds += 1
    const findings = verdicts.map((v, i) => JSON.stringify(v ? v.findings : 'the verifier of part ' + PARTS[i].name + ' returned nothing: check that part yourself', null, 1))
    const all = PARTS.map((p, i) => '--- deel ' + p.name + ' ---\n' + findings[i]).join('\n')
    const fix = await agent(P_FIXUNIT(unit, task, report, all), { label: `herstel-${unit}-${rounds}`, phase, schema: IMPL_SCHEMA })
    report = report + '\n' + brief(`herstel-${unit}-${rounds}`, fix)
    verdicts = await check(findings, rounds)
  }
  const approved = !verdicts.some(blocking)
  let committed = null
  if (approved) {
    committed = await agent(P_COMMIT(unit, report, verdicts.map((v, i) => brief('deel ' + PARTS[i].name, v)).join('\n')), { label: `vastleggen-${unit}`, phase, schema: COMMIT_SCHEMA })
  } else {
    log(`LET OP: eenheid ${unit} is na ${rounds} herstelronde(s) nog niet in beide delen goedgekeurd`)
  }
  const ok = approved && !!committed && !(committed.problem || '').trim() && /^[0-9a-f]{7,40}$/.test((committed.commit || '').trim())
  if (approved && !ok) log(`LET OP: eenheid ${unit} is goedgekeurd maar niet vastgelegd: ${committed ? committed.problem : 'geen antwoord'}`)
  return { unit, approved: ok, rounds, impl, verdicts, committed, report }
}

const ATTACK = `- The design is the contract: compare every public function, class, dataclass field, table, column, index, trigger, key and status value of this package with docs/ONTWERP-PRODUCTIE-ENGINE.md, name by name and parameter by parameter. Other packages are built against the design at the same time, so any difference is at least "major" — unless the implementer reported it as a necessary deviation, it is sound, and it leaves every published signature intact (then judge the deviation itself). Also check that the package created or modified ONLY the files it owns ('git status --short' and 'git diff --stat' in the worktree).
- Acceptance: every acceptance test listed in the assignment exists as a real test that passes, and fails without the implementation (prove this for the most important ones in a scratch copy).
- Break it: invalid input and wrong types, empty and very large values, repeated calls (idempotency), calls in the wrong order or state, a crash halfway (raise in the middle, kill between steps) followed by a resume, two projects at the same time (isolation), raw SQL around the services (the triggers must hold), two runners at once where that is relevant.
- Honesty: mock or simulated output is recognisable as such in the data and on screen; nothing mock is presented as real; with default settings no network call and no paid call can happen (search the code for network use; run the package's tests with the proxy variables pointing at an unreachable address and without credentials); secrets are never logged, stored or shown; the three evidence labels are used correctly.
- Providers (where the package touches them): fallback only after technical failures; a refusal or a safety or privacy block is never retried on another model; every model switch is recorded with reason and served model version; budgets are checked before a paid call; nothing claims exactly one paid call.
- Fakes: a test that uses a fake for a neighbour that does not exist yet carries the comment "INTEGRATIE:" and the fake implements exactly the design signature.
- Screens (if the package has any): no SQL and no business rules, a smoke test in tests/test_ui.py if that file belongs to the package (otherwise a test file of its own), plain Dutch, and LOOK at the screen in a real headless browser with fictitious data; describe what you saw.
- Layout or pictures (if the package produces any): LOOK at rendered results (engine.preview.rasterize and the Read tool) and describe them.
${EXTRA_ATTACKS ? EXTRA_ATTACKS : ''}`

const P_BUILD = COMMON + `
TASK (label: bouw-${P.id}). Build package ${P.id} of the design.

The design document docs/ONTWERP-PRODUCTIE-ENGINE.md (in your worktree) is BINDING: other packages are built at the same time against the signatures, table and column names, keys, status values and data shapes it gives.
${PKG}
Read first, completely:
(a) the general chapters of the design (architecture, conventions, status machines, the provider gateway, evidence labels, the interfaces between packages);
(b) the design sections named for your package;
(c) the sections of the packages you depend on and of the packages that will call yours, to know every hand-over;
(d) the parts of the specifications under docs/specs/ that your package implements (the design names them);
(e) the existing code you build on.
Create or modify ONLY the files your package owns. Every acceptance test of your package must exist as a real test in the suite and pass.
${EXTRA ? 'Extra instructions from the lead: ' + EXTRA : ''}

Rules of this build
1. Implement the design exactly. Where the design is wrong, contradictory or incomplete on a point you need, choose the smallest sound solution that leaves every published signature, name and data shape intact, and report it in design_deviations. Never diverge silently and never change something other packages rely on.
2. A package of the same round that does not exist yet in your branch: program against its signature in the design; in tests use a small fake that implements exactly that signature, and put the comment "INTEGRATIE: vervang deze nep door <module>" next to it so the integration step can swap in the real thing. Report every fake in fakes_for_neighbours.
3. Evidence: everything that comes from a mock provider or a simulated response is recognisable as such in the data (and on screen where your package has screens); nothing mock is ever presented as real AI output or as real illustration quality. No test and no default code path may make a network call or a paid call; real provider adapters are tested only against simulated responses. Secrets come only from environment variables and are never logged, stored or shown.
4. Model fallback only after a technical failure (connection error, time-out, HTTP 5xx, overload, rate limit after the retries); a refusal or a safety or privacy block is NEVER retried on another model and ends as a rejected call that blocks the job for a human. Every model switch is recorded with its reason and the model version that actually served the call.
5. Tests: every public function and every rule gets a test that would fail without it; also the failure paths (invalid input, wrong state, repeated call, crash halfway and resume, two projects side by side). Layout or screen work is also LOOKED at (rendered pages with engine.preview.rasterize; screens in a real headless browser) and you report what you saw.
6. Run the full suite and the parked stress tests in your worktree before you report, and give the exact numbers. The suite must be green.
` + COMMIT

const res = await gatedTwo(P.id, P_BUILD, ATTACK, 'Pakket')
return { unit: res.unit, approved: res.approved, rounds: res.rounds, impl: res.impl, verdicts: res.verdicts, committed: res.committed, worktree: WT, branch: BRANCH }
