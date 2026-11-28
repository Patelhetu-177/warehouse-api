"""API views for health checks, authentication, and user management."""
from django.contrib.auth import get_user_model
from django.db import connection
from django.http import JsonResponse
from django.shortcuts import get_object_or_404
from rest_framework import generics, status
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.views import TokenObtainPairView, TokenRefreshView

from warehouse.permissions import IsAdminRole
from warehouse.serializers import (
    CreateUserSerializer,
    LoginTokenObtainPairSerializer,
    ResetPasswordSerializer,
    UpdateUserSerializer,
    UserSerializer,
)

User = get_user_model()


def health_check(request):
    """Unauthenticated readiness endpoint checking DB connectivity."""
    with connection.cursor() as cursor:
        cursor.execute("SELECT 1")
    return JsonResponse({"status": "ok"})


class LoginView(TokenObtainPairView):
    """Authenticate user and return JWT pair + user metadata."""

    permission_classes = (AllowAny,)
    serializer_class = LoginTokenObtainPairSerializer


class RefreshTokenView(TokenRefreshView):
    """Refresh JWT access token."""

    permission_classes = (AllowAny,)


class MeView(APIView):
    """Return the currently authenticated user's profile and role."""

    permission_classes = (IsAuthenticated,)

    def get(self, request):
        return Response(UserSerializer(request.user).data)


class UserListCreateView(generics.ListCreateAPIView):
    """Admin-only endpoint to list all users or create a new user."""

    permission_classes = (IsAdminRole,)
    queryset = User.objects.all().order_by("id")

    def get_serializer_class(self):
        if self.request.method == "POST":
            return CreateUserSerializer
        return UserSerializer


class UserDetailView(APIView):
    """Admin-only endpoint to update role/status or remove user access."""

    permission_classes = (IsAdminRole,)

    def patch(self, request, user_id: int):
        target = get_object_or_404(User, pk=user_id)
        if target.id == request.user.id and request.data.get("is_active") is False:
            return Response(
                {"detail": "You cannot deactivate your own account."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        if (
            target.id == request.user.id
            and "role" in request.data
            and request.data["role"] != User.Role.ADMIN
        ):
            return Response(
                {"detail": "You cannot remove your own admin role."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        serializer = UpdateUserSerializer(target, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(UserSerializer(target).data)

    def delete(self, request, user_id: int):
        target = get_object_or_404(User, pk=user_id)
        if target.id == request.user.id:
            return Response(
                {"detail": "You cannot delete your own account."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        target.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class UserResetPasswordView(APIView):
    """Admin-only endpoint to set or reset a user's password."""

    permission_classes = (IsAdminRole,)

    def post(self, request, user_id: int):
        target = get_object_or_404(User, pk=user_id)
        serializer = ResetPasswordSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        target.set_password(serializer.validated_data["password"])
        target.save(update_fields=["password"])
        return Response({"detail": f"Password updated for {target.username}."})
