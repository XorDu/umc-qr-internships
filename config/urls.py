"""Root URL configuration for umc-qr-internships."""

from django.contrib import admin
from django.urls import include, path

urlpatterns = [
    path("admin/", admin.site.urls),
    path("", include("internships.urls")),
]
