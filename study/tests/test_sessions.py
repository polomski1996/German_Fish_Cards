import json
from datetime import timedelta

from django.contrib.auth import get_user_model
from django.test import Client, TestCase
from django.urls import reverse
from django.utils import timezone

from cards.models import Card, Deck
from study.models import SessionAnswer, StudySession
from study.services import compare_sessions, compare_with_previous

User = get_user_model()


def make_session(user, deck, *, started_at, duration, correct, wrong, deck_card_count=None):
    return StudySession.objects.create(
        deck_card_count=deck_card_count,
        user=user,
        deck=deck,
        started_at=started_at,
        ended_at=started_at + timedelta(seconds=duration),
        duration_seconds=duration,
        correct_count=correct,
        wrong_count=wrong,
        start_direction="de_pl",
    )


class CreateSessionApiTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="ala@example.com", email="ala@example.com", password="x-Haslo-123")
        self.other = User.objects.create_user(username="ola@example.com", email="ola@example.com", password="x-Haslo-123")
        self.deck = Deck.objects.filter(owner=self.user).order_by("id").first()
        self.cards = list(self.deck.cards.all()[:4])
        self.other_deck = Deck.objects.filter(owner=self.user).order_by("id").last()
        self.client.force_login(self.user)
        self.url = reverse("study:api_create_session")

    def payload(self, **overrides):
        start = timezone.now() - timedelta(minutes=2)
        data = {
            "deck_id": self.deck.id,
            "started_at": start.isoformat(),
            "ended_at": (start + timedelta(seconds=100)).isoformat(),
            "start_direction": "de_pl",
            "answers": [
                {"card_id": self.cards[0].id, "was_correct": True, "direction": "de_pl"},
                {"card_id": self.cards[1].id, "was_correct": True, "direction": "de_pl"},
                {"card_id": self.cards[2].id, "was_correct": False, "direction": "pl_de"},
                {"card_id": self.cards[3].id, "was_correct": True, "direction": "pl_de"},
            ],
        }
        data.update(overrides)
        return data

    def post(self, data, client=None):
        return (client or self.client).post(self.url, json.dumps(data), content_type="application/json")

    def test_valid_session_saved_with_server_side_counts(self):
        response = self.post(self.payload(correct_count=999, duration_seconds=1))
        self.assertEqual(response.status_code, 201, response.content)
        session = StudySession.objects.get()
        self.assertEqual(response.json(), {
            "session_id": session.id,
            "redirect_url": reverse("study:summary", args=[session.id]),
        })
        self.assertEqual(session.user, self.user)
        self.assertEqual(session.duration_seconds, 100)
        self.assertEqual(session.correct_count, 3)
        self.assertEqual(session.wrong_count, 1)
        self.assertEqual(session.total, 4)
        self.assertEqual(session.deck_card_count, self.deck.cards.count())
        self.assertEqual(session.question_count, self.deck.cards.count())
        self.assertEqual(session.accuracy, round(3 * 100 / self.deck.cards.count(), 1))
        self.assertEqual(session.avg_seconds_per_card, 25.0)
        self.assertEqual(SessionAnswer.objects.filter(session=session).count(), 4)
        self.assertEqual(SessionAnswer.objects.filter(direction="pl_de").count(), 2)

    def test_rejects_cards_from_other_deck(self):
        foreign = self.other_deck.cards.first()
        data = self.payload()
        data["answers"].append({"card_id": foreign.id, "was_correct": True, "direction": "de_pl"})
        response = self.post(data)
        self.assertEqual(response.status_code, 400)
        self.assertFalse(StudySession.objects.exists())
        self.assertFalse(SessionAnswer.objects.exists())

    def test_rejects_end_before_start(self):
        now = timezone.now()
        response = self.post(self.payload(started_at=now.isoformat(), ended_at=(now - timedelta(seconds=5)).isoformat()))
        self.assertEqual(response.status_code, 400)
        self.assertFalse(StudySession.objects.exists())

    def test_rejects_invalid_date_format(self):
        response = self.post(self.payload(started_at="wczoraj"))
        self.assertEqual(response.status_code, 400)

    def test_rejects_too_long_session(self):
        end = timezone.now()
        response = self.post(self.payload(started_at=(end - timedelta(hours=7)).isoformat(), ended_at=end.isoformat()))
        self.assertEqual(response.status_code, 400)

    def test_rejects_future_end(self):
        start = timezone.now() + timedelta(hours=1)
        response = self.post(self.payload(started_at=start.isoformat(), ended_at=(start + timedelta(seconds=5)).isoformat()))
        self.assertEqual(response.status_code, 400)

    def test_rejects_empty_and_too_many_answers(self):
        self.assertEqual(self.post(self.payload(answers=[])).status_code, 400)
        many = [{"card_id": self.cards[0].id, "was_correct": True, "direction": "de_pl"}] * 501
        self.assertEqual(self.post(self.payload(answers=many)).status_code, 400)

    def test_rejects_bad_direction_and_types(self):
        self.assertEqual(self.post(self.payload(start_direction="xx")).status_code, 400)
        bad = self.payload()
        bad["answers"][0]["was_correct"] = "tak"
        self.assertEqual(self.post(bad).status_code, 400)

    def test_rejects_unavailable_deck(self):
        foreign_deck = Deck.objects.create(name="Cudzy", owner=self.other)
        card = Card.objects.create(deck=foreign_deck, german="Hallo!", polish="Cześć!")
        data = self.payload(deck_id=foreign_deck.id, answers=[{"card_id": card.id, "was_correct": True, "direction": "de_pl"}])
        self.assertEqual(self.post(data).status_code, 404)

    def test_rejects_invalid_json(self):
        response = self.client.post(self.url, "{nie-json", content_type="application/json")
        self.assertEqual(response.status_code, 400)

    def test_requires_login(self):
        anon = Client()
        self.assertEqual(self.post(self.payload(), client=anon).status_code, 401)

    def test_requires_csrf(self):
        csrf_client = Client(enforce_csrf_checks=True)
        csrf_client.force_login(self.user)
        response = self.post(self.payload(), client=csrf_client)
        self.assertEqual(response.status_code, 403)
        self.assertFalse(StudySession.objects.exists())

    def test_accepts_with_csrf_header(self):
        csrf_client = Client(enforce_csrf_checks=True)
        csrf_client.force_login(self.user)
        page = csrf_client.get(reverse("study:study", args=[self.deck.id]))
        self.assertEqual(page.status_code, 200)
        token = csrf_client.cookies["csrftoken"].value
        response = csrf_client.post(
            self.url, json.dumps(self.payload()), content_type="application/json", HTTP_X_CSRFTOKEN=token
        )
        self.assertEqual(response.status_code, 201)

    def test_get_not_allowed(self):
        self.assertEqual(self.client.get(self.url).status_code, 405)


class ComparisonTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="ala@example.com", email="ala@example.com", password="x-Haslo-123")
        self.other = User.objects.create_user(username="ola@example.com", email="ola@example.com", password="x-Haslo-123")
        decks = list(Deck.objects.filter(owner__isnull=True).order_by("id"))
        self.deck, self.deck2 = decks[0], decks[1]
        self.t0 = timezone.now() - timedelta(days=3)

    def test_first_session(self):
        session = make_session(self.user, self.deck, started_at=self.t0, duration=100, correct=5, wrong=5)
        # sesje innego użytkownika i innego zestawu nie są brane pod uwagę
        make_session(self.other, self.deck, started_at=self.t0 - timedelta(days=1), duration=100, correct=1, wrong=9)
        make_session(self.user, self.deck2, started_at=self.t0 - timedelta(days=1), duration=100, correct=1, wrong=9)
        comparison = compare_with_previous(session)
        self.assertTrue(comparison.is_first)
        self.assertIsNone(comparison.previous)

    def test_improvement(self):
        prev = make_session(self.user, self.deck, started_at=self.t0, duration=200, correct=12, wrong=8)  # 60%, 10 s
        curr = make_session(self.user, self.deck, started_at=self.t0 + timedelta(days=1), duration=160, correct=18, wrong=2)  # 90%, 8 s
        comparison = compare_with_previous(curr)
        self.assertEqual(comparison.previous, prev)
        self.assertEqual(comparison.accuracy_delta, 30)
        self.assertEqual(comparison.accuracy_label, "+30 p.p.")
        self.assertEqual(comparison.accuracy_trend, "up")
        self.assertEqual(comparison.avg_time_delta, -2.0)
        self.assertEqual(comparison.time_trend, "faster")
        self.assertEqual(comparison.time_label, "szybciej o 2,0 s na fiszkę")

    def test_regression(self):
        make_session(self.user, self.deck, started_at=self.t0, duration=100, correct=20, wrong=0)  # 100%, 5 s
        curr = make_session(self.user, self.deck, started_at=self.t0 + timedelta(hours=1), duration=150, correct=19, wrong=1)  # 95%, 7.5 s
        comparison = compare_with_previous(curr)
        self.assertEqual(comparison.accuracy_delta, -5)
        self.assertEqual(comparison.accuracy_label, "−5 p.p.")
        self.assertEqual(comparison.accuracy_trend, "down")
        self.assertEqual(comparison.time_trend, "slower")
        self.assertEqual(comparison.time_label, "wolniej o 2,5 s na fiszkę")

    def test_no_change(self):
        make_session(self.user, self.deck, started_at=self.t0, duration=100, correct=8, wrong=2)
        curr = make_session(self.user, self.deck, started_at=self.t0 + timedelta(hours=1), duration=100, correct=8, wrong=2)
        comparison = compare_with_previous(curr)
        self.assertEqual(comparison.accuracy_label, "bez zmian")
        self.assertEqual(comparison.accuracy_trend, "same")
        self.assertEqual(comparison.time_label, "bez zmian")
        self.assertEqual(comparison.time_trend, "same")

    def test_uses_latest_earlier_session(self):
        make_session(self.user, self.deck, started_at=self.t0, duration=100, correct=1, wrong=9)
        latest_earlier = make_session(self.user, self.deck, started_at=self.t0 + timedelta(hours=1), duration=100, correct=5, wrong=5)
        curr = make_session(self.user, self.deck, started_at=self.t0 + timedelta(hours=2), duration=100, correct=7, wrong=3)
        make_session(self.user, self.deck, started_at=self.t0 + timedelta(hours=3), duration=100, correct=10, wrong=0)
        comparison = compare_with_previous(curr)
        self.assertEqual(comparison.previous, latest_earlier)
        self.assertEqual(comparison.accuracy_label, "+20 p.p.")

    def test_compare_sessions_without_previous(self):
        curr = make_session(self.user, self.deck, started_at=self.t0, duration=10, correct=1, wrong=0)
        self.assertTrue(compare_sessions(curr, None).is_first)

    def test_accuracy_counts_unanswered_cards_as_wrong(self):
        s = StudySession(correct_count=12, wrong_count=3, deck_card_count=20, duration_seconds=60)
        self.assertEqual(s.question_count, 20)
        self.assertEqual(s.unanswered_count, 5)
        self.assertEqual(s.missed_count, 8)
        self.assertEqual(s.accuracy, 60.0)
        self.assertEqual(s.avg_seconds_per_card, 4.0)  # czas liczony na udzieloną odpowiedź

    def test_accuracy_without_deck_size_falls_back_to_answers(self):
        s = StudySession(correct_count=3, wrong_count=1, deck_card_count=None)
        self.assertEqual(s.accuracy, 75.0)

    def test_comparison_uses_all_questions(self):
        make_session(self.user, self.deck, started_at=self.t0, duration=100, correct=10, wrong=0, deck_card_count=20)  # 50%
        curr = make_session(self.user, self.deck, started_at=self.t0 + timedelta(hours=1), duration=100, correct=14, wrong=6, deck_card_count=20)  # 70%
        self.assertEqual(compare_with_previous(curr).accuracy_label, "+20 p.p.")

    def test_empty_session_properties(self):
        s = StudySession(correct_count=0, wrong_count=0, duration_seconds=30)
        self.assertEqual(s.total, 0)
        self.assertEqual(s.accuracy, 0)
        self.assertEqual(s.avg_seconds_per_card, 0)


class SummaryAndHistoryViewTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="ala@example.com", email="ala@example.com", password="x-Haslo-123")
        self.other = User.objects.create_user(username="ola@example.com", email="ola@example.com", password="x-Haslo-123")
        self.deck = Deck.objects.filter(owner=self.user).order_by("id").first()
        self.t0 = timezone.now() - timedelta(days=1)

    def test_summary_own_session(self):
        session = make_session(self.user, self.deck, started_at=self.t0, duration=120, correct=1, wrong=1)
        wrong_card, right_card = self.deck.cards.all()[:2]
        SessionAnswer.objects.create(session=session, card=wrong_card, was_correct=False, direction="de_pl")
        SessionAnswer.objects.create(session=session, card=right_card, was_correct=True, direction="de_pl")
        self.client.force_login(self.user)
        response = self.client.get(reverse("study:summary", args=[session.id]))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "To Twoja pierwsza sesja w tym zestawie")
        self.assertContains(response, "50%")
        self.assertContains(response, wrong_card.german)
        self.assertNotContains(response, right_card.german)
        self.assertContains(response, "Jeszcze raz")
        self.assertContains(response, "Wróć do zestawów")

    def test_summary_of_other_user_is_404(self):
        session = make_session(self.other, self.deck, started_at=self.t0, duration=120, correct=1, wrong=1)
        self.client.force_login(self.user)
        self.assertEqual(self.client.get(reverse("study:summary", args=[session.id])).status_code, 404)

    def test_history_shows_only_own_last_50(self):
        for i in range(55):
            make_session(self.user, self.deck, started_at=self.t0 - timedelta(minutes=i), duration=60, correct=1, wrong=0)
        foreign = make_session(self.other, self.deck, started_at=self.t0, duration=60, correct=1, wrong=0)
        self.client.force_login(self.user)
        response = self.client.get(reverse("study:history"))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.context["sessions"]), 50)
        self.assertNotIn(foreign, response.context["sessions"])

    def test_home_shows_last_result(self):
        make_session(self.user, self.deck, started_at=self.t0, duration=240, correct=8, wrong=2)
        self.client.force_login(self.user)
        response = self.client.get(reverse("cards:home"))
        self.assertContains(response, "Ostatnio: 80% · 4 min")

    def test_home_counts_unanswered_cards(self):
        make_session(self.user, self.deck, started_at=self.t0, duration=240, correct=8, wrong=2, deck_card_count=20)
        self.client.force_login(self.user)
        response = self.client.get(reverse("cards:home"))
        self.assertContains(response, "Ostatnio: 40% · 4 min")
        self.assertContains(response, "--pct: 40")

    def test_summary_counts_skipped_cards_as_missed(self):
        cards = list(self.deck.cards.order_by("order", "id"))
        session = make_session(self.user, self.deck, started_at=timezone.now(), duration=120, correct=1, wrong=1, deck_card_count=len(cards))
        SessionAnswer.objects.create(session=session, card=cards[0], was_correct=True, direction="de_pl")
        SessionAnswer.objects.create(session=session, card=cards[1], was_correct=False, direction="de_pl")
        self.client.force_login(self.user)
        response = self.client.get(reverse("study:summary", args=[session.id]))
        self.assertEqual(response.context["session"].missed_count, len(cards) - 1)
        self.assertContains(response, f'<dd class="text-bad">{len(cards) - 1}</dd>', html=False)
        review = list(response.context["wrong_cards"])
        self.assertNotIn(cards[0], review)
        self.assertEqual(set(review), set(cards[1:]))
        history = self.client.get(reverse("study:history"))
        self.assertContains(history, 'title="Nietrafione"><svg class="icon icon--cross"')
        self.assertContains(history, f"</svg> {len(cards) - 1}</span>")

    def test_study_page_for_foreign_deck_is_404(self):
        foreign_deck = Deck.objects.create(name="Cudzy", owner=self.other)
        self.client.force_login(self.user)
        self.assertEqual(self.client.get(reverse("study:study", args=[foreign_deck.id])).status_code, 404)
        self.assertEqual(self.client.get(reverse("study:study", args=[self.deck.id])).status_code, 200)
