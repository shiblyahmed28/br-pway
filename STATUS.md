# STATUS: Smart Inventory

One-page snapshot. Updated at the end of every sub-phase and rewritten when a phase closes (with `TODO.md`).
Details: `TODO.md` (board), `CHANGELOG.md` (history), `docs/reports/` (audits and reviews).

**Updated:** 2026-12-18 · **Branch:** `master` · **Last commit:** `phase-4` close · **Pushed:** `master`, `phase-2`, `phase-3`; phase 4 and its tag are local only

## Where we are
| Phase | State |
|---|---|
| 0 Foundation | CLOSED (tags `phase-0`, `v0.1.0`) |
| 1 Organizations, users, RBAC | CLOSED (tag `phase-1`) |
| 2 Audit, settings and notifications | CLOSED (tag `phase-2`) |
| 3 Master data and Excel import | CLOSED (tag `phase-3`) |
| 4 Warehouses and locations | CLOSED (tag `phase-4`) |
| 5-14 | not started (next: 5.1 ledger models) |

## Due now
1. `/start-task 5.1` (start a fresh session, run `/where` first).
2. Owner: decide whether missing the 3.5 criterion "10,000 items imported in under 2 minutes" is acceptable until phase 14 (`FUTURE(14.4)`). D-048 (10).
3. Owner (optional): the phase 4 audit ran on Sonnet 5.5; CLAUDE.md asks for Opus for audits. Rerun `/audit-phase 4` after `/model opus` if you want that.
4. Owner: push `master` and the tag `phase-4` when you want them on the remote.

## Last check results (phase 4 close)
`make check` OK in 8m42s (1936 backend tests, 205 frontend tests, ruff, black, mypy, import-linter, eslint, tsc, i18n parity, compose) · `make e2e` 41 passed (serial, against port 18080) · `make migrate-check` OK · migration `warehouses.0003` reverses (path back to 300) and re-applies (400) · `docs/openapi.yaml` regenerated, 0 errors, no diff · audit CLEAN (`docs/reports/audit-phase-4.md`) · review FAIL (one blocker: a 500 at tree depth 9-10), fixed, then PASS WITH FIXES, all fixed (`docs/reports/review-phase-4.md`, D-054).
Browser: the e2e specs drive a real browser (warehouses, bulk locations, scope, team). A manual Chrome pass was done during the audit; none was done after the review fixes, which are backend and one data hook.

## Open items for the human
- `.env.example`: add `EMAIL_ADAPTER`, `ADMIN_NOTIFICATION_EMAIL`, `KEYCLOAK_EVENTS_ADAPTER`, `FILE_STORAGE_ADAPTER`, `ATTACHMENTS_ROOT`, `GEOIP_DB_PATH`, `KEYCLOAK_ADMIN_ADAPTER`, `SEED_DEMO_PASSWORD`, `MAILPIT_API_URL` (documented in `docs/DEPLOY.md`).
- Saving an SMTP password on the dev stack needs `FIELD_ENCRYPTION_KEY` in the dev `.env`; real Gmail needs an app password there.
- CI has never run on a remote.
- Browser login has no MFA yet (D-029).
- Tests run on every core (D-049); lower the load with `make check JOBS=4`. Playwright stays serial by default (`E2E_WORKERS`). On this machine nginx is published on 18080: run `E2E_BASE_URL=http://localhost:18080 make e2e`.
- A location import now holds its warehouses' locks until it ends, so other writers in those warehouses wait meanwhile (D-054 (7)); revisit with batch imports (`FUTURE(14.4)`).

## Next command
Start a fresh session, then `/where`, then `/start-task 5.1`.
