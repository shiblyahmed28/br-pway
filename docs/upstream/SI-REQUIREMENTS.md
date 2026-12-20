# Requirements: Smart Inventory

Owner: Shibly Ahmed · Product owner: Shibly · Last updated: 2026-12-16
Business baseline: `docs/CONCEPT.md` (113 sections). This file is the short, current version; module detail is in `docs/modules/`.
Mark any unknown as `TBD (Question Qn)`. Never guess client facts.

## 1. Background and goal
Many Bangladeshi companies adopt Odoo, but organizations with hundreds or thousands of users, many stores and
government-style procedures find its per-user licence (Standard ≈ US$31/user/month annual, 2,000 users ≈
US$0.75M/year) and ERP footprint a poor fit. Smart Inventory is an inventory-first, self-hosted product: one reliable
stock ledger, warehouse-scoped authorization, Bangla documents, approval chains and dashboards, configurable per
client without custom code. Target clients: private companies (manufacturing, distribution, telecom), government
offices and public bodies, groups of companies. A **Bangladesh Railway edition is a separate future project** built
on this product (D-021).

## 2. Demo story (drives `seed_demo` and the demo script in MANUALS.md)
Steps marked *(v1.4)* need phase 9 (requisitions) and join the demo script in 9.7; all other steps work at v1.0.0 (8.7).
1. Org Admin signs in through Keycloak (username or email, then a TOTP code) and switches to "Spectrum Demo Ltd.".
2. Admin opens the setup checklist: UOMs, categories, item types, items (with a custom field), warehouses WH-A, WH-B, WH-C with location trees.
3. Admin creates a role "Store Keeper" and assigns Abul (WH-A) and Hossain (WH-B); Sumi gets "Supervisor" for WH-A + WH-B.
4. Opening stock is imported from Excel (dry-run shows one bad row, fixed, committed).
5. Moinal receives paper at WH-A by scanning barcodes; prints QR labels for 20 laptops (serialized, OIDs).
6. *(v1.4)* Rahima (requisitioner) requests paper and pens; entitlement adds an extra step; Sumi approves; stock is reserved.
7. *(v1.4)* Abul issues against the requisition at the collection slot; Rahima confirms with a one-time code.
8. Abul transfers 50 reams WH-A → WH-B; Hossain receives 45; 5 are written off as lost after approval.
9. Sumi's dashboard and stock report show WH-A + WH-B totals (Pen 100 + 200 = 300) and never WH-C.
10. Low stock triggers an email (Mailpit in dev); the month-end snapshot report arrives by email with PDF and XLSX.
11. Abul tries to open a WH-B document by URL → "not found" (server-side scope).
12. Bangla ↔ English and the four themes are switched live on any screen, including a phone.

## 3. Scope
| In the product (built in phases 0–13) | Mocked in demos (adapters) | Later / optional |
|---|---|---|
| Platform core, master data, warehouses, ledger & valuation, stock documents, transfers, reservations, barcode/QR & scanning, dashboards & reports, snapshots, approvals, requisitions & entitlements, custody, procurement-lite, outbound dispatch, putaway, physical audit, condemnation/disposal, gate pass, external API & webhooks, accounting export, print templates, industry profiles, SMS | SMTP (Mailpit), SMS gateway, accounting system, label printer (PDF/ZPL file), RFID/BLE readers, LLM | AI (phase 15), RFID/BLE (phase 16, optional), platform extraction (phase 17, optional), Bangladesh Railway edition (separate project), invoicing/payments/GL/HR/payroll (never — out of product scope) |

## 4. User roles (seeded as editable roles per organization; detail in `modules/rbac.md`)
| Role | Typical scope | Key permissions |
|------|---------------|-----------------|
| Super Admin | system flag | everything, manages other super admins |
| Organization Admin | whole organization | users, roles, settings, masters, all reports |
| Store In-Charge | warehouses | all stock operations, approve transfers/adjustments |
| Store Keeper | warehouses | stock in/out/return, transfer dispatch/receive, labels, scanning |
| Store Worker | warehouses | scanning, putaway, counting, view stock |
| Supervisor | several warehouses | view stock and reports across them, approve requisitions |
| Approver | org unit | approve requisitions and purchase requisitions |
| Requisitioner | org unit | create and track own requisitions |
| Auditor | warehouses | physical audits, view ledger |
| Management | whole organization | management dashboard and valuation, no posting |
| Gate Guard | warehouses | verify gate passes only |

A user may hold several roles, several in the same warehouse. A role has a default warehouse scope; each
assignment can inherit it or override it (organization / org unit / list of warehouses).

## 5. Modules
| Module | Purpose | Spec |
|--------|---------|------|
| organizations | organizations, org units, cost centres, fiscal years, memberships, branding | `modules/organizations.md` |
| accounts | users (Keycloak), profiles, employees, preferences | `modules/accounts.md` |
| rbac | permissions, roles, scoped assignments, effective access | `modules/rbac.md` |
| audit / files | audit log, login history, sessions, force logout, attachments | `modules/audit.md` |
| settings_registry | Master Settings hierarchy, module flags, terminology, number series | `modules/settings_registry.md` |
| notifications | events, rules, templates, in-app/email/SMS, email configuration | `modules/notifications.md` |
| masterdata | UOM, categories, item types, items, custom fields, brands, suppliers, parties | `modules/masterdata.md` |
| warehouses | warehouses, location tree, capacity, team, item-warehouse policies | `modules/warehouses.md` |
| inventory | ledger, balances, valuation, lots/units, documents, transfers, reservations, reorder | `modules/inventory.md` |
| identification | identifiers, labels, scanning, policies, mass scan | `modules/identification.md` |
| analytics | dashboards, report engine, reports, snapshots, search | `modules/analytics.md` |
| workflow | approval engine, requisitions, entitlements, custody | `modules/workflow.md` |
| procurement | purchase requisition, PO, goods receipt, inspection, supplier return | `modules/procurement.md` |
| outbound | dispatch orders, pick/pack, challan, proof of delivery | `modules/outbound.md` |
| warehouse_ops | putaway, physical audit, condemnation/disposal, gate pass | `modules/warehouse_ops.md` |
| imports / integration / printing / profiles | Excel import, external API, webhooks, accounting export, SMS, print templates, industry profiles | `modules/integration.md` |
| ai | forecasting, suggestions, anomalies, local assistant | `modules/ai.md` |
| hardware | device/adapter/event layer, RFID, BLE (optional) | `modules/hardware.md` |

## 6. Main workflows
State machines are in the module docs: stock transaction and transfer (`inventory.md`), requisition and approval
(`workflow.md`), purchase and goods receipt (`procurement.md`), dispatch (`outbound.md`), physical audit,
condemnation and gate pass (`warehouse_ops.md`). Summary of the core flow:

```mermaid
flowchart LR
  R[Requisition] -->|approval chain| A[Approved]
  A -->|reserve| RS[Reserved stock]
  RS -->|issue at collection slot| I[ISSUE posted]
  I --> C{Returnable?}
  C -->|yes| CU[Custody record] -->|return| RT[RETURN + inspection]
  C -->|no| D[Done]
  LS[Low stock event] --> PR[Purchase requisition] --> PO[Purchase order] --> GRN[Goods receipt + inspection] -->|accepted| RC[RECEIPT posted]
```

## 7. Integrations
| System | Purpose | Demo (mock) | Later (real) | Docs/SDK |
|--------|---------|-------------|--------------|----------|
| Keycloak | SSO, MFA, password reset, optional AD/LDAP | real container (dev realm) | client realm / LDAP | Keycloak 26 docs |
| SMTP | email notifications, reports | Mailpit | Gmail app password / client SMTP | — |
| SMS gateway | notifications, handover OTP | MockAdapter | Bangladeshi gateway adapter (phase 13.5) | provider API |
| Accounting | journal export | file download | Tally Prime XML, CSV (iBAS++ layout TBD (Q3)) | — |
| External systems | master data in/out, stock reads, webhooks | test client | client ERP/HR | OpenAPI |
| Label printers | labels | PDF / ZPL file | Zebra ZPL | ZPL guide |
| RFID / BLE | detection events | simulators | vendor adapters | vendor SDK TBD (Q4) |
| LLM | read-only assistant | fake LLM | local Ollama + small Qwen (CPU) | Ollama API |

## 8. Reports and dashboard
Operational dashboard (`DASHBOARD_VIEW`) and management dashboard (`MANAGEMENT_DASHBOARD_VIEW`). Reports: stock
balance, valuation, item ledger/bin card, movement register, receipts, issues by receiver, transfers & in-transit,
low stock/reorder, near expiry, damaged/quarantined, slow/non-moving, ageing, opening stock, user activity, audit
trail; later requisition, procurement, custody, audit-variance and disposal reports. Every report: column chooser
(same columns in screen/PDF/XLSX/CSV), combined or per-warehouse mode, role access per format, scope-filtered.
Monthly immutable snapshot with an automatic email.

## 9. Non-functional
- Language: Bangla + English (UI, PDF, Excel); optional Bangla digits; dates `DD-MM-YYYY`; currency BDT (৳, Bangladeshi grouping).
- Themes: Classic (default), Light, Dark, Green; organization brand colour; user colours with a contrast check.
- Security: Keycloak SSO + MFA, warehouse-scoped RBAC enforced server-side, audit log, encrypted write-only secrets, OWASP ASVS L2 target (phase 14).
- Scale target: ~2,000 users, 200 concurrent, 50 warehouses, 100,000 items, 5 million movements/year on one VM (8 vCPU, 32 GB).
- Deployment: developer desktop (Docker) → demo VM behind the existing Nginx → client VM (may be air-gapped).
- Works without internet, GPU or hardware.

## 10. Open questions
| # | Question | Answer | Date |
|---|----------|--------|------|
| Q1 | Domain/sub-domain and VM for the v1.0 demo deployment (sub-phase 8.7) | TBD | |
| Q2 | First paying client and its identity setup (standalone Keycloak or AD/LDAP) | TBD | |
| Q3 | Exact iBAS++ / government accounting export layout | TBD | |
| Q4 | RFID/BLE hardware vendor, if any client needs it | TBD | |
| Q5 | Which Bangladeshi SMS gateway(s) to support first | TBD | |

## Appendix: glossary (English · বাংলা)
Organization · প্রতিষ্ঠান — Warehouse/Store · গুদাম/ভান্ডার — Location · অবস্থান — Item · পণ্য — UOM · একক — Lot · লট —
Inventory unit (OID) · ইনভেন্টরি ইউনিট — Ledger · খতিয়ান — On hand · মজুদ — Reserved · সংরক্ষিত — Available · প্রাপ্য —
Opening stock · প্রারম্ভিক মজুদ — Stock in · মাল গ্রহণ — Stock out/Issue · মাল প্রদান — Requisition · চাহিদাপত্র —
Transfer · স্থানান্তর — Physical audit · মজুদ যাচাই — Adjustment · সমন্বয় — Condemnation · অকেজো ঘোষণা —
Disposal · নিষ্পত্তি — Gate pass · গেট পাস — Custody · হেফাজত — Purchase order · ক্রয় আদেশ — Goods receipt · মাল প্রাপ্তি রসিদ —
Delivery challan · ডেলিভারি চালান — Reorder point · পুনঃক্রয় সীমা — Weighted average · গড় দর — Scope · পরিধি.
