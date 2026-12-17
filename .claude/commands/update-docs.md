---
description: Bring the docs back in line with the code using the AGENTS.md doc-update matrix.
---

# /update-docs

1. Look at what changed since the last tag (`git diff --stat <last tag>..HEAD`) and at uncommitted changes.
2. For each change, apply the doc-update matrix in `AGENTS.md`: DATABASE.md (models), API.md (endpoints/permissions),
   STRUCTURE.md + module docs (modules/folders), module docs + REQUIREMENTS.md (behaviour), `.env.example` + DEPLOY.md
   (env vars), MANUALS.md (users, seed data, test steps), DECISIONS.md (choices), modules/rbac.md (permission codes),
   modules/settings_registry.md (setting definitions).
3. Regenerate `docs/openapi.yaml` (`make schema`).
4. Make sure `TODO.md` and `CHANGELOG.md` reflect the work.
5. Commit `docs: sync docs with code` and list what you changed.
