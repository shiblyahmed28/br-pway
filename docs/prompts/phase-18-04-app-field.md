# 18.4: Screens for mate, keyman and wayman

**Recommended model: sonnet**, because layout is given. Claude Code: `/model sonnet`.

## Context
BR P-Way MMS is the material system of Bangladesh Railway for its 49 permanent way stores (SSAE/WAY). Most users of the system. Big buttons, few words.

## Read first
- `AGENTS.md`: follow it strictly
- `TODO.md`: the rows for this step
- `docs/mockup/theme.html` (মোবাইল অ্যাপ, মেট)
- `docs/modules/mobile_app.md`
- `docs/WORKFLOW.md` (Requisition and limits)

The decisions are already made in `docs/WORKFLOW.md`. Do not ask for them again and do not change them.

## Carried over (do first)
Run `make due PHASE=18.4`. Close every listed row; its "done when" is an acceptance criterion of this step. Known when this was planned: none.

## Task
1. Home with one big button "নতুন চাহিদা", returns, damage, own requests. New request: items with limit shown at once, kind of work, km. State as a line of steps with the person who has it now. Return unused, report damage with photo.
2. Often used items first. Km as two number fields. Last request can be repeated.
3. Everything here works offline as in 18.3.

## Do not
- Do not edit or delete a migration, and do not reset a database to get past an error.
- Do not write rules in views or components. They belong in the services named above.
- Do not add colours, fonts or UI libraries. Use `docs/mockup/theme.html` and the tokens in `docs/mockup/README.md`.
- Do not copy sample people, quantities or kilometres from the mockup into code.

## Acceptance criteria
- [ ] A new request with two items needs at most 8 taps from the home page (counted in a test)
- [ ] Touch targets at least 48 dp, readable in sunlight: contrast at least 7:1 for main text
- [ ] Image tests against the mockup screens
- [ ] Integration test: request offline, send later, approved, ready
- [ ] Tests exist for every new service function and endpoint, including office scope and refused roles
- [ ] Every new app screen has an image test, and every new flow an integration test, in `mobile/`
- [ ] Labels exist in Bangla and English

## Completion protocol (required, in this order; see AGENTS.md)
1. `make ci`. Fix and run again until it passes.
2. `make e2e`. Fix and run again until it passes.
3. Manual test in Chrome and in the app on an emulator or phone: run and, where missing, first write the cases in `docs/MANUALS.md` for this step.
4. Check every acceptance criterion against the code, with evidence. Something you cannot finish gets a `CO` row (or `BUG` row) with a target step. It is never only mentioned in the report.
5. Update `docs/MANUALS.md`, `docs/modules/mobile_app.md`, `TODO.md` and `CHANGELOG.md`. Then `make status-check` and `make status`.
6. Commit `feat(18.4): <summary>` (or `fix`, `chore`) and `git push origin phase/18-flutter-app`.

## Finish with
A report: files changed, results of `make ci` and `make e2e`, the table criterion | met | evidence, rows added or closed in `TODO.md`, and small choices you made (also listed under "Decisions to review").
