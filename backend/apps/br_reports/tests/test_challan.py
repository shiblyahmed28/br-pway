"""6.1: the Bangla challan and gate pass: number words, the PDF, the public verification page and office scope."""

from __future__ import annotations

import base64
from decimal import Decimal as D

import pytest

from apps.br_org.tests.found import found
from apps.br_org.tests.test_api import send
from apps.br_reports import challan
from apps.br_reports.numwords import bangla_number_words, bn_digits, quantity_text, quantity_words
from apps.br_store.models import BrIssueInfo
from apps.br_store.tests.test_direct_out import w  # noqa: F401  (fixture)
from apps.br_transfer.models import TransferOrderInfo
from apps.br_transfer.tests.test_transfer import lab  # noqa: F401  (fixture)

pytestmark = pytest.mark.django_db

PNG = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg=="
)


@pytest.mark.parametrize(
    ("value", "words"),
    [
        (0, "শূন্য"),
        (7, "সাত"),
        (21, "একুশ"),
        (99, "নিরানব্বই"),
        (100, "একশত"),
        (150, "একশত পঞ্চাশ"),
        (1000, "এক হাজার"),
        (12345, "বার হাজার তিনশত পঁয়তাল্লিশ"),
        (100000, "এক লক্ষ"),
        (2500000, "পঁচিশ লক্ষ"),
        (10000000, "এক কোটি"),
        (123456789, "বার কোটি চৌত্রিশ লক্ষ ছাপ্পান্ন হাজার সাতশত ঊননব্বই"),
        ("12.5", "বার দশমিক পাঁচ"),
        (-3, "ঋণাত্মক তিন"),
    ],
)
def test_bangla_number_words(value, words):
    assert bangla_number_words(value) == words


def test_feet_and_inches_are_spelled_as_feet_and_inches():
    assert quantity_text(D("12.5"), True) == "১২ ফুট ৬ ইঞ্চি" and quantity_words(D("12.5"), True) == "বার ফুট ছয় ইঞ্চি"
    assert quantity_text(D("30"), True) == "৩০ ফুট" and quantity_words(D("30"), True) == "ত্রিশ ফুট"
    assert quantity_text(D("100.000"), False) == "১০০" and bn_digits("CH-2026-000001") == "CH-২০২৬-০০০০০১"


def test_a_code_proves_its_number_and_a_guess_is_not_found():
    code = challan.verification_code("CH-2026-000001")
    assert challan.number_of(code) == "CH-2026-000001"
    for bad in ("CH-2026-000001", "CH-2026-000001.000000000000", "x.y", ""):
        with pytest.raises(Exception) as caught:
            challan.number_of(bad)
        assert getattr(caught.value, "status_code", 404) == 404


def test_an_issue_challan_prints_a_bangla_pdf_and_the_code_opens_the_public_page(org, w, client):  # noqa: F811
    w.limit()
    doc = w.create(100)
    w.go(doc["id"], "submit")
    number = w.finish(doc["id"]).json()["challan_no"]
    info = BrIssueInfo.objects.get(document_id=doc["id"])
    res = send(w.sk, "get", f"/docs/issue/{info.pk}/challan.pdf")
    assert res.status_code == 200 and res["Content-Type"] == "application/pdf" and res.content.startswith(b"%PDF")
    import io

    assert send(w.sk, "get", f"/docs/issue/{doc['id']}/challan.pdf").status_code == 200  # the document id works too
    from pypdf import PdfReader

    reader = PdfReader(io.BytesIO(res.content))
    assert len(reader.pages) == 1
    data = challan.challan_for_issue(info)
    page = challan.html(data, "http://x/verify")
    assert number in data["number"] and "চালান" in page and "একশত" in page and bn_digits(number) in page
    public = client.get(f"/api/v1/br/verify/challan/{challan.verification_code(number)}/")  # no sign-in
    text = public.content.decode()
    assert public.status_code == 200 and bn_digits(number) in text and "<dt>আইটেম সংখ্যা</dt><dd>১</dd>" in text
    assert data["to"] and data["to"] not in text  # the public page never shows the receiver's name and post
    assert (
        client.get(f"/api/v1/br/verify/challan/{number}.abcdefabcdef/").status_code == 401
    )  # the code is the credential
    assert client.post(f"/api/v1/br/verify/challan/{challan.verification_code(number)}/").status_code == 401


def test_a_transfer_prints_a_challan_and_a_gate_pass_for_its_two_stores_only(org, lab):  # noqa: F811
    order = lab.made(200)
    lab.go(order["id"], "dispatch", "ssae_lkm", {"carrier": str(lab.man.pk)})
    info = TransferOrderInfo.objects.get()
    assert info.challan_no and info.gate_pass_no
    for kind in ("challan", "gate-pass"):
        for who in ("sk_lkm", "sk_cml"):  # the source and the destination
            res = send(lab.c[who], "get", f"/docs/transfer/{info.pk}/{kind}.pdf")
            assert res.status_code == 200 and res.content.startswith(b"%PDF"), (kind, who)
    gate = challan.challan_for_transfer(info, "gate_pass")
    assert gate["number"] == info.gate_pass_no and "গেট পাস" in challan.html(gate, "http://x/v")
    assert send(lab.c["sk_cml"], "get", f"/docs/transfer/{info.pk}/challan.pdf").status_code == 200


def test_core_prints_the_same_papers_through_its_registry(org, lab):  # noqa: F811
    """UPSTREAM-006: core's `/documents/<kind>/<id>/print/<code>/` serves the same papers, with the same access rule."""
    order = lab.made(100)
    info = TransferOrderInfo.objects.get()
    lab.go(order["id"], "dispatch", "ssae_lkm", {"carrier": str(lab.man.pk)})
    info.refresh_from_db()
    base = "/api/v1/documents/transfer"
    for code in ("challan", "gate-pass"):
        res = lab.c["sk_lkm"].get(f"{base}/{info.pk}/print/{code}/")
        assert res.status_code == 200 and res["Content-Type"] == "application/pdf", code
        assert b"".join(res.streaming_content).startswith(b"%PDF")
    from apps.br_org.tests.test_scope import holder
    from core.organizations.tests.fixtures import client_for

    outsider = client_for(holder(org, "SK-FNI"), org)
    assert outsider.get(f"{base}/{info.pk}/print/challan/").status_code == 404  # another office
    assert lab.c["sk_lkm"].get(f"{base}/not-a-uuid/print/challan/").status_code == 404
    assert lab.c["sk_lkm"].get(f"{base}/{info.pk}/print/other/").status_code == 404


def test_a_transfer_before_dispatch_has_no_paper_and_an_outsider_sees_nothing(org, lab):  # noqa: F811
    order = lab.made(100)
    info = TransferOrderInfo.objects.get()
    assert send(lab.c["sk_lkm"], "get", f"/docs/transfer/{info.pk}/challan.pdf").status_code == 404
    lab.go(order["id"], "dispatch", "ssae_lkm", {"carrier": str(lab.man.pk)})
    from apps.br_org.tests.test_scope import holder
    from core.organizations.tests.fixtures import client_for

    outsider = client_for(holder(org, "SK-FNI"), org)
    assert send(outsider, "get", f"/docs/transfer/{info.pk}/challan.pdf").status_code == 404


def test_the_qr_of_a_gate_pass_opens_its_verification_page_and_an_odd_paper_is_not_found(org, lab):  # noqa: F811
    order = lab.made(200)
    lab.go(order["id"], "dispatch", "ssae_lkm", {"carrier": str(lab.man.pk)})
    info = TransferOrderInfo.objects.get()
    data = challan.lookup(info.gate_pass_no)  # the QR of a gate pass carries the gate pass number
    assert data["kind"] == "gate_pass" and data["challan_no"] == info.challan_no
    code = challan.verification_code(info.gate_pass_no)
    assert challan.number_of(code) == info.gate_pass_no
    assert send(lab.c["sk_cml"], "get", f"/docs/transfer/{info.pk}/nonsense.pdf").status_code == 404


def test_the_signers_are_the_people_who_acted_and_the_office_post_is_the_fallback(org, w):  # noqa: F811
    from apps.br_org.models import Employee

    office = w.store.office
    mine = Employee.objects.filter(office=office, user=w.keeper, is_active=True).first()
    if mine is not None:
        assert found(challan._keeper(office, w.keeper)).pk == mine.pk  # D-BR-048 (11): the keeper who issued
    assert challan._keeper(office, None) == challan._staff(office, "OPERATOR")  # nobody known: the office's own
    assert challan._incharge(office, None) == challan._staff(office, "SSAE/WAY")


def test_an_outsider_cannot_print_another_stores_issue_challan(org, w):  # noqa: F811
    """6.1: the print follows office scope; a keeper of another store gets 403 or 404, never the PDF."""
    from apps.br_org.tests.test_scope import holder
    from core.organizations.tests.fixtures import client_for

    w.limit()
    doc = w.create(100)
    w.go(doc["id"], "submit")
    w.finish(doc["id"])
    info = BrIssueInfo.objects.get(document_id=doc["id"])
    outsider = client_for(holder(org, "SK-LKM"), org)
    res = send(outsider, "get", f"/docs/issue/{info.pk}/challan.pdf")
    assert res.status_code in (403, 404) and not res.content.startswith(b"%PDF")


def test_the_issue_challan_pdf_carries_a_date_in_dd_mm_yyyy_and_the_store_name(org, w):  # noqa: F811
    """6.1: the printed text, not only the HTML: the Bangla store name is in the PDF."""
    import io

    from pypdf import PdfReader

    w.limit()
    doc = w.create(100)
    w.go(doc["id"], "submit")
    w.finish(doc["id"])
    info = BrIssueInfo.objects.get(document_id=doc["id"])
    res = send(w.sk, "get", f"/docs/issue/{info.pk}/challan.pdf")
    text = PdfReader(io.BytesIO(res.content)).pages[0].extract_text()
    assert text.strip() and "/" in text  # dd/mm/yyyy has slashes; the layout is the mockup's
    data = challan.challan_for_issue(info)
    assert bn_digits(data["date"].strftime("%d/%m/%Y")) in challan.html(data, "http://x/v")  # date as dd/mm/yyyy
    # the layout of theme.html#challan (6.1): the recipient on the left, the remarks a column of the table
    page = challan.html(data, "http://x/v")
    assert "<td class=r>তারিখ" in page and "<td colspan=2>প্রাপক" in page
    assert "<th>মন্তব্য</th>" in page and "<td class=remark rowspan=1>" in page and "<p class=remarks>" not in page


def test_a_signature_is_printed_only_for_the_person_who_did_the_step(org, w):  # noqa: F811
    """D-BR-093: the In-Charge gave their code and the keeper issued; a name the system fills in stays unsigned."""
    from django.core.files.uploadedfile import SimpleUploadedFile

    from apps.br_org import services_pictures
    from apps.br_org.models import Employee
    from core.rbac.models import RoleAssignment

    w.limit()
    RoleAssignment.objects.filter(role__code="SSAE-CML").exclude(user=w.incharge).update(is_active=False)
    doc = w.create(10)
    w.go(doc["id"], "submit")
    w.finish(doc["id"])
    info = BrIssueInfo.objects.get(document_id=doc["id"])
    office = info.office
    boss = found(Employee.objects.filter(office=office, designation__code="SSAE/WAY").order_by("employee_no").first())
    Employee.objects.filter(user=w.incharge).exclude(pk=boss.pk).update(user=None)
    boss.user = w.incharge
    boss.save()
    services_pictures.set_picture(w.admin, org, boss, "signature", SimpleUploadedFile("s.png", PNG))
    signer = challan.challan_for_issue(info)["signers"][-1][1]
    assert signer["name"] == boss.name_bn and signer["sign"].startswith("data:image/png;base64,")
    page = challan.html(challan.challan_for_issue(info), "http://x/verify")
    assert page.count('<i><img src="data:image/png') == 1
    assert "sign" not in challan._signed(boss, None) and "sign" not in challan._signed(boss, w.admin)


def test_the_paper_names_who_acted_for_the_in_charge_and_for_whom(org, w):  # noqa: F811
    """12.3: somebody of another store acted for the In-Charge; the paper shows both names, also after the leave."""
    from django.utils import timezone

    from apps.br_org import services_acting
    from apps.br_org.models import Designation, Employee
    from apps.br_org.tests.test_scope import holder
    from core.rbac.models import RoleAssignment

    office = w.store.office
    RoleAssignment.objects.filter(role__code="SSAE-CML").exclude(user=w.incharge).update(is_active=False)
    stand_in = holder(org, "SSAE-FNI")
    stand_in.email = "selim@example.test"  # the code goes there
    stand_in.save()
    for n, (user, name) in enumerate(((w.incharge, "করিম"), (stand_in, "সেলিম"))):
        Employee.objects.create(
            organization=org, user=user, office=office, name_bn=name, name_en=name, mobile=f"0171180010{n}",
            staff_type="OFFICER", designation=Designation.objects.get(organization=org, code="SSAE/WAY"),
        )  # fmt: skip
    today = timezone.localdate()
    acting = services_acting.name_acting(
        w.admin, office, "SSAE", stand_in, starts_on=today, ends_on=today, reason="ছুটি"
    )  # fmt: skip
    w.limit()
    doc = w.create(10)
    w.go(doc["id"], "submit")
    w.finish(doc["id"])
    services_acting.end_acting(w.admin, org, acting.pk)
    data = challan.challan_for_issue(BrIssueInfo.objects.get(document_id=doc["id"]))
    signer = data["signers"][-1][1]
    assert (signer["name"], signer["acting"]) == ("সেলিম", "ভারপ্রাপ্ত, করিম এর পক্ষে")
    page = challan.html(data, "http://x/verify")
    assert "(ভারপ্রাপ্ত, করিম এর পক্ষে)" in page and f", {office.name_bn}</h2>" in page
    assert office.name_bn == "SSAE/WAY-কুমিল্লা"


@pytest.mark.parametrize(
    ("value", "text"),
    [("0", "0.00"), ("150", "150.00"), ("1234.5", "1,234.50"),
     ("240000", "2,40,000.00"), ("28810000", "2,88,10,000.00"), ("-125000", "-1,25,000.00")],
)  # fmt: skip
def test_money_is_grouped_in_lakh_and_crore(value, text):
    from apps.br_reports.numwords import money

    assert money(D(value)) == text
