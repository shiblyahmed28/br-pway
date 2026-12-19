# Module: Approvals, requisitions, entitlements, custody

Backend app: `backend/apps/workflow/` · Frontend: `frontend/src/features/workflow/` · Built in: 9.1–9.6 · Status: see TODO.md

## Purpose
A generic approval engine reused by every document type; requisitions with entitlement rules, reservation on approval, issue against the requisition at a collection slot with handover confirmation; custody of returnable items issued to people.

## Users and permissions
| Role / permission | Can |
|---|---|
| `workflow.requisition.create/view` | own requisitions |
| `workflow.requisition.approve` | act on approval steps |
| `workflow.requisition.issue` | issue against requisitions |
| `workflow.requisition.view_all` | all requisitions in scope |
| `workflow.approval.manage` | design approval chains |
| `workflow.entitlement.manage` | entitlement rules |
| `workflow.custody.manage` | custody register |

## Entities
ApprovalWorkflow (document type, priority, conditions), ApprovalStep (order, mode ANY_ONE/ALL_REQUIRED/MIN_N_OF_M, n), step roles/users, ApprovalInstance (resolved approvers snapshot), ApprovalAction (APPROVE/REJECT/RETURN/DELEGATE, comment); Requisition (+ lines requested/approved/issued/returned), EntitlementRule (who × what × qty per period × mode WARN/BLOCK/EXTRA_APPROVAL), CollectionSlot, HandoverConfirmation (OTP/PIN/signature), CustodyRecord.
(Full columns: `docs/DATABASE.md`.)

## Approval engine (built in 9.1)
A document type registers itself (`adjustment`, `transfer` so far) with what the engine needs: warehouse, value,
categories, who wrote it, its approve and write permissions, and what to do when approved, rejected or returned.

| Rule | |
|---|---|
| Chain | the active one with the lowest `priority` whose conditions all hold; none: 422 `no_approval_workflow`, or approved at once with `workflow.<doc>.auto_approve_if_no_rule` |
| Approvers of a step | named users, holders of named roles, the requester's unit head, and/or everyone who may approve that document; only active members who may approve it in that warehouse. Too few: 422 `no_approver` |
| Completion | any one, every one, or N different people |
| Own work | refused for the requester and all authors unless `workflow.allow_self_approval` |
| Return / reject | need a comment. Return: the document stays a draft. Reject: the document is cancelled |
| Change of the draft | withdraws the waiting approval |
| Delegation | with `workflow.allow_delegation`, to another person who may approve there |
| Reminders | every `workflow.reminder_hours` (hourly job) |

Adjustments and transfers use it when `inventory.adjustment_approval` / `inventory.transfer_approval` is on (D-080).

## Workflow
```mermaid
stateDiagram-v2
  [*] --> DRAFT
  DRAFT --> SUBMITTED
  SUBMITTED --> PENDING_APPROVAL: chain exists
  SUBMITTED --> APPROVED: no approval needed
  PENDING_APPROVAL --> APPROVED: final step done → reserve stock
  PENDING_APPROVAL --> DRAFT: RETURN with comment
  PENDING_APPROVAL --> REJECTED
  APPROVED --> PARTIALLY_ISSUED: ISSUE consumes reservation
  PARTIALLY_ISSUED --> COMPLETED
  APPROVED --> COMPLETED
  APPROVED --> EXPIRED: not collected → release
  PARTIALLY_ISSUED --> EXPIRED
  DRAFT --> CANCELLED
  PENDING_APPROVAL --> CANCELLED
  APPROVED --> CANCELLED: releases reservation
```

## Business rules
1. Approved requisitions reserve stock; the physical issue consumes the reservation; never issue above the approved quantity.
2. Self-approval is blocked unless `workflow.allow_self_approval`.
3. An approver outside the document's warehouse scope cannot act (404).
4. Concurrent approve clicks produce one transition (version + lock).
5. Entitlement BLOCK stops submit; EXTRA_APPROVAL inserts a step; WARN only shows.
6. No matching workflow → error unless `workflow.<doc>.auto_approve_if_no_rule`.
7. Custody opens automatically on ISSUE of a returnable item; overdue items notify the holder and the store; losses need an approved write-off (ADJUSTMENT LOST).
8. A clearance API answers 'does this employee still hold items?' (for HR exit).

## Screens
| Screen | Route | Mockup | API used |
|---|---|---|---|
| Approvals inbox (built 9.2): filter by kind, approve / return / reject with a comment | /approvals | theme.html#requisition | `/approvals/inbox/`, `/approvals/{id}/act/` |
| Approvals card (built 9.2, `components/ApprovalTimeline`): rounds, steps, who answered and who is next, "Ask for approval" | /adjustments/:id, /transfers/:id | theme.html#requisition | `/approvals/document/`, `POST /approvals/` |
| Approval chain designer + "who would approve" (built 9.2) | /admin/approval-workflows | theme.html#roles (editor pattern) | `/approval-workflows/`, `…/preview/` |
| My requisitions / create (mobile-friendly) | /requisitions | theme.html#issue | `/requisitions/` |
| Requisition detail + approval timeline | /requisitions/:id | theme.html#requisition | `/requisitions/{id}/` |
| Store queue + issue against requisition | /requisitions/queue | theme.html#issue | `/requisitions/{id}/issue/` |
| Custody register / My custody | /custody | list pattern | `/custody/` |

## Integrations / adapters
| Adapter | Interface | Demo | Real (later) |
|---|---|---|---|
| OTP delivery | send code | in-app + email (Mailpit) | SMS adapter (13.5) |

## Open points
- none
