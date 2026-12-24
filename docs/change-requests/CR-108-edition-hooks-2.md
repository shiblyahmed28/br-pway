# CR-108: more hooks for an edition (BR UPSTREAM-002, 004 to 009)

Status: done. Generic product features; Smart Inventory behaves as before when no edition uses them.

| Part | What it adds | Where |
|---|---|---|
| 008 | `include /etc/nginx/extra/*.conf;` in `dev.conf` and `prod.conf`; the nginx service mounts `deploy/extra-nginx` and `${MAPS_DIR:-./deploy/maps}` (read-only at `/srv/maps`) | `deploy/`, both compose files |
| 009 | `OwnerRecord(public_to_viewers=True)`: every holder of the view permission may read, whatever the scope. `owners.register(..., manage_permission=...)`: adding a file needs that permission instead of the owner's view permission | `core/files/owners.py`, `selectors.py` |
| 007 | `owners.register(..., is_open=callable)`: when it says false, an upload answers 409 `record_locked` | `core/files/owners.py`, `services.py` |
| 006 | `core.files.printing.register_print_template(kind, code, render)` and `GET /api/v1/documents/<kind>/<id>/print/<code>/` (any member; the render function checks access and raises `NotFoundError`) | `core/files/printing.py`, `api/views.py` |
| 005 | `fulfilment.confirm_issue(actor, requisition, issue_id, method, attachment=None)` marks one issue collected; 409 `invalid_state` for a reversed, unknown or already collected one | `apps/workflow/services/fulfilment.py` |
| 004 | `design.set_steps(actor, organization, workflow, steps, source=...)` (idempotent, audited as `workflow.approval_workflow.steps_set`) and `design.ensure_workflow(...)` (made once per kind and warehouse, steps replaced only when they changed) | `apps/workflow/services/design.py` |
| 002 | `KeycloakAdminAdapter.set_password(user_id, password)` (real and mock, never logged); `PUBLIC` in `tests/authz/edition_matrix.py` exempts an edition's public routes from the anonymous-401 test; `publicRoutes` in `frontend/src/editions/index.ts` is added next to `/signin-callback` | `core/accounts/adapters`, `tests/authz`, `frontend/src` |

Not done: the "skip steps an administrator marked as customised" part of 004 needs a model flag and a migration; an edition that wants it today keeps its own workflow name (the designer lists it) and `ensure_workflow` rewrites only when the chain differs.

Tests: `core/files/tests/test_attachments.py` (CR-108 section), `apps/inventory/tests/test_requisition_fulfilment.py`, `test_approval_rules.py`, `core/accounts/tests/test_keycloak_admin_users.py`, and the two authz matrices (a print route row).
