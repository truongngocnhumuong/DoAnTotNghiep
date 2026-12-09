from django import forms
from django.contrib.auth.forms import AuthenticationForm, UserChangeForm, UserCreationForm
from django.contrib.auth.password_validation import validate_password
from django.db import transaction
from django.db.models import Q

from accounts.models import (
    CandidateProfile,
    Company,
    User,
    normalize_user_email,
)
from accounts.services import validate_cv_upload
from accounts.utils import validate_unique_normalized_email
from jobs.models import JobCategory


def bootstrap_widget(widget):
    if isinstance(widget, forms.Select):
        widget.attrs.setdefault("class", "form-select")
    elif isinstance(widget, forms.CheckboxInput):
        widget.attrs.setdefault("class", "form-check-input")
    else:
        widget.attrs.setdefault("class", "form-control")
    return widget


def _apply_bootstrap(form):
    for field in form.fields.values():
        bootstrap_widget(field.widget)


# ════════════════════════════════════════════════════════════════════════════
# Đăng ký (SubTask 12.1)
# ════════════════════════════════════════════════════════════════════════════

class CandidateRegistrationForm(forms.Form):
    """Đăng ký Ứng viên — tạo User(CANDIDATE) + CandidateProfile."""

    username = forms.CharField(
        label="Tên đăng nhập",
        max_length=150,
        validators=User._meta.get_field("username").validators,
    )
    email = forms.EmailField(label="Email", max_length=254)
    full_name = forms.CharField(label="Họ và tên", max_length=150)
    password = forms.CharField(label="Mật khẩu", widget=forms.PasswordInput)
    confirm_password = forms.CharField(label="Xác nhận mật khẩu", widget=forms.PasswordInput)

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        _apply_bootstrap(self)

    def clean_username(self):
        username = self.cleaned_data["username"].strip()
        if User.objects.filter(username=username).exists():
            raise forms.ValidationError("Tên đăng nhập này đã được sử dụng.")
        return username

    def clean_email(self):
        return validate_unique_normalized_email(self.cleaned_data.get("email"))

    def clean_full_name(self):
        full_name = self.cleaned_data["full_name"].strip()
        if not full_name:
            raise forms.ValidationError("Họ tên là bắt buộc.")
        return full_name

    def clean(self):
        cleaned_data = super().clean()
        password = cleaned_data.get("password")
        confirm_password = cleaned_data.get("confirm_password")
        if password and confirm_password and password != confirm_password:
            self.add_error("confirm_password", "Mật khẩu xác nhận không khớp.")
        if password:
            user = User(
                username=cleaned_data.get("username") or "",
                email=cleaned_data.get("email") or "",
                full_name=cleaned_data.get("full_name") or "",
            )
            try:
                validate_password(password, user=user)
            except forms.ValidationError as exc:
                self.add_error("password", exc)
        return cleaned_data

    def save(self):
        with transaction.atomic():
            user = User.objects.create_user(
                username=self.cleaned_data["username"],
                email=self.cleaned_data["email"],
                password=self.cleaned_data["password"],
                full_name=self.cleaned_data["full_name"],
                role=User.Role.CANDIDATE,
                is_active=True,
            )
            CandidateProfile.objects.get_or_create(user=user)
        return user


class HRRegistrationForm(forms.Form):
    """Đăng ký Nhà tuyển dụng — tạo User(HR) + Company trong một giao dịch."""

    username = forms.CharField(
        label="Tên đăng nhập",
        max_length=150,
        validators=User._meta.get_field("username").validators,
    )
    email = forms.EmailField(label="Email", max_length=254)
    full_name = forms.CharField(label="Họ và tên người phụ trách", max_length=150)
    password = forms.CharField(label="Mật khẩu", widget=forms.PasswordInput)
    confirm_password = forms.CharField(label="Xác nhận mật khẩu", widget=forms.PasswordInput)

    company_name = forms.CharField(label="Tên công ty", max_length=200)
    tax_code = forms.CharField(
        label="Mã số thuế",
        max_length=20,
        required=False,
        validators=Company._meta.get_field("tax_code").validators,
    )
    address = forms.CharField(label="Địa chỉ", max_length=255, required=False)
    city = forms.CharField(label="Thành phố", max_length=100, required=False)

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        _apply_bootstrap(self)

    def clean_username(self):
        username = self.cleaned_data["username"].strip()
        if User.objects.filter(username=username).exists():
            raise forms.ValidationError("Tên đăng nhập này đã được sử dụng.")
        return username

    def clean_email(self):
        return validate_unique_normalized_email(self.cleaned_data.get("email"))

    def clean_company_name(self):
        name = self.cleaned_data["company_name"].strip()
        if not name:
            raise forms.ValidationError("Tên công ty là bắt buộc.")
        return name

    def clean(self):
        cleaned_data = super().clean()
        password = cleaned_data.get("password")
        confirm_password = cleaned_data.get("confirm_password")
        if password and confirm_password and password != confirm_password:
            self.add_error("confirm_password", "Mật khẩu xác nhận không khớp.")
        if password:
            user = User(
                username=cleaned_data.get("username") or "",
                email=cleaned_data.get("email") or "",
                full_name=cleaned_data.get("full_name") or "",
            )
            try:
                validate_password(password, user=user)
            except forms.ValidationError as exc:
                self.add_error("password", exc)
        return cleaned_data

    def save(self):
        with transaction.atomic():
            user = User.objects.create_user(
                username=self.cleaned_data["username"],
                email=self.cleaned_data["email"],
                password=self.cleaned_data["password"],
                full_name=self.cleaned_data["full_name"],
                role=User.Role.HR,
                is_active=True,
            )
            Company.objects.create(
                owner=user,
                name=self.cleaned_data["company_name"],
                tax_code=self.cleaned_data.get("tax_code") or "",
                address=self.cleaned_data.get("address") or "",
                city=self.cleaned_data.get("city") or "",
            )
        return user


class RoleBasedAuthenticationForm(AuthenticationForm):
    error_messages = {
        "invalid_login": "Tên đăng nhập hoặc mật khẩu không đúng.",
        "inactive": "Tài khoản đã bị khóa. Vui lòng liên hệ quản trị viên.",
    }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["username"].label = "Tên đăng nhập"
        self.fields["password"].label = "Mật khẩu"
        _apply_bootstrap(self)


# ════════════════════════════════════════════════════════════════════════════
# Tài khoản của tôi (SubTask 12.2)
# ════════════════════════════════════════════════════════════════════════════

class AccountUpdateForm(forms.ModelForm):
    """Sửa họ tên, số điện thoại, email của chính người dùng."""

    class Meta:
        model = User
        fields = ("full_name", "phone", "email")
        labels = {
            "full_name": "Họ và tên",
            "phone": "Số điện thoại",
            "email": "Email",
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["full_name"].required = True
        _apply_bootstrap(self)

    def clean_email(self):
        return validate_unique_normalized_email(
            self.cleaned_data.get("email"), instance=self.instance
        )

    def clean_full_name(self):
        full_name = self.cleaned_data["full_name"].strip()
        if not full_name:
            raise forms.ValidationError("Họ tên là bắt buộc.")
        return full_name


# ════════════════════════════════════════════════════════════════════════════
# Hồ sơ cá nhân Ứng viên (SubTask 12.3)
# ════════════════════════════════════════════════════════════════════════════

class CandidateProfileForm(forms.ModelForm):
    class Meta:
        model = CandidateProfile
        fields = (
            "desired_position",
            "education",
            "experience",
            "experience_years",
            "expected_salary",
            "living_area",
            "skills",
            "preferred_work_mode",
            "preferred_category",
            "preferred_location",
        )
        labels = {
            "desired_position": "Vị trí mong muốn",
            "education": "Học vấn",
            "experience": "Kinh nghiệm làm việc",
            "experience_years": "Số năm kinh nghiệm",
            "expected_salary": "Mức lương mong muốn",
            "living_area": "Khu vực sinh sống",
            "skills": "Kỹ năng chuyên môn (phân tách bằng dấu phẩy)",
            "preferred_work_mode": "Hình thức làm việc ưu tiên",
            "preferred_category": "Ngành nghề ưu tiên",
            "preferred_location": "Địa điểm ưu tiên",
        }
        widgets = {
            "experience": forms.Textarea(attrs={"rows": 4}),
            "skills": forms.Textarea(attrs={"rows": 3}),
        }
        help_texts = {
            "skills": "Ví dụ: Python, Django, SQL, Docker",
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Chỉ cho chọn danh mục đang hoạt động (giữ danh mục hiện tại nếu đã ẩn)
        condition = Q(is_active=True)
        current = self.instance.preferred_category_id if self.instance.pk else None
        if current:
            condition |= Q(pk=current)
        self.fields["preferred_category"].queryset = JobCategory.objects.filter(condition)
        _apply_bootstrap(self)


# ════════════════════════════════════════════════════════════════════════════
# Quản lý CV (SubTask 12.4)
# ════════════════════════════════════════════════════════════════════════════

class CVUploadForm(forms.Form):
    title = forms.CharField(label="Tên CV", max_length=100)
    file = forms.FileField(
        label="Tệp CV (PDF hoặc DOCX, tối đa 5 MB)",
        widget=forms.ClearableFileInput(attrs={"accept": ".pdf,.docx"}),
    )
    is_default = forms.BooleanField(
        label="Đặt làm CV mặc định",
        required=False,
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        _apply_bootstrap(self)

    def clean_title(self):
        title = self.cleaned_data["title"].strip()
        if not title:
            raise forms.ValidationError("Tên CV là bắt buộc.")
        return title

    def clean_file(self):
        uploaded = self.cleaned_data.get("file")
        validate_cv_upload(uploaded)
        return uploaded


# ════════════════════════════════════════════════════════════════════════════
# Thông tin doanh nghiệp (SubTask 13.1)
# ════════════════════════════════════════════════════════════════════════════

class CompanyForm(forms.ModelForm):
    """Chỉnh sửa thông tin doanh nghiệp gắn với tài khoản HR."""

    class Meta:
        model = Company
        fields = (
            "name",
            "tax_code",
            "address",
            "city",
            "website",
            "contact_email",
            "description",
        )
        labels = {
            "name": "Tên công ty",
            "tax_code": "Mã số thuế",
            "address": "Địa chỉ",
            "city": "Thành phố",
            "website": "Website",
            "contact_email": "Email liên hệ",
            "description": "Giới thiệu công ty",
        }
        widgets = {
            "description": forms.Textarea(attrs={"rows": 5}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["name"].required = True
        _apply_bootstrap(self)

    def clean_name(self):
        name = self.cleaned_data["name"].strip()
        if not name:
            raise forms.ValidationError("Tên công ty là bắt buộc.")
        return name

    def clean_contact_email(self):
        email = self.cleaned_data.get("contact_email")
        if email:
            return normalize_user_email(email)
        return email


# ════════════════════════════════════════════════════════════════════════════
# Quản trị người dùng (Admin)
# ════════════════════════════════════════════════════════════════════════════

class AdminUserCreateForm(forms.ModelForm):
    password = forms.CharField(label="Mật khẩu", widget=forms.PasswordInput)
    confirm_password = forms.CharField(label="Xác nhận mật khẩu", widget=forms.PasswordInput)
    company_name = forms.CharField(
        label="Tên công ty",
        max_length=200,
        required=False,
        help_text="Bắt buộc khi tạo tài khoản Nhà tuyển dụng (HR).",
    )

    class Meta:
        model = User
        fields = ("username", "email", "full_name", "role", "phone", "is_active", "is_staff")
        labels = {
            "username": "Tên đăng nhập",
            "email": "Email",
            "full_name": "Họ và tên",
            "role": "Vai trò",
            "phone": "Số điện thoại",
            "is_active": "Tài khoản hoạt động",
            "is_staff": "Cho phép vào Django Admin",
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["role"].required = True
        self.fields["email"].required = True
        self.fields["full_name"].required = True
        _apply_bootstrap(self)

    def clean_email(self):
        return validate_unique_normalized_email(self.cleaned_data.get("email"), instance=self.instance)

    def clean_role(self):
        role = self.cleaned_data.get("role")
        if role not in User.Role.values:
            raise forms.ValidationError("Vai trò không hợp lệ.")
        return role

    def clean(self):
        cleaned_data = super().clean()
        password = cleaned_data.get("password")
        confirm_password = cleaned_data.get("confirm_password")
        if password and confirm_password and password != confirm_password:
            self.add_error("confirm_password", "Mật khẩu xác nhận không khớp.")
        if password:
            try:
                validate_password(password, user=self.instance)
            except forms.ValidationError as exc:
                self.add_error("password", exc)
        role = cleaned_data.get("role")
        company_name = (cleaned_data.get("company_name") or "").strip()
        if role == User.Role.HR and not company_name:
            self.add_error(
                "company_name",
                "Vui lòng nhập tên công ty cho tài khoản Nhà tuyển dụng.",
            )
        return cleaned_data

    def save(self, commit=True):
        user = User.objects.create_user(
            username=self.cleaned_data["username"],
            email=self.cleaned_data["email"],
            password=self.cleaned_data["password"],
            full_name=self.cleaned_data["full_name"],
            role=self.cleaned_data["role"],
            phone=self.cleaned_data.get("phone") or None,
            is_active=self.cleaned_data.get("is_active", True),
            is_staff=self.cleaned_data.get("is_staff", False),
        )
        if user.role == User.Role.HR:
            Company.objects.create(
                owner=user,
                name=(self.cleaned_data.get("company_name") or "").strip()
                or user.full_name,
            )
        return user


class AdminUserUpdateForm(forms.ModelForm):
    password = forms.CharField(
        label="Mật khẩu mới",
        widget=forms.PasswordInput,
        required=False,
        help_text="Để trống nếu không đổi mật khẩu.",
    )

    class Meta:
        model = User
        fields = ("username", "email", "full_name", "role", "phone", "is_active", "is_staff")
        labels = {
            "username": "Tên đăng nhập",
            "email": "Email",
            "full_name": "Họ và tên",
            "role": "Vai trò",
            "phone": "Số điện thoại",
            "is_active": "Tài khoản hoạt động",
            "is_staff": "Cho phép vào Django Admin",
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["role"].required = True
        self.fields["email"].required = True
        self.fields["full_name"].required = True
        _apply_bootstrap(self)

    def clean_email(self):
        return validate_unique_normalized_email(self.cleaned_data.get("email"), instance=self.instance)

    def clean_role(self):
        role = self.cleaned_data.get("role")
        if role not in User.Role.values:
            raise forms.ValidationError("Vai trò không hợp lệ.")
        return role

    def clean_password(self):
        password = self.cleaned_data.get("password")
        if password:
            validate_password(password, user=self.instance)
        return password

    def save(self, commit=True):
        user = super().save(commit=False)
        user.email = normalize_user_email(user.email)
        password = self.cleaned_data.get("password")
        if password:
            user.set_password(password)
        if commit:
            user.save()
        return user


class DjangoAdminUserCreationForm(UserCreationForm):
    class Meta:
        model = User
        fields = ("username", "email", "full_name", "role", "phone")

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["email"].required = True
        self.fields["full_name"].required = True
        self.fields["role"].required = True

    def clean_email(self):
        return validate_unique_normalized_email(self.cleaned_data.get("email"), instance=self.instance)

    def clean_role(self):
        role = self.cleaned_data.get("role")
        if not role:
            raise forms.ValidationError("Vai trò là bắt buộc.")
        return role

    def save(self, commit=True):
        user = super().save(commit=False)
        user.email = normalize_user_email(user.email)
        if not user.role:
            raise forms.ValidationError({"role": "Vai trò là bắt buộc."})
        if commit:
            user.save()
        return user


class DjangoAdminUserChangeForm(UserChangeForm):
    class Meta:
        model = User
        fields = "__all__"

    def clean_email(self):
        return validate_unique_normalized_email(self.cleaned_data.get("email"), instance=self.instance)

    def clean_role(self):
        role = self.cleaned_data.get("role")
        if not role:
            raise forms.ValidationError("Vai trò là bắt buộc.")
        return role

    def save(self, commit=True):
        user = super().save(commit=False)
        user.email = normalize_user_email(user.email)
        if commit:
            user.save()
            self.save_m2m()
        return user
