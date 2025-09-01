from django.db import IntegrityError
from django.test import TestCase

from outlook_integration.models import Attachment, EmailAddress, EmailMessage, MailboxAccount


class ModelConstraintsTests(TestCase):
    def setUp(self):
        self.acc = MailboxAccount.objects.create(
            ms_user_id="user-1",
            email="user@example.com",
            display_name="User",
            encrypted_refresh_token=b"x",
        )

    def test_emailaddress_unique(self):
        EmailAddress.objects.create(email="a@example.com")
        with self.assertRaises(IntegrityError):
            EmailAddress.objects.create(email="a@example.com")

    def test_attachment_unique_together(self):
        msg = EmailMessage.objects.create(
            mailbox=self.acc,
            graph_id="g1",
            folder=EmailMessage.FOLDER_INBOX,
        )
        Attachment.objects.create(message=msg, graph_id="att1", name="a.txt")
        with self.assertRaises(IntegrityError):
            Attachment.objects.create(message=msg, graph_id="att1", name="b.txt")
