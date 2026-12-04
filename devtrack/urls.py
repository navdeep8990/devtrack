"""
URL configuration for devtrack project.

All DevTrack API endpoints live under /api/ and are defined in issues/urls.py.
"""
from django.contrib import admin
from django.urls import include, path

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/", include("issues.urls")),
]
