import asyncio
import json
import random
from datetime import timedelta

from channels.db import database_sync_to_async
from channels.generic.websocket import AsyncWebsocketConsumer
from django.db import transaction
from django.utils import timezone

from .models import Battle, BattleParticipant, Problem, User
from .settlement import settle_battle

# In-memory matchmaking queues keyed by mode ("Standard" or "Blitz")
WAITING_QUEUES = {
    "Standard": [],
    "Blitz": [],
}
QUEUE_LOCK = asyncio.Lock()


class MatchmakingConsumer(AsyncWebsocketConsumer):
    async def connect(self):
        self.user = self.scope["user"]
        if not self.user.is_authenticated:
            await self.close()
            return
        self.mode = None
        await self.accept()

    async def disconnect(self, close_code):
        if self.mode and self.mode in WAITING_QUEUES:
            async with QUEUE_LOCK:
                WAITING_QUEUES[self.mode] = [
                    entry for entry in WAITING_QUEUES[self.mode]
                    if entry["user_id"] != self.user.id
                ]

    async def receive(self, text_data):
        data = json.loads(text_data)
        action = data.get("action")

        if action == "join_queue":
            mode = data.get("mode", "Standard")
            if mode not in WAITING_QUEUES:
                mode = "Standard"
            self.mode = mode

            async with QUEUE_LOCK:
                # Remove any stale entry for the same user
                WAITING_QUEUES[mode] = [
                    e for e in WAITING_QUEUES[mode] if e["user_id"] != self.user.id
                ]

                if WAITING_QUEUES[mode]:
                    opponent = WAITING_QUEUES[mode].pop(0)
                    battle_id = await self._create_battle(
                        opponent["user_id"], self.user.id, mode
                    )
                    if not battle_id:
                        await self.send(text_data=json.dumps({
                            "type": "error",
                            "message": "No problems available in database. Add one in Admin first."
                        }))
                        return

                    payload = {
                        "type": "match_found",
                        "battle_id": str(battle_id),
                        "redirect_url": f"/battle/{battle_id}/",
                    }
                    await opponent["channel"].send(text_data=json.dumps(payload))
                    await self.send(text_data=json.dumps(payload))
                else:
                    WAITING_QUEUES[mode].append({
                        "user_id": self.user.id,
                        "rating": self.user.rating,
                        "channel": self,
                    })
                    await self.send(text_data=json.dumps({
                        "type": "queued",
                        "mode": mode,
                        "message": f"Searching for {mode} opponent...",
                    }))

        elif action == "cancel_queue":
            await self.disconnect(1000)
            await self.send(text_data=json.dumps({"type": "cancelled"}))

    @database_sync_to_async
    def _create_battle(self, user1_id, user2_id, mode):
        problem_ids = list(Problem.objects.values_list("id", flat=True))
        if not problem_ids:
            return None

        problem = Problem.objects.get(id=random.choice(problem_ids))
        duration = 300 if mode == "Blitz" else 1200
        now = timezone.now()

        with transaction.atomic():
            u1 = User.objects.get(id=user1_id)
            u2 = User.objects.get(id=user2_id)
            battle = Battle.objects.create(
                mode=mode,
                problem=problem,
                status="Active",
                duration_seconds=duration,
                started_at=now,
            )
            BattleParticipant.objects.create(battle=battle, user=u1, rating_before=u1.rating)
            BattleParticipant.objects.create(battle=battle, user=u2, rating_before=u2.rating)
            return battle.id


class BattleConsumer(AsyncWebsocketConsumer):
    async def connect(self):
        self.user = self.scope["user"]
        if not self.user.is_authenticated:
            await self.close()
            return

        self.battle_id = self.scope["url_route"]["kwargs"]["battle_id"]
        self.room_group_name = f"battle_{self.battle_id}"

        state = await self._get_initial_state()
        if not state:
            await self.close()
            return

        await self.channel_layer.group_add(self.room_group_name, self.channel_name)
        await self.accept()
        await self.send(text_data=json.dumps({"type": "sync_state", **state}))

    async def disconnect(self, close_code):
        if hasattr(self, "room_group_name"):
            await self.channel_layer.group_discard(self.room_group_name, self.channel_name)

    async def receive(self, text_data):
        data = json.loads(text_data)
        action = data.get("action")

        if action == "timeout":
            result = await self._handle_timeout()
            if result:
                await self.channel_layer.group_send(
                    self.room_group_name,
                    {"type": "battle_settled", "result": result},
                )

        elif action == "powerup":
            powerup_type = data.get("powerup")
            outcome = await self._use_powerup(powerup_type)
            if outcome.get("ok"):
                await self.channel_layer.group_send(
                    self.room_group_name,
                    {
                        "type": "powerup_triggered",
                        "sender": self.user.username,
                        "powerup": powerup_type,
                        "coins_left": outcome["coins_left"],
                    },
                )
            else:
                await self.send(text_data=json.dumps({
                    "type": "error",
                    "message": outcome.get("error", "Cannot use power-up."),
                }))

    async def progress_update(self, event):
        await self.send(text_data=json.dumps({
            "type": "progress_update",
            "username": event["username"],
            "passed_cases": event["passed_cases"],
            "total_cases": event["total_cases"],
            "verdict": event["verdict"],
        }))

    async def battle_settled(self, event):
        await self.send(text_data=json.dumps({
            "type": "battle_settled",
            "result": event["result"],
        }))

    async def powerup_triggered(self, event):
        await self.send(text_data=json.dumps({
            "type": "powerup_triggered",
            "sender": event["sender"],
            "powerup": event["powerup"],
            "coins_left": event["coins_left"],
        }))

    @database_sync_to_async
    def _get_initial_state(self):
        try:
            battle = Battle.objects.select_related("problem").get(id=self.battle_id)
        except Battle.DoesNotExist:
            return None

        participants = list(battle.participants.select_related("user"))
        if not any(p.user_id == self.user.id for p in participants):
            return None

        end_ts = None
        if battle.started_at:
            end_dt = battle.started_at + timedelta(seconds=battle.duration_seconds)
            end_ts = int(end_dt.timestamp() * 1000)

        return {
            "status": battle.status,
            "mode": battle.mode,
            "server_now_ms": int(timezone.now().timestamp() * 1000),
            "end_ts_ms": end_ts,
            "total_cases": battle.problem.test_cases.count(),
            "participants": [
                {
                    "username": p.user.username,
                    "rating": p.user.rating,
                    "rank_tier": p.user.rank_tier,
                    "best_passed_cases": p.best_passed_cases,
                }
                for p in participants
            ],
        }

    @database_sync_to_async
    def _handle_timeout(self):
        battle = Battle.objects.get(id=self.battle_id)
        if battle.status != "Active" or not battle.started_at:
            return None
        end_dt = battle.started_at + timedelta(seconds=battle.duration_seconds)
        # Allow a 1-second grace buffer for network latency before forcing timeout settlement
        if timezone.now() >= end_dt - timedelta(seconds=1):
            return settle_battle(self.battle_id, winning_user_id=None)
        return None

    @database_sync_to_async
    def _use_powerup(self, powerup_type):
        costs = {"FOG_OF_WAR": 30, "TIME_FREEZE": 40}
        cost = costs.get(powerup_type)
        if not cost:
            return {"ok": False, "error": "Unknown power-up."}

        with transaction.atomic():
            battle = Battle.objects.get(id=self.battle_id)
            if battle.mode != "Blitz" or battle.status != "Active":
                return {"ok": False, "error": "Power-ups are only active in live Blitz matches."}

            participant = BattleParticipant.objects.select_for_update().get(
                battle=battle, user=self.user
            )
            if participant.powerups_used >= 2:
                return {"ok": False, "error": "Maximum 2 power-ups per Blitz match."}

            user = User.objects.select_for_update().get(id=self.user.id)
            if user.arena_coins < cost:
                return {"ok": False, "error": f"Need {cost} Arena Coins."}

            user.arena_coins -= cost
            user.save(update_fields=["arena_coins"])
            participant.powerups_used += 1
            participant.save(update_fields=["powerups_used"])
            return {"ok": True, "coins_left": user.arena_coins}