from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("cards", "0006_notification_delivery_fields"),
    ]

    operations = [
        migrations.AddField(
            model_name="card",
            name="is_archived",
            field=models.BooleanField(default=False),
        ),
        migrations.AddField(
            model_name="card",
            name="archived_at",
            field=models.DateTimeField(blank=True, null=True),
        ),
    ]
