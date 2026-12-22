"""Configuration tool tests: scripts/feather_config.py's install, update, removal, review, model and Stop threshold
settings, the state and guidance it writes, and the README rules it shares with the procedures."""

from __future__ import annotations

import contextlib
import errno
import importlib.util
import io
import json
import os
import re
import shutil
import stat
import subprocess
import sys
import tarfile
import tempfile
import types
import unittest
from pathlib import Path
from unittest import mock

from tests import feather_support
from tests.feather_support import SCRIPT, config, make_directory_link, remove_directory_link, remove_link_base

# The tests of _replace itself keep the real fsync; every other test of the apply-heavy classes skips the flush,
# which none of them verifies.
REAL_FSYNC = frozenset({"test_replace_copies_mode_before_publish_and_preserves_original_on_failure",
                        "test_guidance_mode_survives_lifecycle_and_rollback"})


def skip_fsync(test: unittest.TestCase) -> None:
    """Replace os.fsync with a no-op for this test, undone after it, unless the test is one of REAL_FSYNC."""
    if test._testMethodName not in REAL_FSYNC:
        test.enterContext(mock.patch.object(config.os, "fsync"))


class FeatherConfigTests(unittest.TestCase):
    def setUp(self):
        skip_fsync(self)
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        # Setup reports and writes resolved paths, so expected paths start from the canonical temp root
        # even when TEMP itself is reached through a link.
        self.root = Path(os.path.realpath(self.temp.name))
        self.project = self.root / "project"
        self.home = self.root / "claude-home"
        self.project.mkdir()
        self.home.mkdir()

    def call(self, command, scope="project", *extra):
        args = [command, "--project", str(self.project), "--scope", scope,
                "--claude-home", str(self.home), *extra]
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            code = config.main(args)
        return code, json.loads(output.getvalue())

    def apply(self, command, scope="project", *extra):
        code, preview = self.call(command, scope, *extra)
        self.assertEqual(code, 0, preview)
        self.assertEqual(preview["status"], "preview")
        code, result = self.call(command, scope, *extra, "--apply", "--expected-plan", preview["plan_id"])
        self.assertEqual(code, 0, result)
        self.assertEqual(result["status"], "applied")
        return result

    def test_both_update_remove_skip_absent_unowned_handoff(self):
        self.apply("install", "project", "--component", "delegation")
        guidance = self.project / "CLAUDE.md"
        unowned = b"\n<!-- cc-feather:handoff:begin -->\nUser policy\n<!-- cc-feather:handoff:end -->\n"
        guidance.write_bytes(guidance.read_bytes() + unowned)
        self.apply("update", "project", "--component", "both")
        self.assertTrue(guidance.read_bytes().endswith(unowned))
        self.apply("remove", "project", "--component", "both")
        self.assertEqual(guidance.read_bytes(), unowned)

    def test_both_install_preserves_skipped_delegation_drift(self):
        self.apply("install", "project", "--component", "delegation")
        guidance = self.project / "CLAUDE.md"
        changed = guidance.read_bytes().replace(b"# Feather delegation for Claude Code", b"# Feather delegation, edited")
        guidance.write_bytes(changed)
        role = self.project / ".claude" / "agents" / "analyst.md"
        role.write_bytes(role.read_bytes() + b"\nUser changes\n")
        role_before = role.read_bytes()
        state_path = self.project / ".claude" / "cc-feather" / "state.json"
        record = json.loads(state_path.read_bytes())["components"]["delegation"]
        self.apply("install", "project", "--component", "both")
        self.assertTrue(guidance.read_bytes().startswith(changed))
        self.assertEqual(role.read_bytes(), role_before)
        self.assertEqual(json.loads(state_path.read_bytes())["components"]["delegation"], record)
        inspected = self.call("check")[1]
        self.assertEqual(inspected["components"]["handoff"]["status"], "ok")
        self.assertEqual(inspected["components"]["delegation"]["status"], "conflict")

    def test_both_update_does_not_load_absent_delegation_templates(self):
        self.apply("install", "project", "--component", "handoff")
        with mock.patch.object(config, "_render", side_effect=AssertionError("unused role template")), \
             mock.patch.object(config, "_policy", side_effect=AssertionError("unused policy template")):
            self.apply("update", "project", "--component", "both")

    def test_project_install_exact_explore_and_remove_preserves_other_data(self):
        guidance = self.project / "CLAUDE.md"
        guidance.write_text("User guidance without final newline", encoding="utf-8")
        settings = self.project / ".claude" / "settings.json"
        settings.parent.mkdir()
        settings.write_text('{"model":"leave-me"}', encoding="utf-8")
        handoff = self.project / ".feather" / "handoffs" / "keep.md"
        handoff.parent.mkdir(parents=True)
        handoff.write_text("keep", encoding="utf-8")
        preview_code, preview = self.call("install")
        self.assertEqual(preview_code, 0)
        self.assertFalse((self.project / ".claude" / "agents").exists())
        self.assertEqual(self.call("show")[1]["review_mode"], "off")
        self.assertEqual(preview["review_mode"], "off")
        self.apply("install")
        self.assertEqual(self.call("show")[1]["review_mode"], "off")
        self.assertIn("cc-feather:delegation", guidance.read_text(encoding="utf-8"))
        self.assertIn(config.PROJECT_REVIEW_OFF, guidance.read_text(encoding="utf-8"))
        self.assertNotIn("Automatic plan review is on.", guidance.read_text(encoding="utf-8"))
        explore = self.project / ".claude" / "agents" / "Explore.md"
        self.assertIn("name: Explore", explore.read_text(encoding="utf-8"))
        self.assertIn("model: sonnet", explore.read_text(encoding="utf-8"))
        self.assertIn("effort: low", explore.read_text(encoding="utf-8"))
        self.assertNotIn("{{model}}", explore.read_text(encoding="utf-8"))
        self.assertEqual(self.call("check")[1]["status"], "ok")
        self.apply("remove")
        self.assertFalse(explore.exists())
        self.assertEqual(guidance.read_text(encoding="utf-8"), "User guidance without final newline")
        self.assertEqual(settings.read_text(encoding="utf-8"), '{"model":"leave-me"}')
        self.assertEqual(handoff.read_text(encoding="utf-8"), "keep")

    def test_user_scope_model_per_field_and_update_persists(self):
        self.apply("install", "user")
        self.apply("model", "user", "--set", "analyst.model=sonnet", "--set", "Explore.effort=high")
        self.apply("update", "user")
        show_code, show = self.call("show", "user")
        self.assertEqual(show_code, 0)
        self.assertEqual(show["choices"]["analyst"], {"model": "sonnet", "effort": "high"})
        self.assertEqual(show["choices"]["Explore"], {"model": "sonnet", "effort": "high"})
        self.assertTrue((self.home / "agents" / "Explore.md").exists())
        self.assertFalse((self.project / ".claude" / "agents").exists())

    def test_stale_plan_and_user_explore_is_kept(self):
        code, preview = self.call("install")
        self.assertEqual(code, 0)
        (self.project / "CLAUDE.md").write_text("changed", encoding="utf-8")
        code, error = self.call("install", "project", "--apply", "--expected-plan", preview["plan_id"])
        self.assertEqual(code, 2)
        self.assertIn("matching", error["error"])
        explore = self.project / ".claude" / "agents" / "Explore.md"
        explore.parent.mkdir(parents=True)
        for content in ("owned by user", "---\nname: explore-notes\n---\nNotes\n"):
            with self.subTest(content=content):
                # Not an agent named Explore: the built-in stays active, so this only blocks the path.
                explore.write_text(content, encoding="utf-8")
                before = self.files()
                code, error = self.call("install")
                self.assertEqual(code, 2, error)
                self.assertIn("unowned role file already exists", error["error"])
                self.assertEqual(before, self.files())
                self.assertIsNone(self.call("check")[1]["pending_external_roles"])
        explore.write_text("---\nname: Explore\n---\nMine\n", encoding="utf-8")
        self.apply("install")
        self.assertEqual(explore.read_text(encoding="utf-8"), "---\nname: Explore\n---\nMine\n")
        self.assert_external_explore(prefix="")

    def test_drift_and_malformed_markers_block_mutation(self):
        self.apply("install")
        path = self.project / ".claude" / "agents" / "Explore.md"
        path.write_text("changed", encoding="utf-8")
        code, result = self.call("model", "project", "--set", "scout.model=opus")
        self.assertEqual(code, 2)
        self.assertIn("managed role changed", result["error"])
        self.assertEqual(self.call("check")[1]["status"], "conflict")
        path.write_bytes(config._render("Explore", {"model": "haiku", "effort": "low"}))
        guidance = self.project / "CLAUDE.md"
        guidance.write_text(guidance.read_text(encoding="utf-8") + config.BEGIN, encoding="utf-8")
        code, result = self.call("remove")
        self.assertEqual(code, 2)
        self.assertIn("malformed", result["error"])

    def test_backups_and_io_rollback(self):
        original = "Keep this guidance"
        (self.project / "CLAUDE.md").write_text(original, encoding="utf-8")
        code, preview = self.call("install")
        self.assertEqual(code, 0)
        real_replace = config._replace
        count = 0
        def fail_second_role(path, data):
            nonlocal count
            if "agents" in path.parts:
                count += 1
                if count == 2:
                    raise OSError("injected failure")
            return real_replace(path, data)
        with mock.patch.object(config, "_replace", side_effect=fail_second_role):
            code, result = self.call("install", "project", "--apply", "--expected-plan", preview["plan_id"])
        self.assertEqual(code, 2)
        self.assertIn("injected failure", result["error"])
        self.assertIn("recovery backups:", result["error"])
        self.assertEqual((self.project / "CLAUDE.md").read_text(encoding="utf-8"), original)
        self.assertFalse((self.project / ".claude" / "agents" / "scout.md").exists())
        self.assertFalse((self.project / ".claude" / "cc-feather" / "state.json").exists())
        self.assertTrue(list((self.project / ".claude" / "cc-feather" / "backups").glob("*/manifest.json")))
        applied = self.apply("install")
        self.assertTrue(Path(applied["backup_dir"]).joinpath("manifest.json").exists())

    def test_replace_copies_mode_before_publish_and_preserves_original_on_failure(self):
        target = self.project / "CLAUDE.md"
        target.write_bytes(b"original")
        mode = stat.S_IMODE(target.stat().st_mode)
        seen = []

        def check_mode(fd, actual):
            self.assertEqual(target.read_bytes(), b"original")
            self.assertEqual(actual, mode)
            seen.append(fd)

        with mock.patch.object(config.os, "fchmod", side_effect=check_mode, create=True):
            config._replace(target, b"updated")
        self.assertEqual(len(seen), 1)
        self.assertEqual(target.read_bytes(), b"updated")
        with mock.patch.object(config.os, "fchmod", side_effect=OSError("mode denied"), create=True):
            with self.assertRaisesRegex(OSError, "mode denied"):
                config._replace(target, b"must not publish")
        self.assertEqual(target.read_bytes(), b"updated")
        self.assertEqual(list(self.project.glob(".cc-feather-*")), [])
        with mock.patch.object(config.os, "fchmod", create=True) as chmod:
            config._replace(self.project / "new.md", b"new")
            chmod.assert_not_called()

    @unittest.skipUnless(os.name == "posix", "requires POSIX permission bits")
    def test_guidance_mode_survives_lifecycle_and_rollback(self):
        guidance = self.project / "CLAUDE.md"
        guidance.write_bytes(b"Existing guidance")
        guidance.chmod(0o640)
        for command, extra in [("install", ()), ("review", ("--review-mode", "auto")),
                               ("update", ())]:
            self.apply(command, "project", *extra)
            self.assertEqual(stat.S_IMODE(guidance.stat().st_mode), 0o640)
        original = guidance.read_bytes()
        _, preview = self.call("review", "project", "--review-mode", "off")
        real_replace = config._replace
        state_path = self.project / ".claude" / "cc-feather" / "state.json"

        def fail_state(path, data):
            if path == state_path:
                raise OSError("injected state failure")
            return real_replace(path, data)

        with mock.patch.object(config, "_replace", side_effect=fail_state):
            code, result = self.call("review", "project", "--review-mode", "off",
                                     "--apply", "--expected-plan", preview["plan_id"])
        self.assertEqual(code, 2, result)
        self.assertEqual(guidance.read_bytes(), original)
        self.assertEqual(stat.S_IMODE(guidance.stat().st_mode), 0o640)
        self.apply("remove")
        self.assertEqual(guidance.read_bytes(), b"Existing guidance")
        self.assertEqual(stat.S_IMODE(guidance.stat().st_mode), 0o640)
        fresh = self.project / "private.md"
        config._replace(fresh, b"private")
        self.assertEqual(stat.S_IMODE(fresh.stat().st_mode), 0o600)

    def drop_added_roles(self, record):
        for role in config.ADDED_ROLES:
            del record["choices"][role]
            del record["hashes"][role]
            (self.project / ".claude" / "agents" / f"{role}.md").unlink()

    def six_role_install(self, version):
        """Simulate a delegation installation saved before the added roles existed."""
        # Version 2 kept only delegation, without the legacy name flag.
        component = "both" if version == 3 else "delegation"
        self.apply("install", "project", "--component", component, "--review-mode", "auto")
        self.apply("model", "project", "--set", "analyst.model=sonnet")
        state_path = self.project / ".claude" / "cc-feather" / "state.json"
        state = json.loads(state_path.read_bytes())
        delegation = state["components"]["delegation"]
        self.drop_added_roles(delegation)
        if version == 2:
            state = {"version": 2, "scope": "project",
                     **{key: value for key, value in delegation.items() if key not in {"legacy_names", "role_prefix", "external_roles"}}}
        else:
            del delegation["role_prefix"], delegation["external_roles"]
            state = {"version": 3, "scope": "project", "components": state["components"]}
        state_path.write_bytes(config.canonical(state) + b"\n")
        return state_path

    def assert_all_unprefixed_roles(self):
        agents = self.project / ".claude" / "agents"
        self.assertEqual({p.name for p in agents.glob("*.md")}, {f"{role}.md" for role in config.ROLES})

    def test_delegation_policy_scopes_plan_driven_statement_to_auto(self):
        self.apply("install", "project", "--review-mode", "auto")
        guidance = self.project / "CLAUDE.md"
        self.assertIn("Before implementing, state whether the work is plan-driven", guidance.read_text(encoding="utf-8"))
        self.apply("review", "project", "--review-mode", "off")
        policy = guidance.read_text(encoding="utf-8")
        self.assertNotIn("plan-driven", policy)
        self.assertIn("explicitly requested plan review, code review or outcome verification", policy)

    def seven_role_install(self):
        """Simulate a delegation installation saved by 0.8.0, before reviewer existed."""
        self.apply("install", "project", "--review-mode", "auto")
        self.apply("model", "project", "--set", "executor.model=sonnet")
        state_path = self.project / ".claude" / "cc-feather" / "state.json"
        state = json.loads(state_path.read_bytes())
        record = state["components"]["delegation"]
        del record["choices"]["reviewer"], record["hashes"]["reviewer"]
        (self.project / ".claude" / "agents" / "reviewer.md").unlink()
        state_path.write_bytes(config.canonical(state) + b"\n")

    def test_fresh_install_includes_reviewer(self):
        self.apply("install")
        self.assert_all_unprefixed_roles()
        text = (self.project / ".claude" / "agents" / "reviewer.md").read_text(encoding="utf-8")
        self.assertIn("name: reviewer", text)
        self.assertIn("model: opus", text)
        self.assertIn("effort: high", text)
        self.assertIn("tools: Read, Glob, Grep, Bash", text)
        for phrase in ("APPROVED", "CHANGES_REQUESTED", "base revision", "untracked", "Do not run tests"):
            self.assertIn(phrase, text)
        self.assertNotIn("{{", text)
        self.assertEqual(self.call("show")[1]["choices"]["reviewer"], {"model": "opus", "effort": "high"})

    def test_code_review_belongs_to_reviewer_not_analyst(self):
        self.apply("install")
        agents = self.project / ".claude" / "agents"
        analyst = (agents / "analyst.md").read_text(encoding="utf-8")
        # Repo trust split ticket 01 (Acceptance 6): the allowlist paragraph, whose definition of a review assignment named
        # code review, is gone, so nothing in analyst's template mentions code review.
        definition = ("Every assignment that reads a repository for a plan review, code review, outcome verification, "
                      "Adversarial review or security analysis is a review assignment, whatever mode or name your brief "
                      "gives it.")
        self.assertEqual(analyst.count(definition), 0)
        self.assertNotIn("Code review", analyst)
        self.assertNotIn("code review", analyst)
        self.assertIn("code review to reviewer", (agents / "verifier.md").read_text(encoding="utf-8"))
        self.assertIn("each claim can be verified independently", analyst)
        self.assertNotIn("cut too finely", analyst)

    def test_update_adds_reviewer_to_seven_role_state(self):
        self.seven_role_install()
        shown = self.call("show")[1]
        self.assertEqual(shown["status"], "ok", shown)
        self.assertTrue(shown["role_update_required"])
        self.apply("update")
        self.assert_all_unprefixed_roles()
        shown = self.call("show")[1]
        self.assertFalse(shown["role_update_required"])
        self.assertEqual(shown["review_mode"], "auto")
        self.assertEqual(shown["choices"]["executor"], {"model": "sonnet", "effort": "medium"})
        self.assertEqual(shown["choices"]["reviewer"], {"model": "opus", "effort": "high"})

    def test_seven_role_update_with_unowned_reviewer_moves_to_prefix(self):
        self.seven_role_install()
        agents = self.project / ".claude" / "agents"
        conflict = agents / "reviewer.md"
        user_role = "---\nname: reviewer\n---\nExisting user role\n"
        conflict.write_text(user_role, encoding="utf-8")
        self.assertEqual(self.call("show")[1]["pending_role_prefix"], config.ROLE_PREFIX)
        self.apply("update")
        self.assert_prefixed_roles(agents, extra={"reviewer.md"})
        self.assertEqual(conflict.read_text(encoding="utf-8"), user_role)

    BEDROCK_ARN = "arn:aws:bedrock:us-east-2:123456789012:application-inference-profile/abc123def456"

    def test_bedrock_inference_profile_arn_round_trips_as_a_role_model(self):
        arn = self.BEDROCK_ARN
        code, exported = self.call("session", "project", "--set", f"analyst.model={arn}")
        self.assertEqual(code, 0, exported)  # not installed
        self.assertEqual(exported["analyst"]["model"], arn)
        self.apply("install")
        role = self.project / ".claude" / "agents" / "analyst.md"
        self.apply("model", "project", "--set", f"analyst.model={arn}")
        # Written unquoted: the value reads back as the same string.
        self.assertIn(f"\nmodel: {arn}\n", role.read_text(encoding="utf-8"))
        self.assertEqual(self.call("show")[1]["choices"]["analyst"]["model"], arn)
        self.assertEqual(self.call("check")[0], 0)
        code, exported = self.call("session")
        self.assertEqual(code, 0, exported)
        self.assertEqual(exported["analyst"]["model"], arn)
        self.apply("model", "project", "--set", "analyst.model=sonnet")
        self.assertIn("\nmodel: sonnet\n", role.read_text(encoding="utf-8"))
        self.apply("model", "project", "--set", f"analyst.model={arn}")
        self.apply("update")
        self.assertIn(f"\nmodel: {arn}\n", role.read_text(encoding="utf-8"))
        self.assertEqual(self.call("check")[0], 0)
        try:
            import yaml
        except ImportError:
            return
        frontmatter = role.read_text(encoding="utf-8").split("---\n")[1]
        self.assertEqual(yaml.safe_load(frontmatter)["model"], arn)

    def test_bedrock_arn_syntax_is_bounded(self):
        prefix = "arn:aws:bedrock:us-east-1:123456789012:"
        accepted = (prefix + "inference-profile/us.anthropic.claude-v1:0",
                    "arn:aws-us-gov:bedrock:us-gov-west-1:123456789012:inference-profile/us-gov.anthropic.claude-v1",
                    "arn:aws-cn:bedrock:cn-north-1:123456789012:application-inference-profile/abc123")
        for model in accepted:
            with self.subTest(model=model):
                config._validate_choice(model, "high")
        long_id = prefix + "inference-profile/" + "a" * (config.MAX_ARN_LENGTH - len(prefix + "inference-profile/"))
        config._validate_choice(long_id, "high")
        rejected = (long_id + "a",  # over the length limit
                    prefix + "inference-profile/abc[1m]",  # no suffix after an ARN
                    prefix + "inference-profile/abc:",  # a trailing colon is not a plain YAML value
                    prefix + "foundation-model/anthropic.claude-v1",  # not an inference profile
                    "arn:aws:bedrock:us-east-1:12345:inference-profile/abc",  # account is twelve digits
                    prefix + "inference-profile/a b",
                    prefix + "inference-profile/a---b",  # "---" would close Claude Code's frontmatter early
                    "arn:aws:bedrock:us---east:123456789012:inference-profile/x",
                    "arn:aws-iso:bedrock:us-iso-east-1:123456789012:inference-profile/x")  # unlisted partition
        for model in rejected:
            with self.subTest(model=model[:80]), self.assertRaisesRegex(config.ConfigError, "invalid model identifier"):
                config._validate_choice(model, "high")
        # Other identifiers keep their own syntax and 128-character limit.
        config._validate_choice("a" * 128, "high")
        config._validate_choice("a" * 128 + "[1m]", "high")
        with self.assertRaisesRegex(config.ConfigError, "invalid model identifier"):
            config._validate_choice("a" * 129, "high")
        self.apply("install")
        code, error = self.call("model", "project", "--set", f"analyst.model={prefix}inference-profile/abc:")
        self.assertEqual(code, 2)
        self.assertIn("invalid model identifier", error["error"])

    def save_model_choices(self, values):
        """Save model values that an earlier version accepted, in the state and the installed role files alike."""
        state_path = self.project / ".claude" / "cc-feather" / "state.json"
        state = json.loads(state_path.read_bytes())
        record = state["components"]["delegation"]
        for role, model in values.items():
            path = self.project / ".claude" / "agents" / f"{role}.md"
            old = record["choices"][role]["model"]
            path.write_bytes(path.read_bytes().replace(f"\nmodel: {old}\n".encode(), f"\nmodel: {model}\n".encode(), 1))
            record["choices"][role]["model"] = model
            record["hashes"][role] = config.digest(path.read_bytes())
        state_path.write_bytes(config.canonical(state) + b"\n")

    def test_model_identifiers_never_break_role_frontmatter(self):
        # Claude Code ends the frontmatter at any "---", and a trailing colon is not a plain YAML value.
        for model in ("opus---x", "a---b[1m]", "abc:", "abc:[1m]", "---", "a:---"):
            with self.subTest(model=model), self.assertRaisesRegex(config.ConfigError, "invalid model identifier"):
                config._validate_choice(model, "high")
        for model in ("opus", "sonnet", "claude-opus-4-1", "us.anthropic.claude-v1:0", "opus[1m]", "a--b", "a" * 128,
                      "a" * 127 + "1[1m]"):
            with self.subTest(model=model[:40]):
                config._validate_choice(model, "high")
        self.apply("install")
        for model in ("opus---x", "a---b[1m]", "abc:", "abc:[1m]"):
            with self.subTest(command="model", model=model):
                code, error = self.call("model", "project", "--set", f"analyst.model={model}")
                self.assertEqual(code, 2)
                self.assertIn("invalid model identifier", error["error"])

    def test_saved_model_an_earlier_version_accepted_is_reported_and_replaceable(self):
        self.apply("install")
        self.save_model_choices({"analyst": "abc:", "scout": "a---b"})
        code, checked = self.call("check")
        self.assertEqual(code, 2, checked)
        text = json.dumps(checked)
        self.assertIn("saved model for analyst is no longer accepted", text)
        self.assertIn("saved model for scout is no longer accepted", text)
        self.assertEqual(self.call("session")[0], 2)
        code, error = self.call("update")
        self.assertEqual(code, 2)
        self.assertIn("saved model is no longer accepted", error["error"])
        # Replacing only one leaves the other still refused; replacing both repairs the installation.
        code, error = self.call("model", "project", "--set", "analyst.model=sonnet")
        self.assertEqual(code, 2)
        self.assertIn("scout ('a---b')", error["error"])
        # Operations that write no role file still run: the handoff component and the review mode.
        self.apply("install", "project", "--component", "handoff")
        self.apply("review", "project", "--review-mode", "off")
        self.apply("model", "project", "--set", "analyst.model=sonnet", "--set", "scout.model=haiku")
        self.assertEqual(self.call("check")[0], 0)
        self.assertEqual(self.call("show")[1]["choices"]["scout"]["model"], "haiku")

    def test_saved_model_no_version_accepted_is_still_rejected_on_load(self):
        self.apply("install")
        self.save_model_choices({"analyst": "-abc"})
        code, error = self.call("check")
        self.assertEqual(code, 2)
        self.assertIn("invalid model identifier", error["error"])

    def test_saved_unsafe_model_with_outdated_roles_recovers_by_remove_and_reinstall(self):
        # model refuses until the roles are updated, and update refuses the saved value, so remove and reinstall.
        self.six_role_install(3)
        self.save_model_choices({"analyst": "abc:"})
        code, error = self.call("model", "project", "--set", "analyst.model=sonnet")
        self.assertEqual(code, 2)
        self.assertIn("run setup update first", error["error"])
        code, error = self.call("update")
        self.assertEqual(code, 2)
        self.assertIn("saved model is no longer accepted", error["error"])
        self.apply("remove")
        self.apply("install")
        self.assertEqual(self.call("check")[0], 0)

    def test_reviewer_model_and_session_overrides(self):
        self.apply("install")
        self.apply("model", "project", "--set", "reviewer.effort=medium")
        self.assertEqual(self.call("show")[1]["choices"]["reviewer"], {"model": "opus", "effort": "medium"})
        code, exported = self.call("session", "project", "--set", "reviewer.model=sonnet")
        self.assertEqual(code, 0, exported)
        self.assertEqual(exported["reviewer"]["model"], "sonnet")
        self.assertEqual(exported["reviewer"]["effort"], "medium")
        self.assertEqual(exported["reviewer"]["tools"], ["Read", "Glob", "Grep", "Bash"])

    def test_handoff_policy_updates_before_waiting_during_implementation(self):
        self.apply("install", "project", "--component", "handoff")
        policy = (self.project / "CLAUDE.md").read_text(encoding="utf-8")
        self.assertIn("During implementation, before stopping to wait for the user", policy)

    def test_fresh_install_includes_verifier(self):
        self.apply("install")
        self.assert_all_unprefixed_roles()
        text = (self.project / ".claude" / "agents" / "verifier.md").read_text(encoding="utf-8")
        self.assertIn("name: verifier", text)
        self.assertIn("model: opus", text)
        self.assertIn("effort: high", text)
        self.assertIn("tools: Read, Glob, Grep, Bash", text)
        self.assertNotIn("disallowedTools", text)
        self.assertEqual(self.call("show")[1]["choices"]["verifier"], {"model": "opus", "effort": "high"})

    def assert_update_adds_verifier(self, version):
        self.six_role_install(version)
        shown = self.call("show")[1]
        self.assertEqual(shown["status"], "ok", shown)
        self.assertTrue(shown["role_update_required"])
        self.assertEqual(shown["components"]["delegation"]["issues"], [])
        self.apply("update")
        self.assert_all_unprefixed_roles()
        shown = self.call("show")[1]
        self.assertFalse(shown["role_update_required"])
        self.assertEqual(shown["review_mode"], "auto")
        self.assertEqual(shown["choices"]["analyst"], {"model": "sonnet", "effort": "high"})
        self.assertEqual(shown["choices"]["verifier"], {"model": "opus", "effort": "high"})
        self.assertEqual(shown["choices"]["reviewer"], {"model": "opus", "effort": "high"})
        return shown

    def test_update_adds_verifier_to_six_role_v2_state(self):
        self.assert_update_adds_verifier(2)

    def test_update_adds_verifier_to_six_role_v3_state_and_keeps_handoff(self):
        shown = self.assert_update_adds_verifier(3)
        self.assertTrue(shown["components"]["handoff"]["installed"])
        self.assertIn(config.HANDOFF_BEGIN, (self.project / "CLAUDE.md").read_text(encoding="utf-8"))

    def test_six_role_state_blocks_settings_until_update(self):
        self.six_role_install(3)
        before = {p: p.read_bytes() for p in self.project.rglob("*") if p.is_file()}
        for command in (("model", "project", "--set", "analyst.effort=low"),
                        ("review", "project", "--review-mode", "off"),
                        ("session",)):
            with self.subTest(command=command[0]):
                code, result = self.call(*command)
                self.assertEqual(code, 2, result)
                self.assertIn("run setup update first", result["error"])
        self.assertEqual(before, {p: p.read_bytes() for p in self.project.rglob("*") if p.is_file()})

    def assert_prefixed_roles(self, agents, extra=()):
        names = {config._role_name(role, config.ROLE_PREFIX) for role in config.ROLES}
        self.assertEqual({p.name for p in agents.glob("*.md")}, {f"{name}.md" for name in names} | set(extra))
        self.assertEqual(self.saved_state()["components"]["delegation"]["role_prefix"], config.ROLE_PREFIX)
        scout = (agents / "cc-scout.md").read_text(encoding="utf-8")
        self.assertIn("name: cc-scout", scout)
        self.assertIn("belongs to cc-analyst", scout)
        self.assertIn("name: Explore", (agents / "Explore.md").read_text(encoding="utf-8"))
        self.assertIn("scout = cc-scout", (self.project / "CLAUDE.md").read_text(encoding="utf-8"))

    def test_six_role_update_with_unowned_verifier_moves_to_prefix(self):
        for filename in ("verifier.md", "custom.md"):
            with self.subTest(filename=filename):
                self.project = self.root / f"six-{filename}"
                self.project.mkdir()
                self.six_role_install(3)
                agents = self.project / ".claude" / "agents"
                conflict = agents / filename
                conflict.write_text("---\nname: verifier\n---\nExisting user role\n", encoding="utf-8")
                shown = self.call("show")[1]
                self.assertEqual(shown["components"]["delegation"]["status"], "ok", shown)
                self.assertEqual(shown["pending_role_prefix"], config.ROLE_PREFIX)
                self.apply("update")
                self.assert_prefixed_roles(agents, extra={filename})
                self.assertEqual(self.call("show")[1]["choices"]["analyst"], {"model": "sonnet", "effort": "high"})
                self.apply("remove")
                self.assertEqual([p.name for p in agents.glob("*.md")], [filename])
                self.assertEqual(conflict.read_text(encoding="utf-8"), "---\nname: verifier\n---\nExisting user role\n")

    def test_install_with_name_conflict_uses_prefix(self):
        agents = self.project / ".claude" / "agents"
        agents.mkdir(parents=True)
        user_scout = agents / "scout.md"
        user_scout.write_text("---\nname: scout\n---\nMy scout\n", encoding="utf-8")
        self.apply("install")
        self.assert_prefixed_roles(agents, extra={"scout.md"})
        self.assertEqual(user_scout.read_text(encoding="utf-8"), "---\nname: scout\n---\nMy scout\n")
        self.apply("model", "project", "--set", "scout.effort=medium")
        self.assertIn("effort: medium", (agents / "cc-scout.md").read_text(encoding="utf-8"))
        code, exported = self.call("session")
        self.assertEqual(code, 0, exported)
        self.assertEqual(set(exported), {config._role_name(role, config.ROLE_PREFIX) for role in config.ROLES})
        user_scout.unlink()
        self.apply("update")
        self.assertTrue((agents / "cc-scout.md").exists())
        self.assertFalse((agents / "scout.md").exists())
        self.apply("remove")
        self.assertEqual(list(agents.glob("*.md")), [])

    def test_later_conflict_moves_unprefixed_install_to_prefix(self):
        self.apply("install", "project", "--review-mode", "auto")
        self.apply("model", "project", "--set", "executor.model=sonnet")
        agents = self.project / ".claude" / "agents"
        (agents / "team").mkdir()
        (agents / "team" / "qa.md").write_text("---\nname: verifier\n---\nTeam QA\n", encoding="utf-8")
        self.apply("update")
        self.assert_prefixed_roles(agents)
        shown = self.call("show")[1]
        self.assertEqual(shown["choices"]["executor"], {"model": "sonnet", "effort": "medium"})
        self.assertEqual(shown["review_mode"], "auto")
        self.assertEqual(shown["status"], "ok", shown)

    def test_prefixed_name_conflicts_still_block(self):
        agents = self.project / ".claude" / "agents"
        agents.mkdir(parents=True)
        for name in ("scout.md", "cc-scout.md"):
            (agents / name).write_text(f"---\nname: {Path(name).stem}\n---\nMine\n", encoding="utf-8")
        before = self.files()
        code, result = self.call("install")
        self.assertEqual(code, 2, result)
        self.assertIn("cc-scout.md", result["error"])
        self.assertEqual(before, self.files())
        shown = self.call("check")[1]
        self.assertEqual((shown["status"], shown["pending_role_prefix"]), ("conflict", None))

    def assert_external_explore(self, prefix):
        agents = self.project / ".claude" / "agents"
        record = self.saved_state()["components"]["delegation"]
        self.assertEqual((record["external_roles"], record["role_prefix"]), (["Explore"], prefix))
        self.assertNotIn("Explore", record["choices"])
        self.assertNotIn("Explore", record["hashes"])
        for role in config.ROLES:
            if role != "Explore":
                self.assertTrue((agents / f"{config._role_name(role, prefix)}.md").exists(), role)
        shown = self.call("show")[1]
        self.assertEqual((shown["status"], shown["external_roles"], shown["pending_external_roles"]),
                         ("ok", ["Explore"], None), shown)

    def test_user_explore_with_another_conflict_uses_prefix(self):
        agents = self.project / ".claude" / "agents"
        agents.mkdir(parents=True)
        explore = agents / "Explore.md"
        explore.write_bytes(b"---\nname: Explore\nmodel: haiku\n---\nMine\n")
        (agents / "scout.md").write_text("---\nname: scout\n---\nMine\n", encoding="utf-8")
        self.apply("install")
        self.assert_external_explore(prefix=config.ROLE_PREFIX)
        self.assertEqual(explore.read_bytes(), b"---\nname: Explore\nmodel: haiku\n---\nMine\n")
        policy = (self.project / "CLAUDE.md").read_text(encoding="utf-8")
        self.assertIn("scout = cc-scout", policy)
        self.assertNotIn("Explore = ", policy)

    def test_later_user_explore_replaces_owned_explore_and_returns(self):
        for prefixed in (False, True):
            with self.subTest(prefixed=prefixed):
                self.project = self.root / f"explore-{prefixed}"
                self.project.mkdir()
                agents = self.project / ".claude" / "agents"
                agents.mkdir(parents=True)
                if prefixed:
                    (agents / "scout.md").write_text("---\nname: scout\n---\nMine\n", encoding="utf-8")
                self.apply("install", "project", "--review-mode", "auto")
                self.apply("model", "project", "--set", "Explore.model=opus")
                prefix = config.ROLE_PREFIX if prefixed else ""
                owned_explore = agents / "Explore.md"
                self.assertIn("model: opus", owned_explore.read_text(encoding="utf-8"))
                for variant in ("subdirectory", "replaced"):
                    if variant == "subdirectory":
                        user_file = agents / "team" / "explorer.md"
                        user_file.parent.mkdir()
                        user_file.write_text("---\nname: Explore\n---\nTeam explorer\n", encoding="utf-8")
                    else:
                        user_file = owned_explore
                    shown = self.call("check")[1]
                    if variant == "subdirectory":
                        self.assertEqual((shown["status"], shown["pending_external_roles"]), ("ok", ["Explore"]), shown)
                        self.assertFalse([i for i in shown["issues"] if "duplicate native agent name Explore" in i])
                        self.apply("update")
                        self.assertFalse(owned_explore.exists())
                        self.assert_external_explore(prefix=prefix)
                        user_file.unlink()
                        user_file.parent.rmdir()
                        self.assertEqual(self.call("show")[1]["pending_external_roles"], [])
                        self.apply("update")
                        self.assertIn("name: Explore", owned_explore.read_text(encoding="utf-8"))
                        self.assertEqual(self.saved_state()["components"]["delegation"]["external_roles"], [])
                    else:
                        # The user rewrites the owned file as their own Explore: it is released, never deleted.
                        user_file.write_bytes(b"---\nname: Explore\n---\nMine now\n")
                        shown = self.call("check")[1]
                        self.assertEqual((shown["status"], shown["pending_external_roles"]), ("ok", ["Explore"]), shown)
                        self.apply("update")
                        self.assertEqual(user_file.read_bytes(), b"---\nname: Explore\n---\nMine now\n")
                        self.assert_external_explore(prefix=prefix)
                        user_file.unlink()
                        self.apply("update")
                        self.assertIn("name: Explore", owned_explore.read_text(encoding="utf-8"))
                        self.assertEqual(self.saved_state()["components"]["delegation"]["external_roles"], [])
                self.assertEqual(self.saved_state()["components"]["delegation"]["review_mode"], "auto")

    def test_remove_keeps_a_rewritten_explore_without_update(self):
        self.apply("install")
        agents = self.project / ".claude" / "agents"
        explore = agents / "Explore.md"
        explore.write_bytes(b"---\nname: Explore\n---\nMine now\n")
        self.assertEqual(self.call("check")[1]["status"], "ok")
        self.apply("remove")
        self.assertEqual(explore.read_bytes(), b"---\nname: Explore\n---\nMine now\n")
        self.assertEqual([p.name for p in agents.glob("*.md")], ["Explore.md"])
        self.assertFalse((self.project / ".claude" / "cc-feather" / "state.json").exists())

    def test_external_explore_is_not_configured_exported_or_removed(self):
        agents = self.project / ".claude" / "agents"
        agents.mkdir(parents=True)
        explore = agents / "Explore.md"
        explore.write_text("---\nname: Explore\n---\nMine\n", encoding="utf-8")
        self.apply("install", "project", "--component", "both")
        before = self.files()
        for command in (("model", "project", "--set", "Explore.model=opus"),
                        ("session", "project", "--set", "Explore.effort=high")):
            with self.subTest(command=command[0]):
                code, result = self.call(*command)
                self.assertEqual(code, 2, result)
                self.assertIn("provided by another agent", result["error"])
        self.assertEqual(before, self.files())
        self.apply("model", "project", "--set", "scout.effort=medium")
        code, exported = self.call("session")
        self.assertEqual(code, 0, exported)
        self.assertNotIn("Explore", exported)
        self.assertEqual(len(exported), len(config.ROLES) - 1)
        self.apply("remove", "project", "--component", "both")
        self.assertEqual(explore.read_text(encoding="utf-8"), "---\nname: Explore\n---\nMine\n")
        self.assertEqual([p.name for p in agents.glob("*.md")], ["Explore.md"])

    def test_commands_before_update_point_to_update_when_explore_changes(self):
        self.apply("install")
        agents = self.project / ".claude" / "agents"
        explore = agents / "Explore.md"
        user_file = agents / "team" / "explorer.md"
        user_file.parent.mkdir()
        for setup_change in ("subdirectory", "rewritten"):
            with self.subTest(change=setup_change):
                if setup_change == "subdirectory":
                    user_file.write_text("---\nname: Explore\n---\nTeam\n", encoding="utf-8")
                else:
                    user_file.unlink()
                    original = explore.read_bytes()
                    explore.write_bytes(b"---\nname: Explore\n---\nMine\n")
                before = self.files()
                for command in (("model", "project", "--set", "scout.effort=medium"),
                                ("review", "project", "--review-mode", "auto"), ("session",)):
                    code, result = self.call(*command)
                    self.assertEqual(code, 2, result)
                    self.assertIn("run setup update first", result["error"])
                self.assertEqual(before, self.files())
                if setup_change == "rewritten":
                    explore.write_bytes(original)

    def test_session_uses_a_pending_prefix_and_never_a_user_agent_name(self):
        agents = self.project / ".claude" / "agents"
        agents.mkdir(parents=True)
        (agents / "scout.md").write_text("---\nname: scout\n---\nMine\n", encoding="utf-8")
        code, exported = self.call("session")
        self.assertEqual(code, 0, exported)
        self.assertEqual(set(exported), {config._role_name(role, config.ROLE_PREFIX) for role in config.ROLES})
        self.assertIn("cc-analyst", exported["cc-scout"]["description"])
        (agents / "scout.md").unlink()
        self.apply("install")
        (agents / "team").mkdir()
        (agents / "team" / "s.md").write_text("---\nname: scout\n---\nTeam\n", encoding="utf-8")
        code, result = self.call("session")
        self.assertEqual(code, 2, result)
        self.assertIn("run setup update first", result["error"])
        self.apply("update")
        code, exported = self.call("session")
        self.assertEqual(code, 0, exported)
        self.assertIn("cc-scout", exported)

    def test_user_explore_renamed_in_place_points_to_a_user_decision(self):
        agents = self.project / ".claude" / "agents"
        agents.mkdir(parents=True)
        explore = agents / "Explore.md"
        explore.write_text("---\nname: Explore\n---\nMine\n", encoding="utf-8")
        self.apply("install")
        explore.write_text("---\nname: notes\n---\nNow notes\n", encoding="utf-8")
        before = self.files()
        for command in (("model", "project", "--set", "scout.model=haiku"),
                        ("review", "project", "--review-mode", "auto"), ("update",)):
            with self.subTest(command=command[0]):
                code, result = self.call(*command)
                self.assertEqual(code, 2, result)
                self.assertIn("unowned role file already exists", result["error"])
                self.assertIn("user decision required", result["error"])
        self.assertEqual(before, self.files())

    def test_session_without_installation_skips_a_user_explore(self):
        agents = self.project / ".claude" / "agents"
        agents.mkdir(parents=True)
        (agents / "Explore.md").write_text("---\nname: Explore\n---\nMine\n", encoding="utf-8")
        code, exported = self.call("session")
        self.assertEqual(code, 0, exported)
        self.assertNotIn("Explore", exported)
        code, result = self.call("session", "project", "--set", "Explore.model=opus")
        self.assertEqual(code, 2, result)
        self.assertIn("provided by another agent", result["error"])

    def test_old_states_with_a_user_explore_update(self):
        for kind in ("legacy", "six-role"):
            with self.subTest(kind=kind):
                self.project = self.root / f"old-{kind}"
                self.project.mkdir()
                if kind == "legacy":
                    self.legacy_install()
                else:
                    self.six_role_install(3)
                agents = self.project / ".claude" / "agents"
                user_file = agents / "mine" / "explore.md"
                user_file.parent.mkdir()
                user_file.write_text("---\nname: Explore\n---\nMine\n", encoding="utf-8")
                self.apply("update")
                self.assertFalse((agents / "Explore.md").exists())
                self.assert_external_explore(prefix="")
                self.assertEqual(user_file.read_text(encoding="utf-8"), "---\nname: Explore\n---\nMine\n")
                self.assertEqual(self.call("show")[1]["choices"]["analyst"], {"model": "sonnet", "effort": "high"})

    def test_check_reports_a_conflict_the_prefix_resolves_as_pending(self):
        agents = self.project / ".claude" / "agents"
        agents.mkdir(parents=True)
        (agents / "scout.md").write_text("---\nname: scout\n---\nMine\n", encoding="utf-8")
        code, shown = self.call("check")
        self.assertEqual(code, 0, shown)
        self.assertEqual((shown["status"], shown["pending_role_prefix"]), ("ok", config.ROLE_PREFIX))
        (agents / "scout.md").unlink()
        self.apply("install")
        self.assertIsNone(self.call("check")[1]["pending_role_prefix"])
        (agents / "custom.md").write_text("---\nname: analyst\n---\nMine\n", encoding="utf-8")
        code, shown = self.call("check")
        self.assertEqual((code, shown["status"], shown["pending_role_prefix"]), (0, "ok", config.ROLE_PREFIX))
        self.apply("update")
        self.assertIsNone(self.call("check")[1]["pending_role_prefix"])

    def test_created_claude_md_emptied_by_the_user_is_removed(self):
        (self.project / "AGENTS.md").write_text("Team rules\n", encoding="utf-8")
        self.apply("install", "project", "--guidance", "claude")
        claude_md = self.project / "CLAUDE.md"
        claude_md.write_bytes(claude_md.read_bytes().replace(b"@AGENTS.md\n", b"", 1))
        self.apply("remove")
        self.assertFalse(claude_md.exists())

    def test_created_imports_only_with_a_created_claude_md(self):
        (self.project / "AGENTS.md").write_text("Team rules\n", encoding="utf-8")
        self.apply("install", "project", "--guidance", "agents")
        state_path = self.project / ".claude" / "cc-feather" / "state.json"
        state = self.saved_state()
        state["created_imports"] = ["@AGENTS.md"]
        state_path.write_bytes(config.canonical(state) + b"\n")
        before = self.files()
        code, result = self.call("remove")
        self.assertEqual(code, 2, result)
        self.assertIn("invalid instruction file state", result["error"])
        self.assertEqual(before, self.files())

    def test_unprefixed_rendering_matches_templates(self):
        self.apply("install")
        defaults = config._defaults()
        for role in config.ROLES:
            # Keep checkout newlines; rendering preserves the template bytes.
            template = (config.ROOT / "templates" / "agents" / f"{role}.md").read_bytes().decode("utf-8")
            expected = re.sub(r"\{\{name:([A-Za-z-]+)\}\}", r"\1", template)
            expected = expected.replace("{{model}}", defaults[role]["model"]).replace("{{effort}}", defaults[role]["effort"])
            self.assertEqual((self.project / ".claude" / "agents" / f"{role}.md").read_bytes(), expected.encode("utf-8"))
        guidance = (self.project / "CLAUDE.md").read_text(encoding="utf-8")
        self.assertNotIn("Native role names", guidance)
        self.assertNotIn("{{", guidance)
        self.assertEqual(self.saved_state()["components"]["delegation"]["role_prefix"], "")

    def test_verifier_model_and_session_overrides(self):
        self.apply("install")
        self.apply("model", "project", "--set", "verifier.effort=medium")
        self.assertEqual(self.call("show")[1]["choices"]["verifier"], {"model": "opus", "effort": "medium"})
        self.assertIn("effort: medium", (self.project / ".claude" / "agents" / "verifier.md").read_text(encoding="utf-8"))
        code, exported = self.call("session", "project", "--set", "verifier.model=sonnet")
        self.assertEqual(code, 0, exported)
        self.assertEqual(exported["verifier"]["model"], "sonnet")
        self.assertEqual(exported["verifier"]["effort"], "medium")
        self.assertEqual(exported["verifier"]["tools"], ["Read", "Glob", "Grep", "Bash"])

    # 0.18.0 C3 (docs/specs/security-critical-routing.md): adversary is a managed role like the others.
    ADVERSARY_TOOLS = ["Read", "Glob", "Grep", "Bash"]

    def assert_adversary_file(self, path, prefix, model="opus", effort="high"):
        """The installed adversary has exactly name, description, model, effort and the four-tool line.

        The exact key list also rules out every field that could widen what the role can reach or load,
        such as permissionMode, hooks, mcpServers, skills, memory, background, isolation or disallowedTools.
        """
        text = path.read_text(encoding="utf-8")
        self.assertTrue(text.startswith("---\n"), path)
        header = text[4:].split("\n---\n", 1)[0].split("\n")
        keys = [line.split(":", 1)[0] for line in header]
        self.assertEqual(keys, ["name", "description", "model", "effort", "tools"], path)
        self.assertEqual(header[0], f"name: {prefix}adversary")
        self.assertEqual(header[2:], [f"model: {model}", f"effort: {effort}", "tools: Read, Glob, Grep, Bash"])
        self.assertIn(f"Code review belongs to {prefix}reviewer; claim verification to {prefix}verifier.", header[1])
        self.assertNotIn("{{", text)

    def drop_role(self, scope, role):
        """Simulate an installation saved before a role existed, such as a 0.17.0 one without adversary."""
        base = self.project / ".claude" if scope == "project" else self.home
        state_path = base / "cc-feather" / "state.json"
        state = json.loads(state_path.read_bytes())
        record = state["components"]["delegation"]
        del record["choices"][role], record["hashes"][role]
        (base / "agents" / f"{record['role_prefix']}{role}.md").unlink()
        state_path.write_bytes(config.canonical(state) + b"\n")
        return base

    def test_adversary_is_an_added_managed_role_with_opus_high_defaults(self):
        self.assertIn("adversary", config.ROLES)
        self.assertIn("adversary", config.ADDED_ROLES)
        self.assertNotIn("adversary", config.EXTERNAL_ROLES)
        self.assertEqual(config._defaults()["adversary"], {"name": "adversary", "model": "opus", "effort": "high"})

    def test_adversary_installs_with_defaults_in_both_scopes_with_and_without_prefix(self):
        for scope in ("project", "user"):
            for prefixed in (False, True):
                with self.subTest(scope=scope, prefixed=prefixed):
                    self.use_fresh_roots(f"adversary-{scope}-{prefixed}")
                    agents = (self.project / ".claude" if scope == "project" else self.home) / "agents"
                    if prefixed:
                        agents.mkdir(parents=True)
                        (agents / "custom.md").write_text("---\nname: scout\n---\nThe user's own scout\n", encoding="utf-8")
                    self.apply("install", scope)
                    prefix = config.ROLE_PREFIX if prefixed else ""
                    path = agents / f"{prefix}adversary.md"
                    self.assert_adversary_file(path, prefix)
                    code, shown = self.call("show", scope)
                    self.assertEqual(code, 0, shown)
                    self.assertFalse(shown["role_update_required"])
                    self.assertEqual(shown["choices"]["adversary"], {"model": "opus", "effort": "high"})
                    self.assertEqual(shown["paths"]["agents"]["adversary"], str(path))
                    code, exported = self.call("session", scope)
                    self.assertEqual(code, 0, exported)
                    self.assertEqual(exported[f"{prefix}adversary"]["tools"], self.ADVERSARY_TOOLS)
                    self.assertEqual((exported[f"{prefix}adversary"]["model"], exported[f"{prefix}adversary"]["effort"]),
                                     ("opus", "high"))

    def test_installation_without_adversary_reports_it_and_refuses_settings_until_update(self):
        for scope in ("project", "user"):
            with self.subTest(scope=scope):
                self.use_fresh_roots(f"no-adversary-{scope}")
                self.apply("install", scope, "--review-mode", "auto")
                self.apply("model", scope, "--set", "analyst.model=sonnet", "--set", "reviewer.effort=medium")
                base = self.drop_role(scope, "adversary")
                for command in ("check", "show"):
                    code, shown = self.call(command, scope)
                    self.assertEqual(code, 0, shown)
                    self.assertEqual((shown["status"], shown["components"]["delegation"]["status"]), ("ok", "ok"), shown)
                    self.assertEqual(shown["issues"], [])
                    self.assertTrue(shown["role_update_required"])
                    self.assertNotIn("adversary", shown["choices"])
                before = self.files(base)
                for command, extra in (("model", ("--set", "adversary.effort=low")), ("model", ("--set", "scout.effort=medium")),
                                       ("review", ("--review-mode", "off")), ("session", ())):
                    with self.subTest(scope=scope, command=command, extra=extra):
                        code, error = self.call(command, scope, *extra)
                        self.assertEqual(code, 2, error)
                        self.assertIn("run setup update first", error["error"])
                self.assertEqual(before, self.files(base))
                self.apply("update", scope)
                shown = self.call("show", scope)[1]
                self.assertEqual(shown["status"], "ok", shown)
                self.assertFalse(shown["role_update_required"])
                self.assertEqual(shown["review_mode"], "auto")
                self.assertEqual(shown["choices"]["adversary"], {"model": "opus", "effort": "high"})
                self.assertEqual(shown["choices"]["analyst"], {"model": "sonnet", "effort": "high"})
                self.assertEqual(shown["choices"]["reviewer"], {"model": "opus", "effort": "medium"})
                self.assert_adversary_file(base / "agents" / "adversary.md", "")
                self.apply("model", scope, "--set", "adversary.effort=xhigh")
                self.assert_adversary_file(base / "agents" / "adversary.md", "", effort="xhigh")

    def test_adversary_model_and_session_export(self):
        # Without an installation, session exports what install would set up.
        code, exported = self.call("session")
        self.assertEqual(code, 0, exported)
        self.assertEqual(exported["adversary"]["tools"], self.ADVERSARY_TOOLS)
        self.assertEqual((exported["adversary"]["model"], exported["adversary"]["effort"]), ("opus", "high"))
        self.apply("install")
        self.apply("model", "project", "--set", "adversary.effort=xhigh")
        self.assertEqual(self.call("show")[1]["choices"]["adversary"], {"model": "opus", "effort": "xhigh"})
        self.assert_adversary_file(self.project / ".claude" / "agents" / "adversary.md", "", effort="xhigh")
        code, exported = self.call("session", "project", "--set", "adversary.model=sonnet")
        self.assertEqual(code, 0, exported)
        agent = exported["adversary"]
        self.assertEqual(set(agent), {"description", "prompt", "model", "effort", "tools"})
        self.assertEqual((agent["model"], agent["effort"]), ("sonnet", "xhigh"))
        self.assertEqual(agent["tools"], self.ADVERSARY_TOOLS)
        self.assertIn("never fix what you find", agent["prompt"])

    def test_stale_adversary_template_is_reported_until_setup_update(self):
        self.apply("install")
        agents = self.project / ".claude" / "agents"
        fixture = self.root / "package"
        shutil.copytree(config.ROOT / "templates", fixture / "templates")
        template = fixture / "templates" / "agents" / "adversary.md"
        template.write_bytes(template.read_bytes() + b"\nUPGRADED ADVERSARY\n")
        with mock.patch.object(config, "ROOT", fixture):
            code, shown = self.call("check")
            self.assertEqual(code, 0, shown)
            self.assertEqual(shown["components"]["delegation"]["status"], "ok")
            self.assertTrue(shown["role_update_required"])
            self.assertEqual(self.stale_warnings(shown), [self.stale_warning(agents, "", "adversary")])
            for command, extra in (("model", ("--set", "adversary.effort=low")), ("session", ())):
                code, error = self.call(command, "project", *extra)
                self.assertEqual(code, 2, error)
                self.assertIn("run setup update first", error["error"])
            self.apply("update")
            self.assertIn("UPGRADED ADVERSARY", (agents / "adversary.md").read_text(encoding="utf-8"))
            code, shown = self.call("check")
            self.assertEqual(code, 0, shown)
            self.assertFalse(shown["role_update_required"])
            self.assertEqual(self.stale_warnings(shown), [])

    def test_user_agent_named_adversary_makes_install_use_prefix(self):
        user_role = "---\nname: adversary\n---\nMy own adversary\n"
        for filename in ("adversary.md", "team/red.md"):
            with self.subTest(filename=filename):
                self.use_fresh_roots(f"user-adversary-{filename.replace('/', '-')}")
                agents = self.project / ".claude" / "agents"
                path = agents / filename
                path.parent.mkdir(parents=True)
                path.write_text(user_role, encoding="utf-8")
                shown = self.call("check")[1]
                self.assertEqual(shown["pending_role_prefix"], config.ROLE_PREFIX, shown)
                self.apply("install")
                self.assert_prefixed_roles(agents, extra={"adversary.md"} if filename == "adversary.md" else set())
                self.assert_adversary_file(agents / "cc-adversary.md", config.ROLE_PREFIX)
                self.assertIn("adversary = cc-adversary", (self.project / "CLAUDE.md").read_text(encoding="utf-8"))
                self.assertEqual(path.read_text(encoding="utf-8"), user_role)
                code, exported = self.call("session")
                self.assertEqual(code, 0, exported)
                self.assertNotIn("adversary", exported)
                self.assertEqual(exported["cc-adversary"]["tools"], self.ADVERSARY_TOOLS)

    def test_update_without_adversary_and_user_agent_named_adversary_moves_to_prefix(self):
        self.apply("install", "project", "--review-mode", "auto")
        self.apply("model", "project", "--set", "executor.model=sonnet")
        self.drop_role("project", "adversary")
        agents = self.project / ".claude" / "agents"
        conflict = agents / "adversary.md"
        user_role = "---\nname: adversary\n---\nMy own adversary\n"
        conflict.write_text(user_role, encoding="utf-8")
        shown = self.call("show")[1]
        self.assertEqual(shown["components"]["delegation"]["status"], "ok", shown)
        self.assertEqual(shown["pending_role_prefix"], config.ROLE_PREFIX)
        self.assertTrue(shown["role_update_required"])
        self.apply("update")
        self.assert_prefixed_roles(agents, extra={"adversary.md"})
        self.assert_adversary_file(agents / "cc-adversary.md", config.ROLE_PREFIX)
        self.assertEqual(conflict.read_text(encoding="utf-8"), user_role)
        shown = self.call("show")[1]
        self.assertFalse(shown["role_update_required"])
        self.assertEqual(shown["review_mode"], "auto")
        self.assertEqual(shown["choices"]["executor"], {"model": "sonnet", "effort": "medium"})
        self.assertEqual(shown["choices"]["adversary"], {"model": "opus", "effort": "high"})

    def test_update_adds_prefixed_adversary_to_prefixed_installation_without_it(self):
        # 0.19.0 C7 item 2: a 0.17.0 installation whose roles already use the prefix gains cc-adversary.
        for scope in ("project", "user"):
            with self.subTest(scope=scope):
                self.use_fresh_roots(f"prefixed-no-adversary-{scope}")
                agents = (self.project / ".claude" if scope == "project" else self.home) / "agents"
                agents.mkdir(parents=True)
                user_role = "---\nname: scout\n---\nThe user's own scout\n"
                (agents / "custom.md").write_text(user_role, encoding="utf-8")
                self.apply("install", scope, "--review-mode", "auto")
                self.apply("model", scope, "--set", "executor.model=sonnet")
                self.drop_role(scope, "adversary")
                self.assertFalse((agents / "cc-adversary.md").exists())
                code, shown = self.call("check", scope)
                self.assertEqual(code, 0, shown)
                self.assertTrue(shown["role_update_required"])
                self.assertNotIn("adversary", shown["choices"])
                self.apply("update", scope)
                self.assert_adversary_file(agents / "cc-adversary.md", config.ROLE_PREFIX)
                self.assertFalse((agents / "adversary.md").exists())
                self.assertEqual((agents / "custom.md").read_text(encoding="utf-8"), user_role)
                code, shown = self.call("check", scope)
                self.assertEqual(code, 0, shown)
                self.assertEqual(shown["status"], "ok", shown)
                self.assertFalse(shown["role_update_required"])
                self.assertEqual(self.stale_warnings(shown), [])
                self.assertEqual(shown["review_mode"], "auto")
                self.assertEqual(shown["choices"]["executor"], {"model": "sonnet", "effort": "medium"})
                self.assertEqual(shown["choices"]["adversary"], {"model": "opus", "effort": "high"})
                self.assertEqual(shown["paths"]["agents"]["adversary"], str(agents / "cc-adversary.md"))
                code, exported = self.call("session", scope)
                self.assertEqual(code, 0, exported)
                self.assertNotIn("adversary", exported)
                self.assertEqual(exported["cc-adversary"]["tools"], self.ADVERSARY_TOOLS)

    def files(self, root=None):
        root = root or self.root
        return {p: p.read_bytes() for p in root.rglob("*") if p.is_file()}

    def saved_state(self):
        return json.loads((self.project / ".claude" / "cc-feather" / "state.json").read_bytes())

    def assert_choice_required(self, *extra):
        before = self.files()
        code, result = self.call("install", "project", *extra)
        self.assertEqual(code, 2, result)
        self.assertIn("guidance target choice required", result["error"])
        self.assertEqual(before, self.files())

    def test_agents_only_project_requires_a_choice(self):
        (self.project / "AGENTS.md").write_text("Team rules\n", encoding="utf-8")
        self.assert_choice_required()
        self.assert_choice_required("--component", "handoff")
        self.assertTrue(self.call("show")[1]["guidance_choice_required"])

    def test_guidance_claude_creates_importing_claude_md_and_removes_it(self):
        agents_md = self.project / "AGENTS.md"
        agents_md.write_text("Team rules\n", encoding="utf-8")
        self.apply("install", "project", "--component", "both", "--guidance", "claude")
        claude_md = self.project / "CLAUDE.md"
        self.assertTrue(claude_md.read_text(encoding="utf-8").startswith("@AGENTS.md\n\n" + config.HANDOFF_BEGIN))
        self.assertEqual(agents_md.read_text(encoding="utf-8"), "Team rules\n")
        state = self.saved_state()
        self.assertEqual((state["version"], state["guidance"], state["created_imports"]), (4, "CLAUDE.md", ["@AGENTS.md"]))
        self.assertEqual(self.call("update", "project", "--guidance", "claude")[0], 2)
        self.apply("update", "project", "--component", "both")
        self.apply("remove", "project", "--component", "both")
        self.assertFalse(claude_md.exists())
        self.assertEqual(agents_md.read_text(encoding="utf-8"), "Team rules\n")

    def test_created_claude_md_with_user_text_is_kept_on_remove(self):
        (self.project / "AGENTS.md").write_text("Team rules\n", encoding="utf-8")
        self.apply("install", "project", "--guidance", "claude")
        claude_md = self.project / "CLAUDE.md"
        claude_md.write_bytes(claude_md.read_bytes() + b"\nUse pnpm.\n")
        self.apply("remove")
        text = claude_md.read_text(encoding="utf-8")
        self.assertTrue(text.startswith("@AGENTS.md"))
        self.assertIn("Use pnpm.", text)

    def test_guidance_agents_writes_into_agents_md(self):
        agents_md = self.project / "AGENTS.md"
        agents_md.write_text("Team rules\n", encoding="utf-8")
        self.apply("install", "project", "--component", "both", "--guidance", "agents")
        self.assertFalse((self.project / "CLAUDE.md").exists())
        text = agents_md.read_text(encoding="utf-8")
        self.assertTrue(text.startswith("Team rules\n"))
        self.assertIn(config.BEGIN, text)
        self.assertIn(config.HANDOFF_BEGIN, text)
        self.assertEqual(self.saved_state()["guidance"], "AGENTS.md")
        self.assertEqual(self.call("show")[1]["paths"]["guidance"], str(agents_md))
        self.apply("model", "project", "--set", "scout.effort=medium")
        self.apply("remove", "project", "--component", "both")
        self.assertEqual(agents_md.read_text(encoding="utf-8"), "Team rules\n")

    def test_dot_claude_agents_md_and_both_agents_files(self):
        nested = self.project / ".claude" / "AGENTS.md"
        nested.parent.mkdir()
        nested.write_text("Nested rules\n", encoding="utf-8")
        self.assert_choice_required()
        self.apply("install", "project", "--guidance", "agents")
        self.assertIn(config.BEGIN, nested.read_text(encoding="utf-8"))
        self.assertEqual(self.saved_state()["guidance"], ".claude/AGENTS.md")
        self.apply("remove")
        self.assertEqual(nested.read_text(encoding="utf-8"), "Nested rules\n")
        (self.project / "AGENTS.md").write_text("Team rules\n", encoding="utf-8")
        self.apply("install", "project", "--guidance", "claude")
        self.assertEqual(self.saved_state()["created_imports"], ["@AGENTS.md", "@.claude/AGENTS.md"])
        self.assertTrue((self.project / "CLAUDE.md").read_text(encoding="utf-8").startswith("@AGENTS.md\n@.claude/AGENTS.md\n\n"))

    def test_ancestor_agents_md_needs_an_importing_claude_md(self):
        (self.root / "AGENTS.md").write_text("Monorepo rules\n", encoding="utf-8")
        self.assert_choice_required()
        code, result = self.call("install", "project", "--guidance", "agents")
        self.assertEqual(code, 2, result)
        self.assertIn("only ancestor AGENTS.md", result["error"])
        self.apply("install", "project", "--guidance", "claude")
        self.assertEqual(self.saved_state()["created_imports"], ["@../AGENTS.md"])

    def test_guidance_choice_offers_agents_only_with_a_project_agents_file(self):
        (self.root / "AGENTS.md").write_text("Monorepo rules\n", encoding="utf-8")
        for own, offered in ((False, False), (True, True)):
            with self.subTest(own=own):
                if own:
                    (self.project / "AGENTS.md").write_text("Team rules\n", encoding="utf-8")
                before = self.files()
                code, result = self.call("install")
                self.assertEqual(code, 2, result)
                self.assertIn("guidance target choice required", result["error"])
                self.assertIn("--guidance claude", result["error"])
                self.assertEqual("--guidance agents" in result["error"], offered, result["error"])
                self.assertEqual(before, self.files())

    def test_user_instruction_file_in_an_ancestor_does_not_count(self):
        fake_home = self.root / "home"
        self.project = fake_home / "proj"
        self.project.mkdir(parents=True)
        user_file = fake_home / ".claude" / "CLAUDE.md"
        user_file.parent.mkdir()
        user_file.write_text("Personal rules\n", encoding="utf-8")
        (self.project / "AGENTS.md").write_text("Team rules\n", encoding="utf-8")
        for claude_home in (self.home, fake_home / ".claude"):
            with self.subTest(claude_home=claude_home), mock.patch("pathlib.Path.home", return_value=fake_home):
                self.home = claude_home
                self.assert_choice_required()
        with mock.patch("pathlib.Path.home", return_value=fake_home):
            self.apply("install", "project", "--guidance", "agents")
            warnings = self.call("show")[1]["warnings"]
        self.assertFalse([w for w in warnings if "skips AGENTS.md" in w], warnings)
        self.assertEqual(user_file.read_text(encoding="utf-8"), "Personal rules\n")

    def test_existing_claude_files_take_precedence_over_agents_md(self):
        (self.project / "AGENTS.md").write_text("Team rules\n", encoding="utf-8")
        dot_claude = self.project / ".claude" / "CLAUDE.md"
        dot_claude.parent.mkdir()
        dot_claude.write_text("Project rules\n", encoding="utf-8")
        self.apply("install")
        self.assertIn(config.BEGIN, dot_claude.read_text(encoding="utf-8"))
        self.assertFalse((self.project / "CLAUDE.md").exists())
        self.apply("remove")
        dot_claude.unlink()
        for counting in (self.project / "CLAUDE.local.md", self.root / "CLAUDE.md"):
            with self.subTest(counting=counting.name):
                counting.write_text("Local rules\n", encoding="utf-8")
                self.apply("install")
                text = (self.project / "CLAUDE.md").read_text(encoding="utf-8")
                self.assertTrue(text.startswith(config.BEGIN))
                self.assertEqual(self.saved_state()["created_imports"], [])
                self.apply("remove")
                self.assertFalse((self.project / "CLAUDE.md").exists())
                counting.unlink()

    def test_v3_state_migrates_to_recorded_claude_md(self):
        self.apply("install", "project", "--component", "both")
        state_path = self.project / ".claude" / "cc-feather" / "state.json"
        state = self.saved_state()
        components = {**state["components"], "delegation": {key: value for key, value in state["components"]["delegation"].items() if key not in {"role_prefix", "external_roles"}}}
        v3 = {"version": 3, "scope": "project", "components": components}
        state_path.write_bytes(config.canonical(v3) + b"\n")
        guidance = (self.project / "CLAUDE.md").read_bytes()
        (self.project / "AGENTS.md").write_text("Team rules\n", encoding="utf-8")
        shown = self.call("show")[1]
        self.assertEqual(shown["status"], "ok", shown)
        self.assertFalse(shown["guidance_choice_required"])
        self.apply("update", "project", "--component", "both")
        self.assertEqual((self.project / "CLAUDE.md").read_bytes(), guidance)
        state = self.saved_state()
        self.assertEqual((state["version"], state["guidance"], state["created_imports"]), (4, "CLAUDE.md", []))

    def test_agents_md_guidance_warnings(self):
        (self.project / "AGENTS.md").write_text("Team rules\n", encoding="utf-8")
        self.apply("install", "project", "--guidance", "agents")
        self.assertEqual(self.call("show")[1]["warnings"], [])
        (self.home / "settings.json").write_text(json.dumps({"pluginConfigs": {"agents-md@builtin": {
            "options": {"instructionFiles": "claude-md"}}}}), encoding="utf-8")
        self.assertTrue([w for w in self.call("show")[1]["warnings"] if "set to claude-md" in w])
        (self.home / "settings.json").unlink()
        (self.project / "CLAUDE.local.md").write_text("Local rules\n", encoding="utf-8")
        self.assertTrue([w for w in self.call("show")[1]["warnings"] if "skips AGENTS.md" in w])

    def test_user_scope_and_guidance_misuse(self):
        (self.project / "AGENTS.md").write_text("Team rules\n", encoding="utf-8")
        self.apply("install", "user")
        self.assertIn(config.BEGIN, (self.home / "CLAUDE.md").read_text(encoding="utf-8"))
        self.assertFalse((self.project / "CLAUDE.md").exists())
        self.assertEqual(self.call("update", "user", "--guidance", "claude")[0], 2)
        (self.project / "AGENTS.md").unlink()
        for command in (("install", "project", "--guidance", "claude"), ("check", "project", "--guidance", "agents")):
            with self.subTest(command=command[0]):
                code, result = self.call(*command)
                self.assertEqual(code, 2, result)

    def legacy_install(self):
        self.apply("install", "project", "--review-mode", "auto")
        self.apply("model", "project", "--set", "analyst.model=sonnet")
        state_path = self.project / ".claude" / "cc-feather" / "state.json"
        state = json.loads(state_path.read_bytes())
        state = {"version": 1, "scope": "project", **{
            key: value for key, value in state["components"]["delegation"].items()
            if key not in {"legacy_names", "role_prefix", "external_roles"}
        }}
        guidance = self.project / "CLAUDE.md"
        body = guidance.read_text(encoding="utf-8")
        reminder = ("\n\n## Handoff and setup lifecycle\n\n"
                    "When asked to save, list, read or resume handoff work, use the available "
                    "cc-feather:handoff skill and preserve its records/history rules. "
                    "Maintain an already active handoff at useful milestones.\n")
        body = body.replace(config.END, reminder + config.END)
        guidance.write_bytes(body.encode("utf-8"))
        state["block_hash"] = config.digest(config._block_parts(body)[1].encode("utf-8"))
        # Legacy installations predate the added roles.
        self.drop_added_roles(state)
        for role in state["choices"]:
            if role == "Explore":
                continue
            path = self.project / ".claude" / "agents" / f"{role}.md"
            data = path.read_bytes().replace(f"name: {role}".encode(), f"name: feather-{role}".encode())
            old = path.with_name(f"feather-{role}.md")
            path.rename(old)
            old.write_bytes(data)
            state["hashes"][role] = config.digest(data)
        state_path.write_bytes(config.canonical(state) + b"\n")

    def test_legacy_update_migrates_names_preserves_choices_and_removes_owned_files(self):
        self.legacy_install()
        code, shown = self.call("show")
        self.assertEqual(code, 0, shown)
        self.assertTrue(shown["migration_required"])
        self.assertEqual(self.call("session")[0], 2)
        self.assertEqual(self.call("review", "project", "--review-mode", "off")[0], 2)
        self.apply("update")
        _, shown = self.call("show")
        self.assertFalse(shown["migration_required"])
        self.assertEqual(shown["review_mode"], "auto")
        self.assertEqual(shown["choices"]["analyst"], {"model": "sonnet", "effort": "high"})
        self.assertEqual(shown["choices"]["verifier"], {"model": "opus", "effort": "high"})
        agents = self.project / ".claude" / "agents"
        self.assert_all_unprefixed_roles()
        self.assertEqual(set(self.call("session")[1]), set(config.ROLES))
        self.apply("remove")
        self.assertEqual(list(agents.glob("*.md")), [])

    def test_legacy_migration_drift_leaves_files_untouched(self):
        self.legacy_install()
        agents = self.project / ".claude" / "agents"
        old = agents / "feather-analyst.md"
        old.write_bytes(old.read_bytes() + b"User customization\n")
        before = self.files()
        self.assertEqual(self.call("update")[0], 2)
        self.assertEqual(before, self.files())

    def test_legacy_migration_with_name_conflict_moves_to_prefix(self):
        for filename in ("analyst.md", "custom.md"):
            with self.subTest(filename=filename):
                self.project = self.root / f"legacy-{filename}"
                self.project.mkdir()
                self.legacy_install()
                agents = self.project / ".claude" / "agents"
                conflict = agents / filename
                conflict.write_text("---\nname: analyst\n---\nExisting user role\n", encoding="utf-8")
                self.apply("update")
                self.assert_prefixed_roles(agents, extra={filename})
                self.assertEqual(self.call("show")[1]["choices"]["analyst"], {"model": "sonnet", "effort": "high"})

    def test_legacy_migration_failure_rolls_back_and_legacy_remove_is_supported(self):
        self.legacy_install()
        agents = self.project / ".claude" / "agents"
        legacy_scout = agents / "feather-scout.md"
        if os.name == "posix":
            legacy_scout.chmod(0o640)
        before = {p: p.read_bytes() for p in agents.glob("*.md")}
        _, preview = self.call("update")
        real_replace = config._replace

        def fail_old_removal(path, data):
            if path.name == "feather-analyst.md" and data is None:
                raise OSError("injected migration failure")
            return real_replace(path, data)

        with mock.patch.object(config, "_replace", side_effect=fail_old_removal):
            code, result = self.call("update", "project", "--apply", "--expected-plan", preview["plan_id"])
        self.assertEqual(code, 2, result)
        self.assertEqual(before, {p: p.read_bytes() for p in agents.glob("*.md")})
        self.assertTrue(self.call("show")[1]["migration_required"])
        if os.name == "posix":
            self.assertEqual(stat.S_IMODE(legacy_scout.stat().st_mode), 0o640)
        self.apply("remove")
        self.assertEqual(list(agents.glob("*.md")), [])

    def test_session_is_read_only_and_uses_requested_overrides(self):
        code, agents = self.call("session", "project", "--set", "Explore.model=opus",
                                 "--set", "analyst.effort=medium")
        self.assertEqual(code, 0, agents)
        self.assertEqual(set(agents), set(config.ROLES))
        self.assertEqual(agents["Explore"]["model"], "opus")
        self.assertEqual(agents["Explore"]["effort"], "low")
        self.assertEqual(agents["analyst"]["effort"], "medium")
        self.assertIn("tools", agents["Explore"])
        self.assertIn("disallowedTools", agents["executor"])
        self.assertFalse((self.project / ".claude").exists())
        self.assertFalse((self.project / "CLAUDE.md").exists())

    def test_custom_file_declaring_explore_is_used_instead_of_ours(self):
        custom = self.project / ".claude" / "agents" / "nested" / "custom.md"
        custom.parent.mkdir(parents=True)
        custom.write_text("---\nname: 'Explore'\n---\nMine", encoding="utf-8")
        code, shown = self.call("check")
        self.assertEqual(code, 0, shown)
        self.assertEqual((shown["status"], shown["pending_external_roles"]), ("ok", ["Explore"]))
        self.assertTrue([w for w in shown["warnings"] if "Explore is provided by another agent" in w and "custom.md" in w])
        self.apply("install")
        self.assert_external_explore(prefix="")
        self.assertEqual(custom.read_text(encoding="utf-8"), "---\nname: 'Explore'\n---\nMine")

    def test_subprocess_json_is_utf8_with_cp950_console(self):
        project = self.root / "中文 project"
        project.mkdir()
        environment = dict(os.environ, PYTHONIOENCODING="cp950", PYTHONUTF8="0")
        result = subprocess.run([sys.executable, "-B", str(SCRIPT), "install", "--project", str(project),
                                 "--scope", "project", "--claude-home", str(self.home)],
                                cwd=SCRIPT.parent.parent, env=environment, stdout=subprocess.PIPE,
                                stderr=subprocess.PIPE, check=False, timeout=60)
        self.assertEqual(result.returncode, 0, result.stderr.decode("utf-8", errors="replace"))
        preview = json.loads(result.stdout.decode("utf-8"))
        self.assertEqual(preview["status"], "preview")
        self.assertIn("中文 project", result.stdout.decode("utf-8"))
        self.assertFalse((project / ".claude").exists())

    def test_bom_and_comment_declared_explore_is_external(self):
        custom = self.project / ".claude" / "agents" / "other.md"
        custom.parent.mkdir(parents=True)
        custom.write_text("\ufeff---\nname: Explore # native name\n---\nMine", encoding="utf-8")
        code, result = self.call("check")
        self.assertEqual(code, 0, result)
        self.assertEqual(result["pending_external_roles"], ["Explore"])
        custom.write_text("---\nname: [Explore]\n---\nMine", encoding="utf-8")
        code, error = self.call("install")
        self.assertEqual(code, 2)
        self.assertIn("cannot inspect agent name syntax", error["error"])

    def test_show_uninstalled_reports_conflicts_and_owner_paths(self):
        scout = self.project / ".claude" / "agents" / "scout.md"
        scout.parent.mkdir(parents=True)
        scout.write_text("mine", encoding="utf-8")
        (scout.parent / "cc-scout.md").write_text("mine too", encoding="utf-8")
        code, shown = self.call("show")
        self.assertEqual(code, 2)
        self.assertFalse(shown["installed"])
        self.assertTrue(shown["requested_configuration_only"])
        self.assertEqual(shown["paths"]["agents"]["scout"], str(scout))
        self.assertIn("unowned role", shown["issues"][0])
        self.assertIsNone(shown["pending_role_prefix"])

    def test_model_preserves_installed_bodies_policy_and_session(self):
        self.apply("install")
        base = self.project / ".claude" / "agents"
        scout = base / "scout.md"
        explore = base / "Explore.md"
        original_scout = scout.read_bytes()
        original_explore = explore.read_bytes()
        guidance = (self.project / "CLAUDE.md").read_bytes()
        fixture = self.root / "package"
        shutil.copytree(config.ROOT / "templates", fixture / "templates")
        policy_template = fixture / "templates" / "CLAUDE.md"
        policy_template.write_text(policy_template.read_text(encoding="utf-8").replace(config.END, "UPGRADED POLICY\n" + config.END), encoding="utf-8")
        with mock.patch.object(config, "ROOT", fixture):
            self.apply("model", "project", "--set", "Explore.model=opus")
            code, session = self.call("session")
            self.assertEqual(code, 0)
            self.assertEqual(session["Explore"]["model"], "opus")
            self.assertEqual(scout.read_bytes(), original_scout)
            self.assertEqual((self.project / "CLAUDE.md").read_bytes(), guidance)
            self.assertEqual(explore.read_bytes().replace(b"model: opus", b"model: sonnet"), original_explore)
            self.apply("update")
            self.assertIn(b"UPGRADED POLICY", (self.project / "CLAUDE.md").read_bytes())

    def test_role_template_change_blocks_model_review_and_session_until_update(self):
        self.apply("install")
        explore = self.project / ".claude" / "agents" / "Explore.md"
        original_explore = explore.read_bytes()
        fixture = self.root / "package"
        shutil.copytree(config.ROOT / "templates", fixture / "templates")
        role_template = fixture / "templates" / "agents" / "Explore.md"
        role_template.write_text(role_template.read_text(encoding="utf-8") + "\nUPGRADED TEMPLATE", encoding="utf-8")
        with mock.patch.object(config, "ROOT", fixture):
            for command, extra in (("model", ("--set", "Explore.model=opus")), ("review", ("--review-mode", "auto")),
                                   ("session", ())):
                with self.subTest(command=command):
                    code, error = self.call(command, "project", *extra)
                    self.assertEqual(code, 2, error)
                    self.assertIn("run setup update first", error["error"])
            self.assertEqual(explore.read_bytes(), original_explore)
            self.apply("update")
            self.assertIn(b"UPGRADED TEMPLATE", explore.read_bytes())
            self.apply("model", "project", "--set", "Explore.model=opus")
            code, session = self.call("session")
            self.assertEqual(code, 0, session)
            self.assertIn("UPGRADED TEMPLATE", session["Explore"]["prompt"])
            self.assertEqual(session["Explore"]["model"], "opus")

    ANALYST_0_16_0 = (
        '- Plan review: review the supplied stable plan in a fresh context. Check outcome, scope/non-goals, '
        'ownership, dependencies, acceptance proving the outcome, and rollback where relevant. Check that '
        'each claim can be verified independently with its own acceptance. Return READY when no material '
        'blocker remains, with brief checked scope and non-blocking advice separately; otherwise REVISE with '
        'every known blocker, evidence, minimum revision and observable closure check. Style preferences and '
        'speculative improvements do not block. Never rewrite or implement the plan. On a second review, '
        'verify resolved blockers and material regressions introduced by the revision without expanding into '
        'unrelated work. Judge each blocker main rejected on its evidence: withdraw it when the evidence '
        'holds, otherwise uphold it with the specific reason. Report missing essential evidence as a blocker,'
        ' not assumed readiness.')
    REVIEWER_0_16_0 = (
        'On a second review, check only whether the earlier findings are closed and whether the fixes '
        'introduced regressions; do not expand into unrelated work. When the main Agent rejects an earlier '
        'finding, it supplies evidence. Judge that evidence on its merits: withdraw the finding when the '
        'evidence holds, otherwise uphold it with the specific reason.')
    REVIEW_AUTO_0_16_0 = (
        'Automatic plan review is on. Use cc-feather:delegation so that work done from a plan, spec or ticket'
        ' the user agreed to gets plan review before implementation, then code review, then outcome '
        'verification before it is reported complete. Unplanned work that changes a security boundary, '
        'migrates data or performs an irreversible operation first needs a written, reviewed plan the user '
        'approves; other unplanned edits get no automatic review. Before implementing, state whether the work'
        ' is plan-driven and therefore reviewed, with a one-line reason. A task or session choice to turn '
        'automatic review off, or project guidance stating that automatic plan review is off in this project,'
        ' overrides this.')

    def templates_0_16_0(self):
        """The packaged templates with the analyst, reviewer and automatic review texts 0.16.0 installed."""
        fixture = self.root / "package-0.16.0"
        if fixture.exists():
            return fixture
        shutil.copytree(config.ROOT / "templates", fixture / "templates")
        for name, marker, text in (("analyst.md", "- Plan review:", self.ANALYST_0_16_0),
                                   ("reviewer.md", "the previous call for this claim", self.REVIEWER_0_16_0)):
            path = fixture / "templates" / "agents" / name
            lines = path.read_text(encoding="utf-8").split("\n")
            found = [index for index, line in enumerate(lines) if marker in line]
            self.assertEqual(len(found), 1, name)
            self.assertNotEqual(lines[found[0]], text, name)
            lines[found[0]] = text
            path.write_bytes("\n".join(lines).encode("utf-8"))
        (fixture / "templates" / "review-auto.md").write_bytes(self.REVIEW_AUTO_0_16_0.encode("utf-8") + b"\n")
        return fixture

    def use_fresh_roots(self, name):
        self.project = self.root / name / "project"
        self.home = self.root / name / "claude-home"
        self.project.mkdir(parents=True)
        self.home.mkdir()

    def install_0_16_0(self, scope="project", mode="auto", prefixed=False):
        """Install delegation as 0.16.0 rendered it, with a model choice the upgrade must keep."""
        agents = (self.project / ".claude" if scope == "project" else self.home) / "agents"
        if prefixed:
            agents.mkdir(parents=True, exist_ok=True)
            (agents / "custom.md").write_text("---\nname: scout\n---\nThe user's own scout\n", encoding="utf-8")
        with mock.patch.object(config, "ROOT", self.templates_0_16_0()):
            self.apply("install", scope, "--review-mode", mode)
            self.apply("model", scope, "--set", "analyst.model=sonnet")
        prefix = config.ROLE_PREFIX if prefixed else ""
        self.assertIn("On a second review", (agents / f"{prefix}reviewer.md").read_text(encoding="utf-8"))
        return agents, prefix

    @staticmethod
    def stale_warnings(shown):
        return [warning for warning in shown["warnings"] if warning.startswith("role ") and "older template" in warning]

    def stale_warning(self, agents, prefix, role):
        return f"role {prefix}{role} is from an older template ({agents / f'{prefix}{role}.md'}); run setup update"

    def test_0_16_0_role_templates_are_stale_until_setup_update(self):
        for scope in ("project", "user"):
            for mode in ("auto", "off"):
                for prefixed in (False, True):
                    with self.subTest(scope=scope, mode=mode, prefixed=prefixed):
                        self.use_fresh_roots(f"{scope}-{mode}-{prefixed}")
                        agents, prefix = self.install_0_16_0(scope, mode, prefixed)
                        guidance = (self.project if scope == "project" else self.home) / "CLAUDE.md"
                        for command in ("check", "show"):
                            code, shown = self.call(command, scope)
                            self.assertEqual(code, 0, shown)
                            self.assertEqual((shown["status"], shown["components"]["delegation"]["status"]), ("ok", "ok"))
                            self.assertEqual(shown["issues"], [])
                            self.assertTrue(shown["role_update_required"])
                            self.assertEqual(self.stale_warnings(shown), [self.stale_warning(agents, prefix, role)
                                                                          for role in ("analyst", "reviewer")])
                        before = {path: path.read_bytes() for path in (*agents.glob("*.md"), guidance)}
                        other = "off" if mode == "auto" else "auto"
                        for command, extra in (("model", ("--set", "scout.effort=low")), ("review", ("--review-mode", other)),
                                               ("session", ())):
                            code, error = self.call(command, scope, *extra)
                            self.assertEqual(code, 2, error)
                            self.assertIn("run setup update first", error["error"])
                        self.assertEqual(before, {path: path.read_bytes() for path in before})
                        self.apply("update", scope)
                        code, shown = self.call("check", scope)
                        self.assertEqual(code, 0, shown)
                        self.assertFalse(shown["role_update_required"])
                        self.assertEqual([w for w in shown["warnings"] if "older template" in w], [])
                        self.assertEqual(shown["review_mode"], mode)
                        self.assertEqual(shown["role_prefix"], prefix)
                        self.assertEqual(shown["choices"]["analyst"], {"model": "sonnet", "effort": "high"})
                        reviewer = (agents / f"{prefix}reviewer.md").read_text(encoding="utf-8")
                        analyst = (agents / f"{prefix}analyst.md").read_text(encoding="utf-8")
                        self.assertIn("When the brief says the previous call for this claim completed", reviewer)
                        self.assertIn("When the brief says the previous call for this plan completed", analyst)
                        self.assertIn("\nmodel: sonnet\n", analyst)
                        disclosure = "In auto, before the passes of a claim of plan-driven work main may, without asking"
                        self.assertNotIn(disclosure, before[guidance].decode("utf-8"))
                        self.assertEqual(disclosure in guidance.read_text(encoding="utf-8"), mode == "auto")
                        self.apply("model", scope, "--set", "scout.effort=low")
                        code, exported = self.call("session", scope)
                        self.assertEqual(code, 0, exported)
                        self.assertIn("previous call for this claim completed", exported[f"{prefix}reviewer"]["prompt"])

    # Repository safety C2 item 5 (B10): the role templates v0.20.0 shipped, kept verbatim in a data file copied from
    # `git show v0.20.0:templates/agents/<role>.md`, never rebuilt from the current templates. It replaces the v0.18.0
    # fixture and its two tests, retired in the same change: the stale check that matters is against the previous
    # release, and their assertion that exactly four role templates differ from v0.18.0 no longer holds.
    # Repo trust split ticket 01 (0.29.0) removed the allowlist paragraph that analyst, scout and Explore gained after
    # v0.20.0, so their templates are again the ones v0.20.0 shipped: they left the fixture and a test pins them equal
    # to the tag. Reviewer, verifier and adversary still differ from v0.20.0 and show stale detection.
    # Resource-risk runs ticket 04 adds the resource-risk item to analyst's plan review, so analyst differs from
    # v0.20.0 again: its tagged text is back in the fixture, copied from `git show v0.20.0:templates/agents/analyst.md`.
    TEMPLATES_0_20_0 = Path(__file__).resolve().parent / "role_templates_0_20_0.json"
    CHANGED_SINCE_0_20_0 = ("reviewer", "analyst", "verifier", "adversary")
    SAME_AS_0_20_0 = ("scout", "Explore")
    # The reference's read-only Git prefix for reading the tag (repository safety's Safe Git invocation).
    GIT_READ = ("git", "--no-pager", "--no-optional-locks", "-c", "core.fsmonitor=", "-c", "core.quotePath=true",
                "-c", "log.showSignature=false", "-c", "mailmap.file=", "-c", "mailmap.blob=",
                "-c", "blame.ignoreRevsFile=", "-c", "diff.orderFile=/dev/null", "-c", "submodule.recurse=false")

    def recorded_0_20_0(self):
        recorded = json.loads(self.TEMPLATES_0_20_0.read_bytes())
        self.assertEqual(recorded["tag"], "v0.20.0")
        self.assertEqual(recorded["source"], "git show v0.20.0:templates/agents/<role>.md")
        self.assertEqual(set(recorded["templates"]), set(self.CHANGED_SINCE_0_20_0))
        return recorded["templates"]

    def templates_0_20_0(self):
        """The packaged templates with the recorded role templates exactly as v0.20.0 shipped them."""
        fixture = self.root / "package-0.20.0"
        if fixture.exists():
            return fixture
        shutil.copytree(config.ROOT / "templates", fixture / "templates")
        for role, text in self.recorded_0_20_0().items():
            path = fixture / "templates" / "agents" / f"{role}.md"
            self.assertNotEqual(path.read_text(encoding="utf-8"), text, role)
            path.write_bytes(text.encode("utf-8"))
        return fixture

    def test_0_20_0_fixture_is_the_tagged_content_of_each_recorded_role_template(self):
        def git(*args):
            return subprocess.run([*self.GIT_READ, *args], cwd=config.ROOT, stdin=subprocess.DEVNULL,
                                  capture_output=True, timeout=60)
        try:
            listed = git("ls-tree", "-r", "-z", "--name-only", "v0.20.0", "--", "templates")
        except (OSError, subprocess.TimeoutExpired) as error:
            self.skipTest(f"Git cannot be run, so the v0.20.0 templates cannot be read: {error}")
        if listed.returncode != 0:
            self.skipTest(f"no v0.20.0 tag in this checkout: {listed.stderr.decode('utf-8', 'replace').strip()}")
        changed = {}
        for name in filter(None, listed.stdout.decode("utf-8").split("\0")):
            shown = git("cat-file", "blob", f"v0.20.0:{name}")
            self.assertEqual(shown.returncode, 0, shown.stderr)
            current = config.ROOT / name
            if not current.is_file() or current.read_bytes() != shown.stdout:
                changed[name] = shown.stdout
        recorded = self.recorded_0_20_0()
        # Only the recorded role templates are pinned to the tag. A later release may change any other template, role
        # or guidance, without touching this fixture; a recorded one must still differ from its current template, or
        # the fixture would no longer make it stale.
        for role, text in recorded.items():
            with self.subTest(role=role):
                self.assertIn(f"templates/agents/{role}.md", changed)
                self.assertEqual(text.encode("utf-8"), changed[f"templates/agents/{role}.md"])
        # The roles that left the fixture are the tagged text again, line endings normalised.
        for role in self.SAME_AS_0_20_0:
            with self.subTest(role=role):
                shown = git("cat-file", "blob", f"v0.20.0:templates/agents/{role}.md")
                self.assertEqual(shown.returncode, 0, shown.stderr)
                current = (config.ROOT / "templates" / "agents" / f"{role}.md").read_bytes()
                self.assertEqual(current.replace(b"\r\n", b"\n"), shown.stdout.replace(b"\r\n", b"\n"))

    def test_0_20_0_role_templates_are_stale_until_setup_update(self):
        stale = [role for role in config.ROLES if role in self.CHANGED_SINCE_0_20_0]
        self.assertEqual(len(stale), len(self.CHANGED_SINCE_0_20_0))
        for scope in ("project", "user"):
            for mode in ("auto", "off"):
                for prefixed in (False, True):
                    with self.subTest(scope=scope, mode=mode, prefixed=prefixed):
                        self.use_fresh_roots(f"0.20.0-{scope}-{mode}-{prefixed}")
                        agents = (self.project / ".claude" if scope == "project" else self.home) / "agents"
                        if prefixed:
                            agents.mkdir(parents=True)
                            (agents / "custom.md").write_text("---\nname: scout\n---\nThe user's own scout\n",
                                                              encoding="utf-8")
                        prefix = config.ROLE_PREFIX if prefixed else ""
                        # Explore keeps its exact name under a prefix.
                        names = {role: config._role_name(role, prefix) for role in config.ROLES}
                        with mock.patch.object(config, "ROOT", self.templates_0_20_0()):
                            self.apply("install", scope, "--review-mode", mode)
                            self.apply("model", scope, "--set", "reviewer.model=sonnet", "--set", "scout.effort=medium")
                            installed = {role: config._render(role, self.call("show", scope)[1]["choices"][role], prefix)
                                         for role in stale}
                        for role in stale:
                            self.assertEqual((agents / f"{names[role]}.md").read_bytes(), installed[role], role)
                        guidance = (self.project if scope == "project" else self.home) / "CLAUDE.md"
                        warnings = [f"role {names[role]} is from an older template ({agents / (names[role] + '.md')}); "
                                    "run setup update" for role in stale]
                        for command in ("check", "show"):
                            code, shown = self.call(command, scope)
                            self.assertEqual(code, 0, shown)
                            self.assertEqual((shown["status"], shown["components"]["delegation"]["status"]), ("ok", "ok"))
                            self.assertEqual(shown["issues"], [])
                            self.assertTrue(shown["role_update_required"])
                            self.assertEqual(set(shown["choices"]), set(config.ROLES))
                            self.assertEqual(self.stale_warnings(shown), warnings)
                            self.assertNotIn("delegation guidance is from an older template; run setup update",
                                             shown["warnings"])
                        before = {path: path.read_bytes() for path in (*agents.glob("*.md"), guidance)}
                        other = "off" if mode == "auto" else "auto"
                        for command, extra in (("model", ("--set", "scout.effort=low")), ("review", ("--review-mode", other)),
                                               ("session", ())):
                            code, error = self.call(command, scope, *extra)
                            self.assertEqual(code, 2, error)
                            self.assertIn("run setup update first", error["error"])
                        self.assertEqual(before, {path: path.read_bytes() for path in before})
                        self.apply("update", scope)
                        code, shown = self.call("check", scope)
                        self.assertEqual(code, 0, shown)
                        self.assertFalse(shown["role_update_required"])
                        self.assertEqual([w for w in shown["warnings"] if "older template" in w], [])
                        self.assertEqual(shown["review_mode"], mode)
                        self.assertEqual(shown["role_prefix"], prefix)
                        self.assertEqual(shown["choices"]["reviewer"], {"model": "sonnet", "effort": "high"})
                        self.assertEqual(shown["choices"]["scout"]["effort"], "medium")
                        by_name = {name: role for role, name in names.items()}
                        for path, data in before.items():
                            role = by_name.get(path.stem)
                            if path.parent == agents and role in stale:
                                current = config._render(role, shown["choices"][role], prefix)
                                self.assertEqual(path.read_bytes(), current, role)
                                self.assertNotEqual(current, data, role)
                            else:
                                self.assertEqual(path.read_bytes(), data, path)
                        self.apply("model", scope, "--set", "scout.effort=low")
                        code, exported = self.call("session", scope)
                        self.assertEqual(code, 0, exported)
                        # Repo trust split ticket 01 (Acceptance 6): the shell roles carry the shared Execution
                        # paragraph, and no role carries the allowlist sentence.
                        for role in ("reviewer", "verifier", "adversary"):
                            self.assertIn("**Execution.** Executing repository code means running any command whose "
                                          "program", exported[names[role]]["prompt"])
                        for role in ("analyst", "scout", "Explore"):
                            self.assertNotIn("When a review assignment's brief gives no allowlist",
                                             exported[names[role]]["prompt"])

    def test_edited_0_16_0_role_is_a_conflict_not_stale(self):
        agents, prefix = self.install_0_16_0()
        analyst = agents / "analyst.md"
        analyst.write_bytes(analyst.read_bytes() + b"\nUser changes\n")
        code, shown = self.call("check")
        self.assertEqual(code, 2, shown)
        self.assertEqual(shown["components"]["delegation"]["issues"], [f"managed role changed or missing: {analyst}"])
        self.assertTrue(shown["role_update_required"])
        self.assertEqual(self.stale_warnings(shown), [self.stale_warning(agents, prefix, "reviewer")])

    def test_role_differing_only_in_line_endings_is_stale(self):
        self.apply("install")
        reviewer = self.project / ".claude" / "agents" / "reviewer.md"
        state_path = self.project / ".claude" / "cc-feather" / "state.json"
        state = json.loads(state_path.read_bytes())
        reviewer.write_bytes(reviewer.read_bytes().replace(b"\n", b"\r\n"))
        state["components"]["delegation"]["hashes"]["reviewer"] = config.digest(reviewer.read_bytes())
        state_path.write_bytes(config.canonical(state) + b"\n")
        code, shown = self.call("check")
        self.assertEqual(code, 0, shown)
        self.assertEqual(shown["status"], "ok")
        self.assertTrue(shown["role_update_required"])
        self.assertEqual(self.stale_warnings(shown), [self.stale_warning(reviewer.parent, "", "reviewer")])
        self.apply("update")
        self.assertNotIn(b"\r\n", reviewer.read_bytes())
        self.assertFalse(self.call("check")[1]["role_update_required"])

    def test_legacy_name_installation_is_not_compared_with_current_templates(self):
        self.apply("install")
        agents = self.project / ".claude" / "agents"
        state_path = self.project / ".claude" / "cc-feather" / "state.json"
        state = json.loads(state_path.read_bytes())
        record = state["components"]["delegation"]
        for role in config.ROLES:
            if role == "Explore":
                continue
            path = agents / f"{role}.md"
            data = path.read_bytes().replace(f"name: {role}\n".encode(), f"name: feather-{role}\n".encode(), 1)
            path.unlink()
            (agents / f"feather-{role}.md").write_bytes(data)
            record["hashes"][role] = config.digest(data)
        record["legacy_names"] = True
        state_path.write_bytes(config.canonical(state) + b"\n")
        code, shown = self.call("check")
        self.assertEqual(code, 0, shown)
        self.assertTrue(shown["role_migration_required"])
        self.assertFalse(shown["role_update_required"])
        self.assertEqual(self.stale_warnings(shown), [])

    def test_role_whose_rendering_fails_is_not_reported_stale(self):
        agents, prefix = self.install_0_16_0()
        broken = self.root / "broken"
        shutil.copytree(config.ROOT / "templates", broken / "templates")
        reviewer = broken / "templates" / "agents" / "reviewer.md"
        reviewer.write_text(reviewer.read_text(encoding="utf-8").replace("{{effort}}", "high"), encoding="utf-8")
        with mock.patch.object(config, "ROOT", broken):
            code, shown = self.call("check")
            self.assertEqual(code, 0, shown)
            self.assertTrue(shown["role_update_required"])
            self.assertEqual(self.stale_warnings(shown), [self.stale_warning(agents, prefix, "analyst")])
            analyst = broken / "templates" / "agents" / "analyst.md"
            analyst.write_text(analyst.read_text(encoding="utf-8").replace("{{model}}", "opus"), encoding="utf-8")
            code, shown = self.call("check")
            self.assertEqual(code, 0, shown)
            self.assertFalse(shown["role_update_required"])
            self.assertEqual(self.stale_warnings(shown), [])

    def test_current_installation_reports_no_stale_roles(self):
        for scope in ("project", "user"):
            for mode in ("auto", "off"):
                with self.subTest(scope=scope, mode=mode):
                    self.use_fresh_roots(f"current-{scope}-{mode}")
                    self.apply("install", scope, "--review-mode", mode)
                    self.apply("model", scope, "--set", "analyst.model=sonnet", "--set", "reviewer.effort=medium")
                    code, shown = self.call("check", scope)
                    self.assertEqual(code, 0, shown)
                    self.assertFalse(shown["role_update_required"])
                    self.assertEqual([w for w in shown["warnings"] if "older template" in w], [])

    def test_rejected_saved_model_in_stale_installation_names_remove_and_reinstall(self):
        self.install_0_16_0()
        self.save_model_choices({"scout": "abc:"})
        code, checked = self.call("check")
        self.assertEqual(code, 2, checked)
        self.assertTrue(checked["role_update_required"])
        reported = [issue for issue in checked["issues"] if "saved model for scout" in issue]
        self.assertEqual(len(reported), 1, checked["issues"])
        self.assertIn("remove and reinstall", reported[0])
        self.assertIn("--review-mode", reported[0])
        self.assertNotIn("model --set", reported[0])
        code, error = self.call("model", "project", "--set", "scout.model=sonnet")
        self.assertEqual(code, 2)
        self.assertIn("run setup update first", error["error"])
        code, error = self.call("update")
        self.assertEqual(code, 2)
        self.assertIn("saved model is no longer accepted", error["error"])
        self.apply("remove")
        self.apply("install", "project", "--review-mode", "auto")
        code, checked = self.call("check")
        self.assertEqual(code, 0, checked)
        self.assertEqual(checked["review_mode"], "auto")
        self.assertFalse(checked["role_update_required"])

    def test_install_both_adds_handoff_beside_delegation_with_rejected_saved_model(self):
        self.apply("install")
        self.save_model_choices({"analyst": "abc:"})
        agents = self.project / ".claude" / "agents"
        roles = {path: path.read_bytes() for path in agents.glob("*.md")}
        self.apply("install", "project", "--component", "both")
        shown = self.call("show")[1]
        self.assertTrue(shown["components"]["handoff"]["installed"])
        self.assertEqual(roles, {path: path.read_bytes() for path in agents.glob("*.md")})
        for component in ("both", "delegation"):
            with self.subTest(component=component):
                code, error = self.call("update", "project", "--component", component)
                self.assertEqual(code, 2, error)
                self.assertIn("saved model is no longer accepted", error["error"])

    def test_review_mode_toggle_preserves_roles_and_choices(self):
        self.apply("install", "project", "--review-mode", "off")
        self.apply("model", "project", "--set", "scout.model=sonnet")
        scout = self.project / ".claude" / "agents" / "scout.md"
        original = scout.read_bytes()
        self.assertEqual(self.call("show")[1]["review_mode"], "off")
        self.apply("review", "project", "--review-mode", "auto")
        self.assertEqual(scout.read_bytes(), original)
        guidance = self.project / "CLAUDE.md"
        self.assertIn("Automatic plan review is on.", guidance.read_text(encoding="utf-8"))
        self.apply("review", "project", "--review-mode", "off")
        self.assertIn(config.PROJECT_REVIEW_OFF, guidance.read_text(encoding="utf-8"))
        self.assertNotIn("Automatic plan review is on.", guidance.read_text(encoding="utf-8"))
        self.apply("review", "project", "--review-mode", "auto")
        self.apply("update")
        self.assertIn("Automatic plan review is on.", guidance.read_text(encoding="utf-8"))
        self.apply("review", "project", "--review-mode", "off")
        self.apply("update")
        shown = self.call("show")[1]
        self.assertEqual(shown["review_mode"], "off")
        self.assertEqual(shown["choices"]["scout"]["model"], "sonnet")
        self.apply("remove")

    def test_review_toggle_keeps_guidance_from_older_templates(self):
        legacy = ("<!-- cc-feather:begin -->\n# Feather delegation for Claude Code\n\nOlder rules.\n\n"
                  "Automatic plan review mode: {mode}\n\nOlder triggers.\n\n<!-- cc-feather:end -->")
        with mock.patch.object(config, "_policy", lambda mode, prefix="", *, scope="user": legacy.format(mode=mode)):
            self.apply("install", "project", "--review-mode", "off")
        guidance = self.project / "CLAUDE.md"
        self.apply("review", "project", "--review-mode", "auto")
        self.assertIn("Automatic plan review mode: auto\n\nOlder triggers.", guidance.read_text(encoding="utf-8"))
        self.apply("update")
        text = guidance.read_text(encoding="utf-8")
        self.assertNotIn("Automatic plan review mode", text)
        self.assertIn("Automatic plan review is on.", text)
        self.assertEqual(self.call("show")[1]["review_mode"], "auto")

    def test_review_toggle_requires_update_for_unrecognized_older_guidance(self):
        older = "<!-- cc-feather:begin -->\n# Feather delegation for Claude Code\n\nOlder rules.\n<!-- cc-feather:end -->"
        with mock.patch.object(config, "_policy", lambda mode, prefix="", *, scope="user": older):
            self.apply("install", "project")
        guidance = self.project / "CLAUDE.md"
        before = guidance.read_bytes()
        code, result = self.call("review", "project", "--review-mode", "auto")
        self.assertNotEqual(code, 0)
        self.assertIn("run setup update first", json.dumps(result))
        self.assertEqual(guidance.read_bytes(), before)

    def test_check_warns_about_guidance_from_an_older_template(self):
        older = "<!-- cc-feather:begin -->\n# Feather delegation for Claude Code\n\nOlder rules.\n<!-- cc-feather:end -->"
        warning = "delegation guidance is from an older template; run setup update"
        for scope in ("project", "user"):
            with self.subTest(scope=scope):
                with mock.patch.object(config, "_policy", lambda mode, prefix="", *, scope="user": older):
                    self.apply("install", scope, "--review-mode", "auto")
                code, shown = self.call("check", scope)
                self.assertEqual((code, shown["status"], shown["components"]["delegation"]["status"]),
                                 (0, "ok", "ok"), shown)
                self.assertIn(warning, shown["warnings"])
                code, exported = self.call("session", scope)
                self.assertEqual(code, 0, exported)
                self.assertEqual(set(exported), set(config.ROLES))
                self.apply("update", scope)
                self.assertNotIn(warning, self.call("check", scope)[1]["warnings"])
        # A project installed off before the off line lets a user-scope auto win until setup update.
        guidance = self.project / "CLAUDE.md"
        self.apply("review", "project", "--review-mode", "off")
        self.replace_delegation_block(guidance, config._policy("off", "", scope="user"))
        code, shown = self.call("check")
        self.assertEqual((code, shown["status"]), (0, "ok"), shown)
        self.assertIn(warning, shown["warnings"])
        self.apply("update")
        self.assertIn(config.PROJECT_REVIEW_OFF, guidance.read_text(encoding="utf-8"))
        self.assertNotIn(warning, self.call("check")[1]["warnings"])

    def test_automatic_review_triggers_match_the_plan_review_procedure(self):
        triggers = "Unplanned work that makes a Security-critical change, migrates data or performs an irreversible operation"
        self.assertIn(triggers, config._auto_review())
        procedure = (config.ROOT / "skills" / "delegation" / "references" / "plan-review.md").read_text(encoding="utf-8")
        self.assertIn(triggers, procedure)

    def test_scope_path_state_and_choice_validation(self):
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            code = config.main(["install", "--project", str(self.project)])
        self.assertEqual(code, 2)
        self.assertIn("--scope", output.getvalue())
        missing = self.root / "missing"
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            code = config.main(["install", "--project", str(missing), "--scope", "project"])
        self.assertEqual(code, 2)
        self.assertIn("does not exist", output.getvalue())
        code, error = self.call("model", "project", "--set", "scout.model=claude-opus-4-5[1m]")
        self.assertEqual(code, 2)  # not installed, but syntax is accepted
        self.assertIn("not installed", error["error"])
        self.apply("install")
        self.apply("model", "project", "--set", "scout.model=claude-opus-4-5[1m]", "--set", "scout.effort=max")
        state = self.project / ".claude" / "cc-feather" / "state.json"
        raw = json.loads(state.read_text(encoding="utf-8"))
        raw["components"]["delegation"]["choices"]["scout"]["effort"] = []
        state.write_text(json.dumps(raw), encoding="utf-8")
        code, error = self.call("show")
        self.assertEqual(code, 2)
        self.assertIn("invalid effort", error["error"])

    def test_settings_override_observations_redact_values(self):
        settings = self.project / ".claude" / "settings.local.json"
        settings.parent.mkdir()
        settings.write_text(json.dumps({"env": {"CLAUDE_CODE_SUBAGENT_MODEL": "secret-model-value",
                                               "CLAUDE_CODE_SUBAGENT_MODEL_FORCE": "true"},
                                        "private": "secret-token-value"}), encoding="utf-8")
        with mock.patch.dict(os.environ, {"CLAUDE_CODE_SUBAGENT_MODEL_FORCE": "true"}, clear=False):
            code, shown = self.call("show")
        self.assertEqual(code, 0)
        warning_text = "\n".join(shown["warnings"])
        self.assertIn("CLAUDE_CODE_SUBAGENT_MODEL_FORCE", warning_text)
        self.assertIn(str(settings), warning_text)
        self.assertNotIn("secret-model-value", warning_text)
        self.assertNotIn("secret-token-value", warning_text)

    def test_hard_link_target_is_rejected(self):
        target = self.root / "outside-hardlink.txt"
        target.write_text("keep", encoding="utf-8")
        explore = self.project / ".claude" / "agents" / "Explore.md"
        explore.parent.mkdir(parents=True)
        try:
            os.link(target, explore)
        except OSError:
            self.skipTest("hard link creation unavailable")
        code, result = self.call("install")
        self.assertEqual(code, 2)
        self.assertIn("hard-linked target", result["error"])
        self.assertEqual(target.read_text(encoding="utf-8"), "keep")

    def test_linked_target_is_rejected(self):
        target = self.root / "outside.txt"
        target.write_text("keep", encoding="utf-8")
        explore = self.project / ".claude" / "agents" / "Explore.md"
        explore.parent.mkdir(parents=True)
        try:
            explore.symlink_to(target)
        except (OSError, NotImplementedError):
            self.skipTest("symlink creation unavailable")
        code, result = self.call("install")
        self.assertEqual(code, 2)
        self.assertIn("linked path", result["error"])
        self.assertEqual(target.read_text(encoding="utf-8"), "keep")


    def test_handoff_lifecycle_preserves_delegation_and_unrelated_text(self):
        guidance = self.project / "CLAUDE.md"
        guidance.write_bytes(b"User first\n")
        self.apply("install", "project", "--component", "delegation")
        agent = self.project / ".claude" / "agents" / "scout.md"
        agent_before = agent.read_bytes()
        delegation = config._block_parts(guidance.read_text(encoding="utf-8"))[1]
        self.apply("install", "project", "--component", "handoff")
        shown = self.call("show")[1]
        self.assertTrue(shown["components"]["handoff"]["installed"])
        self.assertTrue(shown["components"]["delegation"]["installed"])
        self.assertEqual(shown["components"]["handoff"]["status"], "ok")
        self.assertEqual(agent.read_bytes(), agent_before)
        self.assertEqual(config._block_parts(guidance.read_text(encoding="utf-8"))[1], delegation)
        self.apply("update", "project", "--component", "handoff")
        self.apply("remove", "project", "--component", "handoff")
        self.assertFalse(self.call("show")[1]["components"]["handoff"]["installed"])
        self.assertTrue(self.call("show")[1]["components"]["delegation"]["installed"])
        self.assertIn("User first", guidance.read_text(encoding="utf-8"))
        self.assertEqual(agent.read_bytes(), agent_before)
        self.apply("remove", "project", "--component", "delegation")
        self.assertEqual(guidance.read_bytes(), b"User first\n")

    def test_handoff_only_ignores_agent_conflict_and_delegation_drift(self):
        agent = self.project / ".claude" / "agents" / "Explore.md"
        agent.parent.mkdir(parents=True)
        agent.write_text("user agent", encoding="utf-8")
        (agent.parent / "analyst.md").write_text("user analyst", encoding="utf-8")
        (agent.parent / "cc-analyst.md").write_text("user cc-analyst", encoding="utf-8")
        self.assertEqual(self.call("check")[1]["components"]["delegation"]["status"], "conflict")
        self.apply("install", "project", "--component", "handoff")
        self.assertEqual(agent.read_text(encoding="utf-8"), "user agent")
        self.assertEqual(self.call("show")[1]["components"]["handoff"]["status"], "ok")
        self.apply("update", "project", "--component", "handoff")
        self.apply("remove", "project", "--component", "handoff")
        self.assertEqual(agent.read_text(encoding="utf-8"), "user agent")
        self.assertFalse((self.project / ".claude" / "cc-feather" / "state.json").exists())

    def test_both_mixed_install_update_remove_is_single_plan(self):
        self.apply("install", "project", "--component", "handoff")
        guidance = self.project / "CLAUDE.md"
        handoff = config._block_parts(guidance.read_text(encoding="utf-8"),
                                      config.HANDOFF_BEGIN, config.HANDOFF_END)[1]
        result = self.apply("install", "project", "--component", "both")
        self.assertEqual(len([change for change in result["changes"] if change["path"].endswith("state.json")]), 1)
        self.assertEqual(config._block_parts(guidance.read_text(encoding="utf-8"),
                                             config.HANDOFF_BEGIN, config.HANDOFF_END)[1], handoff)
        self.apply("remove", "project", "--component", "delegation")
        self.assertTrue(self.call("show")[1]["components"]["handoff"]["installed"])
        self.apply("update", "project", "--component", "both")
        self.assertFalse(self.call("show")[1]["components"]["delegation"]["installed"])
        self.apply("remove", "project", "--component", "both")
        self.assertFalse((self.project / ".claude" / "cc-feather" / "state.json").exists())
        self.assertFalse(guidance.exists() and guidance.read_text(encoding="utf-8").strip())

    def test_legacy_delegation_remove_preserves_handoff_reminder(self):
        self.legacy_install()
        guidance = self.project / "CLAUDE.md"
        self.apply("remove", "project", "--component", "delegation")
        shown = self.call("show")[1]
        self.assertTrue(shown["components"]["handoff"]["installed"])
        self.assertFalse(shown["components"]["delegation"]["installed"])
        self.assertIn("handoff work", guidance.read_text(encoding="utf-8"))
        self.apply("update", "project", "--component", "handoff")
        self.assertIn("handoff", guidance.read_text(encoding="utf-8"))
        self.apply("remove", "project", "--component", "handoff")

    def test_both_apply_rolls_back_components_together(self):
        guidance = self.project / "CLAUDE.md"
        guidance.write_bytes(b"Keep me")
        _, preview = self.call("install", "project", "--component", "both")
        real_replace = config._replace

        def fail_handoff(path, data):
            if path == guidance:
                raise OSError("injected guidance failure")
            return real_replace(path, data)

        with mock.patch.object(config, "_replace", side_effect=fail_handoff):
            code, result = self.call("install", "project", "--component", "both",
                                     "--apply", "--expected-plan", preview["plan_id"])
        self.assertEqual(code, 2, result)
        self.assertIn("injected guidance failure", result["error"])
        self.assertEqual(guidance.read_bytes(), b"Keep me")
        self.assertFalse((self.project / ".claude" / "cc-feather" / "state.json").exists())
        self.assertFalse(list((self.project / ".claude" / "agents").glob("*.md")))

    def test_legacy_v2_combined_block_splits_with_lf_and_crlf(self):
        for newline in ("\n", "\r\n"):
            with self.subTest(newline=repr(newline)):
                self.apply("install", "project")
                state_path = self.project / ".claude" / "cc-feather" / "state.json"
                guidance = self.project / "CLAUDE.md"
                raw = json.loads(state_path.read_bytes())
                legacy = {"version": 2, "scope": "project", **{
                    key: value for key, value in raw["components"]["delegation"].items()
                    if key not in {"legacy_names", "role_prefix", "external_roles"}
                }}
                body = guidance.read_bytes().decode("utf-8")
                historical = (
                    "\n\n## Handoff and setup lifecycle\n\n"
                    "When asked to save, list, read or resume handoff work, use the available "
                    "cc-feather:handoff skill and preserve its records/history rules. "
                    "Maintain an already active handoff at useful milestones with accepted findings, "
                    "decisions, verification and remaining blockers. Delegation alone does not start "
                    "a handoff or authorize editing other records.\n\n"
                    "Use cc-feather:setup for installation checks, updates and removal. "
                    "Preserve handoff data.\n"
                )
                body = body.replace(config.END, historical + config.END).replace("\n", newline)
                guidance.write_bytes(body.encode("utf-8"))
                legacy["block_hash"] = config.digest(config._block_parts(body)[1].encode("utf-8"))
                state_path.write_bytes(config.canonical(legacy) + b"\n")
                shown = self.call("show")[1]
                self.assertTrue(shown["components"]["handoff"]["installed"])
                self.assertTrue(shown["components"]["handoff"]["migration_required"])
                self.assertFalse(shown["role_migration_required"])
                before_export = {p: p.read_bytes() for p in self.project.rglob("*") if p.is_file()}
                code, exported = self.call("session")
                self.assertEqual(code, 0, exported)
                self.assertEqual(set(exported), set(config.ROLES))
                self.assertEqual(before_export, {p: p.read_bytes() for p in self.project.rglob("*") if p.is_file()})
                self.apply("update", "project", "--component", "handoff")
                migrated = guidance.read_text(encoding="utf-8")
                self.assertEqual(migrated.count("When asked to save"), 0)
                self.assertIn("## Setup lifecycle", migrated)
                self.assertIn("Preserve handoff data.", migrated)
                self.assertTrue(self.call("show")[1]["components"]["delegation"]["installed"])
                self.apply("remove", "project", "--component", "handoff")
                self.assertIn("Preserve handoff data.", guidance.read_text(encoding="utf-8"))
                self.apply("remove", "project", "--component", "delegation")

    def test_both_update_remove_handoff_only_ignore_unowned_agents(self):
        self.apply("install", "project", "--component", "handoff")
        agent = self.project / ".claude" / "agents" / "analyst.md"
        agent.parent.mkdir(parents=True)
        agent.write_text("user analyst", encoding="utf-8")
        self.apply("update", "project", "--component", "both")
        self.assertFalse(self.call("show")[1]["components"]["delegation"]["installed"])
        self.apply("remove", "project", "--component", "both")
        self.assertEqual(agent.read_text(encoding="utf-8"), "user analyst")
        self.assertFalse((self.project / ".claude" / "cc-feather" / "state.json").exists())

    def test_v1_handoff_migration_requires_role_rename_before_model(self):
        self.legacy_install()
        self.apply("update", "project", "--component", "handoff")
        shown = self.call("show")[1]
        self.assertTrue(shown["migration_required"])
        for command, extra in (("model", ("--set", "scout.model=opus")),
                               ("review", ("--review-mode", "off"))):
            code, result = self.call(command, "project", *extra)
            self.assertEqual(code, 2, result)
            self.assertIn("run setup update first", result["error"])
        self.apply("update", "project", "--component", "delegation")
        self.assertFalse(self.call("show")[1]["migration_required"])
        self.apply("model", "project", "--set", "scout.model=opus")

    def test_unreadable_agent_tree_does_not_hide_handoff_status(self):
        self.apply("install", "project", "--component", "handoff")
        with mock.patch.object(config, "_collisions", side_effect=PermissionError("agent tree denied")):
            code, shown = self.call("check")
            self.assertEqual(code, 2)
            self.assertEqual(shown["status"], "conflict")
            self.assertTrue(shown["components"]["handoff"]["installed"])
            self.assertEqual(shown["components"]["handoff"]["status"], "ok")
            self.assertEqual(shown["components"]["delegation"]["status"], "conflict")
            self.assertIn("agent tree denied", shown["components"]["delegation"]["issues"])
            self.apply("update", "project", "--component", "handoff")

    def test_unreadable_or_linked_settings_remain_diagnostic_warnings(self):
        self.apply("install", "project", "--component", "handoff")
        target = self.home / "settings.json"
        real_read, real_safe = config.read, config._safe_path

        def denied_read(path):
            if path == target:
                raise PermissionError("settings denied")
            return real_read(path)

        def linked_path(path):
            if path == target:
                raise config.ConfigError("linked settings")
            return real_safe(path)

        for field, handler in (("read", denied_read), ("_safe_path", linked_path)):
            with self.subTest(field=field), mock.patch.object(config, field, side_effect=handler):
                code, shown = self.call("check")
                self.assertEqual(code, 0, shown)
                self.assertTrue(shown["components"]["handoff"]["installed"])
                self.assertIn("runtime overrides are unknown", " ".join(shown["warnings"]))
                self.assertIn(str(target), " ".join(shown["warnings"]))

    def test_both_install_rejects_changed_mode_for_existing_delegation(self):
        self.apply("install", "project", "--component", "delegation")
        before = {p: p.read_bytes() for p in self.project.rglob("*") if p.is_file()}
        code, result = self.call("install", "project", "--component", "both", "--review-mode", "auto")
        self.assertEqual(code, 2, result)
        self.assertIn("use review", result["error"])
        self.assertEqual(before, {p: p.read_bytes() for p in self.project.rglob("*") if p.is_file()})
        result = self.apply("install", "project", "--component", "both", "--review-mode", "off")
        self.assertEqual(result["review_mode"], "off")
        self.assertEqual(self.call("show")[1]["review_mode"], "off")
        self.assertTrue(self.call("show")[1]["components"]["handoff"]["installed"])

    def test_handoff_options_do_not_require_delegation(self):
        self.assertEqual(self.call("model", "project", "--component", "handoff",
                                   "--set", "scout.model=opus")[0], 2)
        self.assertEqual(self.call("review", "project", "--component", "handoff",
                                   "--review-mode", "auto")[0], 2)
        self.assertEqual(self.call("install", "project", "--component", "handoff",
                                   "--review-mode", "auto")[0], 2)
        self.apply("install", "project", "--component", "handoff")
        self.assertEqual(self.call("session")[0], 0)
        self.assertFalse((self.project / ".claude" / "agents").exists())

    # D1: an off project overrides user-scope automatic review.

    def replace_delegation_block(self, guidance, block):
        """Install-time rendering from an earlier version: put the block in place and own it."""
        parts = config._block_parts(guidance.read_bytes().decode("utf-8"))
        guidance.write_bytes((parts[0] + block + parts[2]).encode("utf-8"))
        base = self.home if guidance.parent == self.home else self.project / ".claude"
        state_path = base / "cc-feather" / "state.json"
        state = json.loads(state_path.read_bytes())
        state["components"]["delegation"]["block_hash"] = config.digest(block.encode("utf-8"))
        state_path.write_bytes(config.canonical(state) + b"\n")

    def test_project_off_overrides_user_auto(self):
        self.apply("install", "user", "--review-mode", "auto")
        self.apply("install", "project")
        project_text = (self.project / "CLAUDE.md").read_text(encoding="utf-8")
        self.assertIn(config.PROJECT_REVIEW_OFF + "\n\n" + config.END, project_text)
        self.assertNotIn("Automatic plan review is on.", project_text)
        user_text = (self.home / "CLAUDE.md").read_text(encoding="utf-8")
        self.assertIn(config._auto_review(), user_text)
        self.assertNotIn(config.PROJECT_REVIEW_OFF, user_text)
        self.apply("review", "user", "--review-mode", "off")
        self.assertNotIn("Automatic plan review", (self.home / "CLAUDE.md").read_text(encoding="utf-8"))

    def test_project_off_auto_off_round_trip(self):
        self.apply("install", "project")
        guidance = self.project / "CLAUDE.md"
        installed = guidance.read_bytes()
        self.apply("review", "project", "--review-mode", "auto")
        text = guidance.read_text(encoding="utf-8")
        self.assertIn("Automatic plan review is on.", text)
        self.assertNotIn(config.PROJECT_REVIEW_OFF, text)
        self.apply("review", "project", "--review-mode", "off")
        self.assertEqual(guidance.read_bytes(), installed)
        self.assertEqual(self.call("check")[1]["components"]["delegation"]["status"], "ok")

    def test_project_off_install_from_before_the_off_line_is_accepted(self):
        self.apply("install", "project")
        guidance = self.project / "CLAUDE.md"
        self.replace_delegation_block(guidance, config._policy("off", "", scope="user"))
        self.assertNotIn("Automatic plan review", guidance.read_text(encoding="utf-8"))
        shown = self.call("check")[1]
        self.assertEqual((shown["status"], shown["components"]["delegation"]["status"]), ("ok", "ok"), shown)
        self.apply("review", "project", "--review-mode", "auto")
        self.assertIn("Automatic plan review is on.", guidance.read_text(encoding="utf-8"))
        self.apply("review", "project", "--review-mode", "off")
        self.assertIn(config.PROJECT_REVIEW_OFF, guidance.read_text(encoding="utf-8"))

    def crlf_package(self):
        """A copy of the templates as a CRLF checkout would have them."""
        fixture = self.root / "crlf-package"
        shutil.copytree(config.ROOT / "templates", fixture / "templates")
        for path in (fixture / "templates").rglob("*"):
            if path.is_file():
                path.write_bytes(path.read_bytes().replace(b"\r\n", b"\n").replace(b"\n", b"\r\n"))
        return fixture

    def test_crlf_installs_from_before_lf_templates_switch_review_and_keep_crlf(self):
        fixture = self.crlf_package()
        template = (fixture / "templates" / "CLAUDE.md").read_bytes().decode("utf-8")
        with mock.patch.object(config, "ROOT", fixture):
            auto = config._auto_review() + "\n\n"
        # Rendering by versions that kept the template's line endings.
        legacy = {mode: config._block_parts(template)[1].replace("{{auto_review}}", text).replace("{{role_names}}", "")
                  for mode, text in (("off", ""), ("auto", auto))}
        self.assertIn("\r\n", legacy["off"])
        for scope, mode, new_mode, expected in (("project", "off", "auto", "Automatic plan review is on."),
                                                ("user", "auto", "off", None)):
            with self.subTest(scope=scope):
                self.apply("install", scope, "--review-mode", mode)
                guidance = (self.project if scope == "project" else self.home) / "CLAUDE.md"
                self.replace_delegation_block(guidance, legacy[mode])
                self.assertEqual(self.call("check", scope)[1]["components"]["delegation"]["status"], "ok")
                self.apply("review", scope, "--review-mode", new_mode)
                block = config._block_parts(guidance.read_bytes().decode("utf-8"))[1]
                self.assertEqual(block.count("\n"), block.count("\r\n"))
                self.assertGreater(block.count("\r\n"), 3)
                if expected:
                    self.assertIn(expected, block)
                    self.assertNotIn(config.PROJECT_REVIEW_OFF, block)
                else:
                    self.assertNotIn("Automatic plan review", block)
                shown = self.call("check", scope)[1]
                self.assertEqual(shown["components"]["delegation"]["status"], "ok", shown)
                self.assertEqual(shown["review_mode"], new_mode)

    # D5: rendering does not depend on the checkout's line endings.

    def test_crlf_templates_render_like_lf(self):
        def rendered():
            defaults = config._defaults()
            items = {"handoff": config._handoff_policy(), "auto": config._auto_review()}
            for prefix in ("", config.ROLE_PREFIX):
                for role in config.ROLES:
                    items[(role, prefix)] = config._render(role, defaults[role], prefix)
                for mode in ("auto", "off"):
                    for scope in ("project", "user"):
                        items[(mode, prefix, scope)] = config._policy(mode, prefix, scope=scope)
            return items
        expected = rendered()
        with mock.patch.object(config, "ROOT", self.crlf_package()):
            actual = rendered()
        self.assertEqual(actual, expected)
        for value in actual.values():
            self.assertNotIn("\r", value if isinstance(value, str) else value.decode("utf-8"))

    # D2: a later agent using a role name blocks only what update must settle first.

    def test_later_same_name_agent_does_not_block_remove(self):
        self.apply("install")
        agents = self.project / ".claude" / "agents"
        mine = agents / "mine" / "my-scout.md"
        mine.parent.mkdir()
        mine.write_text("---\nname: scout\n---\nMine\n", encoding="utf-8")
        before = self.files()
        for command in (("model", "project", "--set", "scout.effort=medium"),
                        ("review", "project", "--review-mode", "auto")):
            with self.subTest(command=command[0]):
                code, result = self.call(*command)
                self.assertEqual(code, 2, result)
                self.assertIn("role names are now taken by other agents; run setup update first", result["error"])
        self.assertEqual(before, self.files())
        self.assertEqual(self.call("check")[1]["pending_role_prefix"], config.ROLE_PREFIX)
        self.apply("remove")
        self.assertEqual([p.relative_to(agents).as_posix() for p in agents.rglob("*.md")], ["mine/my-scout.md"])
        self.assertEqual(mine.read_text(encoding="utf-8"), "---\nname: scout\n---\nMine\n")

    def test_later_same_name_agent_update_moves_to_prefix(self):
        self.apply("install", "project", "--review-mode", "auto")
        agents = self.project / ".claude" / "agents"
        mine = agents / "mine" / "my-scout.md"
        mine.parent.mkdir()
        mine.write_text("---\nname: scout\n---\nMine\n", encoding="utf-8")
        self.apply("update")
        self.assert_prefixed_roles(agents)
        self.apply("model", "project", "--set", "scout.effort=medium")
        self.apply("review", "project", "--review-mode", "off")
        # A prefixed name taken later still blocks settings, but never removal.
        taken = agents / "mine" / "taken.md"
        taken.write_text("---\nname: cc-scout\n---\nMine too\n", encoding="utf-8")
        code, result = self.call("model", "project", "--set", "scout.effort=high")
        self.assertEqual(code, 2, result)
        self.assertIn("duplicate native agent name cc-scout", result["error"])
        self.apply("remove")
        self.assertEqual(sorted(p.name for p in agents.rglob("*.md")), ["my-scout.md", "taken.md"])

    # D3: project scope must not be the user configuration.

    def assert_user_configuration_refused(self, command=("install", "project")):
        # Nothing is created: no file, no lock and no backup directory.
        entries = lambda: {p: p.read_bytes() if p.is_file() else None for p in self.root.rglob("*")}
        before = entries()
        code, result = self.call(*command)
        self.assertEqual(code, 2, result)
        self.assertIn("project scope here would write the user configuration", result["error"])
        self.assertIn("use --scope user", result["error"])
        self.assertEqual(before, entries())

    def test_project_scope_that_is_the_user_configuration_is_refused(self):
        fake_home = self.root / "home"
        (fake_home / ".claude").mkdir(parents=True)
        other = self.root / "other"
        other.mkdir()
        config_dir = self.root / "config"
        config_dir.mkdir()
        cases = [("home", fake_home, self.home),
                 ("home claude directory", fake_home / ".claude", self.home),
                 ("claude home", config_dir, config_dir),
                 ("project .claude is the claude home", other, other / ".claude")]
        if os.name == "nt":
            cases.append(("case variant of home", Path(str(fake_home).upper()), self.home))
        environment = {"HOME": str(fake_home), "USERPROFILE": str(fake_home)}
        with mock.patch.dict(os.environ, environment):
            self.assertEqual(Path.home(), fake_home)
            for name, project, claude_home in cases:
                with self.subTest(case=name):
                    self.project, self.home = project, claude_home
                    self.assert_user_configuration_refused()
                    self.assert_user_configuration_refused(("install", "project", "--component", "handoff"))

    def test_existing_aliased_project_install_can_be_checked_and_removed(self):
        elsewhere = self.root / "elsewhere"
        elsewhere.mkdir()
        with mock.patch.dict(os.environ, {"HOME": str(elsewhere), "USERPROFILE": str(elsewhere)}):
            self.apply("install", "project", "--component", "both")
        # The same project directory later is the user's home: its .claude is the user configuration.
        with mock.patch.dict(os.environ, {"HOME": str(self.project), "USERPROFILE": str(self.project)}):
            for command in (("install", "project", "--component", "both"), ("update", "project"),
                            ("model", "project", "--set", "scout.effort=medium"),
                            ("review", "project", "--review-mode", "auto")):
                with self.subTest(command=command[0]):
                    self.assert_user_configuration_refused(command)
            code, shown = self.call("check")
            self.assertEqual((code, shown["status"]), (0, "ok"), shown)
            self.apply("remove", "project", "--component", "both")
        self.assertEqual(list((self.project / ".claude" / "agents").glob("*.md")), [])
        self.assertFalse((self.project / ".claude" / "cc-feather" / "state.json").exists())

    # D6: plain-text names in other Markdown files do not block setup.

    def test_plain_text_agent_name_is_not_a_native_name(self):
        notes = self.project / ".claude" / "agents" / "notes" / "README.md"
        notes.parent.mkdir(parents=True)
        notes.write_text("---\nname: My agent notes\n---\nNotes\n", encoding="utf-8")
        self.apply("install")
        self.assertEqual(self.call("check")[1]["status"], "ok")
        self.apply("remove")
        for header in ("name: >-\n  scout", "name: !!str scout", "name: My agent\n  notes", "name: - scout",
                       "name: 'unterminated", "name: My notes\n\n  continued"):
            with self.subTest(header=header):
                notes.write_text(f"---\n{header}\n---\nNotes\n", encoding="utf-8")
                before = self.files()
                code, result = self.call("install")
                self.assertEqual(code, 2, result)
                self.assertIn("cannot inspect agent name syntax", result["error"])
                self.assertEqual(before, self.files())
        # Without a closing line Claude Code reads no frontmatter, so the file is no agent.
        notes.write_text("---\nname: My agent notes\nNo closing line\n", encoding="utf-8")
        code, preview = self.call("install")
        self.assertEqual(code, 0, preview)
        self.assertIn(f"Agent file has no closing frontmatter line: {notes}; it was not read as an agent",
                      preview["warnings"])
        self.apply("install")

    def test_non_utf8_agent_markdown_is_skipped_with_a_warning(self):
        legacy = self.project / ".claude" / "agents" / "legacy" / "old.md"
        legacy.parent.mkdir(parents=True)
        legacy.write_bytes(b"---\nname: \xff\xfe scout\n---\n")
        code, preview = self.call("install")
        self.assertEqual(code, 0, preview)
        self.assertTrue([w for w in preview["warnings"] if "not UTF-8" in w and str(legacy) in w], preview["warnings"])
        self.apply("install")
        code, shown = self.call("check")
        self.assertEqual((code, shown["status"]), (0, "ok"), shown)
        self.assertTrue([w for w in shown["warnings"] if "not UTF-8" in w and str(legacy) in w], shown["warnings"])
        self.apply("remove")
        self.assertEqual(legacy.read_bytes(), b"---\nname: \xff\xfe scout\n---\n")

    # DF2: an agent file that is not UTF-8 goes through the same name parser as a UTF-8 one.

    def test_non_utf8_agent_using_a_role_name_does_not_block_remove(self):
        # test_later_same_name_agent_does_not_block_remove with a byte that is not UTF-8.
        self.apply("install")
        agents = self.project / ".claude" / "agents"
        mine = agents / "mine" / "my-scout.md"
        mine.parent.mkdir()
        content = b"---\nname: scout\ndescription: \xff\n---\nMine\n"
        mine.write_bytes(content)
        before = self.files()
        for command in (("model", "project", "--set", "scout.effort=medium"),
                        ("review", "project", "--review-mode", "auto")):
            with self.subTest(command=command[0]):
                code, result = self.call(*command)
                self.assertEqual(code, 2, result)
                self.assertIn("role names are now taken by other agents; run setup update first", result["error"])
        self.assertEqual(before, self.files())
        shown = self.call("check")[1]
        self.assertEqual(shown["pending_role_prefix"], config.ROLE_PREFIX)
        # A managed name gets the collision handling instead of the warning.
        self.assertFalse([w for w in shown["warnings"] if "not UTF-8" in w], shown["warnings"])
        self.apply("remove")
        self.assertEqual([p.relative_to(agents).as_posix() for p in agents.rglob("*.md")], ["mine/my-scout.md"])
        self.assertEqual(mine.read_bytes(), content)

    def test_non_utf8_agent_using_a_role_name_moves_install_and_update_to_prefix(self):
        # test_later_same_name_agent_update_moves_to_prefix with bytes that are not UTF-8, for a fresh install too.
        content = b"---\nname: scout\ndescription: \xff\n---\nMine\n"
        for when in ("install", "update"):
            with self.subTest(when=when):
                self.project = self.root / f"non-utf8-{when}"
                agents = self.project / ".claude" / "agents"
                mine = agents / "mine" / "my-scout.md"
                mine.parent.mkdir(parents=True)
                if when == "install":
                    mine.write_bytes(content)
                self.apply("install", "project", "--review-mode", "auto")
                if when == "update":
                    mine.write_bytes(content)
                    self.apply("update")
                self.assert_prefixed_roles(agents)
                self.apply("model", "project", "--set", "scout.effort=medium")
                self.apply("review", "project", "--review-mode", "off")
                # A prefixed name taken later still blocks settings, but never removal.
                taken = agents / "mine" / "taken.md"
                taken.write_bytes(b"---\nname: cc-scout\ndescription: \xff\n---\nMine too\n")
                code, result = self.call("model", "project", "--set", "scout.effort=high")
                self.assertEqual(code, 2, result)
                self.assertIn("duplicate native agent name cc-scout", result["error"])
                self.apply("remove")
                self.assertEqual(sorted(p.name for p in agents.rglob("*.md")), ["my-scout.md", "taken.md"])
                self.assertEqual(mine.read_bytes(), content)

    def test_non_utf8_agent_name_syntax_errors_block_like_utf8(self):
        notes = self.project / ".claude" / "agents" / "notes" / "README.md"
        notes.parent.mkdir(parents=True)
        for content, error in ((b"---\nname: !!str scout\ndescription: \xff\n---\nNotes\n", "cannot inspect agent name syntax"),
                               (b"---\nname: scout\nname: notes\ndescription: \xff\n---\n", "duplicate agent name declaration")):
            with self.subTest(error=error):
                notes.write_bytes(content)
                before = self.files()
                code, result = self.call("install")
                self.assertEqual(code, 2, result)
                self.assertIn(error, result["error"])
                self.assertEqual(before, self.files())
        # Without a closing line the file is no agent, as for UTF-8 files: a warning, not an error.
        notes.write_bytes(b"---\nname: scout\ndescription: \xff\nNo closing line\n")
        code, preview = self.call("install")
        self.assertEqual(code, 0, preview)
        self.assertIn(f"Agent file has no closing frontmatter line: {notes}; it was not read as an agent",
                      preview["warnings"])
        self.apply("install")
        self.assertEqual(self.saved_state()["components"]["delegation"]["role_prefix"], "")

    def test_utf16_agent_with_a_byte_order_mark_is_read_like_utf8(self):
        text = "---\nname: scout\ndescription: Mine\n---\nMine\n"
        for name, content in (("utf-16-le", b"\xff\xfe" + text.encode("utf-16-le")),
                              ("utf-16-be", b"\xfe\xff" + text.encode("utf-16-be"))):
            with self.subTest(encoding=name):
                self.project = self.root / name
                agents = self.project / ".claude" / "agents"
                mine = agents / "mine" / "scout.md"
                mine.parent.mkdir(parents=True)
                mine.write_bytes(content)
                shown = self.call("check")[1]
                self.assertEqual((shown["status"], shown["pending_role_prefix"]), ("ok", config.ROLE_PREFIX), shown)
                self.assertFalse([w for w in shown["warnings"] if "not UTF-8" in w], shown["warnings"])
                self.apply("install")
                self.assert_prefixed_roles(agents)
                self.apply("remove")
                self.assertEqual(mine.read_bytes(), content)

    def test_unmanaged_non_utf8_agent_warning_names_how_it_was_read(self):
        text = "---\nname: my-helper\ndescription: Mine\n---\nMine\n"
        for name, content, how in (("utf-16-le", b"\xff\xfe" + text.encode("utf-16-le"), "read as UTF-16"),
                                   ("latin-1", text.replace("Mine\n---", "Mine \xff\n---").encode("latin-1"),
                                    "read with replacement characters")):
            with self.subTest(encoding=name):
                self.project = self.root / name
                mine = self.project / ".claude" / "agents" / "mine" / "helper.md"
                mine.parent.mkdir(parents=True)
                mine.write_bytes(content)
                code, preview = self.call("install")
                self.assertEqual(code, 0, preview)
                self.assertTrue([w for w in preview["warnings"] if "not UTF-8" in w and how in w], preview["warnings"])

    # D8: a lock left by an interrupted run names the file to delete.

    def test_lock_error_names_the_lock_to_delete(self):
        _, preview = self.call("install")
        lock = self.project / ".claude" / "cc-feather" / ".lock"
        lock.parent.mkdir(parents=True)
        lock.write_bytes(b"")
        code, result = self.call("install", "project", "--apply", "--expected-plan", preview["plan_id"])
        self.assertEqual(code, 2, result)
        self.assertIn(f"scope is locked: {lock}; if no other setup is running, delete {lock} and retry", result["error"])
        self.assertTrue(lock.exists())

    # D9: remove deletes an instruction file setup created once nothing else remains in it.

    def test_remove_deletes_a_created_instruction_file_left_empty(self):
        guidance = self.project / "CLAUDE.md"
        self.apply("install")
        self.assertIs(self.saved_state()["created_guidance"], True)
        self.apply("remove")
        self.assertFalse(guidance.exists())
        self.apply("install", "user")
        self.apply("remove", "user")
        self.assertFalse((self.home / "CLAUDE.md").exists())

    def test_remove_keeps_instruction_files_setup_did_not_create_or_the_user_changed(self):
        guidance = self.project / "CLAUDE.md"
        guidance.write_bytes(b"")
        self.apply("install")
        self.assertNotIn("created_guidance", self.saved_state())
        self.apply("remove")
        self.assertEqual(guidance.read_bytes(), b"")
        guidance.unlink()
        self.apply("install")
        guidance.write_bytes(guidance.read_bytes() + b"\nUse pnpm.\n")
        self.apply("remove")
        self.assertEqual(guidance.read_text(encoding="utf-8").strip(), "Use pnpm.")

    def test_created_instruction_file_flag_survives_component_changes(self):
        guidance = self.project / "CLAUDE.md"
        self.apply("install", "project", "--component", "handoff")
        self.apply("install", "project", "--component", "delegation")
        self.apply("review", "project", "--review-mode", "auto")
        self.apply("remove", "project", "--component", "delegation")
        self.assertIs(self.saved_state()["created_guidance"], True)
        self.apply("update", "project", "--component", "handoff")
        self.assertIs(self.saved_state()["created_guidance"], True)
        self.apply("remove", "project", "--component", "handoff")
        self.assertFalse(guidance.exists())

    def test_created_guidance_state_is_validated(self):
        self.apply("install", "project", "--component", "both")
        state_path = self.project / ".claude" / "cc-feather" / "state.json"
        original = self.saved_state()
        components = {**original["components"], "delegation": {
            key: value for key, value in original["components"]["delegation"].items()
            if key not in {"role_prefix", "external_roles"}}}
        for name, state in (("false", {**original, "created_guidance": False}),
                            ("string", {**original, "created_guidance": "true"}),
                            ("one", {**original, "created_guidance": 1}),
                            ("v3", {"version": 3, "scope": "project", "components": components, "created_guidance": True})):
            with self.subTest(value=name):
                state_path.write_bytes(config.canonical(state) + b"\n")
                code, result = self.call("show")
                self.assertEqual(code, 2, result)
                self.assertIn("state component schema mismatch", result["error"])
                code, result = self.call("remove", "project", "--component", "both")
                self.assertEqual(code, 2, result)
        state_path.write_bytes(config.canonical(original) + b"\n")
        self.assertEqual(self.call("show")[1]["status"], "ok")

    # D4: linked ancestors of the roots are resolved once; links at or below them stay refused.

    def use_link_base(self, require_strict_realpath=True):
        """Move this test to a base where directory links work; FEATHER_LINK_TEST_DIR selects the volume."""
        parent = os.environ.get("FEATHER_LINK_TEST_DIR")
        if parent:
            os.makedirs(parent, exist_ok=True)
        # The canonical base keeps links above the temp directory out of tests that build their own.
        base = Path(os.path.realpath(tempfile.mkdtemp(prefix="link-", dir=parent or None)))
        self.addCleanup(remove_link_base, base)
        if require_strict_realpath:
            try:
                os.path.realpath(base, strict=True)
            except OSError:
                self.skipTest("strict realpath unsupported")
        self.root = base
        self.project = base / "project"
        self.home = base / "claude-home"
        self.project.mkdir()
        self.home.mkdir()
        return base

    def test_linked_project_ancestor_is_resolved_once_and_reported(self):
        base = self.use_link_base()
        (base / "real" / "proj").mkdir(parents=True)
        make_directory_link(base / "alias", base / "real")
        self.project = base / "alias" / "proj"
        real_project = Path(os.path.realpath(base / "real" / "proj", strict=True))
        result = self.apply("install")
        self.assertEqual(result["resolved_paths"]["project"], str(real_project))
        self.assertTrue(result["changes"])
        for change in result["changes"]:
            self.assertTrue(Path(change["path"]).is_relative_to(real_project), change["path"])
        self.assertTrue((real_project / ".claude" / "agents" / "scout.md").exists())
        code, shown = self.call("check")
        self.assertEqual((code, shown["status"]), (0, "ok"), shown)
        self.assertEqual(shown["paths"]["guidance"], str(real_project / "CLAUDE.md"))
        self.apply("remove")
        self.assertFalse((real_project / ".claude" / "agents" / "scout.md").exists())

    def test_claude_home_under_a_linked_ancestor_installs_user_scope(self):
        base = self.use_link_base()
        (base / "real-config").mkdir()
        make_directory_link(base / "config-link", base / "real-config")
        self.home = base / "config-link" / "claude"
        real_home = Path(os.path.realpath(base / "real-config", strict=True)) / "claude"
        result = self.apply("install", "user")
        self.assertEqual(result["resolved_paths"]["claude_home"], str(real_home))
        self.assertTrue((real_home / "agents" / "scout.md").exists())
        self.assertTrue((real_home / "CLAUDE.md").exists())
        self.assertEqual(self.call("check", "user")[1]["status"], "ok")
        self.apply("remove", "user")
        self.assertFalse((real_home / "CLAUDE.md").exists())

    def test_links_below_the_roots_are_refused(self):
        base = self.use_link_base()
        (base / "elsewhere").mkdir()
        make_directory_link(self.project / ".claude", base / "elsewhere")
        make_directory_link(self.home / "cc-feather", base / "elsewhere")
        for command in (("install", "project"), ("remove", "project"), ("install", "user")):
            with self.subTest(command=command):
                before = self.files()
                code, result = self.call(*command)
                self.assertEqual(code, 2, result)
                self.assertIn("linked path is unsafe", result["error"])
                self.assertEqual(before, self.files())
        self.assertEqual(list((base / "elsewhere").iterdir()), [])

    def test_root_changed_after_resolution_is_refused(self):
        base = self.use_link_base()
        real_project = os.path.realpath(self.project, strict=True)
        original = os.path.realpath
        other = base / "other"
        other.mkdir()

        def swapped(path, *, strict=False):
            # Every later check of the root sees another directory.
            if not strict and os.path.normcase(os.fspath(path)) == os.path.normcase(real_project):
                return original(other, strict=strict)
            return original(path, strict=strict)

        resolutions = []

        def moving(path, *, strict=False):
            # A second resolution of the project in the same invocation reaches another directory.
            if strict and os.path.normcase(os.path.abspath(path)) == os.path.normcase(os.path.abspath(self.project)):
                resolutions.append(path)
                if len(resolutions) > 1:
                    return original(other, strict=strict)
            return original(path, strict=strict)

        for name, fake in (("checked root", swapped), ("resolved again", moving)):
            with self.subTest(case=name), mock.patch("os.path.realpath", side_effect=fake):
                before = self.files()
                code, result = self.call("install")
                self.assertEqual(code, 2, result)
                self.assertIn("configuration root changed after it was resolved", result["error"])
                self.assertEqual(before, self.files())

    def test_repointed_ancestor_link_between_preview_and_apply_writes_nothing(self):
        base = self.use_link_base()
        for name in ("one", "two"):
            (base / name / "proj").mkdir(parents=True)
            (base / name / "proj" / "CLAUDE.md").write_text("Same rules\n", encoding="utf-8")
        link = base / "current"
        make_directory_link(link, base / "one")
        self.project = link / "proj"
        code, preview = self.call("install")
        self.assertEqual(code, 0, preview)
        trees = {name: self.files(base / name) for name in ("one", "two")}
        remove_directory_link(link)
        make_directory_link(link, base / "two")
        code, result = self.call("install", "project", "--apply", "--expected-plan", preview["plan_id"])
        self.assertEqual(code, 2, result)
        self.assertTrue(any(text in result["error"] for text in
                            ("matching", "plan became stale", "configuration root changed")), result)
        for name in ("one", "two"):
            self.assertEqual(self.files(base / name), trees[name], name)

    def test_unsupported_strict_realpath_keeps_full_ancestor_checks(self):
        base = self.use_link_base(require_strict_realpath=False)
        (base / "real" / "proj").mkdir(parents=True)
        make_directory_link(base / "alias", base / "real")
        original = os.path.realpath

        def unsupported(path, *, strict=False):
            if strict:
                raise OSError(errno.EINVAL, "Incorrect function", os.fspath(path))
            return original(path, strict=strict)

        with mock.patch("os.path.realpath", side_effect=unsupported):
            self.project = base / "alias" / "proj"
            before = self.files()
            code, result = self.call("install")
            self.assertEqual(code, 2, result)
            self.assertIn("linked path is unsafe", result["error"])
            self.assertEqual(before, self.files())
            self.project = base / "real" / "proj"
            result = self.apply("install")
            self.assertNotIn("resolved_paths", result)
            self.assertEqual(self.call("check")[1]["status"], "ok")
            self.apply("remove")

    def test_dangling_link_in_a_missing_claude_home_is_refused(self):
        base = self.use_link_base()
        gone = base / "gone"
        gone.mkdir()
        make_directory_link(base / "dangling", gone)
        gone.rmdir()
        self.home = base / "dangling" / "claude"

        def entries():
            # os.walk lists what pathlib's rglob would fail on; POSIX puts a dangling symlink among the files,
            # so record where a link points instead of reading through it.
            found = {}
            for current, directories, files in os.walk(base):
                found.update({Path(current) / name: None for name in directories})
                found.update({Path(current) / name: ("link", os.readlink(Path(current) / name))
                              if os.path.islink(Path(current) / name) else (Path(current) / name).read_bytes()
                              for name in files})
            return found

        before = entries()
        with self.subTest(command=("install", "user")):
            code, result = self.call("install", "user")
            self.assertEqual(code, 2, result)
            self.assertIn("linked path is unsafe", result["error"])
            self.assertEqual(before, entries())
        with self.subTest(command=("install", "project")):
            # Project scope never writes the Claude home, so the home's dangling link does not block it.
            outside = lambda found: {path: data for path, data in found.items() if not path.is_relative_to(self.project)}
            self.apply("install", "project")
            self.assertTrue((self.project / ".claude" / "agents" / "scout.md").exists())
            self.assertEqual(self.call("check")[0], 0)
            self.apply("remove", "project")
            self.assertEqual(outside(before), outside(entries()))
        self.assertFalse(os.path.exists(base / "dangling"))

    def test_dangling_claude_home_link_to_the_project_claude_directory_is_the_user_configuration(self):
        base = self.use_link_base()
        target = self.project / ".claude"
        target.mkdir()
        make_directory_link(base / "dangling", target)
        target.rmdir()
        # The unresolvable home is compared at its supplied path, which still leads to the project's .claude.
        self.home = base / "dangling"
        code, result = self.call("install", "project")
        self.assertEqual(code, 2, result)
        self.assertIn("project scope here would write the user configuration", result["error"])
        self.assertFalse(os.path.lexists(target))

    def test_linked_project_reading_different_agents_files_requires_a_choice(self):
        base = self.use_link_base()
        found = [directory / name for directory in base.parents for name in
                 ("CLAUDE.md", ".claude/CLAUDE.md", "CLAUDE.local.md", "AGENTS.md", ".claude/AGENTS.md")
                 if (directory / name).exists()]
        if found:
            self.skipTest(f"an ancestor instruction file changes this layout: {found[0]}")
        (base / "outer").mkdir()
        (base / "target" / "proj").mkdir(parents=True)
        make_directory_link(base / "outer" / "link", base / "target")
        outer_agents = base / "outer" / "AGENTS.md"
        outer_agents.write_text("Outer rules\n", encoding="utf-8")
        self.project = base / "outer" / "link" / "proj"
        real_project = os.path.realpath(base / "target" / "proj", strict=True)
        before = self.files()
        code, result = self.call("install")
        self.assertEqual(code, 2, result)
        self.assertIn("guidance target choice required", result["error"])
        self.assertIn(f"through {self.project}: AGENTS files {outer_agents}", result["error"])
        self.assertIn(f"through {real_project}: AGENTS files none", result["error"])
        self.assertEqual(before, self.files())
        self.assertTrue(self.call("show")[1]["guidance_choice_required"])
        self.apply("install", "project", "--guidance", "claude")
        self.assertTrue((Path(real_project) / "CLAUDE.md").read_text(encoding="utf-8").startswith(config.BEGIN))

    def test_linked_project_choice_offers_agents_only_with_a_project_agents_file(self):
        base = self.use_link_base()
        found = [directory / name for directory in base.parents for name in
                 ("CLAUDE.md", ".claude/CLAUDE.md", "CLAUDE.local.md", "AGENTS.md", ".claude/AGENTS.md")
                 if (directory / name).exists()]
        if found:
            self.skipTest(f"an ancestor instruction file changes this layout: {found[0]}")
        (base / "outer").mkdir()
        (base / "target" / "proj").mkdir(parents=True)
        make_directory_link(base / "outer" / "link", base / "target")
        (base / "outer" / "AGENTS.md").write_text("Outer rules\n", encoding="utf-8")
        self.project = base / "outer" / "link" / "proj"
        for own, offered in ((False, False), (True, True)):
            with self.subTest(own=own):
                if own:
                    (base / "target" / "proj" / "AGENTS.md").write_text("Team rules\n", encoding="utf-8")
                before = self.files()
                code, result = self.call("install")
                self.assertEqual(code, 2, result)
                self.assertIn("Claude reads different instruction files through each", result["error"])
                self.assertIn("--guidance claude", result["error"])
                self.assertEqual("--guidance agents" in result["error"], offered, result["error"])
                self.assertEqual(before, self.files())

    # DX1: only the top-level name of an agent's frontmatter is its name.

    def other_agent(self, text, name="notes.md"):
        """Another agent's file in a subdirectory of the project agents tree."""
        path = self.project / ".claude" / "agents" / "mine" / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(text.encode("utf-8"))
        return path

    def use_case(self, name):
        self.project = self.root / name
        self.project.mkdir()

    def assert_other_agent_ignored(self, text):
        path = self.other_agent(text)
        code, shown = self.call("check")
        self.assertEqual((code, shown["status"], shown["pending_role_prefix"]), (0, "ok", None), shown)
        self.apply("install")
        self.assert_all_unprefixed_roles()
        self.apply("remove")
        self.assertEqual(path.read_bytes(), text.encode("utf-8"))

    def assert_other_agent_named(self, text):
        self.other_agent(text)
        code, shown = self.call("check")
        self.assertEqual((code, shown["status"], shown["pending_role_prefix"]), (0, "ok", config.ROLE_PREFIX), shown)
        self.apply("install")
        self.assert_prefixed_roles(self.project / ".claude" / "agents")

    def assert_other_agent_uninspectable(self, text, error="cannot inspect agent name syntax"):
        self.other_agent(text)
        before = self.files()
        code, result = self.call("install")
        self.assertEqual(code, 2, result)
        self.assertIn(error, result["error"])
        self.assertEqual(before, self.files())

    def test_nested_mapping_name_is_not_the_agent_name(self):
        for index, text in enumerate(("---\nname: mine\nmetadata:\n  name: verifier\n---\nMine\n",
                                      "---\nname: mine\nskills:\n-\n  name: verifier\n---\nMine\n")):
            with self.subTest(text=text):
                self.use_case(f"nested-{index}")
                self.assert_other_agent_ignored(text)

    def test_block_scalar_text_is_not_the_agent_name(self):
        for index, text in enumerate(("---\nname: mine\ndescription: |\n  name: scout\n---\nMine\n",
                                      "---\ndescription: >-\n  name: scout\n---\nMine\n")):
            with self.subTest(text=text):
                self.use_case(f"block-{index}")
                self.assert_other_agent_ignored(text)

    def test_uniformly_indented_header_declares_its_name(self):
        for index, text in enumerate(("---\n  name: scout\n  description: Mine\n---\nMine\n",
                                      "---\n  name: scout\n  metadata:\n    name: other\n---\nMine\n")):
            with self.subTest(text=text):
                self.use_case(f"indented-{index}")
                self.assert_other_agent_named(text)

    def test_multi_line_flow_mapping_header_is_uninspectable(self):
        self.assert_other_agent_uninspectable("---\n{\n  name: verifier\n}\n---\nMine\n")

    def test_merge_key_header_is_uninspectable(self):
        # YAML merges the anchored mapping into the top level, so verifier would become the name.
        self.assert_other_agent_uninspectable("---\nbase: &base\n  name: verifier\n<<: *base\ndescription: Mine\n---\nMine\n")

    def test_tab_indented_header_line_is_uninspectable(self):
        for index, text in enumerate(("---\n\tname: verifier\n---\nMine\n",
                                      "---\nname: mine\nmetadata:\n\tname: verifier\n---\nMine\n",
                                      "---\nname: mine\n \t# note\n---\nMine\n")):
            with self.subTest(text=text):
                self.use_case(f"tab-{index}")
                self.assert_other_agent_uninspectable(text)

    def test_other_line_breaks_in_a_header_are_uninspectable(self):
        for index, character in enumerate(("\u2028", "\u2029", "\x85", "\x0b", "\x0c", "\x1c", "\x1e", "\ufeff")):
            with self.subTest(character=hex(ord(character))):
                self.use_case(f"break-{index}")
                self.assert_other_agent_uninspectable(f"---\n# note{character}name: verifier\n---\nMine\n")

    def test_duplicate_top_level_name_still_blocks(self):
        self.assert_other_agent_uninspectable("---\nname: mine\nmetadata:\n  name: other\nname: scout\n---\nMine\n",
                                              "duplicate agent name declaration")

    def test_compact_sequences_are_values_not_top_level_keys(self):
        for index, text in enumerate(("---\nname: mine\ntools:\n- Read\n- Grep\n---\nMine\n",
                                      "---\nname: mine\nskills:\n- name: verifier\n  description: Theirs\n- name: scout\n---\nMine\n",
                                      "---\nname: mine\ntools: # listed below\n\n- Read\n---\nMine\n")):
            with self.subTest(text=text):
                self.use_case(f"sequence-{index}")
                self.assert_other_agent_ignored(text)

    def test_sequence_entry_without_its_key_is_uninspectable(self):
        for index, text in enumerate(("---\n- x\n---\nMine\n", "---\n- name: verifier\n---\nMine\n",
                                      "---\nname: mine\ndescription: Mine\n- name: verifier\n---\nMine\n",
                                      "---\nname: mine\ntools:\n  x: 1\n- name: verifier\n---\nMine\n")):
            with self.subTest(text=text):
                self.use_case(f"entry-{index}")
                self.assert_other_agent_uninspectable(text)

    # DX2: the frontmatter ends at the first "---" after its opening line, as Claude Code reads it.

    def test_frontmatter_closed_at_the_end_of_the_file_is_read(self):
        self.assert_other_agent_ignored("---\nname: mine\ndescription: x\n---")
        self.use_case("closed-at-eof")
        self.assert_other_agent_named("---\nname: scout\ndescription: x\n---")

    def test_markdown_opening_with_a_rule_is_not_an_agent(self):
        path = self.other_agent("---\n\nNotes\n", "README.md")
        warning = f"Agent file has no closing frontmatter line: {path}; it was not read as an agent"
        code, shown = self.call("check")
        self.assertEqual((code, shown["status"], shown["pending_role_prefix"]), (0, "ok", None), shown)
        self.assertIn(warning, shown["warnings"])
        code, preview = self.call("install")
        self.assertEqual(code, 0, preview)
        self.assertIn(warning, preview["warnings"])
        self.apply("install")
        self.assert_all_unprefixed_roles()

    def test_plain_text_between_rules_is_not_an_agent(self):
        # Notes framed by horizontal rules are a YAML scalar, not a mapping, as before the name rules changed.
        self.assert_other_agent_ignored("---\nSome notes here\n---\nBody")

    def test_plain_text_between_rules_is_named_in_the_warnings(self):
        path = self.other_agent("---\nSome notes here\n---\nBody", "README.md")
        warning = f"Agent file frontmatter declares no agent name: {path}; it was not read as an agent"
        self.assertIn(warning, self.call("check")[1]["warnings"])
        code, preview = self.call("install")
        self.assertEqual(code, 0, preview)
        self.assertIn(warning, preview["warnings"])

    def test_plain_text_beside_a_key_or_flow_mapping_is_uninspectable(self):
        for index, text in enumerate(("---\nname: mine\nSome text\n---\n", "---\n{name: verifier}\n---\n")):
            with self.subTest(text=text):
                self.use_case(f"mixed-{index}")
                self.assert_other_agent_uninspectable(text)

    def test_ambiguous_closing_frontmatter_line_is_uninspectable(self):
        for index, text in enumerate(("---\nname: scout\n----\nMine\n", "---\nname: scout\n--- end\nMine\n",
                                      "---\nname: executor---x\n---\nMine\n",
                                      "---\nname: mine\ndescription: a --- b\n---\nMine\n")):
            with self.subTest(text=text):
                self.use_case(f"closing-{index}")
                self.assert_other_agent_uninspectable(text, "ambiguous closing frontmatter line")

    def test_opening_line_with_trailing_whitespace_opens_frontmatter(self):
        for index, text in enumerate(("---  \nname: scout\n---\nMine\n", "---\t\nname: scout\n---\nMine\n",
                                      "---\r\nname: scout\r\n---\r\nMine\r\n")):
            with self.subTest(text=text):
                self.use_case(f"opening-{index}")
                self.assert_other_agent_named(text)

    # DX3: managed blocks follow the instruction file's line endings, and ownership ignores them.

    def assert_crlf_only(self, data):
        self.assertIsNone(re.search(rb"(?<!\r)\n", data), data)

    def assert_normalized_block_hashes(self, guidance, components=("handoff", "delegation")):
        text = guidance.read_bytes().decode("utf-8")
        markers = {"handoff": (config.HANDOFF_BEGIN, config.HANDOFF_END), "delegation": (config.BEGIN, config.END)}
        recorded = self.saved_state()["components"]
        for name in components:
            block = config._block_parts(text, *markers[name])[1]
            self.assertEqual(recorded[name]["block_hash"], config.digest(block.replace("\r\n", "\n").encode("utf-8")), name)

    def test_install_into_crlf_guidance_writes_crlf_blocks(self):
        guidance = self.project / "CLAUDE.md"
        guidance.write_bytes(b"User rules\r\nlast line")
        self.apply("install", "project", "--component", "both")
        self.assert_crlf_only(guidance.read_bytes())
        self.assert_normalized_block_hashes(guidance)
        self.assertEqual(self.call("check")[1]["status"], "ok")
        # A later conversion of the whole file to LF keeps the installation owned.
        guidance.write_bytes(guidance.read_bytes().replace(b"\r\n", b"\n"))
        code, shown = self.call("check")
        self.assertEqual((code, shown["status"]), (0, "ok"), shown)
        self.apply("review", "project", "--review-mode", "auto")
        self.apply("update", "project", "--component", "both")
        self.assertNotIn(b"\r", guidance.read_bytes())
        self.apply("remove", "project", "--component", "both")
        self.assertEqual(guidance.read_bytes(), b"User rules\nlast line")

    def test_lf_guidance_converted_to_crlf_stays_owned(self):
        guidance = self.project / "CLAUDE.md"
        guidance.write_bytes(b"User rules\n")
        self.apply("install", "project", "--component", "both")
        guidance.write_bytes(guidance.read_bytes().replace(b"\n", b"\r\n"))
        code, shown = self.call("check")
        self.assertEqual((code, shown["status"]), (0, "ok"), shown)
        self.apply("model", "project", "--set", "scout.effort=medium")
        self.assert_normalized_block_hashes(guidance, ("delegation",))
        self.apply("review", "project", "--review-mode", "auto")
        self.apply("update", "project", "--component", "both")
        self.assert_crlf_only(guidance.read_bytes())
        self.assert_normalized_block_hashes(guidance)
        self.apply("remove", "project", "--component", "both")
        self.assertEqual(guidance.read_bytes(), b"User rules\r\n")

    def test_block_hash_recorded_from_a_crlf_block_is_still_accepted(self):
        self.apply("install", "project", "--review-mode", "auto")
        guidance = self.project / "CLAUDE.md"
        block = config._block_parts(guidance.read_bytes().decode("utf-8"))[1]
        # The earlier review path recorded the raw digest of a block it kept in CRLF.
        self.replace_delegation_block(guidance, block.replace("\n", "\r\n"))
        self.assertEqual(self.call("check")[1]["status"], "ok")
        guidance.write_bytes(guidance.read_bytes().replace(b"\r\n", b"\n"))
        code, shown = self.call("check")
        self.assertEqual((code, shown["status"]), (0, "ok"), shown)
        self.apply("review", "project", "--review-mode", "off")
        self.assert_normalized_block_hashes(guidance, ("delegation",))
        self.apply("remove")
        self.assertFalse(guidance.exists())

    def test_guidance_template_with_a_bare_carriage_return_is_refused(self):
        fixture = self.root / "package"
        shutil.copytree(config.ROOT / "templates", fixture / "templates")
        for template, extra in (("handoff.md", ("--component", "handoff")), ("CLAUDE.md", ()),
                                ("review-auto.md", ("--review-mode", "auto"))):
            with self.subTest(template=template):
                path = fixture / "templates" / template
                original = path.read_bytes()
                path.write_bytes(original.replace(b"\r\n", b"\n").replace(b"\n", b"\r \n", 1))
                before = self.files()
                with mock.patch.object(config, "ROOT", fixture):
                    code, result = self.call("install", "project", *extra)
                self.assertEqual(code, 2, result)
                self.assertIn("bare carriage return", result["error"])
                self.assertEqual(before, self.files())
                path.write_bytes(original)

    # DX4: only name-surrogate reparse points are links; cloud placeholders and similar entries are not.

    def reparse(self, target, *, lstat_tag=None, listed_tag=None, listed=True):
        """Report target as a reparse point to lstat (with lstat_tag) and its parent listing (with listed_tag).

        CPython's lstat traverses a non-surrogate reparse point and reports tag 0, while the directory
        listing keeps the tag. None leaves that source unchanged; listed=False omits the entry.
        """
        real_lstat, real_scandir = Path.lstat, os.scandir
        same = lambda path: os.path.normcase(os.fspath(path)) == os.path.normcase(os.fspath(target))

        def reparse_point(info, tag):
            return types.SimpleNamespace(st_mode=info.st_mode, st_nlink=info.st_nlink, st_reparse_tag=tag,
                                         st_file_attributes=getattr(info, "st_file_attributes", 0) | 0x400)

        def lstat(path):
            info = real_lstat(path)
            return reparse_point(info, lstat_tag) if lstat_tag is not None and same(path) else info

        class Entry:
            def __init__(self, entry):
                self.entry, self.name, self.path = entry, entry.name, entry.path

            def stat(self, *, follow_symlinks=True):
                info = self.entry.stat(follow_symlinks=follow_symlinks)
                return info if follow_symlinks else reparse_point(info, listed_tag)

        @contextlib.contextmanager
        def scandir(path):
            with real_scandir(path) as entries:
                listing = []
                for entry in entries:
                    if not same(entry.path):
                        listing.append(entry)
                    elif listed:
                        listing.append(entry if listed_tag is None else Entry(entry))
                yield iter(listing)

        stack = contextlib.ExitStack()
        stack.enter_context(mock.patch.object(Path, "lstat", autospec=True, side_effect=lstat))
        stack.enter_context(mock.patch("os.scandir", scandir))
        return stack

    def test_reparse_point_with_a_listed_non_surrogate_tag_is_an_ordinary_file(self):
        guidance = self.project / "CLAUDE.md"
        guidance.write_bytes(b"User rules\n")
        # A cloud placeholder: lstat traversed it, the listing reports IO_REPARSE_TAG_CLOUD_6.
        with self.reparse(guidance, lstat_tag=0, listed_tag=0x9000601A):
            self.apply("install")
            code, shown = self.call("check")
        self.assertEqual((code, shown["status"]), (0, "ok"), shown)
        self.assertTrue(guidance.read_text(encoding="utf-8").startswith("User rules\n" + config.BEGIN))

    def test_non_surrogate_tag_reported_by_lstat_is_an_ordinary_file(self):
        guidance = self.project / "CLAUDE.md"
        guidance.write_bytes(b"User rules\n")
        # IO_REPARSE_TAG_DEDUP, reported by lstat itself.
        with self.reparse(guidance, lstat_tag=0x80000013):
            self.apply("install")
        self.assertIn(config.BEGIN, guidance.read_text(encoding="utf-8"))

    def test_reparse_point_without_a_known_non_surrogate_tag_is_refused(self):
        guidance = self.project / "CLAUDE.md"
        guidance.write_bytes(b"User rules\n")
        cases = (("listed without a tag", {"lstat_tag": 0, "listed_tag": 0}),
                 ("missing from the listing", {"lstat_tag": 0, "listed": False}),
                 ("junction", {"lstat_tag": 0xA0000003}), ("symlink", {"lstat_tag": 0xA000000C}))
        for name, options in cases:
            with self.subTest(case=name):
                before = self.files()
                with self.reparse(guidance, **options):
                    code, result = self.call("install")
                self.assertEqual(code, 2, result)
                self.assertIn("linked path is unsafe", result["error"])
                self.assertEqual(before, self.files())

    def test_agents_tree_takes_reparse_tags_from_its_listing(self):
        mine = self.other_agent("---\nname: scout\n---\nMine\n", "scout.md")
        with self.reparse(mine, lstat_tag=0, listed_tag=0x9000601A):
            code, shown = self.call("check")
        self.assertEqual((code, shown["status"], shown["pending_role_prefix"]), (0, "ok", config.ROLE_PREFIX), shown)
        for name, tag in (("junction", 0xA0000003), ("no tag", 0)):
            with self.subTest(case=name):
                with self.reparse(mine, lstat_tag=tag, listed_tag=tag):
                    code, shown = self.call("check")
                self.assertEqual((code, shown["status"]), (2, "conflict"), shown)
                self.assertIn(f"linked agents tree entry cannot be inspected: {mine}", shown["issues"])

    def test_junction_in_the_agents_tree_is_refused(self):
        base = self.use_link_base()
        (base / "elsewhere").mkdir()
        agents = self.project / ".claude" / "agents"
        agents.mkdir(parents=True)
        make_directory_link(agents / "linked", base / "elsewhere")
        before = self.files()
        code, result = self.call("install")
        self.assertEqual(code, 2, result)
        self.assertIn(f"linked agents tree entry cannot be inspected: {agents / 'linked'}", result["error"])
        self.assertEqual(before, self.files())

    # DX5 and DX6: setup and review guidance say only what the tool and the flow do.

    def test_setup_never_offers_to_replace_another_agents_file(self):
        for path in (config.ROOT / "skills" / "setup" / "SKILL.md", config.ROOT / "docs" / "setup.md"):
            with self.subTest(path=path.name):
                text = path.read_text(encoding="utf-8")
                self.assertNotIn("replace it", text)
                self.assertNotIn("replacing it", text)
                self.assertIn("rerun setup", text)

    def test_explicit_reviews_are_outside_every_automatic_budget(self):
        # Delegation dedupe ticket 02, D2: "the automatic budget" became "the count", in each procedure and review state.
        rule = "Explicit calls are outside the count below"
        references = config.ROOT / "skills" / "delegation" / "references"
        for name in ("plan-review.md", "code-review.md", "outcome-verification.md"):
            with self.subTest(reference=name):
                self.assertIn(rule, (references / name).read_text(encoding="utf-8"))
        self.assertIn("Explicit calls are outside the count.",
                      (references / "review-state.md").read_text(encoding="utf-8"))

    def test_every_step_counts_consecutive_failures_and_a_pass_resets(self):
        references = config.ROOT / "skills" / "delegation" / "references"
        # Delegation dedupe ticket 02: each procedure counts and points to review state's count rules; the automatic
        # pass that resets the count is stated there.
        for name in ("plan-review.md", "code-review.md", "outcome-verification.md"):
            text = (references / name).read_text(encoding="utf-8")
            for phrase in ("Count consecutive automatic calls without a pass",
                           "as [review state](review-state.md)'s Consecutive non-pass count and Transitions describe"):
                with self.subTest(reference=name, phrase=phrase):
                    self.assertIn(phrase, text)
        state = (references / "review-state.md").read_text(encoding="utf-8")
        self.assertIn("which is zero after an automatic pass", state)
        # Remove-restatements ticket 01 (item 6): Clearing a stop no longer restates that a pass resets the count and a
        # non-pass stops the step again; the table's Consecutive non-pass count and Reopened calls own it.
        self.assertIn("Automatic calls in a row that did not pass", state)
        self.assertIn("A count that reaches the Stop threshold in effect stops the step.", state)

    def test_a_fix_after_refuted_is_code_reviewed_before_the_recheck(self):
        references = config.ROOT / "skills" / "delegation" / "references"
        review = (references / "code-review.md").read_text(encoding="utf-8")
        verification = (references / "outcome-verification.md").read_text(encoding="utf-8")
        for text in (review, verification):
            self.assertNotIn("without another code review", text)
            self.assertNotIn("not code-reviewed", text)
        # Split-test-guards ticket 02 (Acceptance 02.1): in no delegation rule file or entry point either.
        for phrase in ("without another code review", "not code-reviewed"):
            with self.subTest(phrase=phrase):
                feather_support.assert_absent_in_scope(self, phrase)
        self.assertIn("A fix goes to [code review](code-review.md) first", verification)
        self.assertIn("resets only on an automatic CONFIRMED", verification)

    def test_an_explicit_verdict_never_changes_the_automatic_count(self):
        references = config.ROOT / "skills" / "delegation" / "references"
        # Delegation dedupe ticket 02: the rule is review state's; the procedures point to it.
        state = (references / "review-state.md").read_text(encoding="utf-8")
        for phrase in ("Explicit calls are outside the count.",
                       "An explicit call that passes clears the stop and leaves the count unchanged"):
            with self.subTest(reference="review-state.md", phrase=phrase):
                self.assertIn(phrase, state)
        for name in ("plan-review.md", "code-review.md", "outcome-verification.md"):
            with self.subTest(reference=name):
                self.assertIn("Explicit calls are outside the count below",
                              (references / name).read_text(encoding="utf-8"))

    def test_the_named_document_is_the_plan_and_its_tickets_are_its_claims(self):
        references = config.ROOT / "skills" / "delegation" / "references"
        plan_review = (references / "plan-review.md").read_text(encoding="utf-8")
        for phrase in ("The plan is what the user names",
                       "each unfinished ticket in the named scope is one claim",
                       "no plan in this session already covers the named work",
                       "keeps its count, verdicts and blockers",
                       # Delegation dedupe ticket 02: a pointer to Resumed sessions, which states the rule.
                       "unresolved verdicts restrict the named work as [review state](review-state.md)'s Resumed sessions describes",
                       "Main does not edit a spec or ticket to add claims"):
            with self.subTest(phrase=phrase):
                self.assertIn(phrase, plan_review)
        for name in ("code-review.md", "outcome-verification.md"):
            with self.subTest(reference=name):
                self.assertIn("as identified for the plan", (references / name).read_text(encoding="utf-8"))

    def test_a_plan_listing_no_claims_is_still_one_claim(self):
        references = config.ROOT / "skills" / "delegation" / "references"
        for name, phrase in (("plan-review.md", "lists none is one claim"), ("preview.md", "lists none is one Claim")):
            with self.subTest(reference=name):
                self.assertIn(phrase, (references / name).read_text(encoding="utf-8"))

    def test_a_preview_binds_only_its_session_and_flags_missing_parts(self):
        text = (config.ROOT / "skills" / "delegation" / "references" / "preview.md").read_text(encoding="utf-8")
        for phrase in ("only in the session that made it", "refers to its own tickets or Claims that cannot be found"):
            with self.subTest(phrase=phrase):
                self.assertIn(phrase, text)

    def test_tickets_are_looked_for_where_they_live_and_unresolved_references_are_asked(self):
        references = config.ROOT / "skills" / "delegation" / "references"
        plan_review = (references / "plan-review.md").read_text(encoding="utf-8")
        for phrase in ("the project's instructions, such as CLAUDE.md or AGENTS.md",
                       "an empty result is not evidence that none exist",
                       "can skip files that version control ignores",
                       "both ignored and hidden files included",
                       "keeps that list without asking",
                       "Unless the spec lists its own claims",
                       "before plan review or implementation whether to point to them"):
            with self.subTest(reference="plan-review.md", phrase=phrase):
                self.assertIn(phrase, plan_review)
        preview = (references / "preview.md").read_text(encoding="utf-8")
        for phrase in ("ignored directories included", "will ask before plan review or implementation"):
            with self.subTest(reference="preview.md", phrase=phrase):
                self.assertIn(phrase, preview)

    # Review state: one shared model, load-bearing rules, and documents that agree with the procedures.

    def test_review_procedures_cite_one_shared_state_model(self):
        references = config.ROOT / "skills" / "delegation" / "references"
        state = (references / "review-state.md").read_text(encoding="utf-8")
        for phrase in ("Work identity", "Reviewed content", "Call source", "Consecutive non-pass count",
                       "Valid verdict", "Blockers"):
            with self.subTest(phrase=phrase):
                self.assertIn(phrase, state)
        for name in ("plan-review.md", "code-review.md", "outcome-verification.md"):
            with self.subTest(reference=name):
                self.assertIn("(review-state.md)", (references / name).read_text(encoding="utf-8"))

    def test_load_bearing_review_rules_stay_in_their_procedures(self):
        references = config.ROOT / "skills" / "delegation" / "references"
        rules = (
            ("plan-review.md", "partly overlaps one inherits its unresolved verdicts and blockers"),
            ("plan-review.md", "When every ticket in the named scope is finished, report that nothing is left to implement"),
            ("plan-review.md", "must agree with all of them"),
            ("plan-review.md", "a spec that refers to none is one claim without asking"),
            ("plan-review.md", "Main never approves such a plan itself"),
            # Delegation dedupe ticket 02: these now point to review state's Unknown state and Reopened calls.
            ("plan-review.md", "Resumed sessions, Unknown state and What does not reset a count describe"),
            ("review-state.md", "In that case main never assumes a count of zero."),
            ("code-review.md", "Its count continues as [review state](review-state.md)'s Reopened calls describes"),
            ("review-state.md", "A reopened call continues the step's count from where it stands"),
            ("code-review.md", "do not land it on the default branch, release it or report it complete"),
            ("outcome-verification.md", "In auto, an explicit verification made before the automatic flow reached verification counts as"),
            ("review-state.md", "An explicit review or verification made before the automatic flow reached that step does not count as that step's pass."),
        )
        for name, phrase in rules:
            with self.subTest(reference=name, phrase=phrase):
                self.assertIn(phrase, (references / name).read_text(encoding="utf-8"))

    def test_stops_recovery_and_counting_follow_the_review_state_rules(self):
        references = config.ROOT / "skills" / "delegation" / "references"
        expected = {
            references / "review-state.md": (
                "clears the stop and leaves the count unchanged",
                # Delegation rule conflicts ticket 01 (A): the request is the user's own express request for another call.
                "needs the user's own express request for another call",
                # Remove-restatements ticket 01 (items 6 and 8): Clearing a stop and Overlap no longer restate what
                # Consecutive non-pass count and Next automatic call own.
                "A count that reaches the Stop threshold in effect stops the step.",
                "does not count as that step's pass",
                "automatic if the flow is due to run that step",
                "State the classification before dispatching",
                "including a generic retry after a temporary failure",
                "never dispatched again as a retry",
                "treat the step as stopped and ask the user",
                "does not start a new session",
                "State the current count with each review result",
                "and for work that inherits an overlapping plan's count and stop",
                "does not clear the inherited stop",
                "receives the inherited findings with their dispositions",
                "Independent new work is counted on its own",
                "counts of different plans are not added",
                "precondition failure, not a call",
                "not part of the request",
                "in auto the automatic flow continues to the next step",
                "explicit if the step has stopped or the request is outside the flow",
                "including a call the user requests for a step the flow is due to run",
            ),
            # Delegation dedupe ticket 02: the procedures and the delegation skill point to review state's Unknown
            # state, Clearing a stop and What counts as a call, whose phrases are pinned above.
            references / "plan-review.md": ("Unknown state",
                                            "its count and stop for them",
                                            # Delegation rule conflicts ticket 01 (B): step 6 points to
                                            # Transitions and Stop threshold.
                                            "Transitions and Stop threshold"),
            references / "outcome-verification.md": ("made before the automatic flow reached verification",
                                                     "An explicit CONFIRMED clears a stopped verification step",
                                                     "Resumed sessions and Unknown state describe"),
            references / "code-review.md": ("the automatic flow resumes",
                                            "after an explicit review outside a stopped automatic step",
                                            "Resumed sessions and Unknown state describe",
                                            "a retry counts as a call"),
            config.ROOT / "skills" / "delegation" / "SKILL.md": ("resume the automatic flow",
                                                                 "What counts as a call describes"),
            config.ROOT / "CONTEXT.md": ("clears the stop without resetting the count",
                                         "the Automatic flow resumes from there",
                                         "is an automatic call, not an Explicit request"),
        }
        for path, phrases in expected.items():
            text = path.read_text(encoding="utf-8")
            for phrase in phrases:
                with self.subTest(path=path.name, phrase=phrase):
                    self.assertIn(phrase, text)
        # The 0.13.2 recovery rule let main guess at a lost state; it must not come back.
        for name in ("plan-review.md", "code-review.md", "outcome-verification.md"):
            with self.subTest(reference=name):
                self.assertNotIn("before another automatic call",
                                 (references / name).read_text(encoding="utf-8"))
        # Split-test-guards ticket 02 (Acceptance 02.1): every delegation rule file and entry point, not only these three;
        # review state's own sentence about recovering the state at the base is the named exception.
        self.assertEqual(feather_support.scope_violations(
            feather_support.rule_scope_texts(), "before another automatic call",
            exceptions={feather_support.REVIEW_STATE: feather_support.ScopeException(
                1, "review-state.md:16 at the base, 'says how to recover this state before another automatic call'; "
                + feather_support.SCOPE_FOLLOW_UP)}), [])

    def test_passes_stay_valid_only_for_what_they_judged_and_gate_completion(self):
        references = config.ROOT / "skills" / "delegation" / "references"
        expected = {
            references / "review-state.md": (
                "A pass covers the work identity, its acceptance and the reviewed content",
                "reopens code review and outcome verification",
                "reopens outcome verification only",
                "states why it does not affect the pass",
                "Updating a ticket's status is not a relevant change",
                "continues the step's count from where it stands",
                # Remove-restatements ticket 01 (item 7): Reopened calls points to Next automatic call, which owns it.
                "It follows Next automatic call.",
                "This one rule decides it after an explicit pass that cleared a stop, for a reopened call,",
                "an active handoff records as unreviewed, unverified or pending acceptance",
                "only with a valid APPROVED and a valid CONFIRMED",
                "push it to a branch main created for the current work",
                "labels each commit made before its claim's passes (both passes, plus HELD for a Security-critical claim) unaccepted",
                "Off mode otherwise keeps its behaviour",
                "is a postcondition",
                "checks and reports it after the operation",
                "in a step whose stop was cleared, a later call that step needs",
            ),
            # Delegation dedupe ticket 02: review state's Unknown state and Reopened calls hold these, pinned above.
            references / "plan-review.md": ("after an explicit READY that cleared a stop", "Unknown state"),
            references / "code-review.md": ("the review of the fix follows its Next automatic call",
                                            "In off, an explicit APPROVED is reported like any explicit review"),
            references / "outcome-verification.md": ("do not land it on the default branch, release it or report it complete",
                                                     "must not be landed on the default branch, released or reported complete",
                                                     "checks and reports it after the operation"),
            config.ROOT / "skills" / "delegation" / "SKILL.md": ("Reuse a verdict only while it is valid",
                                                                 "classify the call as [review state]"),
        }
        for path, phrases in expected.items():
            text = path.read_text(encoding="utf-8")
            for phrase in phrases:
                with self.subTest(path=path.name, phrase=phrase):
                    self.assertIn(phrase, text)
        entries = self.glossary_entries((config.ROOT / "CONTEXT.md").read_text(encoding="utf-8"))
        self.assertIn("Unverified claim", entries)
        self.assertIn("no currently valid CONFIRMED", entries["Unverified claim"])

    def test_ticket_status_and_user_decisions_follow_the_review_state_rules(self):
        references = config.ROOT / "skills" / "delegation" / "references"
        expected = {
            references / "review-state.md": (
                "sets its ticket's status to the completion value",
                "with a note naming the version or commit",
                "main never assumes a count of zero",
                "reports which tickets it considers done",
                "or the user says it is done",
                "without a defined value, main asks",
                "re-review, deferral, cancellation, changed acceptance, waiver or accept and land",
                "with its scope",
                "stays visible with its remaining risk",
                "never recorded as READY, APPROVED, CONFIRMED or HELD",
                "does not accept a known defect",
                "leaves their status alone",
                "equals one of the completion values that convention defines",
                "Re-review is another call, classified as above",
                "Deferral keeps the work, its blockers and any handoff note waiting",
                "Cancellation drops the work and its open findings",
                "Changed acceptance replaces the claim's acceptance and reopens its review and verification",
                "in the report and in any active handoff",
                "A waiver does not complete a claim the acceptance gate covers",
                "which is zero after an automatic pass",
                "a deferral keeps it and a waiver stays visible in it",
            ),
            # Delegation dedupe ticket 02: the procedures point to Ticket status and Pending acceptance, whose rules
            # (a deferral keeps the note, a waiver stays visible) are pinned in review state.
            references / "plan-review.md": ("Whether a ticket is finished is as [review state](review-state.md)'s Ticket status describes",
                                            "as [review state](review-state.md) records it",
                                            "keeping any waiver visible"),
            references / "code-review.md": ("only as [review state](review-state.md)'s Pending acceptance describes",),
            references / "outcome-verification.md": ("only as [review state](review-state.md)'s Pending acceptance describes",),
            config.ROOT / "skills" / "delegation" / "SKILL.md": ("Update a claim's ticket as [review state]",),
        }
        for path, phrases in expected.items():
            text = path.read_text(encoding="utf-8")
            for phrase in phrases:
                with self.subTest(path=path.name, phrase=phrase):
                    self.assertIn(phrase, text)

    def test_resumed_sessions_and_plan_changes_follow_the_review_state_rules(self):
        references = config.ROOT / "skills" / "delegation" / "references"
        expected = {
            references / "review-state.md": (
                # Retained passes ticket 05 (Acceptance items 12 and 15): these hold in off; auto takes passes from
                # the dispatch record.
                "In off, passing verdicts do not cross sessions either",
                "reviews an unfinished plan again before implementing it",
                "does not redo tickets that are finished",
                "still restricts that ticket when the whole spec is named",
                "in off, without an active handoff record, no restriction carries into a resumed session",
                "needs claims added, split or changed",
                "the user or the planning step decides",
                "only after the user authorises it",
                "keeping a mapping from old claims to new ones",
                # Delegation dedupe ticket 02: conversation plans point to plan review's plan identification.
                "read the [plan-review procedure](plan-review.md)'s plan identification and follow it",
                "or the user cancels the work, changes its acceptance or waives it",
                "or the user says it is done; without a defined value, main asks",
                "without reverting changes already made",
                "keeps the work, its blockers and any handoff note waiting",
                "a waiver kept in that handoff counts as that record for the gate",
                "the unresolved blockers each carries",
                "Where a procedure waits for the user to decide",
                "A waiver accepts a named open finding or missing pass",
                "only after a later pass",
                "for done work",
            ),
            # Delegation dedupe ticket 02: plan review points to Resumed sessions and Ticket status, and the other
            # procedures to Pending acceptance; review state's phrases are pinned above.
            references / "plan-review.md": (
                "Resumed sessions, Unknown state and What does not reset a count describe",
                "unresolved verdicts restrict the named work as [review state](review-state.md)'s Resumed sessions describes",
                "unless the user authorises a claim change",
                "or when the user asks",
                "is identified only from its original text, an available record or a version the user confirms",
                "is reported for the user or the planning step to decide",
                "Whether a ticket is finished is as [review state](review-state.md)'s Ticket status describes",
                "unless the decision is a deferral",
            ),
            references / "code-review.md": ("Change or remove that note only as [review state](review-state.md)'s Pending acceptance describes",),
            references / "outcome-verification.md": ("Change or remove that note only as [review state](review-state.md)'s Pending acceptance describes",),
        }
        for path, phrases in expected.items():
            text = path.read_text(encoding="utf-8")
            for phrase in phrases:
                with self.subTest(path=path.name, phrase=phrase):
                    self.assertIn(phrase, text)
        entries = self.glossary_entries((config.ROOT / "CONTEXT.md").read_text(encoding="utf-8"))
        # Claims at implementation ticket 01 replaced the 0.22.0 Plan definition with the named-Plan cases.
        self.assertIn("a named spec is one Claim unless it lists its own", entries["Plan"])
        self.assertNotIn("with its claims listed, its unfinished tickets in the named scope as claims, or else one claim",
                         entries["Plan"])
        self.assertIn("In auto, Unplanned work", entries["Unplanned work"])

    def test_adr_0006_records_the_review_state_decisions_and_amends_earlier_adrs(self):
        adr = config.ROOT / "docs" / "adr"
        decision = (adr / "0006-review-state-validity-and-completion.md").read_text(encoding="utf-8")
        for phrase in (
            "one state model", "without resetting its count", "states which before dispatching",
            "a generic retry included", "Unknown state is treated as stopped", "keeps that Plan's count and stop",
            "A pass covers only the content it judged", "labelled unaccepted", "as one of its postconditions",
            "completion value", "a waiver is never a pass", "Counts and passing verdicts do not cross sessions",
            "keeping the old-to-new mapping", "only from its original text",
            "only after the user authorises it", "without a defined value it reports instead",
            "where the project defines a completion value", "is not that step's pass",
            "does not accept a known defect", "never reported complete without a valid APPROVED and CONFIRMED",
            "the unresolved blockers each Claim carries",
            # Rejected options.
            "Fixed totals per Plan or Claim", "Reset the count on an explicit pass", "Trust passes across sessions",
            "Treat a generic retry as free", "Rebuild a conversation Plan from memory",
            "Widen automatic review to all unplanned work",
            # What it amends.
            "This amends ADR 0004's consequence", "this amends ADR 0005's statement",
            "ADR 0005's consequence that another checkout",
        ):
            with self.subTest(adr="0006", phrase=phrase):
                self.assertIn(phrase, decision)
        # Earlier ADRs keep their original text and gain a note pointing to the current rule.
        earlier = {
            "0004-consecutive-failure-review-budget.md": (
                "A Claim makes at most six automatic calls",
                "(Amended by ADR 0006: six is the bound of one uninterrupted completion attempt per Claim; "
                "reopened Claims and Material deviations add calls.)"),
            "0005-the-named-plan-and-its-tickets.md": (
                "never edits a spec or ticket to add Claims",
                "Another checkout without the tickets falls back to the spec's listed Claims or one Claim",
                "(Amended by ADR 0006: main edits a spec or ticket",
                "only after the user authorises it", "where the project defines a completion value",
                "(Amended by ADR 0006: another checkout"),
        }
        for name, phrases in earlier.items():
            text = (adr / name).read_text(encoding="utf-8")
            for phrase in phrases:
                with self.subTest(adr=name, phrase=phrase):
                    self.assertIn(phrase, text)

    def test_claim_change_authorisation_is_recorded_in_each_adr_place(self):
        # The authorisation rule must stay in the ADR 0005 note and in both places ADR 0006 states it.
        adr = config.ROOT / "docs" / "adr"
        earlier = (adr / "0005-the-named-plan-and-its-tickets.md").read_text(encoding="utf-8")
        decision = (adr / "0006-review-state-validity-and-completion.md").read_text(encoding="utf-8")
        note = next(line for line in earlier.splitlines() if line.startswith("(Amended by ADR 0006: main edits"))
        paragraph = next(block for block in decision.split("\n\n") if "Claim changes a review requires" in block)
        consequences = decision.split("## Consequences", 1)[1].split("\n## ", 1)[0]
        for place, text in (("ADR 0005 note", note), ("ADR 0006 decision", paragraph),
                            ("ADR 0006 consequences", consequences)):
            with self.subTest(place=place):
                self.assertIn("only after the user authorises it", text)

    # 0.15.0 sentences that had no guard of their own, pinned whole so no clause can drift silently.
    FOLLOW_UP_SENTENCES = {
        # Delegation dedupe ticket 02: step 1 points to review state, whose Resumed sessions bullet is pinned whole below.
        'plan-review.md step 1': (
            "1. Identify the logical plan and recover its current count, verdicts and blockers as [review state](review-state.md)'s Resumed sessions, Unknown state and What does not reset a count describe.",
            "In auto, implemented work is handled before any call as [review state](review-state.md)'s Implemented before plan review describes.",
        ),
        'plan-review.md': (
            '4. On REVISE, a blocker that needs claims added, split or changed is reported for the user or the planning step to decide, as [review state](review-state.md) describes; it cannot be dispositioned FIX until the user authorises the claim change.',
        ),
        'review-state.md': (
            # Retained passes ticket 05 (Acceptance items 11, 12 and 15): off keeps the earlier rules, auto adds the
            # dispatch record.
            # Delegation dedupe ticket 02: H13 and the explicit-read form for step 10.
            # Final check reuse ticket 01 (S1): in auto a recorded final check pass is reused as review state's
            # Recorded final check runs describes.
            # Remove-restatements ticket 01 (item 15): the final check's state is as Final check and Recorded final
            # check runs describe.
            "- **Resumed sessions.** Counts do not cross sessions. In off, passing verdicts do not cross sessions either. In auto, a resumed session reviews an unfinished plan again before implementing it unless the plan's dispatch record holds its READY; in either mode it does not redo tickets that are finished. In either mode, an unresolved verdict that an active handoff records for a spec's plan restricts that spec's tickets when they are named, and one recorded for a ticket's plan still restricts that ticket when the whole spec is named, and in auto one that a plan's dispatch record holds restricts in the same way; in off, without an active handoff record, no restriction carries into a resumed session. An unresolved verdict that restricts a resumed session in this way then applies, in either mode, until a later call passes it or the user cancels the work, changes its acceptance or waives it; a re-review is another call and lifts it only by passing, and a deferral keeps it. In off, before a gated operation, a claim needs valid passes from this session, so a claim that passed in an earlier session is reviewed and verified again, and a Security-critical claim gets Adversarial review again, counted as usual. Only a claim whose ticket was set to a done value after valid passes or an accept-and-land decision, with no relevant change since, is exempt and counts as accepted for landing and release, as is a claim whose pending-acceptance note records an accept-and-land decision that still holds; any other finished ticket is only not redone. For a plan in auto, a resumed session, and main after a context compaction, take the plan's READY, each claim's reading set, its passes, its Adversarial review results and the user's decisions from the plan's dispatch record, as Dispatch record describes, and they count as if received in this session: a claim is not reviewed again for having passed in an earlier session, and implemented work whose READY the record holds does not ask again under Implemented before plan review. Unresolved verdicts and open findings the record holds restrict their claims as if received in this session, and a BROKEN's findings that the record lists by their one-line summary stay listed, their details staying where the Adversarial review procedure's step 10 puts them: read the [Adversarial review procedure](adversarial-review.md)'s step 10 and follow it. Main may also take the plan's base revision and the branches it created for the work from it, as Evidence for a regression and Commits before the passes describe. Counts still restart in each session, and the Stop threshold in effect comes only from this session. The final check's state is as Final check and Recorded final check runs describe. Where the dispatch record lacks what main needs, Unknown state applies. For a plan in auto, this replaces the rules above that passing verdicts do not cross sessions and that an unresolved verdict reaches a resumed session only through an active handoff, and the rule that the list Accept and land at the end of the plan describes is never built from a record in the working tree: what main takes from the dispatch record counts as received in this session. For a plan with an implemented claim, Implemented before plan review comes first.",
            "After a claim has passed (both passes, plus HELD for a Security-critical claim) and is committed, and any postcondition holds, main sets its ticket's status to the completion value the project's tracker convention defines for done work, with a note naming the version or commit; after an accept-and-land decision it does the same, and the note also names the decision and its remaining risk.",
            'A postcondition that does not hold leaves the claim incomplete and its ticket unfinished, with the observed state noted.',
        ),
        'SKILL.md': (
            "Update a claim's ticket as [review state](references/review-state.md)'s Ticket status describes.",
        ),
    }

    def test_follow_up_sentences_from_0_15_0_are_stated_whole(self):
        references = config.ROOT / "skills" / "delegation" / "references"
        plan_review = (references / "plan-review.md").read_text(encoding="utf-8")
        texts = {"plan-review.md step 1": next(line for line in plan_review.splitlines()
                                               if line.startswith("1. Identify the logical plan")),
                 "plan-review.md": plan_review,
                 "review-state.md": (references / "review-state.md").read_text(encoding="utf-8"),
                 "SKILL.md": (config.ROOT / "skills" / "delegation" / "SKILL.md").read_text(encoding="utf-8")}
        for name, sentences in self.FOLLOW_UP_SENTENCES.items():
            text = texts[name]
            for sentence in sentences:
                with self.subTest(path=name, sentence=sentence[:60]):
                    self.assertIn(sentence, text)

    # Whole sentences, so that removing or rewording any clause of the acceptance gate fails the suite.
    ACCEPTANCE_GATE_SENTENCES = {
        'review-state.md': (
            'For a claim the acceptance gate covers, that change is the commit named in the brief, judged with a clean workspace, as What a gated pass judged describes.',
            "- **Commit and completion.** For a claim of plan-driven work in the automatic flow, and for any claim an active handoff records as unreviewed, unverified or pending acceptance, main lands the claim on the remote default branch (by pushing it there or merging it, directly or through a pull request), releases or tags it, reports it complete or sets its ticket to a done value only with a valid APPROVED and a valid CONFIRMED, and for a Security-critical claim a valid HELD as well, or with the user's accept-and-land decision for it. This is the acceptance gate. It covers the completion value for done work; a value for work that will not be done is set only on the user's recorded cancellation and never counts as acceptance. Landing a branch lands every claim on it, so it waits for every gated claim there. Landing and release that the acceptance gate covers also wait for the final check, as Final check below describes. A cancelled claim's commits that remain on a branch are listed as unaccepted, in the report and in any active handoff, until the user decides their disposition: reverted with a new commit, kept off the default branch, or accepted and landed; landing a branch that carries them waits for that decision. The default branch is the branch the `origin` remote's HEAD names, or the only remote's HEAD when there is no `origin`; with no remote, several remotes and no `origin`, or no HEAD, main asks. A protected or shared branch the user names counts as a default branch.",
            # Merge-upstream ticket 02 (S2): no commit with an Upstream merge's merge commit as an ancestor is pushed
            # before the report's passes unless the user asks, and main discards its merge only as the command states;
            # kept-results ticket 01 (5.4) adds a pass the user accepted as missing at the commit being pushed.
            "- **Commits before the passes.** Before its passes, main may commit a claim of plan-driven work in the automatic flow on any branch, push it to a branch main created for the current work and open a pull request whose description lists the claims still unaccepted, without the user's permission, and keeps that list current as claims pass or are accepted. Before pushing to a remote branch that already existed and that main did not create, it asks the user; in a resumed session main treats a branch as its own only when a record shows that main created it for this work, and otherwise asks: in auto the plan's dispatch record, in place of an active handoff, as Dispatch record describes, and in off an active handoff. For a claim the gate covers only because an active handoff records it, main may make the local commit a gated call needs without asking, while pushes and pull requests follow off-mode behaviour, so main asks. Before dispatching a gated code review, outcome verification or Adversarial review, main ensures the claim's content is committed and the precondition of What a gated pass judged holds; when a commit is needed, the authority above permits it without asking, and an already suitable commit needs no new one. It never rewrites pushed history, so a fix is a new commit. In auto, main pushes no commit that has an Upstream merge's merge commit as an ancestor before every pass that merge's Integration report requires is in or, in the decision at the end of the plan, accepted by the user as missing at the commit being pushed, unless the user's own message or the user's answer, as Final check scope defines it, asks for an earlier push to the branch main created for the work; this holds in every session, whether or not the merge-upstream command is loaded. Main discards its own Upstream merge only under the conditions the [merge-upstream command](../../merge-upstream/SKILL.md) states, and otherwise fixes it with new commits. On a default branch, main labels each commit made before its claim's passes (both passes, plus HELD for a Security-critical claim) unaccepted in its message when it creates it; the label records the commit's state then and stays in history. Commits on other branches carry no label. It pushes such commits to the remote default branch only after both passes, plus a valid HELD for a Security-critical claim, or the user's accept-and-land decision for their claim, or as a work-in-progress push the user explicitly allows, and while they stay unpushed it says a reclaimed environment would lose them. Off mode otherwise keeps its behaviour.",
            # Retained passes ticket 04 (Acceptance items 8 and 15, S2): the same-commit premise holds in off; auto gives the result only
            # at the commit to be landed.
            # Repo trust split ticket 01 (Acceptance 3, S4): the bullet states the two workspace reads.
            # Delegation dedupe ticket 02: the references to the Adversarial review procedure use the explicit-read form.
            # Final check reuse ticket 01 (S1): in auto a recorded final check pass is reused as review state's
            # Recorded final check runs describes.
            "- **What a gated pass judged.** For a claim the acceptance gate covers, main dispatches a code review, outcome verification or Adversarial review only when the workspace equals the commit it names in the brief: HEAD is that commit, nothing the claim's files or acceptance checks depend on has an uncommitted or untracked change, and nothing changes the workspace during the call. Main establishes this with two reads, `git rev-parse HEAD` and `git -c core.safecrlf=false status --porcelain --untracked-files=all --ignore-submodules=none`: before dispatch, the first names the commit in the brief and the second lists no path the claim's files or acceptance checks depend on, and after the call the same reads show the same commit and no such path changed. A read that exits non-zero, writes anything to standard error, or prints output that is not porcelain v1 lines counts as a change: the call is not dispatched, or its pass is not used and the step is not cleared, the same as a change found. The command line overrides the user's `status.showUntrackedFiles` and submodule-ignore settings, and `core.safecrlf=false` keeps line-ending conversion warnings off standard error. Ignored files and files marked assume-unchanged or skip-worktree are outside this check, which is residual risk. The final check uses the same reads before and after it, as Final check describes. Plan review and security analysis do not need a clean workspace, since they often read an uncommitted plan: main runs the same reads before and after the call and reports any difference. In off, an Adversarial review that can count as the step's pass also needs a valid APPROVED and a valid CONFIRMED at that same commit, so it follows them: read the [Adversarial review procedure](adversarial-review.md)'s step 1 and follow it; an explicit one the user requests before them runs but does not count. In auto, an Adversarial review gives the claim's result only when it is made after the final check passed at the commit to be landed, with the workspace equal to it, and judges that commit, and after a recorded pass, as Recorded final check runs describes, only when it is an automatic call that the plan's dispatch record shows dispatched after that pass; the claim's APPROVED and CONFIRMED are a record of the commits they judged, and a result from an earlier or another commit, or an explicit call made before then, counts as not run: read the [Adversarial review procedure](adversarial-review.md)'s At the final commit and follow it. The pass covers that commit, and a second review after a completed review receives the range from the previously judged commit to the new one, as Completed calls and coverage describes. A call for work the gate does not cover, such as an explicit review of unplanned edits or of work in off that no active handoff restricts, judges the workspace change from the base revision, except that an Adversarial review run through [the adversarial-review command](../../adversarial-review/SKILL.md) reviews the range that command defines, and main does not commit that work to review it.",
            # Remove-auto-land ticket 01 (01.10, B6.1): the pre-0.16.0 example and its update sentence are removed.
            "- **Existing handoff notes.** An active handoff's record that a claim is unreviewed, unverified or pending acceptance restricts it under the acceptance gate whatever its wording.",
            'A waiver does not complete a claim the acceptance gate covers: such a claim is landed on the default branch, released or reported complete only after a later pass or an accept-and-land decision.',
            'For a claim an active handoff recorded as unreviewed, unverified or pending acceptance, a waiver kept in that handoff counts as that record for the gate.',
            "Separately, a work-in-progress push the user allows may move a gated claim's commits to the default branch, labelled as under Commits before the passes; it satisfies neither release nor completion.",
            'In off, before a gated operation, a claim needs valid passes from this session, so a claim that passed in an earlier session is reviewed and verified again, and a Security-critical claim gets Adversarial review again, counted as usual. Only a claim whose ticket was set to a done value after valid passes or an accept-and-land decision, with no relevant change since, is exempt and counts as accepted for landing and release, as is a claim whose pending-acceptance note records an accept-and-land decision that still holds; any other finished ticket is only not redone.',
        ),
        'code-review.md': (
            "while [review state](review-state.md)'s acceptance gate still covers, in either mode, a claim an active handoff records as unreviewed, unverified or pending acceptance, and the handoff note changes after a pass as [review state](review-state.md)'s Pending acceptance describes in either mode;",
            # Delegation dedupe ticket 02: the brief requirement stays; the clean-workspace rule is review state's.
            "For a claim the acceptance gate covers, also name the commit under review, and dispatch as [review state](review-state.md)'s What a gated pass judged describes.",
            "and, for a claim the acceptance gate covers, the range from the previously judged commit to the new one; when the previous call did not complete, supply instead the full range from the claim's base revision with earlier and partial findings as evidence.",
            'do not land it on the default branch, release it or report it complete, report its open findings',
            'record as plain text that the claim is unreviewed, its open findings and that it must not be landed on the default branch, released or reported complete.',
        ),
        'outcome-verification.md': (
            "For a claim the acceptance gate covers, also name the base revision and the commit under verification, and dispatch as [review state](review-state.md)'s What a gated pass judged describes.",
            # Delegation rule conflicts ticket 01 (B): the stop sentence points to review state for another call.
            'do not land it on the default branch, release it or report it complete; whether the next call needs',
            'record as plain text that the claim is unverified, its open findings and that it must not be landed on the default branch, released or reported complete.',
        ),
    }

    def test_acceptance_gate_sentences_are_stated_whole(self):
        references = config.ROOT / "skills" / "delegation" / "references"
        for name, sentences in self.ACCEPTANCE_GATE_SENTENCES.items():
            text = (references / name).read_text(encoding="utf-8")
            for sentence in sentences:
                with self.subTest(path=name, sentence=sentence[:60]):
                    self.assertIn(sentence, text)
        adr = config.ROOT / "docs" / "adr"
        for name, note in (("0002-session-scoped-review-counts.md", '(Amended by ADR 0007: the restriction now applies to landing on the default branch, release and reporting complete rather than to committing; a restricted claim may be committed before its passes.)'),
                           ("0006-review-state-validity-and-completion.md", '(Amended by ADR 0007: the commit gate moved to landing on the remote default branch, release, reporting complete and ticket completion; claims may be committed before their passes, and a claim that passed in an earlier session is reviewed and verified again before a gated operation unless its ticket is finished.)')):
            with self.subTest(adr=name):
                self.assertIn(note, (adr / name).read_text(encoding="utf-8").splitlines())

    def test_acceptance_gates_landing_release_and_completion_not_commits(self):
        # ADR 0007: claims may be committed before their passes; what the passes gate is reaching the default branch.
        references = config.ROOT / "skills" / "delegation" / "references"
        expected = {
            references / "review-state.md": (
                "judged with a clean workspace, as What a gated pass judged describes",
                "main lands the claim on the remote default branch (by pushing it there or merging it",
                "This is the acceptance gate",
                "releases or tags it, reports it complete or sets its ticket to a done value only with a valid APPROVED",
                "Commits on other branches carry no label",
                "In off, before a gated operation, a claim needs valid passes from this session",
                "is reviewed and verified again, and a Security-critical claim gets Adversarial review again, counted as usual",
                "a work-in-progress push the user allows may move a gated claim's commits to the default branch, labelled",
                "Landing a branch lands every claim on it",
                "A cancelled claim's commits that remain on a branch are listed as unaccepted",
                "the branch the `origin` remote's HEAD names",
                "or the only remote's HEAD when there is no `origin`",
                "with no remote, several remotes and no `origin`, or no HEAD, main asks",
                "A protected or shared branch the user names counts as a default branch",
                "lists the claims still unaccepted, without the user's permission, and keeps that list current",
                "It never rewrites pushed history, so a fix is a new commit",
                "the label records the commit's state then and stays in history",
                "only after both passes, plus a valid HELD for a Security-critical claim, or the user's accept-and-land decision for their claim, or as a work-in-progress push the user explicitly allows",
                "a reclaimed environment would lose them",
                "dispatches a code review, outcome verification or Adversarial review only when the workspace equals the commit it names",
                "HEAD is that commit, nothing the claim's files or acceptance checks depend on has an uncommitted or untracked change",
                "and nothing changes the workspace during the call",
                "a second review after a completed review receives the range from the previously judged commit",
                "A call for work the gate does not cover",
                "main does not commit that work to review it",
                "restricts it under the acceptance gate whatever its wording",
                "a claim that passed in an earlier session is reviewed and verified again",
                "any other finished ticket is only not redone",
            ),
            references / "code-review.md": (
                "acceptance gate still covers, in either mode",
                "also name the commit under review, and dispatch as [review state](review-state.md)'s What a gated pass judged describes",
                "the range from the previously judged commit to the new one",
                "must not be landed on the default branch, released or reported complete"),
            references / "outcome-verification.md": (
                "also name the base revision and the commit under verification, and dispatch as [review state](review-state.md)'s What a gated pass judged describes",
                "do not land it on the default branch, release it or report it complete",
                "must not be landed on the default branch, released or reported complete"),
        }
        for path, phrases in expected.items():
            text = path.read_text(encoding="utf-8")
            for phrase in phrases:
                with self.subTest(path=path.name, phrase=phrase):
                    self.assertIn(phrase, text)
        entries = self.glossary_entries((config.ROOT / "CONTEXT.md").read_text(encoding="utf-8"))
        for term in ("Unreviewed claim", "Unverified claim"):
            with self.subTest(term=term):
                self.assertIn("It is not landed on the default branch, released or reported complete.", entries[term])
        adr = config.ROOT / "docs" / "adr"
        decision = (adr / "0007-commit-before-acceptance.md").read_text(encoding="utf-8")
        for phrase in ("The acceptance gate now covers landing a Claim on the remote default branch",
                       "push it to any branch other than a default branch without the user's permission",
                       "Pushed history is never rewritten", "labels each such commit unaccepted when it creates it",
                       "judges a named commit with a clean workspace",
                       "a Claim that passed in an earlier session is reviewed and verified again, unless its ticket is finished",
                       "restricts it under the new gate", "Keep the commit gate", "Commit locally only, push after acceptance",
                       "Label every early commit on a working branch", "Trust passes across sessions by commit",
                       "amends ADR 0006's commit rule and ADR 0002's statement"):
            with self.subTest(adr="0007", phrase=phrase):
                self.assertIn(phrase, decision)
        for name, phrase in (("0002-session-scoped-review-counts.md", "(Amended by ADR 0007: the restriction now applies"),
                             ("0006-review-state-validity-and-completion.md", "(Amended by ADR 0007: the commit gate moved")):
            with self.subTest(adr=name):
                self.assertIn(phrase, (adr / name).read_text(encoding="utf-8"))

    def test_implemented_work_without_plan_review_state_asks_the_user_first(self):
        # A plan implemented elsewhere, or while review was off, has no plan-review state here; main asks first.
        references = config.ROOT / "skills" / "delegation" / "references"
        expected = {
            references / "review-state.md": (
                "**Implemented before plan review.**",
                "has no plan-review state in this session (no automatic plan-review call and no recorded user decision",
                "in another session, outside Claude, or in this session while review was off",
                "An explicit READY given before the flow reached plan review is not plan-review state",
                "without treating it as a pass",
                "plan review first: an automatic call of the flow covering the whole plan",
                "recorded as a waiver of the missing READY for the implemented claims",
                "Main dispatches neither call until the user answers",
                "Claims of the plan not yet implemented still get plan review before they are implemented",
                "follows the rules above, and main does not ask again",
                "Implemented before plan review below comes first",
                "For a plan with an implemented claim, Implemented before plan review comes first",
                "main names it",
                "a REVISE then follows [plan review](plan-review.md) steps 4 and 5",
                "changes needed in implemented claims are fixes that go through code review",
                "with its scope, visible in the report and in any active handoff",
                "When plan-review state cannot be established, Unknown state applies",
                "work overlapping a stopped plan keeps the Overlap rule",
            ),
            # Delegation dedupe ticket 02: the other places point to Implemented before plan review, pinned above.
            references / "plan-review.md": ("In auto, implemented work is handled before any call as [review state](review-state.md)'s Implemented before plan review describes",),
            references / "preview.md": ("a Plan with implemented Claims for which main will first ask as [review state](review-state.md)'s Implemented before plan review describes",),
            config.ROOT / "skills" / "delegation" / "SKILL.md": (
                "in auto, implemented work first follows [review state](references/review-state.md)'s Implemented before plan review",),
        }
        for path, phrases in expected.items():
            text = path.read_text(encoding="utf-8")
            for phrase in phrases:
                with self.subTest(path=path.name, phrase=phrase):
                    self.assertIn(phrase, text)

    def test_rules_whose_pairings_moved_to_newer_phrases_stay_stated(self):
        # README_RULES and GLOSSARY_RULES now pair these entries with their 0.14.0 rules; the earlier rules still hold.
        references = config.ROOT / "skills" / "delegation" / "references"
        english = dict(self.readme_rule_bullets((config.ROOT / "docs" / "reference.md").read_text(encoding="utf-8"),
                                                "## Automatic review", "### Stop threshold"))
        chinese = dict(self.readme_rule_bullets((config.ROOT / "docs" / "reference.zh-TW.md").read_text(encoding="utf-8"),
                                                "## 自動審查", "### 停止門檻"))
        entries = self.glossary_entries((config.ROOT / "CONTEXT.md").read_text(encoding="utf-8"))
        for place, text, phrase in (
                # Delegation dedupe ticket 02: code review points to What an explicit call runs.
                ("code-review.md", (references / "code-review.md").read_text(encoding="utf-8"),
                 "An explicit user request for code review runs as [review state](review-state.md)'s What an explicit call runs describes"),
                ("review-state.md", (references / "review-state.md").read_text(encoding="utf-8"),
                 "An explicit call runs only the requested step"),
                ("plan-review.md", (references / "plan-review.md").read_text(encoding="utf-8"),
                 "a plan proposed in conversation and approved by the user"),
                ("review-state.md handoff", (references / "review-state.md").read_text(encoding="utf-8"),
                 "an unresolved verdict that an active handoff records for a spec's plan"),
                ("README Plan-mode", english["Plan-mode and conversation plans"], "another session cannot see them"),
                ("README plan mode", chinese["plan mode 與對話中的計畫"], "其他 session 看不到"),
                ("glossary Plan", entries["Plan"], "a document lacking scope or acceptance is not yet a Plan"),
                ("glossary Explicit request", entries["Explicit request"], "runs only what was requested")):
            with self.subTest(place=place):
                self.assertIn(phrase, text)

    def test_per_claim_bound_is_described_as_one_uninterrupted_attempt(self):
        # Configurable Stop threshold C2: the bound is K(K+1), and its K = 2 example is 6.
        # The per-claim bound holds only while nothing reopens the claim; it must never read as a total.
        readme = (config.ROOT / "README.md").read_text(encoding="utf-8")
        readme_zh = (config.ROOT / "README.zh-TW.md").read_text(encoding="utf-8")
        # The README keeps a Cost summary; the full Cost bullet is in the reference, whose Delegation preview section no
        # longer restates the preview's bound (delegation dedupe 04).
        reference = (config.ROOT / "docs" / "reference.md").read_text(encoding="utf-8")
        reference_zh = (config.ROOT / "docs" / "reference.zh-TW.md").read_text(encoding="utf-8")
        sources = {
            "preview.md": ((config.ROOT / "skills" / "delegation" / "references" / "preview.md")
                           .read_text(encoding="utf-8"), "K(K+1)", "uninterrupted", r"[.;:] "),
            "README cost": (readme.split("- **Cost:**", 1)[1].split("\n", 1)[0], "K(K+1)", "uninterrupted", r"[.;:] "),
            "reference cost": (reference.split("- **Cost:**", 1)[1].split("\n", 1)[0], "K(K+1)", "uninterrupted",
                               r"[.;:] "),
            "README.zh-TW cost": (readme_zh.split("- **成本：**", 1)[1].split("\n", 1)[0], "K(K+1)", "不中斷", "[。；：]"),
            "reference.zh-TW cost": (reference_zh.split("- **成本：**", 1)[1].split("\n", 1)[0], "K(K+1)", "不中斷",
                                     "[。；：]"),
        }
        # The bound may also be written as the numeral 6 ("6 calls", 「6 次」), but not as part of "6N".
        numeral = re.compile(r"(?<![0-9A-Za-z])[6６]\s*(?:calls?|automatic|次)")
        for name, (text, figure, qualifier, stop) in sources.items():
            sentences = [clause for clause in re.split(stop, text) if figure in clause or numeral.search(clause)]
            with self.subTest(source=name):
                self.assertTrue(sentences)
                for sentence in sentences:
                    self.assertIn(qualifier, sentence)
        # Every place that states the bound also says what adds to it.
        for name in ("preview.md", "README cost", "reference cost"):
            with self.subTest(adds=name):
                self.assertIn("reopened", sources[name][0])
        for name in ("README.zh-TW cost", "reference.zh-TW cost"):
            with self.subTest(adds=name):
                self.assertIn("重新打開", sources[name][0])

    # Each README bullet maps English label -> (Traditional Chinese label, English phrase, Chinese phrase,
    # procedure file, procedure phrase); every bold-label bullet of the two lists must have an entry.
    # Delegation dedupe 04: the reference now explains each rule and links to its owner, so each phrase is the
    # reference's explanation of the rule the procedure phrase states.
    README_RULES = {
        "Unplanned work": ("沒有計畫的工作", "first needs a written plan", "須先寫出計畫",
                           "plan-review.md", "must not start without one"),
        # Retained passes ticket 01 (Acceptance items 1, 2, 3 and 17): per-Claim timing and dependent Claims.
        "Per-claim timing": ("依 claim 審查的時機", "each claim is reviewed and verified as soon as it is implemented and committed",
                             "一實作完成並 commit", "review-state.md",
                             "once that claim is implemented and committed, not once the whole plan is implemented"),
        "Dependent claims": ("相依的 claim", "waits until that claim has passed",
                             "要等那個 claim 通過才開始", "review-state.md",
                             "starts only after that claim has a valid APPROVED and a valid CONFIRMED"),
        # Retained passes ticket 02 (Acceptance items 4, 5, 15 and 17): fixed passes in auto.
        "Fixed passes": ("固定的通過", "a claim that has passed is not reopened by another claim's change", "已通過的 claim 不會因另一個 claim 的改動而重新打開", "review-state.md",
                         "are a judgement of the commit they judged and stay fixed"),
        "Budget": ("次數上限", "each step stops after as many consecutive automatic calls without a pass as the", "每個步驟連續沒通過的自動呼叫達到",
                   "plan-review.md", "Count consecutive automatic calls without a pass"),
        "Re-review during implementation": ("施工中的重審", "a plan is reviewed again when what you agreed to changes",
                                            "才會重審計畫", "plan-review.md", "a material deviation stops dependent work"),
        # Completion criteria ticket 01 (Acceptance items 1, 3 and 8): what holds completion and the Follow-up record
        # replace "blocking ones (correctness, security, data loss, regression, deviation from the plan)".
        "Findings": ("問題分級", "every other finding is recorded for later",
                     "其他問題都記下來留待之後", "code-review.md",
                     "Non-blocking findings do not hold completion. Record them in the work's Follow-up record"),
        "Follow-up record": ("後續紀錄", "its next step is always your decision whether to start a later plan",
                             "下一步永遠是由你決定要不要開始之後的計畫", "review-state.md",
                             "its next step is always the user's decision whether to start a later plan"),
        "Not passed": ("未通過", "a claim without APPROVED is unreviewed", "不進入預設 branch、不 release、不回報完成",
                       "code-review.md", "do not land it on the default branch, release it or report it complete"),
        "Authority": ("授權", "a pass grants no new authority", "通過不代表新的授權",
                      "plan-review.md", "READY grants no new authority"),
        "Explicit requests": ("明確要求", "are not counted and never reset a step's count", "不計入次數",
                              "review-state.md", "Explicit calls are outside the count."),
        "After a stop": ("停下之後", "clears the stop but leaves its count", "停止狀態解除，但次數不變",
                         "review-state.md", "clears the stop and leaves the count unchanged"),
        "Asking for a review": ("要求審查時", "main states which before dispatching", "主 Agent 派出前會先說明是哪一種",
                                "review-state.md", "State the classification before dispatching"),
        "Implemented before plan review": ("實作完才做計畫審查",
                                           "makes main ask before any review whether to run plan review first",
                                           "主 Agent 會在任何審查前先問你", "review-state.md", "main asks before any call"),
        "Retries": ("重試", "including a generic retry after a temporary failure", "包括暫時失敗後的一般重試",
                    "review-state.md", "including a generic retry after a temporary failure"),
        "Lost state": ("狀態不明", "it treats the step as stopped and asks you", "主 Agent 會視為已停下並問你",
                       "review-state.md", "treat the step as stopped and ask the user"),
        # Retained passes ticket 05 (Acceptance items 11, 12, 14 and 17): the dispatch record in auto.
        "Dispatch record": ("派工紀錄", "one record per plan at `.feather/dispatch/<name>.md`",
                            "放在 `.feather/dispatch/<name>.md` 的紀錄", "review-state.md",
                            "In auto, main keeps one dispatch record for each plan of plan-driven work, at "
                            "`.feather/dispatch/<name>.md` in the project"),
        "Cost": ("成本", "a claim makes at most K(K+1)", "每個 claim 最多 K(K+1) 次",
                 "preview.md", "a Claim makes at most K(K+1) automatic calls"),
        "Independence": ("獨立性", "each review runs in a fresh context", "每次審查都在新的 context",
                         "plan-review.md", "in fresh native context"),
        # Claims at implementation ticket 01: the three named-Plan cases replace "A spec, or some of its tickets".
        "A spec": ("一份 spec", "main first asks whether you mean the spec as it stands or its tickets",
                   "主 Agent 會先問你要實作 spec 本身還是它的 ticket", "plan-review.md",
                   "main first asks the user whether to implement the spec as it stands or its tickets"),
        "Tickets of a spec, all or some": ("一份 spec 的 ticket（全部或部分）", "each unfinished ticket is one claim",
                                           "每張未完成的 ticket 是一個 claim", "plan-review.md",
                                           "each unfinished ticket in the named scope is one claim"),
        "A single ticket": ("單一 ticket", "is the plan and its one claim", "就是計畫，也是它唯一的 claim",
                            "plan-review.md", "A single named ticket is the plan and its one claim"),
        "A ticket that belongs to no spec": ("不屬於任何 spec 的 ticket", "is its own plan", "自成一份計畫",
                                             "plan-review.md", "A ticket that belongs to no spec is its own plan"),
        "Example": ("例子", "makes one plan with three claims", "是一份有三個 claim 的計畫",
                    "plan-review.md", "The plan is what the user names"),
        # Claims at implementation ticket 02: the spec as a checklist for plan review over tickets, and citations.
        "The spec as a checklist": ("spec 作為檢查清單", "plan review uses the spec as a checklist rather than as part of the plan",
                                    "計畫審查把 spec 當作檢查清單，而不是計畫的一部分", "plan-review.md",
                                    "It uses the spec only as a checklist for what the tickets must carry"),
        "Citations": ("引用", "is not a citation", "`Spec:` 行不算引用", "plan-review.md",
                      "a `Spec:` line, a parent reference or a shared directory is not a citation"),
        "Checklist limits": ("檢查清單的限制", "the checklist runs at plan review", "檢查清單在計畫審查時執行",
                             "review-state.md", "no other part of a spec is supplied"),
        # Claims at implementation ticket 03: what a claim's reviews and implementation read.
        "What a review reads": ("審查讀什麼", "read the same reading set", "讀同一組閱讀範圍",
                                "review-state.md", "A claim's reading set is what its implementation and every review of it read"),
        "Already covered": ("已涵蓋", "that plan continues with its count, verdicts and blockers", "就沿用該計畫，保留它的次數、結論與阻擋事項",
                            "plan-review.md", "otherwise that plan continues with no new plan review"),
        # Remove-restatements ticket 01 (item 8): Overlap no longer restates it; Next automatic call owns it.
        "Partial overlap": ("部分重疊", "so overlapping work cannot escape a stop", "所以重疊的工作無法繞過停止",
                            "review-state.md", "and for work that inherits an overlapping plan's count and stop"),
        "Validity": ("有效範圍", "a pass holds only for what it judged", "通過只對它審過的內容有效",
                     "review-state.md", "A pass covers the work identity, its acceptance and the reviewed content"),
        "Commit": ("Commit 條件", "still wait for the passes or your accept-and-land decision", "仍要等審查通過或你決定接受並合併",
                   "review-state.md", "only with a valid APPROVED and a valid CONFIRMED"),
        "Release checks": ("事後檢查", "main checks and reports it after the operation", "在操作後檢查並回報",
                           "review-state.md", "checks and reports it after the operation"),
        # Completion criteria ticket 02 (Acceptance items 4, 5 and 8): serial reviews and the final check.
        "Serial reviews": ("審查依序進行", "reviews and implementation therefore take turns",
                           "審查與實作輪流進行", "review-state.md",
                           "main does not change the working tree it judges"),
        "Final check": ("最終檢查", "It is not a review step and adds no verdict",
                        "它不是審查步驟，也不產生結論", "review-state.md",
                        "it is not a counted step and adds no verdict"),
        # Kept-results ticket 01 (docs/specs/kept-results.md, Requirement 7).
        "Not repeating a passed step": ("不重跑已通過的步驟", "Only your answer that expressly chooses not to repeat that step "
                                        "counts", "只有你的回答明確選擇不重跑那個步驟才算數", "no-repeat.md",
                                        "that expressly chooses not to repeat that step makes the decision"),
        "Your decisions": ("你的決定", "re-review, deferral, cancellation, changed acceptance, waiver or accept and land",
                           "重審、延後、取消、修改驗收、豁免或接受並合併",
                           "review-state.md", "re-review, deferral, cancellation, changed acceptance, waiver or accept and land"),
        # Completion criteria ticket 03 (Acceptance items 6 and 8): one accept-and-land decision at the end of the plan.
        "Accept and land at the end": ("最後一次決定接受並合併", "main asks for accept-and-land decisions once", "主 Agent 只問你一次",
                                       "review-state.md", "Main asks for the decision once, after every claim of the plan "
                                       "has finished its reviews"),
        "Ticket status": ("Ticket 狀態", "main sets a claim's ticket to the done value your tracker convention defines", "主 Agent 會把它的 ticket 設成你的 tracker 慣例定義",
                          "review-state.md", "with a note naming the version or commit"),
        # Delegation rule conflicts ticket 01 (O1): counts never carry over into a new or resumed session, while a
        # conversation continued with resume or continue keeps them.
        "Resumed session": ("恢復的 session", "Counts never carry over into a new or resumed session",
                            "次數絕不會帶到新的或恢復的 session",
                            "review-state.md", "reviews an unfinished plan again before implementing it"),
        "Nothing left": ("沒有剩餘工作", "nothing is left to implement", "沒有剩下要實作",
                         "plan-review.md", "report that nothing is left to implement"),
        "Finding the tickets": ("辨識 ticket", "an empty result does not count as none", "搜不到不代表沒有",
                                "plan-review.md", "an empty result is not evidence that none exist"),
        "Telling main where tickets live": ("告訴主 Agent ticket 放在哪裡", "add a line to your project's CLAUDE.md or AGENTS.md",
                                            "在專案的 CLAUDE.md 或 AGENTS.md", "plan-review.md",
                                            "Look first at the project's instructions"),
        "Disagreement": ("不一致", "a mismatch is a blocker for you to settle", "不一致會列為阻擋事項",
                         "plan-review.md", "report a mismatch as a blocker for the user to settle"),
        "Claim changes": ("修改 claim", "unless you authorise it", "除非你授權",
                          "review-state.md", "only after the user authorises it"),
        # Claims at implementation ticket 05 (Acceptance items 7 and 11): the deviation scope and spec-update rules.
        "Deviations in tickets": ("ticket 的偏離", "the review covers the tickets the change touches",
                                  "審查涵蓋變動觸及的 ticket", "review-state.md",
                                  "covers the changed tickets and the tickets they block"),
        "Spec updates": ("更新 spec", "main updates the spec with your authorisation",
                         "主 Agent 會在你授權後更新 spec", "review-state.md",
                         "main updates the spec with the user's authorisation"),
        # Claims at implementation ticket 04 (Acceptance items 5 and 11): the drafting rule.
        "Drafting a spec": ("草擬 spec", "it lists no claims and cuts none unless you ask", "除非你要求，不會在裡面列出 claim",
                            "plan-review.md", "When main drafts a spec for the user, it lists no claims and cuts none "
                            "unless the user asks."),
        "Not yet a plan": ("還不算計畫", "is not yet a plan", "主 Agent 會先補齊",
                           "plan-review.md", "A document without scope or acceptance is not yet a plan"),
        "Plan-mode and conversation plans": ("plan mode 與對話中的計畫",
                                             "only from its original text, an available record or a version you confirm",
                                             "依它的原文、現有紀錄或你確認過的版本", "plan-review.md",
                                             "is identified only from its original text, an available record or a version the user confirms"),
        "Where files live": ("檔案位置", "cc-feather does not decide where specs live", "不由 cc-feather 決定",
                             "plan-review.md", "Where specs live and whether tickets are committed are the project's choice"),
    }

    # Glossary term -> (phrase in its CONTEXT.md entry, procedure file, procedure phrase).
    GLOSSARY_RULES = {
        # Claims at implementation ticket 01 (Acceptance item 9): the Plan entry states the named-Plan cases.
        "Plan": ("named tickets of a spec, all or some, form one Plan with each unfinished ticket as one Claim",
                 "plan-review.md", "each unfinished ticket in the named scope is one claim"),
        "Claim": ("One independently verifiable outcome with its own acceptance",
                  "plan-review.md", "each an independently verifiable outcome with its own acceptance"),
        "Unplanned work": ("must first become Plan-driven work", "plan-review.md", "must not start without one"),
        "Explicit request": ("it clears the stop without resetting the count",
                             "review-state.md", "clears the stop and leaves the count unchanged"),
        "Code review": ("answered APPROVED, CHANGES_REQUESTED or INCONCLUSIVE",
                        "code-review.md", "its APPROVED, CHANGES_REQUESTED or INCONCLUSIVE report"),
        "Unreviewed claim": ("stopped at its Stop threshold without APPROVED",
                             "code-review.md", "When the count reaches the Stop threshold in effect without APPROVED"),
        "Unverified claim": ("no currently valid CONFIRMED", "outcome-verification.md", "report the claim as unverified"),
        "Delegation preview": ("the dispatch basis only in the session that made it",
                               "preview.md", "only in the session that made it"),
    }

    readme_rule_bullets = staticmethod(feather_support.readme_rule_bullets)

    glossary_entries = staticmethod(feather_support.glossary_entries)

    # Repo trust split ticket 01 (Acceptance 8): the reference's Repository safety bullets summarised the deleted
    # reference, so their six mappings are gone and the subsection is not parsed as rule bullets. Ticket 03 (Acceptance
    # 16) rewrote it as paragraphs and an unlabelled list of residual risks, with no labelled rule bullet to map, so it
    # stays excluded; tests/test_feather_repo_trust_docs.py pins it.
    REPOSITORY_SAFETY_HEADINGS = {"reference.md": "\n### Repository safety\n", "reference.zh-TW.md": "\n### 儲存庫安全\n"}

    def rule_bullets_outside_repository_safety(self, name, start, end):
        text = (config.ROOT / "docs" / name).read_text(encoding="utf-8").replace("\r\n", "\n")
        heading = self.REPOSITORY_SAFETY_HEADINGS[name]
        if heading in text:
            before, after = text.split(heading, 1)
            text = before + ("\n### " + after.split("\n### ", 1)[1] if "\n### " in after else "\n")
        return self.readme_rule_bullets(text, start, end)

    def test_readme_review_rules_match_the_procedures_in_both_languages(self):
        references = config.ROOT / "skills" / "delegation" / "references"
        english_bullets = self.rule_bullets_outside_repository_safety("reference.md", "## Automatic review",
                                                                      "### Stop threshold")
        chinese_bullets = self.rule_bullets_outside_repository_safety("reference.zh-TW.md", "## 自動審查", "### 停止門檻")
        english, chinese = dict(english_bullets), dict(chinese_bullets)
        self.assertEqual(len(english), len(english_bullets), "English rule bullet labels must be unique")
        self.assertEqual(len(chinese), len(chinese_bullets), "Traditional Chinese rule bullet labels must be unique")
        self.assertEqual(set(english), set(self.README_RULES), "every English rule bullet needs exactly one mapping")
        self.assertEqual(set(chinese), {entry[0] for entry in self.README_RULES.values()},
                         "every Traditional Chinese rule bullet must pair with an English one")
        for label, (zh_label, en_phrase, zh_phrase, procedure, rule) in self.README_RULES.items():
            with self.subTest(label=label):
                self.assertIn(en_phrase, english[label])
                self.assertIn(zh_phrase, chinese[zh_label])
                self.assertIn(rule, (references / procedure).read_text(encoding="utf-8"))

    def test_glossary_entries_match_the_procedures(self):
        references = config.ROOT / "skills" / "delegation" / "references"
        entries = self.glossary_entries((config.ROOT / "CONTEXT.md").read_text(encoding="utf-8"))
        for term, (definition, procedure, rule) in self.GLOSSARY_RULES.items():
            with self.subTest(term=term):
                self.assertIn(term, entries)
                self.assertIn(definition, entries[term])
                self.assertIn(rule, (references / procedure).read_text(encoding="utf-8"))

    # Delegation preview: an explicit command whose rules sit beside the delegation procedures.

    def test_delegation_preview_is_an_explicit_command_listed_in_the_manifest(self):
        manifest = json.loads((config.ROOT / ".claude-plugin" / "plugin.json").read_text(encoding="utf-8"))
        self.assertIn("./skills/delegation-preview", manifest["skills"])
        command = (config.ROOT / "skills" / "delegation-preview" / "SKILL.md").read_text(encoding="utf-8")
        frontmatter = command.split("---")[1]
        self.assertIn("name: delegation-preview", frontmatter)
        self.assertIn("disable-model-invocation: true", frontmatter)
        self.assertIn("argument-hint:", frontmatter)
        self.assertIn("(../delegation/references/preview.md)", command)

    def test_delegation_skill_never_offers_a_preview(self):
        text = (config.ROOT / "skills" / "delegation" / "SKILL.md").read_text(encoding="utf-8")
        self.assertNotIn("preview", text.lower())
        # Split-test-guards ticket 02 (Acceptance 02.1): every delegation rule file and entry point is scanned; only the
        # delegation preview command and procedure, and the setup and model tools' own preview-and-apply steps, which
        # are not the delegation preview, use the word.
        lowered = {path: other.lower() for path, other in feather_support.rule_scope_texts().items()}
        named = {"skills/delegation/references/preview.md": (13, "owner: the preview procedure"),
                 "skills/delegation-preview/SKILL.md": (10, "owner: the preview command"),
                 "skills/model/SKILL.md": (2, "its tool's preview-and-apply step"),
                 "skills/setup/SKILL.md": (8, "its tool's preview-and-apply step"),
                 "skills/setup/references/auto-review.md": (1, "its tool's preview-and-apply step"),
                 "skills/setup/references/related-tests.md": (1, "its tool's preview-and-apply step"),
                 "skills/setup/references/stop-threshold.md": (1, "its tool's preview-and-apply step")}
        self.assertEqual(feather_support.scope_violations(lowered, "preview", exceptions={
            path: feather_support.ScopeException(count, reason) for path, (count, reason) in named.items()}), [])

    def test_delegation_preview_is_read_only_and_reuses_dispatch_rules(self):
        text = (config.ROOT / "skills" / "delegation" / "references" / "preview.md").read_text(encoding="utf-8")
        for phrase in ("(../SKILL.md)", "(../../model/SKILL.md)", "(plan-review.md)",
                       "dispatches no child", "starts no review", "writes no file",
                       "listed once", "is not applied",
                       "A session choice takes precedence over the saved mode"):
            with self.subTest(phrase=phrase):
                self.assertIn(phrase, text)

    # DX7: a state from before created_guidance cannot claim the instruction file it leaves empty.

    def test_remove_keeps_and_reports_a_file_a_pre_flag_state_leaves_empty(self):
        guidance = self.project / "CLAUDE.md"
        self.apply("install", "project", "--component", "both")
        state_path = self.project / ".claude" / "cc-feather" / "state.json"
        state = self.saved_state()
        del state["created_guidance"]
        state_path.write_bytes(config.canonical(state) + b"\n")
        result = self.apply("remove", "project", "--component", "both")
        self.assertEqual(guidance.read_bytes(), b"")
        self.assertIn(f"{guidance} is now empty; setup did not record creating it, so it was kept", result["warnings"])

    # DX8: check and show name the role files install or update would write.

    def test_check_reports_the_role_paths_install_or_update_would_write(self):
        agents = self.project / ".claude" / "agents"
        self.other_agent("---\nname: scout\n---\nMine\n", "scout.md")
        self.other_agent("---\nname: Explore\n---\nMine\n", "explorer.md")
        prefixed = {role: str(agents / f"{config._role_name(role, config.ROLE_PREFIX)}.md")
                    for role in config.ROLES if role != "Explore"}
        shown = self.call("check")[1]
        self.assertEqual((shown["pending_role_prefix"], shown["pending_external_roles"]),
                         (config.ROLE_PREFIX, ["Explore"]), shown)
        self.assertEqual(shown["paths"]["agents"], prefixed)
        self.apply("install")
        self.assertEqual(self.call("show")[1]["paths"]["agents"], prefixed)
        # An unprefixed installation that another agent's name now moves to the prefix.
        self.use_case("later-conflict")
        agents = self.project / ".claude" / "agents"
        self.apply("install")
        self.other_agent("---\nname: analyst\n---\nMine\n", "analyst.md")
        shown = self.call("check")[1]
        self.assertEqual((shown["pending_role_prefix"], shown["pending_external_roles"]), (config.ROLE_PREFIX, None))
        self.assertEqual(shown["paths"]["agents"], {role: str(agents / f"{config._role_name(role, config.ROLE_PREFIX)}.md")
                                                    for role in config.ROLES})

    # DX10: a configuration directory that is a file stops at preview, not part-way through apply.

    def test_configuration_directory_that_is_a_file_is_refused_at_preview(self):
        dot_claude = self.project / ".claude"
        dot_claude.write_bytes(b"not a directory")
        before = self.files()
        for command in (("install", "project"), ("install", "project", "--component", "handoff"), ("check", "project")):
            with self.subTest(command=command):
                code, result = self.call(*command)
                self.assertEqual(code, 2, result)
                self.assertIn(f"{dot_claude} exists and is not a directory", result["error"])
        self.home = self.root / "claude-home-file"
        self.home.write_bytes(b"not a directory")
        before[self.home] = b"not a directory"
        code, result = self.call("install", "user")
        self.assertEqual(code, 2, result)
        try:
            os.path.realpath(self.home, strict=True)
        except OSError:
            # A volume without strict realpath refuses this home earlier, while resolving it.
            pass
        else:
            self.assertIn(f"{self.home} exists and is not a directory", result["error"])
        self.assertEqual(before, self.files())


    def test_claude_home_that_is_a_file_is_refused_on_every_volume(self):
        self.home = self.root / "claude-home-file"
        self.home.write_bytes(b"not a directory")
        before = self.files()
        with mock.patch("os.path.realpath", side_effect=OSError(None, "invalid", None, 1)):
            code, result = self.call("install", "user")
        self.assertEqual(code, 2, result)
        self.assertIn(f"{self.home} exists and is not a directory", result["error"])
        self.assertEqual(before, self.files())

    def test_claude_home_below_a_file_names_the_file(self):
        parent = self.root / "claude-home-file"
        parent.write_bytes(b"not a directory")
        self.home = parent / "sub"
        before = self.files()
        code, result = self.call("install", "user")
        self.assertEqual(code, 2, result)
        self.assertIn(f"{parent} exists and is not a directory", result["error"])
        self.assertEqual(before, self.files())


class SavedStopThresholdTests(unittest.TestCase):
    """Configurable Stop threshold C1: the configuration tool saves, states, shows, keeps and removes K per scope."""

    setUp = FeatherConfigTests.setUp
    call = FeatherConfigTests.call
    apply = FeatherConfigTests.apply
    files = FeatherConfigTests.files
    replace_delegation_block = FeatherConfigTests.replace_delegation_block

    USER_LINE = "The Stop threshold for automatic review is {k}."
    PROJECT_LINE = "The Stop threshold in this project is {k}; this overrides broader Feather guidance."

    def line(self, scope, k):
        return (self.PROJECT_LINE if scope == "project" else self.USER_LINE).format(k=k)

    def guidance(self, scope):
        return self.project / "CLAUDE.md" if scope == "project" else self.home / "CLAUDE.md"

    def state_path(self, scope):
        base = self.project / ".claude" if scope == "project" else self.home
        return base / "cc-feather" / "state.json"

    def record(self, scope):
        return json.loads(self.state_path(scope).read_bytes())["components"]["delegation"]

    def block(self, scope):
        return config._block_parts(self.guidance(scope).read_text(encoding="utf-8"))[1]

    def older_template_warnings(self, scope):
        return [w for w in self.call("check", scope)[1]["warnings"] if "older template" in w]

    @staticmethod
    def release_0_19_0_block(mode, scope):
        """The delegation block 0.19.0 renders without a role prefix, rebuilt from the templates."""
        template = (config.ROOT / "templates" / "CLAUDE.md").read_text(encoding="utf-8").replace("\r\n", "\n")
        auto = (config.ROOT / "templates" / "review-auto.md").read_text(encoding="utf-8").replace("\r\n", "\n").strip()
        if mode == "auto":
            middle = auto + "\n\n"
        else:
            middle = ("Automatic plan review is off in this project; this overrides broader Feather guidance.\n\n"
                      if scope == "project" else "")
        return template.replace("{{auto_review}}", middle).replace("{{role_names}}", "").rstrip("\n")

    def test_review_saves_shows_and_removes_the_stop_threshold_in_each_scope(self):
        for scope in ("project", "user"):
            with self.subTest(scope=scope):
                self.apply("install", scope, "--review-mode", "auto")
                guidance_before = self.guidance(scope).read_bytes()
                state_before = self.state_path(scope).read_bytes()
                shown = self.call("show", scope)[1]
                self.assertEqual((shown["stop_threshold"], shown["stop_threshold_set"]), (2, False))
                code, preview = self.call("review", scope, "--stop-threshold", "4")
                self.assertEqual(code, 0, preview)
                self.assertEqual((preview["stop_threshold"], preview["stop_threshold_set"]), (4, True))
                self.assertEqual(self.guidance(scope).read_bytes(), guidance_before)
                self.apply("review", scope, "--stop-threshold", "4")
                self.assertEqual(self.record(scope)["stop_threshold"], 4)
                self.assertEqual(self.record(scope)["review_mode"], "auto")
                self.assertEqual(self.block(scope).count(self.line(scope, 4)), 1)
                for command in ("show", "check"):
                    code, shown = self.call(command, scope)
                    self.assertEqual((code, shown["status"]), (0, "ok"), shown)
                    self.assertEqual((shown["stop_threshold"], shown["stop_threshold_set"]), (4, True))
                self.assertEqual(self.older_template_warnings(scope), [])
                self.apply("review", scope, "--stop-threshold", "10")
                self.assertEqual(self.record(scope)["stop_threshold"], 10)
                self.assertNotIn(self.line(scope, 4), self.block(scope))
                self.assertEqual(self.block(scope).count(self.line(scope, 10)), 1)
                self.apply("review", scope, "--stop-threshold", "default")
                self.assertNotIn("stop_threshold", self.record(scope))
                self.assertEqual(self.guidance(scope).read_bytes(), guidance_before)
                self.assertEqual(self.state_path(scope).read_bytes(), state_before)
                shown = self.call("show", scope)[1]
                self.assertEqual((shown["stop_threshold"], shown["stop_threshold_set"]), (2, False))
                # Setting it back to default where none is set changes nothing.
                code, preview = self.call("review", scope, "--stop-threshold", "default")
                self.assertEqual((code, preview["changes"]), (0, []), preview)

    def test_the_sentence_is_separate_from_the_review_paragraph_in_both_modes(self):
        auto = (config.ROOT / "templates" / "review-auto.md").read_text(encoding="utf-8").replace("\r\n", "\n").strip()
        for scope in ("project", "user"):
            for mode in ("auto", "off"):
                with self.subTest(scope=scope, mode=mode):
                    self.apply("install", scope, "--review-mode", mode)
                    self.apply("review", scope, "--stop-threshold", "3")
                    block = self.block(scope).replace("\r\n", "\n")
                    paragraphs = block.split("\n\n")
                    self.assertIn(self.line(scope, 3), paragraphs)
                    self.assertEqual(auto in paragraphs, mode == "auto")
                    self.assertEqual(config.PROJECT_REVIEW_OFF in paragraphs, mode == "off" and scope == "project")
                    # The sentence follows the review paragraph or the off line, never inside it.
                    expected = self.release_0_19_0_block(mode, scope).replace(
                        config.END, self.line(scope, 3) + "\n\n" + config.END)
                    self.assertEqual(block, expected)
                    self.assertEqual(self.older_template_warnings(scope), [])
                    self.apply("remove", scope)

    def test_guidance_without_a_stop_threshold_is_byte_identical_to_0_19_0(self):
        for scope in ("project", "user"):
            for mode in ("auto", "off"):
                with self.subTest(scope=scope, mode=mode):
                    self.apply("install", scope, "--review-mode", mode)
                    self.assertEqual(self.block(scope), self.release_0_19_0_block(mode, scope))
                    before = self.guidance(scope).read_bytes()
                    self.assertNotIn("stop_threshold", self.record(scope))
                    self.apply("review", scope, "--stop-threshold", "7")
                    self.apply("review", scope, "--stop-threshold", "default")
                    self.assertEqual(self.guidance(scope).read_bytes(), before)
                    self.assertEqual(self.older_template_warnings(scope), [])
                    self.apply("remove", scope)

    def test_review_combines_both_settings_in_one_plan_and_needs_one(self):
        self.apply("install", "project", "--review-mode", "off")
        before = self.files()
        code, error = self.call("review", "project")
        self.assertEqual(code, 2, error)
        self.assertIn("review requires --review-mode", error["error"])
        self.assertIn("--stop-threshold", error["error"])
        self.assertEqual(self.files(), before)
        self.apply("review", "project", "--review-mode", "auto", "--stop-threshold", "5")
        self.assertEqual((self.record("project")["review_mode"], self.record("project")["stop_threshold"]), ("auto", 5))
        self.assertEqual(self.block("project").replace("\r\n", "\n"), self.release_0_19_0_block("auto", "project").replace(
            config.END, self.line("project", 5) + "\n\n" + config.END))
        self.apply("review", "project", "--review-mode", "off", "--stop-threshold", "default")
        self.assertEqual(self.block("project"), self.release_0_19_0_block("off", "project"))
        self.assertNotIn("stop_threshold", self.record("project"))

    def test_invalid_values_commands_and_scopes_are_refused_before_writing(self):
        self.apply("install", "project", "--review-mode", "auto")
        before = self.files()
        for value in ("1", "0", "11", "-2", "-3", "2.5", "3.0", "three", "", " 3", "+3", "1e1", "auto"):
            with self.subTest(value=value):
                code, error = self.call("review", "project", "--stop-threshold", value)
                self.assertEqual((code, error["status"]), (2, "error"), error)
                self.assertIn("--stop-threshold", error["error"])
                self.assertEqual(self.files(), before)
        for command, extra in (("install", ("--component", "handoff")), ("update", ()), ("remove", ()),
                               ("model", ("--set", "scout.model=sonnet")), ("check", ()), ("show", ()),
                               ("session", ())):
            with self.subTest(command=command):
                code, error = self.call(command, "project", *extra, "--stop-threshold", "4")
                self.assertEqual((code, error["status"]), (2, "error"), error)
                self.assertIn("--stop-threshold", error["error"])
                self.assertEqual(self.files(), before)
        code, error = self.call("review", "project", "--component", "handoff", "--stop-threshold", "4")
        self.assertEqual(code, 2, error)
        self.assertEqual(self.files(), before)
        # Delegation absent from the scope: nothing installed there, or only the handoff component.
        code, error = self.call("review", "user", "--stop-threshold", "4")
        self.assertEqual(code, 2, error)
        self.assertIn("user delegation component is not installed", error["error"])
        self.apply("install", "user", "--component", "handoff")
        before = self.files()
        code, error = self.call("review", "user", "--stop-threshold", "4")
        self.assertEqual(code, 2, error)
        self.assertIn("user delegation component is not installed", error["error"])
        self.assertEqual(self.files(), before)

    def test_a_malformed_saved_stop_threshold_is_refused_on_load(self):
        self.apply("install", "project", "--review-mode", "auto")
        self.apply("review", "project", "--stop-threshold", "3")
        path = self.state_path("project")
        valid = json.loads(path.read_bytes())
        for bad in (True, False, 1, 0, 11, -2, 3.0, "3", None, [3]):
            with self.subTest(bad=bad):
                state = json.loads(json.dumps(valid))
                state["components"]["delegation"]["stop_threshold"] = bad
                path.write_bytes(config.canonical(state) + b"\n")
                before = self.files()
                for command, extra in (("check", ()), ("show", ()), ("session", ()),
                                       ("review", ("--stop-threshold", "4")), ("update", ())):
                    code, error = self.call(command, "project", *extra)
                    self.assertEqual((code, error["status"]), (2, "error"), (command, error))
                    self.assertIn("invalid saved stop threshold", error["error"])
                self.assertEqual(self.files(), before)
        path.write_bytes(config.canonical(valid) + b"\n")
        self.assertEqual(self.call("check")[1]["status"], "ok")

    def test_session_export_is_unchanged_by_a_saved_stop_threshold(self):
        for scope in ("project", "user"):
            with self.subTest(scope=scope):
                self.apply("install", scope, "--review-mode", "auto")
                code, exported = self.call("session", scope)
                self.assertEqual(code, 0, exported)
                self.apply("review", scope, "--stop-threshold", "8")
                self.assertEqual(self.call("session", scope), (0, exported))

    def test_update_model_review_mode_and_handoff_changes_keep_it_and_removal_drops_it(self):
        for scope in ("project", "user"):
            with self.subTest(scope=scope):
                self.apply("install", scope, "--component", "delegation", "--review-mode", "auto")
                self.apply("review", scope, "--stop-threshold", "6")
                steps = (("update", ("--component", "delegation")),
                         ("model", ("--set", "scout.model=sonnet")),
                         ("review", ("--review-mode", "off")),
                         ("update", ("--component", "delegation")),
                         ("review", ("--review-mode", "auto")),
                         ("install", ("--component", "handoff")),
                         ("update", ("--component", "both")),
                         ("remove", ("--component", "handoff")))
                for command, extra in steps:
                    self.apply(command, scope, *extra)
                    self.assertEqual(self.record(scope)["stop_threshold"], 6, (command, extra))
                    self.assertEqual(self.block(scope).count(self.line(scope, 6)), 1, (command, extra))
                    shown = self.call("check", scope)[1]
                    self.assertEqual((shown["status"], shown["stop_threshold"]), ("ok", 6), (command, extra))
                    self.assertEqual(self.older_template_warnings(scope), [], (command, extra))
                self.assertEqual(self.call("show", scope)[1]["choices"]["scout"]["model"], "sonnet")
                self.apply("remove", scope, "--component", "delegation")
                self.assertFalse(self.state_path(scope).exists())
                self.assertNotIn("Stop threshold", self.guidance(scope).read_text(encoding="utf-8")
                                 if self.guidance(scope).exists() else "")
                shown = self.call("show", scope)[1]
                self.assertEqual((shown["stop_threshold"], shown["stop_threshold_set"]), (2, False))
                # Removing delegation alongside handoff removes the saved value too.
                self.apply("install", scope, "--component", "both", "--review-mode", "off")
                self.apply("review", scope, "--stop-threshold", "9")
                self.apply("remove", scope, "--component", "delegation")
                self.assertNotIn("delegation", json.loads(self.state_path(scope).read_bytes())["components"])
                self.assertNotIn("Stop threshold", self.guidance(scope).read_text(encoding="utf-8"))
                self.apply("install", scope, "--component", "delegation")
                self.assertNotIn("stop_threshold", self.record(scope))
                self.apply("remove", scope, "--component", "both")

    def test_a_failed_write_rolls_back_state_and_guidance(self):
        self.apply("install", "project", "--review-mode", "auto")
        self.apply("review", "project", "--stop-threshold", "3")
        guidance, state_path = self.guidance("project"), self.state_path("project")
        for extra in (("--stop-threshold", "5"), ("--stop-threshold", "default"),
                      ("--review-mode", "off", "--stop-threshold", "4")):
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
                self.assertEqual(self.call("show")[1]["stop_threshold"], 3)

    def test_older_template_guidance_needs_setup_update_before_a_stop_threshold(self):
        legacy = ("<!-- cc-feather:begin -->\n# Feather delegation for Claude Code\n\nOlder rules.\n\n"
                  "Automatic plan review mode: {mode}\n\nOlder triggers.\n\n<!-- cc-feather:end -->")
        with mock.patch.object(config, "_policy", lambda mode, prefix="", *, scope="user": legacy.format(mode=mode)):
            self.apply("install", "project", "--review-mode", "off")
        before = self.files()
        for extra in (("--stop-threshold", "4"), ("--review-mode", "auto", "--stop-threshold", "4")):
            with self.subTest(extra=extra):
                code, error = self.call("review", "project", *extra)
                self.assertEqual(code, 2, error)
                self.assertIn("installed guidance is from an older template; run setup update first", error["error"])
                self.assertEqual(self.files(), before)
        # The mode line still switches, and setup update makes the scope editable.
        self.apply("review", "project", "--review-mode", "auto")
        self.apply("update")
        self.apply("review", "project", "--stop-threshold", "4")
        self.assertEqual(self.block("project").count(self.line("project", 4)), 1)

    def test_setup_document_describes_the_saved_stop_threshold(self):
        setup = (config.ROOT / "docs" / "setup.md").read_text(encoding="utf-8")
        section = setup.split("## Stop threshold\n", 1)[1].split("\n## ", 1)[0]
        for sentence in (
                "The Stop threshold is the number of consecutive automatic calls without a pass after which a step of the automatic review flow stops and waits for the user: one integer from 2 to 10 that applies to plan review, code review, outcome verification and Adversarial review alike, 2 by default.",
                "`review --stop-threshold <2–10|default>` saves it in project or user scope, alone or together with `--review-mode`, through the usual preview and `--apply --expected-plan` steps; it needs the delegation component installed in that scope, and `default` removes the saved value.",
                "A project's saved value overrides the user's.",
                "The configuration tool refuses any other value, `--stop-threshold` on another command, and a scope without delegation before it writes anything.",
                "A scope with a saved value states it in one sentence of its managed delegation block, in auto and in off: user scope says the Stop threshold for automatic review is K, and project scope says the Stop threshold in this project is K and that this overrides broader Feather guidance.",
                "That sentence is how main learns a saved value: the procedures read it from the loaded guidance and do not run the configuration tool at each review decision.",
                "A scope without a saved value has no such sentence, so its guidance and state stay byte-identical to what 0.19.0 writes.",
                "Delegation guidance from a template older than the one the tool can edit is not changed: `--stop-threshold` asks for setup update first.",
                "`show` and `check` report `stop_threshold`, which is the saved value or the default 2, and `stop_threshold_set`, which is false when none is saved; session export is unchanged.",
                "Setup update, `model`, switching the review mode and installing or removing the handoff component keep the saved value and its sentence; removing the delegation component removes both.",
                "Like the review mode, the Stop threshold is an agent instruction, not a hook-enforced counter."):
            with self.subTest(sentence=sentence[:40]):
                self.assertIn(sentence, section)


class ClaimsAtImplementationTests(unittest.TestCase):
    """0.23.0 ticket 01 (docs/specs/claims-at-implementation.md, Acceptance items 1, 2, 8 and 9, S2 and S12): Claims are
    decided when the user asks for implementation, by what the user names."""

    REFERENCES = config.ROOT / "skills" / "delegation" / "references"
    ADR = config.ROOT / "docs" / "adr"
    ADR_0012 = "0012-claims-are-decided-by-what-the-user-names.md"

    @classmethod
    def text(cls, path):
        return path.read_text(encoding="utf-8")

    @classmethod
    def named_plan_paragraph(cls):
        # The plan-review paragraph that decides the Plan and its Claims (Implementation Decisions "Where the rules live").
        text = cls.text(cls.REFERENCES / "plan-review.md")
        return next(block for block in text.split("\n\n") if "A plan lists its claims" in block)

    @classmethod
    def reference_section(cls, name):
        # The "Which document is the plan" part of each README, intro and rule bullets.
        text = cls.text(feather_support.REFERENCE_FILES[name])
        start = {"reference.md": "**Which document is the plan.**", "reference.zh-TW.md": "**哪份文件是計畫。**"}[name]
        return start + "\n\n".join(text.split(start, 1)[1].split("\n\n", 2)[:2])

    @classmethod
    def reference_bullets(cls, name):
        text = cls.text(feather_support.REFERENCE_FILES[name])
        start, end = feather_support.REFERENCE_RULE_BOUNDS[name]
        return dict(feather_support.readme_rule_bullets(text, start, end))

    # Acceptance item 1: the three named-Plan cases, the spec-or-tickets question and a spec's own Claims list.
    NAMED_PLAN = (
        "The plan is what the user names when asking for implementation, and its claims are decided then, by what the "
        "user names, in three cases.",
        "A named spec is the plan and one claim, unless it lists its own claims, which then count as listed; a spec's "
        "own claims list counts only when the spec has one.",
        "When the named spec has at least one unfinished ticket and no plan in this session already covers the named "
        "work, main first asks the user whether to implement the spec as it stands or its tickets: \"the spec\" makes "
        "the spec one claim, or its listed claims, and \"the tickets\" makes those unfinished tickets the plan.",
        "Named tickets of a spec, all or some, are the plan: each unfinished ticket in the named scope is one claim, and "
        "its `Blocked by` lines are the dependencies.",
        "A single named ticket is the plan and its one claim",
        # The question does not displace "nothing left": a named spec whose tickets are all finished asks nothing.
        "For a named spec that has tickets, the named scope is all of them, so when they are all finished nothing is "
        "left to implement and no question is asked.",
    )

    # Acceptance item 2: one Claim from a spec, and the separability note that does not stop the flow.
    ONE_CLAIM_FROM_A_SPEC = (
        "A spec without tickets and without a claims list, which refers to no tickets or claims of its own, is one "
        "claim only when it has scope and acceptance of its own; otherwise it is not yet a plan, as above.",
        "Main may say in one line that such a spec looks separable into tickets; that line does not stop the flow or "
        "wait for an answer.",
    )

    # S2: a single named ticket is named tickets of its spec for plan review, so the coverage rule reaches it too.
    SINGLE_TICKET_COVERAGE = (
        "plan review treats it as a named ticket of its spec, so every check plan review makes for named tickets of a "
        "spec, a single named ticket included, applies to it too.",
    )

    # Acceptance item 1: the rules this ticket keeps, pinned whole so removing one fails.
    KEPT = (
        "A plan lists its claims, each an independently verifiable outcome with its own acceptance; a plan that lists "
        "none is one claim.",
        "A ticket that belongs to no spec is its own plan.",
        "When every ticket in the named scope is finished, report that nothing is left to implement.",
        "The named-plan rule applies only when no plan in this session already covers the named work; otherwise that "
        "plan continues with no new plan review and keeps its count, verdicts and blockers, and a new plan that partly "
        "overlaps one inherits its unresolved verdicts and blockers for the overlapping tickets,",
        # Delegation dedupe ticket 02: a pointer to review state's Resumed sessions, which states the restriction.
        "In a resumed session, unresolved verdicts restrict the named work as [review state](review-state.md)'s Resumed "
        "sessions describes.",
        "Recognise a spec's tickets by an explicit link such as a `Spec:` line or parent reference, a shared feature "
        "directory, or the user naming them; ask when none or several plans match, and state the tickets used.",
        "Look first at the project's instructions, such as CLAUDE.md or AGENTS.md, and any file they point to, for "
        "where tickets live.",
        "If a spec's tickets still cannot be found, a spec that lists its own claims keeps that list without asking.",
        "A spec that lists claims and also has tickets must agree with all of them, finished or not; report a mismatch "
        "as a blocker for the user to settle.",
    )

    # Replaced 0.22.0 wording: the spec with its tickets as one Plan.
    REPLACED = (
        "A spec, or a set of its tickets, makes the spec with those tickets the plan",
    )

    def test_plan_review_states_the_three_named_plan_cases_and_the_question(self):
        paragraph = self.named_plan_paragraph()
        for sentence in self.NAMED_PLAN + self.ONE_CLAIM_FROM_A_SPEC + self.SINGLE_TICKET_COVERAGE:
            with self.subTest(sentence=sentence[:60]):
                self.assertIn(sentence, paragraph)
        for sentence in self.REPLACED:
            with self.subTest(removed=sentence[:60]):
                self.assertNotIn(sentence, self.text(self.REFERENCES / "plan-review.md"))
                # Split-test-guards ticket 02 (Acceptance 02.1): in no delegation rule file or entry point either.
                feather_support.assert_absent_in_scope(self, sentence)

    def test_plan_review_keeps_the_existing_named_plan_rules(self):
        paragraph = self.named_plan_paragraph()
        for sentence in self.KEPT:
            with self.subTest(sentence=sentence[:60]):
                self.assertIn(sentence, paragraph)

    def test_the_question_comes_before_its_answers_and_the_existing_plan_rule_follows(self):
        # The question is asked only when no plan already covers the named work, which the existing-plan rule decides.
        paragraph = self.named_plan_paragraph()
        question = paragraph.index("main first asks the user whether to implement the spec as it stands or its tickets")
        self.assertLess(paragraph.index("A named spec is the plan and one claim"), question)
        self.assertLess(question, paragraph.index("The named-plan rule applies only when no plan in this session"))

    # Acceptance item 8 and S12: the preview applies the rules by reference and reports the question as open.
    PREVIEW = (
        "Identify each Plan and its Claims as [plan review](plan-review.md) does,",
        "When plan review's rules would have main ask whether to implement a named spec as it stands or its tickets, "
        "report that question as open rather than answering it: show both readings, the spec as one Claim or its "
        "listed Claims and its unfinished tickets as Claims, or mark the counts of Plans, Claims and Security-critical "
        "claims as depending on the answer.",
        "- a named spec with unfinished tickets whose spec-or-tickets question is still open, with both readings shown or "
        "its counts marked as depending on the answer;",
    )

    def test_the_preview_reports_the_spec_or_tickets_question_as_open(self):
        preview = self.text(self.REFERENCES / "preview.md")
        for sentence in self.PREVIEW:
            with self.subTest(sentence=sentence[:60]):
                self.assertIn(sentence, preview)
        command = self.text(config.ROOT / "skills" / "delegation-preview" / "SKILL.md")
        self.assertIn("this command adds no separate rules", command)

    # Acceptance items 11 and 12 for these rules, S2 and S12: both READMEs, paired.
    README_BULLETS = (
        ("Example", "例子",
         "\"Implement the login spec\" makes main ask first: \"the tickets\" makes one plan with three claims, with one "
         "plan review, and 03 waits for 02; \"the spec\" makes the whole spec one claim. \"Implement tickets 02 and 03\" "
         "makes one plan with two claims.",
         "「實作 login spec」時主 Agent 會先問你：答「ticket」是一份有三個 claim 的計畫，計畫審查一次，03 等 02 完成；答「spec」則整份 "
         "spec 是一個 claim。「實作 ticket 02 和 03」是一份有兩個 claim 的計畫。"),
        ("Example", "例子",
         "`docs/specs/logout.md`, with no tickets and no claims list, is one claim when you name it.",
         "沒有 ticket、也沒有列 claim 的 `docs/specs/logout.md`，指名它就是一個 claim。"),
    )

    README_INTRO = (
        "naming it is your agreement to it, and what you name decides its claims.",
        "指名即代表你同意它，指名什麼也決定了它有哪些 claim。",
    )

    # S12: the READMEs state the limits of these rules where this ticket's text makes a claim.
    README_LIMITS = (
        "These rules are instructions to main, not enforced by any tool; tests only keep the texts consistent.",
        "這些規則是給主 Agent 的指示，沒有任何工具強制執行；測試只確保各文件說法一致。",
    )

    README_PREVIEW = (
        "For a named spec with unfinished tickets, the preview does not answer whether you mean the spec or its tickets: "
        "it shows both readings, or marks its counts as depending on your answer.",
        "指名的 spec 還有未完成的 ticket 時，預覽不替你回答要實作 spec 還是它的 ticket：它會列出兩種解讀，或標示它的數量取決於你怎麼回答。",
    )

    # Replaced README wording: the spec with its tickets as one plan.
    README_REPLACED = (
        ("reference.md", "the spec with those tickets is one plan"),
        ("reference.md", "- **A spec, or some of its tickets:**"),
        ("reference.zh-TW.md", "該 spec 連同這些 ticket 是一份計畫"),
        ("reference.zh-TW.md", "- **一份 spec，或其中幾張 ticket：**"),
    )

    def test_readmes_explain_the_three_cases_with_an_example_in_both_languages(self):
        english, chinese = self.reference_bullets("reference.md"), self.reference_bullets("reference.zh-TW.md")
        for label, zh_label, en, zh in self.README_BULLETS:
            with self.subTest(label=label, sentence=en[:50]):
                self.assertIn(en, english[label])
                self.assertIn(zh, chinese[zh_label])
        for name, sentence in zip(("reference.md", "reference.zh-TW.md"), self.README_INTRO):
            with self.subTest(readme=name, intro=sentence[:40]):
                self.assertIn(sentence, self.reference_section(name))
        for name, sentence in self.README_REPLACED:
            with self.subTest(readme=name, removed=sentence[:40]):
                self.assertNotIn(sentence, feather_support.reference_and_readme(name))

    def test_readmes_state_the_limits_and_the_open_question_in_the_preview(self):
        for name, limits, preview, heading in (
                ("reference.md", self.README_LIMITS[0], self.README_PREVIEW[0], "### Delegation preview"),
                ("reference.zh-TW.md", self.README_LIMITS[1], self.README_PREVIEW[1], "### 分派預覽")):
            text = self.text(feather_support.REFERENCE_FILES[name])
            with self.subTest(readme=name, part="limits"):
                self.assertIn(limits, self.reference_section(name))
            with self.subTest(readme=name, part="preview"):
                self.assertIn(preview, text.split(heading, 1)[1].split("\n### ", 1)[0])

    # Acceptance item 9 and S1: the glossary entries, aligned with the procedures.
    GLOSSARY = {
        "Plan": (
            "It is what the user names when asking for implementation, and its Claims are decided then: a named spec is "
            "one Claim unless it lists its own, and when it has unfinished tickets and no Plan in this session already "
            "covers the work, main first asks whether to implement the spec or its tickets; named tickets of a spec, all "
            "or some, form one Plan with each unfinished ticket as one Claim; a single named ticket is its own Plan and "
            "one Claim.",
            "When the Plan is tickets of a spec, a single named ticket included, the spec serves plan review only as a "
            "checklist for what the tickets must carry.",
        ),
        "Claim": (
            "One independently verifiable outcome with its own acceptance: a named spec without a Claims list of its "
            "own, a single named ticket, one a spec lists itself, or one unfinished ticket among those named.",
            "A spec lists Claims only when the user asked for them.",
            # Delegation dedupe 04: the entry points to review state's Reading set, which states what is read.
            "Code review, outcome verification and Adversarial review each judge one Claim; what its implementation and "
            "its reviews read is review state's Reading set.",
        ),
        "Security-critical claim": (
            # Delegation dedupe 04: the entry points to the procedures that state when main identifies the Claim.
            "When main identifies it, and where its implementation goes, are stated in the plan-review procedure and the "
            "delegation skill's Select and prepare.",
            "A spec main drafts at the user's request is not a Plan main proposes itself.",
        ),
    }

    # Wording of the uncommitted revision that the alignment replaced.
    GLOSSARY_REPLACED = {
        "Plan": ("the spec serving only to check that they cover it",),
        "Claim": ("the parts of a spec it cites or that state they hold for every Claim",),
        "Security-critical claim": ("when main lists the Plan's Claims itself",
                                    "is not thereby a Plan whose Claims main lists",
                                    # S7 as amended: the dispatch-only timing (HEAD c40d7b6).
                                    "before its implementation is dispatched."),
    }

    def test_glossary_entries_state_the_rules_and_match_the_procedures(self):
        entries = feather_support.glossary_entries(self.text(config.ROOT / "CONTEXT.md"))
        for term, sentences in self.GLOSSARY.items():
            for sentence in sentences:
                with self.subTest(term=term, sentence=sentence[:60]):
                    self.assertIn(sentence, entries[term])
        for term, sentences in self.GLOSSARY_REPLACED.items():
            for sentence in sentences:
                with self.subTest(term=term, removed=sentence[:60]):
                    self.assertNotIn(sentence, entries[term])

    # Acceptance item 9: ADR 0012 records the decision and its rejected options; ADR 0005 gains a note only.
    ADR_0012_DECISIONS = (
        "**Claims are decided at implementation by what the user names.**",
        "**A ticket's Plan is its own content, and the spec is a checklist for plan review.**",
        "**Reviews and implementation read the Claim and its citations.**",
        "**Main does not cut Claims while drafting.**",
        "Main first asks whether to implement the spec as it stands or its tickets",
        "only when the named spec has at least one unfinished ticket and no Plan in this session already covers the "
        "named work",
        "This amends [ADR 0005](0005-the-named-plan-and-its-tickets.md)",
    )

    ADR_0012_REJECTED = (
        "**Ask at drafting time whether to list Claims**",
        "**Main writes a Claims table into specs it drafts**",
        "**Each ticket its own Plan when several are named**",
        "**The whole spec as context for a single ticket**",
        "**Plan review reads only the tickets**",
        "**Security invariants kept only in briefs and handoffs**",
        "**The implementer reads the whole spec while reviewers read the ticket**",
    )

    ADR_0005_NOTE = (
        "(Amended by ADR 0012: the single named ticket's spec is no longer context for its reviews; a named spec with "
        "unfinished tickets prompts a question, whether to implement the spec as it stands or its tickets, unless a "
        "Plan in this session already covers the named work; and when tickets are named, the spec is a checklist for "
        "plan review, not part of the Plan's content.)"
    )

    def test_adr_0012_records_the_decision_and_its_rejected_options(self):
        decision = self.text(self.ADR / self.ADR_0012)
        options = decision.split("## Considered Options", 1)[1].split("\n## ", 1)[0]
        for phrase in self.ADR_0012_DECISIONS:
            with self.subTest(decision=phrase[:60]):
                self.assertIn(phrase, decision)
        for phrase in self.ADR_0012_REJECTED:
            with self.subTest(rejected=phrase[:60]):
                self.assertIn(phrase, options)

    def test_adr_0005_gains_its_amendment_note_and_keeps_its_text(self):
        lines = self.text(self.ADR / "0005-the-named-plan-and-its-tickets.md").splitlines()
        self.assertIn(self.ADR_0005_NOTE, lines)
        # The original decision stays as written; the note names what changed.
        self.assertTrue(any("a single named ticket is the Plan with its spec as context" in line for line in lines))
        self.assertTrue(any("- **Treat every ticket as its own Plan even when the whole spec is named**" in line
                            for line in lines))


class SpecChecklistTests(unittest.TestCase):
    """0.23.0 ticket 02 (docs/specs/claims-at-implementation.md, Acceptance item 3 and the parts of items 11 and 12 for
    this rule, Implementation Decisions "The checklist" and "Citations", S1, S2, S3, S6, S12 and Residual R1): plan review
    over tickets of a spec uses the spec as a checklist, and a citation is explicit."""

    REFERENCES = config.ROOT / "skills" / "delegation" / "references"

    @classmethod
    def text(cls, path):
        return path.read_text(encoding="utf-8")

    @classmethod
    def plan_review_paragraphs(cls):
        return cls.text(cls.REFERENCES / "plan-review.md").split("\n\n")

    @classmethod
    def checklist_paragraph(cls):
        return next(block for block in cls.plan_review_paragraphs()
                    if block.startswith("When the plan is one or more tickets of a spec,"))

    @classmethod
    def reference_bullets(cls, name):
        text = cls.text(feather_support.REFERENCE_FILES[name])
        start, end = feather_support.REFERENCE_RULE_BOUNDS[name]
        return dict(feather_support.readme_rule_bullets(text, start, end))

    # Acceptance item 3 and S2: what plan review over tickets receives, and what it judges per ticket and across them.
    RECEIVES = (
        "When the plan is one or more tickets of a spec, a single named ticket included, plan review receives the named "
        "tickets and the spec and, for the coverage and invariant-citation checks only, the spec's other tickets, "
        "finished or not.",
        "It judges each named ticket's outcome, acceptance and dependencies and, when several are named, checks the "
        "tickets against each other.",
    )

    # Acceptance item 3 and Implementation Decisions "The checklist": the spec is a checklist, not Plan content and
    # not a Claim's acceptance.
    CHECKLIST = (
        # Delegation dedupe ticket 02: what a ticket's reviews read is review state's Reading set.
        "It uses the spec only as a checklist for what the tickets must carry: the spec is not part of the plan's "
        "content, and it is not a claim's acceptance; what a ticket's reviews after plan review read is as [review "
        "state](review-state.md)'s Reading set describes.",
    )

    # Acceptance item 3 and S3: the scope, Out of Scope and citation parts run for any named tickets of a spec.
    PARTS = (
        "The checklist's scope, Out of Scope and citation parts run for any named tickets of a spec, a single named "
        "ticket included: every named ticket stays within the spec's scope and Out of Scope and cites the spec's "
        "decisions and security invariants that apply to it, and an Out of Scope line of the spec that limits what a "
        "ticket may change is part of what that ticket must cite.",
    )

    # S2: coverage whenever the named and finished tickets are all of the spec's tickets; every invariant cited.
    COVERAGE = (
        "The coverage part runs whenever the named tickets together with the finished ones are all of the spec's "
        "tickets, a single named ticket included: together they must cover the spec's outcome.",
        "Every plan review over tickets of a spec also checks that each of the spec's security invariants is cited by "
        "at least one of its tickets, named or not.",
    )

    BLOCKER = (
        "A missing coverage or citation is a blocker, an uncited security invariant included.",
    )

    # Implementation Decisions "Citations" and S6: the citation definition every later ticket uses.
    CITATIONS = (
        "A citation is explicit: a named section or heading, a numbered item or an identifier such as `C1 item 1`, `D3` "
        "or `S2`, and a ticket that needs a whole section cites the section; a `Spec:` line, a parent reference or a "
        "shared directory is not a citation.",
        "A reviewer follows a citation to the cited part only.",
        "A citation that does not resolve to exactly one part of the spec is a blocker.",
    )

    # S1: a spec's own listed Claims carry what applies to them.
    LISTED_CLAIMS = (
        "When a spec lists its own claims, plan review checks that every decision, Out of Scope line and security "
        "invariant that applies to a listed claim is in the claim's own text, a part it cites or a part the spec states "
        "holds for every claim; a missing one is a blocker.",
    )

    # Residual R1 (amended 2026-10-13, T02 Adversarial F1): a ticket with no link to a spec that the user does not
    # name as a ticket of a spec either gets no checklist; one the user names as a spec's ticket is that spec's ticket.
    NO_SPEC = (
        "A ticket with no link to a spec, no `Spec:` line, parent reference or shared directory, that the user does not "
        "name as a ticket of a spec either, is its own plan and gets no checklist; the user's naming of it is the "
        "agreement.",
        "A ticket the user names as a ticket of a spec is a ticket of that spec, as the recognition of a spec's tickets "
        "above says.",
    )

    # The unconditional R1 sentence the amendment replaced (HEAD c40d7b6).
    NO_SPEC_REPLACED = (
        "A ticket with no link to a spec, no `Spec:` line, parent reference or shared directory, is its own plan and "
        "gets no checklist"
    )

    # The recognition the R1 sentence points to: the user naming a spec's tickets is one way to recognise them.
    RECOGNITION = ("Recognise a spec's tickets by an explicit link such as a `Spec:` line or parent reference, a shared "
                   "feature directory, or the user naming them;")

    # Residual R1 in ADR 0012's consequences.
    ADR_R1 = (
        "A ticket with no link to a spec that the user does not name as a ticket of a spec either is its own Plan and "
        "gets no checklist; the user's naming of it is the agreement.",
        "A ticket the user names as a ticket of a spec is a ticket of that spec, as plan review's ticket recognition "
        "says.",
    )
    ADR_R1_REPLACED = "A ticket with no link to a spec is its own Plan and gets no checklist"

    # Step 2 supplies what the checklist needs.
    STEP_2 = "For tickets of a spec, also supply the spec and the spec's other tickets, as described above."
    # Delegation rule conflicts ticket 02 (E2; S3, S3.2; inventory U14 reversed): the brief states which parts of the
    # checklist apply and that a gap in any is a blocker, never that the security-invariant citation part does not
    # apply, and keeps analyst's right under Deviation scope to require the checklist.
    STEP_2_CHECKLIST = (
        "The brief for tickets of a spec also states which parts of the checklist above apply to the call, the scope, "
        "Out of Scope and citation parts for any named tickets and the coverage and security-invariant citation parts "
        "as the checklist states, and that a gap in any of them is a blocker; it never states that the "
        "security-invariant citation part does not apply.",
        "A brief that states a part does not apply, as after a material deviation, never limits analyst's right to "
        "require the checklist that [review state](review-state.md)'s Deviation scope gives.",
    )

    def test_plan_review_over_tickets_uses_the_spec_as_a_checklist(self):
        paragraph = self.checklist_paragraph()
        for sentence in (self.RECEIVES + self.CHECKLIST + self.PARTS + self.COVERAGE + self.BLOCKER + self.CITATIONS
                         + self.LISTED_CLAIMS + self.NO_SPEC):
            with self.subTest(sentence=sentence[:60]):
                self.assertIn(sentence, paragraph)

    def test_residual_r1_excepts_a_ticket_the_user_names_as_a_spec_s_ticket(self):
        # R1 as amended: the no-checklist rule covers only a ticket neither linked nor named as a spec's ticket.
        text = self.text(self.REFERENCES / "plan-review.md")
        self.assertNotIn(self.NO_SPEC_REPLACED, text)
        # Split-test-guards ticket 02 (Acceptance 02.1): in no delegation rule file or entry point either.
        feather_support.assert_absent_in_scope(self, self.NO_SPEC_REPLACED)
        self.assertIn(self.RECOGNITION, text)
        self.assertLess(text.index(self.RECOGNITION), text.index(self.NO_SPEC[1]))
        decision = self.text(config.ROOT / "docs" / "adr" / "0012-claims-are-decided-by-what-the-user-names.md")
        consequences = decision.split("## Consequences", 1)[1]
        for sentence in self.ADR_R1:
            with self.subTest(adr=sentence[:60]):
                self.assertIn(sentence, consequences)
        self.assertNotIn(self.ADR_R1_REPLACED, decision)

    def test_the_checklist_follows_the_named_plan_rules_and_precedes_classification(self):
        # The checklist builds on the named-Plan cases and comes before the classification paragraph.
        paragraphs = self.plan_review_paragraphs()
        named = next(index for index, block in enumerate(paragraphs) if "A plan lists its claims" in block)
        checklist = paragraphs.index(self.checklist_paragraph())
        classify = next(index for index, block in enumerate(paragraphs) if block.startswith("Classify every plan's claims"))
        self.assertEqual(checklist, named + 1)
        self.assertEqual(classify, checklist + 1)
        # The kept single-ticket sentence still points every named-ticket check at a single named ticket.
        self.assertIn("so every check plan review makes for named tickets of a spec, a single named ticket included, "
                      "applies to it too.", paragraphs[named])

    def test_step_2_supplies_the_spec_and_its_other_tickets(self):
        step = next(line for line in self.text(self.REFERENCES / "plan-review.md").splitlines() if line.startswith("2. "))
        self.assertIn("Supply a stable plan with outcome, scope/exclusions, claims with their acceptance, ownership, "
                      "dependencies and relevant rollback. " + self.STEP_2, step)

    def test_step_2_states_which_checklist_parts_apply_and_that_a_gap_is_a_blocker(self):
        # Delegation rule conflicts ticket 02 (E2): whole sentences of step 2, after the sentence that supplies the
        # spec, and the part analyst's Deviation scope right rests on.
        step = next(line for line in self.text(self.REFERENCES / "plan-review.md").splitlines() if line.startswith("2. "))
        self.assertIn(self.STEP_2 + " " + " ".join(self.STEP_2_CHECKLIST), step)
        for sentence in self.STEP_2_CHECKLIST:
            with self.subTest(sentence=sentence[:60]):
                feather_support.stop_threshold_assert_whole_sentence(self, sentence, step)
        review_state = self.text(self.REFERENCES / "review-state.md")
        self.assertIn("the brief still supplies the spec, and analyst may require the checklist, which then runs before "
                      "the revised plan can be READY.", review_state)

    # Acceptance items 11 and 12 for this rule, S12 and Residual R1: both READMEs, paired.
    README_BULLETS = (
        # S12: the checklist's limits, with S13's exception (added 2026-10-13).
        ("Checklist limits", "檢查清單的限制",
         "the checklist runs at plan review, on the spec and tickets as written then; its coverage check runs only when "
         "the named and finished tickets are all of the spec's tickets; the spec is not a claim's acceptance, so a "
         "ticket's reviews after plan review read only the ticket and the spec parts it cites, except that a ticket "
         "implemented or reviewed without a READY for its plan in this session reads the whole spec, as What a review "
         "reads says; and these rules are instructions to the model, not enforced by any tool.",
         "檢查清單在計畫審查時執行，看的是當時寫下的 spec 與 ticket；涵蓋檢查只在指名與已完成的 ticket 就是 spec 的全部 ticket "
         "時執行；spec 不是 claim 的驗收條件，所以計畫審查之後，ticket 的各項審查只讀該 ticket 與它引用的 spec 部分，但在這個 "
         "session 沒有它的計畫的 READY 就被實作或審查的 ticket 會讀整份 spec，如「審查讀什麼」所述；這些規則是給模型的指示，沒有"
         "任何工具強制執行。"),
        # Residual R1 (amended 2026-10-13).
        ("A ticket that belongs to no spec", "不屬於任何 spec 的 ticket",
         ", with no `Spec:` line, parent reference or shared directory linking it to one and not named by you as a "
         "ticket of a spec, is its own plan and gets no checklist: naming it is your agreement to it. A ticket you name "
         "as a ticket of a spec is a ticket of that spec, as Finding the tickets says.",
         "（沒有 `Spec:` 行、parent 參照或同一個目錄把它連到某份 spec，你也沒有把它指名為某份 spec 的 ticket）自成一份計畫，"
         "不做檢查清單：指名它就代表你同意它。你指名為某份 spec 的 ticket，就是那份 spec 的 ticket，如「辨識 ticket」所述。"),
    )

    # The 0.22.0 bullet opening that Residual R1's statement replaces, the unconditional R1 bullet and the
    # exception-free checklist limit that the 2026-10-13 amendments replaced (HEAD c40d7b6).
    README_REPLACED = (
        ("reference.md", "- **A ticket that belongs to no spec** is its own plan."),
        ("reference.zh-TW.md", "- **不屬於任何 spec 的 ticket** 自成一份計畫。"),
        ("reference.md", "parent reference or shared directory linking it to one, is its own plan and gets no checklist"),
        ("reference.zh-TW.md", "同一個目錄把它連到某份 spec）自成一份計畫"),
        ("reference.md", "read only the ticket and the spec parts it cites; and these rules"),
        ("reference.zh-TW.md", "只讀該 ticket 與它引用的 spec 部分；這些規則"),
    )

    def test_readmes_describe_the_checklist_its_limits_and_residual_r1_in_both_languages(self):
        english, chinese = self.reference_bullets("reference.md"), self.reference_bullets("reference.zh-TW.md")
        for label, zh_label, en, zh in self.README_BULLETS:
            with self.subTest(label=label, sentence=en[:50]):
                self.assertIn(en, english[label])
                self.assertIn(zh, chinese[zh_label])
        for name, sentence in self.README_REPLACED:
            with self.subTest(readme=name, removed=sentence[:40]):
                self.assertNotIn(sentence, feather_support.reference_and_readme(name))


class ReadingSetTests(unittest.TestCase):
    """0.23.0 ticket 03 (docs/specs/claims-at-implementation.md, Acceptance item 4, the `Spec:` part of item 10 and the
    parts of items 11 and 12 for this rule, Implementation Decisions "Where the rules live" and "Citations", Testing
    Decisions, S1, S3, S4, S5 and S12): what a Claim's reviews and implementation read."""

    REFERENCES = config.ROOT / "skills" / "delegation" / "references"
    REVIEWS = ("code-review.md", "outcome-verification.md", "adversarial-review.md")

    @classmethod
    def text(cls, path):
        return path.read_text(encoding="utf-8")

    @classmethod
    def step(cls, name, number):
        return next(line for line in cls.text(cls.REFERENCES / name).splitlines() if line.startswith(f"{number}. "))

    @classmethod
    def reference_bullets(cls, name):
        text = cls.text(feather_support.REFERENCE_FILES[name])
        start, end = feather_support.REFERENCE_RULE_BOUNDS[name]
        return dict(feather_support.readme_rule_bullets(text, start, end))

    # Acceptance item 4, S1 and S3: the material, stated in the same words wherever a brief is built from it.
    CORE = (
        "the text the claim is written in and the parts of a spec it cites, an Out of Scope line that limits what the "
        "claim may change included, and, only for a claim a spec lists, the spec's parts that state they hold for every "
        "claim; no other part of a spec is supplied, and the whole spec only when the spec itself is the claim"
    )

    # S13 (added 2026-10-13): the exception the shared sentence gains, pointing to review state's Reading set.
    S13_EXCEPTION = (", except for a ticket of a spec implemented or reviewed without a READY for its plan in this "
                     "session, as ")
    S13_POINTER = {
        "code-review.md": "[review state](review-state.md)'s Reading set describes",
        "outcome-verification.md": "[review state](review-state.md)'s Reading set describes",
        "adversarial-review.md": "[review state](review-state.md)'s Reading set describes",
        "review-state.md": "described below",
        "SKILL.md": "[review state](references/review-state.md)'s Reading set describes",
    }

    # The unconditional ending the exception replaced (HEAD c40d7b6).
    UNCONDITIONAL = "the whole spec only when the spec itself is the claim."

    @classmethod
    def core(cls, place):
        return cls.CORE + cls.S13_EXCEPTION + cls.S13_POINTER[place]

    @classmethod
    def reads(cls, place):
        return "A claim's reading set is what its implementation and every review of it read: " + cls.core(place) + "."

    # Code review finding B1 (FIX): a claim of a plan that is neither a spec nor tickets of a spec keeps reading the
    # whole plan, its shared decisions and Out of Scope lines included.
    WHOLE_PLAN = (
        "For a claim of a plan that is neither a spec nor tickets of a spec, such as a plan file, a plan-mode plan or a "
        "conversation plan with several claims, the text the claim is written in is the whole plan: the whole plan is "
        "supplied to the claim's implementation and every review of it, and main records "
        "and compares it, with any part of a spec the claim cites, as the claim's reading set, so a change to another "
        "claim's part of that plan is a change to the reading set."
    )  # Delegation dedupe ticket 02: H2, and stated only in review state

    # S4 (amended 2026-10-13): where a Security-critical claim's invariants and targets may be written; a non-spec
    # plan's claim takes only its own part's, never another claim's.
    # Delegation dedupe ticket 02, D1: the bracketed form, stated only in review state.
    SOURCES = (
        "the claim's own text (for a claim of a plan that is neither a spec nor tickets of a spec, its own part of that "
        "plan), the parts it cites and, for a claim a spec or other plan lists, the parts stated to hold for every claim"
    )
    # The construction D1 replaced, which no runtime file keeps.
    SOURCES_REPLACED = "which for a claim of a plan that is neither a spec nor tickets of a spec is its own part"
    LISTED_EXCEPTION = "for a claim a spec or other plan lists, the parts stated to hold for every claim"

    # S1's read limit and S11's reopening, the other places that name the parts holding for every claim.
    READ_LIMIT = "only for a claim a spec lists, the spec's parts that state they hold for every claim"
    REOPENING = "or to a part the spec states holds for every claim, reopens"

    # Implementation Decisions "Citations": ticket 02's definition, used by reference.
    # Delegation dedupe ticket 02: the explicit-read pointer to plan review's citations, with the brief requirement.
    CITES = (
        "Citations are as plan review defines them: read the [plan-review procedure](plan-review.md)'s definition of a "
        "citation and follow it, and the brief tells the role to follow a citation to the cited part only."
    )

    # S5: confirmed unchanged before dispatch; briefs use only the recorded set.
    # Delegation dedupe ticket 02: the procedures point to review state's Reading set, which states the confirmation.
    RECORDED = "Main supplies the recorded reading set as [review state](review-state.md)'s Reading set describes."

    # The step-2 sentences that now name the reading set where the single ticket's spec was context.
    SUPPLY = {
        "code-review.md": "Supply the claim as identified for the plan (see [plan review](plan-review.md)), its reading "
                          "set, the base revision to diff against, the file scope including untracked new files, and the "
                          "acceptance results.",
        "outcome-verification.md": "Supply the exact claim as identified for the plan (see [plan review](plan-review.md)) "
                                   "with the claim's acceptance checks, its reading set, the relevant diff or paths and the "
                                   "commands main ran.",
        # Kept and pinned: the Adversarial review brief keeps carrying the invariants and targets (S4).
        "adversarial-review.md": "Supply the claim as identified for the plan (see [plan review](plan-review.md)), the "
                                 "commit under attack and its base revision, the claim's security invariants, each test "
                                 "target with where it runs (host, container or virtual machine), the environment "
                                 "variables it starts with, how to start and reset it, its synthetic data, its allowed "
                                 "effects and the dependencies it can reach, any isolated environment the user named for "
                                 "it, and the gaps earlier calls for this claim left open.",
    }

    # S4: exactly the invariants and targets written where S4 allows, and main's findings to the implementer go to
    # reviewers.
    # Delegation dedupe ticket 02: the brief requirement stays, pointing to the owner of where they are written, and
    # the step-7 limit uses the explicit-read form.
    SECURITY_CRITICAL = (
        "For a Security-critical claim, the security invariants and test targets the brief carries are exactly the "
        "claim's own, never another claim's, as [review state](review-state.md)'s Reading set describes, and the brief "
        "also carries every finding or disposition main gave the claim's implementer, masked and limited as the "
        "Adversarial review procedure's step 7 sets for findings it passes to code review or outcome verification: read "
        "the [Adversarial review procedure](adversarial-review.md)'s step 7 and follow it."
    )

    ADVERSARIAL = (
        "The security invariants and test targets the brief carries are exactly the claim's own, as [review "
        "state](review-state.md)'s Reading set describes, never another claim's except as the next sentence adds for a "
        "composed review, together with any target the user's own command arguments name as step 3 allows, and the brief "
        "also carries every finding or disposition main gave the claim's implementer, with any secret, credential or real "
        "data masked as step 7 requires."
    )

    # The exception-free wording the composed-review exception replaced (HEAD c40d7b6).
    ADVERSARIAL_REPLACED = "never another claim's, together with any target"

    # S4's composed-review sentence (added 2026-10-13, T03 Adversarial F1): step 2 carries the accepted claim's
    # invariants and targets, from this session's record or, without recorded content, from its text and cited parts
    # at its accepted commit; recorded and labelled; step 6 accepts HELD only if they are covered; step 9 points to it.
    COMPOSED = (
        "When the claim owns the composed review of a revision whose changes share security assumptions with an already "
        "accepted claim, as step 9 describes, its brief also carries that accepted claim's security invariants and test "
        "targets, taken from that claim's reading set as recorded in this session or, when this session holds no "
        "recorded content for it (only a hash, or no record, as for a claim accepted in an earlier session), from that "
        "claim's text and the parts it cites at the commit where it was accepted, checked against any recorded hash; "
        "main records them with the owning claim's reading set, labelled with their source, and accepts a HELD only if "
        "they are covered too, as step 6 describes."
    )
    COMPOSED_HELD = (
        "For a composed review, this check also covers the accepted claim's security invariants and test targets that "
        "step 2 adds: a HELD is accepted only if they are covered too, and one that leaves any of them uncovered is "
        "treated as INCONCLUSIVE with each uncovered one open."
    )
    COMPOSED_STEP_9 = (
        "The new claim's brief also carries the accepted claim's security invariants and test targets, as step 2 "
        "describes, and its HELD is accepted only if they are covered too, as step 6 describes."
    )

    # Replaced pre-fix wording (HEAD e26c9d0): invariants and targets taken from the whole reading set, which for a
    # non-spec plan's claim would now be the whole plan, other claims' parts included.
    REPLACED_SOURCES = (
        "those written in its reading set",
        "those written in the claim's reading set",
        "written in that reading set",
    )

    # S4: a cited part is part of the approved plan for Adversarial review's targets.
    APPROVED_PLAN = "A spec part the claim cites counts as part of the plan the user approved, for these targets."
    KEPT_PROVENANCE = ("Every target in a brief traces to a plan the user approved or to the user's own command "
                       "arguments.")

    KEPT_INVARIANTS = "The brief for a Security-critical claim also carries its security invariants."

    # Replaced 0.22.0 wording: the single ticket's spec as context, in the procedures.
    REPLACED = (
        ("code-review.md", "when the plan is a single ticket, its spec as context"),
        ("code-review.md", "the plan or spec it implements"),
        ("outcome-verification.md", "its spec as context when the plan is a single ticket"),
        ("plan-review.md", "with its spec supplied as context to plan review, code review and outcome verification"),
    )

    # S5: review state records and confirms the reading set.
    REVIEW_STATE_READS = ("A claim's reading set is what its implementation and every review of it read: " + CORE
                          + S13_EXCEPTION + S13_POINTER["review-state.md"] + ".")

    READING_SET = (
        "- **Reading set.** " + REVIEW_STATE_READS,
        REVIEW_STATE_READS + " " + WHOLE_PLAN,
        # Delegation dedupe ticket 02: the explicit-read pointer to plan review's citations.
        "Citations are as plan review defines them: read the [plan-review procedure](plan-review.md)'s definition of a "
        "citation and follow it; a `Spec:` line, a parent reference or a shared directory brings in no part of a spec.",
        "A Security-critical claim's security invariants and test targets are those written in " + SOURCES + "; a claim "
        "of such a plan takes no other claim's invariants or targets from the rest of that plan.",
        "When plan review returns READY, main records each claim's reading set, by content or by hash; when no READY was "
        "given for the claim in this session, as in off mode, after a waived plan review or for an explicit call, main "
        "records it at the claim's first dispatch in this session.",
        # S5 as amended (2026-10-13): briefs use only the recorded set, except as S4's composed-review sentence adds.
        "Before dispatching the claim's implementation or any of its reviews, main confirms that the reading set is "
        "unchanged, and the briefs use only the recorded reading set, except as the Adversarial review procedure's step 2 "
        "adds for a claim that owns a composed review: read the [Adversarial review procedure](adversarial-review.md)'s "
        "step 2 and follow it.",
        "The status and note main writes under Ticket status are not a change to the reading set.",
        "A change the user did not authorise is a material deviation: read the [plan-review procedure](plan-review.md)'s "
        "step 5 and follow it; after a change the user authorises, main records the changed reading set before the "
        "claim's next dispatch.",
    )

    # S13 (added 2026-10-13): without a READY for its plan in this session, a ticket of a spec reads the whole spec,
    # recorded and compared as its reading set, while its invariants and targets stay those S4 names.
    S13 = (
        "When a ticket of a spec is implemented or reviewed without a READY for its plan in this session, as in off mode, "
        "after a waived plan review or for an explicit call, the checklist has not passed, so its implementation and "
        "every review of it read the whole spec as context, and main records and compares "
        "the ticket and the whole spec as its reading set, while its security invariants and test targets stay those "
        "named above."
    )  # Delegation dedupe ticket 02, H3

    # The exception-free S5 sentence the composed-review exception replaced (HEAD c40d7b6).
    S5_REPLACED = "and the briefs use only the recorded reading set."

    PLAN_REVIEW_READY = "Main records each claim's reading set as [review state](review-state.md)'s Reading set describes."

    # Acceptance item 4: the implementing Assignment's brief carries the same material.
    # Delegation dedupe ticket 02: the implementing brief points to review state's Reading set, where the material,
    # the whole-plan rule, citations and the confirmation are stated once.
    # Remove-restatements ticket 02 (item 1): the clause on where a finding or disposition given to the implementer goes
    # is deleted, since review state's Reading set owns that route
    # (tests/test_feather_delegation_dedupe.py, RemoveRestatementsProceduresTests).
    IMPLEMENTING = (
        "The brief of an Assignment that implements a claim carries the claim's reading set, as [review state]"
        "(references/review-state.md)'s Reading set describes.",
        "For a Security-critical claim, the brief carries exactly the claim's own security invariants and test targets, "
        "never another claim's, as [review state](references/review-state.md)'s Reading set describes.",
    )

    # Acceptance item 10, the `Spec:` part.
    TRACKER = ("- Each ticket starts with a `Spec: docs/specs/<feature-slug>.md` line linking it to its spec; that line "
               "records where the ticket came from and is not a citation of the whole spec.")

    def test_each_review_states_what_a_claim_s_reviews_read(self):
        # Delegation dedupe ticket 02: each review supplies the reading set and points to review state's Reading set,
        # which alone states what it is (test_review_state_records_and_confirms_the_reading_set).
        for name in self.REVIEWS:
            step = self.step(name, 2)
            for sentence in (self.SUPPLY[name], self.CITES, self.RECORDED):
                with self.subTest(procedure=name, sentence=sentence[:60]):
                    self.assertIn(sentence, step)
            with self.subTest(procedure=name, part="order"):
                self.assertLess(step.index(self.SUPPLY[name]), step.index(self.RECORDED))
            with self.subTest(procedure=name, part="stated once"):
                self.assertNotIn(self.CORE, step)

    def test_a_claim_of_a_non_spec_plan_reads_the_whole_plan(self):
        # B1: the whole plan, right after the material it widens and before the citation rule, in every place a
        # claim's brief is built from.
        # Delegation dedupe ticket 02: stated once, in review state's Reading set; the procedures and the delegation
        # skill point to it.
        places = {name: self.step(name, 2) for name in self.REVIEWS}
        skill = self.text(config.ROOT / "skills" / "delegation" / "SKILL.md")
        places["SKILL.md"] = skill.split("## Dispatch", 1)[1].split("\n## ", 1)[0]
        self.assertIn(self.core("review-state.md") + ". " + self.WHOLE_PLAN + " Citations are as ",
                      feather_support.review_rules_source("review-state.md#Reading set"))
        for name, text in places.items():
            with self.subTest(place=name):
                self.assertNotIn("the whole plan is supplied to the claim's implementation", text)
                self.assertIn("Reading set describes", text)

    def test_the_whole_spec_rule_names_s13_s_exception_everywhere(self):
        # S13: every place that states the shared material gains the exception; the unconditional ending is gone.
        # Delegation dedupe ticket 02: the shared material and its exception are stated only in review state.
        places = {name: self.text(self.REFERENCES / name) for name in self.REVIEWS + ("review-state.md",)}
        places["SKILL.md"] = self.text(config.ROOT / "skills" / "delegation" / "SKILL.md")
        self.assertIn(self.core("review-state.md"), places["review-state.md"])
        for name, text in places.items():
            with self.subTest(place=name):
                self.assertEqual(text.count(self.CORE), 1 if name == "review-state.md" else 0)
                self.assertNotIn(self.UNCONDITIONAL, text)
        # Split-test-guards ticket 02 (Acceptance 02.1): once at review state and in no other delegation rule file or
        # entry point; the unconditional ending in none.
        texts = feather_support.rule_scope_texts()
        self.assertEqual(feather_support.scope_violations(texts, self.CORE, owner=feather_support.REVIEW_STATE), [])
        self.assertEqual(feather_support.scope_violations(texts, self.UNCONDITIONAL), [])

    def test_a_ticket_without_a_ready_reads_the_whole_spec(self):
        # S13: stated once, in review state's Reading set, after the no-READY recording rule it extends and before
        # the confirmation it feeds; its invariants and targets stay those S4 names.
        bullet = feather_support.review_rules_source("review-state.md#Reading set")
        self.assertIn(self.S13, bullet)
        self.assertLess(bullet.index(self.READING_SET[4]), bullet.index(self.S13))
        self.assertLess(bullet.index(self.S13), bullet.index(self.READING_SET[5]))
        self.assertLess(bullet.index(self.READING_SET[3]), bullet.index(self.S13))
        self.assertNotIn(self.S5_REPLACED, bullet)

    def test_a_composed_review_carries_the_accepted_claim_s_invariants_and_targets(self):
        # S4's composed-review sentence: step 2 carries them right after the exception it adds, step 6 checks HELD
        # against them, and step 9 points to both.
        step_2 = self.step("adversarial-review.md", 2)
        self.assertIn(self.ADVERSARIAL + " " + self.COMPOSED, step_2)
        self.assertNotIn(self.ADVERSARIAL_REPLACED, step_2)
        step_6 = self.step("adversarial-review.md", 6)
        self.assertIn(self.COMPOSED_HELD, step_6)
        self.assertLess(step_6.index("Before accepting a HELD, main checks it against every security invariant"),
                        step_6.index(self.COMPOSED_HELD))
        step_9 = self.step("adversarial-review.md", 9)
        self.assertIn(self.COMPOSED_STEP_9, step_9)
        # The other procedures keep "never another claim's" without the composed-review exception.
        for name in ("code-review.md", "outcome-verification.md"):
            with self.subTest(procedure=name):
                self.assertNotIn("composed review", self.step(name, 2))

    def test_the_single_ticket_spec_as_context_is_gone(self):
        for name, sentence in self.REPLACED:
            with self.subTest(procedure=name, removed=sentence[:50]):
                self.assertNotIn(sentence, self.text(self.REFERENCES / name))
                # Split-test-guards ticket 02 (Acceptance 02.1): in no delegation rule file or entry point either.
                feather_support.assert_absent_in_scope(self, sentence)
        for name in self.REVIEWS + ("plan-review.md", "review-state.md"):
            # S13 (added 2026-10-13) reads the whole spec as context only for a ticket without a READY for its plan in
            # this session; that one sentence is the only place the phrase may return.
            text = self.text(self.REFERENCES / name).replace(self.S13, "")
            with self.subTest(procedure=name, removed="spec as context"):
                self.assertNotIn("spec as context", text)
                self.assertNotIn("spec supplied as context", text)
        # Split-test-guards ticket 02 (Acceptance 02.1): the same in every delegation rule file and entry point.
        texts = {path: text.replace(self.S13, "") for path, text in feather_support.rule_scope_texts().items()}
        for phrase in ("spec as context", "spec supplied as context"):
            with self.subTest(scope=phrase):
                self.assertEqual(feather_support.scope_violations(texts, phrase), [])
        # The kept single-ticket sentence still reads as one: the Plan, its one Claim, and the named-ticket checks.
        self.assertIn("A single named ticket is the plan and its one claim; plan review treats it as a named ticket of "
                      "its spec,", self.text(self.REFERENCES / "plan-review.md"))

    def test_security_critical_briefs_carry_exactly_the_invariants_and_targets_in_the_reading_set(self):
        for name in ("code-review.md", "outcome-verification.md"):
            step = self.step(name, 2)
            with self.subTest(procedure=name):
                self.assertIn(self.KEPT_INVARIANTS + " " + self.SECURITY_CRITICAL, step)
        step = self.step("adversarial-review.md", 2)
        self.assertIn(self.ADVERSARIAL, step)
        self.assertLess(step.index(self.SUPPLY["adversarial-review.md"]), step.index(self.ADVERSARIAL))
        step_3 = self.step("adversarial-review.md", 3)
        self.assertIn(self.KEPT_PROVENANCE + " " + self.APPROVED_PLAN, step_3)

    @classmethod
    def invariant_places(cls):
        places = {name: cls.text(cls.REFERENCES / name) for name in cls.REVIEWS + ("review-state.md",)}
        places["SKILL.md"] = cls.text(config.ROOT / "skills" / "delegation" / "SKILL.md")
        return places

    def test_the_invariants_and_targets_come_from_the_claim_s_own_part_never_another_claim_s(self):
        # S4 as amended: no place takes them from the whole reading set, which for a non-spec plan's claim is the
        # whole plan with the other claims' parts.
        for name, text in self.invariant_places().items():
            for removed in self.REPLACED_SOURCES:
                with self.subTest(place=name, removed=removed):
                    self.assertNotIn(removed, text)
        # Split-test-guards ticket 02 (Acceptance 02.1): the replaced sources, and the one sentence that says where the
        # invariants and targets are written, checked in every delegation rule file and entry point.
        texts = feather_support.rule_scope_texts()
        for removed in (*self.REPLACED_SOURCES, self.SOURCES_REPLACED):
            with self.subTest(scope=removed[:60]):
                self.assertEqual(feather_support.scope_violations(texts, removed), [])
        written_in = {path: len([s for s in re.split(r"(?<=\.) ", text)
                                 if "invariants and test targets" in s and " written in " in s])
                      for path, text in texts.items()}
        self.assertEqual({path: count for path, count in written_in.items() if count}, {feather_support.REVIEW_STATE: 1})
        # Every sentence that says where the invariants and test targets are written names the listed-claim
        # every-claim exception and excludes other claims' invariants and targets. Delegation dedupe ticket 02: review
        # state states it once; each brief writer carries "exactly the claim's own" and points to it.
        for name, text in self.invariant_places().items():
            sentences = [sentence for sentence in re.split(r"(?<=\.) ", text)
                         if "invariants and test targets" in sentence and " written in " in sentence]
            with self.subTest(place=name, part="found"):
                self.assertEqual(len(sentences), 1 if name == "review-state.md" else 0, sentences)
                self.assertNotIn(self.SOURCES_REPLACED, text)
                if name != "review-state.md":
                    self.assertIn("the claim's own", text)
                    self.assertIn("never another claim's", text)
            for sentence in sentences:
                with self.subTest(place=name, sentence=sentence[:60]):
                    self.assertIn(self.SOURCES, sentence)
                    self.assertIn(self.LISTED_EXCEPTION, sentence)
                    self.assertTrue("never another claim's" in sentence or "no other claim's" in sentence, sentence)

    def test_review_state_records_and_confirms_the_reading_set(self):
        bullet = feather_support.review_rules_source("review-state.md#Reading set")
        for sentence in self.READING_SET:
            with self.subTest(sentence=sentence[:60]):
                self.assertIn(sentence, bullet)
        # The bullet sits in Validity and completion, after what a pass covers.
        text = self.text(self.REFERENCES / "review-state.md")
        section = text.split("## Validity and completion", 1)[1].split("\n## ", 1)[0]
        self.assertIn(bullet, section)
        self.assertLess(section.index("- **What a pass covers.**"), section.index("- **Reading set.**"))
        self.assertIn(self.PLAN_REVIEW_READY, self.step("plan-review.md", 5))

    def test_the_implementing_brief_carries_the_same_material(self):
        skill = self.text(config.ROOT / "skills" / "delegation" / "SKILL.md")
        dispatch = skill.split("## Dispatch", 1)[1].split("\n## ", 1)[0]
        for sentence in self.IMPLEMENTING:
            with self.subTest(sentence=sentence[:60]):
                self.assertIn(sentence, dispatch)

    @classmethod
    def unqualified_every_claim_parts(cls, text):
        # Every mention of the parts that hold for every claim, in either number, must be S1's read limit, S4's
        # listed-claim exception or S11's reopening; anything left over names them without a listed-claim limit.
        for qualified in (cls.READ_LIMIT, cls.LISTED_EXCEPTION, cls.REOPENING):
            text = text.replace(qualified, "")
        return re.findall(r"holds? for every claim", text)

    # Split-test-guards ticket 02 (Acceptance 02.1): the unqualified mentions the widened scan finds at the base.
    UNQUALIFIED_EXCEPTIONS = {
        "skills/delegation/references/plan-review.md": feather_support.ScopeException(
            1, "found at the base: the spec checklist's \"a part the spec states holds for every claim\", in step 2's "
               "check of a listed claim's own text (" + feather_support.SCOPE_FOLLOW_UP + ")"),
    }

    @classmethod
    def unqualified_outside_exceptions(cls, texts):
        """Each file whose unqualified mentions differ from what UNQUALIFIED_EXCEPTIONS expects (none elsewhere)."""
        found = {path: len(cls.unqualified_every_claim_parts(text)) for path, text in texts.items()}
        expected = {path: exception.count for path, exception in cls.UNQUALIFIED_EXCEPTIONS.items()}
        return {path: count for path, count in found.items() if count != expected.get(path, 0)}

    def test_every_claim_parts_are_read_only_for_a_listed_claim(self):
        # S1: wherever this rule names the parts that hold for every Claim, it limits them to a Claim a spec lists, or,
        # for the invariants and targets, to a claim a spec or other plan lists (S4).
        # Delegation dedupe ticket 02: review state states the read limit once; the others point to it.
        for name, text in self.invariant_places().items():
            with self.subTest(place=name):
                self.assertEqual(text.count(self.READ_LIMIT), 1 if name == "review-state.md" else 0)
                self.assertEqual(self.unqualified_every_claim_parts(text), [])
        # Split-test-guards ticket 02 (Acceptance 02.1): once at review state, zero in every other delegation rule file
        # and entry point, and no unqualified mention anywhere among them.
        texts = feather_support.rule_scope_texts()
        self.assertEqual(feather_support.scope_violations(texts, self.READ_LIMIT, owner=feather_support.REVIEW_STATE),
                         [])
        self.assertEqual(self.unqualified_outside_exceptions(texts), {})
        claim = feather_support.glossary_entries(self.text(config.ROOT / "CONTEXT.md"))["Claim"]
        # Delegation dedupe 04: the glossary points to review state's Reading set instead of restating the read limit.
        self.assertIn("review state's Reading set", claim)
        self.assertEqual(self.unqualified_every_claim_parts(claim), [])

    def test_the_tracker_note_says_a_spec_line_is_not_a_citation(self):
        line = next(line for line in self.text(config.ROOT / "docs" / "agents" / "issue-tracker.md").splitlines()
                    if line.startswith("- Each ticket starts with"))
        self.assertTrue(line.startswith(self.TRACKER), line)

    # Acceptance items 11 and 12 for this rule, and S12: both READMEs, paired.
    README_BULLETS = (
        # S12: the limit of this rule.
        ("What a review reads", "審查讀什麼",
         "These are instructions to the model: a role can still open the whole spec file, and only its brief keeps it to "
         "the cited parts.",
         "這些是給模型的指示：角色仍可能打開整份 spec 檔案，只有它的 brief 讓它停在被引用的部分。"),
        ("Example", "例子",
         "\"Implement ticket 02\" in a fresh session makes ticket 02 the plan and its one claim, whose reviews read ticket "
         "02 and the parts of `login.md` it cites.",
         "在新 session 中「實作 ticket 02」，則 ticket 02 是計畫，也是它唯一的 claim，它的審查讀 ticket 02 與它引用的 "
         "`login.md` 部分。"),
    )

    # Replaced 0.22.0 README wording: the single ticket's spec as context, and the example's `login.md` as context.
    README_REPLACED = (
        ("reference.md", "with its spec given as context to plan review, code review and outcome verification"),
        ("reference.md", "with `login.md` as context"),
        ("reference.zh-TW.md", "其 spec 作為背景提供給計畫審查、程式碼審查與結果驗證"),
        ("reference.zh-TW.md", "`login.md` 作為背景"),
        # Replaced pre-fix wording (HEAD e26c9d0): the invariants and targets as everything the reading set holds.
        ("reference.md", "exactly those written there"),
        ("reference.zh-TW.md", "恰好就是寫在這組範圍裡的那些"),
        # The unconditional whole-spec sentence S13's exception replaced (HEAD c40d7b6).
        ("reference.md", "The whole spec is read only when the spec itself is the claim;"),
        ("reference.zh-TW.md", "只有 spec 本身就是 claim 時才讀整份 spec；"),
    )

    def test_readmes_state_what_a_review_reads_in_both_languages(self):
        english, chinese = self.reference_bullets("reference.md"), self.reference_bullets("reference.zh-TW.md")
        for label, zh_label, en, zh in self.README_BULLETS:
            with self.subTest(label=label, sentence=en[:50]):
                self.assertIn(en, english[label])
                self.assertIn(zh, chinese[zh_label])
        for name, sentence in self.README_REPLACED:
            with self.subTest(readme=name, removed=sentence[:40]):
                self.assertNotIn(sentence, feather_support.reference_and_readme(name))
        # The new bullet follows the citation definition it relies on.
        for name, citations, reads in (("reference.md", "- **Citations:**", "- **What a review reads:**"),
                                       ("reference.zh-TW.md", "- **引用：**", "- **審查讀什麼：**")):
            text = self.text(feather_support.REFERENCE_FILES[name])
            with self.subTest(readme=name, part="order"):
                self.assertLess(text.index(citations), text.index(reads))


class DraftingSpecTests(unittest.TestCase):
    """0.23.0 ticket 04 (docs/specs/claims-at-implementation.md, Solution's drafting rule, Acceptance items 5 and 6, the
    Claims-table part of item 10 and the parts of items 11 and 12 for these rules, Implementation Decisions "Where the
    rules live" and "Unchanged", S4, S7, S8 and S12): drafting a spec lists no Claims, and when Claims are classified."""

    REFERENCES = config.ROOT / "skills" / "delegation" / "references"

    @classmethod
    def text(cls, path):
        return path.read_text(encoding="utf-8")

    @classmethod
    def plan_review_paragraph(cls, opening):
        text = cls.text(cls.REFERENCES / "plan-review.md")
        return next(block for block in text.split("\n\n") if block.startswith(opening))

    @classmethod
    def classification_paragraph(cls):
        return cls.plan_review_paragraph("Classify every plan's claims by what they change:")

    @classmethod
    def security_analysis_paragraph(cls):
        return cls.plan_review_paragraph("In auto, a plan with a Security-critical claim gets a security analysis")

    @classmethod
    def reference_bullets(cls, name):
        text = cls.text(feather_support.REFERENCE_FILES[name])
        start, end = feather_support.REFERENCE_RULE_BOUNDS[name]
        return dict(feather_support.readme_rule_bullets(text, start, end))

    @classmethod
    def reference_security_section(cls, name):
        heading = {"reference.md": "### Security-critical work", "reference.zh-TW.md": "### 安全關鍵工作"}[name]
        return cls.text(feather_support.REFERENCE_FILES[name]).split(heading, 1)[1].split("\n### ", 1)[0]

    # Acceptance item 5: the drafting rule, stated in plan review.
    DRAFTING = "When main drafts a spec for the user, it lists no claims and cuts none unless the user asks."

    # Acceptance item 5 and S7: marking when written covers only a plan main proposes itself, whatever its form.
    NARROWED = (
        "Main marks each Security-critical claim in a plan it proposes itself, such as one for Unplanned work, when it "
        "writes that plan; a plan main writes because Unplanned work needs one is a plan main proposes itself, whatever "
        "its form."
    )

    # Acceptance item 5: a spec main drafts is classified before the Plan's first plan review.
    DRAFTED_SPEC = (
        "A spec main drafts is not a plan main proposes itself: its claims are classified before the plan's first plan "
        "review, as for any plan the user wrote."
    )

    # Kept: the timing for every other plan.
    # Delegation dedupe ticket 02, H7.
    OTHER_PLANS = (
        "For any other plan, including one whose claims were not classified when it was written, such as a spec or "
        "ticket the user wrote or a conversation plan, main classifies its claims before the first plan review of that "
        "plan in the session or, for implemented work, before its code review."
    )

    # S8: classification reads the whole spec, unlike a claim's reviews.
    WHOLE_SPEC = (
        "Classifying a ticket's claim reads the ticket and, when it belongs to a spec, its whole spec, as plan review's "
        "checklist does, not only the claim's reading set."
    )

    # S7 (amended 2026-10-13): off mode classifies before dispatching or starting the implementation, main's own work
    # included, and an executor's reported Security-critical change is routed.
    # Delegation dedupe ticket 02: plan review points to the delegation skill, which states both rules (SKILL_OFF_MODE
    # and SKILL_EXECUTOR_REPORT below). Delegation rule conflicts ticket 03 (P2, S4.3): the pointer covers only where
    # Security-critical work goes, and the off-mode timing stays the delegation skill's own (SKILL_OFF_MODE).
    OFF_MODE = ("In either mode, for where Security-critical work goes, read the [delegation skill](../SKILL.md)'s "
                "Select and prepare and follow it.")
    EXECUTOR_REPORT = OFF_MODE

    SKILL_OFF_MODE = (
        "A Security-critical claim is a claim whose outcome includes a Security-critical change; classify claims as "
        "[plan review](references/plan-review.md) describes, in off mode too, before dispatching or starting their "
        "implementation, main's own work included."
    )
    SKILL_EXECUTOR_REPORT = "In off mode too, a Security-critical change an executor reports goes to security-executor."

    # The dispatch-only off-mode wording S7's amendment replaced (HEAD c40d7b6).
    OFF_MODE_REPLACED = (
        ("plan-review.md", "In off mode, main classifies before dispatching the implementation"),
        ("SKILL.md", "in off mode too, before dispatching their implementation."),
        # Delegation rule conflicts ticket 03 (P2): plan review no longer points to the skill for when claims are
        # classified, since the skill points to plan review for how.
        ("plan-review.md", "for when main classifies claims"),
    )

    # Replaced 0.22.0 wording: marking in any plan main writes.
    REPLACED = "Main marks each Security-critical claim in a plan it writes."

    def test_plan_review_states_the_drafting_rule_and_the_narrowed_marking_rule(self):
        paragraph = self.classification_paragraph()
        for sentence in (self.DRAFTING, self.NARROWED, self.DRAFTED_SPEC, self.OTHER_PLANS, self.WHOLE_SPEC,
                         self.OFF_MODE, self.EXECUTOR_REPORT):
            with self.subTest(sentence=sentence[:60]):
                self.assertIn(sentence, paragraph)
        self.assertNotIn(self.REPLACED, self.text(self.REFERENCES / "plan-review.md"))
        # Split-test-guards ticket 02 (Acceptance 02.1): in no delegation rule file or entry point either.
        feather_support.assert_absent_in_scope(self, self.REPLACED)
        # The drafted spec is classified as the other plans are, so its rule precedes theirs.
        self.assertLess(paragraph.index(self.NARROWED), paragraph.index(self.DRAFTING))
        self.assertLess(paragraph.index(self.DRAFTED_SPEC), paragraph.index(self.OTHER_PLANS))

    def test_the_delegation_skill_keeps_off_mode_classification_and_routes_reported_changes(self):
        skill = self.text(config.ROOT / "skills" / "delegation" / "SKILL.md")
        paragraph = next(block for block in skill.split("\n\n")
                         if block.startswith("For requested security analysis or a Security-critical change,"))
        self.assertIn(self.SKILL_OFF_MODE, skill)
        self.assertIn(self.SKILL_EXECUTOR_REPORT, paragraph)

    def test_off_mode_classification_covers_starting_main_s_own_work(self):
        # S7 as amended: the dispatch-only wording is gone from both places that stated it.
        texts = {"plan-review.md": self.text(self.REFERENCES / "plan-review.md"),
                 "SKILL.md": self.text(config.ROOT / "skills" / "delegation" / "SKILL.md")}
        for name, sentence in self.OFF_MODE_REPLACED:
            with self.subTest(place=name, removed=sentence[:50]):
                self.assertNotIn(sentence, texts[name])
                # Split-test-guards ticket 02 (Acceptance 02.1): in no delegation rule file or entry point either.
                feather_support.assert_absent_in_scope(self, sentence)
        self.assertIn(self.OFF_MODE, self.classification_paragraph())
        skill = self.text(config.ROOT / "skills" / "delegation" / "SKILL.md")
        self.assertIn(self.SKILL_OFF_MODE, skill)
        self.assertIn(self.SKILL_EXECUTOR_REPORT, skill)

    # S4, writing side: accepted controls and test targets go where the claim's reading set reaches.
    WRITTEN_INTO_THE_CLAIM = (
        "Main writes each such security invariant into the claim's own acceptance or a part of a spec the claim cites, "
        "and each test target into the claim's own text or a part it cites, not into another part of the named spec, so "
        "that both are in the claim's reading set, as [review state](review-state.md)'s Reading set describes."
    )

    # Acceptance item 6 and Implementation Decisions "Unchanged": timing, invariants and the approval step are kept.
    SECURITY_ANALYSIS_KEPT = (
        "In auto, a plan with a Security-critical claim gets a security analysis before its plan review.",
        "Main dispositions every finding into the plan, turning each accepted control into a security invariant in the "
        "acceptance of each Security-critical claim it applies to,",
        "Plan review then receives the revised plan; security analysis and plan review stay separate assignments, and "
        "neither runs inside the other.",
        "The user's approval then follows step 5: a disposition that adds a security invariant or otherwise materially "
        "changes the plan's outcome, scope or acceptance needs the user's approval of the revised plan, while a plan the "
        "analysis leaves unchanged keeps the user's earlier agreement.",
        "Security analysis reopens only for a new trust boundary, a changed attacker capability or a materially revised "
        "control, and then covers only what changed, before plan review runs again.",
    )

    def test_security_analysis_writes_its_controls_where_the_claim_reads_them(self):
        paragraph = self.security_analysis_paragraph()
        for sentence in (self.WRITTEN_INTO_THE_CLAIM,) + self.SECURITY_ANALYSIS_KEPT:
            with self.subTest(sentence=sentence[:60]):
                self.assertIn(sentence, paragraph)
        # Written while dispositioning, before plan review receives the revised plan and before the approval.
        self.assertLess(paragraph.index(self.SECURITY_ANALYSIS_KEPT[1]), paragraph.index(self.WRITTEN_INTO_THE_CLAIM))
        self.assertLess(paragraph.index(self.WRITTEN_INTO_THE_CLAIM), paragraph.index(self.SECURITY_ANALYSIS_KEPT[2]))
        # Where Acceptance item 6's looser place differs, S4 governs: the procedure never names the looser place.
        self.assertNotIn("written into the named ticket or spec", paragraph)

    # Acceptance item 10, the Claims-table part.
    TRACKER = "A spec lists claims in a Claims table only when the user asks; its tickets then mirror that table."
    TRACKER_REPLACED = "A spec may also list its claims in a Claims table; its tickets then mirror that table."

    def test_the_tracker_note_lists_a_claims_table_only_when_the_user_asks(self):
        text = self.text(config.ROOT / "docs" / "agents" / "issue-tracker.md")
        line = next(line for line in text.splitlines() if line.startswith("- Each ticket starts with"))
        self.assertIn(self.TRACKER, line)
        self.assertNotIn(self.TRACKER_REPLACED, text)

    # Replaced README wording: marking in any plan main writes.
    README_REPLACED = (
        ("reference.md", "Main marks each Security-critical claim in a plan it writes"),
        ("reference.zh-TW.md", "主 Agent 會在自己寫的計畫中標出每個安全關鍵 claim"),
        # S7 as amended: the dispatch-only off-mode timing (HEAD c40d7b6).
        ("reference.md", "in `off` before dispatching their implementation."),
        ("reference.zh-TW.md", "`off` 下則在派出實作前分類。"),
    )

    def test_readmes_state_the_drafting_rule_and_when_claims_are_classified_in_both_languages(self):
        # Delegation dedupe 04: the reference explains drafting and classification and links to the plan-review
        # procedure, so only the absence of the replaced wording is pinned here.
        for name, sentence in self.README_REPLACED:
            with self.subTest(readme=name, removed=sentence[:40]):
                self.assertNotIn(sentence, feather_support.reference_and_readme(name))

    # S12: the drafting bullet sits under the section intro that states these rules are instructions to main.
    def test_the_drafting_bullet_sits_under_the_stated_limits(self):
        for name, intro, bullet in (
                ("reference.md", "These rules are instructions to main, not enforced by any tool;", "- **Drafting a spec:**"),
                ("reference.zh-TW.md", "這些規則是給主 Agent 的指示，沒有任何工具強制執行；", "- **草擬 spec：**")):
            section = ClaimsAtImplementationTests.reference_section(name)
            with self.subTest(readme=name):
                self.assertIn(intro, section)
                self.assertIn(bullet, section)

    # Re-checked against the procedures after this ticket: a plan main proposes itself, and off-mode timing.
    GLOSSARY = {
        "Security-critical claim": (
            # Delegation dedupe 04: the entry points to the procedures that state when main identifies the Claim.
            "When main identifies it, and where its implementation goes, are stated in the plan-review procedure and the "
            "delegation skill's Select and prepare.",
            "A spec main drafts at the user's request is not a Plan main proposes itself.",
        ),
        "Claim": ("A spec lists Claims only when the user asked for them.",),
    }

    def test_glossary_entries_match_the_procedures_after_this_ticket(self):
        entries = feather_support.glossary_entries(self.text(config.ROOT / "CONTEXT.md"))
        for term, sentences in self.GLOSSARY.items():
            for sentence in sentences:
                with self.subTest(term=term, sentence=sentence[:60]):
                    self.assertIn(sentence, entries[term])


class DeviationScopeTests(unittest.TestCase):
    """0.23.0 ticket 05 (docs/specs/claims-at-implementation.md, Solution's implementation paragraph, Acceptance item 7
    and the parts of items 11 and 12 for these rules, Implementation Decisions "Deviation scope", "Where the rules live"
    and "Unchanged", Out of Scope item 4, S5, S9, S10, S11 and S12): the review after a material deviation in a Plan of
    tickets, and updating the spec after an agreed change."""

    REFERENCES = config.ROOT / "skills" / "delegation" / "references"

    @classmethod
    def text(cls, path):
        return path.read_text(encoding="utf-8")

    @classmethod
    def bullet(cls, label):
        return feather_support.review_rules_source(f"review-state.md#{label}")

    @classmethod
    def step(cls, name, number):
        return next(line for line in cls.text(cls.REFERENCES / name).splitlines() if line.startswith(f"{number}. "))

    @classmethod
    def reference_bullets(cls, name):
        text = cls.text(feather_support.REFERENCE_FILES[name])
        start, end = feather_support.REFERENCE_RULE_BOUNDS[name]
        return dict(feather_support.readme_rule_bullets(text, start, end))

    # Acceptance item 7, S9, S10 and S5, and Implementation Decisions "Deviation scope": review state, beside its
    # claim-change rule.
    DEVIATION_SCOPE = {
        # Acceptance item 7 and S9: the changed tickets, the tickets they block, and tickets sharing a file, trust
        # boundary or security invariant with a changed ticket.
        "scope": "For a plan that is tickets of a spec, a single named ticket included, the review of the revised plan "
                 "after a material deviation (read the [plan-review procedure](plan-review.md)'s step 5 and follow it) "
                 "covers the changed "
                 "tickets and the tickets they block, and also every ticket that shares a file, a trust boundary or a "
                 "security invariant with a changed ticket.",
        # Acceptance item 7 (outcome added on 2026-10-13 by the user's decision): the checklist only when the change
        # touches the spec's stated outcome, scope, decisions or invariants, and losing coverage touches the outcome.
        "checklist": "It runs the spec checklist again only when the change touches the spec's stated outcome, scope, "
                     "decisions or invariants; a change that stops the tickets covering the spec's outcome touches the "
                     "spec's outcome, so the checklist, its coverage part included, runs again: read the [plan-review "
                     "procedure](plan-review.md)'s checklist and follow it.",
        # S2's check is kept in every review.
        "citations": "Every plan review over tickets of a spec, a narrowed one included, still checks that each of the "
                     "spec's security invariants is cited by at least one of its tickets: read the [plan-review "
                     "procedure](plan-review.md)'s checklist and follow it.",
        # S10: main states why, and the analyst receives the spec and may require the checklist.
        "why": "When main judges that a change does not touch the spec's stated outcome, scope, decisions or invariants, "
               "it states why in the plan-review brief and in its report; the brief still supplies the spec, and analyst "
               "may require the checklist, which then runs before the revised plan can be READY.",
        # S5: an unauthorised change to a recorded reading set is a material deviation.
        "reading set": "A change to a claim's recorded reading set that the user did not authorise is a material "
                       "deviation, as Reading set describes, and that claim's ticket counts as a changed ticket.",
        # S10: security analysis reopens under its existing triggers first, and the citation part covers every ticket.
        "security": "A deviation that adds or changes a security control or invariant reopens security analysis under its "
                    "existing triggers, as [plan review](plan-review.md) describes, before the narrowed plan review, and "
                    "that plan review also runs the checklist's citation part over all of the plan's tickets.",
        # Implementation Decisions "Deviation scope": the completed-call and coverage rules.
        "completed": "The narrowing follows Completed calls and coverage: the review is narrowed only when the plan's "
                     "previous plan-review call completed, and after a call that did not complete, the next call reviews "
                     "the whole plan.",
        # Out of Scope item 4: counts, the Stop threshold and the approval step are unchanged.
        "unchanged": "For the count, the Stop threshold and the user's approval of the revised plan, read the "
                     "[plan-review procedure](plan-review.md)'s step 5 and follow it.",
    }

    # Acceptance item 7 and S11: the spec-update rule.
    SPEC_UPDATES = {
        "tickets govern": "Once tickets are cut, they govern implementation.",
        "update": "After an agreed change to the spec's stated outcome, scope, decisions or invariants, such as one a "
                  "deviation or a claim change brings, main updates the spec with the user's authorisation, so that later "
                  "checklist checks and other sessions read the agreed version.",
        "reopen": "An agreed change to a spec part a claim cites, or to a part the spec states holds for every claim, "
                  "reopens the READY, APPROVED, CONFIRMED and HELD of every claim that cites or reads it, as a change to "
                  "its acceptance does under User decisions, and main records each such claim's changed reading set "
                  "before its next dispatch, as Reading set describes.",
    }

    # Plan review step 5 points to the scope rather than restating it.
    STEP_5_POINTER = ("For a plan that is tickets of a spec, what that review covers, and when security analysis and the "
                      "spec checklist run again, is as [review state](review-state.md)'s Deviation scope describes.")

    # Kept statements this ticket relies on: each pin fails if the statement is removed (Out of Scope item 4).
    KEPT = {
        "plan-review.md#5": (
            "a material deviation stops dependent work for another review of the revised plan, counted from the reset of "
            "the last automatic READY, or from the unchanged count after an explicit READY that cleared a stop, and the "
            "user's approval.",
            # Delegation dedupe ticket 02: a pointer to the one rule.
            # Delegation rule conflicts ticket 01 (A).
            "Whether that review needs the user's own express request for another call follows [review "
            "state](review-state.md)'s Next automatic call.",
            "A deviation is material when it changes the plan's outcome, scope or acceptance; in addition, discovering a "
            "security control or invariant the plan lacks is a material deviation.",
        ),
        "plan-review.md#security analysis": (
            "Security analysis reopens only for a new trust boundary, a changed attacker capability or a materially "
            "revised control, and then covers only what changed, before plan review runs again.",
            "The security analysis is not counted, as [review state](review-state.md)'s Not counted describes.",
        ),
        "review-state.md#Completed calls and coverage": (
            "Only a completed review establishes coverage.",
            "After a call that did not complete, the next call reviews the claim's full scope from its base revision (for "
            "plan review, the whole plan), carrying any partial findings as evidence, not as coverage.",
            "Every attempted call still counts as under What counts as a call, and the budgets are unchanged.",
        ),
        "review-state.md#Reading set": (
            "A change the user did not authorise is a material deviation: read the [plan-review procedure](plan-review.md)'s step 5 and follow it; after a change the user authorises, "
            "main records the changed reading set before the claim's next dispatch.",
        ),
        "review-state.md#Claim changes": (
            "Main edits a spec or ticket for it only after the user authorises it, keeping a mapping from old claims to "
            "new ones and the unresolved blockers each carries.",
        ),
        "review-state.md#Resolution": (
            "otherwise the value the loaded user guidance states; otherwise 2.",
        ),
        "review-state.md#Commit and completion": ("This is the acceptance gate.",),
        "review-state.md": ("Counts are per session;",),
    }

    @classmethod
    def place(cls, name):
        path, _, part = name.partition("#")
        if path == "plan-review.md" and part == "5":
            return cls.step(path, 5)
        if path == "plan-review.md" and part == "security analysis":
            return DraftingSpecTests.security_analysis_paragraph()
        return feather_support.review_rules_source(name)

    def test_review_state_states_the_deviation_scope_beside_its_claim_change_rule(self):
        bullet = self.bullet("Deviation scope")
        self.assertTrue(bullet.startswith("- **Deviation scope.** " + self.DEVIATION_SCOPE["scope"]), bullet[:120])
        for part, sentence in self.DEVIATION_SCOPE.items():
            with self.subTest(part=part):
                self.assertIn(sentence, bullet)
        # Main's stated reason follows the rule it explains.
        self.assertLess(bullet.index(self.DEVIATION_SCOPE["checklist"]), bullet.index(self.DEVIATION_SCOPE["why"]))
        # The trigger no longer leaves out the spec's outcome, in the rule or in main's stated reason.
        self.assertNotIn("the spec's stated scope, decisions or invariants", bullet)
        self.assertEqual(bullet.count("scope, decisions or invariants"),
                         bullet.count("the spec's stated outcome, scope, decisions or invariants"))
        self.assertEqual(bullet.count("the spec's stated outcome, scope, decisions or invariants"), 2)

    def test_review_state_states_the_spec_update_rule(self):
        bullet = self.bullet("Spec updates")
        self.assertTrue(bullet.startswith("- **Spec updates.** " + self.SPEC_UPDATES["tickets govern"]), bullet[:120])
        for part, sentence in self.SPEC_UPDATES.items():
            with self.subTest(part=part):
                self.assertIn(sentence, bullet)

    def test_the_new_rules_sit_beside_the_claim_change_rule(self):
        text = self.text(self.REFERENCES / "review-state.md")
        section = text.split("## Resumed sessions and plan changes", 1)[1].split("\n## ", 1)[0]
        labels = [line.split("**", 2)[1] for line in section.splitlines() if line.startswith("- **")]
        index = labels.index("Claim changes.")
        self.assertEqual(labels[index:index + 3], ["Claim changes.", "Deviation scope.", "Spec updates."])

    def test_plan_review_step_5_points_to_the_deviation_scope(self):
        step = self.step("plan-review.md", 5)
        self.assertIn(self.STEP_5_POINTER, step)
        # The pointer follows the sentence that sends a material deviation to another review.
        self.assertLess(step.index(self.KEPT["plan-review.md#5"][0]), step.index(self.STEP_5_POINTER))

    def test_kept_rules_stay(self):
        for name, sentences in self.KEPT.items():
            for sentence in sentences:
                with self.subTest(place=name, sentence=sentence[:60]):
                    self.assertIn(sentence, self.place(name))

    def test_the_every_claim_parts_wording_keeps_the_listed_claim_limit(self):
        # S1 as ticket 03 pins it: every mention of the parts that hold for every claim in review state, the Spec
        # updates bullet's included, is qualified by the read limit, S4's listed-claim exception or S11's reopening.
        text = self.text(self.REFERENCES / "review-state.md")
        self.assertEqual(ReadingSetTests.unqualified_every_claim_parts(text), [])
        # Split-test-guards ticket 02 (Acceptance 02.1): and in every other delegation rule file and entry point.
        self.assertEqual(ReadingSetTests.unqualified_outside_exceptions(feather_support.rule_scope_texts()), {})
        self.assertIn(ReadingSetTests.REOPENING, self.bullet("Spec updates"))

    # Acceptance item 11 for these rules, and S12: both READMEs, paired.
    README_BULLETS = (
        # S12: the limits of these rules.
        ("Deviations in tickets", "ticket 的偏離",
         "These are instructions to the model: main judges which tickets a change touches and whether it touches the "
         "spec, and the checklist otherwise runs only at plan review, on the text as written then.",
         "這些是給模型的指示：哪些 ticket 受變動影響、變動是否觸及 spec，由主 Agent 判斷；除此之外，檢查清單只在計畫審查時執行，"
         "看的是當時寫下的文字。"),
    )

    def test_readmes_state_the_deviation_and_spec_update_rules_in_both_languages(self):
        english, chinese = self.reference_bullets("reference.md"), self.reference_bullets("reference.zh-TW.md")
        for label, zh_label, en, zh in self.README_BULLETS:
            with self.subTest(label=label, sentence=en[:50]):
                self.assertIn(en, english[label])
                self.assertIn(zh, chinese[zh_label])
        # The deviation trigger no longer leaves out the spec's outcome.
        for label, removed in (("Deviations in tickets", "the spec's stated scope, decisions or invariants"),
                               ("ticket 的偏離", "spec 明定的範圍、決定或不變條件")):
            bullets = english if label == "Deviations in tickets" else chinese
            with self.subTest(label=label, removed=removed):
                self.assertNotIn(removed, bullets[label])
        # The new bullets follow the claim-change bullet, under the section intro that states its limits (S12).
        for name, intro, bullets in (
                ("reference.md", "These rules are instructions to main, not enforced by any tool;",
                 ("- **Claim changes:**", "- **Deviations in tickets:**", "- **Spec updates:**")),
                ("reference.zh-TW.md", "這些規則是給主 Agent 的指示，沒有任何工具強制執行；",
                 ("- **修改 claim：**", "- **ticket 的偏離：**", "- **更新 spec：**"))):
            section = ClaimsAtImplementationTests.reference_section(name)
            with self.subTest(readme=name):
                self.assertIn(intro, section)
                positions = [section.index(bullet) for bullet in bullets]
                self.assertEqual(positions, sorted(positions))


class LeasesComponentTests(unittest.TestCase):
    """Checkout leases ticket 06: `leases` is a third independent setup component, off by default."""

    BEGIN = "<!-- cc-feather:leases:begin -->"
    END = "<!-- cc-feather:leases:end -->"

    def setUp(self):
        skip_fsync(self)
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(os.path.realpath(self.temp.name))
        self.project = self.root / "project"
        self.home = self.root / "claude-home"
        self.project.mkdir()
        self.home.mkdir()
        self.guidance = self.project / "CLAUDE.md"
        self.state = self.project / ".claude" / "cc-feather" / "state.json"

    def call(self, command, *extra, scope="project"):
        args = [command, "--project", str(self.project), "--scope", scope, "--claude-home", str(self.home), *extra]
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            code = config.main(args)
        return code, json.loads(output.getvalue())

    def apply(self, command, *extra):
        code, preview = self.call(command, *extra)
        self.assertEqual((code, preview["status"]), (0, "preview"), preview)
        code, result = self.call(command, *extra, "--apply", "--expected-plan", preview["plan_id"])
        self.assertEqual((code, result["status"]), (0, "applied"), result)
        return result

    def records(self):
        return json.loads(self.state.read_bytes())["components"]

    def files(self):
        return {str(path.relative_to(self.root)): path.read_bytes()
                for path in sorted(self.root.rglob("*")) if path.is_file() and "backups" not in path.parts}

    def block(self):
        return config._leases_policy()

    def test_template_holds_one_marked_block(self):
        text = (config.ROOT / "templates" / "leases.md").read_text(encoding="utf-8")
        self.assertTrue(text.startswith(self.BEGIN + "\n"), text[:80])
        self.assertTrue(text.rstrip("\n").endswith(self.END))
        self.assertEqual(self.block(), text.rstrip("\n"))

    def test_default_check_and_show_report_leases_not_installed(self):
        for command in ("check", "show"):
            with self.subTest(command=command):
                code, result = self.call(command)
                self.assertEqual(code, 0, result)
                self.assertEqual(set(result["components"]), {"handoff", "delegation", "leases"})
                self.assertEqual(result["components"]["leases"], {"installed": False, "status": "ok", "issues": []})
                self.assertFalse(result["installed"])

    def test_install_both_does_not_install_leases(self):
        code, preview = self.call("install", "--component", "both")
        self.assertEqual(code, 0, preview)
        self.assertFalse(preview["components"]["leases"]["installed"])
        self.apply("install", "--component", "both")
        self.assertEqual(set(self.records()), {"handoff", "delegation"})
        self.assertNotIn(self.BEGIN, self.guidance.read_text(encoding="utf-8"))
        result = self.call("check")[1]
        self.assertFalse(result["components"]["leases"]["installed"])
        self.assertTrue(result["components"]["handoff"]["installed"])
        self.assertTrue(result["components"]["delegation"]["installed"])

    def test_default_mutation_component_is_still_delegation(self):
        code, preview = self.call("install")
        self.assertEqual(code, 0, preview)
        self.assertEqual(preview["component"], "delegation")
        self.apply("install")
        self.assertEqual(set(self.records()), {"delegation"})
        self.assertNotIn(self.BEGIN, self.guidance.read_text(encoding="utf-8"))

    def test_install_update_remove_leases_leaves_handoff_and_delegation_untouched(self):
        self.guidance.write_text("User guidance\n", encoding="utf-8")
        self.apply("install", "--component", "both")
        text = self.guidance.read_text(encoding="utf-8")
        others = self.records()
        roles = {path.name: path.read_bytes() for path in (self.project / ".claude" / "agents").iterdir()}
        self.apply("install", "--component", "leases")
        installed = self.guidance.read_text(encoding="utf-8")
        self.assertEqual(installed, text + self.block() + "\n")
        records = self.records()
        self.assertEqual({name: records[name] for name in others}, others)
        self.assertEqual(set(records), {"handoff", "delegation", "leases"})
        self.assertEqual(set(records["leases"]), {"block_hash", "added_before", "added_after"})
        self.assertEqual({path.name: path.read_bytes() for path in (self.project / ".claude" / "agents").iterdir()},
                         roles)
        result = self.call("check")[1]
        self.assertEqual(result["status"], "ok", result)
        self.assertEqual({name: entry["installed"] for name, entry in result["components"].items()},
                         {"handoff": True, "delegation": True, "leases": True})
        # Update rewrites only the leases block from the current template.
        changed = self.block().replace("# Feather checkout leases", "# Feather checkout leases, revised")
        with mock.patch.object(config, "_leases_policy", return_value=changed):
            self.apply("update", "--component", "leases")
        self.assertEqual(self.guidance.read_text(encoding="utf-8"), text + changed + "\n")
        self.assertEqual({name: self.records()[name] for name in others}, others)
        with mock.patch.object(config, "_leases_policy", return_value=changed):
            self.apply("remove", "--component", "leases")
        self.assertEqual(self.guidance.read_text(encoding="utf-8"), text)
        self.assertEqual(self.records(), others)
        self.assertEqual({path.name: path.read_bytes() for path in (self.project / ".claude" / "agents").iterdir()},
                         roles)

    def test_both_operations_leave_an_installed_leases_component_alone(self):
        self.apply("install", "--component", "leases")
        lease_record = self.records()["leases"]
        self.apply("install", "--component", "both")
        self.apply("update", "--component", "both")
        self.assertEqual(self.records()["leases"], lease_record)
        self.apply("remove", "--component", "both")
        self.assertEqual(self.records(), {"leases": lease_record})
        self.assertEqual(self.guidance.read_text(encoding="utf-8"), self.block() + "\n")

    def test_leases_only_installation_keeps_installed_flag_and_both_meaning(self):
        self.apply("install", "--component", "leases")
        self.assertEqual(set(self.records()), {"leases"})
        self.assertEqual(self.guidance.read_text(encoding="utf-8"), self.block() + "\n")
        result = self.call("check")[1]
        # The top-level flag still says whether the scope holds any managed component.
        self.assertTrue(result["installed"])
        self.assertEqual({name: entry["installed"] for name, entry in result["components"].items()},
                         {"handoff": False, "delegation": False, "leases": True})
        self.assertEqual(result["review_mode"], "off")
        # `both` still means handoff and delegation: neither is installed, so update and remove refuse and change nothing.
        before = self.files()
        for command in ("update", "remove"):
            with self.subTest(command=command):
                code, error = self.call(command, "--component", "both")
                self.assertEqual(code, 2, error)
                self.assertIn("handoff and delegation components are not installed", error["error"])
                self.assertEqual(self.files(), before)
        self.apply("remove", "--component", "leases")
        self.assertFalse(self.guidance.exists())
        self.assertFalse(self.state.exists())
        self.assertFalse(self.call("check")[1]["installed"])

    def test_single_leases_component_must_match_its_installation_state(self):
        code, error = self.call("update", "--component", "leases")
        self.assertEqual(code, 2)
        self.assertIn("project leases component is not installed", error["error"])
        code, error = self.call("remove", "--component", "leases")
        self.assertEqual(code, 2)
        self.apply("install", "--component", "leases")
        code, error = self.call("install", "--component", "leases")
        self.assertEqual(code, 2)
        self.assertIn("project leases component is already installed; use update", error["error"])
        for command in ("model", "review"):
            with self.subTest(command=command):
                code, error = self.call(command, "--component", "leases", "--review-mode", "auto")
                self.assertEqual(code, 2)

    def test_edited_or_unowned_leases_block_is_a_conflict_of_that_component_only(self):
        self.apply("install", "--component", "both")
        self.guidance.write_text(self.guidance.read_text(encoding="utf-8") + self.BEGIN + "\nMine\n" + self.END + "\n",
                                 encoding="utf-8")
        result = self.call("check")[1]
        self.assertEqual(result["components"]["leases"]["status"], "conflict")
        self.assertIn("unowned leases guidance block already exists", result["components"]["leases"]["issues"][0])
        self.assertEqual(result["components"]["handoff"]["status"], "ok")
        self.assertEqual(result["components"]["delegation"]["status"], "ok")
        code, error = self.call("install", "--component", "leases")
        self.assertEqual(code, 2)
        self.assertIn("unowned leases guidance block already exists", error["error"])
        # Both ignores the leases markers entirely.
        self.apply("update", "--component", "both")

    def test_edited_installed_leases_block_blocks_its_update_and_removal(self):
        self.apply("install", "--component", "leases")
        self.guidance.write_text(self.guidance.read_text(encoding="utf-8").replace("Feather", "Edited", 1),
                                 encoding="utf-8")
        self.assertEqual(self.call("check")[1]["components"]["leases"]["status"], "conflict")
        for command in ("update", "remove"):
            with self.subTest(command=command):
                code, error = self.call(command, "--component", "leases")
                self.assertEqual(code, 2)
                self.assertIn("managed leases guidance block changed or missing", error["error"])

    def test_state_schema_accepts_leases_and_still_rejects_others(self):
        self.apply("install", "--component", "leases")
        state = json.loads(self.state.read_bytes())
        self.assertEqual(state["version"], config.VERSION)
        for components in ({**state["components"], "other": state["components"]["leases"]},
                           {"leases": {**state["components"]["leases"], "choices": {}}}):
            with self.subTest(components=sorted(components)):
                self.state.write_text(json.dumps({**state, "components": components}), encoding="utf-8")
                code, error = self.call("check")
                self.assertEqual(code, 2)
                self.assertIn("schema", error["error"])

    def test_user_scope_installs_leases(self):
        code, preview = self.call("install", "--component", "leases", scope="user")
        self.assertEqual(code, 0, preview)
        code, result = self.call("install", "--component", "leases", "--apply", "--expected-plan",
                                 preview["plan_id"], scope="user")
        self.assertEqual(code, 0, result)
        self.assertIn(self.BEGIN, (self.home / "CLAUDE.md").read_text(encoding="utf-8"))
        self.assertFalse(self.guidance.exists())
        self.assertTrue(self.call("check", scope="user")[1]["components"]["leases"]["installed"])


# The commit whose configuration tool and templates are 0.53.0's, the last release that saved and rendered Auto land.
RELEASE_0_53_0 = "7eba237"


def load_release_0_53_0_tool(directory: Path) -> types.ModuleType:
    """0.53.0's scripts/feather_config.py, with the templates it reads, exported from Git into directory and loaded
    under its own name, so its saved states and renderings are 0.53.0's exact bytes. Skips without that history."""
    try:
        result = subprocess.run(["git", "-C", str(config.ROOT), "archive", "--format=tar", RELEASE_0_53_0,
                                 "scripts/feather_config.py", "templates"], capture_output=True, check=False, timeout=60)
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise unittest.SkipTest(f"git archive {RELEASE_0_53_0} failed: {exc}")
    if result.returncode != 0:
        raise unittest.SkipTest(f"{RELEASE_0_53_0} is not available: {result.stderr.decode('utf-8', 'replace').strip()}")
    with tarfile.open(fileobj=io.BytesIO(result.stdout)) as archive:
        members = [member for member in archive.getmembers()
                   if member.name == "scripts/feather_config.py" or member.name.startswith("templates/")]
        archive.extractall(directory, members=members, filter="data")
    spec = importlib.util.spec_from_file_location("feather_config_0_53_0", directory / "scripts" / "feather_config.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class RetiredAutoLandTests(unittest.TestCase):
    """Remove-auto-land ticket 02 (docs/specs/remove-auto-land.md, Acceptance 02.1 to 02.6, security invariants S1 and
    S5): the Auto land command, procedure and template are gone; the configuration tool has no --auto-land, renders no
    Auto land text and reports neither auto_land nor auto_land_set; it still reads a state 0.53.0 saved with Auto land,
    the exact bytes 0.53.0 writes, warns that the setting is retired and that setup update removes it, and removes the
    key and the text only together, from a block it verified as its own rendering; writes that keep the block keep both;
    an edited block is a conflict; Auto land text outside the block is neither touched nor warned about; a project
    migration that removes `off` names a user scope that still saves `on`; a second migration changes nothing, and a
    state without Auto land is unaffected. The fixtures are 0.53.0's own tool and templates, exported from Git into a
    temporary directory, writing into a temporary configuration root.

    Moved and adapted from test_feather_auto_land, which this ticket deleted: the manifest and template pins, the
    rendering without a setting, the refused option, the malformed saved value, the writes that keep the setting, the
    rollback, the session export and the hand-written sentence, each marked where it is."""

    setUp = FeatherConfigTests.setUp
    call = FeatherConfigTests.call
    apply = FeatherConfigTests.apply

    @classmethod
    def setUpClass(cls):
        release_dir = tempfile.TemporaryDirectory()
        cls.addClassCleanup(release_dir.cleanup)
        cls.release = load_release_0_53_0_tool(Path(os.path.realpath(release_dir.name)))

    # The frozen copy's openings: 0.53.0's paragraph for a saved `on` and sentence for a project `off`.
    ON_OPENING = {"project": "Auto land is on in this project; this overrides broader Feather guidance.",
                  "user": "Auto land is on."}
    OFF_SENTENCE = "Auto land is off in this project; this overrides broader Feather guidance."

    def files(self):
        return {str(path): path.read_bytes() for path in sorted(self.root.rglob("*"))
                if path.is_file() and "backups" not in path.parts}

    def old(self, command, scope="project", *extra):
        """Apply a command with 0.53.0's tool against the same configuration root."""
        def run(*args):
            output = io.StringIO()
            with contextlib.redirect_stdout(output):
                code = self.release.main([command, "--project", str(self.project), "--scope", scope,
                                          "--claude-home", str(self.home), *extra, *args])
            return code, json.loads(output.getvalue())
        code, preview = run()
        self.assertEqual((code, preview["status"]), (0, "preview"), preview)
        code, result = run("--apply", "--expected-plan", preview["plan_id"])
        self.assertEqual((code, result["status"]), (0, "applied"), result)
        return result

    def guidance(self, scope):
        return self.project / "CLAUDE.md" if scope == "project" else self.home / "CLAUDE.md"

    def state_path(self, scope):
        base = self.project / ".claude" if scope == "project" else self.home
        return base / "cc-feather" / "state.json"

    def record(self, scope):
        return json.loads(self.state_path(scope).read_bytes())["components"]["delegation"]

    def block(self, scope):
        return config._block_parts(self.guidance(scope).read_text(encoding="utf-8"))[1].replace("\r\n", "\n")

    def paragraph(self, scope, value):
        return (self.ON_OPENING[scope] + " " + config.RETIRED_AUTO_LAND_RULE) if value == "on" else self.OFF_SENTENCE

    def saved_0_53_0(self, scope, value, mode="auto", *extra):
        """A scope installed and given Auto land by 0.53.0's tool."""
        self.old("install", scope, "--review-mode", mode)
        self.old("review", scope, "--auto-land", value, *extra)
        self.assertEqual(self.record(scope)["auto_land"], value)
        self.assertIn(self.paragraph(scope, value), self.block(scope))

    @staticmethod
    def retired_warnings(result):
        return [warning for warning in result["warnings"] if "Auto land" in warning]

    @staticmethod
    def removal_warning(value):
        return f"this removes the retired Auto land setting ({value}) and its guidance text from this scope"

    def assert_together(self, scope, present, step=""):
        """S5: the key and the text are both present or both gone, never one without the other."""
        has_key = self.state_path(scope).exists() and "auto_land" in self.record(scope)
        text = self.guidance(scope).read_text(encoding="utf-8") if self.guidance(scope).exists() else ""
        parts = config._block_parts(text)
        block = parts[1].replace("\r\n", "\n") if parts else ""
        has_text = any(self.paragraph(scope, value) in block for value in ("on", "off"))
        self.assertEqual((has_key, has_text), (present, present), step)

    # Item 02.1.

    def test_the_command_procedure_and_template_are_deleted_and_unlisted(self):
        for path in ("skills/auto-land", "skills/setup/references/auto-land.md", "templates/auto-land.md"):
            with self.subTest(path=path):
                self.assertFalse((config.ROOT / path).exists())
        # Moved and adapted from test_feather_auto_land's test_command_is_user_invoked_and_listed_in_the_manifest: the
        # manifest no longer lists the command, and the skill order around its former place still holds.
        skills = json.loads((config.ROOT / ".claude-plugin" / "plugin.json").read_text(encoding="utf-8"))["skills"]
        self.assertNotIn("./skills/auto-land", skills)
        self.assertEqual(skills.index("./skills/stop-threshold"), skills.index("./skills/auto-off") + 1)
        self.assertEqual(skills.index("./skills/related-tests"), skills.index("./skills/stop-threshold") + 1)
        self.assertEqual(skills.index("./skills/test-speedup"), skills.index("./skills/related-tests") + 1)
        self.assertEqual(skills.index("./skills/overdesign-check"), skills.index("./skills/test-speedup") + 1)
        # Moved and adapted from test_feather_auto_land's test_no_template_names_the_command_or_its_procedure.
        for path in sorted((config.ROOT / "templates").rglob("*.md")):
            with self.subTest(template=path.relative_to(config.ROOT).as_posix()):
                text = path.read_text(encoding="utf-8")
                self.assertNotIn("cc-feather:auto-land", text)
                self.assertNotIn("references/auto-land.md", text)
                self.assertNotIn("Auto land", text)

    def test_the_frozen_copy_is_the_0_53_0_template(self):
        # Item 02.4: the frozen copy is templates/auto-land.md as 0.53.0 shipped it, unchanged since ac10499 (0.37.0),
        # and its openings are 0.53.0's.
        shown = subprocess.run(["git", "-C", str(config.ROOT), "show", f"{RELEASE_0_53_0}:templates/auto-land.md"],
                               capture_output=True, check=False, timeout=60)
        if shown.returncode != 0:
            self.skipTest(f"{RELEASE_0_53_0} is not available")
        self.assertEqual(shown.stdout, (config.RETIRED_AUTO_LAND_RULE + "\n").encode("utf-8"))
        self.assertEqual(config.digest(shown.stdout), config.RETIRED_AUTO_LAND_TEMPLATE_SHA256)
        self.assertEqual((config.RETIRED_USER_AUTO_LAND_ON, config.RETIRED_PROJECT_AUTO_LAND_ON,
                          config.RETIRED_PROJECT_AUTO_LAND_OFF),
                         (self.release.USER_AUTO_LAND_ON, self.release.PROJECT_AUTO_LAND_ON,
                          self.release.PROJECT_AUTO_LAND_OFF))
        self.assertEqual(config.RETIRED_AUTO_LAND_VALUES, self.release.AUTO_LAND_VALUES)
        # A changed copy recognises nothing: the comparison refuses before it renders.
        with mock.patch.object(config, "RETIRED_AUTO_LAND_RULE", config.RETIRED_AUTO_LAND_RULE + " Edited."):
            with self.assertRaisesRegex(config.ConfigError, "frozen Auto land copy changed"):
                config._retired_delegation_block("auto", "", "project", None, None, "on")

    def test_the_retired_rendering_is_only_compared_and_never_searched(self):
        # Item 02.4 and S5, statically: the retired rendering is built only to compare a whole block with it, the
        # frozen copy is used nowhere else, and no code removes Auto land text by searching for it.
        source = (config.ROOT / "scripts" / "feather_config.py").read_text(encoding="utf-8")
        self.assertEqual(source.count("_retired_delegation_block("), 3)  # its definition and two comparisons
        self.assertEqual(source.count("_is_retired_rendering("), 3)  # its definition, review and the older template
        self.assertEqual(source.count("_retired_paragraph="), 1)
        self.assertEqual(source.count("RETIRED_AUTO_LAND_RULE"), 3)  # its definition, the digest check, the paragraph
        for name in ("RETIRED_AUTO_LAND_RULE", "RETIRED_PROJECT_AUTO_LAND_OFF", "RETIRED_USER_AUTO_LAND_ON",
                     "RETIRED_PROJECT_AUTO_LAND_ON"):
            with self.subTest(name=name):
                self.assertNotRegex(source, rf"\.(?:replace|find|index|split|count|sub|partition)\([^)\n]*{name}")
                self.assertNotRegex(source, rf"{name}[^\n]*\bin (?:text|block|current|parts)\b")

    # Item 02.2 and S5: nothing sets, renders or reports Auto land.

    def test_the_tool_has_no_auto_land_option(self):
        # Moved and adapted from test_feather_auto_land's test_invalid_values_commands_and_scopes_are_refused_before_
        # writing: every command refuses the option as unknown, before anything is written.
        self.apply("install", "project", "--review-mode", "auto")
        before = self.files()
        for command, extra in (("review", ("--auto-land", "on")), ("review", ("--auto-land", "default")),
                               ("install", ("--component", "handoff", "--auto-land", "on")),
                               ("update", ("--auto-land", "off")),
                               ("model", ("--set", "scout.model=sonnet", "--auto-land", "on")),
                               ("check", ("--auto-land", "on")), ("show", ("--auto-land", "on")),
                               ("session", ("--auto-land", "on"))):
            with self.subTest(command=command, extra=extra):
                errors = io.StringIO()
                with contextlib.redirect_stderr(errors), contextlib.redirect_stdout(io.StringIO()), \
                        self.assertRaises(SystemExit) as raised:
                    config.main([command, "--project", str(self.project), "--scope", "project",
                                 "--claude-home", str(self.home), *extra])
                self.assertEqual(raised.exception.code, 2)
                self.assertIn("unrecognized arguments: --auto-land", errors.getvalue())
                self.assertEqual(self.files(), before)
        code, error = self.call("review", "project")
        self.assertEqual(code, 2, error)
        self.assertNotIn("auto-land", error["error"])

    def test_no_write_renders_or_reports_auto_land(self):
        # Moved and adapted from test_feather_auto_land's test_guidance_without_a_saved_setting_is_byte_identical_to_
        # 0_36_0: without Auto land the block is still the earlier releases' rendering, after every setting change too.
        for scope, mode in (("project", "auto"), ("project", "off"), ("user", "auto"), ("user", "off")):
            with self.subTest(scope=scope, mode=mode):
                results = [self.apply("install", scope, "--review-mode", mode),
                           self.apply("review", scope, "--stop-threshold", "4", "--related-tests", "on"),
                           self.apply("model", scope, "--set", "scout.model=sonnet"),
                           self.apply("update", scope),
                           self.apply("review", scope, "--stop-threshold", "default", "--related-tests", "default")]
                self.assertEqual(self.block(scope), SavedStopThresholdTests.release_0_19_0_block(mode, scope))
                self.assertEqual(self.block(scope), self.release._policy(mode, scope=scope))
                self.assertNotIn("auto_land", self.record(scope))
                self.assertNotIn("Auto land", self.guidance(scope).read_text(encoding="utf-8"))
                results += [self.call(command, scope)[1] for command in ("show", "check")]
                for result in results:
                    self.assertNotIn("auto_land", result)
                    self.assertNotIn("auto_land_set", result)
                    self.assertEqual(self.retired_warnings(result), [])
                self.apply("remove", scope)

    # Item 02.3 and S5: a 0.53.0 state still loads, and its setting is reported as retired.

    def test_a_0_53_0_state_with_auto_land_loads_and_is_reported_retired(self):
        for scope, value, mode in (("project", "on", "auto"), ("project", "off", "auto"), ("user", "on", "off")):
            with self.subTest(scope=scope, value=value, mode=mode):
                self.saved_0_53_0(scope, value, mode)
                self.assertEqual(json.loads(self.state_path(scope).read_bytes())["version"], config.VERSION)
                before = self.files()
                self.assertTrue(config._is_retired_rendering(self.block(scope), mode, "", scope, None, None, value))
                for command in ("check", "show"):
                    code, shown = self.call(command, scope)
                    self.assertEqual((code, shown["status"]), (0, "ok"), shown)
                    self.assertNotIn("auto_land", shown)
                    self.assertNotIn("auto_land_set", shown)
                    self.assertEqual(shown["review_mode"], mode)
                    self.assertIn(f"this scope carries a retired Auto land setting ({value}), which grants nothing "
                                  "since 0.54.0; setup update of the delegation component removes it and its guidance "
                                  "text", shown["warnings"])
                    self.assertEqual([w for w in shown["warnings"] if "older template" in w], [])
                # Moved and adapted from test_feather_auto_land's test_session_export_is_unchanged_by_a_saved_setting.
                code, exported = self.call("session", scope)
                self.assertEqual(code, 0, exported)
                self.assertEqual(self.files(), before)
                self.apply("update", scope)
                self.assertEqual(self.call("session", scope), (0, exported))
                self.apply("remove", scope)

    def test_a_value_0_53_0_did_not_accept_stays_an_invalid_state(self):
        # Moved and adapted from test_feather_auto_land's test_a_malformed_saved_setting_is_refused_on_load.
        for scope, bads in (("project", (True, False, "yes", "default", None, ["on"], "On")),
                            ("user", ("off", True, "unknown"))):
            self.saved_0_53_0(scope, "on")
            path = self.state_path(scope)
            valid = path.read_bytes()
            for bad in bads:
                with self.subTest(scope=scope, bad=bad):
                    state = json.loads(valid)
                    state["components"]["delegation"]["auto_land"] = bad
                    path.write_bytes(config.canonical(state) + b"\n")
                    before = self.files()
                    for command, extra in (("check", ()), ("show", ()), ("session", ()), ("update", ()),
                                           ("review", ("--stop-threshold", "4")),
                                           ("model", ("--set", "scout.model=sonnet"))):
                        code, error = self.call(command, scope, *extra)
                        self.assertEqual((code, error["status"]), (2, "error"), (command, error))
                        self.assertIn("invalid saved auto land", error["error"])
                    self.assertEqual(self.files(), before)
            path.write_bytes(valid)
            self.assertEqual(self.call("check", scope)[1]["status"], "ok")

    # Item 02.4 and S5: the key and the text leave only together.

    def test_update_removes_the_key_and_the_text_together_and_nothing_else(self):
        for scope, value, mode, crlf in (("project", "on", "auto", False), ("project", "off", "off", True),
                                         ("user", "on", "auto", True)):
            with self.subTest(scope=scope, value=value, crlf=crlf):
                newline = "\r\n" if crlf else "\n"
                guidance = self.guidance(scope)
                guidance.write_bytes(f"# My notes{newline}{newline}Keep this.{newline}".encode("utf-8"))
                self.saved_0_53_0(scope, value, mode, "--stop-threshold", "5")
                prefix, _, suffix = config._block_parts(guidance.read_bytes().decode("utf-8"))
                code, preview = self.call("update", scope)
                self.assertEqual(code, 0, preview)
                self.assertEqual(sorted(change["path"] for change in preview["changes"]),
                                 sorted((str(guidance), str(self.state_path(scope)))))
                self.assertIn(self.removal_warning(value), preview["warnings"])
                self.apply("update", scope)
                self.assert_together(scope, False)
                parts = config._block_parts(guidance.read_bytes().decode("utf-8"))
                self.assertEqual((parts[0], parts[2]), (prefix, suffix))
                self.assertEqual("\r\n" in parts[1], crlf)
                # The block is rendered again: what 0.53.0 renders for the same choices without Auto land.
                self.assertEqual(self.block(scope), self.release._policy(mode, scope=scope, stop_threshold=5))
                self.assertEqual(self.record(scope)["stop_threshold"], 5)
                shown = self.call("check", scope)[1]
                self.assertEqual((shown["status"], self.retired_warnings(shown)), ("ok", []))
                self.apply("remove", scope)
                guidance.unlink()

    def test_review_of_another_setting_removes_both_or_refuses(self):
        # The exact 0.53.0 rendering is rendered again with the new setting and without Auto land.
        self.saved_0_53_0("project", "off", "auto")
        result = self.apply("review", "project", "--stop-threshold", "4")
        self.assertIn(self.removal_warning("off"), result["warnings"])
        self.assert_together("project", False)
        self.assertEqual(self.block("project"),
                         self.release._policy("auto", scope="project", stop_threshold=4))
        self.apply("remove", "project")
        # A block the tool owns by its recorded hash but that is not exactly 0.53.0's rendering, such as one an older
        # template rendered, is refused until setup update renders it again.
        for value in ("on", "off"):
            with self.subTest(value=value):
                self.saved_0_53_0("project", value)
                older = self.block("project").replace("Keep small or tightly coupled work with main",
                                                      "Keep small work with main")
                FeatherConfigTests.replace_delegation_block(self, self.guidance("project"), older)
                before = self.files()
                for extra in (("--review-mode", "off"), ("--stop-threshold", "4"), ("--related-tests", "on")):
                    code, error = self.call("review", "project", *extra)
                    self.assertEqual(code, 2, error)
                    self.assertIn("installed guidance carries a retired Auto land setting; run setup update first",
                                  error["error"])
                    self.assertEqual(self.files(), before)
                self.assert_together("project", True)
                self.apply("update", "project")
                self.assert_together("project", False)
                self.apply("review", "project", "--stop-threshold", "4")
                self.apply("remove", "project")

    def test_writes_that_keep_the_block_keep_the_key_and_the_text(self):
        # Moved and adapted from test_feather_auto_land's test_other_changes_keep_the_setting_and_removing_delegation_
        # drops_it: model --set and every install, update or remove of another component keep both, and removing
        # delegation drops both.
        for scope, value in (("project", "on"), ("project", "off"), ("user", "on")):
            with self.subTest(scope=scope, value=value):
                self.saved_0_53_0(scope, value)
                steps = (("model", ("--set", "scout.model=sonnet")),
                         ("install", ("--component", "handoff")),
                         ("update", ("--component", "handoff")),
                         ("install", ("--component", "leases")),
                         ("update", ("--component", "leases")),
                         ("remove", ("--component", "leases")),
                         ("remove", ("--component", "handoff")),
                         ("model", ("--set", "scout.model=opus")))
                for command, extra in steps:
                    result = self.apply(command, scope, *extra)
                    self.assert_together(scope, True, (command, extra))
                    self.assertEqual(self.record(scope)["auto_land"], value, (command, extra))
                    self.assertIn(config._retired_auto_land_warning(value), result["warnings"])
                    shown = self.call("check", scope)[1]
                    self.assertEqual(shown["status"], "ok", (command, extra))
                    self.assertEqual([w for w in shown["warnings"] if "older template" in w], [], (command, extra))
                result = self.apply("remove", scope, "--component", "delegation")
                self.assert_together(scope, False)
                self.assertFalse(self.state_path(scope).exists())
                self.assertIn(self.removal_warning(value), result["warnings"])
                self.apply("install", scope, "--component", "delegation")
                self.assert_together(scope, False)
                self.apply("remove", scope, "--component", "delegation")

    def test_an_edited_block_is_a_conflict_and_is_not_overwritten(self):
        for scope, value in (("project", "off"), ("user", "on")):
            with self.subTest(scope=scope, value=value):
                self.saved_0_53_0(scope, value)
                guidance = self.guidance(scope)
                paragraph = self.paragraph(scope, value).encode("utf-8")
                edited = guidance.read_bytes().replace(paragraph, paragraph + b" My note.")
                guidance.write_bytes(edited)
                before = self.files()
                shown = self.call("check", scope)[1]
                self.assertEqual(shown["components"]["delegation"]["status"], "conflict")
                self.assertTrue(any("managed delegation guidance block changed or missing" in issue
                                    for issue in shown["issues"]))
                for command, extra in (("update", ()), ("review", ("--stop-threshold", "4")),
                                       ("model", ("--set", "scout.model=sonnet")), ("remove", ())):
                    code, error = self.call(command, scope, *extra)
                    self.assertEqual(code, 2, (command, error))
                    self.assertIn("managed delegation guidance block changed or missing", error["error"])
                self.assertEqual(self.files(), before)
                # A write of another component leaves the edited block and the key as they are.
                self.apply("install", scope, "--component", "handoff")
                self.assertTrue(guidance.read_bytes().startswith(edited))
                self.assertEqual(self.record(scope)["auto_land"], value)

    def test_auto_land_text_outside_the_block_is_neither_touched_nor_warned_about(self):
        # Moved and adapted from test_feather_auto_land's test_a_hand_written_auto_land_sentence_is_not_a_saved_setting.
        for scope in ("project", "user"):
            own = ("\n" + self.paragraph(scope, "on") + "\n").encode("utf-8")
            with self.subTest(scope=scope, saved=False):
                self.apply("install", scope, "--review-mode", "auto")
                guidance = self.guidance(scope)
                guidance.write_bytes(guidance.read_bytes() + own)
                for command in ("check", "show"):
                    shown = self.call(command, scope)[1]
                    self.assertEqual((shown["status"], self.retired_warnings(shown)), ("ok", []))
                    self.assertNotIn("auto_land", shown)
                code, preview = self.call("update", scope)
                self.assertEqual((code, preview["changes"], self.retired_warnings(preview)), (0, [], []))
                self.apply("review", scope, "--stop-threshold", "4")
                self.assertTrue(guidance.read_bytes().endswith(own))
                self.assertNotIn("auto_land", self.record(scope))
                self.apply("remove", scope)
                self.assertTrue(guidance.read_bytes().endswith(own))
                guidance.unlink()
            with self.subTest(scope=scope, saved=True):
                self.saved_0_53_0(scope, "on")
                guidance = self.guidance(scope)
                guidance.write_bytes(guidance.read_bytes() + own)
                self.assertEqual(guidance.read_bytes().count(self.paragraph(scope, "on").encode("utf-8")), 2)
                self.apply("update", scope)
                self.assert_together(scope, False)
                self.assertTrue(guidance.read_bytes().endswith(own))
                self.assertEqual(guidance.read_bytes().count(self.paragraph(scope, "on").encode("utf-8")), 1)
                shown = self.call("check", scope)[1]
                self.assertEqual((shown["status"], self.retired_warnings(shown)), ("ok", []))
                self.apply("remove", scope)
                guidance.unlink()

    def test_a_failed_migration_rolls_back_state_and_guidance(self):
        # Moved and adapted from test_feather_auto_land's test_a_failed_write_rolls_back_state_and_guidance.
        self.saved_0_53_0("project", "on")
        guidance, state_path = self.guidance("project"), self.state_path("project")
        for command, extra in (("update", ()), ("review", ("--stop-threshold", "4"))):
            with self.subTest(command=command):
                original = (guidance.read_bytes(), state_path.read_bytes())
                _, preview = self.call(command, "project", *extra)
                real_replace = config._replace

                def fail_state(path, data):
                    if path == state_path:
                        raise OSError("injected state failure")
                    return real_replace(path, data)

                with mock.patch.object(config, "_replace", side_effect=fail_state):
                    code, result = self.call(command, "project", *extra, "--apply", "--expected-plan",
                                             preview["plan_id"])
                self.assertEqual(code, 2, result)
                self.assertIn("injected state failure", result["error"])
                self.assertEqual((guidance.read_bytes(), state_path.read_bytes()), original)
                self.assert_together("project", True)

    # Item 02.5 and S5: a project migration that removes `off` names a user scope that still saves `on`.

    def test_a_project_migration_names_a_retired_user_on(self):
        self.saved_0_53_0("user", "on")
        self.saved_0_53_0("project", "off")
        user_warning = config._user_retired_auto_land_warning(self.state_path("user"))
        self.assertIn("still carries a retired Auto land on; run setup update of the delegation component in user "
                      "scope too", user_warning)
        shown = self.call("check", "project")[1]
        self.assertIn(user_warning, shown["warnings"])
        self.assertIn(config._retired_auto_land_warning("off"), shown["warnings"])
        for command, extra in (("update", ()), ("review", ("--stop-threshold", "4"))):
            with self.subTest(command=command):
                code, preview = self.call(command, "project", *extra)
                self.assertEqual(code, 0, preview)
                self.assertIn(self.removal_warning("off"), preview["warnings"])
                self.assertIn(user_warning, preview["warnings"])
        self.apply("update", "project")
        self.assert_together("project", False)
        # After the project migration, the project's check still names the user scope, which keeps its own.
        self.assertIn(user_warning, self.call("check", "project")[1]["warnings"])
        self.assert_together("user", True)
        self.assertIn(config._retired_auto_land_warning("on"), self.call("check", "user")[1]["warnings"])
        self.apply("update", "user")
        self.assert_together("user", False)
        for scope in ("project", "user"):
            self.assertEqual(self.retired_warnings(self.call("check", scope)[1]), [])

    def test_a_project_without_auto_land_names_a_retired_user_on_only_while_it_lasts(self):
        self.saved_0_53_0("user", "on")
        self.apply("install", "project", "--review-mode", "auto")
        user_warning = config._user_retired_auto_land_warning(self.state_path("user"))
        self.assertIn(user_warning, self.call("check", "project")[1]["warnings"])
        # A project update that removes no Auto land of its own changes nothing and reports nothing about it.
        code, preview = self.call("update", "project")
        self.assertEqual((code, preview["changes"], self.retired_warnings(preview)), (0, [], []))
        self.apply("update", "user")
        self.assertEqual(self.retired_warnings(self.call("check", "project")[1]), [])

    # Item 02.6 and S5.

    def test_a_repeated_migration_changes_nothing(self):
        for scope, value in (("project", "on"), ("project", "off"), ("user", "on")):
            with self.subTest(scope=scope, value=value):
                self.saved_0_53_0(scope, value)
                self.apply("update", scope)
                after = self.files()
                for command, extra in (("update", ()), ("update", ("--component", "both")),
                                       ("review", ("--stop-threshold", "default"))):
                    code, preview = self.call(command, scope, *extra)
                    self.assertEqual((code, preview["changes"], self.retired_warnings(preview)), (0, [], []),
                                     (command, extra))
                self.assertEqual(self.files(), after)
                self.apply("remove", scope)

    def test_a_state_without_auto_land_is_not_affected(self):
        # A state 0.53.0 saved without Auto land, and one this tool saved, keep their bytes through update and check.
        # Related-test acceptance is saved `on` only by this tool: 0.53.0's rule for it is from an older template, as the
        # next test shows.
        for scope, writer, saved in (("project", "0.53.0", ("--stop-threshold", "4")),
                                     ("user", "0.53.0", ("--stop-threshold", "4")),
                                     ("project", "this", ("--stop-threshold", "4", "--related-tests", "on"))):
            with self.subTest(scope=scope, writer=writer):
                write = self.old if writer == "0.53.0" else self.apply
                write("install", scope, "--review-mode", "auto")
                write("review", scope, *saved)
                before = self.files()
                for command, extra in (("update", ()), ("review", saved)):
                    code, preview = self.call(command, scope, *extra)
                    self.assertEqual((code, preview["changes"], self.retired_warnings(preview)), (0, [], []),
                                     (command, extra))
                shown = self.call("check", scope)[1]
                self.assertEqual((shown["status"], self.retired_warnings(shown)), ("ok", []))
                self.assertEqual(self.files(), before)
                self.apply("remove", scope)

    def test_related_tests_on_from_0_53_0_needs_setup_update(self):
        # docs/specs/single-claim-overall-acceptance.md, Requirement 4: the rule 0.53.0 rendered for a saved `on` is from an
        # older template, so review refuses and changes nothing until setup update renders the current rule.
        related = ("--related-tests", "on")
        for scope, auto_land in (("project", None), ("user", None), ("project", "off"), ("project", "on"), ("user", "on")):
            with self.subTest(scope=scope, auto_land=auto_land):
                if auto_land:
                    self.saved_0_53_0(scope, auto_land, "auto", *related)
                    refusal = "installed guidance carries a retired Auto land setting; run setup update first"
                else:
                    self.old("install", scope, "--review-mode", "auto")
                    self.old("review", scope, *related)
                    refusal = "installed guidance is from an older template; run setup update first"
                self.assertNotIn(config._related_tests_rule(), self.block(scope))
                before = self.files()
                for extra in (("--stop-threshold", "4"), related):
                    code, error = self.call("review", scope, *extra)
                    self.assertEqual(code, 2, error)
                    self.assertIn(refusal, error["error"])
                    self.assertEqual(self.files(), before)
                self.apply("update", scope)
                self.assert_together(scope, False)
                self.assertEqual(self.block(scope), config._delegation_block("auto", "", scope, None, "on"))
                self.assertEqual(self.block(scope).count(config._related_tests_rule()), 1)
                shown = self.call("check", scope)[1]
                self.assertEqual((shown["status"], shown["related_tests"], self.retired_warnings(shown)), ("ok", "on", []))
                self.apply("review", scope, "--stop-threshold", "4")
                self.apply("remove", scope)


if __name__ == "__main__":
    unittest.main()
