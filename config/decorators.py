from functools import wraps

from django.http import JsonResponse


def api_login_required(view):
    """Jak login_required, ale dla API: zwraca 401 JSON zamiast przekierowania."""

    @wraps(view)
    def wrapper(request, *args, **kwargs):
        if not request.user.is_authenticated:
            return JsonResponse({"error": "Wymagane zalogowanie."}, status=401)
        return view(request, *args, **kwargs)

    return wrapper
