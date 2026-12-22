"""Retained passes ticket 01 (docs/specs/retained-passes.md, Acceptance items 1, 2 and 3 and the parts of items 16, 17
and 18 for these rules): in auto, each Claim's code review and then outcome verification run once that Claim is
implemented and committed, as the only review timing in auto, replacing the rule that reviews start once the reviewed
Plan is implemented; a Claim that lists another under Blocked by, or otherwise depends on it as its Plan states, waits for that Claim's valid APPROVED and CONFIRMED, a
Plan that states no dependencies is followed in order, and a stopped upstream Claim stops the Claims that depend on it
until the user decides, a decision recorded as a deferral of the upstream Claim. The verifier template and the
installed policy are unchanged, since no ticket of the spec changes them.

Retained passes ticket 02 (Acceptance items 4, 5 and 15, the parts of items 14, 16, 17 and 18 for these rules, and
security invariants S5 and S7): in auto, a Claim's APPROVED and CONFIRMED stay fixed for a change within the range
another Claim of the same Plan had judged by a completed code review and outcome verification that both passed; any
other change, and every change in off, keeps file-level reopening; a Claim changes another Claim's acceptance checks
only where its reading set says so, and its code review brief then carries that acceptance for a weakening check;
turning automatic review off during a Plan reopens fixed passes. The reviewer template is unchanged.

Retained passes ticket 03 (Acceptance items 6, 7 and 15, the parts of items 10, 14, 16, 17 and 18 for these rules, and
security invariants S1, S3 and S4): in auto, main confirms each Claim's reading set before the final check, which also
reruns every Claim's primary acceptance; an attributed failure is fixed by its Claim through its reviews, an unattributed
one by a fix Claim main adds without asking, which never changes what it is judged by; no other Claim is reopened, and a
final check that keeps failing at new commits stops at the Stop threshold's value. Every review brief names the Plan's
base revision, and main judges from Git whether a finding reported as pre-existing was introduced after it. Off keeps
today's final check. The adversary template is unchanged.

Retained passes ticket 04 (Acceptance items 8, 9 and 15, the parts of items 14, 16, 17 and 18 for these rules, and
security invariant S2): in auto, once the final check has passed at the final commit with the workspace equal to it, each
Security-critical claim other than a fix Claim gets one Adversarial review there; only a call made then gives the Claim's
result, an earlier or other commit's result and an earlier explicit call counting as not run; a BROKEN is recorded in the
Follow-up record rather than fixed in the Plan, and its findings stay listed until a HELD at the commit to be landed
replaces them. Off keeps the same-commit premise, a BROKEN fixed before completion and the command's off rule. Ticket 03's
pin of the unchanged adversary template covers this ticket too.

Retained passes ticket 05 (Acceptance items 11, 12 and 15, the parts of items 13, 14, 16, 17 and 18 for these rules, and
the residual risk "The dispatch record is trusted"): in auto, main keeps one dispatch record per Plan under
`.feather/dispatch/`, holding what a later session needs and no counts, exploit details or secrets, written only between
review calls and kept out of Git; a resumed session, and main after a context compaction, take the Plan's READY, reading
sets, passes, Adversarial review results and the user's decisions from it as if received in this session, while counts,
the Stop threshold and the final check's state still come only from this session. Off writes none and keeps the earlier
cross-session rules. The handoff skill and its tool are unchanged.

Retained passes ticket 06 (Acceptance items 10, 13, 14 and 15, the parts of items 16, 17 and 18 for these rules, security
invariants S3 and S6 and the residual risks): in auto, after every Claim's reviews, the final check and the Adversarial
reviews have run or are recorded as not run, main confirms each Claim's reading set and asks the user once to land as it
stands or re-review named Claims, with a list built from the dispatch record and its own observations in this session;
landing as it stands is recorded as Accept and land only for the Claims that need it, a clean Plan's question being only
the authority to land, and tickets are set to done only after the decision. Off keeps today's Accept and land at the end
of the plan, its list built only from this session's observations."""

from __future__ import annotations

import hashlib
import subprocess
import unittest

from tests import feather_support
from tests.feather_support import config

# What Git returned (exit code, output) for one read of the fixed tag, by (revision, path); path None for the revision's
# own check. Shared by every class here that reads the tag. A Git that cannot be run or times out raises and leaves no
# entry, so the next call tries again.
GIT_READS: dict[tuple[str, str | None], tuple[int, bytes]] = {}


def git_read(git_read_prefix, revision: str, path: str | None) -> tuple[int, bytes]:
    """The exit code and output of the blob read of revision:path (or, with path None, the revision's commit check),
        run once per process with the given read-only Git prefix."""
    key = (revision, path)
    if key not in GIT_READS:
        args = (["cat-file", "blob", f"{revision}:{path}"] if path is not None
                else ["rev-parse", "--verify", "--quiet", f"{revision}^{{commit}}"])
        done = subprocess.run([*git_read_prefix, *args], cwd=config.ROOT, stdin=subprocess.DEVNULL,
                              capture_output=True, timeout=60)
        GIT_READS[key] = (done.returncode, done.stdout)
    return GIT_READS[key]


# Split-test-guards ticket 01 (Acceptance 01.3): the delegation rule file behind each place name at the tag (v0.25.0), as
# a literal path. It is kept apart from the classes' PATHS, which name the current files, so that a later move changes
# PATHS without changing what is read at the tag.
TAGGED_PATHS = {
    "review-state.md": "skills/delegation/references/review-state.md",
    "plan-review.md": "skills/delegation/references/plan-review.md",
    "code-review.md": "skills/delegation/references/code-review.md",
    "outcome-verification.md": "skills/delegation/references/outcome-verification.md",
    "adversarial-review.md": "skills/delegation/references/adversarial-review.md",
    "preview.md": "skills/delegation/references/preview.md",
    "SKILL.md": "skills/delegation/SKILL.md",
}


class PerClaimTimingTests(unittest.TestCase):
    """Whole-sentence pins of the new statements, absence pins of the replaced timing, pins of the unchanged verifier
    template and installed policy, and a check that every new pin fails on the text at tag v0.25.0."""

    ADR_0015 = "0015-each-claim-is-reviewed-when-done-and-keeps-its-passes.md"
    ADR_0013 = "0013-only-what-a-claims-acceptance-needs-holds-its-completion.md"
    # The repository path behind each place, for reading the same place at the tag.
    PATHS = {
        "review-state.md": "skills/delegation/references/review-state.md",
        "plan-review.md": "skills/delegation/references/plan-review.md",
        "code-review.md": "skills/delegation/references/code-review.md",
        "outcome-verification.md": "skills/delegation/references/outcome-verification.md",
        "SKILL.md": "skills/delegation/SKILL.md",
        "CONTEXT.md": "CONTEXT.md",
        "README.md": "README.md",
        "README.zh-TW.md": "README.zh-TW.md",
        # The reference was split out of the README after the tag, so at the tag its text is the README's.
        "reference.md": "README.md",
        "reference.zh-TW.md": "README.zh-TW.md",
        "ADR 0015": f"docs/adr/{ADR_0015}",
        "ADR 0013": f"docs/adr/{ADR_0013}",
    }
    TAG = "v0.25.0"
    # The reference's read-only Git prefix (repository safety's Safe Git invocation).
    GIT_READ = feather_support.GIT_READ

    @classmethod
    def source(cls, name: str) -> str:
        """'<file>', 'review-state.md#<bullet label>', 'CONTEXT.md#<term>', '<reference>#<rule label>', 'SKILL.md#<heading>'
            (a section of the delegation skill), 'ADR 0015', 'ADR 0015#options' (its Considered Options) or
            'ADR 0013'."""
        path, _, part = name.partition("#")
        if path.startswith("ADR ") or path == "SKILL.md":
            text = (config.ROOT / cls.PATHS[path]).read_text(encoding="utf-8")
            if path == "SKILL.md" and part:
                return text.split(f"\n## {part}\n", 1)[1].split("\n## ", 1)[0]
            if part == "options":
                return text.split("\n## Considered Options\n", 1)[1].split("\n## ", 1)[0]
            return text
        return feather_support.review_rules_source(name)

    assert_whole_sentence = feather_support.stop_threshold_assert_whole_sentence

    assert_pinned = feather_support.stop_threshold_assert_pinned

    # Acceptance item 1: per-Claim timing is the only review timing in auto, a single-Claim Plan is unchanged, and the
    # serial rule holds under it.
    TIMING = {
        "review-state.md#Per-claim timing": (
            "In auto, each claim of plan-driven work gets its code review and then its outcome verification once that "
            "claim is implemented and committed, not once the whole plan is implemented.",
            "This is the only review timing in auto: no setting or plan statement selects another.",
            # Remove-auto-land ticket 01 (01.10, B6.3): "A plan with a single claim is unchanged." is removed, pinned
            # absent in test_per_claim_timing_is_the_only_timing_in_auto.
            "Implementation and reviews in one working tree stay serial as Serial within a working tree states, so a "
            "claim with no dependency still waits for a review call running in the same working tree.",
            "Which claim starts next follows Dependent claims.",
        ),
        # Delegation dedupe ticket 02: the procedures and the delegation skill point to Per-claim timing, pinned above,
        # and the once-pins of tests/test_feather_delegation_dedupe.py keep its conditions out of them.
        "plan-review.md": (
            "Once a claim is implemented, its reviews judge it against [review state](review-state.md)'s Completion "
            "criteria.",
            "In auto, each claim of the reviewed plan then gets [code review](code-review.md) and [outcome "
            "verification](outcome-verification.md) as [review state](review-state.md)'s Per-claim timing describes, and "
            "a claim that depends on another starts as [review state](review-state.md)'s Dependent claims describes; for "
            "a Security-critical claim's Adversarial review, read the [Adversarial review procedure](adversarial-review.md)'s At the final commit and follow it.",
        ),
        "code-review.md": (
            "In auto, a claim gets code review before its [outcome verification](outcome-verification.md), as [review "
            "state](review-state.md)'s Per-claim timing describes.",
        ),
        "outcome-verification.md": (
            "In auto, a claim gets outcome verification after its [code review](code-review.md), as [review "
            "state](review-state.md)'s Per-claim timing describes.",
        ),
        "SKILL.md#Plan review": (
            "In auto, each claim of plan-driven work then gets code review and outcome verification as [review state](references/review-state.md)'s Per-claim timing describes, and a claim that depends on another starts as [review state](references/review-state.md)'s Dependent claims describes;",
            "In off, what an explicit plan-review request runs is as [review state](references/review-state.md)'s What "
            "an explicit call runs describes.",
        ),
    }

    # Acceptance item 2: the Blocked by wait, no wait for independent Claims and the Plan's order as the default.
    DEPENDENT = {
        "review-state.md#Dependent claims": (
            "In auto, a claim that lists another under `Blocked by`, or otherwise depends on it as its plan states, "
            "starts only after that claim has a valid APPROVED and a valid CONFIRMED.",
            "A claim with no such dependency does not wait for other claims' passes.",
            "Where a plan states no dependencies between its claims, main follows the plan's order and treats each claim "
            "as depending on those before it.",
        ),
        # Delegation dedupe ticket 02 (inventory K1): the delegation skill's pointer to Dependent claims stays auto-only.
        "SKILL.md#Plan review": (
            "In auto, each claim of plan-driven work then gets code review and outcome verification as [review state](references/review-state.md)'s Per-claim timing describes, and a claim that depends on another starts as [review state](references/review-state.md)'s Dependent claims describes;",
        ),
    }

    # Acceptance item 3: a stopped upstream Claim stops its dependants, main asks, and the user's decision is a deferral
    # of the upstream Claim whose scope names the dependants allowed to start.
    STOPPED_UPSTREAM = {
        "review-state.md#Dependent claims": (
            "When a claim's code review or outcome verification stops, its outcome verification cannot be resolved, it "
            "has a Deviation, or it would need accept and land, every claim that depends on it stops and main asks the "
            "user.",
            "The user may decide that named dependent claims proceed: main records it under User decisions as a deferral "
            "of the upstream claim whose scope names the dependent claims allowed to start, and only those start.",
            "The upstream claim stays a Pending-acceptance claim until its passes become valid or the user decides on it "
            "at the end of the plan, as Accept and land at the end of the plan describes.",
        ),
        "review-state.md#User decisions": (
            "A deferral of a stopped upstream claim names in its scope the dependent claims allowed to start, as "
            "Dependent claims describes.",
        ),
    }

    # Acceptance item 16, for these rules: the glossary entries state per-Claim timing.
    CONTEXT = {
        "CONTEXT.md#Automatic flow": (
            "Each Claim's Code review and then Outcome verification run once that Claim is implemented and committed; "
            "this is the only review timing in auto.",
            # Delegation dedupe 04: the entry points to review state's Dependent claims for the dependency rule.
            "When a Claim that depends on another starts, and what stops with a stopped Claim, are review state's "
            "Dependent claims.",
        ),
        "CONTEXT.md#Code review": (
            "In the Automatic flow it runs once the Claim is implemented and committed, without waiting for the rest of "
            "the Plan.",
        ),
        "CONTEXT.md#Outcome verification": (
            "In the Automatic flow it follows the Claim's APPROVED once the Claim is implemented and committed, without "
            "waiting for the rest of the Plan.",
        ),
    }

    # Acceptance item 16, for these rules: ADR 0015's part on per-Claim timing amends ADR 0013's deferral of it.
    ADR = {
        "ADR 0015": (
            "This record is written in parts, each by the ticket that implements its rule, so that its implementation "
            "and reviews can check it against the procedures they change.",
            "This part records per-Claim timing.",
            "The user decided (2026-10-14 and 2026-10-15; the [spec](../specs/retained-passes.md) carries the "
            "acceptance):",
            "In the Automatic flow, each Claim's code review and then outcome verification run once that Claim is "
            "implemented and committed, replacing the rule that reviews start once the reviewed Plan is implemented.",
            "It is the only review timing in auto: no setting or Plan statement selects another.",
            "A single-Claim Plan is unchanged.",
            "Implementation and reviews in one working tree stay serial, so a Claim with no dependency still waits for a "
            "review call running in the same working tree.",
            "A Claim that lists another under Blocked by, or otherwise depends on it as its Plan states, starts only "
            "after that Claim has valid APPROVED and CONFIRMED.",
            "Claims with no such dependency do not wait for other Claims' passes.",
            "Where a Plan states no dependencies between its Claims, main follows the Plan's order and treats each Claim "
            "as depending on those before it.",
            "When a Claim's code review or outcome verification stops, its outcome verification cannot be resolved, it "
            "has a Deviation, or it would need Accept and land, every Claim that depends on it stops and main asks the "
            "user.",
            "The user may decide that named dependent Claims proceed; main records it under User decisions as a deferral "
            "of the upstream Claim whose scope names the dependent Claims allowed to start, and the upstream Claim stays "
            "a Pending-acceptance claim until the user's decision at the end of the Plan or until its passes become "
            "valid.",
            "This amends [ADR 0013](0013-only-what-a-claims-acceptance-needs-holds-its-completion.md): per-Claim review "
            "timing, which it deferred to separate work on retained passes, is now the only review timing in auto.",
        ),
        "ADR 0015#options": (
            "- **Review after the whole Plan is implemented**: a problem in an early Claim is found only after later "
            "Claims were built on it.",
            "- **A setting or Plan statement that chooses the timing**: two timings double the rules and tests.",
        ),
    }
    ADR_0013_NOTE = ("(Amended by ADR 0015: per-Claim review timing, deferred above to separate work on retained passes, "
                     "is now the only review timing in auto: each Claim's code review and then outcome verification run "
                     "once that Claim is implemented and committed, and a Claim that depends on another waits for its "
                     "valid APPROVED and CONFIRMED.)")


    # Acceptance item 18: the replaced statements that reviews start once the reviewed Plan is implemented.
    REPLACED = {
        "plan-review.md": (
            "In auto, once the reviewed plan is implemented, follow",
            "Once a plan is implemented, each claim's reviews judge it",
        ),
        "SKILL.md#Plan review": (
            "plan-driven work also needs code review and then outcome verification once implemented,",
        ),
    }

    # Acceptance item 18 and the Testing Decisions: the verifier template and the installed policy are unchanged, as
    # at v0.25.0 (line endings normalised to LF, as .gitattributes stores them).
    UNCHANGED = {
        "templates/agents/verifier.md": "7d8fb644a46bc824244d012c147fa2a357d00ee2c588bf0111c1655e43f78fb0",
        "templates/review-auto.md": "74d02a9476bf4013f9f474eed0a0d98d5e7ae5c370f49044313c20ca39b49c97",
    }

    def new_pins(self):
        pins = {}
        for group in (self.TIMING, self.DEPENDENT, self.STOPPED_UPSTREAM, self.CONTEXT, self.ADR):
            for place, sentences in group.items():
                pins.setdefault(place, []).extend(sentences)
        pins.setdefault("ADR 0013", []).append(self.ADR_0013_NOTE)
        return pins

    def test_per_claim_timing_is_the_only_timing_in_auto(self):
        self.assert_pinned(self.TIMING)
        # Remove-auto-land ticket 01 (01.10, B6.3): the comparison with the rule before 0.26.0 is gone.
        self.assertNotIn("A plan with a single claim is unchanged.", self.source("review-state.md#Per-claim timing"))

    def test_a_dependent_claim_waits_for_its_upstream_passes(self):
        self.assert_pinned(self.DEPENDENT)

    def test_a_stopped_upstream_claim_stops_its_dependants_until_the_user_defers_it(self):
        self.assert_pinned(self.STOPPED_UPSTREAM)

    def test_the_timing_rules_sit_beside_the_serial_rule(self):
        # Per-claim timing and Dependent claims come right before Serial within a working tree, which they rely on.
        text = (config.ROOT / self.PATHS["review-state.md"]).read_text(encoding="utf-8")
        section = text.split("## Validity and completion", 1)[1].split("\n## ", 1)[0]
        labels = [line.split("**", 2)[1] for line in section.splitlines() if line.startswith("- **")]
        index = labels.index("Per-claim timing.")
        self.assertEqual(labels[index:index + 3],
                         ["Per-claim timing.", "Dependent claims.", "Serial within a working tree."])

    def test_glossary_states_per_claim_timing(self):
        self.assert_pinned(self.CONTEXT)

    def test_adr_0015_records_per_claim_timing_and_amends_adr_0013(self):
        self.assert_pinned(self.ADR)
        lines = self.source("ADR 0013").splitlines()
        self.assertIn(self.ADR_0013_NOTE, lines)
        self.assertEqual(sum(line.startswith("(Amended by ADR 0015:") for line in lines), 1)

    def test_reviews_no_longer_start_once_the_plan_is_implemented(self):
        # Split-test-guards ticket 02 (Acceptance 02.1): a phrase gone from a whole delegation rule file is gone from
        # every delegation rule file and entry point; one gone from a block keeps its block scope.
        scope = feather_support.rule_scope_texts(normalise=True)
        for place, phrases in self.REPLACED.items():
            text = self.source(place)
            for phrase in phrases:
                with self.subTest(place=place, phrase=phrase[:60]):
                    self.assertNotIn(phrase, text)
                    if feather_support.is_delegation_rule_file(self.PATHS.get(place, "")):
                        feather_support.assert_absent_in_scope(self, phrase, texts=scope)

    # Repo trust split ticket 01 (0.29.0) changes the verifier template and the installed policy, so their digests are
    # no longer compared with the current files; the comparison with the tagged text below keeps the record of what
    # this release left unchanged.

    def tagged(self, place, path=None, allow_absent=False):
        """The whole file behind a place (or a repository path) at the tag. A place of a delegation rule file is read
            under its TAGGED_PATHS name through the whole-file read: required unless allow_absent, which gives '' for a
            missing file. Any other file is '' when it did not exist there. Skips without the tag."""
        name = place.partition("#")[0]
        if path is None and name in TAGGED_PATHS:
            return feather_support.rule_text_or_empty(
                feather_support.tagged_rule_file(self, TAGGED_PATHS[name], self.TAG, allow_absent=allow_absent))
        path = path or self.PATHS[name]
        try:
            shown_code, shown = git_read(self.GIT_READ, self.TAG, path)
            known_code, _ = git_read(self.GIT_READ, self.TAG, None)
        except (OSError, subprocess.TimeoutExpired) as error:
            self.skipTest(f"Git cannot be run, so the {self.TAG} text cannot be read: {error}")
        if known_code != 0:
            self.skipTest(f"no {self.TAG} in this checkout")
        return shown.decode("utf-8") if shown_code == 0 else ""

    def test_every_new_pin_fails_on_the_v0_25_0_text(self):
        for place, sentences in self.new_pins().items():
            # Only new text is checked absent, so the file may be absent at the tag.
            text = self.tagged(place, allow_absent=True)
            for sentence in sentences:
                with self.subTest(place=place, sentence=sentence[:60]):
                    self.assertFalse(sentence in text, f"{place} already said this at {self.TAG}")

    def test_every_absence_pin_matches_the_v0_25_0_text(self):
        for place, phrases in self.REPLACED.items():
            text = self.tagged(place)  # required: the replaced text is checked present at the tag
            for phrase in phrases:
                with self.subTest(place=place, phrase=phrase[:60]):
                    self.assertIn(phrase, text)

    def test_the_unchanged_pins_match_the_v0_25_0_text(self):
        for path, digest in self.UNCHANGED.items():
            text = self.tagged(path, path).replace("\r\n", "\n")
            with self.subTest(path=path):
                self.assertEqual(hashlib.sha256(text.encode("utf-8")).hexdigest(), digest)


class FixedPassesTests(unittest.TestCase):
    """Ticket 02: whole-sentence pins of fixed passes, S5, S7, off mode and the brief for another Claim's acceptance
    checks, absence pins of the replaced file-level reopening in auto, a pin of the unchanged reviewer template, and a
    check that every new pin fails on the text at tag v0.25.0. It reuses ticket 01's readers rather than changing them."""

    ADR_0006 = "0006-review-state-validity-and-completion.md"
    PATHS = {**PerClaimTimingTests.PATHS, "ADR 0006": f"docs/adr/{ADR_0006}"}
    TAG = PerClaimTimingTests.TAG
    GIT_READ = PerClaimTimingTests.GIT_READ
    PART = "Fixed passes"

    @classmethod
    def source(cls, name: str) -> str:
        """As ticket 01's reader, plus 'ADR 0015#part' (this ticket's part of ADR 0015) and 'ADR 0006'."""
        if name == "ADR 0015#part":
            text = (config.ROOT / cls.PATHS["ADR 0015"]).read_text(encoding="utf-8")
            return text.split(f"\n## {cls.PART}\n", 1)[1].split("\n## ", 1)[0]
        if name == "ADR 0006":
            return (config.ROOT / cls.PATHS[name]).read_text(encoding="utf-8")
        return PerClaimTimingTests.source(name)

    assert_whole_sentence = feather_support.stop_threshold_assert_whole_sentence

    assert_pinned = feather_support.stop_threshold_assert_pinned

    tagged = PerClaimTimingTests.tagged

    # Acceptance item 4 and S5: fixed passes in auto, their condition, who fixes a finding and what still reopens.
    FIXED = {
        "review-state.md#What a pass covers": (
            # Kept-results ticket 01 (docs/specs/kept-results.md, 5.1): or the user's No-repeat decision names the edit.
            "A later change to a claim's files or to what they depend on reopens code review and outcome verification "
            "for that claim, except where its passes stay fixed in auto as described below or the user's No-repeat "
            "decision keeps a named edit from reopening them, as the [no-repeat reference](no-repeat.md) states;",
            "In auto, a claim's valid APPROVED and CONFIRMED are a judgement of the commit they judged and stay fixed: "
            "they are not reopened by a change to the claim's files or to what they depend on that lies within the range "
            "judged by another claim's completed code review and outcome verification of the same plan, both of which "
            "passed; a fix claim counts as another claim.",
            "A Blocking finding in that other claim's reviews is that claim's to fix.",
            # Delegation dedupe ticket 02: the reference to code review's step 2 uses the explicit-read form.
            "For which files of another claim's acceptance checks a claim may change, and what its code review then "
            "checks, read the [code-review procedure](code-review.md)'s step 2 and follow it.",
            "Any other change keeps the file-level rules above, such as an edit outside the plan's claims, a rebase, an "
            "environment or test target change, a change to the claim's reading set, or a change whose claim ends without "
            "both passes.",
            "Fixed passes do not change what reopens a Security-critical claim's HELD.",
        ),
    }
    S5 = ("Passes stay fixed only for a change inside the range judged by another claim's completed code review and "
          "outcome verification of the same plan that both passed: when that claim's review stops, is cancelled, is "
          "deferred or ends in accept and land without both passes, its changes reopen the claims whose files or "
          "dependencies they touch, under the file-level rules above.")
    # Acceptance item 15 for these rules: off keeps file-level reopening whichever claim made the change.
    OFF = ("Fixed passes hold in auto only: in off, a later change to a claim's files or to what they depend on reopens "
           "its code review and outcome verification under the file-level rules above, whichever claim made it.")
    S7 = ("When automatic review is turned off for a plan before the user's decision at the end of the plan, as Accept "
          "and land at the end of the plan describes, every fixed pass whose claim's files or dependencies another claim "
          "changed after it is reopened under the file-level rules above, and the cross-session rules of off apply from "
          "then on, as Resumed sessions describes.")
    # Acceptance item 14, the limits of fixed passes. Remove-restatements ticket 01 (item 5): What a pass covers no
    # longer restates them; Accept and land at the end of the plan states them in its list of what this flow does not
    # check (DecisionAtTheEndTests.NOT_CHECKED), so LIMITS is now the deleted sentence and OWNED_LIMITS the owner's.
    LIMITS = ("Fixed passes have limits this flow does not check: a later claim's reviewer reads only its own reading set "
              "and may not know an earlier claim's design intent, and a property of an earlier claim that no acceptance "
              "check the final check runs covers can be broken without the final check noticing.")
    OWNED_LIMITS = ("a later claim's reviewer reads only its own reading set and may not know an earlier claim's design "
                    "intent; a property of an earlier claim that no rerun acceptance check covers can be broken without "
                    "the final check noticing")

    # Acceptance item 5: the reading-set condition, how main decides the files, the brief's stated exception and the
    # weakening check; review state's Reading set points to it.
    ACCEPTANCE_CHECKS = {
        "code-review.md": (
            "In auto, a claim may change a file that another claim's acceptance checks run or read, such as its tests, "
            "expected values, fixtures, discovery or runner configuration and their support code, only where the "
            "changing claim's own reading set states that it does; otherwise the change is a Deviation and a Blocking "
            "finding.",
            "Main decides which files these are from the changing claim's commit, files it adds included, and counts a "
            "file it cannot rule out as one of them.",
            "When the changing claim's diff changes such a file, the brief names those files and also carries the "
            "acceptance of each claim whose checks the file serves, as a stated exception to the rule that a brief "
            "carries only the recorded reading set, and the reviewer checks from the diff that the change does not "
            "weaken that acceptance, for example by loosening an assertion, replacing a fixture or turning off discovery; "
            "a weakening is a Blocking finding.",
            "The installed reviewer definition is unchanged: the brief states this check.",
        ),
        "review-state.md#Reading set": (
            "In auto, a code review brief also carries another claim's acceptance where the code-review procedure's step "
            "2 adds it for a claim that changes that claim's acceptance checks: read the [code-review "
            "procedure](code-review.md)'s step 2 and follow it.",
        ),
    }

    # Acceptance item 16, for these rules: the glossary entries name fixed passes; delegation dedupe 04 replaced their
    # restatement, which differed from review state's (an environment change reopens only verification), with a pointer.
    CONTEXT = {
        "CONTEXT.md#Code review": (
            "When its APPROVED stays valid, and when it stays fixed in the Automatic flow, is review state's What a pass "
            "covers.",
        ),
        "CONTEXT.md#Outcome verification": (
            "When its CONFIRMED stays valid, and when it stays fixed in the Automatic flow, is review state's What a pass "
            "covers.",
        ),
    }

    # Acceptance item 16, for these rules: ADR 0015's part on fixed passes and S5 amends ADR 0006 (what a pass covers).
    ADR = {
        "ADR 0015#part": (
            "This part records fixed passes.",
            "The user decided (2026-10-14 and 2026-10-15, the second day after a security analysis; the "
            "[spec](../specs/retained-passes.md) carries the acceptance and its security invariants):",
            "- **Passes stay fixed.** In auto, a Claim's valid APPROVED and CONFIRMED are a judgement of the commit they "
            "judged and are not reopened by a change to the Claim's files or to what they depend on that lies within the "
            "range judged by another Claim's completed code review and outcome verification of the same Plan, both of "
            "which passed; a fix Claim counts as another Claim.",
            "A Blocking finding in that other Claim's reviews is that Claim's to fix.",
            "- **A fixed pass needs a passing review of the change.** A Claim's passes stay fixed only for a change "
            "inside that range.",
            "When that other Claim's review stops, is cancelled, is deferred or ends in Accept and land without both "
            "passes, its changes reopen the Claims whose files or dependencies they touch, under the earlier rules.",
            "- **What still reopens.** Any other change keeps the earlier rules: an edit outside the Plan's Claims, a "
            "rebase, an environment or test target change, a change to the Claim's reading set, or a change whose Claim "
            "ends without both passes.",
            "What reopens a Security-critical claim's HELD is unchanged by this part.",
            "- **Another Claim's acceptance checks.** A Claim may change a file that another Claim's acceptance checks "
            "run or read, such as its tests, expected values, fixtures, discovery or runner configuration and their "
            "support code, only where the changing Claim's own reading set states that it does; otherwise the change is "
            "a Deviation and a Blocking finding.",
            "Main decides which files these are from the changing Claim's commit, files it adds included, and counts a "
            "file it cannot rule out as one of them.",
            "When the changing Claim's diff changes such a file, its code review brief also carries the acceptance of "
            "each Claim whose checks the file serves, as a stated exception to the rule that a brief carries only the "
            "recorded reading set, and the reviewer checks from the diff that the change does not weaken that "
            "acceptance; a weakening is a Blocking finding.",
            "The installed reviewer definition is unchanged; the code review procedure states this in the brief.",
            "- **Off mode and leaving auto.** Fixed passes hold in auto only, and off keeps the earlier rules.",
            "When automatic review is turned off for a Plan before the user's decision at the end of the Plan, every "
            "fixed pass whose Claim's files or dependencies another Claim changed after it is reopened under the earlier "
            "rules, and the cross-session rules of off apply from then on.",
            "- **Limits.** A later Claim's reviewer reads only its own reading set and may not know an earlier Claim's "
            "design intent, and a property of an earlier Claim that no acceptance check the final check runs covers can "
            "be broken without the final check noticing.",
            "This amends [ADR 0006](0006-review-state-validity-and-completion.md) (what a pass covers): in auto, a "
            "change to a Claim's files or dependencies within the range another Claim's passing code review and outcome "
            "verification of the same Plan judged no longer reopens the Claim's code review and outcome verification.",
            "- **Keep file-level reopening in auto**: it chains reviews through shared files.",
            "- **Carry every earlier Claim's acceptance into later reviews**: it widens every review.",
        ),
    }
    ADR_0006_NOTE = ("(Amended by ADR 0015: in auto, a Claim's valid APPROVED and CONFIRMED are not reopened by a change "
                     "to its files or dependencies that lies within the range another Claim of the same Plan had judged "
                     "by a completed code review and outcome verification that both passed; every other change, and "
                     "every change in off, still reopens them as above.)")

    # Acceptance item 17, for these rules: (English label, Chinese label, English sentence, Chinese sentence).
    README_PAIRS = (
        ("Fixed passes", "固定的通過",
         "Fixed passes have limits: a later claim's reviewer reads only its own reading set and may not know an earlier "
         "claim's design intent, and a property of an earlier claim that no acceptance check the final check runs covers "
         "can be broken without the final check noticing.",
         "固定的通過有其限制：後面 claim 的 reviewer 只讀它自己的閱讀範圍，可能不知道前面 claim 的設計用意；前面 claim 的某項"
         "性質，若沒有任何最終檢查執行的驗收檢查涵蓋，就可能被破壞而最終檢查沒有發現。"),
    )

    # Acceptance item 18: the replaced statements of file-level reopening in auto, which said any later change to a
    # claim's files reopens its passes.
    REPLACED = {
        "review-state.md": (
            "A later change to a claim's files or to what they depend on reopens code review and outcome verification "
            "for that claim;",
        ),
        "README.md": ("Changing a claim's files or what they depend on reopens its code review and verification;",),
        "README.zh-TW.md": ("改動 claim 的檔案或其相依項目，會重新打開程式碼審查與驗證；",),
        "reference.md": ("Changing a claim's files or what they depend on reopens its code review and verification;",),
        "reference.zh-TW.md": ("改動 claim 的檔案或其相依項目，會重新打開程式碼審查與驗證；",),
    }

    # Acceptance item 5 and the Implementation Decisions "Unchanged": the reviewer template is unchanged, as at v0.25.0
    # (line endings normalised to LF, as .gitattributes stores them).
    UNCHANGED = {"templates/agents/reviewer.md": "5c1684aed6bb3371beaf083f51232ed58e14fa383507f30deaa0d0469ad2beff"}

    def new_pins(self):
        pins = {}
        for group in (self.FIXED, self.ACCEPTANCE_CHECKS, self.CONTEXT, self.ADR):
            for place, sentences in group.items():
                pins.setdefault(place, []).extend(sentences)
        pins["review-state.md#What a pass covers"].extend((self.S5, self.OFF, self.S7))
        pins.setdefault("ADR 0006", []).append(self.ADR_0006_NOTE)
        for en_label, zh_label, english, chinese in self.README_PAIRS:
            pins.setdefault(f"reference.md#{en_label}", []).append(english)
            pins.setdefault(f"reference.zh-TW.md#{zh_label}", []).append(chinese)
        return pins

    def test_passes_stay_fixed_in_auto_and_every_other_change_keeps_file_level_reopening(self):
        self.assert_pinned(self.FIXED)

    def test_s5_a_fixed_pass_needs_a_passing_review_of_the_change(self):
        self.assert_pinned({"review-state.md#What a pass covers": (self.S5,)})

    def test_off_mode_keeps_file_level_reopening(self):
        # Fails if off loses file-level reopening: the off sentence and the rule it keeps must both stand.
        self.assert_pinned({"review-state.md#What a pass covers": (self.OFF, self.FIXED[
            "review-state.md#What a pass covers"][0])})

    def test_s7_leaving_auto_during_a_plan_reopens_fixed_passes(self):
        self.assert_pinned({"review-state.md#What a pass covers": (self.S7,)})

    def test_the_limits_of_fixed_passes_are_stated(self):
        # Remove-restatements ticket 01 (item 5): stated once, in Accept and land at the end of the plan's list.
        self.assertNotIn(self.LIMITS, self.source("review-state.md#What a pass covers"))
        owner = self.source("review-state.md#Accept and land at the end of the plan")
        self.assertIn("What this flow does not check is: " + self.OWNED_LIMITS, owner)

    def test_another_claims_acceptance_checks_get_a_weakening_check(self):
        self.assert_pinned(self.ACCEPTANCE_CHECKS)
        # The brief's rule that it carries only the recorded reading set still stands beside the stated exception.
        # Delegation dedupe ticket 02: code review points to the owner, which states the rule beside its exceptions.
        self.assertIn("Main supplies the recorded reading set as [review state](review-state.md)'s Reading set describes.",
                      self.source("code-review.md"))
        self.assertIn("and the briefs use only the recorded reading set, except as the Adversarial review procedure's "
                      "step 2 adds for a claim that owns a composed review: read the [Adversarial review "
                      "procedure](adversarial-review.md)'s step 2 and follow it.",
                      self.source("review-state.md#Reading set"))

    def test_glossary_states_fixed_passes(self):
        self.assert_pinned(self.CONTEXT)

    def test_adr_0015_records_fixed_passes_and_amends_adr_0006(self):
        self.assert_pinned(self.ADR)
        text = self.source("ADR 0015")
        self.assertEqual(text.count(f"\n## {self.PART}\n"), 1)
        # This part follows ticket 01's part, after its Consequences.
        self.assertLess(text.index("\n## Consequences\n"), text.index(f"\n## {self.PART}\n"))
        lines = self.source("ADR 0006").splitlines()
        self.assertIn(self.ADR_0006_NOTE, lines)
        self.assertEqual(sum(line.startswith("(Amended by ADR 0015:") for line in lines), 1)

    def test_both_readmes_explain_fixed_passes(self):
        for en_label, zh_label, english, chinese in self.README_PAIRS:
            for place, sentence in ((f"reference.md#{en_label}", english), (f"reference.zh-TW.md#{zh_label}", chinese)):
                with self.subTest(place=place, sentence=sentence[:40]):
                    self.assert_whole_sentence(sentence, self.source(place))

    def test_the_fixed_passes_bullet_follows_ticket_01s_bullets(self):
        for path, label, previous in (("reference.md", "Fixed passes", "Dependent claims"),
                                      ("reference.zh-TW.md", "固定的通過", "相依的 claim")):
            labels = [line[4:].split("**", 1)[0].rstrip(":：") for line in self.source(path).splitlines()
                      if line.startswith("- **")]
            with self.subTest(path=path):
                self.assertEqual(labels[labels.index(previous) + 1], label)

    def test_file_level_reopening_in_auto_is_replaced(self):
        # Split-test-guards ticket 02 (Acceptance 02.1): a phrase gone from a whole delegation rule file is gone from
        # every delegation rule file and entry point; one gone from a block keeps its block scope.
        scope = feather_support.rule_scope_texts(normalise=True)
        for place, phrases in self.REPLACED.items():
            text = self.source(place)
            for phrase in phrases:
                with self.subTest(place=place, phrase=phrase[:60]):
                    self.assertNotIn(phrase, text)
                    if feather_support.is_delegation_rule_file(self.PATHS.get(place, "")):
                        feather_support.assert_absent_in_scope(self, phrase, texts=scope)

    # Repo trust split ticket 01 (0.29.0) changes the reviewer template, so its digest is no longer compared with the
    # current file; the comparison with the tagged text below keeps the record of what this release left unchanged.

    def tagged_place(self, place, allow_absent=False):
        """The whole file behind a place at the tag; this ticket's ADR part and ADR 0006 included. A delegation rule
        file is read under its TAGGED_PATHS name, as tagged describes."""
        name = place.partition("#")[0]
        if name in TAGGED_PATHS:
            return self.tagged(place, allow_absent=allow_absent)
        return self.tagged(place, self.PATHS[name])

    def test_every_new_pin_fails_on_the_v0_25_0_text(self):
        for place, sentences in self.new_pins().items():
            # Only new text is checked absent, so the file may be absent at the tag.
            text = self.tagged_place(place, allow_absent=True)
            for sentence in sentences:
                with self.subTest(place=place, sentence=sentence[:60]):
                    self.assertFalse(sentence in text, f"{place} already said this at {self.TAG}")

    def test_every_absence_pin_matches_the_v0_25_0_text(self):
        for place, phrases in self.REPLACED.items():
            text = self.tagged_place(place)
            for phrase in phrases:
                with self.subTest(place=place, phrase=phrase[:60]):
                    self.assertIn(phrase, text)

    def test_the_reviewer_template_matches_the_v0_25_0_text(self):
        for path, digest in self.UNCHANGED.items():
            text = self.tagged(path, path).replace("\r\n", "\n")
            with self.subTest(path=path):
                self.assertEqual(hashlib.sha256(text.encode("utf-8")).hexdigest(), digest)


class FinalCheckAndFixClaimsTests(unittest.TestCase):
    """Ticket 03: whole-sentence pins of the final check's reruns, attributed fixes, fix Claims, S4 and the stop, the
    Plan's base revision in every brief (S1), the reading-set confirmation (S3), findings about an earlier Claim, off
    keeping today's final check, a pin of the unchanged adversary template, and a check that every new pin fails on the
    text at tag v0.25.0. It reuses ticket 01's readers rather than changing them."""

    PATHS = {**PerClaimTimingTests.PATHS,
             "adversarial-review.md": "skills/delegation/references/adversarial-review.md"}
    TAG = PerClaimTimingTests.TAG
    GIT_READ = PerClaimTimingTests.GIT_READ
    PART = "The final check and fix Claims"

    @classmethod
    def source(cls, name: str) -> str:
        """As ticket 01's reader, plus '<procedure>#<step number>', 'adversarial-review.md' (the whole procedure) and
            'ADR 0015#part' (this ticket's part of ADR 0015)."""
        if name == "ADR 0015#part":
            text = (config.ROOT / cls.PATHS["ADR 0015"]).read_text(encoding="utf-8")
            return text.split(f"\n## {cls.PART}\n", 1)[1].split("\n## ", 1)[0]
        path, _, part = name.partition("#")
        if part.isdigit() or path == "adversarial-review.md":
            return feather_support.post_fix_source(name)
        return PerClaimTimingTests.source(name)

    assert_whole_sentence = feather_support.stop_threshold_assert_whole_sentence

    assert_pinned = feather_support.stop_threshold_assert_pinned

    tagged = PerClaimTimingTests.tagged

    FINAL = "review-state.md#Final check"

    # S3 and Acceptance item 7: the reading-set confirmation before the final check, and the reruns.
    # Delegation dedupe ticket 02: the reference to plan review's step 5 uses the explicit-read form.
    S3 = ("In auto, before the final check main confirms that each claim's reading set is unchanged from its recorded "
          "content or hash, as Reading set describes; a change the user did not authorise is a material deviation: read "
          "the [plan-review procedure](plan-review.md)'s step 5 and follow it.")
    RERUNS = ("In auto, the final check also reruns every claim's primary acceptance at the commit to be landed or "
              "tagged, taken from the claim's recorded reading set, within the same Execution rules.")

    # Acceptance item 7: the attributed fix, the fix Claim for an unattributed failure, the rerun and the stop.
    FIXES = (
        # Delegation rule conflicts ticket 01 (C): the failure itself reopens no other claim, or no claim when it is
        # unattributed, and what the fix's changes reopen is as What a pass covers states.
        "In auto, a failure attributed with evidence to a claim is fixed by that claim: the fix goes through that claim's "
        "code review and outcome verification, with the failure's output as evidence, their counts continuing as for a "
        "reopened call, as Reopened calls describes; the failure itself reopens no other claim, and what that claim's "
        "fix changes reopens is as What a pass covers states.",
        "In auto, a failure that cannot be attributed with evidence is fixed as a fix claim; the failure itself reopens "
        "no claim, and what the fix claim's changes reopen is as What a pass covers states.",
        "The final check runs again after each fix.",
        "When the final check fails at as many different commits in a row as the Stop threshold in effect, without "
        "passing in between, main stops fixing and asks the user.",
    )

    # Acceptance item 7: what a fix Claim is, added without asking, classified by what it changes.
    FIX_CLAIM = (
        "A fix claim is a claim main adds to the plan for one fix: its acceptance is that the failing check passes, or, "
        "for a defect [code review](code-review.md) step 5 assigns to a fix claim, that the reported defect is fixed; its "
        "reading set is the plan's text with that failure or defect; and it gets code review and outcome verification "
        "with counts of its own.",
        # Delegation dedupe ticket 02, H10.
        "Main adds a fix claim without asking: it gets no plan review and no ticket, and main "
        "keeps it in the session's state and in any active handoff; a fix beyond the plan's scope is a Deviation, as "
        "Deviations describes.",
        # Delegation rule conflicts ticket 01 (O2): what holds for a Security-critical fix claim is stated once.
        "A fix claim is classified as Security-critical by what it changes, and main still does not ask: a "
        "Security-critical fix claim gets no plan review, security analysis or Adversarial review, so it needs accept "
        "and land for its missing HELD, and main discloses it, with its problem, a summary of the fix and that it had no "
        "Adversarial review, in the decision Accept and land at the end of the plan describes, where the user decides "
        "whether to land with it.",
    )

    # S4: a fix Claim never changes what it is judged by.
    # Delegation dedupe ticket 02: the reference to code review's step 2 uses the explicit-read form.
    S4 = ("A fix claim never changes the check whose failure it fixes or another claim's acceptance checks, the files "
          "the code-review procedure's step 2 describes: read the [code-review procedure](code-review.md)'s step 2 and "
          "follow it; a fix that needs to is a Deviation and stops main to ask the user.")

    # Acceptance item 14 for the final check, and the residual risks "Check output" and "Security-critical fix Claims".
    LIMITS = (
        "The final check does not repeat everything at the final commit: acceptance items other than a claim's primary "
        "acceptance are not rerun there, and an acceptance check that cannot be rerun, such as a manual check, is not "
        "repeated there.",
        "Repository code that a check runs controls its own output, so it can make a check pass that should fail, hide "
        "that a check ran fewer tests, or make a failure point at the wrong claim; the last only misdirects a fix, after "
        "which the final check runs again.",
    )
    # Delegation rule conflicts ticket 01 (O2, C): the restatement of what holds for a Security-critical fix claim is
    # gone, since FIX_CLAIM states it once, and "no claim is reopened" is no longer written for any failure.
    REMOVED_RESTATEMENTS = {
        FINAL: (
            "A fix claim that changes a security control gets no plan review, security analysis or Adversarial review; "
            "it is disclosed at the end, and the user decides whether to land with it.",
            "changes a security control",
            "no claim is reopened",
            "no other claim is reopened",
        ),
        "review-state.md#Non-blocking findings": ("without reopening the earlier claim",),
    }

    # Acceptance item 15: off keeps today's final check, a failure that cannot be attributed reopening every claim. These
    # replace completion criteria ticket 02's two failure sentences, whose pins (S8) now name off.
    OFF = (
        "In off, the final check keeps its earlier rules, without the reruns, fix claims and stop above: a failure "
        "reopens the claims it affects under the existing rules, and its output goes with it to the reopened claims' "
        "reviews as evidence; landing and release wait for their passes again.",
        "In off, a failure that cannot be attributed with evidence reopens every claim the check covers.",
    )

    # The Stop threshold section's "Not counted": still not a counted step, while the stop uses the value.
    NOT_COUNTED = ("In auto, the stop after the final check fails at as many different commits in a row as the Stop "
                   "threshold in effect, as Final check describes, uses the Stop threshold's value, while the final "
                   "check is still not a counted step: its runs change no step's count.")

    # S1 and Acceptance item 6: the Plan's base revision in every brief, main's judgement from Git, and a defect
    # introduced after it fixed rather than only recorded.
    S1 = {
        "review-state.md#Evidence for a regression": (
            "In auto, every such brief also names, beside the claim's base revision, the plan's base revision, the "
            "commit the plan's implementation started from, which main establishes itself from Git in this session.",
            "Main, not the role, judges from Git whether a finding a role reports as pre-existing was introduced after "
            "the plan's base revision; such a finding is a defect of the plan, handled as [code review](code-review.md) "
            "step 5 describes, or, for a broken security invariant, a BROKEN of the claim whose invariant it breaks.",
        ),
        # Delegation dedupe ticket 02: the brief requirement stays in each procedure; who judges a pre-existing finding
        # is review state's Evidence for a regression, pinned above.
        "code-review.md#2": (
            "In auto, every such brief also names the plan's base revision beside the claim's base revision, as that "
            "bullet describes.",
        ),
        "outcome-verification.md#2": (
            "In auto, every such brief also names the plan's base revision beside the claim's base revision, as that "
            "bullet describes.",
        ),
        "adversarial-review.md#2": (
            "In auto, every such brief also names the plan's base revision beside the claim's base revision, and main "
            "judges a vulnerability the adversary reports as pre-existing, as that bullet describes.",
        ),
    }
    EARLIER_CLAIM = {
        "code-review.md#5": (
            "In auto, when a claim's review finds a problem in an earlier claim of the same plan, main judges from Git "
            "whether it predates the plan's base revision, as [review state](review-state.md)'s Evidence for a "
            "regression describes.",
            "A problem that predates the plan's base revision is a Non-blocking finding, recorded in the Follow-up "
            "record, and the later claim fixes it only when its own acceptance needs it, reviewed in its own reviews.",
            "A defect introduced after the plan's base revision is not a pre-existing issue and is not only recorded: "
            "when the later claim's acceptance needs it fixed, the later claim fixes it within its own reviews; "
            # Delegation rule conflicts ticket 01 (C): the defect itself reopens nothing; what the fix's changes reopen
            # is as What a pass covers states.
            "otherwise main fixes it as a fix claim, as [review state](review-state.md)'s Final check describes.",
            "In either case the defect itself does not reopen the earlier claim, and what the fix's changes reopen is as "
            "[review state](review-state.md)'s What a pass covers states.",
            "A security problem or data loss that the later claim's change introduces into what an earlier claim "
            "delivers is the later claim's Blocking finding, as [review state](review-state.md)'s Security findings "
            "describes; when a later claim changes a security control, main classifies it again as Security-critical "
            "by what the change does, as [plan review](plan-review.md) describes.",
        ),
        "review-state.md#Non-blocking findings": (
            "In auto, a defect that an earlier claim of the same plan introduced after the plan's base revision is not a "
            # Delegation rule conflicts ticket 01 (C): only a pointer to code review's step 5.
            "pre-existing issue and is not only recorded: read the [code-review procedure](code-review.md)'s step 5 and "
            "follow it.",
        ),
        # Remove-restatements ticket 02 (item 4): the Adversarial review procedure's sentence that a fix claim gets no
        # Adversarial review is deleted; review state's Final check owns it (FIX_CLAIM above), and At the final commit
        # keeps "other than a fix claim" (tests/test_feather_delegation_dedupe.py, RemoveRestatementsProceduresTests).
    }

    # Acceptance item 16, for these rules: the glossary states fix Claims, the Plan's base revision and the stop.
    CONTEXT = {
        "CONTEXT.md#Claim": (
            "In the Automatic flow, main may add a fix Claim to a Plan for one fix that the final check or a later "
            "Claim's review needs, without asking; it is a Claim with its own acceptance, reading set and counts, as "
            "review state's Final check states.",
        ),
        "CONTEXT.md#Non-blocking finding": (
            "In the Automatic flow, a defect that an earlier Claim of the same Plan introduced after the Plan's base "
            "revision is not a pre-existing issue, and is fixed rather than only recorded.",
        ),
        "CONTEXT.md#Stop threshold": (
            # Delegation rule conflicts ticket 01 (A).
            "The number of consecutive automatic calls without a pass that stops one step of the Automatic flow for a "
            "Plan or Claim, after which the step waits for the user's own express request for another call.",
            "In the Automatic flow, the final check, which is not a counted step, also stops for the user when it fails "
            "at that many different commits in a row.",
        ),
    }

    # Acceptance item 16, for these rules: ADR 0015's part on the final check, fix Claims and the Plan's base revision,
    # amending ADR 0013 (the unattributed final check failure).
    ADR = {
        "ADR 0015#part": (
            "This part records the final check's reruns, fix Claims and the Plan's base revision.",
            "The user decided (2026-10-14 and 2026-10-15, the second day after a security analysis; the "
            "[spec](../specs/retained-passes.md) carries the acceptance and its security invariants):",
            "- **Reruns.** Before the final check, main confirms that each Claim's reading set is unchanged from its "
            "recorded content or hash; a change the user did not authorise is a material Deviation.",
            "In auto the final check runs at the final commit, as before, and also reruns every Claim's primary "
            "acceptance there, taken from its recorded reading set, within repository safety's Execution rules.",
            "- **Attributed failures.** A failure attributed with evidence to a Claim is fixed by that Claim: the fix "
            "goes through that Claim's code review and outcome verification, their counts continuing as for a reopened "
            "call, and no other Claim is reopened.",
            "- **Fix Claims.** A failure that cannot be attributed with evidence is fixed as a fix Claim, and no Claim is "
            "reopened.",
            "A fix Claim is a Claim main adds to the Plan for one fix: its acceptance is that the failing check passes, "
            "or, for a defect a later Claim's review found, that the reported defect is fixed; its reading set is the "
            "Plan's text with that failure or defect; and it gets code review and outcome verification with counts of "
            "its own.",
            "Main adds it without asking, as it makes a fix today: it gets no plan review and no ticket; a fix beyond the "
            "Plan's scope is a Deviation.",
            "A fix Claim never changes the check whose failure it fixes or another Claim's acceptance checks; a fix that "
            "needs to is a Deviation and stops main to ask the user.",
            "A fix Claim that changes a security control is classified as Security-critical by what it does, and main "
            "still does not ask: it gets no Adversarial review and is disclosed at the end with its problem and a "
            "summary of the fix.",
            "- **The stop.** The final check runs again after each fix.",
            "When it fails at as many different commits in a row as the Stop threshold in effect, without passing in "
            "between, main stops fixing and asks the user.",
            "The final check is still not a counted step; this stop only uses the Stop threshold's value.",
            "- **The Plan's base revision.** Every brief of a Claim's code review, outcome verification and Adversarial "
            "review names, besides the Claim's base revision, the Plan's base revision, which main establishes itself "
            "from Git in this session.",
            "Main, not the role, judges from Git whether a finding a role reports as pre-existing was introduced after "
            "it; such a finding is a defect of the Plan or, for a broken security invariant, a BROKEN of the Claim whose "
            "invariant it breaks.",
            "When a later Claim's review finds a problem in an earlier Claim of the same Plan, a problem that predates "
            "the Plan's base revision is a Non-blocking finding that the later Claim fixes only when its own acceptance "
            "needs it; a defect introduced after it is not a pre-existing issue: the later Claim fixes it when its "
            "acceptance needs it, and otherwise main fixes it as a fix Claim, without reopening the earlier Claim.",
            "A later Claim that changes a security control is classified again as Security-critical by what the change "
            "does.",
            "- **Off mode.** These rules hold in auto only: in off the final check keeps the earlier rules, a failure "
            "that cannot be attributed with evidence reopening every Claim the check covers.",
            "- **Limits.** Acceptance items other than the primary acceptance, and acceptance checks that cannot be "
            "rerun, such as a manual check, are not repeated at the final commit.",
            "- **Check output.** Repository code that a check runs controls its own output, so it can make a check pass "
            "that should fail, hide that a check ran fewer tests, or make a failure point at the wrong Claim; the last "
            "only misdirects a fix, after which the final check runs again.",
            "- **Security-critical fix Claims.** A fix Claim that changes a security control gets no plan review, "
            "security analysis or Adversarial review; it is disclosed at the end, and the user decides whether to land "
            "with it.",
            "This amends [ADR 0013](0013-only-what-a-claims-acceptance-needs-holds-its-completion.md) (the unattributed "
            "final check failure): in auto, a final check failure that cannot be attributed with evidence no longer "
            "reopens every Claim the check covers but is fixed as a fix Claim, and an attributed failure is fixed by its "
            "Claim without reopening any other.",
            "- **Reopen an earlier Claim for a defect it introduced**: it restores the chain fixed passes remove.",
            "- **Count a fix's own review calls to stop fixes that break each other**: each fix can pass its own "
            "reviews, so the count never reaches the Stop threshold.",
            "- **A new glossary term for a fix outside every Claim**: a fix Claim works as any Claim.",
            "- **Ask the user before a fix Claim that changes a security control**: it stops the Plan for a fix whose "
            "purpose is to make it work, so it is disclosed at the end instead.",
            "- **A forced fix round in which every Claim must pass a step before the next**: it adds a global ordering "
            "and ignores stops, INCONCLUSIVE, REJECT and deferral.",
        ),
    }
    # This ticket's note on ADR 0013's part on the final check, a line of its own beside ticket 01's note.
    ADR_0013_NOTE = ("(Further amended by ADR 0015: in auto, a final check failure that cannot be attributed with evidence "
                     "no longer reopens every Claim the check covers: it is fixed as a fix Claim, an attributed failure "
                     "is fixed by its Claim without reopening any other, and the final check also reruns every Claim's "
                     "primary acceptance.)")

    # Acceptance item 17, for these rules: (English label, Chinese label, English sentence, Chinese sentence).
    README_PAIRS = (
        ("Final check", "最終檢查",
         # Delegation rule conflicts ticket 01 (O2): a fix claim is classified by what it changes.
         "A fix claim is classified as Security-critical by what it changes, and main still adds it without asking: a "
         "Security-critical fix claim gets no plan review, security analysis or Adversarial review, and main discloses it "
         "at the end with its problem, a summary of the fix and that it had no Adversarial review, so you decide whether "
         "to land with it.",
         "修正用的 claim 依它改動的內容判定是否屬於安全關鍵，主 Agent 仍不先問你就加入：屬於安全關鍵的修正用 claim 沒有計畫審查、"
         "安全分析或對抗式審查，主 Agent 會在最後揭露它，附上問題、修正摘要以及它沒有經過對抗式審查，由你決定是否帶著它合併。"),
        ("Final check", "最終檢查",
         "The check does not repeat everything at the final commit: acceptance items other than a claim's primary "
         "acceptance are not rerun, and an acceptance check that cannot be rerun, such as a manual check, is not "
         "repeated.",
         "檢查不會在最後的 commit 上重做所有事：claim 主要驗收以外的驗收項目不會重跑，無法重跑的驗收檢查（例如手動檢查）"
         "也不會重做。"),
        ("Final check", "最終檢查",
         "Repository code a check runs controls its own output, so it can make a check pass that should fail, hide that "
         "a check ran fewer tests, or make a failure point at the wrong claim; the last only misdirects a fix, after "
         "which the check runs again.",
         "檢查所執行的儲存庫程式碼掌控自己的輸出，所以它可以讓該失敗的檢查通過、隱藏檢查少跑了測試，或讓失敗指向錯誤的 "
         "claim；最後這種只會讓修正找錯對象，修正之後檢查會再執行一次。"),
    )

    # Acceptance item 18: the replaced statement that a failure reopens claims in either mode; in auto no claim is
    # reopened by the final check.
    REPLACED = {
        FINAL: (
            " A failure reopens the claims it affects under the existing rules,",
            " A failure that cannot be attributed with evidence reopens every claim the check covers.",
        ),
        "reference.md#Final check": (" A failure reopens the claims it affects,",),
        "reference.zh-TW.md#最終檢查": ("。檢查失敗會重新打開受影響的 claim",),
    }

    # The Implementation Decisions "Unchanged": the adversary template is unchanged, as at v0.25.0 (line endings
    # normalised to LF, as .gitattributes stores them).
    UNCHANGED = {"templates/agents/adversary.md": "9652dc3cde73dad6853c83ae93aa4be7eafb1fea6685cbc969ca2dae1b3f1bf2"}

    def new_pins(self):
        pins = {self.FINAL: [self.S3, self.RERUNS, *self.FIXES, *self.FIX_CLAIM, self.S4, *self.LIMITS, *self.OFF],
                "review-state.md#Not counted": [self.NOT_COUNTED]}
        for group in (self.S1, self.EARLIER_CLAIM, self.CONTEXT, self.ADR):
            for place, sentences in group.items():
                pins.setdefault(place, []).extend(sentences)
        pins.setdefault("ADR 0013", []).append(self.ADR_0013_NOTE)
        for en_label, zh_label, english, chinese in self.README_PAIRS:
            pins.setdefault(f"reference.md#{en_label}", []).append(english)
            pins.setdefault(f"reference.zh-TW.md#{zh_label}", []).append(chinese)
        return pins

    def test_s3_reading_sets_are_confirmed_before_the_final_check_which_reruns_every_primary_acceptance(self):
        self.assert_pinned({self.FINAL: (self.S3, self.RERUNS)})
        # The confirmation and the reruns come before the final check's own rules, which still run first.
        text = self.source(self.FINAL)
        self.assertLess(text.index("It is main's own run, not a review step"), text.index(self.S3))
        self.assertLess(text.index(self.RERUNS), text.index("It runs only when the workspace equals"))

    def test_a_failure_is_fixed_by_its_claim_or_a_fix_claim_and_the_final_check_stops_at_the_threshold(self):
        self.assert_pinned({self.FINAL: self.FIXES})

    def test_a_fix_claim_is_a_claim_main_adds_without_asking(self):
        self.assert_pinned({self.FINAL: self.FIX_CLAIM})

    def test_s4_a_fix_claim_does_not_change_what_it_is_judged_by(self):
        self.assert_pinned({self.FINAL: (self.S4,)})

    def test_the_final_checks_limits_and_residual_risks_are_stated(self):
        self.assert_pinned({self.FINAL: self.LIMITS})

    # Delegation rule conflicts ticket 01 (C, O2; S1.3, S1.3a, S1.4): each removed restatement is absent where the owner
    # now holds the rule, and "a Security-critical fix claim" is what Final check says.
    def test_the_removed_fix_claim_restatements_are_gone(self):
        # Split-test-guards ticket 02 (Acceptance 02.1): a phrase gone from a whole delegation rule file is gone from
        # every delegation rule file and entry point; one gone from a block keeps its block scope.
        scope = feather_support.rule_scope_texts(normalise=True)
        for place, phrases in self.REMOVED_RESTATEMENTS.items():
            text = self.source(place)
            for phrase in phrases:
                with self.subTest(place=place, phrase=phrase[:60]):
                    self.assertNotIn(phrase, text)
                    if feather_support.is_delegation_rule_file(self.PATHS.get(place, "")):
                        feather_support.assert_absent_in_scope(self, phrase, texts=scope)
        final = self.source(self.FINAL)
        self.assertEqual(final.count("a Security-critical fix claim gets no plan review"), 1)
        self.assertEqual(final.count("the failure itself reopens no claim"), 1)

    def test_off_keeps_todays_final_check(self):
        # Fails if off loses today's final check: its run, its fail-closed state and an unattributed failure reopening
        # every claim must all stand beside the off sentences.
        self.assert_pinned({self.FINAL: (
            *self.OFF,
            # Repo trust split ticket 01 (Acceptance 3 and 5): the Execution rules are review state's own bullet.
            "Before landing or release, main runs the plan's overall acceptance checks, such as the full test suite, at "
            "the commit to be landed or tagged, within the Execution rules above.",
            "Once it has failed at a commit, that commit's state is failed, and a later pass at the same commit lets "
            "landing proceed only through an accept-and-land decision that names the failure.",
        )})

    def test_the_final_check_is_still_not_a_counted_step(self):
        self.assert_pinned({"review-state.md#Not counted": (
            "The final check before landing or release, as Validity and completion's Final check describes, is not a "
            "counted step either.", self.NOT_COUNTED)})

    def test_s1_every_brief_names_the_plans_base_revision_and_main_judges_pre_existing_findings(self):
        self.assert_pinned(self.S1)
        # The claim's base revision is still named beside it in every procedure.
        for place in ("code-review.md#2", "outcome-verification.md#2", "adversarial-review.md#2"):
            with self.subTest(place=place):
                # Delegation dedupe ticket 02: how main establishes it is review state's, pinned in S1.
                self.assertIn("names the claim's base revision, as [review state](review-state.md)'s Evidence for a "
                              "regression describes", self.source(place))

    def test_findings_about_an_earlier_claim_follow_the_plans_base_revision(self):
        self.assert_pinned(self.EARLIER_CLAIM)
        # The completion conditions themselves are unchanged.
        self.assertIn("A claim's reviews judge it against these conditions: its acceptance as written is met; existing "
                      "behaviour is not broken, shown by a failing test or a reproduction; it introduces no security "
                      "problem and no data loss, as Security findings below describes; and it has no deviation from the "
                      "plan.", self.source("review-state.md#Completion conditions"))

    def test_glossary_states_fix_claims_and_the_plans_base_revision(self):
        self.assert_pinned(self.CONTEXT)

    def test_adr_0015_records_the_final_check_and_fix_claims_and_amends_adr_0013(self):
        self.assert_pinned(self.ADR)
        text = self.source("ADR 0015")
        self.assertEqual(text.count(f"\n## {self.PART}\n"), 1)
        # This part follows ticket 02's part.
        self.assertLess(text.index(f"\n## {FixedPassesTests.PART}\n"), text.index(f"\n## {self.PART}\n"))
        text = self.source("ADR 0013")
        lines = text.splitlines()
        self.assertIn(self.ADR_0013_NOTE, lines)
        self.assertEqual(sum(line.startswith("(Further amended by ADR 0015:") for line in lines), 1)
        # The note sits in ADR 0013's part on the serial rule and the final check, after its considered options.
        part = text.split("\n## Serial reviews and the final check\n", 1)[1].split("\n## ", 1)[0]
        self.assertLess(part.index("Considered options for this part:"), part.index(self.ADR_0013_NOTE))
        self.assertLess(part.index(self.ADR_0013_NOTE), part.index("Consequences of this part:"))

    def test_both_readmes_explain_the_final_checks_reruns_fix_claims_and_stop(self):
        for en_label, zh_label, english, chinese in self.README_PAIRS:
            for place, sentence in ((f"reference.md#{en_label}", english), (f"reference.zh-TW.md#{zh_label}", chinese)):
                with self.subTest(place=place, sentence=sentence[:40]):
                    self.assert_whole_sentence(sentence, self.source(place))

    def test_the_unqualified_reopening_sentences_are_gone_and_only_off_reopens(self):
        # Split-test-guards ticket 02 (Acceptance 02.1): a phrase gone from a whole delegation rule file is gone from
        # every delegation rule file and entry point; one gone from a block keeps its block scope.
        scope = feather_support.rule_scope_texts(normalise=True)
        for place, phrases in self.REPLACED.items():
            text = self.source(place)
            for phrase in phrases:
                with self.subTest(place=place, phrase=phrase[:60]):
                    self.assertNotIn(phrase, text)
                    if feather_support.is_delegation_rule_file(self.PATHS.get(place, "")):
                        feather_support.assert_absent_in_scope(self, phrase, texts=scope)

    # Repo trust split ticket 01 (0.29.0) changes the adversary template, so its digest is no longer compared with the
    # current file; the comparison with the tagged text below keeps the record of what this release left unchanged.

    def tagged_place(self, place, allow_absent=False):
        """The whole file behind a place at the tag; this ticket's ADR part included. A delegation rule file is read
        under its TAGGED_PATHS name, as tagged describes."""
        if place.partition("#")[0] in TAGGED_PATHS:
            return self.tagged(place, allow_absent=allow_absent)
        return self.tagged(place, self.PATHS[place.partition("#")[0]])

    def test_every_new_pin_fails_on_the_v0_25_0_text(self):
        for place, sentences in self.new_pins().items():
            # Only new text is checked absent, so the file may be absent at the tag.
            text = self.tagged_place(place, allow_absent=True)
            for sentence in sentences:
                with self.subTest(place=place, sentence=sentence[:60]):
                    self.assertFalse(sentence in text, f"{place} already said this at {self.TAG}")

    def test_every_absence_pin_matches_the_v0_25_0_text(self):
        for place, phrases in self.REPLACED.items():
            text = self.tagged_place(place)
            for phrase in phrases:
                with self.subTest(place=place, phrase=phrase[:60]):
                    self.assertIn(phrase, text)

    def test_the_adversary_template_matches_the_v0_25_0_text(self):
        for path, digest in self.UNCHANGED.items():
            text = self.tagged(path, path).replace("\r\n", "\n")
            with self.subTest(path=path):
                self.assertEqual(hashlib.sha256(text.encode("utf-8")).hexdigest(), digest)


class AdversarialReviewAtTheFinalCommitTests(unittest.TestCase):
    """Ticket 04: whole-sentence pins of Adversarial review at the final commit, S2, the recorded BROKEN, item 14's
    limits for it, off keeping today's rules, the glossary, ADR 0015's part and the notes on ADR 0009 and ADR 0013, both
    READMEs, absence pins of the replaced same-commit and fix-before-landing statements, and a check that every new pin
    fails on the text at tag v0.25.0. The adversary template stays pinned by ticket 03's
    test_the_adversary_template_is_unchanged, which this ticket reuses rather than duplicates."""

    PATHS = {**PerClaimTimingTests.PATHS,
             "adversarial-review.md": "skills/delegation/references/adversarial-review.md",
             "command": "skills/adversarial-review/SKILL.md",
             "ADR 0009": "docs/adr/0009-security-critical-claims-get-an-adversarial-review.md"}
    TAG = PerClaimTimingTests.TAG
    GIT_READ = PerClaimTimingTests.GIT_READ
    PART = "Adversarial review at the final commit"
    FINAL_LABEL = "**At the final commit.**"

    @classmethod
    def source(cls, name: str) -> str:
        """As ticket 01's reader, plus 'adversarial-review.md' (whole), 'adversarial-review.md#<step number>',
            'adversarial-review.md#final' (its At the final commit paragraph), 'outcome-verification.md#<step number>',
            'command' (the adversarial-review command),
            'command#<bullet label>', 'command#classifying', 'command#results', '<reference>#disclosure' (the third-step
            paragraph), 'ADR 0015#part' (this ticket's part), 'ADR 0009' and 'ADR 0013'."""
        path, _, part = name.partition("#")
        if name == "ADR 0015#part":
            text = (config.ROOT / cls.PATHS["ADR 0015"]).read_text(encoding="utf-8")
            return text.split(f"\n## {cls.PART}\n", 1)[1].split("\n## ", 1)[0]
        if path in ("ADR 0009", "ADR 0013"):
            return (config.ROOT / cls.PATHS[path]).read_text(encoding="utf-8")
        if path == "adversarial-review.md":
            if part == "final":
                text = (config.ROOT / cls.PATHS[path]).read_text(encoding="utf-8")
                return next(line for line in text.splitlines() if line.startswith(cls.FINAL_LABEL))
            return feather_support.post_fix_source(name)
        if path == "outcome-verification.md" and part.isdigit():
            return feather_support.post_fix_source(name)
        if path == "command":
            text = (config.ROOT / cls.PATHS[path]).read_text(encoding="utf-8")
            if not part:
                return text
            if part == "classifying":
                return next(line for line in text.splitlines() if line.startswith("The command separates two questions."))
            if part == "results":
                return text.split("\n## Results\n", 1)[1]
            return next(line for line in text.splitlines() if line.startswith(f"- **{part}.**"))
        if part == "disclosure":
            return feather_support.adversarial_retries_source(name)
        return PerClaimTimingTests.source(name)

    assert_whole_sentence = feather_support.stop_threshold_assert_whole_sentence

    assert_pinned = feather_support.stop_threshold_assert_pinned

    tagged = PerClaimTimingTests.tagged

    FINAL = "adversarial-review.md#final"

    # Acceptance item 8: the timing at the final commit, fix Claims excluded, the records of APPROVED and CONFIRMED, the
    # brief, the composed review, the break whichever Claim caused it, and INCONCLUSIVE.
    TIMING = {
        # Remove-restatements ticket 02 (item 4): the opening sentence no longer restates when the call is made and that
        # it comes before completion; At the final commit and review state's Commit and completion own them.
        "adversarial-review.md": (
            "In auto, each Security-critical claim of plan-driven work, other than a fix claim, gets one Adversarial "
            "review at the final commit, as At the final commit below describes.",
        ),
        FINAL: (
            # Kept-results ticket 01 (docs/specs/kept-results.md, 5.2): or a claim whose HELD a No-repeat decision covers.
            "In auto, once the final check has passed at the final commit and the workspace equals it, as [review "
            "state](review-state.md)'s Final check describes, each Security-critical claim of the plan, other than a fix "
            "claim or one whose HELD the user's No-repeat decision leaves not run at that commit, as the [no-repeat "
            "reference](no-repeat.md) states, gets one Adversarial review there, replacing the requirement of a valid APPROVED and a valid "
            "CONFIRMED at the same commit: the claim's APPROVED and CONFIRMED are a record of the commits they judged, and "
            "a HELD judges only the final commit.",
            "The brief carries only the claim's own security invariants and test targets, as step 2 describes, never "
            "another claim's of the plan, and names the plan's base revision; the composed review of an already accepted "
            "claim is unchanged, as step 9 describes.",
            "A break of the claim's security invariant at the final commit is the claim's BROKEN whichever claim's change "
            "caused it, and a break introduced after the plan's base revision is not a pre-existing issue.",
            "INCONCLUSIVE follows steps 4 and 5 within the Stop threshold in effect.",
        ),
        "adversarial-review.md#1": (
            "In auto, dispatch a call that can give the claim's result only after the final check has passed at the "
            "commit to be landed, with the workspace equal to that commit, as At the final commit describes; an explicit "
            "call the user requests before then still runs, against the commit the user names, or HEAD when the user names "
            "none, with the workspace equal to that commit, but it counts as not run.",
        ),
        # Delegation dedupe ticket 02: outcome verification, the delegation skill and plan review point to the
        # procedure's step 1 and At the final commit in the explicit-read form; the procedure's sentences, the fix-Claim
        # exception included, are pinned above.
        "outcome-verification.md": (
            "For when a Security-critical claim's Adversarial review follows, read the [Adversarial review "
            "procedure](adversarial-review.md)'s step 1 and At the final commit and follow them.",
        ),
        "outcome-verification.md#6": (
            "With CONFIRMED, continue to completion under the existing authority; for a Security-critical claim in the "
            "automatic flow, read the [Adversarial review procedure](adversarial-review.md)'s At the final commit and follow it.",
        ),
        "SKILL.md#Plan review": (
            "for a Security-critical claim's Adversarial review, read the [adversarial-review "
            "procedure](references/adversarial-review.md)'s At the final commit and follow it.",
        ),
        "plan-review.md": (
            "for a Security-critical claim's Adversarial review, read the [Adversarial review procedure](adversarial-review.md)'s At the final commit and follow it.",
        ),
    }

    # S2: only a call made after the final check passed at the commit to be landed gives the result; an earlier or other
    # commit's result and an earlier explicit call count as not run; a BROKEN's findings stay listed until a HELD at the
    # commit to be landed replaces them; the command states the same.
    S2 = {
        FINAL: (
            "Only a call made after the final check passed at the commit to be landed, with the workspace equal to it, "
            "gives the claim's result; a result from an earlier or another commit, and an explicit call made before then, "
            "count as not run, so the claim needs accept and land or a new call.",
            "A BROKEN's findings stay listed until a HELD at the commit to be landed replaces them.",
        ),
        "review-state.md#What a gated pass judged": (
            # Final check reuse ticket 01 (S1): after a recorded pass, only an automatic call recorded after it.
            "In auto, an Adversarial review gives the claim's result only when it is made after the final check passed at "
            "the commit to be landed, with the workspace equal to it, and judges that commit, and after a recorded pass, as "
            "Recorded final check runs describes, only when it is an automatic call that the plan's dispatch record shows "
            "dispatched after that pass; the claim's APPROVED and "
            "CONFIRMED are a record of the commits they judged, and a result from an earlier or another commit, or an "
            "explicit call made before then, counts as not run: read the [Adversarial review procedure](adversarial-review.md)'s At the final commit and follow it.",
        ),
        # Remove-restatements ticket 01 (item 4): the consequences are What a gated pass judged's, pinned above, and At
        # the final commit's, pinned under FINAL, which the kept read trigger names.
        "review-state.md#What a pass covers": (
            "In auto, a Security-critical claim's HELD judges only the commit it attacked, the commit to be landed: read "
            "the [Adversarial review procedure](adversarial-review.md)'s At the final commit and follow it.",
        ),
        "review-state.md#Clearing a stop": (
            # Final check reuse ticket 01 (S1): an explicit HELD after a recorded pass counts as not run too.
            # Remove-restatements ticket 01 (item 2): when a HELD gives the claim's result is What a gated pass
            # judged's, pinned above.
            "In auto, an explicit HELD that does not give the claim's result, as What a gated pass judged describes, "
            "does not clear a stop either, since it counts as not run: read the [Adversarial review "
            "procedure](adversarial-review.md)'s At the final commit and follow it.",
        ),
        "review-state.md#What an explicit call runs": (
            # Final check reuse ticket 01 (S1): an explicit call after a recorded pass counts as not run too.
            # Remove-restatements ticket 01 (item 3): as for Clearing a stop.
            "In auto, an explicit Adversarial review that does not give the claim's result, as What a gated pass judged "
            "describes, counts as not run even after the claim's valid APPROVED and CONFIRMED: read the [Adversarial "
            "review procedure](adversarial-review.md)'s At the final commit and follow it.",
        ),
        "command#classifying": (
            "In auto, such a call needs, in place of a valid APPROVED and a valid CONFIRMED at the same commit, the final "
            "check to have passed at the commit to be landed, with the workspace equal to it, as the procedure's At the "
            "final commit describes.",
        ),
        "command#Gated and Security-critical": (
            "Both must meet the procedure's prerequisites, in off a valid APPROVED and a valid CONFIRMED at the same "
            # Final check reuse ticket 01's code review (S1): after a recorded pass, only an automatic call dispatched
            # after it meets the auto prerequisite; the off wording is unchanged.
            "commit with a clean workspace and in auto the final check passed at the commit to be landed with the "
            "workspace equal to it, where after a recorded pass, as [review "
            "state](../delegation/references/review-state.md)'s Recorded final check runs describes, only an automatic "
            "call that the plan's dispatch record shows dispatched after that pass meets them, and their HELD counts like "
            "any pass of that step, so an explicit HELD clears a stop and, in off, resolves the handoff's missing "
            "Adversarial review.",
            "In auto, the claim's commit is the commit to be landed, and the brief also names the plan's base revision.",
        ),
        "command#Before the passes": (
            "A call in auto for a Security-critical claim the gate covers made before the final check passed at the "
            "commit to be landed, with the workspace equal to it, runs as an explicit call against the commit the user "
            "names, or HEAD when the user names none, with the workspace equal to that commit, and counts as not run, as "
            "review state's What an explicit call runs and the procedure's At the final commit describe; only a call made "
            # Final check reuse ticket 01's code review: the condition is necessary only; the procedure states the rest.
            "after then gives the claim's result, and that is a necessary condition only: for the rest, read the "
            "[adversarial-review procedure](../delegation/references/adversarial-review.md)'s At the final commit and "
            "follow it.",
        ),
        "command#results": (
            "In auto, a result from an earlier or another commit than the commit to be landed counts as not run, a BROKEN "
            "that gives the claim's result is recorded in the work's Follow-up record rather than fixed in the plan, and "
            "its findings stay listed, carried in every later call's brief and treated as open, until a HELD at the "
            "commit to be landed that covered them replaces them, as the procedure's At the final commit describes.",
        ),
    }

    # Acceptance item 9: a BROKEN is recorded, not fixed, counted, not repeated on unchanged code, written under step 10,
    # and the Claim stays a Pending-acceptance claim listed in the decision at the end of the plan.
    RECORDED = {
        FINAL: (
            "A BROKEN is not fixed in the plan, and step 7 does not apply to it: it counts as a call without a pass, main "
            "does not repeat a call on unchanged code to reach the Stop threshold, and its findings go to the work's "
            # Remove-restatements ticket 02 (item 8): what a tracked record carries is step 10's.
            "Follow-up record, written as step 10 requires.",
            "The claim stays a Pending-acceptance claim with its Adversarial review result, and main lists that result, a "
            "BROKEN with its findings as the adversary stated them, in the decision [review state](review-state.md)'s "
            "Accept and land at the end of the plan describes.",
        ),
        # Remove-restatements ticket 02 (item 9): step 4's restatement of the sentence above is deleted, At the final
        # commit owning it.
    }

    # S2 and code review call 1's B1: while a claim has listed BROKEN findings, every later call for it carries them at
    # step 7's disclosure level, step 10 applying, and step 6 treats each as open, so only a HELD that covered it replaces
    # it.
    LISTED_FINDINGS = {
        # Remove-restatements ticket 02 (item 6): At the final commit points to step 2 for the brief and keeps the
        # covering condition; steps 2 and 6 own the rest, pinned below.
        FINAL: (
            "While a claim has listed BROKEN findings, every later Adversarial review call for it carries them in its "
            "brief, as step 2 describes, and step 6 treats each as open, so a HELD replaces one only when the call "
            "covered it.",
        ),
        "adversarial-review.md#2": (
            "In auto, while the claim has listed BROKEN findings, as At the final commit describes, the brief of every "
            "later call for it, automatic or explicit and at any commit, also carries those findings, at the disclosure "
            "level step 7 sets for findings it passes on, and step 10 applies as usual.",
        ),
        "adversarial-review.md#6": (
            "In auto, main also treats each listed BROKEN finding of the claim as open, as At the final commit describes: "
            "a HELD replaces a listed finding only when the call covered it, and a HELD that leaves one uncovered is not "
            "accepted, and main treats the call as INCONCLUSIVE with that finding open.",
        ),
    }

    # Code review call 1's N3: a call that counts as not run establishes no coverage and is never the previously judged
    # call a narrowed follow-up starts from.
    # Remove-restatements ticket 02 (item 7): At the final commit's copy is deleted, step 5 owning it.
    NOT_RUN_COVERAGE = {
        "adversarial-review.md#5": (
            "In auto, a call that counts as not run under At the final commit establishes no coverage, so it is never the "
            "previously judged call that a narrowed follow-up starts from.",
        ),
        "command#Gated and Security-critical": (
            "A call that counts as not run under the procedure's At the final commit establishes no coverage, so it is "
            "never the previously judged call a narrowed follow-up starts from.",
        ),
    }

    # Acceptance item 14, for these rules.
    LIMITS = ("This flow does not check everything: the commit an Adversarial review attacks was not judged as a whole by "
              "the claim's own code review and outcome verification, and its findings are not fixed in the plan.")

    # Acceptance item 15: off keeps the same-commit premise, a BROKEN fixed before completion and the command's off rule.
    OFF = {
        FINAL: (
            "These rules hold in auto only: in off, the same-commit premise of step 1, a BROKEN fixed under step 7 before "
            "completion and [the adversarial-review command](../../adversarial-review/SKILL.md)'s rule for off are kept.",
        ),
        "adversarial-review.md": (
            "In off, an Adversarial review that counts as the step's pass for a Security-critical claim follows a valid "
            "APPROVED from [code review](code-review.md) and a valid CONFIRMED from [outcome "
            "verification](outcome-verification.md), at the same unchanged commit.",
        ),
        "adversarial-review.md#1": (
            "In off, dispatch a call that can count as the step's pass only for a claim with a valid APPROVED and a valid "
            "CONFIRMED at the same commit, with the workspace equal to that commit as [review state](review-state.md)'s "
            "What a gated pass judged describes.",
            "In off, an explicit call the user requests for a claim that does not yet have a valid APPROVED and a valid "
            "CONFIRMED at the same commit still runs, against the commit the user names, or HEAD when the user names none, "
            "with the workspace equal to that commit, but it does not count as the step's pass.",
        ),
        "adversarial-review.md#7": (
            "On BROKEN, other than a BROKEN at the final commit in auto, which is not fixed in the plan as At the final "
            "commit describes, disposition each finding as FIX, correcting it within the authorized scope, or REJECT with "
            "concrete evidence: a failed reproduction within the brief's limits, a source citation or the claim's own "
            "scope, never preference.",
            "A fix goes through [code review](code-review.md), then [outcome verification](outcome-verification.md), then "
            "Adversarial review again; if code review or outcome verification stops, the claim is unreviewed or unverified "
            "under that procedure.",
        ),
        "review-state.md#What a gated pass judged": (
            "In off, an Adversarial review that can count as the step's pass also needs a valid APPROVED and a valid "
            "CONFIRMED at that same commit, so it follows them: read the [Adversarial review "
            "procedure](adversarial-review.md)'s step 1 and follow it; an explicit one the user requests before them runs "
            "but does not count.",
        ),
        "command#Before the passes": (
            "A call in off for a Security-critical claim the gate covers that does not yet have a valid APPROVED and a "
            "valid CONFIRMED at the same commit runs as an explicit call against the commit the user names, or HEAD when "
            "the user names none, with the workspace equal to that commit, and does not count as the step's pass, as "
            "review state's What an explicit call runs says of explicit calls made before the flow reached a step.",
        ),
    }

    # Acceptance item 18 for review state's Completion criteria: the statements that BROKEN is unchanged now defer to the
    # procedure, while the completion conditions themselves stay as they are.
    DEFERRAL = {
        "review-state.md#Completion conditions": (
            "Plan review checks a plan before these reviews, and Adversarial review and its BROKEN follow the [adversarial "
            "review](adversarial-review.md) procedure.",
        ),
        "review-state.md#Security findings": (
            # Delegation dedupe ticket 02: both references to the procedure use the explicit-read form.
            "For the adversary's BROKEN, read the [Adversarial review procedure](adversarial-review.md) and follow it; for a "
            "pre-existing vulnerability, read its step 10 and follow it.",
        ),
    }

    # Acceptance item 16, for these rules: the glossary's Adversarial review and Pending-acceptance claim entries, the
    # latter also covering ticket 01's upstream Claim that has passed no step yet.
    CONTEXT = {
        "CONTEXT.md#Adversarial review": (
            "In the Automatic flow it is made once, at the final commit, after the final check has passed there with the "
            # Kept-results ticket 01 (docs/specs/kept-results.md, Requirement 7): nor one a No-repeat decision covers.
            "workspace equal to it, for each Security-critical claim of the Plan other than a fix Claim or one whose HELD "
            "a No-repeat decision leaves not run there; the Claim's "
            "APPROVED and CONFIRMED are a record of the commits they judged, only a call made then gives the Claim's "
            "result, and a result from an earlier or another commit, or an explicit call made before then, counts as not "
            "run.",
            "In the Automatic flow, a break of the Claim's security invariant at the final commit is its BROKEN whichever "
            "Claim's change caused it, and a BROKEN there is not fixed in the Plan: its findings are recorded in the work's "
            "Follow-up record and stay listed, carried into every later attack on the Claim and treated as open there, "
            "until a HELD at the commit to be landed that covered them replaces them; in off, a BROKEN is fixed before "
            "completion.",
        ),
        "CONTEXT.md#Pending-acceptance claim": (
            "It also covers an upstream Claim that has passed no step yet and stays pending because the user let named "
            "dependent Claims proceed after it stopped, as a deferral of it, and, in the Automatic flow, a "
            "Security-critical claim whose Adversarial review at the final commit returned BROKEN, which stays pending "
            "with that result as the Adversarial review procedure's At the final commit states.",
        ),
    }

    # Acceptance item 16, for these rules: ADR 0015's part, amending ADR 0009 (BROKEN holds the Claim) and ADR 0013
    # (Adversarial review timing).
    ADR = {
        "ADR 0015#part": (
            "This part records Adversarial review at the final commit and its recorded findings.",
            "The user decided (2026-10-14 and 2026-10-15, the second day after a security analysis; the "
            "[spec](../specs/retained-passes.md) carries the acceptance and its security invariants):",
            "- **Timing.** In auto, once the final check has passed at the final commit and the workspace equals it, each "
            "Security-critical claim of the Plan, other than a fix Claim, gets one Adversarial review there, replacing the "
            "requirement of a valid APPROVED and CONFIRMED at the same commit: the Claim's APPROVED and CONFIRMED are a "
            "record of the commits they judged, and a HELD judges only the final commit.",
            "- **The premise.** Only an Adversarial review call made after the final check passed at the commit to be "
            "landed, with the workspace equal to it, gives that Claim's result; a result from an earlier or another "
            "commit, and an explicit call made before then, counts as not run, so the Claim needs Accept and land or a new "
            "call.",
            "The adversarial-review command's rule for when a call counts as the step's pass states the same.",
            "- **The brief.** The brief carries only the Claim's own security invariants and test targets and the Plan's "
            "base revision, and the composed review of an already accepted Claim is unchanged.",
            "A break of a Claim's invariant at the final commit is reported whichever Claim's change caused it, and a "
            "break introduced after the Plan's base revision is not a pre-existing issue.",
            "- **Recorded findings.** A BROKEN is not fixed in the Plan: it counts as a call without a pass, main does not "
            "repeat a call on unchanged code to reach the Stop threshold, and its findings go to the work's Follow-up "
            "record, written as Adversarial review step 10 requires, so a tracked record carries only their summary unless "
            "the user agrees.",
            "The Claim stays a Pending-acceptance claim with its Adversarial review result, which the user's decision at "
            "the end of the Plan lists, and a BROKEN's findings stay listed, carried into every later Adversarial review "
            "of the Claim and treated as open there, until a HELD at the commit to be landed that covered them replaces "
            "them.",
            "- **Off mode.** These rules hold in auto only: in off, Adversarial review keeps its premise of a valid "
            "APPROVED and CONFIRMED at the same commit, a BROKEN is fixed before completion, and the adversarial-review "
            "command keeps its rule for off.",
            "- **Limits.** The commit an Adversarial review attacks was not judged as a whole by the Claim's own code "
            "review and outcome verification, and its findings are not fixed in the Plan.",
            "This amends [ADR 0009](0009-security-critical-claims-get-an-adversarial-review.md) (BROKEN holds the Claim): "
            "in auto, a BROKEN at the final commit no longer starts a fix within the Plan but is recorded in the Follow-up "
            "record, and the Claim stays pending acceptance with it until the user decides at the end of the Plan.",
            "It also amends [ADR 0013](0013-only-what-a-claims-acceptance-needs-holds-its-completion.md) (Adversarial "
            "review timing): in auto, Adversarial review no longer keeps its timing after a Claim's APPROVED and CONFIRMED "
            "at the same commit, but runs once at the final commit.",
            "- **Adversarial review after each Claim**: it attacks a commit that will not land, and its HELD would need its "
            "own reopening rules.",
            "- **Fix BROKEN within the Plan**: it restarts the loop at its costliest step.",
        ),
    }
    ADR_0009_NOTE = (
        "(Amended by ADR 0015: in auto, Adversarial review runs once, at the final commit after the final check has passed "
        "there, for each Security-critical claim other than a fix Claim, rather than after a valid APPROVED and CONFIRMED "
        "at the same unchanged commit; a BROKEN there is not fixed within the Plan but recorded in the work's Follow-up "
        "record, and the Claim stays pending acceptance with it until the user's decision at the end of the Plan, so a "
        "known flaw still ships only through the user's explicit Accept and land. In off, the third step and a BROKEN's "
        "fix are unchanged.)")
    # A line of its own, so that tickets 01's and 03's notes on ADR 0013 stay as they are.
    ADR_0013_NOTE = (
        "(Also amended by ADR 0015: in auto, Adversarial review no longer keeps its timing above: it runs once, at the "
        "final commit after the final check has passed there, for each Security-critical claim other than a fix Claim, "
        "and a BROKEN there is recorded in the work's Follow-up record rather than fixed within the Plan; BROKEN keeps its "
        "meaning, and off keeps the timing above.)")
    # ADR 0013's statement that Adversarial review keeps its timing stays as history.
    ADR_0013_HISTORY = "BROKEN keeps its meaning, Adversarial review keeps its timing,"

    # Acceptance item 17, for these rules: (README place, Chinese place, English sentence, Chinese sentence).
    README_PAIRS = (
        ("reference.md#disclosure", "reference.zh-TW.md#disclosure",
         "This has limits: the commit an Adversarial review attacks was not judged as a whole by the claim's own code "
         "review and verification, and its findings are not fixed in the plan.",
         "這有其限制：對抗式審查攻擊的 commit，沒有整體經過該 claim 自己的程式碼審查與驗證，它的發現也不在這份計畫中修正。"),
        ("README.md", "README.zh-TW.md",
         "| Adversarial review | For a Security-critical claim: in auto, once at the end, after the final check passes at "
         "the final commit; in `off`, after APPROVED and CONFIRMED at the same commit | adversary | HELD |",
         "| 對抗式審查 | 安全關鍵 claim：在 auto 下，最終檢查在最後的 commit 上通過後，最後做一次；在 `off` 下，在同一個 commit "
         "拿到 APPROVED 與 CONFIRMED 之後 | adversary | HELD |"),
    )

    # Acceptance item 18: the replaced statements of the same-commit premise in auto, a BROKEN fixed before landing in
    # auto, and that the Adversarial review procedure and its BROKEN are unchanged.
    REPLACED = {
        "adversarial-review.md": (
            "In auto, each Security-critical claim of plan-driven work gets Adversarial review after a valid APPROVED",
            "1. Dispatch a call that can count as the step's pass only for a claim with a valid APPROVED",
            "7. On BROKEN, disposition each finding",
        ),
        "review-state.md": (
            "the Adversarial review procedure and its BROKEN are unchanged.",
            "The adversary's BROKEN and the [adversarial review](adversarial-review.md) procedure are unchanged,",
            "during the call. An Adversarial review that can count as the step's pass also needs",
        ),
        "command": ("A call in either mode for a Security-critical claim",
                    "Both must meet the procedure's prerequisites, a valid APPROVED and a valid CONFIRMED at the same commit"),
        "outcome-verification.md": ("continue first to [Adversarial review](adversarial-review.md) at the same commit.",
                                    "For a Security-critical claim, [Adversarial review](adversarial-review.md) follows a "
                                    "valid CONFIRMED"),
        "CONTEXT.md#Adversarial review": ("made in the Automatic flow after it is approved and confirmed at the same commit",),
        "README.md": ("BROKEN and Adversarial review are unchanged", "is BROKEN and goes back to a fix;",
                      "Adversarial review is the third step: after a valid APPROVED and CONFIRMED at the same commit,",
                      "| Adversarial review | After APPROVED and CONFIRMED at the same commit,",
                      "either; the fix for a BROKEN goes through"),
        "README.zh-TW.md": ("BROKEN 與對抗式審查不變", "都是 BROKEN，要回頭修正；",
                            "對抗式審查是第三步：在同一個 commit 拿到有效的 APPROVED 與 CONFIRMED 之後，",
                            "| 對抗式審查 | 安全關鍵 claim 在同一個 commit 拿到 APPROVED 與 CONFIRMED 之後 |",
                            "不回報完成；BROKEN 的修正要重新經過"),
        "reference.md": ("BROKEN and Adversarial review are unchanged", "is BROKEN and goes back to a fix;",
                         "Adversarial review is the third step: after a valid APPROVED and CONFIRMED at the same commit,",
                         "| Adversarial review | After APPROVED and CONFIRMED at the same commit,",
                         "either; the fix for a BROKEN goes through"),
        "reference.zh-TW.md": ("BROKEN 與對抗式審查不變", "都是 BROKEN，要回頭修正；",
                               "對抗式審查是第三步：在同一個 commit 拿到有效的 APPROVED 與 CONFIRMED 之後，",
                               "| 對抗式審查 | 安全關鍵 claim 在同一個 commit 拿到 APPROVED 與 CONFIRMED 之後 |",
                               "不回報完成；BROKEN 的修正要重新經過"),
    }

    def new_pins(self):
        pins = {}
        for group in (self.TIMING, self.S2, self.RECORDED, self.LISTED_FINDINGS, self.NOT_RUN_COVERAGE, self.OFF,
                      self.DEFERRAL, self.CONTEXT, self.ADR):
            for place, sentences in group.items():
                pins.setdefault(place, []).extend(sentences)
        pins[self.FINAL].append(self.LIMITS)
        pins.setdefault("ADR 0009", []).append(self.ADR_0009_NOTE)
        pins.setdefault("ADR 0013", []).append(self.ADR_0013_NOTE)
        for english_place, chinese_place, english, chinese in self.README_PAIRS:
            pins.setdefault(english_place, []).append(english)
            pins.setdefault(chinese_place, []).append(chinese)
        # The off sentence that keeps a fix after BROKEN is unchanged text in a step that now names auto's exception;
        # the off pin checks it stands, and it is not a new statement.
        pins["adversarial-review.md#7"].remove(self.OFF["adversarial-review.md#7"][1])
        return pins

    def test_adversarial_review_runs_once_at_the_final_commit_in_auto(self):
        self.assert_pinned(self.TIMING)
        # The At the final commit paragraph comes before the steps it governs.
        text = self.source("adversarial-review.md")
        self.assertEqual(sum(line.startswith(self.FINAL_LABEL) for line in text.splitlines()), 1)
        self.assertLess(text.index(self.FINAL_LABEL), text.index("\n1. "))
        # Remove-restatements ticket 02 (item 4): ticket 03's statement that a fix claim gets no Adversarial review is
        # gone from the procedure; At the final commit keeps the exception, and review state's Final check states it.
        self.assertNotIn("In auto, a fix claim gets no Adversarial review even when it is Security-critical", text)
        # Split-test-guards ticket 02 (Acceptance 02.1): nor in any other delegation rule file or entry point.
        self.assertEqual(feather_support.scope_violations(
            feather_support.rule_scope_texts(),
            "In auto, a fix claim gets no Adversarial review even when it is Security-critical"), [])
        self.assertIn("each Security-critical claim of the plan, other than a fix claim or one whose HELD the user's "
                      "No-repeat decision leaves not run at that commit,", self.source(self.FINAL))
        self.assertIn("Security-critical fix claim gets no plan review, security analysis or Adversarial review",
                      self.source("review-state.md#Final check"))

    def test_s2_only_a_call_at_the_commit_to_be_landed_gives_the_result(self):
        self.assert_pinned(self.S2)

    def test_a_broken_at_the_final_commit_is_recorded_not_fixed(self):
        self.assert_pinned(self.RECORDED)
        # Step 10's disclosure rule, which the recorded findings follow, still stands.
        self.assertIn(feather_support.ADVERSARIAL_REVIEW_DISCLOSURE["adversarial-review.md"][1],
                      self.source("adversarial-review.md#10"))

    def test_listed_broken_findings_go_with_every_later_call_and_stay_open_until_a_held_covers_them(self):
        self.assert_pinned(self.LISTED_FINDINGS)
        # Step 6's check of every earlier open gap, and step 7's disclosure default, still stand beside it.
        self.assertIn("Before accepting a HELD, main checks it against every security invariant and every earlier open "
                      "gap; a HELD that leaves one uncovered is not accepted, and main treats the call as INCONCLUSIVE "
                      "with each uncovered invariant or gap open.", self.source("adversarial-review.md#6"))
        self.assertIn("By default, each finding passed to code review or outcome verification carries the violated "
                      "invariant, the location, the root cause and the observed and expected behaviour, without exploit "
                      "steps.", self.source("adversarial-review.md#7"))

    def test_a_call_that_counts_as_not_run_is_never_the_previously_judged_call(self):
        self.assert_pinned(self.NOT_RUN_COVERAGE)

    def test_the_limits_of_adversarial_review_at_the_final_commit_are_stated(self):
        self.assert_pinned({self.FINAL: (self.LIMITS,)})

    def test_off_keeps_the_same_commit_premise_the_fix_after_broken_and_the_commands_off_rule(self):
        # Fails if off loses the same-commit premise, a BROKEN fixed before completion or the command's off rule.
        self.assert_pinned(self.OFF)
        self.assertTrue(self.source("adversarial-review.md#7").startswith("7. " + self.OFF["adversarial-review.md#7"][0]))
        self.assertIn("Off mode starts no automatic Adversarial review; existing notes, counts and obligations persist.",
                      self.source("adversarial-review.md"))

    def test_the_completion_criteria_defer_to_the_adversarial_review_procedure(self):
        self.assert_pinned(self.DEFERRAL)
        # The completion conditions themselves are unchanged.
        self.assertIn("A claim's reviews judge it against these conditions: its acceptance as written is met; existing "
                      "behaviour is not broken, shown by a failing test or a reproduction; it introduces no security "
                      "problem and no data loss, as Security findings below describes; and it has no deviation from the "
                      "plan.", self.source("review-state.md#Completion conditions"))

    def test_glossary_states_the_final_commit_and_the_recorded_findings(self):
        self.assert_pinned(self.CONTEXT)

    def test_adr_0015_records_adversarial_review_at_the_final_commit_and_amends_adr_0009_and_adr_0013(self):
        self.assert_pinned(self.ADR)
        text = self.source("ADR 0015")
        self.assertEqual(text.count(f"\n## {self.PART}\n"), 1)
        # This part follows ticket 03's part.
        self.assertLess(text.index(f"\n## {FinalCheckAndFixClaimsTests.PART}\n"), text.index(f"\n## {self.PART}\n"))
        self.assertIn(self.ADR_0009_NOTE, self.source("ADR 0009").splitlines())
        lines = self.source("ADR 0013").splitlines()
        self.assertIn(self.ADR_0013_NOTE, lines)
        # Tickets 01's and 03's notes keep their own lines, and ADR 0013's statement stays as history.
        self.assertEqual(sum(line.startswith("(Amended by ADR 0015:") for line in lines), 1)
        self.assertEqual(sum(line.startswith("(Further amended by ADR 0015:") for line in lines), 1)
        self.assertIn(self.ADR_0013_HISTORY, self.source("ADR 0013"))

    def test_both_readmes_explain_adversarial_review_at_the_end_with_recorded_findings(self):
        for english_place, chinese_place, english, chinese in self.README_PAIRS:
            for place, sentence in ((english_place, english), (chinese_place, chinese)):
                with self.subTest(place=place, sentence=sentence[:40]):
                    self.assert_whole_sentence(sentence, self.source(place))

    def test_the_replaced_statements_are_gone(self):
        # Split-test-guards ticket 02 (Acceptance 02.1): a phrase gone from a whole delegation rule file is gone from
        # every delegation rule file and entry point; one gone from a block keeps its block scope.
        scope = feather_support.rule_scope_texts(normalise=True)
        for place, phrases in self.REPLACED.items():
            text = self.source(place)
            for phrase in phrases:
                with self.subTest(place=place, phrase=phrase[:60]):
                    self.assertNotIn(phrase, text)
                    if feather_support.is_delegation_rule_file(self.PATHS.get(place, "")):
                        feather_support.assert_absent_in_scope(self, phrase, texts=scope)

    def tagged_place(self, place, allow_absent=False):
        """The whole file behind a place at the tag; this ticket's ADR part included. A delegation rule file is read
        under its TAGGED_PATHS name, as tagged describes."""
        if place.partition("#")[0] in TAGGED_PATHS:
            return self.tagged(place, allow_absent=allow_absent)
        return self.tagged(place, self.PATHS[place.partition("#")[0]])

    def test_every_new_pin_fails_on_the_v0_25_0_text(self):
        for place, sentences in self.new_pins().items():
            # Only new text is checked absent, so the file may be absent at the tag.
            text = self.tagged_place(place, allow_absent=True)
            for sentence in sentences:
                with self.subTest(place=place, sentence=sentence[:60]):
                    self.assertFalse(sentence in text, f"{place} already said this at {self.TAG}")

    def test_every_absence_pin_matches_the_v0_25_0_text(self):
        for place, phrases in self.REPLACED.items():
            text = self.tagged_place(place)
            for phrase in phrases:
                with self.subTest(place=place, phrase=phrase[:60]):
                    self.assertIn(phrase, text)


class DispatchRecordTests(unittest.TestCase):
    """Ticket 05: whole-sentence pins of the dispatch record, what crosses sessions and compaction through it in auto,
    the branches a resumed session takes from it, item 13's interim record, the notes carried from tickets 03 and 04 (the
    Plan's base revision, fix Claims and listed BROKEN findings), item 14's limit and the residual risk "The dispatch
    record is trusted", off keeping the earlier cross-session rules, the glossary, ADR 0015's part and the note on ADR
    0002, both READMEs, absence pins of the replaced statements, the unchanged handoff skill and tool, and a check that
    every new pin fails on the text at tag v0.25.0.

    The existing pins this ticket replaces, updated so that they hold for off only (item 18): in test_feather_config,
    FeatherConfigTests.test_resumed_sessions_and_plan_changes_follow_the_review_state_rules (the review-state, plan-review
    and README phrases that passing verdicts do not cross sessions and that no restriction carries over without an active
    handoff record), FOLLOW_UP_SENTENCES (plan review step 1's two sentences and the whole Resumed sessions bullet),
    ACCEPTANCE_GATE_SENTENCES and test_acceptance_gates_landing_release_and_completion_not_commits (the Commits before the
    passes bullet's branch sentence and "Before a gated operation"), ACCEPTANCE_GATE_README (Commit and Resumed session in
    both languages) and ClaimsAtImplementationTests.KEPT (plan review's restriction across a spec and its tickets); in
    test_feather_review_rules, ReviewRulesFollowUpTests.REPOSITORY_AUTHORITY (the branch sentence in review state and both
    READMEs), GATE_LIFETIME (Pending acceptance, both READMEs' Resumed session and the Active handoff entry) and the
    transition scenario of a resumed session finding a pending-acceptance note; in test_feather_security_review,
    AdversarialReviewTests' pins of Adversarial review step 4's recovery sentence and of the two-pass statements in Resumed
    sessions and both READMEs' Resumed session. README_RULES in test_feather_config gains the Dispatch record bullet."""

    PART = "The dispatch record"
    PATHS = {**PerClaimTimingTests.PATHS,
             "adversarial-review.md": "skills/delegation/references/adversarial-review.md",
             "ADR 0002": "docs/adr/0002-session-scoped-review-counts.md"}
    TAG = PerClaimTimingTests.TAG
    GIT_READ = PerClaimTimingTests.GIT_READ

    @classmethod
    def source(cls, name: str) -> str:
        """As ticket 04's reader, plus '<procedure>#<step number>' for plan review and code review,
            'review-state.md' (whole), 'ADR 0015#part' (this ticket's part) and 'ADR 0002'."""
        path, _, part = name.partition("#")
        if name == "ADR 0015#part":
            text = (config.ROOT / cls.PATHS["ADR 0015"]).read_text(encoding="utf-8")
            return text.split(f"\n## {cls.PART}\n", 1)[1].split("\n## ", 1)[0]
        if path == "ADR 0002":
            return (config.ROOT / cls.PATHS[path]).read_text(encoding="utf-8")
        if path in ("plan-review.md", "code-review.md") and part.isdigit():
            return feather_support.post_fix_source(name)
        return AdversarialReviewAtTheFinalCommitTests.source(name)

    assert_whole_sentence = feather_support.stop_threshold_assert_whole_sentence

    assert_pinned = feather_support.stop_threshold_assert_pinned

    tagged = PerClaimTimingTests.tagged

    # Acceptance item 11: the dispatch record's place and name, content, what it never holds, writing only between
    # review calls, the ignore rule, never staged or committed, written by main and not the handoff tool, and its role
    # in place of an active handoff's notes in auto.
    RECORD = {
        "review-state.md#Dispatch record": (
            "In auto, main keeps one dispatch record for each plan of plan-driven work, at `.feather/dispatch/<name>.md` "
            "in the project, named after the plan: the spec's slug when the plan is a spec or tickets of it, the "
            "ticket's slug for a single ticket, the plan file's name, or, for a plan-mode or conversation plan, a short "
            "name main states to the user.",
            "It holds what a later session needs: the plan, its base revision and its plan-review READY; for each claim, "
            "its classification, its reading set's hash, its base revision, and each review call's judged commit and "
            # resource-risk-runs ticket 03: the record also holds each claim's Observed resource risks; ticket 04 adds
            # its approved Execution method.
            "verdict with a one-line summary; each fix claim with its problem and a summary of the fix; each claim's "
            "approved Execution method and Observed resource risks; the branches main created for the work; and the user's decisions with their "
            "scope.",
            # Delegation dedupe ticket 02: the reference to step 10 uses the explicit-read form.
            "It holds no counts, and no exploit details or secrets, which follow the Adversarial review procedure's step "
            "10: read the [Adversarial review procedure](adversarial-review.md)'s step 10 and follow it.",
            "Main writes it only between review calls, as Serial within a working tree states for handoff records, and "
            "keeps it out of Git: when no rule already ignores it, main adds `/.feather/dispatch/` to `.gitignore`, and "
            "it never stages or commits the record.",
            "Main writes it itself; the handoff tool does not write it.",
            "In auto it replaces an active handoff's notes as the place review state crosses sessions; an active handoff "
            "records progress and names the dispatch record.",
        ),
        # Delegation dedupe ticket 02: the delegation skill points to Dispatch record, whose sentences are pinned above.
        "SKILL.md#Plan review": (
            "In auto, main keeps one dispatch record for each plan of plan-driven work, and a resumed session, and main after a context compaction, take the plan's review state from it, as [review state](references/review-state.md)'s Dispatch record and Resumed sessions describe.",
        ),
    }

    # Acceptance item 12: what a resumed session and main after a compaction take from the record, as if received in
    # this session; counts, the Stop threshold and the final check's state from this session only; Unknown state where
    # the record lacks what main needs; the replaced rules named; and every place that restated the earlier rules.
    ACROSS_SESSIONS = {
        "review-state.md": (
            "In auto, a plan's review state crosses sessions through its dispatch record, as Dispatch record and Resumed "
            "sessions describe.",
            "In auto, a plan whose READY its dispatch record holds has plan-review state in a resumed session or after a "
            "context compaction, as Resumed sessions describes, so main does not ask.",
        ),
        "review-state.md#Resumed sessions": (
            "In auto, a resumed session reviews an unfinished plan again before implementing it unless the plan's "
            "dispatch record holds its READY; in either mode it does not redo tickets that are finished.",
            "In either mode, an unresolved verdict that an active handoff records for a spec's plan restricts that "
            "spec's tickets when they are named, and one recorded for a ticket's plan still restricts that ticket when "
            "the whole spec is named, and in auto one that a plan's dispatch record holds restricts in the same way; in "
            "off, without an active handoff record, no restriction carries into a resumed session.",
            "For a plan in auto, a resumed session, and main after a context compaction, take the plan's READY, each "
            "claim's reading set, its passes, its Adversarial review results and the user's decisions from the plan's "
            "dispatch record, as Dispatch record describes, and they count as if received in this session: a claim is "
            "not reviewed again for having passed in an earlier session, and implemented work whose READY the record "
            "holds does not ask again under Implemented before plan review.",
            # Delegation dedupe ticket 02, H13. Final check reuse ticket 01 (S1): the final check's state follows
            # Recorded final check runs in auto, as tests/test_feather_final_check.py pins.
            "Counts still restart in each session, and the Stop threshold in effect comes only from this session.",
            "Where the dispatch record lacks what main needs, Unknown state applies.",
            "For a plan in auto, this replaces the rules above that passing verdicts do not cross sessions and that an "
            "unresolved verdict reaches a resumed session only through an active handoff, and the rule that the list "
            "Accept and land at the end of the plan describes is never built from a record in the working tree: what "
            "main takes from the dispatch record counts as received in this session.",
        ),
        "review-state.md#Unknown state": (
            "In auto, what a plan's dispatch record holds counts as established in this session, after a context "
            "compaction too, as Resumed sessions describes; the record holds no counts, so after a context compaction a "
            "count that cannot be established from this session still makes its step stopped, and where the dispatch "
            "record lacks what main needs, this rule applies.",
        ),
        "review-state.md#Pending acceptance": (
            "In auto, a plan's dispatch record, not these notes, is where its claims' review state crosses sessions: main "
            "records each claim's pass state there, and a resumed session takes the claim's passes and the user's "
            "decisions from it, as Resumed sessions describes, while a note an active handoff still holds keeps "
            "restricting the claim as Existing handoff notes describes.",
        ),
        # Delegation dedupe ticket 02: every place that restated the cross-session rules points to review state's
        # Resumed sessions and Unknown state, whose sentences are pinned above.
        "plan-review.md#1": (
            "Identify the logical plan and recover its current count, verdicts and blockers as [review "
            "state](review-state.md)'s Resumed sessions, Unknown state and What does not reset a count describe.",
        ),
        "plan-review.md": (
            "In a resumed session, unresolved verdicts restrict the named work as [review state](review-state.md)'s "
            "Resumed sessions describes.",
        ),
        "code-review.md#3": (
            "Recover the count, verdicts and open findings as [review state](review-state.md)'s Resumed sessions and "
            "Unknown state describe.",
        ),
        "outcome-verification.md#3": (
            "Recover the count, verdicts and open findings as [review state](review-state.md)'s Resumed sessions and "
            "Unknown state describe.",
        ),
        "adversarial-review.md#4": (
            "Recover the count, verdicts, coverage and open gaps as [review state](review-state.md)'s Resumed sessions "
            "and Unknown state describe.",
        ),
        "SKILL.md#Plan review": (
            "Keep the review count and unresolved verdicts as [review state](references/review-state.md)'s What does "
            "not reset a count and Resumed sessions describe.",
            "In auto, main keeps one dispatch record for each plan of plan-driven work, and a resumed session, and main after a context compaction, take the plan's review state from it, as [review state](references/review-state.md)'s Dispatch record and Resumed sessions describe.",
        ),
    }

    # In auto, a resumed session takes the branches main created for the work from the dispatch record, in place of an
    # active handoff.
    COMMITS = {
        "review-state.md#Commits before the passes": (
            "Before pushing to a remote branch that already existed and that main did not create, it asks the user; in a "
            "resumed session main treats a branch as its own only when a record shows that main created it for this "
            "work, and otherwise asks: in auto the plan's dispatch record, in place of an active handoff, as Dispatch "
            "record describes, and in off an active handoff.",
        ),
    }

    # Acceptance item 13's interim record, pointing to the existing Accept and land at the end of the plan.
    INTERIM = {
        "review-state.md#Dispatch record": (
            "Until the user's decision at the end of the plan, as Accept and land at the end of the plan describes, main "
            "records each claim's pass state in it.",
        ),
    }

    # The notes carried from tickets 03 and 04: the Plan's base revision may come from the record (S1), fix Claims are
    # kept in it, and listed BROKEN findings stay listed in a resumed session.
    CARRIED = {
        "review-state.md#Evidence for a regression": (
            "In auto, main may instead take the plan's base revision from the plan's dispatch record, as Dispatch record "
            "describes.",
        ),
        "review-state.md#Final check": (
            "In auto, main keeps each fix claim, with its problem and a summary of the fix, in the plan's dispatch "
            "record, as Dispatch record describes.",
        ),
        "review-state.md#Resumed sessions": (
            "Unresolved verdicts and open findings the record holds restrict their claims as if received in this "
            "session, and a BROKEN's findings that the record lists by their one-line summary stay listed, their details "
            "staying where the Adversarial review procedure's step 10 puts them: read the [Adversarial review "
            "procedure](adversarial-review.md)'s step 10 and follow it.",
            "Main may also take the plan's base revision and the branches it created for the work from it, as Evidence "
            "for a regression and Commits before the passes describe.",
        ),
        "adversarial-review.md#final": (
            "In a resumed session, and after a context compaction, they stay listed from the plan's dispatch record, "
            "which holds each BROKEN's one-line summary, and from the work's Follow-up record, which holds what step 10 "
            "allows, as [review state](review-state.md)'s Resumed sessions describes.",
        ),
    }

    # Acceptance item 14's limit and the residual risk "The dispatch record is trusted".
    TRUSTED = {
        "review-state.md#Dispatch record": (
            "Main takes the dispatch record as written, so an edit to it, by repository code a review or the final check "
            "runs or by a person, changes which passes and results main believes; this flow does not defend against "
            "that.",
        ),
        # Delegation dedupe ticket 02: the delegation skill points to Dispatch record, which states this.
        "SKILL.md#Plan review": ("In auto, main keeps one dispatch record for each plan of plan-driven work, and a resumed session, and main after a context compaction, take the plan's review state from it, as [review state](references/review-state.md)'s Dispatch record and Resumed sessions describe.",),
    }

    # Acceptance item 15: off writes no dispatch record and keeps the earlier cross-session rules.
    OFF = {
        "review-state.md#Dispatch record": (
            "Off mode writes none, and in off the cross-session rules of Resumed sessions hold without it.",
        ),
        "review-state.md": (
            "Counts are per session; in off, an unresolved verdict reaches a resumed session only through an active "
            "handoff record.",
        ),
        "review-state.md#Resumed sessions": (
            "Counts do not cross sessions.",
            "In off, passing verdicts do not cross sessions either.",
            "In off, before a gated operation, a claim needs valid passes from this session, so a claim that passed in "
            "an earlier session is reviewed and verified again, and a Security-critical claim gets Adversarial review "
            "again, counted as usual.",
        ),
        "review-state.md#Pending acceptance": (
            "In off, a resumed session that finds a pending-acceptance note keeps the claim under the gate and obtains "
            "passes from the current session, as passing verdicts do not cross sessions, unless the note records an "
            "accept-and-land decision that still holds or the claim's ticket is exempt as under Resumed sessions.",
        ),
        # Delegation dedupe ticket 02: the off sentence points to Resumed sessions; review state's own sentence that off
        # writes no dispatch record is pinned above.
        "SKILL.md#Plan review": (
            "In off, main keeps the cross-session rules of [review state](references/review-state.md)'s Resumed sessions.",
        ),
        "CONTEXT.md#Active handoff": ("In off, it is how unresolved verdicts and gate notes reach a resumed session.",),
    }

    # Acceptance item 16, for these rules: the Dispatch record entry and the Active handoff and Pending-acceptance claim
    # entries.
    CONTEXT = {
        "CONTEXT.md#Dispatch record": (
            "Main's record of one Plan's review state in the Automatic flow, at `.feather/dispatch/<name>.md` in the "
            "project, named after the Plan.",
            # Final check reuse ticket 01 (S1): the entry holds the final check runs and the Adversarial review calls'
            # time and source, and states the reuse condition in place of the final check's state coming only from
            # this session.
            "It holds the Plan, its base revision and READY; each Claim's classification, reading set hash and base "
            "revision, and each review call's judged commit and verdict with a one-line summary; each fix Claim with its "
            "problem and a summary of the fix; each final check run with its commit, scope, each Claim's reading set "
            "hash, result with a one-line summary and time; each Adversarial review call's time and source; the "
            "branches main created for the work; and the user's decisions with their scope; never counts, exploit "
            "details or secrets.",
            "Main writes it only between review calls and keeps it out of Git, never staging or committing it.",
            "A resumed session, and main after a context compaction, take the Plan's READY, reading sets, passes, "
            "Adversarial review results and the user's decisions from it as if received in this session, while counts "
            "and the Stop threshold in effect still come only from this session.",
            "Main takes it as written, so an edit to it changes what main believes.",
            "Off mode writes none.",
        ),
        "CONTEXT.md#Active handoff": (
            "In the Automatic flow, a Plan's review state crosses sessions through its Dispatch record instead, and an "
            "Active handoff records progress and names the Dispatch record.",
        ),
        "CONTEXT.md#Pending-acceptance claim": (
            "In the Automatic flow, main records each Claim's pass state in the Plan's Dispatch record until the user's "
            "decision at the end of the Plan, and a resumed session takes it from there rather than from an Active "
            "handoff note.",
        ),
    }

    # Acceptance item 16, for these rules: ADR 0015's part on the dispatch record amends ADR 0002.
    ADR = {
        "ADR 0015#part": (
            "This part records the dispatch record.",
            "- **The record.** In auto, main keeps one dispatch record for each Plan of Plan-driven work, at "
            "`.feather/dispatch/<name>.md`, named after the Plan: the spec's slug when the Plan is a spec or tickets of "
            "it, the ticket's slug for a single ticket, the plan file's name, or for a plan-mode or conversation plan a "
            "short name main states to the user.",
            "It holds no counts and no exploit details or secrets, which follow Adversarial review step 10.",
            "- **Writing it.** Main writes it only between review calls, as Serial within a working tree states for "
            "handoff records, and keeps it out of Git: when no rule already ignores it, main adds `/.feather/dispatch/` "
            "to `.gitignore`, and it never stages or commits the record.",
            "Until the user's decision at the end of the Plan, main records each Claim's pass state in it.",
            "- **A new session.** A resumed session, and main after a context compaction, take the Plan's READY, reading "
            "sets, passes, Adversarial review results and the user's decisions from the dispatch record, and they count "
            "as if received in this session: a Claim is not reviewed again for having passed in an earlier session, and "
            "implemented work whose READY the record holds does not ask again under Implemented before plan review.",
            "Counts restart in each session, as ADR 0002 decided, and the Stop threshold in effect and the final check's "
            "state still come only from this session, so main runs the final check again in the new session before "
            "landing.",
            "For a Plan in auto this replaces the rules that passing verdicts do not cross sessions, that the Accept and "
            "land list is never built from a record in the working tree, and that an unresolved verdict reaches a "
            "resumed session only through an Active handoff.",
            "- **Off mode.** These rules hold in auto only: off writes no dispatch record and keeps the earlier "
            "cross-session rules.",
            "- **Trusted.** Main takes the dispatch record as written.",
            "Repository code a review or the final check runs, or a person, can edit it and so change which passes and "
            "results main believes; cc-feather does not defend against that.",
            "This amends [ADR 0002](0002-session-scoped-review-counts.md) (what crosses sessions): in auto, a Plan's "
            "READY, reading sets, passes, Adversarial review results and the user's decisions cross sessions through its "
            "dispatch record, not only an unresolved verdict an active handoff records.",
            "- **Carry counts across sessions**: ADR 0002 restarts them on resume.",
        ),
    }
    ADR_0002_NOTE = ("(Amended by ADR 0015: in auto, a Plan's review state crosses sessions through its dispatch record "
                     "under `.feather/dispatch/`: a resumed session, and main after a context compaction, take the Plan's "
                     "READY, reading sets, passes, Adversarial review results and the user's decisions from it as if "
                     "received in that session, while counts still restart in each session; in off, only an unresolved "
                     "verdict an active handoff records crosses sessions, as above.)")

    # Acceptance item 17, for these rules: (English place, Chinese place, English sentence, Chinese sentence).
    README_PAIRS = (
        ("reference.md#Dispatch record", "reference.zh-TW.md#派工紀錄",
         "Main takes the dispatch record as written, so an edit to it, by repository code a review or the final check "
         "runs or by a person, changes which passes and results main believes; cc-feather does not defend against that.",
         "主 Agent 照紀錄所寫的內容採信，所以有人或審查、最終檢查執行的儲存庫程式碼修改它，就會改變主 Agent 相信哪些通過"
         "與結果；cc-feather 不防範這一點。"),
    )

    # Acceptance item 18: the replaced statements that passing verdicts and HELD do not cross sessions and that an
    # unresolved verdict, or a branch main created, reaches a resumed session only through an active handoff, unscoped.
    REPLACED = {
        "review-state.md": (
            "Counts and passing verdicts do not cross sessions.",
            "Counts are per session; an unresolved verdict reaches a resumed session only through an active handoff "
            "record.",
            "is named; without an active handoff record, no restriction carries into a resumed session.",
            "Before a gated operation, a claim needs valid passes from this session",
            "the note returns to pending acceptance, naming what is missing. A resumed session that finds a "
            "pending-acceptance note",
            "in a resumed session main treats a branch as its own only when an active handoff records that main created "
            "it for this work, and otherwise asks.",
        ),
        "plan-review.md": (
            "Passing verdicts do not cross sessions either:",
            "An unresolved verdict restricts a resumed session only when an active handoff records it;",
            "is named, and without such a record no restriction carries over.",
        ),
        "code-review.md": ("and an unresolved verdict restricts a resumed session only when an active handoff records it.",),
        "outcome-verification.md": (
            "and an unresolved verdict restricts a resumed session only when an active handoff records it.",
        ),
        "adversarial-review.md": (
            "a resumed session starts a new count, HELD does not cross sessions,",
            "and an unresolved verdict restricts a resumed session only when an active handoff records it.",
        ),
        "CONTEXT.md#Active handoff": ("It is how unresolved verdicts and gate notes reach a resumed session.",),
        "README.md": (
            "Counts and passing verdicts do not carry over",
            "in a resumed session a branch counts as its own only when an active handoff records that it created it for "
            "this work.",
        ),
        "README.zh-TW.md": (
            "次數與通過的結論不會帶到新的 session",
            "恢復的 session 裡，只有進行中的交接記錄了它為這項工作建立該 branch，才算它自己的 branch。",
        ),
        "reference.md": (
            "Counts and passing verdicts do not carry over",
            "in a resumed session a branch counts as its own only when an active handoff records that it created it for "
            "this work.",
        ),
        "reference.zh-TW.md": (
            "次數與通過的結論不會帶到新的 session",
            "恢復的 session 裡，只有進行中的交接記錄了它為這項工作建立該 branch，才算它自己的 branch。",
        ),
    }

    # The handoff skill and its tool are unchanged: the dispatch record is written by main, not by the handoff tool (as
    # at v0.25.0, line endings normalised to LF, as .gitattributes stores them).
    UNCHANGED = {
        "skills/handoff/SKILL.md": "b750854f9770a8e96bba8617748d74445705191a3fc9cae624a1da39d66d665d",
        "skills/handoff/scripts/handoff.py": "cb18fa4a4d3c350e1cba2f13162a5d03d87262651c6be5ae09e3d3abaeeeb491",
    }

    def new_pins(self):
        pins = {}
        for group in (self.RECORD, self.ACROSS_SESSIONS, self.COMMITS, self.INTERIM, self.CARRIED, self.TRUSTED,
                      self.OFF, self.CONTEXT, self.ADR):
            for place, sentences in group.items():
                pins.setdefault(place, []).extend(sentences)
        pins.setdefault("ADR 0002", []).append(self.ADR_0002_NOTE)
        for english_place, chinese_place, english, chinese in self.README_PAIRS:
            pins.setdefault(english_place, []).append(english)
            pins.setdefault(chinese_place, []).append(chinese)
        return pins

    def test_the_dispatch_record_is_kept_in_auto_out_of_git_and_written_between_calls(self):
        self.assert_pinned(self.RECORD)
        # It sits first among the rules for resumed sessions, which it feeds.
        text = (config.ROOT / self.PATHS["review-state.md"]).read_text(encoding="utf-8")
        section = text.split("## Resumed sessions and plan changes", 1)[1].split("\n## ", 1)[0]
        labels = [line.split("**", 2)[1] for line in section.splitlines() if line.startswith("- **")]
        self.assertEqual(labels[:2], ["Dispatch record.", "Resumed sessions."])

    def test_a_resumed_session_and_a_compaction_take_review_state_from_the_record(self):
        self.assert_pinned(self.ACROSS_SESSIONS)

    def test_a_resumed_session_takes_the_branches_main_created_from_the_record_in_auto(self):
        self.assert_pinned(self.COMMITS)

    def test_until_the_decision_at_the_end_main_records_each_claims_pass_state(self):
        self.assert_pinned(self.INTERIM)

    def test_the_base_revision_fix_claims_and_listed_broken_findings_go_through_the_record(self):
        self.assert_pinned(self.CARRIED)
        # Ticket 03's statement that main establishes the Plan's base revision from Git, and ticket 04's that a BROKEN's
        # findings stay listed, still stand beside the new sentences.
        self.assertIn("which main establishes itself from Git in this session. In auto, main may instead take the "
                      "plan's base revision from the plan's dispatch record",
                      self.source("review-state.md#Evidence for a regression"))
        self.assertIn("A BROKEN's findings stay listed until a HELD at the commit to be landed replaces them. In a resumed "
                      "session, and after a context compaction, they stay listed", self.source("adversarial-review.md#final"))

    def test_the_dispatch_record_is_trusted_as_written(self):
        # Item 14's limit and the residual risk "The dispatch record is trusted", with no control against forgery.
        self.assert_pinned(self.TRUSTED)

    def test_off_writes_no_dispatch_record_and_keeps_the_earlier_cross_session_rules(self):
        # Fails if off loses the earlier cross-session rules or starts writing a dispatch record.
        self.assert_pinned(self.OFF)
        self.assertTrue(self.source("review-state.md#Dispatch record").startswith(
            "- **Dispatch record.** In auto, main keeps one dispatch record"))
        # Delegation dedupe 04: the reference explains the record and links to review state; its bullet stays scoped to
        # auto.
        self.assertTrue(self.source("reference.md#Dispatch record").startswith(" in auto, "))
        self.assertTrue(self.source("reference.zh-TW.md#派工紀錄").startswith("在 auto 下，"))
        self.assertTrue(self.source("CONTEXT.md#Dispatch record").startswith(
            "Main's record of one Plan's review state in the Automatic flow"))
        # The toggle procedure and the installed policy name no dispatch record, so turning auto off writes none.
        for path in ("skills/setup/references/auto-review.md", "templates/review-auto.md"):
            with self.subTest(path=path):
                self.assertNotIn("dispatch record", (config.ROOT / path).read_text(encoding="utf-8").lower())

    def test_glossary_states_the_dispatch_record_and_its_role(self):
        self.assert_pinned(self.CONTEXT)
        entries = feather_support.glossary_entries((config.ROOT / "CONTEXT.md").read_text(encoding="utf-8"))
        terms = list(entries)
        self.assertEqual(terms[terms.index("Dispatch record") + 1], "Active handoff")

    def test_adr_0015_records_the_dispatch_record_and_amends_adr_0002(self):
        self.assert_pinned(self.ADR)
        text = self.source("ADR 0015")
        self.assertEqual(text.count(f"\n## {self.PART}\n"), 1)
        # This part follows ticket 04's part.
        self.assertLess(text.index(f"\n## {AdversarialReviewAtTheFinalCommitTests.PART}\n"),
                        text.index(f"\n## {self.PART}\n"))
        lines = self.source("ADR 0002").splitlines()
        self.assertIn(self.ADR_0002_NOTE, lines)
        self.assertEqual(sum(line.startswith("(Amended by ADR 0015:") for line in lines), 1)

    def test_both_readmes_explain_the_dispatch_record_and_continuing_in_a_new_session(self):
        for english_place, chinese_place, english, chinese in self.README_PAIRS:
            for place, sentence in ((english_place, english), (chinese_place, chinese)):
                with self.subTest(place=place, sentence=sentence[:40]):
                    self.assert_whole_sentence(sentence, self.source(place))

    def test_the_replaced_statements_are_gone(self):
        # Split-test-guards ticket 02 (Acceptance 02.1): a phrase gone from a whole delegation rule file is gone from
        # every delegation rule file and entry point; one gone from a block keeps its block scope.
        scope = feather_support.rule_scope_texts(normalise=True)
        for place, phrases in self.REPLACED.items():
            text = self.source(place)
            for phrase in phrases:
                with self.subTest(place=place, phrase=phrase[:60]):
                    self.assertNotIn(phrase, text)
                    if feather_support.is_delegation_rule_file(self.PATHS.get(place, "")):
                        feather_support.assert_absent_in_scope(self, phrase, texts=scope)

    def digest(self, text):
        return hashlib.sha256(text.replace("\r\n", "\n").encode("utf-8")).hexdigest()

    # The handoff skill itself changes from handoff-worktree-store 02 on (user authorization 2026-11-05); its text at
    # the tag is still checked below.
    WORKING_TREE_CHANGED = {"skills/handoff/SKILL.md"}

    def test_the_handoff_skill_and_its_tool_are_unchanged(self):
        for path, digest in self.UNCHANGED.items():
            if path in self.WORKING_TREE_CHANGED:
                continue
            with self.subTest(path=path):
                self.assertEqual(self.digest((config.ROOT / path).read_text(encoding="utf-8")), digest)

    def test_the_handoff_skill_and_its_tool_match_the_v0_25_0_text(self):
        for path, digest in self.UNCHANGED.items():
            with self.subTest(path=path):
                self.assertEqual(self.digest(self.tagged(path, path)), digest)

    def tagged_place(self, place, allow_absent=False):
        """The whole file behind a place at the tag; this ticket's ADR part included. A delegation rule file is read
        under its TAGGED_PATHS name, as tagged describes."""
        if place.partition("#")[0] in TAGGED_PATHS:
            return self.tagged(place, allow_absent=allow_absent)
        return self.tagged(place, self.PATHS[place.partition("#")[0]])

    def test_every_new_pin_fails_on_the_v0_25_0_text(self):
        for place, sentences in self.new_pins().items():
            # Only new text is checked absent, so the file may be absent at the tag.
            text = self.tagged_place(place, allow_absent=True)
            for sentence in sentences:
                with self.subTest(place=place, sentence=sentence[:60]):
                    self.assertFalse(sentence in text, f"{place} already said this at {self.TAG}")

    def test_every_absence_pin_matches_the_v0_25_0_text(self):
        for place, phrases in self.REPLACED.items():
            text = self.tagged_place(place)
            for phrase in phrases:
                with self.subTest(place=place, phrase=phrase[:60]):
                    self.assertIn(phrase, text)


class DecisionAtTheEndTests(unittest.TestCase):
    """Ticket 06: whole-sentence pins of the decision at the end (item 10), S3 before it, S6, the end-of-Plan done value
    (item 13), item 14 as one list, off keeping today's Accept and land at the end of the plan (item 15), the notes
    carried from earlier reviews, the glossary, ADR 0015's part and the notes on ADR 0008 and ADR 0013, ADR 0015's
    rejected options and residual risks, both READMEs with the rewritten cost explanation, absence pins of the replaced
    statements, and a check that every new pin fails on the text at tag v0.25.0.

    The existing pins this ticket replaces, updated so that the Accept and land list built only from this session's review
    results holds for off only (item 18): in test_feather_completion_criteria, CompletionCriteriaTests.S4 (review state's
    list sentence), ACCEPT_CONTEXT (the Accept and land entry's list sentence, split from its confirmation sentence) and
    ACCEPT_README_PAIRS (the list sentence in both languages). The cost explanation's pins, updated for item 17: in
    test_feather_review_rules, StopThresholdProceduresTests.PREVIEW (preview.md's bound) and README_PAIRS (the K = 2
    example in both languages); in test_feather_security_review, AdversarialReviewTests' pins of preview.md's bound, both
    READMEs' delegation preview bound and both READMEs' first Cost sentence."""

    PART = "The decision at the end"
    PATHS = {**DispatchRecordTests.PATHS,
             "ADR 0008": "docs/adr/0008-repository-authority-acceptance-and-gate-lifetime.md",
             "preview.md": "skills/delegation/references/preview.md"}
    TAG = PerClaimTimingTests.TAG
    GIT_READ = PerClaimTimingTests.GIT_READ
    LABEL = "review-state.md#Accept and land at the end of the plan"

    @classmethod
    def source(cls, name: str) -> str:
        """As ticket 05's reader, plus 'ADR 0015#part' (this ticket's part), 'ADR 0008', 'ADR 0013' and 'preview.md'."""
        path = name.partition("#")[0]
        if name == "ADR 0015#part":
            text = (config.ROOT / cls.PATHS["ADR 0015"]).read_text(encoding="utf-8")
            return text.split(f"\n## {cls.PART}\n", 1)[1].split("\n## ", 1)[0]
        if path in ("ADR 0008", "ADR 0013", "preview.md"):
            return (config.ROOT / cls.PATHS[path]).read_text(encoding="utf-8")
        return DispatchRecordTests.source(name)

    assert_whole_sentence = feather_support.stop_threshold_assert_whole_sentence

    assert_pinned = feather_support.stop_threshold_assert_pinned

    tagged = PerClaimTimingTests.tagged

    # Acceptance item 10: the trigger, the list's source and every entry it states, the two choices, which Claims landing
    # as it stands records as Accept and land, a clean Plan's question, the re-review loop and what stays as today.
    DECISION = {
        LABEL: (
            "In auto, the decision at the end of the plan replaces when main asks and where its list comes from.",
            "Main asks the user once, after every claim's code review and outcome verification, the final check and the "
            "Adversarial reviews at the final commit have run or are recorded as not run, before landing or release, "
            "and it asks even when no claim needs accept and land.",
            "In auto, main builds the list from the plan's dispatch record and its own observations in this session, "
            "never from another record in the working tree, such as a handoff, a ticket or the Follow-up record, and "
            "reports any difference between the list and such a record.",
            # Final check reuse ticket 01's code review: a reused recorded pass is stated with its run's time.
            "The list states the final check's state at the commit to be landed, as Final check describes, and a reused "
            "recorded pass with its run's time, as Recorded final check runs describes; for each "
            "claim, the commit its passes judged, each pass, each missing pass and each unresolved Blocking finding "
            "listed under it; for each Security-critical claim, its Adversarial review result at the commit to be "
            "landed, that is a BROKEN "
            "with its findings as the adversary stated them, or by the one-line summary the dispatch record holds for "
            "findings reported in an earlier session, an INCONCLUSIVE with its gaps, or not run; each fix claim that is "
            "Security-critical, with its problem, a summary of the fix and that it had no Adversarial review; the work's "
            "Follow-up record, which the list names without relying on it; and what this flow does not check, as the "
            "next sentence states.",
            "The user chooses to land the branch as it stands or to re-review named claims.",
            "Landing as it stands is recorded as accept and land, as User decisions describes, only for the claims that "
            "need it: a claim with a missing pass or an unresolved Blocking finding; a Security-critical claim whose "
            "BROKEN the user lands with, each of its findings named as a known vulnerability; a Security-critical claim "
            "whose Adversarial review is INCONCLUSIVE or not run; a Security-critical fix claim; and, when the final "
            "check at the commit to be landed failed or was not run, each claim landed with it, the decision stating "
            "that state.",
            # Delegation dedupe ticket 02, H12, and the explicit-read form for At the final commit.
            "When nothing listed needs it, the question is only the user's authority to land, which landing needs as "
            "Repository authority describes, and nothing is recorded as accept and land.",
            "A re-review follows the existing rules, classified as Classifying a request describes; when it changes the "
            "code, main runs the final check again at the new commit to be landed, treats each Adversarial review result "
            "that no longer judges the commit to be landed as not run, and asks again; read the [Adversarial review procedure](adversarial-review.md)'s At the final commit and follow it.",
            "For each Security-critical claim's Adversarial review result, read the [Adversarial review procedure](adversarial-review.md)'s At the final commit and follow it.",
            "Confirming part of the list, what is not a confirmation and what a decision covers stay as the sentences "
            "above state.",
        ),
    }

    # S3, the part "before the decision of item 10".
    S3 = {
        LABEL: (
            "Before asking, main again confirms that each claim's reading set is unchanged from its recorded content or "
            "hash, as Reading set describes; a change the user did not authorise is a material deviation: read the "
            "[plan-review procedure](plan-review.md)'s step 5 and follow it.",
        ),
    }

    # S6: an unresolved Blocking finding reported after a Claim's passes is listed under it and needs Accept and land.
    S6 = {
        LABEL: (
            "A Blocking finding about a claim, reported after its passes and not yet resolved, is listed under that "
            "claim, and that claim needs accept and land.",
        ),
    }

    # Acceptance item 14, stated as one list. Replaced by final-check-scope-fixes ticket 02: the list adds that coverage
    # of a claim's primary acceptance by the overall run is judged from output repository code controls, and that a test
    # passing only alongside the rest of the overall run is not detected.
    NOT_CHECKED = {
        LABEL: (
            "What this flow does not check is: a later claim's reviewer reads only its own reading set and may not know "
            "an earlier claim's design intent; a property of an earlier claim that no rerun acceptance check covers can "
            "be broken without the final check noticing, and acceptance items other than the primary acceptance are not "
            "rerun at the final commit; an acceptance check that cannot be rerun, such as a manual check, is not "
            "repeated at the final commit; the commit an Adversarial review attacks was not judged as a whole by the "
            "claim's own code review and outcome verification; Adversarial review findings are not fixed in the plan; a "
            "Security-critical fix claim gets no Adversarial review; whether the overall acceptance's run covered a "
            "claim's primary acceptance is judged from the commands and the run's output, which repository code "
            "controls, and a test that passes only alongside the rest of the overall run is not detected; and main "
            "takes the dispatch record as written, so an edit to it changes what main believes.",
            "A re-review chosen at the decision can recover part of this.",
        ),
    }

    # Acceptance item 13: in auto, a ticket is set to a done value only after the decision.
    TICKETS = {
        "review-state.md#Ticket status": (
            # Replaced by Auto land (final-check-reuse-and-auto-land 03), then by remove-auto-land ticket 01 (01.6, S1):
            # only the user's decision at the end of the plan sets tickets done.
            "In auto, main sets the ticket of a claim of plan-driven work to a done value only after the user's decision "
            # Remove-restatements ticket 01 (item 13): Dispatch record owns recording the pass state until then.
            "at the end of the plan, as Accept and land at the end of the plan describes, even when the claim has "
            "passed.",
        ),
    }

    # The notes carried from earlier reviews: (a) the stopped upstream Claim's decision is the decision at the end; (b) the
    # decision takes a BROKEN only from the dispatch record and main's observations, never from the Follow-up record; (c)
    # an active handoff's notes still restrict in auto; (d) the user's decisions cross sessions through the dispatch
    # record in auto.
    CARRIED = {
        "review-state.md#Dependent claims": (
            "In auto, that decision is the decision at the end of the plan, whose list states the upstream claim's "
            "missing passes and unresolved Blocking findings, and landing as it stands records accept and land for it.",
        ),
        "adversarial-review.md#final": (
            "The decision at the end of the plan takes each BROKEN only from main's own observations in this session, "
            "with its findings as the adversary stated them, or from the plan's dispatch record, with its one-line "
            "summary, never from the Follow-up record, which stays data that the decision never relies on; the "
            "findings' details the Follow-up record holds reach only a later Adversarial review call's brief, as the "
            "next sentence describes.",
        ),
        "review-state.md#Dispatch record": (
            "A note an active handoff still holds keeps restricting its claim, as Existing handoff notes describes.",
        ),
        "CONTEXT.md#Pending-acceptance claim": ("A note an Active handoff still holds keeps restricting its Claim.",),
        "review-state.md#User decisions": (
            "In auto, the plan's dispatch record, which holds the user's decisions with their scope, is where such a "
            "decision crosses sessions, as Resumed sessions describes: one it holds satisfies the gate in a resumed "
            "session in the same way, and main reports any difference between it and an active handoff's record of the "
            "decision.",
        ),
    }

    # Acceptance item 15: off keeps today's Accept and land at the end of the plan, its list built only from this
    # session's observations.
    OFF = {
        LABEL: (
            "In off, main builds the list from the review results it received in this session, not by reading a record "
            "in the working tree, such as a handoff, a ticket or the Follow-up record, and reports any difference "
            "between the list and such a record.",
            "These rules of the decision at the end hold in auto only: in off, main asks at the time stated above, only "
            "for claims that need accept and land, and builds the list only from the review results it received in this "
            "session.",
        ),
        "CONTEXT.md#Accept and land": (
            "In off, main builds the list from the review results it received in this session, never from a record in "
            "the working tree.",
        ),
    }
    # Today's sentences that off keeps unchanged, present at v0.25.0 too.
    OFF_KEPT = {
        LABEL: (
            "Main asks for the decision once, after every claim of the plan has finished its reviews and the final check "
            "has run or is recorded as not run, before landing or release; it does not ask after each claim.",
            "Each missing pass names the step and the call that left it missing, or that the step has not run.",
            "The user may confirm part of the list by whole claims, and the rest stays pending, under the acceptance "
            "gate as it stands; a claim is accepted only with everything listed for it.",
            "Saying \"continue\", silence or turning automatic review off is not a confirmation.",
            "The decision covers only what was listed: the claims, their commits, their missing passes and their known "
            "vulnerabilities, and main records it for each claim as User decisions describes.",
            "Accept and land never relies on the Follow-up record, as Follow-up record describes.",
        ),
    }

    # Acceptance item 16, for these rules: the Accept and land and Acceptance gate entries.
    CONTEXT = {
        "CONTEXT.md#Accept and land": (
            "The user may confirm part of the list by whole Claims, a Claim being accepted only with everything listed "
            "for it; \"continue\", silence or turning automatic review off is not a confirmation.",
            "In the Automatic flow it is asked for in the decision at the end of the Plan: after every Claim's code "
            "review and outcome verification, the final check and the Adversarial reviews have run or are recorded as "
            "not run, main confirms each Claim's reading set and asks the user once to land as it stands or to re-review "
            "named Claims, with a list built from the Plan's Dispatch record and main's own observations in this "
            "session, never from another record in the working tree.",
            "The list states the final check, each Claim's passes, missing passes and unresolved Blocking findings, each "
            # Kept-results ticket 01 (docs/specs/kept-results.md, Requirement 7) adds what a No-repeat decision left.
            "Adversarial review result, each Security-critical fix Claim with its problem and fix, what a No-repeat "
            "decision left not run or kept from being reopened, the Follow-up record and what the flow does not check.",
            # Replaced by Auto land (final-check-reuse-and-auto-land 03), then by remove-auto-land ticket 01 (01.9, S1):
            # nothing gives that authority in advance.
            "Landing as it stands is recorded as Accept and land only for the Claims that need it; when nothing listed "
            "needs it, the question is only the user's authority to land.",
        ),
        "CONTEXT.md#Acceptance gate": (
            # Replaced by Auto land (final-check-reuse-and-auto-land 03), then by remove-auto-land ticket 01 (01.9).
            "In the Automatic flow, a Plan's Claims are landed only after the user's decision at the end of the Plan, "
            "which records Accept and land only for the Claims that need it, and their tickets are set to a done value "
            "only after that decision.",
        ),
    }

    # Acceptance item 16, for these rules: ADR 0015's part, amending ADR 0008 and ADR 0013.
    ADR = {
        "ADR 0015#part": (
            "This part records the decision at the end of the Plan.",
            "- **When main asks.** In auto, after every Claim's reviews, the final check and the Adversarial reviews have "
            "run or are recorded as not run, main confirms that each Claim's reading set is unchanged from its recorded "
            "hash and asks the user once, before landing or release, replacing the time Accept and land at the end of "
            "the plan was asked for.",
            "- **Where the list comes from.** Main builds the list from the Plan's dispatch record and its own "
            "observations in this session, never from another record in the working tree such as a handoff, a ticket "
            "or the Follow-up record.",
            "- **Unresolved findings stay with their Claim.** A Blocking finding about a Claim, reported after its "
            "passes and not yet resolved, is listed under that Claim, and that Claim needs Accept and land.",
            "An upstream Claim that stays pending after the user let named dependent Claims proceed is decided here, "
            "listed with its missing passes.",
            "- **Two choices.** The user chooses to land as it stands or to re-review named Claims.",
            "When nothing listed needs it, the question is only the user's authority to land, which landing needed "
            "before.",
            "- **Tickets.** In auto, a ticket of a Plan reviewed per Claim is set to a done value only after this "
            "decision; until then main records each Claim's pass state in the dispatch record.",
            "- **Off mode.** These rules hold in auto only: off keeps Accept and land at the end of the plan as before, "
            "asked only when a Claim needs it, with its list built only from the review results main received in this "
            "session.",
            "The decision lists the three residual risks the user accepted with these rules, stated in the parts above: "
            "the dispatch record is trusted as written, repository code a check runs controls its own output, and a "
            "Security-critical fix Claim gets no plan review, security analysis or Adversarial review.",
            "This amends [ADR 0008](0008-repository-authority-acceptance-and-gate-lifetime.md) (Accept and land): in "
            "auto, landing as it stands at the decision at the end records Accept and land only for the Claims that need "
            "it, and a clean Plan's question is only the user's authority to land.",
            "It also amends [ADR 0013](0013-only-what-a-claims-acceptance-needs-holds-its-completion.md) (the single "
            "decision and its list): in auto, main asks once after the Adversarial reviews as well, even when no Claim "
            "needs Accept and land, and builds the list from the dispatch record and its own observations in this "
            "session, stating what this part lists.",
            "- **Record every landing as Accept and land**: Accept and land would no longer mean that the user accepted "
            "something missing.",
            "- **Build the list from a handoff, a ticket or the Follow-up record**: they are not where review state is "
            "kept, and the Follow-up record is data that Accept and land never relies on; main reports a difference from "
            "such a record instead.",
        ),
    }
    ADR_0008_NOTE = ("(Amended by ADR 0015: in auto, main asks once at the end of the Plan, after every Claim's reviews, the "
                     "final check and the Adversarial reviews have run or are recorded as not run, whether to land as it "
                     "stands or re-review named Claims, with a list built from the Plan's dispatch record and its own "
                     "observations in this session; landing as it stands is recorded as Accept and land only for the "
                     "Claims that need it, and when nothing listed needs it the question is only the user's authority to "
                     "land. In off, Accept and land is unchanged.)")
    ADR_0013_NOTE = ("(Amended for the decision at the end by ADR 0015: in auto, main asks once after every Claim's "
                     "reviews, the final check and the Adversarial reviews have run or are recorded as not run, even when "
                     "no Claim needs Accept and land, confirms each Claim's reading set first, and builds the list from "
                     "the Plan's dispatch record and its own observations in this session, never from another record in "
                     "the working tree; the list also states each pass, each unresolved Blocking finding, each "
                     "Adversarial review result, each Security-critical fix Claim, the Follow-up record and what the flow "
                     "does not check. In off, the decision above is unchanged.)")

    # Item 16's rejected options, as the spec's "ADR 0015" Implementation Decision lists them, and the three residual
    # risks: ADR 0015, complete after this ticket, states each in some part.
    REJECTED = (
        "- **Keep file-level reopening in auto**:",
        "- **The Retention check**,",
        "- **Review after the whole Plan is implemented**:",
        "- **A setting or Plan statement that chooses the timing**:",
        "- **Carry every earlier Claim's acceptance into later reviews**:",
        "- **Adversarial review after each Claim**:",
        "- **Fix BROKEN within the Plan**:",
        "- **Review every Claim from an earlier session again**:",
        "- **List earlier passes as only recorded, for the user to judge**:",
        "- **Label every commit with its Claim to rebuild state in a new session**:",
        "- **Carry counts across sessions**:",
        "- **Reopen an earlier Claim for a defect it introduced**:",
        "- **Count a fix's own review calls to stop fixes that break each other**:",
        "- **A new glossary term for a fix outside every Claim**:",
        "- **Ask the user before a fix Claim that changes a security control**:",
        "- **A forced fix round in which every Claim must pass a step before the next**:",
    )
    RESIDUAL_RISKS = ("- **Trusted.** Main takes the dispatch record as written.",
                      "- **Check output.** Repository code that a check runs controls its own output,",
                      "- **Security-critical fix Claims.** A fix Claim that changes a security control gets no plan "
                      "review, security analysis or Adversarial review;")

    # Acceptance item 17, for these rules: (English place, Chinese place, English sentence, Chinese sentence).
    ACCEPT = ("reference.md#Accept and land at the end", "reference.zh-TW.md#最後一次決定接受並合併")
    README_PAIRS = (
        (*ACCEPT,
         "What this flow does not check is: a later claim's reviewer reads only its own reading set and may not know an "
         "earlier claim's design intent; a property of an earlier claim that no rerun acceptance check covers can be "
         "broken without the final check noticing, and acceptance items other than the primary acceptance are not rerun "
         "at the final commit; an acceptance check that cannot be rerun, such as a manual check, is not repeated at the "
         "final commit; the commit an Adversarial review attacks was not judged as a whole by the claim's own code "
         "review and verification; Adversarial review findings are not fixed in the plan; a Security-critical fix claim "
         "gets no Adversarial review; and main takes the dispatch record as written, so an edit to it changes what main "
         "believes.",
         "這個流程不檢查的事項是：後面 claim 的審查者只讀自己的閱讀範圍，可能不知道前面 claim 的設計意圖；"
         "沒有任何重新執行的驗收檢查涵蓋的前面 claim 特性，可能被破壞而最終檢查不會發現，主要驗收以外的驗收項目也不會在最後的 commit 上重新執行；"
         "無法重新執行的驗收檢查（例如人工檢查）不會在最後的 commit 上重做；對抗式審查攻擊的 commit 並沒有被 claim 自己的程式碼審查與驗證整體審過；"
         "對抗式審查的發現不在這份計畫中修正；安全關鍵的修正用 claim 不經過對抗式審查；以及主 Agent 照派工紀錄所寫的內容採信，"
         "所以修改它就會改變主 Agent 相信的內容。"),
        (*ACCEPT, "A re-review you choose at the decision can recover part of this.", "你在這個決定中選擇的重審可以補回其中一部分。"),
    )
    # The cost explanation, rewritten for per-Claim timing, fixed passes, the final check's reruns and fix Claims, and
    # Adversarial review at the end; the per-claim bound stays one uninterrupted attempt.
    COST_PAIRS = (
        ("reference.md#Cost", "reference.zh-TW.md#成本",
         "in one uninterrupted attempt in a session, with K the Stop threshold, a plan with N claims, S of them "
         "Security-critical, makes at least 1 + 2N + S automatic calls and up to about K³ + K(K+1)N + KS, since a claim "
         "makes at most K(K+1) (up to K verification calls, between which up to K − 1 fixes each get up to K code "
         "reviews, plus up to K code reviews before the first verification), a Security-critical claim at most "
         "K(K+1) + K (also up to K Adversarial reviews, once at the end, where a BROKEN is recorded rather than fixed), "
         "and the plan reviews and the final check's fixes at most K³ together (up to K plan reviews, and up to K − 1 "
         "fixes in a row before the final check stops, each getting up to K(K+1) code review and verification calls in "
         "the claim that caused the failure or in a fix claim).",
         "在一個 session 內一次不中斷的完成過程中，停止門檻為 K 時，一份有 N 個 claim、其中 S 個是安全關鍵 claim 的計畫，"
         "至少自動呼叫 1 + 2N + S 次，最多約 K³ + K(K+1)N + KS 次，因為每個 claim 最多 K(K+1) 次（最多 K 次驗證，其間最多 "
         "K − 1 次修正各最多 K 次程式碼審查，再加上第一次驗證前最多 K 次程式碼審查），安全關鍵 claim 最多 K(K+1) + K 次"
         "（再加上最後一次執行的最多 K 次對抗式審查，那裡的 BROKEN 只記錄、不修正），計畫審查與最終檢查的修正合計最多 K³ 次"
         "（最多 K 次計畫審查，加上最終檢查停下前連續最多 K − 1 次修正，每次修正在造成失敗的 claim 或修正用的 claim 中最多 "
         "K(K+1) 次程式碼審查與驗證）。"),
        ("reference.md#Cost", "reference.zh-TW.md#成本",
         "At the default K = 2 that is, in one uninterrupted attempt, at most 6 calls per claim, 8 per Security-critical "
         "claim and about 8 + 6N + 2S per plan; at K = 10 it is 110, 120 and about 1000 + 110N + 10S.",
         "預設 K = 2 時，一次不中斷的完成過程中每個 claim 最多 6 次、安全關鍵 claim 最多 8 次，整份計畫約 8 + 6N + 2S 次；"
         "K = 10 時則是 110 次、120 次與約 1000 + 110N + 10S 次。"),
        ("reference.md#Cost", "reference.zh-TW.md#成本",
         "A re-review you choose in the decision at the end adds the calls of the reviews you choose, and when it changes "
         "the code, the final check runs again.",
         "你在最後的決定中選擇重審時，選擇的審查會再增加呼叫，若重審改動了程式碼，最終檢查也會再執行。"),
    )
    PREVIEW = {
        "preview.md": (
            "Under the [code review](code-review.md), [outcome verification](outcome-verification.md) and [adversarial "
            "review](adversarial-review.md) procedures, in one uninterrupted attempt, a Claim makes at most K(K+1) "
            "automatic calls (up to K verification calls, between which up to K − 1 fixes each get up to K code reviews, "
            "plus up to K code reviews before the first verification), a Security-critical claim at most K(K+1) + K "
            "(also up to K Adversarial reviews, once at the final commit, where a BROKEN is recorded rather than fixed), "
            "and a Plan with N Claims of which S are Security-critical about K³ + K(K+1)N + KS (counting up to K plan "
            "reviews and up to K − 1 fixes in a row before the final check stops, each fix getting up to K(K+1) code "
            "review and verification calls in the Claim that caused the failure or in a fix Claim).",
        ),
    }
    # The three residual risks in both READMEs, as earlier tickets stated them.
    README_RISKS = {
        "reference.md#Dispatch record": (
            "Main takes the dispatch record as written, so an edit to it, by repository code a review or the final check "
            "runs or by a person, changes which passes and results main believes; cc-feather does not defend against "
            "that.",
        ),
        "reference.zh-TW.md#派工紀錄": (
            "主 Agent 照紀錄所寫的內容採信，所以有人或審查、最終檢查執行的儲存庫程式碼修改它，就會改變主 Agent 相信哪些通過"
            "與結果；cc-feather 不防範這一點。",
        ),
        "reference.md#Final check": (
            "Repository code a check runs controls its own output, so it can make a check pass that should fail, hide "
            "that a check ran fewer tests, or make a failure point at the wrong claim; the last only misdirects a fix, "
            "after which the check runs again.",
            # Delegation rule conflicts ticket 01 (O2).
            "A fix claim is classified as Security-critical by what it changes, and main still adds it without asking: a "
            "Security-critical fix claim gets no plan review, security analysis or Adversarial review, and main "
            "discloses it at the end with its problem, a summary of the fix and that it had no Adversarial review, so "
            "you decide whether to land with it.",
        ),
        "reference.zh-TW.md#最終檢查": (
            "檢查所執行的儲存庫程式碼掌控自己的輸出，所以它可以讓該失敗的檢查通過、隱藏檢查少跑了測試，或讓失敗指向錯誤的 claim；"
            "最後這種只會讓修正找錯對象，修正之後檢查會再執行一次。",
            "修正用的 claim 依它改動的內容判定是否屬於安全關鍵，主 Agent 仍不先問你就加入：屬於安全關鍵的修正用 claim 沒有計畫"
            "審查、安全分析或對抗式審查，主 Agent 會在最後揭露它，附上問題、修正摘要以及它沒有經過對抗式審查，由你決定是否帶著它"
            "合併。",
        ),
    }

    # Acceptance item 18: the replaced statements: the list built only from this session's review results, unscoped, and
    # the cost explanation that counted fixes after a BROKEN.
    REPLACED = {
        LABEL: ("Main builds the list from the review results it received in this session",),
        "CONTEXT.md#Accept and land": ("Main builds the list from the review results it received in this session",),
        "reference.md#Accept and land at the end": ("Main builds the list from the review results it received in this session",),
        "reference.zh-TW.md#最後一次決定接受並合併": ("。主 Agent 依它在這個 session 收到的審查結果建立清單",),
        "reference.md#Cost": ("K³ + K² + K", "fixes after a BROKEN each get", "14 per Security-critical claim",
                              "K + K(K+1)N + K³S"),
        "reference.zh-TW.md#成本": ("K³ + K² + K", "BROKEN 後的修正各最多", "安全關鍵 claim 最多 14 次", "K + K(K+1)N + K³S"),
        "preview.md": ("K³ + K² + K", "fixes after BROKEN each get", "K + K(K+1)N + K³S"),
        "README.md": ("or K³ + K² + K for a Security-critical claim",),
        "README.zh-TW.md": ("安全關鍵 claim 最多 K³ + K² + K 次",),
        "reference.md": ("or K³ + K² + K for a Security-critical claim",),
        "reference.zh-TW.md": ("安全關鍵 claim 最多 K³ + K² + K 次",),
    }

    def new_pins(self):
        pins = {}
        for group in (self.DECISION, self.S3, self.S6, self.NOT_CHECKED, self.TICKETS, self.CARRIED, self.OFF,
                      self.CONTEXT, self.ADR, self.PREVIEW):
            for place, sentences in group.items():
                pins.setdefault(place, []).extend(sentences)
        pins.setdefault("ADR 0008", []).append(self.ADR_0008_NOTE)
        pins.setdefault("ADR 0013", []).append(self.ADR_0013_NOTE)
        for english_place, chinese_place, english, chinese in self.README_PAIRS + self.COST_PAIRS:
            pins.setdefault(english_place, []).append(english)
            pins.setdefault(chinese_place, []).append(chinese)
        return pins

    def assert_pairs(self, pairs):
        for english_place, chinese_place, english, chinese in pairs:
            for place, sentence in ((english_place, english), (chinese_place, chinese)):
                with self.subTest(place=place, sentence=sentence[:40]):
                    self.assert_whole_sentence(sentence, self.source(place))

    def test_the_decision_at_the_end_asks_once_from_the_dispatch_record_and_mains_observations(self):
        self.assert_pinned(self.DECISION)

    def test_s3_reading_sets_are_confirmed_before_the_decision(self):
        self.assert_pinned(self.S3)
        # The confirmation comes before the list is built and the user is asked.
        text = self.source(self.LABEL)
        self.assertLess(text.index(self.S3[self.LABEL][0]), text.index(self.DECISION[self.LABEL][2]))

    def test_s6_an_unresolved_blocking_finding_is_listed_under_its_claim_and_needs_accept_and_land(self):
        self.assert_pinned(self.S6)

    def test_item_14_is_one_list_in_review_state_and_both_readmes(self):
        self.assert_pinned(self.NOT_CHECKED)
        self.assertEqual(self.source(self.LABEL).count("What this flow does not check is:"), 1)
        for place in self.ACCEPT:
            with self.subTest(place=place):
                text = self.source(place)
                self.assertEqual(text.count("What this flow does not check is:" if place.startswith("reference.md")
                                            else "這個流程不檢查的事項是："), 1)

    def test_tickets_are_set_to_done_only_after_the_decision_in_auto(self):
        self.assert_pinned(self.TICKETS)

    def test_the_carried_notes_are_resolved(self):
        self.assert_pinned(self.CARRIED)
        # The Follow-up record stays data the decision never relies on, in review state and the glossary.
        self.assertIn("Accept and land never relies on it.", self.source("CONTEXT.md#Follow-up record"))
        self.assertIn("and Accept and land never relies on it.", self.source("review-state.md#Follow-up record"))

    def test_off_keeps_todays_accept_and_land_at_the_end_of_the_plan(self):
        # Fails if off loses today's decision, asked at today's time with its list built only from this session's
        # review results, or if the auto rules stop being scoped to auto.
        self.assert_pinned(self.OFF)
        self.assert_pinned(self.OFF_KEPT)
        text = self.source(self.LABEL)
        self.assertLess(text.index(self.OFF[self.LABEL][0]), text.index(self.DECISION[self.LABEL][0]))
        for sentence in self.DECISION[self.LABEL][1:]:
            with self.subTest(sentence=sentence[:40]):
                self.assertGreater(text.index(sentence), text.index(self.DECISION[self.LABEL][0]))

    def test_glossary_states_the_decision_at_the_end(self):
        self.assert_pinned(self.CONTEXT)

    def test_adr_0015_records_the_decision_at_the_end_and_amends_adr_0008_and_adr_0013(self):
        self.assert_pinned(self.ADR)
        text = self.source("ADR 0015")
        self.assertEqual(text.count(f"\n## {self.PART}\n"), 1)
        # This part follows ticket 05's part.
        self.assertLess(text.index(f"\n## {DispatchRecordTests.PART}\n"), text.index(f"\n## {self.PART}\n"))
        lines = self.source("ADR 0008").splitlines()
        self.assertIn(self.ADR_0008_NOTE, lines)
        self.assertEqual(sum(line.startswith("(Amended by ADR 0015:") for line in lines), 1)
        lines = self.source("ADR 0013").splitlines()
        self.assertIn(self.ADR_0013_NOTE, lines)
        # The notes of tickets 01, 03 and 04 keep their own lines.
        for prefix in ("(Amended by ADR 0015:", "(Further amended by ADR 0015:", "(Also amended by ADR 0015:"):
            with self.subTest(prefix=prefix):
                self.assertEqual(sum(line.startswith(prefix) for line in lines), 1)
        # The note sits in ADR 0013's part on the single Accept and land decision.
        part = self.source("ADR 0013").split("\n## A single Accept and land decision\n", 1)[1].split("\n## ", 1)[0]
        self.assertIn(self.ADR_0013_NOTE, part.splitlines())

    def test_adr_0015_states_every_rejected_option_and_the_three_residual_risks(self):
        text = self.source("ADR 0015")
        for phrase in self.REJECTED + self.RESIDUAL_RISKS:
            with self.subTest(phrase=phrase[:50]):
                self.assertIn(phrase, text)

    def test_both_readmes_explain_the_decision_at_the_end(self):
        self.assert_pairs(self.README_PAIRS)

    def test_both_readmes_explain_the_cost_of_this_flow(self):
        self.assert_pairs(self.COST_PAIRS)
        self.assert_pinned(self.PREVIEW)
        # The stated bounds agree with the per-step counts they are derived from, and the K = 2 and K = 10 examples
        # with them.
        for k in range(2, 11):
            with self.subTest(k=k):
                claim = k + (k - 1) * k + k
                self.assertEqual(claim, k * (k + 1))
                self.assertEqual(k + (k - 1) * claim, k ** 3)
        self.assertEqual((2 * 3, 2 * 3 + 2, 2 ** 3, 2), (6, 8, 8, 2))
        self.assertEqual((10 * 11, 10 * 11 + 10, 10 ** 3, 10), (110, 120, 1000, 10))

    def test_both_readmes_state_the_three_residual_risks(self):
        self.assert_pinned(self.README_RISKS)

    def test_the_replaced_statements_are_gone(self):
        # Split-test-guards ticket 02 (Acceptance 02.1): a phrase gone from a whole delegation rule file is gone from
        # every delegation rule file and entry point; one gone from a block keeps its block scope.
        scope = feather_support.rule_scope_texts(normalise=True)
        for place, phrases in self.REPLACED.items():
            text = self.source(place)
            for phrase in phrases:
                with self.subTest(place=place, phrase=phrase[:60]):
                    self.assertNotIn(phrase, text)
                    if feather_support.is_delegation_rule_file(self.PATHS.get(place, "")):
                        feather_support.assert_absent_in_scope(self, phrase, texts=scope)

    def tagged_place(self, place, allow_absent=False):
        """The whole file behind a place at the tag; this ticket's ADR part included. A delegation rule file is read
        under its TAGGED_PATHS name, as tagged describes."""
        if place.partition("#")[0] in TAGGED_PATHS:
            return self.tagged(place, allow_absent=allow_absent)
        return self.tagged(place, self.PATHS[place.partition("#")[0]])

    def test_every_new_pin_fails_on_the_v0_25_0_text(self):
        for place, sentences in self.new_pins().items():
            # Only new text is checked absent, so the file may be absent at the tag.
            text = self.tagged_place(place, allow_absent=True)
            for sentence in sentences:
                with self.subTest(place=place, sentence=sentence[:60]):
                    self.assertFalse(sentence in text, f"{place} already said this at {self.TAG}")

    def test_every_absence_pin_matches_the_v0_25_0_text(self):
        for place, phrases in self.REPLACED.items():
            text = self.tagged_place(place)
            for phrase in phrases:
                with self.subTest(place=place, phrase=phrase[:60]):
                    self.assertIn(phrase, text)

    def test_off_keeps_the_sentences_it_had_at_v0_25_0(self):
        # The sentences off keeps are today's text, unchanged since the tag.
        text = self.tagged_place(self.LABEL)
        for sentence in self.OFF_KEPT[self.LABEL]:
            with self.subTest(sentence=sentence[:60]):
                self.assertIn(sentence, text)


if __name__ == "__main__":
    unittest.main()
