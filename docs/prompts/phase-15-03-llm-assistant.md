# Phase 15.3: Local LLM assistant with read-only tools

> Smart Inventory · Phase 15 — AI and intelligence · Previous: `phase-15-02-ai-insights-ui.md` · Next: `phase-15-04-ai-eval.md`
> Runs in Claude Code (Opus) or any agent (Codex, Kilo Code, Copilot, Antigravity, OpenRouter models). It stands on its own.

## Context
Smart Inventory is a self-hosted, ledger-driven inventory and warehouse system (Django 6.1 + DRF, PostgreSQL 18, React 19 + TypeScript + Ant Design 6, Keycloak SSO, Celery/Redis, Docker Compose), Bangla + English. Everything up to 15.2 is built (see `TODO.md` → Done). Users ask questions in Bangla or English and get correct, scope-respecting answers from a local model. No data leaves the server.

## ⚠️ Needs the human
- Confirm the machine for Ollama (developer desktop first, VM later; CPU only, 16 GB+ RAM recommended).

## Read first
- AGENTS.md (rules: follow them strictly)
- TODO.md
- docs/STRUCTURE.md
- docs/modules/ai.md
- docs/DECISIONS.md D-017
- docs/mockup/README.md and docs/mockup/theme.html
- docs/CONCEPT.md §104 (business background)

## Task
1. Compose profile `ai` with Ollama; model pull script (small Qwen instruct; larger only if 15.4 requires).
2. `LlmAdapter` (FakeLlm for tests, Ollama real); gateway with fixed system prompt, tool schema, timeouts, token limits, per-user rate limits.
3. Tools = thin wrappers over existing selectors (stock enquiry, item search, reorder events, requisition status, movement summary, forecasts) executed **as the user** with `effective_scope`; tool outputs treated as data.
4. Answers cite the records used (links); write requests are refused with directions to the right screen.
5. Chat drawer in the app (bn/en), conversation history per user, admin usage log; friendly message when Ollama is down.
6. Use `docs/mockup/theme.html` and the tokens in `docs/mockup/README.md` (Ant Design tokens from `frontend/src/theme/`). Add no new colours, fonts or UI libraries. Every new string gets `en` and `bn` keys; every page has loading, empty and error states and works at 360 px.
7. Build an adapter interface plus a `MockAdapter`; a setting chooses the implementation. The real adapter comes later.

**Do not touch:** cloud LLMs (only via a future D-entry); any write tool (never).

## Rules that matter most here
- Every business row has `organization_id`; every queryset filters by the active organization. Another organization's object returns 404.
- Do not build anything listed under 'Do not touch'. Leave a `# FUTURE(<id>):` comment at the extension point.
- AI reads scope-filtered data and recommends; it never posts, approves, edits or deletes.
- Authorization = permission + warehouse scope via `core.rbac.selectors.effective_scope()`. Out-of-scope objects return 404, missing permission 403. Lists, totals, exports and notifications include only in-scope warehouses.
- No secret in code, docs or tests. Secrets saved in the DB are encrypted and write-only in the API. Real values live only in `.env`.

## Acceptance criteria
- [ ] Tool calls run with the user's scope (out-of-scope data never appears) (test with FakeLlm)
- [ ] Write requests refused (test)
- [ ] Instructions hidden in an item name do not trigger tools (test)
- [ ] Every new endpoint declares a permission and has tests for: allowed (2xx), no permission (403), out of scope or other organization (404), invalid input (400/422); the authorization-matrix test covers the new URLs
- [ ] UI matches the mockup in all four themes and in Bangla and English; usable at 360 px; i18n parity check passes
- [ ] Tests added and `make check` passes (pytest, ruff, black, mypy, import-linter, eslint, tsc, vitest)
- [ ] Migrations created for model changes; no existing migration edited

## Update docs (required)
- `docs/API.md`: the real endpoints, permission codes and the screen that uses each
- `docs/DATABASE.md`: tables/columns/constraints built in this step (mark "built in 15.3")
- `docs/modules/ai.md`
- `docs/DEPLOY.md` (ai profile)
- `TODO.md`: move "15.3" to Done (note anything left TBD)
- `CHANGELOG.md`: add an entry under Unreleased

## Commit
One commit on `master` (D-019): `feat(ai): 15.3 local llm assistant with read-only tools` with footer `Refs: 15.3`.

## Finish with
The report format from `AGENTS.md` (✅ Completed / ➡️ Next / 📋 Next to-do / ⚠️ Needs you), then a table with every acceptance criterion marked PASS or FAIL with evidence (test name or command output), files changed, commands to run, anything left TBD, and the commit hash.
