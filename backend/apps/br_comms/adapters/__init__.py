"""br_comms adapters: e-mail and SMS transports. A setting (`EMAIL_MODE`, `SMS_PROVIDER`) chooses the implementation."""


class NotConfigured(Exception):
    """A real provider was chosen but its keys are not set. The message names what is missing."""
