"""14.2: the challan and gate pass as BR prints them, the original and its copies, and the public check."""

from __future__ import annotations

import io
import re
from datetime import UTC, date, datetime
from decimal import Decimal as D
from pathlib import Path
from types import SimpleNamespace

import pypdfium2
import pytest
from PIL import Image, ImageChops
from pypdf import PdfReader

from apps.br_items import selectors as item_selectors
from apps.br_org.tests.test_api import send
from apps.br_org.tests.test_scope import holder
from apps.br_reports import challan, public_page, services_papers
from apps.br_reports.models import PaperPrint
from apps.br_reports.numwords import _UNDER_100, bangla_number_words, quantity_text, quantity_words
from apps.br_store.models import BrIssueInfo, MemoEntry
from apps.br_store.tests.test_direct_out import w  # noqa: F401  (fixture)
from apps.br_transfer.models import TransferOrderInfo
from apps.br_transfer.tests.test_transfer import lab  # noqa: F401  (fixture)
from apps.inventory.services import posting
from apps.masterdata.models import UOM
from core.common.exceptions import NotFoundError
from core.organizations.tests.fixtures import client_for
from core.settings_registry import services as settings_services

PICTURE = Path(__file__).parent / "data" / "challan-page.png"
NAMES = ("ইলাষ্টিক রেল ক্লিপ ৯০ পাঃ এ", "ক্রসিং বোল্টস ৯০ পাঃ এ (১১”×১”)", "ষ্টিল কি ৯০ পাঃ এ")


def sample(lines: list[dict[str, str]] | None = None, **more) -> dict:
    """A paper that needs no database, the same every time."""
    lines = lines or [
        {"name": n, "grade": "নতুন", "qty": quantity_text(D(q), False), "words": quantity_words(D(q), False),
         "unit": "টি"}
        for n, q in zip(NAMES, (150, 1235, 48), strict=True)
    ]  # fmt: skip
    nobody = {"name": "", "post": ""}
    return {
        "kind": "challan", "paper": ("direct_out", None), "cancelled": False, "number": "54.01.0000.207.53.003.23.1",
        "date": date(2026, 12, 28), "office": SimpleNamespace(place_bn="রাজবাড়ী"), "to": "হারুন মোল্লা, মেট",
        "lines": lines, "remarks": "লাইন মেরামত, কিমি ২৯৯ হতে ৩০০",
        "signers": [
            ("গ্রহণকারী", {"name": "হারুন মোল্লা", "post": "মেট"}), ("প্রতিনিধির স্বাক্ষর", nobody),
            ("সরবরাহকারী", nobody),
        ],
        **more,
    }  # fmt: skip


def texts(content: bytes) -> list[str]:
    return [page.extract_text() for page in PdfReader(io.BytesIO(content)).pages]


# ---------------------------------------------------------------- the paper
def test_the_page_looks_like_the_stored_picture():
    """Joined Bangla letters come out right only when the text is shaped, so the page is compared as a picture. After a
    wanted change of the layout: look at `/tmp/challan-page.png`, which a failing run writes, then store it."""
    page = pypdfium2.PdfDocument(challan.pdf(sample()))[0].render(scale=1.5).to_pil().convert("L")
    page.save("/tmp/challan-page.png")
    stored = Image.open(PICTURE).convert("L")
    assert page.size == stored.size
    changed = sum(ImageChops.difference(page, stored).point(lambda v: 255 if v > 96 else 0).histogram()[128:])
    assert changed < 200, f"{changed} points differ"  # one other letter is about as much


@pytest.mark.parametrize("count", [1, 12, 40])
def test_no_row_is_cut_and_the_heading_comes_back_on_every_page(count):
    words = " part of a long name of an item that needs more than one line on the paper"
    lines = [
        {"name": f"BEGIN{n:02d}{words * (n % 4)} END{n:02d}", "grade": "NEW", "qty": "1", "words": "one", "unit": "nos"}
        for n in range(1, count + 1)
    ]
    pages = texts(challan.pdf(sample(lines, remarks="REMARKS " * 30)))
    assert len(pages) == 1 if count == 1 else len(pages) > 1
    for n in range(1, count + 1):
        where = [i for i, text in enumerate(pages) if f"BEGIN{n:02d}" in text]
        assert where == [i for i, text in enumerate(pages) if f"END{n:02d}" in text] and len(where) == 1, n
    # the file gives Bangla letters in the order they are drawn, so the heading is compared with that of page one
    headings = {text.split("BEGIN")[0].splitlines()[-2] for text in pages}
    assert len(headings) == 1 and "নতুন" not in headings, headings


def test_a_copy_and_a_cancelled_paper_say_so_on_every_page():
    at = datetime(2026, 12, 31, 18, 5, tzinfo=UTC)  # five past midnight in Dhaka
    page = challan.html(sample(cancelled=True), "", at)
    assert "অনুলিপি, ছাপা ০১/০১/২০২৭ ০০:০৫" in page and page.count(challan.CANCELLED_BN) == 2
    plain = challan.html(sample())
    assert "অনুলিপি" not in plain and challan.CANCELLED_BN not in plain


# ---------------------------------------------------------------- words
VALUE = {word: n for n, word in enumerate(_UNDER_100)}


def read(words: str) -> int:
    """The other way round: what a person reads in the words."""
    total = part = 0
    for word in words.split():
        if word == "হাজার":
            total, part = total + part * 1000, 0
        elif word.endswith("শত"):
            part += VALUE[word.removesuffix("শত")] * 100
        else:
            part += VALUE[word]
    return total + part


def test_every_number_up_to_99999_reads_back_as_itself():
    assert len(VALUE) == 100
    assert all(read(bangla_number_words(n)) == n for n in range(100_000))


def test_every_length_reads_back_as_feet_and_inches():
    for inches in (*range(0, 12 * 200), *range(12 * 99_990, 12 * 100_000)):
        words = quantity_words((D(inches) / 12).quantize(D("0.001")), True)
        feet, _, rest = words.partition(" ফুট")
        left = rest.strip().removesuffix(" ইঞ্চি")
        assert read(feet) * 12 + (read(left) if left else 0) == inches, words


# ---------------------------------------------------------------- original, copy, QR code
def out(w, qty=100, **kw):  # noqa: F811
    w.limit()
    doc = w.create(qty, **kw)
    w.go(doc["id"], "submit")
    w.finish(doc["id"])
    return BrIssueInfo.objects.get(document_id=doc["id"])


@pytest.fixture
def seen(monkeypatch):
    """What was given to the printer: the address in the QR code and the time of a copy."""
    calls: list[tuple[str, datetime | None]] = []

    def pdf(data, url="", at=None):
        calls.append((url, at))
        return b"%PDF"

    monkeypatch.setattr(challan, "pdf", pdf)
    return calls


@pytest.mark.django_db
def test_the_first_print_of_the_store_is_the_original_and_all_others_are_copies(org, w, seen):  # noqa: F811
    info = out(w)
    path = f"/docs/issue/{info.pk}/challan.pdf"
    assert send(client_for(holder(org, "ADG-INFRA-HQ"), org), "get", path).status_code == 200  # looks at it first
    assert send(w.sk, "get", path).status_code == 200
    assert send(w.sk, "get", path).status_code == 200
    assert [at is not None for _, at in seen] == [True, False, True]
    assert len({url for url, _ in seen}) == 1  # the same code on every one
    row = PaperPrint.objects.get()
    assert (row.original_by, row.copies) == (w.keeper, 2) and row.original_at is not None
    assert len(row.key) >= 20 and str(info.pk) not in seen[0][0] and info.challan_no not in seen[0][0]


@pytest.mark.django_db
def test_nothing_is_printed_before_there_is_a_number(org, w):  # noqa: F811
    with pytest.raises(NotFoundError):
        services_papers.printed(w.keeper, org, sample(number=""), "http://x")
    assert not PaperPrint.objects.exists()


@pytest.mark.django_db
@pytest.mark.setting("br.challan.qr")
def test_a_challan_prints_with_and_without_the_qr_code(org, w, seen):  # noqa: F811
    info = out(w)
    for on in (True, False):
        settings_services.set_value(None, "br.challan.qr", on, organization=org)
        assert send(w.sk, "get", f"/docs/issue/{info.pk}/challan.pdf").status_code == 200
    assert PaperPrint.objects.get().key in seen[0][0] and seen[1][0] == ""
    data = challan.challan_for_issue(info)
    assert "class=qr" in challan.html(data, "http://x/k") and "class=qr" not in challan.html(data)


@pytest.mark.django_db
def test_the_public_page_shows_no_name_and_no_quantity(org, w, client):  # noqa: F811
    info = out(w, 137)
    services_papers.printed(w.keeper, org, challan.challan_for_issue(info), "http://x")
    url = f"/api/v1/br/verify/challan/{PaperPrint.objects.get().key}/"
    bangla, english = client.get(url), client.get(f"{url}?lang=en")
    assert bangla.status_code == 200 and bangla["Cache-Control"] == "no-store"
    text = bangla.content.decode().split("<main>")[1]
    assert re.findall("<dt>(.*?)</dt>", text) == ["নং", "তারিখ", "স্টোর", "মালের সারি", "অবস্থা"]
    assert "আসল চালান" in text and challan.bn_digits(info.challan_no) in text and "<dd>১</dd><dt>অবস্থা" in text
    other = english.content.decode().split("<main>")[1]
    assert "Genuine challan" in other and info.challan_no in other and "Valid" in other
    data = challan.challan_for_issue(info)
    hidden = [data["to"], w.man.name_bn, w.man.name_en, data["lines"][0]["name"], "১৩৭", "137", data["remarks"]]
    hidden += [p["name"] for _, p in data["signers"] if p["name"]]
    assert not [x for x in hidden if x and (x in text or x in other)]


@pytest.mark.django_db
def test_a_guessed_key_is_not_found(org, w, client):  # noqa: F811
    info = out(w)
    services_papers.printed(w.keeper, org, challan.challan_for_issue(info), "http://x")
    key = PaperPrint.objects.get().key
    for bad in (key[:-1], f"{key}x", key.swapcase(), str(info.pk), str(info.document_id), info.challan_no, "x"):
        res = client.get(f"/api/v1/br/verify/challan/{bad}/")
        assert res.status_code == 404 and "কাগজটি পাওয়া যায়নি" in res.content.decode(), bad
    assert "Paper not found" in client.get("/api/v1/br/verify/challan/x/?lang=en").content.decode()
    assert public_page.unknown("xx") == public_page.unknown("bn")


@pytest.mark.django_db
def test_a_reversed_stock_out_prints_and_answers_as_cancelled(org, w, client):  # noqa: F811
    info = out(w)
    services_papers.printed(w.keeper, org, challan.challan_for_issue(info), "http://x")
    posting.reverse_transaction(info.document.transaction, w.admin, "wrong store")
    info = BrIssueInfo.objects.get(pk=info.pk)
    data = challan.challan_for_issue(info)
    assert data["cancelled"] and "class=void" in challan.html(data)
    text = client.get(f"/api/v1/br/verify/challan/{PaperPrint.objects.get().key}/").content.decode()
    assert "কাগজটি বাতিল হয়েছে" in text and "class='bad'" in text


@pytest.mark.django_db
def test_the_challan_for_office_use_names_its_receiver(org, w):  # noqa: F811
    """BUG-225: the line was empty; the memo register said it."""
    info = out(w, 10, kind="OFFICE_USE")
    assert challan.challan_for_issue(info)["to"] == "অফিসের কাজ" == MemoEntry.objects.get().receiver_bn


# ---------------------------------------------------------------- transfer
@pytest.mark.django_db
def test_the_gate_pass_has_the_number_of_the_challan_and_its_own_key(org, lab, client):  # noqa: F811
    order = lab.made(200)
    lab.leave(order["id"], "ssae_lkm")
    info = TransferOrderInfo.objects.get()
    assert info.gate_pass_no == info.challan_no
    for kind in ("challan", "gate-pass"):
        for who in ("sk_cml", "sk_lkm"):  # the receiving store never takes the original
            assert send(lab.c[who], "get", f"/docs/transfer/{info.pk}/{kind}.pdf").status_code == 200
    rows = {x.kind: x for x in PaperPrint.objects.all()}
    assert set(rows) == {"challan", "gate_pass"} and len({x.key for x in rows.values()}) == 2
    assert all(x.original_by == lab.sk_lkm and x.copies == 1 for x in rows.values())
    page = client.get(f"/api/v1/br/verify/challan/{rows['gate_pass'].key}/").content.decode()
    assert "আসল গেট পাস" in page and info.destination.name_bn not in page
    assert MemoEntry.objects.filter(paper_id=info.pk).count() == 2  # the order and the challan


@pytest.mark.django_db
def test_a_store_may_give_its_gate_passes_a_number_of_their_own(org, lab):  # noqa: F811
    from apps.br_store import services_memo

    names = ("ministry", "department", "area", "office", "subject", "serial", "year")
    parts = dict(zip(names, ["54", "01", "0000", "998", "53", "009", "23"], strict=True))
    services_memo.save_number(
        lab.aen, org, lab.lkm.office,
        {"kind": "GATE_PASS", "digits": 18, "parts": parts, "valid_from": services_memo.today(), "reason": "own"},
    )  # fmt: skip
    lab.leave(lab.made(10)["id"], "ssae_lkm")
    info = TransferOrderInfo.objects.get()
    assert info.gate_pass_no == "54.01.0000.998.53.009.23.1" != info.challan_no
    assert f"চালান নং- {challan.bn_digits(info.challan_no)}" in challan.html(
        challan.challan_for_transfer(info, "gate_pass")
    )


# ---------------------------------------------------------------- units
@pytest.mark.django_db
def test_no_unit_on_a_paper_holds_an_english_letter(org):
    for unit in UOM.objects.filter(organization=org):
        assert not re.search("[A-Za-z]", item_selectors.unit_bn(unit)), unit.code
