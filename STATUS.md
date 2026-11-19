# \# Pipeline status

# 

# As of 2026-11-19. Companion docs: `HOW\_IT\_WORKS.md`, `README.md`, `ROUTER\_DESIGN.md`, `WAVE\_RUN.md`.

# 

# \## Verified on Windows

# \- Direct Studio MCP (`mcp\_client.py` via `mcp.bat` stdio): `studio\_exec.py --direct` and `studio\_playtest.py --direct` (`--polls 80`), `allow\_write` guard, `set\_test\_mode()`, `taskkill /T /F /PID`, suffix-prefix `new\_lines()` deduplication.

# \- Test isolation: `src/server/tests/` scripts gate on `Workspace:GetAttribute("PipelineTestMode")`, enabled only during `studio\_playtest.py --direct` so manual Play runs only the game.

# \- `router.py`: per-entry `est\_by\_key` token estimation, `timeout=600`, `User-Agent` header, 24h `error\_events` (`SPIKE:` detection), `active\_only` `--router-status` (`--all` for full list).

# \- `orchestrate.py`: live attempt/phase logs; `SYSTEM\_RULES` kept lean (no global visual rules).

# \- Providers verified:

# &#x20; - Google AI Studio (`GEMINI\_API\_KEY`): `g4-hydrogen`, `g38-flash`, `g36-flash`, `g3-flash`, `g35-lite`, `g31-lite`, `gemma31`, `gemma26` (removed deprecated `g25-flash`, `g25-lite`).

# &#x20; - OpenRouter (`OPENROUTER\_API\_KEY`): `nvidia/nemotron-3-ultra-550b-a55b:free`.

# &#x20; - Groq (`GROQ\_API\_KEY`): `openai/gpt-oss-120b`, `qwen/qwen3.8-27b`, `openai/gpt-oss-20b` (`8K TPM`, `max\_in\_flight: 1`).

# &#x20; - NVIDIA NIM (`NVIDIA\_API\_KEY`): `mistralai/mistral-large-4-1t-a52b`, `nvidia/nemotron-3.5-lightning-30b-a3b` (removed 404 `nv-nemotron-ultra`, `nv-glm53`).

# \- Wave Survival: all 6 tasks (`wave-config`, `world-build`, `wave-core`, `weapon-combat`, `wave-hud`, `full-run`) passed checks and Studio playtests. Manual Play runs cleanly; sword/enemy animations need polish.

# 

# \## Next (in agreed order)

# 1\. Implement API Supervisor (auto-debug on `needs\_review` + `--review` holistic audit) in `orchestrate.py` and `pipeline.config.json`.

# 2\. Polish Wave Survival animations and visuals (`src/client/CombatFeedback.client.luau`, enemy/sword feedback).

# 3\. Optional later: replace Bonsai on `studio\_run.py`, general `profiles` refactor for non-Roblox projects.

# 

# \## Resume prompt for a fresh chat

# Continue the orchestration pipeline (repo connected). Rules: strict $0, plain dense answers, no coaching, ask clarifying questions plainly, give instructions in ASD-STE100, do not assume, keep pasting to a minimum. Read `STATUS.md` and `pipeline.config.json` first, then start on item 1 under Next.Done (chronological)

* 2026-10-29: skeleton delivered (Rojo project, configs, `orchestrate.py`, templates, README, `.env.example`); tested on a mock only.
* 2026-10-30: Rokit, Rojo, StyLua, Selene installed; `selene generate-roblox-std` ok; Rojo plugin installed; Qwen2.5-Coder-7B Q4\_K\_M in LM Studio;
first real run of `orchestrate.py` with the local model: both example tasks ok on attempt 1; Rojo sync and playtest worked in a new test place.
* 2026-10-30: project plan doc made: https://claude.ai/artifact/YGpbK4NMwwC3Gr7bo5nCYg (goal: pipeline only, strict $0, one editable file).
* 2026-10-31: git init, first commit (project-local identity); place backup skipped because the place is published to Roblox.
* 2026-10-31: Studio MCP enabled; LM Studio `mcp.json` entry added; server connected after the first chat message; context raised to 24k after
`search\_game\_tree` needed about 20k tokens; Workspace listing worked; 7 read-only tools kept enabled in LM Studio.
* 2026-10-31: `studio\_run.py` and `spec/mcp\_profiles.json` written (compile, JSON and dry-run checks only).
* 2026-11-01: studied freellmapi (mechanism only); researched free provider tiers and Roblox-specific coding models; decided to build an own router.
* 2026-11-02/03: `router.py` and the new `orchestrate.py` (pools, fallback, limits, cooldowns, state, parallel scheduling, `--parallel`, `--router-status`),
`ROUTER\_DESIGN.md`, 30 tests against a mock server (all pass), README rewritten.
* 2026-11-12: this documentation pass; all code and docs saved to the Project docs.
* 2026-11-13: re-running the tests exposed a bug (report folders named to the second collided when two runs started in the same second); fixed in
`orchestrate.py` and `studio\_run.py` with a numeric suffix plus a regression test. 31 tests pass; the pipeline tests were repeated 30 times without a failure.
The user's own copies of `orchestrate.py` and `studio\_run.py` need replacing with these fixed versions.

## Verified on the user's machine

Local model run via `orchestrate.py` (old version), Rojo sync, playtest output, Studio MCP connection, `search\_game\_tree` at context 24k, Workspace listing.

## Not verified

* New `orchestrate.py` and `router.py` on Windows and with real providers (only mock-tested on Linux).
* `studio\_run.py` (plugin id `mcp/roblox-studio`, `system\_prompt` field, response shape, LM Studio 0.4.0+ and the API setting for MCP servers, whether `allowed\_tools` shrinks context).
* `get\_studio\_state`, `get\_console\_output`, `inspect\_instance` through Qwen; whether Qwen picks tools correctly unprompted.
* `start-pipeline.bat` (its `lms` commands and the Studio process name).
* Any cloud model (no keys, model names still `EDIT-ME`).

## Decisions made

* Strict $0; one account per provider; no multi-account quota tricks.
* Own router instead of freellmapi; `router.py` is a separate module, `orchestrate.py` stays the entry point.
* Independent tasks run in parallel (limits and in-flight caps protect free quotas); pinned entries stay available for repeatable results.
* Rojo owns scripts; the MCP never edits scripts; MCP tool exposure limited per task (7-tool reporter set by default).
* Keys after the architecture; a Roblox-specific local model only if Qwen2.5-Coder falls short.
* Context stays at 24k on the 3070; close browser and Discord during runs; eject the model when the MCP is unused.
* Long-term: startup should work with just Studio open (details to come from the user).

## Open items, in the order agreed

1. Copy `router.py`, new `orchestrate.py`, `tests/` into the pipeline folder; run both test files; `--dry-run`, `--router-status`, then a `--force` run to confirm the two example tasks.
2. First real `studio\_run.py` call (`--dry-run`, then reporter profile with a one-call hand-off); finish the read-only MCP tests.
3. MCP wiring: tasks name a studio profile and `orchestrate.py` calls `studio\_run.py` itself.
4. Gemini key (then Groq, OpenRouter, others), real `limits` in the config, pools with real model names.
5. Share `default.project.json`; fill `rojo\_managed\_paths` for the `build` profile.
6. Review loop: structured report plus a one-paste hand-off to a strong model.
7. Real `SPEC.md`, `CONTRACT.md`, `tasks.json` for a small acceptance feature (game goal still undecided: marble game or new).
8. Optional: Roblox-model bake-off mode; profiles refactor for non-Roblox projects; research profile; startup automation; Claude API reviewer (billed, outside $0).

## Known weak spots

* 7B local model can misread requests or invent tool results; compare with Studio.
* Token estimate adds 1,500 output tokens by default; entries with a tiny `tpm` need `max\_tokens`.
* Provider limits and free models change; limits in the config are hand-copied.
* The Project copy of `pipeline.config.json` and `start-pipeline.bat` may differ from the user's local ones (local entry uses `qwen2.5-coder-7b-instruct`).

## Resume prompt for a fresh chat

Continue the orchestration pipeline (Project "orchestration and AI"). My name is lousr. Rules: strict $0, plain dense answers, no coaching, ask clarifying
questions with the question feature. Read `pipeline/STATUS.md` and `pipeline/HOW\_IT\_WORKS.md` in the Project docs first, then tell me where we are and
ask what I have run since 2026-11-03.

