"""English and Chinese only: the language check (bot/language.py) and how the chat replies to
messages in other languages or a mix of languages. Also checks the chat page's routing switch."""

import importlib
import json
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "dataset"), str(ROOT)]

from intents import INTENTS, NO_MATCH  # noqa: E402

from bot.classifier import MODEL_DIR  # noqa: E402
from bot.language import build_language_check  # noqa: E402

pytest.importorskip("lingua")
check = build_language_check(INTENTS, NO_MATCH)

# text, mostly another language, only an unsupported alphabet, reply language with the EN / 中文 setting
LANGUAGE_CASES = [
    ("how much money do i have left", False, False, "en", "en"),
    ("forgot password", False, False, "en", "en"),            # lingua alone says Malay
    ("wallet empty", False, False, "en", "en"),
    ("我还剩多少钱", False, False, "zh", "zh"),
    ("我的API key不能用", False, False, "zh", "zh"),          # Chinese + technical words
    ("how to 充值", False, False, "en", "zh"),                 # English + Chinese: the setting decides
    ("my balance habis already", False, False, "en", "en"),   # mostly English with some Malay
    ("top up tak masuk", True, False, "en", "zh"),
    ("saya punya api key tak boleh guna", True, False, "en", "zh"),
    ("berapa baki saya", True, False, "en", "zh"),
    ("API keyが動かない", True, False, "en", "zh"),            # Japanese kana + technical words
    ("402 에러", True, False, "en", "zh"),                     # an error code is enough to route it
    ("残高", False, False, "zh", "zh"),                        # kanji only: can't be told from Chinese
    ("残高はいくらですか", True, True, "en", "zh"),
    ("잔액이 얼마예요", True, True, "en", "zh"),
    ("ยอดเงินคงเหลือเท่าไหร่", True, True, "en", "zh"),
    ("сколько у меня денег", True, True, "en", "zh"),
    ("402", False, False, "en", "zh"),                         # numbers only: the setting decides
]


@pytest.mark.parametrize("text,mostly_other,foreign_only,reply_en,reply_zh", LANGUAGE_CASES)
def test_language_check(text, mostly_other, foreign_only, reply_en, reply_zh):
    info = check.analyze(text)
    assert info.mostly_other == mostly_other, info.mix
    assert info.foreign_script_only == foreign_only, info.mix
    assert (info.reply_lang("en"), info.reply_lang("zh")) == (reply_en, reply_zh), info.mix


def test_without_lingua_latin_counts_as_english():
    plain = build_language_check(INTENTS, NO_MATCH, detector=None)
    assert plain.analyze("berapa baki saya").mix == {"en": 1.0}
    assert plain.analyze("잔액이 얼마예요").foreign_script_only


def load_server(monkeypatch, tmp_path, switch):
    monkeypatch.setenv("ROUTING", "matcher")
    monkeypatch.setenv("ROUTING_SWITCH", switch)
    monkeypatch.setenv("WAYJET_API_URL", "")   # no signed-in replies here (tests/test_account.py has them)
    monkeypatch.setenv("ACCOUNT_TOKEN_BOX", "off")   # whatever a local .env says
    import bot.server
    server = importlib.reload(bot.server)
    monkeypatch.setattr(server, "LOG_FILE", tmp_path / "conversations.jsonl")
    return server


@pytest.fixture(scope="module")
def chat():
    with pytest.MonkeyPatch.context() as mp:
        tmp = Path(__import__("tempfile").mkdtemp())
        server = load_server(mp, tmp, "off")
        client = TestClient(server.app)

        class Chat:
            log_file = tmp / "conversations.jsonl"

            def __call__(self, text, lang="en", **extra):
                return client.post("/api/chat", json={"session_id": "t", "lang": lang, "text": text, **extra}).json()

        yield Chat()


NOTE = "I can only reply in English or 中文"


@pytest.mark.parametrize("text,kind,intent,lang,note", [
    ("잔액이 얼마예요", "unsupported", None, "en", False),
    ("残高はいくらですか", "unsupported", None, "en", False),
    ("残高", "answer", "check_balance", "zh", False),
    ("my balance habis already", "answer", "check_balance", "en", False),
    ("berapa baki saya", "answer", "check_balance", "en", True),
    ("402 에러", "answer", "out_of_balance_error", "en", True),
    ("je veux un remboursement", "answer", "refund_request", "en", True),
    ("quiero comprar un coche rojo", "unsupported", None, "en", False),   # Spanish, nothing to do with WayJet
    ("tell me a joke", "fallback", None, "en", False),                     # English stays a normal "no guide"
])
def test_chat_replies(chat, text, kind, intent, lang, note):
    reply = chat(text)
    assert (reply["kind"], reply.get("intent"), reply["lang"]) == (kind, intent, lang)
    assert reply["text"].startswith(NOTE) == note
    if kind == "unsupported":
        assert "English" in reply["text"] and "中文" in reply["text"] and reply["chips"]


def test_chinese_reply_for_mixed_chinese_and_tech(chat):
    reply = chat("我的API key不能用")
    assert reply["lang"] == "zh" and reply["kind"] != "unsupported"


def test_english_and_chinese_follow_the_setting(chat):
    assert chat("how to 充值", lang="en")["lang"] == "en"
    assert chat("how to 充值", lang="zh")["lang"] == "zh"


def test_log_records_the_language_mix(chat):
    chat("saya punya api key tak boleh guna")
    last = json.loads(chat.log_file.read_text(encoding="utf-8").splitlines()[-1])
    assert last["lang_mix"] == {"ms": 1.0} and last["routing"] == "matcher"


def test_switch_off_ignores_the_page_and_hides_it(chat):
    reply = chat("ok how much i have", routing="classifier")
    assert "debug" not in reply


def test_switch_off_endpoints(monkeypatch, tmp_path):
    client = TestClient(load_server(monkeypatch, tmp_path, "off").app)
    assert client.get("/api/config").json() == {"routing_switch": False, "routing": "matcher", "token_box": False}
    assert client.post("/api/routing", json={"routing": "both"}).status_code == 404


def test_switch_on_routes_each_message_as_asked(monkeypatch, tmp_path):
    client = TestClient(load_server(monkeypatch, tmp_path, "on").app)
    assert client.get("/api/config").json()["routing_switch"] is True
    assert client.post("/api/routing", json={"routing": "banana"}).status_code == 400
    body = {"session_id": "t", "text": "ok how much i have", "routing": "matcher"}
    reply = client.post("/api/chat", json=body).json()
    assert reply["debug"]["routing"] == "matcher" and reply["intent"] == "check_balance"


@pytest.mark.skipif(not (MODEL_DIR / "model.safetensors").exists(), reason="no trained classifier")
@pytest.mark.parametrize("routing", ["classifier", "both"])
def test_switch_on_loads_the_classifier_when_chosen(monkeypatch, tmp_path, routing):
    pytest.importorskip("setfit")
    server = load_server(monkeypatch, tmp_path, "on")
    assert server.classifier is None   # not loaded until someone picks it
    client = TestClient(server.app)
    assert client.post("/api/routing", json={"routing": routing}).json() == {"routing": routing, "error": None}
    reply = client.post("/api/chat", json={"session_id": "t", "text": "ok how much i have", "routing": routing}).json()
    assert reply["debug"]["routing"] == routing and reply["intent"] == "check_balance"
