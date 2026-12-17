---
description: Fix a bug — log BUG-NNN, failing test first, fix on a fix/ branch, update docs.
argument-hint: "<what is wrong: steps, expected, actual>"
---

# /fix-bug $ARGUMENTS

1. Log the bug in `TODO.md` → Bugs as the next `BUG-NNN` with steps to reproduce, expected and actual ("$ARGUMENTS").
2. Create branch `fix/NNN-<slug>` (during phases 0–8 fix on `master` instead — D-019).
3. Reproduce it. **Write a failing test first** (pytest, vitest or Playwright) and show it failing.
4. Fix the cause in `services.py`/`selectors.py` (not in views or components). Never weaken another test.
5. `make check` (+ `make e2e` if UI) green. If behaviour changed, update the module doc and MANUALS.md.
6. Move the bug to Done, add a CHANGELOG entry under Fixed, commit `fix(<module>): BUG-NNN <title>`, merge to `master`.
7. Report in the AGENTS.md format.
