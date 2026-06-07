"""Form-layer tests: EventForm date validation, ReviewForm rating."""
import pytest
from django.utils import timezone

from events.forms import EventForm, ReviewForm

pytestmark = pytest.mark.django_db


def _event_data(cat, **overrides):
    data = {
        "title": "Bike Ride", "category": cat.pk, "max_participants": 12,
        "date": (timezone.now() + timezone.timedelta(days=5)).strftime("%Y-%m-%d %H:%M"),
        "location": "Prater", "description": "Casual evening ride."}
    data.update(overrides)
    return data


class TestEventForm:
    def test_valid(self, category):
        assert EventForm(data=_event_data(category)).is_valid()

    def test_past_date_rejected(self, category):
        past = (timezone.now() - timezone.timedelta(days=1)).strftime("%Y-%m-%d %H:%M")
        form = EventForm(data=_event_data(category, date=past))
        assert not form.is_valid() and "date" in form.errors

    def test_title_required(self, category):
        form = EventForm(data=_event_data(category, title=""))
        assert not form.is_valid() and "title" in form.errors

    def test_accepts_datetime_local_format(self, category):
        dt = (timezone.now() + timezone.timedelta(days=2)).strftime("%Y-%m-%dT%H:%M")
        assert EventForm(data=_event_data(category, date=dt)).is_valid()


class TestReviewForm:
    def test_valid(self):
        assert ReviewForm(data={"rating": 5, "comment": "Loved it."}).is_valid()

    def test_rating_out_of_range_rejected(self):
        form = ReviewForm(data={"rating": 9, "comment": "x"})
        assert not form.is_valid() and "rating" in form.errors
