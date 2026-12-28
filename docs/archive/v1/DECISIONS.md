# Decisions: BR P-Way MMS

Why things are the way they are. Never delete an entry; mark it superseded. Smart Inventory's own decisions are in `docs/upstream/` (copied by `make sync-upstream-docs`). They still apply unless an entry here overrides them.

## Template
```
### D-BR-NNN: <title>  (YYYY-MM-DD) · Status: accepted | superseded by D-BR-NNN
Context: … Decision: … Why: … Consequences: …
```

---

### D-BR-001: Build BR as a fork of Smart Inventory  (2026-12-17) · Status: accepted
Context: BR needs a ledger, office-scoped RBAC, approvals, requisitions, transfers, reports, Bangla and barcodes. Smart Inventory (SI) phases 0–9 provide all of these.
Decision: Create `br-pway-mms` from SI's tag after phase 9 and keep SI as the `upstream` remote. BR code lives only in `br_*` apps and `features/br-*`. Core changes go through SI (`UPSTREAM-NNN` change requests).
Why: The risky parts (immutable ledger, no negative stock, scope enforcement, concurrency) are built and tested once. Both products benefit from fixes. The alternative, a separate build, would mean two codebases.
Consequences: Root files that both repos own (`AGENTS.md`, `README.md`, `TODO.md`, `CHANGELOG.md`, `CLAUDE.md`, `docs/prompts/README.md`) use `merge=ours` in `.gitattributes`, so upstream merges don't overwrite BR docs. SI's versions are copied to `docs/upstream/` by `make sync-upstream-docs`.

### D-BR-002: Modular monolith, not microservices  (2026-12-17) · Status: accepted
Context: The ToR draft asks for microservices with a database per depot.
Decision: Keep SI's modular monolith in Docker Compose with one PostgreSQL database. Office separation uses office keys on every row plus server-side scope. `docs/TOR-COMPLIANCE.md` (built in 10.4) maps each ToR clause to what we do.
Why: About 49 × 1,000 stock lines and a few hundred users fit easily in one database. Store-to-store transfer must be one atomic transaction; separate databases would turn it into a distributed saga.
Consequences: Modules talk only through services, so one can be split out later if a client insists.

### D-BR-003: Office = core org unit; SSAE/WAY = core org unit + warehouse  (2026-12-17) · Status: accepted
Decision: `br_org.Office` is a profile one-to-one with core `OrgUnit`. SSAE/WAY offices also link one-to-one to a core `Warehouse`. The office tree mirrors the org-unit tree, and `br_org.services` keeps them in sync. Core scope (`effective_scope()`) therefore works unchanged.
Consequences: Never create org units or warehouses for BR directly; always call `br_org.services.create_office()`.

### D-BR-004: Office codes vs system keys  (2026-12-17) · Status: accepted
Context: Organogram v7 reuses codes across levels. `DA` is SSAE/WAY Kamalapur, SAEN Dhaka and three DENs. `CTG` is SSAE/WAY Chattogram, SSAE/WAY CGD and SAEN CGD.
Decision: `display_code` keeps BR's code. The unique `key` adds a level prefix: `SSAE/WAY-DA`, `SUBDIV-DA`, `DEN1-DA` (the sub-division key was first written `SAEN-DA`; see D-BR-016). Where a code still clashes inside one level, the admin sets a different display code (CGD gets `CGD`). Role names use `{POST}-{display_code}`.

### D-BR-005: Pool and grade are core ledger dimensions  (2026-12-17) · Status: accepted
Decision: Stock category is the **pool**, condition is the **grade**. Both come from SI change request SI-CR-01 and are generic in the product. BR seeds 5 pools and 3 grades.
Why: The same item sits in several pools, as the pilot data shows. Making the category part of the item would duplicate items, which the ToR forbids (unique item code).

### D-BR-006: OTP handled by our OTP service, channel selectable  (2026-12-17) · Status: accepted
Context: Keycloak has no built-in SMS step, and BR wants OTP by email now and SMS later. DSCC used the same approach (OTP in Django, email or SMS).
Decision: Keycloak handles the password. After login, an **OTP gate** in Django (`br_comms`) requires a fresh code before the API serves BR data, when the setting `otp.login.enabled` is on. The channel comes from the master setting `otp.channel` (`email` | `sms` | `both` | `user_choice`) plus the user's preference. `EMAIL_MODE=mailpit|gmail` and `SMS_PROVIDER=mock|bulksmsbd|mimsms|sendmysms` (real providers are stubs that raise `NotConfigured`). The same service serves the direct-out confirmation, the mobile sign-in and set-password links.
Consequences: Login OTP is session-bound and cleared on logout or token refresh failure. Rate limits: 3 sends per 10 minutes per target, 5 attempts, 5-minute validity, 60-second resend cooldown, lock after 3 failed rounds.

### D-BR-007: Email through Gmail SMTP in demo  (2026-12-17) · Status: accepted
Decision: Use a dedicated project Gmail account with 2-Step Verification and an **app password**, held only in `.env`. Keycloak realm SMTP and Django email use the same settings. Mailpit is used in development. The admin copy address is a setting.
Consequences: Gmail daily sending caps apply. Move to BR's own mail server before go-live.

### D-BR-008: No PostGIS for now  (2026-12-17) · Status: accepted
Decision: Map geometry is stored as GeoJSON in `jsonb`. Jurisdiction is held as km ranges per line. Nothing needs spatial SQL.
Consequences: Adding PostGIS later only changes the storage of `br_map` geometry fields. The screens and API stay the same.

### D-BR-009: MapLibre GL + self-hosted PMTiles base map  (2026-12-17) · Status: accepted
Decision: Frontend packages `maplibre-gl` and `pmtiles`. The base map is a Protomaps Bangladesh extract (`deploy/br/maps/bangladesh.pmtiles`, max zoom 14), served by Nginx with HTTP range requests. Glyphs and sprites are bundled locally. Rail lines, stations and offices come from our API as GeoJSON layers.
Why: It works offline in NDC, needs no API key or per-request cost, and vector styling lets us colour lines by gauge or jurisdiction.
Consequences: The `.pmtiles` file is not committed. `deploy/br/maps/fetch.sh` produces it and is documented in `docs/DEPLOY.md`.

### D-BR-010: Mobile app is a PWA from the same React code  (2026-12-17) · Status: accepted
Decision: Mobile screens live under `/m/` in the same frontend (`features/br-mobile`) and use an installable manifest. Requesters sign in with their mobile number and password. The first password is set through an OTP link, and the login OTP gate applies when the setting is on. The mockup's "SMS code only" screen becomes "mobile number + password, then code".
Why: One codebase, no app store, and it works on Android 9+. A Flutter app can come later if offline use or push notifications need it.

### D-BR-011: BR government theme is the default  (2026-12-17) · Status: accepted
Decision: Add theme `br-gov` from `docs/mockup/README.md` tokens (green #006A4E, red #D7263D, Hind Siliguri, government strip, A-/A/A+). It is the default for the BR organisation. SI's other themes remain selectable in user preferences.

### D-BR-012: Approval routing through core approval engine with BR resolvers  (2026-12-17) · Status: accepted
Decision: BR registers **approver resolvers** with core's approval engine: `office_in_charge`, `sub_division` (AEN, SAEN or either, per setting), `division` (DEN), `zone` (CE). Chains per document type are settings, with tiers by quantity or value. Store In-Charge and inspection enforcement are settings with a system default plus per-office overrides.
Consequences: Approval steps are never hardcoded in BR code.

### D-BR-013: Hind Siliguri through `@fontsource/hind-siliguri`  (2026-12-21) · Status: accepted
Decision: Add the npm package `@fontsource/hind-siliguri` (SIL OFL) and import its `bengali-` and `latin-` CSS for weights 400/500/600/700 in `frontend/src/theme/br/fonts.ts`. The mockup names this font; the package bundles the files so no CDN is used (air-gapped installs, same rule as SI's fonts).
Consequences: One new frontend dependency. Only the BR shell imports it, so SI's own pages keep Inter. Fallback stack: Noto Sans Bengali (already in SI), then system fonts.

### D-BR-014: BR shell is self-contained because core has no shell hook  (2026-12-21) · Status: accepted
Decision: SI's `ThemeProvider` has a fixed list of four themes and `router.tsx`, `App.tsx` and `i18n/index.ts` have no extension point. `BrShell` therefore wraps its own Ant Design `ConfigProvider` (`brAntdTheme()`), sets the mockup CSS variables on its own root, and registers its strings with `i18n.addResourceBundle`. SI's four themes stay untouched. Mounting `BrShell` in place of `AppShell` needed SI CR-107 (`editions/index.ts`): see `docs/change-requests/UPSTREAM-001.md`.

### D-BR-015: BR setting keys have at most three parts  (2026-12-21) · Status: accepted
Decision: Core's settings registry accepts keys of the form `module.name` or `module.kind.name`. Five keys of the module docs had four parts, so they use an underscore: `br.otp.login_enabled`, `br.otp.direct_out_enabled`, `br.otp.direct_out_recipient`, `br.enforce.inspection_transfer`, and `br.enforce.incharge_<txn>` (one key per transaction type, lower case). Approval chains are TEXT settings with comma-separated resolver names (a multi-choice setting sorts its values, which would lose the order). Per-office overrides of the enforcement switches stay in the `OfficeEnforcement` table (4.1).
Consequences: The module docs and prompts were updated to the new names.

### D-BR-016: Office key and core row rules (1.1)  (2026-12-21) · Status: accepted
Decision: Keys are `HQ`, `CE-{code}`, `DEN{n}-{code}`, `SUBDIV-{code}`, `SSAE/WAY-{code}`; an admin-added level uses `{LEVEL}-{code}`. The sub-division key is `SUBDIV-` (not `SAEN-`) because one sub-division office holds both AEN and SAEN roles. The DEN number `n` is a parameter of `create_office` (`den_number`) used only to build the key; it is not a column. The core org unit and warehouse code is the key without `/` (warehouse codes cannot hold `/`): `SSAEWAY-CML`. Level to org unit type: HQ to HQ, Zone to ZONE, Division to DIVISION, Sub-division to OFFICE, SSAE/WAY to DEPOT (the store warehouse is type DEPOT). Names are stored as the caller gives them (the seed passes full display names such as "SSAE/WAY Cumilla"); `br.office.display_template` is used by the organogram screens, not by the service. A PROPOSED office gets its core rows like any other (TBD (ask): whether a proposed store may take stock).
Consequences: DATABASE.md and D-BR-004 were updated.

### D-BR-017: Office roles and scope sit on core's role scope (1.3)  (2026-12-21) · Status: accepted
Decision: Scope is not stored or computed by BR. Each office role is a **core `Role`** plus a `BrRoleProfile` (the rule). `refresh_role_scope` writes the rule into the core role's **default scope**: ORG_UNIT on the office's unit when the role follows the tree (core looks the stores up live), otherwise a WAREHOUSES list worked out from the subtree plus extra offices minus excluded ones, re-worked by `on_office_tree_changed`. Core then answers `effective_scope()` for every BR endpoint, so BR and core can never disagree. `selectors.office_qs(user, org, permission)` reads that answer.
Why not assignment-level extras/excludes: core supports them only on a role assignment (a user), and 1.3 builds roles before users (1.4). A role-level list means one admin edit covers every holder.
Office writes (`create_office`, `update_office`, `move_office`, `deactivate_office`) call core's org-unit, warehouse and role services **as the system** (actor None). The endpoints check `br.org.manage` and the caller's scope first; core's own `warehouses.warehouse.create` style guards would otherwise ask every BR admin for core permissions. Role creation and edits made through the roles API pass the real actor, so core's "can't grant what you don't hold" guard applies.
Other choices: an office sits directly under the level above (`wrong_level`); role code `{post}-{display_code}`, a DEN uses its key; `REQ` holds only `br.stock.view` until the requisition prompts add `br.req.*`. Decided by the user: a requester may request an item from the mobile phone (PWA) or from the system (office app), so the requisition permissions go on `REQ` and are not limited to a channel; the map permissions come from the role's map flags; `br.role.name_pattern` is registered but not applied yet.
Consequences: a non-store office reached only through an explicit list is not itself "in scope" (only its stores are); the tree shows the offices core lists for `br.org.view`.

### D-BR-018: Mini HRM on BR's own tables; logins through the Keycloak adapter (1.4)  (2026-12-21) · Status: accepted
Decision: Employees, designations, sections and gangs are BR tables (`br_org_*`), not core's `accounts.Employee`, so BR fields (gang, office, mobile rules, OTP preference) need no core change. A login is made by BR itself: Keycloak user through SI's adapter, local user by `provision_user`, membership, role assignments, then the `SetPasswordNotifier` (the stand-in logs the link; 2.2 replaces it with the OTP service and builds the page that takes the signed token). Core's `create_user` is not used because it needs an e-mail and sends a Keycloak invite; a Mate has only a mobile.
Sign-in name: the e-mail before the `@` (core names have no `@`), else the mobile as `01XXXXXXXXX`. A person with no e-mail gets the placeholder `{username}@mobile.invalid` in Keycloak and the local user.
Permissions: `br.hrm.manage` does everything including logins, designations and the CSV import. `br.hrm.manage_own` covers employees, sections and gangs inside the holder's own scope only. SSAE does not hold it by default. Core guards that want core permissions are called as the system, like D-BR-017; BR checks the permission and the scope first.
Demo: the password of demo users is set directly in Keycloak only when `BR_DEMO_MODE` is on, from `SEED_DEMO_PASSWORD` or, with `DEBUG` on, the published `Demo@12345`. Passwords are never stored in BR tables.
Consequences: `docs/DATABASE.md`, `docs/API.md`, `docs/MANUALS.md` and `docs/modules/br_org.md` were updated.

### D-BR-019: One OTP service, a gate inside the authentication class, interim guard on the public routes (2.2)  (2026-12-21) · Status: accepted
Decision: `br_comms` makes, sends and checks every one-time code (`otp.py::OtpService`). Only an HMAC of the code is stored. The channel comes from `br.otp.channel`; for `user_choice` the employee's `otp_channel_pref` decides (no separate preference table). A missing address falls back to the other channel. Sends are limited per person or address (3 in 10 minutes, 60 s apart) and per client address (20 in 10 minutes) in the cache. Three failed challenges in a row lock the account (`OtpLock`) until an administrator unlocks it (`POST /br/users/<employee>/unlock-otp/`); the event `br.otp.locked` is published.
The gate is `OtpGatedAuthentication`, a subclass of core's `KeycloakJWTAuthentication` that BR sets as the default in `config/settings/br.py`: every API view, core's included, is behind it without editing core. It answers **403** `otp_required` (a 401 makes the web client sign out). A session is identified by the Keycloak `sid`; a new sign-in asks again. `/br/config/`, `/br/otp/*` and `/br/auth/*` are exempt. `BR_OTP_GATE` is the infrastructure switch; the user-visible switch is `br.otp.login_enabled`.
A wrong code is returned as a result, never raised, so nothing around the counter can undo it. Set password: the person asks by the e-mailed link token or by e-mail or mobile; the answer has the same shape for a person who does not exist; the code and the new password are sent together, and Keycloak refusing the password undoes the use of the code.
Interim: public routes cannot pass core's authz matrix (UPSTREAM-002), so the two set-password endpoints answer 401 unless the request carries `X-BR-Public: 1` or a token.
Consequences: sign-in names that have only a mobile get their codes by SMS (mock now). Demo users now have `{username}@pway.example` e-mail addresses (Mailpit shows their codes). The 1.4 logging notifier is replaced by `OtpSetPasswordNotifier` (link by e-mail or SMS, absolute address from `BR_PUBLIC_URL`).

### D-BR-020: BR keeps its own notification tables; code-registered catalogue; `emit()` inside the caller's transaction (2.3)  (2026-12-21) · Status: accepted
Decision: Core's notification engine (rules, templates, in-app notification, e-mail delivery log) has only IN_APP and EMAIL, recipients by role or user, and no resend. BR needs SMS, recipients by post and office scope, a matrix grid, and one log for all channels, so BR adds `MatrixCell`, `NotifyTemplate` and `Delivery` in `br_comms` and does not write core's tables (AGENTS.md: apps never write another app's models). Core's engine keeps serving core events.
The event catalogue lives in code (`register_event`), not in a table: a table would only copy it and could drift. Defaults are a JSON fixture applied at `migrate` that only creates missing cells, so an Admin's switch is never overwritten.
`emit()` writes the deliveries inside the caller's transaction (a rolled-back change tells nobody) and queues e-mail/SMS after commit. It never raises into the caller; failures are logged. A person reached by several recipient kinds gets one message per channel. A seventh recipient kind, SUBJECT, was added to the six of the prompt: "the person the event is about" (the new user, the person given a role).
Consequences: every module that emits registers its events (`notify/events.py`) and passes the ids its recipient kinds read (`approver_user_ids` etc.) until the approval engine integration provides them. The demo seed now sends `br.user.created` e-mails to Mailpit.

### D-BR-021: The BR bell shows BR messages and adds core's unread count; matrix saves are audited without a note box (2.4)  (2026-12-21) · Status: accepted
Decision: `layouts/br/BellDrawer.tsx` replaces core's bell in `BrShell`. Its number is BR unread (br_comms inbox, polled every 30 s) plus core's own unread count, so nothing core says is hidden; the drawer lists BR messages and "Other notifications" opens core's page. Two engines stay separate (D-BR-020); merging the lists would need a core change.
Matrix and wording changes write audit entries (`br_comms.matrix.changed`, `br_comms.template.changed`, `br_comms.template.reset`) with the old and new value. The prompt's "audit note" (free text on save) is not built: the audit log already says who, when and what; a note box can be added later without a migration.

### D-BR-022: Sensitive messages are not kept; a stranger cannot lock an account (phase 2 review)  (2026-12-22) · Status: accepted
Decision: (1) A sign-in code or set-password link is kept in no outbox once the system is not a demo: e-mail rows never keep the text (`sensitive=True`); the mock SMS outbox keeps it only while `BR_DEMO_MODE` is on, because the demo story reads the code there. (2) Only sign-in style codes count toward the 3-failed-challenges lock; set-password codes do not, because that flow is open to people who are not signed in (otherwise anyone who knew an e-mail address could lock that person out). A set-password flow is still limited by its own rate limits. (3) At most one open lock per account (database constraint, migration 0004); a locked account that asks again changes nothing and alerts nobody. (4) `manage.py br_otp_unlock <username>` exists for the case where every administrator is locked.

### D-BR-023: Allowed pools are core's ItemPool rows; BR adds no pool column (3.1)  (2026-12-22) · Status: accepted
Decision: `docs/DATABASE.md` first planned `allowed_pools` as a many-to-many on `BrItemProfile`. Core already has `inventory_itempool` (SI-CR-01) and the posting service refuses a pool the item is not allowed in (`pool_not_allowed`, bn and en). BR writes the list through core's `set_item_pools` and reads it back from there; a copy would drift. No row for an item still means every pool.
Reorder: the level is compared with what a store can issue in that pool (all grades, on hand less reserved, issuable statuses). "Below" is strictly less than the level. `ReorderCrossing` remembers the side so the event goes out once per crossing. The check runs after commit on core's `inventory.posted` event.
Masters: pools (IMP, SAR, CON, PET, RLF), grades (NEW, SH, US) and the eight units are made by the `item_masters` seed step through core's services. They are configuration, so the step records nothing and `seed_br_demo --reset` leaves them. The core default pool and grade (GENERAL, STANDARD) stay as they are; BR flows always name a pool.

### D-BR-027: Store policy is a set of pure functions; inspection override is the `transfer_receive` row; one chain function for all documents (4.1)  (2026-12-22) · Status: accepted
Decision: `br_store.policy` keeps the rules as pure functions (`pick`, `adjust_chain`, `evaluate`) with thin DB wrappers. An office's inspection answer is stored in `OfficeEnforcement` under txn type `transfer_receive` (not a posting type, so the In-Charge column is empty there). `chain_for(doc_type, office)` is the only place that applies the In-Charge switch to a chain; the prompt's `amount` argument is dropped because value tiers belong to issue limits (`check_line`) and the purchase chain (6.x). The per-office In-Charge override that 3.4 left open now works for opening stock. A warehouse-level setting was not used (core settings allow system and organization levels only).
Change from 3.4: a chain setting without `office_in_charge` now gets it as the first step while the store's In-Charge approval is on (before, 3.4 only removed it when off).
Consequences: Later flows (4.2 on) call `policy` and never read the switches themselves. Limits switched off are kept (`is_active`), overrides are deleted (audited).

### D-BR-026: Item master KPIs and drawer follow the data BR has, not the mockup's barcode and rate (audit phase 3)  (2026-12-22) · Status: accepted
BR items have no barcode and no stored last unit rate (the rate lives on the stock document line and the opening line). So the item master shows pool, sanction, papers and enabled counts instead of the mockup's "possible duplicates / barcode" tiles, and has no Rate column or barcode field. Pool names and colours follow the mockup (`Imprest Stock` ... `Relief Train Stock`). Revisit if BR asks for barcodes (TBD ask).

### D-BR-025: Opening stock approval: one engine document type, one workflow per store  (2026-12-22) · Status: accepted
Decision: (1) The document type is `br_opening` (core derives setting keys `workflow.<type>.…`, which allow only three parts, so a dotted `br.opening` is refused). (2) BR resolvers `office_in_charge`, `sub_division`, `division`, `zone` live in `br_org/approvals.py` and name the holders of SSAE, AEN/SAEN (per `br.approver.subdiv`), DEN and CE/ACE of the store's offices; the engine still keeps only people who hold `br.opening.approve` for the store, so a chain that names DEN or CE needs that permission on those roles (seeded roles do not have it). (3) The chain `br.chain.opening` becomes an engine workflow per store (`BR opening stock: <office key>`, condition: that warehouse), made or rewritten at submit. Per-store because Store In-Charge approval is a per-office switch: when it is off the chain starts at the next resolver. (4) Approval posts one core `OPENING` transaction (key `br-opening-<session>`) to the store's first active location, status AVAILABLE, with the pool, grade and unit rate of each line, then locks. (5) A send-back (engine "return") and a rejection both return the draft to the store with the comment.
Consequences: the per-office override of `br.enforce.incharge_opening` is read through the settings registry (system and organization levels today); the override table arrives with 4.1 and must be consulted in `chain_for`.

### D-BR-024: Clean-up works on groups; the item code is core's SKU; the raw file is packaged (3.2)  (2026-12-22) · Status: accepted
Decision: (1) The unit of review is a **group** (rows with the same clean name), so the decision, the edited name, pools and unit live on `CleanupGroup`; `CleanupRow` keeps each source line as it was. `DATABASE.md` had decision and decided_by on the row. (2) Items get core's own SKU, `PW-<GROUP>-00001` (five digits, from the category's SKU prefix `PW-RAIL`, `PW-FISH`, ...), not a separate number series `br.item_code`: core already makes a locked, unique counter and BR needs no second one. The item group (core category) is guessed from the name and can be changed in the item master. (3) Items need an English name in core; the list has only Bangla, so `name_en` is the Bangla name until someone enters one. (4) The raw list is packaged at `br_items/data/items-526-raw.tsv` (a test keeps it equal to `docs/data/`). (5) The fixture `fixtures/items_clean.json` is made by `export_clean_items --file`, i.e. from the rules, and says `approved: false`; replace it with `export_clean_items --batch <id>` once BR has approved a batch. Seeding it is skipped in the tests (`BR_SEED_ITEMS=False`). (6) Approval needs `br.items.manage` with an organization-wide scope and core's own item-create permission, because item master data is shared by every office.

### D-BR-028: Direct out is a core stock document plus a BR info row; each confirm re-checks the codes; one engine type per approval step (4.2)  (2026-12-22) · Status: accepted
Decision: (1) The lines live in a core `StockDocument` (kind STOCK_OUT) made through core's draft service with BR's own kind (permission `br.store.issue`, source type `br.direct_out`), so the document, its audit and its posting are core's; `BrIssueInfo` holds what BR adds and the stage. A draft holds its stock with core reservations (one per line) and the posting consumes them. (2) Two engine document types: `br_direct_out_incharge` (approve permission `br.store.approve`) and `br_direct_out_tier` (new permission `br.issue.approve`); a workflow per store and chain is rewritten at each submit, like opening stock (`chains.py`, uses core's `_write_steps`: see TODO S5). (3) The tier chain comes from the tiers reached by the worst line (x1.5 gives AEN/SAEN, x4 also DEN); `br.chain.over_limit` is the fallback for a limit with no tiers. The In-Charge never approves the over-limit step. (4) The challan number is taken at confirm (gap-free, inside the posting transaction), not at draft. (5) Core's `If-Match` is for browsers; BR passes the version it reads under its own row lock. (6) A split document keeps the same receiver and work; the child has its own approval, OTP and challan. (7) OTP cooldown is per document so that a keeper can issue twice within a minute. (8) A code that was right is remembered (`verified`) so a wrong second code does not burn the first person's code.
Consequences: 4.3 builds the wizard on these endpoints; 4.5 (damage) and 5.x reuse `chains.ensure_workflow`. Recovery expectations are stored only; the recovery link arrives with 4.4/4.6.

### D-BR-029: Stock in is a core stock-in document plus `BrReceiptInfo`; one In-Charge switch for all kinds; recovery is a link, not a state (4.4)  (2026-12-22) · Status: accepted
Decision: (1) The lines live in a core STOCK_IN document with BR's own permission `br.store.receive` and source type `br.stock_in`; `BrReceiptInfo` holds the kind, stage, source batch, PR number and the linked issue. (2) The store's `DIRECT_IN` In-Charge switch governs every kind (the prompt names it only for direct); the TXN list has no per-kind switch. (3) A recovered receipt is linked to the issue by `RecoveryLink` (made at posting); the issue's badge is computed from posted links, never stored. (4) Papers use core's attachments with a BR owner type, and are required for the PR and sourced kinds.
Why: no ledger writes of our own, one approval pattern as in D-BR-028, and the badge cannot drift from the real receipts.
Consequences: 5.3 registers a hook to move PR lines; 4.6 reuses `RecoveryLink` for the recovered tab.

### D-BR-030: Requisitions stay core's; BR adds a profile; the receiving place is made pickable; forward = engine delegation (4.5)  (2026-12-22) · Status: accepted
Decision: (1) The requisition, approval, hold and issue use core's services unchanged; BR adds `BrReqInfo`, `BrReqIssue` and `BrReturn` and gives BR roles core's requisition permissions. (2) Core holds only from pickable places and BR stock lands in the receiving place, so the first requisition sent from a store makes that place pickable (core service call, no ledger write). (3) "Forward up" is core's delegation to the sub-division approver, so `workflow.allow_delegation` is on in the BR seed (organization wide). (4) The return limit is counted from `BrReturn`, not by writing core's `returned_base_qty`. (5) Collection: the code is BR's OTP; core's handover record is then made through its private `fulfilment._confirm` (no public call accepts a code BR checked).
Consequences: UPSTREAM request wanted for a public handover call (TODO). Requisition number and challan number are separate series.

### D-BR-031: Damage blocks first and writes off on approval; one permission for the whole damage chain (4.6)  (2026-12-22) · Status: accepted
Decision: (1) A damage report posts a status change to DAMAGED at once (BLOCKED state, nobody can issue it) and the write-off is a second core document posted on approval; rejection posts the reverse status change. (2) Core's engine gives a document type one approve permission, and the chain mixes In-Charge and sub-division, so a new permission `br.damage.approve` is held by all approving posts. (3) The follow-up documents are posted as the person who reported, because the approver does not hold stock rights.
Consequences: audit shows the approver on the `br_store.damage.*` entries and the keeper on the core documents.

### D-BR-032: Physical audit posts one core adjustment against a frozen snapshot (4.7)  (2026-12-22) · Status: accepted
Decision: the sheet keeps the system quantity from the start and the posting is `counted - snapshot` per changed line, as one core adjustment (reason COUNT_CORRECTION) after the chain approves; stock that moved meanwhile is flagged, not silently netted. Two permissions: `br.audit.run` (count, send) and `br.audit.approve`. The adjustment is posted as the person who started the count, as with damage (D-BR-031).
Consequences: if stock moved, a shortage larger than free stock fails at approval (the approval stays open) and the count should be redone. Core's AUDIT_ADJUSTMENT transaction type is not used because core's adjustment document posts as ADJUSTMENT.

### D-BR-033: The BR approvals inbox is a view over core's inbox; the stock view applies the grade factor (4.8)  (2026-12-22) · Status: accepted
Decision: no BR approval table. The inbox reads core's pending steps for the caller and answers through the engine, so every BR document type (current and later) shows up without new code. The grade `value_factor` that core ignores is applied to the displayed value only; posted values are unchanged.
Consequences: a type that wants a richer detail line adds a case in `selectors_inbox._detail`.

### D-BR-034: Phase 4 audit deviations (2026-12-22) · Status: accepted
(1) The pool move form is a tab of `/br/returns`, not a row action of the current stock page (4.6): the stock page is a read view; the row action is listed in TODO for a later prompt. (2) Requisition reads and acts use core's `workflow_selectors.requisitions` (reach by role scope) instead of `br_org.selectors.office_qs` (4.5): the behaviour is the same and tested (404 for another store); creating uses `office_qs`. (3) The approvals inbox waiting time counts from the last reminder or update (4.8): a step start time is not stored by core. (4) The approvals menu entry sits in the daily group, not Monitoring as in the mockup (4.8), because every role uses it.

### D-BR-035: Transfers run through core's transfer service as the officer who orders (2026-12-22) · Status: accepted
Context: core's `inventory.services.transfers` checks fixed permissions (`inventory.transfer.create/approve/dispatch/receive`, and `inventory.adjustment.post` for a write-off) on the acting user; core cannot be edited and, unlike `drafts` kinds, has no permission override.
Decision: BR role templates carry those core codes: AEN, SAEN and DEN get `create`, `approve` and `adjustment.post` (their reach covers both stores), the SSAE and SK get `dispatch` and `receive` at their own store. The shortage write-off is posted as the officer who ordered, not as the approver.
Consequences: the same people can use core's own transfer screens; existing databases need the role re-seed. If BR does not want AEN to hold `adjustment.post`, an UPSTREAM request for a permission override on core transfers is needed (TODO review 5).

### D-BR-036: Purchase requisition links to stock in through two hooks, and a DEN close permission (2026-12-22) · Status: accepted
Decision: `br_store.hooks` gets a second registry, `register_receipt_check`, called when an AGAINST_PR receipt is written (so a wrong PR number, a closed PR or a line over the approved remainder is refused before anything is posted); the existing `register_receipt_hook` updates the PR when the receipt is posted. `br_purchase` registers both, so `br_store` never imports it. A new permission `br.pr.close` (DEN) lets the DEN close or cancel an approved requisition.
Consequences: a stock-in against a PR now needs a real, open PR of the same store; the old free-text number no longer works (the 4.4 TODO item is done).

### D-BR-037: BR posts transfer dispatch, receive and write-off itself, as a system actor (2026-12-22) · Status: accepted
Decision: SK and SSAE no longer hold the core permissions `inventory.transfer.dispatch` and `.receive` (this replaces the store-staff part of D-BR-035). `br_org.services.system_actor()` is an internal user (`br-system`, no Keycloak account, cannot sign in) that BR's transfer service posts the core dispatch, receive, return and write-off as, after BR's own checks. BR's own audit still records the real person.
Why: core's own routes let a keeper dispatch or receive a BR transfer directly and skip the In-Charge release, challan, inspection and shortage chain. Core cannot be changed in this repo.
Consequences: the core audit trail names `br-system` for these steps; the BR audit (`br_transfer.*`) names the person. Run `br_sync_roles --prune` on an existing install.

### D-BR-038: Inspection approver from master settings, refused goods return to the source (2026-12-22) · Status: accepted
Decision: (1) A transfer inspection report is approved by a holder of `br.transfer.inspect_approve` (AEN, SAEN, DEN templates) whose post is in the master setting `br.transfer.inspect_approver_posts` (default `AEN,SAEN`); the writer of the report never approves it. (2) What the inspection refuses (sent less accepted) is returned to the source store with core `RETURN` and needs no write-off; only a shortage inside the accepted quantity (accepted less received) goes up the damage chain. The order ends `RETURNED` when nothing was received and everything was returned.
Why: user decisions of 2026-12-22.

### D-BR-039: Decisions taken on the open questions (2026-12-22) · Status: accepted
1. A purchase requisition has no Store In-Charge step by default; the chain is the master setting `br.chain.pr`, so BR can add one without code.
2. `br.settings.manage` is in the DEN template (limits and switches of the division's stores, within scope); the admin can grant it to others.
3. No BR role template holds `inventory.transfer.*` or `inventory.adjustment.post` any more: BR posts every core transfer step (create, approve, dispatch, receive, return, write-off, cancel) as the system actor after its own checks (extends D-BR-037; supersedes the role part of D-BR-035).
4. Outside demo mode the SMS outbox needs whole-organisation reach (it shows every office's messages).
5. Still open and left as TBD (needs BR or core): the sample wording of the transfer order, the BR approval of the item mapping, a public core call for collecting one requisition issue (UPSTREAM), the `/br/set-password` page (UPSTREAM-002).

### D-BR-040: Challan verification page and QR (6.1) · Status: accepted
The QR points to `/api/v1/br/verify/challan/<code>/`, not `/v/challan/<code>`. A route outside `api/v1/` needs an edit to core's authz test (the public set is fixed) and to nginx; this path is already proxied. The code (`<number>.<HMAC>`) is the credential, so nothing is stored and a guessed number opens nothing. QR images use `segno` (already a dependency).

### D-BR-041: Monthly return papers ride with the mail, and the month lock is a posted hook (6.3) · Status: accepted
1. The PDF and Excel are not stored. `br_comms.notify.services.register_attachments(ref_type, provider)` lets a record build its attachments when its delivery is sent (a retry builds them again). The monthly return registers one for `br_reports.return`.
2. The re-open approval type is `br_return_reopen` (core registers a setting per type code, and a code with dots is refused).
3. The month lock is core's `on_posted` hook (raising rolls the posting back) plus a check on stock-in `received_on`. Core has no pre-posting validator and always dates a posting now, so a real "period lock" for core paths would need a core hook: not requested yet, see TODO (6.3).

### D-BR-042: Word export written by hand, no python-docx (6.4) · Status: accepted
Every report exports to PDF, Excel and Word. Core has no Word exporter and `python-docx` would be a new dependency. A report is one table with a title, so `br_reports/export.py` writes a minimal WordprocessingML package (a table, Nirmala UI, A4 landscape) with `zipfile`. If BR later wants styled Word letters, add `python-docx` then with its own entry.

### D-BR-043: Printed papers are built as HTML in code; verification codes use `SECRET_KEY` (6.1, 6.2) · Status: accepted
1. The challan, gate pass and B.R.E/1730 are built as HTML strings in `challan.py` and `bre_render.py` and turned into PDF by WeasyPrint, not as template files. The papers are small, the Bangla wording sits next to the data, and one function serves the PDF and the preview. A later change to template files is possible without a data change.
2. The code on a QR is `<number>.<12 hex of an HMAC of the number>`. The key is Django's `SECRET_KEY`, so **rotating it invalidates every printed QR**. A separate key was not added: BR has one deployment, and the secret is already managed. If BR ever needs to rotate `SECRET_KEY` without breaking printed papers, add `BR_VERIFY_KEY` and accept both.
3. The public verification page prints the number, date, issuing office, receiving office (transfers only) and the item count. It never prints a person's name.

## D-BR-044: dashboard values use the grade's value factor and the same selector as the reports
- **Context:** 7.1 must show numbers equal to the report totals. The module doc named the setting `br.value.grade_factor` for valuation, while `stock_view` (and so every stock report) uses `StockGrade.value_factor`.
- **Decision:** the dashboard tiles call `br_store.selectors_stock.stock_view` and so use the grade's `value_factor`. The setting `br.value.grade_factor` stays registered but the tiles do not read it. Trends come from `DailySnapshot`, which applies the same factors when it is written.
- **Consequence:** the stock value and the line count equal the current-stock report's total; the other tiles open the report that explains them (a below-reorder or out-of-stock tile opens the reorder report, which lists both; a transfer tile opens the transfer report) without every filter applied yet, see TODO "Left TBD (review 7)". If BR wants the setting to rule, `stock_view` has to read it (one place) and the snapshots must be rebuilt.

## D-BR-045: dashboard charts are drawn as small SVG, not with echarts
- **Context:** 7.2 says to use the chart library Smart Inventory already uses. SI ships `echarts` but its shared `EChart` component (core, `features/analytics`) registers bar charts only, and core files cannot be edited here.
- **Decision:** the trend bars, donut and horizontal bars are small SVG components in `features/br-dash/charts.tsx`, like the mockup, coloured with the BR token variables. No library is added.
- **Consequence:** no tooltips beyond the SVG `title`. If richer charts are wanted, either ask for an UPSTREAM change to `EChart` (line and pie) or register echarts in a BR component.

## D-BR-046: map attachments use core's attachments; map data files are copied into the app
- **Context:** DATABASE.md planned a `br_map_attachment` table. Core already has `files.Attachment` with registered owner types, upload and download rules.
- **Decision:** no BR table; `br_map.station|segment|line|place` are registered owner types (`view_permission=br.map.view`, no org unit). The import files are copied to `apps/br_map/data/` (the container does not mount `docs/`), like the organogram, and a test keeps the copies equal.
- **Consequence:** attachment rights follow core (an org-level record is reachable with an organization-wide scope). Segments keep their ids across imports so attachments stay attached.

## D-BR-047: map dependencies `maplibre-gl` and `pmtiles`  (2026-12-23) · Status: accepted
- **Context:** D-BR-009 chose a self-hosted base map. The browser needs a renderer and a reader for the single-file tile archive.
- **Decision:** add `maplibre-gl` (BSD-3, WebGL vector map) and `pmtiles` (BSD-3, protocol for HTTP range reads of `.pmtiles`) to `frontend/package.json`. The style is hand-written (`features/br-map/style/baseStyle.ts`) with the colours of the 8.2 prompt, so no Protomaps style package is added. Nothing is fetched from another origin.
- **Consequence:** the map code is a separate chunk (loaded with the map screen in 8.3). Labels need glyph files, which are left out for now (Left TBD 8.2): no new fonts without an approved decision.

## D-BR-048: owner decisions for phases 0 to 8 (2026-12-24) · Status: accepted
The owner answered 22 open questions. Each is applied as the sub-list says; items that need a core change point at `UPSTREAM-BUNDLE.md`.
1. **PROPOSED stores** may not take stock (receive, issue, transfer) until PILOTED or ACTIVE; the refusal says so.
2. **Gang km** `298/1` means km 298 plus kilometre post 1 (1/10 km), stored `298.100`. Show it back as `298/1`; accept both forms when typing.
3. **OTP on logout:** signing out clears the person's OTP session rows.
4. **Set-password link:** until UPSTREAM-002 is applied the message points to "Forgot password" on the sign-in page, never to `/br/set-password/<token>`.
5. **Item code** stays core's `PW-<GROUP>-<5 digits>`; the module rule is corrected (D-BR-024).
6. **`items_clean.json`** (approved:false) is still seeded for the demo, `import_fixture` refuses an unapproved file on any database that is not a demo seed, and the seed prints a note.
7. **Limit counting:** a month's use counts posted direct issues, posted issues against requisitions and open documents (READY or waiting for approval) of that store. Transfers out do not count.
8. **Mixed issue document:** unchanged. The In-Charge approves the whole document; only over-limit lines then go up the tier chain.
9. **In-Charge on receipts:** one switch per receipt kind (system default plus office override); the defaults keep today's behaviour (on).
10. **Keeper raises a requisition for a requester** with the new permission `br.req.raise_for` (SK, SSAE). Both people are recorded and the requester is told.
11. **Challan signers** are the people who acted (keeper who issued, In-Charge who approved, else the office's In-Charge). The transfer order text and gate pass keep the built-in wording until BR sends samples; the text is a master setting.
12. **Consumption** = issued minus recovered. Damage is its own column; transfers out are excluded.
13. **Report schedules:** Admin (and a DEN for their division) may set a schedule for a named person; a schedule whose owner lost the right or was deactivated is switched off and listed.
14. **Monthly return check:** besides negative closing balances, the keeper's check refuses an opening balance that differs from last month's closing and documents still open in the month.
15. **Who owes a return:** ACTIVE and PILOTED stores. PROPOSED stores are left out of "returns in x of N".
16. **Grade value factor:** the master setting `br.value.grade_factor` rules; the grade's `value_factor` is only the fallback. Supersedes D-BR-044 point 2.
17. **Dashboard:** unknown usernames count in failed sign-ins (shown separately); a person's cached tiles are cleared when a posting, approval or return changes numbers.
18. **Dashboard deferrals** (six-variant screenshots, sparklines, HQ stores table) are scheduled in phase 10.
19. **Map contacts:** outside scope a viewer sees name, post and the office's official phone and email; personal mobile and email only in scope or with `br.hrm.manage`; user id only with `br.hrm.manage`.
20. **Remove on map:** places and stations get an `active` flag (soft hide, audited, restorable); a station used by a line or an office cannot be hidden.
21. **Map labels** stay DOM labels. With a big OSM import only our own stations are labelled. No font or glyph decision is needed.
22. **UPSTREAM-002, 004 to 009** are approved by the owner. `docs/change-requests/UPSTREAM-BUNDLE.md` holds the patches for the Smart Inventory repo; BR keeps its workarounds until `git merge upstream/master` brings them.

## D-BR-049: a stock count is started by the Store Keeper (2026-12-24)
The approval engine never lets the author of a document approve it. A count started by the Store In-Charge therefore has no one left at step 1 and cannot be sent. **Decision (owner, option A):** keep the rule; do not make an exception for counts. Sending such a count now answers 400 `starter_cannot_approve` with a message that says the Store Keeper must start and send the count, and the In-Charge and AEN approve it. The count stays open (nothing half-sent). Test: `test_an_engine_refusal_with_nobody_to_approve_is_explained_and_leaves_the_count_open`.

## D-BR-050: the seven approved core requests are built and merged (2026-12-24)
UPSTREAM-002, 004 to 009 were made in the Smart Inventory repo as CR-108 (branch `cr/108-br-upstream-bundle`, merged to its master together with CR-107) and arrived here with `git merge upstream/master`. BR removed its workarounds: `design.ensure_workflow` replaces the private `_write_steps` (opening stock and store chains); `fulfilment.confirm_issue` marks only the chosen issue collected (before, one code marked every issue of a requisition); the set-password routes are public on purpose (no `X-BR-Public` header; `PUBLIC` in `tests/authz/edition_matrix.py`) and `SetPasswordPage` is mounted at `/br/set-password[/<token>]`; the password is set through the adapter's `set_password`; map owners are readable by every holder of the map view right and need `br.map.edit` to add a file; the opening session refuses new papers once LOCKED; the challan and gate pass are also registered as core print templates; `maps.conf` moved to `deploy/extra-nginx/`. Not built: "skip steps an administrator customised" (needs a model flag). The set-password e-mail and SMS still point to the sign-in page ("Forgot password"); pointing them at the new page is a wording decision for BR.


## D-BR-051: three limit and receipt rules decided by the owner (2026-12-24)
1. **Open documents count in the month's limit** and **requisition issues are checked against the same limits** (already built, D-BR-048 (7)).
2. **A pool limit is checked for the whole document:** the quantity and value of every line governed by one pool row are added up and compared with that row (`services_out.line_checks`). Item rows still check per item.
3. **Stock in against a PR may arrive in another category than the PR line** when the keeper types a reason (`header.pool_reason`, kept in `BrReceiptInfo.note`). Without a reason the draft answers `pool_differs`. The quantity counts on the PR line of that item (one such line only). An item that is not on the PR is still `not_on_pr`. Grade is not part of a PR line and is never checked.
4. **A count sheet only warns** when stock moved while counting; items are not blocked (D-BR-049 keeps the author rule).
5. **Unknown usernames in failed sign-ins** are shown as their own tile (already built, D-BR-047 (17)).

## D-BR-052: shortage resubmit and jurisdiction audit (2026-12-24)
1. **A refused shortage write-off can be resubmitted** by the receiving store with a new reason (`POST /br/transfer-orders/{id}/shortage-resubmit/`, 409 while a request is waiting or once the order left SHORTAGE). A separate "send back to the source" action was not built: nothing is left to return when goods are missing.
2. **The jurisdiction editor writes one audit row per range** added (`br_map.jurisdiction.range_added`) or removed (`range_removed`), next to the whole-line row. **Gaps are allowed** and reported: `GET /br/map/lines/{code}/` has `gaps` (km stretches with no store) and the editor shows a note.

## D-BR-053: job hours are master settings (2026-12-24)
Beat wakes `br_reports.monthly_return_daily` and `br_reports.dispatch_scheduled` every hour; each job works only in the Dhaka hour given by `br.jobs.return_hour` (default 6) or `br.jobs.report_hour` (default 7) and otherwise returns `{"skipped": 1}`. A per-schedule time of day was not built.

## D-BR-054: returns from a direct stock out (2026-12-24)
Unused material can come back against the **challan** of a direct stock out (`BrReturn.issue` + `item`, `requisition` and `line` null; a check constraint demands one source or the other, migration `br_store 0007`). Cap: issued less already returned, per item; the stock goes to RETURNED in the category it left, like a requisition return. **The Bangla return voucher is not built:** no BR paper form for it is in `docs/`; TBD (ask BR for the form and its number series).

## D-BR-055: read-only transfer view for the monitoring posts (2026-12-24)
New permission `br.transfer.view`, given to the `_MONITOR` templates (DG, ADG, CE, ACE, DEN, AEN, SAEN). It opens the transfer list and detail inside the person's office reach, adds a "Store-to-Store Transfer" menu entry (hidden for those who can order), and gives no action. Existing roles get it when their template is re-applied. The organogram keeps one AEN/SAEN box: the mockup names the office "AEN / SAEN" too.

## D-BR-056: stock in has a list, a detail drawer and a Bangla receipt (2026-12-24)
`/br/in/list` lists the receipts of the stores the person receives into (filter by status), opens one with its lines and papers, and prints the **receipt** of a posted one through core's print route `GET /api/v1/documents/stock_in/{id}/print/receipt/` (BR template `stock_in/receipt`; any other office or an unposted receipt is 404). **The layout of the receipt is our proposal** (same engine as the challan: title "মাল প্রাপ্তির রসিদ", receipt number, date, sender, lines with category and condition, papers, keeper and In-Charge signature lines, no QR code because there is no public verification page for it). No BR form for it is on file; TBD (ask BR to confirm or replace it).

## D-BR-057: the dashboard trend is in taka and nets reversals (2026-12-24)
`DailySnapshot` gets `receipts_value` and `issues_value` (migration `br_dash 0003`). The trend bars add these, not quantities, because quantities of different units cannot be added. Transactions that were reversed (`reversed_by` set) are left out of the day's receipts and issues and of "most used"; their reversal is not an issue or a receipt either, so both vanish. "Most used" stays by quantity: one item has one base unit. Days snapshotted before this change have value 0 until the backfill runs again (`services.backfill`, or the nightly catch-up for the last 7 days).

## D-BR-058: item Excel import with the BR columns (2026-12-24)
Built in BR, no core change: `POST /br/items/import/` reads a sheet with `name_bn, name_en, unit, group, pools, gauge, rail_section, reorder_level`, validates every row, and only then makes the items through `services_master.create_item` (same similar-name rule and audit) and sets the default reorder level for each listed pool. A blank pool means **Imprest** (`IMP`), a blank unit `NOS`, a blank group `MISC`. Any wrong row, or an item that already exists, stops the whole file. Core's own Excel import stays on its page. Core's default pool/grade for lines that name none (GENERAL/STANDARD) stays core's: BR sets pool and grade on every line it posts, so no core change is needed.

## D-BR-059: unsent forms are kept on the server (2026-12-24)
The browser autosave of the direct stock out form is also saved to the server as `BrFormDraft` (one row per person and key, JSON up to 64 KB, `br_store 0008`) and read once when the form opens on a browser that has nothing typed. It is **not** a core draft document: a core draft holds stock back at once, and an abandoned autosave would block real stock. The server re-checks everything when the form is sent; the draft is deleted then. Only the owner reads or writes it. Other forms can use the same endpoint with their own key.

## D-BR-060: roles of all offices in one list (2026-12-24)
The Roles tab of the Users page gets an "All offices" choice. It calls `GET /br/roles/`, which lists the role profiles of every office the caller's `br.roles.manage` scope reaches (never other offices); the table adds an Office column. Editing is unchanged: one role at a time, through its own office. No model change.

## D-BR-061: "My messages" in the user menu (2026-12-24)
Instead of showing the mock SMS outbox to everyone in demo mode (it holds every number's messages), the user menu gets **My messages** (`/br/messages`): `GET /br/notify/mine/` lists the person's own `Delivery` rows on every channel (in-app, e-mail, SMS, push) with status and body, never anyone else's. The mock SMS outbox page stays for demo mode and `br.notify.log`. No model change.

## D-BR-062: pick a post instead of typing it (2026-12-24)
`GET /br/role-templates/` (and `GET /br/notify/posts/` for the matrix admin) list the posts the active role templates define, one row per post. The New role dialog now picks from it, and the notification matrix has an "Add post row" bar (event, post, then the row's three channel cells are saved off, so it appears). Only events that already list an `OFFICE_POST` row accept a new post row, as before. No model change.

## D-BR-063: three small closes (2026-12-24)
1. **OTP on deactivation:** switching a user off (`is_active=False`) revokes every verified sign-in session and its cached flag at once (a `post_save` signal in `br_comms`).
2. **Station popup:** a station that is no store's own `station_code` shows the store whose jurisdiction range covers the station's km on a line (the mockup's "store of the adjacent segment").
3. **Verification page:** the public challan check page is themed (BR green bar, card) with the same facts; it stays one plain page with no script.

## D-BR-064: branded e-mail layout and grade change in a pool move (2026-12-24)
1. **E-mail:** the HTML copy of a notification mail now has the BR layout (green header with the bilingual name, the escaped message, a footer). Inline styles only, with colours already in the theme. Attachments for `br.return.submitted` stay as built in 6.3.
2. **Pool move:** `to_grade` (optional) lets one move also change the condition (New to S/H to U/S). It must differ from the source when the pool is the same. Core already supports it on the line. The Returns screen has a "New condition (optional)" box.

## D-BR-065: known limits accepted for v1.0 (2026-12-24)
Thirty-two items in `TODO.md` were notes about limits that have a workable answer today, not defects: for example the stock view built in memory (fine for a few thousand rows per scope), limits shown per store, papers not typed by slot, the second forwarding of a requisition, the 500-row preview, one sheet per pool in Excel, lot/serial items not counted in a count sheet, no per-user profile page, jsdom tests with a fake map. They moved to a `[limit]` section marked `[~]`, with their text kept. They are not open work: reopen one if BR asks or if real data shows a problem (the stock view and dashboard query cost are the two to watch with the full 49-store data).

## D-BR-066: one open count per store and category; item master needs an organization-wide role (2026-12-24)
1. **Open audit:** two partial unique indexes (`br_audit_one_open_pool`, `br_audit_one_open_all`, migration `br_store 0009`) allow one COUNTING sheet per store and category and one for the whole store; the service still checks COUNTING and WAITING first, and a race that reaches the index answers the same `open_exists` error. No demo store had a duplicate.
2. **Item master roles:** creating or importing items needs `br.items.manage` **and** an organization-wide scope (`scope_too_narrow` otherwise). That is by design: the item master is shared by all stores. The HQ store cell and the admin hold it; a sub-division role does not. A test pins it. The core item permission is not involved because BR makes items through its own service.

## D-BR-067: daily jobs catch up; Returns and Damaged tiles (2026-12-24)
1. The monthly-return job and the scheduled-report job run once a day: in their master-setting hour, or at any later hour that day if that wake was missed (a cache flag per job and day stops a second run; a lost cache can run a job twice, which is safe: schedules check `last_sent_on`, and drafts/reminders are idempotent).
2. The dashboard tile row has **Returns** (`br.store.receive`) and **Damaged** (`br.store.damage`).

## D-BR-068: audit tail narrowed by org unit; filters bar kept global (2026-12-24)
1. The dashboard's "latest audit" list shows what the core log screen shows to that person: with `audit.log.view` over only some org units, only actions by people of those units (core's `visible_person_ids`); an organization-wide holder sees all.
2. The Reports page keeps one global filters bar. A filter a report does not use is ignored by the server (each report lists the filters it reads in the catalogue), so showing it is harmless. Moved to the accepted limits.

## D-BR-069: dashboard query cost and tile links (2026-12-25)
1. `trend` sums receipts and issues per month in SQL (`TruncMonth` + `Sum`) and reads back only the last state row of each store and month (`DISTINCT ON`), instead of loading every daily snapshot into Python. Same figures (the existing trend tests pass).
2. `dead_stock` can take the stock rows the dashboard already read (`stock_rows=`), so the HQ dashboard reads the stock view once.
3. Tile links: below-reorder opens `state=below`, out-of-stock `state=out`, in-transit `stage=IN_TRANSIT`. The reports API takes `state` and `stage`; the Reports page reads them from the link. A test pins that each tile opens exactly the number of rows it counts.

## D-BR-070: station names compared without "Station" / "Junction" (2026-12-25)
Importing the real OpenStreetMap export (436 stations, 2,659 ways, Overpass, ODbL) matched only 32 of our 86 stations because OSM names carry words such as "Railway Station" and "Junction" ("Bogura Railway Station" is our "Bogura"). `_norm` in `br_map/sources.py` now drops a trailing station/junction/halt/bypass phrase before comparing, and keeps the word if nothing else is left. Matches rose to 60 and straight-line segments fell from 24 to 19. The rest of ours are demo-only places or spelled differently; the import report lists the unmatched OSM names for BR to map by hand. The data came from the demo database run only; no OSM or PMTiles file is committed.
Also found in the browser at 360 px: the header row was 524 px wide, so every page scrolled sideways. At 600 px and below the search box is hidden (the phone app has its own) and the gaps shrink; the content area scrolls a wide table inside itself.

## D-BR-071: where the sanctioned stock comes from (2026-12-25)
The user chose: an item field plus Excel import. The field already existed (item default and per-store value, store wins). The item Excel import now has an optional ninth column `sanction_scale`; files from the old template (eight columns) still work. `seed_demo_stock` gives the demo items a demo sanction of 6000. BR's real figures are loaded through the item screen or the import; they are a BR input, not invented here.

## D-BR-072: report fixture tests, the entitlement fix and a private test database (2026-12-25)
1. The Entitlement report read `requisition.entitlement`, which does not exist (the data is on each requisition line); it crashed on any real row. It now reads the lines. A data-backed test pins it.
2. New data-backed tests: requisition reports, receipt reports, B.R.E/1730 with several items/pools/grades, locked-month stock-in, other-office refusals, the re-open answered in the Approvals inbox, and a query-count test for the dashboard.
3. `make test-own DB=name T=...` runs pytest in its own database. Only the backend container gets another `DATABASE_URL`: setting `POSTGRES_DB` for `docker compose run` made compose recreate the postgres container, so do not do that.

## D-BR-073: five open notes closed as known limits (2026-12-25, recommended option)
1. **Editing a PR draft replaces its lines** (review 5 N1): a draft is not a business record until it is submitted; the audit log keeps the saves. Submitted PRs never lose lines.
2. **A report mail is built when it leaves the queue** (6.6): a retry builds it again from current data. Preferred over sending an old copy.
3. **OTP verify has no extra limit** (audit 2): each code allows 5 tries and a person gets 3 codes per 10 minutes, so at most 15 tries per 10 minutes.
4. **A transfer put back from transit in the snapshots** (7.1) needs a core return-from-transit flow that BR does not have; the dashboard code counts the positive leg as a receipt on purpose. No test until that flow exists.
5. **Snapshot `below_reorder` / `out_of_stock` history** (7.1): past reservations cannot be rebuilt, so old days may differ from what the screen showed. No widget reads these columns.
Also done: the inbox reads detail lines per type (query test), the requisition list has a search box and a "came by" filter, a counted sheet prints its counts.

## D-BR-074: forward twice, merge into any item, change group and unit (2026-12-25)
The user chose the recommended option for each.
1. **Forward up one level at a time.** The Store In-Charge forwards to the sub-division (AEN/SAEN); an AEN/SAEN may forward once more to the division (DEN). Same approval engine, same switch (`workflow.allow_delegation`), recorded in the audit log. `forward_targets` returns the level above the caller.
2. **Merge into any item.** The item clean-up review has a search box to pick any item as the merge target (not only the identical-name suggestion). A target counted in another unit is refused (`unit_mismatch`); merging adds pools and old spellings and moves no stock.
3. **Item group and unit can be edited.** `PATCH /br/items/{id}/classification/`: the group any time, the unit only while the item has no stock movements (core's rule `locked_after_movements`). Needs `br.items.manage` with an organization-wide scope.

## D-BR-075: dead stock counts only issues and transfers out (2026-12-25)
The user chose the recommended option.
1. **What counts as moving:** a posted issue or a transfer dispatch out of the store, per store, item, pool and grade. A receipt, a count adjustment, a pool or grade move and a write-off do not. Before this, any ledger entry reset the clock.
2. **Never left:** the idle time runs from the line's first ledger entry, so fresh stock is not reported as dead.
3. **Reversed issue:** does not count, because the stock came back (our reading of the rule, not asked separately).
The limit stays `br.dead_stock.months`. The dashboard tile uses the same function. `make test-own` now starts postgres when the stack is down.

## D-BR-076: stock overview subtotals per division and zone (2026-12-25)
The user chose the recommended option.
1. The Stock overview keeps one row per store and adds a bold "উপমোট" row after each division (DEN) and each zone, on screen and in PDF, Excel and Word. The grand total counts each store once; the row count leaves subtotals out.
2. A subtotal is shown only for an office in the user's own scope: a DEN gets the division's subtotal but no zone figure, because it would hold only that division's stores.
3. With an office filter, a subtotal is the sum of the stores listed.
4. A report row with `subtotal: True` is the general marker; any other report may use it.

## D-BR-077: a document reversed in its own month is left off the B.R.E/1730 (2026-12-25)
The user chose the recommended option.
1. When a document and its reversal fall in the same month, the monthly return prints neither: they cancel to nothing and the balance is unchanged.
2. A reversal of an earlier month's document still prints in the month it was made. The earlier return is already sent and does not change, and the later month's balance needs the entry.
3. Only the return is affected. The ledger and the transaction reports still list both.

## D-BR-078: stock with no cost under a value limit needs approval (2026-12-25)
The user chose the recommended option.
1. A direct stock out line whose stock has no cost, under a limit that has a value (per issue or per month), goes up the approval chain with the reason `cost_unknown`. It goes to the first tier; a quantity excess can still add more tiers. A limit with quantities only is not affected.
2. Only the line without cost is held back; priced lines on the same document go on (BR rule 5).
3. The issue screen says the cost is not known before sending, the document's checks carry `reason`, and the approver's inbox line names the item.
4. "No cost" means the store's balance has a value of zero or less, so material booked at zero (for example recovered) counts as unknown too.

## D-BR-079: pool and grade moves have their own columns in the stock register (2026-12-25)
The user chose the recommended option. The Stock register shows "পুল পরিবর্তন (জমা)" and "পুল পরিবর্তন (বাদ)" for a pool or grade move inside the store. "Other" in and out keep transfers, count adjustments and reversals. Opening stock posted inside the period still counts as opening.

## D-BR-080: the DEN may approve opening stock (2026-12-25)
The user chose the recommended option. The DEN role template holds `br.opening.approve`, so a chain `br.chain.opening` that names `division` finds the DEN, for the stores of the own division. The default chain is unchanged. The CE and ACE do not get the right: a chain that names `zone` still finds nobody. Holding the right also lets the DEN see the opening figures of those stores. Existing roles get it with `br_sync_roles`. This changes point (2) of D-BR-025.

## D-BR-081: autovacuum is off for the tables of a test database (2026-12-25)
Tests roll their rows back, so autovacuum recorded "0 rows" for tables with many pages. Postgres then chose nested loops and a single DELETE on role permissions ran for minutes, holding one worker while the others were idle. The shared BR fixture (`br_org/tests/conftest.py`) switches autovacuum off per table in databases named `test_*` and runs one VACUUM. It changes speed only. The demo and production databases are not touched.

## D-BR-082: two settings that did nothing are removed (2026-12-25)
The user chose the recommended option for each.
1. `br.role.name_pattern`: role names stay `{post}-{code}` (AGENTS.md BR rule 1). Nothing read the setting.
2. `br.office.display_template`: an office's names are typed and stored on the office, where an admin edits them. Nothing read the setting.
A value saved earlier for either key stays in the database unused.

## D-BR-083: level crossings and rail bridges from OpenStreetMap (2026-12-25)
The user chose to import both. `import_osm_places --file` reads an Overpass answer (query in `docs/modules/br_map.md`) or GeoJSON from disk.
1. Only places within 100 m of a mapped line; one place per spot (40 m for crossings, 100 m for bridges), as OSM has one per track; the pieces of a long bridge with one name (within 15 km) are one place.
2. Name from OSM; without one, kind, stations and km. The name of a bridge way is used only when it names a bridge, as it is often the name of the railway.
3. `Place.source` and `Place.osm_id` are new. A place is `OSM` ("not confirmed by BR" in the popup) until a person edits or hides it; then it is `MANUAL` and a later import leaves it alone.
4. On the map the OSM places show from zoom 10; places entered by hand always.
5. The layer is about 1.2 MB of JSON, so nginx compresses API answers (150 KB on the wire); the query no longer reads the track of the line for each place (12 s became 0.4 s).

## D-BR-084: CloudXino is the SMS gateway (2026-12-25)
The user chose it (https://sms.cloudxino.com/docs). `SMS_PROVIDER=cloudxino` with `SMS_API_KEY` and the new `SMS_API_SECRET` in `.env`; the default stays `mock`.
1. No new dependency: `urllib`, a 10 s limit, no redirects (the keys go to that host only). Logs hold the error code, never the number, the text or a key.
2. A sender id the account has not approved falls back to the account's default one.
3. A second try only when nothing can have been sent (busy, no balance, server error, no connection). After a time-out, or a refusal that will not change, the delivery is FAILED at once: the API has no key against sending twice. Resend by hand stays.
4. `manage.py sms_check` shows the balance and the sender ids without sending.
5. Not built: delivery-report callbacks (they need a public address) and status polling. SENT means the gateway accepted the message.
Also fixed: the set-password SMS counted as delivered when the gateway refused it.

## D-BR-085: logo files, and no BR paper forms (2026-12-25)
1. `docs/images/br-logo.png` is an SVG and `gov-emblem.png` a WebP, both under a `.png` name. The originals stay; real PNG copies are in `frontend/public/br/` and `br_reports/assets/`.
2. The user has no official form for the stock-in receipt, return voucher or gate pass, and no confirmed line or boundary data. Our receipt and gate pass layouts stay, a return voucher is not printed, and the map keeps the demo and OSM data until BR gives its own.

## D-BR-086: four open questions, answered by the user (2026-12-25)
All four keep what is built.
1. Ledger summary: the detailed in and out columns stay; the prompt's "receive" and "grant" are not used.
2. "Requested by" a gang needs the gang's members in the staff list; until then "Other employee" or "Office use".
3. The sub-division CGD keeps its code; the organogram's `aen_code_override` CHT stays a remark.
4. B.R.E/1730: a requisition issue prints its work type; a direct issue the typed description, else the work type.

## D-BR-087: the open code items closed (2026-12-25)
1. **Track save is one request.** `PATCH /br/map/segments/{id}/` also takes `line` (the line's details) and `ranges` (its km ranges), all or nothing. The line detail lists every store (`stores`), so a store without a position on the map can get a range. The separate jurisdiction endpoint stays.
2. **Report links follow the chosen stores.** One or several stores picked on a dashboard go into its report links (`office=key,key`), and the reports page can choose several stores.
3. **Set-password answers do not tell who exists.** The mask is of what was typed, not of the stored address, and an answer takes at least 1.5 s. A mail server slower than that still shows; the code is not put in the job queue, where it would be readable.
4. **Office requisition form** (`br.req.raise_for`) and **found stock on the count screen** use the APIs that existed.
5. `<Tag>` colours come from the mockup's palette. The Bangla order wording has Bangla digits also when a master setting supplies it.
6. Accepted: the pending tile counts the person's own tasks, so the store picker does not narrow it; the monthly return banner names the oldest open return. A hand-made km range that runs past a line made shorter by an import is refused at the next save of the ranges.

## D-BR-088: the Store In-Charge's own entry counts as the In-Charge approval (user, 2026-12-25)
Found in Chrome: a damage report written by the Store In-Charge was refused, because nobody may approve their own document and a store has one In-Charge. The user chose: skip the In-Charge step. The later steps stay (damage still goes to the AEN/SAEN, an over-limit issue still goes up its tiers), and the audit log says the step was skipped (`damage.incharge_step_skipped`, `incharge_step_skipped` on the opening). Stock in, direct issue, pool move and transfer dispatch already worked this way.
- Physical counts keep D-BR-049: the person who starts a count cannot approve it, also not the In-Charge.
- A requisition the In-Charge writes for a person has only the In-Charge step, and core cannot start a requisition without one: needs UPSTREAM-010.

## D-BR-089: what messages say and where they lead (Chrome walk 6, 2026-12-25)
Found by reading the messages of a real run. Almost no message had a link, several printed an internal id, one named the wrong store, and a waiting dispatch was announced as a damage report.
- `br_comms/notify/links.py` gives every event a page from its `ref`: an approver goes to `/br/approvals?id=<document>`, which opens the document; everybody else goes to the record. A caller may still pass its own `link`.
- `{{ ref }}` is the number people know (`no` or `challan_no` in the context) and is empty when there is none; an internal id is never printed. `x_bn`/`x_en` in the context become `x` in the reader's language; `qty` and `level` lose trailing zeros and use Bangla digits in Bangla.
- New events `br.transfer.dispatch_waiting` and `br.transfer.report_submitted` (both to the approvers). `br.transfer.shortage` now also tells the approvers of the source store.
- An approver reads the facts and lines of a document in a drawer (`GET /br/approvals/{id}/`), open only to the people it waits for. The old "View" links led to pages that do not exist or that the approver may not open.

## D-BR-090: open direct issues have a list, and a split expects recovered material once (Chrome walk 6, 2026-12-25)
- The direct stock out page lists the store's issues that wait or are approved. An approved one is handed over there with the OTP. Without it an over-limit line was approved and then unreachable.
- When a document is split, the quantity expected back stays with the parent. It is one figure for the whole work, and two halves asking for it would keep one "recovery due" open for ever.

## D-BR-091: every approver gets a BR message, map flags survive a role sync, and a user guide page (Chrome walk 6, 2026-12-25)
- `br.approval.next_step` is sent (in-app and e-mail) to the approvers of a second or later step, to delegates, and for core documents such as the opening count. Before, only the first step had a message. It leads to the document. Core's own `approval.requested` mail is marked skipped (`br_sends_this`), so nobody gets two.
- `br_sync_roles` counts a role's map flags as permissions. Before, `--prune` removed `br.map.view` from every role and no later run restored it, so nobody but the administrator could open the rail map. **Run `br_sync_roles` once on an installed system.**
- The people picker for report schedules has its own endpoint (`report-schedules/people/`): name and post, within the caller's offices. A DEN has no access to the HR list and keeps none.
- The Help entry led to "page not found". `/br/help` now shows the steps of each kind of work, only for what the person may do. The mockup's videos and helpdesk card are left out: TBD (ask), BR has not named a helpdesk.
- Reports say Category and Condition like every other screen, not Pool and Grade. The English preview shows English store and item names. Printed papers stay in Bangla.
- Core's default category (GENERAL) and grade (STANDARD) are not offered for opening stock.

## D-BR-092: papers can be opened, today counts on the dashboard, the screen is English when English is chosen (Chrome walk 6, 2026-12-25)
- An approver sees the purchase requisition number and the attached papers of a stock-in, and opens them there; the stock-in list opens them too. Before, a paper could be attached but no BR screen could open it. Core still checks the right (`files.attachment.view`) and the office scope.
- The dashboard's month chart adds today's receipts and issues from the ledger. The nightly snapshot covers the days up to yesterday, and a day that has a snapshot is not added twice.
- `/br/reports/{code}/` gives an English text (`<key>_en`) beside each Bangla cell it knows: offices, items, people, kinds, stages. Text typed by a person stays as typed. Items without an English name stay Bangla until BR fills in the list.
- The word for a stock pool is "Category" (ক্যাটাগরি) on every BR screen and message; the code keeps `pool`.

## D-BR-093: photo and signature of a person (2026-12-25)
- `br_org_employee` has `photo` and `signature`, each a core attachment of the employee (owner type `br_org.employee`). PNG, JPEG or WebP up to 1 MB. Adding, reading and removing needs `br.hrm.manage` in the person's office: a signature can be copied, so colleagues with core's file permission cannot open it. No core change was needed.
- The mockup says the signature is "for challans". It is printed only above the name of a person who did that step (the keeper who issued, the In-Charge who approved). A name the system fills in, a receiver and a carrier stay blank, to be signed by hand.
- A picture that is replaced or removed stays in core's files; it is no longer printed.

## D-BR-094: a requisition the Store In-Charge writes is approved at once (UPSTREAM-010, 2026-12-25)
Smart Inventory got `requisitions.submit(..., pre_approved=True)` (CR-109), for server code only. BR uses it when the writer is the In-Charge of the store, as D-BR-088 already does for the other papers. The progress list says "Written by the Store In-Charge: approved" and the requester gets the approval message.

## D-BR-095: the phone app (phase 9, 2026-12-25)
- One React app: `/m` is a second face of `BrShell`, so sign-in, the one-time code, language and rights are the ones of the desktop. The password is typed on Keycloak's page and the code is the usual `LOGIN` one; the purpose `MOBILE_SIGNIN` stays unused. `/m/start` is a public front door without data. `/` sends a requester to `/m`.
- A requester sees in stock, low or out, never a quantity, unless `br.mobile.show_qty` is on. The REQ role therefore loses `br.stock.view` (run `br_sync_roles --prune`), and `free` in a requisition is null for a person who neither issues nor approves.
- Bringing unused items back is a request (`BrReturnRequest`): asking moves no stock. The store judges the condition and accepts, which books the return of 4.5, or refuses with a reason.
- A requisition can be followed by who wrote it, whom it is for, and who collects.
- A phone is only registered (`PushDevice`); nothing is pushed until a push service is chosen.
- The voice note of the mockup is not built: a description in words is optional and defaults to the kind of work.
- Item search also takes a scanned label (exact value), because a requester may not use core's scan endpoint.
- The install file is `/br/manifest.json`: nginx has no type for `.webmanifest`. Core's service worker is reused.

## D-BR-096: the sign-in page carries BR's name (2026-12-25)
Asked by the project owner: "P-Way Material Management System for Bangladesh Railway" in place of "Smart Inventory". The `br-gov` Keycloak theme overrides `loginTitle` and `loginTitleHtml`, because the realm's display name belongs to Smart Inventory's realm file.

## D-BR-097: sources, recoveries, inspection files and the move link (phase 9 leftovers, 2026-12-25)
- A source of material (`SourceBatch`) can be corrected or marked finished (`is_active` false) on the stock-in list by the store that owns it. A finished source stays on its receipts and is refused for a new one; it is never deleted.
- The Store In-Charge closes a recovery from the Recovered tab of Returns, with a reason (the API of 4.4 had no screen).
- An inspection report takes photos and PDFs (core files, owner type `br_transfer.inspection`, id of the transfer order). They are added with `br.transfer.inspect` at the receiving store and only while the report is being written.
- AEN, SAEN and DEN get `files.attachment.view`: they were shown the names of papers they approve but could not open them. Core still limits it to their offices. Run `br_sync_roles` on an installed system.
- The item search of the stock-in form also takes a scanned label, like the phone.

## D-BR-098: what the audit of phase 9 changed (2026-12-25)
- **Sending from the phone is one step on the server** (`send: true` with a `client_key`): the requisition is written and sent, or neither. The same key again gives back the first answer, so a lost answer makes no double and nothing is cancelled behind the person's back. The return request takes the same key. Unique per writer, migration `br_store.0012`.
- **A request the store sent back** stays on the list "active" with the reason; its writer corrects it on the phone and sends it again.
- **Who writes for whom:** without `br.req.raise_for` a person writes only in their own name, with a gang and a collector of the same store.
- **What can be brought back** is what was collected, not what was issued. The desktop return leaves out what already waits from the phone.
- `short` is told only to a person who may see the quantity.
- **Review of phase 9:** following a requisition (as its collector, for one) never gives the store's own steps. Ready, collection code and collection need `workflow.requisition.issue` at the requisition's store; free stock and return requests are per office too. A corrected send has its own key (`resend_key`, migration `br_store.0013`), so a late repeat of the first send still finds its requisition. The phone keeps the key of an unanswered send for the tab.
- **The account message leads to `/br/set-password`** (e-mail with the personal link, SMS without the token because it is short). It replaces item 4 of D-BR-048: Keycloak's "Forgot password" needs an e-mail address, and most requesters have none. The page shows the user name at the end, because it may be the e-mail prefix (D-BR-018).
- An officer to whom a requisition was forwarded may open it (`workflow.requisition.approve` is enough to read; core's scope still decides which).
- **Not built, on purpose:** the mockup's "last 30 days" filter and "with AEN" status (the list is short and the tracking page says who has it); the return status per store on the officer's phone home (the desktop dashboard has it, the phone shows the total); optimistic updates other than marking a message read (an approval or a request must not look done before the server says so); registering the phone for push, until a push service is chosen.

## D-BR-099: the demo is cleared by emptying tables and told again through the services (2026-12-25)
- **Clearing.** `seed_br_demo --reset` could not remove posted stock, because the ledger is append-only. `--fresh` empties the business tables of the BR organisation together, in one transaction. It refuses outside `BR_DEMO_MODE`, and when another organisation has rows in any of those tables. It is not a way to repair data: a real install never has demo mode on. Migrations and the database itself are not touched, and the audit log stays.
- **Telling.** Every document goes through the services of the screens (stock in, direct out, requisition, transfer, purchase, return). A past direct out uses `issue_of_the_past`: it is posted at once without holding stock, limits, approval or a receiver's code, because it is over. It works only in demo mode.
- **Silence.** `quiet()` in `br_comms`: the bulk history sends nothing; the open work of the last days writes in-app messages, and its e-mails and SMS are recorded as skipped. A demo with a real SMS gateway must never text the invented numbers.
- **"40 to 220 issues a month per office"** is counted in issue lines (one item on one challan), which is what the reports count.
- **Numbers per store.** In the demo the challan, issue and receipt numbers count per store (`{PREFIX}/{WH}/{YYYY}/{SEQ:4}`), as the mockup prints them. With one counter for the railway every store waited for it. BR chooses the real format (TBD (ask)).
- **Speed.** One process per store at a time (`BR_SEED_WORKERS`, by default one per processor, at most 8). Stores wait for each other only on the same item's cost and the challan series.
- The step `demo_stock` (six items at three stores) is replaced by the story.

## D-BR-100: an imported item may always come back as recovered material (2026-12-25)
- The clean-up list gave an item only the stock categories it was found in at the pilot store. 253 of 335 items, the Elastic Rail Clip among them, had no S A Return, so old material of them could not be received back: the main path of step 6 of the demo story.
- An imported item (clean-up batch or fixture) now gets S A Return as well. `make seed-br` adds it to items imported before. An item with no list may be held in every category, as before.
- On the item screen the administrator's own choice stands: a list without S A Return blocks recovered material of that item, on purpose.
- Found by the browser test of the demo script (10.2), with three other faults: the purchase requisition page never offered approval, the approvals list added up the quantities of different items, and the stock finder showed no distance.

## D-BR-101: only documents of that month or before hold up a monthly return (2026-12-25)
- D-BR-048 (14) refused the check while any document of the store waited. A store in use nearly always has something of today waiting, so last month's return could hardly be checked. Now only an issue written in that month or before, and a receipt received in that month or before, must be finished first. A waiting document of a later month cannot change the return: it posts into its own month, and a locked month takes no posting.

## D-BR-102: no VM in 10.3; a fresh deployment on localhost instead (user, 2026-12-25)
- Prompt 10.3 asks for a deployment to the demo VM. The owner deploys to the VM by hand. 10.3 is therefore proven by a fresh deployment on localhost: this project's containers, volumes and images deleted, then `DEPLOY.md` section A followed from the first step, the smoke script, a backup and its restore test.
- `DEPLOY.md` section B is written so that it can be followed alone on the VM. The criterion "smoke script green on the VM" is the owner's to check after that; it does not hold up phase 10 or the tag `v1.0-demo`.

## D-BR-103: the BR seed makes the administrator it acts as (2026-12-25)
- Found by the fresh deployment of 10.3: on an empty database `make seed-br` stopped with "Not found". The steps act as the first super admin, and only core's `make seed` made one, together with Smart Inventory's own demo company, which does not belong on a BR server.
- New first step `system_admin`: when there is no active super admin it makes `br.system` through core's service, with a random password that is not kept. A real install uses `create_super_admin`, as before.

## D-BR-104: the clean-up screen names look-alikes (2026-12-25)
- BR's list holds pairs that no spelling rule can join safely (`স্লইড`/`স্লাইড চেয়ার ৭৫ পাঃ এ`, `কেরোসিন তেল`/`তৈল`). The screen now shows "Looks like: ..." beside such a group. On the pilot list this finds some thirty pairs.
- Two names look alike when they hold the same numbers, rail section and gauge and nearly the same letters (0.88 of Python's `difflib` ratio). It is a hint: the reviewer merges or leaves out by hand, nothing is merged by it.

## D-BR-105: report groups as in the mockup (2026-12-25)
- The page `/br/reports` now groups like `theme.html#reports`: Stock, Transactions, Issues and requisitions, Ledger and consumption, BR prescribed forms. Before, requisitions stood alone and consumption, adjustment and counts stood in other groups (6.5).
- The monthly return B.R.E/1730 is a card that opens its own page. Challan and gate pass get no card: they are printed from their issue or transfer. Report codes, addresses and permissions are unchanged.

## D-BR-106: a real installation gets its offices from `br_setup --structure` (2026-12-25)
- Audit 10.3: only `seed_br_demo` made office levels, the organogram, roles and designations, so a real install would have started empty or with demo people and stock.
- `br_setup --structure` runs the seed steps that hold no demo data: levels, role templates, item masters (units, groups), work types, delegation, organogram, office roles, designations. It refuses until a real first administrator exists. Items come from the clean-up list once BR approves it; they are not loaded.
- `seed_br_demo` refuses to write stock history while `BR_DEMO_MODE` is false: the ledger keeps such rows for ever.
- BR's production images have their own names (`deploy/br/compose.prod.yml`). The local stack keeps core's name for the Keycloak image, which is built from the same files in both projects.

## D-BR-107: the demo's figures are smaller than the mockup's (2026-12-25)
- The mockup draws 380 to 620 item lines and 1.1 to 7.7 crore per store; the demo has about 38 lines and 0.64 crore on average, and more of it in Petty and less in S A Return. The pilot list has 335 items for one store and BR gave no stock figures, so more would be invention. The screens show the same cards, orders and colours; real figures come with the opening stock.
- `make seed-br-reset` took 3 min 17 s beside a test run against the target of 3 min. Accepted: it is run before a demo, not during one.
- Challan numbers of the last days may run out of date order in the demo, because the open work is written after the history. Issues made in the app are always in order.

## D-BR-108: a person's language is saved from the start (2026-12-25)
- Core treats a person without saved preferences as an English reader; BR's messages treated them as a Bangla reader. Whoever chose English changed nothing in core's eyes, so it was never saved and their messages kept coming in Bangla.
- When a person of the railway gets a login, a preference row with `BR_DEFAULT_LANG` is made; migration `br_org.0007` does it for those who had none. A saved choice is never touched. The first administrator (`create_super_admin`) gets core's English row and can choose Bangla in the header.

## D-BR-109: a person who changes post keeps the login (2026-12-25)
- The system check found that no BR screen could edit a person, give new roles to someone who has a login, or open a locked login. The API could edit a person, but the roles of the old store stayed.
- Users & roles has "Edit" (details, office, gang, roles) and "Unlock login". The roles chosen replace the office roles held; the old assignment is revoked, not deleted, so history shows who held what. `BR-ADMIN` is no office role and is not touched.
- Whoever edits may take away only roles of offices they manage. Nobody changes or locks their own login.

## D-BR-110: test hygiene and one stub-proof cast (2026-12-26)
- `seed-br-reset` lets go of clean-up groups that point at test items ("E2E ...") before deleting them, and makes test people inactive; it never deletes a person or a real item.
- A clicked map position is sent with six decimals, the most the server keeps.
- `br_org.selectors` reads the reverse one-to-one `br_profile` through `cast(Any, ...)`: two stub versions disagree on whether an ignore comment is needed, and CI failed on the unused one.
- The 42 browser tests start from `make seed-br-reset`; a full run can hit the sign-in code limit (three codes), so a failed row is repeated alone.

## D-BR-111: East and West zone colours and a green Bangladesh on the map (2026-12-26)
- **Why:** the user asked to tell the East Zone and West Zone stores apart on `/br/map`, and to see the border of Bangladesh at a glance.
- **Zone colours:** an SSAE/WAY pin takes the colour of its zone: East keeps the existing green (`g700`), West uses the existing violet (`violet600`). No new colour value is added; the legend shows both. The office layer now carries `zone` (`CE-E`, `CE-W`, empty for HQ) from the office tree.
- **Green country:** a light green fill (`g100`) and a green outline (`g700`) of Bangladesh. The base map file covers the whole box including India and Myanmar and has the border as a line only, so the country shape comes from **Natural Earth** (1:10m admin-0 countries, public domain). Only Bangladesh was kept (22 polygons, about 80 KB formatted) in `frontend/public/br/bangladesh-border.geojson`, served by the app on the same origin. The 13 MB source file was downloaded once with the owner's yes and is not kept. No library was added.
- **Layer order:** land, green country, water (so rivers and the sea stay on top), roads, boundaries, green outline.
