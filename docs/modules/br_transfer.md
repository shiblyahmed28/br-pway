# Module: Store-to-store transfer

Backend app: `backend/apps/br_transfer/` · Frontend: `frontend/src/features/br-transfer/` · Built in: Phase 5 · Status: see TODO.md

## Purpose
When an SSAE/WAY lacks an item, the SSAE sends a request to its AEN/SAEN. The officer finds the item in another SSAE/WAY in their scope and orders a transfer. The source store dispatches it with a challan, gate pass and named carrier. It travels in the in-transit state, is optionally inspected, and is received at the destination, with any shortage recorded.

## Users and permissions
| Permission / role | Can |
|---|---|
| `br.transfer.request` | SSAE, SK |
| `br.transfer.order` | AEN, SAEN, DEN (in scope) |
| `br.transfer.dispatch` / `br.transfer.receive` | SK, SSAE of the respective office |
| `br.transfer.inspect` | receiving SSAE (when inspection on) |

## Entities
TransferRequest(+Line), TransferOrderInfo (on core transfer document), InspectionReport. Full columns: `docs/DATABASE.md`.

## Workflow
```mermaid
stateDiagram-v2
  [*] --> REQUESTED
  REQUESTED --> ORDERED: AEN/SAEN (same sub-division) or DEN (different AEN)
  REQUESTED --> REJECTED
  ORDERED --> DISPATCHED: source SK/SSAE (In-Charge enforcement TRANSFER_DISPATCH)
  DISPATCHED --> IN_TRANSIT
  IN_TRANSIT --> INSPECTION: inspection enforced
  INSPECTION --> RECEIVED
  IN_TRANSIT --> RECEIVED
  RECEIVED --> [*]: shortage recorded if any
```

## Business rules
1. Availability finder: offices in the caller's scope only. Spare quantity = unrestricted − reorder level (never negative). Sorted by spare quantity, then by distance (straight line between office coordinates).
2. The resolver picks the lowest office whose scope contains both the source and destination (sub-division, else division, else zone).
3. The order text defaults to the BR wording (see the challan sample) and is editable. It is printed in the challan remarks.
4. A carrier (employee) is required at dispatch. A gate pass number is generated if `br.gatepass.on_dispatch`.
5. In transit, stock sits in the core in-transfer state. Receiving posts at the destination. Shortage = dispatched − received, with a reason; it creates a write-off proposal through the damage chain.
6. Inspection enforcement: office override, then `br.enforce.inspection.transfer`, plus the value threshold.

## Screens
| Screen | Route | Mockup | API used |
|---|---|---|---|
| Transfer page (workflow strip, finder, active transfers) | /br/transfer | theme.html#transfer | /br/transfer-requests/, /br/availability/ |
| Order drawer | drawer | theme.html#transfer → Order | /br/transfer-orders/ |
| Dispatch / receive / inspection forms | /br/transfer/{id} | (form style as #in) | …/dispatch, …/receive |

## Settings (core settings registry)
| Key | Default | Meaning |
|---|---|---|
| `br.gatepass.on_dispatch` | true |  |
| `br.transfer.order_text_bn` | (sample wording) | template |

## Events (notification catalogue)
| Event code | Default recipients |
|---|---|
| `br.transfer.requested` | APPROVER (sub-division) |
| `br.transfer.ordered` | both offices SSAE+SK (in-app, SMS, email) |
| `br.transfer.dispatched` | destination |
| `br.transfer.received` | source, orderer, requester |
| `br.transfer.shortage` | orderer, DEN |

## Open points
- none
