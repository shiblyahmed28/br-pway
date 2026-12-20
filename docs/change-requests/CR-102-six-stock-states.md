# SI-CR-02: Six stock states

> **Apply in the Smart Inventory repo, not in BR.** Copy this file to the Smart Inventory repo as `docs/change-requests/CR-102.md` and run it with `/change-request` (Claude Code) or paste: *"Execute docs/change-requests/CR-102.md exactly. Follow AGENTS.md."* It is generic product work that BR needs (see BR `docs/DECISIONS.md`).

| Field | Value |
|---|---|
| Requested by | BR P-Way MMS edition (Shibly) |
| Date | 2026-12-17 |
| Status | analysis |
| When | With CR-01 or right after. |
| Area | balances, reservations, transfers, quality inspection |

## Request
Stock quantities must be reported in six states: **unrestricted, reserved, quality inspection, blocked, returns, in transfer** (as in SAP-style reports and BR's pilot current-stock report).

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
1. Make sure balances (or a balance view) expose the six quantities per stock line; reserved from reservations, in transfer from dispatched-not-received transfers, QI from receipts awaiting inspection, blocked from damage/quarantine moves, returns from return receipts pending put-back.
2. State-change postings (to/from blocked, QI, returns) through posting with movement types.
3. Current stock API/report columns for all six; available = unrestricted only.

First check whether the product already does this. If it does, only add the missing tests and record "already supported" in this file.

## Acceptance criteria
- [ ] Each state can be produced and released by a document (tests)
- [ ] Sum of states = on-hand (property test)
- [ ] All existing tests pass; new tests cover every new behaviour
- [ ] Migrations added, none edited; docs updated per the SI AGENTS.md matrix

## Approval
- [ ] Approved by Shibly (date)
