"""2.1: the SMS adapters, the segment counter and the outbox page."""

import pytest
from django.core.exceptions import ImproperlyConfigured

from apps.br_comms import services
from apps.br_comms.adapters import NotConfigured
from apps.br_comms.adapters.sms import PROVIDERS, count_segments, get_sms_adapter
from apps.br_comms.models import SmsOutbox, SmsStatus

pytestmark = pytest.mark.django_db


# ---- the segment counter
def test_an_english_text_is_gsm7_160_and_153():
    assert count_segments("a" * 160).parts == 1
    seg = count_segments("a" * 161)
    assert (seg.encoding, seg.parts, seg.per_part) == ("GSM7", 2, 153)
    assert count_segments("a" * 306).parts == 2 and count_segments("a" * 307).parts == 3


def test_a_gsm_extension_character_takes_two_places():
    assert count_segments("{" * 80).parts == 1 and count_segments("{" * 81).parts == 2


def test_bangla_is_ucs2_70_then_67_per_part():
    one = count_segments("ক" * 70)
    assert (one.encoding, one.length, one.parts) == ("UCS2", 70, 1)
    two = count_segments("ক" * 71)
    assert (two.parts, two.per_part) == (2, 67)
    assert count_segments("ক" * 134).parts == 2 and count_segments("ক" * 135).parts == 3


def test_one_bangla_letter_makes_the_whole_message_ucs2():
    assert count_segments("Code 123456 কোড").encoding == "UCS2"
    assert count_segments("").parts == 0


def test_an_emoji_counts_twice_in_ucs2():
    assert count_segments("ক" * 69 + "😀").parts == 2


# ---- the adapters
def test_the_mock_writes_an_outbox_row():
    result = get_sms_adapter().send("+8801730000228", "আপনার কোড ১২৩৪৫৬", "BR PWAY")
    row = SmsOutbox.objects.get()
    assert (result.status, result.provider, result.parts) == ("MOCKED", "mock", 1)
    assert (row.to, row.sender, row.status, row.encoding) == ("+8801730000228", "BR PWAY", SmsStatus.MOCKED, "UCS2")
    assert result.provider_id == str(row.pk)


def test_only_gateways_that_work_can_be_chosen(settings):
    assert PROVIDERS == ("mock", "cloudxino")
    assert get_sms_adapter().name == "mock"
    settings.SMS_PROVIDER = "cloudxino"
    assert get_sms_adapter().name == "cloudxino"
    for gone in ("bulksmsbd", "mimsms", "sendmysms", "nope"):
        settings.SMS_PROVIDER = gone
        with pytest.raises(ImproperlyConfigured, match="mock, cloudxino"):
            get_sms_adapter()


def test_the_missing_keys_are_named(settings):
    settings.SMS_API_SECRET = ""
    with pytest.raises(NotConfigured, match="SMS_API_KEY, SMS_API_SECRET"):
        get_sms_adapter("cloudxino").send("+8801730000228", "hi", "BR")
    assert not SmsOutbox.objects.exists()


# ---- the service
def test_send_sms_normalises_the_number_and_uses_the_sender_setting(org):
    services.send_sms("01730000228", "Hello")
    row = SmsOutbox.objects.get()
    assert (row.to, row.sender) == ("+8801730000228", "BR PWAY")
    services.send_sms("+8801730000228", "Hello", sender="MY SENDER LONGER")
    assert SmsOutbox.objects.latest("created_at").sender == "MY SENDER L"


def test_send_sms_refuses_a_bad_number_or_an_empty_text(org):
    from core.common.exceptions import ValidationFailed

    with pytest.raises(ValidationFailed):
        services.send_sms("12345", "x")
    with pytest.raises(ValidationFailed):
        services.send_sms("01730000228", "  ")
    assert not SmsOutbox.objects.exists()
