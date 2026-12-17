---
description: Start a client change request — CR doc with impact analysis first, then (after approval) branch, prompt, build.
argument-hint: "<the client's request in their own words>"
---

# /change-request $ARGUMENTS

Follow the change-request flow (no code before approval):

1. Pick the next number NNN from `TODO.md` → Change requests. Copy `docs/change-requests/_TEMPLATE.md` to
   `docs/change-requests/CR-NNN.md`. Paste the request in the client's words: "$ARGUMENTS".
2. **Impact analysis:** read the code and docs; fill the table (modules, tables/migrations, endpoints, screens,
   workflow/demo script, tests, docs), risk and effort. Check it against `AGENTS.md` invariants and `docs/DECISIONS.md`;
   say clearly if the request would break a rule and propose a configuration-based alternative (no client-specific code).
3. Add the CR to `TODO.md` with status `analysis`. Commit `docs: CR-NNN impact analysis`. Stop and ask Shibly to approve.
4. After approval: update the module doc and `docs/REQUIREMENTS.md` first; write `docs/prompts/cr-NNN-<slug>.md` in the
   standard prompt format; create branch `cr/NNN-<slug>`; build it like `/start-task`; tests pass; follow the doc matrix;
   merge into `master`; tag a new version; CHANGELOG entry; mark the CR done.
5. On a VM: back up (`deploy/scripts/backup.sh`) before migrating.
