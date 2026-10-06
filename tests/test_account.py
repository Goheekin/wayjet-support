"""Signed-in replies (bot/account.py): greeting by name and the real balance, read from a fake
wayjet-api with the user's token. Also: signed out, expired token, API down, and that the token
never reaches the log."""

import importlib
import json
import sys
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "dataset"), str(ROOT)]

from bot import account  # noqa: E402

GOOD, OLD = "good-token-123", "expired-token-456"
LOGIN = "http://localhost:55033/login"


class FakeApi(BaseHTTPRequestHandler):
    def do_GET(self):
        auth = self.headers.get("Authorization", "")
        if auth != f"Bearer {GOOD}":
            return self.reply(401, {"error": {"type": "authentication_error"}})
        if self.path == "/v1/me":
            return self.reply(200, {"id": "u1", "email": "d@example.com", "name": "**Den**is`"})
        if self.path == "/v1/me/wallet":
            return self.reply(200, {"object": "wallet", "balance_usd": 1234.5, "currency": "usd"})
        self.reply(404, {})

    def reply(self, status, body):
        data = json.dumps(body).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, format, *args):
        pass


@pytest.fixture(scope="module")
def api_url():
    server = HTTPServer(("127.0.0.1", 0), FakeApi)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{server.server_address[1]}"
    server.shutdown()


@pytest.fixture
def bot(monkeypatch, tmp_path, api_url):
    def make(api=api_url, login=LOGIN):
        monkeypatch.setenv("ROUTING", "matcher")
        monkeypatch.setenv("WAYJET_API_URL", api)
        monkeypatch.setenv("WAYJET_LOGIN_URL", login)
        import bot.server
        server = importlib.reload(bot.server)
        monkeypatch.setattr(server, "LOG_FILE", tmp_path / "conversations.jsonl")
        client = TestClient(server.app)

        class Call:
            log = tmp_path / "conversations.jsonl"

            def __call__(self, path, token=None, **body):
                headers = {"Authorization": f"Bearer {token}"} if token else {}
                return client.post(path, json={"session_id": "t", **body}, headers=headers).json()

        return Call()
    return make


def test_greets_the_signed_in_user_by_name(bot):
    reply = bot()("/api/start", GOOD)
    assert reply["text"].startswith("Hi Denis!")          # ** and ` removed from the name
    assert reply["account"] == {"state": "ok", "name": "Denis"}


@pytest.mark.parametrize("token,state", [(None, "signed_out"), (OLD, "expired")])
def test_plain_greeting_without_a_valid_token(bot, token, state):
    reply = bot()("/api/start", token)
    assert reply["text"].startswith("Hi! I'm the WayJet help assistant")
    assert reply["account"]["state"] == state


@pytest.mark.parametrize("message", [{"text": "remaining credits"}, {"text": "", "intent": "check_balance"}])
def test_balance_question_shows_the_real_balance(bot, message):
    reply = bot()("/api/chat", GOOD, **message)
    assert reply["intent"] == "check_balance"
    assert reply["text"].startswith("You have **$1,234.50** available.\n\nYour balance is shown")
    assert "sign_in" not in reply and reply["account"]["state"] == "ok"


def test_balance_in_chinese(bot):
    reply = bot()("/api/chat", GOOD, text="我还剩多少钱", lang="zh")
    assert reply["text"].startswith("你目前的可用余额是 **$1,234.50**。")


@pytest.mark.parametrize("token,start", [
    (None, "Sign in to see your balance here."),
    (OLD, "Your session has expired."),
])
def test_balance_question_asks_to_sign_in(bot, token, start):
    reply = bot()("/api/chat", token, text="how much money do i have left")
    assert reply["text"].startswith(start) and "Your balance is shown" in reply["text"]
    assert reply["sign_in"] == {"url": LOGIN, "label": "Sign in"}


def test_no_sign_in_button_without_a_login_url(bot):
    assert "sign_in" not in bot(login="")("/api/chat", text="how much money do i have left")


def test_api_down_says_so_and_never_guesses(bot):
    reply = bot(api="http://127.0.0.1:9")("/api/chat", GOOD, text="how much money do i have left")
    assert reply["text"].startswith("I can't read your balance right now.")
    assert "$" not in reply["text"].split("\n\n")[0] and "sign_in" not in reply


def test_without_wayjet_api_url_replies_are_unchanged(bot):
    reply = bot(api="")("/api/chat", GOOD, text="how much money do i have left")
    assert reply["text"].startswith("Your balance is shown") and "account" not in reply


def test_other_topics_are_not_personalised(bot):
    reply = bot()("/api/chat", GOOD, text="how do i create an api key")
    assert reply["intent"] == "create_api_key" and "account" not in reply


def test_the_token_and_balance_never_reach_the_log(bot):
    call = bot()
    call("/api/start", GOOD)
    call("/api/chat", GOOD, text="how much money do i have left")
    logged = call.log.read_text(encoding="utf-8")
    assert GOOD not in logged and "1234" not in logged and "Denis" not in logged
    assert [json.loads(line).get("account") for line in logged.splitlines()] == ["ok", "ok"]


@pytest.mark.parametrize("header,token", [
    ("Bearer abc", "abc"), ("bearer  abc ", "abc"), ("Basic abc", None), ("Bearer ", None), (None, None),
])
def test_bearer_token(header, token):
    assert account.bearer_token(header) == token


@pytest.mark.parametrize("amount,text", [(1234.5, "$1,234.50"), (0, "$0.00"), (0.004, "less than $0.01"),
                                         (-2.5, "-$2.50")])
def test_format_usd(amount, text):
    assert account.format_usd(amount) == text
