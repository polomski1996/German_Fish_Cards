from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from cards.models import Card, Deck

User = get_user_model()

SYSTEM_DECK_NAMES = ["Powitania i podstawy", "Zakupy i jedzenie", "Podróże", "Praca i codzienność"]


class SeedMigrationTests(TestCase):
    def test_four_system_decks_with_twenty_cards(self):
        decks = Deck.objects.filter(owner__isnull=True)
        self.assertEqual(sorted(d.name for d in decks), sorted(SYSTEM_DECK_NAMES))
        for deck in decks:
            self.assertEqual(deck.card_count, 20, deck.name)

    def test_cards_are_short_sentences(self):
        for card in Card.objects.filter(deck__owner__isnull=True):
            self.assertTrue(card.german and card.polish)
            self.assertLessEqual(len(card.german.split()), 8, card.german)
            self.assertIn(card.german[-1], ".!?", card.german)


class DeckCardsApiTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="ala@example.com", email="ala@example.com", password="x-Haslo-123")
        self.other = User.objects.create_user(username="ola@example.com", email="ola@example.com", password="x-Haslo-123")
        self.system_deck = Deck.objects.filter(owner__isnull=True).first()
        self.own_deck = Deck.objects.create(name="Mój", owner=self.user)
        Card.objects.create(deck=self.own_deck, german="Hallo!", polish="Cześć!")
        self.foreign_deck = Deck.objects.create(name="Cudzy", owner=self.other)

    def url(self, deck_id):
        return reverse("cards:api_deck_cards", args=[deck_id])

    def test_requires_login(self):
        response = self.client.get(self.url(self.system_deck.id))
        self.assertEqual(response.status_code, 401)

    def test_template_deck_is_404_but_own_copy_works(self):
        self.client.force_login(self.user)
        self.assertEqual(self.client.get(self.url(self.system_deck.id)).status_code, 404)
        copy = Deck.objects.get(owner=self.user, source=self.system_deck)
        response = self.client.get(self.url(copy.id))
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data["deck"], {"id": copy.id, "name": self.system_deck.name})
        self.assertEqual(len(data["cards"]), 20)
        self.assertEqual(set(data["cards"][0]), {"id", "german", "polish"})

    def test_own_deck(self):
        self.client.force_login(self.user)
        response = self.client.get(self.url(self.own_deck.id))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.json()["cards"]), 1)

    def test_foreign_deck_404(self):
        self.client.force_login(self.user)
        self.assertEqual(self.client.get(self.url(self.foreign_deck.id)).status_code, 404)

    def test_missing_deck_404(self):
        self.client.force_login(self.user)
        self.assertEqual(self.client.get(self.url(999999)).status_code, 404)


class HomeViewTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="ala@example.com", email="ala@example.com", password="x-Haslo-123")
        self.other = User.objects.create_user(username="ola@example.com", email="ola@example.com", password="x-Haslo-123")
        Deck.objects.create(name="Cudzy zestaw", owner=self.other)
        Deck.objects.create(name="Mój zestaw", owner=self.user)

    def test_lists_system_and_own_decks_only(self):
        self.client.force_login(self.user)
        response = self.client.get(reverse("cards:home"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Powitania i podstawy")
        self.assertContains(response, "Mój zestaw")
        self.assertNotContains(response, "Cudzy zestaw")
        self.assertContains(response, "Jeszcze nie ćwiczone")
