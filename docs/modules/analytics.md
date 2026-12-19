# Module: Dashboards, reports, snapshots, search

Backend app: `backend/apps/analytics/` · Frontend: `frontend/src/features/analytics/` · Built in: 8.1–8.6 · Status: see TODO.md

## Purpose
One dashboard engine and one report engine, both using the same scope engine as the API. Monthly immutable snapshots with an automatic report email, and the global search in the header.

## Users and permissions
| Role / permission | Can |
|---|---|
| `analytics.dashboard.view` | operational dashboard |
| `analytics.dashboard.management_view` | management dashboard (values, trends) |
| `analytics.dashboard.manage` | the default layout of a role |
| `analytics.report.view` / `export` | run / export reports (per format via report role access) |
| `analytics.report.manage` | report access and defaults |
| `analytics.snapshot.view` | monthly snapshots |

## Entities
Dashboard, DashboardWidget, SavedDashboardLayout, ReportDefinition (code-registered) + ReportColumn + ReportRoleAccess (VIEW/EXPORT_PDF/EXPORT_XLSX/EXPORT_CSV), SavedReport, ReportExecution (params, rows, file, status, duration), InventoryMonthlySnapshot + lines (opening/in/out/closing qty & value; immutable).
(Full columns: `docs/DATABASE.md`.)

## Workflow
No document state machine in this module.

## Business rules
1. Every widget, report, export, snapshot email and search result is filtered by `effective_scope`. Totals are computed after filtering.
2. The column chooser drives screen, PDF, XLSX and CSV identically.
3. Large reports (> 5,000 rows or PDF > 20 pages) run in Celery and notify when ready.
4. Every export is audited (who, what, filters, row count).
5. Snapshots: 00:30 Asia/Dhaka on day 1 for the previous month; immutable; closing = next opening.
6. PDFs carry organization branding and render Bangla; CSV is UTF-8 with BOM.

## Screens
| Screen | Route | Mockup | API used |
|---|---|---|---|
| Dashboard (operational / management) | / | theme.html#dashboard | `/dashboards/`, `/dashboard-widgets/{code}/data/` |
| Report list and runner | /reports | theme.html#reports | `/reports/`, `/reports/{code}/run/`, `/report-executions/` |
| Monthly snapshots | /reports/snapshots | list pattern | `/snapshots/` |
| Global search (header) | all pages | theme.html header | `/search/` |

## Integrations / adapters
| Adapter | Interface | Demo | Real (later) |
|---|---|---|---|
| — | | | |

## Standard report pack (8.5)
Stock balance · Stock valuation · Item ledger / bin card · Movement register · Receipts register · Issues register (by receiver type, department, purpose) · Transfers & in-transit · Low stock / reorder · Near expiry · Damaged / quarantined / lost · Slow-moving & non-moving · Stock ageing · Opening stock statement · User activity · Audit trail export. Later phases add requisition, procurement, custody, audit-variance and disposal reports.

## KPIs (8.1)
Stock value, items in stock, low-stock count, near-expiry count, pending approvals, transfers in transit, today's receipts/issues, damaged/quarantined; charts: receipts vs issues trend, top issued items, stock by category/warehouse, ABC split.

## As built (8.1, D-073)
Operational widgets: items in stock, warehouses, low stock, out of stock, expiring soon, damaged or quarantined, waiting
for approval, on the way, receipts and issues today, receipts/issues trend, stock by warehouse, items to reorder, recent
activity. Management: stock value, value trend, stock by category (top branch), most issued, ABC split, with some of the
operational ones. Trends are per day up to 62 days, then per month. Reversed documents count nowhere in the flows.

## Screens as built (8.2, D-074)
`/`: the operational and, with the permission, the management dashboard; period, warehouse and category filters; edit
mode (drag by the title, resize, hide, show again, save, back to the default). Saved with the layout: the filters.

## Open points
- No screen for the default layout of a role (API only): TBD.
- Item filter and location filter (CONCEPT §70) are not offered: TBD.
