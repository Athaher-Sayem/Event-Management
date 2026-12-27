import re

from django.contrib.auth.models import User
from django.core import mail
from django.test import TestCase
from django.urls import reverse

OLD, NEW = "the-old-passw0rd", "a-brand-new-passw0rd"


class ProfileTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user("rima", "rima@example.com", OLD)

    def test_changes_the_name_and_nothing_else(self):
        self.client.force_login(self.user)
        self.client.post(
            reverse("profile"),
            {
                "first_name": "Rima",
                "last_name": "Khan",
                "is_superuser": "on",
                "email": "x@example.com",
            },
        )
        self.user.refresh_from_db()
        self.assertEqual(self.user.get_full_name(), "Rima Khan")
        self.assertEqual((self.user.is_superuser, self.user.email), (False, "rima@example.com"))

    def test_changes_the_password(self):
        self.client.force_login(self.user)
        data = {"old_password": OLD, "new_password1": NEW, "new_password2": NEW}
        response = self.client.post(reverse("password_change"), data, follow=True)
        self.assertContains(response, "Your password is changed")
        self.assertTrue(self.client.login(username="rima", password=NEW))

    def test_a_visitor_is_sent_to_the_login(self):
        for name in ("profile", "password_change", "password_change_done"):
            self.assertIn(reverse("login"), self.client.get(reverse(name)).url)

    def test_reset_with_the_mail(self):
        self.client.post(reverse("password_reset"), {"email": "rima@example.com"})
        link = re.search(r"http://testserver(\S+)", mail.outbox[0].body)[1]
        form_url = self.client.get(link).url
        response = self.client.post(
            form_url, {"new_password1": NEW, "new_password2": NEW}, follow=True
        )
        self.assertContains(response, "Your new password is saved")
        self.assertTrue(self.client.login(username="rima", password=NEW))
        self.assertContains(self.client.get(link), "already used")

    def test_an_unknown_email_gets_the_same_answer(self):
        answers = [
            self.client.post(
                reverse("password_reset"), {"email": email}, follow=True
            ).content.decode()
            for email in ("rima@example.com", "nobody@example.com")
        ]
        self.assertTrue(all("If there is an account" in answer for answer in answers))
        self.assertEqual(len(mail.outbox), 1)
