"""URL cho màn hình Admin "Hồ sơ ứng tuyển (chỉ đọc)" (namespace `admin_applications:`).

SubTask 17.5 — Được nối trong `config/urls.py` tại tiền tố `/quan-tri/`.
"""

from django.urls import path

from .views import AdminApplicationListView

app_name = "admin_applications"

urlpatterns = [
    path("ho-so/", AdminApplicationListView.as_view(), name="application-list"),
]
