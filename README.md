# School Timetable & Teacher Notifications

A server-rendered Django application for managing weekly lessons and giving
teachers private daily/weekly schedules and in-app reminders. It uses Django
templates, Bootstrap 5 and a small amount of vanilla JavaScript; there are no
paid notification services, REST framework, task queue or real-time components.

## Project structure

```text
config/                  Django settings and URL configuration
timetable/
  models.py              Teachers, classes, subjects, slots and reminders
  forms.py               Admin forms and slot validation
  views.py                Staff dashboard/management and teacher schedules
  templates/              Bootstrap-based server-rendered pages
  management/commands/    Cron-friendly reminder generation
  tests.py                Validation and access-control tests
manage.py
```

## Local setup

Python 3.10+ is recommended. From the project directory:

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python manage.py migrate
python manage.py createsuperuser
python manage.py runserver
```

Open `http://127.0.0.1:8000/`. The superuser can create school data from the
custom dashboard or Django Admin at `/admin/`. Create user accounts first,
then link each teacher to their sign-in account. Mark timetable administrators
as Django staff users (`is_staff`) to grant management access. Other users must
have an active linked Teacher profile; they can only see that teacher's own
schedule and reminders.

## Environment variables

| Variable | Default | Purpose |
| --- | --- | --- |
| `DJANGO_SECRET_KEY` | Development-only key | Set a unique secret in deployment. |
| `DJANGO_DEBUG` | `true` | Set to `false` in deployment. |
| `DJANGO_ALLOWED_HOSTS` | `localhost,127.0.0.1` | Comma-separated hostnames. |
| `DATABASE_URL` | Unset | Optional `postgres://user:password@host:5432/dbname` PostgreSQL connection. |
| `SQLITE_NAME` | `<project>/db.sqlite3` | SQLite database path when `DATABASE_URL` is unset. |
| `DB_CONN_MAX_AGE` | `60` | Persistent PostgreSQL connection lifetime in seconds. |
| `DB_SSLMODE` | `prefer` | PostgreSQL SSL mode, e.g. `require`. |
| `TIME_ZONE` | `UTC` | Django time zone used for schedules and reminders. |

SQLite is the default and requires no additional service. For PostgreSQL,
install the included psycopg dependency and set `DATABASE_URL`. Set the
environment variables in the hosting platform's secret/configuration manager;
do not commit production secrets. Run `python manage.py migrate` as a deployment
release step, serve static assets with the deployment platform, and use
HTTPS with secure cookie settings at the proxy/hosting layer. Before going
live, run `python manage.py check --deploy`.

## Deploying to Vercel

Vercel detects this Django project from `manage.py` and uses its WSGI
application. Connect the GitHub repository to Vercel and set these environment
variables in the project settings for Production (and Preview if needed):

- `DJANGO_SECRET_KEY`: a unique, randomly generated secret.
- `DJANGO_DEBUG`: `false`.
- `DATABASE_URL`: the connection URL for a persistent PostgreSQL database.
- `DJANGO_ALLOWED_HOSTS`: your production hostname, such as
  `my-timetable.vercel.app`, and any custom domain, comma-separated.

Vercel provides `VERCEL_URL` for each deployment, which is also accepted as an
allowed host. Do not use SQLite for production: Vercel function filesystems are
ephemeral, so database changes would not persist between deployments or
instances. Vercel collects Django static files during the build and serves them
from its CDN.

After setting the production database URL in your local PowerShell session,
initialize it and create the first administrator:

```powershell
$env:DATABASE_URL = "your-production-postgresql-connection-url"
python manage.py migrate
python manage.py createsuperuser
```

Keep the connection URL private and do not save it in source control. Then
deploy from the Vercel dashboard or run `vercel` from the project directory.
Check the deployment logs if the build or first request fails.

## Timetable and clash rules

- Weekdays are Monday through Sunday. A period's end must be later than its
  start; periods do not cross midnight.
- Overlaps are rejected when the same teacher **or** the same class has another
  period on that weekday. A period ending exactly when another begins is valid.
- Editing a period excludes that period from its own clash query. Model and
  `ModelForm` validation both apply, with a database check for end-after-start.
- Management pages and the full-school timetable require a signed-in Django
  staff account. Teacher pages require an active Teacher profile and filter
  strictly to that profile.

## In-app reminders

Generate reminders for lessons starting in the next 30 minutes:

```powershell
python manage.py generate_reminders
```

Choose another window with `python manage.py generate_reminders --minutes 45`.
Run this command periodically with Windows Task Scheduler or cron. The command
creates unread in-app reminders and is safe to repeat for the same lesson
start; it does not send email or SMS. Teachers see reminders on their weekly
schedule and can mark them as read.

## Tests

```powershell
python manage.py test timetable
```
