from django.test import TestCase
from django.urls import reverse


class PublicPageTests(TestCase):
    """The migrations apply cleanly and every public page renders."""

    def test_public_pages_render(self):
        for name in ['home', 'today_events', 'upcoming_events', 'past_events',
                     'about_us', 'Search_event_view', 'login', 'sign-up']:
            with self.subTest(page=name):
                self.assertEqual(self.client.get(reverse(name)).status_code, 200)

    def test_dashboards_require_login(self):
        for name in ['admin_dashboard', 'organizer_dashboard', 'participant_dashboard']:
            with self.subTest(page=name):
                self.assertEqual(self.client.get(reverse(name)).status_code, 302)
