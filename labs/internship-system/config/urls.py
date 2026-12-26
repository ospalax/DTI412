from django.contrib import admin
from django.urls import include, path
from django.views.generic import RedirectView

urlpatterns = [
    path("admin/", admin.site.urls),
    path("", RedirectView.as_view(url="/dashboard/", permanent=False)),
    path("", include("accounts.urls")),
    path("api/v1/", include("internships.urls")),
    path("api-auth/", include("rest_framework.urls")),  # DRF Browsable API Login
]