"""Checks the ROUTING switch in bot/server.py. The classifier tests are skipped when the trained
model (models/intent-classifier/) or PyTorch/SetFit aren't available."""

import importlib
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "dataset"), str(ROOT)]

from bot.classifier import MODEL_DIR  # noqa: E402

needs_model = pytest.mark.skipif(not (MODEL_DIR / "model.safetensors").exists(), reason="no trained classifier")


def load_server(monkeypatch, routing):
    # Set in the environment, which a local .env never overrides (load_dotenv keeps existing values).
    monkeypatch.setenv("ROUTING", routing)
    import bot.server
    return importlib.reload(bot.server)


def test_matcher_routing_loads_no_classifier(monkeypatch):
    server = load_server(monkeypatch, "matcher")
    assert server.ROUTING == "matcher"
    assert server.classifier is None


def test_unknown_value_falls_back_to_matcher(monkeypatch):
    server = load_server(monkeypatch, "banana")
    assert server.ROUTING == "matcher"


@needs_model
@pytest.mark.parametrize("routing", ["classifier", "both"])
def test_classifier_routings_answer_questions(monkeypatch, routing):
    pytest.importorskip("setfit")
    server = load_server(monkeypatch, routing)
    assert server.ROUTING == routing
    kind, intent, _, _ = server.route("ok how much i have")
    assert (kind, intent) == ("answer", "check_balance")
    assert server.route("getting 402 again")[:2] == ("answer", "out_of_balance_error")
    assert server.route("tell me a joke")[0] == "fallback"
