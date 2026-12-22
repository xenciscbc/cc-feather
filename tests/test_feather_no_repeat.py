"""Kept-results ticket 01 (docs/specs/kept-results.md, Requirement 8 and I1 to I8): the critical clauses of the
No-repeat decision and of the environmental-failure stop, each pinned at its owner as docs/agents/rule-tests.md asks,
with the wrong rule the pin catches. The no-repeat reference owns the decision; the exceptions that point to it are
checked for their pointer here, and their sentences where the sentence was pinned before: the final check's repeat, the
release definition, the file-level reopening, the push after an Upstream merge and the two Adversarial review places."""

from __future__ import annotations

import unittest

from tests import feather_support
from tests.feather_support import config

NO_REPEAT = "skills/delegation/references/no-repeat.md"
REVIEW_STATE = feather_support.REVIEW_STATE
ADVERSARIAL = "skills/delegation/references/adversarial-review.md"
DELEGATION = "skills/delegation/SKILL.md"
MERGE = "skills/merge-upstream/SKILL.md"


def text(path: str) -> str:
    return (config.ROOT / path).read_text(encoding="utf-8")


def flat(value: str) -> str:
    return " ".join(value.split())


class NoRepeatRuleTests(unittest.TestCase):
    # (requirement, block label, pin, the wrong rule the pin catches); the label None is the opening paragraph.
    REFERENCE = (
        ("1.1", None, "The judged commit is the commit the run or call itself judged, never one a decision was made for.",
         "one decision starts from another, so the user never sees the whole range"),
        ("1.1", "Releases", "A release outside the plan, as review state's Final check defines it, keeps its own question "
                            "and gets no No-repeat decision for its final check.",
         "main leaves out the final check of a release outside the plan by a No-repeat decision"),
        ("1.1", "Releases", "A decision made before landing for the commit that lands the plan's work, naming the release "
                            "or tag too, holds for its tag,",
         "a decision made after landing, for another commit or for landing only serves the tag"),
        ("1.2", "What qualifies", "only when every change since the judged commit, or for APPROVED and CONFIRMED every "
                                  "change that reopens them, edits only text in documents or comments that no tool, test "
                                  "or model acts on.",
         "main proposes it after a change to code, or looks only at the last change"),
        ("1.2", "What qualifies", "Text that one of them acts on does not qualify, whatever its file type:",
         "a file type, such as Markdown, qualifies by itself"),
        ("1.2", "What qualifies", "a claim's reading set, project instructions, rule, prompt or skill text the project "
                                  "ships, and text a claim's acceptance or security invariant is about.",
         "text a review or a model reads counts as text nothing acts on"),
        ("1.2", "What qualifies", "Nor does an added, deleted or renamed file or a mode, symlink or submodule change.",
         "a change to what a directory listing or a link finds counts as an edit of text"),
        ("1.3", "Looking for readers", "When main cannot rule out a reader, or knows that the environment the result "
                                       "depended on changed, it repeats the step.",
         "doubt, or a known environment change, is only mentioned in the question"),
        ("1.4", "After an Upstream merge", "The final check always runs again, and APPROVED and CONFIRMED stay only "
                                           "through the Integration report.",
         "a No-repeat decision keeps a final check, APPROVED or CONFIRMED across an Upstream merge"),
        ("1.4", "After an Upstream merge", "for a HELD only when that report has its READY and the user's approval and "
                                           "shows no upstream change or conflict resolution that touches the claim's "
                                           "files, what they depend on, its test targets or a security assumption it "
                                           "shares, none of these unknown; What qualifies then applies to every other "
                                           "change since the judged commit.",
         "a HELD is left out after a merge that touches the claim, on an unreviewed report or on an unknown"),
        ("1.5", "Failures and scope", "Main never proposes it for a step that did not pass, or when the same step failed "
                                      "or returned another verdict at the judged commit or any commit since.",
         "an earlier pass hides a failed or BROKEN commit after it"),
        ("1.5", "Failures and scope", "only when its commit's state is passed and its scope covers what the operation "
                                      "needs, `full` for a release or tag.",
         "a `related` run, or a pass at a failed commit, serves a release"),
        ("1.6", "Steps that need each other", "main never proposes not repeating the final check while a Security-critical "
                                              "claim awaiting landing, other than a fix claim, has no HELD that the same "
                                              "message also proposes not to repeat,",
         "a Security-critical claim that never had a HELD loses its Adversarial review"),
        ("1.6", "Steps that need each other", "when the user has any of those HELDs repeated, the final check runs too.",
         "main attacks a commit at which no final check passed"),
        ("1.6", "Steps that need each other", "In off, main does not propose it for APPROVED or CONFIRMED of a "
                                              "Security-critical claim,",
         "in off a HELD is obtained at a commit the claim's passes did not judge"),
        ("2.1", "The question", "Before main repeats the step, it asks in the conversation, each step of each claim as "
                                "its own item,",
         "main asks after the repeat, or one question covers several steps"),
        ("2.1", "The question", "the judged commit and the commit the decision is for, both by full SHA;",
         "the user cannot tell which range the decision covers"),
        ("2.1", "The question", "every changed path between the two commits, from Git, without rename detection;",
         "main lists only the last change, or the paths it thinks matter"),
        ("2.1", "The question", "what main cannot rule out, always including an environment change and a check that reads "
                                "the commit's identity;",
         "the user decides on main's conclusion without its limits"),
        ("2.2", "The answer", "Only the user's answer, as review state's Final check scope defines it, given after main "
                              "stated the item, that expressly chooses not to repeat that step makes the decision.",
         "a record, a role, a tool result, an earlier permission or main itself makes the decision"),
        ("2.2", "The answer", "\"Land it\", \"tag it\", \"continue\", silence and permission given in advance choose "
                              "nothing.",
         "an instruction to land or a missing answer leaves the step out"),
        ("2.2", "The answer", "A \"yes\" counts only when the message asked nothing else or the answer names the step.",
         "a \"yes\" to another question leaves the step out"),
        ("2.3", "No decision", "Without the decision main repeats the step under every other rule, a stop or an Execution "
                               "restriction included.",
         "main waits, lands or skips without an answer, or repeats a stopped or restricted step"),
        ("3.1", "APPROVED and CONFIRMED", "The named edit does not reopen them,",
         "every edit, not only the named one, leaves them standing"),
        ("3.1", "APPROVED and CONFIRMED", "any other change reopens them as review state's What a pass covers states.",
         "the decision also covers a later change to the claim's files"),
        ("3.1", "APPROVED and CONFIRMED", "The decision at the end of the plan lists each claim it applied to, with the "
                                          "commit judged and the named edit's commit and changed paths.",
         "the user lands without seeing that an edit was not reviewed"),
        ("3.2", "The final check and HELD", "Main does not repeat the step at the named commit, whatever rule would have it "
                                            "do so, unless the user asks for it or for a review that needs it, and the "
                                            "step's state there is not run, never passed.",
         "the step counts as passed at a commit it did not judge, or the user can no longer have it run"),
        ("3.2", "The final check and HELD", "an operation the acceptance gate covers needs accept and land with it.",
         "the No-repeat decision itself satisfies the acceptance gate"),
        ("3.3", "The final check and HELD", "The decision holds only for that commit and the named operation, and a "
                                            "further change ends it.",
         "the decision serves a later commit, or a tag when the user decided on landing"),
        ("3.3", "Proposing it again", "Main may do so only from the original judged commit, with the whole range.",
         "small ranges are decided one after the other, so the user never sees the sum"),
        ("3.4", "What it leaves alone", "It excuses no failure and no finding, whenever observed, and gives no authority "
                                        "to land, push, release or tag.",
         "the decision covers a failure found later, or serves as the instruction to land"),
        ("3.4", "What it leaves alone", "Each Release-required suite keeps its own question;",
         "the decision also leaves out the suites a release needs"),
        ("4", "In auto", "Main writes each item as pending in the plan's dispatch record before asking, and only the "
                         "user's answer replaces that mark,",
         "a resumed session takes an unanswered question for a decision"),
        ("4", "In off", "Main records nothing, and the decision holds in this session until the next context compaction.",
         "in off a record or a compaction summary carries the decision"),
    )

    # The clauses review state itself owns, and its exceptions that no older test pins.
    OWNED = (
        ("4", "Dispatch record", "each item of a No-repeat question, marked pending before main asks it, and the user's "
                                 "answer that replaces that mark,",
         "a resumed session finds no sign that the question was still open"),
        ("5.1", "Final check scope", "Nor does main ask that part where a No-repeat decision for the final check, made "
                                     "for that commit, names the release or tag,",
         "a decision for landing only, or for another commit, leaves out the question at the release"),
        ("5.1", "Final check scope", "states; the suites part is still asked.",
         "the decision also leaves out the question about the Release-required suites"),
        ("5.4", "Commits before the passes", "is in or, in the decision at the end of the plan, accepted by the user as "
                                             "missing at the commit being pushed, unless",
         "main pushes an Upstream merge on a pass it calls accepted itself, or accepted at another commit"),
        ("6.1", "Final check", "In off and in auto, a failing check whose evidence points to the environment rather than "
                               "the code is not fixed: main adds no fix claim and reopens no claim for it,",
         "main sets out to fix a defect that is not there"),
        ("6.1", "Final check", "and what it cannot rule out as a real defect, and waits for the user to choose: run it "
                               "again, handle it as a defect under the rules below, or accept and land naming it.",
         "main itself writes a failure off as environmental, or runs the check again on its own"),
        ("6.1", "Final check", "Main says that a later pass at the same commit still needs accept and land, for the final "
                               "check and for each Adversarial review that needs a passed final check there.",
         "the user chooses another run believing that a pass would clear the failure"),
        ("6.2", "Final check", "This applies to each failing check on its own, so any other failure of the run follows "
                               "the rules below;",
         "an environmental failure delays or hides the handling of a real one"),
        ("6.3", "Final check", "the commit stays failed, and the failure counts toward the stop below.",
         "an environmental failure clears itself or never stops the final check"),
        ("6.3", "Final check", "A run that did not complete and a check whose prerequisites are missing keep their own "
                               "rules.",
         "a run that was stopped or could not start counts as a failure"),
    )

    def assert_clauses(self, path, clauses):
        for requirement, label, pin, wrong in clauses:
            with self.subTest(requirement=requirement, block=label, pin=pin[:60]):
                block = text(path).split("\n## ", 1)[0] if label is None else feather_support.rule_block(path, label)
                self.assertEqual(flat(block).count(pin), 1,
                                 f"{label} no longer states {pin!r}, so a rule could pass in which {wrong}")

    def test_the_reference_states_each_critical_clause(self):
        self.assert_clauses(NO_REPEAT, self.REFERENCE)

    def test_review_state_states_the_clauses_it_owns(self):
        self.assert_clauses(REVIEW_STATE, self.OWNED)

    def test_each_exception_points_to_the_reference(self):
        # Wrong rule: a place that orders the repeat is left without its exception, or states one without the
        # conditions the reference sets.
        pointer = "[no-repeat reference](no-repeat.md)"
        for path, label in ((REVIEW_STATE, "What a pass covers"), (REVIEW_STATE, "Final check"),
                            (REVIEW_STATE, "Final check scope"), (REVIEW_STATE, "User decisions"),
                            (REVIEW_STATE, "Accept and land at the end of the plan"), (REVIEW_STATE, "Dispatch record"),
                            (ADVERSARIAL, "At the final commit")):
            with self.subTest(path=path, label=label):
                self.assertIn(pointer, feather_support.rule_block(path, label))
        self.assertIn("[no-repeat reference](../delegation/references/no-repeat.md)", text(MERGE))
        self.assertTrue((config.ROOT / NO_REPEAT).is_file())

    def test_the_delegation_skill_says_when_main_reads_the_reference(self):
        # Wrong rule: a resumed session acts on a recorded decision without the reference that limits it.
        self.assertIn("Before proposing a No-repeat decision, that a passed step is not repeated only because of a later "
                      "change, or acting on one the dispatch record holds, main reads [the no-repeat "
                      "reference](references/no-repeat.md) and follows it", text(DELEGATION))

    def test_the_rule_stands_once_at_its_owner(self):
        # Wrong rule: a second statement of who decides, or of what qualifies, drifts from the reference.
        for phrase, label in (("expressly chooses not to repeat", "The answer"),
                              ("no tool, test or model acts on", "What qualifies"),
                              ("permission given in advance", "The answer")):
            with self.subTest(phrase=phrase):
                self.assertEqual(feather_support.once_in_rule_files(phrase, NO_REPEAT, label), [])

    def test_the_topic_is_present_for_users(self):
        for path, topic in (("README.md", "- **Not repeating a passed step:**"),
                            ("README.zh-TW.md", "- **不重跑已通過的步驟：**"),
                            ("docs/reference.md", "- **Not repeating a passed step:**"),
                            ("docs/reference.zh-TW.md", "- **不重跑已通過的步驟：**"),
                            ("CONTEXT.md", "**No-repeat decision**:")):
            with self.subTest(path=path):
                self.assertEqual(text(path).count(topic), 1)


if __name__ == "__main__":
    unittest.main()
