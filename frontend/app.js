/* ═══════════════════════════════════════════════
   ClarifAI v2 — Application JavaScript
   ✦ Chat + RAG steps + TTS voix féminine
   ═══════════════════════════════════════════════ */

const API = "http://localhost:8000";

// ── State ─────────────────────────────────────────
let chatHistory  = [];
let isStreaming   = false;
let currentBotEl = null;
let currentText  = "";
let ttsEnabled   = false;
let currentUtter = null;

// Stockage du texte brut de chaque bulle bot (pour le bouton 🔊 individuel)
// Clé = data-msg-id (string), valeur = texte brut
const msgTextMap = new Map();
let msgIdCounter = 0;

// ── DOM ───────────────────────────────────────────
const $  = id => document.getElementById(id);
const msgs      = $("messages");
const chatArea  = $("chatArea");
const welcomeEl = $("welcome");
const inputEl   = $("userInput");
const sendBtn   = $("sendBtn");
const ragPanel  = $("ragPanel");
const ragSteps  = $("ragSteps");
const statusDot = $("statusDot");
const statusTxt = $("statusText");
const ttsToggle = $("ttsToggle");
const ttsBar    = $("ttsBar");

// ── Init ──────────────────────────────────────────
document.addEventListener("DOMContentLoaded", () => {
  checkStatus();
  loadProcedures();
  setInterval(checkStatus, 30000);

  // Délégation d'événement pour les boutons 🔊 — évite tout problème de guillemets
  msgs.addEventListener("click", e => {
    const btn = e.target.closest(".tts-btn");
    if (!btn) return;
    const id  = btn.dataset.msgId;
    const txt = id ? msgTextMap.get(id) : null;
    if (txt) speakText(txt, true);
  });
});

// ── Status check ──────────────────────────────────
async function checkStatus() {
  try {
    const r = await fetch(`${API}/health`, { signal: AbortSignal.timeout(4000) });
    const d = await r.json();
    if (d.rag === "ready" && d.llm === "ready") {
      setStatus("online", "Serveur connecté ✓");
    } else if (d.llm !== "ready") {
      setStatus("error", "LLM non connecté");
    } else {
      setStatus("error", "RAG non chargé");
    }
  } catch {
    setStatus("error", "Serveur hors ligne");
  }
}

function setStatus(type, text) {
  statusDot.className = `dot ${type === "online" ? "online" : "error"}`;
  statusTxt.textContent = text;
}

// ── Load sidebar procedures ───────────────────────
async function loadProcedures() {
  const nav = $("procNav");
  try {
    const r = await fetch(`${API}/procedures`);
    const d = await r.json();
    nav.innerHTML = "";
    d.procedures.forEach((p, i) => {
      const el = document.createElement("div");
      el.className = "proc-item";
      el.style.animationDelay = `${i * 45}ms`;
      el.innerHTML = `
        <div class="proc-icon">${p.icon}</div>
        <div>
          <div class="proc-title">${p.title}</div>
          <div class="proc-cat">${p.category}</div>
        </div>`;
      el.onclick = () => {
        document.querySelectorAll(".proc-item").forEach(x => x.classList.remove("active"));
        el.classList.add("active");
        sendQ(p.query);
        if (window.innerWidth <= 768) toggleSidebar();
      };
      nav.appendChild(el);
    });
  } catch {
    nav.innerHTML = `<div style="font-size:12px;color:var(--text-light);padding:10px;text-align:center">Serveur non disponible</div>`;
  }
}

// ── TTS ───────────────────────────────────────────

// Cache des voix disponibles — rechargé à chaque voiceschanged
let cachedVoices = [];

function loadVoices() {
  if (!window.speechSynthesis) return;
  const v = window.speechSynthesis.getVoices();
  if (v.length > 0) cachedVoices = v;
}

// Charger les voix dès que le navigateur les rend disponibles
if (window.speechSynthesis) {
  window.speechSynthesis.addEventListener("voiceschanged", loadVoices);
  loadVoices(); // tentative synchrone (fonctionne sur Firefox et Safari)
}

function getFemaleVoice() {
  if (cachedVoices.length === 0) loadVoices();
  const voices = cachedVoices;
  return (
    voices.find(v => v.lang.startsWith("fr") && /female|femme|woman/i.test(v.name)) ||
    voices.find(v => v.lang.startsWith("fr") && /Amelie|Marie|Julie|Celine|Lucile|Lea|Manon|Audrey|Claire|Florence/i.test(v.name)) ||
    voices.find(v => v.lang === "fr-FR" && /google/i.test(v.name)) ||
    voices.find(v => v.lang.startsWith("fr")) ||
    undefined
  );
}

function toggleTTS() {
  ttsEnabled = !ttsEnabled;
  ttsToggle.classList.toggle("tts-active", ttsEnabled);
  ttsToggle.title = ttsEnabled ? "Désactiver la lecture auto" : "Activer la lecture auto";
  if (!ttsEnabled) stopTTS();
}

// force=true → le bouton 🔊 individuel lit toujours, même si le toggle auto est off
function speakText(text, force = false) {
  if (!window.speechSynthesis) {
    alert("Votre navigateur ne supporte pas la synthèse vocale.");
    return;
  }
  if (!ttsEnabled && !force) return;

  stopTTS();

  const clean = text
    .replace(/<[^>]*>/g, " ")
    .replace(/[^\p{L}\p{N}\s.,;:!?()\-'«»]/gu, " ")
    .replace(/\*\*(.*?)\*\*/g, "$1")
    .replace(/\*(.*?)\*/g, "$1")
    .replace(/#+\s/g, "")
    .replace(/\n{2,}/g, ". ")
    .replace(/\n/g, ", ")
    .replace(/\s{2,}/g, " ")
    .trim();

  if (!clean) return;

  currentUtter = new SpeechSynthesisUtterance(clean);
  currentUtter.lang   = "fr-FR";
  currentUtter.rate   = 0.90;
  currentUtter.pitch  = 1.20;
  currentUtter.volume = 1.0;

  const femaleVoice = getFemaleVoice();
  if (femaleVoice) currentUtter.voice = femaleVoice;

  currentUtter.onstart = () => ttsBar.classList.add("show");
  currentUtter.onend   = () => ttsBar.classList.remove("show");
  currentUtter.onerror = (e) => {
    console.warn("TTS error:", e.error);
    ttsBar.classList.remove("show");
  };

  // Workaround Chrome : délai après cancel() pour éviter le blocage silencieux
  setTimeout(() => {
    if (window.speechSynthesis) window.speechSynthesis.speak(currentUtter);
  }, 120);
}

function stopTTS() {
  if (window.speechSynthesis) window.speechSynthesis.cancel();
  ttsBar.classList.remove("show");
}

// ── Message sending ───────────────────────────────
function sendQ(text) {
  inputEl.value = text;
  sendMessage();
}

function handleKey(e) {
  if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); sendMessage(); }
}

function autoResize(el) {
  el.style.height = "auto";
  el.style.height = Math.min(el.scrollHeight, 180) + "px";
}

async function sendMessage() {
  const text = inputEl.value.trim();
  if (!text || isStreaming) return;

  welcomeEl.style.display = "none";

  appendMsg("user", text);
  chatHistory.push({ role: "user", content: text });

  inputEl.value = "";
  inputEl.style.height = "auto";
  setStreaming(true);

  currentText  = "";
  currentBotEl = appendMsg("bot", "", true);

  ragSteps.innerHTML = "";
  ragPanel.classList.add("show");

  try {
    const resp = await fetch(`${API}/chat/stream`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ message: text, history: chatHistory.slice(-8) }),
    });
    if (!resp.ok) throw new Error(`HTTP ${resp.status}`);

    const reader  = resp.body.getReader();
    const decoder = new TextDecoder();
    let   buf     = "";
    let   sources = [];

    while (true) {
      const { done, value } = await reader.read();
      if (done) break;
      buf += decoder.decode(value, { stream: true });
      const lines = buf.split("\n");
      buf = lines.pop();
      for (const line of lines) {
        if (!line.startsWith("data: ")) continue;
        try {
          const p = JSON.parse(line.slice(6));
          handlePayload(p, s => { sources = s; });
        } catch {}
      }
    }

    finalizeBot(sources);

  } catch (err) {
    const bubble = currentBotEl?.querySelector(".msg-bubble");
    if (bubble) bubble.innerHTML = `<span style="color:#D63A8A">⚠️ Erreur de connexion. Assurez-vous que le serveur tourne sur <strong>localhost:8000</strong>.</span>`;
  } finally {
    setStreaming(false);
    ragPanel.classList.remove("show");
    scrollDown();
  }
}

// ── SSE payload ───────────────────────────────────
function handlePayload(p, setSources) {
  if (p.type === "thinking") {
    addRagStep(p.text);
  } else if (p.type === "start") {
    if (p.sources?.length) setSources(p.sources);
  } else if (p.type === "token") {
    currentText += p.text;
    updateBotBubble(currentText);
    scrollDown();
  } else if (p.type === "done") {
    if (p.sources?.length) setSources(p.sources);
  }
}

function addRagStep(text) {
  const el = document.createElement("div");
  el.className = "rag-step";
  el.innerHTML = `<div class="rag-step-dot">✓</div><span>${text}</span>`;
  ragSteps.appendChild(el);
}

// ── Rendering ─────────────────────────────────────
function appendMsg(role, text, streaming = false) {
  const wrap = document.createElement("div");
  wrap.className = `msg ${role}`;

  const avatar = document.createElement("div");
  avatar.className = "msg-avatar";
  avatar.innerHTML = role === "user" ? "U" : "🌸";

  const body   = document.createElement("div");
  body.className = "msg-body";

  const bubble = document.createElement("div");
  bubble.className = "msg-bubble";

  if (role === "user") {
    bubble.innerHTML = escHtml(text);
  } else if (streaming) {
    bubble.innerHTML = '<span class="cursor"></span>';
  } else {
    bubble.innerHTML = renderMd(text);
  }

  body.appendChild(bubble);
  wrap.appendChild(avatar);
  wrap.appendChild(body);
  msgs.appendChild(wrap);
  scrollDown();
  return wrap;
}

function updateBotBubble(text) {
  if (!currentBotEl) return;
  const b = currentBotEl.querySelector(".msg-bubble");
  if (b) b.innerHTML = renderMd(text) + '<span class="cursor"></span>';
}

function finalizeBot(sources) {
  if (!currentBotEl) return;
  const b = currentBotEl.querySelector(".msg-bubble");

  if (b && currentText) {
    // Générer un id unique pour ce message
    const msgId = String(++msgIdCounter);
    msgTextMap.set(msgId, currentText); // stocker le texte brut dans la Map

    let html = renderMd(currentText);

    if (sources?.length) {
      const tags = sources.map(s =>
        `<span class="source-tag">📄 ${escHtml(s.title)} <span class="source-score">${s.score}%</span></span>`
      ).join("");
      html += `<div class="sources-block"><div class="sources-label">🔗 Sources RAG consultées</div>${tags}</div>`;
    }

    // Bouton TTS avec data-msg-id — PAS d'onclick inline, évite tous les bugs de guillemets
    html += `<button class="tts-btn" title="Écouter la réponse" data-msg-id="${msgId}">🔊</button>`;
    b.innerHTML = html;

    chatHistory.push({ role: "assistant", content: currentText });

    if (ttsEnabled) speakText(currentText, true);
  }

  currentBotEl = null;
  currentText  = "";
}

// ── Markdown renderer ─────────────────────────────
function renderMd(text) {
  if (!text) return "";
  let h = escHtml(text);
  h = h.replace(/\*\*(.*?)\*\*/g, "<strong>$1</strong>");
  h = h.replace(/\*(.*?)\*/g, "<em>$1</em>");
  h = h.replace(/^(\d+)\.\s(.+)$/gm, "<li>$2</li>");
  h = h.replace(/^[-•]\s(.+)$/gm, "<li>$1</li>");
  h = h.replace(/(<li>[\s\S]*?<\/li>\n?)+/g, m => `<ol>${m}</ol>`);
  h = h.replace(/\n{2,}/g, "</p><p>");
  h = h.replace(/\n/g, "<br>");
  return `<p>${h}</p>`;
}

function escHtml(t) {
  return t.replace(/&/g,"&amp;").replace(/</g,"&lt;").replace(/>/g,"&gt;").replace(/"/g,"&quot;");
}

// ── Utils ─────────────────────────────────────────
function setStreaming(v) {
  isStreaming = v;
  sendBtn.disabled = v;
  inputEl.disabled = v;
}

function scrollDown() {
  chatArea.scrollTo({ top: chatArea.scrollHeight, behavior: "smooth" });
}

function clearChat() {
  if (isStreaming) return;
  stopTTS();
  msgs.innerHTML = "";
  chatHistory = [];
  msgTextMap.clear();
  welcomeEl.style.display = "";
  document.querySelectorAll(".proc-item").forEach(x => x.classList.remove("active"));
}

function newChat() { clearChat(); }

function toggleSidebar() {
  document.getElementById("sidebar").classList.toggle("open");
}
