import asyncio
import json
import random
import time
import uuid
from dataclasses import dataclass, field
from typing import Any, Optional

from fastapi import WebSocket

from backend.database import get_conn, update_user_progress
from backend.services import quick_score_pronunciation


@dataclass
class ArenaPlayer:
    id: str
    nickname: str
    avatar_emoji: str
    token: str
    user_id: Optional[str] = None
    total_score: int = 0
    current_streak: int = 0
    mute_mode: bool = False
    connected: bool = True
    last_points: int = 0
    last_correct: Optional[bool] = None


@dataclass
class ArenaRoom:
    code: str
    host_token: str
    host_name: str
    deck_id: str
    deck_title: str
    source_lang: str
    target_lang: str
    questions: list[dict[str, Any]]
    status: str = "LOBBY"  # LOBBY | QUESTION_ACTIVE | QUESTION_RESULT | FINISHED
    current_index: int = -1
    question_started_at: float = 0.0
    answers: dict[str, dict[str, Any]] = field(default_factory=dict)  # player_id -> answer dict
    players: dict[str, ArenaPlayer] = field(default_factory=dict)
    host_sockets: list[WebSocket] = field(default_factory=list)
    player_sockets: dict[str, WebSocket] = field(default_factory=dict)
    timer_task: Optional[asyncio.Task] = None


class ArenaManager:
    def __init__(self) -> None:
        self.rooms: dict[str, ArenaRoom] = {}

    def _generate_pin(self) -> str:
        for _ in range(50):
            pin = str(random.randint(100000, 999999))
            if pin not in self.rooms:
                return pin
        return str(int(time.time()))[-6:]

    def create_room(
        self,
        deck_id: str,
        host_name: str = "房主",
        allow_speaking: bool = True,
        time_limit_override: Optional[int] = None,
    ) -> ArenaRoom:
        conn = get_conn()
        cur = conn.cursor()
        cur.execute("SELECT * FROM quiz_decks WHERE id = ?", (deck_id,))
        deck = cur.fetchone()
        if not deck:
            conn.close()
            raise ValueError("找不到指定的題組")

        cur.execute(
            "SELECT * FROM quiz_questions WHERE deck_id = ? ORDER BY sort_order ASC",
            (deck_id,),
        )
        rows = cur.fetchall()
        conn.close()
        if not rows:
            raise ValueError("此題組目前沒有題目")

        questions = []
        for r in rows:
            q_type = r["question_type"]
            if not allow_speaking and q_type == "speaking":
                q_type = "translation"
            options = json.loads(r["options_json"])
            random.shuffle(options)
            questions.append(
                {
                    "id": r["id"],
                    "questionType": q_type,
                    "promptText": r["prompt_text"],
                    "correctAnswer": r["correct_answer"],
                    "options": options,
                    "phonetic": r["phonetic"],
                    "timeLimitSec": time_limit_override or r["time_limit_sec"],
                }
            )

        code = self._generate_pin()
        room = ArenaRoom(
            code=code,
            host_token=str(uuid.uuid4()),
            host_name=host_name,
            deck_id=deck["id"],
            deck_title=deck["title"],
            source_lang=deck["source_lang"],
            target_lang=deck["target_lang"],
            questions=questions,
        )
        self.rooms[code] = room
        return room

    def get_room(self, code: str) -> Optional[ArenaRoom]:
        return self.rooms.get(code.strip())

    def join_room(
        self,
        code: str,
        nickname: str,
        avatar_emoji: str = "🦊",
        user_id: Optional[str] = None,
        mute_mode: bool = False,
    ) -> tuple[ArenaRoom, ArenaPlayer]:
        room = self.get_room(code)
        if not room:
            raise ValueError("找不到這個房號，請確認 6 位數 PIN 碼是否正確")
        if room.status == "FINISHED":
            raise ValueError("這場對戰已經結束了")
        if len(room.players) >= 30:
            raise ValueError("房間已達 30 人上限")

        clean_nick = nickname.strip()[:16] or f"玩家{len(room.players)+1}"
        player = ArenaPlayer(
            id=str(uuid.uuid4()),
            nickname=clean_nick,
            avatar_emoji=avatar_emoji or "🦊",
            token=str(uuid.uuid4()),
            user_id=user_id,
            mute_mode=mute_mode,
        )
        room.players[player.id] = player
        return room, player

    def _serialize_players(self, room: ArenaRoom) -> list[dict[str, Any]]:
        ordered = sorted(
            room.players.values(),
            key=lambda p: (-p.total_score, -p.current_streak, p.nickname),
        )
        return [
            {
                "id": p.id,
                "nickname": p.nickname,
                "avatarEmoji": p.avatar_emoji,
                "totalScore": p.total_score,
                "currentStreak": p.current_streak,
                "muteMode": p.mute_mode,
                "connected": p.connected,
                "lastPoints": p.last_points,
                "lastCorrect": p.last_correct,
            }
            for p in ordered
        ]

    def _public_question(self, room: ArenaRoom, include_answer: bool = False) -> Optional[dict[str, Any]]:
        if room.current_index < 0 or room.current_index >= len(room.questions):
            return None
        q = room.questions[room.current_index]
        data = {
            "id": q["id"],
            "index": room.current_index,
            "total": len(room.questions),
            "questionType": q["questionType"],
            "promptText": q["promptText"],
            "options": q["options"],
            "phonetic": q["phonetic"],
            "timeLimitSec": q["timeLimitSec"],
            "targetLang": room.target_lang,
            "sourceLang": room.source_lang,
        }
        if include_answer:
            data["correctAnswer"] = q["correctAnswer"]
        return data

    def snapshot(self, room: ArenaRoom) -> dict[str, Any]:
        include_answer = room.status in ("QUESTION_RESULT", "FINISHED")
        elapsed = max(0.0, time.time() - room.question_started_at) if room.status == "QUESTION_ACTIVE" else 0.0
        q_data = self._public_question(room, include_answer=include_answer)
        remaining = 0
        if q_data and room.status == "QUESTION_ACTIVE":
            remaining = max(0, int(round(q_data["timeLimitSec"] - elapsed)))

        option_counts: dict[str, int] = {}
        if include_answer and q_data:
            for opt in q_data["options"]:
                option_counts[opt] = 0
            for ans in room.answers.values():
                val = ans.get("submitted", "")
                if val in option_counts:
                    option_counts[val] += 1

        return {
            "type": "room_state",
            "roomCode": room.code,
            "deckTitle": room.deck_title,
            "hostName": room.host_name,
            "sourceLang": room.source_lang,
            "targetLang": room.target_lang,
            "status": room.status,
            "currentIndex": room.current_index,
            "totalQuestions": len(room.questions),
            "remainingSec": remaining,
            "answeredCount": len(room.answers),
            "playerCount": len(room.players),
            "players": self._serialize_players(room),
            "question": q_data,
            "optionCounts": option_counts,
        }

    async def broadcast(self, room: ArenaRoom, payload: Optional[dict[str, Any]] = None) -> None:
        message = payload or self.snapshot(room)
        raw = json.dumps(message, ensure_ascii=False)

        dead_hosts = []
        for ws in room.host_sockets:
            try:
                await ws.send_text(raw)
            except Exception:
                dead_hosts.append(ws)
        for ws in dead_hosts:
            if ws in room.host_sockets:
                room.host_sockets.remove(ws)

        dead_players = []
        for pid, ws in list(room.player_sockets.items()):
            try:
                await ws.send_text(raw)
            except Exception:
                dead_players.append(pid)
        for pid in dead_players:
            room.player_sockets.pop(pid, None)
            if pid in room.players:
                room.players[pid].connected = False

    def _cancel_timer(self, room: ArenaRoom) -> None:
        if room.timer_task and not room.timer_task.done():
            room.timer_task.cancel()
        room.timer_task = None

    async def _auto_reveal_after(self, room: ArenaRoom, index: int, seconds: int) -> None:
        try:
            await asyncio.sleep(seconds + 0.5)
            if room.status == "QUESTION_ACTIVE" and room.current_index == index:
                await self.reveal_question(room)
        except asyncio.CancelledError:
            return

    async def next_question(self, room: ArenaRoom) -> dict[str, Any]:
        self._cancel_timer(room)
        next_idx = room.current_index + 1
        if next_idx >= len(room.questions):
            room.status = "FINISHED"
            # Award XP to registered players
            for p in room.players.values():
                if p.user_id:
                    xp_gain = 15 + min(35, p.total_score // 150)
                    update_user_progress(p.user_id, xp_gain)
            await self.broadcast(room)
            return self.snapshot(room)

        room.current_index = next_idx
        room.status = "QUESTION_ACTIVE"
        room.question_started_at = time.time()
        room.answers = {}
        for p in room.players.values():
            p.last_points = 0
            p.last_correct = None

        limit_sec = room.questions[next_idx]["timeLimitSec"]
        room.timer_task = asyncio.create_task(self._auto_reveal_after(room, next_idx, limit_sec))
        await self.broadcast(room)
        return self.snapshot(room)

    async def submit_answer(
        self,
        room: ArenaRoom,
        player_id: str,
        player_token: str,
        answer_text: str,
        is_spoken: bool = False,
    ) -> dict[str, Any]:
        player = room.players.get(player_id)
        if not player or player.token != player_token:
            raise ValueError("玩家驗證失敗")
        if room.status != "QUESTION_ACTIVE":
            raise ValueError("目前非作答階段")
        if player_id in room.answers:
            return room.answers[player_id]

        q = room.questions[room.current_index]
        elapsed_ms = int(round((time.time() - room.question_started_at) * 1000))
        limit_ms = q["timeLimitSec"] * 1000

        if q["questionType"] == "speaking" and is_spoken:
            score_res = quick_score_pronunciation(q["correctAnswer"], answer_text, room.target_lang)
            is_correct = score_res["overallScore"] >= 65
        else:
            is_correct = answer_text.strip() == q["correctAnswer"].strip()

        if is_correct:
            speed_ratio = max(0.0, min(1.0, 1.0 - (elapsed_ms / max(limit_ms, 1))))
            base_score = 500 + round(500 * speed_ratio)
            player.current_streak += 1
            streak_bonus = min(player.current_streak, 5) * 50
            points = base_score + streak_bonus
            player.total_score += points
        else:
            player.current_streak = 0
            points = 0

        player.last_points = points
        player.last_correct = is_correct

        record = {
            "submitted": answer_text,
            "isCorrect": is_correct,
            "points": points,
            "responseTimeMs": elapsed_ms,
        }
        room.answers[player_id] = record

        # Auto-reveal if every connected player answered
        active_players = [p for p in room.players.values() if p.connected]
        if active_players and len(room.answers) >= len(active_players):
            await self.reveal_question(room)
        else:
            await self.broadcast(room)

        return record

    async def reveal_question(self, room: ArenaRoom) -> dict[str, Any]:
        self._cancel_timer(room)
        if room.status == "QUESTION_ACTIVE":
            room.status = "QUESTION_RESULT"
            for pid, p in room.players.items():
                if pid not in room.answers:
                    p.current_streak = 0
                    p.last_points = 0
                    p.last_correct = False
            await self.broadcast(room)
        return self.snapshot(room)


arena_manager = ArenaManager()
