from django.urls import path

from . import views

app_name = "cards"

urlpatterns = [
    path("", views.home, name="home"),
    path("api/decks/<int:deck_id>/cards/", views.deck_cards_api, name="api_deck_cards"),
]
