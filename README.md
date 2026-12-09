# Hệ thống Tuyển dụng Nhân sự

Đồ án tốt nghiệp: hệ thống quản lý tuyển dụng/ứng viên (việc làm IT) xây dựng bằng
Django. Ba vai trò **Quản trị viên (ADMIN)**, **Nhà tuyển dụng (HR)** và
**Ứng viên (CANDIDATE)** với phân quyền kiểm tra phía máy chủ; chấm điểm CV–JD tự động
bằng TF-IDF + cosine.

## Công nghệ

- Python 3.10+, Django 4.2.7, SQLite
- pdfminer.six (trích xuất PDF), python-docx (DOCX), scikit-learn (TF-IDF/cosine), Pillow (ảnh poster JD)
- Bootstrap 5, Bootstrap Icons, Chart.js, SortableJS (nạp qua CDN)

## Yêu cầu

- Python 3.10 trở lên
- pip
- Không cần cài dịch vụ ngoài (dùng SQLite, không cần MySQL/PostgreSQL)

## Chạy cục bộ

```powershell
# 1. Vào thư mục dự án
cd e:\DOANTOTNGHIEP\DOAN

# 2. (Khuyến nghị) Tạo và kích hoạt môi trường ảo
python -m venv .venv
.\.venv\Scripts\Activate.ps1

# 3. Cài thư viện
pip install -r requirements.txt

# 4. Tạo bảng trong CSDL
python manage.py migrate

# 5. Tạo dữ liệu mẫu để trình diễn
python manage.py create_demo_data

# 6. Khởi động server
python manage.py runserver
```

Mở trình duyệt tại <http://127.0.0.1:8000/>.

## Tài khoản demo

| Vai trò | Email | Mật khẩu |
|---------|-------|-----------|
| Quản trị viên (Admin) | admin@demo.com | Admin@1234 |
| Nhà tuyển dụng (HR) | hr@demo.com | Hr@1234 |
| Nhà tuyển dụng (HR) | hr2@demo.com | Hr2@1234 |
| Ứng viên | candidate1@demo.com | Cand@1234 |
| Ứng viên | candidate2@demo.com | Cand@1234 |
| Ứng viên | candidate3@demo.com | Cand@1234 |
| Tài khoản bị khoá | locked@demo.com | Locked@1234 |

Lệnh `create_demo_data` an toàn khi chạy lại (dùng `get_or_create`). Xoá và tạo lại
toàn bộ dữ liệu demo:

```powershell
python manage.py create_demo_data --reset
```

## Chạy kiểm thử tự động

```powershell
python manage.py test
```

Kết quả mong đợi: `Ran 125 tests ... OK`.

## Cấu trúc thư mục

```
DOAN/
├── accounts/        # Người dùng, hồ sơ ứng viên, CV, công ty
├── jobs/            # Tin tuyển dụng, danh mục, gợi ý việc làm
├── applications/    # Hồ sơ ứng tuyển, Kanban, lịch phỏng vấn, ghi chú
├── notifications/   # Thông báo và nhật ký thao tác (AuditLog)
├── dashboard/       # Dashboard theo vai trò
├── config/          # settings, urls gốc
├── templates/       # Template dùng chung (base, navbar, trang lỗi)
└── manage.py
```

## Hướng dẫn chi tiết

Xem [HUONG_DAN_KIEM_THU.md](HUONG_DAN_KIEM_THU.md) để biết kịch bản kiểm thử thủ công
theo từng vai trò.

## Ghi chú

- Sản phẩm chỉ chạy cục bộ, không triển khai lên AWS/cloud.
- `/admin/` (Django Admin) chỉ dùng khi phát triển, không bắt buộc cho buổi demo.
