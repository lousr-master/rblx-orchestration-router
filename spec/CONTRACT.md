# CONTRACT

Every cross-file interface lives here. Workers may only use what is listed.

## Folder layout (matches default.project.json)
- src/shared/*.luau            -> ReplicatedStorage.Shared (ModuleScripts)
- src/server/*.server.luau     -> ServerScriptService.Server (Scripts)
- src/server/tests/*.server.luau -> ServerScriptService.Server.tests (Scripts, test scripts only)
- src/client/*.client.luau     -> StarterPlayerScripts.Client (LocalScripts)
- studio/build/*.luau          -> NOT synced. Build scripts, run once in Edit mode.

## Modules
| Module | Path | Public API | Used by |
|---|---|---|---|
| Config | src/shared/Config.luau | Fields under "Config fields" below. Also `export type Config = {...}`. | every script |
| WaveMath | src/shared/WaveMath.luau | `enemyCount(wave: number): number`; `enemyHealth(wave: number): number`; `enemySpeed(wave: number): number` | WaveService, tests |

### Config fields (exact names, types, values)
Names of instances and tags:
- GAME_NAME: string = "WaveSurvival"
- ARENA_NAME: string = "Arena"                 (Model in Workspace)
- PLAYER_SPAWN_NAME: string = "PlayerSpawn"    (SpawnLocation inside Arena)
- SPAWNS_FOLDER_NAME: string = "EnemySpawns"   (Folder inside Arena)
- ENEMY_SPAWN_TAG: string = "EnemySpawn"       (tag on each of the 6 spawn parts)
- ENEMY_TAG: string = "Enemy"                  (tag on every enemy Model)
- ENEMY_FOLDER_NAME: string = "Enemies"        (Folder in Workspace)
- WEAPONS_FOLDER_NAME: string = "Weapons"      (Folder in ServerStorage)
- SWORD_NAME: string = "Sword"                 (Tool inside Weapons)
- HUD_NAME: string = "WaveHud"                 (ScreenGui in StarterGui)
- HUD_WAVE_LABEL: string = "WaveLabel"
- HUD_ENEMIES_LABEL: string = "EnemiesLabel"
- HUD_STATUS_LABEL: string = "StatusLabel"
- KILL_STAT_NAME: string = "Kills"
Workspace attribute names and state values:
- ATTR_WAVE: string = "Wave"
- ATTR_ENEMIES_LEFT: string = "EnemiesLeft"
- ATTR_STATE: string = "State"
- STATE_WAITING: string = "Waiting"
- STATE_IN_WAVE: string = "InWave"
- STATE_INTERMISSION: string = "Intermission"
- STATE_WON: string = "Won"
- STATE_LOST: string = "Lost"
Numbers:
- TOTAL_WAVES: number = 3
- FIRST_WAVE_DELAY: number = 2
- INTERMISSION_SECONDS: number = 3
- RESTART_SECONDS: number = 4
- BASE_ENEMIES: number = 3
- ENEMIES_PER_WAVE: number = 2
- ENEMY_BASE_HEALTH: number = 50
- ENEMY_HEALTH_PER_WAVE: number = 10
- ENEMY_SPEED: number = 10
- ENEMY_SPEED_PER_WAVE: number = 1
- ENEMY_MAX_SPEED: number = 14
- ENEMY_REACH: number = 5
- ENEMY_DAMAGE: number = 10
- ENEMY_ATTACK_COOLDOWN: number = 1
- SWORD_DAMAGE: number = 25
- SWORD_RANGE: number = 8
- SWORD_COOLDOWN: number = 0.5

### WaveMath formulas
- `enemyCount(wave) = Config.BASE_ENEMIES + (wave - 1) * Config.ENEMIES_PER_WAVE`
- `enemyHealth(wave) = Config.ENEMY_BASE_HEALTH + (wave - 1) * Config.ENEMY_HEALTH_PER_WAVE`
- `enemySpeed(wave) = math.min(Config.ENEMY_SPEED + (wave - 1) * Config.ENEMY_SPEED_PER_WAVE, Config.ENEMY_MAX_SPEED)`
- A wave below 1 is treated as 1.

## Scripts (no public API)
| Script | Path | What it does |
|---|---|---|
| WaveService | src/server/WaveService.server.luau | State machine, enemy spawn/visuals/healthbars/chase, player loading, win/lose, restart |
| CombatService | src/server/CombatService.server.luau | Gives sword, validates hits, hit flash/spark feedback, kill counter |
| CombatFeedback | src/client/CombatFeedback.client.luau | Tweens Sword.Grip on client Tool.Activated for swing feedback |
| WaveHud | src/client/WaveHud.client.luau | Updates WaveHud labels from Workspace attributes |
| WorldTest | src/server/tests/WorldTest.server.luau | Checks Studio-built world and non-zero HUD label sizes |
| CoreTest | src/server/tests/CoreTest.server.luau | Checks WaveService |
| CombatTest | src/server/tests/CombatTest.server.luau | Checks CombatService |
| FullRunTest | src/server/tests/FullRunTest.server.luau | Checks win, restart, loss |
Build script (not synced): studio/build/WorldBuild.luau, written by world-build.

## Remote events / functions
None.

## World built in Studio (created by studio/build/WorldBuild.luau, exact names)
- Lighting: `Brightness = 2`, `ClockTime = 14.5`, `Ambient = Color3.fromRGB(90, 95, 110)`.
- `Workspace.<ARENA_NAME>`: a Model. Children:
  - `"Floor"`: Part, Anchored, `Size (120, 2, 120)`, `Position (0, -1, 0)`, `Material = Enum.Material.Slate`, `Color = Color3.fromRGB(48, 54, 64)`.
  - `"CenterRing"`: Part, Anchored, `CanCollide = false`, `Size (14, 0.15, 14)`, `Position (0, 0.05, 0)`, `Shape = Enum.PartType.Cylinder` or thin dark trim pad `Material = Enum.Material.SmoothPlastic`, `Color = Color3.fromRGB(36, 42, 52)`.
  - `"WallNorth"`, `"WallSouth"` (`Size (124, 18, 2)`, `Position (0, 8, ±61)`), `"WallEast"`, `"WallWest"` (`Size (2, 18, 120)`, `Position (±61, 8, 0)`): Anchored, `CanCollide = true`, `Material = Enum.Material.Concrete`, `Color = Color3.fromRGB(72, 78, 90)`.
  - 4 Corner Pillars (`"PillarNE"`, `"PillarNW"`, `"PillarSE"`, `"PillarSW"`): Parts, Anchored, `Size (4, 22, 4)` at `(±61, 10, ±61)`, `Material = Enum.Material.SmoothPlastic`, `Color = Color3.fromRGB(40, 44, 52)`, plus glowing `Neon` accent cap on top (`Color3.fromRGB(70, 170, 255)`).
  - `<PLAYER_SPAWN_NAME>`: `SpawnLocation`, Anchored, `Neutral = true`, `Size (6, 1, 6)`, `Position (0, 0.5, 0)` (flush on floor), `Material = Enum.Material.SmoothPlastic`, `Color = Color3.fromRGB(55, 130, 210)`, `AllowTeamChangeOnTouch = false`, `Duration = 0`.
  - `<SPAWNS_FOLDER_NAME>`: Folder with 6 Parts named `"EnemySpawn1"`..`"EnemySpawn6"`, Anchored, `CanCollide = false`, `Transparency = 1`, `Size (4, 1, 4)`, on radius 45 around `(0, 0.5, 0)`, each tagged `<ENEMY_SPAWN_TAG>`.
- `ServerStorage.<WEAPONS_FOLDER_NAME>.<SWORD_NAME>`: Tool, `CanBeDropped = false`, `RequiresHandle = true`, `Grip = CFrame.new(0, -1.2, 0)`. Parts (all `CanCollide = false`, extras `Massless = true` welded to `Handle` via `WeldConstraint`):
  - `"Handle"`: `Size (0.35, 1.4, 0.35)`, dark wood/leather `Color3.fromRGB(60, 42, 30)`, `Material = Enum.Material.Wood`.
  - `"Guard"`: `Size (1.3, 0.2, 0.45)`, gold metal `Color3.fromRGB(210, 175, 65)`, `Material = Enum.Material.Metal`, offset `(0, 0.8, 0)` from Handle.
  - `"Blade"`: `Size (0.22, 3.4, 0.5)`, bright steel `Color3.fromRGB(215, 225, 240)`, `Material = Enum.Material.Metal`, offset `(0, 2.6, 0)` from Handle.
- `StarterGui.<HUD_NAME>`: ScreenGui, `ResetOnSpawn = false`, containing a styled `"Panel"` Frame (`AnchorPoint = Vector2.new(0.5, 0)`, `Position = UDim2.new(0.5, 0, 0, 12)`, `Size = UDim2.fromOffset(320, 96)`, `BackgroundColor3 = Color3.fromRGB(18, 22, 30)`, `BackgroundTransparency = 0.2`) with `UICorner`, `UIStroke`, `UIPadding`, and `UIListLayout` (Vertical, Center). Inside `"Panel"` (or found recursively via `FindFirstChild(..., true)`), three TextLabels `<HUD_WAVE_LABEL>`, `<HUD_ENEMIES_LABEL>`, `<HUD_STATUS_LABEL>`, each with explicit non-zero `Size = UDim2.new(1, -12, 0, 26)`, `BackgroundTransparency = 1`, `Font = Enum.Font.GothamBold`, `TextScaled = true`, `TextColor3 = Color3.new(1, 1, 1)`, and a dark `UIStroke`.
- Build script must destroy all existing copies (`while` loop for `Arena`, `Weapons.Sword`, `WaveHud`, and any stray `Workspace.SpawnLocation`) before creating them again.

## Workspace attributes (written ONLY by WaveService, read by everyone)
- `ATTR_STATE`, `ATTR_WAVE`, `ATTR_ENEMIES_LEFT` initialized to `"Waiting"`, `0`, `0`.
- `PipelineTestMode`: set ONLY by the test runner in Edit mode before playtests (never written by game scripts).

## Enemies (created by WaveService only)
- Model named `"Enemy"` in `Workspace.<ENEMY_FOLDER_NAME>`, tagged `<ENEMY_TAG>`:
  - `"HumanoidRootPart"` (`Size (2.2, 2.4, 1.4)`, `PrimaryPart`, `Color3.fromRGB(155, 40, 40)`, `SmoothPlastic`, `CanCollide = true`, spawned at `spawnPart.Position + Vector3.new(offsetIndex * 3, 1.8, 0)`).
  - `"Head"` (`Size (1.5, 1.3, 1.3)`, `Color3.fromRGB(205, 65, 65)`, `SmoothPlastic`, welded on top), plus two small glowing `Neon` eye parts (`Color3.fromRGB(255, 220, 90)`) and left/right arm parts welded with `CanCollide = false`.
  - `Humanoid` (`RequiresNeck = false`, `MaxHealth = Health = WaveMath.enemyHealth(wave)`, `WalkSpeed = WaveMath.enemySpeed(wave)`, `HipHeight = 0.6`).
  - `BillboardGui` on `Head` (`Size = UDim2.fromOffset(76, 10)`, `StudsOffset = Vector3.new(0, 1.5, 0)`, `AlwaysOnTop = true`) with background Frame and health fill Frame updated by `Humanoid.HealthChanged`.
- Dead enemies (`Health <= 0`) stay up to 1s (fading/non-colliding) then destroy. WaveService tracks deaths via `Humanoid.Died` only for enemies it created.

## Score & Sword
- CombatService creates `leaderstats` + `Kills` IntValue per player, clones Sword into `Backpack` on every `CharacterAdded`, validates hits on `Tool.Activated` (`SWORD_RANGE`, `dot > 0`), flashes hit enemy parts bright red/white briefly + spawns a quick non-colliding `Neon` hit spark, and increments `Kills`.
- CombatFeedback (`src/client/CombatFeedback.client.luau`) tweens `Sword.Grip` on client `Tool.Activated` for clear swing feedback.

## Playtest markers (written by test scripts, read by pipeline)
- Every test script starts with: `if not Workspace:GetAttribute("PipelineTestMode") then return end`
- Exact print lines: `PIPELINE_PASS: <name>`, `PIPELINE_FAIL: <name>: <reason>`, one `PIPELINE_DONE` per script after setting `Workspace:SetAttribute("TestDone_<ScriptName>", true)`.
- WaveService loads the first player's character first, then if `ServerScriptService.Server.tests:FindFirstChild("CombatTest")` exists AND `Workspace:GetAttribute("PipelineTestMode") == true`, waits up to 15s for `TestDone_CombatTest` before starting `FIRST_WAVE_DELAY`.
- Only `FullRunTest` may kill players or WaveService enemies. `FullRunTest` waits up to 60s for `TestDone_WorldTest`, `TestDone_CoreTest`, `TestDone_CombatTest`.
- Test names:
  - `WorldTest`: `world-has-arena`, `world-has-spawns`, `world-has-sword`, `world-has-hud`
  - `CoreTest`: `wave-starts`, `enemy-count-matches`, `kill-updates-count`, `enemy-chases-player`
  - `CombatTest`: `sword-given-on-spawn`, `sword-damages-enemy-in-range`, `sword-ignores-enemy-out-of-range`, `kill-adds-score`
  - `FullRunTest`: `game-reaches-won`, `game-reaches-restarts`? -> keep exact names: `game-reaches-won`, `game-restarts`, `game-reaches-lost`

## Naming and style
- PascalCase modules/services, camelCase locals/functions, UPPER_SNAKE constants.
- No globals. No `wait()`/`spawn()`/`delay()`. Services via `game:GetService`.