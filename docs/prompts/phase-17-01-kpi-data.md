# 17.1: KPI data per store and month

**Recommended model: opus**, because the figures top management will quote. Claude Code: `/model opus`.

## Context
BR P-Way MMS is the material system of Bangladesh Railway for its 49 permanent way stores (SSAE/WAY). `docs/KPI.md` defines eight KPIs and their trends. Daily snapshots exist, monthly figures do not.

## Read first
- `AGENTS.md`: follow it strictly
- `TODO.md`: the rows for this step
- `docs/KPI.md`
- `docs/WORKFLOW.md` (Top management dashboards)
- `backend/apps/br_dash/`
- `backend/apps/br_reports/reports_stock.py`
- `backend/apps/br_store/models.py`
- `backend/apps/br_purchase/models.py`

The decisions are already made in `docs/WORKFLOW.md`. Do not ask for them again and do not change them.

## Carried over (do first)
Run `make due PHASE=17.1`. Close every listed row; its "done when" is an acceptance criterion of this step. Known when this was planned: none.

## Task
1. Critical flag on items (Admin). While none is set, every item with a reorder level counts.
2. Table `MonthlyKpi`: store, month, parts of every KPI as numerator and denominator (never only the percentage), received and issued value, months of stock per critical item in a second table. Filled every night for the running month and fixed five days after month end; a late entry or a re-opened month marks it for a new calculation.
3. One module `backend/apps/br_dash/kpi.py` with one function per KPI, exactly as in `docs/KPI.md`. Upward sums use numerators and denominators.
4. Targets and warning levels as settings. Live stores only; stores not started are counted apart.
5. Command to calculate past months and a check command that compares ten random figures with the slow way straight from the ledger.

## Do not
- Do not edit or delete a migration, and do not reset a database to get past an error.
- Do not write rules in views or components. They belong in the services named above.

## Acceptance criteria
- [ ] Hand-calculated example with three stores and two months as a test for every KPI
- [ ] Sum over DENs equals the zone, sum over zones equals the country, for every KPI (test)
- [ ] A late entry changes the right month only (test)
- [ ] The check command finds no difference on the seeded data
- [ ] Tests exist for every new service function and endpoint, including office scope and refused roles
- [ ] Every new user action has a Playwright test in `frontend/e2e/`, or this step changes nothing a user sees
- [ ] Labels exist in Bangla and English

## Completion protocol (required, in this order; see AGENTS.md)
1. `make ci`. Fix and run again until it passes.
2. `make e2e`. Fix and run again until it passes.
3. Manual test in Chrome: run and, where missing, first write the cases in `docs/MANUALS.md` for this step.
4. Check every acceptance criterion against the code, with evidence. Something you cannot finish gets a `CO` row (or `BUG` row) with a target step. It is never only mentioned in the report.
5. Update `docs/KPI.md`, `docs/modules/br_dash.md`, `docs/DATABASE.md`, `TODO.md` and `CHANGELOG.md`. Then `make status-check` and `make status`.
6. Commit `feat(17.1): <summary>` (or `fix`, `chore`) and `git push origin phase/17-management`.

## Finish with
A report: files changed, results of `make ci` and `make e2e`, the table criterion | met | evidence, rows added or closed in `TODO.md`, and small choices you made (also listed under "Decisions to review").
