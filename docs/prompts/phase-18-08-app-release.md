# 18.8: APK, versions and end of the mobile web pages

**Recommended model: opus**, because signing keys and updates cannot be repaired later. Claude Code: `/model opus`.

## Context
BR P-Way MMS is the material system of Bangladesh Railway for its 49 permanent way stores (SSAE/WAY). The app is given out as an APK from the home page. From January 2027 Google starts checking worldwide that directly installed apps come from a verified developer. An app of an unverified developer can then still be installed, but only after a long process with a 24 hour wait, which field staff will not manage.

## Read first
- `AGENTS.md`: follow it strictly
- `TODO.md`: the rows for this step
- `docs/WORKFLOW.md` (Flutter app)
- `docs/DEPLOY.md`
- `https://developer.android.com/developer-verification`

The decisions are already made in `docs/WORKFLOW.md`. Do not ask for them again and do not change them.

## Carried over (do first)
Run `make due PHASE=18.8`. Close every listed row; its "done when" is an acceptance criterion of this step. Known when this was planned: none.

## Task
1. Release build with a signing key that never enters git. `docs/DEPLOY.md` says how the key is made, who keeps it and where the two copies are. Without the key no update can ever be installed.
2. Write the steps for the Android developer verification (organisation account, package name, signing key) in `docs/DEPLOY.md`. This is a job for a person: list it under Blocked in `TODO.md` with the question who registers, Bangladesh Railway or Spectrum.
3. Admin page: upload APK, version, note in Bangla, oldest allowed version. The app checks at start, offers the update, and stops with a clear page when it is too old. Unsent work is never lost by an update.
4. Download on the public page with size, version, checksum and pictures how to install.
5. Remove the mobile web pages `/m/`, `frontend/src/features/br-mobile/`, the service worker and their server views that the app does not use. A small page at `/m/` leads to the app and, for iPhone, to the website.
6. Test on real phones: one with Android 8 to 10 and 3 GB, one new. If no phone is at hand, this is a CO row of type manual-test for 18.99.

## Do not
- Do not edit or delete a migration, and do not reset a database to get past an error.
- Do not write rules in views or components. They belong in the services named above.
- Do not add colours, fonts or UI libraries. Use `docs/mockup/theme.html` and the tokens in `docs/mockup/README.md`.
- Do not copy sample people, quantities or kilometres from the mockup into code.

## Acceptance criteria
- [ ] Update from version 1 to 2 keeps login, PIN and unsent papers
- [ ] An old version is stopped, with the way to update
- [ ] No key, password or Google file in git (gitleaks)
- [ ] `git grep br-mobile` finds nothing in the web app
- [ ] Tests exist for every new service function and endpoint, including office scope and refused roles
- [ ] Every new app screen has an image test, and every new flow an integration test, in `mobile/`
- [ ] Labels exist in Bangla and English

## Completion protocol (required, in this order; see AGENTS.md)
1. `make ci`. Fix and run again until it passes.
2. `make e2e`. Fix and run again until it passes.
3. Manual test in Chrome and in the app on an emulator or phone: run and, where missing, first write the cases in `docs/MANUALS.md` for this step.
4. Check every acceptance criterion against the code, with evidence. Something you cannot finish gets a `CO` row (or `BUG` row) with a target step. It is never only mentioned in the report.
5. Update `docs/DEPLOY.md`, `docs/MANUALS.md`, `docs/STRUCTURE.md`, `.env.example`, `TODO.md` and `CHANGELOG.md`. Then `make status-check` and `make status`.
6. Commit `feat(18.8): <summary>` (or `fix`, `chore`) and `git push origin phase/18-flutter-app`.

## Finish with
A report: files changed, results of `make ci` and `make e2e`, the table criterion | met | evidence, rows added or closed in `TODO.md`, and small choices you made (also listed under "Decisions to review").

This was the last step of the phase. Next: `docs/prompts/phase-18-99-audit.md`.
