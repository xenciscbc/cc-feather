# Testing rule text

How to test the rules cc-feather ships: the Markdown under `skills/` and `templates/`. This document is the only owner of the convention; other documents point to it.

- **Default.** Rule text is not pinned word for word. The diff and its code review show what changed; a test that repeats a sentence shows only that it did not.
- **What a rule test checks.**
  - A labelled block or section exists.
  - A pointer names a file and part that exist.
  - A rule stands once, at its owner.
  - A forbidden or removed statement is absent.
  - The exact strings a program reads and the exact commands main runs are there.
- **Critical clauses.** A critical clause is the shortest part of a rule that states who may authorise something, an exception to a gate, or what a failure or a missing answer means, and whose reversal would let main do something the rule forbids. Pin it verbatim, once in each rule sentence that states it. The pin is the shortest text that would survive neither the clause's reversal nor the loss of a condition that limits it, such as the commit, the session or whose answer counts. The test names the wrong rule it would catch; do not write a pin that cannot name one.
- **Documents for users.** Do not pin the READMEs, the setup document, the references under `docs/` or the glossary by sentence. A test may check that a topic is present in both languages, and that a known wrong statement is absent.
- **One-time evidence.** Show once, in the Claim's report, that a new test fails on the old text or that the rest of a rule did not change. Do not keep a test that compares with an old tag.
- **Specs and reviews.** A spec or ticket that changes rule text cites this document instead of asking for whole-sentence pins. An unpinned sentence is a blocking finding only when the finding names the critical clause and the wrong rule that would pass. A harmless rewording that no test catches is not a gap.
- **Existing tests.** Tests written before this convention keep working, and only a Plan that says so moves them. A Claim that must change such a test for its own edit may move that test to the convention. A Claim that moves, narrows or removes a rule test lists in its report each critical clause that test covered, with the test that covers it afterwards. A clause left uncovered without a stated reason is a blocking finding.
