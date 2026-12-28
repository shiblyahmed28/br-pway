---
description: Run one planned sub-phase end to end (build → gates → verify → docs → commit + push)
argument-hint: <sub-phase id or prompt file, e.g. 1.3 or docs/prompts/phase-01-03-api.md>
---
Start sub-phase: $ARGUMENTS

1. Read AGENTS.md, TODO.md and docs/STRUCTURE.md.
2. Find the prompt for this sub-phase in docs/prompts/, and read every file it lists under "Read first".
3. Tell me the recommended model from TODO.md, why, and the `/model` command. Wait unless in auto-mode.
   Run `make due PHASE=X.Y`. Include every listed carry-over and bug in this sub-phase.
4. Show a short plan (files to create or change, unit tests and Playwright tests to add) and wait for my OK (not in auto-mode).
5. Check out the phase branch `phase/NN-<slug>`. Create it from `master` if this is the phase's first sub-phase. Then implement.
6. Run the **sub-phase completion protocol** in AGENTS.md, step by step:
   - `make ci` until it passes
   - `make e2e` until it passes
   - manual test in Chrome
   - check every acceptance criterion in the prompt, with evidence
   - update TODO.md, the docs in the doc-update matrix, and CHANGELOG.md, record `model:<used>` on the TODO.md line, then `make status-check` and `make status`
   - commit `<type>(X.Y): <summary>` and `git push origin phase/NN-<slug>`
7. Report: files changed, the gate results, the acceptance-criteria table, and anything left TBD.
8. If this was the **last sub-phase of the phase**, tell me to run `/phase-audit NN` next.
