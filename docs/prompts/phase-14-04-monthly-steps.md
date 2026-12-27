# 14.4: Draft, check, submit, lock, re-open

**Recommended model: sonnet**, because the flow exists, dates and people are adjusted. Claude Code: `/model sonnet`.

## Context
BR P-Way MMS is the material system of Bangladesh Railway for its 49 permanent way stores (SSAE/WAY). Monthly returns are drafted, submitted and locked today. Dates, reminder and re-open rules must follow the workflow.

## Read first
- `AGENTS.md`: follow it strictly
- `TODO.md`: the rows for this step
- `docs/WORKFLOW.md` (Monthly steps)
- `backend/apps/br_reports/services.py`
- `backend/apps/br_reports/lock.py`
- `backend/apps/br_reports/tasks.py`

The decisions are already made in `docs/WORKFLOW.md`. Do not ask for them again and do not change them.

## Carried over (do first)
Run `make due PHASE=14.4`. Close every listed row; its "done when" is an acceptance criterion of this step. Known when this was planned: none.

## Task
1. Draft on the 1st, keeper checks, SSAE submits. Due on the 20th, reminders from 5 days before, daily. After the due day the state is "not submitted" and the return can still be sent.
2. On submit: lock the month, store the PDF and Excel as sent, mail them to AEN/SAEN, DEN, CE and HQ (setting).
3. Only the DEN re-opens, with a reason. A re-opened return keeps every earlier version.
4. Papers waiting for approval with a real date in that month are shown before submitting, with a link. They do not block; after submitting they follow the late entry rule.

## Do not
- Do not edit or delete a migration, and do not reset a database to get past an error.
- Do not write rules in views or components. They belong in the services named above.

## Acceptance criteria
- [ ] A movement in a locked month is refused or moved to the current month as in 13.5
- [ ] Jobs are safe to run twice and catch up after a stopped server
- [ ] Re-open and send again keeps both versions
- [ ] Playwright: check, submit, locked, DEN re-opens
- [ ] Tests exist for every new service function and endpoint, including office scope and refused roles
- [ ] Every new user action has a Playwright test in `frontend/e2e/`, or this step changes nothing a user sees
- [ ] Labels exist in Bangla and English

## Completion protocol (required, in this order; see AGENTS.md)
1. `make ci`. Fix and run again until it passes.
2. `make e2e`. Fix and run again until it passes.
3. Manual test in Chrome: run and, where missing, first write the cases in `docs/MANUALS.md` for this step.
4. Check every acceptance criterion against the code, with evidence. Something you cannot finish gets a `CO` row (or `BUG` row) with a target step. It is never only mentioned in the report.
5. Update `docs/modules/br_reports.md`, `docs/MANUALS.md`, `TODO.md` and `CHANGELOG.md`. Then `make status-check` and `make status`.
6. Commit `feat(14.4): <summary>` (or `fix`, `chore`) and `git push origin phase/14-papers`.

## Finish with
A report: files changed, results of `make ci` and `make e2e`, the table criterion | met | evidence, rows added or closed in `TODO.md`, and small choices you made (also listed under "Decisions to review").
