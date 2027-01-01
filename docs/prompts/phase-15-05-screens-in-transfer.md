# 15.5: Stock in and transfer screens

**Recommended model: sonnet**, because rules are on the server, layout is given. Claude Code: `/model sonnet`.

## Context
BR P-Way MMS is the material system of Bangladesh Railway for its 49 permanent way stores (SSAE/WAY). Backend from 13.5 and 13.6 is ready.

## Read first
- `AGENTS.md`: follow it strictly
- `TODO.md`: the rows for this step
- `docs/mockup/theme.html` (মাল প্রাপ্তি, স্থানান্তর)
- `frontend/src/features/br-store/StockInPage.tsx`
- `frontend/src/features/br-transfer/`
- `docs/modules/web-shell.md` (shell and shared parts, made in 15.1)

The decisions are already made in `docs/WORKFLOW.md`. Do not ask for them again and do not change them.

## Carried over (do first)
Run `make due PHASE=15.5`. Close every listed row; its "done when" is an acceptance criterion of this step. Known when this was planned: none.

## Task
1. Stock in: register and paper; new receipt with source, voucher, real date, lines with "on voucher" and "received", photos. A sent back paper shows the reason first and is corrected in place.
2. Photo upload: rotate, JPG, PNG and PDF, large photos made smaller in the browser, a hint when a photo is unreadable small.
3. Late entry texts appear while choosing the date: which month it will count in, and when a reason is needed.
4. Transfers: ask, find stores with spare stock, order with several lines, dispatch with OTP, receive per line. Remove the old pages.

## Do not
- Do not edit or delete a migration, and do not reset a database to get past an error.
- Do not write rules in views or components. They belong in the services named above.
- Do not add colours, fonts or UI libraries. Use `docs/mockup/theme.html` and the tokens in `docs/mockup/README.md`.
- Do not copy sample people, quantities or kilometres from the mockup into code.

## Acceptance criteria
- [ ] Choosing 29 November shows the month it will count in, for an open and a submitted November
- [ ] Match with the mockup, screenshots in the report
- [ ] Playwright: receipt sent back and corrected; transfer with a short line
- [ ] Tests exist for every new service function and endpoint, including office scope and refused roles
- [ ] Every new user action has a Playwright test in `frontend/e2e/`, or this step changes nothing a user sees
- [ ] Labels exist in Bangla and English

## Completion protocol (required, in this order; see AGENTS.md)
1. `make ci`. Fix and run again until it passes.
2. `make e2e`. Fix and run again until it passes.
3. Manual test in Chrome: run and, where missing, first write the cases in `docs/MANUALS.md` for this step.
4. Check every acceptance criterion against the code, with evidence. Something you cannot finish gets a `CO` row (or `BUG` row) with a target step. It is never only mentioned in the report.
5. Update `docs/modules/br_store.md`, `docs/modules/br_transfer.md`, `docs/MANUALS.md`, `TODO.md` and `CHANGELOG.md`. Then `make status-check` and `make status`.
6. Commit `feat(15.5): <summary>` (or `fix`, `chore`) and `git push origin phase/15-web-ui`.

## Finish with
A report: files changed, results of `make ci` and `make e2e`, the table criterion | met | evidence, rows added or closed in `TODO.md`, and small choices you made (also listed under "Decisions to review").
