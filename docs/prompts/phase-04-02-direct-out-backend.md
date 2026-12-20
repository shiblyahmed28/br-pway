# Phase 4.2: Direct stock out (backend)

> Phase 4 Store work · Branch `feat/br-4.2-direct-out-backend` · Next: `phase-04-03-direct-out-ui.md` · ★ use your strongest model and review carefully

## Context
The main real-life flow: a gang member asks by phone; the store issues directly. Lines within the limit post after OTP; over-limit lines split into a child document that goes up the tier chain; In-Charge approval when enforced; challan number at posting.

## Read first
- AGENTS.md (rules: follow them strictly)
- docs/upstream/SI-AGENTS.md (core rules)
- TODO.md
- docs/STRUCTURE.md
- docs/modules/br_store.md (workflow, rules 2–6)
- docs/REQUIREMENTS.md §6
- docs/DATABASE.md (brissueinfo)
- br_store/policy.py (4.1)
- br_comms OTP (2.2)

## Task
1. Model `BrIssueInfo` (one-to-one core stock document) + migration.
2. `services.create_direct_out(office, receiver, lines, work, actor)` → draft core issue document + BrIssueInfo; reserves stock; validates allowed pool/grade/stock; computes per-line limit status.
3. `submit(doc)`: if In-Charge enforced and actor is not In-Charge → approval (resolver office_in_charge); after that (or if not needed) split over-limit lines into a child document (`split_parent_id`) with its chain from tiers; parent with within-limit lines proceeds to OTP.
4. `request_otp(doc)` via OtpService purpose DIRECT_OUT (recipient per `br.otp.direct_out.recipient`); `confirm(doc, challenge, code)` → core posting, challan number from series `br.challan`, notifications (`br.direct_out.posted` to requester by SMS/in-app per matrix).
5. Child doc: on final approval, notify issuer to complete (OTP + post). Rejection releases reservation.
6. API per docs/API.md 4.2 (create, update draft, submit, otp, confirm, cancel, get with timeline).
7. Tests: within-limit only; mixed (split); over ×3 → DEN tier; enforcement off; OTP wrong/expired; reservation released on reject; challan uniqueness under concurrency (two parallel confirms).

## Do not touch
- Never post without OTP when `br.otp.direct_out.enabled` is on.
- Anything not needed for this sub-phase.

## Rules (written out so this prompt stands alone)
- This repo is a fork of Smart Inventory: never edit core (`backend/core/**`, existing `backend/apps/**`, existing frontend files outside `features/br-*`, `theme/br/`, `layouts/br/`). If you need a core change, write `docs/change-requests/UPSTREAM-NNN.md` and stop.
- Business logic only in `services.py` (queries in `selectors.py`); views, serializers and components stay thin.
- Office scope on every queryset and endpoint via `br_org.selectors` (from 1.3); objects outside scope → 404.
- User-changeable rules go to the settings registry; approvals go through the core approval engine with BR resolvers.
- All stock changes through core posting; never write ledger/balance rows.
- Never edit or delete migrations; never commit secrets.

## Acceptance criteria
- [ ] All listed tests pass
- [ ] Postings visible in core ledger with challan no in reference
- [ ] Tests added for every new service function and endpoint (incl. a scope test where data is office-bound); `make test` passes
- [ ] `make lint` passes
- [ ] Migrations created where models changed; no existing migration edited
- [ ] No core file changed

## Update docs (required)
- docs/API.md
- docs/DATABASE.md
- docs/modules/br_store.md
- TODO.md: move "4.2" to Done (and "4.3" to Next)
- CHANGELOG.md: add an entry under Unreleased

## Commit
`feat(br): 4.2 Direct stock out (backend)` with footer `Refs: 4.2`. Merge to `master` when green.

## Finish with
The report format from AGENTS.md (✅ / ➡️ / 📋 / ⚠️ + acceptance table with evidence).
