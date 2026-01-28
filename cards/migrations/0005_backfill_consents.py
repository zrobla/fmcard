from django.db import migrations
from django.utils import timezone


def backfill_consents(apps, schema_editor):
    Card = apps.get_model("cards", "Card")
    ConsentRequest = apps.get_model("cards", "ConsentRequest")
    for card in Card.objects.all():
        status = "approved" if card.consent_confirmed else "pending"
        consent, created = ConsentRequest.objects.get_or_create(card=card, defaults={"status": status})
        if not created and consent.status != status:
            consent.status = status
            if status == "approved":
                consent.decided_at = timezone.now()
            consent.save(update_fields=["status", "decided_at"])


class Migration(migrations.Migration):
    dependencies = [
        ("cards", "0004_consent_notifications"),
    ]

    operations = [
        migrations.RunPython(backfill_consents, migrations.RunPython.noop),
    ]
