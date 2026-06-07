"""View tests: listing, filtering, detail, create, edit/delete permissions."""
import pytest
from django.urls import reverse
from django.utils import timezone

from events.models import Event
from tests.factories import CategoryFactory, EventFactory, UserFactory

pytestmark = pytest.mark.django_db


class TestEventList:
    def test_list_loads(self, client, event):
        response = client.get(reverse("events:list"))
        assert response.status_code == 200
        assert b"Sunday Kickabout" in response.content

    def test_filter_by_category(self, client):
        football = CategoryFactory(name="Football")
        tennis = CategoryFactory(name="Tennis")
        EventFactory(title="Footy Match", category=football)
        EventFactory(title="Tennis Singles", category=tennis)
        response = client.get(reverse("events:list"), {"category": football.slug})
        titles = [e.title for e in response.context["events"]]
        assert "Footy Match" in titles and "Tennis Singles" not in titles

    def test_unknown_category_slug_is_empty_not_error(self, client, event):
        response = client.get(reverse("events:list"), {"category": "nope"})
        assert response.status_code == 200
        assert list(response.context["events"]) == []


class TestEventDetail:
    def test_detail_loads(self, client, event):
        response = client.get(reverse("events:detail", kwargs={"pk": event.pk}))
        assert response.status_code == 200

    def test_missing_event_404(self, client):
        assert client.get(reverse("events:detail", kwargs={"pk": 99999})).status_code == 404


class TestEventCreate:
    def test_requires_login(self, client):
        response = client.get(reverse("events:create"))
        assert response.status_code == 302 and "/login/" in response["Location"]

    def test_create_sets_creator(self, auth_client, category, user):
        data = {
            "title": "Morning Run",
            "category": category.pk,
            "max_participants": 8,
            "date": (timezone.now() + timezone.timedelta(days=3)).strftime("%Y-%m-%d %H:%M"),
            "location": "Riverside",
            "description": "Easy 5k.",
        }
        response = auth_client.post(reverse("events:create"), data)
        assert response.status_code == 302
        assert Event.objects.get(title="Morning Run").created_by == user

    def test_past_date_rejected(self, auth_client, category):
        data = {
            "title": "Time Traveller",
            "category": category.pk,
            "max_participants": 8,
            "date": (timezone.now() - timezone.timedelta(days=1)).strftime("%Y-%m-%d %H:%M"),
            "location": "Yesterday",
            "description": "x",
        }
        response = auth_client.post(reverse("events:create"), data)
        assert response.status_code == 200
        assert not Event.objects.filter(title="Time Traveller").exists()


class TestEventEditDelete:
    def test_non_creator_cannot_edit(self, client, event):
        client.force_login(UserFactory())
        assert client.get(reverse("events:edit", kwargs={"pk": event.pk})).status_code == 403

    def test_creator_can_delete(self, auth_client, event):
        response = auth_client.post(reverse("events:delete", kwargs={"pk": event.pk}))
        assert response.status_code == 302
        assert not Event.objects.filter(pk=event.pk).exists()

    def test_staff_can_delete_any(self, client, event, admin_user):
        client.force_login(admin_user)
        response = client.post(reverse("events:delete", kwargs={"pk": event.pk}))
        assert response.status_code == 302 and not Event.objects.filter(pk=event.pk).exists()


class TestRsvpCountJson:
    def test_payload_shape(self, client):
        import json
        from events.models import RSVP
        from tests.factories import RSVPFactory

        ev = EventFactory(max_participants=4)
        RSVPFactory(event=ev, user=UserFactory(), status=RSVP.Status.GOING)
        response = client.get(reverse("events:rsvp-count", kwargs={"pk": ev.pk}))
        assert response.status_code == 200
        assert json.loads(response.content) == {
            "rsvp_count": 1,
            "max_participants": 4,
            "fill_percent": 25,
            "is_full": False,
        }
