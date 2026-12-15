from django import VERSION as DJANGO_VERSION
from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models


_END_AFTER_START_CONDITION = models.Q(end_time__gt=models.F("start_time"))
_CHECK_CONSTRAINT_ARGUMENT = "condition" if DJANGO_VERSION >= (5, 1) else "check"


class Teacher(models.Model):
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="teacher_profile",
    )
    name = models.CharField(max_length=120)
    phone = models.CharField(max_length=30, blank=True)
    email = models.EmailField(blank=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name


class SchoolClass(models.Model):
    name = models.CharField(max_length=80)
    level = models.CharField(max_length=40, blank=True)
    section = models.CharField(max_length=40, blank=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["name", "level", "section"]

    def __str__(self):
        details = " ".join(part for part in (self.level, self.section) if part)
        return f"{self.name} ({details})" if details else self.name


class Subject(models.Model):
    name = models.CharField(max_length=100)
    code = models.CharField(max_length=20, blank=True)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return f"{self.name} ({self.code})" if self.code else self.name


class TimetableSlot(models.Model):
    class Weekday(models.IntegerChoices):
        MONDAY = 0, "Monday"
        TUESDAY = 1, "Tuesday"
        WEDNESDAY = 2, "Wednesday"
        THURSDAY = 3, "Thursday"
        FRIDAY = 4, "Friday"
        SATURDAY = 5, "Saturday"
        SUNDAY = 6, "Sunday"

    school_class = models.ForeignKey(
        SchoolClass, on_delete=models.CASCADE, related_name="timetable_slots"
    )
    subject = models.ForeignKey(
        Subject, on_delete=models.CASCADE, related_name="timetable_slots"
    )
    teacher = models.ForeignKey(
        Teacher, on_delete=models.CASCADE, related_name="timetable_slots"
    )
    weekday = models.PositiveSmallIntegerField(choices=Weekday.choices)
    start_time = models.TimeField()
    end_time = models.TimeField()

    class Meta:
        ordering = ["weekday", "start_time", "school_class__name"]
        constraints = [
            models.CheckConstraint(
                **{
                    _CHECK_CONSTRAINT_ARGUMENT: _END_AFTER_START_CONDITION,
                    "name": "timetable_slot_end_after_start",
                }
            )
        ]

    def __str__(self):
        return (
            f"{self.get_weekday_display()} {self.start_time:%H:%M}-"
            f"{self.end_time:%H:%M} · {self.school_class} · {self.subject}"
        )

    def clean(self):
        super().clean()
        errors = {}
        if self.start_time and self.end_time and self.end_time <= self.start_time:
            errors["end_time"] = "End time must be later than start time."

        if (
            self.weekday is not None
            and self.start_time
            and self.end_time
            and self.end_time > self.start_time
            and self.teacher_id
            and self.school_class_id
        ):
            conflicts = TimetableSlot.objects.filter(
                weekday=self.weekday,
                start_time__lt=self.end_time,
                end_time__gt=self.start_time,
            ).filter(
                models.Q(teacher_id=self.teacher_id)
                | models.Q(school_class_id=self.school_class_id)
            )
            if self.pk:
                conflicts = conflicts.exclude(pk=self.pk)

            if conflicts.exists():
                errors["start_time"] = (
                    "This period overlaps another slot for the same teacher "
                    "or class."
                )

        if errors:
            raise ValidationError(errors)

    def save(self, *args, **kwargs):
        self.full_clean()
        return super().save(*args, **kwargs)


class Notification(models.Model):
    teacher = models.ForeignKey(
        Teacher, on_delete=models.CASCADE, related_name="notifications"
    )
    timetable_slot = models.ForeignKey(
        TimetableSlot, on_delete=models.CASCADE, related_name="notifications"
    )
    message = models.CharField(max_length=255)
    scheduled_for = models.DateTimeField()
    sent_at = models.DateTimeField(null=True, blank=True)
    is_read = models.BooleanField(default=False)

    class Meta:
        ordering = ["-scheduled_for"]
        constraints = [
            models.UniqueConstraint(
                fields=["teacher", "timetable_slot", "scheduled_for"],
                name="unique_teacher_slot_reminder",
            )
        ]

    def __str__(self):
        return f"{self.teacher}: {self.message}"
