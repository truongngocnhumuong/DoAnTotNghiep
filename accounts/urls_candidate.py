"""URL cho nhóm chức năng Ứng viên: hồ sơ cá nhân và quản lý CV (namespace `candidate:`)."""

from django.urls import path

from accounts.views import (
    CandidateProfileUpdateView,
    CVDeleteView,
    CVDownloadView,
    CVListView,
    CVSetDefaultView,
    CVUploadView,
)

app_name = "candidate"

urlpatterns = [
    path("ho-so/", CandidateProfileUpdateView.as_view(), name="profile"),
    path("cv/", CVListView.as_view(), name="cv-list"),
    path("cv/tai-len/", CVUploadView.as_view(), name="cv-upload"),
    path("cv/<int:pk>/mac-dinh/", CVSetDefaultView.as_view(), name="cv-set-default"),
    path("cv/<int:pk>/tai-xuong/", CVDownloadView.as_view(), name="cv-download"),
    path("cv/<int:pk>/xoa/", CVDeleteView.as_view(), name="cv-delete"),
]
