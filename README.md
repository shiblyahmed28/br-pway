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
**Next: 15.2 Public home page and login: run `/model sonnet`**

| Sub-phase | Task | Recommended | Built with | Done |
|---|---|---|---|---|
| 11.1 | Rules, tracking and quality gates | opus | opus | yes |
| 11.2 | Remove the old product name, link and unused parts | sonnet | opus | yes |
| 11.3 | Master settings: every rule in one place, proven by tests | opus | opus | yes |
| 11.99 | Phase audit | opus | opus | yes |
| 12.1 | Login by mobile number, password and OTP: backend | opus | opus | yes |
| 12.2 | Remove Keycloak and connect the web app | opus | opus | yes |
| 12.3 | Store names, acting persons and stores going live | opus | opus | yes |
| 12.99 | Phase audit | opus | opus | yes |
| 13.1 | One approval rule book | opus | opus | yes |
| 13.2 | Limits per post and item, per issue and per month | opus | opus | yes |
| 13.3 | Direct stock out | opus | opus | yes |
| 13.4 | Requisition from request to stock out | opus | opus | yes |
| 13.5 | Stock in, real date and late entry | opus | opus | yes |
| 13.6 | Store-to-store transfer with several items | opus | opus | yes |
| 13.7 | Returns, recovery, damage, category move, count, opening stock | opus | opus | yes |
| 13.8 | Purchase requisition with CE step | sonnet | opus | yes |
| 13.99 | Phase audit | opus | opus | yes |
| 14.1 | Memo number management | opus | opus | yes |
| 14.2 | Challan, gate pass and genuineness check | sonnet | opus | yes |
| 14.3 | B.R.E/1730 as BR prints it | opus | opus | yes |
| 14.4 | Draft, check, submit, lock, re-open | sonnet | opus | yes |
| 14.5 | SMS, push, bell and e-mail | sonnet | opus | yes |
| 14.99 | Phase audit | opus | opus | yes |
| 15.1 | Theme, shell and shared parts | opus | opus | yes |
| 15.2 | Public home page and login | sonnet | - | no |
| 15.3 | Home of SSAE and Store Keeper | opus | - | no |
| 15.4 | Stock out and requisition screens | sonnet | - | no |
| 15.5 | Stock in and transfer screens | sonnet | - | no |
| 15.6 | Stock, returns, damage, count, purchase | sonnet | - | no |
| 15.7 | Monthly return and reports | sonnet | - | no |
| 15.8 | Home of AEN/SAEN and DEN, approvals | sonnet | - | no |
| 15.9 | Admin: settings, limits, memo numbers, people, offices, items | sonnet | - | no |
| 15.10 | Remove the old web app parts | sonnet | - | no |
| 15.99 | Phase audit | opus | - | no |
| 16.1 | Real track, stations and sections | opus | - | no |
| 16.2 | Interactive map screen | opus | - | no |
| 16.3 | Station pages and corrections by the Admin | sonnet | - | no |
| 16.99 | Phase audit | opus | - | no |
| 17.1 | KPI data per store and month | opus | - | no |
| 17.2 | API for the management pages | opus | - | no |
| 17.3 | DG, ADG and CE pages | sonnet | - | no |
| 17.4 | Monthly summary by e-mail | sonnet | - | no |
| 17.99 | Phase audit | opus | - | no |
| 18.1 | Flutter project, gates and theme | opus | - | no |
| 18.2 | Login, PIN and push | opus | - | no |
| 18.3 | Work without internet and safe sending | opus | - | no |
| 18.4 | Screens for mate, keyman and wayman | sonnet | - | no |
| 18.5 | Screens for Store Keeper and SSAE | sonnet | - | no |
| 18.6 | Screens for AEN/SAEN and DEN | sonnet | - | no |
| 18.7 | DG, ADG, CE pages and the map | sonnet | - | no |
| 18.8 | APK, versions and end of the mobile web pages | opus | - | no |
| 18.99 | Phase audit | opus | - | no |
| 19.1 | Demo data for the new flows | sonnet | - | no |
| 19.2 | Whole workflow and every setting | opus | - | no |
| 19.3 | Production server, backup and watch | sonnet | - | no |
| 19.4 | User guides in Bangla | sonnet | - | no |
| 19.5 | Real offices, people and items | sonnet | - | no |
| 19.99 | Phase audit | opus | - | no |
<!-- models:end -->
