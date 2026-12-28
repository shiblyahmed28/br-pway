# AGENTS.md: rules for everyone who builds BR P-Way MMS

For every AI agent (Claude Code, Codex, Kilo Code, Copilot, Antigravity, any model through OpenRouter) and every human developer. If a task conflicts with this file, stop and ask.

BR P-Way MMS is the material system of Bangladesh Railway for its permanent way stores (SSAE/WAY), built for a real pilot. It is **its own project**. It once started as a copy of another product; nothing is taken from there any more, and all code in this repo may be changed.

## Start here
1. `docs/WORKFLOW.md`: how the system works, with every decision. **It wins** over code, old documents and old `D-BR-*` decisions.
2. `TODO.md`: the plan, open gaps and bugs. `STATUS.md`: progress (generated).
3. `docs/prompts/README.md`: the steps in order. `docs/GAPS.md`: what the first build does wrong.
4. `docs/mockup/theme.html` and its `README.md`: how every screen looks. `docs/KPI.md`: management figures.
5. `docs/STRUCTURE.md` and `docs/modules/<module>.md`: the code.

`docs/archive/` is history. Never take a rule from it.

## Stack
- Backend: Python, Django, DRF, PostgreSQL 18, Celery and Redis. Versions: `backend/pyproject.toml`
- Web: React, TypeScript, Vite, Ant Design (themed), TanStack Query, i18next, ECharts, MapLibre
- App: Flutter for Android in `mobile/` (from phase 18)
- Runs in Docker Compose; production on a Linux server behind Nginx
- Every port, address, key and the first Admin come from `.env`. `.env` sets starting values; rules that BR may change live in master settings

## Architecture
- One business module = one Django app `backend/apps/br_<module>/` = one folder `frontend/src/features/br-<module>/`. The base apps (`inventory`, `masterdata`, `warehouses`, `workflow`, `core`) belong to this project and may be changed when a step needs it.
- **Business rules live only in `services*.py`**, read queries in `selectors*.py`. Views, serializers, React and Flutter stay thin.
- Stock changes only through `inventory/services/posting.py`, called by the BR services. No other route may change stock.
- Every approval goes through the rule book (`br_store/rulebook.py`, from 13.1) and the approval engine. Never write "AEN approves" in a view.
- `holders(office, post, at)` (from 12.3) decides who may act. `setting(key, office)` (from 11.3) reads a rule.
- Office scope is enforced on the server for every endpoint, report, export, map answer and job. Never trust an office id from the browser or phone.
- SMS, push, e-mail and map import sit behind an adapter with a mock. Secrets only in `.env`.
- All web calls go through `frontend/src/api/`; the app uses the client made from `docs/openapi.yaml`.

## Rules that never bend
1. Stock never goes below zero, on no day.
2. Posted papers are reversed, never deleted or changed.
3. Nobody approves their own entry. The stock-out OTP is a confirmation, not an approval.
4. People see only stores under their own office.
5. A submitted month is locked until the DEN re-opens it.
6. Every change of stock, rules, people and approvals is in the audit log.
7. A store is always shown as `SSAE/WAY-<name>`.
8. Reports, returns, limits and KPIs use the real date, in Dhaka time.
9. Bangla first. Each label exists in Bangla and English, numbers follow the language. BR papers are always Bangla.
10. The official emblem is used as a file, never drawn again.

## Data
- Each model change gets a migration. **Never edit or delete a migration**, never reset a database to get past an error.
- Demo data only through `seed_br_demo` and `docs/data/`. Nothing invented in code, views or screens. Missing data is shown as "তথ্য নেই".
- Quantity `DECIMAL(14,3)`, money `DECIMAL(14,2)` BDT, time stored in UTC.

## Look
- `docs/mockup/theme.html` is the theme, tokens are in `docs/mockup/README.md`. **No green, no sidebar, no icon tiles, no rounded shadow cards.** No new colours, fonts or UI libraries without a line in `docs/DECISIONS.md`.
- Compare each finished screen with the mockup at 1366 and 1920 px and list the differences.

## Quality
- Tests for every service function and endpoint (pytest), each web flow (Playwright), each app screen (image test). For a bug, write the failing test first.
- Existing gates stay: ruff, black, mypy, import-linter, ESLint, Prettier, `tsc`, text check, tests.
- Keep the change to the task. A new package needs a reason in `docs/DECISIONS.md`.

## Git
- One branch per phase: `phase/NN-<slug>`. Each step is committed and pushed there. `fix/NNN-<slug>` for bugs outside a phase, `cr/NNN-<slug>` for change requests.
- Commit message: `<type>(<id>): <summary>`, for example `feat(13.3): direct stock out`.
- Push only to `origin`. **Never force-push** or rewrite pushed history. `master` gets only the merge at the end of a passed audit, with tag `phase-NN-done`.
- If a push fails, commit locally, say so and go on. Do not change remotes or credentials.

## Quality gates (from step 11.1)
- **`make ci`**: status check, lint, types, missing migrations, backend and frontend tests, frontend build, from phase 18 also the app.
- **`make e2e`**: Playwright on its own small stack (`br-pway-e2e`). It never touches the demo on this machine.

## Carry-over rule (no gap is ever lost)
- The moment you find a gap, TBD, stub, mock shortcut, skipped test or anything "for later", add a `CO-NNN` row in TODO.md with a **target sub-phase** and a "done when". Saying it only in chat, a report or a code comment doesn't count.
- If no planned sub-phase fits, add one to the Plan. Never leave the target empty.
- **Before starting a sub-phase**, run `make due PHASE=X.Y`. Every item listed (due now or overdue) is part of this sub-phase and is added to its acceptance criteria.
- A sub-phase can't be marked done while an item due in it is open. `make status-check` enforces this.
- **Bugs follow the same rule.** Every `BUG-NNN` row has a target: at the latest the current phase's audit (`NN.99`), or `now` when it is fixed on its own `fix/` branch. `now` fails `make status-check` until the bug is done.
- A bug that needs Shibly's decision gets status `blocked`, and its question goes under "Blocked" in TODO.md with the BUG id. Never use `blocked` for a bug you could fix.
- `make status-check` also fails on rows it can't read (missing id, wrong number of columns) and on code tags with no row in TODO.md. Fix the row, never delete it.
- Moving an item to a later sub-phase or to the backlog needs Shibly's approval, recorded in DECISIONS.md.

## Manual testing in the browser
`make e2e` doesn't replace this. Drive a real Chrome window (Claude Code: `claude --chrome` or `/chrome`; other agents: their browser tool or Playwright MCP) against the local app, with demo accounts only.
- **Sub-phase with UI:** run that module's test cases in `docs/MANUALS.md`, writing the cases first if they don't exist.
- **Phase audit:** run every test case of the phase, then the **full workflow** from start to finish, switching between all roles, including reject, resubmit, invalid input and access-denied paths.
- Check the browser console and network for errors on each screen. Record each run in the MANUALS.md test run log. Failures become `BUG-NNN` rows with a target.
- **No browser available?** Never report a manual test as passed. Log a `CO` row of type `manual-test`, targeting the phase audit (or, if this is the audit, stop and tell Shibly).

## Decisions
The decisions for this project are made. `docs/WORKFLOW.md` holds them.
1. **Written there:** build it as written. Don't ask again and don't "improve" it.
2. **A small detail is missing:** follow the closest rule, note it in `docs/DECISIONS.md` and under "Decisions to review" in `TODO.md`, in plain words Shibly understands without reading code. Go on.
3. **The choice affects stock figures, approvals, money, stored data, secrets or the server:** stop that part, write the question with 2 to 4 options under "Blocked", the recommended one first with one line why. Go on with work that does not depend on it.

"Left TBD" does not exist here. A step with an open item is not done.

## Models
- Each sub-phase in TODO.md is tagged `{opus}` or `{sonnet}`. The planner sets the tag:
  - **opus**: architecture and data model, auth/RBAC, approval workflows, complex business rules, integrations/adapters design, security, hard bugs, phase audits, CR impact analysis.
  - **sonnet**: scaffolding, CRUD APIs, screens from the mockup, tests, seed data, docs, simple fixes.
- **Before starting a sub-phase**, tell Shibly the recommended model, why, and the `/model` command. Wait for him to switch or say continue (in auto-mode, don't wait).
- Never block on the model. If he continues on another one, carry on and record the one actually used (`model:…`).
- Agents other than Claude record their own model name.
- `/model-review` lets Opus re-check work built with another model.

## Auto-mode
On only when Shibly starts it (`/auto-mode`, or says "run in auto-mode"). Build sub-phase after sub-phase and phase after phase without waiting for plan approval: completion protocol, phase audit, merge, tag, next phase.
- **Reversible choice** (layout, naming, a library behind an interface): take the recommended option, log it in DECISIONS.md and under "Decisions to review" in TODO.md.
- **Never decide alone:** deleting data, anything on the VM or production, secrets, paid services, scope or requirement changes, missing client facts, moving a carry-over later. Put it under "Blocked" with options, and continue only with work that doesn't depend on it.
- **Stop** when: the next work depends on a blocked item, a gate still fails after 3 fix attempts, a phase audit is FAIL, or the plan is finished. Then report progress, decisions taken and questions.
- All gates and tests apply exactly as in normal mode. Change requests always need approval.

## Sub-phase completion protocol (run at the end of EVERY sub-phase)
1. **`make ci`** passes. If it fails, fix the cause and run it again until it passes.
2. **`make e2e`** passes. If it fails, fix the cause and run it again until it passes.
3. **Manual test in Chrome** (see above) if anything user-facing changed.
4. **Check the work against the prompt.** Go through every acceptance criterion in the sub-phase prompt and mark it met or not met, with evidence (a file, a test name, a command output). Anything not met → go back and finish it. Then check the rules in this file (logic in `services.py`, no hardcoded demo data, adapters, theme tokens, migrations).
5. **Update the docs.** Tick the sub-phase in `TODO.md`, close its `CO` and `BUG` rows, add rows for anything new, follow the doc-update matrix below, and add a `CHANGELOG.md` entry under Unreleased, then run `make status-check` and `make status`.
6. **Commit and push.** `git add` only the files for this sub-phase, commit with `<type>(X.Y): <summary>`, then `git push origin phase/NN-<slug>`.
7. **Report:** files changed, `make ci`, `make e2e` and manual test results, carry-overs closed and added, the acceptance-criteria check, and anything left TBD.

## Phase audit protocol (run after the LAST sub-phase of every phase)
Run it as prompt `docs/prompts/phase-NN-99-audit.md` or, in Claude Code, `/phase-audit NN`.
1. Re-read every prompt in the phase and the related docs (module docs, REQUIREMENTS.md).
2. **Acceptance audit:** for every sub-phase, check every acceptance criterion against the code as it is now, not against earlier reports.
3. **Gap and bug hunt:** look for missing pieces (endpoints with no screen, screens with no test, roles with no permission check, missing validation, empty states, error handling), rule violations, and docs that no longer match the code.
4. **Log, then fix.** Log each finding in `TODO.md` (bugs as `BUG-NNN`, gaps as `CO-NNN`, both with target `NN.99`). Fix each bug test-first. Anything that needs Shibly's decision is marked **blocked** with the question, never guessed.
5. Run the full **`make ci`**, the full **`make e2e`** and the **full manual test in Chrome** (all cases of the phase and the full workflow). All must pass. The audit can't pass while a carry-over or bug due in this phase, or a `manual-test` row, is open.
6. Write the report to `docs/audits/phase-NN-audit.md` (template in `docs/audits/README.md`).
7. **Update every outdated `.md` file**, not only those touched by fixes: README, AGENTS (if rules or commands changed), CHANGELOG, TODO and everything in `docs/` (REQUIREMENTS, STRUCTURE, DATABASE, API, DEPLOY, MANUALS, DECISIONS, module docs, prompts for later phases). Compare each with the code. List them in the audit report as updated or checked-current. Then run `make status-check` and `make status`.
8. Commit (`chore(NN.99): phase NN audit`), push, merge into `master`, push, and tag `phase-NN-done`.

A phase isn't finished until its audit report says **PASS**. If anything is still blocked, the report says **PASS WITH BLOCKERS** and lists them.

## Doc-update matrix (required at the end of every task)

| If you changed…                         | Update                                              |
|-----------------------------------------|-----------------------------------------------------|
| A model / table / field                 | `docs/DATABASE.md`                                  |
| An API endpoint or its permissions      | `docs/API.md`                                       |
| Added a module or moved folders         | `docs/STRUCTURE.md` + `docs/modules/<module>.md`    |
| Business behaviour / workflow           | `docs/modules/<module>.md` (+ `docs/REQUIREMENTS.md` if scope changed) |
| An env var                              | `.env.example` + `docs/DEPLOY.md`                   |
| Deployment steps, ports, services       | `docs/DEPLOY.md`                                    |
| Users, roles, seed data, test steps     | `docs/MANUALS.md`                                   |
| Chose a library / pattern / trade-off   | `docs/DECISIONS.md`                                 |
| **Always**                              | `TODO.md` + `CHANGELOG.md` (Unreleased) + `make status` (STATUS.md) |

## Definition of done
- [ ] Every acceptance criterion is met, with evidence
- [ ] `make ci` and `make e2e` pass, run in this session
- [ ] Manual test done for what a person sees
- [ ] Every row due here is closed, every new gap has a row; `make status-check` passes
- [ ] Documents updated by the table above, committed and pushed
- [ ] Report given
- [ ] After the last step of a phase: the phase audit

## Never
- Read or commit `.env` or any real secret. `.env.example` may be read and changed.
- Make a gate pass by deleting, skipping or weakening a test or a lint rule. A test that no longer describes wanted behaviour is replaced, and the report names it.
- Report a gate or manual test as passed without running it.
- Invent facts about Bangladesh Railway. Use the value in "Open points for BR".
- Touch the server, real data or real SMS without Shibly's word.

## Commands
```bash
make up            # start everything
make migrate
make seed-br       # demo data; make seed-br-reset starts it over (local only)
make ci            # gate 1
make e2e           # gate 2
make status        # writes STATUS.md; make due PHASE=13.3 lists what a step must close
```
