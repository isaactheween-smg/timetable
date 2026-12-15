from datetime import datetime, timedelta

from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone

from timetable.models import Notification, TimetableSlot


class Command(BaseCommand):
    help = "Create in-app reminders for lessons beginning within the next N minutes."

    def add_arguments(self, parser):
        parser.add_argument("--minutes", type=int, default=30)

    def handle(self, *args, **options):
        minutes = options["minutes"]
        if minutes < 1:
            raise CommandError("--minutes must be a positive integer.")

        now = timezone.localtime()
        limit = now + timedelta(minutes=minutes)
        current_date = now.date()
        dates = [current_date]
        if limit.date() != current_date:
            dates.append(limit.date())

        created = 0
        for day in dates:
            for slot in TimetableSlot.objects.filter(
                weekday=day.weekday(),
                teacher__is_active=True,
                school_class__is_active=True,
            ).select_related("teacher", "school_class", "subject"):
                starts_at = timezone.make_aware(
                    datetime.combine(day, slot.start_time),
                    timezone.get_current_timezone(),
                )
                if now < starts_at <= limit:
                    _, was_created = Notification.objects.get_or_create(
                        teacher=slot.teacher,
                        timetable_slot=slot,
                        scheduled_for=starts_at,
                        defaults={
                            "message": (
                                f"{slot.subject} with {slot.school_class} starts "
                                f"at {slot.start_time:%H:%M}."
                            )
                        },
                    )
                    created += int(was_created)

        self.stdout.write(self.style.SUCCESS(f"Created {created} reminder(s)."))
