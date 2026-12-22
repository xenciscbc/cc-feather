# A Plan of one Claim leaves the full suite to the final check

Label: `ready-for-agent`

Vocabulary follows [CONTEXT.md](../../CONTEXT.md). This spec changes one part of the rule in [Related-test acceptance](related-test-acceptance.md) and releases it as 0.55.0, together with the release-question correction already on main (rule-test-convention ticket 02). Rule text is tested by [the rule test convention](../agents/rule-tests.md).

## Problem Statement

With Related-test acceptance on, a Plan of several Claims runs each Claim's related tests and leaves the full suite to its overall acceptance, which the final check runs at Final check scope `full`. A Plan of one Claim does not: "The only Claim of a Plan without overall acceptance keeps the full suite itself."

So the smallest Plans test the most:

- The full suite is the Claim's primary acceptance, so main's acceptance, outcome verification and the final check each run it: at least three runs, and more after each fix.
- The user is never asked about the Final check scope, because the Plan has no overall acceptance apart from its Claim's, and both scopes would run the same checks. The user cannot choose `related`.

A user met this on 2026-12-22 in another project: a one-ticket change ran the database tests of an unrelated module.

The sentence was written for 0.34.0 so that the final check of a one-ticket Plan still ran the full suite. The Final check scope, which lets the user decide that, came a week later, and the sentence was not revisited.

## Solution

A Plan of one Claim follows the same rule as a Plan of several. Main names the related tests in the Claim's acceptance and adds an overall acceptance that names the full suite. The final check then runs the full suite once at `full`, and the user is asked for the scope before implementation, as for any other Plan.

## Requirements

1. **The rule** (`templates/related-tests.md`), its only owner:
   1. When main writes a Plan that has no overall acceptance, it adds one that names the full suite, whether the Plan has one Claim or several. Where it is written and what it states about itself stay as today. The sentence becomes: "When main writes a Plan, with one Claim or several, that has no overall acceptance, it adds one that names the full suite where the Plan is written, in the spec for tickets of a spec."
   2. The sentence on the only Claim is narrowed to a Plan the user wrote: when such a Plan has no overall acceptance, its only Claim keeps the full suite. The sentence becomes: "The only Claim of a Plan the user wrote without overall acceptance keeps the full suite itself."
   3. No other sentence of the rule changes. A Claim that changes shared test support or build configuration, or whose related tests cannot be determined, still names the full suite itself.
2. **The catalogue's terms** (`skills/delegation/references/test-suites.md`, The full suite): the list of cases names "the only Claim of a Plan the user wrote without overall acceptance". Nothing else there changes.
3. **Documents.** The glossary entry (`CONTEXT.md`) Related-test acceptance agrees with Requirement 1. The setup document (`docs/setup.md`) and both reference documents (`docs/reference.md`, `docs/reference.zh-TW.md`) each say, once and in their own words, that a Plan of one Claim works the same way, so main asks about its Final check scope. None of these files, the template or the catalogue reference uses "a Plan of one Claim", "a plan of one claim" or "只有一個 claim": an existing test (`test_light_is_recommended_by_content_not_by_the_number_of_claims`) forbids them, and it does not change. The READMEs' description is already true and does not change.
4. **Tests**, by the convention:
   1. The critical clauses are Requirement 1.1's "with one Claim or several" and 1.2's fallback. Losing either would let a Plan reach landing with the full suite neither in its acceptance nor in a question to the user. Each is pinned once in each rule sentence that states it.
   2. The old sentence, and "a Plan of several Claims that has no overall acceptance", are absent from `templates/` and `skills/`.
   3. The whole-sentence pins on the sentences this spec changes move to the convention; other tests stay as they are. The glossary is no longer pinned by sentence for this entry.
   4. The test that compares the template with the 0.45.0 text gives way to these; the test that a scope installed from an older template is reported and updated stays.
   5. Two tests in `tests/test_feather_config.py`, class `RetiredAutoLandTests`, change because a rule 0.53.0 rendered for a scope saved `on` is now from an older template: `test_a_state_without_auto_land_is_not_affected` and the first part of `test_review_of_another_setting_removes_both_or_refuses`. They change only for that. Afterwards tests still show that a 0.53.0 state without a saved `on` keeps its bytes; that `review` removes a retired Auto land from an exact 0.53.0 rendering without a saved `on`; and that a 0.53.0 scope saved `on`, with and without a retired Auto land, is refused by `review`, unchanged, until setup update, which renders the new rule.
5. **Release 0.55.0.**
   1. `.claude-plugin/plugin.json` says 0.55.0. Both READMEs open their update notes with a 0.55.0 note, before the 0.54.1 note, and `docs/setup-validation.md` gets a 0.55.0 entry after its last one.
   2. The note and the entry say what changes: a Plan of one Claim now gets an overall acceptance and a question about its Final check scope, and a valid `full` pass no longer lets a release skip the question about Release-required suites (rule-test-convention ticket 02, on main at `be8b268`).
   3. They say who needs `/cc-feather:setup update`: a scope that saved Related-test acceptance `on`, because its guidance carries the rule. Any other installation updated from 0.54.1 needs only the plugin update and a fresh session. They say how to go back to 0.54.1: reinstall it, and run its setup update in each scope saved `on`.
   4. The claim's report shows once, with the tools of 0.54.1 and of this release in temporary directories, that Requirement 5.3 is true in project and user scope: the older guidance is reported and updated, and going back restores the 0.54.1 rule.
   5. The release's tests follow the convention: they check the version, that the note is present and first in both languages and names setup update and the way back, and that the entry exists without placeholders. They do not pin sentences of the note or the entry. The 0.54.1 release tests change only where they say that 0.54.1 is the newest release.

## Consequences

- At `full`, a one-Claim Plan runs the full suite once instead of at least three times. At `related` it does not run it.
- The user answers one more question before a one-Claim Plan is implemented. Until the answer is recorded the scope is `full`.
- A one-Claim release Plan now has an overall acceptance, so its Claim names the related tests, and the user may release on `related` through the existing release question, as for a Plan of several Claims. Release-required suites are asked about as before.
- In `off`, and at Review level `light`, no scope is asked and the final check runs the overall acceptance, so the full suite still runs before landing.

## Decisions

- **Reuse the existing rule.** The final check, the scope question and the release question already handle a Plan with an overall acceptance; none of them changes.
- **Keep a fallback for the user's Plans.** Main does not add acceptance to a Plan the user wrote, so without the fallback such a Plan would silently lose the full suite.
- **No exemption from the question.** When the only Claim names the full suite itself (Requirement 1.3), the user is still asked for a scope although both choices run it. An exemption would make the release case circular, since a release Claim names the full suite only when the overall acceptance does not.
- **Existing work keeps its wording.** Specs and tickets already written are not changed. A user who wants the new behaviour for one asks main to rewrite its acceptance.
- **Not Security-critical.** Neither ticket makes a Security-critical change. The change decides which tests main writes into acceptance. Who may land or release, and what a failure or missing answer means, do not change. Plan review confirms this classification.

## Out of Scope

- `skills/delegation/references/review-state.md`, the plan-review, code-review, outcome-verification and Adversarial review procedures, and the role templates.
- The configuration tool, the setting's values and its default.
- A way to leave named tests out of "the full suite". A project does that with a Test suite catalogue or in its own `CLAUDE.md`.
- Rewriting older release tests beyond what the 0.55.0 release needs.

## Tickets

1. **The rule, its documents and its tests** (Requirements 1 to 4).
2. **Release 0.55.0** (Requirement 5), blocked by 1. Creating and pushing the tag waits for the user's own instruction.

## Overall acceptance

This is the Plan's overall acceptance, which the final check runs once for each commit to be landed or tagged that needs one, not once for each Claim; it is not part of any Claim's acceptance, and each ticket cites it. It names the catalogue's suites whose gates include `full` at `be8b268`. The shared prerequisites are the catalogue's: Python 3.11 or later, Git with full history and tags, `FEATHER_LINK_TEST_DIR` set to a directory on an NTFS volume outside any Git repository with no agent instruction files above it, and on Windows `icacls` and `USERNAME`. Every command runs in the repository root. Suites run one at a time.

- `feather`: `python -B -m unittest discover -s tests -t . -p "test_feather_*.py"`, outside the Runner and any Windows job object; passes when the output reports `Ran N tests` with N above 0 and ends with `OK` or `OK (skipped=K)`, K at most 18 on Windows. Budget: about 150 s.
- `handoff`: `python -B -m unittest discover -s tests -t . -p "test_handoff_*.py"`, inside the Runner; passes as `feather`, K at most 11 on Windows. Budget: about 106 s.
- `leases`: `python -B -m unittest discover -s tests -t . -p "test_leases_*.py"`, inside the Runner; passes as `feather`, with no skip on Windows. Budget: about 74 s.
- `merge-upstream`: `python -B -m unittest discover -s tests -t . -p "test_merge_upstream_*.py"`, inside the Runner; passes as `leases`. Budget: about 19 s.
- `speedup-record`: `python -B -m unittest discover -s tests -t . -p "test_speedup_*.py"`, inside the Runner; passes as `leases`. Budget: about 7 s.
- `plugin-portability`: `python -B -m unittest discover -s tests -t . -p "test_plugin_*.py"`, inside the Runner; passes as `feather`, K at most 1 on Windows. Budget: about 3 s.

The Runner is `skills/delegation/scripts/runner.py`, called as `python -B skills/delegation/scripts/runner.py --memory-mib 1024 --time-seconds 900 --output-bytes 10000000 --cwd <repository root> -- <command>`, without `MSYS_NO_PATHCONV`.
