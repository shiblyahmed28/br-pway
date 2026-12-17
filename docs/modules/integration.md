# Module: Imports, integration, printing, industry profiles

Backend app: `backend/apps/imports/, backend/apps/integration/, backend/apps/printing/, backend/apps/profiles/` · Frontend: `frontend/src/features/imports/, integration/, printing/, profiles/` · Built in: 3.5, 13.1–13.5 · Status: see TODO.md

## Purpose
Getting data in and out and configuring a client fast: Excel/CSV imports with dry-run; external REST API for other systems with scoped client-credentials clients, ID mappings and signed webhooks; accounting journal export and employee sync; editable print templates; industry profiles (settings bundles); SMS adapter.

## Users and permissions
| Role / permission | Can |
|---|---|
| `imports.job.run` | imports |
| `integration.api_client.manage`, `integration.webhook.manage` | API clients, webhooks |
| `integration.accounting_export.run` | journal export (sensitive) |
| `printing.template.manage` | print templates |
| `profiles.profile.apply` | apply industry profiles |

## Entities
ImportJob (+ rows, file hash, dry-run result), IntegrationSystem (↔ Keycloak confidential client + role assignment), ExternalIdMapping, WebhookEndpoint/Delivery, GlAccountMapping, AccountingExportBatch, PrintTemplate (doc type, language, html, css, version), IndustryProfile (code, version, applied), SmsConfiguration/Delivery.
(Full columns: `docs/DATABASE.md`.)

## Workflow
No document state machine in this module.

## Business rules
1. Imports call the same services as the UI; dry-run writes nothing; re-importing the same file is idempotent.
2. Integration clients use the same scope engine as users (a client scoped to WH-A cannot read WH-B).
3. Webhooks are signed (HMAC-SHA256), retried with backoff, replayable; 410 stops retries.
4. Journal batches balance (debits = credits) and a period cannot be exported twice without an explicit re-export; optional period lock.
5. Print templates render sandboxed; every printable document has bn and en defaults.
6. Profiles apply idempotently with a dry-run diff and never overwrite admin-changed values (conflict report). Profiles in this product: `generic_company`, `government_office` (D-021: no railway profile here).

## Screens
| Screen | Route | Mockup | API used |
|---|---|---|---|
| Import wizard (upload → errors → commit) | /admin/imports | theme.html#reports (pattern) | `/import-jobs/` |
| API clients, webhooks | /admin/integrations | list pattern | `/webhooks/`, `/external-mappings/` |
| Accounting export | /admin/accounting-export | theme.html#reports | `/accounting-exports/` |
| Print templates (editor + preview) | /admin/print-templates | theme.html#settings | `/print-templates/` |
| Industry profiles | /admin/profiles | theme.html#settings | `/industry-profiles/` |

## Integrations / adapters
| Adapter | Interface | Demo | Real (later) |
|---|---|---|---|
| AccountingExportAdapter | export(batch) → file | generic CSV | Tally Prime XML, iBAS++ CSV (layout TBD Q3) |
| SmsAdapter | send/status/balance | MockSmsAdapter | Bangladeshi gateways (TBD Q5) |
| WebhookSender | deliver(event) | local test receiver | client endpoints |

## Open points
- none
