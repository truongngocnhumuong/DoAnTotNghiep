import os

from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.contrib.auth.views import LoginView, LogoutView, PasswordChangeView
from django.core.exceptions import PermissionDenied, ValidationError
from django.db.models import Q
from django.http import FileResponse, Http404
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse_lazy
from django.views import View
from django.views.generic import DetailView, FormView, ListView, UpdateView

from accounts.forms import (
    AccountUpdateForm,
    CandidateProfileForm,
    CandidateRegistrationForm,
    CompanyForm,
    CVUploadForm,
    HRRegistrationForm,
    RoleBasedAuthenticationForm,
)
from accounts.mixins import AdminRequiredMixin, CandidateRequiredMixin, HRRequiredMixin
from accounts.models import CandidateCV, CandidateProfile, Company, User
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
# Quản lý người dùng (Admin) — nâng cấp chi tiết ở Task 17.4
# ════════════════════════════════════════════════════════════════════════════

class UserListView(AdminRequiredMixin, ListView):
    model = User
    template_name = "accounts/user_list.html"
    context_object_name = "users"
    paginate_by = 20

    def get_queryset(self):
        queryset = User.objects.all().order_by("-date_joined")
        query = self.request.GET.get("q", "").strip()
        if query:
            queryset = queryset.filter(
                Q(username__icontains=query)
                | Q(email__icontains=query)
                | Q(full_name__icontains=query)
            )
        return queryset

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["q"] = self.request.GET.get("q", "").strip()
        return context


class UserDetailView(AdminRequiredMixin, DetailView):
    model = User
    template_name = "accounts/user_detail.html"
    context_object_name = "account"


class UserToggleActiveView(AdminRequiredMixin, View):
    def post(self, request, pk):
        user = get_object_or_404(User, pk=pk)
        if user.pk == request.user.pk:
            messages.error(request, "Bạn không thể tự khóa tài khoản của chính mình.")
        else:
            user.is_active = not user.is_active
            user.save(update_fields=["is_active"])
            if user.is_active:
                messages.success(request, f"Đã mở khóa tài khoản {user.username}.")
            else:
                messages.warning(request, f"Đã khóa tài khoản {user.username}.")

        next_url = request.POST.get("next")
        if next_url:
            return redirect(next_url)
        return redirect("accounts:user-list")
