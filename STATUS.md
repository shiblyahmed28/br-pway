# STATUS: Smart Inventory

One-page snapshot. Updated at the end of every sub-phase and rewritten when a phase closes (with `TODO.md`).
Details: `TODO.md` (board), `CHANGELOG.md` (history), `docs/reports/` (audits and reviews).

**Updated:** 2026-12-18 · **Branch:** `master` · **Last commit:** `phase-2` close · **Pushed:** no (the standing instruction is to push after each phase close; see below)

## Where we are
| Phase | State |
|---|---|
| 0 Foundation | CLOSED (tags `phase-0`, `v0.1.0`) |
| 1 Organizations, users, RBAC | CLOSED (tag `phase-1`) |
| 2 Audit, settings and notifications | CLOSED (tag `phase-2`) |
| 3 Master data | not started (next: 3.1) |
| 4-14 | not started |

## Due now
1. `/start-task 3.1` (start a fresh session, run `/where` first)

## Last check results (phase 2 close)
`make check` OK (see the phase 2 close commit: backend and frontend tests, ruff, black, mypy, import-linter, eslint, tsc, i18n parity) · `make e2e` 20 passed · `make migrate-check` OK · audit CLEAN · review PASS WITH FIXES (fixed).

## Open items for the human
- `.env.example`: add `EMAIL_ADAPTER`, `ADMIN_NOTIFICATION_EMAIL`, `KEYCLOAK_EVENTS_ADAPTER`, `FILE_STORAGE_ADAPTER`, `ATTACHMENTS_ROOT`, `GEOIP_DB_PATH` (documented in `docs/DEPLOY.md`).
- Saving an SMTP password on the dev stack needs `FIELD_ENCRYPTION_KEY` in the dev `.env`; real Gmail needs an app password there.
- CI has never run on a remote.
- Browser login has no MFA yet (D-029).

## Next command
Start a fresh session, then `/where`, then `/start-task 3.1`.
