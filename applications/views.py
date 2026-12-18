"""
applications/views.py

Views cho hồ sơ ứng tuyển:
  • Ứng viên: ApplyView (chọn CV để nộp), MyApplicationListView, WithdrawApplicationView.
  • HR/Admin: ApplicationListView, ApplicationDetailView, CVDownloadView.
  • HR: KanbanView, UpdateStatusView, RestoreRejectedView, AddInterviewNoteView.

Quy tắc phân quyền:
  • CANDIDATE chỉ thấy hồ sơ của mình.
  • HR chỉ thấy/xử lý hồ sơ thuộc tin của công ty mình (truy cập công ty khác → 404).
  • ADMIN xem tất cả nhưng chỉ đọc (không chuyển trạng thái/ghi chú/khôi phục).
"""

import json
import mimetypes
import logging
import os

from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import IntegrityError, transaction
from django.db.models import Q
from django.http import FileResponse, Http404, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views import View
from django.views.generic import DetailView, ListView

from accounts.mixins import (
    PERMISSION_DENIED_MESSAGE,
    AdminRequiredMixin,
    CandidateRequiredMixin,
    HRRequiredMixin,
)
from accounts.models import Company, User
from applications.forms import (
    ApplicationForm,
    InterviewScheduleForm,
    RescheduleDecisionForm,
    RescheduleRequestForm,
)
from applications.models import (
    Application,
    ApplicationStatusHistory,
    InterviewNote,
    InterviewSchedule,
)
from applications.services import (
    cancel_interview_schedule,
    complete_interview_schedule,
    confirm_interview_schedule,
    create_interview_schedule,
    process_interview_reschedule,
    request_interview_reschedule,
    rescore_job,
)
from jobs.models import JobPost
from notifications.services import AuditAction, NotificationType, audit, notify

logger = logging.getLogger(__name__)


# ────────────────────────────────────────────────────────────────────────────
# Hằng số dùng chung
# ────────────────────────────────────────────────────────────────────────────

# Bảng chuyển trạng thái hợp lệ (spec.md mục 8.A)
VALID_TRANSITIONS = {
    Application.Status.APPLIED:    {Application.Status.REVIEWING, Application.Status.REJECTED},
    Application.Status.REVIEWING:  {Application.Status.APPLIED, Application.Status.INTERVIEW, Application.Status.REJECTED},
    Application.Status.INTERVIEW:  {Application.Status.REVIEWING, Application.Status.OFFERED, Application.Status.REJECTED},
    # OFFERED: đã gửi thư mời nhận việc, chờ ứng viên phản hồi → HIRED (đồng ý) hoặc REJECTED (từ chối).
    Application.Status.OFFERED:    {Application.Status.HIRED, Application.Status.REJECTED},
    # HIRED: trạng thái kết thúc thành công, không chuyển tiếp.
    Application.Status.HIRED:      set(),
    Application.Status.REJECTED:   set(),
    Application.Status.WITHDRAWN:  set(),
}

# Trạng thái lịch phỏng vấn đang hoạt động (sẽ tự hủy khi rút/từ chối)
ACTIVE_SCHEDULE_STATUSES = {
    InterviewSchedule.Status.PROPOSED,
    InterviewSchedule.Status.CONFIRMED,
    InterviewSchedule.Status.RESCHEDULE_REQUESTED,
}

# Trạng thái cho phép ứng viên tự rút hồ sơ
WITHDRAWABLE_STATUSES = {
    Application.Status.APPLIED,
    Application.Status.REVIEWING,
}

# Thứ tự cột Kanban — 6 cột, không có WITHDRAWN
KANBAN_COLUMNS = [
    (Application.Status.APPLIED,   "Đã nộp",             "secondary"),
    (Application.Status.REVIEWING, "Đang xét",           "info"),
    (Application.Status.INTERVIEW, "Phỏng vấn",          "primary"),
    (Application.Status.OFFERED,   "Đề nghị nhận việc",  "warning"),
    (Application.Status.HIRED,     "Đã nhận việc",       "success"),
    (Application.Status.REJECTED,  "Từ chối",            "danger"),
]

# Màu badge trạng thái hồ sơ (dùng cho danh sách của ứng viên)
STATUS_BADGE_COLORS = {
    Application.Status.APPLIED:   "secondary",
    Application.Status.REVIEWING: "info",
    Application.Status.INTERVIEW: "primary",
    Application.Status.OFFERED:   "warning",
    Application.Status.HIRED:     "success",
    Application.Status.REJECTED:  "danger",
    Application.Status.WITHDRAWN: "dark",
}

# Màu badge trạng thái lịch phỏng vấn
SCHEDULE_BADGE_COLORS = {
    InterviewSchedule.Status.PROPOSED:             "warning",
    InterviewSchedule.Status.CONFIRMED:            "success",
    InterviewSchedule.Status.RESCHEDULE_REQUESTED: "info",
    InterviewSchedule.Status.CANCELLED:            "secondary",
    InterviewSchedule.Status.COMPLETED:            "primary",
}

# Số lần đề nghị đổi lịch tối đa (khớp với services.MAX_RESCHEDULE_COUNT)
MAX_RESCHEDULE_COUNT = 2


def _first_error_message(exc):
    """Lấy thông điệp lỗi đầu tiên từ một `ValidationError`."""
    messages_list = getattr(exc, "messages", None)
    if messages_list:
        return messages_list[0]
    return str(exc)


def _get_hr_company(user):
    """Trả về công ty của HR; 404 nếu tài khoản chưa có doanh nghiệp."""
    company = getattr(user, "company", None)
    if company is None:
        raise Http404("Tài khoản chưa có thông tin doanh nghiệp.")
    return company


# ────────────────────────────────────────────────────────────────────────────
# Mixin dùng chung — lọc queryset theo role
# ────────────────────────────────────────────────────────────────────────────

class ApplicationQuerysetMixin(LoginRequiredMixin):
    """
    Candidate: chỉ thấy hồ sơ của mình.
    HR: chỉ thấy hồ sơ thuộc tin của công ty mình.
    Admin: thấy tất cả (chỉ đọc).
    """

    def get_queryset(self):
        qs = Application.objects.select_related("job_post", "candidate", "cv")
        role = getattr(self.request.user, "role", None)
        if role == User.Role.CANDIDATE:
            return qs.filter(candidate=self.request.user)
        if role == User.Role.HR:
            return qs.filter(job_post__company=_get_hr_company(self.request.user))
        if role == User.Role.ADMIN:
            return qs
        raise PermissionDenied(PERMISSION_DENIED_MESSAGE)


# ────────────────────────────────────────────────────────────────────────────
# Nộp hồ sơ
# ────────────────────────────────────────────────────────────────────────────

class ApplyView(CandidateRequiredMixin, View):
    """GET: form chọn CV. POST: tạo Application + StatusHistory + thông báo HR."""

    def _get_job(self, job_pk):
        return get_object_or_404(JobPost, pk=job_pk)

    def get(self, request, job_pk):
        job = self._get_job(job_pk)
        if not job.is_open_for_applications:
            messages.error(request, "Tin tuyển dụng này đã đóng hoặc hết hạn.")
            return redirect("jobs:job-detail", pk=job_pk)
        if Application.objects.filter(job_post=job, candidate=request.user).exists():
            messages.info(request, "Bạn đã nộp hồ sơ cho vị trí này rồi.")
            return redirect("jobs:job-detail", pk=job_pk)
        if not request.user.cvs.exists():
            messages.info(
                request, "Bạn cần tải lên ít nhất một CV trước khi nộp hồ sơ."
            )
            return redirect("candidate:cv-list")
        form = ApplicationForm(candidate=request.user)
        return render(request, "applications/apply.html", {"form": form, "job": job})

    def post(self, request, job_pk):
        job = self._get_job(job_pk)
        if not job.is_open_for_applications:
            messages.error(request, "Tin tuyển dụng đã đóng. Không thể nộp hồ sơ.")
            return redirect("jobs:job-detail", pk=job_pk)
        if Application.objects.filter(job_post=job, candidate=request.user).exists():
            messages.warning(request, "Bạn đã nộp hồ sơ cho vị trí này rồi.")
            return redirect("applications:my-applications")
        if not request.user.cvs.exists():
            messages.info(
                request, "Bạn cần tải lên ít nhất một CV trước khi nộp hồ sơ."
            )
            return redirect("candidate:cv-list")

        form = ApplicationForm(request.POST, candidate=request.user)
        if not form.is_valid():
            return render(request, "applications/apply.html", {"form": form, "job": job})

        cv = form.cleaned_data["cv"]
        try:
            with transaction.atomic():
                app = Application.objects.create(
                    job_post=job,
                    candidate=request.user,
                    cv=cv,
                    current_status=Application.Status.APPLIED,
                    scoring_status=Application.ScoringStatus.PENDING,
                    similarity_score=None,
                    ranking_position=None,
                )
                ApplicationStatusHistory.objects.create(
                    application=app,
                    from_status=None,
                    to_status=Application.Status.APPLIED,
                    changed_by=request.user,
                )
                notify(
                    job.created_by,
                    NotificationType.NEW_APPLICATION,
                    "Hồ sơ ứng tuyển mới",
                    f'{request.user.full_name} đã nộp hồ sơ cho vị trí "{job.title}".',
                    reverse("applications:application-detail", args=[app.pk]),
                )
        except IntegrityError:
            messages.warning(request, "Bạn đã nộp hồ sơ cho vị trí này rồi.")
            return redirect("applications:my-applications")

        # Sau khi giao dịch commit: chạy pipeline chấm điểm (lỗi không chặn nộp)
        try:
            rescore_job(job)
        except Exception:  # noqa: BLE001
            logger.exception("Chấm điểm thất bại sau khi nộp [job=%s].", job.pk)

        messages.success(
            request,
            f'Nộp hồ sơ thành công cho vị trí "{job.title}". '
            "Hệ thống đang xử lý CV của bạn.",
        )
        return redirect("applications:my-applications")


# ────────────────────────────────────────────────────────────────────────────
# Ứng viên theo dõi & rút hồ sơ
# ────────────────────────────────────────────────────────────────────────────

class MyApplicationListView(CandidateRequiredMixin, ListView):
    """Danh sách hồ sơ của chính ứng viên đang đăng nhập."""

    model = Application
    template_name = "applications/my_application_list.html"
    context_object_name = "applications"
    paginate_by = 15

    def get_queryset(self):
        return (
            Application.objects.filter(candidate=self.request.user)
            .select_related("job_post", "job_post__category", "cv")
            .order_by("-applied_at")
        )

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        rows = []
        for app in self.object_list:
            rows.append({
                "app": app,
                "badge_color": STATUS_BADGE_COLORS.get(app.current_status, "secondary"),
                "can_withdraw": app.current_status in WITHDRAWABLE_STATUSES,
            })
        context["rows"] = rows
        return context


class WithdrawApplicationView(CandidateRequiredMixin, View):
    """Ứng viên rút hồ sơ khi trạng thái là APPLIED hoặc REVIEWING."""

    def _get_app(self, pk):
        return get_object_or_404(
            Application.objects.select_related("job_post", "candidate"),
            pk=pk,
            candidate=self.request.user,
        )

    def _reject_if_not_withdrawable(self, request, app):
        if app.current_status not in WITHDRAWABLE_STATUSES:
            messages.warning(
                request,
                "Chỉ có thể rút hồ sơ đang ở trạng thái Đã nộp hoặc Đang xem xét.",
            )
            return redirect("applications:my-applications")
        return None

    def get(self, request, pk):
        app = self._get_app(pk)
        blocked = self._reject_if_not_withdrawable(request, app)
        if blocked:
            return blocked
        return render(request, "applications/withdraw_confirm.html", {"application": app})

    def post(self, request, pk):
        app = self._get_app(pk)
        blocked = self._reject_if_not_withdrawable(request, app)
        if blocked:
            return blocked

        old_status = app.current_status
        with transaction.atomic():
            Application.objects.filter(pk=app.pk).update(
                current_status=Application.Status.WITHDRAWN
            )
            ApplicationStatusHistory.objects.create(
                application=app,
                from_status=old_status,
                to_status=Application.Status.WITHDRAWN,
                changed_by=request.user,
                note="Ứng viên rút hồ sơ",
            )
            # Hủy lịch phỏng vấn đang hoạt động
            app.schedules.filter(status__in=ACTIVE_SCHEDULE_STATUSES).update(
                status=InterviewSchedule.Status.CANCELLED
            )
            notify(
                app.job_post.created_by,
                NotificationType.APPLICATION_WITHDRAWN,
                "Ứng viên rút hồ sơ",
                f'{request.user.full_name} đã rút hồ sơ khỏi vị trí "{app.job_post.title}".',
                reverse("applications:application-detail", args=[app.pk]),
            )

        # Sau khi giao dịch commit: tính lại xếp hạng (loại WITHDRAWN)
        try:
            rescore_job(app.job_post)
        except Exception:  # noqa: BLE001
            logger.exception("Tính lại xếp hạng thất bại sau khi rút [job=%s].", app.job_post_id)

        messages.success(request, "Đã rút hồ sơ thành công.")
        return redirect("applications:my-applications")


# ────────────────────────────────────────────────────────────────────────────
# HR/Admin — danh sách & chi tiết hồ sơ
# ────────────────────────────────────────────────────────────────────────────

class ApplicationListView(ApplicationQuerysetMixin, ListView):
    """Danh sách hồ sơ (HR: công ty mình; Admin: tất cả) kèm bộ lọc."""

    model = Application
    template_name = "applications/application_list.html"
    context_object_name = "applications"
    paginate_by = 20

    def get_queryset(self):
        qs = super().get_queryset().order_by("-applied_at")
        role = getattr(self.request.user, "role", None)

        status = self.request.GET.get("status", "").strip()
        if status in {choice[0] for choice in Application.Status.choices}:
            qs = qs.filter(current_status=status)

        scoring = self.request.GET.get("scoring", "").strip()
        if scoring in {choice[0] for choice in Application.ScoringStatus.choices}:
            qs = qs.filter(scoring_status=scoring)

        job_pk = self.request.GET.get("job", "").strip()
        if job_pk.isdigit():
            job_id = int(job_pk)
            if role == User.Role.HR:
                company = _get_hr_company(self.request.user)
                if not JobPost.objects.filter(pk=job_id, company=company).exists():
                    raise Http404("Tin tuyển dụng không tồn tại.")
            qs = qs.filter(job_post_id=job_id)

        q = self.request.GET.get("q", "").strip()
        if q:
            qs = qs.filter(
                Q(candidate__full_name__icontains=q)
                | Q(candidate__email__icontains=q)
            )
        return qs

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        role = getattr(self.request.user, "role", None)
        if role == User.Role.HR:
            jobs = JobPost.objects.filter(company=_get_hr_company(self.request.user))
        else:
            jobs = JobPost.objects.all()
        context.update({
            "status_choices": Application.Status.choices,
            "scoring_choices": Application.ScoringStatus.choices,
            "jobs": jobs.order_by("title"),
            "current_status": self.request.GET.get("status", ""),
            "current_scoring": self.request.GET.get("scoring", ""),
            "current_job": self.request.GET.get("job", ""),
            "current_q": self.request.GET.get("q", ""),
        })
        return context


class ApplicationDetailView(ApplicationQuerysetMixin, DetailView):
    """Chi tiết 1 hồ sơ (kiểm tra quyền theo mixin)."""

    model = Application
    template_name = "applications/application_detail.html"
    context_object_name = "application"

    def get_queryset(self):
        return super().get_queryset().select_related(
            "job_post", "job_post__category", "candidate", "cv"
        ).prefetch_related("status_history__changed_by", "interview_notes__created_by")

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        app = self.object
        role = getattr(self.request.user, "role", None)

        context["status_history"] = app.status_history.select_related(
            "changed_by"
        ).order_by("-changed_at")
        context["interview_notes"] = app.interview_notes.select_related(
            "created_by"
        ).order_by("-created_at")
        context["is_hr_or_admin"] = role in {User.Role.HR, User.Role.ADMIN}
        context["can_manage"] = role == User.Role.HR
        context["can_withdraw"] = (
            role == User.Role.CANDIDATE
            and app.current_status in WITHDRAWABLE_STATUSES
        )
        context["VALID_TRANSITIONS"] = VALID_TRANSITIONS
        # Hồ sơ cá nhân của ứng viên — chỉ HR/Admin xem
        if role in {User.Role.HR, User.Role.ADMIN}:
            context["candidate_profile"] = getattr(app.candidate, "profile", None)
        # Ghi chú công khai — Candidate nhìn thấy được
        context["public_notes"] = app.interview_notes.filter(
            is_visible_to_candidate=True
        ).select_related("created_by").order_by("-created_at")
        # Lịch phỏng vấn của hồ sơ
        context["schedules"] = app.schedules.select_related("created_by").order_by(
            "-scheduled_at"
        )
        context["has_active_schedule"] = app.schedules.filter(
            status__in=ACTIVE_SCHEDULE_STATUSES
        ).exists()
        context["schedule_badge_colors"] = SCHEDULE_BADGE_COLORS
        return context


# ────────────────────────────────────────────────────────────────────────────
# Tải CV
# ────────────────────────────────────────────────────────────────────────────

class CVDownloadView(LoginRequiredMixin, View):
    """Phục vụ file CV qua FileResponse với kiểm tra quyền."""

    def get(self, request, pk):
        app = get_object_or_404(
            Application.objects.select_related("job_post", "candidate", "cv"),
            pk=pk,
        )
        user = request.user
        role = getattr(user, "role", None)

        if role == User.Role.CANDIDATE:
            if app.candidate_id != user.pk:
                raise PermissionDenied("Bạn không có quyền tải CV của người khác.")
        elif role == User.Role.HR:
            company = getattr(user, "company", None)
            if company is None or app.job_post.company_id != company.pk:
                raise PermissionDenied("Bạn không có quyền tải CV này.")
        elif role == User.Role.ADMIN:
            pass
        else:
            raise PermissionDenied(PERMISSION_DENIED_MESSAGE)

        cv = app.cv
        if not cv or not cv.file:
            raise Http404("Tệp CV không tồn tại.")
        try:
            file_handle = cv.file.open("rb")
        except (FileNotFoundError, ValueError, OSError):
            raise Http404("Tệp CV không tìm thấy trên hệ thống.")

        download_name = cv.original_name or os.path.basename(cv.file.name)
        content_type, _ = mimetypes.guess_type(download_name)
        return FileResponse(
            file_handle,
            content_type=content_type or "application/octet-stream",
            as_attachment=True,
            filename=download_name,
        )


# ════════════════════════════════════════════════════════════════════════════
# HR — Kanban & chuyển trạng thái
# ════════════════════════════════════════════════════════════════════════════

class KanbanView(HRRequiredMixin, View):
    """Bảng Kanban 5 cột (không có WITHDRAWN) cho tin thuộc công ty của HR."""

    template_name = "applications/kanban.html"

    def get(self, request, job_pk):
        company = _get_hr_company(request.user)
        job = get_object_or_404(JobPost, pk=job_pk, company=company)
        all_apps = list(
            Application.objects.filter(job_post=job)
            .exclude(current_status=Application.Status.WITHDRAWN)
            .select_related("candidate")
            .order_by("ranking_position", "-applied_at")
        )
        kanban_column_list = [
            {
                "status": status,
                "label":  label,
                "color":  color,
                "apps":   [a for a in all_apps if a.current_status == status],
            }
            for status, label, color in KANBAN_COLUMNS
        ]
        context = {
            "job": job,
            "kanban_column_list": kanban_column_list,
            "kanban_columns": KANBAN_COLUMNS,
            "total": len(all_apps),
        }
        return render(request, self.template_name, context)


class UpdateStatusView(HRRequiredMixin, View):
    """
    Chuyển trạng thái hồ sơ qua POST JSON (HR của công ty sở hữu tin).

    Request body: {"application_id": <int>, "new_status": "<STATUS>", "note": "..."}
    Response: {"ok": true, "new_status": "...", "new_status_display": "..."}
    """

    def post(self, request, *args, **kwargs):
        try:
            data = json.loads(request.body)
        except (json.JSONDecodeError, ValueError):
            return JsonResponse({"ok": False, "error": "Dữ liệu không hợp lệ."}, status=400)

        app_id = data.get("application_id")
        new_status = (data.get("new_status") or "").strip()
        note = (data.get("note") or "").strip()

        if not app_id or not new_status:
            return JsonResponse(
                {"ok": False, "error": "Thiếu application_id hoặc new_status."}, status=400
            )

        company = _get_hr_company(request.user)
        app = get_object_or_404(
            Application.objects.select_related("job_post", "candidate"),
            pk=app_id,
            job_post__company=company,
        )

        valid_statuses = {choice[0] for choice in Application.Status.choices}
        if new_status not in valid_statuses:
            return JsonResponse({"ok": False, "error": "Trạng thái không hợp lệ."}, status=400)

        old_status = app.current_status

        # ── No-op: cùng trạng thái ───────────────────────────────────────
        if old_status == new_status:
            return JsonResponse({
                "ok": True,
                "new_status": new_status,
                "new_status_display": Application.Status(new_status).label,
            })

        # ── Kiểm tra chuyển hợp lệ ───────────────────────────────────────
        if new_status not in VALID_TRANSITIONS.get(old_status, set()):
            if old_status == Application.Status.REJECTED:
                error_msg = (
                    "Không thể kéo hồ sơ đã từ chối sang trạng thái khác. "
                    "Hãy dùng chức năng 'Khôi phục hồ sơ'."
                )
            else:
                error_msg = (
                    f'Không thể chuyển từ "{Application.Status(old_status).label}" '
                    f'sang "{Application.Status(new_status).label}".'
                )
            return JsonResponse({"ok": False, "error": error_msg}, status=400)

        detail_url = reverse("applications:application-detail", args=[app.pk])
        with transaction.atomic():
            Application.objects.filter(pk=app.pk).update(current_status=new_status)
            ApplicationStatusHistory.objects.create(
                application=app,
                from_status=old_status,
                to_status=new_status,
                changed_by=request.user,
                note=note or None,
            )
            notify(
                app.candidate,
                NotificationType.STATUS_CHANGED,
                "Cập nhật trạng thái hồ sơ",
                f'Hồ sơ cho vị trí "{app.job_post.title}" đã chuyển sang '
                f'"{Application.Status(new_status).label}".',
                detail_url,
            )
            audit(
                request.user,
                AuditAction.APPLICATION_STATUS_CHANGED,
                target=app,
                detail=f"{old_status} -> {new_status}",
            )
            # Chuyển sang REJECTED: hủy lịch phỏng vấn đang hoạt động
            if new_status == Application.Status.REJECTED:
                active_schedules = app.schedules.filter(status__in=ACTIVE_SCHEDULE_STATUSES)
                for schedule in active_schedules:
                    notify(
                        app.candidate,
                        NotificationType.INTERVIEW_CANCELLED,
                        "Hủy lịch phỏng vấn",
                        f'Lịch phỏng vấn vòng "{schedule.round_name}" đã bị hủy.',
                        detail_url,
                    )
                active_schedules.update(status=InterviewSchedule.Status.CANCELLED)

        return JsonResponse({
            "ok": True,
            "new_status": new_status,
            "new_status_display": Application.Status(new_status).label,
        })


class RestoreRejectedView(HRRequiredMixin, View):
    """Khôi phục hồ sơ đang REJECTED về trạng thái trước đó (mục 8.B)."""

    def _get_app(self, pk):
        company = _get_hr_company(self.request.user)
        return get_object_or_404(
            Application.objects.select_related("job_post", "candidate"),
            pk=pk,
            job_post__company=company,
        )

    @staticmethod
    def _restore_target(app):
        """Đích mặc định = from_status của lịch sử vào REJECTED gần nhất; nếu không có → REVIEWING."""
        last_rejected = (
            app.status_history.filter(to_status=Application.Status.REJECTED)
            .order_by("-changed_at")
            .first()
        )
        if last_rejected and last_rejected.from_status:
            return last_rejected.from_status
        return Application.Status.REVIEWING

    def get(self, request, pk):
        app = self._get_app(pk)
        if app.current_status != Application.Status.REJECTED:
            messages.warning(request, "Hồ sơ này không ở trạng thái Từ chối.")
            return redirect("applications:application-detail", pk=pk)
        target = self._restore_target(app)
        return render(request, "applications/restore_rejected_confirm.html", {
            "application": app,
            "restore_target": target,
            "restore_target_display": Application.Status(target).label,
        })

    def post(self, request, pk):
        app = self._get_app(pk)
        if app.current_status != Application.Status.REJECTED:
            messages.warning(request, "Hồ sơ này không ở trạng thái Từ chối.")
            return redirect("applications:application-detail", pk=pk)

        old_status = app.current_status
        target = self._restore_target(app)
        with transaction.atomic():
            Application.objects.filter(pk=app.pk).update(current_status=target)
            ApplicationStatusHistory.objects.create(
                application=app,
                from_status=old_status,
                to_status=target,
                changed_by=request.user,
                note="Khôi phục",
            )
            notify(
                app.candidate,
                NotificationType.STATUS_CHANGED,
                "Khôi phục hồ sơ",
                f'Hồ sơ cho vị trí "{app.job_post.title}" đã được khôi phục về '
                f'"{Application.Status(target).label}".',
                reverse("applications:application-detail", args=[app.pk]),
            )
            audit(
                request.user,
                AuditAction.APPLICATION_RESTORED,
                target=app,
                detail=f"{old_status} -> {target}",
            )

        messages.success(
            request,
            f'Đã khôi phục hồ sơ của "{app.candidate.full_name}" về '
            f'trạng thái {Application.Status(target).label}.',
        )
        return redirect("applications:kanban", job_pk=app.job_post_id)


# ────────────────────────────────────────────────────────────────────────────
# Ghi chú phỏng vấn
# ────────────────────────────────────────────────────────────────────────────

class AddInterviewNoteView(HRRequiredMixin, View):
    """HR thêm ghi chú phỏng vấn cho hồ sơ thuộc công ty mình."""

    def post(self, request, pk):
        company = _get_hr_company(request.user)
        app = get_object_or_404(
            Application.objects.select_related("job_post"), pk=pk, job_post__company=company
        )
        title = request.POST.get("title", "").strip()
        content = request.POST.get("content", "").strip()
        interview_round = request.POST.get("interview_round", "").strip()
        feedback_result = request.POST.get("feedback_result", "").strip() or None
        is_visible = request.POST.get("is_visible_to_candidate") == "on"

        if not title or not content:
            messages.error(request, "Tiêu đề và nội dung ghi chú không được để trống.")
            return redirect("applications:application-detail", pk=pk)

        valid_results = {choice[0] for choice in InterviewNote.FeedbackResult.choices}
        if feedback_result and feedback_result not in valid_results:
            feedback_result = None

        InterviewNote.objects.create(
            application=app,
            created_by=request.user,
            title=title,
            content=content,
            interview_round=interview_round or None,
            feedback_result=feedback_result,
            is_visible_to_candidate=is_visible,
        )
        messages.success(request, "Đã thêm ghi chú phỏng vấn thành công.")
        return redirect("applications:application-detail", pk=pk)


# ════════════════════════════════════════════════════════════════════════════
# Task 16 — Lịch phỏng vấn (Ứng viên)
# ════════════════════════════════════════════════════════════════════════════

class CandidateInterviewScheduleListView(CandidateRequiredMixin, ListView):
    """Danh sách lịch phỏng vấn của chính ứng viên đang đăng nhập."""

    model = InterviewSchedule
    template_name = "applications/interview_schedule_list.html"
    context_object_name = "schedules"

    def get_queryset(self):
        return (
            InterviewSchedule.objects.filter(application__candidate=self.request.user)
            .select_related("application__job_post", "created_by")
            .order_by("-scheduled_at")
        )

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        rows = []
        for schedule in self.object_list:
            rows.append({
                "schedule": schedule,
                "badge_color": SCHEDULE_BADGE_COLORS.get(schedule.status, "secondary"),
                "can_confirm": schedule.status == InterviewSchedule.Status.PROPOSED,
                "can_request": (
                    schedule.status in {
                        InterviewSchedule.Status.PROPOSED,
                        InterviewSchedule.Status.CONFIRMED,
                    }
                    and schedule.reschedule_count < MAX_RESCHEDULE_COUNT
                ),
            })
        context["rows"] = rows
        context["MAX_RESCHEDULE_COUNT"] = MAX_RESCHEDULE_COUNT
        return context


class ConfirmInterviewScheduleView(CandidateRequiredMixin, View):
    """Ứng viên xác nhận lịch phỏng vấn (POST)."""

    def post(self, request, sid):
        schedule = get_object_or_404(
            InterviewSchedule.objects.select_related(
                "application__job_post", "application__candidate"
            ),
            pk=sid,
            application__candidate=request.user,
        )
        try:
            confirm_interview_schedule(schedule, request.user)
        except ValidationError as exc:
            messages.error(request, _first_error_message(exc))
        else:
            messages.success(request, "Đã xác nhận lịch phỏng vấn.")
        return redirect("interviews:list")


class RequestInterviewRescheduleView(CandidateRequiredMixin, View):
    """Ứng viên gửi đề nghị đổi lịch phỏng vấn."""

    template_name = "applications/interview_schedule_request.html"

    def _get_schedule(self, sid):
        return get_object_or_404(
            InterviewSchedule.objects.select_related("application__job_post"),
            pk=sid,
            application__candidate=self.request.user,
        )

    def get(self, request, sid):
        schedule = self._get_schedule(sid)
        form = RescheduleRequestForm()
        return render(request, self.template_name, {"schedule": schedule, "form": form})

    def post(self, request, sid):
        schedule = self._get_schedule(sid)
        form = RescheduleRequestForm(request.POST)
        if not form.is_valid():
            return render(
                request, self.template_name, {"schedule": schedule, "form": form}
            )
        try:
            request_interview_reschedule(
                schedule,
                request.user,
                form.cleaned_data["requested_time"],
                form.cleaned_data.get("request_reason", ""),
            )
        except ValidationError as exc:
            messages.error(request, _first_error_message(exc))
            return redirect("interviews:list")
        messages.success(request, "Đã gửi đề nghị đổi lịch phỏng vấn.")
        return redirect("interviews:list")


# ════════════════════════════════════════════════════════════════════════════
# Task 16 — Lịch phỏng vấn (HR)
# ════════════════════════════════════════════════════════════════════════════

class HRInterviewScheduleCreateView(HRRequiredMixin, View):
    """HR tạo lịch phỏng vấn cho hồ sơ thuộc công ty mình."""

    template_name = "applications/interview_schedule_form.html"

    def _get_application(self, pk):
        company = _get_hr_company(self.request.user)
        return get_object_or_404(
            Application.objects.select_related("job_post", "candidate"),
            pk=pk,
            job_post__company=company,
        )

    def _has_active_schedule(self, application):
        return application.schedules.filter(
            status__in=ACTIVE_SCHEDULE_STATUSES
        ).exists()

    def get(self, request, pk):
        application = self._get_application(pk)
        if self._has_active_schedule(application):
            messages.warning(request, "Hồ sơ đang có một lịch phỏng vấn chưa kết thúc.")
            return redirect("applications:application-detail", pk=pk)
        if application.current_status not in {
            Application.Status.INTERVIEW,
            Application.Status.REVIEWING,
        }:
            messages.warning(
                request, "Chỉ có thể đặt lịch cho hồ sơ đang xem xét hoặc phỏng vấn."
            )
            return redirect("applications:application-detail", pk=pk)
        form = InterviewScheduleForm()
        return render(request, self.template_name, {"form": form, "application": application})

    def post(self, request, pk):
        application = self._get_application(pk)
        form = InterviewScheduleForm(request.POST)
        if not form.is_valid():
            return render(
                request, self.template_name, {"form": form, "application": application}
            )
        try:
            create_interview_schedule(
                application,
                request.user,
                round_name=form.cleaned_data["round_name"],
                scheduled_at=form.cleaned_data["scheduled_at"],
                duration_minutes=form.cleaned_data["duration_minutes"],
                mode=form.cleaned_data["mode"],
                location=form.cleaned_data.get("location", ""),
                note=form.cleaned_data.get("note", ""),
            )
        except ValidationError as exc:
            messages.error(request, _first_error_message(exc))
            return render(
                request, self.template_name, {"form": form, "application": application}
            )
        messages.success(request, "Đã tạo lịch phỏng vấn và thông báo cho ứng viên.")
        return redirect("applications:application-detail", pk=pk)


class HRInterviewScheduleManageView(HRRequiredMixin, View):
    """HR xử lý lịch phỏng vấn: chấp nhận/đề xuất giờ khác/hủy/hoàn thành."""

    template_name = "applications/interview_schedule_manage.html"

    def _get_schedule(self, sid):
        company = _get_hr_company(self.request.user)
        return get_object_or_404(
            InterviewSchedule.objects.select_related(
                "application__job_post", "application__candidate", "created_by"
            ),
            pk=sid,
            application__job_post__company=company,
        )

    def get(self, request, sid):
        schedule = self._get_schedule(sid)
        form = RescheduleDecisionForm()
        return render(request, self.template_name, {"schedule": schedule, "form": form})

    def post(self, request, sid):
        schedule = self._get_schedule(sid)
        action = (request.POST.get("action") or "").strip()
        reason = (request.POST.get("reason") or "").strip()

        try:
            if action == "accept":
                process_interview_reschedule(
                    schedule, request.user, "accept", reason=reason
                )
            elif action == "propose":
                form = RescheduleDecisionForm(request.POST)
                if not form.is_valid():
                    return render(
                        request, self.template_name, {"schedule": schedule, "form": form}
                    )
                process_interview_reschedule(
                    schedule,
                    request.user,
                    "propose",
                    new_time=form.cleaned_data["new_time"],
                    reason=reason,
                )
            elif action == "cancel":
                cancel_interview_schedule(schedule, request.user, reason)
            elif action == "complete":
                complete_interview_schedule(schedule, request.user)
            else:
                messages.error(request, "Hành động không hợp lệ.")
                return redirect("applications:schedule-manage", sid=sid)
        except ValidationError as exc:
            messages.error(request, _first_error_message(exc))
            return redirect("applications:schedule-manage", sid=sid)

        messages.success(request, "Đã cập nhật lịch phỏng vấn.")
        return redirect("applications:application-detail", pk=schedule.application_id)


# ════════════════════════════════════════════════════════════════════════════
# Task 17.5 — Hồ sơ ứng tuyển (Admin, chỉ đọc)
# ════════════════════════════════════════════════════════════════════════════

class AdminApplicationListView(AdminRequiredMixin, ListView):
    """Xem toàn bộ hồ sơ ứng tuyển toàn hệ thống — CHỈ ĐỌC.

    Không có nút đổi trạng thái/khôi phục/ghi chú; Admin chỉ tra cứu và lọc theo
    công ty, trạng thái, từ khóa ứng viên/tiêu đề tin.
    """

    model = Application
    template_name = "applications/admin_application_list.html"
    context_object_name = "applications"
    paginate_by = 30

    def get_queryset(self):
        qs = Application.objects.select_related(
            "job_post", "job_post__company", "candidate", "cv"
        )
        params = self.request.GET

        q = params.get("q", "").strip()
        if q:
            qs = qs.filter(
                Q(candidate__full_name__icontains=q)
                | Q(candidate__email__icontains=q)
                | Q(job_post__title__icontains=q)
            )
        company = params.get("company", "").strip()
        if company.isdigit():
            qs = qs.filter(job_post__company_id=int(company))
        status = params.get("status", "").strip()
        if status in {choice[0] for choice in Application.Status.choices}:
            qs = qs.filter(current_status=status)
        return qs.order_by("-applied_at")

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        params = self.request.GET
        context.update({
            "q": params.get("q", "").strip(),
            "companies": Company.objects.order_by("name"),
            "status_choices": Application.Status.choices,
            "company_filter": params.get("company", "").strip(),
            "status_filter": params.get("status", "").strip(),
        })
        return context
