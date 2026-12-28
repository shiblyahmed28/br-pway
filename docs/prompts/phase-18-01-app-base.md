# 18.1: Flutter project, gates and theme

**Recommended model: opus**, because base of the whole app. Claude Code: `/model opus`.

## Context
BR P-Way MMS is the material system of Bangladesh Railway for its 49 permanent way stores (SSAE/WAY). A new Android app replaces the mobile web pages. It lives in `mobile/` of this repo and uses the same API. The first ten minutes of a mate decide whether it is used.

## Read first
- `AGENTS.md`: follow it strictly
- `TODO.md`: the rows for this step
- `docs/WORKFLOW.md` (Flutter app)
- `docs/mockup/theme.html` (মোবাইল অ্যাপ)
- `docs/mockup/README.md`
- `docs/openapi.yaml`

The decisions are already made in `docs/WORKFLOW.md`. Do not ask for them again and do not change them.

## Carried over (do first)
Run `make due PHASE=18.1`. Close every listed row; its "done when" is an acceptance criterion of this step. Known when this was planned: none.

## Task
1. Look up the current stable Flutter (3.50 in December 2026) and pin it in `mobile/.fvmrc` and in the build image. Material comes from the separate `material_ui` package since 3.50; check the official migration page before choosing imports. Android 8 and newer, package name `bd.gov.railway.pway` only if BR agrees, until then `com.spectrumbd.brpway` (a CO row for 18.8).
2. Folders: `core/` (API client, storage, sync, theme, words), `features/<module>/`. State with Riverpod, routes with go_router, local database with Drift. Write each package with its reason in DECISIONS.
3. API client generated from `docs/openapi.yaml`; `make mobile-api` renews it and the gate fails when it is out of date.
4. Theme and shared parts from the tokens: blue head with yellow line, big yellow main button, list row, state dot, quantity stepper, step line, OTP box, bar, small trend. Text stays readable at 200% system text size.
5. Bangla and English texts from one file with a check for missing keys. Numbers and dates through one helper.
6. Make targets in Docker: `mobile-ci` (format, analyze, tests, screen image tests) and `mobile-apk` (debug APK). `make ci` calls `mobile-ci`.

## Do not
- Do not edit or delete a migration, and do not reset a database to get past an error.
- Do not write rules in views or components. They belong in the services named above.
- Do not add colours, fonts or UI libraries. Use `docs/mockup/theme.html` and the tokens in `docs/mockup/README.md`.
- Do not copy sample people, quantities or kilometres from the mockup into code.

## Acceptance criteria
- [ ] `make mobile-ci` and `make mobile-apk` work on a machine without Flutter installed
- [ ] Image tests of the shared parts in Bangla at 100% and 200% text size
- [ ] The gate fails when the API file changed and the client was not renewed
- [ ] Tests exist for every new service function and endpoint, including office scope and refused roles
- [ ] Every new app screen has an image test, and every new flow an integration test, in `mobile/`
- [ ] Labels exist in Bangla and English

## Completion protocol (required, in this order; see AGENTS.md)
1. `make ci`. Fix and run again until it passes.
2. `make e2e`. Fix and run again until it passes.
3. Manual test in Chrome and in the app on an emulator or phone: run and, where missing, first write the cases in `docs/MANUALS.md` for this step.
4. Check every acceptance criterion against the code, with evidence. Something you cannot finish gets a `CO` row (or `BUG` row) with a target step. It is never only mentioned in the report.
5. Update `docs/modules/mobile_app.md` (new), `docs/STRUCTURE.md`, `docs/DECISIONS.md`, `docs/DEPLOY.md`, `TODO.md` and `CHANGELOG.md`. Then `make status-check` and `make status`.
6. Commit `feat(18.1): <summary>` (or `fix`, `chore`) and `git push origin phase/18-flutter-app`.

## Finish with
A report: files changed, results of `make ci` and `make e2e`, the table criterion | met | evidence, rows added or closed in `TODO.md`, and small choices you made (also listed under "Decisions to review").
