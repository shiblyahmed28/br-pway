# STATUS: Smart Inventory

One-page snapshot. Updated at the end of every sub-phase and rewritten when a phase closes (with `TODO.md`).
Details: `TODO.md` (board), `CHANGELOG.md` (history), `docs/reports/` (audits and reviews).

**Updated:** 2026-12-19 · **Branch:** `master` · **Last:** phase 7 closed (tag `phase-7`) · **Pushed:** `master` and the phase tags with this close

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
| 7 Barcode, QR and scanning | CLOSED (tag `phase-7`) |
| 8-14 | 8.1–8.7 done, VM deployment pending (next: 8.8) |

## Due now
1. `/start-task 8.8` (phase 8 manual tests and docs check).
2. Needs you: demo VM address, SSH access and sub-domain; add `APP_HOSTNAME`, `APP_PUBLIC_URL`, `APP_PORT` to `.env.example` (and check `FIELD_ENCRYPTION_KEY` is listed there).
2. Owner: decide whether missing the 3.5 criterion "10,000 items imported in under 2 minutes" is acceptable until phase 14 (D-048 (10)).

## Last check results (phase 7 close, 2026-12-19)
`make check` OK (2545 backend tests + 1 timing, 256 frontend, lint, types, import-linter, i18n parity) · Playwright 78 passed (port 18080, dev database) · `ledger_verify` agrees · `make migrate-check` OK · audit CLEAN (`docs/reports/audit-phase-7.md`) · review PASS WITH FIXES, both fixed (`docs/reports/review-phase-7.md`).
Browser: the e2e specs drive a real browser; the phase 7 screens were also walked by script in four themes, both languages and 360 px (7.5). No manual Chrome pass (the extension was not connected). Not run: real scanner, phone camera, printed labels.

## Open items for the human
- `.env.example`: add `EMAIL_ADAPTER`, `ADMIN_NOTIFICATION_EMAIL`, `KEYCLOAK_EVENTS_ADAPTER`, `FILE_STORAGE_ADAPTER`, `ATTACHMENTS_ROOT`, `GEOIP_DB_PATH`, `KEYCLOAK_ADMIN_ADAPTER`, `SEED_DEMO_PASSWORD`, `MAILPIT_API_URL` (documented in `docs/DEPLOY.md`).
- Production only: create the non-owner database role and run `manage.py harden_privileges --role <role>` after each migrate (docs/DEPLOY.md).
- `make e2e` posts permanent stock into whatever database the stack uses; `make seed a="--reset"` then fails there.
- Saving an SMTP password on the dev stack needs `FIELD_ENCRYPTION_KEY` in the dev `.env`; real Gmail needs an app password there.
- `.env.example`: also add `LABEL_PRINTER_ADAPTER`.
- Scanning: try a real USB/Bluetooth scanner and a phone camera over HTTPS.
- Labels: try a printed label with a real scanner and, for ZPL, a real printer.
- Browser login has no MFA yet (D-029).
- Tests run on every core (D-049); lower the load with `make check JOBS=4`. On this machine nginx is published on 18080: run `E2E_BASE_URL=http://localhost:18080 make e2e`.

## Next command
`/start-task 8.8`.
