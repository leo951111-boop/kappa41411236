import json
import os
import socket
import uuid
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Optional

from dotenv import load_dotenv
from fastapi import FastAPI, File, Form, HTTPException, UploadFile, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from backend.arena import arena_manager
from backend.database import get_conn, init_db, now_iso, update_user_progress
from backend.services import (
    LANGUAGES,
    build_distractors,
    evaluate_speech_with_gemini,
    quick_score_pronunciation,
    translate_text,
)

load_dotenv()

ROOT_DIR = Path(__file__).resolve().parent
STATIC_DIR = ROOT_DIR / "static"


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db()
    yield


app = FastAPI(title="VoxLingo API", version="1.0.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


def get_local_lan_ip() -> str:
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except Exception:
        return "127.0.0.1"


# ---------- Pydantic Schemas ----------
class AuthRequest(BaseModel):
    email: str
    displayName: Optional[str] = None
    avatarEmoji: str = "🦊"


class TranslateRequest(BaseModel):
    text: str
    sourceLang: str = "zh-TW"
    targetLang: str = "ja-JP"


class QuickEvalRequest(BaseModel):
    expectedText: str
    spokenText: str
    targetLang: str


class SavePhraseRequest(BaseModel):
    userId: str
    sourceLang: str
    targetLang: str
    sourceText: str
    translatedText: str
    phonetic: str = ""
    notes: str = ""
    breakdown: list[dict] = []
    distractors: list[str] = []


class PracticeSubmitRequest(BaseModel):
    userId: str
    phraseId: Optional[str] = None
    mode: str = "speaking"
    score: int
    feedback: dict = {}


class CreateDeckFromPhrasesRequest(BaseModel):
    userId: str
    title: str
    phraseIds: list[str]


class CreateRoomRequest(BaseModel):
    deckId: str
    hostName: str = "房主"
    allowSpeaking: bool = True
    timeLimitSec: Optional[int] = None


class JoinRoomRequest(BaseModel):
    nickname: str
    avatarEmoji: str = "🦊"
    userId: Optional[str] = None
    muteMode: bool = False


class HostActionRequest(BaseModel):
    hostToken: str


class SubmitAnswerRequest(BaseModel):
    playerId: str
    playerToken: str
    answerText: str
    isSpoken: bool = False


# ---------- General / Health ----------
@app.get("/api/health")
def health():
    return {
        "status": "ok",
        "geminiEnabled": bool(os.getenv("GEMINI_API_KEY", "").strip()),
        "lanIp": get_local_lan_ip(),
        "port": int(os.getenv("PORT", "8787")),
    }


@app.get("/api/languages")
def list_languages():
    return {"languages": LANGUAGES}


# ---------- Hybrid Auth ----------
@app.post("/api/auth/login")
def login_or_register(req: AuthRequest):
    email = req.email.strip().lower()
    if not email or "@" not in email:
        raise HTTPException(status_code=400, detail="請輸入有效的 Email")

    conn = get_conn()
    cur = conn.cursor()
    cur.execute("SELECT * FROM users WHERE email = ?", (email,))
    row = cur.fetchone()
    if row:
        user = dict(row)
    else:
        uid = str(uuid.uuid4())
        name = (req.displayName or email.split("@")[0]).strip()[:20] or "學習者"
        cur.execute(
            """
            INSERT INTO users (id, email, display_name, avatar_emoji, native_lang, xp, streak_days, created_at)
            VALUES (?, ?, ?, ?, 'zh-TW', 0, 1, ?)
            """,
            (uid, email, name, req.avatarEmoji or "🦊", now_iso()),
        )
        conn.commit()
        cur.execute("SELECT * FROM users WHERE id = ?", (uid,))
        user = dict(cur.fetchone())
    conn.close()
    return {"user": user}


@app.get("/api/users/{user_id}")
def get_user(user_id: str):
    conn = get_conn()
    cur = conn.cursor()
    cur.execute("SELECT * FROM users WHERE id = ?", (user_id,))
    row = cur.fetchone()
    conn.close()
    if not row:
        raise HTTPException(status_code=404, detail="找不到使用者")
    return {"user": dict(row)}


# ---------- FR-01: Voice & Text Translation ----------
@app.post("/api/translate")
async def api_translate(req: TranslateRequest):
    if not req.text.strip():
        raise HTTPException(status_code=400, detail="請輸入或說出要翻譯的內容")
    return await translate_text(req.text, req.sourceLang, req.targetLang)


# ---------- FR-03: Dual-Track Pronunciation Scoring ----------
@app.post("/api/speech-eval/quick")
def api_quick_eval(req: QuickEvalRequest):
    return quick_score_pronunciation(req.expectedText, req.spokenText, req.targetLang)


@app.post("/api/speech-eval")
async def api_speech_eval(
    expectedText: str = Form(...),
    targetLang: str = Form(...),
    transcript: str = Form(""),
    audio: Optional[UploadFile] = File(None),
):
    audio_bytes = b""
    mime = "audio/webm"
    if audio:
        audio_bytes = await audio.read()
        mime = audio.content_type or "audio/webm"
        if len(audio_bytes) > 2 * 1024 * 1024:
            raise HTTPException(status_code=400, detail="音訊檔案過大，請錄製 12 秒以內的句子")

    return await evaluate_speech_with_gemini(
        audio_bytes=audio_bytes,
        mime_type=mime,
        expected_text=expectedText,
        target_lang=targetLang,
        fallback_transcript=transcript,
    )


# ---------- FR-02: Translate-to-Learn Phrase Library ----------
@app.get("/api/phrases")
def list_phrases(userId: str, targetLang: Optional[str] = None):
    conn = get_conn()
    cur = conn.cursor()
    if targetLang:
        cur.execute(
            "SELECT * FROM saved_phrases WHERE user_id = ? AND target_lang = ? ORDER BY created_at DESC",
            (userId, targetLang),
        )
    else:
        cur.execute(
            "SELECT * FROM saved_phrases WHERE user_id = ? ORDER BY created_at DESC",
            (userId,),
        )
    rows = cur.fetchall()
    conn.close()

    phrases = []
    for r in rows:
        phrases.append(
            {
                "id": r["id"],
                "userId": r["user_id"],
                "sourceLang": r["source_lang"],
                "targetLang": r["target_lang"],
                "sourceText": r["source_text"],
                "translatedText": r["translated_text"],
                "phonetic": r["phonetic"],
                "notes": r["notes"],
                "breakdown": json.loads(r["breakdown_json"]),
                "distractors": json.loads(r["distractors_json"]),
                "masteryLevel": r["mastery_level"],
                "lastPracticedAt": r["last_practiced_at"],
                "createdAt": r["created_at"],
            }
        )
    return {"phrases": phrases}


@app.post("/api/phrases")
def save_phrase(req: SavePhraseRequest):
    conn = get_conn()
    cur = conn.cursor()
    cur.execute("SELECT id FROM users WHERE id = ?", (req.userId,))
    if not cur.fetchone():
        conn.close()
        raise HTTPException(status_code=404, detail="請先登入帳號後再收藏句庫")

    # Prevent exact duplicate
    cur.execute(
        """
        SELECT id FROM saved_phrases
        WHERE user_id = ? AND source_lang = ? AND target_lang = ? AND source_text = ?
        """,
        (req.userId, req.sourceLang, req.targetLang, req.sourceText.strip()),
    )
    existing = cur.fetchone()
    if existing:
        conn.close()
        return {"id": existing["id"], "duplicate": True, "xpAwarded": 0}

    distractors = req.distractors if len(req.distractors) >= 3 else build_distractors(req.translatedText, req.targetLang)
    pid = str(uuid.uuid4())
    cur.execute(
        """
        INSERT INTO saved_phrases
        (id, user_id, source_lang, target_lang, source_text, translated_text, phonetic, notes, breakdown_json, distractors_json, mastery_level, created_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0, ?)
        """,
        (
            pid,
            req.userId,
            req.sourceLang,
            req.targetLang,
            req.sourceText.strip(),
            req.translatedText.strip(),
            req.phonetic,
            req.notes,
            json.dumps(req.breakdown, ensure_ascii=False),
            json.dumps(distractors, ensure_ascii=False),
            now_iso(),
        ),
    )
    conn.commit()
    conn.close()
    user = update_user_progress(req.userId, 5)
    return {"id": pid, "duplicate": False, "xpAwarded": 5, "user": user}


@app.delete("/api/phrases/{phrase_id}")
def delete_phrase(phrase_id: str, userId: str):
    conn = get_conn()
    cur = conn.cursor()
    cur.execute("DELETE FROM saved_phrases WHERE id = ? AND user_id = ?", (phrase_id, userId))
    conn.commit()
    deleted = cur.rowcount
    conn.close()
    if not deleted:
        raise HTTPException(status_code=404, detail="找不到該收藏句子")
    return {"deleted": True}


# ---------- FR-04: Practice Submission & Gamification ----------
@app.post("/api/practice/submit")
def submit_practice(req: PracticeSubmitRequest):
    conn = get_conn()
    cur = conn.cursor()
    cur.execute(
        """
        INSERT INTO practice_logs (id, user_id, phrase_id, mode, score, feedback_json, created_at)
        VALUES (?, ?, ?, ?, ?, ?, ?)
        """,
        (
            str(uuid.uuid4()),
            req.userId,
            req.phraseId,
            req.mode,
            req.score,
            json.dumps(req.feedback, ensure_ascii=False),
            now_iso(),
        ),
    )

    if req.phraseId:
        cur.execute("SELECT mastery_level FROM saved_phrases WHERE id = ? AND user_id = ?", (req.phraseId, req.userId))
        prow = cur.fetchone()
        if prow:
            lvl = prow["mastery_level"]
            if req.score >= 75:
                lvl = min(5, lvl + 1)
            elif req.score < 50:
                lvl = max(0, lvl - 1)
            cur.execute(
                "UPDATE saved_phrases SET mastery_level = ?, last_practiced_at = ? WHERE id = ?",
                (lvl, now_iso(), req.phraseId),
            )

    conn.commit()
    conn.close()

    xp_gain = 15 + (10 if req.score >= 85 else 0)
    user = update_user_progress(req.userId, xp_gain)
    return {"xpAwarded": xp_gain, "user": user}


# ---------- Decks & FR-05: Kahoot Live Arena ----------
@app.get("/api/decks")
def list_decks(userId: Optional[str] = None):
    conn = get_conn()
    cur = conn.cursor()
    if userId:
        cur.execute(
            """
            SELECT d.*, (SELECT COUNT(*) FROM quiz_questions q WHERE q.deck_id = d.id) AS q_count
            FROM quiz_decks d
            WHERE d.is_system = 1 OR d.creator_id = ?
            ORDER BY d.is_system DESC, d.created_at DESC
            """,
            (userId,),
        )
    else:
        cur.execute(
            """
            SELECT d.*, (SELECT COUNT(*) FROM quiz_questions q WHERE q.deck_id = d.id) AS q_count
            FROM quiz_decks d
            WHERE d.is_system = 1
            ORDER BY d.created_at ASC
            """
        )
    rows = [dict(r) for r in cur.fetchall()]
    conn.close()
    return {"decks": rows}


@app.post("/api/decks/from-phrases")
def create_deck_from_phrases(req: CreateDeckFromPhrasesRequest):
    if not req.phraseIds:
        raise HTTPException(status_code=400, detail="請至少選擇 1 個收藏句子")

    conn = get_conn()
    cur = conn.cursor()
    placeholders = ",".join("?" for _ in req.phraseIds)
    cur.execute(
        f"SELECT * FROM saved_phrases WHERE user_id = ? AND id IN ({placeholders})",
        [req.userId, *req.phraseIds],
    )
    phrases = cur.fetchall()
    if not phrases:
        conn.close()
        raise HTTPException(status_code=404, detail="找不到選取的收藏句子")

    deck_id = f"deck-{uuid.uuid4().hex[:8]}"
    first = phrases[0]
    cur.execute(
        """
        INSERT INTO quiz_decks (id, creator_id, title, description, source_lang, target_lang, is_system, created_at)
        VALUES (?, ?, ?, ?, ?, ?, 0, ?)
        """,
        (
            deck_id,
            req.userId,
            req.title.strip() or "我的個人翻譯對戰組",
            f"由個人收藏句庫自動生成（共 {len(phrases)} 題）",
            first["source_lang"],
            first["target_lang"],
            now_iso(),
        ),
    )

    q_types = ["translation", "listening", "speaking"]
    for idx, p in enumerate(phrases):
        q_type = q_types[idx % len(q_types)]
        distractors = json.loads(p["distractors_json"])
        if len(distractors) < 3:
            distractors = build_distractors(p["translated_text"], p["target_lang"])

        if q_type == "listening":
            prompt = p["translated_text"]
            correct = p["source_text"]
            # Build source-language distractors for listening
            src_dist = build_distractors(correct, p["source_lang"])
            options = [correct] + src_dist[:3]
        else:
            prompt = (
                f"請唸出「{p['source_text']}」的目標外語"
                if q_type == "speaking"
                else f"「{p['source_text']}」的正確翻譯是？"
            )
            correct = p["translated_text"]
            options = [correct] + distractors[:3]

        cur.execute(
            """
            INSERT INTO quiz_questions
            (id, deck_id, question_type, prompt_text, correct_answer, options_json, phonetic, time_limit_sec, sort_order)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                str(uuid.uuid4()),
                deck_id,
                q_type,
                prompt,
                correct,
                json.dumps(options, ensure_ascii=False),
                p["phonetic"],
                18 if q_type == "speaking" else 15,
                idx,
            ),
        )

    conn.commit()
    conn.close()
    return {"deckId": deck_id, "questionCount": len(phrases)}


@app.post("/api/rooms")
def create_room(req: CreateRoomRequest):
    try:
        room = arena_manager.create_room(
            deck_id=req.deckId,
            host_name=req.hostName,
            allow_speaking=req.allowSpeaking,
            time_limit_override=req.timeLimitSec,
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    return {
        "roomCode": room.code,
        "hostToken": room.host_token,
        "snapshot": arena_manager.snapshot(room),
    }


@app.get("/api/rooms/{code}")
def get_room_state(code: str):
    room = arena_manager.get_room(code)
    if not room:
        raise HTTPException(status_code=404, detail="找不到這個對戰房間")
    return arena_manager.snapshot(room)


@app.post("/api/rooms/{code}/join")
async def join_room(code: str, req: JoinRoomRequest):
    try:
        room, player = arena_manager.join_room(
            code=code,
            nickname=req.nickname,
            avatar_emoji=req.avatarEmoji,
            user_id=req.userId,
            mute_mode=req.muteMode,
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    await arena_manager.broadcast(room)
    return {
        "roomCode": room.code,
        "playerId": player.id,
        "playerToken": player.token,
        "nickname": player.nickname,
        "avatarEmoji": player.avatar_emoji,
        "snapshot": arena_manager.snapshot(room),
    }


@app.post("/api/rooms/{code}/next")
async def room_next(code: str, req: HostActionRequest):
    room = arena_manager.get_room(code)
    if not room or room.host_token != req.hostToken:
        raise HTTPException(status_code=403, detail="僅房主可操作推進題目")
    return await arena_manager.next_question(room)


@app.post("/api/rooms/{code}/reveal")
async def room_reveal(code: str, req: HostActionRequest):
    room = arena_manager.get_room(code)
    if not room or room.host_token != req.hostToken:
        raise HTTPException(status_code=403, detail="僅房主可公佈答案")
    return await arena_manager.reveal_question(room)


@app.post("/api/rooms/{code}/answer")
async def room_answer(code: str, req: SubmitAnswerRequest):
    room = arena_manager.get_room(code)
    if not room:
        raise HTTPException(status_code=404, detail="找不到房間")
    try:
        result = await arena_manager.submit_answer(
            room=room,
            player_id=req.playerId,
            player_token=req.playerToken,
            answer_text=req.answerText,
            is_spoken=req.isSpoken,
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    return result


@app.websocket("/ws/rooms/{code}")
async def ws_room(websocket: WebSocket, code: str, role: str = "player", playerId: str = ""):
    room = arena_manager.get_room(code)
    if not room:
        await websocket.close(code=4004)
        return

    await websocket.accept()
    if role == "host":
        room.host_sockets.append(websocket)
    elif playerId and playerId in room.players:
        room.player_sockets[playerId] = websocket
        room.players[playerId].connected = True

    await websocket.send_text(json.dumps(arena_manager.snapshot(room), ensure_ascii=False))
    await arena_manager.broadcast(room)

    try:
        while True:
            msg = await websocket.receive_text()
            if msg == "ping":
                await websocket.send_text(json.dumps({"type": "pong"}))
    except WebSocketDisconnect:
        if role == "host" and websocket in room.host_sockets:
            room.host_sockets.remove(websocket)
        elif playerId and room.player_sockets.get(playerId) is websocket:
            room.player_sockets.pop(playerId, None)
            if playerId in room.players:
                room.players[playerId].connected = False
                await arena_manager.broadcast(room)


# ---------- Static PWA Frontend ----------
if STATIC_DIR.exists():
    app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")


@app.get("/manifest.json")
def manifest():
    return FileResponse(STATIC_DIR / "manifest.json")


@app.get("/sw.js")
def service_worker():
    return FileResponse(STATIC_DIR / "sw.js", media_type="application/javascript")


@app.get("/")
def index():
    return FileResponse(STATIC_DIR / "index.html")


if __name__ == "__main__":
    import uvicorn

    host = os.getenv("HOST", "0.0.0.0")
    port = int(os.getenv("PORT", "8787"))

    # Verify socket bind permission; fall back to 127.0.0.1 if Windows blocks 0.0.0.0
    test_sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        test_sock.bind((host, port))
        test_sock.close()
    except OSError:
        test_sock.close()
        host = "127.0.0.1"

    print(f"\n🚀 VoxLingo 正在啟動：http://localhost:{port}")
    if host == "0.0.0.0":
        print(f"📱 同 Wi-Fi 手機連線：http://{get_local_lan_ip()}:{port}\n")
    uvicorn.run("app:app", host=host, port=port, reload=False)
