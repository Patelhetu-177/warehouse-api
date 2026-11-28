"""Tests for authentication, health check, and admin user management."""
from django.contrib.auth import get_user_model
from django.test import TestCase
from rest_framework import status
from rest_framework.test import APIClient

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

        # Create user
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

        # Update role
        patch_resp = self.client.patch(
            f"/api/users/{created_id}/",
            {"role": User.Role.AUDITOR},
            format="json",
        )
        self.assertEqual(patch_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(patch_resp.data["role"], User.Role.AUDITOR)

        # Reset password and verify login works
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

        # Cannot delete self
        self_del = self.client.delete(f"/api/users/{self.admin.id}/")
        self.assertEqual(self_del.status_code, status.HTTP_400_BAD_REQUEST)

        # Delete created user
        del_resp = self.client.delete(f"/api/users/{created_id}/")
        self.assertEqual(del_resp.status_code, status.HTTP_204_NO_CONTENT)
