import tempfile
from datetime import timedelta
from io import BytesIO, StringIO
from unittest.mock import patch

from django.contrib.auth.models import Group, User
from django.core import mail
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone
from PIL import Image

from events import tickets
from events.models import Category, Event, Ticket

PASSWORD = "a-long-test-password"


class BaseTest(TestCase):
    def setUp(self):
        self.category = Category.objects.create(cat_name="Workshop")
        self.guest = self.make_user("guest", "Participant")
        self.other = self.make_user("other", "Participant")
        self.organizer = self.make_user("organizer", "Organizer")
        self.event = self.make_event()

    def make_user(self, name, role):
        user = User.objects.create(username=name, email=f"{name}@example.com")
        user.groups.add(Group.objects.get(name=role))
        return user

    def make_event(self, **changes):
        values = {
            "event_name": "Django day",
            "event_description": "Learn Django",
            "location": "Dhaka",
            "date_time": timezone.now() + timedelta(days=5),
            "category": self.category,
            "organizer": self.organizer,
        }
        return Event.objects.create(**{**values, **changes})

    def broken_mail(self):
        return patch("events.emails.send_mail", side_effect=OSError)

    def join(self, user, event=None):
        with self.captureOnCommitCallbacks(execute=True):
            return tickets.join((event or self.event).pk, user)


class PageTests(BaseTest):
    def test_public_pages(self):
        for url in [
            "/",
            "/?when=today",
            "/?when=past",
            "/about/",
            "/accounts/login/",
            "/accounts/sign-up/",
            self.event.get_absolute_url(),
        ]:
            with self.subTest(url):
                self.assertEqual(self.client.get(url).status_code, 200)

    def test_search_and_filters(self):
        self.make_event(event_name="Old event", date_time=timezone.now() - timedelta(days=2))
        self.assertContains(self.client.get("/?q=django"), "Django day")
        self.assertNotContains(self.client.get("/?q=nothing"), "Django day")
        self.assertNotContains(self.client.get("/"), "Old event")
        self.assertContains(self.client.get("/?when=past"), "Old event")
        self.assertEqual(self.client.get("/?category=x&when=x&page=x").status_code, 200)

    def test_event_page_does_not_show_who_is_going(self):
        self.join(self.guest)
        page = self.client.get(self.event.get_absolute_url())
        self.assertContains(page, "1 person going")
        self.assertNotContains(page, self.guest.email)


class TicketTests(BaseTest):
    def test_join_gives_one_ticket_with_qr_code_and_email(self):
        self.client.force_login(self.guest)
        with self.captureOnCommitCallbacks(execute=True):
            page = self.client.post(reverse("join_event", args=[self.event.pk]), follow=True)
        self.assertContains(page, "<svg")
        self.client.post(reverse("join_event", args=[self.event.pk]))
        ticket = Ticket.objects.get()
        self.assertEqual(len(mail.outbox), 1)
        self.assertIn(str(ticket.code), mail.outbox[0].body)

    def test_full_event_uses_a_waiting_list_in_order(self):
        event = self.make_event(capacity=1)
        first = self.join(self.guest, event)
        second = self.join(self.other, event)
        third = self.join(self.organizer, event)
        self.assertEqual([second.status, third.status], [Ticket.WAITING] * 2)
        mail.outbox.clear()
        with self.captureOnCommitCallbacks(execute=True):
            tickets.leave(first)
        second.refresh_from_db()
        third.refresh_from_db()
        self.assertEqual([second.status, third.status], [Ticket.GOING, Ticket.WAITING])
        self.assertEqual([message.to for message in mail.outbox], [["other@example.com"]])

    def test_waiting_ticket_has_no_qr_code(self):
        event = self.make_event(capacity=1)
        self.join(self.guest, event)
        ticket = self.join(self.other, event)
        self.client.force_login(self.other)
        page = self.client.get(reverse("ticket", args=[ticket.code]))
        self.assertNotContains(page, "<svg")

    def test_past_events_cannot_be_joined_or_left(self):
        ticket = self.join(self.guest)
        Event.objects.update(date_time=timezone.now() - timedelta(hours=1))
        with self.assertRaises(tickets.TicketError):
            tickets.join(self.event.pk, self.other)
        with self.assertRaises(tickets.TicketError):
            tickets.leave(ticket)

    def test_tickets_are_private(self):
        ticket = self.join(self.guest)
        self.client.force_login(self.other)
        for name in ["ticket", "leave_event"]:
            url = reverse(name, args=[ticket.code])
            response = self.client.get(url) if name == "ticket" else self.client.post(url)
            self.assertEqual(response.status_code, 404)

    def test_actions_do_not_work_by_opening_a_link(self):
        ticket = self.join(self.guest)
        self.client.force_login(self.guest)
        for url in [
            reverse("join_event", args=[self.event.pk]),
            reverse("leave_event", args=[ticket.code]),
            reverse("logout"),
        ]:
            self.assertEqual(self.client.get(url).status_code, 405)

    def test_mail_problem_does_not_lose_the_ticket(self):
        with (
            patch("events.emails.send_mail", side_effect=OSError),
            self.assertLogs("events.emails"),
        ):
            self.join(self.guest)
        self.assertEqual(Ticket.objects.count(), 1)

    def test_deleting_a_person_passes_the_place_on(self):
        event = self.make_event(capacity=1)
        self.join(self.guest, event)
        waiting = self.join(self.other, event)
        tickets.delete_user(self.guest)
        waiting.refresh_from_db()
        self.assertEqual(waiting.status, Ticket.GOING)


class ManageTests(BaseTest):
    def form(self, **changes):
        date = timezone.localtime(self.event.date_time).strftime("%Y-%m-%dT%H:%M")
        return {
            "event_name": "New name",
            "event_description": "Text",
            "location": "Dhaka",
            "category": self.category.pk,
            "date_time": date,
            **changes,
        }

    def test_guests_and_other_organizers_are_kept_out(self):
        rival = self.make_user("rival", "Organizer")
        ticket = self.join(self.guest)
        own = [
            reverse(name, args=[self.event.pk])
            for name in ["edit_event", "delete_event", "attendees"]
        ]
        for user in [self.other, rival]:
            self.client.force_login(user)
            for url in [*own, reverse("check_in", args=[ticket.code])]:
                with self.subTest(user=user.username, url=url):
                    self.assertEqual(self.client.get(url).status_code, 403)
                    self.assertEqual(self.client.post(url).status_code, 403)
        self.client.force_login(self.other)
        for name in ["manage_events", "create_event", "people"]:
            self.assertEqual(self.client.get(reverse(name)).status_code, 403)
        self.client.logout()
        self.assertEqual(self.client.get(own[2]).status_code, 302)

    def test_create_event_with_photo(self):
        photo = BytesIO()
        Image.new("RGB", (2, 2)).save(photo, "PNG")
        upload = SimpleUploadedFile("photo.png", photo.getvalue(), "image/png")
        self.client.force_login(self.organizer)
        with tempfile.TemporaryDirectory() as folder, override_settings(MEDIA_ROOT=folder):
            self.client.post(reverse("create_event"), self.form(image=upload))
        event = Event.objects.get(event_name="New name")
        self.assertEqual(event.organizer, self.organizer)
        self.assertTrue(event.image)

    def test_more_places_help_waiting_people_and_fewer_are_refused(self):
        event = self.make_event(capacity=1)
        self.join(self.guest, event)
        waiting = self.join(self.other, event)
        self.client.force_login(self.organizer)
        url = reverse("edit_event", args=[event.pk])
        self.client.post(url, self.form(capacity=2))
        waiting.refresh_from_db()
        self.assertEqual(waiting.status, Ticket.GOING)
        self.assertContains(self.client.post(url, self.form(capacity=1)), "already have a ticket")

    def test_a_ticket_works_once(self):
        ticket = self.join(self.guest)
        url = reverse("check_in", args=[ticket.code])
        self.client.force_login(self.organizer)
        self.assertContains(self.client.get(url), "Check in")
        self.assertContains(self.client.post(url, follow=True), "guest is checked in")
        self.assertContains(self.client.post(url, follow=True), "already used")
        self.assertContains(self.client.get(url), "Already used")

    def test_waiting_people_cannot_check_in(self):
        event = self.make_event(capacity=1)
        self.join(self.guest, event)
        with self.assertRaises(tickets.TicketError):
            tickets.check_in(self.join(self.other, event))

    def test_delete_needs_confirmation(self):
        self.client.force_login(self.organizer)
        url = reverse("delete_event", args=[self.event.pk])
        self.client.get(url)
        self.assertTrue(Event.objects.exists())
        self.client.post(url)
        self.assertFalse(Event.objects.exists())

    def test_admin_manages_people_but_not_the_owner_or_themselves(self):
        admin = self.make_user("boss", "Admin")
        owner = User.objects.create_superuser("owner", password=PASSWORD)
        self.client.force_login(admin)
        self.assertContains(self.client.get(reverse("people")), "guest@example.com")
        self.client.post(reverse("change_role", args=[self.guest.pk]), {"role": "Organizer"})
        self.assertEqual(self.guest.groups.get().name, "Organizer")
        for user in [admin, owner]:
            for name in ["change_role", "delete_person"]:
                response = self.client.post(reverse(name, args=[user.pk]), {"role": "Participant"})
                self.assertEqual(response.status_code, 403)
        self.client.post(reverse("delete_person", args=[self.other.pk]))
        self.assertFalse(User.objects.filter(username="other").exists())


class AccountTests(TestCase):
    form = {
        "username": "new",
        "email": "new@example.com",
        "password1": PASSWORD,
        "password2": PASSWORD,
    }

    @override_settings(ACTIVATE_BY_EMAIL=True)
    def test_activation_link_works_once(self):
        self.client.post(reverse("sign-up"), self.form)
        user = User.objects.get()
        self.assertFalse(user.is_active)
        self.assertEqual(user.groups.get().name, "Participant")
        link = next(x for x in mail.outbox[0].body.split() if "/activate/" in x)
        path = link[link.index("/accounts/") :]
        self.client.get(path)
        user.refresh_from_db()
        self.assertTrue(user.is_active)
        User.objects.update(is_active=False)
        self.client.get(path)
        user.refresh_from_db()
        self.assertFalse(user.is_active)

    @override_settings(ACTIVATE_BY_EMAIL=False)
    def test_sign_up_and_log_in_without_email(self):
        self.client.post(reverse("sign-up"), self.form)
        login = {"username": "new", "password": PASSWORD}
        self.assertRedirects(self.client.post(reverse("login"), login), "/")
        again = self.client.post(reverse("sign-up"), {**self.form, "username": "new2"})
        self.assertContains(again, "already exists")

    def test_bad_activation_link(self):
        for uid in ["x", "MQ", "%F0"]:
            self.assertEqual(self.client.get(f"/accounts/activate/{uid}/bad/").status_code, 302)


class CommandTests(BaseTest):
    def test_reminders_go_out_once_and_only_when_due(self):
        soon = self.make_event(date_time=timezone.now() + timedelta(hours=3), capacity=1)
        self.join(self.guest, soon)
        self.join(self.other, soon)  # waiting
        self.join(self.other)  # five days away
        mail.outbox.clear()
        for _ in range(2):
            call_command("send_reminders", stdout=StringIO())
        self.assertEqual([message.to for message in mail.outbox], [["guest@example.com"]])

    def test_failed_reminder_is_tried_again(self):
        soon = self.make_event(date_time=timezone.now() + timedelta(hours=3))
        self.join(self.guest, soon)
        mail.outbox.clear()
        with (
            patch("events.emails.send_mail", side_effect=OSError),
            self.assertLogs("events.emails"),
        ):
            call_command("send_reminders", stdout=StringIO())
        call_command("send_reminders", stdout=StringIO())
        self.assertEqual(len(mail.outbox), 1)

    def test_seed_demo_can_be_repeated(self):
        Event.objects.all().delete()
        for _ in range(2):
            call_command("seed_demo", password=PASSWORD, stdout=StringIO())
        self.assertEqual(Event.objects.count(), 6)
        self.assertEqual(Ticket.objects.filter(status=Ticket.WAITING).count(), 1)
