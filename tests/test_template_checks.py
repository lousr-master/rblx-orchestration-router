import importlib.util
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

from mock_provider import MockProvider, ok  # noqa: E402
from test_pipeline import path_without_checkers  # noqa: E402


def load_orch_module(work_dir):
    sys.path.insert(0, str(work_dir))
    try:
        spec = importlib.util.spec_from_file_location("orch_tpl_test", work_dir / "orchestrate.py")
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        return mod
    finally:
        sys.path.remove(str(work_dir))


def make_file(path, owner, kind, purpose="Test module.", uses="none", values="none",
              how_change="Edit file.", how_add="none", body="return {}\n"):
    return (
        "--!strict\n"
        "--[[\n"
        f"FILE: {path}\n"
        f"OWNER TASK: {owner}\n"
        f"KIND: {kind}\n"
        f"PURPOSE: {purpose}\n"
        f"USES: {uses}\n"
        f"VALUES USED: {values}\n"
        f"HOW TO CHANGE: {how_change}\n"
        f"HOW TO ADD: {how_add}\n"
        "]]\n"
        + body
    )


class TemplateChecksTests(unittest.TestCase):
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
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        for f in ("orchestrate.py", "router.py"):
            shutil.copy(PROJECT_SRC / f, self.dir / f)
        (self.dir / "spec").mkdir()
        (self.dir / "spec" / "SPEC.md").write_text("spec", encoding="utf-8")
        (self.dir / "spec" / "CONTRACT.md").write_text("contract", encoding="utf-8")
        shutil.copy(PROJECT_SRC / "spec" / "TEMPLATE_RULES.md", self.dir / "spec" / "TEMPLATE_RULES.md")
        self.mod = load_orch_module(self.dir)
        self.mod.ROOT = self.dir
        self.mod.CONFIG_PATH = self.dir / "pipeline.config.json"
        self.mod.TASKS_PATH = self.dir / "spec" / "tasks.json"
        self.mod.SPEC_PATH = self.dir / "spec" / "SPEC.md"
        self.mod.CONTRACT_PATH = self.dir / "spec" / "CONTRACT.md"
        self.mod.TEMPLATE_RULES_PATH = self.dir / "spec" / "TEMPLATE_RULES.md"
        self.mod.REPORTS_DIR = self.dir / "reports"
        self.mod.DOCS_DIR = self.dir / "docs"

    def tearDown(self):
        self.tmp.cleanup()

    def run_orch(self, *args):
        env = {**os.environ, "TEST_KEY": "k", "PYTHONUTF8": "1"}
        env["PATH"] = path_without_checkers(env.get("PATH", ""))
        return subprocess.run([sys.executable, "orchestrate.py", *args], cwd=self.dir, env=env,
                              capture_output=True, text=True, timeout=60)

    def write_cfg_tasks(self, tasks, contract="contract"):
        cfg = {
            "default_model": "a",
            "max_attempts": 1,
            "models": {"a": {"base_url": self.mock.url("a"), "model": "model-a", "api_key_env": "TEST_KEY"}},
        }
        (self.dir / "pipeline.config.json").write_text(json.dumps(cfg), encoding="utf-8")
        (self.dir / "spec" / "tasks.json").write_text(json.dumps({"tasks": tasks}), encoding="utf-8")
        (self.dir / "spec" / "CONTRACT.md").write_text(contract, encoding="utf-8")

    # Section 5: TEMPLATE_RULES.md required and injected before SPEC/CONTRACT
    def test_missing_template_rules_stops_run_and_present_injects_in_prompts(self):
        self.write_cfg_tasks([{"id": "t1", "title": "t1", "description": "d",
                               "outputs": ["src/shared/t1.luau"], "depends_on": []}])
        (self.dir / "spec" / "TEMPLATE_RULES.md").unlink()
        r = self.run_orch("--dry-run")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("Missing required template rules file", r.stderr)

        shutil.copy(PROJECT_SRC / "spec" / "TEMPLATE_RULES.md", self.dir / "spec" / "TEMPLATE_RULES.md")
        seen_systems = []

        class FakeRouter:
            pools = {}
            entries = {}

            def resolve(self, _):
                return ["a"], None

            def entry_cfg(self, _):
                return {"max_attempts": 1}

            def complete(self, _target, messages, **_kw):
                seen_systems.append(messages[0]["content"])
                raise self.mod_err("stop")

        FakeRouter.mod_err = self.mod.RouterError
        t = {"id": "t1", "title": "t1", "description": "d", "outputs": ["src/shared/t1.luau"], "depends_on": []}
        tpl = self.mod.load_template_rules()
        self.mod.run_task(t, {"t1": t}, FakeRouter(), {"default_model": "a"}, "MY_SPEC", "MY_CONTRACT",
                          self.dir / "reports", template_rules=tpl, tasks=[t], state={})
        self.mod.run_supervisor_pass(t, {"t1": t}, FakeRouter(), {"default_model": "a"}, "MY_SPEC", "MY_CONTRACT",
                                     self.dir / "reports", {"notes": [], "served_by": []}, ["err"],
                                     ["src/shared/t1.luau"], 2, template_rules=tpl, tasks=[t], state={})
        (self.dir / "reports").mkdir(exist_ok=True)
        (self.dir / "reports" / "review.md").write_text("Critical: src/shared/t1.luau", encoding="utf-8")
        try:
            self.mod.run_fix_review(FakeRouter(), {"default_model": "a"}, [t], "MY_SPEC", "MY_CONTRACT",
                                    template_rules=tpl, state={})
        except self.mod.RouterError:
            pass
        self.assertEqual(len(seen_systems), 3)
        for sys_txt in seen_systems:
            self.assertIn("TEMPLATE RULES", sys_txt)
            self.assertLess(sys_txt.index("TEMPLATE RULES"), sys_txt.index("# SPEC"))
            self.assertLess(sys_txt.index("# SPEC"), sys_txt.index("# CONTRACT"))

    # Section 6.1: Header check
    def test_header_check_pass_and_fail(self):
        good = make_file("src/shared/Foo.luau", "t1", "core")
        hdrs, errs = self.mod.check_headers({"src/shared/Foo.luau": good}, expected_owner="t1")
        self.assertEqual(errs, [])
        self.assertIn("src/shared/Foo.luau", hdrs)

        bad_line1 = "-- header first\n" + good
        _, errs1 = self.mod.check_headers({"src/shared/Foo.luau": bad_line1}, expected_owner="t1")
        self.assertTrue(any("line 1 must be '--!strict'" in e for e in errs1))

        bad_missing = make_file("src/shared/Wrong.luau", "t2", "bogus", purpose="")
        _, errs2 = self.mod.check_headers({"src/shared/Foo.luau": bad_missing}, expected_owner="t1")
        self.assertTrue(any("does not match" in e for e in errs2))
        self.assertTrue(any("OWNER TASK" in e for e in errs2))
        self.assertTrue(any("KIND" in e for e in errs2))
        self.assertTrue(any("PURPOSE" in e for e in errs2))

    # Section 6.2: Config reference check (folder + single-file fallback + skip)
    def test_config_reference_check_pass_fail_and_skip(self):
        tasks = [{"id": "cfg", "outputs": ["src/shared/Config/Shop.luau"]},
                 {"id": "feat", "outputs": ["src/server/Shop.server.luau"]}]
        good_feat = make_file(
            "src/server/Shop.server.luau", "feat", "core", values="MAX_ITEMS, PRICE",
            body='local s = "Config.NOT_A_REF"\n-- Config.COMMENT\nlocal x = Config.MAX_ITEMS + Config.PRICE\n',
        )
        hdrs, errs = self.mod.check_headers({"src/server/Shop.server.luau": good_feat}, expected_owner="feat")
        self.assertEqual(errs, [])

        # Skip when Config task is not "ok"
        status_skip, errs_skip = self.mod.check_config_references(
            {"src/server/Shop.server.luau": good_feat}, hdrs, tasks, {"cfg": "pending"}, root=self.dir
        )
        self.assertEqual((status_skip, errs_skip), ("skipped: Config not yet written", []))

        # Config folder exists and task is ok -> pass
        cfg_dir = self.dir / "src" / "shared" / "Config"
        cfg_dir.mkdir(parents=True)
        (cfg_dir / "Shop.luau").write_text(
            make_file("src/shared/Config/Shop.luau", "cfg", "values",
                      body="local Shop = {\n\tMAX_ITEMS = 5,\n\tPRICE = 10,\n}\nreturn Shop\n"),
            encoding="utf-8",
        )
        status_ok, errs_ok = self.mod.check_config_references(
            {"src/server/Shop.server.luau": good_feat}, hdrs, tasks, {"cfg": "ok"}, root=self.dir
        )
        self.assertEqual((status_ok, errs_ok), ("pass", []))

        # Missing Config reference in code -> fail (header VALUES USED is no longer checked)
        bad_feat = make_file(
            "src/server/Shop.server.luau", "feat", "core", values="MISSING_VAL",
            body="local y = Config.NO_SUCH\n",
        )
        status_err, errs_bad = self.mod.check_config_references(
            {"src/server/Shop.server.luau": bad_feat}, {}, tasks, {"cfg": "ok"}, root=self.dir
        )
        self.assertTrue(status_err.startswith("ERROR"))
        self.assertEqual(len(errs_bad), 1)
        self.assertIn("Config.NO_SUCH", errs_bad[0])

        # Fallback to single src/shared/Config.luau
        shutil.rmtree(cfg_dir)
        (self.dir / "src" / "shared" / "Config.luau").write_text(
            "local Config = {\n\tMAX_ITEMS = 5,\n\tPRICE = 10,\n}\nreturn Config\n", encoding="utf-8"
        )
        tasks_old = [{"id": "cfg", "outputs": ["src/shared/Config.luau"]}, tasks[1]]
        self.assertEqual(
            self.mod.check_config_references(
                {"src/server/Shop.server.luau": good_feat}, hdrs, tasks_old, {"cfg": "ok"}, root=self.dir
            ),
            ("pass", []),
        )

    # Config-owning tasks must define every name the contract lists for their files
    def test_config_names_complete_gate(self):
        cfg_dir = self.dir / "src" / "shared" / "Config"
        cfg_dir.mkdir(parents=True)
        combat = make_file(
            "src/shared/Config/Combat.luau", "cfg", "values",
            body='local Combat = {\n\tSTARTING_WEAPONS = {},\n}\nreturn Combat\n',
        )
        (cfg_dir / "Combat.luau").write_text(combat, encoding="utf-8")
        contract = (
            "## Config names (exact)\n"
            "- Shared file: ARENA_NAME\n"
            "- Combat file: STARTING_WEAPONS, WEAPON_MIN_PARTS\n"
            "- Match file: LOBBY_NAME\n"
        )
        cfg_task = {"id": "cfg", "outputs": ["src/shared/Config/Combat.luau"]}
        match_task = {"id": "cfg-large", "outputs": ["src/shared/Config/Match.luau"]}
        other_task = {"id": "feat", "outputs": ["src/server/Feat.luau"]}

        errs = self.mod.check_config_names_complete(contract, cfg_task, root=self.dir)
        self.assertEqual(len(errs), 1)
        self.assertIn("Combat.luau", errs[0])
        self.assertIn("WEAPON_MIN_PARTS", errs[0])
        self.assertNotIn("ARENA_NAME", errs[0])
        self.assertNotIn("LOBBY_NAME", errs[0])

        # The check reaches the task report, not only the helper
        tc = self.mod.run_template_checks(
            {"src/shared/Config/Combat.luau": combat}, [cfg_task, match_task, other_task], {},
            expected_owner="cfg", root=self.dir, contract_text=contract,
        )
        self.assertTrue(tc["config_check"].startswith("ERROR"))
        self.assertTrue(any("WEAPON_MIN_PARTS" in e for e in tc["errors"]))

        # Each task is required only for the files it writes
        match_errs = self.mod.check_config_names_complete(contract, match_task, root=self.dir)
        self.assertEqual(len(match_errs), 1)
        self.assertIn("Match.luau", match_errs[0])
        self.assertIn("LOBBY_NAME", match_errs[0])
        self.assertEqual(self.mod.check_config_names_complete(contract, other_task, root=self.dir), [])

        # A name defined in another Config file still counts (the folder is merged)
        (cfg_dir / "Combat.luau").write_text(
            make_file("src/shared/Config/Combat.luau", "cfg", "values",
                      body='local Combat = {\n\tSTARTING_WEAPONS = {},\n\tWEAPON_MIN_PARTS = 5,\n}\nreturn Combat\n'),
            encoding="utf-8",
        )
        (cfg_dir / "Match.luau").write_text(
            make_file("src/shared/Config/Match.luau", "cfg-large", "values",
                      body='local Match = {\n\tLOBBY_NAME = "Lobby",\n}\nreturn Match\n'),
            encoding="utf-8",
        )
        self.assertEqual(self.mod.check_config_names_complete(contract, cfg_task, root=self.dir), [])
        self.assertEqual(self.mod.check_config_names_complete(contract, match_task, root=self.dir), [])

    # Section 6.3: Literal warning
    def test_literal_warning_pass_and_warn(self):
        core_ok = make_file(
            "src/shared/Core.luau", "t1", "core",
            body='local v = Vector3.new(0, 1, 2)\nlocal n = -1\nlocal s = "42"\n-- 99\n',
        )
        values_nums = make_file("src/shared/Config/Val.luau", "t1", "values", body="return { X = 42 }\n")
        hdrs, _ = self.mod.check_headers({"src/shared/Core.luau": core_ok, "src/shared/Config/Val.luau": values_nums},
                                          expected_owner="t1")
        self.assertEqual(self.mod.check_literal_warnings({"src/shared/Core.luau": core_ok,
                                                          "src/shared/Config/Val.luau": values_nums}, hdrs), [])

        core_bad = make_file("src/shared/Core.luau", "t1", "core", body="local a = 5\nlocal b = -2\n")
        hdrs_bad, _ = self.mod.check_headers({"src/shared/Core.luau": core_bad}, expected_owner="t1")
        warns = self.mod.check_literal_warnings({"src/shared/Core.luau": core_bad}, hdrs_bad)
        self.assertEqual(len(warns), 2)
        self.assertIn(":12:", warns[0])
        self.assertIn("numeric literal 5", warns[0])
        self.assertIn(":13:", warns[1])
        self.assertIn("numeric literal -2", warns[1])

    # Section 6.4: check_contract_modules
    def test_check_contract_modules_pass_fail_and_no_section(self):
        tasks = [
            {"id": "t1", "outputs": ["src/shared/Config/init.luau"]},
            {"id": "t2", "outputs": ["src/shared/Catalog/Enemies/init.luau"]},
        ]
        good_contract = (
            "## Modules\n"
            "| Module | Path | Public API |\n"
            "|---|---|---|\n"
            "| Config | `src/shared/Config/init.luau` | table |\n"
            "| Enemies | src/shared/Catalog/Enemies/init.luau | get() |\n"
        )
        st, errs, warns = self.mod.check_contract_modules(tasks, good_contract)
        self.assertEqual((errs, warns), ([], []))
        self.assertIn("pass", st)

        bad_contract = "## Modules\n| Module | Path |\n|---|---|\n| Missing | src/shared/Nope.luau |\n"
        st2, errs2, _ = self.mod.check_contract_modules(tasks, bad_contract)
        self.assertTrue(st2.startswith("ERROR"))
        self.assertEqual(len(errs2), 1)

        st3, errs3, warns3 = self.mod.check_contract_modules(tasks, "# Other\nno modules here\n")
        self.assertEqual(errs3, [])
        self.assertEqual(len(warns3), 1)
        self.assertIn("WARNING", st3)

        # CLI --dry-run stops before calling any worker on contract error
        self.write_cfg_tasks([{"id": "t1", "title": "t1", "description": "d",
                               "outputs": ["src/shared/t1.luau"], "depends_on": []}], contract=bad_contract)
        r = self.run_orch("--dry-run")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("src/shared/Nope.luau", r.stderr)
        self.assertEqual(self.mock.calls.get("a", 0), 0)

    # Section 7: Generated guides (3 valid + 1 invalid header, exact comparison, --guides)
    def test_generate_guides_exact_output_and_cli_flag(self):
        cfg_dir = self.dir / "src" / "shared" / "Config"
        cat_dir = self.dir / "src" / "shared" / "Catalog" / "Enemies"
        var_dir = self.dir / "src" / "shared" / "Variants"
        cfg_dir.mkdir(parents=True)
        cat_dir.mkdir(parents=True)
        var_dir.mkdir(parents=True)

        (cfg_dir / "Shop.luau").write_text(
            make_file("src/shared/Config/Shop.luau", "t-cfg", "values",
                      purpose="Shop pricing settings.",
                      how_change="Edit COST to tune price.",
                      body="local Shop = {\n\tCOST = 25,\n}\nreturn Shop\n"),
            encoding="utf-8",
        )
        (cat_dir / "Slime.luau").write_text(
            make_file("src/shared/Catalog/Enemies/Slime.luau", "t-cat", "catalog",
                      purpose="Basic slime enemy.", values="COST",
                      how_change="Edit hp field.", how_add="Copy file with a new id."),
            encoding="utf-8",
        )
        (var_dir / "Dash.luau").write_text(
            make_file("src/shared/Variants/Dash.luau", "t-var", "variant",
                      purpose="Dash attack variant.",
                      how_change="Edit dash speed logic."),
            encoding="utf-8",
        )
        (self.dir / "src" / "shared" / "Broken.luau").write_text("-- missing header\nreturn {}\n", encoding="utf-8")

        tasks = [{"id": "t-cfg"}, {"id": "t-cat"}, {"id": "t-var"}]
        map_p, cg_p = self.mod.generate_guides(self.dir, tasks=tasks, timestamp="2026-11-22 10:00:00")

        expected_map = "\n".join([
            "# Project Map",
            "",
            "Generated: 2026-11-22 10:00:00",
            "",
            "## Files",
            "",
            "| Path | KIND | Owner Task | PURPOSE |",
            "| --- | --- | --- | --- |",
            "| src/shared/Catalog/Enemies/Slime.luau | catalog | t-cat | Basic slime enemy. |",
            "| src/shared/Config/Shop.luau | values | t-cfg | Shop pricing settings. |",
            "| src/shared/Variants/Dash.luau | variant | t-var | Dash attack variant. |",
            "",
            "## Folders",
            "",
            "| Folder | Owner Task | Modules | Requires |",
            "| --- | --- | --- | --- |",
            "| src/shared/Catalog/Enemies | t-cat | Slime | none |",
            "| src/shared/Config | t-cfg | Shop | none |",
            "| src/shared/Variants | t-var | Dash | none |",
            "",
            "Requires lists the names a file in the folder reaches with WaitForChild, catalog children included.",
            "",
            "## Config Names",
            "",
            "- COST (src/shared/Config/Shop.luau): src/shared/Catalog/Enemies/Slime.luau",
            "",
            "## Catalogs",
            "",
            "- Enemies (src/shared/Catalog/Enemies): 1 entries",
            "",
            "## Variants",
            "",
            "- Dash.luau: Dash attack variant.",
            "",
            "## Tests",
            "",
            "none",
            "",
            "## Files without a valid header",
            "",
            "- src/shared/Broken.luau",
            "",
        ])
        expected_cg = "\n".join([
            "# Change Guide",
            "",
            "## t-cfg",
            "",
            "- **src/shared/Config/Shop.luau**",
            "  - HOW TO CHANGE: Edit COST to tune price.",
            "",
            "## t-cat",
            "",
            "- **src/shared/Catalog/Enemies/Slime.luau**",
            "  - HOW TO CHANGE: Edit hp field.",
            "  - HOW TO ADD: Copy file with a new id.",
            "",
            "## t-var",
            "",
            "- **src/shared/Variants/Dash.luau**",
            "  - HOW TO CHANGE: Edit dash speed logic.",
            "",
            "## Four levels of change",
            "",
            "1. Values: edit a file in the Config folder.",
            "2. Content: add or edit one file in a catalog folder.",
            "3. Variants: add or edit one file in the Variants folder.",
            "4. Core: change a core script.",
            "",
        ])
        self.assertEqual(map_p.read_text(encoding="utf-8"), expected_map)
        self.assertEqual(cg_p.read_text(encoding="utf-8"), expected_cg)

        # --guides flag runs without calling models
        self.write_cfg_tasks([{"id": "t-cfg", "title": "c", "description": "d",
                               "outputs": ["src/shared/Config/Shop.luau"], "depends_on": []}])
        r = self.run_orch("--guides")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("MAP.md", r.stdout)

    # Section 8: Report fields and ERROR/WARNING summary
    def test_report_includes_template_checks_and_first_five_warnings(self):
        body = "\n".join(f"local v{i} = {10 + i}" for i in range(6)) + "\n"
        reply = (
            "=== FILE: src/shared/Core.luau ===\n"
            + make_file("src/shared/Core.luau", "t1", "core", body=body)
            + "=== END FILE ===\n=== SUMMARY ===\ndone\n=== END SUMMARY ==="
        )
        self.mock.script("a", ok(text=reply))
        self.write_cfg_tasks([{"id": "t1", "title": "t1", "description": "d",
                               "outputs": ["src/shared/Core.luau"], "depends_on": []}])
        r = self.run_orch()
        self.assertEqual(r.returncode, 0, r.stderr + r.stdout)
        rep = (self.dir / "reports" / "latest.md").read_text(encoding="utf-8")
        self.assertIn("Template checks summary: 0 ERROR(s), 7 WARNING(s).", rep)
        self.assertIn("- header check: pass", rep)
        self.assertIn("- config check: skipped: Config not yet written", rep)
        self.assertIn("- literal warnings: 6", rep)
        # contract_status is prefixed with the contract file now that phase slices are checked too
        self.assertRegex(rep, r"- check_contract_modules: \S*CONTRACT\.md: WARNING: skipped \(no Modules section\)")
        self.assertEqual(rep.count("literal warning: src/shared/Core.luau:"), 5)
        self.assertTrue((self.dir / "docs" / "MAP.md").exists())


# Item 14 (Addendum): --force-build
    def test_force_build_flag_and_missing_line_cases(self):
        build_path = "studio/build/WorldBuild.luau"
        build_task = {
            "id": "wb", "title": "wb", "description": "build",
            "outputs": [build_path], "depends_on": [],
            "studio_exec": {"script": build_path},
        }
        (self.dir / "capture_exec.py").write_text(
            "import json, pathlib, sys\n"
            "script_arg = sys.argv[2]\n"
            "p = pathlib.Path(script_arg)\n"
            "rec = {'script_arg': script_arg, 'text': p.read_text(encoding='utf-8')}\n"
            "pathlib.Path('captured.json').write_text(json.dumps(rec), encoding='utf-8')\n"
            "print('BUILD_OK')\n",
            encoding="utf-8",
        )
        cfg = {
            "default_model": "a",
            "max_attempts": 2,
            "models": {"a": {"base_url": self.mock.url("a"), "model": "model-a", "api_key_env": "TEST_KEY"}},
            "studio_exec": {"command": [sys.executable, "capture_exec.py", "{task_id}", "{script}"], "timeout": 60},
        }
        (self.dir / "pipeline.config.json").write_text(json.dumps(cfg), encoding="utf-8")
        (self.dir / "spec" / "tasks.json").write_text(json.dumps({"tasks": [build_task]}), encoding="utf-8")

        good_body = "-- comment before code\nlocal FORCE_REBUILD = false\nprint('BUILD_OK')\n"
        good_reply = (
            f"=== FILE: {build_path} ===\n"
            + make_file(build_path, "wb", "build", body=good_body)
            + "=== END FILE ===\n=== SUMMARY ===\nbuilt\n=== END SUMMARY ==="
        )
        no_line_reply = (
            f"=== FILE: {build_path} ===\n"
            + make_file(build_path, "wb", "build", body="print('BUILD_OK')\n")
            + "=== END FILE ===\n=== SUMMARY ===\nmissing line\n=== END SUMMARY ==="
        )

        # 1) Flag set: temp file has true, file on disk unchanged, temp file deleted, report mentions forced rebuild
        self.mock.script("a", ok(text=good_reply))
        r1 = self.run_orch("--force-build")
        self.assertEqual(r1.returncode, 0, r1.stderr + r1.stdout)
        rec1 = json.loads((self.dir / "captured.json").read_text(encoding="utf-8"))
        self.assertIn("local FORCE_REBUILD = true", rec1["text"])
        self.assertNotIn("local FORCE_REBUILD = false", rec1["text"])
        self.assertNotEqual(rec1["script_arg"], build_path)
        self.assertFalse((self.dir / rec1["script_arg"]).exists())
        disk_txt = (self.dir / build_path).read_text(encoding="utf-8")
        self.assertIn("local FORCE_REBUILD = false", disk_txt)
        self.assertNotIn("local FORCE_REBUILD = true", disk_txt)
        rep1 = (self.dir / "reports" / "latest.md").read_text(encoding="utf-8")
        self.assertIn("Forced rebuild: used (wb)", rep1)
        self.assertIn("- forced rebuild: yes", rep1)

        # 2) Flag not set: text sent unchanged
        (self.dir / "captured.json").unlink()
        self.mock.script("a", ok(text=good_reply))
        r2 = self.run_orch("--force")
        self.assertEqual(r2.returncode, 0, r2.stderr + r2.stdout)
        rec2 = json.loads((self.dir / "captured.json").read_text(encoding="utf-8"))
        self.assertEqual(rec2["script_arg"], build_path)
        self.assertIn("local FORCE_REBUILD = false", rec2["text"])
        self.assertNotIn("local FORCE_REBUILD = true", rec2["text"])
        rep2 = (self.dir / "reports" / "latest.md").read_text(encoding="utf-8")
        self.assertNotIn("Forced rebuild: used", rep2)

        # 3) Line missing at file check: ERROR + retry succeeds
        (self.dir / "captured.json").unlink()
        self.mock.script("a", ok(text=no_line_reply), ok(text=good_reply))
        r3 = self.run_orch("--force")
        self.assertEqual(r3.returncode, 0, r3.stderr + r3.stdout)
        self.assertEqual(self.mock.calls["a"], 4)
        self.assertTrue((self.dir / "captured.json").exists())

        # 4) Line missing with flag set (hand-edited file at exec_step): needs_review, nothing sent
        (self.dir / "captured.json").unlink()
        (self.dir / build_path).write_text(
            make_file(build_path, "wb", "build", body="print('BUILD_OK')\n"), encoding="utf-8"
        )
        res = {"notes": []}
        outcome = self.mod.exec_step(build_task, cfg, self.dir / "reports", 1, res, force_build=True)
        self.assertEqual(outcome, "stop")
        self.assertEqual(res["status"], "needs_review")
        self.assertIn(build_path, res["errors"][0])
        self.assertFalse((self.dir / "captured.json").exists())


# Item 15 (Addendum): Config field pattern with optional single-identifier prefix
    def test_config_field_pattern_item15(self):
        cfg_dir = self.dir / "src" / "shared" / "Config"
        cfg_dir.mkdir(parents=True)
        (cfg_dir / "Shared.luau").write_text(
            make_file(
                "src/shared/Config/Shared.luau", "cfg", "values",
                body=(
                    "local Shared = {}\n"
                    "PLAIN_FIELD = 1\n"
                    "\tINDENTED_FIELD = 1\n"
                    "Shared.PREFIXED_FIELD = 1\n"
                    "local x = 1\n"
                    "Config[name] = value\n"
                    "A.b.TWO_DOTS = 1\n"
                    "x == 1\n"
                    "return Shared\n"
                ),
            ),
            encoding="utf-8",
        )
        fields, load_errs, exists = self.mod.load_config_fields(self.dir)
        self.assertTrue(exists)
        self.assertEqual(load_errs, [])
        self.assertIn("PLAIN_FIELD", fields)
        self.assertIn("INDENTED_FIELD", fields)
        self.assertIn("PREFIXED_FIELD", fields)
        for bad in ("x", "Config", "A", "TWO_DOTS", "name", "value"):
            self.assertNotIn(bad, fields)

        tasks = [{"id": "cfg", "outputs": ["src/shared/Config/Shared.luau"]},
                 {"id": "core", "outputs": ["src/server/Main.server.luau"]}]
        good_core = make_file(
            "src/server/Main.server.luau", "core", "core",
            values="PLAIN_FIELD, INDENTED_FIELD, PREFIXED_FIELD",
            body="local a = Config.PLAIN_FIELD + Config.INDENTED_FIELD + Config.PREFIXED_FIELD\n",
        )
        hdrs_ok, _ = self.mod.check_headers({"src/server/Main.server.luau": good_core}, expected_owner="core")
        self.assertEqual(
            self.mod.check_config_references(
                {"src/server/Main.server.luau": good_core}, hdrs_ok, tasks, {"cfg": "ok"}, root=self.dir
            ),
            ("pass", []),
        )

        bad_core = make_file(
            "src/server/Main.server.luau", "core", "core",
            body="local b = Config.TWO_DOTS + Config.MISSING_FIELD\n",
        )
        hdrs_bad, _ = self.mod.check_headers({"src/server/Main.server.luau": bad_core}, expected_owner="core")
        st_err, errs_bad = self.mod.check_config_references(
            {"src/server/Main.server.luau": bad_core}, hdrs_bad, tasks, {"cfg": "ok"}, root=self.dir
        )
        self.assertTrue(st_err.startswith("ERROR"))
        self.assertEqual(len(errs_bad), 2)


# Item 16.1: Slash in child name
    def test_child_slash_check_item16_1(self):
        good_code = (
            '-- obj:WaitForChild("a/b")\n'
            'local s = \'FindFirstChild("a/b")\'\n'
            'local a = game:GetService("ReplicatedStorage"):WaitForChild("Shared"):WaitForChild("Config")\n'
            'local b = a:FindFirstChild("Sub", true)\n'
            'return {}\n'
        )
        self.assertEqual(self.mod.check_child_name_slashes({"src/shared/Ok.luau": good_code}), [])

        bad_code = (
            'local a = game:WaitForChild("Catalog/Enemies")\n'
            'local b = game:FindFirstChild(\'A/B\')\n'
            'local c = game:FindFirstDescendant("X/Y")\n'
        )
        errs = self.mod.check_child_name_slashes({"studio/build/Bad.luau": bad_code})
        self.assertEqual(len(errs), 3)
        for line_no, err in zip((1, 2, 3), errs):
            self.assertIn(f"studio/build/Bad.luau:{line_no}:", err)
            self.assertIn("child names cannot contain a slash; use chained WaitForChild calls", err)

        bad_reply = (
            "=== FILE: src/shared/Mod.luau ===\n"
            + make_file("src/shared/Mod.luau", "t1", "core", body='local x = script:WaitForChild("Sub/Mod")\nreturn {}\n')
            + "=== END FILE ===\n=== SUMMARY ===\nbad\n=== END SUMMARY ==="
        )
        good_reply = (
            "=== FILE: src/shared/Mod.luau ===\n"
            + make_file("src/shared/Mod.luau", "t1", "core", body='local x = script:WaitForChild("Sub"):WaitForChild("Mod")\nreturn {}\n')
            + "=== END FILE ===\n=== SUMMARY ===\nfixed\n=== END SUMMARY ==="
        )
        self.mock.script("a", ok(text=bad_reply), ok(text=good_reply))
        self.write_cfg_tasks([{"id": "t1", "title": "t1", "description": "d",
                               "outputs": ["src/shared/Mod.luau"], "depends_on": []}])
        cfg = json.loads((self.dir / "pipeline.config.json").read_text(encoding="utf-8"))
        cfg["max_attempts"] = 2
        (self.dir / "pipeline.config.json").write_text(json.dumps(cfg), encoding="utf-8")
        r = self.run_orch()
        self.assertEqual(r.returncode, 0, r.stderr + r.stdout)
        self.assertEqual(self.mock.calls["a"], 2)

    # Item 16.2: init.luau must have KIND core
    def test_init_luau_kind_core_item16_2(self):
        good_init = make_file("src/shared/Config/init.luau", "t1", "core")
        _, errs_ok = self.mod.check_headers({"src/shared/Config/init.luau": good_init}, expected_owner="t1")
        self.assertEqual(errs_ok, [])

        bad_init = make_file("src/shared/Catalog/Enemies/init.luau", "t1", "catalog")
        _, errs_bad = self.mod.check_headers({"src/shared/Catalog/Enemies/init.luau": bad_init}, expected_owner="t1")
        self.assertEqual(len(errs_bad), 1)
        self.assertIn("init.luau must have KIND 'core'", errs_bad[0])

    # Item 16.3: VALUES USED matches Config.NAME usage
    def test_pipeline_header_generation_and_replacement(self):
        self.assertEqual(self.mod.infer_kind("src/shared/Config/init.luau"), "core")
        self.assertEqual(self.mod.infer_kind("src/shared/Config/Arena.luau"), "values")
        self.assertEqual(self.mod.infer_kind("src/shared/Catalog/Enemies/Chaser.luau"), "catalog")
        self.assertEqual(self.mod.infer_kind("src/shared/Variants/Chase.luau"), "variant")
        self.assertEqual(self.mod.infer_kind("src/server/tests/WaveTest.server.luau"), "test")
        self.assertEqual(self.mod.infer_kind("studio/build/World.luau"), "build")
        self.assertEqual(self.mod.infer_kind("src/client/WaveHud.client.luau"), "core")

        summary = (
            "PURPOSE: Displays wave status.\n"
            "HOW TO CHANGE: Edit Config values.\n"
            "HOW TO ADD: Add new states in Config.\n"
        )
        raw_code = (
            "--!strict\n"
            'local Config = require(Shared:WaitForChild("Config"))\n'
            'local Waves = require(Shared:WaitForChild("Catalog"):WaitForChild("Waves"))\n'
            "return Config.MAX_WAVES\n"
        )
        generated = self.mod.apply_generated_header(
            "src/client/WaveHud.client.luau", raw_code, "wave-hud", summary
        )
        hdr, errs = self.mod.parse_header(
            generated, expected_path="src/client/WaveHud.client.luau", expected_owner="wave-hud"
        )
        self.assertEqual(errs, [])
        self.assertEqual(hdr["KIND"], "core")
        self.assertEqual(hdr["USES"], "Config, Catalog/Waves")
        self.assertEqual(hdr["VALUES USED"], "MAX_WAVES")
        self.assertEqual(hdr["PURPOSE"], "Displays wave status.")
        self.assertEqual(hdr["HOW TO CHANGE"], "Edit Config values.")
        self.assertEqual(hdr["HOW TO ADD"], "Add new states in Config.")

        # Replacing an existing worker-written header must not create a second header
        with_old_hdr = make_file(
            "src/client/WaveHud.client.luau", "wrong-task", "variant",
            purpose="Old purpose", uses="OldMod", values="OLD_VAL",
            body='local Config = require(Shared:WaitForChild("Config"))\nreturn Config.MAX_WAVES\n',
        )
        replaced = self.mod.apply_generated_header(
            "src/client/WaveHud.client.luau", with_old_hdr, "wave-hud", summary
        )
        self.assertEqual(replaced.count("--[["), 1)
        hdr2, errs2 = self.mod.parse_header(
            replaced, expected_path="src/client/WaveHud.client.luau", expected_owner="wave-hud"
        )
        self.assertEqual(errs2, [])
        self.assertEqual(hdr2["PURPOSE"], "Displays wave status.")
        self.assertEqual(hdr2["VALUES USED"], "MAX_WAVES")

        # run_template_checks does not fail on a missing header (6.1 removed), but the report
        # must print what the header check actually found, not a fixed word
        tc = self.mod.run_template_checks(
            {"src/shared/Core.luau": "--!strict\nreturn {}\n"}, [], {}, root=self.dir
        )
        self.assertTrue(tc["header_check"].startswith("fail"), tc["header_check"])
        self.assertEqual(tc["errors"], [])

        good_header = make_file("src/shared/Core.luau", "t1", "core")
        tc_ok = self.mod.run_template_checks(
            {"src/shared/Core.luau": good_header}, [], {}, root=self.dir, expected_owner="t1"
        )
        self.assertEqual(tc_ok["header_check"], "pass")
        self.assertEqual(tc_ok["errors"], [])
        self.assertIn("src/shared/Core.luau", tc_ok["headers"])

    # Item 16.4: MAP.md catalog count excludes init.luau
    def test_map_catalog_count_excludes_init_item16_4(self):
        en_dir = self.dir / "src" / "shared" / "Catalog" / "Enemies"
        it_dir = self.dir / "src" / "shared" / "Catalog" / "Items"
        en_dir.mkdir(parents=True)
        it_dir.mkdir(parents=True)

        (en_dir / "init.luau").write_text(make_file("src/shared/Catalog/Enemies/init.luau", "t1", "core"), encoding="utf-8")
        (en_dir / "Slime.luau").write_text(make_file("src/shared/Catalog/Enemies/Slime.luau", "t1", "catalog"), encoding="utf-8")
        (en_dir / "Orc.luau").write_text(make_file("src/shared/Catalog/Enemies/Orc.luau", "t1", "catalog"), encoding="utf-8")

        # Invalid init.luau (wrong KIND: catalog) is not counted and goes to invalid-header section
        (it_dir / "init.luau").write_text(make_file("src/shared/Catalog/Items/init.luau", "t1", "catalog"), encoding="utf-8")
        (it_dir / "Potion.luau").write_text(make_file("src/shared/Catalog/Items/Potion.luau", "t1", "catalog"), encoding="utf-8")

        map_p, _ = self.mod.generate_guides(self.dir, tasks=[{"id": "t1"}], timestamp="2026-11-22 12:00:00")
        map_txt = map_p.read_text(encoding="utf-8")
        self.assertIn("- Enemies (src/shared/Catalog/Enemies): 2 entries", map_txt)
        self.assertIn("- Items (src/shared/Catalog/Items): 1 entries", map_txt)
        self.assertIn("- src/shared/Catalog/Items/init.luau", map_txt.split("## Files without a valid header")[1])


# Item 17.1: Playtest log scan (own errors retry, ContentId warning passes, harmless Stack Begin ignored)
    def test_playtest_log_scan_item17_1(self):
        (self.dir / "fake_pt.py").write_text(
            "import pathlib, sys\n"
            f"p = pathlib.Path('pt_idx.txt')\n"
            "n = int(p.read_text()) if p.exists() else 0\n"
            "p.write_text(str(n + 1))\n"
            "logs = [\n"
            "  '12:00:01.000  PIPELINE_PASS: works\\n'\n"
            "  '12:00:01.100  Infinite yield possible on Workspace:WaitForChild(\"Nope\")\\n'\n"
            "  '12:00:01.101  Stack Begin\\n'\n"
            "  '12:00:01.102  Script \\'ServerScriptService.Server.Svc\\', Line 5\\n'\n"
            "  '12:00:01.103  Stack End\\n'\n"
            "  '12:00:01.200  ContentId: rbxassetid://9 failed due to 404\\n'\n"
            "  '12:00:01.300  PIPELINE_DONE\\n',\n"
            "  '12:00:02.000  Hello info line\\n'\n"
            "  '12:00:02.001  Stack Begin\\n'\n"
            "  '12:00:02.002  Script \\'ServerScriptService.Server.Svc\\', Line 9\\n'\n"
            "  '12:00:02.003  Stack End\\n'\n"
            "  '12:00:02.100  PIPELINE_PASS: works\\n'\n"
            "  '12:00:02.200  ContentId: rbxassetid://10 failed due to timeout\\n'\n"
            "  '12:00:02.300  PIPELINE_DONE\\n',\n"
            "]\n"
            "sys.stdout.write(logs[min(n, len(logs) - 1)])\n",
            encoding="utf-8",
        )
        cfg = {
            "default_model": "a", "max_attempts": 2,
            "models": {"a": {"base_url": self.mock.url("a"), "model": "model-a", "api_key_env": "TEST_KEY"}},
            "playtest": {"command": [sys.executable, "fake_pt.py"], "timeout": 60},
        }
        task = {
            "id": "svc", "title": "svc", "description": "d",
            "outputs": ["src/server/Svc.server.luau", "src/server/tests/SvcTest.server.luau"],
            "depends_on": [], "playtest": {"tests": ["works"]},
        }
        (self.dir / "pipeline.config.json").write_text(json.dumps(cfg), encoding="utf-8")
        (self.dir / "spec" / "tasks.json").write_text(json.dumps({"tasks": [task]}), encoding="utf-8")

        r = self.run_orch()
        self.assertEqual(r.returncode, 0, r.stderr + r.stdout)
        self.assertEqual(self.mock.calls["a"], 2)
        st = json.loads((self.dir / "reports" / "state.json").read_text(encoding="utf-8"))
        self.assertEqual(st, {"svc": "ok"})
        rep = (self.dir / "reports" / "latest.md").read_text(encoding="utf-8")
        self.assertIn("- playtest log scan: WARNING (1)", rep)
        self.assertIn("ContentId: rbxassetid://10 failed due to timeout", rep)

        # Direct unit check for is not a valid member of + runtime error Stack Begin + unmapped owner fallback
        sample = (
            "12:00:00.100  PIPELINE_PASS: ok\n"
            "12:00:00.200  Foo is not a valid member of Folder\n"
            "12:00:00.300  ServerScriptService.Server.Missing:4: attempt to index nil\n"
            "12:00:00.301  Stack Begin\n"
            "12:00:00.302  Script 'ServerScriptService.Server.Missing', Line 4\n"
            "12:00:00.303  Stack End\n"
        )
        errs_map, warns = self.mod.scan_playtest_log(sample, [task], "svc")
        self.assertEqual(warns, [])
        self.assertIn("svc", errs_map)
        self.assertEqual(len(errs_map["svc"]), 5)

    # Item A1: blame is reporting only, needs an explicit file/entry shape and exactly one owner
    def test_attribute_failure_item_a1(self):
        tasks = [
            {"id": "world-build-v2", "outputs": ["studio/build/WorldBuild.luau",
                                                   "src/server/tests/WorldTest.server.luau"]},
            {"id": "catalog-weapons", "outputs": ["src/shared/Catalog/Weapons/init.luau",
                                                    "src/shared/Catalog/Weapons/Whirl.luau",
                                                    "src/shared/Catalog/Weapons/Sword.luau"]},
            {"id": "weapon-combat", "outputs": ["src/server/CombatService.server.luau"],
             "playtest": {"tests": ["whirl-hits-right-before-left"]}},
        ]
        fail_line = (
            "12:00:01.000  PIPELINE_FAIL: world-weapon-models-valid: bounding box 12.000000 "
            "exceeds WEAPON_MAX_LENGTH 8.000000 on Whirl  -  Server - WorldTest:426"
        )
        self.assertEqual(self.mod.attribute_failure(fail_line, tasks, "world-build-v2"),
                         ("catalog-weapons", "on Whirl"))

        # Free text without the marker shape is never matched, even when it names the entry.
        self.assertIsNone(self.mod.attribute_failure(
            "the Whirl model looks too long", tasks, "world-build-v2"))
        # A task is never blamed for its own files.
        self.assertIsNone(self.mod.attribute_failure(
            "check: src/server/tests/WorldTest.server.luau:1: bad", tasks, "world-build-v2"))
        # Two different owners is ambiguous, so nothing is blamed.
        self.assertIsNone(self.mod.attribute_failure(
            "PIPELINE_FAIL: x: broke on Whirl and src/server/CombatService.server.luau",
            tasks, "world-build-v2"))
        # An explicit path owned by another task resolves through the path table.
        self.assertEqual(
            self.mod.attribute_failure(
                "config check: src/shared/Catalog/Weapons/Sword.luau:2: missing",
                tasks, "world-build-v2"),
            ("catalog-weapons", "src/shared/Catalog/Weapons/Sword.luau"))
        # A declared playtest name is not an entry id.
        tasks_with_score = tasks + [
            {"id": "catalog-score", "outputs": ["src/shared/Catalog/Score.luau"]},
            {"id": "score-hud", "outputs": ["src/client/ScoreHud.client.luau"],
             "playtest": {"tests": ["score"]}},
        ]
        self.assertIsNone(self.mod.attribute_failure(
            "PIPELINE_FAIL: score: dropped on score crash", tasks_with_score, "score-hud"))

    # Item A2: blame becomes one guarded re-queue, never a chain or a loop
    def test_requeue_owner_guards_item_a2(self):
        r = {"id": "builder", "status": "needs_review",
             "blame": {"owner": "catalog", "evidence": "on Whirl", "stage": "playtest"}}
        self.assertEqual(self.mod.requeue_owner(r, {}, set(), set(), {}),
                         ("catalog", "on Whirl"))
        # The owner is still running: wait for it instead of restarting it under itself.
        self.assertIsNone(self.mod.requeue_owner(r, {}, {"catalog"}, set(), {}))
        # One re-queue per owner per run.
        self.assertIsNone(self.mod.requeue_owner(r, {}, set(), {"catalog"}, {}))
        # A task is retried at most once.
        self.assertIsNone(self.mod.requeue_owner(r, {}, set(), set(), {"builder": 1}))
        # No chains: the owner already blames this task.
        self.assertIsNone(self.mod.requeue_owner(
            r, {"catalog": {"id": "catalog", "status": "needs_review",
                            "blame": {"owner": "builder"}}}, set(), set(), {}))
        # Nothing to re-queue without blame, on self-blame, or when the task passed.
        self.assertIsNone(self.mod.requeue_owner({"id": "x"}, {}, set(), set(), {}))
        self.assertIsNone(self.mod.requeue_owner(
            {"id": "x", "blame": {"owner": "x"}}, {}, set(), set(), {}))
        self.assertIsNone(self.mod.requeue_owner(
            {"id": "x", "status": "ok", "blame": {"owner": "y"}}, {}, set(), set(), {}))

    # Item A2: the scheduler re-runs the blamed owner, then retries the failed task once
    def test_requeue_owner_reruns_owner_once_item_a2(self):
        (self.dir / "fake_pt.py").write_text(
            "import pathlib, sys\n"
            "p = pathlib.Path('pt_a2.txt')\n"
            "n = int(p.read_text()) if p.exists() else 0\n"
            "p.write_text(str(n + 1))\n"
            "if n == 0:\n"
            "    sys.stdout.write('12:00:01.000  PIPELINE_FAIL: checkb: broken on A\\n')\n"
            "else:\n"
            "    sys.stdout.write('12:00:01.000  PIPELINE_PASS: checkb\\n')\n"
            "sys.stdout.write('12:00:01.100  PIPELINE_DONE\\n')\n",
            encoding="utf-8",
        )
        tasks = [
            {"id": "a", "title": "a", "description": "d",
             "outputs": ["src/shared/A.luau"], "depends_on": []},
            {"id": "b", "title": "b", "description": "d",
             "outputs": ["src/server/B.server.luau"], "depends_on": ["a"],
             "playtest": {"tests": ["checkb"]}},
        ]
        cfg = {
            "default_model": "a", "max_attempts": 1, "max_parallel": 1,
            "models": {"a": {"base_url": self.mock.url("a"), "model": "model-a",
                             "api_key_env": "TEST_KEY"}},
            "playtest": {"command": [sys.executable, "fake_pt.py"], "timeout": 60},
        }
        (self.dir / "pipeline.config.json").write_text(json.dumps(cfg), encoding="utf-8")
        (self.dir / "spec" / "tasks.json").write_text(json.dumps({"tasks": tasks}), encoding="utf-8")

        r = self.run_orch()
        self.assertEqual(r.returncode, 0, r.stderr + r.stdout)
        st = json.loads((self.dir / "reports" / "state.json").read_text(encoding="utf-8"))
        self.assertEqual(st.get("a"), "ok")
        self.assertEqual(st.get("b"), "ok")
        # 2 runs of a + 2 runs of b: the owner re-ran, the failed task retried once.
        self.assertEqual(self.mock.calls["a"], 4, r.stdout)
        self.assertIn("re-queueing a", r.stdout)
        rep = (self.dir / "reports" / "latest.md").read_text(encoding="utf-8")
        self.assertIn("Owner re-queued, dependents not re-verified: b -> a (on A)", rep)

    # Item B1: a Config name may not fall back to a literal
    def test_config_or_literal_ban_item_b1(self):
        src = (
            'local n = Config.ENEMY_MODELS_FOLDER_NAME or "EnemyModels"\n'
            "local k = Config.SCORE_PER_KILL or 5\n"
            "local d = Config.DEBUG or true\n"
            "local z = Config.SPAWN_TAG or nil\n"
            "local m = Config.MARGIN or -1\n"
            "local ok1 = Config.STARTING_WEAPONS or {}\n"
            "local ok2 = Config.MODE or defaultMode\n"
            "local ok3 = Config.A or Config.B\n"
            "local ok4 = Config.PLAIN\n"
            "-- Config.COMMENTED or 5\n"
        )
        files = {"src/shared/EnemyFactory.luau": src}
        errs = self.mod.check_config_or_literals(files)
        self.assertEqual(len(errs), 5, errs)
        self.assertTrue(errs[0].startswith(
            "config check: src/shared/EnemyFactory.luau:1: Config.ENEMY_MODELS_FOLDER_NAME"), errs[0])
        self.assertIn('"EnemyModels"', errs[0])
        self.assertIn("declare ENEMY_MODELS_FOLDER_NAME in Config", errs[0])
        joined = "\n".join(errs)
        for name in ("SCORE_PER_KILL", "DEBUG", "SPAWN_TAG", "MARGIN"):
            self.assertIn(f"Config.{name} falls back", joined)
        self.assertNotIn("STARTING_WEAPONS", joined)
        self.assertNotIn("COMMENTED", joined)
        # The per-task checks fail the task that writes such a file, naming the field.
        res = self.mod.run_template_checks(files, [], {})
        self.assertTrue(any("Config.SCORE_PER_KILL" in e for e in res["errors"]), res["errors"])
        # A file already on disk is reported by the startup scan.
        (self.dir / "src" / "shared").mkdir(parents=True, exist_ok=True)
        (self.dir / "src" / "shared" / "Bad.luau").write_text(src, encoding="utf-8", newline="")
        hits = self.mod.scan_config_or_literals(self.dir)
        self.assertTrue(any(h.startswith("config check: src/shared/Bad.luau:1: Config.") for h in hits), hits)

    # Item C: an opt-in '## Limits' row measures catalog entries in Python
    def test_catalog_limits_item_c(self):
        whirl = (
            "return {\n  look = {\n    parts = {\n"
            "      { size = { 0.5, 0.5, 8 }, offset = { 0, 0, 0 }, rotation = { 0, 0, 0 }, hit = true },\n"
            "      { size = { 0.5, 0.5, 4 }, offset = { 0, 0, -6 }, rotation = { 0, 180, 0 } },\n"
            "    },\n  },\n}\n"
        )
        sword = (
            "return {\n  look = {\n    parts = {\n"
            "      { size = { 0.5, 0.5, 8 }, offset = { 0, 0, 0 }, rotation = { 0, 0, 0 } },\n"
            "      { size = { 2, 0.5, 0.5 }, offset = { -1, 0, 0 } },\n"
            "      { size = { 0.5, 0.5, 1.5 }, offset = { 0, 0, -2 } },\n"
            "      { size = { 0.5, 0.5, 0.5 }, offset = { 0, 0, -3.5 } },\n"
            "    },\n  },\n}\n"
        )
        # Fixed cases: the blade plus the counterweight behind the grip is 12 studs long.
        self.assertEqual(self.mod.catalog_look_extent(whirl)[0][2], 12)
        self.assertEqual(self.mod.catalog_look_extent(sword)[0][2], 8)
        # A part off the axes is not guessed: the entry is reported instead.
        tilted = whirl.replace("{ 0, 180, 0 }", "{ 0, 45, 0 }")
        ext, why = self.mod.catalog_look_extent(tilted)
        self.assertIsNone(ext)
        self.assertIn("45", why)
        (self.dir / "src" / "shared" / "Config").mkdir(parents=True, exist_ok=True)
        (self.dir / "src" / "shared" / "Config" / "Combat.luau").write_text(
            "local WEAPON_MAX_LENGTH: number = 8 -- EDIT: longest weapon, studs\n"
            "local Combat = {}\nCombat.WEAPON_MAX_LENGTH = WEAPON_MAX_LENGTH\n"
            "return Combat\n", encoding="utf-8")
        (self.dir / "src" / "shared" / "Config" / "init.luau").write_text(
            "local Config = {}\nreturn Config\n", encoding="utf-8")
        contract = ("# CONTRACT\n\n## Limits\n\n| Catalog | Measure | Limit |\n"
                    "| --- | --- | --- |\n| Weapons | extent:z | Config.WEAPON_MAX_LENGTH |\n")
        files = {"src/shared/Catalog/Weapons/Whirl.luau": whirl,
                 "src/shared/Catalog/Weapons/Sword.luau": sword}
        errs, warns = self.mod.check_catalog_limits(files, contract, root=self.dir)
        self.assertEqual(len(errs), 1, (errs, warns))
        self.assertIn("Whirl.luau: extent along z is 12", errs[0])
        self.assertIn("Config.WEAPON_MAX_LENGTH = 8", errs[0])
        self.assertEqual(warns, [])
        # Without a Limits table the whole check is inert.
        self.assertEqual(self.mod.check_catalog_limits(files, "# CONTRACT\n"), ([], []))
        # A row that matches no entry protects nothing, so the tree scan says so.
        errs2, _warns2 = self.mod.scan_catalog_limits(contract, self.dir)
        self.assertTrue(any("no src/shared/Catalog/Weapons/" in e for e in errs2), errs2)

    # Item B2: a task that writes catalog entries must declare a test it owns
    def test_require_data_tests_item_b2(self):
        tasks = [
            {"id": "cat", "title": "cat", "description": "d", "depends_on": [],
             "outputs": ["src/shared/Catalog/Weapons/init.luau",
                         "src/shared/Catalog/Weapons/Sword.luau"]},
            {"id": "done", "title": "d", "description": "d", "depends_on": [],
             "outputs": ["src/shared/Catalog/Waves/Wave1.luau"],
             "playtest": {"tests": ["waves-valid"]}},
        ]
        self.assertEqual(self.mod.data_test_gaps(tasks),
                         [("cat", "src/shared/Catalog/Weapons")])
        self.write_cfg_tasks(tasks)
        # Template default: a warning, and the run continues.
        r = self.run_orch("--dry-run")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("WARNING: cat writes src/shared/Catalog/Weapons", r.stdout + r.stderr)
        self.assertNotIn("done writes", r.stdout + r.stderr)
        # This project: blocking, and the message names the task and the folder.
        cfg_path = self.dir / "pipeline.config.json"
        cfg = json.loads(cfg_path.read_text(encoding="utf-8"))
        cfg["require_data_tests"] = True
        cfg_path.write_text(json.dumps(cfg), encoding="utf-8")
        r = self.run_orch("--dry-run")
        self.assertNotEqual(r.returncode, 0)
        msg = r.stdout + r.stderr
        self.assertIn("cat writes src/shared/Catalog/Weapons", msg)
        self.assertIn("require_data_tests", msg)
        self.assertNotIn("done writes", msg)

    # Item 17.2: Cross-task playtest error in src/client/ sets owner needs_review & feeds next run
    def test_cross_task_playtest_error_client_script_item17_2(self):
        (self.dir / "fake_pt.py").write_text(
            "import sys\n"
            "sys.stdout.write(\n"
            "  '12:00:01.000  PIPELINE_PASS: works\\n'\n"
            "  '12:00:01.100  Infinite yield possible on Workspace:WaitForChild(\"HudBad\")\\n'\n"
            "  '12:00:01.101  Stack Begin\\n'\n"
            "  '12:00:01.102  Script \\'Players.P1.PlayerScripts.Client.WaveHud\\', Line 8\\n'\n"
            "  '12:00:01.103  Stack End\\n'\n"
            "  '12:00:01.200  PIPELINE_DONE\\n'\n"
            ")\n",
            encoding="utf-8",
        )
        cfg = {
            "default_model": "a", "max_attempts": 1,
            "models": {"a": {"base_url": self.mock.url("a"), "model": "model-a", "api_key_env": "TEST_KEY"}},
            "playtest": {"command": [sys.executable, "fake_pt.py"], "timeout": 60},
        }
        tasks = [
            {"id": "wave-hud", "title": "hud", "description": "hud",
             "outputs": ["src/client/WaveHud.client.luau"], "depends_on": []},
            {"id": "pt", "title": "pt", "description": "pt",
             "outputs": ["src/server/tests/PtTest.server.luau"], "depends_on": ["wave-hud"],
             "playtest": {"tests": ["works"]}},
        ]
        (self.dir / "pipeline.config.json").write_text(json.dumps(cfg), encoding="utf-8")
        (self.dir / "spec" / "tasks.json").write_text(json.dumps({"tasks": tasks}), encoding="utf-8")

        r1 = self.run_orch()
        self.assertEqual(r1.returncode, 0, r1.stderr + r1.stdout)
        st1 = json.loads((self.dir / "reports" / "state.json").read_text(encoding="utf-8"))
        self.assertEqual(st1["pt"], "ok")
        self.assertEqual(st1["wave-hud"], "needs_review")
        self.assertIn("wave-hud", st1["_playtest_errors"])
        rep1 = (self.dir / "reports" / "latest.md").read_text(encoding="utf-8")
        self.assertIn("errors owned by another task: wave-hud", rep1)
        self.assertIn("## wave-hud - NEEDS_REVIEW", rep1)
        self.assertIn("Infinite yield possible on", rep1)

        # Next run of wave-hud injects stored lines as feedback and clears _playtest_errors on pass
        (self.dir / "reports" / "raw").mkdir(exist_ok=True)
        r2 = self.run_orch("--task", "wave-hud", "--force")
        self.assertEqual(r2.returncode, 0, r2.stderr + r2.stdout)
        st2 = json.loads((self.dir / "reports" / "state.json").read_text(encoding="utf-8"))
        self.assertEqual(st2["wave-hud"], "ok")
        self.assertNotIn("_playtest_errors", st2)
        sent_user = self.mock.models_seen if hasattr(self.mock, "models_seen") else None
        raw_files = sorted((self.dir / "reports").glob("*/raw/wave-hud.attempt1.txt"))
        self.assertTrue(raw_files)

        # Also verify direct prompt injection carries the stored log lines
        seen = []

        class CapturingRouter:
            pools = {}
            entries = {}

            def resolve(self, _):
                return ["a"], None

            def entry_cfg(self, _):
                return {"max_attempts": 1}

            def complete(self, _target, messages, **_kw):
                seen.append(messages[1]["content"])
                raise self.mod_err("stop")

        CapturingRouter.mod_err = self.mod.RouterError
        self.mod.run_task(
            tasks[0], {t["id"]: t for t in tasks}, CapturingRouter(), cfg, "spec", "contract",
            self.dir / "reports", tasks=tasks, state={"_playtest_errors": {"wave-hud": ["Infinite yield line"]}},
        )
        self.assertIn("Infinite yield line", seen[0])

    # End-of-run replay: a playtest judged on a half-written tree is replayed once and can pass.
    def test_reverify_replays_playtest_on_the_finished_tree(self):
        (self.dir / "fake_pt.py").write_text(
            "import pathlib, sys\n"
            "p = pathlib.Path('pt_reverify.txt')\n"
            "n = int(p.read_text()) if p.exists() else 0\n"
            "p.write_text(str(n + 1))\n"
            "if n == 0:\n"
            "    sys.stdout.write('12:00:00.000  PIPELINE_DONE\\n')\n"
            "else:\n"
            "    sys.stdout.write('12:00:00.000  PIPELINE_PASS: t1-ok\\n')\n"
            "    sys.stdout.write('12:00:00.100  PIPELINE_DONE\\n')\n",
            encoding="utf-8",
        )
        cfg = {
            "default_model": "a", "max_attempts": 1,
            "models": {"a": {"base_url": self.mock.url("a"), "model": "model-a",
                             "api_key_env": "TEST_KEY"}},
            "playtest": {"command": [sys.executable, "fake_pt.py"], "timeout": 60},
        }
        tasks = [{"id": "t1", "title": "t1", "description": "d",
                  "outputs": ["src/shared/T1.luau"], "depends_on": [],
                  "playtest": {"tests": ["t1-ok"]}}]
        (self.dir / "pipeline.config.json").write_text(json.dumps(cfg), encoding="utf-8")
        (self.dir / "spec" / "tasks.json").write_text(json.dumps({"tasks": tasks}), encoding="utf-8")
        self.mock.script("a", ok(text=(
            "=== FILE: src/shared/T1.luau ===\n"
            + make_file("src/shared/T1.luau", "t1", "core")
            + "=== END FILE ===\n=== SUMMARY ===\nok\n=== END SUMMARY ===")))
        r = self.run_orch()
        self.assertEqual(r.returncode, 0, r.stderr + r.stdout)
        st = json.loads((self.dir / "reports" / "state.json").read_text(encoding="utf-8"))
        self.assertEqual(st["t1"], "ok")
        self.assertEqual(self.mock.calls["a"], 1)
        report = (self.dir / "reports" / "latest.md").read_text(encoding="utf-8")
        self.assertIn("Re-verified after the run", report)
        self.assertIn("playtest passed: t1", report)
        self.assertIn("### t1 - OK", report)
        self.assertTrue(list((self.dir / "reports").glob("*/raw/t1.playtest2.txt")))

    # A task whose last round failed a file check is not replayed: the model must fix the files.
    def test_reverify_skips_tasks_that_failed_a_file_check(self):
        (self.dir / "fake_pt.py").write_text("import sys\nsys.stdout.write('PIPELINE_DONE\\n')\n",
                                             encoding="utf-8")
        cfg = {
            "default_model": "a", "max_attempts": 1,
            "models": {"a": {"base_url": self.mock.url("a"), "model": "model-a",
                             "api_key_env": "TEST_KEY"}},
            "playtest": {"command": [sys.executable, "fake_pt.py"], "timeout": 60},
        }
        tasks = [{"id": "t1", "title": "t1", "description": "d",
                  "outputs": ["src/shared/T1.luau"], "depends_on": [],
                  "playtest": {"tests": ["t1-ok"]}}]
        (self.dir / "pipeline.config.json").write_text(json.dumps(cfg), encoding="utf-8")
        (self.dir / "spec" / "tasks.json").write_text(json.dumps({"tasks": tasks}), encoding="utf-8")
        self.mock.script("a", ok(text="no file blocks here"))
        r = self.run_orch()
        self.assertEqual(r.returncode, 0, r.stderr + r.stdout)
        st = json.loads((self.dir / "reports" / "state.json").read_text(encoding="utf-8"))
        self.assertEqual(st["t1"], "needs_review")
        self.assertFalse(list((self.dir / "reports").glob("*/raw/t1.playtest*.txt")))
        report = (self.dir / "reports" / "latest.md").read_text(encoding="utf-8")
        self.assertNotIn("Re-verified after the run", report)

    # A cross-task mark is cleared only when the log that reported it was replayed clean.
    def test_reverify_clears_a_cross_task_mark_from_a_failed_log(self):
        (self.dir / "fake_pt.py").write_text(
            "import pathlib, sys\n"
            "p = pathlib.Path('pt_cross.txt')\n"
            "n = int(p.read_text()) if p.exists() else 0\n"
            "p.write_text(str(n + 1))\n"
            "if n == 0:\n"
            "    sys.stdout.write('12:00:00.100  Infinite yield possible on Workspace:WaitForChild(\"HudBad\")' + chr(10))\n"
            "    sys.stdout.write('12:00:00.101  Stack Begin' + chr(10))\n"
            "    sys.stdout.write(\"12:00:00.102  Script 'Players.P1.PlayerScripts.Client.Hud', Line 8\" + chr(10))\n"
            "    sys.stdout.write('12:00:00.103  Stack End' + chr(10))\n"
            "    sys.stdout.write('12:00:00.200  PIPELINE_DONE' + chr(10))\n"
            "else:\n"
            "    sys.stdout.write('12:00:00.200  PIPELINE_PASS: pt-ok' + chr(10))\n"
            "    sys.stdout.write('12:00:00.300  PIPELINE_DONE' + chr(10))\n",
            encoding="utf-8",
        )
        cfg = {
            "default_model": "a", "max_attempts": 1, "max_parallel": 1,
            "models": {"a": {"base_url": self.mock.url("a"), "model": "model-a",
                             "api_key_env": "TEST_KEY"}},
            "playtest": {"command": [sys.executable, "fake_pt.py"], "timeout": 60},
        }
        tasks = [
            {"id": "hud", "title": "hud", "description": "d",
             "outputs": ["src/client/Hud.client.luau"], "depends_on": []},
            {"id": "pt", "title": "pt", "description": "d",
             "outputs": ["src/server/tests/PtTest.server.luau"], "depends_on": ["hud"],
             "playtest": {"tests": ["pt-ok"]}},
        ]
        (self.dir / "pipeline.config.json").write_text(json.dumps(cfg), encoding="utf-8")
        (self.dir / "spec" / "tasks.json").write_text(json.dumps({"tasks": tasks}), encoding="utf-8")
        self.mock.script("a",
                         ok(text=("=== FILE: src/client/Hud.client.luau ===\n"
                                  + make_file("src/client/Hud.client.luau", "hud", "core")
                                  + "=== END FILE ===\n=== SUMMARY ===\nok\n=== END SUMMARY ===")),
                         ok(text=("=== FILE: src/server/tests/PtTest.server.luau ===\n"
                                  + make_file("src/server/tests/PtTest.server.luau", "pt", "test")
                                  + "=== END FILE ===\n=== SUMMARY ===\nok\n=== END SUMMARY ===")))
        r = self.run_orch()
        self.assertEqual(r.returncode, 0, r.stderr + r.stdout)
        st = json.loads((self.dir / "reports" / "state.json").read_text(encoding="utf-8"))
        self.assertEqual(st["pt"], "ok")
        self.assertEqual(st["hud"], "ok")
        self.assertNotIn("_playtest_errors", st)
        report = (self.dir / "reports" / "latest.md").read_text(encoding="utf-8")
        self.assertIn("cross-task mark cleared: hud", report)
        self.assertIn("### hud - OK", report)
        self.assertNotIn("NEEDS_REVIEW", report)

    # Item 17.3: init.luau GetChildren loader warning
    def test_loader_check_getchildren_item17_3(self):
        good = make_file("src/shared/Catalog/Enemies/init.luau", "t1", "core",
                         body="for _, m in script:GetChildren() do end\nreturn {}\n")
        bad = make_file("src/shared/Catalog/Enemies/init.luau", "t1", "core", body="return {}\n")
        self.assertEqual(self.mod.check_loader_init({"src/shared/Catalog/Enemies/init.luau": good}), [])
        warns = self.mod.check_loader_init({"src/shared/Catalog/Enemies/init.luau": bad})
        self.assertEqual(len(warns), 1)
        self.assertIn("index file does not discover its children; adding a file may need an edit here", warns[0])

        # Task still passes with warning counted in report
        reply = (
            "=== FILE: src/shared/Variants/init.luau ===\n"
            + make_file("src/shared/Variants/init.luau", "t1", "core", body="return {}\n")
            + "=== END FILE ===\n=== SUMMARY ===\nok\n=== END SUMMARY ==="
        )
        self.mock.script("a", ok(text=reply))
        self.write_cfg_tasks([{"id": "t1", "title": "t1", "description": "d",
                               "outputs": ["src/shared/Variants/init.luau"], "depends_on": []}])
        r = self.run_orch()
        self.assertEqual(r.returncode, 0, r.stderr + r.stdout)
        rep = (self.dir / "reports" / "latest.md").read_text(encoding="utf-8")
        self.assertIn("0 ERROR(s), 2 WARNING(s)", rep)
        self.assertIn("index file does not discover its children", rep)

    # Item 17.4: Tasks without a test line in report
    def test_tasks_without_test_report_item17_4(self):
        (self.dir / "src" / "shared" / "Variants").mkdir(parents=True)
        (self.dir / "src" / "shared" / "Config").mkdir(parents=True)
        (self.dir / "src" / "server").mkdir(parents=True)

        (self.dir / "src" / "shared" / "CoreMod.luau").write_text(
            make_file("src/shared/CoreMod.luau", "t_core", "core"), encoding="utf-8"
        )
        (self.dir / "src" / "shared" / "Variants" / "Dash.luau").write_text(
            make_file("src/shared/Variants/Dash.luau", "t_var", "variant"), encoding="utf-8"
        )
        (self.dir / "src" / "shared" / "Config" / "Shop.luau").write_text(
            make_file("src/shared/Config/Shop.luau", "t_val", "values"), encoding="utf-8"
        )
        (self.dir / "src" / "server" / "Tested.server.luau").write_text(
            make_file("src/server/Tested.server.luau", "t_tested", "core"), encoding="utf-8"
        )

        tasks = [
            {"id": "t_core", "title": "c", "description": "d", "outputs": ["src/shared/CoreMod.luau"], "depends_on": []},
            {"id": "t_var", "title": "v", "description": "d", "outputs": ["src/shared/Variants/Dash.luau"], "depends_on": []},
            {"id": "t_val", "title": "s", "description": "d", "outputs": ["src/shared/Config/Shop.luau"], "depends_on": []},
            {"id": "t_missing", "title": "m", "description": "d", "outputs": ["src/shared/Missing.luau"], "depends_on": []},
            {"id": "t_tested", "title": "t", "description": "d", "outputs": ["src/server/Tested.server.luau"],
             "depends_on": [], "playtest": {"tests": ["x"]}},
        ]
        self.write_cfg_tasks(tasks)
        # Run only t_val; report must still inspect all tasks in tasks.json
        r = self.run_orch("--task", "t_val")
        self.assertEqual(r.returncode, 0, r.stderr + r.stdout)
        rep = (self.dir / "reports" / "latest.md").read_text(encoding="utf-8")
        self.assertIn("Tasks without a test: t_core, t_var", rep)
        self.assertNotIn("t_val", rep.split("Tasks without a test:")[1].splitlines()[0])
        self.assertNotIn("t_missing", rep.split("Tasks without a test:")[1].splitlines()[0])
        self.assertNotIn("t_tested", rep.split("Tasks without a test:")[1].splitlines()[0])


# Item 18: Foundation gap & defined Config names feedback
    def test_foundation_gap_and_defined_names_hint_item18(self):
        cfg_dir = self.dir / "src" / "shared" / "Config"
        cfg_dir.mkdir(parents=True)
        (cfg_dir / "Shop.luau").write_text(
            make_file("src/shared/Config/Shop.luau", "cfg", "values",
                      body="local Shop = {\n\tGOOD_NAME = 10,\n\tOTHER = 20,\n}\nreturn Shop\n"),
            encoding="utf-8",
        )
        (self.dir / "reports").mkdir(exist_ok=True)

        def setup_tasks_and_cfg(max_attempts=3):
            cfg = {
                "default_model": "a", "max_attempts": max_attempts,
                "models": {
                    "a": {"base_url": self.mock.url("a"), "model": "model-a", "api_key_env": "TEST_KEY"},
                    "sup": {"base_url": self.mock.url("sup"), "model": "model-sup", "api_key_env": "TEST_KEY"},
                },
                "pools": {"supervisor": {"entries": ["sup"], "max_attempts": 1}},
            }
            tasks = [
                {"id": "cfg", "title": "cfg", "description": "cfg",
                 "outputs": ["src/shared/Config/Shop.luau"], "depends_on": []},
                {"id": "feat", "title": "feat", "description": "feat",
                 "outputs": ["src/shared/Feat.luau"], "depends_on": ["cfg"]},
                {"id": "dep", "title": "dep", "description": "dep",
                 "outputs": ["src/shared/Dep.luau"], "depends_on": ["feat"]},
            ]
            (self.dir / "pipeline.config.json").write_text(json.dumps(cfg), encoding="utf-8")
            (self.dir / "spec" / "tasks.json").write_text(json.dumps({"tasks": tasks}), encoding="utf-8")
            (self.dir / "reports" / "state.json").write_text(json.dumps({"cfg": "ok"}), encoding="utf-8")
            return cfg, tasks

        good_feat = (
            "=== FILE: src/shared/Feat.luau ===\n"
            + make_file("src/shared/Feat.luau", "feat", "core", values="GOOD_NAME",
                        body="return Config.GOOD_NAME\n")
            + "=== END FILE ===\n=== SUMMARY ===\nok\n=== END SUMMARY ==="
        )
        bad_feat = (
            "=== FILE: src/shared/Feat.luau ===\n"
            + make_file("src/shared/Feat.luau", "feat", "core", values="MISSING_ONE",
                        body="return Config.MISSING_ONE\n")
            + "=== END FILE ===\n=== SUMMARY ===\nbad\n=== END SUMMARY ==="
        )

        # (a) All names defined, no gap
        setup_tasks_and_cfg()
        self.mock.script("a", ok(text=good_feat))
        r_a = self.run_orch()
        self.assertEqual(r_a.returncode, 0, r_a.stderr + r_a.stdout)
        self.assertEqual(json.loads((self.dir / "reports" / "state.json").read_text())["feat"], "ok")

        # (b) Undefined name on attempt 1, fixed on attempt 2 -> no gap
        self.mock.calls.clear()
        setup_tasks_and_cfg()
        self.mock.script("a", ok(text=bad_feat), ok(text=good_feat))
        r_b = self.run_orch("--task", "feat")
        self.assertEqual(r_b.returncode, 0, r_b.stderr + r_b.stdout)
        self.assertEqual(self.mock.calls["a"], 2)
        self.assertEqual(json.loads((self.dir / "reports" / "state.json").read_text())["feat"], "ok")

        # (c) Same undefined name on attempts 1 and 2 -> foundation gap, stops after attempt 2, no supervisor, dep skipped
        self.mock.calls.clear()
        setup_tasks_and_cfg(max_attempts=3)
        self.mock.script("a", ok(text=bad_feat), ok(text=bad_feat), ok(text=good_feat))
        r_c = self.run_orch()
        self.assertEqual(r_c.returncode, 0, r_c.stderr + r_c.stdout)
        self.assertEqual(self.mock.calls["a"], 2)
        self.assertEqual(self.mock.calls.get("sup", 0), 0)
        st_c = json.loads((self.dir / "reports" / "state.json").read_text())
        self.assertEqual(st_c["feat"], "needs_review")
        self.assertNotIn("dep", st_c)
        expected_msg = (
            "foundation gap: Config does not define MISSING_ONE. "
            "Config files are owned by task cfg. "
            "Add the names to CONTRACT.md ('Config names') and rerun those tasks, then this task."
        )
        self.assertIn(expected_msg, r_c.stdout)
        self.assertIn(expected_msg, [ln for ln in r_c.stdout.splitlines() if ln.startswith("Summary:")][0])
        rep_c = (self.dir / "reports" / "latest.md").read_text(encoding="utf-8")
        self.assertIn(expected_msg, rep_c)
        self.assertIn("Foundation gaps: " + expected_msg, rep_c)

        # (d) Task that owns a Config file uses normal retry path (reaches attempt 3 and passes)
        self.mock.calls.clear()
        setup_tasks_and_cfg(max_attempts=3)
        bad_cfg = (
            "=== FILE: src/shared/Config/Shop.luau ===\n"
            + make_file("src/shared/Config/Shop.luau", "cfg", "values",
                        body="local Shop = {\n\tGOOD_NAME = 10,\n}\nlocal x = Config.TYPO\nreturn Shop\n")
            + "=== END FILE ===\n=== SUMMARY ===\nbad\n=== END SUMMARY ==="
        )
        good_cfg = (
            "=== FILE: src/shared/Config/Shop.luau ===\n"
            + make_file("src/shared/Config/Shop.luau", "cfg", "values",
                        body="local Shop = {\n\tGOOD_NAME = 10,\n}\nreturn Shop\n")
            + "=== END FILE ===\n=== SUMMARY ===\nok\n=== END SUMMARY ==="
        )
        self.mock.script("a", ok(text=bad_cfg), ok(text=bad_cfg), ok(text=good_cfg))
        r_d = self.run_orch("--task", "cfg")
        self.assertEqual(r_d.returncode, 0, r_d.stderr + r_d.stdout)
        self.assertEqual(self.mock.calls["a"], 3)
        self.assertEqual(json.loads((self.dir / "reports" / "state.json").read_text())["cfg"], "ok")

        # (e) Feedback text of 18.1 contains defined names, capped at 200
        many_fields = "\n".join(f"\tK{i:03d} = {i}," for i in range(1, 206))
        (cfg_dir / "Shop.luau").write_text(
            make_file("src/shared/Config/Shop.luau", "cfg", "values",
                      body=f"local Shop = {{\n{many_fields}\n}}\nreturn Shop\n"),
            encoding="utf-8",
        )
        seen_prompts = []

        class SpyRouter:
            pools = {}
            entries = {}

            def resolve(self, _):
                return ["a"], None

            def entry_cfg(self, _):
                return {"max_attempts": 2}

            def complete(self, _target, messages, **_kw):
                seen_prompts.append(messages[-1]["content"])
                txt = bad_feat if len(seen_prompts) == 1 else (
                    "=== FILE: src/shared/Feat.luau ===\n"
                    + make_file("src/shared/Feat.luau", "feat", "core", values="K001",
                                body="return Config.K001\n")
                    + "=== END FILE ===\n=== SUMMARY ===\nok\n=== END SUMMARY ==="
                )
                return self.mod_res(txt, "a", "model-a", 10, [])

        SpyRouter.mod_res = type("R", (), {"__init__": lambda s, t, ek, m, tk, n: s.__dict__.update(
            text=t, entry_key=ek, model=m, tokens=tk, notes=n, latency_s=0.1)})
        cfg_obj, tasks_obj = setup_tasks_and_cfg(max_attempts=2)
        orig_run_checks = self.mod.run_checks
        self.mod.run_checks = lambda _paths: ([], [])
        try:
            res_e = self.mod.run_task(
             tasks_obj[1], {t["id"]: t for t in tasks_obj}, SpyRouter(), cfg_obj, "spec", "contract",
             self.dir / "reports", tasks=tasks_obj, state={"cfg": "ok"},
            )
        finally:
         self.mod.run_checks = orig_run_checks
        self.assertEqual(res_e["status"], "ok")
        self.assertEqual(len(seen_prompts), 2)
        hint_line = [ln for ln in seen_prompts[1].splitlines() if ln.startswith("Defined Config names:")][0]
        names_listed = [x.strip() for x in hint_line.split(":", 1)[1].split(",") if x.strip()]
        self.assertEqual(len(names_listed), 200)
        self.assertIn("K001", names_listed)
        self.assertNotIn("K205", names_listed)


# Item 19: VALUES USED normalization (strip spaces and single leading Config. prefix)



if __name__ == "__main__":
    unittest.main(verbosity=2)