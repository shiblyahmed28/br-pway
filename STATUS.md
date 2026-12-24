# STATUS: BR P-Way MMS

**Updated:** 2026-12-25 · **Branch:** `master` (pushed through `9c536ab`; later commits are local) · **Last:** open-item clean-up; phase 9 held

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
| 9 onward | not started |

## Done since phase 8 closed (2026-12-24 to 25)
D-BR-058 to D-BR-071: item Excel import (now with a sanction column), server drafts, roles for all offices, My messages, OTP revoke on deactivation, branded e-mail, accepted limits, dashboard SQL trend and tile links, 360 px header fix, station-name matching. Real files fetched on the demo stack: `bangladesh.pmtiles` (188 MB) and the OSM railway export (60 of 86 stations matched). Chrome walk 5 found no bugs (`docs/reports/browser-walk-2026-12-24-b.md`).

## Due now
1. **Resume point (2026-12-25, stopped by the user):** see "In progress" in `TODO.md`: D-BR-075 dead stock change is committed but its test is not run yet. Older note: the sanction-column work (D-BR-071) is committed (slices green): run `make test`, `make lint`, `make migrate-check`, then push `master`. No new migrations since `br_store 0009`.
2. Remaining code items (about 27) and the report/fixture tests listed under `[open]` in `TODO.md`: requisition/entitlement/return/purchase reports on real rows, B.R.E/1730 variants, locked-month stock-in, query-count test.
3. Needs you (one by one): BR input items (`[BR input]` in `TODO.md`), paper-form comparison, file pickers and downloads, Keycloak SMTP.
4. After that: `/start-task 9.1` (mobile PWA), still held until the open items and a full Chrome workflow test are done.

## Last full check results
At about `d97c9d3`: `make lint` OK, `make migrate-check` OK, backend 4720 passed (33 skipped), timing 2 passed, frontend 522 passed. Since then only slices were run (br_dash and br_reports 134, br_map 50, br_items 158): all green. A full run is due before the next push.
