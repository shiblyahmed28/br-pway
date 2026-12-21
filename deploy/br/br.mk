# BR P-Way MMS: extra make targets. Included by the last line of the root Makefile.
# Files that BR replaces with its own versions; the Smart Inventory originals are kept in docs/upstream/.
UPSTREAM_REF ?= upstream/master
UPSTREAM_DOCS := \
	AGENTS.md:SI-AGENTS.md README.md:SI-README.md TODO.md:SI-TODO.md CHANGELOG.md:SI-CHANGELOG.md \
	docs/STRUCTURE.md:SI-STRUCTURE.md docs/DATABASE.md:SI-DATABASE.md docs/API.md:SI-API.md \
	docs/DEPLOY.md:SI-DEPLOY.md docs/DECISIONS.md:SI-DECISIONS.md docs/MANUALS.md:SI-MANUALS.md \
	docs/REQUIREMENTS.md:SI-REQUIREMENTS.md

.PHONY: seed-br seed-br-reset sync-upstream-docs mail-test

seed-br: ## BR demo data (seed_br_demo; idempotent). `make seed-br a="--only NAME"` runs one step
	$(COMPOSE) exec backend python manage.py seed_br_demo $(a)

seed-br-reset: ## Delete only the demo rows the seed created, then seed again (refuses unless BR_DEMO_MODE=true)
	$(COMPOSE) exec backend python manage.py seed_br_demo --reset $(a)
	$(COMPOSE) exec backend python manage.py seed_br_demo $(a)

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
