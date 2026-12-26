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


class NestedStudentProfileWriteSerializer(serializers.Serializer):
    """Writable nested profile payload for creating/updating StudentProfile inside requests."""

    student_id = serializers.CharField(max_length=20, required=False)
    gpa = serializers.DecimalField(max_digits=3, decimal_places=2, required=False)
    major = serializers.CharField(max_length=100, required=False)

    def validate_gpa(self, value):
        if value < 2.00:
            raise serializers.ValidationError(
                "GPA must be at least 2.00 to apply for an internship."
            )
        return value


class InternshipRequestSerializer(serializers.ModelSerializer):
    student = StudentSummarySerializer(read_only=True)
    student_detail = serializers.SerializerMethodField(read_only=True)
    student_profile = NestedStudentProfileWriteSerializer(write_only=True, required=False)

    class Meta:
        model = InternshipRequest
        fields = [
            "id",
            "student",
            "student_detail",
            "student_profile",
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

    def _upsert_student_profile(self, user, profile_data):
        if not profile_data or not user:
            return
        profile = getattr(user, "student_profile", None)
        if profile:
            for attr, val in profile_data.items():
                setattr(profile, attr, val)
            profile.save()
        else:
            defaults = {
                "student_id": profile_data.get("student_id") or getattr(user, "student_id", None) or f"USER-{user.pk}",
                "gpa": profile_data.get("gpa", "2.00"),
                "major": profile_data.get("major") or getattr(user, "faculty", None) or "General",
            }
            defaults.update(profile_data)
            StudentProfile.objects.create(user=user, **defaults)

    def create(self, validated_data):
        profile_data = validated_data.pop("student_profile", None)
        instance = super().create(validated_data)
        self._upsert_student_profile(instance.student, profile_data)
        return instance

    def update(self, instance, validated_data):
        profile_data = validated_data.pop("student_profile", None)
        instance = super().update(instance, validated_data)
        self._upsert_student_profile(instance.student, profile_data)
        return instance
