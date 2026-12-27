# 12.3: Store names, acting persons and stores going live

**Recommended model: opus**, because changes who may approve. Claude Code: `/model opus`.

## Context
BR P-Way MMS is the material system of Bangladesh Railway for its 49 permanent way stores (SSAE/WAY). Offices, people and gangs exist in `br_org`. The workflow adds acting persons, a name format and a go-live state per store.

## Read first
- `AGENTS.md`: follow it strictly
- `TODO.md`: the rows for this step
- `docs/WORKFLOW.md` (Offices, people and login
- `Rollout)`
- `backend/apps/br_org/models.py`
- `backend/apps/br_org/services.py`
- `backend/apps/br_org/selectors.py`
- `docs/data/organogram-v7.json`

The decisions are already made in `docs/WORKFLOW.md`. Do not ask for them again and do not change them.

## Carried over (do first)
Run `make due PHASE=12.3`. Close every listed row; its "done when" is an acceptance criterion of this step. Known when this was planned: none.

## Task
1. Store name format `SSAE/WAY-{name}` as a setting, used by one function for web, app, papers, reports, messages and exports. No other code builds the name.
2. Acting person: office, post, person, start, end, reason. During that time OTPs and approvals go to the acting person, and the paper shows "acting" with both names. No overlap for one post. The Admin or the officer one level up can name one.
3. One shared function `holders(office, post, at)` answers who may act now. Replace the scattered look-ups in `br_store`, `br_transfer`, `br_purchase`, `br_reports` and `br_comms/notify/recipients.py`.
4. A store without a keeper: the SSAE has the keeper's work rights in that store.
5. Store states: proposed, preparing, live, closed. Only a live store can have stock movements. Checks before "live": SSAE named with a valid number, memo number set (from 14.1, until then a CO row for that step), opening stock approved. The Admin turns a store live, one by one.

## Do not
- Do not edit or delete a migration, and do not reset a database to get past an error.
- Do not write rules in views or components. They belong in the services named above.

## Acceptance criteria
- [ ] Every screen, paper and message shows `SSAE/WAY-রাজবাড়ী`, never `রাজবাড়ী` alone as a store (test over the API responses)
- [ ] An approval sent during leave is answered by the acting person and refused for the absent one
- [ ] A store that is not live refuses every movement
- [ ] The seed holds 49 stores: 26 West, 23 East
- [ ] Tests exist for every new service function and endpoint, including office scope and refused roles
- [ ] Every new user action has a Playwright test in `frontend/e2e/`, or this step changes nothing a user sees
- [ ] Labels exist in Bangla and English

## Completion protocol (required, in this order; see AGENTS.md)
1. `make ci`. Fix and run again until it passes.
2. `make e2e`. Fix and run again until it passes.
3. Manual test in Chrome: run and, where missing, first write the cases in `docs/MANUALS.md` for this step.
4. Check every acceptance criterion against the code, with evidence. Something you cannot finish gets a `CO` row (or `BUG` row) with a target step. It is never only mentioned in the report.
5. Update `docs/modules/br_org.md`, `docs/DATABASE.md`, `docs/API.md`, `docs/MANUALS.md`, `TODO.md` and `CHANGELOG.md`. Then `make status-check` and `make status`.
6. Commit `feat(12.3): <summary>` (or `fix`, `chore`) and `git push origin phase/12-login-people`.

## Finish with
A report: files changed, results of `make ci` and `make e2e`, the table criterion | met | evidence, rows added or closed in `TODO.md`, and small choices you made (also listed under "Decisions to review").

This was the last step of the phase. Next: `docs/prompts/phase-12-99-audit.md`.
