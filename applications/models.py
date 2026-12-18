from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.db.models import Q


class Application(models.Model):
    class Status(models.TextChoices):
        APPLIED = "APPLIED", "Mới ứng tuyển"
        REVIEWING = "REVIEWING", "Đang xem xét"
        INTERVIEW = "INTERVIEW", "Phỏng vấn"
        OFFERED = "OFFERED", "Đề nghị nhận việc"
        HIRED = "HIRED", "Đã nhận việc"
        REJECTED = "REJECTED", "Đã từ chối"
        WITHDRAWN = "WITHDRAWN", "Đã rút"

    class ScoringStatus(models.TextChoices):
        PENDING = "PENDING", "Chờ chấm"
        SCORED = "SCORED", "Đã chấm"
        EXTRACTION_FAILED = "EXTRACTION_FAILED", "Không đọc được CV"
        INSUFFICIENT_TEXT = "INSUFFICIENT_TEXT", "CV quá ít chữ"
        SCORING_FAILED = "SCORING_FAILED", "Lỗi chấm điểm"

    job_post = models.ForeignKey(
        "jobs.JobPost",
        on_delete=models.CASCADE,
        related_name="applications",
    )
    candidate = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="applications",
    )
    cv = models.ForeignKey(
        "accounts.CandidateCV",
        on_delete=models.PROTECT,
        related_name="applications",
    )
    scoring_status = models.CharField(
        max_length=30,
        choices=ScoringStatus.choices,
        default=ScoringStatus.PENDING,
    )
    similarity_score = models.FloatField(
        blank=True,
        null=True,
        validators=[MinValueValidator(0.0), MaxValueValidator(1.0)],
    )
    ranking_position = models.IntegerField(blank=True, null=True)
    current_status = models.CharField(
        max_length=30,
        choices=Status.choices,
        default=Status.APPLIED,
    )
    applied_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-applied_at"]
        verbose_name = "Hồ sơ ứng tuyển"
        verbose_name_plural = "Hồ sơ ứng tuyển"
        constraints = [
            models.UniqueConstraint(
                fields=["job_post", "candidate"],
                name="unique_application_per_job_candidate",
            ),
            models.CheckConstraint(
                check=Q(similarity_score__isnull=True)
                | (Q(similarity_score__gte=0) & Q(similarity_score__lte=1)),
                name="application_similarity_score_range",
            ),
            models.CheckConstraint(
                check=Q(scoring_status="SCORED")
                | (Q(similarity_score__isnull=True) & Q(ranking_position__isnull=True)),
                name="application_score_only_when_scored",
            ),
        ]

    def __str__(self):
        return f"{self.candidate.full_name} - {self.job_post.title}"

    def clean(self):
        super().clean()
        if self.candidate_id and self.candidate.role != self.candidate.Role.CANDIDATE:
            raise ValidationError({"candidate": "Chỉ tài khoản Ứng viên được nộp hồ sơ."})
        if self.cv_id and self.candidate_id and self.cv.candidate_id != self.candidate_id:
            raise ValidationError({"cv": "CV phải thuộc về chính ứng viên nộp hồ sơ."})
        if not self.pk and self.job_post_id and not self.job_post.is_open_for_applications:
            raise ValidationError({"job_post": "Tin tuyển dụng này không còn nhận hồ sơ."})
        if self.scoring_status != self.ScoringStatus.SCORED:
            if self.similarity_score is not None or self.ranking_position is not None:
                raise ValidationError(
                    "Điểm phù hợp và thứ hạng chỉ được gán khi chấm thành công."
                )
        elif self.similarity_score is None:
            raise ValidationError(
                {"similarity_score": "Hồ sơ đã chấm phải có điểm phù hợp."}
            )


class ApplicationStatusHistory(models.Model):
    application = models.ForeignKey(
        Application,
        on_delete=models.CASCADE,
        related_name="status_history",
    )
    from_status = models.CharField(
        max_length=30,
        choices=Application.Status.choices,
        blank=True,
        null=True,
    )
    to_status = models.CharField(max_length=30, choices=Application.Status.choices)
    changed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="status_changes",
    )
    note = models.TextField(blank=True, null=True)
    changed_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-changed_at"]
        verbose_name = "Lịch sử trạng thái"
        verbose_name_plural = "Lịch sử trạng thái"

    def __str__(self):
        return f"{self.application} -> {self.to_status}"

    def is_initial_applied_record(self):
        return not self.from_status and self.to_status == Application.Status.APPLIED

    def clean(self):
        super().clean()
        if not self.changed_by_id:
            raise ValidationError({"changed_by": "Người thực hiện thay đổi là bắt buộc."})

        changed_by = self.changed_by

        # Bản ghi nộp hồ sơ đầu tiên — do chính Ứng viên thực hiện
        if self.is_initial_applied_record():
            if changed_by.role != changed_by.Role.CANDIDATE:
                raise ValidationError(
                    {"changed_by": "Bản ghi nộp hồ sơ phải do chính ứng viên thực hiện."}
                )
            if self.application_id and changed_by.pk != self.application.candidate_id:
                raise ValidationError(
                    {"changed_by": "Người nộp phải là ứng viên của hồ sơ này."}
                )
            return

        # Ứng viên rút hồ sơ
        if (
            self.to_status == Application.Status.WITHDRAWN
            and changed_by.role == changed_by.Role.CANDIDATE
        ):
            if self.application_id and changed_by.pk != self.application.candidate_id:
                raise ValidationError(
                    {"changed_by": "Người rút phải là ứng viên của hồ sơ này."}
                )
            return

        if changed_by.role != changed_by.Role.HR:
            raise ValidationError(
                {"changed_by": "Chỉ Nhà tuyển dụng được đổi trạng thái hồ sơ."}
            )


class InterviewNote(models.Model):
    class FeedbackResult(models.TextChoices):
        SUITABLE = "SUITABLE", "Phù hợp"
        NOT_SUITABLE = "NOT_SUITABLE", "Không phù hợp"
        CONSIDERING = "CONSIDERING", "Đang xem xét"

    application = models.ForeignKey(
        Application,
        on_delete=models.CASCADE,
        related_name="interview_notes",
    )
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="interview_notes",
    )
    title = models.CharField(max_length=200)
    content = models.TextField()
    interview_round = models.CharField(max_length=50, blank=True, null=True)
    feedback_result = models.CharField(
        max_length=20,
        choices=FeedbackResult.choices,
        blank=True,
        null=True,
        verbose_name="Kết quả đánh giá",
    )
    is_visible_to_candidate = models.BooleanField(
        default=False,
        verbose_name="Hiển thị cho ứng viên",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "Ghi chú phỏng vấn"
        verbose_name_plural = "Ghi chú phỏng vấn"

    def __str__(self):
        return self.title

    def clean(self):
        super().clean()
        if self.created_by_id and self.created_by.role != self.created_by.Role.HR:
            raise ValidationError(
                {"created_by": "Chỉ Nhà tuyển dụng được tạo ghi chú phỏng vấn."}
            )


class InterviewSchedule(models.Model):
    class Mode(models.TextChoices):
        ONLINE = "ONLINE", "Trực tuyến"
        OFFLINE = "OFFLINE", "Trực tiếp"

    class Status(models.TextChoices):
        PROPOSED = "PROPOSED", "Chờ xác nhận"
        CONFIRMED = "CONFIRMED", "Đã xác nhận"
        RESCHEDULE_REQUESTED = "RESCHEDULE_REQUESTED", "Đề nghị đổi lịch"
        CANCELLED = "CANCELLED", "Đã hủy"
        COMPLETED = "COMPLETED", "Đã hoàn thành"

    application = models.ForeignKey(
        Application,
        on_delete=models.CASCADE,
        related_name="schedules",
    )
    round_name = models.CharField(max_length=50)
    scheduled_at = models.DateTimeField()
    duration_minutes = models.PositiveSmallIntegerField(
        default=60,
        validators=[MinValueValidator(15), MaxValueValidator(240)],
    )
    mode = models.CharField(max_length=10, choices=Mode.choices, default=Mode.ONLINE)
    location = models.CharField(max_length=255, blank=True)
    note = models.TextField(blank=True)
    status = models.CharField(
        max_length=30,
        choices=Status.choices,
        default=Status.PROPOSED,
    )
    requested_time = models.DateTimeField(blank=True, null=True)
    request_reason = models.TextField(blank=True)
    reschedule_count = models.PositiveSmallIntegerField(default=0)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="created_schedules",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-scheduled_at"]
        verbose_name = "Lịch phỏng vấn"
        verbose_name_plural = "Lịch phỏng vấn"

    def __str__(self):
        return f"{self.round_name} - {self.application}"

    def clean(self):
        super().clean()
        if self.created_by_id and self.created_by.role != self.created_by.Role.HR:
            raise ValidationError(
                {"created_by": "Chỉ Nhà tuyển dụng được tạo lịch phỏng vấn."}
            )
