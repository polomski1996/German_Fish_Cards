import unicodedata
from urllib.parse import urlencode

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.db.models import Count, Max, OuterRef, Subquery
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.http import require_GET, require_http_methods, require_POST

from config.decorators import api_login_required
from study.models import StudySession

from .forms import BulkCardsForm, CardForm, DeckForm
from .models import Card, Deck
from .services import copy_starter_decks


@login_required
@require_GET
def home(request):
    latest_session = (
        StudySession.objects.filter(user=request.user, deck=OuterRef("pk")).order_by("-started_at", "-id").values("id")[:1]
    )
    decks = list(
        Deck.objects.available_for(request.user)
        .annotate(num_cards=Count("cards"), last_session_id=Subquery(latest_session))
        .order_by("id")
    )
    sessions = StudySession.objects.in_bulk([d.last_session_id for d in decks if d.last_session_id])
    for deck in decks:
        deck.last_session = sessions.get(deck.last_session_id)
    copied = {d.source_id for d in decks if d.source_id}
    missing_starters = Deck.objects.templates().exclude(pk__in=copied).count()
    return render(request, "cards/home.html", {"decks": decks, "missing_starters": missing_starters})


@login_required
@require_POST
def starter_decks_restore(request):
    copies = copy_starter_decks(request.user)
    if copies:
        messages.success(request, f"Przywrócono gotowe zestawy: {len(copies)}.")
    return redirect("cards:home")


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


# ---------- Własne zestawy użytkownika ----------


def _own_deck(request, deck_id) -> Deck:
    """Zestaw zalogowanego użytkownika; szablony i cudze zestawy dają 404."""
    return get_object_or_404(Deck, pk=deck_id, owner=request.user)


def _own_card(request, card_id) -> Card:
    return get_object_or_404(Card.objects.select_related("deck"), pk=card_id, deck__owner=request.user)


def normalize_search(text: str) -> str:
    """Tekst do wyszukiwania: bez wielkości liter i znaków diakrytycznych (ä→a, ł→l, ß→ss)."""
    text = unicodedata.normalize("NFD", text.casefold().replace("ł", "l"))
    return "".join(ch for ch in text if not unicodedata.combining(ch)).strip()


def _search_query(request) -> str:
    return (request.POST.get("q") or request.GET.get("q") or "").strip()[:100]


def _deck_url(deck_id, q="", anchor="") -> str:
    url = reverse("cards:deck_edit", args=[deck_id])
    if q:
        url += "?" + urlencode({"q": q})
    return url + (f"#{anchor}" if anchor else "")


def _next_order(deck: Deck) -> int:
    current = deck.cards.aggregate(m=Max("order"))["m"]
    return 0 if current is None else current + 1


def _render_deck_edit(request, deck, *, deck_form=None, card_form=None, bulk_form=None, status=200):
    just_added = request.GET.get("dodano") == "1"
    if card_form is None:
        card_form = CardForm(deck=deck, prefix="card")
        if just_added:
            card_form.fields["german"].widget.attrs["autofocus"] = True
    q = request.GET.get("q", "").strip()[:100]
    needle = normalize_search(q)
    cards = list(deck.cards.order_by("order", "id"))
    for card in cards:
        card.matches = not needle or needle in normalize_search(f"{card.german} {card.polish}")
    context = {
        "deck": deck,
        "q": q,
        "match_count": sum(card.matches for card in cards),
        "deck_form": deck_form or DeckForm(instance=deck, prefix="deck"),
        "card_form": card_form,
        "bulk_form": bulk_form or BulkCardsForm(prefix="bulk"),
        "cards": cards,
        "just_added": just_added,
        "open_settings": deck_form is not None and deck_form.errors,
    }
    return render(request, "cards/deck_edit.html", context, status=status)


@login_required
@require_http_methods(["GET", "POST"])
def deck_create(request):
    form = DeckForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        deck = form.save(commit=False)
        deck.owner = request.user
        deck.save()
        messages.success(request, f"Utworzono zestaw „{deck.name}”. Dodaj pierwsze fiszki.")
        return redirect("cards:deck_edit", deck_id=deck.id)
    return render(request, "cards/deck_form.html", {"form": form}, status=400 if form.errors else 200)


@login_required
@require_http_methods(["GET", "POST"])
def deck_edit(request, deck_id):
    deck = _own_deck(request, deck_id)
    if request.method == "POST":
        form = DeckForm(request.POST, instance=deck, prefix="deck")
        if form.is_valid():
            form.save()
            messages.success(request, "Zapisano ustawienia zestawu.")
            return redirect("cards:deck_edit", deck_id=deck.id)
        deck.refresh_from_db()
        return _render_deck_edit(request, deck, deck_form=form, status=400)
    return _render_deck_edit(request, deck)


@login_required
@require_http_methods(["GET", "POST"])
def deck_delete(request, deck_id):
    deck = _own_deck(request, deck_id)
    if request.method == "POST":
        name = deck.name
        deck.delete()
        messages.success(request, f"Usunięto zestaw „{name}”.")
        return redirect("cards:home")
    return render(request, "cards/deck_confirm_delete.html", {"deck": deck, "card_count": deck.cards.count()})


@login_required
@require_POST
def card_add(request, deck_id):
    deck = _own_deck(request, deck_id)
    form = CardForm(request.POST, deck=deck, prefix="card")
    if not form.is_valid():
        return _render_deck_edit(request, deck, card_form=form, status=400)
    card = form.save(commit=False)
    card.deck = deck
    card.order = _next_order(deck)
    card.save()
    return redirect(reverse("cards:deck_edit", args=[deck.id]) + "?dodano=1#nowa-fiszka")


@login_required
@require_POST
def cards_bulk_add(request, deck_id):
    deck = _own_deck(request, deck_id)
    form = BulkCardsForm(request.POST, prefix="bulk")
    if not form.is_valid():
        return _render_deck_edit(request, deck, bulk_form=form, status=400)
    pairs = form.cleaned_data["lines"]
    with transaction.atomic():
        start = _next_order(deck)
        Card.objects.bulk_create(
            Card(deck=deck, german=front, polish=back, order=start + i) for i, (front, back) in enumerate(pairs)
        )
    messages.success(request, f"Dodano fiszki: {len(pairs)}.")
    return redirect(reverse("cards:deck_edit", args=[deck.id]) + "#lista-fiszek")


@login_required
@require_http_methods(["GET", "POST"])
def card_edit(request, card_id):
    card = _own_card(request, card_id)
    q = _search_query(request)
    form = CardForm(request.POST or None, instance=card, deck=card.deck)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Zapisano fiszkę.")
        return redirect(_deck_url(card.deck_id, q, f"fiszka-{card.id}"))
    return render(
        request,
        "cards/card_form.html",
        {"form": form, "card": card, "deck": card.deck, "q": q, "back_url": _deck_url(card.deck_id, q, f"fiszka-{card.id}")},
        status=400 if form.errors else 200,
    )


@login_required
@require_POST
def card_delete(request, card_id):
    card = _own_card(request, card_id)
    deck_id = card.deck_id
    card.delete()
    messages.success(request, "Usunięto fiszkę.")
    return redirect(_deck_url(deck_id, _search_query(request), "lista-fiszek"))
