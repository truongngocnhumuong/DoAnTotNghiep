"""
notifications/views.py

Views cho app `notifications`:
  • SubTask 17.2 — trang thông báo trong hệ thống (biểu tượng chuông trên navbar).
  • SubTask 17.3 — trang Admin "Nhật ký thao tác" (tra cứu `AuditLog`).

Quy tắc:
  • Mọi người dùng đã đăng nhập chỉ được xem/đánh dấu đã đọc thông báo CỦA MÌNH.
  • Trang nhật ký chỉ Admin truy cập được.
  • Thông báo chỉ hiển thị trong hệ thống; không gửi email.
"""

from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.shortcuts import get_object_or_404, redirect
from django.utils.dateparse import parse_date
from django.views import View
from django.views.generic import ListView

from accounts.mixins import AdminRequiredMixin
from accounts.models import User

from .models import AuditLog, Notification
from .services import AuditAction


# ════════════════════════════════════════════════════════════════════════════
# SubTask 17.2 — Trang thông báo
# ════════════════════════════════════════════════════════════════════════════

class NotificationListView(LoginRequiredMixin, ListView):
    """Danh sách thông báo của chính người dùng đang đăng nhập (phân trang)."""

    model = Notification
    template_name = "notifications/notification_list.html"
    context_object_name = "notifications"
    paginate_by = 20

    def get_queryset(self):
        return Notification.objects.filter(recipient=self.request.user)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["unread_count"] = Notification.objects.filter(
            recipient=self.request.user, is_read=False
        ).count()
        return context


class NotificationMarkAllReadView(LoginRequiredMixin, View):
    """Đánh dấu tất cả thông báo của người dùng hiện tại là đã đọc (POST)."""

    def post(self, request):
        Notification.objects.filter(recipient=request.user, is_read=False).update(
            is_read=True
        )
        messages.success(request, "Đã đánh dấu tất cả thông báo là đã đọc.")
        return redirect("notifications:list")


class NotificationOpenView(LoginRequiredMixin, View):
    """Mở một thông báo: đánh dấu đã đọc rồi chuyển tới `link_url`."""

    def get(self, request, pk):
        notification = get_object_or_404(
            Notification, pk=pk, recipient=request.user
        )
        if not notification.is_read:
            Notification.objects.filter(pk=notification.pk).update(is_read=True)
        if notification.link_url:
            return redirect(notification.link_url)
        return redirect("notifications:list")


# ════════════════════════════════════════════════════════════════════════════
# SubTask 17.3 — Nhật ký thao tác (Admin)
# ════════════════════════════════════════════════════════════════════════════

class AuditLogListView(AdminRequiredMixin, ListView):
    """Tra cứu `AuditLog`: lọc theo người thực hiện, hành động, khoảng thời gian."""

    model = AuditLog
    template_name = "notifications/audit_log_list.html"
    context_object_name = "logs"
    paginate_by = 30

    def get_queryset(self):
        qs = AuditLog.objects.select_related("actor").order_by("-created_at")
        params = self.request.GET

        actor = params.get("actor", "").strip()
        if actor.isdigit():
            qs = qs.filter(actor_id=int(actor))

        action = params.get("action", "").strip()
        if action in set(AuditAction.ALL):
            qs = qs.filter(action=action)

        date_from = parse_date(params.get("date_from", "").strip())
        if date_from:
            qs = qs.filter(created_at__date__gte=date_from)

        date_to = parse_date(params.get("date_to", "").strip())
        if date_to:
            qs = qs.filter(created_at__date__lte=date_to)

        return qs

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        # Gắn nhãn tiếng Việt cho từng dòng nhật ký (template không tra dict theo biến).
        for log in context["logs"]:
            log.action_label = AuditAction.LABELS.get(log.action, log.action)
        context["action_choices"] = [
            (value, AuditAction.LABELS.get(value, value)) for value in AuditAction.ALL
        ]
        context["actors"] = (
            User.objects.filter(audit_logs__isnull=False)
            .distinct()
            .order_by("username")
        )
        context.update({
            "actor_filter": self.request.GET.get("actor", "").strip(),
            "action_filter": self.request.GET.get("action", "").strip(),
            "date_from": self.request.GET.get("date_from", "").strip(),
            "date_to": self.request.GET.get("date_to", "").strip(),
        })
        return context
