import os
import uuid

from django.conf import settings
from django.contrib.auth.models import AbstractUser
from django.contrib.auth.models import UserManager as DjangoUserManager
from django.core.exceptions import ValidationError
from django.core.validators import (
    FileExtensionValidator,
    MaxValueValidator,
    RegexValidator,
)
from django.db import models
from django.db.models import Q

from jobs.models import WorkMode

# ────────────────────────────────────────────────────────────────────────────
# Validator dùng chung
# ────────────────────────────────────────────────────────────────────────────

phone_validator = RegexValidator(
    r"^\d{9,11}$",
    "Số điện thoại phải gồm 9 đến 11 chữ số.",
)

tax_code_validator = RegexValidator(
    r"^(\d{10}|\d{13})$",
    "Mã số thuế phải gồm 10 hoặc 13 chữ số.",
)


def normalize_user_email(email):
    if email is None:
        return email
    return str(email).strip().lower()


class UserManager(DjangoUserManager):
    @classmethod
    def normalize_email(cls, email):
        email = super().normalize_email(email)
        return normalize_user_email(email)

    def _create_user(self, username, email, password, **extra_fields):
        if not username:
            raise ValueError("Tên đăng nhập là bắt buộc.")
        if email is None or not str(email).strip():
            raise ValueError("Email là bắt buộc.")
        if not extra_fields.get("full_name"):
            raise ValueError("Họ tên là bắt buộc.")
        extra_fields.setdefault("role", User.Role.CANDIDATE)
        return super()._create_user(username, email, password, **extra_fields)

    def create_superuser(self, username, email=None, password=None, **extra_fields):
        extra_fields.setdefault("role", User.Role.ADMIN)
        extra_fields.setdefault("is_staff", True)
        extra_fields.setdefault("is_superuser", True)
        return super().create_superuser(username, email, password, **extra_fields)


class User(AbstractUser):
    class Role(models.TextChoices):
        ADMIN = "ADMIN", "Quản trị"
        HR = "HR", "Nhà tuyển dụng"
        CANDIDATE = "CANDIDATE", "Ứng viên"

    email = models.EmailField(max_length=254, unique=True)
    full_name = models.CharField(max_length=150)
    role = models.CharField(
        max_length=20,
        choices=Role.choices,
        default=Role.CANDIDATE,
    )
    phone = models.CharField(
        max_length=20,
        blank=True,
        null=True,
        validators=[phone_validator],
    )

    objects = UserManager()

    REQUIRED_FIELDS = ["email", "full_name", "role"]

    class Meta:
        ordering = ["username"]
        verbose_name = "Người dùng"
        verbose_name_plural = "Người dùng"

    def __str__(self):
        return f"{self.full_name or self.username} ({self.get_role_display()})"

    def clean(self):
        super().clean()
        if not self.email or not str(self.email).strip():
            raise ValidationError({"email": "Email là bắt buộc."})
        self.email = normalize_user_email(self.email)
        if not self.full_name or not str(self.full_name).strip():
            raise ValidationError({"full_name": "Họ tên là bắt buộc."})
        if not self.role:
            raise ValidationError({"role": "Vai trò là bắt buộc."})

    def save(self, *args, **kwargs):
        if self.email:
            self.email = normalize_user_email(self.email)
        super().save(*args, **kwargs)

    @property
    def is_admin_role(self):
        return self.role == self.Role.ADMIN

    @property
    def is_hr_role(self):
        return self.role == self.Role.HR

    @property
    def is_candidate_role(self):
        return self.role == self.Role.CANDIDATE


# ════════════════════════════════════════════════════════════════════════════
# SubTask 11.2 — CandidateProfile, CandidateCV, Company
# ════════════════════════════════════════════════════════════════════════════

def candidate_cv_upload_to(instance, filename):
    extension = os.path.splitext(filename)[1].lower()
    return f"cvs/{uuid.uuid4().hex}{extension}"


def validate_cv_file_size(value):
    max_bytes = 5 * 1024 * 1024
    if value and getattr(value, "size", 0) > max_bytes:
        raise ValidationError("Dung lượng CV tối đa là 5 MB.")


class CandidateProfile(models.Model):
    """Hồ sơ cá nhân của Ứng viên (học vấn, kinh nghiệm, kỹ năng, mong muốn)."""

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="profile",
    )
    desired_position = models.CharField(max_length=150, blank=True)
    education = models.CharField(max_length=255, blank=True)
    experience = models.TextField(blank=True)
    experience_years = models.PositiveSmallIntegerField(
        blank=True,
        null=True,
        validators=[MaxValueValidator(50)],
    )
    expected_salary = models.CharField(max_length=100, blank=True)
    living_area = models.CharField(max_length=150, blank=True)
    skills = models.TextField(blank=True)
    preferred_work_mode = models.CharField(
        max_length=20,
        choices=WorkMode.choices,
        blank=True,
    )
    preferred_category = models.ForeignKey(
        "jobs.JobCategory",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="preferred_by_profiles",
    )
    preferred_location = models.CharField(max_length=100, blank=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Hồ sơ ứng viên"
        verbose_name_plural = "Hồ sơ ứng viên"

    def __str__(self):
        return f"Hồ sơ: {self.user.full_name or self.user.username}"

    @property
    def skill_list(self):
        """Tách kỹ năng theo dấu phẩy, bỏ phần tử rỗng."""
        if not self.skills:
            return []
        return [s.strip() for s in self.skills.split(",") if s.strip()]


class CandidateCV(models.Model):
    """CV của Ứng viên — tối đa 5 CV, một CV mặc định."""

    class ExtractionStatus(models.TextChoices):
        PENDING = "PENDING", "Chờ trích xuất"
        OK = "OK", "Đã trích xuất"
        EXTRACTION_FAILED = "EXTRACTION_FAILED", "Không đọc được CV"
        INSUFFICIENT_TEXT = "INSUFFICIENT_TEXT", "CV quá ít chữ"

    candidate = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="cvs",
    )
    title = models.CharField(max_length=100)
    file = models.FileField(
        upload_to=candidate_cv_upload_to,
        validators=[
            FileExtensionValidator(allowed_extensions=["pdf", "docx"]),
            validate_cv_file_size,
        ],
    )
    original_name = models.CharField(max_length=255)
    cv_text = models.TextField(blank=True, null=True)
    extraction_status = models.CharField(
        max_length=30,
        choices=ExtractionStatus.choices,
        default=ExtractionStatus.PENDING,
    )
    is_default = models.BooleanField(default=False)
    uploaded_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-uploaded_at"]
        verbose_name = "CV ứng viên"
        verbose_name_plural = "CV ứng viên"
        constraints = [
            models.UniqueConstraint(
                fields=["candidate"],
                condition=Q(is_default=True),
                name="unique_default_cv_per_candidate",
            ),
        ]

    def __str__(self):
        return f"{self.title} ({self.candidate.full_name or self.candidate.username})"


class Company(models.Model):
    """Doanh nghiệp gắn với một tài khoản HR."""

    owner = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="company",
    )
    name = models.CharField(max_length=200)
    tax_code = models.CharField(max_length=20, blank=True, validators=[tax_code_validator])
    address = models.CharField(max_length=255, blank=True)
    city = models.CharField(max_length=100, blank=True)
    website = models.URLField(blank=True)
    description = models.TextField(blank=True)
    contact_email = models.EmailField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Công ty"
        verbose_name_plural = "Công ty"

    def __str__(self):
        return self.name

    def save(self, *args, **kwargs):
        if self.contact_email:
            self.contact_email = normalize_user_email(self.contact_email)
        super().save(*args, **kwargs)
