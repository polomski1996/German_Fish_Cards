from django.conf import settings
from django.db import models

DIRECTION_DE_PL = "de_pl"
DIRECTION_PL_DE = "pl_de"
DIRECTION_CHOICES = [
    (DIRECTION_DE_PL, "DE → PL"),
    (DIRECTION_PL_DE, "PL → DE"),
]


class StudySession(models.Model):
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, verbose_name="użytkownik", on_delete=models.CASCADE, related_name="study_sessions"
    )
    deck = models.ForeignKey(
        "cards.Deck", verbose_name="zestaw", on_delete=models.SET_NULL, null=True, blank=True, related_name="sessions"
    )
    started_at = models.DateTimeField("rozpoczęto")
    ended_at = models.DateTimeField("zakończono")
    duration_seconds = models.PositiveIntegerField("czas trwania (s)", default=0)
    correct_count = models.PositiveIntegerField("trafione", default=0)
    wrong_count = models.PositiveIntegerField("nietrafione", default=0)
    deck_card_count = models.PositiveIntegerField(
        "fiszek w zestawie", null=True, blank=True,
        help_text="Liczba fiszek w zestawie w chwili zapisu sesji (pominięte liczą się jako nieznane).",
    )
    start_direction = models.CharField("kierunek startowy", max_length=5, choices=DIRECTION_CHOICES)

    class Meta:
        verbose_name = "sesja nauki"
        verbose_name_plural = "sesje nauki"
        ordering = ["-started_at", "-id"]
        indexes = [models.Index(fields=["user", "deck", "-started_at"])]

    def __str__(self):
        deck = self.deck.name if self.deck else "(usunięty zestaw)"
        return f"{deck} — {self.started_at:%Y-%m-%d %H:%M}"

    @property
    def total(self) -> int:
        return self.correct_count + self.wrong_count

    @property
    def question_count(self) -> int:
        """Liczba wszystkich pytań sesji: fiszki w zestawie, także te bez odpowiedzi."""
        return max(self.deck_card_count or 0, self.total)

    @property
    def unanswered_count(self) -> int:
        return self.question_count - self.total

    @property
    def missed_count(self) -> int:
        """Nietrafione razem z pominiętymi (brak odpowiedzi = nie znam)."""
        return self.wrong_count + self.unanswered_count

    @property
    def accuracy(self) -> float:
        """Wynik w procentach: trafione / wszystkie fiszki zestawu (0, gdy brak pytań)."""
        if self.question_count == 0:
            return 0.0
        return round(self.correct_count * 100 / self.question_count, 1)

    @property
    def avg_seconds_per_card(self) -> float:
        if self.total == 0:
            return 0.0
        return round(self.duration_seconds / self.total, 1)


class SessionAnswer(models.Model):
    session = models.ForeignKey(StudySession, verbose_name="sesja", on_delete=models.CASCADE, related_name="answers")
    card = models.ForeignKey(
        "cards.Card", verbose_name="fiszka", on_delete=models.SET_NULL, null=True, blank=True, related_name="answers"
    )
    was_correct = models.BooleanField("wiedział(a)")
    direction = models.CharField("kierunek", max_length=5, choices=DIRECTION_CHOICES)

    class Meta:
        verbose_name = "odpowiedź"
        verbose_name_plural = "odpowiedzi"
        ordering = ["id"]

    def __str__(self):
        return f"{self.card or '(usunięta fiszka)'}: {'✓' if self.was_correct else '✗'}"
