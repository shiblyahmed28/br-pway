# What exists and what must change

Result of the review of 28 December 2026: the code, the tests and the papers were compared with `docs/WORKFLOW.md`. The backend is worth keeping. The web screens and the map view are rebuilt, the mobile web pages are replaced by a Flutter app, and the link to the old base product is cut.

This is the review of the first build and is kept as it was written. State on 29 December 2026: every row below is closed, only CO-202 is open. **New gaps and bugs are listed in `TODO.md` only.**

## Proven by a test or by comparing papers
| Id | Finding | Step |
|---|---|---|
| BUG-201 | Issue limits are applied to direct stock out only. Requisitions ignore them | 13.2 |
| BUG-202 | The "In-Charge approval" switch does nothing for requisitions | 13.4 |
| BUG-203 | A keeper can post an issue through the older stock document API, without a BR challan or OTP | 13.3 |
| BUG-204 | A late receipt lands in the wrong month on B.R.E/1730 | 13.5 |
| BUG-205 | `apps/br_org/tests/test_br_setup.py::test_index_matches_the_module_docs` fails: five settings are missing from the module docs | 11.1 |
| CO-201 | A transfer order holds one item only | 13.6 |
| CO-202 | The B.R.E/1730 print does not match BR's form | 14.3 |
| CO-203 | The Store In-Charge's own entries skip approval | 13.1 |

## Kept
Ledger and posting service, six stock states, categories and conditions, office tree and scope, approval engine, CloudXino adapter, notification matrix, item clean-up, physical count, purchase requisition, report catalogue, map tables, audit log, tests.

## Replaced
| Old | New | In |
|---|---|---|
| A separate identity server | Own login: mobile number, password and OTP on the website; mobile number, OTP and a PIN in the app | Phase 12 |
| Green theme, sidebar shell, Ant Design default look | `docs/mockup/theme.html` | Phase 15; theme, shell and shared parts done in 15.1, each page follows in 15.2 to 15.9 |
| MapLibre page with loose segments | Station-to-station map with panels | Phase 16 |
| HQ dashboard | DG, ADG and CE dashboards | Phase 17 |
| Mobile web pages `/m/` | Flutter app | Phase 18 |
| Rules, remote and change requests | Own project, all code editable | Phase 11 |

## Not checked in the review
The full Docker stack was not started, and not every line of code was read. Step 11.1 runs all gates first and logs anything that fails.
