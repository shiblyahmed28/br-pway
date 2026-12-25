# UPSTREAM-011: open the sign-in page in the language of the app

| Field | Value |
|-------|-------|
| Requested by | audit of phase 9, finding 9.1-B4 |
| Date | 2026-12-25 |
| Status | proposed (nice to have; nothing is blocked) |
| Target version | next Smart Inventory release |

## Need
The language chosen in the app (header, `/m/start`) is not told to Keycloak. A person who chose English still gets the Bangla sign-in page until they pick English there too. Keycloak remembers that choice in the browser afterwards.

## Change in Smart Inventory
In `frontend/src/auth/AuthProvider.tsx`, `signinRedirect` also passes `ui_locales: i18n.language`. One line and one test. No setting.

## Until then
The sign-in page has its own language menu. BR changes nothing in core.
