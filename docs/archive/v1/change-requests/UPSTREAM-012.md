# UPSTREAM-012: The browser tab names the edition

| Field | Value |
|-------|-------|
| Requested by | BR build, due work 2 |
| Date | 2026-12-25 |
| Status | done 2026-12-25 (Smart Inventory CR-110, merged here) |
| Target | Smart Inventory, then `git merge upstream/master` |

## Problem
`frontend/index.html` said "Smart Inventory" until the app had loaded.

## Done
Core reads `%DOCUMENT_TITLE%` from `frontend/src/editions/title.ts` (`documentTitle`) through a Vite plugin. BR's `title.ts` returns "P-Way Material Management System".
