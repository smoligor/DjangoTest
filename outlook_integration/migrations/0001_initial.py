from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):
    initial = True

    dependencies = []

    operations = [
        migrations.CreateModel(
            name="MailboxAccount",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("ms_user_id", models.CharField(max_length=255, unique=True)),
                ("email", models.EmailField(max_length=254)),
                ("display_name", models.CharField(blank=True, max_length=255)),
                ("encrypted_refresh_token", models.BinaryField()),
                ("last_synced_inbox_at", models.DateTimeField(blank=True, null=True)),
                ("last_synced_sent_at", models.DateTimeField(blank=True, null=True)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
            ],
        ),
        migrations.CreateModel(
            name="EmailAddress",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("email", models.EmailField(max_length=254)),
                ("display_name", models.CharField(blank=True, max_length=255)),
            ],
        ),
        migrations.CreateModel(
            name="EmailMessage",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("graph_id", models.CharField(max_length=255, unique=True)),
                ("internet_message_id", models.CharField(blank=True, max_length=255)),
                ("conversation_id", models.CharField(blank=True, max_length=255)),
                ("subject", models.TextField(blank=True)),
                ("from_address", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, to="outlook_integration.emailaddress")),
                ("body_html_original", models.TextField(blank=True)),
                ("body_html_sanitized", models.TextField(blank=True)),
                ("body_text", models.TextField(blank=True)),
                ("folder", models.CharField(choices=[("inbox", "Inbox"), ("sent", "Sent")], max_length=10)),
                ("is_read", models.BooleanField(default=False)),
                ("has_attachments", models.BooleanField(default=False)),
                ("sent_at", models.DateTimeField(blank=True, null=True)),
                ("received_at", models.DateTimeField(blank=True, null=True)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("mailbox", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, to="outlook_integration.mailboxaccount")),
            ],
        ),
        migrations.AddIndex(
            model_name="emailmessage",
            index=models.Index(fields=["mailbox", "folder", "received_at"], name="outlook_in_mailbox_271e11_idx"),
        ),
        migrations.CreateModel(
            name="Attachment",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("graph_id", models.CharField(max_length=255)),
                ("name", models.CharField(max_length=255)),
                ("content_type", models.CharField(blank=True, max_length=255)),
                ("size", models.BigIntegerField(default=0)),
                ("is_inline", models.BooleanField(default=False)),
                ("content_id", models.CharField(blank=True, max_length=255)),
                ("content", models.BinaryField(blank=True, null=True)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("message", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, to="outlook_integration.emailmessage")),
            ],
        ),
        migrations.AddIndex(
            model_name="attachment",
            index=models.Index(fields=["message"], name="outlook_in_message__8cd67a_idx"),
        ),
        migrations.CreateModel(
            name="Recipient",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("type", models.CharField(choices=[("to", "To"), ("cc", "Cc"), ("bcc", "Bcc")], max_length=3)),
                ("address", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, to="outlook_integration.emailaddress")),
                ("message", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, to="outlook_integration.emailmessage")),
            ],
            options={
                "unique_together": {("message", "address", "type")},
            },
        ),
    ]
