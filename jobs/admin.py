from django.contrib import admin

from .models import JobCategory, JobPost


@admin.register(JobCategory)
class JobCategoryAdmin(admin.ModelAdmin):
    list_display = ("name", "slug", "is_active")
    list_filter = ("is_active",)
    search_fields = ("name", "slug")
    prepopulated_fields = {"slug": ("name",)}


@admin.register(JobPost)
class JobPostAdmin(admin.ModelAdmin):
    list_display = (
        "title",
        "company",
        "category",
        "status",
        "work_mode",
        "level",
        "deadline",
        "created_by",
    )
    list_filter = ("status", "work_mode", "level", "employment_type", "category", "company")
    search_fields = ("title", "location", "company__name", "created_by__username")
    autocomplete_fields = ("created_by", "company", "category")
    readonly_fields = ("created_at", "updated_at")
