"""
dashboard/views.py

Task 8 — Dashboard tuyển dụng:
  8.1: Truy vấn tổng hợp số liệu
  8.2: Thẻ thống kê tổng quan
  8.3: Biểu đồ Chart.js (pie trạng thái, bar top 5 jobs)
  8.4: Thống kê theo thời gian — HR chọn kỳ cụ thể (tuần / tháng / năm)
"""

import json
import calendar
from datetime import date, timedelta

from django.db.models import Avg, Count, Q
from django.db.models.functions import TruncDate, TruncMonth
from django.http import Http404
from django.utils import timezone
from django.utils.safestring import mark_safe
from django.views.generic import TemplateView

from accounts.mixins import StaffRequiredMixin
from accounts.models import User
from applications.models import Application
from jobs.models import JobPost


# ─── Helpers ───────────────────────────────────────────────────────────────

def _week_bounds(iso_week_str: str):
    """
    Từ chuỗi 'YYYY-Www' (vd: '2026-W47') → (start_date, end_date) của tuần đó.
    Trả về None nếu parse lỗi.
    """
    try:
        # Python 3.8+: date.fromisocalendar(year, week, weekday)
        parts = iso_week_str.split("-W")
        year, week = int(parts[0]), int(parts[1])
        start = date.fromisocalendar(year, week, 1)   # Thứ 2
        end   = date.fromisocalendar(year, week, 7)   # Chủ nhật
        return start, end
    except Exception:
        return None


def _month_bounds(month_str: str):
    """
    Từ chuỗi 'YYYY-MM' (vd: '2026-11') → (start_date, end_date) của tháng đó.
    Trả về None nếu parse lỗi.
    """
    try:
        year, month = int(month_str.split("-")[0]), int(month_str.split("-")[1])
        last_day = calendar.monthrange(year, month)[1]
        return date(year, month, 1), date(year, month, last_day)
    except Exception:
        return None


def _year_bounds(year_str: str):
    """
    Từ chuỗi năm (vd: '2026') → (start_date, end_date) của năm đó.
    Trả về None nếu parse lỗi.
    """
    try:
        year = int(year_str)
        if year < 2000 or year > 2100:
            return None
        return date(year, 1, 1), date(year, 12, 31)
    except Exception:
        return None


def _build_time_series(period: str, start: date, end: date):
    """
    Trả về (labels, data, period_display) cho biểu đồ line chart.
    period: 'week' | 'month' | 'year'
    start, end: ngày bắt đầu / kết thúc của kỳ đã chọn
    """
    if period in {"week", "month"}:
        # Nhóm theo ngày
        days = []
        d = start
        while d <= end:
            days.append(d)
            d += timedelta(days=1)

        qs = (
            Application.objects.filter(applied_at__date__gte=start, applied_at__date__lte=end)
            .annotate(day=TruncDate("applied_at"))
            .values("day")
            .annotate(count=Count("id"))
        )
        counts_map = {row["day"]: row["count"] for row in qs}

        if period == "week":
            # 7 ngày: hiển thị tất cả
            labels = [d.strftime("%d/%m") for d in days]
        else:
            # Tháng: nhãn thưa (cách 5 ngày) để không chật
            labels = [d.strftime("%d/%m") if i % 5 == 0 else "" for i, d in enumerate(days)]
        data = [counts_map.get(d, 0) for d in days]

    else:
        # Nhóm theo tháng (cho kỳ năm)
        months = []
        y, m = start.year, start.month
        while date(y, m, 1) <= end:
            months.append(date(y, m, 1))
            m += 1
            if m > 12:
                m = 1
                y += 1

        qs = (
            Application.objects.filter(applied_at__date__gte=start, applied_at__date__lte=end)
            .annotate(month=TruncMonth("applied_at"))
            .values("month")
            .annotate(count=Count("id"))
        )
        counts_map = {row["month"].date().replace(day=1): row["count"] for row in qs}
        labels = [mo.strftime("%m/%Y") for mo in months]
        data   = [counts_map.get(mo, 0) for mo in months]

    return labels, data


def _last_days_series(days: int = 7):
    """
    (labels, data) số hồ sơ nộp mỗi ngày trong `days` ngày gần nhất (tính cả hôm nay).
    Dùng cho biểu đồ cột "số đơn theo ngày" của Dashboard Admin.
    """
    today = timezone.localdate()
    start = today - timedelta(days=days - 1)

    qs = (
        Application.objects.filter(applied_at__date__gte=start, applied_at__date__lte=today)
        .annotate(day=TruncDate("applied_at"))
        .values("day")
        .annotate(count=Count("id"))
    )
    counts_map = {row["day"]: row["count"] for row in qs}

    labels, data = [], []
    for i in range(days):
        d = start + timedelta(days=i)
        labels.append(d.strftime("%d/%m"))
        data.append(counts_map.get(d, 0))
    return labels, data


def _get_hr_company(user):
    """Trả về công ty của HR; 404 nếu tài khoản chưa có doanh nghiệp."""
    company = getattr(user, "company", None)
    if company is None:
        raise Http404("Tài khoản chưa có thông tin doanh nghiệp.")
    return company


def _hr_job_performance_rows(company):
    """
    Dựng danh sách hiệu quả tuyển dụng theo từng tin của một công ty.

    Mỗi phần tử: {"job", "application_count", "funnel", "offered", "headcount",
    "avg_score", "deadline", "days_left", "is_expiring", "is_expired", "is_full"}.
    Dùng annotate để tránh N+1; application_count/funnel loại hồ sơ WITHDRAWN,
    avg_score chỉ tính hồ sơ SCORED có điểm.
    """
    jobs = (
        JobPost.objects.filter(company=company)
        .annotate(
            application_count=Count(
                "applications",
                filter=~Q(applications__current_status=Application.Status.WITHDRAWN),
            ),
            funnel_applied=Count(
                "applications",
                filter=Q(applications__current_status=Application.Status.APPLIED),
            ),
            funnel_reviewing=Count(
                "applications",
                filter=Q(applications__current_status=Application.Status.REVIEWING),
            ),
            funnel_interview=Count(
                "applications",
                filter=Q(applications__current_status=Application.Status.INTERVIEW),
            ),
            funnel_offered=Count(
                "applications",
                filter=Q(applications__current_status=Application.Status.OFFERED),
            ),
            funnel_hired=Count(
                "applications",
                filter=Q(applications__current_status=Application.Status.HIRED),
            ),
            avg_score=Avg(
                "applications__similarity_score",
                filter=Q(
                    applications__scoring_status=Application.ScoringStatus.SCORED,
                    applications__similarity_score__isnull=False,
                ),
            ),
        )
        .order_by("-created_at")
    )

    rows = []
    for job in jobs:
        avg = job.avg_score
        if avg is not None:
            avg = round(avg, 3)
        offered = job.funnel_offered + job.funnel_hired
        rows.append({
            "job": job,
            "application_count": job.application_count,
            "funnel": {
                "APPLIED": job.funnel_applied,
                "REVIEWING": job.funnel_reviewing,
                "INTERVIEW": job.funnel_interview,
                "OFFERED": job.funnel_offered,
                "HIRED": job.funnel_hired,
            },
            "offered": offered,
            "headcount": job.headcount,
            "avg_score": avg,
            "deadline": job.deadline,
            "days_left": job.days_left,
            "is_expiring": job.is_expiring,
            "is_expired": job.is_expired,
            "is_full": offered >= job.headcount,
        })
    return rows


class DashboardView(StaffRequiredMixin, TemplateView):
    template_name = "dashboard/index.html"

    # ── Tính start/end từ tham số GET ────────────────────────────────────
    def _resolve_period(self):
        """
        Đọc GET params, trả về (period, start, end, filter_value, period_display, error_msg).
        Mặc định: tuần hiện tại.
        """
        today = timezone.localdate()
        period = self.request.GET.get("period", "week")
        if period not in {"week", "month", "year"}:
            period = "week"

        # Giá trị bộ lọc người dùng đã chọn (để pre-fill form)
        filter_value = self.request.GET.get("filter_value", "").strip()

        error_msg = None

        if period == "week":
            if filter_value:
                bounds = _week_bounds(filter_value)
                if bounds is None:
                    error_msg = "Tuần không hợp lệ. Hiển thị tuần hiện tại."
                    bounds = None
            else:
                bounds = None

            if bounds is None:
                # Mặc định: tuần hiện tại (thứ 2 → chủ nhật)
                iso = today.isocalendar()
                start = date.fromisocalendar(iso[0], iso[1], 1)
                end   = date.fromisocalendar(iso[0], iso[1], 7)
                filter_value = f"{iso[0]}-W{iso[1]:02d}"
            else:
                start, end = bounds

            period_display = f"Tuần {start.isocalendar()[1]}/{start.year} ({start.strftime('%d/%m')} – {end.strftime('%d/%m/%Y')})"

        elif period == "month":
            if filter_value:
                bounds = _month_bounds(filter_value)
                if bounds is None:
                    error_msg = "Tháng không hợp lệ. Hiển thị tháng hiện tại."
                    bounds = None
            else:
                bounds = None

            if bounds is None:
                last_day = calendar.monthrange(today.year, today.month)[1]
                start = date(today.year, today.month, 1)
                end   = date(today.year, today.month, last_day)
                filter_value = f"{today.year}-{today.month:02d}"
            else:
                start, end = bounds

            period_display = f"Tháng {start.month}/{start.year}"

        else:  # year
            if filter_value:
                bounds = _year_bounds(filter_value)
                if bounds is None:
                    error_msg = "Năm không hợp lệ. Hiển thị năm hiện tại."
                    bounds = None
            else:
                bounds = None

            if bounds is None:
                start = date(today.year, 1, 1)
                end   = date(today.year, 12, 31)
                filter_value = str(today.year)
            else:
                start, end = bounds

            period_display = f"Năm {start.year}"

        return period, start, end, filter_value, period_display, error_msg

    def get_template_names(self):
        """HR thấy dashboard riêng của công ty; Admin dùng dashboard toàn hệ thống."""
        if getattr(self.request.user, "role", None) == User.Role.HR:
            return ["dashboard/hr_dashboard.html"]
        return ["dashboard/index.html"]

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        if getattr(self.request.user, "role", None) == User.Role.HR:
            self._build_hr_context(context)
        else:
            self._build_admin_context(context)
        return context

    def _build_admin_context(self, context):
        today = timezone.localdate()

        # ── 8.1a / 18.1 Thống kê tổng quan ───────────────────────────────
        total_jobs         = JobPost.objects.count()
        open_jobs          = JobPost.objects.filter(status=JobPost.Status.OPEN).count()
        total_applications = Application.objects.count()

        # Thẻ người dùng & tài khoản bị khóa (18.1)
        total_users  = User.objects.count()
        locked_users = User.objects.filter(is_active=False).count()

        # Phân loại người dùng theo vai trò (biểu đồ vành khuyên 18.1)
        role_counts = {
            role: User.objects.filter(role=role).count()
            for role, _ in User.Role.choices
        }

        status_counts = {
            status: Application.objects.filter(current_status=status).count()
            for status, _ in Application.Status.choices
        }

        # ── 18.3 Tỷ lệ OFFERED — không tính WITHDRAWN, xử lý trạng thái rỗng
        # Cả hồ sơ đang đề nghị (OFFERED) và đã nhận việc (HIRED) đều tính là đã có offer.
        offered_count = status_counts.get(Application.Status.OFFERED, 0) + status_counts.get(
            Application.Status.HIRED, 0
        )
        offered_base  = total_applications - status_counts.get(Application.Status.WITHDRAWN, 0)
        offered_rate  = (
            round(offered_count / offered_base * 100, 1) if offered_base > 0 else None
        )

        # ── 8.1c Điểm phù hợp trung bình ─────────────────────────────────
        avg_score_result = Application.objects.filter(
            scoring_status=Application.ScoringStatus.SCORED,
            similarity_score__isnull=False,
        ).aggregate(avg=Avg("similarity_score"))
        avg_score = avg_score_result["avg"]
        if avg_score is not None:
            avg_score = round(avg_score, 3)

        # ── 8.1d Top 5 tin tuyển dụng ────────────────────────────────────
        top_jobs = list(
            JobPost.objects.annotate(app_count=Count("applications"))
            .filter(app_count__gt=0)
            .order_by("-app_count")[:5]
        )

        # ── Màu sắc / CSS trạng thái ─────────────────────────────────────
        status_colors = {
            Application.Status.APPLIED:   "#6c757d",
            Application.Status.REVIEWING: "#0dcaf0",
            Application.Status.INTERVIEW: "#0d6efd",
            Application.Status.OFFERED:   "#ffc107",
            Application.Status.HIRED:     "#198754",
            Application.Status.REJECTED:  "#dc3545",
            Application.Status.WITHDRAWN: "#adb5bd",
        }
        status_css = {
            Application.Status.APPLIED:   "secondary",
            Application.Status.REVIEWING: "info",
            Application.Status.INTERVIEW: "primary",
            Application.Status.OFFERED:   "warning",
            Application.Status.HIRED:     "success",
            Application.Status.REJECTED:  "danger",
            Application.Status.WITHDRAWN: "secondary",
        }
        status_rows = [
            {"status": s, "label": l, "count": status_counts.get(s, 0), "css": status_css.get(s, "light")}
            for s, l in Application.Status.choices
        ]

        status_labels_list = [l for _, l in Application.Status.choices]
        status_data_list   = [status_counts.get(s, 0) for s, _ in Application.Status.choices]
        status_color_list  = [status_colors.get(s, "#aaa") for s, _ in Application.Status.choices]
        top_job_labels     = [j.title[:30] + ("…" if len(j.title) > 30 else "") for j in top_jobs]
        top_job_data       = [j.app_count for j in top_jobs]

        # ── 18.1 Phân loại người dùng theo vai trò (vành khuyên) ─────────
        user_role_labels = [label for _, label in User.Role.choices]
        user_role_data   = [role_counts.get(role, 0) for role, _ in User.Role.choices]
        user_role_colors = ["#dc3545", "#0d6efd", "#198754"]  # ADMIN, HR, CANDIDATE
        has_user_data    = any(user_role_data)

        # ── 18.1 Số đơn theo ngày (7 ngày qua) ───────────────────────────
        daily_labels, daily_data = _last_days_series(7)

        # ── 8.4 Thống kê theo thời gian — kỳ HR chọn ────────────────────
        period, start, end, filter_value, period_display, error_msg = self._resolve_period()
        time_labels, time_data = _build_time_series(period, start, end)

        # Tóm tắt kỳ
        period_total    = sum(time_data)
        period_new_jobs = JobPost.objects.filter(
            created_at__date__gte=start, created_at__date__lte=end
        ).count()

        # Danh sách năm để dropdown (5 năm gần nhất)
        current_year = timezone.localdate().year
        year_choices = list(range(current_year, current_year - 5, -1))

        context.update({
            "total_jobs":         total_jobs,
            "open_jobs":          open_jobs,
            "total_applications": total_applications,
            "total_users":        total_users,
            "locked_users":       locked_users,
            "updated_at":         today,
            "offered_count":      offered_count,
            "offered_base":       offered_base,
            "offered_rate":       offered_rate,
            "avg_score":          avg_score,
            "status_rows":        status_rows,
            "top_jobs":           top_jobs,
            "has_user_data":      has_user_data,
            "chart_status_labels":  mark_safe(json.dumps(status_labels_list, ensure_ascii=False)),
            "chart_status_data":    mark_safe(json.dumps(status_data_list)),
            "chart_status_colors":  mark_safe(json.dumps(status_color_list)),
            "chart_top_job_labels": mark_safe(json.dumps(top_job_labels, ensure_ascii=False)),
            "chart_top_job_data":   mark_safe(json.dumps(top_job_data)),
            "chart_user_labels":    mark_safe(json.dumps(user_role_labels, ensure_ascii=False)),
            "chart_user_data":      mark_safe(json.dumps(user_role_data)),
            "chart_user_colors":    mark_safe(json.dumps(user_role_colors)),
            "chart_daily_labels":   mark_safe(json.dumps(daily_labels, ensure_ascii=False)),
            "chart_daily_data":     mark_safe(json.dumps(daily_data)),
            # Thời gian
            "period":           period,
            "filter_value":     filter_value,
            "period_display":   period_display,
            "period_total":     period_total,
            "period_new_jobs":  period_new_jobs,
            "period_start":     start,
            "period_end":       end,
            "time_error":       error_msg,
            "year_choices":     year_choices,
            "chart_time_labels": mark_safe(json.dumps(time_labels, ensure_ascii=False)),
            "chart_time_data":   mark_safe(json.dumps(time_data)),
        })
        return context

    def _build_hr_context(self, context):
        """Context dashboard riêng cho HR — chỉ dữ liệu công ty mình (FR-H3, FR-H7)."""
        company = _get_hr_company(self.request.user)

        company_jobs = JobPost.objects.filter(company=company)
        total_jobs = company_jobs.count()
        open_jobs = company_jobs.filter(status=JobPost.Status.OPEN).count()

        company_applications = Application.objects.filter(job_post__company=company)
        total_applications = company_applications.exclude(
            current_status=Application.Status.WITHDRAWN
        ).count()

        status_counts = {
            status: company_applications.filter(current_status=status).count()
            for status, _ in Application.Status.choices
        }

        # Tỷ lệ OFFERED — tránh chia cho 0.
        # Cả hồ sơ đang đề nghị (OFFERED) và đã nhận việc (HIRED) đều tính là đã có offer.
        offered_count = status_counts.get(Application.Status.OFFERED, 0) + status_counts.get(
            Application.Status.HIRED, 0
        )
        offered_rate = (
            round(offered_count / total_applications * 100, 1)
            if total_applications > 0
            else None
        )

        # Điểm phù hợp trung bình — chỉ hồ sơ đã chấm (SCORED) có điểm.
        avg_score_result = company_applications.filter(
            scoring_status=Application.ScoringStatus.SCORED,
            similarity_score__isnull=False,
        ).aggregate(avg=Avg("similarity_score"))
        avg_score = avg_score_result["avg"]
        if avg_score is not None:
            avg_score = round(avg_score, 3)

        # ── Phân bố hồ sơ theo trạng thái (kèm WITHDRAWN) ────────────────
        status_colors = {
            Application.Status.APPLIED:   "#6c757d",
            Application.Status.REVIEWING: "#0dcaf0",
            Application.Status.INTERVIEW: "#0d6efd",
            Application.Status.OFFERED:   "#ffc107",
            Application.Status.HIRED:     "#198754",
            Application.Status.REJECTED:  "#dc3545",
            Application.Status.WITHDRAWN: "#adb5bd",
        }
        status_css = {
            Application.Status.APPLIED:   "secondary",
            Application.Status.REVIEWING: "info",
            Application.Status.INTERVIEW: "primary",
            Application.Status.OFFERED:   "warning",
            Application.Status.HIRED:     "success",
            Application.Status.REJECTED:  "danger",
            Application.Status.WITHDRAWN: "secondary",
        }
        status_rows = [
            {
                "status": s,
                "label": l,
                "count": status_counts.get(s, 0),
                "css": status_css.get(s, "light"),
            }
            for s, l in Application.Status.choices
        ]
        status_labels_list = [l for _, l in Application.Status.choices]
        status_data_list = [status_counts.get(s, 0) for s, _ in Application.Status.choices]
        status_color_list = [status_colors.get(s, "#aaa") for s, _ in Application.Status.choices]
        has_status_data = any(status_data_list)

        # ── Hiệu quả tuyển dụng theo từng tin ────────────────────────────
        job_performance = _hr_job_performance_rows(company)
        job_chart_labels = [
            row["job"].title[:30] + ("…" if len(row["job"].title) > 30 else "")
            for row in job_performance
        ]
        job_chart_data = [row["application_count"] for row in job_performance]
        has_job_data = any(job_chart_data)

        context.update({
            "company":            company,
            "total_jobs":         total_jobs,
            "open_jobs":          open_jobs,
            "total_applications": total_applications,
            "offered_count":      offered_count,
            "offered_rate":       offered_rate,
            "avg_score":          avg_score,
            "status_rows":        status_rows,
            "job_performance":    job_performance,
            "has_status_data":    has_status_data,
            "has_job_data":       has_job_data,
            "chart_status_labels": mark_safe(json.dumps(status_labels_list, ensure_ascii=False)),
            "chart_status_data":   mark_safe(json.dumps(status_data_list)),
            "chart_status_colors": mark_safe(json.dumps(status_color_list)),
            "chart_job_labels":    mark_safe(json.dumps(job_chart_labels, ensure_ascii=False)),
            "chart_job_data":      mark_safe(json.dumps(job_chart_data)),
        })

