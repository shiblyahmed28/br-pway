# BR review: phase 4 (Store work)

Date: 2026-12-22. Reviewer: `phase-reviewer` agent (read only), then fixes by the main session.

## Verdict: PASS WITH FIXES (first verdict FAIL: one blocker, fixed below)

## Blocker, fixed
- B1 `services_move.py` `_release`: the AEN (second damage approver) rejecting or sending back a damage report failed with 403 and left the stock DAMAGED, because the release was posted as the approver. Now posted as the writer. Tests `test_the_second_approver_can_reject_or_send_back_a_damage_report[REJECT|RETURN]` failed before the fix.

## Also fixed
- S6 a count whose stock moved after the start cannot be sent (`stock_moved`, test `test_a_count_on_a_line_whose_stock_moved_cannot_be_sent`).
- S7 a text quantity on requisition approval was a 500; now 400 (test `test_a_text_quantity_on_approval_is_a_400_not_a_500`).
- N1 km and expected recovery quantity refuse NaN and negative numbers.

## Not fixed here, recorded in TODO.md "Left TBD (review 4)"
S1 one collection code marks every issue of a requisition collected (needs a public core call, UPSTREAM note); S2 the issue split deletes core document lines directly (use `drafts.update`); S3 a pool move waiting for the In-Charge does not hold its stock; S4 limit gaps (open documents not counted in the month, pool limit per item group, requisition issues skip limits); S5 verified OTP roles are not tied to a user; S8 the inbox answer skips `services_req` notifications for requisitions; S9 requisition issue has no client idempotency key; N2 open-audit uniqueness is unlocked; N3 inbox N+1 queries; N4 two tests skip on the seed; N5 approvers cannot open sheets (4.7/4.8 TBD).

## Verified OK (reviewer)
Every stock change goes through core drafts, reservations or fulfilment; every view declares a permission and is office-scoped (404 outside); direct out locks its row per step and a double confirm is 409; challan numbers are assigned inside the posting transaction; OTP codes never appear in logs or responses; the approval engine is used for every gated step; migrations 0001 to 0006 were only added; no raw colours, fonts or direct fetch in the frontend; en/bn key parity; core untouched.
