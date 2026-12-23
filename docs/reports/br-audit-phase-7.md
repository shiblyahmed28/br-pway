# BR audit: phase 7 (dashboards), 2026-12-23

Two `subphase-auditor` runs. Verdict before fixes: **BUGS** in both prompts; after the fixes below: **CLEAN for bugs**, with the gaps that remain logged in TODO.md ("Left TBD (audit 7)").
(`docs/reports/audit-phase-7.md` is Smart Inventory's own report.)

| Prompt | Verdict | Bugs found | Fixed (regression test) |
|---|---|---|---|
| 7.1 Dashboard services | BUGS | B1 pending rows blank (wrong inbox keys); B2 failed sign-ins always 0; B3 trend kept an old value for a store run down to 0; B4 "12 months" held 13; B5 snapshots skipped PILOTED/PROPOSED stores the tiles count; B6 below-reorder used total on hand, not unrestricted; B7 a transfer put back counted as an issue only; duplicate DEN/zone keys; audit tail without the audit permission | `test_the_pending_card_names_what_waits_and_links_to_the_br_inbox`, `test_failed_sign_ins_count_the_keycloak_login_errors`, `test_a_store_that_ran_down_to_nothing_shows_zero_not_its_old_value`, `test_the_window_is_exactly_twelve_months`, `test_the_trend_never_has_more_than_twelve_months`, `test_every_store_with_a_warehouse_gets_a_snapshot_whatever_its_status`, `test_the_audit_tail_needs_the_audit_permission`, `test_the_hq_groups_have_unique_keys_and_english_names`; B6/B7 by code (see TODO) |
| 7.2 Dashboards UI | BUGS | Blank pending card; pending, transfer and KPI links went to routes some roles may not open (`/approvals`, `/br/transfer`); requester (MOBILE) landed on an error; 13-month trend with duplicate key; Latin digits in Bangla; dead-stock key collision; KPI links ignored the chosen store; English UI showed Bangla names; Reports page `q` input unbound | vitest: pending links, MOBILE, Bangla digits, English names, `?open=` with office and q; `test_narrowing_to_one_store_puts_that_store_in_the_report_links` |

Phase-wide checks: the authorization matrix lists `/br/dashboard/<kind>/` (member); i18n parity OK; no secrets or `print`; migrations `0001` and `0002` add only (`has_state` default true); DATABASE.md, API.md, `docs/modules/br_dash.md` and MANUALS (TC-DASH-01..06) updated; D-BR-044 and D-BR-045 record the value factor and the SVG charts.

Not fixed here (logged, not bugs): see TODO.md "Left TBD (audit 7, 2026-12-23)" and "Left TBD (7.2)": screenshots of the six variants, sparkline, query count, return denominator for non-ACTIVE stores.

Final verdict: **CLEAN** once `make test`, `make lint` and `make migrate-check` are green (see the commit message).
