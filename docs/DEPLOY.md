# Deployment: BR P-Way MMS

How to run the system on a developer's machine (A) and on the server (B). The base services (background jobs, backups, ledger protection) are described under "Base services" at the end.

## A. Localhost
```bash
git clone <br-repo-url> br-pway-mms && cd br-pway-mms
cp .env.example .env                                      # works as it is on a local machine; never commit .env
deploy/br/maps/fetch.sh                                   # the base map, about 190 MB; or copy the file from another machine
make up && make migrate && make seed-br                    # about 6 minutes from nothing
deploy/br/smoke.sh http://localhost:8080                  # must end with "smoke test passed"
```
`make seed-br` works on the empty database; `FIELD_ENCRYPTION_KEY` needs the special form of section B, step 2. The ports below are the defaults; `NGINX_HOST_PORT` in `.env` changes the first one, and `BR_PUBLIC_URL` must follow. The project's own machine uses 38080 (the address in `MANUALS.md` and the default of `smoke.sh`). `make seed` is not needed and would add a demo company that is not BR's.

**Start again from nothing** (deletes the database and the images built for this project; take `COMPOSE="docker compose" deploy/scripts/backup.sh` first if anything in it matters):
```bash
docker compose --profile dev down -v --rmi local
```
Then `make up` as above. Never `docker system prune` or `docker volume prune` on a machine with other projects.

| Service | URL |
|---|---|
| App (through nginx) | http://localhost:8080 |
| Mobile PWA | http://localhost:8080/m/ |
| Mailpit (dev email inbox, OTP codes) | http://localhost:8025 |
| Mock SMS outbox | http://localhost:8080/br/dev/sms-outbox |

### Base map file (needed from phase 8.2)
```bash
deploy/br/maps/fetch.sh          # downloads the pmtiles CLI and extracts Bangladesh (bbox 88.0,20.5,92.8,26.7, maxzoom 14)
                                 # → deploy/br/maps/bangladesh.pmtiles (~150–300 MB, git-ignored)
```
If the machine has no internet, copy the file from another machine. Nginx serves it at `/maps/bangladesh.pmtiles`, with range requests enabled, through `deploy/extra-nginx/maps.conf` (a `location /maps/` that aliases `/srv/maps/`), which core's Nginx config reads with `include /etc/nginx/extra/*.conf;` (CR-108). `MAPS_DIR` (in `.env`, `./deploy/br/maps` here) is mounted at `/srv/maps`.
`fetch.sh` picks the newest daily build from the Protomaps builds list (https://maps.protomaps.com/builds/, files at `build.protomaps.com/YYYYMMDD.pmtiles`); set `PROTOMAPS_URL` to pin one, or `PMTILES_VERSION` for another CLI release. The data is OpenStreetMap (ODbL); the map shows "© OpenStreetMap contributors".
Without the file the map still opens, with a note and a plain background.

## B. VM, step by step
The owner deploys by hand (D-BR-102). These steps are written to stand alone. They were checked against the compose files, settings and scripts, **but the production files have never been started for BR** (section A was), nor have the host Nginx, TLS and real e-mail been tried. Expect to adjust something on the first run; "Base services" at the end explains the background (sizing, database roles, roll back). Needs Ubuntu 24.04 or similar with 4 processors, 8 GB memory and 40 GB disk (an estimate, not measured), a domain name that points to it, and:
```bash
sudo apt install -y docker.io docker-compose-v2 git nginx certbot python3-certbot-nginx
sudo usermod -aG docker $USER     # then sign in again
```
Compose must be 2.24 or newer (`docker compose version`): the production file uses `!override`.

**1. Code**
```bash
sudo mkdir -p /opt/br-pway-mms && sudo chown $USER /opt/br-pway-mms
git clone <br-repo-url> /opt/br-pway-mms && cd /opt/br-pway-mms
git checkout v1.0-demo          # the tag to run
cp .env.example .env && chmod 600 .env      # fill it as below; it is never committed
```

**2. `.env`.** Generate every secret on the VM (for example `openssl rand -hex 32`), and keep a copy of the file in a safe place: without `FIELD_ENCRYPTION_KEY` a backup cannot be used. That key has its own form; make it with `openssl rand -base64 32 | tr '+/' '-_'`.

| Variable | Value on the VM |
|---|---|
| `COMPOSE_PROJECT_NAME` | `br-pway-mms`, also the default. It names the containers and the data volumes: **keep the value an install was started with**, or it comes up empty beside its old data |
| `DJANGO_DEBUG` | `false` |
| `DJANGO_SECRET_KEY`, `FIELD_ENCRYPTION_KEY`, `POSTGRES_PASSWORD` | generated, each one different |
| `APP_HOSTNAME`, `APP_PUBLIC_URL` | `pway.example.org`, `https://pway.example.org` |
| `BR_PUBLIC_URL` | the same as `APP_PUBLIC_URL`, or the links in e-mails point to localhost |
| `APP_PORT` | a free local port for the host Nginx, default `8088` |
| `MAPS_DIR` | `./deploy/br/maps`, or the folder that holds `bangladesh.pmtiles` |
| `BR_DEFAULT_LANG`, `VITE_DEFAULT_LANG` | `bn`, `bn` (as in the example file) |
| `BR_DEMO_MODE`, `SEED_DEMO_PASSWORD` | demo server: `true` and a password of your choice for the demo users (at least 12 characters, because the Admin is one of them). With `true` every signed-in person can read the mock SMS outbox, sign-in codes of others included: a demo server must hold no real people. Real install: `false` and empty |
| `BR_SEED_WORKERS` | demo server: `2`, as the production file gives the backend two processors and 1 GB |
| E-mail | see step 3 |

**3. E-mail, which also carries the sign-in codes**
- *Demo server:* the demo users have invented addresses (`...@pway.example`), so with a real mail server **no code would arrive and nobody could sign in**. Use the mail catcher: `EMAIL_MODE=mailpit`, `EMAIL_HOST=mailpit`, `EMAIL_PORT=1025`, and add `--profile dev` to the compose command below. Its inbox listens on the VM only; read it through a tunnel: `ssh -L 8025:127.0.0.1:8025 <user>@<vm>`, then http://localhost:8025. Anyone who can read it can sign in as any demo user, so do not publish it.
- *Real users:* `EMAIL_MODE=gmail` and the Gmail values ("E-mail and SMS" below). With a real SMS provider codes go by SMS, and by e-mail when a person asks for that.

**4. Map file.** Copy `bangladesh.pmtiles` into `MAPS_DIR` (it is not in git), or make it with `deploy/br/maps/fetch.sh`. `deploy/extra-nginx/maps.conf` is already mounted.

**5. Start**
```bash
export COMPOSE="docker compose -f docker-compose.yml -f docker-compose.prod.yml -f deploy/br/compose.prod.yml"   # demo server: add --profile dev
$COMPOSE up -d --build --wait
$COMPOSE exec backend python manage.py migrate
```
Then, on a *demo server*:
```bash
$COMPOSE exec backend python manage.py seed_br_demo
```
or on a *real install* (never the demo seed there; it refuses to write stock while `BR_DEMO_MODE` is `false`):
```bash
$COMPOSE exec backend python manage.py br_setup
$COMPOSE exec backend python manage.py create_super_admin --username <name> --email <address> --name "<full name>"
$COMPOSE exec backend python manage.py set_login_password --username <name> --mobile <01XXXXXXXXX>   # asks for a password, 12 characters or more
$COMPOSE exec backend python manage.py br_setup --structure
```
`--structure` makes the office levels, the 83 offices of the organogram with their stores and roles, the role `BR-ADMIN` for further administrators, designations, work types, units and item groups, and no person, item or stock (D-BR-106). After it the administrator enters: employees and users (Users & roles), items (Clean-up or Item master), sections and gangs, opening stock per store. Codes must arrive before (SMS or e-mail), as every login asks for one.

If `seed_br_demo` is interrupted, do not run it again as it is: it takes the half-told history for complete. Run it with `--fresh`.

Do not use `make up` on the VM: it takes the development file alone and would replace the production containers.

**6. Host Nginx and TLS.** Proxy the domain to `http://127.0.0.1:<APP_PORT>` with the block under "Host Nginx" at the end of this file, then `sudo certbot --nginx -d <domain>`.

**7. Check.** Both must end without a FAIL line; neither signs in or changes anything.
```bash
deploy/br/smoke.sh https://<domain>
LEDGER=1 deploy/scripts/smoke.sh https://<domain>
```
Then sign in as one user and walk the demo script in `docs/MANUALS.md`.

**8. Backups.** Nothing makes a backup by itself. `crontab -e`, every night at 01:30, keeping 14 days:
```
30 1 * * * cd /opt/br-pway-mms && deploy/scripts/backup.sh >> backups/backup.log 2>&1 && find backups -mindepth 1 -maxdepth 1 -type d -mtime +14 -exec rm -r {} +
```
Copy the newest folder to another machine as well (for example `rsync` from there); the time between two backups is what can be lost. Now and then `deploy/br/restore-test.sh backups/<time>`: it loads the backup into a scratch database, verifies the ledger there and drops it again. Tested locally 2026-12-25: 159 tables, the same number of rows in each. The test loads the application database; the attached files are only listed. In a backup of before 12.2 there is a second dump, `keycloak.dump`: it is only checked by its checksum.

**Restore for real.** This replaces the database and the attached files with the backup; everything newer is lost. `.env` must hold the `FIELD_ENCRYPTION_KEY` of that time. Set `COMPOSE` with all three files as in step 5 first: the script then starts the same containers that step 5 started.
```bash
deploy/scripts/restore.sh backups/<time> --yes
```

**The ledger against TRUNCATE (real install).** The database refuses to change or delete stock movements and audit rows, but the application connects as the owner of the tables, who could still empty them. To close that, give the application a second database role and run `harden_privileges` after every `migrate`, as described under "Database roles and the ledger" at the end. The steps above do not do it.

**Updating later** (in a new terminal set `COMPOSE` as in step 5 first):
```bash
deploy/scripts/backup.sh
git fetch --tags && git checkout <tag>
$COMPOSE up -d --build --wait
$COMPOSE exec backend python manage.py migrate
$COMPOSE exec backend python manage.py br_sync_roles --dry-run     # then without --dry-run
$COMPOSE restart nginx                                      # it does not notice a changed configuration file
```
Then step 7.

### Deployment log
The owner fills in the VM.

| Date | Where | Version | Steps | Smoke script | Restore test |
|---|---|---|---|---|---|
| 2026-12-25 | localhost, section A | `master`, 10.3 | [x] all containers, volumes and images of this project deleted (a tested backup first) · [x] `make up` 1 min · [x] `make migrate` 1 min · [x] `make seed-br` 4 min: 83 offices, 45 stores, 14,774 movements | [x] passed, 8 checks | [x] passed, ledger verified |
| 2026-12-26 | localhost, section A (handoff check) | `master`, `4bbd95a` | [x] backup (`pg_dumpall`, 13 MB) restored into a throw-away Postgres and checked first · [x] this project's 9 containers, 2 volumes, network and 5 images deleted, build cache cleared · [x] `make up` 2 min, all 9 services healthy · [x] migrations applied by the backend on start · [x] `make seed-br` 9 min (the history step is the slow part) | [x] passed (walks in Chrome, see `docs/TEST-CASES.md` run log) | [x] restore of the dump into an empty Postgres: 79 messages, 84 offices read back |
| | VM, section B | | | | |

## Updating an install made before 11.2
The database got a new name. It is written into the data at the first start, so **a running install keeps its own**: leave the lines `COMPOSE_PROJECT_NAME`, `POSTGRES_*` and `DATABASE_URL` of its `.env` as they are, and do not copy the new ones from `.env.example`. If one of these lines is missing, add it with the value the install was started with **before** the update. Then `make up`, `make migrate` and `make br-setup` (it switches off the permissions of the removed parts).

## Updating an install made before 13.8
`make migrate`. It takes the right to start a purchase requisition away from the keeper roles; roles an admin changed by hand lose it too. The SSAE starts it now. Drafts stay and the SSAE can send them. No command after it.

## Updating an install made before 13.3
1. `make migrate`, then restart `beat` and `worker`: `beat` sends the daily list of all stock out at 07:30.
2. From now on the code of a stock out goes to the SSAE of the store. Every store needs an SSAE with a mobile number or an e-mail address, or a person who acts for them. If the setting `br.otp.direct_out_recipient` was changed by hand before, look at it under Master settings.
3. The switch "In-Charge approval" of a direct stock out is gone; an old value stays in the table, unread. Papers that wait for the SSAE can still be answered.

## Updating an install made before 13.2
`make migrate`. It copies the old limits to the new table and prints how many: every limit of a store becomes four, one per post, with the same quantities. If it says that some had an amount in taka, those amounts are not used any more. No command after it.

## Updating an install made before 13.1
`make migrate`, then `docker compose exec backend python manage.py br_sync_roles --dry-run` and again without `--dry-run`: the SSAE, AEN, SAEN and DEN get the rights to answer stock in and category moves, the store to ask for a reversal and the AEN and SAEN to answer it. Papers that are waiting keep the steps they were sent with. Restart `beat` and `worker`, which send the reminders.

## Updating an install made before 12.3
1. `make migrate` writes the shown names (`SSAE/WAY-…`) and the new states. A store with any stock paper becomes live, every other store becomes "in preparation".
2. `docker compose exec backend python manage.py br_sync_roles --dry-run`, then without `--dry-run`: the officers and the Admin get the right to name acting persons. (The command also registers rights that came with an update.)
3. The Admin turns the remaining stores live one by one, in the organogram.

## Updating an install made before 12.2
Keycloak is gone; everybody logs in with the mobile number. No old password is copied.
1. Backup first (`deploy/scripts/backup.sh`).
2. New code, then start with `--remove-orphans`, so that the old container stops: `$COMPOSE up -d --build --wait --remove-orphans` (local: `docker compose --profile dev up -d --build --wait --remove-orphans`).
3. `migrate`. Mobile numbers change from `+8801…` to `01…`.
4. `python manage.py list_login_numbers`: these people cannot log in. Give them their own number on Users & roles.
5. The first Admin of an install without staff records: `python manage.py set_login_password --username <name> --mobile <number>`.
6. Everybody else opens `/login/first` once: number, code, new password. On a demo, `make seed-br` gives the demo people the demo password.
7. Host Nginx: remove the block for `/auth/(admin|realms/master)`.

The lines `KEYCLOAK_*`, `KC_*` and `BR_OTP_GATE` in `.env` are not read any more and can go. The database `keycloak` stays where it is, unused. It holds the old accounts, so nothing deletes it by itself; when you are sure, back it up and drop it by hand.

## Environment variables added by BR
| Variable | Purpose | Example |
|---|---|---|
| `EMAIL_MODE` | `mailpit` (dev) or `gmail` | `mailpit` |
| `EMAIL_HOST`, `EMAIL_PORT`, `EMAIL_USE_TLS` | SMTP (Gmail: smtp.gmail.com, 587, true) | |
| `EMAIL_HOST_USER`, `EMAIL_HOST_PASSWORD` | Gmail account + **app password** (only in `.env`) | |
| `DEFAULT_FROM_EMAIL` | Sender | `P-Way MMS <noreply@example.com>` |
| `SMS_PROVIDER` | `mock` \| `cloudxino` (the chosen gateway). Any other name stops with an error | `mock` |
| `SMS_API_KEY`, `SMS_API_SECRET`, `SMS_SENDER_ID` | Gateway credentials. CloudXino needs the key and the secret (only in `.env`); check them with `make sms-check`. Without them nothing is sent and the Admin page names the missing one | |
| `PUSH_PROVIDER` | `mock` \| `fcm` (Firebase) | `mock` |
| `FCM_SERVICE_ACCOUNT_FILE` | Path on the host of the service account file of the Firebase project (JSON, a secret, never in git). Compose mounts it read-only as `/run/fcm.json` | empty |
| `BR_ADMIN_COPY_EMAIL` | Address that also receives the admin events (new office, new user, locked account, e-mail cap) | `admin@example.org` |
| `BR_PUBLIC_URL` | The address people open; used in the messages about a new login or password | `https://pway.example.org` |
| `BR_MAILPIT_HOST`, `BR_MAILPIT_PORT` | Where `EMAIL_MODE=mailpit` sends (dev inbox) | `mailpit`, `1025` |
| `OTP_FIXED_CODE` | One login code that always works, for a demo on the own computer only (needs `DJANGO_DEBUG=true` and `BR_DEMO_MODE=true`). Production refuses to start when it is set | empty |
| `MAPS_DIR` | Folder with `bangladesh.pmtiles` | `/opt/br-pway-mms/maps` |
| `BR_DEMO_MODE` | Demo installs only: shows the mock SMS outbox and allows `make seed-br-reset`, which **clears all stock and documents**. Set it to `false` on a real install | `true` |
| `BR_SEED_WORKERS` | How many stores the demo seed writes at once; `0` = one per processor, at most 8 | `0` |
| `SEED_DEMO_PASSWORD` | Password the demo seed gives the demo users. Required when `DEBUG` is off; with `DEBUG` on the published `Demo@BR-12345` is the default. At least 12 characters. Refused while `BR_DEMO_MODE` is `false` | empty |
| `BR_DEFAULT_LANG` | Default UI language for the BR organisation (`bn` or `en`); the user's own choice wins | `bn` |
| `VITE_DEFAULT_LANG` | Build-time default UI language of the frontend (CR-107). Rebuild the `frontend` image after changing it | `bn` |

## Quality gates
```bash
make ci      # gate 1: status check, lint, types, all tests, missing migrations, production build
make e2e     # gate 2: the browser tests
```
`make e2e` starts its own stack (`br-pway-e2e`, `docker-compose.e2e.yml`): no open port, database in memory, settings from `deploy/e2e/e2e.env`. It does not read `.env` and does not touch the normal stack. To look for a failing test, keep the stack up: `scripts/e2e.sh up`, then `scripts/e2e.sh run br-phone` as often as needed, then `scripts/e2e.sh down`. Traces and pictures of failed tests are in `frontend/test-results/`.
When `@playwright/test` changes, change the image tag in `docker-compose.e2e.yml` to the same version.

## Troubleshooting
| Symptom | Fix |
|---|---|
| OTP email not arriving (Gmail) | Check the app password and that 2-Step Verification is on. Check the Gmail daily limit. Check the Delivery log page. |
| Map grey / no base map | The `.pmtiles` file is missing or Nginx range requests are blocked; check `curl -I -H "Range: bytes=0-100" /maps/bangladesh.pmtiles` |
| `make up` fails or builds stop with "no space left on device" | The images for this project are about 3.5 GB (3 x 1.1 GB for backend, worker and beat that share layers, plus the front end) and the database volume about 1 GB after the demo seed. Keep at least 10 GB free. Free space for this project only: `docker compose --profile dev down -v --rmi local`; the build cache of the machine is `docker builder prune -f` (it only slows the next build). Never `docker system prune` / `docker volume prune` on a machine with other projects. |
| The sign-in mail subject is in Bangla ("আপনার কোড 123456") | The default language of a new install is Bangla. The six digits are in the subject and in the body. |
| A new user gets two "role assigned" mails | Core's "Role granted" rule is still on: `make seed-br a="--only one_role_notice"` once (BR sends its own notice). |

## First run on a fresh install: `br_setup` (0.3)
After every update that changes role templates, run `docker compose exec backend python manage.py br_sync_roles` (`--dry-run` first; `--prune` also removes permissions a template dropped; customized roles are left alone). After `make migrate`, once: `make br-setup` (= `python manage.py br_setup`). It creates the Bangladesh Railway organisation, the BR terminology, switches off the SI modules BR does not use and syncs the BR permission codes. Running it again changes nothing; `--dry-run` (`make br-setup a=--dry-run`) shows what it would do. `--structure` adds the offices, roles and master data of a real install (section B, step 5). `seed_br_demo` (0.4) calls it too.

## Dashboard trend, first run (7.1)
After `make migrate` on a new or upgraded database run `python manage.py br_dash_backfill --months 12 --rebuild` once, so the trend charts have history. The 01:00 beat job (`br_dash.snapshot_nightly`) keeps it filled from then on.

## E-mail and SMS (2.1)
- **Modes.** `EMAIL_MODE=mailpit` sends to the dev inbox (host `mailpit`, port 1025, no TLS; read it at http://localhost:8025). `EMAIL_MODE=gmail` uses `EMAIL_HOST`, `EMAIL_PORT`, `EMAIL_USE_TLS`, `EMAIL_HOST_USER` and `EMAIL_HOST_PASSWORD` (an app password, only in `.env`). Gmail mode without a user and password leaves a FAILED row, never a crash.
- **Daily cap.** `br.email.daily_cap` (Master Settings, default 450) limits e-mails per Asia/Dhaka day. Over the cap a mail waits in `br_comms_emailoutbox` (QUEUED) for the next day, the Admin gets the `br.email.cap_reached` event once per day, and the beat job `br_comms.send_queued_emails` (00:05) sends the queue.
- **Test it.** `make mail-test TO=you@example.com` sends one message in the current mode and says `sent in mailpit mode to …`. In Mailpit mode open http://localhost:8025 to see it.
- **SMS.** `SMS_PROVIDER=mock` (default) writes messages to the mock outbox, shown at `/br/dev/sms-outbox` (menu: Master settings > Mock SMS outbox) while `BR_DEMO_MODE=true` or for people with `br.notify.log`. `cloudxino` sends real SMS through sms.cloudxino.com: create an API key there, put the key and secret in `.env`, set `SMS_PROVIDER=cloudxino`, restart backend and worker, run `python manage.py sms_check`. The sender is the setting `br.sms.sender`; when the account has not approved it, the account's default sender id is used. If the IP whitelist is on there, add the server's address. `make sms-check` shows the balance and sends nothing; `make sms-check to=01…` also sends one real SMS.
- **SMS limit.** `br.sms.daily_limit` (Master Settings, default 1000) counts SMS parts per day in Dhaka time. The Admin is warned at 80%. Above the limit only login codes, stock-out codes and login links are sent.
- **Push.** `PUSH_PROVIDER=mock` (default) sends nothing and writes the message to the delivery log. For real push: in the Firebase console open Project settings > Service accounts, generate a private key, put the file outside the repository, readable for the user of the container (and for nobody who should not send messages), set `FCM_SERVICE_ACCOUNT_FILE` to its path and `PUSH_PROVIDER=fcm`, run `make up`. The server needs to reach `oauth2.googleapis.com` and `fcm.googleapis.com` by HTTPS. `make push-check to=<user name or mobile number>` sends one real push to that person's phones, or says what is missing.
- **Update to 14.5:** run `migrate`. E-mails for approvals, which the older defaults sent, are switched off; switches the Admin has set stay as they are. An `.env` that names `bulksmsbd`, `mimsms` or `sendmysms` must be changed to `cloudxino` or `mock` first.

## Login (12.1, 12.2)
Mobile number and password, then a code. Rules: `docs/modules/login.md`.
- **SMS:** codes go by SMS (`br.otp.channel`). While `SMS_PROVIDER=mock` and nobody has chosen a channel, they go by e-mail, so that an install without an SMS key does not lock everybody out. Without working SMS and without working e-mail nobody can log in: try `make mail-test TO=...` first. Once a real provider and its key are set, SMS is used without another step. Send a test message first.
- **First Admin:** `docker compose exec backend python manage.py set_login_password --username <name> --mobile <number>`, after `create_super_admin`. It asks for the password (12 characters or more); never put a password into a command.
- **Numbers:** `python manage.py list_login_numbers` lists active people without a valid number of their own.
- **HTTPS:** the session cookie is `Secure` in production, so the login works only over HTTPS. Behind another proxy pass `X-Forwarded-Proto`, or name the address in `CSRF_TRUSTED_ORIGINS`.

## Base services
The parts that are the same on every machine.

### Background jobs
`worker` runs `celery -A config worker`; `beat` runs `celery -A config beat` with the schedule in `config/settings/base.py`
(times in Asia/Dhaka: nightly 03:15 purge of expired idempotency keys). Health: worker = `celery inspect ping`, beat = its pid file.
Code changes need `docker compose restart worker beat` (they do not auto-reload). Logs: `make logs s=worker`.
Try a task: `docker compose exec backend celery -A config call common.purge_idempotency_keys`.

### Compose services
`postgres` (18, volume `pgdata`) · `redis` (7)  · `backend` (gunicorn) · `worker` (celery) · `beat` ·
`frontend` (build stage → static files) · `nginx` · `mailpit` (profile `dev`). Image tags are pinned; no `latest`.

### Host Nginx (reverse proxy to the app's own nginx)
```nginx
server {
    listen 80;
    server_name <domain>;
    client_max_body_size 25m;
    location / {
        proxy_pass http://127.0.0.1:8088;
        proxy_read_timeout 130s;
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
    }
}
```
`sudo nginx -t && sudo systemctl reload nginx`, then `sudo certbot --nginx -d <domain>`.

### Checking the ledger
`make ledger-verify` (or `python manage.py ledger_verify`) compares every balance, valuation pool and FIFO layer with the movements and exits
with code 1 and one line per difference. It only reads. Run it after a restore and after an upgrade.

### Checking the monthly returns
`make return-check` (or `python manage.py br_return_check [--office SSAE/WAY-CML] [--month 2026-11]`) proves for every store and month
that opening + receipts - issues of each B.R.E/1730 row is the stock in the ledger, and that each closing is the next opening. It only
reads; exit code 1 and one line per figure that differs.

### Time limit of a request
A request may take 120 s (gunicorn, `backend/Dockerfile`) and the proxies wait 130 s. A B.R.E/1730 with all 526 item lines takes 15 to 20 s,
one in which every item moves several times about 45 s. An older host Nginx needs the line `proxy_read_timeout 130s;` as above.

### Database roles and the ledger
Triggers refuse UPDATE and DELETE on the ledger and the audit log, but not `TRUNCATE` (Django's own test flush needs it),
so production withholds that privilege from the role the application connects as:
1. Run migrations as the **owner** role; let the app (`backend`, `worker`, `beat`) connect as a second, non-owner role with
   `SELECT, INSERT, UPDATE, DELETE` on the tables and `USAGE` on the sequences (`DATABASE_URL`).
2. After every `migrate`, run `python manage.py harden_privileges --role <app role>` as the owner. It revokes `TRUNCATE`
   on `audit_auditlog`, `inventory_inventorymovement`, `inventory_inventorytransaction`, `inventory_transactionline`,
   and `UPDATE`, `DELETE` on the first two. Running it again is harmless.
The dev and CI stacks connect as the superuser, so the privilege check is covered by `test_harden_privileges.py` (a
throwaway role), not by the dev database.

### Roll back
Check out the previous tag and rebuild. If a migration broke data, restore the latest backup with
`./deploy/scripts/restore.sh <file>`.

### Backup and restore
```bash
./deploy/scripts/backup.sh                       # backups/<time>/: the database, attachments, checksums
./deploy/scripts/restore.sh backups/<time> --yes # REPLACES all data; same FIELD_ENCRYPTION_KEY needed
LEDGER=1 ./deploy/scripts/smoke.sh <public URL>
```
`.env` is not in the backup: keep a copy of it (above all `FIELD_ENCRYPTION_KEY`) somewhere safe. Restored into a
second, empty stack on 2026-12-19: smoke test and ledger check passed.

### Environment variables
| Variable | Purpose | Example |
|----------|---------|---------|
| DJANGO_SETTINGS_MODULE | settings module | `config.settings.dev` / `config.settings.prod` |
| DJANGO_SECRET_KEY | Django secret | random 50+ chars |
| DJANGO_DEBUG | debug flag | `false` in prod |
| ALLOWED_HOSTS, CSRF_TRUSTED_ORIGINS | host names | `inventory.example.com` |
| TIME_ZONE | display/business time zone | `Asia/Dhaka` |
| FIELD_ENCRYPTION_KEY | Fernet key(s) for DB secrets | generated; comma list for rotation |
| POSTGRES_DB / POSTGRES_USER / POSTGRES_PASSWORD, DATABASE_URL | database | see `.env.example` |
| REDIS_URL | broker + cache (the RBAC scope cache and its version live here since 1.3: if Redis is flushed the scopes are simply recomputed) | `redis://redis:6379/0` |
| APP_HOSTNAME, APP_PUBLIC_URL, APP_PORT | production: public host name, public URL, local port of the app nginx (8088) | `inventory.example.com`, `https://inventory.example.com`, `8088` |
| EMAIL_HOST, EMAIL_PORT, EMAIL_USE_TLS, EMAIL_HOST_USER, EMAIL_HOST_PASSWORD, DEFAULT_FROM_EMAIL | SMTP fallback (Master Settings value wins) | Mailpit in dev; app password only in `.env` |
| NGINX_HOST_PORT, MAILPIT_HOST_PORT, POSTGRES_HOST_PORT | optional host port overrides (dev) | `8080`, `8025`, `5432` |
| SENTRY_DSN | optional error tracking | empty for air-gapped |
| SMS_ADAPTER | `mock` or a gateway adapter | `mock` (production refuses it: set `http`) |
| SEED_DEMO_PASSWORD | password of demo users when `DEBUG` is off (required then) | unset |
| EMAIL_ADAPTER | `smtp` or `mock` (in memory, tests): how notification e-mails leave (2.3) | `smtp` |
| ADMIN_NOTIFICATION_EMAIL | address added as BCC to system notification e-mails; empty = no copy (2.3, D-014) | empty |
| FILE_STORAGE_ADAPTER | `local` or `mock` (in memory, tests): where attachment bytes live (2.1) | `local` |
| ATTACHMENTS_ROOT | directory of the `local` attachment storage; must be on a persistent volume in production (2.1) | `backend/var/attachments` |
| GEOIP_DB_PATH | optional GeoLite2 City `.mmdb` file for country/city in the login history (2.1) | `backend/var/geoip/GeoLite2-City.mmdb` |
| EMAIL_BACKEND, MAILPIT_API_URL | optional: other mail backend; Mailpit API for the email test | SMTP; `http://mailpit:8025` |

### Troubleshooting
| Symptom | Fix |
|---------|-----|
| The login page comes back after a right code | The session cookie is `Secure` in production: open the app over HTTPS, and let the proxy pass `X-Forwarded-Proto` |
| "This number or password is not right" for a right password | `list_login_numbers` shows a missing or doubled number; after five wrong tries wait 15 minutes |
| 403 on every change | the address in the browser is missing in `CSRF_TRUSTED_ORIGINS` |
| Bangla shows as boxes in PDFs | fonts missing from the backend image (`fonts-noto-core` / bundled Noto Sans Bengali) |
| Emails not arriving in dev | open Mailpit at :8025; check worker logs (`make logs s=worker`) |
| "No space left on device" | prune old images: `docker image prune -a` (never delete volumes) |
