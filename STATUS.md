# Pipeline status

As of 2026-11-24. Companion docs: `HOW_IT_WORKS.md`, `README.md`, `ROUTER_DESIGN.md`.

## Verified on Windows
- Template pipeline checks (`TEMPLATE_BUILD_TARGET` + Addenda Items 14–19): `spec/TEMPLATE_RULES.md` (2444 chars stripped, injected into `run_task`, `run_supervisor_pass`, `run_fix_review`), line 1 `--!strict` / line 2 `--[[ ... ]]` header check (`init.luau` requires `KIND: core`), Config field pattern (`Shared.NAME = ...`) and `VALUES USED` normalization/match check, numeric literal warnings, `check_contract_modules`, child-name slash check, `init.luau` `GetChildren` loader check, `--force-build` temp-script override, playtest console log scan (`Infinite yield`, `is not a valid member of`, error `Stack Begin`, `ContentId:` warnings, Option B cross-task `needs_review` via `_playtest_errors` in `state.json`), `"foundation gap"` early stop + 200-name Config hint, `docs/MAP.md` + `docs/CHANGE_GUIDE.md` (`--guides`), and `"Tasks without a test"` report line.
- Unit tests: `test_template_checks.py` passes alongside `test_router.py`, `test_pipeline.py`, `test_studio_playtest.py`, and `test_studio_exec.py` on Windows.
- Direct Studio MCP (`mcp_client.py` via `mcp.bat` stdio): `studio_exec.py --direct`, `studio_playtest.py --direct` (`--polls 80`), `allow_write` guard, `set_test_mode()` `(bool, text)` fix, `taskkill /T /F /PID`, suffix-prefix `new_lines()` deduplication.
- Test isolation: `src/server/tests/` scripts gate on `Workspace:GetAttribute("PipelineTestMode")` so manual Play runs only the game.
- `router.py`: per-entry `est_by_key`, `timeout=600`, `User-Agent`, 24h `error_events` (`SPIKE:`), `active_only` status (`--all` for full list), reasoning-truncation detection, `latency_s`, `on_failure`, optional `"reset": "pacific_midnight"` (stdlib US Pacific DST fallback) on all 8 Google AI Studio entries.
- `orchestrate.py`: Supervisor escalation pass, `--review`, `--fix-review`, `ModelStats` (`reports/model_stats.json` / `--model-stats`), 15s silence heartbeat, compact error/`studio` summary logs, live `SKIPPED` + `Summary:` lines, lean Roblox + geometry-check `SYSTEM_RULES`.
- Unit tests: `test_router.py`, `test_pipeline.py`, `test_studio_playtest.py` (with `--direct` fake MCP), and `test_studio_exec.py` (with `--direct` fake MCP) all pass on Windows.
- Real Studio failure path: temporary `fail-smoke` task verified `PIPELINE_FAIL` -> Supervisor escalation -> `needs_review`.
- Providers verified:
  - Google AI Studio (`GEMINI_API_KEY`): `g4-hydrogen`, `g38-flash`, `g36-flash`, `g3-flash`, `g35-lite`, `g31-lite`, `gemma31`, `gemma26` (`g25-flash`, `g25-lite` removed).
  - OpenRouter (`OPENROUTER_API_KEY`): `nvidia/nemotron-3-ultra-550b-a55b:free`.
  - Groq (`GROQ_API_KEY`): `openai/gpt-oss-120b`, `qwen/qwen3.8-27b`, `openai/gpt-oss-20b` (`8K TPM`, `max_in_flight: 1`).
  - NVIDIA NIM (`NVIDIA_API_KEY`): `nv-nemotron-ultra`, `nv-minimax-m31`, `nv-mistral-large4`, `nv-nemotron-super`, `nv-gemma4-31b`, `nv-laguna-xs`, `nv-nemotron-lightning` (`nv-glm53` removed; `nv-minimax-m31` and `nv-mistral-large4` hit HTTP errors in live run).
- Wave Survival: all 6 tasks (`wave-config`, `world-build`, `wave-core`, `weapon-combat`, `wave-hud`, `full-run`) pass checks and Studio playtests. `coder-strong` reordered Gemini-first (`escalate_on_check_fail: false`) after NIM quality/config issues in manual Play.

## Not verified
- `studio_run.py` against LM Studio 0.4.0+ (`--direct` bypassed LM Studio for `studio_exec` and `studio_playtest`).
- `get_studio_state`, `get_console_output`, `inspect_instance` through a local model in LM Studio.
- `luau-analyze` (optional; requires `globalTypes.d.luau`).
- Linux/macOS Studio runs (`mcp_client.py` uses Windows `%LOCALAPPDATA%\Roblox\mcp.bat`).

## Done (chronological)
- 2026-10-29: skeleton delivered (Rojo project, configs, `orchestrate.py`, templates, README, `.env.example`); mock-tested only.
- 2026-10-30: Rokit, Rojo, StyLua, Selene installed; `selene generate-roblox-std` ok; Rojo plugin installed; first real `orchestrate.py` run with local model; Rojo sync and playtest worked.
- 2026-10-31: git init (project-local identity); Studio MCP enabled; context raised to 24k; `studio_run.py` and `spec/mcp_profiles.json` drafted.
- 2026-11-01/03: `router.py` and updated `orchestrate.py` (pools, fallback, limits, cooldowns, parallel scheduling, `--router-status`), `ROUTER_DESIGN.md`, 30 mock tests.
- 2026-11-12/13: documentation pass; fixed second-level report-folder collision (`-2` suffix) with regression test (31 mock tests).
- 2026-11-15/18: cloud providers wired (Gemini, OpenRouter, Groq, NVIDIA NIM); direct Studio MCP (`mcp_client.py`) + `PipelineTestMode` test gating; Wave Survival 6 tasks passing.
- 2026-11-19: API Supervisor, `--review`, `--fix-review`, `ModelStats`, `probe_nim.py`, `mcp_client.set_test_mode()` 2-tuple fix.
- 2026-11-20: cmd QoL (15s heartbeat, compact error/`studio` summary, `SKIPPED`/`Summary:`), slim `CONTRACT.md` + `Config`-driven Wave Survival run.
- 2026-11-21: Gemini-first `coder-strong` (`escalate_on_check_fail: false`), `--direct` fake MCP tests, `SYSTEM_RULES` geometry-check rule, `pacific_midnight` reset, `fail-smoke` Studio test, repo cleanup.
- 2026-11-28: `world-build-v2` could not pass and no edit of its own files could fix it: Whirl's blade (8 studs at z 0) plus its counterweight (4 studs at z -6) measures 12 against `WEAPON_MAX_LENGTH = 8`, and `WorldBuild.luau` copies catalog data verbatim. Fixed the pipeline instead of the builder. A failure now names the task that owns the file or entry it mentions (`attribute_failure`), and the run re-runs that owner once before retrying the failed task (`requeue_owner`, no chains, no loops, `dependents not re-verified` in the report). `Config.NAME or <literal>` is a check failure naming the field, while `or {}` and `or otherValue` stay legal; the whole tree had exactly one hit, `src/shared/EnemyFactory.luau:128`. A task that writes catalog entries must declare a test it owns (`require_data_tests`, on here, warning in a template), so bad data fails its own task; the five catalog tasks now declare `enemies-valid`, `weapons-valid`, `waves-valid`, `modes-valid` and `arenas-valid`. An opt-in `## Limits` row in the contract measures `look.parts` in Python, exactly for parts on 90-degree rotations and reported otherwise.
- 2026-11-29: hit boxes are a uniform ratio now, not the part's own size: `Config.HITBOX_INFLATE` scales every hit part about its own centre inside `SwingPose.hitBoxes`, so `reach`, the sweep's per-tick re-test and the slam ray follow, while `WEAPON_MAX_LENGTH` keeps measuring the model you see. Dropped the plan to compare `WorldBuild.luau`'s copied weapon tables against the catalog: that copy is the first thing a hand-editor touches, and a check that flags or reverts their edit is the wrong guard. The contract no longer claims `world-weapon-models-valid` catches that drift, because it cannot and should not.
- 2026-11-29: failures carry the stage that produced them. `Failure` is a `str` subclass with a `.kind`, set where the failure is made rather than by matching words: `parse_response` -> `format`, the checkers and template checks -> `check`, `studio_exec` -> `build`, the playtest scan -> `playtest`, router and transport -> `infra`. Reports, logs and `state.json` are unchanged, because it is still a string. The supervisor is skipped when the last attempt did write files and every remaining failure is `format`: a worker that returned a usable subset does not need a second model, and the supervisor cannot supply a missing block any better than a re-ask. `check`, `build` and `playtest` still escalate, a reply that returns no files still escalates, and `--escalate-all` restores the old unconditional call. Every result records `failure_kinds` and, when it was skipped, `supervisor_skipped`, so a later run can show whether a skipped class ever needed the supervisor.
- 2026-11-29: a reply may now be a subset, so a correct fix is not thrown away over its packaging. When a task declares `playtest.tests`, a block it leaves out counts as long as the file is already on disk: `run_checks` and the template checks then run over the task's whole output set rather than only the reply, so the untouched siblings keep their header, Config-name, `or`-literal and `## Limits` coverage, and the playtest - which a format complaint used to skip entirely - decides. A reply with no file blocks, or one that omits a file nobody has written, is still a format failure, and a task with no declared tests keeps the all-blocks rule. `weapon-combat` attempt 3 was exactly this case: the fix was written and checked, and only the missing blocks held it at `needs_review`.
- 2026-11-29: a run now says what went wrong, not just that something did. Every failing attempt records its class in `failure_kinds_seen`, so a task that recovered on its third try still shows `format`, `check` or `playtest` instead of only an attempt count. `report.md` prints `Failure kinds this run: <kind> (n task(s))` above the task list, and each task that hit one gets a `- failure kinds:` line; a task that passed first try prints nothing. The unresolved `failure_kinds` field is unchanged, so nothing that read it before behaves differently.

## Decisions made
- Strict $0; one account per provider; no multi-account quota tricks; keys only in `.env` (git-ignored).
- Own router (`router.py`) with `orchestrate.py` entry point; independent tasks run in parallel (`max_parallel: 3`).
- Rojo owns scripts in `src/`; MCP never creates or edits scripts; `PipelineTestMode` gates all `src/server/tests/` scripts.
- Direct MCP (`--direct`) replaces LM Studio for `studio_exec` and `studio_playtest`; `studio_run.py` / local model optional.
- `coder-strong` ranks Gemini strong models first with `escalate_on_check_fail: false`; `coder-light` keeps `escalate_on_check_fail: true`.
- `CONTRACT.md` holds cross-file boundaries only; tunable values/templates live in `Config.luau`.
- A Config name is a reference to Config, never a literal fallback: the generic template default is `Config.NAME or 40`, and this project forbids it (rule 13). That divergence is deliberate, and `EnemyFactory.luau:128` is the one place still relying on the template form.
- `spec/contract/base.md` carries one `## Limits` row, `| Weapons | extent:z | Config.WEAPON_MAX_LENGTH |`, so every catalog weapon is measured in Python before a playtest spends Studio time; `catalog-weapons` was re-run and Whirl now spans 6.9 studs (rule 15).
- Hit-box generosity is one uniform ratio (`Config.HITBOX_INFLATE`, 0.15 by default): simpler than per-part padding and it keeps each box a scaled copy of a part you can see. `Config.WEAPON_MAX_LENGTH` limits the visible model only. `WorldBuild.luau`'s copied weapon tables are hand-editable and are deliberately never compared to the catalog.

- Shooter fired but did no damage: `Argument 1 missing or nil` at `Shoot:103` was `TakeDamage(nil)`, because `Catalog/Enemies/Shooter.luau` named the field `projectileDamage` while `Shoot` reads `params.damage`. `base.md` now names params by one rule (unprefixed when the concept exists once, prefixed only for lunge/projectile sets), `Shoot` reads `params.lifetime`, and `WaveService` validates an entry before spawning it.
- New blocking check `check_variant_params`: each catalog entry's `params` table is cross-checked against the variant module that reads it, so a key `validate` requires and the entry lacks fails its task and a declared key nobody reads warns. On today's tree it reports exactly the Shooter bug and nothing else.
- `docs/MAP.md` gained a `## Folders` table (owner task, modules and require names per directory); it makes visible that `src/shared`'s root holds five modules from three tasks, which is what regrouping into `Weapon/` and `Enemy/` is meant to end.

- `src/shared` regrouping (no renames, no merged modules): `SwingPose`, `WeaponRig` and `WeaponModel` move to `src/shared/Weapon/`, `EnemyFactory` to `src/shared/Enemy/`, `WorldFx` to `src/shared/fx/`; `Catalog/`, `Config/`, `EnemyVariants/` and `WeaponVariants/` stay as they are, and `Weapon/` deliberately keeps two owner tasks (`swing-core`, `weapon-model`). Only the require chain and five paths changed. After the next full rerun the five old files at the `shared/` root are stale and should be deleted by hand; the pipeline never prunes an old output.

- A forced run used to leave tasks unrun: `run_all` added the *owner* of another task's playtest-log error (a stale `WaitForChild` in `WeaponVariants/Sweep`, say) to the skip set, and `run_phases` re-entered it with a filtered remainder, so the dependents of a failing task were skipped even though `--force` had selected them. Now `--force` never skips a selected task, and only an owner that is *not* selected in this run joins the skip set; the `needs_review` mark and the evidence in `_playtest_errors` are unchanged.

- End-of-run replay: a task whose last round failed only its playtest is replayed once after the queue drains, on the finished tree, with no model call (`reverify_failed_playtests`); a pass flips it to `ok`, a fail keeps fresh evidence. A cross-task mark in `_playtest_errors` is cleared only when the log that reported it has been replayed clean and the owner has no failure of its own (`_playtest_error_sources` records who reported it). Run 20261129-221302's four stale verdicts were played before `EnemyFactory` existed; `template-test`'s 22:55 log already passed those markers.

## Known weak spots
- NVIDIA NIM free accounts may have credit limits (`HTTP 402`), occasional timeouts/HTTP errors, and lagged Gemini on spatial/config tasks.
- Automated tests verify logic, not visual feel (Sword `Grip` alignment, enemy rig look, and sparse `Config.luau` still show in manual Play).
- Provider limits and free models change; limits in `pipeline.config.json` are hand-copied.
- `mcp_client.py` is Windows-only (`mcp.bat`).

## Next (in agreed order)
1. Review `reports/model_stats.json` (`python orchestrate.py --model-stats`) after 8.2 / next runs and confirm `coder-strong` / `coder-light` order (`8.1`).
2. Plan and build the extensible catalog/behavior architecture (external planner writes `/spec`): `EnemyCatalog`, `WeaponCatalog`, `ItemCatalog` + modular behavior handlers under unified `WaveService` / `CombatService`.
3. Optional later: add `check_contract_modules()` validation to `orchestrate.py`, remove unused `studio_run.py`/Bonsai, and general `profiles` refactor for non-Roblox projects.

## Resume prompt for a fresh chat
See attached `pipeline.zip`.