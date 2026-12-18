import os
import uuid

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import FileExtensionValidator, MinValueValidator
from django.db import models
from django.db.models import Q
from django.utils import timezone


class WorkMode(models.TextChoices):
    """Hình thức làm việc — dùng chung cho JobPost và CandidateProfile."""

    ONSITE = "ONSITE", "Tại văn phòng"
    HYBRID = "HYBRID", "Kết hợp"
    REMOTE = "REMOTE", "Làm từ xa"


def poster_upload_to(instance, filename):
    extension = os.path.splitext(filename)[1].lower()
    return f"posters/{uuid.uuid4().hex}{extension}"


def validate_poster_size(value):
    max_bytes = 2 * 1024 * 1024
    if value and getattr(value, "size", 0) > max_bytes:
        raise ValidationError("Dung lượng ảnh poster tối đa là 2 MB.")


class JobCategory(models.Model):
    """Danh mục ngành nghề IT."""

    name = models.CharField(max_length=100, unique=True)
    slug = models.SlugField(max_length=120, unique=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["name"]
        verbose_name = "Danh mục nghề"
        verbose_name_plural = "Danh mục nghề"

    def __str__(self):
        return self.name


class JobPost(models.Model):
    class Status(models.TextChoices):
        DRAFT = "DRAFT", "Nháp"
        OPEN = "OPEN", "Đang tuyển"
        CLOSED = "CLOSED", "Đã đóng"

    class EmploymentType(models.TextChoices):
        FULL_TIME = "FULL_TIME", "Toàn thời gian"
        PART_TIME = "PART_TIME", "Bán thời gian"
        INTERN = "INTERN", "Thực tập"
        FREELANCE = "FREELANCE", "Freelance"

    class Level(models.TextChoices):
        INTERN = "INTERN", "Thực tập sinh"
        FRESHER = "FRESHER", "Fresher"
        JUNIOR = "JUNIOR", "Junior"
        MIDDLE = "MIDDLE", "Middle"
        SENIOR = "SENIOR", "Senior"
        LEAD = "LEAD", "Trưởng nhóm"

    company = models.ForeignKey(
        "accounts.Company",
        on_delete=models.PROTECT,
        related_name="job_posts",
    )
    category = models.ForeignKey(
        JobCategory,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="job_posts",
    )
    title = models.CharField(max_length=200)
    location = models.CharField(max_length=150)
    employment_type = models.CharField(
        max_length=50,
        choices=EmploymentType.choices,
        default=EmploymentType.FULL_TIME,
    )
    work_mode = models.CharField(
        max_length=20,
        choices=WorkMode.choices,
        default=WorkMode.ONSITE,
    )
    level = models.CharField(
        max_length=20,
        choices=Level.choices,
        default=Level.FRESHER,
    )
    experience_years = models.PositiveSmallIntegerField(default=0)
    headcount = models.PositiveSmallIntegerField(
        default=1,
        validators=[MinValueValidator(1)],
    )
    salary_min = models.PositiveIntegerField(blank=True, null=True)
    salary_max = models.PositiveIntegerField(blank=True, null=True)
    description = models.TextField()
    requirements = models.TextField()
    benefits = models.TextField(blank=True)
    deadline = models.DateField()
    poster_image = models.ImageField(
        upload_to=poster_upload_to,
        blank=True,
        null=True,
        validators=[
            FileExtensionValidator(allowed_extensions=["jpg", "jpeg", "png"]),
            validate_poster_size,
        ],
    )
    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.DRAFT,
    )
    admin_closed = models.BooleanField(default=False)
    admin_note = models.TextField(blank=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="job_posts",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "Tin tuyển dụng"
        verbose_name_plural = "Tin tuyển dụng"
        constraints = [
            models.CheckConstraint(
                check=Q(salary_min__isnull=True)
                | Q(salary_max__isnull=True)
                | Q(salary_min__lte=models.F("salary_max")),
                name="jobpost_salary_min_lte_max",
            ),
        ]

    def __str__(self):
        return self.title

    def clean(self):
        super().clean()
        if self.salary_min is not None and self.salary_max is not None:
            if self.salary_min > self.salary_max:
                raise ValidationError(
                    {"salary_max": "Lương tối đa phải lớn hơn hoặc bằng lương tối thiểu."}
                )
        if self.created_by_id:
            created_by = self.created_by
            if created_by.role != created_by.Role.HR:
                raise ValidationError(
                    {"created_by": "Chỉ tài khoản Nhà tuyển dụng được tạo tin tuyển dụng."}
                )
            if self.company_id and self.company.owner_id != created_by.pk:
                raise ValidationError(
                    {"created_by": "Người đăng tin phải là chủ sở hữu công ty."}
                )
        if (
            self.status == self.Status.OPEN
            and self.deadline
            and self.deadline < timezone.localdate()
        ):
            raise ValidationError(
                {"deadline": "Hạn nộp không được nhỏ hơn ngày hiện tại khi tin đang mở tuyển."}
            )

    # ── Thuộc tính tính toán ─────────────────────────────────────────────
    @property
    def is_open_for_applications(self):
        return (
            self.status == self.Status.OPEN
            and self.deadline >= timezone.localdate()
            and not self.admin_closed
            and bool(self.created_by_id and self.created_by.is_active)
        )

    @property
    def is_expired(self):
        return self.status == self.Status.OPEN and self.deadline < timezone.localdate()

    @property
    def applicant_count(self):
        return self.applications.exclude(
            current_status="WITHDRAWN"
        ).count()

    @property
    def offered_count(self):
        """Số hồ sơ đã tới bước đề nghị nhận việc trở lên (OFFERED hoặc HIRED).

        Dùng cho tiến độ chỉ tiêu: ứng viên đã nhận việc (HIRED) vẫn được tính là
        đã lấp một vị trí, nên tiến độ không bị tụt khi hồ sơ chuyển OFFERED → HIRED.
        """
        return self.applications.filter(
            current_status__in=("OFFERED", "HIRED")
        ).count()

    @property
    def is_full(self):
        return self.offered_count >= self.headcount

    @property
    def days_left(self):
        return (self.deadline - timezone.localdate()).days

    @property
    def is_expiring(self):
        return 0 <= self.days_left <= 3

    @property
    def salary_display(self):
        if self.salary_min is None and self.salary_max is None:
            return "Thỏa thuận"
        if self.salary_min is not None and self.salary_max is not None:
            return f"{self.salary_min} - {self.salary_max} triệu"
        if self.salary_min is not None:
            return f"Từ {self.salary_min} triệu"
        return f"Đến {self.salary_max} triệu"

    def auto_close_if_expired(self):
        """Đóng tin nếu deadline đã qua. Trả về True nếu vừa đóng."""
        if self.is_expired:
            JobPost.objects.filter(pk=self.pk).update(status=self.Status.CLOSED)
            self.status = self.Status.CLOSED
            return True
        return False

    @classmethod
    def close_expired_jobs(cls):
        """Đóng hàng loạt tất cả tin OPEN đã quá deadline."""
        today = timezone.localdate()
        return cls.objects.filter(
            status=cls.Status.OPEN,
            deadline__lt=today,
        ).update(status=cls.Status.CLOSED)

    def jd_text_source(self):
        return " ".join(
            part.strip()
            for part in (self.title, self.description, self.requirements)
            if part
        )
