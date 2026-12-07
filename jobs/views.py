from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.core.exceptions import ValidationError
from django.db.models import Count, Q
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse
from django.utils import timezone
from django.views import View
from django.views.generic import CreateView, DetailView, ListView, TemplateView, UpdateView

from accounts.mixins import HRRequiredMixin
from .forms import JobPostForm
from .models import JobPost
from .services import close_job, publish_job, reopen_job


def _get_hr_company(user):
    """Trả về công ty của HR; 404 nếu tài khoản chưa có doanh nghiệp."""
    company = getattr(user, "company", None)
    if company is None:
        raise Http404("Tài khoản chưa có thông tin doanh nghiệp.")
    return company


# ---------------------------------------------------------------------------
# Views dùng chung (công khai)
# ---------------------------------------------------------------------------

class HomeView(TemplateView):
    template_name = "home.html"

    def get(self, request, *args, **kwargs):
        # Tự động đóng các tin đã quá hạn trước khi hiển thị
        JobPost.close_expired_jobs()
        return super().get(request, *args, **kwargs)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        today = timezone.localdate()

        # Queryset: chỉ tin OPEN chưa hết hạn
        qs = (
            JobPost.objects.filter(status=JobPost.Status.OPEN, deadline__gte=today)
            .order_by("deadline", "-created_at")
        )

        # ── Bộ lọc từ GET params ──────────────────────────────────────────
        q_title = self.request.GET.get("q", "").strip()
        q_location = self.request.GET.get("location", "").strip()

        if q_title:
            qs = qs.filter(Q(title__icontains=q_title))
        if q_location:
            qs = qs.filter(location__icontains=q_location)

        jobs = list(qs[:9])
        total_open = JobPost.objects.filter(
            status=JobPost.Status.OPEN, deadline__gte=today
        ).count()

        locations = sorted(set(
            JobPost.objects.filter(status=JobPost.Status.OPEN, deadline__gte=today)
            .exclude(location__isnull=True).exclude(location="")
            .values_list("location", flat=True)
            .distinct()
        ))

        context.update({
            "jobs": jobs,
            "total_open": total_open,
            "locations": locations,
            "q_title": q_title,
            "q_location": q_location,
            "today": today,
        })
        return context


# ---------------------------------------------------------------------------
# Views dành cho Candidate — chỉ thấy tin OPEN, chưa hết hạn
# ---------------------------------------------------------------------------

class JobListView(LoginRequiredMixin, ListView):
    """Danh sách tin tuyển dụng đang mở — dành cho Candidate xem."""
    model = JobPost
    template_name = "jobs/job_list.html"
    context_object_name = "jobs"
    paginate_by = 12

    def get(self, request, *args, **kwargs):
        JobPost.close_expired_jobs()
        return super().get(request, *args, **kwargs)

    def get_queryset(self):
        qs = (
            JobPost.objects.filter(status=JobPost.Status.OPEN)
            .filter(deadline__gte=timezone.localdate())
            .order_by("deadline", "-created_at")
        )
        q = self.request.GET.get("q", "").strip()
        if q:
            qs = qs.filter(Q(title__icontains=q) | Q(location__icontains=q))
        return qs

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["q"] = self.request.GET.get("q", "").strip()
        context["total_open"] = (
            JobPost.objects.filter(status=JobPost.Status.OPEN)
            .filter(deadline__gte=timezone.localdate())
            .count()
        )
        return context


class JobDetailView(LoginRequiredMixin, DetailView):
    """Chi tiết tin tuyển dụng — Candidate xem, có nút nộp hồ sơ."""
    model = JobPost
    template_name = "jobs/job_detail.html"
    context_object_name = "job"

    def get_queryset(self):
        """Candidate chỉ xem tin OPEN; HR/Admin xem tất cả."""
        user = self.request.user
        if hasattr(user, "role") and user.role in ("HR", "ADMIN"):
            return JobPost.objects.all()
        from django.utils import timezone
        return (
            JobPost.objects.filter(status=JobPost.Status.OPEN)
            .filter(deadline__gte=timezone.localdate())
        )

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        user = self.request.user
        job = self.object
        already_applied = False
        if hasattr(user, "role") and user.role == "CANDIDATE":
            from applications.models import Application
            already_applied = Application.objects.filter(
                job_post=job, candidate=user
            ).exists()
        context["already_applied"] = already_applied
        context["is_open"] = job.is_open_for_applications
        return context


# ---------------------------------------------------------------------------
# Views HR — quản lý tin tuyển dụng của công ty mình (Task 13)
# ---------------------------------------------------------------------------

class HRJobListView(HRRequiredMixin, ListView):
    """Danh sách tin tuyển dụng thuộc công ty của HR đang đăng nhập."""

    model = JobPost
    template_name = "jobs/hr_job_list.html"
    context_object_name = "jobs"
    paginate_by = 20

    def get(self, request, *args, **kwargs):
        JobPost.close_expired_jobs()
        return super().get(request, *args, **kwargs)

    def get_queryset(self):
        company = _get_hr_company(self.request.user)
        qs = (
            JobPost.objects.filter(company=company)
            .select_related("category", "created_by")
            .annotate(
                applicant_total=Count(
                    "applications",
                    filter=~Q(applications__current_status="WITHDRAWN"),
                ),
                offered_total=Count(
                    "applications",
                    filter=Q(applications__current_status="OFFERED"),
                ),
            )
            .order_by("-created_at")
        )
        status_filter = self.request.GET.get("status", "").strip()
        if status_filter in JobPost.Status.values:
            qs = qs.filter(status=status_filter)
        q = self.request.GET.get("q", "").strip()
        if q:
            qs = qs.filter(Q(title__icontains=q) | Q(location__icontains=q))
        return qs

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["status_choices"] = JobPost.Status.choices
        context["status_filter"] = self.request.GET.get("status", "")
        context["q"] = self.request.GET.get("q", "")
        return context


class HRJobCreateView(HRRequiredMixin, CreateView):
    """Tạo tin tuyển dụng mới cho công ty của HR."""

    model = JobPost
    form_class = JobPostForm
    template_name = "jobs/hr_job_form.html"

    def get_success_url(self):
        return reverse("jobs:hr-job-detail", kwargs={"pk": self.object.pk})

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["form_title"] = "Tạo tin tuyển dụng mới"
        context["submit_label"] = "Lưu nháp"
        context["status_actions"] = [
            ("publish", "Đăng tin", "btn-success", "bi-send"),
        ]
        return context

    def form_valid(self, form):
        company = _get_hr_company(self.request.user)
        form.instance.company = company
        form.instance.created_by = self.request.user
        form.instance.status = JobPost.Status.DRAFT
        response = super().form_valid(form)

        if self.request.POST.get("action") == "publish":
            try:
                publish_job(self.object, self.request.user)
                messages.success(self.request, "Đã đăng tin tuyển dụng.")
            except ValidationError as exc:
                message = exc.messages[0] if exc.messages else "Không thể đăng tin."
                messages.warning(
                    self.request,
                    f"Đã lưu tin ở dạng nháp nhưng chưa thể đăng: {message}",
                )
        else:
            messages.success(self.request, "Đã lưu tin ở dạng nháp.")
        return response


class HRJobUpdateView(HRRequiredMixin, UpdateView):
    """Chỉnh sửa nội dung tin và đổi trạng thái (Đăng / Đóng / Mở lại)."""

    model = JobPost
    form_class = JobPostForm
    template_name = "jobs/hr_job_form.html"

    def get_queryset(self):
        return JobPost.objects.filter(company=_get_hr_company(self.request.user))

    def get_success_url(self):
        return reverse("jobs:hr-job-detail", kwargs={"pk": self.object.pk})

    def form_valid(self, form):
        # Giá trị JD trước khi lưu (instance đã bị form ghi đè trong bộ nhớ)
        old = JobPost.objects.get(pk=self.object.pk)
        jd_changed = (
            old.title != form.cleaned_data.get("title")
            or old.description != form.cleaned_data.get("description")
            or old.requirements != form.cleaned_data.get("requirements")
        )
        response = super().form_valid(form)
        if jd_changed:
            self._trigger_rescore()
        self._apply_action(self.request.POST.get("action", "save"))
        return response

    def _apply_action(self, action):
        try:
            if action == "publish":
                publish_job(self.object, self.request.user)
                messages.success(self.request, "Đã đăng tin tuyển dụng.")
            elif action == "close":
                close_job(self.object, self.request.user)
                messages.success(self.request, "Đã đóng tin tuyển dụng.")
            elif action == "reopen":
                reopen_job(self.object, self.request.user)
                messages.success(self.request, "Đã mở lại tin tuyển dụng.")
            else:
                messages.success(self.request, "Đã lưu thay đổi.")
        except ValidationError as exc:
            message = exc.messages[0] if exc.messages else "Không thể đổi trạng thái tin."
            messages.error(self.request, message)

    def _trigger_rescore(self):
        """Tính lại điểm khi JD thay đổi (nối Task 6 — bỏ qua nếu lỗi)."""
        try:
            from applications.services import score_applications_for_job
            score_applications_for_job(self.object.pk)
        except Exception:
            pass

    @staticmethod
    def _status_actions(job):
        if job.status == JobPost.Status.DRAFT:
            return [("publish", "Đăng tin", "btn-success", "bi-send")]
        if job.status == JobPost.Status.OPEN:
            return [("close", "Đóng tin", "btn-outline-danger", "bi-x-circle")]
        if job.status == JobPost.Status.CLOSED and not job.admin_closed:
            return [("reopen", "Mở lại tin", "btn-outline-success", "bi-play-circle")]
        return []

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["form_title"] = f"Chỉnh sửa: {self.object.title}"
        context["submit_label"] = "Lưu thay đổi"
        context["status_actions"] = self._status_actions(self.object)
        return context


class HRJobDetailView(HRRequiredMixin, DetailView):
    """Chi tiết tin — JD, thống kê hồ sơ và chỉ tiêu (chỉ công ty của HR)."""

    model = JobPost
    template_name = "jobs/hr_job_detail.html"
    context_object_name = "job"

    def get(self, request, *args, **kwargs):
        JobPost.close_expired_jobs()
        return super().get(request, *args, **kwargs)

    def get_queryset(self):
        return (
            JobPost.objects.filter(company=_get_hr_company(self.request.user))
            .select_related("company", "category", "created_by")
        )

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        job = self.object
        applications = (
            job.applications.select_related("candidate", "cv")
            .order_by("ranking_position", "-applied_at")
        )
        status_counts = {}
        for application in applications:
            status_counts[application.current_status] = (
                status_counts.get(application.current_status, 0) + 1
            )

        context["applications"] = applications
        context["application_count"] = applications.exclude(
            current_status="WITHDRAWN"
        ).count()
        context["status_counts"] = status_counts
        return context


class JobStatusActionView(HRRequiredMixin, View):
    """Lớp cơ sở cho các nút chuyển trạng thái nhanh trên trang chi tiết."""

    success_message = ""

    def post(self, request, pk):
        job = get_object_or_404(
            JobPost, pk=pk, company=_get_hr_company(request.user)
        )
        try:
            self.perform_action(job, request.user)
        except ValidationError as exc:
            message = exc.messages[0] if exc.messages else "Không thể đổi trạng thái tin."
            messages.error(request, message)
        else:
            messages.success(request, self.success_message)
        return redirect("jobs:hr-job-detail", pk=job.pk)

    def perform_action(self, job, actor):
        raise NotImplementedError


class JobPublishView(JobStatusActionView):
    success_message = "Đã đăng tin tuyển dụng."

    def perform_action(self, job, actor):
        publish_job(job, actor)


class JobCloseView(JobStatusActionView):
    success_message = "Đã đóng tin tuyển dụng."

    def perform_action(self, job, actor):
        close_job(job, actor)


class JobReopenView(JobStatusActionView):
    success_message = "Đã mở lại tin tuyển dụng."

    def perform_action(self, job, actor):
        reopen_job(job, actor)
