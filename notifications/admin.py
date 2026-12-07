from django.contrib import admin

from .models import AuditLog, Notification


@admin.register(Notification)
class NotificationAdmin(admin.ModelAdmin):
    list_display = ("recipient", "type", "title", "is_read", "created_at")
    list_filter = ("type", "is_read")
    search_fields = ("recipient__username", "recipient__email", "title")
    autocomplete_fields = ("recipient",)


@admin.register(AuditLog)
class AuditLogAdmin(admin.ModelAdmin):
    list_display = ("actor", "actor_role", "action", "target_type", "target_id", "created_at")
    list_filter = ("action", "actor_role")
    search_fields = ("actor__username", "action", "target_type", "target_id")
    autocomplete_fields = ("actor",)
