import json
import sqlite3
import uuid
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any, Optional

DB_PATH = Path(__file__).resolve().parent.parent / "voxlingo.db"


def get_conn() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL;")
    conn.execute("PRAGMA foreign_keys=ON;")
    return conn


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def init_db() -> None:
    conn = get_conn()
    cur = conn.cursor()

    cur.executescript(
        """
        CREATE TABLE IF NOT EXISTS users (
            id TEXT PRIMARY KEY,
            email TEXT UNIQUE NOT NULL,
            display_name TEXT NOT NULL,
            avatar_emoji TEXT NOT NULL DEFAULT '🦊',
            native_lang TEXT NOT NULL DEFAULT 'zh-TW',
            xp INTEGER NOT NULL DEFAULT 0,
            streak_days INTEGER NOT NULL DEFAULT 1,
            last_active_date TEXT,
            created_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS translation_cache (
            cache_key TEXT PRIMARY KEY,
            source_lang TEXT NOT NULL,
            target_lang TEXT NOT NULL,
            source_text TEXT NOT NULL,
            translated_text TEXT NOT NULL,
            phonetic TEXT NOT NULL DEFAULT '',
            notes TEXT NOT NULL DEFAULT '',
            breakdown_json TEXT NOT NULL DEFAULT '[]',
            hit_count INTEGER NOT NULL DEFAULT 1,
            created_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS saved_phrases (
            id TEXT PRIMARY KEY,
            user_id TEXT NOT NULL,
            source_lang TEXT NOT NULL,
            target_lang TEXT NOT NULL,
            source_text TEXT NOT NULL,
            translated_text TEXT NOT NULL,
            phonetic TEXT NOT NULL DEFAULT '',
            notes TEXT NOT NULL DEFAULT '',
            breakdown_json TEXT NOT NULL DEFAULT '[]',
            distractors_json TEXT NOT NULL DEFAULT '[]',
            mastery_level INTEGER NOT NULL DEFAULT 0,
            last_practiced_at TEXT,
            created_at TEXT NOT NULL,
            FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
        );

        CREATE TABLE IF NOT EXISTS practice_logs (
            id TEXT PRIMARY KEY,
            user_id TEXT NOT NULL,
            phrase_id TEXT,
            mode TEXT NOT NULL,
            score INTEGER NOT NULL,
            feedback_json TEXT NOT NULL DEFAULT '{}',
            created_at TEXT NOT NULL,
            FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
        );

        CREATE TABLE IF NOT EXISTS quiz_decks (
            id TEXT PRIMARY KEY,
            creator_id TEXT,
            title TEXT NOT NULL,
            description TEXT NOT NULL DEFAULT '',
            source_lang TEXT NOT NULL,
            target_lang TEXT NOT NULL,
            is_system INTEGER NOT NULL DEFAULT 0,
            created_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS quiz_questions (
            id TEXT PRIMARY KEY,
            deck_id TEXT NOT NULL,
            question_type TEXT NOT NULL,
            prompt_text TEXT NOT NULL,
            correct_answer TEXT NOT NULL,
            options_json TEXT NOT NULL DEFAULT '[]',
            phonetic TEXT NOT NULL DEFAULT '',
            time_limit_sec INTEGER NOT NULL DEFAULT 15,
            sort_order INTEGER NOT NULL DEFAULT 0,
            FOREIGN KEY (deck_id) REFERENCES quiz_decks(id) ON DELETE CASCADE
        );
        """
    )
    conn.commit()
    seed_initial_data(conn)
    conn.close()


def seed_initial_data(conn: sqlite3.Connection) -> None:
    cur = conn.cursor()

    # Default demo learner account so user can try login/library immediately
    demo_id = "demo-user-001"
    cur.execute("SELECT id FROM users WHERE id = ?", (demo_id,))
    if not cur.fetchone():
        cur.execute(
            """
            INSERT INTO users (id, email, display_name, avatar_emoji, native_lang, xp, streak_days, last_active_date, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                demo_id,
                "demo@voxlingo.app",
                "旅人小譯",
                "🦊",
                "zh-TW",
                120,
                3,
                date.today().isoformat(),
                now_iso(),
            ),
        )

        starter_phrases = [
            (
                "zh-TW",
                "ja-JP",
                "請問這附近有推薦的拉麵店嗎？",
                "この近くにおすすめのラーメン屋はありますか？",
                "Kono chikaku ni osusume no rāmen-ya wa arimasu ka?",
                "「おすすめ」是推薦的意思，句尾用「ありますか」禮貌且自然。",
                [
                    {"term": "この近く", "reading": "このちかく", "meaning": "這附近"},
                    {"term": "おすすめ", "reading": "おすすめ", "meaning": "推薦"},
                    {"term": "ラーメン屋", "reading": "ラーメンや", "meaning": "拉麵店"},
                ],
                [
                    "ここはどこですか？",
                    "お会計をお願いします。",
                    "駅までどのくらいかかりますか？",
                ],
                2,
            ),
            (
                "zh-TW",
                "en-US",
                "不好意思，請問可以給我一杯冰美式嗎？",
                "Excuse me, could I get an iced Americano please?",
                "/ɪkˈskjuːz miː, kʊd aɪ ɡɛt ən aɪst əˌmɛrɪˈkɑːnoʊ pliːz/",
                "點餐用 Could I get ... please? 比 I want ... 更自然有禮貌。",
                [
                    {"term": "Could I get", "reading": "kʊd aɪ ɡɛt", "meaning": "我可以點...嗎"},
                    {"term": "iced Americano", "reading": "aɪst əˌmɛrɪˈkɑːnoʊ", "meaning": "冰美式咖啡"},
                ],
                [
                    "Where is the nearest subway station?",
                    "Can I pay by credit card?",
                    "What time does the museum close?",
                ],
                3,
            ),
            (
                "zh-TW",
                "ko-KR",
                "這個多少錢？可以刷卡嗎？",
                "이거 얼마예요? 카드 결제 되나요?",
                "Igeo eolmayeyo? Kadeu gyeolje doenayo?",
                "「되나요?」在韓國點餐或購物時非常萬用，表示「可以嗎？」。",
                [
                    {"term": "얼마예요", "reading": "eolmayeyo", "meaning": "多少錢"},
                    {"term": "카드 결제", "reading": "kadeu gyeolje", "meaning": "刷卡結帳"},
                    {"term": "되나요", "reading": "doenayo", "meaning": "可以嗎"},
                ],
                [
                    "화장실이 어디예요?",
                    "매운 음식 잘 못 먹어요.",
                    "감사합니다, 안녕히 계세요.",
                ],
                1,
            ),
            (
                "zh-TW",
                "es-ES",
                "很高興認識你，請問你叫什麼名字？",
                "Mucho gusto, ¿cómo te llamas?",
                "MU-cho GUS-to, KO-mo te YA-mas?",
                "西班牙語問句前後都要加問號（¿ ... ?），ll 發音接近 y。",
                [
                    {"term": "Mucho gusto", "reading": "mu-cho gus-to", "meaning": "很高興認識你"},
                    {"term": "¿cómo te llamas?", "reading": "ko-mo te ya-mas", "meaning": "你叫什麼名字"},
                ],
                [
                    "¿Dónde está la estación?",
                    "La cuenta, por favor.",
                    "No entiendo, ¿puedes repetir?",
                ],
                1,
            ),
        ]

        for src_l, tgt_l, src_t, tgt_t, pho, notes, bd, dist, mastery in starter_phrases:
            cur.execute(
                """
                INSERT INTO saved_phrases
                (id, user_id, source_lang, target_lang, source_text, translated_text, phonetic, notes, breakdown_json, distractors_json, mastery_level, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    str(uuid.uuid4()),
                    demo_id,
                    src_l,
                    tgt_l,
                    src_t,
                    tgt_t,
                    pho,
                    notes,
                    json.dumps(bd, ensure_ascii=False),
                    json.dumps(dist, ensure_ascii=False),
                    mastery,
                    now_iso(),
                ),
            )

    # Seed System Kahoot Decks
    cur.execute("SELECT COUNT(*) FROM quiz_decks WHERE is_system = 1")
    if cur.fetchone()[0] == 0:
        decks = [
            {
                "id": "deck-jp-travel",
                "title": "🇯🇵 日本旅遊生存搶答賽",
                "description": "餐廳點餐、問路、結帳必備日語，含聽力與口說挑戰！",
                "source_lang": "zh-TW",
                "target_lang": "ja-JP",
                "questions": [
                    {
                        "type": "translation",
                        "prompt": "「請問洗手間在哪裡？」的日文是？",
                        "correct": "トイレはどこですか？",
                        "options": [
                            "トイレはどこですか？",
                            "いくらですか？",
                            "おすすめは何ですか？",
                            "写真を撮ってもいいですか？",
                        ],
                        "phonetic": "Toire wa doko desu ka?",
                        "limit": 15,
                    },
                    {
                        "type": "listening",
                        "prompt": "お会計をお願いします。",
                        "correct": "麻煩幫我結帳。",
                        "options": [
                            "麻煩幫我結帳。",
                            "請給我菜單。",
                            "這附近有便利商店嗎？",
                            "請給我一杯冰水。",
                        ],
                        "phonetic": "Okaikei o onegaishimasu.",
                        "limit": 15,
                    },
                    {
                        "type": "speaking",
                        "prompt": "請唸出「謝謝你，非常好吃！」的日文",
                        "correct": "ありがとうございます、とても美味しいです",
                        "options": [
                            "ありがとうございます、とても美味しいです",
                            "すみません、もう一度お願いします",
                            "おはようございます、元気ですか",
                            "いってきます、また後で",
                        ],
                        "phonetic": "Arigatō gozaimasu, totemo oishii desu",
                        "limit": 18,
                    },
                    {
                        "type": "translation",
                        "prompt": "「不好意思，請再說一次」的日文是？",
                        "correct": "すみません、もう一度お願いします。",
                        "options": [
                            "すみません、もう一度お願いします。",
                            "大丈夫です、ありがとう。",
                            "ちょっと待ってください。",
                            "はじめまして、よろしくお願いします。",
                        ],
                        "phonetic": "Sumimasen, mō ichido onegaishimasu.",
                        "limit": 15,
                    },
                    {
                        "type": "listening",
                        "prompt": "駅までどのくらいかかりますか？",
                        "correct": "到車站大概要花多久時間？",
                        "options": [
                            "到車站大概要花多久時間？",
                            "這班電車有到新宿嗎？",
                            "請問車票在哪裡買？",
                            "這家店幾點關門？",
                        ],
                        "phonetic": "Eki made dono kurai kakarimasu ka?",
                        "limit": 15,
                    },
                ],
            },
            {
                "id": "deck-en-daily",
                "title": "🇺🇸 實用英語聽說閃電戰",
                "description": "點咖啡、機場海關與日常交流，測試你的英文反應速度！",
                "source_lang": "zh-TW",
                "target_lang": "en-US",
                "questions": [
                    {
                        "type": "translation",
                        "prompt": "「請問我可以刷卡嗎？」最自然的英文是？",
                        "correct": "Can I pay by credit card?",
                        "options": [
                            "Can I pay by credit card?",
                            "Where is my luggage?",
                            "How long is the flight?",
                            "Do you have a reservation?",
                        ],
                        "phonetic": "/kæn aɪ peɪ baɪ ˈkrɛdɪt kɑːrd/",
                        "limit": 15,
                    },
                    {
                        "type": "listening",
                        "prompt": "Could you speak a little slower, please?",
                        "correct": "請問你可以說慢一點嗎？",
                        "options": [
                            "請問你可以說慢一點嗎？",
                            "請問你可以幫我們拍張照嗎？",
                            "請問這班車有誤點嗎？",
                            "請問這裡有免費 Wi-Fi 嗎？",
                        ],
                        "phonetic": "/kʊd juː spiːk ə ˈlɪtl ˈsloʊər pliːz/",
                        "limit": 15,
                    },
                    {
                        "type": "speaking",
                        "prompt": "請用語音唸出「我想要一杯冰拿鐵外帶」",
                        "correct": "I would like an iced latte to go",
                        "options": [
                            "I would like an iced latte to go",
                            "I am looking for the train station",
                            "Nice to meet you today",
                            "Could I see the menu please",
                        ],
                        "phonetic": "/aɪ wʊd laɪk ən aɪst ˈlɑːteɪ tuː ɡoʊ/",
                        "limit": 18,
                    },
                    {
                        "type": "translation",
                        "prompt": "「不好意思，請問這班公車有到機場嗎？」",
                        "correct": "Excuse me, does this bus go to the airport?",
                        "options": [
                            "Excuse me, does this bus go to the airport?",
                            "Excuse me, what time is breakfast served?",
                            "Excuse me, how much is this souvenir?",
                            "Excuse me, can I check in early?",
                        ],
                        "phonetic": "/ɪkˈskjuːz miː, dʌz ðɪs bʌs ɡoʊ tuː ði ˈɛərpɔːrt/",
                        "limit": 15,
                    },
                ],
            },
            {
                "id": "deck-kr-daily",
                "title": "🇰🇷 韓語點餐與追星必備",
                "description": "首爾自由行與日常韓劇高頻句型大考驗！",
                "source_lang": "zh-TW",
                "target_lang": "ko-KR",
                "questions": [
                    {
                        "type": "translation",
                        "prompt": "「請不要太辣」的韓文是？",
                        "correct": "덜 맵게 해 주세요.",
                        "options": [
                            "덜 맵게 해 주세요.",
                            "물 좀 주세요.",
                            "계산해 주세요.",
                            "포장해 주세요.",
                        ],
                        "phonetic": "Deol maepge hae juseyo.",
                        "limit": 15,
                    },
                    {
                        "type": "listening",
                        "prompt": "이거 얼마예요?",
                        "correct": "這個多少錢？",
                        "options": [
                            "這個多少錢？",
                            "這個可以試穿嗎？",
                            "請問有中文菜單嗎？",
                            "洗手間在哪裡？",
                        ],
                        "phonetic": "Igeo eolmayeyo?",
                        "limit": 15,
                    },
                    {
                        "type": "speaking",
                        "prompt": "請唸出「謝謝，我吃飽了（很好吃）」",
                        "correct": "잘 먹었습니다 감사합니다",
                        "options": [
                            "잘 먹었습니다 감사합니다",
                            "안녕하세요 반갑습니다",
                            "죄송합니다 잠시만요",
                            "여기 메뉴판 주세요",
                        ],
                        "phonetic": "Jal meogeotseumnida gamsahamnida",
                        "limit": 18,
                    },
                ],
            },
            {
                "id": "deck-es-basic",
                "title": "🇪🇸 西班牙語熱情入門賽",
                "description": "快速掌握最實用的西班牙語問候與旅遊短句！",
                "source_lang": "zh-TW",
                "target_lang": "es-ES",
                "questions": [
                    {
                        "type": "translation",
                        "prompt": "「請問帳單（結帳）」的西班牙文是？",
                        "correct": "La cuenta, por favor.",
                        "options": [
                            "La cuenta, por favor.",
                            "Muchas gracias.",
                            "Hasta mañana.",
                            "Buenos días.",
                        ],
                        "phonetic": "La KWEN-ta, por fa-VOR.",
                        "limit": 15,
                    },
                    {
                        "type": "listening",
                        "prompt": "¿Dónde está la estación de tren?",
                        "correct": "請問火車站在哪裡？",
                        "options": [
                            "請問火車站在哪裡？",
                            "請問現在幾點了？",
                            "請問你從哪裡來？",
                            "請問這裡有藥局嗎？",
                        ],
                        "phonetic": "DON-de es-TA la es-ta-SYON de tren?",
                        "limit": 15,
                    },
                    {
                        "type": "speaking",
                        "prompt": "請唸出「早安，很高興認識你」",
                        "correct": "Buenos días mucho gusto",
                        "options": [
                            "Buenos días mucho gusto",
                            "Buenas noches hasta luego",
                            "No hablo español muy bien",
                            "Una mesa para dos personas",
                        ],
                        "phonetic": "BWE-nos DEE-as MU-cho GUS-to",
                        "limit": 18,
                    },
                ],
            },
        ]

        for deck in decks:
            cur.execute(
                """
                INSERT INTO quiz_decks (id, creator_id, title, description, source_lang, target_lang, is_system, created_at)
                VALUES (?, NULL, ?, ?, ?, ?, 1, ?)
                """,
                (
                    deck["id"],
                    deck["title"],
                    deck["description"],
                    deck["source_lang"],
                    deck["target_lang"],
                    now_iso(),
                ),
            )
            for idx, q in enumerate(deck["questions"]):
                cur.execute(
                    """
                    INSERT INTO quiz_questions
                    (id, deck_id, question_type, prompt_text, correct_answer, options_json, phonetic, time_limit_sec, sort_order)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        str(uuid.uuid4()),
                        deck["id"],
                        q["type"],
                        q["prompt"],
                        q["correct"],
                        json.dumps(q["options"], ensure_ascii=False),
                        q["phonetic"],
                        q["limit"],
                        idx,
                    ),
                )

    conn.commit()


def update_user_progress(user_id: str, xp_gain: int) -> Optional[dict[str, Any]]:
    conn = get_conn()
    cur = conn.cursor()
    cur.execute("SELECT * FROM users WHERE id = ?", (user_id,))
    row = cur.fetchone()
    if not row:
        conn.close()
        return None

    today = date.today().isoformat()
    last_active = row["last_active_date"]
    streak = row["streak_days"]
    if last_active != today:
        if last_active:
            try:
                delta = (date.today() - date.fromisoformat(last_active)).days
                streak = streak + 1 if delta == 1 else 1
            except ValueError:
                streak = 1
        else:
            streak = 1

    new_xp = row["xp"] + max(0, xp_gain)
    cur.execute(
        "UPDATE users SET xp = ?, streak_days = ?, last_active_date = ? WHERE id = ?",
        (new_xp, streak, today, user_id),
    )
    conn.commit()
    cur.execute("SELECT * FROM users WHERE id = ?", (user_id,))
    updated = dict(cur.fetchone())
    conn.close()
    return updated
