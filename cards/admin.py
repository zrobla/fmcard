from django.contrib import admin

from .models import (
    Card,
    CardReport,
    ConsentRequest,
    NotificationEvent,
    ReactivationRequest,
    School,
)


@admin.register(Card)
class CardAdmin(admin.ModelAdmin):
    list_display = [
        "uuid",
        "plan",
        "child_last_name",
        "child_first_name",
        "school_name",
        "class_level",
        "status",
        "is_archived",
        "updated_at",
    ]
    search_fields = ["child_last_name", "child_first_name", "school_name", "guardian_last_name"]
    list_filter = ["plan", "status", "is_archived", "school_name"]


@admin.register(CardReport)
class CardReportAdmin(admin.ModelAdmin):
    list_display = ["id", "card", "created_at", "location_lat", "location_lng"]
    search_fields = ["card__uuid", "card__child_last_name", "card__child_first_name"]


@admin.register(School)
class SchoolAdmin(admin.ModelAdmin):
    list_display = ["name", "city", "region", "contact_phone", "is_active", "updated_at"]
    search_fields = ["name", "city", "region"]
    list_filter = ["is_active", "region"]


@admin.register(ConsentRequest)
class ConsentRequestAdmin(admin.ModelAdmin):
    list_display = ["card", "status", "requested_at", "decided_at", "decided_by"]
    list_filter = ["status"]
    search_fields = ["card__uuid", "card__child_last_name", "card__child_first_name"]


@admin.register(ReactivationRequest)
class ReactivationRequestAdmin(admin.ModelAdmin):
    list_display = ["card", "status", "created_at", "resolved_at", "resolved_by"]
    list_filter = ["status"]
    search_fields = ["card__uuid", "card__child_last_name", "card__child_first_name"]


@admin.register(NotificationEvent)
class NotificationEventAdmin(admin.ModelAdmin):
    list_display = ["card", "status", "channel", "provider", "recipient", "created_at", "sent_at"]
    list_filter = ["status", "channel", "provider"]
    search_fields = ["card__uuid", "card__child_last_name", "card__child_first_name"]
