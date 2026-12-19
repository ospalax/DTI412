from datetime import datetime, timezone

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand
from django.db import transaction

from events.models import Category, Event, Registration

User = get_user_model()


class Command(BaseCommand):
    help = "Seed EventHub categories, email-authenticated users, events, and registrations."

    @transaction.atomic
    def handle(self, *args, **options):
        organizer, _ = User.objects.get_or_create(
            email="organizer@eventhub.io",
            defaults={"full_name": "Alex Morgan", "role": "ORGANIZER", "is_staff": True},
        )
        if not organizer.has_usable_password():
            organizer.set_password("OrganizerPass123!")
            organizer.save()

        attendee1, _ = User.objects.get_or_create(
            email="attendee1@eventhub.io",
            defaults={"full_name": "Samira Patel", "role": "ATTENDEE"},
        )
        attendee2, _ = User.objects.get_or_create(
            email="attendee2@eventhub.io",
            defaults={"full_name": "Lucas Novak", "role": "ATTENDEE"},
        )

        web_dev, _ = Category.objects.get_or_create(name="Web Dev", defaults={"slug": "web-dev"})
        cloud, _ = Category.objects.get_or_create(name="Cloud & Infra", defaults={"slug": "cloud-infra"})

        ev1, _ = Event.objects.get_or_create(
            slug="react-django-summit",
            defaults={
                "title": "React & Django Summit",
                "description": "Full-stack APIs and mobile backends.",
                "category": web_dev,
                "organizer": organizer,
                "start_time": datetime(2027, 5, 10, 9, 0, tzinfo=timezone.utc),
                "end_time": datetime(2027, 5, 10, 17, 0, tzinfo=timezone.utc),
                "price": 29.00,
                "max_capacity": 100,
                "registered_count": 45,
                "is_active": True,
            },
        )
        ev2, _ = Event.objects.get_or_create(
            slug="kubernetes-overflow-lab",
            defaults={
                "title": "Kubernetes Overflow Lab",
                "description": "High-scale cluster operations.",
                "category": cloud,
                "organizer": organizer,
                "start_time": datetime(2027, 6, 15, 10, 0, tzinfo=timezone.utc),
                "end_time": datetime(2027, 6, 15, 15, 0, tzinfo=timezone.utc),
                "price": 120.00,
                "max_capacity": 50,
                "registered_count": 58,
                "is_active": True,
            },
        )

        Registration.objects.get_or_create(user=attendee1, event=ev1, defaults={"status": "CONFIRMED"})
        Registration.objects.get_or_create(user=attendee2, event=ev2, defaults={"status": "CONFIRMED"})

        self.stdout.write(self.style.SUCCESS("EventHub database seeded."))
