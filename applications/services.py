"""
applications/services.py

Pipeline chấm điểm CV-JD bằng TF-IDF + Cosine Similarity (spec.md mục 7).

Trích xuất văn bản CV đã chuyển sang lúc tải CV (`accounts/services.py`); ở đây
chỉ đọc `cv.cv_text` và `cv.extraction_status` của `CandidateCV`.

Các hàm công khai:
  • `preprocess_text(text)`     — chuẩn hóa văn bản (dùng chung CV và JD).
  • `rescore_job(job_or_id)`    — tính lại điểm & thứ hạng toàn bộ hồ sơ của 1 tin.
  • `recompute_ranking(job)`    — bí danh của `rescore_job` (gọi sau khi rút hồ sơ).
  • `score_applications_for_job(job_post_id)` — bí danh tương thích ngược, dùng bởi
    `jobs/views.py::HRJobUpdateView._trigger_rescore`.
  • Nghiệp vụ lịch phỏng vấn (spec.md mục 8):
    `create_interview_schedule`, `update_interview_schedule`,
    `confirm_interview_schedule`, `request_interview_reschedule`,
    `process_interview_reschedule`, `complete_interview_schedule`,
    `cancel_interview_schedule`.

Quy tắc bất biến:
  • MIN_TEXT_LENGTH = 100 ký tự sau tiền xử lý → INSUFFICIENT_TEXT.
  • Corpus = [JD] + CV hợp lệ của hồ sơ KHÔNG `WITHDRAWN`, `extraction_status = OK`.
  • Chỉ fit ĐÚNG MỘT `TfidfVectorizer` trên toàn corpus của một tin.
  • Khi lỗi: SCORING_FAILED / EXTRACTION_FAILED / INSUFFICIENT_TEXT, điểm & thứ hạng NULL.
  • KHÔNG bao giờ gán `0` làm giá trị cho thất bại.
  • Cập nhật qua `Application.objects.filter().update()` để tránh trigger `full_clean()`
    constraint (application_score_only_when_scored).
"""

import logging
import re

from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.urls import reverse
from django.utils import timezone

from notifications.services import AuditAction, NotificationType, audit, notify

logger = logging.getLogger(__name__)

# ────────────────────────────────────────────────────────────────────────────
# Hằng số
# ────────────────────────────────────────────────────────────────────────────
MIN_TEXT_LENGTH = 100  # ký tự sau tiền xử lý; ít hơn → INSUFFICIENT_TEXT

# Trạng thái lịch phỏng vấn đang hoạt động (trùng với views.ACTIVE_SCHEDULE_STATUSES)
ACTIVE_SCHEDULE_STATUSES = {
    "PROPOSED",
    "CONFIRMED",
    "RESCHEDULE_REQUESTED",
}

# Số lần đề nghị đổi lịch tối đa cho một lịch phỏng vấn
MAX_RESCHEDULE_COUNT = 2


# ════════════════════════════════════════════════════════════════════════════
# Tiền xử lý văn bản
# ════════════════════════════════════════════════════════════════════════════

def preprocess_text(text: str) -> str:
    """
    Chuẩn hóa văn bản trước khi đưa vào TF-IDF:
      1. Lowercase
      2. Loại bỏ ký tự đặc biệt (giữ chữ cái, số, khoảng trắng — bao gồm tiếng Việt)
      3. Thu gọn khoảng trắng thừa
      4. Strip đầu/cuối
    """
    if not text:
        return ""
    text = text.lower()
    text = re.sub(r"[^\w\s]", " ", text, flags=re.UNICODE)
    text = re.sub(r"\s+", " ", text)
    return text.strip()


# ════════════════════════════════════════════════════════════════════════════
# Tính lại điểm & thứ hạng cho toàn bộ corpus của một tin (spec.md mục 7 Bước 7)
# ════════════════════════════════════════════════════════════════════════════

def rescore_job(job_or_id) -> None:
    """
    Tính lại điểm phù hợp và thứ hạng cho tất cả hồ sơ của một `JobPost`.

    Tham số `job_or_id` có thể là `JobPost` hoặc khoá chính (int).

    Điều kiện hồ sơ hợp lệ tham gia corpus:
      - `current_status != WITHDRAWN`
      - `cv.extraction_status == OK`
      - `preprocess_text(cv.cv_text)` >= MIN_TEXT_LENGTH ký tự

    Hồ sơ không đủ điều kiện:
      - `EXTRACTION_FAILED` → scoring_status = EXTRACTION_FAILED
      - `INSUFFICIENT_TEXT` hoặc text quá ngắn → scoring_status = INSUFFICIENT_TEXT
      - còn lại (PENDING) → giữ PENDING
      Luôn đặt similarity_score = NULL, ranking_position = NULL (KHÔNG gán 0).

    Chạy trong `transaction.atomic()`.
    """
    from accounts.models import CandidateCV
    from applications.models import Application
    from jobs.models import JobPost

    # ── Lấy JobPost ──────────────────────────────────────────────────────
    if isinstance(job_or_id, JobPost):
        job = job_or_id
    else:
        try:
            job = JobPost.objects.get(pk=job_or_id)
        except JobPost.DoesNotExist:
            logger.error("rescore_job: JobPost id=%s không tồn tại.", job_or_id)
            return

    jd_processed = preprocess_text(job.jd_text_source())

    # ── Lấy tất cả hồ sơ của tin ─────────────────────────────────────────
    all_apps = list(Application.objects.filter(job_post=job).select_related("cv"))

    with transaction.atomic():
        # ── JD quá ngắn: giữ tất cả ở PENDING, không chấm ────────────────
        if len(jd_processed) < MIN_TEXT_LENGTH:
            logger.warning(
                "JD quá ngắn để chấm điểm [job=%s]: %d ký tự.", job.pk, len(jd_processed)
            )
            Application.objects.filter(pk__in=[a.pk for a in all_apps]).update(
                scoring_status=Application.ScoringStatus.PENDING,
                similarity_score=None,
                ranking_position=None,
            )
            return

        # ── Phân loại hồ sơ ──────────────────────────────────────────────
        # Hồ sơ WITHDRAWN không tham gia corpus và cũng không được xếp hạng.
        eligible = []                 # (app, processed_text) — tham gia corpus
        extraction_failed_ids = []
        insufficient_ids = []
        pending_ids = []

        for app in all_apps:
            cv = app.cv
            text = preprocess_text(cv.cv_text or "")
            is_eligible = (
                app.current_status != Application.Status.WITHDRAWN
                and cv.extraction_status == CandidateCV.ExtractionStatus.OK
                and len(text) >= MIN_TEXT_LENGTH
            )
            if is_eligible:
                eligible.append((app, text))
            elif cv.extraction_status == CandidateCV.ExtractionStatus.EXTRACTION_FAILED:
                extraction_failed_ids.append(app.pk)
            elif cv.extraction_status == CandidateCV.ExtractionStatus.INSUFFICIENT_TEXT or len(text) < MIN_TEXT_LENGTH:
                insufficient_ids.append(app.pk)
            else:
                # PENDING hoặc hồ sơ đã rút nhưng CV vẫn đọc được → gỡ khỏi xếp hạng
                pending_ids.append(app.pk)

        # Cập nhật hồ sơ không đủ điều kiện (điểm & thứ hạng NULL)
        if extraction_failed_ids:
            Application.objects.filter(pk__in=extraction_failed_ids).update(
                scoring_status=Application.ScoringStatus.EXTRACTION_FAILED,
                similarity_score=None,
                ranking_position=None,
            )
        if insufficient_ids:
            Application.objects.filter(pk__in=insufficient_ids).update(
                scoring_status=Application.ScoringStatus.INSUFFICIENT_TEXT,
                similarity_score=None,
                ranking_position=None,
            )
        if pending_ids:
            Application.objects.filter(pk__in=pending_ids).update(
                scoring_status=Application.ScoringStatus.PENDING,
                similarity_score=None,
                ranking_position=None,
            )

        # ── Không có CV hợp lệ → không fit ───────────────────────────────
        if not eligible:
            logger.info("Không có hồ sơ hợp lệ để chấm điểm [job=%s].", job.pk)
            return

        eligible_ids = [app.pk for app, _ in eligible]

        # ── Fit TF-IDF trên toàn corpus (JD ở index 0) ───────────────────
        try:
            from sklearn.feature_extraction.text import TfidfVectorizer
            from sklearn.metrics.pairwise import cosine_similarity

            corpus = [jd_processed] + [text for _, text in eligible]
            vectorizer = TfidfVectorizer(
                sublinear_tf=True,
                min_df=1,
                analyzer="word",
                token_pattern=r"(?u)\b\w+\b",
            )
            tfidf_matrix = vectorizer.fit_transform(corpus)
        except Exception as exc:  # noqa: BLE001 — lỗi thư viện/vector rỗng
            logger.error("TF-IDF fit thất bại [job=%s]: %s", job.pk, exc)
            Application.objects.filter(pk__in=eligible_ids).update(
                scoring_status=Application.ScoringStatus.SCORING_FAILED,
                similarity_score=None,
                ranking_position=None,
            )
            return

        # ── Cosine similarity: JD vs từng CV (giá trị ∈ [0, 1]) ──────────
        try:
            jd_vector = tfidf_matrix[0]
            cv_matrix = tfidf_matrix[1:]
            similarities = cosine_similarity(jd_vector, cv_matrix).flatten()
        except Exception as exc:  # noqa: BLE001
            logger.error("Tính cosine thất bại [job=%s]: %s", job.pk, exc)
            Application.objects.filter(pk__in=eligible_ids).update(
                scoring_status=Application.ScoringStatus.SCORING_FAILED,
                similarity_score=None,
                ranking_position=None,
            )
            return

        # ── Xếp hạng: điểm cao trước; hòa ưu tiên applied_at sớm rồi id nhỏ ─
        ranked_indexes = sorted(
            range(len(eligible)),
            key=lambda i: (-float(similarities[i]), eligible[i][0].applied_at, eligible[i][0].pk),
        )

        for rank, idx in enumerate(ranked_indexes, start=1):
            app = eligible[idx][0]
            Application.objects.filter(pk=app.pk).update(
                scoring_status=Application.ScoringStatus.SCORED,
                similarity_score=round(float(similarities[idx]), 6),
                ranking_position=rank,
            )

        logger.info(
            "Chấm điểm hoàn tất [job=%s]: %d hồ sơ được chấm.", job.pk, len(eligible)
        )


def recompute_ranking(job_post) -> None:
    """Bí danh của `rescore_job` — dùng sau khi một hồ sơ bị rút (mục 6.8)."""
    return rescore_job(job_post)


def score_applications_for_job(job_post_id) -> None:
    """
    Bí danh tương thích ngược của `rescore_job`.
    Được gọi bởi `jobs/views.py::HRJobUpdateView._trigger_rescore` khi JD thay đổi.
    """
    return rescore_job(job_post_id)


# ════════════════════════════════════════════════════════════════════════════
# Lịch phỏng vấn (spec.md mục 8 — "Lịch phỏng vấn")
# ════════════════════════════════════════════════════════════════════════════

def _ensure_future_time(value, message="Thời gian phỏng vấn phải ở tương lai."):
    """Bảo đảm thời điểm truyền vào nằm sau hiện tại."""
    if value is None:
        raise ValidationError(message)
    if value <= timezone.now():
        raise ValidationError(message)


def _schedule_candidate_link():
    """Đường dẫn để ứng viên mở danh sách lịch phỏng vấn."""
    try:
        return reverse("interviews:list")
    except Exception:  # noqa: BLE001 — namespace có thể chưa đăng ký khi test tách rời
        return ""


def _schedule_manage_link(schedule):
    """Đường dẫn để HR mở trang xử lý lịch phỏng vấn."""
    try:
        return reverse("applications:schedule-manage", args=[schedule.pk])
    except Exception:  # noqa: BLE001
        return ""


def _ensure_hr_owns_application(actor, application):
    """Chỉ HR sở hữu công ty của tin tuyển dụng mới được thao tác lịch."""
    from accounts.models import User

    if actor is None or getattr(actor, "role", None) != User.Role.HR:
        raise PermissionDenied("Chỉ Nhà tuyển dụng được quản lý lịch phỏng vấn.")
    company = getattr(actor, "company", None)
    if company is None or application.job_post.company_id != company.pk:
        raise PermissionDenied("Bạn không có quyền với hồ sơ này.")


def create_interview_schedule(
    application,
    actor,
    *,
    round_name,
    scheduled_at,
    duration_minutes,
    mode,
    location="",
    note="",
):
    """
    Tạo lịch phỏng vấn cho một hồ sơ (HR của công ty sở hữu tin).

    Điều kiện:
      • Chỉ HR của công ty sở hữu tin tuyển dụng.
      • Hồ sơ phải ở trạng thái INTERVIEW hoặc REVIEWING.
        Nếu đang REVIEWING → tự động chuyển sang INTERVIEW (cùng giao dịch)
        và ghi `ApplicationStatusHistory`.
      • `scheduled_at` phải ở tương lai.
      • Không được tạo lịch thứ hai khi hồ sơ đang có lịch hoạt động.
    """
    from applications.models import Application, ApplicationStatusHistory, InterviewSchedule

    _ensure_hr_owns_application(actor, application)

    _ensure_future_time(scheduled_at)

    if application.current_status not in {
        Application.Status.INTERVIEW,
        Application.Status.REVIEWING,
    }:
        raise ValidationError(
            "Chỉ có thể đặt lịch cho hồ sơ đang xem xét hoặc phỏng vấn."
        )

    active_exists = application.schedules.filter(
        status__in=ACTIVE_SCHEDULE_STATUSES
    ).exists()
    if active_exists:
        raise ValidationError("Hồ sơ đang có một lịch phỏng vấn chưa kết thúc.")

    with transaction.atomic():
        if application.current_status == Application.Status.REVIEWING:
            old_status = application.current_status
            Application.objects.filter(pk=application.pk).update(
                current_status=Application.Status.INTERVIEW
            )
            ApplicationStatusHistory.objects.create(
                application=application,
                from_status=old_status,
                to_status=Application.Status.INTERVIEW,
                changed_by=actor,
                note="Đặt lịch phỏng vấn",
            )
            application.current_status = Application.Status.INTERVIEW

        schedule = InterviewSchedule.objects.create(
            application=application,
            round_name=round_name,
            scheduled_at=scheduled_at,
            duration_minutes=duration_minutes,
            mode=mode,
            location=location or "",
            note=note or "",
            status=InterviewSchedule.Status.PROPOSED,
            created_by=actor,
        )

        notify(
            application.candidate,
            NotificationType.INTERVIEW_SCHEDULED,
            "Lịch phỏng vấn mới",
            (
                f'Bạn có lịch phỏng vấn vòng "{round_name}" cho vị trí '
                f'"{application.job_post.title}" vào '
                f'{timezone.localtime(scheduled_at).strftime("%d/%m/%Y %H:%M")}.'
            ),
            _schedule_candidate_link(),
        )
        audit(
            actor,
            AuditAction.INTERVIEW_SCHEDULED,
            target=schedule,
            detail=f"Tạo lịch vòng '{round_name}' cho hồ sơ #{application.pk}",
        )

    return schedule


def update_interview_schedule(schedule, actor, **fields):
    """HR cập nhật lịch chưa kết thúc (PROPOSED / RESCHEDULE_REQUESTED)."""
    from applications.models import InterviewSchedule

    _ensure_hr_owns_application(actor, schedule.application)

    if schedule.status not in {
        InterviewSchedule.Status.PROPOSED,
        InterviewSchedule.Status.RESCHEDULE_REQUESTED,
    }:
        raise ValidationError("Chỉ có thể sửa lịch đang chờ xác nhận.")

    if "scheduled_at" in fields:
        _ensure_future_time(fields["scheduled_at"])

    allowed = {"round_name", "scheduled_at", "duration_minutes", "mode", "location", "note"}
    changed = {key: value for key, value in fields.items() if key in allowed}

    with transaction.atomic():
        for key, value in changed.items():
            setattr(schedule, key, value)
        schedule.save()
        audit(
            actor,
            AuditAction.INTERVIEW_SCHEDULED,
            target=schedule,
            detail=f"Cập nhật lịch vòng '{schedule.round_name}'",
        )

    return schedule


def confirm_interview_schedule(schedule, candidate):
    """Ứng viên xác nhận lịch đang PROPOSED → CONFIRMED; thông báo HR."""
    from applications.models import InterviewSchedule

    if schedule.status != InterviewSchedule.Status.PROPOSED:
        raise ValidationError("Chỉ có thể xác nhận lịch đang chờ xác nhận.")
    if schedule.application.candidate_id != getattr(candidate, "pk", None):
        raise PermissionDenied("Bạn không có quyền với lịch phỏng vấn này.")

    with transaction.atomic():
        InterviewSchedule.objects.filter(pk=schedule.pk).update(
            status=InterviewSchedule.Status.CONFIRMED
        )
        schedule.status = InterviewSchedule.Status.CONFIRMED

        notify(
            schedule.application.job_post.created_by,
            NotificationType.INTERVIEW_CONFIRMED,
            "Ứng viên xác nhận lịch phỏng vấn",
            (
                f'{candidate.full_name} đã xác nhận lịch vòng '
                f'"{schedule.round_name}" cho vị trí '
                f'"{schedule.application.job_post.title}".'
            ),
            _schedule_manage_link(schedule),
        )
    return schedule


def request_interview_reschedule(schedule, candidate, requested_time, reason):
    """Ứng viên đề nghị đổi lịch (tối đa 2 lần) → RESCHEDULE_REQUESTED."""
    from applications.models import InterviewSchedule

    if schedule.application.candidate_id != getattr(candidate, "pk", None):
        raise PermissionDenied("Bạn không có quyền với lịch phỏng vấn này.")

    if schedule.status not in {
        InterviewSchedule.Status.PROPOSED,
        InterviewSchedule.Status.CONFIRMED,
    }:
        raise ValidationError("Chỉ có thể đề nghị đổi lịch đang chờ xác nhận hoặc đã xác nhận.")

    if schedule.reschedule_count >= MAX_RESCHEDULE_COUNT:
        raise ValidationError(
            f"Bạn đã đề nghị đổi lịch {MAX_RESCHEDULE_COUNT} lần cho lịch này."
        )

    _ensure_future_time(
        requested_time, "Thời gian đề xuất phải ở tương lai."
    )

    with transaction.atomic():
        InterviewSchedule.objects.filter(pk=schedule.pk).update(
            status=InterviewSchedule.Status.RESCHEDULE_REQUESTED,
            requested_time=requested_time,
            request_reason=reason or "",
            reschedule_count=schedule.reschedule_count + 1,
        )
        schedule.status = InterviewSchedule.Status.RESCHEDULE_REQUESTED
        schedule.requested_time = requested_time
        schedule.request_reason = reason or ""
        schedule.reschedule_count += 1

        notify(
            schedule.application.job_post.created_by,
            NotificationType.INTERVIEW_RESCHEDULE_REQUEST,
            "Ứng viên đề nghị đổi lịch",
            (
                f'{candidate.full_name} đề nghị đổi lịch vòng '
                f'"{schedule.round_name}" sang '
                f'{timezone.localtime(requested_time).strftime("%d/%m/%Y %H:%M")}.'
            ),
            _schedule_manage_link(schedule),
        )
    return schedule


def process_interview_reschedule(schedule, actor, action, *, new_time=None, reason=""):
    """
    HR xử lý đề nghị đổi lịch.

    `action`:
      • "accept" — chấp nhận giờ ứng viên đề xuất (cần `schedule.requested_time`).
      • "propose" — đề xuất giờ khác (cần `new_time` ở tương lai).
      • "cancel" — hủy lịch.
    """
    from applications.models import InterviewSchedule

    _ensure_hr_owns_application(actor, schedule.application)

    if schedule.status != InterviewSchedule.Status.RESCHEDULE_REQUESTED:
        raise ValidationError("Lịch này không có đề nghị đổi lịch để xử lý.")

    with transaction.atomic():
        if action == "accept":
            if schedule.requested_time is None:
                raise ValidationError("Lịch chưa có thời gian được ứng viên đề xuất.")
            InterviewSchedule.objects.filter(pk=schedule.pk).update(
                scheduled_at=schedule.requested_time,
                status=InterviewSchedule.Status.CONFIRMED,
            )
            schedule.scheduled_at = schedule.requested_time
            schedule.status = InterviewSchedule.Status.CONFIRMED
            notify(
                schedule.application.candidate,
                NotificationType.INTERVIEW_SCHEDULED,
                "Lịch phỏng vấn được cập nhật",
                (
                    f'Đề nghị đổi lịch vòng "{schedule.round_name}" đã được chấp nhận. '
                    f'Thời gian mới: '
                    f'{timezone.localtime(schedule.scheduled_at).strftime("%d/%m/%Y %H:%M")}.'
                ),
                _schedule_candidate_link(),
            )
        elif action == "propose":
            _ensure_future_time(new_time)
            InterviewSchedule.objects.filter(pk=schedule.pk).update(
                scheduled_at=new_time,
                status=InterviewSchedule.Status.PROPOSED,
            )
            schedule.scheduled_at = new_time
            schedule.status = InterviewSchedule.Status.PROPOSED
            notify(
                schedule.application.candidate,
                NotificationType.INTERVIEW_SCHEDULED,
                "Lịch phỏng vấn mới",
                (
                    f'Nhà tuyển dụng đề xuất thời gian mới cho vòng '
                    f'"{schedule.round_name}": '
                    f'{timezone.localtime(new_time).strftime("%d/%m/%Y %H:%M")}.'
                ),
                _schedule_candidate_link(),
            )
        elif action == "cancel":
            reason = (reason or "").strip()
            InterviewSchedule.objects.filter(pk=schedule.pk).update(
                status=InterviewSchedule.Status.CANCELLED
            )
            schedule.status = InterviewSchedule.Status.CANCELLED
            notify(
                schedule.application.candidate,
                NotificationType.INTERVIEW_CANCELLED,
                "Hủy lịch phỏng vấn",
                f'Lịch phỏng vấn vòng "{schedule.round_name}" đã bị hủy.',
                _schedule_candidate_link(),
            )
        else:
            raise ValidationError("Hành động xử lý lịch không hợp lệ.")

        audit(
            actor,
            AuditAction.INTERVIEW_SCHEDULED,
            target=schedule,
            detail=f"Xử lý đề nghị đổi lịch: {action}",
        )

    return schedule


def complete_interview_schedule(schedule, actor):
    """HR đánh dấu lịch đã hoàn thành (chỉ khi CONFIRMED)."""
    from applications.models import InterviewSchedule

    _ensure_hr_owns_application(actor, schedule.application)

    if schedule.status != InterviewSchedule.Status.CONFIRMED:
        raise ValidationError("Chỉ có thể hoàn thành lịch đã xác nhận.")

    with transaction.atomic():
        InterviewSchedule.objects.filter(pk=schedule.pk).update(
            status=InterviewSchedule.Status.COMPLETED
        )
        schedule.status = InterviewSchedule.Status.COMPLETED
    return schedule


def cancel_interview_schedule(schedule, actor, reason=""):
    """HR hủy lịch phỏng vấn; thông báo ứng viên."""
    from applications.models import InterviewSchedule

    _ensure_hr_owns_application(actor, schedule.application)

    if schedule.status not in ACTIVE_SCHEDULE_STATUSES:
        raise ValidationError("Chỉ có thể hủy lịch đang hoạt động.")

    with transaction.atomic():
        InterviewSchedule.objects.filter(pk=schedule.pk).update(
            status=InterviewSchedule.Status.CANCELLED
        )
        schedule.status = InterviewSchedule.Status.CANCELLED
        notify(
            schedule.application.candidate,
            NotificationType.INTERVIEW_CANCELLED,
            "Hủy lịch phỏng vấn",
            f'Lịch phỏng vấn vòng "{schedule.round_name}" đã bị hủy.',
            _schedule_candidate_link(),
        )
        audit(
            actor,
            AuditAction.INTERVIEW_SCHEDULED,
            target=schedule,
            detail=f"Hủy lịch: {reason}" if reason else "Hủy lịch phỏng vấn",
        )
    return schedule
