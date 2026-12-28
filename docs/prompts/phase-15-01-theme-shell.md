# 15.1: Theme, shell and shared parts

**Recommended model: opus**, because every screen is built from these parts. Claude Code: `/model opus`.

## Context
BR P-Way MMS is the material system of Bangladesh Railway for its 49 permanent way stores (SSAE/WAY). The web app uses the old green theme and a sidebar shell. `docs/mockup/theme.html` is the new look.

## Read first
- `AGENTS.md`: follow it strictly
- `TODO.md`: the rows for this step
- `docs/mockup/README.md`
- `docs/mockup/theme.html`
- `frontend/src/theme/`
- `frontend/src/layouts/br/`
- `frontend/src/components/`
- `frontend/src/theme/no-literals.test.ts`

The decisions are already made in `docs/WORKFLOW.md`. Do not ask for them again and do not change them.

## Carried over (do first)
Run `make due PHASE=15.1`. Close every listed row; its "done when" is an acceptance criterion of this step. Known when this was planned: none.

## Task
1. Put the tokens in `frontend/src/theme/br/tokens.ts` and CSS variables. Bundle the Noto Sans Bengali variable font with weight and width. Remove Hind Siliguri, Inter and the old theme choices.
2. New shell: blue top bar with emblem, system name and office, messages, person menu; yellow stripe; one row of menu words per role as in the mockup. On a narrow screen the menu row scrolls. Remove the sidebar.
3. Shared parts with stories in a page `/dev/ui` (only in debug mode): page title with actions, sheet, table, register with paper on the right, state dot, warning line, tabs, key and value list, quantity stepper, OTP box, step track, bar, KPI tile, line chart, paired bars, paper frame, empty, loading and error states.
4. Ant Design stays for tables, selects, dates, dialogs and forms, themed until it cannot be told from the mockup. ECharts stays for charts with the colours of `docs/KPI.md`.
5. Text sizes A-, A, A+ and Bangla and English switch stay, in the person menu.

## Do not
- Do not edit or delete a migration, and do not reset a database to get past an error.
- Do not write rules in views or components. They belong in the services named above.
- Do not add colours, fonts or UI libraries. Use `docs/mockup/theme.html` and the tokens in `docs/mockup/README.md`.
- Do not copy sample people, quantities or kilometres from the mockup into code.

## Acceptance criteria
- [ ] `/dev/ui` next to the mockup: list of differences is empty or explained
- [ ] No green colour value in `frontend/src` (test), except the emblem file
- [ ] Contrast of all text is at least 4.5:1 (test over the tokens)
- [ ] Keyboard can reach and operate every shared part, with visible focus
- [ ] Tests exist for every new service function and endpoint, including office scope and refused roles
- [ ] Every new user action has a Playwright test in `frontend/e2e/`, or this step changes nothing a user sees
- [ ] Labels exist in Bangla and English

## Completion protocol (required, in this order; see AGENTS.md)
1. `make ci`. Fix and run again until it passes.
2. `make e2e`. Fix and run again until it passes.
3. Manual test in Chrome: run and, where missing, first write the cases in `docs/MANUALS.md` for this step.
4. Check every acceptance criterion against the code, with evidence. Something you cannot finish gets a `CO` row (or `BUG` row) with a target step. It is never only mentioned in the report.
5. Update `docs/mockup/README.md`, `docs/STRUCTURE.md`, `docs/DECISIONS.md`, `TODO.md` and `CHANGELOG.md`. Then `make status-check` and `make status`.
6. Commit `feat(15.1): <summary>` (or `fix`, `chore`) and `git push origin phase/15-web-ui`.

## Finish with
A report: files changed, results of `make ci` and `make e2e`, the table criterion | met | evidence, rows added or closed in `TODO.md`, and small choices you made (also listed under "Decisions to review").
