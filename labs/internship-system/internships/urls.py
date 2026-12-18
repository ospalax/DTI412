from django.urls import path
from .views import InternshipRequestDetailView, InternshipRequestListCreateView

#app_name = "internships"

urlpatterns = [
    path(
        "internships/",
        InternshipRequestListCreateView.as_view(),
        name="internship-list-create",
    ),
    path(
        "internships/<int:pk>/",
        InternshipRequestDetailView.as_view(),
        name="internship-detail",
    ),
]
