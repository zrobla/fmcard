import base64
import json
import uuid
from io import BytesIO
from urllib import parse, request

import qrcode
from qrcode.constants import ERROR_CORRECT_H
from django.conf import settings
from django.core.mail import send_mail
from django.urls import reverse
from django.utils import timezone

from .models import Card, ConsentRequest, NotificationEvent


def build_qr_payload(request, card):
    relative_url = reverse("cards:portal", kwargs={"card_uuid": card.uuid})
    return request.build_absolute_uri(relative_url)


def generate_qr_code(payload):
    qr = qrcode.QRCode(error_correction=ERROR_CORRECT_H, box_size=10, border=4)
    qr.add_data(payload)
    qr.make(fit=True)
    image = qr.make_image(fill_color="black", back_color="white")
    buffer = BytesIO()
    image.save(buffer, format="PNG")
    encoded = base64.b64encode(buffer.getvalue()).decode("utf-8")
    return f"data:image/png;base64,{encoded}"


def sync_consent_request(card, decided_by="system"):
    status = (
        ConsentRequest.Status.APPROVED
        if card.consent_confirmed
        else ConsentRequest.Status.PENDING
    )
    consent, created = ConsentRequest.objects.get_or_create(
        card=card,
        defaults={
            "status": status,
            "decided_at": timezone.now() if status == ConsentRequest.Status.APPROVED else None,
            "decided_by": decided_by if status == ConsentRequest.Status.APPROVED else "",
        },
    )
    if not created and consent.status != status:
        consent.status = status
        if status == ConsentRequest.Status.APPROVED:
            consent.decided_at = timezone.now()
            consent.decided_by = decided_by
        else:
            consent.decided_at = None
            consent.decided_by = ""
        consent.save(update_fields=["status", "decided_at", "decided_by"])
    return consent


def create_notification_event(card, report=None, message="", status=None):
    channel = card.notification_channel or ""
    if not channel:
        return [
            NotificationEvent.objects.create(
                card=card,
                report=report,
                channel=channel,
                status=NotificationEvent.Status.FAILED,
                message=message,
                error_message="Canal de notification manquant",
            )
        ]

    recipients = get_recipients_for_channel(card, channel)
    if not recipients:
        return [
            NotificationEvent.objects.create(
                card=card,
                report=report,
                channel=channel,
                status=NotificationEvent.Status.FAILED,
                message=message,
                error_message="Destinataire manquant",
            )
        ]

    events = []
    for recipient in recipients:
        resolved_status = status or NotificationEvent.Status.QUEUED
        event = NotificationEvent.objects.create(
            card=card,
            report=report,
            channel=channel,
            status=resolved_status,
            message=message,
            recipient=recipient,
        )
        try:
            provider, reference = dispatch_notification(channel, recipient, message)
            event.status = NotificationEvent.Status.SENT
            event.sent_at = timezone.now()
            event.provider = provider
            event.provider_reference = reference or ""
        except NotificationError as exc:
            event.status = NotificationEvent.Status.FAILED
            event.error_message = str(exc)
        except Exception as exc:
            event.status = NotificationEvent.Status.FAILED
            event.error_message = str(exc)
        event.save(
            update_fields=[
                "status",
                "sent_at",
                "provider",
                "provider_reference",
                "error_message",
            ]
        )
        events.append(event)
    return events


class NotificationError(Exception):
    pass


def get_recipients_for_channel(card, channel):
    if channel == Card.NotificationChannel.EMAIL:
        return [card.guardian_email] if card.guardian_email else []
    recipients = [card.guardian_phone]
    if card.secondary_guardian_phone:
        recipients.append(card.secondary_guardian_phone)
    return [recipient for recipient in recipients if recipient]


def dispatch_notification(channel, recipient, message):
    if channel == Card.NotificationChannel.EMAIL:
        return send_email_notification(recipient, message)

    provider = settings.FM_NOTIFICATIONS_PROVIDER
    if provider == "twilio":
        return send_twilio_notification(channel, recipient, message)
    if provider == "orange_ci":
        if channel != Card.NotificationChannel.SMS:
            raise NotificationError("Orange CI supporte uniquement le SMS")
        return send_orange_sms_notification(recipient, message)
    if provider == "mtn_ci":
        if channel != Card.NotificationChannel.SMS:
            raise NotificationError("MTN CI supporte uniquement le SMS")
        return send_mtn_sms_notification(recipient, message)
    if provider == "whatsapp_cloud":
        if channel != Card.NotificationChannel.WHATSAPP:
            raise NotificationError("WhatsApp Cloud nécessite le canal WhatsApp")
        return send_whatsapp_cloud_notification(recipient, message)
    if provider == "dummy":
        return "dummy", f"dummy-{uuid.uuid4().hex[:8]}"
    raise NotificationError("Provider de notification non configuré")


def send_email_notification(recipient, message):
    if not recipient:
        raise NotificationError("Adresse email manquante")
    try:
        sent = send_mail(
            "Alerte FMCard",
            message,
            settings.DEFAULT_FROM_EMAIL,
            [recipient],
            fail_silently=False,
        )
    except Exception as exc:
        raise NotificationError(str(exc)) from exc
    if not sent:
        raise NotificationError("Envoi email échoué")
    return "email", ""


def notify_backoffice(card, message):
    recipient = settings.FM_BACKOFFICE_EMAIL
    if not recipient:
        return NotificationEvent.objects.create(
            card=card,
            channel=Card.NotificationChannel.EMAIL,
            status=NotificationEvent.Status.FAILED,
            message=message,
            error_message="Email back-office manquant",
        )
    event = NotificationEvent.objects.create(
        card=card,
        channel=Card.NotificationChannel.EMAIL,
        status=NotificationEvent.Status.QUEUED,
        message=message,
        recipient=recipient,
    )
    try:
        provider, reference = send_email_notification(recipient, message)
        event.status = NotificationEvent.Status.SENT
        event.sent_at = timezone.now()
        event.provider = provider
        event.provider_reference = reference
    except NotificationError as exc:
        event.status = NotificationEvent.Status.FAILED
        event.error_message = str(exc)
    event.save(
        update_fields=[
            "status",
            "sent_at",
            "provider",
            "provider_reference",
            "error_message",
        ]
    )
    return event


def send_twilio_notification(channel, recipient, message):
    try:
        from twilio.rest import Client
    except ImportError as exc:
        raise NotificationError("SDK Twilio manquant") from exc

    account_sid = settings.TWILIO_ACCOUNT_SID
    auth_token = settings.TWILIO_AUTH_TOKEN
    sms_from = settings.TWILIO_SMS_FROM
    whatsapp_from = settings.TWILIO_WHATSAPP_FROM

    if not account_sid or not auth_token:
        raise NotificationError("Identifiants Twilio manquants")

    if channel == Card.NotificationChannel.WHATSAPP:
        if not whatsapp_from:
            raise NotificationError("Numéro WhatsApp Twilio manquant")
        from_number = whatsapp_from
        if not recipient.startswith("whatsapp:"):
            recipient = f"whatsapp:{recipient}"
    else:
        if not sms_from:
            raise NotificationError("Numéro SMS Twilio manquant")
        from_number = sms_from

    client = Client(account_sid, auth_token)
    try:
        message_instance = client.messages.create(
            body=message,
            from_=from_number,
            to=recipient,
        )
    except Exception as exc:
        raise NotificationError(str(exc)) from exc
    return "twilio", message_instance.sid


def send_orange_sms_notification(recipient, message):
    client_id = settings.ORANGE_SMS_CLIENT_ID
    client_secret = settings.ORANGE_SMS_CLIENT_SECRET
    sender = settings.ORANGE_SMS_SENDER
    auth_url = settings.ORANGE_SMS_AUTH_URL
    send_url_template = settings.ORANGE_SMS_SEND_URL

    if not (client_id and client_secret and sender):
        raise NotificationError("Configuration Orange CI incomplète")

    token = fetch_orange_access_token(auth_url, client_id, client_secret)
    send_url = send_url_template.format(sender=sender)

    payload = {
        "outboundSMSMessageRequest": {
            "address": f"tel:{recipient}",
            "senderAddress": f"tel:{sender}",
            "outboundSMSTextMessage": {"message": message},
        }
    }
    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json",
    }
    response_data = http_post_json(send_url, payload, headers)
    reference = response_data.get("resourceReference") if isinstance(response_data, dict) else ""
    return "orange_ci", reference


def fetch_orange_access_token(auth_url, client_id, client_secret):
    credentials = f"{client_id}:{client_secret}".encode("utf-8")
    token_header = base64.b64encode(credentials).decode("utf-8")
    data = parse.urlencode({"grant_type": "client_credentials"}).encode("utf-8")
    headers = {"Authorization": f"Basic {token_header}"}
    response_data = http_post_raw(auth_url, data, headers)
    token = response_data.get("access_token") if isinstance(response_data, dict) else None
    if not token:
        raise NotificationError("Token Orange CI introuvable")
    return token


def send_mtn_sms_notification(recipient, message):
    endpoint = settings.MTN_SMS_ENDPOINT
    api_key = settings.MTN_SMS_API_KEY
    sender = settings.MTN_SMS_SENDER
    if not (endpoint and api_key and sender):
        raise NotificationError("Configuration MTN CI incomplète")
    payload = {"to": recipient, "message": message, "sender": sender}
    headers = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}
    response_data = http_post_json(endpoint, payload, headers)
    reference = response_data.get("reference") if isinstance(response_data, dict) else ""
    return "mtn_ci", reference


def send_whatsapp_cloud_notification(recipient, message):
    token = settings.WHATSAPP_CLOUD_TOKEN
    phone_id = settings.WHATSAPP_CLOUD_PHONE_ID
    api_url = settings.WHATSAPP_CLOUD_API_URL
    if not (token and phone_id):
        raise NotificationError("Configuration WhatsApp Cloud incomplète")
    url = api_url.format(phone_id=phone_id)
    payload = {
        "messaging_product": "whatsapp",
        "to": recipient,
        "type": "text",
        "text": {"body": message},
    }
    headers = {"Authorization": f"Bearer {token}", "Content-Type": "application/json"}
    response_data = http_post_json(url, payload, headers)
    reference = response_data.get("messages", [{}])[0].get("id") if isinstance(response_data, dict) else ""
    return "whatsapp_cloud", reference


def http_post_json(url, payload, headers=None):
    data = json.dumps(payload).encode("utf-8")
    response = http_post_raw(url, data, headers or {"Content-Type": "application/json"})
    return response


def http_post_raw(url, data, headers):
    if not url:
        raise NotificationError("Endpoint de notification manquant")
    request_obj = request.Request(url, data=data, headers=headers, method="POST")
    try:
        with request.urlopen(request_obj, timeout=10) as response:
            body = response.read().decode("utf-8")
    except Exception as exc:
        raise NotificationError(str(exc)) from exc
    if not body:
        return {}
    try:
        return json.loads(body)
    except json.JSONDecodeError:
        return {"response": body}
