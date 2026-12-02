from django.db import transaction
from django.utils import timezone
from .models import Battle


def format_duration_ms(ms):
    """Formats milliseconds into MM:SS.mmm (e.g., 134289 -> '02:14.289')."""
    if ms is None:
        return "—"
    total_seconds, millis = divmod(int(ms), 1000)
    minutes, seconds = divmod(total_seconds, 60)
    return f"{minutes:02d}:{seconds:02d}.{millis:03d}"


def _k_factor(user):
    return 40 if user.matches_played < 10 else 24


def _expected_score(rating_a, rating_b):
    return 1.0 / (1.0 + 10 ** ((rating_b - rating_a) / 400.0))


def settle_battle(battle_id, winning_user_id=None):
    """
    Atomically settles a battle with:
    - Row-level locking (select_for_update) to prevent simultaneous submit race conditions
    - Tie-breaking by best_passed_cases then best_passed_at
    - AFK / Zero-Answer Penalty (-10 Elo & -10 Coins if both pass 0; extra -5 Elo & -10 Coins for AFK loser)
    - Automatic Rank Tier promotion/demotion tracking
    """
    with transaction.atomic():
        battle = Battle.objects.select_for_update().get(id=battle_id)
        if battle.status != "Active":
            return None  # Already settled by opponent milliseconds earlier

        now = timezone.now()
        participants = list(
            battle.participants.select_related("user").select_for_update().order_by("id")
        )
        if len(participants) < 2:
            battle.status = "Aborted"
            battle.ended_at = now
            battle.save(update_fields=["status", "ended_at"])
            return None

        p1, p2 = participants[0], participants[1]
        u1, u2 = p1.user, p2.user
        old_tier_1, old_tier_2 = u1.rank_tier, u2.rank_tier

        # Determine winner if not explicitly passed via full Accepted solve
        winner_participant = None
        if winning_user_id:
            winner_participant = p1 if p1.user_id == winning_user_id else p2
        else:
            if p1.best_passed_cases > p2.best_passed_cases:
                winner_participant = p1
            elif p2.best_passed_cases > p1.best_passed_cases:
                winner_participant = p2
            elif p1.best_passed_cases > 0 and p1.best_passed_cases == p2.best_passed_cases:
                # Tie-breaker: whoever reached that test-case count earlier wins
                if p1.best_passed_at and p2.best_passed_at:
                    winner_participant = p1 if p1.best_passed_at <= p2.best_passed_at else p2

        # Calculate Elo, Coins, Streaks & AFK Penalties
        if winner_participant is None:
            # Both passed 0 cases -> AFK / Inactivity Penalty (-10 Elo, -10 Coins)
            battle.winner = None
            p1.rating_delta, p2.rating_delta = -10, -10
            p1.coins_delta, p2.coins_delta = -10, -10

            u1.draws += 1
            u2.draws += 1
            u1.win_streak = 0
            u2.win_streak = 0
        else:
            win_p = winner_participant
            lose_p = p2 if win_p == p1 else p1
            win_u, lose_u = win_p.user, lose_p.user

            battle.winner = win_u
            exp_win = _expected_score(win_u.rating, lose_u.rating)
            exp_lose = _expected_score(lose_u.rating, win_u.rating)

            win_delta = max(5, round(_k_factor(win_u) * (1.0 - exp_win)))
            lose_delta = min(-5, round(_k_factor(lose_u) * (0.0 - exp_lose)))
            lose_coins = -10

            # Extra AFK penalty if loser passed 0 test cases
            if lose_p.best_passed_cases == 0:
                lose_delta -= 5
                lose_coins = -10

            win_p.rating_delta = win_delta
            win_p.coins_delta = 25 + (win_u.win_streak * 5)
            lose_p.rating_delta = lose_delta
            lose_p.coins_delta = lose_coins

            win_u.wins += 1
            win_u.win_streak += 1
            lose_u.losses += 1
            lose_u.win_streak = 0

        # Apply updates with safe floors (400 Elo, 0 Coins)
        for p, old_tier in [(p1, old_tier_1), (p2, old_tier_2)]:
            u = p.user
            u.rating = max(400, u.rating + p.rating_delta)
            u.arena_coins = max(0, u.arena_coins + p.coins_delta)
            u.matches_played += 1
            u.save(update_fields=[
                "rating", "arena_coins", "wins", "losses", "draws", "win_streak", "matches_played"
            ])
            p.save(update_fields=["rating_delta", "coins_delta"])

        battle.status = "Completed"
        battle.ended_at = now
        battle.save(update_fields=["winner", "status", "ended_at"])

        return {
            "battle_id": str(battle.id),
            "winner_username": battle.winner.username if battle.winner else None,
            "is_afk_draw": winner_participant is None,
            "players": [
                {
                    "username": p1.user.username,
                    "rating_after": p1.user.rating,
                    "rating_delta": p1.rating_delta,
                    "coins_delta": p1.coins_delta,
                    "old_tier": old_tier_1,
                    "new_tier": p1.user.rank_tier,
                    "passed_cases": p1.best_passed_cases,
                    "solve_time_ms": p1.solve_time_ms,
                    "solve_time_formatted": format_duration_ms(p1.solve_time_ms),
                },
                {
                    "username": p2.user.username,
                    "rating_after": p2.user.rating,
                    "rating_delta": p2.rating_delta,
                    "coins_delta": p2.coins_delta,
                    "old_tier": old_tier_2,
                    "new_tier": p2.user.rank_tier,
                    "passed_cases": p2.best_passed_cases,
                    "solve_time_ms": p2.solve_time_ms,
                    "solve_time_formatted": format_duration_ms(p2.solve_time_ms),
                },
            ],
        }