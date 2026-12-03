# Test speed-ups, fifth batch

Label: `ready-for-agent`

Vocabulary follows [CONTEXT.md](../../CONTEXT.md), which defines Plan and Claim. This spec applies items S1 and S2 of the `/cc-feather:test-speedup` report on cc-feather's own tests of 2026-12-03 at f9a75b8, recorded in the Speed-up record under `.feather/test-speedup/`. The user picked both on 2026-12-03, after the measurement below, as the next batch after the fourth (`docs/specs/test-speedup-batch-4.md`, landed at 342d300). The second batch (`docs/specs/test-speedup-batch-2.md`) already moved four handoff modules and the leases modules to in-process calls; the modules here were left out of it without a recorded reason, and their subprocess calls only followed the earlier tool tests (`docs/specs/handoff-worktree-store.md`, Testing Decisions).

## Problem Statement

The handoff tests below start the handoff tool as a Python subprocess for every call, about 0.1 s of start-up and import each, although almost none of them verify the process boundary. Measured at f9a75b8 with per-test timing inside the Runner:

- `SharedBase.run_tool` in `tests/test_handoff_shared_store.py` starts the tool about 216 times per run across `tests/test_handoff_shared_store.py` (17.5 s), `tests/test_handoff_adopt.py` (17.8 s), `tests/test_handoff_history_lock.py` (14.6 s), `tests/test_handoff_unwritable_store.py` (9.9 s) and `tests/test_handoff_other_stores.py` (5.4 s).
- Module helpers start it about 78 more times: `HandoffTidyMergeTest.run_tool` in `tests/test_handoff_tidy_merge.py` (about 35), `call` in `tests/test_handoff_history_boundaries.py` (7), `LinkBase.run_tool` in `tests/test_handoff_links.py` (14), `StoreBase.run_tool` in `tests/test_handoff_store_checkout.py`, used by `RootFieldsTest` (9), and `ListingBase.handoff` in `tests/test_leases_listing.py` (13).

## Solution

These helpers call the handoff tool's entry point in the test process through `tests.handoff_in_process.call`, under the rule the second batch set: the same argument list, the same input bytes, the output decoded as the subprocess helper decodes it, the same exit-code comparison, and `storage.reset_roots()` before and after each call. The two tests whose subject is a second handle the test process holds on a file while the tool runs keep starting the tool.

## User Stories

1. As the maintainer, I want the handoff modules that still start the tool for every call to call it in the test process, so that the suite stops paying for start-up where the process is not what a test verifies.
2. As the maintainer, I want every in-process call to feed the same input bytes and read the same output and exit code, so that input decoding and the JSON contract are still exercised.
3. As the maintainer, I want tests whose subject is a file handle held while the tool runs to keep a separate process, so that Windows sharing behaviour is still verified across processes.
4. As the maintainer, I want every assertion, input and test name to stay as it is, so that the tests verify what they verified before.

## Implementation Decisions

- **SharedBase calls in-process (ticket 01).** `SharedBase.run_tool(project, *args, payload=None, expected=0, exact=False, process=False)` in `tests/test_handoff_shared_store.py` calls `tests.handoff_in_process.call(project, ["--exact-root", *args] if exact else list(args), data)`, where `data` is `json.dumps(payload, ensure_ascii=False).encode("utf-8")`, or `b""` when `payload` is None (none of these calls runs a command that reads standard input without a payload); it decodes the output as UTF-8 with universal newlines, as `tests.handoff_in_process.run_tool` does, compares the exit code with `expected` with the output and error text as the message, and returns the parsed JSON, as today. With `process=True` it starts the tool as today. `tests/handoff_in_process.py` is not changed.
- **Tests that keep a process (ticket 01).** `UnwritableLockTest.test_a_lock_pending_deletion_is_held` in `tests/test_handoff_history_lock.py`, whose test process holds the lock file open with delete-on-close while the tool runs, passes `process=True` through `assert_pending_held` for its tool calls; `OtherFailuresKeepTheirCodesTest.test_a_target_held_open_is_not_reported_as_an_unwritable_store` in `tests/test_handoff_unwritable_store.py`, which holds a record open while the tool updates it, passes `process=True` for both of its tool calls. Every other test of the five modules calls in-process.
- **Docstrings (ticket 01).** The module docstrings of `tests/test_handoff_shared_store.py`, `tests/test_handoff_adopt.py`, `tests/test_handoff_history_lock.py`, `tests/test_handoff_unwritable_store.py` and `tests/test_handoff_other_stores.py` that say the tool runs as a subprocess say instead that it runs in the test process through its entry point, with the two tests above, which hold a file open while the tool runs, starting it as a subprocess.
- **Module helpers in-process (ticket 02).** Each helper keeps its signature and calls `tests.handoff_in_process.call` with the same argument list it passes today, `--exact-root` included where it passes it: `HandoffTidyMergeTest.run_tool` and `LinkBase.run_tool` and `StoreBase.run_tool` encode the payload with `ensure_ascii=False` as today, `call` in `tests/test_handoff_history_boundaries.py` with `json.dumps(payload)`'s default ASCII escaping as today, each giving `b""` without a payload, decoding with universal newlines and comparing the exit code as today; `ListingBase.handoff` in `tests/test_leases_listing.py` decodes and parses the output and adds no exit-code assertion, since it has none today. No test of these modules keeps a process. The lease tool's own start of the handoff tool for a listing is shipped code and stays as it is.
- **Not affected.** Every shipped file, `tests/handoff_in_process.py`, `tests/feather_support.py`, the leases modules other than `tests/test_leases_listing.py`, `tests/test_speedup_record.py` and every other test module.

## Testing Decisions

- These are changes to tests, so the evidence is that the same tests pass with the same assertions: each ticket's diff changes no assertion and no input a test verifies, and its modules pass.
- A test id list taken with `unittest`'s discovery before and after each ticket is equal.
- In-process calls are judged by their observable contract only: the same input bytes, the JSON output and the exit code, never internal state.
- Ticket 01 changes `SharedBase`, shared test support that ten modules import, so its acceptance is the full suite; ticket 02 names the five modules it changes, which no other module imports for what it changes.
- The Plan's overall acceptance is the full suite, `python -B -m unittest discover -s tests -t .` with `FEATHER_LINK_TEST_DIR` under `J:\gotmp\`. It is the Plan's overall acceptance, which the final check runs for each commit to be landed, not for each Claim, and it is not part of any Claim's acceptance; each ticket cites it.
- **Measurement.** Before the Plan is landed, main measures the changed modules and the measured groups at the Plan base and at the final commit in the same session, with the per-test timing harness used for the fourth batch inside the Runner, `tests.test_feather_runner` left out, stores both in the Speed-up record and reports the seconds before and after as an observation.

## Out of Scope

- Changing `tests/handoff_in_process.py`, `tests/feather_support.py` or any shipped file, including the lease tool's start of the handoff tool for a listing.
- The direct handoff starts in `tests/test_leases_tool.py` and in-process calls in `tests/test_handoff_tool.py`, `tests/test_handoff_tracking_probe.py`, `tests/test_handoff_archive.py`, `tests/test_handoff_history.py` and the other upstream modules.
- The report's other items, which stay in the Speed-up record; process-level parallel runs (declined on 2026-12-03).
- A time limit for the whole run (`.feather/handoffs/test-run-time-limit.md`).
- Any change to what a test verifies, its inputs or its sizes.
