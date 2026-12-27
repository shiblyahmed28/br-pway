# Audit reports: BR P-Way MMS

One report per phase (`phase-NN-audit.md`), per change request (`cr-NNN-audit.md`), and one final report before each demo version (`final-vX.Y-audit.md`). Write them following the phase audit protocol in AGENTS.md. A phase isn't finished until its report exists and says PASS.

## Report template
```markdown
# Phase NN audit: <phase name>

Date: YYYY-MM-DD · Agent/model: <e.g. Claude Code / Codex / Kilo Code + model> · Branch: phase/NN-<slug>
**Result: PASS | PASS WITH BLOCKERS | FAIL**

## 1. Acceptance audit
| Sub-phase | Criterion | Met | Evidence (file / test / output) |
|-----------|-----------|-----|---------------------------------|
| NN.1 | | ✅/❌ | |

## 2. Gaps and bugs found
| ID | Type (bug / gap / rule / docs) | Description | Fix | Test added |
|----|--------------------------------|-------------|-----|------------|
| BUG-NNN | | | commit `abc1234` | |

## 3. Blockers (need Shibly's decision)
| Item | Question |
|------|----------|

## 4. Quality gates (final run, after all fixes)
| Gate | Result | Notes |
|------|--------|-------|
| make ci | ✅ / ❌ | tests: N passed |
| make e2e | ✅ / ❌ | specs: N passed |
| Manual test in Chrome | ✅ / ❌ | cases: N passed · full workflow: ✅/❌ |
| Carry-overs and bugs due in this phase | closed: N, open: 0 | |

## 5. Docs checked / updated
- [ ] TODO.md · [ ] CHANGELOG.md · [ ] DATABASE.md · [ ] API.md · [ ] STRUCTURE.md · [ ] MANUALS.md · [ ] module docs

## 6. Git
Merged into master: <commit> · Tag: `phase-NN-done` · Pushed: yes / no (reason)
```
