import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
PROJECT_SRC = HERE.parent
sys.path.insert(0, str(HERE))

from mock_provider import MockProvider, ok  # noqa: E402
from test_pipeline import path_without_checkers  # noqa: E402

A_LUAU = """--!strict
--[[
FILE: src/shared/A.luau
OWNER TASK: a
KIND: core
PURPOSE: Shared A module.
USES: none
VALUES USED: none
HOW TO CHANGE: Edit it.
HOW TO ADD: none
]]
return {}
"""

C_LUAU = """--!strict
--[[
FILE: src/shared/C.luau
OWNER TASK: b
KIND: core
PURPOSE: Shared C module.
USES: none
VALUES USED: none
HOW TO CHANGE: Edit it.
HOW TO ADD: none
]]
return {}
"""

W_LUAU = """--!strict
--[[
FILE: studio/build/W.luau
OWNER TASK: a
KIND: build
PURPOSE: Builds the world.
USES: none
VALUES USED: none
HOW TO CHANGE: Edit it.
HOW TO ADD: none
]]
local FORCE_REBUILD = false
print("BUILD_OK")
"""

REPORT = """# Pipeline report 20260101-000000

1/2 tasks passed checks.

**Needs your review (all rounds used with the problem still there): b**

### a - OK
- summary:

  fine

### b - NEEDS_REVIEW
- summary:

  broken
- unresolved errors:

```
header check: src/shared/B.luau: missing header label 'PURPOSE:'

Selene (lint): unknown global
```
"""


class PackTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        self.make_project()

    def tearDown(self):
        self.tmp.cleanup()

    def make_project(self):
        d = self.dir
        shutil.copy(PROJECT_SRC / "make_pack.py", d / "make_pack.py")
        (d / "planner").mkdir()
        (d / "planner" / "HYDROGEN_BRIEF.md").write_text("# BRIEF\nPack brief text.\n", encoding="utf-8")
        (d / "spec").mkdir()
        (d / "spec" / "SPEC.md").write_text("# SPEC\nThe goal of the game.\n", encoding="utf-8")
        (d / "spec" / "contract").mkdir()
        (d / "spec" / "contract" / "base.md").write_text("# CONTRACT base\nShared names.\n", encoding="utf-8")
        (d / "spec" / "contract" / "phase1.md").write_text("# CONTRACT phase 1\nNames.\n", encoding="utf-8")
        (d / "spec" / "contract" / "phase2.md").write_text("# CONTRACT phase 2\nMore names.\n", encoding="utf-8")
        tasks = {
            "phases": [
                {"id": 1, "name": "Foundation", "contract": "spec/contract/phase1.md"},
                {"id": 2, "name": "Content", "contract": "spec/contract/phase2.md"},
            ],
            "tasks": [
                {"id": "a", "phase": 1, "title": "a", "description": "do a",
                 "outputs": ["src/shared/A.luau"], "depends_on": []},
                {"id": "b", "phase": 2, "title": "b", "description": "do b",
                 "outputs": ["src/shared/B.luau"], "depends_on": ["a"],
                 "context_files": ["src/shared/C.luau"]},
            ],
        }
        (d / "spec" / "tasks.json").write_text(json.dumps(tasks, indent=2) + "\n", encoding="utf-8")
        for rel in ("orchestrate.py", "router.py", "studio_run.py", "studio_playtest.py", "studio_exec.py"):
            (d / rel).write_text("# pipeline stub\n", encoding="utf-8")
        (d / "pipeline.config.json").write_text(json.dumps({"pack_warn_tokens": 300000}) + "\n",
                                               encoding="utf-8")
        (d / "spec" / "mcp_profiles.json").write_text("{}\n", encoding="utf-8")
        (d / "spec" / "TEMPLATE_RULES.md").write_text("RULES\n", encoding="utf-8")
        (d / "src" / "shared").mkdir(parents=True)
        (d / "src" / "shared" / "A.luau").write_text(A_LUAU, encoding="utf-8")
        (d / "src" / "shared" / "C.luau").write_text(C_LUAU, encoding="utf-8")
        (d / "studio" / "build").mkdir(parents=True)
        (d / "studio" / "build" / "W.luau").write_text(W_LUAU, encoding="utf-8")
        (d / "tests").mkdir()
        (d / "tests" / "test_one.py").write_text("# TEST-ONLY-MARKER\n", encoding="utf-8")
        (d / ".env").write_text("# ENV-ONLY-MARKER\nGEMINI_API_KEY=\n", encoding="utf-8")
        (d / "reports" / "raw").mkdir(parents=True)
        (d / "reports" / "raw" / "dump.txt").write_text("RAW-PACK-SHOULD-NOT-APPEAR\n", encoding="utf-8")
        (d / "reports" / "router_state.json").write_text('{"ROUTER-STATE-NOT-IN-PACK": 1}\n',
                                                         encoding="utf-8")
        (d / "reports" / "state.json").write_text(json.dumps({"a": "ok", "b": "needs_review"}),
                                                  encoding="utf-8")
        (d / "reports" / "latest.md").write_text(REPORT, encoding="utf-8")
        (d / "docs").mkdir()
        (d / "docs" / "notes.md").write_text("DOCS-NOT-IN-PACK\n", encoding="utf-8")
        run = d / "reports" / "20260101-000000"
        run.mkdir()
        (run / "a.attempt1.txt").write_text("LATEST-ATTEMPT-1\n", encoding="utf-8")
        (run / "a.attempt2.txt").write_text("ATTEMPT-BODY-2\n", encoding="utf-8")
        (run / "a.playtest1.txt").write_text("PLAYTEST-BODY\n", encoding="utf-8")

        env = {**os.environ, "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@e",
               "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@e"}
        subprocess.run(["git", "init", "-q"], cwd=d, env=env, check=True)
        subprocess.run(["git", "add", "-A"], cwd=d, env=env, check=True)
        subprocess.run(["git", "commit", "-q", "-m", "first commit"], cwd=d, env=env, check=True)

    def run_pack(self, *args):
        env = {**os.environ, "PYTHONUTF8": "1"}
        return subprocess.run([sys.executable, "make_pack.py", *args], cwd=self.dir, env=env,
                              capture_output=True, text=True, timeout=120)

    def start_pack(self):
        return (self.dir / "pack" / "START_PACK.md").read_text(encoding="utf-8")

    def test_start_pack_order_content_and_exclusions(self):
        r = self.run_pack()
        self.assertEqual(r.returncode, 0, r.stderr + r.stdout)
        text = self.start_pack()
        order = [
            "=== FILE: planner/HYDROGEN_BRIEF.md ===",
            "=== FILE: STATE.md ===",
            "=== FILE: INDEX.md ===",
            "=== FILE: spec/SPEC.md ===",
            "=== FILE: spec/contract/base.md ===",
            "=== FILE: spec/contract/phase1.md ===",
            "=== FILE: spec/contract/phase2.md ===",
            "=== FILE: spec/tasks.json ===",
            "=== FILE: orchestrate.py ===",
            "=== FILE: make_pack.py ===",
            "=== FILE: src/shared/A.luau ===",
            "=== FILE: studio/build/W.luau ===",
        ]
        positions = [text.find(m) for m in order]
        self.assertNotIn(-1, positions)
        self.assertEqual(positions, sorted(positions), "parts are out of order")
        for marker in order:
            self.assertEqual(text.count(marker), 1, marker)

        # never included
        self.assertNotIn("ENV-ONLY-MARKER", text)
        self.assertNotIn("RAW-PACK-SHOULD-NOT-APPEAR", text)
        self.assertNotIn("ROUTER-STATE-NOT-IN-PACK", text)
        self.assertNotIn("DOCS-NOT-IN-PACK", text)
        self.assertNotIn("TEST-ONLY-MARKER", text)

        # STATE
        self.assertIn("Branch:", text)
        self.assertIn("Commit:", text)
        self.assertIn("Uncommitted changes:", text)
        self.assertIn("first commit", text)
        self.assertIn("| b | 2 | needs_review |", text)
        self.assertIn("missing header label 'PURPOSE:'", text)
        self.assertIn("Selene (lint): unknown global", text)
        self.assertIn("Current phase: 2", text)

        # INDEX: every file, line count, purpose
        index = text.split("=== FILE: INDEX.md ===")[1].split("=== FILE: spec/SPEC.md ===")[0]
        self.assertIn("| src/shared/A.luau |", index)
        self.assertIn("Shared A module.", index)
        self.assertIn("| planner/HYDROGEN_BRIEF.md |", index)
        self.assertRegex(index, r"\|\s*1[0-9]\s*\|\s*src/shared/A\.luau\s*\|")

        # the size is printed, and recorded
        self.assertIn("tokens", r.stdout)
        self.assertIn("pack built from", r.stdout)
        last = json.loads((self.dir / "pack" / ".last_pack.json").read_text(encoding="utf-8"))
        self.assertGreater(last["chars"], 0)
        self.assertEqual(last["chars"], len(text))

        # above pack_warn_tokens: the ten largest files are printed, nothing is cut
        (self.dir / "pipeline.config.json").write_text(
            json.dumps({"pack_warn_tokens": 10}) + "\n", encoding="utf-8")
        r3 = self.run_pack()
        self.assertEqual(r3.returncode, 0, r3.stderr + r3.stdout)
        self.assertIn("above pack_warn_tokens (10)", r3.stdout)
        self.assertIn("Ten largest files", r3.stdout)
        self.assertEqual(self.start_pack().count("=== FILE: studio/build/W.luau ==="), 1)

        # tests/ only on request
        r2 = self.run_pack("--with-tests")
        self.assertEqual(r2.returncode, 0, r2.stderr + r2.stdout)
        self.assertIn("=== FILE: tests/test_one.py ===", self.start_pack())

    def test_secret_scan_writes_nothing_and_names_the_file(self):
        r = self.run_pack()
        self.assertEqual(r.returncode, 0, r.stderr + r.stdout)
        pack = self.dir / "pack" / "START_PACK.md"
        self.assertTrue(pack.exists())
        pack.unlink()

        key = "A" + "Iza" + "FakeKeyForTests0123456789"
        (self.dir / "src" / "shared" / "A.luau").write_text(
            A_LUAU + f'local KEY = "{key}"\n', encoding="utf-8")
        r = self.run_pack()
        self.assertNotEqual(r.returncode, 0)
        self.assertFalse(pack.exists(), "a pack was written even though a secret was found")
        self.assertRegex(r.stdout, r"src/shared/A\.luau:\d+")
        self.assertIn("Google AI Studio API key", r.stdout)
        self.assertNotIn(key, r.stdout)

    def test_since_writes_the_diff_and_stops_when_too_large(self):
        r = self.run_pack()
        self.assertEqual(r.returncode, 0, r.stderr + r.stdout)
        start_chars = len(self.start_pack())

        (self.dir / "src" / "shared" / "A.luau").write_text(
            A_LUAU + "-- CHANGED LINE\n", encoding="utf-8")
        (self.dir / "src" / "shared" / "B.luau").write_text(
            "-- Untracked body.\n", encoding="utf-8")

        r = self.run_pack("--since", "HEAD")
        self.assertEqual(r.returncode, 0, r.stderr + r.stdout)
        changes = (self.dir / "pack" / "CHANGES.md").read_text(encoding="utf-8")
        self.assertIn("=== FILE: STATE.md ===", changes)
        self.assertIn("Uncommitted changes: yes", changes)
        self.assertIn("+-- CHANGED LINE", changes)
        self.assertIn("src/shared/B.luau", changes)
        self.assertIn("-- Untracked body.", changes)
        self.assertIn("NEW FILE", changes)

        # too large: more than 25% of the last start pack
        (self.dir / "pack" / "CHANGES.md").unlink()
        (self.dir / "src" / "shared" / "A.luau").write_text(
            A_LUAU + "-- BIG\n" * (start_chars // 8 + 200), encoding="utf-8")
        r = self.run_pack("--since", "HEAD")
        self.assertIn("start a new chat: run make_pack.py without --since", r.stdout)
        self.assertFalse((self.dir / "pack" / "CHANGES.md").exists())

    def test_issue_has_every_part_and_unknown_id_errors(self):
        r = self.run_pack("--issue", "a")
        self.assertEqual(r.returncode, 0, r.stderr + r.stdout)
        text = (self.dir / "pack" / "ISSUE_a.md").read_text(encoding="utf-8")
        self.assertIn("=== TASK: a ===", text)
        self.assertIn('"id": "a"', text)
        self.assertIn("=== FILE: src/shared/A.luau ===", text)
        self.assertIn("ATTEMPT-BODY-2", text)
        self.assertIn("PLAYTEST-BODY", text)
        self.assertIn("=== FILE: spec/SPEC.md ===", text)
        self.assertIn("=== FILE: spec/contract/base.md ===", text)
        self.assertIn("=== FILE: spec/contract/phase1.md ===", text)
        self.assertNotIn("phase2.md ===", text)
        self.assertIn("no error lines", text)

        r = self.run_pack("--issue", "b")
        self.assertEqual(r.returncode, 0, r.stderr + r.stdout)
        text = (self.dir / "pack" / "ISSUE_b.md").read_text(encoding="utf-8")
        self.assertIn("=== FILE: src/shared/A.luau ===", text)     # output of depends_on
        self.assertIn("=== FILE: src/shared/C.luau ===", text)     # context_files
        self.assertIn("=== FILE: spec/contract/phase2.md ===", text)
        self.assertIn("missing header label", text)                # the error lines
        self.assertIn("Selene (lint): unknown global", text)

        r = self.run_pack("--issue", "nope")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("unknown task id", r.stdout + r.stderr)
        self.assertFalse((self.dir / "pack" / "ISSUE_nope.md").exists())

    def test_install_hook_never_replaces_an_existing_hook(self):
        r = self.run_pack("--install-hook")
        self.assertEqual(r.returncode, 0, r.stderr + r.stdout)
        hook = self.dir / ".git" / "hooks" / "post-commit"
        self.assertTrue(hook.exists())
        self.assertIn("make_pack.py", hook.read_text(encoding="utf-8"))

        mine = "#!/bin/sh\necho mine\n"
        hook.write_text(mine, encoding="utf-8")
        r = self.run_pack("--install-hook")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("already exists", r.stdout)
        self.assertEqual(hook.read_text(encoding="utf-8"), mine)


class PackHookTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.mock = MockProvider()

    @classmethod
    def tearDownClass(cls):
        cls.mock.stop()

    def test_make_pack_failure_does_not_fail_the_run(self):
        self.mock.scripts.clear()
        self.mock.defaults.clear()
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        d = Path(tmp.name)
        for f in ("orchestrate.py", "router.py"):
            shutil.copy(PROJECT_SRC / f, d / f)
        (d / "make_pack.py").write_text("import sys\nprint('make_pack: boom')\nsys.exit(3)\n",
                                        encoding="utf-8")
        (d / "spec").mkdir()
        (d / "spec" / "SPEC.md").write_text("spec", encoding="utf-8")
        (d / "spec" / "CONTRACT.md").write_text("contract", encoding="utf-8")
        shutil.copy(PROJECT_SRC / "spec" / "TEMPLATE_RULES.md", d / "spec" / "TEMPLATE_RULES.md")
        cfg = {
            "default_model": "a",
            "max_attempts": 1,
            "models": {"a": {"base_url": self.mock.url("a"), "model": "model-a",
                             "api_key_env": "TEST_KEY", "max_in_flight": 4}},
        }
        (d / "pipeline.config.json").write_text(json.dumps(cfg), encoding="utf-8")
        tasks = {"tasks": [{"id": "t1", "title": "t1", "description": "do t1",
                            "outputs": ["src/shared/T1.luau"], "depends_on": []}]}
        (d / "spec" / "tasks.json").write_text(json.dumps(tasks), encoding="utf-8")
        self.mock.default("a", ok())

        env = {**os.environ, "TEST_KEY": "k", "PYTHONUTF8": "1"}
        env.pop("GEMINI_API_KEY", None)
        env["PATH"] = path_without_checkers(env.get("PATH", ""))
        r = subprocess.run([sys.executable, "orchestrate.py"], cwd=d, env=env,
                           capture_output=True, text=True, timeout=180)
        self.assertEqual(r.returncode, 0, r.stderr + r.stdout)
        state = json.loads((d / "reports" / "state.json").read_text(encoding="utf-8"))
        self.assertEqual(state.get("t1"), "ok")
        self.assertEqual(len(re.findall(r"^make_pack\.py: failed \(exit 3\)", r.stdout, re.M)), 1)
        self.assertIn("the run is unaffected", r.stdout)


if __name__ == "__main__":
    unittest.main()
