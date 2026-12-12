"""Kopiowanie gotowych zestawów na konto użytkownika."""

from django.db import transaction

from .models import Card, Deck


def copy_starter_decks(user) -> dict[int, Deck]:
    """Tworzy prywatne kopie gotowych zestawów (z fiszkami) dla użytkownika.

    Pomija szablony, z których użytkownik ma już kopię. Zwraca {id szablonu: kopia}.
    """
    already = set(Deck.objects.filter(owner=user, source__isnull=False).values_list("source_id", flat=True))
    copies = {}
    with transaction.atomic():
        for template in Deck.objects.templates().exclude(pk__in=already).order_by("id").prefetch_related("cards"):
            copy = Deck.objects.create(
                name=template.name,
                description=template.description,
                front_label=template.front_label,
                back_label=template.back_label,
                owner=user,
                source=template,
            )
            Card.objects.bulk_create(
                Card(deck=copy, german=c.german, polish=c.polish, order=c.order) for c in template.cards.all()
            )
            copies[template.id] = copy
    return copies
