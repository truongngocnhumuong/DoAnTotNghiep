from django.core.exceptions import ValidationError
from django.http import Http404
from django.urls import reverse

from accounts.models import User, normalize_user_email


def get_hr_company(user):
    """Trả về công ty của HR; 404 nếu tài khoản chưa có doanh nghiệp.

    Dùng chung cho các view HR (jobs / applications / dashboard) để bảo đảm
    HR chỉ thao tác trên dữ liệu thuộc công ty mình.
    """
    company = getattr(user, "company", None)
    if company is None:
        raise Http404("Tài khoản chưa có thông tin doanh nghiệp.")
    return company


def get_role_redirect_url(user):
    if user.role in (User.Role.ADMIN, User.Role.HR):
        return reverse("dashboard:index")
    return reverse("jobs:home")


def validate_unique_normalized_email(email, instance=None):
    normalized = normalize_user_email(email)
    if not normalized:
        raise ValidationError("Email là bắt buộc.")
    queryset = User.objects.filter(email=normalized)
    if instance is not None and instance.pk:
        queryset = queryset.exclude(pk=instance.pk)
    if queryset.exists():
        raise ValidationError("Email này đã được sử dụng.")
    return normalized
