from django.db.models import F, Q
from rest_framework import generics, permissions

from .models import Category, Event
from .serializers import CategorySerializer, EventSerializer


class CategoryListCreateView(generics.ListCreateAPIView):
    queryset = Category.objects.all()
    serializer_class = CategorySerializer
    permission_classes = [permissions.IsAuthenticatedOrReadOnly]


class EventListCreateView(generics.ListCreateAPIView):
    serializer_class = EventSerializer
    permission_classes = [permissions.IsAuthenticatedOrReadOnly]
    filterset_fields = ["is_active", "category__slug"]
    search_fields = ["title", "description", "organizer__email"]
    ordering_fields = ["start_time", "price", "registered_count", "created_at"]

    def get_queryset(self):
        qs = Event.objects.active_events_optimized() if self.request.query_params.get("active_only") == "true" else (
            Event.objects.select_related("category", "organizer").prefetch_related("attendees")
        )
        if self.request.query_params.get("affordable_or_web_dev") == "true":
            qs = qs.filter(Q(price__lt=50.00) | Q(category__slug="web-dev"))
        if self.request.query_params.get("over_capacity") == "true":
            qs = qs.filter(registered_count__gt=F("max_capacity"))
        return qs

    def perform_create(self, serializer):
        organizer = serializer.validated_data.get("organizer") or self.request.user
        serializer.save(organizer=organizer)


class EventDetailView(generics.RetrieveUpdateDestroyAPIView):
    queryset = Event.objects.select_related("category", "organizer").prefetch_related("attendees")
    serializer_class = EventSerializer
    permission_classes = [permissions.IsAuthenticatedOrReadOnly]
