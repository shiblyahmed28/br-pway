---
description: Full audit of a finished phase: re-verify, find gaps and bugs, fix, full gates, report, merge, tag
argument-hint: <phase number, e.g. 1>
---
Phase audit for phase: $ARGUMENTS

Follow the **phase audit protocol** in AGENTS.md. In detail:

1. Read AGENTS.md, TODO.md, docs/REQUIREMENTS.md, the module docs for this phase, and **every** prompt `docs/prompts/phase-NN-*.md`.
2. **Acceptance audit:** for every sub-phase, check every acceptance criterion against the code as it is now (not against earlier reports). Build a table: sub-phase | criterion | met? | evidence.
3. **Gap and bug hunt:** look for
   - endpoints with no screen, screens with no endpoint, flows with no Playwright test
   - missing permission checks per role, missing validation, missing empty, loading and error states
   - rule violations (logic outside `services.py`, hardcoded demo data, external calls not behind an adapter, colours or fonts not from the theme tokens)
   - docs that no longer match the code (DATABASE.md, API.md, STRUCTURE.md, MANUALS.md, .env.example)
4. Log every finding in TODO.md (bugs as `BUG-NNN` and gaps as `CO-NNN`, both with target NN.99). Fix each one, bugs test-first. If something needs my decision, mark it **blocked**, write the question down, and don't guess.
5. Run the full `make ci` and `make e2e`, then manually test in Chrome: every test case of the phase and the full workflow across all roles. Check that every carry-over and bug targeting this phase is closed.
6. Write `docs/audits/phase-NN-audit.md` from the template in `docs/audits/README.md`. Result: **PASS**, or **PASS WITH BLOCKERS** with the list.
7. Recommended model: opus. Update **every outdated .md file** (README, AGENTS, everything in docs/, later-phase prompts), checking each against the code. Then run `make status-check` and `make status`. Update TODO.md, CHANGELOG.md and any docs affected by the fixes.
8. Commit `chore(NN.99): phase NN audit` and push the phase branch. Then merge into `master`, push `master`, create the tag `phase-NN-done` and push the tag.
9. Report: the summary table, the bugs and gaps found and fixed, the blockers, and the gate results.
