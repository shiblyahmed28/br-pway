# Module: Store-to-store transfer

Backend app: `backend/apps/br_transfer/` · Frontend: `frontend/src/features/br-transfer/` · Built in: Phase 5 · Status: see TODO.md

## Purpose
When a store lacks items, the SSAE or keeper sends a request. The officer over both stores finds the items in another store and orders them; one order carries several items. The sending SSAE's code lets them go, with one challan, one gate pass and a named carrier. On the way they can be used in neither store. The receiving store counts each item; what is short or damaged is answered by its AEN/SAEN.

## Users and permissions
| Permission / role | Can |
|---|---|
| `br.transfer.view` | DG, ADG, CE, ACE, DEN, AEN, SAEN (read-only list and detail; added 2026-12-24) |
| `br.transfer.request` | SSAE, SK |
| `br.transfer.order` | AEN, SAEN, DEN, CE, ACE; which of them orders depends on the two stores. They also write the request of a store under them that is not live (13.99) |
| `br.transfer.dispatch` / `br.transfer.receive` | SK, SSAE of the respective office |
| `br.transfer.inspect` | receiving SSAE (when inspection on) |
| `br.transfer.inspect_approve` | AEN, SAEN, DEN; only the posts in the master setting `br.transfer.inspect_approver_posts` (default `AEN,SAEN`) may use it, never the report's writer |

## Entities
TransferRequest(+Line), TransferOrderInfo (one per core transfer document, 13.6: with TransferOrderLine per item), TransferInspection. Full columns: `docs/DATABASE.md`.

## Who orders (13.6)
One function decides: `services_who.who_orders(source, destination)`.

| The two stores have | Who orders |
|---|---|
| the same AEN/SAEN | that AEN or SAEN |
| another AEN/SAEN, the same DEN | the DEN |
| another DEN, the same zone | the CE (or ACE) |
| East and West | the CE (or ACE) of the zone that sends |

A request starts with the AEN/SAEN of the asking store. When nothing is found under them, they send it on ("pass on"): to the DEN, then the CE, then the CE of the other zone, who sees it only then. All their names are printed on the challan.

## Workflow
```mermaid
stateDiagram-v2
  [*] --> REQUESTED
  REQUESTED --> REQUESTED: sent on to the next officer
  REQUESTED --> REJECTED
  REQUESTED --> ORDERED: the officer over both stores
  ORDERED --> READY: items ready, carrier named, code sent to the sending SSAE
  READY --> ORDERED: "not my instruction"
  READY --> IN_TRANSIT: right code, challan and gate pass
  IN_TRANSIT --> INSPECTION: only when asked for
  IN_TRANSIT --> CLOSED: receiving store not live, signed challan attached
  INSPECTION --> RETURNED: all refused
  INSPECTION --> RECEIVED
  IN_TRANSIT --> RECEIVED: all correct, nobody approves
  IN_TRANSIT --> SHORTAGE: some short or damaged
  SHORTAGE --> CLOSED: AEN/SAEN of the receiving store agrees, written off
  SHORTAGE --> RECEIVED: counted again, all found
```

## Business rules
1. Availability finder: offices in the caller's scope only. Spare quantity = unrestricted − reorder level (never negative). Sorted by spare quantity, then by distance (straight line between office coordinates; an office without its own place stands at its station, as on the map).
2. Only live stores are offered and can send. An order takes the same lock as every stock out of the sending store, so the last piece is never promised twice (CO-215).
3. The order text defaults to the BR wording (see the challan sample) and is editable. It is printed in the challan remarks.
4. A carrier (employee) is named before the code is asked for. The code goes to the SSAE of the sending store, always: no setting turns it off. A gate pass number is generated if `br.gatepass.on_dispatch`.
5. In transit, stock sits in the core in-transfer state. Each line is counted: good, damaged; short is the rest. The good quantity is stock at once. Short and damaged wait for the AEN/SAEN of the **receiving** store (`docs/modules/approvals.md`) and are written off when they agree. Refused: the store counts again and says why.
6. A store that is not live cannot receive here: the sending store attaches the signed challan and closes the transfer. The items leave the books; the new store counts them in its opening stock. The officer who orders for that store writes the request in its name (`services.stores_to_ask_for`, D-BR-136); a request by a DEN or CE waits for that officer, not for the AEN/SAEN. A live store always asks for itself.
7. Inspection enforcement (off by default): office override, then `br.enforce.inspection_transfer`, plus the value threshold.

## Screens
| Screen | Route | Mockup | API used |
|---|---|---|---|
| Transfer page (workflow strip, finder, active transfers) | /br/transfer | theme.html#transfer | /br/transfer-requests/, /br/transfer-stores/, /br/availability/ |
| Order drawer | drawer | theme.html#transfer → Order | /br/transfer-orders/ |
| Dispatch / receive / inspection forms | /br/transfer/{id} | (form style as #in) | …/otp, …/dispatch, …/deny, …/receive, …/recount, …/close-paper |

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
| `br.transfer.ordered` | both offices SSAE+SK and the officer who ordered (bell, push, SMS without the app) |
| `br.transfer.report_submitted` | APPROVER (the posts of `br.transfer.inspect_approver_posts` above the receiving store) |
| `br.transfer.dispatched` | destination |
| `br.transfer.received` | source, orderer, requester (who asked for the transfer). The person whose store requisition it was asked for gets `br.req.stock_arrived` |
| `br.transfer.shortage` | APPROVER (AEN/SAEN of the receiving store), orderer, receiver, DEN |

## Built in 5.1 (backend)
- One order = one core transfer with one line per place the stock is taken from. Core `create` and `approve` hold the stock (reservation); `dispatch` moves it to the in-transit state; `receive` posts it at the destination. BR writes no ledger rows.
- The orderer needs core's `inventory.transfer.create/approve` and `inventory.adjustment.post`; the two stores' staff need `inventory.transfer.dispatch/receive`. The role templates carry them (D-BR-035).
- An order that waited for the old release step of the In-Charge (stage `WAITING_DISPATCH`, type `br_transfer_dispatch`) can still be answered, or the keeper asks for the code instead.
- Inspection (`inspection_required`): set by the orderer's flag, or by `policy.inspection_required(destination, value)` (office override, system switch, value threshold). Receiving waits for an approved report and cannot exceed `accepted_qty` of the line.
- Difference: stage `SHORTAGE`, approval type `br_transfer_shortage`. Approval writes the short and damaged quantity off in core (`resolve_discrepancy WRITE_OFF`) and closes the order.
- Numbers: requests `TRQ…` (series `br.transfer_request`), order, challan and gate pass from the memo number of the sending store (14.1, `modules/memo_numbers.md`; the gate pass when `br.gatepass.on_dispatch`).

## Built in 5.2 (UI)
`/br/transfer` (`TransferPage`: workflow strip, `FinderCard`, requests, active transfers, `RequestForm`, `OrderDrawer`) and `/br/transfer/:id` (`TransferDetailPage`: timeline, dispatch, inspection, receive, cancel, each shown to the role that holds the permission). The shortage link on a requisition line opens the request form prefilled (`?item=&qty=&office=&requisition=`). Menu: Daily work for dispatchers, Monitoring for order-only posts. Strings: `i18n/{bn,en}/br-transfer.json`. The order wording is always rendered in Bangla (it is printed on the challan).

## Open points
- Asked of BR: the wording of the order text (`br.transfer.order_text_bn`, empty until BR supplies it; a built-in Bangla sentence is used meanwhile).
- Decided 2026-12-22 (D-BR-038): the report is approved by AEN or SAEN (master setting), a refused or partly refused consignment goes back to the source store (stage `RETURNED`, core `RETURN`), only a true shortage is written off. Core transfer routes are closed to store staff (D-BR-037).

## Files of an inspection report (D-BR-097)
Owner type `br_transfer.inspection`, owner id = the transfer order. Added with `br.transfer.inspect` at the receiving store while the inspection is `ASSIGNED`; read with `files.attachment.view` by whoever reaches the receiving store. The report itself stays required text; files are optional.

## The signed challan (13.6)
Owner type `br_transfer.order`, owner id = the order. Added with `br.transfer.dispatch` at the sending store while the transfer is on the way to a store that is not live; read by whoever reaches the sending store.
