# Code Documentation — Local Sports & Activity Finder

This document explains how the codebase works: how a request travels through the
system, what each model and view does, and where the important logic lives.
Section headings map onto real files so you can move between this and the source.

To *run* the project, see `README.md`. For a per-function reference, see
`FUNCTION_REFERENCE.md`.

---

## 1. The big picture

This is a standard server-rendered Django app. Django builds the HTML on the
server and sends finished pages to the browser — there's no separate frontend
framework. Every page follows the same cycle:

```
Browser request
   → config/urls.py        (which app handles this URL?)
   → <app>/urls.py         (which view handles this exact path?)
   → <app>/views.py        (run the logic, query the models)
   → models                (read/write the database)
   → a template            (render the data into HTML)
   → HTML response back to the browser
```

The code is split into two Django apps:

- **`accounts`** — users: the custom user model, registration, login/logout,
  and profile pages.
- **`events`** — the core domain: events, RSVPs, reviews, and the weather
  integration.

Configuration lives in **`config`** (settings and the root URL map).

---

## 2. Project layout

```
sports_finder/
├── config/              project package (settings, root urls, wsgi/asgi)
├── accounts/            users app
│   ├── models.py        custom User model
│   ├── forms.py         RegistrationForm, ProfileForm
│   ├── views.py         register, login flow, profile pages
│   ├── urls.py / admin.py
├── events/              events app
│   ├── models.py        Category, Event, RSVP, Review
│   ├── forms.py         EventForm, ReviewForm
│   ├── views.py         listing, detail, CRUD, RSVP, reviews
│   ├── urls.py / admin.py
│   ├── services/weather.py     OpenWeather client
│   └── management/commands/seed_demo.py
├── templates/           base layout + per-app templates + components
├── static/              css for the dark theme
├── tests/               the pytest suite
├── requirements.txt / pytest.ini / .env.example
└── manage.py
```

---

## 3. The data model

Four models. Here's how they relate:

```
        ┌──────────┐         ┌──────────────────────────────┐
        │ Category │◄────────│ Event                        │
        └──────────┘ 1     * │  created_by ──► User (1:*)   │
                             │  category   ──► Category (1:*)│
                             └──────────────────────────────┘
                                  ▲              ▲
                  (1:* each)      │              │
                            ┌─────────┐     ┌─────────┐
                            │  RSVP   │     │ Review  │
                            └─────────┘     └─────────┘
                                 │               │
                                 └─── both ──────┘
                                   point to User
```

Every `RSVP` and `Review` belongs to exactly one `Event` and one `User`. An
`Event` belongs to one `Category` and one creator.

### 3.1 `User` (accounts/models.py)

A custom user model extending Django's `AbstractUser`. We set
`AUTH_USER_MODEL = "accounts.User"` *before the first migration*, so the project
owns its user table from the start. It inherits `username`, `email`, `password`,
`is_staff`, `date_joined`, etc., and adds `bio`, `profile_pic` (avatar, uploaded
to `media/avatars/YYYY/MM/`), and `location`.

### 3.2 `Category`

A sport type (Football ⚽, Hiking 🥾, …): `name`, emoji `icon`, `description`,
and a `slug` generated automatically from the name in `save()`. The slug is what
the event filter uses in URLs, giving clean links like `?category=football`.

### 3.3 `Event`

Fields: `title`, `description`, `location`, `date`, `max_participants` (default
10, min 1), `is_active`, `created_at`, plus FKs `created_by` (→ User, `CASCADE`)
and `category` (→ Category, `PROTECT` — you can't delete a category still in
use). Helper methods/properties the templates and views rely on:

| Name | Returns |
|---|---|
| `is_past()` | `True` if the event date has passed |
| `rsvp_count` | number of *going* RSVPs (maybe/no don't count) |
| `is_full()` | `True` once `rsvp_count` hits `max_participants` |
| `spots_left` | remaining capacity (never negative) |
| `fill_percent` | 0–100, drives the progress bar |
| `average_rating` | mean review rating, or `None` |
| `get_absolute_url()` | the event's detail URL |

The key rule: **only "going" counts as a confirmed spot.** That single decision
drives all the RSVP capacity logic.

### 3.4 `RSVP`

A user's response: `status` is a `TextChoices` enum (`going` / `maybe` /
`not_going`, default `going`), plus `joined_at`. A **unique constraint on
`(user, event)`** makes duplicate RSVPs impossible at the database level — the
view never has to "remember" to check.

### 3.5 `Review`

A `rating` (1–5, enforced by validators) plus an optional `comment`. Unique
constraint on `(author, event)` → one review per person per event.

---

## 4. URLs and routing

### config/urls.py
`/admin/` → admin, `/accounts/...` → accounts app, `/events/...` → events app,
`/` → redirects to the event list. Both includes use **namespaces**, which is why
URLs are referenced as `events:detail`, `accounts:login`, etc. In `DEBUG` it also
serves uploaded media (avatars).

### events/urls.py (namespace `events`)

| URL | Name | View |
|---|---|---|
| `/events/` | `list` | `EventListView` |
| `/events/new/` | `create` | `EventCreateView` |
| `/events/<pk>/` | `detail` | `EventDetailView` |
| `/events/<pk>/edit/` | `edit` | `EventUpdateView` |
| `/events/<pk>/delete/` | `delete` | `EventDeleteView` |
| `/events/<pk>/rsvp/` | `rsvp` | `rsvp` (POST only) |
| `/events/<pk>/review/` | `review` | `post_review` (POST only) |
| `/events/<pk>/rsvp-count/` | `rsvp-count` | `rsvp_count_json` (live counter) |

### accounts/urls.py (namespace `accounts`)
`register`, `login`, `logout`, `password-change` (+ done), `profile`,
`edit-profile`, and `public-profile` (`/accounts/u/<username>/`). Login and
logout use Django's built-in auth views with this project's templates.

---

## 5. The events app in detail (events/views.py)

Class-based views handle the standard pages (list, detail, CRUD); plain function
views handle the actions (RSVP, review).

### 5.1 Browsing & filtering — `EventListView`
A `ListView` showing 9 active events per page. `get_queryset()` starts from
active events and narrows by query string: `?category=<slug>`, `?date=<YYYY-MM-DD>`,
and `?location=<text>` (case-insensitive). Filtering by slug keeps URLs readable
and means a bad value returns an empty list instead of crashing.

### 5.2 Viewing an event — `EventDetailView`
`get_context_data` assembles the going-users list and count, the reviews, a blank
`ReviewForm`, and (for upcoming events) the weather. For a logged-in viewer it
also adds their RSVP and two booleans, `user_attended` and `user_reviewed`, which
the template uses to decide whether to show the review form.

### 5.3 Create / edit / delete
Three class-based views, protected by two pieces of access control:
`LoginRequiredMixin` (must be logged in) and `CreatorRequiredMixin` (a small
custom mixin whose `get_object` raises `PermissionDenied`/403 unless you're the
creator or staff). On create, `form_valid` sets `created_by = request.user`
server-side, so ownership can't be faked.

### 5.4 RSVP logic — `rsvp()` (login required, POST only)
In order: past events are closed; `status="cancel"` deletes the RSVP; an invalid
status is rejected; for **going**, it counts the *other* people already going
(excluding the current user) and blocks if that meets `max_participants`. Saving
uses `update_or_create`, which — with the unique constraint — makes duplicate
RSVPs impossible; changing your answer just overwrites the row. Excluding the
current user matters: someone already going can re-confirm without being told the
event is full, and because only *going* counts, marking *maybe* is never blocked.

### 5.5 Reviews — `post_review()` (login required, POST only)
Gated by three checks, each with its own message: the event must be **past**, the
user must have **attended** (a going RSVP), and they must **not have already
reviewed** it. Only then is the `ReviewForm` validated and saved with the current
user as author.

### 5.6 Live participant count — `rsvp_count_json()`
A small JSON endpoint returning `rsvp_count`, `max_participants`, `fill_percent`,
and `is_full`. The event detail page contains a short inline script that polls it
every 10 seconds and updates the participant number and progress bar — so the
count stays current if other people RSVP while you're on the page. It degrades
gracefully: with JavaScript off, the page is fully usable and the count simply
updates on the next reload.

---

## 6. The weather integration (events/services/weather.py)

The OpenWeather call is isolated in its own service module rather than in a view,
which keeps the network code in one place and makes it easy to test (the suite
mocks it).

- **`fetch_weather(location, dt)`** — does the HTTP request to OpenWeather's
  "5 day / 3 hour forecast" endpoint, then parses it. It converts *any* failure
  (timeout, HTTP error, connection error, bad data) into one `WeatherServiceError`.
- **`_parse_weather(data, dt)`** — picks the forecast slot closest in time to the
  event and tidies it into a small dict (`temp`, `feels_like`, `humidity`,
  `description`, `icon`, `wind`).
- **`get_weather_cached(location, dt)`** — what the view calls. Returns `None` if
  no API key is set, checks a 30-minute cache, otherwise calls `fetch_weather`,
  and turns any `WeatherServiceError` into `None`.

The upshot: **the worst case is `None`, which the template treats as "no weather
to show."** The event page never breaks because of weather. If the key is
missing, the page shows a small hint pointing at the README.

---

## 7. The accounts app in detail

- **`register()`** uses `RegistrationForm` (a `UserCreationForm` with a required,
  unique email). On success it saves the user, **logs them in immediately**, and
  redirects to the event list. Already-logged-in users are redirected away.
- **Login / logout** use Django's built-in views. Logout is **POST-only** (Django
  5 no longer allows logout via a plain link), which is why the navbar logout is a
  small form, not a link.
- **Profiles** — `profile` (your own, login required) and `public_profile` (anyone,
  by username) both call `_render_profile`, which gathers the user's upcoming
  RSVPs and hosted events and passes an `is_self` flag so edit controls only show
  on your own page. `edit_profile` uses `ProfileForm` and passes `request.FILES`
  so the avatar upload works.

---

## 8. Templates & static files

- **`base.html`** — the shell every page extends: dark theme, Google Fonts,
  Bootstrap 5 from a CDN, the flash-message area, and the footer.
- **`components/`** — reusable partials: `_navbar` (brand, nav, POST logout form,
  avatar), `_card` (one event card), `_pagination` (page links that preserve the
  active filters).
- **`events/`** — `list`, `detail`, `form` (shared by create and edit), and the
  delete confirmation. **`accounts/`** — login, register, profile pages, password
  change.
- **`static/css/`** — `base.css` (the amber-on-dark design system and Bootstrap
  overrides) and `components.css` (avatar initials, star ratings, form errors).

Templates call the `Event` helpers directly, e.g. `{{ event.is_past }}` and
`{{ event.fill_percent }}` (Django templates call methods without parentheses).

---

## 9. Configuration (config/settings.py)

Settings read from a `.env` file via **python-decouple**, with safe development
defaults baked in so a fresh clone runs with zero configuration:

| Setting | Default | Notes |
|---|---|---|
| `SECRET_KEY` | insecure dev value | replace for production |
| `DEBUG` | `True` | |
| `ALLOWED_HOSTS` | `localhost,127.0.0.1` | comma-separated |
| `OPENWEATHER_API_KEY` | `""` | blank = weather disabled |
| `OPENWEATHER_TIMEOUT` | `5` | seconds |

Also notable: `AUTH_USER_MODEL = "accounts.User"`, SQLite, crispy-forms for
Bootstrap 5, an in-memory cache (used by weather caching), and the console email
backend.

---

## 10. Demo data (events/management/commands/seed_demo.py)

`python manage.py seed_demo` populates six categories, two demo users (`demo` and
`alex`, both `demo12345`), and several events — including one in the **past** so
the review flow is testable immediately. It's **idempotent** (uses
`get_or_create`), so running it twice won't create duplicates.

---

## 11. The test suite (tests/)

54 tests, run with `pytest`.

- **`pytest.ini`** points pytest at Django's settings and the `tests/` directory.
- **`conftest.py`** provides shared fixtures: `user`, `admin_user`, `auth_client`
  (a logged-in client), `category`, `event`, `past_event`, `sample_forecast`.
- **`factories.py`** holds factory_boy factories that build valid instances in one
  call. `UserFactory` saves the hashed password to the DB, because Django's
  session-auth check re-reads the hash on every request.

| File | Focus |
|---|---|
| `test_models.py` | helper methods, the unique constraints, `PROTECT`, slug generation, rating validators |
| `test_forms.py` | `EventForm` past-date + required fields + date formats; `ReviewForm` rating range |
| `test_views.py` | listing & filtering, detail/404, create (login, creator-stamping, past-date), edit/delete permissions, the live-count JSON payload |
| `test_rsvp.py` | login, no-duplicate, capacity (full blocks going, not maybe), cancel, past-event block |
| `test_reviews.py` | the three review gates and the happy path |
| `test_weather.py` | the parser, success + timeout error, the cache short-circuits, page renders/falls back |
| `test_auth.py` | registration validation, auto-login, login success/failure, profile access |

Run with coverage: `pytest --cov=accounts --cov=events --cov-report=term-missing`.

---

## 12. Design decisions worth knowing

- **Capacity = "going" only.** Maybe and not-going are recorded but never consume
  a spot — the single rule behind all RSVP capacity logic.
- **Database-level uniqueness.** RSVP and Review both use unique constraints, so
  duplicates are impossible regardless of view code. RSVP saving uses
  `update_or_create` to work *with* that constraint.
- **Weather can't break a page.** The service swallows every error into `None`.
- **Permissions are server-side.** Creator-only edit/delete is enforced in
  `CreatorRequiredMixin`, and `created_by` is set from the request user.
