# 15.10: Remove the old web app parts

**Recommended model: sonnet**, because clean-up protected by tests. Claude Code: `/model sonnet`.

## Context
BR P-Way MMS is the material system of Bangladesh Railway for its 49 permanent way stores (SSAE/WAY). All screens now exist in the new look. Old pages, styles and texts must go before the map and dashboards are built.

## Read first
- `AGENTS.md`: follow it strictly
- `TODO.md`: the rows for this step
- `frontend/src/routes/router.tsx`
- `frontend/src/features/`
- `frontend/src/i18n/`
- `docs/STRUCTURE.md`
- `docs/modules/web-shell.md` (shell and shared parts, made in 15.1)

The decisions are already made in `docs/WORKFLOW.md`. Do not ask for them again and do not change them.

## Carried over (do first)
Run `make due PHASE=15.10`. Close every listed row; its "done when" is an acceptance criterion of this step. Known when this was planned: none.

## Task
1. List all routes with the mockup screen they belong to. Remove routes, pages, styles, texts, API files and tests that belong to none. The rail map page stays until 16.2, the HQ dashboard until 17.3.
2. Find unused exports and packages and remove them. Record the size of the built app before and after.
3. Go through every page in Bangla and English: no missing text, no mixed digits, no text cut off at 1366 px.

## Do not
- Do not edit or delete a migration, and do not reset a database to get past an error.
- Do not write rules in views or components. They belong in the services named above.
- Do not add colours, fonts or UI libraries. Use `docs/mockup/theme.html` and the tokens in `docs/mockup/README.md`.
- Do not copy sample people, quantities or kilometres from the mockup into code.

## Acceptance criteria
- [ ] Route table in `docs/STRUCTURE.md` with screen, role and mockup name for every route
- [ ] No unused export, text key or package (tool output in the report)
- [ ] Screenshots of every page in Bangla and English
- [ ] Tests exist for every new service function and endpoint, including office scope and refused roles
- [ ] Every new user action has a Playwright test in `frontend/e2e/`, or this step changes nothing a user sees
- [ ] Labels exist in Bangla and English

## Completion protocol (required, in this order; see AGENTS.md)
1. `make ci`. Fix and run again until it passes.
2. `make e2e`. Fix and run again until it passes.
3. Manual test in Chrome: run and, where missing, first write the cases in `docs/MANUALS.md` for this step.
4. Check every acceptance criterion against the code, with evidence. Something you cannot finish gets a `CO` row (or `BUG` row) with a target step. It is never only mentioned in the report.
5. Update `docs/STRUCTURE.md`, `docs/MANUALS.md`, `TODO.md` and `CHANGELOG.md`. Then `make status-check` and `make status`.
6. Commit `feat(15.10): <summary>` (or `fix`, `chore`) and `git push origin phase/15-web-ui`.

## Finish with
A report: files changed, results of `make ci` and `make e2e`, the table criterion | met | evidence, rows added or closed in `TODO.md`, and small choices you made (also listed under "Decisions to review").

This was the last step of the phase. Next: `docs/prompts/phase-15-99-audit.md`.
