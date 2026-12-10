"""Migracja danych: 4 gotowe zestawy (owner=None) po 20 fiszek, poziom A1–A2."""

from django.db import migrations

SYSTEM_DECKS = [
    {
        "name": "Powitania i podstawy",
        "description": "Przywitanie, przedstawianie się i najprostsze zwroty grzecznościowe.",
        "cards": [
            ("Guten Morgen!", "Dzień dobry!"),
            ("Wie geht es dir?", "Jak się masz?"),
            ("Mir geht es gut, danke.", "Dobrze, dziękuję."),
            ("Ich heiße Anna.", "Mam na imię Anna."),
            ("Wie heißen Sie?", "Jak się Pan/Pani nazywa?"),
            ("Freut mich, Sie kennenzulernen.", "Miło mi Pana/Panią poznać."),
            ("Woher kommst du?", "Skąd pochodzisz?"),
            ("Ich komme aus Polen.", "Pochodzę z Polski."),
            ("Ich spreche ein bisschen Deutsch.", "Mówię trochę po niemiecku."),
            ("Können Sie das bitte wiederholen?", "Czy może Pan/Pani to powtórzyć?"),
            ("Ich verstehe das nicht.", "Nie rozumiem tego."),
            ("Sprechen Sie bitte langsamer.", "Proszę mówić wolniej."),
            ("Vielen Dank für Ihre Hilfe!", "Dziękuję bardzo za pomoc!"),
            ("Entschuldigung, das war mein Fehler.", "Przepraszam, to był mój błąd."),
            ("Bis morgen!", "Do jutra!"),
            ("Schönes Wochenende!", "Miłego weekendu!"),
            ("Wie alt bist du?", "Ile masz lat?"),
            ("Ich bin dreißig Jahre alt.", "Mam trzydzieści lat."),
            ("Ich wohne in Warschau.", "Mieszkam w Warszawie."),
            ("Gute Nacht und schlaf gut!", "Dobranoc i śpij dobrze!"),
        ],
    },
    {
        "name": "Zakupy i jedzenie",
        "description": "W sklepie, w kawiarni i w restauracji.",
        "cards": [
            ("Was kostet das?", "Ile to kosztuje?"),
            ("Ich hätte gern ein Brot.", "Poproszę chleb."),
            ("Haben Sie frisches Obst?", "Czy ma Pan/Pani świeże owoce?"),
            ("Kann ich mit Karte bezahlen?", "Czy mogę zapłacić kartą?"),
            ("Die Rechnung, bitte.", "Poproszę rachunek."),
            ("Ich möchte einen Kaffee mit Milch.", "Poproszę kawę z mlekiem."),
            ("Das ist mir zu teuer.", "To dla mnie za drogie."),
            ("Wo finde ich die Milch?", "Gdzie znajdę mleko?"),
            ("Ich brauche eine Tüte.", "Potrzebuję reklamówki."),
            ("Das Essen schmeckt sehr gut.", "Jedzenie bardzo dobrze smakuje."),
            ("Ich esse kein Fleisch.", "Nie jem mięsa."),
            ("Einen Tisch für zwei, bitte.", "Stolik dla dwóch osób, proszę."),
            ("Was empfehlen Sie heute?", "Co Pan/Pani dziś poleca?"),
            ("Ich nehme die Suppe.", "Wezmę zupę."),
            ("Noch ein Wasser, bitte.", "Jeszcze jedną wodę, proszę."),
            ("Der Laden öffnet um neun Uhr.", "Sklep otwiera się o dziewiątej."),
            ("Ich suche eine Jacke in Größe M.", "Szukam kurtki w rozmiarze M."),
            ("Kann ich das anprobieren?", "Czy mogę to przymierzyć?"),
            ("Stimmt so, danke.", "Reszty nie trzeba, dziękuję."),
            ("Wir kaufen heute Gemüse ein.", "Dziś kupujemy warzywa."),
        ],
    },
    {
        "name": "Podróże",
        "description": "Dworzec, lotnisko, hotel i pytanie o drogę.",
        "cards": [
            ("Wo ist der Bahnhof?", "Gdzie jest dworzec?"),
            ("Eine Fahrkarte nach Berlin, bitte.", "Poproszę bilet do Berlina."),
            ("Wann fährt der nächste Zug?", "Kiedy odjeżdża następny pociąg?"),
            ("Der Zug hat Verspätung.", "Pociąg ma opóźnienie."),
            ("Von welchem Gleis fährt der Zug ab?", "Z którego peronu odjeżdża pociąg?"),
            ("Ich habe ein Zimmer reserviert.", "Mam zarezerwowany pokój."),
            ("Ist das Frühstück inklusive?", "Czy śniadanie jest wliczone w cenę?"),
            ("Wie komme ich zum Flughafen?", "Jak dojadę na lotnisko?"),
            ("Gehen Sie geradeaus und dann links.", "Proszę iść prosto, a potem w lewo."),
            ("Ist es weit von hier?", "Czy to daleko stąd?"),
            ("Wo kann ich ein Taxi nehmen?", "Gdzie mogę złapać taksówkę?"),
            ("Mein Koffer ist noch nicht da.", "Mojej walizki jeszcze nie ma."),
            ("Haben Sie einen Stadtplan?", "Czy ma Pan/Pani plan miasta?"),
            ("Wir bleiben drei Nächte.", "Zostajemy na trzy noce."),
            ("Um wie viel Uhr ist der Check-out?", "O której jest wymeldowanie?"),
            ("Hier ist mein Reisepass.", "Oto mój paszport."),
            ("Wo ist die nächste Bushaltestelle?", "Gdzie jest najbliższy przystanek autobusowy?"),
            ("Muss ich umsteigen?", "Czy muszę się przesiadać?"),
            ("Der Flug ist leider ausgefallen.", "Lot niestety został odwołany."),
            ("Gute Reise!", "Udanej podróży!"),
        ],
    },
    {
        "name": "Praca i codzienność",
        "description": "Rutyna dnia, biuro i czas wolny.",
        "cards": [
            ("Ich stehe um sieben Uhr auf.", "Wstaję o siódmej."),
            ("Was machst du beruflich?", "Czym zajmujesz się zawodowo?"),
            ("Ich arbeite im Büro.", "Pracuję w biurze."),
            ("Ich fahre mit dem Bus zur Arbeit.", "Jeżdżę do pracy autobusem."),
            ("Heute habe ich viel zu tun.", "Dziś mam dużo do zrobienia."),
            ("Das Meeting beginnt um zehn Uhr.", "Spotkanie zaczyna się o dziesiątej."),
            ("Kannst du mir bitte helfen?", "Możesz mi pomóc?"),
            ("Ich mache jetzt Mittagspause.", "Robię teraz przerwę obiadową."),
            ("Mein Chef ist heute nicht da.", "Mojego szefa dziś nie ma."),
            ("Ich schicke dir die E-Mail später.", "Wyślę ci tego e-maila później."),
            ("Am Wochenende habe ich frei.", "W weekend mam wolne."),
            ("Ich koche heute Abend Nudeln.", "Dziś wieczorem gotuję makaron."),
            ("Wir gehen morgen einkaufen.", "Jutro idziemy na zakupy."),
            ("Ich habe heute Kopfschmerzen.", "Boli mnie dziś głowa."),
            ("Ich räume am Samstag die Wohnung auf.", "W sobotę sprzątam mieszkanie."),
            ("Wann hast du Feierabend?", "O której kończysz pracę?"),
            ("Ich lerne jeden Tag Deutsch.", "Codziennie uczę się niemieckiego."),
            ("Der Termin passt mir gut.", "Ten termin mi pasuje."),
            ("Ich gehe früh ins Bett.", "Wcześnie chodzę spać."),
            ("Ich arbeite heute von zu Hause.", "Dziś pracuję z domu."),
        ],
    },
]


def seed_decks(apps, schema_editor):
    Deck = apps.get_model("cards", "Deck")
    Card = apps.get_model("cards", "Card")
    for spec in SYSTEM_DECKS:
        deck, _ = Deck.objects.get_or_create(
            name=spec["name"], owner=None, defaults={"description": spec["description"]}
        )
        if deck.cards.exists():
            continue
        Card.objects.bulk_create(
            Card(deck=deck, german=de, polish=pl, order=i) for i, (de, pl) in enumerate(spec["cards"], start=1)
        )


def remove_decks(apps, schema_editor):
    Deck = apps.get_model("cards", "Deck")
    Deck.objects.filter(owner__isnull=True, name__in=[d["name"] for d in SYSTEM_DECKS]).delete()


class Migration(migrations.Migration):
    dependencies = [
        ("cards", "0001_initial"),
    ]

    operations = [
        migrations.RunPython(seed_decks, remove_decks),
    ]
