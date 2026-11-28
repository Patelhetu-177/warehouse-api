"""Django admin registration for warehouse models."""
from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin

from warehouse.models import User


@admin.register(User)
class UserAdmin(BaseUserAdmin):
    list_display = ("username", "email", "role", "is_active", "is_staff")
    fieldsets = BaseUserAdmin.fieldsets + (
        ("Warehouse Role", {"fields": ("role",)}),
    )
    add_fieldsets = BaseUserAdmin.add_fieldsets + (
        ("Warehouse Role", {"fields": ("role",)}),
    )
