# A test foundation for moving delegation rules

Step 3 of the delegation split and slim (the handoff record `delegation-split-slim.md`). Written on 2026-12-21 at `0a157d7`, after release 0.54.1 removed restatements.

## Problem Statement

Step 4 will move sections of `skills/delegation/references/review-state.md` into other files (planned: a `final-check.md` and a `landing.md` beside it, Execution into `resource-risk-runs.md`, and the five plan-change sections into `plan-review.md`) and change when main reads them. The rules are model instructions with no executable seam; the only automated check is the tests' pins. As they stand, the pins cannot tell a correct move from a broken one.

A read-only inventory at `0a157d7` (analyst, 2026-12-21; main checked the items cited here) and a second opinion (Codex, gpt-6.3-astra, 2026-12-21; main checked its cited facts) found:

- About 400 test references name a place as `review-state.md#<label>`, through about 20 resolvers. Some take the first matching line (`tests/feather_support.py`'s `review_rules_source`, `stop_threshold_source` and `post_fix_source`, `tests/test_feather_final_check.py`'s `place_text`, `tests/test_feather_repo_trust.py`'s `select`, which returns `""` when nothing matches); others require exactly one (`tests/test_feather_delegation_dedupe.py`'s `place_text`, the `bullet` helpers of `test_feather_declared_suites.py` and `test_feather_resource_floor.py`).
- `tests/test_feather_final_check.py`'s `place_text` matches `- **{label}` without the closing `.**`, so `Final check` also matches `Final check scope`; it is right today only because of line order.
- `resource-risk-runs.md` repeats two labels in one file: `Where it is kept.` (under two headings) and `At the end of the Plan.` (likewise), so a label alone does not name one place.
- A rule is not always one line: review state has a table (lines 7-14), unlabelled paragraphs (lines 16 and 22) and a bullet with indented alternatives and a continuation (`Implemented before plan review.`, lines 93-96); the procedures have numbered steps.
- Tests that read an old tag fix the path to `skills/delegation/references/review-state.md`. On a missing file or label some helpers fail, some return `""` and some skip; some tests deliberately allow a rule to be absent at the tag (`tests/test_feather_final_check.py`'s `test_every_new_pin_fails_on_the_v0_36_0_text`).
- About fifteen absence pins and "once at the owner, nowhere else" checks scan only review state or a fixed file list, so they would pass without checking anything once a section leaves review state. `tests/test_feather_final_check.py` and `tests/test_feather_resource_floor.py` already scan recursively in one check each.
- Pointer tests check fixed lists: `test_pointers_to_review_state_name_parts_that_exist` checks only that a named part exists somewhere in review state, and `test_every_explicit_read_pointer_resolves` only the "read … and follow it" form. Unlinked pointers in rule text ("as Final check describes", "Final check below", "within the Execution rules above") and "review state's X" in commands are not checked.
- The read sentences of `skills/delegation/SKILL.md` and the procedures are pinned whole; those of `skills/delegation/references/test-suites.md` (line 3) and `skills/merge-upstream/SKILL.md` (line 13) are not pinned.
- `tests/test_feather_resource_floor.py` freezes the resource-risk runs reference's `##` heading list and asserts exactly 15 links to it; such counts fail on a move without saying whether the new text is right.

Anthropic's skill authoring guidance adds a constraint for step 4: a reference reached only through another reference may be read only in part, so each file main must read at a decision is linked directly from an entry point, with its read trigger.

## Solution

Change the tests, and only the tests, so that step 4's move can be checked:

1. A shared rule index that names a place by its content, finds it in any delegation rule file at the working tree or at a revision, and tells a required place from one allowed to be absent.
2. The existing resolvers look rule text up through the index, so a moved rule is found without editing the pins that name it.
3. Absence and uniqueness checks scan every file they are meant to cover; frozen counts and lists check what they stand for.
4. Pointers in a bounded set of forms must resolve; every other positional reference is listed and reviewed.
5. A read-obligation matrix states, for each entry point and decision, which files main must read; each is linked directly from the entry point with a read sentence.
6. A move check that a later Claim can run with a map from source to destination, block by block.

No rule, template, command, role, script or document outside `tests/` and this spec changes. A check that finds a defect in the rules at `0a157d7`, such as a pointer that does not resolve, does not fix it: the Claim records it in its report and the Follow-up record, and main asks the user whether it becomes work of its own.

## Terms

- **Delegation rule files**: `skills/delegation/SKILL.md` and every `*.md` under `skills/delegation/references/`.
- **Entry points**: the delegation rule files' `SKILL.md`, the commands' `skills/*/SKILL.md` that point into the delegation rule files, `skills/setup/references/*.md`, and the installed guidance templates `templates/CLAUDE.md`, `templates/review-auto.md` and `templates/related-tests.md`.
- **Block**: one of a `- **<Label>.**` bullet with the indented lines and continuation lines that follow it; a table (consecutive lines starting `|`), each of whose rows can also be named by its first cell; an unlabelled paragraph, named by its opening words; a numbered step `N. ` with its continuation; and a `##` section, which holds the blocks under it.
- **Place name**: a block's label, opening (`@<opening>`) or step number (`step N`), optionally qualified by its `##` heading (`<heading> / <label>`) and, where a test asserts the place's file, by that file.

## Acceptance

No Claim changes any file outside `tests/` and `docs/specs/rule-test-foundation.md`, except the Follow-up record under `.feather/`. Every assertion that exists at `0a157d7` keeps checking what it checked, unless an item names the change and what replaces it.

### 01 The shared rule index

1. A new support module under `tests/` (not discovered as a test module) parses a Markdown text into blocks as Terms defines, and offers: `required(name, revision=None)`, which returns the one block the place name names in the delegation rule files (the working tree when `revision` is None, otherwise the files as Git holds them at that revision); `absent_or(name, revision)`, which returns that block or a value that says the place does not exist at that revision; and the list of all place names. Zero matches for `required`, several matches for either lookup, a Git failure to read a revision, and a revision that does not exist are four different, named errors; none of them is a skip or an empty text. A test that wants a skip for an unavailable tag decides so itself.
2. A name qualified by a file looks only in that file; an unqualified name looks in every delegation rule file. A label matches only the exact `- **<Label>.**` opening, never a prefix of a longer label.
3. Its own tests cover, on fixture texts: each block kind, including `Implemented before plan review.`'s indented lines and a table row; a heading-qualified name for the two repeated labels of `resource-risk-runs.md`; the four errors; a label that is a prefix of another (`Final check` and `Final check scope`); and a lookup at `v0.51.0` that finds `Final check` in `review-state.md` with no file named.
4. A test asserts that every place name is unique across the delegation rule files at the working tree, after heading qualification where a label repeats.
5. The related tests pass: the module's own tests, run as `python -B -m unittest -v tests.<module>` in the repository root with `FEATHER_LINK_TEST_DIR` set, outside the Runner; it passes when its output lists every new test id ending `... ok`, none skipped, and ends with `OK`. Since the Claim adds shared test support, the whole `feather` suite also passes, run as the Overall acceptance states.

### 02 The existing resolvers use the index

1. `review_rules_source`, `stop_threshold_source`, `post_fix_source`, `adversarial_retries_source`, `tests/test_feather_final_check.py`'s `place_text`, `tests/test_feather_delegation_dedupe.py`'s `place_text`, `tests/test_feather_repo_trust.py`'s `select`, the `bullet` helpers and every other resolver the Claim's report lists look up the text of a delegation rule file's block through the index. Their other conventions stay: glossary entries, README and reference rules, ADR parts, templates, a bullet's text after its label where a helper returns that.
2. A name that a test writes with `review-state.md#` still resolves while the block is in review state, and resolves through the index after a move; the Claim's report states how. Names are not rewritten in this Claim.
3. Every lookup at an old revision states whether the place is required or allowed to be absent there: required where the test checks preserved text, allowed where it checks that new text was absent (as `test_every_new_pin_fails_on_the_v0_36_0_text` does). A helper that returned `""` or skipped on a missing label keeps that outcome only where the test names it as allowed-absent; otherwise the test fails.
4. `tests/test_feather_final_check.py`'s prefix match is gone; a test shows that `Final check` names the Final check bullet, not Final check scope, whatever their order.
5. The full `feather` suite and the `merge-upstream` suite pass, run as the Overall acceptance states, with the same number of tests run as at `0a157d7` plus those the Claim adds; the Claim's report lists any test whose number of subtests changes and why.

### 03 Complete scopes and checks that state what they mean

1. Every absence pin and every "once at the owner, zero elsewhere" check on delegation rule text scans the delegation rule files and the entry points, found from the file system, not a fixed list; an exception names the file and the reason. This covers at least `tests/test_feather_commands.py` (the "not Security-critical" check), `tests/test_feather_review_rules.py` (no `Auto land.` label), `tests/test_merge_upstream_rules.py` (546-554), `tests/test_feather_delegation_dedupe.py` (`BARE_OTHER_OWNER` and the PATHS-based owner checks), `tests/test_feather_config.py` (5798-5803) and the fixed-list checks of `tests/test_feather_final_check.py` the inventory names; the Claim's report lists each check and its new scope.
2. A check that asserts a phrase occurs once in `review-state.md` asserts that it occurs once in the delegation rule files and names its owner block through the index.
3. `tests/test_feather_resource_floor.py`'s heading list and its count of 15 links become checks of what they stand for: each heading the test names exists in the reference, in that order; and each link to the reference resolves to it and names a part that exists there. The count is removed, with the Claim's report saying so.
4. A negative test shows, for one check of each kind, that a copy of a forbidden text placed in a file other than review state makes the check fail.
5. The related modules pass: each module the Claim changes, run as `python -B -m unittest -v tests.<module> ...` with `FEATHER_LINK_TEST_DIR` set, outside the Runner for `test_feather_*` and inside it for the others, as separate commands; each passes when its output lists every test the Claim adds or changes ending `... ok`, none skipped, and ends with `OK` or `OK (skipped=K)` with K no larger than at `0a157d7`.

### 04 Pointers resolve

1. A test finds, in the delegation rule files and the entry points, every pointer of these forms and checks that it resolves: a Markdown link to a delegation rule file, with any `'s <part>` after it; "review state's <part>" and "[review state](…)'s <part>"; "as <part> describes", "as <part> states", "as <part> defines" and "under <part>" where <part> is a place name. A part resolves when the index finds it in the file the pointer names, or, for a pointer that names no file, in the file that holds the pointer. A part list joined by "and" resolves part by part.
2. Every other positional reference in the delegation rule files ("below", "above", "earlier", "later", "the next", "the previous" and "this section" referring to text) is listed in a reviewed table in the tests, with the place it refers to as a place name or "not a reference" (for example "below" in a numeric comparison). A test fails when such a word appears outside the table, so a new one is reviewed.
3. The existing `RS_POINTERS`, `READ_POINTERS` and `NAMED_PARTS` checks stay, and their parts resolve through the index.
4. A negative test shows that renaming a label in a copy of the text makes the pointer check fail, and that a pointer moved to another file without its target fails.
5. Every pointer that does not resolve at `0a157d7` is recorded and reported as Solution states, not fixed; the test lists it as a known exception naming the record, so the suite passes and the exception is visible.
6. The related modules pass, as 03 item 5 states.

### 05 The read-obligation matrix

1. A table in the tests lists, for each entry point and each decision at which it tells main to read a delegation rule file (the read sentences of `skills/delegation/SKILL.md` and the procedures, `test-suites.md` line 3, `skills/merge-upstream/SKILL.md` line 13, `skills/adversarial-review/SKILL.md`, `skills/delegation-preview/SKILL.md`, `skills/stop-threshold/SKILL.md`, `skills/setup/references/stop-threshold.md`, and the installed guidance templates), the mode it applies in and the files main must read. At `0a157d7` the files are as the entry points state them; the Claim does not decide step 4's files.
2. A test asserts, for each row, that the entry point holds a read sentence for each file, with a direct link to it, at the place the row names; and, conversely, that every read sentence in the entry points has a row. A file reached only through another reference, with no row of its own, fails.
3. The read sentences of `test-suites.md` line 3 and `skills/merge-upstream/SKILL.md` line 13 are pinned whole.
4. A negative test shows that deleting one read sentence from a copy makes the matrix test fail.
5. The related modules pass, as 03 item 5 states.

### 06 The move check

1. A support function takes a base revision, a map from each moved block's place name to its destination file, and a list of allowed edits (new or changed read sentences and pointers, each as the exact old and new text), and checks: every block of the delegation rule files at the base is, at the working tree, in the file the map names or else in its original file; its text is byte-equal to the base text apart from the allowed edits; the blocks that share a destination keep their relative order from the base; and no block exists at the working tree that is neither at the base nor named as new in the allowed edits.
2. A test runs it with an empty map and `0a157d7` as base, and passes at the working tree; fixture tests show it fails on a block moved to an unmapped file, a changed word, a swapped order and an unlisted new block.
3. Step 4 fills the map and the allowed edits; this Claim adds no map.
4. The related modules pass, as 03 item 5 states.

### Commit order

01, then 02, then 03, 04, 05 and 06 in that order. Each later Claim uses the index of 01, and 02 to 06 change some of the same test modules, so each starts after the previous one has its passes. Each commit leaves the suite passing; the Plan lands as a whole at its end.

## Invariants

The Claims change no rule text, so main classifies them as not Security-critical: no runtime rule, template, command, role or tool changes, and the rules' gates read exactly as at `0a157d7`. Plan review checks that classification. The pins guard the gates' rules, so these invariants hold for every Claim:

- **I1 No check weakens.** Every assertion at `0a157d7` still fails on every text it failed on, except where an item names the change; a lookup that used to skip, return `""` or take the first match fails instead unless its test names the absence as allowed.
- **I2 No rule changes.** `git diff 0a157d7 -- skills templates` is empty at the end of each Claim.
- **I3 Negative tests are real.** Each negative test that items 03 to 06 require edits a copy of the text in memory or under `J:\gotmp\<descriptive directory>`, never the working tree, and fails without the check it demonstrates.
- **I4 No test lost.** Each suite runs at least as many tests as at `0a157d7`; a removed test or subtest is named in the Claim's report with what replaces it.

## Testing Decisions

- The index is tested on fixtures and on the real files; the real files at `0a157d7` must index without an ambiguity once heading qualification is applied.
- Pins are not rewritten: a pin's text and its place name stay, and only the way the place is found changes. Renaming `review-state.md#` names waits for step 4, where the move makes the old file name wrong.
- Positional words in prose cannot be resolved reliably by matching section names, so they are reviewed once and frozen in a table rather than parsed.
- Counting and freezing tests that only measure a number become checks of what the number stood for.

## Out of Scope

- Moving or changing any rule, read sentence, ADR or document: step 4 and later.
- Classifying the roughly 400 pins as lasting obligations or temporary wording: before step 5, if the user decides so.
- Scenario comparisons of main's decisions before and after the split: step 3b, a separate spec modelled on `docs/specs/delegation-dedupe.md`'s T2.
- Pointers in `docs/`, `CONTEXT.md` and the READMEs, which are not runtime rules.
- Fixing any defect the new checks find at `0a157d7`.

## Open decisions

- **Release.** The Plan changes only tests, so nothing an installed plugin does changes. Main proposes landing it on main without a release and releasing it with step 4; the user decides. If the user wants a release, a Claim 07 adds version 0.54.2 with a note in both READMEs and a `docs/setup-validation.md` entry, as 0.54.1 did.

## Overall acceptance

This is the Plan's overall acceptance, which the final check runs once for each commit to be landed or tagged that needs one, not once for each Claim; it is not part of any Claim's acceptance, and each ticket cites it. It names the catalogue's suites whose gates include `full` at `0a157d7`, each with its command and pass condition; the shared prerequisites are the catalogue's (Python 3.11 or later, Git with full history and tags, `FEATHER_LINK_TEST_DIR` set to a directory on an NTFS volume outside any Git repository, and on Windows `icacls` and `USERNAME`). Declared suites run one at a time.

- `feather`: `python -B -m unittest discover -s tests -t . -p "test_feather_*.py"`, in the repository root with `FEATHER_LINK_TEST_DIR` set, outside the Runner and any Windows job object; passes when the output reports `Ran N tests` with N above 0 and ends with `OK` or `OK (skipped=K)`, K at most 18 on Windows. Budget: about 102 s.
- `handoff`: `python -B -m unittest discover -s tests -t . -p "test_handoff_*.py"`, in the repository root with `FEATHER_LINK_TEST_DIR` set, inside the Runner; passes when the output reports `Ran N tests` with N above 0 and ends with `OK` or `OK (skipped=K)`, K at most 11 on Windows. Budget: Runner limits 1024 MiB, 900 s, 10 MB of output; about 106 s.
- `leases`: `python -B -m unittest discover -s tests -t . -p "test_leases_*.py"`, as `handoff`; passes when the output reports `Ran N tests` with N above 0 and ends with `OK`, with no skip on Windows. Budget: about 74 s.
- `merge-upstream`: `python -B -m unittest discover -s tests -t . -p "test_merge_upstream_*.py"`, as `handoff`; passes as `leases`. Budget: about 19 s.
- `speedup-record`: `python -B -m unittest discover -s tests -t . -p "test_speedup_*.py"`, as `handoff`; passes as `leases`. Budget: about 7 s.
- `plugin-portability`: `python -B -m unittest discover -s tests -t . -p "test_plugin_*.py"`, as `handoff`; passes when the output reports `Ran N tests` with N above 0 and ends with `OK` or `OK (skipped=K)`, K at most 1 on Windows. Budget: about 3 s.

The Runner is `skills/delegation/scripts/runner.py`, called as `python -B skills/delegation/scripts/runner.py --memory-mib 1024 --time-seconds 900 --output-bytes 10000000 --cwd <repository root> -- <command>`, without `MSYS_NO_PATHCONV`.
