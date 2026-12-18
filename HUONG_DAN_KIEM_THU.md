# Hướng dẫn Kiểm thử Hệ thống Tuyển dụng Nhân sự

## Yêu cầu môi trường

- Python 3.10+
- Các thư viện đã cài (xem `requirements.txt`): Django 4.2, pdfminer.six, python-docx, scikit-learn, Pillow
- Bootstrap 5, Bootstrap Icons, Chart.js, SortableJS (nạp qua CDN)
- SQLite (mặc định, không cần cài thêm)

---

## 1. Khởi động hệ thống

```powershell
# Bước 1: Chuyển vào thư mục dự án
cd e:\DOANTOTNGHIEP\DOAN

# Bước 2: Cài thư viện (nếu chưa cài)
pip install -r requirements.txt

# Bước 3: Tạo dữ liệu mẫu (lần đầu chạy)
python manage.py create_demo_data

# Bước 4: Khởi động server
python manage.py runserver

# Truy cập: http://127.0.0.1:8000/
```

> **Lưu ý:** Xoá và tạo lại toàn bộ dữ liệu demo:
> `python manage.py create_demo_data --reset`
> Lệnh an toàn khi chạy lại nhiều lần (dùng `get_or_create`).

---

## 2. Tài khoản Demo

| Vai trò | Email | Mật khẩu | Ghi chú |
|---------|-------|-----------|---------|
| Quản trị viên (Admin) | admin@demo.com | Admin@1234 | Vào được `/admin/` |
| Nhà tuyển dụng (HR) | hr@demo.com | Hr@1234 | Công ty **TechVina** |
| Nhà tuyển dụng (HR) | hr2@demo.com | Hr2@1234 | Công ty **DigitalWave** |
| Ứng viên 1 | candidate1@demo.com | Cand@1234 | Có 2 CV, có hồ sơ OFFERED và HIRED |
| Ứng viên 2 | candidate2@demo.com | Cand@1234 | Có hồ sơ phỏng vấn |
| Ứng viên 3 | candidate3@demo.com | Cand@1234 | Có hồ sơ WITHDRAWN |
| Tài khoản bị khoá | locked@demo.com | Locked@1234 | Không đăng nhập được |

**Dữ liệu mẫu kèm theo:** 2 công ty, 10 danh mục nghề IT, 9 tin tuyển dụng ở nhiều
trạng thái (Nháp/Đang tuyển/Đã đóng, có tin bị Admin đóng, tin sắp hết hạn, tin
“Thỏa thuận” lương), CV mẫu (PDF/DOCX và một CV gần như rỗng), 11 hồ sơ ứng tuyển
đủ **7 trạng thái**, 3 lịch phỏng vấn, ghi chú đánh giá, thông báo và nhật ký thao tác.

---

## 3. Kiểm thử theo vai trò ADMIN

**Đăng nhập:** `admin@demo.com` / `Admin@1234`

### 3.1 Quản lý tài khoản

| # | Thao tác | URL | Kết quả mong đợi |
|---|----------|-----|------------------|
| A1 | Danh sách người dùng | `/accounts/nguoi-dung/` | Tìm kiếm, lọc theo vai trò/trạng thái; thấy 7 tài khoản demo |
| A2 | Xem chi tiết tài khoản | `/accounts/nguoi-dung/<id>/` | HR: hiện công ty; Ứng viên: hiện số hồ sơ |
| A3 | Tạo tài khoản HR (kèm công ty) | `/accounts/nguoi-dung/tao/` | Tạo thành công, sinh công ty cho HR |
| A4 | Sửa / đổi vai trò | `/accounts/nguoi-dung/<id>/sua/` | Lưu thành công, ghi nhật ký |
| A5 | Khoá tài khoản | `/accounts/nguoi-dung/<id>/khoa-mo/` | `is_active=False`, không đăng nhập được |
| A6 | Mở khoá tài khoản | Nhấn "Mở khoá" | Tài khoản hoạt động lại |
| A7 | Tự khoá chính mình | Nút khoá trên tài khoản đang login | Bị chặn, báo lỗi |
| A8 | Hạ quyền/khoá Admin cuối cùng | Sửa tài khoản Admin duy nhất | Bị chặn, báo lỗi |
| A9 | Django Admin (dev) | `/admin/` | Panel Django (tài khoản Admin là superuser) |

### 3.2 Quản lý danh mục & tin tuyển dụng

| # | Thao tác | URL | Kết quả mong đợi |
|---|----------|-----|------------------|
| A10 | Danh sách danh mục | `/quan-tri/danh-muc/` | 10 danh mục IT kèm số tin đang dùng |
| A11 | Thêm danh mục | `/quan-tri/danh-muc/tao/` | Tạo thành công |
| A12 | Ẩn/hiện danh mục | Nút ẩn trên danh sách | Không xoá danh mục đã có tin |
| A13 | Danh sách tin toàn hệ thống | `/quan-tri/tin-tuyen-dung/` | Lọc theo công ty/danh mục/trạng thái/tin bị Admin đóng |
| A14 | Đóng tin kèm lý do | `/quan-tri/tin-tuyen-dung/<id>/dong/` | Bắt buộc nhập lý do; HR không tự mở lại được |
| A15 | Mở lại tin đã đóng | `/quan-tri/tin-tuyen-dung/<id>/mo-lai/` | Chỉ áp dụng cho tin do Admin đóng |

### 3.3 Nhật ký & hồ sơ chỉ đọc

| # | Thao tác | URL | Kết quả mong đợi |
|---|----------|-----|------------------|
| A16 | Nhật ký thao tác | `/quan-tri/nhat-ky/` | Lọc theo người thực hiện/hành động/khoảng thời gian |
| A17 | Hồ sơ ứng tuyển (chỉ đọc) | `/quan-tri/ho-so/` | Chỉ tra cứu/lọc, KHÔNG có nút đổi trạng thái |
| A18 | Dashboard Admin | `/dashboard/` | Thẻ Người dùng/Tin/Đơn, xu hướng 7 ngày, vành khuyên vai trò, hồ sơ theo trạng thái, số tài khoản bị khoá |

---

## 4. Kiểm thử theo vai trò HR

**Đăng nhập:** `hr@demo.com` / `Hr@1234` (công ty TechVina)

### 4.1 Doanh nghiệp & tin tuyển dụng

| # | Thao tác | URL | Kết quả mong đợi |
|---|----------|-----|------------------|
| H1 | Thông tin doanh nghiệp | `/quan-ly/cong-ty/` | Xem/sửa công ty TechVina |
| H2 | Danh sách tin (HR) | `/quan-ly/tin-tuyen-dung/` | Chỉ tin của TechVina (không thấy DigitalWave); lọc theo trạng thái |
| H3 | Tạo tin mới | `/quan-ly/tin-tuyen-dung/tao/` | Nút "Lưu nháp" / "Đăng tin" |
| H4 | Sửa tin | `/quan-ly/tin-tuyen-dung/<id>/sua/` | Đổi JD → tự chấm lại điểm CV |
| H5 | Đăng / Đóng / Mở lại tin | `/quan-ly/tin-tuyen-dung/<id>/dang|dong|mo-lai/` | Chuyển trạng thái hợp lệ, ghi nhật ký |
| H6 | Chi tiết tin | `/quan-ly/tin-tuyen-dung/<id>/` | Số hồ sơ (không tính WITHDRAWN), chỉ tiêu, số đã offer (OFFERED+HIRED)/headcount, ngày còn lại, cảnh báo sắp hết hạn/đủ chỉ tiêu |

### 4.2 Hồ sơ & Kanban

| # | Thao tác | URL | Kết quả mong đợi |
|---|----------|-----|------------------|
| H7 | Danh sách hồ sơ toàn công ty | `/applications/` | Có lọc; chỉ hồ sơ thuộc TechVina |
| H8 | Chi tiết hồ sơ | `/applications/<id>/` | Điểm CV, lịch sử trạng thái, lịch phỏng vấn, ghi chú |
| H9 | Kanban theo tin | `/applications/kanban/<job_id>/` | 6 cột theo trạng thái (kể cả "Đã nhận việc"), kéo-thả đổi trạng thái; cột "Từ chối" và "Đã nhận việc" không kéo ra được |
| H10 | Khôi phục hồ sơ bị từ chối | `/applications/<id>/khoi-phuc/` | Chuyển REJECTED → REVIEWING |
| H11 | Ghi chú đánh giá | `/applications/<id>/ghi-chu/` | Có kết quả và tuỳ chọn hiển thị cho ứng viên |
| H12 | Đặt lịch phỏng vấn | `/applications/<id>/lich-phong-van/` | Từ REVIEWING tự chuyển INTERVIEW |

> **Kiểm tra phạm vi dữ liệu:** đăng nhập `hr2@demo.com` rồi mở URL hồ sơ/tin của
> TechVina → phải nhận **404**.

> **Quy tắc điểm và xếp hạng (khi điểm bằng 0):**
> - **Điểm `0.000`**: CV **đã chấm được** nhưng không chia sẻ từ khóa nào với JD →
>   vẫn **có hạng** (đứng cuối nhóm chấm được). Ví dụ: candidate3 (CV Data Engineer)
>   nộp tin *Mobile Developer* → 0.000 điểm, hạng #2.
> - **Bỏ trống điểm (“—”)**: hồ sơ **không thể chấm** (CV lỗi trích xuất, văn bản
>   quá ngắn, JD chưa đủ dài, hoặc đã rút) → **không có hạng**. Ví dụ: candidate3
>   (CV gần như rỗng) nộp tin *Data Engineer* → trống điểm.
> - Hạng chỉ xét trong nhóm hồ sơ `SCORED`; hồ sơ `REJECTED` vẫn được xếp hạng
>   (chỉ loại `WITHDRAWN`).

### 4.3 Thống kê

| # | Thao tác | URL | Kết quả mong đợi |
|---|----------|-----|------------------|
| H13 | Dashboard HR | `/dashboard/` | Chỉ số công ty mình: phân bố trạng thái, hồ sơ theo tin |
| H14 | Bảng hiệu quả theo tin | `/dashboard/` | Số hồ sơ, phễu (kể cả HIRED), đã offer/headcount, điểm trung bình `SCORED`, cảnh báo hạn |

---

## 5. Kiểm thử theo vai trò CANDIDATE

**Đăng nhập:** `candidate1@demo.com` / `Cand@1234`

### 5.1 Tài khoản & hồ sơ

| # | Thao tác | URL | Kết quả mong đợi |
|---|----------|-----|------------------|
| C1 | Đăng ký ứng viên | `/accounts/dang-ky/` | Đăng ký xong chuyển về trang đăng nhập |
| C2 | Đăng ký nhà tuyển dụng | `/accounts/dang-ky-nha-tuyen-dung/` | Tạo `User(HR)` + `Company` |
| C3 | Đăng ký email trùng | Dùng email đã tồn tại | Báo lỗi "Email đã được sử dụng" |
| C4 | Tài khoản của tôi | `/tai-khoan/` | Sửa họ tên, SĐT, email (chuẩn hoá + chống trùng) |
| C5 | Đổi mật khẩu | `/tai-khoan/doi-mat-khau/` | Đổi thành công, giữ phiên đăng nhập |
| C6 | Hồ sơ cá nhân | `/ung-vien/ho-so/` | Lưu học vấn, kinh nghiệm, kỹ năng, nguyện vọng |
| C7 | Quản lý CV | `/ung-vien/cv/` | Tải lên, đặt mặc định, tải xuống, xoá; chặn quá **5 CV** |
| C8 | Tải CV sai định dạng | `/ung-vien/cv/tai-len/` | Báo lỗi định dạng (chỉ PDF/DOCX); file > 5 MB bị từ chối |
| C9 | Xoá CV đã dùng | Nút xoá CV đã nộp | Bị chặn |

### 5.2 Duyệt & nộp hồ sơ

| # | Thao tác | URL | Kết quả mong đợi |
|---|----------|-----|------------------|
| C10 | Trang chủ / danh sách việc làm | `/`, `/viec-lam/` | Chỉ thấy tin OPEN + còn hạn + chưa bị Admin đóng |
| C11 | Việc làm gợi ý | `/viec-lam/goi-y/` | Tin theo sở thích, có nhãn "Phù hợp sở thích", loại tin đã nộp; nếu hồ sơ đã có định hướng mà không tin nào khớp → hiện "Chưa có việc làm gợi ý" (không đẩy ra tin không liên quan) |
| C12 | Chi tiết tin | `/viec-lam/<id>/` | Nút "Nộp hồ sơ" (chỉ với Ứng viên) |
| C13 | Nộp hồ sơ | `/applications/nop-ho-so/<job_id>/` | Chọn CV; tạo hồ sơ APPLIED; thông báo HR |
| C14 | Nộp trùng cùng tin | Nộp lại cùng tin | Bị chặn |
| C15 | Theo dõi hồ sơ | `/applications/ho-so-cua-toi/` | Chỉ hồ sơ của mình, nhãn trạng thái thân thiện |
| C16 | Rút hồ sơ | `/applications/<id>/rut/` | Chỉ khi APPLIED/REVIEWING, có xác nhận, không nộp lại được |
| C17 | Lịch phỏng vấn | `/ung-vien/lich-phong-van/` | Chỉ lịch của mình |
| C18 | Xác nhận / đề nghị đổi lịch | `/ung-vien/lich-phong-van/<sid>/xac-nhan|de-nghi-doi/` | Đổi lịch tối đa **2 lần** |

---

## 6. Kiểm thử thông báo & phân quyền biên

| # | Thao tác | URL | Kết quả mong đợi |
|---|----------|-----|------------------|
| P1 | Truy cập khi chưa đăng nhập | trang cần đăng nhập | Chuyển về `/accounts/dang-nhap/` |
| P2 | Ứng viên vào `/quan-ly/tin-tuyen-dung/` | — | Hiển thị trang **403** tiếng Việt |
| P3 | HR vào `/accounts/nguoi-dung/` | — | Hiển thị trang **403** tiếng Việt |
| P4 | Truy cập URL không tồn tại | `/khong-ton-tai/` | Hiển thị trang **404** tuỳ chỉnh |
| P5 | Tài khoản bị khoá đăng nhập | `locked@demo.com` | Không đăng nhập được |
| P6 | Xem thông báo | `/thong-bao/` | Chỉ thấy thông báo của mình; biểu tượng chuông có số chưa đọc |
| P7 | Mở một thông báo | `/thong-bao/<id>/mo/` | Đánh dấu đã đọc rồi mở `link_url` |
| P8 | Đánh dấu tất cả đã đọc | Nút trong `/thong-bao/` | Chỉ ảnh hưởng thông báo của mình |

---

## 7. Chạy kiểm thử tự động

```powershell
cd e:\DOANTOTNGHIEP\DOAN

# Chạy toàn bộ unit tests (accounts, jobs, applications, notifications, dashboard)
python manage.py test

# Chạy riêng một app
python manage.py test accounts jobs

# Kết quả mong đợi: Ran 131 tests - OK
```

---

## 8. Kiểm tra hệ thống

```powershell
cd e:\DOANTOTNGHIEP\DOAN

# Kiểm tra cấu hình Django
python manage.py check

# Kết quả mong đợi: System check identified no issues (0 silenced).
```
