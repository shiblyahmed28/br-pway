Run BR prompt $ARGUMENTS end to end.
1. Find the prompt file for id $ARGUMENTS in docs/prompts/README.md. Read it, AGENTS.md and every file in its "Read first" list.
2. Create branch `feat/br-<id>-<slug>`. Move the item to "In progress" in TODO.md.
3. Do the Task steps in order. Run `make test` and `make lint` until green. Check that no core file changed: `git diff --stat upstream/master -- backend/core`.
4. Update docs per the AGENTS.md matrix, commit with `Refs: <id>`, and print the report format from AGENTS.md.
