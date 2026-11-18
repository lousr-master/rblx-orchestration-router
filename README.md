# Roblox multi-model pipeline

A planner model (Claude in chat, Gemini later) writes `spec/SPEC.md`, `spec/CONTRACT.md` and
`spec/tasks.json` with you. `orchestrate.py` sends each task to a model or model pool, writes the
returned files into `src/`, checks them, retries failures with the error text, and writes a report.
Rojo syncs `src/` into Studio. A local model using the Studio MCP does the non-script work
(parts, properties, UI, playtests, console reports). A strong model reviews the report.

Budget rule: $0. Anything that asks for payment is not used.

## Files
| File | What it does | Status |
|---|---|---|
| `orchestrate.py` | Runs tasks: routing, parallel scheduling, checks, retries, report | Local model run verified (old version); router version tested on a mock server only |
| `router.py` | Picks a model entry per request; limits, cooldowns, fallback (see `ROUTER_DESIGN.md`) | Mock-tested only |
| `studio_run.py` | Sends a hand-off to the local model with a per-profile MCP tool allowlist | Dry run only; first real call not tried |
| `spec/mcp_profiles.json` | MCP tool profiles (reporter, playtest, build) and draft system prompts | Drafts |
| `pipeline.config.json` | Model entries, pools, limits | In use |
| `spec/SPEC.md`, `spec/CONTRACT.md`, `spec/tasks.json` | Written per round with the planner | Templates (CONTRACT has TODOs) |
| `tests/` | `test_router.py`, `test_pipeline.py`, `mock_provider.py` | Pass on Linux; not run on Windows yet |
| `start-pipeline.bat` | Launcher for a session | Untested |
| `.env` | API keys, git-ignored | No keys yet |

## One-time setup (Windows)
1. Python 3.9+, git, Rokit. With Rokit install Rojo, StyLua and Selene. Install the Rojo plugin in Studio.
   In every new terminal: `set PATH=%USERPROFILE%\.rokit\bin;%PATH%` (or call the exe by full path).
2. Run `selene generate-roblox-std` once in the pipeline folder (creates `roblox.yml`, git-ignored).
3. Optional: `luau-analyze` plus Roblox's `globalTypes.d.luau` in the folder for type checks.
4. `git init`, set a project-local identity (`git config user.name` / `user.email`), commit. The place file
   is not tracked by git: publish it or copy it before experiments.
5. LM Studio: download a 7B coder model (currently `qwen2.5-coder-7b-instruct`, Q4_K_M), load it with
   context 24576, start the server (Developer tab, `http://localhost:1234`).
6. Edit `pipeline.config.json`: replace `EDIT-ME` only for models your tasks use. Keys go in `.env` (copy `.env.example`).
7. `python tests\test_router.py` and `python tests\test_pipeline.py` should both end with OK.

## Config
`models` entries are endpoints (OpenAI-compatible `base_url`, `model`, `api_key_env`, optional `limits`
and `max_in_flight`). `pools` are named ordered lists of entries. A task's `model` (or `pool`) names
either one entry (pinned, no fallback) or a pool (routed with fallback). Details, failure handling and
cooldown times are in `ROUTER_DESIGN.md`. Limits (`rpm`, `rpd`, `tpm`, `tpd`) must be copied by hand
from each provider's own limits page; without them only the provider's 429 answers protect you.
The local entry defaults to one request at a time, cloud entries to four.

## Each round
1. Work with the planner on SPEC.md / CONTRACT.md / tasks.json. Resolve every TODO.
2. `python orchestrate.py --list`, then `--dry-run` (shows waves, pool entries, which are usable, prompt sizes).
3. `python orchestrate.py`. Independent tasks run in parallel (3 at once by default; `--parallel N`, `1` = one at a time).
   `--task ID` redoes one task, `--force` redoes all. `reports/state.json` skips tasks already ok.
4. `python orchestrate.py --router-status` shows usage, cooldowns and missing keys per model entry.
5. Open `reports/latest.md`. Rojo has already synced the files (run `rojo serve` and press Connect first).
6. Studio side: run `studio_run.py` with the hand-off (below), or paste `reports/<run>/studio_handoff.md`
   into an LM Studio chat that has the Roblox integration on.
7. Playtest, fill in "Playtest notes" in the report, send the report to the planner.

Task fields: `id`, `title`, `description`, `outputs` (under `src/`, ending `.luau`, no two tasks may share one),
`model` or `pool`, `depends_on`, `context_files` (add a dependency if another task writes it), `studio_steps`,
optional `max_attempts`.

## Studio MCP with LM Studio
Verified here: the connection works and `search_game_tree` returned the Workspace at context 24k.
- Studio: Assistant, `...`, Manage MCP Servers, turn on Enable Studio as MCP server. Open only the TEST place.
- LM Studio: Integrations (called Program in some versions), Install, Edit mcp.json, add `Roblox_Studio`
  (`cmd.exe`, args `/c`, `%LOCALAPPDATA%\Roblox\mcp.bat`). The entry shows as `mcp/roblox-studio`.
  Studio shows a connected client only after a chat message has used the integration.
- Context 24576 (VRAM about 7.0 of 8.0 GB with the model loaded, so this is the ceiling). Close the browser
  and Discord during runs; committed memory is close to the Windows limit.
- The server lists about 27 tools plus extras not in Roblox's docs. Keep these 7 enabled in LM Studio:
  `list_roblox_studios`, `get_studio_state`, `get_console_output`, `search_game_tree`, `inspect_instance`,
  `start_stop_play`, `script_read`. Leave `multi_edit`, the `generate_*` and asset tools, `subagent`,
  `http_get`, `screen_capture` and the skill tools off. LM Studio has no saved toggle sets.
- Every call needs a `studio_id`; the model must call `list_roblox_studios` first.
- Write hand-off steps as one exact call each ("Call get_console_output, report the lines verbatim, stop on error").

`studio_run.py` (needs LM Studio 0.4.0+ and its setting that allows API calls to `mcp.json` servers; both unverified):
```
python studio_run.py --list-profiles
python studio_run.py --profile reporter --text "Call get_studio_state and report." --dry-run
python studio_run.py --profile reporter --prompt-file reports\<run>\studio_handoff.md
```
Profiles in `spec/mcp_profiles.json`: `reporter` (the 7 tools), `playtest` (adds character and input
simulation), `build` (adds `execute_luau`). The script refuses any tool outside its hard allowlist.
`build` also refuses to run without `--allow-write`, without `rojo_managed_paths` filled in from
`default.project.json`, or with uncommitted changes in `src/`. Output goes to `reports/latest_studio.md`.

Rojo owns every script in `src/`. The MCP model never creates or edits scripts. Names scripts depend on
(folders, attributes, tags) go in `CONTRACT.md`.

## Restarting a session
`start-pipeline.bat` is untested (its `lms` commands and the Studio process name are unverified). By hand:
set the Rokit PATH, load the model in LM Studio at 24576 and start its server, run `rojo serve`, open the
TEST place, press Connect in the Rojo plugin.

## Limits to remember
- Passing StyLua/Selene means "parses and lints", not "works". Logic and replication bugs show in playtests.
- A 7B local model can pass wrong tool arguments or invent results. Compare its reports with Studio.
- Free API tiers have rate limits and may keep or train on prompts; free endpoints can serve smaller or
  quantized models. Check each provider's current terms. One account per provider.
- Keys live only in `.env`. `reports/` is git-ignored but holds raw model output.
- `execute_luau` can change the open place. Use the test place, commit first, and keep version history in mind
  (publishing from a test session pushes test changes).
- Rojo cannot represent terrain, hand-built parts or some UI; those go in `studio_steps`.
- The router cannot see `studio_run.py` or an LM Studio chat. Do not run both against the local model at once.
- Stronger-model review of the report is the real quality gate.

## Not built yet
- `orchestrate.py` calling `studio_run.py` per task, and a review step in the loop.
- Gemini/Groq/OpenRouter keys and real limits in the config; a Roblox-specific local model bake-off.
- One-step startup with Studio open.
