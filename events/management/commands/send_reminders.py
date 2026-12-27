from datetime import timedelta

from django.core.management.base import BaseCommand
from django.utils import timezone

from events import emails
from events.models import Ticket


class Command(BaseCommand):
    help = "Email people whose event starts soon. Run it every hour; nobody is reminded twice."

    def add_arguments(self, parser):
        parser.add_argument("--hours", type=int, default=24)

    def handle(self, *args, hours, **options):
        now = timezone.now()
        due = Ticket.objects.filter(
            status=Ticket.GOING,
            reminded_at=None,
            event__date_time__gt=now,
            event__date_time__lte=now + timedelta(hours=hours),
        ).select_related("event", "user")
        sent = 0
        for ticket in due:
            # Claim the ticket first, so two runs at once cannot both send.
            claim = Ticket.objects.filter(pk=ticket.pk, reminded_at=None)
            if not claim.update(reminded_at=now):
                continue
            if emails.reminder(ticket):
                sent += 1
            elif ticket.user.email:
                Ticket.objects.filter(pk=ticket.pk).update(reminded_at=None)  # try again later
        self.stdout.write(f"Sent {sent} reminders")
