from django import forms
from django.contrib.auth import get_user_model, password_validation
from django.contrib.auth.forms import AuthenticationForm, PasswordResetForm, SetPasswordForm

User = get_user_model()


class RegistrationForm(forms.Form):
    email = forms.EmailField(
        label="E-mail",
        max_length=150,
        widget=forms.EmailInput(attrs={"autocomplete": "email", "autofocus": True, "inputmode": "email"}),
        error_messages={"required": "Podaj adres e-mail.", "invalid": "Podaj poprawny adres e-mail."},
    )
    password1 = forms.CharField(
        label="Hasło",
        strip=False,
        widget=forms.PasswordInput(attrs={"autocomplete": "new-password"}),
        help_text="Co najmniej 8 znaków, nie same cyfry.",
        error_messages={"required": "Podaj hasło."},
    )
    password2 = forms.CharField(
        label="Powtórz hasło",
        strip=False,
        widget=forms.PasswordInput(attrs={"autocomplete": "new-password"}),
        error_messages={"required": "Powtórz hasło."},
    )

    def clean_email(self):
        email = self.cleaned_data["email"].strip().lower()
        existing = (
            User.objects.filter(username__iexact=email).first() or User.objects.filter(email__iexact=email).first()
        )
        if existing is not None:
            if not existing.is_active:
                raise forms.ValidationError(
                    "Konto z tym adresem czeka na aktywację. Sprawdź skrzynkę albo wyślij link ponownie.",
                    code="inactive",
                )
            raise forms.ValidationError("Konto z tym adresem e-mail już istnieje.")
        return email

    def clean(self):
        cleaned = super().clean()
        p1, p2 = cleaned.get("password1"), cleaned.get("password2")
        if p1 and p2 and p1 != p2:
            self.add_error("password2", "Hasła nie są identyczne.")
        elif p1:
            candidate = User(username=cleaned.get("email", ""), email=cleaned.get("email", ""))
            try:
                password_validation.validate_password(p1, candidate)
            except forms.ValidationError as exc:
                self.add_error("password1", exc)
        return cleaned

    def save(self):
        email = self.cleaned_data["email"]
        # Konto nieaktywne do czasu kliknięcia linku z maila.
        return User.objects.create_user(
            username=email, email=email, password=self.cleaned_data["password1"], is_active=False
        )


class EmailAuthenticationForm(AuthenticationForm):
    username = forms.EmailField(
        label="E-mail",
        widget=forms.EmailInput(attrs={"autocomplete": "email", "autofocus": True, "inputmode": "email"}),
        error_messages={"required": "Podaj adres e-mail.", "invalid": "Podaj poprawny adres e-mail."},
    )
    password = forms.CharField(
        label="Hasło",
        strip=False,
        widget=forms.PasswordInput(attrs={"autocomplete": "current-password"}),
        error_messages={"required": "Podaj hasło."},
    )

    error_messages = {
        "invalid_login": "Nieprawidłowy e-mail lub hasło.",
        "inactive": "Konto nie zostało jeszcze aktywowane. Kliknij link z maila, który wysłaliśmy po rejestracji.",
    }

    def clean(self):
        try:
            return super().clean()
        except forms.ValidationError:
            # Backend nie wpuszcza nieaktywnych kont, więc zamiast "złe hasło" mówimy wprost,
            # że trzeba aktywować konto – ale tylko gdy hasło jest poprawne.
            user = self._inactive_user_with_valid_password()
            if user is not None:
                self.inactive_user = user
                raise forms.ValidationError(self.error_messages["inactive"], code="inactive")
            raise

    def _inactive_user_with_valid_password(self):
        email = (self.cleaned_data.get("username") or "").strip()
        password = self.cleaned_data.get("password")
        if not email or not password:
            return None
        user = (
            User.objects.filter(username__iexact=email).order_by("id").first()
            or User.objects.filter(email__iexact=email).order_by("id").first()
        )
        if user is not None and not user.is_active and user.check_password(password):
            return user
        return None


class ResendActivationForm(forms.Form):
    email = forms.EmailField(
        label="E-mail",
        max_length=254,
        widget=forms.EmailInput(attrs={"autocomplete": "email", "autofocus": True, "inputmode": "email"}),
        error_messages={"required": "Podaj adres e-mail.", "invalid": "Podaj poprawny adres e-mail."},
    )

    def get_inactive_user(self):
        email = self.cleaned_data["email"].strip()
        return (
            User.objects.filter(email__iexact=email, is_active=False).order_by("id").first()
            or User.objects.filter(username__iexact=email, is_active=False).order_by("id").first()
        )


class PolishPasswordResetForm(PasswordResetForm):
    email = forms.EmailField(
        label="E-mail",
        max_length=254,
        widget=forms.EmailInput(attrs={"autocomplete": "email", "autofocus": True}),
        error_messages={"required": "Podaj adres e-mail.", "invalid": "Podaj poprawny adres e-mail."},
    )


class PolishSetPasswordForm(SetPasswordForm):
    error_messages = {"password_mismatch": "Hasła nie są identyczne."}
