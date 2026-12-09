import shutil
import tempfile

from django.contrib.auth.hashers import check_password, identify_hasher
from django.contrib.messages import get_messages
from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import IntegrityError
from django.test import TestCase, override_settings
from django.urls import reverse

from accounts.forms import DjangoAdminUserCreationForm
from accounts.models import CandidateCV, Company, User, normalize_user_email
from accounts.services import MAX_CV_PER_CANDIDATE, create_candidate_cv


class UserModelTests(TestCase):
    def test_create_user_hashes_password_with_django(self):
        user = User.objects.create_user(
            username="ungvien1",
            email="UngVien@Mail.com",
            password="MatKhauManh123",
            full_name="Nguyen Van A",
        )
        self.assertNotEqual(user.password, "MatKhauManh123")
        identify_hasher(user.password)
        self.assertTrue(check_password("MatKhauManh123", user.password))
        self.assertEqual(user.role, User.Role.CANDIDATE)

    def test_email_is_normalized_before_save(self):
        self.assertEqual(normalize_user_email("  A@Mail.COM "), "a@mail.com")
        user = User.objects.create_user(
            username="ungvien2",
            email="  A@Mail.COM ",
            password="MatKhauManh123",
            full_name="Nguyen Van B",
        )
        self.assertEqual(user.email, "a@mail.com")

    def test_duplicate_email_after_normalization_is_rejected(self):
        User.objects.create_user(
            username="ungvien3",
            email="a@mail.com",
            password="MatKhauManh123",
            full_name="Nguyen Van C",
        )
        with self.assertRaises(IntegrityError):
            User.objects.create_user(
                username="ungvien4",
                email="A@Mail.com",
                password="MatKhauManh123",
                full_name="Nguyen Van D",
            )

    def test_email_is_required(self):
        with self.assertRaises(ValueError):
            User.objects.create_user(
                username="ungvien5",
                email="",
                password="MatKhauManh123",
                full_name="Nguyen Van E",
            )


class AuthenticationFlowTests(TestCase):
    def test_register_creates_candidate_then_redirects_to_login(self):
        response = self.client.post(
            reverse("accounts:register"),
            {
                "username": "ungvienmoi",
                "email": "  New.User@Mail.COM ",
                "full_name": "Ung Vien Moi",
                "password": "MatKhauManh123",
                "confirm_password": "MatKhauManh123",
                "role": User.Role.ADMIN,
            },
        )
        self.assertRedirects(response, reverse("accounts:login"))
        self.assertNotIn("_auth_user_id", self.client.session)
        self.assertTrue(
            any("Đăng ký thành công" in str(message) for message in get_messages(response.wsgi_request))
        )
        user = User.objects.get(username="ungvienmoi")
        self.assertEqual(user.role, User.Role.CANDIDATE)
        self.assertEqual(user.email, "new.user@mail.com")
        self.assertTrue(user.is_active)
        self.assertTrue(check_password("MatKhauManh123", user.password))

    def test_register_creates_hr_then_redirects_to_login(self):
        response = self.client.post(
            reverse("accounts:register-hr"),
            {
                "username": "hrmoi",
                "email": "  HR.New@Mail.COM ",
                "full_name": "HR Moi",
                "password": "MatKhauManh123",
                "confirm_password": "MatKhauManh123",
                "company_name": "Cong ty HR Moi",
            },
        )
        self.assertRedirects(response, reverse("accounts:login"))
        self.assertNotIn("_auth_user_id", self.client.session)
        user = User.objects.get(username="hrmoi")
        self.assertEqual(user.role, User.Role.HR)
        self.assertEqual(user.email, "hr.new@mail.com")
        self.assertTrue(user.is_active)
        self.assertTrue(check_password("MatKhauManh123", user.password))
        self.assertEqual(user.company.name, "Cong ty HR Moi")

    def test_login_redirects_by_role(self):
        User.objects.create_user(
            username="admin1",
            email="admin1@mail.com",
            password="MatKhauManh123",
            full_name="Admin Mot",
            role=User.Role.ADMIN,
        )
        hr_login = User.objects.create_user(
            username="hrlogin",
            email="hrlogin@mail.com",
            password="MatKhauManh123",
            full_name="HR Login",
            role=User.Role.HR,
        )
        Company.objects.create(owner=hr_login, name="Cong ty HR Login")
        User.objects.create_user(
            username="uvlogin",
            email="uvlogin@mail.com",
            password="MatKhauManh123",
            full_name="UV Login",
            role=User.Role.CANDIDATE,
        )

        admin_response = self.client.post(
            reverse("accounts:login"),
            {"username": "admin1", "password": "MatKhauManh123"},
        )
        self.assertRedirects(admin_response, reverse("dashboard:index"))
        self.client.logout()

        hr_response = self.client.post(
            reverse("accounts:login"),
            {"username": "hrlogin", "password": "MatKhauManh123"},
        )
        self.assertRedirects(hr_response, reverse("dashboard:index"))
        self.client.logout()

        candidate_response = self.client.post(
            reverse("accounts:login"),
            {"username": "uvlogin", "password": "MatKhauManh123"},
        )
        self.assertRedirects(candidate_response, reverse("jobs:home"))

    def test_inactive_user_cannot_login(self):
        User.objects.create_user(
            username="khoa1",
            email="khoa1@mail.com",
            password="MatKhauManh123",
            full_name="Tai Khoan Khoa",
            role=User.Role.CANDIDATE,
            is_active=False,
        )
        response = self.client.post(
            reverse("accounts:login"),
            {"username": "khoa1", "password": "MatKhauManh123"},
        )
        self.assertEqual(response.status_code, 200)
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_role_mixins_block_wrong_role(self):
        User.objects.create_user(
            username="uvblock",
            email="uvblock@mail.com",
            password="MatKhauManh123",
            full_name="UV Block",
            role=User.Role.CANDIDATE,
        )
        hr_block = User.objects.create_user(
            username="hrblock",
            email="hrblock@mail.com",
            password="MatKhauManh123",
            full_name="HR Block",
            role=User.Role.HR,
        )
        Company.objects.create(owner=hr_block, name="Cong ty HR Block")
        self.client.login(username="uvblock", password="MatKhauManh123")
        self.assertEqual(self.client.get(reverse("accounts:user-list")).status_code, 403)
        self.assertEqual(self.client.get(reverse("dashboard:index")).status_code, 403)
        self.client.logout()
        self.client.login(username="hrblock", password="MatKhauManh123")
        self.assertEqual(self.client.get(reverse("accounts:user-list")).status_code, 403)
        self.assertEqual(self.client.get(reverse("dashboard:index")).status_code, 200)

    def test_admin_can_view_user_detail(self):
        admin = User.objects.create_user(
            username="admin2",
            email="admin2@mail.com",
            password="MatKhauManh123",
            full_name="Admin Hai",
            role=User.Role.ADMIN,
        )
        target = User.objects.create_user(
            username="candidate_view",
            email="view@mail.com",
            password="MatKhauManh123",
            full_name="Candidate View",
            role=User.Role.CANDIDATE,
        )
        self.client.login(username="admin2", password="MatKhauManh123")
        response = self.client.get(reverse("accounts:user-detail", args=[target.pk]))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Candidate View")

    def test_django_admin_creation_form_requires_role_and_unique_email(self):
        User.objects.create_user(
            username="coemail",
            email="trung@mail.com",
            password="MatKhauManh123",
            full_name="Co Email",
            role=User.Role.CANDIDATE,
        )
        form = DjangoAdminUserCreationForm(
            data={
                "username": "adminform",
                "email": "  Trung@Mail.com ",
                "full_name": "Admin Form",
                "role": User.Role.ADMIN,
                "password1": "MatKhauManh123",
                "password2": "MatKhauManh123",
            }
        )
        self.assertFalse(form.is_valid())
        self.assertIn("email", form.errors)

    def test_logout_requires_post_and_clears_session(self):
        User.objects.create_user(
            username="uvout",
            email="uvout@mail.com",
            password="MatKhauManh123",
            full_name="UV Out",
            role=User.Role.CANDIDATE,
        )
        self.client.login(username="uvout", password="MatKhauManh123")
        self.assertEqual(self.client.get(reverse("accounts:logout")).status_code, 405)
        response = self.client.post(reverse("accounts:logout"))
        self.assertRedirects(response, reverse("accounts:login"))
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_admin_can_lock_and_unlock_account(self):
        admin = User.objects.create_user(
            username="adminlock",
            email="adminlock@mail.com",
            password="MatKhauManh123",
            full_name="Admin Lock",
            role=User.Role.ADMIN,
        )
        target = User.objects.create_user(
            username="hrkhoa",
            email="hrkhoa@mail.com",
            password="MatKhauManh123",
            full_name="HR Khoa",
            role=User.Role.HR,
        )
        self.client.login(username="adminlock", password="MatKhauManh123")
        
        # Test khóa tài khoản
        response = self.client.post(reverse("accounts:user-toggle-active", args=[target.pk]))
        self.assertRedirects(response, reverse("accounts:user-list"))
        target.refresh_from_db()
        self.assertFalse(target.is_active)

        # Test mở khóa lại tài khoản
        response2 = self.client.post(reverse("accounts:user-toggle-active", args=[target.pk]))
        self.assertRedirects(response2, reverse("accounts:user-list"))
        target.refresh_from_db()
        self.assertTrue(target.is_active)

        # Test Admin không thể tự khóa chính mình
        self.client.post(reverse("accounts:user-toggle-active", args=[admin.pk]))
        admin.refresh_from_db()
        self.assertTrue(admin.is_active)


# ════════════════════════════════════════════════════════════════════════════
# Tài khoản của tôi, quản lý CV và bảo vệ Admin cuối cùng (Task 12, 17.4)
# ════════════════════════════════════════════════════════════════════════════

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


def _pdf_upload(name="cv.pdf"):
    """Tệp PDF tối thiểu đủ magic bytes để vượt qua `validate_cv_upload`."""
    return SimpleUploadedFile(
        name,
        b"%PDF-1.4\n1 0 obj\n<<>>\nendobj\ntrailer\n<<>>\n%%EOF\n",
        content_type="application/pdf",
    )


class AccountSelfServiceTests(TestCase):
    """Tài khoản của tôi: sửa hồ sơ, chống trùng email, đổi mật khẩu."""

    def setUp(self):
        self.user = User.objects.create_user(
            username="acct1",
            email="acct1@mail.com",
            password="MatKhauManh123",
            full_name="Acct Mot",
            role=User.Role.CANDIDATE,
        )
        User.objects.create_user(
            username="acct2",
            email="taken@mail.com",
            password="MatKhauManh123",
            full_name="Acct Hai",
            role=User.Role.CANDIDATE,
        )
        self.client.force_login(self.user)

    def test_update_normalizes_email(self):
        response = self.client.post(
            reverse("account:index"),
            {
                "full_name": "Acct Mot",
                "phone": "0912345678",
                "email": "  New.Mail@Mail.COM ",
            },
        )
        self.assertRedirects(response, reverse("account:index"))
        self.user.refresh_from_db()
        self.assertEqual(self.user.email, "new.mail@mail.com")

    def test_update_rejects_duplicate_email(self):
        response = self.client.post(
            reverse("account:index"),
            {"full_name": "Acct Mot", "phone": "", "email": "Taken@Mail.com"},
        )
        self.assertEqual(response.status_code, 200)
        self.assertIn("email", response.context["form"].errors)
        self.user.refresh_from_db()
        self.assertEqual(self.user.email, "acct1@mail.com")

    def test_password_change_updates_password(self):
        response = self.client.post(
            reverse("account:password-change"),
            {
                "old_password": "MatKhauManh123",
                "new_password1": "MatKhauMoi123",
                "new_password2": "MatKhauMoi123",
            },
        )
        self.assertRedirects(response, reverse("account:index"))
        self.user.refresh_from_db()
        self.assertTrue(check_password("MatKhauMoi123", self.user.password))


class CandidateCVTests(MediaRootMixin, TestCase):
    """Giới hạn 5 CV, CV đầu tiên mặc định, tải lên và phân quyền tải xuống."""

    def setUp(self):
        self.candidate = User.objects.create_user(
            username="cvcand",
            email="cvcand@mail.com",
            password="MatKhauManh123",
            full_name="UV CV",
            role=User.Role.CANDIDATE,
        )

    def _fill_to_limit(self):
        for index in range(MAX_CV_PER_CANDIDATE):
            create_candidate_cv(
                self.candidate,
                f"CV {index}",
                _pdf_upload(f"cv{index}.pdf"),
            )

    def test_first_cv_is_default(self):
        cv = create_candidate_cv(self.candidate, "CV A", _pdf_upload("a.pdf"))
        self.assertTrue(cv.is_default)

    def test_service_blocks_sixth_cv(self):
        self._fill_to_limit()
        self.assertEqual(
            CandidateCV.objects.filter(candidate=self.candidate).count(),
            MAX_CV_PER_CANDIDATE,
        )
        with self.assertRaises(ValidationError):
            create_candidate_cv(self.candidate, "CV 6", _pdf_upload("cv6.pdf"))

    def test_upload_view_redirects_when_at_limit(self):
        self._fill_to_limit()
        self.client.force_login(self.candidate)
        response = self.client.get(reverse("candidate:cv-upload"))
        self.assertRedirects(response, reverse("candidate:cv-list"))

    def test_upload_view_creates_cv(self):
        self.client.force_login(self.candidate)
        response = self.client.post(
            reverse("candidate:cv-upload"),
            {"title": "CV cua toi", "file": _pdf_upload("mine.pdf")},
        )
        self.assertRedirects(response, reverse("candidate:cv-list"))
        self.assertEqual(
            CandidateCV.objects.filter(candidate=self.candidate).count(), 1
        )

    def test_cannot_download_other_candidate_cv(self):
        cv = create_candidate_cv(self.candidate, "CV A", _pdf_upload("a.pdf"))
        other = User.objects.create_user(
            username="cvcand2",
            email="cvcand2@mail.com",
            password="MatKhauManh123",
            full_name="UV CV 2",
            role=User.Role.CANDIDATE,
        )
        self.client.force_login(other)
        response = self.client.get(reverse("candidate:cv-download", args=[cv.pk]))
        self.assertEqual(response.status_code, 403)


class LastAdminProtectionTests(TestCase):
    """Chặn khóa/hạ quyền quản trị viên đang hoạt động cuối cùng (SubTask 17.4)."""

    @staticmethod
    def _make_admin(username):
        return User.objects.create_user(
            username=username,
            email=f"{username}@mail.com",
            password="MatKhauManh123",
            full_name=username,
            role=User.Role.ADMIN,
        )

    def _update_payload(self, user, **overrides):
        data = {
            "username": user.username,
            "email": user.email,
            "full_name": user.full_name,
            "role": User.Role.ADMIN,
            "phone": "",
            "is_active": "on",
        }
        data.update(overrides)
        return data

    def test_cannot_deactivate_last_active_admin(self):
        admin = self._make_admin("solo_admin")
        self.client.force_login(admin)
        # Bỏ tick "hoạt động" → cố tự khóa mình khi chỉ còn 1 Admin.
        response = self.client.post(
            reverse("accounts:user-update", args=[admin.pk]),
            self._update_payload(admin, is_active=""),
        )
        self.assertEqual(response.status_code, 200)
        admin.refresh_from_db()
        self.assertTrue(admin.is_active)

    def test_cannot_demote_last_active_admin(self):
        admin = self._make_admin("solo_admin2")
        self.client.force_login(admin)
        response = self.client.post(
            reverse("accounts:user-update", args=[admin.pk]),
            self._update_payload(admin, role=User.Role.HR),
        )
        self.assertEqual(response.status_code, 200)
        admin.refresh_from_db()
        self.assertEqual(admin.role, User.Role.ADMIN)

    def test_can_deactivate_admin_when_another_exists(self):
        admin = self._make_admin("admin_a")
        self._make_admin("admin_b")
        self.client.force_login(admin)
        response = self.client.post(
            reverse("accounts:user-update", args=[admin.pk]),
            self._update_payload(admin, is_active=""),
        )
        # Không theo redirect: người thực hiện vừa tự khóa nên phiên mất hiệu lực.
        self.assertRedirects(
            response,
            reverse("accounts:user-list"),
            fetch_redirect_response=False,
        )
        admin.refresh_from_db()
        self.assertFalse(admin.is_active)
