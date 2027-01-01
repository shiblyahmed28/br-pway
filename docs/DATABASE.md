# Database: BR P-Way MMS (BR tables)

PostgreSQL, one database. The BR tables come first, the tables of the base apps under "Base tables" at the end. Keep it in line with the models and migrations (see the AGENTS.md matrix).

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
| band_color, node_color | varchar(9) | old band and box colour of the organogram; the web takes its colours from the theme now (D-BR-144, CO-264) |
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
| place_bn / place_en | varchar(120) | what the Admin types: `রাজবাড়ী` (12.3) |
| name_bn / name_en | varchar(200) | the shown name, `SSAE/WAY-রাজবাড়ী`; written only by `naming.write_names` from the place and `br.store.name_format` |
| status | varchar(10) | `PROPOSED`, `PREPARING`, `LIVE`, `CLOSED` (12.3). Only a LIVE store moves stock; CLOSED only through `deactivate_office` |
| live_since | timestamptz null | when the store went live |
| org_unit_id | FK core org unit, unique | sync (D-BR-003). The unit code is the key without `/` |
| warehouse_id | FK core warehouse, unique null | only when `level.is_store` |
| station_code | varchar(12) null | link to `br_map_station.code` |
| lat, lon | numeric(9,6) null | override; else the station position. Range checks |
| address, phone, email | text | |
| sort | int | order inside parent |

Constraints: unique (organization, key); org_unit and warehouse one-to-one; latitude and longitude range checks. Index (organization, parent). Migration `0002_offices`.

Migrations `0010_names_states_acting` and `0011_names_and_states_data`: the old name became the place; `ACTIVE`/`PILOTED` became `LIVE` for a store with any stock paper and for every other office, else `PREPARING`; `INACTIVE` became `CLOSED`.

### br_org_actingassignment (12.3)
| Column | Type | Notes |
|---|---|---|
| id, created_at, updated_at, created_by, updated_by, organization_id | base columns | |
| office_id | FK office | PROTECT |
| post | varchar(20) | `SSAE`, `AEN`, `SAEN`, `DEN` |
| person_id | FK user | who acts |
| absent_id | FK user null | who is away; empty when the post is vacant |
| starts_on, ends_on | date | both included, Dhaka days; check `br_acting_dates` |
| reason | varchar(300) | |
| assignment_id | FK core role assignment, unique | the right itself, valid for the same days |
| ended_at, ended_by_id | null | ended before the last day |

Never deleted. No two rows of one post share a day (`services_acting.name_acting`, under a lock). Index (office, post, starts_on).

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
| mobile (varchar, null) | stored as `01XXXXXXXXX` since 12.2 (migration `br_org.0009`); it is the login number, so a person with an open login must have one; `01…`, `+880…`, `880…` and Bangla digits are all accepted and normalised |
| email (null) | stored in lower case |
| user_id (one-to-one core user, null) | the login; the password is in `br_login_loginaccount`, as a hash |
| otp_channel_pref (`email`,`sms`,`none`), is_active | |
| photo_id, signature_id (`br_org.0006`) | FK `files.Attachment`, nullable, PROTECT; owner type `br_org.employee` (D-BR-093) |
Unique per organization: employee_no, mobile, `lower(email)` (each only where not null). BR keeps its own employee table; core's `accounts.Employee` is not used (D-BR-018).

### br_org_section · br_org_gang (1.4)
| Table | Columns |
|---|---|
| section | organization_id, office_id (SSAE/WAY), name_bn/en (unique per office), km_from, km_to (numeric(8,3), null), is_active. `line_id` (rail line) comes with the map prompt |
| gang | organization_id, section_id, office_id (copied from the section so scope is one join), number (varchar 8, Bangla digits stored as ASCII; unique per office), km_from, km_to, mate_count, keyman_count, wayman_count (seeded from the Daily Note; real membership is employees with `gang_id`), is_active |
Km notation: the mockup writes `298/1`; it is stored as `298.100`. What the number after the slash means is asked under "Waiting for Bangladesh Railway" in `TODO.md`.

## br_login
Our own login (12.1). Hashes only: no password, code or token can be read from these tables.

| Table | Columns |
|---|---|
| br_login_loginaccount (12.1) | user_id (unique), mobile null (unique; only for a person without a staff record), password_hash (Argon2), password_set_at |
| br_login_loginguard (12.1) | key (HMAC of the number, unique, also for unknown numbers), failures, last_try_at, locked_until. Deleted a day after the last try |
| br_login_loginticket (12.1) | token_hash (unique), flow (`LOGIN`,`FIRST_LOGIN`,`RESET`,`APP`), step (`CODE`,`PASSWORD`), user_id null (unknown number), number_key, code_hash, code_expires_at, expires_at, used_at. Deleted after a day |
| br_login_loginsession (12.1) | user_id, kind (`WEB`,`APP`), token_hash (unique), token_expires_at null (phone), device_hash, device_name, ip, user_agent, started_at, last_seen_at, ended_at, end_reason (`LOGOUT`,`IDLE`,`EXPIRED`,`DEVICE_ENDED`,`PASSWORD`,`STOLEN`). Its id is the session id in the base table of sessions |
| br_login_refreshtoken (12.1) | session_id, token_hash (unique), used_at. Deleted 7 days after the session ended |
| br_login_rememberedbrowser (12.1) | user_id, remembered_at, ended_at |

## br_comms
| Table | Columns |
|---|---|
| br_comms_otpchallenge (2.2) | id, purpose (`DIRECT_OUT`,`REQ_COLLECT`; `LOGIN`,`SET_PASSWORD`,`MOBILE_SIGNIN` only in rows of before 12.2), user_id null, channel (`email`,`sms`,`email+sms`), target_mask (`r***@x.com`), target_key (HMAC of the person or address, rate limits), code_hash (HMAC of id and code), expires_at, attempts, consumed_at (verified), failed_at (attempts used up), ref_type, ref_id, ip |
| br_comms_otpsession (2.2) | user_id, session_key, verified_at, expires_at; unique (user, session_key). Not used since 12.2; the rows of before are kept |
| br_comms_otplock (2.2) | user_id, locked_at, unlocked_at null, unlocked_by. An open row (unlocked_at null) is a locked account; failures are counted from the last unlock. One open row per user (unique constraint, 0004) |
| br_comms_smsoutbox (2.1) | to (`+8801…`), sender (≤11), text, encoding (`GSM7`,`UCS2`), parts, status (`MOCKED`,`SENT`,`FAILED`), provider (`mock`); index on created_at and to. Only the mock adapter writes it now; the delivery log (2.3) records real sends |
| br_comms_emailoutbox (2.1) | to, subject, text, html, attachments (jsonb, base64, only while queued), status (`SENT`,`QUEUED`,`FAILED`), mode (`mailpit`,`gmail`), send_on (date, queued mails), sent_at, message_id, error (reason code only). The daily cap guard counts today's `SENT` rows; a sent row clears text, html and attachments |
| (no table) event catalogue | The events are declared in code (`notify/catalogue.py::register_event`, `notify/events.py`), like permissions and settings; a table would only repeat them. `test_catalogue_complete` fails when code emits an unregistered event |
| br_comms_matrixcell (2.3) | event_code, recipient_kind (`ACTOR`,`SUBJECT`,`REQUESTER`,`APPROVER`,`ADMIN`,`OFFICE_POST:<post>`,`SCOPE_POST:<post>`), channel (`IN_APP`,`EMAIL`,`SMS`,`PUSH`), enabled; unique (event, kind, channel). A missing cell is off. Defaults come from `fixtures/default_matrix.json` (created at `migrate`, never overwrites an Admin's choice) |
| br_comms_notifytemplate (2.3) | event_code, channel (`IN_APP`,`EMAIL`,`SMS`,`PUSH`; a push may not name values), lang (`bn`,`en`), subject, body (sandboxed Django template), version; unique (event, channel, lang). Only the Admin's own wording is a row; the default is the file `templates/notify/<code>.<channel>.<lang>.txt` |
| br_comms_delivery (2.3) | event_code, event_id (one per `emit`), office_id null (scope of the log), recipient_id null (null = the admin copy to a plain address), recipient_kind, address (e-mail, `+8801…`, or the user id for in-app/push; `none:…` when there is none), channel, lang, subject, body, subject_alt and body_alt (IN_APP rows only: the same message in the other language, migration 0006; empty on rows made before it), link, status (`PENDING`,`SENT`,`FAILED`,`PENDING_DEVICE`,`SKIPPED`), attempts, next_attempt_at, sent_at, error (reason code only), read_at (IN_APP: the inbox and bell), ref_type, ref_id; unique (event_id, channel, address); indexes on (recipient, channel, created_at), (event, created_at), status |
| br_comms_pushdevice (9.2) | user_id, token (unique), platform, last_seen_at: a phone with the app; deleted when Firebase reports that the app is gone (14.5) |
| br_comms_smsday (14.5) | day (unique), parts, messages, warned_at: the SMS of one day, for the limit `br.sms.daily_limit` |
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
| br_store_officeenforcement | **Not used since 11.3**: copied to `setting_values`, rows kept (D-BR-120). office_id, txn_type (a transaction type, or `transfer_receive` for inspection), incharge_required (null = system default), inspection_required (null = default), reason · unique (office, txn_type) · at least one answer set (4.1) |
| br_store_postlimit | organization_id, office_id null (= every store), post (`MATE`,`KEYMAN`,`WAYMAN`,`OTHER`) xor employee_id, item_id xor pool_id, per_issue, per_month `(14,3)` (null = not limited; at least one is set), is_active · one active row per store, post or person, and item or category (13.2) |
| br_store_memofile | office_id, digits (18 or 22), text (Latin digits, unique per organization): one official file number of one store (14.1) |
| br_store_memoassignment | office_id, kind (`MAIN`,`CHALLAN`,`GATE_PASS`,`TRANSFER_ORDER`,`MONTHLY_RETURN`), file_id, valid_from, reason · unique (office, kind, valid_from) (14.1) |
| br_store_memocounter | file_id, year, last · unique (file, year): the last issue number given (14.1) |
| br_store_memoentry | the register: office_id, file_id, year, seq (unique together with the file), number, kind, given_on, receiver_bn, receiver_en, paper_type (`direct_out`,`requisition_issue`,`transfer`,`monthly_return`), paper_id, state (`GIVEN`,`CANCELLED`), cancelled_at, cancel_reason. Never deleted (14.1) |
| br_store_issuelimit | **Not used since 13.2**: quantity limits copied to `br_store_postlimit`, rows kept (D-BR-129). office_id, item_id xor pool_id, per_issue_qty, per_issue_value, per_month_qty, per_month_value, tiers jsonb, is_active (4.1) |
| br_store_worktype | organization, code (unique per organization), name_bn, name_en, sort, is_active (switched off, never deleted) (4.1) |
| br_store_brissueinfo | document_id (core stock document, unique), office_id, stage (`DRAFT`,`WAITING_INCHARGE`,`WAITING_TIER`,`READY`,`POSTED`,`REJECTED`,`CANCELLED`,`REVERSED`), receiver_kind (`GANG_MEMBER`,`EMPLOYEE`,`OFFICE_USE`), employee_id, gang_id, request_via (`PHONE`,`IN_PERSON`,`APP`), work_type_id, line_side (array Up/Down/Yard), km_from, km_to, work_desc_bn, real_date, late_reason (13.5) (the day the material left the store; older rows: the day they were written, 13.3), expects_recovery, expected_recovery_qty, challan_no (unique per organization when set), otp_challenges jsonb (challenge ids by role `incharge`/`issuer`/`receiver`, whom they went to, `verified` roles and `verified_at`), split_parent_id (the document the over-limit lines were split from), note (last send-back or rejection comment), recovery_closed_at / recovery_closed_by (the In-Charge closed the badge by hand), recovery_reminded_at (the daily reminder went out once) (4.4) · employee required unless office use; km_from not above km_to (4.2); challan_year (14.1): the year of the memo number, 0 on older papers; challan_no and challan_year are unique together |
| br_store_receiverparty | employee_id xor gang_id (check), party_id: the core party that stands for a BR employee as the receiver of a stock document, made on first use (4.2) |
| br_store_recoverylink | issue_id (BrIssueInfo), receipt_id (BrReceiptInfo, unique), qty: how much came back against the issue; made when a RECOVERED receipt posts (4.4) |
| br_store_auditsheet | office_id, pool_id (null: all), ref_no (series `br.audit`, unique per organization), team_bn, stage (`COUNTING`,`WAITING`,`SENT_BACK`,`POSTED`,`REJECTED`,`CANCELLED`,`REVERSED`), started_at, submitted_at, note, adjustment_id (the core adjustment posted on approval, unique) (4.7), released jsonb `[{type, id, number, item_code}]`: papers whose held stock the approval ended (13.7) |
| br_store_auditline | sheet_id, item_id, pool_id, grade_id (unique together), system_qty (frozen at the start), counted_qty (null: not counted), reason_bn (4.7) |
| br_store_brdamage | document_id (the core status change that blocked the stock, unique), writeoff_id (the core adjustment posted on approval), office_id, stage (`WAITING`,`SENT_BACK`,`WRITTEN_OFF`,`REJECTED`,`CANCELLED`,`REVERSED`), reason_bn, note (4.6). The items are the lines of the document (several since 13.7); photos are files of owner type `br_store.damage` with the document's id |
| br_store_pooltransfer | document_id (core POOL_MOVE document, unique), office_id, stage (`WAITING_INCHARGE`: waits for approval,`SENT_BACK`,`POSTED`,`REJECTED`,`CANCELLED`,`REVERSED`), challan_no (unique per organization when set), reason_bn, note (4.6) |
| br_store_brreqinfo | requisition_id (core requisition, unique), office_id, via (`APP`,`OFFICE`), requester_employee_id, gang_id, work_type_id, line_side, km_from, km_to, work_desc_bn, collector_id (who collects), forwarded_at, resend_key (the last corrected send, 9.3 review), client_key (one per press of Send, unique with created_by when set, 9.2) (4.5); split_from_id (the requisition whose lines above the limit still waited), ready_at, ready_by_id, ready_qty JSON (line no. to quantity, empty when nothing is ready), otp_challenges JSON (13.4) |
| br_store_brreqissue | issue_id (core requisition issue, unique), requisition_id, challan_no (unique per organization), ready_at, collected_at, otp_challenge, otp_for_id (4.5); confirmed_by_id, confirmed_at: whose code let it go (13.4); challan_year (14.1): the year of the memo number, 0 on older papers; challan_no and challan_year are unique together |
| br_store_brreturn | document_id (core return document, unique; null until it is posted), office_id, requisition_id + line_id or, for a direct stock out, issue_id + item_id (one source, check `br_return_one_source`, D-BR-054), qty (base unit), parts jsonb `[{pool, grade, qty}]` (where it goes back to), stage (`WAITING`,`SENT_BACK`,`POSTED`,`REJECTED`,`CANCELLED`; check: a posted one has a document), reason, note (the last answer), client_key (one per press of Send, unique with created_by when set): unused items that come back (4.5, 13.7). It took over the rows of `br_store_brreturnrequest`, which is gone |
| br_store_brformdraft | user_id, key (unique with user), data (jsonb, at most 64 KB): a person's unsent form kept on the server; never a document, holds no stock (D-BR-059) |
| br_store_brreceiptinfo | document_id (core stock document, unique), office_id, kind (`AGAINST_PR`,`PROJECT`,`CONTRACT`,`SECTION_REHAB`,`RECOVERED`,`DIRECT`), stage (`DRAFT`,`WAITING_INCHARGE`: waits for approval,`POSTED`,`REJECTED`,`CANCELLED`,`REVERSED`), source_batch_id, pr_ref, issue_id, received_on (the real date), late_reason (13.5), from_whom, voucher_no, note · a RECOVERED receipt must have an issue (check) (4.4) |
| br_store_reversalrequest | office_id, kind (`stock_in`,`direct_out`,`requisition_issue`,`return`,`damage`,`category_move`,`count`), paper_id, number (of the paper), transaction_id (core transaction that is undone), reversal: the opposite core transaction, null until approved, reason, stage (`WAITING`,`SENT_BACK`,`DONE`,`REJECTED`,`CANCELLED`), note, created_by, updated_by; one open request per transaction (`br_reversal_one_open`); index (office, stage) (13.1) |
| br_store_sourcebatch | office_id, kind (`PROJECT`,`CONTRACT`,`SECTION_REHAB`,`OTHER`), title_bn, reference_no, date, is_active (off: finished, not offered for a new receipt): where a lot came from; S A Return stock keeps its source (4.4) |

## br_transfer · br_purchase
| Table | Columns |
|---|---|
| br_transfer_transferrequest | no (`TRQ/…`, unique per org), office_id (the store that needs it), status (`OPEN`,`PARTLY_ORDERED`,`ORDERED`,`CLOSED`,`REJECTED`), reason, needed_by null, requisition_ref, note, passed_to_id null (the office it was sent on to), passed_by (names of the officers who sent it on) |
| br_transfer_transferrequestline | request_id, item, pool null, grade, qty_needed (>0), qty_ordered (>=0) |
| br_transfer_transferorderinfo | transfer_id (core `inventory_stocktransfer`, unique), request_id null, source_id, destination_id (two different offices), stage (`ORDERED`,`READY`,`WAITING_DISPATCH` (only before 13.6),`IN_TRANSIT`,`INSPECTION`,`RECEIVED`,`RETURNED`,`SHORTAGE`,`CLOSED`,`CANCELLED`), ordered_by, ordered_by_role, resolver_office_id (who orders between the two stores), officers_bn (all who sent it on or ordered it, printed), order_text_bn, carrier_id null (employee), prepared_by, otp_challenges, confirmed_by, confirmed_at (whose code let it go), inspection_required, order_no (14.1), gate_pass_no, challan_no, closed_by_paper, dispatched_at, received_at, note |
| br_transfer_transferorderline (13.6) | order_id, line_no (unique per order), request_line_id null, item, pool, grade, qty (>0), accepted_qty null (inspection), qty_received null, qty_damaged, qty_short, qty_returned, reason. Orders from before 13.6 have one line, copied by migration 0004 |
| br_transfer_transferinspection | order_id (unique), reported_by_id (the writer; cannot approve), team (uuid[] employees), status (`ASSIGNED`,`SUBMITTED`,`APPROVED`), result (`OK`,`PARTIAL`,`REJECTED`), report_bn, approved_by |
| br_purchase_purchaserequisition | no (`PR/…`, unique per org), office_id, status (`DRAFT`,`IN_APPROVAL`,`APPROVED_AWAITING_SUPPLY`,`PARTLY_RECEIVED`,`CLOSED`,`REJECTED`,`CANCELLED`), justification, est_total, closed_reason, closed_at (13.8: when all came, or it was refused, cancelled or stopped), note (approval via the core engine, type `br_pr`, keyed by the PR id) |
| br_purchase_prline | pr_id, line_no, item, pool, qty (>0), approved_qty null (>=0; the receipt ceiling), est_rate null, qty_received (>=0); unique (pr, item, pool) |
| br_purchase_receiptlink | pr_line_id, receipt_id (`br_store_brreceiptinfo`), qty (>0); unique (pr_line, receipt) |

## br_reports
| Table | Columns |
|---|---|
| br_reports_monthlyreturn | office_id, year, month (1–12), status (`DRAFT`,`CHECKED`,`SUBMITTED`,`LOCKED`,`NOT_SUBMITTED`,`REOPEN_REQUESTED`,`REOPENED`), due_on, drafted_at, checked_by/at, submitted_by/at, locked_at, was_late, sent_at, sent_to (jsonb: user, name, email), reminded_on, reopen_reason, reopen_count, memo_no (empty until submitted, 14.1); unique (org, office, year, month). The paper of an open month is built from the ledger on demand. Re-open runs in the core engine, type `br_return_reopen`, keyed by the return id |
| br_reports_returnversion | organization_id, monthly_return_id, number (1 for the first submit), checked_by/at, submitted_by/at, memo_no, was_late, sent_to (jsonb), event_id (the message that carried it), pdf_file, pdf_sha256, xlsx_file, xlsx_sha256 (keys of the file storage), stored_at (null until the files are made), reopened_by/at, reopen_reason · unique (monthly_return, number) (14.4). Migration `0006` gives returns submitted earlier their version |
| br_reports_paperprint | organization_id, paper_type (`direct_out`,`requisition_issue`,`transfer`,`receipt`), paper_id, kind (`challan`,`gate_pass`,`receipt`), key (random, unique; the QR code holds it), original_at/by null, copies · unique (organization, paper_type, paper_id, kind) (14.2) |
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

## Base tables

PostgreSQL 18. The source of truth is the Django models plus migrations; keep this file in line with them (AGENTS.md matrix).
Rows marked "built in" exist. The invariants below hold for every change.

### ERD (core of the model)
```mermaid
erDiagram
  ORGANIZATION ||--o{ ORG_UNIT : has
  ORGANIZATION ||--o{ MEMBERSHIP : has
  USER ||--o{ MEMBERSHIP : belongs
  USER ||--o{ ROLE_ASSIGNMENT : holds
  ROLE ||--o{ ROLE_ASSIGNMENT : granted_as
  ROLE ||--o{ ROLE_PERMISSION : has
  ROLE_ASSIGNMENT ||--o{ ASSIGNMENT_WAREHOUSE : scoped_to
  ORGANIZATION ||--o{ WAREHOUSE : owns
  WAREHOUSE ||--o{ LOCATION : contains
  LOCATION ||--o{ LOCATION : parent_of
  CATEGORY ||--o{ ITEM : classifies
  ITEM_TYPE ||--o{ ITEM : templates
  ITEM ||--o{ INVENTORY_LOT : has
  ITEM ||--o{ INVENTORY_UNIT : has
  INVENTORY_UNIT ||--o{ INVENTORY_UNIT : contains
  INVENTORY_UNIT ||--o{ INVENTORY_IDENTIFIER : identified_by
  INVENTORY_TRANSACTION ||--|{ TRANSACTION_LINE : has
  TRANSACTION_LINE ||--|{ INVENTORY_MOVEMENT : produces
  INVENTORY_MOVEMENT }o--|| INVENTORY_BALANCE : updates
  INVENTORY_BALANCE }o--|| ITEM : of
  INVENTORY_BALANCE }o--|| LOCATION : at
  INVENTORY_RESERVATION }o--|| INVENTORY_BALANCE : holds
  REQUISITION ||--|{ REQUISITION_LINE : has
  REQUISITION ||--o| APPROVAL_INSTANCE : approved_by
  STOCK_TRANSFER ||--|{ STOCK_TRANSFER_LINE : has
  PURCHASE_ORDER ||--o{ GOODS_RECEIPT : received_by
```

### Seed / fixture data
Command: `python manage.py seed_demo` (`--reset` locally only). It creates the organizations, users and records listed in
`docs/MANUALS.md`. Code-defined catalogues (permissions, statuses, event types, setting definitions) are synced by
idempotent seeders, not fixtures with fixed UUIDs.

### 0. Built in 0.2 (`core/common`)
Abstract bases (no tables) every module inherits: `BaseModel` (`id` UUID `db_default uuidv7()`, `created_at`/`updated_at` `db_default now()`, `created_by`/`updated_by` FK to `accounts.User`, PROTECT, `related_name='+'`), `OrgOwnedModel` (`organization_id` UUID indexed, FK from 1.1), `SoftDeleteModel` (`is_active`, `deactivated_at`, `deactivated_by` FK), `VersionedModel` (`version`, ETag/If-Match). One concrete table: `common_idempotencykey` (see Platform tables). Tests use a throwaway `commontests_widget` table that exists only in the test database.

### 1. Conventions

| Item | Rule |
|---|---|
| Primary key | `id UUID DEFAULT uuidv7()` (time-ordered). Never expose sequential integers. |
| Business IDs | Separate columns: `code`, `sku`, `oid`, `number`. Unique per organization. From `number_series`. |
| Organization | `organization_id UUID NOT NULL` on every business table; first column of most composite indexes. |
| Timestamps | `created_at`, `updated_at TIMESTAMPTZ` (UTC); `created_by`, `updated_by` → users. |
| Soft delete | Master data: `is_active` + `deactivated_at/by`. No soft delete on ledger. Never hard-delete users. |
| Quantities | `NUMERIC(18,6)`. Money/cost: `NUMERIC(20,6)`. Percent: `NUMERIC(9,4)`. |
| Names | `name_en VARCHAR NOT NULL`, `name_bn VARCHAR NULL` on user-facing masters. |
| Enums | `VARCHAR` + CHECK (Django `TextChoices`), not Postgres enum types (easier migrations). |
| JSON | `JSONB` only for: custom field values, settings values, report filters, event payloads, raw hardware payload. Never for data that must be queried relationally. |
| Optimistic lock | `version INTEGER` on editable documents (requisition, PO, transfer, audit); API requires `If-Match`. |
| Table names | `<app>_<model>` Django default (e.g. `inventory_inventorymovement`); names below are logical. |

### 2. Platform tables

| Table | Key columns / notes | Phase |
|---|---|---|
| organizations (**built in 1.1**, table `organizations_organization`) | code, name_en/bn, legal_name, logo, brand_color, default_language, timezone, fiscal_year_start_month (7), base_currency (BDT), valuation_method (locked after the first posting, trigger `inventory_valuation_method_guard`), industry_profile, is_active. UNIQUE(code); CHECK start month 1–12. `logo_path` is empty or the id of an image attachment of the organization (2.4; no migration, the column is the same). | 1.1 |
| org_units (**built in 1.1**) | org, parent_id (tree), code, name, type (HQ/DIVISION/DEPARTMENT/ZONE/WORKSHOP/DEPOT/OFFICE), head_user_id | 1.1 |
| cost_centres (**built in 1.1**) | org, code, name, org_unit_id | 1.1 |
| fiscal_years (**built in 1.1**) | org, code ("2026-27"), start_date, end_date, is_closed | 1.1 |
| users (**built in 0.3**, table `accounts_user`) | id UUIDv7, external_id UNIQUE (varchar 64; a new uuid; the old name was changed by `accounts.0003`), username UNIQUE, email, display_name, is_active, is_super_admin, last_login_at, created_at/updated_at, created_by/updated_by (self FK, PROTECT). No password column (see `br_login_loginaccount`). `deactivated_at` is not stored: users are deactivated with `is_active`; the audit log (2.1) records when. | 0.3/1.2 |
| user_profiles (**built in 1.2**) | user (1:1, CASCADE), designation, phone, photo_path (plain path until the files app, 2.1), org_unit_id. The employee link lives on `employees.user_id` (a user may be an employee of several organizations), so the profile has no `employee_id`. | 1.2 |
| employees (**built in 1.2**) | org, employee_no, name_en/bn, designation, org_unit (PROTECT), phone, email, user_id NULL (FK PROTECT), is_active + soft-delete columns. UNIQUE(org, employee_no); UNIQUE(org, user) where user is not null. `external_ref` comes with the HR sync (13.2). | 1.2 |
| organization_memberships (**built in 1.1**) | user, org, is_default, joined_at, is_active. UNIQUE(user, org); **partial unique index** one `is_default` per user | 1.1 |
| user_preferences (**built in 1.2**) | user (1:1, CASCADE), language (en/bn), theme (classic/light/dark/green), primary/background/text colour (hex or empty), density, dashboard_layout_id, saved_filters JSONB. The web uses language and density only (D-BR-144, CO-264). Defaults are returned when no row exists; the row is created by the first PATCH. | 1.2 |
| permissions (**built in 1.3**, table `rbac_permission`) | code UNIQUE (e.g. `inventory.stock_in.post`), module, name_en/bn, description, alias (concept name), is_sensitive, is_active. Rows mirror the code registry (`sync_permissions`); removed codes are deactivated, never deleted. | 1.3 |
| roles (**built in 1.3**, `rbac_role`) | org, code, name_en/bn, description, is_system, is_customized (permissions edited by an admin: the seeder stops topping it up), is_active, default_scope_type (NONE/ORGANIZATION/ORG_UNIT/WAREHOUSES), default_org_unit_id NULL (an ORG_UNIT role without a unit takes it per assignment). UNIQUE(org, code). | 1.3 |
| role_permissions (**built in 1.3**, `rbac_rolepermission`) | role, permission. UNIQUE | 1.3 |
| roles (scope) | merged into `roles` above | 1.3 |
| role_warehouse_scopes (**built in 4.2**, `rbac_rolewarehousescope`) | role (CASCADE), warehouse (PROTECT, real FK to `warehouses_warehouse`). UNIQUE(role, warehouse) — the role's default warehouse list (CONCEPT §13), used when `default_scope_type` is WAREHOUSES. No organization column: reached through its role, like `rbac_rolepermission` | 4.2 |
| role_assignments (**built in 1.3**, `rbac_roleassignment`) | org, user, role, scope_mode (INHERIT/ORGANIZATION/ORG_UNIT/WAREHOUSES), org_unit_id NULL, valid_from/valid_to (inclusive dates), granted_by, reason, is_active (False = revoked), revoked_at/by. CHECK ORG_UNIT needs a unit; CHECK valid_to ≥ valid_from. Index (org, user, is_active). Revoked, never deleted. UNIQUE (org, user, role, scope_mode, org_unit, valid_from, valid_to) where `is_active` (NULLs equal; migration `rbac.0002`). | 1.3 |
| role_assignment_warehouses (**built in 4.2**, `rbac_roleassignmentwarehouse`) | assignment (CASCADE), warehouse (PROTECT). UNIQUE(assignment, warehouse) — the list of an assignment with scope_mode WAREHOUSES, replaced as a whole when it changes (the audit entry keeps the earlier list as codes). CR-104: `excluded` (bool); with scope_mode ORG_UNIT the rows are warehouses added to the unit, or left out of it | 4.2, CR-104 |
| audit_logs (**built in 2.1**, table `audit_auditlog`) | org NULL, org_unit_id NULL (unit of the object when written; unit-scoped reads), actor_id NULL, actor_type (USER/SYSTEM/API_CLIENT), action, object_type, object_id, object_repr, changes JSONB (before/after, secrets masked), ip, user_agent, request_id, at. **Append-only trigger.** `org` and `actor` have no DB constraint (the rows can never be updated to follow them). Indexes (org, object_type, object_id, at), (org, id), (actor, at). | 2.1 |
| login_events (**built in 2.1**, `audit_loginevent`) | user NULL (PROTECT), username_attempted, event_type (LOGIN/LOGIN_ERROR/LOGOUT/…), event_id UNIQUE, session_key (names of `audit.0004`), ip, user_agent, browser, os, device, geo_country/city NULL, at. Belongs to a person, so no `organization_id`: read through memberships. Index (user, at). | 2.1 |
| api_sessions (**built in 2.1**, `audit_apisession`) | user (PROTECT), session_key UNIQUE (the id of the `br_login` session), started_at, last_seen_at (written at most once a minute), ip, user_agent, ended_at, end_reason (LOGOUT/FORCED/EXPIRED). No `organization_id`, as above. Index (user, last_seen_at). | 2.1 |
| attachments (**built in 2.1**, `files_attachment`) | org, owner_type, owner_id, file UNIQUE (storage key), original_name, content_type (sniffed), size, sha256, uploaded_by (PROTECT), is_active + soft-delete columns. Index (org, owner_type, owner_id). | 2.1 |
| setting_definitions | **No table** (D-040): definitions are code, in each app's `settings_defs.py`. | 2.2 |
| setting_values (**built in 2.2**, `settings_registry_settingvalue`) | key, level (SYSTEM/ORGANIZATION/WAREHOUSE/ITEM), org NULL (PROTECT), warehouse_id NULL and item_id NULL (plain ids on purpose: `core` never depends on an app migration, D-050), value JSONB, secret_value (Fernet ciphertext, only for secret definitions). UNIQUE(key, level, org, warehouse_id, item_id) NULLS NOT DISTINCT; CHECK the target columns match the level. | 2.2 |
| setting_changes (**built in 11.3**, `settings_registry_settingchange`) | key, level, org NULL, warehouse_id NULL, old_value JSONB, new_value JSONB (null = back to the inherited value), reason, created_by, created_at. Append only; a secret is written as `***`. Index (key, org, warehouse_id, created_at) | 11.3 |
| feature_flags (**built in 2.2**, `settings_registry_featureflag`) | key, org NULL (NULL = system-wide), enabled, rollout_note. UNIQUE(key, org) NULLS NOT DISTINCT | 2.2 |
| number_series (**built in 2.2**, `settings_registry_numberseries`) | org, doc_type, fiscal_year_id (PROTECT), prefix, pattern (padding is part of it: `{SEQ:6}`), next_value; CR-106: reset (FISCAL_YEAR/MONTH/NEVER), digits (latin/bangla, display only), period (fiscal year code, `YYYY-MM` or `ALL`), warehouse NULL (a counter per warehouse when the pattern holds `{WH}`). UNIQUE(org, doc_type, period, warehouse) NULLS NOT DISTINCT; CHECK next_value ≥ 1. prefix, pattern, reset and digits are equal on every row of a document type | 2.2, CR-106 |
| terminology_overrides (**built in 2.2**, `settings_registry_terminologyoverride`) | org, key, text_en, text_bn, is_active + soft-delete columns. UNIQUE(org, key) | 2.2 |
| email_configurations (**built in 2.3**, `notifications_emailconfiguration`) | org UNIQUE, host, port, security (TLS/SSL/NONE), username, password (Fernet ciphertext), from_email, from_name, reply_to, admin_bcc, timeout, is_active, last_test_at/status. No row or inactive = the environment's SMTP settings. | 2.3 |
| event_types | **No table** (D-041): event types are code, in each app's `events.py`. | 2.3 |
| notification_rules (**built in 2.3**, `notifications_notificationrule`) | org, event_type, name, channels JSONB (IN_APP/EMAIL), recipients JSONB (event_user / roles / warehouse_roles / users / emails), throttle_minutes, is_active + soft-delete columns. Index (org, event_type). | 2.3 |
| notification_templates (**built in 2.3**, `notifications_notificationtemplate`) | org, event_type, channel, language (en/bn), subject, body (Django template, sandboxed), is_active + soft-delete columns. UNIQUE(org, event_type, channel, language). Default wording lives in code. | 2.3 |
| notifications (**built in 2.3**, `notifications_notification`) | org, user (PROTECT), rule NULL, event_type, event_id, title, body, link, read_at. UNIQUE(event_id, user). Index (org, user, created_at), partial index on unread. | 2.3 |
| notification_deliveries (**built in 2.3**, `notifications_notificationdelivery`) | org, rule NULL, event_type, event_id, channel, recipient, subject, body_text, body_html, status (QUEUED/SENT/FAILED/SKIPPED), attempts, provider_message_id, error, sent_at. UNIQUE(event_id, channel, recipient). | 2.3 |
| idempotency_keys (**built in 0.2**, table `common_idempotencykey`) | id UUIDv7, owner (user id, `anonymous` until 0.3), key, method, path, request_hash (sha256 of method+path+body), response_status NULL while processing, response_body JSONB, created_at, expires_at (TTL 7 d). UNIQUE(owner, key); index on expires_at. The active organization (`X-Organization-Id`) is part of the request hash since 1.1, so the same key for another organization is a 409 conflict; the unique key stays (owner, key) because the owner is a single user. | 0.2 |

### 3. Master data and warehouse tables

| Table | Key columns / notes | Phase |
|---|---|---|
| units_of_measure (**built in 3.1**, `masterdata_uom`) | org, code, name_en/bn, symbol, uom_class (COUNT/WEIGHT/LENGTH/VOLUME/AREA/TIME/OTHER), decimals_allowed, display_format (`decimal` default, or `ft-in` for a length unit counted in feet, CR-103), soft-delete columns. UNIQUE(org, code) | 3.1 |
| uom_conversions (**built in 3.1**, `masterdata_uomconversion`) | org, from_uom, to_uom (PROTECT), factor NUMERIC(24,12), item NULL (FK to items, PROTECT, since 3.2; an item-specific rule overrides the generic one), soft-delete columns. UNIQUE(org, from, to, item) NULLS NOT DISTINCT; CHECK factor > 0; CHECK from <> to | 3.1/3.2 |
| categories (**built in 3.1**, `masterdata_category`) | org, parent_id (PROTECT), code, name_en/bn, sku_prefix (3.2), path (materialized: `/<id>/<id>/`, depth = number of ids; max depth is the setting `masterdata.category_max_depth`), soft-delete columns. UNIQUE(org, code); INDEX(org, path) | 3.1 |
| item_types (**built in 3.1**, `masterdata_itemtype`) | org, code, name_en/bn, default_tracking_mode (BULK/LOT/SERIALIZED), default_uom (NULL), default_category (NULL; added in 3.1, D-044), is_returnable_default, custody_days (NULL: the setting; 9.6), sku_prefix (3.2), soft-delete columns. UNIQUE(org, code). Identification policy refs come with 7.3 | 3.1 |
| brands / manufacturers (**built in 3.1**, `masterdata_brand`, `masterdata_manufacturer`) | org, code, name_en/bn, country, soft-delete columns. UNIQUE(org, code) in each | 3.1 |
| items (**built in 3.2**, `masterdata_item`) | org, code (= the SKU; UNIQUE per org), name_en/bn, description, category, item_type, brand NULL, manufacturer NULL, base_uom, purchase_uom, issue_uom (all PROTECT), tracking_mode BULK/LOT/SERIALIZED, is_returnable, shelf_life_days NULL (CHECK > 0), standard_cost NUMERIC(20,6) NULL (CHECK >= 0), legacy_code NULL (UNIQUE per org when set), hs_code, has_movements (set by the posting service, 5.2), soft-delete columns. **Trigger `masterdata_item_lock_identity`:** once `has_movements` is true, `tracking_mode`, `base_uom_id` and `has_movements` itself cannot change (`restrict_violation`). GIN trigram indexes on `UPPER(name_en)`, `UPPER(name_bn)`, `UPPER(code)`, `UPPER(legacy_code)` (extension `pg_trgm`, migration `masterdata.0002`); INDEX(org, category), INDEX(org, item_type) | 3.2 |
| sku_counters (**built in 3.2**, `masterdata_skucounter`) | org, prefix, next_value. UNIQUE(org, prefix). A SKU number is taken with a row lock inside the item's transaction, so numbers are gap-free and never reset | 3.2 |
| custom_field_definitions (**built in 3.2**, `masterdata_customfielddefinition`) | org, entity (ITEM/ITEM_TYPE/SUPPLIER/WAREHOUSE/LOT/UNIT), item_type NULL, code, label_en/bn, data_type (TEXT/NUMBER/DATE/BOOL/CHOICE/MULTI/REF), choices JSONB, ref_entity, is_required, is_unique, is_searchable, sort_order, soft-delete columns. UNIQUE(org, entity, code) | 3.2 |
| custom_field_values (**built in 3.2**, `masterdata_customfieldvalue`) | org, definition (PROTECT), entity_id UUID (no FK: it points at whichever table the definition's entity names), value JSONB, value_text. UNIQUE(definition, entity_id); INDEX(org, entity_id); GIN trigram index on `UPPER(value_text)` | 3.2 |
| suppliers (**built in 3.3**, `masterdata_supplier`) | org, code, name_en/bn, contact_person, phone, mobile, email, address, tin, bin_no, rating SMALLINT NULL (CHECK 1–5; a manual mark until supplier evaluation, `FUTURE(10.x)`), soft-delete columns. No bank account columns by design. UNIQUE(org, code); INDEX(org, is_active). Custom field values: `custom_field_values` with entity SUPPLIER | 3.3 |
| parties (**built in 3.3**, `masterdata_party`) | org, party_type (USER/EMPLOYEE/DEPARTMENT/OFFICE/EXTERNAL_PERSON/CONTRACTOR/ORGANIZATION/CUSTOMER/OTHER), user NULL, employee NULL, org_unit NULL (three real FKs, PROTECT, instead of one untyped `ref_id`; D-046), name_en/bn, phone, email, address, notes, soft-delete columns. A linked party stores no name or contact: they are read from the linked record. UNIQUE(org, user), UNIQUE(org, employee), UNIQUE(org, org_unit) where set; CHECK `party_link_fits_type` (USER has a user, EMPLOYEE an employee, DEPARTMENT/OFFICE may have a unit, the rest none); CHECK `party_unlinked_has_name`; INDEX(org, party_type). Receivers / customers | 3.3 |
| warehouses (**built in 4.1**, `warehouses_warehouse`) | org, code, name_en/bn, warehouse_type (CENTRAL/REGIONAL/DEPOT/WARD/SITE/VIRTUAL_TRANSIT/QUARANTINE), status (ACTIVE/INACTIVE/MAINTENANCE/BLOCKED), org_unit NULL (PROTECT; decides who reaches it through an ORG_UNIT scope), address, latitude / longitude NUMERIC(9,6) NULL, soft-delete columns. UNIQUE(org, code); CHECK `warehouse_active_matches_status` (`is_active` is false exactly when status is INACTIVE); CHECK latitude ±90, longitude ±180; INDEX(org, org_unit). No `allow_negative_stock` column: the warehouse-level setting is the one source (D-050). | 4.1 |
| location_levels (**built in 4.1**, `warehouses_locationlevel`) | org, warehouse NULL (PROTECT; NULL = the organization's default set, a warehouse with rows of its own uses only those), depth 1–10, name_en/bn (Zone / Aisle / Rack / Shelf / Bin by default). UNIQUE(org, warehouse, depth) NULLS NOT DISTINCT; CHECK depth 1–10. Configuration, so a dropped level is deleted (audited). | 4.1 |
| locations (**built in 4.1**, `warehouses_location`) | org, warehouse (PROTECT), parent NULL (PROTECT), path (materialized `/<id>/<id>/`, depth = number of ids; the level is the depth, named by `location_levels`; `varchar(400)` since the phase 4 review: 1 + 37 characters a level, 371 at the deepest allowed level 10), code (one segment, up to 20, no `-`), full_code (the path of segments, e.g. `A-03-R2-S4`, up to 255), name_en/bn, status (ACTIVE/INACTIVE/MAINTENANCE/BLOCKED), system_type (RECEIVING/DISPATCH/IN_TRANSIT/QUARANTINE or empty), is_virtual, is_pickable, is_receivable (hints, not posting rules), capacity_qty + capacity_uom (masterdata UOM, PROTECT), capacity_weight (kg), capacity_volume (m³), soft-delete columns. UNIQUE(warehouse, full_code); UNIQUE(warehouse, system_type) where system_type is not empty; CHECK `location_active_matches_status`; CHECK capacities not negative; CHECK a quantity capacity has its unit; INDEX(warehouse, path) with `varchar_pattern_ops`, so a subtree (`path LIKE '/a/b/%'`) uses it (migration `warehouses.0003`). A location has no barcode column: its barcode is an inventory identifier (7.1). | 4.1 |
| item_warehouse_policies (**built in 4.2**, `warehouses_itemwarehousepolicy`) | org, item (PROTECT), warehouse (PROTECT), is_allowed (default true), min_qty, max_qty, reorder_point, reorder_qty NUMERIC(18,6) NULL (item's base unit), lead_time_days smallint NULL, default_location NULL (PROTECT; same warehouse, checked by the service), abc_class (A/B/C or empty). UNIQUE(warehouse, item); CHECK quantities not negative; CHECK max_qty >= min_qty when both set; INDEX(org, item). Configuration: a row is deleted to go back to the default (audited). `FUTURE(6.7)` reads the levels | 4.2 / 6.7 |
| item_type_warehouse_rules (**built in 4.2**, `warehouses_itemtypewarehouserule`) | org, item_type (PROTECT), warehouse (PROTECT), is_allowed. UNIQUE(warehouse, item_type). The item's own policy wins over this rule | 4.2 |

### 4. Inventory tables

| Table | Key columns / notes | Phase |
|---|---|---|
| inventory_statuses (**built in 5.1**, `inventory_inventorystatus`) | org, code (the eight system statuses AVAILABLE, IN_TRANSIT, DAMAGED, QUARANTINED, LOST, EXPIRED, RETURNED, DISPOSED, and any an organization adds; "reserved" is a column of the balance, not a status), name_en/bn, counts_as_stock, available_for_issue, is_system, soft-delete columns. UNIQUE(org, code); CHECK `inventory_status_issuable_counts` (issuable implies counts as stock). Made per organization by `ensure_defaults`. **CR-102:** the ninth and tenth system status QUALITY_INSPECTION is added, and `stock_state` (UNRESTRICTED, QUALITY_INSPECTION, BLOCKED, RETURNS, IN_TRANSFER, or empty when the status is not stock) says which of the six stock states a status counts in; `save()` fills it from the flags. CHECKs `inventory_status_state_iff_stock`, `inventory_status_issuable_unrestricted`; migrations `0021`-`0023`. No balance column was added: the six quantities are computed | 5.1 |
| adjustment_reasons (**built in 5.1**, `inventory_adjustmentreason`) | org, code, name_en/bn, direction (INCREASE/DECREASE/EITHER), is_system, soft-delete columns. UNIQUE(org, code). The configurable reason-code list (COUNT_CORRECTION, FOUND, DAMAGE, THEFT, EXPIRY, DATA_ENTRY_ERROR, OTHER by default) | 5.1 |
| inventory_transactions (**built in 5.1**, `inventory_inventorytransaction`) | org, number, txn_type (OPENING/RECEIPT/ISSUE/TRANSFER_DISPATCH/TRANSFER_RECEIVE/RETURN/ADJUSTMENT/AUDIT_ADJUSTMENT/STATUS_CHANGE/DISPOSAL/REVERSAL), state (DRAFT/POSTED/REVERSED/CANCELLED), source_doc_type + source_doc_id (no FK), warehouse, counterparty (party, NULL), reason_code (an `AdjustmentReason.code` as text), remarks, total_value NUMERIC(20,6), posted_at (when entered), real_date (when it happened), counts_on (the day it counts on, 13.5; rows from before have the day of entry in both), posted_by, reverses NULL, reversed_by NULL (self FKs, PROTECT), idempotency_key. UNIQUE(org, number); one reversal per original (partial UNIQUE on `reverses`); CHECK posted/reversed have `posted_at`; CHECK `state = REVERSED` iff `reversed_by` set; CHECK `txn_type = REVERSAL` iff `reverses` set; CHECK not its own reversal. INDEX(org, warehouse, state, posted_at), (org, source_doc_type, source_doc_id), (org, idempotency_key) where set. the link must be that transaction's own posted REVERSAL (0008, 0009). **Trigger `inventory_transaction_guard`:** a DRAFT becomes POSTED or CANCELLED and may be deleted; a POSTED row changes only to REVERSED with `reversed_by_id` (every other column equal); REVERSED and CANCELLED never change; nothing but a DRAFT is deleted | 5.1 |
| inventory_transaction_lines (**built in 5.1**, `inventory_transactionline`) | org, txn (PROTECT), line_no, item, lot_id NULL, unit_id NULL (foreign keys from 5.4), cascaded (moved because it is inside another unit), from_location NULL, to_location NULL, from_status NULL, to_status NULL, qty (as entered) + uom, base_qty (the item's base unit), unit_cost NULL, remarks. UNIQUE(txn, line_no); CHECK qty > 0, base_qty > 0, unit_cost >= 0. **Trigger `inventory_line_guard`:** no insert, update or delete once the transaction is not a DRAFT | 5.1 |
| inventory_movements (**built in 5.1**, `inventory_inventorymovement`) | org, txn, line, item, warehouse, location, lot_id NULL, unit_id NULL, status, qty_delta (signed, base unit), value_delta (signed money), valuation (pool, 5.3), unit_cost NULL, balance_after, posted_at, counts_on (13.5: balances of a day, reports and limits), posted_by. CHECK qty_delta <> 0. INDEX(org, item, warehouse, posted_at), (warehouse, item, counts_on), BRIN(posted_at). **Trigger `prevent_mutation()` (shared with the audit log): no UPDATE, no DELETE, ever**; the ORM refuses too (`LedgerImmutableError`) | 5.1 |
| inventory_balances (**built in 5.1**, `inventory_inventorybalance`) | org, warehouse, location, item, lot_id NULL, unit_id NULL, status, on_hand, reserved NUMERIC(18,6), value NUMERIC(20,6) (sum of the movements' value_delta, not a price; D-057), allow_negative (set at posting from `inventory.allow_negative_stock`; never for serialized items; stays set while the row is below zero), last_movement_at, version. UNIQUE NULLS NOT DISTINCT (org, warehouse, location, item, lot_id, unit_id, status). CHECK reserved >= 0; CHECK on_hand >= 0 OR allow_negative; CHECK reserved <= on_hand OR (allow_negative AND reserved = 0); CHECK unit_id IS NULL OR NOT allow_negative. INDEX(org, warehouse, item) and the same where on_hand > 0 | 5.1 |
| item_valuations (**built in 5.3**, `inventory_itemvaluation`) | org, item, warehouse NULL (NULL: one pool for the organization), lot_id NULL, unit_id NULL (SPECIFIC only), method, qty NUMERIC(18,6), value NUMERIC(20,6), avg_cost NULL (last known), version. UNIQUE NULLS NOT DISTINCT (org, item, warehouse, lot_id, unit_id). CHECK value >= 0; CHECK qty > 0 OR value = 0 | 5.3 |
| cost_layers (**built in 5.3**, `inventory_costlayer`) | org, valuation (FK), source_txn, received_at (FIFO order; kept across transfers), qty, value, remaining_qty, remaining_value. CHECK 0 <= remaining <= original for both; CHECK empty layer has no value. Partial INDEX(valuation, received_at, id) where remaining_qty > 0 | 5.3 |
| cost_layer_consumptions (**built in 5.3**, `inventory_costlayerconsumption`) | org, txn, layer, qty, value. Append-only (`prevent_mutation()`), used to restore layers on reversal | 5.3 |
| inventory_lots (**built in 5.4**, `inventory_inventorylot`) | org, item, lot_no, mfg_date, expiry_date, supplier NULL, received_txn NULL (first arrival), attributes JSONB. UNIQUE(org, item, lot_no); CHECK expiry >= mfg | 5.4 |
| inventory_units (**built in 5.4**, `inventory_inventoryunit`) | org, item, lot NULL, oid, serial_no, parent_unit_id NULL, status, current_warehouse, current_location NULL (official; NULL = out of stock), last_detected_location/at/source/confidence (hardware only), custodian_party NULL, acquired_cost. UNIQUE(org, oid); UNIQUE(org, item, serial_no) where not blank; CHECK parent <> self | 5.4 |
| inventory_identifiers (**built in 5.4**, `inventory_inventoryidentifier`) | org, target_type (ITEM/LOT/UNIT/LOCATION), target_id, technology (BARCODE/QR/RFID/BLUETOOTH/OTHER), value, symbology, is_primary, is_internal, is_active. UNIQUE(org, technology, value) WHERE is_active; one active primary per target | 5.4 |
| inventory_reservations (**built in 6.5**, `inventory_stockreservation`) | org, warehouse, location, item, lot NULL, unit NULL, status, qty, used (base unit), state (ACTIVE/CONSUMED/RELEASED/EXPIRED), source_doc_type ("" = by hand) / source_doc_id, expires_at NULL, remarks. CHECK qty > 0, 0 <= used <= qty. `inventory_balances.reserved` is the held part, written only by the posting module. INDEX `inventory_resv_source_idx`, `inventory_resv_expiry_idx` | 6.5 |
| stock_documents (**built in 6.2**, `inventory_stockdocument`) | org, kind (STOCK_IN/STOCK_OUT), state (DRAFT/POSTED/CANCELLED), warehouse, supplier NULL, counterparty NULL, reference_no, purpose, remarks, number (copied at posting), transaction (one-to-one, PROTECT), version. CHECK `state = POSTED` iff `transaction` set. INDEX(org, kind, warehouse, state) | 6.2 |
| stock_document_kinds (**6.3**, migration `inventory.0011`) | `kind` also RETURN / ADJUSTMENT / STATUS_CHANGE; document `reason_code`; line `direction` (IN/OUT/MOVE) and `to_status` NULL | 6.3 |
| stock_pools, stock_grades, item_pools (**CR-101**, `inventory.0017`–`0020`) | pool: org, code, name_en/bn, color, sort, is_active, is_default; grade: the same with value_factor instead of color; item_pools: item, pool. UNIQUE(org, code); one default per org, always active. `pool_id`, `grade_id` NOT NULL on movements, balances (part of the unique key and lock order), transaction, document and transfer lines and reservations; `to_pool_id`, `to_grade_id` NULL on transaction and document lines | CR-101 |
| stock_document_lines (**built in 6.2**, `inventory_stockdocumentline`) | org, document (CASCADE: lines of a draft are replaced on change), line_no, item, qty + uom as entered, location NULL, status NULL, lot NULL or lot_no + mfg/expiry, unit NULL, serial_no, unit_cost NULL, remarks. UNIQUE(document, line_no); CHECK qty > 0, unit_cost >= 0 | 6.2 |
| stock_transfers (**built in 6.5**, `inventory_stocktransfer`) | org, number (`TRF-`), state (DRAFT/APPROVED/DISPATCHED/PARTIALLY_RECEIVED/RECEIVED/CLOSED/CANCELLED), source_warehouse, destination_warehouse, reference_no, remarks, approved_by/at, dispatched_at, version. UNIQUE(org, number); CHECK source <> destination. Carrier and vehicle come with the gate pass (12.5) | 6.5 |
| stock_transfer_lines (**built in 6.5**) | org, transfer (CASCADE: draft lines are replaced), line_no, item, qty + uom as entered, base_qty, from_location, lot NULL, unit NULL, reservation NULL, remarks. UNIQUE(transfer, line_no); CHECK quantities > 0 | 6.5 |
| stock_transfer_events (**built in 6.5**) | org, transfer, line, kind (DISPATCH/RECEIVE/RETURN/WRITE_OFF), qty (base), transaction. A line's quantities are the sum over events whose transaction is POSTED | 6.5 |
| inventory_in_transit (**6.5**: a selector, `selectors.in_transit`, no table) | transfer line, qty_dispatched − qty_received − qty_written_off | 6.5 |
| reorder_events (**built in 6.7**, `inventory_reorderevent`) | org, item, warehouse, available_at_trigger, reorder_point, reorder_qty NULL, state (OPEN/ACKNOWLEDGED/RESOLVED), acknowledged_at/by, resolved_at, resolved_by_transaction NULL. Partial UNIQUE (org, item, warehouse) WHERE state <> RESOLVED (D-067). INDEX(org, warehouse, state) | 6.7 |

**Tables of removed parts (11.2):** nothing writes to the `identification_*` and `analytics_*` tables or the three custody tables any more. They stay because migrations are never deleted.

**Labels (built in 7.1, app `identification`, migrations `identification.0001`–`0002`):** `identification_labeltemplate` (org, code UNIQUE per org, name_en/bn, layout SINGLE|SHEET, width_mm, height_mm, columns, rows, symbology, language, fields JSON, is_active, version; CHECK sizes > 0), `identification_labelprintjob` (org, template, format, targets JSON, copies, label_count, created_by; rows only added). 0002 gives existing organizations the three standard templates.

**Scanning (built in 7.2, `inventory.0014`):** `inventory_stockdocumentline` and `inventory_stocktransferline` gain `identification_method` (MANUAL, SCAN, CAMERA; default MANUAL) and `scanned_values` (JSON list).

**Identification policies (built in 7.3, `identification.0003`):** `identification_identificationpolicy`: `organization_id`, `technology` (BARCODE, QR), `level` (ORGANIZATION, WAREHOUSE, ITEM_TYPE, ITEM), `target_id` (NULL only for ORGANIZATION), `value` (DISABLED, OPTIONAL, REQUIRED). Unique `(organization, technology, level, target_id)`, NULLs not distinct; CHECK ties `target_id` to the level.

**Mass scan sessions (built in 7.4, `identification.0004`):** `identification_scansession` (`number` from the series `identification.scansession` `SCN-…`, `direction` IN/OUT, `state` OPEN/POSTED/DISCARDED, warehouse, supplier, counterparty, `expires_at`, `document_id`, `document_number`; unique `(organization, number)`) and `identification_scanline` (`row_no`, `value`, `method`, `scanned_values`, `result` VALID/ALREADY_ISSUED/NOT_FOUND/OUT_OF_SCOPE, `reason`, `note`, item, unit, location, `lot_no`, `serial_no`, `qty`, `unit_cost`; unique `(session, row_no)` and `(session, unit)`).

### 5. Workflow, procurement, outbound, operations

| Table | Phase |
|---|---|
| (**built in 9.1**) workflow_approvalworkflow (org, document_type, priority, conditions JSONB, is_active, version), workflow_approvalstep (unique workflow+order; mode, min_approvals ≥ 1, org_unit_head, permission_holders), workflow_approvalsteprole / …stepuser (unique per step), workflow_approvalinstance (document_type+id+version, warehouse, requester, authors[], steps JSONB snapshot, current_step, waiting_on[] with GIN index, status; unique one PENDING per document), workflow_approvalaction (APPROVE/REJECT/RETURN/DELEGATE, comment; unique one APPROVE per instance, step and person) | 9.1. CR-105: resolver, min_amount, min_qty_factor, optional (first step only) |
| (**11.3**) workflow_approvalinstance.rules | JSONB: the settings the paper started with; a later change does not touch it | 11.3 |
| (**built in 9.3**) workflow_requisition (org, number unique, warehouse, requester, employee, org_unit, state, priority, required_by, version), workflow_requisitionline (qty in uom; base_qty, approved_/issued_/returned_base_qty, last_issued_at, entitlement JSONB; CHECK qty > 0, 0 ≤ approved ≤ asked, 0 ≤ issued ≤ approved, 0 ≤ returned ≤ issued), workflow_entitlementrule (who_type + role/designation/org_unit/employee, item XOR category, qty ≥ 0, period, mode, extra_role required for EXTRA_APPROVAL, is_active); workflow_approvalinstance.org_unit | 9.3 |
| (**built in 9.4**) workflow_requisition + slot_id, reminded_at, expires_at, code_digest (hash of the handover code), code_expires_at, code_attempts; workflow_collectionslot (org, warehouse, starts_at < ends_at, capacity > 0, is_active); workflow_requisitionissue (requisition, transaction, issued_by, picks JSONB, reversed_at, confirmed_at/by, method, attachment_id_ref). Holds are `inventory_stockreservation` rows with source `workflow.requisition` | 9.4 |
| custody_records (**built 9.6**, `workflow_custodyrecord`) | org, warehouse, party (holder), item, lot, unit, qty, returned_qty, written_off_qty, transferred_qty (base unit), state (OPEN/RETURNED/WRITTEN_OFF/TRANSFERRED/CANCELLED), issued_txn, received_at, due_date, closed_at, notified_at. CHECK accounted ≤ qty. Nothing writes to it since 11.2 | 9.6 |
| custody_events (**built 9.6**) | org, record, kind (RETURN/TRANSFER/WRITE_OFF), qty, transaction, to_record, undone | 9.6 |
| custody_write_offs (**built 9.6**) | org, number (`CWO-…`, UNIQUE per org), record, qty, reason, state (PENDING/APPROVED/REJECTED), version | 9.6 |

### 6. Analytics, integration, AI, hardware

| Table | Phase |
|---|---|
| analytics_saveddashboardlayout (**built in 8.1**): org, dashboard code, user XOR role (CHECK), layout JSONB, filters JSONB; unique per (org, dashboard, user) and (org, dashboard, role). Dashboards and widgets are code (D-073) | 8.1 |
| analytics_reportroleaccess (role, report code, view and export flags), analytics_savedreport, analytics_reportexecution (**built in 8.3**). Report definitions and columns are code | 8.3 |
| analytics_monthlysnapshot, analytics_snapshotline, analytics_snapshotplace (**built in 8.6**, below) — immutable | 8.6 |
| **import_jobs** (built in 3.5): organization, entity, mode, status, file_name, file_hash (SHA-256), columns (JSON), row_count, created/updated/unchanged/error counts, warnings (JSON), failure, validated_at, started_at (set once when a commit begins), committed_at; index (organization, entity, file_hash). **import_job_rows** (3.5): job (CASCADE), row_number, data (JSON, the canonical cell values), outcome (PENDING, CREATE, UPDATE, UNCHANGED, ERROR), errors (JSON), record_id; unique (job, row_number); CHECK: errors only on an ERROR row. The file itself is not kept, only its hash and rows. | 3.5 |

**Built in 8.3** (migration `analytics.0002_reports`; all have `organization_id`):

| Table | Columns | Constraints |
|---|---|---|
| `analytics_reportroleaccess` | role, report_code, can_view, can_export_pdf, can_export_xlsx, can_export_csv | unique (org, role, report_code); an export needs `can_view`. No row: the report's default for the role code |
| `analytics_savedreport` | user, report_code, name, params `{columns, mode, filters}` | unique (org, user, report_code, name) |
| `analytics_reportexecution` | user, report_code, format, language, params, warehouse_ids, status QUEUED/RUNNING/DONE/FAILED, row_count, file (storage key), file_name, failure, finished_at | index (org, user, -created_at) |

**Built in 8.6** (migrations `analytics.0003_monthly_snapshots`, `0004_snapshot_immutable`,
`notifications.0002_delivery_attachments`; all have `organization_id`):

| Table | Columns | Constraints |
|---|---|---|
| `analytics_monthlysnapshot` | period_start, period_end, taken_at | unique (org, period_start); no UPDATE or DELETE (trigger) |
| `analytics_snapshotline` | snapshot, warehouse, item, lot, opening/in/out/closing qty and value, revaluation_value, reserved_qty (null when taken late) | unique (snapshot, warehouse, item, lot); no UPDATE or DELETE |
| `analytics_snapshotplace` | line, location, qty (closing) | unique (line, location); no UPDATE or DELETE |

`notifications_notificationdelivery.attachments` (JSONB): `[{name, content_type, key}]` in the file storage.


### 7. Triggers and constraints (must exist, tested)

- `prevent_mutation()` trigger: BEFORE UPDATE OR DELETE on `inventory_movements`, `audit_logs`,
  the snapshot tables (8.6: `analytics_snapshot_immutable()`), `hardware_events`; and on `inventory_transactions` when `OLD.state='POSTED'`
  except the single allowed transition POSTED→REVERSED setting `reversed_by_id` (checked column-by-column); the link must be that transaction's own REVERSAL in the same organization (migration 0008).
- CHECKs on `inventory_balances` (see above), on quantities > 0 in lines, on valid status/type values.
- Partial unique indexes: open reorder events, active identifiers, one default membership per user, one active
  valuation method per org.
- Every FK `ON DELETE PROTECT/RESTRICT` (no cascade deletes of business data).

### 8. Indexes (minimum)

- Every FK; every `(organization_id, code|sku|number)` unique.
- `inventory_movements (organization_id, item_id, warehouse_id, posted_at)`, BRIN on `posted_at`.
- `inventory_balances (organization_id, warehouse_id, item_id)`; partial index `WHERE on_hand > 0`.
- Trigram (`pg_trgm`) GIN on items `name_en`, `name_bn`, `sku`, `legacy_code`; custom_field_values `value_text`.
- `audit_logs (organization_id, object_type, object_id, at)`, `(actor_id, at)`.

### 9. Migration strategy

Django migrations only. Raw SQL (triggers, BRIN, trigram) through `migrations.RunSQL` with reverse SQL.
Seed data (permissions, statuses, event types, setting definitions) is idempotent code run by `make seed` and
post-migrate signals — not fixtures with fixed UUIDs. Every migration is tested by `make migrate-check`
(migrate up from zero on an empty DB in CI).

### 10. Migration log (notable ones only)
| Migration | What / why |
|-----------|------------|
| `audit.0002_audit_logs_append_only` | Creates the shared `prevent_mutation()` function and its trigger on `audit_auditlog` (reversible). 5.1 attaches the same function to the ledger tables. |
| `warehouses.0001_initial` | `warehouses_warehouse`, `warehouses_locationlevel`, `warehouses_location` with the constraints listed in section 3 (no trigger: status and `is_active` agree by CHECK, a duplicate full code or system location by UNIQUE). No raw SQL. |
| `rbac.0003_warehouse_scope_and_policies` | `rbac_rolewarehousescope`, `rbac_roleassignmentwarehouse`; **depends on `warehouses.0001`** (real FKs from core to an app table, D-051). |
| `warehouses.0002_warehouse_scope_and_policies` | `warehouses_itemwarehousepolicy`, `warehouses_itemtypewarehouserule` with their constraints. No raw SQL. |
| `inventory.0001_initial`, `inventory.0002_ledger_triggers` | The ledger tables of section 4 (5.1), then the triggers `prevent_mutation()` on movements, `inventory_transaction_guard` and `inventory_line_guard` (RunSQL with reverse SQL; depends on `audit.0002`, which creates `prevent_mutation()`). TRUNCATE is withheld by privilege, see `harden_privileges` in DEPLOY.md. |
| `inventory.0003_valuation`, `inventory.0004_valuation_guards` | 5.3: the three valuation tables and `movement.valuation_id`; then `prevent_mutation()` on consumptions and the method-lock trigger on organizations (RunSQL with reverse SQL). |
| `inventory.0005_lots_units`, `0006_lot_unit_keys`, `0007_location_identifiers` | 5.4: lots, units, identifiers; `lot_id` / `unit_id` of lines, movements and balances become foreign keys, a unit balance is 0 or 1 and in one place only; internal barcodes for existing locations (RunSQL with reverse SQL). |
| `imports.0003_warehouse_and_location_kinds` | The `entity` choices of import jobs gain WAREHOUSE and LOCATION (no schema change). |
| `imports.0004_alter_importjob_entity` | The `entity` choices of import jobs gain OPENING_STOCK (no schema change). |

#### Built in 1.1 (`core/organizations`)
`OrgOwnedModel.organization` is a NOT NULL FK to `organizations_organization` (column `organization_id`, PROTECT) with `OrgOwnedQuerySet.for_org()`. org_units: UNIQUE(organization, code), parent self-FK (PROTECT, tree checked in the service). cost_centres: UNIQUE(organization, code). fiscal_years: UNIQUE(organization, code), CHECK start < end. Organization ids and all keys are UUIDv7.
