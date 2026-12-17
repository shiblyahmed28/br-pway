# CLAUDE.md

@AGENTS.md

## Claude Code notes
- All project rules are in AGENTS.md (imported above). Don't duplicate them here.
- Model: use **Opus** for every build prompt, audit and phase close (`/model opus`).
- Before starting a task, read `TODO.md` and the prompt or doc for the task.
- Build commands (in `.claude/commands/`):
  - `/where` — where the build stands and the exact next command (read-only)
  - `/start-task <id>` — run one build prompt end to end (e.g. `/start-task 5.2`)
  - `/audit-phase <n>` — check every prompt of phase n against the code, fix gaps with tests
  - `/phase-done <n>` — close the phase: review, CHANGELOG, commit, tag `phase-<n>`
- After-demo commands: `/change-request <text>`, `/fix-bug <text>`, `/update-docs`.
- Subagents (`.claude/agents/`): `phase-reviewer` (read-only phase review), `subphase-auditor` (read-only prompt audit).
- Use plan mode for any task that touches more than one module.
- When the context gets long: finish the current step, update `TODO.md` "In progress" with an exact resume point,
  and tell the human to start a fresh session with `/where`.
