"""Message board: RSVP-gated posting, event association, JSON poller endpoints."""
import json

import pytest
from django.urls import reverse

from events.models import Message, RSVP
from tests.factories import MessageFactory, RSVPFactory, UserFactory

pytestmark = pytest.mark.django_db


def post_url(event):
    return reverse("events:message-post", kwargs={"pk": event.pk})


def json_url(event):
    return reverse("events:messages-json", kwargs={"pk": event.pk})


def count_url(event):
    return reverse("events:rsvp-count", kwargs={"pk": event.pk})


class TestPostMessagePermissions:
    def test_requires_login(self, client, event):
        response = client.post(post_url(event), {"content": "hi"})
        assert response.status_code == 302
        assert "/login/" in response["Location"]

    def test_non_rsvp_user_forbidden(self, auth_client, event, user):
        # user has not RSVP'd at all
        response = auth_client.post(post_url(event), {"content": "let me in"})
        assert response.status_code == 403
        assert not Message.objects.filter(event=event).exists()

    def test_going_user_can_post(self, auth_client, event, user):
        RSVPFactory(user=user, event=event, status=RSVP.Status.GOING)
        response = auth_client.post(post_url(event), {"content": "Looking forward!"})
        assert response.status_code == 302
        msg = Message.objects.get(event=event)
        assert msg.sender == user
        assert msg.content == "Looking forward!"

    def test_maybe_user_can_post(self, auth_client, event, user):
        RSVPFactory(user=user, event=event, status=RSVP.Status.MAYBE)
        response = auth_client.post(post_url(event), {"content": "might come"})
        assert response.status_code == 302
        assert Message.objects.filter(event=event, sender=user).exists()

    def test_empty_message_rejected(self, auth_client, event, user):
        RSVPFactory(user=user, event=event, status=RSVP.Status.GOING)
        response = auth_client.post(post_url(event), {"content": "   "}, follow=True)
        assert not Message.objects.filter(event=event).exists()
        msgs = [str(m) for m in response.context["messages"]]
        assert any("cannot be empty" in m for m in msgs)

    def test_message_tied_to_correct_event(self, client, user):
        from tests.factories import EventFactory

        ev1, ev2 = EventFactory(), EventFactory()
        RSVPFactory(user=user, event=ev1, status=RSVP.Status.GOING)
        client.force_login(user)
        client.post(post_url(ev1), {"content": "for event one"})
        assert Message.objects.filter(event=ev1).count() == 1
        assert Message.objects.filter(event=ev2).count() == 0


class TestMessagesJson:
    def test_returns_messages(self, client, event):
        MessageFactory(event=event, content="hello board")
        response = client.get(json_url(event))
        assert response.status_code == 200
        payload = json.loads(response.content)
        assert payload["messages"][0]["content"] == "hello board"
        assert "sender" in payload["messages"][0]
        assert "timestamp" in payload["messages"][0]

    def test_after_filter_returns_only_newer(self, client, event):
        m1 = MessageFactory(event=event, content="first")
        m2 = MessageFactory(event=event, content="second")
        response = client.get(json_url(event), {"after": m1.id})
        payload = json.loads(response.content)
        contents = [m["content"] for m in payload["messages"]]
        assert contents == ["second"]

    def test_only_returns_messages_for_that_event(self, client, event):
        from tests.factories import EventFactory

        other = EventFactory()
        MessageFactory(event=event, content="mine")
        MessageFactory(event=other, content="theirs")
        payload = json.loads(client.get(json_url(event)).content)
        contents = [m["content"] for m in payload["messages"]]
        assert contents == ["mine"]


class TestRsvpCountJson:
    def test_payload_shape(self, client):
        from tests.factories import EventFactory

        event = EventFactory(max_participants=4)
        RSVPFactory(event=event, user=UserFactory(), status=RSVP.Status.GOING)
        response = client.get(count_url(event))
        assert response.status_code == 200
        payload = json.loads(response.content)
        assert payload == {
            "rsvp_count": 1,
            "max_participants": 4,
            "fill_percent": 25,
            "is_full": False,
        }
