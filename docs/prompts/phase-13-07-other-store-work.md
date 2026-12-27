# 13.7: Returns, recovery, damage, category move, count, opening stock

**Recommended model: opus**, because many small rules around the same stock. Claude Code: `/model opus`.

## Context
BR P-Way MMS is the material system of Bangladesh Railway for its 49 permanent way stores (SSAE/WAY). All of these exist. Each must follow the table "Other store work" and the rule book of 13.1.

## Read first
- `AGENTS.md`: follow it strictly
- `TODO.md`: the rows for this step
- `docs/WORKFLOW.md` (Other store work)
- `backend/apps/br_store/services_move.py`
- `backend/apps/br_store/services_audit.py`
- `backend/apps/br_store/services_return_request.py`
- `backend/apps/br_items/services_opening.py`
- `docs/mockup/theme.html` (ফেরত ও উদ্ধার, ক্ষতি, মজুদ গণনা)

The decisions are already made in `docs/WORKFLOW.md`. Do not ask for them again and do not change them.

## Carried over (do first)
Run `make due PHASE=13.7`. Close every listed row; its "done when" is an acceptance criterion of this step. Known when this was planned: none.

## Task
1. Unused return: requester asks or keeper enters, SSAE approves, goes back to the same category and condition, and gives back to the monthly limit.
2. Recovery: an issue marked "recovery due" shows expected, unused, S/H, U/S and open quantity. Recovered material is a stock in into S A Return. The SSAE closes an open rest with a reason.
3. Damage or loss with photos: blocked at once, written off after AEN/SAEN. Category move with its own number after AEN/SAEN. Several items per paper for both.
4. Count: keeper counts, SSAE checks, AEN/SAEN approves the differences with a reason per line. Movements during the count are handled as today, with a warning.
5. Opening stock on screen or by Excel, SSAE checks, AEN/SAEN approves, then it is locked and counts as a go-live condition.

## Do not
- Do not edit or delete a migration, and do not reset a database to get past an error.
- Do not write rules in views or components. They belong in the services named above.

## Acceptance criteria
- [ ] One test per row of the table "Other store work", from entry to result
- [ ] Returned unused items lower the used monthly quantity (test)
- [ ] Opening stock cannot be changed after approval; a later mistake is corrected by a count
- [ ] Playwright for return with recovery, damage and count
- [ ] Tests exist for every new service function and endpoint, including office scope and refused roles
- [ ] Every new user action has a Playwright test in `frontend/e2e/`, or this step changes nothing a user sees
- [ ] Labels exist in Bangla and English

## Completion protocol (required, in this order; see AGENTS.md)
1. `make ci`. Fix and run again until it passes.
2. `make e2e`. Fix and run again until it passes.
3. Manual test in Chrome: run and, where missing, first write the cases in `docs/MANUALS.md` for this step.
4. Check every acceptance criterion against the code, with evidence. Something you cannot finish gets a `CO` row (or `BUG` row) with a target step. It is never only mentioned in the report.
5. Update `docs/modules/br_store.md`, `docs/modules/br_items.md`, `docs/API.md`, `docs/MANUALS.md`, `TODO.md` and `CHANGELOG.md`. Then `make status-check` and `make status`.
6. Commit `feat(13.7): <summary>` (or `fix`, `chore`) and `git push origin phase/13-workflow`.

## Finish with
A report: files changed, results of `make ci` and `make e2e`, the table criterion | met | evidence, rows added or closed in `TODO.md`, and small choices you made (also listed under "Decisions to review").
