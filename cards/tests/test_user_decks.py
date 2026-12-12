from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from cards.models import Card, Deck

User = get_user_model()


class UserDeckTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="ala@example.com", email="ala@example.com", password="x-Haslo-123")
        self.other = User.objects.create_user(username="ola@example.com", email="ola@example.com", password="x-Haslo-123")
        self.client.force_login(self.user)

    def make_deck(self, owner=None, **kwargs):
        return Deck.objects.create(name=kwargs.pop("name", "Biologia"), owner=owner or self.user, **kwargs)

    def test_create_requires_login(self):
        self.client.logout()
        response = self.client.get(reverse("cards:deck_create"))
        self.assertEqual(response.status_code, 302)

    def test_create_deck(self):
        response = self.client.post(
            reverse("cards:deck_create"),
            {"name": "Biologia – komórka", "description": "", "front_label": "Pojęcie", "back_label": "Definicja"},
        )
        deck = Deck.objects.get(name="Biologia – komórka")
        self.assertEqual(deck.owner, self.user)
        self.assertEqual((deck.front_label, deck.back_label), ("Pojęcie", "Definicja"))
        self.assertRedirects(response, reverse("cards:deck_edit", args=[deck.id]))

    def test_create_deck_requires_name(self):
        response = self.client.post(reverse("cards:deck_create"), {"name": "", "front_label": "DE", "back_label": "PL"})
        self.assertEqual(response.status_code, 400)
        self.assertContains(response, "Podaj nazwę zestawu.", status_code=400)
        self.assertFalse(Deck.objects.filter(owner=self.user, source__isnull=True).exists())

    def test_home_lists_own_deck_with_edit_link(self):
        deck = self.make_deck()
        response = self.client.get(reverse("cards:home"))
        self.assertContains(response, "Twoje zestawy")
        self.assertContains(response, reverse("cards:deck_edit", args=[deck.id]))
        self.assertContains(response, reverse("cards:deck_create"))

    def test_add_card_appends_in_order(self):
        deck = self.make_deck()
        url = reverse("cards:card_add", args=[deck.id])
        self.client.post(url, {"card-german": "Mitochondrium", "card-polish": "Centrum energetyczne komórki"})
        response = self.client.post(url, {"card-german": "Rybosom", "card-polish": "Synteza białek"})
        self.assertRedirects(response, reverse("cards:deck_edit", args=[deck.id]) + "?dodano=1#nowa-fiszka")
        self.assertEqual(list(deck.cards.order_by("order").values_list("german", flat=True)), ["Mitochondrium", "Rybosom"])

    def test_add_card_validation(self):
        deck = self.make_deck()
        response = self.client.post(reverse("cards:card_add", args=[deck.id]), {"card-german": "X", "card-polish": ""})
        self.assertEqual(response.status_code, 400)
        self.assertContains(response, "Wpisz treść tyłu fiszki.", status_code=400)
        self.assertEqual(deck.cards.count(), 0)

    def test_bulk_add(self):
        deck = self.make_deck()
        Card.objects.create(deck=deck, german="a", polish="b", order=0)
        text = "der Hund ; pies\n\ndie Katze\tkot\nH2O;woda"
        response = self.client.post(reverse("cards:cards_bulk_add", args=[deck.id]), {"bulk-lines": text})
        self.assertEqual(response.status_code, 302)
        self.assertEqual(
            list(deck.cards.order_by("order").values_list("german", "polish")),
            [("a", "b"), ("der Hund", "pies"), ("die Katze", "kot"), ("H2O", "woda")],
        )

    def test_bulk_add_rejects_bad_lines_atomically(self):
        deck = self.make_deck()
        response = self.client.post(reverse("cards:cards_bulk_add", args=[deck.id]), {"bulk-lines": "ok ; dobrze\nbez separatora"})
        self.assertEqual(response.status_code, 400)
        self.assertContains(response, "Nie rozpoznano wierszy: 2", status_code=400)
        self.assertEqual(deck.cards.count(), 0)

    def test_edit_and_delete_card(self):
        deck = self.make_deck()
        card = Card.objects.create(deck=deck, german="alt", polish="stary")
        response = self.client.post(reverse("cards:card_edit", args=[card.id]), {"german": "neu", "polish": "nowy"})
        self.assertEqual(response.status_code, 302)
        card.refresh_from_db()
        self.assertEqual((card.german, card.polish), ("neu", "nowy"))
        self.client.post(reverse("cards:card_delete", args=[card.id]))
        self.assertFalse(Card.objects.filter(pk=card.id).exists())

    def test_update_deck_settings(self):
        deck = self.make_deck()
        self.client.post(
            reverse("cards:deck_edit", args=[deck.id]),
            {"deck-name": "Chemia", "deck-description": "opis", "deck-front_label": "Wzór", "deck-back_label": "Nazwa"},
        )
        deck.refresh_from_db()
        self.assertEqual((deck.name, deck.front_label, deck.back_label), ("Chemia", "Wzór", "Nazwa"))

    def test_delete_deck(self):
        deck = self.make_deck()
        Card.objects.create(deck=deck, german="a", polish="b")
        self.assertEqual(self.client.get(reverse("cards:deck_delete", args=[deck.id])).status_code, 200)
        response = self.client.post(reverse("cards:deck_delete", args=[deck.id]))
        self.assertRedirects(response, reverse("cards:home"))
        self.assertFalse(Deck.objects.filter(pk=deck.id).exists())
        self.assertFalse(Card.objects.filter(deck_id=deck.id).exists())

    def test_cannot_touch_foreign_or_system_decks(self):
        foreign = self.make_deck(owner=self.other, name="Cudzy")
        foreign_card = Card.objects.create(deck=foreign, german="a", polish="b")
        system = Deck.objects.filter(owner__isnull=True).first()
        system_card = system.cards.first()
        for deck in (foreign, system):
            self.assertEqual(self.client.get(reverse("cards:deck_edit", args=[deck.id])).status_code, 404)
            self.assertEqual(
                self.client.post(reverse("cards:card_add", args=[deck.id]), {"card-german": "x", "card-polish": "y"}).status_code,
                404,
            )
            self.assertEqual(self.client.post(reverse("cards:deck_delete", args=[deck.id])).status_code, 404)
        for card in (foreign_card, system_card):
            self.assertEqual(self.client.post(reverse("cards:card_delete", args=[card.id])).status_code, 404)
            self.assertEqual(self.client.get(reverse("cards:card_edit", args=[card.id])).status_code, 404)
        self.assertTrue(Deck.objects.filter(pk=foreign.id).exists())
        self.assertTrue(Card.objects.filter(pk=system_card.id).exists())

    def test_study_page_uses_custom_labels(self):
        deck = self.make_deck(front_label="Pojęcie", back_label="Definicja")
        Card.objects.create(deck=deck, german="Osmoza", polish="Przenikanie wody przez błonę")
        response = self.client.get(reverse("study:study", args=[deck.id]))
        self.assertContains(response, "Pojęcie → Definicja")
        self.assertContains(response, 'data-front-label="Pojęcie"')
        self.assertContains(response, 'data-front-lang=""')

    def test_study_page_keeps_german_labels_for_starter_decks(self):
        system = Deck.objects.filter(owner=self.user, source__isnull=False).first()
        response = self.client.get(reverse("study:study", args=[system.id]))
        self.assertContains(response, "DE → PL")
        self.assertContains(response, 'data-front-lang="de"')


class CollectionMenuAndSearchTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="ala@example.com", email="ala@example.com", password="x-Haslo-123")
        self.client.force_login(self.user)
        self.deck = Deck.objects.create(name="Tiere", owner=self.user)
        self.dog = Card.objects.create(deck=self.deck, german="der Hund", polish="pies", order=0)
        self.cat = Card.objects.create(deck=self.deck, german="die Katze", polish="kot", order=1)
        self.bear = Card.objects.create(deck=self.deck, german="der Bär", polish="niedźwiedź", order=2)

    def test_home_has_menu_with_edit_and_delete_for_every_deck(self):
        response = self.client.get(reverse("cards:home"))
        content = response.content.decode()
        # własny zestaw + 4 kopie gotowych zestawów – każdy ma menu ⋮
        self.assertEqual(content.count("data-menu"), 5)
        self.assertContains(response, "Edytuj zestaw")
        self.assertContains(response, "Usuń zestaw")
        self.assertContains(response, reverse("cards:deck_delete", args=[self.deck.id]))
        self.assertContains(response, 'id="confirm-dialog"')
        self.assertContains(response, "Usunąć zestaw „Tiere”?")

    def test_delete_from_home_requires_post(self):
        # Link w menu bez JS prowadzi do strony potwierdzenia – samo GET niczego nie usuwa.
        self.client.get(reverse("cards:deck_delete", args=[self.deck.id]))
        self.assertTrue(Deck.objects.filter(pk=self.deck.id).exists())
        self.client.post(reverse("cards:deck_delete", args=[self.deck.id]))
        self.assertFalse(Deck.objects.filter(pk=self.deck.id).exists())

    def test_search_hides_non_matching_cards(self):
        response = self.client.get(reverse("cards:deck_edit", args=[self.deck.id]), {"q": "KATZE"})
        self.assertContains(response, 'value="KATZE"')
        self.assertContains(response, "Pasujące fiszki: 1 z 3.")
        content = response.content.decode()
        self.assertIn(f'id="fiszka-{self.cat.id}" data-card-row data-search="die Katze kot">', content)
        self.assertIn(f'id="fiszka-{self.dog.id}" data-card-row data-search="der Hund pies" hidden>', content)

    def test_search_ignores_diacritics_and_matches_back_side(self):
        response = self.client.get(reverse("cards:deck_edit", args=[self.deck.id]), {"q": "niedzwiedz"})
        self.assertContains(response, "Pasujące fiszki: 1 z 3.")
        response = self.client.get(reverse("cards:deck_edit", args=[self.deck.id]), {"q": "bar"})
        self.assertContains(response, "Pasujące fiszki: 1 z 3.")

    def test_search_without_results(self):
        response = self.client.get(reverse("cards:deck_edit", args=[self.deck.id]), {"q": "xyz"})
        self.assertContains(response, "Pasujące fiszki: 0 z 3.")
        self.assertNotContains(response, "data-search-empty hidden")

    def test_inline_edit_keeps_search(self):
        response = self.client.post(
            reverse("cards:card_edit", args=[self.cat.id]), {"german": "die Katze", "polish": "kotek", "q": "katze"}
        )
        self.assertRedirects(response, reverse("cards:deck_edit", args=[self.deck.id]) + f"?q=katze#fiszka-{self.cat.id}")
        self.cat.refresh_from_db()
        self.assertEqual(self.cat.polish, "kotek")

    def test_delete_card_keeps_search(self):
        response = self.client.post(reverse("cards:card_delete", args=[self.dog.id]), {"q": "der"})
        self.assertRedirects(response, reverse("cards:deck_edit", args=[self.deck.id]) + "?q=der#lista-fiszek")
        self.assertFalse(Card.objects.filter(pk=self.dog.id).exists())

    def test_card_delete_has_confirmation(self):
        response = self.client.get(reverse("cards:deck_edit", args=[self.deck.id]))
        self.assertContains(response, "Usunąć tę fiszkę?")
        self.assertContains(response, f'form="usun-{self.dog.id}"')


class BrandingTests(TestCase):
    def test_app_is_called_whiterabbit(self):
        user = User.objects.create_user(username="b@example.com", email="b@example.com", password="x-Haslo-123")
        self.client.force_login(user)
        response = self.client.get(reverse("cards:home"))
        self.assertContains(response, "WhiteRabbit")
        self.assertNotContains(response, "Karten")
        self.assertNotContains(response, "kolekcj")
        manifest = self.client.get(reverse("manifest")).json()
        self.assertEqual(manifest["name"], "WhiteRabbit")
        self.assertNotIn("niemieck", manifest["description"])

    def test_new_deck_has_generic_labels(self):
        user = User.objects.create_user(username="c@example.com", email="c@example.com", password="x-Haslo-123")
        deck = Deck.objects.create(name="Historia", owner=user)
        self.assertEqual((deck.front_label, deck.back_label), ("Przód", "Tył"))
        self.assertFalse(deck.is_language_deck)


class StarterDeckCopyTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="ala@example.com", email="ala@example.com", password="x-Haslo-123")
        self.other = User.objects.create_user(username="ola@example.com", email="ola@example.com", password="x-Haslo-123")
        self.client.force_login(self.user)

    def test_new_user_gets_private_copies_of_starter_decks(self):
        templates = Deck.objects.templates()
        copies = Deck.objects.filter(owner=self.user)
        self.assertEqual(copies.count(), templates.count())
        for copy in copies:
            self.assertEqual(copy.cards.count(), copy.source.cards.count())

    def test_editing_copy_does_not_touch_template_or_other_users(self):
        copy = Deck.objects.filter(owner=self.user).first()
        card = copy.cards.first()
        self.client.post(reverse("cards:card_edit", args=[card.id]), {"german": "Zmienione", "polish": "zmienione"})
        self.assertEqual(Card.objects.filter(german="Zmienione").count(), 1)
        other_copy = Deck.objects.get(owner=self.other, source=copy.source)
        self.assertFalse(other_copy.cards.filter(german="Zmienione").exists())
        self.assertFalse(copy.source.cards.filter(german="Zmienione").exists())

    def test_deleting_copy_keeps_template_and_can_be_restored(self):
        copy = Deck.objects.filter(owner=self.user).first()
        template = copy.source
        self.client.post(reverse("cards:deck_delete", args=[copy.id]))
        self.assertTrue(Deck.objects.filter(pk=template.id).exists())
        self.assertTrue(Deck.objects.filter(owner=self.other, source=template).exists())
        home = self.client.get(reverse("cards:home"))
        self.assertNotContains(home, f'href="{reverse("cards:deck_edit", args=[copy.id])}"')
        self.assertContains(home, "Przywróć usunięte gotowe zestawy (1)")
        self.client.post(reverse("cards:starter_restore"))
        self.assertTrue(Deck.objects.filter(owner=self.user, source=template).exists())
        self.assertNotContains(self.client.get(reverse("cards:home")), "Przywróć usunięte")

    def test_template_decks_are_not_listed_or_studyable(self):
        template = Deck.objects.templates().first()
        self.assertEqual(self.client.get(reverse("study:study", args=[template.id])).status_code, 404)
        home = self.client.get(reverse("cards:home")).content.decode()
        self.assertNotIn(f'href="{reverse("study:study", args=[template.id])}"', home)


class CopyMigrationTests(TestCase):
    """Migracja 0006 – istniejący użytkownicy dostają kopie, historia przechodzi na kopie."""

    def test_migration_moves_history_to_copies(self):
        import importlib

        from django.apps import apps as global_apps
        from django.utils import timezone

        from study.models import SessionAnswer, StudySession

        user = User.objects.create_user(username="x@example.com", email="x@example.com", password="x-Haslo-123")
        Deck.objects.filter(owner=user).delete()  # stan sprzed zmiany: brak kopii
        template = Deck.objects.templates().order_by("id").first()
        card = template.cards.order_by("order", "id").first()
        now = timezone.now()
        session = StudySession.objects.create(
            user=user, deck=template, started_at=now, ended_at=now, correct_count=1, start_direction="de_pl"
        )
        SessionAnswer.objects.create(session=session, card=card, was_correct=True, direction="de_pl")

        module = importlib.import_module("cards.migrations.0006_copy_starter_decks_to_users")
        module.forwards(global_apps, None)
        module.forwards(global_apps, None)  # drugi raz nic nie dubluje

        copy = Deck.objects.get(owner=user, source=template)
        self.assertEqual(Deck.objects.filter(owner=user).count(), Deck.objects.templates().count())
        session.refresh_from_db()
        self.assertEqual(session.deck_id, copy.id)
        answer = session.answers.get()
        self.assertEqual(answer.card.deck_id, copy.id)
        self.assertEqual(answer.card.german, card.german)
