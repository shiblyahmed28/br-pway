# Module: Warehouse operations

Backend app: `backend/apps/warehouse_ops/` · Frontend: `frontend/src/features/warehouse_ops/` · Built in: 12.1–12.5 · Status: see TODO.md

## Purpose
Putaway suggestions, physical audit / stock verification and cycle counts, damage → condemnation → disposal, and gate passes verified by scan at the gate.

## Users and permissions
| Role / permission | Can |
|---|---|
| `ops.putaway.manage` | putaway rules |
| `ops.audit.create/perform/approve` | physical audits |
| `ops.condemnation.manage/approve`, `ops.disposal.post` | condemnation and disposal (flag `condemnation`) |
| `ops.gatepass.create/approve/verify` | gate passes (flag `gate_pass`) |

## Entities
PutawayRule (priority, criteria, target, strategy), PutawayDecision (suggested vs actual, override reason); StockAudit (scope, blind option), StockAuditAssignment, StockAuditLine (expected, counted, variance, recount, approved), CycleCountPlan; CondemnationBoard/Proposal/Item, DisposalLot, Disposal (method, buyer, proceeds); GatePass (+ lines, returnable, driver, vehicle), GatePassScan.
(Full columns: `docs/DATABASE.md`.)

## Workflow
```mermaid
stateDiagram-v2
  direction LR
  state "Physical audit" as PA {
    [*] --> PLANNED
    PLANNED --> IN_PROGRESS: expected list snapshotted
    IN_PROGRESS --> COUNTED
    COUNTED --> IN_PROGRESS: recount
    COUNTED --> SUBMITTED
    SUBMITTED --> APPROVED
    SUBMITTED --> IN_PROGRESS: rejected
    APPROVED --> POSTED: AUDIT_ADJUSTMENT
    POSTED --> CLOSED
  }
```

## Business rules
1. Variances post as AUDIT_ADJUSTMENT only after approval; movements after the snapshot are taken into account (no false variance).
2. Putaway override without a reason is rejected; hard-capacity locations are skipped.
3. Condemnation needs all board members (ALL_REQUIRED); disposal posts DISPOSAL and records proceeds.
4. Gate pass: unapproved passes cannot be verified; an item not on the pass → MISMATCH + notification; returnable passes track return and overdue.

## Screens
| Screen | Route | Mockup | API used |
|---|---|---|---|
| Putaway rules (+ test a rule) | /ops/putaway | theme.html#settings | `/putaway-rules/`, `/putaway/suggest/` |
| Physical audits (plan, count on phone, variance, approve) | /ops/audits | theme.html#scan + #reports | `/stock-audits/` |
| Condemnation & disposal | /ops/condemnation | theme.html#requisition | `/condemnations/`, `/disposals/` |
| Gate passes + guard screen (phone) | /ops/gate-passes, /gate | theme.html#scan | `/gate-passes/` |

## Integrations / adapters
| Adapter | Interface | Demo | Real (later) |
|---|---|---|---|
| — | | | |

## Open points
- none
