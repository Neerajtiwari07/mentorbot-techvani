import time

from django.conf import settings
from django.core.management.base import BaseCommand

from myapp.services.email_scheduler_service import process_due_email_campaigns


class Command(BaseCommand):
    help = "Run notification scheduler for due campaigns."

    def add_arguments(self, parser):
        parser.add_argument(
            "--run-once",
            action="store_true",
            help="Process due campaigns once and exit.",
        )

    def handle(self, *args, **options):
        interval_seconds = int(getattr(settings, "EMAIL_SCHEDULER_INTERVAL_SECONDS", 60))

        def _run_cycle():
            result = process_due_email_campaigns()
            self.stdout.write(
                self.style.SUCCESS(
                    f"Processed={result['campaigns_processed']} "
                    f"email_sent={result['emails_sent']} email_failed={result['emails_failed']} "
                    f"sms_sent={result['sms_sent']} sms_failed={result['sms_failed']}"
                )
            )

        _run_cycle()
        if options["run_once"]:
            return

        self.stdout.write(self.style.WARNING(f"Notification scheduler running every {interval_seconds} seconds..."))
        while True:
            time.sleep(interval_seconds)
            _run_cycle()
