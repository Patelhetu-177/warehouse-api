"""Tests for authentication, permissions, warehouse workflows, and idempotent seeding."""
import os
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.test import TestCase
from rest_framework import status
from rest_framework.test import APIClient

from warehouse.models import DailyOccupancyHistory, Location, Pallet, Shuttle

User = get_user_model()


class AuthAndUserManagementTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.admin = User.objects.create_user(
            username="admin1", password="StrongPassword123!", role=User.Role.ADMIN
        )
        self.auditor = User.objects.create_user(
            username="auditor1", password="StrongPassword123!", role=User.Role.AUDITOR
        )
        self.tech = User.objects.create_user(
            username="tech1", password="StrongPassword123!", role=User.Role.TECHNICIAN
        )

    def _auth_as(self, username: str, password: str = "StrongPassword123!"):
        resp = self.client.post(
            "/api/auth/login/",
            {"username": username, "password": password},
            format="json",
        )
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {resp.data['access']}")
        return resp.data

    def test_health_endpoint_unauthenticated(self):
        resp = self.client.get("/health/")
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertEqual(resp.json(), {"status": "ok"})

    def test_login_and_me(self):
        login_data = self._auth_as("tech1")
        self.assertEqual(login_data["user"]["role"], User.Role.TECHNICIAN)

        me_resp = self.client.get("/api/auth/me/")
        self.assertEqual(me_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(me_resp.data["username"], "tech1")
        self.assertEqual(me_resp.data["role"], User.Role.TECHNICIAN)

    def test_non_admin_cannot_access_user_management(self):
        for username in ("auditor1", "tech1"):
            self._auth_as(username)
            resp = self.client.get("/api/users/")
            self.assertEqual(resp.status_code, status.HTTP_403_FORBIDDEN)

    def test_admin_user_crud_and_self_protection(self):
        self._auth_as("admin1")

        create_resp = self.client.post(
            "/api/users/",
            {
                "username": "new_tech",
                "password": "TempPassword123!",
                "role": User.Role.TECHNICIAN,
            },
            format="json",
        )
        self.assertEqual(create_resp.status_code, status.HTTP_201_CREATED)
        created_id = create_resp.data["id"]

        patch_resp = self.client.patch(
            f"/api/users/{created_id}/",
            {"role": User.Role.AUDITOR},
            format="json",
        )
        self.assertEqual(patch_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(patch_resp.data["role"], User.Role.AUDITOR)

        reset_resp = self.client.post(
            f"/api/users/{created_id}/reset-password/",
            {"password": "NewPassword456!"},
            format="json",
        )
        self.assertEqual(reset_resp.status_code, status.HTTP_200_OK)
        login_resp = self.client.post(
            "/api/auth/login/",
            {"username": "new_tech", "password": "NewPassword456!"},
            format="json",
        )
        self.assertEqual(login_resp.status_code, status.HTTP_200_OK)

        self_del = self.client.delete(f"/api/users/{self.admin.id}/")
        self.assertEqual(self_del.status_code, status.HTTP_400_BAD_REQUEST)

        del_resp = self.client.delete(f"/api/users/{created_id}/")
        self.assertEqual(del_resp.status_code, status.HTTP_204_NO_CONTENT)


class WarehouseWorkflowTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.env_vars = {
            "EVAL_ADMIN_USERNAME": "demo_admin",
            "EVAL_ADMIN_PASSWORD": "AdminTestPassword123",
            "EVAL_AUDITOR_USERNAME": "demo_auditor",
            "EVAL_AUDITOR_PASSWORD": "AuditorTestPassword123",
            "EVAL_TECHNICIAN_USERNAME": "demo_technician",
            "EVAL_TECHNICIAN_PASSWORD": "TechTestPassword123",
        }
        with patch.dict(os.environ, self.env_vars):
            call_command("seed_demo")

    def _auth_as(self, username: str, password: str):
        resp = self.client.post(
            "/api/auth/login/",
            {"username": username, "password": password},
            format="json",
        )
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {resp.data['access']}")

    def test_seed_demo_is_idempotent_and_preserves_non_demo_users(self):
        User.objects.create_user(
            username="custom_user", password="CustomPassword123!", role=User.Role.AUDITOR
        )
        initial_pallet_count = Pallet.objects.count()
        with patch.dict(os.environ, self.env_vars):
            call_command("seed_demo")

        self.assertEqual(Location.objects.count(), 25)
        self.assertEqual(Shuttle.objects.count(), 1)
        self.assertEqual(DailyOccupancyHistory.objects.count(), 7)
        self.assertEqual(Pallet.objects.count(), initial_pallet_count)
        self.assertTrue(User.objects.filter(username="custom_user").exists())

    def test_map_and_shuttle_accessible_to_all_roles(self):
        for uname, pwd in [
            ("demo_admin", "AdminTestPassword123"),
            ("demo_auditor", "AuditorTestPassword123"),
            ("demo_technician", "TechTestPassword123"),
        ]:
            self._auth_as(uname, pwd)
            map_resp = self.client.get("/api/warehouse/map/")
            self.assertEqual(map_resp.status_code, status.HTTP_200_OK)
            self.assertEqual(len(map_resp.data["locations"]), 25)
            self.assertEqual(map_resp.data["summary"]["total_storage"], 24)

            shuttle_resp = self.client.get("/api/shuttle/")
            self.assertEqual(shuttle_resp.status_code, status.HTTP_200_OK)
            self.assertEqual(shuttle_resp.data["identifier"], "SH-01")

    def test_auditor_cannot_load_or_unload(self):
        self._auth_as("demo_auditor", "AuditorTestPassword123")
        load_resp = self.client.post(
            "/api/warehouse/load/",
            {
                "pallet_number": "PLT-9999",
                "barcode": "890999999",
                "item_name": "Test Item",
                "quantity": 5,
                "destination": "A2",
            },
            format="json",
        )
        self.assertEqual(load_resp.status_code, status.HTTP_403_FORBIDDEN)

        unload_resp = self.client.post(
            "/api/warehouse/unload/",
            {"location": "B1"},
            format="json",
        )
        self.assertEqual(unload_resp.status_code, status.HTTP_403_FORBIDDEN)

    def test_technician_load_and_unload_constraints(self):
        self._auth_as("demo_technician", "TechTestPassword123")

        # Cannot load to A1
        a1_resp = self.client.post(
            "/api/warehouse/load/",
            {
                "pallet_number": "PLT-NEW1",
                "barcode": "890000111",
                "item_name": "Gearbox",
                "quantity": 10,
                "destination": "A1",
            },
            format="json",
        )
        self.assertEqual(a1_resp.status_code, status.HTTP_400_BAD_REQUEST)

        # Cannot load to occupied location B1
        occ_resp = self.client.post(
            "/api/warehouse/load/",
            {
                "pallet_number": "PLT-NEW1",
                "barcode": "890000111",
                "item_name": "Gearbox",
                "quantity": 10,
                "destination": "B1",
            },
            format="json",
        )
        self.assertEqual(occ_resp.status_code, status.HTTP_409_CONFLICT)

        # Valid load to free location A2
        ok_load = self.client.post(
            "/api/warehouse/load/",
            {
                "pallet_number": "PLT-NEW1",
                "barcode": "890000111",
                "item_name": "Gearbox",
                "quantity": 10,
                "destination": "A2",
            },
            format="json",
        )
        self.assertEqual(ok_load.status_code, status.HTTP_201_CREATED)

        # Inspect pallet detail at A2
        detail_resp = self.client.get("/api/warehouse/pallets/A2/")
        self.assertEqual(detail_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(detail_resp.data["pallet_number"], "PLT-NEW1")

        # Unload A2
        ok_unload = self.client.post(
            "/api/warehouse/unload/",
            {"location": "A2"},
            format="json",
        )
        self.assertEqual(ok_unload.status_code, status.HTTP_200_OK)

        # A2 is now free
        after_detail = self.client.get("/api/warehouse/pallets/A2/")
        self.assertEqual(after_detail.status_code, status.HTTP_404_NOT_FOUND)

    def test_auditor_dashboard_access_control(self):
        self._auth_as("demo_technician", "TechTestPassword123")
        tech_dash = self.client.get("/api/auditor/dashboard/")
        self.assertEqual(tech_dash.status_code, status.HTTP_403_FORBIDDEN)

        self._auth_as("demo_auditor", "AuditorTestPassword123")
        aud_dash = self.client.get("/api/auditor/dashboard/")
        self.assertEqual(aud_dash.status_code, status.HTTP_200_OK)
        self.assertEqual(len(aud_dash.data["history"]), 7)
        self.assertEqual(aud_dash.data["summary"]["total_storage"], 24)
