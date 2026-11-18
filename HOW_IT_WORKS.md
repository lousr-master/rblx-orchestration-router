# How the pipeline works

Reference for the whole system as built through 2026-11-03 (written 2026-11-12). Companion docs:
`README.md` (setup and rounds), `ROUTER_DESIGN.md` (router spec), `STATUS.md` (what is done, verified,
open). Anything marked UNVERIFIED has not been run on the user's machine.

## 1. Goal and constraints
- Build Roblox games with a pipeline: a strong planner model plans, cheaper or free models write scripts,
  a small local model does Studio-side work through the Studio MCP, and a strong model reviews the result.
- Strict $0 budget. Anything that asks for payment is not used.
- Hardware: Windows, RTX 3070 (8 GB VRAM), 16 GB RAM. Local model limited to about 7B-8B at 4-bit.
- Project folder on the user's PC: `C:\Users\carol\Downloads\pipeline` (inside Downloads, easy to clean out by accident).
- Long-term wishes: more workers delegated in parallel, a customizable router (not freellmapi), a Roblox-specific
  local model only if Qwen2.5-Coder falls short, one-step startup with Studio open, possibly an app later.

## 2. Roles
| Who | Does | Does not |
|---|---|---|
| Planner (Claude in chat, Gemini later) | Writes SPEC.md, CONTRACT.md, tasks.json with the user; reviews reports; debugs | Run the pipeline |
| Worker models (cloud pools, local Qwen) | Write whole `.luau` files for one task each | Integrate, invent cross-file APIs |
| Rojo | Owns every script in `src/`, one-way disk to Studio | Anything non-script |
| Studio MCP via local model | Parts, properties, UI, attributes/tags, playtests, console reports | Create or edit scripts |
| User | Opens the TEST place, presses Connect, playtests, pastes reports to the reviewer | |

## 3. End-to-end flow of one round
1. Planner and user write `spec/SPEC.md`, `spec/CONTRACT.md` (every cross-file interface, exact names) and `spec/tasks.json`.
2. `python orchestrate.py --dry-run` shows waves, targets, usable entries, prompt sizes.
3. `python orchestrate.py` runs the tasks (see 4). Files land in `src/`, are checked, retried on failure.
4. `rojo serve` is running and Connect was pressed in the Rojo plugin, so Studio already has the new scripts.
5. Studio side: `studio_run.py` (or a pasted hand-off in an LM Studio chat) runs the `studio_steps` through the MCP.
6. User playtests, fills "Playtest notes" in `reports/latest.md`, sends it to the planner. Repeat.

## 4. orchestrate.py
- Reads `pipeline.config.json` and `spec/tasks.json`; loads `.env` for keys.
- Task fields: `id`, `title`, `description`, `outputs` (under `src/`, end in `.luau`), `model` or `pool`
  (an entry name = pinned, a pool name = routed), `depends_on`, `context_files`, `studio_steps`, `max_attempts`.
- Validation at start: duplicate ids, unknown dependencies, dependency cycles, unknown model/pool names, two tasks
  writing the same output file (stop), a task reading another task's output without depending on it (warning),
  CONTRACT.md still containing TODO (warning).
- Prompt: system = fixed engineering rules + SPEC + CONTRACT; user = task text, REQUIRED OUTPUTS, and current contents
  of `context_files`, dependencies' outputs and the task's own outputs.
- Rules in the system prompt: Luau only, `--!strict`, tabs, real non-deprecated APIs (`task.wait` etc.), client/server
  split (`src/server/*.server.luau`, `src/client/*.client.luau`, `src/shared/*.luau`), never trust the client,
  follow the CONTRACT, report gaps in the SUMMARY instead of guessing.
- Reply protocol: `=== FILE: path ===` ... `=== END FILE ===` blocks (one per required file) and a `=== SUMMARY ===` block.
  Only declared output paths are accepted; code fences and think tags are stripped; missing blocks count as errors.
- Checks per attempt: StyLua (parse failure = syntax error, also formats), Selene (needs `roblox.yml` from
  `selene generate-roblox-std`), optional luau-analyze (needs `globalTypes.d.luau`). With no checkers installed the report
  says nothing was verified.
- Retry: failures are sent back to the same conversation (assistant reply plus error text) up to `max_attempts`
  (task, then pool/entry, then config, default 3). With `escalate_on_check_fail` on a pool, the retry goes to the next entry.
- Scheduler: tasks whose dependencies are done run concurrently up to `--parallel N` (config `router.max_parallel`, default 3).
  A failed task skips everything that depends on it, transitively. `reports/state.json` records ok/failed per task; ok tasks
  are skipped on later runs unless `--task ID` or `--force`.
- Outputs: `reports/<timestamp>/report.md` (a `-2`, `-3` suffix is added if two runs start in the same second; also `reports/latest.md`) with target, which entry served each attempt, files, summary,
  notes (including router fallbacks), unresolved errors, a usage table, and a blank Playtest notes section;
  `reports/<timestamp>/raw/` raw replies; `reports/<timestamp>/studio_handoff.md` built from `studio_steps` of tasks that passed.
- Other commands: `--list`, `--task ID` (repeatable), `--force`, `--parallel N`, `--router-status`.
- Passing checks means "parses and lints", not "works". Playtests and review are the real gate.

## 5. router.py
Entry = one item under `models` (endpoint, model id, one key, optional limits). Pool = ordered list of entries under `pools`.
Target = the name a task uses.
- An entry is usable when: its model name is real (not `EDIT-ME`), its key environment variable is set, it is not cooling down,
  it has a free in-flight slot (default 1 for localhost endpoints, 4 otherwise, `max_in_flight` overrides), and it is under every
  known limit (`rpm`, `rpd`, `tpm`, `tpd`) counting the request's estimated tokens (prompt chars/4 plus `max_tokens` or 1500).
- Selection: `priority` (first usable) or `spread` (usable entry with most headroom). The request is counted when sent, so
  parallel tasks cannot overshoot limits. Token counts are replaced by the provider's reported usage when present.
- If nothing is usable: wait for a busy entry with no time limit; otherwise wait for the soonest cooldown or window to clear
  if total waiting stays within `router.max_wait_s` (default 120 s); otherwise fail with a per-entry explanation.
- Failures:
  | Failure | Cooldown |
  |---|---|
  | 429 | `Retry-After` if sent, else 90 s, 5 min, 30 min, 2 h, 24 h on repeats |
  | 5xx, timeout, connection error, invalid/empty reply | 20 s, 1 min, 5 min, 30 min, 2 h on repeats |
  | 401, 402, 403, 404 | 24 h (config problem) |
  | other 4xx (400, 413, ...) | none; entry skipped for that request only |
  A success resets the repeat counter; so does an hour without failures. Connection errors do not count as a request.
- State: `reports/router_state.json` keeps 24 h of request/token events, cooldowns and last errors, so daily limits survive restarts.
- Thread safe (one lock, HTTP outside the lock). `format_status()` produces the usage table used by `--router-status` and the report.
- Not included: several keys per entry, learning limits from headers, streaming, catalog updates.
- Behaviour changes vs the first version: HTTP retries go through cooldown and fallback instead of fixed 8/16/32 s sleeps;
  independent tasks run in parallel; skipped-because-of-failed-dependency now propagates.

## 6. Config reference (`pipeline.config.json`)
```json
{
  "default_model": "local",
  "max_attempts": 3,
  "router": { "max_parallel": 3, "max_wait_s": 120 },
  "models": {
    "local": { "base_url": "http://localhost:1234/v1", "model": "qwen2.5-coder-7b-instruct", "api_key_env": "", "temperature": 0.2 },
    "gemini": { "base_url": "https://generativelanguage.googleapis.com/v1beta/openai", "model": "EDIT-ME",
                "api_key_env": "GEMINI_API_KEY", "limits": { "rpm": null, "rpd": null }, "max_in_flight": 4 }
  },
  "pools": {
    "coder-strong": { "entries": ["gemini", "groq", "openrouter"], "strategy": "priority", "escalate_on_check_fail": false, "max_attempts": 3 },
    "worker-local": { "entries": ["local"] }
  }
}
```
Limits come from each provider's own limits page. Existing entries: local, gemini, groq, openrouter, deepseek (cloud ones still `EDIT-ME`).
OpenRouter ids must end in `:free`. DeepSeek is only free while trial credit lasts.

## 7. Studio side
### Rojo / MCP boundary
- Scripts live only in `src/` and reach Studio through Rojo. The MCP model never creates or edits scripts (`multi_edit` and
  `execute_luau` could, which is why they are off or guarded).
- Anything scripts rely on that the MCP creates (folders, attributes, tags, remotes folders) is listed in `CONTRACT.md` with exact names.
- `default.project.json` has not been shared yet, so the Rojo-managed container list for the `build` profile is still unfilled.
- Order per round: orchestrate writes files, Rojo syncs, the user confirms, the MCP model runs the hand-off, playtest, report.

### LM Studio and the MCP (verified: connection, search_game_tree at 24k)
- Studio: Assistant, menu, Manage MCP Servers, Enable Studio as MCP server. Only the TEST place open.
- LM Studio: Integrations tab (Program in older docs), Install, Edit mcp.json, entry `Roblox_Studio` with `cmd.exe /c %LOCALAPPDATA%\Roblox\mcp.bat`.
  The entry shows as `mcp/roblox-studio`. LM Studio starts the server on the first chat message that uses it, so Studio shows
  a client only after that.
- `search_game_tree` returns a large flat JSON list; the first call needed about 20k tokens against an 8192 context. Fixed by loading the
  model with context 24576 (VRAM about 7.0 of 8.0 GB, so this is the ceiling) and by filtering queries by path, class or keyword.
- Memory is tight: committed memory was 25.1 of 25.8 GB with Studio, LM Studio, a browser and Discord open. Close browser and Discord during
  runs; eject the model when the MCP is not needed.
- Tool toggles (no saved presets in LM Studio): keep these 7 on: `list_roblox_studios`, `get_studio_state`, `get_console_output`,
  `search_game_tree`, `inspect_instance`, `start_stop_play`, `script_read`. Leave off: `multi_edit`, `script_search`, `script_grep`,
  `execute_luau`, input tools (`user_mouse_input`, `user_keyboard_input`, `character_navigation`), asset and generation tools
  (`generate_*`, `wait_job_finished`, `insert_asset`, `search_asset`, `upload_image`, `store_image`, `segment_mesh`, `auto_setup_avatar`),
  `skill`, `list_skills`, `create_skill`, `edit_skill`, `subagent`, `http_get`, `screen_capture`. About 34 toggles were seen; the list may have
  continued above the screenshot. `generate_scene`, `auto_setup_avatar`, `segment_mesh`, `generate_texture`, `generate_avatar` and the skill
  tools are not in Roblox's docs; their cost or effects are unknown, so they stay off.
- Every MCP call needs a `studio_id`; the model must call `list_roblox_studios` first. In one test Qwen answered "list the tools" with the skill
  names (`rbx-debug`, `rbx-perf-profiling`, ...) instead of tool names, so the model can misread requests.
- Hand-off steps should be one exact call each, e.g. "Call get_console_output, report the lines verbatim, stop on error".

### studio_run.py and spec/mcp_profiles.json (UNVERIFIED against LM Studio)
- Sends a prompt to `POST <base>/api/v1/chat` (LM Studio 0.4.0+; the setting allowing API calls to `mcp.json` servers must be on) with
  `integrations: [{type: plugin, id: mcp/roblox-studio, allowed_tools: [...]}]`, `context_length`, and a system prompt (if the server rejects
  the `system_prompt` field it retries with the system text at the top of the input). Token from `LM_API_TOKEN` in `.env` if used.
- Profiles: `reporter` (the 7 tools), `playtest` (adds the three input tools), `build` (adds `execute_luau`). Draft system prompts live in the JSON.
- A hard allowlist inside the script refuses any tool outside those 11 regardless of the JSON.
- `build` also needs `--allow-write`, real `rojo_managed_paths`, and no uncommitted changes in `src/` (override with `--skip-git-check`).
- Output: `reports/studio-<timestamp>/` and `reports/latest_studio.md`, plus token stats if the server returns them.
- Commands: `--list-profiles`, `--profile NAME`, `--text` or `--prompt-file`, `--dry-run`, `--allow-write`, `--skip-git-check`, `--context-length`, `--model`, `--url`.
- The router does not see `studio_run.py` or LM Studio chats; do not run them against the local model at the same time as orchestrate tasks.

## 8. Safety model
- Git: `src/` history, `git diff` after each run, restore bad output. Git does not cover the `.rbxl`.
- Place file: published to Roblox, so Roblox version history covers published versions. Do not publish from a test session if the place is live.
- `execute_luau` can change the open place and run arbitrary Luau: test place only, commit first.
- Keys only in `.env` (git-ignored). `reports/` is git-ignored but holds raw model output.
- Free tiers may keep or train on prompts; one account per provider; no account multiplication to get more quota.

## 9. Research notes
- Local models: Qwen2.5-Coder-7B-Instruct is not a reasoning model, so there is no thinking to remove. Hallucinations are reduced by narrow tasks,
  exact API text in the prompt, low temperature, checkers and retries, not by a setting. Roblox-specific community fine-tunes found (none benchmarked):
  Roblox-Coder-v2 (Qwen 3.5 4B, about 2.8 GB Q4_K_M, 3,016 mostly synthetic examples), Roblox-Coder-Llama-7B-v1 (CodeLlama-7B QLoRA),
  Luau-Devstral-24B (best documented, too big for 8 GB), Luau-Qwen3-Coder-30B-A3B (too big). They probably are not tuned for tool calling, so a
  worker model and a reporter model would be separate roles. A bake-off mode (same tasks on several models, pass/fail through the checkers) was proposed, not built.
- freellmapi (studied, not used): a local proxy that adds your own keys for many free-tier providers behind one OpenAI-compatible endpoint, with
  an ordered model chain, per-key limit counters (rpm/rpd/tpm/tpd), cooldowns, failover and round-robin over keys. The "7.4 billion tokens/month" is
  a sum of published free-tier allowances, not measured throughput. Details here come from third-party write-ups, not its source, and the router in
  section 5 is an independent design inspired by the same ideas.
- Free providers (OpenRouter comparison, updated 2026-09-24; verify on each provider's page): OpenRouter `:free` (20 req/min, 50/day without ever buying
  credit), Google AI Studio, Groq (about 30 req/min, 1,000/day), Cerebras (about 1M tokens/day), Mistral Experiment tier (opt-in to training),
  GitHub Models, NVIDIA NIM, Cloudflare Workers AI. Not free long term: DeepSeek, Fireworks, Nebius, AI21, SambaNova, Baseten.

## 10. Tests
- `tests/mock_provider.py`: fake OpenAI-compatible server with scripted failures, delays and token usage.
- `tests/test_router.py` (22 tests): fallback, cooldown ladder, Retry-After, auth errors, 400 handling, empty replies, network errors,
  rpm/rpd/tpm limits, oversized requests, placeholders and missing keys, config errors, spread, start_after, state persistence, in-flight caps, no overshoot under threads.
- `tests/test_pipeline.py` (9 tests): full runs with dependencies and failure propagation, parallel vs sequential, fallback reporting, old-style
  config, escalation, same-entry retry, report-folder name collisions, dry-run and conflict detection, unknown targets.
- All 31 pass on Linux against the mock (last run 2026-11-13; the pipeline tests were repeated 30 times without a failure). Not run against real
  providers, LM Studio, Studio or Windows; StyLua/Selene were not installed in the test environment.
- A re-run on 2026-11-13 exposed one real bug: report folders were named to the second, so two runs started in the same second crashed with
  `FileExistsError`. Fixed in `orchestrate.py` and `studio_run.py` (numeric suffix) with a regression test.
