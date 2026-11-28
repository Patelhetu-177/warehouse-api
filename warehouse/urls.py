"""URL routing for the warehouse API."""
from django.urls import path

from warehouse.views import (
    AuditorDashboardView,
    LoadPalletView,
    LoginView,
    MeView,
    PalletDetailView,
    RefreshTokenView,
    ShuttleStatusView,
    UnloadPalletView,
    UserDetailView,
    UserListCreateView,
    UserResetPasswordView,
    WarehouseMapView,
)

urlpatterns = [
    path("auth/login/", LoginView.as_view(), name="auth-login"),
    path("auth/refresh/", RefreshTokenView.as_view(), name="auth-refresh"),
    path("auth/me/", MeView.as_view(), name="auth-me"),
    path("users/", UserListCreateView.as_view(), name="user-list-create"),
    path("users/<int:user_id>/", UserDetailView.as_view(), name="user-detail"),
    path(
        "users/<int:user_id>/reset-password/",
        UserResetPasswordView.as_view(),
        name="user-reset-password",
    ),
    path("warehouse/map/", WarehouseMapView.as_view(), name="warehouse-map"),
    path(
        "warehouse/pallets/<str:location_code>/",
        PalletDetailView.as_view(),
        name="pallet-detail",
    ),
    path("warehouse/load/", LoadPalletView.as_view(), name="warehouse-load"),
    path("warehouse/unload/", UnloadPalletView.as_view(), name="warehouse-unload"),
    path("shuttle/", ShuttleStatusView.as_view(), name="shuttle-status"),
    path("auditor/dashboard/", AuditorDashboardView.as_view(), name="auditor-dashboard"),
]
