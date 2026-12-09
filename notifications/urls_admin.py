"""URL cho trang Admin "Nhật ký thao tác" (namespace `audit:`).

SubTask 17.3 — Được nối trong `config/urls.py` tại tiền tố `/quan-tri/nhat-ky/`.
"""

from django.urls import path

from .views import AuditLogListView

app_name = "audit"

urlpatterns = [
    path("", AuditLogListView.as_view(), name="audit-log-list"),
]
