#!/usr/bin/env python3
"""
Roblox multi-model orchestrator (stdlib only, Python 3.9+).

Reads spec/tasks.json, sends each task (plus SPEC.md and CONTRACT.md) to the model
assigned to it through an OpenAI-compatible /chat/completions endpoint, writes the
returned .luau files into src/, runs Selene/StyLua/luau-analyze if installed, retries
with the error text on failure, and writes a report you can paste back to the planner.

Usage:
  python orchestrate.py --list
  python orchestrate.py --dry-run
  python orchestrate.py                 # run every task that is not done yet
  python orchestrate.py --task ID ...   # run only these tasks (and force re-run)
  python orchestrate.py --force         # re-run everything
"""
import argparse
import json
import os
import posixpath
import re
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent
CONFIG_PATH = ROOT / "pipeline.config.json"
TASKS_PATH = ROOT / "spec" / "tasks.json"
SPEC_PATH = ROOT / "spec" / "SPEC.md"
CONTRACT_PATH = ROOT / "spec" / "CONTRACT.md"
REPORTS_DIR = ROOT / "reports"
STATE_PATH = REPORTS_DIR / "state.json"

FILE_RE = re.compile(r"=== FILE: (?P<path>[^\n]+?) ===\r?\n(?P<body>.*?)\r?\n=== END FILE ===", re.S)
SUMMARY_RE = re.compile(r"=== SUMMARY ===\r?\n(?P<body>.*?)\r?\n=== END SUMMARY ===", re.S)
THINK_RE = re.compile(r"<think>.*?</think>", re.S)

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
    p = posixpath.normpath(raw.strip().replace("\\", "/"))
    if p.startswith("/") or p.startswith("..") or "/../" in p or not p.startswith("src/"):
        return None
    if not p.endswith(".luau"):
        return None
    return p


def order_tasks(tasks):
    by_id = {t["id"]: t for t in tasks}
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


def call_model(model_cfg, messages, timeout=900):
    base = model_cfg["base_url"].rstrip("/")
    url = base + "/chat/completions"
    key_env = model_cfg.get("api_key_env", "")
    key = os.environ.get(key_env, "") if key_env else "not-needed"
    if key_env and not key:
        raise RuntimeError(f"Environment variable {key_env} is not set (put it in .env)")
    payload = {
        "model": model_cfg["model"],
        "messages": messages,
        "temperature": model_cfg.get("temperature", 0.2),
    }
    if model_cfg.get("max_tokens"):
        payload["max_tokens"] = model_cfg["max_tokens"]
    data = json.dumps(payload).encode("utf-8")
    tries = model_cfg.get("http_retries", 4)
    delay = 8
    last = None
    for attempt in range(tries):
        req = urllib.request.Request(
            url,
            data=data,
            headers={"Content-Type": "application/json", "Authorization": f"Bearer {key}"},
        )
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                body = json.load(resp)
            return THINK_RE.sub("", body["choices"][0]["message"]["content"] or "").strip()
        except urllib.error.HTTPError as e:
            detail = e.read()[:500].decode("utf-8", "replace")
            last = f"HTTP {e.code}: {detail}"
            if e.code not in (429, 500, 502, 503, 504):
                break
        except (urllib.error.URLError, TimeoutError, KeyError, json.JSONDecodeError) as e:
            last = f"{type(e).__name__}: {e}"
        if attempt < tries - 1:
            time.sleep(delay)
            delay *= 2
    raise RuntimeError(f"Model call failed after retries: {last}")


def build_user_prompt(task, ctx_files, feedback=None):
    parts = [f"TASK {task['id']}: {task.get('title', '')}", "", task["description"], ""]
    parts.append("REQUIRED OUTPUTS:")
    parts.extend(f"- {o}" for o in task["outputs"])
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


def run_task(task, tasks_by_id, models, cfg, spec, contract, run_dir):
    model_key = task.get("model", cfg["default_model"])
    if model_key not in models:
        raise RuntimeError(f"Task '{task['id']}' uses unknown model '{model_key}'")
    mcfg = models[model_key]
    if str(mcfg["model"]).startswith("EDIT-ME"):
        raise RuntimeError(f"Model '{model_key}' still has a placeholder name in pipeline.config.json")
    allowed = []
    for o in task["outputs"]:
        c = clean_path(o)
        if c is None:
            raise RuntimeError(f"Task '{task['id']}' has an invalid output path: {o}")
        allowed.append(c)
    task = {**task, "outputs": allowed}
    max_attempts = task.get("max_attempts", mcfg.get("max_attempts", cfg.get("max_attempts", 3)))
    system = f"{SYSTEM_RULES}\n\n# SPEC\n{spec}\n\n# CONTRACT\n{contract}"
    messages = [{"role": "system", "content": system},
                {"role": "user", "content": build_user_prompt(task, gather_context(task, tasks_by_id))}]
    result = {"id": task["id"], "model": f"{model_key} ({mcfg['model']})", "attempts": 0,
              "status": "failed", "files": [], "summary": "", "errors": [], "notes": []}
    raw_dir = run_dir / "raw"
    raw_dir.mkdir(parents=True, exist_ok=True)
    for attempt in range(1, max_attempts + 1):
        result["attempts"] = attempt
        reply = call_model(mcfg, messages)
        (raw_dir / f"{task['id']}.attempt{attempt}.txt").write_text(reply, encoding="utf-8")
        files, summary, problems = parse_response(reply, allowed)
        result["summary"] = summary
        errors = list(problems)
        if files:
            for rel, body in files.items():
                dest = ROOT / rel
                dest.parent.mkdir(parents=True, exist_ok=True)
                dest.write_text(body, encoding="utf-8")
            errs, notes = run_checks(list(files))
            errors.extend(errs)
            result["notes"] = notes
            result["files"] = list(files)
        result["errors"] = errors
        if not errors:
            result["status"] = "ok"
            return result
        messages.append({"role": "assistant", "content": reply})
        messages.append({"role": "user", "content":
                         "Your previous answer failed these checks. Fix them and resend ALL required "
                         "files in the same format:\n" + "\n\n".join(errors)})
    return result


def write_report(results, run_dir, skipped):
    lines = [f"# Pipeline report {run_dir.name}", ""]
    ok = [r for r in results if r["status"] == "ok"]
    lines.append(f"{len(ok)}/{len(results)} tasks passed checks. Skipped (blocked by failed deps): "
                 f"{', '.join(skipped) if skipped else 'none'}")
    lines.append("")
    lines.append("Passing checks means the file parses and lints, NOT that it works in the game. "
                 "Playtest results go at the bottom.")
    if any("NO CHECKERS INSTALLED" in n for r in results for n in r["notes"]):
        lines += ["", "**WARNING: no checkers were installed, so 'ok' below only means the model "
                  "returned the right file blocks. Nothing was parsed or linted.**"]
    for r in results:
        lines += ["", f"## {r['id']} - {r['status'].upper()}",
                  f"- model: {r['model']}, attempts: {r['attempts']}",
                  f"- files: {', '.join(r['files']) or 'none written'}",
                  "- summary:", "", "  " + r["summary"].replace("\n", "\n  ")]
        for n in r["notes"]:
            lines.append(f"- note: {n}")
        if r["errors"]:
            lines += ["- unresolved errors:", "", "```", "\n\n".join(r["errors"]), "```"]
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


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--list", action="store_true")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--task", action="append")
    ap.add_argument("--force", action="store_true")
    args = ap.parse_args()

    load_env()
    cfg = read_json(CONFIG_PATH)
    models = cfg["models"]
    tasks = order_tasks(read_json(TASKS_PATH)["tasks"])
    by_id = {t["id"]: t for t in tasks}
    state = read_json(STATE_PATH) if STATE_PATH.exists() else {}

    if args.list:
        for t in tasks:
            print(f"{state.get(t['id'], 'pending'):8} {t['id']:24} model={t.get('model', cfg['default_model'])} "
                  f"deps={t.get('depends_on', [])}")
        return

    selected = [t for t in tasks if (not args.task or t["id"] in args.task)
                and (args.force or args.task or state.get(t["id"]) != "ok")]
    spec, contract = read_text(SPEC_PATH), read_text(CONTRACT_PATH)
    if "TODO" in contract:
        print("WARNING: CONTRACT.md still contains TODO markers. Workers will guess; fix it first.")

    if args.dry_run:
        for t in selected:
            ctx = gather_context(t, by_id)
            size = len(SYSTEM_RULES) + len(spec) + len(contract) + len(build_user_prompt(t, ctx))
            print(f"{t['id']}: model={t.get('model', cfg['default_model'])}, ~{size // 4} prompt tokens, "
                  f"outputs={t['outputs']}")
        return

    REPORTS_DIR.mkdir(exist_ok=True)
    run_dir = REPORTS_DIR / datetime.now().strftime("%Y%m%d-%H%M%S")
    run_dir.mkdir(parents=True)
    results, skipped = [], []
    selected_ids = {t["id"] for t in selected}
    failed = {tid for tid, s in state.items() if s != "ok" and tid not in selected_ids}
    for t in selected:
        if any(d in failed for d in t.get("depends_on", [])):
            skipped.append(t["id"])
            continue
        print(f"[{t['id']}] running...", flush=True)
        try:
            r = run_task(t, by_id, models, cfg, spec, contract, run_dir)
        except RuntimeError as e:
            r = {"id": t["id"], "model": t.get("model", cfg["default_model"]), "attempts": 0,
                 "status": "failed", "files": [], "summary": "", "errors": [str(e)], "notes": []}
        results.append(r)
        state[t["id"]] = r["status"]
        if r["status"] != "ok":
            failed.add(t["id"])
        print(f"[{t['id']}] {r['status']} after {r['attempts']} attempt(s)", flush=True)
        STATE_PATH.write_text(json.dumps(state, indent=2), encoding="utf-8")
    write_report(results, run_dir, skipped)
    write_studio_handoff(tasks, results, run_dir)
    print(f"\nReport: {run_dir / 'report.md'}\nStudio hand-off: {run_dir / 'studio_handoff.md'}")


if __name__ == "__main__":
    sys.exit(main())
