# Module: Purchase requisition

Backend app: `backend/apps/br_purchase/` · Frontend: `frontend/src/features/br-purchase/` · Built in: Phase 5 · Status: see TODO.md

## Purpose
An SSAE/WAY asks for items to be bought. The request goes through the configured approval chain (default AEN/SAEN → DEN) and then waits for supply. Stock in against it records what was received, and it closes when fully received. There is no purchase committee.

## Users and permissions
| Permission / role | Can |
|---|---|
| `br.pr.create` | SSAE, SK |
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
1. Chain from setting `br.chain.pr` (default `[sub_division, division]`). An extra step `zone` is added when the estimated total exceeds `br.pr.ce_threshold`.
2. Approvers can reduce quantities. The approved quantity is the ceiling for receipts.
3. Stock in `AGAINST_PR` lists open PR lines of that office. Received quantities update `qty_received`. A line is closed when received ≥ approved.
4. The PR closes automatically when all lines are closed; the DEN can close it early with a reason.

## Screens
| Screen | Route | Mockup | API used |
|---|---|---|---|
| PR list + workflow strip | /br/pr | theme.html#pr | /br/purchase-requisitions/ |
| PR form / detail with timeline | /br/pr/{id} | (form style as #reqs detail) | same |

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
- UI: `/br/pr` (list with status chip and received progress, new requisition form), `/br/pr/:id` (lines asked / approved / received, timeline, approve with quantities, send back, reject, DEN close). Stock in against PR now picks an open requisition and fills the lines with what is still to come.
- Series `br.pr` (`PR…`). Events: `br.pr.submitted` (approvers), `br.pr.approved` (creator, SSAE), `br.pr.received` (creator).

## States
`DRAFT` -> `IN_APPROVAL` -> `APPROVED_AWAITING_SUPPLY` -> `PARTLY_RECEIVED` -> `CLOSED`. A send back returns to `DRAFT`; a rejection ends `REJECTED`. The DEN may stop an approved or partly received requisition (`br.pr.close`): nothing received gives `CANCELLED`, otherwise `CLOSED`. A requisition whose lines were all cut to zero ends `CANCELLED`. A later approver can lower an earlier cut but not raise it; the estimate is recomputed on the approved quantities.

## Open points
- TBD (ask): whether the Store In-Charge should approve a PR before the sub-division (built: the chain is `br.chain.pr` only).
