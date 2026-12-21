# BR review: phase 3 (Items and opening stock)

Reviewer: `phase-reviewer` agent, 2026-12-22. Verdict: **PASS WITH FIXES** (no blockers). Fixes below were made in the close commit.

| # | Finding | Status |
|---|---|---|
| S1 | Blank quantity on an unknown pool/grade crashed the save (500) | FIXED + test |
| S2 | Huge quantities/rates gave 500 | FIXED (`too_big` row error) + test |
| S3 | Item creation did not check pool, unit, group codes | FIXED + test |
| S4 | Template wrote floats | FIXED (Decimal); feet-inches in the template stays decimal feet (TODO) |
| S5 | Private core call `design._write_steps` | DEFERRED, TODO (UPSTREAM-004 idea) |
| S6 | Opening figures visible to any office role | FIXED: enter or approve rights required + test |
| S7 | Whole sheet loaded before row limit | FIXED (`islice`) |
| S8 | ft-in display, error states on the opening screen | DEFERRED, TODO |
| S9 | Audit records counts only | DEFERRED, TODO |
| N1, N2, N3, N10 | API.md row, TODO drift, weak asserts, formula injection | FIXED |
| N4-N9 | location setting, rate per grade, locked papers, org filters, check-only on locked | DEFERRED, TODO |

Verified OK by the reviewer: posting only through core with an idempotency key, lock and 409, approval chain, office scope (404), constraints, core untouched, theme tokens.
