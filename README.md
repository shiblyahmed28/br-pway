# BR P-Way MMS — Permanent Way Material Management System

> Proof of concept for **Bangladesh Railway (Infrastructure)** by Shibly Ahmed. Built as an edition of **Smart Inventory**. Current version: see `CHANGELOG.md`.

## What it is
SSAE/WAY store offices (49 now, more later) record P-Way materials: opening stock, direct stock out to gangs, stock in, requisitions from a mobile app, returns, recovered material, damage, store-to-store transfers, purchase requisitions and physical audits. The system prints Bangla challans and the official **B.R.E/1730** monthly return, which it sends automatically. Every monitoring office (AEN/SAEN, DEN, CE, HQ) sees live dashboards, reports and an interactive rail map for exactly the stores it supervises. The UI is Bangla first, with OTP login and configurable approvals, limits and notifications.

## Modules
| Module | Purpose | Status |
|--------|---------|--------|
| br_org | Offices, organogram, office roles and scope, mini HRM, gangs | see TODO.md |
| br_comms | Email/SMS adapters, OTP, notification matrix | see TODO.md |
| br_items | Item attributes, pools/grades, clean-up, opening stock | see TODO.md |
| br_store | Direct out/in, requisitions, returns, recovered, damage, audit, store settings | see TODO.md |
| br_transfer | Store-to-store transfer | see TODO.md |
| br_purchase | Purchase requisition | see TODO.md |
| br_reports | Challan, gate pass, B.R.E/1730, monthly return, 20+ reports | see TODO.md |
| br_dash | 8 dashboards | see TODO.md |
| br_map | Interactive rail map | see TODO.md |
| br_mobile | Mobile PWA | see TODO.md |

## Quick start (localhost, after prompt 0.4)
```bash
cp .env.example .env
make up && make migrate && make seed-br
```
App http://localhost:8080 · Mobile http://localhost:8080/m/ · Mailpit (OTP emails) http://localhost:8025 · Demo logins: `docs/MANUALS.md`

## Where to start
| You want to… | Read |
|---|---|
| Understand the system | `docs/REQUIREMENTS.md`, then `docs/STRUCTURE.md` |
| See the UI | `docs/mockup/theme.html`, `docs/mockup/mobile.html` |
| Know what's done and what's next | `TODO.md` |
| Work on it with an AI agent | `AGENTS.md` (all agents) / `CLAUDE.md` (Claude Code) |
| Continue the build | `docs/prompts/README.md` |
| Core (Smart Inventory) changes BR needs | `docs/upstream-cr/README.md` |
| See the database / API | `docs/DATABASE.md`, `docs/API.md` |
| Use the system, demo logins, flowcharts | `docs/MANUALS.md` |
| Test cases and test run log | `docs/TEST-CASES.md` |
| Handle a client change | `docs/change-requests/_TEMPLATE.md` |
| Know why something was done | `docs/DECISIONS.md` |
| Smart Inventory's own docs | `docs/upstream/` |

Created: 2026-12-17
