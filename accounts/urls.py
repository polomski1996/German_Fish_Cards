from django.urls import path

from . import views

app_name = "accounts"

urlpatterns = [
    path("login/", views.LoginView.as_view(), name="login"),
    path("rejestracja/", views.register, name="register"),
    path("rejestracja/sprawdz-skrzynke/", views.activation_sent, name="activation_sent"),
    path("aktywacja/wyslij-ponownie/", views.resend_activation, name="resend_activation"),
    path("aktywacja/<uidb64>/<token>/", views.activate, name="activate"),
    path("wyloguj/", views.LogoutView.as_view(), name="logout"),
    path("reset-hasla/", views.PasswordResetView.as_view(), name="password_reset"),
    path("reset-hasla/wyslano/", views.PasswordResetDoneView.as_view(), name="password_reset_done"),
    path("reset-hasla/<uidb64>/<token>/", views.PasswordResetConfirmView.as_view(), name="password_reset_confirm"),
    path("reset-hasla/gotowe/", views.PasswordResetCompleteView.as_view(), name="password_reset_complete"),
]
