from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("cards", "0001_initial"),
    ]

    operations = [
        migrations.AddField(
            model_name="card",
            name="plan",
            field=models.CharField(
                choices=[("basic", "Basic"), ("premium", "Premium"), ("gold", "Gold")],
                default="basic",
                max_length=20,
            ),
        ),
        migrations.AddField(
            model_name="card",
            name="school_contact_phone",
            field=models.CharField(blank=True, max_length=40),
        ),
        migrations.AddField(
            model_name="card",
            name="preferred_language",
            field=models.CharField(blank=True, max_length=40),
        ),
        migrations.AddField(
            model_name="card",
            name="child_blood_type",
            field=models.CharField(blank=True, max_length=10),
        ),
        migrations.AddField(
            model_name="card",
            name="child_allergies",
            field=models.TextField(blank=True),
        ),
        migrations.AddField(
            model_name="card",
            name="medical_notes",
            field=models.TextField(blank=True),
        ),
        migrations.AddField(
            model_name="card",
            name="child_photo_url",
            field=models.URLField(blank=True),
        ),
        migrations.AddField(
            model_name="card",
            name="secondary_guardian_name",
            field=models.CharField(blank=True, max_length=120),
        ),
        migrations.AddField(
            model_name="card",
            name="secondary_guardian_phone",
            field=models.CharField(blank=True, max_length=40),
        ),
        migrations.AddField(
            model_name="card",
            name="authorized_pickup",
            field=models.TextField(blank=True),
        ),
        migrations.AddField(
            model_name="card",
            name="incident_instructions",
            field=models.TextField(blank=True),
        ),
        migrations.AddField(
            model_name="card",
            name="notification_channel",
            field=models.CharField(
                blank=True,
                choices=[("sms", "SMS"), ("whatsapp", "WhatsApp"), ("email", "Email")],
                max_length=20,
            ),
        ),
        migrations.AddField(
            model_name="card",
            name="consent_confirmed",
            field=models.BooleanField(default=False),
        ),
    ]
