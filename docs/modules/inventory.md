# Module: Inventory engine and stock documents

Backend app: `backend/apps/inventory/` · Frontend: `frontend/src/features/inventory/` · Built in: 5.1–5.6, 6.1–6.7 · Status: **ledger tables, protections and defaults built in 5.1** (D-055); posting service next (5.2)

## Purpose
The heart of the system: an immutable ledger, balances per (warehouse, location, item, lot, unit, status), valuation, lots and serialized units with OIDs, the stock documents (opening, stock in, stock out, return, adjustment, status change), transfers with in-transit, reservations, stock enquiry, bin card and reorder events.

## Users and permissions
| Role / permission | Can |
|---|---|
| `inventory.stock.view` / `view_value` | stock enquiry, ledger; values |
| `inventory.opening.post` | opening stock (sensitive) |
| `inventory.stock_in.post`, `stock_out.post`, `return.post` | documents |
| `inventory.adjustment.post`, `status.change`, `transaction.reverse` | corrections (sensitive) |
| `inventory.transfer.create/approve/dispatch/receive` | transfers |
| `inventory.reservation.manage` | manual reservations |

## Entities
InventoryStatus (AVAILABLE, IN_TRANSIT, DAMAGED, QUARANTINED, LOST, EXPIRED, RETURNED, DISPOSED + org-defined; counts_as_stock, available_for_issue), InventoryTransaction (type, state DRAFT/POSTED/REVERSED, number, source document), TransactionLine, InventoryMovement (append-only), InventoryBalance (on_hand, reserved, value), ItemValuation, CostLayer, InventoryLot, InventoryUnit (OID, parent unit, official location, last detected location), InventoryReservation, StockTransfer(+lines), ReorderEvent.
(Full columns: `docs/DATABASE.md`.)

## Workflow
```mermaid
stateDiagram-v2
  [*] --> DRAFT
  DRAFT --> POSTED: post_transaction()
  DRAFT --> CANCELLED
  POSTED --> REVERSED: reverse() creates opposite REVERSAL txn
  note right of POSTED: immutable
```

## Business rules
1. Only `services/posting.py::post_transaction()` writes movements and balances.
2. Locks in order (warehouse, location, item, lot, unit, status); missing balance rows created with ON CONFLICT DO NOTHING.
3. Available = on_hand − reserved; reserved ≤ on_hand (CHECK); no negative stock unless the warehouse setting allows (never serialized).
4. Mutations need an Idempotency-Key; replay returns the first response; same key + different body → 409.
5. Valuation: Weighted Average default, FIFO, Specific; locked after first posting.
6. Serialized lines are qty 1 per unit; LOT items need a lot; issuing a parent unit moves its children.
7. Posting never touches `last_detected_*` fields (hardware only).
8. Reorder evaluation runs after commit; one OPEN event per item+warehouse (partial unique index).

## Screens
| Screen | Route | Mockup | API used |
|---|---|---|---|
| Stock enquiry | /inventory/stock | theme.html#stock | `/stock/` |
| Item stock tab, bin card | /masterdata/items/:id | theme.html#item | `/items/{id}/bin-card/` |
| Ledger viewer | /inventory/movements | list pattern | `/movements/` |
| Opening stock / Stock in / Stock out / Return / Adjustment / Status change | /inventory/<doc> | theme.html#issue | `/opening-stock/`, `/stock-in/`, `/stock-out/`, … |
| Transfers (+ receive screen) | /inventory/transfers | theme.html#issue + #requisition | `/stock-transfers/` |
| Reorder events | /inventory/reorder | list pattern | `/reorder-events/` |

## Integrations / adapters
| Adapter | Interface | Demo | Real (later) |
|---|---|---|---|
| — | | | |

## Transaction types
| Type | Effect | Notes |
|---|---|---|
| OPENING | + on hand | admin only; manual or Excel; once per item+warehouse unless setting allows |
| RECEIPT | + on hand | from supplier/party; GRN (10.3) uses it |
| ISSUE | − on hand (and − reserved when against a reservation) | receiver party required |
| TRANSFER_DISPATCH | − source, + destination's IN_TRANSIT location | |
| TRANSFER_RECEIVE | − IN_TRANSIT, + destination | partial allowed |
| RETURN | + into RETURNED/QUARANTINED, then inspection → STATUS_CHANGE | |
| ADJUSTMENT | ± with reason code | sensitive; approval optional (9.1) |
| AUDIT_ADJUSTMENT | ± from approved physical-audit variance | only from 12.2 |
| STATUS_CHANGE | − from status, + to status, same location | e.g. AVAILABLE → DAMAGED |
| DISPOSAL | − condemned stock | 12.4 |
| REVERSAL | exact negation of a posted transaction | blocked if it would go negative |

## Transfer
```mermaid
stateDiagram-v2
  [*] --> DRAFT
  DRAFT --> APPROVED: approval (optional, 9.1)
  DRAFT --> DISPATCHED
  APPROVED --> DISPATCHED: TRANSFER_DISPATCH
  DISPATCHED --> PARTIALLY_RECEIVED: TRANSFER_RECEIVE
  PARTIALLY_RECEIVED --> RECEIVED
  DISPATCHED --> RECEIVED
  RECEIVED --> CLOSED: discrepancy resolved (write-off LOST or return to source)
  DRAFT --> CANCELLED
  APPROVED --> CANCELLED: releases reservation
```

## As built (5.1, tables and protections only; no API, no screens)
`backend/apps/inventory/`: `models/` (`status.py`, `transaction.py`, `ledger.py`, `guards.py`), `services/defaults.py` (system statuses and reasons per organization), `selectors.py`, `events.py`, `settings_defs.py`, `presence.py`, `seed.py`, migrations `0001_initial` and `0002_ledger_triggers`. Nothing writes movements or balances yet: `services/posting.py::post_transaction()` is 5.2.
- **Statuses** (per organization, `ensure_defaults`): AVAILABLE (counts, issuable), IN_TRANSIT, DAMAGED, QUARANTINED, RETURNED, EXPIRED (count, not issuable), LOST and DISPOSED (do not count). Organizations add their own. **Adjustment reasons**: COUNT_CORRECTION, FOUND, DAMAGE, THEFT, EXPIRY, DATA_ENTRY_ERROR, OTHER, editable list.
- **Transaction states** DRAFT → POSTED → REVERSED, DRAFT → CANCELLED. Lines and header are built while DRAFT; posting is one save (state, `posted_at`, `total_value`). A POSTED row changes once, to REVERSED with `reversed_by`, in one statement. Lines freeze with their header.
- **Database protection** (tests in `apps/inventory/tests/`): no UPDATE or DELETE of a movement; a POSTED transaction is immutable except the reversal link; a draft only is deleted; CHECKs on balances (`reserved >= 0`, `on_hand >= 0` unless `allow_negative`, `reserved <= on_hand` — with negative stock allowed nothing is reserved — and never negative for a serialized unit). `TRUNCATE` is withheld by privilege (`harden_privileges`, DEPLOY.md).
- **Settings and events**: `inventory.allow_negative_stock` (system, organization, warehouse; default off). Event types `inventory.posted` (rule off by default), `inventory.reversed`, `inventory.negative_stock_warning`.
- **Warehouses**: a warehouse or location holding stock cannot be deactivated (409 `has_stock`, through `warehouses.stock_presence`).

## Open points
- `lot_id` / `unit_id` are plain UUIDs until 5.4 (`FUTURE(5.4)`); value columns are filled by valuation in 5.3.
