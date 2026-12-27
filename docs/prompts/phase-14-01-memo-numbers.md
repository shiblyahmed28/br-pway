# 14.1: Memo number management

**Recommended model: opus**, because legal numbers that may never repeat. Claude Code: `/model opus`.

## Context
BR P-Way MMS is the material system of Bangladesh Railway for its 49 permanent way stores (SSAE/WAY). Papers need the official memo number of each store plus a running issue number. A number series exists in core, but no memo parts per store.

## Read first
- `AGENTS.md`: follow it strictly
- `TODO.md`: the rows for this step
- `docs/WORKFLOW.md` (Memo number management)
- `backend/apps/br_reports/challan.py`
- `backend/apps/masterdata/` (number series)
- `docs/mockup/theme.html` (মাস্টার সেটিংস, স্মারক নম্বর)

The decisions are already made in `docs/WORKFLOW.md`. Do not ask for them again and do not change them.

## Carried over (do first)
Run `make due PHASE=14.1`. Close every listed row; its "done when" is an acceptance criterion of this step. Known when this was planned: none.

## Task
1. Per store and kind of paper (challan, gate pass, transfer order, monthly return): format 18 or 22 digits, each part in its own field with its length check, valid from date. Preview in Bangla digits before saving.
2. Issue number after a dot, restarts on 1 January, given inside the posting transaction with a lock. Cancelled numbers stay in the register as cancelled.
3. No two stores share a memo number. A change starts on its date; old papers keep the old number as text.
4. Register page data: number, kind, date, receiver, state, link to the paper. Excel out.
5. A store without memo number cannot go live (closes the CO row from 12.3).

## Do not
- Do not edit or delete a migration, and do not reset a database to get past an error.
- Do not write rules in views or components. They belong in the services named above.

## Acceptance criteria
- [ ] 50 papers at once give 50 different numbers without holes (concurrency test)
- [ ] New year restarts at 1; the year follows Dhaka time (test at 31 December 23:59)
- [ ] The real example `৫৪.০১.০০০০.২০৭.৫৩.০০৩.২৩` can be entered and prints as `৫৪.০১.০০০০.২০৭.৫৩.০০৩.২৩.১`
- [ ] Tests exist for every new service function and endpoint, including office scope and refused roles
- [ ] Every new user action has a Playwright test in `frontend/e2e/`, or this step changes nothing a user sees
- [ ] Labels exist in Bangla and English

## Completion protocol (required, in this order; see AGENTS.md)
1. `make ci`. Fix and run again until it passes.
2. `make e2e`. Fix and run again until it passes.
3. Manual test in Chrome: run and, where missing, first write the cases in `docs/MANUALS.md` for this step.
4. Check every acceptance criterion against the code, with evidence. Something you cannot finish gets a `CO` row (or `BUG` row) with a target step. It is never only mentioned in the report.
5. Update `docs/modules/memo_numbers.md` (new), `docs/DATABASE.md`, `docs/API.md`, `docs/MANUALS.md`, `TODO.md` and `CHANGELOG.md`. Then `make status-check` and `make status`.
6. Commit `feat(14.1): <summary>` (or `fix`, `chore`) and `git push origin phase/14-papers`.

## Finish with
A report: files changed, results of `make ci` and `make e2e`, the table criterion | met | evidence, rows added or closed in `TODO.md`, and small choices you made (also listed under "Decisions to review").
