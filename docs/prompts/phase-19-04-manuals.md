# 19.4: User guides in Bangla

**Recommended model: sonnet**, because writing from finished screens. Claude Code: `/model sonnet`.

## Context
BR P-Way MMS is the material system of Bangladesh Railway for its 49 permanent way stores (SSAE/WAY). The home page offers guides for each role.

## Read first
- `AGENTS.md`: follow it strictly
- `TODO.md`: the rows for this step
- `docs/WORKFLOW.md`
- `docs/MANUALS.md`
- `docs/mockup/theme.html` (ফরম ও নির্দেশিকা)

The decisions are already made in `docs/WORKFLOW.md`. Do not ask for them again and do not change them.

## Carried over (do first)
Run `make due PHASE=19.4`. Close every listed row; its "done when" is an acceptance criterion of this step. Known when this was planned: none.

## Task
1. Four Bangla guides as PDF with pictures of the real screens: mate and keyman (4 pages), keeper, SSAE and AEN/SAEN, top management. One Admin guide. Simple words, one task per page: when, steps, what can go wrong.
2. Made by a command from Markdown and fresh screenshots, so a changed screen gives a new guide.
3. Short help text on each page, from the same source.

## Do not
- Do not edit or delete a migration, and do not reset a database to get past an error.
- Do not write rules in views or components. They belong in the services named above.

## Acceptance criteria
- [ ] Each guide opens from the public page
- [ ] Screenshots are made from the present build (date on the last page)
- [ ] A person who was not in the project can do a requisition with the guide alone (manual-test row)
- [ ] Tests exist for every new service function and endpoint, including office scope and refused roles
- [ ] Every new user action has a Playwright test in `frontend/e2e/`, or this step changes nothing a user sees
- [ ] Labels exist in Bangla and English

## Completion protocol (required, in this order; see AGENTS.md)
1. `make ci`. Fix and run again until it passes.
2. `make e2e`. Fix and run again until it passes.
3. Manual test in Chrome: run and, where missing, first write the cases in `docs/MANUALS.md` for this step.
4. Check every acceptance criterion against the code, with evidence. Something you cannot finish gets a `CO` row (or `BUG` row) with a target step. It is never only mentioned in the report.
5. Update `docs/MANUALS.md`, `TODO.md` and `CHANGELOG.md`. Then `make status-check` and `make status`.
6. Commit `feat(19.4): <summary>` (or `fix`, `chore`) and `git push origin phase/19-go-live`.

## Finish with
A report: files changed, results of `make ci` and `make e2e`, the table criterion | met | evidence, rows added or closed in `TODO.md`, and small choices you made (also listed under "Decisions to review").
