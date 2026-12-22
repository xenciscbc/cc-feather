# A Peer session may implement a Claim, but its own review is never a pass

The user often has a Codex session open on the same project, reachable through the `ai-mcp` server, and wants to hand it tickets to implement and review. Delegation routed work only to the cc-feather roles, whose definitions, tools and limits cc-feather installs. A Peer session has none of these: it runs under its own instructions and permissions, and main reaches it only by messages.

The user decided (2026-12-22; the [spec](../specs/codex-peer-sessions.md) carries the requirements) that a Peer session may take the executor's place for a Claim when the user asks for it. It implements the ticket, reviews and fixes its own work, and reports. That review is an extra layer: it is never APPROVED, CONFIRMED or HELD and changes no count. Main compares the working tree with the state before the assignment, reads the whole change before it runs or commits any of it, and is the one who commits it, and the Claim then gets the reviews and gates its Review level has for any other Claim. Findings go back to the same Peer session. A Security-critical claim stays with security-executor, and a Resource-risk claim is not assigned either.

## Considered Options

- **Count the Peer session's review as the Code review**: it would save a step, but the session that wrote the code would be judging it, and main cannot see how the review was done.
- **Only consult Codex, never let it write**: `/ask-codex` already does this, and it does not move any implementation work.
- **Let the Peer session commit**: a linked worktree's Git data lies outside the worktree, where its sandbox may refuse to write, and changes would enter history before main had compared them.
- **Let main choose a Peer session on its own**: the session is the user's, may be busy with other work and spends its own quota.

## Consequences

At `standard` and `light`, a ticket a Peer session implements is reviewed twice, once by its author and once independently; at `off` only its author reviews it, unless the user asks for more. Review work on our side is not saved, though it should find less. Main ends its turn while it waits, so an assignment can outlive the conversation, and its state is kept in the Dispatch record or the Active handoff; without either it may be lost, which main says before assigning.

The limits main puts in the message are instructions, not enforcement: main finds a change outside the ticket's files, or a commit, only afterwards and only where its workspace reads show it. Those reads cover the session's own checkout, the ignored instruction files main loads and the local Git configuration too, but not other ignored files, other refs or anything outside the repository. Messages pass through the ai-mcp server, whose storage cc-feather does not control, so they carry no secrets or exploit steps.
