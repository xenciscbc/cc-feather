"""Final check reuse and Auto land ticket 03 (docs/specs/final-check-reuse-and-auto-land.md): the configuration tool
saves, renders, shows, keeps and removes the Auto land setting per scope; its authority is written once in its
template; the /cc-feather:auto-land command and its procedure describe it.

Remove-auto-land ticket 01 (docs/specs/remove-auto-land.md, item 01.11) removed Auto land from the rules and the
documents, and with it this module's pins of review state's Auto land bullet and its clauses in other bullets, of
Repository authority, of the delegation and setup skills' pointers, of the setup document, the READMEs, the reference
documents and the glossary: each was moved, adapted, to the module where the rule's other pins are, or deleted because
the text it pinned is gone, whose absence those modules pin. The explicit no-commit or no-push instruction's pins are in
test_feather_review_rules' RemoveAutoLandTests and the status-only push pins in test_feather_final_check's
StatusOnlyCommitTests. What stays here is ticket 02's: the setting, the command, its manifest entry, its procedure and
the template, and OutsideReleaseUserDecisionTests."""

from __future__ import annotations

import contextlib
import io
import json
import os
import re
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from tests import feather_support
from tests.feather_support import config

TEMPLATE = config.ROOT / "templates" / "auto-land.md"
RELATED_TEMPLATE = config.ROOT / "templates" / "related-tests.md"
USER_ON = "Auto land is on."
PROJECT_ON = "Auto land is on in this project; this overrides broader Feather guidance."
PROJECT_OFF = "Auto land is off in this project; this overrides broader Feather guidance."
RELATED_ON = {"user": "Related-test acceptance is on.",
              "project": "Related-test acceptance is on in this project; this overrides broader Feather guidance."}
STOP_LINE = {"user": "The Stop threshold for automatic review is {k}.",
             "project": "The Stop threshold in this project is {k}; this overrides broader Feather guidance."}
# The authority's decision-carrying sentences, written once in the template.
AUTHORITY_SENTENCES = (
    "It is the user's standing authority, given in advance, for main to land a Plan of plan-driven work without asking "
    "when nothing in the decision at the end of the Plan needs accept and land, only by the one fast-forward push to the "
    "remote default branch that cc-feather:delegation's review state describes; anything that needs accept and land "
    "still waits for the user's decision.",
    "It applies in auto only, never covers release, tagging or a merge through a hosting service, and an explicit "
    "instruction not to push holds it.",
)


def whole_sentence(sentence: str) -> str:
    return rf"(?:^|(?<=\s)){re.escape(sentence)}(?=\s|$)"


class AutoLandSettingTests(unittest.TestCase):
    """Items 17-20, 31 and 32: the setting through the tool's command line, its JSON output and the files it writes."""

    def setUp(self):
        # No test here verifies the flush; test_feather_config's REAL_FSYNC tests keep it.
        self.enterContext(mock.patch.object(config.os, "fsync"))
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(os.path.realpath(self.temp.name))
        self.project = self.root / "project"
        self.home = self.root / "claude-home"
        self.project.mkdir()
        self.home.mkdir()

    def call(self, command, scope="project", *extra):
        args = [command, "--project", str(self.project), "--scope", scope, "--claude-home", str(self.home), *extra]
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            code = config.main(args)
        return code, json.loads(output.getvalue())

    def apply(self, command, scope="project", *extra):
        code, preview = self.call(command, scope, *extra)
        self.assertEqual((code, preview["status"]), (0, "preview"), preview)
        code, result = self.call(command, scope, *extra, "--apply", "--expected-plan", preview["plan_id"])
        self.assertEqual((code, result["status"]), (0, "applied"), result)
        return result

    def files(self):
        return {str(path): path.read_bytes() for path in sorted(self.root.rglob("*")) if path.is_file()}

    def guidance(self, scope):
        return self.project / "CLAUDE.md" if scope == "project" else self.home / "CLAUDE.md"

    def state_path(self, scope):
        base = self.project / ".claude" if scope == "project" else self.home
        return base / "cc-feather" / "state.json"

    def record(self, scope):
        return json.loads(self.state_path(scope).read_bytes())["components"]["delegation"]

    def block(self, scope):
        return config._block_parts(self.guidance(scope).read_text(encoding="utf-8"))[1].replace("\r\n", "\n")

    def older_template_warnings(self, scope):
        return [w for w in self.call("check", scope)[1]["warnings"] if "older template" in w]

    @staticmethod
    def authority():
        return TEMPLATE.read_text(encoding="utf-8").replace("\r\n", "\n").strip()

    @staticmethod
    def related_rule():
        return RELATED_TEMPLATE.read_text(encoding="utf-8").replace("\r\n", "\n").strip()

    def on_paragraph(self, scope):
        return (PROJECT_ON if scope == "project" else USER_ON) + " " + self.authority()

    @staticmethod
    def release_0_36_0_block(mode, scope, stop_threshold=None, related=None):
        """The delegation block 0.36.0 renders without a role prefix, rebuilt from the templates."""
        template = (config.ROOT / "templates" / "CLAUDE.md").read_text(encoding="utf-8").replace("\r\n", "\n")
        auto = (config.ROOT / "templates" / "review-auto.md").read_text(encoding="utf-8").replace("\r\n", "\n").strip()
        if mode == "auto":
            middle = auto + "\n\n"
        else:
            middle = ("Automatic plan review is off in this project; this overrides broader Feather guidance.\n\n"
                      if scope == "project" else "")
        if stop_threshold is not None:
            middle += STOP_LINE[scope].format(k=stop_threshold) + "\n\n"
        if related is not None:
            middle += RELATED_ON[scope] + " " + AutoLandSettingTests.related_rule() + "\n\n"
        return template.replace("{{auto_review}}", middle).replace("{{role_names}}", "").rstrip("\n")

    def expected_block(self, mode, scope, paragraph, stop_threshold=None, related=None):
        return self.release_0_36_0_block(mode, scope, stop_threshold, related).replace(
            config.END, paragraph + "\n\n" + config.END)

    def assert_reported(self, scope, value, saved):
        for command in ("show", "check"):
            code, shown = self.call(command, scope)
            self.assertEqual((code, shown["status"]), (0, "ok"), shown)
            self.assertEqual((shown["auto_land"], shown["auto_land_set"]), (value, saved), command)

    # Item 19: the authority's template and its rendering.

    def test_the_template_holds_the_authority_once(self):
        text = self.authority()
        self.assertNotIn("\n\n", text)
        self.assertNotIn("{{", text)
        self.assertNotIn("<!--", text)
        for sentence in AUTHORITY_SENTENCES:
            with self.subTest(sentence=sentence[:50]):
                self.assertRegex(text, whole_sentence(sentence))
                self.assertEqual(text.count(sentence), 1)
        source = (config.ROOT / "scripts" / "feather_config.py").read_text(encoding="utf-8")
        for sentence in AUTHORITY_SENTENCES:
            self.assertNotIn(sentence[:60], source)
        # It states the standing authority and that it applies in auto only.
        self.assertIn("standing authority", text)
        self.assertIn("It applies in auto only", text)

    def test_on_renders_the_authority_last_in_both_modes_and_scopes(self):
        for scope, mode in (("project", "auto"), ("project", "off"), ("user", "auto"), ("user", "off")):
            with self.subTest(scope=scope, mode=mode):
                self.apply("install", scope, "--review-mode", mode)
                self.apply("review", scope, "--auto-land", "on")
                block = self.block(scope)
                self.assertEqual(block, self.expected_block(mode, scope, self.on_paragraph(scope)))
                paragraph = next(p for p in block.split("\n\n") if p.startswith("Auto land"))
                self.assertRegex(paragraph, whole_sentence(PROJECT_ON if scope == "project" else USER_ON))
                for sentence in AUTHORITY_SENTENCES:
                    self.assertRegex(paragraph, whole_sentence(sentence))
                self.assertNotIn(PROJECT_OFF, block)
                self.assertEqual(self.older_template_warnings(scope), [])
                self.apply("remove", scope)

    def test_project_off_renders_one_override_sentence(self):
        self.apply("install", "project", "--review-mode", "auto")
        self.apply("review", "project", "--auto-land", "off")
        self.assertEqual(self.record("project")["auto_land"], "off")
        self.assertEqual(self.block("project"), self.expected_block("auto", "project", PROJECT_OFF))
        self.assertNotIn(AUTHORITY_SENTENCES[0], self.block("project"))
        self.assert_reported("project", "off", True)
        self.assertEqual(self.older_template_warnings("project"), [])

    def test_the_related_test_rule_renders_byte_identically_beside_auto_land(self):
        # Item 32: with both saved, the Related-test acceptance rule is the bytes it is when saved alone.
        for scope in ("project", "user"):
            with self.subTest(scope=scope):
                self.apply("install", scope, "--review-mode", "auto")
                self.apply("review", scope, "--stop-threshold", "4", "--related-tests", "on")
                alone = self.block(scope)
                related = next(p for p in alone.split("\n\n") if p.startswith("Related-test acceptance"))
                self.apply("review", scope, "--auto-land", "on")
                both = self.block(scope)
                self.assertEqual(both, alone.replace(config.END, self.on_paragraph(scope) + "\n\n" + config.END))
                self.assertEqual(both.count(related), 1)
                self.assertEqual(next(p for p in both.split("\n\n") if p.startswith("Related-test acceptance")), related)
                self.assertEqual(both, self.expected_block("auto", scope, self.on_paragraph(scope), 4, "on"))
                self.apply("remove", scope)

    # Items 17, 18 and 20: saving, reporting and removing.

    def test_review_saves_shows_and_removes_the_setting_in_each_scope(self):
        for scope in ("project", "user"):
            with self.subTest(scope=scope):
                self.apply("install", scope, "--review-mode", "auto")
                guidance_before = self.guidance(scope).read_bytes()
                state_before = self.state_path(scope).read_bytes()
                self.assert_reported(scope, "off", False)
                code, preview = self.call("review", scope, "--auto-land", "on")
                self.assertEqual(code, 0, preview)
                self.assertEqual((preview["auto_land"], preview["auto_land_set"]), ("on", True))
                self.assertEqual(self.guidance(scope).read_bytes(), guidance_before)
                self.apply("review", scope, "--auto-land", "on")
                self.assertEqual(self.record(scope)["auto_land"], "on")
                self.assertEqual(self.record(scope)["review_mode"], "auto")
                self.assertEqual(self.block(scope).count(self.on_paragraph(scope)), 1)
                self.assert_reported(scope, "on", True)
                self.apply("review", scope, "--auto-land", "default")
                self.assertNotIn("auto_land", self.record(scope))
                self.assertEqual(self.guidance(scope).read_bytes(), guidance_before)
                self.assertEqual(self.state_path(scope).read_bytes(), state_before)
                self.assert_reported(scope, "off", False)
                code, preview = self.call("review", scope, "--auto-land", "default")
                self.assertEqual((code, preview["changes"]), (0, []), preview)

    def test_user_scope_off_saves_nothing_and_removes_a_saved_on(self):
        self.apply("install", "user", "--review-mode", "auto")
        guidance_before = self.guidance("user").read_bytes()
        state_before = self.state_path("user").read_bytes()
        code, preview = self.call("review", "user", "--auto-land", "off")
        self.assertEqual((code, preview["changes"]), (0, []), preview)
        self.assertEqual((preview["auto_land"], preview["auto_land_set"]), ("off", False))
        self.apply("review", "user", "--auto-land", "on")
        self.apply("review", "user", "--auto-land", "off")
        self.assertNotIn("auto_land", self.record("user"))
        self.assertNotIn("Auto land", self.guidance("user").read_text(encoding="utf-8"))
        self.assertEqual(self.guidance("user").read_bytes(), guidance_before)
        self.assertEqual(self.state_path("user").read_bytes(), state_before)
        self.assert_reported("user", "off", False)

    def test_a_project_off_overrides_a_user_on_in_the_saved_guidance(self):
        # Item 18 and the project override: each scope keeps its own saved value and text.
        self.apply("install", "user", "--review-mode", "auto")
        self.apply("install", "project", "--review-mode", "auto")
        self.apply("review", "user", "--auto-land", "on")
        self.apply("review", "project", "--auto-land", "off")
        self.assert_reported("user", "on", True)
        self.assert_reported("project", "off", True)
        self.assertIn(PROJECT_OFF, self.block("project"))
        self.assertIn(self.on_paragraph("user"), self.block("user"))

    def test_guidance_without_a_saved_setting_is_byte_identical_to_0_36_0(self):
        for scope, mode in (("project", "auto"), ("project", "off"), ("user", "auto"), ("user", "off")):
            with self.subTest(scope=scope, mode=mode):
                self.apply("install", scope, "--review-mode", mode)
                self.assertEqual(self.block(scope), self.release_0_36_0_block(mode, scope))
                before = self.guidance(scope).read_bytes()
                self.assertNotIn("auto_land", self.record(scope))
                self.apply("review", scope, "--auto-land", "on")
                self.apply("review", scope, "--auto-land", "default")
                self.assertEqual(self.guidance(scope).read_bytes(), before)
                self.assertNotIn("auto_land", self.record(scope))
                self.assertEqual(self.older_template_warnings(scope), [])
                self.apply("remove", scope)

    def test_review_combines_all_four_settings_in_one_plan(self):
        self.apply("install", "project", "--review-mode", "off")
        code, error = self.call("review", "project")
        self.assertEqual(code, 2, error)
        self.assertIn("--auto-land", error["error"])
        self.apply("review", "project", "--review-mode", "auto", "--stop-threshold", "5", "--related-tests", "on",
                   "--auto-land", "on")
        record = self.record("project")
        self.assertEqual((record["review_mode"], record["stop_threshold"], record["related_tests"], record["auto_land"]),
                         ("auto", 5, "on", "on"))
        self.assertEqual(self.block("project"),
                         self.expected_block("auto", "project", self.on_paragraph("project"), 5, "on"))
        self.apply("review", "project", "--review-mode", "off", "--related-tests", "default", "--auto-land", "default")
        self.assertEqual(self.block("project"), self.release_0_36_0_block("off", "project", 5))
        self.assertNotIn("auto_land", self.record("project"))

    # Item 17: refusals before anything is written.

    def test_invalid_values_commands_and_scopes_are_refused_before_writing(self):
        self.apply("install", "project", "--review-mode", "auto")
        before = self.files()
        for value in ("", "On", "true", "yes", "1", "auto", " on", "none"):
            with self.subTest(value=value):
                code, error = self.call("review", "project", "--auto-land", value)
                self.assertEqual((code, error["status"]), (2, "error"), error)
                self.assertIn("--auto-land", error["error"])
                self.assertEqual(self.files(), before)
        for command, extra in (("install", ("--component", "handoff")), ("update", ()), ("remove", ()),
                               ("model", ("--set", "scout.model=sonnet")), ("check", ()), ("show", ()),
                               ("session", ())):
            with self.subTest(command=command):
                code, error = self.call(command, "project", *extra, "--auto-land", "on")
                self.assertEqual((code, error["status"]), (2, "error"), error)
                self.assertIn("--auto-land", error["error"])
                self.assertEqual(self.files(), before)
        for value in ("on", "off", "default"):
            code, error = self.call("review", "user", "--auto-land", value)
            self.assertEqual(code, 2, error)
            self.assertIn("user delegation component is not installed", error["error"])
        self.apply("install", "user", "--component", "handoff")
        before = self.files()
        code, error = self.call("review", "user", "--auto-land", "on")
        self.assertEqual(code, 2, error)
        self.assertIn("user delegation component is not installed", error["error"])
        self.assertEqual(self.files(), before)

    # Item 18: malformed saved state.

    def test_a_malformed_saved_setting_is_refused_on_load(self):
        for scope, bads in (("project", (True, False, "yes", "default", None, ["on"])),
                            ("user", ("off", True, "unknown"))):
            self.apply("install", scope, "--review-mode", "auto")
            self.apply("review", scope, "--auto-land", "on")
            path = self.state_path(scope)
            valid = json.loads(path.read_bytes())
            for bad in bads:
                with self.subTest(scope=scope, bad=bad):
                    state = json.loads(json.dumps(valid))
                    state["components"]["delegation"]["auto_land"] = bad
                    path.write_bytes(config.canonical(state) + b"\n")
                    before = self.files()
                    for command, extra in (("check", ()), ("show", ()), ("session", ()),
                                           ("review", ("--auto-land", "on")), ("update", ())):
                        code, error = self.call(command, scope, *extra)
                        self.assertEqual((code, error["status"]), (2, "error"), (command, error))
                        self.assertIn("invalid saved auto land", error["error"])
                    self.assertEqual(self.files(), before)
            path.write_bytes(config.canonical(valid) + b"\n")
            self.assertEqual(self.call("check", scope)[1]["status"], "ok")

    def test_older_template_guidance_is_not_changed_by_the_setting(self):
        legacy = ("<!-- cc-feather:begin -->\n# Feather delegation for Claude Code\n\nOlder rules.\n\n"
                  "Automatic plan review mode: {mode}\n\nOlder triggers.\n\n<!-- cc-feather:end -->")
        with mock.patch.object(config, "_policy", lambda mode, prefix="", *, scope="user": legacy.format(mode=mode)):
            self.apply("install", "project", "--review-mode", "off")
        before = self.files()
        for extra in (("--auto-land", "on"), ("--auto-land", "off"), ("--review-mode", "auto", "--auto-land", "on")):
            with self.subTest(extra=extra):
                code, error = self.call("review", "project", *extra)
                self.assertEqual(code, 2, error)
                self.assertIn("installed guidance is from an older template; run setup update first", error["error"])
                self.assertEqual(self.files(), before)
        code, preview = self.call("review", "project", "--auto-land", "default")
        self.assertEqual((code, preview["changes"]), (0, []), preview)
        self.apply("update")
        self.apply("review", "project", "--auto-land", "on")
        self.assertEqual(self.block("project"), self.expected_block("off", "project", self.on_paragraph("project")))

    # Item 20 and item 31: session export, preservation, removal and rollback.

    def test_session_export_is_unchanged_by_a_saved_setting(self):
        for scope, value in (("project", "on"), ("user", "on")):
            with self.subTest(scope=scope, value=value):
                self.apply("install", scope, "--review-mode", "auto")
                code, exported = self.call("session", scope)
                self.assertEqual(code, 0, exported)
                self.apply("review", scope, "--auto-land", value)
                self.assertEqual(self.call("session", scope), (0, exported))
                self.apply("remove", scope)

    def test_other_changes_keep_the_setting_and_removing_delegation_drops_it(self):
        for scope, value in (("project", "off"), ("user", "on")):
            with self.subTest(scope=scope, value=value):
                paragraph = self.on_paragraph(scope) if value == "on" else PROJECT_OFF
                self.apply("install", scope, "--component", "delegation", "--review-mode", "auto")
                self.apply("review", scope, "--auto-land", value)
                steps = (("update", ("--component", "delegation")),
                         ("model", ("--set", "scout.model=sonnet")),
                         ("review", ("--review-mode", "off")),
                         ("review", ("--stop-threshold", "6")),
                         ("review", ("--related-tests", "on")),
                         ("review", ("--review-mode", "auto")),
                         ("review", ("--related-tests", "default")),
                         ("review", ("--stop-threshold", "default")),
                         ("install", ("--component", "handoff")),
                         ("update", ("--component", "both")),
                         ("remove", ("--component", "handoff")),
                         ("install", ("--component", "leases")),
                         ("remove", ("--component", "leases")))
                for command, extra in steps:
                    self.apply(command, scope, *extra)
                    self.assertEqual(self.record(scope)["auto_land"], value, (command, extra))
                    block = self.block(scope)
                    self.assertEqual(block.count(paragraph), 1, (command, extra))
                    self.assertTrue(block.endswith(paragraph + "\n\n" + config.END), (command, extra))
                    self.assert_reported(scope, value, True)
                    self.assertEqual(self.older_template_warnings(scope), [], (command, extra))
                self.apply("remove", scope, "--component", "delegation")
                self.assertFalse(self.state_path(scope).exists())
                self.assertNotIn("Auto land", self.guidance(scope).read_text(encoding="utf-8")
                                 if self.guidance(scope).exists() else "")
                shown = self.call("show", scope)[1]
                self.assertEqual((shown["auto_land"], shown["auto_land_set"]), ("off", False))
                self.apply("install", scope, "--component", "delegation")
                self.assertNotIn("auto_land", self.record(scope))
                self.apply("remove", scope, "--component", "delegation")

    def test_a_failed_write_rolls_back_state_and_guidance(self):
        self.apply("install", "project", "--review-mode", "auto")
        self.apply("review", "project", "--auto-land", "on")
        guidance, state_path = self.guidance("project"), self.state_path("project")
        for extra in (("--auto-land", "off"), ("--auto-land", "default"),
                      ("--review-mode", "off", "--related-tests", "on", "--auto-land", "off")):
            with self.subTest(extra=extra):
                original = (guidance.read_bytes(), state_path.read_bytes())
                _, preview = self.call("review", "project", *extra)
                real_replace = config._replace

                def fail_state(path, data):
                    if path == state_path:
                        raise OSError("injected state failure")
                    return real_replace(path, data)

                with mock.patch.object(config, "_replace", side_effect=fail_state):
                    code, result = self.call("review", "project", *extra, "--apply", "--expected-plan", preview["plan_id"])
                self.assertEqual(code, 2, result)
                self.assertIn("injected state failure", result["error"])
                self.assertEqual((guidance.read_bytes(), state_path.read_bytes()), original)
                self.assertEqual(self.call("show")[1]["auto_land"], "on")

    def test_a_hand_written_auto_land_sentence_is_not_a_saved_setting(self):
        # S3 and item 31: guidance text the saved state does not back is reported as not set.
        for scope in ("project", "user"):
            with self.subTest(scope=scope):
                self.apply("install", scope, "--review-mode", "auto")
                path = self.guidance(scope)
                path.write_bytes(path.read_bytes() + ("\n" + self.on_paragraph(scope) + "\n").encode("utf-8"))
                self.assert_reported(scope, "off", False)
                self.assertNotIn("auto_land", self.record(scope))


class AutoLandRuleTests(unittest.TestCase):
    """Items 21-30 and 33: the command and its procedure, pinned as whole sentences in the places that state them.
    Remove-auto-land ticket 01 moved or deleted the pins of review state, the glossary, the skills' pointers and the
    documents, as the module's docstring states."""

    COMMAND = config.ROOT / "skills" / "auto-land" / "SKILL.md"
    PROCEDURE = config.ROOT / "skills" / "setup" / "references" / "auto-land.md"
    SECTIONS = {"README.md": "\n### Auto land\n", "README.zh-TW.md": "\n### 自動合併\n",
                "reference.md": "\n### Auto land\n", "reference.zh-TW.md": "\n### 自動合併\n",
                "setup.md": "\n## Auto land\n"}

    @classmethod
    def source(cls, name: str) -> str:
        """'<file>', '<file>#section' for the README, reference and setup sections, 'auto-land.md#<heading>' for a
        '## <heading>' section of the procedure, or a review-state bullet or glossary entry as review_rules_source."""
        path, _, label = name.partition("#")
        files = {
            "auto-land SKILL.md": cls.COMMAND,
            "auto-land.md": cls.PROCEDURE,
            "delegation SKILL.md": config.ROOT / "skills" / "delegation" / "SKILL.md",
            "setup SKILL.md": config.ROOT / "skills" / "setup" / "SKILL.md",
            "setup.md": config.ROOT / "docs" / "setup.md",
        }
        if path in ("review-state.md", "CONTEXT.md") or (path in ("README.md", "README.zh-TW.md", *feather_support.REFERENCE_FILES)
                                                       and label != "section"):
            return feather_support.review_rules_source(name)
        text = (files[path] if path in files else
                {"README.md": config.ROOT / "README.md", "README.zh-TW.md": config.ROOT / "README.zh-TW.md",
                 **feather_support.REFERENCE_FILES}[path]).read_text(encoding="utf-8")
        if not label:
            return text
        if label == "section":
            return text.split(cls.SECTIONS[path], 1)[1].split("\n#", 1)[0]
        return text.split(f"\n## {label}\n", 1)[1].split("\n## ", 1)[0]

    assert_whole_sentence = feather_support.stop_threshold_assert_whole_sentence
    assert_pinned = feather_support.stop_threshold_assert_pinned

    # Item 23 and S3: which text sets the setting and compaction, in the procedure.
    # Remove-auto-land ticket 01 removed review state's Auto land and Dispatch record pins here: the no-push
    # instruction's moved, adapted, to test_feather_review_rules' RemoveAutoLandTests.NO_PUSH; the rest pinned text
    # that is gone. The procedure's pins stay for ticket 02.
    SOURCES = {
        "auto-land.md#Session": (
            # Replaced by the recorded session `off` fix (2026-11-18): only a session `on` or `default` stays in this
            # conversation; a recorded session `off` keeps holding its plan. User's answer for restrictions ticket 01:
            # the user's answer is included in the words that lift it.
            "After applying it, always remind the user in the reply that no configuration file was written: a session "
            "`on` or `default` holds only in this conversation, a conversation continued with resume or continue keeps "
            # Delegation rule conflicts ticket 01 (O1, S2.2): a conversation continued with resume or continue keeps it.
            "it, a new or resumed session uses the saved choice in its place, and a context compaction may drop it, while a session `on` is never recovered from a compaction "
            # Delegation rule conflicts ticket 03 (D3, S4.2): the reminder points to review state's Auto land, which
            # states how a recorded `off` is lifted, in place of Effect in this session, which no longer restates it.
            "summary; a session `off` main recorded keeps holding each plan whose dispatch record keeps it, in a "
            "resumed session and after a context compaction too, until it is lifted as review state's Auto land states, "
            "and main tells the user how to lift it.",
            # Replaced by final-check-scope-fixes ticket 01 (S0, S3.2): the user's answer counts, by a pointer.
            "A session choice comes only from the user's own words in this conversation, the user's answer as [review "
            "state](../../delegation/references/review-state.md)'s Final check scope defines it included, and is not "
            "written into a handoff.",
        ),
    }

    # S3 (user decision 2026-11-18): the recorded hold. A no-push instruction and a session `off` hold the landing, are
    # recorded in each held plan's dispatch record, kept across a resumed session and a compaction for that plan only,
    # lifted only by the user's own words, never recorded or read as a session `on`, and named as the source.
    # Remove-auto-land ticket 01 removed the review-state and Dispatch record pins here: the no-push instruction's
    # recording moved, adapted to item 01.4, to test_feather_review_rules' RemoveAutoLandTests.NO_PUSH; the session
    # `off` pins pinned text that is gone. The procedure's pins stay for ticket 02.
    RECORDED_HOLD = {
        "auto-land.md#Value and scope": (
            "In project or user scope, `default` removes the setting saved in that scope; without a scope or with "
            "`session`, it drops an earlier session choice in this conversation and lifts a session `off` a plan's "
            "dispatch record keeps, so the setting resolves from the saved choices as Effect in this session takes "
            "them.",
        ),
        "auto-land.md#Session": (
            "A session `off` holds the landing of every plan in this conversation, and main records it in the dispatch "
            "record of each plan it holds, as [review state](../../delegation/references/review-state.md)'s Auto land "
            "describes; a session `on` or `default` is recorded there only as words lifting a recorded `off`, never as "
            "a session `on`.",
        ),
        "auto-land.md#Effect in this session": (
            "A choice the user saves in project or user scope in this conversation replaces any earlier session choice "
            "in this conversation, and the setting in effect is resolved again from a recorded hold and the saved "
            "choices in that order, so this session uses what a new session would.",
            # Delegation rule conflicts ticket 03 (D3, S4.1): the procedure no longer restates how a recorded hold is
            # lifted; it points to review state's Auto land, whose sentences were pinned in this module until
            # remove-auto-land ticket 01 removed that bullet, and has main read review state in full before it applies
            # or records a lift.
            "How a recorded session `off` is lifted, which words lift it and which never do, and what main records and "
            "resolves after a lift, are as [review state](../../delegation/references/review-state.md)'s Auto land "
            "states.",
            "Before main applies or records a lift, or tells the user how to lift a recorded session `off`, it reads "
            "[review state](../../delegation/references/review-state.md) in full, as review state's Reading it states.",
            "After applying a choice in any scope, state the setting now in effect and its source (session, a session "
            "`off` a plan's dispatch record keeps, project, user or default), including a user choice the project "
            "overrides, and that it applies in auto only, to plans main lands from then on.",
            "Whenever main states the setting in effect, it names a recorded session `off` as its source, with when it "
            "was recorded and how to lift it.",
        ),
    }
    # Places that describe Auto land, where no text may say a session `off` writes nothing or never crosses into a
    # resumed session.
    # Remove-auto-land ticket 01: the documents, review state and the glossary no longer describe Auto land, so only
    # the command and its procedure remain.
    AUTO_LAND_PLACES = ("auto-land SKILL.md", "auto-land.md")
    SESSION_OFF_CLAIMS = ("writes nothing", "writes no file", "runs no tool", "applies to this session only",
                          "A session choice does not carry into a new or resumed session", "nor is a session `off`",
                          "only in this conversation, a new or resumed session uses the saved choice,",
                          "不寫入任何檔案", "時只用於這個 session", "session 選擇不會帶到新的或恢復的 session")

    def test_only_the_users_words_or_a_saved_value_set_it_and_a_no_push_instruction_holds_it(self):
        self.assert_pinned(self.SOURCES)

    def test_a_session_off_and_a_no_push_instruction_are_recorded_holds(self):
        self.assert_pinned(self.RECORDED_HOLD)

    # Delegation rule conflicts ticket 03 (D3, S4.2): the lift rule the procedure restated, then only in review state's
    # Auto land, which remove-auto-land ticket 01 removed; no sentence of the procedure points to Effect in this session
    # for it.
    LIFT_RESTATED = (
        "A recorded session `off` holds only the plan whose dispatch record keeps it",
        "Saving `off` or `default` does not lift it",
        "Main records the lift in that dispatch record",
        "lift it, as Effect in this session states",
    )

    def test_the_procedure_points_to_review_state_for_the_lift(self):
        procedure = " ".join(self.source("auto-land.md").split())
        for phrase in self.LIFT_RESTATED:
            with self.subTest(phrase=phrase):
                self.assertNotIn(phrase, procedure)
        # Remove-auto-land ticket 01 removed review state's Auto land, the owner these phrases were pinned in.

    def test_no_auto_land_text_says_a_session_off_writes_nothing_or_stays_in_this_session(self):
        for place in self.AUTO_LAND_PLACES:
            text = " ".join(self.source(place).split())
            for claim in self.SESSION_OFF_CLAIMS:
                with self.subTest(place=place, claim=claim):
                    self.assertNotIn(claim, text)

    def test_the_recorded_hold_comes_after_the_session_choice_and_before_the_saved_scopes(self):
        # F5: the order of resolution in the procedure.
        effect = " ".join(self.source("auto-land.md#Effect in this session").split())
        order = [effect.index(part) for part in (
            "the user's session choice in this conversation;",
            "otherwise, for a plan, a session `off` that plan's dispatch record keeps as a hold",
            "otherwise the choice saved in project scope;", "otherwise the choice saved in user scope;",
            "otherwise off.")]
        self.assertEqual(order, sorted(order))
        # Remove-auto-land ticket 01 removed the setup document's description of the order.

    def test_the_users_answer_is_pointed_to_and_only_it_is_excepted_from_tool_results(self):
        # Final-check-scope-fixes ticket 01 (S0, S3.2, S3.3): Auto land and its procedure point to the user's answer as
        # review state's Final check scope defines it, never restate that definition, and every tool result they list
        # among what never turns Auto land on, stands in for the user's choice or lifts a hold excepts only that answer.
        # Delegation rule conflicts ticket 03 (D3): Effect in this session no longer states who lifts a recorded hold, so
        # it no longer names the user's answer; it still restates no definition and lists no other tool result.
        # Remove-auto-land ticket 01 removed review state's Auto land from these places.
        places = ("auto-land.md#Session", "auto-land.md#Effect in this session")
        for place in places:
            text = " ".join(self.source(place).split())
            with self.subTest(place=place):
                if place != "auto-land.md#Effect in this session":
                    self.assertIn("Final check scope defines it included", text)
                for definition in ("AskUserQuestion", "an MCP tool that relays", "quotes or claims to be the user's words"):
                    self.assertNotIn(definition, text)
                self.assertIsNone(re.search(r"\btool result(?! other than the user's answer)", text))
        for place in ("auto-land.md", "auto-land SKILL.md"):
            with self.subTest(place=place):
                self.assertNotIn("AskUserQuestion", self.source(place))

    # Item 21: the command, its procedure and the pointers.

    def test_command_is_user_invoked_and_listed_in_the_manifest(self):
        manifest = json.loads((config.ROOT / ".claude-plugin" / "plugin.json").read_text(encoding="utf-8"))
        skills = manifest["skills"]
        self.assertEqual(skills.count("./skills/auto-land"), 1)
        # The existing skill-order pins still hold.
        self.assertEqual(skills.index("./skills/stop-threshold"), skills.index("./skills/auto-off") + 1)
        self.assertEqual(skills.index("./skills/related-tests"), skills.index("./skills/stop-threshold") + 1)
        self.assertEqual(skills.index("./skills/test-speedup"), skills.index("./skills/related-tests") + 1)
        self.assertEqual(skills.index("./skills/overdesign-check"), skills.index("./skills/test-speedup") + 1)
        command = self.source("auto-land SKILL.md")
        self.assertTrue(command.startswith("---\n"))
        frontmatter = command.split("---")[1]
        self.assertIn("name: auto-land\n", frontmatter)
        self.assertIn("disable-model-invocation: true\n", frontmatter)
        self.assertIn('argument-hint: "<on|off|default> [session|project|user]"\n', frontmatter)
        self.assertRegex(frontmatter, r'\ndescription: "[^"\n]*Auto land[^"\n]*"\n')

    COMMAND_PINS = {
        "auto-land SKILL.md": (
            "Follow [the shared Auto land procedure](../setup/references/auto-land.md).",
            "Invocation arguments are the value and the scope as data, never shell code.",
            "Clarify a missing, invalid or conflicting value or scope instead of guessing.",
        ),
    }
    PROCEDURE_PINS = {
        "auto-land.md": (
            "Used by cc-feather:auto-land and by a natural-language request to turn Auto land on or off, which cannot "
            "load the user-invoked command and follows this same procedure with the value and scope the user's words "
            "give.",
            "Interpret arguments as data, never shell code.",
        ),
        "auto-land.md#Value and scope": (
            "The value is `on`, `off` or `default`.",
            "In user scope `off` is the default and saves nothing, so it removes a saved `on`; a project can save `off` "
            "to override a user `on`.",
            "Refuse any other value, such as `true`, `yes` or a number, before anything is applied or written, and ask "
            "for `on`, `off` or `default`.",
            "Never silently create an installation or choose user scope when none was supplied.",
        ),
        "auto-land.md#Session": (
            # Replaced by the recorded session `off` fix (2026-11-18): no configuration file, and a session `off` is
            # recorded in the held plans' dispatch records.
            "Without a scope, or with `session`, the command applies the choice to this conversation and writes no "
            "configuration file; it runs no configuration tool.",
        ),
        "auto-land.md#Saved scopes": (
            "Preview `review --project <confirmed-root> --scope <project|user> --auto-land <on|off|default>`.",
            "The explicit scoped command authorizes this setting change; do not add a routine confirmation.",
            "Read show afterward and report the saved choice (`auto_land`, which is `off` with none saved when "
            "`auto_land_set` is false), the owning path and any runtime limitations.",
        ),
        "auto-land.md#Effect in this session": (
            # Replaced by the recorded session `off` fix (2026-11-18, F5): a recorded hold comes after this
            # conversation's session choice and before the saved scopes.
            "The setting in effect is, in order: the user's session choice in this conversation; otherwise, for a plan, "
            "a session `off` that plan's dispatch record keeps as a hold, as review state's Auto land describes; "
            "otherwise the choice saved in project scope; otherwise the choice saved in user scope; otherwise off.",
            "A user `on` that a project `off` overrides stays off, and main reports it as overridden by the project.",
        ),
        "auto-land.md#What it authorises": (
            "Whenever the setting in effect is off, main does not land without asking, even where the loaded guidance "
            "carries the text.",
        ),
        "auto-land.md#Meaning": (
            "Main never changes the setting on its own.",
            "Auto land is a model instruction, not a hook-enforced check.",
        ),
    }

    def test_command_procedure_and_pointers(self):
        self.assert_pinned(self.COMMAND_PINS)
        self.assert_pinned(self.PROCEDURE_PINS)
        # Remove-auto-land ticket 01 moved the delegation and setup skills' pointers, adapted to item 01.7, to
        # test_feather_review_rules' RemoveAutoLandTests.
        link = "[the authority's template](../../../templates/auto-land.md)"
        self.assertIn(link, self.source("auto-land.md"))
        self.assertEqual((self.PROCEDURE.parent / "../../../templates/auto-land.md").resolve(), TEMPLATE.resolve())

    def test_the_authority_is_written_once(self):
        # ADR 0017: the command, its procedure and the documents describe the template without restating it.
        for place in ("auto-land SKILL.md", "auto-land.md", "README.md#section", "reference.md#section",
                      "setup.md#section", "delegation SKILL.md", "setup SKILL.md"):
            text = " ".join(self.source(place).split())
            for sentence in AUTHORITY_SENTENCES:
                with self.subTest(place=place, sentence=sentence[:50]):
                    self.assertNotIn(sentence, text)

    def test_no_template_names_the_command_or_its_procedure(self):
        for path in sorted((config.ROOT / "templates").rglob("*.md")):
            with self.subTest(template=path.relative_to(config.ROOT).as_posix()):
                text = path.read_text(encoding="utf-8")
                self.assertNotIn("cc-feather:auto-land", text)
                self.assertNotIn("references/auto-land.md", text)

    # Item 30's skill count, kept for ticket 02, which removes the command. Remove-auto-land ticket 01 removed the
    # setup document's, the READMEs' and the reference documents' Auto land pins, whose text is gone; the migration
    # notes that replace them are pinned in test_feather_review_rules' RemoveAutoLandTests.
    def test_setup_document_describes_the_setting(self):
        self.assertIn("The plugin packages twenty-three skills.", self.source("setup.md"))


class OutsideReleaseUserDecisionTests(unittest.TestCase):
    """Status commits and outside releases ticket 02 (docs/specs/status-commits-and-outside-releases.md, Implementation
    Decisions "User decisions in off." and security invariant S6.3): User decisions' rule that an accept-and-land
    decision an active handoff records still satisfies the gate in a resumed session gains its one exception, the off
    choice to release outside the plan without the final check. This file held no User decisions pin before; the
    ticket's Final check and release question pins are in test_feather_final_check."""

    source = AutoLandRuleTests.source
    assert_whole_sentence = feather_support.stop_threshold_assert_whole_sentence
    assert_pinned = feather_support.stop_threshold_assert_pinned

    PLACE = "review-state.md#User decisions"
    RULE = ("Unlike a pass, it is the user's decision, so one recorded in an active handoff still satisfies the gate in a "
            "resumed session while no relevant change has followed the commit it names.")
    EXCEPTION = ("The exception is the choice in off to accept and land a release outside the plan without its final "
                 "check, as Final check describes: it is valid only in this session and before the next context "
                 "compaction, and an active handoff may note it for the report, but a resumed session and main after a "
                 "context compaction do not take it as the user's answer.")

    def test_the_off_choice_is_the_one_exception_to_the_handoff_rule(self):
        self.assert_pinned({self.PLACE: (self.RULE, self.EXCEPTION)})
        # The exception follows the rule it excepts directly, and the rule itself is unchanged.
        self.assertIn(self.RULE + " " + self.EXCEPTION, self.source(self.PLACE))

    def test_final_check_states_the_same_limit_and_points_to_it(self):
        final_check = self.source("review-state.md#Final check")
        self.assertIn("the answer is valid only in this session and before the next context compaction, and an active "
                      "handoff may note it for the report, but a resumed session and main after a context compaction do "
                      "not take it as the answer, as User decisions states, so main asks again.", final_check)

    def test_no_sentence_lets_a_handoff_carry_the_off_choice(self):
        # S6.3, attacked statically: no shipped sentence lets a handoff, a record or a compaction summary carry the
        # off choice into a resumed session or past a compaction.
        carried = re.compile(r"(?:handoff|record|compaction summary)[^.;]*\b(?:carries|keeps|holds|satisfies)[^.;]*"
                             r"release outside the plan", re.I)
        for place in ("review-state.md", "CONTEXT.md", "reference.md", "README.md"):
            with self.subTest(place=place):
                self.assertIsNone(carried.search(self.source(place)))


if __name__ == "__main__":
    unittest.main()
