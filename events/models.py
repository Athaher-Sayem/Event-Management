from uuid import uuid4

from django.conf import settings
from django.core.validators import MinValueValidator
from django.db import models
from django.urls import reverse
from django.utils import timezone


class Category(models.Model):
    cat_name = models.CharField("name", max_length=50)
    cat_description = models.TextField("description")

    class Meta:
        verbose_name_plural = "categories"

    def __str__(self):
        return self.cat_name


class Event(models.Model):
    event_name = models.CharField("name", max_length=200)
    event_description = models.TextField("description")
    location = models.CharField(max_length=100)
    date_time = models.DateTimeField("date and time", default=timezone.now)
    category = models.ForeignKey(Category, on_delete=models.PROTECT, related_name="events")
    image = models.ImageField(upload_to="event_images/", blank=True)
    capacity = models.PositiveIntegerField(
        "places",
        null=True,
        blank=True,
        validators=[MinValueValidator(1)],
        help_text="Leave empty for no limit. When full, people join a waiting list.",
    )
    organizer = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="organized_events",
    )

    def __str__(self):
        return self.event_name

    def get_absolute_url(self):
        return reverse("event_detail", args=[self.pk])

    @property
    def is_past(self):
        return self.date_time <= timezone.now()


class Ticket(models.Model):
    """A person's place at an event, or their place in its waiting list."""

    GOING = "going"
    WAITING = "waiting"
    STATUSES = [(GOING, "Going"), (WAITING, "Waiting list")]

    code = models.UUIDField(default=uuid4, unique=True, editable=False)
    event = models.ForeignKey(Event, on_delete=models.CASCADE, related_name="tickets")
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="tickets"
    )
    status = models.CharField(max_length=10, choices=STATUSES, default=GOING)
    created_at = models.DateTimeField(auto_now_add=True)
    checked_in_at = models.DateTimeField(null=True, blank=True)
    reminded_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["created_at", "pk"]
        constraints = [
            models.UniqueConstraint(fields=["event", "user"], name="one_ticket_per_person")
        ]

    def __str__(self):
        return f"{self.user} at {self.event}"
