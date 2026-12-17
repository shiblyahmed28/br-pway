# Smart Inventory

> Product by **Shibly Ahmed**, Dhaka. Current version: see `CHANGELOG.md`.
> This repository starts as a documentation and prompt pack; the code is built sub-phase by sub-phase from `docs/prompts/`.

## What it is
Smart Inventory is a self-hosted inventory and warehouse management system for public and private organizations
with many users and many stores. It keeps one immutable stock ledger, controls who may see and move stock in which
warehouse, and gives each person dashboards and reports for exactly their scope — in Bangla and English. It works
without any hardware; barcode, QR, RFID and BLE are optional. It is positioned for organizations that find Odoo's
per-user licensing or ERP footprint a poor fit. A Bangladesh Railway edition will be a separate project built on this product later.

## Modules
| Module | Purpose | Status |
|--------|---------|--------|
| Platform core (`core/*`) | Organizations, users, Keycloak SSO, roles & warehouse scope, audit, Master Settings, notifications | see TODO.md |
| Master data (`masterdata`) | UOM, categories, item types, items with custom fields, suppliers, receivers | see TODO.md |
| Warehouses (`warehouses`) | Warehouses, location tree, capacity, teams, item policies | see TODO.md |
| Inventory (`inventory`) | Ledger, balances, valuation, lots/units, stock documents, transfers, reservations, reorder | see TODO.md |
| Identification (`identification`) | Barcode/QR labels, scanning, identification policies, mass scan | see TODO.md |
| Analytics (`analytics`) | Dashboards, report engine, monthly snapshots, search | see TODO.md |
| Workflow (`workflow`) | Approval engine, requisitions, entitlements, custody | see TODO.md |
| Procurement (`procurement`) | Purchase requisition, purchase order, goods receipt, supplier return | see TODO.md |
| Outbound (`outbound`) | Dispatch orders, pick/pack, challan, proof of delivery | see TODO.md |
| Warehouse ops (`warehouse_ops`) | Putaway, physical audit, condemnation/disposal, gate pass | see TODO.md |
| Integration (`integration`, `imports`, `printing`, `profiles`) | External API, webhooks, imports, accounting export, print templates, industry profiles, SMS | see TODO.md |
| AI (`ai`) | Forecasts, reorder suggestions, anomalies, local read-only assistant | see TODO.md |
| Hardware (`hardware`, optional) | RFID / BLE adapter layer | see TODO.md |

## Quick start (localhost, after sub-phase 0.5)
```bash
cp .env.example .env          # fill local values; never commit .env
make up                       # starts postgres, redis, keycloak, backend, worker, beat, frontend, nginx, mailpit
make migrate seed             # schema + demo organizations, users, stock
```
- App (through nginx): http://localhost:8080
- API: http://localhost:8080/api/v1/ · API docs: http://localhost:8080/api/docs/ (dev only)
- Keycloak admin (dev): http://localhost:8081 · Mailpit (dev email inbox): http://localhost:8025
- Demo logins: see `docs/MANUALS.md`

For VM deployment, see `docs/DEPLOY.md`.

## Where to start
| You want to… | Read |
|---|---|
| Understand the system | `docs/REQUIREMENTS.md`, then `docs/STRUCTURE.md` |
| Know what's done and what's next | `TODO.md` |
| Work on it with an AI agent | `AGENTS.md` (all agents) / `CLAUDE.md` (Claude Code) |
| Continue the build | `docs/prompts/README.md` |
| See the database / API | `docs/DATABASE.md`, `docs/API.md` |
| Understand one module | `docs/modules/<module>.md` |
| Test the demo by hand | `docs/MANUALS.md` |
| Handle a client change | `docs/change-requests/_TEMPLATE.md` |
| Know why something was done | `docs/DECISIONS.md` |
| See the UI theme | `docs/mockup/theme.html` + `docs/mockup/README.md` |
| Read the original business concept | `docs/CONCEPT.md` (and `docs/TRACEABILITY.md`) |

## Repository layout
See `docs/STRUCTURE.md`.

Created: 2026-12-16
