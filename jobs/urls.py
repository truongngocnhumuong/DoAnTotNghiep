from django.urls import path

from .views import (
    HomeView,
    HRJobCreateView,
    HRJobDetailView,
    HRJobListView,
    HRJobUpdateView,
    JobCloseView,
    JobDetailView,
    JobListView,
    JobPublishView,
    JobReopenView,
    RecommendedJobsView,
)

app_name = "jobs"

urlpatterns = [
    # Trang chủ
    path("", HomeView.as_view(), name="home"),

    # Công khai: xem tin tuyển dụng đang mở
    path("viec-lam/", JobListView.as_view(), name="job-list"),
    path("viec-lam/goi-y/", RecommendedJobsView.as_view(), name="recommended-jobs"),
    path("viec-lam/<int:pk>/", JobDetailView.as_view(), name="job-detail"),

    # HR: quản lý tin tuyển dụng của công ty mình
    path("quan-ly/tin-tuyen-dung/", HRJobListView.as_view(), name="hr-job-list"),
    path("quan-ly/tin-tuyen-dung/tao/", HRJobCreateView.as_view(), name="hr-job-create"),
    path("quan-ly/tin-tuyen-dung/<int:pk>/", HRJobDetailView.as_view(), name="hr-job-detail"),
    path("quan-ly/tin-tuyen-dung/<int:pk>/sua/", HRJobUpdateView.as_view(), name="hr-job-update"),

    # HR: chuyển trạng thái nhanh (Đăng / Đóng / Mở lại)
    path("quan-ly/tin-tuyen-dung/<int:pk>/dang/", JobPublishView.as_view(), name="hr-job-publish"),
    path("quan-ly/tin-tuyen-dung/<int:pk>/dong/", JobCloseView.as_view(), name="hr-job-close"),
    path("quan-ly/tin-tuyen-dung/<int:pk>/mo-lai/", JobReopenView.as_view(), name="hr-job-reopen"),
]
