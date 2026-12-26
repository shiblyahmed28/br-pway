---
description: Audit every prompt of a phase against the code, build what is missing, fix bugs with regression tests, write docs/reports/audit-phase-<n>.md.
argument-hint: "<phase number, e.g. 5>"
---

# /audit-phase $ARGUMENTS

Goal: prove that phase **$ARGUMENTS** fully delivers every prompt `docs/prompts/phase-<NN>-*.md` (NN = $ARGUMENTS
with two digits), and fix what does not.

1. If `docs/reports/audit-phase-$ARGUMENTS.md` exists, resume from its first item not marked DONE/FIXED. Otherwise create it.
   `git status` must be clean.
2. For each prompt of the phase, in order, run the **subphase-auditor** agent with the prompt path. Append its checklist
   (DONE / PARTIAL / MISSING / BROKEN / DEFERRED / DEVIATION-RECORDED with file:line evidence) to the report immediately.
3. Phase-wide checks: isolation harness and authorization matrix cover all new URLs; i18n parity; no secrets or `print`;
   migrations reversible; DATABASE.md / API.md / module docs match the code; manual test cases exist in docs/TEST-CASES.md.
4. Fix every MISSING / PARTIAL / BROKEN item with a test that fails before the fix. Never weaken or delete a test.
   DEFERRED only if a later prompt covers it (cite the id); DEVIATION-RECORDED only with a D-entry.
   Commit per prompt audited: `fix(<module>): audit phase $ARGUMENTS — <id> gaps` with footer `Refs: Phase $ARGUMENTS`.
5. `make check`, `make e2e`, `make migrate-check` (and `make ledger-verify` from phase 5) green. Set the final verdict
   CLEAN in the report, update `TODO.md`, commit `docs: audit phase $ARGUMENTS report`.
6. Report (AGENTS.md format) with ➡️ `/phase-done $ARGUMENTS`.
