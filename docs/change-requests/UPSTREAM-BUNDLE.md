# UPSTREAM bundle: what to do in the Smart Inventory repo

The owner approved UPSTREAM-002 and 004 to 009 on 2026-12-24 (D-BR-048 (22)). BR cannot change core, so this file is the work list for the Smart Inventory repo. Each item says what to build and how BR will use it. When a change is released there, run `git fetch upstream && git merge upstream/master` here, then `make sync-upstream-docs` and all tests, and remove BR's workaround (named in each CR).

| CR | Build in Smart Inventory | BR workaround to remove afterwards |
|----|--------------------------|------------------------------------|
| UPSTREAM-002 | Public edition routes for the set-password page and a password call on the Keycloak adapter | `br_comms/set_password.py` calls Keycloak itself; the set-password mail points to "Forgot password" (D-BR-048 (4)) |
| UPSTREAM-004 | Public service to write approval steps for a document type | `services_opening.py` uses core's private `design._write_steps` |
| UPSTREAM-005 | Public call `fulfilment.confirm_issue(actor, issue, method)` to mark one requisition issue as collected | `services_req._collected` calls `fulfilment._confirm` |
| UPSTREAM-006 | Registry for edition print templates (challan, gate pass) | `br_reports/challan.py` builds the PDF itself |
| UPSTREAM-007 | The attachment owner registry refuses a locked record (`is_locked(owner)` hook) | none: papers can be added to a locked opening session until then |
| UPSTREAM-008 | `include /etc/nginx/extra/*.conf;` in `dev.conf` and `prod.conf`, and a maps volume in both compose files | `deploy/br/nginx/maps.conf` is not served until then |
| UPSTREAM-009 | Owner types readable by any holder of the view permission, and an owner-type manage permission for upload | map attachments fail for store roles; upload is not tied to `br.map.edit` |

Order: 008 first (nothing else needs it and the map needs it), then 009, 005, 004, 007, 006, 002. Each CR file has the exact change.

**Done (2026-12-24):** all seven were built in the Smart Inventory repo as CR-108 (`docs/change-requests/CR-108-edition-hooks-2.md` there), merged with `git merge upstream/master`, and BR's workarounds were removed. The only part not built is the "skip steps an administrator customised" flag of UPSTREAM-004 (it needs a model field).
