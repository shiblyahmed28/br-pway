# 12.99: Phase audit: Login by mobile number, people and offices

**Recommended model: opus**, because an audit must find what the builder overlooked. Start a fresh session. Claude Code: `/model opus`.

## Context
BR P-Way MMS. The steps 12.1, 12.2, 12.3 are built on branch `phase/12-login-people`. This step checks the whole phase again, fixes what is wrong and closes it.

## Read first
- `AGENTS.md`: follow "Phase audit protocol" exactly
- `TODO.md`, `docs/WORKFLOW.md`, `docs/GAPS.md`
- Every prompt `docs/prompts/phase-12-*.md` and the module documents they name
- `docs/audits/README.md`: report template

## Checks for this phase
- Try to get in with: an old Keycloak token, a stolen refresh token, a code of another number, an inactive person, a person of a store that is not live
- Every place that decides who may act uses `holders()`
- Lock-out cannot be used to block a whole office

## Steps
1. Check every acceptance criterion of every step against the code as it is now, not against earlier reports.
2. Look for gaps and bugs: the checks above, missing screens, missing refusals, missing empty and error states, rules that differ from `docs/WORKFLOW.md`.
3. Write each finding as a row in `TODO.md` with target 12.99, then fix it, bugs with a failing test first. Only a question that needs Shibly becomes "blocked", with options.
4. Run the full `make ci` and `make e2e`, and the full workflow in Chrome with every role. No row due in this phase may stay open.
5. Write `docs/audits/phase-12-audit.md`.
6. Bring every outdated `.md` file up to date, also prompts of later phases. Then `make status-check` and `make status`.
7. Commit `chore(12.99): phase 12 audit`, push, merge into `master`, push, tag `phase-12-done`, push the tag.

## Finish with
The audit result (PASS, PASS WITH BLOCKERS or FAIL), findings fixed, blocked questions with options, gate results.
