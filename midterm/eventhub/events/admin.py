from django.contrib import admin

from .models import Category, Event, Registration


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ("name", "slug")
    prepopulated_fields = {"slug": ("name",)}
    search_fields = ("name", "slug")


@admin.register(Event)
class EventAdmin(admin.ModelAdmin):
    list_display = ("title", "category", "organizer", "price", "registered_count", "max_capacity", "is_active")
    list_filter = ("is_active", "category")
    search_fields = ("title", "organizer__email")
    prepopulated_fields = {"slug": ("title",)}


@admin.register(Registration)
class RegistrationAdmin(admin.ModelAdmin):
    list_display = ("user", "event", "status", "registered_at")
    list_filter = ("status",)
    search_fields = ("user__email", "event__title")
