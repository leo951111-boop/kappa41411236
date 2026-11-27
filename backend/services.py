import base64
import hashlib
import json
import os
import random
import re
from typing import Any, Optional

import httpx

from backend.database import get_conn, now_iso

LANGUAGES = [
    {"code": "zh-TW", "name": "繁體中文", "short": "中文", "flag": "🇹🇼", "mymemory": "zh-TW"},
    {"code": "en-US", "name": "英文（美式）", "short": "英文", "flag": "🇺🇸", "mymemory": "en-US"},
    {"code": "ja-JP", "name": "日文", "short": "日文", "flag": "🇯🇵", "mymemory": "ja-JP"},
    {"code": "ko-KR", "name": "韓文", "short": "韓文", "flag": "🇰🇷", "mymemory": "ko-KR"},
    {"code": "es-ES", "name": "西班牙文", "short": "西文", "flag": "🇪🇸", "mymemory": "es-ES"},
]

LANG_MAP = {item["code"]: item for item in LANGUAGES}

# Fallback distractor pools per target language when generating quizzes without Gemini
DISTRACTOR_POOLS: dict[str, list[str]] = {
    "zh-TW": [
        "不好意思，請問洗手間在哪裡？",
        "這個可以刷卡嗎？",
        "請再說一次，謝謝。",
        "我想點一杯冰拿鐵。",
        "到車站大概要多久？",
        "很高興認識你！",
    ],
    "en-US": [
        "Excuse me, where is the nearest train station?",
        "Could I get the check, please?",
        "Nice to meet you, how have you been?",
        "Could you speak a little slower, please?",
        "Can I pay by credit card here?",
        "What time does the museum close today?",
    ],
    "ja-JP": [
        "すみません、駅はどこですか？",
        "お会計をお願いします。",
        "もう一度ゆっくりお願いします。",
        "これ、いくらですか？",
        "はじめまして、よろしくお願いします。",
        "おすすめは何ですか？",
    ],
    "ko-KR": [
        "죄송하지만 화장실이 어디예요?",
        "이거 얼마예요? 카드 되나요?",
        "다시 한 번 말씀해 주세요.",
        "메뉴판 좀 주세요.",
        "만나서 반갑습니다!",
        "물 좀 주시겠어요?",
    ],
    "es-ES": [
        "Disculpa, ¿dónde está el baño?",
        "La cuenta, por favor.",
        "¿Puedes repetir más despacio?",
        "¿Cuánto cuesta esto?",
        "Mucho gusto en conocerte.",
        "Quisiera un café con hielo, por favor.",
    ],
}


def make_cache_key(source_lang: str, target_lang: str, text: str) -> str:
    normalized = re.sub(r"\s+", " ", text.strip().lower())
    raw = f"{source_lang}|{target_lang}|{normalized}"
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def _extract_json_block(raw_text: str) -> Optional[dict[str, Any]]:
    cleaned = raw_text.strip()
    if cleaned.startswith("```"):
        cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned)
        cleaned = re.sub(r"\s*```$", "", cleaned)
    try:
        return json.loads(cleaned)
    except json.JSONDecodeError:
        match = re.search(r"\{.*\}", cleaned, re.DOTALL)
        if match:
            try:
                return json.loads(match.group(0))
            except json.JSONDecodeError:
                return None
    return None


async def call_gemini_translate(
    text: str, source_lang: str, target_lang: str
) -> Optional[dict[str, Any]]:
    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    if not api_key:
        return None

    model = os.getenv("GEMINI_MODEL", "gemini-2.5-flash").strip() or "gemini-2.5-flash"
    src_name = LANG_MAP.get(source_lang, {}).get("name", source_lang)
    tgt_name = LANG_MAP.get(target_lang, {}).get("name", target_lang)

    prompt = f"""你是專業多國語言老師與口譯員。請將以下句子從「{src_name} ({source_lang})」自然且精準地翻譯成「{tgt_name} ({target_lang})」，並回傳純 JSON（不要任何額外文字）：
原文：{text}

請嚴格遵守以下 JSON 格式：
{{
  "translatedText": "最自然道地的目標語言譯文",
  "phonetic": "目標語言讀音標注（日文請附假名與羅馬音、韓文附羅馬音、英文附簡明音標、西文附重音提示；若目標是繁體中文可留空字串）",
  "notes": "用繁體中文寫 1 句簡短實用的文法或語氣提示（40 字內）",
  "breakdown": [
    {{"term": "譯文重點詞彙1", "reading": "讀音", "meaning": "繁體中文解釋"}},
    {{"term": "譯文重點詞彙2", "reading": "讀音", "meaning": "繁體中文解釋"}}
  ],
  "distractors": [
    "3個同目標語言、語意明顯不同但長度相近的測驗干擾選項（不含正解）"
  ]
}}"""

    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={api_key}"
    payload = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {
            "temperature": 0.2,
            "responseMimeType": "application/json",
        },
    }

    try:
        async with httpx.AsyncClient(timeout=15.0) as client:
            resp = await client.post(url, json=payload)
            if resp.status_code != 200:
                return None
            data = resp.json()
            text_out = data["candidates"][0]["content"]["parts"][0]["text"]
            parsed = _extract_json_block(text_out)
            if parsed and parsed.get("translatedText"):
                return {
                    "translatedText": str(parsed["translatedText"]).strip(),
                    "phonetic": str(parsed.get("phonetic", "")).strip(),
                    "notes": str(parsed.get("notes", "")).strip(),
                    "breakdown": parsed.get("breakdown", [])[:5],
                    "distractors": parsed.get("distractors", [])[:3],
                    "engine": f"gemini ({model})",
                }
    except Exception:
        return None
    return None


async def call_mymemory_translate(
    text: str, source_lang: str, target_lang: str
) -> Optional[str]:
    src_code = LANG_MAP.get(source_lang, {}).get("mymemory", source_lang)
    tgt_code = LANG_MAP.get(target_lang, {}).get("mymemory", target_lang)
    url = "https://api.mymemory.translated.net/get"
    params = {"q": text, "langpair": f"{src_code}|{tgt_code}"}
    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.get(url, params=params)
            if resp.status_code != 200:
                return None
            data = resp.json()
            translated = data.get("responseData", {}).get("translatedText")
            if translated and not translated.upper().startswith("MYMEMORY WARNING"):
                return translated.strip()
    except Exception:
        return None
    return None


def build_fallback_breakdown(translated_text: str, target_lang: str) -> list[dict[str, str]]:
    if target_lang in ("en-US", "es-ES"):
        tokens = [
            re.sub(r"[^\w'áéíóúñÁÉÍÓÚÑ]", "", w)
            for w in translated_text.split()
        ]
        tokens = [t for t in tokens if len(t) >= 2]
        seen: list[str] = []
        for t in tokens:
            if t.lower() not in [s.lower() for s in seen]:
                seen.append(t)
        return [{"term": t, "reading": t.lower(), "meaning": "重點詞彙"} for t in seen[:4]]
    else:
        chunks = [c.strip() for c in re.split(r"[，。？！、\s,?!.]+", translated_text) if c.strip()]
        return [{"term": c, "reading": "", "meaning": "句段重點"} for c in chunks[:3]]


def build_distractors(correct: str, target_lang: str) -> list[str]:
    pool = [p for p in DISTRACTOR_POOLS.get(target_lang, DISTRACTOR_POOLS["en-US"]) if p != correct]
    random.shuffle(pool)
    return pool[:3]


async def translate_text(
    text: str, source_lang: str, target_lang: str
) -> dict[str, Any]:
    cleaned = text.strip()
    if not cleaned:
        return {
            "cached": False,
            "translatedText": "",
            "phonetic": "",
            "notes": "",
            "breakdown": [],
            "distractors": [],
            "engine": "empty",
        }

    if source_lang == target_lang:
        return {
            "cached": True,
            "translatedText": cleaned,
            "phonetic": "",
            "notes": "來源語言與目標語言相同。",
            "breakdown": build_fallback_breakdown(cleaned, target_lang),
            "distractors": build_distractors(cleaned, target_lang),
            "engine": "passthrough",
        }

    cache_key = make_cache_key(source_lang, target_lang, cleaned)
    conn = get_conn()
    cur = conn.cursor()
    cur.execute("SELECT * FROM translation_cache WHERE cache_key = ?", (cache_key,))
    cached_row = cur.fetchone()
    if cached_row:
        cur.execute(
            "UPDATE translation_cache SET hit_count = hit_count + 1 WHERE cache_key = ?",
            (cache_key,),
        )
        conn.commit()
        conn.close()
        translated = cached_row["translated_text"]
        return {
            "cached": True,
            "translatedText": translated,
            "phonetic": cached_row["phonetic"],
            "notes": cached_row["notes"],
            "breakdown": json.loads(cached_row["breakdown_json"]),
            "distractors": build_distractors(translated, target_lang),
            "engine": "sqlite-cache",
        }

    # 1) Try Gemini API first if configured
    result = await call_gemini_translate(cleaned, source_lang, target_lang)

    # 2) Free MyMemory fallback
    if not result:
        mm_text = await call_mymemory_translate(cleaned, source_lang, target_lang)
        if mm_text:
            result = {
                "translatedText": mm_text,
                "phonetic": "",
                "notes": "已透過免費翻譯引擎轉換（點擊喇叭可聆聽 0.75x 慢速跟讀；填入免費 Gemini API Key 可解鎖完整文法解析）。",
                "breakdown": build_fallback_breakdown(mm_text, target_lang),
                "distractors": build_distractors(mm_text, target_lang),
                "engine": "mymemory-free",
            }
        else:
            result = {
                "translatedText": cleaned,
                "phonetic": "",
                "notes": "目前無法連線外部翻譯服務，已保留原文供測試。",
                "breakdown": [],
                "distractors": build_distractors(cleaned, target_lang),
                "engine": "offline-fallback",
            }

    # Save to cache when translation succeeded
    if result["engine"] != "offline-fallback":
        cur.execute(
            """
            INSERT OR REPLACE INTO translation_cache
            (cache_key, source_lang, target_lang, source_text, translated_text, phonetic, notes, breakdown_json, hit_count, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, 1, ?)
            """,
            (
                cache_key,
                source_lang,
                target_lang,
                cleaned,
                result["translatedText"],
                result["phonetic"],
                result["notes"],
                json.dumps(result["breakdown"], ensure_ascii=False),
                now_iso(),
            ),
        )
        conn.commit()
    conn.close()

    result["cached"] = False
    return result


def normalize_for_scoring(text: str, lang: str) -> str:
    s = text.strip().lower()
    # Expand common English contractions
    if lang == "en-US":
        replacements = {
            "don't": "do not",
            "can't": "cannot",
            "won't": "will not",
            "i'm": "i am",
            "i'd": "i would",
            "it's": "it is",
            "you're": "you are",
            "we're": "we are",
            "that's": "that is",
        }
        for k, v in replacements.items():
            s = s.replace(k, v)
    if lang == "es-ES":
        trans = str.maketrans("áéíóúüñ", "aeiounn")
        s = s.translate(trans)
    # Strip punctuation
    s = re.sub(r"[^\w\s\u3040-\u30ff\u4e00-\u9fff\uac00-\ud7af]", "", s)
    if lang in ("zh-TW", "ja-JP"):
        s = re.sub(r"\s+", "", s)
    else:
        s = re.sub(r"\s+", " ", s).strip()
    return s


def levenshtein_distance(a: str, b: str) -> int:
    if a == b:
        return 0
    if not a:
        return len(b)
    if not b:
        return len(a)
    prev = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        curr = [i]
        for j, cb in enumerate(b, 1):
            cost = 0 if ca == cb else 1
            curr.append(min(curr[j - 1] + 1, prev[j] + 1, prev[j - 1] + cost))
        prev = curr
    return prev[-1]


def quick_score_pronunciation(
    expected_text: str, spoken_text: str, target_lang: str
) -> dict[str, Any]:
    norm_exp = normalize_for_scoring(expected_text, target_lang)
    norm_spk = normalize_for_scoring(spoken_text, target_lang)

    if not norm_spk:
        return {
            "overallScore": 0,
            "pronunciationScore": 0,
            "fluencyScore": 0,
            "heardText": spoken_text,
            "feedbackZh": "沒有偵測到清楚的語音內容，請靠近麥克風再試一次，或切換成「無麥克風模式」。",
            "wordHighlights": [],
            "engine": "quick-track",
        }

    dist = levenshtein_distance(norm_exp, norm_spk)
    max_len = max(len(norm_exp), len(norm_spk), 1)
    char_sim = max(0.0, 1.0 - dist / max_len)

    # Word / token highlights
    if target_lang in ("zh-TW", "ja-JP"):
        exp_tokens = list(norm_exp)
        spk_set = set(norm_spk)
        highlights = []
        matched = 0
        for ch in exp_tokens:
            if ch in spk_set:
                highlights.append({"word": ch, "status": "correct"})
                matched += 1
            else:
                highlights.append({"word": ch, "status": "needs_work"})
        token_cov = matched / max(len(exp_tokens), 1)
    else:
        exp_tokens = norm_exp.split()
        spk_tokens = norm_spk.split()
        highlights = []
        matched = 0
        for w in exp_tokens:
            if w in spk_tokens:
                highlights.append({"word": w, "status": "correct"})
                matched += 1
            else:
                # Check near match
                near = any(
                    levenshtein_distance(w, sw) <= max(1, len(w) // 3) for sw in spk_tokens
                )
                if near:
                    highlights.append({"word": w, "status": "needs_work"})
                    matched += 0.5
                else:
                    highlights.append({"word": w, "status": "missed"})
        token_cov = matched / max(len(exp_tokens), 1)

    overall = int(round((char_sim * 0.55 + token_cov * 0.45) * 100))
    overall = max(0, min(100, overall))
    pron = min(100, int(round(char_sim * 100)))
    fluency = min(100, int(round(token_cov * 100)))

    missed_words = [h["word"] for h in highlights if h["status"] != "correct"][:4]
    if overall >= 90:
        fb = "發音非常清晰流暢！幾乎和母語示範一致，太棒了！"
    elif overall >= 75:
        hint = f"可加強「{' / '.join(missed_words)}」的咬字。" if missed_words else ""
        fb = f"整體表現很不錯！語意清楚辨識成功。{hint}"
    elif overall >= 50:
        hint = f"建議先按 0.75x 慢速聽一次，重點練習「{' / '.join(missed_words)}」。" if missed_words else ""
        fb = f"已經唸出部分關鍵字了！{hint}"
    else:
        fb = "辨識落差較大，建議先點擊 0.75x 慢速示範跟讀，再重新錄一次。"

    return {
        "overallScore": overall,
        "pronunciationScore": pron,
        "fluencyScore": fluency,
        "heardText": spoken_text,
        "feedbackZh": fb,
        "wordHighlights": highlights,
        "engine": "quick-track",
    }


async def evaluate_speech_with_gemini(
    audio_bytes: bytes,
    mime_type: str,
    expected_text: str,
    target_lang: str,
    fallback_transcript: str = "",
) -> dict[str, Any]:
    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    if api_key and audio_bytes:
        model = os.getenv("GEMINI_MODEL", "gemini-2.5-flash").strip() or "gemini-2.5-flash"
        tgt_name = LANG_MAP.get(target_lang, {}).get("name", target_lang)
        prompt = f"""你是溫柔且專業的「{tgt_name} ({target_lang})」口說發音教練。
請聆聽這段音訊，與目標句子比對並評分，嚴格回傳純 JSON：
目標句子：{expected_text}

JSON 格式：
{{
  "overallScore": 0到100整數,
  "pronunciationScore": 0到100整數,
  "fluencyScore": 0到100整數,
  "heardText": "你從音訊中聽到的原文文字",
  "feedbackZh": "用繁體中文給出鼓勵＋1至2點具體發音/重音/語調改善建議（60字內）",
  "wordHighlights": [
    {{"word": "詞或字", "status": "correct 或 needs_work 或 missed"}}
  ]
}}"""
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={api_key}"
        b64_audio = base64.b64encode(audio_bytes).decode("ascii")
        clean_mime = mime_type.split(";")[0] if mime_type else "audio/webm"
        payload = {
            "contents": [
                {
                    "parts": [
                        {"text": prompt},
                        {"inline_data": {"mime_type": clean_mime, "data": b64_audio}},
                    ]
                }
            ],
            "generationConfig": {
                "temperature": 0.2,
                "responseMimeType": "application/json",
            },
        }
        try:
            async with httpx.AsyncClient(timeout=20.0) as client:
                resp = await client.post(url, json=payload)
                if resp.status_code == 200:
                    data = resp.json()
                    raw_out = data["candidates"][0]["content"]["parts"][0]["text"]
                    parsed = _extract_json_block(raw_out)
                    if parsed and "overallScore" in parsed:
                        parsed["engine"] = f"gemini-audio ({model})"
                        return parsed
        except Exception:
            pass

    # Fallback to quick-track scoring with helpful context
    res = quick_score_pronunciation(expected_text, fallback_transcript, target_lang)
    if audio_bytes and not fallback_transcript:
        res["feedbackZh"] = (
            "已收到你的錄音檔！目前為免 Key 模式，請使用 Chrome/Edge 即時語音辨識取得即時評分，或於 .env 填入免費 GEMINI_API_KEY 啟用 AI 音訊直評。"
        )
    elif not api_key:
        res["feedbackZh"] += "（提示：在 .env 填入免費 GEMINI_API_KEY 可啟用 AI 音訊級糾音）"
    return res
