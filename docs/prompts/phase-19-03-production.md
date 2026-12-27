# 19.3: Production server, backup and watch

**Recommended model: sonnet**, because known steps, checked on a clean machine. Claude Code: `/model sonnet`.

## Context
BR P-Way MMS is the material system of Bangladesh Railway for its 49 permanent way stores (SSAE/WAY). The production files were never started (CO-206).

## Read first
- `AGENTS.md`: follow it strictly
- `TODO.md`: the rows for this step
- `docker-compose.prod.yml`
- `deploy/br/`
- `deploy/scripts/`
- `docs/DEPLOY.md`

The decisions are already made in `docs/WORKFLOW.md`. Do not ask for them again and do not change them.

## Carried over (do first)
Run `make due PHASE=19.3`. Close every listed row; its "done when" is an acceptance criterion of this step. Known when this was planned: CO-206.

## Task
1. One production compose with Nginx, HTTPS, backend, worker, beat, PostgreSQL, Redis. All ports, addresses and the first Admin from `.env`; `.env.example` explains each line. Start is refused with a clear list when a value is missing or still a sample.
2. Try it on a clean Ubuntu virtual machine or container host, from nothing to login, following `docs/DEPLOY.md` word by word. Correct the document where it was unclear.
3. Backup every night of database and files, encrypted, kept 30 days, with a restore test every week into a throwaway database. Disk, job, SMS and certificate watch with a message to the Admin.
4. Update without data loss: backup, migrate, health check, way back.

## Do not
- Do not edit or delete a migration, and do not reset a database to get past an error.
- Do not write rules in views or components. They belong in the services named above.

## Acceptance criteria
- [ ] A clean machine reaches the login page by the document alone (log in the report)
- [ ] Restore gives the same row counts and stock totals
- [ ] CO-206 closed, or its question for the real server is under Blocked
- [ ] Tests exist for every new service function and endpoint, including office scope and refused roles
- [ ] Every new user action has a Playwright test in `frontend/e2e/`, or this step changes nothing a user sees
- [ ] Labels exist in Bangla and English

## Completion protocol (required, in this order; see AGENTS.md)
1. `make ci`. Fix and run again until it passes.
2. `make e2e`. Fix and run again until it passes.
3. Manual test in Chrome: run and, where missing, first write the cases in `docs/MANUALS.md` for this step.
4. Check every acceptance criterion against the code, with evidence. Something you cannot finish gets a `CO` row (or `BUG` row) with a target step. It is never only mentioned in the report.
5. Update `docs/DEPLOY.md`, `.env.example`, `TODO.md` and `CHANGELOG.md`. Then `make status-check` and `make status`.
6. Commit `feat(19.3): <summary>` (or `fix`, `chore`) and `git push origin phase/19-go-live`.

## Finish with
A report: files changed, results of `make ci` and `make e2e`, the table criterion | met | evidence, rows added or closed in `TODO.md`, and small choices you made (also listed under "Decisions to review").
