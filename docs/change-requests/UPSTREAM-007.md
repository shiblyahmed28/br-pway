# UPSTREAM-007: Core's attachment owner registry must refuse a locked record

| Field | Value |
|-------|-------|
| Requested by | BR build (3.4, review 3 N7) |
| Date | 2026-12-23 |
| Status | approved by the owner (2026-12-24, D-BR-048 (22)); to be made in the Smart Inventory repo, see UPSTREAM-BUNDLE.md |
| Target | Smart Inventory, then `git merge upstream/master` here |

## Why BR cannot do it alone
Papers can still be attached to a LOCKED opening stock session, because core's owner registry (`core/files`) decides access from the owner type and id and ignores the owner's status.

## Workaround today
None; the lock is only a rule of BR's own service calls.

## Requested
An optional `is_open(owner_id)` callable on the owner registration. When it returns false, upload and delete answer 409 `record_locked`. BR registers one for the opening session and the transfer inspection.

