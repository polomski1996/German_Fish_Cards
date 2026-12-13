# WhiteRabbit

Aplikacja webowa (PWA) do nauki z fiszek – dowolnego języka lub przedmiotu. Można korzystać z gotowych
zestawów albo tworzyć własne. Działa w przeglądarce, a na iPhonie
i iPadzie można ją dodać do ekranu początkowego – otwiera się wtedy na pełnym ekranie z własną ikoną.

**Stos:** Python 3.12+, Django 5, SQLite (lokalnie) / PostgreSQL (produkcja), szablony Django,
czysty CSS i JavaScript (bez frameworków i kroku budowania), whitenoise.

## Funkcje (MVP)

- Rejestracja i logowanie e-mailem, reset hasła, sesja logowania ważna 30 dni.
- 4 gotowe zestawy po 20 fiszek (poziom A1–A2).
- Sesja nauki: losowa kolejność, odwracanie karty animacją 3D, „Wiem” / „Nie wiem”,
  przełącznik kierunku DE → PL / PL → DE, timer, postęp, skróty klawiszowe
  (spacja – odwróć, ← – nie wiem, → – wiem).
- Stan sesji zapisywany na urządzeniu – po zamknięciu aplikacji można kontynuować.
- Podsumowanie z porównaniem do poprzedniej sesji i listą fiszek do powtórki.
- Historia 50 ostatnich sesji.
- Tryb ciemny (wg ustawień systemu), obsługa notcha i paska home (safe-area).

## Struktura projektu

```
config/      ustawienia, główne URL-e, widoki PWA (manifest, service worker, offline)
accounts/    rejestracja, logowanie, reset hasła, backend logowania e-mailem
cards/       modele Deck i Card, ekran główny, API fiszek, migracja z gotowymi zestawami
study/       modele StudySession i SessionAnswer, ekran sesji, API zapisu, podsumowanie, historia
             study/services.py – walidacja zapisu i logika porównania sesji
templates/   szablony HTML (+ templates/pwa/sw.js – szablon service workera)
static/      css/app.css, js/session.js, icons/
scripts/     generate_icons.py – generowanie ikon PNG z SVG
```

## Uruchomienie lokalne

```bash
python3 -m venv .venv
```

```bash
source .venv/bin/activate
```

```bash
pip install -r requirements.txt
```

```bash
cp .env.example .env
```

```bash
python manage.py migrate
```

```bash
python manage.py createsuperuser
```

```bash
python manage.py runserver
```

Aplikacja: <http://localhost:8000>, panel admina: <http://localhost:8000/admin/>.

> `createsuperuser` pyta o nazwę użytkownika – wpisz tam **adres e-mail** (w tej aplikacji e-mail jest loginem).

Domyślny `.env` ma `DEBUG=True`, bazę SQLite i e-maile wypisywane w konsoli (link do resetu hasła
zobaczysz w terminalu z `runserver`).

### Testy

```bash
python manage.py test
```

## Otwieranie na iPhonie / iPadzie w tej samej sieci Wi-Fi

1. Sprawdź adres IP komputera w sieci lokalnej (Linux: `hostname -I`, macOS: `ipconfig getifaddr en0`).
2. Dopisz go w `.env`, np. `ALLOWED_HOSTS=localhost,127.0.0.1,192.168.1.23`.
3. Uruchom serwer na wszystkich interfejsach:

   ```bash
   python manage.py runserver 0.0.0.0:8000
   ```

4. Na iPhonie otwórz w Safari `http://192.168.1.23:8000`.

**Uwaga:** przez zwykłe `http://` po IP aplikacja działa, ale **service worker (pełne PWA, strona offline)
wymaga HTTPS** (wyjątkiem jest tylko `localhost` na tym samym komputerze). Żeby przetestować pełne PWA na
telefonie, użyj tunelu HTTPS, np.:

```bash
cloudflared tunnel --url http://localhost:8000
```

albo `ngrok http 8000`. Następnie dopisz domenę tunelu do `.env`:

```
ALLOWED_HOSTS=localhost,127.0.0.1,.trycloudflare.com
CSRF_TRUSTED_ORIGINS=https://twoja-nazwa.trycloudflare.com
```

## Dodanie do ekranu początkowego (iOS / iPadOS)

1. Otwórz aplikację w **Safari** i zaloguj się.
2. Stuknij przycisk **Udostępnij** (kwadrat ze strzałką).
3. Wybierz **Do ekranu początkowego** → **Dodaj**.
4. Uruchamiaj aplikację ikoną „WhiteRabbit” – otworzy się na pełnym ekranie.

Ciasteczko logowania jest ważne 30 dni, więc nie trzeba logować się przy każdym uruchomieniu.

## Podmiana ikony

Źródłem ikony jest `static/icons/icon.svg` (512×512).

1. Podmień `static/icons/icon.svg` na własny plik SVG. Wskazówki:
   - tło powinno wypełniać cały kwadrat (iOS sam zaokrągla rogi; przezroczystość na iOS jest zamieniana na czarny),
   - treść (logo) umieść w grupie `<g id="fg">…</g>` – skrypt pomniejszy ją do strefy bezpiecznej w wersji „maskable” (Android).
2. Zainstaluj zależności deweloperskie (cairosvg potrzebuje systemowej biblioteki Cairo – na Ubuntu `libcairo2`, na macOS `brew install cairo`):

   ```bash
   pip install -r requirements-dev.txt
   ```

3. Wygeneruj ikony:

   ```bash
   python scripts/generate_icons.py
   ```

   Powstaną: `apple-touch-icon.png` (180×180, bez przezroczystości), `icon-192.png`, `icon-512.png`,
   `icon-maskable-512.png`, `favicon-32.png`, `favicon.ico`. Zapisz je w repozytorium.
4. iOS mocno cache'uje ikony – po zmianie usuń aplikację z ekranu początkowego i dodaj ją ponownie.

Kolory motywu (pasek stanu, ekran startowy) ustawisz w `config/pwa.py` (`THEME_COLOR`, `BACKGROUND_COLOR`)
oraz w `<meta name="theme-color">` w `templates/base.html`.

## Dodawanie gotowych zestawów przez panel admina

1. Zaloguj się na `/admin/` kontem superużytkownika.
2. **Zestawy i fiszki → Zestawy → Dodaj zestaw**.
3. Wpisz nazwę i opis, pole **Właściciel zostaw puste** – wtedy zestaw jest „gotowy” (widoczny dla wszystkich).
4. W sekcji fiszek na dole dodaj fiszki (przód, tył, kolejność) i zapisz.

Zestaw z ustawionym właścicielem widzi tylko ten użytkownik (przygotowanie pod własne zestawy w kolejnej wersji).
Sesje nauki z odpowiedziami są widoczne w **Nauka → Sesje nauki** (tylko do odczytu).

## Wdrożenie (gunicorn + whitenoise + PostgreSQL)

Projekt zawiera `Procfile` (Heroku/Railway) i `build.sh` (Render).

Wymagane zmienne środowiskowe:

| Zmienna | Przykład |
| --- | --- |
| `DEBUG` | `False` |
| `SECRET_KEY` | długi losowy ciąg (`python -c "import secrets; print(secrets.token_urlsafe(50))"`) |
| `ALLOWED_HOSTS` | `whiterabbit.example.com` |
| `CSRF_TRUSTED_ORIGINS` | `https://whiterabbit.example.com` |
| `DATABASE_URL` | `postgres://user:haslo@host:5432/baza` (zwykle ustawiana automatycznie przez hosting) |
| `SECURE_SSL_REDIRECT` | `True` (domyślnie; ustaw `False`, jeśli przekierowanie robi proxy) |
| `SECURE_HSTS_SECONDS` | `2592000` (domyślnie 30 dni) |
| `EMAIL_BACKEND`, `EMAIL_HOST`, … | dane SMTP do wysyłki resetu hasła |

Przy `DEBUG=False` włączone są: bezpieczne ciasteczka, `SECURE_PROXY_SSL_HEADER`, przekierowanie na HTTPS
i HSTS; pliki statyczne są kompresowane i hashowane przez whitenoise.

**Render:** nowy *Web Service* z repozytorium, *Build Command* `./build.sh`, *Start Command*
`gunicorn config.wsgi`, dodaj bazę PostgreSQL i podepnij jej `DATABASE_URL`, ustaw zmienne z tabeli.

**Railway:** utwórz projekt z repozytorium i dodaj usługę PostgreSQL; `Procfile` uruchamia migracje
(`release`) i gunicorn (`web`). Pliki statyczne zbierz komendą build:
`pip install -r requirements.txt && python manage.py collectstatic --noinput`.

Po wdrożeniu utwórz konto administratora: `python manage.py createsuperuser`.

## PWA – co jest cache'owane

Service worker (`/sw.js`, generowany z `templates/pwa/sw.js`) zapisuje w cache **wyłącznie** pliki
statyczne (CSS, JS, ikony) i stronę „Brak połączenia z internetem”. Strony HTML z danymi użytkownika
i odpowiedzi API zawsze pobierane są z sieci. Wersja cache zmienia się automatycznie przy każdej zmianie
plików statycznych. W trybie `DEBUG` statyki są pobierane najpierw z sieci (żeby zmiany CSS/JS były
widoczne od razu).
# Game_C-
