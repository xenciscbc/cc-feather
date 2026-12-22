# The user may decide not to repeat a passed step, which is then not run rather than passed

A result judges one commit, so main repeats it after any later change. That is right for code, but main also repeated a final check and every HELD after a commit that only edited a document, reopened APPROVED and CONFIRMED after a comment edit while dependent Claims waited, and attacked every Security-critical claim again after an Upstream merge that touched nothing it relies on, and it never asked first. Accept and land already lets the user accept a step that was not run, but main asked for it only at the end, after the repeat had run, and it does not let a dependent Claim start. [ADR 0026](0026-a-status-only-commit-needs-no-final-check-and-a-release-outside-the-plan-asks-first.md) deferred carrying a pass to a documentation-only commit. A related gap: no rule told main to stop when a final check fails because of the environment, so main set out to fix a defect that was not there.

The user decided (2026-12-22, after a security analysis of the first draft and a second opinion; the [spec](../specs/kept-results.md) carries the acceptance and the security invariants I1 to I8), in off and in auto:

- **Main proposes, the user decides.** Before main repeats a passed final check, APPROVED, CONFIRMED or HELD only because of later changes that edit nothing a tool, test or model acts on, it may propose not repeating it, one item for each step, showing every changed path since the commit the step judged and what it cannot rule out. Only the user's own answer that expressly chooses it for that step, given after main stated the item, makes the No-repeat decision; without it main repeats the step.
- **Not run, never passed.** Under the decision a final check or HELD is recorded as not run at the named commit, and the user accepts it in the decision at the end of the Plan. It holds for that commit and the named operation, landing, a release or tag, or both, and a further change ends it.
- **APPROVED and CONFIRMED are not reopened by the named edit.** They stay judgements of the commit they judged, so a dependent Claim goes on.
- **What it never does.** It excuses no failure, finding or other verdict, never replaces a HELD a Security-critical claim never had, and gives no authority to land, push, release or tag. The final check always runs again after an Upstream merge.
- **A release outside the Plan keeps its own question.** The one exception is the commit that landed the Plan's work, when the decision made for it before landing names the release or tag too.
- **An accepted missing pass no longer holds a push after an Upstream merge**, when the user accepted it at the commit being pushed in the decision at the end of the Plan.
- **An environmental failure stops main.** A failing check whose evidence points to the environment is not fixed and reopens no Claim: main reports it and the user chooses to run it again, handle it as a defect or accept and land naming it. The commit stays failed.

The rule is the [no-repeat reference](../../skills/delegation/references/no-repeat.md), which main reads only when it proposes a decision or acts on a recorded one. This amends ADR 0026 only for the landed commit named above; its reasons for not carrying a pass stand.

## Considered Options

- **Let a result count at a later commit** (the first draft, rejected): a kept pass could hide a failed commit between the two, and it contradicted about 30 rules that bind a result to its commit.
- **Record APPROVED and CONFIRMED as missing too**: every dependent Claim would stop, although they already stay valid while no change reopens them.
- **A list of document paths the project declares**: a project would have to maintain it, and the user sees the changed paths instead.
- **Let main decide**: when main misjudges what a change affects, its reason is wrong too, so the question shows the paths and the searches and not only the conclusion.
- **A setting that skips a repeat without asking**: permission given in advance would cover changes nobody has seen.

## Consequences

The end of a Plan with such a decision reads "not run, accepted by the user", not "passed". A project whose product is Markdown, such as this one, can rarely use it, because tests or a model read its documents. Committing documents before the final check avoids most repeats.

Residual risk the user accepts with each decision: main judges which text a tool, test or model acts on, so a reader its searches miss, an environment change it does not know of or a check that reads the commit's identity can make the step's result differ at the named commit, and nothing runs there to show it. In auto main takes the Dispatch record as written, so an edit to it can add a decision the user never made. Whether a failure is environmental is main's judgement too, though a wrong one only makes main ask. These rules are instructions to the model, kept consistent by tests rather than enforced by a tool.
