import csv
from datetime import timedelta
from decimal import Decimal, InvalidOperation
from urllib.parse import urlencode

from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework import status
from django.db.models import Count, Q
from django.db.models.functions import TruncDate
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse, reverse_lazy
from django.utils import timezone
from django.views import View
from django.views.decorators.http import require_POST
from django.views.generic import CreateView, DeleteView, ListView, UpdateView

from .forms import ReactivationRequestForm, SchoolForm
from .models import (
    Card,
    CardReport,
    ConsentRequest,
    NotificationEvent,
    ReactivationRequest,
    School,
)
from .serializers import CardCreateSerializer, CardDetailSerializer, CardReportSerializer
from .services import (
    build_qr_payload,
    create_notification_event,
    generate_qr_code,
    notify_backoffice,
)


def build_portal_url(card_uuid, pin=None, report=None):
    url = reverse("cards:portal", kwargs={"card_uuid": card_uuid})
    params = {}
    if pin:
        params["pin"] = pin
    if report:
        params["report"] = report
    if params:
        return f"{url}?{urlencode(params)}"
    return url


def calculate_percentage(part, whole):
    if not whole:
        return 0
    return int((part / whole) * 100)


def build_weekly_series(queryset, date_field, days=7):
    today = timezone.localdate()
    start_date = today - timedelta(days=days - 1)
    counts = (
        queryset.filter(**{f"{date_field}__date__gte": start_date})
        .annotate(day=TruncDate(date_field))
        .values("day")
        .annotate(total=Count("pk"))
    )
    totals = {item["day"]: item["total"] for item in counts}
    max_value = max(totals.values(), default=0)
    series = []
    for offset in range(days):
        day = start_date + timedelta(days=offset)
        count = totals.get(day, 0)
        percent = calculate_percentage(count, max_value) if max_value else 0
        series.append({"label": day.strftime("%d %b"), "count": count, "percent": percent})
    return series


class DashboardView(View):
    def get(self, request):
        today = timezone.localdate()
        range_param = request.GET.get("range", "7")
        try:
            range_days = int(range_param)
        except (TypeError, ValueError):
            range_days = 7
        if range_days not in {7, 30, 90}:
            range_days = 7
        range_label = f"{range_days} derniers jours"
        period_start = today - timedelta(days=range_days - 1)

        cards_queryset = Card.objects.filter(is_archived=False)
        total_cards = cards_queryset.count()
        status_counts = {
            item["status"]: item["total"]
            for item in cards_queryset.values("status").annotate(total=Count("status"))
        }
        plan_counts = {
            item["plan"]: item["total"]
            for item in cards_queryset.values("plan").annotate(total=Count("plan"))
        }
        active_cards = status_counts.get(Card.Status.ACTIVE, 0)
        inactive_cards = status_counts.get(Card.Status.INACTIVE, 0)
        lost_cards = status_counts.get(Card.Status.LOST, 0)
        protected_cards = cards_queryset.exclude(access_pin_hash="").count()
        archived_cards = Card.objects.filter(is_archived=True).count()
        basic_cards = plan_counts.get(Card.Plan.BASIC, 0)
        premium_cards = plan_counts.get(Card.Plan.PREMIUM, 0)
        gold_cards = plan_counts.get(Card.Plan.GOLD, 0)

        total_reports = CardReport.objects.count()
        reports_today = CardReport.objects.filter(created_at__date=today).count()
        reports_period = CardReport.objects.filter(created_at__date__gte=period_start).count()

        cards_today = cards_queryset.filter(created_at__date=today).count()
        cards_period = cards_queryset.filter(created_at__date__gte=period_start).count()
        cards_with_reports = cards_queryset.filter(reports__isnull=False).distinct().count()

        recent_cards = cards_queryset.order_by("-created_at")[:8]
        recent_reports = CardReport.objects.select_related("card").order_by("-created_at")[:6]

        top_schools = (
            cards_queryset.values("school_name")
            .annotate(total=Count("uuid"))
            .order_by("-total", "school_name")[:5]
        )
        pending_consents = ConsentRequest.objects.filter(
            status=ConsentRequest.Status.PENDING
        ).select_related("card")[:5]
        pending_consent_count = ConsentRequest.objects.filter(
            status=ConsentRequest.Status.PENDING
        ).count()
        pending_reactivations = ReactivationRequest.objects.filter(
            status=ReactivationRequest.Status.PENDING
        ).select_related("card")[:5]
        pending_reactivation_count = ReactivationRequest.objects.filter(
            status=ReactivationRequest.Status.PENDING
        ).count()
        notification_stats = NotificationEvent.objects.values("status").annotate(total=Count("status"))
        notification_counts = {item["status"]: item["total"] for item in notification_stats}
        queued_notifications = notification_counts.get(NotificationEvent.Status.QUEUED, 0)
        failed_notifications = notification_counts.get(NotificationEvent.Status.FAILED, 0)
        recent_notifications = NotificationEvent.objects.select_related("card").order_by("-created_at")[:6]
        status_chart = [
            {"label": "Actives", "value": active_cards},
            {"label": "Inactives", "value": inactive_cards},
            {"label": "Perdues", "value": lost_cards},
        ]
        top_schools_chart = [
            {"label": school["school_name"], "value": school["total"]}
            for school in top_schools
        ]

        context = {
            "total_cards": total_cards,
            "active_cards": active_cards,
            "inactive_cards": inactive_cards,
            "lost_cards": lost_cards,
            "archived_cards": archived_cards,
            "basic_cards": basic_cards,
            "premium_cards": premium_cards,
            "gold_cards": gold_cards,
            "protected_cards": protected_cards,
            "total_reports": total_reports,
            "reports_today": reports_today,
            "reports_period": reports_period,
            "cards_today": cards_today,
            "cards_period": cards_period,
            "cards_with_reports": cards_with_reports,
            "active_rate": calculate_percentage(active_cards, total_cards),
            "report_rate": calculate_percentage(cards_with_reports, total_cards),
            "protected_rate": calculate_percentage(protected_cards, total_cards),
            "range_days": range_days,
            "range_label": range_label,
            "range_options": [
                {"value": 7, "label": "7j"},
                {"value": 30, "label": "30j"},
                {"value": 90, "label": "90j"},
            ],
            "cards_series": build_weekly_series(cards_queryset, "created_at", days=range_days),
            "reports_series": build_weekly_series(CardReport.objects.all(), "created_at", days=range_days),
            "recent_cards": recent_cards,
            "recent_reports": recent_reports,
            "top_schools": top_schools,
            "status_chart": status_chart,
            "top_schools_chart": top_schools_chart,
            "pending_consents": pending_consents,
            "pending_consent_count": pending_consent_count,
            "pending_reactivations": pending_reactivations,
            "pending_reactivation_count": pending_reactivation_count,
            "queued_notifications": queued_notifications,
            "failed_notifications": failed_notifications,
            "recent_notifications": recent_notifications,
        }
        return render(request, "cards/root.html", context)


class SchoolListView(ListView):
    model = School
    template_name = "cards/schools/list.html"
    context_object_name = "schools"
    paginate_by = 20

    def get_queryset(self):
        queryset = super().get_queryset().order_by("name")
        query = self.request.GET.get("q", "").strip()
        if query:
            queryset = queryset.filter(
                Q(name__icontains=query) | Q(city__icontains=query) | Q(region__icontains=query)
            )
        return queryset

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["total_schools"] = School.objects.count()
        context["active_schools"] = School.objects.filter(is_active=True).count()
        context["query"] = self.request.GET.get("q", "")
        return context


class SchoolCreateView(CreateView):
    model = School
    form_class = SchoolForm
    template_name = "cards/schools/form.html"
    success_url = reverse_lazy("cards:schools")


class SchoolUpdateView(UpdateView):
    model = School
    form_class = SchoolForm
    template_name = "cards/schools/form.html"
    success_url = reverse_lazy("cards:schools")


class SchoolDeleteView(DeleteView):
    model = School
    template_name = "cards/schools/confirm_delete.html"
    success_url = reverse_lazy("cards:schools")


class ConsentListView(ListView):
    model = ConsentRequest
    template_name = "cards/consents/list.html"
    context_object_name = "consents"
    paginate_by = 20

    def get_queryset(self):
        queryset = super().get_queryset().select_related("card").order_by("-requested_at")
        status = self.request.GET.get("status")
        if status in {choice[0] for choice in ConsentRequest.Status.choices}:
            queryset = queryset.filter(status=status)
        return queryset

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["pending_count"] = ConsentRequest.objects.filter(
            status=ConsentRequest.Status.PENDING
        ).count()
        context["approved_count"] = ConsentRequest.objects.filter(
            status=ConsentRequest.Status.APPROVED
        ).count()
        context["rejected_count"] = ConsentRequest.objects.filter(
            status=ConsentRequest.Status.REJECTED
        ).count()
        context["status_filter"] = self.request.GET.get("status", "")
        return context


class NotificationListView(ListView):
    model = NotificationEvent
    template_name = "cards/notifications/list.html"
    context_object_name = "notifications"
    paginate_by = 20

    def get_queryset(self):
        queryset = super().get_queryset().select_related("card").order_by("-created_at")
        status = self.request.GET.get("status")
        if status in {choice[0] for choice in NotificationEvent.Status.choices}:
            queryset = queryset.filter(status=status)
        return queryset

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["queued_count"] = NotificationEvent.objects.filter(
            status=NotificationEvent.Status.QUEUED
        ).count()
        context["sent_count"] = NotificationEvent.objects.filter(
            status=NotificationEvent.Status.SENT
        ).count()
        context["failed_count"] = NotificationEvent.objects.filter(
            status=NotificationEvent.Status.FAILED
        ).count()
        context["status_filter"] = self.request.GET.get("status", "")
        return context


class CardListView(ListView):
    model = Card
    template_name = "cards/cards/list.html"
    context_object_name = "cards"
    paginate_by = 20

    def get_queryset(self):
        queryset = super().get_queryset().order_by("-created_at")
        query = self.request.GET.get("q", "").strip()
        status = self.request.GET.get("status", "")
        plan = self.request.GET.get("plan", "")
        archived = self.request.GET.get("archived", "0")
        if archived == "1":
            queryset = queryset.filter(is_archived=True)
        elif archived != "all":
            queryset = queryset.filter(is_archived=False)
        if query:
            queryset = queryset.filter(
                Q(child_last_name__icontains=query)
                | Q(child_first_name__icontains=query)
                | Q(guardian_last_name__icontains=query)
                | Q(school_name__icontains=query)
                | Q(uuid__icontains=query)
            )
        if status in {choice[0] for choice in Card.Status.choices}:
            queryset = queryset.filter(status=status)
        if plan in {choice[0] for choice in Card.Plan.choices}:
            queryset = queryset.filter(plan=plan)
        return queryset

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        base_cards = Card.objects.filter(is_archived=False)
        context["total_cards"] = base_cards.count()
        context["active_cards"] = base_cards.filter(status=Card.Status.ACTIVE).count()
        context["inactive_cards"] = base_cards.filter(status=Card.Status.INACTIVE).count()
        context["lost_cards"] = base_cards.filter(status=Card.Status.LOST).count()
        context["archived_cards"] = Card.objects.filter(is_archived=True).count()
        context["plan_filter"] = self.request.GET.get("plan", "")
        context["status_filter"] = self.request.GET.get("status", "")
        context["archived_filter"] = self.request.GET.get("archived", "0")
        context["query"] = self.request.GET.get("q", "")
        return context


@require_POST
def update_card_status(request, card_uuid, status):
    card = get_object_or_404(Card, uuid=card_uuid)
    allowed_statuses = {choice[0] for choice in Card.Status.choices}
    if status not in allowed_statuses:
        return redirect(request.POST.get("next") or "cards:cards")
    card.status = status
    card.save(update_fields=["status", "updated_at"])
    return redirect(request.POST.get("next") or "cards:cards")


@require_POST
def archive_card(request, card_uuid):
    card = get_object_or_404(Card, uuid=card_uuid)
    card.is_archived = True
    card.archived_at = timezone.now()
    card.status = Card.Status.INACTIVE
    card.save(update_fields=["is_archived", "archived_at", "status", "updated_at"])
    return redirect(request.POST.get("next") or "cards:cards")


@require_POST
def restore_card(request, card_uuid):
    card = get_object_or_404(Card, uuid=card_uuid)
    card.is_archived = False
    card.archived_at = None
    card.status = Card.Status.ACTIVE
    card.save(update_fields=["is_archived", "archived_at", "status", "updated_at"])
    return redirect(request.POST.get("next") or "cards:cards")


@require_POST
def request_reactivation(request, card_uuid):
    card = get_object_or_404(Card, uuid=card_uuid, is_archived=True)
    form = ReactivationRequestForm(request.POST)
    if form.is_valid():
        reactivation = form.save(commit=False)
        reactivation.card = card
        reactivation.status = ReactivationRequest.Status.PENDING
        reactivation.save()
        notify_backoffice(
            card,
            message=(
                f"Demande de réactivation pour {card.child_first_name} {card.child_last_name}. "
                f"Contact: {reactivation.requester_name} {reactivation.requester_phone}"
            ),
        )
        return redirect(f"{reverse('cards:portal', kwargs={'card_uuid': card_uuid})}?requested=1")
    return render(
        request,
        "cards/archived.html",
        {
            "card_uuid": card_uuid,
            "reactivation_form": form,
            "requested": False,
        },
    )


class ReactivationListView(ListView):
    model = ReactivationRequest
    template_name = "cards/reactivations/list.html"
    context_object_name = "reactivations"
    paginate_by = 20

    def get_queryset(self):
        queryset = super().get_queryset().select_related("card").order_by("-created_at")
        status = self.request.GET.get("status")
        if status in {choice[0] for choice in ReactivationRequest.Status.choices}:
            queryset = queryset.filter(status=status)
        return queryset

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["pending_count"] = ReactivationRequest.objects.filter(
            status=ReactivationRequest.Status.PENDING
        ).count()
        context["approved_count"] = ReactivationRequest.objects.filter(
            status=ReactivationRequest.Status.APPROVED
        ).count()
        context["rejected_count"] = ReactivationRequest.objects.filter(
            status=ReactivationRequest.Status.REJECTED
        ).count()
        context["status_filter"] = self.request.GET.get("status", "")
        return context


@require_POST
def approve_reactivation(request, pk):
    reactivation = get_object_or_404(ReactivationRequest, pk=pk)
    reactivation.status = ReactivationRequest.Status.APPROVED
    reactivation.resolved_at = timezone.now()
    reactivation.resolved_by = request.POST.get("resolved_by", "dashboard")
    reactivation.save(update_fields=["status", "resolved_at", "resolved_by"])
    card = reactivation.card
    card.is_archived = False
    card.archived_at = None
    card.status = Card.Status.ACTIVE
    card.save(update_fields=["is_archived", "archived_at", "status", "updated_at"])
    create_notification_event(
        card,
        message=f"Réactivation approuvée pour {card.child_first_name} {card.child_last_name}.",
    )
    return redirect(request.POST.get("next") or "cards:reactivations")


@require_POST
def reject_reactivation(request, pk):
    reactivation = get_object_or_404(ReactivationRequest, pk=pk)
    reactivation.status = ReactivationRequest.Status.REJECTED
    reactivation.resolved_at = timezone.now()
    reactivation.resolved_by = request.POST.get("resolved_by", "dashboard")
    reactivation.save(update_fields=["status", "resolved_at", "resolved_by"])
    card = reactivation.card
    create_notification_event(
        card,
        message=f"Réactivation refusée pour {card.child_first_name} {card.child_last_name}.",
    )
    return redirect(request.POST.get("next") or "cards:reactivations")


@require_POST
def approve_consent(request, pk):
    consent = get_object_or_404(ConsentRequest, pk=pk)
    consent.status = ConsentRequest.Status.APPROVED
    consent.decided_at = timezone.now()
    consent.decided_by = request.POST.get("decided_by", "dashboard")
    consent.save(update_fields=["status", "decided_at", "decided_by"])
    consent.card.consent_confirmed = True
    consent.card.save(update_fields=["consent_confirmed", "updated_at"])
    create_notification_event(
        consent.card,
        message=f"Consentement approuvé pour {consent.card.child_first_name} {consent.card.child_last_name}.",
    )
    return redirect(request.POST.get("next") or "cards:consents")


@require_POST
def reject_consent(request, pk):
    consent = get_object_or_404(ConsentRequest, pk=pk)
    consent.status = ConsentRequest.Status.REJECTED
    consent.decided_at = timezone.now()
    consent.decided_by = request.POST.get("decided_by", "dashboard")
    consent.save(update_fields=["status", "decided_at", "decided_by"])
    consent.card.consent_confirmed = False
    consent.card.save(update_fields=["consent_confirmed", "updated_at"])
    create_notification_event(
        consent.card,
        message=f"Consentement rejeté pour {consent.card.child_first_name} {consent.card.child_last_name}.",
    )
    return redirect(request.POST.get("next") or "cards:consents")


def export_cards_csv(request):
    response = HttpResponse(content_type="text/csv")
    response["Content-Disposition"] = 'attachment; filename="fmcard_cartes.csv"'
    writer = csv.writer(response)
    writer.writerow(
        [
            "uuid",
            "plan",
            "status",
            "child_last_name",
            "child_first_name",
            "child_age",
            "school_name",
            "class_level",
            "teacher_name",
            "school_contact_phone",
            "guardian_last_name",
            "guardian_first_name",
            "guardian_phone",
            "guardian_email",
            "secondary_guardian_name",
            "secondary_guardian_phone",
            "emergency_phone",
            "notification_channel",
            "consent_confirmed",
            "is_archived",
            "archived_at",
            "created_at",
            "updated_at",
        ]
    )
    for card in Card.objects.order_by("created_at"):
        writer.writerow(
            [
                str(card.uuid),
                card.plan,
                card.status,
                card.child_last_name,
                card.child_first_name,
                card.child_age,
                card.school_name,
                card.class_level,
                card.teacher_name,
                card.school_contact_phone,
                card.guardian_last_name,
                card.guardian_first_name,
                card.guardian_phone,
                card.guardian_email,
                card.secondary_guardian_name,
                card.secondary_guardian_phone,
                card.emergency_phone,
                card.notification_channel,
                "yes" if card.consent_confirmed else "no",
                "yes" if card.is_archived else "no",
                card.archived_at.isoformat() if card.archived_at else "",
                card.created_at.isoformat(),
                card.updated_at.isoformat(),
            ]
        )
    return response


def export_reports_csv(request):
    response = HttpResponse(content_type="text/csv")
    response["Content-Disposition"] = 'attachment; filename="fmcard_signalements.csv"'
    writer = csv.writer(response)
    writer.writerow(
        [
            "id",
            "card_uuid",
            "child_name",
            "created_at",
            "location_lat",
            "location_lng",
            "notes",
        ]
    )
    for report in CardReport.objects.select_related("card").order_by("-created_at"):
        writer.writerow(
            [
                report.id,
                str(report.card.uuid),
                f"{report.card.child_first_name} {report.card.child_last_name}",
                report.created_at.isoformat(),
                report.location_lat,
                report.location_lng,
                report.notes,
            ]
        )
    return response


def export_notifications_csv(request):
    response = HttpResponse(content_type="text/csv")
    response["Content-Disposition"] = 'attachment; filename="fmcard_notifications.csv"'
    writer = csv.writer(response)
    writer.writerow(
        [
            "id",
            "card_uuid",
            "child_name",
            "channel",
            "provider",
            "recipient",
            "status",
            "message",
            "error_message",
            "created_at",
            "sent_at",
        ]
    )
    for event in NotificationEvent.objects.select_related("card").order_by("-created_at"):
        writer.writerow(
            [
                event.id,
                str(event.card.uuid),
                f"{event.card.child_first_name} {event.card.child_last_name}",
                event.channel,
                event.provider,
                event.recipient,
                event.status,
                event.message,
                event.error_message,
                event.created_at.isoformat(),
                event.sent_at.isoformat() if event.sent_at else "",
            ]
        )
    return response


def export_schools_csv(request):
    response = HttpResponse(content_type="text/csv")
    response["Content-Disposition"] = 'attachment; filename="fmcard_ecoles.csv"'
    writer = csv.writer(response)
    writer.writerow(
        [
            "id",
            "name",
            "city",
            "region",
            "address",
            "contact_phone",
            "contact_email",
            "principal_name",
            "is_active",
            "created_at",
        ]
    )
    for school in School.objects.order_by("name"):
        writer.writerow(
            [
                school.id,
                school.name,
                school.city,
                school.region,
                school.address,
                school.contact_phone,
                school.contact_email,
                school.principal_name,
                "yes" if school.is_active else "no",
                school.created_at.isoformat(),
            ]
        )
    return response


class PortalHomeView(View):
    def get(self, request):
        card_uuid = request.GET.get("uuid")
        pin = request.GET.get("pin")
        if card_uuid:
            return redirect(build_portal_url(card_uuid, pin=pin))
        return render(request, "cards/home.html")


class CardPortalView(View):
    def get(self, request, card_uuid):
        card = get_object_or_404(Card, uuid=card_uuid)
        if card.is_archived:
            requested = request.GET.get("requested") == "1"
            form = ReactivationRequestForm()
            return render(
                request,
                "cards/archived.html",
                {"card_uuid": card.uuid, "reactivation_form": form, "requested": requested},
            )
        pin = request.GET.get("pin")
        include_guardian = card.check_access_pin(pin)
        pin_failed = bool(pin) and not include_guardian
        report_state = request.GET.get("report")
        reports = card.reports.order_by("-created_at")[:10]
        context = {
            "card": card,
            "include_guardian": include_guardian,
            "pin_failed": pin_failed,
            "is_pin_protected": bool(card.access_pin_hash),
            "pin": pin,
            "report_saved": report_state == "saved",
            "report_error": report_state == "error",
            "reports": reports,
        }
        return render(request, "cards/portal.html", context)


class PortalReportView(View):
    def post(self, request, card_uuid):
        card = get_object_or_404(Card, uuid=card_uuid, is_archived=False)
        pin = request.GET.get("pin")
        notes = request.POST.get("notes", "").strip()
        lat_raw = request.POST.get("location_lat")
        lng_raw = request.POST.get("location_lng")

        location_lat = self._parse_decimal(lat_raw)
        location_lng = self._parse_decimal(lng_raw)
        if (lat_raw or lng_raw) and (location_lat is None or location_lng is None):
            return redirect(build_portal_url(card.uuid, pin=pin, report="error"))

        report = card.reports.create(
            location_lat=location_lat,
            location_lng=location_lng,
            notes=notes,
        )
        create_notification_event(
            card,
            report=report,
            message=f"Signalement portail pour {card.child_first_name} {card.child_last_name}.",
        )
        return redirect(build_portal_url(card.uuid, pin=pin, report="saved"))

    @staticmethod
    def _parse_decimal(value):
        if value in (None, ""):
            return None
        try:
            return Decimal(value)
        except (InvalidOperation, ValueError):
            return None


class CardGenerateView(APIView):
    def post(self, request):
        serializer = CardCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        card = serializer.save()
        qr_payload = build_qr_payload(request, card)
        qr_code = generate_qr_code(qr_payload)
        data = CardDetailSerializer(card, context={"include_guardian": True}).data
        data["qr_payload"] = qr_payload
        data["qr_code"] = qr_code
        return Response(data, status=status.HTTP_201_CREATED)


class CardDetailView(APIView):
    def get(self, request, card_uuid):
        card = get_object_or_404(Card, uuid=card_uuid, is_archived=False)
        pin = request.query_params.get("pin")
        include_guardian = card.check_access_pin(pin)
        data = CardDetailSerializer(card, context={"include_guardian": include_guardian}).data
        return Response(data)

    def put(self, request, card_uuid):
        card = get_object_or_404(Card, uuid=card_uuid)
        serializer = CardCreateSerializer(card, data=request.data)
        serializer.is_valid(raise_exception=True)
        card = serializer.save()
        data = CardDetailSerializer(card, context={"include_guardian": True}).data
        return Response(data)

    def delete(self, request, card_uuid):
        card = get_object_or_404(Card, uuid=card_uuid)
        card.status = Card.Status.INACTIVE
        card.save(update_fields=["status", "updated_at"])
        return Response({"uuid": card.uuid, "status": card.status})


class CardReportView(APIView):
    def post(self, request, card_uuid):
        card = get_object_or_404(Card, uuid=card_uuid, is_archived=False)
        serializer = CardReportSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        report = serializer.save(card=card)
        create_notification_event(
            card,
            report=report,
            message=f"Signalement API pour {card.child_first_name} {card.child_last_name}.",
        )
        return Response(CardReportSerializer(report).data, status=status.HTTP_201_CREATED)
