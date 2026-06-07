"""Review posting: only after the event, only attendees, no double reviews."""
import pytest
from django.urls import reverse

from events.models import RSVP, Review
from tests.factories import RSVPFactory

pytestmark = pytest.mark.django_db


def review_url(event):
    return reverse("events:review", kwargs={"pk": event.pk})


class TestReviewTiming:
    def test_cannot_review_upcoming_event(self, auth_client, event, user):
        RSVPFactory(user=user, event=event, status=RSVP.Status.GOING)
        response = auth_client.post(
            review_url(event), {"rating": 5, "comment": "early"}, follow=True
        )
        msgs = [str(m) for m in response.context["messages"]]
        assert any("after it has finished" in m for m in msgs)
        assert not Review.objects.filter(event=event).exists()


class TestReviewAttendance:
    def test_non_attendee_cannot_review(self, auth_client, past_event, user):
        # user never RSVP'd "going"
        response = auth_client.post(
            review_url(past_event), {"rating": 5, "comment": "x"}, follow=True
        )
        msgs = [str(m) for m in response.context["messages"]]
        assert any("Only attendees" in m for m in msgs)
        assert not Review.objects.filter(event=past_event).exists()

    def test_attendee_can_review(self, auth_client, past_event, user):
        RSVPFactory(user=user, event=past_event, status=RSVP.Status.GOING)
        response = auth_client.post(
            review_url(past_event),
            {"rating": 4, "comment": "Solid run."},
            follow=True,
        )
        msgs = [str(m) for m in response.context["messages"]]
        assert any("Thanks for your review" in m for m in msgs)
        review = Review.objects.get(event=past_event, author=user)
        assert review.rating == 4


class TestReviewDuplicates:
    def test_cannot_review_twice(self, auth_client, past_event, user):
        RSVPFactory(user=user, event=past_event, status=RSVP.Status.GOING)
        auth_client.post(review_url(past_event), {"rating": 5, "comment": "first"})
        response = auth_client.post(
            review_url(past_event), {"rating": 1, "comment": "second"}, follow=True
        )
        msgs = [str(m) for m in response.context["messages"]]
        assert any("already reviewed" in m for m in msgs)
        assert Review.objects.filter(event=past_event, author=user).count() == 1


class TestReviewAuth:
    def test_requires_login(self, client, past_event):
        response = client.post(review_url(past_event), {"rating": 5, "comment": "x"})
        assert response.status_code == 302
        assert "/login/" in response["Location"]
