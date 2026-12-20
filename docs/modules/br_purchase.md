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

## Open points
- none
