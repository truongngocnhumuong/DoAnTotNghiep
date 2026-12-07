"""
applications/forms.py

Form nộp hồ sơ cho Ứng viên: chọn một CV đã tải lên (spec.md mục 6.7).

Kiểm tra tệp và trích xuất văn bản nằm ở `accounts/services.py` (lúc tải CV).
Form này chỉ giới hạn lựa chọn CV thuộc chính ứng viên và mặc định là CV mặc định.
"""

from django import forms

from accounts.models import CandidateCV


class ApplicationForm(forms.Form):
    """Form nộp hồ sơ: một trường `cv` — chọn CV của ứng viên."""

    cv = forms.ModelChoiceField(
        queryset=CandidateCV.objects.none(),
        label="Chọn CV",
        empty_label="-- Chọn CV --",
        widget=forms.Select(attrs={"class": "form-select"}),
    )

    def __init__(self, *args, candidate=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.candidate = candidate
        if candidate is not None:
            queryset = CandidateCV.objects.filter(candidate=candidate)
            self.fields["cv"].queryset = queryset
            # Mặc định chọn CV mặc định (nếu có) khi form chưa được gửi lên
            if not self.is_bound:
                default_cv = queryset.filter(is_default=True).first()
                if default_cv is not None:
                    self.fields["cv"].initial = default_cv.pk

    def clean_cv(self):
        cv = self.cleaned_data.get("cv")
        if cv is None:
            raise forms.ValidationError("Vui lòng chọn CV để nộp.")
        if self.candidate is not None and cv.candidate_id != self.candidate.pk:
            raise forms.ValidationError("CV này không thuộc về bạn.")
        return cv
