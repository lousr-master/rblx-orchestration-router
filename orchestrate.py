#!/usr/bin/env python3
"""
Roblox multi-model orchestrator (stdlib only, Python 3.9+).

Reads spec/tasks.json, sends each task (plus SPEC.md and CONTRACT.md) to the model or model pool
assigned to it through the router (router.py), writes the returned .luau files into src/, runs
Selene/StyLua/luau-analyze if installed, retries with the error text on failure, and writes a report
you can paste back to the planner. Independent tasks run in parallel.

Usage:
  python orchestrate.py --list
  python orchestrate.py --dry-run
  python orchestrate.py                 # run every task that is not done yet
  python orchestrate.py --task ID ...   # run only these tasks (and force re-run)
  python orchestrate.py --force         # re-run everything
  python orchestrate.py --parallel N    # max tasks at once (1 = sequential)
  python orchestrate.py --router-status # show limits, cooldowns and key status per model entry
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

# Block markers. The closing "===" of a header line is optional, because some models leave it out
# (seen with gemini-3.5-flash-lite: "=== FILE: src/x.luau" with no closing "===").
FILE_RE = re.compile(
    r"^[ \t]*={2,}[ \t]*FILE:[ \t]*(?P<path>[^\r\n]*?)[ \t]*(?:={2,})?[ \t]*\r?\n"
    r"(?P<body>.*?)\r?\n[ \t]*={2,}[ \t]*END FILE[ \t]*(?:={2,})?[ \t]*(?=\r?\n|\Z)", re.S | re.M)
SUMMARY_RE = re.compile(
    r"^[ \t]*={2,}[ \t]*SUMMARY[ \t]*(?:={2,})?[ \t]*\r?\n"
    r"(?P<body>.*?)\r?\n[ \t]*={2,}[ \t]*END SUMMARY[ \t]*(?:={2,})?[ \t]*(?=\r?\n|\Z)", re.S | re.M)

# Playtest markers printed by the test scripts the cloud model writes (see SYSTEM_RULES). Studio puts a
# timestamp before each console line and "  -  Script:line" after it, so these are searched, not anchored.
PASS_RE = re.compile(r"PIPELINE_PASS[ \t]*:[ \t]*(?P<name>[\w.\-]+)")
FAIL_RE = re.compile(r"PIPELINE_FAIL[ \t]*:[ \t]*(?P<name>[\w.\-]+)(?:[ \t]*:[ \t]*(?P<reason>[^\r\n]*))?")
DONE_RE = re.compile(r"PIPELINE_DONE\b")
STUDIO_SUFFIX_RE = re.compile(r"[ \t]{2}-[ \t]{2}[^\r\n]*:\d+[ \t]*$")
CONSOLE_TAIL_LINES = 40
CONSOLE_TAIL_CHARS = 3000

PRINT_LOCK = threading.Lock()
# Studio can run only one build or playtest at a time (one open place), however many tasks run in parallel.
STUDIO_LOCK = threading.Lock()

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

# Added to the retry message when the reply had a format problem, so the model sees the exact shape.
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
        print(msg, flush=True)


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


def playtest_verdict(console, expected):
    """Read the markers in the Studio console text. Returns (status, detail).
    pass      every expected test printed PIPELINE_PASS, none printed PIPELINE_FAIL, PIPELINE_DONE was printed.
    fail      something is wrong with the cloud model's work; detail goes back to it.
    no_result nothing usable came back (empty text). A person must look; asking the cloud model cannot help."""
    text = console or ""
    if not text.strip():
        return "no_result", "the playtest returned no console text"
    passed = {m.group("name") for m in PASS_RE.finditer(text)}
    failed = []
    for m in FAIL_RE.finditer(text):
        reason = STUDIO_SUFFIX_RE.sub("", m.group("reason") or "").strip()
        failed.append((m.group("name"), reason))
    # Other tasks' test scripts keep running in every playtest. Only failures of THIS task's tests count here.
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
    """Run the configured playtest command. Returns (console_text, problem).
    (None, None) means no command is configured. problem is a text when the command itself failed."""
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
        return r.stdout, f"The playtest command exited with code {r.returncode}: {r.stderr.strip()[:300]}"
    return r.stdout, None


def playtest_step(task, cfg, raw_dir, attempt, result):
    """Returns None (passed, or not run), "stop" (a person must look; result is already set) or a
    failure text to send back to the cloud model."""
    expected = list((task.get("playtest") or {}).get("tests", []))
    console, problem = run_playtest(task, cfg, raw_dir, attempt, expected)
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
        return None
    if status == "no_result":
        result.update(status="needs_review", playtest="no result", errors=[
            "Playtest gave no usable result: " + detail + ". Check Studio, the Rojo connection and the "
            "local model. Asking the cloud model again cannot fix this."])
        return "stop"
    result["playtest"] = f"fail (round {attempt})"
    return ("Playtest FAILED. The files passed the file checks, then ran in Studio. "
            "The test script reported:\n" + detail)


# A build script may not touch scripts or the Rojo-managed locations. A plain text scan, because the script is
# run by a small local model without supervision; this is a safety net, not a proof.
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
    """Build the non-script Studio parts. Returns None (built), "stop" (a person must look; result is set) or a
    failure text for the cloud model (the build script itself is wrong).
    Exit codes of the command: 0 built, 2 the script failed or was refused (cloud model can fix it), others infrastructure."""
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
        return None
    if r.returncode == 2:
        result["studio_build"] = f"script error (round {attempt})"
        return ("Studio build FAILED. The build script ran in Studio and reported:\n"
                + (r.stdout.strip() or r.stderr.strip())[-CONSOLE_TAIL_CHARS:])
    result.update(status="needs_review", studio_build="could not run", errors=[
        f"The studio_exec command exited with code {r.returncode}: {(r.stderr.strip() or r.stdout.strip())[:400]}"])
    return "stop"


def run_checks(paths):
    """Return (errors, notes). Format with StyLua (a parse failure there is a syntax error)."""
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


def run_task(task, tasks_by_id, router, cfg, spec, contract, run_dir):
    target = target_of(task, cfg)
    keys, pool = router.resolve(target)  # RouterError for an unknown name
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
        log(f"[{task['id']}] attempt {attempt}/{max_attempts} -> calling {target}...")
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
        if not errors and task.get("studio_exec"):
            log(f"[{task['id']}] running studio_exec...")
            outcome = exec_step(task, cfg, raw_dir, attempt, result)
            if outcome == "stop":
                return result
            if outcome:
                errors.append(outcome)
        if not errors and task.get("playtest"):
            log(f"[{task['id']}] running playtest...")
            outcome = playtest_step(task, cfg, raw_dir, attempt, result)
            if outcome == "stop":
                return result
            if outcome:
                errors.append(outcome)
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
    result["status"] = "needs_review"  # every round used and the problem is still there: flag it for a person
    return result


def run_one(task, by_id, router, cfg, spec, contract, run_dir):
    log(f"[{task['id']}] running...")
    try:
        r = run_task(task, by_id, router, cfg, spec, contract, run_dir)
    except RouterError as e:
        r = {"id": task["id"], "target": target_of(task, cfg), "served_by": [], "attempts": 0,
             "status": "failed", "files": [], "summary": "", "errors": [f"Router: {e}"], "notes": []}
    except Exception as e:  # a bug or bad config in one task must not take down the others
        r = {"id": task["id"], "target": target_of(task, cfg), "served_by": [], "attempts": 0,
             "status": "failed", "files": [], "summary": "",
             "errors": [f"{type(e).__name__}: {e}", traceback.format_exc(limit=3)], "notes": []}
    via = r["served_by"][-1].split(" ")[0] if r["served_by"] else "-"
    log(f"[{task['id']}] {r['status']} after {r['attempts']} attempt(s), last served by {via}")
    return r


def run_all(selected, by_id, state, router, cfg, spec, contract, run_dir, parallel):
    selected_ids = {t["id"] for t in selected}
    failed = {tid for tid, s in state.items() if s != "ok" and tid not in selected_ids}
    results, skipped = {}, []
    remaining, running = list(selected), {}
    with ThreadPoolExecutor(max_workers=max(1, parallel)) as ex:
        while remaining or running:
            changed = True
            while changed:  # skip anything that depends on a failed or skipped task, transitively
                changed = False
                for t in list(remaining):
                    if any(d in failed for d in t.get("depends_on", [])):
                        remaining.remove(t)
                        skipped.append(t["id"])
                        failed.add(t["id"])
                        changed = True
            for t in list(remaining):
                if len(running) >= parallel:
                    break
                if any(d in selected_ids and d not in results for d in t.get("depends_on", [])):
                    continue
                remaining.remove(t)
                running[ex.submit(run_one, t, by_id, router, cfg, spec, contract, run_dir)] = t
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
    ordered = [results[t["id"]] for t in selected if t["id"] in results]
    return ordered, skipped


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
    """Report folder named by timestamp; a numeric suffix if two runs start in the same second."""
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
    for t in selected:  # already in dependency order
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
    args = ap.parse_args()

    load_env()
    cfg = read_json(CONFIG_PATH)
    REPORTS_DIR.mkdir(exist_ok=True)
    try:
        router = Router(cfg, state_path=ROUTER_STATE_PATH, log=log)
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

    for t in tasks:  # every target must exist, even for tasks that are not selected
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

    run_dir = make_run_dir()
    results, skipped = run_all(selected, by_id, state, router, cfg, spec, contract, run_dir, parallel)
    write_report(results, run_dir, skipped, router)
    write_studio_handoff(tasks, results, run_dir)
    print(f"\nReport: {run_dir / 'report.md'}\nStudio hand-off: {run_dir / 'studio_handoff.md'}")
    print("\n" + router.format_status())


if __name__ == "__main__":
    sys.exit(main())
