# 18.2: Login, PIN and push

**Recommended model: opus**, because security on a phone that can be lost. Claude Code: `/model opus`.

## Context
BR P-Way MMS is the material system of Bangladesh Railway for its 49 permanent way stores (SSAE/WAY). Login API from 12.1, push adapter from 14.5.

## Read first
- `AGENTS.md`: follow it strictly
- `TODO.md`: the rows for this step
- `docs/WORKFLOW.md` (Login rules, Messages)
- `docs/modules/login.md`
- `docs/modules/br_comms.md`

The decisions are already made in `docs/WORKFLOW.md`. Do not ask for them again and do not change them.

## Carried over (do first)
Run `make due PHASE=18.2`. Close every listed row; its "done when" is an acceptance criterion of this step. Known when this was planned: none.

## Task
1. Number and OTP, automatic reading of the code where Android allows it, then a 6 digit PIN or fingerprint for later openings. Five wrong PINs ask for a new OTP.
2. Tokens and database key in the Android keystore; local database encrypted; screenshots blocked only on the OTP page. Log out clears the local data after sending or warning about unsent work.
3. Firebase: register the device after login, remove it on log out, open the right paper on tap, bell list in the app. The app works fully without Google services or keys, only without push.
4. Role decides the home page. A person with two posts can switch.
5. Certificate and address checks: only HTTPS in the release build, server address from the build.

## Do not
- Do not edit or delete a migration, and do not reset a database to get past an error.
- Do not write rules in views or components. They belong in the services named above.
- Do not add colours, fonts or UI libraries. Use `docs/mockup/theme.html` and the tokens in `docs/mockup/README.md`.
- Do not copy sample people, quantities or kilometres from the mockup into code.

## Acceptance criteria
- [ ] Tests for expired token, ended device, wrong PIN, two posts, no push keys
- [ ] A device ended on the web is signed out in the app at the next request
- [ ] No token, code or number in the Android log
- [ ] Tests exist for every new service function and endpoint, including office scope and refused roles
- [ ] Every new app screen has an image test, and every new flow an integration test, in `mobile/`
- [ ] Labels exist in Bangla and English

## Completion protocol (required, in this order; see AGENTS.md)
1. `make ci`. Fix and run again until it passes.
2. `make e2e`. Fix and run again until it passes.
3. Manual test in Chrome and in the app on an emulator or phone: run and, where missing, first write the cases in `docs/MANUALS.md` for this step.
4. Check every acceptance criterion against the code, with evidence. Something you cannot finish gets a `CO` row (or `BUG` row) with a target step. It is never only mentioned in the report.
5. Update `docs/modules/mobile_app.md`, `docs/modules/login.md`, `.env.example`, `TODO.md` and `CHANGELOG.md`. Then `make status-check` and `make status`.
6. Commit `feat(18.2): <summary>` (or `fix`, `chore`) and `git push origin phase/18-flutter-app`.

## Finish with
A report: files changed, results of `make ci` and `make e2e`, the table criterion | met | evidence, rows added or closed in `TODO.md`, and small choices you made (also listed under "Decisions to review").
