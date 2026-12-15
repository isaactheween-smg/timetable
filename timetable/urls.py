from django.urls import path
from django.contrib.auth.views import LoginView

from . import views

urlpatterns = [
    path(
        "",
        LoginView.as_view(template_name="registration/login.html"),
        name="home",
    ),
    path("after-login/", views.post_login, name="post-login"),
    path("dashboard/", views.dashboard, name="dashboard"),
    path("timetable/", views.weekly_timetable, name="weekly-timetable"),
    path("teacher/today/", views.teacher_today, name="teacher-today"),
    path("teacher/week/", views.teacher_weekly, name="teacher-weekly"),
    path(
        "notifications/<int:pk>/read/",
        views.mark_notification_read,
        name="notification-read",
    ),
    path("manage/<str:entity>/", views.entity_list, name="entity-list"),
    path("manage/<str:entity>/add/", views.entity_form, name="entity-add"),
    path("manage/<str:entity>/<int:pk>/edit/", views.entity_form, name="entity-edit"),
    path(
        "manage/<str:entity>/<int:pk>/delete/",
        views.entity_delete,
        name="entity-delete",
    ),
]
