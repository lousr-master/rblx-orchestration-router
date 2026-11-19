#!/usr/bin/env python3
"""
Studio build command for orchestrate.py (stdlib only, Python 3.9+).

Asks the local model, through LM Studio and the Studio MCP, to run ONE build script with execute_luau in Edit
mode. The script was written by a cloud model; the local model only passes it on. This program then checks the
tool call itself: execute_luau must have been called, the code it received must equal the script (so a model
that shortened or changed it is caught), and the tool result must not look like an error.

Exit codes (orchestrate.py reads them):
  0  built
  2  the script ran and Studio reported an error (the cloud model can fix the script); text goes to stdout
  1  anything else (LM Studio unreachable, wrong token, the model did not call the tool, code was changed)

This command changes the open place. It refuses to run without --allow-write, and without a filled
rojo_managed_paths list in spec/mcp_profiles.json (profile "build").

Usage (orchestrate.py runs it through "studio_exec.command" in pipeline.config.json):
  python studio_exec.py TASK_ID --script studio/build/WorldBuild.luau --allow-write
"""
import argparse
import json
import os
import re
import sys
from pathlib import Path

import studio_playtest as sp

ROOT = Path(__file__).resolve().parent
ERROR_RE = re.compile(r"\b(error|failed|exception|attempt to|is not a valid member|syntax)\b", re.I)

BUILD_PROMPT = """Build step for task {task_id}. Do these steps in order. Call one tool per step.
1. Call list_roblox_studios.
2. Call execute_luau with datamodel_type "Edit" and the argument `code` set to EXACTLY the script between the lines BEGIN SCRIPT and END SCRIPT. Copy it character for character. Do not shorten, fix, reformat or comment it. Call execute_luau only once.
3. Reply with the single word DONE.
Never write a tool result yourself.
BEGIN SCRIPT
{script}
END SCRIPT"""


def norm(text):
    return re.sub(r"\s+", "", text or "")


def execute_calls(resp):
    items = resp.get("output") if isinstance(resp.get("output"), list) else []
    return [it for it in items if isinstance(it, dict) and it.get("type") == "tool_call"
            and it.get("tool") == "execute_luau"]


def code_of(call):
    args = call.get("arguments")
    if isinstance(args, str):
        try:
            args = json.loads(args)
        except ValueError:
            return args
    if isinstance(args, dict):
        for key in ("code", "script", "source", "luau"):
            if isinstance(args.get(key), str):
                return args[key]
    return ""


def judge(resp, script_text):
    """Returns (exit_code, message)."""
    calls = execute_calls(resp)
    if not calls:
        return 1, "the model never called execute_luau"
    if len(calls) > 1:
        return 1, f"the model called execute_luau {len(calls)} times; one call was expected"
    call = calls[0]
    if norm(code_of(call)) != norm(script_text):
        return 1, "the code sent to execute_luau is not the script (the model changed or shortened it)"
    text = "\n".join(sp.flatten_text(call.get("output"))).strip()
    if not text:
        return 1, "execute_luau returned no result text"
    if ERROR_RE.search(text) and "BUILD_OK" not in text:
        return 2, text[-3000:]
    return 0, text


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("task_id")
    ap.add_argument("--script", required=True)
    ap.add_argument("--profile", default="build")
    ap.add_argument("--allow-write", action="store_true")
    ap.add_argument("--model")
    ap.add_argument("--url")
    ap.add_argument("--context-length", type=int)
    ap.add_argument("--timeout", type=int, default=600)
    ap.add_argument("--tries", type=int, default=2, help="times to ask the model again when it changed the code")
    ap.add_argument("--direct", action="store_true", help="call Roblox mcp.bat directly without LM Studio")
    args = ap.parse_args()

    sp.load_env()
    profiles_cfg = sp.read_json(sp.PROFILES_PATH)
    prof = profiles_cfg["profiles"].get(args.profile)
    if prof is None:
        sp.die(f"Unknown profile '{args.profile}' in {sp.PROFILES_PATH.name}.")
    if not prof.get("allow_write"):
        sp.die(f"Profile '{args.profile}' is read-only; a build needs a profile with allow_write.")
    if "execute_luau" not in prof.get("allowed_tools", []):
        sp.die(f"Profile '{args.profile}' does not allow execute_luau.")
    if not args.allow_write:
        sp.die("This command changes the open place. Add --allow-write to the command in pipeline.config.json if you mean it.")
    paths = prof.get("rojo_managed_paths") or []
    if not paths or any("TODO" in p for p in paths):
        sp.die(f"Fill rojo_managed_paths for profile '{args.profile}' in {sp.PROFILES_PATH.name} first.")

    script_path = (ROOT / args.script).resolve()
    if not str(script_path).startswith(str(ROOT)):
        sp.die("The script must be inside the project folder.")
    if not script_path.exists():
        sp.die(f"Script not found: {args.script}")
    script_text = script_path.read_text(encoding="utf-8")
    
    if args.direct:
        from mcp_client import McpError, RobloxMcp
        try:
            with RobloxMcp(allow_write=True) as mcp:
                sid = mcp.get_studio_id()
                is_err, text = mcp.call(
                    "execute_luau",
                    {"studio_id": sid, "datamodel_type": "Edit", "code": script_text},
                    timeout=args.timeout,
                )
        except McpError as e:
            sp.die(str(e), code=1)
        if is_err or (ERROR_RE.search(text) and "BUILD_OK" not in text):
            print(text[-3000:])
            return 2
        print(text or "BUILD_OK")
        return 0

    cfg = sp.read_json(sp.CONFIG_PATH) if sp.CONFIG_PATH.exists() else {}
    model = args.model or cfg.get("models", {}).get("local", {}).get("model", "")
    if not model or model.startswith("EDIT-ME"):
        sp.die("No local model id. Set models.local.model in pipeline.config.json or pass --model.")
    ctx = args.context_length or profiles_cfg.get("context_length", 24576)
    url = sp.native_url(cfg, args.url)
    token = os.environ.get("LM_API_TOKEN", "")
    prof = {**prof, "system_prompt": prof.get("system_prompt", "")
            + "\nRojo-managed locations (never touch): " + ", ".join(paths) + "."}
    text = BUILD_PROMPT.format(task_id=args.task_id, script=script_text.rstrip("\n"))

    last = "no attempt was made"
    for attempt in range(1, max(1, args.tries) + 1):
        body = sp.build_body(profiles_cfg, prof, model, text, ctx, False)
        status, resp = sp.post(url, body, token, args.timeout)
        if status == 400 and "system_prompt" in json.dumps(resp):
            status, resp = sp.post(url, sp.build_body(profiles_cfg, prof, model, text, ctx, True), token, args.timeout)
        if status != 200:
            hint = " Check LM_API_TOKEN in .env and the token's MCP permission." if status == 401 else ""
            sp.die(f"LM Studio call failed (HTTP {status}): {str(resp.get('_error', resp))[:200]}.{hint}")
        sp.save_response(f"{args.task_id}.exec{attempt}", resp)
        code, msg = judge(resp, script_text)
        print(f"[studio_exec] try {attempt}: exit {code}", file=sys.stderr)
        if code == 0:
            print(msg)
            return 0
        if code == 2:
            print(msg)
            return 2
        last = msg
    sp.die(f"Build not confirmed: {last}.")


if __name__ == "__main__":
    sys.exit(main())
