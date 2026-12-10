from django.contrib import admin
from django.db.models import Count

from .models import Card, Deck


class CardInline(admin.TabularInline):
    model = Card
    extra = 1
    fields = ("order", "german", "polish")
    ordering = ("order", "id")


@admin.register(Deck)
class DeckAdmin(admin.ModelAdmin):
    list_display = ("name", "owner", "cards_total", "created_at")
    list_filter = (("owner", admin.EmptyFieldListFilter), "created_at")
    search_fields = ("name", "description", "owner__email")
    raw_id_fields = ("owner",)
    inlines = [CardInline]

    def get_queryset(self, request):
        return super().get_queryset(request).annotate(num_cards=Count("cards"))

    @admin.display(description="liczba fiszek", ordering="num_cards")
    def cards_total(self, obj):
        return obj.num_cards


@admin.register(Card)
class CardAdmin(admin.ModelAdmin):
    list_display = ("german", "polish", "deck", "order")
    list_filter = ("deck",)
    search_fields = ("german", "polish")
    list_select_related = ("deck",)
