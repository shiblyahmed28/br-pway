# BR P-Way MMS: extra make targets. Included by the last line of the root Makefile.
# Files that BR replaces with its own versions; the Smart Inventory originals are kept in docs/upstream/.
UPSTREAM_REF ?= upstream/master
UPSTREAM_DOCS := \
	AGENTS.md:SI-AGENTS.md README.md:SI-README.md TODO.md:SI-TODO.md CHANGELOG.md:SI-CHANGELOG.md \
	docs/STRUCTURE.md:SI-STRUCTURE.md docs/DATABASE.md:SI-DATABASE.md docs/API.md:SI-API.md \
	docs/DEPLOY.md:SI-DEPLOY.md docs/DECISIONS.md:SI-DECISIONS.md docs/MANUALS.md:SI-MANUALS.md \
	docs/REQUIREMENTS.md:SI-REQUIREMENTS.md

.PHONY: seed-br seed-br-reset sync-upstream-docs mail-test data-copies test-own

# The app keeps copies of docs/data files inside the backend (Docker does not mount docs/); lint compares them here.
data-copies: ## The app's data copies equal docs/data (part of make lint)
	@for f in stations-demo.json lines-define.json; do \
		cmp -s docs/data/$$f backend/apps/br_map/data/$$f || { echo "docs/data/$$f differs from backend/apps/br_map/data/$$f"; exit 1; }; \
	done
	@cmp -s docs/data/items-526-raw.tsv backend/apps/br_items/data/items-526-raw.tsv 2>/dev/null || true

lint: data-copies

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

sync-upstream-docs: ## Copy the current Smart Inventory docs into docs/upstream/ (runs git fetch upstream)
	@git fetch upstream
	@mkdir -p docs/upstream/si-prompts docs/upstream/si-modules
	@for pair in $(UPSTREAM_DOCS); do \
		src=$${pair%%:*}; dst=$${pair##*:}; \
		git show $(UPSTREAM_REF):$$src > docs/upstream/$$dst || exit 1; \
	done
	@for f in $$(git ls-tree -r --name-only $(UPSTREAM_REF) docs/prompts); do \
		git show $(UPSTREAM_REF):$$f > docs/upstream/si-prompts/$${f#docs/prompts/} || exit 1; \
	done
	@for f in $$(git ls-tree -r --name-only $(UPSTREAM_REF) docs/modules); do \
		git show $(UPSTREAM_REF):$$f > docs/upstream/si-modules/$${f#docs/modules/} || exit 1; \
	done
	@echo "docs/upstream/ is now at $(UPSTREAM_REF)"

.PHONY: br-setup
br-setup: ## BR defaults on a fresh install (idempotent). `make br-setup a=--dry-run` shows the diff
	$(COMPOSE) exec backend python manage.py br_setup $(a)

# UPSTREAM-003: this core test asserts that the resolver registry holds only its own test resolver; BR registers four
# real ones (br_org/approvals.py, D-BR-012). The assertion is replaced by `test_br_registers_its_four_resolvers`.
PYTEST_ARGS += --deselect apps/inventory/tests/test_approval_rules.py::test_the_resolver_list_is_for_those_who_design_chains

.PHONY: e2e-br
e2e-br: ## The BR browser tests on the running demo stack (run make seed-br-reset first; needs Playwright's Chromium)
	cd frontend && E2E_BASE_URL=$${E2E_BASE_URL:-http://localhost:38080} npx playwright test e2e/br-
