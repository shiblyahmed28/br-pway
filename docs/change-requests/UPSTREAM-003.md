# UPSTREAM-003: A core test that expects an empty resolver registry

| Field | Value |
|-------|-------|
| Requested by | BR build, prompt 3.4 |
| Date | 2026-12-22 |
| Status | done 2026-12-25 (Smart Inventory CR-110, merged here; the `--deselect` is gone) |
| Target | Smart Inventory, then `git merge upstream/master` here |

## Problem
`backend/apps/inventory/tests/test_approval_rules.py::test_the_resolver_list_is_for_those_who_design_chains` asserts that `GET /workflow/chains/resolvers/` returns exactly one resolver, the test's own `test.zone_head`. That holds only while no app registers a resolver. BR must register four (`office_in_charge`, `sub_division`, `division`, `zone`; D-BR-012, prompt 3.4), so the list has five entries and the test fails in this repo.

## BR's workaround
`deploy/br/br.mk` adds `--deselect` for that one test to `PYTEST_ARGS`. The part it proved (the list needs `workflow.approval.manage`, 403 otherwise) is kept in `apps/br_items/tests/test_opening.py::test_br_registers_its_four_resolvers`. No core file is edited.

## Requested
Make the assertion independent of other apps: compare `{r["code"] for r in listed.json()} >= {"test.zone_head"}` (or filter by the `test.` prefix). Then BR removes the `--deselect`.
