"""CO-262: a message names the unit in the language of its reader, as the papers do."""

from decimal import Decimal

import pytest

from apps.br_items import selectors
from apps.masterdata.models import UOM, DisplayFormat


@pytest.mark.parametrize(
    ("unit", "qty", "bn", "en"),
    [
        (UOM(code="NOS", name_bn="টি"), "25.000", "২৫টি", "25 NOS"),
        (UOM(code="SET", name_bn="সেট"), "1.500", "১.৫ সেট", "1.5 SET"),
        (UOM(code="BOX", name_bn=""), "3", "৩ BOX", "3 BOX"),  # nobody gave it a Bangla name
        (UOM(code="FT", name_bn="ফুট", display_format=DisplayFormat.FT_IN), "712.5", "৭১২′-৬″", "712′-6″"),
    ],
)
def test_a_quantity_is_said_with_its_unit(unit, qty, bn, en):
    assert selectors.said_qty(Decimal(qty), unit, "bn") == bn
    assert selectors.said_qty(Decimal(qty), unit, "en") == en


def test_the_unit_of_a_message_is_given_in_both_languages():
    assert selectors.unit_words(UOM(code="NOS", name_bn="টি")) == {"uom_bn": "টি", "uom_en": "NOS"}
