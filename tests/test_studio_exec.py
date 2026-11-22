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
        for f in ("studio_exec.py", "studio_playtest.py", "mcp_client.py"):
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

    def run_cmd(self, *args, env_extra=None):
        env = {**os.environ, "PYTHONUTF8": "1"}
        env.pop("LM_API_TOKEN", None)
        env.update(env_extra or {})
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
    
    def setup_fake_mcp(self, out_text="BUILD_OK", is_err=False):
        lad = self.dir / "localappdata"
        rdir = lad / "Roblox"
        rdir.mkdir(parents=True)
        calls_log = self.dir / "mcp_calls.jsonl"
        server_py = self.dir / "fake_mcp.py"
        server_py.write_text(
            "import json, sys\n"
            f"log_path = {str(calls_log)!r}\n"
            f"out_text = {out_text!r}\n"
            f"is_err = {is_err!r}\n"
            "for line in sys.stdin:\n"
            "    line = line.strip()\n"
            "    if not line: continue\n"
            "    msg = json.loads(line)\n"
            "    if 'id' not in msg: continue\n"
            "    m, p = msg.get('method'), msg.get('params') or {}\n"
            "    with open(log_path, 'a', encoding='utf-8') as f:\n"
            "        f.write(json.dumps({'method': m, 'params': p}) + '\\n')\n"
            "    if m == 'initialize':\n"
            "        res = {'protocolVersion': '2024-11-05', 'capabilities': {}}\n"
            "    elif m == 'tools/call':\n"
            "        name = p.get('name')\n"
            "        if name == 'list_roblox_studios':\n"
            "            res = {'isError': False, 'content': [{'type': 'text', 'text': json.dumps({'studios': [{'id': 's1', 'name': 'TestPlace'}]})}]} \n"
            "        else:\n"
            "            res = {'isError': bool(is_err), 'content': [{'type': 'text', 'text': out_text}]}\n"
            "    else:\n"
            "        res = {}\n"
            "    sys.stdout.write(json.dumps({'jsonrpc': '2.0', 'id': msg['id'], 'result': res}) + '\\n')\n"
            "    sys.stdout.flush()\n",
            encoding="utf-8",
        )
        (rdir / "mcp.bat").write_text(f'@echo off\r\n"{sys.executable}" "{server_py}"\r\n', encoding="utf-8")
        return lad, calls_log

    def test_direct_exec_runs_script_and_handles_luau_error(self):
        lad, calls_log = self.setup_fake_mcp(out_text="BUILD_OK", is_err=False)
        r = self.run_cmd("--allow-write", "--direct", env_extra={"LOCALAPPDATA": str(lad)})
        self.assertEqual(r.returncode, 0, r.stderr + r.stdout)
        self.assertIn("BUILD_OK", r.stdout)
        calls = [json.loads(x) for x in calls_log.read_text(encoding="utf-8").splitlines()]
        exec_calls = [c["params"]["arguments"] for c in calls
                      if c["method"] == "tools/call" and c["params"]["name"] == "execute_luau"]
        self.assertEqual(len(exec_calls), 1)
        self.assertEqual(exec_calls[0]["datamodel_type"], "Edit")
        self.assertEqual(exec_calls[0]["code"], SCRIPT)

        shutil.rmtree(lad)
        lad2, _ = self.setup_fake_mcp(out_text="Script:3: attempt to index nil", is_err=True)
        r2 = self.run_cmd("--allow-write", "--direct", env_extra={"LOCALAPPDATA": str(lad2)})
        self.assertEqual(r2.returncode, 2)
        self.assertIn("attempt to index nil", r2.stdout)

if __name__ == "__main__":
    unittest.main(verbosity=2)
