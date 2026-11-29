"""API views for health checks, authentication, user management, and warehouse ops."""
from django.contrib.auth import get_user_model
from django.db import connection, transaction
from django.http import JsonResponse
from django.shortcuts import get_object_or_404
from rest_framework import generics, status
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.views import TokenObtainPairView, TokenRefreshView

from warehouse.models import DailyOccupancyHistory, Location, Pallet, Shuttle
from warehouse.permissions import IsAdminRole, IsAuditorOrAdmin, IsTechnicianOrAdmin
from warehouse.serializers import (
    CreateUserSerializer,
    DailyOccupancyHistorySerializer,
    LoadPalletSerializer,
    LocationSerializer,
    LoginTokenObtainPairSerializer,
    PalletSerializer,
    ResetPasswordSerializer,
    ShuttleSerializer,
    UnloadPalletSerializer,
    UpdateUserSerializer,
    UserSerializer,
)

User = get_user_model()
TOTAL_STORAGE_LOCATIONS = 24


def api_root(request):
    """Unauthenticated root endpoint for human inspection and readiness checks."""
    return JsonResponse(
        {
            "service": "GridFlow WMS API",
            "status": "ok",
            "health": "/health/",
            "endpoints": {
                "login": "/api/auth/login/",
                "me": "/api/auth/me/",
                "warehouse_map": "/api/warehouse/map/",
                "load": "/api/warehouse/load/",
                "unload": "/api/warehouse/unload/",
                "shuttle": "/api/shuttle/",
                "auditor_dashboard": "/api/auditor/dashboard/",
                "users": "/api/users/",
            },
        }
    )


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


class WarehouseMapView(APIView):
    """Return the full 5x5 floor state and summary counts for all authenticated users."""

    permission_classes = (IsAuthenticated,)

    def get(self, request):
        locations = Location.objects.select_related("pallet", "pallet__loaded_by").all()
        occupied_count = Pallet.objects.count()
        free_count = max(0, TOTAL_STORAGE_LOCATIONS - occupied_count)
        return Response(
            {
                "locations": LocationSerializer(locations, many=True).data,
                "summary": {
                    "total_storage": TOTAL_STORAGE_LOCATIONS,
                    "occupied_count": occupied_count,
                    "free_count": free_count,
                },
            }
        )


class PalletDetailView(APIView):
    """Return pallet details for a specific occupied storage location."""

    permission_classes = (IsAuthenticated,)

    def get(self, request, location_code: str):
        code = location_code.strip().upper()
        location = get_object_or_404(Location, code=code)
        if location.is_transfer_point:
            return Response(
                {"detail": "A1 is the transient transfer point and does not hold stock."},
                status=status.HTTP_404_NOT_FOUND,
            )
        pallet = getattr(location, "pallet", None)
        if pallet is None:
            return Response(
                {"detail": f"Location {code} is currently free."},
                status=status.HTTP_404_NOT_FOUND,
            )
        return Response(PalletSerializer(pallet).data)


class LoadPalletView(APIView):
    """Load a pallet at A1 and transfer it immediately to a free storage location."""

    permission_classes = (IsTechnicianOrAdmin,)

    def post(self, request):
        serializer = LoadPalletSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        dest_code = data["destination"]

        with transaction.atomic():
            try:
                location = Location.objects.select_for_update().get(code=dest_code)
            except Location.DoesNotExist:
                return Response(
                    {"detail": f"Location '{dest_code}' does not exist."},
                    status=status.HTTP_400_BAD_REQUEST,
                )

            if location.is_transfer_point:
                return Response(
                    {"detail": "Cannot store pallets at transfer point A1."},
                    status=status.HTTP_400_BAD_REQUEST,
                )

            if Pallet.objects.filter(location=location).exists():
                return Response(
                    {"detail": f"Location {dest_code} is already occupied."},
                    status=status.HTTP_409_CONFLICT,
                )

            pallet = Pallet.objects.create(
                pallet_number=data["pallet_number"],
                barcode=data["barcode"],
                item_name=data["item_name"],
                quantity=data["quantity"],
                location=location,
                loaded_by=request.user,
            )

        return Response(
            {
                "detail": (
                    f"Pallet {pallet.pallet_number} palletized at A1 and transferred to {dest_code}."
                ),
                "pallet": PalletSerializer(pallet).data,
            },
            status=status.HTTP_201_CREATED,
        )


class UnloadPalletView(APIView):
    """Unload a pallet from storage back to A1, removing it from warehouse stock."""

    permission_classes = (IsTechnicianOrAdmin,)

    def post(self, request):
        serializer = UnloadPalletSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        loc_code = serializer.validated_data["location"]

        with transaction.atomic():
            try:
                location = Location.objects.select_for_update().get(code=loc_code)
            except Location.DoesNotExist:
                return Response(
                    {"detail": f"Location '{loc_code}' does not exist."},
                    status=status.HTTP_400_BAD_REQUEST,
                )

            if location.is_transfer_point:
                return Response(
                    {"detail": "Transfer point A1 holds no stored pallet to unload."},
                    status=status.HTTP_400_BAD_REQUEST,
                )

            try:
                pallet = Pallet.objects.select_for_update().get(location=location)
            except Pallet.DoesNotExist:
                return Response(
                    {"detail": f"Location {loc_code} is already free."},
                    status=status.HTTP_400_BAD_REQUEST,
                )

            pallet_number = pallet.pallet_number
            pallet.delete()

        return Response(
            {
                "detail": (
                    f"Pallet {pallet_number} returned from {loc_code} to A1 and removed from stock."
                ),
                "location": loc_code,
                "unloaded_pallet_number": pallet_number,
            }
        )


class ShuttleStatusView(APIView):
    """Return the warehouse shuttle's identifier, status, and battery percentage."""

    permission_classes = (IsAuthenticated,)

    def get(self, request):
        shuttle = Shuttle.objects.first()
        if shuttle is None:
            return Response(
                {"detail": "No shuttle record configured."},
                status=status.HTTP_404_NOT_FOUND,
            )
        return Response(ShuttleSerializer(shuttle).data)


class AuditorDashboardView(APIView):
    """Auditor and Admin dashboard with current counts, 7-day history, and pallet inventory."""

    permission_classes = (IsAuditorOrAdmin,)

    def get(self, request):
        pallets = Pallet.objects.select_related("location", "loaded_by").all()
        occupied_count = pallets.count()
        free_count = max(0, TOTAL_STORAGE_LOCATIONS - occupied_count)
        occupancy_rate = round((occupied_count / TOTAL_STORAGE_LOCATIONS) * 100, 1)

        history = DailyOccupancyHistory.objects.order_by("-date")[:7]
        history_ordered = list(reversed(history))

        return Response(
            {
                "summary": {
                    "total_storage": TOTAL_STORAGE_LOCATIONS,
                    "occupied_count": occupied_count,
                    "free_count": free_count,
                    "occupancy_rate": occupancy_rate,
                },
                "history": DailyOccupancyHistorySerializer(history_ordered, many=True).data,
                "pallets": PalletSerializer(pallets, many=True).data,
                "history_definition": (
                    "Each daily point represents the end-of-day count of occupied vs. free "
                    "storage locations out of 24 total storage slots (excluding transfer point A1). "
                    "The past 6 days are seeded historical snapshots, and today's entry reflects "
                    "the baseline state at seed time alongside live current counts above."
                ),
            }
        )
