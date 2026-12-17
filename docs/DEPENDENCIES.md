# Dependencies: Smart Inventory

Third-party components, pinned versions and licences. Updated whenever a dependency is added (needs a D-entry).
Application packages (Python, npm) are added from 0.2 / 0.4 onward.

## Runtime images (docker-compose.yml)
| Component | Version / tag | Licence | Used for |
|---|---|---|---|
| PostgreSQL | `postgres:18` | PostgreSQL Licence | database (UUIDv7, NUMERIC) |
| Redis | `redis:7.4-alpine` | BSD-3-Clause (7.x) | Celery broker, cache |
| Keycloak | `quay.io/keycloak/keycloak:26.8.2` | Apache-2.0 | identity (OIDC, MFA) |
| Nginx | `nginx:1.28-alpine` | BSD-2-Clause | reverse proxy, static files |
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
