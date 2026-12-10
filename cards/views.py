from django.contrib.auth.decorators import login_required
from django.db.models import Count, F, OuterRef, Subquery
from django.http import JsonResponse
from django.shortcuts import render
from django.views.decorators.http import require_GET

from config.decorators import api_login_required
from study.models import StudySession

from .models import Deck


@login_required
@require_GET
def home(request):
    latest_session = (
        StudySession.objects.filter(user=request.user, deck=OuterRef("pk")).order_by("-started_at", "-id").values("id")[:1]
    )
    decks = list(
        Deck.objects.available_for(request.user)
        .annotate(num_cards=Count("cards"), last_session_id=Subquery(latest_session))
        .order_by(F("owner").asc(nulls_first=True), "id")
    )
    sessions = StudySession.objects.in_bulk([d.last_session_id for d in decks if d.last_session_id])
    for deck in decks:
        deck.last_session = sessions.get(deck.last_session_id)
    return render(request, "cards/home.html", {"decks": decks})


@api_login_required
@require_GET
def deck_cards_api(request, deck_id):
    deck = Deck.objects.available_for(request.user).filter(pk=deck_id).first()
    if deck is None:
        return JsonResponse({"error": "Nie znaleziono zestawu."}, status=404)
    cards = list(deck.cards.order_by("order", "id").values("id", "german", "polish"))
    response = JsonResponse({"deck": {"id": deck.id, "name": deck.name}, "cards": cards})
    response["Cache-Control"] = "no-store"
    return response
