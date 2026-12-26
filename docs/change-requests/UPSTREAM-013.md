# UPSTREAM-013: the 500-units timing test is too tight for a shared machine

| Field | Value |
|-------|-------|
| Requested by | BR P-Way MMS handoff check (Claude Code) |
| Date | 2026-12-26 |
| Status | analysis (needs the owner: change it in the Smart Inventory repo) |
| Target version | next Smart Inventory patch |

## Request
`backend/apps/identification/tests/test_sessions.py::test_500_units_are_issued_in_under_three_seconds` fails on a laptop that also runs other projects' tests. Four runs on 2026-12-26: 3.72 s, about 3.7 s, 3.13 s and 3.05 s against the 3 s limit, with the machine at load 13 to 23. The same test passes when the machine is quiet. Nothing in BR touches this code.

## Interpretation
The test guards against a real slowdown, but a fixed 3 s wall-clock limit is a flaky guard on a shared machine. BR cannot edit core (AGENTS.md section 0).

## Proposal (in the Smart Inventory repo)
Raise the limit to 6 s, or read it from `TIMING_FACTOR` (default 1, set to 2 on a shared machine). Do not delete the test.

## Impact analysis
| Area | Affected | Detail |
|------|----------|--------|
| Modules | core `identification` tests only | no production code |
| Database / migrations | no | |
| Tests | the one test | |
| Docs to update | none | |

**Risk:** low. **Effort:** S.

## Workaround in BR until then
`make test` shows this one failure in its second pass (`pytest -m timing`); everything else passes. A quiet machine or the VM passes it. Recorded in `TODO.md`.
