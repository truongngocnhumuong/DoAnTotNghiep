"""
jobs/services.py

SubTask 13.3 — Chuyển trạng thái tin tuyển dụng theo bảng ở `spec.md` mục 4.

Các chuyển trạng thái dành cho HR của công ty sở hữu tin:
  • `publish_job`  : DRAFT  → OPEN   (đủ trường bắt buộc, deadline ≥ hôm nay)
  • `close_job`    : OPEN   → CLOSED
  • `reopen_job`   : CLOSED → OPEN   (deadline ≥ hôm nay, admin_closed = False)

Mỗi lần chuyển trạng thái đều ghi `AuditLog`. Hàm được bọc trong
`transaction.atomic()` để thay đổi trạng thái và bản ghi nhật ký cùng thành công
hoặc cùng rollback.
"""

from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from notifications.services import AuditAction, audit

from .models import JobPost


def _ensure_deadline_not_passed(job):
    """Hạn nộp phải không nằm trong quá khứ khi mở/đăng tin."""
    if job.deadline and job.deadline < timezone.localdate():
        raise ValidationError("Hạn nộp hồ sơ đã qua, không thể đăng tin.")


def _save_status(job, new_status):
    job.status = new_status
    job.save(update_fields=["status", "updated_at"])


@transaction.atomic
def publish_job(job, actor):
    """DRAFT → OPEN. Trả về JobPost sau khi cập nhật."""
    if job.status != JobPost.Status.DRAFT:
        raise ValidationError("Chỉ có thể đăng tin đang ở trạng thái Nháp.")
    if job.admin_closed:
        raise ValidationError("Tin đã bị quản trị viên đóng, không thể đăng.")
    _ensure_deadline_not_passed(job)

    _save_status(job, JobPost.Status.OPEN)
    audit(
        actor,
        AuditAction.JOB_PUBLISHED,
        target=job,
        detail="DRAFT → OPEN",
    )
    return job


@transaction.atomic
def close_job(job, actor):
    """OPEN → CLOSED."""
    if job.status != JobPost.Status.OPEN:
        raise ValidationError("Chỉ có thể đóng tin đang tuyển.")

    _save_status(job, JobPost.Status.CLOSED)
    audit(
        actor,
        AuditAction.JOB_CLOSED,
        target=job,
        detail="OPEN → CLOSED",
    )
    return job


@transaction.atomic
def reopen_job(job, actor):
    """CLOSED → OPEN. Chặn mở lại tin đã bị Admin đóng."""
    if job.status != JobPost.Status.CLOSED:
        raise ValidationError("Chỉ có thể mở lại tin đã đóng.")
    if job.admin_closed:
        raise ValidationError(
            "Tin đã bị quản trị viên đóng, chỉ quản trị viên mới có thể mở lại."
        )
    _ensure_deadline_not_passed(job)

    _save_status(job, JobPost.Status.OPEN)
    audit(
        actor,
        AuditAction.JOB_REOPENED,
        target=job,
        detail="CLOSED → OPEN",
    )
    return job
