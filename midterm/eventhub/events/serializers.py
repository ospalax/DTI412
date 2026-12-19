from django.contrib.auth import get_user_model
from rest_framework import serializers

from .models import Category, Event

User = get_user_model()


class OrganizerSummarySerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ["id", "email", "full_name", "role"]
        read_only_fields = fields


class CategorySerializer(serializers.ModelSerializer):
    class Meta:
        model = Category
        fields = ["id", "name", "slug"]


class EventSerializer(serializers.ModelSerializer):
    category = CategorySerializer(read_only=True)
    category_id = serializers.PrimaryKeyRelatedField(
        queryset=Category.objects.all(),
        source="category",
        write_only=True,
    )
    organizer = OrganizerSummarySerializer(read_only=True)
    organizer_id = serializers.PrimaryKeyRelatedField(
        queryset=User.objects.all(),
        source="organizer",
        write_only=True,
        required=False,
    )
    attendee_emails = serializers.SlugRelatedField(
        source="attendees",
        slug_field="email",
        many=True,
        read_only=True,
    )

    class Meta:
        model = Event
        fields = [
            "id",
            "title",
            "slug",
            "description",
            "category",
            "category_id",
            "organizer",
            "organizer_id",
            "attendee_emails",
            "start_time",
            "end_time",
            "price",
            "max_capacity",
            "registered_count",
            "is_active",
            "created_at",
        ]
        read_only_fields = ["id", "created_at"]

    def validate(self, attrs):
        start_time = attrs.get("start_time", getattr(self.instance, "start_time", None))
        end_time = attrs.get("end_time", getattr(self.instance, "end_time", None))
        if start_time and end_time and start_time >= end_time:
            raise serializers.ValidationError({"end_time": "end_time must be later than start_time."})
        return attrs
