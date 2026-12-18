# STATUS: Smart Inventory

One-page snapshot. Updated at the end of every sub-phase and rewritten when a phase closes (with `TODO.md`).
Details: `TODO.md` (board), `CHANGELOG.md` (history), `docs/reports/` (audits and reviews).

**Updated:** 2026-12-19 · **Branch:** `master` · **Last commit:** 6.1 opening stock · **Pushed:** up to `phase-3`; phases 4 and 5 and their tags are local only

## Where we are
| Phase | State |
|---|---|
| 0 Foundation | CLOSED (tags `phase-0`, `v0.1.0`) |
| 1 Organizations, users, RBAC | CLOSED (tag `phase-1`) |
| 2 Audit, settings and notifications | CLOSED (tag `phase-2`) |
| 3 Master data and Excel import | CLOSED (tag `phase-3`) |
| 4 Warehouses and locations | CLOSED (tag `phase-4`) |
| 5 Inventory engine | CLOSED (tag `phase-5`) |
| 6-14 | not started (next: 6.1 opening stock) |

## Due now
1. `/start-task 6.2` (start a fresh session, run `/where` first). 6.1 (opening stock) is done.
2. Owner: decide whether missing the 3.5 criterion "10,000 items imported in under 2 minutes" is acceptable until phase 14 (D-048 (10)).
3. Owner: push `master` and the tags `phase-4`, `phase-5` when you want them on the remote.

## 6.1 check results (2026-12-19)
`make check` OK (2250 backend, 227 frontend) · `make migrate-check` OK · Playwright on a copy of the dev database: 58 of 59, the one failure an old assertion now updated and its spec rerun (the full suite was not rerun) · `ledger_verify` on that copy agrees.

## Last check results (phase 5 close)
`make check` OK (2221 backend tests, 223 frontend tests, ruff, black, mypy, import-linter, eslint, tsc, i18n parity, compose) · `make e2e` 54 passed (on a copy of the dev database, port 18080) · `make migrate-check` OK · `make ledger-verify` agrees · `docs/openapi.yaml` regenerated, 0 errors, no diff · audit CLEAN (`docs/reports/audit-phase-5.md`) · review PASS WITH FIXES, fixed (`docs/reports/review-phase-5.md`, D-061).
Browser: the e2e specs drive a real browser; the screens the audit changed were also checked by Playwright screenshots. No manual Chrome pass in this phase close.

## Open items for the human
- Open bugs: BUG-007 (search box on Custom fields does nothing), BUG-008 (table row count stays in Latin digits).
- `.env.example`: add `EMAIL_ADAPTER`, `ADMIN_NOTIFICATION_EMAIL`, `KEYCLOAK_EVENTS_ADAPTER`, `FILE_STORAGE_ADAPTER`, `ATTACHMENTS_ROOT`, `GEOIP_DB_PATH`, `KEYCLOAK_ADMIN_ADAPTER`, `SEED_DEMO_PASSWORD`, `MAILPIT_API_URL` (documented in `docs/DEPLOY.md`).
- Production only: create the non-owner database role and run `manage.py harden_privileges --role <role>` after each migrate (docs/DEPLOY.md).
- `make e2e` posts permanent stock into whatever database the stack uses; `make seed a="--reset"` then fails there.
- Saving an SMTP password on the dev stack needs `FIELD_ENCRYPTION_KEY` in the dev `.env`; real Gmail needs an app password there.
- CI has never run on a remote.
- Browser login has no MFA yet (D-029).
- Tests run on every core (D-049); lower the load with `make check JOBS=4`. On this machine nginx is published on 18080: run `E2E_BASE_URL=http://localhost:18080 make e2e`.

## Next command
Start a fresh session, then `/where`, then `/start-task 6.1`.
