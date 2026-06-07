"""factory_boy factories for the test suite.

These let tests build valid model instances with a single call
(``EventFactory()``) while still allowing any field to be overridden
(``EventFactory(max_participants=2)``).
"""
import factory
from factory.django import DjangoModelFactory
from django.contrib.auth import get_user_model
from django.utils import timezone

from events.models import Category, Event, Review, RSVP

User = get_user_model()


class UserFactory(DjangoModelFactory):
    class Meta:
        model = User
        skip_postgeneration_save = True

    username = factory.Sequence(lambda n: f"user{n}")
    email = factory.LazyAttribute(lambda o: f"{o.username}@example.com")

    @factory.post_generation
    def password(obj, create, extracted, **kwargs):
        """Hash and persist the password so login / force_login work.

        Without saving after ``set_password`` the DB keeps an empty password,
        which makes Django's session-auth-hash check fail on every request.
        """
        obj.set_password(extracted or "pass12345")
        if create:
            obj.save(update_fields=["password"])


class CategoryFactory(DjangoModelFactory):
    class Meta:
        model = Category
        django_get_or_create = ("name",)

    name = factory.Sequence(lambda n: f"Sport {n}")
    icon = "🏃"
    description = "A sport category."


class EventFactory(DjangoModelFactory):
    """An upcoming event (date 7 days from now)."""

    class Meta:
        model = Event

    title = factory.Sequence(lambda n: f"Event {n}")
    description = "A friendly local game."
    location = "City Park"
    date = factory.LazyFunction(
        lambda: timezone.now() + timezone.timedelta(days=7)
    )
    max_participants = 10
    is_active = True
    created_by = factory.SubFactory(UserFactory)
    category = factory.SubFactory(CategoryFactory)


class PastEventFactory(EventFactory):
    """An event whose date is in the past (eligible for reviews)."""

    date = factory.LazyFunction(
        lambda: timezone.now() - timezone.timedelta(days=3)
    )


class RSVPFactory(DjangoModelFactory):
    class Meta:
        model = RSVP

    user = factory.SubFactory(UserFactory)
    event = factory.SubFactory(EventFactory)
    status = RSVP.Status.GOING


class ReviewFactory(DjangoModelFactory):
    class Meta:
        model = Review

    author = factory.SubFactory(UserFactory)
    event = factory.SubFactory(PastEventFactory)
    rating = 4
    comment = "Great session, would join again."
