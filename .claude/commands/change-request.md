---
description: Analyse a client change request (impact analysis only, no code yet)
argument-hint: <CR-NNN or the client's request>
---
Change request: $ARGUMENTS

**Do not write any code in this step.**

1. Read AGENTS.md, docs/REQUIREMENTS.md, docs/STRUCTURE.md, docs/DATABASE.md and docs/API.md.
2. Create `docs/change-requests/CR-NNN.md` from `_TEMPLATE.md` (next free number). Write the request in the client's words.
3. Read the affected code and fill in the impact analysis: modules, tables/migrations, endpoints, screens, tests, docs, risk, and effort (S/M/L).
4. Propose the implementation as sub-tasks, each small enough for one prompt.
5. Add the CR to TODO.md → Change requests with status `analysis`.
6. Commit the CR doc and the TODO.md change (`docs(CR-NNN): impact analysis`) and push.
7. Stop and wait for my approval. After approval, update the module docs first, then write `docs/prompts/cr-NNN-<slug>.md` in the standard format, completion protocol included. Build it on the branch `cr/NNN-<slug>`. After the last CR prompt, run an audit of the CR like a phase audit (report: `docs/audits/cr-NNN-audit.md`).
