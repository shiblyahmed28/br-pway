# BR audit, phase 8 (Rail map)

Four prompts audited by the subphase-auditor, one per sub-phase. All four returned BUGS; the fixes are on `fix/br-audit-phase-8`.

| Prompt | Verdict before | Main findings | Status |
|---|---|---|---|
| 8.1 data model and import | BUGS | auto ranges overlapped a hand-made range after re-import (BROKEN); demo re-import overwrote OSM/edited rows; halts and missing tests | FIXED (clip + `source=MANUAL` guard + 4 tests); rest logged in TODO "Left TBD (audit phase 8)" |
| 8.2 base map | BUGS | MapLibre worker missing from the production build (BROKEN); `fetch.sh` 404 on macOS | FIXED (worker URL import, build emits it; macOS zip). Browser check and glyph decision logged |
| 8.3 map screen | BUGS | labels reappeared after a language switch; place under a track unclickable; profile link did not filter; attribution hidden | FIXED. Stacked office markers, legend and station-office gaps logged |
| 8.4 editing | BUGS | `platforms` 99999 gave 500; segment save wrote inherited values as overrides; ranges saved after other changes; address/details not shown; API.md wrong about unknown fields | FIXED (limits, touched-only, ranges first, panel rows, doc). "Add place" click test and drawer gaps logged |

Phase-wide: TODO.md "Next" and "In progress" were stale (fixed); `docs/modules/br_map.md` still said the edit button was disabled (fixed).

Evidence: `pytest apps/br_map` 41 passed, 1 skipped; vitest `br-map` and `br-org` 50 passed; `vite build` emits `maplibre-gl-worker-*.js`; `bash -n fetch.sh` ok. Full gate after the fixes: `make test` EXIT 0 (pytest 4597 passed, 31 skipped; timing 2; e2e; vitest 508), `make lint` 0, `make migrate-check` OK, no core file changed.

Verdict: CLEAN (open items are in TODO.md "Left TBD (audit phase 8)" and need the base map file or a real browser).
