from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.urls import reverse
from django.utils import timezone
from django.utils.text import slugify

User = settings.AUTH_USER_MODEL


class Category(models.Model):
    """A sport / activity type that events are grouped under."""

    name = models.CharField(max_length=60, unique=True)
    slug = models.SlugField(max_length=70, unique=True, blank=True)
    icon = models.CharField(
        max_length=8,
        blank=True,
        help_text="A single emoji shown next to the category, e.g. ⚽",
    )
    description = models.CharField(max_length=200, blank=True)

    class Meta:
        verbose_name_plural = "categories"
        ordering = ["name"]

    def __str__(self):
        return self.name

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.name)
        super().save(*args, **kwargs)


class Event(models.Model):
    """A scheduled sports/activity meet-up created by a user."""

    title = models.CharField(max_length=140)
    description = models.TextField(blank=True)
    location = models.CharField(max_length=160)
    date = models.DateTimeField(help_text="When the activity takes place.")
    max_participants = models.PositiveIntegerField(
        default=10,
        validators=[MinValueValidator(1)],
    )
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    created_by = models.ForeignKey(
        User, on_delete=models.CASCADE, related_name="events"
    )
    category = models.ForeignKey(
        Category, on_delete=models.PROTECT, related_name="events"
    )

    class Meta:
        ordering = ["date"]
        indexes = [
            models.Index(fields=["date"]),
            models.Index(fields=["category", "date"]),
        ]

    def __str__(self):
        return self.title

    def get_absolute_url(self):
        return reverse("events:detail", kwargs={"pk": self.pk})


    def is_past(self):
        return self.date < timezone.now()

    @property
    def rsvp_count(self):
        """Number of confirmed (going) participants."""
        return self.rsvps.filter(status=RSVP.Status.GOING).count()

    def is_full(self):
        return self.rsvp_count >= self.max_participants

    @property
    def spots_left(self):
        return max(self.max_participants - self.rsvp_count, 0)

    @property
    def fill_percent(self):
        if not self.max_participants:
            return 0
        return min(round(self.rsvp_count / self.max_participants * 100), 100)

    @property
    def average_rating(self):
        result = self.reviews.aggregate(avg=models.Avg("rating"))
        return result["avg"]


class RSVP(models.Model):
    """A user's response to an event. One per (user, event) pair."""

    class Status(models.TextChoices):
        GOING = "going", "Going"
        MAYBE = "maybe", "Maybe"
        NOT_GOING = "not_going", "Not going"

    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="rsvps")
    event = models.ForeignKey(Event, on_delete=models.CASCADE, related_name="rsvps")
    status = models.CharField(
        max_length=10, choices=Status.choices, default=Status.GOING
    )
    joined_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["user", "event"], name="unique_rsvp_per_user_event"
            )
        ]
        ordering = ["-joined_at"]

    def __str__(self):
        return f"{self.user} — {self.event} ({self.get_status_display()})"


class Review(models.Model):
    """A star rating + comment left after an event has finished."""

    author = models.ForeignKey(User, on_delete=models.CASCADE, related_name="reviews")
    event = models.ForeignKey(Event, on_delete=models.CASCADE, related_name="reviews")
    rating = models.PositiveSmallIntegerField(
        validators=[MinValueValidator(1), MaxValueValidator(5)]
    )
    comment = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["author", "event"], name="unique_review_per_user_event"
            )
        ]
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.author} rated {self.event} {self.rating}/5"
