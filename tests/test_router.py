import json
import os
import sys
import tempfile
import threading
import time
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from mock_provider import MockProvider, empty, fail, ok  # noqa: E402
from router import DAY, Entry, Exhausted, HttpFailure, Router, RouterError, http_chat  # noqa: E402

MSG = [{"role": "system", "content": "s"}, {"role": "user", "content": "hello"}]


class FakeClock:
    def __init__(self, t=1_000_000.0):
        self.t = t

    def now(self):
        return self.t

    def sleep(self, s):
        self.t += s
        time.sleep(0.0005)


class RouterTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.mock = MockProvider()
        os.environ["TEST_KEY"] = "secret-test-key"
        os.environ.pop("NO_SUCH_KEY", None)

    @classmethod
    def tearDownClass(cls):
        cls.mock.stop()

    def setUp(self):
        self.mock.scripts.clear()
        self.mock.defaults.clear()
        self.mock.calls.clear()
        self.mock.models_seen.clear()
        self.mock.auth_seen.clear()
        self.mock.max_in_flight.clear()
        self.mock.max_total_in_flight = 0
        self.clock = FakeClock()

    def cfg(self, names=("a", "b"), pool_extra=None, entry_extra=None, router=None):
        models = {}
        for n in names:
            models[n] = {"base_url": self.mock.url(n), "model": f"model-{n}", "api_key_env": "TEST_KEY",
                         **(entry_extra or {}).get(n, {})}
        c = {"models": models, "pools": {"P": {"entries": list(names), **(pool_extra or {})}}}
        if router:
            c["router"] = router
        return c

    def router(self, cfg, state_path=None):
        return Router(cfg, state_path=state_path, clock=self.clock.now, sleep=self.clock.sleep)

    def test_429_falls_back_and_cools_down_then_recovers(self):
        r = self.router(self.cfg())
        self.mock.script("a", fail(429, retry_after=30))
        res = r.complete("P", MSG)
        self.assertEqual(res.entry_key, "b")
        self.assertEqual(self.mock.calls, {"a": 1, "b": 1})
        res = r.complete("P", MSG)
        self.assertEqual(res.entry_key, "b")
        self.assertEqual(self.mock.calls["a"], 1)
        self.clock.t += 31
        res = r.complete("P", MSG)
        self.assertEqual(res.entry_key, "a")

    def test_server_error_ladder_and_success_resets(self):
        r = self.router(self.cfg(("a",)))
        e = r.entries["a"]
        self.mock.script("a", fail(500), ok())
        res = r.complete("P", MSG)
        self.assertEqual(res.entry_key, "a")
        self.assertEqual(e.fail_streak, 0)
        self.assertGreaterEqual(self.clock.t - 1_000_000.0, 20)

    def test_repeated_failures_escalate_and_give_up(self):
        r = self.router(self.cfg(("a",), router={"max_wait_s": 60}))
        self.mock.default("a", fail(500))
        with self.assertRaises(Exhausted) as cm:
            r.complete("P", MSG)
        self.assertIn("a:", str(cm.exception))
        self.assertGreaterEqual(r.entries["a"].fail_streak, 2)

    def test_auth_error_24h_cooldown_and_fallback(self):
        r = self.router(self.cfg())
        self.mock.script("a", fail(401))
        res = r.complete("P", MSG)
        self.assertEqual(res.entry_key, "b")
        self.assertGreater(r.entries["a"].cooldown_until - self.clock.t, DAY - 5)

    def test_400_skips_entry_for_this_request_only(self):
        r = self.router(self.cfg())
        self.mock.script("a", fail(400))
        res = r.complete("P", MSG)
        self.assertEqual(res.entry_key, "b")
        self.assertEqual(r.entries["a"].cooldown_until, 0.0)
        res = r.complete("P", MSG)
        self.assertEqual(res.entry_key, "a")

    def test_empty_reply_counts_as_server_failure(self):
        r = self.router(self.cfg())
        self.mock.script("a", empty())
        res = r.complete("P", MSG)
        self.assertEqual(res.entry_key, "b")
        self.assertGreater(r.entries["a"].cooldown_until, self.clock.t)

    def test_reasoning_truncation_raises_clear_error_and_triggers_on_failure(self):
        class H(BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def do_POST(self):
                _ = self.rfile.read(int(self.headers.get("Content-Length", 0)))
                data = json.dumps({"choices": [{
                    "finish_reason": "length",
                    "message": {"content": None, "reasoning_content": "long thought"},
                }]}).encode()
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)

        srv = HTTPServer(("127.0.0.1", 0), H)
        t = threading.Thread(target=srv.handle_request, daemon=True)
        t.start()
        try:
            e = Entry("nim", {"base_url": f"http://127.0.0.1:{srv.server_address[1]}/v1", "model": "m"})
            with self.assertRaises(HttpFailure) as cm:
                http_chat(e, MSG, 10)
            self.assertIn("truncated during reasoning", str(cm.exception))
        finally:
            srv.server_close()

        errs = []
        r2 = Router(self.cfg(), clock=self.clock.now, sleep=self.clock.sleep,
                    on_failure=lambda k, m, lbl: errs.append((k, lbl)))
        self.mock.script("a", empty())
        res = r2.complete("P", MSG)
        self.assertEqual(res.entry_key, "b")
        self.assertEqual(errs, [("a", "server")])

    def test_network_error_does_not_count_a_request(self):
        cfg = self.cfg()
        cfg["models"]["a"]["base_url"] = "http://127.0.0.1:9/a/v1"
        cfg["models"]["a"]["limits"] = {"rpm": 5}
        r = self.router(cfg)
        res = r.complete("P", MSG)
        self.assertEqual(res.entry_key, "b")
        self.assertEqual(r.entries["a"].events, [])

    def test_rpm_limit_routes_around_and_waits_when_pinned(self):
        r = self.router(self.cfg(entry_extra={"a": {"limits": {"rpm": 2}}}))
        for _ in range(2):
            self.assertEqual(r.complete("P", MSG).entry_key, "a")
        self.assertEqual(r.complete("P", MSG).entry_key, "b")
        self.assertEqual(self.mock.calls["a"], 2)
        start = self.clock.t
        self.assertEqual(r.complete("a", MSG).entry_key, "a")
        self.assertGreaterEqual(self.clock.t - start, 59)

    def test_pinned_wait_too_long_raises(self):
        r = self.router(self.cfg(("a",), entry_extra={"a": {"limits": {"rpd": 1}}}))
        r.complete("a", MSG)
        with self.assertRaises(Exhausted) as cm:
            r.complete("a", MSG)
        self.assertIn("rpd limit 1", str(cm.exception))

    def test_token_limit_uses_reported_usage(self):
        r = self.router(self.cfg(entry_extra={"a": {"limits": {"tpm": 5000}}}))
        self.mock.default("a", ok(tokens=4000))
        self.assertEqual(r.complete("P", MSG).entry_key, "a")
        self.assertEqual(r.complete("P", MSG).entry_key, "b")
        self.assertEqual(self.mock.calls["a"], 1)
        self.clock.t += 61
        self.assertEqual(r.complete("P", MSG).entry_key, "a")

    def test_request_larger_than_token_limit_is_never_usable(self):
        r = self.router(self.cfg(("a",), entry_extra={"a": {"limits": {"tpm": 100}}}))
        with self.assertRaises(Exhausted) as cm:
            r.complete("a", MSG)
        self.assertIn("larger than the tpm limit", str(cm.exception))
        self.assertEqual(self.mock.calls.get("a", 0), 0)

    def test_placeholder_and_missing_key_are_skipped_with_explanation(self):
        cfg = self.cfg(("a", "b", "c"))
        cfg["models"]["a"]["model"] = "EDIT-ME (pick one)"
        cfg["models"]["b"]["api_key_env"] = "NO_SUCH_KEY"
        r = self.router(cfg)
        self.assertEqual(r.complete("P", MSG).entry_key, "c")
        cfg["models"]["c"]["api_key_env"] = "NO_SUCH_KEY"
        r2 = self.router(cfg)
        with self.assertRaises(Exhausted) as cm:
            r2.complete("P", MSG)
        msg = str(cm.exception)
        self.assertIn("placeholder", msg)
        self.assertIn("NO_SUCH_KEY", msg)

    def test_bad_config_errors(self):
        with self.assertRaises(RouterError):
            self.router({"models": {"a": {"base_url": "x", "model": "m"}}, "pools": {"P": {"entries": ["zzz"]}}})
        with self.assertRaises(RouterError):
            self.router({"models": {"a": {"base_url": "x", "model": "m"}}, "pools": {"a": {"entries": ["a"]}}})
        r = self.router(self.cfg())
        with self.assertRaises(RouterError):
            r.resolve("nope")

    def test_key_and_model_are_sent(self):
        r = self.router(self.cfg(("a",)))
        r.complete("a", MSG)
        self.assertEqual(self.mock.models_seen["a"], ["model-a"])
        self.assertEqual(self.mock.auth_seen["a"], ["Bearer secret-test-key"])

    def test_start_after_rotates_order(self):
        r = self.router(self.cfg(("a", "b", "c")))
        self.assertEqual(r.complete("P", MSG, start_after="a").entry_key, "b")
        self.assertEqual(r.complete("P", MSG, start_after="c").entry_key, "a")

    def test_spread_prefers_most_headroom(self):
        cfg = self.cfg(pool_extra={"strategy": "spread"},
                       entry_extra={"a": {"limits": {"rpd": 10}}, "b": {"limits": {"rpd": 10}}})
        r = self.router(cfg)
        used = [r.complete("P", MSG).entry_key for _ in range(6)]
        self.assertEqual(used.count("a"), 3)
        self.assertEqual(used.count("b"), 3)

    def test_state_survives_restart(self):
        with tempfile.TemporaryDirectory() as d:
            sp = Path(d) / "router_state.json"
            cfg = self.cfg(entry_extra={"a": {"limits": {"rpd": 2}}})
            r = self.router(cfg, state_path=sp)
            self.mock.script("b", fail(429, retry_after=600))
            r.complete("P", MSG)
            r.complete("P", MSG)
            with self.assertRaises(Exhausted):
                r.complete("P", MSG)
            self.assertTrue(sp.exists())
            r2 = self.router(cfg, state_path=sp)
            self.assertEqual(len(r2.entries["a"].events), 2)
            self.assertGreater(r2.entries["b"].cooldown_until, self.clock.t)
            self.mock.calls.clear()
            with self.assertRaises(Exhausted):
                r2.complete("P", MSG)
            self.assertEqual(self.mock.calls, {})

    def run_threads(self, r, target, n):
        out, errs = [], []

        def work():
            try:
                out.append(r.complete(target, MSG).entry_key)
            except Exception as e:  # noqa: BLE001
                errs.append(e)

        ts = [threading.Thread(target=work) for _ in range(n)]
        [t.start() for t in ts]
        [t.join(30) for t in ts]
        return out, errs

    def test_in_flight_cap_single_entry(self):
        r = Router(self.cfg(("a",), entry_extra={"a": {"max_in_flight": 1}}))
        self.mock.default("a", ok(delay=0.05))
        out, errs = self.run_threads(r, "a", 5)
        self.assertEqual((len(out), errs), (5, []))
        self.assertEqual(self.mock.max_in_flight["a"], 1)

    def test_in_flight_cap_spreads_over_pool(self):
        r = Router(self.cfg(entry_extra={"a": {"max_in_flight": 1}, "b": {"max_in_flight": 2}}))
        self.mock.default("a", ok(delay=0.05))
        self.mock.default("b", ok(delay=0.05))
        out, errs = self.run_threads(r, "P", 8)
        self.assertEqual((len(out), errs), (8, []))
        self.assertEqual(self.mock.max_in_flight["a"], 1)
        self.assertLessEqual(self.mock.max_in_flight["b"], 2)
        self.assertEqual(self.mock.max_total_in_flight, 3)

    def test_parallel_requests_cannot_overshoot_rpm(self):
        r = Router(self.cfg(("a", "b"), entry_extra={"a": {"limits": {"rpm": 3}, "max_in_flight": 10},
                                                     "b": {"max_in_flight": 10}}))
        self.mock.default("a", ok(delay=0.02))
        out, errs = self.run_threads(r, "P", 10)
        self.assertEqual(errs, [])
        self.assertLessEqual(self.mock.calls["a"], 3)

    def test_local_endpoint_defaults_to_one_in_flight(self):
        e = Router({"models": {"l": {"base_url": "http://localhost:1234/v1", "model": "m"},
                               "c": {"base_url": "https://example.com/v1", "model": "m"}}}).entries
        self.assertEqual((e["l"].max_in_flight, e["c"].max_in_flight), (1, 4))

    def test_status_table_mentions_every_entry(self):
        r = self.router(self.cfg())
        r.complete("P", MSG)
        text = r.format_status()
        self.assertIn("model-a", text)
        self.assertIn("1/", text.split("\n")[1] + text.split("\n")[2])


if __name__ == "__main__":
    unittest.main(verbosity=2)