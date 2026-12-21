from __future__ import annotations

from ._real import KeyedSmsAdapter


class BulkSmsBdAdapter(KeyedSmsAdapter):
    name = "bulksmsbd"
    label = "BulkSMSBD"
    required = ("SMS_API_KEY", "SMS_SENDER_ID")

    # TODO(real call): GET/POST the gateway's SMS API with api_key, senderid, number and message.
    # Vendor documentation: https://bulksmsbd.net (API section of the account panel). Confirm the endpoint there.
