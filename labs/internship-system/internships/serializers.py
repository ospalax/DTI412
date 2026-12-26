from django.contrib.auth import get_user_model
from rest_framework import serializers
from accounts.models import InternshipRequest, StudentProfile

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


class StudentProfileSerializer(serializers.ModelSerializer):
    user = serializers.PrimaryKeyRelatedField(queryset=User.objects.all())
    full_name = serializers.SerializerMethodField(read_only=True)
    email = serializers.EmailField(source="user.email", read_only=True)

    class Meta:
        model = StudentProfile
        fields = ["id", "user", "student_id", "full_name", "email", "gpa", "major"]

    def get_full_name(self, obj):
        return obj.user.get_full_name() or obj.user.username

    def validate_gpa(self, value):
        if value < 2.00:
            raise serializers.ValidationError(
                "GPA must be at least 2.00 to apply for an internship."
            )
        return value


class InternshipRequestSerializer(serializers.ModelSerializer):
    student = StudentSummarySerializer(read_only=True)
    student_detail = serializers.SerializerMethodField(read_only=True)

    class Meta:
        model = InternshipRequest
        fields = [
            "id",
            "student",
            "student_detail",
            "company_name",
            "position",
            "start_date",
            "end_date",
            "status",
        ]
        read_only_fields = ["id", "student", "student_detail", "status"]

    def get_student_detail(self, obj):
        profile = getattr(obj.student, "student_profile", None)
        if not profile:
            return None
        return StudentProfileSerializer(profile).data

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
