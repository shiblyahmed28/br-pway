# 13.1: One approval rule book

**Recommended model: opus**, because wrong approval rules put stock at risk. Claude Code: `/model opus`.

## Context
BR P-Way MMS is the material system of Bangladesh Railway for its 49 permanent way stores (SSAE/WAY). Approval steps sit in several `chains` and `policy` functions. The Store In-Charge's own entries skip approval today. This step puts all rules in one place before the workflows are corrected one by one.

## Read first
- `AGENTS.md`: follow it strictly
- `TODO.md`: the rows for this step
- `docs/WORKFLOW.md` (Rules for all approvals, Other store work, Master settings)
- `backend/apps/br_store/policy.py`
- `backend/apps/br_store/chains.py`
- `backend/apps/workflow/services/engine.py`
- `backend/apps/br_store/approval_notices.py`

The decisions are already made in `docs/WORKFLOW.md`. Do not ask for them again and do not change them.

## Carried over (do first)
Run `make due PHASE=13.1`. Close every listed row; its "done when" is an acceptance criterion of this step. Known when this was planned: CO-203.

## Task
1. New module `backend/apps/br_store/rulebook.py`: input is paper kind, office, who entered it, lines and rule snapshot; output is the list of steps with the posts that may answer. All BR papers use it.
2. Rules: nobody answers their own entry; if the SSAE entered it, the SSAE step is skipped and the next step is never skipped; AEN or SAEN, one is enough; send back and reject need a reason; approving with a smaller quantity only where the workflow allows it.
3. Reminder after 1 day and permission for the DEN after 3 days (settings), for stock in, count, damage, category move and requisition steps of AEN/SAEN. The DEN gets a message on the day it may act.
4. Reversal: a store can ask, AEN/SAEN approves, the reversal posts through `inventory/services/posting.py` and both papers stay visible.
5. Table test: for each paper kind and each person who can enter it, the expected steps. The table is written in `docs/modules/approvals.md` and the test reads it from there.

## Do not
- Do not edit or delete a migration, and do not reset a database to get past an error.
- Do not write rules in views or components. They belong in the services named above.

## Acceptance criteria
- [ ] CO-203 closed: an entry by the SSAE always reaches AEN/SAEN where the workflow asks for it
- [ ] Nobody can answer their own paper, also not as acting person or DEN (test)
- [ ] The table test covers all paper kinds in the workflow
- [ ] Reminder and escalation run from Celery beat and are safe to run twice
- [ ] Tests exist for every new service function and endpoint, including office scope and refused roles
- [ ] Every new user action has a Playwright test in `frontend/e2e/`, or this step changes nothing a user sees
- [ ] Labels exist in Bangla and English

## Completion protocol (required, in this order; see AGENTS.md)
1. `make ci`. Fix and run again until it passes.
2. `make e2e`. Fix and run again until it passes.
3. Manual test in Chrome: run and, where missing, first write the cases in `docs/MANUALS.md` for this step.
4. Check every acceptance criterion against the code, with evidence. Something you cannot finish gets a `CO` row (or `BUG` row) with a target step. It is never only mentioned in the report.
5. Update `docs/modules/approvals.md` (new), `docs/API.md`, `docs/DECISIONS.md`, `TODO.md` and `CHANGELOG.md`. Then `make status-check` and `make status`.
6. Commit `feat(13.1): <summary>` (or `fix`, `chore`) and `git push origin phase/13-workflow`.

## Finish with
A report: files changed, results of `make ci` and `make e2e`, the table criterion | met | evidence, rows added or closed in `TODO.md`, and small choices you made (also listed under "Decisions to review").
