# STATUS: BR P-Way MMS

**Updated:** 2026-12-25 · **Branch:** `master` · **Last:** phase 10 closed, `v1.0-demo`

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
| 8 Rail map | CLOSED (`br-phase-8`) |
| 9 Phone app | CLOSED (`br-phase-9`, `v0.3-mobile`) |
| 10 Demo hardening | CLOSED (`br-phase-10`, `v1.0-demo`); the owner deploys to the VM by hand (D-BR-102) |

## Done since phase 8 closed (2026-12-24 to 25)
D-BR-058 to D-BR-071: item Excel import (now with a sanction column), server drafts, roles for all offices, My messages, OTP revoke on deactivation, branded e-mail, accepted limits, dashboard SQL trend and tile links, 360 px header fix, station-name matching. Real files fetched on the demo stack: `bangladesh.pmtiles` (188 MB) and the OSM railway export (60 of 86 stations matched). Chrome walk 5 found no bugs (`docs/reports/browser-walk-2026-12-24-b.md`).

## Due now
The order set by the owner is in `TODO.md`, "Due works" (steps 4 and 7 to 9 are open):
1. The `[human/browser]` items, the remaining due items, a bug and gap check of the whole system, and every manual test in Chrome.
2. Needs you or BR: `docs/data/item-mapping.xlsx` checked by BR, sanctioned stock figures, one real B.R.E/1730 to compare with, the CloudXino keys (test skipped by the owner for now), SMTP for Keycloak, a push service, UPSTREAM-011 (the install prompt on a real Android phone is skipped by the owner).

## Last full check results
2026-12-25, after the audit of phase 10: backend 6,273 passed, 35 skipped, 2 failed (the BR apps again after the review): the resolver list test (UPSTREAM-003, expected in this fork) and the wall-clock test of 500 units, which fails on a busy machine and is run again alone. Frontend tests, `make lint` and `make migrate-check` green; no file of `backend/core` changed. `make e2e-br` 16 of 16 on a fresh demo; ledger verified.
