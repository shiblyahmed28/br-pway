# Phase 10.4: ToR compliance note and v1.0-demo

> Phase 10 Demo hardening · Branch `feat/br-10.4-tor-compliance-tag` · Next: (none — after the demo, use /change-request)

## Context
Document how the system answers the ToR (especially §3.4/§5 microservices and per-office databases) and tag the demo.

## Read first
- AGENTS.md (rules: follow them strictly)
- docs/upstream/SI-AGENTS.md (core rules)
- TODO.md
- docs/STRUCTURE.md
- docs/DECISIONS.md D-BR-002
- docs/REQUIREMENTS.md

## Task
1. `docs/TOR-COMPLIANCE.md`: table ToR clause → how implemented (containers, Nginx gateway, Keycloak auth service, settings registry as config service, structured logs + optional Prometheus/Grafana/Loki, office keys + scope + optional PostgreSQL RLS as logical separation, snapshots/materialized views as reporting store, backups/RPO), and the 20 core features → screen/prompt mapping.
2. Final review of TODO, CHANGELOG `v1.0-demo`, tag `v1.0-demo`.

## Do not touch
- Anything not needed for this sub-phase.

## Rules (written out so this prompt stands alone)
- This repo is a fork of Smart Inventory: never edit core (`backend/core/**`, existing `backend/apps/**`, existing frontend files outside `features/br-*`, `theme/br/`, `layouts/br/`). If you need a core change, write `docs/change-requests/UPSTREAM-NNN.md` and stop.
- Business logic only in `services.py` (queries in `selectors.py`); views, serializers and components stay thin.
- Office scope on every queryset and endpoint via `br_org.selectors` (from 1.3); objects outside scope → 404.
- User-changeable rules go to the settings registry; approvals go through the core approval engine with BR resolvers.
- All stock changes through core posting; never write ledger/balance rows.
- Never edit or delete migrations; never commit secrets.

## Acceptance criteria
- [ ] TOR-COMPLIANCE.md complete
- [ ] Tag pushed
- [ ] Tests added for every new service function and endpoint (incl. a scope test where data is office-bound); `make test` passes
- [ ] `make lint` passes
- [ ] Migrations created where models changed; no existing migration edited
- [ ] No core file changed

## Update docs (required)
- docs/TOR-COMPLIANCE.md
- CHANGELOG.md
- TODO.md
- TODO.md: move "10.4" to Done (and "(none — after the demo, use /change-request)" to Next)
- CHANGELOG.md: add an entry under Unreleased

## Commit
`feat(br): 10.4 ToR compliance note and v1.0-demo` with footer `Refs: 10.4`. Merge to `master` when green.

## Finish with
The report format from AGENTS.md (✅ / ➡️ / 📋 / ⚠️ + acceptance table with evidence).
