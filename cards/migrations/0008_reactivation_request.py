from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("cards", "0007_card_archive_fields"),
    ]

    operations = [
        migrations.CreateModel(
            name="ReactivationRequest",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("requester_name", models.CharField(blank=True, max_length=120)),
                ("requester_phone", models.CharField(blank=True, max_length=40)),
                ("requester_email", models.EmailField(blank=True, max_length=254)),
                ("reason", models.TextField(blank=True)),
                (
                    "status",
                    models.CharField(
                        choices=[("pending", "Pending"), ("approved", "Approved"), ("rejected", "Rejected")],
                        default="pending",
                        max_length=20,
                    ),
                ),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("resolved_at", models.DateTimeField(blank=True, null=True)),
                ("resolved_by", models.CharField(blank=True, max_length=120)),
                (
                    "card",
                    models.ForeignKey(
                        on_delete=models.deletion.CASCADE,
                        related_name="reactivation_requests",
                        to="cards.card",
                    ),
                ),
            ],
        ),
    ]
