# Deployment: BR P-Way MMS

The base deployment (services, ports, Keycloak, backups) is the same as Smart Inventory. See `docs/upstream/SI-DEPLOY.md`. This file lists only what BR adds.

## A. Localhost
```bash
git clone <br-repo-url> br-pway-mms && cd br-pway-mms
git remote add upstream <smart-inventory-repo-url>     # once
cp .env.example .env                                      # fill local values; never commit .env
make up && make migrate && make seed-br
```
| Service | URL |
|---|---|
| App (through nginx) | http://localhost:8080 |
| Mobile PWA | http://localhost:8080/m/ |
| Mailpit (dev email inbox, OTP codes) | http://localhost:8025 |
| Mock SMS outbox | http://localhost:8080/br/dev/sms-outbox |
| Keycloak admin (dev) | http://localhost:8081 |

### Base map file (needed from phase 8.2)
```bash
deploy/br/maps/fetch.sh          # downloads the pmtiles CLI and extracts Bangladesh (bbox 88.0,20.5,92.8,26.7, maxzoom 14)
                                 # → deploy/br/maps/bangladesh.pmtiles (~150–300 MB, git-ignored)
```
If the machine has no internet, copy the file from another machine. Nginx serves it at `/maps/bangladesh.pmtiles`, with range requests enabled, through `deploy/extra-nginx/maps.conf` (a `location /maps/` that aliases `/srv/maps/`), which core's Nginx config reads with `include /etc/nginx/extra/*.conf;` (CR-108). `MAPS_DIR` (in `.env`, `./deploy/br/maps` here) is mounted at `/srv/maps`.
`fetch.sh` picks the newest daily build from the Protomaps builds list (https://maps.protomaps.com/builds/, files at `build.protomaps.com/YYYYMMDD.pmtiles`); set `PROTOMAPS_URL` to pin one, or `PMTILES_VERSION` for another CLI release. The data is OpenStreetMap (ODbL); the map shows "© OpenStreetMap contributors".
Without the file the map still opens, with a note and a plain background.

## B. VM
Follow `docs/upstream/SI-DEPLOY.md` (Docker Compose prod override, Nginx, TLS, backups). Then:
1. Copy `deploy/br/maps/bangladesh.pmtiles` to the VM path in `MAPS_DIR`.
2. `deploy/extra-nginx/maps.conf` is mounted by the compose files; nothing to include by hand.
3. Set `EMAIL_MODE=gmail` and the Gmail values. Set Keycloak realm SMTP to the same account.
4. `make migrate && docker compose exec backend python manage.py seed_br_demo` (demo VM only).
5. Always run `pg_dump` before migrating an existing deployment.

## Environment variables added by BR
| Variable | Purpose | Example |
|---|---|---|
| `EMAIL_MODE` | `mailpit` (dev) or `gmail` | `mailpit` |
| `EMAIL_HOST`, `EMAIL_PORT`, `EMAIL_USE_TLS` | SMTP (Gmail: smtp.gmail.com, 587, true) | |
| `EMAIL_HOST_USER`, `EMAIL_HOST_PASSWORD` | Gmail account + **app password** (only in `.env`) | |
| `DEFAULT_FROM_EMAIL` | Sender | `P-Way MMS <noreply@example.com>` |
| `SMS_PROVIDER` | `mock` \| `cloudxino` (the chosen gateway) \| `bulksmsbd` \| `mimsms` \| `sendmysms` (these three are stubs) | `mock` |
| `SMS_API_KEY`, `SMS_API_SECRET`, `SMS_USERNAME`, `SMS_SENDER_ID` | Gateway credentials. CloudXino needs the key and the secret (only in `.env`); check them with `manage.py sms_check`, which sends nothing. BulkSMSBD needs the key and sender id; MiM SMS and SendMySMS also need the user name. Without them the real providers refuse to send (`NotConfigured`) | |
| `BR_ADMIN_COPY_EMAIL` | Address that also receives the admin events (new office, new user, locked account, e-mail cap) | `admin@example.org` |
| `BR_PUBLIC_URL` | The address people open; used in e-mailed set-password links | `https://pway.example.org` |
| `BR_OTP_GATE` | Infrastructure switch of the sign-in code step (default `true`); the Admin switch is the setting `br.otp.login_enabled` | `true` |
| `BR_MAILPIT_HOST`, `BR_MAILPIT_PORT` | Where `EMAIL_MODE=mailpit` sends (dev inbox) | `mailpit`, `1025` |
| `MAPS_DIR` | Folder with `bangladesh.pmtiles` | `/opt/br-pway-mms/maps` |
| `BR_DEMO_MODE` | Shows the demo role switcher and mock outbox | `true` |
| `SEED_DEMO_PASSWORD` | Password the demo seed gives the demo users. Required when `DEBUG` is off; with `DEBUG` on the published `Demo@12345` is the default | empty |
| `BR_DEFAULT_LANG` | Default UI language for the BR organisation (`bn` or `en`); the user's own choice wins | `bn` |
| `VITE_DEFAULT_LANG` | Build-time default UI language of the frontend (CR-107). Rebuild the `frontend` image after changing it | `bn` |
| `KC_LOGIN_THEME` | Keycloak login theme applied when the realm is first imported (CR-107): `br-gov` (BR) or `spectrum` | `br-gov` |

## One-time setup per clone: the `ours` merge driver
`.gitattributes` marks the files BR owns (`AGENTS.md`, `README.md`, `TODO.md`, `CHANGELOG.md`, `docs/prompts/**`, `docs/modules/**`, `docs/mockup/**` and the main docs) with `merge=ours`, so `git merge upstream/master` keeps the BR version. Git only honours this after the driver is defined. Run it once in every new clone:

```bash
git config merge.ours.driver true
git check-attr merge AGENTS.md      # must print: AGENTS.md: merge: ours
```

After a merge from `upstream/master`, run `make sync-upstream-docs` to refresh the Smart Inventory copies in `docs/upstream/`.

## Troubleshooting
| Symptom | Fix |
|---|---|
| OTP email not arriving (Gmail) | Check the app password and that 2-Step Verification is on. Check the Gmail daily limit. Check the Delivery log page. |
| Map grey / no base map | The `.pmtiles` file is missing or Nginx range requests are blocked; check `curl -I -H "Range: bytes=0-100" /maps/bangladesh.pmtiles` |
| Upstream merge conflict in AGENTS.md / README.md | `.gitattributes` keeps ours; run `git config merge.ours.driver true` once |

## First run on a fresh install: `br_setup` (0.3)
After every update that changes role templates, run `docker compose exec backend python manage.py br_sync_roles` (`--dry-run` first; `--prune` also removes permissions a template dropped; customized roles are left alone). After `make migrate`, once: `make br-setup` (= `python manage.py br_setup`). It creates the Bangladesh Railway organisation, the BR terminology, switches off the SI modules BR does not use and syncs the BR permission codes. Running it again changes nothing; `--dry-run` (`make br-setup a=--dry-run`) shows what it would do. `seed_br_demo` (0.4) calls it too.

## Dashboard trend, first run (7.1)
After `make migrate` on a new or upgraded database run `python manage.py br_dash_backfill --months 12 --rebuild` once, so the trend charts have history. The 01:00 beat job (`br_dash.snapshot_nightly`) keeps it filled from then on.

## E-mail and SMS (2.1)
- **Modes.** `EMAIL_MODE=mailpit` sends to the dev inbox (host `mailpit`, port 1025, no TLS; read it at http://localhost:8025). `EMAIL_MODE=gmail` uses `EMAIL_HOST`, `EMAIL_PORT`, `EMAIL_USE_TLS`, `EMAIL_HOST_USER` and `EMAIL_HOST_PASSWORD` (an app password, only in `.env`). Gmail mode without a user and password leaves a FAILED row, never a crash.
- **Daily cap.** `br.email.daily_cap` (Master Settings, default 450) limits e-mails per Asia/Dhaka day. Over the cap a mail waits in `br_comms_emailoutbox` (QUEUED) for the next day, the Admin gets the `br.email.cap_reached` event once per day, and the beat job `br_comms.send_queued_emails` (00:05) sends the queue.
- **Test it.** `make mail-test TO=you@example.com` sends one message in the current mode and says `sent in mailpit mode to …`. In Mailpit mode open http://localhost:8025 to see it.
- **SMS.** `SMS_PROVIDER=mock` (default) writes messages to the mock outbox, shown at `/br/dev/sms-outbox` (menu: Administration > Mock SMS outbox) while `BR_DEMO_MODE=true` or for people with `br.notify.log`. `cloudxino` sends real SMS through sms.cloudxino.com: create an API key there, put the key and secret in `.env`, set `SMS_PROVIDER=cloudxino`, restart backend and worker, run `python manage.py sms_check`. The sender is the setting `br.sms.sender`; when the account has not approved it, the account's default sender id is used. If the IP whitelist is on there, add the server's address. `bulksmsbd`, `mimsms` and `sendmysms` are stubs: they raise `NotConfigured` naming the missing `.env` keys and, once the keys are set, stop at the HTTP call that a later prompt writes.
- **Keycloak realm SMTP (same account).** Keycloak sends its own mails (verify e-mail, reset password) and needs the same server as Django. In the admin console (http://localhost:8081, realm of the app) open *Realm settings > Email* and set:

  | Field | Dev (Mailpit) | Demo VM (Gmail) |
  |---|---|---|
  | From | `noreply@example.com` (same as `DEFAULT_FROM_EMAIL`) | the Gmail address |
  | Host | `mailpit` | `smtp.gmail.com` |
  | Port | `1025` | `587` |
  | Enable StartTLS | off | on |
  | Enable SSL | off | off |
  | Authentication | off | on: user = the Gmail address, password = the same app password |

  Use *Test connection*: the message appears in Mailpit (dev) or the Gmail inbox. Keep the app password out of any file in git; the realm import file must not contain it.

## Sign-in codes (2.2)
After Keycloak accepts the password the app asks for a 6-digit code (setting `br.otp.login_enabled`; channel `br.otp.channel`). A deployment without working e-mail or SMS must not leave the gate on: first set `br.otp.login_enabled` off in Master Settings (or `BR_OTP_GATE=false` in `.env` and restart) or nobody gets past the code step. Check `make mail-test TO=...` before turning it on. A locked account is opened by an administrator (`docs/MANUALS.md` COMMS-9).
