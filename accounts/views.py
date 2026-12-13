from urllib.parse import urlencode

from django.contrib import messages
from django.contrib.auth import get_user_model, login
from django.contrib.auth import views as auth_views
from django.shortcuts import redirect, render
from django.urls import reverse, reverse_lazy
from django.utils.encoding import force_str
from django.utils.http import urlsafe_base64_decode
from django.views.decorators.http import require_http_methods

from .activation import send_activation_email
from .forms import (
    EmailAuthenticationForm,
    PolishPasswordResetForm,
    PolishSetPasswordForm,
    RegistrationForm,
    ResendActivationForm,
)
from .tokens import account_activation_token

User = get_user_model()


@require_http_methods(["GET", "POST"])
def register(request):
    if request.user.is_authenticated:
        return redirect("cards:home")
    form = RegistrationForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        user = form.save()
        send_activation_email(request, user)
        request.session["activation_email"] = user.email
        return redirect("accounts:activation_sent")
    return render(request, "accounts/register.html", {"form": form})


@require_http_methods(["GET"])
def activation_sent(request):
    return render(request, "accounts/activation_sent.html", {"email": request.session.get("activation_email", "")})


@require_http_methods(["GET"])
def activate(request, uidb64, token):
    try:
        user = User.objects.get(pk=force_str(urlsafe_base64_decode(uidb64)))
    except (TypeError, ValueError, OverflowError, User.DoesNotExist):
        user = None

    if user is not None and user.is_active:
        # Link kliknięty drugi raz (albo wcześniej otworzył go skaner poczty) – konto już działa.
        if request.user.is_authenticated and request.user.pk == user.pk:
            return redirect("cards:home")
        messages.info(request, "Konto jest już aktywne. Zaloguj się.")
        return redirect("accounts:login")

    if user is None or not account_activation_token.check_token(user, token):
        return render(request, "accounts/activation_invalid.html", {"form": ResendActivationForm()}, status=400)

    user.is_active = True
    user.save(update_fields=["is_active"])
    request.session.pop("activation_email", None)
    login(request, user, backend="accounts.backends.EmailBackend")
    messages.success(request, "Konto aktywne. Witaj w WhiteRabbit!")
    return redirect("cards:home")


@require_http_methods(["GET", "POST"])
def resend_activation(request):
    if request.user.is_authenticated:
        return redirect("cards:home")
    form = ResendActivationForm(request.POST or None, initial={"email": request.GET.get("email", "")})
    if request.method == "POST" and form.is_valid():
        user = form.get_inactive_user()
        if user is not None:
            send_activation_email(request, user)
        # Ta sama odpowiedź niezależnie od tego, czy konto istnieje (bez zdradzania adresów).
        request.session["activation_email"] = form.cleaned_data["email"].strip().lower()
        return redirect("accounts:activation_sent")
    return render(request, "accounts/activation_resend.html", {"form": form})


class LoginView(auth_views.LoginView):
    template_name = "accounts/login.html"
    authentication_form = EmailAuthenticationForm
    redirect_authenticated_user = True

    def form_invalid(self, form):
        response = super().form_invalid(form)
        if getattr(form, "inactive_user", None) is not None:
            query = urlencode({"email": form.inactive_user.email})
            response.context_data["resend_url"] = f"{reverse('accounts:resend_activation')}?{query}"
        return response


class LogoutView(auth_views.LogoutView):
    http_method_names = ["post", "options"]


class PasswordResetView(auth_views.PasswordResetView):
    template_name = "accounts/password_reset_form.html"
    email_template_name = "accounts/password_reset_email.txt"
    subject_template_name = "accounts/password_reset_subject.txt"
    form_class = PolishPasswordResetForm
    success_url = reverse_lazy("accounts:password_reset_done")


class PasswordResetDoneView(auth_views.PasswordResetDoneView):
    template_name = "accounts/password_reset_done.html"


class PasswordResetConfirmView(auth_views.PasswordResetConfirmView):
    template_name = "accounts/password_reset_confirm.html"
    form_class = PolishSetPasswordForm
    success_url = reverse_lazy("accounts:password_reset_complete")


class PasswordResetCompleteView(auth_views.PasswordResetCompleteView):
    template_name = "accounts/password_reset_complete.html"
