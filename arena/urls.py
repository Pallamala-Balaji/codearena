from django.urls import path
from . import views

urlpatterns = [
    path("", views.lobby_view, name="lobby"),
    path("register/", views.register_view, name="register"),
    path("login/", views.login_view, name="login"),
    path("logout/", views.logout_view, name="logout"),
    path("battle/<uuid:battle_id>/", views.battle_room_view, name="battle_room"),
    path("api/battle/<uuid:battle_id>/submit/", views.submit_code_api, name="submit_code_api"),
    path("api/submission/<int:submission_id>/analyze/", views.analyze_complexity_api, name="analyze_complexity_api"),
    path("history/", views.match_history_view, name="match_history"),
    path("leaderboard/", views.leaderboard_view, name="leaderboard"),
    path("api/battle/<uuid:battle_id>/ai-coach/", views.ai_complexity_coach_view, name="ai_complexity_coach"),
]