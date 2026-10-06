"""Replies to comments (bot/sentiment.py and the comment topics in bot/matcher.py): praise gets thanks
back, a complaint gets an apology and the way to a person, and a question asked in frustration gets
its guide with an apology above it. Real questions must never be taken for comments."""

import importlib
import json
import sys
from datetime import UTC, datetime
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "dataset"), str(ROOT)]

from intents import NEGATIVE_WORDS  # noqa: E402

from bot.sentiment import ToneCheck  # noqa: E402
from tools import review_log  # noqa: E402


@pytest.fixture(scope="module")
def chat():
    with pytest.MonkeyPatch.context() as mp:
        tmp = Path(__import__("tempfile").mkdtemp())
        mp.setenv("ROUTING", "matcher")
        mp.setenv("WAYJET_API_URL", "")
        import bot.server
        server = importlib.reload(bot.server)
        mp.setattr(server, "LOG_FILE", tmp / "conversations.jsonl")
        client = TestClient(server.app)

        class Chat:
            log_file = tmp / "conversations.jsonl"

            def __call__(self, text, lang="en"):
                return client.post("/api/chat", json={"session_id": "t", "lang": lang, "text": text}).json()

        yield Chat()


@pytest.mark.parametrize("text,lang", [
    ("thanks", "en"), ("thank you so much, that helped", "en"), ("great bot!", "en"), ("awesome, love it", "en"),
    ("谢谢", "zh"), ("太好了，很有帮助", "zh"), ("terima kasih", "en"),
])
def test_praise_gets_thanks_back(chat, text, lang):
    reply = chat(text, lang)
    assert (reply["kind"], reply["sentiment"]) == ("comment", "positive")
    assert reply["text"].startswith("Thanks, that's great to hear" if lang == "en" else "谢谢你的反馈")
    assert "feedback" not in reply


@pytest.mark.parametrize("text,lang", [
    ("this is useless", "en"), ("you are not helpful at all", "en"), ("worst support ever", "en"),
    ("I'm so frustrated", "en"), ("this stupid thing doesn't work", "en"), ("没用", "zh"), ("太差了", "zh"),
])
def test_complaint_gets_an_apology_and_a_person(chat, text, lang):
    reply = chat(text, lang)
    assert (reply["kind"], reply["sentiment"]) == ("comment", "negative")
    assert "talk_to_human" in [c["id"] for c in reply["chips"]]


@pytest.mark.parametrize("text,intent", [
    ("why was i charged twice?? this is ridiculous", "explain_charge"),
    ("your service sucks, i want a refund", "refund_request"),
])
def test_frustrated_question_still_gets_its_guide(chat, text, intent):
    reply = chat(text)
    assert (reply["kind"], reply["intent"], reply["sentiment"]) == ("answer", intent, "negative")
    assert reply["text"].startswith("Sorry about the trouble. Here's how to sort it out:\n\n")


@pytest.mark.parametrize("text,intent", [
    ("thanks, how do i add credits?", "add_credits"),
    ("残高", "check_balance"),   # one word, no spelling clue: a near tie with "positive" before COMMENT_LEAD
    ("how much money do i have left", "check_balance"),
    ("i hate waiting, how do i set a budget alert", "budgets_alerts"),
])
def test_questions_are_not_taken_for_comments(chat, text, intent):
    reply = chat(text)
    assert (reply["kind"], reply["intent"]) == ("answer", intent)


def test_vague_problem_stays_a_clarifying_question(chat):
    reply = chat("it's not working")
    assert reply["kind"] == "clarify" and "sentiment" not in reply


def test_each_message_logs_its_sentiment(chat):
    chat("thanks")
    chat("this is useless")
    chat("how do i create an api key")
    logged = [json.loads(line) for line in chat.log_file.read_text(encoding="utf-8").splitlines()]
    assert [e["sentiment"] for e in logged[-3:]] == ["positive", "negative", None]


@pytest.mark.parametrize("text,frustrated", [
    ("this is ridiculous", True), ("WTF is this charge", True), ("太差了吧", True), ("我很失望", True),
    ("how do i top up", False), ("我没用过 API", False), ("is there a hateful content filter", False),
])
def test_tone_check(text, frustrated):
    assert ToneCheck(NEGATIVE_WORDS).frustrated(text) is frustrated


def test_review_lists_complaints():
    now = datetime.now(UTC).isoformat(timespec="seconds")
    events = [
        {"ts": now, "event": "message", "user_text": "thanks", "sentiment": "positive"},
        {"ts": now, "event": "message", "user_text": "this is useless", "sentiment": "negative"},
        {"ts": now, "event": "message", "user_text": "this is useless", "sentiment": "negative"},
        {"ts": now, "event": "message", "user_text": "how do i top up", "sentiment": None},
    ]
    counts, complaints = review_log.comments(events)
    assert dict(counts) == {"positive": 1, "negative": 2}
    assert complaints == ["this is useless"]
