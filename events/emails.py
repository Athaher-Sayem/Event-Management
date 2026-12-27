import logging
from functools import partial

from django.conf import settings
from django.contrib.auth.tokens import default_token_generator
from django.core.mail import send_mail
from django.db import transaction
from django.template.loader import render_to_string
from django.urls import reverse
from django.utils.encoding import force_bytes
from django.utils.http import urlsafe_base64_encode

logger = logging.getLogger(__name__)


def send_after_commit(send, *args):
    transaction.on_commit(partial(send, *args))


def _send(user, subject, template, **context):
    """Return whether the email went out. A mail problem must not break the page."""
    if not user.email:
        return False
    body = render_to_string(f"emails/{template}.txt", {"user": user, **context})
    try:
        send_mail(" ".join(subject.split()), body, settings.DEFAULT_FROM_EMAIL, [user.email])
    except OSError:  # includes every SMTP error
        logger.exception("Could not send the %s email", template)
        return False
    return True


def _ticket_url(ticket):
    return settings.SITE_URL + reverse("ticket", args=[ticket.code])


def activate_account(user):
    uid = urlsafe_base64_encode(force_bytes(user.pk))
    token = default_token_generator.make_token(user)
    url = settings.SITE_URL + reverse("activate_account", args=[uid, token])
    return _send(user, "Activate your account", "activate", url=url)


def ticket_confirmed(ticket):
    event = ticket.event
    url = _ticket_url(ticket)
    return _send(ticket.user, f"Your ticket for {event}", "ticket", event=event, url=url)


def place_available(ticket):
    event = ticket.event
    url = _ticket_url(ticket)
    return _send(ticket.user, f"You have a place at {event}", "place", event=event, url=url)


def reminder(ticket):
    event = ticket.event
    url = _ticket_url(ticket)
    return _send(ticket.user, f"Reminder: {event}", "reminder", event=event, url=url)
