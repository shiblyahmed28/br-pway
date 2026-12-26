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
| name_bn / name_en | varchar(120) | display name, typed on the office |
| status | varchar(10) | `ACTIVE`, `PROPOSED`, `PILOTED`, `INACTIVE` (INACTIVE only through `deactivate_office`) |
| org_unit_id | FK core org unit, unique | sync (D-BR-003). The unit code is the key without `/` |
| warehouse_id | FK core warehouse, unique null | only when `level.is_store` |
| station_code | varchar(12) null | link to `br_map_station.code` |
| lat, lon | numeric(9,6) null | override; else the station position. Range checks |
| address, phone, email | text | |
| sort | int | order inside parent |

Constraints: unique (organization, key); org_unit and warehouse one-to-one; latitude and longitude range checks. Index (organization, parent). Migration `0002_offices`.

### br_org_officeroletemplate (1.3)
| Column | Type | Notes |
|---|---|---|
| id, created_at, updated_at, created_by, updated_by | base columns | UUIDv7 id |
| level_id | FK office level | PROTECT |
| post | varchar(20) | `SSAE`, `SK`, `REQ`, `AEN`, `SAEN`, `DEN`, `CE`, `ACE`, `DG`, `ADG-INFRA` |
| name_en, name_bn | varchar(100) | the post's name; the role name adds the office name |
| role_type | varchar(12) | `MONITORING` / `END_USER` |
| dashboard_type | varchar(10) | `HQ`, `DEN`, `SUBDIV`, `INCHARGE`, `KEEPER`, `ADMIN`, `MOBILE` |
| permissions | jsonb list | permission codes of the role (the two map codes come from the map flags) |
| scope_mode | varchar(8) | `SELF` or `SUBTREE` |
| auto_include | bool | new offices under the subtree are included automatically |
| own_records_only | bool | a requester sees only the records they made (used from the requisition prompts) |
| map_view, map_edit | bool | add `br.map.view` / `br.map.edit` to the role |
| sort | smallint, is_active bool | |
Unique (level, post). Seeded by step `role_templates` (10 templates). Migration `0003_role_templates_profiles`.

### br_org_brroleprofile (1.3)
| Column | Type | Notes |
|---|---|---|
| id, created_at, updated_at, created_by, updated_by | base columns | UUIDv7 id |
| role_id | one-to-one FK core role | PROTECT. The core role holds the permissions and the computed default scope |
| office_id | FK office | PROTECT |
| template_id | FK template, null | empty for a custom role; SET NULL |
| post | varchar(20) | never changes |
| role_type, dashboard_type, scope_mode, auto_include, own_records_only, map_view, map_edit | as the template | copied from the template; the admin can change them |
| extra_offices, excluded_offices | M2M office | the admin's additions to and removals from the scope |
Unique (office, post); index (office). Role code = `{post}-{office.display_code}`; a DEN uses the office key (`DEN1-CTG`) (D-BR-004, D-BR-017). The scope is computed into the core role's default scope by `services.refresh_role_scope()`: ORG_UNIT (the office's unit, live) when it follows the tree with no extras or excludes, otherwise an explicit WAREHOUSES list that `on_office_tree_changed()` keeps current.

### br_org_seedrecord (0.4)
| Column | Type | Notes |
|---|---|---|
| id, created_at, updated_at, created_by, updated_by | base columns | UUIDv7 id, so newest-first = reverse creation order |
| content_type_id | FK contenttypes | the model of the row the seed created |
| object_id | varchar(64) | that row's pk as text (UUID or integer) |
| step | varchar(60) | the seed step that created it (`--only` / `--reset --only`) |
| seed_tag | varchar(30) | `br-demo` |
Unique (content_type, object_id); index (seed_tag, step). Not a business record. `seed_br_demo --reset` deletes exactly these rows' targets.

### br_org_designation (1.4)
| Column | Notes |
|---|---|
| organization_id, code (varchar 20, upper case), name_bn, name_en, staff_type (`OFFICER`,`OPERATOR`,`MATE`,`KEYMAN`,`WAYMAN`,`OTHER`), sort, is_active | unique (organization, code). 14 seeded (DG, ADG, CE, ACE, DEN, SAEN, AEN, SSAE/WAY, SAE/WAY, UDA, OPERATOR, MATE, KEYMAN, WAYMAN) |

### br_org_employee (1.4)
| Column | Notes |
|---|---|
| organization_id, employee_no (null), name_bn, name_en, designation_id, office_id, gang_id (null) | office is any office level; a gang must belong to the same office |
| staff_type | defaults from the designation |
| mobile (varchar, null) | stored as `+8801XXXXXXXXX`; `01…`, `+880…`, `880…` and Bangla digits are all accepted and normalised |
| email (null) | stored in lower case |
| user_id (one-to-one core user, null) | the login; the password is never stored here (Keycloak owns it) |
| otp_channel_pref (`email`,`sms`,`none`), is_active | |
| photo_id, signature_id (`br_org.0006`) | FK `files.Attachment`, nullable, PROTECT; owner type `br_org.employee` (D-BR-093) |
Unique per organization: employee_no, mobile, `lower(email)` (each only where not null). BR keeps its own employee table; core's `accounts.Employee` is not used (D-BR-018).

### br_org_section · br_org_gang (1.4)
| Table | Columns |
|---|---|
| section | organization_id, office_id (SSAE/WAY), name_bn/en (unique per office), km_from, km_to (numeric(8,3), null), is_active. `line_id` (rail line) comes with the map prompt |
| gang | organization_id, section_id, office_id (copied from the section so scope is one join), number (varchar 8, Bangla digits stored as ASCII; unique per office), km_from, km_to, mate_count, keyman_count, wayman_count (seeded from the Daily Note; real membership is employees with `gang_id`), is_active |
Km notation: the mockup writes `298/1`; it is stored as `298.100`. TBD (ask) whether the post number after the slash is a kilometre post.

## br_comms
| Table | Columns |
|---|---|
| br_comms_otpchallenge (2.2) | id, purpose (`LOGIN`,`DIRECT_OUT`,`REQ_COLLECT`,`SET_PASSWORD`,`MOBILE_SIGNIN`), user_id null, channel (`email`,`sms`,`email+sms`), target_mask (`r***@x.com`), target_key (HMAC of the person or address, rate limits), code_hash (HMAC of id and code), expires_at, attempts, consumed_at (verified), failed_at (attempts used up), ref_type, ref_id, ip |
| br_comms_otpsession (2.2) | user_id, session_key (Keycloak `sid`), verified_at, expires_at; unique (user, session_key). The gate lets a request through when its session has a live row |
| br_comms_otplock (2.2) | user_id, locked_at, unlocked_at null, unlocked_by. An open row (unlocked_at null) is a locked account; failures are counted from the last unlock; set-password codes are not counted. One open row per user (unique constraint, 0004) |
| br_comms_smsoutbox (2.1) | to (`+8801…`), sender (≤11), text, encoding (`GSM7`,`UCS2`), parts, status (`MOCKED`,`SENT`,`FAILED`), provider (`mock`,`bulksmsbd`,`mimsms`,`sendmysms`); index on created_at and to. Only the mock adapter writes it now; the delivery log (2.3) records real sends |
| br_comms_emailoutbox (2.1) | to, subject, text, html, attachments (jsonb, base64, only while queued), status (`SENT`,`QUEUED`,`FAILED`), mode (`mailpit`,`gmail`), send_on (date, queued mails), sent_at, message_id, error (reason code only). The daily cap guard counts today's `SENT` rows; a sent row clears text, html and attachments |
| (no table) event catalogue | The events are declared in code (`notify/catalogue.py::register_event`, `notify/events.py`), like permissions and settings; a table would only repeat them. `test_catalogue_complete` fails when code emits an unregistered event |
| br_comms_matrixcell (2.3) | event_code, recipient_kind (`ACTOR`,`SUBJECT`,`REQUESTER`,`APPROVER`,`ADMIN`,`OFFICE_POST:<post>`,`SCOPE_POST:<post>`), channel (`IN_APP`,`EMAIL`,`SMS`,`PUSH`), enabled; unique (event, kind, channel). A missing cell is off. Defaults come from `fixtures/default_matrix.json` (created at `migrate`, never overwrites an Admin's choice) |
| br_comms_notifytemplate (2.3) | event_code, channel (`IN_APP`,`EMAIL`,`SMS`; a push says the in-app text), lang (`bn`,`en`), subject, body (sandboxed Django template), version; unique (event, channel, lang). Only the Admin's own wording is a row; the default is the file `templates/notify/<code>.<channel>.<lang>.txt` |
| br_comms_delivery (2.3) | event_code, event_id (one per `emit`), office_id null (scope of the log), recipient_id null (null = the admin copy to a plain address), recipient_kind, address (e-mail, `+8801…`, or the user id for in-app/push; `none:…` when there is none), channel, lang, subject, body, subject_alt and body_alt (IN_APP rows only: the same message in the other language, migration 0006; empty on rows made before it), link, status (`PENDING`,`SENT`,`FAILED`,`PENDING_DEVICE`,`SKIPPED`), attempts, next_attempt_at, sent_at, error (reason code only), read_at (IN_APP: the inbox and bell), ref_type, ref_id; unique (event_id, channel, address); indexes on (recipient, channel, created_at), (event, created_at), status |
| br_comms_pushdevice (9.2) | user_id, token (unique), platform, last_seen_at: a phone that asked for push messages; nothing is sent to it yet |
**Core notifications are not reused (D-BR-020).** Core has rules, templates, in-app `Notification` and an e-mail `NotificationDelivery` log (`core/notifications`), with the channels IN_APP and EMAIL only (`# FUTURE(13.5): SMS`), recipients by role or user, and no resend. BR needs SMS, recipients by post and office scope, a matrix grid and resend, and one delivery log for all channels. So BR keeps its own three tables above and sends e-mail and SMS through its own adapters (2.1). Core's engine stays for core events.

## br_items
| Table | Columns |
|---|---|
| br_items_britemprofile (3.1) | item_id (unique), gauge (`MG`,`BG`,`DG`,`NA`), rail_section (`50`,`60R`,`75R`,`75A`,`90A`,`BS`,`ISR`,…), sanction_scale_default null, spec_bn, spec_en, legacy_names (array). The allowed pools are NOT a column: they are core's `inventory_itempool` rows (no row = every pool), written through core's `set_item_pools` (D-BR-023) |
| br_items_itemofficesetting (3.1) | item_id, office_id, sanction_scale null, is_enabled (unique item+office) |
| br_items_reorderlevel (3.1) | item_id, pool_id, office_id null (null = default for all offices), level >= 0. Unique (item, pool, office) and unique (item, pool) where office is null |
| br_items_reordercrossing (3.1) | item_id, pool_id, office_id (unique), is_below, changed_at: the side of the level last seen, so `br.stock.below_reorder` goes out once per crossing |
| br_items_cleanupbatch (3.2) | source_name, status (`DRAFT`,`APPROVED`), raw_rows, approved_by, approved_at, report (json counts) |
| br_items_cleanupgroup (3.2) | batch_id, key (clean name, unique per batch), name_bn / name_en (editable), group_code (RAIL, SLPR, FISH, PNC, FAST, MISC), pool_codes (array), unit_code, gauge, rail_section, decision (`NEW`,`MERGE`,`SKIP`), merge_item_id, item_id (the item made), flagged, flag_reasons, decided_by. The decision is per group, so it is here and not on the row (D-BR-024) |
| br_items_cleanuprow (3.2) | batch_id, group_id, line_no (unique per batch), raw_name, raw_category, raw_condition, pool_code, grade_code, flagged, flag_reason |
| br_items_openingsession (3.4) | office_id (unique per organization), status (`DRAFT`,`SUBMITTED`,`APPROVED`,`LOCKED`), version (raised by every save; core's approval engine refuses an approval of an older draft), submitted_by, submitted_at, approved_by, approved_at, locked_at, core_document_id (the core `OPENING` transaction), send_back_note |
| br_items_openingline (3.4) | session_id, item_id, pool_id, grade_id, qty > 0 (`DECIMAL(14,3)`), unit_rate null or >= 0 (`DECIMAL(14,2)`). Unique (session, item, pool, grade). A zero quantity removes the line. There is no per-line `attachment` column: papers hang on the session (TODO) |

## br_store
| Table | Columns |
|---|---|
| br_store_officeenforcement | office_id, txn_type (a transaction type, or `transfer_receive` for inspection), incharge_required (null = system default), inspection_required (null = default), reason · unique (office, txn_type) · at least one answer set (4.1) |
| br_store_issuelimit | office_id, item_id xor pool_id (check), per_issue_qty `(14,3)`, per_issue_value `(14,2)`, per_month_qty, per_month_value (each null = not limited), tiers jsonb (`[{"over_factor":"1","resolver":"sub_division"},{"over_factor":"3","resolver":"division"}]`), is_active · one active row per office+item and per office+pool (4.1) |
| br_store_worktype | organization, code (unique per organization), name_bn, name_en, sort, is_active (switched off, never deleted) (4.1) |
| br_store_brissueinfo | document_id (core stock document, unique), office_id, stage (`DRAFT`,`WAITING_INCHARGE`,`WAITING_TIER`,`READY`,`POSTED`,`REJECTED`,`CANCELLED`), receiver_kind (`GANG_MEMBER`,`EMPLOYEE`,`OFFICE_USE`), employee_id, gang_id, request_via (`PHONE`,`IN_PERSON`,`APP`), work_type_id, line_side (array Up/Down/Yard), km_from, km_to, work_desc_bn, expects_recovery, expected_recovery_qty, challan_no (unique per organization when set), otp_challenges jsonb (`issuer`/`receiver` challenge ids and `verified` roles; replaces the planned single `otp_challenge_id`), split_parent_id (the document the over-limit lines were split from), note (last send-back or rejection comment), recovery_closed_at / recovery_closed_by (the In-Charge closed the badge by hand), recovery_reminded_at (the daily reminder went out once) (4.4) · employee required unless office use; km_from not above km_to (4.2) |
| br_store_receiverparty | employee_id xor gang_id (check), party_id: the core party that stands for a BR employee as the receiver of a stock document, made on first use (4.2) |
| br_store_recoverylink | issue_id (BrIssueInfo), receipt_id (BrReceiptInfo, unique), qty: how much came back against the issue; made when a RECOVERED receipt posts (4.4) |
| br_store_auditsheet | office_id, pool_id (null: all), ref_no (series `br.audit`, unique per organization), team_bn, stage (`COUNTING`,`WAITING`,`POSTED`,`REJECTED`,`CANCELLED`), started_at, submitted_at, note, adjustment_id (the core adjustment posted on approval, unique) (4.7) |
| br_store_auditline | sheet_id, item_id, pool_id, grade_id (unique together), system_qty (frozen at the start), counted_qty (null: not counted), reason_bn (4.7) |
| br_store_brdamage | document_id (the core status change that blocked the stock, unique), writeoff_id (the core adjustment posted on approval), office_id, stage (`WAITING`,`WRITTEN_OFF`,`REJECTED`,`CANCELLED`), reason_bn, note (4.6) |
| br_store_pooltransfer | document_id (core POOL_MOVE document, unique), office_id, stage (`WAITING_INCHARGE`,`POSTED`,`REJECTED`,`CANCELLED`), challan_no (unique per organization when set), reason_bn, note (4.6) |
| br_store_brreqinfo | requisition_id (core requisition, unique), office_id, via (`APP`,`OFFICE`), requester_employee_id, gang_id, work_type_id, line_side, km_from, km_to, work_desc_bn, collector_id (who collects), forwarded_at, resend_key (the last corrected send, 9.3 review), client_key (one per press of Send, unique with created_by when set, 9.2) (4.5) |
| br_store_brreqissue | issue_id (core requisition issue, unique), requisition_id, challan_no (unique per organization), ready_at, collected_at, otp_challenge, otp_for_id (4.5) |
| br_store_brreturn | document_id (core return document, unique), requisition_id, line_id (core requisition line) or, for a direct stock out, issue_id + item_id (one source, check `br_return_one_source`, D-BR-054), qty (base unit), grade_id, reason: unused items returned against an issue (4.5) |
| br_store_brreturnrequest (9.2) | requisition_id, line_id, qty `(14,3)`, reason, state (`WAITING`,`ACCEPTED`,`REFUSED`), comment, made_id (BrReturn, null): unused items a requester wants to bring back; no stock moves until the store accepts; client_key (one per press of Send, unique with created_by when set) |
| br_store_brformdraft | user_id, key (unique with user), data (jsonb, at most 64 KB): a person's unsent form kept on the server; never a document, holds no stock (D-BR-059) |
| br_store_brreceiptinfo | document_id (core stock document, unique), office_id, kind (`AGAINST_PR`,`PROJECT`,`CONTRACT`,`SECTION_REHAB`,`RECOVERED`,`DIRECT`), stage (`DRAFT`,`WAITING_INCHARGE`,`POSTED`,`REJECTED`,`CANCELLED`), source_batch_id, pr_ref, issue_id, received_on, from_whom, voucher_no, note · a RECOVERED receipt must have an issue (check) (4.4) |
| br_store_sourcebatch | office_id, kind (`PROJECT`,`CONTRACT`,`SECTION_REHAB`,`OTHER`), title_bn, reference_no, date, is_active (off: finished, not offered for a new receipt): where a lot came from; S A Return stock keeps its source (4.4) |

## br_transfer · br_purchase
| Table | Columns |
|---|---|
| br_transfer_transferrequest | no (`TRQ/…`, unique per org), office_id (the store that needs it), status (`OPEN`,`PARTLY_ORDERED`,`ORDERED`,`CLOSED`,`REJECTED`), reason, needed_by null, requisition_ref, note |
| br_transfer_transferrequestline | request_id, item, pool null, grade, qty_needed (>0), qty_ordered (>=0) |
| br_transfer_transferorderinfo | qty_returned (refused at inspection, back at the source; stage `RETURNED`), transfer_id (core `inventory_stocktransfer`, unique), request_line_id null, source_id, destination_id (two different offices), item, pool, grade, qty (>0), stage (`ORDERED`,`WAITING_DISPATCH`,`IN_TRANSIT`,`INSPECTION`,`RECEIVED`,`RETURNED`,`SHORTAGE`,`CLOSED`,`CANCELLED`), ordered_by, ordered_by_role, resolver_office_id (lowest office covering both stores), order_text_bn, carrier_id null (employee), inspection_required, gate_pass_no, challan_no, qty_received null, shortage_qty (>=0), shortage_reason, note, dispatched_at, received_at |
| br_transfer_transferinspection | order_id (unique), reported_by_id (the writer; cannot approve), team (uuid[] employees), status (`ASSIGNED`,`SUBMITTED`,`APPROVED`), result (`OK`,`PARTIAL`,`REJECTED`), report_bn, accepted_qty, approved_by |
| br_purchase_purchaserequisition | no (`PR/…`, unique per org), office_id, status (`DRAFT`,`IN_APPROVAL`,`APPROVED_AWAITING_SUPPLY`,`PARTLY_RECEIVED`,`CLOSED`,`REJECTED`,`CANCELLED`), justification, est_total, closed_reason, note (approval via the core engine, type `br_pr`, keyed by the PR id) |
| br_purchase_prline | pr_id, line_no, item, pool, qty (>0), approved_qty null (>=0; the receipt ceiling), est_rate null, qty_received (>=0); unique (pr, item, pool) |
| br_purchase_receiptlink | pr_line_id, receipt_id (`br_store_brreceiptinfo`), qty (>0); unique (pr_line, receipt) |

## br_reports
| Table | Columns |
|---|---|
| br_reports_monthlyreturn | office_id, year, month (1–12), status (`DRAFT`,`CHECKED`,`SUBMITTED`,`LOCKED`,`NOT_SUBMITTED`,`REOPEN_REQUESTED`,`REOPENED`), due_on, drafted_at, checked_by/at, submitted_by/at, locked_at, was_late, sent_at, sent_to (jsonb: user, name, email), reminded_on, reopen_reason, reopen_count; unique (org, office, year, month). The papers are never stored: they are built from the ledger on demand. Re-open runs in the core engine, type `br_return_reopen`, keyed by the return id |
| br_reports_reportschedule | organization_id, owner_id (the recipient), report_code, fmt (`pdf`,`xlsx`,`docx`), frequency (`DAILY`,`WEEKLY`,`MONTHLY`), weekday (0 = Monday), day_of_month (1–28), params jsonb (office, pool, grade, q), active, last_sent_on (Dhaka date), last_status (`SENT`,`NO_EMAIL`,`LOST_RIGHT`,`ERROR`). The file is never stored; it is built for the owner when the mail leaves |

## br_dash
| Table | Columns |
|---|---|
| br_dash_dailysnapshot | organization_id, office_id, day (Dhaka date), value (Σ stock value × grade factor, 2 dp), items (lines with stock), below_reorder, out_of_stock, receipts_qty, issues_qty, receipts_value, issues_value (BDT; reversed transactions left out, D-BR-057) (that day's, 3 dp). Unique (office, day). `has_state` is false for a backfilled day that carries only receipts and issues (the trend ignores its value). Filled at 01:00 for yesterday (`br_dash.snapshot_nightly`) and by `br_dash_backfill`; the full state is stored at month ends and yesterday, the day's receipts and issues every day |

## br_map (8.1, migration `0001_map_models`)
Rail network as plain tables with GeoJSON in jsonb (no PostGIS, D-BR-008). All have the base columns and `organization_id`.
| Table | Columns |
|---|---|
| br_map_station | code (unique per organization), name_bn/en, type (`JUNCTION`,`REGULAR`,`HALT`,`TERMINAL`), lat, lon (numeric(9,6), range checks), platforms, elevation_m, address, zone, details_bn/en, osm_id, source (`DEMO`,`OSM`,`MANUAL`), active (bool, soft-hide; D-BR-048 (20)) |
| br_map_railline | code (unique), name_bn/en, gauge (`BG`,`MG`,`DG`), track (`S`,`D`), traction, mps_kmh, geometry (GeoJSON LineString, jsonb: the segments joined), km_start, station_codes (jsonb list, in order), details_bn/en, osm_ids, source |
| br_map_tracksegment | line_id (cascade), seq (unique per line), from_station_id, to_station_id, geometry jsonb, km_from, km_to (check from ≤ to), length_km, gauge/track/mps_kmh overrides (blank = the line's) |
| br_map_jurisdiction | line_id, km_from, km_to, office_id (SSAE/WAY), auto (true = made by the nearest-store rule and rebuilt by an import; false = edited by hand and kept) |
| br_map_place | kind (`BRIDGE`,`LEVEL_CROSSING`,`OFFICE`,`WORKSHOP`,`OTHER`), name_bn/en, lat, lon, line_id null, km, details_bn/en, active (bool, soft-hide), osm_id (unique per organization when set), source (`OSM`, `MANUAL`) |

Attachments (photos, papers) are core's `files.Attachment` rows with owner types `br_map.station`, `br_map.segment`, `br_map.line`, `br_map.place` (D-BR-046); there is no `br_map_attachment` table.
`br_org_section` gets `line_id` (FK `br_map_railline`, null, set null), migration `br_org.0005_map_models`: the import links a store's section to the line whose jurisdiction overlaps its km range.

## Seed data
`python manage.py seed_br_demo [--only NAME] [--reset | --fresh]` (framework built in 0.4; each step is added by the prompt that needs the data) loads `docs/data/organogram-v7.json` (49 SSAE/WAY), roles and demo users (see MANUALS.md), designations, sections and gangs, the cleaned item master (from `docs/data/items-526-raw.tsv` after 3.2), opening stock, 3 months of transactions, transfers, PRs, monthly returns, and demo map data (`docs/data/stations-demo.json`).

`--fresh` (`make seed-br-reset`, 10.1, D-BR-099) empties, in one transaction, the ledger, document, approval, requisition, transfer, purchase, return, count, opening, snapshot, issue-limit and reorder-level tables (the list is in `br_org/seeding_clear.py`; tables that point at them go along), deletes the messages, and starts the number series at 1. The ledger is append-only for everybody else: its triggers forbid deleting single rows, and only a demo install (`BR_DEMO_MODE`) may be emptied. The step `history` (order 90, `br_dash/demo_story.py`) then writes three months through the services, with the clock set back by core's `as_of`.

## Migration log (notable)
| Migration | What / why |
|---|---|
