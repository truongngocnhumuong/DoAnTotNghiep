from urllib.parse import urlencode

from django.contrib import messages
from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import Avg, Count, F, Q
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse
from django.utils import timezone
from django.views import View
from django.views.generic import CreateView, DetailView, ListView, TemplateView, UpdateView

from accounts.mixins import AdminRequiredMixin, CandidateRequiredMixin, HRRequiredMixin
from accounts.models import CandidateProfile, Company
from notifications.services import AuditAction, audit

from .forms import JobCategoryForm, JobPostForm
from .models import JobCategory, JobPost, WorkMode
from .services import (
    admin_close_job,
    admin_reopen_job,
    close_job,
    publish_job,
    recommend_jobs,
    reopen_job,
)


def _get_hr_company(user):
    """Trả về công ty của HR; 404 nếu tài khoản chưa có doanh nghiệp."""
    company = getattr(user, "company", None)
    if company is None:
        raise Http404("Tài khoản chưa có thông tin doanh nghiệp.")
    return company


# ---------------------------------------------------------------------------
# Truy vấn dùng chung cho tin công khai
# ---------------------------------------------------------------------------

def open_jobs_queryset():
    """Queryset các tin đang mở và còn nhận hồ sơ (dùng cho trang công khai).

    Thỏa mãn đúng điều kiện của ``JobPost.is_open_for_applications``: tin ``OPEN``,
    chưa hết hạn, chưa bị Admin đóng và do HR còn hoạt động (``is_active``).
    Tin quá hạn vẫn giữ ``OPEN`` nhưng bị loại nhờ điều kiện ``deadline`` (mục 6.5).
    """
    return JobPost.objects.filter(
        status=JobPost.Status.OPEN,
        deadline__gte=timezone.localdate(),
        admin_closed=False,
        created_by__is_active=True,
    )


def _to_int(value):
    """Chuyển tham số GET sang int; trả ``None`` nếu rỗng hoặc không hợp lệ."""
    if value is None:
        return None
    text = str(value).strip()
    if not text:
        return None
    try:
        return int(text)
    except (TypeError, ValueError):
        return None


def _filter_by_salary(qs, salary_min, salary_max):
    """Lọc theo khoảng lương giao nhau; tin "Thỏa thuận" (cả hai NULL) luôn được giữ.

    ``salary_min``/``salary_max`` là khoảng người dùng nhập (``None`` = không giới hạn).
    Tin khớp khi ``[job.salary_min, job.salary_max]`` (thiếu biên coi như vô cực)
    giao với ``[salary_min, salary_max]``.
    """
    # Tin "Thỏa thuận" luôn được giữ lại.
    condition = Q(salary_min__isnull=True, salary_max__isnull=True)

    overlap = None
    if salary_max is not None:
        # job_min (coi như -∞ nếu NULL) <= user_max
        overlap = Q(salary_min__isnull=True) | Q(salary_min__lte=salary_max)
    if salary_min is not None:
        # user_min <= job_max (coi như +∞ nếu NULL)
        part = Q(salary_max__isnull=True) | Q(salary_max__gte=salary_min)
        overlap = part if overlap is None else (overlap & part)

    if overlap is not None:
        condition |= overlap
    return qs.filter(condition)


def _build_querystring(params):
    """Ghép lại querystring hiện tại (bỏ ``page``) để phân trang giữ nguyên bộ lọc."""
    items = [
        (key, value)
        for key, value in params.items()
        if key != "page" and value not in (None, "")
    ]
    return urlencode(items)


# ---------------------------------------------------------------------------
# Views dùng chung (công khai)
# ---------------------------------------------------------------------------

class HomeView(TemplateView):
    template_name = "home.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        today = timezone.localdate()

        # Chỉ tin công khai, chưa hết hạn (không tự động đóng tin quá hạn).
        qs = open_jobs_queryset().select_related("company", "category").order_by(
            "deadline", "-created_at"
        )

        # ── Bộ lọc nhanh từ GET params ────────────────────────────────────
        q_title = self.request.GET.get("q", "").strip()
        q_location = self.request.GET.get("location", "").strip()

        if q_title:
            qs = qs.filter(
                Q(title__icontains=q_title)
                | Q(description__icontains=q_title)
                | Q(requirements__icontains=q_title)
                | Q(company__name__icontains=q_title)
            )
        if q_location:
            qs = qs.filter(location__icontains=q_location)

        jobs = list(qs[:9])
        total_open = open_jobs_queryset().count()

        locations = sorted(
            open_jobs_queryset()
            .exclude(location="")
            .values_list("location", flat=True)
            .distinct()
        )

        context.update({
            "jobs": jobs,
            "total_open": total_open,
            "locations": locations,
            "q_title": q_title,
            "q_location": q_location,
            "today": today,
        })

        # Khối "Việc làm gợi ý cho bạn" — chỉ cho Ứng viên đã đăng nhập.
        recommended_jobs = []
        user = self.request.user
        if getattr(user, "is_authenticated", False) and getattr(user, "role", None) == "CANDIDATE":
            from applications.models import Application
            profile = CandidateProfile.objects.filter(user=user).first()
            applied_ids = list(
                Application.objects.filter(candidate=user).values_list(
                    "job_post_id", flat=True
                )
            )
            recommended_jobs = recommend_jobs(
                profile, applied_job_ids=applied_ids, limit=6
            )
        context["recommended_jobs"] = recommended_jobs
        return context


# ---------------------------------------------------------------------------
# Views công khai — danh sách và chi tiết tin tuyển dụng
# ---------------------------------------------------------------------------

class JobListView(ListView):
    """Danh sách tin tuyển dụng đang mở — công khai, có tìm kiếm/lọc/sắp xếp."""

    model = JobPost
    template_name = "jobs/job_list.html"
    context_object_name = "jobs"
    paginate_by = 10

    def get_queryset(self):
        qs = (
            open_jobs_queryset()
            .select_related("company", "category")
            .order_by("-created_at")
        )
        params = self.request.GET

        # Từ khóa: tiêu đề, mô tả, yêu cầu, tên công ty.
        q = params.get("q", "").strip()
        if q:
            qs = qs.filter(
                Q(title__icontains=q)
                | Q(description__icontains=q)
                | Q(requirements__icontains=q)
                | Q(company__name__icontains=q)
            )

        # Danh mục.
        category = params.get("category", "").strip()
        if category.isdigit():
            qs = qs.filter(category_id=int(category))

        # Địa điểm.
        location = params.get("location", "").strip()
        if location:
            qs = qs.filter(location__icontains=location)

        # Hình thức làm việc / chế độ làm việc / cấp bậc.
        work_mode = params.get("work_mode", "").strip()
        if work_mode in WorkMode.values:
            qs = qs.filter(work_mode=work_mode)
        level = params.get("level", "").strip()
        if level in JobPost.Level.values:
            qs = qs.filter(level=level)
        employment_type = params.get("employment_type", "").strip()
        if employment_type in JobPost.EmploymentType.values:
            qs = qs.filter(employment_type=employment_type)

        # Khoảng lương.
        salary_min = _to_int(params.get("salary_min"))
        salary_max = _to_int(params.get("salary_max"))
        if salary_min is not None or salary_max is not None:
            qs = _filter_by_salary(qs, salary_min, salary_max)

        # Sắp xếp.
        sort = params.get("sort", "").strip()
        if sort == "salary":
            qs = qs.order_by(F("salary_max").desc(nulls_last=True), "-created_at")
        elif sort == "deadline":
            qs = qs.order_by("deadline", "-created_at")
        else:
            qs = qs.order_by("-created_at")
        return qs

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        params = self.request.GET
        context.update({
            "q": params.get("q", "").strip(),
            "total_open": open_jobs_queryset().count(),
            "categories": JobCategory.objects.filter(is_active=True),
            "locations": sorted(
                open_jobs_queryset()
                .exclude(location="")
                .values_list("location", flat=True)
                .distinct()
            ),
            "employment_type_choices": JobPost.EmploymentType.choices,
            "work_mode_choices": WorkMode.choices,
            "level_choices": JobPost.Level.choices,
            # Giá trị bộ lọc hiện tại để template giữ lại lựa chọn.
            "category_filter": params.get("category", "").strip(),
            "location_filter": params.get("location", "").strip(),
            "work_mode_filter": params.get("work_mode", "").strip(),
            "level_filter": params.get("level", "").strip(),
            "employment_type_filter": params.get("employment_type", "").strip(),
            "salary_min": params.get("salary_min", "").strip(),
            "salary_max": params.get("salary_max", "").strip(),
            "sort": params.get("sort", "").strip(),
            "querystring": _build_querystring(params),
        })
        return context


class JobDetailView(DetailView):
    """Chi tiết tin tuyển dụng — công khai cho tin đang mở, chưa hết hạn."""

    model = JobPost
    template_name = "jobs/job_detail.html"
    context_object_name = "job"

    def get_queryset(self):
        return open_jobs_queryset().select_related("company", "category", "created_by")

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        user = self.request.user
        job = self.object
        is_candidate = getattr(user, "role", None) == "CANDIDATE"
        already_applied = False
        if is_candidate:
            from applications.models import Application
            already_applied = Application.objects.filter(
                job_post=job, candidate=user
            ).exists()
        context["already_applied"] = already_applied
        context["is_open"] = job.is_open_for_applications
        context["is_candidate"] = is_candidate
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
                    filter=Q(
                        applications__current_status__in=("OFFERED", "HIRED")
                    ),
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

        # ── Khối "Hiệu quả tuyển dụng" (Task 18.2 — FR-H7) ───────────────
        from applications.models import Application

        aggregates = job.applications.aggregate(
            avg=Avg(
                "similarity_score",
                filter=Q(
                    scoring_status=Application.ScoringStatus.SCORED,
                    similarity_score__isnull=False,
                ),
            ),
            applied=Count(
                "id", filter=Q(current_status=Application.Status.APPLIED)
            ),
            reviewing=Count(
                "id", filter=Q(current_status=Application.Status.REVIEWING)
            ),
            interview=Count(
                "id", filter=Q(current_status=Application.Status.INTERVIEW)
            ),
            offered=Count(
                "id", filter=Q(current_status=Application.Status.OFFERED)
            ),
            hired=Count(
                "id", filter=Q(current_status=Application.Status.HIRED)
            ),
        )
        avg_score = aggregates["avg"]
        if avg_score is not None:
            avg_score = round(avg_score, 3)
        # Tiến độ chỉ tiêu tính cả hồ sơ đã nhận việc (HIRED).
        offered_count = aggregates["offered"] + aggregates["hired"]

        context["avg_score"] = avg_score
        context["funnel"] = {
            "APPLIED": aggregates["applied"],
            "REVIEWING": aggregates["reviewing"],
            "INTERVIEW": aggregates["interview"],
            "OFFERED": aggregates["offered"],
            "HIRED": aggregates["hired"],
        }
        context["offered_count"] = offered_count
        context["headcount"] = job.headcount
        context["days_left"] = job.days_left
        context["is_expiring"] = job.is_expiring
        context["is_expired"] = job.is_expired
        context["is_full"] = offered_count >= job.headcount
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


# ---------------------------------------------------------------------------
# Việc làm gợi ý cho Candidate (Task 14.3 — FR-C5)
# ---------------------------------------------------------------------------

class RecommendedJobsView(CandidateRequiredMixin, TemplateView):
    """Trang "Việc làm gợi ý" — chỉ dành cho Ứng viên (mixins chặn vai trò khác)."""

    template_name = "jobs/recommended_jobs.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        user = self.request.user
        profile = CandidateProfile.objects.filter(user=user).first()
        from applications.models import Application
        applied_ids = list(
            Application.objects.filter(candidate=user).values_list(
                "job_post_id", flat=True
            )
        )
        context["recommendations"] = recommend_jobs(
            profile, applied_job_ids=applied_ids, limit=10
        )
        context["has_profile"] = profile is not None
        return context


# ════════════════════════════════════════════════════════════════════════════
# Task 17.5 — Màn hình quản trị của Admin (danh mục & tin tuyển dụng)
# ════════════════════════════════════════════════════════════════════════════

class AdminCategoryListView(AdminRequiredMixin, ListView):
    """Danh sách danh mục ngành nghề kèm số tin đang dùng mỗi danh mục."""

    model = JobCategory
    template_name = "jobs/admin_category_list.html"
    context_object_name = "categories"
    paginate_by = 30

    def get_queryset(self):
        qs = JobCategory.objects.annotate(job_total=Count("job_posts")).order_by("name")
        q = self.request.GET.get("q", "").strip()
        if q:
            qs = qs.filter(name__icontains=q)
        return qs

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["q"] = self.request.GET.get("q", "").strip()
        return context


class AdminCategoryCreateView(AdminRequiredMixin, CreateView):
    """Thêm danh mục ngành nghề mới."""

    model = JobCategory
    form_class = JobCategoryForm
    template_name = "jobs/admin_category_form.html"

    def get_success_url(self):
        return reverse("admin_jobs:category-list")

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["form_title"] = "Thêm danh mục ngành nghề"
        context["submit_label"] = "Thêm danh mục"
        return context

    def form_valid(self, form):
        with transaction.atomic():
            response = super().form_valid(form)
            audit(
                self.request.user,
                AuditAction.CATEGORY_CHANGED,
                target=self.object,
                detail=f"Thêm danh mục: {self.object.name}",
            )
        messages.success(self.request, "Đã thêm danh mục ngành nghề.")
        return response


class AdminCategoryUpdateView(AdminRequiredMixin, UpdateView):
    """Sửa danh mục ngành nghề (đổi tên, slug, trạng thái hiển thị)."""

    model = JobCategory
    form_class = JobCategoryForm
    template_name = "jobs/admin_category_form.html"

    def get_success_url(self):
        return reverse("admin_jobs:category-list")

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["form_title"] = f"Sửa danh mục: {self.object.name}"
        context["submit_label"] = "Lưu thay đổi"
        return context

    def form_valid(self, form):
        old_name = JobCategory.objects.get(pk=self.object.pk).name
        with transaction.atomic():
            response = super().form_valid(form)
            if old_name != self.object.name:
                detail = f"{old_name} → {self.object.name}"
            else:
                detail = f"Cập nhật danh mục: {self.object.name}"
            audit(
                self.request.user,
                AuditAction.CATEGORY_CHANGED,
                target=self.object,
                detail=detail,
            )
        messages.success(self.request, "Đã cập nhật danh mục ngành nghề.")
        return response


class AdminCategoryToggleView(AdminRequiredMixin, View):
    """Ẩn/hiện danh mục — không xóa danh mục đã có tin."""

    def post(self, request, pk):
        category = get_object_or_404(JobCategory, pk=pk)
        category.is_active = not category.is_active
        category.save(update_fields=["is_active"])
        audit(
            request.user,
            AuditAction.CATEGORY_CHANGED,
            target=category,
            detail="Hiện danh mục" if category.is_active else "Ẩn danh mục",
        )
        if category.is_active:
            messages.success(request, f'Đã hiển thị lại danh mục "{category.name}".')
        else:
            messages.success(request, f'Đã ẩn danh mục "{category.name}".')
        return redirect("admin_jobs:category-list")


class AdminJobListView(AdminRequiredMixin, ListView):
    """Xem toàn bộ tin tuyển dụng toàn hệ thống, tìm kiếm và lọc."""

    model = JobPost
    template_name = "jobs/admin_job_list.html"
    context_object_name = "jobs"
    paginate_by = 20

    def get_queryset(self):
        qs = JobPost.objects.select_related("company", "category", "created_by")
        params = self.request.GET

        q = params.get("q", "").strip()
        if q:
            qs = qs.filter(
                Q(title__icontains=q) | Q(company__name__icontains=q)
            )
        company = params.get("company", "").strip()
        if company.isdigit():
            qs = qs.filter(company_id=int(company))
        category = params.get("category", "").strip()
        if category.isdigit():
            qs = qs.filter(category_id=int(category))
        status = params.get("status", "").strip()
        if status in JobPost.Status.values:
            qs = qs.filter(status=status)
        closed_by_admin = params.get("admin_closed", "").strip()
        if closed_by_admin == "1":
            qs = qs.filter(admin_closed=True)
        elif closed_by_admin == "0":
            qs = qs.filter(admin_closed=False)
        return qs.order_by("-created_at")

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        params = self.request.GET
        context.update({
            "q": params.get("q", "").strip(),
            "companies": Company.objects.order_by("name"),
            "categories": JobCategory.objects.order_by("name"),
            "status_choices": JobPost.Status.choices,
            "company_filter": params.get("company", "").strip(),
            "category_filter": params.get("category", "").strip(),
            "status_filter": params.get("status", "").strip(),
            "admin_closed_filter": params.get("admin_closed", "").strip(),
        })
        return context


class AdminJobDetailView(AdminRequiredMixin, DetailView):
    """Chi tiết tin tuyển dụng ở góc nhìn quản trị (đóng/mở lại)."""

    model = JobPost
    template_name = "jobs/admin_job_detail.html"
    context_object_name = "job"

    def get_queryset(self):
        return JobPost.objects.select_related("company", "category", "created_by")

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        job = self.object
        context["application_count"] = job.applications.exclude(
            current_status="WITHDRAWN"
        ).count()
        context["can_close"] = job.status == JobPost.Status.OPEN
        context["can_reopen"] = (
            job.admin_closed and job.status == JobPost.Status.CLOSED
        )
        return context


class AdminJobCloseView(AdminRequiredMixin, View):
    """Admin đóng tin vi phạm kèm lý do bắt buộc."""

    def post(self, request, pk):
        job = get_object_or_404(JobPost, pk=pk)
        reason = request.POST.get("reason", "").strip()
        try:
            admin_close_job(job, request.user, reason)
        except ValidationError as exc:
            message = exc.messages[0] if exc.messages else "Không thể đóng tin."
            messages.error(request, message)
        else:
            messages.success(request, "Đã đóng tin tuyển dụng.")
        return redirect("admin_jobs:job-detail", pk=job.pk)


class AdminJobReopenView(AdminRequiredMixin, View):
    """Admin mở lại tin đã bị chính Admin đóng."""

    def post(self, request, pk):
        job = get_object_or_404(JobPost, pk=pk)
        try:
            admin_reopen_job(job, request.user)
        except ValidationError as exc:
            message = exc.messages[0] if exc.messages else "Không thể mở lại tin."
            messages.error(request, message)
        else:
            messages.success(request, "Đã mở lại tin tuyển dụng.")
        return redirect("admin_jobs:job-detail", pk=job.pk)
