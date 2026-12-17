# Review counts are scoped to a session

Automatic review counts (plan review, code review, outcome verification) are per session: a resumed session starts a new count, because resuming requires the user. Within a session the non-reset rules stay (mode change, renamed plan, cosmetic split, different reviewer, model or wording). What crosses sessions is an unresolved verdict and the restriction it imposes, and only when an active handoff records it as plain text; the note is removed once a later call passes it or the user decides. Without such a handoff record, a resumed session carries no restriction from an earlier one.

## Considered Options

- **A fixed `審查：` segment with counts in the handoff**: carries budgets across sessions, but every update must maintain the format, the line grows, and it only protects against one extra review after a user-initiated resume.
- **No handoff record at all**: simplest, but a resumed session could commit or report a claim that was never approved.

## Consequences

A resume may run up to two more automatic calls for the same plan or claim. Restriction notes recorded in an active handoff still cross sessions, so such a claim is not committed or reported complete after a resume; an unresolved verdict that no active handoff records does not restrict a later session. The handoff runtime and record schema do not change.

(Amended by ADR 0007: the restriction now applies to landing on the default branch, release and reporting complete rather than to committing; a restricted claim may be committed before its passes.)

(Amended by ADR 0010: the two more automatic calls a resume may run are the value at the default Stop threshold of 2; the Stop threshold is now one user-configurable number from 2 to 10, and a resume starts a fresh count toward the Stop threshold in effect.)

(Amended by ADR 0015: in auto, a Plan's review state crosses sessions through its dispatch record under `.feather/dispatch/`: a resumed session, and main after a context compaction, take the Plan's READY, reading sets, passes, Adversarial review results and the user's decisions from it as if received in that session, while counts still restart in each session; in off, only an unresolved verdict an active handoff records crosses sessions, as above.)

(Amended by the [delegation rule conflicts spec](../specs/delegation-rule-conflicts.md): a session is one conversation. A conversation continued with resume or continue, and the same conversation after a context compaction, is the same session for every rule of delegation, so it keeps its counts, verdicts, passes, final check runs, session choices and execution restrictions; a new session is a new conversation, a conversation forked into a new session included, and a resumed session is a new session that takes up earlier work, such as through a handoff or a dispatch record, and starts without the earlier conversation's counts, session choices and restrictions, except what the rules already let cross sessions. Context compaction keeps its own rules. This supersedes every earlier reading of "a resume" or "on resume" as a new count, such as this ADR's own text and its ADR 0010 note, ADR 0004's consequence and ADR 0015's. The same spec changes only the wording of "the user's explicit request" as ADRs 0004, 0006 and 0010 use it, to "the user's own express request for another call", and classifies no call differently. Residual risks: an environment change between the two parts of a continued conversation is not detected, as for a reused recorded pass; main takes the continued transcript as written; and a fork main cannot tell from a continuation is treated as a continuation.)
