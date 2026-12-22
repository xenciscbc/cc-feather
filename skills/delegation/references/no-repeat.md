# No-repeat decision

This reference owns the No-repeat decision: the user's decision, in off or in auto, that main does not repeat a passed final check, APPROVED, CONFIRMED or HELD only because of a later change that does not affect it. The judged commit is the commit the run or call itself judged, never one a decision was made for. Main first reads [review state](review-state.md) in full, as its Reading it says.

## When main may propose it

- **What qualifies.** Main proposes it only when it recommends it, and only when every change since the judged commit, or for APPROVED and CONFIRMED every change that reopens them, edits only text in documents or comments that no tool, test or model acts on. Text that one of them acts on does not qualify, whatever its file type: a build tag, a lint directive, a generated-code marker, the Test suite catalogue, a claim's reading set, project instructions, rule, prompt or skill text the project ships, and text a claim's acceptance or security invariant is about. Nor does an added, deleted or renamed file or a mode, symlink or submodule change.
- **Looking for readers.** Main searches for each changed file's name, path and parent directories, and for code that lists or globs a directory or file type that includes it. When main cannot rule out a reader, or knows that the environment the result depended on changed, it repeats the step.
- **After an Upstream merge.** The final check always runs again, and APPROVED and CONFIRMED stay only through the Integration report. Main may propose it for a HELD only when that report has its READY and the user's approval and shows no upstream change or conflict resolution that touches the claim's files, what they depend on, its test targets or a security assumption it shares, none of these unknown; What qualifies then applies to every other change since the judged commit.
- **Failures and scope.** Main never proposes it for a step that did not pass, or when the same step failed or returned another verdict at the judged commit or any commit since. A final check counts as passed only when its commit's state is passed and its scope covers what the operation needs, `full` for a release or tag.
- **Steps that need each other.** In auto, main never proposes not repeating the final check while a Security-critical claim awaiting landing, other than a fix claim, has no HELD that the same message also proposes not to repeat, and when the user has any of those HELDs repeated, the final check runs too. In off, main does not propose it for APPROVED or CONFIRMED of a Security-critical claim, whose Adversarial review needs both at the same commit.
- **Releases.** A release outside the plan, as review state's Final check defines it, keeps its own question and gets no No-repeat decision for its final check. A decision made before landing for the commit that lands the plan's work, naming the release or tag too, holds for its tag, and main does not ask about the final check there again.

## The question and the answer

- **The question.** Before main repeats the step, it asks in the conversation, each step of each claim as its own item, stating:
  - the step, its result, the judged commit and the commit the decision is for, both by full SHA; for a final check also its scope, the run's time and each suite that would not run;
  - every changed path between the two commits, from Git, without rename detection;
  - why the step is not affected, with the searches made, and what main cannot rule out, always including an environment change and a check that reads the commit's identity;
  - what repeating it would run, and whether the decision is for landing, for a release or tag, or for both.
- **The answer.** Only the user's answer, as review state's Final check scope defines it, given after main stated the item, that expressly chooses not to repeat that step makes the decision. "Land it", "tag it", "continue", silence and permission given in advance choose nothing. A "yes" counts only when the message asked nothing else or the answer names the step.
- **No decision.** Without the decision main repeats the step under every other rule, a stop or an Execution restriction included.

## What it does

- **APPROVED and CONFIRMED.** The named edit does not reopen them, and what needs them, such as a dependent claim or outcome verification, goes on; any other change reopens them as review state's What a pass covers states. The decision at the end of the plan lists each claim it applied to, with the commit judged and the named edit's commit and changed paths.
- **The final check and HELD.** Main does not repeat the step at the named commit, whatever rule would have it do so, unless the user asks for it or for a review that needs it, and the step's state there is not run, never passed. Main lists it, with its earlier result and judged commit, in the decision at the end of the plan, and an operation the acceptance gate covers needs accept and land with it. The decision holds only for that commit and the named operation, and a further change ends it.
- **Proposing it again.** Main may do so only from the original judged commit, with the whole range.
- **What it leaves alone.** It excuses no failure and no finding, whenever observed, and gives no authority to land, push, release or tag. Each Release-required suite keeps its own question; the accept and land above covers the `landing` gate of a suite that did not run.

## Records

- **In auto.** Main writes each item as pending in the plan's dispatch record before asking, and only the user's answer replaces that mark, as review state's Final check scope states for its own pending mark.
- **In off.** Main records nothing, and the decision holds in this session until the next context compaction.
