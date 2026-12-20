# SI-CR-01: Stock pool and grade dimensions on the ledger

> **Apply in the Smart Inventory repo, not in BR.** Copy this file to the Smart Inventory repo as `docs/change-requests/CR-101.md` and run it with `/change-request` (Claude Code) or paste: *"Execute docs/change-requests/CR-101.md exactly. Follow AGENTS.md."* It is generic product work that BR needs (see BR `docs/DECISIONS.md`).

| Field | Value |
|---|---|
| Requested by | BR P-Way MMS edition (Shibly) |
| Date | 2026-12-17 |
| Status | analysis |
| When | After the SI phase that builds the inventory ledger and stock documents (before any stock data exists if possible). |
| Area | inventory ledger, balances, stock documents |

## Request
A stock line must be identified by warehouse + item + **pool** + **grade** (+ location/lot as SI already does). *Pool* is a configurable bucket the organisation uses for purpose-based holdings (e.g. Imprest, Petty, Relief Train). *Grade* is the condition (e.g. New, Second-hand, Unserviceable). The same item can be held in several pools and grades.

## Impact analysis (the agent fills this in before writing code)
| Area | Affected | Detail |
|---|---|---|
| Modules | | |
| Database / migrations | | |
| API endpoints | | |
| Screens | | |
| Tests | | |
| Docs to update | | |

**Risk:** … **Effort:** S / M / L

## Task
1. Masters `StockPool(code, name_bn, name_en, color, active, sort)` and `StockGrade(code, name_bn, name_en, value_factor, active, sort)` per organisation, with a default pool and default grade so organisations that don't use them see no change.
2. Add `pool` and `grade` (non-null, default = org defaults) to ledger entries, balances, document lines, reservations and transfers; include them in the balance uniqueness key and in the posting service signature.
3. Optional per-item allowed pools (`ItemPool` M2M); posting rejects a disallowed pool when the item has a list.
4. Pool move document type (out of one pool, into another, same warehouse) through normal posting.
5. Reports and APIs accept `pool`/`grade` filters; UI shows them only when the org has more than one active pool/grade (setting).
6. Data migration: existing rows get the defaults.

First check whether the product already does this. If it does, only add the missing tests and record "already supported" in this file.

## Acceptance criteria
- [ ] Posting the same item into two pools creates two balance rows (test)
- [ ] Negative-stock check is per pool+grade (test)
- [ ] Orgs with only defaults see no new columns in UI (test)
- [ ] Ledger property tests still pass
- [ ] All existing tests pass; new tests cover every new behaviour
- [ ] Migrations added, none edited; docs updated per the SI AGENTS.md matrix

## Approval
- [ ] Approved by Shibly (date)
