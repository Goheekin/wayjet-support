"""Tests for the review → label → retrain tools (tools/). Uses temporary files only."""

import json
import os
import subprocess
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "dataset"), str(ROOT)]

from tools import label_server, review_log  # noqa: E402

NOW = datetime.now(UTC)


def msg(text, reply, turn, intent=None, score=None, suggested=(), days_ago=0):
    ts = (NOW - timedelta(days=days_ago)).isoformat(timespec="seconds")
    return {"ts": ts, "event": "message", "session_id": "s", "turn_id": turn, "lang": "en", "entry": "typed",
            "user_text": text, "reply": reply, "intent": intent, "score": score, "suggested": list(suggested)}


@pytest.fixture
def files(tmp_path, monkeypatch):
    log = tmp_path / "conversations.jsonl"
    events = [
        msg("how much credit is left", "answer", "t1", intent="add_credits", score=0.9),
        {"ts": NOW.isoformat(), "event": "feedback", "session_id": "s", "turn_id": "t1", "helpful": False},
        msg("where do i see my receipt", "suggest", "t2",
            suggested=["explain_charge", "check_balance", "talk_to_human"]),
        msg("where do i see my receipt", "suggest", "t3", suggested=["explain_charge", "talk_to_human"]),
        msg("can i get an invoice for tax", "fallback", "t4"),
        msg("免费额度还有吗", "answer", "t5", intent="check_balance", score=0.41),
        msg("how do i top up", "fallback", "t6"),                        # already an example → skipped
        msg("confident and right", "answer", "t7", intent="check_balance", score=0.95),  # nothing wrong
        msg("old question", "fallback", "t8", days_ago=40),            # outside the window
    ]
    log.write_text("\n".join(json.dumps(e, ensure_ascii=False) for e in events) + "\n", encoding="utf-8")
    labelled, requests = tmp_path / "labelled.jsonl", tmp_path / "requests.jsonl"
    monkeypatch.setattr(review_log, "LOG_FILE", log)
    monkeypatch.setattr(review_log, "LABELLED_FILE", labelled)
    monkeypatch.setattr(review_log, "NEW_TOPICS_FILE", requests)
    return log, labelled, requests


def test_review_flags_the_right_questions(files):
    found = {c["text"]: c for c in review_log.find_candidates(since_days=7)}
    assert set(found) == {"how much credit is left", "where do i see my receipt", "can i get an invoice for tax",
                          "免费额度还有吗"}
    assert list(found)[0] == "how much credit is left"                  # 👎 comes first
    assert found["where do i see my receipt"]["times"] == 2               # repeats are grouped
    assert found["where do i see my receipt"]["guess"] == "explain_charge"
    assert "low score 0.41" in found["免费额度还有吗"]["why"]


def test_label_page_saves_decisions_and_clears_the_queue(files):
    _, labelled, requests = files
    client = TestClient(label_server.app)
    assert len(client.get("/api/queue").json()["candidates"]) == 4
    r = client.post("/api/save", json={"decisions": [
        {"text": "how much credit is left", "action": "topic", "topic": "check_balance", "guess": "add_credits"},
        {"text": "where do i see my receipt", "action": "topic", "topic": "explain_charge"},
        {"text": "can i get an invoice for tax", "action": "new_topic", "new_topic": "invoices"},
        {"text": "免费额度还有吗", "action": "skip"},
    ]})
    assert r.json() == {"labelled": 2, "new_topics": 1, "skipped": 1}
    assert [json.loads(x)["topic"] for x in labelled.read_text(encoding="utf-8").splitlines()] == [
        "check_balance", "explain_charge"]
    assert json.loads(requests.read_text(encoding="utf-8"))["suggested_topic"] == "invoices"
    left = [c["text"] for c in client.get("/api/queue").json()["candidates"]]
    assert left == ["免费额度还有吗"]                                     # skipped ones come back later


def test_label_page_rejects_unknown_questions_and_topics(files):
    client = TestClient(label_server.app)
    bad_text = {"text": "not from the log", "action": "topic", "topic": "check_balance"}
    bad_topic = {"text": "can i get an invoice for tax", "action": "topic", "topic": "no_such_topic"}
    assert client.post("/api/save", json={"decisions": [bad_text]}).status_code == 400
    assert client.post("/api/save", json={"decisions": [bad_topic]}).status_code == 400


def test_labelled_phrases_are_merged_into_intents(tmp_path):
    labelled = tmp_path / "labelled.jsonl"
    labelled.write_text("\n".join(json.dumps(r) for r in [
        {"text": "how much credit is left", "topic": "check_balance"},
        {"text": "is there a student discount", "topic": "__none__"},
        {"text": "something broke", "topic": "__clarify__"},
    ]) + "\n", encoding="utf-8")
    code = ("from intents import INTENTS, NO_MATCH; "
            "print('how much credit is left' in INTENTS['check_balance']['typed'], "
            "'is there a student discount' in NO_MATCH['off_topic'], 'something broke' in NO_MATCH['ambiguous'])")
    env = {**os.environ, "LABELLED_PHRASES": str(labelled)}
    out = subprocess.run([sys.executable, "-c", code], cwd=ROOT / "dataset", env=env, capture_output=True, text=True)
    assert out.stdout.split() == ["True", "True", "True"], out.stderr
