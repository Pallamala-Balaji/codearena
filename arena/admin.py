# Register your models here.
from django.contrib import admin
from django.contrib.auth.admin import UserAdmin
from .models import (
    Achievement,
    Battle,
    BattleParticipant,
    Problem,
    Submission,
    TestCase,
    User,
)


@admin.register(User)
class CustomUserAdmin(UserAdmin):
    list_display = ("username", "rating", "rank_tier", "arena_coins", "wins", "losses", "win_streak")
    list_filter = ("is_staff", "is_active")
    search_fields = ("username", "email")
    fieldsets = UserAdmin.fieldsets + (
        (
            "CodeArena Stats",
            {
                "fields": (
                    "rating",
                    "arena_coins",
                    "wins",
                    "losses",
                    "draws",
                    "win_streak",
                    "matches_played",
                )
            },
        ),
    )


class TestCaseInline(admin.TabularInline):
    model = TestCase
    extra = 2


@admin.register(Problem)
class ProblemAdmin(admin.ModelAdmin):
    list_display = ("title", "difficulty", "category", "time_limit_ms", "created_at")
    list_filter = ("difficulty", "category")
    search_fields = ("title", "slug")
    prepopulated_fields = {"slug": ("title",)}
    inlines = [TestCaseInline]


class BattleParticipantInline(admin.TabularInline):
    model = BattleParticipant
    extra = 0
    readonly_fields = ("rating_before", "rating_delta", "coins_delta", "best_passed_cases", "solve_time_ms")


@admin.register(Battle)
class BattleAdmin(admin.ModelAdmin):
    list_display = ("id", "mode", "problem", "status", "winner", "started_at")
    list_filter = ("mode", "status", "is_private")
    inlines = [BattleParticipantInline]


@admin.register(Submission)
class SubmissionAdmin(admin.ModelAdmin):
    list_display = ("id", "user", "battle", "language", "verdict", "passed_cases", "total_cases", "execution_time_ms", "is_sample_run", "submitted_at")
    list_filter = ("verdict", "language", "is_sample_run")


@admin.register(Achievement)
class AchievementAdmin(admin.ModelAdmin):
    list_display = ("user", "code", "title", "unlocked_at")
    search_fields = ("user__username", "code")