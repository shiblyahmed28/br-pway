# Module: Procurement-lite

Backend app: `backend/apps/procurement/` · Frontend: `frontend/src/features/procurement/` · Built in: 10.1–10.4 (module flag `procurement`) · Status: see TODO.md

## Purpose
From need to stock: purchase requisitions (from reorder events or manual), purchase orders with revisions and e-GP/contract references, goods receipt against PO lines with inspection, supplier returns. No tendering (public bodies use e-GP), no invoices or payments.

## Users and permissions
| Role / permission | Can |
|---|---|
| `procurement.pr.create/approve` | purchase requisitions |
| `procurement.po.create/approve` | purchase orders |
| `procurement.grn.post` | goods receipts |
| `procurement.inspection.perform` | inspection |

## Entities
PurchaseRequisition (+ lines), PurchaseOrder (+ lines, version, e-GP/contract number, terms), PORevision, GoodsReceipt (+ lines ordered/received/accepted/rejected), InspectionRecord, SupplierReturn.
(Full columns: `docs/DATABASE.md`.)

## Workflow
```mermaid
stateDiagram-v2
  [*] --> DRAFT
  DRAFT --> APPROVED: approval engine
  APPROVED --> PARTIALLY_RECEIVED: GRN
  PARTIALLY_RECEIVED --> RECEIVED
  APPROVED --> RECEIVED
  RECEIVED --> CLOSED
  PARTIALLY_RECEIVED --> CLOSED: short-close with reason
  DRAFT --> CANCELLED
  APPROVED --> CANCELLED: only without receipts
```

## Business rules
1. Receipt cost = PO unit price converted to base UOM.
2. Accepted quantity posts RECEIPT to AVAILABLE; rejected goes to QUARANTINED and leaves through a supplier return (ISSUE to the supplier).
3. Excess beyond the tolerance setting is rejected; short receipts keep the PO open.
4. Price changes after approval only through a new revision; value increases need re-approval.
5. Creating a PR from reorder events links them; they resolve when ordered/received.

## Screens
| Screen | Route | Mockup | API used |
|---|---|---|---|
| Purchase requisitions | /procurement/prs | theme.html#issue + #requisition | `/purchase-requisitions/` |
| Purchase orders (+ revisions, print) | /procurement/pos | theme.html#issue | `/purchase-orders/` |
| Goods receipt + inspection (scan) | /procurement/grns | theme.html#issue | `/goods-receipts/` |
| Supplier returns | /procurement/returns | theme.html#issue | `/supplier-returns/` |

## Integrations / adapters
| Adapter | Interface | Demo | Real (later) |
|---|---|---|---|
| — | | | |

## Open points
- none
