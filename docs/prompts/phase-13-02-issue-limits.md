# 13.2: Limits per post and item, per issue and per month

**Recommended model: opus**, because the central stock control rule. Claude Code: `/model opus`.

## Context
BR P-Way MMS is the material system of Bangladesh Railway for its 49 permanent way stores (SSAE/WAY). `IssueLimit` works per store and item for direct stock out only (BUG-201). BR wants limits per post and item, for both routes.

## Read first
- `AGENTS.md`: follow it strictly
- `TODO.md`: the rows for this step
- `docs/WORKFLOW.md` (Requisition and limits)
- `backend/apps/br_store/policy.py`
- `backend/apps/br_store/models.py` (IssueLimit)
- `backend/apps/workflow/services/entitlements.py`

The decisions are already made in `docs/WORKFLOW.md`. Do not ask for them again and do not change them.

## Carried over (do first)
Run `make due PHASE=13.2`. Close every listed row; its "done when" is an acceptance criterion of this step. Known when this was planned: BUG-201.

## Task
1. New limit table: store or all stores; person or post (mate, keyman, wayman, other); item or category; quantity per issue; quantity per month. Order of use: person, post and item, post and category. Store value before general value. No limit found means the SSAE decides alone.
2. Used in the month = issued by direct stock out and by requisition, plus approved but not yet collected, minus unused returned. Month by the real date in Dhaka time.
3. One function `check_lines(office, person, lines, at)` returns per line: limit, used, left, over or not, and which rule was used. Requisition, direct stock out and the app all call it. Guard against two papers at once with a row lock.
4. Move the old limits over: they become limits for the post "other" plus all posts of that store. Write in the report how many rows moved.
5. API for the Admin: list, add, copy from store to store, Excel in and out with a check page before saving.

## Do not
- Do not edit or delete a migration, and do not reset a database to get past an error.
- Do not write rules in views or components. They belong in the services named above.

## Acceptance criteria
- [ ] BUG-201 closed with a test for a requisition above the per-issue and above the monthly limit
- [ ] A direct stock out uses up the same monthly figure as a requisition (test)
- [ ] Two papers at the same moment cannot both use the last free quantity (concurrency test)
- [ ] Example from the workflow (mate 200 and 800, keyman 50 and 150) is a test
- [ ] Tests exist for every new service function and endpoint, including office scope and refused roles
- [ ] Every new user action has a Playwright test in `frontend/e2e/`, or this step changes nothing a user sees
- [ ] Labels exist in Bangla and English

## Completion protocol (required, in this order; see AGENTS.md)
1. `make ci`. Fix and run again until it passes.
2. `make e2e`. Fix and run again until it passes.
3. Manual test in Chrome: run and, where missing, first write the cases in `docs/MANUALS.md` for this step.
4. Check every acceptance criterion against the code, with evidence. Something you cannot finish gets a `CO` row (or `BUG` row) with a target step. It is never only mentioned in the report.
5. Update `docs/modules/br_store.md`, `docs/DATABASE.md`, `docs/API.md`, `TODO.md` and `CHANGELOG.md`. Then `make status-check` and `make status`.
6. Commit `feat(13.2): <summary>` (or `fix`, `chore`) and `git push origin phase/13-workflow`.

## Finish with
A report: files changed, results of `make ci` and `make e2e`, the table criterion | met | evidence, rows added or closed in `TODO.md`, and small choices you made (also listed under "Decisions to review").
