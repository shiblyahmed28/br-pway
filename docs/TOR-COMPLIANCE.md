# ToR compliance: how BR P-Way MMS answers the draft Terms of Reference

Written on 2026-12-25, brought up to date on 2026-12-29 (after step 13.8). It maps what the draft ToR (October 2025) asks to what is built, says plainly what is not, and shows where to see it.

**About the clause numbers.** The ToR text itself is not in this repository. The only clause numbers known here are §3.4 and §5 (named in prompt 10.4). The other rows go by subject, from `REQUIREMENTS.md`, which was written from the ToR. Asked in `TODO.md`: the ToR file, to put the exact clause number on every row and to check the list of 20 core features word by word.

Status: **Built** · **Built differently** (the aim is met another way, reason given) · **Partly** · **Not built**.

## A. Architecture (ToR §3.4 and §5)

| ToR asks | Status | How it is done | Where to see it |
|---|---|---|---|
| Microservices | Built differently | One application of separate modules (one Django app per module; business rules only in each module's service layer), running as separate containers for web, API, background work, schedule and database. 49 stores and about 300 office users do not need more, and one database keeps stock and papers in one transaction | D-BR-002 (`DECISIONS.md`), `docker-compose.yml` |
| A database per depot | Built differently | One PostgreSQL database. Every business paper carries its office (its lines through the paper), stock carries its store, and every query is cut to the offices of the person's role on the server; an office outside it answers "not found". Separation is by the application: PostgreSQL row-level security is **not** switched on; it can be added as a second fence | `br_org.selectors`; tests: `backend/tests/authz/`, `test_scope_matrix`, and the scope tests of each module (reports, purchase, transfer, dashboard) |
| Containers | Built | Docker Compose: postgres, redis, backend, worker, beat, frontend, nginx | `docker-compose.yml`, `docker-compose.prod.yml` |
| API gateway | Built | In production Nginx is the only open port (a development start also opens the database and the mail catcher, on the machine itself only): app, `/api/`, `/maps/`, with security headers | `deploy/nginx/`, `deploy/extra-nginx/maps.conf` |
| Authentication service | Built | Our own login: mobile number and password, then a one-time code by SMS or e-mail, e-mail as long as no SMS key is set (D-BR-124, D-BR-125) | Login; `docs/modules/login.md` |
| Configuration service | Built | Kept in the database, changed on screen and written to the audit log: due dates, approval chains, OTP channel (settings registry) and issue limits with their steps (own table). Which SMS gateway and mail server are used is set in `.env` on the server | Store settings, and Master settings from the links there |
| Central logging and monitoring | Partly | Structured JSON logs of the application and background work with a request number, plain web server lines, health addresses, a smoke script. Prometheus, Grafana and Loki are **not** installed | `docker compose logs`, `deploy/br/smoke.sh` |
| Reporting store | Built differently | A nightly snapshot per store feeds the trend charts. The other dashboard figures and the reports read the live stock ledger and papers, so they are never a day old | `br_dash_dailysnapshot` |
| Backup and recovery | Built | Script for the database and the attached files, a restore script and a restore test. Tested locally on 2026-12-25 (the database was restored and its ledger verified; the files were only checked). The nightly run is one line in the server's cron (`DEPLOY.md` B8), set by whoever installs it. How much data may be lost (RPO) is the time between two backups; the figure is asked in `TODO.md` | `deploy/scripts/backup.sh`, `deploy/br/restore-test.sh` |
| Audit trail | Built | Append-only audit log of who changed what and when; stock movements are never changed, only reversed. Against emptying a whole table a separate database role is needed, which the installer sets up (`DEPLOY.md` B) | Administration → Audit log (people with the audit permission) |
| Hosting | Partly | Runs on one Linux server. Not deployed to a BR or national data centre yet: the server and address are asked in `TODO.md` | `DEPLOY.md` |

## B. The 20 core features

Our own list and numbering; the ToR text decides the final one (see above).

| No. | Function | Status | Screen | Prompts |
|---|---|---|---|---|
| 1 | Office hierarchy, organogram, roles per office | Built | Organogram, Users & roles | 1.1 to 1.6 |
| 2 | Employees, sections and gangs | Built | Users & roles, Gangs | 1.4 to 1.6 |
| 3 | Item master with one unique code per item | Built. BR has not approved the cleaned list yet | Item master, Clean-up | 3.1, 3.2 |
| 4 | Opening stock by screen or Excel | Built | Opening stock | 3.4 |
| 5 | Current stock in five categories, three conditions, six states | Built | Current stock | 4.8 |
| 6 | Stock in, also against a purchase requisition, project or contract | Built | Stock in | 4.4 |
| 7 | Direct stock out with one-time code and challan | Built. The code goes to the SSAE | Direct stock out | 13.3 |
| 8 | Limits per post and item, per issue and per month, with approval above them | Built | Store settings, Approvals | 13.2 |
| 9 | Requisition from the phone or the office | Built | Requisitions, phone app | 13.4 |
| 10 | Return, recovered material, damage, category move | Built | Returns | 13.7 |
| 11 | Physical count and adjustment | Built | Physical audit | 4.7 |
| 12 | Store-to-store transfer with gate pass and inspection | Built. BR has no gate pass form, so the layout is ours (D-BR-085) | Transfer | 13.6 |
| 13 | Purchase requisition with approval chain and supply tracking | Built | Purchase requisition | 13.8 |
| 14 | Monthly return B.R.E/1730, locked after submission | Partly. The steps work, but the print does not match BR's form yet (step 14.3) | Monthly return | 6.2, 6.3 |
| 15 | 27 reports on screen, in PDF, Excel and Word, also by e-mail on a schedule | Built | Reports | 6.4 to 6.6 |
| 16 | Dashboards by role | Built | Dashboard | 7.x |
| 17 | Rail map with responsible offices | Built on approximate OpenStreetMap data; BR has not confirmed lines and boundaries | Rail map | 8.x |
| 18 | Notifications in the app, by push, SMS and e-mail | Partly. The CloudXino gateway and Firebase push are built, but no real SMS or push has been sent: both wait for the keys | Notification matrix | 2.x |
| 19 | Phone app | Built as a web app that can be installed; a Flutter app for Android replaces it in phase 18 | `/m` | 9.1 to 9.3 |
| 20 | Bangla and English | Built | Header, every screen | all |

## C. Not in this version
Planned: the Android app, which receives the push messages (phase 18). Not planned: barcode label printers, a link to an HRM system, e-GP, forecasting (`REQUIREMENTS.md` §3).
