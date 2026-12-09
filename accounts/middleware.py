"""
accounts/middleware.py

SubTask 17.4 (FR-A4) — Vô hiệu hóa phiên của tài khoản vừa bị khóa.

Django chỉ chặn tài khoản bị khóa ở bước đăng nhập (`authenticate`), không tự
hủy các phiên đang mở. Middleware này kiểm tra ở mỗi yêu cầu: nếu người dùng đã
đăng nhập nhưng `is_active = False` thì đăng xuất ngay, để phiên hiện có mất
hiệu lực ở lần yêu cầu kế tiếp (spec.md mục FR-A4).
"""

from django.contrib.auth import logout


class ActiveUserMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        user = getattr(request, "user", None)
        if user is not None and user.is_authenticated and not user.is_active:
            logout(request)
        return self.get_response(request)
