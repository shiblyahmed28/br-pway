# Module: Hardware: RFID and BLE (optional)

Backend app: `backend/apps/hardware/` · Frontend: `frontend/src/features/hardware/` · Built in: 16.1–16.3 (module flags `rfid`, `ble`) · Status: see TODO.md

## Purpose
Device → adapter → hardware event → business event pipeline with simulators; RFID zone tracking with official-vs-detected mismatch handling; BLE last-seen tracking for high-value assets.

## Users and permissions
| Role / permission | Can |
|---|---|
| `hardware.device.manage` | devices |
| `hardware.event.view` | events, mismatches |

## Entities
HardwareDevice (type, warehouse, zone, adapter, encrypted credentials), HardwareEvent (raw payload, tag, reader, antenna, RSSI, received at, dedup hash; append-only), LocationMismatch, DeviceHealth.
(Full columns: `docs/DATABASE.md`.)

## Workflow
No document state machine in this module.

## Business rules
1. Hardware events never post stock and never change the official location.
2. Detection updates only `last_detected_location/at/source/confidence`.
3. A mismatch is resolved by a person (confirm move = a normal posting, investigate, ignore).
4. Duplicate events are ignored; unknown tags are logged, not errors.

## Screens
| Screen | Route | Mockup | API used |
|---|---|---|---|
| Devices + health | /admin/devices | list pattern | `/devices/` |
| Location mismatches | /inventory/mismatches | list pattern | `/location-mismatches/` |

## Integrations / adapters
| Adapter | Interface | Demo | Real (later) |
|---|---|---|---|
| RfidReaderAdapter / BleGatewayAdapter | push or pull reads | simulators (CLI) | vendor adapters (TBD Q4) |

## Open points
- none
