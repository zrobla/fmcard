from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("cards", "0005_backfill_consents"),
    ]

    operations = [
        migrations.AddField(
            model_name="card",
            name="guardian_email",
            field=models.EmailField(blank=True, max_length=254),
        ),
        migrations.AddField(
            model_name="notificationevent",
            name="provider",
            field=models.CharField(blank=True, max_length=40),
        ),
        migrations.AddField(
            model_name="notificationevent",
            name="recipient",
            field=models.CharField(blank=True, max_length=120),
        ),
        migrations.AddField(
            model_name="notificationevent",
            name="provider_reference",
            field=models.CharField(blank=True, max_length=120),
        ),
        migrations.AddField(
            model_name="notificationevent",
            name="error_message",
            field=models.TextField(blank=True),
        ),
    ]
