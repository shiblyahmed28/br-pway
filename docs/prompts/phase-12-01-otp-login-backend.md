# 12.1: Login by mobile number and OTP: backend

**Recommended model: opus**, because security of the whole system. Claude Code: `/model opus`.

## Context
BR P-Way MMS is the material system of Bangladesh Railway for its 49 permanent way stores (SSAE/WAY). Today Keycloak signs people in with a password and `br_comms/otp.py` adds a code. From now on mobile number and OTP is the login, for web and phone.

## Read first
- `AGENTS.md`: follow it strictly
- `TODO.md`: the rows for this step
- `docs/WORKFLOW.md` (Login rules, Messages)
- `backend/core/accounts/`
- `backend/apps/br_comms/otp.py`
- `backend/apps/br_comms/authentication.py`
- `backend/apps/br_comms/adapters/sms/`

The decisions are already made in `docs/WORKFLOW.md`. Do not ask for them again and do not change them.

## Carried over (do first)
Run `make due PHASE=12.1`. Close every listed row; its "done when" is an acceptance criterion of this step. Known when this was planned: none.

## Task
1. New endpoints under `/api/v1/auth/`: ask for a code, confirm the code, refresh, log out, list my devices, end one device. The answer to "ask for a code" is the same whether the number exists or not.
2. Web: server session in an HttpOnly, Secure, SameSite cookie with CSRF protection; ends after 30 minutes without use. Phone: short access token and a rotating refresh token bound to one device; a new OTP after 30 days (setting) or on a new device. Re-use of an old refresh token ends that device.
3. The Admin role also needs a password (Argon2, at least 12 characters) after the OTP. First password is set by a management command that reads it from the prompt, never from an argument.
4. Codes: 6 digits, stored hashed, 5 minutes, one use, new one after 60 seconds, five wrong codes lock the login for 15 minutes. Limits per number and per network address are settings, so a shared office line does not lock 20 people out.
5. SMS through the existing adapter. If the provider fails, a person with an e-mail address can choose e-mail. `OTP_FIXED_CODE` works only when `DJANGO_DEBUG=true` and `BR_DEMO_MODE=true`; the production settings refuse to start if it is set.
6. Record each login, failure, lock and ended device in the audit log, without the code.

## Do not
- Do not edit or delete a migration, and do not reset a database to get past an error.
- Do not write rules in views or components. They belong in the services named above.

## Acceptance criteria
- [ ] Tests for wrong, expired, reused, locked, unknown number and inactive person
- [ ] Tests for refresh rotation, stolen refresh token, session timeout and CSRF
- [ ] Production settings refuse `OTP_FIXED_CODE` (test)
- [ ] No code or token appears in logs (test with a log capture)
- [ ] Tests exist for every new service function and endpoint, including office scope and refused roles
- [ ] Every new user action has a Playwright test in `frontend/e2e/`, or this step changes nothing a user sees
- [ ] Labels exist in Bangla and English

## Completion protocol (required, in this order; see AGENTS.md)
1. `make ci`. Fix and run again until it passes.
2. `make e2e`. Fix and run again until it passes.
3. Manual test in Chrome: run and, where missing, first write the cases in `docs/MANUALS.md` for this step.
4. Check every acceptance criterion against the code, with evidence. Something you cannot finish gets a `CO` row (or `BUG` row) with a target step. It is never only mentioned in the report.
5. Update `docs/modules/login.md` (new), `docs/API.md`, `docs/DATABASE.md`, `.env.example`, `docs/DEPLOY.md`, `TODO.md` and `CHANGELOG.md`. Then `make status-check` and `make status`.
6. Commit `feat(12.1): <summary>` (or `fix`, `chore`) and `git push origin phase/12-login-people`.

## Finish with
A report: files changed, results of `make ci` and `make e2e`, the table criterion | met | evidence, rows added or closed in `TODO.md`, and small choices you made (also listed under "Decisions to review").
