# Local Sports & Activity Finder

A Django web app for finding and organising local sports and fitness events. You
can create an event, browse and filter what's happening nearby, RSVP, chat with
other people who are going, and leave a star rating once it's over. Event pages
also show a live weather forecast for the day of the event.

## Features

- **Accounts** — register, log in, edit your profile (bio, location, avatar), and
  view anyone's public profile with their hosted events and upcoming RSVPs.
- **Events** — create, edit, and delete your own events. Each event has a
  category, location, date/time, description, and a participant cap.
- **Browse & filter** — filter the event list by category, date, or location.
- **RSVP** — mark yourself *going*, *maybe*, or cancel. The participant limit is
  enforced for *going*. The participant count on the event page refreshes
  automatically every few seconds.
- **Reviews** — leave a 1–5 star rating and comment, but only after the event has
  finished and only if you actually attended.
- **Live weather** — the event detail page shows the OpenWeather forecast for the
  event's date and location.
- **Admin panel** — full Django admin for every model.

---

## Tech stack

Django 5.1 · SQLite · Django Templates + Bootstrap 5 · django-crispy-forms ·
Pillow · requests · python-decouple · pytest + pytest-django.

---

## Getting started

You'll need **Python 3.12+**.

### 1. Create a virtual environment and install dependencies

```bash
python -m venv .venv

# Windows (PowerShell)
.venv\Scripts\Activate.ps1
# Windows (Git Bash) / macOS / Linux
source .venv/bin/activate

pip install -r requirements.txt
```

### 2. Set up your environment file

```bash
# Windows (PowerShell)
copy .env.example .env
# Git Bash / macOS / Linux
cp .env.example .env
```

The app runs as-is with the defaults. The only thing worth filling in is your
OpenWeather key (see [Weather](#weather-setup) below) — without it everything
works, the weather widget just stays hidden.

### 3. Set up the database

```bash
python manage.py migrate
```

### 4. (Optional) Load demo data

```bash
python manage.py seed_demo
```

This creates six categories, a handful of events (including one in the past so
you can try the review flow), and two demo users:

| Username | Password    |
|----------|-------------|
| `demo`   | `demo12345` |
| `alex`   | `demo12345` |

The command is safe to run more than once — it won't create duplicates.

### 5. Create your own admin account (optional)

```bash
python manage.py createsuperuser
```

### 6. Run the server

```bash
python manage.py runserver
```

Then open <http://127.0.0.1:8000/>. The admin panel is at
<http://127.0.0.1:8000/admin/>.

---

## Weather setup

The weather widget uses OpenWeather's free **5 day / 3 hour forecast** endpoint.

1. Make a free account at <https://openweathermap.org/api>.
2. Copy your API key.
3. Paste it into `.env`:

   ```
   OPENWEATHER_API_KEY=your_key_here
   ```

4. Restart the server.

New keys can take a little while to activate. If the widget doesn't show up right
away, that's usually why. If the key is missing or the API is down, the event
page still loads fine — the forecast section just shows a short hint instead.

---

## Running the tests

```bash
pytest
```

For a coverage report:

```bash
pytest --cov=accounts --cov=events --cov-report=term-missing
```

There are 54 tests covering RSVP logic (no duplicates, the participant cap, the
*maybe* exception, cancelling), review rules (only after the event, only for
attendees, no double reviews), event creation and the past-date check, category
filtering, the OpenWeather integration (all HTTP calls are mocked — the suite
never hits the network), and authentication.

---

## Project layout

```
sports_finder/
├── config/              # project settings, root urls, wsgi/asgi
├── accounts/            # custom User model, auth, profiles
├── events/              # events, RSVPs, reviews, messages
│   ├── services/        # OpenWeather client (weather.py)
│   └── management/      # seed_demo command
├── templates/           # base layout + per-app templates + components
├── static/              # css for the dark theme
├── tests/               # pytest suite (fixtures, factories, test_*.py)
├── requirements.txt
├── pytest.ini
├── .env.example
└── manage.py
```

---

## Notes

- The custom user model lives in `accounts` (`AUTH_USER_MODEL = "accounts.User"`),
  so it's wired up from the very first migration.
- Settings are read from `.env` via python-decouple, with safe defaults baked in
  so a fresh clone runs without any config.
- Uploaded avatars are written to `media/` in development.
