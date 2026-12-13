from django.contrib.auth.tokens import PasswordResetTokenGenerator


class AccountActivationTokenGenerator(PasswordResetTokenGenerator):
    """Token linku aktywacyjnego.

    Hash zawiera is_active, więc link przestaje działać po aktywacji konta.
    Ważność jak dla resetu hasła (PASSWORD_RESET_TIMEOUT, domyślnie 3 dni).
    """

    key_salt = "accounts.tokens.AccountActivationTokenGenerator"

    def _make_hash_value(self, user, timestamp):
        return f"{super()._make_hash_value(user, timestamp)}{user.is_active}"


account_activation_token = AccountActivationTokenGenerator()
