# Module: Organizations

Backend app: `backend/core/organizations/` · Frontend: `frontend/src/features/organizations/` · Built in: 1.1, 1.5 · Status: see TODO.md

## Purpose
Top-level data owner. One installation holds one or more organizations (companies of a group). Org units form a tree (HQ, division, department, zone, depot, office); cost centres and fiscal years (July–June by default) belong to an organization. Users join organizations through memberships and switch between them in the header.

## Users and permissions
| Role / permission | Can |
|---|---|
| Super Admin | create/deactivate organizations, manage any membership |
| `orgs.organization.manage` | edit own organization profile and branding |
| `orgs.unit.manage` | manage org units, cost centres, fiscal years |
| any member | read own organizations, switch active organization |

## Entities
Organization (code, names bn/en, logo, brand colour, timezone, fiscal-year start, base currency, valuation method — locked after first posting, industry profile), OrgUnit (tree, type, head user), CostCentre, FiscalYear, OrganizationMembership (user, org, is_default).
(Full columns: `docs/DATABASE.md`.)

## Workflow
No document state machine in this module.

## Business rules
1. Every business row carries `organization_id`; querysets always filter by the active organization (`X-Organization-Id` header, must be a membership).
2. A user without a membership for the requested organization gets 403; Super Admin bypasses.
3. Brand colour is accepted only if contrast against white ≥ 4.5:1.
4. `fiscal_year_for(date, org)` decides the fiscal year (2026-06-30 → 2025-26, 2026-07-01 → 2026-27).
5. Organizations and org units are deactivated, never deleted.

## Screens
| Screen | Route | Mockup | API used |
|---|---|---|---|
| Organization profile & branding | /admin/organization | theme.html#settings (pattern) | `/organizations/` |
| Org unit tree | /admin/org-units | theme.html#warehouse (tree pattern) | `/org-units/` |
| Org switcher (header) | all pages | theme.html header | `/me/`, `/memberships/` |

## Integrations / adapters
| Adapter | Interface | Demo | Real (later) |
|---|---|---|---|
| — | | | |

## Open points
- Cross-organization consolidated reports for group roles arrive in 13.4.
