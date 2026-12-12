from django.urls import path

from . import views

app_name = "cards"

urlpatterns = [
    path("", views.home, name="home"),
    path("zestawy/gotowe/przywroc/", views.starter_decks_restore, name="starter_restore"),
    path("zestawy/nowy/", views.deck_create, name="deck_create"),
    path("zestawy/<int:deck_id>/", views.deck_edit, name="deck_edit"),
    path("zestawy/<int:deck_id>/usun/", views.deck_delete, name="deck_delete"),
    path("zestawy/<int:deck_id>/fiszki/dodaj/", views.card_add, name="card_add"),
    path("zestawy/<int:deck_id>/fiszki/import/", views.cards_bulk_add, name="cards_bulk_add"),
    path("fiszki/<int:card_id>/edytuj/", views.card_edit, name="card_edit"),
    path("fiszki/<int:card_id>/usun/", views.card_delete, name="card_delete"),
    path("api/decks/<int:deck_id>/cards/", views.deck_cards_api, name="api_deck_cards"),
]
