"""Role-based access control permission classes."""
from rest_framework.permissions import BasePermission


class IsAdminRole(BasePermission):
    """Allow access only to users with the Admin role."""

    def has_permission(self, request, view) -> bool:
        user = request.user
        return bool(user and user.is_authenticated and user.is_admin_role)


class IsAuditorOrAdmin(BasePermission):
    """Allow access to Auditor and Admin roles."""

    def has_permission(self, request, view) -> bool:
        user = request.user
        return bool(
            user
            and user.is_authenticated
            and (user.is_admin_role or user.is_auditor_role)
        )


class IsTechnicianOrAdmin(BasePermission):
    """Allow access to Technician and Admin roles."""

    def has_permission(self, request, view) -> bool:
        user = request.user
        return bool(
            user
            and user.is_authenticated
            and (user.is_admin_role or user.is_technician_role)
        )
