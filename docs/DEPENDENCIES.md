# Dependencies: Smart Inventory

Third-party components, pinned versions and licences. Updated whenever a dependency is added (needs a D-entry).
Application packages (Python, npm) are added from 0.2 / 0.4 onward.

## Runtime images (docker-compose.yml)
| Component | Version / tag | Licence | Used for |
|---|---|---|---|
| PostgreSQL | `postgres:18` | PostgreSQL Licence | database (UUIDv7, NUMERIC) |
| Redis | `redis:7.4-alpine` | BSD-3-Clause (7.x) | Celery broker, cache |
| Keycloak | `quay.io/keycloak/keycloak:26.8.2` (built locally with the extension) | Apache-2.0 | identity (OIDC, MFA) |
| Nginx | `nginx:1.28-alpine` | BSD-2-Clause | reverse proxy, static files |
| email-otp-authenticator (Keycloak extension) | `v1.8.1` (built for KC 26.8.1, runs on 26.8.2) | Unlicense | email one-time codes, `deploy/keycloak/providers/` (D-029) |
| Mailpit | `axllent/mailpit:v1.34.0` | MIT | dev mail catcher (profile `dev`) |
| Python | `python:3.13-slim` | PSF | backend base image |
| Node | `node:26-alpine` | MIT | frontend build stage only |

## Tooling
| Component | Version | Licence | Used for |
|---|---|---|---|
| uv | latest stable (host) | MIT / Apache-2.0 | Python packages (D-026) |
| pnpm | 12.x (host) | MIT | JS packages (D-026) |
| gitleaks | v8.24.2 (pre-commit) / action v2 | MIT | secret scanning |
| GitHub Actions | `checkout@v4`, `setup-uv@v5`, `setup-node@v4` | MIT | CI |

## Backend packages (backend/pyproject.toml, locked in `backend/uv.lock`)
| Package | Licence | Used for |
|---|---|---|
| Django 6.1 | BSD-3-Clause | web framework |
| djangorestframework | BSD-3-Clause | REST API |
| drf-spectacular, drf-spectacular-sidecar | BSD-3-Clause | OpenAPI schema; Swagger UI assets served locally (no CDN) |
| django-environ | MIT | settings from environment variables |
| psycopg[binary] 3 | LGPL-3.0 (dynamic link) | PostgreSQL driver |
| redis (client) | MIT | health check, Celery broker access |
| celery 5 | BSD-3-Clause | background jobs (wired in 0.5) |
| cryptography | Apache-2.0 / BSD | Fernet encryption of secrets stored in the database |
| gunicorn | MIT | WSGI server |
| PyJWT[crypto] | MIT | validating Keycloak RS256 access tokens (D-029) |
| Dev only: pytest, pytest-django, factory-boy, ruff, black, mypy, django-stubs, djangorestframework-stubs, import-linter | MIT / BSD / Apache-2.0 | tests, lint, types, architecture contracts |
