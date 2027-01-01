# 15.4: Stock out and requisition screens

**Recommended model: sonnet**, because rules are on the server, layout is given. Claude Code: `/model sonnet`.

## Context
BR P-Way MMS is the material system of Bangladesh Railway for its 49 permanent way stores (SSAE/WAY). Backend from 13.2 to 13.4 and papers from 14.2 are ready.

## Read first
- `AGENTS.md`: follow it strictly
- `TODO.md`: the rows for this step
- `docs/mockup/theme.html` (সরাসরি স্টক আউট, চাহিদাপত্র)
- `frontend/src/features/br-store/`
- `frontend/src/api/brDirectOut.ts`
- `frontend/src/api/brRequisitions.ts`
- `docs/modules/web-shell.md` (shell and shared parts, made in 15.1)

The decisions are already made in `docs/WORKFLOW.md`. Do not ask for them again and do not change them.

## Carried over (do first)
Run `make due PHASE=15.4`. Close every listed row; its "done when" is an acceptance criterion of this step. Known when this was planned: CO-204.

## Task
1. Stock out: form on the left, live challan and send button on the right. Limits and stock per line while typing. Lines above the limit are named. OTP step in the same place, then result with print.
2. The item picker offers only items the store holds, and the category follows the chosen item (closes CO-204).
3. Requisitions: register left, paper right, with limit and stock per line, approve, approve less, cut to the limit, send back, reject with reason, mark ready, issue with OTP.
4. Drafts are kept on the server while typing. Leaving with unsaved input asks first.
5. Remove the old pages and parts these replace, with their tests and texts.

## Do not
- Do not edit or delete a migration, and do not reset a database to get past an error.
- Do not write rules in views or components. They belong in the services named above.
- Do not add colours, fonts or UI libraries. Use `docs/mockup/theme.html` and the tokens in `docs/mockup/README.md`.
- Do not copy sample people, quantities or kilometres from the mockup into code.

## Acceptance criteria
- [ ] Screens match the mockup at 1366 and 1920 px (screenshots in the report)
- [ ] Usable with the keyboard only, from the first field to printing
- [ ] Playwright: the example of 13.3, and a requisition from request to challan
- [ ] Tests exist for every new service function and endpoint, including office scope and refused roles
- [ ] Every new user action has a Playwright test in `frontend/e2e/`, or this step changes nothing a user sees
- [ ] Labels exist in Bangla and English

## Completion protocol (required, in this order; see AGENTS.md)
1. `make ci`. Fix and run again until it passes.
2. `make e2e`. Fix and run again until it passes.
3. Manual test in Chrome: run and, where missing, first write the cases in `docs/MANUALS.md` for this step.
4. Check every acceptance criterion against the code, with evidence. Something you cannot finish gets a `CO` row (or `BUG` row) with a target step. It is never only mentioned in the report.
5. Update `docs/modules/br_store.md`, `docs/MANUALS.md`, `TODO.md` and `CHANGELOG.md`. Then `make status-check` and `make status`.
6. Commit `feat(15.4): <summary>` (or `fix`, `chore`) and `git push origin phase/15-web-ui`.

## Finish with
A report: files changed, results of `make ci` and `make e2e`, the table criterion | met | evidence, rows added or closed in `TODO.md`, and small choices you made (also listed under "Decisions to review").
