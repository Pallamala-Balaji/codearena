import json
import os
from asgiref.sync import async_to_sync
from channels.layers import get_channel_layer
from django.contrib.auth import login, logout
from django.contrib.auth.decorators import login_required
from django.contrib.auth.forms import AuthenticationForm, UserCreationForm
from django.db import transaction
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST
from .ai_coach import analyze_submission_complexity
from .judge0 import evaluate_submission
from .models import Battle, BattleParticipant, Submission, User
from .settlement import format_duration_ms, settle_battle


class CustomUserCreationForm(UserCreationForm):
    class Meta(UserCreationForm.Meta):
        model = User
        fields = ("username", "email")


def register_view(request):
    if request.user.is_authenticated:
        return redirect("lobby")
    form = CustomUserCreationForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        user = form.save()
        login(request, user)
        return redirect("lobby")
    return render(request, "register.html", {"form": form})


def login_view(request):
    if request.user.is_authenticated:
        return redirect("lobby")
    form = AuthenticationForm(request, data=request.POST or None)
    if request.method == "POST" and form.is_valid():
        login(request, form.get_user())
        return redirect("lobby")
    return render(request, "login.html", {"form": form})


def logout_view(request):
    logout(request)
    return redirect("login")


@login_required
def lobby_view(request):
    recent_entries = (
        BattleParticipant.objects.filter(user=request.user, battle__status="Completed")
        .select_related("battle", "battle__problem", "battle__winner")
        .order_by("-battle__ended_at")[:5]
    )
    return render(request, "lobby.html", {"recent_entries": recent_entries})


@login_required
def battle_room_view(request, battle_id):
    battle = get_object_or_404(Battle.objects.select_related("problem"), id=battle_id)
    participants = list(battle.participants.select_related("user"))

    me = next((p for p in participants if p.user_id == request.user.id), None)
    if not me:
        return redirect("lobby")

    opponent = next((p for p in participants if p.user_id != request.user.id), None)
    total_cases = battle.problem.test_cases.count()
    sample_cases = battle.problem.test_cases.filter(is_sample=True)

    return render(request, "battle_room.html", {
        "battle": battle,
        "problem": battle.problem,
        "me": me,
        "opponent": opponent,
        "total_cases": total_cases,
        "sample_cases": sample_cases,
        "starter_code_json": json.dumps(battle.problem.starter_code),
    })


@login_required
@require_POST
def submit_code_api(request, battle_id):
    battle = get_object_or_404(Battle.objects.select_related("problem"), id=battle_id)
    participant = get_object_or_404(BattleParticipant, battle=battle, user=request.user)

    if battle.status != "Active":
        return JsonResponse({"error": "This battle has already ended."}, status=400)

    try:
        body = json.loads(request.body)
    except json.JSONDecodeError:
        return JsonResponse({"error": "Invalid JSON payload."}, status=400)

    language = body.get("language", "python")
    source_code = body.get("source_code", "")
    is_sample_run = bool(body.get("is_sample_run", False))

    eval_result = evaluate_submission(
        battle.problem, language, source_code, is_sample_run=is_sample_run
    )

    submission = Submission.objects.create(
        battle=battle,
        user=request.user,
        language=language,
        source_code=source_code,
        verdict=eval_result["verdict"],
        passed_cases=eval_result["passed_cases"],
        total_cases=eval_result["total_cases"],
        execution_time_ms=eval_result["execution_time_ms"],
        is_sample_run=is_sample_run,
    )

    settlement_result = None

    if not is_sample_run:
        now = timezone.now()
        passed = eval_result["passed_cases"]
        total = eval_result["total_cases"]

        with transaction.atomic():
            p_locked = BattleParticipant.objects.select_for_update().get(id=participant.id)
            if passed > p_locked.best_passed_cases:
                p_locked.best_passed_cases = passed
                p_locked.best_passed_at = now
                if passed == total and battle.started_at:
                    elapsed_ms = max(1, int((now - battle.started_at).total_seconds() * 1000))
                    p_locked.solve_time_ms = elapsed_ms
                p_locked.save(update_fields=["best_passed_cases", "best_passed_at", "solve_time_ms"])

        channel_layer = get_channel_layer()
        group_name = f"battle_{battle.id}"

        async_to_sync(channel_layer.group_send)(
            group_name,
            {
                "type": "progress_update",
                "username": request.user.username,
                "passed_cases": passed,
                "total_cases": total,
                "verdict": eval_result["verdict"],
            },
        )

        # Instant Victory if 100% of test cases passed
        if eval_result["verdict"] == "Accepted" and passed == total:
            settlement_result = settle_battle(battle.id, winning_user_id=request.user.id)
            if settlement_result:
                async_to_sync(channel_layer.group_send)(
                    group_name,
                    {"type": "battle_settled", "result": settlement_result},
                )

    return JsonResponse({
        "submission_id": submission.id,
        "verdict": eval_result["verdict"],
        "passed_cases": eval_result["passed_cases"],
        "total_cases": eval_result["total_cases"],
        "execution_time_ms": eval_result["execution_time_ms"],
        "details": eval_result["details"],
        "settlement": settlement_result,
    })


@login_required
@require_POST
def analyze_complexity_api(request, submission_id):
    submission = get_object_or_404(
        Submission.objects.select_related("problem", "battle__problem"),
        id=submission_id,
        user=request.user,
    )
    api_key = os.environ.get("GEMINI_API_KEY", "")
    if not api_key:
        return JsonResponse({
            "time_complexity": "N/A",
            "space_complexity": "N/A",
            "feedback": "Set GEMINI_API_KEY in your .env file to enable AI Complexity Coaching.",
        })

    try:
        from google import genai
        client = genai.Client(api_key=api_key)
        problem = submission.battle.problem
        prompt = (
            f"Analyze the Time Complexity and Space Complexity of this {submission.language} "
            f"solution for '{problem.title}'. Reply strictly in valid JSON with keys: "
            f'"time_complexity" (e.g. "O(n)"), "space_complexity" (e.g. "O(n)"), '
            f'and "feedback" (2 concise sentences on optimality and improvements).\n\n'
            f"Code:\n{submission.source_code}"
        )
        response = client.models.generate_content(
            model="gemini-2.5-flash",
            contents=prompt,
        )
        raw = response.text.strip().removeprefix("```json").removesuffix("```").strip()
        return JsonResponse(json.loads(raw))
    except Exception as exc:
        return JsonResponse({
            "time_complexity": "Unknown",
            "space_complexity": "Unknown",
            "feedback": f"AI analysis unavailable right now: {exc}",
        })


@login_required
def match_history_view(request):
    entries = (
        BattleParticipant.objects.filter(user=request.user, battle__status="Completed")
        .select_related("battle", "battle__problem", "battle__winner")
        .prefetch_related("battle__participants__user")
        .order_by("-battle__ended_at")
    )

    history_rows = []
    for entry in entries:
        battle = entry.battle
        opp = next((p for p in battle.participants.all() if p.user_id != request.user.id), None)

        if battle.winner_id == request.user.id:
            outcome = "WIN"
        elif battle.winner_id is None:
            outcome = "AFK DRAW"
        else:
            outcome = "LOSS"

        history_rows.append({
            "battle": battle,
            "outcome": outcome,
            "opponent_name": opp.user.username if opp else "—",
            "my_time": format_duration_ms(entry.solve_time_ms),
            "opp_time": format_duration_ms(opp.solve_time_ms) if opp else "—",
            "rating_delta": entry.rating_delta,
            "coins_delta": entry.coins_delta,
            "my_passed": entry.best_passed_cases,
            "opp_passed": opp.best_passed_cases if opp else 0,
        })

    return render(request, "history.html", {"history_rows": history_rows})


@login_required
def leaderboard_view(request):
    top_players = User.objects.order_by("-rating", "-wins", "username")[:100]
    return render(request, "leaderboard.html", {"top_players": top_players})

@login_required
@require_POST
def ai_complexity_coach_view(request, battle_id):
    battle = get_object_or_404(Battle, id=battle_id)
    if not battle.participants.filter(user=request.user).exists():
        return JsonResponse({"error": "Unauthorized"}, status=403)

    try:
        body = json.loads(request.body.decode("utf-8"))
    except json.JSONDecodeError:
        return JsonResponse({"error": "Invalid JSON body"}, status=400)

    user_code = (body.get("code") or "").strip()
    language = (body.get("language") or "python").strip()

    if not user_code:
        return JsonResponse({"error": "No code provided to analyze."}, status=400)

    result = analyze_submission_complexity(
        problem_title=battle.problem.title,
        problem_statement=battle.problem.statement,
        language=language,
        user_code=user_code,
    )
    status_code = 502 if "error" in result else 200
    return JsonResponse(result, status=status_code)