#!/usr/bin/env python3
"""Always-on Dark Pool Sniper service for the dashboard."""

import hmac
import json
import logging
import math
import os
import sqlite3
import threading
import time
from contextlib import contextmanager
from datetime import datetime, time as day_time, timedelta
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse
from zoneinfo import ZoneInfo

IST = ZoneInfo("Asia/Kolkata")
SYMBOLS = {
    "NIFTY": ("NIFTY", "NFO"),
    "BANKNIFTY": ("BANKNIFTY", "NFO"),
    "SENSEX": ("SENSEX", "BFO"),
}
ENTRY_TIME = day_time(9, 30, 2)
EXIT_TIME = day_time(9, 35)
SCAN_START = day_time(9, 15)
SCAN_END = day_time(9, 30)
MAX_SHOTS_PER_DAY = 2
INSTRUMENT_MASTER_URL = (
    "https://margincalculator.angelbroking.com/OpenAPI_File/"
    "files/OpenAPIScripMaster.json"
)


def signal_for_index(gap_percent, relative_volume, order_flow_imbalance):
    """Return a directional score only when gap and order flow agree."""
    if not all(
        math.isfinite(value)
        for value in (gap_percent, relative_volume, order_flow_imbalance)
    ):
        return None
    if relative_volume < 1 or order_flow_imbalance == 0 or gap_percent == 0:
        return None
    if (gap_percent > 0) != (order_flow_imbalance > 0):
        return None
    score = abs(gap_percent) * min(relative_volume, 3.0) * abs(order_flow_imbalance)
    if score <= 0:
        return None
    return {
        "direction": "CE" if gap_percent > 0 else "PE",
        "score": score,
        "gap_percent": gap_percent,
        "relative_volume": relative_volume,
        "order_flow_imbalance": order_flow_imbalance,
    }


def choose_signal(signals):
    candidates = [
        {"symbol": symbol, **signal}
        for symbol, signal in signals.items()
        if signal is not None
    ]
    return max(candidates, key=lambda item: item["score"]) if candidates else None


def scheduler_delay(now):
    """Keep the worker idle until the next weekday 09:15–09:35 IST window."""
    now = now.astimezone(IST)
    if now.weekday() < 5 and SCAN_START <= now.time() < EXIT_TIME:
        return 1.0

    next_start = now.replace(
        hour=SCAN_START.hour,
        minute=SCAN_START.minute,
        second=0,
        microsecond=0,
    )
    if now.time() >= SCAN_START:
        next_start += timedelta(days=1)
    while next_start.weekday() >= 5:
        next_start += timedelta(days=1)
    return max(1.0, (next_start - now).total_seconds())


class Store:
    def __init__(self, path):
        os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
        self.path = path
        self.lock = threading.RLock()
        with self.connect() as db:
            db.executescript(
                """
                CREATE TABLE IF NOT EXISTS config (
                    id INTEGER PRIMARY KEY CHECK (id = 1),
                    symbol TEXT NOT NULL DEFAULT 'AUTO',
                    quantity INTEGER NOT NULL DEFAULT 1,
                    limit_price REAL NOT NULL DEFAULT 0,
                    live_armed INTEGER NOT NULL DEFAULT 0,
                    enabled INTEGER NOT NULL DEFAULT 0
                );
                INSERT OR IGNORE INTO config (id) VALUES (1);
                CREATE TABLE IF NOT EXISTS daily_state (
                    trade_date TEXT PRIMARY KEY,
                    attempts INTEGER NOT NULL DEFAULT 0,
                    auto_attempted INTEGER NOT NULL DEFAULT 0,
                    last_status TEXT NOT NULL DEFAULT 'Waiting'
                );
                CREATE TABLE IF NOT EXISTS positions (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    trade_date TEXT NOT NULL,
                    symbol TEXT NOT NULL,
                    option_symbol TEXT NOT NULL,
                    token TEXT NOT NULL,
                    exchange TEXT NOT NULL,
                    quantity INTEGER NOT NULL,
                    entry_order_id TEXT,
                    exit_order_id TEXT,
                    entry_mode TEXT NOT NULL,
                    status TEXT NOT NULL,
                    created_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS flow_snapshots (
                    trade_date TEXT NOT NULL,
                    symbol TEXT NOT NULL,
                    captured_at TEXT NOT NULL,
                    traded_volume REAL NOT NULL,
                    buy_quantity REAL NOT NULL,
                    sell_quantity REAL NOT NULL,
                    PRIMARY KEY (trade_date, symbol, captured_at)
                );
                """
            )
            config_columns = {
                row["name"] for row in db.execute("PRAGMA table_info(config)")
            }
            if "enabled" not in config_columns:
                db.execute(
                    "ALTER TABLE config ADD COLUMN enabled INTEGER NOT NULL DEFAULT 0"
                )
            daily_columns = {
                row["name"] for row in db.execute("PRAGMA table_info(daily_state)")
            }
            if "auto_attempted" not in daily_columns:
                db.execute(
                    "ALTER TABLE daily_state ADD COLUMN auto_attempted INTEGER NOT NULL DEFAULT 0"
                )

    @contextmanager
    def connect(self):
        db = sqlite3.connect(self.path, timeout=10)
        db.row_factory = sqlite3.Row
        try:
            yield db
            db.commit()
        except Exception:
            db.rollback()
            raise
        finally:
            db.close()

    def config(self):
        with self.lock, self.connect() as db:
            row = db.execute("SELECT * FROM config WHERE id = 1").fetchone()
            return dict(row)

    def update_config(self, symbol, quantity, limit_price, live_armed, enabled):
        if symbol not in ("AUTO", *SYMBOLS.keys()):
            raise ValueError("symbol must be AUTO, NIFTY, BANKNIFTY, or SENSEX")
        if type(quantity) is not int or quantity < 1:
            raise ValueError("quantity must be a positive whole number of lots")
        if (
            type(limit_price) not in (int, float)
            or not math.isfinite(limit_price)
            or limit_price <= 0
        ):
            raise ValueError("limit price must be greater than zero")
        if type(live_armed) is not bool or type(enabled) is not bool:
            raise ValueError("live_armed and enabled must be booleans")
        with self.lock, self.connect() as db:
            db.execute(
                """UPDATE config SET symbol = ?, quantity = ?, limit_price = ?,
                   live_armed = ?, enabled = ? WHERE id = 1""",
                (
                    symbol,
                    quantity,
                    float(limit_price),
                    int(bool(live_armed)),
                    int(bool(enabled)),
                ),
            )

    def record_snapshot(self, trade_day, symbol, volume, buy, sell):
        stamp = datetime.now(IST).isoformat(timespec="seconds")
        with self.lock, self.connect() as db:
            db.execute(
                """INSERT OR REPLACE INTO flow_snapshots
                   (trade_date, symbol, captured_at, traded_volume, buy_quantity,
                    sell_quantity) VALUES (?, ?, ?, ?, ?, ?)""",
                (trade_day, symbol, stamp, volume, buy, sell),
            )

    def flow_imbalance(self, trade_day, symbol):
        with self.lock, self.connect() as db:
            rows = db.execute(
                """SELECT buy_quantity, sell_quantity FROM flow_snapshots
                   WHERE trade_date = ? AND symbol = ? ORDER BY captured_at""",
                (trade_day, symbol),
            ).fetchall()
        total = sum(row["buy_quantity"] + row["sell_quantity"] for row in rows)
        if not total:
            return 0.0
        return sum(row["buy_quantity"] - row["sell_quantity"] for row in rows) / total

    def reserve_shot(self, trade_day, auto=False):
        with self.lock, self.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            db.execute(
                "INSERT OR IGNORE INTO daily_state (trade_date) VALUES (?)",
                (trade_day,),
            )
            row = db.execute(
                "SELECT attempts, auto_attempted FROM daily_state WHERE trade_date = ?",
                (trade_day,),
            ).fetchone()
            if row["attempts"] >= MAX_SHOTS_PER_DAY or (auto and row["auto_attempted"]):
                db.rollback()
                return False
            db.execute(
                """UPDATE daily_state SET attempts = attempts + 1,
                   auto_attempted = MAX(auto_attempted, ?),
                   last_status = 'Processing' WHERE trade_date = ?""",
                (int(auto), trade_day),
            )
            db.commit()
            return True

    def set_status(self, trade_day, status):
        with self.lock, self.connect() as db:
            db.execute(
                """INSERT INTO daily_state (trade_date, last_status) VALUES (?, ?)
                   ON CONFLICT(trade_date) DO UPDATE SET last_status = excluded.last_status""",
                (trade_day, status[:300]),
            )

    def add_position(self, trade_day, signal, contract, quantity, mode, order_id):
        with self.lock, self.connect() as db:
            db.execute(
                """INSERT INTO positions
                   (trade_date, symbol, option_symbol, token, exchange, quantity,
                    entry_order_id, entry_mode, status, created_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'OPEN', ?)""",
                (
                    trade_day,
                    signal["symbol"],
                    contract["symbol"],
                    contract["token"],
                    contract["exchange"],
                    quantity,
                    order_id,
                    mode,
                    datetime.now(IST).isoformat(timespec="seconds"),
                ),
            )

    def open_positions(self):
        with self.lock, self.connect() as db:
            return [
                dict(row)
                for row in db.execute(
                    """SELECT * FROM positions
                       WHERE status IN ('OPEN', 'EXIT_PENDING') ORDER BY id"""
                )
            ]

    def mark_exit_pending(self, position_id, order_id):
        with self.lock, self.connect() as db:
            db.execute(
                """UPDATE positions SET status = 'EXIT_PENDING', exit_order_id = ?
                   WHERE id = ? AND status != 'CLOSED'""",
                (order_id, position_id),
            )

    def reopen_position(self, position_id):
        with self.lock, self.connect() as db:
            db.execute(
                """UPDATE positions SET status = 'OPEN'
                   WHERE id = ? AND status = 'EXIT_PENDING'""",
                (position_id,),
            )

    def close_position(self, position_id, order_id):
        with self.lock, self.connect() as db:
            db.execute(
                """UPDATE positions SET status = 'CLOSED', exit_order_id = ?
                   WHERE id = ? AND status != 'CLOSED'""",
                (order_id, position_id),
            )

    def status(self):
        today = datetime.now(IST).date().isoformat()
        with self.lock, self.connect() as db:
            daily = db.execute(
                "SELECT * FROM daily_state WHERE trade_date = ?", (today,)
            ).fetchone()
        config = self.config()
        live_allowed = os.environ.get("DARK_POOL_LIVE_TRADING", "").lower() == "true"
        config["live_armed"] = bool(config["live_armed"] and live_allowed)
        config["live_allowed"] = live_allowed
        return {
            "trade_date": today,
            "attempts": daily["attempts"] if daily else 0,
            "max_shots": MAX_SHOTS_PER_DAY,
            "last_status": daily["last_status"] if daily else "Waiting",
            "positions": self.open_positions(),
            "config": config,
        }


class AngelOne:
    def __init__(self):
        import pyotp
        from SmartApi import SmartConnect

        api_key = os.environ.get("API_KEY")
        client_id = os.environ.get("CLIENT_ID")
        pin = os.environ.get("PIN")
        totp_secret = os.environ.get("TOTP_SECRET")
        if not all((api_key, client_id, pin, totp_secret)):
            raise RuntimeError("AngelOne API_KEY, CLIENT_ID, PIN, and TOTP_SECRET are required")
        self.api = SmartConnect(api_key=api_key)
        session = self.api.generateSession(
            client_id, pin, pyotp.TOTP(totp_secret).now()
        )
        if not session or not session.get("status"):
            raise RuntimeError("AngelOne session could not be created")

    def instruments(self):
        import requests

        response = requests.get(INSTRUMENT_MASTER_URL, timeout=30)
        response.raise_for_status()
        return response.json()

    def market_depth(self, tokens_by_exchange):
        return self.api.getMarketData("FULL", tokens_by_exchange)

    def candles(self, exchange, token, interval, start, end):
        response = self.api.getCandleData(
            {
                "exchange": exchange,
                "symboltoken": token,
                "interval": interval,
                "fromdate": start.strftime("%Y-%m-%d %H:%M"),
                "todate": end.strftime("%Y-%m-%d %H:%M"),
            }
        )
        if not response or not response.get("status"):
            raise RuntimeError(f"AngelOne candle request failed: {response}")
        return response.get("data") or []

    def place_limit_order(self, contract, side, quantity, price):
        return self.api.placeOrder(
            {
                "variety": "NORMAL",
                "tradingsymbol": contract["symbol"],
                "symboltoken": contract["token"],
                "transactiontype": side,
                "exchange": contract["exchange"],
                "ordertype": "LIMIT",
                "producttype": "INTRADAY",
                "duration": "DAY",
                "price": str(price),
                "quantity": str(quantity),
            }
        )

    def place_exit_order(self, position):
        return self.api.placeOrder(
            {
                "variety": "NORMAL",
                "tradingsymbol": position["option_symbol"],
                "symboltoken": position["token"],
                "transactiontype": "SELL",
                "exchange": position["exchange"],
                "ordertype": "MARKET",
                "producttype": "INTRADAY",
                "duration": "DAY",
                "price": "0",
                "quantity": str(position["quantity"]),
            }
        )

    def order_book(self):
        response = self.api.orderBook()
        if not response or not response.get("status"):
            raise RuntimeError(f"AngelOne order-book request failed: {response}")
        return response.get("data") or []

    def cancel_order(self, order_id):
        return self.api.cancelOrder(order_id, "NORMAL")


class Sniper:
    def __init__(self, store):
        self.store = store
        self.last_snapshot = None
        self.last_auto_attempt = None
        self.api = None
        self.master = None
        self.master_loaded_at = None

    def _client_and_master(self):
        if self.api is None:
            self.api = AngelOne()
        today = datetime.now(IST).date()
        if self.master is None or self.master_loaded_at != today:
            self.master = self.api.instruments()
            self.master_loaded_at = today
        return self.api, self.master

    @staticmethod
    def _nearest_contract(instruments, underlying, direction, price):
        _, exchange = SYMBOLS[underlying]
        options = [
            item
            for item in instruments
            if item.get("name") == underlying
            and item.get("instrumenttype") == "OPTIDX"
            and item.get("exch_seg") == exchange
            and item.get("symbol", "").endswith(direction)
            and item.get("expiry")
        ]
        today = datetime.now(IST).date()
        expiries = sorted(
            {
                datetime.strptime(item["expiry"].title(), "%d%b%Y").date()
                for item in options
                if datetime.strptime(item["expiry"].title(), "%d%b%Y").date() >= today
            }
        )
        if not expiries:
            raise RuntimeError(f"No unexpired {underlying} option contracts were found")
        expiry = expiries[0]
        expiry_options = [
            item for item in options
            if datetime.strptime(item["expiry"].title(), "%d%b%Y").date() == expiry
        ]
        for item in expiry_options:
            item["_strike"] = float(item["strike"]) / 100
        contract = min(expiry_options, key=lambda item: abs(item["_strike"] - price))
        lot_size = int(contract["lotsize"])
        if lot_size < 1:
            raise RuntimeError(f"Invalid option lot size for {contract['symbol']}")
        return {
            "symbol": contract["symbol"],
            "token": contract["token"],
            "exchange": exchange,
            "lot_size": lot_size,
            "strike": contract["_strike"],
        }

    @staticmethod
    def _depth_values(item):
        depth = item.get("depth") or {}
        buyers = depth.get("buy") or []
        sellers = depth.get("sell") or []
        buy = sum(float(level.get("quantity", 0)) for level in buyers)
        sell = sum(float(level.get("quantity", 0)) for level in sellers)
        buy = buy or float(item.get("totalBuyQuantity", 0))
        sell = sell or float(item.get("totalSellQuantity", 0))
        return buy, sell, float(item.get("tradeVolume", 0))

    @staticmethod
    def _candle_time(value):
        stamp = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
        if stamp.tzinfo is None:
            stamp = stamp.replace(tzinfo=IST)
        return stamp.astimezone(IST)

    @staticmethod
    def _futures(instruments, today):
        futures = {}
        tokens = {}
        for underlying, (name, exchange) in SYMBOLS.items():
            candidates = [
                item for item in instruments
                if item.get("name") == name
                and item.get("instrumenttype") == "FUTIDX"
                and item.get("exch_seg") == exchange
                and item.get("expiry")
            ]
            expiries = sorted(
                datetime.strptime(item["expiry"].title(), "%d%b%Y").date()
                for item in candidates
                if datetime.strptime(item["expiry"].title(), "%d%b%Y").date() >= today
            )
            if not expiries:
                raise RuntimeError(f"No unexpired {underlying} futures contracts were found")
            expiry = expiries[0]
            future = next(
                item for item in candidates
                if datetime.strptime(item["expiry"].title(), "%d%b%Y").date() == expiry
            )
            futures[underlying] = future
            tokens.setdefault(exchange, []).append(future["token"])
        return futures, tokens

    def _market_depth(self, api, tokens):
        market = api.market_depth(tokens)
        if not market or not market.get("status"):
            raise RuntimeError(f"AngelOne market-depth request failed: {market}")
        return {
            str(item.get("symbolToken")): item
            for item in (market.get("data") or {}).get("fetched", [])
        }

    def capture_order_flow(self):
        api, instruments = self._client_and_master()
        now = datetime.now(IST)
        futures, tokens = self._futures(instruments, now.date())
        fetched = self._market_depth(api, tokens)
        day = now.date().isoformat()
        for underlying, future in futures.items():
            item = fetched.get(str(future["token"]))
            if item is None:
                raise RuntimeError(f"AngelOne returned no market depth for {underlying}")
            buy, sell, volume = self._depth_values(item)
            self.store.record_snapshot(day, underlying, volume, buy, sell)

    def snapshot(self):
        api, instruments = self._client_and_master()
        now = datetime.now(IST)
        futures, tokens = self._futures(instruments, now.date())
        fetched = self._market_depth(api, tokens)
        day = now.date().isoformat()
        result = {}
        for underlying, future in futures.items():
            exchange = future["exch_seg"]
            token = str(future["token"])
            item = fetched.get(token)
            if item is None:
                raise RuntimeError(f"AngelOne returned no market depth for {underlying}")
            buy, sell, volume = self._depth_values(item)

            prior_start = (now - timedelta(days=30)).replace(
                hour=9, minute=15, second=0, microsecond=0
            )
            history = api.candles(exchange, token, "ONE_MINUTE", prior_start, now)
            dates = {}
            for candle in history:
                stamp = self._candle_time(candle[0])
                if (
                    day_time(9, 15) <= stamp.time().replace(tzinfo=None) < day_time(9, 30)
                ):
                    dates.setdefault(stamp.date().isoformat(), 0.0)
                    dates[stamp.date().isoformat()] += float(candle[5])
            today_volume = dates.get(day, 0)
            historical = [v for k, v in dates.items() if k != day and v > 0]
            average_volume = sum(historical) / len(historical) if historical else 0
            relative_volume = today_volume / average_volume if average_volume else 0

            daily = api.candles(
                exchange, token, "ONE_DAY", now - timedelta(days=10), now
            )
            previous = [
                candle for candle in daily
                if self._candle_time(candle[0]).date() < now.date()
            ]
            previous.sort(key=lambda candle: self._candle_time(candle[0]))
            today = [
                candle for candle in history
                if self._candle_time(candle[0]).date() == now.date()
                and day_time(9, 15)
                <= self._candle_time(candle[0]).time().replace(tzinfo=None)
                < day_time(9, 30)
            ]
            today.sort(key=lambda candle: self._candle_time(candle[0]))
            gap = 0.0
            if previous and today:
                previous_close = float(previous[-1][4])
                opening = float(today[0][1])
                if previous_close:
                    gap = (opening - previous_close) / previous_close * 100
            result[underlying] = {
                "gap_percent": gap,
                "relative_volume": relative_volume,
                "order_flow_imbalance": self.store.flow_imbalance(day, underlying),
                "future_price": float(item.get("ltp", 0)),
                "volume": today_volume,
                "buy_quantity": buy,
                "sell_quantity": sell,
            }
        return api, instruments, result

    def execute(self, manual=False):
        now = datetime.now(IST)
        trade_day = now.date().isoformat()
        config = self.store.config()
        if not config["enabled"]:
            self.store.set_status(trade_day, "Sniper is disabled")
            return False
        if not self.store.reserve_shot(trade_day, auto=not manual):
            self.store.set_status(trade_day, "Daily limit reached (2 shots)")
            return False
        try:
            api, instruments, raw = self.snapshot()
            signals = {
                symbol: signal_for_index(
                    data["gap_percent"],
                    data["relative_volume"],
                    data["order_flow_imbalance"],
                )
                for symbol, data in raw.items()
            }
            if config["symbol"] != "AUTO":
                signals = {config["symbol"]: signals.get(config["symbol"])}
            signal = choose_signal(signals)
            if signal is None:
                self.store.set_status(trade_day, "No aligned gap, volume, and order-flow signal")
                return False
            underlying_price = raw[signal["symbol"]]["future_price"]
            if underlying_price <= 0:
                raise RuntimeError("AngelOne returned an invalid futures price")
            contract = self._nearest_contract(
                instruments, signal["symbol"], signal["direction"], underlying_price
            )
            quantity = config["quantity"] * contract["lot_size"]
            live_enabled = os.environ.get("DARK_POOL_LIVE_TRADING", "").lower() == "true"
            live = bool(config["live_armed"] and live_enabled)
            if live:
                response = api.place_limit_order(
                    contract, "BUY", quantity, config["limit_price"]
                )
                order_id = self._order_id(response)
                status = "Live entry submitted"
            else:
                order_id = None
                status = "Paper entry recorded"
            self.store.add_position(
                trade_day, signal, contract, quantity, "LIVE" if live else "PAPER", order_id
            )
            self.store.set_status(
                trade_day,
                f"{status}: {signal['symbol']} {signal['direction']} "
                f"{contract['strike']} score={signal['score']:.5f}",
            )
            return True
        except Exception as exc:
            self.store.set_status(trade_day, f"Entry failed: {exc}")
            return False

    def exit_positions(self):
        api = self.api
        for position in self.store.open_positions():
            if position["entry_mode"] == "LIVE":
                api = api or AngelOne()
                self.api = api
                if position["status"] == "EXIT_PENDING":
                    exit_id = position["exit_order_id"]
                    exit_order = next(
                        (
                            item
                            for item in api.order_book()
                            if str(item.get("orderid")) == str(exit_id)
                        ),
                        None,
                    )
                    if exit_order is None:
                        raise RuntimeError(f"AngelOne could not find exit order {exit_id}")
                    exit_status = str(exit_order.get("orderstatus", "")).lower()
                    if exit_status in ("complete", "completed", "filled"):
                        self.store.close_position(position["id"], exit_id)
                    elif exit_status in ("cancelled", "canceled", "rejected"):
                        self.store.reopen_position(position["id"])
                    continue
                order_id = position["entry_order_id"]
                order = next(
                    (
                        item
                        for item in api.order_book()
                        if str(item.get("orderid")) == str(order_id)
                    ),
                    None,
                )
                if order is None:
                    raise RuntimeError(f"AngelOne could not find entry order {order_id}")
                order_status = str(order.get("orderstatus", "")).lower()
                if order_status not in (
                    "complete", "completed", "filled", "cancelled", "canceled", "rejected"
                ):
                    api.cancel_order(order_id)
                    order = next(
                        (
                            item
                            for item in api.order_book()
                            if str(item.get("orderid")) == str(order_id)
                        ),
                        None,
                    )
                    if order is None:
                        raise RuntimeError(f"AngelOne could not confirm entry order {order_id}")
                    order_status = str(order.get("orderstatus", "")).lower()
                    if order_status not in (
                        "cancelled", "canceled", "rejected", "complete", "completed", "filled"
                    ):
                        raise RuntimeError(f"Entry order {order_id} is still active after cancel")
                filled = int(float(order.get("filledshares", 0) or 0))
                if not filled and order_status in ("complete", "completed", "filled"):
                    filled = position["quantity"]
                if filled:
                    position["quantity"] = filled
                    response = api.place_exit_order(position)
                    order_id = self._order_id(response)
                    self.store.mark_exit_pending(position["id"], order_id)
                else:
                    order_id = "entry-not-filled"
                    self.store.close_position(position["id"], order_id)
            else:
                order_id = "paper-exit"
                self.store.close_position(position["id"], order_id)
        return self.store.open_positions()

    @staticmethod
    def _order_id(response):
        if isinstance(response, str) and response:
            return response
        if isinstance(response, dict) and response.get("status"):
            order_id = (response.get("data") or {}).get("orderid")
            if order_id:
                return str(order_id)
        raise RuntimeError(f"AngelOne did not accept the order: {response}")

    def tick(self):
        now = datetime.now(IST)
        if now.weekday() < 5 and SCAN_START <= now.time() < SCAN_END:
            slot = now.replace(second=0, microsecond=0)
            if self.last_snapshot != slot:
                self.last_snapshot = slot
                try:
                    self.capture_order_flow()
                except Exception as exc:
                    self.store.set_status(now.date().isoformat(), f"Signal collection error: {exc}")
        if now.weekday() < 5 and ENTRY_TIME <= now.time() < EXIT_TIME:
            today = now.date().isoformat()
            if self.last_auto_attempt != today:
                self.last_auto_attempt = today
                self.execute()
        if now.weekday() < 5 and now.time() >= EXIT_TIME and self.store.open_positions():
            try:
                remaining = self.exit_positions()
                status = (
                    "Open positions exited at cutoff"
                    if not remaining
                    else f"Exit pending broker confirmation for {len(remaining)} position(s)"
                )
                self.store.set_status(now.date().isoformat(), status)
            except Exception as exc:
                self.store.set_status(now.date().isoformat(), f"Exit failed: {exc}")


def _json_response(handler, status, body, origin=None):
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


def make_handler(store, sniper):
    token = os.environ.get("SNIPER_TOKEN", "")
    allowed_origins = {
        item.strip()
        for item in os.environ.get("DARK_POOL_ALLOWED_ORIGINS", "").split(",")
        if item.strip()
    }

    class Handler(BaseHTTPRequestHandler):
        def _origin(self):
            origin = self.headers.get("Origin")
            if origin and origin not in allowed_origins:
                return None
            return origin

        def _authorized(self):
            supplied = self.headers.get("Authorization", "")
            return bool(token) and hmac.compare_digest(supplied, f"Bearer {token}")

        def do_OPTIONS(self):
            origin = self._origin()
            if self.headers.get("Origin") and origin is None:
                return _json_response(self, 403, {"error": "Origin not allowed"})
            self.send_response(204)
            self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
            self.send_header("Access-Control-Allow-Headers", "Authorization, Content-Type")
            if origin:
                self.send_header("Access-Control-Allow-Origin", origin)
                self.send_header("Vary", "Origin")
            self.end_headers()

        def do_GET(self):
            path = urlparse(self.path).path
            if path == "/healthz":
                return _json_response(self, 200, {"status": "ok"})
            if path != "/api/dark-pool/status":
                return _json_response(self, 404, {"error": "Not found"})
            origin = self._origin()
            if self.headers.get("Origin") and origin is None:
                return _json_response(self, 403, {"error": "Origin not allowed"})
            if not self._authorized():
                return _json_response(self, 401, {"error": "Unauthorized"}, origin)
            now = datetime.now(IST)
            target = now.replace(
                hour=ENTRY_TIME.hour, minute=ENTRY_TIME.minute,
                second=ENTRY_TIME.second, microsecond=0
            )
            if now >= target:
                target += timedelta(days=1)
            while target.weekday() >= 5:
                target += timedelta(days=1)
            return _json_response(
                self,
                200,
                {**store.status(), "server_time": now.isoformat(),
                 "entry_at": target.isoformat(), "exit_at": EXIT_TIME.isoformat()},
                origin,
            )

        def do_POST(self):
            origin = self._origin()
            if self.headers.get("Origin") and origin is None:
                return _json_response(self, 403, {"error": "Origin not allowed"})
            if not self._authorized():
                return _json_response(self, 401, {"error": "Unauthorized"}, origin)
            path = urlparse(self.path).path
            try:
                length = int(self.headers.get("Content-Length", "0"))
                if length < 0 or length > 4096:
                    raise ValueError("Request body size is invalid")
                payload = json.loads(self.rfile.read(length) or b"{}")
                if not isinstance(payload, dict):
                    raise ValueError("Request body must be a JSON object")
                if path == "/api/dark-pool/config":
                    requested_live = payload.get("live_armed", False)
                    enabled = payload.get("enabled", False)
                    if type(requested_live) is not bool or type(enabled) is not bool:
                        raise ValueError("live_armed and enabled must be booleans")
                    live_enabled = os.environ.get("DARK_POOL_LIVE_TRADING", "").lower() == "true"
                    live_armed = requested_live and live_enabled
                    store.update_config(
                        payload.get("symbol", "AUTO"),
                        payload.get("quantity"),
                        payload.get("limit_price"),
                        live_armed,
                        enabled,
                    )
                    return _json_response(self, 200, store.status(), origin)
                if path == "/api/dark-pool/fire":
                    now = datetime.now(IST).time()
                    if now < ENTRY_TIME or now >= EXIT_TIME:
                        raise ValueError("Manual shots are allowed only from 09:30:02 to 09:35 IST")
                    if not store.config()["enabled"]:
                        raise ValueError("Enable the sniper before requesting a second shot")
                    threading.Thread(target=sniper.execute, kwargs={"manual": True}, daemon=True).start()
                    return _json_response(self, 202, {"status": "Second shot queued"}, origin)
                return _json_response(self, 404, {"error": "Not found"}, origin)
            except (ValueError, json.JSONDecodeError) as exc:
                return _json_response(self, 400, {"error": str(exc)}, origin)
            except Exception as exc:
                return _json_response(self, 500, {"error": str(exc)}, origin)

        def log_message(self, _format, *_args):
            return

    return Handler


def run_worker(sniper):
    while True:
        try:
            sniper.tick()
        except Exception:
            logging.exception("Dark Pool Sniper scheduler tick failed")
        time.sleep(scheduler_delay(datetime.now(IST)))


def main():
    token = os.environ.get("SNIPER_TOKEN", "")
    if len(token) < 32 or token.startswith("replace-"):
        raise RuntimeError("Set SNIPER_TOKEN to a random value of at least 32 characters")
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    db_path = os.environ.get("DARK_POOL_DB_PATH", "/data/dark_pool.sqlite3")
    store = Store(db_path)
    sniper = Sniper(store)
    threading.Thread(target=run_worker, args=(sniper,), daemon=True).start()
    host = os.environ.get("DARK_POOL_HOST", "0.0.0.0")
    port = int(os.environ.get("PORT", os.environ.get("DARK_POOL_PORT", "8080")))
    server = ThreadingHTTPServer((host, port), make_handler(store, sniper))
    print(f"Dark Pool Sniper listening on {host}:{port}", flush=True)
    server.serve_forever()


if __name__ == "__main__":
    main()
