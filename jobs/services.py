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
from django.urls import reverse
from django.utils import timezone

from notifications.services import AuditAction, NotificationType, audit, notify

from .models import JobPost


# ════════════════════════════════════════════════════════════════════════════
# SubTask 14.3 — Gợi ý việc làm cho Ứng viên (FR-C5, spec.md mục 6.6)
# ════════════════════════════════════════════════════════════════════════════


def _preferred_skills(profile):
    """Tách danh sách kỹ năng ưu tiên từ hồ sơ (bỏ phần tử rỗng)."""
    if profile is None or not profile.skills:
        return []
    return [skill.strip() for skill in profile.skills.split(",") if skill.strip()]


def _preferred_locations(profile):
    """Tách danh sách địa điểm ưu tiên từ hồ sơ (phân tách bằng dấu phẩy)."""
    if profile is None or not (profile.preferred_location or "").strip():
        return []
    return [
        location.strip().lower()
        for location in profile.preferred_location.split(",")
        if location.strip()
    ]


def _score_job(job, profile, skills, preferred_locations):
    """Tính điểm phù hợp của một tin với hồ sơ theo công thức spec.md mục 6.6.

    Trả về cặp ``(điểm, khớp_định_hướng)``. ``khớp_định_hướng`` là True khi tin khớp
    **danh mục, địa điểm hoặc vị trí mong muốn** — đây là điều kiện để tin được gợi ý
    và để gắn nhãn "Phù hợp sở thích". Hình thức làm việc và kỹ năng chỉ cộng điểm,
    không đủ để một tin lệch ngành/lệch địa điểm lọt vào danh sách gợi ý.
    """
    score = 0
    matches_direction = False

    # 3 · [job.category == profile.preferred_category] — chỉ tính khi hồ sơ có đặt
    # danh mục (tránh None == None khớp nhầm giữa hồ sơ trống và tin không danh mục).
    if (
        profile.preferred_category_id is not None
        and job.category_id == profile.preferred_category_id
    ):
        score += 3
        matches_direction = True

    # 2 · [một trong các địa điểm ưu tiên nằm trong job.location]
    job_location = (job.location or "").lower()
    if any(location in job_location for location in preferred_locations):
        score += 2
        matches_direction = True

    # 2 · [job.work_mode == profile.preferred_work_mode] — chỉ cộng điểm
    if profile.preferred_work_mode and job.work_mode == profile.preferred_work_mode:
        score += 2

    # 2 · [desired_position khác rỗng và nằm trong job.title]
    desired_position = (profile.desired_position or "").strip().lower()
    if desired_position and desired_position in (job.title or "").lower():
        score += 2
        matches_direction = True

    # min(5, số kỹ năng xuất hiện trong job.title + job.requirements) — chỉ cộng điểm
    haystack = f"{job.title or ''} {job.requirements or ''}".lower()
    skill_hits = sum(1 for skill in skills if skill.lower() in haystack)
    score += min(5, skill_hits)

    return score, matches_direction


def recommend_jobs(profile, applied_job_ids=None, limit=10):
    """Gợi ý việc làm cho Ứng viên theo công thức ở spec.md mục 6.6.

    Chỉ xét các tin đang mở (thỏa ``is_open_for_applications``) và chưa bị ứng viên
    nộp (loại các ``pk`` trong ``applied_job_ids``). Với mỗi tin tính điểm:

        điểm = 3·[danh mục] + 2·[địa điểm] + 2·[hình thức]
             + 2·[vị trí mong muốn] + min(5, số kỹ năng khớp)

    Chỉ gợi ý tin khớp ít nhất một tín hiệu định hướng: **danh mục, địa điểm hoặc vị
    trí mong muốn** (địa điểm ưu tiên tách theo dấu phẩy; nhãn "Phù hợp sở thích" gắn
    đúng theo các tín hiệu này). Hình thức làm việc và kỹ năng chỉ cộng điểm nên không
    làm xuất hiện những tin lệch ngành/lệch địa điểm.

    Lấy tối đa ``limit`` tin, sắp giảm dần theo điểm (hòa thì tin mới hơn đứng trước).
    Nếu ``profile`` là None/trống thì trả về các tin mới nhất (tối đa ``limit``) và KHÔNG
    gắn nhãn. Nếu hồ sơ đã có định hướng nhưng **không tin nào khớp** thì trả về danh sách
    rỗng (không đẩy ra những tin không liên quan tới hồ sơ).

    Trả về danh sách dict ``{"job": JobPost, "score": int, "is_match": bool}``.
    """
    # Import muộn để tránh vòng lặp import giữa services và views.
    from .views import open_jobs_queryset

    qs = open_jobs_queryset().select_related("category").order_by("-created_at")
    if applied_job_ids:
        qs = qs.exclude(pk__in=list(applied_job_ids))

    skills = _preferred_skills(profile)
    preferred_locations = _preferred_locations(profile)

    # Hồ sơ trống → trả tin mới nhất, không nhãn.
    profile_is_empty = profile is None or (
        profile.preferred_category_id is None
        and not preferred_locations
        and not (profile.preferred_work_mode or "").strip()
        and not (profile.desired_position or "").strip()
        and not skills
    )
    if profile_is_empty:
        return [{"job": job, "score": 0, "is_match": False} for job in qs[:limit]]

    scored = []
    for job in qs:
        score, matches_direction = _score_job(
            job, profile, skills, preferred_locations
        )
        if matches_direction:
            scored.append({"job": job, "score": score, "is_match": True})

    # Hồ sơ đã có định hướng nhưng không tin nào khớp → không gợi ý gì
    # (thay vì đẩy ra tin mới nhất không liên quan).
    if not scored:
        return []

    # Sắp giảm dần theo điểm; sort ổn định giữ thứ tự -created_at khi hòa điểm.
    scored.sort(key=lambda item: item["score"], reverse=True)
    return scored[:limit]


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


# ════════════════════════════════════════════════════════════════════════════
# SubTask 17.5 — Hành động quản trị của Admin trên tin tuyển dụng
# (FR-A2, spec.md mục 4 — bảng chuyển trạng thái dòng Admin)
# ════════════════════════════════════════════════════════════════════════════


@transaction.atomic
def admin_close_job(job, actor, reason):
    """OPEN → CLOSED do Admin đóng tin vi phạm (bắt buộc có lý do).

    Đặt ``admin_closed = True`` và lưu ``admin_note = reason`` để HR không tự mở
    lại được. Ghi ``AuditLog(JOB_ADMIN_CLOSED)`` và gửi thông báo ``JOB_CLOSED``
    cho HR sở hữu tin.
    """
    reason = (reason or "").strip()
    if not reason:
        raise ValidationError("Vui lòng nhập lý do đóng tin.")
    if job.status != JobPost.Status.OPEN:
        raise ValidationError("Chỉ có thể đóng tin đang tuyển.")

    job.status = JobPost.Status.CLOSED
    job.admin_closed = True
    job.admin_note = reason
    job.save(update_fields=["status", "admin_closed", "admin_note", "updated_at"])
    audit(
        actor,
        AuditAction.JOB_ADMIN_CLOSED,
        target=job,
        detail=f"OPEN → CLOSED; lý do: {reason}",
    )
    notify(
        job.created_by,
        NotificationType.JOB_CLOSED,
        "Tin tuyển dụng bị đóng bởi quản trị viên",
        f'Tin "{job.title}" đã bị quản trị viên đóng. Lý do: {reason}',
        reverse("jobs:hr-job-detail", args=[job.pk]),
    )
    return job


@transaction.atomic
def admin_reopen_job(job, actor):
    """CLOSED (admin_closed=True) → OPEN (admin_closed=False). Chỉ Admin."""
    if not job.admin_closed:
        raise ValidationError("Tin này không bị quản trị viên đóng.")
    if job.status != JobPost.Status.CLOSED:
        raise ValidationError("Chỉ có thể mở lại tin đã đóng.")

    job.status = JobPost.Status.OPEN
    job.admin_closed = False
    job.save(update_fields=["status", "admin_closed", "updated_at"])
    audit(
        actor,
        AuditAction.JOB_ADMIN_REOPENED,
        target=job,
        detail="CLOSED → OPEN (quản trị viên mở lại)",
    )
    return job
