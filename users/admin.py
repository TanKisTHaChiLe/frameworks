from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from .models import User


@admin.register(User)
class PortalUserAdmin(UserAdmin):
    fieldsets = (*UserAdmin.fieldsets, (
        "Профиль портала", {"fields": ("display_name",)},
    ))
    add_fieldsets = (*UserAdmin.add_fieldsets, (
        "Профиль портала", {"fields": ("display_name", "email")},
    ))
    list_display = (*UserAdmin.list_display, "display_name")
    search_fields = (*UserAdmin.search_fields, "display_name")
