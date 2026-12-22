# Module: Store work

Backend app: `backend/apps/br_store/` · Frontend: `frontend/src/features/br-store/` · Built in: Phase 4 · Status: see TODO.md

## Purpose
Day-to-day store work in an SSAE/WAY: direct stock out (the main real-life flow), stock in (against PR, from project/contract, recovered material, direct), issue against requisitions (office or mobile), return of unused items, recovered material linked to an issue, damage write-off, moving stock between pools, and physical audit. It also holds the store settings: In-Charge enforcement, inspection enforcement, issue limits with escalation tiers, and work types.

## Users and permissions
| Permission / role | Can |
|---|---|
| `br.store.issue` | direct out, issue against requisition (SK, SSAE) |
| `br.store.receive` | stock in, return, recovered (SK, SSAE) |
| `br.store.approve` | In-Charge approvals (SSAE) |
| `br.store.damage` / `br.store.pool_move` | create (SK, SSAE); approvals by chain |
| `br.audit.*` | physical audit |
| `br.settings.manage` | store settings (Admin) |
| `br.stock.view` | current stock (all roles, scoped) |

## Entities
OfficeEnforcement, IssueLimit, WorkType, BrIssueInfo, RecoveryLink, SourceBatch, PoolTransfer, AuditSheet/Line. Postings use core stock documents. Full columns: `docs/DATABASE.md`.

## Workflow
```mermaid
flowchart LR
  A[SK builds direct out] --> B{In-Charge enforced for DIRECT_OUT at this office?}
  B -- yes --> C[SSAE approves / sends back / rejects]
  B -- no --> D
  C --> D{each line within limit?}
  D -- within --> E[OTP to issuer] --> F[post now, challan no]
  D -- over --> G[split into child doc] --> H[tier chain: AEN/SAEN, then DEN if over x3] --> E2[OTP] --> F2[post, same challan series]
```

## Business rules
1. Enforcement resolution: office override for the transaction type, then the system default `br.enforce.incharge_<txn>`. TXN types: `REQ_ISSUE`, `DIRECT_OUT`, `DIRECT_IN`, `OPENING`, `DAMAGE`, `AUDIT_ADJ`, `RETURN`, `TRANSFER_DISPATCH`, `POOL_MOVE`.
2. Issue limit check per line: office + item limit, then office + pool limit. Per-issue and per-month quantity/value. Tiers `over_factor` → resolver. Lines within the limit never wait for over-limit lines; the over-limit lines move to a child document (`split_parent_id`).
3. Posting is through core posting only. No negative stock. Reserved quantity is held while a document waits for approval.
4. Every issue gets a challan number (`br.challan` series) at posting. Over-limit child documents get their own challan number when posted.
5. Direct out needs: receiver (gang member / employee / office use), work type, line side, km from–to (optional for office use), description (goes to B.R.E/1730 "To what work issued").
6. When recovered material is expected, the issue shows a "recovery due" badge until a recovered receipt (grade S/H or U/S, pool SAR by default) is linked or the SSAE closes it.
7. Stock-in variants: `AGAINST_PR` (links PR lines), `PROJECT` / `CONTRACT` / `SECTION_REHAB` (creates or uses a SourceBatch, pool SAR), `RECOVERED` (links an issue), `DIRECT`. Unit rate is required when `br.stock_in.rate_required` is on. Attachments use core files.
8. Return of unused items references the original issue line. The return quantity is at most issued minus already returned.
9. Damage write-off and audit adjustments move stock to the blocked state and post the write-off only after the chain approves.
10. Pool move posts out of one pool and into another in the same office, with its own challan number.

## Screens
| Screen | Route | Mockup | API used |
|---|---|---|---|
| Direct stock out wizard | /br/out | theme.html#out | /br/direct-out/ |
| Stock in | /br/in | theme.html#in | /br/stock-in/ |
| Requisitions inbox + detail | /br/requisitions | theme.html#reqs | /br/requisitions/ |
| Return / recovered / damage tabs | /br/returns | theme.html#returns | /br/returns/ … |
| Physical audit | /br/audit | theme.html#audit | /br/audits/ |
| Current stock (6 states) | /br/stock | theme.html#stock | /br/stock/ |
| Approvals inbox (monitoring) | /br/approvals | theme.html#approvals | /br/approvals/inbox/ |
| Store settings | /br/settings (Enforcement, Limits, Chains, Work types) | theme.html#settings | /br/store-settings/ |

## Settings (core settings registry)
| Key | Default | Meaning |
|---|---|---|
| `br.enforce.incharge_<txn>` | true for all except RETURN | In-Charge approval default |
| `br.enforce.inspection_transfer` | false | inspection default |
| `br.inspection.min_value` | 500000 | inspect only above value (when on) |
| `br.approver.subdiv` | `either` | AEN / SAEN / either |
| `br.chain.over_limit` | tiers from IssueLimit | escalation |
| `br.chain.damage` | `[office_in_charge, sub_division]` |  |
| `br.chain.audit_adj` | `[office_in_charge, sub_division]` |  |
| `br.stock_in.rate_required` | true | unit rate mandatory |

## Built in 4.1 (store settings)
- **Tables** (`docs/DATABASE.md`): `OfficeEnforcement`, `IssueLimit`, `WorkType`.
- **`br_store/policy.py`** (pure decisions plus thin fetchers): `incharge_required(office, txn)`, `inspection_required(office, value)`, `limit_for(office, item, pool)`, `check_line(office, item, pool, qty, value, month_used)` -> `{status: within|over, factor, tier_resolvers}`, `chain_for(doc_type, office)`.
  - An office's answer wins; a null answer follows the system default (`br.enforce.incharge_<txn>`). Inspection is the row `transfer_receive`; it applies only above `br.inspection.min_value` (0: every transfer; an unknown value is inspected).
  - The item's own limit beats its pool's limit. The factor is the worst of per-issue and per-month, by quantity and value. A tier applies when the factor is above its `over_factor`, so the chain grows with the excess (x1.5: AEN/SAEN; x4: AEN/SAEN then DEN). A limit of 0 allows nothing. A line within its limit is never held by another line.
  - `chain_for` reads `br.chain.<type>` (`opening`, `damage`, `audit_adj`, `over_limit`) and puts `office_in_charge` first or takes it out by the store's own In-Charge answer. Opening stock (3.4) now uses it, so a per-store override works there.
  - `br.approver.subdiv` (`aen`/`saen`/`either`) is read by the `sub_division` resolver (`br_org/approvals.py`): one post or any of the two.
- **Screen** `/br/settings/store` (menu: Administration > Store settings): enforcement switches with a per-store overrides table, issue limits per store (add, edit, remove, copy to other stores), approval chains (add, remove, reorder steps; AEN/SAEN/either), work types (add, switch off). The monthly return, OTP and number series sections point to their own settings.
- **Seeds**: six work types (configuration, kept on reset); the Cumilla demo limit on the elastic rail clip: 500 per issue, 4000 per month, tiers x1 AEN/SAEN and x3 DEN.
- Every change writes an audit entry with old and new values (`br_store.override.*`, `br_store.limit.*`, `br_store.work_type.saved`, and core's `settings.value.changed` for switches, chains and the approver).

## Events (notification catalogue)
| Event code | Default recipients |
|---|---|
| `br.direct_out.submitted` | approver |
| `br.direct_out.approval_needed` | approver |
| `br.direct_out.posted` | requester (SMS), SSAE |
| `br.req.created` | SSAE, SK |
| `br.req.approved` / `rejected` / `sent_back` | requester |
| `br.req.ready` | requester |
| `br.recovery.due` | SK (after N days) |
| `br.damage.submitted` | approver |

## Integrations / adapters
| Adapter | Interface | Demo | Real (later) |
|---|---|---|---|
| Barcode scanner | core identification | camera / keyboard wedge | — |

## Open points
- Gate pass for direct out is optional (button on the success screen).
