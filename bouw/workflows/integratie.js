export const meta = {
  name: 'integratie',
  description: 'De gecontroleerde pakketten van een ronde een voor een samenvoegen in de hoofdtak, daarna onafhankelijk controleren of de modules op elkaar aansluiten en of de hele productieketen loopt',
  phases: [
    { title: 'Integratie', detail: 'pakkettakken een voor een mergen met na elke merge de volledige tests' },
    { title: 'Samenhang', detail: 'onafhankelijke controle van de contracten tussen modules en een volledige mock-productie, met herstelrondes' },
  ],
}

const SCRATCH = args && args.scratch
const MAIN = args && args.main_tree
const VPY = (args && args.venv_python) || (/^[A-Za-z]:[\\/]/.test(MAIN || '') ? '.venv/Scripts/python.exe' : '.venv/bin/python')
const VPIP = VPY.replace(/python(\.exe)?$/, 'pip$1')
if (!SCRATCH || !MAIN) throw new Error('args.scratch (werkmap buiten de repository) en args.main_tree (hoofdmap van de repository) zijn verplicht; zie bouw/LEESMIJ.md')
const ROUND = args.round
const BRANCHES = args.branches
const REPORTS = args.reports || '(read the reports in the file the lead names in the note above)'
const STAND = args.stand || '(no note was passed; read docs/IMPLEMENTATIELOGBOEK.md)'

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
- Repository: ${MAIN} (branch claude/relaxed-bohr-f9c2vn). Use the virtualenv python: ${MAIN}/${VPY}. Full test suite: "cd ${MAIN} && ${VPY} -m pytest -q". Parked stress tests: "${VPY} -m pytest tests/adversarial -q".
- The project's CLAUDE.md applies in full. In particular: identifiers English; comments, docstrings, error messages, UI text and documentation Dutch; all SQL lives in core/; a schema change is a NEW migration file and an applied migration is never edited; one service method = one transaction + one row in the events log; input errors are a ValidationError with a Dutch text; new core/engine functionality gets tests; screens contain no SQL and no business rules; layout rules are also tested with a non-square page and LOOKED at.
- You work in the MAIN working tree ${MAIN} on the main branch. No other agent changes this tree while your workflow runs; the package worktrees under ${SCRATCH}/wt/ are finished and must not be changed. Never run 'git add -A', 'git add .', 'git commit -a', 'git stash', 'git reset', 'git checkout -- <path>', 'git clean', 'git rebase' or 'git push', and never rewrite history (no amend).
- Scratch files (probes, logs, temporary data directories, rendered pages) go under ${SCRATCH}/impl/<your-label>/ and never into the repository.
- Privacy: never write names of real persons (the owner is always "de eigenaar"), no e-mail addresses, no API keys or other secrets, no Shopify CDN URLs. Only fictitious child data.
- No paid API calls, no calls to model providers, no orders, no deployments. Notion is READ-ONLY. Do not touch Shopify.
- Do not lower quality standards to get tests green. If you deliberately tighten previously tested behaviour, update the affected test and put a comment next to it with the concrete motivation.
- Write for a non-developer owner where text is user-facing: short, plain Dutch.
- Your final message is consumed by a script, not read by a human: return exactly the structured result that is asked for, with concrete facts (numbers, file paths), no pleasantries.
`

const COMMIT_HOW = `
How to commit (only where your task tells you to): other agents commit in the same repository at the same time, so never rely on the shared index. Write the message to a file in your scratch directory. Then run 'git add <path1> <path2> ...' followed by 'git commit -F <message file> -- <path1> <path2> ...' with exactly the same explicit paths (the pathspec makes git commit only these files, whatever else happens to be staged). The message is Dutch: a short subject line and a body that says in plain language what changed and why. It must end with exactly the attribution lines for commit messages that your own session's instructions prescribe (copy them literally; if your session prescribes none, add none).
Do not push, amend or rebase. Mention no model name anywhere else. If the commit fails on an index lock, wait ten seconds and try again. After committing, check with 'git show --stat HEAD' that the commit contains exactly your paths.
`

const MERGE_SCHEMA = {
  type: 'object',
  properties: {
    summary: { type: 'string' },
    merged: { type: 'array', items: { type: 'object', properties: { branch: { type: 'string' }, merge_commit: { type: 'string' }, conflicts: { type: 'array', items: { type: 'string' } }, suite_after: { type: 'string' } }, required: ['branch', 'merge_commit', 'conflicts', 'suite_after'] } },
    not_merged: { type: 'array', items: { type: 'string' } },
    integration_edits: { type: 'array', items: { type: 'string' }, description: 'Uncommitted edits made after the merges (fakes replaced, wiring), file by file' },
    fakes_replaced: { type: 'array', items: { type: 'string' } },
    fakes_remaining: { type: 'array', items: { type: 'string' } },
    full_suite: { type: 'string' },
    adversarial_suite: { type: 'string' },
    problems: { type: 'array', items: { type: 'string' } },
  },
  required: ['summary', 'merged', 'not_merged', 'integration_edits', 'fakes_replaced', 'fakes_remaining', 'full_suite', 'adversarial_suite', 'problems'],
}

const P_MERGE = COMMON + `
TASK (label: integratie-ronde-${ROUND}). Integrate the finished packages of round ${ROUND} into the main branch. Every package was built in its own worktree and independently verified there; its verifier committed it on its own branch. Your job is the careful mechanical integration; an independent agent checks the result after you.

The packages, IN THE ORDER TO MERGE (reports of the builders and verifiers are below):
${BRANCHES.map((b, i) => (i + 1) + '. ' + b.id + ' — branch ' + b.branch + (b.note ? ' — ' + b.note : '')).join('\n')}

How:
1. Start: 'cd ${MAIN} && git status --short' must show a clean tree on branch claude/relaxed-bohr-f9c2vn (if not, stop and report it in problems). Run the full suite once as a baseline.
2. For each branch in order: 'git merge --no-ff --no-edit <branch>' (a merge commit; the message may stay the default one but must end with the attribution lines described below — so use: git merge --no-ff -F <message file> <branch>, with a Dutch message "Pakket <id> geïntegreerd (ronde ${ROUND})" plus a short body and those attribution lines). If there is a conflict: resolve it by keeping BOTH sides' intent — the design document says which package owns a shared file and which lines the others contribute; never drop a test, a check or a rule from either side; never "resolve" by taking one side wholesale without reading the other. Then finish the merge commit. After EVERY merge run the full suite; if it is red, find out why (usually two packages disagreeing on a name or shape) and repair it with the SMALLEST change, guided by the design document as the contract; leave such repairs UNCOMMITTED and list them in integration_edits.
3. After all merges: replace the fakes marked "INTEGRATIE:" by the real neighbour wherever both sides now exist (keep a fake only where the real thing belongs to a later round; list what remains). Do the wiring the design assigns to integration (for example registering services in core/backend.py or a menu entry) only if no package owned it. Leave these edits UNCOMMITTED and list them.
4. If a package needs a new dependency: 'cd ${MAIN} && ${VPIP} install -e ".[dev]"' so the main virtualenv has it.
5. Run the full suite and the parked stress tests; report exact numbers. Do not weaken or skip any test to get green; a real disagreement between packages that you cannot repair with a small change goes into problems, with the two places that disagree.
Reports of the packages:
${REPORTS}
` + COMMIT_HOW

const CHECK_SCHEMA = {
  type: 'object',
  properties: {
    verdict: { type: 'string', enum: ['approved', 'rejected'] },
    verified_ok: { type: 'array', items: { type: 'string' } },
    findings: { type: 'array', items: { type: 'object', properties: { id: { type: 'string' }, severity: { type: 'string', enum: ['blocker', 'major', 'minor'] }, title: { type: 'string' }, reproduction: { type: 'string' }, expected: { type: 'string' }, actual: { type: 'string' }, location: { type: 'string' } }, required: ['id', 'severity', 'title', 'reproduction', 'expected', 'actual', 'location'] } },
    contracts_checked: { type: 'array', items: { type: 'string' }, description: 'Every hand-over between modules you traced: producer -> consumer, what, and the result' },
    end_to_end: { type: 'string', description: 'What the end-to-end mock production did, step by step, and where it stops in this round' },
    evidence: { type: 'array', items: { type: 'string' }, description: 'demonstrably working / simulated / unproven product quality, per capability of this round' },
    suite_results: { type: 'string' },
    could_not_verify: { type: 'array', items: { type: 'string' } },
    commit: { type: 'string' },
  },
  required: ['verdict', 'verified_ok', 'findings', 'contracts_checked', 'end_to_end', 'evidence', 'suite_results', 'could_not_verify', 'commit'],
}

const P_CHECK = (merge, recheck) => COMMON + `
TASK (label: samenhang-ronde-${ROUND}). You are the independent checker of the INTEGRATED result of round ${ROUND}. The packages were verified one by one on their own branches; nobody has yet checked whether they fit TOGETHER. That is your job, and it is the owner's first concern: the coherence between the modules and the complete end-to-end production chain. You did not build or merge any of this.
${recheck ? 'THIS IS A RE-CHECK AFTER A FIX. First reproduce every earlier finding below and confirm it is really fixed; then look afresh for regressions.\nEARLIER FINDINGS:\n' + recheck + '\n' : ''}
REPORT OF THE INTEGRATION (and of any fixer):
${merge}

What to do:
1. The state: 'git log --oneline -30', 'git status --short' and 'git diff' in ${MAIN}. Read the uncommitted integration edits completely; judge every conflict resolution of the merge commits ('git show <merge commit>' shows the resolution): was anything of either side lost (a test, a check, a rule, a menu entry, a registered service)?
2. Contracts between modules: for EVERY hand-over between packages of this round and between this round and what existed before — find the producer and the consumer in the code and compare names, parameters, types, keys, status values and data shapes with each other and with docs/ONTWERP-PRODUCTIE-ENGINE.md. Do not rely on unit tests that use fakes: call the real producer and feed its real output to the real consumer in a probe script. List every hand-over you traced in contracts_checked.
3. The end-to-end chain: run a complete mock production from the stable entry point as far as the system reaches after this round (from a fictitious confirmed intake submission towards AWAITING_HUMAN_REVIEW; use the demo command if it exists already), in a temporary KINDERBOEK_DATA_DIR, with the mock providers, with paid calls disabled and without network. Describe step by step what happened, which rows and files were produced, and exactly where the chain stops in this round and why. Then repeat it: resume after a simulated crash; run the same submission twice (idempotency); run two different orders with equal content (must not be merged). Look at any produced pages or screens (engine.preview.rasterize / a real headless browser) and describe them.
4. The rules that span modules: the layering of CLAUDE.md (lab -> orchestrator -> engine -> services/core; all SQL in core/; the engine without storage of its own; screens without business rules); one transaction plus one events row per write; migrations only added (no migration file that exists in the last pushed commit may differ) and numbered without gaps or duplicates; the three evidence labels; mock output recognisable everywhere; model fallback only for technical failures and every switch recorded; no secret anywhere; no real person's name or e-mail address.
5. Run the full suite and the parked stress tests; report exact numbers and every XPASS. Check test honesty across the round: 'git diff <last pushed commit> -- tests/' — was any existing test weakened or removed without a concrete motivation?
You may not change files under src/ or tests/. Probe scripts go in your scratch directory.

THE GATE. "blocker" = the packages do not fit together, the chain breaks where it should run, wrong or unsafe behaviour, data loss, or a red suite. "major" = a real defect or gap that must be fixed before the next round builds on this. "minor" = everything else.
- NO blocker and NO major and the full suite green: commit the uncommitted integration edits (exactly those files; Dutch message "Ronde ${ROUND}: pakketten op elkaar aangesloten" with a body that says what was connected and what you verified). If there is nothing uncommitted, commit nothing. Answer verdict "approved" with the commit hash or "none - niets te committen".
- Otherwise: do NOT commit. Answer verdict "rejected".
Return every finding with an exact reproduction, expected and actual behaviour and the file and line responsible.
` + COMMIT_HOW

const FIX_SCHEMA = {
  type: 'object',
  properties: {
    summary: { type: 'string' },
    files_changed: { type: 'array', items: { type: 'string' } },
    fixed: { type: 'array', items: { type: 'string' } },
    not_fixed: { type: 'array', items: { type: 'string' } },
    design_document_updates_needed: { type: 'array', items: { type: 'string' } },
    full_suite: { type: 'string' },
  },
  required: ['summary', 'files_changed', 'fixed', 'not_fixed', 'design_document_updates_needed', 'full_suite'],
}

const P_FIX = (merge, findings) => COMMON + `
TASK (label: herstel-samenhang-ronde-${ROUND}). An independent checker examined the integrated result of round ${ROUND} and rejected it. Fix its findings: every "blocker" and "major"; "minor" when it is cheap; say why for anything you do not fix. First reproduce each finding; if one is wrong, say so with evidence instead of changing code. The design document docs/ONTWERP-PRODUCTIE-ENGINE.md is the contract between the modules: when two modules disagree, make the one that deviates from the design follow it; if the design itself is wrong, fix both modules consistently and list the needed correction of the design in design_document_updates_needed (do not edit the design document yourself). Add a regression test for every fixed finding — preferably a test that exercises the REAL hand-over between the modules, not a fake. Run the full suite and the parked stress tests; report exact numbers. Leave everything uncommitted: the checker verifies again and commits.
REPORT OF THE INTEGRATION SO FAR:
${merge}
FINDINGS:
${findings}
`

const blockingC = (v) => !v || v.verdict !== 'approved' || (v.findings || []).some(f => f.severity === 'blocker' || f.severity === 'major')

phase('Integratie')
const merge = await agent(P_MERGE, { label: `integratie-ronde-${ROUND}`, phase: 'Integratie', schema: MERGE_SCHEMA })
let report = JSON.stringify(merge, null, 1)
phase('Samenhang')
let check = await agent(P_CHECK(report, ''), { label: `samenhang-ronde-${ROUND}`, phase: 'Samenhang', schema: CHECK_SCHEMA })
let rounds = 0
const fixes = []
while (blockingC(check) && rounds < 3) {
  rounds += 1
  const findings = JSON.stringify(check ? check.findings : 'the checker returned nothing: check the integration yourself', null, 1)
  const fix = await agent(P_FIX(report, findings), { label: `herstel-samenhang-ronde-${ROUND}-${rounds}`, phase: 'Samenhang', schema: FIX_SCHEMA })
  fixes.push(fix)
  report = report + '\n--- herstel ' + rounds + ' ---\n' + JSON.stringify(fix, null, 1)
  check = await agent(P_CHECK(report, findings), { label: `samenhang-ronde-${ROUND}-hercontrole-${rounds}`, phase: 'Samenhang', schema: CHECK_SCHEMA })
}
if (blockingC(check)) log(`LET OP: de samenhang van ronde ${ROUND} is na ${rounds} herstelronde(s) nog niet goedgekeurd`)
return { round: ROUND, approved: !blockingC(check), rounds, merge, fixes, check }
