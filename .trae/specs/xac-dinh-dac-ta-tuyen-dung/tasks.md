# Tasks

Quy ước: `[x]` = phần đã có trong mã nguồn hiện tại (Task 1–10, cần chỉnh nhỏ theo `spec.md` ở Task 11 và 15); `[ ]` = cần làm (Task 11–19). Mã `FR-…` xem `spec.md` mục 1; mục “Hiện trạng mã nguồn và việc cần chỉnh” trong `spec.md` liệt kê những chỗ code hiện tại phải đổi.

## Đối chiếu chức năng đề tài → task

| Chức năng | Task |
|---|---|
| FR-C1 Tài khoản cá nhân | 3 (đã có), 12.1, 12.2 |
| FR-C2 Hồ sơ, kinh nghiệm, học vấn, kỹ năng | 12.3 |
| FR-C3 Nhiều CV | 12.4, 12.5 |
| FR-C4 Tìm kiếm, lọc, xem chi tiết việc IT | 14.1, 14.2 |
| FR-C5 Gợi ý việc làm | 14.3 |
| FR-C6 Nộp CV, theo dõi trạng thái, rút hồ sơ | 5 (đã có), 15.1–15.3 |
| FR-C7 Lịch phỏng vấn, xác nhận/đổi lịch | 16 |
| FR-C8 Thông báo | 17.1, 17.2 |
| FR-H1 Doanh nghiệp, tài khoản tuyển dụng | 12.1, 12.2, 13.1 |
| FR-H2 Đăng, sửa, quản lý tin | 13.2, 13.3 |
| FR-H3 Số lượng ứng viên, chỉ tiêu, thời hạn | 13.4, 18.2 |
| FR-H4 Tiếp nhận, xem CV, đánh giá hồ sơ | 6, 7 (đã có), 15.4 |
| FR-H5 Trạng thái sàng lọc, phỏng vấn, trúng tuyển | 7 (đã có), 15.5 |
| FR-H6 Lịch phỏng vấn, ghi chú, kết quả | 16 |
| FR-H7 Thống kê theo từng công việc | 18.2 |
| FR-A1 Tài khoản ứng viên và nhà tuyển dụng | 17.4 |
| FR-A2 Danh mục, dữ liệu, hoạt động tuyển dụng | 17.5 |
| FR-A3 Lịch sử thao tác, thống kê hệ thống | 17.3, 18.1 |
| FR-A4 Quyền truy cập, khóa/mở khóa | 3 (đã có), 17.4 |

## Phần đã có (giữ nguyên, rà soát khi làm Task 11 và 15)

- [x] Task 1: Khởi tạo Django project và cấu trúc app.
  - [x] SubTask 1.1: Project và các app `accounts`, `jobs`, `applications`, `dashboard`
  - [x] SubTask 1.2: `settings`, `urls`, static, media, SQLite, `AUTH_USER_MODEL = "accounts.User"`; giữ `/admin/` cho phát triển
  - [x] SubTask 1.3: Layout Bootstrap 5 dùng chung

- [x] Task 2: Mô hình dữ liệu lõi (`User`, `JobPost`, `Application`, `ApplicationStatusHistory`, `InterviewNote`).
  - [x] SubTask 2.1: Custom user (`full_name`, `role`, `phone`); email bắt buộc, unique, chuẩn hóa
  - [x] SubTask 2.2: `JobPost` với `created_by`
  - [x] SubTask 2.3: `Application` với `scoring_status`, điểm/thứ hạng nullable, unique `(job_post, candidate)`
  - [x] SubTask 2.4: `ApplicationStatusHistory` với `changed_by` bắt buộc
  - [x] SubTask 2.5: `InterviewNote` (đã có `feedback_result`, `is_visible_to_candidate`)
  - [x] SubTask 2.6: Migration đầu tiên

- [x] Task 3: Xác thực và phân quyền cơ bản (đăng ký Candidate, đăng nhập/đăng xuất, mixin vai trò, quản lý người dùng, khóa/mở khóa).
- [x] Task 4: Quản lý tin tuyển dụng cơ bản (CRUD cho HR, danh sách/chi tiết, kiểm tra hạn, tính lại điểm khi đổi JD).
- [x] Task 5: Nộp hồ sơ (upload CV, kiểm tra tệp, chặn nộp trùng, lịch sử `APPLIED`, trang theo dõi, tải CV có kiểm tra quyền).
- [x] Task 6: Pipeline chấm điểm CV-JD (pdfminer.six, python-docx, tiền xử lý, TF-IDF dùng chung theo tin, Cosine, xếp hạng, tính lại).
- [x] Task 7: Kanban, lịch sử trạng thái, khôi phục `REJECTED`, ghi chú phỏng vấn.
- [x] Task 8: Dashboard cơ bản (thẻ số liệu, Chart.js).
- [x] Task 9: Xử lý lỗi, phân quyền biên, thông báo giao diện.
- [x] Task 10: Test cơ bản, `create_demo_data`, `HUONG_DAN_KIEM_THU.md`.

## Phần cần hoàn thiện

- [x] Task 11: Nâng cấp mô hình dữ liệu lên 12 bảng và 5 app. (Làm đầu tiên; mọi task sau dựa vào đây.)
  - [x] SubTask 11.1: Tạo app `notifications` (`Notification`, `AuditLog`); thêm vào `INSTALLED_APPS`
  - [x] SubTask 11.2: Trong `accounts` thêm `CandidateProfile`, `CandidateCV`, `Company`; tạo `CandidateProfile` tự động khi đăng ký Ứng viên
  - [x] SubTask 11.3: Trong `jobs` thêm `JobCategory`; mở rộng `JobPost`: `company`, `category`, `employment_type`, `work_mode`, `level`, `experience_years`, `headcount`, `salary_min/max`, `benefits`, `admin_closed`, `admin_note`, `poster_image` (tùy chọn); `created_by` chỉ `HR`
  - [x] SubTask 11.4: Trong `applications`: đổi `Application` sang dùng `cv = ForeignKey(CandidateCV, PROTECT)` (bỏ `cv_file`, `cv_original_name`, `cv_text` trên `Application`); thêm trạng thái `WITHDRAWN`; thêm `InterviewSchedule`; giới hạn `InterviewNote.created_by` ở `HR`
  - [x] SubTask 11.5: Thêm ràng buộc theo đặc tả (CV mặc định duy nhất, tối đa 5 CV ở service, `salary_min ≤ salary_max`, định dạng mã số thuế và số điện thoại, `UniqueConstraint(job_post, candidate)`, chỉ mục thông báo)
  - [x] SubTask 11.6: Khai báo các `TextChoices` theo bảng “Các giá trị choices” trong `spec.md` mục 4
  - [x] SubTask 11.7: Xóa `db.sqlite3` và migration cũ, tạo lại migration; cập nhật `admin.py` cho các model mới; chạy `migrate` sạch

- [x] Task 12: Tài khoản, hồ sơ cá nhân và nhiều CV (FR-C1, FR-C2, FR-C3, FR-H1 phần tài khoản).
  - [x] SubTask 12.1: Tách 2 form đăng ký: Ứng viên và Nhà tuyển dụng (tạo `User(HR)` + `Company` trong `transaction.atomic()`); không form công khai nào tạo `ADMIN`
  - [x] SubTask 12.2: Trang “Tài khoản của tôi” (`/tai-khoan/`) cho cả 3 vai trò: sửa họ tên, số điện thoại, email (chuẩn hóa + unique); đổi mật khẩu bằng `PasswordChangeView` kèm `update_session_auth_hash`; `username` và `role` không sửa được
  - [x] SubTask 12.3: Trang “Hồ sơ cá nhân” (`/ung-vien/ho-so/`): thẻ tóm tắt + form `CandidateProfile` (học vấn, kinh nghiệm, kỹ năng, mong muốn, ưu tiên)
  - [x] SubTask 12.4: Trang quản lý CV: tải lên, đặt tên, đặt mặc định, tải xuống (qua view kiểm tra quyền), xóa; chặn quá 5 CV; không xóa CV đã dùng; xử lý CV mặc định khi xóa
  - [x] SubTask 12.5: Chuyển kiểm tra tệp và trích xuất văn bản sang lúc tải CV (`accounts/services.py`); lưu `cv_text` và `extraction_status`

- [x] Task 13: Doanh nghiệp và quản lý tin tuyển dụng của HR (FR-H1, FR-H2, FR-H3).
  - [x] SubTask 13.1: Trang “Thông tin doanh nghiệp” (`/quan-ly/cong-ty/`) xem/sửa `Company`
  - [x] SubTask 13.2: Form tin tuyển dụng đầy đủ trường mới; chọn danh mục đang hoạt động; nút Lưu nháp / Đăng; (tùy chọn) tải poster JD thủ công kiểm tra bằng Pillow
  - [x] SubTask 13.3: Service chuyển trạng thái tin theo bảng ở `spec.md` mục 4 (Đăng, Đóng, Mở lại); chặn mở lại tin bị Admin đóng; ghi `AuditLog`
  - [x] SubTask 13.4: Danh sách và chi tiết tin hiển thị số hồ sơ (không tính `WITHDRAWN`), chỉ tiêu, `OFFERED/headcount`, hạn nộp, số ngày còn lại; cảnh báo sắp hết hạn (≤ 3 ngày), hết hạn, đủ chỉ tiêu
  - [x] SubTask 13.5: Giới hạn mọi queryset/view quản lý tin theo `company` của HR (HR công ty khác nhận 404); Admin không còn tạo/sửa tin

- [x] Task 14: Trang việc làm công khai, tìm kiếm và gợi ý (FR-C4, FR-C5).
  - [x] SubTask 14.1: Cho phép xem trang chủ, danh sách và chi tiết việc làm không cần đăng nhập; chỉ hiển thị tin thỏa `is_open_for_applications`; chi tiết có thông tin công ty và cảnh báo phí tuyển dụng; người không phải Ứng viên thấy nút nộp bị vô hiệu
  - [x] SubTask 14.2: Tìm kiếm theo từ khóa; lọc danh mục, địa điểm, hình thức, cấp bậc, loại hợp đồng, khoảng lương (giữ tin “Thỏa thuận”); sắp xếp; phân trang 10 tin/trang; trang chủ có hero tìm việc và bộ lọc nhanh theo địa điểm
  - [x] SubTask 14.3: Service gợi ý theo công thức ở `spec.md` mục 6.6; trang “Việc làm gợi ý” và khối gợi ý trên trang chủ cho Ứng viên; nhãn “Phù hợp sở thích”; không gợi ý tin đã nộp; hồ sơ trống thì hiển thị tin mới nhất

- [x] Task 15: Hoàn thiện quy trình hồ sơ ứng tuyển và phạm vi dữ liệu (FR-C6, FR-H4, FR-H5).
  - [x] SubTask 15.1: Form nộp hồ sơ cho phép chọn CV của mình (mặc định là CV mặc định); dẫn tới trang CV nếu chưa có; chuyển pipeline chấm điểm sang đọc `cv.cv_text` và `cv.extraction_status`
  - [x] SubTask 15.2: Rút hồ sơ (`/applications/<id>/rut/`): chỉ khi `APPLIED`/`REVIEWING`, có xác nhận, ghi lịch sử (`changed_by` = Ứng viên), hủy lịch đang hoạt động, tính lại thứ hạng, thông báo HR; không cho nộp lại
  - [x] SubTask 15.3: Trang “Hồ sơ đã ứng tuyển” với nhãn trạng thái thân thiện, thời gian nộp/cập nhật, lịch sử trạng thái và ghi chú được phép xem
  - [x] SubTask 15.4: Giới hạn mọi view hồ sơ/CV/Kanban/ghi chú/khôi phục của HR theo `job_post__company`; thêm trang danh sách hồ sơ toàn công ty (`/applications/`) có lọc; hiển thị hồ sơ cá nhân của Ứng viên trong chi tiết hồ sơ
  - [x] SubTask 15.5: Cập nhật bảng chuyển trạng thái, Kanban (loại `WITHDRAWN`) và ghi `AuditLog`; bỏ quyền đổi trạng thái/khôi phục/ghi chú của Admin
  - [x] SubTask 15.6: Loại hồ sơ `WITHDRAWN` khỏi corpus TF-IDF và xếp hạng; cập nhật test chấm điểm

- [x] Task 16: Lịch phỏng vấn (FR-C7, FR-H6).
  - [x] SubTask 16.1: HR tạo/sửa/hủy lịch (vòng, thời gian, thời lượng, Online/Offline, địa điểm hoặc liên kết); chặn thời gian quá khứ và lịch hoạt động thứ hai; đặt lịch từ `REVIEWING` tự chuyển `INTERVIEW` trong cùng giao dịch và ghi lịch sử
  - [x] SubTask 16.2: Trang “Lịch phỏng vấn” của Ứng viên: xác nhận hoặc đề nghị đổi lịch (giờ đề xuất + lý do, tối đa 2 lần)
  - [x] SubTask 16.3: HR xử lý đề nghị đổi lịch: chấp nhận, đề xuất giờ khác, hủy; đánh dấu `COMPLETED`
  - [x] SubTask 16.4: Tự hủy lịch đang hoạt động khi hồ sơ `REJECTED` hoặc `WITHDRAWN`
  - [x] SubTask 16.5: Ghi chú đánh giá có kết quả và tùy chọn hiển thị cho Ứng viên; Ứng viên chỉ thấy ghi chú được bật; HR cập nhật kết quả cuối bằng chuyển `OFFERED`/`REJECTED` kèm lý do
  - [x] SubTask 16.6: Hiển thị lịch trên chi tiết hồ sơ của HR

- [x] Task 17: Thông báo, nhật ký và các chức năng quản trị (FR-C8, FR-A1–A4).
  - [x] SubTask 17.1: `notifications/services.py` với `notify(...)` và `audit(...)`; gọi từ các service nghiệp vụ trong cùng `transaction.atomic()`
  - [x] SubTask 17.2: Phát thông báo cho 8 loại ở `spec.md` mục 9; context processor đếm chưa đọc; biểu tượng chuông trên navbar; trang `/thong-bao/` (phân trang, đánh dấu đã đọc, chỉ xem thông báo của mình)
  - [x] SubTask 17.3: Ghi `AuditLog` cho các hành động ở `spec.md` mục 9; trang Admin “Nhật ký thao tác” có lọc theo người thực hiện, hành động, khoảng thời gian
  - [x] SubTask 17.4: Quản lý người dùng: tìm kiếm, lọc theo vai trò/trạng thái, xem chi tiết (công ty với HR, số hồ sơ với Ứng viên), tạo HR (kèm công ty)/Admin, sửa thông tin cơ bản, đổi vai trò, khóa/mở khóa; chặn Admin tự khóa mình, tự hạ quyền, khóa/hạ quyền Admin cuối cùng; HR bị khóa thì tin ẩn; phiên của tài khoản bị khóa mất hiệu lực
  - [x] SubTask 17.5: Quản lý danh mục (thêm, sửa, ẩn; không xóa danh mục đã có tin); màn hình Admin “Quản lý tin tuyển dụng” (xem, lọc, đóng kèm lý do, mở lại) và “Hồ sơ ứng tuyển” chỉ đọc

- [x] Task 18: Dashboard theo vai trò (FR-A3, FR-H3, FR-H7).
  - [x] SubTask 18.1: Dashboard Admin: thẻ Người dùng/Tin/Đơn, đường xu hướng 7 ngày, cột số đơn theo ngày, vành khuyên phân loại người dùng, hồ sơ theo trạng thái, top tin thu hút, số tài khoản bị khóa
  - [x] SubTask 18.2: Dashboard HR (chỉ công ty mình): thẻ tổng quan, phân bố trạng thái, hồ sơ theo tin; bảng hiệu quả theo từng tin (số hồ sơ, phễu, `OFFERED/headcount`, điểm trung bình `SCORED`, hạn nộp, ngày còn lại, cảnh báo); khối “Hiệu quả tuyển dụng” trong chi tiết tin; biểu đồ so sánh giữa các tin
  - [x] SubTask 18.3: Tỷ lệ OFFERED (tùy chọn) không tính `WITHDRAWN`; xử lý trạng thái rỗng
  - [x] SubTask 18.4: Điều hướng sau đăng nhập: `ADMIN`/`HR` → `/dashboard/`, `CANDIDATE` → `/`

- [ ] Task 19: Kiểm thử, dữ liệu mẫu, hoàn thiện giao diện và đóng gói nộp.
  - [x] SubTask 19.1: Viết test cho: phạm vi dữ liệu theo công ty (HR A không truy cập dữ liệu HR B), chuyển trạng thái tin và hồ sơ (kể cả `WITHDRAWN`), Admin chỉ đọc hồ sơ, giới hạn 5 CV, Tài khoản của tôi (email trùng, đổi mật khẩu), gợi ý, lịch phỏng vấn, thông báo, nhật ký, khóa Admin cuối cùng, cảnh báo hạn/chỉ tiêu, thống kê theo tin, corpus TF-IDF dùng chung, `changed_by`
  - [x] SubTask 19.2: Cập nhật `create_demo_data` theo `spec.md` mục 14 (2 công ty, danh mục IT, tin IT ở nhiều trạng thái, CV mẫu, hồ sơ đủ 6 trạng thái, lịch, ghi chú, thông báo, nhật ký)
  - [x] SubTask 19.3: Rà soát giao diện: navbar theo vai trò, trang lỗi 403/404/500 tiếng Việt, responsive, thông báo thành công/lỗi tiếng Việt
  - [x] SubTask 19.4: Kiểm thử thủ công theo vai trò Admin, HR, Candidate và cập nhật `HUONG_DAN_KIEM_THU.md`
  - [x] SubTask 19.5: Cập nhật `requirements.txt` (Django, pdfminer.six, python-docx, scikit-learn; Pillow nếu làm poster) và hướng dẫn chạy cục bộ trong `README`
  - [ ] SubTask 19.6: Chụp ảnh minh chứng từng màn hình cho báo cáo; chạy thử trên máy sạch; chốt tệp báo cáo (dùng sơ đồ quy trình tuyển dụng và bảng chuyển trạng thái làm trục chính)

- [ ] Task 20 (tùy chọn, chỉ khi xong Task 11–19): Ảnh poster JD thủ công, nút “Chấm lại”, từ khóa nổi bật CV-JD, xuất CSV, quên mật khẩu, chép thư viện front-end về `static/`.

# Task Dependencies
- Task 11 depends on Task 1 through Task 10
- Task 12 depends on Task 11
- Task 13 depends on Task 11 and Task 12
- Task 14 depends on Task 11 and Task 13
- Task 15 depends on Task 11, Task 12 and Task 13
- Task 16 depends on Task 15
- Task 17 depends on Task 11 (service dùng chung ở 17.1 làm sớm; các điểm gọi bổ sung dần theo Task 12–16)
- Task 18 depends on Task 13, Task 15 and Task 16
- Task 19 depends on Task 11 through Task 18
- Task 20 depends on Task 19

# Gợi ý thứ tự và song song hóa
- Làm Task 11 trước vì mọi task còn lại dựa vào mô hình dữ liệu mới; làm luôn SubTask 17.1 (`notify`, `audit`) ngay sau Task 11 để các task sau gọi được.
- Sau Task 11: Task 12 và 17.1 làm song song. Sau Task 13: Task 14 và Task 15 làm song song.
- Sau Task 15: Task 16 và 18.2 làm song song; Task 17.4–17.5 (quản trị) làm song song với Task 16.
- Thứ tự gợi ý theo kế hoạch 15 tuần: Task 11–12 → 13–14 → 15 → 16 → 17 → 18 → 19 (kiểm thử, báo cáo).
