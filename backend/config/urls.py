"""Root URL table. Every route lives under /api/ (jobs/urls.py)."""

from django.urls import include, path

urlpatterns = [path("api/", include("jobs.urls"))]
