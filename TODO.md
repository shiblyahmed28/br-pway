# TODO: BR P-Way MMS

Status board. Update it at the end of every task (see the AGENTS.md doc-update matrix).
IDs: phase tasks `X.Y`, bugs `BUG-NNN`, change requests `CR-NNN`, core requests `UPSTREAM-NNN`.
Rewritten 2026-12-24: one list of open items, grouped by what is needed to close them. Finished items and the old per-prompt "Left TBD" sections are in `docs/reports/todo-archive-2026-12-24.md` (and in git history).

## Summary

| Needs | Open |
|---|---|
| core (Smart Inventory repo) | 0 |
| code in this repo | 4 |
| a person or a browser check | 4 |
| input from Bangladesh Railway | 9 |
| phase 9 (mobile) | 0 |
| phase 10 (demo) | 0 |
| known limits accepted (not open work) | 39 |
| later / not planned | 1 |

All phase tasks are done. 13 items were closed by the core batch and are in the archive; 1 duplicate was merged.

## Due works

Order set by the user on 2026-12-25. Work through it from the top; tick a step when it is done.

1. [x] Finish and push the current batch (D-BR-083 to D-BR-097): done 2026-12-25, `master` pushed at `b9981a1`.
2. [x] Full workflow test in Chrome on the rebuilt demo stack (done 2026-12-25, 31 findings fixed: `docs/reports/browser-walk-2026-12-25.md`). The mobile flows follow in phase 9.
   Small findings not fixed yet: the first tab title before sign-in says "Smart Inventory" (`index.html`, core; the sign-in page itself is done, D-BR-096); native date inputs follow the browser language; leftover "E2E clip" items PW-00001 to PW-00009 in the demo data (10.1); the organogram opens zoomed to the left edge; `uv run mypy .` reports 135 errors (not in `make lint`, but in `make check`).
3. [x] The `[core]` items (UPSTREAM-010 as Smart Inventory CR-109, photo and signature in `br_org`; the e2e item moved to 10.2), done 2026-12-25: made in the Smart Inventory repo (an UPSTREAM request each), then merged here. Core is never edited in this repo.
4. [x] The `[human/browser]` items: everything that can be done in Chrome or by a command. What only a person can do (real SMS keys, comparing with BR paper) stays listed.
5. [x] Phase 9 (9.1, 9.2, 9.3), then `/audit-phase 9` and `/phase-done 9`: closed 2026-12-25 (`br-phase-9`, `v0.3-mobile`).
6. [x] Phase 10 (10.1 to 10.4), then `/audit-phase 10` and `/phase-done 10`: closed 2026-12-25 (`br-phase-10`, `v1.0-demo`).
7. [x] Every task still due in this file: done 2026-12-26, every `[open]` item is ticked and CI is green. What remains is waiting for BR or a person (listed below).
8. [x] Bug and gap check of the whole system: done 2026-12-25, ten findings fixed (CHANGELOG, D-BR-109).
9. [x] All manual tests of `docs/MANUALS.md` and a walk through every workflow in Chrome: 2026-12-26, all 148 rows have a PASS (42 browser tests; Chrome walk as keeper and DEN, Bangla and English; the last ten walked in Chrome on 2026-12-26 with the mock outbox).

Waiting for people: BR's challan number format, helpdesk details, sanctioned stock figures, a real B.R.E/1730 and the pilot PDFs to compare with, `docs/data/item-mapping.xlsx` (BR), the CloudXino keys (the user, later).

## Done since the rewrite (2026-12-24, batches 14 to 16)

- [x] 4.2 Over-limit approvers act in core's approval inbox; requisition events fire from core-inbox approvals (once per requester)
- [x] 4.7 Count adjustment posts as core `AUDIT_ADJUSTMENT`; count sheet only warns on moved stock (owner rule)
- [x] 6.3 Period lock covers every posting path (core `on_posted` runs inside the transaction)
- [x] 6.1 Print challan button exists; direct-out end box prints
- [x] 7.1 `most_used` tested; two-document challan race tested; reversals netted and trend in BDT (D-BR-057)
- [x] 3.4 Per-office override of `br.enforce.incharge_opening` works
- [x] 8.3 Office markers at one station fan out; office legend; "Fit Bangladesh" button
- [x] 3.1 Daily reorder re-check job repairs a missed crossing
- [x] review 5 N2/N3 Receipt row with no PR line refused; map uses the Dhaka date
- [x] review 2 N2 OTP counter race; audit 2 a LOGIN code only opens the session that asked for it
- [x] 6.5 "Stock out by employee" counts challans
- [x] review 4 S4 Pool limit checked for the whole document; open documents and requisition issues counted (D-BR-051)
- [x] 5.3 Stock in against a PR may arrive in another category with a reason (D-BR-051)
- [x] 5.1 Refused shortage write-off can be resubmitted (D-BR-052)
- [x] 8.4 Per-range jurisdiction audit rows and gap report (D-BR-052)
- [x] 6.6 Job hours are master settings (D-BR-053)
- [x] 7.2 HQ dashboard stores table
- [x] 4.5 Returns from a direct stock out (D-BR-054)
- [x] 5.2 Read-only transfer view for DG/ADG/CE/ACE, `br.transfer.view` (D-BR-055)
- [x] 4.4 Stock in list, detail drawer and Bangla receipt PDF (D-BR-056)
- [x] Walk 5 in Chrome (docs/reports/browser-walk-2026-12-24-b.md): matrix, wording, delivery log, outbox, Mailpit, roles all-offices, item Excel panel, My messages, maps, reports, stock; 3 browser items closed
- [x] 7.1 tile links with state and stage; trend in SQL; dead stock reuses stock rows (D-BR-069)
- [x] 7.1 S2 audit tail narrowed by org unit; 6.4 scope test on every report; 6.5 damage and count reports on real rows (D-BR-068)
- [x] 6.6 job catch-up; 7.2 Returns and Damaged tiles (D-BR-067)
- [x] 8.1 the two map import commands tested
- [x] 6.1 challan date as dd/mm/yyyy (found by a new test); outsider print test
- [x] review 4 N2 one open count per store and category; 3.2 item master scope pinned by a test; 3.3 per-store reorder cells already built (D-BR-066)
- [x] 4.6 Pool move can change the grade; 2.3 branded HTML e-mail layout (D-BR-064)
- [x] 6.1 Themed verification page; 8.1 station popup by jurisdiction; audit 2 OTP revoked on deactivation (D-BR-063)
- [x] 2.4 Matrix "Add post row"; 1.5 role-template list for the New role dialog (D-BR-062)
- [x] 2.1 "My messages" in the user menu (D-BR-061)
- [x] 1.6 Roles tab lists all offices in reach (D-BR-060)
- [x] S8 The data-copies-equal check also runs on the host in `make lint` (`make data-copies`)
- [x] review 2 N3 OTP session cache flag never outlives the session
- [x] 4.3 Direct out autosave also kept on the server (D-BR-059)
- [x] 3.3 Item Excel import with the BR columns; 3.1 default pool/grade need no core change (D-BR-058)
- [x] Walk 4 in Chrome (15 screenshots, `docs/reports/browser-walk-2026-12-24.md`); core merge CR-108 pushed

Decisions taken with the owner: D-BR-049 to D-BR-058 (`docs/DECISIONS.md`).

## Open items (one list, no duplicates)

### [core] core (Smart Inventory repo) (0)
- [x] [core] (1.6) Photo and signature upload on the user form. Done 2026-12-25 without a core change (D-BR-093).
- [x] [core] (1.4) Employee photo and signature. Done 2026-12-25 (D-BR-093); printed on challans.
- [x] [phase 10] (10.2 builds the BR e2e specs) `make e2e` cannot run on BR data: the inherited Smart Inventory Playwright specs sign in with SI demo users (`orgadmin`...) that the BR seed does not create (`frontend/e2e/demo-users.ts` reads MANUALS.md). Needs BR e2e specs (a later phase) or an upstream-compatible skip **Done 2026-12-25: `make e2e-br` runs the BR specs; the inherited ones belong to Smart Inventory and its seed.**

### [open] code in this repo (4)
- [x] [open] (system check) GitHub CI fails on every push (37 of 37 runs): the latest stops in job "backend" at the lint and type step, so its tests did not run. 164 errors in 57 files: 97 in BR tests, 53 in BR code, 14 in `config/settings/br.py`. `make lint` does not run mypy; `make check` and CI do. It was 135 when first noted. Done 2026-12-26: mypy clean (164 to 0); run 51856611794 is green in all four jobs (backend 45 min).
- [x] [open] (system check) After mypy is green CI will still stop on UPSTREAM-003 (a core test that expects no approval resolvers): fix it in Smart Inventory and merge. Done 2026-12-26: CR-110 in Smart Inventory (UPSTREAM-003) arrived by merge; the core test passes.
- [x] [open] (system check) `docs/MANUALS.md`: results of about 100 rows are out of date ("DEFERRED: arrives in phase 4", "not yet walked", "no browser"); fill them in as the rows are run. Done 2026-12-26: all 148 rows have a PASS; the last ten (walked in Chrome, no phone needed): TC-DASH-06, TC-STORE-13, TC-STORE-30, TC-TRANSFER-8, TC-RETURN-01, TC-MOBILE-1, 2, 3, 6, 10 (each now has a Chrome result and its automated tests).
- [x] [open] (system check) The latest audit actions on the admin dashboard are in English in both languages (about 60 action codes would need Bangla names; the core log screen shows codes too). Done 2026-12-26: every one of the 117 action codes has a name in both languages (`auditWords`, test).
- [x] [open] (system check) People made by the browser tests ("Test Keeper …") stay after `make seed-br-reset`; their logins are locked at the end of the test, unless that run failed half-way. Done 2026-12-26: `seed-br-reset` makes them inactive (test); it also lets go of clean-up groups that point at test items (a reset failed on that; test).
- [x] [open] (due work 2) The browser tab says "Smart Inventory" until the app has loaded (`frontend/index.html`, core): needs an UPSTREAM request or the owner's word that it may stay. Done 2026-12-26: CR-110 (UPSTREAM-012); the tab says P-Way Material Management System.
- [x] [open] (4.5) Approvers outside the store (AEN/SAEN) see a forwarded requisition in core's inbox; the forward button only offers sub-division approvers. Forwarding a second time (to the division) is not offered. Done 2026-12-25 (D-BR-074): an AEN/SAEN can forward once more to the DEN (`test_the_sub_division_can_forward_a_second_time_to_the_division`).
- [x] [open] (6.1) Challan layout differs from the mockup in two points still (recipient aligned right, remarks below the table). (Date is now `dd/mm/yyyy`; an outsider test and a PDF text test were added 2026-12-24.) Done 2026-12-25: the recipient is on the left and the remarks are a column of the table, as in the mockup (test).
- [x] [open] (6.2) Tests: several items, pools and grades for ordering and the balance; a real feet-inches unit; one entry per receipt and issue source (batch, PR, recovered, requisition, pool move). Done 2026-12-25: several items, pools and grades with each balance against the ledger and one entry per receipt/issue (`test_several_items_pools_and_grades...`); the feet-inches test already existed.
- [x] [open] (6.3) Tests: a stock-in posted through the API in a locked month (now covered for the draft case), submit/remind/reopen scope, the re-open answered through the Approvals inbox endpoint. Done 2026-12-25 (`test_return_locks.py`): back-dated stock-in refused in a locked month through the API, a stranger refused on submit/remind/reopen/answer, the re-open answered in the Approvals inbox.
- [x] [open] (6.5) Smoke-only reports (direct in, purchase, requisition list/by employee, entitlement, return and recovered; damage and count are done) need data-backed figure and scope tests; the `REQ` role lacks `br.reports.view`, so requesters cannot open "my issued items". Done 2026-12-25 (`test_reports_requisition.py`): requisition list, by employee, entitlement and the receipt reports on real rows; found and fixed a crash in the Entitlement report (it read the field from the requisition, it lives on the lines).
- [x] [open] (7.1) Tiles versus reports (S4): (below-reorder, out-of-stock and in-transit tiles open their own filtered list since 2026-12-25, D-BR-069.) Still: "most used" has no period. **Done 2026-12-25: "Most used" covers the last 12 months, says so in its title and links with those dates.**
- [x] [open] (7.1) Query cost (S7): (done 2026-12-25, D-BR-069: batched scale and level, trend in SQL, dead stock reuses the stock rows, `kpis` skipped for ADMIN.) Still: no query-count test, the per-DEN loop. Done 2026-12-25: `test_a_dashboard_costs_a_bounded_number_of_queries` (DEN dashboard: 45 queries, the same with more stock lines).
- [x] [open] (7.1) (Reversals netted and the trend in BDT, D-BR-057, 2026-12-24; run the backfill once to fill old days.) zone and DEN totals drop a store with no ancestor at that level (N7); the 2-minute cache outlives a revoked permission (N8); the audit tail shows raw action codes without a time (N6). PARTLY DONE (2026-12-24): a store with no office at the zone or division level is now an "Unassigned" row, so the parts add up (test); reversals and mixed units remain. DONE 2026-12-25: N6 the audit tail shows a readable action and its time; N8 the dashboard cache key carries the gating permissions, so a revoke shows at once (test). N7 and mixed units remain. **Done 2026-12-25: Mixed units: "most used" adds one item (one unit), the trend is in BDT.**
- [~] [limit] (7.1) A transfer put back from transit is counted as a receipt in the snapshots; the lab has no test for it (needs a transfer-return fixture). Accepted 2026-12-25, D-BR-073.
- [~] [limit] (7.1) Snapshot `below_reorder` and `out_of_stock` use the unrestricted state like the stock view, but reservations of past days are not recoverable, so history may differ from what the screen showed then. No widget reads these columns yet. Accepted 2026-12-25, D-BR-073.
- [x] [open] (7.1) The dashboard runs about 200 queries for HQ (the stock view looks up scale and level per row, dead stock runs it again, one query per DEN). Fine for the demo; batch the lookups before the full 49-store data. PARTLY DONE (2026-12-24): the stock view no longer asks per row for sanction scale and reorder level (batched, test compares with the one-by-one selectors); dead stock and the per-DEN lookups remain. Done 2026-12-25: 45 queries and constant per row (see the query-count test).
- [x] [open] (7.2) The HQ dashboard has a stores table (2026-12-24); Returns and Damaged tiles added 2026-12-24; (pool names now come from master data, 2026-12-24); a multi-store pick does not narrow report links (the report filter holds one store); the pending count is not narrowed by the picker; the monthly-return banner shows the oldest open return only. **Done 2026-12-25: Several stores go into the report links; pending and banner accepted (D-BR-087).**
- [~] [limit] (6.6) The mail is built when it leaves the queue (as the recipient), so a retry after a failure rebuilds it; a very large report is built again on each retry. Accepted 2026-12-25, D-BR-073.
- [x] [open] (6.5) The 21 new reports have smoke tests for all and figure checks for the issue and ledger ones; damage and physical-stock-entry now have data-backed figure and scope tests (2026-12-24); requisition, recovery and entitlement reports are still smoke-tested with no data (seed a month of demo documents to check them in the browser). Done 2026-12-25, see the line above.
- [x] [open] (infra) Two DB-backed pytest runs cannot share `test_smart_inventory`; give agents a `POSTGRES_DB` of their own. Done 2026-12-25: `make test-own DB=agent_a T="apps/br_store"` (deploy/br/br.mk) runs pytest in its own database; two runs at once were checked.
- [~] [limit] (review 5, N1-N3) Editing a PR draft hard-deletes its lines (note in a D-entry or soft-replace); `on_receipt` skip (done 2026-12-24: raises `not_on_pr`); the order's source-office lock is not taken by issue reservations. Draft lines: accepted 2026-12-25, D-BR-073. The order source-office lock vs issue reservations remains a note.
- [x] [open] (5.2) (DG/ADG/CE/ACE now have `br.transfer.view`, 2026-12-24) ASCII digits in the wording; prefilled item beyond the first 30 shows an id; requisition link untested. (pool and grade now show names, 2026-12-24) DONE 2026-12-25: a prefilled item beyond the first 30 now shows its name (`id` on the items picker, test). **Done 2026-12-25: Bangla digits also in a wording from the settings; requisition link tested (D-BR-087).**
- [x] [open] (review 4) N3 inbox queries per row; N4 two direct-out tests skip when the seed lacks data. (N2 done 2026-12-24, D-BR-066) N3 done 2026-12-25 (`test_the_inbox_costs_the_same_queries_for_one_row_or_many`); N4 skips: the two tests need seed data.
- [x] [open] (audit 4) 4.5: list filters and an office entry form in `RequisitionsPage`; an UPSTREAM note for a public requisition handover call (replaces `fulfilment._confirm`). NOTE (2026-12-23): UPSTREAM-005 written; the list filters and office entry form are still open. PARTLY 2026-12-25: the list has a search box and a "came by" filter (vitest); the office entry form is still open. **Done 2026-12-25: Office entry form on `/br/requisitions` (D-BR-087).**
- [x] [open] (4.7) The print shows the start snapshot only; a filled-in counted sheet (after entry) is not printable. A found-stock row is added only through the API (the screen adds none yet). Print part done 2026-12-25: a counted sheet prints the counts, the difference and the reason (test). A found-stock row is still added only through the API. **Done 2026-12-25: Found stock can be added on the count screen (D-BR-087).**
- [x] [open] (8.1) No test for polygon stations on a real file or an upload-and-read of map attachments. (The two import commands are tested since 2026-12-24.) Polygon stations are tested 2026-12-25 (`test_station_buildings_drawn_as_polygons...`); an upload-and-read of map attachments is still not. **Done 2026-12-25: Upload and read back tested.**
- [x] [open] (8.4) ("Add place" click is tested since 2026-12-24.) segment/line/jurisdiction save is three calls (ranges now go first so a refused range changes nothing, but a later field error would leave the ranges saved); the drawer lacks line gauge/track inputs and the audit subtitle; attachments are in the info panel, not in the drawer. **Done 2026-12-25: One request for the whole save, gauge and track of the line in the drawer (D-BR-087). Files stay in the info panel.**
- [x] [open] (N3..N9) store choices come from the map layer so an SSAE/WAY without a position cannot get a range; hand-made ranges can run past a changed line length; `timezone.localdate()` (done 2026-12-24); `fetch.sh` has no checksum; station lat/lon are not shown in Bangla digits; no br_map test uses a second organization. DONE 2026-12-25: station lat/lon are shown in Bangla digits. `fetch.sh` now checks the CLI binary against a pinned sha256 (Linux x86_64, 1.28.0; `PMTILES_SHA256=skip` to bypass); the script passes `bash -n` but the check itself was NOT run (the automated check blocked a download-and-run test): run `deploy/br/maps/fetch.sh` once on a clean `bin/` to confirm. **Done 2026-12-25: Every store can be chosen, second-organization test added, over-long ranges accepted (D-BR-087). `fetch.sh` on a clean `bin/` is a human item.**
- [x] [open] (2.3) Emails are plain text with an HTML copy made by escaping; branded HTML layout done 2026-12-24 (D-BR-064); no PDF/XLSX attachment yet (`br.return.submitted` needs them: 6.3) PDF and Excel are attached on `br.return.submitted` (6.3, test_submit_mails_the_chain_with_the_pdf_and_the_excel_and_records_who).
- [~] [limit] (audit 2) OTP: (done 2026-12-24: a LOGIN code is tied to the `sid` that asked; logout ends the session; done 2026-12-24: revoke on deactivation); `/br/otp/preference/` is now behind the gate (fixed), but there is still no limit on `verify` calls beyond 5 per code Accepted 2026-12-25, D-BR-073.
- [x] [open] (review 2) N1 (done 2026-12-24: the log row carries `held_by_cap`); N2 (done 2026-12-24: `_bump` restarts an expired counter); N3 (done 2026-12-24: the cache flag never outlives the session) and a token without `sid` shares one key per person; N4 set-password answer leaks existence by letter case of the masked target and by SMTP timing; N5 check antd preset tag colours against the mockup tokens **Done 2026-12-25: N4 and N5 done (D-BR-087); a token without `sid` shares one key per person: accepted, Keycloak always sends it.**
- [x] [open] (3.3) The unit and item group of an existing item cannot be changed in the screen; the "merge" action beside the similar-name warning is only a warning Done 2026-12-25 (D-BR-074): group any time, unit only before stock (`PATCH /br/items/{id}/classification/`, drawer).
- [x] [open] (3.2) MERGE target can only be the item suggested by an identical name; choosing another item needs an item picker in the review screen Done 2026-12-25 (D-BR-074): a search box in the review screen; another unit is refused.
- [x] [open] (walk 2026-12-26) FIXED 2026-12-26: `make schema` now prints 0 errors (the 13 were `unable to guess serializer` on the step views of purchase and transfer, not the OTP class; each step now shows its own body, and the OTP class has a schema extension). Was: `make schema` prints 13 errors: the schema generator cannot resolve `apps.br_comms.authentication.OtpGatedAuthentication` (it needs an `OpenApiAuthenticationExtension`). Not checked whether it predates this work. The API still answers.
- [ ] [open] (walk 2026-12-26) "Something went wrong" seen once on `/br/org` right after entering the sign-in code as `sk.lkm`; the next visit was fine and it did not repeat. Cause unknown (a request made before the session was ready?). Watch for it; if it repeats, read the browser console and the network tab.
- [ ] [open] [BR input] (walk 2026-12-26) A Store Keeper is shown "not allowed" on the item page (`/br/items` needs `br.items.manage`) while the API list answers read-only. TBD (ask BR): may a keeper see the item list read-only?
- [ ] [open] (walk 2026-12-26) The test user "Mobile Only Test" (01711999001, role REQ-LKM) made for TC-MOBILE-10 stays as an active login: `make seed-br-reset` only makes the "Test Keeper …" people inactive. The reset now also makes people named "Manual Test …" inactive (test added); name walk-made people that way. Lock "Mobile Only Test" in Users & roles.

- [ ] [open] (walk 2 2026-12-26) A new user gets four mails in the same second: "account created" (to the person), two "role assigned" notices for one assignment (core's "gave X a role" and BR's "X was given role") and the set-password mail. Noise for the person; decide which to keep (the matrix can switch one off).
- [ ] [open] (walk 2 2026-12-26) After a wrong sign-in code the Continue button looks enabled with empty boxes; clearing the boxes needs BackSpace in the last box (ctrl+a does not clear). Cosmetic, Keycloak theme.
- [ ] [open] (walk 2 2026-12-26) Set-password page opened from the mailed link shows "Send the code" twice (label and button). Cosmetic.
- [ ] [open] (walk 2 2026-12-26) The work-type list holds two inactive "E2E" junk rows. Minor; the reset could remove or hide them.
- [x] [open] (walk 2 2026-12-26) REQUIREMENTS §9 said "lock after 3 wrong OTPs"; the system allows 5 tries per code and locks after 3 unused codes in a row. FIXED: wording corrected.
- [x] [open] (walk 2 2026-12-26) "Mobile Only Test" login stayed active after a reset. FIXED: `seed-br-reset` now also makes it inactive.
- [x] [walk 2 2026-12-26, PASS] Chrome walk of the core story on a freshly reset demo: new user and set-password (weak password refused, wrong code "N tries left"), keeper dashboard; direct out 800 ERC + 350 GFN liner (limit warning, In-Charge Send back with comment, approve, AEN approves the over-limit line, Issue with OTP twice: challans 0074 and 0075); Recovered 285 U/S approved, stock shows clips 1,050 Petty and 285 S A Return U/S; requisition partial issue 5 of 8 with collection code (challan 0076, Collected); transfer finder shows Laksam 184; receive of 12 of 15 with reason gives "Shortage: write-off waiting"; physical count with difference -2 sent to the In-Charge and approved at step 1 of 2; purchase requisition approved by the AEN at step 1 of 2; reports preview; admin pages (organogram, gangs, items, settings, matrix, wording, delivery log, audit, outbox, OTP preference, help) all load with no failed request. The "Print" buttons (challan PDF) were not pressed: they download a file (needs the user's yes); PDFs are covered by backend tests.

- [x] [open] (walk 3 2026-12-26) Notification texts (the bell list) kept the language they were written in. FIXED 2026-12-26: in-app rows keep both languages (migration `br_comms.0006`), the inbox answers in the `Accept-Language` of the screen and the bell asks again when the language is switched (tests `test_the_inbox_speaks_the_language_of_the_screen`, `NotifyPages.test.tsx`); checked in Chrome in English and Bangla. Rows made before the change keep their own language.
- [x] [walk 3 2026-12-26, PASS] Second Chrome walk, the rest of the workflows on a freshly reset demo: AEN dashboard (3 stores), approves purchase requisition step 1 of 2; rail map (layers, search "Laksam", office card with stock value, items, below reorder, monthly return status, people with Call); DEN dashboard (7 stores) approves step 2 of 2; requester on the phone app (sign-in with SMS code from the mock outbox, home with own area, My requests, New request in 2 steps, request tracker, Alerts, Profile with language and "Where codes are sent", sign out); keeper direct stock in (sent for approval); In-Charge approves a stock in and the phone requisition and rejects another with a comment; monthly return: keeper Mark as checked, In-Charge Submit gives Locked, "Submitted late", "Ask to re-open", and 5 mails (AEN, SAEN, DEN, CE, ADG) each with PDF and Excel in Mailpit; HQ dashboard (50 stores, returns 37 of 46); Bangla and English switch, A+ text size, notification list. Walk 4 (same day) did the rest: stock in against PR-2026-000001 with an attached paper (sent, In-Charge approved, "Purchase received"), the Chief Engineer dashboard (24 stores), the "not allowed" page (HQ opening Stock In), user lock and unlock (unlock of an inactive person is refused with "The employee is inactive"; lock asks to confirm; unlock restores Active), and the bell in both languages. Challan PDF download done with the user's yes (Requisitions, Issued, "Print challan" for CH/SSAEWAY-CML/2026/0072): `CH-SSAEWAY-CML-2026-0072.pdf`, 123 KB, 1 page A4, Bangla, emblem, number, date, receiver, item, three signature lines and a QR verify link; checked by eye. With the user's yes the other files were downloaded too (Chrome, to the Downloads folder): all 27 reports as PDF and Excel (54 files; every PDF starts with %PDF and every Excel opens as a workbook, e.g. stock ledger 151 rows), the B.R.E/1730 of Cumilla November (PDF 12 pages Bangla, 77 KB; Excel 26 KB), the transfer challan CH/SSAEWAY-LKM/2026/0061 and gate pass GP-2026-000002 (1 page each), and the count sheet PV-2026-000001. Word files were not asked for and not downloaded.

### [limit] known limits accepted for v1.0 (39)
Each is a limit with a workable answer today (see D-BR-065). Reopen one only if BR asks. Not counted as open work.

- [~] [limit] (10.1) The demo holds fewer items and less value per store than the mockup draws, and a reset takes a little over 3 minutes (D-BR-107).
- [~] [limit] (2.2) At most 20 one-time codes per network address in ten minutes. An office where more than 20 people behind one address sign in within ten minutes is held up; the number is `IP_MAX_SENDS` in `br_comms/otp.py`. Raise it if BR has such offices. Found 2026-12-25; the double count of each sign-in is fixed.
- [~] [limit] (4.1) Limits are shown per store, one at a time; the item picker searches the item master (2 letters). No bulk edit and no per-pool tiers UI beyond the modal.
- [~] [limit] (4.4) Papers are required only before submit for PR and sourced kinds; the type of paper (contract / inspection / challan slot) is not stored, only the files. Inspection on receipt is not wired (4.4 has no inspection state).
- [~] [limit] (8.4) A line's jurisdiction is edited from a track popup only; there is no line list screen.
- [~] [limit] (8.3) The page is tested with `MapView` and maplibre mocked (no WebGL in jsdom): layer paint, click hit-testing and flyTo are covered only through the fake map.
- [~] [limit] (8.3) The profile link goes to `/br/users?q=<name>`; the users page now reads `q` (audit phase 8), there is still no per-user page.
- [~] [limit] (8.1) Junction and terminal flags come from the demo file only (OSM `railway=halt` is now stored as a halt, 2026-12-24).
- [~] [limit] (7.2) A requester (MOBILE) now sees "no dashboard"; the phone home exists since phase 9. Users with no BR role also see this text instead of core's home.
- [~] [limit] (6.5) Only direct stock-out and requisition issues are "issues". Transfers out are in the transfer report and the ledgers.
- [~] [limit] (6.5) Requisition list, by employee and entitlement read `BrReqInfo` (BR requisitions) and the entitlement JSON stored at submit; requisitions made outside BR have no row.
- [~] [limit] (6.5) Entitlement report shows what the rules said at submit. A live "what is left now" per employee is not built.
- [~] [limit] (6.4) Common filters are office, pool, grade, search and a date range. The mockup's other filters (gauge, status, employee) arrive with the reports that need them (6.5).
- [~] [limit] (6.4) The preview drawer shows the first 500 rows only; paging or search inside the preview is not built. Schedules (email a report) are 6.5+.
- [~] [limit] (6.3) Reminders and the due-date sweep run once a day at 06:00; a return drafted late in the day is reminded the next morning. Draft job catches up on any day after the draft day, but only for last month.
- [~] [limit] (6.3) The paper preview is the whole PDF in a frame; the pool tabs only show row counts and do not scroll the frame.
- [~] [limit] (6.2) Excel keeps one sheet per pool; the paper has a "Page n of m" per pool, so Excel has no page numbers. Font name is Nirmala UI (set by name, not embedded).
- [~] [limit] (5.3) The PR approve/send-back/reject have no comment box for approvers outside the PR detail; the Approvals inbox answers through the engine only (no reduced quantities there).
- [~] [limit] (5.2) The finder's "Needed at" lists only stores that have an open request; an order from the finder needs an open request line for the item.
- [~] [limit] (4.8) The stock view is built in memory and paged in Python: fine for a few thousand rows per scope, to be moved into SQL if a HQ user's scope grows large. Rows with no balance (an item never received) are not listed, so "out of stock" means a balance row at zero.
- [~] [limit] (4.8) The view button of an approval opens the document link; the approver cannot yet open an audit sheet (`br.audit.run`) or other store screens they lack permission for, so the inbox row carries the detail line instead (a read-only detail page is TBD).
- [~] [limit] (4.7) Lot and serial tracked items and non-free statuses (reserved, blocked, quality) are not counted; only free bulk stock.
- [~] [limit] (4.7) Stock held back (reserved) by an open requisition cannot be written down: a shortage above free stock fails at approval. Quantities of ft-in items are shown as decimals on the sheet and PDF.
- [~] [limit] (4.6) The pool move form is a tab of `/br/returns`; the row action on the current stock page exists since D-BR-097.
- [~] [limit] (4.6) A damage report or pool move takes the quantity from the fullest places of one pool and grade; one item per report. Several items need several reports.
- [~] [limit] (4.6) The Recovered tab receives one item per submit with rate 0; the full 4.4 form (rate, papers) is at `/br/in`. The recovered grade list is S/H and U/S only.
- [~] [limit] (4.6) The damage approver link opens `/br/returns?tab=damage`; the BR Approvals inbox (4.8) lists it too.
- [~] [limit] (8.1) `RailLine.km_start` is never applied, so a store with ranges on several lines links its sections to the lowest overlapping range; popups list all gangs of the store, ignoring `Gang.km_from/km_to`.
- [~] [limit] (8.1) A demo re-import now leaves stations and lines that are OSM or hand-edited alone (edits set `source=MANUAL`); stations/lines edited before this fix still say DEMO and would be reset once.
- [~] [limit] (8.3) The station popup for an AEN/DEN opening their own office shows "outside your scope" (fan-out, office legend and the fit button were added 2026-12-24).
- [~] [limit] (2.3) Per-office matrix overrides are not built (the matrix is organisation-wide); add `office` to `MatrixCell` if BR asks
- [~] [limit] (1.5) Display-name template setting for the office form preview. (AEN and SAEN as one box: the mockup itself says "AEN / SAEN Cumilla" as one office, so it stays one box.)
- [~] [limit] (1.4) Section `line_id` (rail line) with the map prompt
- [~] [limit] (3.4) The grid shows one row per item and pool (all pools for an item with no allowed-pool list); the unit rate is one per row, applied to its grades

### [human/browser] a person or a browser check (4)
- [ ] [human/browser] (due work 9) 104 rows of `docs/MANUALS.md` have no PASS of a run by hand or in a browser: TC-STORE 29, TC-MAP 12, TC-TRANSFER 12, TC-MOBILE 10, TC-OPEN 9, TC-PR 7, COMMS 6, TC-ITEMS 6, ITEM 4, TC-DASH 3, TC-SCOPE 2, TC-RETURN 2, TC-SCHED 2 (counted by a script). Many are covered by an automated test or by `make e2e-br`; the row must say which.
- [ ] [human/browser] (10.3) First start on the VM with `deploy/br/compose.prod.yml`: these files have never been started. The owner does it (D-BR-102, `docs/DEPLOY.md` B).
- [~] [human/browser] (9.1) Install the phone app on a real Android phone (Chrome, Android 9 or later) and take a screenshot of the install prompt. The 360x740 screens are done: `docs/reports/screens/phase-9-phone-360x740.jpg`. **Skipped by the owner, 2026-12-25; the steps are in `docs/MANUALS.md` for later.**
- [x] [human/browser] (8.1) Run `deploy/br/maps/fetch.sh` once on a clean `bin/`: its checksum check was never run **Done 2026-12-25 with an empty `bin/`: pmtiles 1.28.0 downloaded, checksum matched, Bangladesh cut from the build of that day (zoom 0 to 14, 188 MB).**
- [~] [human/browser] (2.1) Put the CloudXino key and secret in `.env`, set `SMS_PROVIDER=cloudxino`, restart, run `manage.py sms_check`, then send one real SMS (D-BR-084) **Skipped for now by the owner, 2026-12-25; the mock provider stays on.**
- [x] [human/browser] (3.1) Databases seeded before audit 3 keep the old pool colours and Bangla names (`ensure_masters` never overwrites an admin's wording). Fresh seeds are right; fix the live dev DB by hand or reseed. Checked 2026-12-25: the live pool colours are right; only the names lack the word "Stock" ("Imprest" and not "Imprest Stock"), which is what AGENTS.md uses. Left as the admin's wording.
- [x] [human/browser] (3.4) Opening-stock screenshot after approval waits for the phase 4 stock page. The per-office In-Charge switch works since 4.1. Papers attach to the whole session (per-row attach not built). **Done 2026-12-25: `docs/reports/screens/walk4-opening-stock.jpg`; every store of the story has approved opening stock.**
- [x] [human/browser] (4.1) The per-office In-Charge override that 3.4 deferred now works for opening stock through `policy.chain_for`; MANUALS TC-STORE-* are manual steps, not yet run by a person. **Done 2026-12-25: walked in Chrome (`browser-walk-2026-12-25.md`) and step 2 of `make e2e-br`.**
- [x] [human/browser] (4.3) **E2E not green.** `frontend/e2e/br-direct-out.spec.ts` is written (own stock at Cumilla, Mailpit codes) and ran up to the sign-in code step of the live stack: the code boxes did not accept the Mailpit code in headless Chrome (the gate returned to the code step). The wizard itself is covered by 7 vitest tests. Fix the sign-in helper for the BR code gate (DONE 2026-12-25: `frontend/e2e/br-helpers.ts` signs in with the code; the spec uses it and has to be run again in 10.2; a shared BR e2e login helper was needed), then run: `E2E_BASE_URL=http://localhost:38080 MAILPIT_URL=http://localhost:38025 pnpm exec playwright test br-direct-out`. **Done 2026-12-25 (10.2: `br-helpers.ts` types the code; steps 3 to 5 of `e2e/br-demo.spec.ts`).**
- [x] [human/browser] (4.3) The wizard was not tried at 1366x768 by eye; the layout uses wrapping grids only. **Done 2026-12-25 (10.2: driven in a browser at 1366 wide).**
- [x] [human/browser] (6.1) Screenshot of the printed challan against `theme.html#challan`: a human takes it. **Done 2026-12-25: `docs/reports/screens/demo/5-challan-*.jpg` (step 5 of `make e2e-br`).**
- [x] [human/browser] Run `deploy/br/maps/fetch.sh` with internet to get `bangladesh.pmtiles` (UPSTREAM-008 is done). Done 2026-12-25: 188 MB `bangladesh.pmtiles` cut with fetch.sh; the map shows the base map and is served with range requests (206).
- [x] [human/browser] (8.2) Glyphs and sprites under `frontend/public/br/map/` are not bundled: the base style has no text layers, so no font is needed yet. Place names in 8.3 come from our station layer; if it needs map text, decide the font (new fonts need a DECISIONS entry) and add a download script. **Closed: station and office names are drawn by the page in its own font (`screens/demo/11-map.jpg`), so no map font is needed.**
- [x] [human/browser] (8.2) `fetch.sh` was syntax-checked only (no internet run): the builds list URL and the CLI release name pattern are from memory and need a first real run. Run for real 2026-12-25: it works as written (pmtiles 1.28.0, latest Protomaps build, 188 MB, 70 requests).
- [x] [human/browser] (8.1) Import the real OSM file (HDX 'Bangladesh Railways (OpenStreetMap Export)' or Geofabrik) and check the unmatched report; the demo positions are approximate. Human: download it (ODbL) and run `import_osm`. Done 2026-12-25 (D-BR-070): real export imported, 60 of 86 stations matched after the name fix; BR still maps the unmatched names by hand.
- [x] [human/browser] (7.2) Six-variant screenshots, sparkline and HQ stores table (S9): owner to accept the deferral or schedule them in Phase 10. NOTE (2026-12-24): scheduled in phase 10 (D-BR-048 (18)). PARTLY (2026-12-24): DEN and Keeper variants and the stores table with its sparkline were walked (docs/reports/screens); HQ, AEN, In-Charge and Admin screenshots remain. **Done 2026-12-25 (10.2, same files).**
- [x] [human/browser] (7.2) Narrow screens: the donut and charts are not checked at 360 px in a browser (S10). Done 2026-12-25: measured at 360 px in Chrome; the header made every page scroll sideways, fixed (D-BR-070). Charts not looked at one by one.
- [x] [done] (7.1 DONE 2026-12-24 on the live DB: 17493 rows) Numbers in snapshots made before this audit are rebuilt with `br_dash_backfill --rebuild`; run it once on every existing database.
- [x] [human/browser] (6.5) Report groups on the page are stock, transactions, issues, requisitions, ledger (the mockup's grouping was not followed exactly: human check against `theme.html#reports`). **Done 2026-12-25 (D-BR-105): the groups are those of `theme.html#reports`, with the BR prescribed forms.**
- [ ] [human/browser] (6.4) Samples for Cumilla (6 reports × 3 formats) are in `docs/reports/samples/`; the PDF layout is not compared with the pilot PDFs: a human check.
- [x] [human/browser] (6.3) Acceptance screenshot: Mailpit with the PDF + Excel mails to AEN-CML, SAEN-CML, DEN1-CTG, CE-E, ADG-INFRA. The recipients come from the notification matrix (`br.return.submitted`: AEN, SAEN, DEN in scope); CE and ADG get it only if the matrix names them. Check the matrix with the human, then walk TC-RETURN-01 in the browser. **Done 2026-12-25: step 9 of `make e2e-br` shows "Mailed to" AEN, SAEN, DEN, CE and ADG; the CE and ADG are in the default matrix (`test_the_ce_and_the_adg_are_mailed_the_submitted_return_by_default`).**
- [ ] [human/browser] (6.2) Header text (district, branch line, signature titles) follows the module doc; a human must compare the printed page with the paper B.R.E/1730 and `theme.html#monthly` (screenshot).
- [x] [human/browser] (all) Screenshots for the prompts' acceptance rows: a human takes them (the Chrome tool shows them in the session only). **Done 2026-12-25: `docs/reports/screens/`, the demo story in `screens/demo/`.**
- [x] [human/browser] (5.3) Screenshots of the PR list and detail (the Chrome tool is not connected); no Playwright e2e (sign-in code gate). **Done 2026-12-25: step 8 of `e2e/br-demo.spec.ts`.**
- [x] [human/browser] (5.2) Screenshots of the finder, order drawer and detail timeline (the Chrome tool is not connected); a human takes them. PARTLY (2026-12-24): transfer page screenshot taken 2026-12-24 (docs/reports/screens/transfer-page.jpg); finder and drawer not opened. **Done 2026-12-25: `screens/demo/7-where.jpg`, `7-sent.jpg`, `7-received.jpg`.**
- [x] [human/browser] (5.2) No e2e for transfers (the sign-in code gate blocks Playwright, see 4.3); TC-TRANSFER-1 to 8 need a manual run. **Done 2026-12-25 (10.2: step 7 of `e2e/br-demo.spec.ts`).**
- [x] [human/browser] (4.9) Human: walk demo script steps 2-6 in a browser and the Manual TC-STORE rows (1, 13), then fill the Test run log with a real tester name. Not done by the agent (no browser). **Done 2026-12-25: `make e2e-br` clicks steps 1 to 12; every workflow was walked in Chrome (`browser-walk-2026-12-25.md`).**
- [x] [human/browser] (4.9) The milestone tag `v0.1-store` and the CHANGELOG heading are made by `/phase-done 4`, after `/audit-phase 4`, so audit fixes are inside the tag (a tag cannot be moved). Done: the tag exists.
- [x] [human/browser] (S7) The 8.3 screenshots and the 8.2 same-origin check with a real file need a real browser and `bangladesh.pmtiles`; do them after UPSTREAM-008 and `fetch.sh`. Same-origin check done 2026-12-25: the real file is served by Nginx with range requests (206) and the map draws the base map (docs/reports/screens/ walk). The 8.3 screenshots are in the walk-5 set.
- [x] [done] (2.4) Screenshots of matrix, wording preview, delivery log and bell (acceptance asks for them): the browser tool was not connected, so only component tests ran. Take them in the first browser session and put them in `docs/reports/` DONE: screens walk5-matrix, walk5-wording, walk5-deliveries (2026-12-24)
- [x] [human/browser] (2.2) Real Keycloak password policy check of the set-password flow (only the mock adapter and the policy error mapping are tested) **Done 2026-12-25: `e2e/br-admin.spec.ts`: seven characters are refused, a good password signs in.**
- [x] [done] (2.1) Screenshot of the Mailpit message and the outbox page (no browser tool); the message was checked through Mailpit's API DONE: screens walk5-sms-outbox, walk5-mailpit (2026-12-24)
- [x] [human/browser] (2.1) Set Keycloak realm SMTP by hand (or in the realm import) as described in DEPLOY.md; not done in this repo **Done 2026-12-25: the realm import already names Mailpit, so a local install needs nothing; Gmail on the VM is a step of DEPLOY.md, done with the manual deployment.**
- [x] [human/browser] (1.7) Eyes-on run of MANUALS ORG-5, ORG-11 to ORG-21 in a browser (sign-in with the demo users against real Keycloak included) **PARTLY 2026-12-25: ORG-5, 11, 13, 14, 15, 18, 21 pass in the browser; ORG-12, 16, 17, 19, 20 come with due work 9.**
- [x] [human/browser] (1.6) Manual test of the acceptance items (new user log line, role scope change) in the browser; the browser tool was not connected **PARTLY 2026-12-25: the new user is done in the browser; the role scope change is ORG-19, due work 9.**
- [x] [human/browser] (audit 2) Screenshots and a manual run (2.1 Mailpit mail and SMS outbox page; 2.2 `sk.cml` sign-in with a code from Mailpit; 2.4 matrix, preview, log, bell; MANUALS COMMS-2, 7-10, 14-17). Human-only: the browser tool is not connected. Do these in the phase-2 sign-off **PARTLY 2026-12-25: COMMS-14, 16 and the sign-in pass in the browser; COMMS-2, 7 to 10, 15, 17 come with due work 9.**
- [x] [human/browser] (audit 2) Throwaway databases `test_smart_inventory_audit22*` may remain on the postgres container after the 2.2 audit; drop them with `DROP DATABASE` if present Dropped 2026-12-25 (4 databases, none left).
- [x] [human/browser] (review 2) Acceptance evidence still owed by a person (S8): screenshots and the manual run of COMMS-2, 7-10 and 14-17, recorded in MANUALS.md **PARTLY 2026-12-25: see (audit 2).**
- [x] [human/browser] (3.2) No manual eyes-on run of the clean-up screen (no browser) **Done 2026-12-25: the 526 rows uploaded in the browser, `screens/demo/admin-clean-up.jpg`; the batch stays a draft for BR.**
- [x] [done] (3.4) "Current stock shows the same quantities (test + screenshot)": proven by the ledger test; the current-stock screen is phase 4, so no screenshot yet DONE: screen walk5-current-stock (2026-12-24)

### [BR input] input from Bangladesh Railway (9)
- [ ] [BR input] (6.2) Sanctioned stock (অনুমোদিত মজুদ) of each item: the column of the B.R.E/1730 stays empty until BR gives the figures.
- [ ] [BR input] (10.4) The ToR text itself, for the clause numbers of `docs/TOR-COMPLIANCE.md` (only §3.4 and §5 are known).
- [ ] [BR input] (5.1) BR's own wording of the transfer order (`br.transfer.order_text_bn`); a built-in Bangla sentence is used. TBD (ask)
- [ ] [BR input] (5.3) Whether the Store In-Charge approves a purchase requisition before the sub-division (built: AEN/SAEN first). TBD (ask)
- [ ] [BR input] (1.4) Km notation `298/1`: whether the number after the slash is a kilometre post (stored as 298.100). TBD (ask)
- [ ] [BR input] (10.1) Challan numbers: the mockup counts per office (`CH/CML/2026/0412`), so the demo does too (`CH/{store}/{year}/{0001}`, D-BR-099). A new install counts for the whole railway until the format is set in Settings, Number series. TBD (ask): the format Bangladesh Railway wants.
- [ ] [BR input] (help page) Helpdesk name, phone and hours for `/br/help` (the mockup shows a helpdesk card). TBD (ask)
- [x] [BR input] (4.4) Confirm or replace our proposed Bangla stock-in receipt (`/br/in/list`, "মাল প্রাপ্তির রসিদ"); no BR form is on file (D-BR-056). **No BR form exists (user, 2026-12-25): ours stays, D-BR-085.**
- [x] [BR input] (4.5) Bangla return voucher: no BR paper form exists in `docs/`; ask BR for the form and whether it has its own number series. (Returns from a direct stock out are built, D-BR-054.) **No BR form exists (user, 2026-12-25): not printed, D-BR-085.**
- [x] [BR input] (3.2) `docs/data/item-mapping.xlsx` is not produced yet (run `item_cleanup --export` or use the screen's export when BR reviews). **Done 2026-12-25: a review workbook in English and Bangla (duplicate pairs, 335 items with decision columns, the old list). When it comes back filled in, enter the answers in the clean-up screen or the rules.**
- [x] [BR input] (4.2) Stock with no cost under a value limit goes for approval (user, 2026-12-25, D-BR-078; `test_stock_with_no_cost_under_a_value_limit_needs_approval_and_says_why`)
- [x] [BR input] (4.3) Requested-by-gang filtering of the person list needs gang members in HRM; a store with no gangs can only use "Other employee" or "Office use". **User, 2026-12-25: stays as it is; stores add their people to gangs in the staff screen (D-BR-086).**
- [x] [BR input] (6.1) Gate pass format has no BR sample (Q4); it reuses the challan layout. **No BR form exists (user, 2026-12-25): ours stays, D-BR-085.**
- [x] [BR input] (8.1) `docs/data/lines-define.json` is the demo's station sequences: BR to confirm lines, gauges (dual gauge sections), double-line stretches and speeds. **No confirmed data (user, 2026-12-25): demo and OSM data stay, D-BR-085.**
- [x] [BR input] (8.1) No `Place` data (bridges, level crossings) is seeded or imported from OSM; needs BR's list or OSM `railway=level_crossing` / `bridge` handling. **Imported from OSM, D-BR-083.**
- [x] [BR input] (8.1) Jurisdiction is the nearest store to each segment's midpoint, not BR's real section boundaries; the edit screen and manual ranges arrive with 8.4. The import links existing sections by km overlap only; the demo sections have no km ranges, so none are linked yet. **No confirmed data (user, 2026-12-25): demo and OSM data stay, D-BR-085.**
- [x] [BR input] (8.1) Office positions: HQ and stores come from the organogram's lat/lon or their station; offices with neither are missing from the offices layer (Q6 with BR). **No confirmed data (user, 2026-12-25): positions stay as they are, D-BR-085.**
- [x] [BR input] (6.5) Ledger summary columns: the prompt lists "receive" and "grant" without saying what they are. Built as: purchase, audit in, issue return (recovered), direct in, other in (adjustment, pool move, other), transfer in; issue (requisition), transfer out, damage, audit out, direct out, other out. Ask BR. **User, 2026-12-25: the current columns stay (D-BR-086).**
- [x] [BR input] (6.4) Stock overview: subtotals per division and zone (user, 2026-12-25, D-BR-076; `test_the_overview_adds_a_subtotal_per_division_and_zone`)
- [x] [BR input] (6.4) Dead stock: only issues and transfers out count as moving (user, 2026-12-25, D-BR-075; `test_only_stock_leaving_makes_it_live_a_receipt_does_not`)
- [x] [BR input] (6.4) Stock register: own columns for pool and grade moves (user, 2026-12-25, D-BR-079; `test_a_pool_move_has_its_own_register_columns`)
- [x] [BR input] (6.2) Reversed documents: both left off the B.R.E/1730 when in the same month (user, 2026-12-25, D-BR-077; `test_a_document_reversed_in_its_own_month_is_not_printed`)
- [x] [BR input] (6.2) The month's issue to a gang or person for requisition issues uses the requisition's work type; direct issues use `work_desc_bn`. Check the wording with BR (Q-list). **User, 2026-12-25: the wording stays (D-BR-086).**
- [x] [BR input] (2.1) Real HTTP calls of BulkSMSBD, MiM SMS and cloudxino.com (stubs stop at "not written yet"); confirm each vendor's endpoint and fields from their account documentation **CloudXino chosen and written, D-BR-084; the other stubs stay unused.**
- [x] [BR input] (1.3) `aen_code_override` is not stored (needs BR to say if the override is real) **User, 2026-12-25: the code stays CGD, CHT stays a remark (D-BR-086).**
- [x] [BR input] (1.3) `br.role.name_pattern` and `br.office.display_template` removed: names are fixed or typed on the office (user, 2026-12-25, D-BR-082)
- [x] [BR input] (0.2) Merge CR-107 in the Smart Inventory repo; check the Keycloak `${KC_LOGIN_THEME:spectrum}` placeholder **Done 2026-12-25: merged (`85a6604`); the fresh deployment shows the BR sign-in theme.**
- [ ] [BR input] (3.2) BR must check the mapping: approve a real batch in the screen and regenerate `fixtures/items_clean.json` with `export_clean_items --batch <id>` (it now holds the rules' suggestion, `approved: false`)
- [x] [BR input] (3.2) Possible further duplicates the rules cannot see (stretcher bar spelled `স্টেছারবার` and `স্ট্রেছারবার`, `টাম্বলার`/`টাম্বলার লিভার`): the reviewer merges them by hand; a "similar names" hint would help **Done 2026-12-25 (D-BR-104): the clean-up screen names look-alikes; the reviewer merges.**
- [ ] [BR input] (3.2) Item groups (core categories PW-RAIL, PW-FISH, ...) are guessed from the first words; 101 of 335 names fall in MISC. BR to confirm the groups
- [x] [BR input] (3.4) Papers for the whole opening stock, none after the lock: confirmed by the user 2026-12-25; it was already built (`AttachmentList` on `/br/opening`, `is_open` in `services_opening.register`), this line was out of date
- [x] [BR input] (3.4) The DEN may approve opening stock when the chain names the division; CE/ACE may not (user, 2026-12-25, D-BR-080; `test_a_chain_that_names_the_division_ends_with_the_den`)

### [phase 9] phase 9 (mobile) (0)
- [x] [phase 9] (4.4) The source batch is made inline on first use; no screen to edit or retire batches; kind `OTHER` exists in the model but no form uses it. (needs a new screen: batch list / In-Charge close list; no screen exists to hang the button on) **Closed by D-BR-097: list with edit and finish. Kind `OTHER` stays unused.**
- [x] [phase 9] (4.4) A recovered receipt may exceed the expected quantity (no cap); the badge simply closes. The In-Charge close button has no screen yet (API only). (needs a new screen: batch list / In-Charge close list; no screen exists to hang the button on) **Closed by D-BR-097: the In-Charge closes it on Returns, tab Recovered. No cap is an accepted limit.**
- [x] [phase 9] (4.5) The mobile app side (requester asks from the phone, picks collector) is phase 9; the office writes requisitions through the API only: there is no office "new requisition" form yet (the page lists, approves, issues, collects). **Closed by 9.2 (D-BR-095); the office form came with D-BR-087.**
- [x] [phase 9] (5.1) Inspection report has no file attachment (DATABASE listed `report_file`); add with the 5.2 UI. **Closed by D-BR-097 (core files, not a `report_file` column).**
- [x] [phase 9] (4.8) Pool move from a stock row (4.6 TBD) and the monitoring dashboard badge for waiting approvals are not added; no BR stock mobile view. **Closed: "Move" on a stock row (D-BR-097); phones show stock in words (D-BR-095) and the officer home counts what waits.**
- [x] [phase 9] (2.3) SMS to a person with only a mobile number uses the mock provider; real SMS needs the provider calls (see 2.1 TBD) **Closed: the CloudXino calls are built (D-BR-084); the keys and one real SMS are the (2.1) item above.**
- [x] [phase 9] (2.2) Mobile (PWA) OTP sign-in `MOBILE_SIGNIN`: service supports it, no endpoint yet (phase 8) **Closed by D-BR-095: the phone uses the usual `LOGIN` code; `MOBILE_SIGNIN` stays unused.**

### [phase 10] phase 10 (demo) (0)
- [x] [phase 10] (10.1) Demo seed: give Cumilla its km range on Akhaura – Laksam – Chattogram (45.277 to 71.3; the automatic ranges give it none, though its gangs work Laksam – Cumilla; set by hand on the demo stack on 2026-12-25), and switch off the nine "E2E clip" items left by the e2e runs (PW-00001 to PW-00009). Remove the walk's test entries with a demo reset (needs the user's yes). **Done 2026-12-25 (10.1: the seed gives the range, the reset removes the junk items).**
- [x] [phase 10] (9 review N4) Two queries per line in the list of returnable items, and the item search of the phone loads all matching ids. At most 50 requisitions of one person: accepted. **Done 2026-12-25: two queries for the whole list. The phone search reads ids only, by index.**
- [x] [phase 10] (10.1) `make seed-br-reset` in 3 minutes: took 6 min 15 s under load. **Done 2026-12-25: 3 min 17 s for 45 stores, with another project still running (target 3 min).**
- [x] [phase 10] (6.4) (Scope on every report with real rows is tested since 2026-12-24. The filters bar stays global, D-BR-068.) Dead stock and opening stock samples hold no data rows. Moved 2026-12-25: 10.1 seeds the data, then the samples are made again. **Done 2026-12-25: samples made again from the demo story; dead stock with a limit of 2 months, because the story is 4 months long.**
- [x] [phase 10] Dashboard deferrals: six-variant screenshots, sparkline, HQ stores table (D-BR-048 (18)). **Done 2026-12-25: the table and the sparkline exist; the six variants are taken by step 10 of `e2e/br-demo.spec.ts` (`docs/reports/screens/demo`).**
- [x] [phase 10] (7.2) The demo stock carries no rates, so every value tile and the category donut read 0. Seed priced receipts in `seed_br_demo`. **Done 2026-12-25 (10.1: every receipt of the story carries a rate).**
- [x] [phase 10] (7.1) The demo database has no snapshots until `make migrate` and `python manage.py br_dash_backfill` are run once (add to the seed or `make seed-br`; the seed is a BR file, so it can call `services.backfill`). **Done 2026-12-25 (10.1: the story writes the snapshots).**
- [x] [phase 10] (6.2) A receipt that came in with no BR paper (seeded opening) shows "প্রাপ্তি" with no source or voucher. Normal for demo data; real receipts carry kind, source and voucher. **Done 2026-12-25 (10.1): every receipt of the demo has a BR paper with its source.**
- [x] [phase 10] (3.4) The seeded demo has no opening-stock data yet (the demo story needs the Cumilla opening stock: add to `seed_br_demo` in phase 10, when real rates are known, Q3) **Done 2026-12-25 (10.1: every store of the story has opening stock).**

### [future] later / not planned (1)
- [ ] [future] (2.4, core, flaky) `apps/identification/tests/test_sessions.py::test_500_units_are_issued_in_under_three_seconds` took 3.13 s against a 3 s limit during a full run on a busy machine; passes alone (111 s wall incl. container start). Wall-clock assertion: fix upstream; BR must not edit core.

## Prerequisites (outside this repo)
- [x] [BR input] Smart Inventory phases 0–9 built and tagged **Closed: Smart Inventory v1.1.5 is merged here.**
- [x] [core] SI-CR-01 … SI-CR-06 applied in Smart Inventory (`docs/upstream-cr/`)
- [x] [BR input] Official BR logo at `docs/images/br-logo.png` and government emblem at `docs/images/gov-emblem.png` **In use since 2026-12-25, D-BR-085.**

## In progress

Nothing half done. All prompts 0.1 to 10.4 are in Done; `v1.0-demo` is tagged. Next: the six `[open]` items, mypy and CI first, then the manual rows.

## Next
- [x] 8.2 Self-hosted base map (PMTiles + MapLibre) (`phase-08-02-basemap-pmtiles.md`)
- [x] 8.3 Rail map screen (layers, search, popups, people) (`phase-08-03-map-ui.md`)
- [x] 8.4 Map details editing and attachments (`phase-08-04-map-editing.md`)
- [x] 10.1 Realistic demo data (`phase-10-01-demo-seed.md`)
- [x] 10.2 Demo script and end-to-end tests (`phase-10-02-demo-script-e2e.md`)
- [x] 10.3 Deploy: fresh deployment on localhost instead of the VM, D-BR-102 (`phase-10-03-vm-deploy.md`)
- [x] 10.4 ToR compliance note and v1.0-demo (`phase-10-04-tor-compliance-tag.md`)

## Backlog / later
- [x] Focus later: whether a store keeper may raise a requisition on a requester's behalf in the office app (needs its own permission; decide with the requisition prompts) DONE (2026-12-24): D-BR-048 (10): `br.req.raise_for` (SK, SSAE) is needed for `via=OFFICE`; the requester gets `br.req.raised_for`.
- [ ] [future] Real SMS gateway (BulkSMSBD / MiM SMS / SendMySMS): implement one adapter class
- [ ] [future] Drawing new line geometry on the map
- [ ] [future] Smart HRM integration (employees, SSO)
- [ ] [future] Native Flutter app with push notifications
- [ ] [core] AI demand forecasting (upstream Smart Inventory phase 15)
- [ ] [future] Mechanical / Electrical departments (new office levels)

## Bugs
| ID | Title | Steps / expected / actual | Status |
|----|-------|---------------------------|--------|

## Change requests
| ID | Title | Requested by / date | Status | Doc |
|----|-------|---------------------|--------|-----|

## Upstream requests (core changes for Smart Inventory)
| ID | Title | Status | Doc |
|----|-------|--------|-----|
| UPSTREAM-002 | Public edition routes and a Keycloak `set_password` | done (CR-108, merged 2026-12-24) | docs/change-requests/UPSTREAM-002.md |
| UPSTREAM-003 | A core test expects an empty resolver registry | done (CR-110, merged 2026-12-25) | docs/change-requests/UPSTREAM-003.md |
| UPSTREAM-004 | Public service to write approval steps | done (CR-108, merged 2026-12-24) | docs/change-requests/UPSTREAM-004.md |
| UPSTREAM-005 | Public call to collect one requisition issue | done (CR-108, merged 2026-12-24) | docs/change-requests/UPSTREAM-005.md |
| UPSTREAM-006 | Print-template registry | done (CR-108, merged 2026-12-24) | docs/change-requests/UPSTREAM-006.md |
| UPSTREAM-007 | Locked-record check on the attachment owner registry | done (CR-108, merged 2026-12-24) | docs/change-requests/UPSTREAM-007.md |
| UPSTREAM-008 | Nginx include hook and maps volume | done (CR-108, merged 2026-12-24) | docs/change-requests/UPSTREAM-008.md |
| UPSTREAM-009 | Attachment owner types readable by viewers, own upload permission | done (CR-108, merged 2026-12-24) | docs/change-requests/UPSTREAM-009.md |
| UPSTREAM-010 | Requisition approved by its writer | done (CR-109, merged 2026-12-25) | docs/change-requests/UPSTREAM-010.md |
| UPSTREAM-012 | Browser tab names the edition | done (CR-110, merged 2026-12-25) | docs/change-requests/UPSTREAM-012.md |
| UPSTREAM-011 | Sign-in page in the language of the app | proposed 2026-12-25, nice to have | docs/change-requests/UPSTREAM-011.md |
| UPSTREAM-001 | Edition hooks: shell slot, default language, login theme, authz tables (SI CR-107) | done (merged into Smart Inventory master with CR-108) | docs/change-requests/UPSTREAM-001.md |

## Done
- [x] 9.3 Store and officer screens on the phone (2026-12-25): store home, approvals (less than asked, paper details), quick stock out with the code and the open issues, officer home with a six-month chart. Audited and fixed (D-BR-098).
- [x] 9.2 Requester screens (2026-12-25): ask, follow, correct what was sent back, return unused items, messages that open the request. One-step sending with a key (D-BR-098).
- [x] 9.1 Phone app shell and sign-in (2026-12-25): `/m`, `/m/start`, install, role homes, set-password link for people with only a mobile number.
- [x] 8.4 Map details editing and attachments (2026-12-23). `PATCH` station/line/segment/place, `POST /br/map/places/`, `PUT /br/map/lines/{code}/jurisdiction/` (range, beyond-line, office and overlap checks), audit + `br.map.edited`, `EditDrawer` (details, place by click, km range table), attachments via the shared list; 21 pytest, 4 vitest. Left TBD: "Left TBD (8.4)". Next: 9.1. **Phase 8 sub-phases done: audit and close next.**
- [x] 8.3 Rail map screen (2026-12-23). `RailMapPage` (gauge colours, double-line dash, jurisdiction mode, station labels by `br.map.label_min_zoom`, office markers, places, search, layer panel, legend, info panel with people), `/br/map` with `br.map.view`, `GET /br/map/config/` and office popup `GET /br/map/offices/{id}/` (numbers only in scope); 3 pytest, 14 vitest. Left TBD: "Left TBD (8.3)". Next: 8.4.
- [x] 8.2 Self-hosted base map (2026-12-23). `deploy/br/maps/fetch.sh`, `deploy/br/nginx/maps.conf`, `features/br-map` (`MapView`, hand-written style, `baseMapPresent`), deps `maplibre-gl` and `pmtiles` (D-BR-047), UPSTREAM-008 for the Nginx include; 4 vitest. Left TBD: "Left TBD (8.2)". Next: 8.3.
- [x] 8.1 Rail map data model and OSM import (2026-12-23). `Station`, `RailLine`, `TrackSegment`, `Jurisdiction`, `Place`, `Section.line`; `import_demo_map` (86 stations, 29 lines, 89 segments) and `import_osm` (shortest path over the ways, matched and unmatched report); nearest-store jurisdiction ranges; GeoJSON layers and popup details (office numbers only in scope); core attachments (D-BR-046); 22 pytest. Left TBD: "Left TBD (8.1)". Next: 8.2.
- [x] Phase 9 closed (2026-12-25, tags `br-phase-9`, `v0.3-mobile`). Audit `br-audit-phase-9.md`; review FAIL then fixed (`br-review-phase-9.md`: a store person of another office could run a handover). Accepted: N3 and N4 of the review.
- [x] Phase 8 closed (2026-12-24, tag `br-phase-8`). Audit: bugs in 8.1 to 8.4 fixed (`br-audit-phase-8.md`); review PASS WITH FIXES (`br-review-phase-8.md`), open items under "Left TBD (review phase 8)". Due now: owner decision S4, UPSTREAM-008 and 009, `fetch.sh` and the OSM import, then `/start-task 9.1`.
- [x] Phase 7 closed (2026-12-23, tags `br-phase-7` and `v0.2-monitoring`). Audit: 7 bugs in 7.1 and 8 in 7.2 found and fixed (`br-audit-phase-7.md`); review PASS WITH FIXES, S1 to S3, S5, S6, S10, S11 and N1, N2, N5 fixed (`br-review-phase-7.md`), D-BR-044/045. Due now: screenshots of the six dashboards, then `/start-task 8.1`.
- [x] 7.2 Dashboards UI (2026-12-23). `features/br-dash` (page, cards, SVG charts, scope picker, return banner), `/` redirects to `/br/dashboard`, Reports page opens `?open=<code>`, `alerts` widget; 5 vitest, 1 pytest; walked in Chrome as aen.cml and sk.cml. Left TBD: "Left TBD (7.2)". Next: 8.1.
- [x] 7.1 Dashboard KPI services and snapshots (2026-12-23). `DailySnapshot` + 01:00 job + `br_dash_backfill`, scope-aware selectors on `stock_view` (tiles equal the report totals), `GET /br/dashboard/{type}/`, 13 pytest, D-BR-044. Left TBD: "Left TBD (7.1)". Next: 7.2.
- [x] Phase 6 closed (2026-12-23, tag `br-phase-6`). Audit: six bugs per prompt found and fixed (`br-audit-phase-6.md`); review PASS WITH FIXES, S1 to S7 fixed (`br-review-phase-6.md`). Due now: fix the Left TBD of phases 0 to 6 that can be fixed, re-walk the browser tests, then `/start-task 7.1`.
- [x] 6.6 Scheduled email reports (2026-12-23). `ReportSchedule`, `services_schedule.py`, beat 07:00 `br_reports.dispatch_scheduled`, event `br.report.scheduled`, `/br/report-schedules/`, schedule section on `/br/reports`, 9 pytest + 2 vitest. Left TBD: "Left TBD (6.6)". Next: 7.1.
- [x] 6.5 Report catalogue: transactions, issues, requisitions, ledger, consumption (2026-12-23). `ledger.py`, `reports_tx.py` (21 reports; 27 in all), 8 pytest. Left TBD: "Left TBD (6.5)". Next: 6.6.
- [x] 6.4 Report catalogue (stock group) and report page (2026-12-23). `catalogue.py`, six stock reports, PDF/Excel/Word export, `/br/reports` page, 9 pytest + 2 vitest, D-BR-042. Samples in `docs/reports/samples/`. Left TBD: "Left TBD (6.4)". Next: 6.5.
- [x] 6.3 Monthly return workflow and screens (2026-12-23). `MonthlyReturn` + migration, beat job, check/submit/lock/reopen/remind services, papers attached to the mail, month lock hook, `/br/monthly` page, 12 pytest + 3 vitest, D-BR-041. Left TBD: "Left TBD (6.3)". Next: 6.4.
- [x] 6.2 B.R.E/1730 generator (2026-12-23). `br_reports/bre1730.py` (`build_return`, `as_dict`), `bre_render.py` (A4 landscape PDF, Excel), route `GET /br/reports/bre1730/?office=&month=YYYY-MM&fmt=json|pdf|xlsx`, 6 pytest (balance vs ledger, transfer in transit, order, ft-in, PDF/XLSX, scope). Samples in `docs/reports/samples/`. Left TBD: "Left TBD (6.2)". Next: 6.3.
- [x] 6.1 Challan and gate pass (2026-12-23). `br_reports`: `bangla_number_words`, challan builder, WeasyPrint PDF with QR, 3 routes (issue challan, transfer challan or gate pass, public verification), D-BR-040, 19 pytest. Left TBD: see "Left TBD (6.1)".
- [x] Phase 5 closed (2026-12-22, tag `br-phase-5`). Audit CLEAN, review FAIL then fixed (`br-audit-phase-5.md`, `br-review-phase-5.md`), D-BR-035/036. Due now: the core-transfer bypass fix, then `/start-task 6.1`.
- [x] 5.3 Purchase requisition, backend and UI (2026-12-22). `br_purchase` models (migration 0001), chain with CE threshold, reduced approval, stock-in check and hook (PARTLY_RECEIVED then CLOSED), DEN close, 9 routes, 10 pytest, 2 vitest, `br.pr.close`, D-BR-036. Left TBD: see the 5.3 items.
- [x] 5.2 Store-to-store transfer, UI (2026-12-22). `/br/transfer` (strip, finder, requests, active, request form, order drawer) and `/br/transfer/:id` (timeline, dispatch, inspection, receive, cancel); two small read endpoints (`transfer-items`, `transfer-people`); requisition shortage link prefills the request form; menu entries; 2 vitest + 1 pytest. Left TBD: see the 5.2 items.
- [x] 5.1 Store-to-store transfer, backend (2026-12-22). `br_transfer` models (migration 0001), request, finder, order (resolver, spare, hold), dispatch (carrier, challan, gate pass, In-Charge), inspection, receive, shortage through the damage chain, 12 routes, 18 tests, D-BR-035. Left TBD: see the 5.1 items.
- [x] Phase 4 closed (2026-12-22, tags `br-phase-4` and `v0.1-store`). Audit CLEAN, review PASS WITH FIXES (`br-audit-phase-4.md`, `br-review-phase-4.md`), D-BR-027 to 034. Due now: `/start-task 5.1`.
- [x] 4.9 Phase 4 review and milestone v0.1-store (2026-12-22). Demo script steps 2-6 written, TC-STORE evidence and test run log entered; every BR route is in the authz matrix (the matrix test fails on a missing one). Tag `v0.1-store` follows `/audit-phase 4` and `/phase-done 4`.
- [x] 4.8 Current stock (6 states) and approvals inbox (2026-12-22). `/br/stock/` (+ export), `/br/approvals/inbox/` and `/act/`, screens `/br/stock` and `/br/approvals`, menu entries; D-BR-033. Left TBD: see Left TBD (4.8).
- [x] 4.7 Physical audit (2026-12-22). `AuditSheet` + `AuditLine` (migration 0006), `/br/audits/*`, frozen snapshot with moved warning, one core adjustment equal to the differences after the chain approves, Bangla count sheet PDF, `/br/audit` screen; D-BR-032. Left TBD: see Left TBD (4.7).
- [x] 4.6 Recovered and damage tabs, pool transfer (2026-12-22). `BrDamage` + `PoolTransfer` (migration 0005), `/br/damage/*` and `/br/pool-moves/*`, damage blocks then writes off on approval, pool move out+in with one challan, `/br/returns` tabs; D-BR-031. Left TBD: see Left TBD (4.6).
- [x] 4.5 Requisitions, partial issue, collection with code, return of unused items (2026-12-22). BrReqInfo/BrReqIssue/BrReturn (migration 0004), `/br/requisitions/*`, approve with quantities, forward up, partial issue with challan numbers, REQ_COLLECT code, returns limited to issued less returned, `/br/requisitions` and `/br/returns` screens; D-BR-030. Left TBD: see Left TBD (4.5).
- [x] 4.4 Stock in variants with rate and attachments (2026-12-22). Six kinds on a core stock-in document + `BrReceiptInfo`, `SourceBatch`, `RecoveryLink` (migration 0003), unit rate and value, papers via core files, In-Charge step, recovery badge cleared by 285 recovered ERCs, daily `br.recovery.due` reminder, `/br/in` screen; D-BR-029. Left TBD: see Left TBD (4.4).
- [x] 4.3 Direct stock out wizard UI (2026-12-22). `/br/out`: four steps, live stock, limit banner, work details, review with approval chips, code box, end box; lookups `stores|lookup|stock`; autosave in the browser; menu entry; 7 vitest tests; e2e written but not green (see Left TBD 4.3).
- [x] 4.2 Direct stock out, backend (2026-12-22). `BrIssueInfo` + `ReceiverParty` (migration 0002), `/br/direct-out/*`, reservations, In-Charge step, split of over-limit lines into a child document with its own tier chain, OTP, challan from `br.challan`, posting through core, `br.issue.approve`, 2 new events, D-BR-028. Left TBD: see the 4.2 items.
- [x] 4.1 Store settings (2026-12-22). `br_store.policy` (In-Charge, inspection, limits with tiers, chains), models OfficeEnforcement/IssueLimit/WorkType, `/br/store-settings/*`, screen `/br/settings/store`, seeds (D-BR-027). Left TBD: see the 4.1 items.
- [x] 3.4 Opening stock per SSAE/WAY (2026-12-22). Sessions and lines, grid + Excel, BR approver resolvers, approval through core's engine, one core OPENING document, lock (D-BR-025). Left TBD: see the 3.4 items.
- [x] 3.3 Item master screen (2026-12-22). `/br/items` with KPIs, filters, pool chips, drawer, similar-name warning, store overrides, reorder grid, create service. Left TBD: see the 3.3 items.
- [x] 3.2 Clean up and import the pilot item list (2026-12-22). Normaliser (335 unique items from 526 rows, 30 flagged), draft batches, review screen `/br/items/cleanup`, approval creating items with allowed pools, mapping sheet, `export_clean_items` fixture and seed step (D-BR-024). Left TBD: see the 3.2 items.
- [x] 3.1 BR item attributes, pools, grades, sanction scale, reorder (2026-12-22). `br_items` models (migration 0001), masters seeded through core, allowed pools via core `ItemPool` (D-BR-023), reorder and sanction resolution, once-per-crossing event, API with scope tests. Left TBD: see the 3.1 items.
- [x] Phase 2 closed (2026-12-22, tag `br-phase-2`). Audit CLEAN, review fixed (`br-audit-phase-2.md`, `br-review-phase-2.md`), D-BR-021/022. Due now: `/start-task 3.1`.
- [x] Phase 3 closed (2026-12-22, tag `br-phase-3`). Audit CLEAN, review fixed (`br-audit-phase-3.md`, `br-review-phase-3.md`), D-BR-023 to 026. Due now: `/start-task 4.1`.
- [x] 2.4 Notification matrix, templates, delivery log and bell (UI) (2026-12-21). Four screens, three menu entries, BR bell replaces core's in BrShell (counts add up). Left TBD: see the 2.4 items.
- [x] 2.3 Notification catalogue, matrix, templates and delivery log, backend (2026-12-21). `emit()`, 32 events, recipient kinds (ACTOR, SUBJECT, REQUESTER, APPROVER, ADMIN, OFFICE_POST, SCOPE_POST), matrix/wording/log/resend/inbox/bell API, dispatcher with retry, admin copy, bus bridge, D-BR-020. Left TBD: see the 2.3 items.
- [x] 2.2 OTP service, login OTP gate and set-password links (2026-12-21). `OtpService`, gate in the authentication class (403 `otp_required`), `/br/otp/*`, set-password request/confirm, unlock, lock after 3 failed challenges, OTP notifier replaces the 1.4 logger, `OtpStep` in `BrShell`, `/br/otp-preference`, `SetPasswordPage` (built, not mounted), D-BR-019, UPSTREAM-002. Left TBD: see the 2.2 items.
- [x] 2.1 Email (Mailpit/Gmail) and SMS adapters with mock outbox (2026-12-21). `EmailAdapter` with daily cap guard and queue, SMS adapters (mock + 3 stubs), segment counter, `SmsOutbox` and `EmailOutbox` (migration 0001), `/br/dev/sms-outbox` page, `make mail-test`, Keycloak SMTP in DEPLOY.md. Left TBD: see the 2.1 items.
- [x] 1.7 Phase 1 review (2026-12-21). `test_scope_matrix.py` (14 roles x every phase-1 endpoint, no leak found), evidence in `docs/reports/br-review-phase-1.md`, MANUALS results filled, tag `br-0.2-org`. Left TBD: see the 1.7 items.
- [x] 1.6 Users and roles screens (2026-12-21). `/br/users` (users, roles, user form, role editor with scope tree and permission matrix) and `/br/gangs`; employees list gets roles and filters. Left TBD: see the 1.6 items.
- [x] 1.5 Organogram screen and office drawer (2026-12-21). `/br/org` chart (layout, zoom/pan, zone filter, legend, print export), office drawer with roles and holders, office form, assign user. Left TBD: see the Left TBD list (1.5 items).
- [x] 1.4 Mini HRM (2026-12-21). Designations, employees, sections, gangs; `create_login` through the Keycloak adapter with a set-password notifier stand-in (D-BR-018); `import_employees`; demo seed of 14 designations, Cumilla sections, gangs 74-77 and 11 demo users; `br.hrm.manage_own`. Left TBD: km notation `298/1`, photo and signature, real set-password page (2.2).
- [x] 1.3 Office roles, role types and scope (2026-12-21). `OfficeRoleTemplate` + `BrRoleProfile` (migration 0003), 10 templates, 205 roles for the 83 offices, scope written into core roles (D-BR-017), `selectors` scope helpers, API (offices tree/create/edit, office roles, `/br/me/scope/`). Decided: a requester requests items by mobile or from the system, so `br.req.*` goes on REQ when the requisition prompts add the codes. Left TBD: `br.role.name_pattern` not applied.
- [x] 1.2 Seed the 49 SSAE/WAY organogram (2026-12-21). Step `organogram` (order 20) loads HQ, 2 zones, 10 DEN, 21 sub-division offices and 49 SSAE/WAY with warehouses from `backend/apps/br_org/data/organogram-v7.json`; `import_offices --file x.json [--dry-run]` loads later edits. Left TBD: the CGD sub-division's `aen_code_override` (CHT) is not stored as a field (nowhere in DATABASE.md to keep it).
- [x] 1.1 Office levels and office tree (2026-12-21). `OfficeLevel` and `Office` models (migration 0002), office services over core org-unit and warehouse services, tree selectors, `levels` seed step, property test that office tree equals org-unit tree. Left TBD: whether a PROPOSED store may take stock; open-document check covers draft stock documents and unfinished transfers only (requisitions and BR documents arrive later).
- [x] 0.4 BR demo seed framework (2026-12-21). `seed_br_demo` (`--only`, `--reset`, refuses reset unless BR_DEMO_MODE), `@br_seed` step registry in each app's `seeds.py`, `br_org_seedrecord` table, `make seed-br` / `make seed-br-reset`. No demo steps yet: each later prompt adds its own. Left TBD: nothing.
- [x] 0.3 BR defaults: terminology, module switches, settings keys (2026-12-21). `br_setup` command (idempotent, `--dry-run`), 41 setting keys and 31 permission codes registered with bn/en labels, `br_profile.py`, `settings_index.py`. Left TBD: Store keeper and Delivery challan labels (no SI key), `br.transfer.order_text_bn` wording, wildcard permissions (`br.audit.*`, `br.req.*`).
- [x] 0.2 BR government theme and app shell (2026-12-21). `br-gov` theme, Hind Siliguri, `BrShell` mounted via SI CR-107, menu registry, format helpers, `DemoBar`, `GET /br/config/`, BR Keycloak theme. Left TBD: live screenshot, official logo and emblem files.
- [x] 0.1 Create the BR repo from Smart Inventory (2026-12-21). Forked from Smart Inventory tag `v1.1.5` (all six upstream CRs: pool and grade, six stock states, feet-inches, subtree scope, approval resolvers, number patterns). Nine empty `br_*` apps, `deploy/br/br.mk`, `.gitattributes` merge driver. Left TBD: nothing.
- [x] Requirements analysis, mockup, workplan and prompt pack (2026-12-17)
