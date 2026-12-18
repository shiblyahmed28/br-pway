# STATUS: Smart Inventory

One-page snapshot. Updated at the end of every sub-phase and rewritten when a phase closes (with `TODO.md`).
Details: `TODO.md` (board), `CHANGELOG.md` (history), `docs/reports/` (audits and reviews).

**Updated:** 2026-12-18 · **Branch:** `master` · **Last commit:** `phase-3` close · **Pushed:** no (the shell has no GitHub credentials; see below)

## Where we are
| Phase | State |
|---|---|
| 0 Foundation | CLOSED (tags `phase-0`, `v0.1.0`) |
| 1 Organizations, users, RBAC | CLOSED (tag `phase-1`) |
| 2 Audit, settings and notifications | CLOSED (tag `phase-2`) |
| 3 Master data and Excel import | CLOSED (tag `phase-3`) |
| 4 Warehouses and locations | not started (next: 4.1) |
| 5-14 | not started |

## Due now
1. `/start-task 4.1` (start a fresh session, run `/where` first).
2. Owner: decide whether missing the 3.5 criterion "10,000 items imported in under 2 minutes" is acceptable until phase 14 (`FUTURE(14.4)`). Measured: about 594 s to check and 563 s to import (30-44 ms an item at 1,000 items). D-048 (10).

## Last check results (phase 3 close)
`make check` OK on 8 cores in 6m52s (1595 backend tests, 172 frontend tests, ruff, black, mypy, import-linter, eslint, tsc, i18n parity, compose) · `make e2e` 31 passed (serial) · `make migrate-check` OK · migrations of masterdata and imports reverse and re-apply · audit CLEAN (`docs/reports/audit-phase-3.md`) · review FAIL, then PASS after fixes (`docs/reports/review-phase-3.md`).

## Open items for the human
- `git push origin master phase-2 phase-3` (nothing from phases 2 and 3 is on GitHub; the shell has no credentials).
- `.env.example`: add `EMAIL_ADAPTER`, `ADMIN_NOTIFICATION_EMAIL`, `KEYCLOAK_EVENTS_ADAPTER`, `FILE_STORAGE_ADAPTER`, `ATTACHMENTS_ROOT`, `GEOIP_DB_PATH`, `KEYCLOAK_ADMIN_ADAPTER`, `SEED_DEMO_PASSWORD`, `MAILPIT_API_URL` (documented in `docs/DEPLOY.md`).
- Saving an SMTP password on the dev stack needs `FIELD_ENCRYPTION_KEY` in the dev `.env`; real Gmail needs an app password there.
- CI has never run on a remote.
- Browser login has no MFA yet (D-029).
- Tests now run on every core (D-049); lower the load with `make check JOBS=4`. Playwright stays serial by default (`E2E_WORKERS`).

## Next command
Start a fresh session, then `/where`, then `/start-task 4.1`.
