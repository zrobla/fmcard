from rest_framework import serializers

from .models import Card, CardReport
from .services import sync_consent_request


class CardCreateSerializer(serializers.ModelSerializer):
    access_pin = serializers.CharField(write_only=True, required=False, allow_blank=True)

    class Meta:
        model = Card
        fields = [
            "uuid",
            "plan",
            "child_last_name",
            "child_first_name",
            "child_age",
            "school_name",
            "class_level",
            "teacher_name",
            "school_contact_phone",
            "preferred_language",
            "child_blood_type",
            "child_allergies",
            "medical_notes",
            "child_photo_url",
            "guardian_last_name",
            "guardian_first_name",
            "guardian_phone",
            "guardian_email",
            "guardian_job",
            "guardian_address",
            "emergency_phone",
            "secondary_guardian_name",
            "secondary_guardian_phone",
            "authorized_pickup",
            "incident_instructions",
            "notification_channel",
            "consent_confirmed",
            "status",
            "access_pin",
        ]
        read_only_fields = ["uuid"]

    def create(self, validated_data):
        access_pin = validated_data.pop("access_pin", "")
        card = Card(**validated_data)
        card.set_access_pin(access_pin)
        card.save()
        sync_consent_request(card)
        return card

    def update(self, instance, validated_data):
        access_pin = validated_data.pop("access_pin", None)
        for field, value in validated_data.items():
            setattr(instance, field, value)
        if access_pin is not None:
            instance.set_access_pin(access_pin)
        instance.save()
        sync_consent_request(instance)
        return instance


class CardDetailSerializer(serializers.ModelSerializer):
    class Meta:
        model = Card
        fields = [
            "uuid",
            "plan",
            "child_last_name",
            "child_first_name",
            "child_age",
            "school_name",
            "class_level",
            "teacher_name",
            "school_contact_phone",
            "preferred_language",
            "child_blood_type",
            "child_allergies",
            "medical_notes",
            "child_photo_url",
            "guardian_last_name",
            "guardian_first_name",
            "guardian_phone",
            "guardian_email",
            "guardian_job",
            "guardian_address",
            "emergency_phone",
            "secondary_guardian_name",
            "secondary_guardian_phone",
            "authorized_pickup",
            "incident_instructions",
            "notification_channel",
            "consent_confirmed",
            "status",
            "created_at",
            "updated_at",
        ]

    def to_representation(self, instance):
        data = super().to_representation(instance)
        guardian_fields = [
            "guardian_last_name",
            "guardian_first_name",
            "guardian_phone",
            "guardian_email",
            "guardian_job",
            "guardian_address",
            "emergency_phone",
            "secondary_guardian_name",
            "secondary_guardian_phone",
        ]
        premium_fields = [
            "school_contact_phone",
            "preferred_language",
            "child_blood_type",
            "child_allergies",
            "medical_notes",
            "child_photo_url",
            "notification_channel",
            "consent_confirmed",
        ]
        gold_fields = ["authorized_pickup", "incident_instructions"]

        if not self.context.get("include_guardian"):
            for field in guardian_fields + premium_fields + gold_fields:
                data.pop(field, None)
            return data

        if not instance.consent_confirmed:
            for field in premium_fields + gold_fields:
                data.pop(field, None)
            return data

        if instance.plan == Card.Plan.BASIC:
            for field in premium_fields + gold_fields:
                data.pop(field, None)
        elif instance.plan == Card.Plan.PREMIUM:
            for field in gold_fields:
                data.pop(field, None)
        return data


class CardReportSerializer(serializers.ModelSerializer):
    card_uuid = serializers.UUIDField(source="card.uuid", read_only=True)

    class Meta:
        model = CardReport
        fields = ["id", "card_uuid", "location_lat", "location_lng", "notes", "created_at"]
        read_only_fields = ["id", "card_uuid", "created_at"]
