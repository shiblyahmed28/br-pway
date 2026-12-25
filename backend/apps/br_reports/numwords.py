"""br_reports: numbers in Bangla words for the challan (rule 5). Whole numbers up to 99 crore and beyond (the crore
part itself is spelled out), decimals digit by digit after `দশমিক`, and feet-inches for `ft-in` units."""

from __future__ import annotations

from decimal import Decimal

_UNDER_100 = [
    "শূন্য",
    "এক",
    "দুই",
    "তিন",
    "চার",
    "পাঁচ",
    "ছয়",
    "সাত",
    "আট",
    "নয়",
    "দশ",
    "এগার",
    "বার",
    "তের",
    "চৌদ্দ",
    "পনের",
    "ষোল",
    "সতের",
    "আঠার",
    "উনিশ",
    "বিশ",
    "একুশ",
    "বাইশ",
    "তেইশ",
    "চব্বিশ",
    "পঁচিশ",
    "ছাব্বিশ",
    "সাতাশ",
    "আঠাশ",
    "ঊনত্রিশ",
    "ত্রিশ",
    "একত্রিশ",
    "বত্রিশ",
    "তেত্রিশ",
    "চৌত্রিশ",
    "পঁয়ত্রিশ",
    "ছত্রিশ",
    "সাঁইত্রিশ",
    "আটত্রিশ",
    "ঊনচল্লিশ",
    "চল্লিশ",
    "একচল্লিশ",
    "বিয়াল্লিশ",
    "তেতাল্লিশ",
    "চুয়াল্লিশ",
    "পঁয়তাল্লিশ",
    "ছেচল্লিশ",
    "সাতচল্লিশ",
    "আটচল্লিশ",
    "ঊনপঞ্চাশ",
    "পঞ্চাশ",
    "একান্ন",
    "বায়ান্ন",
    "তিপ্পান্ন",
    "চুয়ান্ন",
    "পঞ্চান্ন",
    "ছাপ্পান্ন",
    "সাতান্ন",
    "আটান্ন",
    "ঊনষাট",
    "ষাট",
    "একষট্টি",
    "বাষট্টি",
    "তেষট্টি",
    "চৌষট্টি",
    "পঁয়ষট্টি",
    "ছেষট্টি",
    "সাতষট্টি",
    "আটষট্টি",
    "ঊনসত্তর",
    "সত্তর",
    "একাত্তর",
    "বাহাত্তর",
    "তিয়াত্তর",
    "চুয়াত্তর",
    "পঁচাত্তর",
    "ছিয়াত্তর",
    "সাতাত্তর",
    "আটাত্তর",
    "ঊনআশি",
    "আশি",
    "একাশি",
    "বিরাশি",
    "তিরাশি",
    "চুরাশি",
    "পঁচাশি",
    "ছিয়াশি",
    "সাতাশি",
    "অষ্টাশি",
    "ঊননব্বই",
    "নব্বই",
    "একানব্বই",
    "বিরানব্বই",
    "তিরানব্বই",
    "চুরানব্বই",
    "পঁচানব্বই",
    "ছিয়ানব্বই",
    "সাতানব্বই",
    "আটানব্বই",
    "নিরানব্বই",
]
_DIGITS = "০১২৩৪৫৬৭৮৯"


def bn_digits(value: object) -> str:
    """Western digits to Bangla digits in any text."""
    return str(value).translate(str.maketrans("0123456789", _DIGITS))


def _below_1000(n: int) -> str:
    hundreds, rest = divmod(n, 100)
    parts = []
    if hundreds:
        parts.append(f"{_UNDER_100[hundreds]}শত")
    if rest:
        parts.append(_UNDER_100[rest])
    return " ".join(parts)


def _whole(n: int) -> str:
    if n == 0:
        return _UNDER_100[0]
    parts: list[str] = []
    crore, n = divmod(n, 10_000_000)
    lakh, n = divmod(n, 100_000)
    thousand, n = divmod(n, 1000)
    if crore:
        parts.append(f"{_whole(crore)} কোটি")
    if lakh:
        parts.append(f"{_UNDER_100[lakh]} লক্ষ")
    if thousand:
        parts.append(f"{_UNDER_100[thousand]} হাজার")
    if n:
        parts.append(_below_1000(n))
    return " ".join(parts)


def bangla_number_words(value: int | str | Decimal) -> str:
    """`150` is `একশত পঞ্চাশ`; `12.5` is `বার দশমিক পাঁচ`; a negative number starts with `ঋণাত্মক`."""
    number = Decimal(str(value))
    sign = "ঋণাত্মক " if number < 0 else ""
    number = abs(number)
    whole = int(number)
    text = _whole(whole)
    fraction = format(number - whole, "f").partition(".")[2].rstrip("0")
    if fraction:
        text += " দশমিক " + " ".join(_UNDER_100[int(d)] for d in fraction)
    return sign + text


def quantity_text(qty: Decimal, ft_in: bool) -> str:
    """The quantity as printed in figures: feet-inches (`১২ ফুট ৬ ইঞ্চি`) for `ft-in` units, else a plain number."""
    if ft_in:
        inches_total = (qty * 12).quantize(Decimal("1"))
        feet, inches = divmod(int(inches_total), 12)
        return bn_digits(f"{feet} ফুট {inches} ইঞ্চি" if inches else f"{feet} ফুট")
    return bn_digits(format(qty.normalize(), "f"))


def quantity_words(qty: Decimal, ft_in: bool) -> str:
    """The same quantity in Bangla words."""
    if ft_in:
        inches_total = int((qty * 12).quantize(Decimal("1")))
        feet, inches = divmod(inches_total, 12)
        words = f"{bangla_number_words(feet)} ফুট"
        return f"{words} {bangla_number_words(inches)} ইঞ্চি" if inches else words
    return bangla_number_words(qty.normalize())


def money(value: Decimal | int) -> str:
    """An amount with two places, grouped as it is written here: 2,40,000.00."""
    sign, text = ("-" if value < 0 else ""), f"{abs(Decimal(value)):.2f}"
    whole, paisa = text.split(".")
    head, last = whole[:-3], whole[-3:]
    pairs = [head[max(i - 2, 0) : i] for i in range(len(head), 0, -2)][::-1]
    return f"{sign}{','.join([*pairs, last])}.{paisa}"
