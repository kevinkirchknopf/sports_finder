from django.contrib import admin

from .models import Category, Event, Review, RSVP


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ["name", "icon", "description"]
    prepopulated_fields = {"slug": ("name",)}
    search_fields = ["name"]


class RSVPInline(admin.TabularInline):
    model = RSVP
    extra = 0
    raw_id_fields = ["user"]


@admin.register(Event)
class EventAdmin(admin.ModelAdmin):
    list_display = [
        "title",
        "category",
        "date",
        "created_by",
        "rsvp_count",
        "max_participants",
        "is_active",
    ]
    list_filter = ["category", "is_active", "date"]
    search_fields = ["title", "location", "description"]
    raw_id_fields = ["created_by"]
    date_hierarchy = "date"
    inlines = [RSVPInline]


@admin.register(RSVP)
class RSVPAdmin(admin.ModelAdmin):
    list_display = ["user", "event", "status", "joined_at"]
    list_filter = ["status"]
    raw_id_fields = ["user", "event"]


@admin.register(Review)
class ReviewAdmin(admin.ModelAdmin):
    list_display = ["author", "event", "rating", "created_at"]
    list_filter = ["rating"]
    raw_id_fields = ["author", "event"]
