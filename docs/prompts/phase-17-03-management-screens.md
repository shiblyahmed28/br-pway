# 17.3: DG, ADG and CE pages

**Recommended model: sonnet**, because layout is given, data is ready. Claude Code: `/model sonnet`.

## Context
BR P-Way MMS is the material system of Bangladesh Railway for its 49 permanent way stores (SSAE/WAY). The mockup shows all three pages with working filters, tables and charts.

## Read first
- `AGENTS.md`: follow it strictly
- `TODO.md`: the rows for this step
- `docs/mockup/theme.html` (DG, ADG, CE ড্যাশবোর্ড)
- `docs/KPI.md`
- `frontend/src/features/br-dash/`
- `frontend/src/components/`
- `docs/modules/web-shell.md` (shell and shared parts, made in 15.1)

The decisions are already made in `docs/WORKFLOW.md`. Do not ask for them again and do not change them.

## Carried over (do first)
Run `make due PHASE=17.3`. Close every listed row; its "done when" is an acceptance criterion of this step. Known when this was planned: none.

## Task
1. Page with KPI grid, four tabs and filters as in the mockup. DG: map of store condition. ADG: map and DEN comparison. CE: waiting decisions, own zone only.
2. KPI tile: name, figure, change with words "better" or "worse", target, small trend. Click opens its tab.
3. Charts by the rules in `docs/KPI.md`, each with a table view and exact values on hover, touch and keyboard. Comparison table with drill down to stores and back, filters in the address.
4. Print view on A4 landscape, two pages, same figures.
5. Remove the old HQ dashboard pages.

## Do not
- Do not edit or delete a migration, and do not reset a database to get past an error.
- Do not write rules in views or components. They belong in the services named above.
- Do not add colours, fonts or UI libraries. Use `docs/mockup/theme.html` and the tokens in `docs/mockup/README.md`.
- Do not copy sample people, quantities or kilometres from the mockup into code.

## Acceptance criteria
- [ ] Match with the mockup, screenshots for all three roles and four tabs
- [ ] Empty system: every place shows "তথ্য নেই", nothing breaks, no zero is invented
- [ ] Bangla and English, 1366 px and phone width
- [ ] Playwright: DG filters West, opens a DEN, opens a store on the map
- [ ] Tests exist for every new service function and endpoint, including office scope and refused roles
- [ ] Every new user action has a Playwright test in `frontend/e2e/`, or this step changes nothing a user sees
- [ ] Labels exist in Bangla and English

## Completion protocol (required, in this order; see AGENTS.md)
1. `make ci`. Fix and run again until it passes.
2. `make e2e`. Fix and run again until it passes.
3. Manual test in Chrome: run and, where missing, first write the cases in `docs/MANUALS.md` for this step.
4. Check every acceptance criterion against the code, with evidence. Something you cannot finish gets a `CO` row (or `BUG` row) with a target step. It is never only mentioned in the report.
5. Update `docs/modules/br_dash.md`, `docs/MANUALS.md`, `TODO.md` and `CHANGELOG.md`. Then `make status-check` and `make status`.
6. Commit `feat(17.3): <summary>` (or `fix`, `chore`) and `git push origin phase/17-management`.

## Finish with
A report: files changed, results of `make ci` and `make e2e`, the table criterion | met | evidence, rows added or closed in `TODO.md`, and small choices you made (also listed under "Decisions to review").
