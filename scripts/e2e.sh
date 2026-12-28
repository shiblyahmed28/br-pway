#!/usr/bin/env bash
# Gate 2, the browser tests, on a stack of their own (`make e2e`). See docker-compose.e2e.yml.
#   scripts/e2e.sh                 start, seed, run every test, stop
#   scripts/e2e.sh up              start and seed only; then `run` as often as wanted
#   scripts/e2e.sh run [args]      Playwright on the started stack, e.g. run br-phone -g "sent back"
#   scripts/e2e.sh down            stop it
set -euo pipefail
cd "$(dirname "$0")/.."
E2E_UID=$(id -u) E2E_GID=$(id -g)
export E2E_UID E2E_GID
unset COMPOSE_PROJECT_NAME COMPOSE_FILE  # never the normal stack
dc() { docker compose --env-file deploy/e2e/e2e.env -f docker-compose.yml -f docker-compose.e2e.yml --profile dev --profile e2e "$@"; }

# Migrating from zero takes minutes. The migrated, still empty database is kept as a file, named after the migrations.
migrate() {
  local key file
  key=$(cat backend/uv.lock $(find backend -path '*/migrations/*.py' | LC_ALL=C sort) | sha256sum | cut -c1-16)
  file=.cache/e2e/migrated-$key.dump
  if [ -s "$file" ]; then
    dc exec -T postgres sh -c 'pg_restore -U "$POSTGRES_USER" -d "$POSTGRES_DB" --no-owner --exit-on-error' < "$file"
    dc exec -T backend python manage.py migrate --noinput -v 0
  else
    dc exec -T backend python manage.py migrate --noinput -v 0
    mkdir -p .cache/e2e
    rm -f .cache/e2e/migrated-*.dump
    dc exec -T postgres sh -c 'pg_dump -U "$POSTGRES_USER" -d "$POSTGRES_DB" -Fc' > "$file.part"
    mv "$file.part" "$file"
  fi
}

up() {
  mkdir -p backend/var  # else Docker makes the mount point, as root
  dc down --remove-orphans >/dev/null 2>&1 || true  # an earlier run that was stopped half-way
  dc build -q backend worker frontend keycloak
  dc up -d --wait --wait-timeout 300 nginx worker mailpit shell
  migrate
  local started=$SECONDS
  dc exec -T backend python manage.py seed_br_demo --profile e2e
  echo "seed: $((SECONDS - started)) s"
}

run() { dc run --rm -T e2e "$@"; }

case "${1:-all}" in
  up) up ;;
  run) shift; run "$@" ;;
  down) dc down --remove-orphans ;;
  all)
    trap 'dc down --remove-orphans >/dev/null 2>&1' EXIT
    up
    run
    ;;
  *) sed -n '2,7p' "$0"; exit 2 ;;
esac
