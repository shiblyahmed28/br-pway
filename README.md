# BR P-Way MMS: Permanent Way Material Management System

The material system of **Bangladesh Railway** for its 49 permanent way stores (SSAE/WAY), made by Shibly Ahmed for a real pilot.

## What it does
Stores record what they receive, issue, transfer, count and send back. Gangs ask for material on the phone. The AEN/SAEN, DEN, CE and headquarters approve, and see stock, reports and a rail map for the stores under their own office. The system prints Bangla challans, gate passes and the monthly return **B.R.E/1730**. Every screen is in Bangla and English, Bangla first.

## Quick start on a local machine
Needs Docker with Compose, `uv`, Node 26 and pnpm.
```bash
cp .env.example .env        # works as it is
make up && make migrate && make seed-br
```
App: http://localhost:8080 · mail inbox for sign-in codes: http://localhost:8025 · demo logins: `docs/MANUALS.md`

```bash
make ci      # gate 1: lint, types, tests, migrations, build
make e2e     # gate 2: browser tests on a stack of their own
make help    # everything else
```

## Start here
| You want to | Read |
|---|---|
| Know the rules of the system | `docs/WORKFLOW.md` (it wins over everything else) |
| See what is done and what is next | `STATUS.md`, `TODO.md` |
| Work on it, as a person or an AI agent | `AGENTS.md` |
| Build the next step | `docs/prompts/README.md` |
| See how a screen must look | `docs/mockup/theme.html` |
| Understand the code | `docs/STRUCTURE.md`, `docs/modules/`, `docs/DATABASE.md`, `docs/API.md` |
| Use the system or show the demo | `docs/MANUALS.md` |
| Test it by hand | `docs/TEST-CASES.md` |
| Install it | `docs/DEPLOY.md` |
| Know what it does not do | `docs/KNOWN-LIMITS.md` |
| Know why something was done | `docs/DECISIONS.md` |

## Which model to use
<!-- models:start -->
<!-- models:end -->
