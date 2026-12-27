---
description: Bring the docs back in line with the code
argument-hint: [optional: area to check, e.g. "vehicles module" or "API"]
---
Check and update the docs: $ARGUMENTS

1. Read AGENTS.md (doc-update matrix).
2. Compare the code with the docs and list what's out of date:
   - models vs docs/DATABASE.md
   - urls/views vs docs/API.md (including which frontend screen calls each endpoint)
   - folders/apps vs docs/STRUCTURE.md
   - settings and env vars vs .env.example and docs/DEPLOY.md
   - seed users/roles vs docs/MANUALS.md
3. Fix the docs only. Don't change code. If the code looks wrong rather than the docs, list it as a possible bug instead.
4. Update TODO.md if the status of an item is wrong.
5. Report what you changed.
