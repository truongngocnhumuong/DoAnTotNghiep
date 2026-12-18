"""
jobs/tests.py

Kiểm thử app Tin tuyển dụng:
  • Model: ràng buộc unique/ràng buộc `created_by`.
  • Service chuyển trạng thái (Task 13.3): publish/close/reopen và Admin đóng/mở lại.
  • Thuộc tính tính toán: `is_open_for_applications`, `is_expiring`, `is_full`, ...
  • Gợi ý việc làm (Task 14.3): công thức cho điểm và loại tin đã nộp.
  • Phạm vi theo công ty: HR công ty khác nhận 404.
"""

from datetime import timedelta

from django.core.exceptions import ValidationError
from django.db.models.deletion import ProtectedError
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from accounts.models import CandidateProfile, Company, User
from jobs.models import JobCategory, JobPost, WorkMode
from jobs.services import (
    admin_close_job,
    admin_reopen_job,
    close_job,
    publish_job,
    recommend_jobs,
    reopen_job,
)
from notifications.models import AuditLog, Notification
from notifications.services import AuditAction, NotificationType


def _make_user(username, role, full_name):
    return User.objects.create_user(
        username=username,
        email=f"{username}@mail.com",
        password="MatKhauManh123",
        full_name=full_name,
        role=role,
    )


class JobPostModelTests(TestCase):
    def setUp(self):
        self.hr = _make_user("hr1", User.Role.HR, "Tran Thi HR")
        self.company = Company.objects.create(owner=self.hr, name="Cong ty ABC")
        self.candidate = _make_user("uv1", User.Role.CANDIDATE, "Ung Vien")

    def test_created_by_must_be_hr_or_admin(self):
        job = JobPost(
            title="Lap trinh vien Python",
            description="Mo ta",
            requirements="Yeu cau",
            deadline=timezone.localdate() + timedelta(days=7),
            status=JobPost.Status.OPEN,
            company=self.company,
            created_by=self.candidate,
        )
        with self.assertRaises(ValidationError):
            job.full_clean()

    def test_created_by_is_protected(self):
        JobPost.objects.create(
            title="Lap trinh vien Python",
            description="Mo ta",
            requirements="Yeu cau",
            deadline=timezone.localdate() + timedelta(days=7),
            status=JobPost.Status.OPEN,
            company=self.company,
            created_by=self.hr,
        )
        with self.assertRaises(ProtectedError):
            self.hr.delete()

    def test_salary_min_cannot_exceed_max(self):
        job = JobPost(
            title="Dev",
            location="Ha Noi",
            description="Mo ta",
            requirements="Yeu cau",
            deadline=timezone.localdate() + timedelta(days=7),
            status=JobPost.Status.DRAFT,
            company=self.company,
            created_by=self.hr,
            salary_min=30,
            salary_max=10,
        )
        with self.assertRaises(ValidationError):
            job.full_clean()


class JobServiceTestBase(TestCase):
    """HR + công ty dùng chung cho test service/trạng thái/xếp hạng."""

    def setUp(self):
        self.hr = _make_user("hrsv", User.Role.HR, "HR Service")
        self.company = Company.objects.create(owner=self.hr, name="Cong ty Service")
        self.other_hr = _make_user("hrsv2", User.Role.HR, "HR Khac")
        self.other_company = Company.objects.create(
            owner=self.other_hr, name="Cong ty Khac"
        )

    def _make_job(self, company=None, created_by=None, **overrides):
        company = company or self.company
        created_by = created_by or company.owner
        defaults = {
            "company": company,
            "created_by": created_by,
            "title": "Lap trinh vien Python",
            "location": "Ha Noi",
            "description": "Mo ta cong viec",
            "requirements": "Yeu cau cong viec",
            "deadline": timezone.localdate() + timedelta(days=10),
            "status": JobPost.Status.DRAFT,
        }
        defaults.update(overrides)
        return JobPost.objects.create(**defaults)


class JobStatusTransitionTests(JobServiceTestBase):
    def test_publish_draft_to_open_logs_audit(self):
        job = self._make_job(status=JobPost.Status.DRAFT)
        publish_job(job, self.hr)
        job.refresh_from_db()
        self.assertEqual(job.status, JobPost.Status.OPEN)
        self.assertTrue(
            AuditLog.objects.filter(
                actor=self.hr,
                action=AuditAction.JOB_PUBLISHED,
                target_id=str(job.pk),
            ).exists()
        )

    def test_publish_only_from_draft(self):
        job = self._make_job(status=JobPost.Status.OPEN)
        with self.assertRaises(ValidationError):
            publish_job(job, self.hr)

    def test_publish_rejects_passed_deadline(self):
        job = self._make_job(
            status=JobPost.Status.DRAFT,
            deadline=timezone.localdate() - timedelta(days=1),
        )
        with self.assertRaises(ValidationError):
            publish_job(job, self.hr)

    def test_publish_rejects_admin_closed_job(self):
        job = self._make_job(status=JobPost.Status.DRAFT, admin_closed=True)
        with self.assertRaises(ValidationError):
            publish_job(job, self.hr)

    def test_close_open_to_closed_logs_audit(self):
        job = self._make_job(status=JobPost.Status.OPEN)
        close_job(job, self.hr)
        job.refresh_from_db()
        self.assertEqual(job.status, JobPost.Status.CLOSED)
        self.assertTrue(
            AuditLog.objects.filter(
                action=AuditAction.JOB_CLOSED, target_id=str(job.pk)
            ).exists()
        )

    def test_close_only_from_open(self):
        job = self._make_job(status=JobPost.Status.DRAFT)
        with self.assertRaises(ValidationError):
            close_job(job, self.hr)

    def test_reopen_closed_to_open_logs_audit(self):
        job = self._make_job(status=JobPost.Status.CLOSED, admin_closed=False)
        reopen_job(job, self.hr)
        job.refresh_from_db()
        self.assertEqual(job.status, JobPost.Status.OPEN)
        self.assertTrue(
            AuditLog.objects.filter(
                action=AuditAction.JOB_REOPENED, target_id=str(job.pk)
            ).exists()
        )

    def test_reopen_blocked_when_admin_closed(self):
        job = self._make_job(status=JobPost.Status.CLOSED, admin_closed=True)
        with self.assertRaises(ValidationError):
            reopen_job(job, self.hr)

    def test_admin_close_sets_flags_and_notifies_hr(self):
        job = self._make_job(status=JobPost.Status.OPEN)
        admin_close_job(job, self.other_hr, "Vi pham quy dinh")
        job.refresh_from_db()
        self.assertEqual(job.status, JobPost.Status.CLOSED)
        self.assertTrue(job.admin_closed)
        self.assertEqual(job.admin_note, "Vi pham quy dinh")
        self.assertTrue(
            AuditLog.objects.filter(
                action=AuditAction.JOB_ADMIN_CLOSED, target_id=str(job.pk)
            ).exists()
        )
        self.assertTrue(
            Notification.objects.filter(
                recipient=self.hr, type=NotificationType.JOB_CLOSED
            ).exists()
        )

    def test_admin_close_requires_reason(self):
        job = self._make_job(status=JobPost.Status.OPEN)
        with self.assertRaises(ValidationError):
            admin_close_job(job, self.other_hr, "   ")

    def test_admin_close_only_from_open(self):
        job = self._make_job(status=JobPost.Status.DRAFT)
        with self.assertRaises(ValidationError):
            admin_close_job(job, self.other_hr, "Ly do")

    def test_admin_reopen_clears_admin_closed(self):
        job = self._make_job(status=JobPost.Status.CLOSED, admin_closed=True)
        admin_reopen_job(job, self.other_hr)
        job.refresh_from_db()
        self.assertEqual(job.status, JobPost.Status.OPEN)
        self.assertFalse(job.admin_closed)
        self.assertTrue(
            AuditLog.objects.filter(
                action=AuditAction.JOB_ADMIN_REOPENED, target_id=str(job.pk)
            ).exists()
        )

    def test_admin_reopen_requires_admin_closed(self):
        job = self._make_job(status=JobPost.Status.CLOSED, admin_closed=False)
        with self.assertRaises(ValidationError):
            admin_reopen_job(job, self.other_hr)


class JobComputedPropertiesTests(JobServiceTestBase):
    def test_open_for_applications_respects_flags(self):
        open_job = self._make_job(status=JobPost.Status.OPEN)
        self.assertTrue(open_job.is_open_for_applications)

        admin_closed = self._make_job(
            status=JobPost.Status.OPEN, admin_closed=True
        )
        self.assertFalse(admin_closed.is_open_for_applications)

        expired = self._make_job(
            status=JobPost.Status.OPEN,
            deadline=timezone.localdate() - timedelta(days=1),
        )
        self.assertFalse(expired.is_open_for_applications)
        self.assertTrue(expired.is_expired)

    def test_open_for_applications_false_when_hr_inactive(self):
        job = self._make_job(status=JobPost.Status.OPEN)
        User.objects.filter(pk=self.hr.pk).update(is_active=False)
        job.refresh_from_db()
        self.assertFalse(job.is_open_for_applications)

    def test_days_left_and_expiring_window(self):
        soon = self._make_job(
            status=JobPost.Status.OPEN,
            deadline=timezone.localdate() + timedelta(days=2),
        )
        self.assertEqual(soon.days_left, 2)
        self.assertTrue(soon.is_expiring)

        later = self._make_job(
            status=JobPost.Status.OPEN,
            deadline=timezone.localdate() + timedelta(days=10),
        )
        self.assertFalse(later.is_expiring)

    def test_salary_display(self):
        neg = self._make_job(salary_min=None, salary_max=None)
        self.assertEqual(neg.salary_display, "Thỏa thuận")
        full = self._make_job(salary_min=10, salary_max=20)
        self.assertEqual(full.salary_display, "10 - 20 triệu")
        only_min = self._make_job(salary_min=15, salary_max=None)
        self.assertEqual(only_min.salary_display, "Từ 15 triệu")


class RecommendJobsTests(JobServiceTestBase):
    def setUp(self):
        super().setUp()
        self.candidate = _make_user("uvrecommend", User.Role.CANDIDATE, "UV Goi Y")
        self.category = JobCategory.objects.create(
            name="Lap trinh Backend", slug="lap-trinh-backend"
        )

    def test_scores_and_labels_matching_job(self):
        job = self._make_job(
            status=JobPost.Status.OPEN,
            category=self.category,
            title="Lap trinh vien Python",
            location="Ha Noi",
            work_mode=WorkMode.REMOTE,
            requirements="Python Django REST API",
        )
        profile = CandidateProfile.objects.create(
            user=self.candidate,
            preferred_category=self.category,
            preferred_location="Ha Noi",
            preferred_work_mode=WorkMode.REMOTE,
            skills="Python, Django",
        )
        results = recommend_jobs(profile)
        self.assertEqual(len(results), 1)
        self.assertEqual(results[0]["job"].pk, job.pk)
        self.assertTrue(results[0]["is_match"])
        # 3 (danh mục) + 2 (địa điểm) + 2 (hình thức) + 2 (kỹ năng)
        self.assertEqual(results[0]["score"], 9)

    def test_only_open_jobs_are_considered(self):
        self._make_job(status=JobPost.Status.DRAFT, category=self.category)
        closed = self._make_job(status=JobPost.Status.CLOSED, category=self.category)
        admin_closed = self._make_job(
            status=JobPost.Status.OPEN, category=self.category, admin_closed=True
        )
        open_job = self._make_job(status=JobPost.Status.OPEN, category=self.category)

        profile = CandidateProfile.objects.create(
            user=self.candidate, preferred_category=self.category
        )
        results = recommend_jobs(profile)
        ids = {item["job"].pk for item in results}
        self.assertEqual(ids, {open_job.pk})
        self.assertNotIn(closed.pk, ids)
        self.assertNotIn(admin_closed.pk, ids)

    def test_excludes_applied_jobs(self):
        job = self._make_job(status=JobPost.Status.OPEN, category=self.category)
        # Tin lệch định hướng, còn mở — KHÔNG được đẩy ra thay thế tin đã nộp.
        self._make_job(status=JobPost.Status.OPEN, title="Ke toan tong hop")
        profile = CandidateProfile.objects.create(
            user=self.candidate, preferred_category=self.category
        )
        results = recommend_jobs(profile, applied_job_ids=[job.pk])
        self.assertEqual(results, [])

    def test_empty_profile_returns_latest_without_label(self):
        job = self._make_job(status=JobPost.Status.OPEN, category=self.category)
        profile = CandidateProfile.objects.create(user=self.candidate)
        results = recommend_jobs(profile)
        self.assertEqual([item["job"].pk for item in results], [job.pk])
        self.assertEqual(results[0]["score"], 0)
        self.assertFalse(results[0]["is_match"])

    def test_no_match_with_direction_returns_empty(self):
        """Hồ sơ đã có định hướng nhưng không tin nào khớp → không gợi ý tin nào."""
        self._make_job(status=JobPost.Status.OPEN)
        profile = CandidateProfile.objects.create(
            user=self.candidate,
            preferred_category=JobCategory.objects.create(
                name="Ke toan", slug="ke-toan"
            ),
        )
        results = recommend_jobs(profile)
        self.assertEqual(results, [])

    def test_results_sorted_by_score_descending(self):
        # low chỉ khớp địa điểm (+2); high khớp đủ danh mục/địa điểm/kỹ năng (+6).
        low = self._make_job(
            status=JobPost.Status.OPEN,
            title="Backend khong khop",
            location="Ha Noi",
        )
        high = self._make_job(
            status=JobPost.Status.OPEN,
            category=self.category,
            title="Python Django",
            location="Ha Noi",
            requirements="Python",
        )
        profile = CandidateProfile.objects.create(
            user=self.candidate,
            preferred_category=self.category,
            preferred_location="Ha Noi",
            skills="Python",
        )
        results = recommend_jobs(profile)
        self.assertEqual([item["job"].pk for item in results], [high.pk, low.pk])
        self.assertGreater(results[0]["score"], results[-1]["score"])

    def test_multiple_preferred_locations_are_matched_individually(self):
        # "Da Nang, Quy Nhon" tách theo dấu phẩy → khớp được tin ở "Da Nang".
        job = self._make_job(
            status=JobPost.Status.OPEN,
            title="Chuyen vien QA/Tester",
            location="Da Nang",
        )
        profile = CandidateProfile.objects.create(
            user=self.candidate,
            preferred_location="Da Nang, Quy Nhon",
        )
        results = recommend_jobs(profile)
        self.assertEqual([item["job"].pk for item in results], [job.pk])
        self.assertTrue(results[0]["is_match"])
        # Chỉ khớp địa điểm (+2).
        self.assertEqual(results[0]["score"], 2)

    def test_job_matching_only_work_mode_is_excluded(self):
        relevant = self._make_job(status=JobPost.Status.OPEN, category=self.category)
        mode_only = self._make_job(
            status=JobPost.Status.OPEN,
            title="Ke toan tong hop",
            location="Hai Phong",
            work_mode=WorkMode.ONSITE,
        )
        profile = CandidateProfile.objects.create(
            user=self.candidate,
            preferred_category=self.category,
            preferred_work_mode=WorkMode.ONSITE,
        )
        results = recommend_jobs(profile)
        ids = {item["job"].pk for item in results}
        self.assertEqual(ids, {relevant.pk})
        self.assertNotIn(mode_only.pk, ids)

    def test_job_matching_only_skills_is_excluded(self):
        relevant = self._make_job(status=JobPost.Status.OPEN, category=self.category)
        skill_only = self._make_job(
            status=JobPost.Status.OPEN,
            title="Python Developer",
            location="Hai Phong",
            requirements="Python Django",
        )
        profile = CandidateProfile.objects.create(
            user=self.candidate,
            preferred_category=self.category,
            skills="Python",
        )
        results = recommend_jobs(profile)
        ids = {item["job"].pk for item in results}
        self.assertEqual(ids, {relevant.pk})
        self.assertNotIn(skill_only.pk, ids)


class HRJobScopingTests(JobServiceTestBase):
    def setUp(self):
        super().setUp()
        self.job = self._make_job(status=JobPost.Status.OPEN)
        self.other_job = self._make_job(
            company=self.other_company, status=JobPost.Status.OPEN
        )

    def test_hr_detail_of_other_company_gets_404(self):
        self.client.force_login(self.other_hr)
        url = reverse("jobs:hr-job-detail", args=[self.job.pk])
        self.assertEqual(self.client.get(url).status_code, 404)

    def test_hr_update_of_other_company_gets_404(self):
        self.client.force_login(self.other_hr)
        url = reverse("jobs:hr-job-update", args=[self.job.pk])
        self.assertEqual(self.client.get(url).status_code, 404)

    def test_hr_job_list_only_shows_own_company(self):
        self.client.force_login(self.hr)
        response = self.client.get(reverse("jobs:hr-job-list"))
        self.assertEqual(response.status_code, 200)
        jobs = list(response.context["jobs"])
        self.assertIn(self.job, jobs)
        self.assertNotIn(self.other_job, jobs)

    def test_hr_can_publish_before(self):
        draft = self._make_job(status=JobPost.Status.DRAFT)
        self.client.force_login(self.hr)
        url = reverse("jobs:hr-job-publish", args=[draft.pk])
        response = self.client.post(url)
        self.assertRedirects(
            response, reverse("jobs:hr-job-detail", args=[draft.pk])
        )
        draft.refresh_from_db()
        self.assertEqual(draft.status, JobPost.Status.OPEN)

    def test_hr_cannot_publish_other_company_job(self):
        draft = self._make_job(
            company=self.other_company, status=JobPost.Status.DRAFT
        )
        self.client.force_login(self.hr)
        url = reverse("jobs:hr-job-publish", args=[draft.pk])
        self.assertEqual(self.client.post(url).status_code, 404)
