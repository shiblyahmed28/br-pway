# Phase 14 audit: official papers and messages

Date: 2027-01-01 · Agent/model: Claude Code, Opus 5.6 · Branch: phase/14-papers
**Result: PASS**

## 1. Acceptance audit
Checked against the code as it is after the fixes of section 2. Test names are in `backend/apps/br_*/tests` and `frontend/e2e`; all of them ran in the gates of section 4.

| Sub-phase | Criterion | Met | Evidence (file / test / output) |
|---|---|---|---|
| 14.1 | 50 papers at once give 50 numbers without holes | ✅ | `test_fifty_papers_at_once_get_fifty_numbers_without_holes` |
| 14.1 | New year restarts at 1, by Dhaka time | ✅ | `test_the_new_year_begins_at_one_by_the_clock_of_dhaka`; seen live: the first challan of 1 January 2027 at Cumilla is number 1 |
| 14.1 | The real example can be entered and prints with its issue number | ✅ | `test_the_real_number_can_be_entered_and_prints_with_its_issue_number` |
| 14.2 | Bangla letters joined correctly | ✅ | `test_paper_print.py::test_the_page_looks_like_the_stored_picture`, and the prints of the walk |
| 14.2 | 1, 12 and 40 lines without a cut row | ✅ | `test_no_row_is_cut_and_the_heading_comes_back_on_every_page` |
| 14.2 | The public page shows no name and no quantity; a guessed key finds nothing | ✅ | `test_the_public_page_shows_no_name_and_no_quantity`, `test_a_guessed_key_is_not_found`, walk |
| 14.2 | Quantity words 0 to 99,999, feet and inches | ✅ | `test_every_number_up_to_99999_reads_back_as_itself`, `test_every_length_reads_back_as_feet_and_inches` |
| 14.3 | CO-202: page next to the mockup, differences listed | ✅ | "Papers next to the mockup" below |
| 14.3 | Balance check for all seeded stores and months | ✅ | `make return-check`: 49 stores, 225 months |
| 14.3 | 526 lines in under 20 seconds | ✅ | `test_a_store_with_all_526_items_prints_in_under_20_seconds` |
| 14.3 | PDF and Excel hold the same figures | ✅ | `test_bre_form.py`, `test_the_kept_files_are_the_paper_and_the_excel_of_the_month` |
| 14.4 | A movement in a locked month is refused or moved | ✅ | `test_a_locked_month_refuses_a_posting_and_a_back_dated_receipt`, `test_what_waited_counts_in_this_month_after_the_submit` |
| 14.4 | Jobs are safe to run twice and catch up | ✅ | `test_the_reminder_goes_out_once_when_two_workers_run`, `test_months_missed_while_the_server_stood_still_are_drafted_later` |
| 14.4 | Re-open and send again keeps both versions | ✅ | `test_submit_open_again_and_send_again_keeps_both_versions` |
| 14.4 | Playwright: check, submit, locked, DEN re-opens | ✅ | e2e TC-RETURN-02 to 05, `br-demo.spec.ts` step 9 |
| 14.5 | One test per row of the events table | ✅ | "Events" below |
| 14.5 | A person with an app gets no SMS except codes | ✅ | `test_a_person_with_the_app_gets_no_sms_except_codes`, `test_send_again_does_not_go_around_the_rule` |
| 14.5 | Dead push tokens are removed | ✅ | `test_dead_tokens_are_removed_and_the_living_phone_still_rings` |
| 14.5 | Without keys it works with mocks and says so | ✅ | `test_the_admin_page_names_the_keys_that_are_missing`, e2e, walk |
| all | Tests per service and endpoint, with office scope and refused roles | ✅ | the test files above, `backend/tests/authz`, `backend/tests/isolation` |
| all | Every user action has a browser test | ✅ | e2e TC-MEMO-1 to 5, TC-CHALLAN-1 to 3, TC-BRE-1 and 2, TC-RETURN-02 to 05, COMMS-18 and 19 |
| all | Labels in Bangla and English | ✅ | `pnpm i18n:check`: 21 namespaces equal |

### Papers next to the mockup
Mockup on the left or above, print on the right or below. BR's own samples are not in the repository; the mockup follows the Tongi challan and the B.R.E/1730 of BR.
- **Challan** (`phase-14-challan.png`): the same order, columns and three signatures. Differences: "নতুন" for "New", because BR papers are in Bangla; the name and post stand under the signature lines; page number; QR code; "অনুলিপি" with the time on a copy.
- **B.R.E/1730** (`phase-14-bre1730.png`): the same columns and headings. Differences: district and memo number under the form number, signers by name, a check code at the end, "নতুন" for "New", closing balance not bold (D-BR-141).

### Numbers
- No gaps and no repeats within a year in the demo; the counter equals the last number given. A cancelled number stays in the register and is not given again.
- **Year change:** the issue number restarts on 1 January, as decided. The file number itself stays until the Admin sets a new one, so `….২৩.১` exists in 2026 and in 2027. The date and the QR code tell them apart. Noted under "Decisions to review".
- Internal numbers (requisition, receipt, transfer order) run by the financial year and carry its first year: `REQ-2026-…` until 30 June 2027.

### Events
| Row of `docs/WORKFLOW.md` | Test in `test_channel_rule.py` |
|---|---|
| Something waits for approval | `test_something_waits_for_approval_the_approver` (12 events) |
| Approved, sent back or rejected | `test_approved_sent_back_or_rejected_the_person_who_sent_it` (12 events) |
| Items ready, or issued | `test_items_ready_or_issued_the_requester` |
| Transfer ordered, sent or received | `test_transfer_ordered_sent_or_received_both_stores_and_the_officer` |
| Stock below reorder level | `test_stock_below_reorder_level_ssae_and_aen_saen` |
| Monthly return submitted | `test_monthly_return_submitted_the_officers_by_email` |

## 2. Gaps and bugs found
| ID | Type (bug / gap / rule / docs) | Description | Fix | Test added |
|---|---|---|---|---|
| BUG-232 | bug | The message for an issued requisition named neither the challan number nor the items | this commit | `test_a_partial_issue_leaves_the_rest_open_with_its_own_challan_numbers` (extended) |
| BUG-233 | rule | Numbers of papers stood in English digits in Bangla messages | this commit | the same test. `test_a_message_speaks_the_readers_language_and_shows_no_internal_id` expected "PV-1" and now expects "PV-১"; `test_with_the_incharge_step_on_the_receipt_waits_and_posts_on_approval` and `test_the_receiver_without_a_login_gets_an_sms_with_challan_and_items` also expected English digits in a Bangla sentence |
| BUG-234 | bug | The English memo register gave the cause of a cancelled number in Bangla; found in the walk | this commit | `test_a_stock_out_is_in_the_register_and_its_reversal_cancels_the_number`, `test_a_return_has_a_memo_number_from_submit_until_it_is_opened_again`, `Memo.test.tsx` (all extended) |
| BUG-235 | bug | A browser test missed the button of a dialog that was still opening (test only, on a busy machine) | this commit: the app respects "reduce motion" and the browser tests ask for it | `ThemeProvider.test.tsx` |
| BUG-236 | bug | The rail map did not go to a place searched while the map was still loading (older, found by `make e2e` on a busy machine) | this commit | `goes to a place that was searched before the map had loaded` |
| CO-262 | gap | Bangla messages show the code of the unit ("২ NOS") | open, due 15.1 together with CO-256, the same fault on the screens | with the fix |
| - | docs | Provider lists, event tables and push still described the state before 14.5 | this commit | - |

Found and fixed inside the steps: BUG-225 to BUG-231.

## 3. Blockers (need Shibly's decision)
None. No real SMS and no real push has been sent; both wait for keys.

## 4. Quality gates (final run, after all fixes)
| Gate | Result | Notes |
|---|---|---|
| make ci | ✅ OK | 5,173 backend tests (35 skipped) and 2 speed tests, 459 web tests. An earlier run failed on the two expectations named under BUG-233 |
| make e2e | ✅ 68 of 68 | 16.5 minutes, on the same code as `make ci`. Two earlier runs had 67 of 68: BUG-235 and BUG-236. Both were fixed after the walk in Chrome and are covered by tests, not walked again by hand |
| Manual test in Chrome | ✅ | Run log of `docs/TEST-CASES.md`, 2027-01-01. In this audit: request, approval, ready, wrong code, right code, challan, copy, QR page, changed key, register, reversal with the cancelled number on page, paper and register, QR code off and on, a receiver taken out of the monthly return, no access. **By hand in their own steps (14.1 to 14.5):** TC-MEMO-2, TC-CHALLAN-6 to 8, TC-BRE-1, 2 and 4, TC-RETURN-01 to 04, COMMS-18 to 21. **Only by automated tests:** turning a store live (TC-MEMO-1 and 3), the Excel file of the register (TC-MEMO-5), a changed scale (TC-BRE-3), a stopped worker (TC-RETURN-06), submitting with a receiver taken out. The other store workflows were walked in phase 13 and run in `make e2e` |
| Carry-overs and bugs due in this phase | open: 0 | `make due PHASE=14.99` |

## 5. Docs checked / updated
- **Updated:** TODO, CHANGELOG, STATUS, README (progress), DATABASE, STRUCTURE, TOR-COMPLIANCE, KNOWN-LIMITS, TEST-CASES, `modules/br_comms.md`, `modules/br_store.md`, `modules/br_transfer.md`, `modules/br_mobile.md`.
- **Checked:** API and DATABASE against the routes and models of five modules (script), DEPLOY, MANUALS, REQUIREMENTS, GAPS, and the prompts of later phases for removed gateways and push (18.2 and 18.5 fit what was built).

## 6. Git
Merged into master: see the tag `phase-14-done` · Tag: `phase-14-done` · Pushed: yes
