"""Everything that gives, frees or uses a place at an event."""

from django.db import transaction
from django.utils import timezone

from events import emails
from events.models import Event, Ticket


class TicketError(Exception):
    """A reason to show to the person."""


def _lock(event_id):
    # One change to an event's places at a time, so the last place goes to one person.
    return Event.objects.select_for_update().get(pk=event_id)


def _free_places(event):
    if event.capacity is None:
        return None
    return max(event.capacity - event.tickets.filter(status=Ticket.GOING).count(), 0)


@transaction.atomic
def join(event_id, user):
    event = _lock(event_id)
    if event.is_past:
        raise TicketError("This event has already started")
    free = _free_places(event)
    status = Ticket.WAITING if free == 0 else Ticket.GOING
    ticket, created = Ticket.objects.get_or_create(
        event=event, user=user, defaults={"status": status}
    )
    if created and ticket.status == Ticket.GOING:
        emails.send_after_commit(emails.ticket_confirmed, ticket)
    return ticket


@transaction.atomic
def leave(ticket):
    event = _lock(ticket.event_id)
    ticket = Ticket.objects.filter(pk=ticket.pk).first()
    if ticket is None:
        return
    if ticket.checked_in_at or event.is_past:
        raise TicketError("This event has already started")
    ticket.delete()
    fill_free_places(event.pk)


@transaction.atomic
def fill_free_places(event_id):
    """Give free places to the people who have waited longest."""
    event = _lock(event_id)
    if event.is_past:
        return
    free = _free_places(event)
    waiting = event.tickets.filter(status=Ticket.WAITING)
    for ticket in waiting if free is None else waiting[:free]:
        ticket.status = Ticket.GOING
        ticket.save(update_fields=["status"])
        emails.send_after_commit(emails.place_available, ticket)


@transaction.atomic
def check_in(ticket):
    ticket = Ticket.objects.select_for_update().get(pk=ticket.pk)
    if ticket.status != Ticket.GOING:
        raise TicketError("This person is on the waiting list")
    if ticket.checked_in_at:
        time = timezone.localtime(ticket.checked_in_at)
        raise TicketError(f"This ticket was already used at {time:%H:%M on %d %B}")
    ticket.checked_in_at = timezone.now()
    ticket.save(update_fields=["checked_in_at"])


@transaction.atomic
def delete_user(user):
    """Remove an account and pass its places on to people who are waiting."""
    event_ids = list(
        Ticket.objects.filter(user=user).order_by("event_id").values_list("event_id", flat=True)
    )
    user.delete()
    for event_id in event_ids:
        fill_free_places(event_id)
