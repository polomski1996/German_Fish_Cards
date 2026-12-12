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
