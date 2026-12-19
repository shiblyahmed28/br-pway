# STATUS: Smart Inventory

One-page snapshot. Updated at the end of every sub-phase and rewritten when a phase closes (with `TODO.md`).
Details: `TODO.md` (board), `CHANGELOG.md` (history), `docs/reports/` (audits and reviews).

**Updated:** 2026-12-19 · **Branch:** `master` · **Last:** 7.3 identification policies · **Pushed:** `master` and the phase tags with this close

## Where we are
| Phase | State |
|---|---|
| 0 Foundation | CLOSED (tags `phase-0`, `v0.1.0`) |
| 1 Organizations, users, RBAC | CLOSED (tag `phase-1`) |
| 2 Audit, settings and notifications | CLOSED (tag `phase-2`) |
| 3 Master data and Excel import | CLOSED (tag `phase-3`) |
| 4 Warehouses and locations | CLOSED (tag `phase-4`) |
| 5 Inventory engine | CLOSED (tag `phase-5`) |
| 6 Stock documents and transfers | CLOSED (tag `phase-6`) |
| 7-14 | 7.1–7.3 done (next: 7.4) |

## Due now
1. `/start-task 7.4`.
2. Owner: decide whether missing the 3.5 criterion "10,000 items imported in under 2 minutes" is acceptable until phase 14 (D-048 (10)).

## Last check results (phase 6 close, 2026-12-19)
`make check` OK (2437 backend tests, 246 frontend, ruff, black, mypy, import-linter, eslint, tsc, i18n parity) · Playwright 69 passed (port 18080, dev database) · `ledger_verify` agrees · `make migrate-check` OK · `docs/openapi.yaml` current (0 errors) · audit CLEAN (`docs/reports/audit-phase-6.md`) · review FAIL on one blocker, fixed with its four other findings (`docs/reports/review-phase-6.md`, D-068; not reviewed a second time).
Browser: the e2e specs drive a real browser. No manual Chrome pass (the extension was not connected).

## Open items for the human
- `.env.example`: add `EMAIL_ADAPTER`, `ADMIN_NOTIFICATION_EMAIL`, `KEYCLOAK_EVENTS_ADAPTER`, `FILE_STORAGE_ADAPTER`, `ATTACHMENTS_ROOT`, `GEOIP_DB_PATH`, `KEYCLOAK_ADMIN_ADAPTER`, `SEED_DEMO_PASSWORD`, `MAILPIT_API_URL` (documented in `docs/DEPLOY.md`).
- Production only: create the non-owner database role and run `manage.py harden_privileges --role <role>` after each migrate (docs/DEPLOY.md).
- `make e2e` posts permanent stock into whatever database the stack uses; `make seed a="--reset"` then fails there.
- Saving an SMTP password on the dev stack needs `FIELD_ENCRYPTION_KEY` in the dev `.env`; real Gmail needs an app password there.
- CI passed on the remote for the phase 6 close (2026-12-19).
- `.env.example`: also add `LABEL_PRINTER_ADAPTER`.
- Scanning: try a real USB/Bluetooth scanner and a phone camera over HTTPS.
- Labels: try a printed label with a real scanner and, for ZPL, a real printer.
- Browser login has no MFA yet (D-029).
- Tests run on every core (D-049); lower the load with `make check JOBS=4`. On this machine nginx is published on 18080: run `E2E_BASE_URL=http://localhost:18080 make e2e`.

## Next command
`/where`, then `/start-task 7.4`.
