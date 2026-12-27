# 13.5: Stock in, real date and late entry

**Recommended model: opus**, because decides which month a figure belongs to. Claude Code: `/model opus`.

## Context
BR P-Way MMS is the material system of Bangladesh Railway for its 49 permanent way stores (SSAE/WAY). Stock in exists. AEN/SAEN approval must always apply, and the return must use the real date (BUG-204).

## Read first
- `AGENTS.md`: follow it strictly
- `TODO.md`: the rows for this step
- `docs/WORKFLOW.md` (Stock in, Real date and late entry)
- `backend/apps/br_store/services_in.py`
- `backend/apps/br_reports/lock.py`
- `backend/apps/br_reports/bre1730.py`
- `backend/apps/inventory/services/posting.py`

The decisions are already made in `docs/WORKFLOW.md`. Do not ask for them again and do not change them.

## Carried over (do first)
Run `make due PHASE=13.5`. Close every listed row; its "done when" is an acceptance criterion of this step. Known when this was planned: BUG-204.

## Task
1. Kinds, papers, rate rules and waiting state as in the workflow. SSAE checks (skipped if the SSAE entered it), then AEN/SAEN approves, sends back or rejects. AEN/SAEN cannot change the quantity. The approval can be switched per store and kind.
2. Every paper that moves stock has a real date and an entry date. Monthly return, reports, limits and KPIs use the real date. The ledger keeps both.
3. Late entry: future date refused; older than 3 days needs a reason; refused if stock would be negative on any day since. If the month is already submitted, it posts in the current month with the remark "late entry, <date>", in Bangla on the return.
4. The balance on any past day comes from one function, used by the check above and by reports.

## Do not
- Do not edit or delete a migration, and do not reset a database to get past an error.
- Do not write rules in views or components. They belong in the services named above.

## Acceptance criteria
- [ ] BUG-204 closed: received 29 November, entered 2 December, November open: it counts in November
- [ ] The same with November submitted: it counts in December with the remark
- [ ] A back-dated issue that would make an earlier day negative is refused with the day named
- [ ] Stock waiting for approval cannot be issued
- [ ] Tests exist for every new service function and endpoint, including office scope and refused roles
- [ ] Every new user action has a Playwright test in `frontend/e2e/`, or this step changes nothing a user sees
- [ ] Labels exist in Bangla and English

## Completion protocol (required, in this order; see AGENTS.md)
1. `make ci`. Fix and run again until it passes.
2. `make e2e`. Fix and run again until it passes.
3. Manual test in Chrome: run and, where missing, first write the cases in `docs/MANUALS.md` for this step.
4. Check every acceptance criterion against the code, with evidence. Something you cannot finish gets a `CO` row (or `BUG` row) with a target step. It is never only mentioned in the report.
5. Update `docs/modules/br_store.md`, `docs/modules/br_reports.md`, `docs/DATABASE.md`, `docs/API.md`, `TODO.md` and `CHANGELOG.md`. Then `make status-check` and `make status`.
6. Commit `feat(13.5): <summary>` (or `fix`, `chore`) and `git push origin phase/13-workflow`.

## Finish with
A report: files changed, results of `make ci` and `make e2e`, the table criterion | met | evidence, rows added or closed in `TODO.md`, and small choices you made (also listed under "Decisions to review").
