#!/usr/bin/env python3
"""
Diagnose the OpenRouter entry using the pipeline's own code path.
Put this file in the pipeline folder (next to orchestrate.py) and run:  python test_openrouter.py

It prints no key text. It sends ONE tiny request (uses 1 of the 50 daily free requests).
It does not change reports/router_state.json.
"""
import json
import os
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import orchestrate  # noqa: E402  (safe to import: main() only runs when executed directly)
import router  # noqa: E402

ENTRY = "openrouter"

print(f"Folder: {HERE}")
print(f"Config: {orchestrate.CONFIG_PATH}  exists={orchestrate.CONFIG_PATH.exists()}")
print(f".env:   {orchestrate.ROOT / '.env'}  exists={(orchestrate.ROOT / '.env').exists()}")

cfg = json.loads(orchestrate.CONFIG_PATH.read_text(encoding="utf-8"))
ecfg = cfg.get("models", {}).get(ENTRY)
if not ecfg:
    raise SystemExit(f"No '{ENTRY}' entry under models in pipeline.config.json")

var = ecfg.get("api_key_env", "")
print(f"\nEntry '{ENTRY}':")
print(f"  base_url    = {ecfg.get('base_url')!r}")
print(f"  model       = {ecfg.get('model')!r}")
print(f"  api_key_env = {var!r}")
if not var:
    print("  PROBLEM: api_key_env is empty, so the router sends 'Bearer not-needed'. Set it to OPENROUTER_API_KEY.")

before = os.environ.get(var) if var else None
orchestrate.load_env()
after = os.environ.get(var) if var else None

# Value written in .env (parsed the same simple way as orchestrate.load_env)
env_value = None
env_file = orchestrate.ROOT / ".env"
if env_file.exists():
    for line in env_file.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            k, v = line.split("=", 1)
            if k.strip() == var:
                env_value = v.strip().strip('"').strip("'")


def describe(value):
    if value is None:
        return "not set"
    return f"length {len(value)}, starts with 'sk-or-': {value.startswith('sk-or-')}, " \
           f"has spaces: {' ' in value}, has quotes: {chr(34) in value or chr(39) in value}"


print("\nKey check (key text is never printed):")
print(f"  set in Windows/terminal BEFORE .env was read: {describe(before)}")
print(f"  value written in .env:                         {describe(env_value)}")
print(f"  value the pipeline will use:                   {describe(after)}")
if before is not None and env_value is not None and before != env_value:
    print("  PROBLEM: a different key is already set in Windows or this terminal. "
          "It overrides .env, because the loader never replaces an existing variable.")
if env_value is None:
    print(f"  PROBLEM: no '{var}=' line found in .env")

state_file = orchestrate.ROUTER_STATE_PATH
if state_file.exists():
    try:
        st = json.loads(state_file.read_text(encoding="utf-8"))
        cd = st.get("entries", {}).get(ENTRY, {}).get("cooldown_until", 0)
        if cd > time.time():
            print(f"\nNOTE: reports/router_state.json holds a cooldown for '{ENTRY}' of "
                  f"{int(cd - time.time())}s. Delete that file to clear it.")
    except (OSError, ValueError):
        pass

print("\nSending one request through the pipeline's own http_chat()...")
entry = router.Entry(ENTRY, ecfg)
if entry.static_reason:
    raise SystemExit("Entry is unusable before any request: " + entry.static_reason)
try:
    text, tokens = router.http_chat(
        entry, [{"role": "user", "content": "Reply with the single word OK."}], 120)
    print("SUCCESS. Reply:", text[:200], "| tokens:", tokens)
except router.HttpFailure as f:
    print(f"FAILED. kind={f.kind} status={f.status}")
    print("Message:", str(f)[:500])
