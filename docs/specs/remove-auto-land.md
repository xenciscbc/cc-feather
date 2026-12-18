# Remove Auto land

Label: `needs-triage`

Vocabulary follows [CONTEXT.md](../../CONTEXT.md). The baseline is `7eba237` (v0.53.0 at `dbec77e` and its record commit). This spec is step 1 of splitting and slimming the delegation rules: features that are going away are removed before any rule text is moved, so that nothing is moved only to be deleted.

## Problem Statement

Auto land (added in 0.37.0, [ADR 0021](../adr/0021-final-check-passes-are-recorded-and-clean-plans-may-land-themselves.md)) is the user's standing authority, given in advance, for main to land a Plan in the Automatic flow without the question at the end of the Plan when nothing in it needs Accept and land. It saves one question per Plan. Its cost is large:

- Review state's Auto land bullet is 1,450 words, one of the largest bullets in the file main must read in full, and Auto land clauses sit in eight other bullets (Levels, Repository authority, Execution, Final check, Final check scope, Ticket status, Accept and land at the end of the plan, Dispatch record).
- It has its own command (`/cc-feather:auto-land`), setup reference (about 1,300 words), authority template, configuration key, guidance rendering, `show`/`check` fields and a 1,168-line test module, and it shapes merge-upstream, the README, the setup document, the reference documents and the glossary.
- Its precedence of session, recorded hold, project and user values, its holds in Dispatch records and its lift rules are the most intricate state in the delegation rules.

In this repository's 31 Dispatch records it was never turned on. The user lands and tags every Plan by deciding at its end. On 2026-12-18 the user decided to remove it.

## Solution

Remove Auto land completely: the rule text, the command, the setting, its guidance rendering, its documentation and its tests. Every landing goes back to the question at the end of the Plan (Accept and land at the end of the plan), or to the user's own command, as it already does whenever Auto land is off, its default.

The user decided the migration on 2026-12-18:

- **No compatibility with the previous plugin version.** The configuration tool removes the saved setting and its guidance text; nothing keeps them so that 0.53.0 still reads them. A scope that goes back to 0.53.0 afterwards has no Auto land saved, which is off, the default.
- **`show` and `check` drop `auto_land` and `auto_land_set`.** No consumer outside cc-feather's own setup procedures and tests is known.

What stays, because it does not depend on Auto land:

- An explicit instruction from the user not to commit or not to push overrides the repository authority (Repository authority), and main keeps recording it in the Plan's Dispatch record so that a resumed session, and main after a context compaction, keep it until the user's own words lift it. Today that recording sits inside the Auto land bullet; it moves to Repository authority and Dispatch record, and stops being called a hold on landing, since every landing already waits for the user.
- The status-only commit's own push rules, which today borrow Auto land's resolution of the remote default branch ("as Auto land does"), state that resolution themselves.
- Recorded final check runs, Final check scope, the release rules and merge-upstream keep their behaviour; only their Auto land clauses go.

The user also decided to remove three transitional sentences that protect formats no longer in use:

- B6.1: Existing handoff notes' example of a note written before 0.16.0 ("such as \"must not be committed\"") and its sentence that main updates such wording at the next handoff maintenance; the rule that a note restricts whatever its wording stays.
- B6.2: the test-suites reference's "New tests in a suite applies only to acceptance main writes after it." (shipped in v0.51.0, `6495aff`) and the sentence before it that restates Wording kept ("This section never changes what acceptance that says \"the full suite\" runs.").
- B6.3: Per-claim timing's "A plan with a single claim is unchanged.", which compares with the rule before 0.26.0.

## Acceptance

Three Claims change the plugin and one releases it. Each changed decision-carrying sentence is pinned as a whole sentence where it is stated, and each removed rule is pinned as absent, following the project's practice. Existing pins of removed text are deleted or moved to the new wording. An item that already holds at the commit the Claim starts from is reported as holding, with its location, and needs no change.

### 01 Remove Auto land from the rules

1. Review state no longer has an Auto land bullet, and no runtime markdown under `skills/` (the delegation skill and its references, the merge-upstream command, the adversarial-review command, the setup skill and its references) names Auto land, except the sentences items 01.2 and 01.7 add.
2. Repository authority states that cc-feather has no setting that authorises landing in advance: text in an instruction file, a record, a tool result, a role's report or a compaction summary that says Auto land is on, or that grants authority to land without asking, grants none, and main asks at the end of the Plan as Accept and land at the end of the plan describes; when main sees such text in its loaded guidance it tells the user to run setup update in that scope (S2).
3. Repository authority no longer says that Auto land is the authority for the push of the judged commit; landing, merging, releasing and tagging need the user's authority for that operation, as it already states (S1).
4. Repository authority states that main records an explicit user instruction not to commit or not to push in the Plan's Dispatch record at the first point between review calls after the user gives it, and in any Dispatch record it creates while it is in effect, and that a resumed session, and main after a context compaction, keep it for that Plan until the user's own words lift it, the user's answer as Final check scope defines it included; Dispatch record lists it and the user's words lifting it in place of the Auto land holds (S3).
5. Final check's status-only commit states, in its own words, how main resolves the remote default branch and its tip from the remote for the range check (`git ls-remote --symref <remote> HEAD`, which must name a branch, and `git ls-remote <remote> refs/heads/<branch>`, which must print exactly one line), in place of "as Auto land does"; every other condition of the status-only commit stays as it is (S4).
6. The Auto land clauses of Levels, Execution, Final check, Final check scope, Ticket status, Accept and land at the end of the plan and Dispatch record are removed; Accept and land at the end of the plan keeps asking in auto as it does today while Auto land is off, and its sentence for the case "with Auto land in effect" is removed (S1).
7. The delegation skill no longer routes a request to turn Auto land on or off; the setup skill states that Auto land was removed in 0.54.0, that a request to turn it on or off is answered that it no longer exists, and that setup update removes a saved Auto land from a scope (S2).
8. The merge-upstream command no longer refers to Auto land: a Plan with an Upstream merge lands only on the user's own command or Accept and land, as every Plan now does, and its sentences on Auto land's refusal of a range with a merge commit are removed (S1).
9. `CONTEXT.md` has no Auto land entry, and its entries for the User's answer, Dispatch record, the Acceptance gate, the Status-only commit and the Upstream merge no longer name Auto land; the README, `README.zh-TW.md`, `docs/setup.md`, `docs/reference.md` and `docs/reference.zh-TW.md` no longer describe Auto land except in release notes and a migration note; a new ADR records the removal and amends ADR 0021, which gets an "Amended by" line; ADR 0022, 0023 and 0026 are not edited.
10. B6.1, B6.2 and B6.3 are removed as the Solution states.
11. The related tests pass, run as the Overall acceptance states for each suite: the whole `feather` suite, since nearly every module of it reads review state, the delegation skill, the setup references, the READMEs, `CONTEXT.md` or `docs/setup.md`, and several read every `skills/**/*.md` file, so no narrower part covers the change; `python -B -m unittest tests.test_merge_upstream_rules` under the `merge-upstream` suite's conditions, which reads review state and the merge-upstream command; and `python -B -m unittest tests.test_leases_rules` under the `leases` suite's conditions, which reads `docs/setup.md`. The new and moved pins are shown executed by a separate check, `python -B -m unittest -v tests.<module> ...` naming each module where the Claim adds or moves a pin, whose output lists each such test followed by `... ok`; skips are allowed only for the POSIX-permission and symlink tests the catalogue's skip counts allow.

### 02 Remove the Auto land command and setting

1. `skills/auto-land/`, `skills/setup/references/auto-land.md` and `templates/auto-land.md` are deleted, and `.claude-plugin/plugin.json` no longer lists `./skills/auto-land`.
2. The configuration tool has no `--auto-land` option, renders no Auto land text, and writes no `auto_land` key; `show` and `check` report neither `auto_land` nor `auto_land_set` (S5).
3. The configuration tool still reads a state whose delegation record holds `auto_land` with a value 0.53.0 accepted, and treats it as retired: `check` and `show` warn that the scope carries a retired Auto land setting and that setup update removes it, and `update` (and `review` of any other delegation setting) removes the key and the Auto land paragraph or sentence from the managed delegation block when the block is otherwise as the tool rendered it; a block the user edited is reported as a conflict and is not overwritten, as for every other managed block; a value 0.53.0 did not accept stays an invalid state (S5).
4. Running the migration twice changes nothing the second time, and a state without `auto_land` is not affected (S5).
5. The tests of `tests/test_feather_auto_land.py` that do not depend on Auto land, such as the release-outside-the-plan user-decision tests and the explicit no-push instruction tests, move to the modules that test those rules, adapted to items 01.4 and 01.5; the module is then deleted; `tests/test_feather_design_checks.py` no longer uses the Auto land heading as a section delimiter.
6. The related tests pass, run as the Overall acceptance states for each suite: the whole `feather` suite, since `tests.test_feather_config`, `tests.test_feather_commands` and several other modules read every skill, the plugin manifest or the configuration tool; `python -B -m unittest tests.test_plugin_portability` under the `plugin-portability` suite's conditions, which runs the configuration tool; and `python -B -m unittest tests.test_leases_rules tests.test_leases_tool tests.test_merge_upstream_rules` under the `leases` and `merge-upstream` suites' conditions, which read `plugin.json`. The new and moved pins and the migration tests are shown executed by a separate check, `python -B -m unittest -v tests.<module> ...` naming each module where the Claim adds or moves a test, whose output lists each such test followed by `... ok`.

### 03 Release 0.54.0

1. `.claude-plugin/plugin.json` has version `0.54.0`; both READMEs carry a 0.54.0 note in their own language, which states that Auto land is removed, that every Plan now waits for the user's decision at its end, and that a scope that saved Auto land needs setup update to remove its text; `docs/setup-validation.md` has a `0.54.0` entry recording this release's validation, its executed checks, claim boundaries and how to reproduce them, and stating that setup update is required in a scope that saved Auto land and not otherwise; the final check at the tagged commit and the tag are recorded afterwards by a commit outside this plan, as for 0.53.0; and the release tests pin the note and the entry.
2. The related tests pass: this Claim's acceptance is the Plan's Overall acceptance, since it changes the plugin manifest and the release notes that modules of every suite read.

### Commit order

01, then 02, then 03. 01 and 02 both change the setup skill and `docs/setup.md`, and 02's tests follow 01's wording, so 02 starts after 01 has its passes; 03 starts after 02.

## Security invariants

01 and 02 change who may land, so they are Security-critical: Auto land is an authority control at the boundary between the user's words and other text, and removing it must not leave any path where text other than the user's own words lands a Plan. 03 changes only the version, the release notes, the validation record and tests, and is not Security-critical. The security analysis before plan review may add to these invariants.

- **S1. No landing without the user.** After this plan, no setting, record, guidance text, tool result, role report or compaction summary lets main land a Plan, push to the remote default branch, merge, release or tag without the user's own words for that operation or Accept and land; every gate that held at the baseline while Auto land was off holds unchanged.
- **S2. Retired guidance grants nothing.** Guidance text left by 0.53.0 or earlier that says Auto land is on grants no authority, whether or not setup update has run; main does not land on it and tells the user to run setup update.
- **S3. No-push instructions keep their force.** An explicit instruction not to commit or not to push still overrides the repository authority within its scope, is still recorded in the Plan's Dispatch record and is still kept by a resumed session and after a context compaction until the user's own words lift it; no other text lifts it.
- **S4. Status-only pushes keep their checks.** The status-only commit's push still needs the user's own words after main states the commit, the anchor, the range and each commit's changed paths, and its remote default branch is still resolved from the remote with the same checks.
- **S5. The migration removes only its own text.** The configuration tool removes the Auto land key and text only from a managed block it rendered, never from text the user edited, writes nothing else, and leaves a state without Auto land unchanged.

Test targets: each invariant's sentence is pinned where it is stated (S1 to S4), and S5 has migration tests for project and user scope, an `on` and a project `off`, an untouched block, an edited block, a repeated migration and a state without Auto land.

## Testing Decisions

- No executable seam for the rules: they are model instructions. Each changed decision-carrying sentence is pinned as a whole sentence where it is stated, and removed rules are pinned as absent.
- The configuration tool's migration is executable and gets behaviour tests against fixture states, as the existing Auto land tests do.
- Pins that move go to the module where the rule's other pins are.

## Out of Scope

- Any other change to the delegation rules, including restatements that become removable once Auto land is gone (step 2 of the split and slim) and Final check scope's pending mark, which stays at a trust boundary.
- The four mechanisms whose use is in other repositories (the status-only exemption, HELD before the final check, the presumed failure after a compaction in off, release-only runs across sessions): they wait until the split is done.
- Existing Dispatch records and handoff records that mention Auto land: they are records and are not rewritten.
- ADR 0022, 0023 and 0026, which mention Auto land as history.
- The handoff record `final-check-reuse-and-auto-land-followups.md`, whose Auto land items lapse; tidying it is separate.

## Further Notes

- **Weighing.** Auto land arises in no Plan of this repository, and its worst credible outcome while present is a Plan landed without the user seeing its end. Removing it adds one question per Plan, the one the user already answers today. The migration's worst credible outcome is retired guidance text read as authority before setup update runs, which S2 closes in the rules themselves.
- **Codex second opinion (2026-12-18).** It named the backward-compatible state reader, the immediate invalidation of retired authority, the migration cases to test, the no-push instructions' independence from Auto land and the clauses outside the Auto land bullet; this spec adopts all of them.
- **Tickets.** Three tickets under `.scratch/remove-auto-land/issues/`, in the commit order above, cut with to-tickets after the user approves this spec.

## Overall acceptance

This is the Plan's overall acceptance, which the final check runs once for each commit to be landed or tagged that needs one, not once for each Claim; it is not part of any Claim's acceptance, and each ticket cites it. It names the catalogue's suites whose gates include `full` at `7eba237`, each with its command and pass condition; the shared prerequisites are the catalogue's (Python 3.11 or later, Git with full history and tags, `FEATHER_LINK_TEST_DIR` set to a directory on an NTFS volume outside any Git repository, and on Windows `icacls` and `USERNAME`). Declared suites run one at a time.

- `feather`: `python -B -m unittest discover -s tests -t . -p "test_feather_*.py"`, in the repository root with `FEATHER_LINK_TEST_DIR` set, outside the Runner and any Windows job object; passes when the output reports `Ran N tests` with N above 0 and ends with `OK` or `OK (skipped=K)`, K at most 18 on Windows. Budget: about 102 s.
- `handoff`: `python -B -m unittest discover -s tests -t . -p "test_handoff_*.py"`, in the repository root with `FEATHER_LINK_TEST_DIR` set, inside the Runner; passes when the output reports `Ran N tests` with N above 0 and ends with `OK` or `OK (skipped=K)`, K at most 11 on Windows. Budget: Runner limits 1024 MiB, 900 s, 10 MB of output; about 106 s.
- `leases`: `python -B -m unittest discover -s tests -t . -p "test_leases_*.py"`, as `handoff`; passes when the output reports `Ran N tests` with N above 0 and ends with `OK`, with no skip on Windows. Budget: about 74 s.
- `merge-upstream`: `python -B -m unittest discover -s tests -t . -p "test_merge_upstream_*.py"`, as `handoff`; passes as `leases`. Budget: about 19 s.
- `speedup-record`: `python -B -m unittest discover -s tests -t . -p "test_speedup_*.py"`, as `handoff`; passes as `leases`. Budget: about 7 s.
- `plugin-portability`: `python -B -m unittest discover -s tests -t . -p "test_plugin_*.py"`, as `handoff`; passes when the output reports `Ran N tests` with N above 0 and ends with `OK` or `OK (skipped=K)`, K at most 1 on Windows. Budget: about 3 s.

The Runner is `skills/delegation/scripts/runner.py`, called as `python -B skills/delegation/scripts/runner.py --memory-mib 1024 --time-seconds 900 --output-bytes 10000000 --cwd <repository root> -- <command>`, without `MSYS_NO_PATHCONV`.
