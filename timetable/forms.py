from django import forms
from django.contrib.auth import get_user_model

from .models import Notification, SchoolClass, Subject, Teacher, TimetableSlot


class TeacherForm(forms.ModelForm):
    user = forms.ModelChoiceField(
        queryset=get_user_model().objects.order_by("username"),
        help_text="The account used by this teacher to sign in.",
    )

    class Meta:
        model = Teacher
        fields = ["user", "name", "phone", "email", "is_active"]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            field.widget.attrs["class"] = (
                "form-check-input" if isinstance(field.widget, forms.CheckboxInput)
                else "form-select" if isinstance(field.widget, forms.Select)
                else "form-control"
            )


class SchoolClassForm(forms.ModelForm):
    class Meta:
        model = SchoolClass
        fields = ["name", "level", "section", "is_active"]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            field.widget.attrs["class"] = (
                "form-check-input" if isinstance(field.widget, forms.CheckboxInput)
                else "form-control"
            )


class SubjectForm(forms.ModelForm):
    class Meta:
        model = Subject
        fields = ["name", "code"]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            field.widget.attrs["class"] = "form-control"


class TimetableSlotForm(forms.ModelForm):
    class Meta:
        model = TimetableSlot
        fields = [
            "school_class",
            "subject",
            "teacher",
            "weekday",
            "start_time",
            "end_time",
        ]
        widgets = {
            "start_time": forms.TimeInput(format="%H:%M", attrs={"type": "time"}),
            "end_time": forms.TimeInput(format="%H:%M", attrs={"type": "time"}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["school_class"].queryset = SchoolClass.objects.filter(
            is_active=True
        )
        self.fields["teacher"].queryset = Teacher.objects.filter(is_active=True)
        for field in self.fields.values():
            field.widget.attrs["class"] = (
                "form-select" if isinstance(field.widget, forms.Select)
                else "form-control"
            )


class NotificationForm(forms.ModelForm):
    class Meta:
        model = Notification
        fields = ["teacher", "timetable_slot", "message", "scheduled_for"]
