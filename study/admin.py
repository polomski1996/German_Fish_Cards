from django.contrib import admin

from .models import SessionAnswer, StudySession


class SessionAnswerInline(admin.TabularInline):
    model = SessionAnswer
    extra = 0
    can_delete = False
    fields = ("card", "was_correct", "direction")
    readonly_fields = fields

    def has_add_permission(self, request, obj=None):
        return False

    def has_change_permission(self, request, obj=None):
        return False


@admin.register(StudySession)
class StudySessionAdmin(admin.ModelAdmin):
    list_display = (
        "started_at", "user", "deck", "duration_seconds", "correct_count", "wrong_count", "accuracy_display",
        "start_direction",
    )
    list_filter = ("deck", "start_direction", "started_at")
    search_fields = ("user__email", "user__username", "deck__name")
    list_select_related = ("user", "deck")
    date_hierarchy = "started_at"
    raw_id_fields = ("user",)
    inlines = [SessionAnswerInline]

    @admin.display(description="skuteczność")
    def accuracy_display(self, obj):
        return f"{obj.accuracy:g}%"


@admin.register(SessionAnswer)
class SessionAnswerAdmin(admin.ModelAdmin):
    list_display = ("session", "card", "was_correct", "direction")
    list_filter = ("was_correct", "direction")
    list_select_related = ("session", "card")
    raw_id_fields = ("session", "card")
