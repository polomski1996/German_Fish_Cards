from django.conf import settings
from django.db import models
from django.db.models import Q


class DeckQuerySet(models.QuerySet):
    def available_for(self, user):
        """Zestawy gotowe (owner=None) oraz zestawy należące do użytkownika."""
        if user is None or not user.is_authenticated:
            return self.filter(owner__isnull=True)
        return self.filter(Q(owner__isnull=True) | Q(owner=user))


class Deck(models.Model):
    name = models.CharField("nazwa", max_length=120)
    description = models.TextField("opis", blank=True)
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name="właściciel",
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="decks",
        help_text="Puste = zestaw gotowy (systemowy), widoczny dla wszystkich.",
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
    def card_count(self) -> int:
        # Korzysta z adnotacji, jeśli jest dostępna (unikamy N+1).
        annotated = getattr(self, "num_cards", None)
        if annotated is not None:
            return annotated
        return self.cards.count()


class Card(models.Model):
    deck = models.ForeignKey(Deck, verbose_name="zestaw", on_delete=models.CASCADE, related_name="cards")
    german = models.CharField("niemiecki", max_length=255)
    polish = models.CharField("polski", max_length=255)
    order = models.PositiveIntegerField("kolejność", default=0)
    created_at = models.DateTimeField("utworzono", auto_now_add=True)

    class Meta:
        verbose_name = "fiszka"
        verbose_name_plural = "fiszki"
        ordering = ["deck", "order", "id"]

    def __str__(self):
        return f"{self.german} — {self.polish}"
