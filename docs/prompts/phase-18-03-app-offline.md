# 18.3: Work without internet and safe sending

**Recommended model: opus**, because lost or doubled papers would destroy trust. Claude Code: `/model opus`.

## Context
BR P-Way MMS is the material system of Bangladesh Railway for its 49 permanent way stores (SSAE/WAY). Gangs work where there is no network. The table "Without internet" in the workflow is the rule.

## Read first
- `AGENTS.md`: follow it strictly
- `TODO.md`: the rows for this step
- `docs/WORKFLOW.md` (Flutter app, Real date and late entry)
- `backend/apps/br_store/services_req.py` (client keys)
- `backend/apps/br_store/models.py`

The decisions are already made in `docs/WORKFLOW.md`. Do not ask for them again and do not change them.

## Carried over (do first)
Run `make due PHASE=18.3`. Close every listed row; its "done when" is an acceptance criterion of this step. Known when this was planned: none.

## Task
1. Local copy of items, own stock view, gangs, kinds of work, own papers, with the time of the last update on every page that uses it.
2. Outbox: requisition, stock in, stock out draft, count, with photos. Each has a key made on the phone; the server accepts a key once and gives the same answer again. States: not sent, sending, sent, needs you.
3. Send by itself when online, also in the background, in order, with growing pauses. A server refusal keeps the paper and says in one sentence what to do. Nothing is dropped.
4. The server checks everything again. A stock out from the outbox becomes a draft that still needs the OTP. The real date is the day written on the phone; a wrong phone clock is noticed by comparing with server time.
5. Page "not sent" with edit and delete. Warning before log out or removal of the app data.

## Do not
- Do not edit or delete a migration, and do not reset a database to get past an error.
- Do not write rules in views or components. They belong in the services named above.
- Do not add colours, fonts or UI libraries. Use `docs/mockup/theme.html` and the tokens in `docs/mockup/README.md`.
- Do not copy sample people, quantities or kilometres from the mockup into code.

## Acceptance criteria
- [ ] Tests: network lost before, during and after the answer; the server holds exactly one paper each time
- [ ] App killed while sending: the paper is still there and is sent later
- [ ] Ten papers with photos written offline arrive once each, in order
- [ ] An offline request whose item ran out is returned to the person with the reason
- [ ] Tests exist for every new service function and endpoint, including office scope and refused roles
- [ ] Every new app screen has an image test, and every new flow an integration test, in `mobile/`
- [ ] Labels exist in Bangla and English

## Completion protocol (required, in this order; see AGENTS.md)
1. `make ci`. Fix and run again until it passes.
2. `make e2e`. Fix and run again until it passes.
3. Manual test in Chrome and in the app on an emulator or phone: run and, where missing, first write the cases in `docs/MANUALS.md` for this step.
4. Check every acceptance criterion against the code, with evidence. Something you cannot finish gets a `CO` row (or `BUG` row) with a target step. It is never only mentioned in the report.
5. Update `docs/modules/mobile_app.md`, `docs/API.md`, `TODO.md` and `CHANGELOG.md`. Then `make status-check` and `make status`.
6. Commit `feat(18.3): <summary>` (or `fix`, `chore`) and `git push origin phase/18-flutter-app`.

## Finish with
A report: files changed, results of `make ci` and `make e2e`, the table criterion | met | evidence, rows added or closed in `TODO.md`, and small choices you made (also listed under "Decisions to review").
