# Module: Store-to-store transfer

Backend app: `backend/apps/br_transfer/` · Frontend: `frontend/src/features/br-transfer/` · Built in: Phase 5 · Status: see TODO.md

## Purpose
When an SSAE/WAY lacks an item, the SSAE sends a request to its AEN/SAEN. The officer finds the item in another SSAE/WAY in their scope and orders a transfer. The source store dispatches it with a challan, gate pass and named carrier. It travels in the in-transit state, is optionally inspected, and is received at the destination, with any shortage recorded.

## Users and permissions
| Permission / role | Can |
|---|---|
| `br.transfer.view` | DG, ADG, CE, ACE, DEN, AEN, SAEN (read-only list and detail; added 2026-12-24) |
| `br.transfer.request` | SSAE, SK |
| `br.transfer.order` | AEN, SAEN, DEN (in scope) |
| `br.transfer.dispatch` / `br.transfer.receive` | SK, SSAE of the respective office |
| `br.transfer.inspect` | receiving SSAE (when inspection on) |
| `br.transfer.inspect_approve` | AEN, SAEN, DEN; only the posts in the master setting `br.transfer.inspect_approver_posts` (default `AEN,SAEN`) may use it, never the report's writer |

## Entities
TransferRequest(+Line), TransferOrderInfo (one per core transfer document), TransferInspection. Full columns: `docs/DATABASE.md`.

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
1. Availability finder: offices in the caller's scope only. Spare quantity = unrestricted − reorder level (never negative). Sorted by spare quantity, then by distance (straight line between office coordinates; an office without its own place stands at its station, as on the map).
2. The resolver picks the lowest office whose scope contains both the source and destination (sub-division, else division, else zone).
3. The order text defaults to the BR wording (see the challan sample) and is editable. It is printed in the challan remarks.
4. A carrier (employee) is required at dispatch. A gate pass number is generated if `br.gatepass.on_dispatch`.
5. In transit, stock sits in the core in-transfer state. Receiving posts at the destination. Shortage = dispatched − received, with a reason; it creates a write-off proposal for the AEN/SAEN of the giving store (`docs/modules/approvals.md`).
6. Inspection enforcement: office override, then `br.enforce.inspection_transfer`, plus the value threshold.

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
| `br.transfer.order_text_bn` | empty | own wording of the order; empty prints the built-in Bangla sentence |
| `br.transfer.inspect_approver_posts` | `AEN,SAEN` | posts who approve a transfer inspection report |

## Events (notification catalogue)
| Event code | Default recipients |
|---|---|
| `br.transfer.requested` | APPROVER (sub-division) |
| `br.transfer.ordered` | both offices SSAE+SK (in-app, SMS, email) |
| `br.transfer.dispatch_waiting` | APPROVER (the source store's In-Charge) |
| `br.transfer.report_submitted` | APPROVER (the posts of `br.transfer.inspect_approver_posts` above the receiving store) |
| `br.transfer.dispatched` | destination |
| `br.transfer.received` | source, orderer, requester (who asked for the transfer). The person whose store requisition it was asked for gets `br.req.stock_arrived` |
| `br.transfer.shortage` | APPROVER (the source store's damage chain), orderer, receiver, DEN |

## Built in 5.1 (backend)
- One order = one core transfer with one line per place the stock is taken from. Core `create` and `approve` hold the stock (reservation); `dispatch` moves it to the in-transit state; `receive` posts it at the destination. BR writes no ledger rows.
- The orderer needs core's `inventory.transfer.create/approve` and `inventory.adjustment.post`; the two stores' staff need `inventory.transfer.dispatch/receive`. The role templates carry them (D-BR-035).
- Dispatch with `transfer_dispatch` In-Charge enforcement on: stage `WAITING_DISPATCH`, approval type `br_transfer_dispatch` (Store In-Charge); a refusal puts the order back to `ORDERED` with the words kept in `note`.
- Inspection (`inspection_required`): set by the orderer's flag, or by `policy.inspection_required(destination, value)` (office override, system switch, value threshold). Receiving waits for an approved report and cannot exceed `accepted_qty`.
- Shortage: sent less received, reason required, stage `SHORTAGE`, approval type `br_transfer_shortage` on the **source** store's damage chain (`br.chain.damage`). Approval writes the missing quantity off in core (`resolve_discrepancy WRITE_OFF`) as the officer who ordered, and closes the order.
- Numbers: requests `TRQ…` (series `br.transfer_request`), challan from `br.challan`, gate pass from `br.gatepass` (when `br.gatepass.on_dispatch`).

## Built in 5.2 (UI)
`/br/transfer` (`TransferPage`: workflow strip, `FinderCard`, requests, active transfers, `RequestForm`, `OrderDrawer`) and `/br/transfer/:id` (`TransferDetailPage`: timeline, dispatch, inspection, receive, cancel, each shown to the role that holds the permission). The shortage link on a requisition line opens the request form prefilled (`?item=&qty=&office=&requisition=`). Menu: Daily work for dispatchers, Monitoring for order-only posts. Strings: `i18n/{bn,en}/br-transfer.json`. The order wording is always rendered in Bangla (it is printed on the challan).

## Open points
- TBD (ask): the BR sample wording of the order text (`br.transfer.order_text_bn`, empty until BR supplies it; a built-in Bangla sentence is used meanwhile).
- Decided 2026-12-22 (D-BR-038): the report is approved by AEN or SAEN (master setting), a refused or partly refused consignment goes back to the source store (stage `RETURNED`, core `RETURN`), only a true shortage is written off. Core transfer routes are closed to store staff (D-BR-037).

## Files of an inspection report (D-BR-097)
Owner type `br_transfer.inspection`, owner id = the transfer order. Added with `br.transfer.inspect` at the receiving store while the inspection is `ASSIGNED`; read with `files.attachment.view` by whoever reaches the receiving store. The report itself stays required text; files are optional.
