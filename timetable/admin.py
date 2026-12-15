from django.contrib import admin

from .models import Notification, SchoolClass, Subject, Teacher, TimetableSlot


@admin.register(Teacher)
class TeacherAdmin(admin.ModelAdmin):
    list_display = ("name", "user", "email", "is_active")
    list_filter = ("is_active",)
    search_fields = ("name", "user__username", "email")


@admin.register(SchoolClass)
class SchoolClassAdmin(admin.ModelAdmin):
    list_display = ("name", "level", "section", "is_active")
    list_filter = ("is_active", "level")


@admin.register(Subject)
class SubjectAdmin(admin.ModelAdmin):
    list_display = ("name", "code")
    search_fields = ("name", "code")


@admin.register(TimetableSlot)
class TimetableSlotAdmin(admin.ModelAdmin):
    list_display = (
        "school_class",
        "subject",
        "teacher",
        "weekday",
        "start_time",
        "end_time",
    )
    list_filter = ("weekday", "school_class", "teacher", "subject")


@admin.register(Notification)
class NotificationAdmin(admin.ModelAdmin):
    list_display = ("teacher", "timetable_slot", "scheduled_for", "sent_at", "is_read")
    list_filter = ("is_read", "scheduled_for")
