from __future__ import annotations

from django.db import models
from django.db.models.functions import Lower


class MailboxAccount(models.Model):
    ms_user_id = models.CharField(max_length=255, unique=True)
    email = models.EmailField()
    display_name = models.CharField(max_length=255, blank=True)

    encrypted_refresh_token = models.BinaryField()

    last_synced_inbox_at = models.DateTimeField(null=True, blank=True)
    last_synced_sent_at = models.DateTimeField(null=True, blank=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self) -> str:  # pragma: no cover
        return f"{self.email} ({self.ms_user_id})"


class EmailMessage(models.Model):
    FOLDER_INBOX = "inbox"
    FOLDER_SENT = "sent"
    FOLDERS = [(FOLDER_INBOX, "Inbox"), (FOLDER_SENT, "Sent")] 

    mailbox = models.ForeignKey(MailboxAccount, on_delete=models.CASCADE)
    graph_id = models.CharField(max_length=255, unique=True)
    internet_message_id = models.CharField(max_length=255, blank=True)
    conversation_id = models.CharField(max_length=255, blank=True)

    subject = models.TextField(blank=True)
    from_address = models.ForeignKey('EmailAddress', null=True, blank=True, on_delete=models.SET_NULL)
    body_html_original = models.TextField(blank=True)
    body_html_sanitized = models.TextField(blank=True)
    body_text = models.TextField(blank=True)

    folder = models.CharField(max_length=10, choices=FOLDERS)
    is_read = models.BooleanField(default=False)
    has_attachments = models.BooleanField(default=False)

    sent_at = models.DateTimeField(null=True, blank=True)
    received_at = models.DateTimeField(null=True, blank=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        indexes = [
            models.Index(fields=["mailbox", "folder", "received_at"]),
        ]

    def __str__(self) -> str:  # pragma: no cover
        return f"{self.subject[:40]} ({self.graph_id})"


class EmailAddress(models.Model):
    email = models.EmailField(unique=True)
    display_name = models.CharField(max_length=255, blank=True)

    def save(self, *args, **kwargs):
        if self.email:
            self.email = self.email.lower()
        super().save(*args, **kwargs)

    def __str__(self) -> str:  # pragma: no cover
        return self.email

    class Meta:
        constraints = [
            models.UniqueConstraint(Lower("email"), name="uniq_emailaddress_email_lower"),
        ]


class Recipient(models.Model):
    TYPE_TO = "to"
    TYPE_CC = "cc"
    TYPE_BCC = "bcc"
    TYPES = [(TYPE_TO, "To"), (TYPE_CC, "Cc"), (TYPE_BCC, "Bcc")]

    message = models.ForeignKey(EmailMessage, on_delete=models.CASCADE)
    address = models.ForeignKey(EmailAddress, on_delete=models.PROTECT)
    type = models.CharField(max_length=3, choices=TYPES)

    class Meta:
        unique_together = ("message", "address", "type")


class Attachment(models.Model):
    message = models.ForeignKey(EmailMessage, on_delete=models.CASCADE)
    graph_id = models.CharField(max_length=255)
    name = models.CharField(max_length=255)
    content_type = models.CharField(max_length=255, blank=True)
    size = models.BigIntegerField(default=0)

    is_inline = models.BooleanField(default=False)
    content_id = models.CharField(max_length=255, blank=True)

    # BLOB content (optional if size > limit)
    content = models.BinaryField(null=True, blank=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        indexes = [models.Index(fields=["message"])]
        unique_together = ("message", "graph_id")
