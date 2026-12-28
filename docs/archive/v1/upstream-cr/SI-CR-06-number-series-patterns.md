# SI-CR-06: Number series with custom patterns and Bangla digits

> **Apply in the Smart Inventory repo, not in BR.** Copy this file to the Smart Inventory repo as `docs/change-requests/CR-106.md` and run it with `/change-request` (Claude Code) or paste: *"Execute docs/change-requests/CR-106.md exactly. Follow AGENTS.md."* It is generic product work that BR needs (see BR `docs/DECISIONS.md`).

| Field | Value |
|---|---|
| Requested by | BR P-Way MMS edition (Shibly) |
| Date | 2026-12-17 |
| Status | analysis |
| When | Any time. |
| Area | settings_registry NumberSeries |

## Request
Document numbers follow organisation patterns, e.g. `REQ/{YYYY}/{MM}/{DD}/{####}` and government file numbers `৫৪.০১.০০০০.২০৭.৫৩.{###}.{YY}`, optionally rendered with Bangla digits, unique under concurrency, resettable per year/month.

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
1. Pattern tokens `{YYYY} {YY} {MM} {DD} {#…}` + literal text; reset policy (never/yearly/monthly); per-warehouse series option; `digits: latin|bangla` for display (stored canonical latin).
2. Concurrency-safe allocation (row lock / sequence).

First check whether the product already does this. If it does, only add the missing tests and record "already supported" in this file.

## Acceptance criteria
- [ ] 100 parallel allocations → no duplicates (test)
- [ ] Bangla rendering test
- [ ] All existing tests pass; new tests cover every new behaviour
- [ ] Migrations added, none edited; docs updated per the SI AGENTS.md matrix

## Approval
- [ ] Approved by Shibly (date)
