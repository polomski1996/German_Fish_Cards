import json

from django.contrib.auth.decorators import login_required
from django.db.models import Q
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, render
from django.urls import reverse
from django.views.decorators.csrf import ensure_csrf_cookie
from django.views.decorators.http import require_GET, require_POST

from cards.models import Card, Deck
from config.decorators import api_login_required

from .models import StudySession
from .services import SessionValidationError, compare_with_previous, create_study_session

MAX_BODY_BYTES = 200_000
HISTORY_LIMIT = 50


@login_required
@require_GET
@ensure_csrf_cookie
def study_page(request, deck_id):
    deck = get_object_or_404(Deck.objects.available_for(request.user), pk=deck_id)
    return render(request, "study/session.html", {"deck": deck})


@api_login_required
@require_POST
def create_session_api(request):
    if len(request.body) > MAX_BODY_BYTES:
        return JsonResponse({"error": "Za dużo danych."}, status=413)
    try:
        payload = json.loads(request.body.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        return JsonResponse({"error": "Nieprawidłowy JSON."}, status=400)
    try:
        session = create_study_session(request.user, payload)
    except SessionValidationError as exc:
        return JsonResponse({"error": exc.message}, status=exc.status)
    return JsonResponse(
        {"session_id": session.id, "redirect_url": reverse("study:summary", args=[session.id])},
        status=201,
    )


@login_required
@require_GET
def summary(request, session_id):
    session = get_object_or_404(StudySession.objects.select_related("deck"), pk=session_id, user=request.user)
    wrong_card_ids = list(
        session.answers.filter(was_correct=False, card__isnull=False).values_list("card_id", flat=True)
    )
    missed = Q(id__in=set(wrong_card_ids))
    if session.deck_id and session.unanswered_count:
        # pominięte fiszki (bez odpowiedzi) też trafiają do powtórki
        missed |= Q(deck_id=session.deck_id, created_at__lte=session.ended_at) & ~Q(answers__session=session)
    wrong_cards = Card.objects.filter(missed).distinct().order_by("order", "id")
    return render(
        request,
        "study/summary.html",
        {"session": session, "comparison": compare_with_previous(session), "wrong_cards": wrong_cards},
    )


@login_required
@require_GET
def history(request):
    sessions = StudySession.objects.filter(user=request.user).select_related("deck")[:HISTORY_LIMIT]
    return render(request, "study/history.html", {"sessions": sessions})
