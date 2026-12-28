# 11.3: Master settings: every rule in one place, proven by tests

**Recommended model: opus**, because every later workflow step reads these settings. Claude Code: `/model opus`.

## Context
BR P-Way MMS is the material system of Bangladesh Railway for its 49 permanent way stores (SSAE/WAY). Settings exist in `core/settings_registry` and in `br_store.OfficeEnforcement`, but some do nothing and some are missing. `docs/WORKFLOW.md` "Master settings" is the full list.

## Read first
- `AGENTS.md`: follow it strictly
- `TODO.md`: the rows for this step
- `docs/WORKFLOW.md` (Master settings, How settings behave, Not changeable)
- `backend/core/settings_registry/`
- `backend/apps/br_store/policy.py`
- `backend/apps/br_store/settings_defs.py`
- `backend/apps/br_comms/settings_defs.py`
- `backend/apps/br_reports/settings_defs.py`

The decisions are already made in `docs/WORKFLOW.md`. Do not ask for them again and do not change them.

## Carried over (do first)
Run `make due PHASE=11.3`. Close every listed row; its "done when" is an acceptance criterion of this step. Known when this was planned: none.

## Task
1. Register every row of the table with key, type, default, allowed values, "per store" yes or no, group, and one plain sentence in Bangla and English that says what will happen. Remove settings that nothing reads.
2. One read function `setting(key, office=None, at=None)`: store value, then general value, then default. `OfficeEnforcement` becomes the store value of these settings (data migration, no lost values).
3. A change needs a reason. Keep old value, new value, person, time and reason. Only the Admin role may change; the server refuses everyone else.
4. A paper stores the rules it started with (a small JSON on the approval instance), so a change never affects papers already in progress.
5. API: list grouped settings with sentence, default, current value, per-store values, and history.
6. Add a test that fails if a registered setting has no test turning it both ways. Settings whose behaviour is built in a later step get a `CO` row with that step as target, and the test names the row.

## Do not
- Do not edit or delete a migration, and do not reset a database to get past an error.
- Do not write rules in views or components. They belong in the services named above.

## Acceptance criteria
- [ ] The API list equals the table in `docs/WORKFLOW.md`, checked by a test that reads the Markdown table
- [ ] A keeper, SSAE, AEN, DEN, CE, ADG and DG get 403 on change
- [ ] A paper sent before a change finishes under the old rule (test)
- [ ] Every setting has a two-way test or a CO row with a target
- [ ] Tests exist for every new service function and endpoint, including office scope and refused roles
- [ ] Every new user action has a Playwright test in `frontend/e2e/`, or this step changes nothing a user sees
- [ ] Labels exist in Bangla and English

## Completion protocol (required, in this order; see AGENTS.md)
1. `make ci`. Fix and run again until it passes.
2. `make e2e`. Fix and run again until it passes.
3. Manual test in Chrome: run and, where missing, first write the cases in `docs/MANUALS.md` for this step.
4. Check every acceptance criterion against the code, with evidence. Something you cannot finish gets a `CO` row (or `BUG` row) with a target step. It is never only mentioned in the report.
5. Update `docs/modules/settings.md` (new), `docs/DATABASE.md`, `docs/API.md`, `docs/DECISIONS.md`, `TODO.md` and `CHANGELOG.md`. Then `make status-check` and `make status`.
6. Commit `feat(11.3): <summary>` (or `fix`, `chore`) and `git push origin phase/11-own-project`.

## Finish with
A report: files changed, results of `make ci` and `make e2e`, the table criterion | met | evidence, rows added or closed in `TODO.md`, and small choices you made (also listed under "Decisions to review").

This was the last step of the phase. Next: `docs/prompts/phase-11-99-audit.md`.
