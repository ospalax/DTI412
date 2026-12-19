from django.conf import settings
from django.db import models
from django.db.models import F, Q


class Category(models.Model):
    name = models.CharField(max_length=100, unique=True)
    slug = models.SlugField(max_length=120, unique=True)

    class Meta:
        ordering = ["name"]
        verbose_name_plural = "categories"

    def __str__(self):
        return self.name


class EventQuerySet(models.QuerySet):
    def active_with_relations(self):
        return (
            self.filter(is_active=True)
            .select_related("category", "organizer")
            .prefetch_related("attendees")
        )

    def affordable_or_web_dev(self):
        return self.filter(Q(price__lt=50.00) | Q(category__slug="web-dev"))

    def over_capacity(self):
        return self.filter(registered_count__gt=F("max_capacity"))


class EventManager(models.Manager):
    def get_queryset(self):
        return EventQuerySet(self.model, using=self._db)

    def active_events_optimized(self):
        return self.get_queryset().active_with_relations()

    def affordable_or_web_dev(self):
        return self.get_queryset().affordable_or_web_dev()

    def over_capacity(self):
        return self.get_queryset().over_capacity()


class Event(models.Model):
    title = models.CharField(max_length=200)
    slug = models.SlugField(max_length=220, unique=True)
    description = models.TextField(blank=True)
    category = models.ForeignKey(
        Category,
        on_delete=models.PROTECT,
        related_name="events",
    )
    organizer = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="organized_events",
    )
    attendees = models.ManyToManyField(
        settings.AUTH_USER_MODEL,
        through="Registration",
        related_name="registered_events",
        blank=True,
    )
    start_time = models.DateTimeField()
    end_time = models.DateTimeField()
    price = models.DecimalField(max_digits=8, decimal_places=2, default=0.00)
    max_capacity = models.PositiveIntegerField(default=100)
    registered_count = models.PositiveIntegerField(default=0)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    objects = EventManager()

    class Meta:
        ordering = ["start_time"]
        indexes = [
            models.Index(fields=["is_active", "start_time"]),
            models.Index(fields=["price"]),
        ]

    def __str__(self):
        return self.title


class Registration(models.Model):
    STATUS_CHOICES = [
        ("CONFIRMED", "Confirmed"),
        ("WAITLISTED", "Waitlisted"),
        ("CANCELLED", "Cancelled"),
    ]
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="registrations",
    )
    event = models.ForeignKey(
        Event,
        on_delete=models.CASCADE,
        related_name="registrations",
    )
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="CONFIRMED")
    registered_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-registered_at"]
        constraints = [
            models.UniqueConstraint(fields=["user", "event"], name="unique_user_event_registration"),
        ]

    def __str__(self):
        return f"{self.user.email} -> {self.event.title} [{self.status}]"
