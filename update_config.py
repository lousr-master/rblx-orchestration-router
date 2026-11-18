#!/usr/bin/env python3
"""One-time edit of pipeline.config.json for the wave survival run. Keeps everything else (keys, local model id).
Run once:  python update_config.py      A copy of the old file is saved as pipeline.config.json.bak"""
import json
import shutil
from pathlib import Path

p = Path(__file__).resolve().parent / "pipeline.config.json"
shutil.copy(p, p.with_suffix(".json.bak"))
c = json.loads(p.read_text(encoding="utf-8"))
for k in ("g4-hydrogen", "g38-flash", "g36-flash", "g3-flash", "g25-flash"):
    if k in c["models"]:
        c["models"][k]["max_tokens"] = 60000
pt = c.setdefault("playtest", {})
pt["command"] = ["python", "studio_playtest.py", "{task_id}", "--tests", "{tests}", "--polls", "12"]
pt["timeout"] = 900
c["studio_exec"] = {
    "_note": "Runs a build script in Studio Edit mode through the local model. Changes the open place.",
    "command": ["python", "studio_exec.py", "{task_id}", "--script", "{script}", "--allow-write"],
    "timeout": 600,
}
p.write_text(json.dumps(c, indent=2) + "\n", encoding="utf-8")
print("pipeline.config.json updated (backup: pipeline.config.json.bak)")
