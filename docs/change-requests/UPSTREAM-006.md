# UPSTREAM-006: Register print templates for issue and transfer documents

| Field | Value |
|-------|-------|
| Requested by | BR build (6.1) |
| Date | 2026-12-23 |
| Status | approved by the owner (2026-12-24, D-BR-048 (22)); to be made in the Smart Inventory repo, see UPSTREAM-BUNDLE.md |
| Target | Smart Inventory, then `git merge upstream/master` here |

## Why BR cannot do it alone
Prompt 6.1 says to register the challan and gate pass as core print templates. Core's report and print engine has no registry that an edition can add a Bangla document template to.

## Workaround today
`apps/br_reports` serves the PDFs from its own routes (`/api/v1/br/docs/issue/<id>/challan.pdf`, `/docs/transfer/<id>/{challan,gate-pass}.pdf`).

## Requested
A registry (for example `register_print_template(doc_kind, code, render)`) and a `/documents/<kind>/<id>/print/<code>/` route in core that checks the caller's access to the document and then calls the render function. BR registers the two templates and may drop its own routes.

