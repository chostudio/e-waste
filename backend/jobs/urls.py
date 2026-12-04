"""Routes under /api/. Paths have no trailing slash, as the spec inputs write them."""

from django.urls import path

from . import views

urlpatterns = [
    path("health", views.health),
    path("jobs", views.create_job),
    path("samples", views.list_samples),
    path("jobs/demo", views.create_demo_job),
    path("jobs/<uuid:job_id>", views.job_detail),
    path("jobs/<uuid:job_id>/uploaded", views.upload_done),
    path("jobs/<uuid:job_id>/zip", views.set_zip),
    path("jobs/<uuid:job_id>/<slug:action>", views.pause_action),
    path("demo/model/<str:name>", views.demo_model_file),
]
