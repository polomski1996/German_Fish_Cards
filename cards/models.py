from django.conf import settings
from django.db import models


class DeckQuerySet(models.QuerySet):
    def available_for(self, user):
        """Zestawy użytkownika. Gotowe zestawy (owner=None) to tylko szablony –
        każdy użytkownik dostaje ich prywatne kopie, które może edytować i usuwać."""
        if user is None or not user.is_authenticated:
            return self.none()
        return self.filter(owner=user)

    def templates(self):
        """Gotowe zestawy-szablony, kopiowane na nowe konta."""
        return self.filter(owner__isnull=True)


class Deck(models.Model):
    name = models.CharField("nazwa", max_length=120)
    description = models.TextField("opis", blank=True)
    front_label = models.CharField(
        "etykieta przodu",
        max_length=20,
        default="Przód",
        help_text="Krótka etykieta pokazywana na przedniej stronie fiszki, np. DE, EN, Pojęcie.",
    )
    back_label = models.CharField(
        "etykieta tyłu",
        max_length=20,
        default="Tył",
        help_text="Krótka etykieta pokazywana na tylnej stronie fiszki, np. PL, Definicja.",
    )
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name="właściciel",
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="decks",
        help_text="Puste = gotowy zestaw-szablon: każde nowe konto dostaje jego prywatną kopię.",
    )
    source = models.ForeignKey(
        "self",
        verbose_name="skopiowano z",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="copies",
        help_text="Gotowy zestaw, z którego powstała ta kopia użytkownika.",
    )
    created_at = models.DateTimeField("utworzono", auto_now_add=True)

    objects = DeckQuerySet.as_manager()

    class Meta:
        verbose_name = "zestaw"
        verbose_name_plural = "zestawy"
        ordering = ["id"]

    def __str__(self):
        return self.name

    @property
    def is_system(self) -> bool:
        return self.owner_id is None

    @property
    def has_default_labels(self) -> bool:
        """Etykiety domyślne (Przód/Tył) – nie ma potrzeby pokazywać ich jako plakietki."""
        return (self.front_label, self.back_label) == ("Przód", "Tył")

    @property
    def is_language_deck(self) -> bool:
        """Zestaw z etykietami DE/PL – wtedy ustawiamy atrybuty lang (poprawna wymowa i dzielenie wyrazów)."""
        return (self.front_label, self.back_label) == ("DE", "PL")

    def is_editable_by(self, user) -> bool:
        return self.owner_id is not None and user.is_authenticated and self.owner_id == user.id

    @property
    def card_count(self) -> int:
        # Korzysta z adnotacji, jeśli jest dostępna (unikamy N+1).
        annotated = getattr(self, "num_cards", None)
        if annotated is not None:
            return annotated
        return self.cards.count()


class Card(models.Model):
    deck = models.ForeignKey(Deck, verbose_name="zestaw", on_delete=models.CASCADE, related_name="cards")
    # Nazwy pól zostają historyczne (german/polish) – oznaczają po prostu przód i tył fiszki.
    german = models.CharField("przód", max_length=500)
    polish = models.CharField("tył", max_length=500)
    order = models.PositiveIntegerField("kolejność", default=0)
    created_at = models.DateTimeField("utworzono", auto_now_add=True)

    class Meta:
        verbose_name = "fiszka"
        verbose_name_plural = "fiszki"
        ordering = ["deck", "order", "id"]

    def __str__(self):
        return f"{self.german} — {self.polish}"
