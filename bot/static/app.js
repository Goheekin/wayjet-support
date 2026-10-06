// WayJet Help chat page. Talks to bot/server.py: /api/start, /api/chat, /api/feedback.
// The conversation is kept in this browser (localStorage) so a reload doesn't lose it;
// "Clear chat" empties it here. The server's log keeps its own record either way.
// With ROUTING_SWITCH=on on the server, a Matcher / Classifier / Both switch picks how typed
// questions are routed (for testing), and each reply shows which one answered and its score.
// With ACCOUNT_TOKEN_BOX=on, a box takes a wayjet-client sign-in token (testing only), sent as
// `Authorization: Bearer …` so replies can greet the user by name and show their real balance.
// It's kept in sessionStorage (this tab only) and never sent anywhere but this bot's server.

const UI = {
  en: {
    placeholder: "Type your question…",
    subtitle: "Guides for billing, API keys and the Playground",
    note: "Guides only: I can't see your account. Never share your API key or password here.",
    helpful: "Was this helpful?",
    error: "Sorry, something went wrong. Please try again.",
    clear: "Clear chat",
    confirmClear: "Tap again to clear",
  },
  zh: {
    placeholder: "输入你的问题…",
    subtitle: "账单、API 密钥和 Playground 使用指南",
    note: "仅提供指南：我无法查看你的账户。请勿在这里发送 API 密钥或密码。",
    helpful: "这个回答有帮助吗？",
    error: "抱歉，出了点问题，请重试。",
    clear: "清空聊天",
    confirmClear: "再点一次确认清空",
  },
};

const LANG_KEY = "wayjet-help-lang";
const CHAT_KEY = "wayjet-help-chat";
const ROUTING_KEY = "wayjet-help-routing";
const TOKEN_KEY = "wayjet-help-token";

const log = document.getElementById("log");
const form = document.getElementById("composer");
const input = document.getElementById("input");
const sendBtn = document.getElementById("send");
const clearBtn = document.getElementById("clear-chat");
const routingSeg = document.getElementById("routing-seg");
const tokenBar = document.getElementById("token-bar");
const tokenStatus = document.getElementById("token-status");
const tokenInput = document.getElementById("token-input");
const tokenDisconnect = document.getElementById("token-disconnect");

let lang = load(LANG_KEY) || ((navigator.language || "").startsWith("zh") ? "zh" : "en");
let sessionId = null;
let items = [];        // [{who: "user", text} | {who: "bot", reply}] in display order
let busy = false;
let routing = null;    // set only when the server has the routing switch on
let token = loadSession(TOKEN_KEY);   // sign-in token from the testing box (cleared if the box is off)
let accountName = null;

function load(key) { try { return localStorage.getItem(key); } catch { return null; } }
function save(key, value) { try { localStorage.setItem(key, value); } catch { /* private mode */ } }
function forget(key) { try { localStorage.removeItem(key); } catch { /* private mode */ } }
function loadSession(key) { try { return sessionStorage.getItem(key); } catch { return null; } }
function saveSession(key, value) {
  try { value ? sessionStorage.setItem(key, value) : sessionStorage.removeItem(key); } catch { /* private mode */ }
}
function newId() {
  return (crypto.randomUUID && crypto.randomUUID()) || Math.random().toString(36).slice(2) + Date.now().toString(36);
}
function persist() { save(CHAT_KEY, JSON.stringify({ sessionId, lang, items })); }

// ── Tiny markdown: **bold**, `code`, "- " and "1. " lists, blank-line paragraphs ──
function escapeHtml(s) {
  return s.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;");
}
function inline(s) {
  return escapeHtml(s).replace(/\*\*(.+?)\*\*/g, "<strong>$1</strong>").replace(/`(.+?)`/g, "<code>$1</code>");
}
function markdown(text) {
  let html = "";
  for (const block of text.split(/\n\s*\n/)) {
    let list = null, para = [];
    const flushPara = () => { if (para.length) { html += `<p>${para.join("<br>")}</p>`; para = []; } };
    const flushList = () => { if (list) { html += `<${list.tag}>${list.items.join("")}</${list.tag}>`; list = null; } };
    for (const line of block.split("\n")) {
      const m = line.match(/^(- |\d+\. )(.*)$/);
      if (m) {
        const tag = m[1] === "- " ? "ul" : "ol";
        flushPara();
        if (!list || list.tag !== tag) { flushList(); list = { tag, items: [] }; }
        list.items.push(`<li>${inline(m[2])}</li>`);
      } else {
        flushList();
        para.push(inline(line));
      }
    }
    flushList();
    flushPara();
  }
  return html;
}

// ── Rendering ──
function el(tag, cls, html) {
  const node = document.createElement(tag);
  if (cls) node.className = cls;
  if (html !== undefined) node.innerHTML = html;
  return node;
}

function scrollDown() { log.scrollTop = log.scrollHeight; }

function renderUser(text) {
  const row = el("div", "row user");
  const stack = el("div", "stack");
  const bubble = el("div", "bubble");
  bubble.textContent = text;
  stack.append(bubble);
  row.append(stack);
  log.append(row);
}

function chipButtons(chips) {
  const wrap = el("div", "chips");
  for (const c of chips) {
    const b = el("button", "chip" + (c.id === "__all__" ? " more" : ""));
    b.type = "button";
    b.textContent = c.label;
    b.onclick = () => send(c.label, c.id);
    wrap.append(b);
  }
  return wrap;
}

function renderBot(reply) {
  const row = el("div", "row bot");
  row.append(el("div", "avatar", "W"));
  const stack = el("div", "stack");
  stack.append(el("div", "bubble", markdown(reply.text)));
  for (const g of reply.groups || []) {
    stack.append(el("p", "group-title", escapeHtml(g.title)));
    stack.append(chipButtons(g.chips));
  }
  if (reply.debug) {
    const score = reply.debug.score == null ? "" : ` · score ${reply.debug.score}`;
    stack.append(el("div", "debug", escapeHtml(reply.debug.routing + score)));
  }
  if (reply.sign_in) {
    const wrap = el("div", "chips");
    const link = el("a", "chip signin");
    link.href = reply.sign_in.url;
    link.target = "_blank";
    link.rel = "noopener";
    link.textContent = reply.sign_in.label;
    wrap.append(link);
    stack.append(wrap);
  }
  if (reply.chips && reply.chips.length) stack.append(chipButtons(reply.chips));
  if (reply.feedback) stack.append(feedbackRow(reply));
  row.append(stack);
  log.append(row);
}

function addUser(text) {
  // Saved together with its reply (in addBot), so a reload mid-request doesn't leave a question unanswered.
  items.push({ who: "user", text });
  renderUser(text);
  scrollDown();
}

function addBot(reply) {
  items.push({ who: "bot", reply });
  persist();
  renderBot(reply);
  scrollDown();
}

function feedbackRow(reply) {
  const replyLang = UI[reply.lang] ? reply.lang : lang;
  const row = el("div", "feedback");
  row.append(el("span", "", escapeHtml(UI[replyLang].helpful)));
  for (const [label, helpful] of [["👍", true], ["👎", false]]) {
    const b = el("button");
    b.type = "button";
    b.textContent = label;
    b.setAttribute("aria-label", helpful ? "Helpful" : "Not helpful");
    b.onclick = async () => {
      row.remove();
      reply.feedback = false;   // don't ask again after a reload
      persist();
      const res = await post("/api/feedback", { session_id: sessionId, turn_id: reply.turn_id, intent: reply.intent, helpful, lang: replyLang });
      if (res) addBot(res);
    };
    row.append(b);
  }
  return row;
}

function showTyping() {
  const row = el("div", "row bot typing");
  row.append(el("div", "avatar", "W"));
  row.append(el("div", "bubble", "<span></span><span></span><span></span>"));
  log.append(row);
  scrollDown();
  return row;
}

// ── Server calls ──
async function post(path, body) {
  try {
    const headers = { "Content-Type": "application/json" };
    if (token) headers.Authorization = `Bearer ${token}`;
    const res = await fetch(path, { method: "POST", headers, body: JSON.stringify(body) });
    if (!res.ok) throw new Error(res.status);
    return await res.json();
  } catch (e) {
    renderBot({ text: UI[lang].error, chips: [] });
    scrollDown();
    return null;
  }
}

const pause = (ms) => new Promise((r) => setTimeout(r, ms));

async function send(text, intent) {
  if (busy || !text.trim()) return;
  busy = true;
  sendBtn.disabled = true;
  addUser(text);
  const typing = showTyping();
  const [reply] = await Promise.all([
    post("/api/chat", { session_id: sessionId, lang, text, intent: intent || null, routing }),
    pause(450),
  ]);
  typing.remove();
  if (reply) addBot(reply);
  if (reply) showAccount(reply.account);
  busy = false;
  sendBtn.disabled = false;
  input.focus();
}

async function startChat(clearedSession = null) {
  sessionId = newId();
  items = [];
  forget(CHAT_KEY);
  log.innerHTML = "";
  const typing = showTyping();
  const [reply] = await Promise.all([
    post("/api/start", { session_id: sessionId, lang, cleared: clearedSession }),
    pause(300),
  ]);
  typing.remove();
  if (reply) addBot(reply);
  if (reply) showAccount(reply.account);
}

function restoreChat() {
  let saved = null;
  try { saved = JSON.parse(load(CHAT_KEY)); } catch { saved = null; }
  if (!saved || saved.lang !== lang || !Array.isArray(saved.items) || !saved.items.length) return false;
  sessionId = saved.sessionId;
  items = saved.items;
  for (const item of items) item.who === "user" ? renderUser(item.text) : renderBot(item.reply);
  scrollDown();
  return true;
}

function applyLang() {
  document.documentElement.lang = lang === "zh" ? "zh-CN" : "en";
  input.placeholder = UI[lang].placeholder;
  document.querySelectorAll("[data-i18n]").forEach((n) => { n.textContent = UI[lang][n.dataset.i18n]; });
  document.querySelectorAll("#lang-seg button").forEach((b) => b.setAttribute("aria-pressed", String(b.dataset.lang === lang)));
}

// ── Clear chat: first tap asks, second tap (within 3 s) clears ──
let confirmTimer = null;
function resetClearButton() {
  clearTimeout(confirmTimer);
  confirmTimer = null;
  clearBtn.classList.remove("confirm");
  clearBtn.querySelector("span").textContent = UI[lang].clear;
}
clearBtn.addEventListener("click", () => {
  if (busy) return;
  if (!confirmTimer) {
    clearBtn.classList.add("confirm");
    clearBtn.querySelector("span").textContent = UI[lang].confirmClear;
    confirmTimer = setTimeout(resetClearButton, 3000);
    return;
  }
  resetClearButton();
  startChat(sessionId);
});

// ── Events ──
form.addEventListener("submit", (e) => {
  e.preventDefault();
  // While the bot is still answering, leave the text in the box instead of clearing it
  // (send() would ignore it, and the message would be lost).
  if (busy || !input.value.trim()) return;
  const text = input.value;
  input.value = "";
  input.style.height = "";
  send(text, null);
});
input.addEventListener("keydown", (e) => {
  if (e.key === "Enter" && !e.shiftKey && !e.isComposing) { e.preventDefault(); form.requestSubmit(); }
});
input.addEventListener("input", () => {
  input.style.height = "auto";
  input.style.height = Math.min(input.scrollHeight, 140) + "px";
});
document.querySelectorAll("#lang-seg button").forEach((b) => b.addEventListener("click", () => {
  if (b.dataset.lang === lang) return;
  lang = b.dataset.lang;
  save(LANG_KEY, lang);
  applyLang();
  resetClearButton();
  startChat();
}));

// ── Routing switch (testing only) ──
function showRouting() {
  routingSeg.querySelectorAll("button").forEach((b) => b.setAttribute("aria-pressed", String(b.dataset.routing === routing)));
}
async function chooseRouting(choice) {
  const buttons = routingSeg.querySelectorAll("button");
  buttons.forEach((b) => { b.disabled = true; });
  const res = await post("/api/routing", { routing: choice });   // loads the classifier if needed
  buttons.forEach((b) => { b.disabled = false; });
  if (!res) return;
  routing = res.routing;
  save(ROUTING_KEY, routing);
  showRouting();
  if (res.error) { renderBot({ text: res.error, chips: [] }); scrollDown(); }
}
async function setupRouting() {
  let cfg = null;
  try { cfg = await (await fetch("/api/config")).json(); } catch { return; }
  if (!cfg || !cfg.routing_switch) return;
  routingSeg.hidden = false;
  routing = cfg.routing;
  showRouting();
  routingSeg.querySelectorAll("button").forEach((b) => b.addEventListener("click", () => {
    if (b.dataset.routing !== routing && !busy) chooseRouting(b.dataset.routing);
  }));
  const saved = load(ROUTING_KEY);
  if (saved && saved !== routing) chooseRouting(saved);
}

// ── Sign-in token box (testing only) ──
const ACCOUNT_STATUS = {
  signed_out: "Not signed in",
  expired: "Session expired: paste a new token",
  error: "Couldn't reach wayjet-api (check WAYJET_API_URL)",
};
function showAccount(acct) {
  if (tokenBar.hidden || !acct) return;
  const ok = acct.state === "ok";
  if (acct.name) accountName = acct.name;
  if (!ok) accountName = null;
  tokenStatus.textContent = ok ? `Signed in as ${accountName || "your account"}` : ACCOUNT_STATUS[acct.state] || "";
  tokenStatus.classList.toggle("ok", ok);
  tokenInput.hidden = ok;
  document.getElementById("token-connect").hidden = ok;
  tokenDisconnect.hidden = !token;
}
function useToken(value) {
  token = value || null;
  saveSession(TOKEN_KEY, token);
  resetClearButton();
  startChat(sessionId);   // a fresh chat, so the greeting shows who is signed in
}
async function setupTokenBox() {
  let cfg = null;
  try { cfg = await (await fetch("/api/config")).json(); } catch { return; }
  if (!cfg || !cfg.token_box) { token = null; return; }
  tokenBar.hidden = false;
  tokenBar.addEventListener("submit", (e) => {
    e.preventDefault();
    const value = tokenInput.value.trim().replace(/^Bearer\s+/i, "");
    tokenInput.value = "";
    if (value && !busy) useToken(value);
  });
  tokenDisconnect.addEventListener("click", () => { if (!busy) useToken(null); });
  // A restored chat keeps its saved token; it's checked again on the next new chat or balance question.
  showAccount({ state: token ? "ok" : "signed_out", name: null });
}

applyLang();
setupRouting();
setupTokenBox();
if (!restoreChat()) startChat();
