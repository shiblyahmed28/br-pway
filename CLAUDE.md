# CLAUDE.md

@AGENTS.md

## Claude Code notes
- All project rules are in AGENTS.md (imported above). Don't duplicate them here.
- Before starting a task, read `docs/WORKFLOW.md`, `TODO.md` and the prompt of the step.
- Project slash commands (in `.claude/commands/`):
  - `/start-task <X.Y>`: one sub-phase, end to end, completion protocol included
  - `/phase-audit <NN>`: the audit that closes a phase
  - `/auto-mode`: phase after phase, without waiting for approval
  - `/model-review <NN>`: Opus re-checks a phase built with another model
  - `/fix-bug`, `/change-request`, `/update-docs`
- Browser manual tests need `claude --chrome` (or `/chrome`).
- Use plan mode for any task that touches more than one module.
- Never finish a sub-phase without the **sub-phase completion protocol** in AGENTS.md: `make ci` → `make e2e` → Chrome manual test → check against the prompt → TODO and docs → commit + push. Never finish a phase without `/phase-audit`.
