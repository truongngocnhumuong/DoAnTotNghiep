"""URL cho các màn hình quản trị của Admin thuộc app `jobs` (namespace `admin_jobs:`).

SubTask 17.5 — Được nối trong `config/urls.py` tại tiền tố `/quan-tri/`.
"""

from django.urls import path

from .views import (
    AdminCategoryCreateView,
    AdminCategoryListView,
    AdminCategoryToggleView,
    AdminCategoryUpdateView,
    AdminJobCloseView,
    AdminJobDetailView,
    AdminJobListView,
    AdminJobReopenView,
)

app_name = "admin_jobs"

urlpatterns = [
    path("danh-muc/", AdminCategoryListView.as_view(), name="category-list"),
    path("danh-muc/tao/", AdminCategoryCreateView.as_view(), name="category-create"),
    path("danh-muc/<int:pk>/sua/", AdminCategoryUpdateView.as_view(), name="category-update"),
    path("danh-muc/<int:pk>/an/", AdminCategoryToggleView.as_view(), name="category-toggle"),
    path("tin-tuyen-dung/", AdminJobListView.as_view(), name="job-list"),
    path("tin-tuyen-dung/<int:pk>/", AdminJobDetailView.as_view(), name="job-detail"),
    path("tin-tuyen-dung/<int:pk>/dong/", AdminJobCloseView.as_view(), name="job-close"),
    path("tin-tuyen-dung/<int:pk>/mo-lai/", AdminJobReopenView.as_view(), name="job-reopen"),
]
