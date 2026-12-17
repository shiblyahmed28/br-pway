# Smart Inventory: developer commands. `make help` lists them.
SHELL := /bin/bash
COMPOSE ?= docker compose --profile dev
s ?=

.DEFAULT_GOAL := help
.PHONY: help up down ps logs build migrate makemigrations migrate-check seed shell dbshell check test e2e fmt lint schema backup

help: ## List the targets
	@grep -E '^[a-zA-Z_-]+:.*## ' $(MAKEFILE_LIST) | awk -F':.*## ' '{printf "  \033[1m%-16s\033[0m %s\n", $$1, $$2}'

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
	@if [ -f backend/manage.py ]; then $(COMPOSE) exec backend python manage.py migrate; else echo "FUTURE(0.2): no Django project yet"; fi

makemigrations: ## Create migrations
	@if [ -f backend/manage.py ]; then $(COMPOSE) exec backend python manage.py makemigrations; else echo "FUTURE(0.2): no Django project yet"; fi

migrate-check: ## Fail if a model change has no migration
	@if [ -f backend/manage.py ]; then $(COMPOSE) exec backend python manage.py makemigrations --check --dry-run; else echo "FUTURE(0.2): no Django project yet"; fi

seed: ## Load demo data (seed_demo)
	@if [ -f backend/manage.py ]; then $(COMPOSE) exec backend python manage.py seed_demo; else echo "FUTURE(0.5): seed_demo not built yet"; fi

shell: ## Django shell
	@if [ -f backend/manage.py ]; then $(COMPOSE) exec backend python manage.py shell; else echo "FUTURE(0.2): no Django project yet"; fi

dbshell: ## psql into the app database
	$(COMPOSE) exec postgres sh -c 'psql -U "$$POSTGRES_USER" -d "$${POSTGRES_DB:-smart_inventory}"'

check: ## Backend + frontend checks (lint, types, tests); suites are empty until 0.2/0.4
	@echo "== backend =="
	@if [ -f backend/pyproject.toml ]; then cd backend && uv run ruff check . && uv run black --check . && uv run mypy . && uv run lint-imports && uv run pytest; else echo "no backend project yet (FUTURE(0.2))"; fi
	@echo "== frontend =="
	@cd frontend && pnpm lint && pnpm typecheck && pnpm test
	@echo "== compose =="
	@docker compose config -q && echo "docker-compose.yml valid"
	@echo "check: OK"

test: ## Backend + frontend unit tests only
	@if [ -f backend/pyproject.toml ]; then cd backend && uv run pytest; else echo "no backend tests yet"; fi
	@cd frontend && pnpm test

e2e: ## Playwright against the running stack
	@if [ -d frontend/e2e ]; then cd frontend && pnpm exec playwright test; else echo "FUTURE(0.4): no e2e specs yet"; fi

fmt: ## Format code
	@if [ -f backend/pyproject.toml ]; then cd backend && uv run ruff check --fix . && uv run black .; fi
	@if [ -f frontend/node_modules/.bin/prettier ]; then cd frontend && pnpm exec prettier --write .; fi

lint: ## Lint code
	@if [ -f backend/pyproject.toml ]; then cd backend && uv run ruff check . && uv run black --check .; fi
	@cd frontend && pnpm lint

schema: ## Regenerate docs/openapi.yaml
	@if [ -f backend/manage.py ]; then $(COMPOSE) exec backend python manage.py spectacular --file /tmp/openapi.yaml && docker compose cp backend:/tmp/openapi.yaml docs/openapi.yaml; else echo "FUTURE(0.2): no API yet"; fi

backup: ## Placeholder: nightly backup arrives in 14.3
	@echo "FUTURE(14.3): deploy/scripts/backup.sh"
