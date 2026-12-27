from datetime import timedelta

from django.contrib.auth.models import Group, User
from django.core.management.base import BaseCommand
from django.utils import timezone

from events import tickets
from events.models import Category, Event
from events.roles import ORGANIZER, PARTICIPANT

# name, category, days from now, hour, places, place, description
EVENTS = [
    (
        "Django for beginners",
        "Workshop",
        2,
        10,
        20,
        "Dhanmondi, Dhaka",
        "Build and deploy a small web app in one morning. Bring a laptop.",
    ),
    (
        "Machine learning paper club",
        "Seminar",
        5,
        17,
        2,
        "Mirpur, Dhaka",
        "We read one paper together and discuss how it was evaluated.",
    ),
    (
        "Open source evening",
        "Networking",
        9,
        18,
        None,
        "Banani, Dhaka",
        "Meet local maintainers and make your first contribution.",
    ),
    (
        "Campus tech conference",
        "Conference",
        21,
        9,
        300,
        "Ashulia, Savar",
        "A full day of student talks on software, data and hardware.",
    ),
    (
        "Photography walk",
        "Social",
        12,
        7,
        15,
        "Old Dhaka",
        "An early walk through the old town with stops for tea.",
    ),
    (
        "Git and GitHub basics",
        "Workshop",
        -6,
        15,
        25,
        "Dhanmondi, Dhaka",
        "Branches, pull requests and how to undo a mistake.",
    ),
]


class Command(BaseCommand):
    help = "Fill an empty site with sample events and two demo accounts. Safe to repeat."

    def add_arguments(self, parser):
        parser.add_argument("--password", required=True, help="Password of both demo accounts")

    def handle(self, *args, password, **options):
        organizer = self._account("demo_organizer", ORGANIZER, password)
        self._account("demo_guest", PARTICIPANT, password)
        if Event.objects.exists():
            self.stdout.write("Events already exist, so none were added")
            return
        today = timezone.localtime().replace(minute=0, second=0, microsecond=0)
        for name, category, days, hour, places, location, description in EVENTS:
            category, _ = Category.objects.get_or_create(cat_name=category)
            Event.objects.create(
                event_name=name,
                event_description=description,
                category=category,
                location=location,
                date_time=(today + timedelta(days=days)).replace(hour=hour),
                capacity=places,
                organizer=organizer,
            )
        club = Event.objects.get(event_name="Machine learning paper club")
        for number in (1, 2, 3):
            guest, _ = User.objects.get_or_create(username=f"sample_guest_{number}")
            tickets.join(club.pk, guest)
        self.stdout.write("Added sample events")

    def _account(self, username, role, password):
        user, _ = User.objects.get_or_create(username=username)
        user.set_password(password)
        user.is_staff = user.is_superuser = False
        user.save()
        user.groups.set([Group.objects.get_or_create(name=role)[0]])
        return user
