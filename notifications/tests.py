"""
notifications/tests.py

Kiểm thử app Thông báo và Nhật ký thao tác (Task 17):
  • Service `notify` / `audit` (SubTask 17.1).
  • Trang thông báo: chỉ xem/đánh dấu đã đọc thông báo của mình (SubTask 17.2).
  • Trang "Nhật ký thao tác": chỉ Admin truy cập, lọc theo hành động (SubTask 17.3).
"""

from datetime import timedelta

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from accounts.models import Company, User
from jobs.models import JobPost
from notifications.models import AuditLog, Notification
from notifications.services import AuditAction, NotificationType, audit, notify


def _make_user(username, role, full_name):
    return User.objects.create_user(
        username=username,
        email=f"{username}@mail.com",
        password="MatKhauManh123",
        full_name=full_name,
        role=role,
    )


class NotifyServiceTests(TestCase):
    def setUp(self):
        self.hr = _make_user("hrnoti", User.Role.HR, "HR Noti")

    def test_notify_creates_unread_notification(self):
        notification = notify(
            self.hr,
            NotificationType.NEW_APPLICATION,
            "Hồ sơ ứng tuyển mới",
            "Có ứng viên vừa nộp hồ sơ.",
            "/applications/1/",
        )
        self.assertFalse(notification.is_read)
        self.assertEqual(notification.recipient, self.hr)
        self.assertEqual(notification.type, NotificationType.NEW_APPLICATION)
        self.assertEqual(notification.link_url, "/applications/1/")

    def test_notify_requires_recipient(self):
        with self.assertRaises(ValueError):
            notify(None, NotificationType.STATUS_CHANGED, "T", "M")

    def test_audit_derives_target_fields_from_target(self):
        log = audit(self.hr, AuditAction.JOB_PUBLISHED, detail="DRAFT → OPEN")
        self.assertEqual(log.actor, self.hr)
        self.assertEqual(log.actor_role, User.Role.HR)
        self.assertEqual(log.action, AuditAction.JOB_PUBLISHED)

        # target thật (có pk) → tự suy ra target_type/target_id.
        company = Company.objects.create(owner=self.hr, name="Cong ty Noti")
        job = JobPost.objects.create(
            company=company,
            created_by=self.hr,
            title="Dev",
            location="Ha Noi",
            description="Mo ta",
            requirements="Yeu cau",
            deadline=timezone.localdate() + timedelta(days=5),
            status=JobPost.Status.DRAFT,
        )
        log2 = audit(self.hr, AuditAction.JOB_PUBLISHED, target=job)
        self.assertEqual(log2.target_type, "JobPost")
        self.assertEqual(log2.target_id, str(job.pk))


class NotificationViewTests(TestCase):
    def setUp(self):
        self.candidate = _make_user("uvnoti", User.Role.CANDIDATE, "UV Noti")
        self.other_candidate = _make_user("uvnoti2", User.Role.CANDIDATE, "UV Khac")
        self.mine = notify(
            self.candidate,
            NotificationType.STATUS_CHANGED,
            "Trạng thái thay đổi",
            "Hồ sơ của bạn đã đổi trạng thái.",
        )
        self.theirs = notify(
            self.other_candidate,
            NotificationType.STATUS_CHANGED,
            "Thông báo của người khác",
            "Không được thấy.",
        )

    def test_list_requires_login(self):
        response = self.client.get(reverse("notifications:list"))
        self.assertEqual(response.status_code, 302)
        self.assertIn(reverse("accounts:login"), response.url)

    def test_list_only_shows_own_notifications(self):
        self.client.force_login(self.candidate)
        response = self.client.get(reverse("notifications:list"))
        self.assertEqual(response.status_code, 200)
        notifications = list(response.context["notifications"])
        self.assertEqual(notifications, [self.mine])

    def test_open_marks_read(self):
        self.client.force_login(self.candidate)
        response = self.client.get(
            reverse("notifications:open", args=[self.mine.pk])
        )
        self.assertRedirects(response, reverse("notifications:list"))
        self.mine.refresh_from_db()
        self.assertTrue(self.mine.is_read)

    def test_open_follows_link_url(self):
        mine = notify(
            self.candidate,
            NotificationType.STATUS_CHANGED,
            "Có liên kết",
            "Bấm để mở.",
            "/viec-lam/1/",
        )
        self.client.force_login(self.candidate)
        response = self.client.get(reverse("notifications:open", args=[mine.pk]))
        self.assertRedirects(response, "/viec-lam/1/", fetch_redirect_response=False)

    def test_cannot_open_other_user_notification(self):
        self.client.force_login(self.candidate)
        response = self.client.get(
            reverse("notifications:open", args=[self.theirs.pk])
        )
        self.assertEqual(response.status_code, 404)

    def test_mark_all_read_only_affects_own(self):
        self.client.force_login(self.candidate)
        response = self.client.post(reverse("notifications:mark-all-read"))
        self.assertRedirects(response, reverse("notifications:list"))
        self.mine.refresh_from_db()
        self.theirs.refresh_from_db()
        self.assertTrue(self.mine.is_read)
        self.assertFalse(self.theirs.is_read)


class AuditLogViewTests(TestCase):
    def setUp(self):
        self.admin = _make_user("admaudit", User.Role.ADMIN, "Admin Audit")
        self.hr = _make_user("hraudit", User.Role.HR, "HR Audit")
        self.candidate = _make_user("uvaudit", User.Role.CANDIDATE, "UV Audit")
        audit(self.hr, AuditAction.JOB_PUBLISHED, detail="DRAFT → OPEN")
        audit(self.admin, AuditAction.USER_LOCKED, detail="khoa tai khoan")

    def test_admin_can_view_audit_log(self):
        self.client.force_login(self.admin)
        response = self.client.get(reverse("audit:audit-log-list"))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.context["logs"]), 2)

    def test_hr_and_candidate_forbidden(self):
        for user in (self.hr, self.candidate):
            self.client.force_login(user)
            response = self.client.get(reverse("audit:audit-log-list"))
            self.assertEqual(response.status_code, 403)
            self.client.logout()

    def test_filter_by_action(self):
        self.client.force_login(self.admin)
        response = self.client.get(
            reverse("audit:audit-log-list"),
            {"action": AuditAction.USER_LOCKED},
        )
        self.assertEqual(response.status_code, 200)
        logs = list(response.context["logs"])
        self.assertEqual(len(logs), 1)
        self.assertEqual(logs[0].action, AuditAction.USER_LOCKED)
