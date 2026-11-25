# CONTRACT
Names and interfaces only. A name that is not listed here is chosen once by the foundation task that needs it, and stays fixed.

## Folders (Rojo, default.project.json)
- src/shared -> ReplicatedStorage.Shared (modules). A folder with init.luau becomes one module; the other files in it are its children.
- src/server/*.server.luau -> Scripts. src/server/tests/*.server.luau -> test scripts. src/client/*.client.luau -> LocalScripts.
- studio/build/*.luau -> not synced. Build scripts, run in Studio Edit mode.

## How to require (exact; Rojo makes a folder that has init.luau into one module with that folder's name)
```
local Shared = game:GetService("ReplicatedStorage"):WaitForChild("Shared")
local Config = require(Shared:WaitForChild("Config"))
local EnemyCatalog = require(Shared:WaitForChild("Catalog"):WaitForChild("Enemies"))
local WeaponCatalog = require(Shared:WaitForChild("Catalog"):WaitForChild("Weapons"))
local WaveCatalog = require(Shared:WaitForChild("Catalog"):WaitForChild("Waves"))
local Variants = require(Shared:WaitForChild("Variants"))
local EnemyFactory = require(Shared:WaitForChild("EnemyFactory"))
```
Use these forms. Never write a path with slashes in WaitForChild. Never require an entry or a Config file directly; use the loader or the index.

## Modules
| Module | Path | Role |
|---|---|---|
| Config | src/shared/Config/init.luau | Index. Merges the Config files. Read as Config.NAME. |
| ConfigShared | src/shared/Config/Shared.luau | Shared names and state strings |
| ConfigWave | src/shared/Config/Wave.luau | Wave timing values |
| ConfigCombat | src/shared/Config/Combat.luau | Combat values, STARTING_WEAPONS (a list of weapon entry ids) |
| EnemyCatalog | src/shared/Catalog/Enemies/init.luau | Loader and validator |
| Chaser | src/shared/Catalog/Enemies/Chaser.luau | Enemy entry |
| Shooter | src/shared/Catalog/Enemies/Shooter.luau | Enemy entry |
| WeaponCatalog | src/shared/Catalog/Weapons/init.luau | Loader and validator |
| Sword | src/shared/Catalog/Weapons/Sword.luau | Weapon entry |
| Whirl | src/shared/Catalog/Weapons/Whirl.luau | Weapon entry |
| WaveCatalog | src/shared/Catalog/Waves/init.luau | Loader and validator |
| Wave1 | src/shared/Catalog/Waves/Wave1.luau | Wave entry |
| Wave2 | src/shared/Catalog/Waves/Wave2.luau | Wave entry |
| Wave3 | src/shared/Catalog/Waves/Wave3.luau | Wave entry |
| Variants | src/shared/Variants/init.luau | Registry. Variants.get(id) finds a variant by file name. |
| FrontArc | src/shared/Variants/FrontArc.luau | Weapon hit style |
| Spin | src/shared/Variants/Spin.luau | Weapon hit style |
| Chase | src/shared/Variants/Chase.luau | Enemy behavior (used by Chaser) |
| Shoot | src/shared/Variants/Shoot.luau | Enemy behavior (used by Shooter) |
| EnemyFactory | src/shared/EnemyFactory.luau | EnemyFactory.create(entry, wave): Model |
| CombatFeedback | src/client/CombatFeedback.client.luau | LocalScript. Shows the hit flash and the hitmarker. |

## Catalog interface (all three loaders)
get(id) returns the entry or nil. all() returns a list in a fixed order (waves: by wave order). WaveCatalog also has count(). A bad entry prints one message with file and field and is skipped; the others still load.

## Entry fields (names)
- Enemy entry: id, variant (a Variants id), health, speed, style (size, colors), params (numbers used by its variant: reach, damage, cooldown; for Shoot also range, projectile speed, projectile damage, lifetime).
- Weapon entry: id, toolName (a Tool in ServerStorage.Weapons), variant (a Variants id), damage, range, cooldown.
- Wave entry: id, order, groups (list of enemy id and count), healthMultiplier, speedMultiplier.

## Variant interfaces
- Weapon variant: findTargets(character: Model, entry, enemies: {Model}): {Model}. Pure geometry. It returns the living enemies the hit reaches. It changes nothing.
- Enemy variant: step(enemy: Model, entry, players: {Player}, dt: number). WaveService calls it for every living enemy every 0.2 s, from one loop.

## Names shared by several scripts (all defined in Config; exact strings)
Arena (Model in Workspace), PlayerSpawn (SpawnLocation in Arena), EnemySpawns (Folder in Arena, six parts tagged EnemySpawn), Enemies (Folder in Workspace), tag Enemy on every enemy Model, Weapons (Folder in ServerStorage), EnemyModels (Folder in ServerStorage, optional own models named by enemy id), WaveHud (ScreenGui in StarterGui with WaveLabel, EnemiesLabel, StatusLabel), leaderstats.Kills.
Workspace attributes, written only by WaveService: Wave (number, 0 before the first wave), EnemiesLeft (number), State (Waiting, InWave, Intermission, Won, Lost). Each enemy Model has the attribute EnemyId (its entry id).
## Config names (exact; the task config defines every one of these, other tasks only read them as Config.NAME)
- Shared file: ARENA_NAME, PLAYER_SPAWN_NAME, ENEMY_SPAWNS_NAME, ENEMIES_FOLDER_NAME, WEAPONS_FOLDER_NAME, ENEMY_MODELS_FOLDER_NAME, TAG_ENEMY_SPAWN, TAG_ENEMY, ATTR_ENEMY_ID, ATTR_WAVE, ATTR_ENEMIES_LEFT, ATTR_STATE, STATE_WAITING, STATE_IN_WAVE, STATE_INTERMISSION, STATE_WON, STATE_LOST, WAVE_HUD_NAME, WAVE_LABEL_NAME, ENEMIES_LABEL_NAME, STATUS_LABEL_NAME, STAT_KILLS
- Wave file: FIRST_WAVE_DELAY, INTERMISSION_SECONDS, RESTART_SECONDS, TEXT_WAITING, TEXT_IN_WAVE, TEXT_INTERMISSION, TEXT_WON, TEXT_LOST, WAVE_LABEL_FORMAT, ENEMIES_LABEL_FORMAT
- Combat file: STARTING_WEAPONS, HIT_FLASH_COLOR, KILL_FLASH_COLOR, HIT_FLASH_SECONDS, KILL_FLASH_SECONDS, HITMARKER_SIZE, HITMARKER_SECONDS, HITMARKER_COLOR
The task config may add more names. No other task may use a Config name that is not in this list or defined by the task config. If a task needs a new shared name, the name is added to this list first.

## Build script
studio/build/WorldBuild.luau builds what is listed under "Physical parts" in SPEC.md, one Tool per weapon entry (Tool named by toolName, with a Handle part). It does not require modules; it uses literal names. It builds only what is missing. The first line after the header is `local FORCE_REBUILD = false`; the pipeline replaces it with true for a forced rebuild. It never creates scripts. Last line: print('BUILD_OK').

## Playtest markers
Exact lines: `PIPELINE_PASS: <name>`, `PIPELINE_FAIL: <name>: <reason>`, `PIPELINE_DONE` (once per test script, after its tests). Each test script starts with the PipelineTestMode check, runs each test in pcall, uses time limits on every wait, and sets the Workspace attribute TestDone_<ScriptName> to true before PIPELINE_DONE.
Quiet-state rules:
- Only FullRunTest may kill players or end the game, or remove enemies that WaveService created.
- WaveService in test mode waits at most 20 s for TestDone_CombatTest and TestDone_VariantEnemyTest (those that exist) before the first wave delay.
- VariantEnemyTest waits at most 30 s for TestDone_CombatTest.
- FullRunTest waits at most 60 s for TestDone of every other test script that exists.
- Tests that create dummies destroy them before they finish.

## Tests per script
- WorldTest: world-has-arena, world-has-spawns, world-has-weapon-tools, world-has-hud
- TemplateTest: enemies-valid, weapons-valid, waves-valid, front-arc-targets, spin-targets
- EnemyFactoryTest: enemy-default-look, enemy-own-model
- VariantEnemyTest: chaser-moves-toward-player, shooter-hurts-player
- CoreTest: wave-starts, enemy-count-matches, kill-updates-count, enemy-chases-player
- CombatTest: sword-given-on-spawn, sword-damages-enemy-in-range, sword-ignores-enemy-out-of-range, kill-adds-score
- FullRunTest: game-reaches-won, game-restarts, game-reaches-lost
- CombatFeedback: no test script. Manual Play check.
