from rest_framework import generics
from accounts.models import InternshipRequest
from .serializers import InternshipRequestSerializer


class InternshipRequestListCreateView(generics.ListCreateAPIView):
    serializer_class = InternshipRequestSerializer

    def get_queryset(self):
        queryset = InternshipRequest.objects.select_related("student").prefetch_related(
            "student__groups"
        )
        status_param = self.request.query_params.get("status")
        if status_param:
            queryset = queryset.filter(status__iexact=status_param)
        return queryset

    def perform_create(self, serializer):
        serializer.save(student=self.request.user)


class InternshipRequestDetailView(generics.RetrieveUpdateDestroyAPIView):
    queryset = InternshipRequest.objects.select_related("student").prefetch_related(
        "student__groups"
    )
    serializer_class = InternshipRequestSerializer