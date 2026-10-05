"""Review page: label the questions the bot struggled with, in the browser.

    python -m uvicorn tools.label_server:app --port 8766
    then open http://localhost:8766

It lists the questions from tools/review_log.py. For each one you pick the right topic and click
Save. Decisions go to:
    dataset/labelled_phrases.jsonl     topic examples (and "not a topic" / "too vague"), merged into
                                       dataset/intents.py automatically
    dataset/new_topic_requests.jsonl   questions that need a new guide written
Then run `python -m tools.retrain` and restart the bot's server.

Runs on this computer only (127.0.0.1). It is not part of the customer-facing bot.
"""

import json
import threading
from datetime import UTC, datetime
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel

from tools import review_log
from tools.review_log import INTENTS, find_candidates, normalize

PAGE = Path(__file__).with_name("label_page.html")
SPECIAL = {"__none__": "Not a help topic (no guide)", "__clarify__": "Too vague (ask which)"}
write_lock = threading.Lock()
app = FastAPI(title="WayJet help: review questions")


class Decision(BaseModel):
    text: str
    action: str                 # "topic" | "new_topic" | "skip"
    topic: str | None = None    # intent id, "__none__" or "__clarify__" when action == "topic"
    new_topic: str | None = None
    guess: str | None = None


class SaveIn(BaseModel):
    decisions: list[Decision]


def append_jsonl(path, rows):
    if not rows:
        return
    with write_lock, path.open("a", encoding="utf-8") as f:
        for row in rows:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")


@app.get("/")
def page():
    return FileResponse(PAGE)


@app.get("/api/queue")
def queue(since: int = 7):
    topics = [{"id": i, "label": spec["label"]["en"]} for i, spec in INTENTS.items()]
    special = [{"id": k, "label": v} for k, v in SPECIAL.items()]
    return {"candidates": find_candidates(since_days=since), "topics": topics, "special": special}


@app.post("/api/save")
def save(body: SaveIn):
    pending = {normalize(c["text"]) for c in find_candidates(since_days=3650)}
    now = datetime.now(UTC).isoformat(timespec="seconds")
    labelled, requests, skipped = [], [], 0
    for d in body.decisions:
        if normalize(d.text) not in pending:
            raise HTTPException(400, f"not a question from the review list: {d.text!r}")
        if d.action == "skip":
            skipped += 1
        elif d.action == "topic" and (d.topic in INTENTS or d.topic in SPECIAL):
            labelled.append({"text": d.text, "topic": d.topic, "bot_guess": d.guess, "labelled_at": now})
        elif d.action == "new_topic" and d.new_topic and d.new_topic.strip():
            requests.append({"text": d.text, "suggested_topic": d.new_topic.strip(), "requested_at": now})
        else:
            raise HTTPException(400, f"incomplete decision for {d.text!r}")
    append_jsonl(review_log.LABELLED_FILE, labelled)
    append_jsonl(review_log.NEW_TOPICS_FILE, requests)
    return {"labelled": len(labelled), "new_topics": len(requests), "skipped": skipped}
