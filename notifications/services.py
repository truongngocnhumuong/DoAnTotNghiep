"""
notifications/services.py

SubTask 17.1 — Dịch vụ thông báo và nhật ký thao tác dùng chung.

Cung cấp hai hàm được gọi từ tầng nghiệp vụ (service) của các app:
  • `notify(...)` — tạo một `Notification` gửi tới một người dùng.
  • `audit(...)`  — ghi một dòng `AuditLog`.

Nguyên tắc:
  • KHÔNG mở `transaction.atomic()` riêng trong hai hàm này. Người gọi (service
    nghiệp vụ) bọc thao tác trong `transaction.atomic()` để bản ghi thông báo /
    nhật ký cùng rollback khi bước chính thất bại (xem spec.md mục 9 và 11).
  • Chỉ gọi từ tầng `services`, không gọi từ template hay signal, để dễ kiểm thử.
  • Thông báo chỉ hiển thị trong hệ thống; không gửi email.
"""

from notifications.models import AuditLog, Notification


# ════════════════════════════════════════════════════════════════════════════
# Hằng số loại thông báo (spec.md mục 9 — bảng `Notification.type`)
# ════════════════════════════════════════════════════════════════════════════

class NotificationType:
    NEW_APPLICATION = "NEW_APPLICATION"                       # HR — Ứng viên nộp hồ sơ
    APPLICATION_WITHDRAWN = "APPLICATION_WITHDRAWN"           # HR — Ứng viên rút hồ sơ
    STATUS_CHANGED = "STATUS_CHANGED"                         # Ứng viên — HR đổi/khôi phục trạng thái
    INTERVIEW_SCHEDULED = "INTERVIEW_SCHEDULED"               # Ứng viên — có lịch mới / giờ mới
    INTERVIEW_CONFIRMED = "INTERVIEW_CONFIRMED"               # HR — Ứng viên xác nhận
    INTERVIEW_RESCHEDULE_REQUEST = "INTERVIEW_RESCHEDULE_REQUEST"  # HR — Ứng viên đề nghị đổi lịch
    INTERVIEW_CANCELLED = "INTERVIEW_CANCELLED"               # Ứng viên — lịch bị hủy
    JOB_CLOSED = "JOB_CLOSED"                                 # HR — Admin đóng tin

    ALL = (
        NEW_APPLICATION,
        APPLICATION_WITHDRAWN,
        STATUS_CHANGED,
        INTERVIEW_SCHEDULED,
        INTERVIEW_CONFIRMED,
        INTERVIEW_RESCHEDULE_REQUEST,
        INTERVIEW_CANCELLED,
        JOB_CLOSED,
    )


# ════════════════════════════════════════════════════════════════════════════
# Hằng số hành động ghi nhật ký (spec.md mục 9 — bảng "Hành động ghi AuditLog")
# ════════════════════════════════════════════════════════════════════════════

class AuditAction:
    USER_CREATED = "USER_CREATED"
    USER_UPDATED = "USER_UPDATED"
    USER_ROLE_CHANGED = "USER_ROLE_CHANGED"
    USER_LOCKED = "USER_LOCKED"
    USER_UNLOCKED = "USER_UNLOCKED"
    JOB_PUBLISHED = "JOB_PUBLISHED"
    JOB_CLOSED = "JOB_CLOSED"
    JOB_REOPENED = "JOB_REOPENED"
    JOB_ADMIN_CLOSED = "JOB_ADMIN_CLOSED"
    JOB_ADMIN_REOPENED = "JOB_ADMIN_REOPENED"
    APPLICATION_STATUS_CHANGED = "APPLICATION_STATUS_CHANGED"
    APPLICATION_RESTORED = "APPLICATION_RESTORED"
    INTERVIEW_SCHEDULED = "INTERVIEW_SCHEDULED"
    CATEGORY_CHANGED = "CATEGORY_CHANGED"

    ALL = (
        USER_CREATED,
        USER_UPDATED,
        USER_ROLE_CHANGED,
        USER_LOCKED,
        USER_UNLOCKED,
        JOB_PUBLISHED,
        JOB_CLOSED,
        JOB_REOPENED,
        JOB_ADMIN_CLOSED,
        JOB_ADMIN_REOPENED,
        APPLICATION_STATUS_CHANGED,
        APPLICATION_RESTORED,
        INTERVIEW_SCHEDULED,
        CATEGORY_CHANGED,
    )

    LABELS = {
        USER_CREATED: "Tạo người dùng",
        USER_UPDATED: "Cập nhật người dùng",
        USER_ROLE_CHANGED: "Đổi vai trò người dùng",
        USER_LOCKED: "Khóa tài khoản",
        USER_UNLOCKED: "Mở khóa tài khoản",
        JOB_PUBLISHED: "Đăng tin tuyển dụng",
        JOB_CLOSED: "Đóng tin tuyển dụng",
        JOB_REOPENED: "Mở lại tin tuyển dụng",
        JOB_ADMIN_CLOSED: "Admin đóng tin",
        JOB_ADMIN_REOPENED: "Admin mở lại tin",
        APPLICATION_STATUS_CHANGED: "Đổi trạng thái hồ sơ",
        APPLICATION_RESTORED: "Khôi phục hồ sơ bị từ chối",
        INTERVIEW_SCHEDULED: "Đặt lịch phỏng vấn",
        CATEGORY_CHANGED: "Thay đổi danh mục",
    }


# ════════════════════════════════════════════════════════════════════════════
# Hàm dịch vụ
# ════════════════════════════════════════════════════════════════════════════

def notify(recipient, notification_type, title, message, link_url=""):
    """
    Tạo một `Notification` cho `recipient`.

    Tham số:
      - recipient: `User` nhận thông báo (bắt buộc).
      - notification_type: một trong `NotificationType.*`.
      - title: tiêu đề ngắn hiển thị trên danh sách/chuông.
      - message: nội dung chi tiết.
      - link_url: đường dẫn mở khi bấm vào thông báo (mặc định rỗng).

    Trả về đối tượng `Notification` vừa tạo.
    """
    if recipient is None:
        raise ValueError("Thông báo phải có người nhận.")

    return Notification.objects.create(
        recipient=recipient,
        type=notification_type,
        title=title,
        message=message,
        link_url=link_url or "",
    )


def audit(actor, action, target=None, detail="", target_type="", target_id=""):
    """
    Ghi một dòng `AuditLog`.

    Tham số:
      - actor: `User` thực hiện hành động; có thể `None` nếu do hệ thống.
      - action: một trong `AuditAction.*`.
      - target: (tùy chọn) đối tượng bị tác động; tự suy ra `target_type`/`target_id`.
      - detail: mô tả giá trị trước/sau và lý do.
      - target_type / target_id: ghi đè khi không truyền `target`.

    Trả về đối tượng `AuditLog` vừa tạo.
    """
    if target is not None:
        target_type = target_type or target.__class__.__name__
        target_id = target_id or str(getattr(target, "pk", "") or "")

    return AuditLog.objects.create(
        actor=actor,
        actor_role=getattr(actor, "role", "") or "",
        action=action,
        target_type=target_type or "",
        target_id=str(target_id or ""),
        detail=detail or "",
    )
