"""Logika domenowa nauki: walidacja i zapis sesji, porównanie z poprzednią sesją."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import timedelta

from django.db import transaction
from django.utils import timezone
from django.utils.dateparse import parse_datetime

from cards.models import Deck

from .models import DIRECTION_CHOICES, SessionAnswer, StudySession

VALID_DIRECTIONS = {value for value, _ in DIRECTION_CHOICES}
MAX_ANSWERS = 500
MAX_DURATION = timedelta(hours=6)
CLOCK_SKEW_TOLERANCE = timedelta(minutes=5)


class SessionValidationError(Exception):
    """Błąd walidacji danych sesji (komunikat po polsku, do pokazania użytkownikowi)."""

    def __init__(self, message: str, status: int = 400):
        super().__init__(message)
        self.message = message
        self.status = status


def _parse_int(value, field: str) -> int:
    if isinstance(value, bool) or not isinstance(value, (int, str)):
        raise SessionValidationError(f"Nieprawidłowa wartość pola {field}.")
    try:
        return int(value)
    except (TypeError, ValueError):
        raise SessionValidationError(f"Nieprawidłowa wartość pola {field}.") from None


def _parse_dt(value, field: str):
    if not isinstance(value, str):
        raise SessionValidationError(f"Pole {field} musi być datą w formacie ISO 8601.")
    try:
        dt = parse_datetime(value)
    except ValueError:
        dt = None
    if dt is None:
        raise SessionValidationError(f"Pole {field} musi być datą w formacie ISO 8601.")
    if timezone.is_naive(dt):
        dt = timezone.make_aware(dt, timezone.get_default_timezone())
    return dt


def _parse_direction(value, field: str) -> str:
    if value not in VALID_DIRECTIONS:
        raise SessionValidationError(f"Pole {field} musi mieć wartość „de_pl” lub „pl_de”.")
    return value


def create_study_session(user, payload) -> StudySession:
    """Waliduje dane z klienta i zapisuje sesję wraz z odpowiedziami (w transakcji).

    Liczniki i czas trwania są wyliczane po stronie serwera.
    """
    if not isinstance(payload, dict):
        raise SessionValidationError("Nieprawidłowy format danych.")

    deck_id = _parse_int(payload.get("deck_id"), "deck_id")
    deck = Deck.objects.available_for(user).filter(pk=deck_id).first()
    if deck is None:
        raise SessionValidationError("Nie znaleziono zestawu.", status=404)

    started_at = _parse_dt(payload.get("started_at"), "started_at")
    ended_at = _parse_dt(payload.get("ended_at"), "ended_at")
    if ended_at < started_at:
        raise SessionValidationError("Data zakończenia nie może być wcześniejsza niż data rozpoczęcia.")
    if ended_at - started_at > MAX_DURATION:
        raise SessionValidationError("Sesja nie może trwać dłużej niż 6 godzin.")
    if ended_at > timezone.now() + CLOCK_SKEW_TOLERANCE:
        raise SessionValidationError("Data zakończenia nie może być w przyszłości.")

    start_direction = _parse_direction(payload.get("start_direction"), "start_direction")

    raw_answers = payload.get("answers")
    if not isinstance(raw_answers, list) or not raw_answers:
        raise SessionValidationError("Sesja musi zawierać co najmniej jedną odpowiedź.")
    if len(raw_answers) > MAX_ANSWERS:
        raise SessionValidationError(f"Sesja może zawierać maksymalnie {MAX_ANSWERS} odpowiedzi.")

    answers = []
    for index, item in enumerate(raw_answers, start=1):
        if not isinstance(item, dict):
            raise SessionValidationError(f"Nieprawidłowa odpowiedź nr {index}.")
        card_id = _parse_int(item.get("card_id"), "card_id")
        was_correct = item.get("was_correct")
        if not isinstance(was_correct, bool):
            raise SessionValidationError("Pole was_correct musi mieć wartość true lub false.")
        direction = _parse_direction(item.get("direction"), "direction")
        answers.append((card_id, was_correct, direction))

    deck_card_ids = set(deck.cards.values_list("id", flat=True))
    if any(card_id not in deck_card_ids for card_id, _, _ in answers):
        raise SessionValidationError("Odpowiedzi zawierają fiszki spoza wybranego zestawu.")

    correct = sum(1 for _, ok, _ in answers if ok)
    with transaction.atomic():
        session = StudySession.objects.create(
            user=user,
            deck=deck,
            started_at=started_at,
            ended_at=ended_at,
            duration_seconds=round((ended_at - started_at).total_seconds()),
            correct_count=correct,
            wrong_count=len(answers) - correct,
            deck_card_count=len(deck_card_ids),
            start_direction=start_direction,
        )
        SessionAnswer.objects.bulk_create(
            SessionAnswer(session=session, card_id=card_id, was_correct=ok, direction=direction)
            for card_id, ok, direction in answers
        )
    return session


# --- Porównanie z poprzednią sesją -------------------------------------------------


def _format_decimal(value: float) -> str:
    return f"{value:.1f}".replace(".", ",")


@dataclass(frozen=True)
class SessionComparison:
    previous: StudySession | None
    accuracy_delta: int | None = None  # punkty procentowe (zaokrąglone)
    avg_time_delta: float | None = None  # sekundy na fiszkę; ujemne = szybciej

    @property
    def is_first(self) -> bool:
        return self.previous is None

    @property
    def accuracy_trend(self) -> str:
        if not self.accuracy_delta:
            return "same"
        return "up" if self.accuracy_delta > 0 else "down"

    @property
    def accuracy_label(self) -> str:
        if self.accuracy_delta is None:
            return ""
        if self.accuracy_delta == 0:
            return "bez zmian"
        sign = "+" if self.accuracy_delta > 0 else "−"
        return f"{sign}{abs(self.accuracy_delta)} p.p."

    @property
    def time_trend(self) -> str:
        if not self.avg_time_delta:
            return "same"
        return "faster" if self.avg_time_delta < 0 else "slower"

    @property
    def time_label(self) -> str:
        if self.avg_time_delta is None:
            return ""
        if self.avg_time_delta == 0:
            return "bez zmian"
        word = "szybciej" if self.avg_time_delta < 0 else "wolniej"
        return f"{word} o {_format_decimal(abs(self.avg_time_delta))} s na fiszkę"


def _raw_accuracy(session: StudySession) -> float:
    questions = session.question_count
    return session.correct_count * 100 / questions if questions else 0.0


def _raw_avg_seconds(session: StudySession) -> float:
    return session.duration_seconds / session.total if session.total else 0.0


def get_previous_session(session: StudySession) -> StudySession | None:
    """Najnowsza wcześniejsza (po started_at) sesja tego samego użytkownika w tym samym zestawie."""
    if session.deck_id is None:
        return None
    return (
        StudySession.objects.filter(user_id=session.user_id, deck_id=session.deck_id, started_at__lt=session.started_at)
        .exclude(pk=session.pk)
        .order_by("-started_at", "-id")
        .first()
    )


def compare_sessions(current: StudySession, previous: StudySession | None) -> SessionComparison:
    if previous is None:
        return SessionComparison(previous=None)
    accuracy_delta = round(_raw_accuracy(current) - _raw_accuracy(previous))
    time_delta = round(_raw_avg_seconds(current) - _raw_avg_seconds(previous), 1)
    return SessionComparison(
        previous=previous,
        accuracy_delta=int(accuracy_delta),
        avg_time_delta=0.0 if time_delta == 0 else time_delta,
    )


def compare_with_previous(session: StudySession) -> SessionComparison:
    return compare_sessions(session, get_previous_session(session))
