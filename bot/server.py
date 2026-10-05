"""WayJet help assistant: a guidance-only support chat (no AI model).

Users tap a topic chip or type a question; the reply is a written guide from answers.py.
Every message and every 👍/👎 is appended to logs/conversations.jsonl.

How typed questions are routed to a guide is set by ROUTING in .env:
    matcher     (default) bot/matcher.py: meaning model + keywords + error codes
    classifier  the trained classifier from notebooks/train_classifier.ipynb (bot/classifier.py)
    both        the matcher, with the classifier's opinion added to its scores
If the classifier can't be loaded, the server says so and uses the matcher.

    .venv\\Scripts\\python -m uvicorn bot.server:app --port 8765
    then open http://localhost:8765
"""

import json
import os
import re
import sys
import threading
import uuid
from datetime import UTC, datetime
from pathlib import Path

from dotenv import load_dotenv
from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "dataset"))
load_dotenv(ROOT / ".env")

from intents import INTENTS, NO_MATCH, STARTER_CHIPS  # noqa: E402

from .answers import ANSWERS, SUPPORT_CONTACT, TEXT, TOPIC_GROUPS  # noqa: E402
from .classifier import load_classifier  # noqa: E402
from .matcher import build_matcher, error_code_topic  # noqa: E402
from .semantic import load_embedder  # noqa: E402

missing = set(INTENTS) - set(ANSWERS)
assert not missing, f"no answer written for: {missing}"

LOG_FILE = ROOT / "logs" / "conversations.jsonl"
STATIC = Path(__file__).with_name("static")
ALL_TOPICS = "__all__"
CLARIFY_CHIPS = ["out_of_balance_error", "rate_limit_error", "api_errors", "add_credits", "talk_to_human"]

matcher = build_matcher(INTENTS, NO_MATCH, embed=load_embedder())


def choose_routing():
    requested = os.environ.get("ROUTING", "matcher").strip().lower()
    if requested not in ("matcher", "classifier", "both"):
        print(f"[routing] unknown ROUTING={requested!r}; expected matcher, classifier or both")
        requested = "matcher"
    loaded = load_classifier() if requested != "matcher" else None
    routing = requested if requested == "matcher" or loaded else "matcher"
    if routing != requested:
        print(f"[routing] {requested} unavailable, using matcher")
    print(f"[routing] typed questions are routed by: {routing}")
    return routing, loaded


ROUTING, classifier = choose_routing()
log_lock = threading.Lock()
app = FastAPI(title="WayJet help assistant")


@app.middleware("http")
async def revalidate_page_files(request, call_next):
    """Make browsers check for a newer chat page and script on every load (an unchanged file costs
    only a quick "not modified"), so users never keep running an old version after an update."""
    response = await call_next(request)
    if request.url.path == "/" or request.url.path.startswith("/static/"):
        response.headers["Cache-Control"] = "no-cache"
    return response


class ChatIn(BaseModel):
    session_id: str
    lang: str = "en"
    text: str = ""
    intent: str | None = None   # set when the user tapped a chip


class FeedbackIn(BaseModel):
    session_id: str
    turn_id: str
    intent: str | None = None
    helpful: bool
    lang: str = "en"


class StartIn(BaseModel):
    session_id: str
    lang: str = "en"
    cleared: str | None = None  # the session the user just cleared, if any


def redact(text):
    """Keep secrets and personal details out of the log."""
    text = re.sub(r"sk-[A-Za-z0-9_\-]{6,}", "sk-[redacted]", text)
    text = re.sub(r"[\w.+-]+@[\w-]+\.[\w.]+", "[email]", text)
    return re.sub(r"\b(?:\d[ -]?){12,19}\b", "[number]", text)


def log(event):
    event = {"ts": datetime.now(UTC).isoformat(timespec="seconds"), **event}
    with log_lock, LOG_FILE.open("a", encoding="utf-8") as f:
        f.write(json.dumps(event, ensure_ascii=False) + "\n")


def lang_of(text, fallback):
    return "zh" if re.search(r"[一-鿿]", text) else ("en" if text.strip() else fallback)


def chip(intent, lang):
    if intent == ALL_TOPICS:
        return {"id": ALL_TOPICS, "label": "All topics" if lang == "en" else "所有主题"}
    return {"id": intent, "label": INTENTS[intent]["label"][lang]}


def chips(intents, lang, all_topics=True):
    out = [chip(i, lang) for i in intents]
    return out + [chip(ALL_TOPICS, lang)] if all_topics else out


def answer_reply(intent, lang):
    body = ANSWERS[intent][lang].replace("{support}", SUPPORT_CONTACT[lang])
    return {"kind": "answer", "intent": intent, "text": body,
            "chips": chips(INTENTS[intent]["follow_ups"], lang), "feedback": True}


def reply_for(kind, intent, suggestions, lang):
    if kind == "answer":
        return answer_reply(intent, lang)
    if kind == "topics":
        groups = [{"title": title[lang], "chips": chips(ids, lang, all_topics=False)} for title, ids in TOPIC_GROUPS]
        return {"kind": "topics", "text": TEXT["all_topics"][lang], "groups": groups, "chips": []}
    if kind == "suggest":
        offered = [*suggestions, *(["talk_to_human"] if "talk_to_human" not in suggestions else [])]
        return {"kind": "suggest", "text": TEXT["suggest"][lang], "chips": chips(offered, lang)}
    if kind == "clarify":
        return {"kind": "clarify", "text": TEXT["clarify"][lang], "chips": chips(CLARIFY_CHIPS, lang)}
    return {"kind": "fallback", "text": TEXT["fallback"][lang], "chips": chips(STARTER_CHIPS, lang)}


def route(text):
    """Typed question -> (kind, intent, suggestions, score), using the ROUTING chosen at start-up.
    score is the matcher's best score, or the classifier's confidence in "classifier" mode."""
    if ROUTING == "classifier" and classifier:
        code_topic = error_code_topic(text)
        if code_topic:
            return "answer", code_topic, [], None
        kind, intent, suggestions, confidence = classifier.decide(text)
        return kind, intent, suggestions, round(confidence, 3)
    probs = classifier.probabilities(text) if ROUTING == "both" and classifier else None
    kind, intent, suggestions = matcher.decide(text, probs)
    return kind, intent, suggestions, round(matcher.match(text).score, 3)


@app.post("/api/start")
def start(body: StartIn):
    lang = body.lang if body.lang in ("en", "zh") else "en"
    if body.cleared:
        # Clearing only empties the user's screen; the record of that chat stays in the log.
        log({"event": "chat_cleared", "session_id": body.cleared})
    log({"event": "session_start", "session_id": body.session_id, "lang": lang})
    return {"text": TEXT["greeting"][lang], "chips": chips(STARTER_CHIPS, lang)}


@app.post("/api/chat")
def chat(body: ChatIn):
    ui_lang = body.lang if body.lang in ("en", "zh") else "en"
    text = body.text.strip()[:2000]
    score = None
    if body.intent == ALL_TOPICS:
        kind, intent, suggestions, entry = "topics", None, [], "chip"
        lang = ui_lang
    elif body.intent in INTENTS:
        kind, intent, suggestions, entry = "answer", body.intent, [], "chip"
        lang = ui_lang
    else:
        entry = "typed"
        lang = lang_of(text, ui_lang)
        kind, intent, suggestions, score = route(text)

    reply = reply_for(kind, intent, suggestions, lang)
    turn_id = uuid.uuid4().hex[:12]
    log({"event": "message", "session_id": body.session_id, "turn_id": turn_id, "lang": lang, "entry": entry,
         "user_text": redact(text), "reply": reply["kind"], "intent": intent, "score": score,
         "routing": ROUTING if entry == "typed" else None,
         "suggested": [c["id"] for c in reply["chips"]] if kind == "suggest" else []})
    return {"turn_id": turn_id, "lang": lang, **reply}


@app.post("/api/feedback")
def feedback(body: FeedbackIn):
    lang = body.lang if body.lang in ("en", "zh") else "en"
    log({"event": "feedback", "session_id": body.session_id, "turn_id": body.turn_id, "intent": body.intent,
         "helpful": body.helpful})
    if body.helpful:
        return {"text": TEXT["feedback_yes"][lang], "chips": []}
    return {"text": TEXT["feedback_no"][lang], "chips": chips(["talk_to_human"], lang)}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


app.mount("/static", StaticFiles(directory=STATIC), name="static")
