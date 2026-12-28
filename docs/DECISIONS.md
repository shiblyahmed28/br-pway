# Decisions: BR P-Way MMS

`docs/WORKFLOW.md` holds what was decided with Shibly and wins over everything here. This file records the smaller choices of the build: libraries, patterns, details the workflow leaves open. Never delete an entry; mark it superseded.

The numbers `D-BR-001` to `D-BR-111` in code comments belong to the first build. Their texts are kept with the first build's documents (see `docs/STRUCTURE.md`); they are history, not rules.

## Template
```
### D-BR-NNN: <title>  (YYYY-MM-DD) · Status: accepted | superseded by D-BR-NNN
Context: … Decision: … Why: … Consequences: …
```

---

### D-BR-112: The browser tests have a stack of their own, in memory  (2026-12-28) · Status: accepted
Context: 11.1 asks for browser tests that never touch the demo on the machine.
Decision: `docker-compose.e2e.yml` lies over the normal file as project `br-pway-e2e`. The database, Redis and the files live in memory, no port is opened, and the settings come from `deploy/e2e/e2e.env`, never from `.env`. Playwright runs in the official image in the network of Nginx, so the browser sees `http://localhost`. The few tests that prepare data with Python send it to a small service that exists in this stack only.
Why: nothing can be left behind or mixed up, two stacks can run side by side, and a clean clone needs no setup.
Consequences: the image tag and `@playwright/test` must have the same version (a test checks it).

### D-BR-113: The small demo keeps the whole office tree and a neighbour  (2026-12-28) · Status: accepted
Context: 11.1 names three stores: Rajbari, Kushtia and Kashiani. All three are under one AEN/SAEN, and Kashiani is a proposed store, which stays empty until its opening stock is entered.
Decision: the e2e profile makes all offices of the organogram (without stock or people) and gives a little stock to a fourth store, Jashore, which is under another AEN/SAEN of the same DEN.
Why: without a store outside the sub-division, no browser test could prove that a person does not see it, and the organogram tests need the real chart.

### D-BR-114: Tests copy one migrated database  (2026-12-28) · Status: accepted
Context: migrating from zero takes over two minutes of Python, and every pytest worker did it.
Decision: `core/common/testing_db.py` migrates a template once per set of migration files; each worker copies it. `scripts/e2e.sh` keeps the migrated empty database as a file in `.cache/`.
The permission table is filled once for each worker, and a test file stays on one worker (`--dist loadfile`), because most files share one seeded organogram.
Why: the same database in a second; `make ci` went from 42 to 21 minutes on the same machine. A changed migration or package lock makes a new template, and `make migrate-check` still migrates from zero in every `make ci`.

### D-BR-115: Playwright 1.66.1  (2026-12-28) · Status: accepted
Context: `@playwright/test` was 1.66.0, the official image on the machine is 1.66.1, and both must be equal.
Decision: the package is raised to 1.66.1. Why: a patch release; it changes only the browser tests.
