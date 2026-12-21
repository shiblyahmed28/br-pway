from __future__ import annotations

from ._real import KeyedSmsAdapter


class SendMySmsAdapter(KeyedSmsAdapter):
    name = "sendmysms"
    label = "SendMySMS"
    required = ("SMS_API_KEY", "SMS_USERNAME", "SMS_SENDER_ID")

    # TODO(real call): the SendMySMS HTTP API takes the account user name, API key, sender id, number and text.
    # Vendor documentation: https://sendmysms.net (API page). Confirm the endpoint there.
