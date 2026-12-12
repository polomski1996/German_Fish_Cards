"""Każdy istniejący użytkownik dostaje prywatne kopie gotowych zestawów.

Historia nauki (sesje i odpowiedzi) na gotowych zestawach jest przepinana na kopie
użytkownika, więc statystyki i porównania sesji zostają zachowane.
"""

from django.conf import settings
from django.db import migrations


def forwards(apps, schema_editor):
    Deck = apps.get_model("cards", "Deck")
    Card = apps.get_model("cards", "Card")
    User = apps.get_model(*settings.AUTH_USER_MODEL.split("."))
    StudySession = apps.get_model("study", "StudySession")
    SessionAnswer = apps.get_model("study", "SessionAnswer")

    templates = list(Deck.objects.filter(owner__isnull=True).order_by("id"))
    template_cards = {t.id: list(Card.objects.filter(deck=t).order_by("order", "id")) for t in templates}

    for user in User.objects.order_by("id"):
        already = set(Deck.objects.filter(owner=user, source__isnull=False).values_list("source_id", flat=True))
        for template in templates:
            if template.id in already:
                continue
            copy = Deck.objects.create(
                name=template.name,
                description=template.description,
                front_label=template.front_label,
                back_label=template.back_label,
                owner=user,
                source=template,
            )
            card_map = {}
            for card in template_cards[template.id]:
                card_map[card.id] = Card.objects.create(deck=copy, german=card.german, polish=card.polish, order=card.order).id
            sessions = StudySession.objects.filter(user=user, deck=template)
            for old_id, new_id in card_map.items():
                SessionAnswer.objects.filter(session__in=sessions, card_id=old_id).update(card_id=new_id)
            sessions.update(deck=copy)


class Migration(migrations.Migration):
    dependencies = [
        ("cards", "0005_deck_source"),
        ("study", "0001_initial"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [migrations.RunPython(forwards, migrations.RunPython.noop)]
