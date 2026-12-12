import re

from django import forms

from .models import Card, Deck

MAX_BULK_LINES = 500
BULK_SEPARATOR = re.compile(r"\t|;")


class DeckForm(forms.ModelForm):
    class Meta:
        model = Deck
        fields = ["name", "description", "front_label", "back_label"]
        labels = {
            "name": "Tytuł kolekcji",
            "description": "Opis (opcjonalnie)",
            "front_label": "Przód fiszki",
            "back_label": "Tył fiszki",
        }
        help_texts = {
            "front_label": "Krótka etykieta, np. DE, EN, Pojęcie, Pytanie.",
            "back_label": "Krótka etykieta, np. PL, Definicja, Odpowiedź.",
        }
        widgets = {
            "name": forms.TextInput(attrs={"placeholder": "np. Biologia – komórka", "autocomplete": "off"}),
            "description": forms.Textarea(attrs={"rows": 2}),
            "front_label": forms.TextInput(attrs={"autocomplete": "off"}),
            "back_label": forms.TextInput(attrs={"autocomplete": "off"}),
        }
        error_messages = {
            "name": {"required": "Podaj tytuł kolekcji."},
            "front_label": {"required": "Podaj etykietę przodu."},
            "back_label": {"required": "Podaj etykietę tyłu."},
        }


class CardForm(forms.ModelForm):
    class Meta:
        model = Card
        fields = ["german", "polish"]
        widgets = {
            "german": forms.Textarea(attrs={"rows": 2, "autocomplete": "off", "autocapitalize": "sentences"}),
            "polish": forms.Textarea(attrs={"rows": 2, "autocomplete": "off", "autocapitalize": "sentences"}),
        }
        error_messages = {
            "german": {"required": "Wpisz treść przodu fiszki."},
            "polish": {"required": "Wpisz treść tyłu fiszki."},
        }

    def __init__(self, *args, deck: Deck, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["german"].label = f"Przód ({deck.front_label})"
        self.fields["polish"].label = f"Tył ({deck.back_label})"


class BulkCardsForm(forms.Form):
    lines = forms.CharField(
        label="Wiele fiszek naraz",
        widget=forms.Textarea(attrs={"rows": 6, "autocomplete": "off", "placeholder": "der Hund ; pies\ndie Katze ; kot"}),
        help_text="Jedna fiszka w wierszu: przód ; tył. Można też wkleić dwie kolumny z Excela lub Arkuszy.",
        error_messages={"required": "Wpisz co najmniej jeden wiersz."},
    )

    def clean_lines(self):
        pairs, bad = [], []
        rows = [row.strip() for row in self.cleaned_data["lines"].splitlines() if row.strip()]
        if len(rows) > MAX_BULK_LINES:
            raise forms.ValidationError(f"Za dużo wierszy naraz (maksymalnie {MAX_BULK_LINES}).")
        max_len = Card._meta.get_field("german").max_length
        for number, row in enumerate(rows, start=1):
            parts = BULK_SEPARATOR.split(row, maxsplit=1)
            front, back = (parts[0].strip(), parts[1].strip()) if len(parts) == 2 else ("", "")
            if not front or not back or len(front) > max_len or len(back) > max_len:
                bad.append(str(number))
            else:
                pairs.append((front, back))
        if bad:
            raise forms.ValidationError(
                "Nie rozpoznano wierszy: %s. Każdy wiersz musi mieć postać „przód ; tył”." % ", ".join(bad[:10])
            )
        if not pairs:
            raise forms.ValidationError("Wpisz co najmniej jeden wiersz.")
        return pairs
