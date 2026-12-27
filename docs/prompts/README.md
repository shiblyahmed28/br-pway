# Build prompts: BR P-Way MMS, phases 11 to 19

Phases 0 to 10 were the first build. This is the rebuild on top of it: 49 steps and 9 audits. Run them in order.

## How to run
- One step: `/start-task 11.1`. It finds the prompt here, builds, tests, updates the documents, commits and pushes.
- A phase is closed by `/phase-audit 11`, best in a fresh session with opus.
- Without stops: `/auto-mode`, or `/auto-mode stop after phase 13`.
- Another tool than Claude Code: paste the prompt file of the step. It stands on its own.
- When a session gets long, finish the step and start a new session. Nothing is kept in the chat; everything is in the files.

## Order and models
| Step | Prompt | Model |
|---|---|---|
| **Phase 11** | **Own project, clean rules and gates** | |
| 11.1 | [Rules, tracking and quality gates](phase-11-01-rules-and-gates.md) | opus |
| 11.2 | [Remove the Smart Inventory name, link and unused parts](phase-11-02-cut-smart-inventory.md) | sonnet |
| 11.3 | [Master settings: every rule in one place, proven by tests](phase-11-03-master-settings.md) | opus |
| 11.99 | [Phase audit](phase-11-99-audit.md) | opus |
| **Phase 12** | **Login by mobile number, people and offices** | |
| 12.1 | [Login by mobile number and OTP: backend](phase-12-01-otp-login-backend.md) | opus |
| 12.2 | [Remove Keycloak and connect the web app](phase-12-02-remove-keycloak.md) | opus |
| 12.3 | [Store names, acting persons and stores going live](phase-12-03-offices-acting-live.md) | opus |
| 12.99 | [Phase audit](phase-12-99-audit.md) | opus |
| **Phase 13** | **Store workflows as decided** | |
| 13.1 | [One approval rule book](phase-13-01-approval-rules.md) | opus |
| 13.2 | [Limits per post and item, per issue and per month](phase-13-02-issue-limits.md) | opus |
| 13.3 | [Direct stock out](phase-13-03-direct-stock-out.md) | opus |
| 13.4 | [Requisition from request to stock out](phase-13-04-requisition.md) | opus |
| 13.5 | [Stock in, real date and late entry](phase-13-05-stock-in-late-entry.md) | opus |
| 13.6 | [Store-to-store transfer with several items](phase-13-06-transfers.md) | opus |
| 13.7 | [Returns, recovery, damage, category move, count, opening stock](phase-13-07-other-store-work.md) | opus |
| 13.8 | [Purchase requisition with CE step](phase-13-08-purchase-requisition.md) | sonnet |
| 13.99 | [Phase audit](phase-13-99-audit.md) | opus |
| **Phase 14** | **Official papers and messages** | |
| 14.1 | [Memo number management](phase-14-01-memo-numbers.md) | opus |
| 14.2 | [Challan, gate pass and genuineness check](phase-14-02-challan-gate-pass.md) | sonnet |
| 14.3 | [B.R.E/1730 as BR prints it](phase-14-03-bre-1730.md) | opus |
| 14.4 | [Draft, check, submit, lock, re-open](phase-14-04-monthly-steps.md) | sonnet |
| 14.5 | [SMS, push, bell and e-mail](phase-14-05-messages.md) | sonnet |
| 14.99 | [Phase audit](phase-14-99-audit.md) | opus |
| **Phase 15** | **New web screens** | |
| 15.1 | [Theme, shell and shared parts](phase-15-01-theme-shell.md) | opus |
| 15.2 | [Public home page and login](phase-15-02-public-home-login.md) | sonnet |
| 15.3 | [Home of SSAE and Store Keeper](phase-15-03-store-home.md) | opus |
| 15.4 | [Stock out and requisition screens](phase-15-04-screens-out-req.md) | sonnet |
| 15.5 | [Stock in and transfer screens](phase-15-05-screens-in-transfer.md) | sonnet |
| 15.6 | [Stock, returns, damage, count, purchase](phase-15-06-screens-stock-work.md) | sonnet |
| 15.7 | [Monthly return and reports](phase-15-07-screens-return-reports.md) | sonnet |
| 15.8 | [Home of AEN/SAEN and DEN, approvals](phase-15-08-officer-screens.md) | sonnet |
| 15.9 | [Admin: settings, limits, memo numbers, people, offices, items](phase-15-09-admin-screens.md) | sonnet |
| 15.10 | [Remove the old web app parts](phase-15-10-remove-old-ui.md) | sonnet |
| 15.99 | [Phase audit](phase-15-99-audit.md) | opus |
| **Phase 16** | **Rail map** | |
| 16.1 | [Real track, stations and sections](phase-16-01-track-data.md) | opus |
| 16.2 | [Interactive map screen](phase-16-02-map-screen.md) | opus |
| 16.3 | [Station pages and corrections by the Admin](phase-16-03-map-edit.md) | sonnet |
| 16.99 | [Phase audit](phase-16-99-audit.md) | opus |
| **Phase 17** | **Dashboards for DG, ADG and CE** | |
| 17.1 | [KPI data per store and month](phase-17-01-kpi-data.md) | opus |
| 17.2 | [API for the management pages](phase-17-02-management-api.md) | opus |
| 17.3 | [DG, ADG and CE pages](phase-17-03-management-screens.md) | sonnet |
| 17.4 | [Monthly summary by e-mail](phase-17-04-management-report.md) | sonnet |
| 17.99 | [Phase audit](phase-17-99-audit.md) | opus |
| **Phase 18** | **Flutter app** | |
| 18.1 | [Flutter project, gates and theme](phase-18-01-app-base.md) | opus |
| 18.2 | [Login, PIN and push](phase-18-02-app-login-push.md) | opus |
| 18.3 | [Work without internet and safe sending](phase-18-03-app-offline.md) | opus |
| 18.4 | [Screens for mate, keyman and wayman](phase-18-04-app-field.md) | sonnet |
| 18.5 | [Screens for Store Keeper and SSAE](phase-18-05-app-store.md) | sonnet |
| 18.6 | [Screens for AEN/SAEN and DEN](phase-18-06-app-officers.md) | sonnet |
| 18.7 | [DG, ADG, CE pages and the map](phase-18-07-app-management-map.md) | sonnet |
| 18.8 | [APK, versions and end of the mobile web pages](phase-18-08-app-release.md) | opus |
| 18.99 | [Phase audit](phase-18-99-audit.md) | opus |
| **Phase 19** | **Ready for the pilot** | |
| 19.1 | [Demo data for the new flows](phase-19-01-demo-story.md) | sonnet |
| 19.2 | [Whole workflow and every setting](phase-19-02-full-check.md) | opus |
| 19.3 | [Production server, backup and watch](phase-19-03-production.md) | sonnet |
| 19.4 | [User guides in Bangla](phase-19-04-manuals.md) | sonnet |
| 19.5 | [Real offices, people and items](phase-19-05-real-data.md) | sonnet |
| 19.99 | [Phase audit](phase-19-99-audit.md) | opus |

## What must be ready for a person to look at
| After phase | Look at |
|---|---|
| 13 | The workflows in Chrome, still in the old look |
| 14 | Printed challan and B.R.E/1730, next to BR's paper |
| 15 | All web screens |
| 16 | The rail map |
| 17 | DG, ADG and CE pages. This is a good moment to show BR |
| 18 | The app on real phones |
| 19 | The whole system on a clean server |
