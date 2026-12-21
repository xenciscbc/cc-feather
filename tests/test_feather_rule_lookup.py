"""Split-test-guards ticket 01 (docs/specs/split-test-guards.md, Acceptance 01.5, invariants I1 to I4): the exact lookup of
a labelled block of a delegation rule file and the whole-file read in shared test support. The lookup takes only the one
block whose label is exactly the label, under a '## ' heading when one is given; no match, several matches, a revision
that does not exist, a file missing at the revision and any other Git failure are five named errors, never a skip or an
empty text, and an allowed-absent read turns no match and a missing file into an Absent value. Every negative case runs
on texts supplied in memory, never on the working tree."""

from __future__ import annotations

import subprocess
import unittest
from unittest import mock

from tests import feather_support
from tests.feather_support import config

REVIEW_STATE = "skills/delegation/references/review-state.md"
RESOURCE_RISK_RUNS = "skills/delegation/references/resource-risk-runs.md"
ADVERSARIAL_REVIEW = "skills/delegation/references/adversarial-review.md"
TEST_SUITES = "skills/delegation/references/test-suites.md"
# A revision name no checkout holds: Git reports it as unknown, without an error.
NO_REVISION = "refs/tags/split-test-guards-no-such-revision"

# A bullet with indented options and a continuation line, as review state's Implemented before plan review.
IMPLEMENTED = (
    "- **Implemented before plan review.** In auto, main asks which of two calls comes first:\n"
    "  - plan review first: an automatic call of the flow covering the whole plan;\n"
    "  - straight to code review: recorded as a waiver of the missing READY.\n"
    "  Main dispatches neither call until the user answers."
)
REVIEW_STATE_TEXT = (
    "# Review state\n\n"
    "## Rules\n\n"
    f"{IMPLEMENTED}\n"
    "- **Claim changes.** When a REVISE blocker needs claims changed, main reports it.\n"
)
# A bold-label paragraph, as the Adversarial review procedure's At the final commit.
AT_THE_FINAL_COMMIT = ("**At the final commit.** In auto, once the final check has passed at the final commit, each "
                       "Security-critical claim gets one Adversarial review there.\n"
                       "A second line of the same paragraph.")
ADVERSARIAL_TEXT = ("# Adversarial review\n\n"
                    "Opening paragraph that mentions **At the final commit.** only inside a sentence.\n\n"
                    f"{AT_THE_FINAL_COMMIT}\n\n"
                    "1. Identify the claim.\n")
# The two labels resource-risk-runs.md repeats, each under two headings.
RESOURCE_TEXT = (
    "# Resource-risk runs\n\n"
    "## Proposed marks\n\n"
    "- **At the end of the Plan.** The decision lists each dropped proposal.\n\n"
    "## Execution method\n\n"
    "- **Where it is kept.** Main records each approval where an Observed resource risk is kept.\n\n"
    "## Observed resource risk\n\n"
    "- **Where it is kept.** In auto, main keeps it in the Plan's dispatch record.\n"
    "- **At the end of the Plan.** Main lists every Observed resource risk of the Plan.\n"
)
FINAL_CHECK = "- **Final check.** The final check runs the Plan's overall acceptance."
FINAL_CHECK_SCOPE = "- **Final check scope.** The scope is `related` or `full`."


class RuleBlockTests(unittest.TestCase):
    """Acceptance 01.1 and 01.5: the lookup on supplied texts."""

    def block(self, text, label, path=REVIEW_STATE, **options):
        return feather_support.rule_block(path, label, texts={path: text}, **options)

    def test_a_bullet_keeps_its_indented_lines_and_its_continuation(self):
        self.assertEqual(self.block(REVIEW_STATE_TEXT, "Implemented before plan review"), IMPLEMENTED)
        self.assertEqual(self.block(REVIEW_STATE_TEXT, "Claim changes"),
                         "- **Claim changes.** When a REVISE blocker needs claims changed, main reports it.")

    def test_a_label_given_with_its_closing_period_is_the_same_label(self):
        self.assertEqual(self.block(REVIEW_STATE_TEXT, "Implemented before plan review."), IMPLEMENTED)

    def test_a_bold_label_paragraph_is_a_block_up_to_its_blank_line(self):
        self.assertEqual(self.block(ADVERSARIAL_TEXT, "At the final commit", ADVERSARIAL_REVIEW), AT_THE_FINAL_COMMIT)

    def test_a_heading_names_one_of_the_repeated_labels(self):
        for label in ("Where it is kept", "At the end of the Plan"):
            with self.subTest(label=label):
                with self.assertRaises(feather_support.RuleBlockAmbiguous):
                    self.block(RESOURCE_TEXT, label, RESOURCE_RISK_RUNS)
        self.assertEqual(self.block(RESOURCE_TEXT, "Where it is kept", RESOURCE_RISK_RUNS, heading="Execution method"),
                         "- **Where it is kept.** Main records each approval where an Observed resource risk is kept.")
        self.assertEqual(self.block(RESOURCE_TEXT, "Where it is kept", RESOURCE_RISK_RUNS,
                                    heading="Observed resource risk"),
                         "- **Where it is kept.** In auto, main keeps it in the Plan's dispatch record.")
        self.assertEqual(self.block(RESOURCE_TEXT, "At the end of the Plan", RESOURCE_RISK_RUNS,
                                    heading="Proposed marks"),
                         "- **At the end of the Plan.** The decision lists each dropped proposal.")
        self.assertEqual(self.block(RESOURCE_TEXT, "At the end of the Plan", RESOURCE_RISK_RUNS,
                                    heading="## Observed resource risk"),
                         "- **At the end of the Plan.** Main lists every Observed resource risk of the Plan.")
        # A heading that holds no such block is no match.
        with self.assertRaises(feather_support.RuleBlockNotFound):
            self.block(RESOURCE_TEXT, "Where it is kept", RESOURCE_RISK_RUNS, heading="Proposed marks")

    def test_the_shipped_resource_risk_runs_reference_needs_the_heading(self):
        # The working tree's own repeated labels: a label alone is ambiguous there, a heading names one place.
        for label in ("Where it is kept", "At the end of the Plan"):
            with self.subTest(label=label):
                with self.assertRaises(feather_support.RuleBlockAmbiguous):
                    feather_support.rule_block(RESOURCE_RISK_RUNS, label)
                block = feather_support.rule_block(RESOURCE_RISK_RUNS, label, heading="Observed resource risk")
                self.assertTrue(block.startswith(f"- **{label}.**"), block)

    def test_a_label_never_matches_a_longer_label_in_either_order(self):
        for lines in ((FINAL_CHECK, FINAL_CHECK_SCOPE), (FINAL_CHECK_SCOPE, FINAL_CHECK)):
            text = "\n".join(lines) + "\n"
            with self.subTest(first=lines[0][:24]):
                self.assertEqual(self.block(text, "Final check"), FINAL_CHECK)
                self.assertEqual(self.block(text, "Final check."), FINAL_CHECK)
                self.assertEqual(self.block(text, "Final check scope"), FINAL_CHECK_SCOPE)
        # Without the longer label's own bullet there is no Final check scope, and Final check alone is still found.
        self.assertEqual(self.block(FINAL_CHECK + "\n", "Final check"), FINAL_CHECK)
        with self.assertRaises(feather_support.RuleBlockNotFound):
            self.block(FINAL_CHECK + "\n", "Final check scope")

    def test_no_match_is_a_named_error_or_the_allowed_absent_value(self):
        with self.assertRaises(feather_support.RuleBlockNotFound):
            self.block(REVIEW_STATE_TEXT, "Final check")
        absent = self.block(REVIEW_STATE_TEXT, "Final check", allow_absent=True)
        self.assertIsInstance(absent, feather_support.Absent)
        self.assertFalse(absent)
        self.assertEqual((absent.path, absent.label), (REVIEW_STATE, "Final check"))
        self.assertEqual(feather_support.rule_text_or_empty(absent), "")

    def test_several_matches_are_a_named_error_even_when_allowed_absent(self):
        text = REVIEW_STATE_TEXT + "  - **Claim changes.** A nested bullet with the same label.\n"
        for allow_absent in (False, True):
            with self.subTest(allow_absent=allow_absent):
                with self.assertRaises(feather_support.RuleBlockAmbiguous):
                    self.block(text, "Claim changes", allow_absent=allow_absent)

    def test_a_missing_file_is_a_named_error_or_the_allowed_absent_value(self):
        with self.assertRaises(feather_support.RuleFileMissing):
            feather_support.rule_block(TEST_SUITES, "Final check", texts={REVIEW_STATE: REVIEW_STATE_TEXT})
        with self.assertRaises(feather_support.RuleFileMissing):
            feather_support.rule_file(TEST_SUITES, texts={REVIEW_STATE: REVIEW_STATE_TEXT})
        for found in (feather_support.rule_block(TEST_SUITES, "Final check", texts={}, allow_absent=True),
                      feather_support.rule_file(TEST_SUITES, texts={}, allow_absent=True)):
            with self.subTest(found=found):
                self.assertIsInstance(found, feather_support.Absent)
                self.assertEqual(found.path, TEST_SUITES)

    def test_errors_fail_a_test_and_never_skip_it(self):
        for error in (feather_support.RuleBlockNotFound, feather_support.RuleBlockAmbiguous,
                      feather_support.RevisionNotFound, feather_support.RuleFileMissing,
                      feather_support.RuleGitFailed):
            with self.subTest(error=error.__name__):
                self.assertTrue(issubclass(error, feather_support.RuleLookupError))
                self.assertTrue(issubclass(error, AssertionError))
                self.assertFalse(issubclass(error, unittest.SkipTest))

    def test_only_delegation_rule_files_are_looked_up(self):
        for path in ("templates/review-auto.md", "skills/handoff/SKILL.md", "skills/delegation/scripts/runner.py"):
            with self.subTest(path=path):
                with self.assertRaises(ValueError):
                    feather_support.rule_block(path, "Final check", texts={path: FINAL_CHECK})
        for path in ("skills/delegation/SKILL.md", REVIEW_STATE, TEST_SUITES):
            with self.subTest(path=path):
                self.assertTrue(feather_support.is_delegation_rule_file(path))


class RevisionReadTests(unittest.TestCase):
    """Acceptance 01.1, 01.4 and 01.5: reads at a revision, through the hardened read-only Git prefix."""

    V0_36_0 = "v0.36.0"
    V0_51_0 = "v0.51.0"

    def test_a_lookup_at_v0_51_0_finds_final_check_in_review_state(self):
        block = feather_support.tagged_rule_block(self, REVIEW_STATE, "Final check", self.V0_51_0)
        self.assertTrue(block.startswith("- **Final check.** "), block[:60])
        self.assertNotIn("\n- **Final check scope.**", block)
        self.assertEqual(feather_support.rule_block(REVIEW_STATE, "Final check.", revision=self.V0_51_0), block)

    def test_a_file_missing_at_an_old_revision_fails_unless_allowed_absent(self):
        # test-suites.md first shipped after v0.36.0.
        with self.assertRaises(feather_support.RuleFileMissing):
            feather_support.tagged_rule_file(self, TEST_SUITES, self.V0_36_0)
        with self.assertRaises(feather_support.RuleFileMissing):
            feather_support.tagged_rule_block(self, TEST_SUITES, "Final check", self.V0_36_0)
        absent = feather_support.tagged_rule_file(self, TEST_SUITES, self.V0_36_0, allow_absent=True)
        self.assertIsInstance(absent, feather_support.Absent)
        self.assertEqual((absent.path, absent.revision), (TEST_SUITES, self.V0_36_0))
        self.assertIsInstance(feather_support.tagged_rule_block(self, TEST_SUITES, "Final check", self.V0_36_0,
                                                                allow_absent=True), feather_support.Absent)

    def test_a_revision_that_does_not_exist_is_a_named_error_even_when_allowed_absent(self):
        for allow_absent in (False, True):
            with self.subTest(allow_absent=allow_absent):
                with self.assertRaises(feather_support.RevisionNotFound):
                    feather_support.rule_file(REVIEW_STATE, revision=NO_REVISION, allow_absent=allow_absent)
                with self.assertRaises(feather_support.RevisionNotFound):
                    feather_support.rule_block(REVIEW_STATE, "Final check", revision=NO_REVISION,
                                               allow_absent=allow_absent)

    def test_only_a_missing_revision_skips_a_tagged_read(self):
        with self.assertRaises(unittest.SkipTest):
            feather_support.tagged_rule_file(self, REVIEW_STATE, NO_REVISION)
        with self.assertRaises(unittest.SkipTest):
            feather_support.tagged_rule_block(self, REVIEW_STATE, "Final check", NO_REVISION)

    def test_any_other_git_failure_is_a_named_error(self):
        revision = "split-test-guards-git-failure"
        self.addCleanup(lambda: [feather_support.RULE_GIT_READS.pop(key) for key in list(feather_support.RULE_GIT_READS)
                                 if key[0] == revision])
        # Git cannot be run, then Git runs and fails; neither is a skip, and allowing absence changes neither.
        with mock.patch.object(feather_support.subprocess, "run", side_effect=OSError("no git")):
            for allow_absent in (False, True):
                with self.subTest(case="cannot run", allow_absent=allow_absent):
                    with self.assertRaises(feather_support.RuleGitFailed):
                        feather_support.tagged_rule_file(self, REVIEW_STATE, revision, allow_absent=allow_absent)
        with mock.patch.object(feather_support.subprocess, "run", side_effect=subprocess.TimeoutExpired("git", 60)):
            with self.assertRaises(feather_support.RuleGitFailed):
                feather_support.rule_block(REVIEW_STATE, "Final check", revision=revision)
        failed = subprocess.CompletedProcess(["git"], 128, b"", b"fatal: not a git repository")
        with mock.patch.object(feather_support.subprocess, "run", return_value=failed):
            with self.assertRaises(feather_support.RuleGitFailed):
                feather_support.rule_block(REVIEW_STATE, "Final check", revision=revision, allow_absent=True)

    def test_each_revision_is_read_once_per_process_with_the_hardened_prefix(self):
        # The tag under a name no other read uses, so this test's first read is the one that runs Git.
        revision = "refs/tags/" + self.V0_51_0
        calls = []
        real = subprocess.run

        def recording(command, *args, **kwargs):
            calls.append(tuple(command))
            return real(command, *args, **kwargs)

        with mock.patch.object(feather_support.subprocess, "run", side_effect=recording):
            first = feather_support.tagged_rule_file(self, REVIEW_STATE, revision)
            after_first = list(calls)
            block = feather_support.rule_block(REVIEW_STATE, "Final check", revision=revision)
            again = feather_support.rule_file(REVIEW_STATE, revision=revision)
        self.assertEqual(len(after_first), 3)
        self.assertEqual(calls, after_first)
        for command in calls:
            with self.subTest(command=command[len(feather_support.GIT_READ):]):
                self.assertEqual(command[:len(feather_support.GIT_READ)], feather_support.GIT_READ)
        self.assertEqual(again, first)
        self.assertIn(block, first)

    def test_the_working_tree_is_read_without_git(self):
        with mock.patch.object(feather_support.subprocess, "run", side_effect=AssertionError("Git was run")):
            text = feather_support.rule_file(REVIEW_STATE)
            block = feather_support.rule_block(REVIEW_STATE, "Final check")
        self.assertEqual(text, (config.ROOT / REVIEW_STATE).read_text(encoding="utf-8"))
        self.assertIn(block, text)
        with self.assertRaises(feather_support.RuleFileMissing):
            feather_support.rule_file("skills/delegation/references/split-test-guards-missing.md")


class MigratedResolverTests(unittest.TestCase):
    """Acceptance 01.2: the resolvers that took a first match or a label prefix now go through the exact lookup, on
    supplied texts: a longer label written first never answers for a shorter one, and a second block with the label
    fails instead of the first one answering."""

    SCOPE_FIRST = f"{FINAL_CHECK_SCOPE}\n{FINAL_CHECK}\n"
    REPEATED = f"{FINAL_CHECK}\n- **Final check.** A second block with the same label.\n"

    def test_the_final_check_place_text_takes_the_exact_label(self):
        from tests.test_feather_final_check import place_text
        self.assertEqual(place_text(self.SCOPE_FIRST, "review-state.md", "Final check"),
                         "The final check runs the Plan's overall acceptance.")
        self.assertEqual(place_text(self.SCOPE_FIRST, "review-state.md", "Final check."),
                         "The final check runs the Plan's overall acceptance.")
        with self.assertRaises(feather_support.RuleBlockAmbiguous):
            place_text(self.REPEATED, "review-state.md", "Final check")

    def test_the_repo_trust_select_takes_the_exact_label(self):
        from tests.test_feather_repo_trust import select
        self.assertEqual(select("review-state.md#Final check", self.SCOPE_FIRST), FINAL_CHECK)
        with self.assertRaises(feather_support.RuleBlockAmbiguous):
            select("review-state.md#Final check", self.REPEATED)
        with self.assertRaises(feather_support.RuleBlockNotFound):
            select("review-state.md#Final check", FINAL_CHECK_SCOPE)

    def test_the_shared_resolvers_take_the_exact_label(self):
        file = config.ROOT / REVIEW_STATE
        self.assertEqual(feather_support.labelled_line(file, self.SCOPE_FIRST, "Final check"), FINAL_CHECK)
        with self.assertRaises(feather_support.RuleBlockAmbiguous):
            feather_support.labelled_line(file, self.REPEATED, "Final check")
        # A file that is not a delegation rule file keeps its first-match lookup.
        template = config.ROOT / "templates" / "review-auto.md"
        self.assertEqual(feather_support.labelled_line(template, self.REPEATED, "Final check"), FINAL_CHECK)


if __name__ == "__main__":
    unittest.main()
