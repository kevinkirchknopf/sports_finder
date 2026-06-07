from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.contrib.auth.mixins import LoginRequiredMixin
from django.core.exceptions import PermissionDenied
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse_lazy
from django.utils.dateparse import parse_date
from django.views.decorators.http import require_POST
from django.views.generic import (
    CreateView,
    DeleteView,
    DetailView,
    ListView,
    UpdateView,
)

from .forms import EventForm, ReviewForm
from .models import Category, Event, Review, RSVP
from .services.weather import get_weather_cached


# ── Listing & filtering ──────────────────────────────────────────────────────
class EventListView(ListView):
    model = Event
    template_name = "events/list.html"
    context_object_name = "events"
    paginate_by = 9

    def get_queryset(self):
        qs = (
            Event.objects.filter(is_active=True)
            .select_related("category", "created_by")
            .order_by("date")
        )
        params = self.request.GET

        category = params.get("category")
        if category:
            qs = qs.filter(category__slug=category)

        on_date = parse_date(params.get("date", ""))
        if on_date:
            qs = qs.filter(date__date=on_date)

        location = params.get("location", "").strip()
        if location:
            qs = qs.filter(location__icontains=location)

        return qs

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["categories"] = Category.objects.all()
        return ctx


# ── Detail ─────────────────────────────────────────────────────────────────────
class EventDetailView(DetailView):
    model = Event
    template_name = "events/detail.html"
    context_object_name = "event"

    def get_queryset(self):
        return Event.objects.select_related("category", "created_by")

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        event = self.object
        user = self.request.user

        going_qs = event.rsvps.filter(status=RSVP.Status.GOING).select_related("user")
        ctx["going_users"] = going_qs
        ctx["going_count"] = going_qs.count()
        ctx["reviews"] = event.reviews.select_related("author")
        ctx["review_form"] = ReviewForm()
        ctx["weather_enabled"] = bool(get_weather_setting())

        # Live weather only matters for upcoming events.
        if not event.is_past():
            ctx["weather"] = get_weather_cached(event.location, event.date)

        if user.is_authenticated:
            user_rsvp = event.rsvps.filter(user=user).first()
            ctx["user_rsvp"] = user_rsvp
            ctx["user_attended"] = bool(
                user_rsvp and user_rsvp.status == RSVP.Status.GOING
            )
            ctx["user_reviewed"] = event.reviews.filter(author=user).exists()
        return ctx


def get_weather_setting():
    from django.conf import settings

    return settings.OPENWEATHER_API_KEY


# ── Create / update / delete ─────────────────────────────────────────────────
class EventCreateView(LoginRequiredMixin, CreateView):
    model = Event
    form_class = EventForm
    template_name = "events/form.html"

    def form_valid(self, form):
        form.instance.created_by = self.request.user
        messages.success(self.request, "Your event has been created.")
        return super().form_valid(form)

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["heading"] = "Host a new event"
        ctx["submit_label"] = "Create event"
        return ctx


class CreatorRequiredMixin:
    """Restricts edit/delete to the event's creator (or staff)."""

    def get_object(self, queryset=None):
        obj = super().get_object(queryset)
        user = self.request.user
        if obj.created_by != user and not user.is_staff:
            raise PermissionDenied
        return obj


class EventUpdateView(LoginRequiredMixin, CreatorRequiredMixin, UpdateView):
    model = Event
    form_class = EventForm
    template_name = "events/form.html"

    def form_valid(self, form):
        messages.success(self.request, "Your event has been updated.")
        return super().form_valid(form)

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["heading"] = "Edit event"
        ctx["submit_label"] = "Save changes"
        return ctx


class EventDeleteView(LoginRequiredMixin, CreatorRequiredMixin, DeleteView):
    model = Event
    template_name = "events/event_confirm_delete.html"
    success_url = reverse_lazy("events:list")

    def form_valid(self, form):
        messages.success(self.request, "Event deleted.")
        return super().form_valid(form)


# ── RSVP ─────────────────────────────────────────────────────────────────────
@login_required
@require_POST
def rsvp(request, pk):
    event = get_object_or_404(Event, pk=pk)

    if event.is_past():
        messages.error(request, "You can no longer RSVP to a past event.")
        return redirect(event)

    status = request.POST.get("status")

    if status == "cancel":
        event.rsvps.filter(user=request.user).delete()
        messages.info(request, "Your RSVP has been cancelled.")
        return redirect(event)

    valid = {c.value for c in RSVP.Status}
    if status not in valid:
        messages.error(request, "Please choose a valid RSVP option.")
        return redirect(event)

    # Enforce the participant limit only for "going".
    if status == RSVP.Status.GOING:
        going = (
            event.rsvps.filter(status=RSVP.Status.GOING)
            .exclude(user=request.user)
            .count()
        )
        if going >= event.max_participants:
            messages.error(request, "Sorry, this event is already full.")
            return redirect(event)

    RSVP.objects.update_or_create(
        user=request.user, event=event, defaults={"status": status}
    )
    messages.success(request, "Your RSVP has been saved.")
    return redirect(event)


# ── Reviews ────────────────────────────────────────────────────────────────────
@login_required
@require_POST
def post_review(request, pk):
    event = get_object_or_404(Event, pk=pk)

    if not event.is_past():
        messages.error(request, "You can only review an event after it has finished.")
        return redirect(event)

    attended = event.rsvps.filter(
        user=request.user, status=RSVP.Status.GOING
    ).exists()
    if not attended:
        messages.error(request, "Only attendees can review this event.")
        return redirect(event)

    if event.reviews.filter(author=request.user).exists():
        messages.error(request, "You have already reviewed this event.")
        return redirect(event)

    form = ReviewForm(request.POST)
    if form.is_valid():
        review = form.save(commit=False)
        review.author = request.user
        review.event = event
        review.save()
        messages.success(request, "Thanks for your review!")
    else:
        messages.error(request, "Please correct the errors in your review.")
    return redirect(event)


# ── Live participant count (polled by the detail page) ───────────────────────────
def rsvp_count_json(request, pk):
    """Return the live participant count for an event as JSON."""
    event = get_object_or_404(Event, pk=pk)
    return JsonResponse(
        {
            "rsvp_count": event.rsvp_count,
            "max_participants": event.max_participants,
            "fill_percent": event.fill_percent,
            "is_full": event.is_full(),
        }
    )
