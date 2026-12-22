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
