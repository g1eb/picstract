from django.urls import path

from . import views

urlpatterns = [
    path("jobs/", views.JobCreateView.as_view(), name="job-create"),
    path("jobs/<uuid:pk>/", views.JobDetailView.as_view(), name="job-detail"),
]
