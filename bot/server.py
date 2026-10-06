"""WayJet help assistant: a guidance-only support chat (no AI model).

Users tap a topic chip or type a question; the reply is a written guide from answers.py.
Every message and every 👍/👎 is appended to logs/conversations.jsonl.

How typed questions are routed to a guide is set by ROUTING in .env:
    matcher     (default) bot/matcher.py: meaning model + keywords + error codes
    classifier  the trained classifier from notebooks/train_classifier.ipynb (bot/classifier.py)
    both        the matcher, with the classifier's opinion added to its scores
If the classifier can't be loaded, the server says so and uses the matcher.

ROUTING_SWITCH=on in .env adds a Matcher / Classifier / Both switch to the chat page, for testing:
each message is then routed the way the switch says, without restarting. Keep it off for real users.

The bot replies in English and Chinese only (bot/language.py). A message written only in another
alphabet (Korean, Thai…) gets an "English and 中文 only" reply; a mixed or mostly-foreign one is
still routed, and gets that reply only if no guide fits.

Comments are answered as comments (bot/sentiment.py): praise gets thanks back, a complaint gets an
apology and the way to a person, and a question asked in frustration gets its guide with an apology
above it. Each typed message logs its `sentiment` (positive, negative or null).

Signed-in replies (bot/account.py): with WAYJET_API_URL set, a request carrying the user's token
(`Authorization: Bearer …`, sent by wayjet-client or the testing box) gets a greeting by name and
their real balance on balance questions. Without a token the balance guide says to sign in, with
a button to WAYJET_LOGIN_URL. ACCOUNT_TOKEN_BOX=on adds a box to paste a token, for testing.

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
from fastapi import FastAPI, Header, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "dataset"))
load_dotenv(ROOT / ".env")

from intents import COMMENTS, INTENTS, NEGATIVE_WORDS, NO_MATCH, STARTER_CHIPS  # noqa: E402

from . import account  # noqa: E402
from .answers import ANSWERS, SUPPORT_CONTACT, TEXT, TOPIC_GROUPS  # noqa: E402
from .classifier import load_classifier  # noqa: E402
from .language import build_language_check  # noqa: E402
from .matcher import build_matcher, comment_kind, error_code_topic  # noqa: E402
from .sentiment import ToneCheck  # noqa: E402
from .semantic import load_embedder  # noqa: E402

missing = set(INTENTS) - set(ANSWERS)
assert not missing, f"no answer written for: {missing}"

LOG_FILE = ROOT / "logs" / "conversations.jsonl"
STATIC = Path(__file__).with_name("static")
ALL_TOPICS = "__all__"
CLARIFY_CHIPS = ["out_of_balance_error", "rate_limit_error", "api_errors", "add_credits", "talk_to_human"]

ROUTINGS = ("matcher", "classifier", "both")
matcher = build_matcher(INTENTS, NO_MATCH, embed=load_embedder(), comments=COMMENTS)
tone = ToneCheck(NEGATIVE_WORDS)
languages = build_language_check(INTENTS, NO_MATCH)
def env_on(name):
    return os.environ.get(name, "off").strip().lower() in ("1", "on", "true", "yes")


ROUTING_SWITCH = env_on("ROUTING_SWITCH")
ACCOUNT_TOKEN_BOX = env_on("ACCOUNT_TOKEN_BOX")
LOGIN_URL = os.environ.get("WAYJET_LOGIN_URL", "").strip()
classifier = None
classifier_lock = threading.Lock()


def get_classifier():
    """The trained classifier, loaded on first use (a few seconds). None if it can't be loaded."""
    global classifier
    with classifier_lock:
        if classifier is None:
            classifier = load_classifier()
        return classifier


def choose_routing():
    requested = os.environ.get("ROUTING", "matcher").strip().lower()
    if requested not in ROUTINGS:
        print(f"[routing] unknown ROUTING={requested!r}; expected matcher, classifier or both")
        requested = "matcher"
    routing = requested if requested == "matcher" or get_classifier() else "matcher"
    if routing != requested:
        print(f"[routing] {requested} unavailable, using matcher")
    print(f"[routing] typed questions are routed by: {routing}"
          + (" (switch on the chat page: on)" if ROUTING_SWITCH else ""))
    return routing


ROUTING = choose_routing()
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
    routing: str | None = None  # from the chat page's switch; used only when ROUTING_SWITCH is on


class FeedbackIn(BaseModel):
    session_id: str
    turn_id: str
    intent: str | None = None
    helpful: bool
    lang: str = "en"


class RoutingIn(BaseModel):
    routing: str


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
    offered = [*suggestions, *(["talk_to_human"] if "talk_to_human" not in suggestions else [])]
    if kind == "suggest":
        return {"kind": "suggest", "text": TEXT["suggest"][lang], "chips": chips(offered, lang)}
    if kind == "clarify":
        return {"kind": "clarify", "text": TEXT["clarify"][lang], "chips": chips(CLARIFY_CHIPS, lang)}
    if kind == "comment":
        if suggestions == ["positive"]:
            return {"kind": "comment", "sentiment": "positive", "text": TEXT["comment_positive"][lang],
                    "chips": chips(STARTER_CHIPS, lang)}
        return {"kind": "comment", "sentiment": "negative", "text": TEXT["comment_negative"][lang],
                "chips": chips(CLARIFY_CHIPS, lang)}
    if kind == "unsupported":
        offered = offered if suggestions else STARTER_CHIPS
        return {"kind": "unsupported", "text": TEXT["unsupported_language"][lang], "chips": chips(offered, lang)}
    return {"kind": "fallback", "text": TEXT["fallback"][lang], "chips": chips(STARTER_CHIPS, lang)}


def route(text, routing=None):
    """Typed question -> (kind, intent, suggestions, score). routing: "matcher", "classifier" or
    "both"; the ROUTING chosen at start-up when not given. score is the matcher's best score, or the
    classifier's confidence in "classifier" mode."""
    routing = routing or ROUTING
    classifier = get_classifier() if routing != "matcher" else None
    if routing == "classifier" and classifier:
        code_topic = error_code_topic(text)
        if code_topic:
            return "answer", code_topic, [], None
        kind, intent, suggestions, confidence = classifier.decide(text)
        return kind, intent, suggestions, round(confidence, 3)
    probs = classifier.probabilities(text) if routing == "both" and classifier else None
    kind, intent, suggestions = matcher.decide(text, probs)
    return kind, intent, suggestions, round(matcher.match(text).score, 3)


def route_typed(text, routing, ui_lang):
    """Typed question -> (kind, intent, suggestions, score, reply language, language info, sentiment).
    Only English and Chinese are answered: a message written only in another alphabet isn't routed,
    and a mostly-foreign one that gets no clear guide is told so. Praise and complaints are comments
    (kind "comment", suggestions [sentiment]); sentiment is "positive", "negative" or None."""
    info = languages.analyze(text)
    lang = info.reply_lang(ui_lang)
    if info.foreign_script_only:
        return "unsupported", None, [], None, lang, info, None
    comment = comment_kind(matcher, text)
    if comment:
        return "comment", None, [comment], None, lang, info, comment
    kind, intent, suggestions, score = route(text, routing)
    sentiment = "negative" if tone.frustrated(text) else None
    if sentiment and kind in ("clarify", "fallback"):
        # "this stupid thing doesn't work": an apology and the clarifying chips, not "no guide".
        return "comment", None, ["negative"], score, lang, info, sentiment
    if info.mostly_other and kind in ("suggest", "clarify", "fallback"):
        kind, suggestions = "unsupported", suggestions if kind == "suggest" else []
    return kind, intent, suggestions, score, lang, info, sentiment


def chosen_routing(requested):
    """The routing for this message: the chat page's switch if it's on and usable, else ROUTING."""
    if not ROUTING_SWITCH or requested not in ROUTINGS:
        return ROUTING
    return requested if requested == "matcher" or get_classifier() else "matcher"


def display_name(info):
    """The user's name for the greeting, kept to plain text (it goes into a formatted reply)."""
    name = re.sub(r"[*`\\]", "", str((info or {}).get("name") or "")).strip()
    return name[:60] or None


def personalise(reply, intent, lang, token):
    """Balance questions get the real balance when signed in, or a line saying to sign in.
    Returns the account state to log ("ok", "signed_out", "expired", "error"), or None."""
    if intent != "check_balance" or not account.api_url():
        return None
    found = account.balance(token)
    if found.state == account.OK:
        line = TEXT["balance_ok"][lang].format(amount=account.format_usd((found.data or {})["balance_usd"]))
    else:
        line = TEXT[f"balance_{found.state}"][lang]
        if found.state in (account.SIGNED_OUT, account.EXPIRED) and LOGIN_URL:
            reply["sign_in"] = {"url": LOGIN_URL, "label": TEXT["sign_in"][lang]}
    reply["text"] = line + "\n\n" + reply["text"]
    return found.state


@app.get("/api/config")
def config():
    return {"routing_switch": ROUTING_SWITCH, "routing": ROUTING, "token_box": ACCOUNT_TOKEN_BOX}


@app.post("/api/routing")
def set_routing(body: RoutingIn):
    """Checks the switch's choice before it's used, loading the classifier if needed (a few seconds)."""
    if not ROUTING_SWITCH:
        raise HTTPException(404)
    if body.routing not in ROUTINGS:
        raise HTTPException(400, f"routing must be one of {', '.join(ROUTINGS)}")
    routing = chosen_routing(body.routing)
    error = None if routing == body.routing else ("The classifier couldn't be loaded (see the server's output), "
                                                  "so the matcher is used.")
    return {"routing": routing, "error": error}


@app.post("/api/start")
def start(body: StartIn, authorization: str | None = Header(default=None)):
    lang = body.lang if body.lang in ("en", "zh") else "en"
    if body.cleared:
        # Clearing only empties the user's screen; the record of that chat stays in the log.
        log({"event": "chat_cleared", "session_id": body.cleared})
    token = account.bearer_token(authorization)
    found = account.profile(token) if token else account.Lookup(account.SIGNED_OUT)
    name = display_name(found.data) if found.state == account.OK else None
    log({"event": "session_start", "session_id": body.session_id, "lang": lang, "account": found.state})
    text = TEXT["greeting_named"][lang].format(name=name) if name else TEXT["greeting"][lang]
    return {"text": text, "chips": chips(STARTER_CHIPS, lang), "account": {"state": found.state, "name": name}}


@app.post("/api/chat")
def chat(body: ChatIn, authorization: str | None = Header(default=None)):
    ui_lang = body.lang if body.lang in ("en", "zh") else "en"
    text = body.text.strip()[:2000]
    score = info = routing = sentiment = None
    if body.intent == ALL_TOPICS:
        kind, intent, suggestions, entry = "topics", None, [], "chip"
        lang = ui_lang
    elif body.intent in INTENTS:
        kind, intent, suggestions, entry = "answer", body.intent, [], "chip"
        lang = ui_lang
    else:
        entry = "typed"
        routing = chosen_routing(body.routing)
        kind, intent, suggestions, score, lang, info, sentiment = route_typed(text, routing, ui_lang)

    reply = reply_for(kind, intent, suggestions, lang)
    account_state = personalise(reply, intent, lang, account.bearer_token(authorization)) if kind == "answer" else None
    if kind == "answer" and sentiment == "negative":
        reply["text"] = TEXT["frustrated_note"][lang] + "\n\n" + reply["text"]
    if kind == "answer" and info and info.mostly_other:
        reply["text"] = TEXT["other_language_note"][lang] + "\n\n" + reply["text"]
    turn_id = uuid.uuid4().hex[:12]
    log({"event": "message", "session_id": body.session_id, "turn_id": turn_id, "lang": lang, "entry": entry,
         "user_text": redact(text), "reply": reply["kind"], "intent": intent, "score": score,
         "routing": routing, "lang_mix": info.mix if info else None, "account": account_state,
         "sentiment": sentiment,
         "suggested": [c["id"] for c in reply["chips"]] if kind in ("suggest", "unsupported") and suggestions else []})
    out = {"turn_id": turn_id, "lang": lang, **reply}
    if sentiment and "sentiment" not in out:
        out["sentiment"] = sentiment   # a guide answered in frustration
    if account_state:
        out["account"] = {"state": account_state, "name": None}
    if ROUTING_SWITCH and routing:
        out["debug"] = {"routing": routing, "score": score}   # shown under the reply while testing
    return out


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
