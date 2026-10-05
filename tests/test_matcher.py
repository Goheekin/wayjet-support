"""Routing tests for the guidance bot's matcher.

Two checks of how it copes with questions it has never seen:
  - held-out phrases: the matcher is built from the router *training* phrases only, then scored on
    dataset/out/router_eval.jsonl;
  - paraphrases (tests/paraphrases.py): new wordings of each topic, checked against the full matcher.

Rebuild the dataset first if you change intents.py:

    python dataset/build_dataset.py
    python -m pytest tests -q
    python tests/test_matcher.py        # prints every miss
"""

import json
import sys
from functools import lru_cache
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "dataset"), str(ROOT), str(ROOT / "tests")]

from intents import INTENTS, NO_MATCH  # noqa: E402
from paraphrases import PARAPHRASES, UNRELATED  # noqa: E402

from bot.matcher import build_matcher  # noqa: E402
from bot.semantic import load_embedder  # noqa: E402

OUT = ROOT / "dataset" / "out"


@lru_cache(maxsize=1)
def embedder():
    return load_embedder()


@lru_cache(maxsize=1)
def full_matcher():
    return build_matcher(INTENTS, NO_MATCH, embed=embedder())


def read_jsonl(path):
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def score(matcher, cases):
    """cases: [(text, expected intent)]. Returns (answered right, right topic suggested, misses)."""
    answered = suggested = 0
    misses = []
    for text, want in cases:
        kind, intent, suggestions = matcher.decide(text)
        if kind == "answer" and intent == want:
            answered += 1
        elif kind == "suggest" and want in suggestions:
            suggested += 1
        else:
            misses.append((text, want, kind, intent or suggestions))
    return answered, suggested, misses


def held_out():
    typed = {}
    for r in read_jsonl(OUT / "router_train.jsonl"):
        if r["intent"] and r["entry"] == "typed":
            typed.setdefault(r["intent"], []).append(r["text"])
    matcher = build_matcher(INTENTS, NO_MATCH, typed, embed=embedder())
    cases = [(r["text"], r["intent"]) for r in read_jsonl(OUT / "router_eval.jsonl") if r["intent"]]
    return score(matcher, cases), len(cases)


def test_presets_route_exactly():
    for intent, spec in INTENTS.items():
        for label in spec["label"].values():
            kind, got, _ = full_matcher().decide(label)
            assert (kind, got) == ("answer", intent), f"chip label {label!r} → {kind} {got}"


def test_held_out_phrases_reach_the_right_topic():
    (answered, suggested, misses), n = held_out()
    assert (answered + suggested) / n >= 0.85, misses


def test_new_wordings_are_understood():
    if embedder() is None:
        pytest.skip("meaning model not available")
    answered, suggested, misses = score(full_matcher(), PARAPHRASES)
    n = len(PARAPHRASES)
    assert answered / n >= 0.8, misses
    assert (answered + suggested) / n >= 0.9, misses


def test_unrelated_text_gets_no_guide():
    for text in UNRELATED + NO_MATCH["off_topic"] + NO_MATCH["gibberish"]:
        kind, intent, _ = full_matcher().decide(text)
        assert kind != "answer", f"{text!r} wrongly answered with {intent}"


def test_error_codes_decide_the_topic():
    m = full_matcher()
    assert m.decide("getting 402 again")[1] == "out_of_balance_error"
    assert m.decide("一直报429")[1] == "rate_limit_error"
    assert m.decide("api returns 403")[1] == "api_errors"
    assert m.decide("refund my $500 top up")[1] == "refund_request"


if __name__ == "__main__":
    for name, ((answered, suggested, misses), n) in [
        ("held-out phrases", held_out()),
        ("new wordings", (score(full_matcher(), PARAPHRASES), len(PARAPHRASES))),
    ]:
        print(f"{name}: {n}")
        print(f"  answered with the right guide: {answered} ({answered / n:.0%})")
        print(f"  right topic offered as a suggestion: {suggested} ({suggested / n:.0%})")
        print(f"  missed: {len(misses)}")
        for miss in misses:
            print("    ", miss)
