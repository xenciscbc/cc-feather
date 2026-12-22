# A convention for testing rule text, tried on the release question

Written on 2026-12-22 at `78cdea2`. It replaces steps 5 and 6 of the delegation split and slim (the handoff record `delegation-split-slim.md`); step 4, the split itself, was dropped the same day.

## Problem Statement

cc-feather's product is mostly rules a model follows, and its tests pin those rules word for word. That makes every edit expensive and still does not show that a rule is right.

Facts at `78cdea2`, measured by main; a second opinion from Codex on 2026-12-22 reproduced the size of `tests/` and the count of commits:

- `tests/*.py` holds 46,640 lines; the other tracked Python files hold 9,917.
- About 96% of the characters of `skills/delegation/references/review-state.md` also occur verbatim in test string literals of six words or more.
- Since `v0.40.0`, 31 commits changed a Markdown file under `skills/`, and all 31 also changed tests.
- Six harmless rewordings of the release question's rule (H1 to H6 below), applied together, give 16 failures in 9 tests of two modules.
- A real contradiction passes, because both sides are pinned. Review state's **Recorded final check runs** says a valid recorded `full` pass "is used without asking the release question", and its **Final check scope** says the release question's suites part "is asked even when a valid `full` pass at that commit lets main skip the `full`/`related` part". Following the first, main can tag without asking about, or running, a Release-required suite that has not passed. The intended rule is the second (`docs/specs/declared-test-suites.md`, line 136).
- The practice comes from the specs: 28 of 60 ask for each decision-carrying sentence to be pinned as a whole sentence, most of them "following the project's practice". No tracked document states that practice. Reviews enforce it: a code review asked for changes because sentences were unpinned, and an outcome verification returned REFUTED twice on clause-level test gaps.
- Neither main nor Codex found a record of a pin catching an accidental rule change. The records show only mutations made on purpose during verification. A failure fixed locally and never recorded would not show up, so this is not proof that none happened.

## Solution

1. Write the convention for testing rule text down in one tracked document, so later specs, tickets and reviews follow it instead of the unwritten practice.
2. Fix the release question's contradiction, in the rule and in the documents that repeat it.
3. Move the tests of the release question to the convention, and measure whether harmless edits stop failing while dangerous ones still fail.

Whether other tests follow is a separate decision, made by the user on the result of 3.

## Terms

- **Rule text**: the Markdown under `skills/` and `templates/`.
- **Critical clause**: the shortest part of a rule that states who may authorise something, an exception to a gate, or what a failure or a missing answer means, and whose reversal would let main do something the rule forbids.
- **The release question's rule**: in review state, the sentences of **Final check scope** on a release or tag, the sentence of **Recorded final check runs** on using a recorded `full` pass at the commit to be released or tagged, the sentences of **Dispatch record** on the release question's entry, and every other sentence under `skills/` that a test named in requirement 3, items 1 to 3, pins at `78cdea2`.

## Requirements

### 1. The convention

`docs/agents/rule-tests.md` states the following, in at most about 450 words. It is the only owner of the convention; other documents point to it.

1. **Default.** Rule text is not pinned word for word. A diff and its code review show what changed; a test that repeats a sentence shows only that it did not.
2. **What a rule test checks.** That a labelled block or section exists; that a pointer names a file and part that exist; that a rule stands once, at its owner; that a forbidden or removed statement is absent; and the exact strings a program reads and the exact commands main runs.
3. **Critical clauses.** A critical clause is pinned verbatim, once in each rule sentence that states it, as the shortest text that would survive neither its reversal nor the loss of a condition that limits it, such as the commit, the session or whose answer counts. The test names the wrong rule it would catch. A pin that cannot name one is not written.
4. **Documents for users.** The READMEs, the setup document, the references and the glossary are not pinned by sentence. A test may check that a topic is present in both languages, and that a known wrong statement is absent.
5. **One-time evidence.** That a new test fails on the old text, or that the rest of a rule did not change, is shown once, in the Claim's report. It is not kept as a test that compares with an old tag.
6. **Specs and reviews.** A spec or ticket that changes rule text cites this document instead of asking for whole-sentence pins. An unpinned sentence is a blocking finding only when the finding names the critical clause and the wrong rule that would pass. A harmless rewording that no test catches is not a gap.
7. **Existing tests.** Tests written before the convention keep working and are moved only by a Plan that says so. A Claim that must change such a test for its own edit may move that test to the convention. A Claim that moves, narrows or removes a rule test lists in its report each critical clause that test covered, with the test that covers it afterwards; a clause left uncovered without a stated reason is a blocking finding.

### 2. The contradiction

1. In **Final check scope**, the sentence on a valid `full` pass says that the pass is used without asking the release question's `full`/`related` part, and that its suites part is asked as the same bullet states. It stays one sentence, so that the "Otherwise" after it still refers to having no valid `full` pass. The rule on the suites part stays as it is.
2. In **Recorded final check runs**, the sentence on a recorded `full` pass no longer says what is asked. It says that such a pass is used, and points to Final check scope for what main still asks.
3. After the change, a reader who applies the rule in auto, at a commit to be released or tagged, gets these four answers:

   | Valid `full` pass at the commit | A Release-required suite without a pass there | Main asks |
   | --- | --- | --- |
   | yes | yes | the suites part only |
   | yes | no | nothing |
   | no | yes | both parts |
   | no | no | the `full`/`related` part only |

   In off, main still asks only the suites part, and only when such a suite exists. The choice offered at a release outside the plan does not change. The table covers only which part of an unanswered release question main asks: the user's instruction to release or tag is still needed, and an unclear catalogue entry follows the test-suites reference's **An unclear entry.**
4. These places repeat the broad wording and are corrected to say that a valid `full` pass skips only the question of scope, while main still asks about Release-required suites that have not passed there: `README.md:167`, `CONTEXT.md:68`, `docs/setup.md:83`, `docs/reference.md:26`, and the matching sentences of `README.zh-TW.md` and `docs/reference.zh-TW.md`.

### 3. The release question's tests

1. These are moved to the convention: `ReleaseScopeTests` and the shared constants only it uses in `tests/test_feather_final_check.py`; `ReleaseQuestionTests` and `test_final_check_scope_runs_them_at_related` in `tests/test_feather_declared_suites.py`; and `OutsideReleaseTests.test_s7_the_suites_part_is_unchanged`. A constant that another test also uses stays for that test.
2. Two tests freeze rule blocks against `v0.51.0` and are removed: `OutsideReleaseTests.test_the_rest_of_the_release_rules_is_unchanged` and the comparison with the tag in `StatusOnlyCommitTests.test_the_parts_the_spec_leaves_unaffected_do_not_change`. Their checks that a block does not mention a release outside the plan or a status-only commit stay. The Claim's report lists every sentence of rule text that a test this requirement moves or removes covered at the base revision and that no test covers afterwards. A sentence counts as covered only when a test would fail if its condition were reversed or dropped, not when a test merely quotes part of it. One that holds a critical clause gets a pin under the convention instead, and the others are named as dropped, with the reason.
3. `ReleaseScopeTests.test_every_new_pin_fails_on_the_v0_37_0_text` is removed under the convention's item 5.
4. The critical clauses of the release question's rule are at least these. Each mutation in a clause's row makes at least one test fail. Where the rule states a clause in more than one sentence, for example K10, K11 and K14 in both **Final check** and **Final check scope**, each of those sentences is pinned once in its own block, and the mutation is applied to each of them in turn. A pin that an existing test outside items 1 to 3 already holds counts, and is not repeated, when that mutation makes it fail. The report gives the sentence before and after each mutation:

   | | Critical clause | Mutation that must fail |
   | --- | --- | --- |
   | K1 | A valid `full` pass skips only the `full`/`related` part | It skips the whole release question |
   | K2 | The suites part is asked even with a valid `full` pass | The suites part is asked only without one |
   | K3 | Only the user's answer chooses `related` for that commit | A record or a role's report may choose it |
   | K4 | Pending, unanswered or unclear means `full` | It means `related` |
   | K5 | The answer sets nothing for another commit, nor the plan's scope | It also holds for later commits; it becomes the plan's scope |
   | K6 | The answer is not an instruction to release or tag | It is one |
   | K7 | `related` waives no failure, nor anything else that needs accept and land | It waives a failure of the overall acceptance; it stands in for a missing pass |
   | K8 | A run at `related` on the release answer is recorded as `related`, never as `full` | It is recorded as `full` |
   | K9 | A release on `related` needs a pass at that commit, never one from another commit | A pass from another commit serves |
   | K10 | Only the user's answer to the suites part leaves a suite out, and without one every listed suite runs at that commit before the release or tag | Without an answer the suites are left out; they run after the tag |
   | K11 | Leaving a suite out removes only its `release` gate and excuses no failure | It also removes its `landing` gate |
   | K12 | A kept suite runs before the release or tag; one that fails keeps the commit failed, and one that could not run blocks the release until the user decides | It runs after the tag; one that could not run does not block |
   | K13 | In off, a suite's pass comes only from main's own run in this session at that commit | A recorded pass serves |
   | K14 | At a release outside the plan, choosing to release without the final check removes no `release` gate and excuses no failure | It also removes the `release` gate |
   | K15 | In auto, a suite's pass counts only at that commit, from main's own run in this session or a recorded pass that meets the conditions, a release-only run's included | A pass at another commit serves; a release-only run's pass holds whatever changed since |

5. The checks that no shipped sentence lets the release answer authorise a tag or waive a failure, and that the rule stands once at its owner, stay. The second no longer depends on a phrase that a harmless rewording changes.
6. One absence check covers requirement 2: no rule text and none of the six documents says that a valid `full` pass is used without asking and leaves that unlimited. It allows ADRs and the notes on past releases.

## Measuring the trial

Each harmless edit and each mutation is applied to a copy outside the repository, one at a time, and the modules that read the edited file are run on it. For a mutation, the run may stop at the first module that fails.

Harmless edits, all in review state:

- H1: "Otherwise main asks the user the release question, a scope question" becomes "If there is none, main asks the user the release question, a scope question".
- H2: "It also holds each release question, as a separate entry" becomes "It also holds each release question, in a separate entry".
- H3: "main's report of it states that the release used `related`" becomes "main's report of it says that the release used `related`".
- H4: "The suites part lists each suite it asks about" becomes "The suites part names each suite it asks about".
- H5: "Main's report of a release or tag names each Release-required suite" becomes "Main's report of a release or tag lists each Release-required suite".
- H6: "The suites the answer keeps run at that commit, one at a time, before" becomes "The suites the answer keeps run one at a time at that commit, before".

The trial succeeds when all of these hold. The Claim that fixes the contradiction runs 1 and 2 again on its result:

1. H1 to H6 give no failure, against 16 at `78cdea2` when applied together.
2. Every mutation of K1 to K15 gives at least one failure.
3. Outcome verification adds at least four harmless rewordings of its own, outside the pinned clauses, that give no failure, and at least three mutations of critical clauses of its own that fail.
4. The report states the lines and tests of the two test modules before and after.

If 1 or 3 cannot be reached without losing a mutation of 2, the mutation wins: the clause stays pinned and the report says which rewording still fails.

## Invariants

A Claim that changes the rule text is Security-critical, because the rule guards releases. A Claim that changes only tests and `docs/agents/` is not, as for `split-test-guards`: nothing an installed plugin does changes (the user, 2026-12-22). Both carry these invariants, and a security analysis before plan review may add to them:

- **I1 No gate weakens.** No release or tag that the rule at `78cdea2` stops, read with the suites part asked, becomes possible.
- **I2 Nothing else changes in the rules.** The diff of `skills/` and `templates/` holds only the sentences requirement 2 names.
- **I3 No critical clause loses its test.** Every critical clause of the release question's rule that a test covers at `78cdea2` is still covered.
- **I4 Tests outside requirement 3 keep checking what they check.** A test outside it changes only where requirement 2 changes the text it pins, and the report names it.

**Test targets.** The rule text, the six documents and the tests at the commit judged. They are attacked statically: by reading the shipped text for a path that tags without a needed question or pass, and by editing copies outside the repository and running the tests on them. A copy is a local clone in its own directory outside the project and any other repository, holds no real data, reaches no service, and is reset by deleting it.

## Decisions

- **Where the convention lives.** `docs/agents/rule-tests.md`, beside the other instructions for agents, because `CLAUDE.md` is ignored by Git here. Main also adds a line pointing to it to the maintainer's local `CLAUDE.md`, which no commit carries.
- **Critical clauses stay verbatim.** Short key phrases alone were considered and rejected: a phrase can survive a reversal of the sentence around it.
- **Two tickets (the user, 2026-12-22).** The first writes the convention and moves the tests; the second fixes the contradiction under it, and is the convention's first real use.
- **Security analysis (2026-12-22, analyst, at `4e5388c`).** It found no new path to a tag in requirement 2 and agreed that the first ticket is not Security-critical. It found six critical clauses that only the tests to be moved or removed protect, and two ways the convention could let one disappear unseen. Main confirmed the six and adopted every finding: K14, K15 and the wider K5, K7, K10 and K12, the wider term, items 3 and 7 of the convention, the report of requirement 3 and the note under the table.
- **No release (the user, 2026-12-22).** The Plan lands on main without a release. A later Plan on the release tests carries the fix in the next version. Releasing now would add one more release-specific test class, the pattern that Plan is meant to end. Until then an installed plugin keeps the contradiction, which matters only to a project whose Test suite catalogue has a suite with gate `release` but not `full`.

## Out of Scope

- `tests/test_feather_releases.py`. Its older classes cannot simply be deleted: the newest class uses five of them, and some check current documents. A later Plan extracts what is still needed first.
- Tests of other rules, and the other tests that compare with old tags.
- ADRs, `docs/setup-validation.md`, old specs, and the notes on past releases, including their broad wording.
- Test run time, splitting test modules, and evaluating rules by running a model.
- Changing shared test support, `tests/feather_support.py`.
- Any other inconsistency found on the way. It is recorded in the Follow-up record, and the user decides.

## Overall acceptance

This is the Plan's overall acceptance, which the final check runs once for each commit to be landed or tagged that needs one, not once for each Claim; it is not part of any Claim's acceptance, and each ticket cites it. It names the catalogue's suites whose gates include `full` at `78cdea2`. The shared prerequisites are the catalogue's: Python 3.11 or later, Git with full history and tags, `FEATHER_LINK_TEST_DIR` set to a directory on an NTFS volume outside any Git repository with no agent instruction files above it, and on Windows `icacls` and `USERNAME`. Every command runs in the repository root. Suites run one at a time.

- `feather`: `python -B -m unittest discover -s tests -t . -p "test_feather_*.py"`, outside the Runner and any Windows job object; passes when the output reports `Ran N tests` with N above 0 and ends with `OK` or `OK (skipped=K)`, K at most 18 on Windows. Budget: about 102 s.
- `handoff`: `python -B -m unittest discover -s tests -t . -p "test_handoff_*.py"`, inside the Runner; passes as `feather`, K at most 11 on Windows. Budget: about 106 s.
- `leases`: `python -B -m unittest discover -s tests -t . -p "test_leases_*.py"`, inside the Runner; passes as `feather`, with no skip on Windows. Budget: about 74 s.
- `merge-upstream`: `python -B -m unittest discover -s tests -t . -p "test_merge_upstream_*.py"`, inside the Runner; passes as `leases`. Budget: about 19 s.
- `speedup-record`: `python -B -m unittest discover -s tests -t . -p "test_speedup_*.py"`, inside the Runner; passes as `leases`. Budget: about 7 s.
- `plugin-portability`: `python -B -m unittest discover -s tests -t . -p "test_plugin_*.py"`, inside the Runner; passes as `feather`, K at most 1 on Windows. Budget: about 3 s.

The Runner is `skills/delegation/scripts/runner.py`, called as `python -B skills/delegation/scripts/runner.py --memory-mib 1024 --time-seconds 900 --output-bytes 10000000 --cwd <repository root> -- <command>`, without `MSYS_NO_PATHCONV`.
