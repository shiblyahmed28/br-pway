#!/usr/bin/env bash
# Is a BR install up? Asks it as a visitor would, without signing in and without changing anything.
#   deploy/br/smoke.sh https://pway.example.org     (default: http://localhost:38080)
# `deploy/scripts/smoke.sh` checks the headers and TLS of a production install as well.
# Exit 0 when every line says ok.
set -uo pipefail
base=${1:-http://localhost:38080}
base=${base%/}
failed=0

check() { # name, wanted text or status, what came back
    case "$3" in
        *"$2"*) printf 'ok    %s\n' "$1" ;;
        *) printf 'FAIL  %s: wanted %s, got %s\n' "$1" "$2" "$(printf '%.80s' "$3")"; failed=1 ;;
    esac
}
status() { curl -sS -o /dev/null -m 20 -w '%{http_code}' "$@" 2>&1; }
body() { curl -sS -m 20 "$@" 2>&1; }

check "web server" "ok" "$(body "$base/nginx-health")"
check "app page" "200" "$(status "$base/")"
check "database and redis" "200" "$(status "$base/api/health/ready")"
# 401 and not 404: the BR part of the API is installed, and it asks who is there
check "BR API, asks for a sign-in" "401" "$(status "$base/api/v1/br/config/")"
# a cookie-less visitor may ask for the login and gets a plain refusal, not a page or an error
check "login" "400" "$(status -X POST -H 'Content-Type: application/json' -d '{}' "$base/api/v1/auth/login/")"
check "BR logo" "200" "$(status "$base/br/br-logo.png")"
check "phone app manifest" "200" "$(status "$base/manifest.webmanifest")"
# the map reads pieces of one big file: the server must answer a range request with 206
check "base map, a piece of the file" "206" "$(status -r 0-1023 "$base/maps/bangladesh.pmtiles")"

if [ "$failed" -eq 0 ]; then echo "smoke test passed: $base"; else echo "smoke test FAILED: $base"; fi
exit "$failed"
