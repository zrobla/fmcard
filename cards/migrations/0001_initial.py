from django.db import migrations, models
import uuid


class Migration(migrations.Migration):
    initial = True

    dependencies = []

    operations = [
        migrations.CreateModel(
            name="Card",
            fields=[
                ("uuid", models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ("child_last_name", models.CharField(max_length=120)),
                ("child_first_name", models.CharField(max_length=120)),
                ("child_age", models.PositiveSmallIntegerField()),
                ("school_name", models.CharField(max_length=200)),
                ("class_level", models.CharField(max_length=120)),
                ("teacher_name", models.CharField(max_length=120)),
                ("guardian_last_name", models.CharField(max_length=120)),
                ("guardian_first_name", models.CharField(max_length=120)),
                ("guardian_phone", models.CharField(max_length=40)),
                ("guardian_job", models.CharField(blank=True, max_length=120)),
                ("guardian_address", models.CharField(max_length=255)),
                ("emergency_phone", models.CharField(max_length=40)),
                ("access_pin_hash", models.CharField(blank=True, max_length=128)),
                (
                    "status",
                    models.CharField(
                        choices=[("active", "Active"), ("inactive", "Inactive"), ("lost", "Lost")],
                        default="active",
                        max_length=20,
                    ),
                ),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
            ],
        ),
        migrations.CreateModel(
            name="CardReport",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("location_lat", models.DecimalField(blank=True, decimal_places=6, max_digits=9, null=True)),
                ("location_lng", models.DecimalField(blank=True, decimal_places=6, max_digits=9, null=True)),
                ("notes", models.TextField(blank=True)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                (
                    "card",
                    models.ForeignKey(on_delete=models.deletion.CASCADE, related_name="reports", to="cards.card"),
                ),
            ],
        ),
    ]
