from django.urls import path

from . import views

urlpatterns = [
    path("uploads/", views.UploadStatusView.as_view(), name="upload-status"),
    path("jobs/", views.JobCreateView.as_view(), name="job-create"),
    path("jobs/arxiv/", views.ArxivJobCreateView.as_view(), name="job-create-arxiv"),
    path("jobs/<uuid:pk>/", views.JobDetailView.as_view(), name="job-detail"),
    path("papers/", views.PaperListView.as_view(), name="paper-list"),
    path("papers/categories/", views.CategoryListView.as_view(), name="paper-categories"),
    path("papers/featured/", views.FeaturedPaperListView.as_view(), name="paper-featured"),
    path("papers/<slug:slug>/", views.PaperDetailView.as_view(), name="paper-detail"),
]
