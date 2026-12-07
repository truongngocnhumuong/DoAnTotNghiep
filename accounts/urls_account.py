"""URL cho nhóm chức năng "Tài khoản của tôi" (namespace `account:`)."""

from django.urls import path

from accounts.views import AccountPasswordChangeView, AccountUpdateView

app_name = "account"

urlpatterns = [
    path("", AccountUpdateView.as_view(), name="index"),
    path("doi-mat-khau/", AccountPasswordChangeView.as_view(), name="password-change"),
]
