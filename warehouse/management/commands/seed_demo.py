"""Idempotent management command to seed demo accounts, grid, shuttle, pallets, and 7-day history."""
import os
from datetime import timedelta

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from warehouse.models import DailyOccupancyHistory, Location, Pallet, Shuttle

User = get_user_model()

COLUMNS = ["A", "B", "C", "D", "E"]
ROWS = [1, 2, 3, 4, 5]

INITIAL_PALLETS = [
    ("PLT-1001", "890100100001", "Hydraulic Valve Kit", 24, "B1"),
    ("PLT-1002", "890100100002", "Servo Motor Assembly", 12, "B2"),
    ("PLT-1003", "890100100003", "Stainless Fastener Box", 120, "C3"),
    ("PLT-1004", "890100100004", "Optical Sensor Pack", 40, "C4"),
    ("PLT-1005", "890100100005", "Linear Rail 1200mm", 18, "D1"),
    ("PLT-1006", "890100100006", "Power Supply 24V", 30, "D5"),
    ("PLT-1007", "890100100007", "Control Relay Module", 64, "E2"),
    ("PLT-1008", "890100100008", "Conveyor Belt Roll", 6, "E4"),
]

# Past 6 days + today's baseline (total storage = 24)
HISTORY_OFFSETS_OCCUPIED = [
    (6, 5, "Initial stock intake"),
    (5, 7, "Morning replenishment"),
    (4, 9, "Inbound batch received"),
    (3, 6, "Outbound dispatch"),
    (2, 10, "Peak weekly stock"),
    (1, 8, "Balanced end-of-day"),
    (0, 8, "Current baseline snapshot"),
]


class Command(BaseCommand):
    help = "Seed warehouse locations, shuttle, sample pallets, 7-day history, and demo accounts idempotently."

    def _upsert_demo_user(self, username_env: str, password_env: str, default_username: str, role: str):
        username = os.environ.get(username_env, "").strip() or default_username
        password = os.environ.get(password_env, "").strip()
        if not password:
            raise CommandError(
                f"Environment variable {password_env} must be set to seed demo account '{username}'."
            )

        user, created = User.objects.get_or_create(
            username=username,
            defaults={"role": role, "is_active": True},
        )
        user.role = role
        user.is_active = True
        user.set_password(password)
        user.save()
        action = "Created" if created else "Updated"
        self.stdout.write(f"{action} demo user: {username} ({role})")
        return user

    @transaction.atomic
    def handle(self, *args, **options):
        # 1. Seed 5x5 floor grid (A1 is transfer point; other 24 are storage)
        for row in ROWS:
            for col in COLUMNS:
                code = f"{col}{row}"
                Location.objects.get_or_create(
                    code=code,
                    defaults={
                        "column": col,
                        "row": row,
                        "is_transfer_point": (code == "A1"),
                    },
                )

        # 2. Seed demo accounts from EVAL_* environment variables
        self._upsert_demo_user(
            "EVAL_ADMIN_USERNAME", "EVAL_ADMIN_PASSWORD", "demo_admin", User.Role.ADMIN
        )
        self._upsert_demo_user(
            "EVAL_AUDITOR_USERNAME", "EVAL_AUDITOR_PASSWORD", "demo_auditor", User.Role.AUDITOR
        )
        tech_user = self._upsert_demo_user(
            "EVAL_TECHNICIAN_USERNAME",
            "EVAL_TECHNICIAN_PASSWORD",
            "demo_technician",
            User.Role.TECHNICIAN,
        )

        # 3. Seed single shuttle if not present
        if not Shuttle.objects.exists():
            Shuttle.objects.create(
                identifier="SH-01",
                status="IDLE",
                battery_percentage=88,
            )

        # 4. Seed sample pallets only when warehouse storage is empty
        if not Pallet.objects.exists():
            for pallet_number, barcode, item_name, quantity, loc_code in INITIAL_PALLETS:
                loc = Location.objects.get(code=loc_code)
                Pallet.objects.create(
                    pallet_number=pallet_number,
                    barcode=barcode,
                    item_name=item_name,
                    quantity=quantity,
                    location=loc,
                    loaded_by=tech_user,
                )

        # 5. Seed 7-day occupancy history idempotently
        today = timezone.localdate()
        for days_ago, occupied, note in HISTORY_OFFSETS_OCCUPIED:
            target_date = today - timedelta(days=days_ago)
            DailyOccupancyHistory.objects.get_or_create(
                date=target_date,
                defaults={
                    "occupied_count": occupied,
                    "free_count": 24 - occupied,
                    "note": note,
                },
            )

        self.stdout.write(self.style.SUCCESS("Warehouse demo seed completed successfully."))
