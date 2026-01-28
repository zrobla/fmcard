import uuid

from django.contrib.auth.hashers import check_password, make_password
from django.db import models


class Card(models.Model):
    class Plan(models.TextChoices):
        BASIC = "basic", "Basic"
        PREMIUM = "premium", "Premium"
        GOLD = "gold", "Gold"

    class Status(models.TextChoices):
        ACTIVE = "active", "Active"
        INACTIVE = "inactive", "Inactive"
        LOST = "lost", "Lost"

    class NotificationChannel(models.TextChoices):
        SMS = "sms", "SMS"
        WHATSAPP = "whatsapp", "WhatsApp"
        EMAIL = "email", "Email"

    uuid = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    plan = models.CharField(max_length=20, choices=Plan.choices, default=Plan.BASIC)
    child_last_name = models.CharField(max_length=120)
    child_first_name = models.CharField(max_length=120)
    child_age = models.PositiveSmallIntegerField()
    school_name = models.CharField(max_length=200)
    class_level = models.CharField(max_length=120)
    teacher_name = models.CharField(max_length=120)
    school_contact_phone = models.CharField(max_length=40, blank=True)
    preferred_language = models.CharField(max_length=40, blank=True)
    child_blood_type = models.CharField(max_length=10, blank=True)
    child_allergies = models.TextField(blank=True)
    medical_notes = models.TextField(blank=True)
    child_photo_url = models.URLField(blank=True)
    guardian_last_name = models.CharField(max_length=120)
    guardian_first_name = models.CharField(max_length=120)
    guardian_phone = models.CharField(max_length=40)
    guardian_email = models.EmailField(blank=True)
    guardian_job = models.CharField(max_length=120, blank=True)
    guardian_address = models.CharField(max_length=255)
    emergency_phone = models.CharField(max_length=40)
    secondary_guardian_name = models.CharField(max_length=120, blank=True)
    secondary_guardian_phone = models.CharField(max_length=40, blank=True)
    authorized_pickup = models.TextField(blank=True)
    incident_instructions = models.TextField(blank=True)
    notification_channel = models.CharField(
        max_length=20,
        choices=NotificationChannel.choices,
        blank=True,
    )
    consent_confirmed = models.BooleanField(default=False)
    access_pin_hash = models.CharField(max_length=128, blank=True)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.ACTIVE)
    is_archived = models.BooleanField(default=False)
    archived_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def set_access_pin(self, pin):
        if pin:
            self.access_pin_hash = make_password(pin)
        else:
            self.access_pin_hash = ""

    def check_access_pin(self, pin):
        if not self.access_pin_hash:
            return True
        if not pin:
            return False
        return check_password(pin, self.access_pin_hash)


class ConsentRequest(models.Model):
    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        APPROVED = "approved", "Approved"
        REJECTED = "rejected", "Rejected"

    card = models.OneToOneField(Card, related_name="consent_request", on_delete=models.CASCADE)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.PENDING)
    requested_at = models.DateTimeField(auto_now_add=True)
    decided_at = models.DateTimeField(null=True, blank=True)
    decided_by = models.CharField(max_length=120, blank=True)
    notes = models.TextField(blank=True)

    def __str__(self):
        return f"Consent {self.card.uuid}"


class ReactivationRequest(models.Model):
    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        APPROVED = "approved", "Approved"
        REJECTED = "rejected", "Rejected"

    card = models.ForeignKey(Card, related_name="reactivation_requests", on_delete=models.CASCADE)
    requester_name = models.CharField(max_length=120, blank=True)
    requester_phone = models.CharField(max_length=40, blank=True)
    requester_email = models.EmailField(blank=True)
    reason = models.TextField(blank=True)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.PENDING)
    created_at = models.DateTimeField(auto_now_add=True)
    resolved_at = models.DateTimeField(null=True, blank=True)
    resolved_by = models.CharField(max_length=120, blank=True)

    def __str__(self):
        return f"Reactivation {self.card.uuid}"


class School(models.Model):
    name = models.CharField(max_length=200)
    city = models.CharField(max_length=120, blank=True)
    region = models.CharField(max_length=120, blank=True)
    address = models.CharField(max_length=255, blank=True)
    contact_phone = models.CharField(max_length=40, blank=True)
    contact_email = models.EmailField(blank=True)
    principal_name = models.CharField(max_length=120, blank=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return self.name


class CardReport(models.Model):
    card = models.ForeignKey(Card, related_name="reports", on_delete=models.CASCADE)
    location_lat = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    location_lng = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    notes = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)


class NotificationEvent(models.Model):
    class Status(models.TextChoices):
        QUEUED = "queued", "Queued"
        SENT = "sent", "Sent"
        FAILED = "failed", "Failed"

    card = models.ForeignKey(Card, related_name="notifications", on_delete=models.CASCADE)
    report = models.ForeignKey(
        "CardReport",
        related_name="notifications",
        on_delete=models.CASCADE,
        null=True,
        blank=True,
    )
    channel = models.CharField(max_length=20, choices=Card.NotificationChannel.choices, blank=True)
    provider = models.CharField(max_length=40, blank=True)
    recipient = models.CharField(max_length=120, blank=True)
    provider_reference = models.CharField(max_length=120, blank=True)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.QUEUED)
    message = models.TextField(blank=True)
    error_message = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    sent_at = models.DateTimeField(null=True, blank=True)

    def __str__(self):
        return f"Notification {self.card.uuid}"
