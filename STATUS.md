# STATUS: Smart Inventory

One-page snapshot. Updated at the end of every sub-phase and rewritten when a phase closes (with `TODO.md`).
Details: `TODO.md` (board), `CHANGELOG.md` (history), `docs/reports/` (audits and reviews).

**Updated:** 2026-12-18 · **Branch:** `master` · **Last commit:** `phase-1` close · **Pushed:** no

## Where we are
| Phase | State |
|---|---|
| 0 Foundation | CLOSED (tags `phase-0`, `v0.1.0`) |
| 1 Organizations, users, RBAC | CLOSED (tag `phase-1`) |
| 2 Platform services | not started (next: 2.1) |
| 3–14 | not started |

## Due now
1. `/start-task 2.1` (start a fresh session, run `/where` first)

## Last check results (phase 1 close)
`make check` OK (480 backend, 94 frontend tests) · `make e2e` 15 passed · `make migrate-check` OK.

## Open items for the human
- `.env.example` is missing `KEYCLOAK_ADMIN_ADAPTER`, `SEED_DEMO_PASSWORD`, `MAILPIT_API_URL` (agents cannot edit it).
- CI has never run on a remote; nothing is pushed.
- Browser login has no MFA yet (D-029).

## Next command
Start a fresh session, then `/where`, then `/start-task 2.1`.
