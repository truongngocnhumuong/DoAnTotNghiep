"""URL cho trang thông báo trong hệ thống (namespace `notifications:`).

SubTask 17.2 — Được nối trong `config/urls.py` tại tiền tố `/thong-bao/`.
"""

from django.urls import path

from .views import (
    NotificationListView,
    NotificationMarkAllReadView,
    NotificationOpenView,
)

app_name = "notifications"

urlpatterns = [
    path("", NotificationListView.as_view(), name="list"),
    path("danh-dau-da-doc/", NotificationMarkAllReadView.as_view(), name="mark-all-read"),
    path("<int:pk>/mo/", NotificationOpenView.as_view(), name="open"),
]
