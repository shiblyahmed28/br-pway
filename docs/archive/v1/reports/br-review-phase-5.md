# BR review, phase 5 (transfers and purchase requisition)

Reviewer: phase-reviewer agent (read-only), 2026-12-22. Verdict: **FAIL, then fixed** (PASS WITH FIXES after the changes below).

## Blocker, fixed
- B1 `br_transfer.services.receive` lost its `@transaction.atomic` when the audit fix added `_is_zero` between the decorator and the function. Without ATOMIC_REQUESTS the `select_for_update` would raise on every receipt (tests missed it because `django_db` wraps tests). Decorator restored; `test_receive_and_the_report_steps_run_in_one_transaction` now guards it.

## Should fix, fixed
- S3 `br_purchase._reduce`: a blank box dropped the line and `0.00` was refused. Blank now means "as asked", any written zero is zero (`test_a_blank_or_written_zero_quantity_is_handled`).
- N4 unused-import silencer removed.

## Logged in TODO "Left TBD (review 5)"
- S1 a REJECTED inspection writes the whole consignment off as a shortage; there is no return-to-source path (TBD (ask)).
- S2 the shortage write-off is posted as the orderer, not the approver.
- S4 the inspection report writer can approve it (needs the decision on who approves; enforcing it broke two tests that use one user).
- N1 a draft edit hard-deletes its PR lines; N2 a posted row without a PR line is skipped; N3 the order's office lock is not taken by issue reservations (core still prevents negative stock).

## Verified OK
Stock changes only through core with idempotency keys; office scope on every read and step; every view has a permission; approval engine used for release, shortage and PR; lock order consistent; bn/en keys match; no secrets.
