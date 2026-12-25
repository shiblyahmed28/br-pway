# CR-110: tab title of an edition, resolver test for editions (BR UPSTREAM-003 and UPSTREAM-012)

Status: done (2026-12-25). Generic; Smart Inventory looks and behaves as before.

## Need
- The browser tab says "Smart Inventory" until the app has loaded, also in an edition with its own name.
- `test_the_resolver_list_is_for_those_who_design_chains` expects no other approval resolver, so it fails in every edition that registers one.

## What it changes
- `frontend/src/editions/title.ts` holds the title; the build writes it into `index.html`. An edition replaces that file, as it does `editions/index.ts`.
- The test looks only at the resolver it registered itself. The permission check is unchanged.
