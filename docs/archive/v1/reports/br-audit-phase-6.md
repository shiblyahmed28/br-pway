# BR audit: phase 6 (documents and reports), 2026-12-23

Six `subphase-auditor` runs, one per prompt. Verdict before fixes: **BUGS** in all six; after the fixes below: **CLEAN for bugs**, with the gaps that remain logged in TODO.md "Left TBD (audit 6, 2026-12-23)".

| Prompt | Verdict | Bugs found | Fixed in this audit (regression test) |
|---|---|---|---|
| 6.1 Challan, gate pass | BUGS | The QR of a gate pass led to 404; `/docs/transfer/<id>/<anything>.pdf` gave the challan | `lookup()` resolves the gate pass number; an unknown paper is 404 (`test_the_qr_of_a_gate_pass_opens_its_verification_page_and_an_odd_paper_is_not_found`) |
| 6.2 B.R.E/1730 | BUGS | "District" printed the sub-division, not the division code | `division_code()` walks up to the DIV office (`test_the_district_of_the_header_is_the_division_code_not_the_sub_division`) |
| 6.3 Monthly return | BUGS | CE and ADG never mailed by default; a draft saved before the lock posted into the locked month; a re-open request locked a month with the lock switch off | matrix and event default recipients; `_post` re-checks the lock; `locked_months` needs `locked_at` (`test_the_ce_and_the_adg_are_mailed…`, `test_a_draft_saved_before_the_lock_cannot_post_into_the_locked_month`, `test_a_reopen_request_does_not_lock_a_month_when_locking_is_off`) |
| 6.4 Stock reports | BUGS | Dates showed `NaN` in the preview; Latin digits in the note, store count and page counter; API.md named `format` instead of `fmt` | `cell()` handles dates, totals row shown (vitest); `export.render` turns note and header to Bangla digits, `counter(page, bengali)` (`test_the_note_and_the_store_count…`); API.md |
| 6.5 Other reports | BUGS | Write-offs missed the Damage column (ledger summary and the 6.4 register); the stock ledger's running balance was the balance of one core row; the transfer report ignored pool and grade; ft-in items printed as decimals in five reports | `writeoff` set in `_Papers`, `_running()` balance per office+item+pool+grade, filters applied, `_feet_and_inches()` (`test_a_damage_write_off_is_damage…`, `test_the_running_balance…`, `test_the_transfer_report_honours_pool_and_grade`) |
| 6.6 Scheduled reports | BUGS | A schedule was marked SENT when the delivery was SKIPPED (no address); a mail went out saying "attached" with no file when the right was lost or the schedule deleted | `_outcome()` reads the delivery (status NO_EMAIL, "Mail now" says why); `AttachmentGone` stops such a mail (`test_a_schedule_whose_owner_has_no_address…`, `test_a_mail_whose_file_can_no_longer_be_made_is_not_sent_empty`) |

Phase-wide checks: the authorization matrix lists every new route (6.3, 6.4, 6.6); i18n parity OK; no secrets or `print`; migrations `0001` and `0002` only add tables; API.md, DATABASE.md, module doc and MANUALS cases exist (TC-RETURN, TC-SCHED).

Not fixed here (logged, not bugs): see TODO.md "Left TBD (audit 6, 2026-12-23)": requisition-issue challan, Bangla unit name, Excel merged headers and per-section page numbers, monitoring list filters, smoke-only reports needing data tests, schedule filters in the UI.

Final verdict: **CLEAN** once `make test`, `make lint` and `make migrate-check` are green (see the commit message).
