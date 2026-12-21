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
- **Block**: one of a `- **<Label>.**` bullet with the indented lines and continuation lines that follow it, named by its label; any other bullet (`- ` followed by text, such as `- **Review mode:**` or a plain item) with its indented and continuation lines, named by its opening; a paragraph opening with a bold label `**<Label>.**`, named by its label; a table (consecutive lines starting `|`), each of whose rows can also be named by its first cell; an unlabelled paragraph, named by its opening (`@<opening>`); a numbered step `N. ` with its continuation, named `step N`; and a `##` section, named by its heading, which holds the blocks under it.
- **Place name**: a block's name as Block gives it, optionally qualified by its `##` heading (`<heading> / <name>`) and by its file (`<file>: <name>`). An opening `@<text>` names the one block whose text starts with `<text>`, compared after removing the bullet marker and bold markup, as the existing helpers compare; `<text>` may be any length and need not end at a word. The index's list of place names gives each opening as the shortest run of whole words that no other block of the same file starts with, and only that list and 01 item 4 use the shortest form.
- **Read sentence**: a sentence that tells main to read or follow a file before acting, in one of these forms, matched without regard to the case of its first letter: "read the [..](..) and follow it" or "them", with an optional "'s <part>" after the link; "reads [..](..) in full"; "read and follow [..](..)"; "follow [..](..)", with an optional "'s <part>"; "read and follow cc-feather:<skill>"; and "reads cc-feather:<skill>'s <name> reference". Its **direct reference** is a Markdown link to the file or, in an installed guidance template, which cannot carry a relative link, the skill name `cc-feather:<skill>` or `cc-feather:<skill>'s <name> reference`.
- **Shared test support**: `tests/feather_support.py`, 01's index module and any other module under `tests/` that is not a test module.

## Acceptance

No Claim changes any file outside `tests/` and `docs/specs/rule-test-foundation.md`, except the Follow-up record under `.feather/`. Every assertion that exists at `0a157d7` keeps checking what it checked, unless an item names the change and what replaces it.

### 01 The shared rule index

1. A new shared test support module under `tests/` parses a Markdown text into blocks as Terms defines, and offers: `required(name, revision=None)`, which returns the one block the place name names in the delegation rule files (the working tree when `revision` is None, otherwise the files as Git holds them at that revision); `absent_or(name, revision)`, which returns that block or a value that says the place does not exist at that revision; the same two lookups over a set of texts the caller supplies, for fixtures and in-memory negative tests; and the list of all place names. Zero matches for `required`, several matches for either lookup, a revision that does not exist, a file that does not exist at that revision (for `required`), and any other Git failure to read a revision are five different, named errors; none of them is a skip or an empty text. A test that wants a skip for an unavailable tag decides so itself. Each revision's reads run once per process.
2. A name qualified by a file looks only in that file; an unqualified name looks in every delegation rule file. A label matches only the exact `- **<Label>.**` or `**<Label>.**` opening, never a prefix of a longer label.
3. Its own tests, in a module discovered as `test_feather_*`, cover, on fixture texts: each block kind, including `Implemented before plan review.`'s indented lines, a bold-label paragraph and a table row; a heading-qualified name for the two repeated labels of `resource-risk-runs.md`; a file-qualified opening for a paragraph opening repeated in several procedure files (such as "This procedure governs"); a colon-label bullet and a plain bullet; the five errors; a label that is a prefix of another (`Final check` and `Final check scope`); and a lookup at `v0.51.0` that finds `Final check` in `review-state.md` with no file named.
4. A test asserts that every place name is unique across the delegation rule files at the working tree once heading and, where a name repeats across files, file qualification is applied.
5. The related tests pass. Since the Claim adds shared test support, each suite the Overall acceptance names passes, run as it states; and the module's own tests, run as `python -B -m unittest -v tests.<module>` in the repository root with `FEATHER_LINK_TEST_DIR` set, outside the Runner, list every new test id ending `... ok`, none skipped, and end with `OK`.

### 02 The existing resolvers use the index

1. Every function under `tests/` that takes part of a delegation rule file's text by a label, an opening, a step number, a heading or a table row looks that part up through the index. This includes `review_rules_source`, `stop_threshold_source`, `post_fix_source`, `adversarial_retries_source`, `tests/test_feather_final_check.py`'s `place_text`, `tests/test_feather_delegation_dedupe.py`'s `place_text`, `tests/test_feather_repo_trust.py`'s `select`, the `bullet` helpers and the per-class `source` methods; the Claim's report lists every function it changed, and the criterion, not the list, decides what is covered. Each returns what it returns at `0a157d7`, such as a bullet's first line or its text after the label, so that no presence pin is checked against more text than before. Their other conventions stay: glossary entries, README and reference rules, ADR parts and templates.
2. A name that an existing pin writes as `<file>#<part>` for a delegation rule file is looked up unqualified by file only when `<part>` is a label, a heading or a table row's first cell that occurs once in all the delegation rule files, so it still finds the block after the block moves to another delegation rule file; a step number, an opening, and a label, heading or row that occurs in more than one file are looked up in the named file only. An assertion about where a block is, such as its order or its file, names the file with the index's file-qualified form. Fixture or in-memory tests show that `review-state.md#<label>` still finds a block moved from `review-state.md` to another file of a supplied text set, and that `plan-review.md#5` and `code-review.md#@This procedure governs` each find only their own file's block. Every existing pin's name resolves without being rewritten; names are not rewritten in this Claim.
3. Every lookup at an old revision states whether the place is required or allowed to be absent there: required where the test checks preserved text, allowed where it checks that new text was absent (as `test_every_new_pin_fails_on_the_v0_36_0_text` does). A helper that returned `""` or skipped on a missing label keeps that outcome only where the test names it as allowed-absent; otherwise the test fails.
4. `tests/test_feather_final_check.py`'s prefix match is gone; a test shows that `Final check` names the Final check bullet, not Final check scope, whatever their order.
5. Since the Claim changes shared test support, each suite the Overall acceptance names passes, run as it states, and each runs as many tests as at `0a157d7` plus those 01 and 02 add; the Claim's report lists any test whose number of subtests changes and why.

### 03 Complete scopes and checks that state what they mean

1. Every absence check and every "once at the owner, zero elsewhere" check whose scan of delegation rule text covers only `review-state.md` or a fixed list of delegation rule files scans the delegation rule files and the entry points, found from the file system, and keeps every other file it already scans, such as `CONTEXT.md` or the READMEs; an exception names the file and the reason. An absence pin scoped to one block is not changed, since it follows its block through 02's lookup. This covers at least `tests/test_feather_commands.py` (the "not Security-critical" check), `tests/test_feather_review_rules.py` (no `Auto land.` label), `tests/test_merge_upstream_rules.py` (546-554), `tests/test_feather_delegation_dedupe.py` (`BARE_OTHER_OWNER` and the PATHS-based owner checks), `tests/test_feather_config.py` (5798-5803) and `tests/test_feather_final_check.py`'s fixed-list checks; the criterion, not this list, decides what is covered, and the Claim's report lists each check and its new scope.
2. A check that asserts a phrase occurs once in `review-state.md` asserts that it occurs once in the delegation rule files and names its owner block through the index.
3. `tests/test_feather_resource_floor.py`'s heading list and its count of 15 links become checks of what they stand for: each heading the test names exists in the reference, in that order; and each link to the reference resolves to it, any part it names exists there, and at least one link is found. The count is removed, with the Claim's report saying so.
4. A negative test shows, for one check of each kind, that a copy of a forbidden text placed in a file other than review state makes the check fail.
5. The related tests pass: each test module the Claim changes, run as `python -B -m unittest -v tests.<module> ...` with `FEATHER_LINK_TEST_DIR` set, outside the Runner for `test_feather_*` and inside it for the others, as separate commands; each passes when its output lists every test the Claim adds or changes ending `... ok`, none skipped, and ends with `OK` or `OK (skipped=K)` with K no larger than at `0a157d7`. When the Claim changes shared test support, each suite the Overall acceptance names also passes, run as it states.

### 04 Pointers resolve

1. A test selects, in the delegation rule files and the entry points, every pointer of these forms by its words, whatever the part it names: a Markdown link to a delegation rule file, with any `'s <part>` after it; "review state's <part>" and "[review state](…)'s <part>"; and "as <part> describes", "states", "defines", "describe", "state" or "define", and "under <part>", where <part> starts with a capital letter. After "'s" and after "under", the part is the longest run of words that is a place name, or a name item 3's table maps, in the target file; after "as", the part ends before the verb, and a part list joined by "and" is split into parts. Each part must resolve, or the match must be in 04 item 2's table: a part resolves when the index, or item 3's table, finds it in the file the pointer names, or, for a pointer that names no file, in the file that holds the pointer, looked up through 01's supplied-text lookup when that file is an entry point outside the delegation rule files.
2. Every other positional or self-referring word in the delegation rule files ("below", "above", "earlier", "later", "the next", "the previous", "this section", "this bullet", "this step", "this rule", "this definition" and "here", referring to text), and every pointer match of item 1 that is not a reference to a part (such as ``under `Blocked by` ``, a ticket field), is listed in a reviewed table in the tests, keyed by its file, the place name of the block that holds it and the sentence's opening words, with the place it refers to as a place name or "not a reference" (for example "below" in a numeric comparison). A test fails when such a word or match appears outside the table, so a new one is reviewed.
3. The existing `RS_POINTERS`, `READ_POINTERS` and `NAMED_PARTS` checks stay, and their parts resolve through the index; a descriptive name of `NAMED_PARTS`, such as "definition of a citation", is mapped to its block's place name in a table in the tests.
4. Negative tests on supplied texts show that renaming a label makes the check fail for a linked pointer and for an unlinked one ("as <part> describes"), and that a pointer moved to another file without its target fails; fixtures cover the plural verbs and the "under <part>" form. At `0a157d7`, no pointer the Problem Statement or plan review calls 1 and 2 name as correct is in the unresolved list.
5. Every pointer that does not resolve at `0a157d7` is recorded and reported as Solution states, not fixed; the test lists it as a known exception naming the record, so the suite passes and the exception is visible.
6. The related tests pass, as 03 item 5 states.

### 05 The read-obligation matrix

1. A table in the tests lists, for each read sentence that tells main to read a delegation rule file, the file that holds it (an entry point or a delegation rule file: the read sentences of `skills/delegation/SKILL.md` and the procedures, `test-suites.md` line 3, `skills/merge-upstream/SKILL.md` line 13, `skills/adversarial-review/SKILL.md`, `skills/delegation-preview/SKILL.md`, `skills/stop-threshold/SKILL.md`, `skills/setup/references/stop-threshold.md`, and the installed guidance templates), the place name of the block that holds it, the decision it applies to, the mode it applies in and the files main must read. At `0a157d7` the files are as the sentences state them; the Claim does not decide step 4's files.
2. A test asserts, for each row, that the block it names holds a read sentence with a direct reference to each file, as Terms defines both; and, conversely, that every read sentence in the entry points and the delegation rule files has a row. Every delegation rule file except `SKILL.md` has at least one row whose holding file is an entry point, so that no file is reachable only through another reference. A read sentence or file that does not meet this at `0a157d7` is recorded and reported as Solution states, not fixed; the test lists it as a known exception naming the record.
3. The read sentences of `test-suites.md` line 3 and `skills/merge-upstream/SKILL.md` line 13 are pinned whole.
4. A negative test shows that deleting one read sentence from a copy makes the matrix test fail.
5. The related tests pass, as 03 item 5 states.

### 06 The move check

1. A support function takes a base revision, a map from each moved block's place name to its destination file, and a list of allowed edits (new or changed read sentences and pointers, each as the exact old and new text), and checks: every line of the delegation rule files belongs to exactly one leaf block (a bullet, paragraph, table, numbered step or heading line, a table's rows and a step's indented lines belonging to their table or step); every leaf block at the base is, at the working tree, in the file the map names, or else in its original file, and the map may name a whole `##` section, which moves its heading and every leaf block under it; each leaf block's text is byte-equal to the base text apart from the allowed edits; the leaf blocks that share a destination keep their relative order from the base, and each section keeps the order of its blocks; and no leaf block exists at the working tree that is neither at the base nor named in the allowed edits, which may also list new blocks, such as a new file's heading, by their exact text.
2. A test runs it with an empty map and `0a157d7` as base, and passes at the working tree; fixture tests show it passes for a bullet moved to the file the map names, and fails on a block moved to an unmapped file, a changed word (including one in a plain bullet of `preview.md`), a swapped order and an unlisted new block.
3. Step 4 fills the map and the allowed edits; this Claim adds no map.
4. The related tests pass, as 03 item 5 states; the move-check function is shared test support, so each suite the Overall acceptance names passes.

### Commit order

01, then 02, then 03, 04, 05 and 06 in that order. Each later Claim uses the index of 01, and 02 to 06 change some of the same test modules, so each starts after the previous one has its passes. Each commit leaves the suite passing; the Plan lands as a whole at its end.

## Invariants

The Claims change no rule text, so main classifies them as not Security-critical: no runtime rule, template, command, role or tool changes, and the rules' gates read exactly as at `0a157d7`. Plan review checks that classification. The pins guard the gates' rules, so these invariants hold for every Claim:

- **I1 No check weakens.** Every assertion at `0a157d7` still fails on every text it failed on, except where an item names the change; a lookup that used to skip, return `""` or take the first match fails instead unless its test names the absence as allowed.
- **I2 No rule changes.** `git diff 0a157d7 -- skills templates` is empty at the end of each Claim.
- **I3 Negative tests are real.** Each negative test that items 03 to 06 require edits a copy of the text in memory or in a `tempfile` directory, never the working tree, and fails without the check it demonstrates.
- **I4 No test lost.** Each suite runs at least as many tests as at `0a157d7`; a removed test or subtest is named in the Claim's report with what replaces it.

## Testing Decisions

- The index is tested on fixtures and on the real files; the real files at `0a157d7` must index without an ambiguity once heading and, where a name repeats across files, file qualification is applied.
- Pins are not rewritten: a pin's text and its place name stay, and only the way the place is found changes. Renaming `review-state.md#` names waits for step 4, where the move makes the old file name wrong.
- Positional words in prose cannot be resolved reliably by matching section names, so they are reviewed once and frozen in a table rather than parsed.
- Counting and freezing tests that only measure a number become checks of what the number stood for.

## Out of Scope

- Moving or changing any rule, read sentence, ADR or document: step 4 and later.
- Classifying the roughly 400 pins as lasting obligations or temporary wording: before step 5, if the user decides so.
- Scenario comparisons of main's decisions before and after the split: step 3b, a separate spec modelled on `docs/specs/delegation-dedupe.md`'s T2.
- Pointers in `docs/`, `CONTEXT.md` and the READMEs, which are not runtime rules.
- Fixing any defect the new checks find at `0a157d7`.

## Decisions

- **Release (the user, 2026-12-21).** The Plan changes only tests, so nothing an installed plugin does changes: it lands on main without a release, and step 4's release carries it. No Claim changes `.claude-plugin/plugin.json`, the READMEs or `docs/setup-validation.md`, and no tag is made.

## Overall acceptance

This is the Plan's overall acceptance, which the final check runs once for each commit to be landed or tagged that needs one, not once for each Claim; it is not part of any Claim's acceptance, and each ticket cites it. It names the catalogue's suites whose gates include `full` at `0a157d7`, each with its command and pass condition; the shared prerequisites are the catalogue's (Python 3.11 or later, Git with full history and tags, `FEATHER_LINK_TEST_DIR` set to a directory on an NTFS volume outside any Git repository, and on Windows `icacls` and `USERNAME`). Declared suites run one at a time.

- `feather`: `python -B -m unittest discover -s tests -t . -p "test_feather_*.py"`, in the repository root with `FEATHER_LINK_TEST_DIR` set, outside the Runner and any Windows job object; passes when the output reports `Ran N tests` with N above 0 and ends with `OK` or `OK (skipped=K)`, K at most 18 on Windows. Budget: about 102 s.
- `handoff`: `python -B -m unittest discover -s tests -t . -p "test_handoff_*.py"`, in the repository root with `FEATHER_LINK_TEST_DIR` set, inside the Runner; passes when the output reports `Ran N tests` with N above 0 and ends with `OK` or `OK (skipped=K)`, K at most 11 on Windows. Budget: Runner limits 1024 MiB, 900 s, 10 MB of output; about 106 s.
- `leases`: `python -B -m unittest discover -s tests -t . -p "test_leases_*.py"`, as `handoff`; passes when the output reports `Ran N tests` with N above 0 and ends with `OK`, with no skip on Windows. Budget: about 74 s.
- `merge-upstream`: `python -B -m unittest discover -s tests -t . -p "test_merge_upstream_*.py"`, as `handoff`; passes as `leases`. Budget: about 19 s.
- `speedup-record`: `python -B -m unittest discover -s tests -t . -p "test_speedup_*.py"`, as `handoff`; passes as `leases`. Budget: about 7 s.
- `plugin-portability`: `python -B -m unittest discover -s tests -t . -p "test_plugin_*.py"`, as `handoff`; passes when the output reports `Ran N tests` with N above 0 and ends with `OK` or `OK (skipped=K)`, K at most 1 on Windows. Budget: about 3 s.

The Runner is `skills/delegation/scripts/runner.py`, called as `python -B skills/delegation/scripts/runner.py --memory-mib 1024 --time-seconds 900 --output-bytes 10000000 --cwd <repository root> -- <command>`, without `MSYS_NO_PATHCONV`.

## Further Notes

**Plan review call 1 (2026-12-21, analyst, at `b87e2de`).** REVISE with six blockers, all fixed: B1 place names repeat across procedure files, so uniqueness applies after file qualification and an opening is the shortest unique one in its file; B2 Terms now names `##` sections by heading and bold-label paragraphs by label, and 04 item 3 maps `NAMED_PARTS`' descriptive names; B3 04 selects pointers by their words, defines where a part ends and tests an unlinked rename; B4 02 states which functions it covers by a criterion, keeps each resolver's return value and adds an in-memory move test; B5 Terms defines read sentences and direct references, including skill names in installed templates, and 05 gets known exceptions; B6 Claims that change shared test support run every suite the Overall acceptance names, and 02 counts the tests 01 adds. Its non-blocking advice adopted here: the criterion in 03 item 1 with block-scoped pins excluded and other files kept; 03 item 3's "any part" and at least one link; 04 item 2's self-referring words and table key; 01's supplied-text lookups, missing-file error and per-process reads; I3 without a fixed directory; 01's tests in a discovered module. It agreed with main's classification: no Claim is Security-critical.

**Plan review call 2 (2026-12-21, analyst, at `8a5c527`).** REVISE with four blockers, fixed within the approved outcome, scope and acceptance: N1 existing step and opening names repeat across files and are longer than the shortest opening, so 02 item 2 looks a name up unqualified only when it is unique and Terms matches an opening as the existing helpers do; N2 `preview.md` has colon-label and plain bullets, now blocks, and 06 compares leaf blocks with sections moving whole; N3 04 item 1 adds the plural verbs and takes the longest place name after "'s" and "under"; N4 Read sentence covers the link without "'s <part>" and lowercase "follow". Its non-blocking advice adopted: the tickets' summaries match the spec, 06's allowed edits may list new blocks, and an unlinked pointer in an entry point outside the delegation rule files resolves through the supplied-text lookup.
