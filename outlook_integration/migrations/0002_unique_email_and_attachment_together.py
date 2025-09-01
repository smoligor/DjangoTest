from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("outlook_integration", "0001_initial"),
    ]

    operations = [
        migrations.AlterField(
            model_name="emailaddress",
            name="email",
            field=models.EmailField(max_length=254, unique=True),
        ),
        migrations.AlterUniqueTogether(
            name="attachment",
            unique_together={("message", "graph_id")},
        ),
    ]

