# BR P-Way MMS: developer commands. `make help` lists them.
SHELL := /bin/bash
COMPOSE ?= docker compose --profile dev
s ?=
# Use every core: pytest workers (one database each); the frontend tests run before them, not beside them.
JOBS ?= $(shell nproc)
# One file stays on one worker: most files share one seeded organogram, which would else be made again on every worker.
PYTEST_ARGS ?= -n $(JOBS) --dist loadfile

.DEFAULT_GOAL := help
.PHONY: ci status status-check due build-frontend ledger-verify return-check check-lint check-backend check-frontend help up down ps logs build migrate makemigrations migrate-check seed shell dbshell check test e2e fmt lint schema backup

help: ## List the targets
	@grep -E '^[a-zA-Z0-9_-]+:.*## ' $(MAKEFILE_LIST) | awk -F':.*## ' '{printf "  \033[1m%-16s\033[0m %s\n", $$1, $$2}'

up: ## Build and start every service (docker compose up -d --build)
	$(COMPOSE) up -d --build --wait --wait-timeout 180

down: ## Stop the stack (use `make down v=-v` to also delete volumes)
	$(COMPOSE) down $(v)

ps: ## Show service status and health
	$(COMPOSE) ps

logs: ## Tail logs: make logs s=backend
	$(COMPOSE) logs -f --tail=100 $(s)

build: ## Build images without starting
	$(COMPOSE) build

migrate: ## Run Django migrations
	$(COMPOSE) exec backend python manage.py migrate

makemigrations: ## Create migrations
	$(COMPOSE) exec backend python manage.py makemigrations

migrate-check: ## Fail on missing migrations; migrate a scratch database from zero
	$(COMPOSE) up -d --wait postgres redis
	$(COMPOSE) run --rm --build -T backend python manage.py migrate_check

ledger-verify: ## Rebuild balances from the ledger and compare (exit code 1 on a mismatch)
	$(COMPOSE) exec backend python manage.py ledger_verify

return-check: ## Prove that every monthly return adds up (exit code 1 if not); a="--office SSAE/WAY-CML --month 2026-11"
	$(COMPOSE) exec backend python manage.py br_return_check $(a)

seed: ## Load demo data (seed_demo; idempotent). `make seed a="--reset"` resets first (dev only)
	$(COMPOSE) exec backend python manage.py seed_demo $(a)

shell: ## Django shell
	$(COMPOSE) exec backend python manage.py shell

dbshell: ## psql into the app database
	$(COMPOSE) exec postgres sh -c 'psql -U "$$POSTGRES_USER" -d "$$POSTGRES_DB"'

# The frontend tests and pytest each use every core, so they take turns: side by side, long form tests ran out of time.
check: ## ruff, black, mypy, import-linter, frontend checks, pytest (in Docker), compose validation
	@$(MAKE) -j2 -O check-lint check-frontend
	@$(MAKE) check-backend
	@echo "== compose =="
	@docker compose config -q && echo "docker-compose.yml valid"
	@echo "check: OK"

check-lint:
	@echo "== backend: lint, types, import contracts =="
	cd backend && uv run ruff check . && uv run black --check . && uv run mypy . && uv run lint-imports

# Tests marked `timing` run alone. pytest ends with 5 when there is none (true since 11.2); any other code still fails.
TIMING = $(COMPOSE) run --rm -T backend pytest -m timing || [ $$? -eq 5 ]

check-backend:
	@echo "== backend: pytest on $(JOBS) workers (needs postgres + redis, started here) =="
	$(COMPOSE) up -d --wait postgres redis mailpit
	$(COMPOSE) run --rm --build -T backend pytest $(PYTEST_ARGS) -m "not timing"
	$(TIMING)

check-frontend:
	@echo "== frontend =="
	cd frontend && pnpm install --frozen-lockfile && pnpm lint && pnpm typecheck && pnpm i18n:check && pnpm test

test: ## Backend + frontend unit tests only
	$(COMPOSE) up -d --wait postgres redis mailpit
	$(COMPOSE) run --rm --build -T backend pytest $(PYTEST_ARGS) -m "not timing"
	$(TIMING)
	cd frontend && pnpm test

# Gate 1. The timing tests are part of `check`, so nothing else runs beside it; the last two steps share the machine.
ci: ## Gate 1: status check, lint, types, tests, missing migrations, production build
	@$(MAKE) status-check
	@$(MAKE) check
	@$(MAKE) -j2 -O migrate-check build-frontend
	@echo "ci: OK"

build-frontend: ## Production build of the web app
	cd frontend && pnpm install --frozen-lockfile && pnpm build

e2e: ## Gate 2: the browser tests on a small stack of their own (br-pway-e2e); the demo on this machine is not touched
	cd frontend && pnpm install --frozen-lockfile
	scripts/e2e.sh $(a)

status: ## Write STATUS.md from TODO.md
	@python3 scripts/status.py

status-check: ## Fail on open work that was skipped, unreadable rows and untracked markers in the code
	@python3 scripts/status.py check

due: ## What a step must close: make due PHASE=13.3
	@test -n "$(PHASE)" || { echo "usage: make due PHASE=13.3"; exit 2; }
	@python3 scripts/status.py due $(PHASE)

fmt: ## Format code
	cd backend && uv run ruff check --fix . && uv run black .
	@if [ -f frontend/node_modules/.bin/prettier ]; then cd frontend && pnpm exec prettier --write .; fi

lint: ## Lint code
	cd backend && uv run ruff check . && uv run black --check .
	cd frontend && pnpm lint && pnpm i18n:check

schema: ## Regenerate docs/openapi.yaml (no database needed)
	cd backend && DJANGO_SETTINGS_MODULE=config.settings.dev uv run python manage.py spectacular --file ../docs/openapi.yaml --validate

backup: ## Back up the production stack (nightly schedule: 14.3)
	./deploy/scripts/backup.sh

include deploy/br/br.mk
