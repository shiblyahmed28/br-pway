# SI-CR-03: Unit display formats (feet-inches)

> **Apply in the Smart Inventory repo, not in BR.** Copy this file to the Smart Inventory repo as `docs/change-requests/CR-103.md` and run it with `/change-request` (Claude Code) or paste: *"Execute docs/change-requests/CR-103.md exactly. Follow AGENTS.md."* It is generic product work that BR needs (see BR `docs/DECISIONS.md`).

| Field | Value |
|---|---|
| Requested by | BR P-Way MMS edition (Shibly) |
| Date | 2026-12-17 |
| Status | analysis |
| When | Any time after master data. |
| Area | masterdata UOM, quantity inputs, reports |

## Request
Some units are stored as decimals but entered and printed in a compound format — rails in running **feet-inches** (`712′-6″`).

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
1. `UnitOfMeasure.display_format` (`decimal` default, `ft-in`).
2. Shared parse/format helpers (backend + frontend) accepting `712'-6"`, `712-6`, `712.5`; output `712′-6″` (Bangla digits in Bangla).
3. Quantity inputs, tables, PDFs and Excel use the formatter.

First check whether the product already does this. If it does, only add the missing tests and record "already supported" in this file.

## Acceptance criteria
- [ ] Round-trip tests for parse/format
- [ ] Quantity input accepts ft-in for such units
- [ ] All existing tests pass; new tests cover every new behaviour
- [ ] Migrations added, none edited; docs updated per the SI AGENTS.md matrix

## Approval
- [ ] Approved by Shibly (date)
