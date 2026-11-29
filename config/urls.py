"""
Root URL configuration for the Warehouse Management System API.
"""
from django.contrib import admin
from django.urls import include, path

from warehouse.views import api_root, health_check

urlpatterns = [
    path("", api_root, name="api-root"),
    path("admin/", admin.site.urls),
    path("health/", health_check, name="health-check"),
    path("api/", include("warehouse.urls")),
]
