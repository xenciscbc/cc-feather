# Test speed-ups, fourth batch

Label: `ready-for-agent`

Vocabulary follows [CONTEXT.md](../../CONTEXT.md), which defines Plan and Claim. This spec applies one speed-up from the `/cc-feather:test-speedup` report on cc-feather's own tests of 2026-12-03 at f9a75b8, recorded in the Speed-up record under `.feather/test-speedup/`. The user picked it on 2026-12-03 ("先做 #2"); the report's other items stay undecided or declined there and are not part of this batch.

## Problem Statement

`AutoLandSettingTests` in `tests/test_feather_auto_land.py`, and `RelatedTestsSettingTests` and `GuidanceCatalogueSentenceTests` in `tests/test_feather_related_tests.py`, drive the configuration tool's install, update, setting and removal commands, whose file writes each flush with `os.fsync` (`scripts/feather_config.py`). Their setUp keeps the real flush, about 2,000 to 2,500 calls across these classes, while `FeatherConfigTests` in `tests/test_feather_config.py` already replaces it with a no-op through `skip_fsync`, because none of those tests verifies durability. The first batch measured about 1.5 ms per flush.

## Solution

The setUp of `AutoLandSettingTests` and of `RelatedTestsSettingTests` replaces the configuration tool's `os.fsync` with a no-op for each test and undoes it after the test, as `skip_fsync` in `tests/test_feather_config.py` does. `GuidanceCatalogueSentenceTests` borrows `RelatedTestsSettingTests.setUp` and needs no change of its own.

## User Stories

1. As the maintainer, I want the configuration tests outside `tests/test_feather_config.py` to skip the flush the same way, so that the suite does not pay for durability no test there verifies.
2. As the maintainer, I want every assertion, input and test name to stay as it is, so that the tests verify what they verified before.

## Implementation Decisions

- **Skipped flush (ticket 01).** In `tests/test_feather_auto_land.py`, `AutoLandSettingTests.setUp`, and in `tests/test_feather_related_tests.py`, `RelatedTestsSettingTests.setUp`, first call `self.enterContext(mock.patch.object(config.os, "fsync"))`, where `config` is the configuration tool module both files already import from `tests.feather_support`. Every test of those classes, and of `GuidanceCatalogueSentenceTests`, which borrows `RelatedTestsSettingTests.setUp`, runs with the no-op; no test there is exempt, since none calls `os.fsync` to verify it.
- **What keeps verifying the flush.** `test_replace_copies_mode_before_publish_and_preserves_original_on_failure` and `test_guidance_mode_survives_lifecycle_and_rollback` in `tests/test_feather_config.py` keep the real `os.fsync`, as `REAL_FSYNC` there states, and this spec does not change them. The rollback tests in the two changed modules that wrap the real `config._replace` keep calling it; only its flush is skipped.
- **Not affected.** Every shipped file, `tests/feather_support.py`, `tests/test_feather_config.py` and every other test module.

## Testing Decisions

- These are changes to tests, so the evidence is that the same tests pass with the same assertions: the diff changes no assertion, input or test name, and the changed modules pass.
- A test id list of the two changed modules, taken with `unittest`'s loader before and after the change, is equal.
- The Plan has one Claim and no overall acceptance apart from that Claim's, so the Claim's acceptance keeps the full suite, `python -B -m unittest discover -s tests -t .` with `FEATHER_LINK_TEST_DIR` under `J:\gotmp\`, and the final check runs it.

## Out of Scope

- Moving `skip_fsync` into `tests/feather_support.py` or sharing it between modules.
- The report's other items: in-process tool calls in the handoff and leases modules (S1, S2), process-level parallel runs (declined on 2026-12-03), and the rest, which stay in the Speed-up record.
- A time limit for the whole run (`.feather/handoffs/test-run-time-limit.md`).
- Any change to what a test verifies, its inputs or its sizes.
