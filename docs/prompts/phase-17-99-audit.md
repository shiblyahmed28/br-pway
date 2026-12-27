# 17.99: Phase audit: Dashboards for DG, ADG and CE

**Recommended model: opus**, because an audit must find what the builder overlooked. Start a fresh session. Claude Code: `/model opus`.

## Context
BR P-Way MMS. The steps 17.1, 17.2, 17.3, 17.4 are built on branch `phase/17-management`. This step checks the whole phase again, fixes what is wrong and closes it.

## Read first
- `AGENTS.md`: follow "Phase audit protocol" exactly
- `TODO.md`, `docs/WORKFLOW.md`, `docs/GAPS.md`, `docs/KPI.md`
- Every prompt `docs/prompts/phase-17-*.md` and the module documents they name
- `docs/audits/README.md`: report template

## Checks for this phase
- Calculate each KPI by hand for one store, one DEN, one zone and the country, and compare page, PDF, app API
- A CE, DEN and SSAE try to get figures outside their area
- A month with late entries and a re-opened return

## Steps
1. Check every acceptance criterion of every step against the code as it is now, not against earlier reports.
2. Look for gaps and bugs: the checks above, missing screens, missing refusals, missing empty and error states, rules that differ from `docs/WORKFLOW.md`.
3. Write each finding as a row in `TODO.md` with target 17.99, then fix it, bugs with a failing test first. Only a question that needs Shibly becomes "blocked", with options.
4. Run the full `make ci` and `make e2e`, and the full workflow in Chrome with every role. No row due in this phase may stay open.
5. Write `docs/audits/phase-17-audit.md`.
6. Bring every outdated `.md` file up to date, also prompts of later phases. Then `make status-check` and `make status`.
7. Commit `chore(17.99): phase 17 audit`, push, merge into `master`, push, tag `phase-17-done`, push the tag.

## Finish with
The audit result (PASS, PASS WITH BLOCKERS or FAIL), findings fixed, blocked questions with options, gate results.
