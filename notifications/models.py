from django.conf import settings
from django.db import models


class Notification(models.Model):
    """Thông báo trong hệ thống gửi tới một người dùng."""

    recipient = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="notifications",
    )
    type = models.CharField(max_length=40)
    title = models.CharField(max_length=200)
    message = models.TextField()
    link_url = models.CharField(max_length=255, blank=True)
    is_read = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "Thông báo"
        verbose_name_plural = "Thông báo"
        indexes = [
            models.Index(
                fields=["recipient", "is_read"],
                name="notif_recipient_is_read_idx",
            ),
        ]

    def __str__(self):
        return f"{self.recipient} - {self.title}"


class AuditLog(models.Model):
    """Nhật ký thao tác — chỉ thêm, không sửa/xóa qua giao diện."""

    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="audit_logs",
    )
    actor_role = models.CharField(max_length=20, blank=True)
    action = models.CharField(max_length=50)
    target_type = models.CharField(max_length=50, blank=True)
    target_id = models.CharField(max_length=50, blank=True)
    detail = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "Nhật ký thao tác"
        verbose_name_plural = "Nhật ký thao tác"

    def __str__(self):
        return f"{self.actor} - {self.action}"
