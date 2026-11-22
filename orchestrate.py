#!/usr/bin/env python3
"""
Roblox multi-model orchestrator (stdlib only, Python 3.9+).

Reads spec/tasks.json, sends each task (plus SPEC.md and CONTRACT.md) to the model or model pool
assigned to it through the router (router.py), writes the returned .luau files into src/, runs
Selene/StyLua/luau-analyze if installed, retries with the error text on failure, escalates to a
supervisor pool when configured, and writes a report. Independent tasks run in parallel.

Usage:
  python orchestrate.py --list
  python orchestrate.py --dry-run
  python orchestrate.py                 # run every task that is not done yet
  python orchestrate.py --task ID ...   # run only these tasks (and force re-run)
  python orchestrate.py --force         # re-run everything
  python orchestrate.py --parallel N    # max tasks at once (1 = sequential)
  python orchestrate.py --router-status # show limits, cooldowns and key status per model entry
  python orchestrate.py --review        # run holistic 1-call audit -> reports/review.md
  python orchestrate.py --fix-review    # fix Critical/Major issues in reports/review.md -> checks + playtest
  python orchestrate.py --model-stats   # show per-model pass/fail/latency stats
"""
import argparse
import json
import os
import posixpath
import re
import shutil
import subprocess
import sys
import threading
import traceback
import time
from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, wait
from datetime import datetime
from pathlib import Path

from router import Router, RouterError

ROOT = Path(__file__).resolve().parent
CONFIG_PATH = ROOT / "pipeline.config.json"
TASKS_PATH = ROOT / "spec" / "tasks.json"
SPEC_PATH = ROOT / "spec" / "SPEC.md"
CONTRACT_PATH = ROOT / "spec" / "CONTRACT.md"
REPORTS_DIR = ROOT / "reports"
STATE_PATH = REPORTS_DIR / "state.json"
ROUTER_STATE_PATH = REPORTS_DIR / "router_state.json"
MODEL_STATS_PATH = REPORTS_DIR / "model_stats.json"
REVIEW_PATH = REPORTS_DIR / "review.md"
FIX_REVIEW_PATH = REPORTS_DIR / "fix_review.md"

FILE_RE = re.compile(
    r"^[ \t]*={2,}[ \t]*FILE:[ \t]*(?P<path>[^\r\n]*?)[ \t]*(?:={2,})?[ \t]*\r?\n"
    r"(?P<body>.*?)\r?\n[ \t]*={2,}[ \t]*END FILE[ \t]*(?:={2,})?[ \t]*(?=\r?\n|\Z)", re.S | re.M)
SUMMARY_RE = re.compile(
    r"^[ \t]*={2,}[ \t]*SUMMARY[ \t]*(?:={2,})?[ \t]*\r?\n"
    r"(?P<body>.*?)\r?\n[ \t]*={2,}[ \t]*END SUMMARY[ \t]*(?:={2,})?[ \t]*(?=\r?\n|\Z)", re.S | re.M)

PASS_RE = re.compile(r"PIPELINE_PASS[ \t]*:[ \t]*(?P<name>[\w.\-]+)")
FAIL_RE = re.compile(r"PIPELINE_FAIL[ \t]*:[ \t]*(?P<name>[\w.\-]+)(?:[ \t]*:[ \t]*(?P<reason>[^\r\n]*))?")
DONE_RE = re.compile(r"PIPELINE_DONE\b")
STUDIO_SUFFIX_RE = re.compile(r"[ \t]{2}-[ \t]{2}[^\r\n]*:\d+[ \t]*$")
STUDIO_TS_RE = re.compile(r"^\d{2}:\d{2}:\d{2}(?:\.\d+)?[ \t]+")
CONSOLE_ERR_RE = re.compile(r"\b(?:error|exception|attempt to|is not a valid member|PIPELINE_FAIL)\b", re.I)
CONSOLE_TAIL_LINES = 40
CONSOLE_TAIL_CHARS = 3000
SUPERVISOR_CONTEXT_BUDGET = 40000
HEARTBEAT_S = 15.0
GENERIC_ERR_HEADERS = (
    "StyLua (syntax/parse):",
    "Selene (lint):",
    "luau-analyze (types):",
    "Playtest FAILED.",
    "Studio build FAILED.",
)

PRINT_LOCK = threading.Lock()
STUDIO_LOCK = threading.Lock()
PHASE_LOCK = threading.Lock()
ACTIVE_PHASES = {}
LAST_LOG_TIME = [time.monotonic()]

SYSTEM_RULES = """You are a Roblox Luau engineer working inside a multi-agent pipeline.
Other engineers write the other files, so you must follow the CONTRACT exactly: use the module
names, function signatures, remote names and data shapes it defines, and do not invent new
cross-file APIs. If the contract is missing something you need, say so in the SUMMARY instead
of guessing.

Code rules:
- Luau only. Start every file with --!strict. Use tabs for indentation.
- Use only real Roblox APIs. Do not use deprecated ones (wait(), spawn(), delay(), BodyVelocity
  and similar); use task.wait(), task.spawn(), task.delay(), and modern constraints.
- Respect the client/server split: server code in src/server (*.server.luau), client code in
  src/client (*.client.luau), shared modules in src/shared (*.luau). Never trust the client.
- Get shared modules with: local Shared = game:GetService("ReplicatedStorage"):WaitForChild("Shared")
- Do not create files that are not listed under REQUIRED OUTPUTS.
- Handle already-connected players on startup: iterate `Players:GetPlayers()` as well as `Players.PlayerAdded`.
- Connect `Tool.Activated` once when creating/cloning a Tool; never bind `Activated` inside `workspace.DescendantAdded`.
- Use `:WaitForChild()` / `:FindFirstChild(..., true)` safely (never assume `.Server`), guard async state across respawns/re-entry, and never start polling `while` loops inside event callbacks.
- Keep scripts data-driven: when writing a Config module, expose tunable numbers, colors, timings, and optional template names cleanly in Config; when writing game scripts, read from Config instead of hardcoding magic values.
- When a test script checks Studio-built Tools or spawned Models, add a PipelineTestMode geometry check reading any limits/tolerances from Config (if present): verify Tools have Handle, non-colliding welded parts, Grip within Config tolerance, and Models have all parts joined (WeldConstraint/Motor6D) to PrimaryPart with bounding-box size within Config limits and no overlapping/floating spawn parts.

Test scripts: a required output under src/server/tests/ is a Studio test script. The pipeline runs
it in a playtest and reads only these exact print lines, one per line, from the Studio console:
PIPELINE_PASS: <test-name>
PIPELINE_FAIL: <test-name>: <short reason>
After every test has finished (also after a failure or an error) print exactly one line:
PIPELINE_DONE
Every test script under src/server/tests/ MUST start (after services/requires) with:
if not game:GetService("Workspace"):GetAttribute("PipelineTestMode") then return end
Use the test names given in the task. Wrap each test in pcall so one error cannot stop the others,
never wait without a time limit, and print these markers only from test scripts.

Build scripts: a required output under studio/ is a Studio build script. It is NOT synced by Rojo.
The pipeline sends it unchanged to execute_luau in Edit mode (the open place, no player, no Play mode)
to create non-script instances (parts, tools, UI, tags, attributes). Rules:
- It must be safe to run twice: first destroy the instances it creates (find them by exact name), then create them again.
- Create only what the task lists, with the exact names, tags and properties given.
- Never create or edit Script, LocalScript or ModuleScript instances, never use .Source or loadstring, and never touch
  ReplicatedStorage, ServerScriptService or StarterPlayer (Rojo owns those).
- Parent new GUI to StarterGui, new tools to ServerStorage, world parts to Workspace.
- No waiting, no yielding, no network. End with: print("BUILD_OK")

Output format (nothing else outside these blocks):
=== FILE: <exact path from REQUIRED OUTPUTS> ===
<complete file contents, no markdown fences>
=== END FILE ===
(one block per required file)
=== SUMMARY ===
<3-8 lines: what you built, public functions/events exposed, assumptions, anything the
reviewer must check or any gap in the contract>
=== END SUMMARY ===
"""

FORMAT_HINT = (
    "\n\nRequired format, exactly (no markdown fences, nothing outside the blocks). Each marker is on "
    "its own line and the header line ends with ===:\n"
    "=== FILE: <exact path from REQUIRED OUTPUTS> ===\n"
    "<complete file contents>\n"
    "=== END FILE ===\n"
    "(one block per required file)\n"
    "=== SUMMARY ===\n"
    "<3-8 lines>\n"
    "=== END SUMMARY ==="
)


def log(msg):
    with PRINT_LOCK:
        LAST_LOG_TIME[0] = time.monotonic()
        print(msg, flush=True)


def set_phase(tid, phase=None):
    with PHASE_LOCK:
        if phase is None:
            ACTIVE_PHASES.pop(tid, None)
        else:
            ACTIVE_PHASES[tid] = (phase, time.monotonic())


def maybe_heartbeat(done_count=None, total_count=None):
    now = time.monotonic()
    with PRINT_LOCK:
        if now - LAST_LOG_TIME[0] < HEARTBEAT_S:
            return
    with PHASE_LOCK:
        if not ACTIVE_PHASES:
            return
        items = [f"{tid} ({ph}, {int(now - ts)}s)" for tid, (ph, ts) in sorted(ACTIVE_PHASES.items())]
    prefix = f"status {done_count}/{total_count} done" if total_count is not None else "status"
    log(f"[{prefix}] active: {', '.join(items)}")


def start_heartbeat(stop_event, done_fn=None):
    def beat():
        while not stop_event.wait(2.0):
            d, tot = done_fn() if done_fn else (None, None)
            maybe_heartbeat(d, tot)
    t = threading.Thread(target=beat, daemon=True)
    t.start()
    return t


def summarize_error(err_text, limit=2):
    picked = []
    for raw in (err_text or "").splitlines():
        s = raw.strip()
        if not s or s.startswith(GENERIC_ERR_HEADERS) or s == "Console output (last lines):":
            continue
        s = STUDIO_TS_RE.sub("", STUDIO_SUFFIX_RE.sub("", s)).strip()
        if s:
            picked.append(s[:140])
            if len(picked) >= limit:
                break
    if not picked:
        lines = (err_text or "").strip().splitlines()
        return lines[0][:140] if lines else "unknown error"
    return " | ".join(picked)


def log_studio_console_summary(tid, label, text, ok, expected=()):
    if ok:
        extra = ", ".join(expected) if expected else "BUILD_OK"
        log(f"[{tid}] {label} PASS: {extra}")
        return
    lines = []
    for raw in (text or "").splitlines():
        s = STUDIO_TS_RE.sub("", STUDIO_SUFFIX_RE.sub("", raw.strip())).strip()
        if s and CONSOLE_ERR_RE.search(s):
            lines.append(s[:140])
    for ln in lines[:3]:
        log(f"[{tid}]   studio: {ln}")


def warn_checkers():
    stylua, selene = shutil.which("stylua"), shutil.which("selene")
    if not stylua and not selene:
        log("WARNING: neither stylua nor selene is installed; files will not be parsed or linted.")
        return
    if not stylua:
        log("WARNING: stylua not installed; syntax will not be parsed.")
    if not selene:
        log("WARNING: selene not installed; no lint checks will run.")
    elif not (ROOT / "roblox.yml").exists():
        log("WARNING: roblox.yml missing; run `selene generate-roblox-std` once for Roblox lint.")


class ModelStats:
    def __init__(self, path=MODEL_STATS_PATH):
        self.path = Path(path)
        self.lock = threading.Lock()
        self.data = self._load()

    def _load(self):
        if not self.path.exists():
            return {"entries": {}}
        try:
            d = json.loads(self.path.read_text(encoding="utf-8"))
            if isinstance(d, dict) and isinstance(d.get("entries"), dict):
                return d
        except (OSError, ValueError):
            pass
        return {"entries": {}}

    def _entry(self, key, model):
        ent = self.data["entries"].setdefault(key, {
            "model": model, "calls": 0, "pass_first_try": 0, "pass_retry": 0,
            "format_fail": 0, "check_fail": 0, "playtest_fail": 0, "http_errors": 0,
            "total_latency_s": 0.0,
        })
        if model:
            ent["model"] = model
        return ent

    def _save(self):
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            tmp = self.path.with_suffix(".tmp")
            tmp.write_text(json.dumps(self.data, indent=2), encoding="utf-8")
            os.replace(tmp, self.path)
        except OSError:
            pass

    def record_attempt(self, entry_key, model, latency_s, outcome):
        with self.lock:
            ent = self._entry(entry_key, model)
            ent["calls"] += 1
            ent["total_latency_s"] += float(latency_s or 0.0)
            if outcome in ent:
                ent[outcome] += 1
            self._save()

    def record_http_error(self, entry_key, model, _label):
        with self.lock:
            ent = self._entry(entry_key, model)
            ent["http_errors"] += 1
            self._save()

    def format_table(self):
        with self.lock:
            ents = dict(self.data.get("entries") or {})
        if not ents:
            return "No model stats recorded yet."
        rows = [("entry", "model", "calls", "1st-ok", "retry-ok", "fmt-fail", "chk-fail", "pt-fail", "http-err", "avg-s")]
        ordered = sorted(ents.items(), key=lambda kv: (-(kv[1].get("calls") or 0), kv[0]))
        for k, d in ordered:
            calls = d.get("calls", 0)
            avg = f"{d.get('total_latency_s', 0.0) / calls:.1f}s" if calls else "-"
            rows.append((
                k, str(d.get("model", ""))[:32], calls,
                d.get("pass_first_try", 0), d.get("pass_retry", 0),
                d.get("format_fail", 0), d.get("check_fail", 0), d.get("playtest_fail", 0),
                d.get("http_errors", 0), avg,
            ))
        widths = [max(len(str(r[i])) for r in rows) for i in range(len(rows[0]))]
        return "\n".join("  ".join(str(c).ljust(widths[i]) for i, c in enumerate(r)).rstrip() for r in rows)


def load_env():
    env_file = ROOT / ".env"
    if not env_file.exists():
        return
    for line in env_file.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


def read_json(path):
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def read_text(path, default=""):
    try:
        return Path(path).read_text(encoding="utf-8")
    except FileNotFoundError:
        return default


def clean_path(raw):
    p = posixpath.normpath(raw.strip().strip("`*'\"").strip().replace("\\", "/"))
    if p.startswith("/") or p.startswith("..") or "/../" in p or not p.startswith(("src/", "studio/")):
        return None
    if not p.endswith(".luau"):
        return None
    return p


def order_tasks(tasks):
    by_id = {t["id"]: t for t in tasks}
    if len(by_id) != len(tasks):
        raise SystemExit("Duplicate task ids in tasks.json")
    ordered, seen, stack = [], set(), set()

    def visit(tid):
        if tid in seen:
            return
        if tid in stack:
            raise SystemExit(f"Dependency cycle at task '{tid}'")
        if tid not in by_id:
            raise SystemExit(f"Unknown dependency '{tid}'")
        stack.add(tid)
        for dep in by_id[tid].get("depends_on", []):
            visit(dep)
        stack.discard(tid)
        seen.add(tid)
        ordered.append(by_id[tid])

    for t in tasks:
        visit(t["id"])
    return ordered


def target_of(task, cfg):
    return task.get("pool") or task.get("model") or cfg["default_model"]


def check_output_conflicts(tasks):
    owner = {}
    for t in tasks:
        for o in t.get("outputs", []):
            c = clean_path(o) or o
            if c in owner and owner[c] != t["id"]:
                raise SystemExit(f"Tasks '{owner[c]}' and '{t['id']}' both write {c}. "
                                 "Give each output file to exactly one task.")
            owner[c] = t["id"]
    for t in tasks:
        deps = set(t.get("depends_on", []))
        for rel in t.get("context_files", []):
            c = clean_path(rel) or rel
            if c in owner and owner[c] != t["id"] and owner[c] not in deps:
                log(f"WARNING: task '{t['id']}' reads {c} (written by '{owner[c]}') without depending on it; "
                    "with parallel runs it may read an old or half-written file. Add it to depends_on.")


def build_user_prompt(task, ctx_files, feedback=None):
    parts = [f"TASK {task['id']}: {task.get('title', '')}", "", task["description"], ""]
    parts.append("REQUIRED OUTPUTS:")
    parts.extend(f"- {o}" for o in task["outputs"])
    tests = (task.get("playtest") or {}).get("tests")
    if tests:
        parts.append("\nPLAYTEST: the test script must print PIPELINE_PASS for each of these test names: "
                     + ", ".join(tests))
    if ctx_files:
        parts.append("\nEXISTING FILES FOR CONTEXT (do not rewrite unless listed as outputs):")
        for path, text in ctx_files.items():
            parts.append(f"\n--- {path} ---\n{text}")
    if feedback:
        parts.append("\nYour previous answer failed these checks. Fix them and resend ALL files:\n" + feedback)
    return "\n".join(parts)


def gather_context(task, tasks_by_id):
    files = {}
    wanted = list(task.get("context_files", []))
    for dep in task.get("depends_on", []):
        wanted.extend(tasks_by_id[dep].get("outputs", []))
    wanted.extend(task["outputs"])
    for rel in wanted:
        text = read_text(ROOT / rel)
        if text:
            files[rel] = text
    return files


def list_project_luau_files():
    files = []
    for base in ("src", "studio"):
        p = ROOT / base
        if p.exists():
            for f in sorted(p.rglob("*.luau")):
                files.append(f.relative_to(ROOT).as_posix())
    return files


def gather_supervisor_context(task, tasks_by_id, budget_chars=SUPERVISOR_CONTEXT_BUDGET):
    """Task outputs/deps/context unconditionally, plus relevant project files up to budget_chars."""
    files = {}
    used = 0
    priority = list(task["outputs"])
    for dep in task.get("depends_on", []):
        priority.extend(tasks_by_id[dep].get("outputs", []))
    priority.extend(task.get("context_files", []))

    for rel in priority:
        if rel in files:
            continue
        text = read_text(ROOT / rel)
        if text:
            files[rel] = text
            used += len(text)

    all_luau = list_project_luau_files()
    extras = ([p for p in all_luau if p.startswith("src/shared/")]
              + [p for p in all_luau if not p.startswith(("src/shared/", "src/server/tests/"))]
              + [p for p in all_luau if p.startswith("src/server/tests/")])
    omitted = []
    for rel in extras:
        if rel in files:
            continue
        text = read_text(ROOT / rel)
        if not text:
            continue
        if used + len(text) <= budget_chars:
            files[rel] = text
            used += len(text)
        else:
            omitted.append(rel)
    return files, omitted


def parse_response(text, allowed):
    files, problems = {}, []
    for m in FILE_RE.finditer(text):
        path = clean_path(m.group("path"))
        body = m.group("body")
        if path is None or path not in allowed:
            problems.append(f"File '{m.group('path').strip()}' is not one of the required outputs; ignored.")
            continue
        body = re.sub(r"^```[a-zA-Z]*\n|\n```$", "", body.strip("\n")) + "\n"
        files[path] = body
    missing = [p for p in allowed if p not in files]
    if missing:
        problems.append("Missing required file blocks: " + ", ".join(missing))
    s = SUMMARY_RE.search(text)
    summary = s.group("body").strip() if s else "(no summary returned)"
    return files, summary, problems


def parse_project_response(text):
    """Parse FILE blocks allowing any valid src/ or studio/ .luau path (used by --fix-review)."""
    files, problems = {}, []
    for m in FILE_RE.finditer(text):
        path = clean_path(m.group("path"))
        body = m.group("body")
        if path is None:
            problems.append(f"Invalid output path '{m.group('path').strip()}'; ignored.")
            continue
        body = re.sub(r"^```[a-zA-Z]*\n|\n```$", "", body.strip("\n")) + "\n"
        files[path] = body
    if not files:
        problems.append("No valid FILE blocks returned.")
    s = SUMMARY_RE.search(text)
    summary = s.group("body").strip() if s else "(no summary returned)"
    return files, summary, problems


def playtest_verdict(console, expected):
    text = console or ""
    if not text.strip():
        return "no_result", "the playtest returned no console text"
    passed = {m.group("name") for m in PASS_RE.finditer(text)}
    failed = []
    for m in FAIL_RE.finditer(text):
        reason = STUDIO_SUFFIX_RE.sub("", m.group("reason") or "").strip()
        failed.append((m.group("name"), reason))
    failed = [(n, r) for n, r in failed if not expected or n in expected]
    failed_names = {n for n, _ in failed}
    done = bool(DONE_RE.search(text))
    missing = [n for n in expected if n not in passed and n not in failed_names]
    if not failed and done and not missing and passed:
        return "pass", ""
    lines = [f"- FAIL {n}" + (f": {r}" if r else "") for n, r in failed]
    if missing:
        lines.append("- no PIPELINE_PASS or PIPELINE_FAIL line for: " + ", ".join(missing))
    if not done:
        lines.append("- PIPELINE_DONE was never printed: the test script probably errored, hung or never ran")
    if not failed and not missing and done and not passed:
        lines.append("- no PIPELINE_PASS line at all")
    tail = "\n".join(text.strip().splitlines()[-CONSOLE_TAIL_LINES:])[-CONSOLE_TAIL_CHARS:]
    return "fail", "\n".join(lines) + "\nConsole output (last lines):\n" + tail


def run_playtest(task, cfg, raw_dir, attempt, expected):
    pcfg = cfg.get("playtest") or {}
    template = pcfg.get("command")
    if not template:
        return None, None
    tests = ",".join(expected)
    cmd = [str(c).replace("{task_id}", task["id"]).replace("{tests}", tests) for c in template]
    env = {**os.environ, "PIPELINE_TASK_ID": task["id"], "PIPELINE_TESTS": tests, "PIPELINE_ROUND": str(attempt)}
    try:
        with STUDIO_LOCK:
            r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace",
                               cwd=ROOT, env=env, timeout=pcfg.get("timeout", 600))
    except (OSError, subprocess.TimeoutExpired) as e:
        return "", f"The playtest command could not run: {type(e).__name__}: {e}"
    (raw_dir / f"{task['id']}.playtest{attempt}.txt").write_text(
        r.stdout + "\n--- stderr ---\n" + r.stderr, encoding="utf-8")
    if r.returncode != 0:
        return r.stdout, f"The playtest command exited with code {r.returncode}: {r.stderr.strip()[-400:]}"
    return r.stdout, None


def playtest_step(task, cfg, raw_dir, attempt, result):
    expected = list((task.get("playtest") or {}).get("tests", []))
    t0 = time.monotonic()
    console, problem = run_playtest(task, cfg, raw_dir, attempt, expected)
    dt = time.monotonic() - t0
    if console is None and problem is None:
        result["playtest"] = "not run"
        result["notes"].append('playtest NOT run: no "playtest" command in pipeline.config.json, '
                               "so only the file checks ran")
        return None
    if problem:
        result.update(status="needs_review", playtest="could not run", errors=[problem])
        return "stop"
    status, detail = playtest_verdict(console, expected)
    if status == "pass":
        result["playtest"] = "pass"
        log(f"[{task['id']}] playtest PASS: {', '.join(expected) or 'ok'} ({dt:.1f}s)")
        return None
    if status == "no_result":
        result.update(status="needs_review", playtest="no result", errors=[
            "Playtest gave no usable result: " + detail + ". Check Studio, the Rojo connection and the "
            "local model. Asking the cloud model again cannot fix this."])
        return "stop"
    log_studio_console_summary(task["id"], "playtest", console, False, expected)
    result["playtest"] = f"fail (round {attempt})"
    return ("Playtest FAILED. The files passed the file checks, then ran in Studio. "
            "The test script reported:\n" + detail)

BUILD_SCRIPT_DENY = [
    (re.compile(r"\.Source\b"), ".Source (script contents)"),
    (re.compile(r"\bloadstring\b"), "loadstring"),
    (re.compile(r"[\"'](?:Script|LocalScript|ModuleScript)[\"']"), "a Script, LocalScript or ModuleScript class name"),
    (re.compile(r"\b(?:ServerScriptService|ReplicatedStorage|StarterPlayer|StarterPlayerScripts)\b"),
     "a Rojo-managed service"),
    (re.compile(r"\b(?:HttpService|MarketplaceService|DataStoreService)\b"), "a network or data service"),
]


def scan_build_script(text):
    return [f"Build script uses {what}, which is not allowed. Remove it." for rx, what in BUILD_SCRIPT_DENY
            if rx.search(text)]


def exec_step(task, cfg, raw_dir, attempt, result):
    spec = task["studio_exec"]
    script = clean_path(spec.get("script", ""))
    if script is None or script not in task["outputs"]:
        result.update(status="failed", errors=[f"Task '{task['id']}': studio_exec.script must be one of its outputs "
                                               "and be a .luau path under studio/."])
        return "stop"
    denied = scan_build_script(read_text(ROOT / script))
    if denied:
        result["studio_build"] = f"refused (round {attempt})"
        return "Studio build NOT run. " + " ".join(denied)
    ecfg = cfg.get("studio_exec") or {}
    template = ecfg.get("command")
    if not template:
        result.update(status="needs_review", studio_build="not configured", errors=[
            'This task has "studio_exec" but pipeline.config.json has no studio_exec.command.'])
        return "stop"
    cmd = [str(c).replace("{task_id}", task["id"]).replace("{script}", script) for c in template]
    env = {**os.environ, "PIPELINE_TASK_ID": task["id"], "PIPELINE_ROUND": str(attempt)}
    t0 = time.monotonic()
    try:
        with STUDIO_LOCK:
            r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace",
                               cwd=ROOT, env=env, timeout=ecfg.get("timeout", 600))
    except (OSError, subprocess.TimeoutExpired) as e:
        result.update(status="needs_review", studio_build="could not run", errors=[
            f"The studio_exec command could not run: {type(e).__name__}: {e}"])
        return "stop"
    (raw_dir / f"{task['id']}.exec{attempt}.txt").write_text(
        r.stdout + "\n--- stderr ---\n" + r.stderr, encoding="utf-8")
    if r.returncode == 0:
        result["studio_build"] = "built"
        log(f"[{task['id']}] studio_exec: BUILD_OK ({time.monotonic() - t0:.1f}s)")
        return None
    if r.returncode == 2:
        result["studio_build"] = f"script error (round {attempt})"
        log_studio_console_summary(task["id"], "studio_exec", r.stdout or r.stderr, False)
        return ("Studio build FAILED. The build script ran in Studio and reported:\n"
                + (r.stdout.strip() or r.stderr.strip())[-CONSOLE_TAIL_CHARS:])
    result.update(status="needs_review", studio_build="could not run", errors=[
        f"The studio_exec command exited with code {r.returncode}: {(r.stderr.strip() or r.stdout.strip())[:400]}"])
    return "stop"


def run_checks(paths):
    errors, notes = [], []
    abs_paths = [str(ROOT / p) for p in paths]
    stylua, selene, luau = shutil.which("stylua"), shutil.which("selene"), shutil.which("luau-analyze")
    if not (stylua or selene or luau):
        notes.append("NO CHECKERS INSTALLED: nothing was verified. Install stylua and selene.")
        return errors, notes
    if stylua:
        r = subprocess.run([stylua, "--config-path", str(ROOT / "stylua.toml"), *abs_paths],
                           capture_output=True, text=True, cwd=ROOT)
        if r.returncode != 0:
            errors.append("StyLua (syntax/parse):\n" + (r.stderr or r.stdout).strip())
    else:
        notes.append("stylua not installed: syntax not parsed")
    if selene:
        if not (ROOT / "roblox.yml").exists():
            notes.append("roblox.yml missing: run `selene generate-roblox-std` once, then selene works")
        r = subprocess.run([selene, "--display-style", "Quiet", *abs_paths],
                           capture_output=True, text=True, cwd=ROOT)
        if r.returncode != 0:
            errors.append("Selene (lint):\n" + (r.stdout + r.stderr).strip())
    else:
        notes.append("selene not installed: no lint")
    if luau:
        defs = ROOT / "globalTypes.d.luau"
        cmd = [luau]
        if defs.exists():
            cmd.append(f"--defs={defs}")
        else:
            notes.append("globalTypes.d.luau missing: luau-analyze skipped (it needs Roblox type defs)")
            cmd = None
        if cmd:
            r = subprocess.run([*cmd, *abs_paths], capture_output=True, text=True, cwd=ROOT)
            if r.returncode != 0:
                errors.append("luau-analyze (types):\n" + (r.stdout + r.stderr).strip())
    return errors, notes


def run_supervisor_pass(task, tasks_by_id, router, cfg, spec, contract, raw_dir, result,
                        last_errors, allowed, attempt_idx, stats=None):
    """One clean escalation pass using the 'supervisor' pool. Updates result in place."""
    log(f"[{task['id']}] worker retries exhausted -> calling supervisor...")
    ctx_files, omitted = gather_supervisor_context(task, tasks_by_id)
    parts = [
        "SUPERVISOR ESCALATION: A worker failed after exhausting retries on this task.",
        "Diagnose the root cause from the failure output and current disk files, then output fixed complete files.",
        "",
        f"TASK {task['id']}: {task.get('title', '')}",
        "",
        task["description"],
        "",
        "REQUIRED OUTPUTS:",
        *[f"- {o}" for o in task["outputs"]],
    ]
    tests = (task.get("playtest") or {}).get("tests")
    if tests:
        parts.append("\nPLAYTEST: the test script must print PIPELINE_PASS for: " + ", ".join(tests))
    if result.get("summary"):
        parts.append("\nLAST WORKER SUMMARY:\n" + result["summary"])
    parts.append("\nFAILURE DETAILS:\n" + "\n\n".join(last_errors))
    if ctx_files:
        parts.append("\nCURRENT FILES ON DISK:")
        for path, text in ctx_files.items():
            parts.append(f"\n--- {path} ---\n{text}")
    if omitted:
        parts.append("\nOther project files omitted for context budget: " + ", ".join(omitted))

    system = f"{SYSTEM_RULES}\n\n# SPEC\n{spec}\n\n# CONTRACT\n{contract}"
    messages = [{"role": "system", "content": system}, {"role": "user", "content": "\n".join(parts)}]
    try:
        set_phase(task["id"], "calling supervisor")
        res = router.complete("supervisor", messages)
    except RouterError as e:
        result["errors"] = list(last_errors) + [f"Supervisor router: {e}"]
        result["status"] = "needs_review"
        return result

    tok_s = f", {res.tokens} tok" if res.tokens else ""
    log(f"[{task['id']}] supervisor <- {res.entry_key} ({res.latency_s:.1f}s{tok_s})")
    result["served_by"].append(f"supervisor: {res.entry_key} ({res.model})")
    result["notes"].extend(f"supervisor router: {n}" for n in res.notes)
    (raw_dir / f"{task['id']}.supervisor.txt").write_text(res.text, encoding="utf-8")

    files, summary, problems = parse_response(res.text, allowed)
    if summary and summary != "(no summary returned)":
        result["summary"] = summary
    errors = list(problems)
    if files:
        for rel, body in files.items():
            dest = ROOT / rel
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_text(body, encoding="utf-8")
        set_phase(task["id"], "supervisor checks")
        errs, notes = run_checks(list(files))
        errors.extend(errs)
        result["notes"] = [n for n in result["notes"] if "router:" in n] + notes
        result["files"] = list(files)

    stage_fail = "format_fail" if problems else ("check_fail" if errors else None)
    if not errors and task.get("studio_exec"):
        log(f"[{task['id']}] supervisor running studio_exec...")
        set_phase(task["id"], "supervisor studio_exec")
        outcome = exec_step(task, cfg, raw_dir, attempt_idx, result)
        if outcome == "stop":
            return result
        if outcome:
            errors.append(outcome)
            stage_fail = "playtest_fail"
    if not errors and task.get("playtest"):
        log(f"[{task['id']}] supervisor running playtest...")
        set_phase(task["id"], "supervisor playtest")
        outcome = playtest_step(task, cfg, raw_dir, attempt_idx, result)
        if outcome == "stop":
            return result
        if outcome:
            errors.append(outcome)
            stage_fail = "playtest_fail"
    if stats:
        stats.record_attempt(res.entry_key, res.model, res.latency_s, stage_fail or "pass_retry")

    result["errors"] = errors
    if not errors:
        result["status"] = "ok"
        result["notes"].append("supervisor: resolved worker failure")
    else:
        result["status"] = "needs_review"
        result["notes"].append("supervisor: attempted fix, still failing")
    return result


def run_review(router, cfg, spec, contract, run_dir=None):
    """Holidef run_review(router, cfg, spec, contract, run_dir=None):"""
    """Holistic 1-call audit across SPEC, CONTRACT, and all src/ + studio/ files -> reports/review.md."""
    target = "supervisor" if ("supervisor" in router.pools or "supervisor" in router.entries) else cfg["default_model"]
    luau_files = list_project_luau_files()
    parts = [
        "Perform a holistic engineering audit of this Roblox project against SPEC and CONTRACT.",
        "Report ONLY real defects, cross-file mismatches, race conditions, memory leaks, missing edge cases, "
        "or UX/visual rough edges, ordered Critical -> Major -> Minor, with exact file paths and concrete fixes.",
        "Keep it concise and actionable.",
        "",
        f"# SPEC\n{spec}",
        "",
        f"# CONTRACT\n{contract}",
        "",
        "# PROJECT FILES",
    ]
    for rel in luau_files:
        text = read_text(ROOT / rel)
        if text:
            parts.append(f"\n--- {rel} ---\n{text}")

    messages = [
        {"role": "system", "content": "You are a senior Roblox Luau reviewer. Be direct, specific, and concise."},
        {"role": "user", "content": "\n".join(parts)},
    ]
    stop_hb = threading.Event()
    start_heartbeat(stop_hb)
    set_phase("review", f"calling {target}")
    try:
        log(f"[review] auditing {len(luau_files)} file(s) via {target}...")
        try:
            res = router.complete(target, messages)
        except RouterError as e:
            raise SystemExit(f"Review failed: {e}")
        tok_s = f", {res.tokens} tok" if res.tokens else ""
        log(f"[review] <- {res.entry_key} ({res.latency_s:.1f}s{tok_s})")
    finally:
        stop_hb.set()
        set_phase("review", None)

    ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    report = "\n".join([
        f"# Pipeline Review ({ts})",
        "",
        f"- target: {target}",
        f"- served by: {res.entry_key} ({res.model})",
        f"- files reviewed: {len(luau_files)}",
        "",
        res.text.strip(),
        "",
    ])
    REVIEW_PATH.write_text(report, encoding="utf-8")
    if run_dir is not None:
        (run_dir / "review.md").write_text(report, encoding="utf-8")
    print(f"\nReview: {REVIEW_PATH}")


def run_fix_review(router, cfg, tasks, spec, contract, stats=None, run_dir=None):
    """Consume reports/review.md, fix Critical/Major issues via supervisor, check, and playtest."""
    if not REVIEW_PATH.exists():
        raise SystemExit(
            f"{REVIEW_PATH} not found. Run `python orchestrate.py --review` first or pass `--review --fix-review`."
        )
    review_text = read_text(REVIEW_PATH)
    target = "supervisor" if ("supervisor" in router.pools or "supervisor" in router.entries) else cfg["default_model"]
    luau_files = list_project_luau_files()
    prioritized = [p for p in luau_files if p in review_text] + [p for p in luau_files if p not in review_text]

    files_ctx, omitted, used = {}, [], 0
    for rel in prioritized:
        txt = read_text(ROOT / rel)
        if not txt:
            continue
        if used + len(txt) <= SUPERVISOR_CONTEXT_BUDGET or rel in review_text:
            files_ctx[rel] = txt
            used += len(txt)
        else:
            omitted.append(rel)

    parts = [
        "FIX REVIEW DEFECTS: Read the code review below and fix all Critical and Major defects "
        "(plus any Minor defects in files you already modify).",
        "Follow SPEC and CONTRACT strictly. Output ONLY the modified files (complete file contents) "
        "in exact `=== FILE: <path> ===` blocks plus `=== SUMMARY ===`.",
        "",
        f"# REVIEW REPORT\n{review_text}",
        "",
        "# CURRENT PROJECT FILES",
    ]
    for rel, txt in files_ctx.items():
        parts.append(f"\n--- {rel} ---\n{txt}")
    if omitted:
        parts.append("\nOmitted for context budget: " + ", ".join(omitted))

    system = f"{SYSTEM_RULES}\n\n# SPEC\n{spec}\n\n# CONTRACT\n{contract}"
    messages = [{"role": "system", "content": system}, {"role": "user", "content": "\n".join(parts)}]
    REPORTS_DIR.mkdir(exist_ok=True)

    served_by, last_errors, summary, touched = [], [], "", []
    status = "NEEDS_REVIEW"
    stop_hb = threading.Event()
    start_heartbeat(stop_hb)
    try:
        for attempt in range(1, 3):
            set_phase("fix-review", f"calling {target}")
            log(f"[fix-review] attempt {attempt}/2 -> calling {target}...")
            try:
                res = router.complete(target, messages)
            except RouterError as e:
                last_errors = [f"Router: {e}"]
                break
            tok_s = f", {res.tokens} tok" if res.tokens else ""
            log(f"[fix-review] attempt {attempt}/2 <- {res.entry_key} ({res.latency_s:.1f}s{tok_s})")
            served_by.append(f"{res.entry_key} ({res.model}) on attempt {attempt}")
            (REPORTS_DIR / f"fix_review.attempt{attempt}.txt").write_text(res.text, encoding="utf-8")
            files, summary, problems = parse_project_response(res.text)
            errors = list(problems)
            if files:
                set_phase("fix-review", "checking")
                for rel, body in files.items():
                    dest = ROOT / rel
                    dest.parent.mkdir(parents=True, exist_ok=True)
                    dest.write_text(body, encoding="utf-8")
                touched = list(files)
                errs, _ = run_checks(touched)
                errors.extend(errs)
            stage_fail = "format_fail" if problems else ("check_fail" if errors else None)

            infra_stop = False
            if not errors:
                for t in tasks:
                    if t.get("studio_exec") and clean_path(t["studio_exec"].get("script", "")) in touched:
                        set_phase("fix-review", f"studio_exec ({t['id']})")
                        dummy_res = {"notes": []}
                        out = exec_step(t, cfg, REPORTS_DIR, attempt, dummy_res)
                        if out == "stop":
                            errors.extend(dummy_res.get("errors") or ["studio_exec stopped"])
                            infra_stop = True
                            break
                        if out:
                            errors.append(out)
                            stage_fail = "playtest_fail"
            if not errors:
                for t in tasks:
                    if t.get("playtest"):
                        set_phase("fix-review", f"playtest ({t['id']})")
                        dummy_res = {"notes": []}
                        out = playtest_step(t, cfg, REPORTS_DIR, attempt, dummy_res)
                        if out == "stop":
                            errors.extend(dummy_res.get("errors") or ["playtest stopped"])
                            infra_stop = True
                            break
                        if out:
                            errors.append(out)
                            stage_fail = "playtest_fail"
            if stats and not infra_stop:
                stats.record_attempt(res.entry_key, res.model, res.latency_s,
                                     stage_fail or ("pass_first_try" if attempt == 1 else "pass_retry"))
            last_errors = errors
            if not errors:
                status = "OK"
                break
            log(f"[fix-review] attempt {attempt} failed: {summarize_error(errors[0])}")
            if infra_stop:
                break
            messages.append({"role": "assistant", "content": res.text})
            messages.append({"role": "user", "content":
                             "Your previous fix failed these checks. Fix them and resend the modified files "
                             "in the same format:\n" + "\n\n".join(errors)})
    finally:
        stop_hb.set()
        set_phase("fix-review", None)

    lines = [
        f"# Fix-Review Report ({datetime.now().strftime('%Y-%m-%d %H:%M:%S')})",
        "",
        f"- status: {status}",
        f"- served by: {'; '.join(served_by) or 'none'}",
        f"- files modified: {', '.join(touched) or 'none'}",
        "",
        "## Summary",
        summary or "(none)",
    ]
    if last_errors:
        lines += ["", "## Errors", "```", "\n\n".join(last_errors), "```"]
    text = "\n".join(lines) + "\n"
    FIX_REVIEW_PATH.write_text(text, encoding="utf-8")
    if run_dir is not None:
        (run_dir / "fix_review.md").write_text(text, encoding="utf-8")
    print(f"\nFix-review ({status}): {FIX_REVIEW_PATH}")

def run_task(task, tasks_by_id, router, cfg, spec, contract, run_dir, stats=None):
    target = target_of(task, cfg)
    keys, pool = router.resolve(target)
    allowed = []
    for o in task["outputs"]:
        c = clean_path(o)
        if c is None:
            raise RuntimeError(f"Task '{task['id']}' has an invalid output path: {o}")
        allowed.append(c)
    task = {**task, "outputs": allowed}
    pcfg = pool if pool is not None else router.entry_cfg(keys[0])
    max_attempts = task.get("max_attempts", pcfg.get("max_attempts", cfg.get("max_attempts", 3)))
    escalate = bool(pool and pool.get("escalate_on_check_fail"))
    system = f"{SYSTEM_RULES}\n\n# SPEC\n{spec}\n\n# CONTRACT\n{contract}"
    messages = [{"role": "system", "content": system},
                {"role": "user", "content": build_user_prompt(task, gather_context(task, tasks_by_id))}]
    result = {"id": task["id"], "target": target, "served_by": [], "attempts": 0,
              "status": "failed", "files": [], "summary": "", "errors": [], "notes": []}
    raw_dir = run_dir / "raw"
    raw_dir.mkdir(parents=True, exist_ok=True)
    last_entry = None
    for attempt in range(1, max_attempts + 1):
        result["attempts"] = attempt
        try:
            log(f"[{task['id']}] attempt {attempt}/{max_attempts} -> calling {target}...")
            res = router.complete(target, messages, start_after=last_entry if (escalate and attempt > 1) else None)
        except RouterError as e:
            result["errors"] = [f"Router: {e}"]
            return result
        last_entry = res.entry_key
        result["served_by"].append(f"{res.entry_key} ({res.model}) on attempt {attempt}")
        result["notes"].extend(f"router: {n}" for n in res.notes)
        reply = res.text
        log(f"[{task['id']}] attempt {attempt}/{max_attempts} <- {res.entry_key} ({res.model})")
        (raw_dir / f"{task['id']}.attempt{attempt}.txt").write_text(reply, encoding="utf-8")
        files, summary, problems = parse_response(reply, allowed)
        result["summary"] = summary
        errors = list(problems)
        if files:
            for rel, body in files.items():
                dest = ROOT / rel
                dest.parent.mkdir(parents=True, exist_ok=True)
                dest.write_text(body, encoding="utf-8")
            log(f"[{task['id']}] checking {len(files)} file(s)...")
            errs, notes = run_checks(list(files))
            errors.extend(errs)
            result["notes"] = [n for n in result["notes"] if n.startswith("router:")] + notes
            result["files"] = list(files)

        stage_fail = "format_fail" if problems else ("check_fail" if errors else None)
        if not errors and task.get("studio_exec"):
            log(f"[{task['id']}] running studio_exec...")
            outcome = exec_step(task, cfg, raw_dir, attempt, result)
            if outcome == "stop":
                if stats:
                    stats.record_attempt(res.entry_key, res.model, res.latency_s, "playtest_fail")
                return result
            if outcome:
                errors.append(outcome)
                stage_fail = "playtest_fail"
        if not errors and task.get("playtest"):
            log(f"[{task['id']}] running playtest...")
            outcome = playtest_step(task, cfg, raw_dir, attempt, result)
            if outcome == "stop":
                if stats:
                    stats.record_attempt(res.entry_key, res.model, res.latency_s, "playtest_fail")
                return result
            if outcome:
                errors.append(outcome)
                stage_fail = "playtest_fail"
        if stats:
            stats.record_attempt(
                res.entry_key, res.model, res.latency_s,
                stage_fail or ("pass_first_try" if attempt == 1 else "pass_retry"),
            )
        result["errors"] = errors
        if not errors:
            result["status"] = "ok"
            return result
        format_problem = any(e.startswith(("Missing required file blocks", "File '")) for e in errors)
        log(f"[{task['id']}] attempt {attempt} failed: {errors[0].splitlines()[0][:100]}")
        messages.append({"role": "assistant", "content": reply})
        messages.append({"role": "user", "content":
                         "Your previous answer failed these checks. Fix them and resend ALL required "
                         "files in the same format:\n" + "\n\n".join(errors)
                         + (FORMAT_HINT if format_problem else "")})

    has_supervisor = "supervisor" in router.pools or "supervisor" in router.entries
    if has_supervisor and target != "supervisor":
        return run_supervisor_pass(task, tasks_by_id, router, cfg, spec, contract, raw_dir, result,
                                   result["errors"], allowed, max_attempts + 1, stats=stats)
    result["status"] = "needs_review"
    return result


def run_one(task, by_id, router, cfg, spec, contract, run_dir, stats=None, progress=None):
    t0 = time.monotonic()
    log(f"[{task['id']}] running...")
    try:
        r = run_task(task, by_id, router, cfg, spec, contract, run_dir, stats=stats)
    except RouterError as e:
        r = {"id": task["id"], "target": target_of(task, cfg), "served_by": [], "attempts": 0,
             "status": "failed", "files": [], "summary": "", "errors": [f"Router: {e}"], "notes": []}
    except Exception as e:
        r = {"id": task["id"], "target": target_of(task, cfg), "served_by": [], "attempts": 0,
             "status": "failed", "files": [], "summary": "",
             "errors": [f"{type(e).__name__}: {e}", traceback.format_exc(limit=3)], "notes": []}
    via = r["served_by"][-1].split(" ")[0] if r["served_by"] else "-"
    prog_s = ""
    if progress:
        lock, done_cnt, total = progress
        with lock:
            done_cnt[0] += 1
            prog_s = f" [{done_cnt[0]}/{total}]"
    log(f"[{task['id']}] {r['status']} after {r['attempts']} attempt(s), last served by {via} "
        f"({time.monotonic() - t0:.1f}s){prog_s}")
    return r

def run_all(selected, by_id, state, router, cfg, spec, contract, run_dir, parallel, stats=None):
    t_run = time.monotonic()
    selected_ids = {t["id"] for t in selected}
    failed = {tid for tid, s in state.items() if s != "ok" and tid not in selected_ids}
    results, skipped = {}, []
    remaining, running = list(selected), {}
    progress = (threading.Lock(), [0], len(selected))
    stop_hb = threading.Event()
    start_heartbeat(stop_hb, lambda: (progress[1][0], progress[2]))
    try:
        with ThreadPoolExecutor(max_workers=max(1, parallel)) as ex:
            while remaining or running:
                changed = True
                while changed:
                    changed = False
                    for t in list(remaining):
                        if any(d in failed for d in t.get("depends_on", [])):
                            bad = next(d for d in t.get("depends_on", []) if d in failed)
                            remaining.remove(t)
                            skipped.append(t["id"])
                            failed.add(t["id"])
                            with progress[0]:
                                progress[1][0] += 1
                                d_now = progress[1][0]
                            log(f"[{t['id']}] SKIPPED (blocked by failed dep: {bad}) [{d_now}/{progress[2]}]")
                            changed = True
                for t in list(remaining):
                    if len(running) >= parallel:
                        break
                    if any(d in selected_ids and d not in results for d in t.get("depends_on", [])):
                        continue
                    remaining.remove(t)
                    running[ex.submit(run_one, t, by_id, router, cfg, spec, contract, run_dir, stats, progress)] = t
                if not running:
                    break
                done, _ = wait(list(running), return_when=FIRST_COMPLETED)
                for fut in done:
                    t = running.pop(fut)
                    r = fut.result()
                    results[t["id"]] = r
                    state[t["id"]] = r["status"]
                    if r["status"] != "ok":
                        failed.add(t["id"])
                    STATE_PATH.write_text(json.dumps(state, indent=2), encoding="utf-8")
    finally:
        stop_hb.set()
    ordered = [results[t["id"]] for t in selected if t["id"] in results]
    return ordered, skipped, time.monotonic() - t_run


def write_report(results, run_dir, skipped, router):
    lines = [f"# Pipeline report {run_dir.name}", ""]
    ok = [r for r in results if r["status"] == "ok"]
    lines.append(f"{len(ok)}/{len(results)} tasks passed checks. Skipped (blocked by failed deps): "
                 f"{', '.join(skipped) if skipped else 'none'}")
    review = [r["id"] for r in results if r["status"] == "needs_review"]
    if review:
        lines += ["", "**Needs your review (all rounds used with the problem still there, or the playtest "
                  "could not run): " + ", ".join(review) + "**"]
    lines.append("")
    lines.append("Passing checks means the file parses and lints, NOT that it works in the game. "
                 "Playtest results go at the bottom.")
    if any("NO CHECKERS INSTALLED" in n for r in results for n in r["notes"]):
        lines += ["", "**WARNING: no checkers were installed, so 'ok' below only means the model "
                  "returned the right file blocks. Nothing was parsed or linted.**"]
    for r in results:
        lines += ["", f"## {r['id']} - {r['status'].upper()}",
                  f"- target: {r['target']}, attempts: {r['attempts']}",
                  f"- served by: {'; '.join(r['served_by']) or 'nothing (no model answered)'}",
                  f"- files: {', '.join(r['files']) or 'none written'}"]
        if r.get("studio_build"):
            lines.append(f"- studio build: {r['studio_build']}")
        if r.get("playtest"):
            lines.append(f"- playtest: {r['playtest']}")
        lines += ["- summary:", "", "  " + r["summary"].replace("\n", "\n  ")]
        for n in r["notes"]:
            lines.append(f"- note: {n}")
        if r["errors"]:
            lines += ["- unresolved errors:", "", "```", "\n\n".join(r["errors"]), "```"]
    lines += ["", "## Model usage after this run", "", "```", router.format_status(), "```"]
    lines += ["", "## Playtest notes (fill in, then send this report back to the planner)",
              "- Output/errors from Studio:", "- What did not behave as expected:", ""]
    text = "\n".join(lines)
    (run_dir / "report.md").write_text(text, encoding="utf-8")
    (REPORTS_DIR / "latest.md").write_text(text, encoding="utf-8")


def write_studio_handoff(tasks, results, run_dir):
    done = {r["id"] for r in results if r["status"] == "ok"}
    lines = ["# Studio hand-off (for the local model driving the Studio MCP)", "",
             "Rojo has synced src/ into the place. Do ONLY the steps below. Do not rewrite scripts.",
             "Report each step's outcome and any playtest output/errors back.", ""]
    any_steps = False
    for t in tasks:
        if t["id"] in done and t.get("studio_steps"):
            any_steps = True
            lines.append(f"## {t['id']}")
            lines.extend(f"- [ ] {s}" for s in t["studio_steps"])
            lines.append("")
    if not any_steps:
        lines.append("(no studio_steps defined for completed tasks)")
    (run_dir / "studio_handoff.md").write_text("\n".join(lines), encoding="utf-8")


def make_run_dir():
    base = datetime.now().strftime("%Y%m%d-%H%M%S")
    for n in range(1, 100):
        d = REPORTS_DIR / (base if n == 1 else f"{base}-{n}")
        try:
            d.mkdir(parents=True)
            return d
        except FileExistsError:
            continue
    raise SystemExit("Could not create a report folder under reports/")


def waves(selected):
    ids = {t["id"] for t in selected}
    level = {}
    for t in selected:
        level[t["id"]] = 1 + max([level[d] for d in t.get("depends_on", []) if d in ids] or [0])
    return level


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--list", action="store_true")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--task", action="append")
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--parallel", type=int)
    ap.add_argument("--router-status", action="store_true")
    ap.add_argument("--all", action="store_true", help="with --router-status, show idle entries too")
    ap.add_argument("--review", action="store_true",
                    help="run 1-call holistic audit across SPEC, CONTRACT, and project files -> reports/review.md")
    ap.add_argument("--fix-review", action="store_true",
                    help="fix Critical/Major issues from reports/review.md, then run checks and playtests")
    ap.add_argument("--model-stats", action="store_true", help="show per-model pass/fail/latency stats")
    args = ap.parse_args()

    load_env()
    cfg = read_json(CONFIG_PATH)
    REPORTS_DIR.mkdir(exist_ok=True)
    stats = ModelStats(MODEL_STATS_PATH)

    if args.model_stats:
        print(stats.format_table())
        return 0

    try:
        router = Router(cfg, state_path=ROUTER_STATE_PATH, log=log, on_failure=stats.record_http_error)
    except RouterError as e:
        raise SystemExit(f"Config problem: {e}")

    if args.router_status:
        print(router.format_status(active_only=not args.all))
        for name, p in router.pools.items():
            print(f"pool {name}: {' -> '.join(p['entries'])} (strategy {p.get('strategy', 'priority')})")
        return

    tasks = order_tasks(read_json(TASKS_PATH)["tasks"])
    by_id = {t["id"]: t for t in tasks}
    state = read_json(STATE_PATH) if STATE_PATH.exists() else {}

    for t in tasks:
        try:
            router.resolve(target_of(t, cfg))
        except RouterError as e:
            raise SystemExit(f"Task '{t['id']}': {e}")

    if args.list:
        for t in tasks:
            print(f"{state.get(t['id'], 'pending'):8} {t['id']:24} target={target_of(t, cfg)} "
                  f"deps={t.get('depends_on', [])}")
        return

    selected = [t for t in tasks if (not args.task or t["id"] in args.task)
                and (args.force or args.task or state.get(t["id"]) != "ok")]
    spec, contract = read_text(SPEC_PATH), read_text(CONTRACT_PATH)
    if "TODO" in contract:
        print("WARNING: CONTRACT.md still contains TODO markers. Workers will guess; fix it first.")
    check_output_conflicts(tasks)
    warn_checkers()
    parallel = args.parallel or cfg.get("router", {}).get("max_parallel", 3)

    if args.dry_run:
        lv = waves(selected)
        for t in selected:
            keys, pool = router.resolve(target_of(t, cfg))
            usable = [k for k in keys if router.entries[k].static_reason is None]
            ctx = gather_context(t, by_id)
            size = len(SYSTEM_RULES) + len(spec) + len(contract) + len(build_user_prompt(t, ctx))
            kind = "pool" if pool is not None else "model"
            print(f"{t['id']}: wave {lv[t['id']]}, {kind}={target_of(t, cfg)} entries={keys} usable={usable}, "
                  f"~{size // 4} prompt tokens, outputs={t['outputs']}")
            for k in keys:
                if router.entries[k].static_reason:
                    print(f"    {k}: {router.entries[k].static_reason}")
        print(f"max parallel tasks: {parallel}")
        return

    if (args.review or args.fix_review) and not args.force and not args.task:
        if args.review:
            run_review(router, cfg, spec, contract)
        if args.fix_review:
            run_fix_review(router, cfg, tasks, spec, contract, stats=stats)
        print("\n" + router.format_status(active_only=True))
        return 0

    run_dir = make_run_dir()
    results, skipped, elapsed = run_all(selected, by_id, state, router, cfg, spec, contract, run_dir, parallel, stats=stats)
    write_report(results, run_dir, skipped, router)
    write_studio_handoff(tasks, results, run_dir)
    n_ok = sum(1 for r in results if r["status"] == "ok")
    rev = [r["id"] for r in results if r["status"] == "needs_review"]
    fld = [r["id"] for r in results if r["status"] == "failed"]
    print(
        f"\nSummary: {n_ok}/{len(selected)} ok, {len(rev)} needs_review"
        + (f" ({', '.join(rev)})" if rev else "")
        + f", {len(fld)} failed"
        + (f" ({', '.join(fld)})" if fld else "")
        + f", {len(skipped)} skipped"
        + (f" ({', '.join(skipped)})" if skipped else "")
        + f" in {elapsed:.1f}s"
    )
    print(f"\nReport: {run_dir / 'report.md'}\nStudio hand-off: {run_dir / 'studio_handoff.md'}")
    
    if args.review:
        run_review(router, cfg, spec, contract, run_dir=run_dir)
    if args.fix_review:
        run_fix_review(router, cfg, tasks, spec, contract, stats=stats, run_dir=run_dir)
    print("\n" + router.format_status(active_only=True))


if __name__ == "__main__":
    sys.exit(main())