import segno
from django.conf import settings
from django.contrib import messages
from django.contrib.auth import get_user_model
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import Group
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import Count, Q
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_POST

from events import tickets
from events.forms import EventForm
from events.models import Category, Event, Ticket
from events.roles import (
    ADMIN,
    ORGANIZER,
    PARTICIPANT,
    admin_required,
    can_manage,
    is_admin,
    organizer_required,
)

User = get_user_model()
GOING = Count("tickets", filter=Q(tickets__status=Ticket.GOING))
WAITING = Count("tickets", filter=Q(tickets__status=Ticket.WAITING))
CHECKED_IN = Count("tickets", filter=Q(tickets__checked_in_at__isnull=False))


def _paginate(request, items, size=12):
    page = Paginator(items, size).get_page(request.GET.get("page"))
    query = request.GET.copy()
    query.pop("page", None)
    page.query = query.urlencode()
    return page


def _managed_event(request, event_id):
    event = get_object_or_404(Event, pk=event_id)
    if not can_manage(request.user, event):
        raise PermissionDenied
    return event


def event_list(request):
    now = timezone.now()
    periods = {
        "upcoming": (Q(date_time__gt=now), "date_time"),
        "today": (Q(date_time__date=timezone.localdate()), "date_time"),
        "past": (Q(date_time__lte=now), "-date_time"),
    }
    when = request.GET.get("when")
    if when not in periods:
        when = "upcoming"
    matches, order = periods[when]
    events = Event.objects.filter(matches).select_related("category").annotate(going=GOING)
    search = request.GET.get("q", "").strip()
    if search:
        events = events.filter(Q(event_name__icontains=search) | Q(location__icontains=search))
    category = request.GET.get("category", "")
    if category.isdecimal():
        events = events.filter(category_id=category)
    context = {
        "page": _paginate(request, events.order_by(order, "pk")),
        "when": when,
        "search": search,
        "category": category,
        "categories": Category.objects.order_by("cat_name"),
    }
    return render(request, "events/list.html", context)


def event_detail(request, event_id):
    events = Event.objects.select_related("category", "organizer").annotate(going=GOING)
    event = get_object_or_404(events, pk=event_id)
    ticket = None
    if request.user.is_authenticated:
        ticket = Ticket.objects.filter(event=event, user=request.user).first()
    context = {
        "event": event,
        "ticket": ticket,
        "places_left": None if event.capacity is None else max(event.capacity - event.going, 0),
        "can_manage": can_manage(request.user, event),
    }
    return render(request, "events/detail.html", context)


def about(request):
    return render(request, "about.html")


@require_POST
@login_required
def join_event(request, event_id):
    get_object_or_404(Event, pk=event_id)
    try:
        ticket = tickets.join(event_id, request.user)
    except tickets.TicketError as error:
        messages.error(request, str(error))
        return redirect("event_detail", event_id)
    return redirect("ticket", ticket.code)


@login_required
def ticket_detail(request, code):
    ticket = get_object_or_404(Ticket.objects.select_related("event"), code=code, user=request.user)
    qr = None
    if ticket.status == Ticket.GOING:
        url = settings.SITE_URL + reverse("check_in", args=[ticket.code])
        qr = segno.make(url, error="m").svg_inline(scale=6, border=2)
    return render(request, "events/ticket.html", {"ticket": ticket, "qr": qr})


@require_POST
@login_required
def leave_event(request, code):
    ticket = get_object_or_404(Ticket, code=code, user=request.user)
    try:
        tickets.leave(ticket)
    except tickets.TicketError as error:
        messages.error(request, str(error))
        return redirect("ticket", code)
    messages.success(request, "You are no longer going to this event.")
    return redirect("event_detail", ticket.event_id)


@login_required
def my_tickets(request):
    mine = Ticket.objects.filter(user=request.user).select_related("event")
    now = timezone.now()
    context = {
        "upcoming": mine.filter(event__date_time__gt=now).order_by("event__date_time"),
        "past": mine.filter(event__date_time__lte=now).order_by("-event__date_time"),
    }
    return render(request, "events/my_tickets.html", context)


@organizer_required
def manage_events(request):
    events = Event.objects.annotate(going=GOING, waiting=WAITING, checked_in=CHECKED_IN)
    if not is_admin(request.user):
        events = events.filter(organizer=request.user)
    context = {"page": _paginate(request, events.order_by("-date_time", "pk"), 20)}
    return render(request, "manage/events.html", context)


@organizer_required
def create_event(request):
    form = EventForm(request.POST or None, request.FILES or None)
    if form.is_valid():
        form.instance.organizer = request.user
        event = form.save()
        messages.success(request, "The event is published.")
        return redirect(event)
    return render(request, "manage/event_form.html", {"form": form})


@login_required
def edit_event(request, event_id):
    event = _managed_event(request, event_id)
    with transaction.atomic():
        if request.method == "POST":
            # Nobody may join while the number of places is being checked and changed.
            event = Event.objects.select_for_update().get(pk=event.pk)
        form = EventForm(request.POST or None, request.FILES or None, instance=event)
        if form.is_valid():
            form.save()
            tickets.fill_free_places(event.pk)
            messages.success(request, "The event is saved.")
            return redirect("event_detail", event.pk)
    return render(request, "manage/event_form.html", {"form": form, "event": event})


@login_required
def delete_event(request, event_id):
    event = _managed_event(request, event_id)
    if request.method == "POST":
        event.delete()
        messages.success(request, "The event is deleted.")
        return redirect("manage_events")
    return render(request, "manage/event_delete.html", {"event": event})


@login_required
def attendees(request, event_id):
    event = _managed_event(request, event_id)
    people = event.tickets.select_related("user").order_by("status", "created_at", "pk")
    search = request.GET.get("q", "").strip()
    if search:
        people = people.filter(
            Q(user__first_name__icontains=search)
            | Q(user__last_name__icontains=search)
            | Q(user__username__icontains=search)
            | Q(user__email__icontains=search)
        )
    counts = event.tickets.aggregate(
        going=Count("pk", filter=Q(status=Ticket.GOING)),
        waiting=Count("pk", filter=Q(status=Ticket.WAITING)),
        checked_in=Count("pk", filter=Q(checked_in_at__isnull=False)),
    )
    context = {
        "event": event,
        "page": _paginate(request, people, 50),
        "search": search,
        "counts": counts,
    }
    return render(request, "manage/attendees.html", context)


@login_required
def check_in(request, code):
    """Opened by scanning the QR code on a ticket."""
    ticket = get_object_or_404(Ticket.objects.select_related("event", "user"), code=code)
    if not can_manage(request.user, ticket.event):
        if ticket.user_id == request.user.pk:
            return redirect("ticket", code)
        raise PermissionDenied
    if request.method == "POST":
        try:
            tickets.check_in(ticket)
            name = ticket.user.get_full_name() or ticket.user.username
            messages.success(request, f"{name} is checked in.")
        except tickets.TicketError as error:
            messages.error(request, str(error))
        return redirect("attendees", ticket.event_id)
    return render(request, "manage/check_in.html", {"ticket": ticket})


@admin_required
def people(request):
    users = User.objects.prefetch_related("groups").order_by("username")
    search = request.GET.get("q", "").strip()
    if search:
        users = users.filter(Q(username__icontains=search) | Q(email__icontains=search))
    context = {
        "page": _paginate(request, users, 25),
        "search": search,
        "roles": [PARTICIPANT, ORGANIZER, ADMIN],
    }
    return render(request, "manage/people.html", context)


def _editable_user(request, user_id):
    user = get_object_or_404(User, pk=user_id)
    # Admins cannot lock themselves out or touch the site owner.
    if user == request.user or user.is_superuser:
        raise PermissionDenied
    return user


@require_POST
@admin_required
def change_role(request, user_id):
    user = _editable_user(request, user_id)
    role = request.POST.get("role")
    if role not in (PARTICIPANT, ORGANIZER, ADMIN):
        raise PermissionDenied
    group, _ = Group.objects.get_or_create(name=role)
    user.groups.set([group])
    messages.success(request, f"{user.username} is now: {role}.")
    return redirect("people")


@admin_required
def delete_person(request, user_id):
    user = _editable_user(request, user_id)
    if request.method == "POST":
        tickets.delete_user(user)
        messages.success(request, "The account is deleted.")
        return redirect("people")
    return render(request, "manage/person_delete.html", {"person": user})
