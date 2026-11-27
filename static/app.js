// ==================== GLOBAL STATE ====================
const state = {
  languages: [],
  user: null,
  muteMode: false,
  activeTab: "translate",
  translateMode: "ptt", // 'ptt' | 'stream'
  lastTranslation: null,
  isListening: false,
  recognition: null,
  streamDebounceTimer: null,
  serverInfo: { geminiEnabled: false, lanIp: "127.0.0.1", port: 8000 },

  // Library
  phrases: [],
  libraryFilter: "ALL",
  selectedPhraseIds: new Set(),

  // Practice
  practiceQueue: [],
  practiceIdx: 0,
  practiceListening: false,
  practiceTranscript: "",
  practiceAudioBlob: null,
  mediaRecorder: null,
  mediaChunks: [],

  // Arena
  decks: [],
  selectedAvatar: "🦊",
  arena: {
    role: null, // 'host' | 'player'
    roomCode: null,
    hostToken: null,
    playerId: null,
    playerToken: null,
    ws: null,
    snapshot: null,
    localCountdown: 0,
    countdownTimer: null,
    submittedForIndex: -1,
    lastResultMsg: null,
    speakingActive: false,
  },
};

const AVATARS = ["🦊", "🐼", "🦁", "🐸", "🦄", "🐙", "🤖", "🦉", "🐱", "🐶"];
const KAHOOT_SHAPES = ["▲", "◆", "●", "■"];

// Default practice fallback items for Guest users
const GUEST_PRACTICE_ITEMS = [
  {
    id: null,
    sourceLang: "zh-TW",
    targetLang: "ja-JP",
    sourceText: "請問這附近有推薦的拉麵店嗎？",
    translatedText: "この近くにおすすめのラーメン屋はありますか？",
    phonetic: "Kono chikaku ni osusume no rāmen-ya wa arimasu ka?",
    notes: "「おすすめ」是推薦的意思，句尾用「ありますか」禮貌又自然。",
    distractors: ["お会計をお願いします。", "トイレはどこですか？", "駅までどのくらいかかりますか？"],
    masteryLevel: 1,
  },
  {
    id: null,
    sourceLang: "zh-TW",
    targetLang: "en-US",
    sourceText: "不好意思，請問可以給我一杯冰美式嗎？",
    translatedText: "Excuse me, could I get an iced Americano please?",
    phonetic: "/ɪkˈskjuːz miː, kʊd aɪ ɡɛt ən aɪst əˌmɛrɪˈkɑːnoʊ pliːz/",
    notes: "點餐用 Could I get ... please? 非常道地有禮貌。",
    distractors: ["Where is the subway station?", "Can I pay by credit card?", "What time does it close?"],
    masteryLevel: 2,
  },
  {
    id: null,
    sourceLang: "zh-TW",
    targetLang: "ko-KR",
    sourceText: "這個多少錢？可以刷卡嗎？",
    translatedText: "이거 얼마예요? 카드 결제 되나요?",
    phonetic: "Igeo eolmayeyo? Kadeu gyeolje doenayo?",
    notes: "「되나요?」在購物與餐廳時超實用，代表「可以嗎？」。",
    distractors: ["화장실이 어디예요?", "매운 음식 잘 못 먹어요.", "감사합니다, 안녕히 계세요."],
    masteryLevel: 1,
  },
];

// ==================== INITIALIZATION ====================
document.addEventListener("DOMContentLoaded", async () => {
  if ("serviceWorker" in navigator) {
    navigator.serviceWorker.register("/sw.js").catch(() => {});
  }

  // Check Web Speech API support
  const SpeechRec = window.SpeechRecognition || window.webkitSpeechRecognition;
  if (!SpeechRec) {
    document.getElementById("speechSupportWarn").classList.remove("hidden");
  }

  renderAvatarPicker();

  try {
    const [healthRes, langRes] = await Promise.all([
      fetch("/api/health").then((r) => r.json()),
      fetch("/api/languages").then((r) => r.json()),
    ]);
    state.serverInfo = healthRes;
    state.languages = langRes.languages;
    populateLanguageSelects();
  } catch (err) {
    showToast("無法連線至伺服器，請確認後端已啟動");
  }

  // Restore saved user from localStorage
  const savedUserId = localStorage.getItem("voxlingo_user_id");
  if (savedUserId) {
    try {
      const r = await fetch(`/api/users/${savedUserId}`);
      if (r.ok) {
        const d = await r.json();
        setUser(d.user);
      }
    } catch {}
  }

  await loadDecks();
  await loadPhrases();
  initPracticeQueue();

  // Check URL ?join=123456
  const params = new URLSearchParams(window.location.search);
  const joinPin = params.get("join");
  if (joinPin) {
    document.getElementById("joinPinInput").value = joinPin;
    switchTab("arena");
    showToast(`已自動填入房號 ${joinPin}，輸入暱稱就能加入！`);
  } else {
    switchTab("translate");
  }
});

// ==================== UI HELPERS ====================
let toastTimer = null;
function showToast(msg) {
  const el = document.getElementById("toast");
  el.textContent = msg;
  el.classList.remove("hidden", "toast-enter");
  void el.offsetWidth;
  el.classList.add("toast-enter");
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => el.classList.add("hidden"), 3000);
}

function escapeHtml(str = "") {
  return String(str)
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

function langInfo(code) {
  return state.languages.find((l) => l.code === code) || { code, name: code, short: code, flag: "🌐" };
}

function switchTab(tab) {
  state.activeTab = tab;
  document.querySelectorAll(".tab-panel").forEach((p) => p.classList.add("hidden"));
  document.getElementById(`tab-${tab}`).classList.remove("hidden");

  document.querySelectorAll(".nav-btn").forEach((btn) => {
    const active = btn.dataset.nav === tab;
    btn.className = active
      ? "nav-btn px-4 py-2 rounded-xl text-sm font-black bg-white text-emerald-600 shadow-sm transition"
      : "nav-btn px-4 py-2 rounded-xl text-sm font-bold text-slate-500 hover:text-slate-800 transition";
  });
  document.querySelectorAll(".nav-btn-m").forEach((btn) => {
    const active = btn.dataset.nav === tab;
    btn.className = active
      ? "nav-btn-m flex flex-col items-center py-1.5 rounded-2xl text-[11px] font-black bg-emerald-50 text-emerald-600"
      : "nav-btn-m flex flex-col items-center py-1.5 rounded-2xl text-[11px] font-bold text-slate-400";
  });

  if (tab === "library") loadPhrases();
  if (tab === "practice") renderPracticeCard();
  if (tab === "arena") loadDecks();
}

function toggleMuteMode() {
  state.muteMode = !state.muteMode;
  const btn = document.getElementById("muteToggleBtn");
  const icon = document.getElementById("muteToggleIcon");
  const text = document.getElementById("muteToggleText");
  if (state.muteMode) {
    btn.className = "flex items-center gap-1 px-2.5 py-1.5 rounded-xl text-xs font-black border-2 border-violet-400 bg-violet-50 text-violet-700 transition";
    icon.textContent = "🔇";
    text.textContent = "無麥模式";
    showToast("已啟用「無麥克風降級模式」，口說題自動改為聽力選擇題");
  } else {
    btn.className = "flex items-center gap-1 px-2.5 py-1.5 rounded-xl text-xs font-bold border-2 border-slate-200 bg-white text-slate-600 hover:border-violet-300 transition";
    icon.textContent = "🎤";
    text.textContent = "語音開啟";
    showToast("已恢復麥克風語音模式");
  }
  renderPracticeCard();
  if (state.arena.snapshot) renderArenaStage();
}

function speakTTS(text, lang, rate = 1.0) {
  if (!text || !("speechSynthesis" in window)) {
    showToast("此瀏覽器不支援語音朗讀");
    return;
  }
  window.speechSynthesis.cancel();
  const utter = new SpeechSynthesisUtterance(text);
  utter.lang = lang;
  utter.rate = rate;
  const voices = window.speechSynthesis.getVoices();
  const match = voices.find((v) => v.lang.toLowerCase().startsWith(lang.split("-")[0].toLowerCase()));
  if (match) utter.voice = match;
  window.speechSynthesis.speak(utter);
}

// ==================== HYBRID AUTH ====================
function setUser(user) {
  state.user = user;
  if (user) {
    localStorage.setItem("voxlingo_user_id", user.id);
    document.getElementById("accountAvatar").textContent = user.avatar_emoji || "🦊";
    document.getElementById("accountName").textContent = user.display_name;
    document.getElementById("headerXp").textContent = user.xp;
    document.getElementById("headerStreak").textContent = user.streak_days;
    document.getElementById("userStatsPill").classList.remove("hidden");
    document.getElementById("userStatsPill").classList.add("flex");
  } else {
    localStorage.removeItem("voxlingo_user_id");
    document.getElementById("accountAvatar").textContent = "👤";
    document.getElementById("accountName").textContent = "遊客登入";
    document.getElementById("userStatsPill").classList.add("hidden");
  }
  renderAuthModalState();
}

function openAuthModal() {
  renderAuthModalState();
  document.getElementById("authModal").classList.remove("hidden");
}
function closeAuthModal() {
  document.getElementById("authModal").classList.add("hidden");
}
function renderAuthModalState() {
  if (state.user) {
    document.getElementById("authLoggedInBox").classList.remove("hidden");
    document.getElementById("authFormBox").classList.add("hidden");
    document.getElementById("modalAvatar").textContent = state.user.avatar_emoji || "🦊";
    document.getElementById("modalUserName").textContent = state.user.display_name;
    document.getElementById("modalUserEmail").textContent = state.user.email;
    document.getElementById("modalXp").textContent = state.user.xp;
    document.getElementById("modalStreak").textContent = state.user.streak_days;
  } else {
    document.getElementById("authLoggedInBox").classList.add("hidden");
    document.getElementById("authFormBox").classList.remove("hidden");
  }
}

async function loginDemoAccount() {
  const res = await fetch("/api/auth/login", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ email: "demo@voxlingo.app", displayName: "旅人小譯", avatarEmoji: "🦊" }),
  });
  const data = await res.json();
  setUser(data.user);
  closeAuthModal();
  await loadPhrases();
  await loadDecks();
  initPracticeQueue();
  showToast(`歡迎回來，${data.user.display_name}！已載入你的句庫與學習進度`);
}

async function submitEmailLogin() {
  const email = document.getElementById("authEmailInput").value.trim();
  const displayName = document.getElementById("authNameInput").value.trim();
  if (!email) return showToast("請先輸入 Email");
  const res = await fetch("/api/auth/login", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ email, displayName }),
  });
  if (!res.ok) {
    const err = await res.json();
    return showToast(err.detail || "登入失敗");
  }
  const data = await res.json();
  setUser(data.user);
  closeAuthModal();
  await loadPhrases();
  await loadDecks();
  initPracticeQueue();
  showToast(`登入成功！你好，${data.user.display_name}`);
}

function logoutUser() {
  setUser(null);
  closeAuthModal();
  loadPhrases();
  initPracticeQueue();
  showToast("已切換為遊客模式");
}

// ==================== TAB 1: VOICE TRANSLATOR ====================
function populateLanguageSelects() {
  const src = document.getElementById("srcLang");
  const tgt = document.getElementById("tgtLang");
  const opts = state.languages
    .map((l) => `<option value="${l.code}">${l.flag} ${l.name}</option>`)
    .join("");
  src.innerHTML = opts;
  tgt.innerHTML = opts;
  src.value = "zh-TW";
  tgt.value = "ja-JP";
}

function swapLanguages() {
  const src = document.getElementById("srcLang");
  const tgt = document.getElementById("tgtLang");
  const tmp = src.value;
  src.value = tgt.value;
  tgt.value = tmp;
  if (state.lastTranslation?.translatedText) {
    document.getElementById("sourceInput").value = state.lastTranslation.translatedText;
    runTranslation();
  }
}

function setTranslateMode(mode) {
  stopVoiceTranslate();
  state.translateMode = mode;
  const pttBtn = document.getElementById("modePttBtn");
  const streamBtn = document.getElementById("modeStreamBtn");
  const streamCard = document.getElementById("streamFeedCard");
  if (mode === "ptt") {
    pttBtn.className = "px-3 py-1.5 rounded-xl text-xs sm:text-sm font-bold bg-white text-emerald-600 shadow-sm transition";
    streamBtn.className = "px-3 py-1.5 rounded-xl text-xs sm:text-sm font-bold text-slate-500 transition";
    streamCard.classList.add("hidden");
    document.getElementById("micBtnLabel").textContent = "點擊開始語音翻譯";
  } else {
    streamBtn.className = "px-3 py-1.5 rounded-xl text-xs sm:text-sm font-bold bg-white text-violet-600 shadow-sm transition";
    pttBtn.className = "px-3 py-1.5 rounded-xl text-xs sm:text-sm font-bold text-slate-500 transition";
    streamCard.classList.remove("hidden");
    document.getElementById("micBtnLabel").textContent = "開啟即時串流字幕";
  }
}

function fillSample(text) {
  document.getElementById("sourceInput").value = text;
  runTranslation();
}

function clearTranslator() {
  document.getElementById("sourceInput").value = "";
  document.getElementById("translatedOutput").innerHTML =
    '<span class="text-slate-300 font-bold text-lg">說出或輸入一句話，馬上為你翻成多國語音 ✨</span>';
  document.getElementById("phoneticOutput").classList.add("hidden");
  document.getElementById("notesOutput").classList.add("hidden");
  document.getElementById("breakdownContainer").classList.add("hidden");
  document.getElementById("engineBadge").textContent = "待翻譯";
  state.lastTranslation = null;
}

function clearStreamFeed() {
  document.getElementById("streamFeedList").innerHTML =
    '<div class="text-slate-400 text-sm">字幕已清除，繼續說話即可即時翻譯...</div>';
}

function toggleVoiceTranslate() {
  if (state.isListening) {
    stopVoiceTranslate();
  } else {
    startVoiceTranslate();
  }
}

function startVoiceTranslate() {
  const SpeechRec = window.SpeechRecognition || window.webkitSpeechRecognition;
  if (!SpeechRec) {
    showToast("此瀏覽器不支援 Web Speech API，請改用 Chrome / Edge 或手動輸入文字");
    return;
  }
  const rec = new SpeechRec();
  rec.lang = document.getElementById("srcLang").value;
  rec.interimResults = true;
  rec.continuous = state.translateMode === "stream";
  state.recognition = rec;
  state.isListening = true;

  const btn = document.getElementById("micActionBtn");
  btn.classList.remove("btn-emerald");
  btn.classList.add("btn-coral", "mic-pulse");
  document.getElementById("micBtnLabel").textContent =
    state.translateMode === "stream" ? "停止串流字幕" : "聆聽中...點擊結束並翻譯";
  const wave = document.getElementById("micWave");
  wave.classList.remove("hidden");
  wave.classList.add("flex", "wave-active");
  document.getElementById("interimBadge").classList.remove("hidden");

  rec.onresult = (event) => {
    let interim = "";
    let finalChunk = "";
    for (let i = event.resultIndex; i < event.results.length; i++) {
      const t = event.results[i][0].transcript;
      if (event.results[i].isFinal) {
        finalChunk += t;
      } else {
        interim += t;
      }
    }

    if (interim) {
      document.getElementById("interimText").textContent = interim;
    }

    if (state.translateMode === "ptt") {
      const combined = (finalChunk || interim).trim();
      if (combined) document.getElementById("sourceInput").value = combined;
      if (finalChunk.trim()) {
        stopVoiceTranslate();
        runTranslation(true);
      }
    } else {
      // Streaming Subtitles with 700ms debounce or isFinal
      if (finalChunk.trim()) {
        clearTimeout(state.streamDebounceTimer);
        document.getElementById("sourceInput").value = finalChunk.trim();
        translateForStreamFeed(finalChunk.trim());
      } else if (interim.trim()) {
        clearTimeout(state.streamDebounceTimer);
        state.streamDebounceTimer = setTimeout(() => {
          if (state.isListening && interim.trim()) {
            document.getElementById("sourceInput").value = interim.trim();
            translateForStreamFeed(interim.trim());
          }
        }, 700);
      }
    }
  };

  rec.onerror = (e) => {
    if (e.error === "not-allowed") {
      showToast("麥克風權限被拒絕，請在瀏覽器網址列允許麥克風，或改用文字輸入");
    } else if (e.error !== "no-speech") {
      showToast(`語音辨識中斷 (${e.error})`);
    }
    stopVoiceTranslate();
  };

  rec.onend = () => {
    if (state.isListening && state.translateMode === "stream") {
      try {
        rec.start();
      } catch {
        stopVoiceTranslate();
      }
    } else {
      stopVoiceTranslate();
    }
  };

  try {
    rec.start();
  } catch {
    stopVoiceTranslate();
  }
}

function stopVoiceTranslate() {
  state.isListening = false;
  clearTimeout(state.streamDebounceTimer);
  if (state.recognition) {
    try {
      state.recognition.onend = null;
      state.recognition.stop();
    } catch {}
    state.recognition = null;
  }
  const btn = document.getElementById("micActionBtn");
  btn.classList.remove("btn-coral", "mic-pulse");
  btn.classList.add("btn-emerald");
  document.getElementById("micBtnLabel").textContent =
    state.translateMode === "stream" ? "開啟即時串流字幕" : "點擊開始語音翻譯";
  const wave = document.getElementById("micWave");
  wave.classList.add("hidden");
  wave.classList.remove("flex", "wave-active");
  document.getElementById("interimBadge").classList.add("hidden");
}

async function runTranslation(autoSpeak = false) {
  const text = document.getElementById("sourceInput").value.trim();
  const sourceLang = document.getElementById("srcLang").value;
  const targetLang = document.getElementById("tgtLang").value;
  if (!text) return showToast("請先說出或輸入想翻譯的句子");

  document.getElementById("engineBadge").textContent = "翻譯中...";
  try {
    const res = await fetch("/api/translate", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ text, sourceLang, targetLang }),
    });
    const data = await res.json();
    state.lastTranslation = {
      sourceLang,
      targetLang,
      sourceText: text,
      ...data,
    };

    document.getElementById("translatedOutput").textContent = data.translatedText;
    document.getElementById("engineBadge").textContent = data.cached ? "⚡ 快取命中" : `✨ ${data.engine}`;

    const pho = document.getElementById("phoneticOutput");
    if (data.phonetic) {
      pho.textContent = `🗣️ 讀音：${data.phonetic}`;
      pho.classList.remove("hidden");
    } else {
      pho.classList.add("hidden");
    }

    const notes = document.getElementById("notesOutput");
    if (data.notes) {
      notes.textContent = `💡 ${data.notes}`;
      notes.classList.remove("hidden");
    } else {
      notes.classList.add("hidden");
    }

    const bdCont = document.getElementById("breakdownContainer");
    const bdList = document.getElementById("breakdownList");
    if (data.breakdown && data.breakdown.length) {
      bdList.innerHTML = data.breakdown
        .map(
          (b) => `
          <div class="bg-white border border-emerald-200 rounded-xl px-2.5 py-1 text-xs">
            <span class="font-black text-emerald-700">${escapeHtml(b.term)}</span>
            ${b.reading ? `<span class="text-slate-400 ml-1">(${escapeHtml(b.reading)})</span>` : ""}
            <span class="text-slate-600 ml-1">${escapeHtml(b.meaning)}</span>
          </div>`
        )
        .join("");
      bdCont.classList.remove("hidden");
    } else {
      bdCont.classList.add("hidden");
    }

    if (autoSpeak && !state.muteMode) {
      speakTTS(data.translatedText, targetLang, 1.0);
    }
  } catch (err) {
    showToast("翻譯失敗，請檢查連線");
  }
}

async function translateForStreamFeed(text) {
  const sourceLang = document.getElementById("srcLang").value;
  const targetLang = document.getElementById("tgtLang").value;
  const res = await fetch("/api/translate", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ text, sourceLang, targetLang }),
  });
  const data = await res.json();
  state.lastTranslation = { sourceLang, targetLang, sourceText: text, ...data };
  document.getElementById("translatedOutput").textContent = data.translatedText;
  document.getElementById("engineBadge").textContent = data.cached ? "⚡ 快取" : `📡 ${data.engine}`;

  const list = document.getElementById("streamFeedList");
  if (list.children.length === 1 && list.children[0].classList.contains("text-slate-400")) {
    list.innerHTML = "";
  }
  const item = document.createElement("div");
  item.className = "bg-slate-800/90 border border-slate-700 rounded-2xl p-3 space-y-1";
  item.innerHTML = `
    <div class="text-xs text-slate-400">${escapeHtml(text)}</div>
    <div class="text-base font-black text-emerald-400">${escapeHtml(data.translatedText)}</div>
  `;
  list.prepend(item);
}

function speakCurrentTranslation(rate) {
  if (!state.lastTranslation?.translatedText) return showToast("尚未有翻譯結果");
  speakTTS(state.lastTranslation.translatedText, state.lastTranslation.targetLang, rate);
}

async function saveCurrentTranslation() {
  if (!state.lastTranslation?.translatedText) return showToast("請先翻譯一句話再收藏");
  if (!state.user) {
    openAuthModal();
    showToast("登入帳號（可一鍵用示範帳號）就能收藏進個人句庫喔！");
    return;
  }

  const t = state.lastTranslation;
  const res = await fetch("/api/phrases", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      userId: state.user.id,
      sourceLang: t.sourceLang,
      targetLang: t.targetLang,
      sourceText: t.sourceText,
      translatedText: t.translatedText,
      phonetic: t.phonetic || "",
      notes: t.notes || "",
      breakdown: t.breakdown || [],
      distractors: t.distractors || [],
    }),
  });
  const data = await res.json();
  if (data.duplicate) {
    showToast("這句話已經在你的個人句庫裡囉！");
  } else {
    if (data.user) setUser(data.user);
    showToast("⭐ 已收藏至個人句庫！獲得 +5 XP");
    await loadPhrases();
    initPracticeQueue();
  }
}

// ==================== TAB 2: LIBRARY ====================
async function loadPhrases() {
  const banner = document.getElementById("libraryGuestBanner");
  if (!state.user) {
    banner.classList.remove("hidden");
    state.phrases = [];
    renderLibrary();
    return;
  }
  banner.classList.add("hidden");
  const res = await fetch(`/api/phrases?userId=${state.user.id}`);
  const data = await res.json();
  state.phrases = data.phrases || [];
  renderLibrary();
}

function renderLibrary() {
  const filters = document.getElementById("libraryFilters");
  const langs = [{ code: "ALL", label: "🌍 全部語言" }, ...state.languages.map((l) => ({ code: l.code, label: `${l.flag} ${l.short}` }))];
  filters.innerHTML = langs
    .map(
      (f) => `
      <button onclick="setLibraryFilter('${f.code}')"
        class="px-3.5 py-1.5 rounded-full text-xs font-black transition ${
          state.libraryFilter === f.code
            ? "bg-emerald-500 text-white shadow"
            : "bg-white border-2 border-slate-200 text-slate-600 hover:border-emerald-300"
        }">${f.label}</button>`
    )
    .join("");

  const grid = document.getElementById("phrasesGrid");
  const items =
    state.libraryFilter === "ALL"
      ? state.phrases
      : state.phrases.filter((p) => p.targetLang === state.libraryFilter);

  if (!items.length) {
    grid.innerHTML = `
      <div class="md:col-span-2 bg-white rounded-3xl border-2 border-dashed border-slate-200 p-10 text-center space-y-2">
        <div class="text-4xl">✨</div>
        <div class="font-black text-slate-700">這裡還沒有收藏句子</div>
        <div class="text-sm text-slate-400">去「語音翻譯」說一句話並點擊 ⭐ 一鍵收藏吧！</div>
      </div>`;
    return;
  }

  grid.innerHTML = items
    .map((p) => {
      const li = langInfo(p.targetLang);
      const checked = state.selectedPhraseIds.has(p.id) ? "checked" : "";
      const stars = "★".repeat(p.masteryLevel) + "☆".repeat(5 - p.masteryLevel);
      return `
      <div class="bg-white rounded-3xl border-2 ${checked ? "border-violet-400 bg-violet-50/30" : "border-slate-100"} p-5 shadow-sm flex flex-col justify-between gap-3">
        <div class="space-y-2">
          <div class="flex items-center justify-between gap-2">
            <label class="flex items-center gap-2 cursor-pointer">
              <input type="checkbox" ${checked} onchange="togglePhraseSelect('${p.id}')" class="w-4 h-4 accent-violet-600" />
              <span class="px-2.5 py-0.5 rounded-full text-xs font-black bg-slate-100 text-slate-700">${li.flag} ${li.short}</span>
            </label>
            <span class="text-amber-400 text-sm tracking-widest" title="掌握度">${stars}</span>
          </div>
          <div class="text-sm font-bold text-slate-500">${escapeHtml(p.sourceText)}</div>
          <div class="text-lg font-black text-slate-900">${escapeHtml(p.translatedText)}</div>
          ${p.phonetic ? `<div class="text-xs font-bold text-violet-600">${escapeHtml(p.phonetic)}</div>` : ""}
          ${p.notes ? `<div class="text-xs text-slate-500 bg-slate-50 p-2 rounded-xl">${escapeHtml(p.notes)}</div>` : ""}
        </div>

        <div class="flex items-center gap-2 pt-2 border-t border-slate-100">
          <button onclick='speakTTS(${JSON.stringify(p.translatedText)}, "${p.targetLang}", 1.0)' class="btn-3d btn-slate px-2.5 py-1.5 rounded-xl text-xs font-bold">🔊 朗讀</button>
          <button onclick='speakTTS(${JSON.stringify(p.translatedText)}, "${p.targetLang}", 0.75)' class="btn-3d btn-slate px-2.5 py-1.5 rounded-xl text-xs font-bold">🐢 慢速</button>
          <button onclick="practiceSinglePhrase('${p.id}')" class="btn-3d btn-emerald px-3 py-1.5 rounded-xl text-xs font-black ml-auto">🦉 練這句</button>
          <button onclick="deletePhrase('${p.id}')" class="text-slate-300 hover:text-red-500 font-bold text-sm px-1.5" title="刪除">🗑️</button>
        </div>
      </div>`;
    })
    .join("");
}

function setLibraryFilter(code) {
  state.libraryFilter = code;
  renderLibrary();
}

function togglePhraseSelect(id) {
  if (state.selectedPhraseIds.has(id)) state.selectedPhraseIds.delete(id);
  else state.selectedPhraseIds.add(id);
  renderLibrary();
}

async function deletePhrase(id) {
  if (!state.user) return;
  await fetch(`/api/phrases/${id}?userId=${state.user.id}`, { method: "DELETE" });
  state.selectedPhraseIds.delete(id);
  showToast("已移除收藏句");
  await loadPhrases();
  initPracticeQueue();
}

function startPracticeFromLibrary() {
  initPracticeQueue();
  switchTab("practice");
}

function practiceSinglePhrase(id) {
  const idx = state.phrases.findIndex((p) => p.id === id);
  if (idx >= 0) {
    state.practiceQueue = [state.phrases[idx], ...state.phrases.filter((_, i) => i !== idx)];
    state.practiceIdx = 0;
    switchTab("practice");
  }
}

async function createDeckFromSelected() {
  if (!state.user) {
    openAuthModal();
    return showToast("請先登入帳號");
  }
  const ids = state.selectedPhraseIds.size ? Array.from(state.selectedPhraseIds) : state.phrases.map((p) => p.id);
  if (!ids.length) return showToast("句庫目前是空的，先收藏幾句翻譯吧！");

  const title = prompt("為這個 Kahoot 對戰題組取個名字：", `${state.user.display_name} 的專屬語音對戰`);
  if (!title) return;

  const res = await fetch("/api/decks/from-phrases", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ userId: state.user.id, title, phraseIds: ids }),
  });
  if (!res.ok) return showToast("建立題組失敗");
  const data = await res.json();
  await loadDecks();
  document.getElementById("deckSelect").value = data.deckId;
  switchTab("arena");
  showToast(`🎉 已用 ${data.questionCount} 個收藏句生成對戰題組，現在就能開房！`);
}

// ==================== TAB 3: DUOLINGO-STYLE PRACTICE ====================
function initPracticeQueue() {
  state.practiceQueue = state.phrases.length ? [...state.phrases] : [...GUEST_PRACTICE_ITEMS];
  state.practiceIdx = 0;
  renderPracticeCard();
}

function currentPracticeItem() {
  if (!state.practiceQueue.length) initPracticeQueue();
  return state.practiceQueue[state.practiceIdx % state.practiceQueue.length];
}

function renderPracticeCard() {
  const item = currentPracticeItem();
  if (!item) return;

  const total = state.practiceQueue.length;
  const current = (state.practiceIdx % total) + 1;
  document.getElementById("practiceProgressLabel").textContent = `關卡進度 ${current} / ${total}`;
  document.getElementById("practiceProgressBar").style.width = `${Math.round((current / total) * 100)}%`;

  const li = langInfo(item.targetLang);
  document.getElementById("practiceLangBadge").textContent = `${li.flag} ${li.name} 練習`;
  const lvl = item.masteryLevel || 0;
  document.getElementById("practiceMasteryStars").textContent = "★".repeat(lvl) + "☆".repeat(5 - lvl);

  document.getElementById("practiceSourceText").textContent = item.sourceText;
  document.getElementById("practiceTargetText").textContent = item.translatedText;
  document.getElementById("practicePhonetic").textContent = item.phonetic ? `🗣️ ${item.phonetic}` : "";
  document.getElementById("practiceNotes").textContent = item.notes ? `💡 ${item.notes}` : "";

  document.getElementById("practiceEvalResult").classList.add("hidden");
  document.getElementById("practiceAiEvalBtn").disabled = true;
  state.practiceAudioBlob = null;
  state.practiceTranscript = "";

  if (state.muteMode) {
    document.getElementById("practiceModeBadge").textContent = "🔇 無麥克風聽選模式";
    document.getElementById("practiceTargetBox").classList.add("hidden");
    document.getElementById("practiceSpeakingArea").classList.add("hidden");
    document.getElementById("practiceMuteArea").classList.remove("hidden");
    renderMuteQuizOptions(item);
  } else {
    document.getElementById("practiceModeBadge").textContent = "🎙️ 雙軌口說評分模式";
    document.getElementById("practiceTargetBox").classList.remove("hidden");
    document.getElementById("practiceSpeakingArea").classList.remove("hidden");
    document.getElementById("practiceMuteArea").classList.add("hidden");
  }
}

function renderMuteQuizOptions(item) {
  const opts = [item.translatedText, ...(item.distractors || [])].slice(0, 4);
  for (let i = opts.length - 1; i > 0; i--) {
    const j = Math.floor(Math.random() * (i + 1));
    [opts[i], opts[j]] = [opts[j], opts[i]];
  }
  const fb = document.getElementById("practiceMuteFeedback");
  fb.classList.add("hidden");

  document.getElementById("practiceMuteOptions").innerHTML = opts
    .map(
      (opt) => `
      <button onclick='answerMutePractice(${JSON.stringify(opt)})'
        class="btn-3d btn-slate text-left p-4 rounded-2xl font-bold text-base hover:border-violet-400">
        ${escapeHtml(opt)}
      </button>`
    )
    .join("");
}

async function answerMutePractice(chosen) {
  const item = currentPracticeItem();
  const isCorrect = chosen === item.translatedText;
  const fb = document.getElementById("practiceMuteFeedback");
  fb.classList.remove("hidden");
  if (isCorrect) {
    fb.className = "p-4 rounded-2xl font-black text-sm bg-emerald-50 border-2 border-emerald-300 text-emerald-800";
    fb.textContent = "🎉 答對了！發音與語意完全正確！";
    speakTTS(item.translatedText, item.targetLang, 1.0);
  } else {
    fb.className = "p-4 rounded-2xl font-black text-sm bg-red-50 border-2 border-red-200 text-red-700";
    fb.textContent = `💪 差一點！正確答案是：${item.translatedText}`;
  }
  await recordPracticeScore(item, "mute-quiz", isCorrect ? 100 : 30, { chosen });
}

function playPracticeTTS(rate) {
  const item = currentPracticeItem();
  if (item) speakTTS(item.translatedText, item.targetLang, rate);
}

function nextPracticeCard() {
  stopPracticeRecording();
  state.practiceIdx = (state.practiceIdx + 1) % Math.max(1, state.practiceQueue.length);
  renderPracticeCard();
}

async function togglePracticeSpeaking() {
  if (state.practiceListening) {
    stopPracticeRecording();
  } else {
    await startPracticeRecording();
  }
}

async function startPracticeRecording() {
  const item = currentPracticeItem();
  state.practiceListening = true;
  state.practiceTranscript = "";
  state.practiceAudioBlob = null;
  state.mediaChunks = [];

  const btn = document.getElementById("practiceMicBtn");
  btn.classList.remove("btn-emerald");
  btn.classList.add("btn-coral", "mic-pulse");
  document.getElementById("practiceMicLabel").textContent = "錄音評分中...說完請點停止";

  // Track 2: Start MediaRecorder in parallel for AI Audio Coach
  if (navigator.mediaDevices && navigator.mediaDevices.getUserMedia) {
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      const mr = new MediaRecorder(stream);
      state.mediaRecorder = mr;
      mr.ondataavailable = (e) => {
        if (e.data.size > 0) state.mediaChunks.push(e.data);
      };
      mr.onstop = () => {
        state.practiceAudioBlob = new Blob(state.mediaChunks, { type: mr.mimeType || "audio/webm" });
        stream.getTracks().forEach((t) => t.stop());
        document.getElementById("practiceAiEvalBtn").disabled = false;
      };
      mr.start();
    } catch {
      // Mic denied or unavailable
    }
  }

  // Track 1: Start Web Speech API for instant quick check
  const SpeechRec = window.SpeechRecognition || window.webkitSpeechRecognition;
  if (SpeechRec) {
    const rec = new SpeechRec();
    rec.lang = item.targetLang;
    rec.interimResults = true;
    state.recognition = rec;
    rec.onresult = (ev) => {
      let txt = "";
      for (let i = 0; i < ev.results.length; i++) {
        txt += ev.results[i][0].transcript;
      }
      state.practiceTranscript = txt.trim();
    };
    rec.onend = () => {
      if (state.practiceListening) stopPracticeRecording();
    };
    rec.onerror = () => stopPracticeRecording();
    try {
      rec.start();
    } catch {}
  } else {
    showToast("瀏覽器無即時語音辨識，已啟動錄音（停止後可按 AI 音訊精評）");
  }
}

async function stopPracticeRecording() {
  if (!state.practiceListening) return;
  state.practiceListening = false;

  const btn = document.getElementById("practiceMicBtn");
  btn.classList.remove("btn-coral", "mic-pulse");
  btn.classList.add("btn-emerald");
  document.getElementById("practiceMicLabel").textContent = "點擊開始跟讀錄音";

  if (state.recognition) {
    try {
      state.recognition.onend = null;
      state.recognition.stop();
    } catch {}
    state.recognition = null;
  }
  if (state.mediaRecorder && state.mediaRecorder.state !== "inactive") {
    try {
      state.mediaRecorder.stop();
    } catch {}
  }

  // Run Track 1 Quick Score immediately
  const item = currentPracticeItem();
  if (state.practiceTranscript) {
    const res = await fetch("/api/speech-eval/quick", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        expectedText: item.translatedText,
        spokenText: state.practiceTranscript,
        targetLang: item.targetLang,
      }),
    });
    const data = await res.json();
    renderEvalResult(data);
    await recordPracticeScore(item, "speaking-quick", data.overallScore, data);
  }
}

async function submitPracticeAudioToAI() {
  const item = currentPracticeItem();
  if (!state.practiceAudioBlob && !state.practiceTranscript) {
    return showToast("請先錄製一段發音");
  }
  const btn = document.getElementById("practiceAiEvalBtn");
  btn.textContent = "🤖 AI 分析中...";
  btn.disabled = true;

  const fd = new FormData();
  fd.append("expectedText", item.translatedText);
  fd.append("targetLang", item.targetLang);
  fd.append("transcript", state.practiceTranscript || "");
  if (state.practiceAudioBlob) {
    fd.append("audio", state.practiceAudioBlob, "speech.webm");
  }

  try {
    const res = await fetch("/api/speech-eval", { method: "POST", body: fd });
    const data = await res.json();
    renderEvalResult(data);
    await recordPracticeScore(item, "speaking-ai", data.overallScore, data);
  } catch {
    showToast("AI 評分請求失敗");
  } finally {
    btn.textContent = "🤖 AI 音訊精評";
    btn.disabled = false;
  }
}

function renderEvalResult(data) {
  const box = document.getElementById("practiceEvalResult");
  box.classList.remove("hidden");

  const score = data.overallScore ?? 0;
  const circle = document.getElementById("evalScoreCircle");
  circle.textContent = score;

  if (score >= 80) {
    box.className = "rounded-2xl border-2 border-emerald-300 bg-emerald-50 p-4 space-y-3";
    circle.className = "w-16 h-16 rounded-2xl flex items-center justify-center font-black text-2xl text-white bg-emerald-500 shadow";
    document.getElementById("evalTitle").textContent = "🌟 超棒的發音！";
  } else if (score >= 55) {
    box.className = "rounded-2xl border-2 border-amber-300 bg-amber-50 p-4 space-y-3";
    circle.className = "w-16 h-16 rounded-2xl flex items-center justify-center font-black text-2xl text-white bg-amber-500 shadow";
    document.getElementById("evalTitle").textContent = "👍 不錯喔，再練一次更順！";
  } else {
    box.className = "rounded-2xl border-2 border-red-200 bg-red-50 p-4 space-y-3";
    circle.className = "w-16 h-16 rounded-2xl flex items-center justify-center font-black text-2xl text-white bg-red-500 shadow";
    document.getElementById("evalTitle").textContent = "💪 加油！先聽 0.75x 慢速示範";
  }

  document.getElementById("evalPronScore").textContent = data.pronunciationScore ?? score;
  document.getElementById("evalFluencyScore").textContent = data.fluencyScore ?? score;
  document.getElementById("evalEngineTag").textContent = data.engine || "quick-track";
  document.getElementById("evalHeardText").textContent = data.heardText || "（未偵測到文字）";
  document.getElementById("evalFeedbackZh").textContent = data.feedbackZh || "";

  const hl = document.getElementById("evalWordHighlights");
  hl.innerHTML = (data.wordHighlights || [])
    .map((w) => {
      const cls =
        w.status === "correct"
          ? "bg-emerald-200 text-emerald-900"
          : w.status === "needs_work"
          ? "bg-amber-200 text-amber-900"
          : "bg-red-200 text-red-900";
      return `<span class="px-2.5 py-1 rounded-xl text-xs font-black ${cls}">${escapeHtml(w.word)}</span>`;
    })
    .join("");
}

async function recordPracticeScore(item, mode, score, feedback) {
  if (!state.user) return;
  const res = await fetch("/api/practice/submit", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      userId: state.user.id,
      phraseId: item.id,
      mode,
      score,
      feedback,
    }),
  });
  if (res.ok) {
    const data = await res.json();
    if (data.user) setUser(data.user);
    if (data.xpAwarded) showToast(`✨ 練習完成！獲得 +${data.xpAwarded} XP`);
  }
}

// ==================== TAB 4: KAHOOT LIVE ARENA ====================
function renderAvatarPicker() {
  const container = document.getElementById("avatarPicker");
  container.innerHTML = AVATARS.map(
    (a) => `
    <button type="button" onclick="selectAvatar('${a}')"
      class="w-10 h-10 rounded-xl text-xl flex items-center justify-center transition ${
        state.selectedAvatar === a ? "bg-amber-400 scale-110 shadow" : "bg-white/20 hover:bg-white/30"
      }">${a}</button>`
  ).join("");
}

function selectAvatar(emoji) {
  state.selectedAvatar = emoji;
  renderAvatarPicker();
}

async function loadDecks() {
  const url = state.user ? `/api/decks?userId=${state.user.id}` : "/api/decks";
  const res = await fetch(url);
  const data = await res.json();
  state.decks = data.decks || [];
  const sel = document.getElementById("deckSelect");
  sel.innerHTML = state.decks
    .map((d) => `<option value="${d.id}">${escapeHtml(d.title)}（${d.q_count} 題）</option>`)
    .join("");
}

async function createArenaRoom() {
  const deckId = document.getElementById("deckSelect").value;
  if (!deckId) return showToast("請先選擇對戰題組");
  const allowSpeaking = document.getElementById("allowSpeakingCheck").checked;
  const timeLimitSec = Number(document.getElementById("roomTimeLimit").value);

  const res = await fetch("/api/rooms", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      deckId,
      hostName: state.user ? state.user.display_name : "房主",
      allowSpeaking,
      timeLimitSec,
    }),
  });
  if (!res.ok) {
    const err = await res.json();
    return showToast(err.detail || "建立房間失敗");
  }
  const data = await res.json();
  state.arena.role = "host";
  state.arena.roomCode = data.roomCode;
  state.arena.hostToken = data.hostToken;
  state.arena.snapshot = data.snapshot;
  state.arena.submittedForIndex = -1;

  enterArenaStage();
  connectArenaWS();
  showToast(`🎉 房間建立成功！PIN 碼：${data.roomCode}`);
}

async function joinArenaRoom() {
  const code = document.getElementById("joinPinInput").value.trim();
  const nickname = document.getElementById("joinNickInput").value.trim() || (state.user?.display_name ?? "");
  if (code.length !== 6) return showToast("請輸入 6 位數房號");
  if (!nickname) return showToast("請輸入你的對戰暱稱");

  const res = await fetch(`/api/rooms/${code}/join`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      nickname,
      avatarEmoji: state.selectedAvatar,
      userId: state.user ? state.user.id : null,
      muteMode: state.muteMode,
    }),
  });
  if (!res.ok) {
    const err = await res.json();
    return showToast(err.detail || "加入房間失敗");
  }
  const data = await res.json();
  state.arena.role = "player";
  state.arena.roomCode = data.roomCode;
  state.arena.playerId = data.playerId;
  state.arena.playerToken = data.playerToken;
  state.arena.snapshot = data.snapshot;
  state.arena.submittedForIndex = -1;

  enterArenaStage();
  connectArenaWS();
  showToast(`⚡ 已加入房間 ${data.roomCode}！`);
}

function enterArenaStage() {
  document.getElementById("arenaHub").classList.add("hidden");
  document.getElementById("arenaStage").classList.remove("hidden");
  document.getElementById("stageRoleBadge").textContent =
    state.arena.role === "host" ? "👑 HOST 房主大螢幕" : "🎮 玩家控制器";
  document.getElementById("openSimPlayerBtn").classList.toggle("hidden", state.arena.role !== "host");
  renderArenaStage();
}

function leaveArenaRoom() {
  clearInterval(state.arena.countdownTimer);
  if (state.arena.ws) {
    try {
      state.arena.ws.close();
    } catch {}
  }
  state.arena = {
    role: null,
    roomCode: null,
    hostToken: null,
    playerId: null,
    playerToken: null,
    ws: null,
    snapshot: null,
    localCountdown: 0,
    countdownTimer: null,
    submittedForIndex: -1,
    lastResultMsg: null,
    speakingActive: false,
  };
  document.getElementById("arenaStage").classList.add("hidden");
  document.getElementById("arenaHub").classList.remove("hidden");
}

function openPlayerTab() {
  if (!state.arena.roomCode) return;
  window.open(`/?join=${state.arena.roomCode}`, "_blank");
}

function copyJoinLink() {
  const url = `${window.location.origin}/?join=${state.arena.roomCode}`;
  navigator.clipboard?.writeText(url);
  showToast(`已複製房間連結：${url}`);
}

function connectArenaWS() {
  const proto = location.protocol === "https:" ? "wss" : "ws";
  const q =
    state.arena.role === "host"
      ? `role=host`
      : `role=player&playerId=${encodeURIComponent(state.arena.playerId)}`;
  const ws = new WebSocket(`${proto}://${location.host}/ws/rooms/${state.arena.roomCode}?${q}`);
  state.arena.ws = ws;

  ws.onmessage = (event) => {
    const msg = JSON.parse(event.data);
    if (msg.type === "room_state") {
      const prevStatus = state.arena.snapshot?.status;
      const prevIdx = state.arena.snapshot?.currentIndex;
      state.arena.snapshot = msg;

      // New question started -> start countdown & auto-play listening TTS on Host
      if (msg.status === "QUESTION_ACTIVE" && (prevStatus !== "QUESTION_ACTIVE" || prevIdx !== msg.currentIndex)) {
        state.arena.localCountdown = msg.remainingSec;
        state.arena.lastResultMsg = null;
        startLocalArenaTimer();
        if (state.arena.role === "host" && msg.question?.questionType === "listening") {
          speakTTS(msg.question.promptText, msg.question.targetLang, 1.0);
        }
      }
      if (msg.status !== "QUESTION_ACTIVE") {
        clearInterval(state.arena.countdownTimer);
      }
      renderArenaStage();
    }
  };
}

function startLocalArenaTimer() {
  clearInterval(state.arena.countdownTimer);
  state.arena.countdownTimer = setInterval(() => {
    if (state.arena.localCountdown > 0) {
      state.arena.localCountdown -= 1;
      const el = document.getElementById("arenaCountdownNum");
      if (el) el.textContent = `${state.arena.localCountdown}s`;
    }
  }, 1000);
}

async function hostNextQuestion() {
  await fetch(`/api/rooms/${state.arena.roomCode}/next`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ hostToken: state.arena.hostToken }),
  });
}

async function hostRevealAnswer() {
  await fetch(`/api/rooms/${state.arena.roomCode}/reveal`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ hostToken: state.arena.hostToken }),
  });
}

async function playerSubmitAnswer(answerText, isSpoken = false) {
  const snap = state.arena.snapshot;
  if (!snap || state.arena.submittedForIndex === snap.currentIndex) return;
  state.arena.submittedForIndex = snap.currentIndex;

  const res = await fetch(`/api/rooms/${state.arena.roomCode}/answer`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      playerId: state.arena.playerId,
      playerToken: state.arena.playerToken,
      answerText,
      isSpoken,
    }),
  });
  if (res.ok) {
    const data = await res.json();
    state.arena.lastResultMsg = data;
    renderArenaStage();
  }
}

function startArenaSpeakingAnswer() {
  const SpeechRec = window.SpeechRecognition || window.webkitSpeechRecognition;
  const snap = state.arena.snapshot;
  if (!SpeechRec || !snap?.question) {
    return showToast("此瀏覽器不支援即時語音搶答，請直接點擊下方文字選項！");
  }
  const rec = new SpeechRec();
  rec.lang = snap.question.targetLang;
  rec.interimResults = false;
  state.arena.speakingActive = true;
  renderArenaStage();

  rec.onresult = (ev) => {
    const txt = ev.results[0][0].transcript.trim();
    state.arena.speakingActive = false;
    showToast(`語音辨識：${txt}`);
    playerSubmitAnswer(txt, true);
  };
  rec.onerror = () => {
    state.arena.speakingActive = false;
    showToast("語音未辨識成功，可直接點下方選項作答");
    renderArenaStage();
  };
  rec.onend = () => {
    state.arena.speakingActive = false;
  };
  rec.start();
}

function renderArenaStage() {
  const snap = state.arena.snapshot;
  if (!snap) return;

  document.getElementById("stageDeckTitle").textContent = snap.deckTitle;
  document.getElementById("stageRoomCode").textContent = snap.roomCode;
  document.getElementById("stagePlayerCount").textContent = snap.playerCount;

  const body = document.getElementById("stageBody");
  const isHost = state.arena.role === "host";

  // 1) LOBBY
  if (snap.status === "LOBBY") {
    const lanUrl = `http://${state.serverInfo.lanIp}:${state.serverInfo.port}/?join=${snap.roomCode}`;
    const playersHtml = snap.players.length
      ? snap.players
          .map(
            (p) => `
          <div class="bg-white border-2 border-violet-200 rounded-2xl px-4 py-2.5 flex items-center gap-2 font-black text-slate-800 shadow-sm">
            <span class="text-2xl">${escapeHtml(p.avatarEmoji)}</span>
            <span>${escapeHtml(p.nickname)}</span>
          </div>`
          )
          .join("")
      : `<div class="text-slate-400 font-bold py-6">等待玩家輸入房號加入中...（房主可點右上角「➕ 開新分頁模擬玩家加入」立即實測！）</div>`;

    body.innerHTML = `
      <div class="bg-gradient-to-br from-violet-50 to-white rounded-3xl border-2 border-violet-200 p-6 text-center space-y-6">
        <div class="space-y-2">
          <div class="text-xs font-extrabold uppercase tracking-widest text-violet-600">房間 PIN 碼</div>
          <div class="text-5xl sm:text-6xl font-black tracking-[0.2em] text-slate-900 select-all">${snap.roomCode}</div>
          <div class="flex flex-wrap justify-center gap-2 pt-1">
            <button onclick="copyJoinLink()" class="btn-3d btn-slate px-3.5 py-1.5 rounded-xl text-xs font-black">🔗 複製加入連結</button>
            <span class="text-xs font-bold text-slate-500 self-center">手機同 Wi-Fi：${escapeHtml(lanUrl)}</span>
          </div>
        </div>

        <div class="space-y-2">
          <div class="text-sm font-black text-slate-600">已加入大廳的玩家（${snap.playerCount} 人）</div>
          <div class="flex flex-wrap justify-center gap-3">${playersHtml}</div>
        </div>

        ${
          isHost
            ? `<button onclick="hostNextQuestion()" class="btn-3d btn-emerald px-10 py-4 rounded-2xl font-black text-xl">
                 🚀 開始對戰！（共 ${snap.totalQuestions} 題）
               </button>`
            : `<div class="inline-block bg-amber-100 text-amber-800 px-5 py-3 rounded-2xl font-black animate-pulse">
                 ✨ 已進入大廳！等待房主點擊開始遊戲...
               </div>`
        }
      </div>`;
    return;
  }

  // 2) QUESTION ACTIVE
  if (snap.status === "QUESTION_ACTIVE" && snap.question) {
    const q = snap.question;
    const typeLabel =
      q.questionType === "listening"
        ? "🎧 聽力搶答"
        : q.questionType === "speaking"
        ? "🎙️ 口說發音挑戰"
        : "⚡ 語意快譯";

    const meAnswered = !isHost && state.arena.submittedForIndex === snap.currentIndex;

    let actionArea = "";
    if (isHost) {
      actionArea = `
        <div class="grid sm:grid-cols-2 gap-3">
          ${q.options
            .map(
              (opt, idx) => `
              <div class="kahoot-${idx} text-white rounded-2xl p-4 font-black text-lg flex items-center gap-3">
                <span class="w-9 h-9 rounded-xl bg-black/20 flex items-center justify-center shrink-0">${KAHOOT_SHAPES[idx]}</span>
                <span>${escapeHtml(opt)}</span>
              </div>`
            )
            .join("")}
        </div>
        <div class="flex items-center justify-between pt-2">
          <div class="font-black text-slate-600">已作答人數：<span class="text-violet-600 text-xl">${snap.answeredCount}</span> / ${snap.playerCount}</div>
          <button onclick="hostRevealAnswer()" class="btn-3d btn-amber px-5 py-2.5 rounded-2xl font-black">提前公佈解答 →</button>
        </div>`;
    } else if (meAnswered) {
      actionArea = `
        <div class="bg-violet-50 border-2 border-violet-200 rounded-3xl p-8 text-center space-y-2">
          <div class="text-5xl">🔒</div>
          <div class="text-xl font-black text-violet-900">答案已鎖定！</div>
          <div class="text-sm font-bold text-violet-600">等待其他玩家作答與倒數結束...</div>
        </div>`;
    } else if (q.questionType === "speaking" && !state.muteMode) {
      actionArea = `
        <div class="space-y-4">
          <button onclick="startArenaSpeakingAnswer()"
            class="relative btn-3d ${state.arena.speakingActive ? "btn-coral mic-pulse" : "btn-emerald"} w-full py-6 rounded-3xl font-black text-xl">
            ${state.arena.speakingActive ? "🎙️ 正在聆聽你的發音..." : "🎙️ 點擊立刻說出目標外語搶分！"}
          </button>
          <div class="text-center text-xs font-bold text-slate-400">環境吵雜或不想開麥？也可以直接點下方 4 選 1 防呆選項：</div>
          <div class="grid sm:grid-cols-2 gap-3">
            ${q.options
              .map(
                (opt, idx) => `
                <button onclick='playerSubmitAnswer(${JSON.stringify(opt)}, false)'
                  class="btn-3d kahoot-${idx} text-white rounded-2xl p-4 font-black text-base text-left flex items-center gap-3">
                  <span class="w-8 h-8 rounded-xl bg-black/20 flex items-center justify-center shrink-0">${KAHOOT_SHAPES[idx]}</span>
                  <span>${escapeHtml(opt)}</span>
                </button>`
              )
              .join("")}
          </div>
        </div>`;
    } else {
      actionArea = `
        <div class="grid sm:grid-cols-2 gap-3">
          ${q.options
            .map(
              (opt, idx) => `
              <button onclick='playerSubmitAnswer(${JSON.stringify(opt)}, false)'
                class="btn-3d kahoot-${idx} text-white rounded-2xl p-5 font-black text-lg text-left flex items-center gap-3">
                <span class="w-9 h-9 rounded-xl bg-black/20 flex items-center justify-center shrink-0">${KAHOOT_SHAPES[idx]}</span>
                <span>${escapeHtml(opt)}</span>
              </button>`
            )
            .join("")}
        </div>`;
    }

    body.innerHTML = `
      <div class="bg-white rounded-3xl border-2 border-slate-100 p-6 shadow-sm space-y-5">
        <div class="flex items-center justify-between gap-3">
          <span class="px-3.5 py-1.5 rounded-full bg-violet-100 text-violet-700 font-black text-xs">
            第 ${q.index + 1} / ${q.total} 題 ・ ${typeLabel}
          </span>
          <div id="arenaCountdownNum" class="px-4 py-1.5 rounded-2xl bg-red-500 text-white font-black text-xl shadow">
            ${state.arena.localCountdown}s
          </div>
        </div>

        <div class="bg-slate-50 rounded-3xl p-6 text-center space-y-3 border-2 border-slate-100">
          ${
            q.questionType === "listening"
              ? `<div class="text-sm font-bold text-slate-500">請仔細聆聽語音，選出正確中文翻譯！</div>
                 <button onclick='speakTTS(${JSON.stringify(q.promptText)}, "${q.targetLang}", 1.0)' class="btn-3d btn-purple px-6 py-3 rounded-2xl font-black text-lg">🔊 播放聽力語音</button>
                 <button onclick='speakTTS(${JSON.stringify(q.promptText)}, "${q.targetLang}", 0.75)' class="btn-3d btn-slate px-4 py-3 rounded-2xl font-black text-sm ml-2">🐢 0.75x</button>`
              : `<div class="text-2xl sm:text-3xl font-black text-slate-900">${escapeHtml(q.promptText)}</div>`
          }
          ${q.questionType === "speaking" && q.phonetic ? `<div class="text-sm font-bold text-violet-600">發音提示：${escapeHtml(q.phonetic)}</div>` : ""}
        </div>

        ${actionArea}
      </div>`;
    return;
  }

  // 3) QUESTION RESULT & LEADERBOARD
  if (snap.status === "QUESTION_RESULT" && snap.question) {
    const q = snap.question;
    const me = !isHost ? snap.players.find((p) => p.id === state.arena.playerId) : null;
    const maxVotes = Math.max(1, ...Object.values(snap.optionCounts || {}));

    body.innerHTML = `
      <div class="space-y-5">
        ${
          me
            ? `<div class="rounded-3xl p-5 text-white text-center shadow-lg ${me.lastCorrect ? "bg-emerald-500" : "bg-coral bg-red-500"}">
                 <div class="text-3xl font-black">${me.lastCorrect ? `🎉 答對了！+${me.lastPoints} 分` : "😢 差一點！下次加快速度"}</div>
                 <div class="text-sm font-bold opacity-90 mt-1">目前總分：${me.totalScore} 分 ・ 🔥 連對 x${me.currentStreak}</div>
               </div>`
            : ""
        }

        <div class="bg-white rounded-3xl border-2 border-slate-100 p-6 space-y-5 shadow-sm">
          <div class="flex flex-wrap items-center justify-between gap-2">
            <div>
              <div class="text-xs font-extrabold text-slate-400">正確答案</div>
              <div class="text-2xl font-black text-emerald-600">${escapeHtml(q.correctAnswer)}</div>
              ${q.phonetic ? `<div class="text-xs font-bold text-violet-600 mt-0.5">${escapeHtml(q.phonetic)}</div>` : ""}
            </div>
            <button onclick='speakTTS(${JSON.stringify(q.questionType === "listening" ? q.promptText : q.correctAnswer)}, "${q.targetLang}", 1.0)'
              class="btn-3d btn-slate px-3.5 py-2 rounded-xl text-xs font-black">🔊 聽正確發音</button>
          </div>

          <!-- Vote Bar Chart -->
          <div class="grid grid-cols-2 sm:grid-cols-4 gap-3">
            ${q.options
              .map((opt, idx) => {
                const count = snap.optionCounts?.[opt] || 0;
                const pct = Math.round((count / maxVotes) * 100);
                const isRight = opt === q.correctAnswer;
                return `
                <div class="bg-slate-50 rounded-2xl p-3 border-2 ${isRight ? "border-emerald-400 bg-emerald-50" : "border-slate-100"} flex flex-col justify-between gap-2">
                  <div class="flex items-center justify-between text-xs font-black">
                    <span>${KAHOOT_SHAPES[idx]} ${isRight ? "✅" : ""}</span>
                    <span>${count} 人</span>
                  </div>
                  <div class="h-20 bg-slate-200 rounded-xl flex items-end overflow-hidden">
                    <div class="kahoot-${idx} w-full transition-all duration-500" style="height: ${Math.max(12, pct)}%"></div>
                  </div>
                  <div class="text-xs font-bold text-slate-700 line-clamp-2">${escapeHtml(opt)}</div>
                </div>`;
              })
              .join("")}
          </div>

          <!-- Top 5 Leaderboard -->
          <div class="space-y-2 pt-2">
            <div class="text-sm font-black text-slate-700">🏆 即時排行榜（Top 5）</div>
            <div class="space-y-2">
              ${snap.players
                .slice(0, 5)
                .map(
                  (p, i) => `
                  <div class="flex items-center justify-between bg-slate-50 rounded-2xl px-4 py-2.5 font-bold">
                    <div class="flex items-center gap-3">
                      <span class="w-7 h-7 rounded-xl bg-violet-600 text-white text-xs font-black flex items-center justify-center">#${i + 1}</span>
                      <span class="text-xl">${escapeHtml(p.avatarEmoji)}</span>
                      <span class="font-black text-slate-800">${escapeHtml(p.nickname)}</span>
                      ${p.currentStreak >= 2 ? `<span class="text-xs bg-amber-100 text-amber-700 px-2 py-0.5 rounded-full font-black">🔥 x${p.currentStreak}</span>` : ""}
                    </div>
                    <div class="font-black text-violet-700">${p.totalScore} 分</div>
                  </div>`
                )
                .join("")}
            </div>
          </div>

          ${
            isHost
              ? `<button onclick="hostNextQuestion()" class="btn-3d btn-purple w-full py-4 rounded-2xl font-black text-lg">
                   ${snap.currentIndex + 1 >= snap.totalQuestions ? "🏆 查看最終頒獎台！" : "下一題 →"}
                 </button>`
              : `<div class="text-center text-sm font-bold text-slate-400">等待房主切換下一題...</div>`
          }
        </div>
      </div>`;
    return;
  }

  // 4) FINISHED PODIUM
  if (snap.status === "FINISHED") {
    const top3 = snap.players.slice(0, 3);
    const medals = ["🥇", "🥈", "🥉"];
    body.innerHTML = `
      <div class="bg-gradient-to-br from-violet-600 via-indigo-700 to-slate-900 text-white rounded-3xl p-8 text-center space-y-6 shadow-xl">
        <div class="space-y-1">
          <div class="text-sm font-extrabold uppercase tracking-widest text-amber-300">GAME OVER</div>
          <h2 class="text-3xl sm:text-4xl font-black">🏆 最終對戰頒獎台 🏆</h2>
        </div>

        <div class="grid sm:grid-cols-3 gap-4 items-end max-w-2xl mx-auto pt-4">
          ${top3
            .map(
              (p, i) => `
              <div class="bg-white/15 backdrop-blur rounded-3xl p-5 border border-white/20 ${i === 0 ? "sm:order-2 sm:scale-105 bg-amber-400/20 border-amber-300" : i === 1 ? "sm:order-1" : "sm:order-3"}">
                <div class="text-4xl mb-1">${medals[i]}</div>
                <div class="text-4xl mb-2">${escapeHtml(p.avatarEmoji)}</div>
                <div class="font-black text-lg truncate">${escapeHtml(p.nickname)}</div>
                <div class="text-amber-300 font-black text-2xl mt-1">${p.totalScore} 分</div>
              </div>`
            )
            .join("")}
        </div>

        <div class="pt-4">
          <button onclick="leaveArenaRoom()" class="btn-3d btn-amber text-slate-900 px-8 py-3.5 rounded-2xl font-black text-lg">
            返回競技場大廳
          </button>
        </div>
      </div>`;
  }
}
