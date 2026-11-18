#!/usr/bin/env python3
"""
Send a Studio hand-off to the local LM Studio model with a per-task MCP tool allowlist.
Stdlib only, Python 3.9+.

Uses LM Studio's native endpoint POST /api/v1/chat (needs LM Studio 0.4.0+), whose
`integrations` field takes {"type": "plugin", "id": "mcp/<label>", "allowed_tools": [...]}.
The model can only call the tools in the chosen profile (spec/mcp_profiles.json).

Usage:
  python studio_run.py --list-profiles
  python studio_run.py --profile reporter --text "Call get_studio_state and report."
  python studio_run.py --profile reporter --prompt-file reports/<run>/studio_handoff.md
  python studio_run.py --profile reporter --text "..." --dry-run     # prints the request, sends nothing
  python studio_run.py --profile build --prompt-file ... --allow-write

UNVERIFIED on this setup (check with --dry-run and a small read-only call first):
  - the plugin id ("mcp/roblox-studio"), the `system_prompt` field name, and the response shape
  - that LM Studio's developer setting allowing API calls to mcp.json servers is switched on
  - that allowed_tools removes unused tool schemas from the context (compare token counts)
"""
import argparse
import json
import os
import subprocess
import sys
import urllib.error
import urllib.request
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent
CONFIG_PATH = ROOT / "pipeline.config.json"
PROFILES_PATH = ROOT / "spec" / "mcp_profiles.json"
REPORTS_DIR = ROOT / "reports"

# Hard allowlist. A profile may only contain these. Everything else the server exposes
# (multi_edit, generate_*, asset tools, subagent, http_get, skill tools, ...) is refused here
# no matter what the profiles file says. Edit this set deliberately if you ever need more.
ALLOWED_EVER = {
    "list_roblox_studios", "get_studio_state", "get_console_output", "search_game_tree",
    "inspect_instance", "start_stop_play", "script_read",
    "character_navigation", "user_keyboard_input", "user_mouse_input",
    "execute_luau",
}
WRITE_TOOLS = {"execute_luau"}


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


def src_is_clean():
    """True/False, or None when git is unavailable."""
    try:
        r = subprocess.run(["git", "status", "--porcelain", "--", "src"],
                           capture_output=True, text=True, cwd=ROOT)
    except FileNotFoundError:
        return None
    if r.returncode != 0:
        return None
    return r.stdout.strip() == ""


def check_profile(name, prof, args):
    tools = prof.get("allowed_tools", [])
    if not tools:
        raise SystemExit(f"Profile '{name}' has no allowed_tools.")
    bad = [t for t in tools if t not in ALLOWED_EVER]
    if bad:
        raise SystemExit(f"Profile '{name}' lists tools this script refuses to expose: {', '.join(bad)}. "
                         f"Allowed set is in ALLOWED_EVER inside studio_run.py.")
    writes = [t for t in tools if t in WRITE_TOOLS]
    if writes and not prof.get("allow_write"):
        raise SystemExit(f"Profile '{name}' contains {writes} but allow_write is not true.")
    if prof.get("allow_write"):
        if not args.allow_write:
            raise SystemExit(f"Profile '{name}' can change the open place. Re-run with --allow-write if you mean it.")
        paths = prof.get("rojo_managed_paths") or []
        if not paths or any("TODO" in p for p in paths):
            raise SystemExit(f"Profile '{name}': fill rojo_managed_paths in {PROFILES_PATH.name} first "
                             f"(from default.project.json), so the model is told what not to touch.")
        if not args.skip_git_check:
            clean = src_is_clean()
            if clean is None:
                raise SystemExit("Could not run git to check src/. Commit your work, then use --skip-git-check.")
            if not clean:
                raise SystemExit("src/ has uncommitted changes. Commit first, or pass --skip-git-check.")


def build_body(profiles_cfg, prof, model, text, ctx, system_in_input):
    system = prof.get("system_prompt", "")
    if prof.get("rojo_managed_paths"):
        system += "\nRojo-managed locations (never touch): " + ", ".join(prof["rojo_managed_paths"]) + "."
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
    except (urllib.error.URLError, TimeoutError) as e:
        raise SystemExit(f"Could not reach LM Studio at {url}: {e}\n"
                         "Is the LM Studio server running (Developer tab) and is the model loaded?")


def render(resp):
    out = []
    items = resp.get("output")
    if not isinstance(items, list):
        out.append("(unexpected response shape; raw JSON below)")
        out.append(json.dumps(resp, indent=2)[:6000])
    else:
        for item in items:
            kind = item.get("type", "?")
            if kind == "message":
                content = item.get("content")
                out.append(content if isinstance(content, str) else json.dumps(content))
            else:
                out.append(f"[{kind}] " + json.dumps(item)[:2000])
    stats = resp.get("stats")
    if stats:
        out.append("\n[stats] " + json.dumps(stats))
    return "\n".join(out)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--list-profiles", action="store_true")
    ap.add_argument("--profile")
    ap.add_argument("--prompt-file")
    ap.add_argument("--text")
    ap.add_argument("--model")
    ap.add_argument("--url")
    ap.add_argument("--context-length", type=int)
    ap.add_argument("--timeout", type=int, default=900)
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--allow-write", action="store_true")
    ap.add_argument("--skip-git-check", action="store_true")
    ap.add_argument("--system-in-input", action="store_true",
                    help="put the system prompt at the top of the input instead of the system_prompt field")
    args = ap.parse_args()

    load_env()
    profiles_cfg = read_json(PROFILES_PATH)
    profiles = profiles_cfg["profiles"]

    if args.list_profiles:
        for name, p in profiles.items():
            print(f"{name:10} write={p.get('allow_write', False)!s:5} tools={', '.join(p['allowed_tools'])}")
        return
    if not args.profile or args.profile not in profiles:
        raise SystemExit(f"--profile required, one of: {', '.join(profiles)}")
    if bool(args.text) == bool(args.prompt_file):
        raise SystemExit("Give exactly one of --text or --prompt-file.")

    prof = profiles[args.profile]
    check_profile(args.profile, prof, args)

    cfg = read_json(CONFIG_PATH) if CONFIG_PATH.exists() else {}
    model = args.model or cfg.get("models", {}).get("local", {}).get("model", "")
    if not model or model.startswith("EDIT-ME"):
        raise SystemExit("No local model id. Set models.local.model in pipeline.config.json or pass --model.")
    text = args.text or Path(args.prompt_file).read_text(encoding="utf-8")
    ctx = args.context_length or profiles_cfg.get("context_length", 24576)
    url = native_url(cfg, args.url)
    token = os.environ.get("LM_API_TOKEN", "")

    body = build_body(profiles_cfg, prof, model, text, ctx, args.system_in_input)
    if args.dry_run:
        print(f"POST {url}\n{json.dumps(body, indent=2)}")
        return

    print(f"[{args.profile}] sending to {url} ({len(prof['allowed_tools'])} tools allowed, context {ctx})", flush=True)
    status, resp = post(url, body, token, args.timeout)
    if status == 400 and not args.system_in_input and "system_prompt" in json.dumps(resp):
        print("Server rejected system_prompt; retrying with the system text at the top of the input.", flush=True)
        body = build_body(profiles_cfg, prof, model, text, ctx, True)
        status, resp = post(url, body, token, args.timeout)
    if status != 200:
        raise SystemExit(f"HTTP {status}: {resp.get('_error', resp)}\n"
                         "Common causes: LM Studio older than 0.4.0, the developer setting that allows API "
                         "calls to mcp.json servers is off, wrong plugin id, model not loaded.")

    REPORTS_DIR.mkdir(exist_ok=True)
    base = datetime.now().strftime("studio-%Y%m%d-%H%M%S")
    run_dir = None
    for n in range(1, 100):
        candidate = REPORTS_DIR / (base if n == 1 else f"{base}-{n}")
        try:
            candidate.mkdir(parents=True)
            run_dir = candidate
            break
        except FileExistsError:
            continue
    if run_dir is None:
        raise SystemExit("Could not create a report folder under reports/")
    (run_dir / f"{args.profile}.response.json").write_text(json.dumps(resp, indent=2), encoding="utf-8")
    transcript = render(resp)
    report = (f"# Studio run ({args.profile})\n\n"
              "Local 7B model output. Compare against Studio itself; it can misreport or invent results.\n\n"
              + transcript + "\n")
    (run_dir / "studio_report.md").write_text(report, encoding="utf-8")
    (REPORTS_DIR / "latest_studio.md").write_text(report, encoding="utf-8")
    print(report)
    print(f"Saved: {run_dir}")


if __name__ == "__main__":
    sys.exit(main())
