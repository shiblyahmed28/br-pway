# 14.5: SMS, push, bell and e-mail

**Recommended model: sonnet**, because the matrix exists, a channel is added. Claude Code: `/model sonnet`.

## Context
BR P-Way MMS is the material system of Bangladesh Railway for its 49 permanent way stores (SSAE/WAY). The notification matrix sends bell, e-mail and SMS. The phone app needs Firebase push, and SMS must be used only where the workflow says so.

## Read first
- `AGENTS.md`: follow it strictly
- `TODO.md`: the rows for this step
- `docs/WORKFLOW.md` (Messages)
- `backend/apps/br_comms/notify/`
- `backend/apps/br_comms/adapters/`
- `backend/apps/br_comms/devices.py`
- `.env.example`

The decisions are already made in `docs/WORKFLOW.md`. Do not ask for them again and do not change them.

## Carried over (do first)
Run `make due PHASE=14.5`. Close every listed row; its "done when" is an acceptance criterion of this step. Known when this was planned: none.

## Task
1. Channel rule: OTP by SMS. Everything else by push and bell. SMS for other messages only if the person has no active app device. Monthly return by e-mail.
2. Push adapter interface with `MockPushAdapter` and an FCM HTTP v1 adapter. The service account file path comes from `.env`. Push text has no quantities or names, only "a paper is waiting", so a locked phone shows nothing private.
3. Events and receivers exactly as in the table. Texts in Bangla and English in the matrix, editable by the Admin. Remove the adapters `sendmysms`, `mimsms` and `bulksmsbd`; keep `mock` and `cloudxino`.
4. SMS cost guard: count per day, warning to the Admin at 80% of the daily limit (setting), OTPs always go.
5. `make sms-check` and `make push-check` send one real message when keys are set, and say clearly when they are not.

## Do not
- Do not edit or delete a migration, and do not reset a database to get past an error.
- Do not write rules in views or components. They belong in the services named above.

## Acceptance criteria
- [ ] One test per row of the events table: right people, right channel
- [ ] A person with an app gets no SMS except OTPs
- [ ] Dead push tokens are removed after FCM reports them
- [ ] Without keys the system works with mocks and says so on the Admin page
- [ ] Tests exist for every new service function and endpoint, including office scope and refused roles
- [ ] Every new user action has a Playwright test in `frontend/e2e/`, or this step changes nothing a user sees
- [ ] Labels exist in Bangla and English

## Completion protocol (required, in this order; see AGENTS.md)
1. `make ci`. Fix and run again until it passes.
2. `make e2e`. Fix and run again until it passes.
3. Manual test in Chrome: run and, where missing, first write the cases in `docs/MANUALS.md` for this step.
4. Check every acceptance criterion against the code, with evidence. Something you cannot finish gets a `CO` row (or `BUG` row) with a target step. It is never only mentioned in the report.
5. Update `docs/modules/br_comms.md`, `docs/DEPLOY.md`, `.env.example`, `TODO.md` and `CHANGELOG.md`. Then `make status-check` and `make status`.
6. Commit `feat(14.5): <summary>` (or `fix`, `chore`) and `git push origin phase/14-papers`.

## Finish with
A report: files changed, results of `make ci` and `make e2e`, the table criterion | met | evidence, rows added or closed in `TODO.md`, and small choices you made (also listed under "Decisions to review").

This was the last step of the phase. Next: `docs/prompts/phase-14-99-audit.md`.
