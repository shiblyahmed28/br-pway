---
description: Run one build prompt (phase sub-phase) end to end — build, test, update docs, commit, report.
argument-hint: "<sub-phase id, e.g. 5.2>"
---

# /start-task $ARGUMENTS

Run sub-phase **$ARGUMENTS** of Smart Inventory.

1. Read `AGENTS.md`, `TODO.md`, `docs/STRUCTURE.md` and `docs/prompts/README.md`. Find the prompt file for
   `$ARGUMENTS` in the Plan table (`docs/prompts/phase-XX-YY-<slug>.md`). If none matches, list the prompt files and stop.
2. Check `TODO.md`: every earlier sub-phase must be in Done (optional ones may be DEFERRED). If not, stop and name the missing one.
3. `git status` must be clean and on `master`. If not, stop and report — never stash or discard someone's work.
4. Run `make check` (from 0.2 on). If it is red before you start, fix that first without weakening tests and say so in the report.
5. Read the prompt and everything in its "Read first". If something is truly blocking (AGENTS.md → When to ask), ask and wait.
   Otherwise decide, add a D-entry to `docs/DECISIONS.md`, and continue.
6. Make a task list: one item per Task step, plus "Acceptance check", "Docs", "Commit".
7. Build in this order: models + migrations → services/selectors → API → backend tests → frontend → frontend tests → e2e → security checks.
   Respect "Do not touch".
8. Prove every acceptance criterion (test name or command output). Run `make check` (and `make e2e` when the prompt says so).
9. Update docs exactly as the prompt's "Update docs" section and the AGENTS.md matrix say. Move the item to Done in `TODO.md`.
10. Commit once on `master` with the message in the prompt's "Commit" section. Do not push unless asked.
11. Print the report (AGENTS.md → Report format). The ➡️ line is the next prompt file, or `/audit-phase <n>` after the
    last sub-phase of a phase.
