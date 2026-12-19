from django.urls import path

from .views import CategoryListCreateView, EventDetailView, EventListCreateView

app_name = "events"

urlpatterns = [
    path("categories/", CategoryListCreateView.as_view(), name="category-list-create"),
    path("events/", EventListCreateView.as_view(), name="event-list-create"),
    path("events/<int:pk>/", EventDetailView.as_view(), name="event-detail"),
]
