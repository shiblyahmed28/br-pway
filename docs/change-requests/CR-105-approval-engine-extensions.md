# SI-CR-05: Approval engine: resolvers, thresholds, overrides, optional first step

> **Apply in the Smart Inventory repo, not in BR.** Copy this file to the Smart Inventory repo as `docs/change-requests/CR-105.md` and run it with `/change-request` (Claude Code) or paste: *"Execute docs/change-requests/CR-105.md exactly. Follow AGENTS.md."* It is generic product work that BR needs (see BR `docs/DECISIONS.md`).

| Field | Value |
|---|---|
| Requested by | BR P-Way MMS edition (Shibly) |
| Date | 2026-12-17 |
| Status | analysis |
| When | Verify against SI phase 9 (workflow); extend if missing. |
| Area | workflow/approvals |

## Request
Approval chains per document type with steps resolved at runtime by **pluggable resolvers**, tier thresholds by quantity or value, per-warehouse overrides, and an optional first step that can be switched on/off per warehouse and transaction type.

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
1. Resolver registry: `register_resolver(code, fn(document) -> list[user])` so editions add their own (BR adds office_in_charge, sub_division, division, zone).
2. Chain definition = list of steps `{resolver, min_amount?, min_qty_factor?}` from settings per document type, with per-warehouse override.
3. 'Any one of N' and 'all of N' step modes.
4. Document splitting support: a document can spawn a child document for lines needing a different chain (API helper).
5. Approver inbox API across document types.

First check whether the product already does this. If it does, only add the missing tests and record "already supported" in this file.

## Acceptance criteria
- [ ] Custom resolver registered from another app is used (test)
- [ ] Threshold selects the right chain (test)
- [ ] Per-warehouse override wins (test)
- [ ] All existing tests pass; new tests cover every new behaviour
- [ ] Migrations added, none edited; docs updated per the SI AGENTS.md matrix

## Approval
- [ ] Approved by Shibly (date)
