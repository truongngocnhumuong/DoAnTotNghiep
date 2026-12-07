"""
accounts/services.py

SubTask 12.5 — Kiểm tra tệp và trích xuất văn bản CV ngay lúc tải lên.

Bao gồm:
  • Kiểm tra tệp CV (phần mở rộng, dung lượng, magic bytes/cấu trúc, MIME).
  • Trích xuất văn bản: PDF bằng `pdfminer.six`, DOCX bằng `python-docx`.
  • Tiền xử lý văn bản dùng chung cho CV và JD.
  • Nghiệp vụ CV: tạo/đặt mặc định/xóa (tối đa 5 CV mỗi Ứng viên).

Quy tắc bất biến (xem spec.md mục "Kiểm tra tệp CV"):
  • Chỉ nhận pdf/docx, tối đa 5 MB.
  • Không tin `content_type` của trình duyệt — kiểm tra nội dung thật.
  • Dưới 100 ký tự sau tiền xử lý → INSUFFICIENT_TEXT (vẫn lưu CV).
  • Không đọc được → EXTRACTION_FAILED (vẫn lưu CV).
"""

import logging
import os
import re
import zipfile

from django.core.exceptions import ValidationError

logger = logging.getLogger(__name__)

# ────────────────────────────────────────────────────────────────────────────
# Hằng số
# ────────────────────────────────────────────────────────────────────────────
MIN_TEXT_LENGTH = 100                       # ký tự sau tiền xử lý
MAX_SIZE_BYTES = 5 * 1024 * 1024            # 5 MB
MAX_CV_PER_CANDIDATE = 5
ALLOWED_EXTENSIONS = {"pdf", "docx"}

PDF_MAGIC = b"%PDF"
DOCX_REQUIRED_ENTRY = "[Content_Types].xml"

ALLOWED_CONTENT_TYPES = {
    "application/pdf",
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    "application/octet-stream",             # trình duyệt đôi khi gửi kiểu này
}


# ════════════════════════════════════════════════════════════════════════════
# Tiền xử lý văn bản (dùng chung CV và JD)
# ════════════════════════════════════════════════════════════════════════════

def preprocess_text(text: str) -> str:
    """Chuẩn hóa văn bản: lowercase, bỏ ký tự đặc biệt, gộp khoảng trắng."""
    if not text:
        return ""
    text = text.lower()
    text = re.sub(r"[^\w\s]", " ", text, flags=re.UNICODE)
    text = re.sub(r"\s+", " ", text)
    return text.strip()


# ════════════════════════════════════════════════════════════════════════════
# Trích xuất văn bản
# ════════════════════════════════════════════════════════════════════════════

def extract_text_from_pdf(file_path: str) -> str:
    """Trích xuất văn bản PDF bằng pdfminer.six (KHÔNG dùng PyPDF2)."""
    from pdfminer.high_level import extract_text as pdfminer_extract

    return pdfminer_extract(file_path) or ""


def extract_text_from_docx(file_path: str) -> str:
    """Trích xuất văn bản DOCX bằng python-docx (đọc cả đoạn văn và bảng)."""
    import docx

    doc = docx.Document(file_path)
    parts = [para.text for para in doc.paragraphs if para.text.strip()]
    for table in doc.tables:
        for row in table.rows:
            for cell in row.cells:
                cell_text = cell.text.strip()
                if cell_text:
                    parts.append(cell_text)
    return "\n".join(parts)


def _extract_from_path(file_path: str) -> str:
    ext = os.path.splitext(file_path)[1].lower()
    if ext == ".pdf":
        return extract_text_from_pdf(file_path)
    if ext == ".docx":
        return extract_text_from_docx(file_path)
    raise ValueError(f"Định dạng tệp không hỗ trợ: {ext}")


def extract_cv_text(file_field):
    """
    Trích xuất văn bản từ `FileField` của CandidateCV.

    Trả về tuple `(text, status)` với `status` là `CandidateCV.ExtractionStatus`:
      - OK — trích xuất thành công và đủ ngưỡng 100 ký tự
      - INSUFFICIENT_TEXT — đọc được nhưng quá ít chữ
      - EXTRACTION_FAILED — không đọc được tệp
    """
    from accounts.models import CandidateCV

    try:
        path = file_field.path
    except (ValueError, AttributeError):
        return "", CandidateCV.ExtractionStatus.EXTRACTION_FAILED

    if not path or not os.path.isfile(path):
        return "", CandidateCV.ExtractionStatus.EXTRACTION_FAILED

    try:
        raw_text = _extract_from_path(path)
    except Exception as exc:  # noqa: BLE001 — mọi lỗi thư viện đều là EXTRACTION_FAILED
        logger.warning("Trích xuất CV thất bại (%s): %s", path, exc)
        return "", CandidateCV.ExtractionStatus.EXTRACTION_FAILED

    processed = preprocess_text(raw_text)
    if len(processed) < MIN_TEXT_LENGTH:
        return raw_text or "", CandidateCV.ExtractionStatus.INSUFFICIENT_TEXT

    return raw_text, CandidateCV.ExtractionStatus.OK


# ════════════════════════════════════════════════════════════════════════════
# Kiểm tra tệp tải lên
# ════════════════════════════════════════════════════════════════════════════

def _get_extension(filename: str) -> str:
    parts = filename.rsplit(".", 1)
    return parts[-1].lower() if len(parts) == 2 else ""


def _validate_pdf_magic(file_obj) -> bool:
    file_obj.seek(0)
    header = file_obj.read(4)
    file_obj.seek(0)
    return header == PDF_MAGIC


def _validate_docx_structure(file_obj) -> bool:
    file_obj.seek(0)
    try:
        with zipfile.ZipFile(file_obj, "r") as zf:
            names = zf.namelist()
            has_content_types = DOCX_REQUIRED_ENTRY in names
            has_word_dir = any(n.startswith("word/") for n in names)
            return has_content_types and has_word_dir
    except Exception:  # noqa: BLE001
        return False
    finally:
        file_obj.seek(0)


def validate_cv_upload(uploaded_file):
    """
    Kiểm tra tệp CV theo thứ tự ở spec.md. Raise `ValidationError` nếu sai.
    Trả về chính `uploaded_file` nếu hợp lệ.
    """
    if not uploaded_file:
        raise ValidationError("Vui lòng chọn tệp CV.")

    # 1. Dung lượng
    if uploaded_file.size == 0:
        raise ValidationError("Tệp CV rỗng, vui lòng chọn tệp khác.")
    if uploaded_file.size > MAX_SIZE_BYTES:
        raise ValidationError(
            f"Tệp quá lớn ({uploaded_file.size / 1024 / 1024:.1f} MB). "
            "Dung lượng tối đa cho phép là 5 MB."
        )

    # 2. Phần mở rộng
    ext = _get_extension(uploaded_file.name)
    if ext not in ALLOWED_EXTENSIONS:
        raise ValidationError(
            f'Định dạng tệp ".{ext}" không được hỗ trợ. Chỉ chấp nhận .pdf hoặc .docx.'
        )

    # 3. Nội dung thật
    if ext == "pdf":
        if not _validate_pdf_magic(uploaded_file):
            raise ValidationError(
                "Tệp không phải là PDF hợp lệ (nội dung không đúng định dạng)."
            )
    else:  # docx
        if not _validate_docx_structure(uploaded_file):
            raise ValidationError(
                "Tệp không phải là DOCX hợp lệ (cấu trúc ZIP/Word không đúng)."
            )

    # 4. content_type (đã xác minh nội dung nên chấp nhận octet-stream/rỗng)
    content_type = getattr(uploaded_file, "content_type", "") or ""
    if content_type and content_type not in ALLOWED_CONTENT_TYPES:
        raise ValidationError(
            f'Kiểu tệp "{content_type}" không được hỗ trợ. '
            "Vui lòng tải lên tệp PDF hoặc DOCX hợp lệ."
        )

    return uploaded_file


# ════════════════════════════════════════════════════════════════════════════
# Nghiệp vụ CV của Ứng viên
# ════════════════════════════════════════════════════════════════════════════

def create_candidate_cv(candidate, title: str, uploaded_file, is_default: bool = False):
    """
    Tạo một CV mới cho Ứng viên: lưu tệp (tên UUID) rồi trích xuất văn bản.
    CV đầu tiên tự động là mặc định.
    """
    from accounts.models import CandidateCV

    existing_count = CandidateCV.objects.filter(candidate=candidate).count()
    if existing_count >= MAX_CV_PER_CANDIDATE:
        raise ValidationError(
            f"Mỗi ứng viên chỉ được có tối đa {MAX_CV_PER_CANDIDATE} CV. "
            "Vui lòng xóa bớt một CV chưa dùng."
        )

    make_default = is_default or existing_count == 0
    if make_default:
        CandidateCV.objects.filter(candidate=candidate, is_default=True).update(
            is_default=False
        )

    cv = CandidateCV(
        candidate=candidate,
        title=title,
        original_name=uploaded_file.name,
        is_default=make_default,
    )
    cv.file = uploaded_file
    cv.save()

    text, status = extract_cv_text(cv.file)
    cv.cv_text = text or None
    cv.extraction_status = status
    cv.save(update_fields=["cv_text", "extraction_status"])
    return cv


def set_default_cv(cv):
    """Đặt `cv` làm CV mặc định; bỏ mặc định của các CV khác."""
    from accounts.models import CandidateCV

    CandidateCV.objects.filter(candidate=cv.candidate).exclude(pk=cv.pk).update(
        is_default=False
    )
    if not cv.is_default:
        cv.is_default = True
        cv.save(update_fields=["is_default"])
    return cv


def cv_is_used(cv) -> bool:
    """CV đã dùng trong ít nhất một hồ sơ ứng tuyển thì không được xóa."""
    return cv.applications.exists()


def delete_candidate_cv(cv):
    """
    Xóa CV theo quy tắc: không xóa CV đã dùng; nếu xóa CV mặc định thì
    CV mới nhất còn lại trở thành mặc định.
    """
    from accounts.models import CandidateCV

    if cv_is_used(cv):
        raise ValidationError(
            "Không thể xóa CV đã dùng để nộp hồ sơ. Bạn có thể tải lên CV khác."
        )

    candidate = cv.candidate
    was_default = cv.is_default
    file_field = cv.file
    cv.delete()
    if file_field:
        file_field.delete(save=False)

    if was_default:
        latest = (
            CandidateCV.objects.filter(candidate=candidate)
            .order_by("-uploaded_at")
            .first()
        )
        if latest:
            latest.is_default = True
            latest.save(update_fields=["is_default"])
