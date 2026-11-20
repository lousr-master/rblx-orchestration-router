# Roblox multi-model pipeline

A planner model drafts `spec/SPEC.md`, `spec/CONTRACT.md`, and `spec/tasks.json`. `orchestrate.py` routes each task through `router.py` to free cloud worker pools, writes returned `.luau` files into `src/` or `studio/`, runs StyLua and Selene checks, executes Studio build scripts (`studio\\\\\\\\\\\\\\\_exec.py`) and playtests (`studio\\\\\\\\\\\\\\\_playtest.py`) via direct Roblox Studio MCP (`mcp\\\\\\\\\\\\\\\_client.py`), retries failures, and writes a report. Rojo syncs `src/` into Studio.

Budget rule: $0. Only local models and free API tiers are used.

## Files

|File|What it does|Status|
|-|-|-|
|`orchestrate.py`|Dependency scheduler, parallel runner, checks, retries, reports|Verified on Windows|
|`router.py`|Pool routing, per-entry token/rate limits, cooldowns, 24h error/spike tracking|Verified on Windows|
|`mcp\\\\\\\\\\\\\\\_client.py`|Stdlib stdio MCP client for `%LOCALAPPDATA%\\\\\\\\\\\\\\\\Roblox\\\\\\\\\\\\\\\\mcp.bat` with `ALLOWED\\\\\\\\\\\\\\\_TOOLS` + `allow\\\\\\\\\\\\\\\_write` guard|Verified on Windows|
|`studio\\\\\\\\\\\\\\\_exec.py`|Runs `studio/build/\\\\\\\\\\\\\\\*.luau` in Edit mode via `execute\\\\\\\\\\\\\\\_luau` (`--direct` default in config; `--via-llm` optional)|Verified on Windows|
|`studio\\\\\\\\\\\\\\\_playtest.py`|Toggles `PipelineTestMode`, starts Play mode, polls `get\\\\\\\\\\\\\\\_console\\\\\\\\\\\\\\\_output`, diffs new lines, stops Play|Verified on Windows|
|`studio\\\\\\\\\\\\\\\_run.py`|Natural-language Studio MCP helper via LM Studio (`/api/v1/chat`)|Verified (`HTTP 200`, `bonsai-27b`)|
|`pipeline.config.json`|Model entries, `coder-strong` / `coder-light` pools, limits, playtest/exec commands|Active|
|`spec/SPEC.md`, `CONTRACT.md`, `tasks.json`|Current project spec, interfaces, and task graph (Wave Survival)|Active|
|`spec/mcp\\\\\\\\\\\\\\\_profiles.json`|Tool allowlists (`reporter`, `playtest`, `build`) and `rojo\\\\\\\\\\\\\\\_managed\\\\\\\\\\\\\\\_paths`|Verified against `default.project.json`|
|`tests/`|`test\\\\\\\\\\\\\\\_router.py`, `test\\\\\\\\\\\\\\\_pipeline.py`, `test\\\\\\\\\\\\\\\_studio\\\\\\\\\\\\\\\_playtest.py`, `test\\\\\\\\\\\\\\\_studio\\\\\\\\\\\\\\\_exec.py`, `mock\\\\\\\\\\\\\\\_provider.py`|Unit tests|
|`.env`|API keys (`GEMINI\\\\\\\\\\\\\\\_API\\\\\\\\\\\\\\\_KEY`, `GROQ\\\\\\\\\\\\\\\_API\\\\\\\\\\\\\\\_KEY`, `NVIDIA\\\\\\\\\\\\\\\_API\\\\\\\\\\\\\\\_KEY`, `OPENROUTER\\\\\\\\\\\\\\\_API\\\\\\\\\\\\\\\_KEY`, `LM\\\\\\\\\\\\\\\_API\\\\\\\\\\\\\\\_TOKEN`), git-ignored|Local only|

## One-time setup (Windows)

1. Install Python 3.9+, git, and Rokit. With Rokit install Rojo, StyLua, and Selene. Install the Rojo plugin in Roblox Studio.
If Rokit is not on system PATH: `set PATH=%USERPROFILE%\\\\\\\\\\\\\\\\.rokit\\\\\\\\\\\\\\\\bin;%PATH%`
2. Run `selene generate-roblox-std` once in the pipeline folder (creates `roblox.yml`, git-ignored).
3. Copy `.env.example` to `.env` and add free keys (`GEMINI\\\\\\\\\\\\\\\_API\\\\\\\\\\\\\\\_KEY`, `GROQ\\\\\\\\\\\\\\\_API\\\\\\\\\\\\\\\_KEY`, `NVIDIA\\\\\\\\\\\\\\\_API\\\\\\\\\\\\\\\_KEY`, `OPENROUTER\\\\\\\\\\\\\\\_API\\\\\\\\\\\\\\\_KEY`, and `LM\\\\\\\\\\\\\\\_API\\\\\\\\\\\\\\\_TOKEN` if using `studio\\\\\\\\\\\\\\\_run.py`). Never commit `.env`.
4. Verify unit tests pass:

```bat
   python tests\\\\\\\\\\\\\\\\test\\\\\\\\\\\\\\\_router.py
   python tests\\\\\\\\\\\\\\\\test\\\\\\\\\\\\\\\_pipeline.py
   python tests\\\\\\\\\\\\\\\\test\\\\\\\\\\\\\\\_studio\\\\\\\\\\\\\\\_playtest.py
   python tests\\\\\\\\\\\\\\\\test\\\\\\\\\\\\\\\_studio\\\\\\\\\\\\\\\_exec.py


## Config

`models` entries are endpoints (OpenAI-compatible `base\\\\\\\_url`, `model`, `api\\\\\\\_key\\\\\\\_env`, optional `limits`
and `max\\\\\\\_in\\\\\\\_flight`). `pools` are named ordered lists of entries. A task's `model` (or `pool`) names
either one entry (pinned, no fallback) or a pool (routed with fallback). Details, failure handling and
cooldown times are in `ROUTER\\\\\\\_DESIGN.md`. Limits (`rpm`, `rpd`, `tpm`, `tpd`) must be copied by hand
from each provider's own limits page; without them only the provider's 429 answers protect you.
The local entry defaults to one request at a time, cloud entries to four.

## Each round

1. Work with the planner on SPEC.md / CONTRACT.md / tasks.json. Resolve every TODO.
2. `python orchestrate.py --list`, then `--dry-run` (shows waves, pool entries, which are usable, prompt sizes).
3. `python orchestrate.py`. Independent tasks run in parallel (3 at once by default; `--parallel N`, `1` = one at a time).
`--task ID` redoes one task, `--force` redoes all. `reports/state.json` skips tasks already ok.
4. `python orchestrate.py --router-status` shows usage, cooldowns and missing keys per model entry.
5. Open `reports/latest.md`. Rojo has already synced the files (run `rojo serve` and press Connect first).
6. Studio side: run `studio\\\\\\\_run.py` with the hand-off (below), or paste `reports/<run>/studio\\\\\\\_handoff.md`
into an LM Studio chat that has the Roblox integration on.
7. Playtest, fill in "Playtest notes" in the report, send the report to the planner.

Task fields: `id`, `title`, `description`, `outputs` (under `src/`, ending `.luau`, no two tasks may share one),
`model` or `pool`, `depends\\\\\\\_on`, `context\\\\\\\_files` (add a dependency if another task writes it), `studio\\\\\\\_steps`,
optional `max\\\\\\\_attempts`.

## Studio MCP with LM Studio

Verified here: the connection works and `search\\\\\\\_game\\\\\\\_tree` returned the Workspace at context 24k.

\\\* Studio: Assistant, `...`, Manage MCP Servers, turn on Enable Studio as MCP server. Open only the TEST place.
\\\* LM Studio: Integrations (called Program in some versions), Install, Edit mcp.json, add `Roblox\\\\\\\_Studio`
(`cmd.exe`, args `/c`, `%LOCALAPPDATA%\\\\\\\\Roblox\\\\\\\\mcp.bat`). The entry shows as `mcp/roblox-studio`.
Studio shows a connected client only after a chat message has used the integration.
\\\* Context 24576 (VRAM about 7.0 of 8.0 GB with the model loaded, so this is the ceiling). Close the browser
and Discord during runs; committed memory is close to the Windows limit.
\\\* The server lists about 27 tools plus extras not in Roblox's docs. Keep these 7 enabled in LM Studio:
`list\\\\\\\_roblox\\\\\\\_studios`, `get\\\\\\\_studio\\\\\\\_state`, `get\\\\\\\_console\\\\\\\_output`, `search\\\\\\\_game\\\\\\\_tree`, `inspect\\\\\\\_instance`,
`start\\\\\\\_stop\\\\\\\_play`, `script\\\\\\\_read`. Leave `multi\\\\\\\_edit`, the `generate\\\\\\\_\\\\\\\*` and asset tools, `subagent`,
`http\\\\\\\_get`, `screen\\\\\\\_capture` and the skill tools off. LM Studio has no saved toggle sets.
\\\* Every call needs a `studio\\\\\\\_id`; the model must call `list\\\\\\\_roblox\\\\\\\_studios` first.
\\\* Write hand-off steps as one exact call each ("Call get\\\\\\\_console\\\\\\\_output, report the lines verbatim, stop on error").

`studio\\\\\\\_run.py` (needs LM Studio 0.4.0+ and its setting that allows API calls to `mcp.json` servers; both unverified):

```

python studio\_run.py --list-profiles
python studio\_run.py --profile reporter --text "Call get\_studio\_state and report." --dry-run
python studio\_run.py --profile reporter --prompt-file reports\\<run>\\studio\_handoff.md

```

Profiles in `spec/mcp\\\\\\\_profiles.json`: `reporter` (the 7 tools), `playtest` (adds character and input
simulation), `build` (adds `execute\\\\\\\_luau`). The script refuses any tool outside its hard allowlist.
`build` also refuses to run without `--allow-write`, without `rojo\\\\\\\_managed\\\\\\\_paths` filled in from
`default.project.json`, or with uncommitted changes in `src/`. Output goes to `reports/latest\\\\\\\_studio.md`.

Rojo owns every script in `src/`. The MCP model never creates or edits scripts. Names scripts depend on
(folders, attributes, tags) go in `CONTRACT.md`.

## Restarting a session

`start-pipeline.bat` is untested (its `lms` commands and the Studio process name are unverified). By hand:
set the Rokit PATH, load the model in LM Studio at 24576 and start its server, run `rojo serve`, open the
TEST place, press Connect in the Rojo plugin.

## Limits to remember

\\\* Passing StyLua/Selene means "parses and lints", not "works". Logic and replication bugs show in playtests.
\\\* A 7B local model can pass wrong tool arguments or invent results. Compare its reports with Studio.
\\\* Free API tiers have rate limits and may keep or train on prompts; free endpoints can serve smaller or
quantized models. Check each provider's current terms. One account per provider.
\\\* Keys live only in `.env`. `reports/` is git-ignored but holds raw model output.
\\\* `execute\\\\\\\_luau` can change the open place. Use the test place, commit first, and keep version history in mind
(publishing from a test session pushes test changes).
\\\* Rojo cannot represent terrain, hand-built parts or some UI; those go in `studio\\\\\\\_steps`.
\\\* The router cannot see `studio\\\\\\\_run.py` or an LM Studio chat. Do not run both against the local model at once.
\\\* Stronger-model review of the report is the real quality gate.

## Not built yet

\\\* `orchestrate.py` calling `studio\\\\\\\_run.py` per task, and a review step in the loop.
\\\* Gemini/Groq/OpenRouter keys and real limits in the config; a Roblox-specific local model bake-off.
\\\* One-step startup with Studio open.



