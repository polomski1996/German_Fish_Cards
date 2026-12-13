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

    def test_register_creates_inactive_user_and_sends_activation_email(self):
        response = self.post()
        self.assertRedirects(response, reverse("accounts:activation_sent"))
        user = User.objects.get()
        self.assertEqual(user.username, "nowy@example.com")
        self.assertEqual(user.email, "nowy@example.com")
        self.assertFalse(user.is_active)
        self.assertNotIn("_auth_user_id", self.client.session)
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[0].to, ["nowy@example.com"])
        self.assertIn("/konto/aktywacja/", mail.outbox[0].body)
        page = self.client.get(reverse("accounts:activation_sent"))
        self.assertContains(page, "nowy@example.com")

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


def activation_link(message):
    import re

    return re.search(r"https?://[^/\s]+(/konto/aktywacja/\S+/)", message.body).group(1)


class ActivationTests(TestCase):
    def setUp(self):
        from django.core.cache import cache

        cache.clear()

    def register(self, email="nowy@example.com"):
        self.client.post(reverse("accounts:register"), {"email": email, "password1": PASSWORD, "password2": PASSWORD})
        return User.objects.get(email=email)

    def test_activation_link_activates_and_logs_in(self):
        user = self.register()
        response = self.client.get(activation_link(mail.outbox[0]))
        self.assertRedirects(response, reverse("cards:home"))
        user.refresh_from_db()
        self.assertTrue(user.is_active)
        self.assertEqual(int(self.client.session["_auth_user_id"]), user.pk)

    def test_activation_link_works_only_once(self):
        self.register()
        link = activation_link(mail.outbox[0])
        self.client.get(link)
        self.client.post(reverse("accounts:logout"))
        response = self.client.get(link)
        self.assertRedirects(response, reverse("accounts:login"))
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_invalid_token_shows_resend_form(self):
        user = self.register()
        link = activation_link(mail.outbox[0])
        bad = link.rstrip("/").rsplit("/", 1)[0] + "/zly-token/"
        response = self.client.get(bad)
        self.assertEqual(response.status_code, 400)
        self.assertContains(response, "Link wygasł", status_code=400)
        user.refresh_from_db()
        self.assertFalse(user.is_active)

    def test_garbage_uid(self):
        response = self.client.get(reverse("accounts:activate", kwargs={"uidb64": "xxx", "token": "abc-def"}))
        self.assertEqual(response.status_code, 400)

    def test_login_inactive_explains_and_offers_resend(self):
        self.register()
        response = self.client.post(reverse("accounts:login"), {"username": "nowy@example.com", "password": PASSWORD})
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Konto nie zostało jeszcze aktywowane")
        self.assertContains(response, reverse("accounts:resend_activation") + "?email=nowy%40example.com")
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_login_inactive_wrong_password_gives_generic_error(self):
        self.register()
        response = self.client.post(reverse("accounts:login"), {"username": "nowy@example.com", "password": "zle"})
        self.assertContains(response, "Nieprawidłowy e-mail lub hasło.")
        self.assertNotContains(response, "aktywowane")

    def test_resend_sends_new_link_and_new_link_works(self):
        from django.core.cache import cache

        user = self.register()
        cache.clear()  # pomiń limit 60 s
        response = self.client.post(reverse("accounts:resend_activation"), {"email": "NOWY@example.com"})
        self.assertRedirects(response, reverse("accounts:activation_sent"))
        self.assertEqual(len(mail.outbox), 2)
        self.client.get(activation_link(mail.outbox[1]))
        user.refresh_from_db()
        self.assertTrue(user.is_active)

    def test_resend_is_rate_limited(self):
        self.register()
        self.client.post(reverse("accounts:resend_activation"), {"email": "nowy@example.com"})
        self.assertEqual(len(mail.outbox), 1)

    def test_resend_unknown_or_active_email_same_response_no_mail(self):
        User.objects.create_user(username="ala@example.com", email="ala@example.com", password=PASSWORD)
        for email in ["nikt@example.com", "ala@example.com"]:
            response = self.client.post(reverse("accounts:resend_activation"), {"email": email})
            self.assertRedirects(response, reverse("accounts:activation_sent"))
        self.assertEqual(len(mail.outbox), 0)

    def test_register_again_with_pending_email_points_to_resend(self):
        self.register()
        response = self.client.post(
            reverse("accounts:register"), {"email": "nowy@example.com", "password1": PASSWORD, "password2": PASSWORD}
        )
        self.assertContains(response, "czeka na aktywację")
        self.assertContains(response, reverse("accounts:resend_activation"))
        self.assertEqual(User.objects.count(), 1)

    def test_smtp_failure_does_not_break_registration(self):
        from unittest import mock

        with mock.patch("accounts.activation.send_mail", side_effect=OSError("smtp down")):
            response = self.client.post(
                reverse("accounts:register"),
                {"email": "nowy@example.com", "password1": PASSWORD, "password2": PASSWORD},
            )
        self.assertRedirects(response, reverse("accounts:activation_sent"))
        self.assertFalse(User.objects.get().is_active)

    def test_existing_users_stay_active(self):
        """Konta tworzone poza rejestracją (np. istniejące, createsuperuser) są aktywne – brak migracji."""
        user = User.objects.create_user(username="stary@example.com", email="stary@example.com", password=PASSWORD)
        self.assertTrue(user.is_active)
        response = self.client.post(reverse("accounts:login"), {"username": "stary@example.com", "password": PASSWORD})
        self.assertRedirects(response, reverse("cards:home"))

    def test_activation_pages_bypass_service_worker(self):
        self.assertTrue(reverse("accounts:resend_activation").startswith("/konto/"))
        self.assertTrue(reverse("accounts:activation_sent").startswith("/konto/"))
        self.assertTrue(reverse("accounts:activate", kwargs={"uidb64": "a", "token": "b"}).startswith("/konto/"))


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
        for name in [
            "accounts:login",
            "accounts:register",
            "accounts:password_reset",
            "accounts:resend_activation",
            "accounts:activation_sent",
        ]:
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
