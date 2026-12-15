from functools import wraps

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.http import HttpResponseForbidden
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone

from .forms import SchoolClassForm, SubjectForm, TeacherForm, TimetableSlotForm
from .models import (
    Notification,
    SchoolClass,
    Subject,
    Teacher,
    TimetableSlot,
)


MANAGED_ENTITIES = {
    "teachers": (Teacher, TeacherForm, "Teachers"),
    "classes": (SchoolClass, SchoolClassForm, "Classes"),
    "subjects": (Subject, SubjectForm, "Subjects"),
    "slots": (TimetableSlot, TimetableSlotForm, "Timetable slots"),
}
ENTITY_SINGULAR = {
    "teachers": "teacher",
    "classes": "class",
    "subjects": "subject",
    "slots": "timetable slot",
}


@login_required
def post_login(request):
    if request.user.is_staff:
        return redirect("dashboard")
    return redirect("teacher-weekly")


def staff_required(view_func):
    @wraps(view_func)
    @login_required
    def wrapped(request, *args, **kwargs):
        if not request.user.is_staff:
            raise PermissionDenied
        return view_func(request, *args, **kwargs)

    return wrapped


def _count_clashes():
    slots = list(
        TimetableSlot.objects.select_related("teacher", "school_class").all()
    )
    conflicts = set()
    for index, slot in enumerate(slots):
        for other in slots[index + 1 :]:
            if (
                slot.weekday == other.weekday
                and slot.start_time < other.end_time
                and slot.end_time > other.start_time
                and (
                    slot.teacher_id == other.teacher_id
                    or slot.school_class_id == other.school_class_id
                )
            ):
                conflicts.add((slot.pk, other.pk))
    return len(conflicts)


@staff_required
def dashboard(request):
    context = {
        "teacher_count": Teacher.objects.count(),
        "class_count": SchoolClass.objects.count(),
        "subject_count": Subject.objects.count(),
        "slot_count": TimetableSlot.objects.count(),
        "clash_count": _count_clashes(),
    }
    context["metrics"] = [
        ("Teachers", context["teacher_count"]),
        ("Classes", context["class_count"]),
        ("Subjects", context["subject_count"]),
        ("Timetable slots", context["slot_count"]),
    ]
    return render(request, "timetable/dashboard.html", context)


@staff_required
def entity_list(request, entity):
    if entity not in MANAGED_ENTITIES:
        raise PermissionDenied
    model, _, title = MANAGED_ENTITIES[entity]
    return render(
        request,
        "timetable/entity_list.html",
        {
            "entity": entity,
            "title": title,
            "singular": ENTITY_SINGULAR[entity],
            "objects": model.objects.all(),
        },
    )


@staff_required
def entity_form(request, entity, pk=None):
    if entity not in MANAGED_ENTITIES:
        raise PermissionDenied
    model, form_class, title = MANAGED_ENTITIES[entity]
    instance = get_object_or_404(model, pk=pk) if pk is not None else None
    form = form_class(
        request.POST if request.method == "POST" else None,
        instance=instance,
    )
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, f"{ENTITY_SINGULAR[entity].title()} saved.")
        return redirect("entity-list", entity=entity)
    return render(
        request,
        "timetable/entity_form.html",
        {
            "entity": entity,
            "title": title,
            "singular": ENTITY_SINGULAR[entity],
            "form": form,
            "is_edit": instance is not None,
        },
    )


@staff_required
def entity_delete(request, entity, pk):
    if entity not in MANAGED_ENTITIES:
        raise PermissionDenied
    model, _, title = MANAGED_ENTITIES[entity]
    obj = get_object_or_404(model, pk=pk)
    if request.method == "POST":
        obj.delete()
        messages.success(request, f"{ENTITY_SINGULAR[entity].title()} deleted.")
        return redirect("entity-list", entity=entity)
    return render(
        request,
        "timetable/entity_confirm_delete.html",
        {"entity": entity, "title": title, "object": obj},
    )


@staff_required
def weekly_timetable(request):
    slots = TimetableSlot.objects.select_related(
        "school_class", "subject", "teacher"
    )
    filters = {
        "class_id": request.GET.get("class", ""),
        "teacher_id": request.GET.get("teacher", ""),
        "subject_id": request.GET.get("subject", ""),
        "weekday": request.GET.get("weekday", ""),
    }
    if filters["class_id"].isdigit():
        slots = slots.filter(school_class_id=filters["class_id"])
    if filters["teacher_id"].isdigit():
        slots = slots.filter(teacher_id=filters["teacher_id"])
    if filters["subject_id"].isdigit():
        slots = slots.filter(subject_id=filters["subject_id"])
    if filters["weekday"].isdigit() and int(filters["weekday"]) in range(7):
        slots = slots.filter(weekday=filters["weekday"])
    return render(
        request,
        "timetable/weekly_timetable.html",
        {
            "slots": slots,
            "filters": filters,
            "classes": SchoolClass.objects.filter(is_active=True),
            "teachers": Teacher.objects.filter(is_active=True),
            "subjects": Subject.objects.all(),
            "weekdays": TimetableSlot.Weekday.choices,
        },
    )


def _current_teacher(request):
    teacher = Teacher.objects.filter(user=request.user, is_active=True).first()
    if teacher is None:
        raise PermissionDenied("Your account is not linked to an active teacher.")
    return teacher


@login_required
def teacher_weekly(request):
    teacher = _current_teacher(request)
    slots = TimetableSlot.objects.filter(teacher=teacher).select_related(
        "school_class", "subject"
    )
    notifications = teacher.notifications.filter(is_read=False)[:5]
    return render(
        request,
        "timetable/teacher_weekly.html",
        {"teacher": teacher, "slots": slots, "notifications": notifications},
    )


@login_required
def teacher_today(request):
    teacher = _current_teacher(request)
    today = timezone.localdate()
    slots = TimetableSlot.objects.filter(
        teacher=teacher, weekday=today.weekday()
    ).select_related("school_class", "subject")
    return render(
        request,
        "timetable/teacher_today.html",
        {"teacher": teacher, "today": today, "slots": slots},
    )


@login_required
def mark_notification_read(request, pk):
    if request.method != "POST":
        return HttpResponseForbidden("POST required.")
    teacher = _current_teacher(request)
    notification = get_object_or_404(Notification, pk=pk, teacher=teacher)
    notification.is_read = True
    notification.save(update_fields=["is_read"])
    return redirect("teacher-weekly")
