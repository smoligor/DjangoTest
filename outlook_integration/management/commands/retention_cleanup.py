import datetime as dt

from django.core.management.base import BaseCommand
from django.conf import settings
from django.utils import timezone

from outlook_integration.models import EmailMessage


class Command(BaseCommand):
    help = "Delete emails older than EMAIL_RETENTION_DAYS"

    def handle(self, *args, **options):
        days = int(getattr(settings, "EMAIL_RETENTION_DAYS", 365))
        cutoff = timezone.now() - dt.timedelta(days=days)
        qs = EmailMessage.objects.filter(received_at__lt=cutoff)
        count = qs.count()
        qs.delete()
        self.stdout.write(self.style.SUCCESS(f"Deleted {count} messages older than {days} days"))
        return 0

