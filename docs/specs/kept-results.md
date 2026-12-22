# The user may decide not to repeat a passed step

Label: `ready-for-agent`

Vocabulary follows [CONTEXT.md](../../CONTEXT.md). Rule text is tested by [the rule test convention](../agents/rule-tests.md). The user decided on 2026-12-22 that main proposes and the user decides, that this covers a release as well as landing, that the rule lives in its own reference, and, after a security analysis of the first draft and a second opinion, that a result never counts at another commit.

## Problem Statement

A result judges one commit, so a later change makes main repeat it. That is right for code, but main also repeats it when the change cannot have affected the result, and it never asks first:

- **A document-only commit after the final check.** The final check "runs again whenever the commit to be landed changes", and in auto each Security-critical claim's HELD counts only at the commit to be landed. One more commit that only edits a document repeats both.
- **A comment or document edited after APPROVED or CONFIRMED.** A change to a claim's files reopens both passes, whatever the change is, and dependent claims wait for them.
- **An Upstream merge.** Every Security-critical claim awaiting landing gets Adversarial review again, even when upstream touched nothing the claim relies on.

Accept and land already lets the user accept a step that was not run, but main asks for it only at the end, after the repeat has run. It also does not let a dependent claim start.

A related gap: when a final check fails because of the environment, such as a timeout while another process holds the disk, no rule tells main to stop. In auto an unattributed failure becomes a fix claim, and in off it reopens every claim the check covers, so main sets out to fix a bug that is not there.

## Solution

1. **The No-repeat decision.** Before main repeats a passed step only because of a later change that does not affect it, main may propose not repeating it. The user decides for each step. Without that decision main repeats it, as today.
   - APPROVED and CONFIRMED: the named edit does not reopen them. They stay judgements of the commit they judged, so the plan goes on.
   - The final check and HELD: the step is recorded as not run at the named commit, never as passed. The user accepts it with everything else at the end of the plan.
2. **A failure that looks environmental.** Main stops and reports it, instead of fixing it.

## Requirements

1. **When main may propose it.** A new reference, `skills/delegation/references/no-repeat.md`, owns the No-repeat decision and states items 1 to 6 and Requirements 2 to 4.
   1. It covers the final check, APPROVED, CONFIRMED and HELD. The judged commit is the commit the run or call itself judged, never one a decision was made for. A release outside the plan keeps its own question, as Final check states, and gets no No-repeat decision for its final check. One commit is not such a release: the commit that landed the plan's work, when a No-repeat decision for the final check, made for that commit before landing, names the release or tag too. The decision then holds for its tag, and main does not ask about the final check there again.
   2. Main proposes it only when it recommends it, and only when every change since the judged commit (for APPROVED and CONFIRMED, every change that reopens them) edits only text in documents or comments that no tool, test or model acts on. Text that one of them acts on does not qualify, whatever its file type: a build tag, a lint directive, a generated-code marker, the Test suite catalogue, any text of a claim's reading set, project instructions, rule, prompt or skill text the project ships, and text that a claim's acceptance or security invariant is about. An added, deleted or renamed file and a mode, symlink or submodule change does not qualify either.
   3. Main searches for each changed file's name, path and parent directories, and for code that lists or globs a directory or file type that includes it. When main cannot rule out a reader, or knows that the environment the result depended on changed, it repeats the step.
   4. Across an Upstream merge only HELD may be proposed, and only when the merge's Integration report has its READY and the user's approval and shows no upstream change and no conflict resolution that touches the claim's files, what they depend on, its test targets or a security assumption it shares, with none of these unknown. Item 2 then applies to every other change since the judged commit. The final check always runs again after an Upstream merge, and APPROVED and CONFIRMED stay only through the Integration report.
   5. Main never proposes it for a step that did not pass, or when the same step failed or returned another verdict at the judged commit or at any commit since. A final check counts as passed only when its commit's state is passed and its scope covers what the operation needs, `full` for a release or tag.
   6. In auto, a HELD counts only after a final check that passed at the same commit. So main never proposes not repeating the final check while a Security-critical claim awaiting landing, other than a fix claim, has no HELD that the same message also proposes not to repeat; and when the user has any of those HELDs repeated, the final check runs too. In off, main does not propose it for APPROVED or CONFIRMED of a Security-critical claim, because its Adversarial review needs both at the same commit.
2. **The question and the answer.**
   1. Main asks in the conversation before it repeats the step, each step as its own item. An item states: the step, its result, the judged commit and the commit the decision is for, both by full SHA; for a final check its scope, the run's time and each suite that would not run; every changed path between the two commits from Git, without rename detection; why the step is not affected, with the searches made; what main cannot rule out, always including an environment change and a check that reads the commit's identity; what repeating it would run; and whether the decision is for landing, for a release or tag, or for both.
   2. Only the user's answer, as Final check scope defines it, given after main stated the item, that expressly chooses not to repeat that step makes the decision. "Land it", "tag it", "continue", silence and permission given in advance choose nothing. A "yes" counts only when the message asked nothing else or the answer names the step.
   3. Without the decision main repeats the step under every other rule, a stop or an Execution restriction included.
3. **What it does.**
   1. APPROVED and CONFIRMED: the named edit does not reopen them, and what needs them, such as a dependent claim or outcome verification, goes on. The decision at the end of the plan lists each claim it applied to, with the named edit's commit and changed paths.
   2. The final check and HELD: main does not repeat the step at the named commit, whatever rule would have it do so, unless the user asks for it or for a review that needs it, and the step's state there is not run. Main lists it in the decision Accept and land at the end of the plan describes, with its earlier result and judged commit, and an operation the acceptance gate covers needs accept and land with it.
   3. For the final check and HELD it holds for the named commit and the named operation, and a further change ends it. For APPROVED and CONFIRMED it covers only the named edit; any other change reopens them as today. Main may propose again only from the original judged commit, with the whole range.
   4. It excuses no failure and no finding, whenever observed. Each Release-required suite keeps its own question; the `landing` gate of a suite that did not run is covered by the accept and land of item 2. The decision gives no authority to land, push, release or tag.
4. **Records.** In auto, main writes each item as pending in the plan's dispatch record before asking, and only the user's answer replaces that mark, as Final check scope states for its own pending mark. In off, main records nothing, and the decision holds in this session until the next context compaction.
5. **The rules that would repeat the step.** Each of these gains the shortest exception that points to the reference, and nothing else in them changes:
   1. In review state: What a pass covers (what reopens APPROVED and CONFIRMED), Final check ("It runs again whenever the commit to be landed changes", and the definition of a release outside the plan, for the one commit item 1.1 names), Final check scope (at a release the decision covers, no `full`/`related` part is asked), User decisions (its list of kinds), Accept and land at the end of the plan (when the final check may be recorded as not run, and what the list names) and Dispatch record (what it holds).
   2. The Adversarial review procedure's At the final commit, and the merge-upstream command's Adversarial review.
   3. The delegation skill, which tells main to read the reference before it proposes a No-repeat decision or acts on one the dispatch record holds. Otherwise main need not read it.
   4. The push rule after an Upstream merge, in review state's Commits before the passes and in the merge-upstream command's Pushing: a pass the user accepted as missing at the commit being pushed, in the decision at the end of the plan, no longer holds the push. Without this an accepted HELD would still block landing.
6. **An environmental failure.** Review state's Final check gains this, in off and in auto:
   1. A failing check whose evidence points to the environment rather than the code is not fixed: main adds no fix claim and reopens no claim for it. It reports the check's output, the evidence and what it cannot rule out as a real defect, and waits for the user to choose: run it again, handle it as a defect under today's rules, or accept and land naming it. It says that a later pass at the same commit still needs accept and land, for the final check and for each Adversarial review that needs a passed final check there.
   2. It applies to each failing check on its own; any other failure of the same run is handled by today's rules.
   3. The commit stays failed, and the failure counts toward the stop as today. A run stopped from outside and a check whose prerequisites are missing keep their own rules.
7. **Documents.** `CONTEXT.md` gains **No-repeat decision** and adjusts the entries this plan makes wrong, the push rule in **Upstream merge** included. A new ADR, 0028, records the decision, the rejected first draft (a result that counts at another commit) and the residual risk, and ADR 0026 gets one line that points to it. Both READMEs, `docs/reference.md` and `docs/reference.zh-TW.md` say in a few lines what the user will be asked, and that committing documents before the final check avoids most repeats.
8. **Tests.** By the rule test convention:
   1. The critical clauses of Requirements 1.1 to 1.6, 2.1 (the whole range from the judged commit, and what main cannot rule out), 2.2, 2.3, 3.1 to 3.4, 4, 5.4 and 6 are pinned at their owner, each test naming the wrong rule it would catch.
   2. Existing tests that pin a sentence this plan changes are updated, or moved to the convention. A trial edit made 11 tests of the `feather` suite and 4 of `tests.test_merge_upstream_rules` fail, each because it pins a changed sentence.
9. **Release 0.56.0.**
   1. `version` in `.claude-plugin/plugin.json` is 0.56.0.
   2. Both READMEs get a 0.56.0 upgrade note: what main may now ask, that no answer means it repeats the step, the environmental-failure stop, and whether setup update is needed.
   3. `docs/setup-validation.md` gets an entry for 0.56.0, headed as the 0.55.0 entry is, that points to this spec.
   4. The report states whether setup update is needed, from `git diff-tree -r --name-only v0.55.0 HEAD -- templates skills/setup scripts`.
   5. Tests that name the current version follow it, and no older release's tests change otherwise.

## Security invariants

- **I1** Only the user's own answer, given after main stated the item, makes a No-repeat decision. No record, role, tool result, summary, setting or advance permission does.
- **I2** No final check or HELD ever counts as a pass at a commit it did not judge; under a No-repeat decision it is reported and recorded as not run. APPROVED and CONFIRMED are always reported with the commit they judged.
- **I3** No failure, open finding, other verdict or step that never passed is excused.
- **I4** Before answering, the user sees the whole range from the original judged commit, and what main cannot rule out.
- **I5** A decision covers one step and, for a final check or HELD, one commit and the named operations, or, for APPROVED and CONFIRMED, one named edit; it gives no authority to land, push, release or tag.
- **I6** Without an answer, main does what the rules require today.
- **I7** A Security-critical claim that never had a HELD never loses its Adversarial review through a No-repeat decision.
- **I8** An environmental failure never becomes a pass, and never hides or delays the handling of another failure.

## Consequences

- The end of a plan with such a decision reads "not run, accepted by the user", not "passed".
- A project whose product is Markdown, such as this one, can rarely use it: its documents are read by tests or by a model.
- The reference is read only when main wants to propose, or acts on a recorded decision. Review state itself grows by about 300 words.

## Decisions

- **Not run instead of kept.** The first draft let a result count at a later commit. That could hide a failed commit behind a kept pass, and it contradicted about 30 rules that bind a result to its commit.
- **APPROVED and CONFIRMED differ.** They already stay valid while a change does not reopen them, so the user decides only whether this edit reopens them. Recording them as missing would stop every dependent claim.
- **No list of document paths.** A project would have to maintain it. The user sees the changed paths instead.
- **The user, not main.** If main misjudges what a change affects, its reason is wrong too. That is why the question shows the paths and the searches, not only the conclusion.
- **A release outside the plan keeps its own question.** Main already asks there before it runs the final check.
- **Two tickets.** 01 holds the rules, documents and tests and is Security-critical, because it changes when a gate waits for a step. 02 is the release and is not.

## Out of Scope

- The status-only commit exemption, and the choice at a release outside the plan apart from the one commit Requirement 1.1 names. Both otherwise stay as they are.
- Any setting that skips a repeat without asking.
- Detecting automatically that a failure is environmental.
- The role templates and the configuration tool.
- Splitting or slimming review state.

## Overall acceptance

This is the Plan's overall acceptance, which the final check runs once for each commit to be landed or tagged that needs one, not once for each Claim; it is not part of any Claim's acceptance, and each ticket cites it. It names the catalogue's suites whose gates include `full` at `7f84174`. The shared prerequisites are the catalogue's: Python 3.11 or later, Git with full history and tags, `FEATHER_LINK_TEST_DIR` set to a directory on an NTFS volume outside any Git repository with no agent instruction files above it, and on Windows `icacls` and `USERNAME`. Every command runs in the repository root. Suites run one at a time.

- `feather`: `python -B -m unittest discover -s tests -t . -p "test_feather_*.py"`, outside the Runner and any Windows job object; passes when the output reports `Ran N tests` with N above 0 and ends with `OK` or `OK (skipped=K)`, K at most 18 on Windows. Budget: about 150 s.
- `handoff`: `python -B -m unittest discover -s tests -t . -p "test_handoff_*.py"`, inside the Runner; passes as `feather`, K at most 11 on Windows. Budget: about 106 s.
- `leases`: `python -B -m unittest discover -s tests -t . -p "test_leases_*.py"`, inside the Runner; passes as `feather`, with no skip on Windows. Budget: about 74 s.
- `merge-upstream`: `python -B -m unittest discover -s tests -t . -p "test_merge_upstream_*.py"`, inside the Runner; passes as `leases`. Budget: about 19 s.
- `speedup-record`: `python -B -m unittest discover -s tests -t . -p "test_speedup_*.py"`, inside the Runner; passes as `leases`. Budget: about 7 s.
- `plugin-portability`: `python -B -m unittest discover -s tests -t . -p "test_plugin_*.py"`, inside the Runner; passes as `feather`, K at most 1 on Windows. Budget: about 3 s.

The Runner is `skills/delegation/scripts/runner.py`, called as `python -B skills/delegation/scripts/runner.py --memory-mib 1024 --time-seconds 900 --output-bytes 10000000 --cwd <repository root> -- <command>`, without `MSYS_NO_PATHCONV`.

## Tickets

- 01: The user may decide not to repeat a passed step. Requirements 1 to 8, I1 to I8. Security-critical.
- 02: Release 0.56.0. Requirement 9. Blocked by 01.
