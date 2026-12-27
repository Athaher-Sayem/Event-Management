from datetime import timedelta
from threading import Barrier, Thread
from unittest import skipUnless

from django.contrib.auth.models import User
from django.db import connection
from django.db.migrations.executor import MigrationExecutor
from django.test import TransactionTestCase
from django.utils import timezone

from events import tickets
from events.models import Category, Event, Ticket


class LastPlaceTests(TransactionTestCase):
    @skipUnless(connection.vendor == "postgresql", "SQLite has no row locks")
    def test_people_racing_for_the_last_place(self):
        event = Event.objects.create(
            event_name="Small",
            location="Dhaka",
            date_time=timezone.now() + timedelta(days=1),
            category=Category.objects.create(cat_name="Talk"),
            capacity=1,
        )
        users = [User.objects.create(username=f"user{number}") for number in range(5)]
        start = Barrier(len(users))

        def join(user):
            try:
                start.wait()
                tickets.join(event.pk, user)
            finally:
                connection.close()

        threads = [Thread(target=join, args=[user]) for user in users]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()
        self.assertEqual(Ticket.objects.count(), 5)
        self.assertEqual(Ticket.objects.filter(status=Ticket.GOING).count(), 1)


class MigrationTests(TransactionTestCase):
    def test_old_rsvps_become_tickets(self):
        executor = MigrationExecutor(connection)
        latest = executor.loader.graph.leaf_nodes()
        try:
            executor.migrate([("events", "0003_add_image_field_if_missing")])
            apps = executor.loader.project_state(
                [("events", "0003_add_image_field_if_missing")]
            ).apps
            user_model = apps.get_model("auth", "User")
            both, rsvp_only = (user_model.objects.create(username=name) for name in "ab")
            category = apps.get_model("events", "Category").objects.create(cat_name="Talk")
            event = apps.get_model("events", "Event").objects.create(
                event_name="Old", location="Dhaka", category=category
            )
            event.participants.add(both)
            rsvp = apps.get_model("events", "RSPV")
            rsvp.objects.create(event=event, user=both)
            rsvp.objects.create(event=event, user=rsvp_only)
        finally:
            executor = MigrationExecutor(connection)
            executor.migrate(latest)
        self.assertEqual(
            set(Ticket.objects.values_list("user__username", "status")),
            {("a", "going"), ("b", "going")},
        )
        self.assertEqual(len(set(Ticket.objects.values_list("code"))), 2)
        self.assertFalse(Event.objects.get().image)
