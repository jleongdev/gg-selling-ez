"""Deliver Telegram updates to the local backend without a public URL (dev only).

Telegram cannot reach localhost, so instead of a webhook this asks Telegram for
new updates (long polling, `getUpdates`) and POSTs each one to the local
`/webhooks/telegram` route with the webhook secret header — exactly what
Telegram would send. The backend code path is identical to production.

Run through `mise run dev` (task `dev:telegram`), which injects the dev
Infisical secrets. Stdlib only.

Safety: polling requires the bot to have no webhook. If the bot's webhook
points at the production API, this refuses to remove it — that would be the
prod bot — unless TELEGRAM_POLLER_FORCE=1.
"""

from __future__ import annotations

import json
import os
import socket
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

# Python's urllib has no IPv6 -> IPv4 fallback ("happy eyeballs"). On networks
# whose IPv6 route to Telegram is broken, every request hung in SYN_SENT and no
# update ever arrived. Resolve api.telegram.org to IPv4 only.
_getaddrinfo = socket.getaddrinfo


def _ipv4_for_telegram(host, *args, **kwargs):
    if host == "api.telegram.org":
        return [ai for ai in _getaddrinfo(host, *args, **kwargs) if ai[0] == socket.AF_INET]
    return _getaddrinfo(host, *args, **kwargs)


socket.getaddrinfo = _ipv4_for_telegram
PROD_HOST = "gg-selling-ez.app"


def _api(token: str, method: str, params: dict | None = None, timeout: int = 60) -> dict:
    url = f"https://api.telegram.org/bot{token}/{method}"
    data = json.dumps(params or {}).encode()
    req = urllib.request.Request(url, data=data, headers={"Content-Type": "application/json"})  # noqa: S310
    with urllib.request.urlopen(req, timeout=timeout) as resp:  # noqa: S310 — fixed https host
        return json.loads(resp.read())


def _backend_url() -> str:
    try:
        port = subprocess.run(  # noqa: S603 — fixed argv
            [sys.executable, str(ROOT / "scripts" / "dev_ports.py"), "get", "backend"],
            capture_output=True,
            text=True,
            check=True,
        ).stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        port = "8000"
    return f"http://127.0.0.1:{port}/webhooks/telegram"


def _deliver(url: str, secret: str, update: dict) -> int:
    """POST one update to the local backend. While the backend is down or
    restarting (uvicorn --reload), keep retrying instead of dropping it:
    Telegram already handed it over and will not send it again."""
    delay = 1.0
    for _ in range(120):
        req = urllib.request.Request(  # noqa: S310 — local backend URL built here
            url,
            data=json.dumps(update).encode(),
            headers={"Content-Type": "application/json", "X-Telegram-Bot-Api-Secret-Token": secret},
        )
        try:
            with urllib.request.urlopen(req, timeout=600) as resp:  # noqa: S310 — local backend
                return resp.status
        except urllib.error.HTTPError as e:
            return e.code
        except (urllib.error.URLError, ConnectionError, TimeoutError):
            print(f"   backend unreachable at {url}; retrying update {update.get('update_id')}…")
            time.sleep(delay)
            delay = min(delay * 2, 5.0)
    return 0


def _lock_path(token: str) -> str:
    import hashlib

    digest = hashlib.sha256(token.encode()).hexdigest()[:16]
    import tempfile

    return os.path.join(tempfile.gettempdir(), f"tg-dev-poller-{digest}.lock")


def _acquire_singleton_lock(token: str) -> int | None:
    """One poller per machine per bot. A second `mise run dev` in another
    terminal would otherwise long-poll the same bot twice, which Telegram
    answers with HTTP 409 for both instances."""
    import fcntl

    lock_path = _lock_path(token)
    handle = open(lock_path, "w")  # noqa: SIM115 — held for process lifetime
    try:
        fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        print(f"⛔ Another dev poller on this machine already polls this bot (lock: {lock_path}).")
        print("   Stop the other `mise run dev` stack, or run yours with TELEGRAM_POLLER_FORCE=1.")
        handle.close()
        return None
    return handle


def main() -> None:
    token = os.environ.get("TELEGRAM_BOT_TOKEN")
    secret = os.environ.get("TELEGRAM_WEBHOOK_SECRET")
    if not token or not secret:
        print("ℹ️  TELEGRAM_BOT_TOKEN / TELEGRAM_WEBHOOK_SECRET not set — Telegram poller skipped")
        return

    lock_handle = _acquire_singleton_lock(token)
    if lock_handle is None:
        return

    me = _api(token, "getMe")["result"]["username"]
    hook = _api(token, "getWebhookInfo")["result"].get("url") or ""
    if PROD_HOST in hook and os.environ.get("TELEGRAM_POLLER_FORCE") != "1":
        print(f"⛔ @{me} has its webhook on production ({hook}).")
        print("   The dev env is still using the prod bot token. Set the dev bot token in Infisical dev.")
        print("   (TELEGRAM_POLLER_FORCE=1 overrides this and removes the prod webhook.)")
        return
    if hook:
        _api(token, "deleteWebhook")
        print(f"🔁 Removed webhook {hook} from @{me} to poll locally")

    url = _backend_url()
    print(f"🤖 Polling @{me} → {url}")
    offset = None
    while True:
        try:
            params = {"timeout": 50, "allowed_updates": ["message", "callback_query"]}
            if offset is not None:
                params["offset"] = offset
            updates = _api(token, "getUpdates", params, timeout=70).get("result", [])
        except urllib.error.HTTPError as e:
            body = e.read().decode(errors="replace")[:200] if e.fp else ""
            if e.code == 409:
                print("⚠️  getUpdates returned 409 Conflict — another bot instance is")
                print("   long-polling this token. Causes: a teammate running this same")
                print("   dev poller on the shared dev bot, or a second local")
                print("   `mise run dev` stack (this poller locks per machine, so a")
                print("   second local stack on THIS machine is blocked at startup).")
                print(f"   Telegram said: {body}")
                print("   Retrying in 5s — it resolves as soon as the other instance stops.")
                time.sleep(5)
                continue
            print(f"⚠️  getUpdates failed ({e}) {body}; retrying in 3s")
            time.sleep(3)
            continue
        except (urllib.error.URLError, TimeoutError, OSError) as e:
            print(f"⚠️  getUpdates failed ({e}); retrying in 3s")
            time.sleep(3)
            continue
        for update in updates:
            offset = update["update_id"] + 1

            # Album photos arrive together and wait on each other in the backend,
            # so each update is delivered on its own thread, like real webhooks.
            def run(u=update):
                status = _deliver(url, secret, u)
                kind = "callback" if "callback_query" in u else "message"
                print(f"   update {u['update_id']} ({kind}) → {status}")

            threading.Thread(target=run, daemon=True).start()


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        pass
