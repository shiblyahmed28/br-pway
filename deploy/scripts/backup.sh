#!/usr/bin/env bash
# The database and the attachment files, into backups/<time>/.
# Run from the repository root. COMPOSE overrides the compose command. Keep .env (FIELD_ENCRYPTION_KEY) separately.
set -euo pipefail
cd "$(dirname "$0")/../.."
COMPOSE=${COMPOSE:-docker compose -f docker-compose.yml -f docker-compose.prod.yml}
target=${1:-backups/$(date +%Y%m%d-%H%M%S)}
mkdir -p "$target"
chmod 700 "$target"
app=$($COMPOSE exec -T postgres printenv POSTGRES_DB)
$COMPOSE exec -T postgres sh -c "pg_dump -Fc -U \"\$POSTGRES_USER\" ${app:?no database name}" >"$target/$app.dump"
[ -s "$target/$app.dump" ] || { echo "empty dump: $app" >&2; exit 1; }
$COMPOSE exec -T backend tar -C /app/var/attachments -czf - . >"$target/attachments.tar.gz"
(cd "$target" && sha256sum ./*.dump ./*.tar.gz >SHA256SUMS)
echo "backup written to $target"
