"""Split-test-guards ticket 02 (docs/specs/split-test-guards.md, Acceptance 02.3 and invariant I3): for one check of each
kind that ticket 02 widened, a forbidden text placed in a file other than review state makes the check fail, while the
scan the check had before the ticket still passes on the same text. Each test edits copies, in memory or in a tempfile
directory, never the working tree."""

from __future__ import annotations

import shutil
import tempfile
import unittest
from pathlib import Path

from tests import feather_support
from tests import test_feather_commands
from tests import test_feather_delegation_dedupe
from tests import test_feather_review_rules
from tests.feather_support import config

REVIEW_STATE = feather_support.REVIEW_STATE
PLAN_REVIEW = "skills/delegation/references/plan-review.md"


class ScopeHelperTests(unittest.TestCase):
    """The scope is every delegation rule file and every entry point, found from the file system."""

    def test_the_scope_is_found_from_the_file_system(self):
        rules = feather_support.delegation_rule_paths()
        entries = feather_support.entry_point_paths()
        self.assertIn("skills/delegation/SKILL.md", rules)
        self.assertIn(REVIEW_STATE, rules)
        self.assertTrue(all(feather_support.is_delegation_rule_file(path) for path in rules))
        self.assertIn("skills/adversarial-review/SKILL.md", entries)
        self.assertIn("templates/roles.json", entries)
        self.assertFalse(any(path.startswith("skills/delegation/") for path in entries))
        self.assertEqual(set(feather_support.rule_scope_texts()), set(rules) | set(entries))

    def test_a_violation_names_the_file_and_the_counts(self):
        texts = {"a.md": "x x", "b.md": "", "c.md": "x"}
        self.assertEqual(feather_support.scope_violations(texts, "x"), [("a.md", 2, 0), ("c.md", 1, 0)])
        self.assertEqual(feather_support.scope_violations(texts, "x", owner="c.md"), [("a.md", 2, 0)])
        excepted = {"a.md": feather_support.ScopeException(2, "test")}
        self.assertEqual(feather_support.scope_violations(texts, "x", owner="c.md", exceptions=excepted), [])
        # An exception keeps its count: a third copy in the excepted file fails.
        self.assertEqual(feather_support.scope_violations({**texts, "a.md": "x x x"}, "x", owner="c.md",
                                                          exceptions=excepted), [("a.md", 3, 2)])
        # An owner missing from the texts is a violation, never a pass on nothing.
        self.assertEqual(feather_support.scope_violations({"b.md": ""}, "x", owner="c.md"), [("c.md", -1, 1)])


class AbsenceCheckNegativeTests(unittest.TestCase):
    """Absence: the adversarial-review command's "not Security-critical" check (test_feather_commands), which before
    the ticket read only review state."""

    PHRASE = "not Security-critical"

    def check(self, texts):
        return feather_support.scope_violations(texts, self.PHRASE,
                                                exceptions=test_feather_commands.CommandScopeTests.NOT_SC_EXCEPTIONS)

    def test_the_check_passes_on_the_working_tree(self):
        self.assertEqual(self.check(feather_support.rule_scope_texts()), [])

    def test_a_forbidden_text_outside_review_state_fails_it(self):
        texts = feather_support.rule_scope_texts()
        texts[PLAN_REVIEW] += "\nA gated claim that is not Security-critical skips the gate.\n"
        # The scan before the ticket: review state alone, which still passes.
        self.assertNotIn(self.PHRASE, texts[REVIEW_STATE])
        self.assertEqual(self.check(texts), [(PLAN_REVIEW, 1, 0)])

    def test_a_further_copy_in_the_excepted_owner_fails_it(self):
        texts = feather_support.rule_scope_texts()
        command = "skills/adversarial-review/SKILL.md"
        texts[command] += "\nA claim that is not Security-critical.\n"
        self.assertEqual(self.check(texts), [(command, 5, 4)])


class OnceAtTheOwnerNegativeTests(unittest.TestCase):
    """Once at the owner, zero elsewhere: delegation dedupe's ONCE rules (test_feather_delegation_dedupe), which before
    the ticket read only the PATHS files. The forbidden copy goes into a new reference file in a tempfile copy of
    skills/ and templates/, so the check must find the file from the file system."""

    RULE = "R16.4 the verifier's note"

    def check(self, texts):
        owner, phrase, count = test_feather_delegation_dedupe.ONCE[self.RULE]
        return feather_support.scope_violations(
            texts, phrase, owner=test_feather_delegation_dedupe.PATHS[owner], owner_count=count,
            exceptions=test_feather_delegation_dedupe.ONCE_SCOPE_EXCEPTIONS.get(self.RULE))

    def test_the_check_passes_on_the_working_tree(self):
        self.assertEqual(self.check(feather_support.rule_scope_texts()), [])

    def test_a_copy_in_a_new_reference_file_fails_it(self):
        _, phrase, _ = test_feather_delegation_dedupe.ONCE[self.RULE]
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for part in ("skills", "templates"):
                shutil.copytree(config.ROOT / part, root / part, ignore=shutil.ignore_patterns("__pycache__"))
            moved = "skills/delegation/references/moved-part.md"
            (root / moved).write_text(f"- **Moved.** A finding the verifier {phrase}.\n", encoding="utf-8")
            texts = feather_support.rule_scope_texts(root)
            # The scan before the ticket: the PATHS files, which still pass.
            old = {name: texts[path] for name, path in test_feather_delegation_dedupe.PATHS.items()}
            self.assertTrue(test_feather_delegation_dedupe.DelegationDedupeContractTests.once_holds(
                old, *test_feather_delegation_dedupe.ONCE[self.RULE]))
            self.assertEqual(self.check(texts), [(moved, 1, 0)])
        self.assertFalse((config.ROOT / moved).exists())


class OnceInTheRuleFilesNegativeTests(unittest.TestCase):
    """Once in the delegation rule files (Acceptance 02.2): Next automatic call's rule (test_feather_review_rules),
    which before the ticket was counted only in review state."""

    RULE = test_feather_review_rules.StopThresholdProceduresTests.NEXT_CALL_RULE

    def check(self, texts):
        return feather_support.once_in_rule_files(self.RULE, REVIEW_STATE, "Next automatic call", texts=texts)

    def test_the_check_passes_on_the_working_tree(self):
        self.assertEqual(self.check(feather_support.delegation_rule_texts()), [])

    def test_a_second_copy_in_another_rule_file_fails_it(self):
        texts = feather_support.delegation_rule_texts()
        texts[PLAN_REVIEW] += "\n" + self.RULE + "\n"
        # The count before the ticket: review state alone, which still passes.
        self.assertEqual(texts[REVIEW_STATE].count(self.RULE), 1)
        self.assertEqual(self.check(texts), [f"{PLAN_REVIEW}: 1"])

    def test_the_rule_outside_its_block_fails_it(self):
        texts = feather_support.delegation_rule_texts()
        block = feather_support.rule_block(REVIEW_STATE, "Next automatic call", texts=texts)
        # The rule leaves its bullet for a paragraph of its own in review state: still once in the file.
        texts[REVIEW_STATE] = texts[REVIEW_STATE].replace(block, block.replace(self.RULE, "")) + "\n\n" + self.RULE + "\n"
        self.assertEqual(texts[REVIEW_STATE].count(self.RULE), 1)
        self.assertEqual(self.check(texts), [f"{REVIEW_STATE}#Next automatic call: 0"])


if __name__ == "__main__":
    unittest.main()
