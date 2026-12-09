"""
URL configuration for config project.
"""
from django.contrib import admin
from django.urls import include, path

admin.site.site_header = "Quản trị hệ thống tuyển dụng"
admin.site.site_title = "Tuyển dụng"
admin.site.index_title = "Bảng điều khiển phát triển"

handler403 = "django.views.defaults.permission_denied"
handler404 = "django.views.defaults.page_not_found"
handler500 = "django.views.defaults.server_error"

urlpatterns = [
    path("admin/", admin.site.urls),
    path("accounts/", include("accounts.urls")),
    path("tai-khoan/", include("accounts.urls_account")),
    path("ung-vien/lich-phong-van/", include("applications.urls_interview")),
    path("ung-vien/", include("accounts.urls_candidate")),
    path("quan-ly/cong-ty/", include("accounts.urls_hr")),
    path("applications/", include("applications.urls")),
    path("dashboard/", include("dashboard.urls")),
    path("thong-bao/", include("notifications.urls")),
    path("quan-tri/nhat-ky/", include("notifications.urls_admin")),
    path("quan-tri/", include("jobs.urls_admin")),
    path("quan-tri/", include("applications.urls_admin")),
    path("", include("jobs.urls")),
]
