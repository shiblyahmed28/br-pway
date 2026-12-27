# 13.8: Purchase requisition with CE step

**Recommended model: sonnet**, because the flow exists, one step and one link are added. Claude Code: `/model sonnet`.

## Context
BR P-Way MMS is the material system of Bangladesh Railway for its 49 permanent way stores (SSAE/WAY). Purchase requisitions go to AEN/SAEN, then DEN. Above a set amount the CE decides too.

## Read first
- `AGENTS.md`: follow it strictly
- `TODO.md`: the rows for this step
- `docs/WORKFLOW.md` (Other store work)
- `backend/apps/br_purchase/services.py`
- `backend/apps/br_purchase/settings_defs.py`
- `docs/mockup/theme.html` (ক্রয় চাহিদা)

The decisions are already made in `docs/WORKFLOW.md`. Do not ask for them again and do not change them.

## Carried over (do first)
Run `make due PHASE=13.8`. Close every listed row; its "done when" is an acceptance criterion of this step. Known when this was planned: none.

## Task
1. SSAE starts it. Items below reorder level are offered with stock, reorder level, monthly use and a suggested quantity: three months of use plus the reorder level minus stock and minus what is already asked.
2. Steps AEN/SAEN, DEN, and CE when the value is above the setting (default BDT 20 lakh). A missing rate is shown as missing and always sends it to the CE step.
3. Waiting for supply until all is received. Stock in "against a purchase requisition" fills the lines; partly received stays open.
4. Store the date of every step, because the KPI page shows the age per step.

## Do not
- Do not edit or delete a migration, and do not reset a database to get past an error.
- Do not write rules in views or components. They belong in the services named above.

## Acceptance criteria
- [ ] Tests just below, at and above the amount, and with a missing rate
- [ ] A partial receipt keeps it open, the last one closes it
- [ ] Age per step comes from stored dates (test)
- [ ] Tests exist for every new service function and endpoint, including office scope and refused roles
- [ ] Every new user action has a Playwright test in `frontend/e2e/`, or this step changes nothing a user sees
- [ ] Labels exist in Bangla and English

## Completion protocol (required, in this order; see AGENTS.md)
1. `make ci`. Fix and run again until it passes.
2. `make e2e`. Fix and run again until it passes.
3. Manual test in Chrome: run and, where missing, first write the cases in `docs/MANUALS.md` for this step.
4. Check every acceptance criterion against the code, with evidence. Something you cannot finish gets a `CO` row (or `BUG` row) with a target step. It is never only mentioned in the report.
5. Update `docs/modules/br_purchase.md`, `docs/API.md`, `docs/MANUALS.md`, `TODO.md` and `CHANGELOG.md`. Then `make status-check` and `make status`.
6. Commit `feat(13.8): <summary>` (or `fix`, `chore`) and `git push origin phase/13-workflow`.

## Finish with
A report: files changed, results of `make ci` and `make e2e`, the table criterion | met | evidence, rows added or closed in `TODO.md`, and small choices you made (also listed under "Decisions to review").

This was the last step of the phase. Next: `docs/prompts/phase-13-99-audit.md`.
