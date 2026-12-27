---
description: Opus reviews work built by another model and proposes improvements (no code changes without approval)
argument-hint: <phase number, or "all">
model: opus
---
Model review of: $ARGUMENTS

**Do not change code in this step.**

1. Read AGENTS.md, TODO.md, STATUS.md (Models section), the module docs and the phase audit report.
2. Get the phase's changes: `git diff phase-(NN-1)-done..phase-NN-done` (phase 0: from the first commit). For "all", go phase by phase. Also read the current version of the changed files.
3. Look first at sub-phases tagged opus but built with another model. Check: architecture and data model, security and permissions, business rules and edge cases, performance (queries), weak or missing tests, duplication, ease of adding the next phase.
4. Write `docs/audits/phase-NN-review.md`: finding | severity (must / should / nice) | why | proposed change | effort | risk.
5. Ask me which to apply, with your recommendation.
6. Add each approved item to TODO.md as a CO row (or BUG) with a target sub-phase. Add a catch-up sub-phase if needed. Run `make status-check` and `make status`, then commit and push.
