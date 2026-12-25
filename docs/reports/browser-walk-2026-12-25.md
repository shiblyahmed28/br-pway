# Browser walk 6 (2026-12-25, Chrome, local demo stack http://localhost:38080)

Signed in for real with Mailpit codes as `sk.cml`, `ssae.cml`, `aen.cml`, `sk.lkm`, `ssae.lkm` and `br.admin`. In progress: the open part is at the end.

| Workflow | Result |
|---|---|
| Direct issue with code | CH-2026-000003 |
| Direct issue with one line over the limit | the line within the limit issued at once (CH-2026-000006); the other approved by the AEN, then handed over (CH-2026-000007) |
| Stock in, 2000 pieces | approved by the In-Charge |
| Requisition: ask 20, approve 12, issue, ready, collect with code, return 2 | REQ-2026-000001, CH-2026-000004 |
| Physical count | PV-2026-000002, In-Charge then AEN |
| Damage report by the In-Charge | goes to the AEN (D-BR-088) |
| Transfer: request, order, dispatch, In-Charge release, inspection, report approval, receipt with 10 short | TRF-2026-000002, CH-2026-000005, GP-2026-000002; the shortage waits at Laksam |
| Issue limit added by the admin | works at once in the keeper's form |

## Bugs found and fixed
1. Opening stock went to the dispatch place, so requisitions said "0 in stock".
2. "Ready to collect" went to the keeper who typed the requisition.
3. The In-Charge's own damage report was refused (D-BR-088).
4. "View" of a waiting stock-in or issue led to "page not found"; approvers could not read the document. Now a drawer.
5. Messages had no link, printed internal ids, named the wrong store or a quantity like 40.000000 (D-BR-089).
6. A waiting dispatch was announced as a damage report; a submitted inspection report was announced to nobody.
7. The sending store saw the receiving store's forms (the server refused them).
8. The AEN had to type a request again in the finder; the wording of master settings was never used.
9. Dates were month first in the English screens of a transfer and a purchase requisition.
10. The work description was prefilled in English in the English screens, although it is printed on the B.R.E/1730.
11. Core mailed made-up addresses of people who only have a mobile number.
12. Every error was shown twice; limit warnings were green.
13. An issue approved after a wait could not be handed over: no screen listed it. The direct stock out page now has "Issues in progress" (issue with OTP, cancel).
14. Both halves of a split issue expected the full recovered quantity; now only the parent does.
15. "1 lines are wrong" did not say which or why; the message now names the line and the reason.
16. In the item boxes Enter took the old choice again instead of the item searched for.

## Still open
Write-off of the shortage at Laksam, approval of the recovered material and of the count with found stock (PV-2026-000003), purchase requisition to the DEN, monthly return with re-open, admin forms, map edit drawer, reports with several stores, dashboards of DEN, CE and ADG, the same in Bangla.
