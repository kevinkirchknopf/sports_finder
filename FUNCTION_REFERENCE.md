# Function Reference — Local Sports & Activity Finder

A function-by-function reference for every piece of code written for this
project, organised by file. For each function you get its signature, what it
does, parameters, return value, and anything non-obvious about its behaviour.

For the higher-level "how it fits together" view, see `DOCUMENTATION.md`.

> Django *class-based views* work by overriding methods the framework calls for
> you (you'll see `get_queryset` and `get_context_data` often). *Properties*
> (`@property`) are accessed without parentheses, including in templates.

---

## accounts/models.py

### `class User(AbstractUser)`
The custom user model. Inherits everything from `AbstractUser` (`username`,
`email`, `password`, `is_staff`, `date_joined`, …) and adds `bio`, `profile_pic`
(uploaded to `media/avatars/YYYY/MM/`), and `location`.

- **`__str__(self) -> str`** — returns the username.
- **`get_display_name(self) -> str`** — full name if set, otherwise username.

---

## accounts/forms.py

### `class RegistrationForm(UserCreationForm)`
Sign-up form. Builds on Django's `UserCreationForm` (which handles the two
password fields and hashing) and adds a required, unique email. Fields:
`username`, `email`, `password1`, `password2`.

- **`__init__`** — sets up a crispy `FormHelper` with `form_tag = False` (crispy
  renders the fields, the template provides the `<form>`).
- **`clean_email(self) -> str`** — rejects the submission if any existing user has
  that email (case-insensitive `email__iexact`); returns it lower-cased. *This is
  the only place email uniqueness is enforced — it's form-level, not
  database-level.*
- **`save(self, commit=True) -> User`** — builds the user, copies the cleaned
  email onto it, saves if `commit`.

### `class ProfileForm(forms.ModelForm)`
Edits a signed-in user's own profile. Fields: `first_name`, `last_name`,
`location`, `bio`, `profile_pic`.

- **`__init__`** — sets up the crispy helper and a `Layout` (names side-by-side,
  then location, bio, picture).

---

## accounts/views.py

- **`register(request)`** — if already logged in, redirects to the event list.
  Otherwise binds `RegistrationForm`; on a valid POST it saves the user, **logs
  them in immediately**, flashes a welcome, and redirects.
- **`profile(request)`** — login-required; shows the current user's own profile
  via `_render_profile(..., is_self=True)`.
- **`public_profile(request, username)`** — shows any user's profile by username
  (404 if missing); works for anonymous visitors.
- **`_render_profile(request, profile_user, *, is_self)`** — shared helper that
  gathers the owner's upcoming RSVPs (future, soonest first) and hosted events
  (newest first) and renders `accounts/profile.html`. `is_self` is keyword-only.
- **`edit_profile(request)`** — login-required; binds `ProfileForm` to
  `request.user` and passes `request.FILES` (needed for the avatar upload); saves
  and redirects on a valid POST.

---

## accounts/admin.py

### `class CustomUserAdmin(UserAdmin)`
Registers `User` with the admin, appending a "Profile" fieldset for `bio`,
`profile_pic`, `location`, and setting the list columns and search fields.

---

## events/models.py

### `class Category(models.Model)`
Fields: `name` (unique), `slug` (unique, auto-filled), `icon`, `description`.

- **`__str__`** — returns the name.
- **`save(self, *args, **kwargs)`** — generates the slug from the name with
  `slugify` if one isn't set, then saves.

### `class Event(models.Model)`
Fields: `title`, `description`, `location`, `date`, `max_participants` (default
10, min 1), `is_active`, `created_at`; FKs `created_by` (CASCADE) and `category`
(PROTECT).

- **`__str__`** — returns the title.
- **`get_absolute_url(self) -> str`** — the detail URL (`/events/<pk>/`); makes
  `redirect(event)` work throughout the views.
- **`is_past(self) -> bool`** — `True` if the date has passed.
- **`rsvp_count` (property) `-> int`** — counts only *going* RSVPs.
- **`is_full(self) -> bool`** — `True` once `rsvp_count` reaches the cap.
- **`spots_left` (property) `-> int`** — remaining capacity, floored at 0.
- **`fill_percent` (property) `-> int`** — 0–100, for the progress bar.
- **`average_rating` (property) `-> float | None`** — mean review rating or `None`.

### `class RSVP(models.Model)`
Inner `Status` enum (`going`/`maybe`/`not_going`, default `going`), plus
`joined_at`. Unique constraint on `(user, event)`.

- **`__str__`** — e.g. "demo — Sunday Kickabout (Going)".

### `class Review(models.Model)`
`rating` (1–5, validators), `comment`, `created_at`. Unique constraint on
`(author, event)`.

- **`__str__`** — e.g. "alex rated Past Park Run 5/5".

---

## events/forms.py

### `class EventForm(forms.ModelForm)`
Create/edit form. Fields: `title`, `category`, `max_participants`, `date`,
`location`, `description`. The `date` field uses an HTML `datetime-local` picker
and accepts several input formats (`DATETIME_INPUT_FORMATS`).

- **`__init__`** — crispy `FormHelper` (`form_tag = False`) with a two-column
  `Layout`.
- **`clean_date(self) -> datetime`** — rejects a date earlier than now ("The
  event date cannot be in the past."); returns it when valid.

### `class ReviewForm(forms.ModelForm)`
`rating` as a 5★→1★ dropdown plus a `comment` textarea.

- **`__init__`** — crispy helper that adds a "Post review" submit button (this
  form renders its own button).

---

## events/views.py

### `class EventListView(ListView)`
Browse page; 9 active events per page, exposed as `events`.

- **`get_queryset(self)`** — active events with category/creator pre-fetched,
  filtered by `?category=<slug>`, `?date=`, and `?location=` (case-insensitive).
- **`get_context_data(self, **kwargs)`** — adds all categories for the dropdown.

### `class EventDetailView(DetailView)`
Single-event page, exposed as `event`.

- **`get_queryset(self)`** — events with category and creator pre-fetched.
- **`get_context_data(self, **kwargs)`** — adds going-users + count, reviews, a
  blank `ReviewForm`, a `weather_enabled` flag, and (for upcoming events) the
  `weather`. For a logged-in viewer also adds `user_rsvp`, `user_attended`, and
  `user_reviewed`.

### `get_weather_setting()`
Tiny helper returning `OPENWEATHER_API_KEY`, used to compute `weather_enabled`.

### `class EventCreateView(LoginRequiredMixin, CreateView)`
- **`form_valid(self, form)`** — sets `created_by = request.user`, flashes
  success, defers to the parent to save and redirect.
- **`get_context_data`** — adds the heading and submit label for the shared
  template.

### `class CreatorRequiredMixin`
- **`get_object(self, queryset=None)`** — fetches the object, then raises
  `PermissionDenied` (403) unless the user is the creator or staff.

### `class EventUpdateView(LoginRequiredMixin, CreatorRequiredMixin, UpdateView)`
- **`form_valid` / `get_context_data`** — flashes "updated"; sets heading/label.

### `class EventDeleteView(LoginRequiredMixin, CreatorRequiredMixin, DeleteView)`
- **`form_valid(self, form)`** — flashes "Event deleted." then deletes; redirects
  to the event list.

### `rsvp(request, pk)` — login required, POST only
Blocks RSVPs to past events; handles `status="cancel"` (deletes the RSVP); rejects
an invalid status; for **going**, counts the *other* people already going
(excluding the current user) and blocks if full; saves with `update_or_create`.
Redirects back with a flash message.

### `post_review(request, pk)` — login required, POST only
Three gates, each with its own message: the event must be **past**, the user must
have **attended**, and must **not have already reviewed**. Then validates
`ReviewForm`, attaches author + event, saves. Redirects back.

### `rsvp_count_json(request, pk)`
Returns the live participant count as JSON (`rsvp_count`, `max_participants`,
`fill_percent`, `is_full`). The detail page's inline script polls this every 10
seconds to keep the count and progress bar current. Not POST-gated — it's a
read-only endpoint.

---

## events/services/weather.py

### `class WeatherServiceError(Exception)`
The single exception raised for any weather failure.

### `fetch_weather(location, dt) -> dict`
HTTP GET to OpenWeather's `/forecast` (metric, configured timeout), raises for
HTTP errors, parses the JSON. Every failure mode (`Timeout`, `HTTPError`, other
`RequestException`, parse errors) is logged and re-raised as `WeatherServiceError`.

### `_parse_weather(data, dt) -> dict`
Picks the forecast slot closest in time to `dt` and returns a tidy dict (`temp`,
`feels_like`, `humidity`, `description`, `icon`, `wind`). Raises if the list is
empty.

### `_weather_emoji(condition_id) -> str`
Maps an OpenWeather condition code to one emoji.

### `get_weather_cached(location, dt) -> dict | None`
The public entry point. Returns `None` if no API key is set; checks a 30-minute
cache; on a miss calls `fetch_weather`, **turning any `WeatherServiceError` into
`None`** so the page can't break; caches successful results.

---

## events/management/commands/seed_demo.py

### `class Command(BaseCommand)`
Defines `python manage.py seed_demo`.

- **`handle(self, *args, **options)`** — creates six categories, two demo users
  (`demo` / `alex`, password `demo12345`), and several sample events (one in the
  past), plus a sample RSVP and one review. Uses `get_or_create`, so it's
  **idempotent**. Prints progress and the demo login.

---

## URL configuration

- **accounts/urls.py** (`app_name = "accounts"`) — wires `register`, `profile`,
  `edit-profile`, `public-profile` to the views above; `login`, `logout`,
  `password-change` (+ done) use Django's built-in auth views with this project's
  templates.
- **events/urls.py** (`app_name = "events"`) — wires `list`, `create`, `detail`,
  `edit`, `delete`, `rsvp`, `review`, `rsvp-count`.

---

## tests/

### tests/factories.py — factory_boy builders
Each factory builds a valid instance in one call, with any field overridable.

- **`UserFactory`** — sequenced username, derived email; a `password`
  post-generation hook hashes *and saves* the password (`pass12345`) so login
  works in tests.
- **`CategoryFactory`** — reuses an existing category with the same name
  (`django_get_or_create`).
- **`EventFactory`** — upcoming event (7 days out) with `created_by` and
  `category` built via `SubFactory`.
- **`PastEventFactory`** — `EventFactory` dated 3 days ago (for review tests).
- **`RSVPFactory`**, **`ReviewFactory`** — those models with auto-built relations.

### tests/conftest.py — shared fixtures
`user`, `other_user`, `admin_user`, `auth_client` (logged-in client), `category`,
`event`, `past_event`, `sample_forecast`.

### The test cases (54 total)

| File | What its tests cover |
|---|---|
| `test_models.py` | `is_past`, `rsvp_count` (going-only), `is_full`/`spots_left`, `average_rating`, slug; the RSVP and Review unique constraints; rating validators; category `PROTECT` |
| `test_forms.py` | `EventForm` valid / past-date / required title / datetime-local format; `ReviewForm` valid / out-of-range rating |
| `test_views.py` | list loads & filters; unknown-slug-is-empty; detail / 404; create requires login, stamps creator, rejects past date; edit/delete permissions; the live-count JSON payload |
| `test_rsvp.py` | login required; going creates RSVP; no-duplicate via update_or_create; cancel; full-event blocks going but not maybe; past-event block |
| `test_reviews.py` | can't review upcoming; non-attendee blocked; attendee can review; no double review; login required |
| `test_weather.py` | parser closest-slot & empty-list; fetch success + timeout; cache disabled-without-key, returns-None-on-error; detail page renders weather / shows hint when no key |
| `test_auth.py` | registration valid / duplicate-email; register auto-login; login success/failure; profile access rules |
