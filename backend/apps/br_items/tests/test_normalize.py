"""3.2: the normaliser, on real rows of docs/data/items-526-raw.tsv. No database."""

from __future__ import annotations

import pytest

from apps.br_items.cleanup import normalize as n

# (raw name from the file, the normal form). Real rows, including the broken ones.
REAL_ROWS = [
    ("ফিস প্লেট ৭৫ পাঃ -এ", "ফিস প্লেট ৭৫ পাঃ এ"),
    ("ফিস প্লেট ৭৫ পাঃ - আর", "ফিস প্লেট ৭৫ পাঃ আর"),
    ("ফিস প্লেট  ৬০ পাঃ - আর", "ফিস প্লেট ৬০ পাঃ আর"),
    ("ফিসপ্লেট ৭৫ পাঃ এ", "ফিস প্লেট ৭৫ পাঃ এ"),
    ("রেল ৭৫ পাঃ -আর", "রেল ৭৫ পাঃ আর"),
    ("রেল ৯০ পাঃ -এ", "রেল ৯০ পাঃ এ"),
    ("কমঃ পাঃ ফসি প্লটে ( ৭৫ পাঃ এ এবং ৬০ আর)", "কমঃ পাঃ ফিস প্লেট (৭৫ পাঃ এ এবং ৬০ আর)"),
    ("কমঃ পাঃ ফসি প্লটে (৭৫ পাঃ আর এবং ৬০ আর)", "কমঃ পাঃ ফিস প্লেট (৭৫ পাঃ আর এবং ৬০ আর)"),
    ("ইলাষ্টিক রেল ক্লিপ এমজি", "ইলাস্টিক রেল ক্লিপ এমজি"),
    ("ইলাষ্টিক স্পাইকস এমজি", "ইলাস্টিক স্পাইকস এমজি"),
    ("ইলাস্টিক রেল ক্লিপ", "ইলাস্টিক রেল ক্লিপ"),
    ("ডগস্পাইকস এমজি", "ডগ স্পাইকস এমজি"),
    ("পিসি স্লীপার এমজি", "পিসি স্লিপার এমজি"),
    ("স্প্রীং টাম্বলার ৭৫পাঃ এ", "স্প্রিং টাম্বলার ৭৫ পাঃ এ"),
    ("রেল ৭৫ পাঃ এ কাটপিছ", "রেল ৭৫ পাঃ এ কাট পিছ"),
    ("পয়েন্টস এন্ড ক্রসিং ৭৫ পাঃ এ ( ১:১২)", "পয়েন্টস এন্ড ক্রসিং ৭৫ পাঃ এ (১:১২)"),
    ("পয়েন্টস এন্ড ক্রসিং ৭৫ পাঃ এ( ১:৮ ১/২)", "পয়েন্টস এন্ড ক্রসিং ৭৫ পাঃ এ (১:৮ ১/২)"),
    ("পয়েন্টস এন্ড ক্রসিং ৬০ পাঃ আর ( ১:৮১/২)", "পয়েন্টস এন্ড ক্রসিং ৬০ পাঃ আর (১:৮ ১/২)"),
    ("জি আই পাইপ ৬”ডায়া", "জি আই পাইপ ৬” ডায়া"),
    ("স্ট্রেছারবার ৯০ পাঃ এ ( ফলোইং)", "স্ট্রেছারবার ৯০ পাঃ এ (ফলোইং)"),
    ("টাং রেল ৭৫ পাঃ এ (L/H)", "টাং রেল ৭৫ পাঃ এ (L/H)"),
    ("ফিস বোল্টস ৭৫ পাঃ আর (S/H)", "ফিস বোল্টস ৭৫ পাঃ আর"),
    ("পিসি স্লীপার", "পিসি স্লিপার"),
]


@pytest.mark.parametrize(("raw", "expected"), REAL_ROWS)
def test_real_rows_reach_one_normal_form(raw, expected):
    assert n.normalize_name(raw).name == expected


def test_a_name_is_nfc_and_has_single_spaces():
    decomposed = "ক্ষ".replace("ক্ষ", "ক\u09cdষ")  # a conjunct as separate characters
    assert n.normalize_name(f"রেল  {decomposed}\u00a0বড়").name == "রেল ক্ষ বড়"


def test_the_same_item_written_three_ways_is_one_item():
    forms = ["ফিস প্লেট ৭৫ পাঃ -এ", "ফিস প্লেট ৭৫ পাঃ - এ", "ফিসপ্লেট  ৭৫ পাঃ এ"]
    assert len({n.normalize_name(f).name for f in forms}) == 1


def test_a_condition_inside_the_name_moves_out_of_it():
    result = n.normalize_name("ফিস বোল্টস ৭৫ পাঃ আর (S/H)")
    assert (result.name, result.condition) == ("ফিস বোল্টস ৭৫ পাঃ আর", "SH")
    assert n.normalize_name("কেরোসিন তেল (u/s)").condition == "US"
    assert n.normalize_name("টাং রেল ৭৫ পাঃ এ (L/H)").condition is None  # L/H is the hand, not a condition


def test_a_doubled_name_is_halved():
    assert n.normalize_name("ডগ স্পাইকস ডগ স্পাইকস").name == "ডগ স্পাইকস"
    assert n.normalize_name("রেল রেল ৭৫").name == "রেল রেল ৭৫"  # not a doubling


def test_notes_say_what_was_changed():
    assert "spelling" in n.normalize_name("ইলাষ্টিক স্পাইকস").notes
    assert n.normalize_name("ইলাস্টিক স্পাইকস").notes == []


# ---------------------------------------------------------------- pool and grade
@pytest.mark.parametrize(
    ("category", "pool"),
    [
        ("ইমপ্রেস স্টক", "IMP"),
        ("এস এ রির্টান ষ্টক", "SAR"),
        ("কনজিউমেবল ষ্টক", "CON"),
        ("পেটি ষ্টক", "PET"),
        ("রিলিফ ট্রেন ষ্টক", "RLF"),
        ("অন্য কিছু", None),
    ],
)
def test_category_to_pool(category, pool):
    assert n.map_pool(category) == pool


@pytest.mark.parametrize(
    ("condition", "result"),
    [
        ("(New)", ("NEW", False)),
        ("(S/H)", ("SH", False)),
        ("(U/S)", ("US", False)),
        ("[NULL]", ("NEW", True)),
        ("", ("NEW", True)),
    ],
)
def test_condition_to_grade(condition, result):
    assert n.map_grade(condition) == result


# ---------------------------------------------------------------- attributes
@pytest.mark.parametrize(
    ("name", "gauge"),
    [
        ("ডগ স্পাইকস এমজি", "MG"),
        ("স্টিল কি বিজি", "BG"),
        ("পয়েন্টস এন্ড ক্রসিং ৯০ পাঃ এ ১:৮ ১/২ ডিজি-এমজি R.H(D/V)", "DG"),
        ("ফগ সিগন্যাল", "NA"),
        ("Sleeper MG", "MG"),
    ],
)
def test_gauge(name, gauge):
    assert n.extract_gauge(name) == gauge


@pytest.mark.parametrize(
    ("name", "section"),
    [
        ("ফিস প্লেট ৭৫ পাঃ এ", "75A"),
        ("ফিস বোল্টস ৬০ পাঃ আর", "60R"),
        ("রেল ৯০ পাঃ এ", "90A"),
        ("রেল ৫০ পাঃ", "50"),
        ("রেল ৭৫ পাঃ ISR", "ISR"),
        ("রেল ৬০ পাঃ BS", "BS"),
        ("বিয়ারিং প্লেট ৬০/আর", "60R"),
        ("কমঃ পাঃ ফিস প্লেট (৭৫ পাঃ এ এবং ৬০ আর)", ""),  # two sections: the reviewer chooses
        ("ফগ সিগন্যাল", ""),
    ],
)
def test_rail_section(name, section):
    assert n.extract_rail_section(name) == section


@pytest.mark.parametrize(
    ("name", "unit"),
    [
        ("রেল ৭৫ পাঃ এ", "FT"),
        ('রেল ৬০ পাঃ আর ৩৯ʹ-০"', "FT"),
        ("রেল ৭৫ পাঃ এ কাট পিছ", "NOS"),
        ("কেরোসিন তেল", "LITRE"),
        ("টুল সেট", "SET"),
        ("ফগ সিগন্যাল", "NOS"),
        ("টাং রেল ৭৫ পাঃ এ", "NOS"),
    ],
)
def test_unit_guess(name, unit):
    assert n.guess_unit(name) == unit


def test_item_group_guess():
    assert n.guess_group("ফিস প্লেট ৭৫ পাঃ এ")[0] == "FISH"
    assert n.guess_group("পিসি স্লিপার এমজি")[0] == "SLPR"
    assert n.guess_group("ফগ সিগন্যাল")[0] == "MISC"


def test_two_groups_of_the_same_name_are_named_too():
    assert n.similar_names(["রেল ৯০ পাঃ এ", "রেল ৯০ পাঃ এ"]) == {"রেল ৯০ পাঃ এ": ["রেল ৯০ পাঃ এ"]}


def test_similar_names_finds_spellings_and_keeps_different_items_apart():
    """BR's list has pairs no rule can see (a letter more or less); the reviewer gets a hint (D-BR-104)."""
    found = n.similar_names(
        ["স্লাইড চেয়ার ৭৫ পাঃ এ", "স্লইড চেয়ার ৭৫ পাঃ এ", "স্লাইড চেয়ার ৯০ পাঃ এ", "স্লাইড চেয়ার ৭৫ পাঃ আর",
         "সি / আই চেক ব্লক ৯০ পাঃ এ", "সিআই চেক ব্লক ৯০ পাঃ এ", "ডগ স্পাইকস বিজি", "ডগ স্পাইকস ডিজি"]
    )  # fmt: skip
    assert found == {
        "স্লাইড চেয়ার ৭৫ পাঃ এ": ["স্লইড চেয়ার ৭৫ পাঃ এ"],
        "স্লইড চেয়ার ৭৫ পাঃ এ": ["স্লাইড চেয়ার ৭৫ পাঃ এ"],
        "সি / আই চেক ব্লক ৯০ পাঃ এ": ["সিআই চেক ব্লক ৯০ পাঃ এ"],
        "সিআই চেক ব্লক ৯০ পাঃ এ": ["সি / আই চেক ব্লক ৯০ পাঃ এ"],
    }
