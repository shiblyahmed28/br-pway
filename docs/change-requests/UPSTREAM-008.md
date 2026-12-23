# UPSTREAM-008: an include hook in the Nginx configs and a maps volume

| Field | Value |
|-------|-------|
| Requested by | BR 8.2 (self-hosted base map, D-BR-009) |
| Date | 2026-12-23 |
| Status | approved by the owner (2026-12-24, D-BR-048 (22)); to be made in the Smart Inventory repo, see UPSTREAM-BUNDLE.md |
| Target version | next Smart Inventory release |

## Need
Nginx must serve `/maps/bangladesh.pmtiles` with range requests. BR's file is `deploy/br/nginx/maps.conf` (a `location /maps/` block). Smart Inventory's `deploy/nginx/dev.conf` and `prod.conf` have one `server` block with no include hook, and `docker-compose*.yml` mount only those files, so BR cannot add the location without editing core.

## Change in Smart Inventory
1. In the `server` block of `deploy/nginx/dev.conf` and `prod.conf`, before `location /`: `include /etc/nginx/extra/*.conf;`
2. In `docker-compose.yml` and `docker-compose.prod.yml` (nginx service) add the volumes `./deploy/extra-nginx:/etc/nginx/extra:ro` and `${MAPS_DIR:-./deploy/br/maps}:/srv/maps:ro`. With no files in the extra folder the include matches nothing (Nginx accepts an empty glob).
3. BR then copies `deploy/br/nginx/maps.conf` into that folder (or points the volume at `deploy/br/nginx`).

## Until then
The map shows its "base map not found" message and draws the layers on a plain background (acceptance criterion 2 holds). A person with the file can test by adding the two volumes and the include line locally; nothing else in BR depends on it.

## Approval
- [ ] Approved by Shibly (date)
