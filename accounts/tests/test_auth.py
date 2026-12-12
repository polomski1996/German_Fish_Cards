from django.contrib.auth import get_user_model
from django.core import mail
from django.test import TestCase
from django.urls import reverse

User = get_user_model()
PASSWORD = "Fiszki-Test-2024!"


class RegistrationTests(TestCase):
    def post(self, **overrides):
        data = {"email": "Nowy@Example.com", "password1": PASSWORD, "password2": PASSWORD}
        data.update(overrides)
        return self.client.post(reverse("accounts:register"), data)

    def test_register_creates_user_and_logs_in(self):
        response = self.post()
        self.assertRedirects(response, reverse("cards:home"))
        user = User.objects.get()
        self.assertEqual(user.username, "nowy@example.com")
        self.assertEqual(user.email, "nowy@example.com")
        self.assertEqual(int(self.client.session["_auth_user_id"]), user.pk)

    def test_duplicate_email_case_insensitive(self):
        User.objects.create_user(username="nowy@example.com", email="nowy@example.com", password=PASSWORD)
        response = self.post(email="NOWY@example.COM")
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Konto z tym adresem e-mail już istnieje.")
        self.assertEqual(User.objects.count(), 1)

    def test_password_mismatch(self):
        response = self.post(password2="inne-haslo-123")
        self.assertContains(response, "Hasła nie są identyczne.")
        self.assertFalse(User.objects.exists())

    def test_weak_password_polish_message(self):
        response = self.post(password1="12345678", password2="12345678")
        self.assertEqual(response.status_code, 200)
        self.assertFalse(User.objects.exists())
        self.assertContains(response, "field__error")


class LoginLogoutTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="ala@example.com", email="ala@example.com", password=PASSWORD)

    def test_login_with_email_case_insensitive(self):
        response = self.client.post(reverse("accounts:login"), {"username": "ALA@example.com", "password": PASSWORD})
        self.assertRedirects(response, reverse("cards:home"))

    def test_login_wrong_password(self):
        response = self.client.post(reverse("accounts:login"), {"username": "ala@example.com", "password": "zle"})
        self.assertContains(response, "Nieprawidłowy e-mail lub hasło.")

    def test_logout_requires_post(self):
        self.client.force_login(self.user)
        self.assertEqual(self.client.get(reverse("accounts:logout")).status_code, 405)
        response = self.client.post(reverse("accounts:logout"))
        self.assertRedirects(response, reverse("accounts:login"), fetch_redirect_response=False)
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_password_reset_sends_email(self):
        response = self.client.post(reverse("accounts:password_reset"), {"email": "ala@example.com"})
        self.assertRedirects(response, reverse("accounts:password_reset_done"))
        self.assertEqual(len(mail.outbox), 1)
        self.assertIn("/konto/reset-hasla/", mail.outbox[0].body)

    def test_password_reset_link_from_email_shows_form_and_sets_password(self):
        """Pełna ścieżka: link z maila -> przekierowanie -> formularz nowego hasła -> zapis."""
        import re

        self.client.post(reverse("accounts:password_reset"), {"email": "ala@example.com"})
        link = re.search(r"https?://[^/\s]+(/konto/reset-hasla/\S+/)", mail.outbox[0].body).group(1)

        response = self.client.get(link)
        self.assertEqual(response.status_code, 302)
        form_url = response["Location"]
        self.assertTrue(form_url.endswith("/set-password/"))

        response = self.client.get(form_url)
        self.assertContains(response, "Ustaw nowe hasło")
        self.assertContains(response, 'name="new_password1"')
        self.assertNotContains(response, "Link wygasł")

        response = self.client.post(form_url, {"new_password1": "NoweHaslo#2026", "new_password2": "NoweHaslo#2026"})
        self.assertRedirects(response, reverse("accounts:password_reset_complete"))
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password("NoweHaslo#2026"))


class LoginRequiredTests(TestCase):
    def test_anonymous_redirected_to_login(self):
        for name, args in [("cards:home", []), ("study:history", []), ("study:study", [1]), ("study:summary", [1])]:
            url = reverse(name, args=args)
            response = self.client.get(url)
            self.assertRedirects(
                response, f"{reverse('accounts:login')}?next={url}", fetch_redirect_response=False, msg_prefix=name
            )

    def test_public_pages(self):
        for name in ["accounts:login", "accounts:register", "accounts:password_reset"]:
            self.assertEqual(self.client.get(reverse(name)).status_code, 200, name)

    def test_session_cookie_age_30_days(self):
        from django.conf import settings

        self.assertEqual(settings.SESSION_COOKIE_AGE, 30 * 24 * 60 * 60)


class PwaTests(TestCase):
    def test_manifest(self):
        response = self.client.get("/manifest.webmanifest")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Content-Type"], "application/manifest+json")
        data = response.json()
        self.assertEqual(data["display"], "standalone")
        self.assertEqual(data["start_url"], "/")
        self.assertEqual(len(data["icons"]), 3)
        self.assertIn("maskable", [i["purpose"] for i in data["icons"]])

    def test_service_worker(self):
        response = self.client.get("/sw.js")
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response["Content-Type"].startswith("application/javascript"))
        self.assertEqual(response["Service-Worker-Allowed"], "/")
        self.assertContains(response, "/offline/")

    def test_service_worker_skips_account_pages(self):
        """SW nie może przechwytywać stron konta – link resetu hasła z maila idzie prosto do serwera."""
        response = self.client.get("/sw.js")
        self.assertContains(response, 'const BYPASS_PREFIXES = ["/konto/", "/admin/"];')
        self.assertContains(response, "BYPASS_PREFIXES.some(")

    def test_offline_page(self):
        response = self.client.get("/offline/")
        self.assertContains(response, "Brak połączenia z internetem")
