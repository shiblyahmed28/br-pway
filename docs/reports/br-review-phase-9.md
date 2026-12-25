# Review: BR phase 9 (phone app), 2026-12-25

Reviewer: phase-reviewer agent (read-only, by reading the code). First verdict: **FAIL** (one blocker). After the fixes below: see the last line.

| Id | Finding | Answer |
|---|---|---|
| B1 | A store person of another office, named as the collector, could run ready / collect-code / collect on a store that is not theirs, confirm their own collection, and read that store's free stock and return requests | FIXED: the three steps need `workflow.requisition.issue` at the requisition's own store (404 otherwise); free stock and return requests are per office too. `test_a_store_person_of_another_office_who_collects_cannot_run_the_handover`, `…_reads_no_stock_and_no_return_requests` |
| S1 | A repeated press after the store sent the request back said "Request sent" | FIXED: the phone reads the state that came back. `mobile.test.tsx` "a repeated press on a request that is … now" |
| S2 | A corrected send replaced the first key, so a late repeat of the first send made a second requisition | FIXED: `resend_key` beside `client_key` (migration `br_store.0013`). `test_a_late_repeat_of_the_first_send_makes_no_second_request_after_a_correction` |
| S3 | The key was lost on leaving or reloading the page | FIXED: kept for the tab (sessionStorage). `mobile.test.tsx` "the key of a lost send outlives leaving the page" |
| S4 | No test with two presses at the same moment | FIXED: `test_mobile_concurrency.py` (3 tests on real connections) |
| N1 | PATCH accepted `via=OFFICE` without `br.req.raise_for` | FIXED: 403. `test_a_requester_cannot_turn_their_request_into_one_of_the_office` |
| N2 | A key used elsewhere could give a 500 | FIXED: the resend key is not unique; a foreign key on create answers 409 |
| N3 | Goods returned at the desk before collection lower what the phone offers to bring back | ACCEPTED: it understates, never overstates |
| N4 | Two queries per line in the returnable list; the item search loads all matching ids | ACCEPTED: at most 50 requisitions of one person; listed in `TODO.md` |
| N5 | In a large store without gangs a person might not find themselves as collector | FIXED: the person is always in the list |

Read and found right: wrong-person replays, locks and quantities, who may change a requisition, set-password, core untouched, migrations additive, i18n keys equal, API and DATABASE docs.

Verdict after the fixes: PASS. Every blocker and S finding has a fix with a test; N3 and N4 are accepted. Checks: `br-audit-phase-9.md`, "Closing checks".
