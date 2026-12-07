from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as DjangoUserAdmin

from accounts.forms import DjangoAdminUserChangeForm, DjangoAdminUserCreationForm
from accounts.models import CandidateCV, CandidateProfile, Company, User


@admin.register(User)
class UserAdmin(DjangoUserAdmin):
    form = DjangoAdminUserChangeForm
    add_form = DjangoAdminUserCreationForm
    list_display = ("username", "email", "full_name", "role", "is_active", "is_staff")
    list_filter = ("role", "is_active", "is_staff", "is_superuser")
    search_fields = ("username", "email", "full_name", "phone")
    ordering = ("username",)

    fieldsets = (
        (None, {"fields": ("username", "password")}),
        ("Thông tin cá nhân", {"fields": ("full_name", "email", "phone")}),
        ("Vai trò và trạng thái", {"fields": ("role", "is_active", "is_staff", "is_superuser")}),
        ("Quyền", {"fields": ("groups", "user_permissions")}),
        ("Thời gian", {"fields": ("last_login", "date_joined")}),
    )
    add_fieldsets = (
        (
            None,
            {
                "classes": ("wide",),
                "fields": (
                    "username",
                    "email",
                    "full_name",
                    "role",
                    "phone",
                    "password1",
                    "password2",
                ),
            },
        ),
    )


@admin.register(CandidateProfile)
class CandidateProfileAdmin(admin.ModelAdmin):
    list_display = ("user", "desired_position", "experience_years", "preferred_category", "updated_at")
    search_fields = ("user__username", "user__email", "user__full_name", "desired_position")
    autocomplete_fields = ("user", "preferred_category")


@admin.register(CandidateCV)
class CandidateCVAdmin(admin.ModelAdmin):
    list_display = ("title", "candidate", "extraction_status", "is_default", "uploaded_at")
    list_filter = ("extraction_status", "is_default")
    search_fields = ("title", "candidate__username", "candidate__email", "candidate__full_name")
    autocomplete_fields = ("candidate",)


@admin.register(Company)
class CompanyAdmin(admin.ModelAdmin):
    list_display = ("name", "owner", "city", "tax_code", "created_at")
    search_fields = ("name", "owner__username", "owner__email", "tax_code")
    autocomplete_fields = ("owner",)
