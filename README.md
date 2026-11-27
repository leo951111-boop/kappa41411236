# VoxLingo（聲譯競學）

> **說出口就翻譯、按一下就學會、開一房就對戰。**  
> 結合「即時多國語音翻譯」、「翻譯即學習（多鄰國式口說評分與闖關）」與「多人即時搶答競技（Kahoot 式房間對戰）」的跨平台 Web / PWA 語言學習軟體。

[![Next.js](https://img.shields.io/badge/Next.js-15_App_Router-000000?logo=nextdotjs)](https://nextjs.org/)
[![TypeScript](https://img.shields.io/badge/TypeScript-5.x-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![Supabase](https://img.shields.io/badge/Supabase-Auth%20%7C%20DB%20%7C%20Realtime-3ECF8E?logo=supabase&logoColor=white)](https://supabase.com/)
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

## 技術棧總覽

| 層級 | 採用技術 | 選用原因 |
| :--- | :--- | :--- |
| **前端與 PWA** | Next.js 15 (App Router, TypeScript), Tailwind CSS, Framer Motion, Serwist | 全端整合、天然支援 PWA 安裝與 HTTPS 麥克風權限、動畫流暢 |
| **後端 API** | Next.js Route Handlers (Serverless API) | 保護 AI API Key 不外洩、實作快取與 Rate Limiting |
| **資料庫與認證** | Supabase (PostgreSQL + Auth) | 內建 Google / Email 登入、關聯式資料庫與 RLS 資料隔離 |
| **即時對戰通訊** | Supabase Realtime (Broadcast & Presence) | 免自架 WebSocket 伺服器、免免費伺服器休眠問題、秒級同步房間狀態 |
| **語音 I/O** | Web Speech API (`SpeechRecognition` / `speechSynthesis`) + `MediaRecorder` | 零費用、低延遲，支援音訊錄製備援 |
| **翻譯與 AI 評分** | Google Gemini API (`gemini-2.5-flash`) + PostgreSQL 翻譯快取 | 免費額度充裕、翻譯語境精準、原生支援音訊多模態發音評測與 JSON 出題 |
| **部署平台** | Vercel (Free Tier) | 自動 HTTPS、CI/CD 推送即部署 |

---

## 預計專案目錄結構

```text
voxlingo/
├── README.md                   # 專案總覽（本文件）
├── docs/
│   └── SPEC.md                 # 完整軟體需求與系統架構規格書
├── public/
│   ├── manifest.json           # PWA 設定檔
│   └── icons/                  # PWA 各尺寸圖示
├── src/
│   ├── app/
│   │   ├── page.tsx            # 首頁 / 即時語音翻譯主畫面
│   │   ├── library/            # 個人句庫與「翻譯即學習」管理
│   │   ├── practice/           # 多鄰國式單人複習與口說發音評分
│   │   ├── arena/              # Kahoot 對戰大廳、建立房間與即時競技場
│   │   └── api/
│   │       ├── translate/      # 翻譯與快取 API
│   │       ├── speech-eval/    # Gemini 音訊發音精評 API
│   │       ├── phrases/        # 收藏句庫與自動生題 API
│   │       └── rooms/          # 對戰房間建立、狀態推進與結算 API
│   ├── components/             # UI 元件（聲波視覺化、答題卡片、排行榜等）
│   ├── hooks/                  # useSpeechRecognition, useTTS, useRoomRealtime
│   └── lib/                    # Supabase client, Gemini client, 計分與降級工具
└── supabase/
    └── migrations/             # PostgreSQL Schema 與 RLS SQL 腳本
```

---

## 文件導覽

完整產品需求、使用者權限矩陣、系統架構圖、資料庫 ER 圖、API 契約、Realtime 事件規格、防呆策略與 6 週 MVP 開發排程，請參閱：

- **[完整系統規格書 (`docs/SPEC.md`)](./docs/SPEC.md)**

---

## 開發狀態

- [x] 產品需求訪談與核心閉環定義
- [x] 技術架構選型與零元成本方案評估
- [x] 完整系統規格書撰寫 (`docs/SPEC.md`)
- [ ] Phase 1：基礎框架、PWA 與雙模式語音翻譯器
- [ ] Phase 2：帳號系統、翻譯即學習句庫與雙軌發音評分
- [ ] Phase 3：Kahoot 即時房間對戰與排行榜
- [ ] Phase 4：跨裝置相容性驗證與公開部署

---

## License

本專案預計採用 [MIT License](https://opensource.org/licenses/MIT) 開源釋出（開發啟動時補上 `LICENSE` 檔案）。
