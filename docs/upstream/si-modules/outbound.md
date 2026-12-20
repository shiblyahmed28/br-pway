# Module: Outbound dispatch

Backend app: `backend/apps/outbound/` · Frontend: `frontend/src/features/outbound/` · Built in: 11.1–11.2 (module flag `outbound`) · Status: see TODO.md

## Purpose
Ship goods to customers or project sites: dispatch orders, pick lists by location, packing, delivery challan, proof of delivery, customer returns. No pricing or invoicing.

## Users and permissions
| Role / permission | Can |
|---|---|
| `outbound.dispatch.create` | create/confirm |
| `outbound.dispatch.pick` | pick and pack |
| `outbound.dispatch.dispatch` | dispatch (posts ISSUE) |
| `outbound.dispatch.deliver` | record proof of delivery |

## Entities
DispatchOrder (+ lines), PickList (+ lines by location path), Package, DeliveryChallan, ProofOfDelivery (receiver name, time, signature/photo).
(Full columns: `docs/DATABASE.md`.)

## Workflow
```mermaid
stateDiagram-v2
  [*] --> DRAFT
  DRAFT --> CONFIRMED: reserve
  CONFIRMED --> PICKING
  PICKING --> PACKED
  PACKED --> DISPATCHED: ISSUE posted, challan printed
  DISPATCHED --> DELIVERED: proof of delivery
  DISPATCHED --> RETURNED: RETURN + inspection
  DRAFT --> CANCELLED
  CONFIRMED --> CANCELLED: releases reservation
```

## Business rules
1. Confirm reserves, dispatch consumes the reservation.
2. Picking a wrong unit or lot is rejected by scan.
3. Cancel releases reservations.

## Screens
| Screen | Route | Mockup | API used |
|---|---|---|---|
| Dispatch orders | /outbound | theme.html#issue | `/dispatch-orders/` |
| Pick / pack (phone) | /outbound/:id/pick | theme.html#scan | `/dispatch-orders/{id}/pick/` |
| Challan print, POD | /outbound/:id | theme.html#requisition (detail) | `/delivery-challans/` |

## Integrations / adapters
| Adapter | Interface | Demo | Real (later) |
|---|---|---|---|
| — | | | |

## Open points
- none
