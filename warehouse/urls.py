"""URL routing for the warehouse API."""
from django.urls import path

from warehouse.views import (
    LoginView,
    MeView,
    RefreshTokenView,
    UserDetailView,
    UserListCreateView,
    UserResetPasswordView,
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
]
