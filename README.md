# FMCard MVP (Django)

MVP du système d'authentification par QR code pour cartes de sécurité enfant.

## Prérequis

- Python 3.10+

## Installation rapide

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python manage.py migrate
python manage.py collectstatic --noinput
python manage.py runserver
```

## Notifications (SMS/WhatsApp/Email)

Par défaut, le système utilise un provider `dummy` (journalisation uniquement).

Variables d'environnement principales :

- `FM_NOTIFICATIONS_PROVIDER` : `dummy` (défaut) ou `twilio`
- `TWILIO_ACCOUNT_SID`, `TWILIO_AUTH_TOKEN`
- `TWILIO_SMS_FROM` (SMS) ou `TWILIO_WHATSAPP_FROM` (WhatsApp)
- `DJANGO_DEFAULT_FROM_EMAIL`, `DJANGO_EMAIL_BACKEND` (email)

Providers locaux (Côte d'Ivoire) :

- Orange CI (SMS) :
  - `FM_NOTIFICATIONS_PROVIDER=orange_ci`
  - `ORANGE_SMS_CLIENT_ID`, `ORANGE_SMS_CLIENT_SECRET`
  - `ORANGE_SMS_SENDER` (ex: `+2250700000000`)
  - `ORANGE_SMS_AUTH_URL`, `ORANGE_SMS_SEND_URL` (optionnel)
- MTN CI (SMS) :
  - `FM_NOTIFICATIONS_PROVIDER=mtn_ci`
  - `MTN_SMS_ENDPOINT`, `MTN_SMS_API_KEY`, `MTN_SMS_SENDER`
- WhatsApp Cloud :
  - `FM_NOTIFICATIONS_PROVIDER=whatsapp_cloud`
  - `WHATSAPP_CLOUD_TOKEN`, `WHATSAPP_CLOUD_PHONE_ID`

## Endpoints MVP

- `POST /cards/generate/` : crée une carte et renvoie le QR code (data URL).
- `GET /cards/<uuid>/` : récupère les infos enfant (ajouter `?pin=XXXX` pour infos tuteur si PIN).
- `GET /cards/<uuid>/view/` : portail web (affichage mobile-first).
- `PUT /cards/<uuid>/` : met à jour les informations de la carte.
- `DELETE /cards/<uuid>/` : désactive la carte (status `inactive`).
- `POST /cards/<uuid>/report/` : enregistre un signalement d'urgence.
- `POST /cards/<uuid>/report/portal/` : formulaire web de signalement.
- `GET /cards/portal/` : formulaire d'accès rapide (UUID + PIN).
- `GET /cards/schools/` : gestion des écoles (CRUD).
- `GET /cards/cards/` : gestion des cartes (liste + filtres).
- `POST /cards/cards/<uuid>/status/<status>/` : mise à jour statut (active/inactive/lost).
- `POST /cards/cards/<uuid>/archive/` : archivage (soft delete).
- `POST /cards/cards/<uuid>/restore/` : restauration carte.
- `POST /cards/cards/<uuid>/reactivation/` : demande de réactivation (portail).
- `GET /cards/reactivations/` : suivi des demandes de réactivation.
- `GET /cards/consents/` : workflow de consentements.
- `GET /cards/notifications/` : suivi des notifications.
- `GET /cards/export/cards/` : export CSV des cartes.
- `GET /cards/export/notifications/` : export CSV des notifications.
- `GET /cards/export/reports/` : export CSV des signalements.
- `GET /cards/export/schools/` : export CSV des écoles.

## Exemple de payload création

```json
{
  "plan": "premium",
  "child_last_name": "Dupont",
  "child_first_name": "Lina",
  "child_age": 7,
  "school_name": "École Pasteur",
  "class_level": "CE1",
  "teacher_name": "Mme Martin",
  "school_contact_phone": "+225 07 00 00 00 00",
  "preferred_language": "Français",
  "child_blood_type": "O+",
  "child_allergies": "Arachides",
  "guardian_last_name": "Dupont",
  "guardian_first_name": "Julien",
  "guardian_phone": "+33 6 00 00 00 00",
  "guardian_email": "parent@example.com",
  "guardian_job": "Infirmier",
  "guardian_address": "12 rue des Lilas, Lyon",
  "emergency_phone": "+33 1 23 45 67 89",
  "secondary_guardian_name": "Aminata Dupont",
  "secondary_guardian_phone": "+225 05 00 00 00 00",
  "notification_channel": "sms",
  "consent_confirmed": true,
  "authorized_pickup": "Mme Kone, M. Koffi",
  "incident_instructions": "Contacter la famille avant tout déplacement.",
  "access_pin": "1234"
}
```
