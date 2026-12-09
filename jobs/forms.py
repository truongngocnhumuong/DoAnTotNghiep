from django import forms
from django.db.models import Q
from django.utils import timezone
from django.utils.text import slugify

from .models import JobCategory, JobPost


class JobCategoryForm(forms.ModelForm):
    """Form thêm/sửa danh mục ngành nghề dành cho Admin."""

    class Meta:
        model = JobCategory
        fields = ("name", "slug", "is_active")
        labels = {
            "name": "Tên danh mục",
            "slug": "Đường dẫn (slug)",
            "is_active": "Đang hiển thị cho Nhà tuyển dụng",
        }
        help_texts = {
            "slug": "Để trống để tự sinh từ tên danh mục.",
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["slug"].required = False
        for field in self.fields.values():
            if isinstance(field.widget, forms.CheckboxInput):
                field.widget.attrs.setdefault("class", "form-check-input")
            elif isinstance(field.widget, forms.Select):
                field.widget.attrs.setdefault("class", "form-select")
            else:
                field.widget.attrs.setdefault("class", "form-control")

    def clean(self):
        cleaned_data = super().clean()
        slug = (cleaned_data.get("slug") or "").strip()
        if not slug:
            slug = slugify(cleaned_data.get("name", ""))
        # Bảo đảm slug duy nhất (bỏ qua chính đối tượng đang sửa)
        base = slug
        existing = JobCategory.objects.exclude(pk=self.instance.pk)
        counter = 1
        while slug and existing.filter(slug=slug).exists():
            counter += 1
            slug = f"{base}-{counter}"
        cleaned_data["slug"] = slug
        return cleaned_data


class JobPostForm(forms.ModelForm):
    """Form tạo và chỉnh sửa nội dung tin tuyển dụng dành cho HR.

    Trạng thái tin không nhập trực tiếp ở đây mà do `jobs/services.py` quyết định
    theo hành động (Lưu nháp / Đăng / Đóng / Mở lại).
    """

    class Meta:
        model = JobPost
        fields = (
            "title",
            "category",
            "location",
            "employment_type",
            "work_mode",
            "level",
            "experience_years",
            "headcount",
            "salary_min",
            "salary_max",
            "deadline",
            "description",
            "requirements",
            "benefits",
            "poster_image",
        )
        labels = {
            "title": "Tiêu đề vị trí",
            "category": "Danh mục ngành nghề",
            "location": "Địa điểm (tỉnh/thành phố)",
            "employment_type": "Hình thức làm việc",
            "work_mode": "Chế độ làm việc",
            "level": "Cấp bậc",
            "experience_years": "Số năm kinh nghiệm",
            "headcount": "Chỉ tiêu tuyển dụng",
            "salary_min": "Lương tối thiểu (triệu VND)",
            "salary_max": "Lương tối đa (triệu VND)",
            "deadline": "Hạn nộp hồ sơ",
            "description": "Mô tả công việc",
            "requirements": "Yêu cầu ứng viên",
            "benefits": "Quyền lợi",
            "poster_image": "Ảnh poster (tùy chọn)",
        }
        widgets = {
            "deadline": forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d"),
            "description": forms.Textarea(attrs={"rows": 6}),
            "requirements": forms.Textarea(attrs={"rows": 6}),
            "benefits": forms.Textarea(attrs={"rows": 4}),
        }
        help_texts = {
            "headcount": "Số lượng ứng viên cần tuyển.",
            "salary_min": "Để trống cả hai ô nếu mức lương thỏa thuận.",
            "salary_max": "Để trống cả hai ô nếu mức lương thỏa thuận.",
            "poster_image": "Ảnh JPG/PNG, dung lượng tối đa 2 MB.",
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Chỉ cho chọn danh mục đang hoạt động (giữ danh mục hiện tại nếu đã ẩn)
        condition = Q(is_active=True)
        current = self.instance.category_id if self.instance.pk else None
        if current:
            condition |= Q(pk=current)
        self.fields["category"].queryset = JobCategory.objects.filter(condition)
        self.fields["deadline"].input_formats = ["%Y-%m-%d"]
        # Bootstrap
        for field in self.fields.values():
            if isinstance(field.widget, forms.CheckboxInput):
                field.widget.attrs.setdefault("class", "form-check-input")
            elif isinstance(field.widget, forms.Select):
                field.widget.attrs.setdefault("class", "form-select")
            else:
                field.widget.attrs.setdefault("class", "form-control")

    def clean(self):
        cleaned_data = super().clean()
        salary_min = cleaned_data.get("salary_min")
        salary_max = cleaned_data.get("salary_max")
        if salary_min is not None and salary_max is not None and salary_min > salary_max:
            self.add_error(
                "salary_max",
                "Lương tối đa phải lớn hơn hoặc bằng lương tối thiểu.",
            )
        deadline = cleaned_data.get("deadline")
        if deadline and deadline < timezone.localdate():
            self.add_error("deadline", "Hạn nộp hồ sơ không được nằm trong quá khứ.")
        return cleaned_data
