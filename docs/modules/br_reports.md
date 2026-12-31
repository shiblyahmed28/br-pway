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
MonthlyReturn, Schedule. Generated files use core files. Full columns: `docs/DATABASE.md`.

## Workflow
```mermaid
stateDiagram-v2
  [*] --> DRAFT: Celery beat, day br.return.draft_day 06:00
  DRAFT --> CHECKED: SK
  CHECKED --> SUBMITTED: SSAE
  SUBMITTED --> LOCKED: immediately; PDF+XLSX sent to scope roles
  DRAFT --> NOT_SUBMITTED: due date passed (still sent, flagged)
  LOCKED --> REOPEN_REQUESTED: SSAE
  REOPEN_REQUESTED --> REOPENED: DEN approves
  REOPENED --> SUBMITTED
```

## Business rules
1. B.R.E/1730 layout follows `docs/mockup/theme.html#monthly` and the original Excel. Header: District (division code of the office), "RETURN FOR dd/mm/yyyy TO dd/mm/yyyy", B.R.E/1730, SECTION- SSAE/WAY/<code>. There is one section per pool, each with its own page numbering. Rows are item × grade with the columns SL, Details of Stores, Categories (grade), Sanction scale, Opening, Receipts (reference / from whom / for what work / voucher + qty, several lines), Total, Issues (reference / to whom / to what work / voucher + qty, several lines), Closing, Remarks.
2. Closing = opening + receipts − issues for every row. A test checks this against the core ledger for the month.
3. Locked months reject back-dated postings for that office (core period lock hook or BR validator).
4. Recipients = every user whose role scope contains the office and whose role type is Monitoring, plus the office's SSAE and SK.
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
| `br.return.send_not_submitted` | true |  |

## Events (notification catalogue)
| Event code | Default recipients |
|---|---|
| `br.return.drafted` | SK, SSAE |
| `br.return.reminder` | SK, SSAE |
| `br.return.submitted` | scope monitoring roles (email with PDF+XLSX) |
| `br.return.not_submitted` | SSAE, AEN/SAEN, DEN |
| `br.return.reopen_requested` | DEN |
| `br.report.scheduled` | the schedule's owner (email with the report) |

## Built in 6.1 (challan and gate pass)
`numwords.py` (`bangla_number_words`, feet-inches), `challan.py` (data of an issue or a transfer, HTML, WeasyPrint PDF, QR through `segno`, keyed verification code), thin views and `urls.py`. The code is `<challan no>.<12 hex of an HMAC of the number>`: nothing is stored. The three signature blocks are the receiver, the Store Keeper (Computer Operator) and the Store In-Charge of the office (gate pass: the receiver store's keeper, the carrier, the source In-Charge). The core print-template registration is not done (TBD in TODO.md); the papers are served by BR routes.

The papers are built by `papers.py` (`issue_data`, `transfer_data`). Besides `/br/docs/...` they are served by core's print route `GET /api/v1/documents/{issue|transfer}/{id}/print/{challan|gate-pass}/` (registered through `core.files.printing`, CR-108); the access rule is the same, so another office gets 404.

## Built in 6.2 (B.R.E/1730)
`bre1730.py::build_return(office, year, month)` reads only the core ledger (`inventory.selectors.store_ledger`), by the day each movement counts on (`counts_on`, 13.5). Opening = `balances_on` the last day before the month; entries = the month's movements grouped by document, an increase is a receipt and a decrease an issue. Stock in transit and plain status changes are left out, so a transfer is an issue at the sender when it is dispatched and a receipt at the receiver when it arrives. Receipt reference, whom and work come from `BrReceiptInfo`, `BrIssueInfo`, the requisition issue, `TransferOrderInfo` and `PoolTransfer`; voucher is the challan number. Closing = opening + receipts - issues and equals the ledger. `bre_render.py` makes the A4 landscape PDF (sections per pool, repeating header, signature block, verification code) and the Excel (one sheet per pool, merged item columns). Samples: the first build's screenshots.

## Built in 6.3 (monthly return workflow)
`models.MonthlyReturn` (one per store and month), `services.py` (`draft_all`, `remind_all`, `sweep_due`, `check`, `submit`, `remind`, `request_reopen`, `answer`), `lock.py` (the month lock), `tasks.py` (beat `br_reports.monthly_return_daily`, 06:00 Dhaka), `views_return.py`, UI `features/br-reports/MonthlyReturnPage.tsx` at `/br/monthly`.
- The check is refused while a paper of that month or before still waits: an issue written, or a receipt received, by its last day. Papers of later months do not hold it up (D-BR-101).
- The draft of last month is made on or after `br.return.draft_day`; the due date is `br.return.due_day` of the following month. DRAFT, NOT_SUBMITTED and REOPENED are checked by the Store Keeper (refused if a closing balance is below nothing), CHECKED is submitted by the Store In-Charge.
- Submit always locks the month and emits `br.return.submitted`. The mail carries the PDF and Excel: br_comms asks `register_attachments("br_reports.return", services.papers)` for them when the mail is sent, so nothing big is stored. `sent_to` records who was mailed.
- Submit also gives the return its memo number (`memo_no`, 14.1), printed on the PDF and in the Excel. When the month is re-opened that number is cancelled in the memo register, and the next submit takes a new one. A live store without a memo number cannot submit (`no_memo_number`). See `memo_numbers.md`.
- A return not submitted by the due date becomes NOT_SUBMITTED and, with `br.return.send_not_submitted`, the draft is mailed flagged (`br.return.not_submitted`). It can still be checked and submitted, flagged late.
- The lock: `lock.on_posted` (a core posted hook) refuses any posting that counts in a locked month of the store. A late paper of a submitted month counts on the day it is posted instead, with a remark (`br_store/services_dates.py`, 13.5); only when that month is submitted too is it refused.
- Re-open: the In-Charge asks with a reason; the core engine routes it through `br.chain.return_reopen` (default the DEN); approval makes it REOPENED and lifts the lock, refusal keeps it locked.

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
