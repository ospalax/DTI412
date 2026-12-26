from django_filters.rest_framework import DjangoFilterBackend
from rest_framework import filters, status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from accounts.models import InternshipRequest, StudentProfile
from .permissions import IsStudentOrReadOnly
from .serializers import InternshipRequestSerializer, StudentProfileSerializer


class StudentProfileViewSet(viewsets.ModelViewSet):
    queryset = StudentProfile.objects.select_related("user").all()
    serializer_class = StudentProfileSerializer


class InternshipRequestViewSet(viewsets.ModelViewSet):
    serializer_class = InternshipRequestSerializer
    permission_classes = [IsStudentOrReadOnly]
    filter_backends = [DjangoFilterBackend, filters.SearchFilter, filters.OrderingFilter]
    filterset_fields = ["status"]
    search_fields = [
        "company_name",
        "position",
        "student__username",
        "student__student_profile__student_id",
    ]
    ordering_fields = ["created_at", "start_date", "status"]

    def get_queryset(self):
        queryset = InternshipRequest.objects.select_related(
            "student",
            "student__student_profile",
        ).prefetch_related("student__groups")
        status_param = self.request.query_params.get("status")
        if status_param:
            queryset = queryset.filter(status__iexact=status_param)
        return queryset

    def perform_create(self, serializer):
        serializer.save(student=self.request.user)

    @action(detail=True, methods=["post"], url_path="approve")
    def approve_request(self, request, pk=None):
        internship_req = self.get_object()
        internship_req.status = "Approved"
        internship_req.save(update_fields=["status"])
        serializer = self.get_serializer(internship_req)
        return Response(
            {
                "message": "Internship request successfully approved.",
                "data": serializer.data,
            },
            status=status.HTTP_200_OK,
        )

    @action(detail=True, methods=["post"], url_path="reject")
    def reject_request(self, request, pk=None):
        internship_req = self.get_object()
        internship_req.status = "Rejected"
        internship_req.save(update_fields=["status"])
        serializer = self.get_serializer(internship_req)
        return Response(
            {
                "message": "Internship request successfully rejected.",
                "data": serializer.data,
            },
            status=status.HTTP_200_OK,
        )
