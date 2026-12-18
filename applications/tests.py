"""
applications/tests.py

Kiểm thử app Hồ sơ ứng tuyển (Task 15):
  • Model: ràng buộc unique (job, candidate), ràng buộc điểm số, lịch sử trạng thái.
  • Nộp hồ sơ (chọn CV): tạo Application + StatusHistory + thông báo HR.
  • Rút hồ sơ: chuyển WITHDRAWN, ghi lịch sử, không cho nộp lại.
  • Phân quyền theo công ty: HR công ty khác nhận 404.
  • Pipeline chấm điểm: hồ sơ WITHDRAWN bị loại khỏi corpus và xếp hạng.
"""

import json
import shutil
import tempfile
from datetime import timedelta

from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import IntegrityError, models
from django.db.models.deletion import ProtectedError
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from accounts.models import CandidateCV, Company, User
from applications.models import (
    Application,
    ApplicationStatusHistory,
    InterviewNote,
    InterviewSchedule,
)
from applications.services import request_interview_reschedule, rescore_job
from jobs.models import JobPost
from notifications.models import Notification
from notifications.services import NotificationType

# Văn bản JD/CV đủ dài (>= MIN_TEXT_LENGTH = 100 ký tự sau tiền xử lý).
JOB_TEXT = (
    "Chúng tôi tuyển dụng lập trình viên Python có kinh nghiệm xây dựng hệ thống "
    "web bằng Django, làm việc với cơ sở dữ liệu quan hệ và REST API. "
) * 2
CV_TEXT = (
    "Lập trình viên Python với ba năm kinh nghiệm phát triển ứng dụng web Django, "
    "thành thạo cơ sở dữ liệu PostgreSQL, thiết kế REST API và làm việc nhóm. "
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


class ApplicationTestBase(MediaRootMixin, TestCase):
    """Dữ liệu dùng chung: 2 HR (2 công ty), 2 ứng viên, 1 tin, CV và 1 hồ sơ."""

    def setUp(self):
        self.hr = self._make_user("hr1", User.Role.HR, "Trần Thị HR")
        self.company = Company.objects.create(owner=self.hr, name="Công ty A")
        self.other_hr = self._make_user("hr2", User.Role.HR, "Lê Văn HR")
        self.other_company = Company.objects.create(owner=self.other_hr, name="Công ty B")

        self.candidate = self._make_user("uv1", User.Role.CANDIDATE, "Nguyễn Văn UV")
        self.other_candidate = self._make_user("uv2", User.Role.CANDIDATE, "Phạm Thị UV")

        self.job = self._make_job(company=self.company, created_by=self.hr)
        self.cv = self._make_cv(self.candidate)
        self.other_cv = self._make_cv(self.other_candidate)
        self.application = self._make_application(self.candidate, self.cv)

    @staticmethod
    def _make_user(username, role, full_name):
        return User.objects.create_user(
            username=username,
            email=f"{username}@mail.com",
            password="MatKhauManh123",
            full_name=full_name,
            role=role,
        )

    def _make_job(self, company=None, created_by=None, **overrides):
        company = company or self.company
        created_by = created_by or company.owner
        defaults = {
            "company": company,
            "created_by": created_by,
            "title": "Lập trình viên Python",
            "location": "Hà Nội",
            "description": JOB_TEXT,
            "requirements": JOB_TEXT,
            "deadline": timezone.localdate() + timedelta(days=10),
            "status": JobPost.Status.OPEN,
        }
        defaults.update(overrides)
        return JobPost.objects.create(**defaults)

    def _make_cv(self, candidate, **overrides):
        defaults = {
            "candidate": candidate,
            "title": "CV chính",
            "file": SimpleUploadedFile(
                "cv.pdf", b"%PDF-1.4 noi dung", content_type="application/pdf"
            ),
            "original_name": "cv.pdf",
            "cv_text": CV_TEXT,
            "extraction_status": CandidateCV.ExtractionStatus.OK,
        }
        defaults.update(overrides)
        return CandidateCV.objects.create(**defaults)

    def _make_application(self, candidate=None, cv=None, job=None, **overrides):
        candidate = candidate or self.candidate
        if cv is None:
            cv = self.cv if candidate == self.candidate else self.other_cv
        job = job or self.job
        defaults = {
            "job_post": job,
            "candidate": candidate,
            "cv": cv,
            "current_status": Application.Status.APPLIED,
            "scoring_status": Application.ScoringStatus.PENDING,
        }
        defaults.update(overrides)
        return Application.objects.create(**defaults)

    def _make_schedule(self, application=None, **overrides):
        application = application or self.application
        defaults = {
            "application": application,
            "round_name": "Vòng 1",
            "scheduled_at": timezone.now() + timedelta(days=2),
            "duration_minutes": 60,
            "mode": InterviewSchedule.Mode.ONLINE,
            "location": "https://meet.example.com/abc",
            "status": InterviewSchedule.Status.PROPOSED,
            "created_by": self.hr,
        }
        defaults.update(overrides)
        return InterviewSchedule.objects.create(**defaults)


# ════════════════════════════════════════════════════════════════════════════
# Model
# ════════════════════════════════════════════════════════════════════════════

class ApplicationModelTests(ApplicationTestBase):
    def test_unique_job_and_candidate(self):
        """Một ứng viên chỉ nộp một hồ sơ cho mỗi tin."""
        with self.assertRaises(IntegrityError):
            self._make_application(self.candidate, self.cv, self.job)

    def test_status_choices_match_spec(self):
        self.assertEqual(
            [choice[0] for choice in Application.Status.choices],
            [
                "APPLIED",
                "REVIEWING",
                "INTERVIEW",
                "OFFERED",
                "HIRED",
                "REJECTED",
                "WITHDRAWN",
            ],
        )

    def test_scoring_status_choices_match_spec(self):
        self.assertEqual(
            [choice[0] for choice in Application.ScoringStatus.choices],
            [
                "PENDING",
                "SCORED",
                "EXTRACTION_FAILED",
                "INSUFFICIENT_TEXT",
                "SCORING_FAILED",
            ],
        )

    def test_score_cannot_be_set_when_not_scored(self):
        """full_clean chặn gán điểm khi hồ sơ chưa chấm thành công."""
        job = self._make_job()
        application = Application(
            job_post=job,
            candidate=self.other_candidate,
            cv=self.other_cv,
            scoring_status=Application.ScoringStatus.INSUFFICIENT_TEXT,
            similarity_score=0.0,
        )
        with self.assertRaises(ValidationError):
            application.full_clean()

    def test_database_rejects_score_when_not_scored(self):
        """Ràng buộc CHECK ở DB chặn điểm khi không phải SCORED."""
        with self.assertRaises(IntegrityError):
            self._make_application(
                candidate=self.other_candidate,
                cv=self.other_cv,
                scoring_status=Application.ScoringStatus.INSUFFICIENT_TEXT,
                similarity_score=0.0,
            )

    def test_candidate_on_delete_protect(self):
        with self.assertRaises(ProtectedError):
            self.candidate.delete()

    def test_initial_applied_history_must_be_by_candidate(self):
        """Bản ghi lịch sử nộp hồ sơ đầu tiên chỉ do chính ứng viên tạo."""
        history = ApplicationStatusHistory(
            application=self.application,
            from_status=None,
            to_status=Application.Status.APPLIED,
            changed_by=self.candidate,
        )
        history.full_clean()
        history.save()
        self.assertEqual(self.application.status_history.count(), 1)

        invalid = ApplicationStatusHistory(
            application=self.application,
            from_status=None,
            to_status=Application.Status.APPLIED,
            changed_by=self.hr,
        )
        with self.assertRaises(ValidationError):
            invalid.full_clean()

    def test_candidate_cannot_change_status_after_apply(self):
        """Ứng viên không được đổi trạng thái sang trạng thái khác ngoài WITHDRAWN."""
        history = ApplicationStatusHistory(
            application=self.application,
            from_status=Application.Status.APPLIED,
            to_status=Application.Status.REVIEWING,
            changed_by=self.candidate,
        )
        with self.assertRaises(ValidationError):
            history.full_clean()

    def test_candidate_can_withdraw_history(self):
        """Ứng viên được phép tạo bản ghi chuyển sang WITHDRAWN."""
        history = ApplicationStatusHistory(
            application=self.application,
            from_status=Application.Status.APPLIED,
            to_status=Application.Status.WITHDRAWN,
            changed_by=self.candidate,
        )
        history.full_clean()

    def test_interview_note_created_by_must_be_hr(self):
        note = InterviewNote(
            application=self.application,
            created_by=self.candidate,
            title="Vòng 1",
            content="Nhận xét",
        )
        with self.assertRaises(ValidationError):
            note.full_clean()

    def test_interview_note_created_by_hr(self):
        note = InterviewNote(
            application=self.application,
            created_by=self.hr,
            title="Vòng 1",
            content="Nhận xét",
        )
        note.full_clean()
        note.save()
        self.assertEqual(self.application.interview_notes.count(), 1)
        self.assertIs(
            InterviewNote._meta.get_field("created_by").remote_field.on_delete,
            models.PROTECT,
        )
        self.assertIs(
            Application._meta.get_field("candidate").remote_field.on_delete,
            models.PROTECT,
        )
        self.assertIs(
            Application._meta.get_field("job_post").remote_field.on_delete,
            models.CASCADE,
        )
        self.assertIs(
            ApplicationStatusHistory._meta.get_field("changed_by").remote_field.on_delete,
            models.PROTECT,
        )

    def test_public_notes_visible_to_candidate(self):
        """Ứng viên chỉ thấy ghi chú có is_visible_to_candidate=True."""
        InterviewNote.objects.create(
            application=self.application,
            created_by=self.hr,
            title="Phản hồi công khai",
            content="Phù hợp với vị trí",
            is_visible_to_candidate=True,
        )
        InterviewNote.objects.create(
            application=self.application,
            created_by=self.hr,
            title="Ghi chú nội bộ",
            content="Chỉ HR mới thấy",
            is_visible_to_candidate=False,
        )
        self.client.force_login(self.candidate)
        url = reverse("applications:application-detail", args=[self.application.pk])
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        public_notes = response.context["public_notes"]
        self.assertEqual(public_notes.count(), 1)
        self.assertEqual(public_notes.first().title, "Phản hồi công khai")


# ════════════════════════════════════════════════════════════════════════════
# Nộp hồ sơ
# ════════════════════════════════════════════════════════════════════════════

class ApplyFlowTests(ApplicationTestBase):
    def test_apply_creates_application_history_and_notifies_hr(self):
        self.client.force_login(self.other_candidate)
        url = reverse("applications:apply", args=[self.job.pk])
        response = self.client.post(url, {"cv": self.other_cv.pk})
        self.assertRedirects(response, reverse("applications:my-applications"))

        application = Application.objects.get(
            job_post=self.job, candidate=self.other_candidate
        )
        self.assertEqual(application.current_status, Application.Status.APPLIED)
        self.assertEqual(application.cv_id, self.other_cv.pk)

        history = application.status_history.first()
        self.assertIsNone(history.from_status)
        self.assertEqual(history.to_status, Application.Status.APPLIED)
        self.assertEqual(history.changed_by_id, self.other_candidate.pk)

        self.assertTrue(
            Notification.objects.filter(
                recipient=self.hr, title="Hồ sơ ứng tuyển mới"
            ).exists()
        )

    def test_apply_requires_cv_selection(self):
        self.client.force_login(self.other_candidate)
        url = reverse("applications:apply", args=[self.job.pk])
        response = self.client.post(url, {})
        self.assertEqual(response.status_code, 200)
        self.assertFalse(
            Application.objects.filter(
                job_post=self.job, candidate=self.other_candidate
            ).exists()
        )

    def test_cannot_apply_twice(self):
        self.client.force_login(self.candidate)
        url = reverse("applications:apply", args=[self.job.pk])
        response = self.client.post(url, {"cv": self.cv.pk})
        self.assertRedirects(response, reverse("applications:my-applications"))
        self.assertEqual(
            Application.objects.filter(
                job_post=self.job, candidate=self.candidate
            ).count(),
            1,
        )

    def test_cannot_reapply_after_withdraw(self):
        Application.objects.filter(pk=self.application.pk).update(
            current_status=Application.Status.WITHDRAWN
        )
        self.client.force_login(self.candidate)
        url = reverse("applications:apply", args=[self.job.pk])

        # GET bị chuyển hướng về chi tiết tin
        get_response = self.client.get(url)
        self.assertRedirects(get_response, reverse("jobs:job-detail", args=[self.job.pk]))

        # POST không tạo hồ sơ mới
        post_response = self.client.post(url, {"cv": self.cv.pk})
        self.assertRedirects(post_response, reverse("applications:my-applications"))
        self.assertEqual(
            Application.objects.filter(
                job_post=self.job, candidate=self.candidate
            ).count(),
            1,
        )


# ════════════════════════════════════════════════════════════════════════════
# Rút hồ sơ
# ════════════════════════════════════════════════════════════════════════════

class WithdrawFlowTests(ApplicationTestBase):
    def test_candidate_can_withdraw_applied_application(self):
        self.client.force_login(self.candidate)
        url = reverse("applications:withdraw", args=[self.application.pk])

        get_response = self.client.get(url)
        self.assertEqual(get_response.status_code, 200)
        self.assertTemplateUsed(get_response, "applications/withdraw_confirm.html")

        post_response = self.client.post(url)
        self.assertRedirects(post_response, reverse("applications:my-applications"))

        self.application.refresh_from_db()
        self.assertEqual(
            self.application.current_status, Application.Status.WITHDRAWN
        )

        history = self.application.status_history.first()
        self.assertEqual(history.from_status, Application.Status.APPLIED)
        self.assertEqual(history.to_status, Application.Status.WITHDRAWN)
        self.assertEqual(history.changed_by_id, self.candidate.pk)

        self.assertTrue(
            Notification.objects.filter(
                recipient=self.hr, title="Ứng viên rút hồ sơ"
            ).exists()
        )

    def test_cannot_withdraw_non_withdrawable_status(self):
        Application.objects.filter(pk=self.application.pk).update(
            current_status=Application.Status.INTERVIEW
        )
        self.client.force_login(self.candidate)
        url = reverse("applications:withdraw", args=[self.application.pk])
        response = self.client.post(url)
        self.assertRedirects(response, reverse("applications:my-applications"))
        self.application.refresh_from_db()
        self.assertEqual(
            self.application.current_status, Application.Status.INTERVIEW
        )

    def test_cannot_withdraw_other_candidate_application(self):
        self.client.force_login(self.other_candidate)
        url = reverse("applications:withdraw", args=[self.application.pk])
        self.assertEqual(self.client.get(url).status_code, 404)


# ════════════════════════════════════════════════════════════════════════════
# Phân quyền theo công ty
# ════════════════════════════════════════════════════════════════════════════

class CompanyScopingTests(ApplicationTestBase):
    def test_hr_of_own_company_can_view_detail(self):
        self.client.force_login(self.hr)
        url = reverse("applications:application-detail", args=[self.application.pk])
        self.assertEqual(self.client.get(url).status_code, 200)

    def test_hr_of_other_company_gets_404_on_detail(self):
        self.client.force_login(self.other_hr)
        url = reverse("applications:application-detail", args=[self.application.pk])
        self.assertEqual(self.client.get(url).status_code, 404)

    def test_hr_of_other_company_gets_404_on_kanban(self):
        self.client.force_login(self.other_hr)
        url = reverse("applications:kanban", args=[self.job.pk])
        self.assertEqual(self.client.get(url).status_code, 404)

    def test_hr_of_own_company_can_open_kanban(self):
        self.client.force_login(self.hr)
        url = reverse("applications:kanban", args=[self.job.pk])
        self.assertEqual(self.client.get(url).status_code, 200)

    def test_candidate_cannot_view_other_application(self):
        self.client.force_login(self.other_candidate)
        url = reverse("applications:application-detail", args=[self.application.pk])
        self.assertEqual(self.client.get(url).status_code, 404)

    def test_hr_of_other_company_cannot_download_cv(self):
        self.client.force_login(self.other_hr)
        url = reverse("applications:cv-download", args=[self.application.pk])
        self.assertEqual(self.client.get(url).status_code, 403)

    def test_owner_hr_can_download_cv(self):
        self.client.force_login(self.hr)
        url = reverse("applications:cv-download", args=[self.application.pk])
        self.assertEqual(self.client.get(url).status_code, 200)

    def test_anonymous_user_redirected_to_login(self):
        url = reverse("applications:application-detail", args=[self.application.pk])
        response = self.client.get(url)
        self.assertEqual(response.status_code, 302)
        self.assertIn(reverse("accounts:login"), response.url)


# ════════════════════════════════════════════════════════════════════════════
# Pipeline chấm điểm
# ════════════════════════════════════════════════════════════════════════════

class ScoringPipelineTests(ApplicationTestBase):
    def test_eligible_applications_are_scored_and_ranked(self):
        other_application = self._make_application(
            self.other_candidate, self.other_cv
        )
        rescore_job(self.job)

        self.application.refresh_from_db()
        other_application.refresh_from_db()
        for app in (self.application, other_application):
            self.assertEqual(app.scoring_status, Application.ScoringStatus.SCORED)
            self.assertIsNotNone(app.similarity_score)
            self.assertGreaterEqual(app.similarity_score, 0.0)
            self.assertLessEqual(app.similarity_score, 1.0)
        self.assertEqual(
            {self.application.ranking_position, other_application.ranking_position},
            {1, 2},
        )

    def test_withdrawn_application_excluded_from_scoring(self):
        other_application = self._make_application(
            self.other_candidate, self.other_cv
        )
        # Chấm lần đầu: cả hai hồ sơ đều được chấm
        rescore_job(self.job)
        other_application.refresh_from_db()
        self.assertEqual(
            other_application.scoring_status, Application.ScoringStatus.SCORED
        )

        # Ứng viên thứ hai rút hồ sơ rồi chấm lại
        Application.objects.filter(pk=other_application.pk).update(
            current_status=Application.Status.WITHDRAWN
        )
        rescore_job(self.job)

        # Hồ sơ còn lại vẫn được chấm và giữ vị trí số 1
        self.application.refresh_from_db()
        self.assertEqual(
            self.application.scoring_status, Application.ScoringStatus.SCORED
        )
        self.assertEqual(self.application.ranking_position, 1)

        # Hồ sơ đã rút bị gỡ khỏi xếp hạng: điểm và thứ hạng về NULL
        other_application.refresh_from_db()
        self.assertEqual(
            other_application.scoring_status, Application.ScoringStatus.PENDING
        )
        self.assertIsNone(other_application.similarity_score)
        self.assertIsNone(other_application.ranking_position)

    def test_short_jd_leaves_all_applications_pending(self):
        short_job = self._make_job(
            title="Dev",
            description="Ngắn",
            requirements="Ngắn",
        )
        self._make_application(self.other_candidate, self.other_cv, short_job)
        rescore_job(short_job)

        for app in Application.objects.filter(job_post=short_job):
            self.assertEqual(app.scoring_status, Application.ScoringStatus.PENDING)
            self.assertIsNone(app.similarity_score)
            self.assertIsNone(app.ranking_position)

    def test_backward_compatible_alias_scores_job(self):
        """`score_applications_for_job` (dùng bởi jobs/views.py) hoạt động đúng."""
        from applications.services import score_applications_for_job

        score_applications_for_job(self.job.pk)
        self.application.refresh_from_db()
        self.assertEqual(
            self.application.scoring_status, Application.ScoringStatus.SCORED
        )


# ════════════════════════════════════════════════════════════════════════════
# Lịch phỏng vấn (Task 16 — FR-C7, FR-H6)
# ════════════════════════════════════════════════════════════════════════════

class InterviewScheduleTests(ApplicationTestBase):
    def _post_schedule(self, application=None, **overrides):
        application = application or self.application
        scheduled_at = timezone.now() + timedelta(days=2)
        data = {
            "round_name": "Vòng 1 — Phỏng vấn kỹ thuật",
            "scheduled_at": scheduled_at.strftime("%Y-%m-%dT%H:%M"),
            "duration_minutes": 60,
            "mode": InterviewSchedule.Mode.ONLINE,
            "location": "https://meet.example.com/abc",
            "note": "",
        }
        data.update(overrides)
        url = reverse("applications:schedule-create", args=[application.pk])
        return self.client.post(url, data)

    # ── Tạo lịch ───────────────────────────────────────────────────────────
    def test_create_from_reviewing_moves_to_interview_and_notifies(self):
        Application.objects.filter(pk=self.application.pk).update(
            current_status=Application.Status.REVIEWING
        )
        self.client.force_login(self.hr)
        response = self._post_schedule()
        self.assertRedirects(
            response,
            reverse("applications:application-detail", args=[self.application.pk]),
        )

        self.application.refresh_from_db()
        self.assertEqual(self.application.current_status, Application.Status.INTERVIEW)

        schedule = self.application.schedules.get()
        self.assertEqual(schedule.status, InterviewSchedule.Status.PROPOSED)
        self.assertEqual(schedule.created_by_id, self.hr.pk)

        self.assertEqual(
            self.application.status_history.filter(
                from_status=Application.Status.REVIEWING,
                to_status=Application.Status.INTERVIEW,
            ).count(),
            1,
        )
        self.assertTrue(
            Notification.objects.filter(
                recipient=self.candidate,
                type=NotificationType.INTERVIEW_SCHEDULED,
            ).exists()
        )

    def test_cannot_create_schedule_in_past(self):
        Application.objects.filter(pk=self.application.pk).update(
            current_status=Application.Status.INTERVIEW
        )
        self.client.force_login(self.hr)
        past = (timezone.now() - timedelta(days=1)).strftime("%Y-%m-%dT%H:%M")
        response = self._post_schedule(scheduled_at=past)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(self.application.schedules.count(), 0)

    def test_cannot_create_second_active_schedule(self):
        Application.objects.filter(pk=self.application.pk).update(
            current_status=Application.Status.INTERVIEW
        )
        self._make_schedule(self.application, status=InterviewSchedule.Status.PROPOSED)
        self.client.force_login(self.hr)

        get_url = reverse("applications:schedule-create", args=[self.application.pk])
        self.assertRedirects(
            self.client.get(get_url),
            reverse("applications:application-detail", args=[self.application.pk]),
        )

        self._post_schedule()
        self.assertEqual(self.application.schedules.count(), 1)

    def test_create_requires_hr_of_owning_company(self):
        Application.objects.filter(pk=self.application.pk).update(
            current_status=Application.Status.INTERVIEW
        )
        self.client.force_login(self.other_hr)
        url = reverse("applications:schedule-create", args=[self.application.pk])
        self.assertEqual(self.client.get(url).status_code, 404)

    # ── Xác nhận ───────────────────────────────────────────────────────────
    def test_candidate_confirms_schedule(self):
        schedule = self._make_schedule(
            self.application, status=InterviewSchedule.Status.PROPOSED
        )
        self.client.force_login(self.candidate)
        url = reverse("interviews:confirm", args=[schedule.pk])
        response = self.client.post(url)
        self.assertRedirects(response, reverse("interviews:list"))

        schedule.refresh_from_db()
        self.assertEqual(schedule.status, InterviewSchedule.Status.CONFIRMED)
        self.assertTrue(
            Notification.objects.filter(
                recipient=self.hr, type=NotificationType.INTERVIEW_CONFIRMED
            ).exists()
        )

    # ── Đề nghị đổi lịch ───────────────────────────────────────────────────
    def test_reschedule_request_then_hr_accepts(self):
        schedule = self._make_schedule(
            self.application, status=InterviewSchedule.Status.PROPOSED
        )
        new_time = timezone.now() + timedelta(days=5)

        self.client.force_login(self.candidate)
        url = reverse("interviews:reschedule-request", args=[schedule.pk])
        response = self.client.post(
            url,
            {
                "requested_time": new_time.strftime("%Y-%m-%dT%H:%M"),
                "request_reason": "Trùng lịch công tác",
            },
        )
        self.assertRedirects(response, reverse("interviews:list"))

        schedule.refresh_from_db()
        self.assertEqual(schedule.status, InterviewSchedule.Status.RESCHEDULE_REQUESTED)
        self.assertEqual(schedule.reschedule_count, 1)
        self.assertIsNotNone(schedule.requested_time)

        self.client.force_login(self.hr)
        manage_url = reverse("applications:schedule-manage", args=[schedule.pk])
        response = self.client.post(manage_url, {"action": "accept"})
        self.assertRedirects(
            response,
            reverse("applications:application-detail", args=[self.application.pk]),
        )

        schedule.refresh_from_db()
        self.assertEqual(schedule.status, InterviewSchedule.Status.CONFIRMED)
        self.assertEqual(schedule.scheduled_at, schedule.requested_time)

    def test_reschedule_limit_blocks_third_request(self):
        schedule = self._make_schedule(
            self.application,
            status=InterviewSchedule.Status.CONFIRMED,
            reschedule_count=2,
        )
        self.client.force_login(self.candidate)
        url = reverse("interviews:reschedule-request", args=[schedule.pk])
        self.assertEqual(self.client.get(url).status_code, 200)

        new_time = timezone.now() + timedelta(days=5)
        self.client.post(
            url, {"requested_time": new_time.strftime("%Y-%m-%dT%H:%M")}
        )

        schedule.refresh_from_db()
        self.assertEqual(schedule.reschedule_count, 2)
        self.assertEqual(schedule.status, InterviewSchedule.Status.CONFIRMED)

        # Tầng service cũng phải chặn
        with self.assertRaises(ValidationError):
            request_interview_reschedule(schedule, self.candidate, new_time, "")

    def test_other_company_hr_cannot_manage_schedule(self):
        schedule = self._make_schedule(self.application)
        self.client.force_login(self.other_hr)
        url = reverse("applications:schedule-manage", args=[schedule.pk])
        self.assertEqual(self.client.get(url).status_code, 404)

    # ── Tự động hủy khi hồ sơ bị từ chối / rút ─────────────────────────────
    def test_rejected_application_cancels_active_schedule(self):
        Application.objects.filter(pk=self.application.pk).update(
            current_status=Application.Status.INTERVIEW
        )
        schedule = self._make_schedule(
            self.application, status=InterviewSchedule.Status.CONFIRMED
        )
        self.client.force_login(self.hr)
        url = reverse("applications:update-status")
        response = self.client.post(
            url,
            data=json.dumps(
                {
                    "application_id": self.application.pk,
                    "new_status": Application.Status.REJECTED,
                    "note": "Không phù hợp",
                }
            ),
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 200)

        schedule.refresh_from_db()
        self.assertEqual(schedule.status, InterviewSchedule.Status.CANCELLED)

    def test_withdraw_cancels_active_schedule(self):
        schedule = self._make_schedule(
            self.application, status=InterviewSchedule.Status.PROPOSED
        )
        self.client.force_login(self.candidate)
        url = reverse("applications:withdraw", args=[self.application.pk])
        response = self.client.post(url)
        self.assertRedirects(response, reverse("applications:my-applications"))

        schedule.refresh_from_db()
        self.assertEqual(schedule.status, InterviewSchedule.Status.CANCELLED)

    # ── Phân quyền & danh sách ứng viên ────────────────────────────────────
    def test_other_candidate_cannot_manage_schedule(self):
        schedule = self._make_schedule(self.application)
        self.client.force_login(self.other_candidate)
        confirm_url = reverse("interviews:confirm", args=[schedule.pk])
        self.assertEqual(self.client.post(confirm_url).status_code, 404)
        reschedule_url = reverse("interviews:reschedule-request", args=[schedule.pk])
        self.assertEqual(self.client.get(reschedule_url).status_code, 404)

    def test_candidate_schedule_list_shows_only_own(self):
        self._make_schedule(self.application)
        other_application = self._make_application(self.other_candidate, self.other_cv)
        self._make_schedule(other_application, created_by=self.other_hr)

        self.client.force_login(self.candidate)
        response = self.client.get(reverse("interviews:list"))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.context["schedules"]), 1)


# ════════════════════════════════════════════════════════════════════════════
# Admin chỉ đọc hồ sơ (SubTask 17.5)
# ════════════════════════════════════════════════════════════════════════════

class AdminApplicationReadOnlyTests(ApplicationTestBase):
    def setUp(self):
        super().setUp()
        self.admin = self._make_user("admapp", User.Role.ADMIN, "Admin App")

    def test_admin_can_view_read_only_list(self):
        self.client.force_login(self.admin)
        response = self.client.get(reverse("admin_applications:application-list"))
        self.assertEqual(response.status_code, 200)

    def test_hr_cannot_view_admin_list(self):
        self.client.force_login(self.hr)
        response = self.client.get(reverse("admin_applications:application-list"))
        self.assertEqual(response.status_code, 403)

    def test_admin_cannot_change_application_status(self):
        self.client.force_login(self.admin)
        url = reverse("applications:update-status")
        response = self.client.post(
            url,
            data=json.dumps(
                {
                    "application_id": self.application.pk,
                    "new_status": Application.Status.REVIEWING,
                }
            ),
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 403)
        self.application.refresh_from_db()
        self.assertEqual(self.application.current_status, Application.Status.APPLIED)


# ════════════════════════════════════════════════════════════════════════════
# Chuyển trạng thái hồ sơ (VALID_TRANSITIONS)
# ════════════════════════════════════════════════════════════════════════════

class StatusTransitionTests(ApplicationTestBase):
    """Kiểm tra nghiệp vụ chuyển trạng thái, đặc biệt là OFFERED → HIRED."""

    def _update_status(self, new_status, note=""):
        return self.client.post(
            reverse("applications:update-status"),
            data=json.dumps(
                {
                    "application_id": self.application.pk,
                    "new_status": new_status,
                    "note": note,
                }
            ),
            content_type="application/json",
        )

    def _set_status(self, status):
        Application.objects.filter(pk=self.application.pk).update(current_status=status)

    def test_hr_can_move_offered_to_hired(self):
        """OFFERED → HIRED: ứng viên đồng ý nhận việc."""
        self._set_status(Application.Status.OFFERED)
        self.client.force_login(self.hr)
        response = self._update_status(Application.Status.HIRED)
        self.assertEqual(response.status_code, 200)

        self.application.refresh_from_db()
        self.assertEqual(self.application.current_status, Application.Status.HIRED)
        self.assertTrue(
            ApplicationStatusHistory.objects.filter(
                application=self.application,
                from_status=Application.Status.OFFERED,
                to_status=Application.Status.HIRED,
            ).exists()
        )

    def test_hr_can_move_offered_to_rejected(self):
        """OFFERED → REJECTED: ứng viên từ chối Offer."""
        self._set_status(Application.Status.OFFERED)
        self.client.force_login(self.hr)
        response = self._update_status(Application.Status.REJECTED)
        self.assertEqual(response.status_code, 200)

        self.application.refresh_from_db()
        self.assertEqual(self.application.current_status, Application.Status.REJECTED)

    def test_hired_is_terminal(self):
        """HIRED là trạng thái kết thúc — không thể chuyển sang trạng thái khác."""
        self._set_status(Application.Status.HIRED)
        self.client.force_login(self.hr)
        response = self._update_status(Application.Status.REVIEWING)
        self.assertEqual(response.status_code, 400)

        self.application.refresh_from_db()
        self.assertEqual(self.application.current_status, Application.Status.HIRED)
