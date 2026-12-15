from datetime import datetime, time, timezone as datetime_timezone
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.core.management import call_command
from django.test import TestCase
from django.urls import reverse

from .forms import TimetableSlotForm
from .models import SchoolClass, Subject, Teacher, TimetableSlot


class TimetableSlotValidationTests(TestCase):
    def setUp(self):
        user_model = get_user_model()
        self.teacher_user = user_model.objects.create_user(
            username="teacher1", password="pass"
        )
        self.other_teacher_user = user_model.objects.create_user(
            username="teacher2", password="pass"
        )
        self.teacher = Teacher.objects.create(
            user=self.teacher_user, name="Teacher One"
        )
        self.other_teacher = Teacher.objects.create(
            user=self.other_teacher_user, name="Teacher Two"
        )
        self.school_class = SchoolClass.objects.create(name="Class 1")
        self.other_class = SchoolClass.objects.create(name="Class 2")
        self.subject = Subject.objects.create(name="Mathematics")

    def create_slot(
        self,
        *,
        teacher=None,
        school_class=None,
        weekday=TimetableSlot.Weekday.MONDAY,
        start=time(9),
        end=time(10),
    ):
        return TimetableSlot.objects.create(
            teacher=teacher or self.teacher,
            school_class=school_class or self.school_class,
            subject=self.subject,
            weekday=weekday,
            start_time=start,
            end_time=end,
        )

    def test_rejects_overlapping_period_for_same_teacher(self):
        self.create_slot()
        form = TimetableSlotForm(
            data={
                "school_class": self.other_class.pk,
                "subject": self.subject.pk,
                "teacher": self.teacher.pk,
                "weekday": TimetableSlot.Weekday.MONDAY,
                "start_time": "09:30",
                "end_time": "10:30",
            }
        )
        self.assertFalse(form.is_valid())
        self.assertIn("start_time", form.errors)

    def test_rejects_overlapping_period_for_same_class(self):
        self.create_slot()
        form = TimetableSlotForm(
            data={
                "school_class": self.school_class.pk,
                "subject": self.subject.pk,
                "teacher": self.other_teacher.pk,
                "weekday": TimetableSlot.Weekday.MONDAY,
                "start_time": "09:30",
                "end_time": "10:30",
            }
        )
        self.assertFalse(form.is_valid())
        self.assertIn("start_time", form.errors)

    def test_adjacent_periods_are_allowed(self):
        self.create_slot()
        adjacent = self.create_slot(start=time(10), end=time(11))
        self.assertIsNotNone(adjacent.pk)

    def test_edit_excludes_the_current_slot_from_conflict_check(self):
        slot = self.create_slot()
        form = TimetableSlotForm(
            data={
                "school_class": slot.school_class_id,
                "subject": slot.subject_id,
                "teacher": slot.teacher_id,
                "weekday": slot.weekday,
                "start_time": "09:00",
                "end_time": "10:00",
            },
            instance=slot,
        )
        self.assertTrue(form.is_valid(), form.errors)
        form.save()

    def test_end_time_must_be_later_than_start_time(self):
        form = TimetableSlotForm(
            data={
                "school_class": self.school_class.pk,
                "subject": self.subject.pk,
                "teacher": self.teacher.pk,
                "weekday": TimetableSlot.Weekday.MONDAY,
                "start_time": "10:00",
                "end_time": "10:00",
            }
        )
        self.assertFalse(form.is_valid())
        self.assertIn("end_time", form.errors)

    def test_invalid_weekday_is_rejected(self):
        with self.assertRaises(ValidationError):
            TimetableSlot(
                school_class=self.school_class,
                subject=self.subject,
                teacher=self.teacher,
                weekday=8,
                start_time=time(9),
                end_time=time(10),
            ).full_clean()


class PermissionBoundaryTests(TestCase):
    def setUp(self):
        user_model = get_user_model()
        self.teacher_user = user_model.objects.create_user(
            username="teacher", password="pass"
        )
        self.other_user = user_model.objects.create_user(
            username="other", password="pass"
        )
        self.staff_user = user_model.objects.create_user(
            username="staff", password="pass", is_staff=True
        )
        self.teacher = Teacher.objects.create(
            user=self.teacher_user, name="Teacher"
        )
        self.other_teacher = Teacher.objects.create(
            user=self.other_user, name="Other Teacher"
        )
        self.school_class = SchoolClass.objects.create(name="Class 1")
        self.subject = Subject.objects.create(name="Science")
        self.own_slot = TimetableSlot.objects.create(
            school_class=self.school_class,
            subject=self.subject,
            teacher=self.teacher,
            weekday=TimetableSlot.Weekday.MONDAY,
            start_time=time(9),
            end_time=time(10),
        )
        self.other_slot = TimetableSlot.objects.create(
            school_class=SchoolClass.objects.create(name="Class 2"),
            subject=self.subject,
            teacher=self.other_teacher,
            weekday=TimetableSlot.Weekday.MONDAY,
            start_time=time(10),
            end_time=time(11),
        )

    def test_teacher_cannot_open_admin_routes(self):
        self.client.force_login(self.teacher_user)
        self.assertEqual(self.client.get(reverse("dashboard")).status_code, 403)
        self.assertEqual(
            self.client.get(reverse("weekly-timetable")).status_code, 403
        )
        self.assertEqual(
            self.client.get(reverse("entity-list", args=["slots"])).status_code,
            403,
        )

    def test_teacher_weekly_schedule_contains_only_their_own_slots(self):
        self.client.force_login(self.teacher_user)
        response = self.client.get(reverse("teacher-weekly"))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            list(response.context["slots"].values_list("pk", flat=True)),
            [self.own_slot.pk],
        )
        self.assertNotContains(response, str(self.other_slot))

    def test_staff_can_open_admin_dashboard(self):
        self.client.force_login(self.staff_user)
        self.assertEqual(self.client.get(reverse("dashboard")).status_code, 200)
        self.assertEqual(self.client.get(reverse("weekly-timetable")).status_code, 200)
        self.assertEqual(
            self.client.get(reverse("entity-list", args=["classes"])).status_code,
            200,
        )

    def test_home_shows_login_form_even_when_already_signed_in(self):
        self.client.force_login(self.staff_user)
        response = self.client.get(reverse("home"))
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "registration/login.html")
        self.assertContains(response, "Sign in")
        self.assertNotContains(response, reverse("dashboard"))
        self.assertNotContains(response, reverse("weekly-timetable"))
        self.assertNotContains(response, reverse("entity-list", args=["slots"]))

    def test_account_login_page_hides_staff_navigation(self):
        self.client.force_login(self.staff_user)
        response = self.client.get(reverse("login"))
        self.assertEqual(response.status_code, 200)
        self.assertNotContains(response, reverse("dashboard"))
        self.assertNotContains(response, reverse("weekly-timetable"))
        self.assertNotContains(response, reverse("entity-list", args=["slots"]))

    def test_signing_in_from_home_redirects_staff_to_dashboard(self):
        response = self.client.post(
            reverse("home"),
            {"username": self.staff_user.username, "password": "pass"},
        )
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response["Location"], reverse("post-login"))
        self.assertEqual(
            self.client.get(reverse("post-login"))["Location"],
            reverse("dashboard"),
        )


class ReminderCommandTests(TestCase):
    def setUp(self):
        user = get_user_model().objects.create_user(
            username="reminder-teacher", password="pass"
        )
        self.teacher = Teacher.objects.create(user=user, name="Reminder Teacher")
        self.school_class = SchoolClass.objects.create(name="Reminder Class")
        self.subject = Subject.objects.create(name="History")

    @patch(
        "timetable.management.commands.generate_reminders.timezone.localtime",
        return_value=datetime(2026, 1, 5, 8, 0, tzinfo=datetime_timezone.utc),
    )
    def test_command_creates_idempotent_upcoming_reminders(self, _localtime):
        TimetableSlot.objects.create(
            school_class=self.school_class,
            subject=self.subject,
            teacher=self.teacher,
            weekday=TimetableSlot.Weekday.MONDAY,
            start_time=time(8, 15),
            end_time=time(9, 15),
        )

        call_command("generate_reminders", minutes=30)
        call_command("generate_reminders", minutes=30)

        self.assertEqual(self.teacher.notifications.count(), 1)
