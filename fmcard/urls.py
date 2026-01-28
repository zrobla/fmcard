from django.contrib import admin
from django.urls import include, path

from cards.views import DashboardView

urlpatterns = [
    path("", DashboardView.as_view(), name="root"),
    path("admin/", admin.site.urls),
    path("cards/", include("cards.urls")),
]
