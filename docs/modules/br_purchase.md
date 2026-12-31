# Module: Purchase requisition

Backend app: `backend/apps/br_purchase/` · Frontend: `frontend/src/features/br-purchase/` · Built in: Phase 5 · Status: see TODO.md

## Purpose
The SSAE of a store asks for items to be bought; the page offers what lies below its reorder level. The request goes to the AEN/SAEN, then the DEN, and to the CE when it is large or a rate is missing. Then it waits for supply. Stock in against it records what was received, and it closes when fully received. There is no purchase committee.

## Users and permissions
| Permission / role | Can |
|---|---|
| `br.pr.create` | SSAE. The keeper reads and receives, but does not start one (13.8) |
| `br.pr.approve` | via chain (AEN/SAEN, DEN, optional CE) |
| `br.pr.view` | scoped |
| `br.pr.close` | DEN: close early or cancel an approved requisition, with a reason |

## Entities
PurchaseRequisition, PrLine, ReceiptLink. Full columns: `docs/DATABASE.md`.

## Workflow
```mermaid
stateDiagram-v2
  [*] --> DRAFT
  DRAFT --> IN_APPROVAL
  IN_APPROVAL --> DRAFT: sent back
  IN_APPROVAL --> REJECTED
  IN_APPROVAL --> APPROVED_AWAITING_SUPPLY
  APPROVED_AWAITING_SUPPLY --> PARTLY_RECEIVED
  PARTLY_RECEIVED --> CLOSED
  APPROVED_AWAITING_SUPPLY --> CLOSED
  APPROVED_AWAITING_SUPPLY --> CANCELLED: DEN
  PARTLY_RECEIVED --> CLOSED: DEN stops the rest
```

## Business rules
1. Chain from setting `br.chain.pr` (default `[sub_division, division]`). A last step `zone` (CE) is added when the value is **above** `br.pr.ce_threshold`, or when any line has **no rate**: then nobody can say what it is worth. A rate of 0 is a missing rate. The steps are fixed when it is sent; a later cut does not take the CE away.
2. Approvers can reduce quantities. The approved quantity is the ceiling for receipts.
3. Stock in `AGAINST_PR` lists open PR lines of that office. Received quantities update `qty_received`. A line is closed when received ≥ approved.
4. The PR closes automatically when all lines are closed; the DEN can close it early with a reason. A reversed receipt opens it again.
5. **Suggestion** (`selectors_low.py`): items of the store below their reorder level, per category. Suggested = use of the last three months + reorder level − stock − already asked, never below 0, rounded up. Use: stock outs less what came back unused, on the day they count; transfers and reversed papers are not use. Stock: free stock without U/S. Already asked: what waits for an answer, and what is approved and not received; a draft is not counted. Rate: the last receipt with a rate, in any store; without one the box is empty.
6. **Steps and age** (`selectors_steps.py`): sent, each level, supply, with date, person, reason and days. The dates are stored ones: the approval engine keeps when it was sent and each answer, the requisition keeps `closed_at`. A round after a send back starts anew. `ages(organization, offices)` counts the open ones by step and age (up to 30, 31 to 90, over 90 days) with their value, for the KPI page (17.1). Those without a rate are counted in `no_rate`.

## Screens
| Screen | Route | Mockup | API used |
|---|---|---|---|
| Items to buy + earlier requisitions | /br/pr | theme.html `V.buy` | /br/purchase-requisitions/, /br/purchase-requisitions/low-items/ |
| PR form / detail with steps | /br/pr/{id} | (form style as #reqs detail) | same |

## Settings (core settings registry)
| Key | Default | Meaning |
|---|---|---|
| `br.chain.pr` | `[sub_division, division]` |  |
| `br.pr.ce_threshold` | 2000000 | BDT |

## Events (notification catalogue)
| Event code | Default recipients |
|---|---|
| `br.pr.submitted` | APPROVER |
| `br.pr.approved` | creator, SSAE |
| `br.pr.received` | creator |

## Built in 5.3
- Backend `services.py`: `create`, `update` (draft), `cancel_draft`, `submit` (chain + zone above the threshold), `approve` (smaller quantities), `answer` (send back / reject), `close` (DEN), and the two hooks of 4.4: `check_receipt` (refuses a stock-in against a PR that is not open, a line not on it, or more than approved less received) and `on_receipt` (adds to `qty_received`, writes `ReceiptLink`, PARTLY_RECEIVED then CLOSED when every line reached its approved quantity).
- A send back clears the approved quantities and returns a draft; a rejection ends it.
- UI: `/br/pr` (list with status chip and received progress, new requisition form), `/br/pr/:id` (lines asked / approved / received, steps with date and days, approve with quantities, send back, reject, DEN close). Stock in against PR now picks an open requisition and fills the lines with what is still to come.
- Series `br.pr` (`PR…`). Events: `br.pr.submitted` (approvers), `br.pr.approved` (creator, SSAE), `br.pr.received` (creator).

## States
`DRAFT` -> `IN_APPROVAL` -> `APPROVED_AWAITING_SUPPLY` -> `PARTLY_RECEIVED` -> `CLOSED`. A send back returns to `DRAFT`; a rejection ends `REJECTED`. The DEN may stop an approved or partly received requisition (`br.pr.close`): nothing received gives `CANCELLED`, otherwise `CLOSED`. A requisition whose lines were all cut to zero ends `CANCELLED`. A later approver can lower an earlier cut but not raise it; the estimate is recomputed on the approved quantities.

