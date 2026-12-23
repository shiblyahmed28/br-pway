# BR review, phase 8 (Rail map), phase-reviewer

Range 5d42a3b..af0d102. Verdict: **PASS WITH FIXES**, no blockers.

| # | Finding | Result |
|---|---------|--------|
| S1 | Map attachments unreadable for scoped roles; upload not tied to `br.map.edit` | Needs core: `UPSTREAM-009.md` written, waiting for the human; TODO "Left TBD (review phase 8)" |
| S2 | OSM import overwrote hand-edited line details | FIXED: an OSM import updates only geometry and stations of an edited line; test added |
| S3 | No lock on jurisdiction save | FIXED: `select_for_update` on the line in `set_jurisdiction` and `seed_jurisdictions` |
| S4 | Out-of-scope office popup returns personal contacts | DECISION for the human (TODO) |
| S5 | No small-screen layout | FIXED: `@media (max-width: 720px)` in `br-map.css` (not seen in a browser) |
| S6 | Every track save also edited the line | FIXED: line fields are sent only when touched |
| S7 | Screenshots and real-file check not done | Logged; the audit verdict states they need the file and a real browser |
| S8 | Weak tests | Segment-speed test now uses a real id and requires 400; the data-copy test still skips in Docker (TODO) |
| N2 | Feature clicks fire while adding a place | FIXED |
| N7 | Stale DemoBar mention in API.md | FIXED (br_org.md line left; text is historical) |
| N1, N3-N6, N8, N9 | Section write, store choices, ranges after length change, localdate, checksum, digits, second-org test | Logged in TODO |

Verified OK by the reviewer: office KPIs scoped, authorization on every route, no core file touched, no stock writes, additive migrations, no secrets, dependencies recorded.
