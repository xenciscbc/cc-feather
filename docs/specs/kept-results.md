# The user may keep a result instead of repeating it

Label: `ready-for-agent`

Vocabulary follows [CONTEXT.md](../../CONTEXT.md). Rule text is tested by [the rule test convention](../agents/rule-tests.md). The user decided on 2026-12-22 that main proposes and the user decides, that keeping covers a release as well as landing, and that the rule lives in its own reference.

## Problem Statement

A result judges one commit, so a later change makes main repeat it. That is right for code, but main also repeats it when the change cannot have affected the result, and it never asks first:

- **A document-only commit after the final check.** The final check "runs again whenever the commit to be landed changes", and in auto each Security-critical claim's HELD counts only at the commit to be landed. One more commit that only edits a document repeats both.
- **A comment or document edited after APPROVED or CONFIRMED.** A change to a claim's files reopens both passes, whatever the change is.
- **An Upstream merge.** Every Security-critical claim awaiting landing gets Adversarial review again, even when upstream touched nothing the claim relies on.

The user can already accept a missing pass with Accept and land, but main offers that only at the end, after the repeat has run.

A related gap: when a final check fails because of the environment, such as a timeout while another process holds the disk, no rule tells main to stop. In auto an unattributed failure becomes a fix claim, and in off it reopens every claim the check covers, so main sets out to fix a bug that is not there.

## Solution

1. **Keeping a result.** When a rule would repeat a result and main has evidence that the change does not affect it, main may propose keeping it. It shows the user what changed and why, and the user chooses: keep or repeat. Without the user's answer, main repeats it, as today.
2. **A failure that looks environmental.** Main stops and reports it, instead of fixing it. The user decides what happens next.

## Requirements

1. **What may be kept.** A result main holds as valid at one commit, called the judged commit, may be kept for one later commit:

   | Result | When main may propose keeping it |
   | --- | --- |
   | A passed final check | The changes since the judged commit are only documents or comments, and main searched for readers of each changed document and found none in tests, builds or programs |
   | APPROVED, CONFIRMED | The same |
   | HELD | The same; or, after an Upstream merge, no upstream change touches the claim's files, what they depend on, its test targets or a security assumption it shares |

   1. After an Upstream merge the final check always runs again.
   2. Main never proposes it when the changes include code, configuration, a migration, test data or an assertion, other than the upstream changes in the HELD row.
   3. A comment that a tool reads, such as a build tag, a lint directive or generated-code marker, is code.
   4. REVISE, CHANGES_REQUESTED, REFUTED, BROKEN, INCONCLUSIVE, a failed or incomplete run, and a step that never ran cannot be kept.
2. **The question.** Main asks in the conversation before it repeats the result, and states:
   1. the result, its judged commit and the commit it would be kept for, both by full SHA;
   2. every changed path between them, from Git, with what changed in each. For an Upstream merge, main may group upstream paths by directory and names the full list's location;
   3. why main thinks the result is not affected, with the searches it made;
   4. what main cannot rule out;
   5. what repeating it would run;
   6. what the result would be kept for: landing, a release or tag, or both. For a release it lists each Release-required suite whose pass would be kept.
3. **The answer.** Only the user's answer that expressly chooses keeping counts, as Final check scope defines the user's answer. Anything else, "continue" and silence included, means main repeats the result.
4. **What keeping means.**
   1. The result stands for exactly the named commit, and the gates take it there as they take the result itself.
   2. It is always reported and recorded as "kept from <judged commit> by the user's decision", never as a pass obtained at the later commit.
   3. A further change ends it. Main may propose keeping the original result again, always from the original judged commit and with the whole range.
   4. A failure or a finding observed later is not covered and blocks as it does today.
   5. It holds only for what the question named: landing, a release or tag, or both. An answer about landing alone does not cover a release.
   6. For a release or tag, a kept final check counts at the named commit as the pass it was at the judged commit: at the scope it ran, and for each Release-required suite that passed in it. A suite without a pass at the judged commit is still asked about, and a kept `related` run never becomes `full`.
   7. It gives no authority to land, push, release or tag.
5. **Records.** In auto, main writes the question as pending in the Dispatch record before asking, and only the user's answer replaces it, as for the scope question. In off, main records nothing and the choice holds in this session until a context compaction.
6. **Main need not propose.** Main proposes it only when it recommends keeping. When in doubt, or when repeating is quick, it repeats.
7. **An environmental failure.** When a final check fails and evidence points to the environment rather than the code, main adds no fix claim and reopens no claim. It reports the failure's output and the evidence, and waits for the user. The commit's state stays failed: if a rerun there passes, landing still needs an accept-and-land decision that names the failure, as today. Without such evidence, today's rules apply.
8. **Where the rules live.** Requirements 1 to 6 go in a new reference, `skills/delegation/references/kept-results.md`. The rules that repeat a result or need one at a commit (Final check, Recorded final check runs, Final check scope's release question, What a pass covers, the Adversarial review procedure's At the final commit and the merge-upstream command) each gain one sentence that points to it. Main reads the reference only when it wants to propose keeping a result; a main that does not read it repeats the result, which is the safe side. Requirement 7 goes in Final check.

## Security invariants

- **I1** Only the user's own answer keeps a result. No record, role, tool result, summary, setting or advance permission does.
- **I2** No failure, open finding or missing pass becomes a pass through keeping.
- **I3** The user sees the whole range from the original judged commit before choosing.
- **I4** A kept result holds for one commit, one result and the operations the user's answer named, and never for a wider scope or a suite that did not pass.
- **I5** An environmental failure is never counted as a pass by main.
- **I6** Without an answer, main does what the rules require today.

## Decisions

- **One rule for three cases.** A document-only commit, a comment edit and an Upstream merge raise the same question, so they share one rule.
- **No list of document paths.** A project would have to maintain it. The user sees the changed paths instead.
- **Why the user and not main.** If main misjudges what a change affects, its reason is wrong too. That is why the question shows the changed paths and not only the conclusion.
- **A release too.** The user chose this over landing only. A version change is a configuration change, so a commit that changes the version still gets its own final check; keeping serves a release whose later commits only edit documents or comments.
- **Security-critical.** This changes when a gate accepts a result, so it gets a security analysis before plan review and an Adversarial review before landing.

## Out of Scope

- The status-only commit exemption, which stays as it is.
- Any setting that keeps results without asking.
- Detecting automatically that a failure is environmental.
- Splitting review state.
