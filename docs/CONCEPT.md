# Smart Inventory & Warehouse Management Platform
## Master Product, Functional, Technical, Database and Development Concept

## 1. Purpose of this document

This document is the single consolidated specification for the Smart Inventory & Warehouse Management Platform.

It is intended to be provided to another AI coding/development agent before development begins.

The AI should treat this document as the authoritative product concept and architecture baseline.

The AI should:

1. Understand the entire system before implementing anything.
2. Divide development into controlled phases.
3. Create its own project documentation, architecture files, database specification, development prompts and execution plan from this concept.
4. Preserve the architectural principles and business invariants described here.
5. Implement the system incrementally rather than attempting the entire application in one coding pass.
6. Never sacrifice inventory integrity, authorization, auditability or data security merely to simplify implementation.

---

# 2. Product vision

The system is a modern, extensible inventory and warehouse management platform.

It must operate both as:

1. A conventional software inventory management system.
2. A smart inventory system that can optionally use physical identification/location technologies.

The system must work perfectly without any hardware.

The following technologies are optional:

- Barcode
- QR Code
- RFID
- Bluetooth/BLE
- Future identification technologies

Administrators must be able to configure whether an identification technology is:

- Disabled
- Optional
- Required

The long-term platform should be suitable for:

- Government organizations
- Enterprises
- Industrial warehouses
- Office stores
- Distribution centers
- Asset/inventory environments
- Logistics operations
- Other business systems that can reuse its platform core

---

# 3. Primary technology stack

Preferred architecture:

## Frontend

- React
- TypeScript
- Modern component architecture
- Responsive web UI
- English/Bangla localization
- User-configurable themes

## Backend

- Python
- Django
- Django REST Framework

## Database

- PostgreSQL

## Async processing

- Celery
- Redis

## Deployment

- Docker
- Docker Compose

## Development model

Development occurs on the user's desktop first.

After development, testing and tuning:

- deploy to VM
- run through Docker Compose
- maintain production-ready configuration

Do not introduce Kubernetes, microservices, Kafka or other distributed infrastructure unless future scale genuinely requires it.

---

# 4. Architectural style

Use a:

> Modular Monolith

not a microservice architecture initially.

The system must be one deployable application but have strict internal domain boundaries.

Conceptually:

```text
React
   ↓
Django REST API
   ↓
Application / Domain Services
   ↓
PostgreSQL

Redis
   ↓
Celery Worker
   ↓
Background Jobs
```

Internally organize the backend into domain modules such as:

```text
Platform Core
Organizations
Accounts
Authentication
Sessions
RBAC
Audit
Notifications
Settings
Localization
UI Preferences

Inventory
Warehouses
Locations
Items
Suppliers
UOM
Inventory
Identification

Workflow
Requisition
Approval
Transfer
Return
Physical Audit
Putaway
Reorder

Analytics
Dashboard
Reports
Snapshots

Integration
Barcode
RFID
Bluetooth
External API
```

The modules must communicate through defined services/interfaces rather than arbitrary ORM manipulation throughout the application.

---

# 5. Platform Core vs Inventory Domain

The system has two major conceptual layers.

## A. Reusable Platform Core

These capabilities should eventually be reusable by other applications:

- Organization
- Users
- User profiles
- Authentication
- Password recovery
- Sessions
- Login history
- Force logout
- Roles
- Permissions
- Scope/access control
- Audit
- Notifications
- Email configuration
- Localization
- Theme
- User preferences
- Attachments
- Master Settings
- Organization branding

## B. Inventory Application Domain

Inventory-specific functionality:

- Warehouse
- Location hierarchy
- Category
- Item Type
- Item/SKU
- Brand
- Manufacturer
- Supplier
- UOM
- UOM conversion
- Lot/Batch
- Inventory Unit
- OID
- Sub-ID / parent-child inventory
- Barcode
- QR
- RFID
- Bluetooth/BLE
- Stock
- Ledger
- Reservation
- Requisition
- Approval
- Transfer
- Return
- Audit
- Putaway
- Reorder
- Dashboard
- Reports
- Monthly snapshots

The future goal is to reuse Platform Core in ERP, HR, document management, or other systems.

---

# 6. Organization model

Phase 1 operates with one organization.

However, the database must be designed to become multi-organization later.

Conceptually:

```text
Organization
   ├── Users
   ├── Roles
   ├── Warehouses
   ├── Items
   ├── Inventory
   ├── Reports
   ├── Settings
   ├── Notifications
   └── Audit
```

Organization name and branding are configurable.

The design must not hard-code "one organization forever".

---

# 7. Users and authentication

## User identity

Every user has:

- unique username
- unique email
- password
- active/inactive state

Login must accept either:

```text
username + password
```

or:

```text
email + password
```

## User profile

Profile may contain:

- First name
- Last name
- Display name
- Employee ID
- Designation
- Department
- Phone
- Mobile
- Address
- Photo
- Preferred language
- Timezone

Profile data and authentication credentials should be conceptually separate.

---

# 8. Password/security

Passwords must never be stored in plaintext.

Required functionality:

- Change password
- Forgot password
- Password reset by email
- Secure reset token
- Optional force session invalidation after password reset

Administrators may trigger a password reset or temporary-password process, but they must never see a user's existing password.

Future capabilities:

- Email OTP
- Mobile OTP
- Password policies
- Account lockout
- Login attempt controls
- Session timeout

---

# 9. Login history and session management

The platform must maintain user login history.

Each login session can record:

- User
- Login time
- Logout time
- Last activity
- IP address
- User agent
- Browser
- Operating system
- Device type
- Approximate geographic location
- Location source
- Session status
- Forced logout information

Location means approximate IP-derived geographic information, not precise GPS.

Users can view their own login/session history subject to authorization.

Authorized administrators can view other users' histories.

The system must support:

- Force logout one session
- Force logout all other sessions
- Session invalidation
- Active session listing

---

# 10. RBAC

The system uses Role-Based Access Control.

Users may have:

- multiple roles
- multiple roles in the same warehouse
- different roles in different warehouses

Example:

```text
Rahim

Warehouse A
    Store In-Charge

Warehouse B
    Store Worker

Warehouse C
    Store Approver
```

Another example:

```text
Rahim
Warehouse A:
    Store In-Charge
    Store Approver
```

Multiple roles in the same warehouse are permitted.

---

# 11. Permissions

The permission model uses system-defined permission records.

Administrators create roles by selecting permissions from a list.

Examples:

```text
USER_VIEW
USER_CREATE
USER_EDIT
USER_DEACTIVATE

ROLE_VIEW
ROLE_CREATE
ROLE_EDIT

WAREHOUSE_VIEW
WAREHOUSE_CREATE
WAREHOUSE_EDIT

ITEM_VIEW
ITEM_CREATE
ITEM_EDIT

STOCK_VIEW
STOCK_IN
STOCK_OUT
STOCK_ADJUST

REQUISITION_CREATE
REQUISITION_VIEW
REQUISITION_APPROVE

TRANSFER_CREATE
TRANSFER_APPROVE
TRANSFER_RECEIVE

AUDIT_CREATE
AUDIT_PERFORM
AUDIT_APPROVE

REPORT_VIEW
REPORT_EXPORT

DASHBOARD_VIEW
MANAGEMENT_DASHBOARD_VIEW

SETTINGS_VIEW
SETTINGS_MANAGE
```

The exact permission catalog can be expanded.

The distinction between:

```text
Dashboard View
```

and:

```text
Management Dashboard View
```

must remain.

---

# 12. Super Admin

There must be a permanent/high-privilege:

```text
Super Admin
```

role or equivalent system-level authority.

Super Admin can:

- manage administrators
- create admins
- manage users
- manage roles
- manage permissions
- manage settings
- manage warehouses
- manage inventory
- access all system data
- access audit logs
- manage system configuration

Other Admin users may have configurable administrative permissions.

---

# 13. Warehouse access model

Warehouse authorization must be separate from general permission.

A role may have:

```text
Permissions
+
Warehouse Scope
```

Example:

```text
Unit-1

Permissions:
Inventory View
Report View
Dashboard View

Warehouse Scope:
Warehouse A
Warehouse C
Warehouse F
```

A user assigned that role can only access those warehouses.

The backend must enforce this scope.

Hiding a warehouse button in React is not sufficient.

Django must reject unauthorized requests even if somebody manually calls the API.

---

# 14. Current scope strategy

For the initial implementation:

```text
Role
   ↓
Warehouse Scope
```

is the main mechanism.

The architecture should remain extensible to allow future user-specific role/warehouse overrides if necessary.

The authorization engine should conceptually resolve:

```text
User
 ↓
Active Role Assignments
 ↓
Permissions
 ↓
Warehouse Scope
 ↓
Effective Access
```

---

# 15. Store and warehouse

Store and warehouse are considered the same business concept.

The system supports:

- one warehouse
- multiple warehouses
- warehouses at multiple locations

Each warehouse can contain people assigned through the RBAC system.

Do not create separate hard-coded fields like:

```text
warehouse.incharge_user
warehouse.approver_user
warehouse.worker_user
```

Instead, derive personnel responsibility from role assignments.

Example:

```text
Warehouse A

Rahim → Store In-Charge
Karim → Store Approver
Hasan → Store Worker
Salam → Manager
```

The Warehouse page should display these assignments.

---

# 16. Dynamic warehouse location hierarchy

Warehouse locations must be dynamic.

Do not create separate fixed tables for:

- Zone
- Shed
- Section
- Rack
- Shelf
- Bin

Instead, use a generic location tree:

```text
Location
    parent_location
```

Example:

```text
Warehouse A
 ├── Zone 1
 │    ├── Shed A
 │    │    ├── Rack 01
 │    │    │    ├── Shelf 01
 │    │    │    └── Shelf 02
 │    │    └── Rack 02
 │    └── Shed B
 └── Zone 2
```

Another organization could instead use:

```text
Warehouse
 └── Building
      └── Floor
           └── Room
                └── Rack
                     └── Bin
```

without changing the database schema.

---

# 17. Location capacity

A location can optionally have:

- Quantity capacity
- Weight capacity
- Volume capacity

Location status can include:

```text
ACTIVE
INACTIVE
MAINTENANCE
BLOCKED
```

A historical location must not be physically deleted when it has historical inventory.

---

# 18. Item hierarchy

The conceptual item hierarchy is:

```text
Category
   ↓
Item Type
   ↓
Item / SKU
   ↓
Lot / Batch
   ↓
Inventory Unit
```

Example:

```text
Category:
Stationery

Item Type:
Pen

Item:
Matador Blue Ball Pen 0.5mm
```

---

# 19. Category

Categories can be hierarchical.

Example:

```text
Electronics
 ├── Computers
 │    ├── Laptop
 │    └── Desktop
 └── Networking
      ├── Switch
      └── Router
```

Categories support English and Bangla names.

---

# 20. Item Type

Item Type represents a broader type of item.

Example:

```text
Category:
Electronics

Item Type:
Laptop
```

Item Type controls things such as:

- tracking mode
- custom fields
- default UOM
- identification policies
- other configuration

---

# 21. Item / SKU

An Item represents the actual stock definition.

Potential fields:

- SKU
- Item name
- Category
- Item Type
- Brand
- Manufacturer
- Part number
- Model number
- Supplier
- Description
- Status

SKU should be system-generated or system-controlled.

Example:

```text
ELE-LAP-00001
```

---

# 22. Custom item fields

Items must support dynamic custom attributes.

Do not create:

```text
note1
note2
note3
...
note100
```

as permanent columns.

Instead use:

```text
Custom Field Definition
+
Custom Field Value
```

Example:

```text
Laptop
    Processor
    RAM
    Storage
    Screen Size
```

Another item:

```text
Transformer
    Voltage
    Capacity
    Phase
```

This allows new fields without database schema redesign.

---

# 23. Brand and manufacturer

Optional master data:

- Brand
- Manufacturer

An item can reference either or both.

---

# 24. Supplier

Supplier master supports:

- Name
- English/Bangla name
- Code
- Contact person
- Email
- Phone
- Mobile
- Address
- Tax/VAT reference
- Active/inactive

Stock receipts can optionally reference suppliers.

Future procurement modules may integrate with this.

---

# 25. Unit of Measure

The system supports UOM such as:

```text
Piece
Box
Carton
Pack
Kg
Liter
Meter
```

A consistent base UOM should exist for inventory calculations.

Example:

```text
1 Box = 100 Pieces
```

Conversions can be:

- generic
- item-specific

Item-specific conversion overrides should be possible.

---

# 26. Multiple UOMs

An item may have:

```text
Purchase UOM = Carton
Stock UOM = Piece
Issue UOM = Box
```

The inventory engine must normalize to the base stock quantity.

Quantities should support decimals.

Recommended precision:

```text
NUMERIC(18,6)
```

Serialized inventory units normally have quantity:

```text
1
```

---

# 27. Item tracking modes

Every Item/Item Type should support one of these conceptual tracking modes:

```text
BULK
LOT
SERIALIZED
```

### Bulk

Example:

```text
500 kg rice
```

No individual piece identity required.

### Lot tracked

Example:

```text
Matador Pen

Lot 001
100 @ Tk 10

Lot 002
100 @ Tk 12
```

### Serialized

Example:

```text
Laptop-000001
Laptop-000002
```

Each individual unit has quantity 1.

---

# 28. Parent/child inventory units

Sub-ID is optional.

Example:

```text
BOX-00001
   ├── PEN-00001
   ├── PEN-00002
   ├── PEN-00003
   └── ...
   └── PEN-00100
```

The system must support:

- parent-child inventory
- optional sub-ID
- detaching a child from parent
- attaching later
- different item types under the same parent
- nesting

Potential nesting:

```text
Pallet
   ↓
Box
   ↓
Device
```

This should be represented through:

```text
parent_inventory_unit_id
```

rather than separate specialized tables.

---

# 29. OID

Each individually identifiable unit should receive a system-generated OID.

Example:

```text
INV-2026-000001
```

OID is different from the database UUID.

UUID = internal technical identity.

OID = human/business identity.

---

# 30. Identification architecture

Barcode, QR, RFID, Bluetooth and future technologies must use a common identification abstraction.

Do not create hard-coded columns such as:

```text
barcode
rfid
bluetooth
```

inside InventoryUnit as the primary model.

Instead:

```text
Inventory Unit
      ↓
Inventory Identifier
      ↓
Identifier Type
```

Identifier types may include:

```text
BARCODE
QR
RFID
BLUETOOTH
OTHER
```

One inventory unit may have several identifiers.

Example:

```text
Inventory Unit:
INV-000123

Identifiers:
Internal Barcode
Manufacturer Barcode
QR
RFID
Bluetooth
```

---

# 31. Internal barcode

The system-generated internal barcode is the authoritative internal scanning identity.

Manufacturer barcodes may also be stored and recognized.

The system must detect whether a scanned identifier already exists.

---

# 32. Barcode and QR

Initial barcode technology:

```text
Code 128
```

QR Code should also be supported.

The system can generate:

- single barcode
- multiple barcodes
- batch barcodes
- QR codes
- printable labels

Labels may contain configurable fields such as:

- Item name
- OID
- Barcode
- QR
- Category
- SKU
- optional information

---

# 33. Barcode scanning devices

The system must work with inexpensive barcode scanners.

The main assumption is keyboard-emulation scanners.

Typical flow:

```text
Barcode Scanner
   ↓
Keyboard/Input
   ↓
Browser
   ↓
React
   ↓
API
```

No vendor-specific SDK should be required for ordinary USB scanner operation.

---

# 34. Camera scanning

The system should also support:

- Laptop camera
- Mobile camera
- Browser camera

as an alternative scanning mechanism.

Both physical scanners and cameras should produce the same conceptual scan event.

---

# 35. Identification policies

Identification technologies are optional.

Admin must be able to configure:

```text
Disabled
Optional
Required
```

and eventually configure policies at multiple levels.

Example:

```text
Organization:
Barcode optional

Warehouse A:
Barcode required

Warehouse B:
RFID required

Laptop:
Barcode + RFID required
```

Policies may be based on:

- organization
- warehouse
- item type
- item

The policy hierarchy must be explicitly defined by the implementation.

---

# 36. Core inventory philosophy

Inventory is the heart of the application.

The system must be ledger-driven.

Do not make inventory dependent on the dashboard.

Do not treat `current_quantity` as the only source of truth.

The architecture is:

```text
Inventory Transaction
       ↓
Transaction Lines
       ↓
Inventory Movement Ledger
       ↓
Inventory Balance
```

The ledger is historical.

The balance is the optimized current-state representation.

---

# 37. Inventory transaction types

Initial transaction types:

```text
OPENING
RECEIPT
ISSUE
TRANSFER_DISPATCH
TRANSFER_RECEIVE
RETURN
ADJUSTMENT
AUDIT_ADJUSTMENT
```

Future types can include:

- Disposal
- Scrap
- Reclassification
- Other controlled transaction types

---

# 38. Inventory ledger

Every stock-affecting event must produce immutable historical movement records.

Examples:

```text
+100 receipt
-20 issue
-30 transfer out
+15 return
```

The current result is calculated as the balance.

The history must always be reconstructable.

---

# 39. Inventory balance

Maintain optimized current balance data.

Conceptually:

```text
Warehouse
Location
Item
Lot
Status
Quantity
Reserved Quantity
Available Quantity
```

Formula:

```text
Available = On Hand - Reserved
```

---

# 40. Inventory invariants

These are non-negotiable.

### No negative stock

By default:

```text
Available < 0
```

must be rejected.

### Reservation constraint

```text
Reserved <= On Hand
```

### Availability

```text
Available = On Hand - Reserved
```

### Serialized quantity

Serialized inventory unit:

```text
Quantity = 1
```

### Atomicity

A stock transaction must either fully succeed or fully roll back.

### Immutable ledger

Posted inventory movements cannot simply be edited.

Corrections must create compensating transactions.

### Auditability

Every significant stock operation must identify who, what, when and where.

### Idempotency

Retried requests must not accidentally create duplicate transactions.

---

# 41. Inventory valuation

The organization can select a valuation methodology:

```text
FIFO
Weighted Average
Specific Identification
```

One method is active for the organization at a time.

The method should not be casually changed once meaningful inventory transactions exist.

The final implementation should use controlled configuration/migration if methodology must be changed later.

---

# 42. Example valuation

```text
Lot 001:
100 units × Tk 10 = Tk 1,000

Lot 002:
100 units × Tk 12 = Tk 1,200

Total:
Tk 2,200
```

The system must retain both lot/cost histories.

When stock is issued, the selected valuation methodology determines the cost impact.

---

# 43. Opening stock

The system must support opening inventory when first deployed.

Opening stock is not a direct balance overwrite.

It is an actual inventory transaction:

```text
OPENING
```

Opening stock can be entered:

- manually
- through Excel import

Only Admin can perform opening-stock setup/adjustment according to the agreed rule.

Opening stock corrections should use controlled adjustments rather than destructive edits.

---

# 44. Stock In

Support:

- manual stock in
- mass stock in
- barcode-assisted stock in
- QR-assisted stock in
- future RFID-assisted stock in
- future API-assisted stock in

Stock-in may require approval according to role/workflow settings.

---

# 45. Mass stock in

Example:

```text
Create receipt
    ↓
Item = Matador Pen
Quantity = 1000
    ↓
Generate inventory identities if required
    ↓
Generate barcode/QR
    ↓
Print labels
    ↓
Scan labels
    ↓
Confirm stock
```

For repeated attributes, values entered into the first row may be propagated automatically to the remaining rows, while retaining the ability to edit individual rows.

Example:

```text
1000 units

First row:
Brand = Matador
Unit cost = 10
Model = X

Remaining rows:
Automatically inherit these values
```

Individual overrides remain possible.

---

# 46. Stock Out

Support:

- requisition-based stock issue
- direct stock out
- mass stock out
- barcode-assisted stock out
- future RFID/BLE-assisted operations

Stock out must identify:

- issuer
- receiver
- warehouse
- item
- quantity
- location where applicable
- date/time
- reference
- approval state

---

# 47. Receiver

The receiver is not necessarily a system user.

Supported receiver concepts:

- User
- Employee
- Department
- Office
- External Person
- Contractor
- Organization
- Other

The stock transaction must retain who actually received the material.

---

# 48. Mass stock out

Typical workflow:

```text
Open mass stock out
      ↓
Scan many barcodes
      ↓
Validate
      ↓
Display scan summary
      ↓
Select receiver
      ↓
Confirm
      ↓
One controlled transaction
```

Example summary:

```text
Scanned: 100
Valid: 96
Already issued: 3
Not found: 1
```

The user must resolve invalid scans before final posting.

---

# 49. Stock Return

Support:

```text
Issue
  ↓
Receiver
  ↓
Return
  ↓
Inspection
  ↓
Available / Damaged / Quarantine
```

Return is a real transaction.

---

# 50. Stock condition/status

Recommended inventory states:

```text
AVAILABLE
RESERVED
IN_TRANSIT
DAMAGED
QUARANTINED
LOST
EXPIRED
RETURNED
DISPOSED
```

The final system may make statuses configurable.

A status should specify whether the quantity:

- counts as stock
- is available for issue

---

# 51. Reservation

When a requisition is approved, stock is reserved.

Example:

```text
On Hand = 100
Reserved = 20
Available = 80
```

Approval must not reduce On Hand.

Physical issue does.

Conceptually:

```text
Approve requisition
        ↓
Reserve stock
        ↓
Issue physically
        ↓
Consume reservation
```

---

# 52. Requisition

A requisition can contain multiple item lines.

Lifecycle:

```text
DRAFT
   ↓
SUBMITTED
   ↓
PENDING_APPROVAL
   ↓
APPROVED
   ↓
PARTIALLY_ISSUED
   ↓
COMPLETED
```

Alternative states:

```text
REJECTED
CANCELLED
EXPIRED
```

A requisition may be partially issued.

Example:

```text
Requested = 100
Approved = 100
Issued = 60
Remaining = 40
```

---

# 53. Approval workflow

Approvals are configurable and multi-level.

Example:

```text
Requisition
   ↓
Level 1
   ↓
Level 2
   ↓
Level 3
```

Possible approval selection logic:

```text
ANY_ONE
ALL_REQUIRED
MINIMUM_N_OF_M
```

Approval can use:

- Roles
- Specific users

Self-approval is configurable.

The workflow must store approval history.

---

# 54. Warehouse Transfer

Transfers occur between warehouses.

Typical lifecycle:

```text
Create Transfer
    ↓
Approval
    ↓
Dispatch
    ↓
IN TRANSIT
    ↓
Destination Receive
    ↓
Completed
```

Do not instantly remove stock from A and add it to B without representing the transit state.

Support:

- partial shipment
- partial receipt
- discrepancy
- transfer history

---

# 55. Physical Audit

The system has an **Audit** feature for physical stock verification.

The Store In-Charge or another authorized role can create an audit.

Workflow:

```text
In-Charge
   ↓
Create Audit
   ↓
Select Auditor
   ↓
Optionally add more auditors
   ↓
System provides expected item/quantity list
   ↓
Physical verification
   ↓
Auditor records counted quantities
   ↓
Variance calculated
   ↓
Auditor submits
   ↓
In-Charge reviews
   ↓
Approve / Reject
   ↓
Adjustment transaction if approved
```

Audit must never directly overwrite inventory.

---

# 56. Audit line

Audit comparison should include:

```text
Item
Location
Expected Quantity
Counted Quantity
Variance
Condition
Remarks
Evidence
```

Formula:

```text
Variance = Counted - Expected
```

Audit can be:

- warehouse-level
- location-level

and should support barcode/RFID-assisted counting.

---

# 57. Putaway rules

When stock arrives, the system should recommend where to keep it.

Example:

```text
Category = Electronics
Item Type = Laptop
Warehouse = A

Recommendation:
Zone 2 / Rack 4
```

Rules must support:

- priority
- category
- item type
- item
- warehouse
- other future criteria
- capacity checks

The system recommends a location.

An authorized user may override the recommendation.

Record:

- suggested location
- actual location
- rule used
- override reason
- user
- timestamp

---

# 58. Location capacity and smart putaway

Future logic may consider:

```text
quantity capacity
weight capacity
volume capacity
```

Example:

```text
Rack A = 90% full
Rack B = 40% full
```

The rule engine may recommend Rack B.

Capacity optimization should be introduced progressively.

---

# 59. Reorder

Reorder is a first-class feature.

Reorder rules belong primarily to:

```text
Item + Warehouse
```

rather than Role.

Example:

```text
Matador Pen

Warehouse A:
Reorder Point = 10

Warehouse B:
Reorder Point = 20
```

The role controls who can configure the threshold.

---

# 60. Reorder alert logic

When:

```text
Available <= Reorder Point
```

the system generates a reorder/low-stock event.

Example:

```text
Current Available = 10
Reorder Point = 10
```

This triggers:

- dashboard alert
- in-app notification
- email depending on configuration

Duplicate repetitive alerts must be controlled.

---

# 61. Notification engine

Notifications should be event driven.

Business event:

```text
STOCK_RECEIVED
STOCK_ISSUED
REQUISITION_SUBMITTED
REQUISITION_APPROVED
REQUISITION_REJECTED
TRANSFER_CREATED
TRANSFER_DISPATCHED
TRANSFER_RECEIVED
AUDIT_SUBMITTED
AUDIT_APPROVED
REORDER_TRIGGERED
LOCATION_MISMATCH
```

Then:

```text
Event
   ↓
Notification Rule
   ↓
Recipients
   ↓
Channel
```

Recipients can be:

- Role
- Specific user
- Warehouse role
- Selected user list
- Additional email address

Channels:

- In-app
- Email
- SMS later

Notification configuration should be handled through Master Settings/rules.

---

# 62. Email configuration

Admin-only settings should support:

- SMTP host
- SMTP port
- TLS/SSL
- username
- password/secret
- sender email
- sender name
- reply-to
- timeout
- enabled state

Provide:

```text
Send Test Email
```

Email credentials must not be exposed in normal API responses.

---

# 63. Email event recipients

Example:

```text
LOW_STOCK
   ↓
Store In-Charge
Store Approver
Warehouse Manager
Selected users
Additional email addresses
```

Another event may have different recipients.

---

# 64. Bilingual architecture

The whole system must support:

```text
English
Bangla
```

UI language switching must be dynamic.

Master data also supports bilingual values.

Example:

```text
name_en = Electronics
name_bn = ইলেকট্রনিক্স
```

The design should distinguish:

- static UI translation
- dynamic database/master-data translation

Translation must not be hard-coded into business logic.

---

# 65. Theme system

There are four built-in themes:

```text
Spectrum
Default
Light
Dark
```

Default theme:

```text
Spectrum
```

Users can save personal preferences.

Users may customize a controlled set of UI colors, such as:

- primary
- background
- text

Use design tokens/CSS variables rather than hard-coded styles.

Administrators can define organization-level theme defaults.

---

# 66. User preferences

User preferences may contain:

- language
- theme
- custom colors
- dashboard layout
- visible widgets
- saved filters
- other UX preferences

Preferences are per user.

---

# 67. Master Settings

There must be an Admin-only **Master Settings** module.

It should not be one enormous database table.

Settings should be categorized:

```text
General
Organization
Authentication
Security
Inventory
Valuation
Approval
Barcode / QR
RFID
Bluetooth
Reorder
Notifications
Email
Reporting
Localization
Theme
```

Master Settings contain system/default configuration.

Complex business definitions should remain proper relational entities.

Examples that should remain dedicated entities:

- Roles
- Permissions
- Approval workflows
- Putaway rules
- Reorder policies
- Notification rules
- UOM conversions
- Report definitions

---

# 68. Settings hierarchy

Prefer:

```text
System Default
   ↓
Organization Configuration
   ↓
Warehouse Override
   ↓
Item/Specific Policy
```

Example:

```text
Global:
Barcode optional

Warehouse A:
Barcode mandatory

Warehouse B:
RFID mandatory

Laptop:
Barcode + RFID required
```

---

# 69. Dashboard architecture

Do not create two completely separate dashboard applications.

Use one dashboard engine.

Its data is determined by:

```text
User
 ↓
Permissions
 ↓
Warehouse Scope
 ↓
Filters
 ↓
Dashboard queries
```

A user assigned:

```text
Warehouse A
Warehouse D
Warehouse E
```

sees only aggregated data from those warehouses.

A management/dashboard permission is separate from ordinary dashboard permission.

---

# 70. Dashboard KPIs

Initial KPIs:

- Total Stock Value
- Total Stock Quantity
- Total Item Types
- Number of accessible warehouses
- Reorder/low-stock item count
- Critical items
- Pending requisitions
- Pending transfers
- transaction totals

Charts:

- Stock by warehouse
- Stock by category
- Monthly transaction trend
- Top items
- Most demanded items
- Stock valuation

Filters:

- Date
- Warehouse
- Category
- Item
- Location
- Custom range

---

# 71. Saved dashboard configuration

Users may save:

- dashboard layout
- visible widgets
- selected warehouse filters
- date filters
- other preferences

---

# 72. Reporting architecture

Use a reusable report engine.

A report should have:

```text
Report Definition
   ↓
Allowed Roles
   ↓
Available Filters
   ↓
Available Columns
   ↓
Data Source
   ↓
Result
```

Users should not construct arbitrary SQL.

The system should use safe/whitelisted datasets.

---

# 73. Initial reports

Important reports:

- Current Stock
- Stock by Warehouse
- Stock by Location
- Stock by Category
- Stock Valuation
- Stock In
- Stock Out
- Stock Return
- Inventory Movement
- Item Ledger
- Opening Stock
- Reorder/Low Stock
- Requisition
- Transfer
- Audit
- other future reports

---

# 74. Report access

Report visibility is role based.

Role settings should show the available reports.

Admin chooses which reports a role can access.

Potential permissions:

- View
- Export PDF
- Export XLSX
- Export CSV

All report access remains subject to warehouse scope.

---

# 75. Combined reports

If:

```text
Warehouse A = 100 Apple
Warehouse B = 200 Apple
```

combined report:

```text
Apple = 300
```

while still showing:

```text
Warehouse A = 100
Warehouse B = 200
```

Reports can be generated:

- separately
- combined

depending on user selection and permissions.

---

# 76. Report column selection

Users should see a column-selection interface.

Example:

```text
Item           ✓
Category       ✓
Warehouse      ✓
Location       ✓
Quantity       ✓
Unit Cost      ✓
Total Value    ✓
Supplier       ☐
Notes          ☐
```

The selected columns must drive:

- web report
- PDF
- XLSX
- CSV

Default recommended columns should already be selected.

---

# 77. Report execution

Small reports may run immediately.

Large reports should run as background jobs through Celery.

Report execution history should record:

- user
- report
- filter
- columns
- warehouse scope
- format
- status
- timestamps
- generated file if applicable

---

# 78. Monthly inventory snapshots

The system must automatically preserve month-wise inventory history.

At month-end:

```text
Warehouse
Item
Location
Lot
Quantity
Reserved
Available
Unit Cost
Total Value
```

is captured.

Example:

```text
September 2026
October 2026
November 2026
```

Snapshots are immutable.

The snapshot represents the historical state at that time and must not change because of later transactions.

---

# 79. Automatic monthly report

Celery can run:

```text
Month end
   ↓
Calculate final stock state
   ↓
Create immutable snapshot
   ↓
Generate report
   ↓
Save report
   ↓
Optional PDF/XLSX/CSV
   ↓
Email selected recipients
```

Recipients are selected according to notification/report configuration.

---

# 80. Attachment system

Optional attachments should be supported for:

- Stock In
- Stock Out
- Requisition
- Transfer
- Audit
- Supplier
- Item
- other business entities

Examples:

- Purchase invoice
- Delivery challan
- Authorization document
- Audit photo
- Other evidence

Metadata is stored in PostgreSQL.

Physical file storage can initially use persistent Docker storage and later move to object storage.

---

# 81. Audit log

The platform must have a central audit log.

Each important event should capture:

- User
- Action
- Entity
- Entity ID
- Before value
- After value
- Timestamp
- IP if available
- Request ID if available

Examples:

```text
CREATE_USER
CHANGE_ROLE
CHANGE_PERMISSION
CREATE_WAREHOUSE
STOCK_IN
STOCK_OUT
APPROVE_REQUISITION
CHANGE_REORDER_POINT
CHANGE_MASTER_SETTING
FORCE_LOGOUT
```

Administrators may view the audit log.

Normal users should not edit/delete it.

---

# 82. Database deletion strategy

Master data generally uses soft deletion/deactivation.

Examples:

- User deactivated, not deleted
- Warehouse deactivated
- Location deactivated
- Item deactivated
- Supplier deactivated

Historical transactional records remain.

Posted inventory transactions and movements must not be physically deleted.

---

# 83. RFID architecture

RFID is Phase 3.

Initial objective:

> Zone-level tracking using inexpensive UHF RFID hardware.

Architecture:

```text
RFID Tag
   ↓
RFID Reader
   ↓
Hardware Adapter
   ↓
Hardware Event
   ↓
Inventory Identifier
   ↓
Inventory Unit
```

Reader may map to:

```text
Warehouse A / Zone 2
```

---

# 84. RFID event

An RFID event may contain:

- Tag ID
- Reader
- Antenna if available
- Timestamp
- RSSI/signal strength
- Warehouse
- Zone
- Processing status
- raw payload

---

# 85. Official location vs detected location

These must remain separate.

```text
Official Location
```

means where the inventory system says the item should be.

```text
Last Detected Location
```

means where hardware most recently detected it.

Example:

```text
Official:
Warehouse A / Zone 2 / Rack 4

RFID:
Warehouse A / Zone 3

System:
LOCATION MISMATCH
```

This distinction is important for warehouse intelligence and future logistics use cases.

---

# 86. RFID optionality

Inventory must function perfectly when RFID is disabled.

Hardware-specific logic must remain in adapters.

Do not couple inventory transactions directly to a specific RFID vendor.

A mock RFID adapter/simulator should exist for testing.

---

# 87. Bluetooth/BLE architecture

Bluetooth/BLE is optional and should not delay the core inventory system.

Architecture:

```text
BLE Tag / Beacon
   ↓
BLE Gateway
   ↓
BLE Adapter
   ↓
Hardware Event
   ↓
Inventory System
```

Initial objective:

- item identification
- zone-level location
- last detected location
- RSSI
- confidence

Do not promise precise positioning from cheap hardware.

BLE should be optional.

---

# 88. Hardware abstraction

Common hardware architecture:

```text
Hardware Device
      ↓
Adapter
      ↓
Hardware Event
      ↓
Business Event
      ↓
Inventory/Location/Notification processing
```

This allows:

- cheap devices
- different manufacturers
- different protocols
- future hardware

without rewriting the inventory engine.

---

# 89. External API

Initial integration capability:

```text
External System
      ↓
REST API
      ↓
Internal Item Master
```

Initial scope is primarily item/master-data integration.

Do not initially allow external systems to freely create:

- users
- warehouses
- inventory transactions

unless a future phase explicitly defines it.

---

# 90. Future external integration

Architecture should eventually support:

- REST
- Webhooks
- Scheduled polling
- CSV
- Excel
- other connectors

External ID mappings should be maintained.

---

# 91. Advanced search

Future search should be able to find:

- Item
- Item Type
- Category
- Brand
- SKU
- OID
- Barcode
- QR
- RFID
- Bluetooth
- Lot
- Supplier
- Warehouse
- Location
- Status
- Condition

Example:

```text
Find all Matador Pen stock.
```

Result:

```text
Warehouse A = 100
Warehouse B = 200
Warehouse C = 50

Total = 350
```

Search must respect authorization and warehouse scope.

---

# 92. Concurrency

Inventory operations may occur simultaneously.

Therefore database transactions/locking/concurrency control are critical.

Example:

Two users simultaneously issue the last 5 units.

The system must not allow both to successfully consume the same stock.

Inventory mutations should use appropriate database transaction isolation/locking strategies.

---

# 93. Idempotency

Important operations must be safe against request retries.

Examples:

- stock posting
- external API imports
- hardware event processing
- report generation requests

A duplicate request must not create duplicate stock movements.

---

# 94. API-first architecture

React must never contain business-authority logic.

Correct:

```text
React
 ↓
REST API
 ↓
Django authorization
 ↓
Domain service
 ↓
Database
```

The server must enforce:

- authentication
- permission
- organization scope
- warehouse scope
- business invariants

---

# 95. Domain service principle

For stock-affecting operations, use a controlled domain/application service.

Example:

```text
StockInService
StockOutService
TransferService
ReservationService
AuditAdjustmentService
```

A stock-in service may perform:

```text
authorization
validation
UOM conversion
lot creation
inventory unit creation
identifier validation
inventory movement
balance update
audit logging
event generation
notification
```

inside one controlled database transaction.

---

# 96. Event-driven internal architecture

A lightweight internal event mechanism should be used.

Example:

```text
STOCK_RECEIVED
STOCK_ISSUED
STOCK_TRANSFERRED
REQUISITION_SUBMITTED
REQUISITION_APPROVED
REORDER_TRIGGERED
AUDIT_SUBMITTED
AUDIT_APPROVED
USER_LOGGED_IN
USER_FORCED_LOGOUT
LOCATION_MISMATCH
```

The event can trigger:

- notifications
- audit
- reports
- background jobs
- hardware processing

without tightly coupling modules.

Kafka is not required.

---

# 97. Platform settings and feature flags

Features such as:

- RFID
- BLE
- QR
- Reorder
- Email
- SMS
- OTP
- Approval

should be configurable.

The system should know whether a feature is:

```text
Enabled
Disabled
Optional
Required
```

where applicable.

---

# 98. Security principles

The system must follow:

- server-side authorization
- hashed passwords
- secure password reset
- secure session management
- protected secrets
- CSRF protection where applicable
- CORS configuration
- secure cookies
- rate limiting where appropriate
- audit trail
- input validation
- output filtering
- organization isolation
- warehouse scope enforcement
- protection against duplicate transaction posting

---

# 99. Database philosophy

Use PostgreSQL.

Use UUID primary keys.

Use human-readable business identifiers separately.

Examples:

```text
UUID:
internal primary key

OID:
INV-2026-000001

SKU:
ELE-LAP-00001

Transaction Number:
STK-IN-2026-000001
```

Use:

```text
TIMESTAMPTZ
```

for timestamps.

Use decimal numeric types for:

- quantity
- monetary values

Do not use floating-point for financial values.

---

# 100. Main conceptual database domains

The eventual database will include domains similar to:

## Platform

```text
organizations
users
user_profiles
organization_memberships
auth_sessions
password_reset_tokens
permissions
roles
role_permissions
user_role_assignments
role_warehouse_scopes
user_preferences
audit_logs
attachments
settings
email_configurations
notification_rules
notifications
notification_deliveries
```

## Warehouse / Master Data

```text
warehouses
locations
categories
item_types
items
brands
manufacturers
suppliers
units_of_measure
uom_conversions
item_custom_field_definitions
item_custom_field_values
```

## Inventory

```text
inventory_lots
inventory_units
inventory_identifiers
inventory_statuses
inventory_transactions
inventory_transaction_lines
inventory_movements
inventory_balances
inventory_reservations
item_warehouse_policies
reorder_events
parties
```

## Workflow

```text
requisitions
requisition_lines
approval_workflows
approval_workflow_steps
approval_step_roles
approval_step_users
approval_instances
approval_actions
stock_transfers
stock_transfer_lines
inventory_in_transit
stock_returns
stock_audits
stock_audit_assignments
stock_audit_lines
putaway_rules
putaway_decisions
```

## Reporting

```text
report_definitions
report_columns
report_role_access
saved_reports
report_executions
inventory_monthly_snapshots
inventory_monthly_snapshot_lines
```

## Hardware/Integration

```text
hardware_devices
hardware_events
integration_systems
external_item_mappings
import_jobs
```

The exact physical schema should be designed by the implementing AI based on this concept, but the conceptual responsibilities must remain intact.

---

# 101. Current location and hardware location

For individually identifiable inventory, maintain:

```text
current_location
```

and:

```text
last_detected_location
```

plus:

```text
last_detected_at
last_detection_source
detection_confidence
```

Official inventory location should never automatically become hardware location without appropriate business rules.

---

# 102. Reporting data scope

Every dashboard/report/query must follow the same authorization engine:

```text
User
 ↓
Role
 ↓
Permission
 ↓
Warehouse Scope
 ↓
Query
```

Do not create a separate access-control implementation for:

- dashboard
- report
- search
- stock
- warehouse

---

# 103. Reusable platform goal

Eventually another solution should be able to reuse:

```text
Authentication
Users
Profiles
RBAC
Permissions
Scope
Sessions
Login history
Audit
Notifications
Email
Theme
Localization
Attachments
Settings
Organization
```

For example:

```text
Platform Core
      │
 ┌────┼─────────┐
 │    │         │
Inventory   ERP   Other systems
```

The inventory application must not permanently own the generic platform features.

---

# 104. Phase strategy

Development must be incremental.

Do not ask an AI to build the entire system in one pass.

The complete roadmap is:

---

## PHASE 0 — Engineering Foundation

Build:

- repository
- Docker Compose
- React
- TypeScript
- Django
- DRF
- PostgreSQL
- Redis
- Celery
- environment system
- logging foundation
- testing
- migrations
- API conventions
- documentation
- health checks

No inventory functionality.

---

## PHASE 1A — Platform Core

Build:

- organization foundation
- Super Admin
- Admin
- users
- profiles
- login
- logout
- forgot password
- password reset
- sessions
- login history
- force logout
- RBAC
- permissions
- roles
- role assignments
- dashboard permission
- report permission
- audit
- Master Settings
- email configuration
- bilingual foundation
- themes
- preferences
- branding
- attachment foundation
- notification foundation

---

## PHASE 1B — Warehouse & Master Data

Build:

- warehouse CRUD
- warehouse deactivation
- dynamic locations
- location hierarchy
- capacity
- status
- categories
- item types
- items/SKU
- brand
- manufacturer
- supplier
- UOM
- conversion
- custom fields
- English/Bangla data
- warehouse scope integration

---

## PHASE 1C — Inventory Engine

Build:

- lot
- batch
- inventory unit
- OID
- parent/sub-ID
- inventory identifiers
- inventory status
- inventory condition
- opening stock
- stock in
- direct stock out
- return
- adjustment
- inventory transaction
- ledger
- balance
- reservation foundation
- on-hand
- reserved
- available
- valuation
- item/warehouse policy
- receiver/party

Strong testing is required here.

---

## PHASE 1D — Barcode & QR

Build:

- Code 128
- QR
- OID/barcode relationship
- multiple identifiers
- label generation
- batch generation
- printable labels
- cheap USB scanner
- keyboard-emulation scanner
- browser camera
- mobile camera
- laptop camera
- mass scanning
- mass stock-in
- mass stock-out
- duplicate scan handling
- scanner validation
- identification policy foundation

---

## PHASE 1E — Dashboard & Reporting

Build:

- dynamic dashboard engine
- management dashboard permission
- warehouse-scoped dashboard
- KPIs
- charts
- filters
- saved dashboard preferences
- report definitions
- role report access
- current-stock reports
- valuation
- movement
- stock in/out
- opening stock
- warehouse reports
- combined reports
- column selection
- PDF
- XLSX
- CSV
- report execution
- monthly snapshots
- monthly immutable history
- automatic monthly reporting foundation

At this point:

> Phase 1 is considered the first complete application release.

---

# PHASE 2 — Operational Workflow

Build:

- requisition
- requisition lines
- multi-level approval
- approval workflow
- any-one/all/minimum-N
- self-approval setting
- approval history
- reservation
- partial issue
- transfer
- transfer approval
- dispatch
- in-transit
- partial receipt
- discrepancy
- return
- physical audit
- multiple auditors
- audit approval
- audit adjustment
- putaway
- putaway rules
- rule priority
- capacity-aware recommendation
- reorder
- reorder events
- event notifications

---

# PHASE 3 — RFID

Build:

- hardware device model
- RFID reader
- reader-to-warehouse
- reader-to-zone
- RFID tag identifier
- RFID events
- event processing
- zone-level detection
- last detected location
- mismatch detection
- mock RFID adapter
- generic reader adapter

Real hardware testing occurs once actual inexpensive UHF hardware is purchased.

---

# PHASE 4 — Bluetooth / BLE

Build:

- BLE identifier
- BLE beacon
- BLE gateway
- gateway mapping
- detection events
- RSSI
- last detected location
- confidence
- mock BLE adapter

Keep it optional.

Do not make the entire project depend on Bluetooth.

---

# PHASE 5 — Integration & Automation

Build:

- external REST API
- external system registration
- external ID mapping
- import jobs
- retries
- idempotency
- advanced search
- scheduled jobs
- automatic monthly report
- email report delivery
- further webhook/integration foundations

---

# PHASE 6 — Communication, Security & Gate Pass

Build:

- OTP
- email OTP
- mobile OTP foundation
- SMS abstraction
- SMS notifications
- enhanced password policy
- login security
- account lockout
- session policies
- gate pass
- driver
- vehicle
- receiver
- gate movement
- gate audit

---

# PHASE 7 — Advanced Warehouse

Possible capabilities:

- cycle counting
- scheduled audits
- advanced putaway
- capacity optimization
- picking
- packing
- pallet
- container
- kits
- warehouse task management
- label batch management
- picking verification

All must use the existing inventory engine.

Do not create a second stock engine.

---

# PHASE 8 — AI / Intelligence

Possible features:

- demand forecasting
- reorder recommendations
- consumption prediction
- slow-moving inventory
- dead stock
- abnormal movement detection
- natural-language inventory search
- AI report summaries
- AI audit analysis
- warehouse optimization recommendations

AI can recommend.

AI cannot silently modify official inventory.

---

# PHASE 9 — Production Hardening

Perform:

- security review
- performance optimization
- concurrency testing
- database optimization
- backup
- restore
- monitoring
- error logging
- secure Docker configuration
- HTTPS/reverse proxy readiness
- production environment
- Celery reliability
- Redis reliability
- file storage hardening
- secrets management

---

# PHASE 10 — Multi-Organization

Enable:

```text
Organization A
Organization B
Organization C
```

with complete data isolation.

Cross-organization access must be tested directly against APIs.

---

# PHASE 11 — Reusable Platform Extraction

Extract/repackage generic platform capabilities:

- user
- authentication
- RBAC
- permissions
- scope
- sessions
- audit
- notifications
- theme
- localization
- settings
- attachments
- organization

Demonstrate reuse in a second application/module.

---

# PHASE 12 — Advanced Hardware / IoT

Future ecosystem:

- industrial RFID
- RFID portals
- handheld RFID
- multiple antennas
- BLE gateways
- smart shelves
- weight sensors
- IoT sensors
- barcode printers
- warehouse terminals
- CCTV integration
- WMS/ERP integrations

---

# 105. Phase implementation rule

Every phase must follow:

```text
Requirements
   ↓
Architecture
   ↓
Database
   ↓
Backend
   ↓
API
   ↓
Backend tests
   ↓
Frontend
   ↓
Frontend tests
   ↓
Integration tests
   ↓
Security tests
   ↓
Acceptance
   ↓
Git release
   ↓
Next phase
```

Do not start the next phase until the current phase passes acceptance criteria.

---

# 106. Phase acceptance

Every phase must have:

- objective
- scope
- database changes
- API changes
- frontend changes
- tests
- acceptance criteria
- known issues
- out-of-scope features

The AI should explicitly report:

```text
PASS
FAIL
```

for every acceptance criterion.

---

# 107. Git/release strategy

Use version control.

Recommended milestones:

```text
Phase 0        v0.1.0
Phase 1A       v0.2.0
Phase 1B       v0.3.0
Phase 1C       v0.4.0
Phase 1D       v0.5.0
Phase 1E       v1.0.0

Phase 2        v1.1.0
Phase 3 RFID   v1.2.0
Phase 4 BLE    v1.3.0
Phase 5        v1.4.0
Phase 6        v1.5.0
Phase 7        v1.6.0
Phase 8        v1.7.0
Phase 9        v1.8.0
Phase 10       v2.0.0
Phase 11       v2.1.0
Phase 12       v2.2.0
```

Each accepted phase should be reproducible and recoverable.

---

# 108. Required project documentation

The AI implementing this system should create a documentation repository such as:

```text
AGENTS.md

odc/
├── 00-project/
│   ├── vision.md
│   ├── requirements.md
│   ├── glossary.md
│   └── roadmap.md
│
├── 01-architecture/
│   ├── system-architecture.md
│   ├── application-architecture.md
│   ├── database-architecture.md
│   ├── inventory-architecture.md
│   ├── workflow-architecture.md
│   ├── reporting-architecture.md
│   ├── hardware-architecture.md
│   ├── notification-architecture.md
│   └── integration-architecture.md
│
├── 02-database/
│   ├── schema.md
│   ├── relationships.md
│   ├── indexes.md
│   ├── constraints.md
│   ├── migration-strategy.md
│   └── audit-strategy.md
│
├── 03-backend/
│   ├── structure.md
│   ├── api-conventions.md
│   ├── service-layer.md
│   └── testing.md
│
├── 04-frontend/
│   ├── architecture.md
│   ├── ui-guidelines.md
│   ├── theme-system.md
│   ├── localization.md
│   └── accessibility.md
│
├── 05-hardware/
│   ├── barcode.md
│   ├── qr.md
│   ├── rfid.md
│   └── bluetooth.md
│
├── 06-rbac/
│   ├── permissions.md
│   ├── roles.md
│   ├── scope-model.md
│   └── authorization.md
│
├── 07-reporting/
│   ├── dashboard.md
│   ├── report-engine.md
│   └── monthly-snapshot.md
│
├── 08-settings/
│   ├── master-settings.md
│   ├── notifications.md
│   └── email.md
│
└── 09-phases/
    ├── phase-00.md
    ├── phase-01a.md
    ├── phase-01b.md
    ├── phase-01c.md
    ├── phase-01d.md
    ├── phase-01e.md
    ├── phase-02.md
    ├── phase-03.md
    ├── phase-04.md
    ├── phase-05.md
    ├── phase-06.md
    ├── phase-07.md
    ├── phase-08.md
    ├── phase-09.md
    ├── phase-10.md
    ├── phase-11.md
    └── phase-12.md
```

The AI may choose a different exact file organization, but the information must be documented.

---

# 109. AGENTS.md philosophy

The permanent agent instructions should tell the coding AI:

- Read architecture before modifying code.
- Read relevant phase specification before implementation.
- Do not skip tests.
- Do not implement future phases prematurely.
- Do not casually redesign established models.
- Protect inventory invariants.
- Protect authorization boundaries.
- Preserve backward compatibility.
- Use migrations correctly.
- Do not store secrets or passwords insecurely.
- Do not duplicate domain logic.
- Do not build a second inventory engine.
- Do not treat frontend visibility as security.
- Maintain documentation.

---

# 110. Most important design rules

These rules should be considered architectural invariants.

### Rule 1

Inventory is ledger-driven.

### Rule 2

Posted movements are immutable.

### Rule 3

Negative stock is prohibited by default.

### Rule 4

Available = On Hand - Reserved.

### Rule 5

Reserved cannot exceed On Hand.

### Rule 6

Approved requisitions reserve stock.

### Rule 7

Physical issue consumes reservation.

### Rule 8

Corrections create compensating transactions.

### Rule 9

Opening stock is a transaction.

### Rule 10

Barcode/RFID/BLE are identification technologies, not the inventory itself.

### Rule 11

The system must work without any hardware.

### Rule 12

Official location and hardware-detected location are different concepts.

### Rule 13

Warehouse scope is part of authorization.

### Rule 14

React is never the security boundary.

### Rule 15

Inventory operations must be atomic.

### Rule 16

Duplicate transaction requests must be prevented.

### Rule 17

Users are deactivated rather than destructively deleted.

### Rule 18

Historical transactions cannot be casually deleted.

### Rule 19

Reports and dashboards must use the same authorization/scope engine.

### Rule 20

Future features extend the architecture; they do not replace the core inventory engine.

---

# 111. Final conceptual architecture

```text
                         SMART INVENTORY PLATFORM
                                  │
                    ┌─────────────┴─────────────┐
                    │                           │
              PLATFORM CORE               INVENTORY DOMAIN
                    │                           │
          ┌─────────┼─────────┐        ┌────────┼─────────┐
          │         │         │        │        │         │
       Users       RBAC     Audit   Warehouse  Items   Inventory
          │         │         │        │        │         │
       Sessions  Permissions  │     Locations  SKU      Ledger
       Profile     Scope      │        │        │       Balance
       Password             Notifications      │     Reservation
          │                           │         │
          └──────────────┬────────────┘         │
                         │                      │
                    SETTINGS                LOT/UNIT
                         │                      │
                    THEMES/I18N          IDENTIFICATION
                         │              ┌───────┼───────┐
                         │              │       │       │
                         │           Barcode   RFID    BLE
                         │              │       │       │
                         └──────────────┼───────┼───────┘
                                        │
                                 WORKFLOW DOMAIN
                                        │
                    ┌───────────────────┼───────────────────┐
                    │                   │                   │
               Requisition          Transfer              Audit
                    │                   │                   │
                 Approval           In Transit          Adjustment
                    │                   │
                 Reserve             Receive
                    │
                   Issue
                                        │
                                 ANALYTICS DOMAIN
                                        │
                       ┌────────────────┴─────────────────┐
                       │                                  │
                  Dashboard                            Reports
                       │                                  │
                 KPI / Charts                    PDF/XLSX/CSV
                       │                                  │
                       └────────────────┬─────────────────┘
                                        │
                               Monthly Snapshot
```

---

# 112. Long-term objective

The final platform should evolve from:

```text
Basic Inventory
```

to:

```text
Smart Warehouse Platform
```

and eventually:

```text
Reusable Enterprise Platform
```

with:

```text
User
RBAC
Authentication
Warehouse
Inventory
Barcode
RFID
BLE
Workflow
Reporting
Automation
AI
Integrations
```

while maintaining one reliable inventory ledger and one consistent authorization model.

---

# 113. Instructions to the implementing AI

The implementing AI should not immediately start writing application code after reading this document.

First it should:

1. Analyze the complete concept.
2. Identify ambiguities or contradictions.
3. Produce a technical architecture.
4. Produce a database architecture/ERD.
5. Define domain boundaries.
6. Define API conventions.
7. Define frontend architecture.
8. Define phase boundaries.
9. Define acceptance criteria.
10. Create repository-control documents.
11. Create phase-specific implementation specifications/prompts.
12. Only then begin Phase 0.

The AI should use its own best engineering judgment for implementation details, but it must preserve the business concepts and invariants defined here.

Where a technical implementation choice is unspecified, choose the simplest robust architecture that preserves:

- extensibility
- auditability
- security
- inventory correctness
- modularity
- future hardware integration
- future multi-organization support
- future reuse of platform components

Do not optimize for speed of initial coding at the expense of the architecture.