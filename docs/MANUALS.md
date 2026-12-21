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

### br_org
| ID | Steps | Expected | Result |
|---|---|---|---|

### br_comms
| ID | Steps | Expected | Result |
|---|---|---|---|

### br_items · br_store · br_transfer · br_purchase · br_reports · br_dash · br_map · br_mobile
(added by the prompts)

## Test run log
| Date | Version/tag | Tester | Passed / Failed | Notes / bugs raised |
|---|---|---|---|---|
