from django.contrib import admin

from .models import Attachment, EmailAddress, EmailMessage, MailboxAccount, Recipient


@admin.register(MailboxAccount)
class MailboxAccountAdmin(admin.ModelAdmin):
    list_display = ("email", "ms_user_id", "last_synced_inbox_at", "last_synced_sent_at")


class RecipientInline(admin.TabularInline):
    model = Recipient
    extra = 0


class AttachmentInline(admin.TabularInline):
    model = Attachment
    extra = 0
    fields = ("name", "content_type", "size", "is_inline", "content_id")
    readonly_fields = fields


@admin.register(EmailMessage)
class EmailMessageAdmin(admin.ModelAdmin):
    list_display = ("subject", "mailbox", "folder", "received_at", "sent_at", "has_attachments")
    list_filter = ("folder", "has_attachments", "is_read")
    search_fields = ("subject", "internet_message_id", "conversation_id")
    inlines = [RecipientInline, AttachmentInline]


@admin.register(EmailAddress)
class EmailAddressAdmin(admin.ModelAdmin):
    list_display = ("email", "display_name")
    search_fields = ("email",)


@admin.register(Recipient)
class RecipientAdmin(admin.ModelAdmin):
    list_display = ("message", "address", "type")
    list_filter = ("type",)


@admin.register(Attachment)
class AttachmentAdmin(admin.ModelAdmin):
    list_display = ("message", "name", "size", "content_type", "is_inline")
    search_fields = ("name",)

