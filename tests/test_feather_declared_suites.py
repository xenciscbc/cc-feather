"""Declared test suites ticket 01 (docs/specs/declared-test-suites.md, Testing Decisions): a project may keep a Test
suite catalogue at `.feather/test-suites.md`, tracked in Git, whose rules one delegation reference owns; with it, every
final check runs each Landing-required suite at the commit to be landed or tagged, at Final check scope `full` and
`related` alike, in off and in auto; a failure in a required check makes the run failed, and any other non-pass leaves
the final check not run at the needed scope, with no fix Claim and no Stop threshold count; each recorded final check
run has one line per suite; the decision at the end of the Plan lists the catalogue's gate changes since the Plan's base
revision; a suite's `Budget:` line counts as the project's resource guidance for it. The setup document and both
READMEs describe it. Tests check which sentences the shipped documents state, not how main applies them.

Ticket 02 adds the release side: before a release or tag, the release question for that commit has a suites part for
the Release-required suites that have no pass there, asked and recorded apart from its `full`/`related` part; only the
user's answer leaves a suite out, which removes only its `release` gate and excuses no failure; a release-only run of
suites is its own recorded entry; in off only the suites part is asked and nothing is recorded.

Ticket 03 adds acceptance writing: the Related-test acceptance template gains one sentence that has main read the
test-suites reference before writing acceptance in a checkout with a tracked catalogue, and the reference states the
affected part of a suite, what "the full suite" means there, when `full` membership is resolved, what acceptance using
a suite carries and which acceptance keeps its wording; the setup document and the Related-test acceptance procedure
point to it. The configuration tool's handling of 0.45.0's guidance is tested in test_feather_related_tests.

The existing pin this ticket replaces, updated where it is: in test_feather_resource_floor, the count of links to the
resource-risk runs reference.

Since docs/specs/test-suites-skill.md, ticket 02, the reference's new-test rules apply whether or not Related-test
acceptance is on, the installed delegation guidance points to the reference before any acceptance, test-design names
the suite expected to select each Recommended test, and ADR 0025 records the reversal; the Occasions, When it applies,
Wording kept and setup-document pins move to the new wording and the pointer count to six."""

from __future__ import annotations

import re
import unittest

from tests import feather_support
from tests.feather_support import config
from tests.test_feather_final_check import assert_critical_clauses

REFERENCES = config.ROOT / "skills" / "delegation" / "references"
OWNER = REFERENCES / "test-suites.md"
REVIEW_STATE = REFERENCES / "review-state.md"
RESOURCE_RISK_RUNS = REFERENCES / "resource-risk-runs.md"
SETUP = config.ROOT / "docs" / "setup.md"
POINTER = "read the [test-suites reference](test-suites.md) and follow it."
TEMPLATE = config.ROOT / "templates" / "related-tests.md"
PROCEDURE = config.ROOT / "skills" / "setup" / "references" / "related-tests.md"


def bullet(path, label: str) -> str:
    lines = [line for line in path.read_text(encoding="utf-8").splitlines() if line.startswith(f"- **{label}.**")]
    assert len(lines) == 1, (path.name, label, len(lines))
    return lines[0]


def setup_section() -> str:
    text = SETUP.read_text(encoding="utf-8")
    # The section's example holds a `## <suite name>` line inside a code fence, so it ends at the next `## ` heading
    # outside a fence. Remove-auto-land ticket 01 (01.11): no longer delimited by the Auto land heading.
    body, fenced = [], False
    for line in text.split("\n## Test suite catalogue\n", 1)[1].split("\n"):
        if line.startswith("```"):
            fenced = not fenced
        elif not fenced and line.startswith("## "):
            break
        body.append(line)
    return "\n".join(body)


class Pinned:
    assert_whole_sentence = feather_support.stop_threshold_assert_whole_sentence

    def assert_bullet(self, path, label, *sentences):
        text = bullet(path, label)
        for sentence in sentences:
            with self.subTest(path=path.name, label=label, sentence=sentence[:60]):
                self.assert_whole_sentence(sentence, text)


class CatalogueReferenceTests(Pinned, unittest.TestCase):
    """Acceptance item 1: the test-suites reference owns the catalogue's rules."""

    def test_the_location_and_that_only_a_tracked_file_is_used(self):
        self.assert_bullet(
            OWNER, "Location",
            "A project may keep a Test suite catalogue at `.feather/test-suites.md` in the Working checkout, tracked in "
            "Git with the code it tests.",
            "Main reads it from the checkout at the commit it works on, not from the main worktree as with the Handoff "
            "store.")
        self.assert_bullet(
            OWNER, "Tracked at the commit",
            "Main uses the catalogue only when Git tracks it at the commit it works on.",
            "Main establishes this with `git cat-file -e <commit>:.feather/test-suites.md`, which shows it only by "
            "exiting 0; review state's Final check already requires the workspace to equal the commit to be landed or "
            "tagged, so the file main reads there is that commit's.",
            "When the file exists but is untracked or ignored, main reports that, does not use it and points the user "
            "to the setup document's Test suite catalogue section.",
            "A project without a tracked catalogue is not affected by this reference.")

    def test_the_entry_format_and_the_pass_condition(self):
        self.assert_bullet(
            OWNER, "Entry format",
            "The catalogue is markdown with one `## <suite name>` section for each Declared test suite.",
            "Each section has four required labelled lines: `Command:`, with its working directory, flags and "
            "environment variables; `Prerequisites:`; `Passes when:`; and `Gates:`.",
            "It may also have the optional lines `Budget:`, `Conflicts:` and `Affected part:`.",
            "Main reads the file as text, and no tool parses it.")
        self.assert_bullet(
            OWNER, "Passes when",
            "`Passes when:` states positive evidence that main can see in the run's output that the required selection "
            "ran, such as a marker line or a count above zero for a named group.",
            "An allowed-skip rule, such as no SKIP for a named pattern, may be added to that evidence but never "
            "replaces it.")

    def test_the_gates_and_the_optional_lines(self):
        self.assert_bullet(
            OWNER, "Gates",
            "`Gates:` lists any of `landing`, `full` and `release`, or `none`.",
            "`landing` runs the suite at every final check, whatever its Final check scope; `full` makes the suite part "
            "of the project's full run, which the overall acceptance names and the final check runs at scope `full`; "
            "`release` runs it before a release or tag.",
            "A suite whose gates include `landing` is a Landing-required suite, and one whose gates include `release` "
            "is a Release-required suite.")
        self.assert_bullet(
            OWNER, "Optional lines",
            "`Budget:` states the project's resource guidance for the suite, as the [resource-risk runs "
            "reference](resource-risk-runs.md)'s The budget states.")

    def test_an_unclear_entry_lets_no_check_through(self):
        self.assert_bullet(
            OWNER, "An unclear entry",
            "When main cannot read an entry unambiguously, it reports the entry to the user.",
            "Until the entry is corrected or the user decides Accept and land naming it, every final check and release "
            "whose requirements the entry could affect counts as not run at the scope it needs.",
            "Main never guesses a gate and never treats an unclear entry as absent.")

    def test_the_results_and_the_precedence_of_failure(self):
        self.assert_bullet(
            OWNER, "A pass",
            "A Declared test suite passes only when its command succeeds and its output shows the evidence its "
            "`Passes when:` line states.")
        self.assert_bullet(
            OWNER, "Results that are not a pass",
            "A run whose assertions failed is a failure.",
            "A run whose prerequisites are missing, or whose output does not show its pass condition, has not run.",
            "A run stopped from outside has not completed, and is judged as the [resource-risk runs "
            "reference](resource-risk-runs.md)'s Main's floor states.",
            "Main keeps these three results apart, in its reports and in any record, and retries none of them "
            "automatically.")
        self.assert_bullet(
            OWNER, "Failure first",
            "A run whose assertions failed is a failure even when its output also lacks the pass condition.",
            # Remove-restatements ticket 01 (item 18): that a failed commit stays failed is review state's Final check's
            # alone, pinned there.
            "A failure in one suite is not hidden by another suite that did not run.")
        self.assert_bullet(
            OWNER, "A suite nothing requires",
            "A suite that no gate and no acceptance requires satisfies nothing when it is not run, and blocks nothing.")

    def test_when_main_reads_it_and_which_version_counts(self):
        self.assert_bullet(
            OWNER, "Occasions",
            # docs/specs/test-suites-skill.md, ticket 02: before any acceptance, whether or not Related-test
            # acceptance is on.
            "Main reads the catalogue at the commit it works on before writing any acceptance, whether or not "
            "Related-test acceptance is on, before every final check and before the release question.")
        self.assert_bullet(
            OWNER, "Which version counts",
            "Which suites are Landing-required suites and Release-required suites is resolved from the catalogue at the "
            "commit to be landed or tagged.")

    def test_the_reference_does_not_restate_the_stopped_run_rule_or_the_question_rule(self):
        text = OWNER.read_text(encoding="utf-8")
        for phrase in ("never as a failed run", "judged from what stopped it", "Asking in the conversation",
                       "in the message that ends its turn", "cc-feather states no numbers"):
            with self.subTest(phrase=phrase):
                self.assertNotIn(phrase, text)

    def test_no_other_file_restates_the_catalogue_rules(self):
        # The phrases only the owner states; the other files point to it.
        owned = ("git cat-file -e", "may be added to that evidence but never replaces it", "Main never guesses a gate",
                 "satisfies nothing when it is not run", "A failure in one suite is not hidden",
                 "Which suites are Landing-required suites and Release-required suites is resolved")
        others = [*sorted((config.ROOT / "skills").rglob("*.md")), *sorted((config.ROOT / "templates").rglob("*.md")),
                  SETUP, config.ROOT / "README.md", config.ROOT / "README.zh-TW.md",
                  config.ROOT / "docs" / "reference.md", config.ROOT / "docs" / "reference.zh-TW.md"]
        for path in others:
            text = path.read_text(encoding="utf-8")
            for phrase in owned:
                with self.subTest(path=path.relative_to(config.ROOT).as_posix(), phrase=phrase):
                    if path == OWNER:
                        self.assertGreaterEqual(text.count(phrase), 1)
                    else:
                        self.assertEqual(text.count(phrase), 0)

    def test_the_pointers_to_the_reference_resolve(self):
        found = 0
        for path in sorted((config.ROOT / "skills").rglob("*.md")):
            for link in re.findall(r"\]\(([^)]*test-suites\.md)\)", path.read_text(encoding="utf-8")):
                with self.subTest(path=path.name, link=link):
                    self.assertEqual((path.parent / link).resolve(), OWNER.resolve())
                found += 1
        # Review state's Final check and Final check scope, and the resource-risk runs reference's The budget; ticket 03
        # adds the Related-test acceptance procedure's pointer, docs/specs/test-suites-skill.md ticket 01 the
        # test-suites command's and its ticket 02 test-design's Expected suite.
        self.assertEqual(found, 6)


class FinalCheckTests(Pinned, unittest.TestCase):
    """Acceptance items 2, 3 and 5: review state's Final check, Final check scope and the decision at the end."""

    def test_every_final_check_runs_the_landing_required_suites(self):
        self.assert_bullet(
            REVIEW_STATE, "Final check",
            "When Git tracks a Test suite catalogue at the commit to be landed or tagged, every final check, at Final "
            "check scope `full` and `related` alike and in off and in auto, also runs each Landing-required suite at "
            "that commit, after main reads the catalogue there: " + POINTER,
            "A suite with both `landing` and `full` runs once per final check.",
            "Declared test suites run one at a time.")

    def test_the_required_checks_and_their_results(self):
        self.assert_bullet(
            REVIEW_STATE, "Final check",
            "The required checks of a final check are then a Landing-required suite at either scope, a suite the plan's "
            "overall acceptance names at `full`, and a suite a claim's primary acceptance names.",
            "Any failure in a required check makes the run failed, whatever else in the run did not run, and it is "
            "fixed as any final check failure is.",
            "A required check that has not passed without a failure, because its prerequisites are missing, its output "
            "does not show its pass condition or its run was stopped before it completed, leaves the final check not "
            "run at the scope the operation needs: main adds no fix claim for it, it does not count toward the "
            "failures at different commits in a row that stop the final check at the Stop threshold, and main reports "
            "it and waits for the user, who provides what is missing so that main runs it again, or decides accept and "
            "land naming the suite and its result.")

    def test_coverage_at_full_and_off(self):
        self.assert_bullet(
            REVIEW_STATE, "Final check",
            "At `full`, the command-by-command coverage above also applies to a claim's command that a suite's run "
            "covers.",
            "In off, the final check runs the Landing-required suites as part of its overall acceptance checks under "
            "off's rules, and still takes no pass from another session; neither the review mode nor Related-test "
            "acceptance switches the catalogue on or off.")

    def test_the_stopped_run_rule_stays_a_single_pointer(self):
        final = bullet(REVIEW_STATE, "Final check")
        self.assertEqual(final.count("stopped from outside"), 1)
        self.assertNotIn("in the message that ends its turn", final)

    def test_the_decision_at_the_end_lists_gate_changes(self):
        self.assert_bullet(
            REVIEW_STATE, "Accept and land at the end of the plan",
            "When the Test suite catalogue at the commit to be landed differs from the one at the plan's base "
            "revision, the list also states its gate changes: suites added, removed, or with gates added or dropped, "
            "the plan's base revision taken as Evidence for a regression states.",
            "In off, main's report before landing lists the gate changes of the Test suite catalogue between the plan's "
            "base revision and the commit to be landed in the same way, from the plan's base revision main establishes "
            "itself from Git in this session.")


class RecordedRunTests(Pinned, unittest.TestCase):
    """Acceptance item 4: one line per suite in each recorded final check run, and what a suite's recorded pass
    covers."""

    def test_each_suite_line_and_its_coverage(self):
        self.assert_bullet(
            REVIEW_STATE, "Recorded final check runs",
            "The entry also has one line for every Declared test suite the run ran, giving the command as run, whether "
            "it ran the whole suite or a narrowed part and which part, the conditions that decide what runs and how, "
            "the evidence of its pass condition, and its result: passed, failed, not run with the reason, or stopped.",
            "A suite's recorded pass covers that suite at that commit only under the conditions below for a recorded "
            "pass, and a narrowed run covers only its part, never the whole suite.",
            "A suite that passed inside a run that was otherwise incomplete still covers that suite, but a suite's "
            "recorded pass never makes a failed commit passed.")


class ReleaseQuestionTests(unittest.TestCase):
    """The release question's suites part: its critical clauses in review state and the test-suites reference, under the
    convention in docs/agents/rule-tests.md. K2 and K10 to K15 are the clauses docs/specs/rule-test-convention.md
    lists."""

    CLAUSES = (
        ("K2", "Final check scope",
         "The suites part is asked even when a valid `full` pass at that commit lets main skip",
         "the suites part is asked only without a valid `full` pass, or beside only some of them"),
        ("K2", "Final check scope",
         "In off, which has no `full`/`related` part, main asks only the suites part before a release or tag, in the "
         "conversation, records nothing, and takes",
         "in off, main releases or tags without asking about the suites, asks after the tag, or keeps an answer that a "
         "later session takes as the user's"),
        ("K10", "Final check scope",
         "Only the user's answer to the suites part, as this bullet defines the user's answer, leaves a suite out; a "
         "tool result other than the user's answer, a record, a role's report and a compaction summary never do, and "
         "while the suites part is pending",
         "a record or a role's report leaves a suite out"),
        ("K10", "Final check scope",
         "and while the suites part is pending, unanswered or answered unclearly, every suite it lists runs at that "
         "commit before the release or tag.",
         "without an answer the suites are left out, or run after the tag or at another commit"),
        ("K10", "Final check scope",
         "the suites part written there as pending before main asks it and replaced only by the user's answer to it.",
         "something other than the user's answer replaces the pending mark"),
        ("K10", "Final check scope",
         "asks whether to run it; it is part of the release question, so main asks it as Asking in the conversation "
         "states and waits for the answer.",
         "main decides which suites to leave out, goes on to the release while the question is unanswered, or keeps the "
         "answer beyond the commit a release question is for"),
        ("K10", "Final check",
         "Each Release-required suite still runs unless the user's answer to the release question's suites part leaves "
         "it out, a suite that is also a Landing-required suite included: the option",
         "a release outside the plan leaves a suite out without the user's answer on the suites"),
        # The sentence states no timing; the full stop in the pin makes "after the tag" fail.
        ("K10", "Final check",
         "and while it is pending, unanswered or answered unclearly, every suite it lists runs.",
         "without an answer the suites are left out, or run after the tag"),
        ("K10", "Dispatch record",
         "That entry also holds the release question's suites part, marked pending before main asks it, and the user's "
         "answer that replaces that mark, apart from its `full`/`related` part, and the record holds",
         "something other than the user's answer replaces the pending mark, one answer settles both parts, or the answer "
         "is kept without its commit"),
        ("K11", "Final check scope",
         "Leaving a suite out removes only its `release` gate at that commit: a suite that is also a Landing-required "
         "suite, or that an acceptance names, still has to pass, and leaving a suite out excuses no failure, so a "
         "failure observed at that commit keeps that commit failed, as Final check describes.",
         "leaving a suite out also removes its `landing` gate, holds at another commit or excuses a failure, or a "
         "later pass clears one"),
        ("K11 and K14", "Final check",
         "the option removes only its `landing` gate and the suites part only its `release` gate, so it runs unless both "
         "remove them;",
         "either choice removes both gates"),
        # The words before this text may change places; test_a_kept_suite_runs_at_that_commit holds them.
        ("K12", "Final check scope",
         "before the release or tag: a failure among them keeps that commit failed, and a kept suite whose prerequisites "
         "are missing, whose output does not show its pass condition or whose run was stopped from outside blocks the "
         "release or tag until the user decides, as Final check describes for a required check that has not passed "
         "without a failure.",
         "a kept suite runs after the tag, or one that failed or could not run does not block it, or only until main "
         "decides"),
        ("K13", "Final check scope",
         "and takes a suite's pass only from its own run in this session at that commit, never from a record or another "
         "session.",
         "in off, a recorded pass or one from another session or commit serves"),
        ("K14", "Final check",
         "The option skips only the final check: the plan's overall acceptance, the rerun of each claim's primary "
         "acceptance and the Landing-required suites, the last named one by one in the question.",
         "releasing without the final check also skips the Release-required suites"),
        ("K14", "Final check scope",
         "At a release outside the plan, once the user's answer expressly chose for that SHA to release without the "
         "final check, that choice also removes a suite's `landing` gate and the need of an acceptance that names it, "
         "as Final check describes;",
         "a `landing` gate falls without the user's express choice for that SHA, or more than it and an acceptance falls"),
        ("K14", "Final check scope",
         "it removes no `release` gate and excuses no failure.",
         "releasing without the final check also removes the `release` gate or excuses a failure"),
        ("K15", "Final check scope",
         "When Git tracks a Test suite catalogue at the commit to be released or tagged, in off and in auto, the release "
         "question for that commit has a suites part when at least one Release-required suite at that commit has no pass "
         "there, from main's own run in this session at that commit or, in auto, from a recorded pass that meets the "
         "conditions Recorded final check runs states;",
         "another commit's catalogue or main's judgement decides whether main asks, or a pass at another commit or a "
         "recorded pass that no longer holds spares a suite the question"),
        ("K15", "Recorded final check runs",
         "with each claim's reading-set hash, the time the run ended and one line for each suite it ran in the form above",
         "a release-only run is recorded as passed without each suite's result, or without what shows it still holds"),
        ("K15", "Recorded final check runs",
         "a suite's pass in it covers that suite at that commit only under the conditions below for a recorded pass, "
         "other than the one on scope.",
         "a release-only run's pass holds whatever changed since, or at another commit"),
        ("separate parts", "Final check scope",
         "the suites part and its answer are recorded apart from the `full`/`related` part and its answer in the release "
         "question's entry for that commit, the suites part written there",
         "an answer on `full` or `related` also settles the suites, or the answer on the suites is kept without its "
         "commit"),
        ("separate parts", "Final check",
         "in auto the suites part is still written as pending, asked and recorded apart from the option, as Final "
         "check scope describes, and",
         "choosing to release without the final check also settles the suites"),
        ("release-only run", "Recorded final check runs",
         "a run of Release-required suites at the commit to be released or tagged that the release question's suites "
         "part keeps, outside a final check run, is its own entry at that commit, with each claim's",
         "a run of a few suites is recorded as a final check run and makes its commit passed, or a run at an earlier "
         "commit serves the release"),
        ("release-only run", "Dispatch record",
         "the record holds each release-only run of suites as its own entry at its commit, as Recorded final check "
         "runs describes.",
         "a run of a few suites is recorded as a final check run, or without its commit"),
        ("landing suites", "Final check scope",
         "When Git tracks a Test suite catalogue at the commit to be landed or tagged, a run at `related` also runs every "
         "Landing-required suite, as a run at `full` does, as Final check describes.",
         "choosing `related` leaves out Landing-required suites, or another commit's catalogue decides whether they "
         "run"),
    )

    def test_each_critical_clause_stands_in_its_block(self):
        assert_critical_clauses(self, self.CLAUSES)

    def test_a_kept_suite_runs_at_that_commit(self):
        # K12. Wrong rule: a suite the answer keeps need not run, or a run at an earlier commit serves, also beside one
        # at that commit. How the suites follow each other may be said in other words, before or after the commit.
        scope = feather_support.rule_block(feather_support.REVIEW_STATE, "Final check scope")
        kept = "The suites the answer keeps run "
        self.assertEqual(scope.count(kept), 1)
        where = scope.split(kept)[1].split("before the release or tag:")[0]
        where = re.sub(r"one (?:at a time|after another|by one)|\band\b|,", "", where)
        self.assertEqual(where.split(), ["at", "that", "commit"])

    def test_the_suites_part_leaves_no_suite_out_of_the_question(self):
        # K10. Wrong rule: main leaves a suite it judges unneeded out of the question, so nobody decides on it, or
        # decides on it itself. The verb may be either word.
        self.assertRegex(feather_support.rule_block(feather_support.REVIEW_STATE, "Final check scope"),
                         r"\. The suites part (?:lists|names) each suite it asks about (?:together )?with "
                         r"(?:that suite's|its) prerequisites,? and asks whether to run it;")

    def test_the_pass_and_the_suites_are_those_of_that_commit(self):
        # K15. Wrong rule: main judges what a suite's pass is and which suites a release needs, or takes them from
        # another commit. The test-suites reference may be named before or after them.
        both = r"what a suite's pass is,? and which suites are Release-required suites at that commit"
        owner = "the test-suites reference states"
        self.assertRegex(feather_support.rule_block(feather_support.REVIEW_STATE, "Final check scope"),
                         rf"; (?:{both}, are (?:as|what) {owner}|{owner} {both}): read the \[test-suites reference\]"
                         r"\(test-suites\.md\) and follow it\. ")

    def test_a_release_only_run_is_recorded_as_a_final_check_run_is(self):
        # K15. Wrong rule: main writes the entry whenever it likes, so what it reads then hides a change since the run.
        # The semicolon ends the clause.
        self.assertRegex(feather_support.rule_block(feather_support.REVIEW_STATE, "Recorded final check runs"),
                         r"in the form above, written (?:as a final check run's entry is|like a final check run's "
                         r"entry);")

    def test_the_catalogue_at_the_released_commit_decides_the_suites(self):
        assert_critical_clauses(self, (
            ("K15", "Release",
             "Which suites are Release-required suites at a release or tag is decided by the catalogue at the commit to "
             "be released or tagged.",
             "the catalogue of another commit, or for a tag main itself, decides which suites a release needs"),
            ("K10 and K12", "Release",
             "Release-required suites run through review state's release question, as its Final check scope states, "
             "and are never added",
             "main decides which of them run, or runs them after the tag without a question"),
        ), path=OWNER.relative_to(config.ROOT).as_posix())

    def test_how_main_asks_stays_with_its_owner(self):
        self.assertNotIn("suites part", bullet(REVIEW_STATE, "Asking in the conversation"))
        self.assertNotIn("in the message that ends its turn", bullet(REVIEW_STATE, "Final check scope"))


class AcceptanceWritingTests(Pinned, unittest.TestCase):
    """Ticket 03: the template's pointer, the reference's Acceptance section, and the pointers to it."""

    def acceptance(self):
        return OWNER.read_text(encoding="utf-8").split("\n## Acceptance\n", 1)[1]

    def test_the_template_gains_one_self_contained_pointer(self):
        sentence = ("When the Working checkout has a Test suite catalogue at `.feather/test-suites.md` tracked in Git, "
                    "main reads the delegation skill's test-suites reference before writing acceptance and follows it.")
        text = TEMPLATE.read_text(encoding="utf-8")
        self.assert_whole_sentence(sentence, text)
        # The catalogue's path and the reference's name, both in that one sentence.
        self.assertEqual(text.count("test-suites"), 2)
        self.assertEqual(text.count("`.feather/test-suites.md`"), 1)
        for phrase in ("in the message that ends its turn", "Asking in the conversation", "Gates:", "`full`"):
            with self.subTest(phrase=phrase):
                self.assertNotIn(phrase, text)

    def test_the_section_says_when_it_applies(self):
        self.assert_bullet(
            OWNER, "When it applies",
            # docs/specs/test-suites-skill.md, ticket 02: only the narrowing rules stay tied to the setting.
            "This section applies to acceptance main writes in a project with a tracked Test suite catalogue.",
            "The affected part, The full suite and `full` membership apply only while Related-test acceptance is on; "
            "the other rules of this section apply whether or not it is on.",
            "The installed delegation guidance has main read this reference before writing any acceptance in such a "
            "project, and the Related-test acceptance rule, written once in its template, points here too; this "
            "section states what that rule's terms mean with a catalogue and does not change the rule otherwise.")

    def test_the_affected_part_with_its_reason_and_the_whole_suite_fallback(self):
        self.assert_bullet(
            OWNER, "The affected part",
            "A Claim whose related tests are in a Declared test suite names that suite's command narrowed to the part "
            "the change affects, with one sentence on why that part covers the change.",
            "When the affected part cannot be determined, the Claim names the whole suite.",
            "A Claim does not add a Landing-required suite unrelated to its change; the final check runs it.")

    def test_each_full_suite_case_maps_to_the_suites_with_gate_full(self):
        self.assert_bullet(
            OWNER, "The full suite",
            "Where the Related-test acceptance rule names the full suite, main names the suites whose gates include "
            "`full`, each with its command and pass condition.",
            "When the catalogue has no suite whose gates include `full`, each of these cases names the full suite "
            "as it would without a catalogue.",
            "For Release-required suites and a Claim's acceptance, Release above applies.")
        # docs/specs/single-claim-overall-acceptance.md, Requirement 4: each case the list names, without which main
        # would leave the suites with gate `full` out of that acceptance.
        for case in ("That holds for a Claim that changes shared test support or build configuration,",
                     "a Claim whose related tests cannot be determined,",
                     "the release Claim unless the Plan's overall acceptance names those suites,",
                     "the only Claim of a Plan the user wrote without overall acceptance,",
                     "and the overall acceptance main adds."):
            with self.subTest(case=case):
                self.assertEqual(bullet(OWNER, "The full suite").count(case), 1)

    def test_full_membership_is_resolved_when_the_overall_acceptance_is_written(self):
        self.assert_bullet(
            OWNER, "`full` membership",
            "Which suites have gate `full` is resolved when main writes the overall acceptance, which names them with "
            "their commands and pass conditions in its own text.",
            "A later change to the catalogue does not alter an overall acceptance already written; changing which "
            "suites it names is a change to the acceptance, made as any change to acceptance is.")

    def test_acceptance_using_a_suite_carries_the_entry(self):
        self.assert_bullet(
            OWNER, "The entry in the acceptance",
            "Acceptance that uses a Declared test suite carries the entry's command, prerequisites, pass condition and "
            "budget, when the entry has one, in its own text, so the Claim's reading set holds them.")

    def test_acceptance_that_keeps_its_wording_and_meaning(self):
        self.assert_bullet(
            OWNER, "Wording kept",
            "Acceptance the user wrote, existing specs and tickets, a fix Claim's acceptance, and acceptance that says "
            "\"the full suite\" keep their wording and meaning.")
        # Remove-auto-land ticket 01 (01.10, B6.2): the restatement and the transitional sentence are removed.
        for removed in ("This section never changes what acceptance that says \"the full suite\" runs.",
                        "New tests in a suite applies only to acceptance main writes after it."):
            with self.subTest(removed=removed):
                self.assertNotIn(removed, bullet(OWNER, "Wording kept"))

    def test_new_tests_show_they_ran_and_gaps_are_reported(self):
        """docs/specs/test-suites-skill.md, ticket 02."""
        self.assert_bullet(
            OWNER, "New tests in a suite",
            "A Claim that adds tests a Declared test suite is expected to select gets, in its primary acceptance, that "
            "suite's command, narrowed to the affected part where The affected part allows it, with the condition that "
            "its output shows the new tests executed and passed, such as per-test result lines or a report file, and "
            "which skips, if any, are allowed.",
            "A test name in a listing, a skip line or cached output is not that evidence.")
        self.assert_bullet(
            OWNER, "Evidence the command cannot show",
            "When the suite's command cannot show that evidence without changing it, such as a quiet runner without "
            "per-test output, main reports the gap and proposes either a confirmed change to the catalogue entry or a "
            "separately stated acceptance check that does show it.",
            "Main keeps a catalogue command as the entry states it unless the user confirms a change, and an exit code "
            "alone is never that evidence.")
        self.assert_bullet(
            OWNER, "Gaps reported",
            "When the tests a Claim adds are expected to be Uncatalogued tests, or need a prerequisite no entry names, "
            "main lists them in its report, pointing to `/cc-feather:test-suites`, and the user decides whether to "
            "change the catalogue.")
        self.assert_bullet(
            OWNER, "Residual risk",
            "Unplanned edits and acceptance the user wrote get no check under this section.",
            "Running `/cc-feather:test-suites` shows whether the catalogue and the tests agree, not that any test ran.")
        # The bullets sit in the Acceptance section, before Wording kept's successor and after the entry rule.
        labels = [line.split("**")[1] for line in self.acceptance().splitlines() if line.startswith("- **")]
        self.assertEqual(labels, ["When it applies.", "The affected part.", "The full suite.", "`full` membership.",
                                  "The entry in the acceptance.", "New tests in a suite.",
                                  "Evidence the command cannot show.", "Gaps reported.", "Wording kept.",
                                  "Residual risk."])

    def test_the_section_restates_neither_the_release_rule_nor_rules_owned_elsewhere(self):
        section = self.acceptance()
        for phrase in ("only because of the release", "in the message that ends its turn", "Asking in the conversation",
                       "never as a failed run", "judged from what stopped it", "resource-risk-runs.md"):
            with self.subTest(phrase=phrase):
                self.assertNotIn(phrase, section)

    def test_the_setup_document_and_the_procedure_point_to_the_reference(self):
        setup = " ".join(SETUP.read_text(encoding="utf-8").split("\n## Related-test acceptance\n", 1)[1]
                         .split("\n## ", 1)[0].split())
        for sentence in (
                # docs/specs/test-suites-skill.md, ticket 02.
                "In a project whose Working checkout tracks a Test suite catalogue, the installed delegation guidance "
                "has main read the delegation skill's test-suites reference "
                "(`skills/delegation/references/test-suites.md`) before writing any acceptance, whether or not this "
                "setting is on, and the rule points to it too; that reference states what the rule's terms mean with "
                "the catalogue and how new tests are verified, and this document does not restate it.",
                "A scope saved `on` renders the sentence that points to the reference only after setup update: until "
                "then `check` reports that the delegation guidance is from an older template, and `review` that "
                "changes a saved setting asks for setup update first.",
                "To downgrade, reinstall the older plugin and run its setup update in each scope saved `on`, which "
                "renders that version's rule without the sentence; a scope without a saved setting needs nothing for "
                "this rule.",
                "Going back from 0.51.0 or later to an earlier plugin needs that version's setup update in every scope "
                "where delegation is installed, because the delegation guidance carries the sentence that points to the "
                "reference."):
            with self.subTest(sentence=sentence[:60]):
                self.assert_whole_sentence(sentence, setup)
        procedure = PROCEDURE.read_text(encoding="utf-8")
        self.assert_whole_sentence(
            "Where the Working checkout tracks a Test suite catalogue, the template has main read [the delegation "
            "test-suites reference](../../delegation/references/test-suites.md) before writing acceptance, and that "
            "reference, not this procedure, states what the rule means with the catalogue.", procedure)
        self.assertEqual(procedure.count("test-suites.md"), 1)
        # Neither copies the reference's Acceptance section.
        for place, text in (("setup.md", setup), ("procedure", procedure)):
            for phrase in ("narrowed to the part the change affects", "names the whole suite",
                           "resolved when main writes the overall acceptance", "keep their wording and meaning"):
                with self.subTest(place=place, phrase=phrase):
                    self.assertNotIn(phrase, text)

class GuidanceAndDecisionRecordTests(unittest.TestCase):
    """docs/specs/test-suites-skill.md, ticket 02: the delegation guidance template's one sentence, test-design's
    Expected suite and ADR 0025. The configuration tool's rendering and `check` of the sentence are tested in
    test_feather_related_tests."""

    GUIDANCE_SENTENCE = ("When main writes a Claim's acceptance and the Working checkout tracks `.feather/test-suites.md`, "
                         "it reads cc-feather:delegation's test-suites reference first and follows it.")

    def test_the_delegation_guidance_template_carries_the_sentence_once(self):
        template = (config.ROOT / "templates" / "CLAUDE.md").read_text(encoding="utf-8")
        self.assertEqual(template.count(self.GUIDANCE_SENTENCE), 1)
        # It follows the paragraph on reading cc-feather:delegation and restates no catalogue rule.
        before = template.split(self.GUIDANCE_SENTENCE, 1)[0]
        self.assertTrue(before.rstrip().endswith("report the limitation and stop the affected delegation or required "
                                                 "review."))
        for phrase in ("executed and passed", "Uncatalogued", "Landing-required"):
            with self.subTest(phrase=phrase):
                self.assertNotIn(phrase, template)

    def test_test_design_names_the_expected_suite_only_with_a_catalogue(self):
        design = (config.ROOT / "skills" / "test-design" / "SKILL.md").read_text(encoding="utf-8")
        paragraph = next(p for p in design.split("\n\n") if p.startswith("**Expected suite.**"))
        for sentence in (
                "**Expected suite.** Only when the target's Working checkout tracks a Test suite catalogue, each "
                "Recommended test's statement also names the Declared test suite or suites expected to select it, or "
                "that this cannot be established, reading the catalogue as [the delegation skill's test-suites "
                "reference](../delegation/references/test-suites.md) describes.",
                "A Recommended test expected to be an Uncatalogued test, or to need a prerequisite no entry names, is "
                "also listed under Decisions for the user.",
                "Without a catalogue this paragraph does not apply, and the report does not suggest creating one."):
            with self.subTest(sentence=sentence[:60]):
                self.assertIn(sentence, paragraph)
        # It sits with the other per-test rules of Design the tests, before Gated new tests.
        self.assertLess(design.index("**Expected suite.**"), design.index("**Gated new tests.**"))
        self.assertLess(design.index("**Each Recommended test states:**"), design.index("**Expected suite.**"))

    ADR = config.ROOT / "docs" / "adr" / "0025-a-user-invoked-command-drafts-and-checks-the-test-suite-catalogue.md"

    def test_adr_0025_records_the_decisions(self):
        adr = " ".join(self.ADR.read_text(encoding="utf-8").split())
        for statement in (
                "**A command the user invokes**, `/cc-feather:test-suites`, drafts a catalogue when the project has none "
                "and checks it when it has one.",
                "**\"Never creates, edits or proposes edits on its own\" becomes \"never creates or edits on its "
                "own\".**",
                "**New tests show they ran.**",
                "**The catalogue rules are read before any acceptance.**",
                "This supersedes the declared test suites spec's exclusion of a generating tool and its \"proposes "
                "edits\" clause; that spec as shipped is not rewritten.",
                "The command is not an automatic editor, a parser or a configuration setting:"):
            with self.subTest(statement=statement[:60]):
                self.assertIn(statement, adr)
        # The earlier spec stays as shipped.
        spec = (config.ROOT / "docs" / "specs" / "declared-test-suites.md").read_text(encoding="utf-8")
        self.assertIn("cc-feather never creates, edits or proposes edits to it on its own", spec)


class BudgetTests(Pinned, unittest.TestCase):
    """Acceptance item 6: a suite's `Budget:` line in the resource-risk runs reference's budget order."""

    def test_the_budget_line_counts_as_project_guidance(self):
        self.assert_bullet(
            RESOURCE_RISK_RUNS, "The budget",
            "A Declared test suite's `Budget:` line counts as the project's resource guidance for that suite: it never "
            "overrides the user's statement in this session, the Plan's execution conditions or an approved Execution "
            "method, and when other project guidance states a different budget for the same suite, main asks the user.",
            "For the Test suite catalogue, " + POINTER,
            "cc-feather states no numbers.")


class GlossaryTests(unittest.TestCase):
    """Acceptance item 7: the Final check scope entry and the four catalogue entries, each defined once."""

    assert_whole_sentence = feather_support.stop_threshold_assert_whole_sentence

    PINS = {
        "Final check scope": (
            "In a project with a Test suite catalogue, both scopes also run every Landing-required suite.",),
        "Test suite catalogue": (
            "A project's optional list of its Declared test suites, kept in `.feather/test-suites.md` of the Working "
            "checkout and tracked in Git with the code it tests.",),
        "Declared test suite": (
            "It passes only when the command succeeds and its output shows positive evidence that the required tests "
            "ran.",
            "A run whose assertions failed is a failure."),
        "Landing-required suite": (
            "A Declared test suite whose gates include `landing`.",
            "Every final check runs it at the commit to be landed or tagged, at Final check scope `full` and `related` "
            "alike; when it has not passed there, the final check has not run at the scope the operation needs, so "
            "landing with it needs Accept and land that names it."),
        "Release-required suite": (
            "A Declared test suite whose gates include `release`.",
            # Delegation rule conflicts ticket 01 (D): the glossary names the same exception as Final check scope.
            "Leaving it out removes only its `release` gate at that commit, never a `landing` gate or an acceptance "
            "that names it, and waives no failure; the report of the release says which suites it left out.",
            "The exception is a release outside the plan: once the user's answer expressly chose for that SHA to "
            "release without the final check, that choice also removes a `landing` gate and the need of an acceptance "
            "that names it, though never a `release` gate, and waives no failure.",
        ),
    }

    def test_each_entry_is_defined_once_and_pinned(self):
        text = (config.ROOT / "CONTEXT.md").read_text(encoding="utf-8")
        entries = feather_support.glossary_entries(text)
        for term, sentences in self.PINS.items():
            with self.subTest(term=term):
                self.assertEqual(text.count(f"**{term}**:"), 1)
            for sentence in sentences:
                with self.subTest(term=term, sentence=sentence[:60]):
                    self.assert_whole_sentence(sentence, entries[term])


class DocumentTests(unittest.TestCase):
    """Acceptance item 8: the setup document's section and the paired README sentence."""

    assert_whole_sentence = feather_support.stop_threshold_assert_whole_sentence

    def test_the_setup_section_points_to_the_reference_and_shows_the_ignore(self):
        section = setup_section()
        for sentence in (
                "Landing-required suites, those whose gates include `landing`, run at every final check at Final check "
                "scope `full` and `related` alike, in auto and in off, so `related` never leaves them out.",
                "The rules for the catalogue, such as what counts as a pass and when main reads the file, are in the "
                "delegation skill's test-suites reference (`skills/delegation/references/test-suites.md`); this section "
                "describes them without restating them."):
            with self.subTest(sentence=sentence[:60]):
                self.assert_whole_sentence(sentence, " ".join(section.split()))
        self.assertIn("```gitignore\n/.feather/*\n!/.feather/test-suites.md\n```", section)

    def test_the_setup_section_has_one_example_entry(self):
        section = setup_section()
        example = section.split("```markdown\n", 1)[1].split("```", 1)[0]
        self.assertEqual(len(re.findall(r"^## ", example, re.M)), 1)
        for label in ("Command:", "Prerequisites:", "Passes when:", "Gates:"):
            with self.subTest(label=label):
                self.assertEqual(len(re.findall(rf"^{re.escape(label)} ", example, re.M)), 1)
        self.assertEqual(section.count("```markdown\n"), 1)

    def test_both_readmes_mention_it_in_a_paired_sentence(self):
        english = feather_support.review_rules_source("README.md#Final check scope")
        chinese = feather_support.review_rules_source("README.zh-TW.md#最終檢查範圍")
        self.assert_whole_sentence(
            "In a project that tracks a Test suite catalogue in `.feather/test-suites.md`, both scopes also run every "
            "suite whose gates include `landing`, as the [setup document](docs/setup.md#test-suite-catalogue) "
            "describes.", english)
        self.assert_whole_sentence(
            "在用 Git 追蹤 `.feather/test-suites.md` 測試套件目錄的專案中，兩種範圍也都會執行每個 gates 含 `landing` 的套件，"
            "如 [setup 文件](docs/setup.md#test-suite-catalogue)所述。", chinese)


if __name__ == "__main__":
    unittest.main()
