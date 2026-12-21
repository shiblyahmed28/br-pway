# Database: BR P-Way MMS (BR tables)

PostgreSQL, one database. Core tables are documented in `docs/upstream/SI-DATABASE.md`. This file lists only BR tables. Keep it in line with the models and migrations (see the AGENTS.md matrix).

Conventions are inherited from core: UUIDv7 keys, `created_at/updated_at/created_by`, `org` FK where core requires it, quantities `numeric(14,3)`, money `numeric(14,2)`, timestamps in UTC.

## ERD (main links)
```mermaid
erDiagram
  OFFICE_LEVEL ||--o{ OFFICE : has
  OFFICE ||--o{ OFFICE : parent
  OFFICE ||--|| CORE_ORG_UNIT : mirrors
  OFFICE |o--o| CORE_WAREHOUSE : "SSAE/WAY only"
  OFFICE ||--o{ BR_ROLE_PROFILE : roles
  BR_ROLE_PROFILE ||--|| CORE_ROLE : extends
  OFFICE ||--o{ SECTION : has
  SECTION ||--o{ GANG : has
  EMPLOYEE }o--|| OFFICE : works_in
  EMPLOYEE }o--o| GANG : member
  EMPLOYEE |o--o| CORE_USER : login
  CORE_ITEM ||--|| BR_ITEM_PROFILE : extends
  BR_ITEM_PROFILE }o--o{ CORE_STOCK_POOL : allowed
  CORE_STOCK_DOCUMENT ||--o| BR_ISSUE_INFO : extends
  BR_ISSUE_INFO ||--o{ RECOVERY_LINK : recovered_by
  TRANSFER_REQUEST ||--o{ TRANSFER_REQUEST_LINE : lines
  PURCHASE_REQUISITION ||--o{ PR_LINE : lines
  MONTHLY_RETURN }o--|| OFFICE : for
  RAIL_LINE ||--o{ TRACK_SEGMENT : segments
  RAIL_LINE ||--o{ JURISDICTION : km_ranges
  JURISDICTION }o--|| OFFICE : maintained_by
  STATION ||--o{ TRACK_SEGMENT : ends
```

## br_org
### br_org_officelevel
| Column | Type | Notes |
|---|---|---|
| id, created_at, updated_at, created_by, updated_by | base columns | UUIDv7 id |
| code | varchar(20) unique | `HQ`, `ZONE`, `DIV`, `SUBDIV`, `SSAEWAY` (seeded; admin can add) |
| name_bn / name_en | varchar | band label in the organogram |
| rank | smallint | 1 = top; used for band order |
| band_color, node_color | varchar(9) | band background and office box colour, from `docs/mockup/theme.html` (`LV`, `NC`) |
| is_store | bool | true for SSAE/WAY (creates a core warehouse) |

### br_org_office
| Column | Type | Notes |
|---|---|---|
| id, created_at, updated_at, created_by, updated_by | base columns | UUIDv7 id |
| organization_id | FK organization | the BR organization (every business table has one) |
| key | varchar(40) | unique per organization. `HQ`, `CE-E`, `DEN1-DA`, `SUBDIV-DA`, `SSAE/WAY-CML` (D-BR-004, D-BR-016) |
| display_code | varchar(12) | `CML`, `DA` |
| level_id | FK officelevel | |
| parent_id | FK office null | tree |
| name_bn / name_en | varchar(120) | display name built from `br.office.display_template` |
| status | varchar(10) | `ACTIVE`, `PROPOSED`, `PILOTED`, `INACTIVE` (INACTIVE only through `deactivate_office`) |
| org_unit_id | FK core org unit, unique | sync (D-BR-003). The unit code is the key without `/` |
| warehouse_id | FK core warehouse, unique null | only when `level.is_store` |
| station_code | varchar(12) null | link to `br_map_station.code` |
| lat, lon | numeric(9,6) null | override; else the station position. Range checks |
| address, phone, email | text | |
| sort | int | order inside parent |

Constraints: unique (organization, key); org_unit and warehouse one-to-one; latitude and longitude range checks. Index (organization, parent). Migration `0002_offices`.

### br_org_officeroletemplate
| level_id, post (`SSAE`, `SK`, `AEN`, `SAEN`, `DEN`, `CE`, `ACE`, `DG`, `ADG-INFRA`), role_type (`MONITORING`/`END_USER`), dashboard_type (`HQ`,`DEN`,`SUBDIV`,`INCHARGE`,`KEEPER`,`ADMIN`,`MOBILE`), permission codes (array), scope_mode (`SELF`,`SUBTREE`), auto_include bool |

### br_org_brroleprofile
| role_id (FK core role, unique), office_id, post, role_type, dashboard_type, scope_mode, auto_include, extra_offices (M2M office), excluded_offices (M2M office), map_view bool, map_edit bool |
Role name = `{post}-{office.display_code}`. The effective scope is computed into a core role-assignment scope by `services.refresh_role_scope()` (on save and when offices change).

### br_org_seedrecord (0.4)
| Column | Type | Notes |
|---|---|---|
| id, created_at, updated_at, created_by, updated_by | base columns | UUIDv7 id, so newest-first = reverse creation order |
| content_type_id | FK contenttypes | the model of the row the seed created |
| object_id | varchar(64) | that row's pk as text (UUID or integer) |
| step | varchar(60) | the seed step that created it (`--only` / `--reset --only`) |
| seed_tag | varchar(30) | `br-demo` |
Unique (content_type, object_id); index (seed_tag, step). Not a business record. `seed_br_demo --reset` deletes exactly these rows' targets.

### br_org_designation · br_org_employee
| employee | employee_no (unique null), name_bn, name_en, designation_id, office_id, gang_id null, staff_type (`OFFICER`,`OPERATOR`,`MATE`,`KEYMAN`,`WAYMAN`,`OTHER`), mobile (E.164, unique null), email (unique null), user_id (FK core user unique null), otp_channel_pref (`email`,`sms`,`none`), photo, signature (core files), is_active |

### br_org_section · br_org_gang
| section | office_id (SSAE/WAY), name_bn/en, line_id (FK br_map_railline null), km_from, km_to (numeric(8,3)) |
| gang | section_id, number (varchar 8, unique per office), km_from, km_to, mate_count, keyman_count, wayman_count (seeded from the Daily Note; real membership is employees with `gang_id`) |

## br_comms
| Table | Columns |
|---|---|
| br_comms_otpchallenge | id, purpose (`LOGIN`,`DIRECT_OUT`,`REQ_COLLECT`,`SET_PASSWORD`,`MOBILE_SIGNIN`), user_id null, target (masked copy), channel (`email`,`sms`), code_hash, expires_at, attempts, consumed_at, ref_type, ref_id, ip |
| br_comms_otpsession | session_key/jti, user_id, verified_at, expires_at (gate state) |
| br_comms_smsoutbox | to, text, sender, provider, status (`QUEUED`,`SENT`,`FAILED`,`MOCKED`), provider_ref, error, sent_at (mock and real) |
| br_comms_eventdef | code unique (`br.direct_out.approval_needed`…), module, name_bn/en, recipient_kinds allowed (auto-registered from code; a test fails if one is missing) |
| br_comms_matrixcell | event_code, recipient_kind (`ACTOR`,`REQUESTER`,`OFFICE_POST:<post>`,`SCOPE_POST:<post>`,`APPROVER`,`ADMIN`), channel (`IN_APP`,`EMAIL`,`SMS`,`PUSH`), enabled |
| br_comms_template | event_code, channel, lang (`bn`,`en`), subject, body (sandboxed Django template), version |
| br_comms_delivery | event_code, recipient user/employee, channel, rendered subject/body, status (`PENDING`,`SENT`,`FAILED`,`PENDING_DEVICE`,`SKIPPED`), attempts, next_attempt_at, error, ref_type/ref_id |
(If core notifications already have equivalent tables, the BR tables add only what is missing. Prompt 2.3 decides this from the code and records it here.)

## br_items
| Table | Columns |
|---|---|
| br_items_britemprofile | item_id (unique), gauge (`MG`,`BG`,`DG`,`NA`), rail_section (`50`,`60R`,`75R`,`75A`,`90A`,`BS`,`ISR`,…), allowed_pools (M2M core pool), sanction_scale_default, spec_bn, spec_en, legacy_names (array) |
| br_items_itemofficesetting | item_id, office_id, sanction_scale, is_enabled (unique item+office) |
| br_items_reorderlevel | item_id, pool_id, office_id null (null = default), level |
| br_items_cleanupbatch / cleanuprow | source file, raw name, raw category, raw condition, normalized key, suggested item, decision (`NEW`,`MERGE`,`SKIP`), decided_by |
| br_items_openingsession | office_id unique, status (`DRAFT`,`SUBMITTED`,`APPROVED`,`LOCKED`), approved_by, locked_at, core_document_id |
| br_items_openingline | session_id, item_id, pool_id, grade_id, qty, unit_rate, attachment |

## br_store
| Table | Columns |
|---|---|
| br_store_officeenforcement | office_id, txn_type, incharge_required (null = system default), inspection_required (null = default) |
| br_store_issuelimit | office_id, item_id null, pool_id null (one of the two), per_issue_qty, per_issue_value, per_month_qty, per_month_value, tiers jsonb (`[{"over_factor":1,"resolver":"sub_division"},{"over_factor":3,"resolver":"division"}]`) |
| br_store_worktype | code, name_bn/en, active |
| br_store_brissueinfo | document_id (core doc, unique), receiver_kind (`GANG_MEMBER`,`EMPLOYEE`,`OFFICE_USE`), employee_id, gang_id, request_via (`PHONE`,`IN_PERSON`,`APP`), work_type_id, line_side (array Up/Down/Yard), km_from, km_to, work_desc_bn, expects_recovery, expected_recovery_qty, challan_no, otp_challenge_id, split_parent_id |
| br_store_recoverylink | issue_document_id, receipt_document_id, qty |
| br_store_sourcebatch | office_id, kind (`PROJECT`,`CONTRACT`,`SECTION_REHAB`,`OTHER`), title_bn, reference_no, date |
| br_store_pooltransfer | document_id, from_pool, to_pool, reason |
| br_store_auditsheet / auditline | office, period, team, status · item, pool, grade, system_qty, counted_qty, reason |

## br_transfer · br_purchase
| Table | Columns |
|---|---|
| br_transfer_request | no (`TRQ/…`), from_office (needing), status (`OPEN`,`ORDERED`,`PARTLY_ORDERED`,`CLOSED`,`REJECTED`), reason, needed_by, requisition_ref null |
| br_transfer_requestline | request_id, item, pool null, grade, qty_needed, qty_ordered |
| br_transfer_orderinfo | core transfer document (unique), request_line_id null, ordered_by_role, order_text_bn, carrier_employee_id, inspection_required, gate_pass_no, challan_no, shortage_qty |
| br_transfer_inspection | orderinfo_id, team (array employee), result (`OK`,`PARTIAL`,`REJECTED`), report_file, approved_by |
| br_purchase_requisition | no (`PR/…`), office_id, status (`DRAFT`,`IN_APPROVAL`,`APPROVED_AWAITING_SUPPLY`,`PARTLY_RECEIVED`,`CLOSED`,`REJECTED`,`CANCELLED`), justification, est_total, approval_instance_id |
| br_purchase_prline | pr_id, item, pool, qty, est_rate, qty_received |
| br_purchase_receiptlink | pr_line_id, receipt_document_line_id, qty |

## br_reports
| Table | Columns |
|---|---|
| br_reports_monthlyreturn | office_id, period (date, 1st of month), status (`DRAFT`,`CHECKED`,`SUBMITTED`,`LOCKED`,`NOT_SUBMITTED`,`REOPEN_REQUESTED`,`REOPENED`), draft_generated_at, checked_by, submitted_by, submitted_at, pdf_file, xlsx_file, sent_to (jsonb), verify_code, version |
| br_reports_schedule | report_code, cron, filters jsonb, recipients (roles/users), format |

## br_map
| Table | Columns |
|---|---|
| br_map_station | code unique, name_bn/en, type (`JUNCTION`,`REGULAR`,`HALT`,`TERMINAL`), lat, lon, platforms, elevation_m, address, zone, details_bn/en, osm_id, source (`DEMO`,`OSM`,`MANUAL`) |
| br_map_railline | code, name_bn/en, gauge, track (`S`,`D`), traction, mps_kmh, geometry (GeoJSON LineString/MultiLineString, jsonb), km_start, details, osm_ids |
| br_map_tracksegment | line_id, from_station, to_station, geometry jsonb, km_from, km_to, length_km, gauge/track/mps overrides |
| br_map_jurisdiction | line_id, km_from, km_to, office_id (SSAE/WAY) |
| br_map_place | kind (`BRIDGE`,`LEVEL_CROSSING`,`OFFICE`,`WORKSHOP`,`OTHER`), name_bn/en, lat, lon, line_id null, km, details |
| br_map_attachment | target_type (`station`,`segment`,`place`,`line`), target_id, file (core files), caption |

## Seed data
`python manage.py seed_br_demo [--only NAME] [--reset]` (framework built in 0.4; each step is added by the prompt that needs the data) loads `docs/data/organogram-v7.json` (49 SSAE/WAY), roles and demo users (see MANUALS.md), designations, sections and gangs, the cleaned item master (from `docs/data/items-526-raw.tsv` after 3.2), opening stock, 3 months of transactions, transfers, PRs, monthly returns, and demo map data (`docs/data/stations-demo.json`).

## Migration log (notable)
| Migration | What / why |
|---|---|
