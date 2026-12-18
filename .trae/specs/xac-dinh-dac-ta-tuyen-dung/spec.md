# Đặc Tả Kỹ Thuật: Xây dựng hệ thống quy trình tuyển dụng nhân sự (website tuyển dụng và quản lý hồ sơ ứng tuyển IT)

## Vì sao
Đề tài tập trung vào **quy trình tuyển dụng nhân sự** lĩnh vực IT, từ lúc doanh nghiệp đăng tin đến khi ứng viên trúng tuyển, và phải chạy được như một website hoàn chỉnh trên máy cá nhân:

> HR đăng tin → Ứng viên tìm việc, nộp CV → hệ thống chấm điểm CV-JD (TF-IDF) → HR sàng lọc trên Kanban → đặt lịch phỏng vấn → Ứng viên xác nhận hoặc đề nghị đổi lịch → HR ghi nhận đánh giá, cập nhật kết quả (trúng tuyển/từ chối) → mọi bên nhận thông báo; HR xem thống kê theo từng tin; Admin quản lý tài khoản, danh mục, giám sát dữ liệu và nhật ký thao tác.

Tài liệu này là căn cứ để viết code và viết báo cáo. Nó giữ nguyên các quy tắc kỹ thuật đã chốt ở phiên bản trước (email chuẩn hóa, kiểm tra CV, không gán điểm 0, chuyển trạng thái có kiểm soát, `changed_by`, bảo vệ tệp CV) và bổ sung đủ chức năng theo danh sách đề tài: 8 chức năng Ứng viên, 7 chức năng Nhà tuyển dụng, 4 chức năng Quản trị viên.

## Phạm vi triển khai

### Chức năng bắt buộc
**Ứng viên (8):**
1. Đăng ký, đăng nhập và quản lý tài khoản cá nhân.
2. Cập nhật hồ sơ, kinh nghiệm, học vấn và kỹ năng chuyên môn.
3. Tạo và quản lý nhiều CV ứng tuyển.
4. Tìm kiếm, lọc và xem chi tiết công việc IT.
5. Nhận gợi ý việc làm phù hợp.
6. Nộp CV, theo dõi trạng thái hồ sơ ứng tuyển.
7. Xem lịch phỏng vấn, xác nhận hoặc đề nghị thay đổi lịch.
8. Nhận thông báo về tiến độ và kết quả tuyển dụng.

**Nhà tuyển dụng (7):**
1. Quản lý thông tin doanh nghiệp và tài khoản tuyển dụng.
2. Đăng, chỉnh sửa và quản lý tin tuyển dụng.
3. Theo dõi số lượng ứng viên, chỉ tiêu và thời hạn tuyển dụng.
4. Tiếp nhận, xem CV và đánh giá hồ sơ ứng viên.
5. Quản lý các trạng thái sàng lọc, phỏng vấn và trúng tuyển.
6. Tạo lịch phỏng vấn, ghi chú và cập nhật kết quả.
7. Xem thống kê hiệu quả tuyển dụng theo từng công việc.

**Quản trị viên (4):**
1. Quản lý tài khoản ứng viên và nhà tuyển dụng.
2. Quản lý danh mục, dữ liệu và hoạt động tuyển dụng.
3. Theo dõi lịch sử thao tác và thống kê toàn hệ thống.
4. Quản lý quyền truy cập, khóa và mở khóa tài khoản.

**Kỹ thuật dùng chung:** trích xuất CV PDF/DOCX; chấm điểm CV-JD bằng TF-IDF + Cosine Similarity, tính lại khi có CV mới, hồ sơ bị rút hoặc JD đổi; thông báo trong hệ thống; nhật ký thao tác.

### Chức năng tùy chọn (chỉ làm khi đã xong toàn bộ phần bắt buộc)
- Ảnh poster JD do HR tải lên thủ công (trường `poster_image`).
- Nút “Chấm lại” thủ công cho một tin; hiển thị từ khóa nổi bật của CV so với JD.
- Xuất thống kê ra CSV.
- Quên mật khẩu (hiển thị link đặt lại trên console, không gửi email).
- Chép Bootstrap, Chart.js, SortableJS vào `static/` để chạy offline.

### Ngoài phạm vi (đã chủ động loại)
- Lưu việc làm, báo cáo tin, trang “Khám phá doanh nghiệp”, xác minh doanh nghiệp, kiểm duyệt tin trước khi đăng, lượt xem tin, nộp lại hồ sơ đã rút.
- Gửi email/SMS, chatbot, OCR nâng cao, AI sinh ngôn ngữ, tự động sinh poster JD.
- Triển khai AWS/cloud, Docker, CI/CD. Sản phẩm giao nộp là web chạy cục bộ kèm một tệp báo cáo.
- Nhiều HR trong một công ty, nhiều chi nhánh, phê duyệt nhiều tầng, tích hợp lịch ngoài hoặc phòng họp trực tuyến.
- Thuật toán xếp hạng ngoài TF-IDF + Cosine Similarity; thư viện đọc PDF ngoài `pdfminer.six`.

### Công nghệ đã chốt
- Python 3.10+, Django 4.2, SQLite, template Django.
- HTML, CSS, Bootstrap 5; giao diện tiếng Việt, responsive; `LANGUAGE_CODE = "vi"`, `TIME_ZONE = "Asia/Ho_Chi_Minh"`.
- Django Authentication; custom user kế thừa `AbstractUser`.
- scikit-learn (TF-IDF, Cosine Similarity); `pdfminer.six`; `python-docx`; `Pillow` (chỉ khi làm poster tùy chọn).
- SortableJS (Kanban) và Chart.js (biểu đồ).
- Không dùng Django REST Framework; cập nhật bất đồng bộ bằng Django view trả JSON.
- `django.contrib.admin` tại `/admin/` chỉ phục vụ phát triển.

## Hiện trạng mã nguồn và việc cần chỉnh

Repo hiện có 4 app (`accounts`, `jobs`, `applications`, `dashboard`) với các phần lõi đã chạy. Để bám đặc tả này cần:

| Hiện trạng | Cần đổi |
|---|---|
| `Application` lưu trực tiếp `cv_file`, `cv_original_name`, `cv_text` | Chuyển sang `CandidateCV` (ứng viên có nhiều CV); `Application.cv` là ForeignKey |
| `JobPost.created_by` nhận `ADMIN` hoặc `HR`; `JobPost` không có công ty | Chỉ `HR` tạo tin; thêm `company`, `category`, lương, cấp bậc, chỉ tiêu…; trạng thái `DRAFT/OPEN/CLOSED` giữ nguyên |
| HR và Admin đều xem/đổi trạng thái mọi hồ sơ | HR chỉ thao tác dữ liệu **công ty mình**; Admin chỉ **xem** hồ sơ (bỏ quyền đổi trạng thái, khôi phục, ghi chú của Admin) |
| `InterviewNote.created_by` nhận `ADMIN`/`HR` | Chỉ `HR` của công ty sở hữu tin |
| Trạng thái hồ sơ: 5 giá trị | Thêm `WITHDRAWN` và `HIRED` (Kanban 6 cột, không có `WITHDRAWN`) |
| Chỉ có form đăng ký Ứng viên; Ứng viên phải đăng nhập mới xem việc làm | Thêm form đăng ký Nhà tuyển dụng; trang việc làm công khai |
| Chưa có hồ sơ cá nhân, nhiều CV, công ty, danh mục, lịch phỏng vấn, thông báo, nhật ký, trang tài khoản | Thêm theo mục 4, 6, 8, 9 |
| `dashboard` chung | Tách dashboard HR (theo công ty) và Admin (toàn hệ thống) |

Vì đồ án chưa phát hành, được phép **xóa `db.sqlite3` và các migration cũ rồi tạo lại**, sau đó chạy `python manage.py create_demo_data --reset`.

## 1. Yêu cầu chức năng theo vai trò

### Bảng đối chiếu chức năng đề tài → mã yêu cầu

| Vai trò | Chức năng theo đề tài | Mã |
|---|---|---|
| Ứng viên | Đăng ký, đăng nhập và quản lý tài khoản cá nhân | FR-C1 |
| Ứng viên | Cập nhật hồ sơ, kinh nghiệm, học vấn và kỹ năng chuyên môn | FR-C2 |
| Ứng viên | Tạo và quản lý nhiều CV ứng tuyển | FR-C3 |
| Ứng viên | Tìm kiếm, lọc và xem chi tiết công việc IT | FR-C4 |
| Ứng viên | Nhận gợi ý việc làm phù hợp | FR-C5 |
| Ứng viên | Nộp CV, theo dõi trạng thái hồ sơ ứng tuyển | FR-C6 |
| Ứng viên | Xem lịch phỏng vấn, xác nhận hoặc đề nghị thay đổi lịch | FR-C7 |
| Ứng viên | Nhận thông báo về tiến độ và kết quả tuyển dụng | FR-C8 |
| Nhà tuyển dụng | Quản lý thông tin doanh nghiệp và tài khoản tuyển dụng | FR-H1 |
| Nhà tuyển dụng | Đăng, chỉnh sửa và quản lý tin tuyển dụng | FR-H2 |
| Nhà tuyển dụng | Theo dõi số lượng ứng viên, chỉ tiêu và thời hạn tuyển dụng | FR-H3 |
| Nhà tuyển dụng | Tiếp nhận, xem CV và đánh giá hồ sơ ứng viên | FR-H4 |
| Nhà tuyển dụng | Quản lý các trạng thái sàng lọc, phỏng vấn và trúng tuyển | FR-H5 |
| Nhà tuyển dụng | Tạo lịch phỏng vấn, ghi chú và cập nhật kết quả | FR-H6 |
| Nhà tuyển dụng | Xem thống kê hiệu quả tuyển dụng theo từng công việc | FR-H7 |
| Quản trị viên | Quản lý tài khoản ứng viên và nhà tuyển dụng | FR-A1 |
| Quản trị viên | Quản lý danh mục, dữ liệu và hoạt động tuyển dụng | FR-A2 |
| Quản trị viên | Theo dõi lịch sử thao tác và thống kê toàn hệ thống | FR-A3 |
| Quản trị viên | Quản lý quyền truy cập, khóa và mở khóa tài khoản | FR-A4 |

## ADDED Requirements

### Nhóm Ứng viên (CANDIDATE)

### Requirement: FR-C1 Đăng ký, đăng nhập và quản lý tài khoản cá nhân
Hệ thống SHALL cho phép Ứng viên tự đăng ký, đăng nhập, đăng xuất, và quản lý tài khoản tại `/tai-khoan/`: sửa họ tên, số điện thoại, email; đổi mật khẩu bằng `PasswordChangeView` (nhập mật khẩu hiện tại, mật khẩu mới qua `AUTH_PASSWORD_VALIDATORS`). `username` không đổi được. Email mới được chuẩn hóa và kiểm tra unique như khi đăng ký.

#### Scenario: Đăng ký thành công
- **WHEN** Ứng viên nhập form đăng ký hợp lệ
- **THEN** hệ thống tạo tài khoản `CANDIDATE` và `CandidateProfile` rỗng, thông báo thành công, chuyển tới trang đăng nhập, không tự đăng nhập

#### Scenario: Đổi email trùng
- **WHEN** Ứng viên đổi email thành giá trị chỉ khác hoa/thường hoặc khoảng trắng so với email của tài khoản khác
- **THEN** hệ thống từ chối và giữ email cũ

#### Scenario: Đổi mật khẩu
- **WHEN** Ứng viên nhập đúng mật khẩu hiện tại và mật khẩu mới hợp lệ
- **THEN** hệ thống đổi mật khẩu bằng cơ chế Django và giữ phiên đăng nhập (`update_session_auth_hash`)

### Requirement: FR-C2 Cập nhật hồ sơ, kinh nghiệm, học vấn và kỹ năng chuyên môn
Hệ thống SHALL cho phép Ứng viên cập nhật `CandidateProfile`: học vấn, kinh nghiệm, số năm kinh nghiệm, kỹ năng chuyên môn IT (phân tách bằng dấu phẩy), vị trí mong muốn, mức lương mong muốn, khu vực sinh sống, hình thức làm việc, ngành nghề và địa điểm ưu tiên. Dữ liệu này dùng để gợi ý việc làm (FR-C5) và HR xem được khi đánh giá hồ sơ (FR-H4).

### Requirement: FR-C3 Tạo và quản lý nhiều CV ứng tuyển
Hệ thống SHALL cho phép Ứng viên tải lên tối đa **5 CV**, đặt tên từng CV, đặt một CV mặc định, tải xuống và xóa CV. CV không sửa nội dung sau khi tải (muốn đổi thì tải CV mới). CV đã dùng trong ít nhất một hồ sơ ứng tuyển SHALL NOT bị xóa.

#### Scenario: Tải CV thứ 6
- **WHEN** Ứng viên đã có 5 CV tải thêm CV mới
- **THEN** hệ thống từ chối và yêu cầu xóa bớt một CV chưa dùng

### Requirement: FR-C4 Tìm kiếm, lọc và xem chi tiết công việc IT
Hệ thống SHALL cho phép mọi người (kể cả chưa đăng nhập) tìm việc theo từ khóa (vị trí, công nghệ, tên công ty), lọc theo danh mục IT, địa điểm, hình thức làm việc, cấp bậc, loại hợp đồng, khoảng lương; sắp xếp theo mới nhất, lương, hạn nộp; phân trang 10 tin/trang. Chỉ hiển thị tin `OPEN`, chưa hết hạn, do HR còn hoạt động (`is_active`) đăng, chưa bị Admin đóng.

#### Scenario: Xem chi tiết tin
- **WHEN** một người mở chi tiết tin hợp lệ
- **THEN** hệ thống hiển thị mô tả, yêu cầu, quyền lợi, địa điểm, hạn nộp, cấp bậc, kinh nghiệm, chỉ tiêu, hình thức, thông tin công ty và cảnh báo không nộp phí tuyển dụng; người không phải Ứng viên thấy nút nộp bị vô hiệu hóa kèm chú thích “Dành cho ứng viên”

### Requirement: FR-C5 Nhận gợi ý việc làm phù hợp
Hệ thống SHALL gợi ý tối đa 10 việc làm theo công thức ở mục 6.6 dựa trên hồ sơ (danh mục, địa điểm, hình thức, kỹ năng ưu tiên); gắn nhãn “Phù hợp sở thích” khi khớp danh mục, địa điểm hoặc vị trí mong muốn; không gợi ý tin đã nộp. Hồ sơ trống thì hiển thị tin mới nhất, không gắn nhãn.

### Requirement: FR-C6 Nộp CV và theo dõi trạng thái hồ sơ ứng tuyển
Hệ thống SHALL cho phép Ứng viên chọn một CV của mình để nộp vào tin đang mở, theo dõi trạng thái và lịch sử trạng thái từng hồ sơ, và **rút hồ sơ** khi trạng thái là `APPLIED` hoặc `REVIEWING`.

#### Scenario: Nộp hồ sơ hợp lệ
- **WHEN** Ứng viên chọn CV của mình và nộp vào tin còn mở, chưa quá hạn, chưa nộp trước đó
- **THEN** hệ thống tạo `Application` `APPLIED`, ghi lịch sử với `changed_by` là chính Ứng viên, thông báo HR, rồi chạy pipeline chấm điểm

#### Scenario: Xem trạng thái hồ sơ
- **WHEN** Ứng viên mở danh sách hồ sơ đã ứng tuyển
- **THEN** hệ thống chỉ trả hồ sơ của chính Ứng viên (lọc phía máy chủ), kèm trạng thái, thời gian nộp, thời gian cập nhật gần nhất

#### Scenario: Rút hồ sơ
- **WHEN** Ứng viên xác nhận rút hồ sơ đang `APPLIED` hoặc `REVIEWING`
- **THEN** hệ thống chuyển `WITHDRAWN`, ghi lịch sử, hủy lịch phỏng vấn đang hoạt động (nếu có), thông báo HR, loại hồ sơ khỏi Kanban và xếp hạng; Ứng viên không nộp lại được vào tin đó

### Requirement: FR-C7 Xem lịch phỏng vấn, xác nhận hoặc đề nghị thay đổi lịch
Hệ thống SHALL cho phép Ứng viên xem lịch phỏng vấn của mình (vòng, thời gian, thời lượng, hình thức, địa điểm/liên kết, trạng thái), **xác nhận** lịch, hoặc **đề nghị thay đổi** kèm giờ đề xuất và lý do (tối đa 2 lần mỗi lịch).

#### Scenario: Đề nghị đổi lịch
- **WHEN** Ứng viên gửi giờ đề xuất ở tương lai kèm lý do cho lịch `PROPOSED` hoặc `CONFIRMED`
- **THEN** lịch chuyển `RESCHEDULE_REQUESTED` và HR nhận thông báo; HR chấp nhận, đề xuất giờ khác hoặc hủy

### Requirement: FR-C8 Nhận thông báo về tiến độ và kết quả tuyển dụng
Hệ thống SHALL gửi thông báo trong hệ thống cho Ứng viên khi trạng thái hồ sơ đổi (sàng lọc, phỏng vấn, trúng tuyển, từ chối, khôi phục), khi có lịch phỏng vấn mới, đổi hoặc hủy. Ứng viên xem qua biểu tượng chuông và trang `/thong-bao/`, chỉ thấy thông báo của chính mình.

### Nhóm Nhà tuyển dụng (HR)

### Requirement: FR-H1 Quản lý thông tin doanh nghiệp và tài khoản tuyển dụng
Hệ thống SHALL cho phép HR đăng ký tài khoản kèm thông tin công ty (tên, mã số thuế, địa chỉ, thành phố, website, mô tả, email liên hệ), chỉnh sửa thông tin công ty tại `/quan-ly/cong-ty/`, và quản lý tài khoản tuyển dụng của mình tại `/tai-khoan/` (họ tên, số điện thoại, email, đổi mật khẩu). Mỗi HR thuộc đúng một `Company`.

### Requirement: FR-H2 Đăng, chỉnh sửa và quản lý tin tuyển dụng
Hệ thống SHALL cho phép HR tạo, sửa, xem chi tiết, lưu nháp, **đăng** (`DRAFT` → `OPEN`), đóng, mở lại tin; chọn danh mục IT, cấp bậc, kinh nghiệm, hình thức làm việc, mức lương, chỉ tiêu, hạn nộp.

#### Scenario: Đăng tin
- **WHEN** HR bấm Đăng trên tin `DRAFT` có đủ trường bắt buộc và hạn nộp không nằm trong quá khứ
- **THEN** tin chuyển `OPEN` và hiển thị cho Ứng viên

#### Scenario: Đóng tin
- **WHEN** HR đóng tin `OPEN`
- **THEN** Ứng viên không nộp mới được; hồ sơ đã nộp vẫn được xử lý bình thường

### Requirement: FR-H3 Theo dõi số lượng ứng viên, chỉ tiêu và thời hạn tuyển dụng
Hệ thống SHALL hiển thị cho HR, trên danh sách tin, chi tiết tin và dashboard: số hồ sơ đã nhận (không tính `WITHDRAWN`), **chỉ tiêu** (`headcount`), số hồ sơ đã tới bước đề nghị nhận việc (`OFFERED` hoặc `HIRED`) so với chỉ tiêu (ví dụ 2/5), **hạn nộp** và số ngày còn lại; đánh dấu tin sắp hết hạn (còn ≤ 3 ngày), đã hết hạn và đã đủ chỉ tiêu. Đủ chỉ tiêu chỉ là cảnh báo, không tự đóng tin.

### Requirement: FR-H4 Tiếp nhận, xem CV và đánh giá hồ sơ ứng viên
Hệ thống SHALL cho phép HR xem danh sách hồ sơ thuộc tin của **công ty mình**, lọc theo trạng thái và trạng thái chấm điểm, tìm theo tên; xem CV (qua view có kiểm tra quyền), nội dung trích xuất, điểm CV-JD, thứ hạng, hồ sơ cá nhân của Ứng viên (học vấn, kinh nghiệm, kỹ năng), lịch sử trạng thái; thêm ghi chú đánh giá (FR-H6).

#### Scenario: HR truy cập dữ liệu công ty khác
- **WHEN** HR gọi URL tin/hồ sơ/CV/Kanban của công ty khác theo `id`
- **THEN** hệ thống trả 404, không lộ dữ liệu

### Requirement: FR-H5 Quản lý các trạng thái sàng lọc, phỏng vấn và trúng tuyển
Hệ thống SHALL cung cấp Kanban 6 cột và chuyển trạng thái có kiểm soát theo mục 8: **sàng lọc** (`APPLIED` → `REVIEWING`), **phỏng vấn** (`INTERVIEW`), **đề nghị nhận việc** (`OFFERED`), **đã nhận việc** (`HIRED`), từ chối (`REJECTED`) và khôi phục hồ sơ bị từ chối nhầm. Chỉ HR của công ty sở hữu tin được đổi trạng thái.

### Requirement: FR-H6 Tạo lịch phỏng vấn, ghi chú và cập nhật kết quả
Hệ thống SHALL cho phép HR tạo lịch phỏng vấn (vòng, thời gian, thời lượng, Online/Offline, địa điểm hoặc liên kết), xử lý đề nghị đổi lịch, hủy lịch, đánh dấu hoàn thành; thêm ghi chú với kết quả đánh giá `SUITABLE`/`NOT_SUITABLE`/`CONSIDERING` và tùy chọn hiển thị cho Ứng viên; cập nhật kết quả tuyển dụng bằng cách chuyển hồ sơ sang `OFFERED`, `HIRED` hoặc `REJECTED` (lý do ghi vào lịch sử).

### Requirement: FR-H7 Xem thống kê hiệu quả tuyển dụng theo từng công việc
Hệ thống SHALL hiển thị cho HR, theo từng tin: số hồ sơ, phân bố trạng thái (phễu `APPLIED → REVIEWING → INTERVIEW → OFFERED → HIRED`), tiến độ chỉ tiêu, điểm CV-JD trung bình (chỉ `SCORED`), tỷ lệ đề nghị nhận việc (`OFFERED`+`HIRED`), số ngày còn lại; kèm biểu đồ so sánh giữa các tin của công ty.

### Nhóm Quản trị viên (ADMIN)

### Requirement: FR-A1 Quản lý tài khoản ứng viên và nhà tuyển dụng
Hệ thống SHALL cho phép Admin xem, tìm kiếm (tên, email, username), lọc theo vai trò và trạng thái, xem chi tiết (kèm công ty với HR, số hồ sơ với Ứng viên), tạo tài khoản `HR`/`ADMIN`, chỉnh sửa thông tin cơ bản của tài khoản `CANDIDATE` và `HR`.

#### Scenario: Admin tạo tài khoản HR
- **WHEN** Admin nhập thông tin người dùng và công ty hợp lệ, chọn vai trò `HR`
- **THEN** hệ thống chuẩn hóa email, kiểm tra trùng, tạo `User` và `Company` trong một giao dịch, ghi `AuditLog`

#### Scenario: Email trùng sau chuẩn hóa
- **WHEN** Admin hoặc form đăng ký gửi email chỉ khác hoa/thường hoặc khoảng trắng so với email đã có
- **THEN** hệ thống từ chối; không ngoại lệ cho tài khoản demo hay seed

### Requirement: FR-A2 Quản lý danh mục, dữ liệu và hoạt động tuyển dụng
Hệ thống SHALL cho phép Admin:
- **Danh mục:** thêm, sửa, ẩn `JobCategory` (không xóa danh mục đã có tin).
- **Dữ liệu:** xem toàn bộ tin tuyển dụng và hồ sơ ứng tuyển (hồ sơ chỉ đọc), tìm kiếm và lọc theo công ty, trạng thái, danh mục.
- **Hoạt động tuyển dụng:** đóng tin vi phạm (kèm lý do, HR không tự mở lại được) và mở lại tin đã bị Admin đóng.

### Requirement: FR-A3 Theo dõi lịch sử thao tác và thống kê toàn hệ thống
Hệ thống SHALL cho phép Admin tra cứu `AuditLog` (lọc theo người thực hiện, hành động, khoảng thời gian) và xem dashboard toàn hệ thống: tổng người dùng, tin, đơn ứng tuyển; xu hướng ứng tuyển 7 ngày; số đơn theo ngày; phân loại người dùng; top tin thu hút nhất; hồ sơ theo trạng thái; số tài khoản bị khóa.

### Requirement: FR-A4 Quản lý quyền truy cập, khóa và mở khóa tài khoản
Hệ thống SHALL cho phép Admin gán và đổi vai trò (`ADMIN`, `HR`, `CANDIDATE`) và khóa/mở khóa tài khoản (`is_active`). Tài khoản bị khóa không đăng nhập được; nếu là HR thì tin của họ bị ẩn khỏi Ứng viên. Hệ thống SHALL NOT cho Admin tự khóa mình, tự hạ vai trò của mình, hoặc khóa/hạ quyền Admin cuối cùng. Ma trận quyền ở mục 5 là cơ sở kiểm tra phía máy chủ.

#### Scenario: Admin khóa tài khoản
- **WHEN** Admin khóa một tài khoản
- **THEN** người dùng đó không đăng nhập được, phiên hiện có mất hiệu lực ở lần yêu cầu kế tiếp, và hệ thống ghi `AuditLog` (`USER_LOCKED`)

## 2. Yêu cầu phi chức năng

### Requirement: Bảo mật xác thực và phân quyền
Hệ thống SHALL dùng Django Authentication và custom user kế thừa `AbstractUser`; mật khẩu chỉ băm bằng cơ chế Django (`create_user`, `set_password`, `authenticate`) và qua `AUTH_PASSWORD_VALIDATORS`. Hệ thống SHALL NOT tự băm mật khẩu hay tự quản lý session.

Mọi view nghiệp vụ SHALL kiểm tra đăng nhập, vai trò **và quyền sở hữu đối tượng** phía máy chủ (Ứng viên → dữ liệu của mình; HR → dữ liệu của công ty mình; Admin → toàn bộ nhưng chỉ đọc với hồ sơ). Ẩn nút trên giao diện không được coi là phân quyền. Mọi form POST SHALL có CSRF; dữ liệu người dùng nhập SHALL được Django template tự escape (không dùng `|safe` với dữ liệu người dùng). Với đối tượng của người khác, ưu tiên trả 404 để không lộ sự tồn tại.

### Requirement: Kiểm tra tệp CV
Áp dụng cho CV tải lên trong `CandidateCV`. Hệ thống SHALL chỉ chấp nhận `pdf` hoặc `docx`, tối đa **5 MB**; kiểm tra phía máy chủ theo thứ tự:
1. Dung lượng ≤ 5 MB, không rỗng.
2. Phần mở rộng `.pdf` hoặc `.docx` (không phân biệt hoa thường).
3. Nội dung thật: PDF bắt đầu bằng `%PDF`; DOCX là ZIP hợp lệ (`PK`) chứa `[Content_Types].xml` và thư mục `word/`.
4. `content_type`: PDF → `application/pdf`; DOCX → `application/vnd.openxmlformats-officedocument.wordprocessingml.document`; `application/octet-stream` hoặc rỗng vẫn chấp nhận nếu bước 2–3 đã xác minh; MIME khác hoặc lệch loại thì từ chối.

Hệ thống SHALL NOT chỉ tin `content_type` của trình duyệt. Tên tệp trên đĩa SHALL NOT dùng tên gốc (dùng UUID); tên gốc lưu ở `original_name` để hiển thị.

#### Scenario: CV hợp lệ nhưng không trích xuất được chữ
- **WHEN** tệp đúng định dạng nhưng không đọc được văn bản hoặc dưới 100 ký tự sau chuẩn hóa
- **THEN** CV vẫn lưu được; hồ sơ nộp bằng CV đó có `scoring_status` là `EXTRACTION_FAILED` hoặc `INSUFFICIENT_TEXT`, `similarity_score = NULL`, `ranking_position = NULL`

### Requirement: Bảo vệ tệp CV khi tải xuống
Hệ thống SHALL không để URL media công khai cho phép tải CV. Việc xem/tải CV SHALL qua view đã đăng nhập: Ứng viên chỉ CV của mình; HR chỉ CV nộp vào tin của công ty mình; Admin được xem. (Ảnh poster, nếu có, là tài nguyên công khai.)

### Requirement: Khả năng chạy trên máy tính cá nhân
Hệ thống SHALL chạy trên một máy với Python, Django, SQLite sau các bước: cài `requirements.txt`, `migrate`, `create_demo_data`, `runserver`. Không phụ thuộc dịch vụ ngoài, trừ việc tải Bootstrap/Chart.js/SortableJS qua CDN (có thể chép vào `static/`).

### Requirement: Hiệu năng và khả năng bảo trì
- Danh sách lớn phân trang; truy vấn dùng `select_related`/`prefetch_related` để tránh N+1.
- Mỗi app có `models`, `views`, `forms`, `services` tách biệt; logic chuyển trạng thái, chấm điểm, gợi ý, thông báo, nhật ký nằm ở `services.py`, không nằm trong template hay signal.
- Thao tác nhiều bước (đăng ký HR, nộp hồ sơ, đổi trạng thái, đặt lịch, rút hồ sơ) chạy trong `transaction.atomic()`.
- Có trang lỗi 403/404/500 tiếng Việt.

## 3. Danh sách màn hình và đường dẫn

Các đường dẫn đã có trong mã (`/viec-lam/`, `/accounts/...`, `/applications/...`, `/quan-ly/tin-tuyen-dung/...`, `/dashboard/`) được giữ nguyên; đường dẫn mới đặt theo cùng phong cách tiếng Việt không dấu.

### Công khai (không cần đăng nhập)
| Màn hình | URL | Chức năng |
|---|---|---|
| Trang chủ | `/` | Hero tìm việc, bộ lọc nhanh theo địa điểm, danh sách việc làm mới; Ứng viên đã đăng nhập thấy thêm khối “Gợi ý cho bạn” |
| Danh sách việc làm | `/viec-lam/` | Tìm kiếm, lọc, sắp xếp, phân trang |
| Chi tiết việc làm | `/viec-lam/<id>/` | JD, thông tin chung, thông tin công ty, nút Nộp hồ sơ, cảnh báo phí tuyển dụng |
| Đăng ký Ứng viên | `/accounts/dang-ky/` | Tạo `CANDIDATE`, thông báo rồi chuyển đăng nhập |
| Đăng ký Nhà tuyển dụng | `/accounts/dang-ky-nha-tuyen-dung/` | Tạo `HR` + `Company` |
| Đăng nhập / Đăng xuất | `/accounts/dang-nhap/`, `/accounts/dang-xuat/` | Điều hướng theo vai trò |

### Mọi vai trò đã đăng nhập
| Màn hình | URL | Chức năng |
|---|---|---|
| Tài khoản của tôi | `/tai-khoan/` | Sửa họ tên, số điện thoại, email |
| Đổi mật khẩu | `/tai-khoan/doi-mat-khau/` | `PasswordChangeView` |
| Thông báo | `/thong-bao/` | Danh sách, đánh dấu đã đọc (chuông trên navbar có số chưa đọc) |

### Ứng viên
| Màn hình | URL | Chức năng |
|---|---|---|
| Hồ sơ cá nhân | `/ung-vien/ho-so/` | Thẻ tóm tắt + form `CandidateProfile` |
| Quản lý CV | `/ung-vien/cv/` | Danh sách; tải lên (`/ung-vien/cv/tai-len/`), đặt mặc định (`<id>/mac-dinh/`), tải xuống (`<id>/tai-xuong/`), xóa (`<id>/xoa/`) |
| Việc làm gợi ý | `/ung-vien/viec-lam-goi-y/` | Danh sách gợi ý kèm nhãn phù hợp |
| Nộp hồ sơ | `/applications/nop-ho-so/<job_id>/` | Chọn CV rồi gửi |
| Hồ sơ đã ứng tuyển | `/applications/ho-so-cua-toi/` | Trạng thái, thời gian, nút Rút hồ sơ (`/applications/<id>/rut/`) |
| Lịch phỏng vấn | `/ung-vien/lich-phong-van/` | Danh sách; xác nhận (`<sid>/xac-nhan/`), đề nghị đổi (`<sid>/de-nghi-doi/`) |

### Nhà tuyển dụng
| Màn hình | URL | Chức năng |
|---|---|---|
| Thông tin doanh nghiệp | `/quan-ly/cong-ty/` | Xem/sửa công ty |
| Danh sách tin | `/quan-ly/tin-tuyen-dung/` | Lọc theo trạng thái; số hồ sơ, chỉ tiêu, hạn, cảnh báo |
| Tạo/Sửa tin | `/quan-ly/tin-tuyen-dung/tao/`, `.../<id>/sua/` | Form JD; nút Lưu nháp / Đăng |
| Đăng/Đóng/Mở lại tin | `.../<id>/dang/`, `.../<id>/dong/`, `.../<id>/mo-lai/` | POST đổi trạng thái tin |
| Chi tiết tin | `/quan-ly/tin-tuyen-dung/<id>/` | JD, khối hiệu quả tuyển dụng, danh sách hồ sơ kèm điểm/thứ hạng |
| Danh sách hồ sơ | `/applications/` | Mọi hồ sơ của công ty; lọc theo tin/trạng thái/trạng thái chấm |
| Chi tiết hồ sơ | `/applications/<id>/` | Ứng viên, CV, điểm, lịch sử, ghi chú, lịch phỏng vấn |
| Kanban | `/applications/kanban/<job_id>/` | 6 cột kéo thả (POST `/applications/cap-nhat-trang-thai/`) |
| Khôi phục, ghi chú | `/applications/<id>/khoi-phuc/`, `/applications/<id>/ghi-chu/` | Thao tác riêng |
| Lịch phỏng vấn | `/applications/<id>/lich-phong-van/` (tạo), `/applications/lich-phong-van/<sid>/` (xử lý đề nghị, hủy, hoàn thành) | Quản lý lịch |
| Dashboard HR | `/dashboard/` | Thống kê theo công ty |

### Quản trị viên
| Màn hình | URL | Chức năng |
|---|---|---|
| Quản lý người dùng | `/accounts/nguoi-dung/` | Danh sách, tìm kiếm, lọc, tạo, sửa, đổi vai trò, khóa/mở |
| Chi tiết người dùng | `/accounts/nguoi-dung/<id>/` | Thông tin, công ty (HR), số hồ sơ (Ứng viên) |
| Danh mục ngành nghề | `/quan-tri/danh-muc/` | CRUD `JobCategory` |
| Quản lý tin tuyển dụng | `/quan-tri/tin-tuyen-dung/` | Xem toàn hệ thống, lọc; đóng/mở lại tin |
| Hồ sơ ứng tuyển (chỉ đọc) | `/quan-tri/ho-so/` | Xem, lọc; không có nút đổi trạng thái |
| Nhật ký thao tác | `/quan-tri/nhat-ky/` | Tra cứu `AuditLog` |
| Tổng quan hệ thống | `/dashboard/` | Số liệu và biểu đồ toàn hệ thống |

## 4. Thiết kế cơ sở dữ liệu (12 bảng)

### Nguyên tắc chung
- SQLite; khóa chính `BigAutoField`; thời gian `DateTimeField`; trạng thái dùng `CharField` + `choices` (`TextChoices`).
- ForeignKey đặt tên theo đối tượng (`created_by`, `job_post`, `candidate`), không gắn `_id`; mọi ForeignKey tới user dùng `settings.AUTH_USER_MODEL`; `on_delete` chỉ định rõ.
- `AUTH_USER_MODEL = "accounts.User"` giữ nguyên.
- Tệp tải lên lưu dưới `media/`, tên tệp ngẫu nhiên (UUID).
- Phân bổ app: `accounts` (`User`, `CandidateProfile`, `CandidateCV`, `Company`), `jobs` (`JobCategory`, `JobPost`), `applications` (`Application`, `ApplicationStatusHistory`, `InterviewNote`, `InterviewSchedule`), `notifications` (`Notification`, `AuditLog`), `dashboard` (không có model).

### Sơ đồ quan hệ
```text
User 1──1 CandidateProfile          User(HR) 1──1 Company
User(Candidate) 1──N CandidateCV    Company 1──N JobPost
User(Candidate) 1──N Application    JobCategory 1──N JobPost
JobPost 1──N Application            CandidateCV 1──N Application
Application 1──N ApplicationStatusHistory
Application 1──N InterviewNote
Application 1──N InterviewSchedule
User 1──N Notification              User 1──N AuditLog (actor)
```

### Các giá trị `choices` dùng chung
| Tên | Giá trị (mã → nhãn hiển thị) |
|---|---|
| `User.Role` | `ADMIN` Quản trị, `HR` Nhà tuyển dụng, `CANDIDATE` Ứng viên |
| `JobPost.Status` | `DRAFT` Nháp, `OPEN` Đang tuyển, `CLOSED` Đã đóng |
| `JobPost.EmploymentType` | `FULL_TIME` Toàn thời gian, `PART_TIME` Bán thời gian, `INTERN` Thực tập, `FREELANCE` Freelance |
| `WorkMode` | `ONSITE` Tại văn phòng, `HYBRID` Kết hợp, `REMOTE` Làm từ xa |
| `JobPost.Level` | `INTERN` Thực tập sinh, `FRESHER` Fresher, `JUNIOR` Junior, `MIDDLE` Middle, `SENIOR` Senior, `LEAD` Trưởng nhóm |
| `Application.Status` | `APPLIED` Mới ứng tuyển, `REVIEWING` Đang xem xét, `INTERVIEW` Phỏng vấn, `OFFERED` Đề nghị nhận việc, `HIRED` Đã nhận việc, `REJECTED` Đã từ chối, `WITHDRAWN` Đã rút |
| `Application.ScoringStatus` | `PENDING` Chờ chấm, `SCORED` Đã chấm, `EXTRACTION_FAILED` Không đọc được CV, `INSUFFICIENT_TEXT` CV quá ít chữ, `SCORING_FAILED` Lỗi chấm điểm |
| `CandidateCV.ExtractionStatus` | `PENDING`, `OK`, `EXTRACTION_FAILED`, `INSUFFICIENT_TEXT` |
| `InterviewNote.FeedbackResult` | `SUITABLE` Phù hợp, `NOT_SUITABLE` Không phù hợp, `CONSIDERING` Đang xem xét |
| `InterviewSchedule.Mode` | `ONLINE`, `OFFLINE` |
| `InterviewSchedule.Status` | `PROPOSED` Chờ xác nhận, `CONFIRMED` Đã xác nhận, `RESCHEDULE_REQUESTED` Đề nghị đổi lịch, `CANCELLED` Đã hủy, `COMPLETED` Đã hoàn thành |

### Bảng `User` (app `accounts`) — giữ nguyên
| Trường | Kiểu | Ràng buộc |
|---|---|---|
| `username` | CharField(150) | Unique, Not Null |
| `email` | EmailField(254) | Unique, Not Null; chuẩn hóa trước khi lưu và kiểm tra trùng |
| `password` | CharField(128) | Hash do Django |
| `full_name` | CharField(150) | Not Null |
| `role` | CharField(20) | `User.Role`; Not Null |
| `phone` | CharField(20) | Null, Blank; nếu có thì 9–11 chữ số |
| `is_active`, `date_joined`, `last_login`, `is_staff`, `is_superuser` | của `AbstractUser` | |

Chuẩn hóa email (đăng ký, Admin đồ án, `/admin/`, seed; không ngoại lệ): cắt khoảng trắng, chữ thường, kiểm tra định dạng rồi mới kiểm tra unique trên giá trị chuẩn hóa; unique ở CSDL. Không dùng `is_superuser` thay cho `role = ADMIN` trên website; `is_staff` chỉ để vào `/admin/`.

### Bảng `CandidateProfile` (app `accounts`)
| Trường | Kiểu | Ràng buộc |
|---|---|---|
| `user` | OneToOneField(User) | `CASCADE`; chỉ `CANDIDATE`; `related_name="profile"` |
| `desired_position` | CharField(150) | Blank |
| `education` | CharField(255) | Blank |
| `experience` | TextField | Blank |
| `experience_years` | PositiveSmallIntegerField | Null, 0–50 |
| `expected_salary` | CharField(100) | Blank (ví dụ “15–20 triệu”) |
| `living_area` | CharField(150) | Blank |
| `skills` | TextField | Blank; phân tách bằng dấu phẩy |
| `preferred_work_mode` | CharField(20) | Blank; `WorkMode`; rỗng nghĩa là không yêu cầu |
| `preferred_category` | ForeignKey(JobCategory) | Null, `SET_NULL` |
| `preferred_location` | CharField(100) | Blank; rỗng nghĩa là không ưu tiên |
| `updated_at` | DateTimeField | Auto now |

Tạo tự động bằng `get_or_create` khi đăng ký Ứng viên và khi mở trang hồ sơ lần đầu.

### Bảng `CandidateCV` (app `accounts`)
| Trường | Kiểu | Ràng buộc |
|---|---|---|
| `candidate` | ForeignKey(User) | `CASCADE`; chỉ `CANDIDATE`; `related_name="cvs"` |
| `title` | CharField(100) | Not Null (ví dụ “CV Backend”) |
| `file` | FileField | `.pdf`/`.docx`, ≤ 5 MB, tên UUID |
| `original_name` | CharField(255) | Not Null |
| `cv_text` | TextField | Null, Blank; văn bản đã trích xuất |
| `extraction_status` | CharField(30) | `ExtractionStatus`; mặc định `PENDING` |
| `is_default` | BooleanField | Mỗi Ứng viên tối đa 1 CV mặc định (`UniqueConstraint(fields=["candidate"], condition=Q(is_default=True))`) |
| `uploaded_at` | DateTimeField | Auto now add |

Tối đa 5 CV mỗi Ứng viên (kiểm tra ở form/service). Trích xuất văn bản **một lần khi tải lên**; kết quả dùng lại cho mọi hồ sơ nộp bằng CV đó. CV đầu tiên tự là mặc định; xóa CV mặc định thì CV mới nhất còn lại thành mặc định.

### Bảng `Company` (app `accounts`)
| Trường | Kiểu | Ràng buộc |
|---|---|---|
| `owner` | OneToOneField(User) | `PROTECT`; chỉ `HR`; `related_name="company"` |
| `name` | CharField(200) | Not Null |
| `tax_code` | CharField(20) | Blank; nếu có thì 10 hoặc 13 chữ số |
| `address` | CharField(255) | Blank |
| `city` | CharField(100) | Blank |
| `website` | URLField | Blank |
| `description` | TextField | Blank |
| `contact_email` | EmailField | Blank; chuẩn hóa như email người dùng |
| `created_at`, `updated_at` | DateTimeField | Auto |

### Bảng `JobCategory` (app `jobs`)
`name` CharField(100) unique; `slug` SlugField unique; `is_active` BooleanField (mặc định True). Danh mục đã gắn tin không được xóa, chỉ ẩn. Danh mục ẩn không hiện trong bộ lọc và form tạo tin mới nhưng tin cũ vẫn giữ.

### Bảng `JobPost` (app `jobs`)
| Trường | Kiểu | Ràng buộc |
|---|---|---|
| `company` | ForeignKey(Company) | Not Null, `PROTECT`; `related_name="job_posts"` |
| `category` | ForeignKey(JobCategory) | Null, `SET_NULL` |
| `title` | CharField(200) | Not Null |
| `location` | CharField(150) | Not Null (tỉnh/thành phố); dùng cho bộ lọc |
| `employment_type` | CharField(50) | `EmploymentType`; mặc định `FULL_TIME` |
| `work_mode` | CharField(20) | `WorkMode`; mặc định `ONSITE` |
| `level` | CharField(20) | `Level`; mặc định `FRESHER` |
| `experience_years` | PositiveSmallIntegerField | Mặc định 0 |
| `headcount` | PositiveSmallIntegerField | Chỉ tiêu, ≥ 1, mặc định 1 |
| `salary_min`, `salary_max` | PositiveIntegerField | Null; đơn vị triệu VND; nếu cả hai có thì `min ≤ max`; cả hai Null nghĩa là “Thỏa thuận” |
| `description`, `requirements` | TextField | Not Null |
| `benefits` | TextField | Blank |
| `deadline` | DateField | Not Null |
| `poster_image` | ImageField | Null, Blank; tùy chọn; `jpg/png` ≤ 2 MB; ảnh do HR tải thủ công |
| `status` | CharField(20) | `Status`; mặc định `DRAFT` |
| `admin_closed` | BooleanField | Mặc định False; True khi Admin đóng tin |
| `admin_note` | TextField | Blank; lý do Admin đóng |
| `created_by` | ForeignKey(User) | Not Null, `PROTECT`; chỉ `HR` và phải là `company.owner` |
| `created_at`, `updated_at` | DateTimeField | Auto |

Thuộc tính tính toán (property/annotation):
- `is_open_for_applications` = `status == OPEN` và `deadline >= hôm nay` và `not admin_closed` và `created_by.is_active`.
- `applicant_count` = số `Application` có `current_status != WITHDRAWN`.
- `offered_count` = số `Application` có `current_status` là `OFFERED` hoặc `HIRED` (đã tới bước đề nghị nhận việc trở lên, không tụt khi hồ sơ chuyển `OFFERED` → `HIRED`); `is_full` = `offered_count >= headcount`.
- `days_left` = `deadline - hôm nay` (số ngày); `is_expiring` khi `0 ≤ days_left ≤ 3`.
- `salary_display` (ví dụ “15 - 25 triệu” hoặc “Thỏa thuận”).

Văn bản JD dùng để chấm điểm = ghép `title`, `description`, `requirements` sau chuẩn hóa. Khi một trong ba trường này đổi trên tin đã có hồ sơ, MUST tính lại điểm và thứ hạng toàn bộ hồ sơ của tin đó.

Chuyển trạng thái tin (kiểm tra ở `jobs/services.py`):
| Từ | Tới | Ai / điều kiện |
|---|---|---|
| `DRAFT` | `OPEN` | HR của công ty; đủ trường bắt buộc; `deadline ≥ hôm nay` |
| `OPEN` | `CLOSED` | HR của công ty |
| `CLOSED` | `OPEN` | HR của công ty; `deadline ≥ hôm nay`; `admin_closed = False` |
| `OPEN` | `CLOSED` (+ `admin_closed = True`, `admin_note`) | Admin, bắt buộc ghi lý do |
| `CLOSED` (`admin_closed = True`) | `OPEN` (+ `admin_closed = False`) | Chỉ Admin |
| `OPEN` | `DRAFT` | Không cho phép |

Mỗi lần chuyển trạng thái ghi `AuditLog`; Admin đóng tin thì gửi `Notification` `JOB_CLOSED` cho HR.

### Bảng `Application` (app `applications`)
| Trường | Kiểu | Ràng buộc |
|---|---|---|
| `job_post` | ForeignKey(JobPost) | `CASCADE`; `related_name="applications"` |
| `candidate` | ForeignKey(User) | `PROTECT`; chỉ `CANDIDATE`; `related_name="applications"` |
| `cv` | ForeignKey(CandidateCV) | `PROTECT`; phải thuộc `candidate` |
| `scoring_status` | CharField(30) | `ScoringStatus`; mặc định `PENDING` |
| `similarity_score` | FloatField | Null; chỉ có khi `SCORED`; thuộc `[0, 1]` |
| `ranking_position` | IntegerField | Null; chỉ gán cho `SCORED` |
| `current_status` | CharField(30) | `Application.Status`; mặc định `APPLIED` |
| `applied_at`, `updated_at` | DateTimeField | Auto |

Ràng buộc:
- `UniqueConstraint(job_post, candidate)`: mỗi Ứng viên chỉ nộp một lần cho một tin (kể cả sau khi rút).
- Chỉ nộp khi `job_post.is_open_for_applications`.
- `similarity_score` MUST NOT bằng `0` hay bất kỳ số nào khi trích xuất thất bại, văn bản rỗng hoặc chấm lỗi; khi đó `similarity_score = NULL`, `ranking_position = NULL`.
- `candidate` luôn là user đang đăng nhập khi nộp.

### Bảng `ApplicationStatusHistory` (app `applications`) — giữ nguyên
`application` FK `CASCADE`; `from_status` Null cho bản ghi khởi tạo; `to_status`; `changed_by` FK(User) `PROTECT`, Not Null; `note` TextField Blank; `changed_at` Auto now add.

- Bản ghi đầu: `from_status = NULL`, `to_status = APPLIED`, `changed_by` = Ứng viên.
- Mỗi lần `current_status` đổi tạo đúng một bản ghi trong cùng giao dịch; `from_status` = trạng thái trước đó.
- HR đổi trạng thái: `changed_by` = HR đang đăng nhập. Ứng viên chỉ xuất hiện ở `changed_by` khi **nộp** hoặc **rút** hồ sơ.
- Không có user “system”, không để `changed_by` nullable. Khi lịch phỏng vấn tự hủy do hồ sơ `REJECTED`/`WITHDRAWN` thì không tạo bản ghi lịch sử trạng thái riêng.

### Bảng `InterviewNote` (app `applications`) — giữ nguyên, thu hẹp quyền
`application` FK `CASCADE`; `created_by` FK(User) `PROTECT`, chỉ `HR` của công ty sở hữu tin; `title` CharField(200); `content` TextField; `interview_round` CharField(50) Blank; `feedback_result` CharField(20) Null/Blank (`FeedbackResult`); `is_visible_to_candidate` Boolean mặc định False; `created_at`, `updated_at`.

Ứng viên chỉ thấy ghi chú có `is_visible_to_candidate = True` thuộc hồ sơ của mình. Ghi chú không thay thế lịch sử trạng thái.

### Bảng `InterviewSchedule` (app `applications`)
| Trường | Kiểu | Ràng buộc |
|---|---|---|
| `application` | ForeignKey(Application) | `CASCADE`; `related_name="schedules"` |
| `round_name` | CharField(50) | Ví dụ “Vòng 1 – Kỹ thuật” |
| `scheduled_at` | DateTimeField | Not Null; phải ở tương lai khi tạo/đổi |
| `duration_minutes` | PositiveSmallIntegerField | 15–240; mặc định 60 |
| `mode` | CharField(10) | `Mode` |
| `location` | CharField(255) | Địa chỉ hoặc liên kết họp |
| `note` | TextField | Blank |
| `status` | CharField(30) | `Status`; mặc định `PROPOSED` |
| `requested_time` | DateTimeField | Null; giờ Ứng viên đề xuất |
| `request_reason` | TextField | Blank |
| `reschedule_count` | PositiveSmallIntegerField | Mặc định 0; tối đa 2 |
| `created_by` | ForeignKey(User) | `PROTECT`; chỉ `HR` |
| `created_at`, `updated_at` | DateTimeField | Auto |

Mỗi hồ sơ có tối đa **1** lịch đang hoạt động (`PROPOSED`, `CONFIRMED`, `RESCHEDULE_REQUESTED`), kiểm tra trong service.

### Bảng `Notification` (app `notifications`)
`recipient` FK(User) `CASCADE`; `type` CharField(40); `title` CharField(200); `message` TextField; `link_url` CharField(255) Blank; `is_read` Boolean mặc định False; `created_at`. Chỉ mục theo `(recipient, is_read)`.

### Bảng `AuditLog` (app `notifications`)
`actor` FK(User) Null `SET_NULL`; `actor_role` CharField(20); `action` CharField(50); `target_type` CharField(50); `target_id` CharField(50); `detail` TextField; `created_at`. Chỉ thêm, không sửa/xóa qua giao diện.

## 5. Quyền truy cập và ràng buộc nghiệp vụ chính

### Ma trận quyền (kiểm tra phía máy chủ)
| Chức năng | Khách | CANDIDATE | HR | ADMIN |
|---|---|---|---|---|
| Xem việc làm | ✔ | ✔ | ✔ | ✔ |
| Nộp/rút hồ sơ, quản lý CV, hồ sơ cá nhân, gợi ý | ✘ | ✔ (của mình) | ✘ | ✘ |
| Xem lịch phỏng vấn, xác nhận/đề nghị đổi | ✘ | ✔ (của mình) | ✘ | ✘ |
| Quản lý công ty, tạo/sửa/đăng/đóng tin | ✘ | ✘ | ✔ (công ty mình) | ✘ |
| Đóng/mở lại tin vi phạm | ✘ | ✘ | ✘ | ✔ |
| Xem hồ sơ, CV, ghi chú | ✘ | ✘ | ✔ (công ty mình) | Chỉ xem |
| Đổi trạng thái, Kanban, khôi phục, ghi chú, tạo/xử lý lịch | ✘ | ✘ | ✔ (công ty mình) | ✘ |
| Dashboard | ✘ | ✘ | ✔ (công ty mình) | ✔ (toàn hệ thống) |
| Quản lý tài khoản, vai trò, khóa/mở | ✘ | ✘ | ✘ | ✔ |
| Danh mục, nhật ký thao tác | ✘ | ✘ | ✘ | ✔ |
| Tài khoản của tôi, thông báo của tôi | ✘ | ✔ | ✔ | ✔ |

### Ràng buộc nghiệp vụ
- Query của Ứng viên luôn lọc `candidate=request.user`; query của HR luôn lọc `job_post__company=request.user.company` (hoặc `company=request.user.company` với tin).
- Tài khoản bị khóa không đăng nhập được; HR bị khóa thì tin của họ ẩn khỏi Ứng viên (không đổi `status`).
- Người dùng chỉ đọc được thông báo của chính mình.

## 6. Đặc tả luồng nghiệp vụ

### 6.1 Đăng ký
**Ứng viên:** nhập `username`, `email`, `full_name`, `password`, `confirm_password` → chuẩn hóa email, kiểm tra bắt buộc/trùng/mật khẩu → `create_user(role=CANDIDATE)` + tạo `CandidateProfile` → thông báo thành công → chuyển trang đăng nhập (không tự đăng nhập).

**Nhà tuyển dụng:** các trường trên + tên công ty, mã số thuế, địa chỉ, thành phố → trong `transaction.atomic()` tạo `User(role=HR)` và `Company` → thông báo thành công → chuyển trang đăng nhập.

Không form công khai nào tạo `ADMIN`; form Nhà tuyển dụng không có trường vai trò. Admin do `createsuperuser`/seed tạo hoặc do Admin khác tạo.

### 6.2 Đăng nhập và điều hướng
Dùng `authenticate` + `login`; `is_active = False` bị từ chối với thông báo rõ ràng. Điều hướng: `ADMIN` và `HR` → `/dashboard/`; `CANDIDATE` → trang chủ `/`.

### 6.3 Phân quyền
1. `LoginRequiredMixin` + mixin theo `role` (đã có trong `accounts/mixins.py`, bổ sung `HRRequiredMixin`, `CandidateRequiredMixin`, `AdminRequiredMixin` nếu chưa đủ).
2. Kiểm tra đối tượng: Ứng viên → `candidate == request.user`; HR → `company == request.user.company`.
3. Không đủ quyền → 403 hoặc 404; không lộ dữ liệu.

### 6.4 Hồ sơ cá nhân và CV
- Cập nhật `CandidateProfile` bằng form; không trường nào bắt buộc ngoài họ tên và số điện thoại ở `User`.
- Tải CV: kiểm tra theo mục “Kiểm tra tệp CV” → lưu tệp (tên UUID) → trích xuất văn bản ngay → cập nhật `extraction_status`.
- Xóa CV: bị chặn nếu đã dùng trong hồ sơ ứng tuyển; xử lý CV mặc định theo mục 4.

### 6.5 Quản lý tin tuyển dụng
1. HR tạo tin `DRAFT` (chọn danh mục đang hoạt động) hoặc bấm “Lưu và đăng” (`OPEN`).
2. Sửa tin: HR sửa được mọi trường khi `DRAFT`; khi `OPEN` vẫn sửa được nhưng nếu `title`/`description`/`requirements` đổi thì tính lại điểm và thứ hạng cả tin.
3. Đóng/mở lại tin theo bảng chuyển trạng thái; mở lại yêu cầu hạn nộp còn hiệu lực.
4. Tin quá hạn vẫn giữ `status = OPEN` nhưng không hiển thị và không nhận hồ sơ nhờ điều kiện `deadline`; lệnh `python manage.py close_expired_jobs` (tùy chọn) chuyển chúng sang `CLOSED`.
5. Ứng viên chỉ thấy tin thỏa `is_open_for_applications` (xem FR-C4).

### 6.6 Tìm kiếm và gợi ý việc làm
**Tìm kiếm:** `q` khớp `icontains` trên `title`, `description`, `requirements`, `company.name`; lọc `category`, `location` (khớp `icontains`), `work_mode`, `level`, `employment_type`; lọc lương theo giao nhau khoảng `[salary_min, salary_max]` với khoảng người dùng nhập, tin “Thỏa thuận” luôn được giữ lại; sắp xếp `-created_at` (mặc định), lương tối đa giảm dần, `deadline` tăng dần; 10 tin/trang.

**Gợi ý (Ứng viên đăng nhập):** với mỗi tin hợp lệ mà Ứng viên chưa nộp, tính:
```text
điểm = 3·[profile.preferred_category khác rỗng và job.category == profile.preferred_category]
     + 2·[có ít nhất một địa điểm trong profile.preferred_location nằm trong job.location (không phân biệt hoa thường)]
     + 2·[job.work_mode == profile.preferred_work_mode]
     + 2·[profile.desired_position khác rỗng và nằm trong job.title (không phân biệt hoa thường)]
     + min(5, số kỹ năng trong profile.skills xuất hiện trong job.title + job.requirements)
```
Kỹ năng: tách `skills` theo dấu phẩy, bỏ phần tử rỗng, so khớp chuỗi con không phân biệt hoa thường. Địa điểm ưu tiên: tách `preferred_location` theo dấu phẩy, mỗi địa điểm so khớp chuỗi con với `job.location`. Chỉ gợi ý tin khớp ít nhất một **tín hiệu định hướng** (danh mục, địa điểm hoặc vị trí mong muốn); hình thức làm việc và kỹ năng chỉ cộng điểm, không đủ để một tin lệch ngành/lệch địa điểm lọt vào danh sách. Gắn nhãn “Phù hợp sở thích” khi khớp danh mục, địa điểm hoặc vị trí mong muốn. Lấy tối đa 10 tin, sắp giảm dần (hòa thì tin mới hơn). Nếu hồ sơ trống thì hiển thị tin mới nhất, không gắn nhãn. Nếu hồ sơ đã có định hướng nhưng **không tin nào khớp định hướng** thì danh sách gợi ý để trống (hiển thị “Chưa có việc làm phù hợp với hồ sơ”), KHÔNG đẩy ra tin mới nhất không liên quan.

### 6.7 Nộp hồ sơ
1. Ứng viên mở tin còn mở và chọn một CV của mình (mặc định là CV mặc định). Ứng viên chưa có CV thì được dẫn tới trang quản lý CV.
2. Máy chủ kiểm tra: đã đăng nhập, đúng vai trò, tin `is_open_for_applications`, chưa nộp trùng, CV thuộc Ứng viên.
3. Trong `transaction.atomic()`: tạo `Application` (`APPLIED`, `PENDING`); tạo `ApplicationStatusHistory` đầu tiên (`changed_by` = Ứng viên); tạo `Notification` `NEW_APPLICATION` cho HR chủ tin.
4. Chạy pipeline chấm điểm của tin (mục 7). Nếu `cv.extraction_status` là `EXTRACTION_FAILED` hoặc `INSUFFICIENT_TEXT` thì gán `scoring_status` tương ứng, không đưa vào corpus. Vẫn cho nộp.

### 6.8 Rút hồ sơ
Chỉ khi `current_status ∈ {APPLIED, REVIEWING}`; có bước xác nhận; trong một giao dịch: chuyển `WITHDRAWN`, ghi lịch sử (`changed_by` = Ứng viên), hủy lịch phỏng vấn đang hoạt động, tính lại thứ hạng của tin, thông báo HR `APPLICATION_WITHDRAWN`.

### 6.9 Quản lý tài khoản cá nhân (mọi vai trò)
1. `/tai-khoan/` cho sửa `full_name`, `phone`, `email` của chính user; `username` và `role` không sửa được tại đây.
2. Email mới được chuẩn hóa, kiểm tra định dạng, rồi kiểm tra unique; trùng thì từ chối.
3. Đổi mật khẩu bằng `PasswordChangeView`; sau khi đổi gọi `update_session_auth_hash`.
4. HR có liên kết tới “Thông tin doanh nghiệp”. Không có chức năng tự xóa tài khoản; muốn ngừng dùng thì nhờ Admin khóa.

## 7. Trích xuất văn bản CV, TF-IDF, Cosine Similarity, xếp hạng

### Mục tiêu
Hỗ trợ HR sàng lọc ban đầu; không thay thế quyết định tuyển dụng. Điểm của các ứng viên cùng một `JobPost` MUST cùng thang đo vì được tính trên cùng một bộ biểu diễn TF-IDF.

### Bước 1: Trích xuất (khi tải CV, `accounts/services.py`)
- PDF: chỉ `pdfminer.six`. DOCX: `python-docx` (đọc cả đoạn văn và bảng).
- Không đọc được → `EXTRACTION_FAILED`, `cv_text` rỗng.
- Sau chuẩn hóa rỗng hoặc dưới **100 ký tự** → `INSUFFICIENT_TEXT`.
- Thành công → `OK`, lưu `cv_text`.
- HR thấy trạng thái lỗi rõ ràng, không thấy điểm `0.00`.

### Bước 2: Chuẩn hóa (CV và JD)
Chữ thường, gộp khoảng trắng, bỏ ký tự đặc biệt không cần thiết, giữ chữ có dấu tiếng Việt; có thể bỏ stop words đơn giản.

### Bước 3: TF-IDF dùng chung theo `JobPost`
Corpus = 1 tài liệu JD + toàn bộ CV hợp lệ (`extraction_status = OK`, đủ ngưỡng) của các hồ sơ **không** `WITHDRAWN` thuộc tin. Fit **đúng một** `TfidfVectorizer` trên corpus, transform JD và từng CV bằng cùng vectorizer. Không fit riêng từng cặp. Corpus không có CV hợp lệ thì không fit, không ghi điểm. JD rỗng sau chuẩn hóa hoặc dưới 100 ký tự → các hồ sơ giữ `PENDING`, hiển thị cảnh báo cho HR bổ sung mô tả.

### Bước 4–5: Cosine và lưu điểm
`cosine_similarity(vector JD, vector CV_i)` ∈ `[0, 1]`. Chỉ khi tính thành công: `similarity_score` = giá trị, `scoring_status = SCORED`. Lỗi thư viện hoặc vector rỗng → `SCORING_FAILED`, điểm và thứ hạng NULL. Không dùng `0` làm giá trị mặc định cho thất bại.

### Bước 6: Xếp hạng
Chỉ xếp hạng `Application` của cùng tin có `scoring_status = SCORED` và không `WITHDRAWN`. Sắp giảm dần theo điểm; bằng nhau ưu tiên `applied_at` sớm hơn rồi `id` nhỏ hơn. `ranking_position` bắt đầu từ 1; hồ sơ chưa chấm/lỗi/đã rút để NULL.

**Làm rõ quy tắc khi điểm bằng 0** (phân biệt với "bỏ trống điểm"):
- **Điểm `0.000` là kết quả hợp lệ**: CV đã chấm được (`SCORED`) nhưng không chia sẻ từ khóa nào với JD → vẫn được xếp hạng trong nhóm chấm được (chỉ đứng cuối nhóm).
- **Bỏ trống điểm (“—”)**: hồ sơ `EXTRACTION_FAILED`, `INSUFFICIENT_TEXT`, `SCORING_FAILED`, `PENDING` hoặc `WITHDRAWN` → `similarity_score` và `ranking_position` = NULL, KHÔNG gán 0.
- Vì vậy một hồ sơ `0.000` điểm vẫn có số hạng, còn hồ sơ lỗi thì không — hai trường hợp mang nghĩa khác nhau ("đã so khớp, không khớp" so với "không thể chấm"), không mâu thuẫn.

### Bước 7: Tính lại
MUST tính lại điểm và thứ hạng toàn bộ hồ sơ của một tin (hàm `rescore_job(job_post)` trong `applications/services.py`, chạy trong `transaction.atomic()`) khi: có hồ sơ mới nộp; có hồ sơ bị rút; nội dung JD dùng để chấm thay đổi. Nút “Chấm lại” thủ công của HR là tùy chọn.

## 8. Trạng thái hồ sơ, Kanban, lịch phỏng vấn, ghi chú

### Mô hình trạng thái
`APPLIED` mới ứng tuyển; `REVIEWING` HR đang xem xét (sàng lọc); `INTERVIEW` vào phỏng vấn; `OFFERED` đã gửi thư mời nhận việc (Offer), đang chờ ứng viên phản hồi; `HIRED` ứng viên đồng ý nhận việc (trạng thái kết thúc thành công); `REJECTED` không đạt; `WITHDRAWN` Ứng viên rút hồ sơ.

### A. Chuyển trạng thái thông thường (HR; kéo thả Kanban hoặc form)
| Từ | Tới được phép |
|---|---|
| `APPLIED` | `REVIEWING`, `REJECTED` |
| `REVIEWING` | `APPLIED`, `INTERVIEW`, `REJECTED` |
| `INTERVIEW` | `REVIEWING`, `OFFERED`, `REJECTED` |
| `OFFERED` | `HIRED`, `REJECTED` |
| `HIRED` | không có |
| `REJECTED` | không có |
| `WITHDRAWN` | không có |

- Cùng trạng thái: no-op, không ghi lịch sử. Chuyển ngoài bảng: máy chủ từ chối, giao diện hoàn thẻ về cột cũ.
- HR chỉ thao tác hồ sơ thuộc tin của công ty mình.
- Mỗi lần đổi, trong một giao dịch: cập nhật `current_status`, thêm đúng một `ApplicationStatusHistory` (`changed_by` = HR, `note` nếu có), tạo `Notification` `STATUS_CHANGED` cho Ứng viên, ghi `AuditLog` `APPLICATION_STATUS_CHANGED`.
- Chuyển sang `REJECTED`, `OFFERED` hoặc `HIRED` cho phép nhập lý do/ghi chú ngắn.
- Chuyển sang `REJECTED` thì lịch phỏng vấn đang hoạt động tự `CANCELLED` và thông báo `INTERVIEW_CANCELLED`.
- Khi `offered_count` (số hồ sơ `OFFERED` + `HIRED`) đạt `headcount`, chỉ hiển thị cảnh báo “đã đủ chỉ tiêu”, không tự đóng tin, không chặn chuyển tiếp.
- `HIRED` là trạng thái kết thúc thành công: không chuyển sang trạng thái khác; cột `HIRED` không cho kéo thả ra.

### B. Khôi phục `REJECTED` (thao tác riêng, có xác nhận, không kéo thả)
Chỉ khi `current_status = REJECTED`; chỉ HR của công ty sở hữu tin; đích mặc định là `from_status` của bản ghi lịch sử vào `REJECTED` gần nhất (không suy ra được thì `REVIEWING`); ghi lịch sử với ghi chú “Khôi phục”, thông báo Ứng viên, ghi `AuditLog` `APPLICATION_RESTORED`. Endpoint này MUST NOT được Kanban dùng thay kéo thả.

### C. Nộp và rút
Không đi qua bảng A; xử lý theo mục 6.7–6.8.

### Kanban
6 cột (không có `WITHDRAWN`); thẻ hiển thị họ tên, vị trí, điểm hoặc nhãn “chưa chấm được”, thời gian nộp; SortableJS gọi view máy chủ trả JSON; cột `REJECTED` và `HIRED` không nhận kéo ra; hồ sơ `WITHDRAWN` không hiện.

### Lịch phỏng vấn (`applications/services.py`)
1. **Tạo:** HR chọn hồ sơ `INTERVIEW` (hoặc `REVIEWING`: khi đó hệ thống chuyển sang `INTERVIEW` trong cùng giao dịch và ghi lịch sử) → nhập vòng, thời gian (tương lai), thời lượng, hình thức, địa điểm/liên kết → `InterviewSchedule(PROPOSED)` → thông báo `INTERVIEW_SCHEDULED`.
2. **Ứng viên xác nhận:** `PROPOSED` → `CONFIRMED`; thông báo HR `INTERVIEW_CONFIRMED`.
3. **Ứng viên đề nghị đổi:** nhập giờ đề xuất (tương lai) + lý do; chỉ khi `reschedule_count < 2` → `RESCHEDULE_REQUESTED`, `reschedule_count += 1`; thông báo HR `INTERVIEW_RESCHEDULE_REQUEST`.
4. **HR xử lý đề nghị:** chấp nhận (gán `scheduled_at = requested_time`, `CONFIRMED`), đề xuất giờ khác (đặt `scheduled_at` mới, `PROPOSED`), hoặc hủy (`CANCELLED`); thông báo Ứng viên.
5. **Sau buổi phỏng vấn:** HR đánh dấu `COMPLETED` và thêm `InterviewNote` (kết quả đánh giá), rồi chuyển trạng thái hồ sơ theo kết quả.
6. Hồ sơ chuyển `REJECTED`/`WITHDRAWN` thì lịch đang hoạt động tự `CANCELLED`.

### Lịch sử trạng thái và ghi chú
HR xem lịch sử giảm dần theo thời gian (từ, tới, người đổi kèm vai trò, thời gian, ghi chú). Ứng viên xem lịch sử trạng thái của hồ sơ mình và chỉ thấy `InterviewNote` có `is_visible_to_candidate`.

## 9. Thông báo và nhật ký thao tác

### Loại thông báo (`Notification.type`)
| Loại | Người nhận | Khi nào |
|---|---|---|
| `NEW_APPLICATION` | HR | Ứng viên nộp hồ sơ |
| `APPLICATION_WITHDRAWN` | HR | Ứng viên rút hồ sơ |
| `STATUS_CHANGED` | Ứng viên | HR đổi trạng thái hoặc khôi phục |
| `INTERVIEW_SCHEDULED` | Ứng viên | Có lịch mới hoặc giờ mới được đề xuất |
| `INTERVIEW_CONFIRMED` | HR | Ứng viên xác nhận |
| `INTERVIEW_RESCHEDULE_REQUEST` | HR | Ứng viên đề nghị đổi lịch |
| `INTERVIEW_CANCELLED` | Ứng viên | Lịch bị hủy |
| `JOB_CLOSED` | HR | Admin đóng tin |

Giao diện: biểu tượng chuông có số chưa đọc (context processor), trang `/thong-bao/` phân trang, bấm vào thì đánh dấu đã đọc và chuyển tới `link_url`. Thông báo chỉ hiển thị trong hệ thống, không gửi email.

### Hành động ghi `AuditLog`
`USER_CREATED`, `USER_UPDATED`, `USER_ROLE_CHANGED`, `USER_LOCKED`, `USER_UNLOCKED`, `JOB_PUBLISHED`, `JOB_CLOSED`, `JOB_REOPENED`, `JOB_ADMIN_CLOSED`, `JOB_ADMIN_REOPENED`, `APPLICATION_STATUS_CHANGED`, `APPLICATION_RESTORED`, `INTERVIEW_SCHEDULED`, `CATEGORY_CHANGED`. `detail` ghi giá trị trước/sau và lý do. Trang nhật ký chỉ Admin truy cập.

## 10. Dashboard và thống kê

### Dashboard Admin (toàn hệ thống)
- Thẻ: Người dùng, Tin tuyển dụng, Đơn ứng tuyển; ngày cập nhật; số tài khoản bị khóa.
- Biểu đồ đường: xu hướng ứng tuyển 7 ngày qua. Biểu đồ cột: số đơn theo ngày. Biểu đồ vành khuyên: phân loại người dùng theo vai trò. Biểu đồ/bảng: hồ sơ theo trạng thái. Bảng: top tin thu hút nhất (số đơn).

### Dashboard HR (chỉ dữ liệu công ty mình)
- Thẻ: tổng tin, tin đang mở, tổng hồ sơ (không tính `WITHDRAWN`), số hồ sơ theo từng trạng thái.
- Biểu đồ: phân bố hồ sơ theo trạng thái; số hồ sơ theo tin (so sánh giữa các tin).
- Bảng hiệu quả theo từng tin: số hồ sơ, phễu `APPLIED → REVIEWING → INTERVIEW → OFFERED → HIRED`, số hồ sơ đã tới bước đề nghị nhận việc (`OFFERED`+`HIRED`)/`headcount`, điểm trung bình (chỉ `SCORED`), hạn nộp và số ngày còn lại; cảnh báo sắp hết hạn (≤ 3 ngày), hết hạn, đủ chỉ tiêu.
- Chi tiết tin có khối “Hiệu quả tuyển dụng” cho riêng tin đó (cùng các chỉ số trên).
- Tỷ lệ đề nghị nhận việc (tùy chọn, ghi chú ý nghĩa trên giao diện):
```text
tỷ lệ đề nghị nhận việc = (số hồ sơ current_status ∈ {OFFERED, HIRED} / tổng số hồ sơ không tính WITHDRAWN) × 100%
```
Không dùng tên cũ `PASSED`; tổng bằng 0 thì hiển thị “chưa có dữ liệu”.

Dùng Chart.js; dữ liệu render phía máy chủ hoặc view JSON; không có dữ liệu thì hiển thị trạng thái rỗng thay vì biểu đồ lỗi. Chỉ HR và Admin mở được dashboard, mỗi vai trò thấy bản của mình.

## 11. Cấu trúc Django project
- `config/`: settings, urls; `AUTH_USER_MODEL = "accounts.User"`, `MEDIA_ROOT`, `TIME_ZONE`, `LOGIN_URL`.
- `accounts/`: `User`, `CandidateProfile`, `CandidateCV`, `Company`; đăng ký 2 loại, đăng nhập, “Tài khoản của tôi”, đổi mật khẩu, quản lý hồ sơ và CV của Ứng viên, thông tin công ty của HR, quản lý người dùng của Admin, mixin phân quyền, `services.py` (trích xuất CV), lệnh `create_demo_data`.
- `jobs/`: `JobCategory`, `JobPost`; danh sách/tìm kiếm/chi tiết công khai, CRUD của HR, màn hình Admin về danh mục và tin, `services.py` (chuyển trạng thái tin, tìm kiếm, gợi ý), lệnh `close_expired_jobs` (tùy chọn).
- `applications/`: `Application`, `ApplicationStatusHistory`, `InterviewNote`, `InterviewSchedule`; nộp/rút, tải CV có kiểm tra quyền, `services.py` (chấm điểm, xếp hạng, chuyển trạng thái, lịch), Kanban, màn hình hồ sơ chỉ đọc của Admin.
- `notifications/`: `Notification`, `AuditLog`; `services.notify(...)`, `services.audit(...)`, context processor đếm chưa đọc, trang thông báo, trang nhật ký.
- `dashboard/`: truy vấn tổng hợp và view cho HR/Admin.
- `templates/`: `base.html`, `includes/` (navbar theo vai trò, messages, pagination), thư mục theo app, `403/404/500.html`.

Gọi `notify` và `audit` từ tầng `services`, không từ template hay signal, để dễ kiểm thử.

## 12. Trường hợp lỗi cần xử lý
- **Xác thực/phân quyền:** sai tài khoản/mật khẩu; tài khoản bị khóa; sai vai trò; truy cập đối tượng của người khác; HR truy cập dữ liệu công ty khác; chưa đăng nhập tải CV.
- **Tài khoản:** email trùng sau chuẩn hóa; Admin tự khóa mình hoặc khóa/hạ quyền Admin cuối cùng; mã số thuế hoặc số điện thoại sai định dạng; đổi mật khẩu sai mật khẩu hiện tại.
- **Tin tuyển dụng:** thiếu trường bắt buộc; `salary_min > salary_max`; hạn nộp trong quá khứ khi đăng/mở lại; mở lại tin bị Admin đóng; Admin đóng tin không có lý do; poster sai định dạng hoặc quá 2 MB (nếu làm).
- **CV/ứng tuyển:** quá 5 CV; sai phần mở rộng, nội dung giả mạo, MIME lệch loại (trừ `octet-stream` đã xác minh), quá 5 MB, tệp hỏng; xóa CV đã dùng; nộp trùng; nộp vào tin đóng/quá hạn/bị khóa; rút hồ sơ khi đã `INTERVIEW` trở đi; nộp lại tin đã rút.
- **Trạng thái/lịch:** chuyển trạng thái không hợp lệ (kể cả `REJECTED` → `INTERVIEW`); khôi phục khi không phải `REJECTED`; đổi trạng thái mà không ghi được lịch sử (rollback); đặt lịch trong quá khứ; tạo lịch thứ hai khi đang có lịch hoạt động; đề nghị đổi lịch quá 2 lần.
- **Chấm điểm:** không có CV hợp lệ trong corpus; JD rỗng sau chuẩn hóa; lỗi thư viện; không xếp hạng hồ sơ thiếu điểm hợp lệ.
- **Dashboard:** không có dữ liệu để vẽ biểu đồ.

## 13. Các trường hợp kiểm thử quan trọng

### Chức năng
- Đăng ký Ứng viên và Nhà tuyển dụng; không tự đăng nhập; mật khẩu được băm; `A@Mail.com` trùng `a@mail.com`.
- Tài khoản của tôi: sửa họ tên/SĐT/email (email trùng bị từ chối); đổi mật khẩu đúng/sai mật khẩu hiện tại, vẫn đăng nhập sau khi đổi.
- Hồ sơ cá nhân lưu đúng; quản lý CV: giới hạn 5, đặt mặc định, không xóa CV đã dùng.
- HR đăng, đóng, mở lại tin đúng bảng chuyển trạng thái; Admin đóng tin thì HR không mở lại được; tin quá hạn/đóng/HR bị khóa không hiện với Ứng viên.
- Tìm kiếm/lọc/sắp xếp/phân trang cho kết quả đúng; tin “Thỏa thuận” không bị loại khi lọc lương.
- Gợi ý ưu tiên đúng danh mục/địa điểm/hình thức/kỹ năng, không gợi ý tin đã nộp, hồ sơ trống thì ra tin mới nhất.
- Nộp hồ sơ tạo lịch sử `APPLIED` với `changed_by` là Ứng viên; không nộp trùng; rút hồ sơ rồi không nộp lại được.
- Chấm điểm trên cùng corpus; sửa JD tính lại điểm và thứ hạng; hồ sơ lỗi không nhận điểm 0; hồ sơ `WITHDRAWN` bị loại khỏi xếp hạng.
- Kanban: cạnh hợp lệ được chấp nhận, `REJECTED` → `INTERVIEW` bị từ chối; khôi phục qua thao tác riêng có lịch sử; mỗi lần đổi có đúng một bản ghi lịch sử với `changed_by` là HR.
- Lịch phỏng vấn: tạo → xác nhận; tạo → đề nghị đổi → HR chấp nhận; đề nghị lần thứ 3 bị chặn; `REJECTED`/`WITHDRAWN` hủy lịch; đặt lịch từ `REVIEWING` tự chuyển `INTERVIEW`.
- Ghi chú đánh giá: chỉ ghi chú `is_visible_to_candidate` hiện với Ứng viên.
- Thông báo phát sinh đúng người nhận, đúng nội dung, đếm chưa đọc đúng.
- Nhật ký ghi đúng các hành động quản trị; lọc đúng.
- Dashboard HR: chỉ số công ty mình, cảnh báo hạn/chỉ tiêu, thống kê theo tin khớp số liệu thật. Dashboard Admin: số liệu toàn hệ thống.

### Bảo mật và phân quyền
- Candidate không vào được màn hình HR/Admin; HR không vào được màn hình Admin.
- HR công ty A không xem/sửa/tải CV/đổi trạng thái hồ sơ hoặc tin của công ty B (thử đoán `id`).
- Admin xem được hồ sơ nhưng không đổi được trạng thái, không tạo được lịch hay ghi chú.
- Candidate không xem hồ sơ, CV, lịch phỏng vấn, thông báo của người khác.
- Người chưa đăng nhập không nộp hồ sơ, không tải CV, không vào trang quản lý.
- Form công khai không tạo được `ADMIN`; Admin không tự khóa mình, không khóa Admin cuối cùng.

### Dữ liệu và biên
- JD/CV rỗng không bị coi là điểm 0; tệp sai định dạng hoặc quá 5 MB bị chặn; `octet-stream` hợp lệ được chấp nhận.
- Tin hết hạn không nhận hồ sơ; `similarity_score` luôn trong `[0, 1]` khi `SCORED`.
- Chạy được trên máy sạch: cài thư viện, `migrate`, `create_demo_data`, `runserver`.

## 14. Dữ liệu mẫu và tài khoản demo
`python manage.py create_demo_data [--reset]` tạo dữ liệu đủ để trình diễn mọi màn hình:
- Tài khoản: `admin@demo.com`, `hr@demo.com` (công ty 1), `hr2@demo.com` (công ty 2), `candidate1..3@demo.com`; mật khẩu theo `HUONG_DAN_KIEM_THU.md`. Có thêm 1 tài khoản bị khóa để minh họa.
- 2 công ty; danh mục IT (Backend, Frontend, Fullstack, Mobile, DevOps/Cloud, QA/Tester, Data/AI, UI/UX, Bảo mật, Business Analyst).
- 8–10 tin việc làm IT: có `DRAFT`, `OPEN`, `CLOSED`, một tin bị Admin đóng, một tin sắp hết hạn, một tin không có lương, một tin làm từ xa, một tin gần đủ chỉ tiêu.
- Ứng viên có hồ sơ cá nhân và 1–2 CV mẫu (PDF/DOCX có nội dung thật; một CV gần như rỗng để minh họa `INSUFFICIENT_TEXT`).
- Hồ sơ ở đủ 7 trạng thái, kèm lịch sử; 2–3 lịch phỏng vấn (`PROPOSED`, `CONFIRMED`, `RESCHEDULE_REQUESTED`); vài ghi chú (có và không hiển thị cho Ứng viên); vài thông báo; vài dòng nhật ký.

## 15. Giả định triển khai
- Quy mô nhỏ, phục vụ demo và kiểm thử trên máy cá nhân; fit lại TF-IDF theo từng tin khi có CV mới là chấp nhận được.
- Mỗi công ty có đúng một tài khoản HR.
- Admin do `createsuperuser`/seed tạo; HR tạo qua form Nhà tuyển dụng hoặc do Admin; Candidate tự đăng ký.
- Không cần migrate dữ liệu cũ; được phép xóa `db.sqlite3` và tạo lại migration/dữ liệu mẫu.
- Thông báo chỉ trong hệ thống; không gửi email.

## 16. Quyết định đã chốt
Không còn mục kỹ thuật mở trước khi viết code.

- Email bắt buộc, unique, chuẩn hóa rồi mới kiểm tra trùng; `EmailField(254)`; không ngoại lệ demo.
- CV tối đa 5 MB, chỉ PDF/DOCX; kiểm tra phần mở rộng + nội dung thật + dung lượng; `octet-stream` chấp nhận nếu đã xác minh; tối đa 5 CV mỗi Ứng viên; CV không sửa sau khi tải.
- Chấm điểm: một TF-IDF cho mỗi tin; ngưỡng **100 ký tự**; không bao giờ gán điểm 0 khi lỗi; PDF chỉ `pdfminer.six`, DOCX chỉ `python-docx`, không `PyPDF2`.
- Trạng thái hồ sơ: 5 trạng thái xử lý + `WITHDRAWN`; bảng chuyển mục 8.A; khôi phục `REJECTED` là thao tác riêng; rút hồ sơ xong không nộp lại.
- Trạng thái tin: `DRAFT` → `OPEN` ⇄ `CLOSED`; HR đăng trực tiếp, không có bước kiểm duyệt; Admin đóng/mở lại tin vi phạm.
- Phạm vi dữ liệu: HR chỉ thấy dữ liệu công ty mình; Admin chỉ đọc với hồ sơ ứng tuyển.
- Lịch phỏng vấn: tối đa 1 lịch hoạt động/hồ sơ; Ứng viên đề nghị đổi tối đa 2 lần.
- Gợi ý việc làm: công thức điểm theo luật đơn giản ở mục 6.6, không dùng TF-IDF.
- Thông báo chỉ trong hệ thống; không email. Sau đăng ký: thông báo rồi tới trang đăng nhập, không tự login.
- Không AWS/cloud; sản phẩm chạy cục bộ; poster JD (nếu làm) do HR tải thủ công.

## MODIFIED Requirements

### Requirement: Phạm vi dữ liệu theo công ty
Hệ thống SHALL giới hạn mọi thao tác và truy vấn của HR trong `Company` của họ, kiểm tra phía máy chủ, kể cả khi đoán URL theo `id`.

### Requirement: Đăng ký công khai
Hệ thống SHALL có hai form đăng ký công khai (Ứng viên, Nhà tuyển dụng) và SHALL NOT tạo `ADMIN` từ form công khai.

### Requirement: Luồng trạng thái tuyển dụng có kiểm soát
Hệ thống SHALL dùng các trạng thái `APPLIED`, `REVIEWING`, `INTERVIEW`, `OFFERED`, `HIRED`, `REJECTED`, `WITHDRAWN`, chỉ nhận chuyển hợp lệ phía máy chủ, ghi mọi thay đổi vào `ApplicationStatusHistory`, và chỉ khôi phục `REJECTED` qua thao tác riêng có xác nhận. `HIRED` là trạng thái kết thúc thành công, không chuyển tiếp.

### Requirement: Chấm điểm CV-JD nhất quán theo từng tin tuyển dụng
Hệ thống SHALL fit một `TfidfVectorizer` trên corpus gồm JD và các CV hợp lệ của cùng `JobPost`, tính Cosine Similarity trên cùng bộ biểu diễn, rồi mới xếp hạng; tính lại khi có CV mới, hồ sơ bị rút hoặc JD đổi; SHALL NOT gán điểm 0 cho hồ sơ lỗi.

### Requirement: Custom user model trước migration đầu
Giữ nguyên: `AUTH_USER_MODEL = "accounts.User"`, `User` kế thừa `AbstractUser`, dùng Django Authentication.

## REMOVED Requirements

### Requirement: Mở rộng thành hệ thống tuyển dụng doanh nghiệp nhiều tầng
**Reason**: Không phù hợp phạm vi đồ án tốt nghiệp đại học.
**Migration**: Giữ quy trình một cấp, một HR cho mỗi công ty.

### Requirement: Admin được đổi trạng thái hồ sơ, tạo tin và ghi chú phỏng vấn
**Reason**: Có nhiều doanh nghiệp; quyền xử lý hồ sơ thuộc HR của công ty sở hữu tin.
**Migration**: Admin xem hồ sơ chỉ đọc; can thiệp gián tiếp bằng khóa tài khoản hoặc đóng tin.

### Requirement: Ứng viên phải đăng nhập mới xem việc làm
**Reason**: Trang việc làm công khai giống website tuyển dụng thực tế.
**Migration**: Xem danh sách/chi tiết việc làm không cần đăng nhập; nộp hồ sơ vẫn cần đăng nhập `CANDIDATE`.

### Requirement: Lưu việc làm, báo cáo tin, xác minh doanh nghiệp, kiểm duyệt tin, khám phá doanh nghiệp
**Reason**: Thuộc về website tìm việc/quản trị nền tảng, không phải trọng tâm quy trình tuyển dụng của đề tài.
**Migration**: Không triển khai; có thể nêu trong báo cáo ở mục hướng phát triển.
