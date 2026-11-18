import json
import shutil
import subprocess
import sys
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

HERE = Path(__file__).resolve().parent
PROJECT_SRC = HERE.parent


def call(tool, output=None, **args):
    return {"type": "tool_call", "tool": tool, "arguments": args, "output": output,
            "provider_info": {"type": "plugin", "plugin_id": "mcp/roblox-studio"}}


def message(text):
    return {"type": "message", "content": text}


class FakeLmStudio:
    """Answers POST /api/v1/chat with one scripted (status, body) pair per call."""

    def __init__(self):
        self.script = []
        self.requests = []
        outer = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def do_POST(self):
                body = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))) or b"{}")
                outer.requests.append({"path": self.path, "body": body, "auth": self.headers.get("Authorization")})
                status, payload = outer.script.pop(0) if outer.script else (200, {"output": []})
                data = json.dumps(payload).encode()
                self.send_response(status)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)

        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.port = self.server.server_address[1]
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    def stop(self):
        self.server.shutdown()
        self.server.server_close()


class StudioPlaytestTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.fake = FakeLmStudio()

    @classmethod
    def tearDownClass(cls):
        cls.fake.stop()

    def setUp(self):
        self.fake.script.clear()
        self.fake.requests.clear()
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        shutil.copy(PROJECT_SRC / "studio_playtest.py", self.dir / "studio_playtest.py")
        (self.dir / "spec").mkdir()
        (self.dir / "spec" / "mcp_profiles.json").write_text(json.dumps({
            "server_id": "mcp/roblox-studio", "context_length": 4096,
            "profiles": {
                "reporter": {"allow_write": False, "system_prompt": "You are a reporter.",
                             "allowed_tools": ["list_roblox_studios", "get_console_output", "start_stop_play"]},
                "build": {"allow_write": True, "allowed_tools": ["execute_luau"]}}}), encoding="utf-8")
        (self.dir / "pipeline.config.json").write_text(json.dumps({
            "models": {"local": {"base_url": f"http://127.0.0.1:{self.fake.port}/v1", "model": "bonsai-test"}}}),
            encoding="utf-8")

    def tearDown(self):
        self.tmp.cleanup()

    def run_cmd(self, *args, env_extra=None):
        import os
        env = {**os.environ, "PYTHONUTF8": "1"}
        env.pop("LM_API_TOKEN", None)
        env.update(env_extra or {})
        return subprocess.run([sys.executable, "studio_playtest.py", "t1", *args], cwd=self.dir, env=env,
                              capture_output=True, text=True, timeout=60)

    def test_prints_only_new_console_lines_from_tool_results(self):
        old = "10:00:00.100  PIPELINE_PASS: works\n10:00:01.200  PIPELINE_DONE\nsome old line"
        new_read = old + "\n12:00:05.300  PIPELINE_FAIL: works: boom  -  Server - t.server:9\n12:00:06.000  PIPELINE_DONE"
        self.fake.script.append((200, {"output": [
            call("list_roblox_studios", "studio-1"),
            call("get_console_output", old),
            call("start_stop_play", "started"),
            call("get_console_output", old + "\n12:00:05.300  PIPELINE_FAIL: works: boom  -  Server - t.server:9"),
            call("get_console_output", new_read),
            call("start_stop_play", "stopped"),
            message("DONE. Also PIPELINE_PASS: invented by the model"),
        ], "stats": {"reasoning_output_tokens": 0, "tokens_per_second": 40.0}}))
        r = self.run_cmd("--tests", "works", env_extra={"LM_API_TOKEN": "secret-token"})
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("PIPELINE_FAIL: works: boom", r.stdout)
        self.assertIn("12:00:06.000  PIPELINE_DONE", r.stdout)
        self.assertNotIn("10:00:00.100", r.stdout)       # stale line removed
        self.assertNotIn("some old line", r.stdout)
        self.assertNotIn("invented by the model", r.stdout)  # the model's own words never reach stdout
        self.assertEqual(self.fake.requests[0]["auth"], "Bearer secret-token")
        self.assertEqual(self.fake.requests[0]["path"], "/api/v1/chat")
        body = self.fake.requests[0]["body"]
        self.assertEqual(body["model"], "bonsai-test")
        self.assertEqual(body["integrations"][0]["id"], "mcp/roblox-studio")
        self.assertIn("get_console_output", body["integrations"][0]["allowed_tools"])
        self.assertTrue((self.dir / "reports").exists())

    def test_tool_result_shapes(self):
        self.fake.script.append((200, {"output": [
            call("get_console_output", {"content": [{"type": "text", "text": "old"}]}),
            call("start_stop_play", "x"),
            call("get_console_output", {"content": [{"type": "text", "text": "old\nPIPELINE_PASS: a\nPIPELINE_DONE"}]}),
            call("get_console_output", json.dumps({"logs": ["PIPELINE_PASS: b"]})),
        ]}))
        r = self.run_cmd("--tests", "a,b")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("PIPELINE_PASS: a", r.stdout)
        self.assertIn("PIPELINE_PASS: b", r.stdout)
        self.assertNotIn("old", r.stdout)

    def test_missing_baseline_prints_nothing(self):
        self.fake.script.append((200, {"output": [
            call("start_stop_play", "x"), call("get_console_output", "PIPELINE_PASS: a\nPIPELINE_DONE")]}))
        r = self.run_cmd()
        self.assertEqual(r.returncode, 0)
        self.assertEqual(r.stdout.strip(), "")
        self.assertIn("did not read the console before starting", r.stderr)

    def test_no_tool_call_prints_nothing(self):
        self.fake.script.append((200, {"output": [message('{"name": "list_roblox_studios", "arguments": {}}')]}))
        r = self.run_cmd()
        self.assertEqual(r.returncode, 0)
        self.assertEqual(r.stdout.strip(), "")
        self.assertIn("no tool ran", r.stderr)

    def test_unauthorised_is_a_failure_with_a_hint(self):
        self.fake.script.append((401, {"error": "bad token"}))
        r = self.run_cmd()
        self.assertEqual(r.returncode, 1)
        self.assertIn("HTTP 401", r.stderr)
        self.assertIn("LM_API_TOKEN", r.stderr)

    def test_write_profile_is_refused(self):
        r = self.run_cmd("--profile", "build")
        self.assertEqual(r.returncode, 1)
        self.assertIn("read-only", r.stderr)
        self.assertEqual(self.fake.requests, [])

    def test_playtest_command_works_inside_orchestrate(self):
        """orchestrate.py runs this command and turns a failing console into a retry, then a pass."""
        import os
        shutil.copy(PROJECT_SRC / "orchestrate.py", self.dir / "orchestrate.py")
        shutil.copy(PROJECT_SRC / "router.py", self.dir / "router.py")
        (self.dir / "spec" / "SPEC.md").write_text("spec", encoding="utf-8")
        (self.dir / "spec" / "CONTRACT.md").write_text("contract", encoding="utf-8")
        # a tiny cloud mock: always returns the two required files
        sys.path.insert(0, str(HERE))
        from mock_provider import MockProvider
        cloud = MockProvider()
        try:
            cfg = {
                "default_model": "a", "max_attempts": 3,
                "models": {
                    "a": {"base_url": cloud.url("a"), "model": "model-a", "api_key_env": ""},
                    "local": {"base_url": f"http://127.0.0.1:{self.fake.port}/v1", "model": "bonsai-test"}},
                "playtest": {"command": [sys.executable, "studio_playtest.py", "{task_id}", "--tests", "{tests}"],
                             "timeout": 60}}
            (self.dir / "pipeline.config.json").write_text(json.dumps(cfg), encoding="utf-8")
            task = {"id": "t1", "title": "t1", "description": "d",
                    "outputs": ["src/shared/t1.luau", "src/server/tests/t1.server.luau"],
                    "depends_on": [], "playtest": {"tests": ["works"]}}
            (self.dir / "spec" / "tasks.json").write_text(json.dumps({"tasks": [task]}), encoding="utf-8")
            first = [call("get_console_output", "old line"), call("start_stop_play", "x"),
                     call("get_console_output", "old line\nPIPELINE_FAIL: works: nope\nPIPELINE_DONE")]
            second = [call("get_console_output", "old line"), call("start_stop_play", "x"),
                      call("get_console_output", "old line\nPIPELINE_PASS: works\nPIPELINE_DONE")]
            self.fake.script.extend([(200, {"output": first}), (200, {"output": second})])
            env = {**os.environ, "PYTHONUTF8": "1"}
            from test_pipeline import path_without_checkers
            env["PATH"] = path_without_checkers(env.get("PATH", ""))  # no checkers: only the playtest is under test
            r = subprocess.run([sys.executable, "orchestrate.py"], cwd=self.dir, env=env,
                               capture_output=True, text=True, timeout=120)
            self.assertEqual(r.returncode, 0, r.stderr + r.stdout)
            state = json.loads((self.dir / "reports" / "state.json").read_text(encoding="utf-8"))
            self.assertEqual(state["t1"], "ok")
            self.assertEqual(cloud.calls["a"], 2)
            self.assertEqual(len(self.fake.requests), 2)
        finally:
            cloud.stop()


if __name__ == "__main__":
    unittest.main(verbosity=2)
