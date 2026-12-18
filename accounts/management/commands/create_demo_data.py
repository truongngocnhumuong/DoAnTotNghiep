# -*- coding: utf-8 -*-
"""
Management command: create_demo_data

Tao du lieu mau day du de trinh dien moi man hinh cua he thong tuyen dung
(theo spec.md muc 14):
  - Tai khoan: admin, 2 HR (2 cong ty), 3 ung vien, 1 tai khoan bi khoa.
  - 10 danh muc nghe IT.
  - 9 tin viec lam IT o nhieu trang thai (DRAFT/OPEN/CLOSED, tin bi Admin dong,
    tin sap het han, tin khong co luong, tin lam tu xa, tin gan du chi tieu).
  - Ho so ca nhan + 1-2 CV mau (PDF/DOCX co noi dung that; mot CV gan nhu rong).
  - Ho so ung tuyen du 6 trang thai kem lich su; lich phong van (PROPOSED/
    CONFIRMED/RESCHEDULE_REQUESTED); ghi chu (co/khong hien thi); thong bao;
    nhat ky thao tac.

Chay: python manage.py create_demo_data [--reset]
An toan khi chay lai (dung get_or_create).
"""

import sys
from datetime import timedelta
from io import BytesIO

from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management.base import BaseCommand
from django.utils import timezone

# Force UTF-8 output on Windows
if sys.stdout.encoding and sys.stdout.encoding.lower() != "utf-8":
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except AttributeError:
        pass


# ════════════════════════════════════════════════════════════════════════════
# Sinh tep mau (PDF / DOCX) — ASCII-only cho console an toan
# ════════════════════════════════════════════════════════════════════════════

def _make_pdf(text_lines) -> bytes:
    """Tao file PDF toi thieu hop le (PDF 1.4) voi nhieu dong van ban."""
    def _escape(line: str) -> str:
        safe = line.encode("ascii", errors="replace").decode("ascii")
        return safe.replace("\\", r"\\").replace("(", r"\(").replace(")", r"\)")

    parts = ["BT", "/F1 11 Tf", "72 740 Td"]
    for i, line in enumerate(text_lines):
        if i > 0:
            parts.append("0 -16 Td")
        parts.append(f"({_escape(line)}) Tj")
    parts.append("ET")
    content_stream = "\n".join(parts).encode("ascii")

    objects = [
        b"1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n",
        b"2 0 obj\n<< /Type /Pages /Kids [3 0 R] /Count 1 >>\nendobj\n",
        (
            b"3 0 obj\n<< /Type /Page /Parent 2 0 R "
            b"/MediaBox [0 0 612 792] /Contents 4 0 R "
            b"/Resources << /Font << /F1 5 0 R >> >> >>\nendobj\n"
        ),
        (
            f"4 0 obj\n<< /Length {len(content_stream)} >>\nstream\n".encode("ascii")
            + content_stream
            + b"\nendstream\nendobj\n"
        ),
        b"5 0 obj\n<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>\nendobj\n",
    ]

    header = b"%PDF-1.4\n"
    body = b""
    offsets = []
    pos = len(header)
    for obj in objects:
        offsets.append(pos)
        body += obj
        pos += len(obj)

    xref_offset = len(header) + len(body)
    xref = f"xref\n0 {len(objects) + 1}\n0000000000 65535 f \n".encode("ascii")
    for off in offsets:
        xref += f"{off:010d} 00000 n \n".encode("ascii")

    trailer = (
        f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\n"
        f"startxref\n{xref_offset}\n%%EOF\n"
    ).encode("ascii")

    return header + body + xref + trailer


def _make_docx(paragraphs) -> bytes:
    """Tao file DOCX that bang python-docx (ho tro tieng Viet Unicode)."""
    from docx import Document

    document = Document()
    for paragraph in paragraphs:
        document.add_paragraph(paragraph)
    buffer = BytesIO()
    document.save(buffer)
    return buffer.getvalue()


DOCX_CONTENT_TYPE = (
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
)


def _pdf_upload(filename: str, lines) -> SimpleUploadedFile:
    return SimpleUploadedFile(filename, _make_pdf(lines), content_type="application/pdf")


def _docx_upload(filename: str, paragraphs) -> SimpleUploadedFile:
    return SimpleUploadedFile(
        filename, _make_docx(paragraphs), content_type=DOCX_CONTENT_TYPE
    )


# ════════════════════════════════════════════════════════════════════════════
# Command
# ════════════════════════════════════════════════════════════════════════════

class Command(BaseCommand):
    help = "Tao du lieu mau day du de demo he thong tuyen dung nhan su."

    def add_arguments(self, parser):
        parser.add_argument(
            "--reset",
            action="store_true",
            help="Xoa toan bo du lieu demo truoc khi tao lai.",
        )

    # ────────────────────────────────────────────────────────────────────────
    def handle(self, *args, **options):
        if options["reset"]:
            self._reset_demo_data()

        self.stdout.write("=== Tao du lieu demo ===")

        admin, hr, hr2 = self._create_accounts()
        candidates = self._create_candidates()
        self._create_companies(hr, hr2)
        categories = self._create_categories()
        jobs = self._create_jobs(hr, hr2, categories)
        cvs = self._create_cvs(candidates)
        apps = self._create_applications(jobs, candidates, cvs)
        self._create_schedules(apps, hr)
        self._create_notes(apps, hr)
        self._create_notifications(hr, hr2, candidates, jobs)
        self._create_audit_logs(admin, hr, jobs)
        self._score_jobs(jobs)

        self._print_summary()

    # ── 1. Tai khoan ────────────────────────────────────────────────────────
    def _create_accounts(self):
        admin = self._get_or_create_user(
            username="admin_demo", email="admin@demo.com",
            full_name="Quản trị viên", role="ADMIN", password="Admin@1234",
        )
        hr = self._get_or_create_user(
            username="hr_demo", email="hr@demo.com",
            full_name="Nguyễn Thu Hà", role="HR", password="Hr@1234",
        )
        hr2 = self._get_or_create_user(
            username="hr2_demo", email="hr2@demo.com",
            full_name="Phạm Quốc Bảo", role="HR", password="Hr2@1234",
        )
        # Tai khoan bi khoa de minh hoa (khong the dang nhap).
        self._get_or_create_user(
            username="locked_demo", email="locked@demo.com",
            full_name="Ứng viên bị khóa", role="CANDIDATE", password="Locked@1234",
            is_active=False,
        )
        return admin, hr, hr2

    def _create_candidates(self):
        from accounts.models import CandidateProfile
        from jobs.models import WorkMode

        data = [
            {
                "username": "candidate1_demo", "email": "candidate1@demo.com",
                "full_name": "Nguyễn Văn An",
                "profile": {
                    "desired_position": "Backend Developer",
                    "education": "Đại học Bách Khoa Hà Nội - Kỹ thuật phần mềm",
                    "experience": (
                        "3 năm phát triển backend với Python/Django, xây dựng REST API "
                        "và tối ưu truy vấn PostgreSQL cho hệ thống thương mại điện tử."
                    ),
                    "experience_years": 3,
                    "expected_salary": "20 - 28 triệu",
                    "living_area": "Cầu Giấy, Hà Nội",
                    "skills": "Python, Django, PostgreSQL, Docker, REST API",
                    "preferred_work_mode": WorkMode.ONSITE,
                    "preferred_category_slug": "backend",
                    "preferred_location": "Hà Nội",
                },
            },
            {
                "username": "candidate2_demo", "email": "candidate2@demo.com",
                "full_name": "Trần Thị Bình",
                "profile": {
                    "desired_position": "Frontend Developer",
                    "education": "Đại học Công nghệ - ĐHQGHN",
                    "experience": (
                        "2 năm phát triển giao diện web bằng ReactJS, thành thạo "
                        "JavaScript/TypeScript và xây dựng design system."
                    ),
                    "experience_years": 2,
                    "expected_salary": "15 - 20 triệu",
                    "living_area": "Thanh Xuân, Hà Nội",
                    "skills": "ReactJS, JavaScript, TypeScript, HTML, CSS",
                    "preferred_work_mode": WorkMode.HYBRID,
                    "preferred_category_slug": "frontend",
                    "preferred_location": "Hà Nội",
                },
            },
            {
                "username": "candidate3_demo", "email": "candidate3@demo.com",
                "full_name": "Lê Minh Châu",
                "profile": {
                    "desired_position": "Data Engineer",
                    "education": "Đại học Khoa học Tự nhiên - Khoa học dữ liệu",
                    "experience": (
                        "Kinh nghiệm xây dựng pipeline dữ liệu, huấn luyện mô hình "
                        "học máy cơ bản với Python và TensorFlow."
                    ),
                    "experience_years": 1,
                    "expected_salary": "18 - 24 triệu",
                    "living_area": "Quận 1, TP. Hồ Chí Minh",
                    "skills": "Python, Machine Learning, TensorFlow, SQL, Pandas",
                    "preferred_work_mode": WorkMode.REMOTE,
                    "preferred_category_slug": "data-ai",
                    "preferred_location": "Hồ Chí Minh",
                },
            },
        ]

        from jobs.models import JobCategory

        candidates = {}
        for item in data:
            user = self._get_or_create_user(
                username=item["username"], email=item["email"],
                full_name=item["full_name"], role="CANDIDATE", password="Cand@1234",
            )
            profile, _ = CandidateProfile.objects.get_or_create(user=user)
            pdata = dict(item["profile"])
            slug = pdata.pop("preferred_category_slug", None)
            for key, value in pdata.items():
                setattr(profile, key, value)
            if slug:
                category = JobCategory.objects.filter(slug=slug).first()
                if category:
                    profile.preferred_category = category
            profile.save()
            candidates[item["username"]] = user
            self.stdout.write(f"  [OK] Ho so ung vien: {item['full_name']}")
        return candidates

    def _create_companies(self, hr, hr2):
        from accounts.models import Company

        company1, created = Company.objects.get_or_create(
            owner=hr,
            defaults={
                "name": "Công ty Cổ phần Công nghệ TechVina",
                "tax_code": "0101234567",
                "address": "Tòa nhà Keangnam, Nam Từ Liêm",
                "city": "Hà Nội",
                "website": "https://techvina.example.com",
                "description": (
                    "TechVina là công ty phát triển phần mềm và giải pháp chuyển đổi số "
                    "cho doanh nghiệp, quy mô hơn 200 kỹ sư."
                ),
                "contact_email": "tuyendung@techvina.example.com",
            },
        )
        company2, created2 = Company.objects.get_or_create(
            owner=hr2,
            defaults={
                "name": "Công ty TNHH DigitalWave",
                "tax_code": "0309876543",
                "address": "Tòa nhà Bitexco, Quận 1",
                "city": "TP. Hồ Chí Minh",
                "website": "https://digitalwave.example.com",
                "description": (
                    "DigitalWave chuyên về sản phẩm mobile và phân tích dữ liệu "
                    "cho thị trường Đông Nam Á."
                ),
                "contact_email": "hr@digitalwave.example.com",
            },
        )
        self.stdout.write(f"  [{'OK' if created else '--'}] Cong ty: {company1.name}")
        self.stdout.write(f"  [{'OK' if created2 else '--'}] Cong ty: {company2.name}")
        return company1, company2

    # ── 2. Danh muc ─────────────────────────────────────────────────────────
    def _create_categories(self):
        from jobs.models import JobCategory

        names = [
            ("Backend", "backend"),
            ("Frontend", "frontend"),
            ("Fullstack", "fullstack"),
            ("Mobile", "mobile"),
            ("DevOps/Cloud", "devops-cloud"),
            ("QA/Tester", "qa-tester"),
            ("Data/AI", "data-ai"),
            ("UI/UX", "ui-ux"),
            ("Bảo mật", "bao-mat"),
            ("Business Analyst", "business-analyst"),
        ]
        categories = {}
        for name, slug in names:
            category, _ = JobCategory.objects.get_or_create(
                slug=slug, defaults={"name": name, "is_active": True}
            )
            categories[slug] = category
        self.stdout.write(f"  [OK] Danh muc IT: {len(categories)} muc")
        return categories

    # ── 3. Tin tuyen dung ───────────────────────────────────────────────────
    def _create_jobs(self, hr, hr2, categories):
        from accounts.models import Company

        company1 = Company.objects.get(owner=hr)
        company2 = Company.objects.get(owner=hr2)
        today = timezone.localdate()

        specs = [
            {
                "key": "backend",
                "company": company1, "created_by": hr,
                "title": "Backend Developer (Python/Django)",
                "category": categories["backend"], "location": "Hà Nội",
                "employment_type": "FULL_TIME", "work_mode": "ONSITE", "level": "MIDDLE",
                "experience_years": 2, "headcount": 2,
                "salary_min": 18, "salary_max": 30, "deadline": today + timedelta(days=25),
                "description": (
                    "Thiết kế và phát triển REST API cho hệ thống quản trị doanh nghiệp "
                    "bằng Python và Django. Phối hợp với team frontend và QA."
                ),
                "requirements": (
                    "- Thành thạo Python 3.x và Django\n"
                    "- Kinh nghiệm thiết kế REST API và tối ưu truy vấn PostgreSQL\n"
                    "- Hiểu biết Docker và Git"
                ),
                "benefits": "Lương 18-30 triệu, thưởng dự án, bảo hiểm sức khỏe.",
                "status": "OPEN",
            },
            {
                "key": "frontend",
                "company": company1, "created_by": hr,
                "title": "Frontend Developer (ReactJS)",
                "category": categories["frontend"], "location": "Hà Nội",
                "employment_type": "FULL_TIME", "work_mode": "HYBRID", "level": "JUNIOR",
                "experience_years": 1, "headcount": 2,
                "salary_min": 12, "salary_max": 20, "deadline": today + timedelta(days=2),
                "description": (
                    "Phát triển giao diện web bằng ReactJS, làm việc cùng team thiết kế "
                    "để xây dựng trải nghiệm người dùng mượt mà."
                ),
                "requirements": (
                    "- Thành thạo ReactJS, JavaScript/TypeScript\n"
                    "- Hiểu biết HTML5, CSS3 và responsive\n"
                    "- Có tinh thần học hỏi"
                ),
                "benefits": "Lương 12-20 triệu, làm hybrid 2 ngày/tuần.",
                "status": "OPEN",
            },
            {
                "key": "devops",
                "company": company1, "created_by": hr,
                "title": "DevOps Engineer (Remote)",
                "category": categories["devops-cloud"], "location": "Toàn quốc",
                "employment_type": "FULL_TIME", "work_mode": "REMOTE", "level": "SENIOR",
                "experience_years": 4, "headcount": 1,
                "salary_min": None, "salary_max": None, "deadline": today + timedelta(days=20),
                "description": (
                    "Xây dựng và vận hành hạ tầng CI/CD, giám sát hệ thống trên cloud. "
                    "Vị trí làm việc từ xa toàn thời gian."
                ),
                "requirements": (
                    "- Thành thạo Docker, Kubernetes, CI/CD\n"
                    "- Kinh nghiệm AWS hoặc GCP\n"
                    "- Kỹ năng tự chủ cao"
                ),
                "benefits": "Lương thỏa thuận theo năng lực, làm việc từ xa.",
                "status": "OPEN",
            },
            {
                "key": "qa",
                "company": company1, "created_by": hr,
                "title": "Chuyên viên QA/Tester",
                "category": categories["qa-tester"], "location": "Đà Nẵng",
                "employment_type": "FULL_TIME", "work_mode": "ONSITE", "level": "FRESHER",
                "experience_years": 0, "headcount": 1,
                "salary_min": 8, "salary_max": 12, "deadline": today + timedelta(days=18),
                "description": (
                    "Kiểm thử chức năng và hồi quy cho các sản phẩm web, viết test case "
                    "và phối hợp xử lý lỗi với team phát triển."
                ),
                "requirements": (
                    "- Hiểu quy trình kiểm thử phần mềm\n"
                    "- Biết viết test case, báo cáo lỗi\n"
                    "- Cẩn thận, tỉ mỉ"
                ),
                "benefits": "Lương 8-12 triệu, đào tạo cho fresher.",
                "status": "OPEN",
            },
            {
                "key": "intern-backend",
                "company": company1, "created_by": hr,
                "title": "Thực tập sinh Backend",
                "category": categories["backend"], "location": "Hà Nội",
                "employment_type": "INTERN", "work_mode": "ONSITE", "level": "INTERN",
                "experience_years": 0, "headcount": 1,
                "salary_min": 3, "salary_max": 5, "deadline": today + timedelta(days=20),
                "description": (
                    "Tham gia hỗ trợ phát triển API nhỏ và viết tài liệu kỹ thuật "
                    "dưới sự hướng dẫn của mentor."
                ),
                "requirements": (
                    "- Biết Python cơ bản\n"
                    "- Ham học hỏi, có thời gian 3 buổi/tuần"
                ),
                "benefits": "Phụ cấp 3-5 triệu, có cơ hội lên chính thức.",
                "status": "DRAFT",
            },
            {
                "key": "data-engineer",
                "company": company1, "created_by": hr,
                "title": "Data Engineer",
                "category": categories["data-ai"], "location": "Hà Nội",
                "employment_type": "FULL_TIME", "work_mode": "ONSITE", "level": "MIDDLE",
                "experience_years": 2, "headcount": 1,
                "salary_min": 20, "salary_max": 35, "deadline": today + timedelta(days=10),
                "description": (
                    "Xây dựng pipeline ETL và kho dữ liệu phục vụ báo cáo phân tích. "
                    "Tin đã đóng sau khi tuyển đủ."
                ),
                "requirements": (
                    "- Thành thạo SQL, Python\n"
                    "- Kinh nghiệm với Spark hoặc Airflow"
                ),
                "benefits": "Lương 20-35 triệu.",
                "status": "CLOSED",
            },
            {
                "key": "security",
                "company": company1, "created_by": hr,
                "title": "Chuyên viên Bảo mật thông tin",
                "category": categories["bao-mat"], "location": "Hà Nội",
                "employment_type": "FULL_TIME", "work_mode": "ONSITE", "level": "SENIOR",
                "experience_years": 4, "headcount": 1,
                "salary_min": 25, "salary_max": 40, "deadline": today + timedelta(days=15),
                "description": (
                    "Đánh giá và xử lý lỗ hổng bảo mật, xây dựng chính sách an toàn "
                    "thông tin cho hệ thống."
                ),
                "requirements": (
                    "- Kinh nghiệm pentest, SAST/DAST\n"
                    "- Hiểu biết OWASP Top 10"
                ),
                "benefits": "Lương 25-40 triệu, thưởng theo dự án.",
                "status": "CLOSED",
                "admin_closed": True,
                "admin_note": (
                    "Tin có dấu hiệu vi phạm quy định đăng tuyển (mô tả chưa đầy đủ, "
                    "nghi vấn sao chép). Quản trị viên đóng để rà soát."
                ),
            },
            {
                "key": "mobile",
                "company": company2, "created_by": hr2,
                "title": "Mobile Developer (Flutter)",
                "category": categories["mobile"], "location": "TP. Hồ Chí Minh",
                "employment_type": "FULL_TIME", "work_mode": "HYBRID", "level": "MIDDLE",
                "experience_years": 2, "headcount": 2,
                "salary_min": 15, "salary_max": 25, "deadline": today + timedelta(days=22),
                "description": (
                    "Phát triển ứng dụng di động đa nền tảng bằng Flutter cho sản phẩm "
                    "thương mại điện tử."
                ),
                "requirements": (
                    "- Thành thạo Flutter/Dart\n"
                    "- Có sản phẩm đã phát hành trên store"
                ),
                "benefits": "Lương 15-25 triệu, làm hybrid.",
                "status": "OPEN",
            },
            {
                "key": "ba",
                "company": company2, "created_by": hr2,
                "title": "Business Analyst",
                "category": categories["business-analyst"], "location": "TP. Hồ Chí Minh",
                "employment_type": "FULL_TIME", "work_mode": "ONSITE", "level": "JUNIOR",
                "experience_years": 1, "headcount": 1,
                "salary_min": 12, "salary_max": 18, "deadline": today + timedelta(days=30),
                "description": (
                    "Phân tích yêu cầu nghiệp vụ, viết tài liệu đặc tả và phối hợp "
                    "giữa khách hàng với đội phát triển."
                ),
                "requirements": (
                    "- Kỹ năng phân tích và giao tiếp tốt\n"
                    "- Biết vẽ use case, user story"
                ),
                "benefits": "Lương 12-18 triệu, môi trường trẻ trung.",
                "status": "OPEN",
            },
        ]

        jobs = {}
        for spec in specs:
            key = spec.pop("key")
            job, created = self._upsert_job(spec)
            jobs[key] = job
            self.stdout.write(f"  [{'OK' if created else '--'}] Tin: {job.title}")
        return jobs

    def _upsert_job(self, spec):
        from jobs.models import JobPost

        job = JobPost.objects.filter(
            title=spec["title"], created_by=spec["created_by"]
        ).first()
        if job is None:
            job = JobPost.objects.create(**spec)
            return job, True
        for field, value in spec.items():
            setattr(job, field, value)
        job.save()
        return job, False

    # ── 4. CV mau ───────────────────────────────────────────────────────────
    def _create_cvs(self, candidates):
        from accounts.models import CandidateCV
        from accounts.services import create_candidate_cv

        pdf_backend = [
            "NGUYEN VAN AN - BACKEND DEVELOPER",
            "Email: candidate1@demo.com  |  Phone: 0912345678",
            "",
            "SUMMARY",
            "Backend developer with 3 years of experience building REST APIs",
            "with Python and Django for e-commerce platforms.",
            "",
            "SKILLS",
            "Python, Django, PostgreSQL, Docker, REST API, Git, Redis",
            "",
            "EXPERIENCE",
            "Backend Developer - ShopOnline JSC (2022 - 2025)",
            "- Built REST APIs serving 2 million requests per day.",
            "- Optimized PostgreSQL queries reducing latency by 40 percent.",
            "",
            "EDUCATION",
            "Hanoi University of Science and Technology - Software Engineering",
        ]
        docx_frontend = [
            "TRẦN THỊ BÌNH - FRONTEND DEVELOPER",
            "Email: candidate2@demo.com | Điện thoại: 0987654321",
            "Kinh nghiệm 2 năm phát triển giao diện web bằng ReactJS và TypeScript.",
            "Thành thạo HTML5, CSS3, xây dựng design system và tối ưu hiệu năng.",
            "Kỹ năng: ReactJS, JavaScript, TypeScript, Redux, HTML, CSS, Git.",
            "Dự án: Xây dựng bảng điều khiển quản trị cho hệ thống bán hàng đa kênh.",
            "Học vấn: Đại học Công nghệ - Đại học Quốc gia Hà Nội.",
        ]
        pdf_data = [
            "LE MINH CHAU - DATA ENGINEER",
            "Email: candidate3@demo.com | Phone: 0905123456",
            "Data engineer with experience in ETL pipelines and machine learning.",
            "Skills: Python, SQL, Pandas, TensorFlow, Apache Airflow, Spark.",
            "Built data pipelines processing 50GB daily for analytics dashboards.",
            "Education: University of Science - Data Science.",
        ]
        docx_empty = [
            "CV sơ lược.",
        ]

        plan = {
            "candidate1_demo": [
                ("CV Backend Python", _pdf_upload("cv_an_backend.pdf", pdf_backend), True),
                ("CV Backend (bản đầy đủ)", _docx_upload(
                    "cv_an_full.docx",
                    [
                        "NGUYỄN VĂN AN - BACKEND DEVELOPER",
                        "Kinh nghiệm 3 năm phát triển backend với Python và Django.",
                        "Kỹ năng: Python, Django, PostgreSQL, Docker, REST API, Redis.",
                        "Từng tối ưu truy vấn giúp giảm 40% độ trễ hệ thống.",
                    ],
                ), False),
            ],
            "candidate2_demo": [
                ("CV Frontend ReactJS", _docx_upload("cv_binh_frontend.docx", docx_frontend), True),
            ],
            "candidate3_demo": [
                ("CV Data Engineer", _pdf_upload("cv_chau_data.pdf", pdf_data), True),
                ("CV gần như rỗng (minh họa)", _docx_upload(
                    "cv_chau_empty.docx", docx_empty
                ), False),
            ],
        }

        cvs = {}
        for username, items in plan.items():
            candidate = candidates[username]
            cvs[username] = {}
            for title, upload, is_default in items:
                existing = CandidateCV.objects.filter(
                    candidate=candidate, title=title
                ).first()
                if existing:
                    cvs[username][title] = existing
                    self.stdout.write(f"  [--] CV da ton tai: {title}")
                    continue
                cv = create_candidate_cv(candidate, title, upload, is_default=is_default)
                cvs[username][title] = cv
                self.stdout.write(
                    f"  [OK] CV: {title} ({cv.extraction_status})"
                )
        return cvs

    # ── 5. Ho so ung tuyen ──────────────────────────────────────────────────
    def _create_applications(self, jobs, candidates, cvs):
        from applications.models import Application, ApplicationStatusHistory

        # (job_key, candidate, cv_title, trang_thai_cuoi, chuoi_chuyen_tiep)
        specs = [
            ("backend", "candidate1_demo", "CV Backend Python", "OFFERED",
             [("APPLIED", "REVIEWING", "hr"), ("REVIEWING", "INTERVIEW", "hr"),
              ("INTERVIEW", "OFFERED", "hr")]),
            ("backend", "candidate3_demo", "CV Data Engineer", "APPLIED", []),
            ("frontend", "candidate2_demo", "CV Frontend ReactJS", "INTERVIEW",
             [("APPLIED", "REVIEWING", "hr"), ("REVIEWING", "INTERVIEW", "hr")]),
            ("frontend", "candidate1_demo", "CV Backend (bản đầy đủ)", "INTERVIEW",
             [("APPLIED", "REVIEWING", "hr"), ("REVIEWING", "INTERVIEW", "hr")]),
            ("devops", "candidate1_demo", "CV Backend Python", "APPLIED", []),
            ("qa", "candidate2_demo", "CV Frontend ReactJS", "OFFERED",
             [("APPLIED", "REVIEWING", "hr"), ("REVIEWING", "INTERVIEW", "hr"),
              ("INTERVIEW", "OFFERED", "hr")]),
            ("qa", "candidate1_demo", "CV Backend Python", "HIRED",
             [("APPLIED", "REVIEWING", "hr"), ("REVIEWING", "INTERVIEW", "hr"),
              ("INTERVIEW", "OFFERED", "hr"), ("OFFERED", "HIRED", "hr")]),
            ("mobile", "candidate2_demo", "CV Frontend ReactJS", "REJECTED",
             [("APPLIED", "REVIEWING", "hr"), ("REVIEWING", "REJECTED", "hr")]),
            ("mobile", "candidate3_demo", "CV Data Engineer", "APPLIED", []),
            ("ba", "candidate3_demo", "CV Data Engineer", "WITHDRAWN",
             [("APPLIED", "WITHDRAWN", "candidate")]),
            ("data-engineer", "candidate3_demo", "CV gần như rỗng (minh họa)", "REVIEWING",
             [("APPLIED", "REVIEWING", "hr")]),
        ]

        apps = {}
        for job_key, username, cv_title, final_status, flow in specs:
            job = jobs[job_key]
            candidate = candidates[username]
            cv = cvs[username][cv_title]

            app, created = Application.objects.get_or_create(
                job_post=job, candidate=candidate,
                defaults={"cv": cv, "current_status": Application.Status.APPLIED},
            )
            apps[(job_key, username)] = app
            if not created:
                self.stdout.write(f"  [--] Ho so da ton tai: {username} -> {job.title}")
                continue

            ApplicationStatusHistory.objects.create(
                application=app, from_status=None,
                to_status=Application.Status.APPLIED, changed_by=candidate,
                note="Ứng viên nộp hồ sơ.",
            )
            for from_status, to_status, who in flow:
                actor = candidate if who == "candidate" else job.created_by
                ApplicationStatusHistory.objects.create(
                    application=app, from_status=from_status, to_status=to_status,
                    changed_by=actor,
                    note=self._status_note(to_status),
                )

            if app.current_status != final_status:
                Application.objects.filter(pk=app.pk).update(current_status=final_status)
                app.current_status = final_status
            self.stdout.write(
                f"  [OK] Ho so: {username} -> {job.title} [{final_status}]"
            )
        return apps

    @staticmethod
    def _status_note(status):
        from applications.models import Application

        notes = {
            Application.Status.REVIEWING: "HR chuyển sang đang xem xét.",
            Application.Status.INTERVIEW: "HR mời phỏng vấn.",
            Application.Status.OFFERED: "HR gửi đề nghị nhận việc.",
            Application.Status.HIRED: "Ứng viên đồng ý nhận việc.",
            Application.Status.REJECTED: "HR từ chối hồ sơ.",
            Application.Status.WITHDRAWN: "Ứng viên rút hồ sơ.",
        }
        return notes.get(status, "")

    # ── 6. Lich phong van ───────────────────────────────────────────────────
    def _create_schedules(self, apps, hr):
        from applications.models import InterviewSchedule

        now = timezone.now()
        specs = [
            (("frontend", "candidate2_demo"), "Vòng 1 - Phỏng vấn kỹ thuật",
             InterviewSchedule.Status.CONFIRMED, now + timedelta(days=3),
             InterviewSchedule.Mode.ONLINE, "Google Meet", 0, None, ""),
            (("backend", "candidate1_demo"), "Vòng 2 - Phỏng vấn chuyên môn",
             InterviewSchedule.Status.PROPOSED, now + timedelta(days=6),
             InterviewSchedule.Mode.OFFLINE, "Văn phòng TechVina", 0, None, ""),
            (("frontend", "candidate1_demo"), "Vòng 1 - Sàng lọc",
             InterviewSchedule.Status.RESCHEDULE_REQUESTED, now + timedelta(days=5),
             InterviewSchedule.Mode.ONLINE, "Zoom", 1, now + timedelta(days=4),
             "Trùng lịch công tác, xin đổi sang ngày khác."),
        ]

        created_count = 0
        for key, round_name, status, scheduled_at, mode, location, reschedule_count, \
                requested_time, request_reason in specs:
            app = apps.get(key)
            if app is None:
                continue
            _, created = InterviewSchedule.objects.get_or_create(
                application=app, round_name=round_name,
                defaults={
                    "scheduled_at": scheduled_at, "duration_minutes": 60, "mode": mode,
                    "location": location, "status": status, "created_by": hr,
                    "reschedule_count": reschedule_count,
                    "requested_time": requested_time,
                    "request_reason": request_reason,
                },
            )
            if created:
                created_count += 1
        self.stdout.write(f"  [OK] Lich phong van: {created_count} lich moi")

    # ── 7. Ghi chu phong van ────────────────────────────────────────────────
    def _create_notes(self, apps, hr):
        from applications.models import InterviewNote

        specs = [
            (("backend", "candidate1_demo"), "Đánh giá vòng 1",
             "Nền tảng Python tốt, tư duy rõ ràng, phù hợp văn hóa công ty.",
             "SUITABLE", True),
            (("frontend", "candidate2_demo"), "Ghi chú nội bộ vòng 1",
             "Kỹ năng React tốt nhưng cần cải thiện giao tiếp tiếng Anh.",
             "CONSIDERING", False),
            (("qa", "candidate2_demo"), "Xác nhận đề nghị nhận việc",
             "Ứng viên đã đồng ý lời đề nghị, chờ ký hợp đồng.",
             "SUITABLE", True),
        ]

        created_count = 0
        for key, title, content, feedback, visible in specs:
            app = apps.get(key)
            if app is None:
                continue
            _, created = InterviewNote.objects.get_or_create(
                application=app, title=title,
                defaults={
                    "content": content, "created_by": hr,
                    "feedback_result": feedback,
                    "is_visible_to_candidate": visible,
                },
            )
            if created:
                created_count += 1
        self.stdout.write(f"  [OK] Ghi chu phong van: {created_count} ghi chu moi")

    # ── 8. Thong bao ────────────────────────────────────────────────────────
    def _create_notifications(self, hr, hr2, candidates, jobs):
        from notifications.services import NotificationType, notify

        created_count = 0

        def _make(recipient, ntype, title, message, link=""):
            nonlocal created_count
            from notifications.models import Notification

            if Notification.objects.filter(
                recipient=recipient, type=ntype, title=title
            ).exists():
                return
            notify(recipient, ntype, title, message, link)
            created_count += 1

        hr_c1 = jobs["backend"].created_by
        _make(
            hr_c1, NotificationType.NEW_APPLICATION,
            "Có hồ sơ ứng tuyển mới",
            "Ứng viên Nguyễn Văn An đã nộp hồ sơ cho tin "
            f'"{jobs["backend"].title}".',
        )
        _make(
            candidates["candidate1_demo"], NotificationType.STATUS_CHANGED,
            "Hồ sơ của bạn đã được cập nhật",
            f'Hồ sơ cho tin "{jobs["backend"].title}" đã chuyển sang trạng thái '
            "Đề nghị nhận việc.",
        )
        _make(
            candidates["candidate2_demo"], NotificationType.INTERVIEW_SCHEDULED,
            "Lịch phỏng vấn mới",
            f'Bạn có lịch phỏng vấn cho vị trí "{jobs["frontend"].title}".',
        )
        _make(
            hr, NotificationType.INTERVIEW_RESCHEDULE_REQUEST,
            "Ứng viên đề nghị đổi lịch",
            "Ứng viên đề nghị đổi lịch phỏng vấn cho một hồ sơ.",
        )
        _make(
            hr, NotificationType.JOB_CLOSED,
            "Tin tuyển dụng bị đóng bởi quản trị viên",
            f'Tin "{jobs["security"].title}" đã bị quản trị viên đóng '
            "để rà soát.",
        )
        _make(
            hr2, NotificationType.NEW_APPLICATION,
            "Có hồ sơ ứng tuyển mới",
            f'Có ứng viên nộp hồ sơ cho tin "{jobs["mobile"].title}".',
        )
        self.stdout.write(f"  [OK] Thong bao: {created_count} thong bao moi")

    # ── 9. Nhat ky thao tac ─────────────────────────────────────────────────
    def _create_audit_logs(self, admin, hr, jobs):
        from notifications.models import AuditLog
        from notifications.services import AuditAction, audit

        specs = [
            (admin, AuditAction.JOB_ADMIN_CLOSED, jobs["security"],
             "OPEN -> CLOSED; lý do: vi phạm quy định đăng tuyển"),
            (admin, AuditAction.USER_LOCKED, None,
             "Khóa tài khoản locked@demo.com để minh họa."),
            (hr, AuditAction.JOB_CLOSED, jobs["data-engineer"],
             "OPEN -> CLOSED; đã tuyển đủ chỉ tiêu"),
            (hr, AuditAction.JOB_PUBLISHED, jobs["backend"],
             "DRAFT -> OPEN (đăng tin tuyển dụng)"),
        ]

        created_count = 0
        for actor, action, target, detail in specs:
            target_type = target.__class__.__name__ if target is not None else "User"
            target_id = str(target.pk) if target is not None else "locked@demo.com"
            if AuditLog.objects.filter(
                actor=actor, action=action, target_id=target_id
            ).exists():
                continue
            audit(actor, action, target=target, detail=detail,
                  target_type=target_type, target_id=target_id)
            created_count += 1
        self.stdout.write(f"  [OK] Nhat ky: {created_count} dong moi")

    # ── 10. Cham diem CV ────────────────────────────────────────────────────
    def _score_jobs(self, jobs):
        from applications.services import rescore_job

        self.stdout.write("Dang cham diem CV...")
        for job in jobs.values():
            if not job.applications.exists():
                continue
            try:
                rescore_job(job)
                self.stdout.write(f"  [OK] Cham diem: {job.title}")
            except Exception as exc:  # noqa: BLE001
                self.stdout.write(f"  [!!] Loi cham diem {job.title}: {exc}")

    # ── Helpers ─────────────────────────────────────────────────────────────
    def _get_or_create_user(self, username, email, full_name, role, password,
                            is_active=True):
        from accounts.models import User

        user, created = User.objects.get_or_create(
            email=email.lower().strip(),
            defaults={
                "username": username, "full_name": full_name, "role": role,
                "is_active": is_active,
            },
        )
        if created:
            user.set_password(password)
            if role == "ADMIN":
                user.is_staff = True
                user.is_superuser = True
            user.save()
            self.stdout.write(f"  [OK] Tao user [{role}]: {email}")
        else:
            self.stdout.write(f"  [--] User da ton tai: {email}")
        return user

    def _reset_demo_data(self):
        from accounts.models import CandidateCV, Company, User
        from applications.models import Application
        from jobs.models import JobPost
        from notifications.models import AuditLog

        self.stdout.write("[!!] Dang xoa du lieu demo cu...")
        demo_emails = [
            "admin@demo.com", "hr@demo.com", "hr2@demo.com",
            "candidate1@demo.com", "candidate2@demo.com", "candidate3@demo.com",
            "locked@demo.com",
        ]
        demo_users = User.objects.filter(email__in=demo_emails)

        # Thu tu xoa theo rang buoc PROTECT.
        AuditLog.objects.filter(actor__in=demo_users).delete()
        Application.objects.filter(candidate__in=demo_users).delete()
        JobPost.objects.filter(created_by__in=demo_users).delete()
        # Xoa tep CV tren dia truoc khi xoa ban ghi.
        for cv in CandidateCV.objects.filter(candidate__in=demo_users):
            if cv.file:
                cv.file.delete(save=False)
        CandidateCV.objects.filter(candidate__in=demo_users).delete()
        Company.objects.filter(owner__in=demo_users).delete()
        demo_users.delete()
        self.stdout.write("  [OK] Da xoa du lieu demo cu.")

    def _print_summary(self):
        self.stdout.write("\n=== Tao du lieu demo thanh cong! ===")
        self.stdout.write("\nTai khoan demo:")
        self.stdout.write("  Admin    : admin@demo.com      / Admin@1234")
        self.stdout.write("  HR (cty1): hr@demo.com         / Hr@1234")
        self.stdout.write("  HR (cty2): hr2@demo.com        / Hr2@1234")
        self.stdout.write("  UV 1     : candidate1@demo.com / Cand@1234")
        self.stdout.write("  UV 2     : candidate2@demo.com / Cand@1234")
        self.stdout.write("  UV 3     : candidate3@demo.com / Cand@1234")
        self.stdout.write("  Bi khoa  : locked@demo.com     / Locked@1234")
        self.stdout.write("\nChay server: python manage.py runserver")
        self.stdout.write("   Truy cap: http://127.0.0.1:8000/")
