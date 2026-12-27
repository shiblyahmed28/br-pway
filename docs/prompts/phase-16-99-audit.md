# 16.99: Phase audit: Rail map

**Recommended model: opus**, because an audit must find what the builder overlooked. Start a fresh session. Claude Code: `/model opus`.

## Context
BR P-Way MMS. The steps 16.1, 16.2, 16.3 are built on branch `phase/16-rail-map`. This step checks the whole phase again, fixes what is wrong and closes it.

## Read first
- `AGENTS.md`: follow "Phase audit protocol" exactly
- `TODO.md`, `docs/WORKFLOW.md`, `docs/GAPS.md`
- Every prompt `docs/prompts/phase-16-*.md` and the module documents they name
- `docs/audits/README.md`: report template

## Checks for this phase
- Click 20 random sections and 10 stations and compare with the source data
- Try the map as mate, SSAE, DEN and CE: nobody sees more than allowed
- Map without the background file and on a slow connection

## Steps
1. Check every acceptance criterion of every step against the code as it is now, not against earlier reports.
2. Look for gaps and bugs: the checks above, missing screens, missing refusals, missing empty and error states, rules that differ from `docs/WORKFLOW.md`.
3. Write each finding as a row in `TODO.md` with target 16.99, then fix it, bugs with a failing test first. Only a question that needs Shibly becomes "blocked", with options.
4. Run the full `make ci` and `make e2e`, and the full workflow in Chrome with every role. No row due in this phase may stay open.
5. Write `docs/audits/phase-16-audit.md`.
6. Bring every outdated `.md` file up to date, also prompts of later phases. Then `make status-check` and `make status`.
7. Commit `chore(16.99): phase 16 audit`, push, merge into `master`, push, tag `phase-16-done`, push the tag.

## Finish with
The audit result (PASS, PASS WITH BLOCKERS or FAIL), findings fixed, blocked questions with options, gate results.
