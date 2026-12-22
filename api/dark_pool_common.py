import hmac
import json
import os
import time
from datetime import datetime, timedelta
from http.server import BaseHTTPRequestHandler
from urllib.parse import urlparse

from dark_pool_sniper_service import (
    ENTRY_TIME,
    EXIT_TIME,
    IST,
    SCAN_END,
    Sniper,
    VercelKVStore,
    in_cron_window,
)


def send_json(handler, status, body, origin=None):
    encoded = json.dumps(body).encode()
    handler.send_response(status)
    handler.send_header("Content-Type", "application/json")
    handler.send_header("Content-Length", str(len(encoded)))
    handler.send_header("Cache-Control", "no-store")
    if origin:
        handler.send_header("Access-Control-Allow-Origin", origin)
        handler.send_header("Vary", "Origin")
    handler.end_headers()
    handler.wfile.write(encoded)


def _authorized(handler, environment_key):
    secret = os.environ.get(environment_key, "")
    supplied = handler.headers.get("Authorization", "")
    return (
        len(secret) >= 32
        and not secret.startswith("replace-")
        and hmac.compare_digest(supplied, f"Bearer {secret}")
    )


def handle_cron(handler, mode):
    if not _authorized(handler, "CRON_SECRET"):
        return send_json(handler, 401, {"error": "Unauthorized"})
    now = datetime.now(IST)
    if not in_cron_window(now):
        return send_json(handler, 200, {"status": "outside trading window"})

    store = VercelKVStore()
    sniper = Sniper(store)
    today = now.date().isoformat()

    if mode == "scan" and now.time() < SCAN_END:
        sniper.capture_order_flow()

    entry_minute = (now.hour, now.minute) == (ENTRY_TIME.hour, ENTRY_TIME.minute)
    if (
        mode == "manage"
        and entry_minute
        and now.time() < EXIT_TIME
        and not store.has_auto_attempted(today)
    ):
        target = now.replace(
            hour=ENTRY_TIME.hour,
            minute=ENTRY_TIME.minute,
            second=ENTRY_TIME.second,
            microsecond=0,
        )
        if now < target:
            time.sleep((target - now).total_seconds())
        sniper.execute()

    if mode == "manage" and now.time() >= EXIT_TIME and store.open_positions():
        remaining = sniper.exit_positions()
        status = (
            "Open positions exited at cutoff"
            if not remaining
            else f"Exit pending broker confirmation for {len(remaining)} position(s)"
        )
        store.set_status(today, status)
    return send_json(handler, 200, {"status": "cron tick complete"})


class DashboardHandler(BaseHTTPRequestHandler):
    endpoint = ""

    def _origin(self):
        origin = self.headers.get("Origin")
        allowed = {
            item.strip()
            for item in os.environ.get("DARK_POOL_ALLOWED_ORIGINS", "").split(",")
            if item.strip()
        }
        return None if origin and origin not in allowed else origin

    def _dashboard_authorized(self):
        return _authorized(self, "SNIPER_TOKEN")

    def do_OPTIONS(self):
        origin = self._origin()
        if self.headers.get("Origin") and origin is None:
            return send_json(self, 403, {"error": "Origin not allowed"})
        self.send_response(204)
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Authorization, Content-Type")
        if origin:
            self.send_header("Access-Control-Allow-Origin", origin)
            self.send_header("Vary", "Origin")
        self.end_headers()

    def do_GET(self):
        origin = self._origin()
        if self.headers.get("Origin") and origin is None:
            return send_json(self, 403, {"error": "Origin not allowed"})
        if not self._dashboard_authorized():
            return send_json(self, 401, {"error": "Unauthorized"}, origin)
        store = VercelKVStore()
        if self.endpoint == "status":
            now = datetime.now(IST)
            target = now.replace(
                hour=ENTRY_TIME.hour,
                minute=ENTRY_TIME.minute,
                second=ENTRY_TIME.second,
                microsecond=0,
            )
            if now >= target:
                target += timedelta(days=1)
            while target.weekday() >= 5:
                target += timedelta(days=1)
            return send_json(
                self,
                200,
                {
                    **store.status(),
                    "server_time": now.isoformat(),
                    "entry_at": target.isoformat(),
                    "exit_at": EXIT_TIME.isoformat(),
                },
                origin,
            )
        return send_json(self, 404, {"error": "Not found"}, origin)

    def do_POST(self):
        origin = self._origin()
        if self.headers.get("Origin") and origin is None:
            return send_json(self, 403, {"error": "Origin not allowed"})
        if not self._dashboard_authorized():
            return send_json(self, 401, {"error": "Unauthorized"}, origin)
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if length < 0 or length > 4096:
                raise ValueError("Request body size is invalid")
            payload = json.loads(self.rfile.read(length) or b"{}")
            if not isinstance(payload, dict):
                raise ValueError("Request body must be a JSON object")
            store = VercelKVStore()
            if self.endpoint == "config":
                requested_live = payload.get("live_armed", False)
                enabled = payload.get("enabled", False)
                if type(requested_live) is not bool or type(enabled) is not bool:
                    raise ValueError("live_armed and enabled must be booleans")
                live_allowed = os.environ.get("DARK_POOL_LIVE_TRADING", "").lower() == "true"
                store.update_config(
                    payload.get("symbol", "AUTO"),
                    payload.get("quantity"),
                    payload.get("limit_price"),
                    requested_live and live_allowed,
                    enabled,
                )
                return send_json(self, 200, store.status(), origin)
            if self.endpoint == "fire":
                now = datetime.now(IST).time()
                if now < ENTRY_TIME or now >= EXIT_TIME:
                    raise ValueError("Manual shots are allowed only from 09:30:02 to 09:35 IST")
                if not store.config()["enabled"]:
                    raise ValueError("Enable the sniper before requesting a second shot")
                sniper = Sniper(store)
                success = sniper.execute(manual=True)
                if not success:
                    return send_json(self, 409, {"error": store.status()["last_status"]}, origin)
                return send_json(self, 200, {"status": store.status()["last_status"]}, origin)
            return send_json(self, 404, {"error": "Not found"}, origin)
        except (ValueError, json.JSONDecodeError) as exc:
            return send_json(self, 400, {"error": str(exc)}, origin)
        except Exception as exc:
            return send_json(self, 500, {"error": str(exc)}, origin)

    def log_message(self, _format, *_args):
        return
