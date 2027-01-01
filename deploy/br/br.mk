# BR P-Way MMS: extra make targets. Included by the last line of the root Makefile.
.PHONY: seed-br seed-br-reset mail-test data-copies test-own

# The app keeps copies of docs/data files inside the backend (Docker does not mount docs/); lint compares them here.
data-copies: ## The app's data copies equal docs/data (part of make lint)
	@for f in stations-demo.json lines-define.json; do \
		cmp -s docs/data/$$f backend/apps/br_map/data/$$f || { echo "docs/data/$$f differs from backend/apps/br_map/data/$$f"; exit 1; }; \
	done
	@cmp -s docs/data/items-526-raw.tsv backend/apps/br_items/data/items-526-raw.tsv 2>/dev/null || true

lint: data-copies br-types

br-types: ## Type check of the whole backend, as GitHub CI does (part of make lint)
	cd backend && uv run mypy .

# Two DB-backed pytest runs cannot share one test database. Give each agent its own: `make test-own DB=agent_a T="apps/br_store"`.
# It makes an empty database `agent_a` once (only the backend container is given another DATABASE_URL, the postgres service is not touched) and tests run in `test_agent_a`.
# Postgres is started first when the stack is down (`--no-recreate`: a running one is left as it is).
# `SRC=/abs/path/backend` tests a frozen copy instead of the live folder, so the code may be edited meanwhile.
# `REUSE=1` keeps the test database of the last run (much faster; only when no migration changed since).
test-own: ## Backend pytest in a private database: make test-own DB=agent_a T="apps/br_store -k stock"
	@test -n "$(DB)" || { echo 'usage: make test-own DB=agent_a T="apps/br_store"'; exit 2; }
	@$(COMPOSE) up -d --wait --no-recreate postgres
	@$(COMPOSE) exec -T postgres sh -c 'psql -U "$$POSTGRES_USER" -d postgres -tc "select 1 from pg_database where datname='"'"'$(DB)'"'"'" | grep -q 1 || psql -U "$$POSTGRES_USER" -d postgres -c "create database $(DB)"'
	$(COMPOSE) run --rm -T $(if $(SRC),-v $(SRC):/app) backend sh -c 'DATABASE_URL=$$(echo "$$DATABASE_URL" | sed "s|/[^/]*$$|/$(DB)|") pytest $(T) -p no:cacheprovider -W ignore -q $(if $(REUSE),--reuse-db,--create-db)'

seed-br: ## BR demo data (seed_br_demo; idempotent). `make seed-br a="--only NAME"` runs one step
	$(COMPOSE) exec backend python manage.py seed_br_demo $(a)

seed-br-reset: ## Start the demo over: clear stock, documents and messages, keep offices, people, items and the map, tell the story again (refuses unless BR_DEMO_MODE=true)
	$(COMPOSE) exec backend python manage.py seed_br_demo --fresh

mail-test: ## Send a test e-mail in the current EMAIL_MODE: `make mail-test TO=you@example.com` (Mailpit: http://localhost:8025)
	@test -n "$(TO)" || { echo "usage: make mail-test TO=you@example.com"; exit 2; }
	$(COMPOSE) exec backend python manage.py mail_test --to "$(TO)"

.PHONY: sms-check push-check
sms-check: ## Are the SMS keys right? `make sms-check to=01…` also sends one real SMS
	$(COMPOSE) exec backend python manage.py sms_check $(if $(to),--to "$(to)")

push-check: ## Send one real push to the phones of a person: `make push-check to=<user name or mobile number>`
	$(COMPOSE) exec backend python manage.py push_check $(if $(to),--to "$(to)")

.PHONY: br-setup
br-setup: ## BR defaults on a fresh install (idempotent). `make br-setup a=--dry-run` shows the diff
	$(COMPOSE) exec backend python manage.py br_setup $(a)
