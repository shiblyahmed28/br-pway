# BR phase 1 review (Organisation and access), prompt 1.7

Date 2026-12-21. Tag `br-0.2-org`. Every acceptance criterion of prompts 1.1 to 1.6 and the proof for it. Test files are under `backend/apps/br_org/tests/`.

| Prompt | Criterion | Result | Evidence |
|---|---|---|---|
| 1.1 | Office tree and org-unit tree always identical | PASS | `test_offices.py::test_the_office_tree_and_the_org_unit_tree_stay_identical_over_random_moves` |
| 1.1 | `deactivate_office` refuses when stock exists | PASS | `test_offices.py::test_deactivate_is_refused_when_the_store_holds_stock` |
| 1.1 | DATABASE.md matches the migration | PASS | `makemigrations --check` clean; Office, OfficeLevel tables listed in DATABASE.md |
| 1.2 | `make seed-br` creates exactly 49 SSAE/WAY with warehouses | PASS | `test_organogram.py::test_counts_per_level`, `test_every_store_has_a_warehouse_and_nothing_else_does`; live: 49 stores, 49 warehouses |
| 1.2 | Re-running creates nothing new | PASS | `test_rerunning_creates_nothing_new`; live `organogram: created 0, already there 83` |
| 1.3 | All scope tests pass | PASS | `test_scope.py` (35 tests, e.g. `test_aen_cml_sees_exactly_laksam_and_cumilla`, `test_den1_ctg_sees_the_six_stores_under_it`, `test_ssae_cml_sees_only_cumilla`, `test_a_ce_sees_their_zone_and_hq_sees_everything`, `test_a_new_store_under_cumilla_appears_in_every_scope_above_it`, `test_an_excluded_office_disappears_and_new_ones_still_arrive`, `test_assert_office_access_is_a_404_outside_scope`, `test_an_office_of_another_organization_is_a_404`) and the new matrix `test_scope_matrix.py` |
| 1.3 | `/br/me/scope/` returns dashboard type per role | PASS | `test_api.py::test_me_scope_returns_the_dashboard_type_of_every_role` |
| 1.3 | API.md rows filled | PASS | docs/API.md, BR org section |
| 1.4 | Demo users of MANUALS can log in | PARTIAL | The 11 users exist, are active and hold their roles (`test_hrm.py::test_the_demo_users_of_the_manual_exist_with_their_roles`, `test_the_demo_users_see_what_the_manual_says`). A password sign-in against real Keycloak was never run (TODO, Left TBD) |
| 1.4 | CSV import reports row errors, no partial write | PASS | `test_hrm.py::test_a_bad_row_saves_nothing_and_every_error_is_listed` |
| 1.5 | Screenshots of chart, East filter and a drawer | NOT DONE | The browser tool was not connected; in Left TBD |
| 1.5 | New store TST appears at once with SSAE-TST, SK-TST | PASS | `test_api.py::test_the_admin_adds_a_store_and_it_gets_roles`; frontend `OrganogramPage` tests |
| 1.6 | Creating a user logs the set-password notification | PASS | `test_hrm_api.py::test_create_a_login_assign_roles_and_send_the_link`, `test_hrm.py::test_the_stand_in_notifier_logs_the_link` |
| 1.6 | Changing a role's scope changes what the user sees (manual test) | PASS (auto) | `test_scope.py::test_an_excluded_office_disappears_and_new_ones_still_arrive`, `test_api.py::test_editing_a_role_scope_through_the_api`; live click-through not done |
| all | Tests for every service and endpoint, scope tests | PASS | the files above |
| all | No migration edited, no core change | PASS | `git diff --stat upstream/master -- backend/core` empty |

## Scope matrix (1.7)
`test_scope_matrix.py` runs 14 seeded roles (DG, ADG-INFRA, CE-E, ACE-W, DEN1-CTG, DEN-LMH, AEN-CML, SAEN-CML, AEN-DA, SSAE-CML, SK-CML, REQ-CML, SSAE-LKM, SK-FNI) against: `/me/scope/`, the tree, office card, office roles, one role (read and patch), employees, sections, gangs (list, one row, patch), the office filter and employee create. The expected reach is worked out from the office tree, not from core. A person with no role gets 403 everywhere.
The matrix found no leak. Skipped cases are those where the role reaches every office (DG, ADG-INFRA) so there is nothing outside to test.

## Manual cases
Filled in MANUALS.md: run live (database and seed), covered by automated tests, or not run (needs a browser, real Keycloak, or a later phase).
