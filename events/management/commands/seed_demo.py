"""Populate the database with demo categories, users and events.

Run with:  python manage.py seed_demo
Safe to run repeatedly — it uses get_or_create and skips existing rows.
"""

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand
from django.utils import timezone

from events.models import Category, Event, Review, RSVP

User = get_user_model()

CATEGORIES = [
    ("Football", "⚽", "Pickup games and 5-a-side matches."),
    ("Hiking", "🥾", "Trail walks and mountain hikes."),
    ("Cycling", "🚴", "Road rides and group tours."),
    ("Tennis", "🎾", "Singles and doubles matches."),
    ("Basketball", "🏀", "Half-court and full-court games."),
    ("Running", "🏃", "Group runs from 5k upwards."),
]


class Command(BaseCommand):
    help = "Seed demo categories, users and events."

    def handle(self, *args, **options):
        cats = {}
        for name, icon, desc in CATEGORIES:
            cat, _ = Category.objects.get_or_create(
                name=name, defaults={"icon": icon, "description": desc}
            )
            cats[name] = cat
        self.stdout.write(self.style.SUCCESS(f"Categories: {len(cats)}"))

        host, created = User.objects.get_or_create(
            username="demo",
            defaults={"email": "demo@example.com", "location": "Krems an der Donau"},
        )
        if created:
            host.set_password("demo12345")
            host.bio = "Organiser of local sports meet-ups."
            host.save()

        runner, created = User.objects.get_or_create(
            username="alex", defaults={"email": "alex@example.com"}
        )
        if created:
            runner.set_password("demo12345")
            runner.save()

        now = timezone.now()
        sample_events = [
            ("Sunday Kickabout", "Football", "Stadtpark, Krems", 3, 14, "Casual 5-a-side, all levels welcome."),
            ("Danube Valley Hike", "Hiking", "Göttweig Abbey trailhead", 6, 20, "A relaxed 12 km loop with great views."),
            ("Wachau Morning Ride", "Cycling", "Krems waterfront", 2, 12, "Scenic road ride along the Danube."),
            ("Evening Tennis Singles", "Tennis", "TC Krems, Court 3", 5, 2, "Friendly singles, intermediate level."),
            ("3x3 Basketball Night", "Basketball", "Sporthalle Krems", 1, 10, "Fast-paced half-court games."),
            ("Past Park Run", "Running", "Stadtpark loop", -5, 25, "Our weekly 5k — already happened."),
        ]

        created_events = []
        for title, cat_name, location, day_offset, cap, desc in sample_events:
            event, was_created = Event.objects.get_or_create(
                title=title,
                defaults={
                    "category": cats[cat_name],
                    "location": location,
                    "date": now + timezone.timedelta(days=day_offset),
                    "max_participants": cap,
                    "description": desc,
                    "created_by": host,
                },
            )
            if was_created:
                created_events.append(event)

        # A couple of RSVPs and one review on the past event.
        upcoming = Event.objects.filter(date__gte=now).first()
        if upcoming:
            RSVP.objects.get_or_create(
                user=runner, event=upcoming, defaults={"status": RSVP.Status.GOING}
            )

        past = Event.objects.filter(date__lt=now).first()
        if past:
            RSVP.objects.get_or_create(
                user=runner, event=past, defaults={"status": RSVP.Status.GOING}
            )
            Review.objects.get_or_create(
                author=runner,
                event=past,
                defaults={"rating": 5, "comment": "Great turnout and a perfect pace."},
            )

        self.stdout.write(
            self.style.SUCCESS(
                f"Seeded {len(created_events)} new events. "
                "Demo login: username 'demo' / password 'demo12345'."
            )
        )
