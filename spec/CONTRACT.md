# \# CONTRACT

# 

# Minimal cross-file interfaces only. The `wave-config` task owns all tunable values, colors, timings, and template settings inside `src/shared/Config.luau`; downstream tasks read `Config` from context instead of duplicating constants here.

# 

# \## Folder layout (matches default.project.json)

# \- src/shared/\*.luau            -> ReplicatedStorage.Shared (ModuleScripts)

# \- src/server/\*.server.luau     -> ServerScriptService.Server (Scripts)

# \- src/server/tests/\*.server.luau -> ServerScriptService.Server.tests (Scripts, test scripts only)

# \- src/client/\*.client.luau     -> StarterPlayerScripts.Client (LocalScripts)

# \- studio/build/\*.luau          -> NOT synced. Build scripts, run once in Edit mode.

# 

# \## Modules

# | Module | Path | Public API |

# |---|---|---|

# | Config | src/shared/Config.luau | Single config table + `export type Config = typeof(Config)` |

# | WaveMath | src/shared/WaveMath.luau | `enemyCount(wave: number): number`; `enemyHealth(wave: number): number`; `enemySpeed(wave: number): number` |

# 

# \## Cross-file instance \& attribute contract

# \- `Workspace`: attributes `Wave` (number), `EnemiesLeft` (number), `State` (`"Waiting" | "InWave" | "Intermission" | "Won" | "Lost"`), written ONLY by `WaveService`.

# \- `Workspace.Arena`: Model containing `"Floor"`, `"EnemySpawns"` Folder with 6 parts tagged `"EnemySpawn"`, and a `"PlayerSpawn"` `SpawnLocation`.

# \- `Workspace.Enemies`: Folder holding active enemy Models tagged `"Enemy"`.

# \- `ServerStorage.Weapons.Sword`: Tool template cloned to players on spawn.

# \- `ServerStorage.Enemies.Enemy` (optional): if present, `WaveService` clones this custom Model instead of building the placeholder enemy.

# \- `StarterGui.WaveHud`: ScreenGui (`ResetOnSpawn = false`) containing `WaveLabel`, `EnemiesLabel`, `StatusLabel` TextLabels with non-zero sizes.

# \- `player.leaderstats.Kills`: IntValue incremented by `CombatService`.

# 

# \## Playtest markers (written by test scripts, read by pipeline)

# \- Every test script starts with: `if not Workspace:GetAttribute("PipelineTestMode") then return end`

# \- Exact print lines: `PIPELINE\\\_PASS: <name>`, `PIPELINE\\\_FAIL: <name>: <reason>`, one `PIPELINE\\\_DONE` per script after setting `Workspace:SetAttribute("TestDone\\\_<ScriptName>", true)`.

# \- WaveService loads the first player's character first, then if `ServerScriptService:FindFirstChild("tests", true)` has `"CombatTest"` AND `Workspace:GetAttribute("PipelineTestMode") == true`, waits up to 15s for `TestDone\\\_CombatTest` before starting the first wave.

# \- Only `FullRunTest` may kill players or WaveService enemies. `FullRunTest` waits up to 60s for `TestDone\\\_WorldTest`, `TestDone\\\_CoreTest`, `TestDone\\\_CombatTest`.

# \- Test names:

# &#x20; - `WorldTest`: `world-has-arena`, `world-has-spawns`, `world-has-sword`, `world-has-hud`

# &#x20; - `CoreTest`: `wave-starts`, `enemy-count-matches`, `kill-updates-count`, `enemy-chases-player`

# &#x20; - `CombatTest`: `sword-given-on-spawn`, `sword-damages-enemy-in-range`, `sword-ignores-enemy-out-of-range`, `kill-adds-score`

# &#x20; - `FullRunTest`: `game-reaches-won`, `game-restarts`, `game-reaches-lost`

# 

# \# Naming and style

# \- PascalCase modules/services, camelCase locals/functions, UPPER\_SNAKE constants.

# \- No globals. No `wait()`/`spawn()`/`delay()`. Services via `game:GetService`.

