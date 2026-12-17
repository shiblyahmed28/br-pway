---
description: Say where the build stands and the exact next command (read-only, at most 8 lines).
allowed-tools: Read, Grep, Glob, Bash(git status:*), Bash(git log:*), Bash(git tag:*)
---

# /where

Read-only. Change nothing.

1. Read `TODO.md` (In progress, Next, Bugs, Change requests) and `docs/prompts/README.md` (Plan).
2. Run `git status --short`, `git log --oneline -5`, `git tag --list 'phase-*' 'v*' --sort=-creatordate | head -5`.
3. Cross-check: the last item in Done should match the latest `Refs:` commit. Flag a mismatch.
4. If `docs/reports/audit-phase-<n>.md` has unfinished items, that audit is the resume point.

Answer in at most 8 lines:
```
📍 Phase <n> — last done: <id> <title> (<hash>)
🏷️ Last tag: <tag or none>
🧹 Working tree: clean | <n> changed files
🐞 Open bugs / CRs: <counts>
⚠️ Needs you: <human-only items from the next prompt, or "nothing">
➡️ Next: <exact command, e.g. /start-task 6.3>
```
