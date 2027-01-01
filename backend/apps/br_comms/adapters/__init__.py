"""br_comms adapters: e-mail, SMS and push. A setting (`EMAIL_MODE`, `SMS_PROVIDER`, `PUSH_PROVIDER`) chooses each."""


class NotConfigured(Exception):
    """A real provider was chosen but its keys are not set. The message names what is missing."""
