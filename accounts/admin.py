from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from .models import User


@admin.register(User)
class CustomUserAdmin(UserAdmin):
    fieldsets = UserAdmin.fieldsets + (
        ("Profile", {"fields": ("bio", "profile_pic", "location")}),
    )
    list_display = ["username", "email", "location", "is_staff", "date_joined"]
    search_fields = ["username", "email"]
