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

from router import Exhausted, Router, RouterError

ROOT = Path(__file__).resolve().parent
CONFIG_PATH = ROOT / "pipeline.config.json"
TASKS_PATH = ROOT / "spec" / "tasks.json"
SPEC_PATH = ROOT / "spec" / "SPEC.md"
CONTRACT_PATH = ROOT / "spec" / "CONTRACT.md"
SPEC_CONTRACT_DIR = ROOT / "spec" / "contract"
BASE_CONTRACT_PATH = SPEC_CONTRACT_DIR / "base.md"
DEFAULT_PHASES_MAX_WAIT_MINUTES = 30
DEFAULT_CONTEXT_WARN_CHARS = 60000
REPORTS_DIR = ROOT / "reports"
STATE_PATH = REPORTS_DIR / "state.json"
ROUTER_STATE_PATH = REPORTS_DIR / "router_state.json"
MODEL_STATS_PATH = REPORTS_DIR / "model_stats.json"
REVIEW_PATH = REPORTS_DIR / "review.md"
FIX_REVIEW_PATH = REPORTS_DIR / "fix_review.md"
TEMPLATE_RULES_PATH = ROOT / "spec" / "TEMPLATE_RULES.md"
DOCS_DIR = ROOT / "docs"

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
SCRIPT_LINE_RE = re.compile(r"Script\s+'([^']+)',\s*Line\s+\d+", re.I)
SCRIPT_TRACE_RE = re.compile(r"^[\w.\-]+(?:\.[\w.\-]+)*:\d+:")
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
- Luau only. Line 1 of every file is --!strict. Use tabs for indentation. Do not write the file header block comment; the pipeline adds it automatically.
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
  ReplicatedStorage, ServerScriptService or StarterPlayer (Rojo owns those). Do not require anything: Studio runs
  the build script on a thread that refuses require, so copy any catalog values you need into the script as plain data.
- Parent new GUI to StarterGui, new tools to ServerStorage, world parts to Workspace.
- Start with local FORCE_REBUILD = false; build only what is missing, and rebuild everything when it is true.
- No waiting, no yielding, no network. End with: print("BUILD_OK")

Output format (nothing else outside these blocks):
=== FILE: <exact path from REQUIRED OUTPUTS> ===
<complete file contents, no markdown fences>
=== END FILE ===
(one block per required file)
=== SUMMARY ===
PURPOSE: <one sentence>
HOW TO CHANGE: <one or two sentences>
HOW TO ADD: <one or two sentences, or none>
<optional 1-5 lines: public functions/events exposed, assumptions, anything the reviewer must check or any gap in the contract>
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
    "PURPOSE: <one sentence>\n"
    "HOW TO CHANGE: <one or two sentences>\n"
    "HOW TO ADD: <one or two sentences, or none>\n"
    "<optional notes>\n"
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


def attempt_log_lines(err_text, head_chars=100, detail_lines=3, detail_chars=200):
    # The first line names the check ("Selene (lint):"), the reason is on the lines after it, so the
    # attempt log would otherwise print the header and nothing else.
    lines = [ln.strip() for ln in (err_text or "").splitlines() if ln.strip()]
    if not lines:
        return []
    return [lines[0][:head_chars]] + [ln[:detail_chars] for ln in lines[1:1 + detail_lines]]

ASSISTANT_FRAME_RE = re.compile(r"(?:[^\s:]*\.rbxm\.[^\s:]+|Assistant\.[^\s:]+):\d+:\s*")


def strip_studio_frames(s):
    # Studio wraps an error in its own frames, e.g.
    # "...ExecuteLuauTool:101: sabuiltin_Assistant...CommandExecution:54: <the real message>".
    # Drop them so the message that explains the failure survives the log's line limit.
    for _ in range(4):
        new = ASSISTANT_FRAME_RE.sub("", s)
        if new == s:
            break
        s = new
    return s


def log_studio_console_summary(tid, label, text, ok, expected=()):
    if ok:
        extra = ", ".join(expected) if expected else "BUILD_OK"
        log(f"[{tid}] {label} PASS: {extra}")
        return
    lines = []
    for raw in (text or "").splitlines():
        s = STUDIO_TS_RE.sub("", STUDIO_SUFFIX_RE.sub("", raw.strip())).strip()
        s = strip_studio_frames(s)
        if s and CONSOLE_ERR_RE.search(s):
            lines.append(s[:240])
    for ln in lines[:4]:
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


EXPORT_FN_RE = re.compile(r"^(?:local\s+)?function\s+[A-Za-z_][A-Za-z0-9_]*[.:]([A-Za-z_][A-Za-z0-9_]*)\s*\(")
EXPORT_ASSIGN_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*\.([A-Za-z_][A-Za-z0-9_]*)\s*=(?!=)")
EXPORT_TYPE_RE = re.compile(r"^export\s+type\s+([A-Za-z_][A-Za-z0-9_]*)")


def extract_exported_names(text):
    """Extract exported function, field, and type names from Luau source."""
    names = []
    seen = set()
    cleaned = strip_luau_comments_and_strings(text)
    for line in cleaned.splitlines():
        s = line.strip()
        if not s:
            continue
        for rx in (EXPORT_FN_RE, EXPORT_ASSIGN_RE, EXPORT_TYPE_RE):
            m = rx.match(s)
            if m:
                n = m.group(1)
                if n not in seen:
                    seen.add(n)
                    names.append(n)
                break
    return names


def extract_digest(rel, text):
    """Return a compact digest (PURPOSE, USES, exported names) or None if no valid header exists."""
    hdr, errs = parse_header(text)
    if not hdr or errs:
        return None
    exports = extract_exported_names(text)
    exports_s = ", ".join(exports) if exports else "none"
    return (
        f"-- DIGEST: {rel}\n"
        f"-- PURPOSE: {hdr['PURPOSE']}\n"
        f"-- USES: {hdr['USES']}\n"
        f"-- EXPORTS: {exports_s}"
    )


def gather_context(task, tasks_by_id, root=ROOT):
    files = {}
    task_ph = int(task.get("phase", 1))
    explicit_ctx = set(task.get("context_files", []))
    for rel in task.get("context_files", []):
        text = read_text(root / rel)
        if text:
            files[rel] = text
    for dep in task.get("depends_on", []):
        dep_task = tasks_by_id[dep]
        dep_ph = int(dep_task.get("phase", 1))
        for rel in dep_task.get("outputs", []):
            if rel in files:
                continue
            text = read_text(root / rel)
            if not text:
                continue
            if dep_ph < task_ph and rel not in explicit_ctx:
                digest = extract_digest(rel, text)
                files[rel] = digest if digest is not None else text
            else:
                files[rel] = text
    for rel in task["outputs"]:
        if rel in files:
            continue
        text = read_text(root / rel)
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


FAILURE_KINDS = ("format", "check", "build", "playtest", "gap", "infra", "unknown")
SUPERVISOR_SKIP_KINDS = frozenset({"format"})
ESCALATE_ALWAYS = False


class Failure(str):
    """An error message that also carries the stage that produced it.

    A str subclass, so joins, reports, logs and JSON keep working unchanged, while routing reads
    .kind instead of parsing the text. Tag at the call site that knows the producer, never by
    matching words: parse_response -> format, run_checks and template checks -> check,
    studio_exec -> build, playtest -> playtest, router and transport -> infra.
    """

    kind = "unknown"

    def __new__(cls, kind, text):
        obj = super().__new__(cls, str(text))
        obj.kind = kind
        return obj


def fail(kind, text):
    return Failure(kind, text)


def tag(kind, items):
    """Mark a producer's error list with its kind, leaving already-tagged entries alone."""
    return [i if isinstance(i, Failure) else fail(kind, i) for i in items or ()]


def failure_kinds(items):
    return [getattr(i, "kind", "unknown") for i in items or ()]


def note_failure_kinds(result, items):
    """Keep every class of failure this task hit, so the report shows why it retried."""
    seen = result.setdefault("failure_kinds_seen", [])
    for k in failure_kinds(items):
        if k not in seen:
            seen.append(k)


def supervisor_skip_reason(items, wrote_files=False):
    """Why a supervisor pass cannot help, or '' to escalate as before.

    Only when the last attempt did write files, so the work exists on disk and was judged by the
    checks, and everything left is a complaint about the reply's shape rather than its code. A
    reply that returned nothing still escalates: the supervisor is the last chance there.
    """
    if not wrote_files:
        return ""
    kinds = set(failure_kinds(items))
    if kinds and kinds <= SUPERVISOR_SKIP_KINDS:
        return "every failure is " + ", ".join(sorted(kinds)) + "; there is no code to diagnose"
    return ""


def subset_allowed(task):
    """A partial reply may count only where declared tests prove the files it did not resend."""
    return bool((task.get("playtest") or {}).get("tests"))


def subset_problem(files, missing):
    """The format complaint a subset reply cannot escape, or None.

    A block left out is fine when the file is already on disk: the work exists and the checks and
    playtest still see it. A block left out of a reply that also carries no files, or for a file
    nobody has written yet, is still a format failure.
    """
    if not files:
        return fail("format", "The reply contained no file blocks.")
    absent = [p for p in missing if not (ROOT / p).exists()]
    if absent:
        return fail("format", "No block returned and not on disk: " + ", ".join(absent))
    return None


def parse_response(text, allowed, allow_subset=False):
    files, problems = {}, []
    for m in FILE_RE.finditer(text):
        path = clean_path(m.group("path"))
        body = m.group("body")
        if path is None or path not in allowed:
            problems.append(fail("format", f"File '{m.group('path').strip()}' is not one of the required outputs; ignored."))
            continue
        body = re.sub(r"^```[a-zA-Z]*\n|\n```$", "", body.strip("\n")) + "\n"
        files[path] = body
    missing = [p for p in allowed if p not in files]
    if missing and not allow_subset:
        problems.append(fail("format", "Missing required file blocks: " + ", ".join(missing)))
    s = SUMMARY_RE.search(text)
    summary = s.group("body").strip() if s else "(no summary returned)"
    return files, summary, problems, missing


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


def _build_script_owner_index(tasks):
    by_subpath, by_stem = {}, {}
    for t in tasks or ():
        tid = t["id"]
        for o in t.get("outputs", []):
            rel = clean_path(o)
            if not rel or not rel.startswith("src/"):
                continue
            parts = rel.split("/")[1:]  # drop 'src'
            last = parts[-1]
            for suf in (".server.luau", ".client.luau", ".luau"):
                if last.endswith(suf):
                    last = last[:-len(suf)]
                    break
            if last == "init" and len(parts) >= 2:
                segs = tuple(p.lower() for p in parts[:-1])
                stem = parts[-2].lower()
            else:
                segs = tuple(p.lower() for p in parts[:-1] + [last])
                stem = last.lower()
            by_subpath.setdefault(segs, []).append(tid)
            by_stem.setdefault(stem, []).append(tid)
    return by_subpath, by_stem


def _resolve_script_owner(studio_path, by_subpath, by_stem, default_owner):
    if not studio_path:
        return default_owner
    raw = studio_path.strip()
    if raw.startswith("src/"):
        raw = raw[4:]
    segs = [s.lower() for s in re.split(r"[./]", raw) if s]
    if segs and segs[-1] in ("luau", "server", "client"):
        segs.pop()
    if segs and segs[-1] in ("server", "client"):
        segs.pop()
    for n in range(len(segs), 0, -1):
        sub = tuple(segs[-n:])
        if len(sub) >= 2 and sub in by_subpath:
            return by_subpath[sub][0]
    if segs and segs[-1] in by_stem and len(set(by_stem[segs[-1]])) == 1:
        return by_stem[segs[-1]][0]
    return default_owner


PATH_MENTION_RE = re.compile(r"\b((?:src|studio)/[A-Za-z0-9_./-]+\.luau)\b")
ON_ENTRY_RE = re.compile(r"\bon\s+([A-Za-z][A-Za-z0-9_]*)\b")


def declared_playtest_names(tasks):
    """Every test name any task declares under 'playtest'."""
    names = set()
    for t in tasks or ():
        for n in (t.get("playtest") or {}).get("tests") or ():
            if n:
                names.add(str(n).lower())
    return names


def attribute_failure(text, tasks, current_task_id):
    """Return (owner_id, evidence) when a failure names exactly one other task's file, else None.

    Reporting only: this never changes what runs. Two explicit shapes are accepted, never free
    text: a src/ or studio/ path, and the 'on <Entry>' tail of a PIPELINE_FAIL line. Anything
    ambiguous (no owner, the current task's own file, or more than one owner) returns None, so an
    ordinary error is never blamed on another task.
    """
    if not text or not tasks:
        return None
    by_path = {}
    for t in tasks:
        for o in t.get("outputs", []):
            rel = clean_path(o)
            if rel:
                by_path[rel.lower()] = t["id"]
    by_subpath, by_stem = _build_script_owner_index(tasks)
    test_names = declared_playtest_names(tasks)
    found = {}
    for m in PATH_MENTION_RE.finditer(text):
        rel = clean_path(m.group(1))
        if not rel:
            continue
        owner = by_path.get(rel.lower()) or _resolve_script_owner(rel, by_subpath, by_stem, None)
        if owner and owner != current_task_id:
            found.setdefault(owner, m.group(1))
    for line in text.splitlines():
        if "PIPELINE_FAIL" not in line:
            continue
        for om in ON_ENTRY_RE.finditer(line):
            stem = om.group(1).lower()
            if stem in test_names:
                continue
            owners = set(by_stem.get(stem) or ())
            if len(owners) == 1:
                owner = next(iter(owners))
                if owner != current_task_id:
                    found.setdefault(owner, f"on {om.group(1)}")
    if len(found) != 1:
        return None
    owner, evidence = next(iter(found.items()))
    return owner, evidence


def scan_playtest_log(console, tasks, current_task_id):
    """Scan Studio playtest Output text (17.1). Return (errors_by_owner, warnings)."""
    by_subpath, by_stem = _build_script_owner_index(tasks)
    raw_lines = (console or "").splitlines()
    errors_by_owner, warnings = {}, []
    prev_error_line = None
    i = 0
    while i < len(raw_lines):
        clean = STUDIO_TS_RE.sub("", raw_lines[i].strip()).strip()
        if not clean:
            i += 1
            continue
        body = STUDIO_SUFFIX_RE.sub("", clean).strip()
        if body.startswith("ContentId:") and "failed due to" in body:
            warnings.append(clean)
            prev_error_line = None
            i += 1
            continue
        if body.startswith(("PIPELINE_PASS", "PIPELINE_FAIL", "PIPELINE_DONE", "ContentId:")):
            prev_error_line = None
            i += 1
            continue

        is_inf = body.startswith("Infinite yield possible on")
        is_member = " is not a valid member of " in body
        is_stack = body.startswith("Stack Begin") and prev_error_line is not None
        if is_inf or is_member or is_stack:
            incident = [prev_error_line, clean] if is_stack else [clean]
            studio_path = None
            j = i + 1
            if not is_stack and j < len(raw_lines):
                nxt = STUDIO_TS_RE.sub("", raw_lines[j].strip()).strip()
                if STUDIO_SUFFIX_RE.sub("", nxt).strip().startswith("Stack Begin"):
                    incident.append(nxt)
                    j += 1
            if is_stack or len(incident) > 1:
                while j < len(raw_lines):
                    st_ln = STUDIO_TS_RE.sub("", raw_lines[j].strip()).strip()
                    st_body = STUDIO_SUFFIX_RE.sub("", st_ln).strip()
                    m_sc = SCRIPT_LINE_RE.search(st_body)
                    if m_sc:
                        if studio_path is None:
                            studio_path = m_sc.group(1)
                        incident.append(st_ln)
                        j += 1
                        continue
                    if st_body.startswith("Stack End"):
                        incident.append(st_ln)
                        j += 1
                        break
                    break
            if studio_path is None:
                m_suf = re.search(r"[ \t]{2}-[ \t]{2}(?:Client|Server)[ \t]+-[ \t]+([^:\r\n]+):\d+", clean)
                if m_suf:
                    studio_path = m_suf.group(1).strip()
                else:
                    m_pre = re.match(r"^([\w.\-]+(?:\.[\w.\-]+)*):\d+:", incident[0])
                    if m_pre:
                        studio_path = m_pre.group(1)
            owner = _resolve_script_owner(studio_path, by_subpath, by_stem, current_task_id)
            errors_by_owner.setdefault(owner, []).extend(incident)
            prev_error_line = None
            i = j if j > i else i + 1
            continue

        if CONSOLE_ERR_RE.search(body) or SCRIPT_TRACE_RE.match(body):
            prev_error_line = clean
        else:
            prev_error_line = None
        i += 1
    return errors_by_owner, warnings


def playtest_step(task, cfg, raw_dir, attempt, result, tasks=(), state=None, state_lock=None):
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
    if status == "no_result":
        result.update(status="needs_review", playtest="no result", errors=[
            "Playtest gave no usable result: " + detail + ". Check Studio, the Rojo connection and the "
            "local model. Asking the cloud model again cannot fix this."])
        return "stop"

    errors_by_owner, log_warns = scan_playtest_log(console, tasks, task["id"])
    if status != "pass":
        blame = attribute_failure(console, tasks, task["id"])
        if blame:
            result["blame"] = {"owner": blame[0], "evidence": blame[1], "stage": "playtest"}
            result["notes"].append(
                f"blame: {blame[0]} ({blame[1]}); reporting only, nothing is re-queued"
            )
            log(f"[{task['id']}] blame: {blame[0]} ({blame[1]})")
    result["playtest_log_warnings"] = log_warns
    for w in log_warns:
        log(f"[{task['id']}] playtest log WARNING: {w}")
    own_errors = errors_by_owner.get(task["id"], [])
    other_errors = {oid: lns for oid, lns in errors_by_owner.items() if oid != task["id"]}
    for oid, lns in errors_by_owner.items():
        log(f"[{task['id']}] playtest log ERROR (owner={oid}): {lns[0]}")

    if other_errors:
        note = f"errors owned by another task: {', '.join(sorted(other_errors))}"
        if note not in result["notes"]:
            result["notes"].append(note)
        dest_other = result.setdefault("other_task_log_errors", {})
        for oid, lns in other_errors.items():
            cur = dest_other.setdefault(oid, [])
            for ln in lns:
                if ln not in cur:
                    cur.append(ln)

    if own_errors:
        result["playtest_log_scan"] = f"ERROR ({len(own_errors)} line(s))"
    elif other_errors:
        result["playtest_log_scan"] = f"errors owned by another task: {', '.join(sorted(other_errors))}"
    elif log_warns:
        result["playtest_log_scan"] = f"WARNING ({len(log_warns)})"
    else:
        result["playtest_log_scan"] = "pass"

    if status == "pass" and not own_errors:
        result["playtest"] = "pass"
        log(f"[{task['id']}] playtest PASS: {', '.join(expected) or 'ok'} ({dt:.1f}s)")
        return None
    log_studio_console_summary(task["id"], "playtest", console, False, expected)
    result["playtest"] = f"fail (round {attempt})"
    parts = ["Playtest FAILED. The files passed the file checks, then ran in Studio."]
    if status == "fail":
        parts.append("The test script reported:\n" + detail)
    if own_errors:
        parts.append("Playtest Output errors owned by this task:\n" + "\n".join(own_errors))
    return "\n".join(parts)


def reverify_failed_playtests(results, by_id, cfg, run_dir, tasks=(), state=None):
    """Replay the playtest once for tasks whose last round failed only the playtest.

    Every playtest runs the whole project's test scripts, and tasks run in parallel, so an early
    task is judged while a later task has not written its modules yet, or while another task is
    rewriting a file the test loads. Once the queue is drained, replay each such playtest once on
    the finished tree. No model call is made: a pass is a pass, and a fail keeps fresh evidence.
    """
    if not results:
        return [], []
    state = state if state is not None else {}
    raw_dir = run_dir / "raw"
    replayed = []
    for r in results:
        if r.get("status") != "needs_review":
            continue
        task = by_id.get(r.get("id"))
        if not task or not (task.get("playtest") or {}).get("tests"):
            continue
        kinds = set(r.get("failure_kinds") or [])
        if "playtest" not in kinds or kinds & {"check", "format", "build", "infra"}:
            continue
        if not str(r.get("playtest") or "").startswith("fail"):
            continue
        attempt = int(r.get("attempts") or 0) + 1
        r.pop("other_task_log_errors", None)
        log(f"[{r['id']}] re-verifying the playtest on the finished tree (round {attempt})...")
        outcome = playtest_step(task, cfg, raw_dir, attempt, r, tasks=tasks, state=state)
        if outcome == "stop":
            r["reverified"] = "fail"
            r["notes"].append(
                f"re-verified after the queue drained: the replay could not run (round {attempt})"
            )
            continue
        if outcome is None and r.get("playtest") == "pass":
            r["status"] = "ok"
            r["playtest"] = "pass (re-verified after the run)"
            r["errors"] = []
            r["failure_kinds"] = []
            r["reverified"] = "pass"
            r["notes"].append(
                f"re-verified after the queue drained: playtest passed (round {attempt}); "
                "the earlier failure was judged on a half-written tree"
            )
            state[r["id"]] = "ok"
            own_pe = state.get("_playtest_errors")
            if isinstance(own_pe, dict):
                own_pe.pop(r["id"], None)
                if not own_pe:
                    state.pop("_playtest_errors", None)
            own_src = state.get("_playtest_error_sources")
            if isinstance(own_src, dict):
                own_src.pop(r["id"], None)
                if not own_src:
                    state.pop("_playtest_error_sources", None)
            replayed.append(r["id"])
            log(f"[{r['id']}] re-verified: playtest PASS")
        elif outcome:
            r["errors"] = [fail("playtest", outcome)]
            r["failure_kinds"] = failure_kinds(r["errors"])
            r["reverified"] = "fail"
            r["notes"].append(
                f"re-verified after the queue drained: still failing (round {attempt})"
            )
            log(f"[{r['id']}] re-verified: still failing")
        for oid, lines in (r.get("other_task_log_errors") or {}).items():
            pe = state.setdefault("_playtest_errors", {})
            cur = pe.setdefault(oid, [])
            for ln in lines:
                if ln not in cur:
                    cur.append(ln)
            srcs = state.setdefault("_playtest_error_sources", {}).setdefault(oid, [])
            if r["id"] not in srcs:
                srcs.append(r["id"])
            state[oid] = "needs_review"
            owner = next((x for x in results if x.get("id") == oid), None)
            if owner is not None:
                owner["status"] = "needs_review"
                owner.setdefault("errors", []).extend(lines)

    # A cross-task mark is only cleared when the log that reported it has been replayed clean and
    # the owner itself is not failing: its files were checked and passed, only the log blamed it.
    replayed_pass = set(replayed)
    still_logged = set()
    for r in results:
        still_logged.update((r.get("other_task_log_errors") or {}).keys())
    pe = state.get("_playtest_errors")
    sources = state.get("_playtest_error_sources") or {}
    cleared = []
    if isinstance(pe, dict):
        for oid in list(pe):
            if oid in still_logged:
                continue
            src = set(sources.get(oid) or ())
            if not src or not src <= replayed_pass:
                continue
            owner = next((x for x in results if x.get("id") == oid), None)
            if owner is None or owner.get("status") != "needs_review":
                continue
            if owner.get("failure_kinds") or owner.get("playtest") or owner.get("studio_build"):
                continue
            old = [str(x).splitlines()[0] for x in (owner.get("errors") or ()) if str(x).strip()]
            owner["status"] = "ok"
            owner["errors"] = []
            owner["failure_kinds"] = []
            owner["reverified"] = "cleared"
            owner.setdefault("notes", []).append(
                "cross-task playtest mark cleared: the log that reported it now passes "
                f"(replayed: {', '.join(sorted(src))})"
            )
            if old:
                owner["notes"].append("cleared lines: " + " | ".join(old[:3]))
            del pe[oid]
            sources.pop(oid, None)
            state[oid] = "ok"
            cleared.append(oid)
            log(f"[{oid}] cross-task playtest mark cleared")
        if not pe:
            state.pop("_playtest_errors", None)
        if isinstance(state.get("_playtest_error_sources"), dict) and not state["_playtest_error_sources"]:
            state.pop("_playtest_error_sources", None)
    return replayed, cleared


BUILD_SCRIPT_DENY = [
    (re.compile(r"\.Source\b"), ".Source (script contents)"),
    (re.compile(r"\bloadstring\b"), "loadstring"),
    (re.compile(r"[\"'](?:Script|LocalScript|ModuleScript)[\"']"), "a Script, LocalScript or ModuleScript class name"),
    (re.compile(r"\b(?:HttpService|MarketplaceService|DataStoreService)\b"), "a network or data service"),
]

# A build script may not touch a Rojo-managed service at all. Studio runs the script through
# execute_luau, which refuses to require or read a place module ("The current thread cannot
# require ..."), so a build script that reads the catalog fails inside Studio with an opaque
# error. The scan refuses the attempt here, says why, and the model copies the values instead.
ROJO_SERVICE_DENY = (re.compile(r"\b(?:ServerScriptService|ReplicatedStorage|StarterPlayer|StarterPlayerScripts)\b"),
                     "a Rojo-managed service")
ROJO_SERVICE_HINT = ("Studio's execute_luau runs on a thread that refuses require, so copy the values you "
                    "need (for example the arena entries) into the script as plain data.")


def scan_build_script(text):
    # Comments are not code: a comment that names a service is not a use of it.
    scan_text = strip_luau_comments_and_strings(text, keep_strings=True)
    problems = []
    for rx, what in BUILD_SCRIPT_DENY + [ROJO_SERVICE_DENY]:
        if rx.search(scan_text):
            msg = f"Build script uses {what}, which is not allowed. Remove it."
            if what == ROJO_SERVICE_DENY[1]:
                msg += "\n" + ROJO_SERVICE_HINT
            problems.append(msg)
    return problems


FORCE_REBUILD_FALSE_RE = re.compile(r"^([ \t]*)local[ \t]+FORCE_REBUILD[ \t]*=[ \t]*false([ \t]*(?:--.*)?)$")


def check_force_rebuild_line(text):
    stripped = strip_luau_comments_and_strings(text)
    orig_lines = text.splitlines()
    first_idx = None
    for i, s_ln in enumerate(stripped.splitlines()):
        if s_ln.strip():
            first_idx = i
            break
    if first_idx is None or first_idx >= len(orig_lines):
        return None, "missing 'local FORCE_REBUILD = false' as first code line after header"
    if not FORCE_REBUILD_FALSE_RE.match(orig_lines[first_idx]):
        return None, "first code line after header must be 'local FORCE_REBUILD = false'"
    return first_idx, None


def apply_force_rebuild(text):
    idx, err = check_force_rebuild_line(text)
    if err:
        return None, err
    lines = text.splitlines(keepends=True)
    line = lines[idx]
    eol = "\r\n" if line.endswith("\r\n") else ("\n" if line.endswith("\n") else "")
    core = line[:-len(eol)] if eol else line
    m = FORCE_REBUILD_FALSE_RE.match(core)
    lines[idx] = f"{m.group(1)}local FORCE_REBUILD = true{m.group(2)}{eol}"
    return "".join(lines), None


def exec_step(task, cfg, raw_dir, attempt, result, force_build=False):
    spec = task["studio_exec"]
    script = clean_path(spec.get("script", ""))
    if script is None or script not in task["outputs"]:
        result.update(status="failed", errors=[f"Task '{task['id']}': studio_exec.script must be one of its outputs "
                                               "and be a .luau path under studio/."])
        return "stop"
    raw_text = read_text(ROOT / script)
    denied = scan_build_script(raw_text)
    if denied:
        result["studio_build"] = f"refused (round {attempt})"
        return "Studio build NOT run. " + " ".join(denied)
    ecfg = cfg.get("studio_exec") or {}
    template = ecfg.get("command")
    if not template:
        result.update(status="needs_review", studio_build="not configured", errors=[
            'This task has "studio_exec" but pipeline.config.json has no studio_exec.command.'])
        return "stop"
    send_script = script
    tmp_script = None
    if force_build:
        patched, err = apply_force_rebuild(raw_text)
        if err:
            msg = f"ERROR: {script}: {err}"
            log(f"[{task['id']}] {msg}")
            result.update(status="needs_review", studio_build=f"refused (round {attempt})", errors=[msg])
            return "stop"
        raw_dir.mkdir(parents=True, exist_ok=True)
        tmp_script = raw_dir / f"{task['id']}.exec{attempt}.force_build.luau"
        tmp_script.write_text(patched, encoding="utf-8")
        try:
            send_script = tmp_script.relative_to(ROOT).as_posix()
        except ValueError:
            send_script = str(tmp_script)
    cmd = [str(c).replace("{task_id}", task["id"]).replace("{script}", send_script) for c in template]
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
    finally:
        if tmp_script is not None and tmp_script.exists():
            tmp_script.unlink()
    out_file = raw_dir / f"{task['id']}.exec{attempt}.txt"
    out_file.write_text(r.stdout + "\n--- stderr ---\n" + r.stderr, encoding="utf-8")
    if r.returncode == 0:
        result["studio_build"] = "built"
        if force_build:
            result["forced_rebuild"] = True
        log(f"[{task['id']}] studio_exec: BUILD_OK ({time.monotonic() - t0:.1f}s)")
        return None
    if r.returncode == 2:
        result["studio_build"] = f"script error (round {attempt})"
        log_studio_console_summary(task["id"], "studio_exec", r.stdout or r.stderr, False)
        log(f"[{task['id']}]   full output: {out_file}")
        return ("Studio build FAILED. The build script ran in Studio and reported:\n"
                + (r.stdout.strip() or r.stderr.strip())[-CONSOLE_TAIL_CHARS:])
    result.update(status="needs_review", studio_build="could not run", errors=[
        f"The studio_exec command exited with code {r.returncode}: {(r.stderr.strip() or r.stdout.strip())[:400]}"])
    return "stop"

HEADER_LABELS = (
    "FILE",
    "OWNER TASK",
    "KIND",
    "PURPOSE",
    "USES",
    "VALUES USED",
    "HOW TO CHANGE",
    "HOW TO ADD",
)
VALID_KINDS = {"core", "values", "catalog", "variant", "test", "build"}
LABEL_LINE_RE = re.compile(
    r"^(FILE|OWNER TASK|KIND|PURPOSE|USES|VALUES USED|HOW TO CHANGE|HOW TO ADD):(.*)$"
)
CONFIG_FIELD_RE = re.compile(r"^(?:[A-Za-z_][A-Za-z0-9_]*\.)?([A-Za-z_][A-Za-z0-9_]*)\s*=(?!=)")
CONFIG_IGNORE_RE = re.compile(r"^(?:local|type|export)\b")
CONFIG_REF_RE = re.compile(r"\bConfig\.([A-Za-z_][A-Za-z0-9_]*)")
NUM_LIT_RE = re.compile(
    r"(?<![A-Za-z0-9_.])"
    r"(?:0[xX][0-9A-Fa-f_]+|0[bB][01_]+|(?:\d[\d_]*(?:\.\d[\d_]*)?|\.\d[\d_]*)(?:[eE][+-]?\d[\d_]*)?)"
)
ALLOWED_LITERALS = {"0", "1", "2", "-1"}
LUAU_UNARY_BEFORE_KW = {"return", "and", "or", "not", "then", "else", "elseif", "do", "until", "in"}
MODULES_HEADING_RE = re.compile(r"^#{1,6}\s+Modules\b.*$")
ANY_HEADING_RE = re.compile(r"^#{1,6}\s+")


def load_template_rules():
    if not TEMPLATE_RULES_PATH.exists():
        raise SystemExit(f"Missing required template rules file: {TEMPLATE_RULES_PATH}")
    text = TEMPLATE_RULES_PATH.read_text(encoding="utf-8").strip()
    if len(text) > 3000:
        log(f"WARNING: {TEMPLATE_RULES_PATH.name} is {len(text)} chars (max 3000).")
    return text


def strip_luau_comments_and_strings(text, keep_strings=False):
    out = []
    i, n = 0, len(text)
    while i < n:
        ch = text[i]
        if ch == "-" and i + 1 < n and text[i + 1] == "-":
            j = i + 2
            if j < n and text[j] == "[":
                k = j + 1
                while k < n and text[k] == "=":
                    k += 1
                if k < n and text[k] == "[":
                    close = "]" + ("=" * (k - j - 1)) + "]"
                    end = text.find(close, k + 1)
                    end = n if end == -1 else end + len(close)
                    out.append("".join("\n" if c == "\n" else " " for c in text[i:end]))
                    i = end
                    continue
            end = text.find("\n", i)
            end = n if end == -1 else end
            out.append(" " * (end - i))
            i = end
            continue
        if ch == "[":
            k = i + 1
            while k < n and text[k] == "=":
                k += 1
            if k < n and text[k] == "[":
                close = "]" + ("=" * (k - i - 1)) + "]"
                end = text.find(close, k + 1)
                end = n if end == -1 else end + len(close)
                out.append("".join("\n" if c == "\n" else " " for c in text[i:end]))
                i = end
                continue
        if ch in ('"', "'"):
            q = ch
            j = i + 1
            while j < n:
                c = text[j]
                if c == "\\":
                    j += 2
                    continue
                if c == q or c == "\n":
                    if c == q:
                        j += 1
                    break
                j += 1
            out.append(text[i:j] if keep_strings else "".join("\n" if c == "\n" else " " for c in text[i:j]))
            i = j
            continue
        out.append(ch)
        i += 1
    return "".join(out)


def parse_header(text, expected_path=None, expected_owner=None):
    lines = text.splitlines()
    errs = []
    if not lines or lines[0].rstrip() != "--!strict":
        errs.append("line 1 must be '--!strict'")
    if len(lines) < 2 or not lines[1].startswith("--[["):
        errs.append("line 2 must start header block comment '--[['")
        return None, errs

    body_lines = []
    first_rest = lines[1][4:]
    if "]]" in first_rest:
        before, _ = first_rest.split("]]", 1)
        if before.strip():
            body_lines.append(before)
        closed = True
    else:
        if first_rest.strip():
            body_lines.append(first_rest)
        closed = False
        for ln in lines[2:]:
            if "]]" in ln:
                before, _ = ln.split("]]", 1)
                if before.strip():
                    body_lines.append(before)
                closed = True
                break
            body_lines.append(ln)
    if not closed:
        errs.append("header block comment is missing closing ']]'")
        return None, errs

    counts = {k: 0 for k in HEADER_LABELS}
    values = {}
    current_label = None
    for raw in body_lines:
        m = LABEL_LINE_RE.match(raw)
        if m:
            lbl, rest = m.group(1), m.group(2).strip()
            counts[lbl] += 1
            current_label = lbl
            values[lbl] = [rest] if rest else []
        elif current_label is not None and raw.strip():
            values[current_label].append(raw.strip())

    parsed = {}
    for lbl in HEADER_LABELS:
        if counts[lbl] == 0:
            errs.append(f"missing header label '{lbl}:'")
        elif counts[lbl] > 1:
            errs.append(f"duplicate header label '{lbl}:'")
        else:
            val = " ".join(values.get(lbl, [])).strip()
            if not val:
                errs.append(f"empty value for header label '{lbl}:'")
            else:
                parsed[lbl] = val

    if expected_path is not None and "FILE" in parsed and parsed["FILE"] != expected_path:
        errs.append(f"FILE '{parsed['FILE']}' does not match '{expected_path}'")
    if expected_owner is not None and "OWNER TASK" in parsed and parsed["OWNER TASK"] != expected_owner:
        errs.append(f"OWNER TASK '{parsed['OWNER TASK']}' does not match '{expected_owner}'")
    if "KIND" in parsed and parsed["KIND"] not in VALID_KINDS:
        errs.append(f"KIND '{parsed['KIND']}' must be one of: {', '.join(sorted(VALID_KINDS))}")
    if expected_path is not None and Path(expected_path).name == "init.luau" and parsed.get("KIND") != "core":
        errs.append(f"file named init.luau must have KIND 'core' (got '{parsed.get('KIND', '')}')")

    if errs:
        return None, errs
    return parsed, []


def check_headers(files_dict, expected_owner=None, owner_by_path=None):
    headers, errors = {}, []
    for rel, text in files_dict.items():
        owner = owner_by_path.get(rel) if owner_by_path is not None else expected_owner
        hdr, errs = parse_header(text, expected_path=rel, expected_owner=owner)
        if hdr is not None:
            headers[rel] = hdr
        for e in errs:
            errors.append(f"header check: {rel}: {e}")
    return headers, errors


def config_source_files(root=ROOT):
    cfg_dir = root / "src" / "shared" / "Config"
    cfg_file = root / "src" / "shared" / "Config.luau"
    if cfg_dir.is_dir():
        return sorted(cfg_dir.rglob("*.luau")), cfg_dir
    if cfg_file.is_file():
        return [cfg_file], cfg_file
    return [], None


def is_config_pending(tasks, state, state_lock=None):
    for t in tasks or ():
        outs = t.get("outputs", [])
        if any(
            (clean_path(o) or "").startswith("src/shared/Config/")
            or clean_path(o) == "src/shared/Config.luau"
            for o in outs
        ):
            if state_lock:
                with state_lock:
                    ok = state.get(t["id"]) == "ok"
            else:
                ok = state.get(t["id"]) == "ok"
            if not ok:
                return True
    return False


def load_config_fields(root=ROOT):
    paths, src = config_source_files(root)
    if src is None:
        return {}, [], False
    if not paths:
        return {}, [f"config check: {src.relative_to(root).as_posix()}: Config folder has no .luau files"], True
    fields, errors = {}, []
    for p in paths:
        rel = p.relative_to(root).as_posix()
        try:
            raw = p.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError) as e:
            errors.append(f"config check: {rel}: cannot read Config source: {e}")
            continue
        cleaned = strip_luau_comments_and_strings(raw)
        for line in cleaned.splitlines():
            s = line.lstrip(" \t")
            if not s or s.startswith("--") or CONFIG_IGNORE_RE.match(s):
                continue
            m = CONFIG_FIELD_RE.match(s)
            if m:
                fields.setdefault(m.group(1), rel)
    return fields, errors, True


def parse_values_used(raw_val):
    if not raw_val or raw_val.strip().lower() == "none":
        return []
    return [part.strip() for part in raw_val.split(",") if part.strip() and part.strip().lower() != "none"]


def infer_kind(rel):
    p = rel.replace("\\", "/")
    if Path(p).name == "init.luau":
        return "core"
    if "/Config/" in f"/{p}":
        return "values"
    if "/Catalog/" in f"/{p}":
        return "catalog"
    if "/Variants/" in f"/{p}":
        return "variant"
    if "/tests/" in f"/{p}":
        return "test"
    if p.startswith("studio/") or "/build/" in f"/{p}":
        return "build"
    return "core"


def strip_luau_comments(text):
    out = []
    i, n = 0, len(text)
    while i < n:
        ch = text[i]
        if ch == "-" and i + 1 < n and text[i + 1] == "-":
            j = i + 2
            if j < n and text[j] == "[":
                k = j + 1
                while k < n and text[k] == "=":
                    k += 1
                if k < n and text[k] == "[":
                    close = "]" + ("=" * (k - j - 1)) + "]"
                    end = text.find(close, k + 1)
                    end = n if end == -1 else end + len(close)
                    out.append("".join("\n" if c == "\n" else " " for c in text[i:end]))
                    i = end
                    continue
            end = text.find("\n", i)
            end = n if end == -1 else end
            out.append(" " * (end - i))
            i = end
            continue
        if ch == "[":
            k = i + 1
            while k < n and text[k] == "=":
                k += 1
            if k < n and text[k] == "[":
                close = "]" + ("=" * (k - i - 1)) + "]"
                end = text.find(close, k + 1)
                end = n if end == -1 else end + len(close)
                out.append(text[i:end])
                i = end
                continue
        if ch in ('"', "'"):
            q = ch
            j = i + 1
            while j < n:
                c = text[j]
                if c == "\\":
                    j += 2
                    continue
                if c == q or c == "\n":
                    if c == q:
                        j += 1
                    break
                j += 1
            out.append(text[i:j])
            i = j
            continue
        out.append(ch)
        i += 1
    return "".join(out)


REQUIRE_CALL_RE = re.compile(r"\brequire\s*\(")
STR_LIT_RE = re.compile(r"""(['"])((?:\\.|(?!\1).)*)\1""")
SUMMARY_FIELD_RE = re.compile(r"^(PURPOSE|HOW TO CHANGE|HOW TO ADD)\s*:\s*(.*)$", re.I)


def scan_uses(text):
    no_comments = strip_luau_comments(text)
    uses, seen = [], set()
    for m in REQUIRE_CALL_RE.finditer(no_comments):
        i = m.end()
        depth = 1
        in_str = None
        while i < len(no_comments) and depth > 0:
            c = no_comments[i]
            if in_str:
                if c == "\\":
                    i += 2
                    continue
                if c == in_str:
                    in_str = None
            else:
                if c in ('"', "'"):
                    in_str = c
                elif c == "(":
                    depth += 1
                elif c == ")":
                    depth -= 1
            i += 1
        arg = no_comments[m.end():i - 1].strip() if depth == 0 else ""
        if not arg:
            continue
        str_parts = [sm.group(2) for sm in STR_LIT_RE.finditer(arg) if sm.group(2)]
        name = "/".join(str_parts) if str_parts else re.sub(r"\s+", "", arg)
        if name and name not in seen:
            seen.add(name)
            uses.append(name)
    return ", ".join(uses) if uses else "none"


def scan_values_used(text):
    stripped = strip_luau_comments_and_strings(text)
    vals = list(dict.fromkeys(CONFIG_REF_RE.findall(stripped)))
    return ", ".join(vals) if vals else "none"


def parse_summary_header_fields(summary_text):
    fields = {}
    first_note = ""
    if summary_text and summary_text.strip() != "(no summary returned)":
        for raw in summary_text.splitlines():
            s = raw.strip()
            if not s:
                continue
            m = SUMMARY_FIELD_RE.match(s)
            if m:
                key = m.group(1).upper()
                val = re.sub(r"\s+", " ", m.group(2).strip())
                if val:
                    fields[key] = val
            elif not first_note:
                first_note = re.sub(r"\s+", " ", s)
    purpose = fields.get("PURPOSE") or first_note or "Generated module."
    how_to_change = fields.get("HOW TO CHANGE") or "Edit this file or its Config values."
    how_to_add = fields.get("HOW TO ADD") or "none"
    return purpose, how_to_change, how_to_add


def strip_leading_strict_and_header(text):
    lines = text.splitlines(keepends=True)
    idx = 0
    while idx < len(lines) and (not lines[idx].strip() or lines[idx].strip() == "--!strict"):
        idx += 1
    rest = "".join(lines[idx:])
    if rest.startswith("--[["):
        end = rest.find("]]")
        if end != -1:
            rest = rest[end + 2:].lstrip("\r\n")
    return rest


def apply_generated_header(rel, body, owner_task, summary_text=""):
    if not rel.endswith(".luau"):
        return body
    code = strip_leading_strict_and_header(body)
    kind = infer_kind(rel)
    uses = scan_uses(code)
    values_used = "none" if kind in ("values", "build") else scan_values_used(code)
    purpose, how_to_change, how_to_add = parse_summary_header_fields(summary_text)
    header = (
        "--!strict\n"
        "--[[\n"
        f"FILE: {rel}\n"
        f"OWNER TASK: {owner_task or 'unknown'}\n"
        f"KIND: {kind}\n"
        f"PURPOSE: {purpose}\n"
        f"USES: {uses}\n"
        f"VALUES USED: {values_used}\n"
        f"HOW TO CHANGE: {how_to_change}\n"
        f"HOW TO ADD: {how_to_add}\n"
        "]]\n"
    )
    return header + code


def task_owns_config(task):
    for o in task.get("outputs", []):
        c = clean_path(o) or o
        if c.startswith("src/shared/Config/") or c == "src/shared/Config.luau":
            return True
    return False


def config_owner_task_ids(tasks):
    return [t["id"] for t in (tasks or ()) if task_owns_config(t)]


def data_test_gaps(tasks):
    """Tasks that write catalog or variant entries but declare no playtest test of their own.

    A task that writes only the loader (init.luau) owns no entries and is skipped. The result is
    [(task_id, folder)], so the report can name both the task and the data it cannot verify.
    """
    gaps = []
    for t in tasks or ():
        folders = set()
        for o in t.get("outputs", []):
            rel = clean_path(o) or ""
            if not rel.endswith(".luau") or rel.endswith("/init.luau"):
                continue
            if infer_kind(rel) in ("catalog", "variant"):
                folders.add(rel.rsplit("/", 1)[0])
        if not folders:
            continue
        tests = [n for n in ((t.get("playtest") or {}).get("tests") or ()) if n]
        if not tests:
            gaps.append((t["id"], sorted(folders)[0]))
    return gaps


def load_plan(path=TASKS_PATH):
    """Load tasks.json and return (phases, ordered_tasks). Synthesizes phase 1 if 'phases' is absent."""
    data = read_json(path)
    tasks = order_tasks(data["tasks"])
    raw_phases = data.get("phases")
    if raw_phases:
        phases = sorted(
            [
                {
                    "id": int(p["id"]),
                    "name": p.get("name", f"Phase {p['id']}"),
                    "result": p.get("result", ""),
                    "contract": p.get("contract", ""),
                    "manual_checks": list(p.get("manual_checks") or []),
                }
                for p in raw_phases
            ],
            key=lambda p: p["id"],
        )
    else:
        phases = [{"id": 1, "name": "Default", "result": "", "contract": "", "manual_checks": []}]
    return phases, tasks


def task_phase(task):
    return int(task.get("phase", 1))


def base_contract_path(root=ROOT):
    base = root / "spec" / "contract" / "base.md"
    if base.is_file():
        return base
    return root / "spec" / "CONTRACT.md"


def load_contract_for_phase(phase_id, phases, root=ROOT):
    """Assemble base contract + slices for phases <= phase_id. Falls back to CONTRACT.md."""
    base_p = base_contract_path(root)
    parts = []
    loaded = []
    if base_p.is_file():
        parts.append(read_text(base_p))
        loaded.append(base_p.relative_to(root).as_posix())
    for p in phases or ():
        if p["id"] <= phase_id and p.get("contract"):
            sp = root / p["contract"]
            if sp.is_file():
                parts.append(read_text(sp))
                loaded.append(p["contract"])
    return "\n\n".join(parts), loaded


def check_todo_in_contracts(phases, root=ROOT):
    """Return relative paths of base contract and slices that still contain 'TODO'."""
    todo_files = []
    seen = set()
    candidates = [base_contract_path(root)]
    for p in phases or ():
        if p.get("contract"):
            candidates.append(root / p["contract"])
    for p in candidates:
        if p.is_file():
            rel = p.relative_to(root).as_posix()
            if rel in seen:
                continue
            seen.add(rel)
            if "TODO" in read_text(p):
                todo_files.append(rel)
    return todo_files


CONFIG_NAMES_HEADING_RE = re.compile(r"^#{1,6}\s+Config names\b.*$", re.I)


def parse_contract_config_names(contract_text):
    """Extract Config field names listed under '## Config names' in contract text."""
    names = set()
    in_section = False
    for ln in (contract_text or "").splitlines():
        s = ln.strip()
        if not in_section:
            if CONFIG_NAMES_HEADING_RE.match(s):
                in_section = True
            continue
        if ANY_HEADING_RE.match(s):
            break
        if s.startswith("-") and ":" in s:
            _, rhs = s.split(":", 1)
            for tok in re.findall(r"\b([A-Z][A-Z0-9_]*)\b", rhs):
                names.add(tok)
    return names


CONFIG_GROUP_RE = re.compile(r"^-\s*([A-Za-z]+)\s+file\s*:", re.I)


def parse_contract_config_groups(contract_text):
    """Map each '<Name> file' line under '## Config names' to the names it lists."""
    groups = {}
    in_section = False
    for ln in (contract_text or "").splitlines():
        s = ln.strip()
        if not in_section:
            if CONFIG_NAMES_HEADING_RE.match(s):
                in_section = True
            continue
        if ANY_HEADING_RE.match(s):
            break
        m = CONFIG_GROUP_RE.match(s)
        if not m:
            continue
        rhs = s.split(":", 1)[1]
        groups.setdefault(f"{m.group(1)}.luau", []).extend(
            re.findall(r"\b([A-Z][A-Z0-9_]*)\b", rhs)
        )
    return groups


def check_config_names_complete(contract_text, task, root=ROOT):
    """Every contract-listed name for a Config file this task writes must be defined."""
    if not contract_text or not task or not task_owns_config(task):
        return []
    groups = parse_contract_config_groups(contract_text)
    fields, _load_errs, _exists = load_config_fields(root)
    errors = []
    for o in task.get("outputs", []):
        rel = clean_path(o) or ""
        if not rel.startswith("src/shared/Config/"):
            continue
        for name in groups.get(Path(rel).name, []):
            if name not in fields:
                errors.append(
                    f"config check: {rel}: Config.{name} is listed under 'Config names' "
                    "in the contract but not defined"
                )
    return errors


CONFIG_OR_LITERAL_RE = re.compile(
    r"\bConfig\.([A-Za-z_][A-Za-z0-9_]*)\s+or\s+"
    r"(\"[^\"\n]*\"|'[^'\n]*'|-?\d[\w.]*|true\b|false\b|nil\b)"
)


def check_config_or_literals(files_dict):
    """A Config name must not fall back to a literal: the value belongs in Config.

    'Config.NAME or {}' and 'Config.NAME or otherValue' stay allowed (a table default and an
    existing variable are not new values), and so does any other non-literal expression. A number,
    string, boolean or nil fallback is an error that names the field, so the repair is mechanical:
    declare NAME in Config and read it directly.
    """
    errors = []
    for rel, text in sorted((files_dict or {}).items()):
        if not rel.endswith(".luau"):
            continue
        stripped = strip_luau_comments_and_strings(text, keep_strings=True)
        for lineno, line in enumerate(stripped.splitlines(), 1):
            for m in CONFIG_OR_LITERAL_RE.finditer(line):
                errors.append(
                    f"config check: {rel}:{lineno}: Config.{m.group(1)} falls back to the literal "
                    f"{m.group(2)}; declare {m.group(1)} in Config and read it directly"
                )
    return errors


def scan_config_or_literals(root=ROOT):
    """The same rule over every src/ file on disk, for the startup warning."""
    files = {}
    for rel in list_project_luau_files_in(root):
        if rel.startswith("src/"):
            files[rel] = read_text(root / rel)
    return check_config_or_literals(files)


LIMIT_MEASURE_RE = re.compile(r"^extent(?::([xyz]|max))?$")
CONFIG_LIMIT_TOKEN_RE = re.compile(r"^Config\.([A-Za-z_][A-Za-z0-9_]*)$")


def parse_contract_limits(contract_text):
    """Rows of the optional '## Limits' table: [(catalog, measure, limit)]; empty when absent."""
    text = (contract_text or "").replace("\r\n", "\n")
    idx = text.find("\n## Limits")
    if idx == -1:
        return []
    section = text[idx + 1:].split("\n## ", 1)[0]
    rows = []
    for raw in section.splitlines()[1:]:
        cells = [c.strip() for c in raw.strip().strip("|").split("|")]
        if len(cells) < 3 or not cells[0] or cells[0].lower() == "catalog":
            continue
        if set(cells[0]) <= set("-: "):
            continue
        rows.append((cells[0], cells[1], cells[2]))
    return rows


def _parts_body(text):
    """The list body of 'parts = { ... }' in look, or None."""
    m = re.search(r"\bparts\s*=\s*\{", text)
    if not m:
        return None
    start = m.end() - 1
    depth = 0
    for i in range(start, len(text)):
        if text[i] == "{":
            depth += 1
        elif text[i] == "}":
            depth -= 1
            if depth == 0:
                return text[start + 1:i]
    return None


def _split_top_tables(body):
    """The top-level { ... } blocks of a Luau table list body."""
    out, i, n = [], 0, len(body)
    while i < n:
        if body[i] != "{":
            i += 1
            continue
        depth, j = 0, i
        while j < n:
            if body[j] == "{":
                depth += 1
            elif body[j] == "}":
                depth -= 1
                if depth == 0:
                    break
            j += 1
        out.append(body[i + 1:j])
        i = j + 1
    return out


def _triple(block, key, default=None):
    m = re.search(rf"\b{key}\s*=\s*\{{([^}}]*)\}}", block)
    if not m:
        if default is not None:
            return default
        return f"a part has no {key}"
    vals = [float(x) for x in re.findall(r"-?\d+(?:\.\d+)?", m.group(1))]
    if len(vals) != 3:
        return f"a part {key} is not three numbers"
    return tuple(vals)


def _turn(a, b, deg):
    k = int(round((deg % 360) / 90)) % 4
    if k == 0:
        return a, b
    if k == 1:
        return -b, a
    if k == 2:
        return -a, -b
    return b, -a


def _rotate_point(p, rot):
    x, y, z = p
    y, z = _turn(y, z, rot[0])
    z, x = _turn(z, x, rot[1])
    x, y = _turn(x, y, rot[2])
    return (x, y, z)


def catalog_look_extent(text):
    """[x, y, z] extents of look.parts, or (None, reason) when they cannot be exact.

    A part rotated to anything other than a multiple of 90 degrees has bounds that are not a
    simple box, so the entry is reported and skipped instead of guessed.
    """
    body = _parts_body(strip_luau_comments_and_strings(text, keep_strings=True))
    if body is None:
        return None, "no look.parts table"
    blocks = _split_top_tables(body)
    if not blocks:
        return None, "look.parts is empty"
    lo, hi = [float("inf")] * 3, [float("-inf")] * 3
    for blk in blocks:
        size = _triple(blk, "size")
        if isinstance(size, str):
            return None, size
        off = _triple(blk, "offset", (0.0, 0.0, 0.0))
        rot = _triple(blk, "rotation", (0.0, 0.0, 0.0))
        for v in (off, rot):
            if isinstance(v, str):
                return None, v
        for ang in rot:
            if ang % 90 != 0:
                return None, f"a part is rotated {ang:g} degrees, so its bounds are not exact"
        for sx in (-size[0] / 2.0, size[0] / 2.0):
            for sy in (-size[1] / 2.0, size[1] / 2.0):
                for sz in (-size[2] / 2.0, size[2] / 2.0):
                    p = _rotate_point((sx, sy, sz), rot)
                    for k in range(3):
                        v = p[k] + off[k]
                        lo[k] = min(lo[k], v)
                        hi[k] = max(hi[k], v)
    return [hi[k] - lo[k] for k in range(3)], ""


def config_number(root, rel, name):
    """The numeric literal a Config field is set to, or None."""
    try:
        text = strip_luau_comments_and_strings(read_text(root / rel))
    except (OSError, UnicodeDecodeError):
        return None
    m = re.search(
        rf"\b{re.escape(name)}\s*(?::\s*[A-Za-z_][\w.]*\s*)?=\s*(-?\d+(?:\.\d+)?)\b",
        text,
    )
    return float(m.group(1)) if m else None


def resolve_limit_token(token, fields, root=ROOT):
    """(value, message, is_literal) for a Limits row's limit cell."""
    tok = (token or "").strip()
    m = CONFIG_LIMIT_TOKEN_RE.match(tok)
    if m:
        name = m.group(1)
        if name not in (fields or {}):
            return None, f"Config.{name} is not defined in Config", False
        value = config_number(root, fields[name], name)
        if value is None:
            return None, f"Config.{name} is not set to a number", False
        return value, "", False
    try:
        return float(tok), "", True
    except ValueError:
        return None, f"limit '{tok}' is neither Config.NAME nor a number", False


def check_catalog_limits(files_dict, contract_text, root=ROOT, require_match=False):
    """Fail entries that measure over a '## Limits' row; report every entry that cannot be measured.

    Only the entries in files_dict are measured, so a task is failed for the entries it writes.
    With require_match (the whole-tree scan) a row that matches no entry is an error, because it
    would otherwise quietly protect nothing.
    """
    rows = parse_contract_limits(contract_text)
    if not rows:
        return [], []
    fields, _load_errs, _exists = load_config_fields(root)
    errors, warnings = [], []
    for folder, measure, token in rows:
        m = LIMIT_MEASURE_RE.match((measure or "").strip())
        if not m:
            errors.append(f"limits: {folder}: measure '{measure}' is not extent or extent:x|y|z|max")
            continue
        axis = m.group(1) or "max"
        limit, msg, is_literal = resolve_limit_token(token, fields, root=root)
        if limit is None:
            errors.append(f"limits: {folder}: {msg}")
            continue
        if is_literal:
            warnings.append(f"limits: {folder}: the limit is the literal {token.strip()}; "
                            "declare it in Config and reference Config.NAME")
        prefix = f"src/shared/Catalog/{folder}/"
        entries = [(rel, txt) for rel, txt in sorted((files_dict or {}).items())
                   if rel.startswith(prefix) and not rel.endswith("/init.luau")]
        if not entries:
            if require_match:
                errors.append(f"limits: no {prefix} entries match the Limits row for {folder}")
            continue
        for rel, text in entries:
            extents, why = catalog_look_extent(text)
            if extents is None:
                warnings.append(f"limits: {rel}: not measured: {why}")
                continue
            value = max(extents) if axis == "max" else extents["xyz".index(axis)]
            if value > limit + 1e-9:
                errors.append(
                    f"limits: {rel}: extent along {axis} is {value:g}, over "
                    f"{token.strip()} = {limit:g} ({folder})"
                )
    return errors, warnings


def scan_catalog_limits(contract_text, root=ROOT):
    """The same rows over every catalog entry on disk, for the startup report."""
    if not parse_contract_limits(contract_text):
        return [], []
    files = {}
    for rel in list_project_luau_files_in(root):
        if rel.startswith("src/shared/Catalog/"):
            files[rel] = read_text(root / rel)
    return check_catalog_limits(files, contract_text, root=root, require_match=True)


def check_contract_modules_phased(tasks, phases, root=ROOT):
    """Check Modules table in base contract and every existing phase slice."""
    base_p = base_contract_path(root)
    files_to_check = []
    if base_p.is_file():
        files_to_check.append((base_p.relative_to(root).as_posix(), read_text(base_p)))
    for p in phases or ():
        if p.get("contract"):
            sp = root / p["contract"]
            if sp.is_file():
                files_to_check.append((p["contract"], read_text(sp)))
    if not files_to_check:
        return "skipped (no contract files)", [], []

    all_errs, all_warns = [], []
    statuses = []
    for rel, txt in files_to_check:
        st, errs, warns = check_contract_modules(tasks, txt)
        statuses.append(f"{rel}: {st}")
        all_errs.extend(f"{rel}: {e}" for e in errs)
        all_warns.extend(f"{rel}: {w}" for w in warns)
    summary = " | ".join(statuses)
    if all_errs:
        return f"ERROR ({len(all_errs)})", all_errs, all_warns
    return summary, [], all_warns


def analyze_config_references(files_dict, headers_by_path, tasks, state, state_lock=None, root=ROOT,
                              contract_text=""):
    src_files = {rel: txt for rel, txt in files_dict.items() if rel.startswith("src/") and rel.endswith(".luau")}
    if not src_files:
        return "skipped: no src/ outputs", [], [], []
    if is_config_pending(tasks, state, state_lock=state_lock):
        return "skipped: Config not yet written", [], [], []
    fields, load_errs, exists = load_config_fields(root)
    if not exists:
        return "skipped: Config not yet written", [], [], []
    if load_errs:
        return f"ERROR ({len(load_errs)})", load_errs, [], sorted(fields)

    contract_cfg = parse_contract_config_names(contract_text) if contract_text else set()
    errors, missing_names = [], []
    missing_seen = set()
    for rel, text in src_files.items():
        stripped = strip_luau_comments_and_strings(text)
        seen_refs = set()
        for m in CONFIG_REF_RE.finditer(stripped):
            name = m.group(1)
            if name not in fields and name not in seen_refs:
                seen_refs.add(name)
                if contract_cfg and name not in contract_cfg:
                    errors.append(
                        f"config check: {rel}: Config.{name} is not defined in Config or contract Config names"
                    )
                else:
                    errors.append(f"config check: {rel}: Config.{name} is not defined in Config")
                if name not in missing_seen:
                    missing_seen.add(name)
                    missing_names.append(name)
    defined_names = sorted(fields)
    if errors:
        return f"ERROR ({len(errors)})", errors, missing_names, defined_names
    return "pass", [], [], defined_names


def check_config_references(files_dict, headers_by_path, tasks, state, state_lock=None, root=ROOT):
    status, errors, _missing, _defined = analyze_config_references(
        files_dict, headers_by_path, tasks, state, state_lock=state_lock, root=root
    )
    return status, errors


def _is_unary_minus(line, minus_idx):
    j = minus_idx - 1
    while j >= 0 and line[j] in " \t":
        j -= 1
    if j < 0:
        return True
    ch = line[j]
    if ch not in "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789_.)]}":
        return True
    if ch.isalpha() or ch == "_":
        k = j
        while k >= 0 and (line[k].isalnum() or line[k] == "_"):
            k -= 1
        return line[k + 1 : j + 1] in LUAU_UNARY_BEFORE_KW
    return False


def check_literal_warnings(files_dict, headers_by_path=None):
    warnings = []
    for rel, text in files_dict.items():
        hdr = headers_by_path.get(rel) if headers_by_path else None
        kind = hdr.get("KIND") if hdr else infer_kind(rel)
        if kind not in ("core", "variant"):
            continue
        stripped = strip_luau_comments_and_strings(text)
        for lineno, line in enumerate(stripped.splitlines(), 1):
            for m in NUM_LIT_RE.finditer(line):
                tok = m.group(0)
                idx = m.start() - 1
                if idx >= 0 and line[idx] == "-" and _is_unary_minus(line, idx):
                    tok = "-" + tok
                if tok not in ALLOWED_LITERALS:
                    warnings.append(f"literal warning: {rel}:{lineno}: numeric literal {tok}")
    return warnings


def check_contract_modules(tasks, contract_text):
    in_section = False
    section_lines = []
    for ln in contract_text.splitlines():
        s = ln.strip()
        if not in_section:
            if MODULES_HEADING_RE.match(s):
                in_section = True
            continue
        if ANY_HEADING_RE.match(s):
            break
        section_lines.append(ln)

    if not in_section:
        msg = "check_contract_modules: CONTRACT.md has no Modules section; skipped"
        return "WARNING: skipped (no Modules section)", [], [msg]

    table_rows = []
    started = False
    for ln in section_lines:
        s = ln.strip()
        if s.startswith("|"):
            started = True
            table_rows.append(s)
        elif started:
            break

    if not table_rows:
        err = "check_contract_modules: CONTRACT.md Modules section has no table"
        return "ERROR (1)", [err], []

    def split_row(row):
        parts = row.split("|")
        if parts and parts[0].strip() == "":
            parts = parts[1:]
        if parts and parts[-1].strip() == "":
            parts = parts[:-1]
        return [c.strip() for c in parts]

    headers = [c.strip("`").strip() for c in split_row(table_rows[0])]
    if "Module" not in headers or "Path" not in headers:
        err = "check_contract_modules: Modules table must have 'Module' and 'Path' columns"
        return "ERROR (1)", [err], []
    path_idx = headers.index("Path")

    owners_by_path = {}
    for t in tasks:
        for o in t.get("outputs", []):
            norm = clean_path(o) or posixpath.normpath(o.replace("\\", "/"))
            owners_by_path.setdefault(norm, []).append(t["id"])

    errors = []
    checked = 0
    for row in table_rows[1:]:
        cells = split_row(row)
        if all(set(c) <= set("-: ") for c in cells):
            continue
        if path_idx >= len(cells):
            continue
        raw_path = cells[path_idx].strip().strip("`").strip()
        if not raw_path:
            continue
        norm_path = posixpath.normpath(raw_path.replace("\\", "/"))
        checked += 1
        owners = owners_by_path.get(norm_path, [])
        if len(owners) == 0:
            errors.append(f"check_contract_modules: {norm_path}: Path is not an output of any task")
        elif len(owners) > 1:
            errors.append(
                f"check_contract_modules: {norm_path}: Path is output of multiple tasks ({', '.join(owners)})"
            )

    if errors:
        return f"ERROR ({len(errors)})", errors, []
    return f"pass ({checked} module(s))", [], []


CHILD_LOOKUP_METHODS = {"WaitForChild", "FindFirstChild", "FindFirstDescendant"}


def _luau_code_tokens(text):
    i, n, lineno = 0, len(text), 1
    while i < n:
        ch = text[i]
        if ch == "\n":
            lineno += 1
            i += 1
            continue
        if ch in " \t\r":
            i += 1
            continue
        if ch == "-" and i + 1 < n and text[i + 1] == "-":
            j = i + 2
            if j < n and text[j] == "[":
                k = j + 1
                while k < n and text[k] == "=":
                    k += 1
                if k < n and text[k] == "[":
                    close = "]" + ("=" * (k - j - 1)) + "]"
                    end = text.find(close, k + 1)
                    end = n if end == -1 else end + len(close)
                    lineno += text[i:end].count("\n")
                    i = end
                    continue
            end = text.find("\n", i)
            if end == -1:
                break
            i = end
            continue
        if ch == "[":
            k = i + 1
            while k < n and text[k] == "=":
                k += 1
            if k < n and text[k] == "[":
                start_ln = lineno
                close = "]" + ("=" * (k - i - 1)) + "]"
                end = text.find(close, k + 1)
                body_end = n if end == -1 else end
                val = text[k + 1 : body_end]
                end = n if end == -1 else end + len(close)
                lineno += text[i:end].count("\n")
                yield ("str", val, start_ln)
                i = end
                continue
        if ch in ('"', "'"):
            start_ln = lineno
            q = ch
            j = i + 1
            chars = []
            while j < n:
                c = text[j]
                if c == "\\":
                    if j + 1 < n:
                        chars.append(text[j + 1])
                        if text[j + 1] == "\n":
                            lineno += 1
                        j += 2
                        continue
                    j += 1
                    break
                if c == q or c == "\n":
                    if c == q:
                        j += 1
                    break
                chars.append(c)
                j += 1
            yield ("str", "".join(chars), start_ln)
            i = j
            continue
        if ch.isalpha() or ch == "_":
            j = i + 1
            while j < n and (text[j].isalnum() or text[j] == "_"):
                j += 1
            yield ("ident", text[i:j], lineno)
            i = j
            continue
        yield ("punct", ch, lineno)
        i += 1


def check_child_name_slashes(files_dict):
    errors = []
    for rel, text in files_dict.items():
        if not (rel.startswith(("src/", "studio/")) and rel.endswith(".luau")):
            continue
        toks = list(_luau_code_tokens(text))
        for idx, (kind, val, _ln) in enumerate(toks):
            if kind == "ident" and val in CHILD_LOOKUP_METHODS:
                if idx + 2 < len(toks) and toks[idx + 1][:2] == ("punct", "(") and toks[idx + 2][0] == "str":
                    if "/" in toks[idx + 2][1]:
                        errors.append(
                            f"child slash check: {rel}:{toks[idx + 2][2]}: "
                            "child names cannot contain a slash; use chained WaitForChild calls"
                        )
    return errors


def check_loader_init(files_dict):
    """17.3: init.luau under Config/, Catalog/<Cat>/, or Variants/ without GetChildren -> WARNING."""
    warnings = []
    for rel, text in files_dict.items():
        if Path(rel).name != "init.luau":
            continue
        parts = rel.split("/")
        is_target = (
            rel == "src/shared/Config/init.luau"
            or rel == "src/shared/Variants/init.luau"
            or (len(parts) == 5 and parts[:3] == ["src", "shared", "Catalog"] and parts[4] == "init.luau")
        )
        if not is_target:
            continue
        cleaned = strip_luau_comments_and_strings(text)
        if "GetChildren" not in cleaned:
            warnings.append(
                f"loader check: {rel}: index file does not discover its children; adding a file may need an edit here"
            )
    return warnings


def find_tasks_without_test(tasks, root=ROOT):
    """17.4: tasks in tasks.json with neither playtest nor studio_exec and >=1 disk .luau output with KIND core/variant."""
    listed = []
    for t in tasks or ():
        if t.get("playtest") or t.get("studio_exec"):
            continue
        matched = False
        for o in t.get("outputs", []):
            rel = clean_path(o)
            if not rel:
                continue
            p = root / rel
            if not p.is_file():
                continue
            try:
                hdr, errs = parse_header(p.read_text(encoding="utf-8"), expected_path=rel)
            except (OSError, UnicodeDecodeError):
                continue
            if hdr and not errs and hdr.get("KIND") in ("core", "variant"):
                matched = True
                break
        if matched:
            listed.append(t["id"])
    return listed


PARAM_OPTIONAL = {"slam"}  # CONTRACT: a Sweep slam is optional, so no entry has to declare it


def _params_table_keys(text):
    m = re.search(r"\bparams\s*=\s*\{", text)
    if not m:
        return None
    depth, i, start = 1, m.end(), m.end()
    while i < len(text) and depth:
        if text[i] == "{":
            depth += 1
        elif text[i] == "}":
            depth -= 1
        i += 1
    block = text[start:i - 1] if depth == 0 else text[start:]
    keys = []
    for line in block.splitlines():
        km = re.match(r"\s*([A-Za-z_][A-Za-z0-9_]*)\s*=", line)
        if km:
            keys.append(km.group(1))
    return keys


def _validate_required_keys(text):
    m = re.search(r"function\s+[A-Za-z_][A-Za-z0-9_]*\.validate\s*\(", text)
    if not m:
        return set()
    end = re.search(r"\nend\b", text[m.end():])
    body = text[m.end(): m.end() + end.start()] if end else text[m.end():]
    return set(re.findall(r"(?:entry\.params|data\.params|params|p)\.([A-Za-z_][A-Za-z0-9_]*)", body))


def check_variant_params(files_dict, root=ROOT):
    """Cross-check each catalog entry's params table against the variant module that reads it.

    A per-file check cannot see this: the Shooter entry named its damage projectileDamage
    while Shoot reads params.damage, so the shot threw at TakeDamage and did no damage.
    Keys a variant's validate reads are errors when the entry lacks them; a declared key
    the variant never reads is a warning (a dead knob, not a crash).
    """
    root = Path(root)
    families = (
        ("src/shared/Catalog/Enemies", "src/shared/EnemyVariants"),
        ("src/shared/Catalog/Weapons", "src/shared/WeaponVariants"),
    )
    own = [clean_path(p) or p for p in (files_dict or {})]
    if own and not any(o.startswith(d + "/") for o in own for fam in families for d in fam):
        return [], []  # this task writes no catalog entry and no variant, so it is not its data to judge

    texts = {}
    for cat_dir, var_dir in families:
        for base in (cat_dir, var_dir):
            p = root / base
            if not p.is_dir():
                continue
            for f in sorted(p.rglob("*.luau")):
                rel = f.relative_to(root).as_posix()
                try:
                    texts[rel] = f.read_text(encoding="utf-8")
                except (OSError, UnicodeDecodeError):
                    continue
    for rel, text in (files_dict or {}).items():
        norm = clean_path(rel) or rel
        if any(norm.startswith(d + "/") for fam in families for d in fam):
            texts[norm] = text

    errors, warns = [], []
    for cat_dir, var_dir in families:
        for rel, text in sorted(texts.items()):
            if not rel.startswith(cat_dir + "/") or rel.rsplit("/", 1)[-1] == "init.luau":
                continue
            vm = re.search(r'variant\s*=\s*"([A-Za-z0-9_]+)"', text)
            declared = _params_table_keys(text)
            if not vm or declared is None:
                continue
            variant = vm.group(1)
            vpath = f"{var_dir}/{variant}.luau"
            vtext = texts.get(vpath)
            if vtext is None:
                warns.append(f"{rel}: variant '{variant}' has no module at {vpath}; params not checked")
                continue
            required = _validate_required_keys(vtext) - PARAM_OPTIONAL
            reads = set(re.findall(r"params\.([A-Za-z_][A-Za-z0-9_]*)", vtext))
            have = set(declared)
            for k in sorted(required - have):
                errors.append(
                    f"{rel}: params.{k} is required by {variant}.validate but missing from the entry"
                )
            for k in sorted(have - reads - required):
                warns.append(f"{rel}: params.{k} is declared but {variant} never reads it")
            for k in sorted(reads - have - PARAM_OPTIONAL):
                warns.append(f"{rel}: params.{k} is read by {variant} but not declared (nil at runtime)")
    return errors, warns


def run_template_checks(files_dict, tasks, state, state_lock=None, expected_owner=None, owner_by_path=None,
                        root=ROOT, log_label=None, contract_text=""):
    cfg_status, cfg_errs, cfg_missing, cfg_defined = analyze_config_references(
        files_dict, {}, tasks, state, state_lock=state_lock, root=root, contract_text=contract_text
    )
    owner_task = next((t for t in tasks or () if t.get("id") == expected_owner), None)
    name_errs = check_config_names_complete(contract_text, owner_task, root=root)
    or_errs = check_config_or_literals(files_dict)
    lim_errs, lim_warns = check_catalog_limits(files_dict, contract_text, root=root)
    param_errs, param_warns = check_variant_params(files_dict, root=root)
    if name_errs or or_errs or lim_errs or param_errs:
        cfg_errs = cfg_errs + name_errs + or_errs + lim_errs + param_errs
        cfg_status = f"ERROR ({len(cfg_errs)})"
    slash_errs = check_child_name_slashes(files_dict)
    loader_warns = check_loader_init(files_dict)
    lit_warnings = check_literal_warnings(files_dict)
    if log_label:
        log(f"[{log_label}] config check: {cfg_status}")
        for cfg_err in cfg_errs[:2]:
            log(f"[{log_label}]   {cfg_err}")
        if lit_warnings:
            log(f"[{log_label}] literal warnings: {len(lit_warnings)}")
        if loader_warns:
            log(f"[{log_label}] loader warnings: {len(loader_warns)}")
    headers, header_errs = check_headers(files_dict, expected_owner=expected_owner, owner_by_path=owner_by_path)
    if not files_dict:
        header_status = "not run"
    elif header_errs:
        header_status = "fail: " + header_errs[0]
        if len(header_errs) > 1:
            header_status += f" (+{len(header_errs) - 1} more)"
    else:
        header_status = "pass"
    all_errs = cfg_errs + slash_errs
    all_warns = lit_warnings + loader_warns + lim_warns + param_warns
    return {
        "headers": headers,
        "header_check": header_status,
        "config_check": cfg_status,
        "config_missing_names": cfg_missing,
        "config_defined_names": cfg_defined,
        "literal_warnings": lit_warnings,
        "values_used_warnings": [],
        "loader_warnings": loader_warns,
        "errors": all_errs,
        "warning_count": len(all_warns),
    }


def list_project_luau_files_in(root=ROOT):
    files = []
    for base in ("src", "studio"):
        p = root / base
        if p.exists():
            for f in sorted(p.rglob("*.luau")):
                files.append(f.relative_to(root).as_posix())
    return files


def generate_guides(root=ROOT, tasks=None, timestamp=None):
    ts = timestamp or datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    luau_files = list_project_luau_files_in(root)
    valid, invalid = [], []
    for rel in luau_files:
        try:
            text = (root / rel).read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            invalid.append(rel)
            continue
        hdr, errs = parse_header(text, expected_path=rel)
        if hdr is None or errs:
            invalid.append(rel)
        else:
            valid.append((rel, hdr))

    # MAP.md
    map_lines = [
        "# Project Map",
        "",
        f"Generated: {ts}",
        "",
        "## Files",
        "",
        "| Path | KIND | Owner Task | PURPOSE |",
        "| --- | --- | --- | --- |",
    ]
    for rel, hdr in sorted(valid, key=lambda x: (x[1]["KIND"], x[0])):
        purpose = hdr["PURPOSE"].replace("|", "\\|")
        map_lines.append(f"| {rel} | {hdr['KIND']} | {hdr['OWNER TASK']} | {purpose} |")

    # Folders: one owner and one set of modules per directory, plus what its files reach.
    folders = {}
    for rel, hdr in valid:
        if rel.startswith("src/"):
            folders.setdefault(rel.rsplit("/", 1)[0], []).append((rel, hdr))
    # What counts as a module name: a child of Shared or of Shared.Catalog. Services, script
    # folders and a chain's middle segments ("Server", "Modules", "PlayerGui") are noise.
    known_modules = set()
    for base in ("src/shared", "src/shared/Catalog"):
        p = root / base
        if p.is_dir():
            known_modules |= {c.name.replace(".luau", "") for c in p.iterdir()}
    known_modules.discard("init")
    map_lines += [
        "",
        "## Folders",
        "",
        "| Folder | Owner Task | Modules | Requires |",
        "| --- | --- | --- | --- |",
    ]
    for parent in sorted(folders):
        members = folders[parent]
        owners = {h["OWNER TASK"] for _, h in members}
        mods = [rel.rsplit("/", 1)[-1].replace(".luau", "") for rel, _ in members]
        deps = set()
        for rel, _ in members:
            try:
                text = (root / rel).read_text(encoding="utf-8")
            except (OSError, UnicodeDecodeError):
                continue
            found = re.findall(r'WaitForChild\("([A-Za-z0-9_]+)"\)', text)
            deps |= {m for m in found if m in known_modules}
        map_lines.append(
            f"| {parent} | {', '.join(sorted(owners))} | {', '.join(sorted(mods))} "
            f"| {', '.join(sorted(deps)) or 'none'} |"
        )
    map_lines.append("")
    map_lines.append("Requires lists the names a file in the folder reaches with WaitForChild, catalog children included.")

    fields, _, _ = load_config_fields(root)
    used_by = {}
    for rel, hdr in valid:
        for name in dict.fromkeys(parse_values_used(hdr["VALUES USED"])):
            used_by.setdefault(name, []).append(rel)
    map_lines += ["", "## Config Names", ""]
    if fields:
        for name in sorted(fields):
            users = ", ".join(sorted(used_by.get(name, []))) or "none"
            map_lines.append(f"- {name} ({fields[name]}): {users}")
    else:
        map_lines.append("none")

    cat_root = root / "src" / "shared" / "Catalog"
    cat_dirs = sorted(p for p in cat_root.iterdir() if p.is_dir()) if cat_root.is_dir() else []
    map_lines += ["", "## Catalogs", ""]
    if cat_dirs:
        for d in cat_dirs:
            folder = f"src/shared/Catalog/{d.name}"
            cnt = sum(
                1 for rel, hdr in valid
                if rel.startswith(folder + "/") and hdr["KIND"] == "catalog" and Path(rel).name != "init.luau"
            )
            map_lines.append(f"- {d.name} ({folder}): {cnt} entries")
    else:
        map_lines.append("none")

    variants = [(rel, hdr) for rel, hdr in sorted(valid) if hdr["KIND"] == "variant"]
    map_lines += ["", "## Variants", ""]
    if variants:
        for rel, hdr in variants:
            map_lines.append(f"- {Path(rel).name}: {hdr['PURPOSE']}")
    else:
        map_lines.append("none")

    test_files = [(rel, hdr) for rel, hdr in sorted(valid) if hdr["KIND"] == "test"]
    map_lines += ["", "## Tests", ""]
    if test_files:
        for rel, hdr in test_files:
            map_lines.append(f"- {Path(rel).name}: {hdr['PURPOSE']}")
    else:
        map_lines.append("none")

    map_lines += ["", "## Files without a valid header", ""]
    if invalid:
        for rel in sorted(invalid):
            map_lines.append(f"- {rel}")
    else:
        map_lines.append("none")
    map_lines.append("")

    # CHANGE_GUIDE.md
    by_owner = {}
    for rel, hdr in valid:
        by_owner.setdefault(hdr["OWNER TASK"], []).append((rel, hdr))
    task_order = [t["id"] for t in (tasks or []) if t["id"] in by_owner]
    extra_owners = sorted(k for k in by_owner if k not in task_order)
    cg_lines = ["# Change Guide", ""]
    for owner in task_order + extra_owners:
        cg_lines += [f"## {owner}", ""]
        for rel, hdr in sorted(by_owner[owner]):
            cg_lines.append(f"- **{rel}**")
            if hdr["HOW TO CHANGE"].strip().lower() != "none":
                cg_lines.append(f"  - HOW TO CHANGE: {hdr['HOW TO CHANGE']}")
            if hdr["HOW TO ADD"].strip().lower() != "none":
                cg_lines.append(f"  - HOW TO ADD: {hdr['HOW TO ADD']}")
        cg_lines.append("")
    cg_lines += [
        "## Four levels of change",
        "",
        "1. Values: edit a file in the Config folder.",
        "2. Content: add or edit one file in a catalog folder.",
        "3. Variants: add or edit one file in the Variants folder.",
        "4. Core: change a core script.",
        "",
    ]

    docs_dir = root / "docs"
    docs_dir.mkdir(parents=True, exist_ok=True)
    map_path = docs_dir / "MAP.md"
    cg_path = docs_dir / "CHANGE_GUIDE.md"
    map_path.write_text("\n".join(map_lines), encoding="utf-8")
    cg_path.write_text("\n".join(cg_lines), encoding="utf-8")
    return map_path, cg_path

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
                        last_errors, allowed, attempt_idx, stats=None,
                        template_rules="", tasks=(), state=None, state_lock=None, force_build=False):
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

    system = f"{SYSTEM_RULES}\n\n{template_rules}\n\n# SPEC\n{spec}\n\n# CONTRACT\n{contract}"
    messages = [{"role": "system", "content": system}, {"role": "user", "content": "\n".join(parts)}]
    try:
        set_phase(task["id"], "calling supervisor")
        res = router.complete("supervisor", messages)
    except RouterError as e:
        result["errors"] = list(last_errors) + [fail("infra", f"Supervisor router: {e}")]
        result["status"] = "needs_review"
        return result

    tok_s = f", {res.tokens} tok" if res.tokens else ""
    log(f"[{task['id']}] supervisor <- {res.entry_key} ({res.latency_s:.1f}s{tok_s})")
    result["served_by"].append(f"supervisor: {res.entry_key} ({res.model})")
    result["notes"].extend(f"supervisor router: {n}" for n in res.notes)
    (raw_dir / f"{task['id']}.supervisor.txt").write_text(res.text, encoding="utf-8")

    allow_subset = subset_allowed(task)
    files, summary, problems, missing = parse_response(res.text, allowed, allow_subset=allow_subset)
    if summary and summary != "(no summary returned)":
        result["summary"] = summary
    errors = list(problems)
    if allow_subset:
        problem = subset_problem(files, missing)
        if problem:
            errors.append(problem)
    if files:
        before = {rel: (ROOT / rel).read_text(encoding="utf-8") if (ROOT / rel).exists() else None for rel in files}
        for rel, body in files.items():
            dest = ROOT / rel
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_text(apply_generated_header(rel, body, task["id"], summary), encoding="utf-8")
        set_phase(task["id"], "supervisor checks")
        check_paths = [p for p in allowed if (ROOT / p).exists()] if allow_subset else list(files)
        errs, notes = run_checks(check_paths)
        errors.extend(tag("check", errs))
        disk_files = {rel: (ROOT / rel).read_text(encoding="utf-8") for rel in check_paths}
        if any(disk_files[rel] != before[rel] for rel in files):
            result["files_changed"] = True
        tc = run_template_checks(
            disk_files, tasks, state or {}, state_lock=state_lock,
            expected_owner=task["id"], log_label=task["id"], contract_text=contract,
        )
        if task.get("studio_exec"):
            exec_script = clean_path(task["studio_exec"].get("script", ""))
            if exec_script and exec_script in disk_files:
                _, fb_err = check_force_rebuild_line(disk_files[exec_script])
                if fb_err:
                    tc["errors"].append(f"build script check: {exec_script}: {fb_err}")
        errors.extend(tag("check", tc["errors"]))
        result["header_check"] = tc["header_check"]
        result["config_check"] = tc["config_check"]
        result["literal_warnings"] = tc["literal_warnings"]
        result["values_used_warnings"] = tc["values_used_warnings"]
        result["loader_warnings"] = tc["loader_warnings"]
        result["template_error_count"] = len(tc["errors"])
        result["template_warning_count"] = tc["warning_count"]
        result["notes"] = [n for n in result["notes"] if "router:" in n] + notes
        result["files"] = list(files)

    stage_fail = ("format_fail" if "format" in failure_kinds(errors)
                  else ("check_fail" if errors else None))
    if not errors and task.get("studio_exec"):
        log(f"[{task['id']}] supervisor running studio_exec...")
        set_phase(task["id"], "supervisor studio_exec")
        outcome = exec_step(task, cfg, raw_dir, attempt_idx, result, force_build=force_build)
        if outcome == "stop":
            return result
        if outcome:
            errors.append(fail("build", outcome))
            stage_fail = "playtest_fail"
    if not errors and task.get("playtest"):
        log(f"[{task['id']}] supervisor running playtest...")
        set_phase(task["id"], "supervisor playtest")
        outcome = playtest_step(task, cfg, raw_dir, attempt_idx, result,
                                tasks=tasks, state=state, state_lock=state_lock)
        if outcome == "stop":
            return result
        if outcome:
            errors.append(fail("playtest", outcome))
            stage_fail = "playtest_fail"
    if stats:
        stats.record_attempt(res.entry_key, res.model, res.latency_s, stage_fail or "pass_retry")

    result["errors"] = errors
    result["failure_kinds"] = sorted(set(failure_kinds(errors)))
    note_failure_kinds(result, errors)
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


def run_fix_review(router, cfg, tasks, spec, contract, stats=None, run_dir=None,
                   template_rules="", state=None):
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

    system = f"{SYSTEM_RULES}\n\n{template_rules}\n\n# SPEC\n{spec}\n\n# CONTRACT\n{contract}"
    messages = [{"role": "system", "content": system}, {"role": "user", "content": "\n".join(parts)}]
    REPORTS_DIR.mkdir(exist_ok=True)

    owner_by_path = {clean_path(o) or o: t["id"] for t in tasks for o in t.get("outputs", [])}
    served_by, last_errors, summary, touched = [], [], "", []
    files_changed = False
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
                before = {rel: (ROOT / rel).read_text(encoding="utf-8") if (ROOT / rel).exists() else None for rel in files}
                for rel, body in files.items():
                    dest = ROOT / rel
                    dest.parent.mkdir(parents=True, exist_ok=True)
                    dest.write_text(
                        apply_generated_header(rel, body, owner_by_path.get(rel, "fix-review"), summary),
                        encoding="utf-8",
                    )
                touched = list(files)
                errs, _ = run_checks(touched)
                errors.extend(tag("check", errs))
                disk_files = {rel: (ROOT / rel).read_text(encoding="utf-8") for rel in files}
                if any(disk_files[rel] != before[rel] for rel in files):
                    files_changed = True
                tc = run_template_checks(
                    disk_files, tasks, state or {}, owner_by_path=owner_by_path, log_label="fix-review"
                )
                errors.extend(tag("check", tc["errors"]))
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
                        out = playtest_step(t, cfg, REPORTS_DIR, attempt, dummy_res, tasks=tasks, state=state)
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
    if files_changed:
        map_p, cg_p = generate_guides(ROOT, tasks=tasks)
        print(f"Guides: {map_p}, {cg_p}")
    print(f"\nFix-review ({status}): {FIX_REVIEW_PATH}")

def run_task(task, tasks_by_id, router, cfg, spec, contract, run_dir, stats=None,
             template_rules="", tasks=(), state=None, state_lock=None, force_build=False):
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
    prior_log_errs = []
    if state:
        if state_lock:
            with state_lock:
                prior_log_errs = list((state.get("_playtest_errors") or {}).get(task["id"], []))
        else:
            prior_log_errs = list((state.get("_playtest_errors") or {}).get(task["id"], []))
    prior_fb = (
        "A previous Studio playtest logged these errors in files owned by this task. Fix them:\n"
        + "\n".join(prior_log_errs)
        if prior_log_errs else None
    )
    system = f"{SYSTEM_RULES}\n\n{template_rules}\n\n# SPEC\n{spec}\n\n# CONTRACT\n{contract}"
    ctx_files = gather_context(task, tasks_by_id)
    ctx_len = sum(len(v) for v in ctx_files.values())
    warn_chars = int(cfg.get("context_warn_chars", DEFAULT_CONTEXT_WARN_CHARS))
    log(f"[{task['id']}] context: {ctx_len} chars" + (" (LONG)" if ctx_len > warn_chars else ""))
    messages = [{"role": "system", "content": system},
                {"role": "user", "content": build_user_prompt(task, ctx_files, feedback=prior_fb)}]
    result = {"id": task["id"], "phase": task_phase(task), "target": target, "served_by": [], "attempts": 0,
              "status": "failed", "files": [], "summary": "", "errors": [], "notes": [],
              "header_check": "not run", "config_check": "not run", "literal_warnings": [],
              "values_used_warnings": [], "loader_warnings": [], "playtest_log_warnings": [],
              "template_error_count": 0, "template_warning_count": 0, "files_changed": False,
              "failure_kinds_seen": [],
              "context_chars": ctx_len}
    raw_dir = run_dir / "raw"
    raw_dir.mkdir(parents=True, exist_ok=True)
    last_entry = None
    prev_missing_cfg = set()
    owns_cfg = task_owns_config(task)
    for attempt in range(1, max_attempts + 1):
        result["attempts"] = attempt
        try:
            log(f"[{task['id']}] attempt {attempt}/{max_attempts} -> calling {target}...")
            res = router.complete(target, messages, start_after=last_entry if (escalate and attempt > 1) else None)
        except Exhausted as e:
            if e.min_wait_s is not None:
                result["attempts"] = attempt - 1
                result["status"] = "paused"
                result["pause_wait_s"] = e.min_wait_s
                result["errors"] = [fail("infra", f"Router exhausted (cooling down; shortest wait {e.min_wait_s:.0f}s): {e}")]
                return result
            result["errors"] = [fail("infra", f"Router: {e}")]
            return result
        except RouterError as e:
            result["errors"] = [fail("infra", f"Router: {e}")]
            return result
        last_entry = res.entry_key
        result["served_by"].append(f"{res.entry_key} ({res.model}) on attempt {attempt}")
        result["notes"].extend(f"router: {n}" for n in res.notes)
        reply = res.text
        log(f"[{task['id']}] attempt {attempt}/{max_attempts} <- {res.entry_key} ({res.model})")
        (raw_dir / f"{task['id']}.attempt{attempt}.txt").write_text(reply, encoding="utf-8")
        allow_subset = subset_allowed(task)
        files, summary, problems, missing = parse_response(reply, allowed, allow_subset=allow_subset)
        result["summary"] = summary
        errors = list(problems)
        if allow_subset:
            problem = subset_problem(files, missing)
            if problem:
                errors.append(problem)
        curr_missing_cfg, cfg_defined_names = [], []
        if files:
            before = {rel: (ROOT / rel).read_text(encoding="utf-8") if (ROOT / rel).exists() else None for rel in files}
            for rel, body in files.items():
                dest = ROOT / rel
                dest.parent.mkdir(parents=True, exist_ok=True)
                dest.write_text(apply_generated_header(rel, body, task["id"], summary), encoding="utf-8")
            check_paths = [p for p in allowed if (ROOT / p).exists()] if allow_subset else list(files)
            log(f"[{task['id']}] checking {len(check_paths)} file(s)...")
            errs, notes = run_checks(check_paths)
            errors.extend(tag("check", errs))
            disk_files = {rel: (ROOT / rel).read_text(encoding="utf-8") for rel in check_paths}
            if any(disk_files[rel] != before[rel] for rel in files):
                result["files_changed"] = True
            tc = run_template_checks(
                disk_files, tasks, state or {}, state_lock=state_lock,
                expected_owner=task["id"], log_label=task["id"], contract_text=contract,
            )
            curr_missing_cfg = tc["config_missing_names"]
            cfg_defined_names = tc["config_defined_names"]
            if task.get("studio_exec"):
                exec_script = clean_path(task["studio_exec"].get("script", ""))
                if exec_script and exec_script in disk_files:
                    _, fb_err = check_force_rebuild_line(disk_files[exec_script])
                    if fb_err:
                        tc["errors"].append(f"build script check: {exec_script}: {fb_err}")
            errors.extend(tag("check", tc["errors"]))
            result["header_check"] = tc["header_check"]
            result["config_check"] = tc["config_check"]
            result["literal_warnings"] = tc["literal_warnings"]
            result["values_used_warnings"] = tc["values_used_warnings"]
            result["loader_warnings"] = tc["loader_warnings"]
            result["template_error_count"] = len(tc["errors"])
            result["template_warning_count"] = tc["warning_count"]
            result["notes"] = [n for n in result["notes"] if n.startswith("router:")] + notes
            result["files"] = list(files)
            if allow_subset and missing:
                result["accepted_subset"] = list(missing)
                result["notes"].append("accepted a subset reply; every output on disk was checked")
                log(f"[{task['id']}] reply omitted {', '.join(missing)}; checked the whole output set")

            repeated_cfg = [n for n in curr_missing_cfg if n in prev_missing_cfg]
            if not owns_cfg and repeated_cfg:
                owners_s = ", ".join(config_owner_task_ids(tasks)) or "unknown"
                gap_msg = (
                    f"foundation gap: Config does not define {', '.join(repeated_cfg)}. "
                    f"Config files are owned by task {owners_s}. "
                    "Add the names to CONTRACT.md ('Config names') and rerun those tasks, then this task."
                )
                log(f"[{task['id']}] {gap_msg}")
                result["foundation_gap"] = gap_msg
                result["notes"].append(gap_msg)
                result["errors"] = errors
                result["status"] = "needs_review"
                return result
        prev_missing_cfg = set(curr_missing_cfg)

        stage_fail = ("format_fail" if "format" in failure_kinds(errors)
                      else ("check_fail" if errors else None))
        if not errors and task.get("studio_exec"):
            log(f"[{task['id']}] running studio_exec...")
            outcome = exec_step(task, cfg, raw_dir, attempt, result, force_build=force_build)
            if outcome == "stop":
                if result.get("studio_build") == "could not run":
                    result["studio_stop"] = True
                if stats:
                    stats.record_attempt(res.entry_key, res.model, res.latency_s, "playtest_fail")
                return result
            if outcome:
                errors.append(fail("build", outcome))
                stage_fail = "playtest_fail"
        if not errors and task.get("playtest"):
            log(f"[{task['id']}] running playtest...")
            outcome = playtest_step(task, cfg, raw_dir, attempt, result,
                                    tasks=tasks, state=state, state_lock=state_lock)
            if outcome == "stop":
                if result.get("playtest") in ("could not run", "no result"):
                    result["studio_stop"] = True
                if stats:
                    stats.record_attempt(res.entry_key, res.model, res.latency_s, "playtest_fail")
                return result
            if outcome:
                errors.append(fail("playtest", outcome))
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
        note_failure_kinds(result, errors)
        format_problem = any(e.startswith(("Missing required file blocks", "File '")) for e in errors)
        for idx, ln in enumerate(attempt_log_lines(errors[0])):
            log(f"[{task['id']}] attempt {attempt} failed: {ln}" if idx == 0
                else f"[{task['id']}]   {ln}")
        cfg_hint = (
            f"\nDefined Config names: {', '.join(cfg_defined_names[:200])}"
            if curr_missing_cfg else ""
        )
        messages.append({"role": "assistant", "content": reply})
        messages.append({"role": "user", "content":
                         "Your previous answer failed these checks. Fix them and resend ALL required "
                         "files in the same format:\n" + "\n\n".join(errors)
                         + cfg_hint
                         + (FORMAT_HINT if format_problem else "")})

    result["failure_kinds"] = sorted(set(failure_kinds(result["errors"])))
    skip = supervisor_skip_reason(result["errors"], wrote_files=bool(result.get("files")))
    if skip and not ESCALATE_ALWAYS:
        result["status"] = "needs_review"
        result["supervisor_skipped"] = skip
        result["notes"].append(f"supervisor skipped: {skip}")
        log(f"[{task['id']}] supervisor skipped: {skip}")
        return result
    has_supervisor = "supervisor" in router.pools or "supervisor" in router.entries
    if has_supervisor and target != "supervisor":
        return run_supervisor_pass(task, tasks_by_id, router, cfg, spec, contract, raw_dir, result,
                                   result["errors"], allowed, max_attempts + 1, stats=stats,
                                   template_rules=template_rules, tasks=tasks, state=state, state_lock=state_lock,
                                   force_build=force_build)
    result["status"] = "needs_review"
    return result


def run_one(task, by_id, router, cfg, spec, contract, run_dir, stats=None, progress=None,
            template_rules="", tasks=(), state=None, state_lock=None, force_build=False):
    t0 = time.monotonic()
    log(f"[{task['id']}] running...")
    try:
        r = run_task(task, by_id, router, cfg, spec, contract, run_dir, stats=stats,
                     template_rules=template_rules, tasks=tasks, state=state, state_lock=state_lock,
                     force_build=force_build)
    except RouterError as e:
        r = {"id": task["id"], "target": target_of(task, cfg), "served_by": [], "attempts": 0,
             "status": "failed", "files": [], "summary": "", "errors": [fail("infra", f"Router: {e}")], "notes": []}
    except Exception as e:
        r = {"id": task["id"], "target": target_of(task, cfg), "served_by": [], "attempts": 0,
             "status": "failed", "files": [], "summary": "",
             "errors": [fail("infra", f"{type(e).__name__}: {e}"), traceback.format_exc(limit=3)], "notes": []}
    if r.get("status") != "ok" and not r.get("blame"):
        blame = attribute_failure("\n".join(r.get("errors") or ()), tasks, task["id"])
        if blame:
            r["blame"] = {"owner": blame[0], "evidence": blame[1], "stage": "checks"}
            r.setdefault("notes", []).append(
                f"blame: {blame[0]} ({blame[1]}); reporting only, nothing is re-queued"
            )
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

def requeue_owner(result, results, running_ids, requeued, retried):
    """Decide whether a failure should re-run the file's owner. Returns (owner, evidence) or None.

    This is the only place blame becomes an action, under hard guards: the task must not be ok, the
    owner must not be running or already re-queued in this run, the task is retried at most once, and
    the owner must not itself blame this task (no chains). An ordinary error carries no blame, so it
    never re-queues anything.
    """
    if not result or result.get("status") == "ok":
        return None
    blame = result.get("blame") or {}
    owner = blame.get("owner")
    tid = result.get("id")
    if not owner or owner == tid:
        return None
    if owner in running_ids or owner in requeued:
        return None
    if retried.get(tid, 0) >= 1:
        return None
    if ((results.get(owner) or {}).get("blame") or {}).get("owner") == tid:
        return None
    return owner, blame.get("evidence", "")


def run_all(selected, by_id, state, router, cfg, spec, contract, run_dir, parallel, stats=None,
            template_rules="", tasks=(), force_build=False, force_all=False):
    t_run = time.monotonic()
    selected_ids = {t["id"] for t in selected}
    failed = {
        tid for tid, s in state.items()
        if not tid.startswith("_") and s not in ("ok", "paused") and tid not in selected_ids
    }
    results, skipped = {}, []
    remaining, running = list(selected), {}
    progress = (threading.Lock(), [0], len(selected))
    state_lock = threading.Lock()
    stop_hb = threading.Event()
    stop_reason = None
    pause_waits = []
    requeued, retried, requeue_log = set(), {}, []
    start_heartbeat(stop_hb, lambda: (progress[1][0], progress[2]))
    try:
        with ThreadPoolExecutor(max_workers=max(1, parallel)) as ex:
            while remaining or running:
                if not stop_reason:
                    changed = True
                    while changed:
                        changed = False
                        for t in list(remaining):
                            if not force_all and any(d in failed for d in t.get("depends_on", [])):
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
                        running[ex.submit(run_one, t, by_id, router, cfg, spec, contract, run_dir, stats, progress,
                                          template_rules, tasks, state, state_lock, force_build)] = t
                if not running:
                    break
                done, _ = wait(list(running), return_when=FIRST_COMPLETED)
                for fut in done:
                    t = running.pop(fut)
                    r = fut.result()
                    results[t["id"]] = r
                    with state_lock:
                        state[t["id"]] = r["status"]
                        if r["status"] == "ok":
                            pe = state.get("_playtest_errors")
                            if isinstance(pe, dict) and t["id"] in pe:
                                del pe[t["id"]]
                                if not pe:
                                    del state["_playtest_errors"]
                            srcs = state.get("_playtest_error_sources")
                            if isinstance(srcs, dict) and t["id"] in srcs:
                                del srcs[t["id"]]
                                if not srcs:
                                    del state["_playtest_error_sources"]
                        elif r["status"] == "paused":
                            stop_reason = stop_reason or "exhausted"
                            if r.get("pause_wait_s") is not None:
                                pause_waits.append(float(r["pause_wait_s"]))
                        else:
                            failed.add(t["id"])
                        if r.get("studio_stop"):
                            stop_reason = "studio"
                        for oid, err_lines in (r.get("other_task_log_errors") or {}).items():
                            pe = state.setdefault("_playtest_errors", {})
                            cur = pe.setdefault(oid, [])
                            for ln in err_lines:
                                if ln not in cur:
                                    cur.append(ln)
                            srcs = state.setdefault("_playtest_error_sources", {}).setdefault(oid, [])
                            if t["id"] not in srcs:
                                srcs.append(t["id"])
                            state[oid] = "needs_review"
                            if oid not in selected_ids:
                                # A selected owner is judged by its own run; adding it to the
                                # failed set here would skip its dependents before it runs,
                                # which is how a forced run used to leave 12 tasks unrun.
                                failed.add(oid)
                            if oid in results:
                                results[oid]["status"] = "needs_review"
                                results[oid]["errors"].extend(err_lines)
                                msg = f"playtest log error found during {t['id']} playtest"
                                if msg not in results[oid]["notes"]:
                                    results[oid]["notes"].append(msg)
                        owner_ev = requeue_owner(r, results, {x["id"] for x in running.values()},
                                                 requeued, retried)
                        if owner_ev:
                            oid, ev = owner_ev
                            requeued.add(oid)
                            retried[t["id"]] = retried.get(t["id"], 0) + 1
                            results.pop(oid, None)
                            results.pop(t["id"], None)
                            failed.discard(oid)
                            failed.discard(t["id"])
                            state[oid] = "pending"
                            state[t["id"]] = "pending"
                            requeue_log.append({"task": t["id"], "owner": oid, "evidence": ev})
                            state["_requeues"] = list(requeue_log)
                            owner_task = by_id.get(oid)
                            if owner_task:
                                remaining.insert(0, owner_task)
                            remaining.append(t)
                            log(f"[{t['id']}] blame: {oid} ({ev}); re-queueing {oid}, "
                                f"then retrying {t['id']} once")
                        state_json = json.dumps(state, indent=2)
                    STATE_PATH.write_text(state_json, encoding="utf-8")
    finally:
        stop_hb.set()
    ordered = [results[t["id"]] for t in selected if t["id"] in results]
    min_pause_wait = min(pause_waits) if pause_waits else None
    return ordered, skipped, time.monotonic() - t_run, stop_reason, min_pause_wait


def git_checkpoint(phase_id, root=ROOT):
    """Stage only src/, studio/, and spec/ and create a local commit 'phase N'. Never push."""
    stage_dirs = [d for d in ("src", "studio", "spec") if (root / d).exists()]
    if not stage_dirs:
        return False
    r_add = subprocess.run(["git", "add", "--", *stage_dirs], cwd=root, capture_output=True, text=True)
    if r_add.returncode != 0:
        log(f"WARNING: git add failed during checkpoint for phase {phase_id}: {r_add.stderr.strip()}")
        return False
    r_diff = subprocess.run(["git", "diff", "--cached", "--quiet"], cwd=root)
    if r_diff.returncode == 0:
        log(f"[checkpoint] phase {phase_id}: nothing to commit")
        return True
    r_commit = subprocess.run(["git", "commit", "-m", f"phase {phase_id}"], cwd=root, capture_output=True, text=True)
    if r_commit.returncode != 0:
        log(f"WARNING: git commit failed during checkpoint for phase {phase_id}: {r_commit.stderr.strip()}")
        return False
    log(f"[checkpoint] committed 'phase {phase_id}'")
    return True


def run_phases(phases, selected, by_id, state, router, cfg, spec, run_dir, parallel, stats=None,
               template_rules="", tasks=(), force_build=False, checkpoint=False, root=ROOT, sleep_fn=time.sleep,
               force_all=False):
    """Run selected tasks phase by phase, waiting on cooldowns up to phases.max_wait_minutes or stopping cleanly."""
    t_all = time.monotonic()
    max_wait_s = float((cfg.get("phases") or {}).get("max_wait_minutes", DEFAULT_PHASES_MAX_WAIT_MINUTES)) * 60.0
    total_waited_s = 0.0
    all_results = []
    all_skipped = []
    phase_runs = []
    stop_reason = None

    by_phase = {}
    for t in selected:
        by_phase.setdefault(task_phase(t), []).append(t)

    for p in phases:
        ph_id = p["id"]
        ph_tasks = by_phase.get(ph_id, [])
        if not ph_tasks:
            continue
        contract, _ = load_contract_for_phase(ph_id, phases, root=root)
        ph_results_by_id = {}
        ph_skipped = []
        remaining_ph = list(ph_tasks)

        while remaining_ph:
            ordered, skipped, _, ph_stop, min_wait = run_all(
                remaining_ph, by_id, state, router, cfg, spec, contract, run_dir, parallel,
                stats=stats, template_rules=template_rules, tasks=tasks, force_build=force_build,
                force_all=force_all,
            )
            for r in ordered:
                ph_results_by_id[r["id"]] = r
            for sid in skipped:
                if sid not in ph_skipped:
                    ph_skipped.append(sid)

            if ph_stop == "exhausted":
                wait_s = (min_wait or 0.0) + 0.05
                if min_wait is not None and total_waited_s + wait_s <= max_wait_s:
                    log(f"[phase {ph_id}] pool exhausted; waiting {wait_s:.0f}s (max {max_wait_s:.0f}s)...")
                    sleep_fn(wait_s)
                    total_waited_s += wait_s
                    remaining_ph = [t for t in ph_tasks if state.get(t["id"]) not in ("ok", "failed", "needs_review")
                                    and t["id"] not in ph_skipped]
                    continue
                stop_reason = "exhausted"
                break
            if ph_stop == "studio":
                stop_reason = "studio"
                break
            break

        ph_results = [ph_results_by_id[t["id"]] for t in ph_tasks if t["id"] in ph_results_by_id]
        all_results.extend(ph_results)
        all_skipped.extend(ph_skipped)
        phase_runs.append({"phase": p, "results": ph_results, "skipped": ph_skipped})

        n_ok = sum(1 for r in ph_results if r["status"] == "ok")
        n_failed = sum(1 for r in ph_results if r["status"] == "failed")
        n_review = sum(1 for r in ph_results if r["status"] == "needs_review")
        n_skipped = len(ph_skipped)
        print(f"phase {ph_id}: {n_ok} ok, {n_failed} failed, {n_review} needs_review, {n_skipped} skipped.")

        if stop_reason:
            REPORTS_DIR.mkdir(exist_ok=True)
            STATE_PATH.write_text(json.dumps(state, indent=2), encoding="utf-8")
            print("resume with the same command")
            break

        map_p, cg_p = generate_guides(root, tasks=tasks)
        log(f"[phase {ph_id}] guides updated: {map_p}, {cg_p}")
        if checkpoint:
            git_checkpoint(ph_id, root=root)

    if stop_reason is None:
        replayed, cleared = reverify_failed_playtests(
            all_results, by_id, cfg, run_dir, tasks=tasks, state=state
        )
        if replayed or cleared:
            REPORTS_DIR.mkdir(exist_ok=True)
            STATE_PATH.write_text(json.dumps(state, indent=2), encoding="utf-8")
            print(f"re-verified after the run: {len(replayed)} playtest(s) passed, "
                  f"{len(cleared)} cross-task mark(s) cleared")

    return all_results, all_skipped, time.monotonic() - t_all, phase_runs, stop_reason


def write_report(results, run_dir, skipped, router,
                 contract_status="not run", contract_errors=(), contract_warnings=(), force_build=False,
                 tasks=(), state=None, phase_runs=None, context_warn_chars=DEFAULT_CONTEXT_WARN_CHARS,
                 stop_reason=None):
    lines = [f"# Pipeline report {run_dir.name}", ""]
    ok = [r for r in results if r["status"] == "ok"]
    lines.append(f"{len(ok)}/{len(results)} tasks passed checks. Skipped (blocked by failed deps): "
                 f"{', '.join(skipped) if skipped else 'none'}")
    if stop_reason:
        lines.append(f"Run stopped cleanly ({stop_reason}). Resume with the same command.")
    total_errors = len(contract_errors) + sum(r.get("template_error_count", 0) for r in results)
    total_warnings = (
        len(contract_warnings)
        + sum(r.get("template_warning_count", 0) + len(r.get("playtest_log_warnings") or []) for r in results)
    )
    forced_ids = [r["id"] for r in results if r.get("forced_rebuild")]
    forced_msg = f" Forced rebuild: used ({', '.join(forced_ids)})." if forced_ids else (
        " Forced rebuild: flag set (no build ran)." if force_build else ""
    )
    lines.append(
        f"Template checks summary: {total_errors} ERROR(s), {total_warnings} WARNING(s). "
        f"check_contract_modules: {contract_status}.{forced_msg}"
    )
    long_ctx = [r for r in results if r.get("context_chars", 0) > context_warn_chars]
    if long_ctx:
        lines.append(
            f"Long context (> {context_warn_chars} chars): "
            + ", ".join(f"{r['id']} ({r['context_chars']} chars)" for r in long_ctx)
        )
    kinds_seen = {}
    for r in results:
        for k in r.get("failure_kinds_seen") or []:
            kinds_seen[k] = kinds_seen.get(k, 0) + 1
    if kinds_seen:
        lines.append("Failure kinds this run: " + ", ".join(
            f"{k} ({n} task(s))" for k, n in sorted(kinds_seen.items())))
    else:
        lines.append("Failure kinds this run: none (no attempt failed)")
    untested = find_tasks_without_test(tasks, root=ROOT)
    lines.append(f"Tasks without a test: {', '.join(untested) if untested else 'none'}")
    blamed = [r for r in results if r.get("blame")]
    if blamed:
        lines.append("Blame found (reporting only, nothing re-queued): " + "; ".join(
            f"{r['id']} -> {r['blame']['owner']} ({r['blame']['evidence']})" for r in blamed))
    requeues = (state or {}).get("_requeues") or []
    if requeues:
        lines.append("Owner re-queued, dependents not re-verified: " + "; ".join(
            f"{q['task']} -> {q['owner']} ({q['evidence']})" for q in requeues))
    re_pass = [r["id"] for r in results if r.get("reverified") == "pass"]
    re_clear = [r["id"] for r in results if r.get("reverified") == "cleared"]
    re_fail = [r["id"] for r in results if r.get("reverified") == "fail"]
    if re_pass or re_clear or re_fail:
        bits = []
        if re_pass:
            bits.append("playtest passed: " + ", ".join(re_pass))
        if re_clear:
            bits.append("cross-task mark cleared: " + ", ".join(re_clear))
        if re_fail:
            bits.append("still failing: " + ", ".join(re_fail))
        lines.append("Re-verified after the run (one replay on the finished tree): " + "; ".join(bits))
    gaps = [r["foundation_gap"] for r in results if r.get("foundation_gap")]
    if gaps:
        lines.append("Foundation gaps: " + " | ".join(gaps))
    pending_pe = (state or {}).get("_playtest_errors") or {}
    seen_ids = {r["id"] for r in results}
    extra_review = [oid for oid in pending_pe if oid not in seen_ids]
    review = [r["id"] for r in results if r["status"] == "needs_review"] + extra_review
    if review:
        lines += ["", "**Needs your review (all rounds used with the problem still there, or the playtest "
                  "could not run): " + ", ".join(review) + "**"]
    lines.append("")
    lines.append("Passing checks means the file parses and lints, NOT that it works in the game. "
                 "Playtest results go at the bottom.")
    if any("NO CHECKERS INSTALLED" in n for r in results for n in r["notes"]):
        lines += ["", "**WARNING: no checkers were installed, so 'ok' below only means the model "
                  "returned the right file blocks. Nothing was parsed or linted.**"]

    def append_task_lines(r):
        lits = r.get("literal_warnings") or []
        vu_warns = r.get("values_used_warnings") or []
        ldr_warns = r.get("loader_warnings") or []
        pt_warns = r.get("playtest_log_warnings") or []
        lines.extend(["", f"### {r['id']} - {r['status'].upper()}",
                      f"- target: {r['target']}, attempts: {r['attempts']}, context_chars: {r.get('context_chars', 0)}",
                      f"- served by: {'; '.join(r['served_by']) or 'nothing (no model answered)'}",
                      f"- files: {', '.join(r['files']) or 'none written'}",
                      f"- header check: {r.get('header_check', 'not run')}",
                      f"- config check: {r.get('config_check', 'not run')}",
                      f"- literal warnings: {len(lits)}"])
        if r.get("failure_kinds_seen"):
            lines.append(f"- failure kinds: {', '.join(r['failure_kinds_seen'])}")
        for lw in lits[:5]:
            lines.append(f"  - {lw}")
        for vw in vu_warns:
            lines.append(f"- note: {vw}")
        for ldw in ldr_warns:
            lines.append(f"- note: {ldw}")
        lines.append(f"- check_contract_modules: {contract_status}")
        if r.get("studio_build"):
            lines.append(f"- studio build: {r['studio_build']}")
        if r.get("forced_rebuild"):
            lines.append("- forced rebuild: yes")
        if r.get("playtest"):
            lines.append(f"- playtest: {r['playtest']}")
            lines.append(f"- playtest log scan: {r.get('playtest_log_scan', 'not run')}")
            for pw in pt_warns:
                lines.append(f"- note: playtest log WARNING: {pw}")
        if r.get("blame"):
            lines.append(f"- blame: {r['blame']['owner']} ({r['blame']['evidence']}, "
                         f"{r['blame'].get('stage', 'checks')}); reporting only, nothing re-queued")
        lines.extend(["- summary:", "", "  " + r["summary"].replace("\n", "\n  ")])
        for n in r["notes"]:
            lines.append(f"- note: {n}")
        if r["errors"]:
            lines.extend(["- unresolved errors:", "", "```", "\n\n".join(r["errors"]), "```"])

    if phase_runs:
        for pr in phase_runs:
            ph = pr["phase"]
            ph_res = pr["results"]
            ph_skip = pr["skipped"]
            ph_ok = sum(1 for r in ph_res if r["status"] == "ok")
            ph_fld = sum(1 for r in ph_res if r["status"] == "failed")
            ph_rev = sum(1 for r in ph_res if r["status"] == "needs_review")
            ph_psd = sum(1 for r in ph_res if r["status"] == "paused")
            rounds = sum(max(0, r.get("attempts", 0) - 1) for r in ph_res)
            models_used = sorted({s.split(" ")[0] for r in ph_res for s in r.get("served_by", []) if s})
            lines.extend([
                "",
                f"## Phase {ph['id']}: {ph['name']}",
                f"- results: {ph_ok} ok, {ph_fld} failed, {ph_rev} needs_review, {ph_psd} paused, {len(ph_skip)} skipped",
                f"- retry rounds: {rounds}",
                f"- models used: {', '.join(models_used) if models_used else 'none'}",
            ])
            for r in ph_res:
                append_task_lines(r)
    else:
        for r in results:
            append_task_lines(r)

    for oid in extra_review:
        lines += [
            "",
            f"## {oid} - NEEDS_REVIEW",
            "- note: playtest log error(s) found during another task's playtest; stored for next run of this task",
            "- unresolved errors:",
            "",
            "```",
            "\n".join(pending_pe[oid]),
            "```",
        ]
    lines += ["", "## Model usage after this run", "", "```", router.format_status(), "```"]
    manual = []
    for pr in (phase_runs or ()):
        ph = pr["phase"]
        for mc in ph.get("manual_checks") or ():
            manual.append(f"- [ ] (Phase {ph['id']}) {mc}")
    lines += ["", "## Manual checks"] + (manual if manual else ["- none"])
    lines.append(f"\nTasks without a test: {', '.join(untested) if untested else 'none'}")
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


def write_hydrogen_pack(root=ROOT):
    """Rebuild pack/START_PACK.md for the Hydrogen chat. A failure here never fails the run."""
    script = Path(root) / "make_pack.py"
    if not script.exists():
        log("make_pack.py: not found; the Hydrogen pack was not updated")
        return False
    try:
        r = subprocess.run([sys.executable, str(script)], cwd=str(root), capture_output=True,
                           text=True, encoding="utf-8", errors="replace", timeout=300)
    except (OSError, subprocess.TimeoutExpired) as e:
        log(f"make_pack.py: failed ({type(e).__name__}); the run is unaffected")
        return False
    if r.returncode != 0:
        lines = [ln for ln in ((r.stdout or "") + "\n" + (r.stderr or "")).splitlines() if ln.strip()]
        reason = lines[-1][:160] if lines else "no output"
        log(f"make_pack.py: failed (exit {r.returncode}): {reason}; the run is unaffected")
        return False
    return True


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
    ap.add_argument("--guides", action="store_true", help="regenerate docs/MAP.md and docs/CHANGE_GUIDE.md")
    ap.add_argument("--force-build", action="store_true",
                    help="send studio_exec build scripts with local FORCE_REBUILD = true without changing disk files")
    ap.add_argument("--phase", type=int, help="run only phase N")
    ap.add_argument("--through", type=int, help="run phases 1 through N")
    ap.add_argument("--from-phase", type=int, dest="from_phase", help="start at phase N")
    ap.add_argument("--checkpoint", action="store_true",
                    help="after each completed phase, git add src/ studio/ spec/ and commit 'phase N' locally")
    ap.add_argument("--escalate-all", action="store_true",
                    help="call the supervisor even for output-format failures (the old behaviour)")
    args = ap.parse_args()
    global ESCALATE_ALWAYS
    ESCALATE_ALWAYS = args.escalate_all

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

    phases, tasks = load_plan(TASKS_PATH)
    by_id = {t["id"]: t for t in tasks}
    state = read_json(STATE_PATH) if STATE_PATH.exists() else {}

    for t in tasks:
        try:
            router.resolve(target_of(t, cfg))
        except RouterError as e:
            raise SystemExit(f"Task '{t['id']}': {e}")

    if args.guides:
        map_p, cg_p = generate_guides(ROOT, tasks=tasks)
        print(f"Guides: {map_p}\nGuides: {cg_p}")
        return 0

    if args.list:
        for p in phases:
            ph_tasks = [t for t in tasks if task_phase(t) == p["id"]]
            print(f"Phase {p['id']}: {p['name']} ({len(ph_tasks)} tasks)")
            for t in ph_tasks:
                print(f"  {state.get(t['id'], 'pending'):8} {t['id']:24} target={target_of(t, cfg)} "
                      f"deps={t.get('depends_on', [])}")
        return

    def phase_allowed(ph_id):
        if args.phase is not None and ph_id != args.phase:
            return False
        if args.through is not None and ph_id > args.through:
            return False
        if args.from_phase is not None and ph_id < args.from_phase:
            return False
        return True

    selected_phases = [p for p in phases if phase_allowed(p["id"])]
    selected = [t for t in tasks if phase_allowed(task_phase(t))
                and (not args.task or t["id"] in args.task)
                and (args.force or args.task or state.get(t["id"]) != "ok")]
    spec = read_text(SPEC_PATH)
    max_ph = max((p["id"] for p in selected_phases), default=1)
    contract, _ = load_contract_for_phase(max_ph, phases, root=ROOT)
    todo_files = check_todo_in_contracts(phases, root=ROOT)
    if todo_files:
        print(f"WARNING: Contract file(s) still contain TODO markers ({', '.join(todo_files)}). Workers will guess; fix first.")
    check_output_conflicts(tasks)
    warn_checkers()
    for msg in scan_config_or_literals(ROOT):
        log(f"WARNING: {msg}")
    for msg in sum((list(x) for x in scan_catalog_limits(contract, ROOT)), []):
        log(f"WARNING: {msg}")
    gaps = data_test_gaps(selected)
    if gaps:
        gap_lines = [f"{tid} writes {folder}, but declares no test under playtest.tests"
                     for tid, folder in gaps]
        if cfg.get("require_data_tests"):
            raise SystemExit(
                "Data tasks need a test they own, so bad data fails its own task and can be "
                "repaired:\n  " + "\n  ".join(gap_lines)
                + "\nAdd the catalogue test to spec/tasks.json under playtest.tests "
                  "(require_data_tests is on in pipeline.config.json)."
            )
        for gl in gap_lines:
            log(f"WARNING: {gl} (set require_data_tests to make this blocking)")
    parallel = args.parallel or cfg.get("router", {}).get("max_parallel", 3)
    context_warn_chars = int(cfg.get("context_warn_chars", DEFAULT_CONTEXT_WARN_CHARS))

    if args.dry_run:
        template_rules = load_template_rules()
        c_status, c_errs, c_warns = check_contract_modules_phased(tasks, phases, root=ROOT)
        for w in c_warns:
            log(f"WARNING: {w}")
        if c_errs:
            raise SystemExit("\n".join(c_errs))
        lv = waves(selected)
        for p in selected_phases:
            ph_sel = [t for t in selected if task_phase(t) == p["id"]]
            ph_contract, _ = load_contract_for_phase(p["id"], phases, root=ROOT)
            print(f"=== Phase {p['id']}: {p['name']} ({len(ph_sel)} task(s)) ===")
            for t in ph_sel:
                keys, pool = router.resolve(target_of(t, cfg))
                usable = [k for k in keys if router.entries[k].static_reason is None]
                ctx = gather_context(t, by_id)
                ctx_len = sum(len(v) for v in ctx.values())
                size = len(SYSTEM_RULES) + len(template_rules) + len(spec) + len(ph_contract) + len(build_user_prompt(t, ctx))
                kind = "pool" if pool is not None else "model"
                warn_s = " [LONG CONTEXT]" if ctx_len > context_warn_chars else ""
                print(f"{t['id']}: wave {lv[t['id']]}, {kind}={target_of(t, cfg)} entries={keys} usable={usable}, "
                      f"~{size // 4} prompt tokens (context={ctx_len} chars{warn_s}), outputs={t['outputs']}")
                for k in keys:
                    if router.entries[k].static_reason:
                        print(f"    {k}: {router.entries[k].static_reason}")
        print(f"check_contract_modules: {c_status}")
        print(f"max parallel tasks: {parallel}")
        return

    if (args.review or args.fix_review) and not args.force and not args.task:
        if args.review:
            run_review(router, cfg, spec, contract)
        if args.fix_review:
            template_rules = load_template_rules()
            run_fix_review(router, cfg, tasks, spec, contract, stats=stats,
                           template_rules=template_rules, state=state)
        print("\n" + router.format_status(active_only=True))
        return 0

    template_rules = load_template_rules()
    c_status, c_errs, c_warns = check_contract_modules_phased(tasks, phases, root=ROOT)
    for w in c_warns:
        log(f"WARNING: {w}")
    if c_errs:
        raise SystemExit("\n".join(c_errs))

    run_dir = make_run_dir()
    results, skipped, elapsed, phase_runs, stop_reason = run_phases(
        selected_phases, selected, by_id, state, router, cfg, spec, run_dir, parallel,
        stats=stats, template_rules=template_rules, tasks=tasks,
        force_build=args.force_build, checkpoint=args.checkpoint, root=ROOT,
        force_all=args.force,
    )
    write_report(results, run_dir, skipped, router,
                 contract_status=c_status, contract_errors=c_errs, contract_warnings=c_warns,
                 force_build=args.force_build, tasks=tasks, state=state,
                 phase_runs=phase_runs, context_warn_chars=context_warn_chars, stop_reason=stop_reason)
    write_studio_handoff(tasks, results, run_dir)
    if any(r.get("files_changed") for r in results):
        write_hydrogen_pack()
    n_ok = sum(1 for r in results if r["status"] == "ok")
    rev = [r["id"] for r in results if r["status"] == "needs_review"]
    fld = [r["id"] for r in results if r["status"] == "failed"]
    psd = [r["id"] for r in results if r["status"] == "paused"]
    gaps = [r["foundation_gap"] for r in results if r.get("foundation_gap")]
    print(
        f"\nSummary: {n_ok}/{len(selected)} ok, {len(rev)} needs_review"
        + (f" ({', '.join(rev)})" if rev else "")
        + f", {len(fld)} failed"
        + (f" ({', '.join(fld)})" if fld else "")
        + (f", {len(psd)} paused ({', '.join(psd)})" if psd else "")
        + f", {len(skipped)} skipped"
        + (f" ({', '.join(skipped)})" if skipped else "")
        + f" in {elapsed:.1f}s"
        + (f" | {' | '.join(gaps)}" if gaps else "")
    )
    print(f"\nReport: {run_dir / 'report.md'}\nStudio hand-off: {run_dir / 'studio_handoff.md'}")
    
    if args.review:
        run_review(router, cfg, spec, contract, run_dir=run_dir)
    if args.fix_review:
        run_fix_review(router, cfg, tasks, spec, contract, stats=stats, run_dir=run_dir,
                       template_rules=template_rules, state=state)
    print("\n" + router.format_status(active_only=True))


if __name__ == "__main__":
    sys.exit(main())