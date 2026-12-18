"""
dashboard/tests.py

Kiểm thử Dashboard HR theo công ty (Task 18.2 — FR-H3, FR-H7):
  • HR chỉ thấy dữ liệu công ty mình, không tính hồ sơ WITHDRAWN.
  • Hiệu quả tuyển dụng theo từng tin: phễu, OFFERED/headcount, điểm TB (chỉ SCORED).
  • Tỷ lệ OFFERED = None khi tổng hồ sơ = 0 (không chia cho 0).
  • ADMIN vẫn dùng dashboard toàn hệ thống; CANDIDATE bị chặn (403).
"""

import json
import shutil
import tempfile
from datetime import timedelta

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from accounts.models import CandidateCV, Company, User
from applications.models import Application
from jobs.models import JobPost

CV_TEXT = (
    "Lập trình viên Python với ba năm kinh nghiệm phát triển ứng dụng web Django, "
    "thành thạo cơ sở dữ liệu quan hệ và thiết kế REST API. "
) * 2


class MediaRootMixin:
    """Ghi tệp CV vào thư mục tạm thay vì MEDIA_ROOT thật trong lúc chạy test."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls._media_dir = tempfile.mkdtemp()
        cls._media_override = override_settings(MEDIA_ROOT=cls._media_dir)
        cls._media_override.enable()

    @classmethod
    def tearDownClass(cls):
        cls._media_override.disable()
        shutil.rmtree(cls._media_dir, ignore_errors=True)
        super().tearDownClass()


class HRDashboardTests(MediaRootMixin, TestCase):
    """Dữ liệu: 3 công ty (A có hồ sơ, B có hồ sơ, C rỗng) + 1 ADMIN."""

    def setUp(self):
        self.hr_a = self._make_user("hra", User.Role.HR, "HR Công ty A")
        self.company_a = Company.objects.create(owner=self.hr_a, name="Công ty A")
        self.hr_b = self._make_user("hrb", User.Role.HR, "HR Công ty B")
        self.company_b = Company.objects.create(owner=self.hr_b, name="Công ty B")
        self.hr_c = self._make_user("hrc", User.Role.HR, "HR Công ty C")
        self.company_c = Company.objects.create(owner=self.hr_c, name="Công ty C")
        self.admin = self._make_user("admin", User.Role.ADMIN, "Quản trị viên")

        self.candidates = [
            self._make_user(f"uv{i}", User.Role.CANDIDATE, f"Ứng viên {i}")
            for i in range(1, 7)
        ]
        self.cvs = [self._make_cv(c) for c in self.candidates]

        self.job_a1 = self._make_job(
            self.company_a, self.hr_a, title="Lập trình viên Python", headcount=2
        )
        self.job_a2 = self._make_job(
            self.company_a,
            self.hr_a,
            title="Thực tập sinh DevOps",
            headcount=1,
            deadline=timezone.localdate() + timedelta(days=2),
        )
        self.job_b1 = self._make_job(self.company_b, self.hr_b, title="Kế toán")

        # jobA1: APPLIED(SCORED 0.8), OFFERED(SCORED 0.6), INTERVIEW, WITHDRAWN
        self._make_app(
            self.job_a1, self.candidates[0], self.cvs[0],
            Application.Status.APPLIED, Application.ScoringStatus.SCORED, 0.8,
        )
        self._make_app(
            self.job_a1, self.candidates[1], self.cvs[1],
            Application.Status.OFFERED, Application.ScoringStatus.SCORED, 0.6,
        )
        self._make_app(
            self.job_a1, self.candidates[2], self.cvs[2],
            Application.Status.INTERVIEW, Application.ScoringStatus.PENDING, None,
        )
        self._make_app(
            self.job_a1, self.candidates[3], self.cvs[3],
            Application.Status.WITHDRAWN, Application.ScoringStatus.PENDING, None,
        )
        # jobA2: OFFERED (đủ chỉ tiêu vì headcount = 1), không có hồ sơ SCORED
        self._make_app(
            self.job_a2, self.candidates[4], self.cvs[4],
            Application.Status.OFFERED, Application.ScoringStatus.PENDING, None,
        )
        # jobB1: hồ sơ của công ty khác (không được tính cho công ty A)
        self._make_app(
            self.job_b1, self.candidates[5], self.cvs[5],
            Application.Status.APPLIED, Application.ScoringStatus.PENDING, None,
        )

    # ── Helpers tạo dữ liệu ──────────────────────────────────────────────
    @staticmethod
    def _make_user(username, role, full_name):
        return User.objects.create_user(
            username=username,
            email=f"{username}@mail.com",
            password="MatKhauManh123",
            full_name=full_name,
            role=role,
        )

    def _make_job(self, company, created_by, title="Tin tuyển dụng", **overrides):
        defaults = {
            "company": company,
            "created_by": created_by,
            "title": title,
            "location": "Hà Nội",
            "description": "Mô tả công việc",
            "requirements": "Yêu cầu công việc",
            "deadline": timezone.localdate() + timedelta(days=10),
            "status": JobPost.Status.OPEN,
            "headcount": 1,
        }
        defaults.update(overrides)
        return JobPost.objects.create(**defaults)

    def _make_cv(self, candidate):
        return CandidateCV.objects.create(
            candidate=candidate,
            title="CV chính",
            file=SimpleUploadedFile(
                "cv.pdf", b"%PDF-1.4 noi dung", content_type="application/pdf"
            ),
            original_name="cv.pdf",
            cv_text=CV_TEXT,
            extraction_status=CandidateCV.ExtractionStatus.OK,
        )

    def _make_app(self, job, candidate, cv, status, scoring_status, score):
        return Application.objects.create(
            job_post=job,
            candidate=candidate,
            cv=cv,
            current_status=status,
            scoring_status=scoring_status,
            similarity_score=score,
            ranking_position=1 if score is not None else None,
        )

    # ── Test ─────────────────────────────────────────────────────────────
    def test_hr_dashboard_scoped_to_company(self):
        self.client.force_login(self.hr_a)
        response = self.client.get(reverse("dashboard:index"))
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "dashboard/hr_dashboard.html")
        self.assertEqual(response.context["total_jobs"], 2)
        self.assertEqual(response.context["open_jobs"], 2)
        # 4 hồ sơ công ty A (đã loại 1 WITHDRAWN); hồ sơ công ty B không tính.
        self.assertEqual(response.context["total_applications"], 4)

    def test_hr_dashboard_excludes_withdrawn(self):
        self.client.force_login(self.hr_a)
        response = self.client.get(reverse("dashboard:index"))
        # Tổng thô 5 hồ sơ công ty A, sau khi loại WITHDRAWN còn 4.
        self.assertEqual(
            Application.objects.filter(job_post__company=self.company_a).count(), 5
        )
        self.assertEqual(response.context["total_applications"], 4)

    def test_offered_rate_computed(self):
        self.client.force_login(self.hr_a)
        response = self.client.get(reverse("dashboard:index"))
        self.assertEqual(response.context["offered_count"], 2)
        self.assertEqual(response.context["offered_rate"], 50.0)

    def test_job_performance_numbers(self):
        self.client.force_login(self.hr_a)
        response = self.client.get(reverse("dashboard:index"))
        rows = {row["job"].pk: row for row in response.context["job_performance"]}

        row = rows[self.job_a1.pk]
        self.assertEqual(row["application_count"], 3)
        self.assertEqual(
            row["funnel"],
            {"APPLIED": 1, "REVIEWING": 0, "INTERVIEW": 1, "OFFERED": 1, "HIRED": 0},
        )
        self.assertEqual(row["offered"], 1)
        self.assertEqual(row["headcount"], 2)
        self.assertAlmostEqual(row["avg_score"], 0.7, places=3)
        self.assertFalse(row["is_full"])

        # jobA2: 1 OFFERED / headcount 1 => đủ chỉ tiêu; không có hồ sơ SCORED.
        row2 = rows[self.job_a2.pk]
        self.assertEqual(row2["application_count"], 1)
        self.assertEqual(row2["offered"], 1)
        self.assertTrue(row2["is_full"])
        self.assertIsNone(row2["avg_score"])

    def test_offered_rate_none_when_no_applications(self):
        self.client.force_login(self.hr_c)
        response = self.client.get(reverse("dashboard:index"))
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "dashboard/hr_dashboard.html")
        self.assertEqual(response.context["total_applications"], 0)
        self.assertIsNone(response.context["offered_rate"])
        self.assertIsNone(response.context["avg_score"])

    def test_admin_uses_global_dashboard(self):
        self.client.force_login(self.admin)
        response = self.client.get(reverse("dashboard:index"))
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "dashboard/index.html")
        self.assertEqual(response.context["total_jobs"], 3)
        # Toàn hệ thống: 6 hồ sơ (5 của công ty A + 1 của công ty B).
        self.assertEqual(response.context["total_applications"], 6)

    def test_candidate_forbidden(self):
        self.client.force_login(self.candidates[0])
        response = self.client.get(reverse("dashboard:index"))
        self.assertEqual(response.status_code, 403)


class AdminDashboardTests(MediaRootMixin, TestCase):
    """Dashboard Admin (Task 18.1, 18.3): số liệu toàn hệ thống, phân loại người dùng,
    tài khoản bị khóa, tỷ lệ OFFERED loại WITHDRAWN, biểu đồ số đơn theo ngày."""

    def setUp(self):
        self.admin = self._make_user("admin", User.Role.ADMIN, "Quản trị viên")
        self.hr = self._make_user("hr", User.Role.HR, "HR Công ty")
        self.company = Company.objects.create(owner=self.hr, name="Công ty Demo")
        self.candidate = self._make_user("uv1", User.Role.CANDIDATE, "Ứng viên 1")
        self.candidate2 = self._make_user("uv2", User.Role.CANDIDATE, "Ứng viên 2")
        # Tài khoản bị khóa không tính là đăng nhập được.
        self._make_user("locked", User.Role.CANDIDATE, "Ứng viên bị khóa", is_active=False)

        self.job = JobPost.objects.create(
            company=self.company,
            created_by=self.hr,
            title="Lập trình viên Python",
            location="Hà Nội",
            description="Mô tả",
            requirements="Yêu cầu",
            deadline=timezone.localdate() + timedelta(days=10),
            status=JobPost.Status.OPEN,
            headcount=2,
        )
        cv1 = self._make_cv(self.candidate)
        cv2 = self._make_cv(self.candidate2)

        self._make_app(self.job, self.candidate, cv1, Application.Status.OFFERED)
        self._make_app(self.job, self.candidate2, cv2, Application.Status.WITHDRAWN)

    @staticmethod
    def _make_user(username, role, full_name, **extra):
        return User.objects.create_user(
            username=username,
            email=f"{username}@mail.com",
            password="MatKhauManh123",
            full_name=full_name,
            role=role,
            **extra,
        )

    def _make_cv(self, candidate):
        return CandidateCV.objects.create(
            candidate=candidate,
            title="CV chính",
            file=SimpleUploadedFile(
                "cv.pdf", b"%PDF-1.4 noi dung", content_type="application/pdf"
            ),
            original_name="cv.pdf",
            cv_text=CV_TEXT,
            extraction_status=CandidateCV.ExtractionStatus.OK,
        )

    def _make_app(self, job, candidate, cv, status):
        return Application.objects.create(
            job_post=job,
            candidate=candidate,
            cv=cv,
            current_status=status,
            scoring_status=Application.ScoringStatus.PENDING,
        )

    def test_admin_overview_counts(self):
        self.client.force_login(self.admin)
        response = self.client.get(reverse("dashboard:index"))
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "dashboard/index.html")
        # 5 tài khoản: admin, hr, uv1, uv2, locked.
        self.assertEqual(response.context["total_users"], 5)
        self.assertEqual(response.context["locked_users"], 1)
        self.assertEqual(response.context["total_applications"], 2)
        self.assertEqual(response.context["updated_at"], timezone.localdate())

    def test_user_role_distribution(self):
        self.client.force_login(self.admin)
        response = self.client.get(reverse("dashboard:index"))
        role_data = dict(
            zip(json.loads(response.context["chart_user_labels"]),
                json.loads(response.context["chart_user_data"]))
        )
        self.assertEqual(role_data["Quản trị"], 1)
        self.assertEqual(role_data["Nhà tuyển dụng"], 1)
        self.assertEqual(role_data["Ứng viên"], 3)  # gồm cả tài khoản bị khóa

    def test_offered_rate_excludes_withdrawn(self):
        self.client.force_login(self.admin)
        response = self.client.get(reverse("dashboard:index"))
        # 2 hồ sơ, 1 WITHDRAWN → mẫu số = 1, 1 OFFERED → 100%.
        self.assertEqual(response.context["offered_count"], 1)
        self.assertEqual(response.context["offered_base"], 1)
        self.assertEqual(response.context["offered_rate"], 100.0)

    def test_daily_bar_chart_has_seven_points(self):
        self.client.force_login(self.admin)
        response = self.client.get(reverse("dashboard:index"))
        labels = json.loads(response.context["chart_daily_labels"])
        data = json.loads(response.context["chart_daily_data"])
        self.assertEqual(len(labels), 7)
        self.assertEqual(len(data), 7)
        # Cả hai hồ sơ đều nộp hôm nay → ngày cuối cùng = 2.
        self.assertEqual(data[-1], 2)


class AdminDashboardEmptyTests(TestCase):
    """Admin dashboard khi chưa có hồ sơ: tỷ lệ OFFERED hiển thị trạng thái rỗng."""

    def test_offered_rate_none_when_empty(self):
        admin = User.objects.create_user(
            username="admin",
            email="admin@mail.com",
            password="MatKhauManh123",
            full_name="Quản trị viên",
            role=User.Role.ADMIN,
        )
        self.client.force_login(admin)
        response = self.client.get(reverse("dashboard:index"))
        self.assertEqual(response.status_code, 200)
        self.assertIsNone(response.context["offered_rate"])
        self.assertEqual(response.context["offered_base"], 0)
