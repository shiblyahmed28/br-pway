# Changelog: BR P-Way MMS

Newest first. Each closed phase is a git tag (`phase-NN-done`). Add entries under **Unreleased**. The changes of the first build (phases 0 to 10) ended with the tag `v1.0-demo`.

## Unreleased

### 11.1 Rules, tracking and quality gates
- `make ci` (gate 1) and `make e2e` (gate 2) are the two checks every step must pass. `make status`, `make status-check` and `make due PHASE=X.Y` keep the plan honest.
- The browser tests run on a stack of their own in memory, in the official Playwright image. The demo on the machine is not touched, and `.env` is not read.
- `seed_br_demo --profile e2e`: Rajbari, Kushtia and Kashiani with their officers, 30 items and two months of history.
- The backend tests copy one migrated database instead of migrating once per worker; the tests that compare the code with `docs/` no longer skip in Docker.
- Fixed BUG-205: seven settings were missing from the list of settings or from the module documents.
- The documents, prompts, decisions and browser tests of the first build moved to the archive.
