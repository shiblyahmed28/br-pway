# Module: Identification: barcode, QR and scanning

Backend app: `backend/apps/identification/` · Frontend: `frontend/src/features/identification/ (+ components/ScanInput, CameraScanner)` · Built in: 7.1–7.4 · Status: see TODO.md

## Purpose
Labels and scanning on top of the identifier abstraction (BARCODE/QR/RFID/BLUETOOTH/OTHER) created in 5.4 (the table and `/identifiers/` belong to the inventory app, D-058). Code 128 and QR labels as PDF or ZPL, scanning with USB/Bluetooth scanners (keyboard mode) or the phone camera, identification policies, and mass stock in/out sessions on a phone.

## Users and permissions
| Role / permission | Can |
|---|---|
| `identification.label.print` | print labels |
| `identification.identifier.manage` | register external barcodes |
| `identification.policy.manage` | set Disabled/Optional/Required |
| `inventory.mass_stock_in.post`, `mass_stock_out.post` | mass sessions |

## Entities
LabelTemplate (size, fields, language), LabelPrintJob (history), IdentificationPolicy (technology, level org/warehouse/item type/item, value DISABLED/OPTIONAL/REQUIRED), ScanSession (+ lines with result VALID/ALREADY_ISSUED/NOT_FOUND/OUT_OF_SCOPE).
(Full columns: `docs/DATABASE.md`.)

## Workflow
No document state machine in this module.

## Business rules
1. Internal barcodes are authoritative and stay the primary identifier (D-062); supplier barcodes are extra identifiers.
2. QR payload `SI:<type>:<value>` — never personal data.
3. Policy precedence: item > item type > warehouse > organization. REQUIRED is enforced by the posting service, not only the UI.
4. With every policy DISABLED the whole system still works (no hardware).
5. Scan sessions live on the server (survive reload), expire after 12 h (setting) and post idempotently.

## Screens
| Screen | Route | Mockup | API used |
|---|---|---|---|
| Label print (bulk from lists) | /labels | theme.html#stock actions | `/labels/print/` |
| Scan box on every document form | /inventory/* | theme.html#issue | `/scan/resolve/` |
| Mass stock in / out (phone) | /scan/in, /scan/out | theme.html#scan | `/mass-stock-in/`, `/mass-stock-out/` |
| Identification policies | /admin/identification | theme.html#settings | `/identification-policies/` |

## Integrations / adapters
| Adapter | Interface | Demo | Real (later) |
|---|---|---|---|
| LabelPrinterAdapter | render(template, items) → PDF / ZPL | file download | Zebra network printer (later) |

## Open points
- none
