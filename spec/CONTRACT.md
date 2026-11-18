# CONTRACT

Every cross-file interface lives here. Workers may only use what is listed. If this file has
open-question markers the orchestrator warns you, because workers will guess and the pieces will not fit.

## Folder layout (matches default.project.json)

* src/shared/\*.luau          -> ReplicatedStorage.Shared (ModuleScripts)
* src/server/\*.server.luau   -> ServerScriptService.Server (Scripts)
* src/server/tests/\*.server.luau -> ServerScriptService.Server.tests (Scripts, test scripts only)
* src/client/\*.client.luau   -> StarterPlayerScripts.Client (LocalScripts)
* studio/build/\*.luau        -> NOT synced. Build scripts, sent once to execute\_luau in Edit mode.

## Modules

|Module|Path|Public API (name, params, returns)|Used by|
|-|-|-|-|
|Config|src/shared/Config.luau|Fields listed under "Config fields" below. No functions.|every script|
|WaveMath|src/shared/WaveMath.luau|WaveMath.enemyCount(wave: number): number; WaveMath.enemyHealth(wave: number): number; WaveMath.enemySpeed(wave: number): number|WaveService, tests|

### Config fields (exact names, types and values; the module also exports `type Config`)

Names of instances and tags:

* GAME\_NAME: string = "WaveSurvival"
* ARENA\_NAME: string = "Arena"                 (Model in Workspace)
* PLAYER\_SPAWN\_NAME: string = "PlayerSpawn"    (SpawnLocation inside the Arena model)
* SPAWNS\_FOLDER\_NAME: string = "EnemySpawns"   (Folder inside the Arena model)
* ENEMY\_SPAWN\_TAG: string = "EnemySpawn"       (tag on every part inside that folder)
* ENEMY\_TAG: string = "Enemy"                  (tag on every enemy Model)
* ENEMY\_FOLDER\_NAME: string = "Enemies"        (Folder in Workspace, created by WaveService)
* WEAPONS\_FOLDER\_NAME: string = "Weapons"      (Folder in ServerStorage)
* SWORD\_NAME: string = "Sword"                 (Tool inside that folder)
* HUD\_NAME: string = "WaveHud"                 (ScreenGui in StarterGui)
* HUD\_WAVE\_LABEL: string = "WaveLabel"
* HUD\_ENEMIES\_LABEL: string = "EnemiesLabel"
* HUD\_STATUS\_LABEL: string = "StatusLabel"
* KILL\_STAT\_NAME: string = "Kills"
Workspace attribute names and state values:
* ATTR\_WAVE: string = "Wave"
* ATTR\_ENEMIES\_LEFT: string = "EnemiesLeft"
* ATTR\_STATE: string = "State"
* STATE\_WAITING: string = "Waiting"
* STATE\_IN\_WAVE: string = "InWave"
* STATE\_INTERMISSION: string = "Intermission"
* STATE\_WON: string = "Won"
* STATE\_LOST: string = "Lost"
Numbers:
* TOTAL\_WAVES: number = 3
* FIRST\_WAVE\_DELAY: number = 2
* INTERMISSION\_SECONDS: number = 3
* RESTART\_SECONDS: number = 4
* BASE\_ENEMIES: number = 3
* ENEMIES\_PER\_WAVE: number = 2
* ENEMY\_BASE\_HEALTH: number = 50
* ENEMY\_HEALTH\_PER\_WAVE: number = 10
* ENEMY\_SPEED: number = 10
* ENEMY\_SPEED\_PER\_WAVE: number = 1
* ENEMY\_MAX\_SPEED: number = 14
* ENEMY\_REACH: number = 5
* ENEMY\_DAMAGE: number = 10
* ENEMY\_ATTACK\_COOLDOWN: number = 1
* SWORD\_DAMAGE: number = 25
* SWORD\_RANGE: number = 8
* SWORD\_COOLDOWN: number = 0.5

### WaveMath formulas

* enemyCount(wave) = Config.BASE\_ENEMIES + (wave - 1) \* Config.ENEMIES\_PER\_WAVE
* enemyHealth(wave) = Config.ENEMY\_BASE\_HEALTH + (wave - 1) \* Config.ENEMY\_HEALTH\_PER\_WAVE
* enemySpeed(wave) = math.min(Config.ENEMY\_SPEED + (wave - 1) \* Config.ENEMY\_SPEED\_PER\_WAVE, Config.ENEMY\_MAX\_SPEED)
* A wave below 1 is treated as 1.

## Scripts (no public API, nobody requires them)

|Script|Path|What it does|
|-|-|-|
|WaveService|src/server/WaveService.server.luau|State machine, enemy spawn and behaviour, player loading, win/lose, restart|
|CombatService|src/server/CombatService.server.luau|Gives the sword, validates hits, kill counter|
|WaveHud|src/client/WaveHud.client.luau|Shows the game state on the HUD|
|WorldTest|src/server/tests/WorldTest.server.luau|Checks that the Studio-built world exists|
|CoreTest|src/server/tests/CoreTest.server.luau|Checks WaveService|
|CombatTest|src/server/tests/CombatTest.server.luau|Checks CombatService|
|FullRunTest|src/server/tests/FullRunTest.server.luau|Plays a full game: win, loss, restart|
|Build script (not synced): studio/build/WorldBuild.luau, written by task world-build.|||

## Remote events / functions

None. This game must not create any.

## World built in Studio (created by studio/build/WorldBuild.luau, exact names)

* Workspace.<ARENA\_NAME>: a Model. Children:

  * "Floor": Part, Anchored, Size (120, 2, 120), Position (0, -1, 0).
  * "WallNorth", "WallSouth", "WallEast", "WallWest": Parts, Anchored, height 20, around the floor edge, CanCollide true.
  * <PLAYER\_SPAWN\_NAME>: SpawnLocation, Anchored, Neutral true, position (0, 1.5, 0), AllowTeamChangeOnTouch false, Duration 0.
  * <SPAWNS\_FOLDER\_NAME>: Folder with exactly 6 Parts named "EnemySpawn1".."EnemySpawn6", Anchored, CanCollide false,
Transparency 1, Size (4, 1, 4), on a circle of radius 45 around (0, 0.5, 0), each tagged <ENEMY\_SPAWN\_TAG>.
* ServerStorage.<WEAPONS\_FOLDER\_NAME>.<SWORD\_NAME>: a Tool, CanBeDropped false, RequiresHandle true, with a Part child
named "Handle" (Size (1, 4, 0.5)). No scripts inside it.
* StarterGui.<HUD\_NAME>: a ScreenGui, ResetOnSpawn false, with three TextLabels named <HUD\_WAVE\_LABEL>,
<HUD\_ENEMIES\_LABEL>, <HUD\_STATUS\_LABEL>, stacked at the top centre of the screen, BackgroundTransparency 1,
TextScaled true, white text with a dark stroke.
The build script may be run twice: it removes what it created before creating it again.

## Workspace attributes (written ONLY by WaveService, read by everyone)

* Workspace:GetAttribute(Config.ATTR\_STATE): string, one of the five STATE\_ values. "Waiting" before the first wave.
* Workspace:GetAttribute(Config.ATTR\_WAVE): number, 0 before the first wave, otherwise the current wave number
(stays at the last wave during Won; 0 again after the reset).
* Workspace:GetAttribute(Config.ATTR\_ENEMIES\_LEFT): number, the number of living enemies of the current wave (0 when none).
WaveService sets all three attributes once when it starts (Waiting, 0, 0).
CombatService writes no Workspace attributes.

## Enemies (created by WaveService only)

* A Model named "Enemy" in Workspace.<ENEMY\_FOLDER\_NAME>, tag <ENEMY\_TAG>, with: "HumanoidRootPart" (Part, Size (2, 2, 1),
set as PrimaryPart), "Head" (Part, Size (2, 1, 1), welded on top of the root part) and a Humanoid
(MaxHealth = Health = WaveMath.enemyHealth(wave), WalkSpeed = WaveMath.enemySpeed(wave), HipHeight 2).
* An enemy is dead when its Humanoid.Health is 0. Dead enemy models are destroyed 1 second later.
* Anybody (CombatService, tests) may damage an enemy with Humanoid:TakeDamage. WaveService counts deaths itself
(Humanoid.Died), only for the enemies it created. A Model tagged <ENEMY\_TAG> that WaveService did not create
(for example a test dummy) is ignored by WaveService and may be damaged by CombatService.

## Score

* CombatService creates, for every player, a Folder "leaderstats" with an IntValue named Config.KILL\_STAT\_NAME
(also for players already in the game when it starts). Only CombatService changes it.

## Sword

* CombatService clones ServerStorage.<WEAPONS\_FOLDER\_NAME>.<SWORD\_NAME> into the Backpack of every player each time
the player's character spawns (and removes older copies first, so a player has at most one).
* On Tool.Activated (server side) CombatService applies the hit rules from SPEC.md. Distance is measured from the
character's HumanoidRootPart to the enemy's HumanoidRootPart. "In front" means the dot product of the
character's LookVector and the direction to the enemy (flat, y ignored) is greater than 0.

## Playtest markers (written by the test scripts, read by the pipeline)

Exact print lines, one per line, no other text on the line:

* PIPELINE\_PASS: <test-name>
* PIPELINE\_FAIL: <test-name>: <short reason>   (instead of the PASS line for that test)
* PIPELINE\_DONE   (each test script prints exactly one, after all of ITS tests finished, also after a failure)
Several test scripts run in the same playtest, so each test script handles only the test names given in its task.
Test scripts never wait without a time limit. Before printing PIPELINE\_DONE, every test script sets the Workspace
attribute "TestDone\_<ScriptName>" (ScriptName = the file name without ".server.luau") to true.
Rules that keep test scripts from disturbing each other:
* WaveService loads the first player's character first, then if ServerScriptService.Server.tests:FindFirstChild("CombatTest") exists, waits (at most 15 seconds) until Workspace:GetAttribute("TestDone\_CombatTest") is true before starting the FIRST\_WAVE\_DELAY countdown.
* Only FullRunTest may kill the player, change WaveService state or remove enemies that WaveService created.
* FullRunTest first waits (at most 60 seconds in total) until the attributes TestDone\_WorldTest, TestDone\_CoreTest
and TestDone\_CombatTest are true, for each of those test scripts that exists in ServerScriptService.Server.tests.
* Other tests may create their own dummy objects, and must destroy them before they finish.
Test names per script:
* WorldTest: world-has-arena, world-has-spawns, world-has-sword, world-has-hud
* CoreTest: wave-starts, enemy-count-matches, kill-updates-count, enemy-chases-player
* CombatTest: sword-given-on-spawn, sword-damages-enemy-in-range, sword-ignores-enemy-out-of-range, kill-adds-score
* FullRunTest: game-reaches-won, game-reaches-lost, game-restarts

## Naming and style

* PascalCase modules and services, camelCase locals and functions, UPPER\_SNAKE constants.
* No globals. No wait()/spawn()/delay(). Services via game:GetService.

