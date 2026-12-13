"""Wysyłka maila z linkiem aktywacyjnym."""

import logging

from django.core.cache import cache
from django.core.mail import send_mail
from django.template.loader import render_to_string
from django.urls import reverse
from django.utils.encoding import force_bytes
from django.utils.http import urlsafe_base64_encode

from .tokens import account_activation_token

logger = logging.getLogger(__name__)

# Minimalny odstęp między kolejnymi mailami aktywacyjnymi dla jednego konta (sekundy).
RESEND_COOLDOWN = 60


def activation_url(request, user) -> str:
    uid = urlsafe_base64_encode(force_bytes(user.pk))
    token = account_activation_token.make_token(user)
    path = reverse("accounts:activate", kwargs={"uidb64": uid, "token": token})
    return request.build_absolute_uri(path)


def send_activation_email(request, user) -> bool:
    """Wysyła link aktywacyjny. Zwraca False, gdy pominięto (limit) albo wysyłka się nie udała."""
    if user.is_active or not user.email:
        return False
    cooldown_key = f"accounts:activation-sent:{user.pk}"
    if not cache.add(cooldown_key, True, RESEND_COOLDOWN):
        return False
    context = {
        "email": user.email,
        "activation_url": activation_url(request, user),
    }
    subject = render_to_string("accounts/activation_subject.txt", context).strip()
    body = render_to_string("accounts/activation_email.txt", context)
    try:
        send_mail(subject, body, None, [user.email])
    except Exception:  # noqa: BLE001 – błąd SMTP nie może wywalić rejestracji
        logger.exception("Nie udało się wysłać maila aktywacyjnego do użytkownika %s", user.pk)
        cache.delete(cooldown_key)
        return False
    return True
