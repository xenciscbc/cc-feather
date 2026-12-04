# Test suite catalogue

Shared prerequisites, which every suite below names as "the shared prerequisites":

- Run from the repository root with Python 3.11 or later.
- Git on `PATH`, and a checkout with full history and tags (tests read tags `v0.20.0` to `v0.51.0` and commit `47d797d`; without them those tests skip).
- `FEATHER_LINK_TEST_DIR` set to a directory on an NTFS volume (for example a subdirectory of `J:\gotmp\`) that is outside this project, outside any Git repository, and has no `CLAUDE.md`, `AGENTS.md`, `CLAUDE.local.md` or `.claude/*.md` above it. Without it, link and strict-realpath tests skip silently while the run still reports `OK`, so a run without it has not run.
- On Windows, `icacls` and `USERNAME`.

The Runner is `skills/delegation/scripts/runner.py`, called as `python -B skills/delegation/scripts/runner.py --memory-mib 1024 --time-seconds 900 --output-bytes 10000000 --cwd <repository root> -- <command>`. Do not set `MSYS_NO_PATHCONV` for these runs: Git inherits it, and the `file://` clones of `merge-upstream`'s fixtures then fail.

## feather

Command: `python -B -m unittest discover -s tests -t . -p "test_feather_*.py"`, run in the repository root with `FEATHER_LINK_TEST_DIR` set, outside the Runner and outside any Windows job object
Prerequisites: the shared prerequisites
Passes when: the output reports `Ran N tests` with N greater than 0 and ends with `OK` or `OK (skipped=K)`; on Windows, K is at most 18
Gates: full, release
Budget: about 102 s for 1178 tests at 4340e2d on Windows, of which `tests.test_feather_runner` about 6 s; `tests.test_feather_runner` starts processes that sleep up to 30 s and allocate up to 512 MiB
Conflicts: must not run inside the Runner or any Windows job object, because `tests.test_feather_runner` refuses there; must not run alongside another suite of this catalogue
Affected part: the changed or related modules, as `python -B -m unittest tests.<module> ...` with the same environment

## handoff

Command: `python -B -m unittest discover -s tests -t . -p "test_handoff_*.py"`, run in the repository root with `FEATHER_LINK_TEST_DIR` set, inside the Runner
Prerequisites: the shared prerequisites
Passes when: the output reports `Ran N tests` with N greater than 0 and ends with `OK` or `OK (skipped=K)`; on Windows, K is at most 11
Gates: full, release
Budget: Runner limits 1024 MiB, 900 s, 10 MB of output; about 106 s for 373 tests and a peak of 181 MiB at 4340e2d on Windows
Conflicts: must not run alongside another suite of this catalogue; `tests.test_handoff_history_lock` waits on fixed hold times
Affected part: the changed or related modules, as `python -B -m unittest tests.<module> ...` with the same environment

## leases

Command: `python -B -m unittest discover -s tests -t . -p "test_leases_*.py"`, run in the repository root with `FEATHER_LINK_TEST_DIR` set, inside the Runner
Prerequisites: the shared prerequisites
Passes when: the output reports `Ran N tests` with N greater than 0 and ends with `OK` or `OK (skipped=K)`; on Windows, no test is skipped
Gates: full, release
Budget: Runner limits 1024 MiB, 900 s, 10 MB of output; about 74 s for 129 tests and a peak of 112 MiB at 4340e2d on Windows
Conflicts: must not run alongside another suite of this catalogue; the lease race and concurrent-reader tests wait on fixed hold times
Affected part: the changed or related modules, as `python -B -m unittest tests.<module> ...` with the same environment

## merge-upstream

Command: `python -B -m unittest discover -s tests -t . -p "test_merge_upstream_*.py"`, run in the repository root with `FEATHER_LINK_TEST_DIR` set, inside the Runner
Prerequisites: the shared prerequisites
Passes when: the output reports `Ran N tests` with N greater than 0 and ends with `OK` or `OK (skipped=K)`; on Windows, no test is skipped
Gates: full, release
Budget: Runner limits 1024 MiB, 900 s, 10 MB of output; about 19 s for 38 tests and a peak of 242 MiB at 4340e2d on Windows
Conflicts: must not run alongside another suite of this catalogue
Affected part: the changed or related modules, as `python -B -m unittest tests.<module> ...` with the same environment

## speedup-record

Command: `python -B -m unittest discover -s tests -t . -p "test_speedup_*.py"`, run in the repository root with `FEATHER_LINK_TEST_DIR` set, inside the Runner
Prerequisites: the shared prerequisites
Passes when: the output reports `Ran N tests` with N greater than 0 and ends with `OK` or `OK (skipped=K)`; on Windows, no test is skipped
Gates: full, release
Budget: Runner limits 1024 MiB, 900 s, 10 MB of output; about 7 s for 39 tests and a peak of 90 MiB at 4340e2d on Windows
Conflicts: must not run alongside another suite of this catalogue

## plugin-portability

Command: `python -B -m unittest discover -s tests -t . -p "test_plugin_*.py"`, run in the repository root with `FEATHER_LINK_TEST_DIR` set, inside the Runner
Prerequisites: the shared prerequisites
Passes when: the output reports `Ran N tests` with N greater than 0 and ends with `OK` or `OK (skipped=K)`; on Windows, K is at most 1
Gates: full, release
Budget: Runner limits 1024 MiB, 900 s, 10 MB of output; about 3 s for 3 tests and a peak of 61 MiB at 4340e2d on Windows
Conflicts: must not run alongside another suite of this catalogue

## codex-cross-runtime

Command: `python -B -m unittest -v tests.test_plugin_portability`, run in the repository root with `FEATHER_LINK_TEST_DIR` and `CODEX_FEATHER_ROOT` set, inside the Runner
Prerequisites: the shared prerequisites, and `CODEX_FEATHER_ROOT` naming a codex-feather checkout that has `skills/feather-handoff/scripts/handoff.py` (see `docs/compatibility.md`)
Passes when: the output shows `test_codex_and_claude_alternate_on_the_same_records` followed by `... ok`, not `skipped`, and ends with `OK` or `OK (skipped=K)`
Gates: none
Budget: Runner limits 1024 MiB, 900 s, 10 MB of output
Conflicts: must not run alongside another suite of this catalogue
