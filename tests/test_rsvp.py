"""RSVP logic: auth, duplicates, participant-limit enforcement, cancel."""
import pytest
from django.urls import reverse

from events.models import RSVP
from tests.factories import EventFactory, RSVPFactory, UserFactory

pytestmark = pytest.mark.django_db


def rsvp_url(event):
    return reverse("events:rsvp", kwargs={"pk": event.pk})


def test_requires_login(client, event):
    response = client.post(rsvp_url(event), {"status": "going"})
    assert response.status_code == 302 and "/login/" in response["Location"]


def test_going_creates_rsvp(auth_client, event, user):
    auth_client.post(rsvp_url(event), {"status": "going"})
    assert RSVP.objects.get(user=user, event=event).status == RSVP.Status.GOING


def test_changing_status_does_not_duplicate(auth_client, event, user):
    auth_client.post(rsvp_url(event), {"status": "going"})
    auth_client.post(rsvp_url(event), {"status": "maybe"})
    rsvps = RSVP.objects.filter(user=user, event=event)
    assert rsvps.count() == 1 and rsvps.first().status == RSVP.Status.MAYBE


def test_cancel_removes_rsvp(auth_client, event, user):
    RSVPFactory(user=user, event=event, status=RSVP.Status.GOING)
    auth_client.post(rsvp_url(event), {"status": "cancel"})
    assert not RSVP.objects.filter(user=user, event=event).exists()


def test_going_blocked_when_full(client, user):
    event = EventFactory(max_participants=2)
    RSVPFactory(event=event, user=UserFactory(), status=RSVP.Status.GOING)
    RSVPFactory(event=event, user=UserFactory(), status=RSVP.Status.GOING)
    client.force_login(user)
    response = client.post(rsvp_url(event), {"status": "going"}, follow=True)
    assert any("already full" in str(m) for m in response.context["messages"])
    assert not RSVP.objects.filter(user=user, event=event).exists()


def test_maybe_not_blocked_when_full(client, user):
    event = EventFactory(max_participants=1)
    RSVPFactory(event=event, user=UserFactory(), status=RSVP.Status.GOING)
    client.force_login(user)
    client.post(rsvp_url(event), {"status": "maybe"})
    assert RSVP.objects.get(user=user, event=event).status == RSVP.Status.MAYBE


def test_cannot_rsvp_to_past_event(auth_client, past_event, user):
    auth_client.post(rsvp_url(past_event), {"status": "going"})
    assert not RSVP.objects.filter(user=user, event=past_event).exists()
