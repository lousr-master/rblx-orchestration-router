#!/usr/bin/env python3
"""
Build the Hydrogen pack (stdlib only, Python 3.9+).

A person gives a large AI chat (Hydrogen, in AI Studio) the project context from these files.
That chat cannot read the repo, so each pack must be complete, free of secrets and cheap to update.

Usage:
  python make_pack.py                  # pack/START_PACK.md: the whole project in one file
  python make_pack.py --with-tests     # the same, plus tests/
  python make_pack.py --since HASH     # pack/CHANGES.md: the new STATE.md and the diff since HASH
  python make_pack.py --issue TASK_ID  # pack/ISSUE_<TASK_ID>.md: everything about one task
  python make_pack.py --install-hook   # git post-commit hook that rebuilds the start pack

Never included: .env, reports/raw, reports/router_state.json, git history (only the last ten
commit subjects are summarised in STATE.md), docs/.
"""
import argparse
import json
import re
import subprocess
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent
PACK_DIR = ROOT / "pack"
START_PACK_PATH = PACK_DIR / "START_PACK.md"
CHANGES_PATH = PACK_DIR / "CHANGES.md"
LAST_PACK_PATH = PACK_DIR / ".last_pack.json"
TASKS_PATH = ROOT / "spec" / "tasks.json"
CONFIG_PATH = ROOT / "pipeline.config.json"
STATE_PATH = ROOT / "reports" / "state.json"
REPORT_PATH = ROOT / "reports" / "latest.md"
TASKS_REL = "spec/tasks.json"
BRIEF_REL = "planner/HYDROGEN_BRIEF.md"
DEFAULT_SPEC = "spec/SPEC.md"
DEFAULT_BASE_CONTRACT = "spec/contract/base.md"
DEFAULT_WARN_TOKENS = 300000
SINCE_FRACTION = 0.25
MAX_REPORTED_SECRETS = 20

# Part 6 of the start pack, in this order. A missing file is reported, never silently dropped.
PIPELINE_FILES = (
    "orchestrate.py",
    "router.py",
    "studio_run.py",
    "studio_playtest.py",
    "studio_exec.py",
    "make_pack.py",
    "pipeline.config.json",
    "spec/mcp_profiles.json",
    "spec/TEMPLATE_RULES.md",
)

# API key shapes. The prefixes are assembled from pieces so that this file, which is part of
# every pack, never matches its own scan.
SECRET_RES = (
    (re.compile("A" + "Iza"), "a Google AI Studio API key"),
    (re.compile(r"(?<![A-Za-z0-9])" + "s" + "k" + r"-[A-Za-z0-9_-]{8,}"), "an OpenAI-style API key"),
    (re.compile(r"(?<![A-Za-z0-9])" + "nv" + "api" + r"-[A-Za-z0-9_-]{8,}"), "an NVIDIA NIM API key"),
    (re.compile(r"(?<![A-Za-z0-9])" + "g" + "sk" + r"_[A-Za-z0-9_-]{8,}"), "a Groq API key"),
)


def note(msg):
    print(f"note: {msg}")


def normalize(text):
    return text.replace("\r\n", "\n").replace("\r", "\n")


def read_text(path):
    try:
        return normalize(Path(path).read_text(encoding="utf-8", errors="replace"))
    except OSError:
        return None


def load_json(path, default):
    text = read_text(path)
    if text is None:
        return default
    try:
        return json.loads(text)
    except ValueError:
        return default


def line_count(text):
    return len(normalize(text).splitlines())


def git(args, root=None):
    """Return git's stdout, or None when git is missing or the command failed."""
    try:
        r = subprocess.run(
            ["git", *args], cwd=str(root or ROOT), capture_output=True, text=True,
            encoding="utf-8", errors="replace", timeout=120,
        )
    except (OSError, subprocess.TimeoutExpired):
        return None
    if r.returncode != 0:
        return None
    return r.stdout


def phase_id(phase):
    try:
        return int(phase.get("id"))
    except (TypeError, ValueError):
        return 1


class Plan:
    """The parts of spec/tasks.json that the pack needs."""

    def __init__(self, doc):
        doc = doc if isinstance(doc, dict) else {}
        self.tasks = [t for t in doc.get("tasks") or () if isinstance(t, dict) and t.get("id")]
        phases = [p for p in doc.get("phases") or () if isinstance(p, dict)]
        self.phases = sorted(phases, key=phase_id) or [{"id": 1, "name": "Phase 1"}]
        spec = doc.get("spec")
        self.spec = spec if isinstance(spec, str) and spec.strip() else DEFAULT_SPEC
        base = doc.get("base_contract")
        self.base_contract = base if isinstance(base, str) and base.strip() else DEFAULT_BASE_CONTRACT

    def by_id(self, task_id):
        for t in self.tasks:
            if t["id"] == task_id:
                return t
        return None

    def phase_of(self, task):
        try:
            return int(task.get("phase", 1) or 1)
        except (TypeError, ValueError):
            return 1

    def current_phase(self, state):
        """The lowest phase that has a task that is not ok (the whole plan when all are ok)."""
        for phase in self.phases:
            pid = phase_id(phase)
            tasks = [t for t in self.tasks if self.phase_of(t) == pid]
            if any(state.get(t["id"]) != "ok" for t in tasks):
                return pid
        return max((phase_id(p) for p in self.phases), default=1)

    def slices_upto(self, upto):
        out = []
        for phase in self.phases:
            pid = phase_id(phase)
            if pid > upto:
                continue
            rel = phase.get("contract")
            if not isinstance(rel, str) or not rel.strip():
                rel = f"spec/contract/phase{pid}.md"
            out.append(rel)
        return out


# --------------------------------------------------------------------------- secret scan

def env_values(root):
    """(name, value) for every non-empty value in .env. The file itself is never included."""
    text = read_text(Path(root) / ".env")
    if text is None:
        return []
    out = []
    for raw in text.splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        name, value = line.split("=", 1)
        value = value.strip().strip('"').strip("'")
        if len(value) >= 8:
            out.append((name.strip(), value))
    return out


def scan_parts(parts, root):
    """Every included line is checked for key shapes and for the values in .env."""
    env = env_values(root)
    issues = []
    for label, text in parts:
        for number, line in enumerate(normalize(text).splitlines(), 1):
            for rx, what in SECRET_RES:
                if rx.search(line):
                    issues.append(f"{label}:{number}: looks like {what}")
            for name, value in env:
                if value in line:
                    issues.append(f"{label}:{number}: contains the value of {name} from .env")
    return issues


def report_secrets(issues):
    print("ERROR: a secret is in the material that would be packed; nothing was written.")
    for item in issues[:MAX_REPORTED_SECRETS]:
        print(f"  {item}")
    if len(issues) > MAX_REPORTED_SECRETS:
        print(f"  ... and {len(issues) - MAX_REPORTED_SECRETS} more")
    print("Remove it (or move it to .env or to a hand-kept file outside the pack) and run again.")


# --------------------------------------------------------------------------- rendering

def assemble(parts):
    """One '=== <label> ===' line per part, then the body, then a blank line before the next."""
    chunks = []
    for label, text in parts:
        body = normalize(text)
        if not body.endswith("\n"):
            body += "\n"
        chunks.append(f"=== {label} ===\n{body}")
    return "\n".join(chunks)


def assemble_files(files):
    """The same, for (path, text) pairs: the marker is '=== FILE: <path> ==='."""
    return assemble([("FILE: " + rel, body) for rel, body in files])


def clean_purpose(text):
    s = " ".join(str(text).split())
    s = s.replace("|", "/")
    if len(s) > 110:
        s = s[:107].rstrip() + "..."
    return s or "-"


def purpose_of(rel, text, root=None):
    """The header PURPOSE, or the first comment or heading line."""
    body = normalize(text)
    if rel.endswith(".luau"):
        m = re.search(r"^[ \t]*(?:--[ \t]*)?PURPOSE:[ \t]*(.+)$", body, re.M)
        if m:
            return clean_purpose(m.group(1))
    if rel.endswith(".py"):
        m = re.search(r'"""(.*?)"""', body, re.S)
        if m:
            for line in m.group(1).splitlines():
                if line.strip():
                    return clean_purpose(line)
    if rel.endswith(".md"):
        for line in body.splitlines():
            s = line.strip()
            if s.startswith("#"):
                heading = s.lstrip("#").strip()
                if heading:
                    return clean_purpose(heading)
            elif s:
                return clean_purpose(s)
        return "-"
    if rel.endswith(".json"):
        doc = load_json(Path(root or ROOT) / rel, None)
        if isinstance(doc, dict):
            if isinstance(doc.get("_note"), str) and doc["_note"].strip():
                return clean_purpose(doc["_note"])
            if isinstance(doc.get("tasks"), list):
                return clean_purpose(f"Task plan: {len(doc['tasks'])} tasks, "
                                     f"{len(doc.get('phases') or [])} phase(s)")
        for line in body.splitlines():
            s = line.strip()
            if s and s not in ("{", "}", "[", "]"):
                return clean_purpose(s)
        return "-"
    for line in body.splitlines():
        s = line.strip()
        if s:
            return clean_purpose(s.lstrip("#/- \t"))
    return "-"


def render_index(rows):
    lines = [
        "# INDEX",
        "",
        "Every file in this pack, in pack order, with its line count and its purpose "
        "(from the file header, or its first comment line).",
        "",
        "| lines | file | purpose |",
        "|---:|---|---|",
    ]
    for rel, count, purpose in rows:
        lines.append(f"| {count} | {rel} | {purpose} |")
    return "\n".join(lines) + "\n"


# --------------------------------------------------------------------------- STATE

def report_sections(text):
    """Split reports/latest.md into {task id: [lines]} using its '##' and '###' headings."""
    sections = {}
    current = None
    for line in normalize(text).splitlines():
        s = line.strip()
        if s.startswith("### ") or s.startswith("## "):
            heading = s.lstrip("#").strip()
            current = heading.split(" - ")[0].strip()
            sections.setdefault(current, [])
            continue
        if current is not None:
            sections[current].append(line)
    return sections


def error_lines_for(lines):
    """The lines of the 'unresolved errors' code block of one report section."""
    out = []
    i = 0
    while i < len(lines):
        if lines[i].strip().startswith("- unresolved errors:"):
            i += 1
            while i < len(lines) and lines[i].strip() != "```":
                i += 1
            i += 1
            while i < len(lines) and lines[i].strip() != "```":
                if lines[i].strip():
                    out.append(lines[i].strip())
                i += 1
            break
        i += 1
    return out


def task_error_lines(task_id, state, root):
    report = read_text(Path(root) / "reports" / "latest.md") or ""
    lines = error_lines_for(report_sections(report).get(task_id, []))
    stored = state.get("_playtest_errors") if isinstance(state, dict) else None
    stored = stored.get(task_id) if isinstance(stored, dict) else None
    out = []
    if lines:
        out.extend(lines)
    if stored:
        out.extend(str(s) for s in stored)
    return out


def render_state(plan, state, root):
    now = datetime.now().strftime("%Y-%m-%d %H:%M")
    branch = (git(["rev-parse", "--abbrev-ref", "HEAD"], root) or "").strip() or "unknown"
    commit = (git(["rev-parse", "--short", "HEAD"], root) or "").strip() or "unknown"
    status = git(["status", "--porcelain"], root)
    dirty = "unknown" if status is None else ("yes" if status.strip() else "no")
    subjects = (git(["log", "-10", "--pretty=format:%s"], root) or "").splitlines()

    lines = [
        "# STATE (generated by make_pack.py; do not edit)",
        "",
        f"Generated: {now}",
        f"Branch: {branch}",
        f"Commit: {commit}",
        f"Uncommitted changes: {dirty}",
        "",
        "## Last 10 commits",
        "",
    ]
    if subjects:
        lines.extend(f"{n}. {s}" for n, s in enumerate(subjects[:10], 1))
    else:
        lines.append("(no git history available)")

    lines += ["", "## Task status", "", "| task | phase | status |", "|---|---:|---|"]
    if not Path(root, "reports", "state.json").exists():
        lines.append("| (reports/state.json not found) | - | every task counts as pending |")
    for task in plan.tasks:
        lines.append(f"| {task['id']} | {plan.phase_of(task)} | {state.get(task['id'], 'pending')} |")

    needs_review = [t["id"] for t in plan.tasks if state.get(t["id"]) == "needs_review"]
    stored = state.get("_playtest_errors") if isinstance(state, dict) else None
    if isinstance(stored, dict):
        needs_review += [tid for tid in stored if tid not in needs_review]
    lines += ["", "## Needs review: the error lines (from reports/latest.md)", ""]
    if not needs_review:
        lines.append("(no task needs review)")
    for tid in needs_review:
        errs = task_error_lines(tid, state, root)
        lines.append(f"### {tid}")
        lines.append("")
        if errs:
            lines.extend(f"- {ln}" for ln in errs)
        else:
            lines.append("- (no error lines in reports/latest.md for this task)")
        lines.append("")

    current = plan.current_phase(state)
    lines += [
        "## Phase status",
        "",
        "| phase | name | ok | needs_review | failed | pending | tasks |",
        "|---|---|---:|---:|---:|---:|---:|",
    ]
    for phase in plan.phases:
        pid = phase_id(phase)
        tasks = [t for t in plan.tasks if plan.phase_of(t) == pid]
        counts = {"ok": 0, "needs_review": 0, "failed": 0, "pending": 0}
        for t in tasks:
            st = state.get(t["id"], "pending")
            counts[st if st in counts else "failed"] += 1
        name = str(phase.get("name") or f"Phase {pid}").replace("|", "/")
        lines.append(f"| {pid} | {name} | {counts['ok']} | {counts['needs_review']} | "
                     f"{counts['failed']} | {counts['pending']} | {len(tasks)} |")
    lines += ["", f"Current phase: {current} (the lowest phase that has a task that is not ok).", ""]
    return "\n".join(lines)


# --------------------------------------------------------------------------- start pack

def rest_parts(plan, state, root, include_tests):
    """Every start-pack part except the brief, STATE.md and INDEX.md, in pack order."""
    parts, seen = [], set()

    def add(rel, required=False):
        rel = str(rel).replace("\\", "/")
        if rel in seen:
            note(f"duplicate, skipped: {rel}")
            return
        text = read_text(Path(root) / rel)
        if text is None:
            note(f"missing, {'required' if required else 'optional'}, skipped: {rel}")
            return
        seen.add(rel)
        parts.append((rel, text))

    # 4. the spec of the plan, the base contract, and the slices up to the current phase
    add(plan.spec, required=True)
    add(plan.base_contract)
    for rel in plan.slices_upto(plan.current_phase(state)):
        add(rel)
    # 5. the plan itself
    add(TASKS_REL, required=True)
    # 6. the pipeline code
    for rel in PIPELINE_FILES:
        add(rel)
    # 7. every .luau file under src/ and studio/
    for base in ("src", "studio"):
        folder = Path(root) / base
        if not folder.is_dir():
            note(f"no {base}/ folder; no .luau files from it")
            continue
        for path in sorted(folder.rglob("*.luau")):
            add(path.relative_to(root).as_posix())
    # 8. tests/, only on request
    if include_tests:
        folder = Path(root) / "tests"
        if folder.is_dir():
            for path in sorted(folder.rglob("*")):
                if path.is_file() and "__pycache__" not in path.parts and path.suffix != ".pyc":
                    add(path.relative_to(root).as_posix())
        else:
            note("--with-tests was given but there is no tests/ folder")
    return parts


def build_start_pack(plan, state, root, include_tests):
    parts = []
    brief = read_text(Path(root) / BRIEF_REL)
    if brief is None:
        note(f"missing, skipped: {BRIEF_REL} (the hand-kept brief Hydrogen reads first)")
    else:
        parts.append((BRIEF_REL, brief))
    state_pos = len(parts)
    parts.append(("STATE.md", render_state(plan, state, root)))
    rest = rest_parts(plan, state, root, include_tests)
    parts.extend(rest)

    base_rows = [(rel, line_count(text), purpose_of(rel, text, root)) for rel, text in parts]
    index_row_text = "This index: every file of the pack, its line count and its purpose."
    start_row_text = "This file: every part of the pack, one '=== FILE: <path> ===' line each."
    index_text, start_text = "", ""
    for _ in range(8):
        index_lines = line_count(index_text) if index_text else 1
        start_lines = line_count(start_text) if start_text else 1
        rows = list(base_rows)
        rows.insert(state_pos + 1, ("INDEX.md", index_lines, index_row_text))
        rows.append(("START_PACK.md", start_lines, start_row_text))
        new_index = render_index(rows)
        new_start = assemble_files(parts[:state_pos + 1] + [("INDEX.md", new_index)] + parts[state_pos + 1:])
        stable = line_count(new_index) == index_lines and line_count(new_start) == start_lines
        index_text, start_text = new_index, new_start
        if stable:
            break

    final_parts = parts[:state_pos + 1] + [("INDEX.md", index_text)] + parts[state_pos + 1:]
    text = assemble_files(final_parts)
    labels = [("FILE: " + rel, body) for rel, body in final_parts]
    return labels, text


# --------------------------------------------------------------------------- changes

def last_pack_chars(root):
    text = read_text(Path(root) / "pack" / "START_PACK.md")
    if text is not None:
        return len(text)
    doc = load_json(Path(root) / "pack" / ".last_pack.json", {})
    if isinstance(doc, dict) and isinstance(doc.get("chars"), int):
        return doc["chars"]
    return None


def build_changes(plan, state, root, since):
    last = last_pack_chars(root)
    if last is None:
        print("ERROR: no start pack found. Run make_pack.py without --since first.")
        return 1
    if git(["rev-parse", "--verify", "--quiet", since + "^{commit}"], root) is None:
        print(f"ERROR: '{since}' is not a commit in this repository.")
        return 2

    files = []
    if (Path(root) / BRIEF_REL).is_file():
        files.append(BRIEF_REL)
    files += [rel for rel, _ in rest_parts(plan, state, root, include_tests=False)]

    tracked_out = git(["ls-files", "--", *files], root) or ""
    tracked = [ln.strip() for ln in tracked_out.splitlines() if ln.strip()]
    diff = ""
    if tracked:
        diff = git(["diff", since, "--", *tracked], root) or ""
    untracked_out = git(["ls-files", "--others", "--exclude-standard", "--", *files], root) or ""
    untracked = [ln.strip() for ln in untracked_out.splitlines() if ln.strip()]
    blocks = []
    for rel in untracked:
        text = read_text(Path(root) / rel)
        if text is not None:
            blocks.append((rel, text))

    diff_parts = [("DIFF: " + since + "..WORKTREE", diff)] + [("FILE: " + rel, text) for rel, text in blocks]
    diff_size = len(diff) + sum(len(t) for _, t in blocks)
    if last and diff_size > SINCE_FRACTION * last:
        print("start a new chat: run make_pack.py without --since")
        print(f"(the diff is {diff_size} characters, more than 25% of the last start pack, {last})")
        return 0

    state_text = render_state(plan, state, root)
    scanned = [("FILE: STATE.md", state_text), ("DIFF: " + since + "..WORKTREE", diff)]
    scanned += [("FILE: " + rel, text) for rel, text in blocks]
    issues = scan_parts(scanned, root)
    if issues:
        report_secrets(issues)
        return 2

    head = [("FILE: STATE.md", state_text)]
    tail = []
    if blocks:
        tail = [("DIFF: " + since + "..WORKTREE", diff if diff.strip() else "(no changes in tracked files)")]
        for rel, text in blocks:
            tail.append((f"NEW FILE (untracked): {rel}", text))
    else:
        tail = [("DIFF: " + since + "..WORKTREE",
                 diff if diff.strip() else "(no changes in the files of the start pack)")]

    text = assemble(head + tail)
    PACK_DIR.mkdir(parents=True, exist_ok=True)
    CHANGES_PATH.write_text(text, encoding="utf-8")
    size_line("pack/CHANGES.md", head + tail, text)
    print(f"pack built from {(git(['rev-parse', '--short', 'HEAD'], root) or 'unknown').strip()}")
    return 0


# --------------------------------------------------------------------------- issue

def latest_report_file(root, task_id, kind):
    """The newest reports/<run>/<task>.attempt<N>.txt (or .playtest<N>.txt)."""
    folder = Path(root) / "reports"
    if not folder.is_dir():
        return None
    best = None
    for path in folder.glob(f"*/{task_id}.{kind}*.txt"):
        m = re.search(r"(\d+)\.txt$", path.name)
        number = int(m.group(1)) if m else 0
        key = (path.parent.name, number)
        if best is None or key > best[0]:
            best = (key, path)
    return best[1] if best else None


def build_issue(plan, state, root, task_id):
    task = plan.by_id(task_id)
    if task is None:
        known = ", ".join(t["id"] for t in plan.tasks) or "(none)"
        print(f"ERROR: unknown task id '{task_id}'. Known ids: {known}", file=sys.stderr)
        return 2

    parts, missing, seen = [], [], set()

    def add(rel, required=False):
        rel = str(rel).replace("\\", "/")
        if rel in seen:
            return
        text = read_text(Path(root) / rel)
        if text is None:
            missing.append(rel)
            if required:
                note(f"missing task file: {rel}")
            return
        seen.add(rel)
        parts.append(("FILE: " + rel, text))

    parts.append((f"TASK: {task_id}", json.dumps(task, indent=2, ensure_ascii=False) + "\n"))

    # its output files
    for rel in task.get("outputs") or ():
        add(rel, required=True)
    # the outputs of the tasks it depends on
    for dep in task.get("depends_on") or ():
        dep_task = plan.by_id(dep)
        if dep_task is None:
            note(f"depends_on names an unknown task: {dep}")
            continue
        for rel in dep_task.get("outputs") or ():
            add(rel, required=True)
    # its context files
    for rel in task.get("context_files") or ():
        add(rel, required=True)

    attempt = latest_report_file(root, task_id, "attempt")
    if attempt is not None:
        rel = attempt.relative_to(root).as_posix()
        parts.append(("FILE: " + rel + " (latest raw attempt)", read_text(attempt) or ""))
    else:
        missing.append(f"reports/*/{task_id}.attempt*.txt (no attempt recorded yet)")

    playtest = latest_report_file(root, task_id, "playtest")
    if playtest is not None:
        rel = playtest.relative_to(root).as_posix()
        parts.append(("FILE: " + rel + " (latest playtest text)", read_text(playtest) or ""))
    else:
        missing.append(f"reports/*/{task_id}.playtest*.txt (no playtest recorded yet)")

    errors = task_error_lines(task_id, state, root)
    parts.append(("ERRORS: " + task_id + " (reports/latest.md)",
                  ("\n".join(errors) + "\n") if errors else "(no error lines for this task)\n"))

    add(plan.spec)
    add(plan.base_contract)
    for rel in plan.slices_upto(plan.phase_of(task)):
        add(rel)

    if missing:
        parts.append(("NOTES", "Not in this bundle (missing on disk or not produced yet):\n"
                               + "\n".join(f"- {rel}" for rel in missing) + "\n"))

    issues = scan_parts(parts, root)
    if issues:
        report_secrets(issues)
        return 2

    text = assemble(parts)
    PACK_DIR.mkdir(parents=True, exist_ok=True)
    path = PACK_DIR / f"ISSUE_{task_id}.md"
    path.write_text(text, encoding="utf-8")
    size_line(f"pack/ISSUE_{task_id}.md", parts, text)
    print(f"pack built from {(git(['rev-parse', '--short', 'HEAD'], root) or 'unknown').strip()}")
    return 0


# --------------------------------------------------------------------------- hook

def install_hook(root):
    path_text = git(["rev-parse", "--git-path", "hooks/post-commit"], root)
    if path_text and path_text.strip():
        candidate = Path(path_text.strip())
        hook = candidate if candidate.is_absolute() else Path(root) / candidate
    else:
        hook = Path(root) / ".git" / "hooks" / "post-commit"
    if hook.exists():
        print(f"post-commit hook already exists: {hook}")
        print("Not replaced. Remove it yourself if you want make_pack.py to install its own.")
        return 1
    python = sys.executable.replace("\\", "/")
    text = (
        "#!/bin/sh\n"
        "# Installed by make_pack.py: rebuild pack/START_PACK.md after every commit.\n"
        "# A pack failure never fails the commit.\n"
        'cd "$(git rev-parse --show-toplevel 2>/dev/null)" 2>/dev/null || exit 0\n'
        f'if "{python}" make_pack.py >/dev/null 2>&1; then exit 0; fi\n'
        'if command -v python >/dev/null 2>&1 && python make_pack.py >/dev/null 2>&1; then exit 0; fi\n'
        'echo "make_pack.py failed; the pack was not updated (the commit is fine)"\n'
        "exit 0\n"
    )
    hook.parent.mkdir(parents=True, exist_ok=True)
    hook.write_text(text, encoding="utf-8", newline="\n")
    try:
        hook.chmod(0o755)
    except OSError:
        pass
    print(f"installed post-commit hook: {hook}")
    return 0


# --------------------------------------------------------------------------- size

def warn_tokens():
    cfg = load_json(CONFIG_PATH, {})
    value = cfg.get("pack_warn_tokens") if isinstance(cfg, dict) else None
    try:
        return int(value)
    except (TypeError, ValueError):
        return DEFAULT_WARN_TOKENS


def size_line(label, parts, text):
    chars = len(text)
    tokens = chars // 4
    uploaded = len([1 for lab, _ in parts if lab.startswith("FILE: ")])
    print(f"{label}: {uploaded} file(s), {line_count(text)} lines, {chars} chars, ~{tokens} tokens")
    limit = warn_tokens()
    if tokens > limit:
        print(f"WARNING: ~{tokens} tokens is above pack_warn_tokens ({limit}). Ten largest files:")
        ranked = sorted(((lab.replace("FILE: ", ""), len(body)) for lab, body in parts),
                        key=lambda item: -item[1])[:10]
        for i, (rel, size) in enumerate(ranked, 1):
            print(f"  {i:2}. {rel}  {size} chars, ~{size // 4} tokens")
    return tokens


# --------------------------------------------------------------------------- main

def main(argv=None):
    ap = argparse.ArgumentParser(description="Build the Hydrogen pack from this repository.")
    ap.add_argument("--since", metavar="HASH",
                    help="write pack/CHANGES.md: the new STATE.md and the diff since HASH")
    ap.add_argument("--issue", metavar="TASK_ID",
                    help="write pack/ISSUE_<TASK_ID>.md: one task with everything it needs")
    ap.add_argument("--install-hook", action="store_true",
                    help="install a git post-commit hook that runs make_pack.py")
    ap.add_argument("--with-tests", action="store_true", help="include tests/ in the start pack")
    args = ap.parse_args(argv)

    root = ROOT
    if args.install_hook:
        return install_hook(root)
    if args.since and args.issue:
        print("ERROR: use one of --since HASH or --issue TASK_ID, not both.", file=sys.stderr)
        return 2

    plan = Plan(load_json(TASKS_PATH, {}))
    state = load_json(STATE_PATH, {})
    if not isinstance(state, dict):
        state = {}

    if args.issue:
        return build_issue(plan, state, root, args.issue)
    if args.since:
        return build_changes(plan, state, root, args.since)

    labels, text = build_start_pack(plan, state, root, args.with_tests)
    issues = scan_parts(labels, root)
    if issues:
        report_secrets(issues)
        return 2

    PACK_DIR.mkdir(parents=True, exist_ok=True)
    START_PACK_PATH.write_text(text, encoding="utf-8")
    commit = (git(["rev-parse", "--short", "HEAD"], root) or "unknown").strip()
    branch = (git(["rev-parse", "--abbrev-ref", "HEAD"], root) or "unknown").strip()
    tokens = size_line("pack/START_PACK.md", labels, text)
    LAST_PACK_PATH.write_text(json.dumps({
        "built": datetime.now().strftime("%Y-%m-%dT%H:%M:%S"),
        "branch": branch,
        "commit": commit,
        "file": "pack/START_PACK.md",
        "files": len(labels),
        "lines": line_count(text),
        "chars": len(text),
        "est_tokens": tokens,
    }, indent=2) + "\n", encoding="utf-8")
    print(f"pack built from {commit}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
