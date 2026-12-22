import ast
import json
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path
import sys
from types import SimpleNamespace
from unittest.mock import Mock, patch

from dark_pool_api import _origin_allowed
from dark_pool_sniper_service import (
    IST,
    Sniper,
    Store,
    VercelKVStore,
    choose_signal,
    in_cron_window,
    signal_for_index,
)


class SignalTests(unittest.TestCase):
    def test_gap_and_order_flow_must_align(self):
        signal = signal_for_index(0.5, 1.4, 0.25)
        self.assertEqual(signal["direction"], "CE")
        self.assertGreater(signal["score"], 0)
        self.assertIsNone(signal_for_index(0.5, 1.4, -0.25))
        self.assertIsNone(signal_for_index(0.5, 0.9, 0.25))

    def test_highest_scoring_index_wins(self):
        selected = choose_signal(
            {
                "NIFTY": signal_for_index(0.2, 1.2, 0.1),
                "BANKNIFTY": signal_for_index(-0.4, 1.5, -0.2),
                "SENSEX": None,
            }
        )
        self.assertEqual(selected["symbol"], "BANKNIFTY")
        self.assertEqual(selected["direction"], "PE")

    def test_cron_window_is_weekdays_0915_through_0935_ist(self):
        samples = (
            (datetime(2026, 12, 21, 9, 14, 59, tzinfo=IST), False),
            (datetime(2026, 12, 21, 9, 15, 0, tzinfo=IST), True),
            (datetime(2026, 12, 21, 9, 35, 59, tzinfo=IST), True),
            (datetime(2026, 12, 21, 9, 36, 0, tzinfo=IST), False),
            (datetime(2026, 12, 26, 9, 20, 0, tzinfo=IST), False),
        )
        for now, expected in samples:
            with self.subTest(now=now):
                self.assertEqual(in_cron_window(now), expected)


class StoreTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.store = Store(str(Path(self.temp_dir.name) / "sniper.sqlite3"))

    def tearDown(self):
        self.temp_dir.cleanup()

    def test_daily_limit_and_single_automatic_shot_are_durable(self):
        day = "2026-12-22"
        self.assertTrue(self.store.reserve_shot(day, auto=True))
        self.assertFalse(self.store.reserve_shot(day, auto=True))
        self.assertTrue(self.store.reserve_shot(day))
        self.assertFalse(self.store.reserve_shot(day))
        restarted_store = Store(self.store.path)
        self.assertFalse(restarted_store.reserve_shot(day))
        self.assertEqual(self.store.status()["max_shots"], 2)

    def test_concurrent_reservations_cannot_exceed_daily_limit(self):
        day = "2026-12-23"
        with ThreadPoolExecutor(max_workers=8) as pool:
            results = list(pool.map(lambda _: self.store.reserve_shot(day), range(8)))
        self.assertEqual(sum(results), 2)

    def test_configuration_is_disabled_and_paper_by_default(self):
        config = self.store.config()
        self.assertEqual(config["enabled"], 0)
        self.assertEqual(config["live_armed"], 0)
        self.store.update_config("NIFTY", 2, 125.5, False, True)
        self.assertEqual(self.store.config()["symbol"], "NIFTY")
        self.assertEqual(self.store.config()["enabled"], 1)

    def test_live_exit_remains_tracked_until_broker_confirms_fill(self):
        class FakeAngelOne:
            order_book_calls = 0
            exit_order_calls = 0

            def order_book(self):
                self.order_book_calls += 1
                orders = [
                    {"orderid": "entry-1", "orderstatus": "complete", "filledshares": "25"}
                ]
                if self.order_book_calls > 1:
                    orders.append(
                        {"orderid": "exit-1", "orderstatus": "complete", "filledshares": "25"}
                    )
                return orders

            def place_exit_order(self, _position):
                self.exit_order_calls += 1
                return {"status": True, "data": {"orderid": "exit-1"}}

        day = "2026-12-22"
        self.store.add_position(
            day,
            {"symbol": "NIFTY"},
            {
                "symbol": "NIFTY22DEC26CE",
                "token": "123",
                "exchange": "NFO",
            },
            25,
            "LIVE",
            "entry-1",
        )
        sniper = Sniper(self.store)
        fake_api = FakeAngelOne()
        sniper.api = fake_api

        pending = sniper.exit_positions()
        self.assertEqual(pending[0]["status"], "EXIT_PENDING")
        self.assertEqual(fake_api.exit_order_calls, 1)

        self.assertEqual(sniper.exit_positions(), [])
        self.assertEqual(fake_api.exit_order_calls, 1)


class VercelKVTests(unittest.TestCase):
    def test_vercel_crons_cover_only_the_requested_ist_window(self):
        config_path = Path(__file__).parents[1] / "vercel.json"
        crons = json.loads(config_path.read_text())["crons"]
        self.assertEqual(
            crons,
            [
                {"path": "/api/dark-pool/cron-scan", "schedule": "45-59 3 * * 1-5"},
                {"path": "/api/dark-pool/cron-manage", "schedule": "0-5 4 * * 1-5"},
            ],
        )
        self.assertEqual(len({cron["path"] for cron in crons}), len(crons))

    def test_api_directory_contains_only_function_entrypoints(self):
        api_dir = Path(__file__).parents[1] / "api"
        python_files = sorted(api_dir.rglob("*.py"))
        self.assertNotIn(api_dir / "__init__.py", python_files)
        self.assertNotIn(api_dir / "dark_pool_common.py", python_files)
        for path in python_files:
            with self.subTest(path=path.relative_to(api_dir)):
                tree = ast.parse(path.read_text())
                names = {
                    node.name
                    for node in tree.body
                    if isinstance(node, (ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef))
                }
                self.assertIn("handler", names)

    def test_daily_shot_reservation_uses_atomic_kv_script(self):
        response = Mock()
        response.json.return_value = {"result": [1, 1, "1"]}
        post = Mock(return_value=response)
        with patch.dict(
            "os.environ",
            {
                "KV_REST_API_URL": "https://kv.example.test",
                "KV_REST_API_TOKEN": "test-token",
            },
        ), patch.dict(sys.modules, {"requests": SimpleNamespace(post=post)}):
            store = VercelKVStore()
            self.assertTrue(store.reserve_shot("2026-12-22", auto=True))

        command = post.call_args.kwargs["json"]
        self.assertEqual(command[0], "EVAL")
        self.assertIn("HINCRBY", command[1])
        self.assertEqual(command[3], "dark-pool:daily:2026-12-22")


class DashboardTests(unittest.TestCase):
    def test_widget_uses_same_origin_without_service_url_or_token_inputs(self):
        widget = (Path(__file__).parents[1] / "dark-pool-sniper-widget.js").read_text()
        self.assertNotIn('id="dps-url"', widget)
        self.assertNotIn('id="dps-token"', widget)
        self.assertIn('fetch(path', widget)
        self.assertIn('"/api/dark-pool/config"', widget)

    def test_dashboard_writes_require_an_allowed_same_origin(self):
        allowed_origin = "https://dashboard.example.test"
        request = SimpleNamespace(headers={"Origin": allowed_origin})
        with patch.dict(
            "os.environ",
            {"DARK_POOL_ALLOWED_ORIGINS": allowed_origin},
        ):
            self.assertTrue(_origin_allowed(request, require_origin=True))
            request.headers["Origin"] = "https://attacker.example.test"
            self.assertFalse(_origin_allowed(request, require_origin=True))
            request.headers.pop("Origin")
            self.assertFalse(_origin_allowed(request, require_origin=True))


if __name__ == "__main__":
    unittest.main()
