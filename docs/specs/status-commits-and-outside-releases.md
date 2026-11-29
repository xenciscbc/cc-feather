# Status commits after landing and releases outside the Plan

Label: `needs-triage`

Vocabulary follows [CONTEXT.md](../../CONTEXT.md). The user settled these decisions on 2026-11-29. They came from a report relayed from a session using cc-feather 0.51.0 in a Go project. Codex gave two second opinions, one on the report and one on this spec's first draft (gpt-6-astra, effort high). The spec amends when a final check is needed, in auto and in off, and records why a broader proposal is deferred. It ships in release 0.52.0.

## Problem Statement

- **Status after landing costs a final check.** Ticket status sets a done value only once the Plan's claims are accepted and any postcondition, such as the release tag, holds. In auto that also waits for the user's decision at the end of the Plan or for Auto land. In a project that tracks its tickets and specs in Git, those status lines therefore go in a commit made after landing, and often after the tag. Final check runs again at every commit to be landed, and ADR 0021 makes a final check that has not run need accept and land. So a commit that only marks tickets done needs the whole final check again, or an accept-and-land for a commit nobody doubts. Repository authority already names a later push of a status change as needing the user's authority, but says nothing about its final check.
- **A release outside the Plan runs the final check without asking.** When the Plan lands first and a release commit that changes more than status, such as the changelog's version heading, is made later, Final check has main run the final check at that commit whenever Execution allows. In auto, the release question only chooses between `full` and `related`. The user cannot choose accept and land before main spends the run.
- **The reported proposal.** The report asked that a passed final check, with the HELD, APPROVED and CONFIRMED verdicts judging the same content, carry to a later commit when that commit's tree equals the passed commit's tree (such as a `--no-ff` merge), or when every changed path is in a documentation-only set the project declares.

## Solution

In auto and in off alike.

- **A status-only commit needs no final check to land.** A status-only commit is one made after the Plan's work landed on the default branch. Every commit from the landed commit up to it changes only the status lines and the completion notes listed under Implementation Decisions. Landing it on the default branch needs no final check. This is its own state, "not needed", never "passed" and never "not run". Its push still needs the user's authority, and Auto land does not cover it. A failure main observes at it still blocks landing it. The exemption covers landing only: releasing or tagging that commit keeps the release rules.
- **A tag that is part of the Plan.** When a Claim's acceptance includes the release tag, the tag is a postcondition. The release content, such as the changelog's version heading, is part of a Claim and is committed before the final check. The final check runs once at the commit to be tagged, and the status commit after the tag is a status-only commit.
- **A release outside the Plan asks first.** A release outside the Plan is a release or tag at a commit made after the Plan landed that changes more than status lines. When that commit has no valid final check pass, main does not start the run. It asks the user what to do there: run the final check (in auto, at `full` or `related`), or accept and land the release without it. In auto this is part of the release question for that commit. Main waits for the answer and records it as the release question's answer is recorded.
- **Carry deferred.** The proposed carry of a pass to a tree-identical or documentation-only commit is not adopted. The reasons are under Out of Scope.

## User Stories

Status-only commits:

1. As a user, I want a commit that only marks the Plan's tickets and spec done after landing to need no final check to land, so that bookkeeping does not cost a full rerun or an accept-and-land.
2. As a user, I want that commit's push to the default branch still to need my authority, and Auto land never to cover it, so that the exemption grants main no new push.
3. As a user, I want a commit that changes anything beyond the listed status lines and completion notes to keep needing the final check, so that the exemption cannot carry content changes.
4. As a user, I want every commit between the landed commit and the status-only commit to qualify, so that a content change cannot hide between two status commits.
5. As a user, I want the exemption to apply only after the Plan's work has landed, so that landing a status commit never lands claims whose HELD or passes judged another commit.
6. As a user, I want "not needed" kept apart from "passed" and "not run", so that the exemption neither counts as a pass nor triggers accept and land.
7. As a user, I want a failure main observed at a status-only commit still to block landing it, so that the exemption never hides a known failure.
8. As a user, I want releasing or tagging a status-only commit to keep the release rules, so that the exemption cannot bypass a release check.
9. As a user working in off, I want the same exemption, so that off pays no extra final check for bookkeeping.

Releases:

10. As a user whose Plan includes the release tag, I want the release content committed before the final check, so that one final check covers the tagged commit.
11. As a user releasing outside the Plan, I want main to ask me before it runs the final check, offering to run it or to accept and land without it, so that I decide whether the run is worth its time.
12. As a user in auto, I want that choice to be part of the release question for that commit, so that I am asked once, not twice.
13. As a user, I want an unanswered or unclear answer to mean that the final check runs, so that a lost answer never skips a check.

## Implementation Decisions

- **What a status-only commit may change.** A status-only commit may change the `Status:` line of the Plan's tickets and the `## Comments` notes Ticket status writes for them. It may also change the status line of the Plan's spec, where the project's tracker convention defines one. Nothing else qualifies: not the changelog, not release notes, not validation records such as `docs/setup-validation.md`, and not any other file. Dispatch records are never committed, as Dispatch record states. Plan review settles the exact wording and how main establishes this from the diff of each commit.
- **The anchor.** The anchor is the commit that landed the Plan's work on the default branch, named by its full SHA. The status-only commit descends from it, and each commit from the anchor up to it qualifies on its own diff.
- **Final check.** Review state's Final check gains the status-only exemption, its "not needed" state, the observed-failure rule and the landing-only limit, stated once for auto and off.
- **Release question.** Final check scope's release question gains the accept-and-land option for a release outside the Plan, and its pending mark and recording follow the release question's. In off, where no release question exists, main asks the same choice in the conversation, records nothing and waits. While the question is pending, unanswered or answered unclearly, the final check runs.
- **Accept and land and Repository authority.** Accept and land at the end of the Plan states that "not needed" is not "not run". Repository authority's sentence on a later status push points to the exemption.
- **Ticket status.** Ticket status points to the exemption where it describes setting done values.
- **Glossary and documents.** CONTEXT.md gains a Status-only commit entry, and its Final check scope entry carries the release question's new option. Both READMEs and both reference documents carry both rules where they describe the final check, ticket status or releases, with English and Traditional Chinese sentences paired.
- **Decision record.** An ADR records the exemption, the asked release outside the Plan and the deferral of carry with its reasons. ADR 0021 gains an "Amended by" line for the exemption to its rule that a final check that has not run needs accept and land.
- **Not affected.** Exact-commit binding of passes, Recorded final check runs, Release-required suites and the release question's suites part, Adversarial review's At the final commit, Auto land and its range rules, setup, role definitions and templates.

## Testing Decisions

- No executable seam: the rules are model instructions. Following the project's practice, tests pin each decision-carrying sentence as a whole sentence where it is stated, with README and reference sentences paired in both languages.
- Final check, release question and Accept and land pins go in `tests/test_feather_final_check.py`. Ticket status and Repository authority pins go in `tests/test_feather_auto_land.py`, where the existing Ticket status pins are, and existing pins move to the new wording where a sentence changes.

## Out of Scope

- **Carrying a pass to a tree-identical commit.** Equal trees do not make execution equal: an unchanged script can read HEAD's parents, Git tags, the commit SHA or signatures, and Go's `-buildvcs` stamps the revision. The existing acceptance of undetected environment drift in a reused pass assumes the same HEAD and does not cover a changed commit. A HELD judges only the commit to be landed by design, so carrying it would weaken Adversarial review's At the final commit. Where a merge commit is needed, creating it before the final check and the final Adversarial reviews avoids any carry.
- **Carrying a pass to a documentation-only commit.** Main cannot reliably establish that no suite or acceptance check reads a path. For cc-feather the product is Markdown, so a default `*.md` set fails, and a Markdown file such as the Test suite catalogue decides which suites run. A project-declared set would add that complexity for a case the rules above already cover.
- A status-only exemption before the Plan's work has landed, such as a status commit on a work branch after a tag.
- Any other change to what a release or tag needs.

## Further Notes

- **Tickets.** Four tickets under `.scratch/status-commits-and-outside-releases/issues/`, in order: `01-status-only-commit.md`, `02-outside-release-asks.md` (blocked by 01), `03-decision-record.md` (blocked by 01 and 02) and `04-release.md` (blocked by 01 to 03). They ship in release 0.52.0.
- **Source.** The report came from a cbc-go session on cc-feather 0.51.0. There, a release commit after landing changed 14 Markdown files and needed about 60 minutes of reruns. Codex's first opinion found that ticket status cannot be committed before the final check in auto, and that a release may already use `related` on the user's answer to the release question. Its second found the boundaries this version states: the listed fields, the anchor and every intervening commit, landed work only, landing only, "not needed" as its own state, off mode, and that a release outside the Plan was run without asking.
- **Limits.** The exemption skips verification. It does not show that the commit behaves as the anchor does. A check that reads the status lines or the commit's identity could behave differently there, and main judges the diff itself, so a misjudged commit lands content without a final check. Both are residual risks the user accepted for bookkeeping commits.

## Overall acceptance

This is the Plan's overall acceptance, which the final check runs once for each commit to be landed or tagged that needs one, not once for each Claim; it is not part of any Claim's acceptance, and each ticket cites it.

- The full `unittest discover` suite passes at the commit to be landed or tagged.
