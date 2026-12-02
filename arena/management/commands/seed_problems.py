from django.core.management.base import BaseCommand
from django.db import transaction

from arena.models import Problem, TestCase
from .problem_bank import PROBLEMS, build_tests


class Command(BaseCommand):
    help = "Load/refresh the built-in CodeArena problems (each with 12+ test cases)."

    @transaction.atomic
    def handle(self, *args, **options):
        for p in PROBLEMS:
            problem, created = Problem.objects.update_or_create(
                slug=p["slug"],
                defaults=dict(
                    title=p["title"],
                    difficulty=p["difficulty"],
                    category=p["category"],
                    statement=p["statement"],
                    constraints=p["constraints"],
                    starter_code=p["starter"],
                    driver_code=p["driver"],
                    time_limit_ms=2000,
                ),
            )
            problem.test_cases.all().delete()
            tests = build_tests(p)
            TestCase.objects.bulk_create(
                TestCase(problem=problem, input_data=i, expected_output=o, is_sample=s)
                for i, o, s in tests
            )
            self.stdout.write(
                self.style.SUCCESS(
                    f"{'Created' if created else 'Updated'} {p['title']}: {len(tests)} test cases"
                )
            )
