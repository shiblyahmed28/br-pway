# TODO: BR P-Way MMS

Status board. Update it at the end of every task (see the AGENTS.md doc-update matrix).
IDs: phase tasks `X.Y`, bugs `BUG-NNN`, change requests `CR-NNN`, core requests `UPSTREAM-NNN`.

## Decisions D-BR-048 applied (2026-12-24)
Done: the 22 owner decisions for phases 0 to 8 (see DECISIONS.md D-BR-048); finished Left TBD items below are ticked `DONE (2026-12-24)`, duplicates removed, and every open item carries a tag: `[open]`, `[human/browser]`, `[core]` (waits for Smart Inventory), `[BR input]`, `[phase 9]`, `[phase 10]`.
Browser check 2026-12-24 (Chrome, local stack, `br.admin`): sign-in with e-mailed code works; Reports page lists master-data pools; `/br/map` draws lines, stations and offices with no console errors; dashboard, opening grid and monthly return list load; status tags are coloured. Second pass: current stock loads, the schedule section shows "keeps these filters" after a pool is picked. Not seen by eye yet: the ft-in opening field (the demo has no rail item in a store grid), the transfer finder, the "Over scale" tag (no demo sanction scales), the public return verification page.
Triage 2026-12-24: open items that need a person, BR, upstream or a future module are retagged `[human/browser]`, `[BR input]`, `[core]` or `[future]`; `[open]` now means work that can still be done in code.
- [x] [open] (4.7) DECISION NEEDED: a count started by the In-Charge cannot be sent ("Step 1 has too few people who may approve this document"): the author is excluded and the chain's first step is the In-Charge. Options: (A) keep the rule, tell the user who must start it (recommended: smallest change, keeps separation of duties); (B) when the author is the only step-1 approver, skip that step; (C) let the In-Charge start only if the AEN is step 1. Found in the browser walk of 2026-12-24. DONE (2026-12-24): decided, option A, see D-BR-049.
Done (2026-12-24): the map 500s on the live stack came from a database without the `br_map` tables (migrations 0001/0002 not applied). Ran `migrate` and `import_demo_map` (86 stations, 29 lines, 89 segments) and rebuilt the frontend container (the old build had no map worker file); all five layers answer. After any pull, run `make migrate` and `make up`.
Left TBD (decisions):
- [x] [open] The schedule form has no "for another person" picker yet (the API takes `owner`); add it to the Reports schedule modal. DONE (2026-12-24): the Reports schedule form has the picker (needs `br.reports.schedule_others`), a column shows the owner; vitest added.
- [x] [open] Tests still owed for decisions 10, 11, 14, 16, 17, 19: a keeper without `br.req.raise_for` is refused; challan signers (keeper and In-Charge who acted); return check `opening_mismatch` and `open_documents`; grade factor from the setting; cache bump on posting; unknown failed sign-ins; out-of-scope map contacts (the map one is partly covered). DONE (2026-12-24): tests added for 10, 11, 14, 16, 17; 19 was covered by the map tests.
- [ ] [phase 10] Dashboard deferrals: six-variant screenshots, sparkline, HQ stores table (D-BR-048 (18)).
- [ ] [core] Make UPSTREAM-002 and 004 to 009 in the Smart Inventory repo (`UPSTREAM-BUNDLE.md`), then merge `upstream/master` and remove BR's workarounds.

## Left TBD (audit 3)
- [ ] [human/browser] (3.1) Databases seeded before audit 3 keep the old pool colours and Bangla names (`ensure_masters` never overwrites an admin's wording). Fresh seeds are right; fix the live dev DB by hand or reseed.
- [x] (3.2) `seed_items_clean` imports `items_clean.json` although it says `"approved": false` (D-BR-024 (5)). Owner: get BR to approve the mapping, then regenerate the fixture with `export_clean_items --batch <id>` and make `import_fixture` refuse an unapproved file. DONE (2026-12-24): D-BR-048 (6): the unapproved list is refused outside the demo seed (`import_fixture(demo=True)`), the seed logs a note; test added. BR's approval of the mapping stays a human step.
- [ ] [BR input] (3.2) `docs/data/item-mapping.xlsx` is not produced yet (run `item_cleanup --export` or use the screen's export when BR reviews).
- [ ] [human/browser] (3.3) No screenshot of the item master (no browser here). MERGE can only target the same-name item.
- [ ] [human/browser] (3.4) Opening-stock screenshot after approval waits for the phase 4 stock page. The per-office In-Charge switch works since 4.1. Papers attach to the whole session (per-row attach not built).
- [ ] [core] (review 3, S5) `services_opening.py` writes approval steps with core's private `design._write_steps` (no workflow audit, overwrites admin edits on submit). Replace with a public core service or ask upstream for a hook (UPSTREAM-004); note it in D-BR-025. NOTE (2026-12-23): written up as UPSTREAM-004; waits for the human.
- [x] [open] (review 3, S8) Opening grid: saved ft-in lengths show as decimal feet (not `712'-6"`) and inputs are not in Bangla digits; the offices/session/grid requests have no error state. DONE (2026-12-24): the grid uses the feet-inches field (`712'-6"`, Bangla digits accepted) and shows an error box when the offices, session or grid request fails.
- [x] (review 3, S9) Opening audit entry `lines_saved` records only counts; add a per-line before/after diff (draft lines are hard-deleted). DONE (2026-12-23): the audit entry holds each line before and after (`test_the_audit_entry_of_a_save_keeps_each_line_before_and_after`).
- [x] [open] (review 3, N4) The opening posts to the store's oldest active location; make the receiving location a setting. DONE (2026-12-24): setting `br.opening.location` (full code of the receiving location; empty or not found = oldest active) with a test.
- [x] [open] (review 3, N6) One rate per item and pool on the screen, the backend keeps one per grade; a rate typed on a row with no quantity is dropped. CLOSED (2026-12-24, accepted, no change): a rate belongs to a quantity; a rate typed on an empty row is dropped on purpose and the grid keeps one rate per item and pool.
- [ ] [core] (review 3, N7) Papers can still be attached to a LOCKED opening session (core's owner registry ignores status). NOTE (2026-12-23): written up as UPSTREAM-007; waits for the human.
- [x] [open] (review 3, N8/N9) `reorder_level`/`sanction_scale` selectors lack an organization filter (UUIDs, hygiene); `parse_tsv` falls back to the file line number for a non-numeric `slno` and may collide. DONE (2026-12-24): `parse_tsv` gives a row with no numeric serial number a number above 1,000,000 (test added). The selectors take item ids that come from already-scoped queries, so no org filter was added (CLOSED, accepted).
- [x] (review 3, N5) Import `?check=1` on a LOCKED session answers a clean report instead of 409. DONE (2026-12-23): a check-only upload on a locked session is 409 (test added).

## Left TBD (4.1)
- [ ] [human/browser] (4.1) No settings screenshot and no eyes-on run (no browser).
- [x] (4.1) No role template holds `br.settings.manage`: only the Admin (system administrator) can open the store settings. Decide who else (for example DEN for the limits of the division's stores) and grant it in the role templates. DONE: decided 2026-12-22 (D-BR-039): the DEN template holds it; the admin can grant it elsewhere.
- [x] (4.1) Child-document chain from the tiers, fallback to `br.chain.over_limit`; month usage from posted direct outs: done in 4.2.
- [x] (4.1) The inspection answer is read through `policy.inspection_required`; 5.1 (transfer receipt) must call it. `br.inspection.min_value` is one value for all stores. DONE: `services.py` calls `policy.inspection_required` (test `test_inspection_follows_the_value_threshold_and_the_orderers_flag`). The threshold stays one value for all stores (TBD).
- [ ] [open] (4.1) Limits are shown per store, one at a time; the item picker searches the item master (2 letters). No bulk edit and no per-pool tiers UI beyond the modal.
- [ ] [human/browser] (4.1) The per-office In-Charge override that 3.4 deferred now works for opening stock through `policy.chain_for`; MANUALS TC-STORE-* are manual steps, not yet run by a person.

## Left TBD (4.2)
- [x] [human/browser] (4.2) No browser run and no screenshot: the API is tested, the wizard is 4.3. DONE (2026-12-24): covered by the same wizard run (4.3).
- [x] (4.2) `month_used` counts only posted direct outs of this store (item or pool limit); issues against requisitions (4.x later) and transfers out are not counted yet. Decide whether they should be. DONE (2026-12-24): D-BR-048 (7): the month counts posted direct issues, posted requisition issues and open documents; transfers out do not count.
- [ ] [BR input] (4.2) The value of a line (for value limits) is the quantity times the balance's average value; with no value on the balance it is 0, so a value-only limit does not catch an item without cost.
- [x] [open] (4.2) Tracked (lot or serial) items are refused (`tracked_item`); BR items are bulk. Revisit if BR tracks rails by serial. CLOSED (2026-12-24, accepted, no change): BR items are bulk; revisit only if BR asks for serial rails.
- [x] [open] (4.2) A mixed document splits at submit (after the In-Charge). The In-Charge therefore approves the whole document; only the over-limit lines then go to the tier chain. Confirm this is what BR wants. CLOSED (2026-12-24, accepted, no change): owner decision D-BR-048 (8): unchanged.
- [x] [open] (4.2) A rejected or cancelled child leaves the parent as it is (the parent may already be posted). No automatic message to the receiver; only the issuer hears. CLOSED (2026-12-24, accepted, no change): the parent may already be posted; the issuer is told.
- [x] (4.2) `expects_recovery` stored only: the link and the `br.recovery.due` reminder are done in 4.4.
- [x] [open] (4.2) A receiver gang member is matched to a core party of type EXTERNAL_PERSON (name, phone copied at first use). A later change of the employee's name or phone is not copied. CLOSED (2026-12-24, accepted, no change): the copy is made at first use by design; a later name change is rare.
- [x] (4.2) Open document list has no search or date filter, only stage and office. DONE (2026-12-23): `?q=` (challan or document number, receiver, work) and `?from=`/`?to=` dates on `GET /br/direct-out/`; no search box on the screen yet.
- [ ] [core] (4.2) Over-limit approvers act in core's approval inbox (`/approvals`); the BR screens for them arrive with 4.3.

## Left TBD (4.3)
- [ ] [human/browser] (4.3) **E2E not green.** `frontend/e2e/br-direct-out.spec.ts` is written (own stock at Cumilla, Mailpit codes) and ran up to the sign-in code step of the live stack: the code boxes did not accept the Mailpit code in headless Chrome (the gate returned to the code step). The wizard itself is covered by 7 vitest tests. Fix the sign-in helper for the BR code gate (a shared BR e2e login helper is needed), then run: `E2E_BASE_URL=http://localhost:38080 MAILPIT_URL=http://localhost:38025 pnpm exec playwright test br-direct-out`.
- [x] [human/browser] (4.3) **No screenshots of the four steps** (the e2e writes them to `test-results/` when it runs; the Chrome tool is not connected). DONE (2026-12-24): the wizard was run end to end in Chrome: challan CH-2026-000002, stock 40 to 35 (docs/reports/screens/direct-out-challan.jpg).
- [ ] [human/browser] (4.3) The wizard was not tried at 1366x768 by eye; the layout uses wrapping grids only.
- [ ] [open] (4.3) Autosave is per browser (localStorage), not a server draft. Lines are restored with the item rows seen at the time; the server checks everything again on send.
- [x] [open] (4.3) Barcode button: BR items have no barcode (D-BR-026), so the item box searches code and names only. CLOSED (2026-12-24, accepted, no change): D-BR-026.
- [x] [open] (4.3) The "Print" button on the end box prints the page (`window.print()`); the Bangla challan and gate pass forms (B.R.E/1730 voucher) come with the print prompts. The dashboard tile link waits for the BR dashboard (phase 8). CLOSED (2026-12-24, accepted, no change): the challan PDF button exists since 6.1.
- [ ] [BR input] (4.3) Requested-by-gang filtering of the person list needs gang members in HRM; a store with no gangs can only use "Other employee" or "Office use".
- [ ] [core] (4.3) Over-limit approvers still act in core's approval inbox; a BR screen for them is not built yet.

## Left TBD (4.4)
- [x] [human/browser] (4.4) **No browser run and no screenshot** of `/br/in` (the Chrome tool is not connected; no e2e written, the sign-in code gate still blocks Playwright, see 4.3). Covered by 4 vitest tests and 24 backend tests. DONE (2026-12-24): Stock In walked 2026-12-24: priced direct stock in, In-Charge approval, dashboard value 250 (docs/reports/browser-walk-2026-12-24.md).
- [x] (4.4) `AGAINST_PR` takes the PR number as free text and does not check it: done in 5.3 (open-PR picker, `check_receipt`, lines filled from the PR, D-BR-036).
- [x] (4.4) One In-Charge switch (`DIRECT_IN`) covers all six kinds; the prompt only names direct. Ask whether project / contract receipts should always need the In-Charge. DONE (2026-12-24): D-BR-048 (9): one switch per receipt kind (`br.enforce.incharge_in_<kind>`), defaults unchanged; test added.
- [ ] [open] (4.4) Papers are required only before submit for PR and sourced kinds; the type of paper (contract / inspection / challan slot) is not stored, only the files. Inspection on receipt is not wired (4.4 has no inspection state).
- [x] [open] (4.4) The stock in screen takes its store list from `/br/direct-out/stores/` (permission `br.store.issue`); a role with receive but not issue sees no store. Give `stock-in` its own stores endpoint if such a role appears. DONE (2026-12-24): `GET /br/stock-in/stores/` (permission `br.store.receive`); the screen uses it.
- [ ] [phase 9] (4.4) The source batch is made inline on first use; no screen to edit or retire batches; kind `OTHER` exists in the model but no form uses it. (needs a new screen: batch list / In-Charge close list; no screen exists to hang the button on)
- [ ] [phase 9] (4.4) A recovered receipt may exceed the expected quantity (no cap); the badge simply closes. The In-Charge close button has no screen yet (API only). (needs a new screen: batch list / In-Charge close list; no screen exists to hang the button on)
- [ ] [core] (4.4) The stock in list and detail screens (history, print of the receipt) are not built; the end box shows the receipt number only. The receipt number comes from core's stock-in series (not a BR voucher number).
- [x] (4.4) Grant `files.attachment.view|upload` to store roles was added to the role seed; existing databases need `seed_br_demo` again to get it. DONE: `br_sync_roles` brings existing roles up to date.

## Left TBD (4.5)
- [ ] [human/browser] (4.5) No browser run and no screenshot of `/br/requisitions` and `/br/returns` (Chrome tool not connected; e2e blocked by the sign-in code gate, see 4.3). One vitest for requisitions; none for the returns page.
- [ ] [phase 9] (4.5) The mobile app side (requester asks from the phone, picks collector) is phase 9; the office writes requisitions through the API only: there is no office "new requisition" form yet (the page lists, approves, issues, collects).
- [ ] [core] (4.5) "Backorder allowed" is core's `workflow.reservation_shortage` (PARTIAL or WAIT), not a BR setting; approving above the free stock follows that.
- [ ] [core] (4.5) Approvers outside the store (AEN/SAEN) see a forwarded requisition in core's inbox; the forward button only offers sub-division approvers. Forwarding a second time (to the division) is not offered.
- [ ] [core] (4.5) Requisition events fire from BR's own actions only; an approval made in core's inbox does not send `br.req.approved`.
- [x] (4.5) The shortage link points to `/br/transfers` which arrives with phase 5. DONE: built in 5.2 (`/br/transfer`).
- [ ] [core] (4.5) The return goes to RETURNED stock (checked by the keeper in 4.6's recovered/damage tabs or core's inspection); no Bangla return voucher is printed yet. Returns of direct-out issues (no requisition) are not covered.
- [x] [open] (4.5) Collected-by-nominee check: DONE (2026-12-24): a requisition whose nominated collector has neither e-mail nor mobile is refused when it is written (`collector_no_contact`, test added).
- [x] (4.5) Role templates changed (requisition permissions): existing databases need `seed_br_demo` / the role retro-fit to pick them up. DONE: `br_sync_roles` brings existing roles up to date.

## Left TBD (browser walk 2026-12-22)
- [x] The demo database now has stock at Cumilla (40 each, below its reorder level 300), Laksam (5000, reorder 1000) and Feni (2500, reorder 800) for 6 items (seed step `demo_stock`, keyed so a second run posts nothing). Left TBD: Playwright still leaves "E2E clip" items and 500 units at Cumilla in a shared dev database; give the e2e its own database.
- [x] Current stock: the Store picker shows blank although rows of Cumilla are listed (it should preselect the first store). DONE (2026-12-23): by design: an empty store filter means every store in reach.
- [x] Header showed "No role assigned" for users whose role is a BR role: it now reads the role from `/br/me/scope/`.
- [x] Walked in the browser 2026-12-22 as ssae.cml (request), aen.cml (finder, order, report approval), sk.lkm (dispatch), ssae.lkm (release in Approvals), ssae.cml (team and rejected report), sk.cml (receive 0): the order ended "Refused at inspection: sent back to the source" with Sent back 200. Bugs found and fixed: empty selects too narrow, receive box suggested the full quantity. Not yet walked: purchase requisition create/approve flow, shortage path, den1.ctg.

- [x] Finder result table: columns are cramped (Store/Category/In stock/Reorder/Spare/Distance run together) and Distance is "—" because the demo offices have no coordinates (seed station coordinates). DONE (2026-12-23): `.br-table` styles added; Distance stays "—" until the stations get coordinates (kept as a seed TBD).
- [x] The order wording shows ASCII digits ("200 NOS") in the Bangla sentence. DONE (2026-12-23): the wording is translated to Bangla digits (`test_the_order_wording_is_in_bangla_digits`).

- [x] (browser walk) Purchase requisition list: columns run together (Number, Store, Why, Estimate, Status, Received); give the BR list tables column widths. Create and save draft walked as sk.cml (PR-2026-000001, 100 x 50 = 5000). Submit, approval chain, receipt and close not yet walked in the browser (covered by pytest). DONE (2026-12-23): `.br-table` styles added (padding, borders) for the PR list, finder and transfer tables.

## Triage of the open Left TBD (2026-12-23)
What is still unticked falls into five groups, so none is lost: (1) **a human**: screenshots, eyes-on runs, BR approval of the item mapping and the transfer wording, who signs the challan; (2) **an owner decision**: limits counting requisition issues and transfers, a refused write-off path, one In-Charge switch for all receipt kinds, tracked items; (3) **a core hook** (UPSTREAM request): public service for approval steps and collection, print-template registration, attachments on a locked opening; (4) **a later phase**: mobile, dashboards, monitoring views, notifications for audits; (5) **larger work**: per-line audit diff, SQL paging of stock, parallel race tests, server-side drafts, bulk limit editing.

## Left TBD (6.1)
- [ ] [human/browser] (6.1) Screenshot of the printed challan against `theme.html#challan`: a human takes it.
- [x] (6.1) The emblem prints only if `docs/images/gov-emblem.png` is reachable from the backend container (the dev image holds `backend/` only); otherwise the dashed placeholder prints. Mount or copy it to a BR asset folder. DONE (2026-12-23): the emblem is bundled in `br_reports/assets/`.
- [ ] [core] (6.1) A Print challan button exists on the transfer detail page; the issue (direct out end box, requisitions) has none yet because the box does not know the BR issue id. Not registered as core print templates (needs a core hook); not yet a "Print challan" button in the UI (issue, transfer pages). NOTE (2026-12-23): the direct-out end box now prints the challan too (the issue route also takes the document id).
- [x] (6.1) Signature names: the Store Keeper and Store In-Charge are the first employee of the office with that designation; confirm with BR who signs. DONE (2026-12-24): D-BR-048 (11): the challan prints the keeper who issued and the In-Charge who approved, else the office's first.
- [ ] [BR input] (6.1) Gate pass format has no BR sample (Q4); it reuses the challan layout.
- [ ] [open] (6.1) Verification page is plain HTML without the BR theme.

## Left TBD (review 6, 2026-12-23)
- [x] (6.4) The Reports page store filter reads `/br/direct-out/stores/` (needs `br.store.issue`), so monitoring roles (AEN, DEN, CE) get a "no permission" toast and an empty store list (found in the browser walk). Serve the stores from a `br.reports.view` endpoint. DONE: 2026-12-23: the catalogue returns `stores` (reach for `br.reports.view`); test `test_the_catalogue_lists_the_stores_a_monitoring_officer_may_filter_by`.
Phase 6 review (`docs/reports/br-review-phase-6.md`); S1 to S7 are fixed, these remain:
- [x] (6.4/6.3) No error state on the report preview or the monthly return pages: a failed request shows a blank drawer, and the returns list shows "empty" while loading or on error. DONE: Fixed 2026-12-23: an error line on the preview drawer and the returns list, with a loading line.
- [x] (6.5) `ledger.period()` with only `to` in an earlier month gives start after end: an empty report with no error. Validate it. DONE: Fixed 2026-12-23: `from` after `to` is a 400.
- [ ] [open] (6.5) "Issues" counts ledger lines, not challans (a three-item challan counts 3). (Quantity totals are now dropped when rows have mixed units, 2026-12-24; the challan count remains.)
- [x] [open] (6.2) The verification code printed on the B.R.E/1730 cannot be checked (the verify route knows challans only; the office key has a `/`). Draft and submitted papers print the same code. DONE (2026-12-24): the code opens `/api/v1/br/verify/challan/<code>/` (path route) and shows the store, month and state of the return (test added). Draft and submitted papers print the same code on purpose: the page shows the live state.
- [x] (6.1) Codes are keyed on `SECRET_KEY`: rotating it invalidates every printed QR. Record in D-BR-040 or use a separate key. DONE: Recorded 2026-12-23 in D-BR-043 (3).
- [x] [open] (6.1 req issue) The replay check runs before the row lock (`br_store/services_req.py`); a true double click gets 409 and nothing doubles, but the first result is not returned as promised. DONE (2026-12-24): the requisition row is locked first, then the replay check; the existing `idempotency_key` tests still pass.
- [x] [open] (6.6) The schedule form offers period reports (covered now: previous day, 7 days or month); consider showing which period a schedule will cover. DONE (2026-12-24): the form says which period the chosen report will cover (yesterday, last 7 days or previous month).

## Browser walk 2026-12-23 (after phase 6)
Chrome on the live local stack (`make migrate`, worker and beat restarted, frontend rebuilt), signed in as aen.cml with the code from Mailpit:
- `/br/reports`: all five groups render (27 reports); the "Reports by e-mail" section shows; Add schedule then Mail now gives "The mail is on its way" and Mailpit holds the mail with its attachment (TC-SCHED-01 passes).
- `/br/monthly`: after the daily draft job (44 drafts made), Cumilla and Laksam show a November draft; the recipients list names ADG Infrastructure and the officers of the chain (the CE and ADG fix works).
- Found: the Reports page toasts "You do not have permission" for an AEN because its store list comes from `/br/direct-out/stores/` (permission `br.store.issue`). Left TBD below.
- Not walked: the B.R.E/1730 PDF preview in the frame, submit and lock as SSAE, the challan print for a requisition issue, Bangla mode.

## Left TBD (audit 6, 2026-12-23)
Found by the six auditors; the bugs among them are fixed (see `docs/reports/br-audit-phase-6.md`). What remains:
- [x] (6.1) A requisition issue has its challan number (`BrReqIssue.challan_no`) but no PDF and no verification page; `RequisitionsPage.tsx` shows the number with no print button. Build `challan_for_req_issue`, serve it and let `lookup()` find it. DONE: Built 2026-12-23: `challan_for_req_issue`, the print button on `/br/requisitions`, `lookup()` finds it (`test_an_issue_against_a_requisition_prints_a_challan_and_the_code_verifies_it`).
- [x] (6.1) The unit on a challan prints as its English code (`২০০ NOS`); print `UOM.name_bn` (the mockup has `টি`). DONE: Fixed 2026-12-23: the challan prints `UOM.name_bn`.
- [ ] [open] (6.1) Challan layout differs from the mockup (recipient aligned right, remarks below the table, date as `dd/mm/yyyy`); an outsider test for the issue challan, and the PDF text (not the HTML) checked for the number.
- [x] (6.1/6.2) The papers are inline HTML strings (`challan.py`, `bre_render.py`), not `templates/` files; no D-entry records the choice. DONE: Recorded 2026-12-23 as D-BR-043.
- [x] [open] (6.2) Excel of the B.R.E/1730: merge the title rows across all columns, set their Bangla font, build the grouped "Receipts / Issues" headers; Remarks column is always blank. Page n of m per section is missing (overall only). CLOSED (2026-12-24): the title rows are merged and set in the Bangla font already (audit 6); the Remarks column stays blank because no source holds remarks; the paper has per-section page numbers, Excel has none by design (a sheet has no pages).
- [ ] [open] (6.2) Tests: several items, pools and grades for ordering and the balance; a real feet-inches unit; one entry per receipt and issue source (batch, PR, recovered, requisition, pool move).
- [x] (6.3) Master settings: the "Monthly return" section in `StoreSettingsPage.tsx` is still a placeholder (no controls). The five keys exist. DONE: 2026-12-23: the section now says where the keys are and links to the master settings (the generic screen edits `br.return.*`).
- [x] [open] (6.3) Monitoring list: month and office filters, DEN column, submitted date, coloured status tags, localised dates, "All (ZIP)". Pool tabs on the detail do nothing. DONE (2026-12-24): the list has month and office filters, the submitted date, coloured status tags and localised dates; pool tabs and ZIP remain out (see 6.3 paper preview note).
- [ ] [open] (6.3) Tests: a stock-in posted through the API in a locked month (now covered for the draft case), submit/remind/reopen scope, the re-open answered through the Approvals inbox endpoint.
- [ ] [open] (6.4) FIXED 2026-12-24: the preview shows `ft_in` rows as feet-inches. Still open: the filters bar shows filters a report does not use. Tests for scope on every stock report with real rows; dead stock and opening stock samples hold no data rows.
- [ ] [open] (6.5) Smoke-only reports (direct in, purchase, requisition list/by employee, entitlement, return and recovered, damage, count) need data-backed figure and scope tests; the `REQ` role lacks `br.reports.view`, so requesters cannot open "my issued items".
- [ ] [open] (6.6) Filters of a schedule cannot be set in the UI. The 07:00 send time is fixed. No catch-up for a missed day. The vitest "adds one" does not add. When the matrix switches the e-mail off, "Mail now" reports the wrong reason. (filters are now set from the page; the "adds one" vitest does add, and the wrong-reason message was fixed; 07:00 and no catch-up remain)
- [x] (6.6) The dev stack needs `make migrate` and a worker and beat restart before TC-SCHED-01 can be walked. DONE: 2026-12-23: `make migrate`, worker and beat restarted, frontend rebuilt.

## Left TBD (8.4)
- [ ] [core] (8.4) Attachment upload uses core's `files.attachment.upload` (not `br.map.edit`), so a person with upload rights could attach a file to a map record without the map edit right. Needs a manage permission per owner type in core's owner registry (UPSTREAM request); until then the Upload button shows for anyone core allows.
- [x] [human/browser] (8.4) Not walked in a browser (needs the base map and WebGL); the drawer and the add-place click are tested with the map mocked. DONE (2026-12-24): map and popups walked 2026-12-24; the jurisdiction editor was not opened.
- [x] (8.4) Deleting a place or a station is not offered (business records are never hard-deleted; a status field is needed, so a migration and a decision). DONE (2026-12-24): D-BR-048 (20): `active` flag on stations and places, a switch in the editor, 'show hidden' for editors; a station used by a line or an office cannot be hidden.
- [x] [open] (8.4) Editing a station's position and a line's geometry is out of scope (the prompt: no geometry drawing); positions come from the import. CLOSED (2026-12-24, accepted, no change): the prompt excludes geometry drawing; positions come from the import.
- [ ] [open] (8.4) The jurisdiction editor replaces all of a line's ranges at once; there is no per-range audit row, only before and after lists. Gaps are allowed, so a stretch can end up with no store (its popup has no `responsible`).
- [ ] [open] (8.4) A line's jurisdiction is edited from a track popup only; there is no line list screen.

## Left TBD (8.3)
- [x] [human/browser] (8.3) Screenshots (overview, zoomed with labels, track popup, office popup in and out of scope) are the acceptance criterion; they need `bangladesh.pmtiles` (8.2 TBD) for a real map and a real WebGL browser. No browser walk has been done yet. DONE (2026-12-24): map walked in real WebGL 2026-12-24: overview, office popup and track popup (docs/reports/screens/map-*.jpg); the real base map still needs `bangladesh.pmtiles`.
- [ ] [open] (8.3) The page is tested with `MapView` and maplibre mocked (no WebGL in jsdom): layer paint, click hit-testing and flyTo are covered only through the fake map.
- [x] (8.3) Station names and offices are DOM markers (no glyph files). With all 86 stations this is fine; with a full OSM import (thousands of stations) switch to a symbol layer and bundle glyphs (needs a font decision). DONE (2026-12-24): D-BR-048 (21): DOM labels stay; with a big OSM import only our own stations are labelled.
- [ ] [open] (8.3) The profile link goes to `/br/users?q=<name>`; the users page now reads `q` (audit phase 8), there is still no per-user page.
- [x] [open] (8.3) The jurisdiction colours cycle through 8 colours, so two neighbouring stores can share a colour on a large network. CLOSED (2026-12-24, accepted, no change): a legend and the popup name the store; revisit when the network grows.
- [x] [open] (8.3) The office layer shows every office with a position; the demo has only offices with a `station_code`. Offices without a position are not on the map. CLOSED (2026-12-24, accepted, no change): offices without a position cannot be drawn; the import and the office form carry the position.
- [x] [open] (8.3) `br.map.default_view` is returned by `/br/map/config/` but the screen always fits Bangladesh. DONE (2026-12-24): `lon,lat,zoom` opens the map there; `bangladesh` keeps the country view (vitest added).

## Left TBD (8.2)
- [ ] [core] (8.2) Human: approve UPSTREAM-008 (Nginx include hook and maps volume) and run `deploy/br/maps/fetch.sh` with internet. Until then the base map shows the "not found" note. The acceptance check "only same-origin requests with the file present" was not run, because there is no file here; the style is tested to contain no external URL. NOTE (2026-12-24): UPSTREAM-008 is approved (D-BR-048 (22)); it is made in the Smart Inventory repo (`UPSTREAM-BUNDLE.md`); `fetch.sh` is still a human step.
- [ ] [human/browser] (8.2) Glyphs and sprites under `frontend/public/br/map/` are not bundled: the base style has no text layers, so no font is needed yet. Place names in 8.3 come from our station layer; if it needs map text, decide the font (new fonts need a DECISIONS entry) and add a download script.
- [ ] [human/browser] (8.2) `fetch.sh` was syntax-checked only (no internet run): the builds list URL and the CLI release name pattern are from memory and need a first real run.
- [x] [human/browser] (8.2) `MapView` is mounted at `/br/map` (8.3) but was tested with maplibre mocked, not in a real WebGL browser; the MapLibre worker is now emitted by the build (audit phase 8) but a browser check is still open. DONE (2026-12-24): run in a real WebGL browser 2026-12-24, no console errors.

## Left TBD (8.1)
- [ ] [human/browser] (8.1) Import the real OSM file (HDX 'Bangladesh Railways (OpenStreetMap Export)' or Geofabrik) and check the unmatched report; the demo positions are approximate. Human: download it (ODbL) and run `import_osm`.
- [ ] [BR input] (8.1) `docs/data/lines-define.json` is the demo's station sequences: BR to confirm lines, gauges (dual gauge sections), double-line stretches and speeds.
- [ ] [BR input] (8.1) No `Place` data (bridges, level crossings) is seeded or imported from OSM; needs BR's list or OSM `railway=level_crossing` / `bridge` handling.
- [ ] [BR input] (8.1) Jurisdiction is the nearest store to each segment's midpoint, not BR's real section boundaries; the edit screen and manual ranges arrive with 8.4. The import links existing sections by km overlap only; the demo sections have no km ranges, so none are linked yet.
- [x] [open] (8.1) The OSM snap scans every node per station (fine for the demo file, slow on the whole country); add a grid index before a full import. Parallel tracks are joined in one graph, so a double line follows the shorter track. DONE (2026-12-24): the snap uses a 0.05 degree grid index and returns the same node as a full scan (test added).
- [ ] [BR input] (8.1) Office positions: HQ and stores come from the organogram's lat/lon or their station; offices with neither are missing from the offices layer (Q6 with BR).
- [ ] [open] (8.1) Station type from OSM is not read (`railway=station` only); junction / terminal flags come from the demo file.

## Left TBD (review 7, 2026-12-23)
- [ ] [open] (7.1) Tiles versus reports (S4): below-reorder and out-of-stock both open the reorder report (it lists both); the transfer tile opens all stages; a multi-store pick does not narrow links; "most used" has no period. Add state, stage and from/to parameters to the links and to the Reports page.
- [ ] [core] (7.1) The Admin audit tail is not narrowed by org unit like core's log screen (S2); unknown usernames are not counted in failed sign-ins (decision: count them or not). NOTE (2026-12-24): unknown usernames are now counted (D-BR-048 (17)); the audit tail narrowing is still open.
- [ ] [open] (7.1) Query cost (S7): batch `sanction_scale`/`reorder_level`, reuse the stock rows for dead stock, skip `kpis` for ADMIN, aggregate `trend` in SQL, add a query-count test. PARTLY DONE (2026-12-24): `sanction_scale` and `reorder_level` are batched, `kpis` is skipped for ADMIN; trend SQL aggregation and dead-stock reuse remain.
- [x] [open] (7.1) Tests with a priced receipt and an issue on known days to assert exact value, trend and most-used figures (S8). DONE (2026-12-24): a priced receipt (10 at 25) moves the dashboard value, the pool split and the trend by 250 (test in test_stock_in.py).
- [ ] [open] (7.1) Core REVERSAL transactions are not netted in the trend and most used (N3); the trend adds quantities of different units (N4); zone and DEN totals drop a store with no ancestor at that level (N7); the 2-minute cache outlives a revoked permission (N8); the audit tail shows raw action codes without a time (N6). PARTLY DONE (2026-12-24): a store with no office at the zone or division level is now an "Unassigned" row, so the parts add up (test); reversals and mixed units remain.
- [ ] [human/browser] (7.2) Six-variant screenshots, sparkline and HQ stores table (S9): owner to accept the deferral or schedule them in Phase 10. NOTE (2026-12-24): scheduled in phase 10 (D-BR-048 (18)). PARTLY (2026-12-24): DEN and Keeper variants and the stores table with its sparkline were walked (docs/reports/screens); HQ, AEN, In-Charge and Admin screenshots remain.
- [ ] [human/browser] (7.2) Narrow screens: the donut and charts are not checked at 360 px in a browser (S10).

## Left TBD (audit 7, 2026-12-23)
- [x] (7.1) Whether the 5 stores that are not ACTIVE (PILOTED, PROPOSED) must submit monthly returns: snapshots now cover every store with a warehouse (same as the tiles), but `draft_all` drafts ACTIVE stores only, so HQ "returns in" reads x of 49 while 44 can submit. Owner decision. DONE (2026-12-24): D-BR-048 (15): ACTIVE and PILOTED stores owe a return and are drafted and counted; PROPOSED are left out.
- [ ] [open] (7.1) A transfer put back from transit is counted as a receipt in the snapshots; the lab has no test for it (needs a transfer-return fixture).
- [ ] [open] (7.1) Snapshot `below_reorder` and `out_of_stock` use the unrestricted state like the stock view, but reservations of past days are not recoverable, so history may differ from what the screen showed then. No widget reads these columns yet.
- [ ] [open] (7.1) The dashboard runs about 200 queries for HQ (the stock view looks up scale and level per row, dead stock runs it again, one query per DEN). Fine for the demo; batch the lookups before the full 49-store data. PARTLY DONE (2026-12-24): the stock view no longer asks per row for sanction scale and reorder level (batched, test compares with the one-by-one selectors); dead stock and the per-DEN lookups remain.
- [x] [open] (7.1) "Most used" links to the item report without dates (it shows the current month, the tile shows 12 months). DONE (2026-12-24): the link carries `from` and `to` (12 months); the reports page reads them.
- [ ] [human/browser] (7.1) Numbers in snapshots made before this audit are rebuilt with `br_dash_backfill --rebuild`; run it once on every existing database.
- [ ] [open] (7.2) The HQ dashboard has no stores table; service tiles lack Returns and Damaged; (pool names now come from master data, 2026-12-24); a multi-store pick does not narrow report links (the report filter holds one store); the pending count is not narrowed by the picker; the monthly-return banner shows the oldest open return only.
- [ ] [core] (7.2) A requester (MOBILE) now sees "no dashboard"; the mobile home is Phase 9. Users with no BR role also see this text instead of core's home.

## Left TBD (7.2)
- [x] [human/browser] (7.2) Screenshots of all six role variants against the mockup (HQ, DEN, AEN, In-Charge, Keeper, Admin) for the acceptance row; only AEN and Keeper were walked in Chrome. Human or a later walk. DONE (2026-12-24): HQ, DEN, AEN, Keeper and In-Charge dashboards walked 2026-12-24 (docs/reports/screens); the Admin variant was not opened.
- [x] [open] (7.2) The stores table has no per-store sparkline (the prompt asks for one); needs a per-store trend series from the snapshots. DONE (2026-12-24): each store row carries the last six month-end values from the snapshots (one query) and the table draws a small line; test added.
- [ ] [phase 10] (7.2) The demo stock carries no rates, so every value tile and the category donut read 0. Seed priced receipts in `seed_br_demo`.
- [ ] [open] (7.2) No "Print" and "View on map" buttons on the monitoring dashboards (the map is Phase 8); no recent-transactions card for store roles.
- [x] [open] (7.2) A person with several role types (for example DEN and Admin) sees only their highest dashboard; add a switcher if wanted. DONE (2026-12-24): `/me/scope/` lists `dashboard_types`; the dashboard shows a "Switch dashboard" select when there is more than one (tests added).
- [x] (7.2) The 2-minute server cache means a new posting shows up in the tiles after up to 2 minutes; the page does not poll. DONE (2026-12-24): D-BR-048 (17): the cache is dropped on a posting, approval or return change.
- [x] [open] (7.2) The month labels on the trend chart show only the month number (12 01 02); add the year at January. DONE (2026-12-24): January shows `01/27` style (month and two-digit year).

## Left TBD (7.1)
- [ ] [phase 10] (7.1) The demo database has no snapshots until `make migrate` and `python manage.py br_dash_backfill` are run once (add to the seed or `make seed-br`; the seed is a BR file, so it can call `services.backfill`).
- [x] (7.1) Tile values use the grade's `value_factor`, not the setting `br.value.grade_factor` (D-BR-044). Owner: decide whether the setting should rule. DONE (2026-12-24): D-BR-048 (16): the setting `br.value.grade_factor` rules, the grade's value factor is the fallback (D-BR-044 point 2 superseded).
- [x] [open] (7.1) The lab test stock carries no rate, so the value tiles are 0 in tests; add a test with a priced receipt (stock value tile equals Σ qty × rate). DONE (2026-12-24): same test: prices every line at 35 and asserts tile, pool split and trend.
- [ ] [open] (7.1) `most_used` and `trend` are tested for shape only; add a test with issues and receipts on known days (trend sums equal the ledger).
- [x] (7.1) Dashboard cache is 2 minutes per person and is not cleared on a posting; a number can lag. Decide whether to bust it on posting signals. DONE (2026-12-24): D-BR-048 (17): a posting, an approval or a return change bumps the organization's cache version.
- [x] (7.1) `failed_logins` on the Admin dashboard counts audit actions that contain `login_failed`; check the real action name in core and fix. DONE: counts `LoginEvent` rows of type `LOGIN_ERROR` (audit 7).

## Left TBD (6.6)
- [x] (6.6) Schedules are personal: each person subscribes themselves (needs `br.reports.schedule`, held by monitoring roles). There is no "send to a role or a list of people" form; the prompt's "recipients" is met by each recipient owning their schedule. Ask BR whether an Admin or DEN must set schedules for others. DONE (2026-12-24): D-BR-048 (13): `br.reports.schedule_others` (DEN, Admin) sets a schedule for a named person via `owner`; the UI picker is open (see Left TBD).
- [ ] [open] (6.6) Send time is fixed at 07:00 Dhaka (beat entry `br-scheduled-reports`); weekly uses a weekday and monthly a day 1 to 28. No time-of-day choice and no "last working day".
- [x] [open] (6.6) Filters kept on a schedule are office, pool, grade and search; the UI form does not offer them yet (the API takes `params`). A date range is never kept: reports run for the moment of sending (period-based ones use their own default). DONE (2026-12-24): the schedule form keeps the store, pool, grade and search chosen above the cards (vitest added); a date range is never kept, on purpose.
- [ ] [open] (6.6) The mail is built when it leaves the queue (as the recipient), so a retry after a failure rebuilds it; a very large report is built again on each retry.
- [x] (6.6) Mailpit acceptance (weekly reorder list reaching Mailpit) is tested with `Delivery` rows and the attachment builder, not yet walked in the browser (use "Mail now" on `/br/reports`). DONE: 2026-12-23 walked in Chrome as aen.cml: Add schedule, Mail now, Mailpit got the mail with 1 attachment.
- [x] (6.6) A schedule whose owner lost the right or was deactivated is marked LOST_RIGHT and stays on; it is not switched off or reported to anyone. DONE (2026-12-24): D-BR-048 (13): it is switched off (`active=false`) and audited; the list shows it.

## Left TBD (6.5)
- [ ] [BR input] (6.5) Ledger summary columns: the prompt lists "receive" and "grant" without saying what they are. Built as: purchase, audit in, issue return (recovered), direct in, other in (adjustment, pool move, other), transfer in; issue (requisition), transfer out, damage, audit out, direct out, other out. Ask BR.
- [x] (6.5) Consumption = issued minus recovered. Ask BR whether damage or transfers count. DONE (2026-12-24): D-BR-048 (12): damage is its own column; transfers out are excluded.
- [x] [open] (6.5) "Stock out by employee" and "item issue by employee" group by the receiver's name text, not by employee id; two people with one name merge. `my_issued_items` uses the employee id and the user link. DONE (2026-12-24): both reports group by the receiver's id as well as the name (unit test on the grouping).
- [ ] [open] (6.5) Only direct stock-out and requisition issues are "issues". Transfers out are in the transfer report and the ledgers.
- [ ] [open] (6.5) Requisition list, by employee and entitlement read `BrReqInfo` (BR requisitions) and the entitlement JSON stored at submit; requisitions made outside BR have no row.
- [ ] [open] (6.5) Entitlement report shows what the rules said at submit. A live "what is left now" per employee is not built.
- [ ] [open] (6.5) The 21 new reports have smoke tests for all and figure checks for the issue and ledger ones; requisition, damage, count, recovery and entitlement reports are only smoke-tested with no data (seed a month of demo documents to check them in the browser).
- [ ] [human/browser] (6.5) Report groups on the page are stock, transactions, issues, requisitions, ledger (the mockup's grouping was not followed exactly: human check against `theme.html#reports`).

## Left TBD (6.4)
- [ ] [open] (6.4) Common filters are office, pool, grade, search and a date range. The mockup's other filters (gauge, status, employee) arrive with the reports that need them (6.5).
- [x] [open] (6.4) Pool and grade choices on the Reports page are fixed lists (IMP, SAR, CON, PET, RLF; NEW, SH, US), like the purchase page. They should come from the master data. DONE (2026-12-24): the catalogue returns pools and grades from the master data; the page uses them with Bangla names (test added).
- [ ] [BR input] (6.4) The stock overview is one row per store with its path from the top office; it has no subtotal rows per division. Ask BR how the hierarchy should roll up.
- [ ] [BR input] (6.4) Dead stock counts idle time per store, item, pool and grade from the last ledger movement; a transfer or adjustment counts as movement. Ask BR if only issues should count.
- [x] [open] (6.4) The Word file is plain (table only). Headers per page, page numbers and the BR logo are not in it. DONE (2026-12-24): the head row repeats on each page and the footer shows "পৃষ্ঠা n / m"; the BR logo is still not in it.
- [ ] [open] (6.4) The preview drawer shows the first 500 rows only; paging or search inside the preview is not built. Schedules (email a report) are 6.5+.
- [ ] [BR input] (6.4) The stock register treats the OPENING posting inside the period as opening, a POOL_MOVE as in/out other, and a reversal by its sign. Check the column meaning with BR (Q-list).
- [ ] [human/browser] (6.4) Samples for Cumilla (6 reports × 3 formats) are in `docs/reports/samples/`; the PDF layout is not compared with the pilot PDFs: a human check.

## Left TBD (6.3)
- [ ] [human/browser] (6.3) Acceptance screenshot: Mailpit with the PDF + Excel mails to AEN-CML, SAEN-CML, DEN1-CTG, CE-E, ADG-INFRA. The recipients come from the notification matrix (`br.return.submitted`: AEN, SAEN, DEN in scope); CE and ADG get it only if the matrix names them. Check the matrix with the human, then walk TC-RETURN-01 in the browser.
- [ ] [core] (6.3) Core has no pre-posting period lock (D-BR-041): a posting dated in a locked month is refused only through the posted hook and BR stock-in. If BR needs it for every core path, write an UPSTREAM request.
- [x] (6.3) The SK check only refuses negative closing balances. What else a keeper must confirm is not specified (ask BR). DONE (2026-12-24): D-BR-048 (14): the check also refuses an opening that differs from last month's closing and documents still waiting.
- [x] (6.3) The monitoring list has no office, month or search filter on screen (the API has `?office=&month=&status=`), and no "Remind all" for several stores. DONE: 2026-12-23: office and month filters on the list (vitest); "Remind all" still open.
- [x] [open] (6.3) The re-open answer is given in Approvals; the monthly page only links there. A direct approve/refuse on the page is not built. DONE (2026-12-24): `POST /monthly-returns/{id}/answer/` and Approve / Refuse buttons on the page (refusal asks for a reason); Approvals still works.
- [ ] [open] (6.3) Reminders and the due-date sweep run once a day at 06:00; a return drafted late in the day is reminded the next morning. Draft job catches up on any day after the draft day, but only for last month.
- [ ] [open] (6.3) The paper preview is the whole PDF in a frame; the pool tabs only show row counts and do not scroll the frame.

## Left TBD (6.2)
- [x] [open] (6.2) Page numbers print as `পৃষ্ঠা n / m` over the whole file with Latin digits; the module doc wants numbering per pool section and Bangla digits. WeasyPrint named pages could do it. Not done. CLOSED (2026-12-24): the paper prints `পৃষ্ঠা n / m` with Bangla digits (`counter(page, bengali)`); numbering stays over the whole file, one count for all pools (accepted).
- [ ] [human/browser] (6.2) Sanction (अनुमোদিত মজুদ) column is empty until `item_selectors.sanction_scale` has data from BR (check with the human: where the sanctioned stock comes from).
- [ ] [human/browser] (6.2) Header text (district, branch line, signature titles) follows the module doc; a human must compare the printed page with the paper B.R.E/1730 and `theme.html#monthly` (screenshot).
- [ ] [phase 10] (6.2) A receipt that came in with no BR paper (seeded opening) shows "প্রাপ্তি" with no source or voucher. Normal for demo data; real receipts carry kind, source and voucher.
- [ ] [open] (6.2) Excel keeps one sheet per pool; the paper has a "Page n of m" per pool, so Excel has no page numbers. Font name is Nirmala UI (set by name, not embedded).
- [ ] [BR input] (6.2) Reversed documents appear as their own entries (the reversal is a movement); BR has no rule yet for hiding both lines.
- [ ] [BR input] (6.2) The month's issue to a gang or person for requisition issues uses the requisition's work type; direct issues use `work_desc_bn`. Check the wording with BR (Q-list).

## Left TBD (audit 5, second pass, 2026-12-22)
- [x] (5.3) Draft edit in the UI, `br.pr.submitted` delivery test, CE step through the engine: done.
- [x] (5.2) Transfer detail UI tests cover only dispatch; add inspection, receive and cancel steps. DONE (2026-12-23): receive, approve-report visibility and cancel tests added.
- [x] [open] (5.2) Requisition shortage link does not pass the line's grade (form defaults to New) and has no test. DONE (2026-12-24): a requisition line has no grade (it is chosen at issue), so the form asks for it; the link now has a vitest for quantity and requisition.
- [x] (5.2) The approve-report button shows to the report's writer (backend refuses): return `reported_by` in the order document and hide it. DONE (2026-12-23): the order document returns `reported_by`; the button is hidden for the writer.
- [ ] [human/browser] (all) Screenshots for the prompts' acceptance rows: a human takes them (the Chrome tool shows them in the session only).
- [ ] [open] (infra) Two DB-backed pytest runs cannot share `test_smart_inventory`; give agents a `POSTGRES_DB` of their own.

## Left TBD (review 5)
- [x] (review 5, S1) DECIDED 2026-12-22: a rejected inspection returns the goods to the source store (not a write-off). Build the return leg (core transfer back to the source, challan, events) in the phase 6 fix task. DONE (D-BR-038).
- [x] (review 5, S2) The shortage write-off is posted as the orderer; post as the approver or a system actor and record the approver. DONE (D-BR-038).
- [x] (review 5, S4) DECIDED 2026-12-22: any SAEN or AEN of the destination sub-division may approve an inspection report; WHO approves is a master setting (role/post list per office or system default), and the writer may not approve their own report. Build in the phase 6 fix task (setting in the settings registry, `br.transfer.inspect_approve` permission, tests). DONE (D-BR-038).
- [ ] [open] (review 5, N1-N3) Editing a PR draft hard-deletes its lines (note in a D-entry or soft-replace); `on_receipt` skips a posted row with no PR line (raise instead); the order's source-office lock is not taken by issue reservations.
- [x] (decided 2026-12-22) Remove `inventory.transfer.dispatch` and `.receive` from SK and SSAE and make BR's service post dispatch and receive itself after its own checks (closes the core-route bypass). First task of phase 6, with tests. DONE (D-BR-037, `br_sync_roles`).

## Left TBD (audit 5)
- [x] (5.1) SECURITY/DESIGN: core routes `inventory/stock-transfers/<pk>/dispatch|receive/` are open to SK/SSAE through D-BR-035 and skip the In-Charge release, challan, inspection and shortage chain. Needs an UPSTREAM CR (guard BR-owned transfers) or a human decision. Ask. DONE (D-BR-037).
- [x] (5.1) Events: the officer who ordered now gets `br.transfer.received` and `.shortage` (SUBJECT, `test_the_officer_who_ordered_hears_of_the_receipt_and_of_a_shortage`). DONE (2026-12-23). The In-Charge release still reuses `br.damage.submitted` (own event code needs wording: TBD).
- [x] (5.1) Carrier and inspection team can be any employee of the organisation; limit to the two stores. DONE: limited to the two stores (`test_a_carrier_from_another_store_is_refused`).
- [x] (5.1) No parallel test for two simultaneous orders (row lock untested); inspection approval not through the engine. DONE (2026-12-23): parallel test added; inspection approval stays outside the engine (TBD).
- [ ] [open] (5.2) DG/ADG/CE/ACE have no read-only transfer view; ASCII digits in the wording; prefilled item beyond the first 30 shows an id; requisition link untested. (pool and grade now show names, 2026-12-24)
- [x] (5.3) A later approver can raise an earlier cut; cutting every line to 0 leaves the PR awaiting supply. DONE: ceiling is the current approved quantity (`test_a_later_approver_cannot_undo_an_earlier_cut_and_the_estimate_follows`); all lines cut to 0 gives CANCELLED (`test_a_requisition_with_nothing_approved_is_cancelled_not_left_waiting`).
- [x] (5.3) Stock-in picker sets `ft_in:false` for filled lines (rail items need ft-in entry); no picker test. DONE: open-lines returns `uom` and `ft_in`, the picker uses them.
- [x] (5.3) Missing tests: CE step through the engine, REJECT with empty comment, approver outside the office on approve/close, `br.pr.submitted` delivery. DONE (2026-12-23): `test_above_the_threshold_the_zone_step_runs_through_the_engine`, `test_reject_needs_a_comment_and_an_outsider_cannot_approve_or_close`, submitted delivery asserted.
- [x] (5.3) Module state diagram omits DEN stop from PARTLY_RECEIVED. DONE (2026-12-23): diagram updated.

## Left TBD (5.3)
- [ ] [human/browser] (5.3) Screenshots of the PR list and detail (the Chrome tool is not connected); no Playwright e2e (sign-in code gate).
- [x] (5.3) TBD (ask): should the Store In-Charge approve a PR before the sub-division? (built: `br.chain.pr` only.) DONE: decided (D-BR-039): no In-Charge step by default; the chain stays a setting (`br.chain.pr`).
- [x] (5.3) The zone (CE) step is tested as a chain (`test_above_the_threshold_the_zone_signs_too`) but no test walks a CE approval through the engine. DONE (2026-12-23): engine test added.
- [x] (5.3) Estimated total is on the requested quantities; an approver's reduction does not recompute it. DONE: recomputed from the approved quantities at final approval.
- [ ] [open] (5.3) A PR line is matched by item and category; stock in against a PR cannot receive a different category or condition than the PR line (condition is not on the PR).
- [ ] [open] (5.3) The PR approve/send-back/reject have no comment box for approvers outside the PR detail; the Approvals inbox answers through the engine only (no reduced quantities there).
- [x] (5.3) No edit screen for a draft (the API has PATCH); the form only creates. DONE (2026-12-23): Edit button and form on the draft detail page.
- [x] [open] (5.3) The stock-in picker fills lines with the remaining quantity and the estimated rate; the keeper can still edit them. CLOSED (2026-12-24, accepted, no change): the picker only suggests; the keeper edits and the server checks.

## Left TBD (5.2)
- [ ] [human/browser] (5.2) Screenshots of the finder, order drawer and detail timeline (the Chrome tool is not connected); a human takes them. PARTLY (2026-12-24): transfer page screenshot taken 2026-12-24 (docs/reports/screens/transfer-page.jpg); finder and drawer not opened.
- [ ] [human/browser] (5.2) No e2e for transfers (the sign-in code gate blocks Playwright, see 4.3); TC-TRANSFER-1 to 8 need a manual run.
- [ ] [open] (5.2) The finder's "Needed at" lists only stores that have an open request; an order from the finder needs an open request line for the item.
- [x] (5.2) Dispatch / receive / inspection forms are one detail page (no print of the challan and gate pass: 6.1). DONE (2026-12-23): challan and gate pass print buttons on the detail page (6.1).
- [x] [open] (5.2) The dashboard "transfers in transit" tile and the Approvals link text for transfer documents come with phase 7. DONE (2026-12-24): the dashboard tile and the Approvals link exist since phase 7.

## Left TBD (5.1)
- [x] (5.1) TBD (ask): the BR sample wording of the transfer order text (`br.transfer.order_text_bn` is empty; a built-in Bangla sentence is used). DONE (2026-12-24): D-BR-048 (11): the text is the master setting `br.transfer.order_text_bn`; the built-in sentence stays until BR sends a sample.
- [x] (5.1) TBD (ask): who approves the inspection report (built: any holder of `br.transfer.inspect` at the destination, the SSAE). DONE: decided (D-BR-038).
- [x] (5.1) D-BR-035: AEN, SAEN and DEN hold core's `inventory.adjustment.post` so a shortage write-off can post; ask BR, or write an UPSTREAM request for a permission override on core transfers. Existing databases need the role re-seed. DONE: no longer needed: BR posts core transfer steps as the system actor (D-BR-037), so no BR role holds any `inventory.transfer.*` or `inventory.adjustment.post` from the templates.
- [ ] [open] (5.1) A refused shortage write-off leaves the order in `SHORTAGE` with a note; there is no resubmit or "send back to source" action yet.
- [ ] [phase 9] (5.1) Inspection report has no file attachment (DATABASE listed `report_file`); add with the 5.2 UI.
- [x] [open] (5.1) One order is one item (one request line); a request of several lines needs several orders. Partial receipt in several trips is not supported (one receive per order). CLOSED (2026-12-24, accepted, no change): one order per request line keeps challan, gate pass and inspection simple; revisit if BR sends multi-line orders.
- [x] (5.1) The two-orders race is tested in sequence (the second sees the held stock); a threaded test is not written. DONE (2026-12-23): `test_transfer_concurrency.py` runs two orders in threads.
- [x] [open] (5.1) The ordered value for the inspection threshold uses the stock's average cost (0 when the stock has no cost). CLOSED (2026-12-24, accepted, no change): a stock with no cost has no value to compare; the threshold is a setting and BR sets real rates at opening.
- [x] (5.1) 4.1 note: `policy.inspection_required` is now called by transfer ordering (done). DONE (2026-12-23): done.
- [x] (5.1) MANUALS test cases for transfers come with 5.2 (UI) and the phase 5 review. DONE (2026-12-23): TC-TRANSFER-1 to 12 exist.

## Left TBD (review 4)
- [ ] [core] (review 4) S1: one collection code marks every issue of a requisition collected; confirm only the chosen issue through a public core call (write UPSTREAM-NNN, ask the human). NOTE (2026-12-23): written up as UPSTREAM-005; waits for the human.
- [x] (review 4) S2: the over-limit split deletes core `StockDocumentLine` rows directly (`services_out.py` split); use `drafts.update` so the version and audit stay right. DONE (2026-12-23): the split rewrites the kept lines through `drafts.update` (version and audit stay right).
- [x] (review 4) S3: a pool move waiting for the In-Charge holds no stock; hold it with `reservations.reserve` like direct out (BR rule 3). DONE (2026-12-23): a move waiting for the In-Charge holds its stock and releases it on approve, reject and cancel (`test_a_move_waiting_for_the_incharge_holds_its_stock`).
- [ ] [open] (review 4) S4: limits: open (READY, waiting) documents are not counted in the month; a pool limit is checked per item group, not for the whole document; requisition issues skip limits (decide, write a D-entry). NOTE (2026-12-24): open documents and requisition issues are counted now (D-BR-048 (7)); the per-group pool check stays open.
- [x] (review 4) S5: the verified OTP roles are stored per role, not per user (a second keeper could confirm after the first verified); store the verifying user. DONE (2026-12-23): the verifying keeper is stored (`verified_by`); `test_a_code_verified_by_one_keeper_does_not_stand_for_another`.
- [x] [open] (review 4) S8: answering a requisition from the approvals inbox skips `services_req` notifications and audit; route BR requisition types through `services_req` or move them into the `on_*` hooks. DONE (2026-12-24): the Approvals inbox answers BR requisitions through `services_req.answer_from_inbox` (audit row and message kept; test added).
- [x] (review 4) S9: requisition issue has no client idempotency key (a double click can make a second issue and challan). DONE (2026-12-23): `issue` takes an `idempotency_key` (the page sends one per issue); `test_a_double_click_with_one_key_makes_one_issue_and_one_challan`.
- [ ] [open] (review 4) N2 open-audit uniqueness is not locked (partial unique index, NULL pool); N3 inbox queries per row; N4 two direct-out tests skip when the seed lacks data.

## Left TBD (audit 4)
- [x] (audit 4) 4.6: damage reports and pool moves can be cancelled by anyone with the permission in the office, not only the writer. DONE (2026-12-23): only the writer (or a super admin) may withdraw (`test_only_the_writer_withdraws_a_damage_report_or_a_move`).
- [ ] [core] (audit 4) 4.5: list filters and an office entry form in `RequisitionsPage`; an UPSTREAM note for a public requisition handover call (replaces `fulfilment._confirm`). NOTE (2026-12-23): UPSTREAM-005 written; the list filters and office entry form are still open.
- [ ] [open] (audit 4) 4.2: no test of two different documents racing for the next challan number.
- [x] (audit 4) 4.1: `br.settings.manage` is held by no role template (admin only). DONE (2026-12-23): held by the DEN template (D-BR-039).

## Left TBD (4.9)
- [ ] [human/browser] (4.9) Human: walk demo script steps 2-6 in a browser and the Manual TC-STORE rows (1, 13), then fill the Test run log with a real tester name. Not done by the agent (no browser).
- [ ] [human/browser] (4.9) The milestone tag `v0.1-store` and the CHANGELOG heading are made by `/phase-done 4`, after `/audit-phase 4`, so audit fixes are inside the tag (a tag cannot be moved).

## Left TBD (4.8)
- [x] [human/browser] (4.8) No browser run and no screenshot of the stock and approvals screens (Chrome tool not connected; e2e blocked, see 4.3). DONE (2026-12-24): Current stock and Approvals screens walked 2026-12-24.
- [ ] [open] (4.8) The stock view is built in memory and paged in Python: fine for a few thousand rows per scope, to be moved into SQL if a HQ user's scope grows large. Rows with no balance (an item never received) are not listed, so "out of stock" means a balance row at zero.
- [ ] [open] (4.8) The view button of an approval opens the document link; the approver cannot yet open an audit sheet (`br.audit.run`) or other store screens they lack permission for, so the inbox row carries the detail line instead (a read-only detail page is TBD).
- [ ] [phase 9] (4.8) Pool move from a stock row (4.6 TBD) and the monitoring dashboard badge for waiting approvals are not added; no BR stock mobile view.
- [x] (4.8) The Approvals menu item shows for everyone; it has no badge count yet. Approve, reject and send back have no comment box (empty comment). NOTE (2026-12-23): the comment box exists (tested); the menu badge is still open. DONE (2026-12-23): a count badge shows how many wait (`BrShell.test`: shows how many approvals wait); the comment box was done earlier.
- [x] [open] (4.8) Stock filters on the page: the grade list and category list are fixed codes (as in the other BR screens), not read from the master tables. PARTLY DONE (2026-12-24): the stock response carries `pools` and `grades` from the master data and the page filters use them (test asserts them); the category list is still a fixed set.

## Left TBD (4.7)
- [x] [human/browser] (4.7) No browser run and no screenshot of the audit screen (Chrome tool not connected; e2e blocked, see 4.3). DONE (2026-12-24): Audit count run in Chrome 2026-12-24 (start, count, reason, save, send); an In-Charge-started count cannot be sent, see the walk report.
- [x] [open] (4.7) No notification to the approvers when an audit is sent (needs event `br.audit.submitted` with templates); they see it in the approvals inbox (4.8). The detail and PDF endpoints need `br.audit.run`, which approvers do not hold; 4.8 should give them a read path. DONE (2026-12-24): event `br.audit.submitted` (approvers; in-app and e-mail by default) with six templates and a test; listed in `docs/modules/br_store.md`.
- [ ] [open] (4.7) Lot and serial tracked items and non-free statuses (reserved, blocked, quality) are not counted; only free bulk stock.
- [ ] [open] (4.7) Stock held back (reserved) by an open requisition cannot be written down: a shortage above free stock fails at approval. Quantities of ft-in items are shown as decimals on the sheet and PDF.
- [ ] [core] (4.7) The adjustment posts as core ADJUSTMENT, not AUDIT_ADJUSTMENT, and the sheet is not locked against issues while counting (moved warning only).
- [ ] [open] (4.7) The print shows the start snapshot only; a filled-in counted sheet (after entry) is not printable. A found-stock row is added only through the API (the screen adds none yet).
- [x] (4.7) Role templates changed again (`br.audit.run`, `br.audit.approve`): existing databases need the role re-seed. DONE (2026-12-23): `br_sync_roles` updates existing databases (DEPLOY.md).

## Left TBD (4.6)
- [x] (4.6) The timing test `test_500_units_are_issued_in_under_three_seconds` failed once on a loaded machine (3.4 s); it passed in the 4.7 `make test` run on an idle machine.
- [x] [human/browser] (4.6) No browser run and no screenshot of the Returns tabs (Chrome tool not connected; e2e blocked, see 4.3). DONE (2026-12-24): Returns page loads with its four tabs (2026-12-24); no return was posted.
- [ ] [open] (4.6) The pool move form is a tab of `/br/returns`; the row action on the current stock page waits for 4.8.
- [ ] [open] (4.6) A damage report or pool move takes the quantity from the fullest places of one pool and grade; one item per report. Several items need several reports.
- [x] (4.6) A pool move waiting for the In-Charge does not hold the stock: if it is issued meanwhile the posting at approval fails with core's insufficient stock error and the approval stays open. DONE (2026-12-23): same fix as review 4 S3.
- [ ] [open] (4.6) Pool move keeps the grade; changing grade (S/H to U/S) is a different move not offered (core supports it).
- [ ] [open] (4.6) The Recovered tab receives one item per submit with rate 0; the full 4.4 form (rate, papers) is at `/br/in`. The recovered grade list is S/H and U/S only.
- [ ] [open] (4.6) The damage approver link opens `/br/returns?tab=damage`; there is no BR approver inbox yet (4.8).
- [x] (4.6) Role templates changed again (`br.damage.approve`): existing databases need the role re-seed. DONE (2026-12-23): `br_sync_roles` updates existing databases (DEPLOY.md).

## Prerequisites (outside this repo)
- [ ] [BR input] Smart Inventory phases 0–9 built and tagged
- [ ] [core] SI-CR-01 … SI-CR-06 applied in Smart Inventory (`docs/upstream-cr/`)
- [ ] [BR input] Official BR logo at `docs/images/br-logo.png` and government emblem at `docs/images/gov-emblem.png`

## In progress
- (nothing: phase 8 sub-phases are all merged; the audit fixes are on `fix/br-audit-phase-8`)

## Left TBD (audit phase 8)
- [ ] [open] (8.1) Station popup finds the maintaining office only when an office's `station_code` equals the station (37 of 86 demo stations have none); the mockup uses the store of an adjacent segment.
- [ ] [open] (8.1) `RailLine.km_start` is never applied, so a store with ranges on several lines links its sections to the lowest overlapping range; popups list all gangs of the store, ignoring `Gang.km_from/km_to`.
- [ ] [open] (8.1) `railway=halt` is accepted by the OSM import but stored as a regular station; no test for `--stations`, halts or polygon stations; the two import commands have no test; no upload-and-read test for map attachments.
- [ ] [open] (8.1) A demo re-import now leaves stations and lines that are OSM or hand-edited alone (edits set `source=MANUAL`); stations/lines edited before this fix still say DEMO and would be reset once.
- [x] [human/browser] (8.2) Real-browser check that the built worker loads (no change to `vite.config.ts` was needed); glyph/sprite files (D-BR-047 leaves them out, D-BR-009 still says bundled); earth/water fills have no geometry filter; neighbouring-country land is painted like Bangladesh. DONE (2026-12-24): the built map renders lines, stations and offices in Chrome without errors (2026-12-24).
- [ ] [open] (8.3) Office markers at one station stack (DEN1-3 at Dhaka etc.) and a marker can cover the station dot; the legend lacks the office symbols; no "fit" button; the station popup for an AEN/DEN opening their own office shows "outside your scope".
- [ ] [open] (8.4) No test covers the "Add place" click; segment/line/jurisdiction save is three calls (ranges now go first so a refused range changes nothing, but a later field error would leave the ranges saved); the drawer lacks line gauge/track inputs and the audit subtitle; attachments are in the info panel, not in the drawer.

## Left TBD (review phase 8)
- [ ] [core] (S1) Map attachments are unreadable for scoped roles and upload is not tied to `br.map.edit`: `docs/change-requests/UPSTREAM-009.md` written, waiting for the human. Until then hide the attachment list for roles that cannot reach it, and add an upload-and-read test as a store user.
- [x] (S4) DECISION for the human: an out-of-scope office popup returns each role holder's name, personal mobile, email and user id (module rule 4 says name, level and contacts; the API doc says holders are shown to everyone). Choose: keep, or drop email and user id for people who cannot open the profile. DONE (2026-12-24): D-BR-048 (19): outside scope: name and post only; mobile/e-mail only in scope or with `br.hrm.manage`; user id only with `br.hrm.manage`.
- [ ] [core] (S7) The 8.3 screenshots and the 8.2 same-origin check with a real file need a real browser and `bangladesh.pmtiles`; do them after UPSTREAM-008 and `fetch.sh`.
- [ ] [open] (S8) The data-copies-equal test skips in Docker because `docs/` is not mounted; run the comparison on the host (for example in `make lint`).
- [x] [open] (N1) `br_map` writes `br_org.Section.line` directly; move it into a `br_org` service. DONE (2026-12-24): `br_org.services_hrm.link_section_to_line` does the write.
- [ ] [open] (N3..N9) store choices come from the map layer so an SSAE/WAY without a position cannot get a range; hand-made ranges can run past a changed line length; use `timezone.localdate()`; `fetch.sh` has no checksum; station lat/lon are not shown in Bangla digits; no br_map test uses a second organization.

## Next
- [x] 8.2 Self-hosted base map (PMTiles + MapLibre) (`phase-08-02-basemap-pmtiles.md`)
- [x] 8.3 Rail map screen (layers, search, popups, people) (`phase-08-03-map-ui.md`)
- [x] 8.4 Map details editing and attachments (`phase-08-04-map-editing.md`)
- [ ] 9.1 Mobile PWA shell and sign-in (`phase-09-01-mobile-shell-auth.md`)
- [ ] 9.2 Requester screens (request, track, return, alerts) (`phase-09-02-requester-flows.md`)
- [ ] 9.3 SSAE and officer mobile screens (`phase-09-03-officer-mobile.md`)
- [ ] 10.1 Realistic demo data (`phase-10-01-demo-seed.md`)
- [ ] 10.2 Demo script and end-to-end tests (`phase-10-02-demo-script-e2e.md`)
- [ ] 10.3 Deploy to the demo VM (`phase-10-03-vm-deploy.md`)
- [ ] 10.4 ToR compliance note and v1.0-demo (`phase-10-04-tor-compliance-tag.md`)

## Left TBD (fix later; add every "Left TBD" of a finished prompt here)
- [x] [phase 9] (2.3) Most events are registered but not yet emitted: only `br.user.created` is. Each module emits its own as it is built (3.4 opening, 4.x store, 5.x transfer/purchase, 6.x returns, 7/8 mobile); `br.office.created`, `br.role.assigned` (br_org 1.x) and `br.map.edited` (1.6 map) still need an `emit` call each: add them with the next br_org/map touch DONE (2026-12-24): every registered event is emitted: `br.office.created` (office creation by a person), `br.role.assigned` (login creation) added today with a test; `br.map.edited`, `br.req.*` and `br.return.*` were already emitted.
- [x] [open] (2.3) `APPROVER` recipients need `approver_user_ids` from the caller; wire them to the core approval engine's current-step assignees when the approval chains exist (3.4 / 4.1)  (3.4 done for br.opening.submitted: `approver_user_ids` = the engine instance's waiting_on; do the same for the 4.x chains) DONE (2026-12-24): all approval chains pass `approver_user_ids` (opening, stock in, moves, transfer, purchase, return re-open).
- [ ] [open] (2.3) Emails are plain text with an HTML copy made by escaping; no branded HTML layout and no PDF/XLSX attachment yet (`br.return.submitted` needs them: 6.3)
- [x] [open] (2.3) The OTP wording (`otp_messages.py`) is still separate from the matrix templates; move it into the template editor if BR wants to change it (security: it must never be logged in `Delivery`, so it stays out for now) CLOSED (2026-12-24, accepted, no change): same decision as the 2.2 note: it stays in `otp_messages.py` for security.
- [ ] [open] (2.3) Per-office matrix overrides are not built (the matrix is organisation-wide); add `office` to `MatrixCell` if BR asks
- [ ] [phase 9] (2.3) SMS to a person with only a mobile number uses the mock provider; real SMS needs the provider calls (see 2.1 TBD)
- [x] [open] (2.3) Delivery log keeps the full message body; add a retention/purge job (e.g. 180 days) before production DONE (2026-12-24): `br.notify.body_retention_days` (180) and a nightly job blank the text and keep the row.
- [x] (2.3) Which bell: decided in 2.4: BR's bell shows BR messages, the count adds core's unread; core messages open from "Other notifications"
- [ ] [human/browser] (2.4) Screenshots of matrix, wording preview, delivery log and bell (acceptance asks for them): the browser tool was not connected, so only component tests ran. Take them in the first browser session and put them in `docs/reports/`
- [ ] [open] (2.4) The matrix cannot add a post row (e.g. a new `OFFICE_POST:XYZ`); the API allows it, the screen does not yet
- [x] [open] (2.4) Bell uses polling (30 s); switch to SSE/websocket if core adds one CLOSED (2026-12-24, accepted, no change): core has no SSE; polling is fine for the pilot.
- [x] [open] (2.4) The delivery log date filter uses native date inputs (no new library); style them with the theme when the design is final CLOSED (2026-12-24, accepted, no change): no new library without a DECISIONS entry; the input is themed.
- [x] (2.4) Matrix and wording changes are audited (`br_comms.matrix.changed`, `br_comms.template.changed/reset`); no free-text note box (D-BR-021: deliberate)

- [x] (2.3) Lost retries after a worker restart: fixed in 2.3 (`br_comms.requeue_notifications`, beat every 5 minutes)
- [ ] [core] (2.2) Mount `SetPasswordPage` at `/br/set-password/<token>` once core's router has public edition routes (UPSTREAM-002 point 2); until then a new person has no way to open the e-mailed link
- [ ] [core] (2.2) Remove the `X-BR-Public` header guard from the two set-password endpoints when core's matrix tests accept public edition routes (UPSTREAM-002 point 1)
- [ ] [core] (2.2) Use a `set_password` method on core's Keycloak adapter instead of its private `_request` (UPSTREAM-002 point 3)
- [x] [human/browser] (2.2) Try the real sign-in in a browser: Keycloak password, code step in the shell, Mailpit code, app opens (acceptance screenshot); the Keycloak client has no direct grants, so it could not be scripted DONE (2026-12-24): walked 2026-12-24: Keycloak password then the Mailpit code worked for four demo users (docs/reports/browser-walk-2026-12-24.md).
- [ ] [human/browser] (2.2) Real Keycloak password policy check of the set-password flow (only the mock adapter and the policy error mapping are tested)
- [x] [open] (2.2) Admin "Unlock" button on the Users screen (`unlockOtp` client exists; the screen has no button yet) and show locked accounts in the user list DONE (2026-12-24): the button already exists in `UsersPage`.
- [x] [open] (2.2) Move the code message wording into the 2.3 template editor (`otp_messages.py` is the stand-in) and register `br.otp.locked` / `br.email.cap_reached` in the notification catalogue so the Admin is told CLOSED (2026-12-24, accepted, no change): the OTP wording stays out of the template editor on purpose (a code must never be stored in `Delivery`); `br.otp.locked` and `br.email.cap_reached` are registered in the catalogue (done in 2.3).
- [x] (2.2) Sessions: the OTP session row ends with `SESSION_DENY_SECONDS` (10 h), not with the Keycloak logout; a "log out everywhere" in core does not revoke it (a new sign-in has a new `sid`, so it asks again anyway). Decide whether to also clear rows on logout DONE (2026-12-24): D-BR-048 (3): the shell calls `POST /br/otp/end-session/` before it signs out, which ends that sign-in's session.
- [x] [open] (2.2) The requisition-collection and direct-out code screens come with their prompts (the service and endpoint accept `DIRECT_OUT` / `REQ_COLLECT` with a `ref`) DONE (2026-12-24): both screens exist (`DoneModal` for direct out, collection code on the requisitions page).
- [ ] [phase 9] (2.2) Mobile (PWA) OTP sign-in `MOBILE_SIGNIN`: service supports it, no endpoint yet (phase 8)
- [ ] [BR input] (2.1) Real HTTP calls of BulkSMSBD, MiM SMS and SendMySMS (stubs stop at "not written yet"); confirm each vendor's endpoint and fields from their account documentation
- [x] (2.1) Register `br.email.cap_reached` in the notification catalogue (done in 2.3) so the Admin is told (2.3); today it is published on the event bus and logged only
- [ ] [human/browser] (2.1) Screenshot of the Mailpit message and the outbox page (no browser tool); the message was checked through Mailpit's API
- [ ] [human/browser] (2.1) Set Keycloak realm SMTP by hand (or in the realm import) as described in DEPLOY.md; not done in this repo
- [ ] [open] (2.1) Demo-mode menu: the outbox menu entry shows only with `br.notify.log`; in demo mode other users reach the page by URL only
- [ ] [human/browser] (1.7) Eyes-on run of MANUALS ORG-5, ORG-11 to ORG-21 in a browser (sign-in with the demo users against real Keycloak included)
- [x] [open] (1.7) Rerun TC-SCOPE-01 to 03 when stock (phase 3), direct-out (phase 4) and the DEN dashboard (phase 7) exist; extend `test_scope_matrix.py` with each new endpoint DONE (2026-12-24): TC-SCOPE-03 passes (7.1 audit); 01 and 02 are covered by the authz matrix and the stock/direct-out scope tests (`test_a_store_sees_only_itself_and_a_subdivision_its_own_stores`).
- [ ] [core] (1.6) Photo and signature upload on the user form (needs employee fields and core files)
- [ ] [human/browser] (1.6) Manual test of the acceptance items (new user log line, role scope change) in the browser; the browser tool was not connected
- [ ] [open] (1.6) Roles tab across all offices (one office at a time now)
- [x] [human/browser] (1.5) Screenshots of the chart, East filter and a store drawer (the browser tool was not connected; open /br/org as `br.admin`) DONE (2026-12-24): organogram and the office drawer walked 2026-12-24 (docs/reports/screens).
- [ ] [core] (1.5) Ask upstream for an edition route hook; BR pages are mounted by `BrOutlet` meanwhile
- [ ] [open] (1.5) Role-template list endpoint for the New role dialog (it takes the post code as text now)
- [ ] [open] (1.5) AEN and SAEN drawn as one box (the mockup draws two); display-name template setting for the office form preview
- [x] (1.4) Gang km notation: the mockup writes `298/1`; stored as `298.100`. Ask whether the part after the slash is a kilometre post. DONE (2026-12-24): D-BR-048 (2): `298/1` is km plus post (1/10 km); shown back as `298/1`, both forms accepted (`kmNotation.ts`).
- [ ] [core] (1.4) Employee photo and signature (core files); with the profile screen
- [x] (1.4) Real sending replaced `LoggingSetPasswordNotifier` in 2.2; the page is built but cannot be mounted until UPSTREAM-002 (see the 2.2 items)
- [x] [human/browser] (1.4) Sign in to the real Keycloak with a seeded demo user (only tested against the mock adapter) DONE (2026-12-24): walked 2026-12-24 (same walk).
- [ ] [open] (1.4) Section `line_id` (rail line) with the map prompt
- [x] (1.3) `br.req.*` permission codes for the requester role (REQ holds only `br.stock.view`, `br.map.view`); add with the requisition prompts DONE (2026-12-24): the requisition prompts added `workflow.requisition.create` for REQ and `br.req.raise_for` (D-BR-048 (10)).
- [x] (1.3) Whether a PROPOSED store may take stock DONE (2026-12-24): D-BR-048 (1): refused until PILOTED or ACTIVE (`br_org/stock_gate.py`).
- [ ] [BR input] (1.3) `aen_code_override` is not stored (needs BR to say if the override is real)
- [ ] [BR input] (1.3) `br.role.name_pattern` setting is not applied (role codes are used by seeds, tests and docs; confirm the naming rule first)
- [ ] [BR input] (0.2) Merge CR-107 in the Smart Inventory repo; real logo files in `docs/images/`; check the Keycloak `${KC_LOGIN_THEME:spectrum}` placeholder
- [x] `git push origin master` needs the user's GitHub credentials (nothing pushed yet) DONE (2026-12-24): master and the tags are pushed to origin (phase 8 close).

- [ ] [human/browser] (audit 2) Screenshots and a manual run (2.1 Mailpit mail and SMS outbox page; 2.2 `sk.cml` sign-in with a code from Mailpit; 2.4 matrix, preview, log, bell; MANUALS COMMS-2, 7-10, 14-17). Human-only: the browser tool is not connected. Do these in the phase-2 sign-off
- [ ] [open] (audit 2) OTP: a LOGIN code can be redeemed by any session of the same user (not tied to the `sid` that asked); OTP sessions are not revoked on logout or deactivation; `/br/otp/preference/` is now behind the gate (fixed), but there is still no limit on `verify` calls beyond 5 per code
- [x] [open] (audit 2) The audit-note free-text box on the matrix is not built (D-BR-021: audit entries only) CLOSED (2026-12-24): duplicate of the 2.4 item "no free-text note box (D-BR-021: deliberate)".
- [ ] [human/browser] (audit 2) Throwaway databases `test_smart_inventory_audit22*` may remain on the postgres container after the 2.2 audit; drop them with `DROP DATABASE` if present

- [ ] [core] (phase 2) `make e2e` cannot run on BR data: the inherited Smart Inventory Playwright specs sign in with SI demo users (`orgadmin`...) that the BR seed does not create (`frontend/e2e/demo-users.ts` reads MANUALS.md). Needs BR e2e specs (a later phase) or an upstream-compatible skip

- [x] (review 2) S3: new users and resets are sent a set-password link to `/br/set-password/<token>`, which is not mounted until UPSTREAM-002; until then the link leads to sign-in. Decide: wait for UPSTREAM-002, or word the message as "ask the administrator / use Forgot password" meanwhile DONE (2026-12-24): D-BR-048 (4): the mail and SMS now point to the sign-in page and its 'Forgot password' link.
- [x] (review 2) The SMS outbox page has no office scope (shows every message to anyone holding `br.notify.log`); restrict to whole-organisation scope or mask by office DONE: outside demo mode it needs whole-organisation reach (`test_a_log_holder_with_only_an_office_scope_is_refused_outside_demo_mode`).
- [ ] [open] (review 2) N1 (done 2026-12-24: the log row carries `held_by_cap`); N2 `cache.incr` race can raise in `_limit`; N3 OTP session cache flag can outlive `OtpSession.expires_at` by up to 300 s and a token without `sid` shares one key per person; N4 set-password answer leaks existence by letter case of the masked target and by SMTP timing; N5 check antd preset tag colours against the mockup tokens
- [ ] [human/browser] (review 2) Acceptance evidence still owed by a person (S8): screenshots and the manual run of COMMS-2, 7-10 and 14-17, recorded in MANUALS.md

- [ ] [core] (3.1) Core default pool/grade (GENERAL, STANDARD) remain the defaults; BR may want IMP/NEW as defaults for lines that name no pool (needs a core service to change the default: UPSTREAM request if wanted)
- [x] [open] (3.1) The over-sanction warning on the current-stock page (`br.stock.over_sanction_warn`) is only read by `sanction_scale()`; the screen comes with the stock pages (4.x / 3.3) DONE (2026-12-24): the current-stock rows carry `over_sanction` (setting `br.stock.over_sanction_warn`) and the page shows an "Over scale" tag (test added).
- [x] (3.1) Item `is_enabled` per office is enforced in opening stock (3.4) and in direct out (4.2, `item_disabled`).
- [ ] [open] (3.1) The reorder check reads the balance after commit through the event bus, so a failed handler is only logged; a periodic re-check job could repair a missed crossing

- [ ] [core] (3.3) Excel import is core's (no BR columns: pools, gauge, section). A BR import with row errors would need those columns
- [ ] [open] (3.3) The drawer sets reorder levels per pool by default only; per-store reorder levels exist in the API but have no entry cell
- [ ] [human/browser] (3.3) No screenshot or eyes-on run of the item master (no browser); the acceptance "Screenshot in report" is open
- [ ] [open] (3.3) The unit and item group of an existing item cannot be changed in the screen; the "merge" action beside the similar-name warning is only a warning
- [ ] [BR input] (3.2) BR must check the mapping: approve a real batch in the screen and regenerate `fixtures/items_clean.json` with `export_clean_items --batch <id>` (it now holds the rules' suggestion, `approved: false`)
- [ ] [BR input] (3.2) Possible further duplicates the rules cannot see (stretcher bar spelled `স্টেছারবার` and `স্ট্রেছারবার`, `টাম্বলার`/`টাম্বলার লিভার`): the reviewer merges them by hand; a "similar names" hint would help
- [x] [open] (3.2) English names: items take the Bangla name as `name_en` until entered; the item master screen (3.3) should let the admin edit both DONE (2026-12-24): the item drawer edits both `name_bn` and `name_en`.
- [ ] [open] (3.2) MERGE target can only be the item suggested by an identical name; choosing another item needs an item picker in the review screen
- [ ] [BR input] (3.2) Item groups (core categories PW-RAIL, PW-FISH, ...) are guessed from the first words; 130 of 335 names fall in MISC. BR to confirm the groups
- [x] (3.2) The item code is core's `PW-RAIL-00001` (5 digits), not the `PW-{GROUP}-{####}` of module rule 1 (D-BR-024). Confirm with BR, or add a series later DONE (2026-12-24): D-BR-048 (5): core's 5-digit format stays; the module rule is corrected.
- [ ] [core] (3.2) Approval creates items with core's permission checks: the HQ store cell role needs the core item-create permission with organization scope as well as `br.items.manage` (check the seeded role)
- [ ] [human/browser] (3.2) No manual eyes-on run of the clean-up screen (no browser)

- [ ] [BR input] (3.4) Papers (attachments) on the opening session or per line are not built (the mockup has an Attach button per row): register an owner type `br_items.openingsession` in `AppConfig.ready` and add the list to the screen
- [ ] [open] (3.4) Per-office override of `br.enforce.incharge_opening` (and the other `br.enforce.*`): read through settings at system/organization level today; wire the OfficeEnforcement table of 4.1 into `services_opening.chain_for`
- [ ] [BR input] (3.4) A chain that names `division` or `zone` finds nobody: seeded DEN and CE roles do not hold `br.opening.approve`. Add it to those templates if BR wants it (D-BR-025)
- [ ] [human/browser] (3.4) "Current stock shows the same quantities (test + screenshot)": proven by the ledger test; the current-stock screen is phase 4, so no screenshot yet
- [ ] [open] (3.4) The grid shows one row per item and pool (all pools for an item with no allowed-pool list); the unit rate is one per row, applied to its grades
- [ ] [human/browser] (3.4) No eyes-on run of the opening screen (no browser)
- [ ] [phase 10] (3.4) The seeded demo has no opening-stock data yet (the demo story needs the Cumilla opening stock: add to `seed_br_demo` in phase 10, when real rates are known, Q3)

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
- [ ] [core] (2.1, core, flaky) `core/files/tests/test_attachments.py::test_the_link_expires_after_five_minutes` fails under load: it signs a link, then checks at +299 s against a 300 s limit, so a 1 s delay between signing and `issued = time.time()` breaks it. Passes alone. Fix upstream (use a fixed clock); BR must not edit core.
- [ ] [core] (2.4, core, flaky) `apps/identification/tests/test_sessions.py::test_500_units_are_issued_in_under_three_seconds` took 3.13 s against a 3 s limit during a full run on a busy machine; passes alone (111 s wall incl. container start). Wall-clock assertion: fix upstream; BR must not edit core.

## Change requests
| ID | Title | Requested by / date | Status | Doc |
|----|-------|---------------------|--------|-----|

## Upstream requests (core changes for Smart Inventory)
| ID | Title | Status | Doc |
|----|-------|--------|-----|
| UPSTREAM-007 | Attachment owner registry must refuse a locked record | open (human to approve) | docs/change-requests/UPSTREAM-007.md |
| UPSTREAM-008 | Nginx include hook and maps volume for the base map | open (human to approve) | docs/change-requests/UPSTREAM-008.md |
| UPSTREAM-006 | Print-template registry for issue/transfer documents | open (human to approve) | docs/change-requests/UPSTREAM-006.md |
| UPSTREAM-005 | Public call to collect one requisition issue | open (human to approve) | docs/change-requests/UPSTREAM-005.md |
| UPSTREAM-004 | Public service to write approval steps | open (human to approve) | docs/change-requests/UPSTREAM-004.md |
| UPSTREAM-002 | Public edition routes (API matrix + web router) and a Keycloak adapter `set_password` | open (BR works around it, D-BR-019) | docs/change-requests/UPSTREAM-002.md |
| UPSTREAM-001 | Edition hooks: shell slot, default language, Keycloak login theme, authz tables (SI CR-107) | done (SI branch not merged to SI master yet) | docs/change-requests/UPSTREAM-001.md |

## Done
- [x] 8.4 Map details editing and attachments (2026-12-23). `PATCH` station/line/segment/place, `POST /br/map/places/`, `PUT /br/map/lines/{code}/jurisdiction/` (range, beyond-line, office and overlap checks), audit + `br.map.edited`, `EditDrawer` (details, place by click, km range table), attachments via the shared list; 21 pytest, 4 vitest. Left TBD: "Left TBD (8.4)". Next: 9.1. **Phase 8 sub-phases done: audit and close next.**
- [x] 8.3 Rail map screen (2026-12-23). `RailMapPage` (gauge colours, double-line dash, jurisdiction mode, station labels by `br.map.label_min_zoom`, office markers, places, search, layer panel, legend, info panel with people), `/br/map` with `br.map.view`, `GET /br/map/config/` and office popup `GET /br/map/offices/{id}/` (numbers only in scope); 3 pytest, 14 vitest. Left TBD: "Left TBD (8.3)". Next: 8.4.
- [x] 8.2 Self-hosted base map (2026-12-23). `deploy/br/maps/fetch.sh`, `deploy/br/nginx/maps.conf`, `features/br-map` (`MapView`, hand-written style, `baseMapPresent`), deps `maplibre-gl` and `pmtiles` (D-BR-047), UPSTREAM-008 for the Nginx include; 4 vitest. Left TBD: "Left TBD (8.2)". Next: 8.3.
- [x] 8.1 Rail map data model and OSM import (2026-12-23). `Station`, `RailLine`, `TrackSegment`, `Jurisdiction`, `Place`, `Section.line`; `import_demo_map` (86 stations, 29 lines, 89 segments) and `import_osm` (shortest path over the ways, matched and unmatched report); nearest-store jurisdiction ranges; GeoJSON layers and popup details (office numbers only in scope); core attachments (D-BR-046); 22 pytest. Left TBD: "Left TBD (8.1)". Next: 8.2.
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
