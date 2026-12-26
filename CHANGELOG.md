# Changelog: BR P-Way MMS

Newest first. Each milestone is a git tag. Agents add entries under **Unreleased**.

## Unreleased

- Rail map: SSAE/WAY pins are green in the East zone and violet in the West zone (legend shows both), and Bangladesh has a light green fill with a green outline so the border is easy to see. Border shape from Natural Earth (public domain), D-BR-111.
- Rail map: the map fits the screen height (no page scroll) and you can zoom out far enough to see all of Bangladesh; "Fit Bangladesh" shows Panchagarh to Cox's Bazar. The zoom-out limit was set by a narrow `maxBounds`; on a wide window the width set the limit and only about 4.5 degrees of latitude showed.
- Monthly return: pressing Open scrolls to the paper. With a long list (the admin, HQ: 100+ stores) the paper sat below the list and Open seemed to do nothing.
- Seed step `later_template_codes`: a permission added after the first seed (`br.items.view`) reaches existing templates and roles on re-seed.
- The Store Keeper and Store In-Charge can open the item list read-only (`br.items.view`). The Playwright helper `frontend/e2e/br-helpers.ts` reads the demo password from the "Password for all" line of `docs/MANUALS.md` again (the MANUALS rewrite had broken it: every browser test signed in with a wrong password and Keycloak locked the user for a while).
- Fresh-stack downloads recorded: challan, transfer challan, gate pass, B.R.E/1730 and all 27 reports in PDF, Excel and Word (81 files) checked.
- Handoff docs corrected: `STATUS.md`, `TODO.md` and the `docs/TEST-CASES.md` run log now list exactly what was walked on the fresh stack (two Chrome rounds) and what was not repeated (downloads, the 148 manual rows).
- chore: handoff check on a fresh localhost deployment (project containers, volumes, images and build cache deleted, then `make up` and `make seed-br`); docs: DEPLOY log row, free-space and mail-subject notes, MANUALS fresh-start and problem rows.
- fix: small findings of the walks: one "role assigned" notice for a new user (core rule off by seed step `one_role_notice`), sign-in code boxes cleared after a wrong code, one clear text on the set-password page, `seed-br-reset` removes the E2E work types.
- feat: the bell shows each message in the language of the screen (in-app messages keep both languages, migration `br_comms.0006`; the list is asked for again when the language is switched).
- test: second Chrome walk of the remaining workflows (phone app, DEN step, monthly return submit, map, dashboards), recorded in TODO and `docs/TEST-CASES.md`; no code change needed.
- docs: `docs/MANUALS.md` is now a user manual (credentials, what each role can do, mermaid flowcharts of every workflow); test cases and the test run log moved to `docs/TEST-CASES.md`; REQUIREMENTS §9 OTP lock wording corrected.
- fix: `seed-br-reset` also makes the test login "Mobile Only Test" inactive. Second Chrome walk of the core story recorded in TODO.

2026-12-26, due works 7 and 9:
- Fixed: a place added by a click on the map was sent with too many decimals and refused; `seed-br-reset` no longer stops on clean-up groups that point at test items.
- Audit names in both languages, month figures never shown as empty while loading, test people made inactive by the reset, the BR tab title (CR-110 merged); backend type check clean.
- The last ten MANUALS rows walked in Chrome (DASH-06, STORE-13, STORE-30, TRANSFER-8, RETURN-01, MOBILE-1, 2, 3, 6, 10): all 148 rows have a PASS.
- 42 browser tests (new: 20 rows of the store, transfer, purchase, opening, map, items and messages); MANUALS: 81 more rows with a PASS.

Whole-system check and the manual tests in Chrome after `v1.0-demo` (D-BR-109):
- Users & roles: "Edit" changes a person's details, office, gang and roles on the same login; "Unlock login" opens a locked one; nobody locks or changes their own.
- Physical audit and Returns (recovered, damage, category move) name the store and let a person with several choose; before, the first store of the list was taken silently.
- Organogram opens centred on the top office (a third of the page was empty) and prints the whole chart on one A3 sheet (only the visible part before).
- Role editor: permissions and modules by name instead of codes. Office lists tell the store Cumilla from the AEN/SAEN office Cumilla.
- Message wording: the placeholders of every event are listed and previewed; "account created" and "role assigned" name the person.
- Amounts are grouped in lakh and crore in approvals, stock in, current stock, issue limits and the report files.
- The admin dashboard lists the latest audit actions without module and class names.
- `TODO.md` read through: missing items added (CI, manual rows, UPSTREAM-003, questions for BR), due works 7 and 9 opened again.
- `frontend/e2e/br-manual.spec.ts`: ORG-16, 19, 20 and COMMS-7, 8, 9, 15 as a browser test.

## v1.0-demo (2026-12-25)

- Phase 10 closed: reviewed (`docs/reports/br-review-phase-10.md`), ten points fixed. A purchase requisition is checked again for closed categories when it is sent; two lines of one item share the stock in the shortage; `br_setup --structure` also makes the role `BR-ADMIN`; the restore test and `DEPLOY.md` use the BR image names; the demo seed tries again after a deadlock everywhere.

- 10.1 Demo data (D-BR-099): `make seed-br-reset` clears the demo's business records and tells the demo story again through the services: 45 stores, four months of receipts and issues, monthly returns, snapshots, and the open work of Cumilla and Laksam. Demo mode only.
- 10.2 Demo script with exact clicks in `docs/MANUALS.md`; browser test of steps 1 to 12 (`frontend/e2e/br-demo.spec.ts`). `br-direct-out.spec.ts` uses the story's stock and makes no items of its own.
- 10.3 `deploy/br/smoke.sh` (is an install up?) and `deploy/br/restore-test.sh` (can this backup be restored?), both run locally.
- 10.3 proven by a fresh deployment on localhost (D-BR-102); `DEPLOY.md` section B can be followed alone on a VM. `COMPOSE_PROJECT_NAME` is in `.env.example`, so the stack never shares volumes with Smart Inventory.
- 10.4 `docs/TOR-COMPLIANCE.md`.

- Item clean-up: "Looks like" names groups that may be one item spelled twice (D-BR-104).
- Reports page: groups as in the mockup, with a card for the monthly return (D-BR-105).
- `br_setup --structure`: offices, roles and master data of a real install without demo people or stock (D-BR-106). `deploy/br/compose.prod.yml`: own image names in production.
- Administration → Audit log in the BR menu.
- Phone, items to return: two queries for the whole list, not two per line.

### Fixed (found by the browser test of the demo script)
- Sign-in: a correct code no longer asks for a second one. Every sign-in counted twice against the limit of 20 codes per address in ten minutes, so an office behind one address was held up after ten people.
- The person whose requisition needed a transfer is told when the items reach the store (`br.req.stock_arrived`, in the app and by SMS).
- Requisition: "short" counts what is kept for this requisition as present; after an approval of 12 of 20 it said 20 short, not 8.
- Purchase requisition: a category the item may not be held in is refused when it is saved. Before, it went up to the DEN and the delivered items could then not be received. Categories show their names, not codes.
- Rail map search: an office shows its level, so the store Cumilla and the sub-division Cumilla can be told apart.
- A language chosen in the header or on the phone is saved and used for messages from the first time (D-BR-108; migration `br_org.0007`).
- Direct stock out and new requisition take kilometres as `298/1`, in Bangla digits too; before only `298.100` worked there.
- Direct stock out: an issue sent within a second and a half of the last keystroke came back as a draft on the next visit and could be sent twice; "Clear the form" left the draft on the server.
- `seed_br_demo` refuses to write stock history when `BR_DEMO_MODE` is false. Before, invented opening stock was written first.
- Demo: stores that have not sent last month's return show as late after its due date.
- `DEPLOY.md`: map file before the smoke test, key command that needs no Python, Keycloak console behind an address rule, nightly backup line, update steps.
- Purchase requisitions: amounts with lakh grouping.
- Purchase requisition: the page of a requisition now offers Approve, approved quantities, Send back and Reject to the person it waits for. It never did; only the approvals list worked.
- Old material of every imported item can be received into S A Return (D-BR-100); 253 of 335 items refused it. Run `make seed-br` once on a demo system.
- Approvals list: a document with several items shows the first item with its own quantity and "1 more", not the sum of all items under the first code.
- Monthly return: a document of a later month that still waits no longer refuses the check of an earlier month (D-BR-101).
- Dashboard: "View on map" looks like the other buttons, amounts on the chart scale are in lakh and crore (crores were cut off), and the greeting uses the Bangla name in Bangla.
- `make seed-br` works on an empty database: it makes the administrator it acts as (D-BR-103). It needed Smart Inventory's `make seed` first, which no deployment step said.
- Demo story: an office added by hand (step 1 of the demo) gets no history at the next reset.
- Stock finder: shows the distance from the store in need, by the station when the office has no place of its own.

## v0.3-mobile (2026-12-25)

Phase 9 closed (tags `br-phase-9`, `v0.3-mobile`): the phone app for requesters, the store and officers. Audit `br-audit-phase-9.md`, review `br-review-phase-9.md`.

### Fixed (review of phase 9)
- A store person of another office who is named as the collector can no longer mark ready, send the code or confirm the collection, and no longer sees that store's stock or return requests.
- A repeated Send never makes a second request after a correction, survives leaving the page, and says so when the store sent the request back or it was cancelled meanwhile.

- `frontend/e2e/br-phone.spec.ts` and `br-helpers.ts`: the phone flow in a real browser, with the sign-in code.
- D-BR-098 (audit of phase 9): a request from the phone is sent in one step and never doubled; a request that was sent back can be corrected on the phone; AEN and DEN can open a requisition forwarded to them; only collected items can be returned; a requester writes only in their own name; the message of a new account leads to the set-password page; quick stock out keeps one issue when the code fails and lists open issues. Migration `br_store.0012`.
- D-BR-097: sources of material can be corrected or finished; the In-Charge closes a recovery on screen; inspection reports take photos and PDFs; approvers can open the papers they approve; "Move" on a row of current stock. Migration `br_store.0011`; run `br_sync_roles --prune`.
- Phone app under `/m` (9.1 to 9.3, D-BR-095): requesters ask, follow, collect and return items; the store approves (also for less), issues with a code and answers returns; officers see their stores in short. Installable, Bangla and English. Migrations `br_store.0010`, `br_comms.0005`. Run `br_sync_roles --prune` once: requesters no longer see stock quantities.
- D-BR-096: the sign-in page says "P-Way Material Management System for Bangladesh Railway".
- D-BR-094: a requisition the Store In-Charge writes for a person is approved at once (Smart Inventory CR-109).
- D-BR-093: photo and signature of a person can be uploaded (Users page); the signature is printed on a challan above the person who issued or approved it. Migration `br_org.0006`.
- D-BR-092: papers of a stock-in open from the approval drawer and the stock-in list, with the purchase requisition number; today's issues and receipts show on the dashboard chart at once; report previews are English in English; map search takes Enter and tells a station from a store; a refused map edit shows its reason in sight; the administrator's header names the role; an issue limit without steps says who approves.
- D-BR-091: approvers of a second or later step get a message with a link; `br_sync_roles` keeps and restores the rail map permission (run it once on an installed system); user guide at `/br/help`; the schedule form no longer shows a DEN a permission error; reports use Category/Condition and English names in English; months in words; date inputs start at today in Dhaka, not the UTC day.
- D-BR-090: the direct stock out page lists open issues, so an approved over-limit line can be handed over; a split issue expects recovered material once; a wrong line says which and why; Enter in an item box takes the searched item.
- D-BR-089: messages open the document they are about, carry no internal ids and name the right stores and quantities; a waiting dispatch and a submitted inspection report now reach the people who answer; approvers read the facts, limits and lines of a document in a drawer before answering.
- Transfer: "Find stock" on each request fills the finder; the order uses the wording of master settings with Bangla digits; each store sees only its own steps; days are written day first.
- Direct issue: the prefilled work description is always Bangla (it is printed); warnings are shown in the warning colour. Dashboard: a waiting task no longer breaks the page (found before release).
- Chrome walk 6 fixes: opening stock goes to the store's receiving place (requisitions said "0 in stock"); "ready to collect" goes to the person who asked, not the keeper who typed it; approval details in Bangla, with who asks for what; each step of a requisition shown once; an error is shown once; tag colours as the mockup's chips; core mail to a made-up `@mobile.invalid` address is not sent. D-BR-088: the In-Charge's own entry counts as the In-Charge approval.
- D-BR-087: office requisition form; found stock on the count screen; one all-or-nothing save for a track, its line and km ranges, with every store to choose from; dashboard report links and the reports page take several stores; set-password answers no longer hint who exists; tag colours from the mockup.
- `docs/data/item-mapping.xlsx`: the pilot item list for BR to check (possible duplicates, groups, units).
- D-BR-084: CloudXino SMS gateway (`SMS_PROVIDER=cloudxino`, `SMS_API_SECRET`), `manage.py sms_check`; an SMS that may have gone out is not sent again; a refused set-password SMS no longer counts as delivered.
- D-BR-083: `import_osm_places` loads level crossings and rail bridges from OpenStreetMap, marked as not confirmed by BR; API answers are compressed by nginx (`deploy/extra-nginx/gzip.conf`).
- D-BR-085: the real BR logo in the header and the emblem as a real PNG on the printed papers.

- D-BR-082: the settings "Role naming pattern" and "Office display name pattern" are removed; they had no effect.

- D-BR-080: the DEN role may approve opening stock when `br.chain.opening` names the division, and so sees the opening figures of the own division. Run `br_sync_roles` on an installed system.

- D-BR-079: the Stock register shows pool and grade moves in their own two columns.

- D-BR-077: a document reversed in its own month is left off the B.R.E/1730 with its reversal. D-BR-078: stock with no cost under a value limit needs approval, with the reason on the issue screen, in the document's checks and in the approver's inbox.

- D-BR-076: the Stock overview report has a subtotal row per division and per zone (screen, PDF, Excel, Word), only for offices in the user's scope. `make test-own REUSE=1` keeps the test database between runs.

- D-BR-075: dead stock (report and dashboard) counts idle time from the last issue or transfer out; receipts, count adjustments, pool moves and reversed issues no longer reset it. `make test-own` starts postgres when the stack is down.

- D-BR-051: a pool limit is checked for the whole document; stock in against a PR may arrive in another category with a typed reason (`pool_differs`).

- fix(br_comms): a LOGIN code only opens the sign-in that asked for it. fix(br_reports): "Stock out by employee" counts challans, not ledger lines. feat(br_items): daily reorder re-check. fix(br_purchase): a receipt row with no PR line is refused.

- fix(br_comms): the OTP send limit no longer raises when its counter expires between two cache calls (`_bump`).

- Core merge (CR-108 from Smart Inventory, D-BR-050): the public set-password page and routes; one requisition issue is collected on its own; map attachments readable by every holder of the map right and added only with `br.map.edit`; no new papers on a locked opening stock; the challan and gate pass also at core's print route; Nginx serves the base map through core's include folder (`deploy/extra-nginx/maps.conf`). OSM `railway=halt` is now stored as a halt station.

- Fixed: sending a count started by the Store In-Charge now says who must start it (D-BR-049). The dashboard has "View on map" and "Print" buttons.
- Reports page no longer shows a permission error to roles that cannot schedule reports for others (the HR list is asked only when needed).
- Approvals inbox shows what a stock-in is about (paper, source, lines, total); rail map notice no longer hidden by the panels; report preview drawer wider and scrolls sideways.
- Monthly return page: the approver can approve or refuse a re-open request in place.
- Dashboard stores table: a six-month stock value sparkline per store.
- Word reports: repeating head row and a page n / m footer.
- Current stock: pool and grade filters come from the master data. Dashboard: value by zone or division keeps an "Unassigned" row; the Admin dashboard skips stock tiles it never shows.
- Dashboard: a switcher for people with several role types; stock view batches sanction scale and reorder level lookups; the by-employee reports separate two people with one name.
- Approvals inbox answers BR requisitions through the requisition service (audit and messages kept); new event `br.audit.submitted` tells approvers a stock count waits; the map import links sections through a `br_org` service.
- Notifications: `br.office.created` (office added by a person) and `br.role.assigned` (login creation) are now emitted. Current stock: lines above their sanctioned scale carry an "Over scale" tag. Report schedules keep the store, pool, grade and search chosen on the page.
- The code printed on a B.R.E/1730 opens a public verification page; the OSM snap uses a grid index; transfer screens show pool and grade names; the monthly return list has coloured status tags; the schedule form says which period a period report covers.
- Requisitions: a nominated collector with no e-mail or mobile number is refused when the requisition is written.
- Opening stock: new setting `br.opening.location` (receiving location); the grid takes feet-inches and shows an error box when a request fails.
- Reports page: pool and grade filters come from the master data; the preview shows rails in feet-inches; quantity totals are dropped for mixed units. Dashboard pool card shows pool names.
- Open Left TBD pass (2026-12-24): schedule form can pick another person; stock-in has its own store list (`GET /br/stock-in/stores/`); notification text is dropped after `br.notify.body_retention_days` (180) by a nightly job; a mail held back by the daily cap is marked `held_by_cap` in the log; "Most used" links carry a 12-month range; map opens at `br.map.default_view` (`lon,lat,zoom`); January shows the year on the trend chart; a requisition issue locks the row before its replay check; tests added for the D-BR-048 decisions.
- Owner decisions for phases 0 to 8 applied (D-BR-048, 22 decisions): proposed stores take no stock; OTP session ends on sign-out; gang km `298/1` = km plus post; set-password mail points to "Forgot password"; the month's limit counts requisition issues and open documents; one In-Charge switch per receipt kind; keeper may raise a requisition for a requester with `br.req.raise_for` (requester is told); challan signers are the people who acted; consumption shows damage as its own column; DEN/Admin set report schedules for others (`br.reports.schedule_others`), lost-right schedules are switched off; the keeper's return check refuses a changed opening balance and open documents; ACTIVE and PILOTED stores owe a return; the setting `br.value.grade_factor` rules stock value; unknown sign-in names are counted and the dashboard cache is dropped on posting; map contacts out of scope are limited; places and stations can be hidden (`active`, migration `br_map.0002`); an unapproved item list is refused outside the demo seed. UPSTREAM-002 and 004 to 009 approved, see `docs/change-requests/UPSTREAM-BUNDLE.md`.
- Phase 8 closed (2026-12-24, tag `br-phase-8`): rail map data, self-hosted base map, map screen and editing. Audit: bugs in all four sub-phases fixed (`br-audit-phase-8.md`); review PASS WITH FIXES, S2, S3, S5, S6, S8 (part), N2, N7 fixed, S1 filed as UPSTREAM-009, S4 awaits the owner (`br-review-phase-8.md`).
- Phase 8 audit fixes: auto jurisdiction ranges never overlap hand-made ones; a demo re-import no longer undoes OSM or hand edits (edits set `source=MANUAL`); out-of-range platforms/speed give 400; the map labels follow the language, a place on a track can be clicked, the attribution stays visible, the MapLibre worker is in the build, the info panel shows address and details, a segment edit only overrides what was changed, ranges are saved first, the user list reads `?q=`; `fetch.sh` works on macOS.
- Removed the yellow "Demo: this is a demo environment" strip from the BR shell (the `demo_mode` flag stays; it still opens the SMS outbox in demo setups).
- 8.4 Map editing: edit station, track, line and place details, add a place by clicking the map, edit a line's jurisdiction km ranges (overlaps refused), attachments on map records; audited, event `br.map.edited`. Needs `br.map.edit`.
- 8.3 Rail map screen at `/br/map`: tracks by gauge and jurisdiction, stations with names by zoom, office markers, search, layer panel, info panel with the people responsible; `GET /br/map/config/` and `GET /br/map/offices/{id}/` (stock numbers only for offices in scope).
- 8.2 Self-hosted base map: `MapView` (MapLibre + PMTiles, plain background and a note when the file is missing), hand-written style, `deploy/br/maps/fetch.sh`, `deploy/br/nginx/maps.conf`; UPSTREAM-008 asks for the Nginx include hook; D-BR-047.
- 8.1 Rail map data: `Station`, `RailLine`, `TrackSegment`, `Jurisdiction`, `Place` (GeoJSON in jsonb), `import_demo_map` and `import_osm` (shortest path over the OSM ways, stations matched by code or name, unmatched reported), nearest-store jurisdiction ranges, `Section.line`, layers `/br/map/layers/*.geojson` (office numbers only in scope) and popup details, core attachments (D-BR-046).

## v0.2-monitoring (2026-12-23)
- Phase 7 closed (tags `br-phase-7`, `v0.2-monitoring`): dashboards. Review fixes: a rebuild never overwrites a real nightly state, the nightly job catches up missed days and survives one failing store, admin counts follow organization and audit permissions (failed sign-ins last 24 h, active users), the reorder card and top-used bars link to their report with the chosen store, accessible trend table, scroll on small screens.
- Phase 7 audit fixes: pending tasks show their names and link to the BR inbox, failed sign-ins count Keycloak login errors, the trend is exactly 12 months and shows a real zero, snapshots cover every store and count transfer returns as receipts, reorder counts use the unrestricted state, report links carry the chosen store, requesters see no broken page, Bangla digits and English names on the cards, `br_dash_backfill --rebuild`.
- 7.2 Dashboards UI: `/br/dashboard` (home) lays out the six role variants from `GET /br/dashboard/{type}/`: KPI tiles linked to their reports (`/br/reports?open=<code>`), service tiles and the late monthly-return banner for store roles, SVG trend, category donut and most-used bars, stores table, return status (by DEN for HQ), pending, reorder and dead stock cards, the "Showing data of" store picker. New `alerts` widget.
- 7.1 Dashboard KPI services: `DailySnapshot` and the 01:00 `br_dash.snapshot_nightly` job, `br_dash_backfill` command, scope-aware selectors (stock tiles come from the same `stock_view` as the reports), `GET /br/dashboard/{type}/?offices=` for the six types, D-BR-044.
- Phase 6 closed (tag `br-phase-6`): documents and reports. Audit and review fixes: gate pass QR, division code on the B.R.E/1730, CE and ADG mailed by default, a saved draft cannot post into a locked month, the due-date sweep cannot overwrite a submit, damage write-offs and a true running balance in the ledger reports, schedules report what really happened and never send an empty "attached" mail, no names on the public verification page, Excel text can no longer run as a formula, Bangla stage labels and digits.
- 6.6 Scheduled email reports: `ReportSchedule`, daily 07:00 dispatcher, per-recipient scope (the file is built as the recipient when the mail leaves), `/br/report-schedules/` (list, change, remove, mail now), schedule section on `/br/reports`, event `br.report.scheduled`.
- 6.5 Report catalogue: 21 more reports (direct in/out, purchase, transfer, return, damage, count, adjustment, issue and consumption, requisition, entitlement, ledgers); 27 in all.
- 6.4 Report catalogue and stock reports (current stock, overview, register, opening, reorder, dead stock) in PDF, Excel and Word; `/br/reports` page; D-BR-042.
- 6.3 Monthly return workflow: `MonthlyReturn`, daily job (draft, reminder, due-date flag), SK check, In-Charge submit with month lock and PDF+Excel mail, re-open through the approval engine, `/br/monthly` page, D-BR-041.
- 6.2 B.R.E/1730 monthly return generator: `build_return` from the core ledger, A4 landscape PDF and Excel, `GET /br/reports/bre1730/`.
- 6.1 Bangla challan and gate pass (PDF, QR, `bangla_number_words`), public verification page, D-BR-040.
- Demo seed step `demo_stock` (stock at Cumilla, Laksam, Feni). No BR role holds core transfer permissions (BR posts them as the system actor); DEN holds `br.settings.manage`; the SMS outbox needs whole-organisation reach outside demo mode; transfer detail selects are wide enough and the receive box suggests the accepted quantity (D-BR-039).
- `br_sync_roles` command (adds the permissions role templates give to existing roles; `--prune`, `--dry-run`). Transfers: core dispatch/receive closed to store staff, BR posts them as a system actor (D-BR-037); rejected or partly refused inspection returns the goods to the source; the inspection approver is AEN/SAEN from master settings and never the writer (D-BR-038). Header shows the role from `/br/me/scope/`.
- Phase 5 closed (tag `br-phase-5`): store-to-store transfer and purchase requisition. Audit and review fixes: a receipt is re-checked under lock at posting (two drafts cannot over-receive, a stopped PR stays stopped), `receive` is atomic again, a blank approved quantity means as asked and any written zero is zero.
- 5.3 Purchase requisition (backend and UI): drafts, approval chain `br.chain.pr` with the CE above the threshold, approvers can reduce quantities, stock in against a PR (open-PR picker, checked against the approved remainder, PARTLY_RECEIVED then CLOSED), DEN close or cancel (`br.pr.close`), notifications (D-BR-036).
- 5.2 Store-to-store transfer (UI): transfer page with workflow strip, finder, requests and active transfers, request form, order drawer (Bangla wording prefilled, carrier, inspection), detail page with timeline and the next step for the role; shortage link on a requisition opens the prefilled request; item and staff pickers (`transfer-items`, `transfer-people`).
- 5.1 Store-to-store transfer (backend): requests, spare-stock finder (scope, reorder level, distance), order by the post that covers both stores, dispatch with carrier, challan and gate pass (Store In-Charge release), inspection, receive, shortage write-off through the damage chain; role templates carry core's transfer permissions (D-BR-035).

## v0.1-store (2026-12-22)
- Phase 4 closed (tags `br-phase-4`, `v0.1-store`): one SSAE/WAY runs day to day. Review fixes: an AEN rejecting or sending back a damage report works (the release is posted as the writer), a count whose stock moved cannot be sent, a text quantity on requisition approval is a 400, a recovered receipt needs an issue that expects recovery, km and recovery quantities refuse NaN and negatives (D-BR-034).
- Phase 3 closed (tag `br-phase-3`): audit and review fixes: pool colours and names follow the mockup, editable item group and per-store reorder levels, paging errors are 400, opening stock: huge numbers and blank rows are row errors not 500s, rates and quantities in the template are exact, opening figures are read only by those who enter or approve them, item creation checks pool/unit/group codes, session papers (D-BR-026).
- Phase 2 closed (tag `br-phase-2`; `phase-2` is Smart Inventory's own tag and is not moved): audit and review fixes: OTP lock counts sign-in codes only and locks once, codes and links are not kept in outboxes outside demo mode, the dispatcher opens its own transaction (the real worker could not send), Bangla digits on the OTP and notification screens, Unlock code entry button, `br_otp_unlock` command (D-BR-022).
### Added
- 4.9 Phase 4 review: demo script steps 2-6 and the first test run log entry in MANUALS (no code change).
- 4.8 Current stock and approvals inbox: `/br/stock/` (six stock states, sanction scale, reorder flags, value, scope, Excel/PDF export), `/br/approvals/inbox/` and `/br/approvals/{id}/act/`, screens `/br/stock` and `/br/approvals`; D-BR-033.
- 4.7 Physical audit: `AuditSheet`, `AuditLine` (migration `br_store.0006`), `/br/audits/*` (start with a frozen snapshot, counts, submit up `br.chain.audit_adj`, one core adjustment equal to the differences on approval, Bangla count sheet PDF), permissions `br.audit.run` and `br.audit.approve`, screen `/br/audit`; D-BR-032.
- 4.6 Damage write-off and pool move: `BrDamage`, `PoolTransfer` (migration `br_store.0005`), `/br/damage/*` (blocks stock to DAMAGED at once, chain `br.chain.damage`, write-off on approval, release on reject), `/br/pool-moves/*` (out and in with one challan, In-Charge switch `POOL_MOVE`), permission `br.damage.approve`, `/br/returns` tabs Recovered, Damage, Pool move; D-BR-031.
- 4.5 Requisitions, partial issue and return of unused items: `BrReqInfo`, `BrReqIssue`, `BrReturn` (migration `br_store.0004`), `/br/requisitions/*` on core's requisition engine (approve with quantities, send back, reject, forward up, partial issue with challan numbers, ready, collection code `REQ_COLLECT`, return), BR roles get core's requisition permissions, `/br/requisitions` and `/br/returns` screens; D-BR-030.
- 4.4 Stock in variants: `BrReceiptInfo`, `SourceBatch`, `RecoveryLink` (migration `br_store.0003`), `/br/stock-in/*` and `POST /br/direct-out/{id}/close-recovery/`, six kinds (PR, project, contract, section rehab, recovered, direct), unit rate and value (`br.stock_in.rate_required`), papers through core files, Store In-Charge step, recovery badge on the issue and the daily `br.recovery.due` reminder (`br.recovery.remind_days`), `/br/in` screen, `br.stock_in.submitted` event; D-BR-029.
- 4.3 Direct stock out wizard (UI): `/br/out` with receiver, items with live stock and limit warning, work details, review and code box, end box with the challan number; `GET /br/direct-out/stores|lookup|stock`; Daily work menu entry; Playwright spec (not yet green).
- 4.2 Direct stock out (backend): `BrIssueInfo` and `ReceiverParty` (migration `br_store.0002`), `/br/direct-out/*` (draft, change, submit, otp, confirm, cancel), stock held by core reservations, Store In-Charge step by the store's switch, over-limit lines split into a child document that goes up the tier chain, OTP on the issuer and/or receiver, challan number from series `br.challan`, posting through core, new permission `br.issue.approve`, events `br.direct_out.ready` and `rejected`; D-BR-028.
- 4.1 Store settings: `br_store` models (OfficeEnforcement, IssueLimit, WorkType), `policy.py` (In-Charge and inspection per store, limits item over pool with tiers, chains), `/br/store-settings/*`, the `/br/settings/store` screen, work types and the Cumilla limit in the seed; opening stock follows the store's own In-Charge switch; D-BR-027.
- 3.4 Opening stock per SSAE/WAY: sessions and lines, entry grid and Excel template/import with row errors, BR approver resolvers (`office_in_charge`, `sub_division`, `division`, `zone`) registered with core's approval engine, approval that posts one core opening document and locks the store's opening stock; `/br/opening` screen; D-BR-025.
- 3.3 Item master screen: `/br/items` with KPI cards, filters, pool chips and the item drawer (BR attributes, allowed pools, sanction scale per store, reorder levels, specification, papers); `GET /br/items/`, `POST /br/items/`, `GET /br/items/similar/` with the merge warning.
- 3.2 Item clean-up: normaliser for the pilot list (526 rows to 335 items), draft batches with groups, flags and raw spellings, review screen `/br/items/cleanup`, approval that creates items with allowed pools, mapping sheet export, `item_cleanup` and `export_clean_items` commands, seed step `items_clean`; D-BR-024.
- 3.1 BR item attributes: `br_items` profile, office settings, reorder levels and crossing state (migration 0001); BR pools, grades and units seeded through core; item profile / office-settings / reorder-levels API; below-reorder event once per crossing; D-BR-023.
- 2.4 Notification screens: matrix, wording editor with live preview and SMS counter, delivery log with detail and resend, BR bell drawer (BR inbox + core count); `sms_provider` in the matrix response (2026-12-21)
- 2.3 Notification catalogue (32 events), matrix, bn/en wording, delivery log with resend, inbox and bell count (backend): `emit()`, recipient kinds by post and scope, dispatcher with retry, `br.user.created` emitted from HRM, bus bridge for `br.otp.locked` and `br.email.cap_reached`, `BR_ADMIN_COPY_EMAIL`; migration `br_comms.0003`; D-BR-020 (2026-12-21)
- 2.2 OTP service and login gate: codes by e-mail or SMS (`br.otp.channel`, `user_choice` from the employee record), limits, lock after 3 failed challenges with admin unlock, gate in the authentication class (403 `otp_required`), set-password by code, OTP notifier, code step in the BR shell, `/br/otp-preference`; demo users get `@pway.example` e-mails; migration `br_comms.0002`; D-BR-019, UPSTREAM-002 (2026-12-21)
- 2.1 E-mail and SMS adapters: `EMAIL_MODE=mailpit|gmail` with daily cap guard and next-day queue, SMS adapters (mock + BulkSMSBD/MiM SMS/SendMySMS stubs), Bangla segment counter, `SmsOutbox` and `EmailOutbox` tables (migration `br_comms.0001`), `/br/dev/sms-outbox` page and API, `make mail-test`, Keycloak SMTP notes (2026-12-21)
- 1.7 Phase 1 review (`br-0.2-org`): scope regression matrix `test_scope_matrix.py` (14 roles x all phase-1 endpoints), phase 1 evidence report, MANUALS TC-SCOPE and ORG results (2026-12-21)
- 1.6 Users and roles screens: `/br/users` (user list with filters, user form, role editor with SSAE/WAY scope tree and permission matrix), `/br/gangs`; employee list returns roles and `role_type` / `login` filters (2026-12-21)
- 1.5 Organogram screen `/br/org` (layout, zoom/pan, zone filter, legend, print export), office drawer with roles and holders, office form, assign user; tree gets level colours and holder counts; demo password is now `Demo@12345` (Keycloak policy wants 10 characters) (2026-12-21)
- 1.4 Mini HRM: designations, employees, sections, gangs (migration `0004`), `create_login` via the Keycloak adapter with a set-password notifier hook, `import_employees`, `br.hrm.manage_own`, demo seed (14 designations, Cumilla gangs 74-77, 11 demo users with `Demo@12345`) (2026-12-21)
- 0.1 Forked Smart Inventory `v1.1.5`: SI docs moved to `docs/upstream/`, BR pack laid over, nine empty `br_*` apps mounted at `/api/v1/br/`, empty `br-*` frontend folders, `deploy/br/br.mk` (`seed-br`, `seed-br-reset`, `sync-upstream-docs`), `.gitattributes` merge driver (2026-12-21)
- 1.3 Office roles and scope: role templates and profiles, 205 seeded roles, scope on core roles (D-BR-017), office and role API, `/br/me/scope/`, scope selectors (2026-12-21)
- 1.2 Organogram seed: 83 offices (49 SSAE/WAY with warehouses), `import_offices` command, DEN keys without a number (`DEN-LMH`) (2026-12-21)
- 1.1 Offices: `OfficeLevel`/`Office` mirrored to core org units and warehouses, create/update/move/deactivate/reactivate services, office tree selectors, `levels` seed step (2026-12-21)
- 0.4 `seed_br_demo` framework: `@br_seed` steps, idempotent `ctx.get_or_create`, `--only`, `--reset` (demo mode only, deletes only recorded rows), `br_org_seedrecord` table, `make seed-br-reset` (2026-12-21)
- 0.3 `br_setup` command: BR organisation, terminology, module switches, default theme, 41 BR setting keys and 31 permission codes with bn/en labels (2026-12-21)
- 0.2 BR government theme and app shell: `br-gov` tokens and Ant Design theme, Hind Siliguri bundled locally, `BrShell` with government strip / header / flag stripe / sidebar, menu registry (Dashboard, Help), A-/A/A+ text size, `formatNumber` and `formatTaka`, `DemoBar`, `GET /api/v1/br/config/`, BR Keycloak login theme. `BrShell` is mounted through the SI edition hooks (UPSTREAM-001 / SI CR-107) (2026-12-21)
- Requirements, mockup (web + mobile), workplan and prompt pack (2026-12-17)
### Changed
### Fixed
