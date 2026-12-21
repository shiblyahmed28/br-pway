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
If the machine has no internet, copy the file from another machine. Nginx serves it at `/maps/bangladesh.pmtiles`, with range requests enabled.

## B. VM
Follow `docs/upstream/SI-DEPLOY.md` (Docker Compose prod override, Nginx, TLS, backups). Then:
1. Copy `deploy/br/maps/bangladesh.pmtiles` to the VM path in `MAPS_DIR`.
2. Include `deploy/br/nginx/maps.conf` in the server block.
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
| `BR_ADMIN_COPY_EMAIL` | Copy of admin notifications | |
| `SMS_PROVIDER` | `mock` \| `bulksmsbd` \| `mimsms` \| `sendmysms` (real ones are stubs until configured) | `mock` |
| `SMS_API_KEY`, `SMS_SENDER_ID` | Gateway credentials | |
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
After `make migrate`, once: `make br-setup` (= `python manage.py br_setup`). It creates the Bangladesh Railway organisation, the BR terminology, switches off the SI modules BR does not use and syncs the BR permission codes. Running it again changes nothing; `--dry-run` (`make br-setup a=--dry-run`) shows what it would do. `seed_br_demo` (0.4) calls it too.
