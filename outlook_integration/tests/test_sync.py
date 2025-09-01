from unittest import mock

from django.test import TestCase

from outlook_integration.models import Attachment, EmailAddress, EmailMessage, MailboxAccount, Recipient
from outlook_integration.services import sync as sync_mod


class SyncMappingTests(TestCase):
    def setUp(self):
        # Mailbox with dummy token
        self.acc = MailboxAccount.objects.create(
            ms_user_id="user-2",
            email="user2@example.com",
            display_name="User2",
            encrypted_refresh_token=b"dummy",
        )

    def _graph_message(self):
        return {
            "id": "msg-1",
            "subject": "Hello",
            "from": {"emailAddress": {"address": "sender@example.com", "name": "Sender"}},
            "toRecipients": [
                {"emailAddress": {"address": "to1@example.com", "name": "To1"}},
            ],
            "ccRecipients": [],
            "bccRecipients": [],
            "hasAttachments": True,
            "internetMessageId": "<im-1>",
            "conversationId": "conv-1",
            "receivedDateTime": "2024-08-31T10:20:30Z",
            "sentDateTime": "2024-08-31T10:21:30Z",
            "isRead": False,
            "body": {"contentType": "html", "content": "<p>Hi<img src=\"cid:IMG1\"></p>"},
            "bodyPreview": "Hi",
        }

    @mock.patch("outlook_integration.services.sync.ms_graph.download_attachment_content")
    @mock.patch("outlook_integration.services.sync.ms_graph.list_attachments")
    @mock.patch("outlook_integration.services.sync.ms_graph.list_messages")
    @mock.patch("outlook_integration.services.sync.ms_graph.access_token_from_refresh")
    @mock.patch("outlook_integration.services.sync.decrypt_blob")
    def test_sync_mailbox_maps_message_and_attachment(
        self,
        m_decrypt,
        m_access,
        m_list_messages,
        m_list_attachments,
        m_download,
    ):
        m_decrypt.return_value = b"refresh"
        m_access.return_value = "token"

        # Yield one message for Inbox and none for SentItems
        def _yield_messages(folder, token, since_iso, top):
            if folder.lower() == "inbox":
                yield self._graph_message()
            return

        m_list_messages.side_effect = _yield_messages
        m_list_attachments.return_value = [
            {
                "@odata.type": "#microsoft.graph.fileAttachment",
                "id": "att-1",
                "name": "image.png",
                "contentType": "image/png",
                "size": 10,
                "isInline": True,
                "contentId": "IMG1",
            }
        ]
        m_download.return_value = b"PNGDATA"

        stats = sync_mod.sync_mailbox(self.acc)
        self.assertEqual(stats["messages"], 1)
        self.assertEqual(stats["attachments"], 1)

        msg = EmailMessage.objects.get(graph_id="msg-1")
        self.assertEqual(msg.subject, "Hello")
        self.assertEqual(msg.folder, EmailMessage.FOLDER_INBOX)
        self.assertIsNotNone(msg.received_at)
        # Inline images remain as cid: references; no download endpoint is exposed
        self.assertIn("cid:IMG1", msg.body_html_sanitized)

        # Sender and recipient recorded
        self.assertTrue(EmailAddress.objects.filter(email="sender@example.com").exists())
        self.assertTrue(Recipient.objects.filter(message=msg, type=Recipient.TYPE_TO).exists())

        att = Attachment.objects.get(message=msg, graph_id="att-1")
        self.assertEqual(att.name, "image.png")
        self.assertEqual(att.content_type, "image/png")
        self.assertTrue(att.is_inline)
        self.assertIsNotNone(att.content)
