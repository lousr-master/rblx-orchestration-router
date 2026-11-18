import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
PROJECT_SRC = HERE.parent
sys.path.insert(0, str(HERE))

from test_studio_playtest import FakeLmStudio, call, message  # noqa: E402

SCRIPT = 'local a = Instance.new("Part")\na.Name = "Floor"\na.Parent = workspace\nprint("BUILD_OK")\n'


class StudioExecTests(unittest.TestCase):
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
        for f in ("studio_exec.py", "studio_playtest.py"):
            shutil.copy(PROJECT_SRC / f, self.dir / f)
        (self.dir / "spec").mkdir()
        (self.dir / "studio" / "build").mkdir(parents=True)
        (self.dir / "studio" / "build" / "w.luau").write_text(SCRIPT, encoding="utf-8")
        self.profiles = {"server_id": "mcp/roblox-studio", "context_length": 4096, "profiles": {
            "build": {"allow_write": True, "rojo_managed_paths": ["ReplicatedStorage.Shared"],
                      "system_prompt": "You build.", "allowed_tools": ["list_roblox_studios", "execute_luau"]},
            "reporter": {"allow_write": False, "allowed_tools": ["execute_luau"]}}}
        self.write_profiles()
        (self.dir / "pipeline.config.json").write_text(json.dumps({
            "models": {"local": {"base_url": f"http://127.0.0.1:{self.fake.port}/v1", "model": "bonsai-test"}}}),
            encoding="utf-8")

    def write_profiles(self):
        (self.dir / "spec" / "mcp_profiles.json").write_text(json.dumps(self.profiles), encoding="utf-8")

    def tearDown(self):
        self.tmp.cleanup()

    def run_cmd(self, *args):
        env = {**os.environ, "PYTHONUTF8": "1"}
        env.pop("LM_API_TOKEN", None)
        return subprocess.run([sys.executable, "studio_exec.py", "w", "--script", "studio/build/w.luau", *args],
                              cwd=self.dir, env=env, capture_output=True, text=True, timeout=60)

    def reply(self, code, output):
        return (200, {"output": [call("list_roblox_studios", "studio-1"),
                                 call("execute_luau", output, code=code, datamodel_type="Edit"),
                                 message("DONE")]})

    def test_exact_code_and_clean_result_is_built(self):
        self.fake.script.append(self.reply(SCRIPT, "BUILD_OK"))
        r = self.run_cmd("--allow-write")
        self.assertEqual(r.returncode, 0, r.stderr)
        body = self.fake.requests[0]["body"]
        self.assertIn("Floor", body["input"])
        self.assertIn("ReplicatedStorage.Shared", body["system_prompt"])
        self.assertEqual(body["integrations"][0]["allowed_tools"], ["list_roblox_studios", "execute_luau"])

    def test_whitespace_differences_in_the_copied_code_are_accepted(self):
        self.fake.script.append(self.reply(SCRIPT.replace("\n", "\r\n") + "\n\n", "BUILD_OK"))
        self.assertEqual(self.run_cmd("--allow-write").returncode, 0)

    def test_changed_code_is_retried_then_fails_with_exit_1(self):
        cut = SCRIPT.split("\n")[0]
        self.fake.script.extend([self.reply(cut, "BUILD_OK"), self.reply(cut, "BUILD_OK")])
        r = self.run_cmd("--allow-write")
        self.assertEqual(r.returncode, 1)
        self.assertIn("changed or shortened", r.stderr)
        self.assertEqual(len(self.fake.requests), 2)

    def test_changed_code_then_exact_code_builds(self):
        self.fake.script.extend([self.reply("local x = 1", "BUILD_OK"), self.reply(SCRIPT, "BUILD_OK")])
        self.assertEqual(self.run_cmd("--allow-write").returncode, 0)

    def test_luau_error_is_exit_2_with_the_text(self):
        self.fake.script.append(self.reply(SCRIPT, "Script:3: attempt to index nil with 'Parent'"))
        r = self.run_cmd("--allow-write")
        self.assertEqual(r.returncode, 2)
        self.assertIn("attempt to index nil", r.stdout)
        self.assertEqual(len(self.fake.requests), 1)

    def test_no_tool_call_is_exit_1(self):
        self.fake.script.extend([(200, {"output": [message("I built it")]})] * 2)
        r = self.run_cmd("--allow-write")
        self.assertEqual(r.returncode, 1)
        self.assertIn("never called execute_luau", r.stderr)

    def test_refuses_without_allow_write_and_with_todo_paths_and_read_only_profile(self):
        r = self.run_cmd()
        self.assertEqual(r.returncode, 1)
        self.assertIn("--allow-write", r.stderr)
        self.profiles["profiles"]["build"]["rojo_managed_paths"] = ["TODO: fill"]
        self.write_profiles()
        r = self.run_cmd("--allow-write")
        self.assertEqual(r.returncode, 1)
        self.assertIn("rojo_managed_paths", r.stderr)
        r = self.run_cmd("--allow-write", "--profile", "reporter")
        self.assertEqual(r.returncode, 1)
        self.assertEqual(self.fake.requests, [])

    def test_unauthorised_is_exit_1_with_hint(self):
        self.fake.script.append((401, {"error": "no"}))
        r = self.run_cmd("--allow-write")
        self.assertEqual(r.returncode, 1)
        self.assertIn("LM_API_TOKEN", r.stderr)


if __name__ == "__main__":
    unittest.main(verbosity=2)
