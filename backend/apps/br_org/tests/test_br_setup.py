"""0.3: `br_setup` applies BR defaults once, never overwrites an admin's change, and every key of the module docs is
registered with English and Bangla labels."""

import re
from io import StringIO
from pathlib import Path

import pytest
from django.core.management import call_command

from apps.br_org import br_profile, services, settings_index
from core.organizations.models import Organization
from core.settings_registry import registry, selectors
from core.settings_registry.models import FeatureFlag, SettingValue, TerminologyOverride

pytestmark = pytest.mark.django_db

DOCS = Path(__file__).resolve().parents[4] / "docs" / "modules"


def run(*args: str) -> str:
    out = StringIO()
    call_command("br_setup", *args, stdout=out)
    return out.getvalue()


def org() -> Organization:
    return Organization.objects.get(code="BR")


def test_first_run_creates_the_bangladesh_railway_organization():
    report = services.apply_br_defaults()
    organization = org()
    assert (organization.name_en, organization.name_bn) == ("Bangladesh Railway", "বাংলাদেশ রেলওয়ে")
    assert organization.default_language == "bn"
    assert organization.timezone == "Asia/Dhaka"
    assert organization.base_currency == "BDT"
    assert report.changes > 0 and not report.conflicts


def test_second_run_reports_zero_changes():
    run()
    again = run()
    assert "0 changes" in again
    assert "0 conflicts" in again


def test_terminology_is_set_in_both_languages():
    services.apply_br_defaults()
    term = TerminologyOverride.objects.for_org(org()).get(key="menu:item.warehouses")
    assert (term.text_en, term.text_bn) == ("SSAE/WAY", "SSAE/WAY")
    req = TerminologyOverride.objects.for_org(org()).get(key="menu:item.requisitions")
    assert req.text_bn == "চাহিদাপত্র"
    pool = TerminologyOverride.objects.for_org(org()).get(key="inventory:columns.pool")
    assert pool.text_bn == "স্টক ক্যাটাগরি"
    grade = TerminologyOverride.objects.for_org(org()).get(key="inventory:columns.grade")
    assert grade.text_bn == "অবস্থা (ধরণ)"
    cat = TerminologyOverride.objects.for_org(org()).get(key="menu:item.categories")
    assert cat.text_bn == "আইটেম গ্রুপ"
    assert TerminologyOverride.objects.for_org(org()).count() == len(br_profile.TERM_KEYS)


def test_unused_modules_are_off_for_br_and_other_orgs_are_untouched():
    services.apply_br_defaults()
    for key in br_profile.MODULES_OFF:
        assert selectors.module_enabled(key, org()) is False
        assert FeatureFlag.objects.filter(key=key, organization=org(), enabled=False).count() == 1
    # kept as SI has them: nothing written for these
    for key in ("gate_pass", "condemnation", "sms"):
        assert not FeatureFlag.objects.filter(key=key, organization=org()).exists()


def test_default_theme_is_br_gov_for_the_organization():
    services.apply_br_defaults()
    assert selectors.get("br.ui.default_theme", org=org()) == "br-gov"


def test_a_changed_terminology_is_not_overwritten_and_is_reported():
    services.apply_br_defaults()
    TerminologyOverride.objects.for_org(org()).filter(key="menu:item.requisitions").update(text_bn="অনুরোধ")
    report = services.apply_br_defaults()
    assert [i.name for i in report.conflicts] == ["menu:item.requisitions"]
    assert report.changes == 0
    assert TerminologyOverride.objects.for_org(org()).get(key="menu:item.requisitions").text_bn == "অনুরোধ"


def test_a_removed_terminology_is_not_brought_back():
    services.apply_br_defaults()
    TerminologyOverride.objects.for_org(org()).filter(key="menu:item.requisitions").update(is_active=False)
    report = services.apply_br_defaults()
    assert [i.detail for i in report.conflicts] == ["removed by an admin"]
    assert not TerminologyOverride.objects.for_org(org()).get(key="menu:item.requisitions").is_active


def test_a_module_an_admin_turned_on_stays_on():
    services.apply_br_defaults()
    FeatureFlag.objects.filter(key="custody", organization=org()).update(enabled=True)
    report = services.apply_br_defaults()
    assert [i.name for i in report.conflicts] == ["custody"]
    assert selectors.module_enabled("custody", org()) is True


def test_an_admin_chosen_theme_and_organization_language_are_kept():
    services.apply_br_defaults()
    SettingValue.objects.filter(key="br.ui.default_theme", organization=org()).update(value="classic")
    Organization.objects.filter(code="BR").update(default_language="en")
    report = services.apply_br_defaults()
    assert {i.name for i in report.conflicts} == {"br.ui.default_theme", "default_language"}
    assert selectors.get("br.ui.default_theme", org=org()) == "classic"
    assert org().default_language == "en"


def test_dry_run_prints_the_diff_and_saves_nothing():
    out = run("--dry-run")
    assert "CREATED" in out and "dry run: nothing was saved" in out
    assert not Organization.objects.filter(code="BR").exists()
    assert not TerminologyOverride.objects.exists()
    run()  # a real run afterwards still has the work to do
    assert Organization.objects.filter(code="BR").exists()


def test_other_organizations_are_not_touched(user_factory):
    other = Organization.objects.create(code="OTHER", name_en="Other")
    services.apply_br_defaults()
    assert not TerminologyOverride.objects.for_org(other).exists()
    assert not FeatureFlag.objects.filter(organization=other).exists()
    assert not SettingValue.objects.filter(organization=other).exists()


# ---- the keys of the module docs (acceptance: all exist in the registry with bn/en labels)
@pytest.mark.parametrize("key", settings_index.SETTING_KEYS)
def test_every_setting_key_is_registered_with_both_labels(key):
    definition = registry.definition(key)
    assert definition.name_en.strip() and definition.name_bn.strip()
    assert definition.module == "br"


def test_every_permission_code_is_registered_with_both_labels():
    from core.rbac import registry as permissions

    known = {d.code: d for _m, d in permissions.definitions()}
    for code in settings_index.PERMISSION_CODES:
        assert known[code].name_en.strip() and known[code].name_bn.strip(), code


def test_no_registry_problems():
    assert services.registry_problems() == []


def _section(text: str, title: str) -> str:
    return text.split(f"## {title}", 1)[-1].split("\n## ", 1)[0] if f"## {title}" in text else ""


def _first_column_keys(section: str) -> set[str]:
    return set(re.findall(r"^\| `(br\.[A-Za-z_.<>*]+)`", section, re.MULTILINE))


def _normalize(key: str) -> str:
    """The docs write `br.otp.login.enabled` and `br.enforce.incharge.<TXN>`; keys have at most three parts."""
    if key in ("br.enforce.incharge.<TXN>", "br.enforce.incharge_<txn>"):
        return "br.enforce.incharge_req_issue"
    head, _, tail = key.rpartition(".")
    return f"{head}_{tail}" if key.count(".") == 3 else key


def test_index_matches_the_module_docs():
    assert DOCS.is_dir(), "mount docs/ beside the backend (docker-compose.yml does)"
    doc_settings, doc_codes = set(), set()
    for path in DOCS.glob("br_*.md"):
        text = path.read_text(encoding="utf-8")
        doc_settings |= _first_column_keys(_section(text, "Settings (core settings registry)"))
        doc_codes |= _first_column_keys(_section(text, "Users and permissions"))
    assert doc_settings, "the docs tables were not found"
    wildcard = lambda k: k.endswith("*")  # noqa: E731  (br.audit.* etc.: made concrete by the owning prompt)
    missing_settings = {_normalize(k) for k in doc_settings} - set(settings_index.SETTING_KEYS)
    missing_codes = {k for k in doc_codes if not wildcard(k)} - set(settings_index.PERMISSION_CODES)
    assert not missing_settings, missing_settings
    registered = {d.key for d in registry.definitions() if d.module == "br"}
    assert registered == set(settings_index.SETTING_KEYS)
    undocumented = set(settings_index.SETTING_KEYS) - {_normalize(k) for k in doc_settings}
    undocumented -= {f"br.enforce.incharge_{t}" for t in settings_index.TXN_TYPES}  # one row for all of them
    assert not undocumented, undocumented
    assert not missing_codes, missing_codes


def test_the_keeper_and_the_incharge_may_read_the_item_list_but_not_manage_it():
    from apps.br_org.seeds import ROLE_TEMPLATES

    for post in ("SK", "SSAE"):
        codes = next(t.codes for t in ROLE_TEMPLATES if t.post == post)
        assert "br.items.view" in codes, post
        assert "br.items.manage" not in codes, post
