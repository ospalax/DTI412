from django.contrib.auth import get_user_model
from rest_framework import serializers
from accounts.models import InternshipRequest

User = get_user_model()


class StudentSummarySerializer(serializers.ModelSerializer):
    role = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = ["id", "username", "email", "role"]
        read_only_fields = ["id", "username", "email", "role"]

    def get_role(self, obj):
        group = obj.groups.first()
        return group.name if group else None


class InternshipRequestSerializer(serializers.ModelSerializer):
    student = StudentSummarySerializer(read_only=True)

    class Meta:
        model = InternshipRequest
        fields = [
            "id",
            "student",
            "company_name",
            "position",
            "start_date",
            "end_date",
            "status",
        ]
        read_only_fields = ["id", "student", "status"]

    def validate(self, attrs):
        start_date = attrs.get(
            "start_date",
            getattr(self.instance, "start_date", None),
        )
        end_date = attrs.get(
            "end_date",
            getattr(self.instance, "end_date", None),
        )

        if start_date and end_date and start_date >= end_date:
            raise serializers.ValidationError(
                {"end_date": "end_date must be later than start_date."}
            )
        return attrs