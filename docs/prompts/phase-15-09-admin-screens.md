# 15.9: Admin: settings, limits, memo numbers, people, offices, items

**Recommended model: sonnet**, because many forms on finished APIs. Claude Code: `/model sonnet`.

## Context
BR P-Way MMS is the material system of Bangladesh Railway for its 49 permanent way stores (SSAE/WAY). All data exists behind APIs. The Admin needs clear screens without a developer.

## Read first
- `AGENTS.md`: follow it strictly
- `TODO.md`: the rows for this step
- `docs/mockup/theme.html` (মাস্টার সেটিংস)
- `docs/WORKFLOW.md` (Master settings)
- `frontend/src/features/br-org/`
- `frontend/src/features/br-items/`
- `frontend/src/features/settings_registry/`
- `docs/modules/web-shell.md` (shell and shared parts, made in 15.1)

The decisions are already made in `docs/WORKFLOW.md`. Do not ask for them again and do not change them.

## Carried over (do first)
Run `make due PHASE=15.9`. Close every listed row; its "done when" is an acceptance criterion of this step. Known when this was planned: CO-205.

## Task
1. Settings by group with the plain sentence, default, current value, per-store differences, reason box and history. Before saving, one line says what will change.
2. Limits as a table per post with Excel in and out; memo numbers with preview; people with post, office, number, gang, acting person; offices as a tree with live state and the go-live checklist; section km and gangs; items with clean-up; notices and forms of the public page; message texts and delivery list; audit log.
3. Find the cause of the "Something went wrong" seen once on the office page (CO-205) and fix it, or prove with a test that the request before sign-in can no longer happen.

## Do not
- Do not edit or delete a migration, and do not reset a database to get past an error.
- Do not write rules in views or components. They belong in the services named above.
- Do not add colours, fonts or UI libraries. Use `docs/mockup/theme.html` and the tokens in `docs/mockup/README.md`.
- Do not copy sample people, quantities or kilometres from the mockup into code.

## Acceptance criteria
- [ ] Each row of "Master settings" can be changed on screen, with reason and history
- [ ] Adding a person takes one form, and the person can sign in at once
- [ ] Go-live is refused with the list of what is missing
- [ ] Playwright: change a setting, see it work in stock out, change it back
- [ ] Tests exist for every new service function and endpoint, including office scope and refused roles
- [ ] Every new user action has a Playwright test in `frontend/e2e/`, or this step changes nothing a user sees
- [ ] Labels exist in Bangla and English

## Completion protocol (required, in this order; see AGENTS.md)
1. `make ci`. Fix and run again until it passes.
2. `make e2e`. Fix and run again until it passes.
3. Manual test in Chrome: run and, where missing, first write the cases in `docs/MANUALS.md` for this step.
4. Check every acceptance criterion against the code, with evidence. Something you cannot finish gets a `CO` row (or `BUG` row) with a target step. It is never only mentioned in the report.
5. Update `docs/MANUALS.md`, `docs/modules/settings.md`, `TODO.md` and `CHANGELOG.md`. Then `make status-check` and `make status`.
6. Commit `feat(15.9): <summary>` (or `fix`, `chore`) and `git push origin phase/15-web-ui`.

## Finish with
A report: files changed, results of `make ci` and `make e2e`, the table criterion | met | evidence, rows added or closed in `TODO.md`, and small choices you made (also listed under "Decisions to review").
