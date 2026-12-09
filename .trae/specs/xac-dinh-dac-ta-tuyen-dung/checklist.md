## A. Nền tảng và phần đã có (Task 1–10)
- [x] Cấu trúc Django project tạo đúng; `AUTH_USER_MODEL = "accounts.User"` khai báo trước migration đầu; `User` kế thừa `AbstractUser`
- [x] Mật khẩu dùng Django Authentication; không tự băm, không tự viết login
- [x] Email bắt buộc, unique sau chuẩn hóa (chữ thường, cắt khoảng trắng); không ngoại lệ tài khoản demo
- [x] Đăng nhập, đăng xuất và phân quyền theo vai trò kiểm tra phía máy chủ
- [x] `Application` có `scoring_status`; `similarity_score` và `ranking_position` chỉ có khi chấm thành công; unique `(job_post, candidate)`
- [x] Kiểm tra tệp CV: phần mở rộng, nội dung thật, tối đa 5 MB; chấp nhận `application/octet-stream` khi đã xác minh nội dung
- [x] View tải CV yêu cầu đăng nhập và đúng quyền
- [x] Trích xuất văn bản PDF bằng `pdfminer.six` (không `PyPDF2`) và DOCX bằng `python-docx`
- [x] Dưới 100 ký tự sau chuẩn hóa thì `INSUFFICIENT_TEXT`; không bao giờ gán điểm 0 khi lỗi
- [x] Một corpus TF-IDF cho mỗi `JobPost`; tính lại khi có CV mới hoặc JD đổi
- [x] Mỗi lần đổi trạng thái sinh một `ApplicationStatusHistory` với đúng user thực hiện; bản ghi nộp hồ sơ có `changed_by` là Ứng viên
- [x] Kanban chỉ nhận chuyển hợp lệ; kéo `REJECTED` sang cột khác bị từ chối; khôi phục `REJECTED` là thao tác riêng có xác nhận
- [x] HR thêm và xem ghi chú phỏng vấn
- [x] Dashboard cơ bản bằng Chart.js
- [x] Chạy được trên máy cá nhân với Python, Django, SQLite

## B. Mô hình dữ liệu mới (Task 11)
- [x] Có đủ 12 bảng: `User`, `CandidateProfile`, `CandidateCV`, `Company`, `JobCategory`, `JobPost`, `Application`, `ApplicationStatusHistory`, `InterviewNote`, `InterviewSchedule`, `Notification`, `AuditLog`
- [x] Có 5 app: `accounts`, `jobs`, `applications`, `notifications`, `dashboard`
- [x] `JobPost` có công ty, danh mục, mức lương, cấp bậc, kinh nghiệm, chỉ tiêu, hình thức làm việc, `admin_closed`, `admin_note`; trạng thái `DRAFT`/`OPEN`/`CLOSED`
- [x] `Application.cv` là ForeignKey tới `CandidateCV`; có trạng thái `WITHDRAWN`
- [x] Ràng buộc đúng: tối đa 1 CV mặc định mỗi Ứng viên, `salary_min ≤ salary_max`, unique `(job_post, candidate)`, `on_delete` đúng đặc tả
- [x] Migration chạy sạch trên CSDL mới; `admin.py` đăng ký đủ model

## C. Ứng viên (8 chức năng đề tài)
1. Tài khoản cá nhân (FR-C1)
- [x] Đăng ký Ứng viên: dùng `create_user`, tạo `CandidateProfile`, thông báo rồi chuyển trang đăng nhập, không tự login
- [x] Đăng nhập, đăng xuất; tài khoản bị khóa không đăng nhập được
- [x] “Tài khoản của tôi”: sửa họ tên, số điện thoại, email (email trùng sau chuẩn hóa bị từ chối); đổi mật khẩu và vẫn đăng nhập sau khi đổi
2. Hồ sơ, kinh nghiệm, học vấn, kỹ năng (FR-C2)
- [x] Cập nhật học vấn, kinh nghiệm, số năm kinh nghiệm, kỹ năng IT, vị trí/lương/khu vực mong muốn, ưu tiên ngành/địa điểm/hình thức
3. Nhiều CV (FR-C3)
- [x] Tải lên, đặt tên, đặt mặc định, tải xuống, xóa CV; chặn quá 5 CV; không xóa CV đã dùng
4. Tìm kiếm, lọc, xem chi tiết việc IT (FR-C4)
- [x] Xem danh sách và chi tiết việc làm không cần đăng nhập; chỉ thấy tin `OPEN`, chưa hết hạn, chưa bị Admin đóng, HR còn hoạt động
- [x] Tìm theo từ khóa; lọc danh mục IT, địa điểm, hình thức, cấp bậc, loại hợp đồng, lương; sắp xếp; phân trang
- [x] Chi tiết tin đủ thông tin, có thông tin công ty và cảnh báo không nộp phí tuyển dụng
5. Gợi ý việc làm (FR-C5)
- [x] Gợi ý theo công thức điểm (danh mục, địa điểm, hình thức, vị trí mong muốn, kỹ năng); nhãn “Phù hợp sở thích”; không gợi ý tin đã nộp; hồ sơ trống thì hiển thị tin mới nhất
6. Nộp CV, theo dõi trạng thái (FR-C6)
- [x] Nộp hồ sơ bằng CV đã chọn; không nộp trùng; tạo lịch sử `APPLIED` với `changed_by` là Ứng viên
- [x] Theo dõi trạng thái và lịch sử; chỉ thấy hồ sơ của mình (kể cả khi đoán URL)
- [x] Rút hồ sơ khi `APPLIED`/`REVIEWING` (có xác nhận); không nộp lại tin đã rút
7. Lịch phỏng vấn (FR-C7)
- [x] Xem danh sách lịch phỏng vấn của mình; xác nhận lịch; đề nghị đổi lịch kèm giờ đề xuất và lý do (tối đa 2 lần)
- [x] Chỉ xem ghi chú phỏng vấn có bật hiển thị cho ứng viên
8. Thông báo (FR-C8)
- [x] Nhận thông báo khi trạng thái hồ sơ đổi, khi có lịch phỏng vấn mới/đổi/hủy; chuông có số chưa đọc; chỉ xem thông báo của mình

## D. Nhà tuyển dụng (7 chức năng đề tài)
1. Doanh nghiệp và tài khoản tuyển dụng (FR-H1)
- [x] Đăng ký Nhà tuyển dụng tạo `HR` + `Company` trong một giao dịch
- [x] Xem/sửa thông tin doanh nghiệp; “Tài khoản của tôi” sửa thông tin cá nhân và đổi mật khẩu
2. Đăng, sửa, quản lý tin (FR-H2)
- [x] Tạo, sửa, lưu nháp, đăng, đóng, mở lại tin đúng bảng chuyển trạng thái; chọn danh mục IT, cấp bậc, kinh nghiệm, hình thức, lương, chỉ tiêu, hạn nộp
- [x] Không đăng/mở lại khi hạn nộp trong quá khứ; không mở lại tin bị Admin đóng
3. Số lượng ứng viên, chỉ tiêu, thời hạn (FR-H3)
- [x] Danh sách/chi tiết tin hiển thị số hồ sơ (không tính `WITHDRAWN`), chỉ tiêu, `OFFERED/headcount`, hạn nộp, số ngày còn lại
- [x] Cảnh báo tin sắp hết hạn (≤ 3 ngày), đã hết hạn, đã đủ chỉ tiêu (chỉ cảnh báo, không tự đóng)
4. Tiếp nhận, xem CV, đánh giá hồ sơ (FR-H4)
- [x] Danh sách hồ sơ theo tin và toàn công ty, kèm điểm, thứ hạng, trạng thái chấm; lọc theo trạng thái; hồ sơ lỗi hiển thị trạng thái lỗi, không hiện điểm 0
- [x] Xem CV, nội dung trích xuất, hồ sơ cá nhân ứng viên, lịch sử trạng thái, ghi chú
5. Trạng thái sàng lọc, phỏng vấn, trúng tuyển (FR-H5)
- [x] Kanban 5 cột; hồ sơ `WITHDRAWN` không hiện; mỗi lần kéo thả sinh đúng một lịch sử với `changed_by` là HR
- [x] Từ chối và khôi phục `REJECTED` qua thao tác riêng có xác nhận
6. Lịch phỏng vấn, ghi chú, kết quả (FR-H6)
- [x] Tạo, sửa, hủy lịch; xử lý đề nghị đổi lịch (chấp nhận, đề xuất giờ khác, hủy); đánh dấu hoàn thành
- [x] Đặt lịch từ `REVIEWING` tự chuyển `INTERVIEW` và ghi lịch sử; hồ sơ `REJECTED` hủy lịch đang hoạt động
- [x] Ghi chú có kết quả đánh giá và tùy chọn hiển thị cho ứng viên; cập nhật kết quả `OFFERED`/`REJECTED` kèm lý do
7. Thống kê theo từng công việc (FR-H7)
- [x] Mỗi tin có: số hồ sơ, phễu trạng thái, tiến độ chỉ tiêu, điểm trung bình chỉ tính `SCORED`, số ngày còn lại
- [x] Dashboard HR có biểu đồ phân bố trạng thái và so sánh hồ sơ giữa các tin
Phân quyền và thông báo
- [x] **HR chỉ thấy và thao tác dữ liệu của công ty mình** (tin, hồ sơ, CV, Kanban, ghi chú, lịch, dashboard); đoán URL công ty khác trả 404
- [x] Nhận thông báo khi có hồ sơ mới, hồ sơ bị rút, Ứng viên xác nhận/đề nghị đổi lịch, Admin đóng tin

## E. Quản trị viên (4 chức năng đề tài)
1. Tài khoản ứng viên và nhà tuyển dụng (FR-A1)
- [x] Tìm kiếm, lọc theo vai trò/trạng thái, xem chi tiết, tạo HR (kèm công ty)/Admin, sửa thông tin cơ bản
2. Danh mục, dữ liệu, hoạt động tuyển dụng (FR-A2)
- [x] Quản lý danh mục ngành nghề IT (thêm, sửa, ẩn; không xóa danh mục đã có tin)
- [x] Xem toàn bộ tin và hồ sơ ứng tuyển, lọc theo công ty/trạng thái/danh mục; hồ sơ ở chế độ chỉ đọc
- [x] Đóng tin vi phạm (bắt buộc có lý do, HR không tự mở lại) và mở lại tin đã bị Admin đóng
3. Lịch sử thao tác và thống kê hệ thống (FR-A3)
- [x] Nhật ký ghi đủ các hành động ở `spec.md` mục 9; tra cứu theo người thực hiện, hành động, thời gian
- [x] Dashboard Admin: thẻ tổng quan, xu hướng 7 ngày, số đơn theo ngày, phân loại người dùng, hồ sơ theo trạng thái, top tin, tài khoản bị khóa
4. Quyền truy cập, khóa/mở khóa (FR-A4)
- [x] Gán/đổi vai trò; khóa và mở khóa tài khoản; tài khoản bị khóa không đăng nhập được, HR bị khóa thì tin bị ẩn
- [x] Admin không tự khóa mình, không tự hạ quyền, không khóa/hạ quyền Admin cuối cùng
- [ ] Ma trận quyền ở `spec.md` mục 5 được kiểm tra phía máy chủ cho Khách, Ứng viên, HR, Admin
- [x] Admin xem được hồ sơ nhưng không đổi được trạng thái, không tạo được lịch/ghi chú/tin
- [ ] `/admin/` Django dùng được khi phát triển với cùng ràng buộc email/`role`; không bắt buộc trong buổi demo

## F. Bảo mật và chất lượng
- [ ] Mọi view nghiệp vụ kiểm tra đăng nhập, vai trò và quyền sở hữu đối tượng phía máy chủ
- [ ] Form công khai không tạo được `ADMIN`; form Nhà tuyển dụng không có trường vai trò
- [ ] Người chưa đăng nhập không nộp hồ sơ, không tải CV, không vào trang quản lý; không có URL media công khai cho CV
- [ ] Form POST có CSRF; dữ liệu người dùng được escape trong template
- [ ] Thao tác nhiều bước (đăng ký HR, nộp hồ sơ, đổi trạng thái, đặt lịch, rút hồ sơ) chạy trong `transaction.atomic()`; lỗi ghi lịch sử thì rollback
- [x] Thông báo chỉ người nhận xem được; đếm chưa đọc đúng
- [ ] Trang lỗi 403/404/500 tiếng Việt; thông báo lỗi và thành công rõ ràng trên mọi form
- [ ] Giao diện responsive (điện thoại, máy tính bảng, máy tính)

## G. Kiểm thử và nộp bài
- [ ] Test tự động qua: phạm vi dữ liệu theo công ty, Tài khoản của tôi, Admin chỉ đọc hồ sơ, cảnh báo hạn/chỉ tiêu, chuyển trạng thái tin và hồ sơ (kể cả `WITHDRAWN`), giới hạn CV, gợi ý, lịch phỏng vấn, thông báo, nhật ký, corpus TF-IDF dùng chung, `changed_by`
- [ ] `create_demo_data` tạo đủ dữ liệu để trình diễn mọi màn hình; `--reset` hoạt động
- [ ] Kiểm thử thủ công đủ 3 vai trò và cập nhật `HUONG_DAN_KIEM_THU.md`
- [ ] `requirements.txt` đầy đủ; chạy thử thành công trên máy sạch: cài thư viện → `migrate` → `create_demo_data` → `runserver`
- [ ] Không triển khai AWS/cloud; sản phẩm giao nộp gồm web chạy cục bộ và một tệp báo cáo
- [ ] Có ảnh chụp minh chứng từng màn hình và sơ đồ quy trình tuyển dụng cho báo cáo
