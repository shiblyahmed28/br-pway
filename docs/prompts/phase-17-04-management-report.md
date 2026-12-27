# 17.4: Monthly summary by e-mail

**Recommended model: sonnet**, because the mail and PDF parts exist. Claude Code: `/model sonnet`.

## Context
BR P-Way MMS is the material system of Bangladesh Railway for its 49 permanent way stores (SSAE/WAY). Top management may not open the system every day.

## Read first
- `AGENTS.md`: follow it strictly
- `TODO.md`: the rows for this step
- `docs/WORKFLOW.md` (Top management dashboards)
- `docs/KPI.md`
- `backend/apps/br_reports/`
- `backend/apps/br_comms/adapters/email.py`

The decisions are already made in `docs/WORKFLOW.md`. Do not ask for them again and do not change them.

## Carried over (do first)
Run `make due PHASE=17.4`. Close every listed row; its "done when" is an acceptance criterion of this step. Known when this was planned: none.

## Task
1. On the 5th, a two page PDF for the finished month: eight KPIs with change and target, four trends, DEN comparison, needs attention. DG and ADG for the country, CE for the zone. Switch and day in master settings.
2. Same figures and wording as the page. Excel with the comparison attached. The PDFs of the last 24 months can be opened from the page.
3. If returns are still missing on that day, the first line says how many stores are not included.

## Do not
- Do not edit or delete a migration, and do not reset a database to get past an error.
- Do not write rules in views or components. They belong in the services named above.

## Acceptance criteria
- [ ] The PDF figures equal the page (test)
- [ ] Sent once per person and month, also after a restart
- [ ] Page image in the report, Bangla letters correct
- [ ] Tests exist for every new service function and endpoint, including office scope and refused roles
- [ ] Every new user action has a Playwright test in `frontend/e2e/`, or this step changes nothing a user sees
- [ ] Labels exist in Bangla and English

## Completion protocol (required, in this order; see AGENTS.md)
1. `make ci`. Fix and run again until it passes.
2. `make e2e`. Fix and run again until it passes.
3. Manual test in Chrome: run and, where missing, first write the cases in `docs/MANUALS.md` for this step.
4. Check every acceptance criterion against the code, with evidence. Something you cannot finish gets a `CO` row (or `BUG` row) with a target step. It is never only mentioned in the report.
5. Update `docs/modules/br_reports.md`, `docs/MANUALS.md`, `TODO.md` and `CHANGELOG.md`. Then `make status-check` and `make status`.
6. Commit `feat(17.4): <summary>` (or `fix`, `chore`) and `git push origin phase/17-management`.

## Finish with
A report: files changed, results of `make ci` and `make e2e`, the table criterion | met | evidence, rows added or closed in `TODO.md`, and small choices you made (also listed under "Decisions to review").

This was the last step of the phase. Next: `docs/prompts/phase-17-99-audit.md`.
