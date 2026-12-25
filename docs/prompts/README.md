# Build plan and prompts: BR P-Way MMS

Run the prompts **in order**. Each one stands on its own and works in Claude Code, Codex, Kilo Code, Copilot, Antigravity or any OpenRouter model. After each prompt, check that its acceptance criteria are met (the agent prints an evidence table) and that `TODO.md` was updated.

★ = hard step: use your strongest model (Claude Opus in Claude Code) and review the result carefully.

## Before prompt 0.1
1. Build Smart Inventory phases 0–9 from its own prompt pack.
2. While doing that, run the six upstream change requests in `docs/upstream-cr/` inside the Smart Inventory repo (each after the SI phase it names).
3. Tag SI after phase 9 (and the CRs). BR starts from that tag.

## How to run a prompt
**Claude Code (recommended: `/model opus`):** start a fresh session per phase and paste:
```text
Read AGENTS.md, docs/upstream/SI-AGENTS.md, TODO.md, docs/STRUCTURE.md and docs/prompts/README.md.
Do not write code yet. Reply with (1) a 10-line summary of the system, (2) any contradiction between the docs,
(3) the prompt you will run next. Then wait for my "go".
```
Then: `/start-task 0.1` → review the report → `/start-task 0.2` → …

**Other agents:** open the next prompt file and say *"Execute docs/prompts/<file> exactly. Follow AGENTS.md."* Run one prompt per session. With small-context models, start a new chat for every prompt.

**Before prompt 0.1 the BR repo doesn't exist yet.** Run 0.1 from a folder that contains this pack (unzipped), with access to the SI repo.

## Plan
| Phase | Sub-phase | Prompt file | Status |
|---|---|---|---|
| 0 Fork and brand | 0.1 Create the BR repo from Smart Inventory ★ | `phase-00-01-fork-repo.md` | ☐ |
|  | 0.2 BR government theme and app shell | `phase-00-02-br-theme-shell.md` | ☐ |
|  | 0.3 BR defaults: terminology, module switches, settings keys | `phase-00-03-br-profile.md` | ☐ |
|  | 0.4 BR demo seed framework | `phase-00-04-seed-framework.md` | ☐ |
| 1 Organisation and access | 1.1 Office levels and office tree (synced with core) ★ | `phase-01-01-office-model.md` | ☐ |
|  | 1.2 Seed the 49 SSAE/WAY organogram | `phase-01-02-organogram-seed.md` | ☐ |
|  | 1.3 Office roles, role types and scope ★ | `phase-01-03-office-roles-scope.md` | ☐ |
|  | 1.4 Mini HRM: employees, designations, sections, gangs, user creation | `phase-01-04-mini-hrm.md` | ☐ |
|  | 1.5 Organogram screen and office drawer | `phase-01-05-organogram-ui.md` | ☐ |
|  | 1.6 Users and roles screens (mini HRM UI) | `phase-01-06-users-roles-ui.md` | ☐ |
|  | 1.7 Phase 1 review: scope regression and manual tests | `phase-01-07-phase1-review.md` | ☐ |
| 2 Comms, OTP and notifications | 2.1 Email (Mailpit/Gmail) and SMS adapters with mock outbox | `phase-02-01-email-sms-adapters.md` | ☑ |
|  | 2.2 OTP service, login OTP gate and set-password links ★ | `phase-02-02-otp-service-gate.md` | ☑ |
|  | 2.3 Notification catalogue, matrix, templates and delivery log (backend) ★ | `phase-02-03-notification-matrix-backend.md` | ☑ |
|  | 2.4 Notification matrix, templates, delivery log and bell (UI) | `phase-02-04-notification-ui.md` | ☑ |
| 3 Items and opening stock | 3.1 BR item attributes, pools, grades, sanction scale, reorder | `phase-03-01-br-item-attributes.md` | ☑ |
|  | 3.2 Clean up and import the pilot item list | `phase-03-02-item-cleanup-import.md` | ☑ |
|  | 3.3 Item master screen | `phase-03-03-item-master-ui.md` | ☑ |
|  | 3.4 Opening stock per SSAE/WAY (grid + Excel, approval, lock) ★ | `phase-03-04-opening-stock.md` | ☑ |
| 4 Store work | 4.1 Store settings: enforcement switches, issue limits, chains, work types ★ | `phase-04-01-store-settings.md` | ☑ |
|  | 4.2 Direct stock out (backend) ★ | `phase-04-02-direct-out-backend.md` | ☑ |
|  | 4.3 Direct stock out wizard (UI) | `phase-04-03-direct-out-ui.md` | ☑ |
|  | 4.4 Stock in variants with rate and attachments | `phase-04-04-stock-in.md` | ☑ |
|  | 4.5 Requisitions (office and app), partial issue, return of unused items | `phase-04-05-requisition-issue-return.md` | ☑ |
|  | 4.6 Recovered and damage tabs, pool transfer | `phase-04-06-damage-pool-move.md` | ☑ |
|  | 4.7 Physical audit (stock verification) | `phase-04-07-physical-audit.md` | ☑ |
|  | 4.8 Current stock (6 states) and approvals inbox | `phase-04-08-stock-approvals-ui.md` | ☑ |
|  | 4.9 Phase 4 review and milestone v0.1-store | `phase-04-09-phase4-review.md` | ☑ |
| 5 Transfers and purchase | 5.1 Store-to-store transfer (backend) ★ | `phase-05-01-transfer-backend.md` | ☑ |
|  | 5.2 Store-to-store transfer (UI) | `phase-05-02-transfer-ui.md` | ☑ |
|  | 5.3 Purchase requisition (backend + UI) | `phase-05-03-purchase-requisition.md` | ☑ |
| 6 Documents and reports | 6.1 Challan and gate pass (Bangla government forms) | `phase-06-01-challan-gatepass.md` | ☑ |
|  | 6.2 B.R.E/1730 monthly return generator ★ | `phase-06-02-bre1730-generator.md` | ☑ |
|  | 6.3 Monthly return workflow and screens | `phase-06-03-monthly-return-workflow.md` | ☑ |
|  | 6.4 Report catalogue (stock group) and report page | `phase-06-04-reports-stock.md` | ☑ |
|  | 6.5 Report catalogue (transactions, issue, requisition, ledger, consumption) | `phase-06-05-reports-transactions.md` | ☑ |
|  | 6.6 Scheduled email reports | `phase-06-06-scheduled-reports.md` | ☑ |
| 7 Dashboards | 7.1 Dashboard KPI services and snapshots | `phase-07-01-dashboard-services.md` | ☑ |
|  | 7.2 The 8 dashboards (UI) | `phase-07-02-dashboards-ui.md` | ☑ |
| 8 Rail map | 8.1 Rail map data model and OSM import | `phase-08-01-map-data-import.md` | ☑ |
|  | 8.2 Self-hosted base map (PMTiles + MapLibre) | `phase-08-02-basemap-pmtiles.md` | ☑ |
|  | 8.3 Rail map screen (layers, search, popups, people) ★ | `phase-08-03-map-ui.md` | ☑ |
|  | 8.4 Map details editing and attachments | `phase-08-04-map-editing.md` | ☑ |
| 9 Mobile app | 9.1 Mobile PWA shell and sign-in | `phase-09-01-mobile-shell-auth.md` | ☑ |
|  | 9.2 Requester screens (request, track, return, alerts) | `phase-09-02-requester-flows.md` | ☑ |
|  | 9.3 SSAE and officer mobile screens | `phase-09-03-officer-mobile.md` | ☑ |
| 10 Demo hardening | 10.1 Realistic demo data | `phase-10-01-demo-seed.md` | ☑ |
|  | 10.2 Demo script and end-to-end tests | `phase-10-02-demo-script-e2e.md` | ☑ |
|  | 10.3 Deploy to the demo VM | `phase-10-03-vm-deploy.md` | ☑ |
|  | 10.4 ToR compliance note and v1.0-demo | `phase-10-04-tor-compliance-tag.md` | ☑ |

## Milestones
| After | Tag | What you can show |
|---|---|---|
| 1.7 | `br-0.2-org` | Organogram, offices, roles, users, scope |
| 4.9 | `v0.1-store` | One SSAE/WAY runs day to day: opening stock, direct out with OTP and limits, stock in, requisitions, returns |
| 7.2 | `v0.2-monitoring` | Transfers, PR, challan, B.R.E/1730, monthly return workflow, reports, all dashboards |
| 9.3 | `v0.3-mobile` | Rail map and mobile PWA |
| 10.4 | `v1.0-demo` | Full demo (localhost; the owner deploys to the VM, D-BR-102) |

## After a break
1. Open `TODO.md` → "In progress" / "Next".
2. Run the next prompt from the table (in Claude Code: `/start-task <id>`).

## After the demo
Changes and bugs follow the change-request and bug flows in AGENTS.md: `/change-request <text>`, `/fix-bug <text>`. Core needs become `docs/change-requests/UPSTREAM-NNN.md`.
