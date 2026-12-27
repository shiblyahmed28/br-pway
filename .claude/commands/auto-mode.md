---
description: Build phase after phase without waiting for approval, with audits, until done or blocked
argument-hint: [optional: stop after phase N]
---
Run in auto-mode. $ARGUMENTS

1. Read AGENTS.md ("Auto-mode" section and both protocols), TODO.md and STATUS.md.
2. Take the first unticked sub-phase in TODO.md. Follow `.claude/commands/start-task.md` for it, without waiting for plan approval.
3. After the last sub-phase of a phase, follow `.claude/commands/phase-audit.md`, including merge and tag.
4. Repeat from step 2. Don't pause to ask whether to continue.
5. Don't stop to switch models. Record the model actually used on each sub-phase, so `/model-review` can pick up opus-tagged work later.
6. Decisions and stop conditions: follow AGENTS.md exactly.
7. When you stop, report: phases finished, STATUS summary, decisions taken for review, blocked questions with options (recommended first), and how to resume.
