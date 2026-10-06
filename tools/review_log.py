"""List the typed questions from the conversation log that are worth labelling.

A question is flagged when the user gave the answer a 👎, when the bot was unsure (offered
suggestions), found no guide, or answered with a low score. Questions already in
dataset/intents.py, already labelled, or already sent as new-topic requests are skipped, and
repeats are grouped.

    python -m tools.review_log                  # last 7 days
    python -m tools.review_log --since 30
    python -m tools.review_log --log path/to/conversations.jsonl

Label the results on the review page: python -m uvicorn tools.label_server:app --port 8766
"""

import argparse
import json
import os
import sys
from collections import Counter
from datetime import UTC, datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "dataset"))

from intents import INTENTS, LABELLED_FILE, NO_MATCH  # noqa: E402

from bot.matcher import normalize  # noqa: E402

LOG_FILE = Path(os.environ.get("REVIEW_LOG", ROOT / "logs" / "conversations.jsonl"))
NEW_TOPICS_FILE = Path(os.environ.get("NEW_TOPIC_REQUESTS", ROOT / "dataset" / "new_topic_requests.jsonl"))
LOW_SCORE = 0.7   # an answer below this (matcher score or classifier confidence) is worth a look


def read_jsonl(path):
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def known_texts():
    """Normalized questions that are already examples, labelled, or requested as new topics."""
    known = {normalize(t) for spec in INTENTS.values() for t in [*spec["typed"], *spec["label"].values()]}
    known |= {normalize(t) for texts in NO_MATCH.values() for t in texts}
    known |= {normalize(r["text"]) for r in read_jsonl(LABELLED_FILE)}
    known |= {normalize(r["text"]) for r in read_jsonl(NEW_TOPICS_FILE)}
    return known


def find_candidates(log_path=None, since_days=7, low_score=LOW_SCORE):
    """Returns [{"text", "guess", "why", "times", "last_seen"}], most important first."""
    events = read_jsonl(log_path or LOG_FILE)
    cutoff = datetime.now(UTC) - timedelta(days=since_days)
    thumbs_down = {e["turn_id"] for e in events if e.get("event") == "feedback" and e.get("helpful") is False}
    known = known_texts()

    grouped = {}
    for e in events:
        if e.get("event") != "message" or e.get("entry") != "typed" or not e.get("user_text", "").strip():
            continue
        if datetime.fromisoformat(e["ts"]) < cutoff:
            continue
        key = normalize(e["user_text"])
        if not key or key in known:
            continue

        suggested = [s for s in e.get("suggested", []) if s in INTENTS and s != "talk_to_human"]
        reasons = []
        if e["turn_id"] in thumbs_down:
            reasons.append("👎 from user")
        if e["reply"] == "suggest":
            reasons.append(f"unsure (suggested {len(suggested)})")
        elif e["reply"] == "fallback":
            reasons.append("no guide found")
        elif e["reply"] == "answer" and e.get("score") is not None and e["score"] < low_score:
            reasons.append(f"low score {e['score']:.2f}")
        if not reasons:
            continue

        guess = e.get("intent") or (suggested[0] if suggested else None)
        item = grouped.setdefault(key, {"text": e["user_text"], "guess": guess, "why": [], "times": 0,
                                        "last_seen": e["ts"]})
        item["times"] += 1
        item["last_seen"] = max(item["last_seen"], e["ts"])
        item["why"] = sorted(set(item["why"]) | set(reasons))

    return sorted(grouped.values(),
                  key=lambda c: (not any(w.startswith("👎") for w in c["why"]), -c["times"], c["last_seen"]))


def other_languages(events, since_days=7):
    """How many typed messages were mostly in a language other than English or Chinese, per language."""
    cutoff = datetime.now(UTC) - timedelta(days=since_days)
    counts = Counter()
    for e in events:
        mix = e.get("lang_mix") or {}
        if e.get("event") != "message" or datetime.fromisoformat(e["ts"]) < cutoff:
            continue
        if sum(v for k, v in mix.items() if k not in ("en", "zh")) >= 0.5:
            counts[max((k for k in mix if k not in ("en", "zh")), key=mix.get)] += 1
    return counts


def comments(events, since_days=7, show=10):
    """Typed messages the bot read as praise or complaints: ({"positive": n, "negative": n}, the latest
    complaints' texts, newest first, without repeats). Complaints are worth reading even when the bot
    answered them: they say what went wrong."""
    cutoff = datetime.now(UTC) - timedelta(days=since_days)
    counts = Counter()
    complaints = []
    for e in reversed(events):
        if e.get("event") != "message" or not e.get("sentiment") or datetime.fromisoformat(e["ts"]) < cutoff:
            continue
        counts[e["sentiment"]] += 1
        text = e.get("user_text", "").strip()
        if e["sentiment"] == "negative" and text and text not in complaints and len(complaints) < show:
            complaints.append(text)
    return counts, complaints


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--since", type=int, default=7, help="days to look back (default 7)")
    ap.add_argument("--log", type=Path, default=LOG_FILE)
    args = ap.parse_args()

    events = read_jsonl(args.log)
    typed = sum(1 for e in events if e.get("event") == "message" and e.get("entry") == "typed")
    candidates = find_candidates(args.log, args.since)
    print(f"Found {len(candidates)} question(s) to review (from {typed} typed in the log, last {args.since} days)\n")
    other = other_languages(events, args.since)
    if other:
        langs = ", ".join(f"{lang} {n}" for lang, n in other.most_common())
        print(f"Messages mostly in other languages (the bot answers English and Chinese only): {langs}\n")
    counts, complaints = comments(events, args.since)
    if counts:
        print(f"Comments: {counts['positive']} positive, {counts['negative']} negative (complaints or frustrated)")
        for text in complaints:
            print(f"  - {text[:100]}")
        print()
    if not candidates:
        return
    print(f"{'#':>2}  {'Question':40} {'Bot guess':22} {'Times':>5}  Why flagged")
    for i, c in enumerate(candidates, 1):
        print(f"{i:>2}  {c['text'][:40]:40} {c['guess'] or '—':22} {c['times']:>5}  {', '.join(c['why'])}")
    print("\nLabel them: python -m uvicorn tools.label_server:app --port 8766  → http://localhost:8766")


if __name__ == "__main__":
    main()
