# 11.1: Rules, tracking and quality gates

**Recommended model: opus**, because it decides what every later step is checked against. Claude Code: `/model opus`.

## Context
BR P-Way MMS is the material system of Bangladesh Railway for its 49 permanent way stores (SSAE/WAY). The first build (phases 0 to 10) works but was made as a fork of another product, with 200+ loose notes. The new rule files, plan and mockup were just copied into the repo. This step makes them the only truth and creates the two gates.

## Read first
- `AGENTS.md`: follow it strictly
- `TODO.md`: the rows for this step
- `docs/GAPS.md`
- `docs/WORKFLOW.md`
- `Makefile`
- `deploy/br/br.mk`
- `docker-compose.yml`
- `.github/workflows/ci.yml`
- `frontend/playwright.config.ts`

The decisions are already made in `docs/WORKFLOW.md`. Do not ask for them again and do not change them.

## Carried over (do first)
Run `python3 scripts/status.py due 11.1` (the Make target is made in this step). Close every listed row; its "done when" is an acceptance criterion of this step. Known when this was planned: BUG-205.

## Task
1. Take the first version of the replaced files out of git (`git show HEAD~1:TODO.md` or the last commit before the pack) and save `TODO.md`, `STATUS.md`, `AGENTS.md`, `docs/mockup/*`, all `docs/prompts/phase-00-*` to `phase-10-*`, `docs/upstream/`, `docs/upstream-cr/`, `docs/change-requests/UPSTREAM-*` and `docs/reports/` under `docs/archive/v1/` (move with `git mv` where the file still exists). Nothing outside the archive may link to it, except one line in `docs/STRUCTURE.md`.
2. Delete `.claude/commands/audit-phase.md`, `phase-done.md` and `where.md`, and `.claude/agents/`. Point `.agent/rules/*` and `.kilocode/rules/*` to `AGENTS.md` only.
3. Read the 39 "known limits" and every open `[ ]` or `[~]` line of the old `TODO.md`. Compare each with `docs/WORKFLOW.md`. If it contradicts the workflow, add a `CO` row with a target step. If it is acceptable, put one plain sentence in `docs/KNOWN-LIMITS.md`. Drop what no longer applies and list the dropped ones in the report.
4. Add Make targets: `status`, `status-check`, `due`, and `ci` = `status-check`, `check`, `migrate-check`, frontend production build. Keep the existing `check` as it is. Remove `sync-upstream-docs` and the `UPSTREAM_*` lines.
5. Make `e2e` safe and quick: its own compose project `br-pway-e2e` with its own ports, volumes and database, so the demo on the laptop is never touched. Add `seed_br_demo --profile e2e`: three stores (Rajbari, Kushtia, Kashiani) with their AEN/SAEN, DEN and CE, one gang each, 30 items, two months of history, ready in under 60 seconds. Run Playwright in the official image as compose service `e2e` (profile `e2e`), same version as `@playwright/test`.
6. Keep the old browser tests that still describe wanted behaviour, move those of the old base product (`*-phase*.spec.ts`, `demo-v1.spec.ts`, `smoke` duplicates) out if no BR screen uses them, and list which.
7. `status-check` first reports 18 old markers in the code (for example in `br_org/seeds.py`, `br_store/seeds.py`, `br_transfer/settings_defs.py`). Solve each one, remove it if it is only wording, or give it a CO row. Do not weaken the script.
8. Fix BUG-205 by adding the five missing settings to the module docs.
9. Rewrite `README.md` (no old product name, quick start, start-here map, heading "Which model to use" with the two `models` markers) and make CI on GitHub run `make ci`.

## Do not
- Do not edit or delete a migration, and do not reset a database to get past an error.
- Do not write rules in views or components. They belong in the services named above.

## Acceptance criteria
- [ ] `make ci` and `make e2e` both pass from a clean clone with only `.env` created from `.env.example`
- [ ] `make e2e` leaves the database of the normal stack unchanged (proof: row counts before and after)
- [ ] The e2e seed takes under 60 seconds
- [ ] Every old open note is in one of three places: a CO row, `docs/KNOWN-LIMITS.md`, or the dropped list in the report
- [ ] `grep -ri "upstream" --include=*.md .` finds nothing outside `docs/archive/`
- [ ] Tests exist for every new service function and endpoint, including office scope and refused roles
- [ ] Every new user action has a Playwright test in `frontend/e2e/`, or this step changes nothing a user sees
- [ ] Labels exist in Bangla and English

## Completion protocol (required, in this order; see AGENTS.md)
1. `make ci`. Fix and run again until it passes.
2. `make e2e`. Fix and run again until it passes.
3. Manual test in Chrome: run and, where missing, first write the cases in `docs/MANUALS.md` for this step.
4. Check every acceptance criterion against the code, with evidence. Something you cannot finish gets a `CO` row (or `BUG` row) with a target step. It is never only mentioned in the report.
5. Update `README.md`, `docs/STRUCTURE.md`, `docs/DEPLOY.md`, `docs/MANUALS.md`, `docs/KNOWN-LIMITS.md`, `TODO.md` and `CHANGELOG.md`. Then `make status-check` and `make status`.
6. Commit `feat(11.1): <summary>` (or `fix`, `chore`) and `git push origin phase/11-own-project`.

## Finish with
A report: files changed, results of `make ci` and `make e2e`, the table criterion | met | evidence, rows added or closed in `TODO.md`, and small choices you made (also listed under "Decisions to review").
