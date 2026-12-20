# CLAUDE.md

@AGENTS.md

## Claude Code notes
- All project rules are in AGENTS.md (imported above) and `docs/upstream/SI-AGENTS.md`. Don't duplicate them here.
- Before a task, read `TODO.md` and the prompt or CR for the task.
- Commands: `/start-task <id>`, `/where`, `/fix-bug <text>`, `/change-request <text>`, `/update-docs`.
- Use plan mode for any task that touches more than one module.
- Before finishing: `make test`, `make lint`, check that no core file changed, follow the doc-update matrix, print the report.
- When the context gets long: finish the current step, write an exact resume point under "In progress" in TODO.md, and ask the human to start a fresh session with `/where`.
