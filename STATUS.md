# STATUS: BR P-Way MMS

**Updated:** 2026-12-25 · **Branch:** `master` · **Last:** 10.1 and 10.2 done; 10.3 fresh deployment on localhost done (the owner deploys to the VM); 10.4 written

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
| 10 Demo hardening | 10.1, 10.2 done; 10.3 done by a fresh deployment on localhost, the owner deploys to the VM by hand (D-BR-102); 10.4 note written |

## Done since phase 8 closed (2026-12-24 to 25)
D-BR-058 to D-BR-071: item Excel import (now with a sanction column), server drafts, roles for all offices, My messages, OTP revoke on deactivation, branded e-mail, accepted limits, dashboard SQL trend and tile links, 360 px header fix, station-name matching. Real files fetched on the demo stack: `bangladesh.pmtiles` (188 MB) and the OSM railway export (60 of 86 stations matched). Chrome walk 5 found no bugs (`docs/reports/browser-walk-2026-12-24-b.md`).

## Due now
The order set by the owner is in `TODO.md`, "Due works" (steps 4 and 6 to 9 are open):
1. `/audit-phase 10`. Then `/phase-done 10` (`v1.0-demo`).
2. The `[human/browser]` items, the remaining due items, a bug and gap check of the whole system, and every manual test in Chrome.
3. Needs you or BR: `docs/data/item-mapping.xlsx` checked by BR, sanctioned stock figures, one real B.R.E/1730 to compare with, the CloudXino keys, SMTP for Keycloak, a push service, the phone app installed once on a real Android phone, UPSTREAM-011.

## Last full check results
2026-12-25, for 10.1 and 10.2: backend 6,258 passed, 35 skipped, 2 failed: the resolver list test (UPSTREAM-003, expected in this fork) and the wall-clock test of 500 units, which fails on a busy machine and is run again alone. Frontend tests, `make lint` and `make migrate-check` green; no file of `backend/core` changed.
