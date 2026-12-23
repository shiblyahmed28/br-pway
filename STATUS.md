# STATUS: BR P-Way MMS

**Updated:** 2026-12-23 · **Branch:** `master` · **Last:** phase 7 closed (tags `br-phase-7`, `v0.2-monitoring`)

| Phase | State |
|---|---|
| 0 Foundation | CLOSED (`br-0.1`) |
| 1 Organogram, HRM, scope | CLOSED (`br-0.2-org`) |
| 2 Comms, OTP, notifications | CLOSED (`br-phase-2`) |
| 3 Items and opening stock | CLOSED (`br-phase-3`) |
| 4 Store work | CLOSED (`br-phase-4`, `v0.1-store`) |
| 5 Transfers and purchase | CLOSED (`br-phase-5`) |
| 6 Documents and reports | CLOSED (`br-phase-6`) |
| 7 Dashboards | CLOSED (`br-phase-7`, `v0.2-monitoring`) |
| 8 onward | not started |

## Due now
1. Needs you: screenshots of the six dashboards against `docs/mockup/theme.html#dash` (AEN and Keeper were walked live; HQ, DEN, In-Charge and Admin were not), and the owner decisions in TODO.md (limits counting requisition issues and transfers, return denominator for non-ACTIVE stores, whether the unknown-user sign-in errors count).
2. Run once on every existing database: `make migrate` then `python manage.py br_dash_backfill --months 12 --rebuild`.
3. Next: `/start-task 8.1` (rail map data model and OSM import).

## Last check results (phase 7 close)
`make lint` OK · `make migrate-check` OK · backend 4541 passed, 30 skipped · Playwright smoke 2 passed · frontend 489 passed.
