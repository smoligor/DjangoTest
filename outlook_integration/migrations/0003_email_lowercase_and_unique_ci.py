from django.db import migrations, models
from django.db.models.functions import Lower


def normalize_emails(apps, schema_editor):
    EmailAddress = apps.get_model('outlook_integration', 'EmailAddress')
    for ea in EmailAddress.objects.all():
        if ea.email:
            e = ea.email.lower()
            if e != ea.email:
                ea.email = e
                try:
                    ea.save(update_fields=['email'])
                except Exception:
                    # If conflict arises, leave as-is to surface via constraint later
                    pass


class Migration(migrations.Migration):
    dependencies = [
        ("outlook_integration", "0002_unique_email_and_attachment_together"),
    ]

    operations = [
        migrations.RunPython(normalize_emails, migrations.RunPython.noop),
        migrations.AddConstraint(
            model_name="emailaddress",
            constraint=models.UniqueConstraint(Lower("email"), name="uniq_emailaddress_email_lower"),
        ),
    ]

