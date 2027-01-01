# Module: BR forms, monthly return and reports

Backend app: `backend/apps/br_reports/` · Frontend: `frontend/src/features/br-reports/` · Built in: Phase 6 · Status: see TODO.md

## Purpose
Produces BR's printed forms: the Bangla government **challan**, the **gate pass** and the **B.R.E/1730** monthly return (Consumable/Petty/Stores — Building/P-Way/Signal/Bridge). It runs the monthly-return workflow: auto draft, reminders, submit, lock, auto-send, "not submitted" flag and re-open. It also registers the 20+ reports in core's report engine and lets users schedule email reports.

## Users and permissions
| Permission / role | Can |
|---|---|
| `br.reports.view` | all roles (scoped) |
| `br.return.check` | SK |
| `br.return.submit` | SSAE |
| `br.return.reopen_approve` | DEN |
| `br.reports.schedule` | monitoring roles, Admin |
| `br.reports.schedule_others` | DEN, Admin (sets a schedule for a named person; D-BR-048 (13)) |

## Entities
MonthlyReturn, ReturnVersion (14.4), Schedule, PaperPrint. The files of a version lie in core's file storage. Full columns: `docs/DATABASE.md`.

## Workflow
```mermaid
stateDiagram-v2
  [*] --> DRAFT: Celery beat, day br.return.draft_day 06:00
  DRAFT --> CHECKED: SK
  CHECKED --> SUBMITTED: SSAE
  SUBMITTED --> LOCKED: immediately; PDF+XLSX kept as a version and mailed to the levels of br.return.recipients
  DRAFT --> NOT_SUBMITTED: due date passed (still sent, flagged)
  LOCKED --> REOPEN_REQUESTED: SSAE
  REOPEN_REQUESTED --> REOPENED: DEN approves
  REOPENED --> SUBMITTED
```

## Business rules
1. B.R.E/1730 layout follows `docs/mockup/theme.html` (monthly return), see "The form" below: five categories in one PDF, each on a new page with its own page and serial numbers.
2. Closing = opening + receipts − issues for every row. A test checks this against the core ledger for the month.
3. Locked months reject back-dated postings for that office (core period lock hook or BR validator).
4. Recipients = the people the notification matrix names (AEN/SAEN, DEN, CE, ADG) whose level is in `br.return.recipients`.
5. Challan: government header, office line "উর্ধ্বতন উপ-সহকারী প্রকৌশলী/পথ এর কার্যালয়, বাংলাদেশ রেলওয়ে, <place>", number and date, recipient, title, table (SL, description + code + pool, type/grade, quantity in figures and Bangla words, remarks), signatures (receiver / representative with name and designation / supplier with name and designation), and a QR code with a verification URL.
6. Every report is scope-filtered and exports to PDF (WeasyPrint with bundled Bangla font), Excel and Word.

## Screens
| Screen | Route | Mockup | API used |
|---|---|---|---|
| Monthly return (SSAE view: stepper, due card, recipients, pool tabs, paper preview) | /br/monthly | theme.html#monthly | /br/monthly-returns/ |
| Monthly returns (monitoring list) | /br/monthly | theme.html#monthly (DEN) | same |
| Challan / gate pass preview | /br/docs/{type}/{id}/challan | theme.html#challan | …/challan.pdf |
| Report catalogue + filters + schedules | /br/reports | theme.html#reports | /br/reports/catalogue/ |

## Settings (core settings registry)
| Key | Default | Meaning |
|---|---|---|
| `br.jobs.return_hour` | 6 | Dhaka hour the monthly return job runs (beat wakes it hourly) |
| `br.jobs.report_hour` | 7 | Dhaka hour scheduled reports are sent |
| `br.return.draft_day` | 1 |  |
| `br.return.due_day` | 20 | day of next month |
| `br.return.reminder_days_before` | 5 |  |
| `br.chain.return_reopen` | `division` | who approves a re-open (the DEN) |
| `br.return.send_not_submitted` | true | after the due day the draft is mailed, flagged |
| `br.return.recipients` | all four levels | which levels get the submitted return (defined in br_org) |

## Events (notification catalogue)
| Event code | Default recipients |
|---|---|
| `br.return.drafted` | SK, SSAE |
| `br.return.reminder` | SK, SSAE |
| `br.return.submitted` | scope monitoring roles (email with PDF+XLSX) |
| `br.return.not_submitted` | SSAE, AEN/SAEN, DEN |
| `br.return.reopen_requested` | DEN |
| `br.report.scheduled` | the schedule's owner (email with the report) |

## Challan, gate pass and receipt (6.1, rebuilt in 14.2)
- **Data:** `challan.py` builds one dict per paper (`challan_for_issue`, `challan_for_req_issue`, `challan_for_transfer`, `challan_for_receipt`). `papers.py` checks that the person may see it and registers the core print templates.
- **Layout:** `docs/mockup/theme.html` (`challan`): government line, office, place, number, date, receiver, a table with serial, item, condition, quantity in figures and words, and the remarks joined over all rows; then receiver, representative and supplier. The supplier is the SSAE whose code let the items go, with their stored signature; the representative is the carrier of a transfer, else an empty line. Long papers repeat the table heading, show the number on each page and never leave the signatures alone on the last page.
- **Remarks:** the work of the stock out or requisition; for a transfer the order sentence and the officers who ordered it.
- **Gate pass:** the number of its challan, unless the Admin gave the gate passes of the store a number of their own.
- **Original and copy:** `services_papers.printed` keeps one `PaperPrint` per paper. The first print by the Store Keeper or SSAE of the store that wrote the paper is the original. Every other print, also by another office, says "অনুলিপি" with the time in Dhaka. A reversed paper prints "বাতিল" on every page.
- **QR code:** a random key in `PaperPrint`, no id and no number. `br.challan.qr` turns it off. The public page (`public_page.py`, Bangla and English) shows only what `services_papers.public_facts` lets out: number, date, store, number of lines, state. Codes printed before 14.2 (`<number>.<12 hex>`) still open.
- **Words:** `numwords.py`. **Units:** `br_items.selectors.unit_bn`, in Bangla on every BR paper.
- `tests/data/challan-page.png` is the picture a print is compared with. After a wanted change of layout look at the new page, then store it.

## Built in 6.2 (B.R.E/1730)
`bre1730.py::build_return(office, year, month)` reads only the core ledger (`inventory.selectors.store_ledger`), by the day each movement counts on (`counts_on`, 13.5). Opening = `balances_on` the last day before the month; entries = the month's movements grouped by document, an increase is a receipt and a decrease an issue. Stock in transit and plain status changes are left out, so a transfer is an issue at the sender when it is dispatched and a receipt at the receiver when it arrives. Receipt reference, whom and work come from `BrReceiptInfo`, `BrIssueInfo`, the requisition issue, `TransferOrderInfo` and `PoolTransfer`; voucher is the challan number. Closing = opening + receipts - issues and equals the ledger. The drawing was rebuilt in 14.3.

## The form (rebuilt in 14.3)
- `bre_render.py`: `lines(row, number)` gives the 13 printed cells of each line. The PDF and the Excel both print these, so they cannot differ.
- **PDF:** A4 landscape with emblem (`assets/br-logo.png`, a copy of `frontend/public/br/br-logo.png`), period, category, B.R.E/1730, district, section and memo number. Each category is drawn as a document of its own and the pages are joined, so "পৃষ্ঠা ১/৭" counts within the category. A category with nothing in it says so. The signatures (keeper, SSAE, AEN/SAEN) are on the last page only.
- **Columns:** serial, item, condition, sanction scale, opening, receipts (voucher and source, quantity), total, issues (challan and receiver, work, quantity), closing, remarks. One line for each paper of an item. A late entry has its remark in the last column.
- **Sanction scale:** the store's own value of the item, else the item's, else `br.sanction.new`, `.sh` or `.us` by condition. Printed only.
- **Excel:** the same columns, one sheet per category.
- **Page:** the tabs of `/br/monthly` show the paper of one category (`?pool=`); the buttons PDF and Excel give the whole return.
- **Proof:** `services_balance.problems(office)` compares each closing with the ledger and with the next opening. `make return-check` runs it for every store and month.
- **Time:** all 526 item lines with the movement of the mockup in 15 to 20 s; a month in which every item moves several times about 45 s. `core/common/fonts.py::pdf_font_faces` keeps the fonts unpacked.
- `tests/data/bre-page.png` is the picture a print is compared with. After a wanted change of layout look at the new page, then store it.

## Built in 6.3 (monthly return workflow)
`models.MonthlyReturn` (one per store and month), `services.py` (`draft_all`, `remind_all`, `sweep_due`, `check`, `submit`, `remind`, `request_reopen`, `answer`), `lock.py` (the month lock), `tasks.py` (beat `br_reports.monthly_return_daily`, 06:00 Dhaka), `views_return.py`, UI `features/br-reports/MonthlyReturnPage.tsx` at `/br/monthly`.
- Papers of that month that still wait are shown and do not hold up the return (14.4, see below).
- The draft of last month is made on or after `br.return.draft_day`; the due date is `br.return.due_day` of the following month. DRAFT, NOT_SUBMITTED and REOPENED are checked by the Store Keeper (refused if a closing balance is below nothing), CHECKED is submitted by the Store In-Charge.
- Submit always locks the month and emits `br.return.submitted`. The mail carries the PDF and Excel: br_comms asks `register_attachments("br_reports.return", services.papers)` for them when the mail is sent, and gets the kept files of that submit (14.4). `sent_to` records who was mailed.
- The page and the paper name who checked and who sent the return by their Bangla name (14.2); after a re-open both are empty until the step is done again.
- Submit also gives the return its memo number (`memo_no`, 14.1), printed on the PDF and in the Excel. When the month is re-opened that number is cancelled in the memo register, and the next submit takes a new one. A live store without a memo number cannot submit (`no_memo_number`). See `memo_numbers.md`.
- A return not submitted by the due date becomes NOT_SUBMITTED and, with `br.return.send_not_submitted`, the draft is mailed flagged (`br.return.not_submitted`). It can still be checked and submitted, flagged late.
- The lock: `lock.on_posted` (a core posted hook) refuses any posting that counts in a locked month of the store. A late paper of a submitted month counts on the day it is posted instead, with a remark (`br_store/services_dates.py`, 13.5); only when that month is submitted too is it refused.
- Re-open: the In-Charge asks with a reason; the core engine routes it through `br.chain.return_reopen` (default the DEN); approval makes it REOPENED and lifts the lock, refusal keeps it locked.

## Versions, receivers and jobs (14.4)
- **Versions:** every submit writes a `ReturnVersion` (`services_versions.create`): number, signers, memo number, receivers. The PDF and the Excel are made once and stored (`keep`): by the worker right after the submit, else by the first mail or person that needs them, else every hour (`br_reports.keep_return_files`), and at the latest when the DEN opens the month again (`close`), before any figure can change. `GET …/file/?version=n` gives them; without a number a submitted month gives its newest version. The tabs on the page are drawn from the ledger.
- **Re-open and send again:** both versions stay, each with its own memo number and the reason of the re-opening. A mail of the first submit that leaves late carries the first files.
- **Receivers:** `br.return.recipients` takes whole levels out (`services.left_out`): they get no message and no mail of a submitted return. Of a return that is not in they still get the message in the app, not the draft by mail.
- **Papers that wait:** `selectors.waiting_papers` lists issues and receipts with a real date in the month, or before it, that wait for an approval or the hand-over, with a link for whoever can go on with them. They do not block. After the submit they count in the month they are posted, with the remark of a late entry (13.5).
- **Jobs:** `draft_all` also makes the drafts of older months that were missed, from the first return of the store or the month it went live. The daily job counts as done only when it ended well; after a failure the next hour tries again. Running it twice, also at the same moment, changes nothing and reminds nobody twice.

## Built in 6.4 (report catalogue, stock group)
`catalogue.py` (registry: code, group, names, filters, formats, permission, `run`), `reports_stock.py` (six reports, each returns one `Table`), `export.py` (PDF, Excel, Word from that one table), `services_catalogue.py`, views `ReportCatalogueView` and `ReportRunView`, UI `features/br-reports/ReportsPage.tsx` at `/br/reports` (grouped cards, filters bar, preview drawer, downloads). Every report starts from `selectors_stock.stores_in_reach` (`br.stock.view`), so another office's figures never show. The register puts a recovered receipt under "return to store", transfers under "in/out other", disposals under "damage", and its current column equals the stock view. Dead stock uses `br.dead_stock.months`. The Word file is written by hand (D-BR-042). The transaction, return and approval groups arrive in 6.5.

Dead stock: idle time runs from the last posted issue or transfer out; a line that never left is as old as its first entry (D-BR-075). Stock overview: a row with `subtotal: True` closes each division and zone in the user's scope (D-BR-076). B.R.E/1730: a document reversed in its own month is not printed, nor is its reversal (D-BR-077). Stock register: a pool or grade move has its own in and out columns (D-BR-079).

## Built in 6.5 (the other report groups)
`ledger.py` turns the core ledger into lines (one per document, item, pool and grade, with the BR paper behind it and a category: opening, purchase, direct in, recovered, direct out, requisition issue, transfer in/out, damage, audit, adjustment, pool move, other). `reports_tx.py` registers 21 more reports on those lines or on the BR records (requisitions, transfers, damage, count sheets, recovery). Together with 6.4 the catalogue holds the 27 reports of REQUIREMENTS §8; a test checks the list. The ledger summary's closing equals the stock view; the stock ledger ends on the on-hand balance.

Groups on the page (D-BR-105): stock, transactions, issues and requisitions, ledger and consumption, BR prescribed forms (the monthly return opens its own page).

## Open points
- Gate pass format: no sample yet (Q4).

## Built in 6.6 (scheduled e-mail reports)
`ReportSchedule` (owner, report code, format, DAILY / WEEKLY / MONTHLY with weekday or day 1–28, filters, active, last sent), `services_schedule.py`, views `views_schedule.py` at `/br/report-schedules/`, beat job `br_reports.dispatch_scheduled` at 07:00 Dhaka, event `br.report.scheduled` (recipient kind `SUBJECT`, e-mail), and the "Reports by e-mail" section of `/br/reports` (`ScheduleSection.tsx`, shown with `br.reports.schedule`). The dispatcher queues one mail per due schedule; the attachment is built when the mail leaves (`papers`, registered with `register_attachments`) by running the catalogued report **as the recipient**, so the copy holds only the offices that person may see. A person who lost the right or was deactivated gets nothing and the schedule shows LOST_RIGHT. Running twice in a day mails once.
