from django.urls import path

from . import views

app_name = "study"

urlpatterns = [
    path("zestawy/<int:deck_id>/nauka/", views.study_page, name="study"),
    path("sesje/<int:session_id>/", views.summary, name="summary"),
    path("historia/", views.history, name="history"),
    path("api/sessions/", views.create_session_api, name="api_create_session"),
]
