# VoxLingo（聲譯競學）軟體需求與系統架構規格書

- **文件版本**：`v1.0.0`
- **最後更新**：`2026-11-27`
- **產品定位**：結合「即時語音翻譯」、「翻譯即學習（多鄰國式口說評分）」與「Kahoot 式多人即時搶答」的 Web + 手機 PWA 語言學習平台
- **目標規模**：學校專題 / 個人作品集 MVP（6 週可落地、零元免費額度可長期運行）

---

## 目錄

1. [專案概述與產品定位](#1-專案概述與產品定位)
2. [語言支援與語音處理規格](#2-語言支援與語音處理規格)
3. [使用者角色與權限矩陣](#3-使用者角色與權限矩陣)
4. [功能規格詳細設計（FR）](#4-功能規格詳細設計fr)
5. [非功能性需求（NFR）](#5-非功能性需求nfr)
6. [系統架構與技術選型](#6-系統架構與技術選型)
7. [資料庫設計（ER 圖與 Schema）](#7-資料庫設計er-圖與-schema)
8. [API 與 Realtime 事件契約](#8-api-與-realtime-事件契約)
9. [UI/UX 視覺規範與操作動線](#9-uiux-視覺規範與操作動線)
10. [風險評估與跨裝置降級防呆矩陣](#10-風險評估與跨裝置降級防呆矩陣)
11. [MVP 開發里程碑與驗收清單](#11-mvp-開發里程碑與驗收清單)

---

## 1. 專案概述與產品定位

### 1.1 問題痛點與解決方案
1. **翻譯與學習割裂**：使用者在日常查詢外語翻譯後往往用過即忘，無法自然轉化為長期記憶。
2. **缺乏開口回饋**：多數免費語言工具只做選擇題，缺乏即時語音朗讀、跟讀與發音回饋。
3. **自學缺乏互動動力**：單人刷題容易疲乏，而多人即時搶答（Kahoot 模式）能大幅提升參與感與展示效果。

**VoxLingo** 以「**翻譯 → 收藏拆解 → 口說跟讀評分 → 多人對戰驗證**」打造閉環，讓每一句翻譯都成為可練習、可對戰的學習素材。

### 1.2 範圍界定（MVP vs. Post-MVP）

| 模組 | MVP（v1.0 必做範圍） | Post-MVP（v2.0 擴充方向） |
| :--- | :--- | :--- |
| **語音翻譯** | Push-to-Talk 語音翻譯、即時串流字幕翻譯、TTS 語速控制（0.75x / 1.0x） | 雙人面對面自動語種偵測對話口譯 |
| **支援語言** | 5 語（繁中、英、日、韓、西） | 擴充至 15+ 語言與方言切換 |
| **翻譯即學習** | 一鍵收藏翻譯句、AI 詞彙與文法拆解、自動生成單人複習題 | SM-2 完整遺忘曲線排程推播、匯出 Anki 牌組 |
| **口說評分** | 雙軌防呆評分（Web Speech 即時比對 + Gemini 音訊精評）＋無麥降級模式 | 音素級（Phoneme-level）波形視覺對齊 |
| **多人對戰** | Kahoot 6 碼房間制、遊客免登入加入、聽力/翻譯/口說搶答、即時排行榜 | 公開配對天梯、團隊賽模式 |
| **遊戲化** | XP 經驗值、連勝天數（Streak）、單人關卡進度與對戰頒獎台 | 虛擬角色造型商店、好友排行榜 |

---

## 2. 語言支援與語音處理規格

MVP 階段精選 5 種高需求且瀏覽器語音引擎支援度佳的語言：

| 語言名稱 | 內部代碼 | BCP-47（STT/TTS） | 輔助讀音欄位 | 常見評分處理重點 |
| :--- | :---: | :---: | :--- | :--- |
| 繁體中文 | `zh-TW` | `zh-TW` | 選填（拼音） | 正規化繁簡字差異與標點移除 |
| 英文（美式） | `en-US` | `en-US` | IPA 音標 / 重音 | 忽略大小寫、縮寫展開（`don't` / `do not`） |
| 日文 | `ja-JP` | `ja-JP` | 平假名 + 羅馬拼音 | 漢字與假名同音比對（避免同音異字誤判） |
| 韓文 | `ko-KR` | `ko-KR` | 羅馬拼音 | 忽略空白格差異，重點比對連音 |
| 西班牙文 | `es-ES` | `es-ES` | 重音標示 | 評分比對時容許重音符號寬鬆比對 |

---

## 3. 使用者角色與權限矩陣

系統採用**混合認證模式（Hybrid Auth）**，兼顧 Kahoot 的「零阻力入場」與多鄰國的「個人長期累積」。

| 功能項目 | 遊客（Guest，免登入） | 註冊學習者（Member） | 房主（Host，需登入） |
| :--- | :---: | :---: | :---: |
| Push-to-Talk 語音翻譯與即時字幕 | 支援（受 IP 頻率限制） | 支援（較高配額） | 支援 |
| 試玩單人口說練習（系統預設範例） | 支援（不存雲端紀錄） | 支援（累計 XP 與連勝） | 支援 |
| 一鍵收藏翻譯句至個人句庫 | 提示登入（可暫存 3 句於 LocalStorage） | 完整支援（雲端同步） | 完整支援 |
| 個人句庫自動生成複習關卡 | 不可 | 完整支援 | 完整支援 |
| 輸入 6 碼房號＋暱稱加入 Kahoot 對戰 | 完整支援 | 完整支援（戰績計入帳號） | 完整支援 |
| 建立對戰房間與控制出題節奏 | 不可 | 可升級為房主建立房間 | 完整支援（開始/下一題/結束） |
| 從個人句庫一鍵匯出為對戰題組 | 不可 | 完整支援 | 完整支援 |

---

## 4. 功能規格詳細設計（FR）

### FR-01：雙模式語音翻譯引擎
1. **Push-to-Talk（按住說話 / 點擊錄音）模式**
   - 使用者選擇「來源語言」與「目標語言」（支援一鍵互換）。
   - 按住麥克風按鈕（或點擊開始/結束）啟動語音辨識，畫面顯示即時音量聲波動畫。
   - 放開後送出文字至 `/api/translate`，回傳：
     - 精準譯文（符合口語/自然語境）
     - 讀音標注（日文假名/羅馬音、韓文羅馬音、英文音標）
     - 關鍵詞彙拆解（2～4 個核心單字與解釋）
     - 簡短語氣或文法備註（例如敬語/口語差異）
   - 自動或點擊觸發 TTS 語音朗讀，提供 `0.75x`（慢速跟讀）與 `1.0x`（常速）切換。
2. **即時串流字幕翻譯模式**
   - 開啟持續監聽，透過 `SpeechRecognition` 的 `interimResults = true` 即時顯示口說原文。
   - 採用 **Debounce（停頓 600ms～800ms 或遇句末事件 `isFinal`）** 觸發翻譯 API，避免每講一個字就消耗一次 AI 配額，同時呈現流暢雙語字幕捲動畫面。
3. **翻譯快取機制**
   - 後端先以 `SHA-256(source_lang + target_lang + normalized_text)` 查詢 PostgreSQL `translation_cache` 表；命中則直接回傳（零 API 消耗、回應 < 50ms），未命中才呼叫 Gemini API 並寫入快取。

### FR-02：翻譯即學習與個人句庫（Translate-to-Learn）
1. 任何翻譯結果卡片皆附帶「**收藏至句庫（Save to Learn）**」按鈕。
2. 收藏後自動寫入 `saved_phrases`，儲存原文、譯文、讀音注記、詞彙拆解與掌握度（`mastery_level: 0~5`）。
3. **自動生題引擎**：
   - 使用者點擊「開始複習」或將句庫匯入對戰題組時，後端自動為每句生成（並快取於資料庫）：
     - 3 個具誘答力但語意明確錯誤的干擾選項（Distractors）
     - 句子切詞陣列（供「重組翻譯題」使用）
4. **錯題回流**：在單人複習或 Kahoot 對戰中答錯的句子，系統將其 `mastery_level` 降級並標記為「優先複習」。

### FR-03：口說跟讀與雙軌發音評分系統
使用者在單人練習中聆聽範例發音後，唸出目標外語句子。系統提供**雙軌防呆機制**：

1. **快速軌（Quick Check — 零延遲、零成本）**
   - 使用瀏覽器 `Web Speech API` 即時轉出辨識文字，與標準答案經文字正規化後計算 **Word Accuracy Score（基於正規化 Levenshtein 相似度與關鍵字覆蓋率）**。
   - 適合快速刷題與 Kahoot 限時口說搶答。
2. **精評軌（AI Coach — 高準度音訊直評）**
   - 同步透過 `MediaRecorder API` 錄製 2～12 秒短音訊（`audio/webm` 或 `audio/mp4`，檔案壓縮於 300KB 內）。
   - 使用者點擊「AI 精評發音」或於單人關鍵關卡提交時，音訊上傳至 `/api/speech-eval`，由後端送交 **Gemini 多模態音訊模型** 進行綜合評分，回傳結構化 JSON：
     - `overall_score`（0～100）
     - `pronunciation_score`（發音準確度 0～100）
     - `fluency_score`（流暢度 0～100）
     - `heard_text`（AI 聽到的實際內容）
     - `feedback_zh`（繁體中文具體糾音建議，例如哪個母音或重音可改善）
     - `word_highlights`（逐詞標記 `correct` / `needs_work` / `missed`）
3. **無麥克風降級模式（Mute-Friendly Mode）**
   - 若使用者處於安靜環境（如捷運、圖書館）或裝置拒絕麥克風權限，可一鍵開啟「暫不使用麥克風」，系統立即將口說題動態替換為「**聽力辨識四選一**」或「**語意詞塊重組題**」。

### FR-04：多鄰國式遊戲化成長系統
1. **單人闖關路線**：提供「系統主題關卡（旅遊、點餐、職場、日常寒暄）」與「我的收藏強化關卡」。
2. **激勵元素**：
   - **XP 經驗值**：翻譯收藏（+5 XP）、完成單人複習（+20 XP）、口說達 85 分以上（+10 Bonus XP）、參與對戰（+15～50 XP）。
   - **連勝天數（Streak）**：每日完成至少 1 次翻譯練習或對戰即延續連勝火焰。
   - **掌握度進度條**：視覺化呈現每種語言已精通句數。

### FR-05：Kahoot 式即時多人對戰（Live Arena）
1. **建立房間（Host）**
   - 房主選擇題庫來源（系統內建題組 / 個人收藏句庫自動生成）、題數（5 / 10 / 15 題）、每題限時（10s / 15s / 20s）與是否啟用口說題。
   - 系統產生不重複的 **6 位數房號（PIN）** 與可直接掃描加入的 **QR Code**。
2. **大廳等待與加入（Lobby）**
   - 玩家輸入房號與暱稱（可自選可愛頭像），透過 Supabase Realtime Presence 即時顯示在房主大廳畫面。
   - 支援單房 **2～30 人** 同時流暢競技（適合課堂或專題評審現場同樂）。
3. **對戰題型**
   - **聽力搶答**：系統播放目標語 TTS，玩家選出正確翻譯。
   - **語意快譯**：顯示原文，四選一選出正確目標語翻譯。
   - **語音口說挑戰（可選）**：倒數內說出指定翻譯句，採快速軌即時辨識計分（若玩家開啟無麥模式，自動轉為限時詞塊重組題並給予相同滿分上限）。
4. **房間狀態機**

```mermaid
stateDiagram-v2
    [*] --> LOBBY: 房主建立 6 碼房間
    LOBBY --> QUESTION_ACTIVE: 房主點擊開始遊戲
    QUESTION_ACTIVE --> QUESTION_RESULT: 倒數結束或全員作答完畢
    QUESTION_RESULT --> LEADERBOARD: 顯示正確答案與本題分布
    LEADERBOARD --> QUESTION_ACTIVE: 尚有下一題 (房主推進)
    LEADERBOARD --> FINISHED: 已完成最後一題
    FINISHED --> [*]: 顯示前三名頒獎台與錯題回顧
```

5. **計分公式（防作弊與速度加成）**
   - 單題作答計分由後端依據「伺服器開題時間戳」與「玩家提交時間戳」計算，避免前端竄改分數：
   ```text
   若答錯：Score = 0，Streak 歸零
   若答對：
     SpeedRatio = clamp(1 - (ResponseTimeMs / QuestionLimitMs), 0, 1)
     BaseScore  = 500 + round(500 * SpeedRatio)       // 500 ~ 1000 分
     StreakBonus = min(CurrentStreak, 5) * 50          // 最高 +250 連對加成
     TotalQuestionScore = BaseScore + StreakBonus
   ```

### FR-06：PWA 與手機安裝體驗
1. 提供完整 `manifest.json`（App 名稱、主題色、Standalone 顯示模式、192px / 512px 圖示）與 Service Worker 快取靜態資源。
2. 手機瀏覽器開啟時顯示「加入主畫面」引導提示。
3. 首次使用麥克風前提供清楚的中文權限引導彈窗，若被拒絕則指引系統設定並自動提供無麥降級切換。

---

## 5. 非功能性需求（NFR）

| 類別 | 具體指標與要求 |
| :--- | :--- |
| **效能與延遲** | 翻譯快取命中回應 < 100ms；Gemini 新翻譯回應 < 1.8s；AI 音訊發音精評 < 3.5s；對戰題目切換廣播延遲 < 300ms |
| **穩定與併發** | 單一對戰房間穩定支援 30 名同步玩家；多房間可同時運行互不干擾 |
| **資安與隱私** | Gemini API Key 僅存於伺服器環境變數，絕不暴露於前端；Supabase 全面啟用 Row Level Security (RLS)；音訊精評檔僅於記憶體中轉送分析，**不落地永久儲存使用者人聲**；對 API 實作 IP / User Rate Limiting 防止濫用 |
| **成本控制** | 預設架構全數落於免費額度內（USD 0 / 月）；翻譯快取與即時字幕 Debounce 有效節省 60%+ AI 呼叫量 |
| **響應式設計** | 採 Mobile-First 設計，完整適配手機（375px 起）、平板與桌面大螢幕（適合投影機展示 Kahoot 房主大螢幕） |

---

## 6. 系統架構與技術選型

### 6.1 系統架構圖

```mermaid
flowchart TB
    subgraph Client["前端應用 (Next.js 15 PWA — 手機 / 電腦瀏覽器)"]
        UI["遊戲化介面 (Tailwind + Framer Motion)"]
        WebSpeech["Web Speech API (即時 STT / TTS)"]
        Recorder["MediaRecorder (短音訊錄製)"]
        RTClient["Supabase Realtime Client"]
    end

    subgraph Server["後端 API 層 (Vercel / Next.js Route Handlers)"]
        TranslateAPI["/api/translate (翻譯 + 快取 + 限流)"]
        SpeechAPI["/api/speech-eval (Gemini 音訊精評)"]
        QuizAPI["/api/phrases & /api/rooms (生題 + 房間計分)"]
    end

    subgraph External["外部 AI 與備援服務"]
        Gemini["Google Gemini 2.5 Flash API (翻譯 / 生題 / 音訊評分)"]
        Fallback["備援翻譯 (MyMemory / LibreTranslate)"]
    end

    subgraph Data["資料與即時同步層 (Supabase Free Tier)"]
        Auth["Supabase Auth (Google / Email)"]
        DB[("PostgreSQL + RLS")]
        Realtime["Supabase Realtime (Broadcast & Presence)"]
    end

    UI --> WebSpeech
    UI --> Recorder
    UI --> TranslateAPI
    Recorder --> SpeechAPI
    UI --> QuizAPI
    RTClient <--> Realtime

    TranslateAPI --> DB
    TranslateAPI --> Gemini
    TranslateAPI -.->|"429 額度上限時降級"| Fallback
    SpeechAPI --> Gemini
    QuizAPI --> DB
    QuizAPI --> Realtime
    UI <--> Auth
```

### 6.2 關鍵互動時序圖：Kahoot 對戰單題搶答與語音提交

```mermaid
sequenceDiagram
    actor Host as 房主 (大螢幕)
    participant API as Next.js Server API
    participant RT as Supabase Realtime
    actor Player as 玩家 (手機/瀏覽器)

    Host->>API: POST /api/rooms/:code/next (推進至第 N 題)
    API->>RT: Broadcast "question_start" (題目、開題時間戳、限時)
    RT-->>Host: 顯示題目與倒數計時
    RT-->>Player: 顯示選項或啟動麥克風搶答
    Player->>API: POST /api/rooms/:code/answer (選項或語音辨識結果)
    API->>API: 驗證時間戳、計算基礎分與連對加成、寫入 DB
    API-->>Player: 回傳作答已鎖定狀態
    API->>RT: Broadcast "answer_count_update" (已作答人數)
    Note over Host,Player: 倒數結束或全員提交
    Host->>API: POST /api/rooms/:code/reveal (公佈解答)
    API->>RT: Broadcast "question_result" (正解、分布、即時前五名排行)
    RT-->>Host: 顯示統計柱狀圖與排行榜
    RT-->>Player: 顯示本題得分、名次與連對狀態
```

### 6.3 技術方案與成本比較（為何選此架構）

| 評估項目 | 採用方案：Next.js + Supabase + Gemini Flash | 備選 A：React + FastAPI + Socket.io | 備選 B：Azure Speech + DeepL |
| :--- | :--- | :--- | :--- |
| **月費成本** | **免費（USD 0 / 月，免費額度充裕）** | 免費部署常遇後端休眠 50 秒斷線問題 | 超過免費試用後需綁卡按量計費 |
| **即時對戰穩定度** | Supabase Realtime 託管、免維運、無冷啟動斷線 | 需自架常駐 WebSocket 伺服器 | 仍需另搭即時通訊層 |
| **翻譯精準度** | **極高**（支援語境理解、自動附讀音與文法拆解） | 視串接模型而定 | 極高（但無內建文法拆解與自動出題） |
| **發音評分能力** | Web Speech 即時比對 + Gemini 音訊直評回饋 | 本機 Whisper 吃 GPU，免費雲端難跑 | 音素級最精準，但設定複雜且需付費 |
| **HTTPS 與 PWA** | Vercel 自動免費 SSL，手機開麥零障礙 | 需額外設定反向代理與憑證 | 視託管平台而定 |

---

## 7. 資料庫設計（ER 圖與 Schema）

### 7.1 實體關聯圖（ER Diagram）

```mermaid
erDiagram
    profiles ||--o{ saved_phrases : "收藏"
    profiles ||--o{ practice_logs : "練習紀錄"
    profiles ||--o{ quiz_decks : "建立題組"
    profiles ||--o{ game_rooms : "主持房間"
    quiz_decks ||--o{ quiz_questions : "包含題目"
    game_rooms ||--o{ room_players : "參與玩家"
    game_rooms ||--o{ room_answers : "作答紀錄"
    room_players ||--o{ room_answers : "提交"
    quiz_questions ||--o{ room_answers : "對應題目"

    profiles {
        uuid id PK
        text display_name
        text avatar_url
        text native_lang
        int xp
        int streak_days
        date last_active_date
        timestamptz created_at
    }

    translation_cache {
        text cache_key PK
        text source_lang
        text target_lang
        text source_text
        text translated_text
        text phonetic
        jsonb breakdown_json
        int hit_count
        timestamptz created_at
    }

    saved_phrases {
        uuid id PK
        uuid user_id FK
        text source_lang
        text target_lang
        text source_text
        text translated_text
        text phonetic
        jsonb breakdown_json
        jsonb quiz_distractors
        int mastery_level
        timestamptz last_practiced_at
        timestamptz created_at
    }

    practice_logs {
        uuid id PK
        uuid user_id FK
        uuid phrase_id FK
        text mode
        int score
        jsonb ai_feedback_json
        timestamptz created_at
    }

    quiz_decks {
        uuid id PK
        uuid creator_id FK
        text title
        text source_lang
        text target_lang
        boolean is_system
        timestamptz created_at
    }

    quiz_questions {
        uuid id PK
        uuid deck_id FK
        text question_type
        text prompt_text
        text correct_answer
        jsonb options_json
        int time_limit_sec
        int sort_order
    }

    game_rooms {
        uuid id PK
        text room_code UK
        uuid host_id FK
        uuid deck_id FK
        text status
        int current_question_index
        timestamptz question_started_at
        timestamptz created_at
    }

    room_players {
        uuid id PK
        uuid room_id FK
        uuid user_id FK
        text nickname
        text avatar_emoji
        int total_score
        int current_streak
        boolean mute_mode
        timestamptz joined_at
    }

    room_answers {
        uuid id PK
        uuid room_id FK
        uuid player_id FK
        uuid question_id FK
        text submitted_answer
        boolean is_correct
        int response_time_ms
        int points_awarded
        timestamptz created_at
    }
```

### 7.2 關鍵資料表與安全規則（RLS 原則）
- `profiles`：僅本人可讀寫自身資料；對戰排行榜僅公開 `display_name` 與 `avatar_url`。
- `translation_cache`：僅透過後端 Service Role 寫入，避免惡意灌水。
- `saved_phrases` 與 `practice_logs`：嚴格限制 `auth.uid() = user_id`。
- `game_rooms` / `room_players` / `room_answers`：
  - 遊客加入房間時由後端簽發短期 `player_token`（存入 HttpOnly Cookie 或 LocalStorage），提交作答時由 Server API 驗證 `player_token`，防止冒充他人作答或竄改分數。

---

## 8. API 與 Realtime 事件契約

### 8.1 REST API 端點規格

| Method | Endpoint | 權限 | 說明 |
| :--- | :--- | :--- | :--- |
| `POST` | `/api/translate` | Guest / Member | 執行語境翻譯、讀音與詞彙拆解（優先查快取） |
| `POST` | `/api/speech-eval` | Guest / Member | 接收短音訊 `FormData` 與標準句，呼叫 Gemini 進行發音精評 |
| `GET` | `/api/phrases` | Member | 取得個人收藏句庫（支援依語種、掌握度篩選） |
| `POST` | `/api/phrases` | Member | 一鍵收藏翻譯句，背景非同步生成測驗干擾選項 |
| `DELETE` | `/api/phrases/:id` | Member | 刪除收藏句 |
| `POST` | `/api/practice/submit` | Member | 提交單人練習成績，更新 `mastery_level`、XP 與連勝 |
| `POST` | `/api/decks/from-phrases` | Member | 從勾選的個人句庫一鍵建立 Kahoot 對戰題組 |
| `POST` | `/api/rooms` | Member (Host) | 建立對戰房間，回傳 6 碼 `room_code` |
| `POST` | `/api/rooms/:code/join` | Guest / Member | 輸入暱稱加入房間，回傳 `player_id` 與 `player_token` |
| `POST` | `/api/rooms/:code/next` | Host | 推進至下一題並透過 Realtime 廣播 |
| `POST` | `/api/rooms/:code/answer` | Player | 提交本題作答，由後端計算得分與連對 |
| `POST` | `/api/rooms/:code/reveal` | Host | 結束本題倒數，公佈正解與即時排行榜 |

### 8.2 核心 Request / Response 範例

**1. 語音翻譯 (`POST /api/translate`)**
```json
// Request
{
  "text": "請問這附近有推薦的拉麵店嗎？",
  "sourceLang": "zh-TW",
  "targetLang": "ja-JP",
  "includeBreakdown": true
}

// Response (200 OK)
{
  "cached": false,
  "translatedText": "この近くにおすすめのラーメン屋はありますか？",
  "phonetic": "この ちかく に おすすめ の ラーメンや は ありますか？ (Kono chikaku ni osusume no rāmen-ya wa arimasu ka?)",
  "notes": "「おすすめ」是推薦的意思，句尾用「ありますか」禮貌且自然。",
  "breakdown": [
    { "term": "この近く", "reading": "このちかく", "meaning": "這附近" },
    { "term": "おすすめ", "reading": "おすすめ", "meaning": "推薦" },
    { "term": "ラーメン屋", "reading": "ラーメンや", "meaning": "拉麵店" }
  ]
}
```

**2. AI 發音精評 (`POST /api/speech-eval`, `multipart/form-data`)**
- Fields: `audio` (Blob, <= 300KB), `expectedText` (string), `targetLang` (string)
```json
// Response (200 OK)
{
  "overallScore": 86,
  "pronunciationScore": 84,
  "fluencyScore": 89,
  "heardText": "この近くにおすすめのラーメン屋はありますか",
  "feedbackZh": "整體流暢度很棒！「おすすめ」的語調非常自然，建議「ラーメン」的長音再稍微拉長半拍會更道地。",
  "wordHighlights": [
    { "word": "この近く", "status": "correct" },
    { "word": "おすすめ", "status": "correct" },
    { "word": "ラーメン屋", "status": "needs_work" },
    { "word": "ありますか", "status": "correct" }
  ]
}
```

### 8.3 Supabase Realtime 頻道契約
- **Channel 名稱**：`room:{room_code}`
- **Presence State**：即時同步大廳與遊戲中的在線玩家清單 `{ playerId, nickname, avatarEmoji, muteMode }`
- **Broadcast Events**：
  - `room:question_start`：廣播題目資料（**不含正確答案**）、題號、限時與伺服器時間戳。
  - `room:answer_progress`：廣播目前已完成作答的玩家數（供房主大螢幕顯示進度）。
  - `room:question_result`：廣播正確答案、各選項作答統計與最新 Top 5 排行榜。
  - `room:game_finished`：廣播最終前三名頒獎台資料與個人錯題摘要。

---

## 9. UI/UX 視覺規範與操作動線

### 9.1 遊戲化設計系統（Duolingo × Kahoot 融合風格）
- **品牌色票**：
  - 主色（活力翠綠 — 成功/學習進度）：`#22C55E`
  - 競技紫（Kahoot 房間與對戰氛圍）：`#7C3AED`
  - 暖陽黃（XP / 連勝火焰 / 收藏星號）：`#F59E0B`
  - 珊瑚紅（倒數警告 / 錯誤回饋 / 錄音中脈動）：`#EF4444`
  - 基底背景：淺灰白 `#F8FAFC` + 高圓角立體按鈕（底部 4px 陰影，點擊具按壓回饋感）
- **四大搶答選項標準色**（向 Kahoot 致敬，利於大螢幕快速辨識）：紅（三角）、藍（菱形）、黃（圓形）、綠（方形）。

### 9.2 核心導覽結構（4 分頁底部導覽列 / 桌面頂部列）
1. **翻譯（Translate）**：Push-to-Talk 大麥克風按鈕、即時字幕切換開關、翻譯結果與「一鍵收藏」按鈕。
2. **句庫（Library）**：依語言分組的收藏清單、掌握度星等、一鍵發起個人複習或轉成對戰題組。
3. **口說練習（Practice）**：多鄰國式進度條關卡、0.75x 慢速聽讀、快速比對＋AI 發音精評反饋卡。
4. **競技場（Arena）**：醒目的「輸入 6 碼房號加入」卡片（免登入）與「建立對戰房間」按鈕。

---

## 10. 風險評估與跨裝置降級防呆矩陣

| 潛在風險 | 影響程度 | 系統防呆與降級策略 |
| :--- | :---: | :--- |
| **iOS Safari 對 `Web Speech API` 即時串流支援不穩定** | 高 | 前端啟動時自動偵測環境；若 `SpeechRecognition` 不可用或連線中斷，自動切換為 `MediaRecorder` 錄音並送交後端 Gemini 轉寫與評分，介面透明提示「錄音分析模式」。 |
| **吵雜環境或通勤時無法開口說話** | 中 | 全站頂部與對戰大廳皆提供「無麥克風模式」開關，自動將口說題轉換為聽力選擇題或詞塊重組題。 |
| **Gemini API 觸發免費額度速率限制（HTTP 429）** | 高 | 1) 翻譯快取表擋掉重複查詢；2) 即時字幕採 700ms Debounce；3) 後端實作自動退避重試並降級至免費備援翻譯 API（MyMemory），確保 Demo 永不白畫面。 |
| **對戰時玩家手機網路瞬間斷線** | 中 | 玩家重整頁面後透過本地暫存 `player_token` 自動重連原 `room_code` 並同步當前題目與累計分數。 |
| **用戶錄音檔過大導致上傳緩慢** | 低 | 前端 `MediaRecorder` 限制錄音上限 12 秒並設定低位元率（`audioBitsPerSecond: 32000`），單次音檔壓縮至 50KB～200KB。 |

---

## 11. MVP 開發里程碑與驗收清單

建議以 **6 週（每週一個可 Demo 檢查點）** 完成 MVP 並上架作品集：

| 週次 | 階段目標 | 核心交付項目 |
| :---: | :--- | :--- |
| **Week 1** | 專案底座與 PWA 框架 | 初始化 Next.js 15 + Tailwind + Supabase 專案；完成 `manifest.json` 與響應式 4 分頁殼層；部署至 Vercel 驗證 HTTPS |
| **Week 2** | 雙模式語音翻譯引擎 | 實作 `Web Speech API`（Push-to-Talk 與即時字幕）、TTS 語速調節、`/api/translate` 接 Gemini + PostgreSQL 快取與備援降級 |
| **Week 3** | 帳號與翻譯即學習句庫 | 串接 Supabase Auth（Google / Email）、實作一鍵收藏、AI 詞彙拆解展示、自動生題與個人句庫 CRUD |
| **Week 4** | 口說練習與雙軌發音評分 | 實作多鄰國式複習關卡、Web Speech 快速比對、`MediaRecorder` + `/api/speech-eval`（Gemini 音訊精評）、無麥降級模式與 XP/Streak |
| **Week 5** | Kahoot 即時房間對戰 | 實作 6 碼房號＋QR Code 建立、遊客免登入加入、Supabase Realtime 同步大廳/搶答/倒數計分與即時排行榜頒獎台 |
| **Week 6** | 跨裝置測試與專題封版 | 實測桌面 Chrome + Android + iOS Safari 麥克風與降級流程、補齊種子題庫、撰寫展示腳本與錄製 Demo GIF |

### MVP 上線驗收測試清單（Definition of Done）
- [ ] 在手機透過 PWA 安裝至主畫面後，可正常呼叫麥克風完成繁中 ⇄ 英/日/韓/西語音翻譯並朗讀。
- [ ] 開啟「即時串流字幕」連續講話 15 秒，畫面能穩定分段輸出譯文且無 API 爆量請求。
- [ ] 點擊翻譯卡片「一鍵收藏」後，個人句庫立刻出現詞彙拆解，並可直接進入該句的口說跟讀測驗。
- [ ] 口說發音精評在故意唸錯關鍵詞時，能正確標紅該詞並給出具體繁體中文糾音建議；關閉麥克風權限時可順暢切換無麥模式。
- [ ] 房主建立 6 碼房間後，至少 3 台裝置以「免登入遊客」加入，完整跑完 5 題（含聽力/翻譯/口說）並正確呈現最終前三名頒獎台。
- [ ] 模擬 Gemini API 回傳 429 錯誤時，翻譯功能自動降級至備援引擎並提示使用者，不產生未捕獲例外。
