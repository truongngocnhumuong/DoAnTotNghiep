"""
applications/forms.py

Form nộp hồ sơ cho Ứng viên: chọn một CV đã tải lên (spec.md mục 6.7).

Kiểm tra tệp và trích xuất văn bản nằm ở `accounts/services.py` (lúc tải CV).
Form này chỉ giới hạn lựa chọn CV thuộc chính ứng viên và mặc định là CV mặc định.
"""

from django import forms
from django.utils import timezone

from accounts.models import CandidateCV
from applications.models import InterviewSchedule


def _datetime_local_widget():
    return forms.DateTimeInput(
        attrs={"class": "form-control", "type": "datetime-local"},
        format="%Y-%m-%dT%H:%M",
    )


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


class InterviewScheduleForm(forms.ModelForm):
    """Form HR tạo/sửa lịch phỏng vấn (spec.md mục 8)."""

    scheduled_at = forms.DateTimeField(
        label="Thời gian phỏng vấn",
        input_formats=["%Y-%m-%dT%H:%M", "%Y-%m-%d %H:%M"],
        widget=_datetime_local_widget(),
    )

    class Meta:
        model = InterviewSchedule
        fields = [
            "round_name",
            "scheduled_at",
            "duration_minutes",
            "mode",
            "location",
            "note",
        ]
        widgets = {
            "round_name": forms.TextInput(
                attrs={
                    "class": "form-control",
                    "placeholder": "Ví dụ: Vòng 1 — Phỏng vấn kỹ thuật",
                    "maxlength": 50,
                }
            ),
            "duration_minutes": forms.NumberInput(
                attrs={"class": "form-control", "min": 15, "max": 240}
            ),
            "mode": forms.Select(attrs={"class": "form-select"}),
            "location": forms.TextInput(
                attrs={
                    "class": "form-control",
                    "placeholder": "Địa điểm (trực tiếp) hoặc liên kết (trực tuyến)",
                    "maxlength": 255,
                }
            ),
            "note": forms.Textarea(
                attrs={
                    "class": "form-control",
                    "rows": 3,
                    "placeholder": "Ghi chú thêm cho ứng viên (tùy chọn)",
                }
            ),
        }

    def clean_scheduled_at(self):
        scheduled_at = self.cleaned_data.get("scheduled_at")
        if scheduled_at is not None and scheduled_at <= timezone.now():
            raise forms.ValidationError("Thời gian phỏng vấn phải ở tương lai.")
        return scheduled_at

    def clean(self):
        cleaned = super().clean()
        mode = cleaned.get("mode")
        location = (cleaned.get("location") or "").strip()
        if mode == InterviewSchedule.Mode.OFFLINE and not location:
            self.add_error(
                "location", "Vui lòng nhập địa điểm phỏng vấn trực tiếp."
            )
        return cleaned


class RescheduleRequestForm(forms.Form):
    """Ứng viên đề nghị đổi lịch phỏng vấn."""

    requested_time = forms.DateTimeField(
        label="Thời gian đề xuất",
        input_formats=["%Y-%m-%dT%H:%M", "%Y-%m-%d %H:%M"],
        widget=_datetime_local_widget(),
    )
    request_reason = forms.CharField(
        label="Lý do",
        required=False,
        widget=forms.Textarea(
            attrs={
                "class": "form-control",
                "rows": 3,
                "placeholder": "Lý do bạn muốn đổi lịch (tùy chọn)",
            }
        ),
    )

    def clean_requested_time(self):
        requested_time = self.cleaned_data.get("requested_time")
        if requested_time is not None and requested_time <= timezone.now():
            raise forms.ValidationError("Thời gian đề xuất phải ở tương lai.")
        return requested_time


class RescheduleDecisionForm(forms.Form):
    """Form HR quyết định xử lý đề nghị đổi lịch (giờ mới / lý do)."""

    new_time = forms.DateTimeField(
        label="Thời gian mới đề xuất",
        required=False,
        input_formats=["%Y-%m-%dT%H:%M", "%Y-%m-%d %H:%M"],
        widget=_datetime_local_widget(),
    )
    reason = forms.CharField(
        label="Lý do / ghi chú",
        required=False,
        widget=forms.Textarea(
            attrs={"class": "form-control", "rows": 2, "placeholder": "Tùy chọn"}
        ),
    )

    def clean_new_time(self):
        new_time = self.cleaned_data.get("new_time")
        if new_time is not None and new_time <= timezone.now():
            raise forms.ValidationError("Thời gian mới phải ở tương lai.")
        return new_time
