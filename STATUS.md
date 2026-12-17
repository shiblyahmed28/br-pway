# STATUS: Smart Inventory

One-page snapshot. Updated at the end of every sub-phase and rewritten when a phase closes (with `TODO.md`).
Details: `TODO.md` (board), `CHANGELOG.md` (history), `docs/reports/` (audits and reviews).

**Updated:** 2026-12-18 · **Branch:** `master` · **Last commit:** `21e3ea8` (1.5) · **Pushed:** no

## Where we are
| Phase | State |
|---|---|
| 0 Foundation | CLOSED (tags `phase-0`, `v0.1.0`) |
| 1 Organizations, users, RBAC | IN PROGRESS: 1.1–1.5 done, **1.6 due**, then audit and close |
| 2–14 | not started |

## Due now (Phase 1)
1. **1.6 Phase 1 manual tests and docs check**: `docs/prompts/phase-01-06-phase1-manual-tests.md`
2. `/audit-phase 1`
3. `/phase-done 1` (tag `phase-1`)

## Last check results (1.5)
`make check` OK (454 backend, 89 frontend tests) · `make e2e` 9 passed · `make migrate-check` OK.

## Open items for the human
- `.env.example` is missing `KEYCLOAK_ADMIN_ADAPTER`, `SEED_DEMO_PASSWORD`, `MAILPIT_API_URL` (agents cannot edit it).
- CI has never run on a remote; nothing is pushed.
- Browser login has no MFA yet (D-029).

## Next command
Start a fresh session, then `/where`, then `/start-task 1.6`.
