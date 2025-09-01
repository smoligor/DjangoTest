from django.core.management.base import BaseCommand

from outlook_integration.models import MailboxAccount
from outlook_integration.services.sync import sync_mailbox


class Command(BaseCommand):
    help = "Sync Outlook mailbox (Inbox + SentItems)"

    def handle(self, *args, **options):
        acc = MailboxAccount.objects.order_by("id").first()
        if not acc:
            self.stderr.write(self.style.ERROR("No MailboxAccount found. Authorize via /api/oauth/login first."))
            return 1
        stats = sync_mailbox(acc)
        self.stdout.write(self.style.SUCCESS(f"Synced: {stats}"))
        return 0
