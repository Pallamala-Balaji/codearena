from django.db import models

# Create your models here.
import uuid
from django.contrib.auth.models import AbstractUser
from django.db import models


class User(AbstractUser):
    rating = models.IntegerField(default=1200, db_index=True)
    arena_coins = models.IntegerField(default=100)
    wins = models.PositiveIntegerField(default=0)
    losses = models.PositiveIntegerField(default=0)
    draws = models.PositiveIntegerField(default=0)
    win_streak = models.PositiveIntegerField(default=0)
    matches_played = models.PositiveIntegerField(default=0)

    @property
    def win_rate(self):
        if self.matches_played == 0:
            return 0.0
        return round((self.wins / self.matches_played) * 100, 1)

    def __str__(self):
        return f"{self.username} ({self.rating})"

    @property
    def rank_tier(self):
        if self.rating >= 2000:
            return "Grandmaster"
        elif self.rating >= 1700:
            return "Diamond"
        elif self.rating >= 1400:
            return "Platinum"
        elif self.rating >= 1200:
            return "Gold"
        elif self.rating >= 1000:
            return "Silver"
        return "Bronze"


class Problem(models.Model):
    DIFFICULTY_CHOICES = [
        ("Easy", "Easy"),
        ("Medium", "Medium"),
        ("Hard", "Hard"),
    ]

    title = models.CharField(max_length=200)
    slug = models.SlugField(unique=True)
    difficulty = models.CharField(max_length=10, choices=DIFFICULTY_CHOICES, db_index=True)
    category = models.CharField(max_length=50, db_index=True)
    statement = models.TextField()
    constraints = models.TextField(blank=True)
    starter_code = models.JSONField(default=dict)
    driver_code = models.JSONField(default=dict)
    time_limit_ms = models.PositiveIntegerField(default=2000)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"[{self.difficulty}] {self.title}"


class TestCase(models.Model):
    problem = models.ForeignKey(Problem, on_delete=models.CASCADE, related_name="test_cases")
    input_data = models.TextField(help_text="JSON arguments for the driver")
    expected_output = models.TextField(help_text="JSON expected return value")
    is_sample = models.BooleanField(default=False)

    def __str__(self):
        kind = "Sample" if self.is_sample else "Hidden"
        return f"{self.problem.slug} ({kind} #{self.id})"


class Battle(models.Model):
    MODE_CHOICES = [
        ("Standard", "Standard (20 Min)"),
        ("Blitz", "Blitz (5 Min + Power-Ups)"),
    ]
    STATUS_CHOICES = [
        ("Waiting", "Waiting"),
        ("Active", "Active"),
        ("Completed", "Completed"),
        ("Aborted", "Aborted"),
    ]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    mode = models.CharField(max_length=15, choices=MODE_CHOICES, default="Standard")
    problem = models.ForeignKey(Problem, on_delete=models.PROTECT, related_name="battles")
    winner = models.ForeignKey(
        User, on_delete=models.SET_NULL, null=True, blank=True, related_name="won_battles"
    )
    status = models.CharField(max_length=15, choices=STATUS_CHOICES, default="Waiting", db_index=True)
    duration_seconds = models.PositiveIntegerField(default=1200)
    started_at = models.DateTimeField(null=True, blank=True)
    ended_at = models.DateTimeField(null=True, blank=True)
    is_private = models.BooleanField(default=False)

    def __str__(self):
        return f"Battle {self.id} ({self.mode} - {self.status})"


class BattleParticipant(models.Model):
    battle = models.ForeignKey(Battle, on_delete=models.CASCADE, related_name="participants")
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="battle_entries")
    rating_before = models.IntegerField()
    rating_delta = models.IntegerField(default=0)
    coins_delta = models.IntegerField(default=0)
    best_passed_cases = models.PositiveIntegerField(default=0)
    best_passed_at = models.DateTimeField(null=True, blank=True)
    solve_time_ms = models.PositiveIntegerField(null=True, blank=True)
    powerups_used = models.PositiveSmallIntegerField(default=0)

    class Meta:
        unique_together = ("battle", "user")

    def __str__(self):
        return f"{self.user.username} in {self.battle_id}"

class Submission(models.Model):
    VERDICT_CHOICES = [
        ("Pending", "Pending"),
        ("Accepted", "Accepted"),
        ("Wrong Answer", "Wrong Answer"),
        ("TLE", "Time Limit Exceeded"),
        ("Runtime Error", "Runtime Error"),
    ]

    battle = models.ForeignKey(Battle, on_delete=models.CASCADE, related_name="submissions")
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="submissions")
    language = models.CharField(max_length=20, default="python")
    source_code = models.TextField()
    verdict = models.CharField(max_length=20, choices=VERDICT_CHOICES, default="Pending")
    passed_cases = models.PositiveIntegerField(default=0)
    total_cases = models.PositiveIntegerField(default=0)
    execution_time_ms = models.FloatField(null=True, blank=True)
    is_sample_run = models.BooleanField(default=False)
    submitted_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-submitted_at"]


class Achievement(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="achievements")
    code = models.CharField(max_length=40)
    title = models.CharField(max_length=100)
    unlocked_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ("user", "code")