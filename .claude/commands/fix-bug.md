---
description: Fix a bug test-first, pass both gates, update docs, commit + push
argument-hint: <BUG-NNN or a description of the bug>
---
Fix bug: $ARGUMENTS

1. Read AGENTS.md. If the bug isn't in TODO.md → Bugs yet, add it as the next BUG-NNN, with steps, expected result, actual result and target `now`. If it is already listed, set its target to `now`.
2. Find the cause. Read the relevant module doc and code, and explain the cause in 2–3 lines.
3. Create the branch `fix/NNN-<slug>` from `master`.
4. **Write a failing test that reproduces the bug first** (pytest, or Playwright if the bug shows in the UI), then fix it with the smallest change.
5. Update the docs if behaviour changed (follow the AGENTS.md matrix). Mark the bug `done (fix/NNN-<slug>)` in TODO.md and add a CHANGELOG "Fixed" entry.
6. `make ci` and `make e2e` must both pass. If they fail, set the bug back to `open` until the cause is fixed. Then run `make status`.
7. Commit `fix(BUG-NNN): <summary>` and `git push origin fix/NNN-<slug>`. Merge into `master` only after I say OK.
8. Report the cause, the fix, the test added, and the gate results.
