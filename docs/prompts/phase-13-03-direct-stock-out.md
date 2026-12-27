# 13.3: Direct stock out

**Recommended model: opus**, because stock leaves the store here. Claude Code: `/model opus`.

## Context
BR P-Way MMS is the material system of Bangladesh Railway for its 49 permanent way stores (SSAE/WAY). `services_out.py` has direct stock out with challan and codes. The rules for who confirms and what happens above the limit changed, and an older API route skips them (BUG-203).

## Read first
- `AGENTS.md`: follow it strictly
- `TODO.md`: the rows for this step
- `docs/WORKFLOW.md` (Direct stock out, Real date and late entry)
- `backend/apps/br_store/services_out.py`
- `backend/apps/br_store/views_out.py`
- `backend/apps/inventory/api/views_documents.py`
- `docs/mockup/theme.html` (সরাসরি স্টক আউট)

The decisions are already made in `docs/WORKFLOW.md`. Do not ask for them again and do not change them.

## Carried over (do first)
Run `make due PHASE=13.3`. Close every listed row; its "done when" is an acceptance criterion of this step. Known when this was planned: BUG-203.

## Task
1. Keeper or SSAE enters: receiver, gang, items, category, condition, quantity, kind of work, line, km from and to, real date, old material expected yes or no.
2. Setting with three choices: no AEN/SAEN approval, only above the limit (default), every issue. Lines above the limit become their own waiting paper linked to the first; lines within the limit go on at once.
3. The OTP always goes to the SSAE (or acting person), also when the SSAE entered it. The message names receiver, number of items and main item. Code: 5 minutes, one per challan, new after 60 seconds. The SSAE can answer "not my instruction", which cancels the paper and is logged.
4. Stock drops and the challan number is given in one database transaction, only after the right code. If stock changed meanwhile, nothing is posted and the page says which item is short.
5. The receiver gets a message with challan number and items. AEN/SAEN get one daily list of all stock out in their stores.
6. Close BUG-203: the older document, transaction and requisition posting endpoints refuse BR stores for every role. Keep the services for internal use. A test walks through all URL patterns and proves that no route changes stock without passing the BR services.

## Do not
- Do not edit or delete a migration, and do not reset a database to get past an error.
- Do not write rules in views or components. They belong in the services named above.

## Acceptance criteria
- [ ] Tests for all three choices of the setting, for keeper and SSAE
- [ ] 300 clips (limit 200), 80 liners and 20 bolts: two lines are issued, one waits for AEN/SAEN
- [ ] No API route can lower stock without OTP (route walk test)
- [ ] Wrong, expired or reused codes never change stock
- [ ] Tests exist for every new service function and endpoint, including office scope and refused roles
- [ ] Every new user action has a Playwright test in `frontend/e2e/`, or this step changes nothing a user sees
- [ ] Labels exist in Bangla and English

## Completion protocol (required, in this order; see AGENTS.md)
1. `make ci`. Fix and run again until it passes.
2. `make e2e`. Fix and run again until it passes.
3. Manual test in Chrome: run and, where missing, first write the cases in `docs/MANUALS.md` for this step.
4. Check every acceptance criterion against the code, with evidence. Something you cannot finish gets a `CO` row (or `BUG` row) with a target step. It is never only mentioned in the report.
5. Update `docs/modules/br_store.md`, `docs/API.md`, `docs/MANUALS.md`, `TODO.md` and `CHANGELOG.md`. Then `make status-check` and `make status`.
6. Commit `feat(13.3): <summary>` (or `fix`, `chore`) and `git push origin phase/13-workflow`.

## Finish with
A report: files changed, results of `make ci` and `make e2e`, the table criterion | met | evidence, rows added or closed in `TODO.md`, and small choices you made (also listed under "Decisions to review").
