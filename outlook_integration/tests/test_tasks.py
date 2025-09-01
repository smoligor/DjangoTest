import datetime as dt

from django.test import TestCase, override_settings
from django.utils import timezone

from outlook_integration.models import EmailMessage, MailboxAccount
from outlook_integration.tasks import retention_cleanup_periodic


class TasksTests(TestCase):
    @override_settings(EMAIL_RETENTION_DAYS=1)
    def test_retention_cleanup_deletes_old(self):
        acc = MailboxAccount.objects.create(
            ms_user_id="user-3",
            email="user3@example.com",
            display_name="User3",
            encrypted_refresh_token=b"x",
        )
        old = EmailMessage.objects.create(
            mailbox=acc,
            graph_id="old",
            folder=EmailMessage.FOLDER_INBOX,
            received_at=timezone.now() - dt.timedelta(days=10),
        )
        new = EmailMessage.objects.create(
            mailbox=acc,
            graph_id="new",
            folder=EmailMessage.FOLDER_INBOX,
            received_at=timezone.now(),
        )

        result = retention_cleanup_periodic.apply().get()
        self.assertEqual(result["deleted_messages"], 1)
        self.assertFalse(EmailMessage.objects.filter(graph_id="old").exists())
        self.assertTrue(EmailMessage.objects.filter(graph_id="new").exists())
