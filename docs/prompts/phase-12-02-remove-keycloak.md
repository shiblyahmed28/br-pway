# 12.2: Remove Keycloak and connect the web app

**Recommended model: opus**, because touches start-up, tests and every signed-in screen. Claude Code: `/model opus`.

## Context
BR P-Way MMS is the material system of Bangladesh Railway for its 49 permanent way stores (SSAE/WAY). Step 12.1 built the new login. Keycloak is still in compose, settings, tests and the web app.

## Read first
- `AGENTS.md`: follow it strictly
- `TODO.md`: the rows for this step
- `backend/core/accounts/authentication.py`
- `backend/core/accounts/adapters/keycloak_admin.py`
- `backend/apps/br_org/services_hrm.py`
- `backend/apps/br_org/role_sync.py`
- `backend/apps/br_comms/set_password.py`
- `frontend/src/auth/`
- `deploy/keycloak/`
- `docker-compose.yml`

The decisions are already made in `docs/WORKFLOW.md`. Do not ask for them again and do not change them.

## Carried over (do first)
Run `make due PHASE=12.2`. Close every listed row; its "done when" is an acceptance criterion of this step. Known when this was planned: none.

## Task
1. Make the new login the only authentication class. Remove the Keycloak service, realm, themes, settings, adapter, admin events reader, the old Keycloak set-password pages and `oidc-client-ts`. Roles and office scope already live in our database and stay as they are.
2. People keep their `User` rows. The mobile number becomes unique and required for active people, stored as `01XXXXXXXXX` and accepted with +88 and Bangla digits. A management command lists people without a valid or unique number.
3. Web app: simple pages for login (number and password), OTP, first login, new password and forgotten password, using the new endpoints (the final look comes in 15.2), signed-in state from `/api/v1/me/`, automatic return to the page after login, message when the session ended.
4. Rewrite the test helpers that made Keycloak tokens. Demo people get a demo password from `.env` through the seed, listed in `docs/MANUALS.md`; it is refused outside demo mode. Playwright signs in through the real screen with the demo password and the fixed demo code.

## Do not
- Do not edit or delete a migration, and do not reset a database to get past an error.
- Do not write rules in views or components. They belong in the services named above.

## Acceptance criteria
- [ ] `docker compose config` shows no Keycloak, and `make up` is ready faster than before (write both times)
- [ ] `git grep -i keycloak` finds nothing outside `docs/archive/` and migrations
- [ ] Every demo role can sign in on the web by mobile number, password and code
- [ ] A person without a password can do the first login and set one, and a forgotten password can be reset (Playwright)
- [ ] People who used Keycloak do the first login steps once; no old password is copied
- [ ] `make e2e` passes with the new sign-in helper
- [ ] Tests exist for every new service function and endpoint, including office scope and refused roles
- [ ] Every new user action has a Playwright test in `frontend/e2e/`, or this step changes nothing a user sees
- [ ] Labels exist in Bangla and English

## Completion protocol (required, in this order; see AGENTS.md)
1. `make ci`. Fix and run again until it passes.
2. `make e2e`. Fix and run again until it passes.
3. Manual test in Chrome: run and, where missing, first write the cases in `docs/MANUALS.md` for this step.
4. Check every acceptance criterion against the code, with evidence. Something you cannot finish gets a `CO` row (or `BUG` row) with a target step. It is never only mentioned in the report.
5. Update `docs/STRUCTURE.md`, `docs/DEPLOY.md`, `docs/MANUALS.md`, `.env.example`, `docs/DECISIONS.md`, `TODO.md` and `CHANGELOG.md`. Then `make status-check` and `make status`.
6. Commit `feat(12.2): <summary>` (or `fix`, `chore`) and `git push origin phase/12-login-people`.

## Finish with
A report: files changed, results of `make ci` and `make e2e`, the table criterion | met | evidence, rows added or closed in `TODO.md`, and small choices you made (also listed under "Decisions to review").
