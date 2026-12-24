# Browser walk, 24 Dec 2026 (local stack, Chrome, demo users)

Sign-in with real Keycloak plus the e-mailed code (read from local Mailpit) worked for `br.admin`, `sk.cml`, `ssae.cml` and `den1.ctg`.

| # | Flow | Result | Screenshot |
|---|---|---|---|
| 1 | Admin: organogram, item master, notification matrix, delivery log, store settings load | PASS | `screens/org-chart.jpg`, `item-master.jpg`, `notify-matrix.jpg`, `delivery-log.jpg`, `store-settings.jpg` |
| 2 | Keeper (`sk.cml`): dashboard, then Direct stock out (gang 74, Abdul Karim, 5 of PW-FAST-00003, routine maintenance, OTP from Mailpit) gives challan CH-2026-000002; current stock fell 40 to 35 | PASS | `keeper-dashboard.jpg`, `direct-out-challan.jpg` |
| 3 | Keeper marks the Cumilla 2026-11 return checked; In-Charge (`ssae.cml`) submits it (month locks, mail recipients listed) | PASS | `monthly-return-locked.jpg` |
| 4 | In-Charge asks to re-open (reason); DEN (`den1.ctg`) sees it in Approvals and on the page, approves with the new in-page button; return goes back to Draft | PASS | `monthly-return-reopened.jpg` |
| 5 | DEN dashboard: six stores, "Last 6 months" column draws | PASS (lines are flat) | `den-dashboard-stores.jpg` |

## Findings
- Demo items carry no prices, so every stock value and every sparkline is 0. The seed needs unit prices for a meaningful demo (data gap, not a code bug).
- Gang 76 (Cumilla - Mainamati) has no members in the demo data, so the person list is empty for it; gang 74 works.
- The first click on "Ask to re-open" only focused the button on one try; the second opened the box (not reproduced, watch for it).
- The monthly list ignores a `?status=` address parameter (filters work from the page controls).

## Round 2
| # | Flow | Result | Screenshot |
|---|---|---|---|
| 6 | Keeper: Stock In, direct stock in, 10 of PW-FAST-00003 at 25 (value 250, total 250); sent for the In-Charge's approval; In-Charge approves in Approvals; dashboard value becomes BDT 250 with a category donut | PASS | `approvals-stock-in.jpg`, `incharge-dashboard-after-stock-in.jpg` |
| 7 | Store-to-Store Transfer and Returns pages load with their steps and tabs | PASS | `transfer-page.jpg`, `returns-page.jpg` |
| 8 | Physical audit: start a count, enter a counted quantity and a reason, save, send for approval | PASS when the keeper starts it; FAIL when the In-Charge starts it (see findings) | `audit-count.jpg`, `audit-send-error.jpg` |
| 9 | Reports page, filters and the four download formats are offered | PASS | `reports-page.jpg` |
| 10 | Keeper opening `/br/map` is refused with "not allowed" (role has no map view) | PASS (scope works) | n/a |

## More findings
- **Audit by the In-Charge:** a count started by the In-Charge cannot be sent: "Step 1 has too few people who may approve this document", because the author is excluded and the chain's first step is the In-Charge. The same count, started by the keeper, is accepted. The message should say who can send it, or the author rule should not leave the chain empty (needs a decision).
- **Requisitions:** there is no web screen to raise a requisition; they come from the mobile app (Phase 9), so that cycle is not testable in the browser yet.
- **Approvals row:** a stock-in approval shows "Stock in CML" as both number and details; it should show the document number and a summary.
- **New event cells:** a database upgraded in place gets the `br.audit.submitted` matrix cells only after `make migrate` (post_migrate seeding), as DEPLOY.md already says; I seeded the live DB by hand.
- **Second count:** starting a second count while one waits for approval did nothing visible.

## Round 3
| # | Flow | Result | Screenshot |
|---|---|---|---|
| 11 | Admin: users and roles list (11 users, lock / send link / unlock actions) | PASS | `screens/users-roles.jpg` |
| 12 | Admin: item clean-up screen loads (the upload itself is covered by backend tests; no file was uploaded) | PASS (page only) | n/a |
| 13 | Admin: rail map in a real WebGL browser, no console errors; office popup (stock value, below reorder, monthly return) and track popup (gauge, stations, responsible offices) | PASS | `map-overview.jpg`, `map-office-popup.jpg`, `map-track-popup.jpg` |
| 14 | Admin: report preview drawer (Current stock, 27 rows) | PASS | `report-preview.jpg` |
| 15 | Admin: organogram office drawer with roles and vacancies | PASS | `org-office-drawer.jpg` |
| 16 | AEN (`aen.cml`): dashboard (2 stores, value 250) and Approvals | PASS | `aen-dashboard.jpg` |
| 17 | HQ (`adg.infra`): dashboard over 49 stores, value by zone and division, return status by DEN | PASS | `hq-dashboard.jpg`, `hq-returns-by-den.jpg` |

Not done on purpose: downloading report files (a download needs the owner's go-ahead) and uploading a clean-up file.

## Findings (round 3)
- Map: the Layers panel and the search box sit on top of the "no base map installed" notice, hiding its text. Cosmetic, fix in `br-map`.
- Report preview drawer is narrow: item names wrap one syllable per line. Widen the drawer or fix the column widths.
- Map base: the plain background notice shows because `bangladesh.pmtiles` is not installed, as expected (`fetch.sh` is still a human step).

## Fixes after the walk (batch 11)
- Finding "Approvals row": a stock-in approval now shows the paper number, source, line count and total, and the title carries the date (test in `test_stock_in.py`).
- Finding "map layout": the "no base map installed" notice floats at the bottom right, clear of the layers panel and the search box.
- Finding "preview drawer": the drawer is 1100 px wide, the table scrolls sideways, and code and number cells do not wrap.
- Finding "second count": not a bug. The app answers with an error toast ("an audit of this store and category is already open"); the screenshot was taken after the toast faded.
- Finding "audit sent by the In-Charge": open, needs the owner's decision (options in the chat reply and TODO.md).

## Download test and last fixes (batch 12)
- Downloads: the browser saved `current_stock.pdf` (2 pages, 32 KB). The server also answered 200 for `xlsx` (7 KB) and `docx` (3 KB) in the same browser session, but Chrome did not write those two files to disk (it stops repeated automatic downloads). To check them anyway I built all three files in the backend and opened them:
  - Excel: one sheet "Current stock", Bangla title and headers, 27 data rows, 13 columns.
  - Word: valid package with footer part and rels, repeating head row, "page n / m" footer field, 29 table rows (27 data, head, total).
  - PDF: 2 pages.
- Found and fixed: the reports page called the HR employee list for people without the right to schedule for others, giving a red "You do not have permission" toast for HQ roles (ADG). It now asks only when the person has `br.reports.schedule_others` (test added).
- Confirmed by eye after the rebuild: wide report preview (`screens/report-preview-wide.jpg`) and the map notice at the bottom right (`screens/map-notice-fixed.jpg`).

## Walk 4 (after the core merge, Chrome, local stack)

Signed in with the real Keycloak login and the e-mailed code as `ssae.cml` and `br.admin`.

| Check | Result | Screenshot |
|---|---|---|
| Public `/br/set-password` (nobody signed in); a made-up e-mail gets the code step, no hint whether the person exists | PASS | (seen in session) |
| Transfer detail, "Print challan": `GET /api/v1/br/docs/transfer/<id>/challan.pdf` answered 200, 169 KB (nginx log) | PASS | |
| Current stock (six states, sanction, reorder, value) | PASS | `screens/walk4-current-stock.jpg` |
| Physical audit list and start form | PASS | `walk4-physical-audit.jpg` |
| Opening stock grid (344 items, three grades, unit rate) | PASS | `walk4-opening-stock.jpg` |
| Requisitions (tabs, empty list), Returns (four tabs), Purchase requisition list | PASS | `walk4-requisitions.jpg`, `walk4-returns.jpg`, `walk4-purchase-requisition.jpg` |
| Reports page (five groups, four formats) | PASS | `walk4-reports.jpg` |
| Rail map after batch 14: three DEN offices at Dhaka now sit side by side, the legend names every office symbol, "Fit Bangladesh" button | PASS | `walk4-map-fan-out-legend-fit.jpg` |
| Organogram, Item master, Users and roles, Store settings (per-office override row), Notification matrix, Message wording preview, Item clean-up (empty state) | PASS (they load and show data) | `walk4-*.jpg` |
| A store In-Charge opening `/br/map` | refused with "not allowed" (by design) | |

Not done in this walk: the 360 px layout (the window resize tool did not change the viewport), the clean-up upload and the Excel upload of opening stock (they need a file picker), and the long manual runs (ORG-5, ORG-11 to 21, COMMS rows), which compare printed forms with paper and need a person.
