# UPSTREAM-009: attachment owner types readable by any holder of the view permission

| Field | Value |
|-------|-------|
| Requested by | BR 8.4 phase review (S1) |
| Date | 2026-12-24 |
| Status | approved by the owner (2026-12-24, D-BR-048 (22)); to be made in the Smart Inventory repo, see UPSTREAM-BUNDLE.md |
| Target version | next Smart Inventory release |

## Need
BR registers the owner types `br_map.station|segment|line|place` with `core.files.owners.register`. The resolver can only return `OwnerRecord(obj, None)` (no office), and core treats that as reachable only with an organization-wide scope. A store keeper or Store In-Charge holds `files.attachment.view` but gets 404 on `GET /api/v1/attachments/?owner_type=br_map.station...`, so the attachment list in every map popup shows its error state. Uploading is gated by `files.attachment.upload`, which is not tied to `br.map.edit`.

## Change in Smart Inventory
1. Let a resolver say "every holder of the view permission may read" (for example `OwnerRecord(obj, None, public_to_viewers=True)`).
2. Let an owner type name its own upload permission (`manage_permission="br.map.edit"`), so upload follows the map edit right.

## Until then
The popup still lists the file names from the map detail API; opening them as a store role fails. Admins can upload and read.
