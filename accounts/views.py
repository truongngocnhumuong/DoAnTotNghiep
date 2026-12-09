import os

from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.contrib.auth.views import LoginView, LogoutView, PasswordChangeView
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.db.models import Q
from django.http import FileResponse, Http404
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse_lazy
from django.views import View
from django.views.generic import CreateView, DetailView, FormView, ListView, UpdateView

from accounts.forms import (
    AccountUpdateForm,
    AdminUserCreateForm,
    AdminUserUpdateForm,
    CandidateProfileForm,
    CandidateRegistrationForm,
    CompanyForm,
    CVUploadForm,
    HRRegistrationForm,
    RoleBasedAuthenticationForm,
)
from accounts.mixins import AdminRequiredMixin, CandidateRequiredMixin, HRRequiredMixin
from accounts.models import CandidateCV, CandidateProfile, Company, User
from notifications.services import AuditAction, audit
from accounts.services import (
    MAX_CV_PER_CANDIDATE,
    create_candidate_cv,
    cv_is_used,
    delete_candidate_cv,
    set_default_cv,
)
from accounts.utils import get_role_redirect_url


# ════════════════════════════════════════════════════════════════════════════
# Đăng ký / đăng nhập (SubTask 12.1)
# ════════════════════════════════════════════════════════════════════════════

class CandidateRegistrationView(FormView):
    template_name = "accounts/register.html"
    form_class = CandidateRegistrationForm

    def dispatch(self, request, *args, **kwargs):
        if request.user.is_authenticated:
            return redirect(get_role_redirect_url(request.user))
        return super().dispatch(request, *args, **kwargs)

    def form_valid(self, form):
        form.save()
        messages.success(
            self.request,
            "Đăng ký thành công. Vui lòng đăng nhập bằng tài khoản vừa tạo.",
        )
        return redirect("accounts:login")


class HRRegistrationView(FormView):
    template_name = "accounts/register_hr.html"
    form_class = HRRegistrationForm

    def dispatch(self, request, *args, **kwargs):
        if request.user.is_authenticated:
            return redirect(get_role_redirect_url(request.user))
        return super().dispatch(request, *args, **kwargs)

    def form_valid(self, form):
        form.save()
        messages.success(
            self.request,
            "Đăng ký doanh nghiệp thành công. Vui lòng đăng nhập để đăng tin tuyển dụng.",
        )
        return redirect("accounts:login")


class RoleBasedLoginView(LoginView):
    template_name = "registration/login.html"
    authentication_form = RoleBasedAuthenticationForm
    redirect_authenticated_user = True

    def get_success_url(self):
        redirect_to = self.get_redirect_url()
        if redirect_to:
            return redirect_to
        return get_role_redirect_url(self.request.user)


class RoleBasedLogoutView(LogoutView):
    http_method_names = ["post", "options"]
    next_page = reverse_lazy("accounts:login")


# ════════════════════════════════════════════════════════════════════════════
# Tài khoản của tôi (SubTask 12.2)
# ════════════════════════════════════════════════════════════════════════════

class AccountUpdateView(LoginRequiredMixin, UpdateView):
    model = User
    form_class = AccountUpdateForm
    template_name = "accounts/account_form.html"
    success_url = reverse_lazy("account:index")

    def get_object(self, queryset=None):
        return self.request.user

    def form_valid(self, form):
        response = super().form_valid(form)
        messages.success(self.request, "Đã cập nhật thông tin tài khoản.")
        return response

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["page_title"] = "Tài khoản của tôi"
        context["submit_label"] = "Lưu thay đổi"
        return context


class AccountPasswordChangeView(LoginRequiredMixin, PasswordChangeView):
    template_name = "accounts/password_change.html"
    success_url = reverse_lazy("account:index")

    def form_valid(self, form):
        response = super().form_valid(form)
        messages.success(self.request, "Đã đổi mật khẩu thành công.")
        return response


# ════════════════════════════════════════════════════════════════════════════
# Hồ sơ cá nhân Ứng viên (SubTask 12.3)
# ════════════════════════════════════════════════════════════════════════════

class CandidateProfileUpdateView(CandidateRequiredMixin, UpdateView):
    form_class = CandidateProfileForm
    template_name = "accounts/profile_form.html"
    success_url = reverse_lazy("candidate:profile")

    def get_object(self, queryset=None):
        profile, _ = CandidateProfile.objects.get_or_create(user=self.request.user)
        return profile

    def form_valid(self, form):
        response = super().form_valid(form)
        messages.success(self.request, "Đã cập nhật hồ sơ cá nhân.")
        return response

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["cv_count"] = CandidateCV.objects.filter(candidate=self.request.user).count()
        return context


# ════════════════════════════════════════════════════════════════════════════
# Quản lý CV (SubTask 12.4)
# ════════════════════════════════════════════════════════════════════════════

class CVListView(CandidateRequiredMixin, ListView):
    template_name = "accounts/cv_list.html"
    context_object_name = "cvs"

    def get_queryset(self):
        return CandidateCV.objects.filter(candidate=self.request.user)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["max_cv"] = MAX_CV_PER_CANDIDATE
        context["can_upload"] = self.get_queryset().count() < MAX_CV_PER_CANDIDATE
        return context


class CVUploadView(CandidateRequiredMixin, FormView):
    template_name = "accounts/cv_form.html"
    form_class = CVUploadForm
    success_url = reverse_lazy("candidate:cv-list")

    def dispatch(self, request, *args, **kwargs):
        if request.user.is_authenticated:
            count = CandidateCV.objects.filter(candidate=request.user).count()
            if count >= MAX_CV_PER_CANDIDATE:
                messages.error(
                    request,
                    f"Bạn đã có {MAX_CV_PER_CANDIDATE} CV. Hãy xóa bớt một CV chưa dùng trước khi tải thêm.",
                )
                return redirect("candidate:cv-list")
        return super().dispatch(request, *args, **kwargs)

    def form_valid(self, form):
        try:
            create_candidate_cv(
                candidate=self.request.user,
                title=form.cleaned_data["title"],
                uploaded_file=form.cleaned_data["file"],
                is_default=form.cleaned_data.get("is_default", False),
            )
        except ValidationError as exc:
            form.add_error(None, exc.messages[0] if exc.messages else "Lỗi tải CV.")
            return self.form_invalid(form)
        messages.success(self.request, "Đã tải lên CV mới.")
        return super().form_valid(form)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["page_title"] = "Tải lên CV mới"
        return context


class CVSetDefaultView(CandidateRequiredMixin, View):
    def post(self, request, pk):
        cv = get_object_or_404(CandidateCV, pk=pk, candidate=request.user)
        set_default_cv(cv)
        messages.success(request, f"Đã đặt “{cv.title}” làm CV mặc định.")
        return redirect("candidate:cv-list")


class CVDownloadView(LoginRequiredMixin, View):
    """Tải CV — Ứng viên chỉ tải CV của mình."""

    def get(self, request, pk):
        cv = get_object_or_404(CandidateCV, pk=pk)
        if not (request.user.role == User.Role.CANDIDATE and cv.candidate_id == request.user.pk):
            raise PermissionDenied("Bạn không có quyền tải CV này.")
        try:
            path = cv.file.path
        except (ValueError, AttributeError):
            raise Http404("Tệp CV không tồn tại.")
        if not os.path.isfile(path):
            raise Http404("Tệp CV không tồn tại trên máy chủ.")
        return FileResponse(
            open(path, "rb"),
            as_attachment=True,
            filename=cv.original_name or os.path.basename(path),
        )


class CVDeleteView(CandidateRequiredMixin, View):
    def post(self, request, pk):
        cv = get_object_or_404(CandidateCV, pk=pk, candidate=request.user)
        if cv_is_used(cv):
            messages.error(
                request,
                "Không thể xóa CV đã dùng để nộp hồ sơ. Bạn có thể tải lên CV khác.",
            )
            return redirect("candidate:cv-list")
        title = cv.title
        delete_candidate_cv(cv)
        messages.success(request, f"Đã xóa CV “{title}”.")
        return redirect("candidate:cv-list")


# ════════════════════════════════════════════════════════════════════════════
# Thông tin doanh nghiệp của HR (SubTask 13.1)
# ════════════════════════════════════════════════════════════════════════════

class CompanyUpdateView(HRRequiredMixin, UpdateView):
    """HR xem và chỉnh sửa thông tin doanh nghiệp của chính mình."""

    model = Company
    form_class = CompanyForm
    template_name = "accounts/company_form.html"
    success_url = reverse_lazy("company:update")

    def get_object(self, queryset=None):
        user = self.request.user
        company, _ = Company.objects.get_or_create(
            owner=user,
            defaults={"name": user.full_name or user.username},
        )
        return company

    def form_valid(self, form):
        response = super().form_valid(form)
        messages.success(self.request, "Đã cập nhật thông tin doanh nghiệp.")
        return response

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["page_title"] = "Thông tin doanh nghiệp"
        context["company"] = self.object
        return context


# ════════════════════════════════════════════════════════════════════════════
# Quản lý người dùng (Admin) — SubTask 17.4 (FR-A1, FR-A4)
# ════════════════════════════════════════════════════════════════════════════

def _is_last_active_admin(user):
    """True nếu `user` là quản trị viên đang hoạt động duy nhất của hệ thống."""
    return not (
        User.objects.filter(role=User.Role.ADMIN, is_active=True)
        .exclude(pk=user.pk)
        .exists()
    )


def _ensure_hr_company(user):
    """Bảo đảm tài khoản HR có doanh nghiệp; tạo nếu còn thiếu."""
    if user.role == User.Role.HR and not Company.objects.filter(owner=user).exists():
        Company.objects.create(owner=user, name=user.full_name or user.username)


class UserListView(AdminRequiredMixin, ListView):
    """Danh sách người dùng — tìm kiếm, lọc theo vai trò và trạng thái."""

    model = User
    template_name = "accounts/user_list.html"
    context_object_name = "users"
    paginate_by = 20

    def get_queryset(self):
        queryset = User.objects.all().order_by("-date_joined")
        params = self.request.GET

        query = params.get("q", "").strip()
        if query:
            queryset = queryset.filter(
                Q(username__icontains=query)
                | Q(email__icontains=query)
                | Q(full_name__icontains=query)
            )

        role = params.get("role", "").strip()
        if role in User.Role.values:
            queryset = queryset.filter(role=role)

        status = params.get("status", "").strip()
        if status == "active":
            queryset = queryset.filter(is_active=True)
        elif status == "locked":
            queryset = queryset.filter(is_active=False)

        return queryset

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        params = self.request.GET
        context.update({
            "q": params.get("q", "").strip(),
            "role_filter": params.get("role", "").strip(),
            "status_filter": params.get("status", "").strip(),
            "role_choices": User.Role.choices,
        })
        return context


class UserDetailView(AdminRequiredMixin, DetailView):
    """Chi tiết người dùng: công ty (HR) hoặc số hồ sơ/CV (Ứng viên)."""

    model = User
    template_name = "accounts/user_detail.html"
    context_object_name = "account"

    def get_queryset(self):
        return User.objects.select_related("company")

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        account = self.object
        context["company"] = (
            getattr(account, "company", None) if account.role == User.Role.HR else None
        )
        if account.role == User.Role.CANDIDATE:
            from applications.models import Application

            context["application_count"] = Application.objects.filter(
                candidate=account
            ).count()
            context["cv_count"] = account.cvs.count()
        context["is_self"] = account.pk == self.request.user.pk
        context["is_last_admin"] = (
            account.role == User.Role.ADMIN and _is_last_active_admin(account)
        )
        return context


class UserToggleActiveView(AdminRequiredMixin, View):
    """Khóa / mở khóa tài khoản (chặn tự khóa và khóa Admin cuối cùng)."""

    def post(self, request, pk):
        user = get_object_or_404(User, pk=pk)

        if user.pk == request.user.pk:
            messages.error(request, "Bạn không thể tự khóa tài khoản của chính mình.")
        elif user.is_active and user.role == User.Role.ADMIN and _is_last_active_admin(user):
            messages.error(
                request,
                "Không thể khóa quản trị viên cuối cùng của hệ thống.",
            )
        else:
            with transaction.atomic():
                user.is_active = not user.is_active
                user.save(update_fields=["is_active"])
                action = (
                    AuditAction.USER_UNLOCKED if user.is_active else AuditAction.USER_LOCKED
                )
                audit(
                    request.user,
                    action,
                    target=user,
                    detail=f"{user.username}: "
                    + ("mở khóa" if user.is_active else "khóa tài khoản"),
                )
            if user.is_active:
                messages.success(request, f"Đã mở khóa tài khoản {user.username}.")
            else:
                messages.warning(request, f"Đã khóa tài khoản {user.username}.")

        next_url = request.POST.get("next")
        if next_url:
            return redirect(next_url)
        return redirect("accounts:user-list")


class UserCreateView(AdminRequiredMixin, CreateView):
    """Admin tạo tài khoản Nhà tuyển dụng (kèm công ty) hoặc Quản trị."""

    model = User
    form_class = AdminUserCreateForm
    template_name = "accounts/user_form.html"
    success_url = reverse_lazy("accounts:user-list")

    def form_valid(self, form):
        with transaction.atomic():
            response = super().form_valid(form)
            audit(
                self.request.user,
                AuditAction.USER_CREATED,
                target=self.object,
                detail=f"Tạo tài khoản {self.object.username} (vai trò {self.object.role})",
            )
        messages.success(self.request, f"Đã tạo tài khoản {self.object.username}.")
        return response

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["page_title"] = "Tạo tài khoản mới"
        context["submit_label"] = "Tạo tài khoản"
        context["is_create"] = True
        return context


class UserUpdateView(AdminRequiredMixin, UpdateView):
    """Admin sửa thông tin cơ bản và đổi vai trò (chặn tự hạ quyền, hạ quyền Admin cuối)."""

    model = User
    form_class = AdminUserUpdateForm
    template_name = "accounts/user_form.html"
    success_url = reverse_lazy("accounts:user-list")

    def form_valid(self, form):
        target = self.object
        new_role = form.cleaned_data.get("role")
        new_active = form.cleaned_data.get("is_active", True)
        old_role = target.role

        # Chặn tự hạ quyền (rời khỏi vai trò Quản trị)
        if target.pk == self.request.user.pk and new_role != User.Role.ADMIN:
            form.add_error("role", "Bạn không thể tự hạ quyền của chính mình.")
            return self.form_invalid(form)

        # Chặn hạ quyền / khóa quản trị viên cuối cùng của hệ thống
        if target.role == User.Role.ADMIN and (
            new_role != User.Role.ADMIN or not new_active
        ):
            if _is_last_active_admin(target):
                form.add_error(
                    None,
                    "Không thể hạ quyền hoặc khóa quản trị viên cuối cùng của hệ thống.",
                )
                return self.form_invalid(form)

        with transaction.atomic():
            response = super().form_valid(form)
            _ensure_hr_company(self.object)
            audit(
                self.request.user,
                AuditAction.USER_UPDATED,
                target=self.object,
                detail=f"Cập nhật tài khoản {self.object.username}",
            )
            if old_role != self.object.role:
                audit(
                    self.request.user,
                    AuditAction.USER_ROLE_CHANGED,
                    target=self.object,
                    detail=f"{old_role} -> {self.object.role}",
                )
        messages.success(self.request, f"Đã cập nhật tài khoản {self.object.username}.")
        return response

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["page_title"] = f"Sửa tài khoản: {self.object.username}"
        context["submit_label"] = "Lưu thay đổi"
        context["is_create"] = False
        return context
