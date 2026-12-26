# STATUS: BR P-Way MMS

**Updated:** 2026-12-26 · **Branch:** `master` · **Last:** final handoff check on a fresh localhost stack: backend 4941 passed / 33 skipped, frontend 584 passed, all 42 browser tests pass, lint clean, 84 downloads valid (challans, gate pass, B.R.E/1730, 27 reports in PDF, Excel, Word). One core timing test is load-sensitive (UPSTREAM-013). Nine BR inputs decided; keeper reads the item list.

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

## Done on 2026-12-26
User manual rewritten with flowcharts (`docs/MANUALS.md`; test rows now in `docs/TEST-CASES.md`); bell messages follow the screen language (`br_comms.0006`); every workflow walked in Chrome and logged in `TODO.md`; all reports, challans, gate pass, count sheet and B.R.E/1730 downloaded and checked. Backend 4938 passed, frontend 582 passed, lint and migrate-check clean.

## Handoff check (2026-12-26, last before the VM)
All containers, volumes, images and the build cache of this project were deleted after a tested backup, then `make up` (2 min) and `make seed-br` (9 min) rebuilt everything from `master`. Backend 4939 passed / 33 skipped, frontend 583 passed, lint and i18n clean. One core timing test (`test_500_units_are_issued_in_under_three_seconds`, 3 s limit) took 3.1 to 3.7 s while another project's tests loaded the machine; run it on a quiet machine. Chrome (two rounds): all 28 pages open; direct out, requisition, transfer with shortage, return, stock in, monthly return, purchase requisition (2 steps), physical count (2 steps), map, DEN dashboard, phone app and adding a person were walked on the fresh stack; round 2 added: over-limit stock out (AEN approves, issued with OTP, challan 0077), In-Charge send back and reject, return from a direct out, recovered material, damage report with 2-step write-off, category move, transfer request, order (rejected a request with no spare stock) and dispatch (TRF-2026-000003, challan 0062, gate pass), stock in against a purchase requisition with a paper, AEN, Chief Engineer and HQ dashboards (scope 2, 23 and 49 stores), Bangla and text size, access-denied page, lock and unlock of a login, a new user with login (3 mails, one role notice, set-password page with one note, password set). **Downloads on the fresh stack (with the user's yes):** requisition challan 0075, transfer challan 0062 and gate pass (1 page A4 each), B.R.E/1730 of Cumilla 2026-11 (PDF 13 pages, Excel with 5 sheets), and all 27 reports as PDF, Excel and Word (81 files; every PDF starts with %PDF and every Excel and Word file opens as a valid package). Also: purchase requisition sent back by the AEN with a comment, SAEN dashboard (2 stores, 1 transfer on the road). **Not re-run one by one:** the 148 TEST-CASES rows (covered earlier by the 42 Playwright tests and the earlier walks). See `docs/TEST-CASES.md` run log. The demo database on this laptop now holds that walk's records; `make seed-br-reset` clears them. **Final pass (same day, after the first):** demo reset, 42 of 42 browser tests pass, backend 4941 passed / 33 skipped, frontend 584 passed, `make lint` clean. The 500-units timing test took 3.05 s against 3 s while another project loaded the machine to 13; the change is requested as `docs/change-requests/UPSTREAM-013.md`. **What this does and does not prove:** the system works end to end on a fresh localhost stack. It is demo-complete. It has not been started on the VM (the owner does that, `docs/DEPLOY.md` B), and BR still fills in helpdesk details, sanctioned stock, item groups and ToR clauses.

## Due now
No prompt is left to build. Due works 7 and 9: the type check and UPSTREAM-003 are fixed locally (CI to be watched after the push); all 148 manual rows have a PASS (the last ten walked in Chrome on 2026-12-26). What is left needs paper or BR (`TODO.md`).
1. The owner: the first start on the VM (`docs/DEPLOY.md` B), SMTP for Keycloak, later the CloudXino test (skipped for now).
2. BR: `docs/data/item-mapping.xlsx` and item groups, sanctioned stock figures, one real B.R.E/1730 and the pilot PDFs to compare with, challan number format, helpdesk details.
3. Later ideas are change requests (`TODO.md`, Backlog).

## Last full check results
2026-12-25, after the whole-system check: backend 6,295 passed, 35 skipped; the one that still fails is the resolver list test (UPSTREAM-003, expected in this fork). The wall-clock test of 500 units fails beside other work and passes alone. Frontend 578 passed; `make lint` and `make migrate-check` green; no file of `backend/core` changed. `make e2e-br` 22 of 22 on a fresh demo; ledger verified.