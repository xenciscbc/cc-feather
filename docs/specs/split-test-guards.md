# Test guards for splitting review state

Step 3 of the delegation split and slim (the handoff record `delegation-split-slim.md`). Written on 2026-12-21 at `0a157d7`. It replaces the spec `rule-test-foundation.md`, which plan review found READY but which the user and a second opinion judged too large for what the split needs; that spec was removed in the commit that added this one. After plan review's first call, the user narrowed this Plan to its first two Claims (see Decisions).

## Problem Statement

A later step may move a few labelled blocks of `skills/delegation/references/review-state.md` into a new reference file. The rules are model instructions with no executable seam; the tests' pins are the only automated check. A move breaks a presence pin loudly, which is safe: the move updates the pin. The danger is a pin that keeps passing, or a lookup that silently finds the wrong text. Both dangers also matter when the rules are slimmed without a move.

Facts at `0a157d7` (an analyst inventory, plan review and second opinions from Codex on 2026-12-21; main checked each fact cited here):

- Some resolvers take the first line that matches a label or return `""` when nothing does: `tests/feather_support.py`'s `review_rules_source`, `stop_threshold_source`, `post_fix_source` and `adversarial_retries_source`, `tests/test_feather_final_check.py`'s `place_text`, `tests/test_feather_repo_trust.py`'s `select`, `tests/test_feather_stops_in_conversation.py`'s `bullet` and the `Implemented before plan review` branch of `tests/test_feather_security_review.py`'s `source` (lines 260-264). None detects a second block with the same label. `tests/test_feather_final_check.py`'s `place_text` matches `- **{label}` without the closing `.**`, so `Final check` also matches `Final check scope`; it is right today only because of line order.
- `resource-risk-runs.md` repeats two labels in one file (`Where it is kept.` and `At the end of the Plan.`, each under two headings), so a label alone does not name one place there.
- Tests that read a delegation rule file at an old tag choose the file from the current pin's name or a current `PATHS` entry: `tests/test_feather_final_check.py` (`tagged`, `tagged_review_state`, `git_show` and the helper at line 2771), and the `tagged` helpers of `tests/test_feather_completion_criteria.py`, `tests/test_feather_delegation_dedupe.py` and `tests/test_feather_retained_passes.py`, and `tests/test_feather_repo_trust.py` (line 182). Some take one block, some the whole file (for example `tests/test_feather_final_check.py` lines 2111-2117 and 2529-2531, which assert that a sentence was absent). When a pin's file changes, such a read looks for the new file at the old tag; on a missing file or label some helpers fail, some return `""` (so `assertNotIn` passes on nothing) and some skip. Some tests deliberately allow a rule to be absent at the tag (`test_every_new_pin_fails_on_the_v0_36_0_text`). The catalogue states that without the tags those tests skip (`.feather/test-suites.md` line 6).
- About fifteen absence pins and "once at the owner, nowhere else" checks scan only review state or a fixed file list; once a section leaves review state they pass without checking anything.

## Solution

Change the tests, and only the tests:

1. One exact lookup of a labelled rule block, used by the resolvers that take a first match, return `""` or match a label prefix; and every read of a delegation rule file at an old revision, of a block or the whole file, stating which file it reads there and whether it must exist.
2. Absence and owner checks scan every delegation rule file and entry point.

No rule, template, command, role, script or document outside `tests/` and this spec changes. A check that finds a defect in the rules at `0a157d7` does not fix it: the Claim records it in its report and the Follow-up record, and main asks the user whether it becomes work of its own.

## Terms

- **Delegation rule files**: `skills/delegation/SKILL.md` and every `*.md` under `skills/delegation/references/`.
- **Entry points**: every `*.md` under `skills/` outside `skills/delegation/`, and every file under `templates/`, found from the file system.
- **Labelled block**: a `- **<Label>.**` bullet with the indented and continuation lines that follow it, up to the next line at the bullet's indentation or less; or a paragraph that opens with `**<Label>.**`.
- **Shared test support**: `tests/feather_support.py` and any other module under `tests/` that is not a test module.

## Acceptance

No Claim changes any file outside `tests/` and `docs/specs/split-test-guards.md`, except the Follow-up record under `.feather/`. Every assertion that exists at `0a157d7` keeps checking what it checked, unless an item names the change and what replaces it.

**Related tests**, as the items below cite them: each test module the Claim changes passes, run as `python -B -m unittest -v tests.<module> ...` in the repository root with `FEATHER_LINK_TEST_DIR` set, outside the Runner for `test_feather_*` and inside it for the others, as separate commands; each passes when its output lists every test the Claim adds or changes ending `... ok`, none skipped, and ends with `OK` or `OK (skipped=K)` with K no larger than at `0a157d7`. When the Claim changes shared test support, each suite the Overall acceptance names also passes, run with the command and pass condition the Overall acceptance states; through this paragraph those commands and conditions are part of the Claim's acceptance, while the Overall acceptance itself is not.

### 01 Exact rule lookup

1. Shared test support gains a lookup that takes a delegation rule file, a label, an optional `##` heading and an optional revision (the working tree when none), and returns the one labelled block whose label is exactly that label, never a prefix of a longer one; with a heading, it looks only under that heading. It also takes a set of texts the caller supplies, for fixtures. No match, several matches, a revision that does not exist, a file missing at that revision and any other Git failure are five named errors, none of them a skip or an empty text; a caller may ask for "allowed absent", which turns no match and a missing file into a value that says so. Shared test support also gains a read of a whole delegation rule file at a revision, with the same errors (no match and several matches aside) and the same allowed-absent value for a missing file. Both read Git through the hardened read-only prefix the existing helpers use (`GIT_READ`). Each revision's files are read once per process.
2. These find a labelled block of a delegation rule file through the lookup: `review_rules_source`, `stop_threshold_source`, `post_fix_source`, `adversarial_retries_source`, `tests/test_feather_final_check.py`'s `place_text`, `tests/test_feather_repo_trust.py`'s `select`, `tests/test_feather_stops_in_conversation.py`'s `bullet`, and the `Implemented before plan review` branch of `tests/test_feather_security_review.py`'s `source`. Each returns what it returns at `0a157d7`, such as a bullet's first line or its text after the label, so no presence pin is checked against more text than before. A name a test passes keeps its file: `review-state.md#<label>` still looks in `review-state.md`. A label passed with its closing period (as `"Final check."`) means the same label without it. A resolver call on a file that is not a delegation rule file, such as a template, keeps its current lookup.
3. Every read in `tests/` of a delegation rule file at a revision other than the working tree, of one block or of the whole file, goes through item 1's lookup or whole-file read with that revision; reads of other files at old revisions are unchanged. Each such read names its file with a literal path that, at `0a157d7`, is the file it reads today, kept apart from the file a current pin or `PATHS` entry names, so a later move can change the current file without changing the historical one. A read whose files come from that revision's own tree listing (as `tagged_tree` in `tests/test_feather_repo_trust.py`) keeps its listing in place of literal paths, and reads each listed delegation rule file through the whole-file read as required. Each read states whether its block or file is required there or allowed to be absent: required where the test checks text present at the revision, preserved text included, or where it checks both kinds; allowed where it checks only that new text was absent. A helper that returned `""` or skipped on a missing label or file keeps that outcome only where its test names the absence as allowed; otherwise the test fails. This holds for a resolver that already requires exactly one match as well: only how it names and reads the historical file changes. The Claim's report lists each such read (module and line), how it now reads, and whether its absence is required or allowed.
4. A test that skips today when a tag is not in the checkout keeps skipping on the "revision does not exist" error, so the catalogue's statement that those tests skip stays true; every other error fails the test.
5. Tests on supplied texts cover a bullet with indented lines and a continuation (as `Implemented before plan review.`), a bold-label paragraph (as `**At the final commit.**`), a heading-qualified label for the two repeated labels of `resource-risk-runs.md`, `Final check` and `Final check scope` in either order, each of the five errors and the allowed-absent value; a lookup at `v0.51.0` finds `Final check` in `review-state.md`; and a whole-file read at an old revision of a file that does not exist there fails unless allowed absent.
6. The related tests pass, as Acceptance states.

### 02 Complete scopes

1. Every absence check and every "once at the owner, zero elsewhere" check whose scan of delegation rule text covers only `review-state.md` or a fixed list of delegation rule files scans the delegation rule files and the entry points, found from the file system, and keeps every other file it already scans, such as `CONTEXT.md` or the READMEs; an exception names the file and the reason. An absence pin scoped to one block is not changed. This covers at least `tests/test_feather_commands.py` (the "not Security-critical" check), `tests/test_feather_review_rules.py` (no `Auto land.` label), `tests/test_merge_upstream_rules.py` (lines 546-554), `tests/test_feather_delegation_dedupe.py` (`BARE_OTHER_OWNER` and the `PATHS`-based owner checks), `tests/test_feather_config.py` (lines 5798-5803) and `tests/test_feather_final_check.py`'s fixed-list checks; the criterion, not this list, decides what is covered, and the Claim's report lists each check and its new scope. A text the widened scan finds at `0a157d7` becomes a named exception of that check, citing the Follow-up record entry the Solution describes, so the suite keeps passing while the user decides.
2. A check that asserts a phrase occurs once in `review-state.md` asserts that it occurs once in the delegation rule files and, where the check names a block, that the occurrence is in that block; a check that names only a file checks the count.
3. A negative test shows, for one check of each kind, that a forbidden text placed in a file other than review state makes the check fail.
4. The related tests pass, as Acceptance states.

### Commit order

01, then 02. 02 uses 01's lookup and may change some of the same test modules, so it starts after 01 has its passes. Each commit leaves the suite passing; the Plan lands as a whole at its end.

## Invariants

The Claims change no rule text, so main classifies them as not Security-critical: no runtime rule, template, command, role or tool changes, and the rules' gates read exactly as at `0a157d7`. Plan review checks that classification. The pins guard the gates' rules, so these invariants hold for every Claim:

- **I1 No check weakens.** Every assertion at `0a157d7` still fails on every text it failed on, except where an item names the change; a lookup that used to skip, return `""` or take the first match fails instead unless its test names the absence as allowed or, for a revision that does not exist in the checkout, 01 item 4 keeps the skip.
- **I2 No rule changes.** `git diff 0a157d7 -- skills templates` is empty at the end of each Claim.
- **I3 Negative tests are real.** Each negative test edits a copy of the text in memory or in a `tempfile` directory, never the working tree, and fails without the check it demonstrates.
- **I4 No test lost.** Each suite runs at least as many tests as at `0a157d7`; a removed test or subtest is named in the Claim's report with what replaces it.

## Testing Decisions

- Pins are not rewritten and keep their file names: a pin's text and its place stay, and only the way the place is found changes. A later move rewrites the file of each pin whose block it moves, so a location assertion never passes by finding the block in another file.
- Presence pins that a move breaks fail loudly, which is safe; the Plan targets checks that would keep passing or lookups that find the wrong text.
- Pointers, read sentences and positional words in prose are not parsed: grammars for them failed repeatedly in plan review, and the cases a move breaks are bounded, so the move reviews them once.

## Out of Scope

- Moving or changing any rule, read sentence, ADR or document.
- `tests/test_feather_resource_floor.py`'s heading list and link count, which already scan the delegation directory and fail loudly on a change.
- Checks that pointers name parts of the file they point to, and a table of read obligations: the step that moves text adds the few it needs for the files it moves.
- Migrating working-tree lookups of resolvers that already require exactly one match.
- Pointers in `docs/`, `CONTEXT.md` and the READMEs, which are not runtime rules.
- Fixing any defect the new checks find at `0a157d7`.

## Next step

Recorded here so it is not lost; no ticket cites this section, and it adds nothing to this Plan's acceptance (the user, 2026-12-21). The next step's own spec first freezes a scenario baseline (inputs, expected answers, thresholds and the base revision), then decides whether to move Final check, Recorded final check runs and Accept and land at the end of the plan into one new file, with the condition for asking the scope question and the definition of the user's answer left in review state and an early read trigger for a fix claim during code review; it verifies by twelve paper scenarios and four or five paired runs of `claude -p` on isolated plugin snapshots, and moves only if both negative controls avoid the new file with a net saving of at least 10% each and no scenario regresses; otherwise it slims without a move. The move itself is checked once by a byte comparison of every moved block and a review of every reference to it, `CONTEXT.md` and `docs/reference*.md` included.

## Decisions

- **Release.** The Plan changes only tests, so nothing an installed plugin does changes: it lands on main without a release, and the next step's release carries it, as the user decided on 2026-12-21 for the spec this one replaces. No Claim changes `.claude-plugin/plugin.json`, the READMEs or `docs/setup-validation.md`, and no tag is made.
- **Scope (the user, 2026-12-21).** After plan review of the replaced spec, the user questioned its pointer table, and a second opinion found it larger than needed. Plan review's first call on this spec found blockers only in its Claims 03 (pointer parts) and 04 (read obligations); after discussing the split with two Codex sessions, the user removed both Claims and kept 01 and 02, which serve both a move and slimming.

## Overall acceptance

This is the Plan's overall acceptance, which the final check runs once for each commit to be landed or tagged that needs one, not once for each Claim; it is not part of any Claim's acceptance, and each ticket cites it. It names the catalogue's suites whose gates include `full` at `0a157d7`, each with its command and pass condition; the shared prerequisites are the catalogue's (Python 3.11 or later, Git with full history and tags, `FEATHER_LINK_TEST_DIR` set to a directory on an NTFS volume outside any Git repository, and on Windows `icacls` and `USERNAME`). Declared suites run one at a time.

- `feather`: `python -B -m unittest discover -s tests -t . -p "test_feather_*.py"`, in the repository root with `FEATHER_LINK_TEST_DIR` set, outside the Runner and any Windows job object; passes when the output reports `Ran N tests` with N above 0 and ends with `OK` or `OK (skipped=K)`, K at most 18 on Windows. Budget: about 102 s.
- `handoff`: `python -B -m unittest discover -s tests -t . -p "test_handoff_*.py"`, in the repository root with `FEATHER_LINK_TEST_DIR` set, inside the Runner; passes when the output reports `Ran N tests` with N above 0 and ends with `OK` or `OK (skipped=K)`, K at most 11 on Windows. Budget: Runner limits 1024 MiB, 900 s, 10 MB of output; about 106 s.
- `leases`: `python -B -m unittest discover -s tests -t . -p "test_leases_*.py"`, as `handoff`; passes when the output reports `Ran N tests` with N above 0 and ends with `OK`, with no skip on Windows. Budget: about 74 s.
- `merge-upstream`: `python -B -m unittest discover -s tests -t . -p "test_merge_upstream_*.py"`, as `handoff`; passes as `leases`. Budget: about 19 s.
- `speedup-record`: `python -B -m unittest discover -s tests -t . -p "test_speedup_*.py"`, as `handoff`; passes as `leases`. Budget: about 7 s.
- `plugin-portability`: `python -B -m unittest discover -s tests -t . -p "test_plugin_*.py"`, as `handoff`; passes when the output reports `Ran N tests` with N above 0 and ends with `OK` or `OK (skipped=K)`, K at most 1 on Windows. Budget: about 3 s.

The Runner is `skills/delegation/scripts/runner.py`, called as `python -B skills/delegation/scripts/runner.py --memory-mib 1024 --time-seconds 900 --output-bytes 10000000 --cwd <repository root> -- <command>`, without `MSYS_NO_PATHCONV`.
