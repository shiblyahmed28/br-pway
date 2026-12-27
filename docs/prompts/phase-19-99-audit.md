# 19.99: Phase audit: Ready for the pilot

**Recommended model: opus**, because an audit must find what the builder overlooked. Start a fresh session. Claude Code: `/model opus`.

## Context
BR P-Way MMS. The steps 19.1, 19.2, 19.3, 19.4, 19.5 are built on branch `phase/19-go-live`. This step checks the whole phase again, fixes what is wrong and closes it.

## Read first
- `AGENTS.md`: follow "Phase audit protocol" exactly
- `TODO.md`, `docs/WORKFLOW.md`, `docs/GAPS.md`, `docs/KPI.md`
- Every prompt `docs/prompts/phase-19-*.md` and the module documents they name
- `docs/audits/README.md`: report template

## Checks for this phase
- This audit covers all phases: read every earlier audit report and check that nothing was moved on silently
- Walk the demo script and the four guides on a fresh installation
- The report gives a clear yes or no for the pilot in the West zone, with reasons

## Steps
1. Check every acceptance criterion of every step against the code as it is now, not against earlier reports.
2. Look for gaps and bugs: the checks above, missing screens, missing refusals, missing empty and error states, rules that differ from `docs/WORKFLOW.md`.
3. Write each finding as a row in `TODO.md` with target 19.99, then fix it, bugs with a failing test first. Only a question that needs Shibly becomes "blocked", with options.
4. Run the full `make ci` and `make e2e`, and the full workflow in Chrome with every role and in the app. No row due in this phase may stay open.
5. Write `docs/audits/phase-19-audit.md`.
6. Bring every outdated `.md` file up to date, also prompts of later phases. Then `make status-check` and `make status`.
7. Commit `chore(19.99): phase 19 audit`, push, merge into `master`, push, tag `phase-19-done`, push the tag.

## Finish with
The audit result (PASS, PASS WITH BLOCKERS or FAIL), findings fixed, blocked questions with options, gate results.
