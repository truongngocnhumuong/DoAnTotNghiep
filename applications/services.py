"""
applications/services.py

Pipeline chấm điểm CV-JD bằng TF-IDF + Cosine Similarity (spec.md mục 7).

Trích xuất văn bản CV đã chuyển sang lúc tải CV (`accounts/services.py`); ở đây
chỉ đọc `cv.cv_text` và `cv.extraction_status` của `CandidateCV`.

Các hàm công khai:
  • `preprocess_text(text)`     — chuẩn hóa văn bản (dùng chung CV và JD).
  • `rescore_job(job_or_id)`    — tính lại điểm & thứ hạng toàn bộ hồ sơ của 1 tin.
  • `recompute_ranking(job)`    — bí danh của `rescore_job` (gọi sau khi rút hồ sơ).
  • `score_applications_for_job(job_post_id)` — bí danh tương thích ngược, dùng bởi
    `jobs/views.py::HRJobUpdateView._trigger_rescore`.

Quy tắc bất biến:
  • MIN_TEXT_LENGTH = 100 ký tự sau tiền xử lý → INSUFFICIENT_TEXT.
  • Corpus = [JD] + CV hợp lệ của hồ sơ KHÔNG `WITHDRAWN`, `extraction_status = OK`.
  • Chỉ fit ĐÚNG MỘT `TfidfVectorizer` trên toàn corpus của một tin.
  • Khi lỗi: SCORING_FAILED / EXTRACTION_FAILED / INSUFFICIENT_TEXT, điểm & thứ hạng NULL.
  • KHÔNG bao giờ gán `0` làm giá trị cho thất bại.
  • Cập nhật qua `Application.objects.filter().update()` để tránh trigger `full_clean()`
    constraint (application_score_only_when_scored).
"""

import logging
import re

from django.db import transaction

logger = logging.getLogger(__name__)

# ────────────────────────────────────────────────────────────────────────────
# Hằng số
# ────────────────────────────────────────────────────────────────────────────
MIN_TEXT_LENGTH = 100  # ký tự sau tiền xử lý; ít hơn → INSUFFICIENT_TEXT


# ════════════════════════════════════════════════════════════════════════════
# Tiền xử lý văn bản
# ════════════════════════════════════════════════════════════════════════════

def preprocess_text(text: str) -> str:
    """
    Chuẩn hóa văn bản trước khi đưa vào TF-IDF:
      1. Lowercase
      2. Loại bỏ ký tự đặc biệt (giữ chữ cái, số, khoảng trắng — bao gồm tiếng Việt)
      3. Thu gọn khoảng trắng thừa
      4. Strip đầu/cuối
    """
    if not text:
        return ""
    text = text.lower()
    text = re.sub(r"[^\w\s]", " ", text, flags=re.UNICODE)
    text = re.sub(r"\s+", " ", text)
    return text.strip()


# ════════════════════════════════════════════════════════════════════════════
# Tính lại điểm & thứ hạng cho toàn bộ corpus của một tin (spec.md mục 7 Bước 7)
# ════════════════════════════════════════════════════════════════════════════

def rescore_job(job_or_id) -> None:
    """
    Tính lại điểm phù hợp và thứ hạng cho tất cả hồ sơ của một `JobPost`.

    Tham số `job_or_id` có thể là `JobPost` hoặc khoá chính (int).

    Điều kiện hồ sơ hợp lệ tham gia corpus:
      - `current_status != WITHDRAWN`
      - `cv.extraction_status == OK`
      - `preprocess_text(cv.cv_text)` >= MIN_TEXT_LENGTH ký tự

    Hồ sơ không đủ điều kiện:
      - `EXTRACTION_FAILED` → scoring_status = EXTRACTION_FAILED
      - `INSUFFICIENT_TEXT` hoặc text quá ngắn → scoring_status = INSUFFICIENT_TEXT
      - còn lại (PENDING) → giữ PENDING
      Luôn đặt similarity_score = NULL, ranking_position = NULL (KHÔNG gán 0).

    Chạy trong `transaction.atomic()`.
    """
    from accounts.models import CandidateCV
    from applications.models import Application
    from jobs.models import JobPost

    # ── Lấy JobPost ──────────────────────────────────────────────────────
    if isinstance(job_or_id, JobPost):
        job = job_or_id
    else:
        try:
            job = JobPost.objects.get(pk=job_or_id)
        except JobPost.DoesNotExist:
            logger.error("rescore_job: JobPost id=%s không tồn tại.", job_or_id)
            return

    jd_processed = preprocess_text(job.jd_text_source())

    # ── Lấy tất cả hồ sơ của tin ─────────────────────────────────────────
    all_apps = list(Application.objects.filter(job_post=job).select_related("cv"))

    with transaction.atomic():
        # ── JD quá ngắn: giữ tất cả ở PENDING, không chấm ────────────────
        if len(jd_processed) < MIN_TEXT_LENGTH:
            logger.warning(
                "JD quá ngắn để chấm điểm [job=%s]: %d ký tự.", job.pk, len(jd_processed)
            )
            Application.objects.filter(pk__in=[a.pk for a in all_apps]).update(
                scoring_status=Application.ScoringStatus.PENDING,
                similarity_score=None,
                ranking_position=None,
            )
            return

        # ── Phân loại hồ sơ ──────────────────────────────────────────────
        # Hồ sơ WITHDRAWN không tham gia corpus và cũng không được xếp hạng.
        eligible = []                 # (app, processed_text) — tham gia corpus
        extraction_failed_ids = []
        insufficient_ids = []
        pending_ids = []

        for app in all_apps:
            cv = app.cv
            text = preprocess_text(cv.cv_text or "")
            is_eligible = (
                app.current_status != Application.Status.WITHDRAWN
                and cv.extraction_status == CandidateCV.ExtractionStatus.OK
                and len(text) >= MIN_TEXT_LENGTH
            )
            if is_eligible:
                eligible.append((app, text))
            elif cv.extraction_status == CandidateCV.ExtractionStatus.EXTRACTION_FAILED:
                extraction_failed_ids.append(app.pk)
            elif cv.extraction_status == CandidateCV.ExtractionStatus.INSUFFICIENT_TEXT or len(text) < MIN_TEXT_LENGTH:
                insufficient_ids.append(app.pk)
            else:
                # PENDING hoặc hồ sơ đã rút nhưng CV vẫn đọc được → gỡ khỏi xếp hạng
                pending_ids.append(app.pk)

        # Cập nhật hồ sơ không đủ điều kiện (điểm & thứ hạng NULL)
        if extraction_failed_ids:
            Application.objects.filter(pk__in=extraction_failed_ids).update(
                scoring_status=Application.ScoringStatus.EXTRACTION_FAILED,
                similarity_score=None,
                ranking_position=None,
            )
        if insufficient_ids:
            Application.objects.filter(pk__in=insufficient_ids).update(
                scoring_status=Application.ScoringStatus.INSUFFICIENT_TEXT,
                similarity_score=None,
                ranking_position=None,
            )
        if pending_ids:
            Application.objects.filter(pk__in=pending_ids).update(
                scoring_status=Application.ScoringStatus.PENDING,
                similarity_score=None,
                ranking_position=None,
            )

        # ── Không có CV hợp lệ → không fit ───────────────────────────────
        if not eligible:
            logger.info("Không có hồ sơ hợp lệ để chấm điểm [job=%s].", job.pk)
            return

        eligible_ids = [app.pk for app, _ in eligible]

        # ── Fit TF-IDF trên toàn corpus (JD ở index 0) ───────────────────
        try:
            from sklearn.feature_extraction.text import TfidfVectorizer
            from sklearn.metrics.pairwise import cosine_similarity

            corpus = [jd_processed] + [text for _, text in eligible]
            vectorizer = TfidfVectorizer(
                sublinear_tf=True,
                min_df=1,
                analyzer="word",
                token_pattern=r"(?u)\b\w+\b",
            )
            tfidf_matrix = vectorizer.fit_transform(corpus)
        except Exception as exc:  # noqa: BLE001 — lỗi thư viện/vector rỗng
            logger.error("TF-IDF fit thất bại [job=%s]: %s", job.pk, exc)
            Application.objects.filter(pk__in=eligible_ids).update(
                scoring_status=Application.ScoringStatus.SCORING_FAILED,
                similarity_score=None,
                ranking_position=None,
            )
            return

        # ── Cosine similarity: JD vs từng CV (giá trị ∈ [0, 1]) ──────────
        try:
            jd_vector = tfidf_matrix[0]
            cv_matrix = tfidf_matrix[1:]
            similarities = cosine_similarity(jd_vector, cv_matrix).flatten()
        except Exception as exc:  # noqa: BLE001
            logger.error("Tính cosine thất bại [job=%s]: %s", job.pk, exc)
            Application.objects.filter(pk__in=eligible_ids).update(
                scoring_status=Application.ScoringStatus.SCORING_FAILED,
                similarity_score=None,
                ranking_position=None,
            )
            return

        # ── Xếp hạng: điểm cao trước; hòa ưu tiên applied_at sớm rồi id nhỏ ─
        ranked_indexes = sorted(
            range(len(eligible)),
            key=lambda i: (-float(similarities[i]), eligible[i][0].applied_at, eligible[i][0].pk),
        )

        for rank, idx in enumerate(ranked_indexes, start=1):
            app = eligible[idx][0]
            Application.objects.filter(pk=app.pk).update(
                scoring_status=Application.ScoringStatus.SCORED,
                similarity_score=round(float(similarities[idx]), 6),
                ranking_position=rank,
            )

        logger.info(
            "Chấm điểm hoàn tất [job=%s]: %d hồ sơ được chấm.", job.pk, len(eligible)
        )


def recompute_ranking(job_post) -> None:
    """Bí danh của `rescore_job` — dùng sau khi một hồ sơ bị rút (mục 6.8)."""
    return rescore_job(job_post)


def score_applications_for_job(job_post_id) -> None:
    """
    Bí danh tương thích ngược của `rescore_job`.
    Được gọi bởi `jobs/views.py::HRJobUpdateView._trigger_rescore` khi JD thay đổi.
    """
    return rescore_job(job_post_id)
