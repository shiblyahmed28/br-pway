# STATUS: BR P-Way MMS

**Updated:** 2026-12-24 · **Branch:** `master` · **Last:** phase 8 closed (tag `br-phase-8`)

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

## Due now
1. Needs you: decide S4 (personal contacts of out-of-scope offices on the map popup), approve UPSTREAM-008 (Nginx maps include) and UPSTREAM-009 (attachment access for scoped roles), run `deploy/br/maps/fetch.sh` with internet, import the real OSM export, and confirm `docs/data/lines-define.json`.
2. Run once on the live database: `make migrate`, then `python manage.py import_demo_map`. The map shows data only after that, and a real base map only with `bangladesh.pmtiles`.
3. Screenshots of the map (overview, labels, track popup, office popup in and out of scope) need the file and a real WebGL browser.
4. Next: `/start-task 9.1` (mobile PWA shell and sign-in).

## Last check results (phase 8 close)
`make lint` OK · `make migrate-check` OK · backend 4598 passed, 31 skipped · timing tests 2 passed (one failed while another project's tests loaded the host; passed on re-run) · frontend 508 passed.
