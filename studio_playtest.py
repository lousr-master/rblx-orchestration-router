#!/usr/bin/env python3
"""
Playtest command for orchestrate.py (stdlib only, Python 3.9+).

Asks the local model, through LM Studio and the Studio MCP, to run one playtest. It prints ONLY console
text that Studio's get_console_output tool returned (taken from the tool_call items of the LM Studio
response), never the model's own words. orchestrate.py reads the PIPELINE_ marker lines in that text.

Console lines that were already there before the playtest started are removed (the model must call
get_console_output once before it starts the playtest). If that baseline call is missing, nothing is
printed, because old PASS lines could otherwise make a failing test look like a pass.

Usage (orchestrate.py runs this through "playtest.command" in pipeline.config.json):
  python studio_playtest.py TASK_ID --tests name1,name2
Exit code 0 with empty output means "no usable result" (orchestrate.py stops the task and flags it).
A non-zero exit code means the command itself failed; the reason is printed to stderr.
"""
import argparse
import json
import os
import sys
import urllib.error
import urllib.request
from collections import Counter
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent
CONFIG_PATH = ROOT / "pipeline.config.json"
PROFILES_PATH = ROOT / "spec" / "mcp_profiles.json"
REPORTS_DIR = ROOT / "reports"

PLAYTEST_PROMPT = """Playtest for task {task_id}. Do these steps in order. Call one tool per step. Do not skip a step.
1. Call list_roblox_studios.
2. Call get_console_output. This records the old console lines.
3. Call start_stop_play to start a playtest in Play mode (the mode with a player character, not Run mode).
4. Call get_console_output.
5. Look at the console text from step 4. Stop reading when it contains a PIPELINE_PASS or PIPELINE_FAIL line for EVERY one of these test names: {tests}, and also a PIPELINE_DONE line. If not, call get_console_output again. Call it at most {polls} times in total after step 3.
6. Call start_stop_play to stop the playtest.
7. Reply with the single word DONE.
Never create, change or delete anything. Never write a tool result yourself."""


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


def native_url(cfg, override):
    if override:
        return override
    base = cfg.get("models", {}).get("local", {}).get("base_url", "http://localhost:1234/v1").rstrip("/")
    if base.endswith("/v1"):
        base = base[:-3]
    return base + "/api/v1/chat"


def build_body(profiles_cfg, prof, model, text, ctx, system_in_input):
    system = prof.get("system_prompt", "")
    body = {
        "model": model,
        "input": (system + "\n\n" + text) if (system_in_input and system) else text,
        "integrations": [{
            "type": "plugin",
            "id": profiles_cfg.get("server_id", "mcp/roblox-studio"),
            "allowed_tools": prof["allowed_tools"],
        }],
        "context_length": ctx,
    }
    if system and not system_in_input:
        body["system_prompt"] = system
    return body


def post(url, body, token, timeout):
    headers = {"Content-Type": "application/json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    req = urllib.request.Request(url, data=json.dumps(body).encode("utf-8"), headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return resp.status, json.load(resp)
    except urllib.error.HTTPError as e:
        return e.code, {"_error": e.read()[:1500].decode("utf-8", "replace")}
    except (urllib.error.URLError, TimeoutError, OSError) as e:
        return 0, {"_error": f"Could not reach LM Studio at {url}: {e}"}


def flatten_text(obj):
    """All text inside a tool result, whatever shape it has (string, JSON string, dict, list)."""
    if obj is None or isinstance(obj, (bool, int, float)):
        return []
    if isinstance(obj, str):
        if obj.lstrip()[:1] in ("{", "["):
            try:
                return flatten_text(json.loads(obj))
            except ValueError:
                pass
        return [obj]
    if isinstance(obj, dict):
        if isinstance(obj.get("text"), str):
            return [obj["text"]]
        out = []
        for v in obj.values():
            out += flatten_text(v)
        return out
    if isinstance(obj, list):
        out = []
        for v in obj:
            out += flatten_text(v)
        return out
    return []


def console_texts(resp):
    """From the ordered tool_call items: (baseline texts, texts read after the playtest started, tool names)."""
    items = resp.get("output") if isinstance(resp.get("output"), list) else []
    started, base, run, calls = False, [], [], []
    for it in items:
        if not isinstance(it, dict) or it.get("type") != "tool_call":
            continue
        tool = it.get("tool")
        calls.append(tool)
        if tool == "start_stop_play" and not started:
            started = True
        elif tool == "get_console_output":
            text = "\n".join(flatten_text(it.get("output")))
            (run if started else base).append(text)
    return base, run, calls


def new_lines(base_texts, run_texts):
    """Run text without baseline lines or lines already emitted by an earlier poll."""
    seen = Counter(line for t in base_texts for line in t.splitlines() if line.strip())
    out = []
    for text in run_texts:
        left = Counter(seen)
        added = Counter()
        for line in text.splitlines():
            if left.get(line, 0) > 0:
                left[line] -= 1
                continue
            out.append(line)
            if line.strip():
                added[line] += 1
        seen.update(added)
    return "\n".join(out)


def save_response(task_id, resp):
    REPORTS_DIR.mkdir(exist_ok=True)
    base = datetime.now().strftime("studio-playtest-%Y%m%d-%H%M%S")
    for n in range(1, 100):
        d = REPORTS_DIR / (base if n == 1 else f"{base}-{n}")
        try:
            d.mkdir(parents=True)
        except FileExistsError:
            continue
        (d / f"{task_id}.response.json").write_text(json.dumps(resp, indent=2), encoding="utf-8")
        return d
    return None


def die(msg, code=1):
    print(msg, file=sys.stderr)
    sys.exit(code)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("task_id")
    ap.add_argument("--tests", default=os.environ.get("PIPELINE_TESTS", ""))
    ap.add_argument("--profile", default="reporter")
    ap.add_argument("--model")
    ap.add_argument("--url")
    ap.add_argument("--context-length", type=int)
    ap.add_argument("--timeout", type=int, default=600)
    ap.add_argument("--polls", type=int, default=6)
    args = ap.parse_args()

    load_env()
    profiles_cfg = read_json(PROFILES_PATH)
    prof = profiles_cfg["profiles"].get(args.profile)
    if prof is None:
        die(f"Unknown profile '{args.profile}' in {PROFILES_PATH.name}.")
    if prof.get("allow_write"):
        die(f"Profile '{args.profile}' can change the place. A playtest must use a read-only profile.")
    cfg = read_json(CONFIG_PATH) if CONFIG_PATH.exists() else {}
    model = args.model or cfg.get("models", {}).get("local", {}).get("model", "")
    if not model or model.startswith("EDIT-ME"):
        die("No local model id. Set models.local.model in pipeline.config.json or pass --model.")
    ctx = args.context_length or profiles_cfg.get("context_length", 24576)
    url = native_url(cfg, args.url)
    token = os.environ.get("LM_API_TOKEN", "")
    text = PLAYTEST_PROMPT.format(task_id=args.task_id, polls=args.polls, tests=args.tests or "(none given)")

    body = build_body(profiles_cfg, prof, model, text, ctx, False)
    status, resp = post(url, body, token, args.timeout)
    if status == 400 and "system_prompt" in json.dumps(resp):
        status, resp = post(url, build_body(profiles_cfg, prof, model, text, ctx, True), token, args.timeout)
    if status != 200:
        hint = ""
        if status == 401:
            hint = " LM Studio rejected the token: check LM_API_TOKEN in .env and the token's MCP permission."
        die(f"LM Studio call failed (HTTP {status}): {str(resp.get('_error', resp))[:200]}.{hint}")

    save_response(args.task_id, resp)
    base, run, calls = console_texts(resp)
    stats = resp.get("stats") or {}
    print(f"[studio_playtest] tools called: {', '.join(str(c) for c in calls) or 'none'}; "
          f"reasoning tokens: {stats.get('reasoning_output_tokens', '?')}; "
          f"tokens/s: {stats.get('tokens_per_second', '?')}", file=sys.stderr)
    if not calls:
        print("[studio_playtest] no tool ran (the model wrote text instead of calling tools).", file=sys.stderr)
        return 0
    if not base:
        print("[studio_playtest] the model did not read the console before starting the playtest; "
              "old console lines cannot be removed, so nothing is returned.", file=sys.stderr)
        return 0
    if not run:
        print("[studio_playtest] the model did not read the console after starting the playtest.", file=sys.stderr)
        return 0
    sys.stdout.write(new_lines(base, run) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
