# Master settings

What the rules are: `docs/WORKFLOW.md`, "Master settings". This page says how the code keeps them.

## Where things are
| Part | File |
|---|---|
| Rows of the table (names, sentences, keys, step that builds them) | `backend/apps/br_org/master_rows.py` |
| Definitions (type, default, choices, per store) | `settings_defs.py` of each app |
| Read a rule | `apps/br_org/rules.py`: `setting(key, office=None, at=None)` |
| Change a rule | `apps/br_org/services_settings.py`: `change(...)`; core: `core/settings_registry/services.py` |
| Lists and history | `apps/br_org/selectors_settings.py` |
| API | `apps/br_org/views_settings.py` (`docs/API.md`) |
| Screens | `/br/settings/store`, `/admin/settings`; the new page for all rows is built in 15.9 |

## How a value is found
1. the store's own value, when the setting is per store
2. the general value of BR
3. the default in the definition

With `at` the answer is the value that counted at that moment, from the history (`SettingChange`).

## Changing
- Only the Admin: `br.settings.manage` for the whole organisation. A right for some offices gets 403.
- A reason of up to 300 letters is needed. Old value, new value, person, time and reason are kept, and written to the audit log.
- `value: null` takes the own value away. Saving the same value again writes nothing.

## Papers in progress
`ApprovalInstance.rules` holds the rules at the moment a paper was sent: the engine's own (`ENGINE_RULES`) and those a document type names (`keep_rules`). The engine and the approver rules read them from there, so a change counts for new papers only.

## Not settings
Approving your own paper, stock below zero and the lock after submit are plain code (D-BR-121).

## Adding a setting
1. Define it in `settings_defs.py` with `levels=PER_STORE` when stores may differ, and add its key to `br_org/settings_index.py` and the table of the module document.
2. Add or extend the row in `master_rows.py` when the table in `docs/WORKFLOW.md` has it.
3. Write a test that turns it both ways and mark it `@pytest.mark.setting("the.key")`. `test_master_settings.py` fails without it. A setting that a later step builds stands in `WAITING` there, with its `CO` row.
