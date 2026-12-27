# 17.2: API for the management pages

**Recommended model: opus**, because scope and speed for the whole country. Claude Code: `/model opus`.

## Context
BR P-Way MMS is the material system of Bangladesh Railway for its 49 permanent way stores (SSAE/WAY). The pages have four tabs, filters for zone, DEN and period, and drill down from DEN to store.

## Read first
- `AGENTS.md`: follow it strictly
- `TODO.md`: the rows for this step
- `docs/KPI.md`
- `docs/mockup/theme.html` (DG, ADG, CE ড্যাশবোর্ড)
- `backend/apps/br_dash/selectors.py`
- `backend/apps/br_dash/views.py`

The decisions are already made in `docs/WORKFLOW.md`. Do not ask for them again and do not change them.

## Carried over (do first)
Run `make due PHASE=17.2`. Close every listed row; its "done when" is an acceptance criterion of this step. Known when this was planned: none.

## Task
1. Endpoints for summary, stock and supply, speed of work, comparison, each with zone, DEN and 6 or 12 months. The answer holds raw numbers, targets and levels; words and rounding are done on the screen.
2. Needs attention: returns not submitted, stores at risk, purchase requisitions over 90 days, each with the list behind it. CE also gets waiting decisions.
3. Remind button: one message a day per DEN and month, logged, for DG, ADG and CE.
4. Roles: DG and ADG all stores, CE own zone, DEN own division, others 403. Office scope from `br_org.selectors`, filters only narrow it.
5. Cache per role area and filter until the nightly run or a new decision. Remove the old HQ dashboard type.

## Do not
- Do not edit or delete a migration, and do not reset a database to get past an error.
- Do not write rules in views or components. They belong in the services named above.

## Acceptance criteria
- [ ] Scope tests: CE East cannot get West by any filter; DEN gets no country figure
- [ ] Each endpoint answers in under 300 ms with 49 stores and 24 months, at most 12 queries
- [ ] The same KPI is equal on the DG, CE and DEN page for the same area (test)
- [ ] Second reminder on the same day is refused with a clear text
- [ ] Tests exist for every new service function and endpoint, including office scope and refused roles
- [ ] Every new user action has a Playwright test in `frontend/e2e/`, or this step changes nothing a user sees
- [ ] Labels exist in Bangla and English

## Completion protocol (required, in this order; see AGENTS.md)
1. `make ci`. Fix and run again until it passes.
2. `make e2e`. Fix and run again until it passes.
3. Manual test in Chrome: run and, where missing, first write the cases in `docs/MANUALS.md` for this step.
4. Check every acceptance criterion against the code, with evidence. Something you cannot finish gets a `CO` row (or `BUG` row) with a target step. It is never only mentioned in the report.
5. Update `docs/API.md`, `docs/modules/br_dash.md`, `TODO.md` and `CHANGELOG.md`. Then `make status-check` and `make status`.
6. Commit `feat(17.2): <summary>` (or `fix`, `chore`) and `git push origin phase/17-management`.

## Finish with
A report: files changed, results of `make ci` and `make e2e`, the table criterion | met | evidence, rows added or closed in `TODO.md`, and small choices you made (also listed under "Decisions to review").
