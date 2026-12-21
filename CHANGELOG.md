# Changelog: BR P-Way MMS

Newest first. Each milestone is a git tag. Agents add entries under **Unreleased**.

## Unreleased
- Phase 2 closed (tag `br-phase-2`; `phase-2` is Smart Inventory's own tag and is not moved): audit and review fixes: OTP lock counts sign-in codes only and locks once, codes and links are not kept in outboxes outside demo mode, the dispatcher opens its own transaction (the real worker could not send), Bangla digits on the OTP and notification screens, Unlock code entry button, `br_otp_unlock` command (D-BR-022).
### Added
- 3.4 Opening stock per SSAE/WAY: sessions and lines, entry grid and Excel template/import with row errors, BR approver resolvers (`office_in_charge`, `sub_division`, `division`, `zone`) registered with core's approval engine, approval that posts one core opening document and locks the store's opening stock; `/br/opening` screen; D-BR-025.
- 3.3 Item master screen: `/br/items` with KPI cards, filters, pool chips and the item drawer (BR attributes, allowed pools, sanction scale per store, reorder levels, specification, papers); `GET /br/items/`, `POST /br/items/`, `GET /br/items/similar/` with the merge warning.
- 3.2 Item clean-up: normaliser for the pilot list (526 rows to 335 items), draft batches with groups, flags and raw spellings, review screen `/br/items/cleanup`, approval that creates items with allowed pools, mapping sheet export, `item_cleanup` and `export_clean_items` commands, seed step `items_clean`; D-BR-024.
- 3.1 BR item attributes: `br_items` profile, office settings, reorder levels and crossing state (migration 0001); BR pools, grades and units seeded through core; item profile / office-settings / reorder-levels API; below-reorder event once per crossing; D-BR-023.
- 2.4 Notification screens: matrix, wording editor with live preview and SMS counter, delivery log with detail and resend, BR bell drawer (BR inbox + core count); `sms_provider` in the matrix response (2026-12-21)
- 2.3 Notification catalogue (32 events), matrix, bn/en wording, delivery log with resend, inbox and bell count (backend): `emit()`, recipient kinds by post and scope, dispatcher with retry, `br.user.created` emitted from HRM, bus bridge for `br.otp.locked` and `br.email.cap_reached`, `BR_ADMIN_COPY_EMAIL`; migration `br_comms.0003`; D-BR-020 (2026-12-21)
- 2.2 OTP service and login gate: codes by e-mail or SMS (`br.otp.channel`, `user_choice` from the employee record), limits, lock after 3 failed challenges with admin unlock, gate in the authentication class (403 `otp_required`), set-password by code, OTP notifier, code step in the BR shell, `/br/otp-preference`; demo users get `@pway.example` e-mails; migration `br_comms.0002`; D-BR-019, UPSTREAM-002 (2026-12-21)
- 2.1 E-mail and SMS adapters: `EMAIL_MODE=mailpit|gmail` with daily cap guard and next-day queue, SMS adapters (mock + BulkSMSBD/MiM SMS/SendMySMS stubs), Bangla segment counter, `SmsOutbox` and `EmailOutbox` tables (migration `br_comms.0001`), `/br/dev/sms-outbox` page and API, `make mail-test`, Keycloak SMTP notes (2026-12-21)
- 1.7 Phase 1 review (`br-0.2-org`): scope regression matrix `test_scope_matrix.py` (14 roles x all phase-1 endpoints), phase 1 evidence report, MANUALS TC-SCOPE and ORG results (2026-12-21)
- 1.6 Users and roles screens: `/br/users` (user list with filters, user form, role editor with SSAE/WAY scope tree and permission matrix), `/br/gangs`; employee list returns roles and `role_type` / `login` filters (2026-12-21)
- 1.5 Organogram screen `/br/org` (layout, zoom/pan, zone filter, legend, print export), office drawer with roles and holders, office form, assign user; tree gets level colours and holder counts; demo password is now `Demo@12345` (Keycloak policy wants 10 characters) (2026-12-21)
- 1.4 Mini HRM: designations, employees, sections, gangs (migration `0004`), `create_login` via the Keycloak adapter with a set-password notifier hook, `import_employees`, `br.hrm.manage_own`, demo seed (14 designations, Cumilla gangs 74-77, 11 demo users with `Demo@12345`) (2026-12-21)
- 0.1 Forked Smart Inventory `v1.1.5`: SI docs moved to `docs/upstream/`, BR pack laid over, nine empty `br_*` apps mounted at `/api/v1/br/`, empty `br-*` frontend folders, `deploy/br/br.mk` (`seed-br`, `seed-br-reset`, `sync-upstream-docs`), `.gitattributes` merge driver (2026-12-21)
- 1.3 Office roles and scope: role templates and profiles, 205 seeded roles, scope on core roles (D-BR-017), office and role API, `/br/me/scope/`, scope selectors (2026-12-21)
- 1.2 Organogram seed: 83 offices (49 SSAE/WAY with warehouses), `import_offices` command, DEN keys without a number (`DEN-LMH`) (2026-12-21)
- 1.1 Offices: `OfficeLevel`/`Office` mirrored to core org units and warehouses, create/update/move/deactivate/reactivate services, office tree selectors, `levels` seed step (2026-12-21)
- 0.4 `seed_br_demo` framework: `@br_seed` steps, idempotent `ctx.get_or_create`, `--only`, `--reset` (demo mode only, deletes only recorded rows), `br_org_seedrecord` table, `make seed-br-reset` (2026-12-21)
- 0.3 `br_setup` command: BR organisation, terminology, module switches, default theme, 41 BR setting keys and 31 permission codes with bn/en labels (2026-12-21)
- 0.2 BR government theme and app shell: `br-gov` tokens and Ant Design theme, Hind Siliguri bundled locally, `BrShell` with government strip / header / flag stripe / sidebar, menu registry (Dashboard, Help), A-/A/A+ text size, `formatNumber` and `formatTaka`, `DemoBar`, `GET /api/v1/br/config/`, BR Keycloak login theme. `BrShell` is mounted through the SI edition hooks (UPSTREAM-001 / SI CR-107) (2026-12-21)
- Requirements, mockup (web + mobile), workplan and prompt pack (2026-12-17)
### Changed
### Fixed
