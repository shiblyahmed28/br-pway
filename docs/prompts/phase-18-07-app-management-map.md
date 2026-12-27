# 18.7: DG, ADG, CE pages and the map

**Recommended model: sonnet**, because same API as the web. Claude Code: `/model sonnet`.

## Context
BR P-Way MMS is the material system of Bangladesh Railway for its 49 permanent way stores (SSAE/WAY). Top management wants the same KPIs on the phone.

## Read first
- `AGENTS.md`: follow it strictly
- `TODO.md`: the rows for this step
- `docs/KPI.md`
- `docs/mockup/theme.html` (মোবাইল অ্যাপ, DG)
- `docs/modules/br_map.md`

The decisions are already made in `docs/WORKFLOW.md`. Do not ask for them again and do not change them.

## Carried over (do first)
Run `make due PHASE=18.7`. Close every listed row; its "done when" is an acceptance criterion of this step. Known when this was planned: none.

## Task
1. Summary with KPIs and small trends, one page per KPI with the full trend and DEN comparison, stores of a DEN, needs attention with remind and call. CE also gets the waiting decisions.
2. Rail map with the same data as the web: move, zoom, tap section, station and store, search, my area. Choose the map package after a short test with the real file and write the reason in DECISIONS.
3. Last loaded view without internet, with its time.

## Do not
- Do not edit or delete a migration, and do not reset a database to get past an error.
- Do not write rules in views or components. They belong in the services named above.
- Do not add colours, fonts or UI libraries. Use `docs/mockup/theme.html` and the tokens in `docs/mockup/README.md`.
- Do not copy sample people, quantities or kilometres from the mockup into code.

## Acceptance criteria
- [ ] KPI figures equal the web for the same person (test against the API)
- [ ] The map moves smoothly on a phone with 3 GB memory (measured, device named)
- [ ] Image tests for all pages
- [ ] Tests exist for every new service function and endpoint, including office scope and refused roles
- [ ] Every new app screen has an image test, and every new flow an integration test, in `mobile/`
- [ ] Labels exist in Bangla and English

## Completion protocol (required, in this order; see AGENTS.md)
1. `make ci`. Fix and run again until it passes.
2. `make e2e`. Fix and run again until it passes.
3. Manual test in Chrome and in the app on an emulator or phone: run and, where missing, first write the cases in `docs/MANUALS.md` for this step.
4. Check every acceptance criterion against the code, with evidence. Something you cannot finish gets a `CO` row (or `BUG` row) with a target step. It is never only mentioned in the report.
5. Update `docs/modules/mobile_app.md`, `docs/MANUALS.md`, `TODO.md` and `CHANGELOG.md`. Then `make status-check` and `make status`.
6. Commit `feat(18.7): <summary>` (or `fix`, `chore`) and `git push origin phase/18-flutter-app`.

## Finish with
A report: files changed, results of `make ci` and `make e2e`, the table criterion | met | evidence, rows added or closed in `TODO.md`, and small choices you made (also listed under "Decisions to review").
