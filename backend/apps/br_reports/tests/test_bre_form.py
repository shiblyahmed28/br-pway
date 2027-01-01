"""14.3: the B.R.E/1730 as BR prints it (docs/mockup/theme.html, monthly return), and the proof that it adds up."""

from __future__ import annotations

import io
import re
import time
from datetime import date
from decimal import Decimal as D
from io import StringIO
from pathlib import Path
from types import SimpleNamespace
from typing import Any, cast

import pypdfium2
import pytest
from django.core.management import CommandError, call_command
from PIL import Image, ImageChops
from pypdf import PdfReader

from apps.br_items.services import POOLS
from apps.br_org.tests.found import found
from apps.br_reports import bre1730, bre_render, services_balance
from apps.br_reports.bre1730 import Entry, Return, Row, Section
from apps.br_reports.numwords import bn_digits
from apps.br_store.tests.test_direct_out import w  # noqa: F401  (fixture)

PICTURE = Path(__file__).parent / "data" / "bre-page.png"
SIZES = (39, 106, 17, 282, 82)  # BR's 526 item lines by category, as in the mockup


def row(n: int, receipts: int = 1, issues: int = 1, grade: str = "NEW") -> Row:
    return Row(
        key=(n, 0, 0), item_code=f"PW-{n}", item_name_bn="ইলাষ্টিক রেল ক্লিপ ৯০ পাঃ এ", unit="NOS", ft_in=False,
        grade=grade, grade_name_bn="নতুন", sanction=D(65), opening=D(100 + n),
        receipts=[Entry("RCV-1", "সিওএস", "সরাসরি", f"43{i:02d}", D(60), "ভাউচার") for i in range(receipts)],
        issues=[
            Entry("ISS-1", "হারুন মোল্লা", "অকেজো ফিটিংস বদল", f"54.01.0000.207.53.003.23.{i}", D(5)) for i in range(issues)
        ],
    )  # fmt: skip


def sample(sizes=(3, 0, 0, 0, 0), **more) -> Return:
    """A return that needs no database, the same every time."""
    division = SimpleNamespace(level=SimpleNamespace(code="DIV"), display_code="PEY", parent=None)
    above = SimpleNamespace(level=SimpleNamespace(code="SUB"), place_bn="রাজবাড়ী", parent=division)
    office = SimpleNamespace(
        key="SSAE/WAY-RB", name_bn="SSAE/WAY-রাজবাড়ী", level=SimpleNamespace(code="STORE"), parent=above
    )
    pools = [(code, name) for code, _en, name, *_ in POOLS]
    sections = [
        Section(*pool, rows=[row(n, issues=1 + n % 3) for n in range(size)])
        for pool, size in zip(pools, sizes, strict=True)
        if size
    ]
    return Return(cast(Any, office), date(2026, 11, 1), date(2026, 11, 30), sections, pools=pools, **more)


def texts(content: bytes) -> list[str]:
    return [page.extract_text() for page in PdfReader(io.BytesIO(content)).pages]


def test_the_page_looks_like_the_stored_picture(monkeypatch):
    """Emblem, heading, columns and joined letters, compared as a picture. After a wanted change of the layout: look at
    `/tmp/bre-page.png`, which a failing run writes, then store it."""
    monkeypatch.setattr(bre_render, "verification", lambda ret: "BRE1730-X")  # the real one hangs on the secret key
    content = bre_render.pdf(sample(memo_no="54.01.0000.207.53.003.23.9", checked_by="ক", submitted_by="খ"), "IMP")
    page = pypdfium2.PdfDocument(content)[0].render(scale=1.5).to_pil().convert("L")
    page.save("/tmp/bre-page.png")
    stored = Image.open(PICTURE).convert("L")
    assert page.size == stored.size
    changed = sum(ImageChops.difference(page, stored).point(lambda v: 255 if v > 96 else 0).histogram()[128:])
    assert changed < 200, f"{changed} points differ"


def test_five_categories_each_with_its_own_pages_and_numbers():
    pages = texts(bre_render.pdf(sample((40, 1, 0, 0, 30))))
    # Bangla words come back garbled from a PDF, the figures of "page 2 of 7" do not
    ends = [found(re.search(r"([০-৯]+)/([০-৯]+)$", p.strip())).groups() for p in pages]
    first = [i for i, (page, _of) in enumerate(ends) if page == "১"]
    count = [b - a for a, b in zip(first, [*first[1:], len(pages)], strict=True)]
    assert len(count) == 5 and count[0] > 1 and count[1:4] == [1, 1, 1] and count[4] > 1
    assert [bn_digits(n) for n in count] == [ends[i][1] for i in first]
    html = bre_render.html(sample((2, 2, 0, 0, 1)))
    assert [h.count("<td class=c>১</td>") for h in html] == [1, 1, 0, 0, 1]  # each starts at 1 again
    assert [bre_render.NOTHING in h for h in html] == [False, False, True, True, False]
    assert ["class=signs" in h for h in html] == [False, False, False, False, True]  # on the last page only
    assert all("B.R.E/1730" in p for p in (pages[0], pages[count[0]]))


def test_every_paper_of_an_item_has_its_line_and_the_sums_are_right():
    one = row(0, receipts=2, issues=3)
    one.issues[1].remark = "বিলম্বিত এন্ট্রি, ২৯ নভেম্বর ২০২৬"
    first, second, third = bre_render.lines(one, 7)
    assert first == [
        "৭", "ইলাষ্টিক রেল ক্লিপ ৯০ পাঃ এ", "নতুন", "৬৫", "১০০", "ভাউচার ৪৩০০, সিওএস", "৬০", "২২০",
        "চালান ৫৪.০১.০০০০.২০৭.৫৩.০০৩.২৩.০, হারুন মোল্লা", "অকেজো ফিটিংস বদল", "৫", "২০৫", "",
    ]  # fmt: skip
    assert second[:5] == [""] * 5 and second[6] == "৬০" and second[7] == "" and second[10] == "৫"
    assert second[12] == "বিলম্বিত এন্ট্রি, ২৯ নভেম্বর ২০২৬"
    assert third[5:7] == ["", ""] and third[10] == "৫" and third[12] == ""
    assert [bre_render.lines(row(1, grade=g), 1)[0][2] for g in ("NEW", "SH", "US")] == ["নতুন", "S/H", "U/S"]


def test_an_entry_without_voucher_or_name_says_what_it_is():
    bare = Entry("ADJ-3", "", "সমন্বয়", "", D(1))
    assert bre_render._source(bare, work=True) == "ADJ-৩, সমন্বয়"
    assert bre_render._source(bare, work=False) == "ADJ-৩"  # the work has a column of its own there


def test_the_signatures_are_keeper_ssae_and_the_officer_above():
    signed = bre_render.signatures(sample(checked_by="শাহানা", submitted_by="রফিকুল"))
    assert signed == [("স্টোর কিপার", "শাহানা"), ("SSAE/WAY-রাজবাড়ী", "রফিকুল"), ("AEN/SAEN রাজবাড়ী", "")]


@pytest.mark.timing
def test_a_store_with_all_526_items_prints_in_under_20_seconds():
    """All of BR's list with the movement of the mockup: a receipt for every fifth item, an issue for every fourth."""
    full = sample(SIZES)
    for section in full.sections:
        section.rows = [row(n, int(n % 5 == 0), int(n % 4 == 1)) for n in range(len(section.rows))]
    bre_render.pdf(sample((1, 0, 0, 0, 0)))  # the first PDF of a process also loads the library and the fonts
    took = 99.0
    for _try in range(2):  # the better of two: another project on the machine may slow one down
        started = time.perf_counter()
        content = bre_render.pdf(full)
        took = min(took, time.perf_counter() - started)
        assert content.startswith(b"%PDF")
        if took < 20:
            break
    assert sum(len(s.rows) for s in full.sections) == 526
    assert took < 20, f"{took:.1f} s"


# ---------------------------------------------------------------- it adds up
@pytest.mark.django_db
def test_a_store_with_many_items_does_not_ask_the_database_for_each(
    org, w, django_assert_max_num_queries  # noqa: F811
):
    from apps.br_items.tests.world import build_store

    for n in range(12):
        w.store.post("RECEIPT", w.store.line(5, "IMP", "NEW", item=build_store(org, name=f"Bolt {n}").item))
    today = services_balance.months_of(w.store.office)[-1]
    with django_assert_max_num_queries(30):
        ret = bre1730.build_return(w.store.office, *today)
    assert len(ret.sections[0].rows) == 13


@pytest.mark.django_db
def test_the_check_passes_and_names_a_figure_that_is_wrong(org, w, monkeypatch):  # noqa: F811
    w.store.issue(30)
    office = w.store.office
    out = StringIO()
    call_command("br_return_check", "--office", office.key, stdout=out)
    assert "1 store(s), 1 month(s)" in out.getvalue()
    real = bre1730.build_return

    def lost(*args):
        ret = real(*args)
        for r in (r for s in ret.sections for r in s.rows):
            r.issues.clear()  # an issue that never reached the return
        return ret

    monkeypatch.setattr(services_balance, "build_return", lost)
    wrong = services_balance.problems(office)
    assert len(wrong) == 2 and "closing 2000" in wrong[0] and "ledger 1970" in wrong[0] and "next opening" in wrong[1]
    with pytest.raises(CommandError, match="2 figure"):
        call_command("br_return_check", "--office", office.key, stderr=StringIO())


@pytest.mark.django_db
def test_the_check_refuses_an_unknown_store_or_month(org, w):  # noqa: F811
    with pytest.raises(CommandError, match="No such store"):
        call_command("br_return_check", "--office", "SSAE/WAY-NONE")
    with pytest.raises(CommandError, match="YYYY-MM"):
        call_command("br_return_check", "--month", "November")
    out = StringIO()
    call_command("br_return_check", "--office", w.store.office.key, "--month", "2020-01", stdout=out)
    assert "Returns verified" in out.getvalue()
