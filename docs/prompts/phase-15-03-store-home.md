# 15.3: Home of SSAE and Store Keeper

**Recommended model: opus**, because the line diagram is new and needs real data. Claude Code: `/model opus`.

## Context
BR P-Way MMS is the material system of Bangladesh Railway for its 49 permanent way stores (SSAE/WAY). The approved home starts with the line of the store's own section, then what needs a decision.

## Read first
- `AGENTS.md`: follow it strictly
- `TODO.md`: the rows for this step
- `docs/mockup/theme.html` (SSAE হোম)
- `backend/apps/br_dash/selectors.py`
- `backend/apps/br_org/models.py` (Section, Gang)
- `frontend/src/features/br-dash/`
- `docs/modules/web-shell.md` (shell and shared parts, made in 15.1)

The decisions are already made in `docs/WORKFLOW.md`. Do not ask for them again and do not change them.

## Carried over (do first)
Run `make due PHASE=15.3`. Close every listed row; its "done when" is an acceptance criterion of this step. Known when this was planned: none.

## Task
1. API `store-home`: section line (stations with km, gang ranges, open requests with km), tasks, low items, recent challans, state of the monthly return, categories.
2. Line diagram as SVG component: rails, sleepers, station boards, km marks, gangs, red marks where material is asked for. Clicking a gang or mark opens those requisitions. If a store has no km data, show the sentence "সেকশনের কিমি তথ্য এখনও দেওয়া হয়নি" with a link for the Admin, not an invented line.
3. Several branches of one store: one line under the other. Table form of the same data for screen readers.
4. SSAE sees "needs your decision", keeper sees "your work left". Same page, other words and buttons, as in the mockup.

## Do not
- Do not edit or delete a migration, and do not reset a database to get past an error.
- Do not write rules in views or components. They belong in the services named above.
- Do not add colours, fonts or UI libraries. Use `docs/mockup/theme.html` and the tokens in `docs/mockup/README.md`.
- Do not copy sample people, quantities or kilometres from the mockup into code.

## Acceptance criteria
- [ ] The diagram uses the store's own sections and gangs (test with two branches)
- [ ] Every number opens the list behind it with the same count
- [ ] The page loads with at most 15 database queries (test)
- [ ] Playwright for SSAE and keeper
- [ ] Tests exist for every new service function and endpoint, including office scope and refused roles
- [ ] Every new user action has a Playwright test in `frontend/e2e/`, or this step changes nothing a user sees
- [ ] Labels exist in Bangla and English

## Completion protocol (required, in this order; see AGENTS.md)
1. `make ci`. Fix and run again until it passes.
2. `make e2e`. Fix and run again until it passes.
3. Manual test in Chrome: run and, where missing, first write the cases in `docs/MANUALS.md` for this step.
4. Check every acceptance criterion against the code, with evidence. Something you cannot finish gets a `CO` row (or `BUG` row) with a target step. It is never only mentioned in the report.
5. Update `docs/modules/br_dash.md`, `docs/API.md`, `TODO.md` and `CHANGELOG.md`. Then `make status-check` and `make status`.
6. Commit `feat(15.3): <summary>` (or `fix`, `chore`) and `git push origin phase/15-web-ui`.

## Finish with
A report: files changed, results of `make ci` and `make e2e`, the table criterion | met | evidence, rows added or closed in `TODO.md`, and small choices you made (also listed under "Decisions to review").
