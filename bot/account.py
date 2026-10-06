"""The signed-in user's name and balance, read from wayjet-api with their own sign-in token.

The chat page (or wayjet-client, which embeds the bot) sends the user's access token with each
request as `Authorization: Bearer <token>`. The bot passes it on to wayjet-api and nothing else:
it is never stored or logged, and it gives the bot exactly what the user's own dashboard can see.

    GET /v1/me          → {"name": ..., "email": ..., ...}
    GET /v1/me/wallet   → {"balance_usd": 12.34, "currency": "usd"}

WAYJET_API_URL in .env says where wayjet-api is (local dev: http://localhost:55221). Without it,
or without a token, every lookup reports "signed_out" and the bot behaves as it did before.
"""

import json
import os
import urllib.error
import urllib.request
from dataclasses import dataclass

TIMEOUT = 3  # seconds; a slow API must not hold up the chat

# What a lookup can report.
OK = "ok"                    # read from wayjet-api
SIGNED_OUT = "signed_out"    # no token sent (or no WAYJET_API_URL)
EXPIRED = "expired"          # wayjet-api rejected the token (access tokens last about 15 minutes)
ERROR = "error"              # wayjet-api couldn't be reached or answered with an error


@dataclass
class Lookup:
    state: str
    data: dict | None = None


def api_url():
    return os.environ.get("WAYJET_API_URL", "").strip().rstrip("/")


def bearer_token(authorization):
    """The token from an `Authorization: Bearer <token>` header, or None."""
    if not authorization:
        return None
    scheme, _, token = authorization.partition(" ")
    if scheme.lower() != "bearer":
        return None
    return token.strip() or None


def get(path, token):
    base = api_url()
    if not token or not base:
        return Lookup(SIGNED_OUT)
    request = urllib.request.Request(f"{base}{path}", headers={"Authorization": f"Bearer {token}",
                                                               "Accept": "application/json"})
    try:
        with urllib.request.urlopen(request, timeout=TIMEOUT) as response:
            return Lookup(OK, json.loads(response.read()))
    except urllib.error.HTTPError as e:
        return Lookup(EXPIRED if e.code == 401 else ERROR)
    except (OSError, ValueError):   # unreachable, timed out, or not JSON
        return Lookup(ERROR)


def profile(token):
    """Lookup whose data is {"name": ..., ...} when state is OK."""
    return get("/v1/me", token)


def balance(token):
    """Lookup whose data is {"balance_usd": float} when state is OK."""
    found = get("/v1/me/wallet", token)
    if found.state == OK and not isinstance((found.data or {}).get("balance_usd"), int | float):
        return Lookup(ERROR)
    return found


def format_usd(amount):
    """$12.34. Usage is charged in fractions of a cent, so a tiny positive balance says so
    instead of showing $0.00."""
    if 0 < amount < 0.01:
        return "less than $0.01"
    return f"-${-amount:,.2f}" if amount < 0 else f"${amount:,.2f}"
