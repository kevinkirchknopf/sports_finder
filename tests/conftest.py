"""Project-wide pytest fixtures.

Anything defined here is automatically available to every test module
without an explicit import.
"""
import pytest
from django.utils import timezone

from tests.factories import (
    CategoryFactory,
    EventFactory,
    PastEventFactory,
    UserFactory,
)


@pytest.fixture
def user(db):
    """A plain, saved user. Password is ``pass12345``."""
    return UserFactory(username="tester")


@pytest.fixture
def other_user(db):
    """A second user, for permission / ownership tests."""
    return UserFactory(username="someone_else")


@pytest.fixture
def admin_user(db, django_user_model):
    return django_user_model.objects.create_superuser(
        username="admin", email="admin@example.com", password="pass12345"
    )


@pytest.fixture
def auth_client(client, user):
    """A Django test client already logged in as ``user``."""
    client.force_login(user)
    return client


@pytest.fixture
def category(db):
    return CategoryFactory(name="Football", icon="⚽")


@pytest.fixture
def event(db, user, category):
    """An upcoming event created by ``user``."""
    return EventFactory(
        title="Sunday Kickabout",
        location="City Park",
        created_by=user,
        category=category,
        max_participants=10,
    )


@pytest.fixture
def past_event(db, user, category):
    """A finished event created by ``user`` (eligible for reviews)."""
    return PastEventFactory(
        title="Past Park Run",
        location="Riverside",
        created_by=user,
        category=category,
        max_participants=10,
    )


@pytest.fixture
def sample_forecast():
    """A trimmed OpenWeather 5-day/3-hour forecast payload."""
    now_ts = int(timezone.now().timestamp())
    return {
        "list": [
            {
                "dt": now_ts + 3600,
                "main": {"temp": 12.4, "feels_like": 11.0, "humidity": 70},
                "weather": [{"id": 500, "description": "light rain"}],
                "wind": {"speed": 3.2},
            },
            {
                "dt": now_ts + 90000,
                "main": {"temp": 18.0, "feels_like": 18.0, "humidity": 55},
                "weather": [{"id": 800, "description": "clear sky"}],
                "wind": {"speed": 1.5},
            },
        ]
    }
