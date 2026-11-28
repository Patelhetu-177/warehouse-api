"""Django admin registration for warehouse models."""
from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin

from warehouse.models import DailyOccupancyHistory, Location, Pallet, Shuttle, User


@admin.register(User)
class UserAdmin(BaseUserAdmin):
    list_display = ("username", "email", "role", "is_active", "is_staff")
    fieldsets = BaseUserAdmin.fieldsets + (
        ("Warehouse Role", {"fields": ("role",)}),
    )
    add_fieldsets = BaseUserAdmin.add_fieldsets + (
        ("Warehouse Role", {"fields": ("role",)}),
    )


@admin.register(Location)
class LocationAdmin(admin.ModelAdmin):
    list_display = ("code", "column", "row", "is_transfer_point")
    list_filter = ("is_transfer_point", "column")


@admin.register(Pallet)
class PalletAdmin(admin.ModelAdmin):
    list_display = ("pallet_number", "barcode", "item_name", "quantity", "location", "loaded_at")


@admin.register(Shuttle)
class ShuttleAdmin(admin.ModelAdmin):
    list_display = ("identifier", "status", "battery_percentage", "updated_at")


@admin.register(DailyOccupancyHistory)
class DailyOccupancyHistoryAdmin(admin.ModelAdmin):
    list_display = ("date", "occupied_count", "free_count", "note")
