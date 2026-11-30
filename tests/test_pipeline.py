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

from mock_provider import MockProvider, fail, ok  # noqa: E402

CHECKER_TOOLS = ("stylua", "selene", "luau-analyze")
CHECKER_EXTS = ("", ".exe", ".cmd", ".bat")


def path_without_checkers(path_value):
    keep = []
    for p in path_value.split(os.pathsep):
        if not p:
            continue
        found = any(os.path.exists(os.path.join(p, t + e)) for t in CHECKER_TOOLS for e in CHECKER_EXTS)
        if not found:
            keep.append(p)
    return os.pathsep.join(keep)


class PipelineTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.mock = MockProvider()

    @classmethod
    def tearDownClass(cls):
        cls.mock.stop()

    def test_compact_error_summary_and_skip_log(self):
        mod = self.load_orch()
        msg = "Playtest FAILED.\nConsole output (last lines):\n12:00:01.100  PIPELINE_FAIL: works: bad dmg  -  Server - t:9"
        self.assertEqual(mod.summarize_error(msg), "PIPELINE_FAIL: works: bad dmg")

        self.write(self.cfg(), [self.task("t1"), self.task("t2", ["t1"])])
        self.mock.default("a", ok(text="no file blocks"))
        r = self.run_orch()
        self.assertEqual(r.returncode, 0, r.stderr + r.stdout)
        self.assertIn("[t2] SKIPPED (blocked by failed dep: t1) [2/2]", r.stdout)
        self.assertIn("Summary: 0/2 ok, 1 needs_review (t1), 0 failed, 1 skipped (t2)", r.stdout)

    def test_force_runs_dependents_of_a_failed_task(self):
        # --force means "run every selected task". A failed dependency is still recorded, but
        # skipping its dependents hides the very files that may be blocking the failing task.
        self.write(self.cfg(), [self.task("t1"), self.task("t2", ["t1"])])
        self.mock.default("a", ok(text="no file blocks"))
        r = self.run_orch("--force", "--parallel", "1")
        self.assertEqual(r.returncode, 0, r.stderr + r.stdout)
        self.assertNotIn("SKIPPED", r.stdout)
        self.assertIn("t2", self.state())

    def setUp(self):
        self.mock.scripts.clear()
        self.mock.defaults.clear()
        self.mock.calls.clear()
        self.mock.max_in_flight.clear()
        self.mock.max_total_in_flight = 0
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        for f in ("orchestrate.py", "router.py"):
            shutil.copy(PROJECT_SRC / f, self.dir / f)
        (self.dir / "spec").mkdir()
        (self.dir / "spec" / "SPEC.md").write_text("spec", encoding="utf-8")
        (self.dir / "spec" / "CONTRACT.md").write_text("contract", encoding="utf-8")
        shutil.copy(PROJECT_SRC / "spec" / "TEMPLATE_RULES.md", self.dir / "spec" / "TEMPLATE_RULES.md")

    def tearDown(self):
        self.tmp.cleanup()

    def write(self, cfg, tasks):
        (self.dir / "pipeline.config.json").write_text(json.dumps(cfg), encoding="utf-8")
        (self.dir / "spec" / "tasks.json").write_text(json.dumps({"tasks": tasks}), encoding="utf-8")

    def run_orch(self, *args):
        env = {**os.environ, "TEST_KEY": "k", "PYTHONUTF8": "1"}
        env.pop("GEMINI_API_KEY", None)
        env["PATH"] = path_without_checkers(env.get("PATH", ""))
        return subprocess.run([sys.executable, "orchestrate.py", *args], cwd=self.dir, env=env,
                              capture_output=True, text=True, timeout=120)

    def cfg(self, **extra):
        c = {
            "default_model": "P",
            "max_attempts": 2,
            "models": {
                "a": {"base_url": self.mock.url("a"), "model": "model-a", "api_key_env": "TEST_KEY",
                      "max_in_flight": 4},
                "b": {"base_url": self.mock.url("b"), "model": "model-b", "api_key_env": "TEST_KEY",
                      "max_in_flight": 4},
                "local": {"base_url": self.mock.url("local"), "model": "qwen", "api_key_env": ""},
                "cloudx": {"base_url": self.mock.url("x"), "model": "EDIT-ME", "api_key_env": "GEMINI_API_KEY"},
            },
            "pools": {"P": {"entries": ["a", "b"]}, "X": {"entries": ["cloudx"]}},
        }
        c.update(extra)
        return c

    @staticmethod
    def task(tid, deps=(), model=None, out=None):
        t = {"id": tid, "title": tid, "description": f"do {tid}", "outputs": [out or f"src/shared/{tid}.luau"],
             "depends_on": list(deps)}
        if model:
            t["model"] = model
        return t

    def state(self):
        return json.loads((self.dir / "reports" / "state.json").read_text(encoding="utf-8"))

    def test_full_run_with_dependencies_and_failure_propagation(self):
        self.write(self.cfg(), [
            self.task("t1"), self.task("t2"),
            self.task("t3", ["t1", "t2"], model="local"),
            self.task("f1", model="X"),
            self.task("t5", ["f1"]),
            self.task("t6", ["t5"]),
        ])
        r = self.run_orch("--parallel", "3")
        self.assertEqual(r.returncode, 0, r.stderr + r.stdout)
        st = self.state()
        self.assertEqual({k: st.get(k) for k in ("t1", "t2", "t3", "f1")},
                         {"t1": "ok", "t2": "ok", "t3": "ok", "f1": "failed"})
        self.assertNotIn("t5", st)
        self.assertNotIn("t6", st)
        for t in ("t1", "t2", "t3"):
            self.assertTrue((self.dir / "src" / "shared" / f"{t}.luau").exists())
        out = r.stdout
        self.assertLess(out.index("[t1] ok"), out.index("[t3] running"))
        self.assertLess(out.index("[t2] ok"), out.index("[t3] running"))
        report = (self.dir / "reports" / "latest.md").read_text(encoding="utf-8")
        self.assertIn("Skipped (blocked by failed deps): t5, t6", report)
        self.assertIn("placeholder", report)
        self.assertIn("served by: local (qwen)", report)
        self.assertIn("## Model usage after this run", report)
        self.assertEqual(self.mock.calls.get("x", 0), 0)

    def test_independent_tasks_run_in_parallel_and_sequential_when_asked(self):
        self.write(self.cfg(), [self.task("t1"), self.task("t2"), self.task("t3")])
        self.mock.default("a", ok(delay=0.4))
        r = self.run_orch("--parallel", "3")
        self.assertEqual(r.returncode, 0, r.stderr + r.stdout)
        self.assertGreaterEqual(self.mock.max_in_flight["a"], 2)
        self.mock.max_in_flight.clear()
        r = self.run_orch("--parallel", "1", "--force")
        self.assertEqual(r.returncode, 0, r.stderr + r.stdout)
        self.assertEqual(self.mock.max_in_flight["a"], 1)

    def test_fallback_inside_a_run_is_reported(self):
        self.write(self.cfg(), [self.task("t1")])
        self.mock.script("a", fail(429, retry_after=300))
        r = self.run_orch()
        self.assertEqual(r.returncode, 0, r.stderr + r.stdout)
        report = (self.dir / "reports" / "latest.md").read_text(encoding="utf-8")
        self.assertIn("served by: b (model-b)", report)
        self.assertIn("router: a failed", report)
        status = self.run_orch("--router-status").stdout
        self.assertIn("cooling down", status)

    def test_old_style_config_without_pools_still_works(self):
        cfg = self.cfg()
        del cfg["pools"]
        cfg["default_model"] = "local"
        self.write(cfg, [self.task("t1"), self.task("t2", ["t1"], model="b")])
        r = self.run_orch()
        self.assertEqual(r.returncode, 0, r.stderr + r.stdout)
        self.assertEqual(self.state(), {"t1": "ok", "t2": "ok"})

    def test_escalate_on_check_failure_uses_next_entry(self):
        cfg = self.cfg()
        cfg["pools"]["P"]["escalate_on_check_fail"] = True
        self.write(cfg, [self.task("t1")])
        self.mock.script("a", ok(text="no file blocks here"))
        r = self.run_orch()
        self.assertEqual(r.returncode, 0, r.stderr + r.stdout)
        report = (self.dir / "reports" / "latest.md").read_text(encoding="utf-8")
        self.assertIn("a (model-a) on attempt 1", report)
        self.assertIn("b (model-b) on attempt 2", report)
        self.assertEqual(self.state()["t1"], "ok")

    def test_same_entry_retry_without_escalation(self):
        self.write(self.cfg(), [self.task("t1")])
        self.mock.script("a", ok(text="no file blocks here"))
        r = self.run_orch()
        self.assertEqual(r.returncode, 0, r.stderr + r.stdout)
        report = (self.dir / "reports" / "latest.md").read_text(encoding="utf-8")
        self.assertIn("a (model-a) on attempt 2", report)
        self.assertNotIn("model-b", report.split("## Model usage")[0])

    def test_report_folder_collision_gets_a_suffix(self):
        import datetime as dt
        import importlib.util
        sys.path.insert(0, str(self.dir))
        try:
            spec = importlib.util.spec_from_file_location("orch_under_test", self.dir / "orchestrate.py")
            mod = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(mod)
        finally:
            sys.path.remove(str(self.dir))

        class FixedDT:
            @staticmethod
            def now():
                return dt.datetime(2026, 1, 2, 3, 4, 5)

        mod.datetime = FixedDT
        mod.REPORTS_DIR = self.dir / "reports"
        names = [mod.make_run_dir().name for _ in range(3)]
        self.assertEqual(names, ["20260102-030405", "20260102-030405-2", "20260102-030405-3"])

    def load_orch(self):
        import importlib.util
        sys.path.insert(0, str(self.dir))
        try:
            spec = importlib.util.spec_from_file_location("orch_parse_test", self.dir / "orchestrate.py")
            mod = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(mod)
        finally:
            sys.path.remove(str(self.dir))
        return mod

    def test_reply_format_variants_are_parsed(self):
        mod = self.load_orch()
        allowed = ["src/shared/t1.luau"]
        tail = "\n=== END FILE ===\n=== SUMMARY ===\nok\n=== END SUMMARY ==="
        body = "--!strict\nreturn {}"
        normal = "=== FILE: src/shared/t1.luau ===\n" + body + tail
        variants = {
            "header without closing ===": "=== FILE: src/shared/t1.luau\n" + body + tail,
            "normal": normal,
            "CRLF line endings": normal.replace("\n", "\r\n"),
            "fence inside the block": "=== FILE: src/shared/t1.luau ===\n```luau\n" + body + "\n```" + tail,
            "whole reply in a fence": "```\n" + normal + "\n```",
            "backticked path": "=== FILE: `src/shared/t1.luau` ===\n" + body + tail,
        }
        for name, text in variants.items():
            with self.subTest(name):
                files, summary, problems, _missing = mod.parse_response(text, allowed)
                self.assertEqual(problems, [])
                self.assertEqual(list(files), allowed)
                self.assertTrue(files[allowed[0]].startswith("--!strict"))
                self.assertEqual(summary, "ok")
        files, _, problems, _missing = mod.parse_response("no file blocks here", allowed)
        self.assertEqual(files, {})
        self.assertTrue(problems)
        files, _, problems, _missing = mod.parse_response("=== FILE: src/other.luau ===\nx\n=== END FILE ===",
                                                          allowed)
        self.assertEqual(files, {})
        self.assertEqual(len(problems), 2)

    def test_reply_with_unclosed_file_header_passes_first_try(self):
        self.write(self.cfg(), [self.task("t1")])
        reply = (
            "=== FILE: src/shared/t1.luau\n--!strict\n--[[\n"
            "FILE: src/shared/t1.luau\nOWNER TASK: t1\nKIND: core\nPURPOSE: Test.\n"
            "USES: none\nVALUES USED: none\nHOW TO CHANGE: Edit.\nHOW TO ADD: none\n]]\nreturn {}\n"
            "=== END FILE ===\n=== SUMMARY ===\nbuilt\n=== END SUMMARY ==="
        )
        self.mock.script("a", ok(text=reply))
        r = self.run_orch()
        self.assertEqual(r.returncode, 0, r.stderr + r.stdout)
        self.assertEqual(self.state()["t1"], "ok")
        report = (self.dir / "reports" / "latest.md").read_text(encoding="utf-8")
        self.assertIn("a (model-a) on attempt 1", report)
        self.assertNotIn("attempt 2", report)

    def test_exhausted_rounds_end_as_needs_review_and_skip_dependents(self):
        self.write(self.cfg(), [self.task("t1"), self.task("t2", ["t1"]), self.task("t3")])
        self.mock.default("a", ok(text="no file blocks here"))
        r = self.run_orch()
        self.assertEqual(r.returncode, 0, r.stderr + r.stdout)
        st = self.state()
        self.assertEqual(st["t1"], "needs_review")
        self.assertNotIn("t2", st)
        report = (self.dir / "reports" / "latest.md").read_text(encoding="utf-8")
        self.assertIn("NEEDS_REVIEW", report)
        self.assertIn("Needs your review", report)
        self.assertIn("Skipped (blocked by failed deps): t2", report)
        self.assertEqual(self.mock.calls["a"], 2 * 2)

    def playtest_task(self, tid="t1", tests=("works",)):
        t = self.task(tid)
        t["outputs"] = [f"src/shared/{tid}.luau", f"src/server/tests/{tid}.server.luau"]
        t["playtest"] = {"tests": list(tests)}
        return t

    def write_fake_playtest(self, outputs):
        (self.dir / "fake_playtest.py").write_text(
            "import json, pathlib, sys\n"
            f"outs = {outputs!r}\n"
            "p = pathlib.Path('playtest_count.txt')\n"
            "n = int(p.read_text()) if p.exists() else 0\n"
            "p.write_text(str(n + 1))\n"
            "sys.stdout.write(outs[min(n, len(outs) - 1)])\n", encoding="utf-8")

    def playtest_cfg(self):
        return self.cfg(playtest={"command": [sys.executable, "fake_playtest.py"], "timeout": 60})

    def test_playtest_failure_goes_back_to_the_model_and_a_fix_passes(self):
        self.write(self.playtest_cfg(), [self.playtest_task()])
        self.write_fake_playtest([
            "12:00:01.100  PIPELINE_FAIL: works: score was 0  -  Server - t1.server:20\nPIPELINE_DONE\n",
            "12:00:09.500  PIPELINE_PASS: works  -  Server - t1.server:18\nPIPELINE_DONE\n"])
        r = self.run_orch()
        self.assertEqual(r.returncode, 0, r.stderr + r.stdout)
        self.assertEqual(self.state()["t1"], "ok")
        self.assertEqual(self.mock.calls["a"], 2)
        report = (self.dir / "reports" / "latest.md").read_text(encoding="utf-8")
        self.assertIn("playtest: pass", report)
        self.assertIn("attempts: 2", report)

    def test_another_tasks_log_error_does_not_skip_its_dependents(self):
        # Real case: catalog-enemies' playtest logged a yield in variants-weapon's file, so the
        # owner was marked failed before it ever ran and its dependents were skipped for the rest
        # of a forced run. A selected owner is judged by its own run, not by someone else's log.
        tasks = [self.playtest_task("m", tests=("m-ok",)),
                 self.playtest_task("o", tests=("o-ok",)),
                 self.playtest_task("d", tests=("d-ok",))]
        tasks[2]["depends_on"] = ["o"]
        (self.dir / "fake_playtest.py").write_text(
            "import os, sys\n"
            "tid = os.environ['PIPELINE_TASK_ID']\n"
            "pass_names = {'m': 'm-ok', 'o': 'o-ok', 'd': 'd-ok'}\n"
            "if tid == 'm':\n"
            "    sys.stdout.write(\"12:00:00.100  Infinite yield possible on 'ReplicatedStorage.Shared:WaitForChild(\\\"o\\\")'\\n\")\n"
            "    sys.stdout.write(\"12:00:00.101  Stack Begin\\n\")\n"
            "    sys.stdout.write(\"12:00:00.102  Script 'ReplicatedStorage.Shared.o', Line 14\\n\")\n"
            "    sys.stdout.write(\"12:00:00.103  Stack End\\n\")\n"
            "sys.stdout.write('12:00:09.900  PIPELINE_PASS: ' + pass_names[tid] + '\\n')\n"
            "sys.stdout.write('12:00:09.999  PIPELINE_DONE\\n')\n",
            encoding="utf-8")
        self.write(self.playtest_cfg(), tasks)
        r = self.run_orch("--force", "--parallel", "1")
        self.assertEqual(r.returncode, 0, r.stderr + r.stdout)
        st = self.state()
        self.assertEqual({k: st.get(k) for k in ("m", "o", "d")},
                         {"m": "ok", "o": "ok", "d": "ok"})
        self.assertNotIn("SKIPPED", r.stdout)

    def test_playtest_that_keeps_failing_stops_after_the_round_limit(self):
        self.write(self.playtest_cfg(), [self.playtest_task(), self.task("t2", ["t1"])])
        self.write_fake_playtest(["PIPELINE_FAIL: works: still wrong\nPIPELINE_DONE\n"])
        r = self.run_orch()
        self.assertEqual(r.returncode, 0, r.stderr + r.stdout)
        self.assertEqual(self.state()["t1"], "needs_review")
        self.assertNotIn("t2", self.state())
        self.assertEqual(self.mock.calls["a"], 2)
        report = (self.dir / "reports" / "latest.md").read_text(encoding="utf-8")
        self.assertIn("playtest: fail", report)
        self.assertIn("still wrong", report)

    def test_empty_playtest_output_stops_at_once_without_asking_the_model_again(self):
        self.write(self.playtest_cfg(), [self.playtest_task()])
        self.write_fake_playtest([""])
        r = self.run_orch()
        self.assertEqual(r.returncode, 0, r.stderr + r.stdout)
        self.assertEqual(self.state()["t1"], "needs_review")
        self.assertEqual(self.mock.calls["a"], 1)
        report = (self.dir / "reports" / "latest.md").read_text(encoding="utf-8")
        self.assertIn("no usable result", report)

    def test_playtest_command_that_crashes_stops_at_once(self):
        self.write(self.playtest_cfg(), [self.playtest_task()])
        (self.dir / "fake_playtest.py").write_text("import sys\nsys.exit(3)\n", encoding="utf-8")
        r = self.run_orch()
        self.assertEqual(r.returncode, 0, r.stderr + r.stdout)
        self.assertEqual(self.state()["t1"], "needs_review")
        self.assertEqual(self.mock.calls["a"], 1)
        report = (self.dir / "reports" / "latest.md").read_text(encoding="utf-8")
        self.assertIn("exited with code 3", report)

    def test_task_with_playtest_but_no_command_is_ok_and_says_so(self):
        self.write(self.cfg(), [self.playtest_task()])
        r = self.run_orch()
        self.assertEqual(r.returncode, 0, r.stderr + r.stdout)
        self.assertEqual(self.state()["t1"], "ok")
        report = (self.dir / "reports" / "latest.md").read_text(encoding="utf-8")
        self.assertIn("playtest NOT run", report)
        self.assertIn("playtest: not run", report)

    def test_playtest_verdicts(self):
        mod = self.load_orch()
        v = mod.playtest_verdict
        self.assertEqual(v("PIPELINE_PASS: a\nPIPELINE_PASS: b\nPIPELINE_DONE", ["a", "b"])[0], "pass")
        studio = ("12:00:01.100  PIPELINE_PASS: a  -  Server - t.server:3\n"
                  "12:00:01.200  PIPELINE_DONE  -  Server - t.server:9\n")
        self.assertEqual(v(studio, ["a"])[0], "pass")
        status, detail = v("PIPELINE_FAIL: a: bad value  -  Server - t.server:5\nPIPELINE_DONE", ["a"])
        self.assertEqual(status, "fail")
        self.assertIn("FAIL a: bad value", detail)
        self.assertNotIn("t.server:5", detail.split("Console output")[0])
        status, detail = v("PIPELINE_PASS: a\nPIPELINE_DONE", ["a", "b"])
        self.assertEqual(status, "fail")
        self.assertIn("for: b", detail)
        status, detail = v("PIPELINE_PASS: a\nServer error: attempt to index nil", ["a"])
        self.assertEqual(status, "fail")
        self.assertIn("PIPELINE_DONE was never printed", detail)
        self.assertIn("attempt to index nil", detail)
        status, detail = v("Script error: attempt to call a nil value", ["a"])
        self.assertEqual(status, "fail")
        self.assertEqual(v("", ["a"])[0], "no_result")
        self.assertEqual(v("   \n", ["a"])[0], "no_result")
        self.assertEqual(v("PIPELINE_DONE", ["a"])[0], "fail")
        self.assertEqual(v("PIPELINE_PASS: a\nPIPELINE_FAIL: a: oops\nPIPELINE_DONE", ["a"])[0], "fail")
        self.assertEqual(v("PIPELINE_PASS: a\nPIPELINE_FAIL: other-task: oops\nPIPELINE_DONE", ["a"])[0], "pass")

    def exec_task(self, tid="t1"):
        t = self.task(tid)
        t["outputs"] = [f"studio/build/{tid}.luau"]
        t["studio_exec"] = {"script": f"studio/build/{tid}.luau"}
        return t

    def write_fake_exec(self, codes):
        (self.dir / "fake_exec.py").write_text(
            "import pathlib, sys\n"
            f"codes = {codes!r}\n"
            "p = pathlib.Path('exec_count.txt')\n"
            "n = int(p.read_text()) if p.exists() else 0\n"
            "p.write_text(str(n + 1))\n"
            "c = codes[min(n, len(codes) - 1)]\n"
            "print('Workspace.Arena: attempt to index nil' if c == 2 else 'BUILD_OK')\n"
            "sys.exit(c)\n", encoding="utf-8")

    def exec_cfg(self):
        return self.cfg(studio_exec={"command": [sys.executable, "fake_exec.py", "{task_id}", "{script}"], "timeout": 60})

    def test_build_script_error_goes_back_to_the_model_and_a_fix_builds(self):
        self.write(self.exec_cfg(), [self.exec_task()])
        self.write_fake_exec([2, 0])
        r = self.run_orch()
        self.assertEqual(r.returncode, 0, r.stderr + r.stdout)
        self.assertEqual(self.state()["t1"], "ok")
        self.assertEqual(self.mock.calls["a"], 2)
        self.assertTrue((self.dir / "studio" / "build" / "t1.luau").exists())
        self.assertIn("studio build: built", (self.dir / "reports" / "latest.md").read_text(encoding="utf-8"))

    def test_build_command_infrastructure_failure_stops_at_once(self):
        self.write(self.exec_cfg(), [self.exec_task(), self.task("t2", ["t1"])])
        self.write_fake_exec([1])
        r = self.run_orch()
        self.assertEqual(r.returncode, 0, r.stderr + r.stdout)
        self.assertEqual(self.state()["t1"], "needs_review")
        self.assertNotIn("t2", self.state())
        self.assertEqual(self.mock.calls["a"], 1)

    def test_build_script_touching_scripts_is_refused_without_running_studio(self):
        self.write(self.exec_cfg(), [self.exec_task()])
        self.write_fake_exec([0])
        hdr = (
            "--!strict\n--[[\nFILE: studio/build/t1.luau\nOWNER TASK: t1\nKIND: build\nPURPOSE: Build.\n"
            "USES: none\nVALUES USED: none\nHOW TO CHANGE: Edit.\nHOW TO ADD: none\n]]\n"
        )
        bad = f"=== FILE: studio/build/t1.luau ===\n{hdr}local FORCE_REBUILD = false\nlocal s = Instance.new(\"Script\")\ns.Source = 'x'\n=== END FILE ===\n"
        good = f"=== FILE: studio/build/t1.luau ===\n{hdr}local FORCE_REBUILD = false\nprint('BUILD_OK')\n=== END FILE ===\n"
        self.mock.scripts["a"] = [ok(text=bad), ok(text=good)]
        r = self.run_orch()
        self.assertEqual(r.returncode, 0, r.stderr + r.stdout)
        self.assertEqual(self.state()["t1"], "ok")
        self.assertEqual((self.dir / "exec_count.txt").read_text(), "1")

    def test_exec_task_without_command_needs_review(self):
        self.write(self.cfg(), [self.exec_task()])
        r = self.run_orch()
        self.assertEqual(self.state()["t1"], "needs_review")

    def test_studio_steps_never_overlap_between_parallel_tasks(self):
        tasks = [self.playtest_task("t1"), self.playtest_task("t2"), self.playtest_task("t3")]
        self.write(self.cfg(playtest={"command": [sys.executable, "slow_playtest.py"], "timeout": 60}), tasks)
        (self.dir / "slow_playtest.py").write_text(
            "import pathlib, time, sys\n"
            "lock = pathlib.Path('busy.flag')\n"
            "if lock.exists():\n"
            "    print('OVERLAP'); sys.exit(0)\n"
            "lock.write_text('1'); time.sleep(0.5); lock.unlink()\n"
            "print('PIPELINE_PASS: works\\nPIPELINE_DONE')\n", encoding="utf-8")
        r = self.run_orch("--parallel", "3")
        self.assertEqual(r.returncode, 0, r.stderr + r.stdout)
        self.assertEqual(self.state(), {"t1": "ok", "t2": "ok", "t3": "ok"})

    def test_dry_run_list_and_conflict_detection(self):
        self.write(self.cfg(), [self.task("t1"), self.task("t2", ["t1"]), self.task("t3", model="X")])
        out = self.run_orch("--dry-run").stdout
        self.assertIn("t1: wave 1, pool=P entries=['a', 'b'] usable=['a', 'b']", out)
        self.assertIn("t2: wave 2", out)
        self.assertIn("placeholder", out)
        self.assertIn("target=P", self.run_orch("--list").stdout)
        self.write(self.cfg(), [self.task("t1", out="src/shared/same.luau"), self.task("t2", out="src/shared/same.luau")])
        r = self.run_orch("--dry-run")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("both write", r.stderr)

    def test_unknown_target_is_a_clear_error(self):
        self.write(self.cfg(), [self.task("t1", model="nope")])
        r = self.run_orch("--dry-run")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("Unknown model or pool 'nope'", r.stderr)

    def test_supervisor_fixes_exhausted_worker_task(self):
        cfg = self.cfg()
        cfg["models"]["sup"] = {"base_url": self.mock.url("sup"), "model": "model-sup", "api_key_env": "TEST_KEY"}
        cfg["pools"]["supervisor"] = {"entries": ["sup"], "max_attempts": 1}
        self.write(cfg, [self.task("t1"), self.task("t2", ["t1"])])
        self.mock.script("a", ok(text="no file blocks here"), ok(text="no file blocks here"))
        r = self.run_orch()
        self.assertEqual(r.returncode, 0, r.stderr + r.stdout)
        st = self.state()
        self.assertEqual(st["t1"], "ok")
        self.assertEqual(st["t2"], "ok")
        self.assertEqual(self.mock.calls["a"], 3)
        self.assertEqual(self.mock.calls["sup"], 1)
        report = (self.dir / "reports" / "latest.md").read_text(encoding="utf-8")
        self.assertIn("supervisor: sup (model-sup)", report)

    def test_supervisor_not_called_on_infra_failure(self):
        cfg = self.playtest_cfg()
        cfg["models"]["sup"] = {"base_url": self.mock.url("sup"), "model": "model-sup", "api_key_env": "TEST_KEY"}
        cfg["pools"]["supervisor"] = {"entries": ["sup"], "max_attempts": 1}
        self.write(cfg, [self.playtest_task()])
        self.write_fake_playtest([""])
        r = self.run_orch()
        self.assertEqual(r.returncode, 0, r.stderr + r.stdout)
        self.assertEqual(self.state()["t1"], "needs_review")
        self.assertEqual(self.mock.calls.get("sup", 0), 0)

    def test_supervisor_still_failing_marks_needs_review(self):
        cfg = self.cfg()
        cfg["models"]["sup"] = {"base_url": self.mock.url("sup"), "model": "model-sup", "api_key_env": "TEST_KEY"}
        cfg["pools"]["supervisor"] = {"entries": ["sup"], "max_attempts": 1}
        self.write(cfg, [self.task("t1")])
        self.mock.default("a", ok(text="bad"))
        self.mock.default("sup", ok(text="still bad"))
        r = self.run_orch()
        self.assertEqual(r.returncode, 0, r.stderr + r.stdout)
        self.assertEqual(self.state()["t1"], "needs_review")
        self.assertEqual(self.mock.calls["sup"], 1)

    ONE_FILE_REPLY = (
        "=== FILE: src/shared/t1.luau ===\n--!strict\n--[[\n"
        "FILE: src/shared/t1.luau\nOWNER TASK: t1\nKIND: core\nPURPOSE: Fixed half.\n"
        "USES: none\nVALUES USED: none\nHOW TO CHANGE: Edit.\nHOW TO ADD: none\n]]\n"
        "return { fixed = true }\n=== END FILE ===\n"
        "=== SUMMARY ===\nfixed the code file only\n=== END SUMMARY ==="
    )

    def test_partial_reply_is_accepted_when_the_playtest_proves_the_rest(self):
        self.write(self.playtest_cfg(), [self.playtest_task()])
        self.write_fake_playtest([
            "12:00:01.100  PIPELINE_FAIL: works: score was 0  -  Server - t1.server:20\nPIPELINE_DONE\n",
            "12:00:09.500  PIPELINE_PASS: works  -  Server - t1.server:18\nPIPELINE_DONE\n"])
        self.mock.script("a", ok(), ok(text=self.ONE_FILE_REPLY))
        r = self.run_orch()
        self.assertEqual(r.returncode, 0, r.stderr + r.stdout)
        self.assertEqual(self.state()["t1"], "ok")
        self.assertEqual(self.mock.calls["a"], 2)
        self.assertEqual(self.mock.calls.get("sup", 0), 0)
        self.assertIn("fixed = true", (self.dir / "src" / "shared" / "t1.luau").read_text(encoding="utf-8"))
        self.assertIn("return {}",
                      (self.dir / "src" / "server" / "tests" / "t1.server.luau").read_text(encoding="utf-8"))

    def test_a_reply_that_never_wrote_a_file_still_fails(self):
        self.write(self.playtest_cfg(), [self.playtest_task()])
        self.write_fake_playtest(["PIPELINE_PASS: works\nPIPELINE_DONE\n"])
        self.mock.default("a", ok(text=self.ONE_FILE_REPLY))
        r = self.run_orch()
        self.assertEqual(r.returncode, 0, r.stderr + r.stdout)
        self.assertEqual(self.state()["t1"], "needs_review")
        self.assertFalse((self.dir / "src" / "server" / "tests" / "t1.server.luau").exists())
        self.assertEqual(self.mock.calls.get("sup", 0), 0)

    def test_review_writes_review_md(self):
        cfg = self.cfg()
        cfg["models"]["sup"] = {"base_url": self.mock.url("sup"), "model": "model-sup", "api_key_env": "TEST_KEY"}
        cfg["pools"]["supervisor"] = {"entries": ["sup"], "max_attempts": 1}
        self.write(cfg, [self.task("t1")])
        (self.dir / "src" / "shared").mkdir(parents=True)
        (self.dir / "src" / "shared" / "Config.luau").write_text("--!strict\nreturn {}\n", encoding="utf-8")
        self.mock.default("sup", ok(text="Critical: none\nMinor: Config is empty"))
        r = self.run_orch("--review")
        self.assertEqual(r.returncode, 0, r.stderr + r.stdout)
        rev = (self.dir / "reports" / "review.md").read_text(encoding="utf-8")
        self.assertIn("served by: sup (model-sup)", rev)
        self.assertIn("Config is empty", rev)
        self.assertEqual(self.mock.calls.get("a", 0), 0)

    def test_model_stats_and_fix_review(self):
        cfg = self.cfg()
        cfg["models"]["sup"] = {"base_url": self.mock.url("sup"), "model": "model-sup", "api_key_env": "TEST_KEY"}
        cfg["pools"]["supervisor"] = {"entries": ["sup"], "max_attempts": 1}
        self.write(cfg, [self.task("t1")])
        (self.dir / "src" / "shared").mkdir(parents=True)
        (self.dir / "src" / "shared" / "t1.luau").write_text("--!strict\nreturn { old = true }\n", encoding="utf-8")
        (self.dir / "reports").mkdir(exist_ok=True)
        (self.dir / "reports" / "review.md").write_text("Critical: fix src/shared/t1.luau", encoding="utf-8")
        self.mock.default("sup", ok(text=(
            "=== FILE: src/shared/t1.luau ===\n--!strict\n--[[\n"
            "FILE: src/shared/t1.luau\nOWNER TASK: t1\nKIND: core\nPURPOSE: Fixed.\n"
            "USES: none\nVALUES USED: none\nHOW TO CHANGE: Edit.\nHOW TO ADD: none\n]]\n"
            "return { fixed = true }\n=== END FILE ===\n"
            "=== SUMMARY ===\nfixed t1\n=== END SUMMARY ==="
        )))
        r = self.run_orch("--fix-review")
        self.assertEqual(r.returncode, 0, r.stderr + r.stdout)
        self.assertIn("fixed = true", (self.dir / "src" / "shared" / "t1.luau").read_text(encoding="utf-8"))
        self.assertIn("status: OK", (self.dir / "reports" / "fix_review.md").read_text(encoding="utf-8"))
        st_out = self.run_orch("--model-stats").stdout
        self.assertIn("sup", st_out)
        self.assertIn("model-sup", st_out)


if __name__ == "__main__":
    unittest.main(verbosity=2)