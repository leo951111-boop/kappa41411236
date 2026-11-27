# VoxLingo（聲譯競學）

> **說出口就翻譯、按一下就學會、開一房就對戰。**  
> 結合「即時多國語音翻譯」、「翻譯即學習（多鄰國式口說評分與闖關）」與「多人即時搶答競技（Kahoot 式房間對戰）」的跨平台 Web / PWA 語言學習軟體。

[![Python](https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-WebSocket%20%2B%20REST-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![SQLite](https://img.shields.io/badge/SQLite-Zero%20Config%20DB-003B57?logo=sqlite&logoColor=white)](https://www.sqlite.org/)
[![Gemini API](https://img.shields.io/badge/Google_Gemini-Translation%20%26%20Audio-4285F4?logo=googlegemini&logoColor=white)](https://ai.google.dev/)
[![PWA Ready](https://img.shields.io/badge/PWA-Mobile%20Ready-5A0FC8)](https://web.dev/progressive-web-apps/)

---

## 專案願景與核心閉環

傳統翻譯軟體「翻完就忘」，而傳統背單字軟體與真實生活場景脫節。**VoxLingo** 將「即時工具」與「遊戲化內化」串聯成單一學習閉環：

```mermaid
flowchart LR
    A["1. 即時語音翻譯 (Push-to-Talk / 即時字幕)"] --> B["2. 翻譯即學習 (一鍵收藏 + AI 拆解詞彙文法)"]
    B --> C["3. 口說跟讀與闖關 (雙軌發音評分 + XP/連勝)"]
    C --> D["4. Kahoot 房間對戰 (6 碼免登入搶答 + 即時排行榜)"]
    D -.->|"錯題自動回流強化"| B
```

---

## 核心特色

- **雙模式即時語音翻譯**
  - **Push-to-Talk（按住說話）**：語音辨識 → AI 語境翻譯 → 多國自然語音朗讀（支援 0.75x 慢速跟讀 / 1.0x 正常語速）。
  - **即時串流字幕模式**：邊講邊輸出即時多語翻譯字幕，適合口說演練與跨語展示。
- **翻譯即學習（Translate-to-Learn）**
  - 任何翻譯結果可**一鍵收藏**至個人句庫，自動生成重點詞彙、發音注記（假名/拼音）與文法提示。
  - 系統依據個人收藏句庫自動生成選擇題、聽力題與口說練習關卡。
- **雙軌防呆口說發音評分**
  - **快速軌（零延遲免費）**：透過瀏覽器 `Web Speech API` 進行即時語音辨識與文字比對。
  - **精評軌（AI 音訊分析）**：錄製短音訊送往後端 **Gemini 多模態模型**，提供準確度、流暢度評分與具體糾音建議。
  - **無麥克風降級模式**：在吵雜環境或手機權限受限時，一鍵切換為「純文字／聽力選擇模式」，不中斷學習與對戰。
- **Kahoot 式即時多人對戰（Live Arena）**
  - **低門檻入場**：遊客免註冊，輸入 **6 碼房號＋暱稱**（或掃描 QR Code）即可加入房間。
  - **多樣題型與刺激計分**：支援聽力搶答、語意翻譯、口說發音題，結合答題速度加成、連對 Streak 與即時排行榜頒獎台。
- **零元起步的現代雲端架構**
  - 全站採用免費額度友善設計（Vercel + Supabase Free Tier + Web Speech API + Gemini API 免費額度 + 資料庫翻譯快取），適合專題開發、課堂展示與個人作品集長期在線運行。

---

## MVP 支援語言（5 種主流語言）

| 語言 | BCP-47 代碼 | 語音辨識 (STT) | 語音朗讀 (TTS) | 輔助標記 |
| :--- | :--- | :---: | :---: | :--- |
| 繁體中文 | `zh-TW` | 支援 | 支援 | — |
| 英文（美式） | `en-US` | 支援 | 支援 | 音標 / 重音提示 |
| 日文 | `ja-JP` | 支援 | 支援 | 平假名 / 羅馬拼音 |
| 韓文 | `ko-KR` | 支援 | 支援 | 羅馬化讀音 |
| 西班牙文 | `es-ES` | 支援 | 支援 | 重音與詞性提示 |

---

## 快速啟動（零設定、免 API Key 即可跑）

### Windows 一鍵啟動
直接雙擊資料夾內的 **`start.bat`**，會自動建立環境並打開瀏覽器 `http://localhost:8787`！

### 終端機手動啟動
```bash
python -m venv .venv
.\.venv\Scripts\pip.exe install -r requirements.txt
.\.venv\Scripts\python.exe app.py
```
打開瀏覽器前往 `http://localhost:8787`（同 Wi-Fi 的手機也可使用終端機印出的區域網路 IP 連線加入 Kahoot 房間）。

> **選配升級（免費）**：複製 `.env.example` 為 `.env` 並填入免費申請的 `GEMINI_API_KEY`，即可解鎖 **Gemini 2.5 Flash 語境翻譯、自動假名/音標解析與多模態 AI 音訊發音精評**！

---

## 技術棧總覽

| 層級 | 本機可執行 MVP 實作 | 雲端擴展選項（見 `docs/SPEC.md`） |
| :--- | :--- | :--- |
| **前端與 PWA** | HTML5 + Tailwind CSS + Vanilla ES6 + PWA (`manifest.json` / `sw.js`) | Next.js 15 App Router + Vercel |
| **後端與即時通訊** | **Python FastAPI + Native WebSocket**（房主大螢幕與多玩家即時同步） | Supabase Realtime |
| **資料庫** | **SQLite (`voxlingo.db`)** 零設定本機持久化 + 翻譯快取表 | Supabase PostgreSQL + RLS |
| **語音 I/O** | Web Speech API (`SpeechRecognition` / `speechSynthesis`) + `MediaRecorder` | 同左（支援無麥克風降級模式） |
| **翻譯與 AI 評分** | **Google Gemini 2.5 Flash API**（選填 Key）+ 免費 **MyMemory API** 自動降級 + SQLite 快取 | 同左 |

---

## 專案目錄結構

```text
voxlingo/
├── app.py                      # FastAPI 主程式（REST API + WebSocket + 靜態 PWA）
├── start.bat                   # Windows 一鍵啟動腳本
├── requirements.txt            # Python 套件清單
├── .env.example                # 環境變數範本（選填免費 GEMINI_API_KEY）
├── backend/
│   ├── database.py             # SQLite Schema、種子題庫與 XP/連勝管理
│   ├── services.py             # 翻譯快取、Gemini/MyMemory 引擎與雙軌發音評分
│   └── arena.py                # Kahoot 6 碼房間狀態機、計分公式與 WebSocket 廣播
├── static/
│   ├── index.html              # 遊戲化 4 分頁主介面（翻譯 / 句庫 / 口說 / 競技場）
│   ├── app.js                  # 語音辨識、即時字幕、雙軌評分與即時對戰前端邏輯
│   ├── styles.css              # 多鄰國 × Kahoot 立體按鈕與聲波動畫樣式
│   ├── manifest.json           # PWA 設定檔
│   ├── sw.js                   # Service Worker
│   └── icon.svg                # VoxLingo 品牌向量圖示
├── docs/
│   └── SPEC.md                 # 完整軟體需求與系統架構規格書
└── README.md                   # 專案總覽（本文件）
```

---

## 文件導覽

完整產品需求、使用者權限矩陣、系統架構圖、資料庫 ER 圖、API 契約、Realtime 事件規格、防呆策略與開發排程，請參閱：

- **[完整系統規格書 (`docs/SPEC.md`)](./docs/SPEC.md)**

---

## 開發狀態

- [x] 產品需求訪談與核心閉環定義
- [x] 完整系統規格書撰寫 (`docs/SPEC.md`)
- [x] Phase 1：FastAPI + SQLite + PWA 框架與雙模式語音翻譯器（Push-to-Talk + 即時串流字幕）
- [x] Phase 2：混合帳號系統、翻譯即學習句庫與雙軌發音評分（含無麥降級模式）
- [x] Phase 3：Kahoot 即時 WebSocket 房間對戰、即時統計圖表與前三名頒獎台
- [ ] Phase 4：雲端公開部署（Vercel / Render + Supabase）與行動端實機優化

---

## License

本專案預計採用 [MIT License](https://opensource.org/licenses/MIT) 開源釋出（開發啟動時補上 `LICENSE` 檔案）。
