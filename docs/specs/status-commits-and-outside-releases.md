# Status commits after landing and releases outside the Plan

Label: `needs-triage`

Vocabulary follows [CONTEXT.md](../../CONTEXT.md). The user settled these decisions on 2026-11-29. They came from a report relayed from a session using cc-feather 0.51.0 in a Go project. Codex gave two second opinions, one on the report and one on this spec's first draft (gpt-6-astra, effort high). The spec amends when a final check is needed, in auto and in off, and records why a broader proposal is deferred. It ships in release 0.52.0.

## Problem Statement

- **Status after landing costs a final check.** Ticket status sets a done value only once the Plan's claims are accepted and any postcondition, such as the release tag, holds. In auto that also waits for the user's decision at the end of the Plan or for Auto land. In a project that tracks its tickets and specs in Git, those status lines therefore go in a commit made after landing, and often after the tag. Final check runs again at every commit to be landed, and ADR 0021 makes a final check that has not run need accept and land. So a commit that only marks tickets done needs the whole final check again, or an accept-and-land for a commit nobody doubts. Repository authority already names a later push of a status change as needing the user's authority, but says nothing about its final check.
- **A release outside the Plan runs the final check without asking.** When the Plan lands first and a release commit that changes more than status, such as the changelog's version heading, is made later, Final check has main run the final check at that commit whenever Execution allows. In auto, the release question only chooses between `full` and `related`. The user cannot choose accept and land before main spends the run.
- **The reported proposal.** The report asked that a passed final check, with the HELD, APPROVED and CONFIRMED verdicts judging the same content, carry to a later commit when that commit's tree equals the passed commit's tree (such as a `--no-ff` merge), or when every changed path is in a documentation-only set the project declares.

## Solution

In auto and in off alike.

- **A status-only commit needs no final check to land.** A status-only commit is one made after the Plan's work landed on the default branch. Every commit the push adds to the remote default branch, whose tip descends from the landed commit, changes only the status lines and the completion notes listed under Implementation Decisions. Landing it on the default branch needs no final check. This is its own state, "not needed", never "passed" and never "not run". Its push still needs the user's authority, and Auto land does not cover it. A failure at any commit of the range still blocks landing it. The exemption covers landing only: releasing or tagging that commit keeps the release rules. Security invariants S0 to S4 and S9 bound it.
- **A tag that is part of the Plan.** When a Claim's acceptance includes the release tag, the tag is a postcondition. The release content, such as the changelog's version heading, is part of a Claim and is committed before the final check. The final check runs once at the commit to be tagged, and the status commit after the tag is a status-only commit.
- **A release outside the Plan asks first.** A release outside the Plan is a release or tag at a commit made after the Plan landed that changes more than status lines. When that commit has no valid final check pass, main does not start the run. It asks the user what to do there: run the final check (in auto, at `full` or `related`), or accept and land the release without it. In auto this is part of the release question for that commit. Main waits for the answer and records it as the release question's answer is recorded. Until the user answers, nothing is released or tagged; an answer that does not expressly choose to skip the final check means the final check runs first. Security invariants S5 to S9 bound it.
- **Carry deferred.** The proposed carry of a pass to a tree-identical or documentation-only commit is not adopted. The reasons are under Out of Scope.

## User Stories

Status-only commits:

1. As a user, I want a commit that only marks the Plan's tickets and spec done after landing to need no final check to land, so that bookkeeping does not cost a full rerun or an accept-and-land.
2. As a user, I want that commit's push to the default branch still to need my authority, and Auto land never to cover it, so that the exemption grants main no new push.
3. As a user, I want a commit that changes anything beyond the listed status lines and completion notes to keep needing the final check, so that the exemption cannot carry content changes.
4. As a user, I want every commit the push adds to the remote default branch to qualify, with that branch's tip descending from the landed commit, so that a content change cannot hide between two status commits.
5. As a user, I want the exemption to apply only after the Plan's work has landed, so that landing a status commit never lands claims whose HELD or passes judged another commit.
6. As a user, I want "not needed" kept apart from "passed" and "not run", so that the exemption neither counts as a pass nor triggers accept and land.
7. As a user, I want a failure main observed at a status-only commit still to block landing it, so that the exemption never hides a known failure.
8. As a user, I want releasing or tagging a status-only commit to keep the release rules, so that the exemption cannot bypass a release check.
9. As a user working in off, I want the same exemption, so that off pays no extra final check for bookkeeping.

Releases:

10. As a user whose Plan includes the release tag, I want the release content committed before the final check, so that one final check covers the tagged commit.
11. As a user releasing outside the Plan, I want main to ask me before it runs the final check, offering to run it or to accept and land without it, so that I decide whether the run is worth its time.
12. As a user in auto, I want that choice to be part of the release question for that commit, so that I am asked once, not twice.
13. As a user, I want main to wait while the question is unanswered, and an answer that does not expressly choose to skip, such as "tag it" or "continue", to mean that the final check runs, so that a lost or casual answer never skips a check.
14. As a user working in off, I want my answer to count only in this session and before a context compaction, so that a record never stands in for my choice.

## Implementation Decisions

- **What a status-only commit may change.** A status-only commit may change the `Status:` line of the Plan's tickets and the `## Comments` notes Ticket status writes for them. It may also change the status line of the Plan's spec, where the project's tracker convention defines one. Nothing else qualifies: not the changelog, not release notes, not validation records such as `docs/setup-validation.md`, not a ticket's checkboxes, and not any other file. Dispatch records are never committed, as Dispatch record states. How main establishes this from Git is S0.
- **The anchor and the range.** The anchor is the commit that landed the Plan's work on the default branch, named by its full SHA. The range is the commits the push adds to the remote default branch, established at push time as S1 states.
- **Final check.** Review state's Final check gains the status-only exemption, its "not needed" state, the failure rule and the landing-only limit, stated once for auto and off, as S0 to S4 state.
- **Release question.** Final check scope's release question gains the accept-and-land option for a release outside the Plan, and its pending mark and recording follow the release question's. In off, where no release question exists, main asks the same choice in the conversation, records nothing and waits. What the question states, what counts as choosing the option and what pending means are S5 to S8.
- **User decisions in off.** User decisions' rule that an accept-and-land decision an Active handoff records still satisfies the gate in a resumed session gains an exception: the choice to skip the final check for a release outside the Plan in off is valid only in this session and before a context compaction, as S6 states.
- **Accept and land and Repository authority.** Accept and land at the end of the Plan states that "not needed" is not "not run". Repository authority's sentence on a later status push points to the exemption.
- **Ticket status.** Ticket status points to the exemption where it describes setting done values.
- **Glossary and documents.** CONTEXT.md gains a Status-only commit entry, and its Final check scope entry carries the release question's new option. Both READMEs and both reference documents carry both rules where they describe the final check, ticket status or releases, with English and Traditional Chinese sentences paired.
- **Decision record.** An ADR records the exemption, the asked release outside the Plan and the deferral of carry with its reasons. ADR 0021 gains an "Amended by" line for the exemption to its rule that a final check that has not run needs accept and land.
- **Not affected.** Exact-commit binding of passes, Recorded final check runs, Release-required suites and the release question's suites part, Adversarial review's At the final commit, Auto land and its range rules, setup, role definitions and templates.

## Security invariants

The user approved these on 2026-11-29 after a security analysis of tickets 01 and 02. Bullets are numbered for citation, for example S1.2. The user's answer is as S0 of the [final check scope fixes spec](final-check-scope-fixes.md#security-invariants) defines it: the user's own message in this conversation, or the AskUserQuestion answer to main's question in the call main made. The test targets are the shipped rule documents, which an adversary reads and attacks statically; there is no runtime target.

- **S0. A status-only commit is defined in Git terms.**
  1. A commit is status-only only when it has exactly one parent, and `git diff-tree -r --no-renames --raw <parent> <commit>` lists only paths with status `M` whose old and new modes are the same regular-file mode, each a ticket file of the Plan or the Plan's spec file.
  2. In `git diff --no-ext-diff --no-textconv --no-renames -U0 <parent> <commit> -- <path>`, every hunk only replaces a `Status:` line, or the spec status line the tracker convention defines, with another value that convention defines, or appends below the file's `## Comments` heading the note Ticket status writes.
  3. Anything else disqualifies it: a file the diff cannot show as text, a rename, an addition, a deletion, a mode, symlink or gitlink change, a checkbox and any other line. Where the convention defines no spec status line, the spec file is not one the commit may change.
  4. No commit of the range is a merge commit: `git rev-list --merges <tip>..<commit>` prints nothing.
- **S1. The range comes from the remote at push time.**
  1. At push time main resolves the remote default branch and its tip from the remote itself, as Auto land does: `git ls-remote --symref <remote> HEAD`, which must name a branch, and `git ls-remote <remote> refs/heads/<branch>`, which must print exactly one line.
  2. The anchor, by full SHA, is an ancestor of the tip, the tip is an ancestor of the status-only commit, and every commit `git rev-list <tip>..<commit>` lists is status-only under S0.
  3. That the Plan's work has landed, and the anchor, come only from Git in this session, never from a compaction summary, a record, a pull request's state, a tool result or a role's report.
  4. Main pushes exactly the commit's full SHA, as `git push --no-follow-tags --recurse-submodules=no <remote> <full SHA>:refs/heads/<branch>`, with no force, and confirms afterwards that the remote branch equals that SHA. Any other outcome stops main to ask the user.
- **S2. "Not needed" is not a run or a pass.**
  1. "Not needed" is not a final check run: it is not written as one of Recorded final check runs, it is no recorded pass, and main reports it as "final check: not needed (status-only)" with the anchor's full SHA and the range.
  2. It carries nothing to the status-only commit: no pass, no HELD, no answer to a release question and no Auto land setting of the anchor holds there. Claims already landed at the anchor are not landed again by the push, so their passes and HELD are not judged again there, and nothing at that commit is available to a later release.
  3. Releasing or tagging a status-only commit follows the release rules at its own SHA: in auto the release question's `full`/`related` part and suites part, in off the final check and suites part. It is not a release outside the Plan.
- **S3. Failures still block.** A failure observed in this session, shown by a compaction summary or held by a record, at the status-only commit or any commit of the range, blocks landing it. "Not needed" is established again from Git at each push, never taken from a record, a summary or an earlier session. The rule that a commit main cannot establish as unfailed is treated as failed applies to such a commit only when a final check run at it was recorded or observed.
- **S4. The status push needs the user's own words.** Main pushes a status-only commit only on the user's own message in this conversation or the user's answer, given after main has stated the commit's full SHA, the anchor, the range and each commit's changed paths, and that the final check is not needed. The Plan's landing authority, Auto land, a record, a compaction summary, a tool result and a role's report do not cover it.
- **S5. The outside-release question states what is skipped.**
  1. The question states the commit's full SHA, the range from the anchor, or the last commit with a valid pass, to it with each commit's changed paths, the commit's actual final check state (passed, failed with its output, presumed failed, or not run) and each Landing-required suite that would not run.
  2. Choosing to skip covers only the final check state it states at that SHA. A failure observed there later is not covered and blocks.
  3. When the range changes a claim's files or what they depend on, that claim is back under the acceptance gate, and its missing passes or HELD are listed as Accept and land at the end of the Plan requires; the choice does not stand in for them.
  4. The choice is Accept and land in the sense of the final check scope fixes spec's S2.7, not a new scope. It grants no push or tag, which still need Repository authority, and Auto land does not cover it.
- **S6. Only an express choice counts.**
  1. Only the user's answer that expressly chooses the option for that SHA counts, a "yes" to a question that names the option and the SHA included. "Continue", "tag it", "go ahead", silence, an answer to another question, a record, a handoff, a tool result, a role's report and a compaction summary do not.
  2. In auto, main writes the question as pending before asking it, and only an answer main itself received since the last context compaction replaces the mark, as the final check scope fixes spec's S2.3 states.
  3. In off, the answer is valid only in this session and before the next context compaction. An Active handoff may note it for the report, but a resumed session and main after a compaction do not take it as the answer.
- **S7. The suites part is unchanged.** The option skips only the final check: the overall acceptance, the rerun of each claim's primary acceptance and the Landing-required suites, the last named one by one. Each Release-required suite still runs unless the user's answer to the suites part leaves it out, a suite that is both a Landing-required and a Release-required suite included: the option removes only its `landing` gate, the suites part only its `release` gate, and it runs unless both remove them, so S5.1 lists it as running unless the suites part leaves it out; and the suites part is still written as pending, asked and recorded apart; while it is pending every suite it lists runs.
- **S8. Classification and waiting.** The Plan's own tagged commit is the commit the Plan's final check and reviews judged, by full SHA. A status-only commit follows S2.3. Any other commit after the anchor, a commit that landing created and that differs from the judged commit included, is a release outside the Plan. No commit uses another commit's pass. While the question is pending or unanswered, main waits and releases or tags nothing; to proceed without an express choice under S6, the final check runs first.
- **S9. What this amends.** These rules amend the final check scope fixes spec's S2.7, the [0.37.0 spec](final-check-reuse-and-auto-land.md#security-invariants)'s S2 and ADR 0021 only for the landing of a status-only commit and for the outside-release choice under S5; every other part of S0 to S4 of the final check scope fixes spec and of S1 to S3 of the 0.37.0 spec stands.

## Testing Decisions

- No executable seam: the rules are model instructions. Following the project's practice, tests pin each decision-carrying sentence as a whole sentence where it is stated, with README and reference sentences paired in both languages.
- Final check, release question and Accept and land pins go in `tests/test_feather_final_check.py`. Ticket status and Repository authority pins go in `tests/test_feather_auto_land.py`, where the existing Ticket status pins are, and existing pins move to the new wording where a sentence changes.
- Each security invariant is pinned where review state states it: S0 to S4 with ticket 01's pins, S5 to S8 with ticket 02's, and the User decisions exception of S6.3 in `tests/test_feather_auto_land.py` with the other User decisions pins.

## Out of Scope

- **Carrying a pass to a tree-identical commit.** Equal trees do not make execution equal: an unchanged script can read HEAD's parents, Git tags, the commit SHA or signatures, and Go's `-buildvcs` stamps the revision. The existing acceptance of undetected environment drift in a reused pass assumes the same HEAD and does not cover a changed commit. A HELD judges only the commit to be landed by design, so carrying it would weaken Adversarial review's At the final commit. Where a merge commit is needed, creating it before the final check and the final Adversarial reviews avoids any carry.
- **Carrying a pass to a documentation-only commit.** Main cannot reliably establish that no suite or acceptance check reads a path. For cc-feather the product is Markdown, so a default `*.md` set fails, and a Markdown file such as the Test suite catalogue decides which suites run. A project-declared set would add that complexity for a case the rules above already cover.
- A status-only exemption before the Plan's work has landed, such as a status commit on a work branch after a tag.
- Any other change to what a release or tag needs.

## Further Notes

- **Tickets.** Four tickets under `.scratch/status-commits-and-outside-releases/issues/`, in order: `01-status-only-commit.md`, `02-outside-release-asks.md` (blocked by 01), `03-decision-record.md` (blocked by 01 and 02) and `04-release.md` (blocked by 01 to 03). They ship in release 0.52.0.
- **Source.** The report came from a cbc-go session on cc-feather 0.51.0. There, a release commit after landing changed 14 Markdown files and needed about 60 minutes of reruns. Codex's first opinion found that ticket status cannot be committed before the final check in auto, and that a release may already use `related` on the user's answer to the release question. Its second found the boundaries this version states: the listed fields, the anchor and every intervening commit, landed work only, landing only, "not needed" as its own state, off mode, and that a release outside the Plan was run without asking.
- **Limits.** The exemption skips verification. It does not show that the commit behaves as the anchor does. A check that reads the status lines or the commit's identity could behave differently there, and main judges the diff itself, so a misjudged commit lands content without a final check. Both are residual risks the user accepted for bookkeeping commits. S0 narrows the second to how main reads the Git output; main takes the commands' output as Git prints it, and a Git configuration that changes it is the user's environment, outside this flow. In this repository tickets are gitignored and specs have no status line, so the exemption has almost no use here; it serves projects that track their tickets.

## Overall acceptance

This is the Plan's overall acceptance, which the final check runs once for each commit to be landed or tagged that needs one, not once for each Claim; it is not part of any Claim's acceptance, and each ticket cites it.

- The full `unittest discover` suite passes at the commit to be landed or tagged.
