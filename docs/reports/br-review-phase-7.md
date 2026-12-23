# BR review: phase 7 (dashboards), 2026-12-23

`phase-reviewer` run on master at `3ba5329`. Verdict: **PASS WITH FIXES**. No blocker; no store-data scope leak (`?offices=` only narrows, the cache key holds organization, user, type, scope and day, links carry no user-controlled value).

Fixed in the close commit (with tests): S1 `--rebuild` no longer overwrites a real nightly state; S2 (part) failed sign-ins only for who may read the login history, members only, last 24 h, deliveries filtered by organization; S3 active users and the 24 h label; S5 the reorder card and the top-used bars link to the report with the chosen store; S6 the nightly job fills missed days and isolates a failing store; S10 (part) a text table for the trend, scroll for the stores table, `role="status"`; S11 module doc, DEPLOY first-run step; N1 NUL bytes and long `offices` lists; N2 URL-encoded link values; N5 the Current stock tile checks `br.stock.view`; S8 (part) stronger cache, reorder and HQ tests.

Logged in TODO.md "Left TBD (review 7)": S2 audit tail scope, S4 tile versus report filters, S7 query cost, S8 exact-figure tests, S9 screenshots/sparkline/HQ stores table (owner), N3 to N8.
