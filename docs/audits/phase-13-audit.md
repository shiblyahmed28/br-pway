# Phase 13 audit: store workflows as decided

Date: 2026-12-31 (started 2026-12-29) · Agent/model: Claude Code, Opus 5.6 · Branch: phase/13-workflow
**Result: PASS**

## 1. Acceptance audit
Checked against the code as it is on `f6c1415`. Test names are in `backend/apps/br_*/tests` and `frontend/e2e`; all of them ran in the gates of section 4.

| Sub-phase | Criterion | Met | Evidence (file / test / output) |
|---|---|---|---|
| 13.1 | CO-203: an entry by the SSAE always reaches the AEN/SAEN where the workflow asks for it | ✅ | `test_rulebook.py::test_each_row_of_the_table`, `test_the_incharges_own_receipt_goes_to_the_aen`, `test_what_the_incharge_writes_for_a_person_goes_to_the_aen` |
| 13.1 | Nobody answers their own paper, also not acting or as DEN | ✅ | `test_the_den_cannot_answer_a_paper_they_wrote_themselves`, `test_the_acting_ssae_cannot_answer_their_own_paper_as_aen`, `test_who_changed_a_draft_cannot_answer_it`, `test_nobody_answers_a_reversal_they_asked_for` |
| 13.1 | The table test covers all paper kinds | ✅ | `test_the_table_and_the_code_know_the_same_papers` reads `docs/modules/approvals.md`; `test_every_approval_type_of_br_is_in_the_rule_book` |
| 13.1 | Reminder and escalation run from Celery beat, safe to run twice | ✅ | `test_the_job_runs_every_hour_from_celery_beat`, `test_the_approver_is_reminded_after_the_days_of_the_setting_and_again`, `test_after_three_days_the_den_may_answer_and_is_told_that_day` |
| 13.2 | BUG-201: a requisition above the limit of one issue and of the month | ✅ | `test_a_requisition_above_the_limit_of_one_issue_also_needs_the_aen`, `…_of_the_month_also_needs_the_aen` |
| 13.2 | Direct stock out uses the same monthly figure | ✅ | `test_direct_stock_out_uses_the_same_month`, `test_both_routes_add_to_one_figure_and_unused_material_is_given_back` |
| 13.2 | Two papers at once cannot both use the last quantity | ✅ | `test_limits_concurrency.py`, two tests |
| 13.2 | The example of the workflow (200/800, 50/150) is a test | ✅ | `test_the_example_of_the_workflow` |
| 13.3 | All three choices of the setting, for keeper and SSAE | ✅ | `test_the_three_choices`, `test_the_choice_is_per_store`, e2e TC-OUT-2 |
| 13.3 | 300 clips, 80 liners, 20 bolts: two lines go, one waits | ✅ | `test_300_clips_80_liners_and_20_bolts` |
| 13.3 | No route lowers stock without the code | ✅ | `test_stock_door.py`: every route refused or walked over HTTP as super admin; see "Stock only through the BR services" below |
| 13.3 | Wrong, expired or reused codes never change stock | ✅ | `test_no_wrong_expired_or_used_code_changes_the_stock`, `test_a_wrong_code_posts_nothing`, `test_an_expired_code_is_refused` |
| 13.4 | BUG-202: the switch on and off | ✅ | `test_the_approval_of_the_ssae_can_be_switched_off`, `test_switched_off_only_the_line_above_the_limit_goes_to_the_aen`, e2e TC-REQ-5 |
| 13.4 | One line above, one within: the second goes while the first waits | ✅ | `test_the_line_within_the_limit_is_issued_while_the_other_waits` |
| 13.4 | A requester never sees another's requisitions; exact stock only by setting | ✅ | `test_a_requester_never_sees_the_requisitions_of_somebody_else`, `test_the_requester_sees_a_word_and_the_exact_stock_only_by_the_setting` |
| 13.4 | Playwright: mate, SSAE, keeper, code, challan | ✅ | e2e TC-REQ-1 to 4 |
| 13.5 | BUG-204: received 29 November, entered 2 December, counts in November | ✅ | `test_received_in_november_and_entered_in_december_counts_in_november` |
| 13.5 | With November submitted: December, with the remark | ✅ | `test_with_november_submitted_it_counts_in_december_with_the_remark` |
| 13.5 | A back-dated issue an earlier day cannot bear is refused with the day | ✅ | `test_a_late_issue_an_earlier_day_cannot_bear_is_refused_with_the_day`, e2e TC-IN-13 |
| 13.5 | Stock that waits for approval cannot be issued | ✅ | `test_stock_that_waits_for_approval_cannot_be_issued` |
| 13.6 | CO-201: three items, one challan with three lines | ✅ | `test_an_order_with_three_items_prints_one_challan_and_one_gate_pass_with_three_lines` |
| 13.6 | Who orders, four cases, the real 49 stores | ✅ | `test_who_orders_between_any_two_of_the_49_stores` |
| 13.6 | Both stores plus "on the way" are the starting total | ✅ | `test_the_stock_is_always_somewhere` (12 random transfers, checked after each step) |
| 13.6 | Playwright: ask, order, send with the code, one short line, AEN approves | ✅ | e2e TC-TRANSFER-4, 13, 14 |
| 13.7 | One test per row of "Other store work" | ✅ | `test_other_store_work.py`, seven tests |
| 13.7 | Returned unused items lower the monthly figure | ✅ | `test_both_routes_add_to_one_figure_and_unused_material_is_given_back`, `test_the_aen_may_approve_less_and_the_requester_may_get_it_back` |
| 13.7 | Opening stock is locked; a mistake is corrected by a count | ✅ | `test_opening_stock_is_locked_and_a_later_mistake_is_corrected_by_a_count`, `test_after_the_lock_every_change_is_a_409` |
| 13.7 | Playwright for return with recovery, damage, count | ✅ | e2e TC-STORE-36, 23, 37, 25 |
| 13.8 | Below, at, above the amount, and a missing rate | ✅ | `test_the_ce_decides_above_the_amount_and_without_a_rate` (19,99,999 / 20,00,000 / 20,00,001 / none / 0) |
| 13.8 | A part keeps it open, the last receipt closes it | ✅ | `test_approved_then_partly_received_then_closed`, e2e TC-PR-1 to 7 |
| 13.8 | The age per step comes from stored dates | ✅ | `test_the_age_of_each_step_comes_from_the_stored_dates` |
| all | Tests per service and endpoint, with office scope and refused roles | ✅ | the test files above, `backend/tests/authz`, `backend/tests/isolation` |
| all | Every user action has a browser test | ✅ | `frontend/e2e`, by test case number |
| all | Labels in Bangla and English | ✅ | `pnpm i18n:check`: 21 namespaces equal. What was still English is BUG-217, 219, 220 (fixed) and CO-255, 256, 260 (later) |

### Stock only through the BR services
- The ledger is written in two files only: `inventory/services/posting.py` and, for holds, `inventory/services/reservations.py`.
- **Routes:** the stock door refuses every route that is not under `/br/` or `/approvals/`. A test walks all of them.
- **Management commands:** none posts stock, except the demo seed, which uses the BR services. `item_cleanup` writes a draft list of items only.
- **Jobs:** the import job could post opening stock (BUG-218, closed). The others hold or release stock, remind, or make figures.
- `ledger_verify` on the demo agrees after all walks.

## 2. Gaps and bugs found
| ID | Type (bug / gap / rule / docs) | Description | Fix | Test added |
|---|---|---|---|---|
| CO-253 | gap | Items that came back before 13.7 could not become free stock | `7ad606a` | yes |
| BUG-215 | bug | The code page accepted the code of an earlier login | `7ad606a` | yes |
| BUG-216 | bug | A page left open during an update ended in an error | `7ad606a` | yes |
| BUG-217 | rule | English digits beside Approvals in Bangla | `89b7f33` | yes |
| CO-254 | gap | Nobody could ask for items for a store that is not live | `607db17` | yes, with TC-TRANSFER-17 |
| BUG-218 | bug | An Excel import of opening stock went around the approvals | `607db17` | yes |
| BUG-219 | rule | The sender of a paper was named in English in Bangla | `7ba194d` | yes |
| BUG-220 | rule | English digits on the count, in filled-in quantities and step numbers | `7ba194d`, `e0aae30`, `175140e` | yes |
| BUG-221 | bug | Quantities typed in Bangla digits did not count on three pages; a short arrival could not be entered | `7ba194d` | yes |
| BUG-222 | bug | Stock that came in after an approval could not be put ready until a job had run | `e0aae30` | yes |
| BUG-223 | rule | The route `transfer-stores`, added in this audit, was missing from the two permission tables of the tests. The route itself was closed to people without the right | `db79b35` | the tables are the test |
| BUG-224 | bug | The gates failed on a busy machine without a fault in the product: see "First run of the gates" | `db79b35`, `f6c1415` | - |

### First run of the gates
The first full run, on `84ce4ea`, failed: 4 backend tests, 3 frontend tests and 9 browser tests. A second run was stopped when the same 3 frontend tests failed again. No limit was raised and no test was removed or skipped.
- **Permission tables (3):** BUG-223.
- **Import speed (1):** it was measured beside eight pytest workers. It now carries the mark `timing`, so it runs alone, with the same budget.
- **Frontend tests (3):** they ran beside pytest and out of time. `make check` now runs the two after each other.
- **Browser tests (9):** six clicked a list a second time while it was closing; the helper now looks whether the option was chosen. The map test clicked before the page listened; it now waits for the crosshair. Two failed because an earlier step of the demo walk had failed.

Found here, due in a later step (new findings, not moved): CO-255 and CO-260 (14.2), CO-257 and CO-261 (14.3), CO-256 (15.1), CO-258 and CO-259 (19.3).

## 3. Blockers (need Shibly's decision)
None for this phase. The questions with a date are in `TODO.md` under "Decisions needed from Shibly".

## 4. Quality gates (final run, after all fixes)
| Gate | Result | Notes |
|---|---|---|
| make ci | ✅ | on `f6c1415`, 2026-12-31: 5,021 backend tests passed, 34 skipped, and the import speed test on its own; 447 frontend tests; lint, types, import contracts, migrations from zero, production build |
| make e2e | ✅ | on `f6c1415`, 2026-12-31: 64 of 64, none repeated |
| Manual test in Chrome | ✅ | Walks of 2026-12-29 and 2026-12-31 in the run log of `docs/TEST-CASES.md`: transfer, requisition, return, count, direct stock out over the limit and entered late, approve, approve less, send back, correct, reject, own entry, no access. **Not repeated by hand in this audit:** stock in, damage and purchase requisition (by hand in 13.5, 13.7 and 13.8), acting person (by hand in 12.99), reversal (by hand in 13.1) and category move (browser tests only). The browser tests drive all of them in Chrome on the final commit |
| Carry-overs and bugs due in this phase | open: 0 | `make due PHASE=13.99` |

## 5. Docs checked / updated
- **Updated:** TODO, CHANGELOG, STATUS, README (progress), API, DATABASE, DECISIONS (D-BR-136, D-BR-137), MANUALS, TEST-CASES, `modules/br_transfer.md`, `modules/br_store.md`, `openapi.yaml`. On 2026-12-29: REQUIREMENTS, GAPS, STRUCTURE, TOR-COMPLIANCE, KNOWN-LIMITS and the module documents.
- **Checked, still right:** AGENTS, WORKFLOW, DEPLOY, the prompts of the later phases (read on 2026-12-29; the fixes since then change nothing they name). Rows due there are found by `make due`.

## 6. Git
Merged into master: see the tag `phase-13-done` · Tag: `phase-13-done` · Pushed: yes
