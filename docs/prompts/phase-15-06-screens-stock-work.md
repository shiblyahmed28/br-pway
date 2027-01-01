# 15.6: Stock, returns, damage, count, purchase

**Recommended model: sonnet**, because rules are on the server, layout is given. Claude Code: `/model sonnet`.

## Context
BR P-Way MMS is the material system of Bangladesh Railway for its 49 permanent way stores (SSAE/WAY). The remaining store screens.

## Read first
- `AGENTS.md`: follow it strictly
- `TODO.md`: the rows for this step
- `docs/mockup/theme.html` (বর্তমান মজুদ, ফেরত ও উদ্ধার, ক্ষতি, ক্রয় চাহিদা, মজুদ গণনা)
- `frontend/src/features/br-store/`
- `frontend/src/features/br-purchase/`
- `docs/modules/web-shell.md` (shell and shared parts, made in 15.1)

The decisions are already made in `docs/WORKFLOW.md`. Do not ask for them again and do not change them.

## Carried over (do first)
Run `make due PHASE=15.6`. Close every listed row; its "done when" is an acceptance criterion of this step. Known when this was planned: none.

## Task
1. Current stock: filters, list, item with big figure and ledger on the right, Excel. States: on hand, waiting, on the way, blocked.
2. Returns and recovery, damage, category move, count with differences, purchase requisition with suggested quantities, opening stock.
3. Lists of 526 items scroll smoothly; the server pages and sorts. Filters stay in the address, so a link can be shared.
4. Remove the old pages these replace.

## Do not
- Do not edit or delete a migration, and do not reset a database to get past an error.
- Do not write rules in views or components. They belong in the services named above.
- Do not add colours, fonts or UI libraries. Use `docs/mockup/theme.html` and the tokens in `docs/mockup/README.md`.
- Do not copy sample people, quantities or kilometres from the mockup into code.

## Acceptance criteria
- [ ] Match with the mockup, screenshots in the report
- [ ] Stock list answers in under 500 ms with 49 stores and 526 items each (measured, written down)
- [ ] Playwright: count with a difference, damage with photo, purchase requisition
- [ ] Tests exist for every new service function and endpoint, including office scope and refused roles
- [ ] Every new user action has a Playwright test in `frontend/e2e/`, or this step changes nothing a user sees
- [ ] Labels exist in Bangla and English

## Completion protocol (required, in this order; see AGENTS.md)
1. `make ci`. Fix and run again until it passes.
2. `make e2e`. Fix and run again until it passes.
3. Manual test in Chrome: run and, where missing, first write the cases in `docs/MANUALS.md` for this step.
4. Check every acceptance criterion against the code, with evidence. Something you cannot finish gets a `CO` row (or `BUG` row) with a target step. It is never only mentioned in the report.
5. Update `docs/MANUALS.md`, `docs/API.md`, `TODO.md` and `CHANGELOG.md`. Then `make status-check` and `make status`.
6. Commit `feat(15.6): <summary>` (or `fix`, `chore`) and `git push origin phase/15-web-ui`.

## Finish with
A report: files changed, results of `make ci` and `make e2e`, the table criterion | met | evidence, rows added or closed in `TODO.md`, and small choices you made (also listed under "Decisions to review").
