# SI-CR-04: Role scope by org-unit subtree with auto-include

> **Apply in the Smart Inventory repo, not in BR.** Copy this file to the Smart Inventory repo as `docs/change-requests/CR-104.md` and run it with `/change-request` (Claude Code) or paste: *"Execute docs/change-requests/CR-104.md exactly. Follow AGENTS.md."* It is generic product work that BR needs (see BR `docs/DECISIONS.md`).

| Field | Value |
|---|---|
| Requested by | BR P-Way MMS edition (Shibly) |
| Date | 2026-12-17 |
| Status | analysis |
| When | If not already provided by SI phase 1/2 — verify first. |
| Area | rbac, effective_scope |

## Request
A role's warehouse scope can be 'all warehouses under org unit X', automatically including warehouses created later, plus explicit extra/excluded warehouses.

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
1. Verify current behaviour; if supported, only add tests.
2. Otherwise: scope mode `SUBTREE(org_unit, include_new=True)` + `extra`/`exclude` lists in role assignment; `effective_scope()` resolves it; cache invalidation on org-unit tree changes.

First check whether the product already does this. If it does, only add the missing tests and record "already supported" in this file.

## Acceptance criteria
- [ ] New warehouse under the subtree is visible without editing the role (test)
- [ ] Excluded warehouse never visible (test)
- [ ] All existing tests pass; new tests cover every new behaviour
- [ ] Migrations added, none edited; docs updated per the SI AGENTS.md matrix

## Approval
- [ ] Approved by Shibly (date)
