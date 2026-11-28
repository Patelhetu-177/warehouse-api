"""Database models for the Warehouse Management System."""
from django.contrib.auth.models import AbstractUser
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models


class User(AbstractUser):
    """Custom user model with explicit warehouse role."""

    class Role(models.TextChoices):
        ADMIN = "admin", "Admin"
        AUDITOR = "auditor", "Auditor"
        TECHNICIAN = "technician", "Technician"

    role = models.CharField(
        max_length=20,
        choices=Role.choices,
        default=Role.TECHNICIAN,
    )

    def save(self, *args, **kwargs):
        if self.is_superuser and self.role != self.Role.ADMIN:
            self.role = self.Role.ADMIN
        super().save(*args, **kwargs)

    @property
    def is_admin_role(self) -> bool:
        return self.role == self.Role.ADMIN or self.is_superuser

    @property
    def is_auditor_role(self) -> bool:
        return self.role == self.Role.AUDITOR

    @property
    def is_technician_role(self) -> bool:
        return self.role == self.Role.TECHNICIAN

    def __str__(self) -> str:
        return f"{self.username} ({self.role})"


class Location(models.Model):
    """One cell in the 5x5 warehouse floor (A1-E5)."""

    code = models.CharField(max_length=4, unique=True)
    column = models.CharField(max_length=1)
    row = models.PositiveSmallIntegerField()
    is_transfer_point = models.BooleanField(default=False)

    class Meta:
        ordering = ["row", "column"]

    def __str__(self) -> str:
        kind = "Transfer Point" if self.is_transfer_point else "Storage"
        return f"{self.code} ({kind})"


class Pallet(models.Model):
    """Pallet currently stored at one of the 24 storage locations."""

    pallet_number = models.CharField(max_length=64, unique=True)
    barcode = models.CharField(max_length=128, unique=True)
    item_name = models.CharField(max_length=200)
    quantity = models.PositiveIntegerField(validators=[MinValueValidator(1)])
    location = models.OneToOneField(
        Location,
        on_delete=models.PROTECT,
        related_name="pallet",
    )
    loaded_at = models.DateTimeField(auto_now_add=True)
    loaded_by = models.ForeignKey(
        User,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="loaded_pallets",
    )

    class Meta:
        ordering = ["location__row", "location__column"]

    def __str__(self) -> str:
        return f"{self.pallet_number} @ {self.location.code}"


class Shuttle(models.Model):
    """Warehouse shuttle status persisted in the database."""

    identifier = models.CharField(max_length=64, unique=True)
    status = models.CharField(max_length=32, default="IDLE")
    battery_percentage = models.PositiveSmallIntegerField(
        default=100,
        validators=[MinValueValidator(0), MaxValueValidator(100)],
    )
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self) -> str:
        return f"{self.identifier} ({self.status}, {self.battery_percentage}%)"


class DailyOccupancyHistory(models.Model):
    """Daily end-of-day occupancy snapshot for the 24 storage locations."""

    date = models.DateField(unique=True)
    occupied_count = models.PositiveSmallIntegerField(
        validators=[MinValueValidator(0), MaxValueValidator(24)]
    )
    free_count = models.PositiveSmallIntegerField(
        validators=[MinValueValidator(0), MaxValueValidator(24)]
    )
    note = models.CharField(max_length=255, blank=True, default="")

    class Meta:
        ordering = ["date"]

    def __str__(self) -> str:
        return f"{self.date}: {self.occupied_count}/24 occupied"
