"""URL cho nhóm chức năng doanh nghiệp của HR (namespace `company:`)."""

from django.urls import path

from accounts.views import CompanyUpdateView

app_name = "company"

urlpatterns = [
    path("", CompanyUpdateView.as_view(), name="update"),
]
