# Test guards for splitting review state

Step 3 of the delegation split and slim (the handoff record `delegation-split-slim.md`). Written on 2026-12-21 at `0a157d7`. It replaces the spec `rule-test-foundation.md`, which plan review found READY but which the user and a second opinion judged too large for what step 4 needs; that spec is removed in the commit that adds this one.

## Problem Statement

Step 4 will move parts of `skills/delegation/references/review-state.md` into other files: Final check and Recorded final check runs into a new `final-check.md`, Accept and land at the end of the plan and the release rules into a new `landing.md`, Execution into `resource-risk-runs.md`, and Implemented before plan review, Claim changes, Deviation scope, Spec updates and Conversation plans into `plan-review.md`. The rules are model instructions with no executable seam; the tests' pins are the only automated check. A move breaks a presence pin loudly, which is safe: step 4 updates the pin. The danger is a pin that keeps passing, or a lookup that silently finds the wrong text.

Facts at `0a157d7` (an analyst inventory and two second opinions from Codex, gpt-6.3-astra, on 2026-12-21; main checked each fact cited here):

- Some resolvers take the first line that matches a label or return `""` when nothing does: `tests/feather_support.py`'s `review_rules_source`, `stop_threshold_source`, `post_fix_source` and `adversarial_retries_source`, `tests/test_feather_final_check.py`'s `place_text` and `tests/test_feather_repo_trust.py`'s `select`. `tests/test_feather_final_check.py`'s `place_text` matches `- **{label}` without the closing `.**`, so `Final check` also matches `Final check scope`; it is right today only because of line order.
- `resource-risk-runs.md` repeats two labels in one file (`Where it is kept.` and `At the end of the Plan.`, each under two headings), so a label alone does not name one place there.
- Tests that read an old tag fix the path `skills/delegation/references/review-state.md` (`tests/test_feather_final_check.py`'s `tagged_review_state`); on a missing file or label some helpers fail, some return `""` and some skip, and some tests deliberately allow a rule to be absent at the tag (`test_every_new_pin_fails_on_the_v0_36_0_text`).
- About fifteen absence pins and "once at the owner, nowhere else" checks scan only review state or a fixed file list; once a section leaves review state they pass without checking anything.
- `test_pointers_to_review_state_name_parts_that_exist` checks fixed pointers only, and `test_every_explicit_read_pointer_resolves` scans a fixed list of files. A link to a delegation rule file followed by "'s <part>" (about 210 occurrences) and "review state's <part>" (about 55) is otherwise not checked to name a part of the linked file.
- `tests/test_feather_resource_floor.py` freezes the resource-risk runs reference's `##` heading list and asserts exactly 15 links to it; such counts fail on a move without saying whether the new text is right.
- The read sentences of `skills/delegation/SKILL.md` and the procedures are pinned whole; those of `skills/delegation/references/test-suites.md` (line 3) and `skills/merge-upstream/SKILL.md` (line 13) are not.

Anthropic's skill authoring guidance adds a constraint for step 4: a reference reached only through another reference may be read only in part, so each file main must read at a decision is linked directly from an entry point, with its read trigger.

## Solution

Change the tests, and only the tests:

1. One exact lookup of a labelled rule block, used by the resolvers that take a first match, return `""` or match a label prefix, and stating at an old revision whether the block must exist.
2. Absence and owner checks scan every delegation rule file and entry point; frozen counts check what they stand for.
3. Every link to a delegation rule file with "'s <part>", and every "review state's <part>", names a part of the file it points to.
4. A table of read obligations: for each decision an entry point governs, the files main must read there, each with a direct read sentence.

No rule, template, command, role, script or document outside `tests/` and this spec changes. A check that finds a defect in the rules at `0a157d7` does not fix it: the Claim records it in its report and the Follow-up record, and main asks the user whether it becomes work of its own.

## Terms

- **Delegation rule files**: `skills/delegation/SKILL.md` and every `*.md` under `skills/delegation/references/`.
- **Entry points**: every `*.md` under `skills/` outside `skills/delegation/`, and every file under `templates/`, found from the file system.
- **Labelled block**: a `- **<Label>.**` bullet with the indented and continuation lines that follow it, up to the next line at the bullet's indentation or less; or a paragraph that opens with `**<Label>.**`.
- **Shared test support**: `tests/feather_support.py` and any other module under `tests/` that is not a test module.

## Acceptance

No Claim changes any file outside `tests/` and `docs/specs/split-test-guards.md`, except the Follow-up record under `.feather/`. Every assertion that exists at `0a157d7` keeps checking what it checked, unless an item names the change and what replaces it.

**Related tests**, as the items below cite them: each test module the Claim changes passes, run as `python -B -m unittest -v tests.<module> ...` in the repository root with `FEATHER_LINK_TEST_DIR` set, outside the Runner for `test_feather_*` and inside it for the others, as separate commands; each passes when its output lists every test the Claim adds or changes ending `... ok`, none skipped, and ends with `OK` or `OK (skipped=K)` with K no larger than at `0a157d7`. When the Claim changes shared test support, each suite the Overall acceptance names also passes, run as it states.

### 01 Exact rule lookup

1. Shared test support gains a lookup that takes a file of the delegation rule files, a label, an optional `##` heading and an optional revision (the working tree when none), and returns the one labelled block whose label is exactly that label, never a prefix of a longer one; with a heading, it looks only under that heading. It also takes a set of texts the caller supplies, for fixtures. No match, several matches, a revision that does not exist, a file missing at that revision and any other Git failure are five named errors, none of them a skip or an empty text; a caller may ask for "allowed absent", which turns no match and a missing file into a value that says so. Each revision's files are read once per process.
2. `review_rules_source`, `stop_threshold_source`, `post_fix_source`, `adversarial_retries_source`, `tests/test_feather_final_check.py`'s `place_text` and `tagged_review_state`, and `tests/test_feather_repo_trust.py`'s `select` find a labelled block of a delegation rule file through the lookup. Each returns what it returns at `0a157d7`, such as a bullet's first line or its text after the label, so no presence pin is checked against more text than before. A name a test passes keeps its file: `review-state.md#<label>` still looks in `review-state.md`.
3. Every lookup at an old revision states whether the block is required there or allowed to be absent: required where the test checks preserved text, allowed where it checks that new text was absent. A helper that returned `""` or skipped on a missing label keeps that outcome only where its test names the absence as allowed; otherwise the test fails.
4. Tests on supplied texts cover a bullet with indented lines and a continuation (as `Implemented before plan review.`), a bold-label paragraph (as `**At the final commit.**`), a heading-qualified label for the two repeated labels of `resource-risk-runs.md`, `Final check` and `Final check scope` in either order, each of the five errors and the allowed-absent value; and a lookup at `v0.51.0` finds `Final check` in `review-state.md`.
5. The related tests pass, as Acceptance states.

### 02 Complete scopes and checks that state what they mean

1. Every absence check and every "once at the owner, zero elsewhere" check whose scan of delegation rule text covers only `review-state.md` or a fixed list of delegation rule files scans the delegation rule files and the entry points, found from the file system, and keeps every other file it already scans, such as `CONTEXT.md` or the READMEs; an exception names the file and the reason. An absence pin scoped to one block is not changed. This covers at least `tests/test_feather_commands.py` (the "not Security-critical" check), `tests/test_feather_review_rules.py` (no `Auto land.` label), `tests/test_merge_upstream_rules.py` (lines 546-554), `tests/test_feather_delegation_dedupe.py` (`BARE_OTHER_OWNER` and the `PATHS`-based owner checks), `tests/test_feather_config.py` (lines 5798-5803) and `tests/test_feather_final_check.py`'s fixed-list checks; the criterion, not this list, decides what is covered, and the Claim's report lists each check and its new scope.
2. A check that asserts a phrase occurs once in `review-state.md` asserts that it occurs once in the delegation rule files and that the occurrence is in the block the check names.
3. `tests/test_feather_resource_floor.py`'s heading list and its count of 15 links become checks of what they stand for: each heading the test names exists in the reference, in that order; each link to the reference resolves to it, any part it names exists there, and at least one link is found. The count is removed, and the Claim's report says so.
4. A negative test shows, for one check of each kind, that a forbidden text placed in a file other than review state makes the check fail.
5. The related tests pass, as Acceptance states.

### 03 Pointers name parts of the file they point to

1. A test finds, in the delegation rule files and the entry points, every Markdown link to a delegation rule file followed by "'s ", and every "review state's " (any case) without a link, which points to `review-state.md`. The part it names is the longest label, `##` heading or `step N` of any delegation rule file that the text after "'s " starts with, ending at a word edge; that part must exist in the file pointed to, as a labelled block, a heading or a numbered step. Text that starts with no such name is checked against `NAMED_PARTS`' descriptive names, which map to a block of the file; otherwise it fails. So "'s Final check scope" fails on a file that holds only Final check.
2. `test_every_explicit_read_pointer_resolves` scans the delegation rule files and the entry points found from the file system instead of `PATHS`, and keeps `found > 0`; `RS_POINTERS`, `READ_POINTERS` and `NAMED_PARTS` stay.
3. Negative tests on supplied texts show that the check fails for a link to a file that lacks the part, for "'s Final check scope" on a file that holds only Final check, and for a new link in an entry point outside `PATHS`.
4. A pointer that does not resolve at `0a157d7`, after main has confirmed against the text that it names no existing part, is recorded and reported as Solution states, not fixed; the test lists it as a known exception naming the record.
5. Only the first part of a list ("'s Transitions and Stop threshold") is checked; the rest is left to step 4's review, as Out of Scope states.
6. The related tests pass, as Acceptance states.

### 04 Read obligations

1. A table in the tests lists, for each decision at which an entry point or a delegation rule file tells main to read a delegation rule file, the file that holds the read sentence, the labelled block, heading or opening that holds it, the read sentence itself, whole, the decision, the mode (off, auto or both) and the files main must read. It covers the read sentences of `skills/delegation/SKILL.md` and the procedures, `test-suites.md` line 3, `resource-risk-runs.md`, `skills/merge-upstream/SKILL.md` line 13, `skills/adversarial-review/SKILL.md`, `skills/delegation-preview/SKILL.md`, `skills/stop-threshold/SKILL.md`, `skills/test-speedup/SKILL.md`, `skills/setup/references/stop-threshold.md` and the installed guidance templates. At `0a157d7` the files are as the sentences state them; the Claim does not decide step 4's files.
2. A test asserts, for each row, that the place it names holds the row's sentence whole, so its wording of the decision and the mode is pinned, and that the sentence has a form of "read", "follow" or "use" (any case) and a direct reference to each file the row lists: a Markdown link to it or, in an installed guidance template, which cannot carry a relative link, `cc-feather:<skill>` or "the delegation skill's <name> reference".
3. Every delegation rule file except `SKILL.md` has at least one row whose holding file is an entry point or `skills/delegation/SKILL.md`, so no file is reachable only through another reference. A file that does not meet this at `0a157d7` is recorded and reported as Solution states, not fixed; the test lists it as a known exception naming the record.
4. Among the rows, the read sentences of `test-suites.md` line 3 and `skills/merge-upstream/SKILL.md` line 13, which no test pins at `0a157d7`, are pinned whole.
5. Negative tests on supplied texts show that deleting a row's read sentence fails, and that removing a file's only direct row fails item 3.
6. The related tests pass, as Acceptance states.

### Commit order

01, then 02, 03 and 04 in that order. 02 to 04 use 01's lookup and change some of the same test modules, so each starts after the previous one has its passes. Each commit leaves the suite passing; the Plan lands as a whole at its end.

## Invariants

The Claims change no rule text, so main classifies them as not Security-critical: no runtime rule, template, command, role or tool changes, and the rules' gates read exactly as at `0a157d7`. Plan review checks that classification. The pins guard the gates' rules, so these invariants hold for every Claim:

- **I1 No check weakens.** Every assertion at `0a157d7` still fails on every text it failed on, except where an item names the change; a lookup that used to skip, return `""` or take the first match fails instead unless its test names the absence as allowed.
- **I2 No rule changes.** `git diff 0a157d7 -- skills templates` is empty at the end of each Claim.
- **I3 Negative tests are real.** Each negative test edits a copy of the text in memory or in a `tempfile` directory, never the working tree, and fails without the check it demonstrates.
- **I4 No test lost.** Each suite runs at least as many tests as at `0a157d7`; a removed test or subtest is named in the Claim's report with what replaces it.

## Testing Decisions

- Pins are not rewritten and keep their file names: a pin's text and its place stay, and only the way the place is found changes. Step 4 rewrites the file of each pin whose block it moves, so a location assertion never passes by finding the block in another file.
- Presence pins that a move breaks fail loudly, which is safe; the Plan targets checks that would keep passing or lookups that find the wrong text.
- Lists, unlinked pointers and positional words in prose are not parsed: a grammar for them failed repeatedly in the replaced spec's plan review, and the cases a move breaks are bounded, so step 4 reviews them once.

## Out of Scope

- Moving or changing any rule, read sentence, ADR or document: step 4 and later.
- What step 4 does with the move itself: rewriting the file of each pin whose block moves, including whole-file checks bound to `review-state.md` (`tests/test_feather_config.py` lines 3506-3528 and 3778-3812, `tests/test_feather_final_check.py` lines 2441-2452); a one-time comparison that every moved block is byte-equal to its base text apart from listed edits, in its base order; and a one-time review of every reference to a moved block: links and generic pointers to the old file (such as `plan-review.md` line 22's pointer to Claim changes), every occurrence of a moved block's label, the later parts of pointer lists, and the outgoing references and positional words of the moved blocks.
- Which files a decision reads after the split, and whether a definition such as the user's answer moves to the core: step 4's ADR, which step 4 settles before it changes 04's table.
- How step 4 is reviewed: its spec compares the whole affected tree, the entry points included, against the base and the listed edits, so a change outside the moved blocks is found; reviews the mechanical relocation separately from the pointer and read-sentence edits; and completes the move comparison and step 3b's scenario comparison before the split lands.
- Migrating resolvers that already require exactly one match, and parts of the rules that step 4 does not move.
- Scenario comparisons of main's decisions before and after the split: step 3b.
- Pointers in `docs/`, `CONTEXT.md` and the READMEs, which are not runtime rules.
- Fixing any defect the new checks find at `0a157d7`.

## Decisions

- **Release.** The Plan changes only tests, so nothing an installed plugin does changes: it lands on main without a release, and step 4's release carries it, as the user decided on 2026-12-21 for the spec this one replaces. No Claim changes `.claude-plugin/plugin.json`, the READMEs or `docs/setup-validation.md`, and no tag is made.
- **Scope (the user, 2026-12-21).** After plan review of the replaced spec, the user questioned its pointer table; a second opinion (Codex, gpt-6.3-astra) found the index, the resolver migration, the full pointer inventory, the reverse read-sentence table and the general move parser larger than step 4 needs, and the user approved this narrower Plan.

## Overall acceptance

This is the Plan's overall acceptance, which the final check runs once for each commit to be landed or tagged that needs one, not once for each Claim; it is not part of any Claim's acceptance, and each ticket cites it. It names the catalogue's suites whose gates include `full` at `0a157d7`, each with its command and pass condition; the shared prerequisites are the catalogue's (Python 3.11 or later, Git with full history and tags, `FEATHER_LINK_TEST_DIR` set to a directory on an NTFS volume outside any Git repository, and on Windows `icacls` and `USERNAME`). Declared suites run one at a time.

- `feather`: `python -B -m unittest discover -s tests -t . -p "test_feather_*.py"`, in the repository root with `FEATHER_LINK_TEST_DIR` set, outside the Runner and any Windows job object; passes when the output reports `Ran N tests` with N above 0 and ends with `OK` or `OK (skipped=K)`, K at most 18 on Windows. Budget: about 102 s.
- `handoff`: `python -B -m unittest discover -s tests -t . -p "test_handoff_*.py"`, in the repository root with `FEATHER_LINK_TEST_DIR` set, inside the Runner; passes when the output reports `Ran N tests` with N above 0 and ends with `OK` or `OK (skipped=K)`, K at most 11 on Windows. Budget: Runner limits 1024 MiB, 900 s, 10 MB of output; about 106 s.
- `leases`: `python -B -m unittest discover -s tests -t . -p "test_leases_*.py"`, as `handoff`; passes when the output reports `Ran N tests` with N above 0 and ends with `OK`, with no skip on Windows. Budget: about 74 s.
- `merge-upstream`: `python -B -m unittest discover -s tests -t . -p "test_merge_upstream_*.py"`, as `handoff`; passes as `leases`. Budget: about 19 s.
- `speedup-record`: `python -B -m unittest discover -s tests -t . -p "test_speedup_*.py"`, as `handoff`; passes as `leases`. Budget: about 7 s.
- `plugin-portability`: `python -B -m unittest discover -s tests -t . -p "test_plugin_*.py"`, as `handoff`; passes when the output reports `Ran N tests` with N above 0 and ends with `OK` or `OK (skipped=K)`, K at most 1 on Windows. Budget: about 3 s.

The Runner is `skills/delegation/scripts/runner.py`, called as `python -B skills/delegation/scripts/runner.py --memory-mib 1024 --time-seconds 900 --output-bytes 10000000 --cwd <repository root> -- <command>`, without `MSYS_NO_PATHCONV`.
