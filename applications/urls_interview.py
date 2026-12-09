"""URL nhóm chức năng Lịch phỏng vấn dành cho Ứng viên (namespace `interviews`).

Được include trong `config/urls.py` dưới tiền tố `/ung-vien/lich-phong-van/`,
đặt TRƯỚC `accounts.urls_candidate` để bảo đảm khớp đúng.
"""

from django.urls import path

from .views import (
    CandidateInterviewScheduleListView,
    ConfirmInterviewScheduleView,
    RequestInterviewRescheduleView,
)

app_name = "interviews"

urlpatterns = [
    path("", CandidateInterviewScheduleListView.as_view(), name="list"),
    path("<int:sid>/xac-nhan/", ConfirmInterviewScheduleView.as_view(), name="confirm"),
    path(
        "<int:sid>/de-nghi-doi/",
        RequestInterviewRescheduleView.as_view(),
        name="reschedule-request",
    ),
]
