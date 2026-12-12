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
        self.assertContains(response, "Podaj tytuł kolekcji.", status_code=400)
        self.assertFalse(Deck.objects.filter(owner=self.user).exists())

    def test_home_lists_own_deck_with_edit_link(self):
        deck = self.make_deck()
        response = self.client.get(reverse("cards:home"))
        self.assertContains(response, "Moje kolekcje")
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

    def test_study_page_keeps_german_labels_for_system_decks(self):
        system = Deck.objects.filter(owner__isnull=True).first()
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

    def test_home_has_menu_with_edit_and_delete_for_own_decks_only(self):
        response = self.client.get(reverse("cards:home"))
        content = response.content.decode()
        self.assertEqual(content.count("data-menu"), 1)  # tylko własna kolekcja, nie gotowe zestawy
        self.assertContains(response, "Edytuj kolekcję")
        self.assertContains(response, "Usuń kolekcję")
        self.assertContains(response, reverse("cards:deck_delete", args=[self.deck.id]))
        self.assertContains(response, 'id="confirm-dialog"')
        self.assertContains(response, "Usunąć kolekcję „Tiere”?")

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
