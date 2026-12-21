from __future__ import annotations

from ._real import KeyedSmsAdapter


class MimSmsAdapter(KeyedSmsAdapter):
    name = "mimsms"
    label = "MiM SMS"
    required = ("SMS_API_KEY", "SMS_USERNAME", "SMS_SENDER_ID")

    # TODO(real call): the MiM SMS HTTP API takes the account user name, API key, sender name, number and text.
    # Vendor documentation: https://www.mimsms.com (developer / API page). Confirm the endpoint there.
