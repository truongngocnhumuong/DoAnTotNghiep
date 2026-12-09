"""
notifications/context_processors.py

SubTask 17.2 — Context processor đếm số thông báo chưa đọc của người dùng hiện tại.

Được đăng ký trong `config/settings.py` (TEMPLATES → context_processors) để mọi
template đều có biến `unread_notifications_count` (biểu tượng chuông trên navbar).
"""

from notifications.models import Notification


def unread_notifications(request):
    """Trả về số thông báo chưa đọc; 0 khi chưa đăng nhập."""
    user = getattr(request, "user", None)
    if user is None or not user.is_authenticated:
        return {"unread_notifications_count": 0}
    count = Notification.objects.filter(recipient=user, is_read=False).count()
    return {"unread_notifications_count": count}
