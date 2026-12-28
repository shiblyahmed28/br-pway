# BR audit, phase 5 (5.1 transfer backend, 5.2 transfer UI, 5.3 purchase requisition)

Three subphase-auditor runs (read-only). Verdicts: 5.1 GAPS, 5.2 GAPS, 5.3 BUGS. Final verdict after fixes: **CLEAN with logged TBD** (see TODO "Left TBD (audit 5)").

## Fixed in this audit
| Id | Finding | Fix | Test |
|---|---|---|---|
| 5.3 B1 | Two drafts against one PR could together receive more than approved (check only ran when the draft was written) | `br_purchase.services.on_receipt` re-checks the ceiling on locked lines at posting and refuses | `test_two_drafts_cannot_together_receive_more_than_approved` |
| 5.3 B2 | A receipt drafted before the DEN stopped the PR re-opened it | `on_receipt` refuses a PR that is not open | `test_a_receipt_drafted_before_the_den_stopped_the_pr_cannot_post` |
| 5.1 #7a | `qty_received` of `0.00` was refused | `_is_zero` accepts any written zero | covered by existing receive tests (zero path) |
| 5.2 #21 | MANUALS TC-TRANSFER and TC-PR rows were detached from their table | blank lines removed | docs |

## Logged, not fixed (TODO "Left TBD (audit 5)")
5.1: core transfer routes let SK/SSAE dispatch or receive a BR transfer directly (needs an UPSTREAM CR or a human decision); a refused shortage has no way forward; shortage and received events go to the receiver, not the orderer, and the release step reuses `br.damage.submitted`; carrier and inspection team can be any employee of the organisation; no parallel-order test; inspection report approval is not through the engine.
5.2: no read-only transfer view for DG/ADG/CE/ACE; grade and pool show raw codes; wording uses ASCII digits; prefilled item outside the first 30 shows as an id; no test for the requisition link.
5.3: a later approver can raise an earlier cut; all lines cut to 0 leaves the PR awaiting supply; the picker fills lines with `ft_in:false`, so rail items get a decimal field; module state diagram omits DEN stops from PARTLY_RECEIVED; no test of CE approval through the engine, of REJECT with empty comment, or of approver outside the office on approve/close.


## Re-audit 2026-12-22 (after D-BR-036..039, system actor, return to source, demo stock)
Three subphase-auditor runs. Verdicts: 5.1 GAPS (no broken), 5.2 GAPS, 5.3 GAPS (no broken). No BROKEN item in any of them.

Fixed in this pass:
| Id | Finding | Fix | Test |
|---|---|---|---|
| 5.3 #11 | A draft (or one sent back) could not be edited in the UI | `PrForm` takes `edit`; Edit button on the draft detail page | `PurchasePages.test.tsx` "lets the writer change a draft" |
| 5.3 #13 | No test of a `br.pr.submitted` delivery | assertion added | `test_approved_then_partly_received_then_closed` |
| 5.3 #3 | CE step above the threshold untested through the engine | new test | `test_above_the_threshold_the_zone_step_runs_through_the_engine` |
| 5.3 tidy | dead `approved_with_cut`, `_ = settings_selectors` | removed | lint |
| 5.1 #1, #28 | DATABASE.md stage list lacked RETURNED; stale 4.1 TODO row | docs | - |
| earlier today | transfer receive box suggested the full quantity after a partial accept; empty selects too narrow; core transfer steps for order/cancel now posted as the system actor; SMS outbox needs whole-organisation reach outside demo mode | code | see D-BR-039 tests |

Logged, not fixed (TODO "Left TBD (audit 5, second pass)"): shortage/received events go to the receiver, release reuses `br.damage.submitted`; no parallel test of two simultaneous orders; inspection approval not through the engine; refused write-off has no way forward; requisition link untested and loses the grade; no read-only transfer view for DG/ADG/CE/ACE; detail page UI tests only cover dispatch; approve button shows to the report's writer (backend refuses); screenshots need a human; inspection-report attachment not built.

Final verdict: **CLEAN with logged TBD**.
