"""Tests for phase support and paused/exhausted-pool behaviour in orchestrate.py."""
import importlib.util
import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import time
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
        found = any(
            os.path.exists(os.path.join(p, t + e)) for t in CHECKER_TOOLS for e in CHECKER_EXTS
        )
        if not found:
            keep.append(p)
    return os.pathsep.join(keep)


class PhaseTestBase(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.mock = MockProvider()

    @classmethod
    def tearDownClass(cls):
        cls.mock.stop()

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
        shutil.copy(
            PROJECT_SRC / "spec" / "TEMPLATE_RULES.md",
            self.dir / "spec" / "TEMPLATE_RULES.md",
        )

    def tearDown(self):
        self.tmp.cleanup()

    def run_orch(self, *args):
        env = {**os.environ, "TEST_KEY": "k", "PYTHONUTF8": "1"}
        env.pop("GEMINI_API_KEY", None)
        env["PATH"] = path_without_checkers(env.get("PATH", ""))
        return subprocess.run(
            [sys.executable, "orchestrate.py", *args],
            cwd=self.dir,
            env=env,
            capture_output=True,
            text=True,
            timeout=120,
        )

    def cfg(self, **extra):
        c = {
            "default_model": "P",
            "max_attempts": 2,
            "context_warn_chars": 60000,
            "phases": {"max_wait_minutes": 0.01},  # ~0.6 s to keep tests fast
            "models": {
                "a": {
                    "base_url": self.mock.url("a"),
                    "model": "model-a",
                    "api_key_env": "TEST_KEY",
                    "max_in_flight": 4,
                },
                "b": {
                    "base_url": self.mock.url("b"),
                    "model": "model-b",
                    "api_key_env": "TEST_KEY",
                    "max_in_flight": 4,
                },
            },
            "pools": {"P": {"entries": ["a", "b"]}},
        }
        c.update(extra)
        return c

    @staticmethod
    def task(tid, deps=(), model=None, out=None, phase=None):
        t = {
            "id": tid,
            "title": tid,
            "description": f"do {tid}",
            "outputs": [out or f"src/shared/{tid}.luau"],
            "depends_on": list(deps),
        }
        if model:
            t["model"] = model
        if phase is not None:
            t["phase"] = phase
        return t

    def phases(self, *args):
        """args: (id, name) tuples."""
        return [{"id": i, "name": n, "result": "", "contract": "", "manual_checks": []} for i, n in args]

    def write(self, cfg, tasks, phases=None):
        data = {"tasks": tasks}
        if phases is not None:
            data["phases"] = phases
        (self.dir / "pipeline.config.json").write_text(json.dumps(cfg), encoding="utf-8")
        (self.dir / "spec" / "tasks.json").write_text(json.dumps(data), encoding="utf-8")

    def state(self):
        return json.loads(
            (self.dir / "reports" / "state.json").read_text(encoding="utf-8")
        )

    def load_orch(self):
        sys.path.insert(0, str(self.dir))
        try:
            spec = importlib.util.spec_from_file_location(
                "orch_phase_test", self.dir / "orchestrate.py"
            )
            mod = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(mod)
        finally:
            sys.path.remove(str(self.dir))
        return mod


# ---------------------------------------------------------------------------
# Phase order
# ---------------------------------------------------------------------------

class PhaseOrderTests(PhaseTestBase):
    def test_phases_run_in_order_and_phase2_waits_for_phase1(self):
        """Phase 2 must not start before all Phase 1 tasks finish."""
        self.write(
            self.cfg(),
            [self.task("t1", phase=1), self.task("t2", phase=2)],
            phases=self.phases((1, "Foundation"), (2, "Content")),
        )
        r = self.run_orch()
        self.assertEqual(r.returncode, 0, r.stderr + r.stdout)
        st = self.state()
        self.assertEqual(st.get("t1"), "ok")
        self.assertEqual(st.get("t2"), "ok")
        out = r.stdout
        self.assertIn("phase 1:", out)
        self.assertIn("phase 2:", out)
        self.assertLess(out.index("phase 1:"), out.index("phase 2:"))
        self.assertLess(out.index("[t1] ok"), out.index("[t2] running"))

    def test_phase_flag_runs_only_requested_phase(self):
        self.write(
            self.cfg(),
            [self.task("t1", phase=1), self.task("t2", phase=2)],
            phases=self.phases((1, "Foundation"), (2, "Content")),
        )
        r = self.run_orch("--phase", "1")
        self.assertEqual(r.returncode, 0, r.stderr + r.stdout)
        st = self.state()
        self.assertEqual(st.get("t1"), "ok")
        self.assertNotIn("t2", st)
        self.assertIn("phase 1:", r.stdout)
        self.assertNotIn("phase 2:", r.stdout)

    def test_through_flag_stops_at_requested_phase(self):
        self.write(
            self.cfg(),
            [self.task("t1", phase=1), self.task("t2", phase=2), self.task("t3", phase=3)],
            phases=self.phases((1, "P1"), (2, "P2"), (3, "P3")),
        )
        r = self.run_orch("--through", "2")
        self.assertEqual(r.returncode, 0, r.stderr + r.stdout)
        st = self.state()
        self.assertEqual(st.get("t1"), "ok")
        self.assertEqual(st.get("t2"), "ok")
        self.assertNotIn("t3", st)

    def test_from_phase_flag_skips_earlier_phases(self):
        self.write(
            self.cfg(),
            [self.task("t1", phase=1), self.task("t2", phase=2)],
            phases=self.phases((1, "P1"), (2, "P2")),
        )
        # Pre-mark t1 ok so the from-phase 2 run can skip it
        (self.dir / "reports").mkdir(exist_ok=True)
        (self.dir / "reports" / "state.json").write_text(
            json.dumps({"t1": "ok"}), encoding="utf-8"
        )
        r = self.run_orch("--from-phase", "2")
        self.assertEqual(r.returncode, 0, r.stderr + r.stdout)
        st = self.state()
        self.assertNotIn("t2_runner_started_before_t1", st)  # sanity
        self.assertEqual(st.get("t2"), "ok")
        self.assertNotIn("phase 1:", r.stdout)
        self.assertIn("phase 2:", r.stdout)

    def test_no_phases_key_works_as_implicit_phase1(self):
        """tasks.json with no 'phases' key still runs fine."""
        self.write(self.cfg(), [self.task("t1"), self.task("t2", ["t1"])])
        r = self.run_orch()
        self.assertEqual(r.returncode, 0, r.stderr + r.stdout)
        st = self.state()
        self.assertEqual(st.get("t1"), "ok")
        self.assertEqual(st.get("t2"), "ok")
        self.assertIn("phase 1:", r.stdout)


# ---------------------------------------------------------------------------
# Resume / skip-ok
# ---------------------------------------------------------------------------

class ResumeTests(PhaseTestBase):
    def test_second_run_skips_ok_tasks(self):
        self.write(
            self.cfg(),
            [self.task("t1", phase=1), self.task("t2", phase=1)],
            phases=self.phases((1, "P1")),
        )
        # First run
        r = self.run_orch()
        self.assertEqual(r.returncode, 0, r.stderr + r.stdout)
        self.assertEqual(self.state(), {"t1": "ok", "t2": "ok"})
        first_calls = dict(self.mock.calls)
        # Second run without --force
        r2 = self.run_orch()
        self.assertEqual(r2.returncode, 0, r2.stderr + r2.stdout)
        # No additional model calls should have been made
        for key, cnt in first_calls.items():
            self.assertEqual(self.mock.calls.get(key, 0), cnt,
                             f"model '{key}' was called again on second run")

    def test_force_reruns_ok_tasks(self):
        self.write(self.cfg(), [self.task("t1")], phases=self.phases((1, "P1")))
        self.run_orch()
        calls_after_first = dict(self.mock.calls)
        self.run_orch("--force")
        for key in calls_after_first:
            self.assertGreater(self.mock.calls.get(key, 0), calls_after_first[key])


# ---------------------------------------------------------------------------
# Skip rule across phases
# ---------------------------------------------------------------------------

class SkipRuleTests(PhaseTestBase):
    def test_failing_phase1_task_skips_dependents_but_not_independent_phase2_tasks(self):
        """
        Phase 1: t1 (fails), t2 (independent, ok).
        Phase 2: t3 depends on t1 (should be skipped), t4 independent (should run).
        """
        cfg = self.cfg()
        # Make t1 fail: 'a' returns bad text twice (all attempts)
        self.mock.script(
            "a",
            ok(text="no file blocks"),
            ok(text="no file blocks"),
        )
        self.write(
            cfg,
            [
                self.task("t1", phase=1),
                self.task("t2", phase=1),
                self.task("t3", deps=["t1"], phase=2),
                self.task("t4", phase=2),
            ],
            phases=self.phases((1, "P1"), (2, "P2")),
        )
        r = self.run_orch("--parallel", "1")
        self.assertEqual(r.returncode, 0, r.stderr + r.stdout)
        st = self.state()
        self.assertIn(st.get("t1"), ("failed", "needs_review"))
        self.assertEqual(st.get("t2"), "ok")
        self.assertIn("t3", r.stdout)  # appeared (skipped)
        self.assertIn("SKIPPED", r.stdout)
        self.assertEqual(st.get("t4"), "ok")
        # Report should name the failed task
        report = (self.dir / "reports" / "latest.md").read_text(encoding="utf-8")
        self.assertIn("t1", report)


# ---------------------------------------------------------------------------
# Contract slice assembly
# ---------------------------------------------------------------------------

class ContractSliceTests(PhaseTestBase):
    def test_dry_run_prints_phase_headers_and_checks_slices(self):
        (self.dir / "spec" / "contract").mkdir(parents=True)
        (self.dir / "spec" / "contract" / "base.md").write_text(
            "# CONTRACT\n## Modules\n| Module | Path |\n|---|---|\n", encoding="utf-8"
        )
        (self.dir / "spec" / "contract" / "phase1.md").write_text(
            "# Phase 1 slice\n", encoding="utf-8"
        )
        self.write(
            self.cfg(),
            [self.task("t1", phase=1), self.task("t2", phase=2)],
            phases=[
                {"id": 1, "name": "Foundation", "result": "", "contract": "spec/contract/phase1.md", "manual_checks": []},
                {"id": 2, "name": "Content", "result": "", "contract": "", "manual_checks": []},
            ],
        )
        r = self.run_orch("--dry-run")
        self.assertEqual(r.returncode, 0, r.stderr + r.stdout)
        out = r.stdout
        self.assertIn("Phase 1: Foundation", out)
        self.assertIn("Phase 2: Content", out)
        self.assertIn("t1:", out)
        self.assertIn("t2:", out)

    def test_list_groups_by_phase(self):
        self.write(
            self.cfg(),
            [self.task("t1", phase=1), self.task("t2", phase=2)],
            phases=self.phases((1, "Foundation"), (2, "Content")),
        )
        r = self.run_orch("--list")
        self.assertEqual(r.returncode, 0, r.stderr + r.stdout)
        out = r.stdout
        self.assertIn("Phase 1: Foundation", out)
        self.assertIn("Phase 2: Content", out)
        self.assertLess(out.index("Phase 1:"), out.index("t1"))
        self.assertLess(out.index("Phase 2:"), out.index("t2"))


# ---------------------------------------------------------------------------
# Context digest
# ---------------------------------------------------------------------------

class ContextDigestTests(PhaseTestBase):
    def test_extract_digest_returns_none_for_no_header(self):
        mod = self.load_orch()
        self.assertIsNone(mod.extract_digest("src/shared/x.luau", "return {}"))

    def test_extract_digest_includes_purpose_uses_exports(self):
        mod = self.load_orch()
        src = (
            "--!strict\n"
            "--[[\n"
            "FILE: src/shared/Foo.luau\n"
            "OWNER TASK: foo\n"
            "KIND: core\n"
            "PURPOSE: Does foo things.\n"
            "USES: Config\n"
            "VALUES USED: none\n"
            "HOW TO CHANGE: Edit.\n"
            "HOW TO ADD: none\n"
            "]]\n"
            "local Foo = {}\n"
            "function Foo.bar() end\n"
            "Foo.BAZ = 1\n"
            "return Foo\n"
        )
        digest = mod.extract_digest("src/shared/Foo.luau", src)
        self.assertIsNotNone(digest)
        self.assertIn("PURPOSE: Does foo things.", digest)
        self.assertIn("USES: Config", digest)
        self.assertIn("bar", digest)

    def test_gather_context_uses_digest_for_earlier_phase_deps(self):
        """Dependencies from an earlier phase get digest; same-phase deps get full text."""
        mod = self.load_orch()
        # Build a fake filesystem in a temp dir
        root = Path(self.tmp.name) / "ctx_test"
        root.mkdir()

        def write_file(rel, content):
            p = root / rel
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(content, encoding="utf-8")

        # Earlier-phase dep (phase 1)
        earlier_src = (
            "--!strict\n"
            "--[[\n"
            "FILE: src/shared/Early.luau\n"
            "OWNER TASK: dep-ph1\n"
            "KIND: core\n"
            "PURPOSE: Early module.\n"
            "USES: none\n"
            "VALUES USED: none\n"
            "HOW TO CHANGE: Edit.\n"
            "HOW TO ADD: none\n"
            "]]\n"
            "local M = {}\n"
            "function M.go() end\n"
            "return M\n"
        )
        write_file("src/shared/Early.luau", earlier_src)

        # Same-phase dep (phase 2 like the task)
        same_src = "--!strict\nreturn {samePhase=true}\n"
        write_file("src/shared/Same.luau", same_src)

        tasks_by_id = {
            "dep-ph1": {"id": "dep-ph1", "phase": 1, "outputs": ["src/shared/Early.luau"], "depends_on": []},
            "dep-ph2": {"id": "dep-ph2", "phase": 2, "outputs": ["src/shared/Same.luau"], "depends_on": []},
        }
        task = {
            "id": "mytask",
            "phase": 2,
            "outputs": [],
            "depends_on": ["dep-ph1", "dep-ph2"],
            "context_files": [],
        }
        ctx = mod.gather_context(task, tasks_by_id, root=root)
        early_ctx = ctx.get("src/shared/Early.luau", "")
        same_ctx = ctx.get("src/shared/Same.luau", "")
        # Earlier phase dep should be a digest (compact)
        self.assertIn("DIGEST", early_ctx)
        self.assertIn("PURPOSE: Early module.", early_ctx)
        self.assertNotIn("function M.go() end", early_ctx)
        # Same-phase dep should be full text
        self.assertIn("samePhase=true", same_ctx)

    def test_explicit_context_files_bypass_digest(self):
        """A file listed in context_files must always be full text, even from earlier phase."""
        mod = self.load_orch()
        root = Path(self.tmp.name) / "ctx_explicit"
        root.mkdir()

        full_src = (
            "--!strict\n"
            "--[[\n"
            "FILE: src/shared/Full.luau\n"
            "OWNER TASK: dep-ph1\n"
            "KIND: core\n"
            "PURPOSE: Full module.\n"
            "USES: none\n"
            "VALUES USED: none\n"
            "HOW TO CHANGE: Edit.\n"
            "HOW TO ADD: none\n"
            "]]\n"
            "return {full=true}\n"
        )
        p = root / "src" / "shared" / "Full.luau"
        p.parent.mkdir(parents=True)
        p.write_text(full_src, encoding="utf-8")

        tasks_by_id = {
            "dep-ph1": {"id": "dep-ph1", "phase": 1, "outputs": ["src/shared/Full.luau"], "depends_on": []},
        }
        task = {
            "id": "mytask",
            "phase": 2,
            "outputs": [],
            "depends_on": ["dep-ph1"],
            "context_files": ["src/shared/Full.luau"],  # explicitly listed
        }
        ctx = mod.gather_context(task, tasks_by_id, root=root)
        self.assertIn("full=true", ctx.get("src/shared/Full.luau", ""))


# ---------------------------------------------------------------------------
# Paused / pool-exhausted behaviour
# ---------------------------------------------------------------------------

class PauseTests(PhaseTestBase):
    def test_paused_task_does_not_skip_dependents(self):
        """When a task is paused (router exhausted), its dependents must NOT be skipped."""
        # max_wait_minutes = 0 means: stop immediately on exhaustion
        cfg = self.cfg()
        cfg["phases"]["max_wait_minutes"] = 0
        # 'a' returns 429 with a 999-second retry-after so the router immediately exhausts
        self.mock.script("a", fail(429, retry_after=999))
        self.mock.script("b", fail(429, retry_after=999))
        self.write(
            cfg,
            [self.task("t1", phase=1), self.task("t2", deps=["t1"], phase=1)],
            phases=self.phases((1, "P1")),
        )
        r = self.run_orch("--parallel", "1")
        self.assertEqual(r.returncode, 0, r.stderr + r.stdout)
        st = self.state()
        # t1 must be paused (not failed or ok)
        self.assertEqual(st.get("t1"), "paused")
        # t2 must NOT be in state (not skipped, not run)
        self.assertNotIn("t2", st)
        # resume message must appear
        self.assertIn("resume with the same command", r.stdout)

    def test_paused_status_is_saved_to_state(self):
        cfg = self.cfg()
        cfg["phases"]["max_wait_minutes"] = 0
        self.mock.script("a", fail(429, retry_after=999))
        self.mock.script("b", fail(429, retry_after=999))
        self.write(cfg, [self.task("t1")], phases=self.phases((1, "P1")))
        self.run_orch()
        st = self.state()
        self.assertEqual(st.get("t1"), "paused")

    def test_wait_within_max_retries_paused_task(self):
        """If the cooldown is short enough, the phase loop waits and retries."""
        cfg = self.cfg()
        # Allow up to 60 seconds wait so the loop will retry once
        cfg["phases"]["max_wait_minutes"] = 1
        # First call to 'a' returns 429 with a very short retry-after (0.05s)
        # Second call succeeds (the mock provider handles the retry after the sleep)
        self.mock.script("a", fail(429, retry_after=0.05))
        # After the wait, 'b' or 'a' (second attempt) succeeds via default
        self.write(cfg, [self.task("t1")], phases=self.phases((1, "P1")))
        r = self.run_orch()
        self.assertEqual(r.returncode, 0, r.stderr + r.stdout)
        st = self.state()
        self.assertEqual(st.get("t1"), "ok")
        self.assertNotIn("resume with the same command", r.stdout)

    def test_clean_stop_prints_resume_message(self):
        cfg = self.cfg()
        cfg["phases"]["max_wait_minutes"] = 0
        self.mock.default("a", fail(429, retry_after=999))
        self.mock.default("b", fail(429, retry_after=999))
        self.write(cfg, [self.task("t1")], phases=self.phases((1, "P1")))
        r = self.run_orch()
        self.assertEqual(r.returncode, 0, r.stderr + r.stdout)
        self.assertIn("resume with the same command", r.stdout)

    def test_paused_task_reruns_on_resume(self):
        """A paused task is NOT 'ok' in state, so it runs again on the next invocation."""
        cfg = self.cfg()
        cfg["phases"]["max_wait_minutes"] = 0
        self.mock.script("a", fail(429, retry_after=999))
        self.mock.script("b", fail(429, retry_after=999))
        self.write(cfg, [self.task("t1")], phases=self.phases((1, "P1")))
        self.run_orch()
        self.assertEqual(self.state().get("t1"), "paused")
        # Second run: mock succeeds this time. The temp router state still holds the
        # first run's cooldown for a/b, so use fresh entries; do not touch that file.
        self.mock.scripts.clear()
        self.mock.defaults.clear()
        cfg2 = self.cfg()
        cfg2["phases"]["max_wait_minutes"] = 0
        cfg2["models"]["c"] = {**cfg2["models"]["a"], "base_url": self.mock.url("c")}
        cfg2["models"]["d"] = {**cfg2["models"]["b"], "base_url": self.mock.url("d")}
        cfg2["pools"]["P"] = {"entries": ["c", "d"]}
        self.write(cfg2, [self.task("t1")], phases=self.phases((1, "P1")))
        r = self.run_orch()
        self.assertEqual(r.returncode, 0, r.stderr + r.stdout)
        self.assertEqual(self.state().get("t1"), "ok")


# ---------------------------------------------------------------------------
# Report: phase sections and manual checks
# ---------------------------------------------------------------------------

class ReportTests(PhaseTestBase):
    def test_report_has_phase_sections_and_manual_checks(self):
        self.write(
            self.cfg(),
            [self.task("t1", phase=1), self.task("t2", phase=2)],
            phases=[
                {"id": 1, "name": "Foundation", "result": "done",
                 "contract": "", "manual_checks": ["Check the lobby.", "Check the HUD."]},
                {"id": 2, "name": "Content", "result": "done",
                 "contract": "", "manual_checks": ["Check new weapons."]},
            ],
        )
        r = self.run_orch()
        self.assertEqual(r.returncode, 0, r.stderr + r.stdout)
        report = (self.dir / "reports" / "latest.md").read_text(encoding="utf-8")
        self.assertIn("## Phase 1: Foundation", report)
        self.assertIn("## Phase 2: Content", report)
        self.assertIn("Check the lobby.", report)
        self.assertIn("Check the HUD.", report)
        self.assertIn("Check new weapons.", report)
        self.assertIn("## Manual checks", report)

    def test_report_lists_long_context_tasks(self):
        cfg = self.cfg()
        cfg["context_warn_chars"] = 1  # trigger on any context
        # gather_context only sees files that already exist, so create the output first.
        out = self.dir / "src" / "shared" / "t1.luau"
        out.parent.mkdir(parents=True)
        out.write_text("-- existing output\n", encoding="utf-8")
        self.write(cfg, [self.task("t1")], phases=self.phases((1, "P1")))
        r = self.run_orch()
        self.assertEqual(r.returncode, 0, r.stderr + r.stdout)
        report = (self.dir / "reports" / "latest.md").read_text(encoding="utf-8")
        self.assertIn("Long context", report)

    def test_report_has_tasks_without_a_test(self):
        self.write(self.cfg(), [self.task("t1")], phases=self.phases((1, "P1")))
        r = self.run_orch()
        report = (self.dir / "reports" / "latest.md").read_text(encoding="utf-8")
        self.assertIn("Tasks without a test", report)


if __name__ == "__main__":
    unittest.main(verbosity=2)
