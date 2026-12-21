# AGENTS.md: rules for every AI coding agent (BR P-Way MMS)

These rules apply to every agent working on **BR P-Way MMS**, the Bangladesh Railway P-Way Material Management System. That means Claude Code, Codex, Kilo Code, Copilot, Antigravity, any model through OpenRouter, and human developers too. If a task conflicts with this file, stop and ask.

## 0. This repository is a fork

- This repo started as a copy of **Smart Inventory** (Spectrum's generic inventory product) at its tag after phase 9. Smart Inventory is the git remote `upstream`.
- **Smart Inventory's own rules are in `docs/upstream/SI-AGENTS.md`. Obey them too.** If they conflict with this file, this file wins.
- **Never edit Smart Inventory core code in this repo.** Core means `backend/core/**`, the existing `backend/apps/**`, the existing `frontend/src/**` outside `features/br-*`, `theme/br/`, `layouts/br/`, and the existing migrations. All BR code goes into:
  - `backend/apps/br_*/` (new Django apps, each with its own migrations)
  - `frontend/src/features/br-*/`, `frontend/src/theme/br/`, `frontend/src/layouts/br/`
  - `deploy/br/`, `docs/`
- If BR needs a change in core, **stop**. Write `docs/change-requests/UPSTREAM-NNN.md` describing the change and ask the human. The change is made in the Smart Inventory repo and arrives here with `git merge upstream/master`.
- You may only extend core through the hooks core provides: settings registry entries, permission registry entries, event types, notification event codes, report templates, terminology overrides, menu registry, signals, and service calls. You may also use **one-to-one "profile" models** in a `br_*` app that point to core models (for example `BrItemProfile → inventory.Item`).
- All stock changes go through core's posting service (`inventory.services.posting.post_transaction()` or whatever `docs/upstream/SI-AGENTS.md` names). Never write ledger or balance rows directly.

## Start here
1. `README.md`: what the system is
2. `TODO.md`: what's done, what's next, open bugs and change requests
3. `docs/STRUCTURE.md`: architecture, folder map, how BR sits on Smart Inventory
4. `docs/REQUIREMENTS.md`: scope, roles, workflows, demo story
5. The doc for your task: `docs/modules/<module>.md`, `docs/change-requests/CR-NNN.md`, or `docs/prompts/<prompt>.md`

## Stack (inherited from Smart Inventory; check `docs/upstream/SI-AGENTS.md` for exact versions)
- Backend: Python, Django, DRF, PostgreSQL, Celery + Redis, Keycloak (authentication). **Authorization (roles, permissions, office scope) lives in our database.**
- Frontend: React + TypeScript, Vite, Ant Design, TanStack Query, i18next (bn/en)
- Runtime: Docker Compose; demo/production on a Linux VM behind Nginx
- BR additions (see `docs/DECISIONS.md`): `maplibre-gl` + `pmtiles` for the rail map (D-BR-009), and a self-hosted Bangladesh PMTiles base map. **No PostGIS** (D-BR-008).

## Architecture rules
- One BR business module = one Django app `backend/apps/br_<module>/` = one folder `frontend/src/features/br-<module>/`.
- **Business logic lives only in `services.py`** (and read-only queries in `selectors.py`). Views, serializers and React components stay thin.
- All frontend HTTP calls go through `frontend/src/api/` (add `br*.ts` files there).
- External systems (SMS gateways, email, maps data import) sit behind an **adapter interface** with a **MockAdapter**. A setting chooses the adapter (`SMS_PROVIDER=mock`, `EMAIL_MODE=mailpit|gmail`).
- **Office scope is enforced server-side on every endpoint, queryset, report, dashboard, export, map popup and background job.** Use the scope helper from `br_org.selectors` (built in 1.3). It wraps core's `effective_scope()`. Never trust an office id sent by the browser.
- Settings that business users may change (limits, enforcement switches, due dates, OTP channel…) go in core's **settings registry**, never in code or `.env`.
- Every BR workflow step that can need approval goes through core's **approval engine**. Never hardcode "AEN approves" in a view.

## BR domain rules (never break)
1. **SSAE/WAY** is the store office (49 now, admin can add more). In the core model it is a warehouse. "SSAE" is the **Store In-Charge** role. "SK" is the **Store Keeper** role (Computer Operator). Role names follow `{POST}-{OFFICE_CODE}`, e.g. `SSAE-CML`, `SK-CML`, `AEN-CML`, `SAEN-CML`, `DEN1-CTG`.
2. A stock line is identified by **office + item + pool + grade**. Pool is the stock category (Imprest, S A Return, Consumable, Petty, Relief Train). Grade is the condition (New, S/H, U/S). The same item may exist in several pools.
3. Stock has 6 states: unrestricted, reserved, quality inspection, blocked, returns, in transfer.
4. **Store In-Charge approval** and **inspection on transfer receipt** are optional. Switches are in master settings (a system default plus per-office overrides, per transaction type). Code must work in both modes.
5. **Issue limits** are per SSAE/WAY and per item or pool. Lines over the limit go up the approval chain set in master settings (default AEN/SAEN → DEN). Lines within the limit are never blocked by over-limit lines.
6. **OTP** is sent through the **OTP service** only. The channel (email / SMS / both) comes from master settings plus the user's preference. SMS is mocked until a gateway is configured.
7. Every issue and transfer gets a **challan number** from the number series. That number is the "Voucher" in the B.R.E/1730 monthly return.
8. A monthly return locks its month for that office once submitted. Re-opening needs DEN approval.
9. Quantities are decimals. Units with display format `ft-in` (rails) are entered and printed as feet-inches.
10. Bangla first: every label has bn and en. Numbers and dates follow the UI language (Bangla digits in Bangla). Printed BR forms (challan, B.R.E/1730) are always in Bangla.

## Data rules
- Every model change gets a migration. **Never edit or delete an existing migration**, and never reset the database to make an error go away.
- Demo data lives only in `python manage.py seed_br_demo` and `docs/data/*`. Nothing is hardcoded in views or the UI.
- Business records are never hard-deleted. Use status fields or soft delete.
- Money is `DECIMAL(14,2)` BDT. Quantities are `DECIMAL(14,3)`. Timestamps are stored in UTC and shown as Asia/Dhaka.

## UI and theme rules
- The theme is **`docs/mockup/theme.html`** (web) and **`docs/mockup/mobile.html`** (mobile PWA). Tokens and layout rules are in `docs/mockup/README.md`.
- Build with Ant Design components themed through tokens in `frontend/src/theme/br/`. **Add no new colours, fonts or UI libraries** unless a `docs/DECISIONS.md` entry approves it.
- Use the Bangla wording from the mockup for labels. Put strings in `frontend/src/i18n/{bn,en}/br-*.json`. No hardcoded UI text.
- Logo and emblem come from `docs/images/` (copied to `frontend/public/br/`). If a file is missing, show the neutral placeholder; never draw an imitation of the BR logo.

## Quality rules
- Write tests for every service function and every key API endpoint (pytest). Scope tests are mandatory: a user must never see another office's data.
- For bugs, write a failing test first.
- Lint: ruff + black (Python), ESLint + Prettier, `tsc --noEmit` (frontend). Code must pass before a task is done.
- Keep the change to the task. Don't refactor or reformat unrelated files.
- Adding a dependency requires a `docs/DECISIONS.md` entry saying why.
- Every acceptance criterion in a prompt needs evidence: a test name or a command and its output.

## Git
- During the build (phases 0–10): one branch per prompt `feat/br-<X.Y>-<slug>`, merged to `master` when green, then tag the milestone (`v0.1-store`, `v0.2-monitoring`, `v0.3-mobile`, `v1.0-demo`).
- After `v1.0-demo`: `cr/NNN-<slug>` for change requests and `fix/NNN-<slug>` for bugs.
- Pulling Smart Inventory fixes: `git fetch upstream && git merge upstream/master`. Then run `make sync-upstream-docs` and all tests. Never rebase shared history.
- Never commit `.env`, dumps, `*.pmtiles`, build output or real secrets.

## Doc-update matrix (required at the end of every task)

| If you changed…                         | Update                                              |
|-----------------------------------------|-----------------------------------------------------|
| A model / table / field                 | `docs/DATABASE.md`                                  |
| An API endpoint or its permissions      | `docs/API.md`                                       |
| Added a module or moved folders         | `docs/STRUCTURE.md` + `docs/modules/<module>.md`    |
| Business behaviour / workflow           | `docs/modules/<module>.md` (+ `docs/REQUIREMENTS.md` if scope changed) |
| A permission code, setting or event code| `docs/modules/<module>.md` (tables "Permissions", "Settings", "Events") |
| An env var                              | `.env.example` + `docs/DEPLOY.md`                   |
| Deployment steps, ports, services       | `docs/DEPLOY.md`                                    |
| Users, roles, seed data, test steps     | `docs/MANUALS.md`                                   |
| Chose a library / pattern / trade-off   | `docs/DECISIONS.md`                                 |
| Needed a core change                    | `docs/change-requests/UPSTREAM-NNN.md` (and stop)   |
| **Always**                              | `TODO.md` (move the item) + `CHANGELOG.md` (Unreleased) |

## Definition of done
- [ ] Acceptance criteria in the prompt or CR are met, each with evidence
- [ ] `make test` and `make lint` pass (backend + frontend)
- [ ] Migrations created where needed, none edited
- [ ] No core file changed (`git diff --stat upstream/master -- backend/core backend/apps/inventory` shows only what existed before this task)
- [ ] Docs updated following the matrix above
- [ ] Report printed in the format below

## Report format (end of every task)
```
✅ Completed: <id> — <title>
➡️ Next: <next prompt file>
📋 Check: <one thing the human should look at>
⚠️ Needs you: <human-only actions, or "nothing">
| # | Acceptance criterion | PASS/FAIL | Evidence |
Files changed: …  Commands to run: …  Decisions recorded: …  Left TBD: …
```

## Never
- Commit `.env` or any real secret (Gmail app password, SMS keys). `docs/MANUALS.md` holds demo-only credentials.
- Edit or delete migrations, or drop the database.
- Edit Smart Inventory core in this repo.
- Put business logic in views or components.
- Hardcode demo data, office codes, roles or approval steps.
- Invent BR requirements. If something is unclear, write `TBD (ask)` in the doc and ask.

## Commands
```bash
make up                      # docker compose up -d --build
make migrate                 # all migrations
make seed-br                 # python manage.py seed_br_demo
make seed-br-reset           # wipe BR demo data and reseed (local only)
make test                    # backend pytest + frontend vitest
make lint                    # ruff, black --check, eslint, tsc
make sync-upstream-docs      # copy upstream AGENTS/README into docs/upstream/
```
