#!/usr/bin/env bash
# Can this backup be restored? Loads it into a scratch database beside the real one, verifies its ledger, and drops the
# scratch database again. The running install is only read.
#   deploy/br/restore-test.sh backups/20261225-135055
# COMPOSE overrides the compose command (local: COMPOSE="docker compose").
set -euo pipefail
cd "$(dirname "$0")/../.."
COMPOSE=${COMPOSE:-docker compose -f docker-compose.yml -f docker-compose.prod.yml -f deploy/br/compose.prod.yml}
source_dir=${1:?usage: restore-test.sh <backup directory>}
scratch=br_restore_test

(cd "$source_dir" && sha256sum -c SHA256SUMS)
# its name is the database name of the install it came from; a backup of before step 12.2 also holds keycloak.dump, not used
app_dump=$(find "$source_dir" -maxdepth 1 -name '*.dump' ! -name keycloak.dump)
[ -f "$app_dump" ] || { echo "expected one app dump in $source_dir, found: ${app_dump:-none}" >&2; exit 1; }
drop() { $COMPOSE exec -T postgres sh -c "dropdb -U \"\$POSTGRES_USER\" --if-exists $scratch"; }
trap drop EXIT
drop
$COMPOSE exec -T postgres sh -c "createdb -U \"\$POSTGRES_USER\" $scratch"
$COMPOSE exec -T postgres sh -c "pg_restore -U \"\$POSTGRES_USER\" -d $scratch --exit-on-error" <"$app_dump"
$COMPOSE exec -T postgres sh -c "psql -U \"\$POSTGRES_USER\" -d $scratch -tAc \
    \"select 'offices ' || (select count(*) from br_org_office) || ', movements ' || (select count(*) from inventory_inventorymovement)\""
$COMPOSE run --rm -T --no-deps backend sh -c \
    "DATABASE_URL=\$(echo \"\$DATABASE_URL\" | sed 's|/[^/]*\$|/$scratch|') python manage.py ledger_verify"
tar -tzf "$source_dir/attachments.tar.gz" >/dev/null
echo "the backup can be restored: $source_dir"
