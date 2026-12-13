from django.db import migrations, models
from django.db.models import Count


def backfill_deck_card_count(apps, schema_editor):
    """Dla starych sesji nie znamy rozmiaru zestawu z chwili sesji: bierzemy obecny (nie mniej niż odpowiedzi)."""
    StudySession = apps.get_model("study", "StudySession")
    Deck = apps.get_model("cards", "Deck")
    counts = dict(Deck.objects.annotate(n=Count("cards")).values_list("id", "n"))
    for session in StudySession.objects.filter(deck_card_count__isnull=True, deck__isnull=False).iterator():
        answered = session.correct_count + session.wrong_count
        session.deck_card_count = max(counts.get(session.deck_id, 0), answered)
        session.save(update_fields=["deck_card_count"])


class Migration(migrations.Migration):

    dependencies = [
        ("cards", "0006_copy_starter_decks_to_users"),
        ("study", "0001_initial"),
    ]

    operations = [
        migrations.AddField(
            model_name="studysession",
            name="deck_card_count",
            field=models.PositiveIntegerField(
                blank=True,
                help_text="Liczba fiszek w zestawie w chwili zapisu sesji (pominięte liczą się jako nieznane).",
                null=True,
                verbose_name="fiszek w zestawie",
            ),
        ),
        migrations.RunPython(backfill_deck_card_count, migrations.RunPython.noop),
    ]
