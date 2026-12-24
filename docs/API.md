# API: BR P-Way MMS (BR endpoints)

Base URL: `/api/v1/` (core) · BR endpoints under `/api/v1/br/` · Auth: Keycloak bearer token + BR OTP gate (D-BR-006) · JSON · core pagination, error envelope and idempotency key are inherited (see `docs/upstream/SI-API.md`).
Every list endpoint is filtered by the caller's office scope. Fetching an object outside the scope returns **404, not 403**, so it does not reveal that the object exists.

The table is the **planned** index. Each prompt fills in the request and response details of the endpoints it builds, and the "Used by" column.

| Method | Path | Purpose | Permission | Prompt | Used by |
|---|---|---|---|---|---|
| GET | /br/config/ | UI config: `{demo_mode, default_lang, logo_url}`. No office data | any signed-in user | 0.2 | `BrShell` |
| GET | /br/offices/tree/ | Office tree for the organogram (1.5 adds `level_rank`, `band_color`, `node_color`, `holders_count` per node): nested `{key, display_code, level, level_name_bn/en, name_bn/en, status, station_code, lat, lon, has_store, roles_count, children[]}`. Only offices in the caller's `br.org.view` scope; an office whose parent is out of scope becomes a root | `br.org.view` | 1.3 | |
| GET | /br/offices/{key}/ | One office. `key` may hold `/` (`SSAE/WAY-CML`). Out of scope or unknown: 404 | `br.org.view` | 1.3 | |
| POST | /br/offices/ | Create an office `{level, parent (key), display_code, name_bn, name_en, status?, den_number?, station_code?, lat?, lon?, address?, phone?, email?, sort?}`. Makes the core unit, the warehouse (store level) and the roles from the level's templates. Parent must be in the caller's `br.org.manage` scope; a top-level office needs scope over everything. 201 | `br.org.manage` | 1.3 | |
| PATCH | /br/offices/{key}/ | Edit names, contact, position, `status` (`ACTIVE`, `PROPOSED`, `PILOTED`; `INACTIVE` closes the office: 409 with stock, open documents or active sub-offices), or `parent` (key) to move it. 400 `wrong_level` / `cycle` | `br.org.manage` | 1.3 | |
| GET | /br/offices/{key}/roles/ | The office's roles (1.5: each with `holders[]`: user_id, names, designation, mobile, email) with type, dashboard, scope rule, extra and excluded offices, permission codes, `reaches_stores` | `br.roles.manage` | 1.3 | |
| GET | /br/roles/ | The roles of every office in the caller's reach, one list (each row has its `office`) (D-BR-060) | `br.roles.manage` | 1.6 | |
| GET | /br/role-templates/ | The posts the role templates define, one row per post (`post`, `name_en`, `name_bn`) (D-BR-062) | `br.roles.manage` | 1.5 | |
| GET | /br/notify/posts/ | The same list, for the notification matrix "Add post row" (D-BR-062) | `br.notify.manage` | 2.4 | |
| POST | /br/offices/{key}/roles/ | New role: `{template: "<post of this level>"}` or custom `{post, name_en, name_bn, role_type, dashboard_type, permissions[], scope_mode, auto_include, own_records_only, map_view, map_edit, extra_offices[], excluded_offices[]}`. Core guards apply: 403 `cannot_grant` for a permission the caller does not hold. 201 | `br.roles.manage` | 1.3 | |
| GET/PATCH | /br/offices/{key}/roles/{role_code}/ | One role; PATCH changes names, permissions, dashboard, role type, scope mode, auto-include, map flags, `extra_offices` / `excluded_offices` (office keys, each in the caller's scope). The post never changes | `br.roles.manage` | 1.3 | |
| GET | /br/me/scope/ | `{offices[] (stores the caller can see), everything, dashboard_type, dashboard_types[] (every dashboard the person may open, highest first), roles[] (code, post, office, role_type, dashboard_type, own_records_only, map flags), demo_mode}` | any member of the organization | 1.3 | |
| GET | /br/dev/sms-outbox/ | Paged list of the SMS the mock adapter took, newest first: `{id, to, sender, text, encoding, parts, status, provider, created_at}`. Filter `?to=` (part of the number) | any member while `BR_DEMO_MODE` is on, otherwise `br.notify.log`. Not office data (system rows) | 2.1 | |
| POST | /br/otp/send/ | `{purpose: LOGIN\|DIRECT_OUT\|REQ_COLLECT, ref_type?, ref_id?}` -> `{challenge_id, channel, masked_target, resend_after}`. 429 `otp_cooldown` (details: seconds left) or `otp_rate_limited`; 403 `otp_locked`; 422 `otp_no_target` | any member; exempt from the OTP gate | 2.2 | |
| POST | /br/otp/verify/ | `{challenge_id, code}` -> `{verified, purpose}`; a LOGIN code opens the gate for this session. 400 `otp_invalid` (details `attempts_left`) or `otp_expired`; 403 `otp_locked` | any member; exempt | 2.2 | |
| GET, PATCH | /br/otp/preference/ | `{mode, can_choose, channel, has_email, has_mobile}`; PATCH `{channel: email\|sms}` sets the employee's `otp_channel_pref` (only meaningful when `br.otp.channel` is `user_choice`) | any member; behind the gate (code first) | 2.2 | |
| POST | /br/otp/end-session/ | `{}` -> `{ended}`; ends this sign-in's code session (the shell calls it before sign-out; D-BR-048 (3)) | any member; exempt | 2.2 | |
| POST | /br/users/{employee}/unlock-otp/ | -> `{unlocked}` | `br.hrm.manage`; employee outside reach 404; no login 409 | 2.2 | |
| POST | /br/auth/set-password/request/ | `{identity}` or `{token}` (the e-mailed link) -> `{challenge_id, masked_target, resend_after}`, the same for a person who does not exist | public on purpose (no token; the one-time code is the guard), page `/br/set-password[/<token>]` | 2.2 | |
| POST | /br/auth/set-password/confirm/ | `{challenge_id, code, new_password}` -> `{ok}`; 400 `otp_invalid`, 400 `validation_error` (Keycloak refuses the password) | public, as above | 2.2 | |
| GET, PUT | /br/notify/matrix/ | GET `{channels, sms_provider, events:[{code, module, name_bn, name_en, admin_copy, rows:[{recipient_kind, channels:{IN_APP,EMAIL,SMS,PUSH: bool}}]}]}`; PUT `{cells:[{event_code, recipient_kind, channel, enabled}]}` (all checked first, 400 on an unknown event, kind or channel) returns the matrix | `br.notify.manage` | 2.3 | |
| GET, PUT, DELETE | /br/notify/templates/ | GET `{results:[{event_code, channel, lang, subject, body, source: default\|custom\|missing, version, variables}]}`; PUT `{event_code, channel, lang, subject, body}` saves the Admin's wording (sandbox-checked, 400 `template_error` on the field); DELETE `?event_code&channel&lang` goes back to the default (404 if it was never changed) | `br.notify.manage` | 2.3 | |
| POST | /br/notify/templates/preview/ | `{event_code, channel, subject, body}` -> `{subject, body}` rendered with sample values; for SMS also `{encoding, length, parts}` | `br.notify.manage` | 2.3 | |
| GET | /br/notify/deliveries/ | Delivery log, newest first, paged. Filters `event`, `channel`, `status`, `office` (key), `from`, `to` (YYYY-MM-DD), `q` (address, user name or reference) | `br.notify.log`; only offices in reach (rows without an office: whole-organisation scope only) | 2.3 | scope tested |
| POST | /br/notify/deliveries/{id}/resend/ | Queue a FAILED or SKIPPED e-mail/SMS again; 400 `not_resendable` otherwise; out of reach 404 | `br.notify.manage` | 2.3 | |
| GET | /br/notify/mine/ | Everything sent to me on every channel with its status (user menu "My messages", D-BR-061) | any member | 2.1 | |
| GET | /br/notify/inbox/ | The signed-in person's in-app messages, paged; `?unread=1` | any member; own messages only | 2.3 | |
| GET | /br/notify/inbox/unread-count/ | `{unread}` for the bell | any member | 2.3 | |
| POST | /br/notify/inbox/{id}/read/ , /br/notify/inbox/read-all/ | mark one (404 if not mine) or all read; `{marked}` | any member | 2.3 | |

**OTP gate (2.2).** While `br.otp.login_enabled` is on, every other API call of a session that has not passed the login code answers 403 `otp_required`. It is 403, not 401, because the web client signs out on a 401.
| GET · POST | /br/employees/ | List (filters `office`, `gang`, `designation`, `active`, `q`, `role_type`, `login=0|1`; paged; each row has `roles[]` {code, role_type, office}, `login_active`) and create `{name_bn, name_en, designation (code), office (key), gang?, employee_no?, staff_type?, mobile?, email?, otp_channel_pref?}`. Office and gang are checked against the caller's scope | `br.hrm.manage` or `br.hrm.manage_own` | 1.4 | |
| GET · PATCH | /br/employees/{id}/ | One employee; PATCH edits fields, `is_active: false` also closes the login. Outside scope: 404 | same | 1.4 | |
| GET · POST | /br/designations/ · PATCH /br/designations/{id}/ | List (`?active=1`) · create `{code, name_bn, name_en, staff_type, sort}` · edit (code is fixed) | read: either code; write: `br.hrm.manage` | 1.4 | |
| GET · POST | /br/sections/ · GET · PATCH /br/sections/{id}/ | Sections of the offices in scope (`?office=`); create `{office, name_bn, name_en, km_from?, km_to?}` | `br.hrm.manage` or `br.hrm.manage_own` | 1.4 | |
| GET · POST | /br/gangs/ · GET · PATCH /br/gangs/{id}/ | Gangs (`?office=`, `?section=`); create `{section, number, km_from?, km_to?, mate_count?, keyman_count?, wayman_count?}` | same | 1.4 | |
| POST | /br/users/ | Create a login `{employee, roles: [role codes]}`: Keycloak user, local user, membership, role assignments, set-password link. 201 `{user_id, username, link_sent}`. 409 if the employee already has one, 400 with no e-mail or mobile. Employee and roles must be inside the caller's `br.hrm.manage` scope (else 404) | `br.hrm.manage` | 1.4 | |
| POST | /br/users/{user_id}/reset/ | Send a new set-password link `{link_sent}` | `br.hrm.manage` | 1.4 | |
| POST | /br/users/{user_id}/deactivate/ | Close the login (Keycloak and local); the employee stays `{user_id, is_active}` | `br.hrm.manage` | 1.4 | |
| POST | /br/users/ | Create login for employee, send set-password link | `br.hrm.manage` | 1.4 | |
| GET/PUT | /br/notify/matrix/ · /br/notify/templates/ | Notification matrix & templates | `br.notify.manage` | 2.3 | |
| GET | /br/notify/deliveries/ · POST …/{id}/resend/ | Delivery log | `br.notify.log` | 2.3 | |
| GET | /br/notify/mine/ | Everything sent to me on every channel with its status (user menu "My messages", D-BR-061) | any member | 2.1 | |
| GET | /br/notify/inbox/ · POST …/read/ | In-app bell | any | 2.3 | |
| GET | /br/dev/sms-outbox/ | Mock SMS outbox (dev/demo only) | `br.notify.log` | 2.1 | |
| GET, PUT | /br/items/{id}/profile/ · /br/items/{id}/office-settings/ · /br/items/{id}/reorder-levels/ | BR item attributes | `br.items.manage` | 3.1 | |
| POST/GET | /br/item-cleanup/ … | Clean-up batches and decisions | `br.items.manage` | 3.2 | |
| GET/PUT/POST | /br/opening/{office}/ (+ /grid/, /lines/, /submit/, /approve/, /send-back/, /template/, /import/) | Opening stock | `br.opening.*` | 3.4 | |
| GET | /br/store-settings/ | Store settings overview (defaults, overrides, chains, approver, work types, pools, stores in reach) | `br.settings.manage` | 4.1 | |
| PUT | /br/store-settings/defaults/ | System-wide In-Charge and inspection switches | `br.settings.manage`, organization-wide | 4.1 | |
| PUT | /br/store-settings/overrides/ | One store's own answer for a transaction type or transfer inspection (both null removes it) | `br.settings.manage`, store in reach (404) | 4.1 | |
| GET, POST | /br/store-settings/limits/ | Issue limits of a store (`?office=`); add one | `br.settings.manage`, store in reach (404) | 4.1 | |
| PATCH, DELETE | /br/store-settings/limits/{id}/ | Change or switch off a limit | `br.settings.manage`, store in reach (404) | 4.1 | |
| POST | /br/store-settings/limits/copy/ | Copy a store's limits to other stores | `br.settings.manage`, all stores in reach | 4.1 | |
| PUT | /br/store-settings/chains/ | Set the chain of a document type | `br.settings.manage`, organization-wide | 4.1 | |
| PUT | /br/store-settings/approver/ | AEN, SAEN or either at an AEN/SAEN office | `br.settings.manage`, organization-wide | 4.1 | |
| GET, POST, PATCH | /br/store-settings/work-types/ (+ `{id}/`) | Work types | `br.settings.manage` (changes organization-wide) | 4.1 | |
| GET/PUT | /br/store-settings/ (+ /enforcement/, /limits/, /work-types/) | Store settings | `br.settings.manage` | 4.1 | |
| GET | /br/direct-out/stores/ | Stores the caller may issue from | `br.store.issue` | 4.3 | |
| GET | /br/stock-in/stores/ | Stores the caller may receive into | `br.store.receive` | open TBD | the stock-in screen uses it, so a role that only receives sees its store |
| GET | /br/direct-out/lookup/?office= | Wizard data for one store: gangs with members, people, active work types, `needs_incharge`, `otp_required` | `br.store.issue` | 4.3 | |
| GET | /br/direct-out/stock/?office=&q= | Items with what can be issued now per category and grade, and each category's limit with the month used | `br.store.issue` | 4.3 | |
| GET | /br/direct-out/ (`?stage=`, `?office=`) | Direct outs of the stores in reach, newest first, paged | `br.store.issue` | 4.2 | |
| POST | /br/direct-out/ | Make a draft: `office`, `receiver {kind, employee}`, `work {work_type, line_side[], km_from, km_to, description, expects_recovery, expected_recovery_qty}`, `request_via`, `lines [{item, pool, grade, qty}]`. Holds the stock. 400 names each wrong line (`lines[n].field`) | `br.store.issue` | 4.2 | |
| GET, PATCH | /br/direct-out/{id}/ | One document with lines, `recovery` (`expected`, `received`, `due`; 4.4), the limit check of each item (`checks`), `children`, `timeline`; PATCH changes a draft (lines are replaced; the hold is made again) | `br.store.issue` | 4.2 | |
| POST | /br/direct-out/{id}/submit/ | Send on: Store In-Charge first when enforced for that store, then over-limit lines split into a child document and go up the tier chain; the rest become READY | `br.store.issue` | 4.2 | |
| POST | /br/direct-out/{id}/otp/ | Send the code(s) (`br.otp.direct_out_recipient`): `{otp_required, challenges: {issuer, receiver}}` with the masked target | `br.store.issue` | 4.2 | |
| POST | /br/direct-out/{id}/confirm/ | Check the code(s) `{codes: {issuer: {challenge_id, code}}}` and post through core; the challan number from series `br.challan` | `br.store.issue` | 4.2 | |
| POST | /br/direct-out/{id}/cancel/ | Cancel an unposted document (and its children); the hold is released | `br.store.issue` | 4.2 | |
| GET | /br/stock-in/lookup/?office= | What the form offers for one store: source batches, issues still waiting for recovered material (`expected`, `received`), `rate_required`, `needs_incharge` | `br.store.receive` | 4.4 | |
| GET | /br/stock-in/items/?office=&q= | Items the store may receive (enabled for it), by code or either name; `uom`, `ft_in` | `br.store.receive` | 4.4 | |
| GET, POST | /br/stock-in/ | List (filters `stage`, `office`; paged) / make a draft `{office, kind, header{received_on, from_whom, voucher_no, pr_ref?, issue?, source{id\|title_bn,reference_no,date}}, lines[{item,pool,grade,qty,rate}]}`; kinds `AGAINST_PR`,`PROJECT`,`CONTRACT`,`SECTION_REHAB`,`RECOVERED`,`DIRECT` | `br.store.receive` | 4.4 | |
| GET, PATCH | /br/stock-in/{id}/ | One receipt with lines, value, `source`, `issue`, `attachments`, `timeline`; PATCH changes a draft (lines replaced; the kind cannot change) | `br.store.receive` | 4.4 | |
| POST | /br/stock-in/{id}/submit/ | Papers must be attached for `AGAINST_PR`, `PROJECT`, `CONTRACT`, `SECTION_REHAB` (`papers_required`). Waits for the Store In-Charge when the store's `DIRECT_IN` switch is on and the sender is not the In-Charge; otherwise posts through core | `br.store.receive` | 4.4 | |
| GET | /documents/stock_in/{id}/print/receipt/ | The Bangla receipt PDF of a posted stock in (core print route, BR template); 404 for another office or an unposted receipt (D-BR-056) | any member (office scope in the render) | 4.4 | |
| POST | /br/stock-in/{id}/cancel/ | Cancel a draft or a receipt waiting for the In-Charge | `br.store.receive` | 4.4 | |
| POST | /br/direct-out/{id}/close-recovery/ | The In-Charge closes an issue's "recovery due" badge `{reason}` (409 when nothing was expected or it is closed) | `br.store.approve` | 4.4 | |
| GET, POST | /br/requisitions/ | List (`tab` pending/to_issue/done/issued/closed/draft, `office`; paged, with `counts` per tab; scope is core's: own, waiting for me, the store's) / write a draft `{office, via APP\|OFFICE, requester?, collector?, gang?, work{work_type,line_side,km_from,km_to,description}, purpose, lines[{item,qty}]}` | `workflow.requisition.create` | 4.5 | |
| GET, PATCH | /br/requisitions/{id}/ | One requisition: lines (asked, approved, issued, returned, free stock, `short`, entitlement), issues with challan numbers, returns, `can_approve`, timeline; PATCH changes a draft | `workflow.requisition.create` | 4.5 | |
| POST | /br/requisitions/{id}/submit/ \| cancel/ | Send to the store's In-Charge (chain `office_in_charge`) / cancel (the hold is released) | `workflow.requisition.create` | 4.5 | |
| POST | /br/requisitions/{id}/approve/ | `{quantities{line_no: qty}, comment}` each not above asked; lines left out are approved as asked; stock is held for what is approved | `workflow.requisition.approve` | 4.5 | |
| POST | /br/requisitions/{id}/send-back/ \| reject/ | `{comment}` required | `workflow.requisition.approve` | 4.5 | |
| GET, POST | /br/requisitions/{id}/forward-targets/ \| forward/ | Sub-division approvers the In-Charge may hand it to (needs `workflow.allow_delegation`), then `{to, comment}` | `workflow.requisition.approve` | 4.5 | |
| POST | /br/requisitions/{id}/issue/ | Issue all that is held or `{quantities{line_no: qty}}` (partial); a challan number per issue | `workflow.requisition.issue` | 4.5 | |
| POST | /br/requisitions/{id}/ready/ | Tell the requester it waits (event `br.req.ready`) | `workflow.requisition.issue` | 4.5 | |
| POST | /br/requisitions/{id}/collect-code/ \| collect/ | Send the code (purpose `REQ_COLLECT`) to the collector or the requester, then `{issue, code, challenge_id}`; no code when `br.otp.req_collect_enabled` is off | `workflow.requisition.issue` | 4.5 | |
| POST | /br/requisitions/{id}/return/ | Unused items back: `{line_no, qty, grade, reason}`; at most issued less returned; stock waits as RETURNED | `br.store.receive` | 4.5 | |
| POST | /br/direct-out/{id}/return/ | Unused material back from a direct stock out (id = issue document): `{item, qty, grade, reason}`; at most issued less returned; stock waits as RETURNED (D-BR-054) | `br.store.receive` | 4.5 | |
| GET, PUT, DELETE | /br/form-drafts/{key}/ | The caller's own unsent form (`{data}`), per person and key such as `direct-out:SSAE/WAY-CML`; never another person's (D-BR-059) | any member | 4.3 | |
| GET | /br/stock/ | Current stock by store, item, category, condition: `unrestricted` (free, reserved taken out), `reserved`, `quality`, `blocked`, `returns`, `in_transfer`, `on_hand`, `sanction_scale`, `reorder_level`, `value` (book value x grade factor), flags `below_reorder`, `out_of_stock`. Filters `office` (repeat), `pool`, `grade`, `gauge`, `q`, `below_reorder`, `out_of_stock`; paged; also `totals` and `offices` (the stores the caller reaches) | `br.stock.view` | 4.8 | |
| GET | /br/stock/export/ | The same filters as Excel (default) or `?fmt=pdf` | `br.stock.view` | 4.8 | |
| GET | /br/approvals/inbox/ | Pending steps that wait for the caller, any BR document type: `type`, `number`, `office`, `detail`, `why {step, of, resolver}`, `waiting_minutes`, `link`; filter `type`; `counts` per type | any member | 4.8 | |
| POST | /br/approvals/{id}/act/ | `{action: APPROVE|REJECT|RETURN, comment}` on an inbox row; the engine lets in only who may approve | any member | 4.8 | |
| GET, POST | /br/audits/ | List (`stage`; paged) / start a count `{office, pool?, team?}`: freezes the system quantity of every free stock line (400 when one is already open or there is no stock) | `br.audit.run` | 4.7 | |
| GET | /br/audits/{id}/ | The sheet with lines `{system, counted, difference, reason, moved, current}`; `moved` warns that the stock changed after the start | `br.audit.run` | 4.7 | |
| POST | /br/audits/{id}/counts/ | `{lines:[{line, counted, reason}]}` or, for found stock, `{item, pool, grade, counted, reason}`; only while `COUNTING` | `br.audit.run` | 4.7 | |
| POST | /br/audits/{id}/submit/ | Send the differences up `br.chain.audit_adj` (a difference needs a reason); a sheet with no difference closes at once | `br.audit.run` | 4.7 | |
| POST | /br/audits/{id}/cancel/ | Cancel a sheet that is counting or waiting | `br.audit.run` | 4.7 | |
| GET | /br/audits/{id}/sheet/ | The count sheet as a Bangla PDF | `br.audit.run` | 4.7 | |
| GET, POST | /br/damage/ | List (`stage`, `office`; paged) / report damage `{office, item, pool, grade, qty, reason}`: the quantity is blocked (core status change to DAMAGED) and the report goes up the chain `br.chain.damage` | `br.store.damage` | 4.6 | |
| GET | /br/damage/{id}/ | One report: stage `WAITING`, `WRITTEN_OFF`, `REJECTED`, `CANCELLED`, item, qty, reason, approver note | `br.store.damage` | 4.6 | |
| POST | /br/damage/{id}/cancel/ | Withdraw a waiting report; the stock is released | `br.store.damage` | 4.6 | |
| GET, POST | /br/pool-moves/ | List / move `{office, item, grade, from_pool, to_pool, to_grade (optional), qty, reason}`: posts at once or waits for the Store In-Charge (`POOL_MOVE` switch); one challan number | `br.store.pool_move` | 4.6 | |
| GET | /br/pool-moves/{id}/ | One move with `challan_no`, stage | `br.store.pool_move` | 4.6 | |
| POST | /br/pool-moves/{id}/cancel/ | Withdraw a move waiting for the In-Charge | `br.store.pool_move` | 4.6 | |
| GET, POST | /br/transfer-requests/ | List (own reach) / ask for material `{office, reason, needed_by?, requisition_ref?, lines[{item, pool?, grade, qty}]}` | GET `br.stock.view`; POST `br.transfer.request` | 5.1 | |
| GET | /br/transfer-requests/{id}/ | One request with its lines and the orders made from it | `br.stock.view` | 5.1 | |
| POST | /br/transfer-requests/{id}/reject/ | Reject a request that has no order `{reason}` | `br.transfer.order` | 5.1 | |
| GET, POST | /br/purchase-requisitions/ | List (own reach, `?status=`, `?office=`) / write a draft `{office, justification, lines[{item, pool, qty, est_rate?}]}` | GET `br.pr.view`; POST `br.pr.create` | 5.3 | |
| GET, PATCH | /br/purchase-requisitions/{id}/ | One requisition with lines (asked, approved, received), timeline, `can_approve` / edit a draft | GET `br.pr.view`; PATCH `br.pr.create` | 5.3 | |
| POST | /br/purchase-requisitions/{id}/submit/ | Send a draft up the chain `br.chain.pr` (+ zone above `br.pr.ce_threshold`) | `br.pr.create` | 5.3 | |
| POST | /br/purchase-requisitions/{id}/cancel/ | Cancel a draft | `br.pr.create` | 5.3 | |
| POST | /br/purchase-requisitions/{id}/approve/ | Approve `{quantities{line_no: qty}, comment}`; a smaller quantity is the receipt ceiling; 400 `over_asked` | `br.pr.approve` | 5.3 | |
| POST | /br/purchase-requisitions/{id}/send-back/ | Back to a draft `{comment}` (required) | `br.pr.approve` | 5.3 | |
| POST | /br/purchase-requisitions/{id}/reject/ | Reject `{comment}` (required) | `br.pr.approve` | 5.3 | |
| POST | /br/purchase-requisitions/{id}/close/ | The DEN stops it `{reason}`: nothing received gives CANCELLED, else CLOSED | `br.pr.close` | 5.3 | |
| GET | /br/purchase-requisitions/open-lines/?office= | Open PRs of a store with what is still to come per line (the stock-in picker) | `br.store.receive` | 5.3 | |
| GET | /br/transfer-items/?q= | Bulk items to pick (code or name, at most 30) | `br.stock.view` | 5.2 | |
| GET | /br/transfer-people/?office= | Staff of a store in the caller's transfer reach (carrier, inspection team) | `br.stock.view` | 5.2 | |
| GET | /br/availability/?item=&grade=&qty=&pool=&for_office= | The finder: stores in the caller's reach with spare stock (free less reorder level), most spare first, then nearest | `br.transfer.order` | 5.1 | |
| GET, POST | /br/transfer-orders/ | List / order `{request_line, source, qty, pool?, order_text?, carrier?, inspection?}`: core writes and holds the transfer; 403 when the source is outside the caller's reach (ask the DEN); 422 `over_spare`, `over_ordered` | GET `br.stock.view`; POST `br.transfer.order` | 5.1 | |
| GET | /br/transfer-orders/{id}/ | One order: stage, challan, gate pass, carrier, inspection, shortage | `br.stock.view` | 5.1 | |
| POST | /br/transfer-orders/{id}/dispatch/ | Send it `{carrier}`; waits for the Store In-Charge when `transfer_dispatch` is on | `br.transfer.dispatch` | 5.1 | |
| POST | /br/transfer-orders/{id}/receive/ | Receive `{qty_received, shortage_reason}`; a shortage goes up the damage chain at the source store | `br.transfer.receive` | 5.1 | |
| POST | /br/transfer-orders/{id}/cancel/ | Cancel before it leaves the source | `br.transfer.order` | 5.1 | |
| POST | /br/transfer-orders/{id}/inspection/team/ | Name the team `{team[employee ids]}` | `br.transfer.inspect` | 5.1 | |
| POST | /br/transfer-orders/{id}/inspection/report/ | Report `{result OK/PARTIAL/REJECTED, report, accepted_qty?}` | `br.transfer.inspect` | 5.1 | |
| POST | /br/transfer-orders/{id}/inspection/approve/ | Approve the report (the post must be in `br.transfer.inspect_approver_posts`; the writer cannot approve); receiving is then allowed up to the accepted quantity, the refused part goes back to the source | `br.transfer.inspect_approve` | 5.1 | |
| POST | /br/stock-in/ | Stock in variants | `br.store.receive` | 4.4 | |
| GET/POST | /br/requisitions/ (+ approve, send-back, forward, reject, issue, collect) | Requisition flow | `br.req.*` | 4.5 | |
| CRUD | /br/audits/ | Physical audit | `br.audit.*` | 4.7 | |
| GET | /br/stock/ | Current stock (6 states, pool, grade, scope) | `br.stock.view` | 4.8 | |
| GET | /br/approvals/inbox/ | My approvals across BR documents | any approver | 4.8 | |
| GET/POST | /br/transfer-requests/ · /br/availability/?item=&grade=&qty= · /br/transfer-orders/ (+ dispatch, receive, inspection) | Store-to-store | `br.transfer.*` | 5.1 | |
| GET/POST | /br/purchase-requisitions/ (+ submit, approve…) | Purchase requisition | `br.pr.*` | 5.3 | |
| GET | /br/docs/{type}/{id}/challan.pdf · gate-pass.pdf | Printed forms | doc visible | 6.1 | |
| GET | /br/monthly-returns/ (`?status=&office=&month=`), /br/monthly-returns/{id}/, …/file/?fmt=pdf\|xlsx | Monthly return list, detail (pool tabs, who will receive it), paper | `br.reports.view` | 6.3 | |
| POST | /br/monthly-returns/{id}/check/ · submit/ · remind/ · reopen/ | Keeper checks (`br.return.check`); In-Charge submits and asks to re-open (`br.return.submit`, reason required); monitoring reminds. The DEN answers the re-open in Approvals (type `br_return_reopen`) | see left | 6.3 | 409 in the wrong state, 404 outside the caller's reach |
| POST | /br/monthly-returns/{id}/answer/ | The approver answers a re-open request from the return page: `{action: APPROVE|REJECT, comment}` (a reason is needed to refuse). Door permission `br.return.reopen_approve`; the approval engine checks the caller is an approver | the return | 6.3 | 400 bad action or no reason, 403, 409 when no request waits |
| GET | /br/reports/catalogue/ (also `stores`: the caller's stores for the filter) · /br/reports/{code}/?fmt=json\|pdf\|xlsx\|docx&office=&pool=&grade=&q=&from=&to= | Report catalogue; one report in the chosen format. 404 for an unknown report or one the caller may not open, 400 for a bad format or date | `br.reports.view` | 6.4–6.5 | |
| GET, POST | /br/report-schedules/ | My scheduled reports: list; add (`report_code`, `frequency` DAILY/WEEKLY/MONTHLY, `weekday` 0–6, `day_of_month` 1–28, `fmt` pdf/xlsx/docx, `params` office/pool/grade/q, `active`, `owner` (only with `br.reports.schedule_others`; D-BR-048 (13))) | `br.reports.schedule` | 6.6 | 400 for a report the caller may not open; 403 for `owner` without the other permission |
| GET, PATCH, DELETE | /br/report-schedules/{id}/ | One of my schedules | `br.reports.schedule` | 6.6 | 404 for anyone else's |
| POST | /br/report-schedules/{id}/send/ | Mail it now (does not move the schedule) | `br.reports.schedule` | 6.6 | 400 if the right was lost |
| GET | /br/dashboard/{type}/?offices=A,B | Widgets of one dashboard (`HQ`,`DEN`,`SUBDIV`,`INCHARGE`,`KEEPER`,`ADMIN`): `kpis[]` (key, value, link), `trend`, `by_pool`, `by_zone`, `by_den`, `top_used`, `dead_stock`, `stores`, `returns`, `returns_by_den`, `pending` (count, link, `items[]` with `title_bn/en`, `detail`, `link`), `reorder`, `alerts` (store roles: returns that still wait for a check or submit), `admin`, as the type needs. `offices` only narrows the caller's scope; a type that is not one of the caller's roles' dashboards (Admin for office managers) is 404. When exactly one store is chosen, report links carry `&office=<key>`. Cached 2 minutes per organization, person, type, scope and day | any member; the type must be the caller's | 7.1 | |
| GET | /br/map/layers/{lines\|segments\|stations\|offices\|places}.geojson | GeoJSON FeatureCollection (`application/geo+json`). Lines/segments carry gauge, track, km; segments name their SSAE/WAY. Offices: name, level, contacts for all; `kpi` (value, items, below reorder, out of stock, return status) and `in_scope: true` only for stores in the caller's scope. Unknown kind 404 | `br.map.view` | 8.1 | |
| GET | /br/map/config/ | `label_min_zoom` ({major, junction, all}, falls back to 6/8/10 on a bad setting) and `default_view` from the settings registry | `br.map.view` | 8.3 | |
| GET | /br/map/{stations\|segments\|lines\|places\|offices}/{id}/ | Popup data: names, km, stations, `responsible` (the store, its sub-division and division with the people who hold their roles, and the store's gangs), `attachments`. Stations by code, lines by code, segments, places and offices by id; unknown 404. An office returns name, level, contacts, `holders` (people with `tel:` numbers) and gangs for everyone, and `kpi` with `in_scope: true` only for a store in the caller's scope | `br.map.view` | 8.1 | |
| PATCH | /br/map/{stations\|lines\|segments\|places}/{id}/ | Edit details; returns the popup data. Station: names, type, platforms, elevation, address, zone, details. Line: names, gauge, track, traction, max speed, details. Segment: gauge, track, speed (blank = the line's). Place: kind, names, position, line, km, details. Geometry and codes never change; unknown fields are ignored; bad choice/empty name/out-of-range 400. Audited as `br_map.<kind>.updated`; raises `br.map.edited` | `br.map.edit` | 8.4 | |
| POST | /br/map/places/ | A point place (`name_bn`, `name_en`, `lat`, `lon`, optional `kind`, `line`, `km`, details); 201 with the popup data; audited `br_map.place.created` | `br.map.edit` | 8.4 | |
| PUT | /br/map/lines/{code}/jurisdiction/ | Replace the line's km ranges `{ranges:[{km_from, km_to, office}]}`; office is an SSAE/WAY key. 400 codes: `range` (from ≥ to), `beyond_line`, `office`, `overlap` (touching is fine, gaps are allowed). Rows are hand-made (`auto=false`) and survive an import. Audited `br_map.jurisdiction.updated` | `br.map.edit` | 8.4 | |
| POST | /attachments/ with `owner_type` `br_map.station\|segment\|line\|place` | Photos and papers (core files API, D-BR-046) | `files.attachment.upload` | 8.4 | |
| GET/POST | /br/m/… | Mobile-optimised endpoints (requester home, my requests, quick approve) | requester / SSAE / officer | 9.x | |
| GET, PUT | /br/items/{item_id}/profile/ | `{gauge, rail_section, sanction_scale_default, spec_bn, spec_en, legacy_names, allowed_pool_ids}`; PUT replaces the allowed pools when `allowed_pool_ids` is sent (empty = every pool). Item attachments use core's `masterdata.item` owner type | GET any member; PUT `br.items.manage` with an organization-wide scope (else 403 `scope_too_narrow`) | 3.1 | |
| GET, PUT | /br/items/{item_id}/office-settings/ | GET: rows of the offices the caller reaches. PUT `{office, sanction_scale, is_enabled}` | GET any member; PUT `br.items.manage`, office in reach (else 404) | 3.1 | |
| GET, PUT | /br/items/{item_id}/reorder-levels/ | GET: office rows in reach, plus the defaults for an organization-wide caller. PUT `{pool, office or null, level or null}`; level null removes it; office null is the default (organization-wide scope) | GET any member; PUT `br.items.manage` | 3.1 | |
| GET, POST | /br/items/ | GET: `{kpis, count, results[]}` for the item master; `?q=`, `?pool=` (code), `?gauge=`, `?page=`, `?page_size=`. POST makes one item with its profile and pools: `{name_bn, name_en, group_code, unit_code, gauge, rail_section, pool_codes[], confirm_similar}`; 400 `similar_item` when the clean name exists and `confirm_similar` is not true; 400 `no_pool` | GET any member; POST `br.items.manage`, organization-wide scope | 3.3 | |
| GET | /br/items/similar/?name= | Items with the same clean name or old spelling (`match` is `same` or `old_spelling`), at most 5 | any member | 3.3 | |
| GET | /br/items/import/template/ | The item Excel template (name_bn, name_en, unit, group, pools, gauge, rail_section, reorder_level) | `br.items.manage` | 3.3 | |
| POST | /br/items/import/ | Items from Excel with the BR columns, multipart `file`; `?check=1` only checks; all or nothing; report `{rows, created, saved, errors[{row, field, code}]}` (D-BR-058) | `br.items.manage` | 3.3 | |
| GET, POST | /br/item-cleanup/ | GET: batches with their report. POST multipart `file` (UTF-8 tsv: slno, item, category, condition) makes a draft batch | `br.items.manage`, organization-wide scope (else 403 `scope_too_narrow`) | 3.2 | |
| GET | /br/item-cleanup/{id}/ | The batch, its report and its groups with the raw spellings; `?flagged=1`, `?q=` | same | 3.2 | |
| PATCH | /br/item-cleanup/{id}/groups/{gid}/ | `{name_bn, name_en, pool_codes, unit_code, gauge, rail_section, decision, merge_item}`; 409 `batch_closed` once approved | same | 3.2 | |
| POST | /br/item-cleanup/{id}/approve/ | Creates the items of the NEW groups with their profiles and allowed pools, merges the MERGE groups. 400 `no_pool` when a NEW group has none | same (and core's item-create permission) | 3.2 | |
| GET | /br/item-cleanup/{id}/export/ | The mapping sheet (xlsx) | same | 3.2 | |
| GET | /br/opening/ | The store offices in reach with the status of their opening stock (`NONE`, `DRAFT`, `SUBMITTED`, `APPROVED`, `LOCKED`) and line counts | any member | 3.4 | |
| GET | /br/opening/{office}/ | The session: status, lines (`item`, `pool`, `grade`, `qty`, `unit_rate`), the waiting approval (`steps`, `waiting_on_me`), `send_back_note`, `can_enter`, `can_approve`. `{office}` is the office key, e.g. `SSAE/WAY-CML`. 404 outside the caller's reach, and for an office with no store | any member | 3.4 | |
| GET | /br/opening/{office}/grid/ | One page of the entry grid: enabled items with their allowed pools, `ft_in`, and `progress {filled,total}`; `?q=`, `?pool=`, `?page=` | any member | 3.4 | |
| PUT | /br/opening/{office}/lines/ | `{lines:[{item,pool,grade,qty,unit_rate}]}`; creates the session first time; a blank or zero `qty` removes the line; feet-inches accepted for `ft-in` units; nothing saved when any row is wrong (400 with the row in the field); 409 `session_locked` unless DRAFT | `br.opening.enter` in reach | 3.4 | |
| POST | /br/opening/{office}/submit/ | Asks core's approval engine (document type `br_opening`) with the chain of `br.chain.opening`; 400 `no_lines`, `no_chain`, `no_approver`; 409 `session_locked` | `br.opening.enter` in reach | 3.4 | |
| POST | /br/opening/{office}/approve/ | One approver's yes; the last yes posts ONE core `OPENING` document and locks | `br.opening.approve`; the engine also needs the caller to be a step approver and not an author | 3.4 | |
| POST | /br/opening/{office}/send-back/ | `{comment}` (required); the draft returns to the store | same | 3.4 | |
| GET | /br/opening/{office}/template/ | The Excel template (item code, item name, pool, grade, qty, unit, unit rate; every enabled item x allowed pool x grade, with the saved values) | `br.opening.enter` in reach | 3.4 | |
| POST | /br/opening/{office}/import/ | Multipart `file`; `?check=1` checks only. `{rows, filled, errors:[{row,field,code,message,message_bn}], saved}`; nothing is saved when any row has an error; a blank qty removes that line | `br.opening.enter` in reach | 3.4 | |

### Challan and gate pass (6.1, `br_reports`)
| Method and path | Permission | Notes |
|---|---|---|
| GET `/br/docs/issue/{id}/challan.pdf` | `br.reports.view` + office scope | Bangla PDF of one issue (`id` = BR issue). 404 outside scope or before the challan number exists |
| GET `/br/docs/transfer/{id}/challan.pdf` and `/gate-pass.pdf` | `br.reports.view` + scope of the source or the destination store | Bangla PDF of the dispatch papers; 404 before dispatch |
| GET `/br/reports/bre1730/?office=&month=YYYY-MM&fmt=json\|pdf\|xlsx` | `br.reports.view` in reach of the store | B.R.E/1730 of one store and month: sections per pool, rows item × grade with receipts and issues. Bad month 400, store out of reach 404 |
| GET `/br/reports/catalogue/` | `br.reports.view` | The reports the caller may open: code, group, names, filters, formats |
| GET `/br/reports/{code}/?fmt=json\|pdf\|xlsx\|docx&office=&pool=&grade=&q=&from=&to=` | the report's own permission (`br.stock.view` for the stock group), scoped to the caller's offices | JSON preview (first 500 rows, `count`, `totals`) or a file. Unknown or not allowed 404, bad format or date 400. Codes (27): stock group `current_stock`, `stock_overview`, `stock_register`, `opening_stock`, `reorder_out_of_stock`, `dead_stock`, `monthly_inventory_stock`; transactions `direct_stock_in`, `purchase_report`, `direct_stock_out`, `transfer_report`, `return_recovered`, `damage_writeoff`, `physical_stock_entry`, `stock_adjustment`; issues `stock_out_by_employee`, `my_issued_items`, `item_issue_by_item`, `item_issue_by_employee`, `consumption_all`, `consumption_detail`; requisitions `requisition_list`, `requisition_by_employee`, `entitlement`; ledger `stock_ledger`, `ledger_summary`, `ledger_detail`. Stock group needs `br.stock.view`, the others `br.reports.view` |
| GET `/br/verify/challan/{code}/` | none (the code is the credential) | HTML: number, date, offices, item count; for the code printed on a B.R.E/1730, the store, month and state of the return. Anonymous with a wrong code 401, signed-in 404 |
| GET | /documents/{kind}/{id}/print/{code}/ | Core's print route (CR-108): BR registers `issue/challan`, `transfer/challan`, `transfer/gate-pass`; the same access rule as `/br/docs/...` | any member; the office scope decides (404 outside) | 6.1 | |
