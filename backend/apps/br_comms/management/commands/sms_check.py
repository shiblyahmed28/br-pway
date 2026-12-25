"""`manage.py sms_check`: are the CloudXino keys right? Shows the balance and the approved sender ids. Sends no SMS."""

from django.core.management.base import BaseCommand, CommandError

from apps.br_comms.adapters import NotConfigured
from apps.br_comms.adapters.sms.cloudxino import CloudXinoSmsAdapter, GatewayError


class Command(BaseCommand):
    help = "Check the CloudXino SMS keys: balance and approved sender ids. Sends nothing."

    def handle(self, *args, **options):
        adapter = CloudXinoSmsAdapter()
        try:
            for path in ("/balance", "/sender-ids"):
                self.stdout.write(f"{path[1:]}: {adapter.call('GET', path)}")
        except (NotConfigured, GatewayError, OSError) as error:
            raise CommandError(f"CloudXino SMS: {error}") from None
