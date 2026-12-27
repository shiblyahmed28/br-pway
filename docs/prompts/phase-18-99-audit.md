# 18.99: Phase audit: Flutter app

**Recommended model: opus**, because an audit must find what the builder overlooked. Start a fresh session. Claude Code: `/model opus`.

## Context
BR P-Way MMS. The steps 18.1, 18.2, 18.3, 18.4, 18.5, 18.6, 18.7, 18.8 are built on branch `phase/18-flutter-app`. This step checks the whole phase again, fixes what is wrong and closes it.

## Read first
- `AGENTS.md`: follow "Phase audit protocol" exactly
- `TODO.md`, `docs/WORKFLOW.md`, `docs/GAPS.md`
- Every prompt `docs/prompts/phase-18-*.md` and the module documents they name
- `docs/audits/README.md`: report template

## Checks for this phase
- Lose the network at every step of every paper, then compare phone and server
- Two phones and one web page answer the same paper
- Update from the first to the last APK with unsent work

## Steps
1. Check every acceptance criterion of every step against the code as it is now, not against earlier reports.
2. Look for gaps and bugs: the checks above, missing screens, missing refusals, missing empty and error states, rules that differ from `docs/WORKFLOW.md`.
3. Write each finding as a row in `TODO.md` with target 18.99, then fix it, bugs with a failing test first. Only a question that needs Shibly becomes "blocked", with options.
4. Run the full `make ci` and `make e2e`, and the full workflow in Chrome with every role and in the app. No row due in this phase may stay open.
5. Write `docs/audits/phase-18-audit.md`.
6. Bring every outdated `.md` file up to date, also prompts of later phases. Then `make status-check` and `make status`.
7. Commit `chore(18.99): phase 18 audit`, push, merge into `master`, push, tag `phase-18-done`, push the tag.

## Finish with
The audit result (PASS, PASS WITH BLOCKERS or FAIL), findings fixed, blocked questions with options, gate results.
