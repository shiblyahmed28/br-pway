# Manual testing and demo guide: BR P-Way MMS

> ⚠️ The credentials below are **demo/test only**. They are created by `seed_br_demo`. Never put real passwords here; real secrets live in `.env`.
> OTP in the demo: with `EMAIL_MODE=mailpit` the codes appear in Mailpit (http://localhost:8025). SMS codes appear on the mock SMS outbox page (`/br/dev/sms-outbox`).

## Demo credentials (seeded in 10.1; earlier phases seed a subset)
| Role | Username | Password | Office | What to show |
|---|---|---|---|---|
| System Admin | `br.admin` | `Demo@1234` | IT Cell | organogram edit, users, settings, notification matrix |
| HQ (ADG-INFRA) | `adg.infra` | `Demo@1234` | HQ | HQ dashboard, map, all reports |
| CE-E | `ce.east` | `Demo@1234` | CE East | zone dashboard |
| DEN1-CTG | `den1.ctg` | `Demo@1234` | DEN-1 Chattogram | DEN dashboard, PR final approval, tier-2 approvals |
| AEN-CML | `aen.cml` | `Demo@1234` | AEN/SAEN Cumilla | approvals, transfer finder/order |
| SAEN-CML | `saen.cml` | `Demo@1234` | AEN/SAEN Cumilla | same office, second role |
| SSAE-CML | `ssae.cml` | `Demo@1234` | SSAE/WAY Cumilla | In-Charge approvals, monthly return submit |
| SK-CML | `sk.cml` | `Demo@1234` | SSAE/WAY Cumilla | direct out, stock in, drafts |
| SSAE-LKM / SK-LKM | `ssae.lkm` / `sk.lkm` | `Demo@1234` | SSAE/WAY Laksam | transfer dispatch |
| Requester (Mate, Gang 74) | `01730000228` | `Demo@1234` | Gang 74, Cumilla | mobile requests |

## Resetting the demo (0.4)
- `make seed-br`: load demo data. Safe to run again (no duplicates).
- `make seed-br-reset`: delete **only** what the seed created (users' own data stays), then load the demo again. It refuses when `BR_DEMO_MODE` is not `true`.
- One step only: `make seed-br a="--only NAME"`, or `make seed-br-reset a="--only NAME"` to reset and reseed just that step.
- On a fresh install run `make br-setup` once first (`seed_br_demo` also runs it).

## Offices seeded (1.2)
`make seed-br` loads the organogram: 1 HQ (Rail Bhaban), 2 Chief Engineer zones (`CE-E`, `CE-W`), 10 DEN, 21 AEN/SAEN sub-division offices and 49 SSAE/WAY stores (44 existing, 4 proposed, Kamalapur `SSAE/WAY-DA` piloted). Every SSAE/WAY has a core warehouse. To load later edits, put a file in the same format on the server and run `python manage.py import_offices --file x.json` (add `--dry-run` first to see the counts). It is safe to run again: it creates what is missing, updates names, status and station of what exists, and moves an office whose parent changed. A key used twice stops the load before anything is saved. Each office also gets its roles from the level's templates (205 roles in all; `make seed-br` creates the templates first). Users come in 1.4: until then give a role to a user with the core role-assignment screen to try the scope.

## Demo script (follows REQUIREMENTS §2; reset with `make seed-br-reset` first)
Each prompt that builds a step adds its exact clicks here. The final version is written in prompt 10.2.
1. Admin: organogram → add SSAE/WAY TST under AEN/SAEN Cumilla → roles created → new user → Mailpit shows the set-password link.
2. Admin: settings → In-Charge approval for direct out ON; Cumilla ERC limit 500; OTP channel email.
3. … (steps 3–12 written in 10.2)

## Test cases by module
Each prompt adds its rows. IDs: `TC-<MOD>-NN`.

### Scope (mandatory regression set, extended by every phase)
| ID | Steps | Expected | Result |
|---|---|---|---|
| TC-SCOPE-01 | AEN-CML opens `/br/stock/?office=FNI` | Empty or only permitted offices; no Feni data | ☐ |
| TC-SCOPE-02 | AEN-CML opens a Feni direct-out URL directly | 404 | ☐ |
| TC-SCOPE-03 | DEN1-CTG dashboard office picker | Lists only the SSAE/WAY offices under DEN-1 Chattogram | ☐ |
| TC-SCOPE-04 | Give a user `AEN-CML`; `GET /api/v1/br/me/scope/` | Exactly Laksam and Cumilla; dashboard SUBDIV | ☐ |
| TC-SCOPE-05 | Give a user `DEN1-CTG`; same call | The 6 SSAE/WAY under DEN-1 Chattogram; dashboard DEN | ☐ |
| TC-SCOPE-06 | Give a user `SSAE-CML`; same call; then `GET /api/v1/br/offices/SSAE/WAY-LKM/` | Only Cumilla; Laksam is 404 | ☐ |
| TC-SCOPE-07 | Admin adds a new SSAE/WAY under Cumilla; the AEN, DEN, CE and HQ users call `/br/me/scope/` | The new store is in all four, and not in `SSAE-CML` or another division | ☐ |
| TC-SCOPE-08 | Admin excludes Cumilla from `AEN-CML` (roles API); the AEN calls `/br/me/scope/` | Cumilla is gone; Laksam remains | ☐ |

### br_org
| ID | Steps | Expected | Result |
|---|---|---|---|
| ORG-1 | `make seed-br-reset`, then Django admin or shell: count offices by level | 1 HQ, 2 zones, 10 DEN, 21 sub-division, 49 SSAE/WAY; 49 warehouses; 4 proposed + 1 piloted store | |
| ORG-2 | `make seed-br` again | `organogram: created 0, already there 83` | |
| ORG-3 | After `make seed-br`, open Django admin or `GET /api/v1/br/offices/SSAE/WAY-CML/roles/` as the admin | Three roles: `SSAE-CML` (END_USER, INCHARGE, SELF), `SK-CML` (KEEPER), `REQ-CML` (MOBILE, own records only) | |
| ORG-4 | Roles of `SUBDIV-CML`, `DEN1-CTG`, `CE-E`, `HQ` | `AEN-CML`, `SAEN-CML`; `DEN1-CTG`; `CE-E`, `ACE-E`; `DG-HQ`, `ADG-INFRA-HQ` (205 roles in all) | |

### br_comms
| ID | Steps | Expected | Result |
|---|---|---|---|

### br_items · br_store · br_transfer · br_purchase · br_reports · br_dash · br_map · br_mobile
(added by the prompts)

## Test run log
| Date | Version/tag | Tester | Passed / Failed | Notes / bugs raised |
|---|---|---|---|---|
