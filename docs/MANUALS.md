# Manual testing and demo guide: BR P-Way MMS

> ⚠️ The credentials below are **demo/test only**. They are created by `seed_br_demo`. Never put real passwords here; real secrets live in `.env`.
> OTP in the demo: with `EMAIL_MODE=mailpit` the codes appear in Mailpit (http://localhost:8025). SMS codes appear on the mock SMS outbox page (`/br/dev/sms-outbox`).

## Demo credentials (seeded in 10.1; earlier phases seed a subset)
| Role | Username | Password | Office | What to show |
|---|---|---|---|---|
| System Admin | `br.admin` | `Demo@12345` | HQ (the organogram has no IT Cell yet) | organogram edit, users, settings, notification matrix |
| HQ (ADG-INFRA) | `adg.infra` | `Demo@12345` | HQ | HQ dashboard, map, all reports |
| CE-E | `ce.east` | `Demo@12345` | CE East | zone dashboard |
| DEN1-CTG | `den1.ctg` | `Demo@12345` | DEN-1 Chattogram | DEN dashboard, PR final approval, tier-2 approvals |
| AEN-CML | `aen.cml` | `Demo@12345` | AEN/SAEN Cumilla | approvals, transfer finder/order |
| SAEN-CML | `saen.cml` | `Demo@12345` | AEN/SAEN Cumilla | same office, second role |
| SSAE-CML | `ssae.cml` | `Demo@12345` | SSAE/WAY Cumilla | In-Charge approvals, monthly return submit |
| SK-CML | `sk.cml` | `Demo@12345` | SSAE/WAY Cumilla | direct out, stock in, drafts |
| SSAE-LKM / SK-LKM | `ssae.lkm` / `sk.lkm` | `Demo@12345` | SSAE/WAY Laksam | transfer dispatch |
| Requester (Mate, Gang 74) | `01730000228` | `Demo@12345` | Gang 74, Cumilla | mobile requests |

## Demo users and staff (1.4)
`make seed-br` works on an empty database (core's `make seed` is not needed, D-BR-103). It makes the super admin it acts as, `br.system`, when there is none (nobody signs in as this person), and creates the 14 designations, the two Cumilla sections (Laksam – Cumilla, Cumilla – Mainamati), gangs 74 to 77, and the eleven users above, each with an employee record, a Keycloak login and their office role. The password is set directly in Keycloak for the demo only. It is `Demo@12345` (the same as core's demo users; Keycloak's policy wants 10 characters or more) when `DEBUG` is on; otherwise set `SEED_DEMO_PASSWORD` in `.env` or the seed stops. Real users get a set-password link instead (the stand-in sender writes the link to the backend log until 2.2). `br.admin` holds the role `BR-ADMIN`: every permission, whole organization. To load staff from a file: `python manage.py import_employees --file staff.csv [--dry-run]`. Columns: `employee_no,name_bn,name_en,designation,office,gang,staff_type,mobile,email` (designation is a code such as `MATE`, office a key such as `SSAE/WAY-CML`). If any row is wrong nothing is saved and every bad line is listed.

## Resetting the demo (0.4)
- `make seed-br`: load demo data. Safe to run again (no duplicates).
- `make seed-br-reset` (10.1): start the demo over. It **clears every business record** of the BR organisation: stock movements, issues, receipts, requisitions, transfers, purchase requisitions, monthly returns, counts, messages, issue limits and reorder levels, and the "E2E clip" items of the browser tests. It keeps offices, people, roles, items, settings, the map and the audit log. Then it tells the demo story again. It refuses when `BR_DEMO_MODE` is not `true`, and when another organisation on the same database has stock of its own.
- One step only: `make seed-br a="--only NAME"`. `python manage.py seed_br_demo --reset` still deletes only the rows the seed created and keeps posted stock.

### What the story holds (10.1)
Opening stock on the first day of the month three months ago, then receipts and issues on every working day up to yesterday, for the 45 existing and piloted stores (the 4 proposed ones stay empty, for the opening-stock part). The random numbers are fixed, so every reset gives the same quantities. Rates are invented; Bangladesh Railway's own figures come with the real opening stock.

| At | Item | Quantity today |
|---|---|---|
| Cumilla | Elastic rail clip 90 lb A | 1,850 (below its level of 3,000) |
| Cumilla | GFN liner 90 lb A | 1,620 (below 2,000) |
| Cumilla | Fish plate 75 lb A | 12 |
| Cumilla | Fish bolts 75 lb A | 460 |
| Laksam | Fish plate 75 lb A | 184 |

Open work at Cumilla: a requisition of the mate that waits for the In-Charge, one that waits to be handed out, a transfer on the road from Laksam, a purchase requisition with the AEN/SAEN and one awaiting supply, a recovery still expected. Last month's return: most stores have submitted, Cumilla's is not submitted, and neither are a few others (after the due date the nightly job marks them "not submitted"; they can still be checked and sent).
Nothing of the story is sent by e-mail or SMS.
- On a fresh install run `make br-setup` once first (`seed_br_demo` also runs it).

## Offices seeded (1.2)
`make seed-br` loads the organogram: 1 HQ (Rail Bhaban), 2 Chief Engineer zones (`CE-E`, `CE-W`), 10 DEN, 21 AEN/SAEN sub-division offices and 49 SSAE/WAY stores (44 existing, 4 proposed, Kamalapur `SSAE/WAY-DA` piloted). Every SSAE/WAY has a core warehouse. To load later edits, put a file in the same format on the server and run `python manage.py import_offices --file x.json` (add `--dry-run` first to see the counts). It is safe to run again: it creates what is missing, updates names, status and station of what exists, and moves an office whose parent changed. A key used twice stops the load before anything is saved. Each office also gets its roles from the level's templates (205 roles in all; `make seed-br` creates the templates first). The demo users come with the 1.4 seed (below). Since 2.2 each has the e-mail `{username}@pway.example` (the mobile-only requester has none), so sign-in codes arrive in Mailpit; on a database seeded before 2.2 run `docker compose exec backend python manage.py seed_br_demo --reset --only demo_users` once.

## Demo script (follows REQUIREMENTS §2)
Before the demo: `make seed-br-reset` (clears the BR business records of the demo and tells the story again), then `deploy/br/smoke.sh`. Open the app at `http://localhost:38080` and Mailpit at `http://localhost:38025`, each person of the story in their own private window. Sign-in: user name, password (table "Demo credentials"), then the six-digit code from Mailpit; the mate's code is in the mock SMS outbox (`br.admin`: Administration → Mock SMS outbox). A person gets at most three codes in ten minutes. Steps 1 to 12 are also a browser test: `cd frontend && E2E_BASE_URL=http://localhost:38080 npx playwright test e2e/br-demo.spec.ts`.

| Step | Who | Clicks | Expected screen |
|---|---|---|---|
| 1 | `br.admin` | Organogram → **New office**: level SSAE/WAY, name পরীক্ষা / Test, code `TST`, parent AEN/SAEN Cumilla → **Save**. Then Users & roles → **New user** with office TST and role `SK-TST` (the office card has **Assign user** for somebody who already has a login) | "Office saved"; the card shows the roles `SSAE-TST` and `SK-TST`. Mailpit has the set-password mail of the new user. (An office is never deleted, not by the reset either: take another code the next time) |
| 2 | `br.admin` | **Store settings** → Enforcement: SSAE/WAY Cumilla, Direct stock out, On → **Save override**. → **Issue limits**, Cumilla. → **OTP and security** links to Master settings, where the channel of the codes is chosen (e-mail) | The override is in the list; the limit of Elastic Rail Clip 90 lb A is 500 per issue, above it the AEN/SAEN, then the DEN |
| 3 | `sk.cml` | Sign in; look at the dashboard | "Waiting for me" (0 right after a reset), the reorder list and the reminder to submit last month's return, late when its due date has passed |
| 4 | `sk.cml` | **Direct stock out**: Gang 74, Abdul Karim; ERC 90 lb A **800** and GFN liner 90 lb A **350**; a work type; km 298/1 to 301/9; "Old material will be recovered", 300 → **Send for approval** | The banner says that 800 is over the limit of 500. "Waiting for the Store In-Charge" |
| 5 | `ssae.cml` (phone, `/m`), then `aen.cml`, then `sk.cml` | In-Charge: Approvals → **Approve**. AEN: Approvals → View → **Approve**. Keeper: Direct stock out → "Issues in progress" → **Issue with OTP** on each part → code from Mailpit → **Confirm** → **Print** | The liners are ready after the In-Charge; the clips go to the AEN first. Each part gets a challan number `CH/…-CML/<year>/<number>`; the challan prints in Bangla |
| 6 | `sk.cml`, `ssae.cml` | **Returns** → Recovered: the challan of the clips, item ERC, condition U/S, **285** → **Receive**. In-Charge: Approvals → **Approve** | "Received." for the keeper; after the In-Charge's yes the challan shows 285 of 300, and Current stock has 285 more ERC in S A Return, U/S |
| 7 | Mate `01730000228` (phone), `ssae.cml`, `aen.cml`, `ssae.lkm`, `ssae.cml` | Mate: New request → Fish plate 75 lb A **20** and Fish bolt **80** → work, km → **Send request**. In-Charge: Requisitions → approve **12** plates → **Ask for a transfer** → **Send request**. AEN: Store-to-Store Transfer → **Find stock** → Laksam → **Order** → **Place order**. Laksam: open it, choose the carrier → **Dispatch** → print challan and gate pass. Cumilla: open it → **Receive** | "8 short" beside the fish plates (12 in stock). The finder shows Laksam with 184. The transfer ends in "Received" and the mate gets a message |
| 8 | `ssae.cml`, `aen.cml`, `den1.ctg`, `sk.cml` | **Purchase requisition** → **New requisition** (ERC, category **Petty Stock**, 2000, rate 120; Imprest is refused, as the clips are not held there) → **Save draft** → Open → **Send for approval**. AEN, then DEN: **Approve**. Later the keeper: Stock in → Against purchase requisition → choose it, attach the contract papers → **Submit**; In-Charge: Approvals → **Approve** | "In approval", then "Awaiting supply"; after the approved stock in "Closed" |
| 9 | `sk.cml`, `ssae.cml` | **Monthly return** → last month → **Mark as checked**. In-Charge: **Submit** → PDF, Excel | Draft → Checked → Locked; "Mailed to" names the people who are AEN and SAEN Cumilla, DEN/1 Chattogram, Chief Engineer East and ADG (Infrastructure); the mail with both files is in Mailpit |
| 10 | `den1.ctg`, `adg.infra`, `aen.cml` | Dashboard of each. AEN: open the address of a Feni document | DEN: its 6 stores, 7 with the office of step 1; HQ: all stores. The AEN gets "not found" for Feni |
| 11 | `adg.infra` | **Rail map** → click the track between Laksam and Cumilla → click an office | Gauge, km, speed and the responsible SSAE/WAY, AEN and DEN with phone numbers; the office opens its stock summary |
| 12 | anyone | **বাং / EN** in the header; the phone app at `/m` | Every label, number and date changes at once |

More to show on the same data: office request, partial issue and return of unused (Requisitions), damage report of 50 and category move (Returns), physical count and the six stock states (Stock). (TC-STORE-19 to 29)

## Test cases by module
Each prompt adds its rows. IDs: `TC-<MOD>-NN`.

### Scope (mandatory regression set, extended by every phase)
| ID | Steps | Expected | Result |
|---|---|---|---|
| TC-SCOPE-01 | AEN-CML opens `/br/stock/?office=FNI` | Empty or only permitted offices; no Feni data | DEFERRED: stock screens arrive in phase 3; rerun then. Org-level check: `test_scope_matrix` |
| TC-SCOPE-02 | AEN-CML opens a Feni direct-out URL directly | 404 | DEFERRED: direct-out arrives in phase 4. Org-level: offices outside reach are 404 (`test_an_office_card_and_its_roles_are_404_outside_reach`, 14 roles) |
| TC-SCOPE-03 | DEN1-CTG dashboard office picker | Lists only the SSAE/WAY offices under DEN-1 Chattogram | PASS (auto, 7.1 audit): `test_the_den_dashboard_lists_the_stores_of_its_own_division_only`; the store list: `test_den1_ctg_sees_the_six_stores_under_it` |
| TC-SCOPE-04 | Give a user `AEN-CML`; `GET /api/v1/br/me/scope/` | Exactly Laksam and Cumilla; dashboard SUBDIV | PASS live 2026-12-21: `aen.cml` reaches CML and LKM, dashboard SUBDIV; auto `test_aen_cml_sees_exactly_laksam_and_cumilla` |
| TC-SCOPE-05 | Give a user `DEN1-CTG`; same call | The 6 SSAE/WAY under DEN-1 Chattogram; dashboard DEN | PASS live 2026-12-21: `den1.ctg` reaches the 6 stores (CML, CNKA, CTG, FNI, LKM, SLHR), dashboard DEN |
| TC-SCOPE-06 | Give a user `SSAE-CML`; same call; then `GET /api/v1/br/offices/SSAE/WAY-LKM/` | Only Cumilla; Laksam is 404 | PASS live 2026-12-21: `ssae.cml` reaches CML only; auto: `test_ssae_cml_sees_only_cumilla`, Laksam card 404 in `test_scope_matrix` |
| TC-SCOPE-07 | Admin adds a new SSAE/WAY under Cumilla; the AEN, DEN, CE and HQ users call `/br/me/scope/` | The new store is in all four, and not in `SSAE-CML` or another division | PASS auto 2026-12-21: `test_a_new_store_under_cumilla_appears_in_every_scope_above_it` |
| TC-SCOPE-08 | Admin excludes Cumilla from `AEN-CML` (roles API); the AEN calls `/br/me/scope/` | Cumilla is gone; Laksam remains | PASS auto 2026-12-21: `test_an_excluded_office_disappears_and_new_ones_still_arrive`, `test_editing_a_role_scope_through_the_api` |

### br_org
| ID | Steps | Expected | Result |
|---|---|---|---|
| ORG-1 | `make seed-br-reset`, then Django admin or shell: count offices by level | 1 HQ, 2 zones, 10 DEN, 21 sub-division, 49 SSAE/WAY; 49 warehouses; 4 proposed + 1 piloted store | PASS live 2026-12-21: 1 HQ, 2 ZONE, 10 DIV, 21 SUBDIV, 49 SSAEWAY; 49 warehouses; ACTIVE 44, PROPOSED 4, PILOTED 1 |
| ORG-2 | `make seed-br` again | `organogram: created 0, already there 83` | PASS live 2026-12-21: `organogram: created 0, already there 83` |
| ORG-3 | After `make seed-br`, open Django admin or `GET /api/v1/br/offices/SSAE/WAY-CML/roles/` as the admin | Three roles: `SSAE-CML` (END_USER, INCHARGE, SELF), `SK-CML` (KEEPER), `REQ-CML` (MOBILE, own records only) | PASS auto 2026-12-21: `test_every_office_got_its_roles`, `test_role_type_dashboard_and_scope_rule_come_from_the_template` |
| ORG-4 | Roles of `SUBDIV-CML`, `DEN1-CTG`, `CE-E`, `HQ` | `AEN-CML`, `SAEN-CML`; `DEN1-CTG`; `CE-E`, `ACE-E`; `DG-HQ`, `ADG-INFRA-HQ` (205 roles in all) | PASS live 2026-12-21: 206 roles (205 plus `BR-ADMIN`); auto `test_every_office_got_its_roles` |
| ORG-5 | After `make seed-br`, sign in as `ssae.cml` / `Demo@12345`, then `sk.cml`, `aen.cml`, `den1.ctg`, `br.admin` | Every demo user signs in | PASS 2026-12-25 in the browser: `br.admin`, `sk.cml`, `ssae.cml`, `aen.cml`, `den1.ctg`, `ssae.lkm` and others sign in with password and code (`make e2e-br`) |
| ORG-6 | As the admin, `GET /api/v1/br/employees/?gang=74` | One employee: Abdul Karim, Mate, mobile `+8801730000228` | PASS live 2026-12-21: one employee, Abdul Karim, MATE, `+8801730000228` |
| ORG-7 | `POST /api/v1/br/employees/` twice with the same mobile, once as `01730000999` and once as `+8801730000999` | The second is refused (400, field `mobile`) | PASS auto 2026-12-21: `test_a_duplicate_mobile_is_refused_whatever_the_format` |
| ORG-8 | Give `SSAE-LKM`'s office the permission `br.hrm.manage_own` (a role for the test) and, as that user, `GET /api/v1/br/gangs/` and open a Cumilla gang id | Empty list; the Cumilla gang is 404 | PASS auto 2026-12-21: `test_scope_an_ssae_of_another_office_cannot_edit_cumilla_gangs` |
| ORG-9 | As the admin `POST /api/v1/br/users/` `{employee, roles: ["SK-LKM"]}` for an employee with an e-mail | 201; the set-password link goes by e-mail (Mailpit) or SMS (mock outbox); the new user has only `SK-LKM` | PASS auto 2026-12-21: `test_create_a_login_assign_roles_and_send_the_link` |
| ORG-10 | `import_employees --file bad.csv` where line 3 has an unknown designation | Error naming line 3; no employee from the file exists afterwards | PASS auto 2026-12-21: `test_a_bad_row_saves_nothing_and_every_error_is_listed` |
| ORG-11 | Sign in as `br.admin`, open Administration > Organogram | Chart of HQ, 2 zones, 10 DEN, 21 sub-divisions, 49 stores; legend 45 / 4 / 1 | PASS 2026-12-25 in the browser: `e2e/br-admin.spec.ts` (offices, legend) |
| ORG-12 | Click zone East, then All; wheel zoom, drag, + / − / fit | Only east offices in East; zoom keeps the cursor point; fit shows the whole chart | NOT RUN live 2026-12-21 (no browser): screen covered by vitest (`OrganogramPage`, `UsersPage`, `GangsUserForm` tests); eyes-on check pending |
| ORG-13 | Click SSAE/WAY Cumilla | Drawer: info, roles SSAE-CML (Md. Rafiqul Islam) and SK-CML (Shahana Parvin), actions | PASS 2026-12-25 in the browser: `e2e/br-admin.spec.ts`, `screens/demo/admin-office.jpg` |
| ORG-14 | Child office under AEN/SAEN Cumilla, level SSAE/WAY, code TST | Box appears at once; roles SSAE-TST and SK-TST (and REQ-TST) listed, vacant | PASS 2026-12-25 in the browser: step 1 of `e2e/br-demo.spec.ts` |
| ORG-15 | Sign in as `den1.ctg` (read only) and open the organogram | Only DEN-1's offices; no New office, role or edit buttons; no roles list | PASS 2026-12-25 in the browser: `e2e/br-admin.spec.ts` |
| ORG-16 | Click PDF / PNG | Print dialog shows only the chart | NOT RUN live 2026-12-21 (no browser): screen covered by vitest (`OrganogramPage`, `UsersPage`, `GangsUserForm` tests); eyes-on check pending |
| ORG-17 | As `br.admin` open Users & roles | All 11 demo users, role chips, status Active | NOT RUN live 2026-12-21 (no browser): screen covered by vitest (`OrganogramPage`, `UsersPage`, `GangsUserForm` tests); eyes-on check pending |
| ORG-18 | New user: name, designation Mate, mobile, office SSAE/WAY-LKM, role REQ-LKM, Save | Employee and login created; the set-password link goes by e-mail (Mailpit) or SMS (mock outbox); the row shows `REQ-LKM` | PASS 2026-12-25 in the browser with a Store Keeper of Laksam: `e2e/br-admin.spec.ts`; the password is refused by the policy of Keycloak when too short |
| ORG-19 | Roles tab > office `SUBDIV-CML` > Edit on `AEN-CML`; untick Laksam; Save. Then `GET /api/v1/br/me/scope/` as `aen.cml` | Only Cumilla is listed. Ticking it again brings Laksam back | NOT RUN live 2026-12-21 (no browser): screen covered by vitest (`OrganogramPage`, `UsersPage`, `GangsUserForm` tests); eyes-on check pending |
| ORG-20 | Sign in as `ssae.cml` (needs `br.hrm.manage_own`; give it through a test role) and open Gangs | Only Cumilla's two sections and gangs 74 to 77 | NOT RUN live 2026-12-21 (no browser): `GangsUserForm.test.tsx`; backend `test_the_cumilla_store_in_charge_with_manage_own_can_manage_the_cumilla_gangs` |
| ORG-21 | Lock login on a user, then sign in as them | Sign-in is refused; the row shows Locked | PASS 2026-12-25 in the browser against real Keycloak: `e2e/br-admin.spec.ts` |

### br_comms
| ID | Steps | Expected | Result |
|---|---|---|---|
| COMMS-1 | `make mail-test TO=you@example.com`, then open http://localhost:8025 | The command prints `sent in mailpit mode to you@example.com`; the message "BR P-Way MMS: test e-mail" is in Mailpit | PASS live 2026-12-21 (Mailpit API showed the message) |
| COMMS-2 | In `docker compose exec backend python manage.py shell` run `from apps.br_comms.services import send_sms; send_sms('01730000228', 'আপনার কোড ১২৩৪৫৬')`, then sign in as `br.admin` and open Administration > Mock SMS outbox | One row: `+8801730000228`, sender `BR PWAY`, status Mocked, 1 part (Bangla) | Row written PASS live 2026-12-21; page not seen (no browser). Covered by `SmsOutboxPage.test.tsx` |
| COMMS-3 | Set `EMAIL_MODE=gmail` with no `EMAIL_HOST_PASSWORD` and run `make mail-test TO=you@example.com` | The command fails with `not sent: EMAIL_MODE=gmail needs EMAIL_HOST_USER and EMAIL_HOST_PASSWORD…` | Auto: `test_the_mail_test_command_reports_what_happened` |
| COMMS-4 | Set `br.email.daily_cap` to 1 in Master Settings, send two test mails | The first is sent; the second says `daily cap reached: queued for <tomorrow>` | Auto: `test_over_the_cap_a_mail_is_queued_for_tomorrow_and_the_admin_is_warned` |
| COMMS-6 | Sign in as `sk.cml` / `Demo@12345` (Keycloak), then open Mailpit http://localhost:8025 | The app shows "Enter the code"; Mailpit has "…আপনার কোড NNNNNN" for `sk.cml@pway.example`; entering it opens the app | Service level PASS live 2026-12-21 (code mailed to Mailpit, verified, session opened); browser step not seen |
| COMMS-7 | Master Settings: `br.otp.channel` = `sms`, sign in again | The code is in Administration > Mock SMS outbox, not in Mailpit | Auto: `test_the_sms_channel_puts_the_code_in_the_mock_outbox` |
| COMMS-8 | Master Settings: `br.otp.login_enabled` = off, sign in again | No code step | Auto: `test_with_the_gate_switched_off_in_master_settings_there_is_no_otp_step` |
| COMMS-9 | Enter a wrong code 5 times, three times in a row (three codes) | "account is locked"; as `br.admin` call `POST /api/v1/br/users/<employee id>/unlock-otp/`; sign in works again | Auto: `test_three_failed_challenges_lock_the_account_and_tell_the_admin`, `test_an_hrm_manager_unlocks_an_account_in_reach` |
| COMMS-10 | `POST /api/v1/br/auth/set-password/request/` (header `X-BR-Public: 1`) with `{"identity": "sk.cml@pway.example"}` and again with an unknown address | Same answer shape both times; only the real person gets a mail | Auto: `test_the_answer_is_the_same_for_a_person_who_does_not_exist` |
| COMMS-11 | Sign in as `br.admin`; `PUT /api/v1/br/notify/matrix/` with `br.user.created`, `SUBJECT`, `SMS`, enabled; then create a user with a mobile number | An SMS "…অ্যাকাউন্ট তৈরি হয়েছে" is in Administration > Mock SMS outbox | Auto: `test_toggling_sms_for_user_created_puts_an_sms_in_the_mock_outbox` |
| COMMS-12 | `GET /api/v1/br/notify/inbox/unread-count/` as `ssae.cml` after an `emit` for Cumilla | `{"unread": n}`; after `POST …/inbox/read-all/` it is 0 | Auto: `test_the_bell_counts_my_unread_messages_only` |
| COMMS-13 | `GET /api/v1/br/notify/deliveries/` as a log reader of Cumilla only | Only Cumilla rows; no Chattogram rows | Auto: `test_a_log_reader_sees_only_their_own_offices` |
| COMMS-14 | Sign in as `br.admin`, open Administration > Notification matrix (`/br/settings/notifications`) | Events grouped by module, rows per recipient, switches per channel, "SMS provider: Mock (demo)"; flipping a switch shows "1 unsaved change(s)"; Save stores it | PASS 2026-12-25 in the browser up to the unsaved change: `e2e/br-admin.spec.ts`; saving by `NotificationMatrixPage` tests |
| COMMS-15 | Open Message wording (`/br/settings/templates`), pick `br.req.ready` / SMS / Bangla, edit the text | Preview on the right with sample values and "N characters, M SMS part(s)"; Save; "Back to default" appears only for own wording | Auto: `TemplatesPage` tests. Screenshot TBD |
| COMMS-16 | Open Delivery log (`/br/settings/deliveries`), filter by channel and date, click a row | Detail drawer with the message, tries and the reason of a failure; "Send again" only for failed or skipped mail/SMS | PASS 2026-12-25 in the browser (list and detail): `e2e/br-admin.spec.ts`; filters and "Send again" by `DeliveriesPage` tests |
| COMMS-17 | Click the bell in the header | Count = BR unread + core unread; the drawer lists BR messages (unread in bold), clicking one marks it read and opens its page; "Mark all read" | Auto: `BellDrawer` tests. Screenshot TBD |
| COMMS-5 | Set `SMS_PROVIDER=bulksmsbd` without keys and send an SMS | Refused with `SMS_PROVIDER=bulksmsbd (BulkSMSBD) is not configured: set SMS_API_KEY, SMS_SENDER_ID in .env.` | Auto: `test_a_real_provider_without_keys_raises_not_configured` |

### br_items · br_store · br_transfer · br_purchase · br_reports · br_dash · br_map · br_mobile
| ID | Steps | Expected | Result |
|---|---|---|---|
| ITEM-1 | `make item-cleanup` equivalent: `python manage.py item_cleanup --file docs/data/items-526-raw.tsv` | Report: raw_rows 526, groups 335, flagged_rows 30; a draft batch exists | PASS auto 2026-12-22: `test_the_report_of_the_real_file_counts_rows_groups_and_flags` and `test_the_commands_write_a_report_a_sheet_and_a_fixture` |
| ITEM-2 | As the admin open `/br/items/cleanup`, search "ফিস", open a group | Raw spellings with line numbers; pools = union; flagged groups show why | Auto: `CleanupPage` tests. Eyes-on check pending (no browser) |
| ITEM-3 | Change a name and a pool, leave one group out, press Approve batch | Items created with allowed pools; the page becomes read-only; the report shows items created and pools set | Auto: `test_an_approved_batch_creates_items_with_profiles_and_allowed_pools`. Eyes-on check pending |
| ITEM-4 | Export mapping sheet | An xlsx with every source line, its clean name, pool, grade, decision and item code | Auto: `test_the_mapping_sheet_has_every_source_line`. Eyes-on check pending |
| ITEM-5 | Try to approve with a group that has no pool | Refused with the count; nothing is created | Auto: `test_nothing_is_imported_without_approval_and_a_group_without_a_pool_blocks_it` |
| TC-ITEMS-1 | As the admin open Administration > Item master (`/br/items`) | Four KPI cards, the item list with pool chips in the category colours, unit, sanction scale, reorder and papers count | Auto: `ItemMasterPage` tests. Screenshot TBD (no browser) |
| TC-ITEMS-2 | Filter by stock category and by gauge; search a name or code | The list narrows; the KPIs stay over all items | Auto: `test_the_list_filters_by_pool_gauge_and_search`. Eyes-on check pending |
| TC-ITEMS-3 | New item: type a name that already exists (or an old spelling) | A warning shows the item code; Save sends nothing until "It is really a new item" is ticked | Auto: `test_an_item_is_created_with_profile_and_pools_and_a_duplicate_needs_confirmation`, vitest "warns about a similar name". Eyes-on check pending |
| TC-ITEMS-4 | Open an item: change the gauge, pools, sanction scale, add a store with its own scale, set a reorder level per pool | Saved and audited; reopening shows the same values | Auto: vitest "opens an item with its store overrides"; services in 3.1 tests. Eyes-on check pending |
| TC-ITEMS-5 | A user without `br.items.manage` opens the page | The list is visible; no New item, Import or Save | Auto: vitest "hides the manage buttons"; `test_only_an_organization_wide_manager_creates_items` |
| TC-ITEMS-6 | Excel import button | Opens core's import page (`/admin/imports`, entity Item) with the row errors | Core feature; BR attributes are not columns in it (see TODO) |
| TC-OPEN-1 | As `sk.cml` open Stock > Opening stock; type quantities for a few items and Save draft | The progress count rises; reopening shows the same values | Auto: vitest "saves only what was typed", `test_the_grid_lists_the_enabled_items_with_progress`. Eyes-on check pending |
| TC-OPEN-2 | Type `712'-6"` for a rail (ft-in unit) | Saved as 712.5 ft and shown back as 712.5 | Auto: `test_a_length_unit_takes_feet_and_inches` |
| TC-OPEN-3 | Try a pool the item is not allowed in, a negative quantity, a letter | Refused with the row named; nothing saved | Auto: `test_a_line_is_checked_and_nothing_is_saved_when_one_is_wrong`, `test_only_the_allowed_pools_of_an_item_take_stock` |
| TC-OPEN-4 | Send for approval; as `ssae.cml` approve; as `aen.cml` approve | Status Waiting, then Locked; current stock of Cumilla equals the entered quantities | Auto: `test_the_whole_flow_posts_one_opening_document_and_locks` (ledger balance per pool). Screenshot of the stock page TBD (the stock page comes in phase 4) |
| TC-OPEN-5 | After the lock, change a quantity or submit again | 409 `session_locked` | Auto: `test_after_the_lock_every_change_is_a_409` |
| TC-OPEN-6 | As `ssae.cml` send back with a reason | Draft again, the reason shown to the store; edit and send again | Auto: `test_an_approver_sends_it_back_with_a_reason_and_it_can_be_sent_again` |
| TC-OPEN-7 | Turn Store In-Charge approval for opening off (master setting `br.enforce.incharge_opening`); submit | Only the AEN/SAEN step remains | Auto: `test_without_incharge_approval_the_chain_starts_at_the_sub_division` |
| TC-OPEN-8 | Download the template, fill some rows (leave a pool code wrong in one), upload | Errors listed by row; nothing saved. Fix and upload again: saved | Auto: `test_a_good_sheet_is_saved_and_a_bad_one_saves_nothing`, vitest "reports the Excel row errors". Eyes-on check pending |
| TC-OPEN-9 | As `sk.lkm` open Cumilla's opening stock URL | 404 | Auto: `test_a_store_sees_and_changes_only_its_own_opening_stock` |

| TC-DASH-01 | `aen.cml` opens `/br/dashboard` (also `/`) | KPI tiles, trend, category, pending, reorder, stores, return status; each tile opens its report | PASS live 2026-12-23 (Chrome); `DashboardPage.test.tsx` |
| TC-DASH-02 | `sk.cml` opens the dashboard | Banner "Submit the 2026-11 monthly return", service tiles, own store only | PASS live 2026-12-23 (Chrome) |
| TC-DASH-03 | HQ (`adg.infra`) narrows with "Showing data of" to Laksam | Every number and every report link shows Laksam only; a tile opens the report with `office=SSAE/WAY-LKM` | auto: `test_narrowing_to_one_store_puts_that_store_in_the_report_links`, vitest "narrows the numbers"; not walked |
| TC-DASH-04 | `br.admin`, `den1.ctg`, `ssae.cml`, `adg.infra` open the dashboard | Their own variant, matching `theme.html#dash` | not yet walked in the browser (screenshots owed) |
| TC-DASH-05 | A requester opens `/` | The phone home `/m` opens | Auto: `mobile.test.tsx` "a requester lands on the phone home"; PASS live 2026-12-25 |
| TC-DASH-06 | Run `br_dash_backfill --months 12 --rebuild` once on a new demo | Trend fills; no month twice | auto: `test_the_trend_never_has_more_than_twelve_months` |

| TC-MAP-01 | `make migrate`, then `python manage.py import_demo_map` (or `seed_br_demo --only demo_map`) | 86 stations, 29 lines, 89 segments; run again: the same numbers | auto: `test_the_demo_import_creates_every_station_line_and_segment`, `test_a_second_import_changes_nothing` |
| TC-MAP-02 | As `sk.cml` open `/api/v1/br/map/layers/stations.geojson` (and lines, segments, offices, places) | Valid GeoJSON | auto: `test_every_layer_is_valid_geojson`; not walked in a browser (the map screen is 8.3) |
| TC-MAP-03 | As `sk.lkm` read the offices layer | Laksam has `kpi`; Cumilla only name, level and contacts | auto: `test_the_office_numbers_are_shown_only_for_offices_in_scope` |
| TC-MAP-04 | `import_osm --file <HDX railways.geojson>` with a real export | The unmatched OSM stations are listed; lines follow the ways | auto with a small synthetic file only; the real file is not imported yet |
| TC-MAP-05 | Sign in as `sk.lkm`, open Rail map (`/br/map`). Needs `import_demo_map` run and the base map file for a map background | Tracks coloured by gauge, double lines dashed, station names appear as you zoom in, offices as pins | auto: `RailMapPage.test`; browser walk on the live stack, see TODO Left TBD (8.3) |
| TC-MAP-06 | Search "Akhaura" or "আখাউড়া", pick the result | The map flies there and the panel opens with station details | auto: `finds a station by Bangla name` |
| TC-MAP-07 | Click the Laksam pin, then the Cumilla pin as `sk.lkm` | Laksam shows stock value, items, below reorder, return status; Cumilla shows only name, level, phone and people | auto: `opens an office in scope with its numbers…`, `test_the_office_popup_has_people_for_everyone_and_numbers_only_in_scope` |
| TC-MAP-08 | Click a track | Gauge, track, length, km range, stations, then SSAE/WAY, sub-division, division with people and phone links; no Edit button unless `br.map.edit` | auto: `opens a track with gauge…` |
| TC-MAP-09 | As `br.admin` open a station, Edit, set platforms to 4, Save | The popup shows 4 platforms; the audit log has `br_map.station.updated` | auto: `test_editing_a_station_shows_in_its_popup_and_is_audited`, `EditDrawer.test` |
| TC-MAP-10 | As `br.admin` click Add place, click the map, fill the names, Save | The place appears as a gold dot; popup opens | auto: `test_a_place_is_created_by_a_click_edited_and_validated`, `creates a place at the clicked point` |
| TC-MAP-11 | Edit a track, add a km range that overlaps another, Save | The drawer shows "Two ranges overlap." and nothing changes | auto: `test_bad_jurisdiction_ranges_are_refused_and_change_nothing`, `edits the km ranges…` |
| TC-MAP-12 | As `sk.cml` open a station | No Edit button; a PATCH is refused 403 | auto: `test_only_br_map_edit_may_change_anything` |

### Store settings (4.1), as the Admin (`sysadmin`)
| # | Step | Expected | Evidence |
|---|---|---|---|
| TC-STORE-1 | Open Administration > Store settings | Sections: enforcement, limits, chains, work types, monthly return, OTP, numbers | Manual |
| TC-STORE-2 | Switch off "direct stock out" In-Charge approval, reload | Stays off; the audit log shows the change with old and new values | `test_defaults_are_saved_and_audited_with_old_and_new_values` |
| TC-STORE-3 | Add an override for Laksam: opening stock off, reason "one person" | Row appears; Laksam's opening chain starts at AEN/SAEN, Cumilla's still at the Store In-Charge | `test_the_opening_chain_follows_the_stores_own_incharge_switch` |
| TC-STORE-4 | Limits for Cumilla | The elastic rail clip: 500 per issue, 4000 per month, above x1 AEN/SAEN, above x3 DEN | `test_the_seed_makes_the_work_types_and_the_cumilla_limit_once` |
| TC-STORE-5 | Copy Cumilla's limits to Laksam; copy again | First time 1 created; second time 1 kept (replace off) | `test_limits_are_copied_to_other_stores_and_existing_ones_are_kept_unless_replaced` |
| TC-STORE-6 | Damage chain: remove AEN/SAEN, add DEN; choose "SAEN" for the AEN/SAEN office | Saved; chips change | `test_a_chain_is_saved_with_known_steps_only`, `test_the_chain_resolver_names_one_or_either_of_the_two_posts` |
| TC-STORE-7 | Add a work type, switch it off | Listed, kept after switching off | `test_work_types_are_added_changed_and_switched_off` |
| TC-STORE-8 | As a manager of Laksam only, open Cumilla's limits | 404; changing the defaults gives 403 | `test_an_office_outside_the_reach_is_a_404_and_organization_wide_changes_need_a_wide_role` |
| TC-STORE-9 | As SK-CML, make a direct out of 100 clips for a gang member, send it (In-Charge off for Cumilla) | READY at once; ask for the code, enter it from the e-mail: POSTED with a challan number; stock down by 100 | `test_within_limit_goes_straight_to_the_code_and_posts` |
| TC-STORE-10 | Same with 700 clips (limit 500 per issue) | Waits for AEN/SAEN; after approval the keeper asks for the code and posts | `test_over_the_limit_goes_to_the_subdivision_and_then_waits_for_the_issuer` |
| TC-STORE-11 | One document with 700 clips and 40 of another item | Split: the 40 are READY and can post while the 700 wait in a child document | `test_a_mixed_document_splits_and_the_within_part_is_not_held_back` |
| TC-STORE-13 | As SK-CML open Daily work > Direct stock out; choose a gang, a person, an item, 800 clips | Live stock shows; the limit warning and "Needs approval" show; with In-Charge approval on the button says "Send for approval" | `DirectOutPage.test.tsx` (warns when the quantity is over the limit; shows "Send for approval") |
| TC-STORE-14 | Same with 100 clips, In-Charge off | Button "Issue with OTP"; the code comes by e-mail (Mailpit); the challan number is shown | `DirectOutPage.test.tsx` (issues with the code); e2e `br-direct-out.spec.ts` (PASS 2026-12-25, to the challan number) |
| TC-STORE-12 | Enter a wrong code, then an expired code | Nothing posts; the document stays READY | `test_a_wrong_code_posts_nothing`, `test_an_expired_code_is_refused` |

| TC-STORE-15 | `/br/in`: choose "Direct stock in", an item, qty 10, rate 25, Submit | Receipt number shown; stock +10 in Imprest / New; value 250 | `test_a_direct_receipt_posts_with_its_value`, `StockInPage.test.tsx` |
| TC-STORE-16 | Choose "From a project", name the project, attach the papers, Submit | Lands in S A Return; without papers: "Attach the procurement papers first" | `test_a_sourced_receipt_goes_to_sar_with_its_source_batch` |
| TC-STORE-17 | Issue 350 with "recovery expected 285", then receive 285 U/S as "Recovered" linked to that issue | The issue's badge `recovery.due` is false | `test_recovering_285_against_the_demo_issue_clears_the_badge` |
| TC-STORE-18 | Wait `br.recovery.remind_days` (3) with the recovery still out | One `br.recovery.due` message to the store keepers, once | `test_the_reminder_goes_once_after_the_set_days_and_not_for_closed_ones` |

| TC-STORE-19 | Requester asks 20, In-Charge approves 12 | Approved qty 12; 12 held | `test_requester_asks_20_incharge_approves_12_store_issues_collector_collects_and_2_come_back` |
| TC-STORE-20 | Keeper issues, taps "Tell requester", sends the code, enters it | Challan number; collected | same test; `test_the_collection_code_must_be_asked_for_and_must_be_right` |
| TC-STORE-21 | Return 2 unused (S/H) | Item shows returned 2; stock RETURNED +2; 11 more is refused | `test_returns_are_limited_to_what_was_issued_less_what_came_back` |
| TC-STORE-22 | In-Charge forwards a requisition up | Only the AEN/SAEN can then approve | `test_forward_up_hands_the_approval_to_the_sub_division` |

| TC-STORE-23 | Returns > Damage: report 50 as damaged | 50 blocked (not issuable); after In-Charge and AEN approve it is written off; if rejected it is back in stock | `test_a_damage_report_blocks_the_stock_and_approval_writes_it_off`, `test_a_rejected_damage_report_gives_the_stock_back` |
| TC-STORE-24 | Returns > Pool move: 100 from Imprest to S A Return | One challan number; out of Imprest and into S A Return in one transaction; with the In-Charge switch on it waits | `test_a_pool_move_is_out_and_in_in_one_transaction_with_one_challan`, `test_with_the_incharge_step_on_the_move_waits_then_posts` |
| TC-STORE-25 | Stock > Physical audit: start a count, enter 990 against 1000 with a reason, send | Nothing posts yet; after In-Charge and AEN approve, stock is 990 and one adjustment of -10 is posted | `test_a_count_with_a_difference_posts_only_after_approval_and_equals_it` |
| TC-STORE-26 | Receive 50 while the count is open | The sheet still shows 1000 as the system quantity and warns that stock moved (now 1050) | `test_the_snapshot_is_not_changed_by_later_postings_and_the_sheet_warns` |
| TC-STORE-27 | Print count sheet | A Bangla PDF with Bangla digits | `test_the_count_sheet_prints_as_a_pdf` |
| TC-STORE-28 | Stock > Current stock as SK-CML | Only Cumilla rows; the six states are separate columns; an item under its reorder level has a mark | `test_the_six_states_are_shown_apart_and_add_up`, `test_filters_and_the_reorder_and_empty_flags` |
| TC-STORE-29 | Stock > Current stock as AEN-CML | The store picker and rows list only Laksam and Cumilla | `test_a_store_sees_only_itself_and_a_subdivision_its_own_stores` |
| TC-STORE-30 | Approvals as the AEN after an over-limit issue | The over-limit part is in the inbox; Approve answers it | `test_the_inbox_shows_the_over_limit_child_of_a_split_issue`, `test_the_inbox_lists_what_waits_for_the_caller_and_the_caller_can_answer` |
| TC-TRANSFER-1 | As SSAE-CML: Store-to-Store Transfer > Request transfer for 200 Fish Plates | The request appears with a TRQ number; the AEN-CML gets a notification | `test_laksam_to_cumilla_from_request_to_receipt`, `TransferPage.test.tsx` |
| TC-TRANSFER-2 | As AEN-CML: finder for Fish Plate | Laksam is listed with free, reorder level, spare and distance; Cumilla itself and stores outside the sub-division are not | `test_the_finder_shows_spare_stock_in_reach_most_first_and_never_the_asking_store` |
| TC-TRANSFER-3 | As AEN-CML: Order from Laksam, then try Feni | Order drawer has the Bangla wording prefilled; Feni gives "ask the DEN"; the DEN can order it | `test_across_sub_divisions_only_the_den_can_order`, `TransferPage.test.tsx` |
| TC-TRANSFER-4 | As SK-LKM: open the transfer, choose a carrier, Dispatch | With In-Charge switch on it waits; after SSAE-LKM approves it has a challan and gate pass and stock moves to "transfer" | `test_laksam_to_cumilla_from_request_to_receipt`, `test_a_refused_release_puts_the_order_back` |
| TC-TRANSFER-5 | As SK-CML: Receive 170 of 200 with a reason | Order shows the shortage; SSAE-LKM then AEN-CML see it in Approvals; approval writes it off | `test_a_shortage_goes_up_the_damage_chain_and_is_written_off` |
| TC-TRANSFER-6 | Inspection on: SSAE-CML names a team, sends a PARTIAL report and approves it | Receive is blocked until then and cannot exceed the accepted quantity | `test_inspection_on_holds_the_receipt_until_the_report_is_approved` |
| TC-TRANSFER-7 | As SK-FNI open a Cumilla transfer | Not found (404); the list is empty | `test_a_store_outside_the_transfer_sees_nothing_of_it` |
| TC-TRANSFER-8 | Requisitions > a short line > Transfer link | The request form opens prefilled with item, quantity and store | Manual |
| TC-TRANSFER-12 | Demo walk with the seeded stock: ssae.cml requests 200 of the elastic rail clip 90 lb A; aen.cml finds Laksam (9,400, reorder 3,000) and orders it with "Inspect on receipt"; sk.lkm picks a carrier and dispatches; ssae.lkm approves the release under Approvals; ssae.cml assigns a team and sends a Rejected report; aen.cml approves it; sk.cml receives 0 | The order ends "Refused at inspection: sent back to the source" with Sent back 200 and Laksam's stock whole again | walked in the browser 2026-12-22 |
| TC-RETURN-01 | As sk.cml open Monthly return (`/br/monthly`), choose the draft, press Mark as checked; sign in as ssae.cml and press Submit | The month shows Locked; Mailpit holds a mail with the PDF and the Excel for aen.cml, saen.cml, den1.ctg, ce.east and adg.infra (as the matrix says) | not yet walked in the browser |
| TC-RETURN-02 | As ssae.cml press Ask to re-open with a reason; sign in as den1.ctg and approve under Approvals | The month shows Re-opened and the lock is lifted; a refusal keeps it Locked | not yet walked in the browser |
| TC-SCHED-01 | As den1.ctg open Reports, pick "Reorder and out of stock", Weekly, Excel, Add schedule, then Mail now; open Mailpit (`http://localhost:38025`) | One mail to den1.ctg with an .xlsx of the stores in reach | `test_schedule.py`; walked in Chrome 2026-12-23 (mail with attachment in Mailpit) |
| TC-SCHED-02 | Sign in as sk.cml and open Reports | No "Reports by e-mail" section (no right to schedule) | `ScheduleSection.test.tsx` |
| TC-TRANSFER-9 | As SK-LKM / SSAE-LKM call core's stock-transfer dispatch or receive route | 403: only the BR steps move a BR transfer | `test_core_transfer_routes_are_closed_to_store_staff_and_the_br_steps_still_work` |
| TC-TRANSFER-10 | Inspection on: SSAE reports Rejected, AEN-CML approves, SK-CML receives 0 | Stage "Refused at inspection: sent back"; the source store's stock is whole again; no write-off request | `test_a_rejected_inspection_sends_the_goods_back_to_the_source` |
| TC-TRANSFER-11 | Master settings > posts who approve an inspection report: set SAEN only, then AEN tries to approve | AEN is refused; the report's writer is always refused | `test_who_approves_an_inspection_report_comes_from_master_settings` |
| TC-PR-1 | As SK-CML: Purchase requisition > New requisition (100 clips at 50) | A draft with a PR number and an estimate of 5,000; Send for approval makes it "In approval" | `test_approved_then_partly_received_then_closed` |
| TC-PR-2 | As AEN-CML: open it, type 80 as the approved quantity, Approve; then DEN1-CTG approves | Status becomes "Awaiting supply"; approved shows 80; the creator and SSAE get a notification | `test_approved_then_partly_received_then_closed`, `PurchasePages.test.tsx` |
| TC-PR-3 | As SK-CML: Stock In > Against a PR, pick the requisition | The lines fill with what is still to come; receive 50, then 30 | `test_open_lines_list_what_is_still_to_come` |
| TC-PR-4 | Receive more than the approved remainder | Refused: "More than is still approved" | `test_approved_then_partly_received_then_closed` |
| TC-PR-5 | After 50 of 80: list shows "Partly received" at 62%; after 80: "Closed" at 100% | Progress bar follows | `PurchasePages.test.tsx` |
| TC-PR-6 | As AEN: send back with a comment; as DEN: Close with a reason | Back to draft with the comment; DEN close gives Cancelled (nothing received) or Closed | `test_send_back_returns_a_draft_and_reject_ends_it`, `test_the_den_closes_or_cancels_but_only_the_den` |
| TC-PR-7 | As SK-FNI open a Cumilla requisition | Not found; list is empty | `test_another_store_never_sees_a_requisition` |
| TC-MOBILE-1 | On a phone open `/m/start`, sign in as 01730000228 with the code | The requester home: name, gang, four tiles, own km range; the browser offers to install the app | `mobile.test.tsx` + manual |
| TC-MOBILE-2 | New request: 2 fish plates, Replace defective, Up, km 299/4 to 299/6, Send request | The tracking page shows "Request sent" and "Waiting for approval"; levels are words, never numbers | `mobile.test.tsx`, `test_mobile.py` |
| TC-MOBILE-3 | As ssae.cml on `/m`: open the request under "Waiting for you", lower the quantity, Approve | The requester's tracking page shows the approval with the smaller quantity | `mobile.test.tsx` + manual |
| TC-MOBILE-4 | As the requester: Return items, 1 piece, Tell the store; as sk.cml take it into stock as S/H | The store sees it on its phone home and on Returns; the requester gets a message | `test_unused_items_are_asked_back_and_booked_when_the_store_accepts` |
| TC-MOBILE-5 | As sk.cml on `/m`: Quick stock out, one item within the limit, enter the code | A challan number appears and the stock goes down | Manual |
| TC-MOBILE-6 | As aen.cml open `/m` | Stock value, below reorder, waiting; the stores of the sub-division | Manual |
| TC-MOBILE-7 | As ssae.cml send a request back with a reason; as the requester open it, "Correct and send again", change the quantity, send | The reason is shown; the request waits for the store again with the new quantity | Auto: `test_a_request_that_was_sent_back_is_on_the_phone_and_can_be_sent_again`; manual |
| TC-MOBILE-8 | As ssae.cml forward a request to the AEN; as aen.cml open `/m` and answer it | The quantities can be changed and approved | Auto: `test_an_officer_opens_the_requisition_that_was_forwarded_to_them`; manual |
| TC-MOBILE-9 | Quick stock out with the SMS or mail server stopped, start it again, press "Send code and issue" again | One open issue, not two; the code arrives | Auto: `mobile.test.tsx` "a code that could not be sent does not hold the stock twice" |
| TC-MOBILE-10 | Create a user with only a mobile number; open the link of the SMS (mock outbox), set a password | The page shows the user name; sign-in works with it | Manual |

(other modules: added by the prompts)

## Installing the phone app on an Android phone (local stack)
Chrome offers the install only on HTTPS or on `localhost`, so the computer's network address does not work. A USB cable makes the phone's `localhost:38080` the computer's.

1. Phone: Settings > About phone, tap **Build number** seven times; then Developer options > **USB debugging** on. Connect the cable and allow the computer on the phone.
2. Computer: `adb devices` must list the phone as `device`; then `adb reverse tcp:38080 tcp:38080` (again after every reconnect).
3. Phone, in Chrome: open `http://localhost:38080/m/start` and sign in as `01730000228`. The code is on the computer: `br.admin`, Administration > Mock SMS outbox.
4. On the phone home page: Chrome menu (three dots) > **Install app** (or **Add to Home screen** > **Install**). Screenshot this.
5. Open **P-Way MMS** from the home screen: it must open without the address bar. Screenshot this.
6. Afterwards: `adb reverse --remove tcp:38080`, and switch USB debugging off.

On a server with HTTPS only steps 3 to 5 are needed, with the server's address.

## Test run log
| Date | Version/tag | Tester | Passed / Failed | Notes / bugs raised |
|---|---|---|---|---|
| 2026-12-22 | master `f00f039` (candidate for `v0.1-store`) | Claude Code (automated) | pytest 4248 passed / 30 skipped; Playwright smoke 2 passed; vitest 460 passed; lint, migrate-check clean | Every TC-STORE row marked with a test name is covered by that test. Rows marked Manual (TC-STORE-1, 13 and the screen steps of the demo script) were NOT clicked through in a browser: the Chrome tool was not connected and the e2e sign-in code gate is still open (TODO, Left TBD 4.3). A human must walk steps 2-6 of the demo script before the demo. |
| 2026-12-25 | fresh localhost deployment, candidate for `v1.0-demo` | Claude Code (automated browser) | Playwright `make e2e-br`: 16 passed | Demo steps 1 to 12, phone, direct issue, administration; screenshots in `docs/reports/screens/demo/` |
