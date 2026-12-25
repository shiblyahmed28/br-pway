# ToR compliance: how BR P-Way MMS answers the draft Terms of Reference

Written in prompt 10.4 (2026-12-25). It maps what the draft ToR (October 2025) asks to what is built, says plainly what is not, and shows where to see it.

**About the clause numbers.** The ToR text itself is not in this repository. The only clause numbers known here are §3.4 and §5 (named in prompt 10.4). The other rows go by subject, from `REQUIREMENTS.md`, which was written from the ToR. TBD (ask): the ToR file, to put the exact clause number on every row and to check the list of 20 core features word by word.

Status: **Built** · **Built differently** (the aim is met another way, reason given) · **Partly** · **Not built**.

## A. Architecture (ToR §3.4 and §5)

| ToR asks | Status | How it is done | Where to see it |
|---|---|---|---|
| Microservices | Built differently | One application of separate modules (one Django app per module, with import rules checked by `make lint`), running as separate containers for web, API, background work, schedule, sign-in and database. 49 stores and about 300 office users do not need more, and one database keeps stock and papers in one transaction | D-BR-002 (`DECISIONS.md`), `docker-compose.yml` |
| A database per depot | Built differently | One PostgreSQL database. Every business row carries its office, and every query is cut to the offices of the person's role on the server; an office outside it answers "not found". Separation is by the application: PostgreSQL row-level security is **not** switched on; it can be added as a second fence | `br_org.selectors`, `backend/tests/authz/`, `test_scope_matrix` |
| Containers | Built | Docker Compose: postgres, redis, backend, worker, beat, keycloak, frontend, nginx | `docker-compose.yml`, `docker-compose.prod.yml` |
| API gateway | Built | Nginx is the only open port: app, `/api/`, `/auth/`, `/maps/`, with security headers | `deploy/nginx/`, `deploy/extra-nginx/maps.conf` |
| Authentication service | Built | Keycloak for name and password; a one-time code by e-mail or SMS after it (D-BR-006) | Sign-in; `docs/modules/br_comms.md` |
| Configuration service | Built | Settings registry in the database: limits, approval steps, due dates, OTP channel, changed on screen and written to the audit log | Store settings; Master settings |
| Central logging and monitoring | Partly | Structured JSON logs with a request number, health addresses, a smoke script. Prometheus, Grafana and Loki are **not** installed | `docker compose logs`, `deploy/br/smoke.sh` |
| Reporting store | Built differently | A nightly snapshot per store feeds the dashboards; reports read the stock ledger directly | `br_dash_dailysnapshot` |
| Backup and recovery | Built | Script for both databases and the attached files, a restore script and a restore test. Tested locally on 2026-12-25. How much data may be lost (RPO) is the time between two backups: TBD (ask) the figure BR wants | `deploy/scripts/backup.sh`, `deploy/br/restore-test.sh` |
| Audit trail | Built | Append-only audit log of who changed what and when; stock movements are never changed, only reversed | Administration → Audit log |
| Hosting | Partly | Runs on one Linux server. Not deployed to a BR or national data centre yet: the server and address are TBD (ask) | `DEPLOY.md` |

## B. Functions

| Function | Status | Screen | Prompts |
|---|---|---|---|
| Office hierarchy, organogram, roles per office | Built | Organogram, Users & roles | 1.1 to 1.6 |
| Employees, sections and gangs | Built | Users & roles, Gangs | 1.4 to 1.6 |
| Item master with one unique code per item | Built. BR has not approved the cleaned list yet | Item master, Clean-up | 3.1, 3.2 |
| Opening stock by screen or Excel | Built | Opening stock | 3.4 |
| Current stock in five categories, three conditions, six states | Built | Current stock | 4.8 |
| Stock in, also against a purchase requisition, project or contract | Built | Stock in | 4.4 |
| Direct stock out with one-time code and challan | Built | Direct stock out | 4.3 |
| Issue limits per store with approval above them | Built | Store settings, Approvals | 4.1, 4.2 |
| Requisition from the phone or the office | Built | Requisitions, phone app | 4.5, 9.1 |
| Return, recovered material, damage, category move | Built | Returns | 4.5, 4.6 |
| Physical count and adjustment | Built | Physical audit | 4.7 |
| Store-to-store transfer with gate pass and inspection | Built. BR has no gate pass form, so the layout is ours (D-BR-085) | Transfer | 5.1, 5.2 |
| Purchase requisition with approval chain and supply tracking | Built | Purchase requisition | 5.3 |
| Monthly return B.R.E/1730, locked after submission | Built. To be compared with a real filled return | Monthly return | 6.2, 6.3 |
| 27 reports on screen, in PDF, Excel and Word, also by e-mail on a schedule | Built | Reports | 6.4 to 6.6 |
| Dashboards by role | Built | Dashboard | 7.x |
| Rail map with responsible offices | Built on approximate OpenStreetMap data; BR has not confirmed lines and boundaries | Rail map | 8.x |
| Notifications in the app, by e-mail and SMS | Partly. The CloudXino gateway is built but no real SMS has been sent: it waits for the keys | Notification settings | 2.x |
| Phone app | Built as a web app that can be installed; there is no Play Store app | `/m` | 9.1 to 9.3 |
| Bangla and English | Built | Header, every screen | all |

## C. Not in this version
Barcode label printers, link to an HRM system, e-GP, forecasting, a native Android app, push messages. They are listed as "later" in `REQUIREMENTS.md` §3.
